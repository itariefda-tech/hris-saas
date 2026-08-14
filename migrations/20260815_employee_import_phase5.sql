-- Employee import Phase 5 atomic core batch commit metadata.
-- Apply after 20260814_employee_import_phase4.sql. Runtime applies equivalent
-- idempotent column checks in ensure_employee_import_phase4_schema().
ALTER TABLE employee_import_batches ADD COLUMN commit_status TEXT NOT NULL DEFAULT 'NOT_STARTED';
ALTER TABLE employee_import_batches ADD COLUMN claim_token TEXT;
ALTER TABLE employee_import_batches ADD COLUMN idempotency_key TEXT;
ALTER TABLE employee_import_batches ADD COLUMN commit_result_json TEXT;
ALTER TABLE employee_import_batches ADD COLUMN commit_error_code TEXT;
ALTER TABLE employee_import_batches ADD COLUMN commit_started_at TEXT;
ALTER TABLE employee_import_batches ADD COLUMN committed_at TEXT;
ALTER TABLE employee_import_batches ADD COLUMN file_cleaned_at TEXT;

CREATE TABLE IF NOT EXISTS employee_import_created_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id INTEGER NOT NULL,
    batch_id TEXT NOT NULL,
    employee_id INTEGER NOT NULL,
    employee_number TEXT NOT NULL,
    row_number INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(batch_id, employee_id),
    UNIQUE(batch_id, employee_number),
    FOREIGN KEY(batch_id) REFERENCES employee_import_batches(batch_id) ON DELETE CASCADE,
    FOREIGN KEY(employee_id) REFERENCES employees(id) ON DELETE RESTRICT
);
CREATE INDEX IF NOT EXISTS idx_employee_import_created_batch
    ON employee_import_created_records(tenant_id, batch_id, row_number);
