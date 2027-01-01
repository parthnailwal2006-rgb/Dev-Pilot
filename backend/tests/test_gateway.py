from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.gateway.rate_limiter import HierarchicalRateLimiter
from app.gateway.registry import ModelSpec, build_chat_registry, select_candidates


def _make_fake_pool(fetchall_result=None):
    cur = MagicMock()
    cur.execute = AsyncMock()
    cur.fetchall = AsyncMock(return_value=fetchall_result if fetchall_result is not None else [])
    cur.__aenter__ = AsyncMock(return_value=cur)
    cur.__aexit__ = AsyncMock(return_value=None)

    tx = MagicMock()
    tx.__aenter__ = AsyncMock(return_value=tx)
    tx.__aexit__ = AsyncMock(return_value=None)

    conn = MagicMock()
    conn.cursor = MagicMock(return_value=cur)
    conn.transaction = MagicMock(return_value=tx)
    conn.__aenter__ = AsyncMock(return_value=conn)
    conn.__aexit__ = AsyncMock(return_value=None)

    pool = MagicMock()
    pool.connection = MagicMock(return_value=conn)
    return pool, cur


def test_build_chat_registry_and_select_candidates():
    with (
        patch("app.gateway.registry.settings.groq_api_key", "gsk_test"),
        patch("app.gateway.registry.settings.nvidia_api_key", "nvapi-test"),
        patch("app.gateway.registry.settings.openrouter_api_key", "sk-or-test"),
    ):
        registry = build_chat_registry()
        assert len(registry) == 9
        assert registry[0].provider == "groq"
        assert all("gemma" not in m.model_id.lower() for m in registry)

        code_candidates = select_candidates("code", {"tool_calling", "structured_output"})
        assert [c.provider for c in code_candidates[:3]] == ["groq", "nvidia", "openrouter"]
        from app.gateway.registry import settings as reg_settings

        assert code_candidates[0].model_id == reg_settings.groq_model_code
        assert code_candidates[1].model_id == reg_settings.nvidia_model_3
        assert code_candidates[2].model_id == reg_settings.openrouter_model_code

        impossible = select_candidates("fast", {"nonexistent_capability"})
        assert impossible == []


@pytest.mark.asyncio
async def test_rate_limiter_per_model_and_account_caps():
    limiter = HierarchicalRateLimiter()
    m1 = ModelSpec(
        provider="nvidia",
        model_id="model-1",
        role_tier="reasoning",
        capabilities=frozenset({"tool_calling"}),
        account_group="nvidia_default",
        account_rpm_limit=40,
        model_rpm_limit=13,
        priority=21,
    )
    m2 = ModelSpec(
        provider="nvidia",
        model_id="model-2",
        role_tier="reasoning",
        capabilities=frozenset({"tool_calling"}),
        account_group="nvidia_default",
        account_rpm_limit=40,
        model_rpm_limit=13,
        priority=22,
    )
    m3 = ModelSpec(
        provider="nvidia",
        model_id="model-3",
        role_tier="code",
        capabilities=frozenset({"tool_calling"}),
        account_group="nvidia_default",
        account_rpm_limit=40,
        model_rpm_limit=13,
        priority=23,
    )
    m4 = ModelSpec(
        provider="nvidia",
        model_id="model-4",
        role_tier="code",
        capabilities=frozenset({"tool_calling"}),
        account_group="nvidia_default",
        account_rpm_limit=40,
        model_rpm_limit=13,
        priority=24,
    )

    # First 13 calls on m1 succeed; calls 14 and 15 fail per-model cap
    for _ in range(13):
        assert await limiter.can_attempt(m1) is True
    assert await limiter.can_attempt(m1) is False
    assert await limiter.can_attempt(m1) is False

    # m2 still succeeds up to 13 calls (total 26)
    for _ in range(13):
        assert await limiter.can_attempt(m2) is True
    assert await limiter.can_attempt(m2) is False

    # m3 succeeds up to 13 calls (total 39)
    for _ in range(13):
        assert await limiter.can_attempt(m3) is True

    # m4 succeeds once (total 40 = account cap), then fails account cap
    assert await limiter.can_attempt(m4) is True
    assert await limiter.can_attempt(m4) is False


