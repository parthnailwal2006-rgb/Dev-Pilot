import asyncio
import time
from collections import deque
from datetime import UTC, datetime

from app.core.config import settings
from app.db.pool import get_pool
from app.gateway.registry import ModelSpec


class HierarchicalRateLimiter:
    """In-process RPM sliding windows (account + model) + Neon daily quota tracking (ADR-001, ADR-004)."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._account_hits: dict[str, deque[float]] = {}
        self._model_hits: dict[str, deque[float]] = {}
        self._cooldown_until: dict[str, float] = {}

    def _model_key(self, spec: ModelSpec) -> str:
        return f"{spec.provider}:{spec.model_id}"

    def _prune(self, dq: deque[float], now: float, window: float = 60.0) -> None:
        while dq and now - dq[0] >= window:
            dq.popleft()

    async def mark_cooldown(self, spec: ModelSpec, seconds: float) -> None:
        """Place a specific model into cooldown for at least `seconds`."""
        async with self._lock:
            self._cooldown_until[self._model_key(spec)] = max(
                self._cooldown_until.get(self._model_key(spec), 0.0),
                time.monotonic() + seconds,
            )

    async def can_attempt(self, spec: ModelSpec, *, count: int = 1) -> bool:
        """Reserve ``count`` RPM slots if not cooling and within account + per-model limits.

        Timestamps are intentionally retained on downstream network/API failures (fail-closed)
        because ambiguous errors like timeouts may still have counted against provider RPM.
        """
        cost = max(1, count)
        now = time.monotonic()
        mkey = self._model_key(spec)
        async with self._lock:
            if self._cooldown_until.get(mkey, 0.0) > now:
                return False
            acc_q = self._account_hits.setdefault(spec.account_group, deque())
            mod_q = self._model_hits.setdefault(mkey, deque())
            self._prune(acc_q, now)
            self._prune(mod_q, now)
            if len(acc_q) + cost > spec.account_rpm_limit or len(mod_q) + cost > spec.model_rpm_limit:
                return False
            now_hits = [now] * cost
            acc_q.extend(now_hits)
            mod_q.extend(now_hits)
            return True

    async def seconds_until_available(self, spec: ModelSpec, *, count: int = 1) -> float:
        """Return seconds until ``spec`` leaves cooldown and has ``count`` RPM slots available."""
        cost = max(1, count)
        now = time.monotonic()
        mkey = self._model_key(spec)
        async with self._lock:
            cooldown_wait = max(0.0, self._cooldown_until.get(mkey, 0.0) - now)
            acc_q = self._account_hits.get(spec.account_group)
            mod_q = self._model_hits.get(mkey)
            acc_wait = 0.0
            if acc_q is not None:
                self._prune(acc_q, now)
                acc_overflow = len(acc_q) + cost - spec.account_rpm_limit
                if acc_overflow > 0 and acc_q:
                    acc_idx = min(acc_overflow - 1, len(acc_q) - 1)
                    acc_wait = max(0.0, 60.0 - (now - acc_q[acc_idx]))
            mod_wait = 0.0
            if mod_q is not None:
                self._prune(mod_q, now)
                mod_overflow = len(mod_q) + cost - spec.model_rpm_limit
                if mod_overflow > 0 and mod_q:
                    mod_idx = min(mod_overflow - 1, len(mod_q) - 1)
                    mod_wait = max(0.0, 60.0 - (now - mod_q[mod_idx]))
            return max(cooldown_wait, acc_wait, mod_wait)

    async def is_daily_exhausted(self, spec: ModelSpec) -> bool:
        """Return True if the model (or shared OpenRouter account pool) is daily-exhausted in Neon."""
        model_ids = [spec.model_id]
        if spec.account_group == "openrouter_free":
            model_ids.append("__account__")
        async with get_pool().connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                SELECT model_id, exhausted_until, requests_used FROM quota_usage
                WHERE provider = %s AND model_id = ANY(%s) AND usage_date = (NOW() AT TIME ZONE 'UTC')::date;
                """,
                (spec.provider, model_ids),
            )
            rows = await cur.fetchall()
        now = datetime.now(UTC)
        for row in rows:
            if row[1] is not None and row[1] > now:
                return True
            if (
                spec.account_group == "openrouter_free"
                and row[0] == "__account__"
                and int(row[2] or 0) >= settings.openrouter_account_rpd_limit
            ):
                return True
        return False

    async def mark_daily_exhausted(
        self,
        spec: ModelSpec,
        until: datetime,
        *,
        account_wide: bool = False,
    ) -> None:
        """Persist daily quota exhaustion timestamp in Neon (optionally account-wide)."""
        target_model = "__account__" if account_wide or spec.account_group == "openrouter_free" else spec.model_id
        async with get_pool().connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO quota_usage (provider, model_id, usage_date, exhausted_until)
                VALUES (%s, %s, (NOW() AT TIME ZONE 'UTC')::date, %s)
                ON CONFLICT (provider, model_id, usage_date) DO UPDATE
                SET exhausted_until = EXCLUDED.exhausted_until;
                """,
                (spec.provider, target_model, until),
            )

    async def record_usage(self, spec: ModelSpec, tokens: int) -> None:
        """Increment daily request and token counters in Neon (also tracks OpenRouter account total)."""
        target_ids = [spec.model_id]
        if spec.account_group == "openrouter_free":
            target_ids.append("__account__")
        async with get_pool().connection() as conn, conn.transaction(), conn.cursor() as cur:
            for target_id in target_ids:
                await cur.execute(
                    """
                    INSERT INTO quota_usage (provider, model_id, usage_date, requests_used, tokens_used)
                    VALUES (%s, %s, (NOW() AT TIME ZONE 'UTC')::date, 1, %s)
                    ON CONFLICT (provider, model_id, usage_date) DO UPDATE SET
                        requests_used = quota_usage.requests_used + 1,
                        tokens_used = quota_usage.tokens_used + EXCLUDED.tokens_used;
                    """,
                    (spec.provider, target_id, max(tokens, 0)),
                )


rate_limiter = HierarchicalRateLimiter()
