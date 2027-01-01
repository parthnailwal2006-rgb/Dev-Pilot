import asyncio
import hashlib
import logging
import re
import secrets
import time
from datetime import UTC, datetime, timedelta
from typing import Any

from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_groq import ChatGroq
from langchain_nvidia_ai_endpoints import ChatNVIDIA
from pydantic import SecretStr

from app.core.config import settings
from app.core.errors import AppError
from app.gateway.rate_limiter import rate_limiter
from app.gateway.registry import ModelSpec, select_candidates

logger = logging.getLogger("devpilot.gateway")
EMBEDDING_DIMENSION = 768
RETRY_DELAYS = (30.0, 60.0, 120.0, 240.0)
_RETRY_IN_RE = re.compile(
    r"(?:retry\s+in\s+|retry_delay\s*\{\s*seconds:\s*)(\d+(?:\.\d+)?)\s*s?",
    re.IGNORECASE,
)
_MAX_CACHED_CLIENTS = 32
_client_cache: dict[tuple[str, str, float, str], Any] = {}
_embedder_cache: dict[tuple[str, str], GoogleGenerativeAIEmbeddings] = {}


def clear_client_cache() -> None:
    """Clear cached LLM and embedding client objects (useful for tests or key rotation)."""
    _client_cache.clear()
    _embedder_cache.clear()


def _build_embedder(model_name: str, api_key: str) -> GoogleGenerativeAIEmbeddings:
    cache_key = (model_name, _key_fingerprint(api_key))
    cached = _embedder_cache.get(cache_key)
    if cached is not None:
        return cached
    if len(_embedder_cache) >= _MAX_CACHED_CLIENTS:
        oldest_key = next(iter(_embedder_cache))
        _embedder_cache.pop(oldest_key, None)
    embedder = GoogleGenerativeAIEmbeddings(
        model=f"models/{model_name}",
        google_api_key=SecretStr(api_key),
    )
    _embedder_cache[cache_key] = embedder
    return embedder


def _key_fingerprint(raw_key: str | None) -> str:
    if not raw_key:
        return ""
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:12]


def _get_provider_key(provider: str) -> str | None:
    if provider == "groq":
        return settings.groq_api_key
    if provider == "nvidia":
        return settings.nvidia_api_key
    if provider == "openrouter":
        return settings.openrouter_api_key
    return None


def _jitter(min_s: float = 0.5, max_s: float = 3.0) -> float:
    span_ms = max(1, int((max_s - min_s) * 1000))
    return min_s + (secrets.randbelow(span_ms) / 1000.0)


def _build_client(spec: ModelSpec, temperature: float = 0.0) -> Any:
    cache_key = (
        spec.provider,
        spec.model_id,
        temperature,
        _key_fingerprint(_get_provider_key(spec.provider)),
    )
    cached = _client_cache.get(cache_key)
    if cached is not None:
        return cached

    client: Any
    # Disable SDK-internal retry sleeps (max_retries=0) so DevPilot's fallback-first
    # gateway switches immediately to the next healthy provider on 429/5xx.
    if spec.provider == "groq":
        api_key = SecretStr(settings.groq_api_key) if settings.groq_api_key else None
        client = ChatGroq(model=spec.model_id, api_key=api_key, temperature=temperature, max_retries=0)
    elif spec.provider == "nvidia":
        client = ChatNVIDIA(model=spec.model_id, api_key=settings.nvidia_api_key, temperature=temperature, max_retries=0)
    elif spec.provider == "openrouter":
        try:
            from langchain_openai import ChatOpenAI  # type: ignore[import-not-found]
        except ImportError as exc:
            raise AppError(
                "OPENROUTER_DEP_MISSING",
                "Install langchain-openai to enable OpenRouter fallback models.",
                503,
            ) from exc
        api_key = SecretStr(settings.openrouter_api_key) if settings.openrouter_api_key else None
        client = ChatOpenAI(
            model=spec.model_id,
            api_key=api_key,
            base_url="https://openrouter.ai/api/v1",
            temperature=temperature,
            max_retries=0,
        )
    else:
        raise AppError("UNSUPPORTED_PROVIDER", f"Unsupported chat provider: {spec.provider}", 500)

    if len(_client_cache) >= _MAX_CACHED_CLIENTS:
        oldest_key = next(iter(_client_cache))
        _client_cache.pop(oldest_key, None)
    _client_cache[cache_key] = client
    return client


