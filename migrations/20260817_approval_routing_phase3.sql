-- Approval Routing Phase 3: additive Leave <-> planned Duty Coverage linkage.
-- Domain state remains owned by leave_requests and duty_coverage_cases.

CREATE TABLE IF NOT EXISTS duty_coverage_coordinator_assignments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  responsibility_key TEXT NOT NULL UNIQUE,
  tenant_id INTEGER NOT NULL,
  scope_type TEXT NOT NULL CHECK(scope_type IN ('SITE', 'CLIENT')),
  scope_id INTEGER NOT NULL,
  employee_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL,
  assignment_id INTEGER NOT NULL,
  responsibility_type TEXT NOT NULL DEFAULT 'DUTY_COVERAGE_OPERATIONAL_LEAD'
    CHECK(responsibility_type = 'DUTY_COVERAGE_OPERATIONAL_LEAD'),
  effective_from TEXT NOT NULL,
  effective_to TEXT,
  status TEXT NOT NULL DEFAULT 'ACTIVE'
    CHECK(status IN ('ACTIVE', 'ENDED', 'EXPIRED', 'REVOKED')),
  ended_by_user_id INTEGER,
  ended_at TEXT,
  end_reason TEXT CHECK(end_reason IS NULL OR length(end_reason) <= 500),
  created_by_user_id INTEGER NOT NULL,
  created_at TEXT NOT NULL,
  updated_by_user_id INTEGER NOT NULL,
  updated_at TEXT NOT NULL,
  CHECK(effective_to IS NULL OR effective_to >= effective_from),
  FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
  FOREIGN KEY(employee_id) REFERENCES employees(id) ON DELETE RESTRICT,
  FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(assignment_id) REFERENCES assignments(id) ON DELETE RESTRICT,
  FOREIGN KEY(ended_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(created_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(updated_by_user_id) REFERENCES users(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS leave_duty_coverage_links (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  link_key TEXT NOT NULL UNIQUE,
  tenant_id INTEGER NOT NULL,
  leave_request_id INTEGER NOT NULL,
  duty_date TEXT NOT NULL,
  duty_coverage_case_id INTEGER,
  approval_instance_id INTEGER NOT NULL,
  approval_reference_snapshot TEXT NOT NULL,
  leave_revision_snapshot INTEGER NOT NULL CHECK(leave_revision_snapshot >= 1),
  leave_material_checksum TEXT NOT NULL CHECK(length(leave_material_checksum) = 64),
  policy_key_snapshot TEXT NOT NULL,
  policy_version_snapshot INTEGER NOT NULL CHECK(policy_version_snapshot >= 1),
  route_key_snapshot TEXT NOT NULL,
  coordinator_responsibility_id INTEGER NOT NULL,
  coordinator_user_id INTEGER NOT NULL,
  candidate_employee_id INTEGER,
  candidate_assignment_id INTEGER,
  candidate_checksum TEXT CHECK(candidate_checksum IS NULL OR length(candidate_checksum) = 64),
  consent_method TEXT CHECK(consent_method IS NULL OR consent_method IN ('in_person', 'phone', 'chat')),
  consent_recorded_at TEXT,
  status TEXT NOT NULL DEFAULT 'PENDING_COORDINATOR' CHECK(status IN (
    'PENDING_COORDINATOR', 'COORDINATED', 'ESCALATED_NO_REPLACEMENT',
    'REJECTED', 'CANCELLED', 'INVALIDATED', 'COMPLETED'
  )),
  revision INTEGER NOT NULL DEFAULT 1 CHECK(revision >= 1),
  created_by_user_id INTEGER NOT NULL,
  created_at TEXT NOT NULL,
  updated_by_user_id INTEGER NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
  FOREIGN KEY(leave_request_id) REFERENCES leave_requests(id) ON DELETE RESTRICT,
  FOREIGN KEY(duty_coverage_case_id) REFERENCES duty_coverage_cases(id) ON DELETE RESTRICT,
  FOREIGN KEY(approval_instance_id) REFERENCES approval_instances(id) ON DELETE RESTRICT,
  FOREIGN KEY(coordinator_responsibility_id) REFERENCES duty_coverage_coordinator_assignments(id) ON DELETE RESTRICT,
  FOREIGN KEY(coordinator_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(candidate_employee_id) REFERENCES employees(id) ON DELETE RESTRICT,
  FOREIGN KEY(candidate_assignment_id) REFERENCES assignments(id) ON DELETE RESTRICT,
  FOREIGN KEY(created_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(updated_by_user_id) REFERENCES users(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS leave_duty_coverage_link_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tenant_id INTEGER NOT NULL,
  link_id INTEGER NOT NULL,
  event_type TEXT NOT NULL,
  from_status TEXT,
  to_status TEXT,
  actor_user_id INTEGER NOT NULL,
  actor_role TEXT NOT NULL,
  reason_code TEXT,
  request_key TEXT,
  payload_checksum TEXT CHECK(payload_checksum IS NULL OR length(payload_checksum) = 64),
  result_json TEXT NOT NULL DEFAULT '{}',
  details_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL,
  FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
  FOREIGN KEY(link_id) REFERENCES leave_duty_coverage_links(id) ON DELETE RESTRICT,
  FOREIGN KEY(actor_user_id) REFERENCES users(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_dc_coordinator_resolution
  ON duty_coverage_coordinator_assignments(
    tenant_id, scope_type, scope_id, status, effective_from, effective_to
  );
CREATE INDEX IF NOT EXISTS idx_dc_coordinator_user
  ON duty_coverage_coordinator_assignments(tenant_id, user_id, status, effective_from, effective_to);
CREATE UNIQUE INDEX IF NOT EXISTS uq_dc_coordinator_active_period
  ON duty_coverage_coordinator_assignments(
    tenant_id, scope_type, scope_id, effective_from
  ) WHERE status = 'ACTIVE';
CREATE UNIQUE INDEX IF NOT EXISTS uq_leave_dc_active_duty
  ON leave_duty_coverage_links(tenant_id, leave_request_id, duty_date)
  WHERE status IN ('PENDING_COORDINATOR', 'COORDINATED', 'ESCALATED_NO_REPLACEMENT');
CREATE UNIQUE INDEX IF NOT EXISTS uq_leave_dc_active_case
  ON leave_duty_coverage_links(tenant_id, duty_coverage_case_id)
  WHERE duty_coverage_case_id IS NOT NULL
    AND status IN ('PENDING_COORDINATOR', 'COORDINATED', 'ESCALATED_NO_REPLACEMENT');
CREATE INDEX IF NOT EXISTS idx_leave_dc_link_task
  ON leave_duty_coverage_links(tenant_id, approval_instance_id, status);
CREATE INDEX IF NOT EXISTS idx_leave_dc_link_coordinator
  ON leave_duty_coverage_links(tenant_id, coordinator_user_id, status, duty_date);
CREATE INDEX IF NOT EXISTS idx_leave_dc_link_event
  ON leave_duty_coverage_link_events(tenant_id, link_id, id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_leave_dc_link_request
  ON leave_duty_coverage_link_events(tenant_id, request_key)
  WHERE request_key IS NOT NULL;

CREATE TRIGGER IF NOT EXISTS trg_dc_coordinator_no_delete
BEFORE DELETE ON duty_coverage_coordinator_assignments BEGIN
  SELECT RAISE(ABORT, 'coordinator responsibilities cannot be deleted');
END;
CREATE TRIGGER IF NOT EXISTS trg_leave_dc_links_no_delete
BEFORE DELETE ON leave_duty_coverage_links BEGIN
  SELECT RAISE(ABORT, 'leave duty coverage links cannot be deleted');
END;
CREATE TRIGGER IF NOT EXISTS trg_leave_dc_link_events_no_update
BEFORE UPDATE ON leave_duty_coverage_link_events BEGIN
  SELECT RAISE(ABORT, 'leave duty coverage link events are immutable');
END;
CREATE TRIGGER IF NOT EXISTS trg_leave_dc_link_events_no_delete
BEFORE DELETE ON leave_duty_coverage_link_events BEGIN
  SELECT RAISE(ABORT, 'leave duty coverage link events are immutable');
END;
