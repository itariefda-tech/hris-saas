-- Employee bulk Phase J: additive lifecycle history and batch result linkage.
-- Resign and Archive reuse Phase I batch/item/event tables and never hard-delete.

CREATE TABLE IF NOT EXISTS employee_lifecycle_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id INTEGER NOT NULL,
    employee_id INTEGER NOT NULL,
    event_type TEXT NOT NULL CHECK(event_type IN ('ARCHIVED')),
    actor_user_id INTEGER NOT NULL,
    batch_id INTEGER,
    reason TEXT NOT NULL,
    before_json TEXT NOT NULL,
    after_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
    FOREIGN KEY(employee_id) REFERENCES employees(id) ON DELETE RESTRICT,
    FOREIGN KEY(actor_user_id) REFERENCES users(id) ON DELETE RESTRICT,
    FOREIGN KEY(batch_id) REFERENCES employee_bulk_batches(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS employee_bulk_lifecycle_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_item_id INTEGER NOT NULL UNIQUE,
    resignation_id INTEGER,
    lifecycle_event_id INTEGER,
    result_payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(batch_item_id) REFERENCES employee_bulk_batch_items(id) ON DELETE CASCADE,
    FOREIGN KEY(resignation_id) REFERENCES employee_resignations(id) ON DELETE RESTRICT,
    FOREIGN KEY(lifecycle_event_id) REFERENCES employee_lifecycle_events(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_employee_lifecycle_events_employee
ON employee_lifecycle_events(employee_id,created_at DESC);

CREATE INDEX IF NOT EXISTS idx_employee_lifecycle_events_batch
ON employee_lifecycle_events(batch_id,id);