@pytest.mark.asyncio
async def test_rate_limiter_cooldown_blocks_attempt():
    limiter = HierarchicalRateLimiter()
    spec = ModelSpec(
        provider="groq",
        model_id="llama-3.1-8b-instant",
        role_tier="fast",
        capabilities=frozenset({"tool_calling"}),
        account_group="groq_default",
        account_rpm_limit=30,
        model_rpm_limit=30,
        priority=10,
    )
    await limiter.mark_cooldown(spec, 30.0)
    assert await limiter.can_attempt(spec) is False


@pytest.mark.asyncio
async def test_rate_limiter_daily_quota_persistence():
    limiter = HierarchicalRateLimiter()
    spec = ModelSpec(
        provider="groq",
        model_id="llama-3.3-70b-versatile",
        role_tier="reasoning",
        capabilities=frozenset({"tool_calling"}),
        account_group="groq_default",
        account_rpm_limit=30,
        model_rpm_limit=30,
        priority=10,
    )

    future = datetime.now(UTC) + timedelta(hours=2)
    pool, cur = _make_fake_pool(fetchall_result=[(spec.model_id, future, 10)])
    with patch("app.gateway.rate_limiter.get_pool", return_value=pool):
        assert await limiter.is_daily_exhausted(spec) is True
        await limiter.mark_daily_exhausted(spec, future)
        await limiter.record_usage(spec, tokens=123)

    assert cur.execute.await_count == 3


@pytest.mark.asyncio
async def test_openrouter_account_rpd_and_failed_request_tracking():
    from app.core.errors import AppError
    from app.gateway import gateway

    or_spec = ModelSpec(
        provider="openrouter",
        model_id="z-ai/glm-5.3:free",
        role_tier="code",
        capabilities=frozenset({"tool_calling", "structured_output"}),
        account_group="openrouter_free",
        account_rpm_limit=20,
        model_rpm_limit=20,
        priority=31,
    )

    pool, _ = _make_fake_pool(fetchall_result=[("__account__", None, 50)])
    limiter = HierarchicalRateLimiter()
    with patch("app.gateway.rate_limiter.get_pool", return_value=pool):
        assert await limiter.is_daily_exhausted(or_spec) is True

    class BalanceErr(Exception):
        status_code = 402

    assert gateway._classify_error(BalanceErr("negative balance")) == ("daily_exhausted", None)

    client = MagicMock()
    client.ainvoke = AsyncMock(side_effect=BalanceErr("402 insufficient credits"))
    limiter.is_daily_exhausted = AsyncMock(return_value=False)  # type: ignore[method-assign]
    limiter.record_usage = AsyncMock()  # type: ignore[method-assign]
    limiter.mark_daily_exhausted = AsyncMock()  # type: ignore[method-assign]

    with (
        patch("app.gateway.gateway.select_candidates", return_value=[or_spec]),
        patch("app.gateway.gateway.rate_limiter", limiter),
        patch("app.gateway.gateway._build_client", return_value=client),
        pytest.raises(AppError) as exc_info,
    ):
        await gateway.invoke_chat(["fix bug"], role_tier="code")

    assert exc_info.value.code == "LLM_EXHAUSTED"
    limiter.record_usage.assert_awaited_once_with(or_spec, tokens=0)
    limiter.mark_daily_exhausted.assert_awaited_once()
    assert limiter.mark_daily_exhausted.call_args.kwargs["account_wide"] is True


