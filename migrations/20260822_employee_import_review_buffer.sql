-- Employee import review buffer foundation.
-- Apply after 20260814_employee_import_phase4.sql and 20260815_employee_import_phase5.sql.
-- This migration is additive and never creates, updates, or deletes Employee records.

ALTER TABLE employee_import_batches ADD COLUMN review_status TEXT NOT NULL DEFAULT 'NOT_STAGED';
ALTER TABLE employee_import_batches ADD COLUMN buffered_at TEXT;
ALTER TABLE employee_import_batches ADD COLUMN buffer_expires_at TEXT;

CREATE UNIQUE INDEX IF NOT EXISTS uq_employee_import_batches_tenant_batch
    ON employee_import_batches(tenant_id, batch_id);

CREATE TABLE IF NOT EXISTS employee_import_candidates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    candidate_id TEXT NOT NULL UNIQUE,
    tenant_id INTEGER NOT NULL,
    batch_id TEXT NOT NULL,
    source_row_number INTEGER NOT NULL,
    employee_number TEXT NOT NULL,
    display_name TEXT NOT NULL,
    normalized_full_name TEXT NOT NULL,
    join_date TEXT,
    status TEXT NOT NULL CHECK(status IN (
        'NEEDS_REVIEW','BLOCKED','SUPERSEDED','REJECTED','APPROVING','IMPORTED','FAILED'
    )),
    payload_json TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    warning_count INTEGER NOT NULL DEFAULT 0 CHECK(warning_count >= 0),
    error_count INTEGER NOT NULL DEFAULT 0 CHECK(error_count >= 0),
    review_version INTEGER NOT NULL DEFAULT 1 CHECK(review_version >= 1),
    reviewed_by_user_id INTEGER,
    reviewed_at TEXT,
    rejection_reason TEXT,
    failure_code TEXT,
    failure_message TEXT,
    employee_id INTEGER,
    expires_at TEXT NOT NULL,
    payload_purged_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(tenant_id, batch_id, source_row_number),
    UNIQUE(candidate_id, tenant_id, batch_id),
    FOREIGN KEY(tenant_id, batch_id)
        REFERENCES employee_import_batches(tenant_id, batch_id) ON DELETE CASCADE,
    FOREIGN KEY(employee_id) REFERENCES employees(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_employee_import_candidates_review
    ON employee_import_candidates(tenant_id, status, batch_id, source_row_number);
CREATE INDEX IF NOT EXISTS idx_employee_import_candidates_name
    ON employee_import_candidates(tenant_id, normalized_full_name, join_date DESC);
CREATE INDEX IF NOT EXISTS idx_employee_import_candidates_expiry
    ON employee_import_candidates(status, expires_at);

CREATE TABLE IF NOT EXISTS employee_import_candidate_children (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    candidate_child_id TEXT NOT NULL UNIQUE,
    candidate_id TEXT NOT NULL,
    tenant_id INTEGER NOT NULL,
    batch_id TEXT NOT NULL,
    sheet_name TEXT NOT NULL,
    source_row_number INTEGER NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(candidate_id, sheet_name, source_row_number),
    FOREIGN KEY(candidate_id, tenant_id, batch_id)
        REFERENCES employee_import_candidates(candidate_id, tenant_id, batch_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_employee_import_candidate_children_parent
    ON employee_import_candidate_children(tenant_id, batch_id, candidate_id, sheet_name);

CREATE TABLE IF NOT EXISTS employee_import_candidate_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL UNIQUE,
    candidate_id TEXT NOT NULL,
    tenant_id INTEGER NOT NULL,
    batch_id TEXT NOT NULL,
    action TEXT NOT NULL,
    from_status TEXT,
    to_status TEXT NOT NULL,
    actor_user_id INTEGER NOT NULL,
    safe_details_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY(candidate_id, tenant_id, batch_id)
        REFERENCES employee_import_candidates(candidate_id, tenant_id, batch_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_employee_import_candidate_events_parent
    ON employee_import_candidate_events(tenant_id, batch_id, candidate_id, created_at);

CREATE TABLE IF NOT EXISTS employee_import_approval_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL UNIQUE,
    tenant_id INTEGER NOT NULL,
    batch_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    actor_user_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('PROCESSING','COMPLETED')),
    selected_count INTEGER NOT NULL,
    result_json TEXT,
    created_at TEXT NOT NULL,
    completed_at TEXT,
    UNIQUE(tenant_id, idempotency_key),
    FOREIGN KEY(tenant_id, batch_id)
        REFERENCES employee_import_batches(tenant_id, batch_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_employee_import_approval_runs_batch
    ON employee_import_approval_runs(tenant_id, batch_id, created_at DESC);

-- Batch-level tombstone events survive candidate deletion when a reviewer discards
-- an unpromoted buffer to repair and re-upload the workbook.
CREATE TABLE IF NOT EXISTS employee_import_batch_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL UNIQUE,
    tenant_id INTEGER NOT NULL,
    batch_id TEXT NOT NULL,
    action TEXT NOT NULL,
    actor_user_id INTEGER NOT NULL,
    safe_details_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY(tenant_id, batch_id)
        REFERENCES employee_import_batches(tenant_id, batch_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_employee_import_batch_events_parent
    ON employee_import_batch_events(tenant_id, batch_id, created_at);
