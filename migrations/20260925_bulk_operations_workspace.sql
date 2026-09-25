-- Bulk Operations Workspace Batch 1 control/evidence schema.
-- Domain data remains owned by canonical domain services.

CREATE TABLE IF NOT EXISTS bulk_operation_batches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id INTEGER NOT NULL,
    actor_user_id INTEGER NOT NULL,
    domain TEXT NOT NULL CHECK(domain IN ('EMPLOYEE')),
    operation TEXT NOT NULL CHECK(operation IN ('employee.uniform.update')),
    status TEXT NOT NULL CHECK(status IN ('PREVIEWED','EXECUTING','COMPLETED','FAILED','STALE','EXPIRED')),
    schema_version INTEGER NOT NULL DEFAULT 1,
    selected_count INTEGER NOT NULL DEFAULT 0,
    changed_employee_count INTEGER NOT NULL DEFAULT 0,
    changed_cell_count INTEGER NOT NULL DEFAULT 0,
    blocked_count INTEGER NOT NULL DEFAULT 0,
    filters_json TEXT NOT NULL,
    selection_json TEXT NOT NULL,
    selection_digest TEXT NOT NULL,
    request_digest TEXT NOT NULL,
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
    UNIQUE(tenant_id, actor_user_id, operation, idempotency_key_hash)
);

CREATE INDEX IF NOT EXISTS idx_bulk_operation_batches_scope
    ON bulk_operation_batches(tenant_id, actor_user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_bulk_operation_batches_status
    ON bulk_operation_batches(status, preview_expires_at);

CREATE TABLE IF NOT EXISTS bulk_operation_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id INTEGER NOT NULL,
    employee_id INTEGER NOT NULL,
    row_order INTEGER NOT NULL,
    expected_version TEXT NOT NULL,
    outcome TEXT NOT NULL CHECK(outcome IN ('VALID','WARNING','INVALID','CONFLICT','UNCHANGED')),
    patch_json TEXT NOT NULL,
    diff_json TEXT NOT NULL,
    result_status TEXT,
    error_code TEXT,
    error_message TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(batch_id, employee_id),
    FOREIGN KEY(batch_id) REFERENCES bulk_operation_batches(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_bulk_operation_items_batch_order
    ON bulk_operation_items(batch_id, row_order);
CREATE INDEX IF NOT EXISTS idx_bulk_operation_items_employee
    ON bulk_operation_items(employee_id, batch_id);

CREATE TABLE IF NOT EXISTS bulk_operation_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id INTEGER NOT NULL,
    employee_id INTEGER,
    event_type TEXT NOT NULL,
    actor_user_id INTEGER NOT NULL,
    details_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(batch_id) REFERENCES bulk_operation_batches(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_bulk_operation_events_batch
    ON bulk_operation_events(batch_id, id);
