-- Employee assisted account Phase K.
-- Plaintext temporary credentials are never persisted by this schema.

CREATE TABLE IF NOT EXISTS employee_account_provisionings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id INTEGER NOT NULL,
    employee_id INTEGER NOT NULL UNIQUE,
    user_id INTEGER NOT NULL UNIQUE,
    status TEXT NOT NULL CHECK (status IN ('SETUP_PENDING','READY','DISABLED')),
    credential_version INTEGER NOT NULL DEFAULT 1,
    credential_issued_at TEXT NOT NULL,
    credential_expires_at TEXT NOT NULL,
    created_by_user_id INTEGER NOT NULL,
    updated_by_user_id INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
    FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE RESTRICT,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT,
    FOREIGN KEY (created_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
    FOREIGN KEY (updated_by_user_id) REFERENCES users(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS employee_account_credential_issues (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    provisioning_id INTEGER NOT NULL,
    tenant_id INTEGER NOT NULL,
    employee_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    credential_version INTEGER NOT NULL,
    issue_type TEXT NOT NULL CHECK (issue_type IN ('INITIAL','REISSUE')),
    status TEXT NOT NULL CHECK (status IN ('ACTIVE','REVOKED','EXPIRED','CONSUMED')),
    expires_at TEXT NOT NULL,
    issued_by_user_id INTEGER NOT NULL,
    issued_at TEXT NOT NULL,
    revoked_at TEXT,
    revocation_reason TEXT,
    idempotency_key_hash TEXT,
    UNIQUE(provisioning_id, credential_version),
    UNIQUE(tenant_id, issued_by_user_id, employee_id, idempotency_key_hash),
    FOREIGN KEY (provisioning_id) REFERENCES employee_account_provisionings(id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
    FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE RESTRICT,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT,
    FOREIGN KEY (issued_by_user_id) REFERENCES users(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS employee_bulk_account_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_item_id INTEGER NOT NULL UNIQUE,
    provisioning_id INTEGER,
    user_id INTEGER,
    credential_issue_id INTEGER,
    result_payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (batch_item_id) REFERENCES employee_bulk_batch_items(id) ON DELETE CASCADE,
    FOREIGN KEY (provisioning_id) REFERENCES employee_account_provisionings(id) ON DELETE RESTRICT,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT,
    FOREIGN KEY (credential_issue_id) REFERENCES employee_account_credential_issues(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_employee_account_provisioning_tenant_status
ON employee_account_provisionings(tenant_id,status,updated_at DESC);

CREATE INDEX IF NOT EXISTS idx_employee_account_issues_provisioning
ON employee_account_credential_issues(provisioning_id,status,credential_version DESC);

CREATE INDEX IF NOT EXISTS idx_employee_account_issues_user
ON employee_account_credential_issues(user_id,status,issued_at DESC);
