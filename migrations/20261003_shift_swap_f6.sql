CREATE TABLE IF NOT EXISTS shift_swap_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    swap_key TEXT NOT NULL UNIQUE,
    tenant_id INTEGER NOT NULL,
    site_id INTEGER NOT NULL,
    client_id INTEGER NOT NULL,
    requester_employee_id INTEGER NOT NULL,
    requester_user_id INTEGER NOT NULL,
    partner_employee_id INTEGER NOT NULL,
    partner_user_id INTEGER NOT NULL,
    requester_roster_id INTEGER NOT NULL,
    partner_roster_id INTEGER NOT NULL,
    first_duty_date TEXT NOT NULL,
    second_duty_date TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN (
        'PENDING_PARTNER','PENDING_APPROVAL','APPLIED','REJECTED','CANCELLED'
    )),
    reason_note TEXT NOT NULL,
    source_snapshot_json TEXT NOT NULL,
    source_checksum TEXT NOT NULL,
    result_json TEXT,
    approval_task_key TEXT,
    partner_consented_at TEXT,
    partner_consented_by_user_id INTEGER,
    requested_at TEXT NOT NULL,
    decided_at TEXT,
    decided_by_user_id INTEGER,
    cancelled_at TEXT,
    cancelled_by_user_id INTEGER,
    revision INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (requester_roster_id) REFERENCES employee_rosters(id) ON DELETE RESTRICT,
    FOREIGN KEY (partner_roster_id) REFERENCES employee_rosters(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_shift_swap_participants
ON shift_swap_requests(tenant_id, requester_user_id, partner_user_id, status);

CREATE INDEX IF NOT EXISTS idx_shift_swap_approval_task
ON shift_swap_requests(tenant_id, approval_task_key);

CREATE TABLE IF NOT EXISTS shift_swap_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id INTEGER NOT NULL,
    tenant_id INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    actor_user_id INTEGER NOT NULL,
    reason_code TEXT,
    details_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (request_id) REFERENCES shift_swap_requests(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_shift_swap_events_request
ON shift_swap_events(tenant_id, request_id, id);

CREATE TRIGGER IF NOT EXISTS trg_shift_swap_events_no_update
BEFORE UPDATE ON shift_swap_events
BEGIN
    SELECT RAISE(ABORT, 'shift_swap_events are append-only');
END;

CREATE TRIGGER IF NOT EXISTS trg_shift_swap_events_no_delete
BEFORE DELETE ON shift_swap_events
BEGIN
    SELECT RAISE(ABORT, 'shift_swap_events are append-only');
END;
