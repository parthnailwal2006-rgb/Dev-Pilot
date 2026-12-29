"""Resilient outbound WebSocket client for the Windows 11 Local Execution Agent (Phase 10).

Handles all three failure/recovery scenarios:
1. Runner fails, Docker & backend keep running:
   Persists job metadata (idempotency_key, fencing_token, container_name) in
   local SQLite. On restart, inspects Docker for surviving containers, sends
   ``runner.sync``, and either re-attaches to running containers, collects
   exited results, or reports ``missing_container`` for retry.
2. Docker fails, runner & backend keep running:
   Reports ``docker_healthy=false`` on heartbeats and maps transient Docker
   failures to ``status="infra_error", retryable=true`` so the backend
   requeues jobs with backoff instead of marking them permanently failed.
3. Backend fails, Docker & runner keep running:
   Never cancels active Docker executions on WS disconnect. Saves finished
   results to the local SQLite outbox BEFORE uploading, then reconnects with
   exponential backoff + jitter, sends ``runner.sync``, and replays pending
   results with their original ``idempotency_key`` and ``fencing_token``.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import secrets
from pathlib import Path
from typing import Any

import httpx
import websockets
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from runner.container_manager import (
    _remove_container,
    _safe_container_name,
    _stop_and_kill_container,
    check_docker_available,
    inspect_container_state,
    wait_and_collect_existing_container,
)
from runner.executor import DEFAULT_TIMEOUT_S, run_docker_job
from runner.result_mapper import build_result_submission
from runner.sandbox import SandboxWorkspace, sweep_orphaned_sandboxes
from runner.state_store import LocalJobRecord, RunnerStateStore

logger = logging.getLogger("devpilot.runner")


class RunnerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    backend_base_url: str = "http://localhost:8000"
    backend_ws_url: str = "ws://localhost:8000/ws/runner"
    runner_id: str = "windows-local-1"
    runner_auth_token: str = Field(min_length=1)
    heartbeat_interval_seconds: int = 15
    job_timeout_seconds: int = DEFAULT_TIMEOUT_S
    state_db_path: str = "runner_state.db"


def is_docker_healthy() -> bool:
    """Check Docker daemon availability using the hardened CLI control helper."""
    ok, _ = check_docker_available(timeout_s=5.0)
    return ok


_SAFE_JOB_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{1,128}$")


def _parse_json_dict(resp: httpx.Response, context: str) -> dict[str, Any] | None:
    try:
        data = resp.json()
    except ValueError:
        logger.warning("Malformed JSON response from %s (HTTP %s).", context, resp.status_code)
        return None
    if not isinstance(data, dict):
        logger.warning("Expected JSON object from %s, got %s.", context, type(data).__name__)
        return None
    return data


async def upload_pending_result(
    client: httpx.AsyncClient,
    cfg: RunnerSettings,
    headers: dict[str, str],
    store: RunnerStateStore,
    record: LocalJobRecord,
) -> bool:
    """Submit a locally persisted result idempotently. Returns True if resolved."""
    if record.result_payload is None:
        logger.error("Corrupted or missing result_payload for job %s; dropping from outbox.", record.job_id)
        store.mark_dropped(record.job_id)
        return False
    if not _SAFE_JOB_ID_RE.match(record.job_id):
        logger.error("Refusing to upload result for invalid job_id: %r", record.job_id)
        store.mark_dropped(record.job_id)
        return False
    try:
        resp = await client.post(
            f"{cfg.backend_base_url}/api/runner/jobs/{record.job_id}/result",
            headers=headers,
            json=record.result_payload,
        )
    except httpx.HTTPError as exc:
        logger.warning("Upload failed for job %s (%s); keeping in local outbox.", record.job_id, exc)
        return False

    if resp.status_code == 200:
        store.mark_uploaded(record.job_id)
        body = _parse_json_dict(resp, f"/jobs/{record.job_id}/result")
        logger.info("Uploaded result for job %s (response=%s)", record.job_id, body)
        return True
    if resp.status_code in (400, 404, 409, 422):
        # Permanent rejection (e.g. invalid payload or obsolete job) — drop to avoid infinite loop.
        logger.error("Permanent upload rejection for job %s (HTTP %s): %s", record.job_id, resp.status_code, resp.text)
        store.mark_dropped(record.job_id)
        return False

    logger.warning("Transient upload failure for job %s (HTTP %s); will retry.", record.job_id, resp.status_code)
    return False


async def build_sync_payload(
    cfg: RunnerSettings,
    store: RunnerStateStore,
    active_ids: set[str],
) -> tuple[dict[str, Any], list[LocalJobRecord]]:
    """Inspect persisted jobs + live Docker state to construct ``runner.sync``."""
    docker_ok = await asyncio.to_thread(is_docker_healthy)
    unfinished = store.list_unfinished()
    sync_jobs: list[dict[str, Any]] = []
    reattach_candidates: list[LocalJobRecord] = []

    for rec in unfinished:
        if rec.state == "completed_pending_upload":
            sync_jobs.append(
                {
                    "job_id": rec.job_id,
                    "idempotency_key": rec.idempotency_key,
                    "fencing_token": rec.fencing_token,
                    "state": "completed_pending_upload",
                    "container_name": rec.container_name,
                }
            )
            continue

        if rec.job_id in active_ids:
            sync_jobs.append(
                {
                    "job_id": rec.job_id,
                    "idempotency_key": rec.idempotency_key,
                    "fencing_token": rec.fencing_token,
                    "state": "running",
                    "container_name": rec.container_name,
                }
            )
            continue

        if not docker_ok:
            # Docker daemon is down right now — keep job metadata until Docker returns.
            sync_jobs.append(
                {
                    "job_id": rec.job_id,
                    "idempotency_key": rec.idempotency_key,
                    "fencing_token": rec.fencing_token,
                    "state": "running",
                    "container_name": rec.container_name,
                }
            )
            continue

        c_state, _ = await asyncio.to_thread(inspect_container_state, rec.container_name)
        if c_state == "missing":
            sync_jobs.append(
                {
                    "job_id": rec.job_id,
                    "idempotency_key": rec.idempotency_key,
                    "fencing_token": rec.fencing_token,
                    "state": "missing_container",
                    "container_name": rec.container_name,
                }
            )
        elif c_state == "unknown":
            sync_jobs.append(
                {
                    "job_id": rec.job_id,
                    "idempotency_key": rec.idempotency_key,
                    "fencing_token": rec.fencing_token,
                    "state": "running",
                    "container_name": rec.container_name,
                }
            )
        else:
            sync_jobs.append(
                {
                    "job_id": rec.job_id,
                    "idempotency_key": rec.idempotency_key,
                    "fencing_token": rec.fencing_token,
                    "state": "running",
                    "container_name": rec.container_name,
                }
            )
            reattach_candidates.append(rec)

    payload: dict[str, Any] = {
        "type": "runner.sync",
        "runner_id": cfg.runner_id,
        "docker_healthy": docker_ok,
        "active_job_ids": sorted(active_ids | {j["job_id"] for j in sync_jobs if j["state"] == "running"}),
        "jobs": sync_jobs,
    }
    return payload, reattach_candidates


async def _recover_existing_job(
    cfg: RunnerSettings,
    headers: dict[str, str],
    store: RunnerStateStore,
    active_ids: set[str],
    record: LocalJobRecord,
    client: httpx.AsyncClient | None = None,
) -> None:
    """Attach to a surviving container (running or exited), persist result, and upload."""
    if record.job_id in active_ids:
        return
    active_ids.add(record.job_id)
    try:
        container_res = await asyncio.to_thread(
            wait_and_collect_existing_container,
            job_id=record.job_id,
            container_name=record.container_name,
            timeout_s=cfg.job_timeout_seconds,
        )
        raw_result = container_res.to_dict()
        raw_result["job_type"] = record.job_type
        submission = build_result_submission(
            idempotency_key=record.idempotency_key,
            fencing_token=record.fencing_token,
            raw_result=raw_result,
        )
        store.save_pending_result(record.job_id, submission)
        updated = store.get_job(record.job_id)
        if updated is not None:
            if client is not None:
                await upload_pending_result(client, cfg, headers, store, updated)
            else:
                async with httpx.AsyncClient(timeout=20.0) as temp_client:
                    await upload_pending_result(temp_client, cfg, headers, store, updated)
    except Exception:
        logger.exception("Error while recovering job %s", record.job_id)
    finally:
        active_ids.discard(record.job_id)


async def fetch_job_workspace(
    client: httpx.AsyncClient,
    cfg: RunnerSettings,
    headers: dict[str, str],
    job_id: str,
    fencing_token: int,
) -> tuple[dict[str, str], bool]:
    """Fetch materialized repository files (with patch_diff already applied) from the backend."""
    resp = await client.get(
        f"{cfg.backend_base_url}/api/runner/jobs/{job_id}/workspace",
        headers=headers,
        params={"fencing_token": fencing_token},
        timeout=60.0,
    )
    if resp.status_code != 200:
        raise RuntimeError(
            f"Workspace fetch failed for job {job_id} (HTTP {resp.status_code}): {resp.text[:300]}"
        )
    body = _parse_json_dict(resp, f"/jobs/{job_id}/workspace")
    raw_files = body.get("files") if body else None
    truncated = bool(body.get("truncated", False)) if body else False
    if not isinstance(raw_files, dict) or not raw_files:
        raise RuntimeError(f"Workspace snapshot for job {job_id} returned no files.")
    files: dict[str, str] = {}
    for rel_path, content in raw_files.items():
        if isinstance(rel_path, str) and isinstance(content, str):
            files[rel_path] = content
    if not files:
        raise RuntimeError(f"Workspace snapshot for job {job_id} contained no valid text files.")
    return files, truncated


async def _execute_claimed_job(
    cfg: RunnerSettings,
    headers: dict[str, str],
    store: RunnerStateStore,
    active_ids: set[str],
    client: httpx.AsyncClient | None = None,
    log_cb: Any | None = None,
) -> bool:
    """Claim one job, persist metadata, execute in Docker, persist result, and upload.

    Returns True if a job was claimed (so the caller should keep draining the queue),
    or False when no claimable job is available.
    """
    if client is None:
        async with httpx.AsyncClient(timeout=20.0) as temp_client:
            return await _execute_claimed_job(cfg, headers, store, active_ids, client=temp_client, log_cb=log_cb)

    try:
        claim_resp = await client.post(
            f"{cfg.backend_base_url}/api/runner/jobs/claim",
            headers=headers,
        )
    except httpx.HTTPError as exc:
        logger.warning("Failed to claim job: %s", exc)
        return False

    if claim_resp.status_code != 200:
        return False
    claim_body = _parse_json_dict(claim_resp, "/jobs/claim")
    job = claim_body.get("job") if claim_body else None
    if not isinstance(job, dict):
        return False

    try:
        job_id = str(job["id"])
        if not _SAFE_JOB_ID_RE.match(job_id):
            logger.error("Rejected claimed job with invalid job_id: %r", job_id)
            return False
        run_id = str(job["run_id"])
        idempotency_key = str(job["idempotency_key"])
        fencing_token = int(job["fencing_token"])
        job_type = str(job["job_type"])
        container_name = _safe_container_name(job_id)
    except (KeyError, TypeError, ValueError) as exc:
        logger.error("Rejected malformed claimed job payload: %s (%r)", exc, job)
        return False

    # Persist job metadata BEFORE starting Docker (Scenario 1 crash recovery).
    store.record_job_started(
        job_id=job_id,
        run_id=run_id,
        idempotency_key=idempotency_key,
        fencing_token=fencing_token,
        job_type=job_type,
        container_name=container_name,
    )
    active_ids.add(job_id)

    try:
        # Best-effort transition leased -> running.
        try:
            start_resp = await client.post(
                f"{cfg.backend_base_url}/api/runner/jobs/{job_id}/start",
                headers=headers,
                json={
                    "idempotency_key": idempotency_key,
                    "fencing_token": fencing_token,
                    "container_name": container_name,
                },
            )
            if start_resp.status_code == 200:
                start_body = _parse_json_dict(start_resp, f"/jobs/{job_id}/start")
                if start_body is not None and not start_body.get("started", True):
                    logger.warning("Lease lost before starting job %s; aborting.", job_id)
                    store.mark_dropped(job_id)
                    return True
            elif start_resp.status_code in (400, 404, 409, 422):
                logger.warning(
                    "Backend rejected /start for job %s (HTTP %s); aborting stale lease.",
                    job_id,
                    start_resp.status_code,
                )
                store.mark_dropped(job_id)
                return True
        except httpx.HTTPError as exc:
            logger.warning("Could not mark job %s running (%s); continuing locally.", job_id, exc)

        try:
            workspace_files, workspace_truncated = await fetch_job_workspace(
                client, cfg, headers, job_id, fencing_token
            )
        except (httpx.HTTPError, TimeoutError) as exc:
            logger.warning("Transient error fetching workspace for job %s: %s", job_id, exc)
            fallback = build_result_submission(
                idempotency_key=idempotency_key,
                fencing_token=fencing_token,
                raw_result={
                    "status": "workspace_fetch_transient",
                    "exit_code": -1,
                    "error_code": "WORKSPACE_FETCH_TRANSIENT",
                    "stderr": str(exc)[:1000],
                },
            )
            store.save_pending_result(job_id, fallback)
            rec = store.get_job(job_id)
            if rec is not None:
                await upload_pending_result(client, cfg, headers, store, rec)
            return True

        if callable(log_cb):
            await log_cb(run_id, job_id, f"[docker] Starting {job_type}...", "system")

        with SandboxWorkspace() as ws:
            await asyncio.to_thread(ws.prepare_files, workspace_files)
            raw_result = await asyncio.to_thread(
                run_docker_job,
                job_type,
                ws,
                cfg.job_timeout_seconds,
                job_id,
            )

        if callable(log_cb):
            status_lbl = raw_result.get("status", "unknown")
            ec_lbl = raw_result.get("exit_code")
            await log_cb(run_id, job_id, f"[docker] {job_type} -> {status_lbl} (exit_code={ec_lbl})", "system")
            out_txt = str(raw_result.get("stdout") or "").strip()
            if out_txt:
                await log_cb(run_id, job_id, out_txt[:1000], "stdout")
            err_txt = str(raw_result.get("stderr") or "").strip()
            if err_txt:
                await log_cb(run_id, job_id, err_txt[:1000], "stderr")

        if workspace_truncated:
            raw_result["workspace_truncated"] = True

        submission = build_result_submission(
            idempotency_key=idempotency_key,
            fencing_token=fencing_token,
            raw_result=raw_result,
        )
        # Persist result locally BEFORE uploading (Scenario 3 backend-down durability).
        store.save_pending_result(job_id, submission)
        rec = store.get_job(job_id)
        if rec is not None:
            await upload_pending_result(client, cfg, headers, store, rec)
    except Exception as exc:
        logger.exception("Unhandled error executing job %s", job_id)
        fallback = build_result_submission(
            idempotency_key=idempotency_key,
            fencing_token=fencing_token,
            raw_result={
                "status": "failed",
                "exit_code": -1,
                "error_code": "RUNNER_EXECUTION_ERROR",
                "stderr": str(exc)[:1000],
            },
        )
        store.save_pending_result(job_id, fallback)
        rec = store.get_job(job_id)
        if rec is not None:
            await upload_pending_result(client, cfg, headers, store, rec)
    finally:
        active_ids.discard(job_id)
    return True


async def _flush_outbox(
    cfg: RunnerSettings,
    headers: dict[str, str],
    store: RunnerStateStore,
    client: httpx.AsyncClient | None = None,
) -> None:
    pending = store.list_pending_uploads()
    if not pending:
        return
    if client is not None:
        for rec in pending:
            await upload_pending_result(client, cfg, headers, store, rec)
        return
    async with httpx.AsyncClient(timeout=20.0) as temp_client:
        for rec in pending:
            await upload_pending_result(temp_client, cfg, headers, store, rec)


async def _handle_sync_ack(
    ack: dict[str, Any],
    cfg: RunnerSettings,
    headers: dict[str, str],
    store: RunnerStateStore,
    active_ids: set[str],
    reattach_candidates: list[LocalJobRecord],
    running_tasks: set[asyncio.Task[None]],
    client: httpx.AsyncClient | None = None,
) -> None:
    """Act on backend reconciliation directives."""
    raw_decisions = ack.get("decisions")
    decisions: dict[str, str] = {}
    if isinstance(raw_decisions, list):
        for d in raw_decisions:
            if not isinstance(d, dict):
                logger.warning("Ignoring non-object reconciliation decision: %r", d)
                continue
            d_job_id = d.get("job_id")
            d_action = d.get("action")
            if d_job_id and d_action:
                decisions[str(d_job_id)] = str(d_action)
    elif raw_decisions is not None:
        logger.warning("Ignoring malformed runner.sync_ack decisions: %r", raw_decisions)
    candidate_map = {r.job_id: r for r in reattach_candidates}

    for job_id, action in decisions.items():
        if action in {"stop", "drop"}:
            rec = store.get_job(job_id) or candidate_map.get(job_id)
            store.mark_dropped(job_id)
            if action == "stop" and rec is not None and rec.container_name:
                await asyncio.to_thread(_stop_and_kill_container, rec.container_name)
                await asyncio.to_thread(_remove_container, rec.container_name)
            logger.info("Reconciliation marked job %s as dropped (action=%s).", job_id, action)
        elif action == "keep" and job_id in candidate_map:
            rec = candidate_map[job_id]
            task = asyncio.create_task(_recover_existing_job(cfg, headers, store, active_ids, rec, client=client))
            running_tasks.add(task)
            task.add_done_callback(running_tasks.discard)

    await _flush_outbox(cfg, headers, store, client=client)


async def run_forever() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    cfg = RunnerSettings()  # type: ignore[call-arg]
    store = RunnerStateStore(Path(cfg.state_db_path))
    pruned = store.prune_old_records()
    if pruned:
        logger.info("Pruned %d old terminal record(s) from local runner state DB.", pruned)
    swept = await asyncio.to_thread(sweep_orphaned_sandboxes)
    if swept:
        logger.info("Removed %d orphaned sandbox director(y/ies) on startup.", swept)
    attempt = 0
    headers = {"Authorization": f"Bearer {cfg.runner_auth_token}", "X-Runner-Id": cfg.runner_id}
    active_ids: set[str] = set()
    running_tasks: set[asyncio.Task[None]] = set()
    claim_lock = asyncio.Lock()

    try:
        async with httpx.AsyncClient(timeout=20.0) as shared_client:
            active_ws_ref: list[Any] = [None]

            async def _send_job_log(run_id: str, job_id: str, text: str, stream: str = "stdout") -> None:
                cur_ws = active_ws_ref[0]
                if cur_ws is None:
                    return
                try:
                    await cur_ws.send(
                        json.dumps(
                            {
                                "type": "job.log",
                                "run_id": run_id,
                                "job_id": job_id,
                                "stream": stream,
                                "line": text,
                                "message": text,
                            }
                        )
                    )
                except Exception:  # noqa: BLE001
                    logger.debug("Dropped live job.log frame for job %s (socket closed).", job_id)

            async def _claim_serialized() -> None:
                async with claim_lock:
                    while await _execute_claimed_job(
                        cfg, headers, store, active_ids, client=shared_client, log_cb=_send_job_log
                    ):
                        pass

            while True:
                try:
                    async with websockets.connect(cfg.backend_ws_url, additional_headers=headers) as ws:
                        active_ws_ref[0] = ws
                        attempt = 0
                        sync_payload, reattach_candidates = await build_sync_payload(cfg, store, active_ids)
                        await ws.send(json.dumps(sync_payload))

                        async def _heartbeat() -> None:
                            while True:
                                await asyncio.sleep(cfg.heartbeat_interval_seconds)
                                ok = await asyncio.to_thread(is_docker_healthy)
                                await ws.send(
                                    json.dumps(
                                        {
                                            "type": "runner.heartbeat",
                                            "runner_id": cfg.runner_id,
                                            "docker_healthy": ok,
                                            "active_job_ids": sorted(active_ids),
                                        }
                                    )
                                )
                                # Periodically retry any outbox results saved while backend was down.
                                await _flush_outbox(cfg, headers, store, client=shared_client)

                        async def _listen(candidates: list[LocalJobRecord] = reattach_candidates) -> None:
                            async for raw in ws:
                                try:
                                    msg = json.loads(raw)
                                except (ValueError, TypeError):
                                    logger.warning("Ignoring malformed WebSocket frame from backend.")
                                    continue
                                if not isinstance(msg, dict):
                                    logger.warning("Ignoring non-object WebSocket frame from backend.")
                                    continue
                                mtype = msg.get("type")
                                if mtype == "runner.sync_ack":
                                    await _handle_sync_ack(
                                        msg,
                                        cfg,
                                        headers,
                                        store,
                                        active_ids,
                                        candidates,
                                        running_tasks,
                                        client=shared_client,
                                    )
                                    task = asyncio.create_task(_claim_serialized())
                                    running_tasks.add(task)
                                    task.add_done_callback(running_tasks.discard)
                                elif mtype == "job.cancel":
                                    raw_job_ids = msg.get("job_ids")
                                    if isinstance(raw_job_ids, list):
                                        for raw_jid in raw_job_ids:
                                            jid = str(raw_jid).strip()
                                            if not _SAFE_JOB_ID_RE.match(jid):
                                                continue
                                            rec = store.get_job(jid)
                                            c_name = rec.container_name if rec is not None and rec.container_name else None
                                            if c_name is None:
                                                try:
                                                    c_name = _safe_container_name(jid)
                                                except ValueError:
                                                    c_name = None
                                            store.mark_dropped(jid)
                                            if c_name is not None:
                                                await asyncio.to_thread(_stop_and_kill_container, c_name)
                                                await asyncio.to_thread(_remove_container, c_name)
                                            logger.info("Cancelled running job %s on backend request.", jid)
                                elif mtype == "job.available":
                                    task = asyncio.create_task(_claim_serialized())
                                    running_tasks.add(task)

                                    def _on_task_done(done_task: asyncio.Task[None]) -> None:
                                        running_tasks.discard(done_task)
                                        if not done_task.cancelled() and done_task.exception() is not None:
                                            logger.error("Background claim task failed: %s", done_task.exception())

                                    task.add_done_callback(_on_task_done)

                        hb_task = asyncio.create_task(_heartbeat())
                        listen_task = asyncio.create_task(_listen())
                        try:
                            done, pending = await asyncio.wait(
                                {hb_task, listen_task},
                                return_when=asyncio.FIRST_COMPLETED,
                            )
                            for p in pending:
                                p.cancel()
                            await asyncio.gather(*pending, return_exceptions=True)
                            for d in done:
                                if not d.cancelled():
                                    exc = d.exception()
                                    if exc is not None:
                                        raise exc
                        finally:
                            for t in (hb_task, listen_task):
                                if not t.done():
                                    t.cancel()
                except Exception as exc:  # noqa: BLE001
                    # NOTE: Intentionally do NOT cancel running_tasks here (Scenario 3).
                    # Active Docker executions continue and save results to local SQLite.
                    jitter = 0.2 + (secrets.randbelow(1300) / 1000.0)
                    delay = min(30.0, 2.0 * (2 ** min(attempt, 4))) + jitter
                    attempt += 1
                    logger.warning("Disconnected (%s); reconnecting in %.1fs", type(exc).__name__, delay)
                    await asyncio.sleep(delay)
    finally:
        store.close()


if __name__ == "__main__":
    asyncio.run(run_forever())
