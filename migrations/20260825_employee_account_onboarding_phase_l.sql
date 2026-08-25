-- Employee assisted-account first-login onboarding Phase L.
-- Photo bytes and password values are never persisted in onboarding events.

CREATE TABLE IF NOT EXISTS employee_account_onboarding_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    provisioning_id INTEGER NOT NULL,
    tenant_id INTEGER NOT NULL,
    employee_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    event_type TEXT NOT NULL CHECK (
        event_type IN ('PHOTO_RECORDED','PASSWORD_CHANGED','ONBOARDING_COMPLETED')
    ),
    capture_source TEXT CHECK (capture_source IN ('camera','upload')),
    event_payload_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (provisioning_id) REFERENCES employee_account_provisionings(id) ON DELETE CASCADE,
    FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
    FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE RESTRICT,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_employee_account_onboarding_events_provisioning
ON employee_account_onboarding_events(provisioning_id,event_type,created_at DESC);

CREATE INDEX IF NOT EXISTS idx_employee_account_onboarding_events_user
ON employee_account_onboarding_events(user_id,created_at DESC);
