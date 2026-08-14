-- Employee import Phase 4: additive staging and validation metadata only.
-- Runtime applies the equivalent idempotent schema from
-- services.employee.import_validation.ensure_employee_import_phase4_schema.
-- No Employee or Employee child row is created by this migration.
CREATE TABLE IF NOT EXISTS employee_import_batches (
    id INTEGER PRIMARY KEY AUTOINCREMENT, batch_id TEXT NOT NULL UNIQUE,
    tenant_id INTEGER NOT NULL, actor_user_id INTEGER NOT NULL,
    status TEXT NOT NULL, original_filename TEXT NOT NULL, storage_key TEXT NOT NULL UNIQUE,
    file_sha256 TEXT NOT NULL, file_size INTEGER NOT NULL, template_version TEXT,
    reference_snapshot_hash TEXT, employee_count INTEGER NOT NULL DEFAULT 0,
    child_count INTEGER NOT NULL DEFAULT 0, issue_count INTEGER NOT NULL DEFAULT 0,
    error_count INTEGER NOT NULL DEFAULT 0, warning_count INTEGER NOT NULL DEFAULT 0,
    preview_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL, expires_at TEXT NOT NULL, validated_at TEXT
);
CREATE TABLE IF NOT EXISTS employee_import_issues (
    id INTEGER PRIMARY KEY AUTOINCREMENT, tenant_id INTEGER NOT NULL, batch_id TEXT NOT NULL,
    severity TEXT NOT NULL, code TEXT NOT NULL, sheet_name TEXT, row_number INTEGER,
    column_name TEXT, safe_message TEXT NOT NULL, created_at TEXT NOT NULL,
    FOREIGN KEY(batch_id) REFERENCES employee_import_batches(batch_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_employee_import_batches_tenant_status ON employee_import_batches(tenant_id,status,created_at DESC);
CREATE INDEX IF NOT EXISTS idx_employee_import_batches_actor ON employee_import_batches(tenant_id,actor_user_id,created_at DESC);
CREATE INDEX IF NOT EXISTS idx_employee_import_issues_batch ON employee_import_issues(tenant_id,batch_id,severity,sheet_name,row_number);