@pytest.mark.asyncio
async def test_gateway_429_falls_back_to_nvidia_without_sleeping():
    from app.gateway import gateway

    groq_spec = ModelSpec(
        provider="groq",
        model_id="llama-3.3-70b-versatile",
        role_tier="reasoning",
        capabilities=frozenset({"tool_calling", "structured_output"}),
        account_group="groq_default",
        account_rpm_limit=30,
        model_rpm_limit=30,
        priority=10,
    )
    nvidia_spec = ModelSpec(
        provider="nvidia",
        model_id="meta/llama-3.1-70b-instruct",
        role_tier="reasoning",
        capabilities=frozenset({"tool_calling", "structured_output"}),
        account_group="nvidia_default",
        account_rpm_limit=40,
        model_rpm_limit=13,
        priority=21,
    )

    class RateLimitErr(Exception):
        status_code = 429

    groq_client = MagicMock()
    groq_client.ainvoke = AsyncMock(side_effect=RateLimitErr("429 Too Many Requests"))

    nvidia_resp = MagicMock()
    nvidia_resp.usage_metadata = {"total_tokens": 42}
    nvidia_client = MagicMock()
    nvidia_client.ainvoke = AsyncMock(return_value=nvidia_resp)

    limiter = HierarchicalRateLimiter()
    limiter.is_daily_exhausted = AsyncMock(return_value=False)  # type: ignore[method-assign]
    limiter.record_usage = AsyncMock()  # type: ignore[method-assign]

    sleep_mock = AsyncMock()
    with (
        patch("app.gateway.gateway.select_candidates", return_value=[groq_spec, nvidia_spec]),
        patch("app.gateway.gateway.rate_limiter", limiter),
        patch("app.gateway.gateway._build_client", side_effect=[groq_client, nvidia_client]),
        patch("app.gateway.gateway.asyncio.sleep", sleep_mock),
    ):
        result, meta = await gateway.invoke_chat(["hello"], role_tier="reasoning")

    assert result is nvidia_resp
    assert meta == {"provider": "nvidia", "model": "meta/llama-3.1-70b-instruct", "retry_count": 0}
    sleep_mock.assert_not_awaited()
    assert groq_client.ainvoke.await_count == 1
    assert nvidia_client.ainvoke.await_count == 1
    # Verify per-model cooldown was applied to the rate-limited Groq model, not NVIDIA
    assert await limiter.can_attempt(groq_spec) is False
    limiter.record_usage.assert_awaited_once_with(nvidia_spec, tokens=42)


@pytest.mark.asyncio
async def test_gateway_all_providers_429_exhausts_retry_budget_and_cools_down():
    from app.core.errors import AppError
    from app.gateway import gateway

    groq_spec = ModelSpec(
        provider="groq",
        model_id="llama-3.3-70b-versatile",
        role_tier="reasoning",
        capabilities=frozenset({"tool_calling"}),
        account_group="groq_default",
        account_rpm_limit=30,
        model_rpm_limit=30,
        priority=10,
    )
    nvidia_spec = ModelSpec(
        provider="nvidia",
        model_id="meta/llama-3.1-70b-instruct",
        role_tier="reasoning",
        capabilities=frozenset({"tool_calling"}),
        account_group="nvidia_default",
        account_rpm_limit=40,
        model_rpm_limit=13,
        priority=21,
    )

    class RateLimitErr(Exception):
        status_code = 429

    c1 = MagicMock()
    c1.ainvoke = AsyncMock(side_effect=RateLimitErr("429 groq"))
    c2 = MagicMock()
    c2.ainvoke = AsyncMock(side_effect=RateLimitErr("429 nvidia"))

    limiter = HierarchicalRateLimiter()
    limiter.is_daily_exhausted = AsyncMock(return_value=False)  # type: ignore[method-assign]
    limiter.record_usage = AsyncMock()  # type: ignore[method-assign]

    with (
        patch("app.gateway.gateway.select_candidates", return_value=[groq_spec, nvidia_spec]),
        patch("app.gateway.gateway.rate_limiter", limiter),
        patch("app.gateway.gateway._build_client", side_effect=[c1, c2]),
        patch("app.gateway.gateway.settings.llm_max_retry_seconds", 0.05),
        patch("app.gateway.gateway.asyncio.sleep", AsyncMock()),
        pytest.raises(AppError) as exc_info,
    ):
        await gateway.invoke_chat(["hello"], role_tier="reasoning")

    assert exc_info.value.code == "LLM_EXHAUSTED"
    assert c1.ainvoke.await_count == 1
    assert c2.ainvoke.await_count == 1
    assert await limiter.can_attempt(groq_spec) is False
    assert await limiter.can_attempt(nvidia_spec) is False


