CREATE TABLE IF NOT EXISTS certificate_types (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id INTEGER NOT NULL,
    certificate_code TEXT NOT NULL,
    certificate_name TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'OTHER',
    issuing_organization TEXT,
    execution_date TEXT,
    validity_type TEXT NOT NULL DEFAULT 'LIFETIME',
    validity_months INTEGER,
    notes TEXT,
    status TEXT NOT NULL DEFAULT 'ACTIVE',
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    created_by_user_id INTEGER,
    updated_at TEXT,
    updated_by_user_id INTEGER,
    deleted_at TEXT,
    deleted_by INTEGER,
    delete_reason TEXT
);

ALTER TABLE employee_certifications ADD COLUMN certificate_type_id INTEGER;

CREATE UNIQUE INDEX IF NOT EXISTS idx_certificate_types_code_unique
ON certificate_types(tenant_id, certificate_code)
WHERE deleted_at IS NULL;

CREATE INDEX IF NOT EXISTS idx_certificate_types_tenant_status
ON certificate_types(tenant_id, status, deleted_at, sort_order, certificate_name);

CREATE INDEX IF NOT EXISTS idx_employee_certifications_type
ON employee_certifications(certificate_type_id, employee_id, deleted_at);
