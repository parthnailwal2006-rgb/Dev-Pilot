-- Phase 10 hardening: fencing tokens, running-lease recovery, and infra retry backoff.
-- Idempotent migration safe to run repeatedly.

ALTER TABLE execution_jobs
    ADD COLUMN IF NOT EXISTS fencing_token BIGINT NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS container_name TEXT,
    ADD COLUMN IF NOT EXISTS retry_after TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS last_error_message TEXT;

DROP INDEX IF EXISTS idx_jobs_claimable;
CREATE INDEX IF NOT EXISTS idx_jobs_claimable
    ON execution_jobs (status, lease_expires_at, retry_after)
    WHERE status IN ('pending', 'leased', 'running');
