-- Public recruitment intake remains separate from canonical Employee identity.
-- Applicant documents are metadata-only here; file bytes live in private storage.
CREATE TABLE IF NOT EXISTS recruitment_applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_number TEXT NOT NULL UNIQUE,
    tenant_id INTEGER,
    position_code TEXT NOT NULL,
    position_name TEXT NOT NULL,
    project_reference TEXT,
    preferred_location TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'SUBMITTED'
        CHECK (status IN ('SUBMITTED', 'IN_REVIEW', 'SHORTLISTED', 'REJECTED', 'HIRED', 'WITHDRAWN')),
    full_name TEXT NOT NULL,
    nickname TEXT,
    nik TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT NOT NULL,
    whatsapp TEXT,
    birth_place TEXT NOT NULL,
    birth_date TEXT NOT NULL,
    gender TEXT NOT NULL,
    last_education TEXT NOT NULL,
    security_certificate_level TEXT NOT NULL,
    security_experience_years REAL NOT NULL DEFAULT 0,
    available_start_date TEXT,
    accepted_employee_id INTEGER,
    accepted_by_user_id INTEGER,
    accepted_at TEXT,
    handoff_snapshot_json TEXT,
    revision INTEGER NOT NULL DEFAULT 1,
    submission_fingerprint TEXT NOT NULL,
    idempotency_key TEXT NOT NULL UNIQUE,
    payload_json TEXT NOT NULL,
    consent_version TEXT NOT NULL DEFAULT '2026-09-11',
    submitted_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE SET NULL,
    FOREIGN KEY (accepted_employee_id) REFERENCES employees(id) ON DELETE RESTRICT,
    FOREIGN KEY (accepted_by_user_id) REFERENCES users(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS idx_recruitment_status_submitted ON recruitment_applications(status, submitted_at DESC);
CREATE INDEX IF NOT EXISTS idx_recruitment_tenant_status ON recruitment_applications(tenant_id, status, submitted_at DESC);
CREATE INDEX IF NOT EXISTS idx_recruitment_nik ON recruitment_applications(nik);
CREATE INDEX IF NOT EXISTS idx_recruitment_fingerprint_time ON recruitment_applications(submission_fingerprint, submitted_at DESC);

CREATE TABLE IF NOT EXISTS recruitment_documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL,
    document_type TEXT NOT NULL,
    original_filename TEXT NOT NULL,
    storage_key TEXT NOT NULL UNIQUE,
    mime_type TEXT NOT NULL,
    file_size INTEGER NOT NULL,
    file_sha256 TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(application_id, document_type),
    FOREIGN KEY (application_id) REFERENCES recruitment_applications(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_recruitment_documents_application ON recruitment_documents(application_id, document_type);