def _extract_tokens(result: Any) -> int:
    meta = getattr(result, "usage_metadata", None)
    if isinstance(meta, dict):
        return int(meta.get("total_tokens") or 0)
    return 0


def _classify_error(exc: Exception) -> tuple[str, float | None]:
    if isinstance(exc, TimeoutError):
        return "transient", None
    status_code = getattr(exc, "status_code", None)
    resp = getattr(exc, "response", None)
    if status_code is None and resp is not None:
        status_code = getattr(resp, "status_code", None)

    msg = str(exc).lower()
    if status_code in (401, 403) or (status_code is None and (re.search(r"\b401\b", msg) or "invalid api key" in msg or "unauthorized" in msg)):
        return "non_retryable", None
    if status_code == 402 or (status_code is None and (re.search(r"\b402\b", msg) or "insufficient credits" in msg or "negative balance" in msg)):
        return "daily_exhausted", None
    if status_code in (400, 404, 422) or (status_code is None and (re.search(r"\b400\b", msg) or "invalid model" in msg or "model not found" in msg)):
        return "non_retryable", None
    if "per day" in msg or "daily quota" in msg or re.search(r"\b(?:rpd|tpd)\b", msg):
        return "daily_exhausted", None
    if status_code == 429 or (status_code is None and (re.search(r"\b429\b", msg) or "rate limit" in msg or "too many requests" in msg)):
        retry_after = None
        if resp is not None and hasattr(resp, "headers"):
            raw = resp.headers.get("retry-after") or resp.headers.get("Retry-After")
            if raw and raw.isdigit():
                retry_after = float(raw)
        if retry_after is None:
            match = _RETRY_IN_RE.search(msg)
            if match:
                retry_after = max(0.0, min(float(match.group(1)), 3600.0))
        return "rate_limit", retry_after
    return "transient", None


