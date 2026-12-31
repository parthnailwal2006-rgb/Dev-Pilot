"""Authenticated runner & UI WebSocket bridge with lease fencing and reconciliation (Phase 10)."""

from __future__ import annotations

import asyncio
import json
import logging
from collections import OrderedDict
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal
from urllib.parse import urlparse
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, WebSocket, WebSocketDisconnect
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, field_validator

from app.core.config import settings
from app.core.errors import AppError
from app.core.security import (
    decrypt_token,
    extract_session_from_ws,
    get_current_session,
    verify_runner_bearer,
)
from app.db.pool import get_pool
from app.graph.testing_subgraph import signal_run_jobs_updated
from app.mcp.github_read import (
    create_github_client,
    get_file_content,
    get_repo_archive_files,
)
from app.mcp.patch_applier import apply_file_patch, parse_unified_diff
from app.rag.chunker import should_index_file
from app.ws.hub import hub

logger = logging.getLogger(__name__)

router = APIRouter(tags=["runner"])

HEARTBEAT_OFFLINE_SECONDS = 45
LEASE_DURATION_SECONDS = 60
INFRA_RETRY_BASE_SECONDS = 15
INFRA_RETRY_MAX_SECONDS = 120
DEFAULT_RUNNER_ID = "windows-local-1"
MAX_JOB_LOG_BYTES = 8192
MAX_RUN_OWNER_CACHE = 512
_run_owner_cache: dict[str, str] = {}


async def _get_run_owner_id(run_id: str) -> str | None:
    """Resolve the owning user_id for a run_id from cache or PostgreSQL."""
    try:
        normalized = str(UUID(run_id))
    except (ValueError, TypeError):
        return None
    cached = _run_owner_cache.get(normalized)
    if cached:
        return cached
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute("SELECT user_id FROM runs WHERE id = %s;", (normalized,))
        row = await cur.fetchone()
    if row is None or not row[0]:
        return None
    owner_id = str(row[0])
    if len(_run_owner_cache) >= MAX_RUN_OWNER_CACHE:
        _run_owner_cache.pop(next(iter(_run_owner_cache)), None)
    _run_owner_cache[normalized] = owner_id
    return owner_id
MAX_WORKSPACE_FILES = 200
MAX_WORKSPACE_FILE_BYTES = 200_000
MAX_WORKSPACE_TOTAL_BYTES = 8_000_000
MAX_RESULT_JSON_BYTES = 1_048_576  # 1 MiB cap on runner result_json payload
MAX_WORKSPACE_CACHE_ENTRIES = 4

# Bounded immutable cache keyed by (full_name, commit_sha) so parallel jobs in a run share one archive fetch.
_workspace_snapshot_cache: OrderedDict[tuple[str, str], tuple[dict[str, str], bool]] = OrderedDict()

TERMINAL_JOB_STATUSES = frozenset({"completed", "failed", "cancelled", "expired"})


