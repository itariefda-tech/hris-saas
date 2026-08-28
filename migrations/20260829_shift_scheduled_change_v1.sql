-- Additive workflow/evidence only. employee_rosters remains the dated schedule authority.
CREATE TABLE IF NOT EXISTS shift_scheduled_changes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    change_key TEXT NOT NULL UNIQUE,
    tenant_id INTEGER NOT NULL,
    client_id INTEGER NOT NULL,
    site_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('preview_ready', 'approved', 'applied', 'rejected', 'cancelled', 'blocked')),
    reason_source TEXT NOT NULL CHECK(reason_source IN ('client_request', 'so_request', 'operational_refresh')),
    reason_note TEXT NOT NULL,
    effective_from TEXT NOT NULL,
    revision_to TEXT NOT NULL,
    work_mode_policy_id INTEGER NOT NULL,
    request_json TEXT NOT NULL,
    preview_json TEXT NOT NULL,
    source_checksum TEXT NOT NULL,
    result_json TEXT,
    revision INTEGER NOT NULL DEFAULT 1,
    requested_by_user_id INTEGER NOT NULL,
    approved_by_user_id INTEGER,
    applied_by_user_id INTEGER,
    requested_at TEXT NOT NULL,
    approved_at TEXT,
    applied_at TEXT,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
    FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE RESTRICT,
    FOREIGN KEY (site_id) REFERENCES sites(id) ON DELETE RESTRICT,
    FOREIGN KEY (work_mode_policy_id) REFERENCES work_mode_policies(id) ON DELETE RESTRICT,
    FOREIGN KEY (requested_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
    FOREIGN KEY (approved_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
    FOREIGN KEY (applied_by_user_id) REFERENCES users(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_shift_scheduled_changes_scope_status
ON shift_scheduled_changes(tenant_id, client_id, site_id, status, effective_from);

CREATE TABLE IF NOT EXISTS shift_scheduled_change_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    change_id INTEGER NOT NULL,
    tenant_id INTEGER NOT NULL,
    event_type TEXT NOT NULL CHECK(event_type IN ('PREVIEW', 'APPROVE', 'APPLY')),
    revision INTEGER NOT NULL,
    actor_user_id INTEGER NOT NULL,
    details_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (change_id) REFERENCES shift_scheduled_changes(id) ON DELETE RESTRICT,
    FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
    FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_shift_scheduled_change_events_change
ON shift_scheduled_change_events(change_id, id);