async def invoke_chat(
    messages: list[Any],
    role_tier: str = "reasoning",
    required_capabilities: set[str] | None = None,
    schema: Any = None,
    temperature: float = 0.0,
) -> tuple[Any, dict[str, Any]]:
    """Invoke the highest-priority capable chat model with fallback-first cooldowns and retries."""
    caps = set(required_capabilities or set())
    if schema is not None:
        caps.add("structured_output")
    candidates = select_candidates(role_tier=role_tier, required_capabilities=caps)
    if not candidates:
        raise AppError("NO_CAPABLE_MODEL", "No configured LLM supports the required capabilities.", 503)

    last_error: Exception | None = None
    last_client_error: AppError | None = None
    saw_non_retryable = False
    excluded: set[tuple[str, str]] = set()
    deadline = time.monotonic() + settings.llm_max_retry_seconds
    for retry_idx in range(len(RETRY_DELAYS) + 1):
        tried_any = False
        all_daily_exhausted = True
        saw_retryable = False
        for spec in candidates:
            spec_key = (spec.provider, spec.model_id)
            if spec_key in excluded:
                continue
            if await rate_limiter.is_daily_exhausted(spec):
                continue
            if not await rate_limiter.can_attempt(spec):
                all_daily_exhausted = False
                continue
            tried_any = True
            try:
                client = _build_client(spec, temperature=temperature)
            except AppError as exc:
                # Local setup/dependency errors never hit the provider, so do not charge quota
                # or retry this broken candidate on subsequent rounds.
                excluded.add(spec_key)
                last_error = exc
                last_client_error = exc
                all_daily_exhausted = False
                logger.warning(
                    "Gateway client build failed provider=%s model=%s code=%s",
                    spec.provider,
                    spec.model_id,
                    exc.code,
                )
                continue
            try:
                runnable = client.with_structured_output(schema) if schema is not None else client
                result = await asyncio.wait_for(
                    runnable.ainvoke(messages),
                    timeout=settings.llm_request_timeout_seconds,
                )
                await rate_limiter.record_usage(spec, tokens=_extract_tokens(result))
                return result, {"provider": spec.provider, "model": spec.model_id, "retry_count": retry_idx}
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                kind, retry_after = _classify_error(exc)
                # OpenRouter deducts failed :free attempts from the shared 50 RPD quota
                if spec.account_group == "openrouter_free":
                    await rate_limiter.record_usage(spec, tokens=0)
                logger.warning(
                    "Gateway error provider=%s model=%s kind=%s retry=%s",
                    spec.provider,
                    spec.model_id,
                    kind,
                    retry_idx,
                )
                if kind == "non_retryable":
                    # Exclude this broken candidate for the rest of the call so retries don't burn quota.
                    excluded.add(spec_key)
                    saw_non_retryable = True
                    continue
                if kind == "daily_exhausted":
                    reset_at = (datetime.now(UTC) + timedelta(days=1)).replace(
                        hour=0, minute=0, second=0, microsecond=0
                    )
                    await rate_limiter.mark_daily_exhausted(
                        spec,
                        reset_at,
                        account_wide=(spec.account_group == "openrouter_free"),
                    )
                    continue
                all_daily_exhausted = False
                saw_retryable = True
                if kind == "rate_limit":
                    cooldown = (
                        retry_after
                        if retry_after is not None
                        else RETRY_DELAYS[min(retry_idx, len(RETRY_DELAYS) - 1)]
                    )
                    await rate_limiter.mark_cooldown(spec, cooldown + _jitter())
                    continue
                await rate_limiter.mark_cooldown(spec, 5.0)

        if last_client_error is not None and not saw_retryable and not saw_non_retryable and not any(
            (s.provider, s.model_id) not in excluded for s in candidates
        ):
            raise last_client_error

        if saw_non_retryable and not saw_retryable and not tried_any:
            raise AppError("LLM_NON_RETRYABLE", "Non-retryable LLM error across all candidates.", 502) from last_error

        if saw_non_retryable and not saw_retryable and all_daily_exhausted:
            raise AppError("LLM_NON_RETRYABLE", "Non-retryable LLM error across available candidates.", 502) from last_error

        if all_daily_exhausted:
            raise AppError(
                "LLM_EXHAUSTED",
                "All configured LLM providers have exhausted their daily quota.",
                503,
            ) from last_error

        if retry_idx < len(RETRY_DELAYS):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                logger.warning("LLM retry budget (%.1fs) exhausted; failing fast", settings.llm_max_retry_seconds)
                break
            earliest_wait: float | None = None
            for spec in candidates:
                if (spec.provider, spec.model_id) in excluded:
                    continue
                if await rate_limiter.is_daily_exhausted(spec):
                    continue
                candidate_wait = await rate_limiter.seconds_until_available(spec)
                if earliest_wait is None or candidate_wait < earliest_wait:
                    earliest_wait = candidate_wait
            if earliest_wait is not None:
                base_wait = min(RETRY_DELAYS[retry_idx], max(1.0, earliest_wait))
                wait_s = min(base_wait + _jitter(0.1, 0.5), remaining)
            else:
                wait_s = min(RETRY_DELAYS[retry_idx] + _jitter(), remaining)
            logger.info(
                "All candidates cooling (tried_any=%s); sleeping %.1fs before retry %s",
                tried_any,
                wait_s,
                retry_idx + 1,
            )
            await asyncio.sleep(wait_s)

    raise AppError("LLM_EXHAUSTED", "All configured LLM providers failed or hit rate limits.", 503) from last_error


