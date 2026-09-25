-- Bulk Operations Batch 2 Assignment control/evidence schema.
-- Assignment domain rows remain owned by services/assignment.py.

CREATE TABLE IF NOT EXISTS assignment_bulk_batches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id INTEGER NOT NULL,
    actor_user_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('PREVIEWED','EXECUTING','COMPLETED','FAILED','STALE','EXPIRED')),
    selected_count INTEGER NOT NULL,
    eligible_count INTEGER NOT NULL DEFAULT 0,
    blocked_count INTEGER NOT NULL DEFAULT 0,
    command_json TEXT NOT NULL,
    selection_digest TEXT NOT NULL,
    preview_digest TEXT NOT NULL,
    preview_token_hash TEXT NOT NULL UNIQUE,
    preview_expires_at TEXT NOT NULL,
    idempotency_key_hash TEXT,
    result_json TEXT,
    failure_code TEXT,
    failure_message TEXT,
    source TEXT NOT NULL DEFAULT 'bulk_workspace',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    executed_at TEXT,
    UNIQUE(tenant_id, actor_user_id, idempotency_key_hash)
);

CREATE INDEX IF NOT EXISTS idx_assignment_bulk_batches_scope
    ON assignment_bulk_batches(tenant_id, actor_user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS assignment_bulk_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id INTEGER NOT NULL,
    employee_id INTEGER NOT NULL,
    row_order INTEGER NOT NULL,
    expected_version TEXT,
    outcome TEXT NOT NULL CHECK(outcome IN ('VALID','WARNING','INVALID','CONFLICT')),
    payload_json TEXT NOT NULL,
    diff_json TEXT NOT NULL,
    result_status TEXT,
    assignment_id INTEGER,
    error_code TEXT,
    error_message TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(batch_id, employee_id),
    FOREIGN KEY(batch_id) REFERENCES assignment_bulk_batches(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_assignment_bulk_items_batch
    ON assignment_bulk_items(batch_id, row_order);

CREATE TABLE IF NOT EXISTS assignment_bulk_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id INTEGER NOT NULL,
    employee_id INTEGER,
    actor_user_id INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    details_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(batch_id) REFERENCES assignment_bulk_batches(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_assignment_bulk_events_batch
    ON assignment_bulk_events(batch_id, id);
