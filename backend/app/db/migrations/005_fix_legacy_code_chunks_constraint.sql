-- Fix truncated legacy UNIQUE constraint name left behind by migration 002.
-- PostgreSQL truncates auto-generated constraint names to 63 bytes:
-- code_chunks_repo_id_file_path_symbol_name_start_line_conten_key
-- (migration 002 tried to drop ..._content_key which does not match).

DO $$
DECLARE
    constraint_rec RECORD;
BEGIN
    FOR constraint_rec IN
        SELECT conname
        FROM pg_constraint
        WHERE conrelid = 'code_chunks'::regclass
          AND contype = 'u'
          AND conname <> 'code_chunks_gen_unique'
          AND pg_get_constraintdef(oid) LIKE 'UNIQUE (repo_id, file_path, symbol_name, start_line, content_hash)%'
    LOOP
        EXECUTE format('ALTER TABLE code_chunks DROP CONSTRAINT IF EXISTS %I', constraint_rec.conname);
    END LOOP;
END $$;