def _normalize_origin(raw: str | None) -> tuple[str, str, int | None] | None:
    if not raw or not isinstance(raw, str):
        return None
    parsed = urlparse(raw.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return None
    port = parsed.port
    if port is None:
        port = 443 if parsed.scheme == "https" else 80
    return (parsed.scheme.lower(), parsed.hostname.lower(), port)


def _is_allowed_ws_origin(origin_header: str | None) -> bool:
    """Reject missing or cross-origin WebSocket upgrades (CSWSH defense)."""
    actual = _normalize_origin(origin_header)
    expected = _normalize_origin(settings.frontend_origin)
    return actual is not None and expected is not None and actual == expected


def _sanitize_job_log_event(msg: dict[str, Any]) -> dict[str, Any] | None:
    """Validate required fields and cap payload size on incoming job.log frames."""
    run_id = msg.get("run_id")
    if not isinstance(run_id, str) or not run_id.strip() or len(run_id) > 128:
        return None
    raw_text = msg.get("line") if isinstance(msg.get("line"), str) else msg.get("message")
    if not isinstance(raw_text, str):
        return None

    encoded = raw_text.encode("utf-8")
    truncated = len(encoded) > MAX_JOB_LOG_BYTES
    if truncated:
        safe_text = encoded[:MAX_JOB_LOG_BYTES].decode("utf-8", errors="ignore")
    else:
        safe_text = raw_text

    sanitized: dict[str, Any] = {
        "type": "job.log",
        "run_id": run_id.strip(),
        "line": safe_text,
        "message": safe_text,
    }
    if truncated:
        sanitized["truncated"] = True
    job_id = msg.get("job_id")
    if isinstance(job_id, str) and len(job_id) <= 128:
        sanitized["job_id"] = job_id
    stream = msg.get("stream")
    if stream in {"stdout", "stderr", "system"}:
        sanitized["stream"] = stream
    level = msg.get("level")
    if level in {"info", "warn", "warning", "error", "debug"}:
        sanitized["level"] = level
    return sanitized


class JobStartBody(BaseModel):
    idempotency_key: str = Field(min_length=1, max_length=256)
    fencing_token: int = Field(ge=1)
    container_name: str | None = Field(default=None, max_length=128)


class JobResultBody(BaseModel):
    idempotency_key: str = Field(min_length=1, max_length=256)
    fencing_token: int = Field(ge=1)
    status: Literal["completed", "failed", "infra_error"]
    exit_code: int = -1
    result_json: dict[str, Any] = Field(default_factory=dict)
    error_code: str | None = Field(default=None, max_length=64)
    error_message: str | None = Field(default=None, max_length=1000)
    retryable: bool = False

    @field_validator("result_json")
    @classmethod
    def validate_result_json_size(cls, value: dict[str, Any]) -> dict[str, Any]:
        encoded_size = len(json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
        if encoded_size > MAX_RESULT_JSON_BYTES:
            raise ValueError(
                f"result_json exceeds maximum allowed size of {MAX_RESULT_JSON_BYTES} bytes."
            )
        return value


class SyncJobItem(BaseModel):
    job_id: str = Field(min_length=1, max_length=64)
    idempotency_key: str = Field(min_length=1, max_length=256)
    fencing_token: int = Field(ge=0)
    state: Literal["running", "completed_pending_upload", "missing_container"] = "running"
    container_name: str | None = Field(default=None, max_length=128)


class RunnerSyncBody(BaseModel):
    runner_id: str = Field(min_length=1, max_length=128)
    docker_healthy: bool = False
    active_job_ids: list[str] = Field(default_factory=list, max_length=100)
    jobs: list[SyncJobItem] = Field(default_factory=list, max_length=100)


def _parse_valid_uuids(raw_ids: list[str]) -> list[str]:
    """Keep only syntactically valid UUID strings so one bad ID never aborts SQL."""
    valid: list[str] = []
    for raw in raw_ids:
        try:
            valid.append(str(UUID(str(raw))))
        except (ValueError, TypeError, AttributeError):
            logger.warning("Ignoring invalid job UUID from runner payload: %r", raw)
    return valid


def _compute_infra_retry_delay(attempt_count: int) -> int:
    """Bounded exponential backoff for transient Docker infrastructure failures."""
    return min(INFRA_RETRY_MAX_SECONDS, INFRA_RETRY_BASE_SECONDS * (2 ** max(0, attempt_count - 1)))


async def _upsert_runner_state(runner_id: str, docker_healthy: bool, active_ids: list[str]) -> None:
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            INSERT INTO runner_state (runner_id, docker_healthy, active_job_ids, last_heartbeat_at)
            VALUES (%s, %s, %s, NOW())
            ON CONFLICT (runner_id) DO UPDATE SET
                docker_healthy = EXCLUDED.docker_healthy,
                active_job_ids = EXCLUDED.active_job_ids,
                last_heartbeat_at = NOW();
            """,
            (runner_id, docker_healthy, Jsonb(active_ids)),
        )


async def _renew_owned_leases(runner_id: str, job_ids: list[str]) -> int:
    """Renew leases strictly for jobs currently owned by ``runner_id`` with live leases."""
    valid_ids = _parse_valid_uuids(job_ids)
    if not valid_ids:
        return 0
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            UPDATE execution_jobs
            SET lease_expires_at = NOW() + make_interval(secs => %s),
                updated_at = NOW()
            WHERE id = ANY(%s::uuid[])
              AND lease_owner = %s
              AND status IN ('leased', 'running')
              AND (lease_expires_at IS NULL OR lease_expires_at >= NOW());
            """,
            (LEASE_DURATION_SECONDS, valid_ids, runner_id),
        )
        return cur.rowcount or 0


async def reconcile_runner_sync(payload: RunnerSyncBody) -> dict[str, Any]:
    """Reconcile a runner's reported execution state against Neon safely.

    Enforces fencing tokens and ownership invariants:
    - If a job is terminal (completed/failed/cancelled/expired), tell the runner to ``stop``.
    - If a job's ``fencing_token`` or ``idempotency_key`` no longer matches Neon, it was
      reclaimed by another attempt: tell the runner to ``stop`` (never overwrite!).
    - If ownership matches (or the same runner restarted after lease expiry with no newer
      claimer), safely restore ownership and extend the lease (``keep`` or ``submit_result``).
    """
    valid_active_ids = _parse_valid_uuids(payload.active_job_ids)
    decisions: list[dict[str, str]] = []

    async with get_pool().connection() as conn, conn.transaction(), conn.cursor() as cur:
        await cur.execute(
            """
            INSERT INTO runner_state (runner_id, docker_healthy, active_job_ids, last_heartbeat_at)
            VALUES (%s, %s, %s, NOW())
            ON CONFLICT (runner_id) DO UPDATE SET
                docker_healthy = EXCLUDED.docker_healthy,
                active_job_ids = EXCLUDED.active_job_ids,
                last_heartbeat_at = NOW();
            """,
            (payload.runner_id, payload.docker_healthy, Jsonb(valid_active_ids)),
        )

        # Backwards-compatible lease renewal when runner only reports active_job_ids.
        if not payload.jobs and valid_active_ids:
            await cur.execute(
                """
                UPDATE execution_jobs
                SET lease_expires_at = NOW() + make_interval(secs => %s),
                    updated_at = NOW()
                WHERE id = ANY(%s::uuid[])
                  AND lease_owner = %s
                  AND status IN ('leased', 'running')
                  AND (lease_expires_at IS NULL OR lease_expires_at >= NOW());
                """,
                (LEASE_DURATION_SECONDS, valid_active_ids, payload.runner_id),
            )

        for item in payload.jobs:
            try:
                job_uuid = str(UUID(item.job_id))
            except (ValueError, TypeError):
                decisions.append({"job_id": item.job_id, "action": "stop", "reason": "invalid_job_id"})
                continue

            await cur.execute(
                """
                SELECT status, idempotency_key, lease_owner, fencing_token, attempt_count, max_attempts
                FROM execution_jobs
                WHERE id = %s
                FOR UPDATE;
                """,
                (job_uuid,),
            )
            row = await cur.fetchone()
            if row is None:
                decisions.append({"job_id": job_uuid, "action": "stop", "reason": "not_found"})
                continue

            db_status, db_idem, db_owner, db_token, attempt_count, max_attempts = row

            if db_status in TERMINAL_JOB_STATUSES:
                decisions.append({"job_id": job_uuid, "action": "stop", "reason": f"terminal_{db_status}"})
                continue

            if db_idem != item.idempotency_key:
                decisions.append({"job_id": job_uuid, "action": "stop", "reason": "idempotency_mismatch"})
                continue

            if item.fencing_token != db_token:
                decisions.append({"job_id": job_uuid, "action": "stop", "reason": "stale_fencing_token"})
                continue

            if db_status == "pending" or not isinstance(db_owner, str) or not db_owner:
                decisions.append({"job_id": job_uuid, "action": "stop", "reason": "lease_released"})
                continue

            if db_owner != payload.runner_id:
                decisions.append({"job_id": job_uuid, "action": "stop", "reason": "owned_by_other_runner"})
                continue

            if item.state == "missing_container":
                # Container vanished with no recoverable result: apply retry policy safely.
                if attempt_count < max_attempts:
                    delay_s = _compute_infra_retry_delay(attempt_count)
                    await cur.execute(
                        """
                        UPDATE execution_jobs
                        SET status = 'pending',
                            lease_owner = NULL,
                            lease_expires_at = NULL,
                            fencing_token = fencing_token + 1,
                            retry_after = NOW() + make_interval(secs => %s),
                            error_code = 'CONTAINER_MISSING',
                            last_error_message = 'Container disappeared before result was collected.',
                            updated_at = NOW()
                        WHERE id = %s AND fencing_token = %s;
                        """,
                        (delay_s, job_uuid, db_token),
                    )
                    decisions.append({"job_id": job_uuid, "action": "drop", "reason": "requeued"})
                else:
                    await cur.execute(
                        """
                        UPDATE execution_jobs
                        SET status = 'failed',
                            lease_owner = NULL,
                            lease_expires_at = NULL,
                            error_code = 'CONTAINER_MISSING',
                            last_error_message = 'Container disappeared and max attempts exhausted.',
                            updated_at = NOW()
                        WHERE id = %s AND fencing_token = %s;
                        """,
                        (job_uuid, db_token),
                    )
                    decisions.append({"job_id": job_uuid, "action": "drop", "reason": "max_attempts_exhausted"})
                continue

            # Restore ownership safely because idempotency_key and fencing_token match.
            next_status = "running" if item.state == "running" else db_status
            if next_status == "pending":
                next_status = "leased"

            await cur.execute(
                """
                UPDATE execution_jobs
                SET status = %s,
                    lease_owner = %s,
                    lease_expires_at = NOW() + make_interval(secs => %s),
                    container_name = COALESCE(%s, container_name),
                    updated_at = NOW()
                WHERE id = %s AND fencing_token = %s;
                """,
                (next_status, payload.runner_id, LEASE_DURATION_SECONDS, item.container_name, job_uuid, db_token),
            )

            action = "submit_result" if item.state == "completed_pending_upload" else "keep"
            decisions.append({"job_id": job_uuid, "action": action, "reason": "ownership_verified"})

    return {
        "status": "ok",
        "runner_id": payload.runner_id,
        "decisions": decisions,
    }


@router.get("/api/runner/status")
async def runner_status(_: Annotated[dict, Depends(get_current_session)]) -> dict[str, Any]:
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            "SELECT docker_healthy, active_job_ids, last_heartbeat_at FROM runner_state ORDER BY last_heartbeat_at DESC LIMIT 1;"
        )
        row = await cur.fetchone()
    if row is None:
        return {
            "status": "offline",
            "docker_healthy": False,
            "last_heartbeat_at": None,
            "active_job_ids": [],
        }
    docker_ok, active_job_ids, last_hb = row
    age_s = (datetime.now(UTC) - last_hb).total_seconds()
    if age_s > HEARTBEAT_OFFLINE_SECONDS:
        status = "offline"
    elif not docker_ok:
        status = "docker_unhealthy"
    else:
        status = "online"
    return {
        "status": status,
        "docker_healthy": bool(docker_ok),
        "last_heartbeat_at": last_hb.isoformat(),
        "active_job_ids": active_job_ids or [],
    }


