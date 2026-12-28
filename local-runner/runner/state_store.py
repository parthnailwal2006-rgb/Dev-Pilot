"""Crash-safe local SQLite state & result outbox for the Local Execution Agent.

Persists execution metadata (idempotency_key, fencing_token, container_name)
and completed results locally BEFORE uploading to the backend. This enables:
- Scenario 1 (runner crash, Docker running): recover job identity and attach
  to the surviving container or collect its exited result after restart.
- Scenario 3 (backend crash, Docker running): keep finished results safely
  on disk until the backend reconnects, then replay them with the original
  idempotency_key and fencing_token.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

JobLocalState = Literal["running", "completed_pending_upload", "uploaded", "dropped"]


@dataclass(frozen=True)
class LocalJobRecord:
    """Persisted local metadata and optional pending result for one execution job."""

    job_id: str
    run_id: str
    idempotency_key: str
    fencing_token: int
    job_type: str
    container_name: str
    state: JobLocalState
    result_payload: dict[str, Any] | None
    created_at: float
    updated_at: float


class RunnerStateStore:
    """Thread-safe SQLite store for runner job metadata and result outbox."""

    def __init__(self, db_path: Path | str = Path("runner_state.db")) -> None:
        self._db_path = Path(db_path)
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(self._db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock, self._conn:
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS local_jobs (
                    job_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    idempotency_key TEXT NOT NULL,
                    fencing_token INTEGER NOT NULL,
                    job_type TEXT NOT NULL,
                    container_name TEXT NOT NULL,
                    state TEXT NOT NULL,
                    result_json TEXT,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );
                """
            )
            self._conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_local_jobs_state
                    ON local_jobs (state, updated_at);
                """
            )

    def _row_to_record(self, row: sqlite3.Row) -> LocalJobRecord:
        raw_result = row["result_json"]
        parsed_result: dict[str, Any] | None = None
        if isinstance(raw_result, str) and raw_result:
            try:
                loaded = json.loads(raw_result)
                parsed_result = loaded if isinstance(loaded, dict) else None
            except ValueError:
                parsed_result = None
        return LocalJobRecord(
            job_id=str(row["job_id"]),
            run_id=str(row["run_id"]),
            idempotency_key=str(row["idempotency_key"]),
            fencing_token=int(row["fencing_token"]),
            job_type=str(row["job_type"]),
            container_name=str(row["container_name"]),
            state=row["state"],
            result_payload=parsed_result,
            created_at=float(row["created_at"]),
            updated_at=float(row["updated_at"]),
        )

    def record_job_started(
        self,
        *,
        job_id: str,
        run_id: str,
        idempotency_key: str,
        fencing_token: int,
        job_type: str,
        container_name: str,
    ) -> None:
        now = time.time()
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO local_jobs (
                    job_id, run_id, idempotency_key, fencing_token,
                    job_type, container_name, state, result_json,
                    created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, 'running', NULL, ?, ?)
                ON CONFLICT(job_id) DO UPDATE SET
                    run_id = excluded.run_id,
                    idempotency_key = excluded.idempotency_key,
                    fencing_token = excluded.fencing_token,
                    job_type = excluded.job_type,
                    container_name = excluded.container_name,
                    state = 'running',
                    result_json = NULL,
                    updated_at = excluded.updated_at
                WHERE excluded.fencing_token > local_jobs.fencing_token
                   OR (excluded.fencing_token = local_jobs.fencing_token AND local_jobs.state = 'running');
                """,
                (
                    job_id,
                    run_id,
                    idempotency_key,
                    fencing_token,
                    job_type,
                    container_name,
                    now,
                    now,
                ),
            )

    def save_pending_result(self, job_id: str, result_payload: dict[str, Any]) -> None:
        """Persist the finished result locally BEFORE attempting HTTP upload."""
        now = time.time()
        with self._lock, self._conn:
            self._conn.execute(
                """
                UPDATE local_jobs
                SET state = 'completed_pending_upload',
                    result_json = ?,
                    updated_at = ?
                WHERE job_id = ? AND state = 'running';
                """,
                (json.dumps(result_payload), now, job_id),
            )

    def mark_uploaded(self, job_id: str) -> None:
        now = time.time()
        with self._lock, self._conn:
            self._conn.execute(
                """
                UPDATE local_jobs
                SET state = 'uploaded',
                    result_json = NULL,
                    updated_at = ?
                WHERE job_id = ?;
                """,
                (now, job_id),
            )

    def mark_dropped(self, job_id: str) -> None:
        now = time.time()
        with self._lock, self._conn:
            self._conn.execute(
                """
                UPDATE local_jobs
                SET state = 'dropped',
                    result_json = NULL,
                    updated_at = ?
                WHERE job_id = ?;
                """,
                (now, job_id),
            )

    def prune_old_records(self, max_age_days: int = 7) -> int:
        """Delete terminal ('uploaded' or 'dropped') rows older than ``max_age_days``."""
        cutoff = time.time() - (max(1, max_age_days) * 86_400)
        with self._lock, self._conn:
            cur = self._conn.execute(
                """
                DELETE FROM local_jobs
                WHERE state IN ('uploaded', 'dropped')
                  AND updated_at < ?;
                """,
                (cutoff,),
            )
            return cur.rowcount or 0

    def list_unfinished(self) -> list[LocalJobRecord]:
        """Return all jobs currently running or waiting for result upload."""
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT * FROM local_jobs
                WHERE state IN ('running', 'completed_pending_upload')
                ORDER BY created_at ASC;
                """
            ).fetchall()
        return [self._row_to_record(r) for r in rows]

    def list_pending_uploads(self) -> list[LocalJobRecord]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT * FROM local_jobs
                WHERE state = 'completed_pending_upload'
                ORDER BY updated_at ASC;
                """
            ).fetchall()
        return [self._row_to_record(r) for r in rows]

    def get_job(self, job_id: str) -> LocalJobRecord | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM local_jobs WHERE job_id = ?;",
                (job_id,),
            ).fetchone()
        return self._row_to_record(row) if row is not None else None

    def close(self) -> None:
        with self._lock:
            self._conn.close()