@pytest.mark.asyncio
async def test_gateway_401_fails_fast_without_retry():
    from app.core.errors import AppError
    from app.gateway import gateway

    groq_spec = ModelSpec(
        provider="groq",
        model_id="llama-3.3-70b-versatile",
        role_tier="reasoning",
        capabilities=frozenset({"tool_calling"}),
        account_group="groq_default",
        account_rpm_limit=30,
        model_rpm_limit=30,
        priority=10,
    )

    class AuthErr(Exception):
        status_code = 401

    client = MagicMock()
    client.ainvoke = AsyncMock(side_effect=AuthErr("invalid api key"))

    limiter = HierarchicalRateLimiter()
    limiter.is_daily_exhausted = AsyncMock(return_value=False)  # type: ignore[method-assign]

    with (
        patch("app.gateway.gateway.select_candidates", return_value=[groq_spec]),
        patch("app.gateway.gateway.rate_limiter", limiter),
        patch("app.gateway.gateway._build_client", return_value=client),
        pytest.raises(AppError) as exc_info,
    ):
        await gateway.invoke_chat(["hello"])

    assert exc_info.value.code == "LLM_NON_RETRYABLE"
    assert exc_info.value.status_code == 502
    assert client.ainvoke.await_count == 1


def test_gateway_error_classification_word_boundary():
    from app.gateway.gateway import _classify_error

    kind, _ = _classify_error(Exception("upstream error near max_tokens 4000"))
    assert kind == "transient"


@pytest.mark.asyncio
async def test_gateway_embed_texts_empty_and_success():
    from app.gateway import gateway

    assert await gateway.embed_texts([]) == []

    fake_embedder = MagicMock()
    fake_embedder.aembed_documents = AsyncMock(return_value=[[0.1, 0.2]])
    limiter = HierarchicalRateLimiter()
    limiter.is_daily_exhausted = AsyncMock(return_value=False)  # type: ignore[method-assign]
    limiter.record_usage = AsyncMock()  # type: ignore[method-assign]

    with (
        patch("app.gateway.gateway.settings.gemini_api_key", "AIza-test"),
        patch("app.gateway.gateway.GoogleGenerativeAIEmbeddings", return_value=fake_embedder),
        patch("app.gateway.gateway.rate_limiter", limiter),
    ):
        vectors = await gateway.embed_texts(["hello"])

    assert vectors == [[0.1, 0.2]]
    fake_embedder.aembed_documents.assert_awaited_once_with(
        ["hello"], output_dimensionality=gateway.EMBEDDING_DIMENSION
    )
    limiter.record_usage.assert_awaited_once()


def test_classify_error_does_not_match_tpd_or_rpd_substrings():
    from app.gateway.gateway import _classify_error

    kind, _ = _classify_error(RuntimeError("upstream httpd 502 error"))
    assert kind != "daily_exhausted"


@pytest.mark.asyncio
async def test_invoke_chat_fails_fast_when_all_candidates_daily_exhausted():
    from app.core.errors import AppError
    from app.gateway import gateway

    groq_spec = ModelSpec(
        provider="groq",
        model_id="llama-3.3-70b-versatile",
        role_tier="reasoning",
        capabilities=frozenset({"tool_calling"}),
        account_group="groq_default",
        account_rpm_limit=30,
        model_rpm_limit=30,
        priority=10,
    )

    limiter = HierarchicalRateLimiter()
    limiter.is_daily_exhausted = AsyncMock(return_value=True)  # type: ignore[method-assign]
    sleep_mock = AsyncMock()

    with (
        patch("app.gateway.gateway.select_candidates", return_value=[groq_spec]),
        patch("app.gateway.gateway.rate_limiter", limiter),
        patch("app.gateway.gateway.asyncio.sleep", sleep_mock),
        pytest.raises(AppError) as exc_info,
    ):
        await gateway.invoke_chat(["hello"])

    assert exc_info.value.code == "LLM_EXHAUSTED"
    sleep_mock.assert_not_awaited()