@router.post("/api/runner/sync")
async def sync_runner_state(
    body: RunnerSyncBody,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    if not verify_runner_bearer(authorization):
        raise AppError("UNAUTHORIZED_RUNNER", "Invalid runner token.", 401)
    result = await reconcile_runner_sync(body)
    await hub.broadcast_all_ui(
        {
            "type": "runner.status",
            "status": "online" if body.docker_healthy else "docker_unhealthy",
        }
    )
    return result


@router.post("/api/runner/jobs/claim")
async def claim_job(
    authorization: str | None = Header(default=None),
    x_runner_id: str = Header(default=DEFAULT_RUNNER_ID),
) -> dict[str, Any]:
    if not verify_runner_bearer(authorization):
        raise AppError("UNAUTHORIZED_RUNNER", "Invalid runner token.", 401)
    lease_until = datetime.now(UTC) + timedelta(seconds=LEASE_DURATION_SECONDS)
    expired_run_ids: list[str] = []
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            UPDATE execution_jobs
            SET status = 'expired',
                lease_owner = NULL,
                lease_expires_at = NULL,
                updated_at = NOW()
            WHERE status IN ('leased', 'running')
              AND lease_expires_at < NOW()
              AND attempt_count >= max_attempts
            RETURNING run_id;
            """
        )
        expired_rows = await cur.fetchall()
        expired_run_ids = [str(r[0]) for r in expired_rows if r and r[0] is not None]
        await cur.execute(
            """
            WITH candidate AS (
                SELECT id FROM execution_jobs
                WHERE (
                    (status = 'pending' AND (retry_after IS NULL OR retry_after <= NOW()))
                    OR (status IN ('leased', 'running') AND lease_expires_at < NOW())
                )
                  AND attempt_count < max_attempts
                ORDER BY created_at ASC
                FOR UPDATE SKIP LOCKED
                LIMIT 1
            )
            UPDATE execution_jobs j
            SET status = 'leased',
                lease_owner = %s,
                lease_expires_at = %s,
                attempt_count = j.attempt_count + 1,
                fencing_token = j.fencing_token + 1,
                retry_after = NULL,
                updated_at = NOW()
            FROM candidate c
            WHERE j.id = c.id
            RETURNING j.id, j.run_id, j.idempotency_key, j.job_type, j.payload_json, j.fencing_token, j.attempt_count, j.max_attempts;
            """,
            (x_runner_id, lease_until),
        )
        row = await cur.fetchone()
    for expired_run_id in set(expired_run_ids):
        signal_run_jobs_updated(expired_run_id)
    if row is None:
        return {"job": None}
    return {
        "job": {
            "id": str(row[0]),
            "run_id": str(row[1]),
            "idempotency_key": row[2],
            "job_type": row[3],
            "payload_json": row[4],
            "fencing_token": int(row[5]),
            "attempt_count": int(row[6]),
            "max_attempts": int(row[7]),
        }
    }


@router.post("/api/runner/jobs/{job_id}/start")
async def mark_job_running(
    job_id: UUID,
    body: JobStartBody,
    authorization: str | None = Header(default=None),
    x_runner_id: str = Header(default=DEFAULT_RUNNER_ID),
) -> dict[str, Any]:
    if not verify_runner_bearer(authorization):
        raise AppError("UNAUTHORIZED_RUNNER", "Invalid runner token.", 401)
    job_id_str = str(job_id)
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            UPDATE execution_jobs
            SET status = 'running',
                container_name = COALESCE(%s, container_name),
                lease_expires_at = NOW() + make_interval(secs => %s),
                updated_at = NOW()
            WHERE id = %s
              AND idempotency_key = %s
              AND lease_owner = %s
              AND fencing_token = %s
              AND status IN ('leased', 'running')
              AND (lease_expires_at IS NULL OR lease_expires_at >= NOW())
            RETURNING id;
            """,
            (
                body.container_name,
                LEASE_DURATION_SECONDS,
                job_id_str,
                body.idempotency_key,
                x_runner_id,
                body.fencing_token,
            ),
        )
        row = await cur.fetchone()
    if row is None:
        return {"job_id": job_id_str, "started": False, "reason": "lease_lost_or_terminal"}
    return {"job_id": job_id_str, "started": True}


