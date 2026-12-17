-- Additive pre-checkout Client Overtime authorization lifecycle.
-- Actual Overtime claims remain owned by overtime_requests/calculations.
CREATE TABLE IF NOT EXISTS overtime_authorizations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_key TEXT NOT NULL UNIQUE,
    idempotency_key TEXT NOT NULL UNIQUE,
    approval_revision INTEGER NOT NULL DEFAULT 1,
    tenant_id INTEGER NOT NULL,
    employee_id INTEGER NOT NULL,
    employee_user_id INTEGER,
    employee_email TEXT,
    assignment_id INTEGER,
    client_id INTEGER,
    site_id INTEGER,
    roster_id INTEGER NOT NULL,
    shift_id INTEGER,
    work_date TEXT NOT NULL,
    scheduled_start TEXT NOT NULL,
    scheduled_end TEXT NOT NULL,
    is_overnight INTEGER NOT NULL DEFAULT 0,
    timezone TEXT NOT NULL DEFAULT 'Asia/Jakarta',
    requested_minutes INTEGER NOT NULL,
    approved_minutes INTEGER NOT NULL DEFAULT 0,
    reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'submitted'
        CHECK(status IN ('submitted', 'approved', 'rejected', 'cancelled')),
    lifecycle_stage TEXT NOT NULL DEFAULT 'awaiting_approval'
        CHECK(lifecycle_stage IN (
            'awaiting_approval', 'awaiting_checkout', 'in_progress',
            'checkout_recorded', 'over_cap', 'no_overtime',
            'claim_created', 'claim_conflict', 'policy_blocked'
        )),
    checkout_event_id INTEGER,
    checkout_at TEXT,
    observed_minutes INTEGER NOT NULL DEFAULT 0,
    actual_minutes INTEGER NOT NULL DEFAULT 0,
    over_cap_minutes INTEGER NOT NULL DEFAULT 0,
    claim_request_id INTEGER,
    source_snapshot_json TEXT NOT NULL,
    submitted_by_user_id INTEGER,
    submitted_by_email TEXT,
    submitted_at TEXT NOT NULL,
    approved_by_user_id INTEGER,
    approved_by_email TEXT,
    approved_at TEXT,
    rejected_by_user_id INTEGER,
    rejected_by_email TEXT,
    rejected_at TEXT,
    rejection_reason TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (claim_request_id) REFERENCES overtime_requests(id) ON DELETE RESTRICT
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_overtime_authorization_active_roster
ON overtime_authorizations(employee_id, work_date, roster_id)
WHERE status IN ('submitted', 'approved');

CREATE INDEX IF NOT EXISTS idx_overtime_authorizations_scope_status
ON overtime_authorizations(tenant_id, client_id, site_id, status, work_date);

CREATE INDEX IF NOT EXISTS idx_overtime_authorizations_employee_date
ON overtime_authorizations(employee_id, work_date, status);

CREATE TABLE IF NOT EXISTS overtime_authorization_histories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    authorization_id INTEGER NOT NULL,
    action TEXT NOT NULL,
    from_status TEXT,
    to_status TEXT NOT NULL,
    actor_user_id INTEGER,
    actor_email TEXT,
    note TEXT,
    metadata_json TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (authorization_id) REFERENCES overtime_authorizations(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_overtime_authorization_history
ON overtime_authorization_histories(authorization_id, created_at);