@pytest.mark.asyncio
async def test_gateway_timeout_is_transient_and_falls_back():
    import asyncio

    from app.gateway import gateway

    groq_spec = ModelSpec(
        provider="groq",
        model_id="slow-model",
        role_tier="reasoning",
        capabilities=frozenset({"tool_calling"}),
        account_group="groq_default",
        account_rpm_limit=30,
        model_rpm_limit=30,
        priority=10,
    )
    nvidia_spec = ModelSpec(
        provider="nvidia",
        model_id="fast-fallback",
        role_tier="reasoning",
        capabilities=frozenset({"tool_calling"}),
        account_group="nvidia_default",
        account_rpm_limit=40,
        model_rpm_limit=13,
        priority=20,
    )

    assert gateway._classify_error(TimeoutError("timed out")) == ("transient", None)

    async def slow_invoke(_messages):
        await asyncio.sleep(1.0)
        return MagicMock()

    fast_resp = MagicMock()
    fast_resp.usage_metadata = {"total_tokens": 11}
    slow_client = MagicMock()
    slow_client.ainvoke = AsyncMock(side_effect=slow_invoke)
    fast_client = MagicMock()
    fast_client.ainvoke = AsyncMock(return_value=fast_resp)

    limiter = HierarchicalRateLimiter()
    limiter.is_daily_exhausted = AsyncMock(return_value=False)  # type: ignore[method-assign]
    limiter.record_usage = AsyncMock()  # type: ignore[method-assign]

    with (
        patch("app.gateway.gateway.select_candidates", return_value=[groq_spec, nvidia_spec]),
        patch("app.gateway.gateway.rate_limiter", limiter),
        patch("app.gateway.gateway._build_client", side_effect=[slow_client, fast_client]),
        patch("app.gateway.gateway.settings.llm_request_timeout_seconds", 0.05),
    ):
        result, meta = await gateway.invoke_chat(["hello"], role_tier="reasoning")

    assert result is fast_resp
    assert meta["provider"] == "nvidia"
    limiter.record_usage.assert_awaited_once_with(nvidia_spec, tokens=11)


def test_embedder_client_is_cached_and_cleared():
    from app.gateway import gateway

    gateway.clear_client_cache()
    with patch("app.gateway.gateway.GoogleGenerativeAIEmbeddings") as mock_cls:
        mock_cls.side_effect = [MagicMock(), MagicMock()]
        e1 = gateway._build_embedder("text-embedding-004", "key-a")
        e2 = gateway._build_embedder("text-embedding-004", "key-a")
        assert e1 is e2
        assert mock_cls.call_count == 1
        gateway.clear_client_cache()
        e3 = gateway._build_embedder("text-embedding-004", "key-a")
        assert e3 is not e1
        assert mock_cls.call_count == 2


def test_classify_error_parses_gemini_grpc_retry_delay():
    from app.gateway import gateway

    grpc_msg = (
        "429 You exceeded your current quota. "
        "Please retry in 47.671218998s. retry_delay { seconds: 47 }"
    )
    kind, retry_after = gateway._classify_error(Exception(grpc_msg))
    assert kind == "rate_limit"
    assert retry_after == pytest.approx(47.671218998)

    proto_only = "429 RESOURCE_EXHAUSTED retry_delay {\n  seconds: 19\n}"
    kind2, retry_after2 = gateway._classify_error(Exception(proto_only))
    assert kind2 == "rate_limit"
    assert retry_after2 == pytest.approx(19.0)


@pytest.mark.asyncio
async def test_rate_limiter_counts_embedding_chunk_batches():
    spec = ModelSpec(
        provider="gemini",
        model_id="gemini-embedding-2",
        role_tier="embedding",
        capabilities=frozenset({"embedding"}),
        account_group="gemini",
        account_rpm_limit=90,
        model_rpm_limit=90,
        priority=100,
    )
    limiter = HierarchicalRateLimiter()

    assert await limiter.can_attempt(spec, count=32) is True
    assert await limiter.can_attempt(spec, count=32) is True
    # 64 + 32 = 96 > 90 -> denied with non-zero wait time until oldest hits age out.
    assert await limiter.can_attempt(spec, count=32) is False
    wait = await limiter.seconds_until_available(spec, count=32)
    assert 55.0 <= wait <= 60.5
    # Smaller batch that fits (64 + 26 = 90) is still allowed immediately.
    assert await limiter.can_attempt(spec, count=26) is True


