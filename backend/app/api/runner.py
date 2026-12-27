"""Authenticated runner & UI WebSocket bridge with lease fencing and reconciliation (Phase 10)."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, WebSocket, WebSocketDisconnect
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from app.core.errors import AppError
from app.core.security import (
    extract_session_from_ws,
    get_current_session,
    verify_runner_bearer,
)
from app.db.pool import get_pool
from app.ws.hub import hub

logger = logging.getLogger(__name__)

router = APIRouter(tags=["runner"])

HEARTBEAT_OFFLINE_SECONDS = 45
LEASE_DURATION_SECONDS = 60
INFRA_RETRY_BASE_SECONDS = 15
INFRA_RETRY_MAX_SECONDS = 120
DEFAULT_RUNNER_ID = "windows-local-1"

TERMINAL_JOB_STATUSES = frozenset({"completed", "failed", "cancelled", "expired"})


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

            if db_status == "pending" or db_owner is None:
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
    await hub.broadcast_ui(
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
    async with get_pool().connection() as conn, conn.cursor() as cur:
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
    async with get_pool().connection() as conn, conn.transaction(), conn.cursor() as cur:
        await cur.execute(
            """
            SELECT status, idempotency_key, lease_owner, fencing_token, attempt_count, max_attempts
            FROM execution_jobs
            WHERE id = %s
            FOR UPDATE;
            """,
            (job_id_str,),
        )
        row = await cur.fetchone()
        if row is None:
            return {"job_id": job_id_str, "applied": False, "reason": "not_found"}

        db_status, db_idem, db_owner, db_token, attempt_count, max_attempts = row

        if db_idem != body.idempotency_key:
            return {"job_id": job_id_str, "applied": False, "reason": "idempotency_mismatch"}

        if db_status in TERMINAL_JOB_STATUSES:
            # Idempotent replay of an already-applied terminal result.
            return {"job_id": job_id_str, "applied": False, "duplicate": True, "reason": f"already_{db_status}"}

        if body.fencing_token != db_token:
            return {"job_id": job_id_str, "applied": False, "reason": "stale_fencing_token"}

        if db_status not in ("leased", "running") or db_owner != x_runner_id:
            if db_status == "pending" or db_owner is None:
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
            return {"job_id": job_id_str, "applied": True, "requeued": False, "final_status": "failed"}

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
                    sync_payload = RunnerSyncBody(
                        runner_id=str(msg.get("runner_id") or connected_runner_id),
                        docker_healthy=bool(msg.get("docker_healthy", False)),
                        active_job_ids=[str(j) for j in (msg.get("active_job_ids") or [])],
                        jobs=msg.get("jobs") or [],
                    )
                    connected_runner_id = sync_payload.runner_id
                    hub.set_runner(websocket, connected_runner_id)
                    ack = await reconcile_runner_sync(sync_payload)
                    await websocket.send_json({"type": "runner.sync_ack", **ack})
                    await hub.broadcast_ui(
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
                    runner_id = str(msg.get("runner_id") or connected_runner_id)
                    connected_runner_id = runner_id
                    docker_ok = bool(msg.get("docker_healthy", False))
                    raw_list = msg.get("active_job_ids")
                    raw_ids = [str(j) for j in raw_list] if isinstance(raw_list, list) else []
                    valid_ids = _parse_valid_uuids(raw_ids)
                    await _upsert_runner_state(runner_id, docker_ok, valid_ids)
                    if valid_ids:
                        await _renew_owned_leases(runner_id, valid_ids)
                    await hub.broadcast_ui(
                        {"type": "runner.status", "status": "online" if docker_ok else "docker_unhealthy"}
                    )
                except Exception:
                    logger.exception("Failed to process runner.heartbeat message")
            elif mtype == "job.log":
                await hub.broadcast_ui(msg)
    except (WebSocketDisconnect, TimeoutError):
        pass
    finally:
        if hub.clear_runner(websocket):
            await hub.broadcast_ui({"type": "runner.status", "status": "offline"})


@router.websocket("/ws/ui")
async def ws_ui(websocket: WebSocket) -> None:
    try:
        extract_session_from_ws(websocket)
    except Exception:  # noqa: BLE001
        await websocket.close(code=4401)
        return
    await websocket.accept()
    hub.ui_sockets.add(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        hub.ui_sockets.discard(websocket)
