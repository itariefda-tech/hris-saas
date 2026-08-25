-- Employee bulk Phase I: additive batch coordinator persistence.
-- This migration does not alter Employee, User, Assignment, Attendance, Payroll,
-- Movement approval, or existing Movement request semantics.

CREATE TABLE IF NOT EXISTS employee_bulk_batches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id INTEGER NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('MOVEMENT','RESIGN','ARCHIVE','ACCOUNT_PROVISION')),
    status TEXT NOT NULL CHECK (status IN ('PREVIEWED','EXECUTING','COMPLETED','FAILED','STALE','EXPIRED')),
    actor_user_id INTEGER NOT NULL,
    selected_count INTEGER NOT NULL,
    eligible_count INTEGER NOT NULL DEFAULT 0,
    blocked_count INTEGER NOT NULL DEFAULT 0,
    request_payload_json TEXT NOT NULL,
    selected_employee_ids_json TEXT NOT NULL,
    preview_digest TEXT NOT NULL,
    preview_token_hash TEXT NOT NULL UNIQUE,
    preview_expires_at TEXT NOT NULL,
    idempotency_key_hash TEXT,
    result_json TEXT,
    failure_code TEXT,
    failure_message TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    executed_at TEXT,
    UNIQUE(tenant_id, actor_user_id, action, idempotency_key_hash),
    FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
    FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS employee_bulk_batch_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id INTEGER NOT NULL,
    employee_id INTEGER NOT NULL,
    row_order INTEGER NOT NULL,
    preview_outcome TEXT NOT NULL CHECK (preview_outcome IN ('ELIGIBLE','BLOCKED')),
    expected_version TEXT,
    preview_payload_json TEXT NOT NULL,
    result_status TEXT,
    movement_request_id INTEGER,
    error_code TEXT,
    error_message TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(batch_id, employee_id),
    UNIQUE(batch_id, row_order),
    FOREIGN KEY (batch_id) REFERENCES employee_bulk_batches(id) ON DELETE CASCADE,
    FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE RESTRICT,
    FOREIGN KEY (movement_request_id) REFERENCES employee_movement_requests(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS employee_bulk_batch_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id INTEGER NOT NULL,
    tenant_id INTEGER NOT NULL,
    actor_user_id INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    event_payload_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (batch_id) REFERENCES employee_bulk_batches(id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
    FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_employee_bulk_batches_tenant_status
ON employee_bulk_batches(tenant_id, action, status, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_employee_bulk_batches_actor
ON employee_bulk_batches(actor_user_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_employee_bulk_items_employee
ON employee_bulk_batch_items(employee_id, batch_id);

CREATE INDEX IF NOT EXISTS idx_employee_bulk_events_batch
ON employee_bulk_batch_events(batch_id, id);
