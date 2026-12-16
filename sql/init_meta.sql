CREATE SCHEMA IF NOT EXISTS meta;

CREATE TABLE IF NOT EXISTS meta.ingestion_log (
    log_id BIGSERIAL PRIMARY KEY,
    run_id TEXT NOT NULL,
    pipeline_name TEXT NOT NULL,
    task_name TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    duration_seconds NUMERIC(10, 2),
    status TEXT NOT NULL CHECK (status IN ('success', 'failed')),
    row_count BIGINT,
    batch_id TEXT,
    source_system TEXT,
    error_message TEXT
);

CREATE INDEX IF NOT EXISTS idx_ingestion_log_run
    ON meta.ingestion_log (run_id);

CREATE INDEX IF NOT EXISTS idx_ingestion_log_started
    ON meta.ingestion_log (started_at DESC);