@router.get("/api/runner/jobs/{job_id}/workspace")
async def get_job_workspace(
    job_id: UUID,
    fencing_token: int = Query(..., ge=1),
    authorization: str | None = Header(default=None),
    x_runner_id: str = Header(default=DEFAULT_RUNNER_ID),
) -> dict[str, Any]:
    """Fetch repository snapshot at commit_sha (with patch_diff applied) for an active leased job."""
    if not verify_runner_bearer(authorization):
        raise AppError("UNAUTHORIZED_RUNNER", "Invalid runner token.", 401)

    job_id_str = str(job_id)
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            SELECT j.status,
                   j.lease_owner,
                   j.fencing_token,
                   j.payload_json,
                   r.full_name,
                   r.last_indexed_sha,
                   u.encrypted_github_token
            FROM execution_jobs j
            JOIN runs rn ON rn.id = j.run_id
            JOIN repositories r ON r.id = rn.repo_id
            JOIN users u ON u.id = rn.user_id
            WHERE j.id = %s
              AND (j.lease_expires_at IS NULL OR j.lease_expires_at >= NOW());
            """,
            (job_id_str,),
        )
        row = await cur.fetchone()

    if row is None:
        raise AppError("JOB_NOT_FOUND", "Execution job not found or lease expired.", 404)

    db_status, db_owner, db_token, payload_json, full_name, last_indexed_sha, encrypted_token = row
    if db_status not in ("leased", "running") or db_owner != x_runner_id:
        raise AppError("LEASE_NOT_OWNED", "Runner does not hold an active lease for this job.", 409)
    if int(fencing_token) != int(db_token):
        raise AppError("STALE_FENCING_TOKEN", "Fencing token does not match active lease.", 409)

    payload = payload_json if isinstance(payload_json, dict) else {}
    target_repo = str(payload.get("full_name") or full_name or "").strip()
    commit_sha = str(payload.get("commit_sha") or last_indexed_sha or "").strip()
    patch_diff = str(payload.get("patch_diff") or "").strip("\r\n")

    if not target_repo or not commit_sha:
        raise AppError(
            "MISSING_WORKSPACE_REF",
            "Missing repository name or indexed commit_sha for workspace materialization.",
            409,
        )

    token = decrypt_token(encrypted_token)
    cache_key = (target_repo, commit_sha)
    cached = _workspace_snapshot_cache.get(cache_key)

    async with create_github_client() as client:
        if cached is not None:
            _workspace_snapshot_cache.move_to_end(cache_key)
            base_files, truncated = cached
            files = dict(base_files)
        else:
            base_files, truncated = await get_repo_archive_files(
                token,
                target_repo,
                commit_sha,
                max_files=MAX_WORKSPACE_FILES,
                max_file_bytes=MAX_WORKSPACE_FILE_BYTES,
                max_total_bytes=MAX_WORKSPACE_TOTAL_BYTES,
                file_filter=should_index_file,
                client=client,
            )
            _workspace_snapshot_cache[cache_key] = (base_files, truncated)
            _workspace_snapshot_cache.move_to_end(cache_key)
            while len(_workspace_snapshot_cache) > MAX_WORKSPACE_CACHE_ENTRIES:
                _workspace_snapshot_cache.popitem(last=False)
            files = dict(base_files)

        patch_applied = False
        if patch_diff:
            patches = parse_unified_diff(patch_diff)
            for patch in patches:
                if patch.is_new_file:
                    files[patch.file_path] = apply_file_patch("", patch)
                    continue
                original = files.get(patch.file_path)
                if original is None:
                    original = await get_file_content(
                        token,
                        target_repo,
                        patch.file_path,
                        ref=commit_sha,
                        client=client,
                    )
                files[patch.file_path] = apply_file_patch(original, patch)
            patch_applied = True

    return {
        "job_id": job_id_str,
        "full_name": target_repo,
        "commit_sha": commit_sha,
        "files": files,
        "patch_applied": patch_applied,
        "truncated": truncated,
    }


@router.post("/api/runner/jobs/{job_id}/result")
async def submit_result(
    job_id: UUID,
    body: JobResultBody,
    authorization: str | None = Header(default=None),
    x_runner_id: str = Header(default=DEFAULT_RUNNER_ID),
) -> dict[str, Any]:
    if not verify_runner_bearer(authorization):
        raise AppError("UNAUTHORIZED_RUNNER", "Invalid runner token.", 401)

    job_id_str = str(job_id)
    run_id_to_wake: str | None = None
    async with get_pool().connection() as conn, conn.transaction(), conn.cursor() as cur:
        await cur.execute(
            """
            SELECT run_id, status, idempotency_key, lease_owner, fencing_token, attempt_count, max_attempts
            FROM execution_jobs
            WHERE id = %s
            FOR UPDATE;
            """,
            (job_id_str,),
        )
        row = await cur.fetchone()
        if row is None:
            return {"job_id": job_id_str, "applied": False, "reason": "not_found"}

        db_run_id, db_status, db_idem, db_owner, db_token, attempt_count, max_attempts = row
        run_id_to_wake = str(db_run_id)

        if db_idem != body.idempotency_key:
            return {"job_id": job_id_str, "applied": False, "reason": "idempotency_mismatch"}

        if db_status in TERMINAL_JOB_STATUSES:
            # Idempotent replay of an already-applied terminal result.
            return {"job_id": job_id_str, "applied": False, "duplicate": True, "reason": f"already_{db_status}"}

        if body.fencing_token != db_token:
            return {"job_id": job_id_str, "applied": False, "reason": "stale_fencing_token"}

        if db_status not in ("leased", "running") or not isinstance(db_owner, str) or db_owner != x_runner_id:
            if db_status == "pending" or not isinstance(db_owner, str) or not db_owner:
                return {"job_id": job_id_str, "applied": False, "reason": "stale_fencing_token"}
            return {"job_id": job_id_str, "applied": False, "reason": "owned_by_other_runner"}

        if body.status == "infra_error":
            if body.retryable and attempt_count < max_attempts:
                delay_s = _compute_infra_retry_delay(attempt_count)
                await cur.execute(
                    """
                    UPDATE execution_jobs
                    SET status = 'pending',
                        lease_owner = NULL,
                        lease_expires_at = NULL,
                        fencing_token = fencing_token + 1,
                        retry_after = NOW() + make_interval(secs => %s),
                        error_code = %s,
                        last_error_message = %s,
                        result_json = %s,
                        updated_at = NOW()
                    WHERE id = %s AND fencing_token = %s;
                    """,
                    (
                        delay_s,
                        body.error_code or "DOCKER_UNAVAILABLE",
                        body.error_message,
                        Jsonb(body.result_json),
                        job_id_str,
                        db_token,
                    ),
                )
                return {
                    "job_id": job_id_str,
                    "applied": True,
                    "requeued": True,
                    "retry_after_seconds": delay_s,
                }

            await cur.execute(
                """
                UPDATE execution_jobs
                SET status = 'failed',
                    lease_owner = NULL,
                    lease_expires_at = NULL,
                    error_code = %s,
                    last_error_message = %s,
                    result_json = %s,
                    updated_at = NOW()
                WHERE id = %s AND fencing_token = %s;
                """,
                (
                    body.error_code or "INFRA_ERROR",
                    body.error_message,
                    Jsonb(body.result_json),
                    job_id_str,
                    db_token,
                ),
            )
            permanent_infra_fail = True
        else:
            permanent_infra_fail = False
            # Completed execution (test pass/fail lives in exit_code/passed) or permanent failure.
            await cur.execute(
                """
                UPDATE execution_jobs
                SET status = %s,
                    lease_owner = NULL,
                    lease_expires_at = NULL,
                    result_json = %s,
                    error_code = %s,
                    last_error_message = %s,
                    updated_at = NOW()
                WHERE id = %s AND fencing_token = %s;
                """,
                (
                    body.status,
                    Jsonb(body.result_json),
                    body.error_code,
                    body.error_message,
                    job_id_str,
                    db_token,
                ),
            )
    if run_id_to_wake is not None:
        signal_run_jobs_updated(run_id_to_wake)
    if permanent_infra_fail:
        return {"job_id": job_id_str, "applied": True, "requeued": False, "final_status": "failed"}
    return {"job_id": job_id_str, "applied": True, "final_status": body.status}


@router.websocket("/ws/runner")
async def ws_runner(websocket: WebSocket) -> None:
    if not verify_runner_bearer(websocket.headers.get("authorization")):
        await websocket.close(code=4401)
        return
    await websocket.accept()
    connected_runner_id = websocket.headers.get("x-runner-id", DEFAULT_RUNNER_ID)
    hub.set_runner(websocket, connected_runner_id)
    try:
        while True:
            msg = await asyncio.wait_for(websocket.receive_json(), timeout=float(HEARTBEAT_OFFLINE_SECONDS))
            if not isinstance(msg, dict):
                continue
            mtype = msg.get("type")
            if mtype == "runner.sync":
                try:
                    # Pin runner_id to the authenticated connection header rather than trusting frame JSON.
                    sync_payload = RunnerSyncBody(
                        runner_id=connected_runner_id,
                        docker_healthy=bool(msg.get("docker_healthy", False)),
                        active_job_ids=[str(j) for j in (msg.get("active_job_ids") or [])],
                        jobs=msg.get("jobs") or [],
                    )
                    ack = await reconcile_runner_sync(sync_payload)
                    await websocket.send_json({"type": "runner.sync_ack", **ack})
                    await hub.broadcast_all_ui(
                        {
                            "type": "runner.status",
                            "status": "online" if sync_payload.docker_healthy else "docker_unhealthy",
                        }
                    )
                except Exception:
                    logger.exception("Failed to process runner.sync message")
                    await websocket.send_json({"type": "runner.sync_error", "message": "Sync failed."})
            elif mtype == "runner.heartbeat":
                try:
                    docker_ok = bool(msg.get("docker_healthy", False))
                    raw_list = msg.get("active_job_ids")
                    raw_ids = [str(j) for j in raw_list] if isinstance(raw_list, list) else []
                    valid_ids = _parse_valid_uuids(raw_ids)
                    await _upsert_runner_state(connected_runner_id, docker_ok, valid_ids)
                    if valid_ids:
                        await _renew_owned_leases(connected_runner_id, valid_ids)
                    await hub.broadcast_all_ui(
                        {"type": "runner.status", "status": "online" if docker_ok else "docker_unhealthy"}
                    )
                except Exception:
                    logger.exception("Failed to process runner.heartbeat message")
            elif mtype == "job.log":
                safe_log = _sanitize_job_log_event(msg)
                if safe_log is not None:
                    owner_user_id = await _get_run_owner_id(safe_log["run_id"])
                    if owner_user_id is not None:
                        await hub.broadcast_ui(safe_log, user_id=owner_user_id)
                    else:
                        logger.warning("Dropped job.log frame for unknown run_id=%s.", safe_log["run_id"])
                else:
                    logger.warning("Dropped malformed or invalid job.log frame from runner.")
    except (WebSocketDisconnect, TimeoutError):
        pass
    finally:
        if hub.clear_runner(websocket):
            await hub.broadcast_all_ui({"type": "runner.status", "status": "offline"})


@router.websocket("/ws/ui")
async def ws_ui(websocket: WebSocket) -> None:
    if not _is_allowed_ws_origin(websocket.headers.get("origin")):
        await websocket.close(code=4403)
        return
    try:
        session = extract_session_from_ws(websocket)
    except Exception:  # noqa: BLE001
        await websocket.close(code=4401)
        return
    user_id = str(session.get("user_id") or "").strip()
    if not user_id:
        await websocket.close(code=4401)
        return
    await websocket.accept()
    hub.add_ui_socket(user_id, websocket)
    try:
        snapshot = await runner_status({})
        await websocket.send_json({"type": "runner.status", **snapshot})
    except Exception:  # noqa: BLE001
        logger.debug("Initial runner status snapshot unavailable for /ws/ui", exc_info=True)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        hub.remove_ui_socket(user_id, websocket)
