-- Migration 003: Approval integrity digest, expiry, ownership, and atomic consumption lifecycle

ALTER TABLE approvals
    ADD COLUMN IF NOT EXISTS approved_changeset_sha256 TEXT,
    ADD COLUMN IF NOT EXISTS approved_github_repo_id BIGINT,
    ADD COLUMN IF NOT EXISTS approved_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS expires_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS consumed_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS revoked_at TIMESTAMPTZ;

-- Expand allowed lifecycle states for atomic claim/consumption and revocation
ALTER TABLE approvals
    DROP CONSTRAINT IF EXISTS approvals_status_check;

ALTER TABLE approvals
    ADD CONSTRAINT approvals_status_check CHECK (
        status IN (
            'pending',
            'approved',
            'rejected',
            'revoked',
            'consuming',
            'consumed',
            'failed'
        )
    );