async def _embed_batch(
    embedder: GoogleGenerativeAIEmbeddings,
    spec: ModelSpec,
    batch: list[str],
) -> list[list[float]]:
    """Embed one batch (size <= spec.model_rpm_limit) with pacing, gRPC retry hints, and dedicated budget."""
    last_error: Exception | None = None
    deadline = time.monotonic() + settings.embedding_max_retry_seconds
    error_attempt = 0

    while True:
        if await rate_limiter.is_daily_exhausted(spec):
            raise AppError("EMBEDDING_QUOTA_EXHAUSTED", "Daily Gemini embedding quota exhausted.", 503)
        if await rate_limiter.can_attempt(spec, count=len(batch)):
            try:
                vectors = await asyncio.wait_for(
                    embedder.aembed_documents(batch, output_dimensionality=EMBEDDING_DIMENSION),
                    timeout=settings.llm_request_timeout_seconds,
                )
                await rate_limiter.record_usage(spec, tokens=0)
                return vectors
            except Exception as exc:
                last_error = exc
                kind, retry_after = _classify_error(exc)
                if kind == "non_retryable":
                    raise AppError("EMBEDDING_NON_RETRYABLE", "Non-retryable Gemini embedding error.", 502) from exc
                if kind == "daily_exhausted":
                    reset_at = (datetime.now(UTC) + timedelta(days=1)).replace(
                        hour=0, minute=0, second=0, microsecond=0
                    )
                    await rate_limiter.mark_daily_exhausted(spec, reset_at)
                    raise AppError("EMBEDDING_QUOTA_EXHAUSTED", "Daily Gemini embedding quota exhausted.", 503) from exc
                cooldown = (
                    retry_after
                    if retry_after is not None
                    else RETRY_DELAYS[min(error_attempt, len(RETRY_DELAYS) - 1)]
                )
                wait_s = cooldown + _jitter()
                await rate_limiter.mark_cooldown(spec, wait_s)
                error_attempt += 1
                if error_attempt > len(RETRY_DELAYS):
                    break
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    logger.warning(
                        "Embedding retry budget (%.1fs) exhausted; failing fast",
                        settings.embedding_max_retry_seconds,
                    )
                    break
                sleep_s = min(wait_s, remaining)
                logger.info(
                    "Embedding %s; waiting %.1fs before retry %d/%d",
                    kind,
                    sleep_s,
                    error_attempt,
                    len(RETRY_DELAYS),
                )
                await asyncio.sleep(sleep_s)
        else:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                logger.warning(
                    "Embedding pacing/retry budget (%.1fs) exhausted; failing fast",
                    settings.embedding_max_retry_seconds,
                )
                break
            earliest = await rate_limiter.seconds_until_available(spec, count=len(batch))
            sleep_s = min(max(1.0, earliest) + _jitter(0.25, 1.0), remaining)
            logger.info(
                "Pacing Gemini embeddings (%d chunks, limit=%d/min); waiting %.1fs",
                len(batch),
                spec.model_rpm_limit,
                sleep_s,
            )
            await asyncio.sleep(sleep_s)

    raise AppError("EMBEDDING_EXHAUSTED", "Gemini embedding failed after retries.", 503) from last_error


async def embed_texts(texts: list[str]) -> list[list[float]]:
    """Generate vector embeddings via Gemini through the shared rate limiter and error envelope."""
    if not texts:
        return []
    if not settings.gemini_api_key:
        raise AppError("MISSING_GEMINI_KEY", "GEMINI_API_KEY is required for embeddings.", 503)

    rpm_limit = settings.embedding_rpm_limit
    model_name = settings.gemini_embedding_model.removeprefix("models/")
    spec = ModelSpec(
        provider="gemini",
        model_id=model_name,
        role_tier="embedding",
        capabilities=frozenset({"embedding"}),
        account_group="gemini",
        account_rpm_limit=rpm_limit,
        model_rpm_limit=rpm_limit,
        priority=100,
    )
    embedder = _build_embedder(model_name, settings.gemini_api_key)

    all_vectors: list[list[float]] = []
    for i in range(0, len(texts), rpm_limit):
        sub_batch = texts[i : i + rpm_limit]
        all_vectors.extend(await _embed_batch(embedder, spec, sub_batch))
    return all_vectors
