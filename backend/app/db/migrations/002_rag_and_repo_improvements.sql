-- Migration 002: Generation-based atomic RAG indexing, embedding model tracking, and repo availability

ALTER TABLE repositories
    ADD COLUMN IF NOT EXISTS active_generation_id UUID,
    ADD COLUMN IF NOT EXISTS is_accessible BOOLEAN NOT NULL DEFAULT TRUE;

ALTER TABLE code_chunks
    ADD COLUMN IF NOT EXISTS generation_id UUID,
    ADD COLUMN IF NOT EXISTS embedding_model TEXT NOT NULL DEFAULT 'text-embedding-004';

-- Drop the legacy non-generation unique constraint if it exists so staging generations
-- can coexist with the active generation before atomic pointer swap.
ALTER TABLE code_chunks
    DROP CONSTRAINT IF EXISTS code_chunks_repo_id_file_path_symbol_name_start_line_content_key;

CREATE UNIQUE INDEX IF NOT EXISTS idx_chunks_gen_unique
    ON code_chunks (repo_id, generation_id, file_path, symbol_name, start_line, content_hash);

CREATE INDEX IF NOT EXISTS idx_chunks_repo_gen
    ON code_chunks (repo_id, generation_id);

CREATE INDEX IF NOT EXISTS idx_chunks_reuse
    ON code_chunks (repo_id, embedding_model, content_hash);