@pytest.mark.asyncio
async def test_embed_texts_paces_and_splits_batches_over_rpm_limit():
    from app.core.errors import AppError
    from app.gateway import gateway

    limiter = HierarchicalRateLimiter()
    limiter.is_daily_exhausted = AsyncMock(return_value=False)  # type: ignore[method-assign]
    limiter.record_usage = AsyncMock()  # type: ignore[method-assign]

    async def _fake_embed(texts, output_dimensionality=768):
        return [[float(output_dimensionality)] for _ in texts]

    embedder = MagicMock()
    embedder.aembed_documents = AsyncMock(side_effect=_fake_embed)
    fake_now = [100.0]

    async def _fake_sleep(seconds: float) -> None:
        fake_now[0] += seconds

    with (
        patch("app.gateway.gateway.rate_limiter", limiter),
        patch("app.gateway.gateway._build_embedder", return_value=embedder),
        patch("app.gateway.gateway.settings.gemini_api_key", "fake-key"),
        patch("app.gateway.gateway.settings.embedding_rpm_limit", 4),
        patch("app.gateway.gateway.settings.embedding_max_retry_seconds", 10.0),
        patch("app.gateway.gateway.time.monotonic", side_effect=lambda: fake_now[0]),
        patch("app.gateway.rate_limiter.time.monotonic", side_effect=lambda: fake_now[0]),
        patch("app.gateway.gateway.asyncio.sleep", side_effect=_fake_sleep) as sleep_mock,
        pytest.raises(AppError) as exc_info,
    ):
        await gateway.embed_texts(["a", "b", "c", "d", "e"])

    assert exc_info.value.code == "EMBEDDING_EXHAUSTED"
    assert embedder.aembed_documents.await_count == 1
    assert sleep_mock.await_count == 1


@pytest.mark.asyncio
async def test_embed_texts_waits_for_grpc_retry_delay_and_uses_dedicated_budget():
    from app.gateway import gateway

    limiter = HierarchicalRateLimiter()
    limiter.is_daily_exhausted = AsyncMock(return_value=False)  # type: ignore[method-assign]
    limiter.record_usage = AsyncMock()  # type: ignore[method-assign]

    embedder = MagicMock()
    embedder.aembed_documents = AsyncMock(
        side_effect=[
            Exception("429 quota exceeded. Please retry in 47.5s."),
            [[0.1] * 768, [0.2] * 768],
        ]
    )
    fake_now = [200.0]

    async def _fake_sleep(seconds: float) -> None:
        fake_now[0] += seconds

    with (
        patch("app.gateway.gateway.rate_limiter", limiter),
        patch("app.gateway.gateway._build_embedder", return_value=embedder),
        patch("app.gateway.gateway.settings.gemini_api_key", "fake-key"),
        patch("app.gateway.gateway.settings.llm_max_retry_seconds", 1.0),
        patch("app.gateway.gateway.settings.embedding_max_retry_seconds", 300.0),
        patch("app.gateway.gateway._jitter", return_value=0.5),
        patch("app.gateway.gateway.time.monotonic", side_effect=lambda: fake_now[0]),
        patch("app.gateway.rate_limiter.time.monotonic", side_effect=lambda: fake_now[0]),
        patch("app.gateway.gateway.asyncio.sleep", side_effect=_fake_sleep) as sleep_mock,
    ):
        vectors = await gateway.embed_texts(["chunk1", "chunk2"])

    assert len(vectors) == 2
    assert embedder.aembed_documents.await_count == 2
    # Must honor parsed 47.5s + 0.5s jitter, NOT truncate to llm_max_retry_seconds (1.0s)!
    sleep_mock.assert_awaited_once_with(pytest.approx(48.0, abs=0.1))
