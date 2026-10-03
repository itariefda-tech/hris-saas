-- Approval Routing Phase 2 additive, default-off persistence foundation.
-- This schema owns routing metadata only. It does not mutate or replace domain
-- request/status tables, canonical Roster, Attendance, Timesheet, Overtime, or Payroll.

CREATE TABLE IF NOT EXISTS approval_routing_policies (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  policy_key TEXT NOT NULL UNIQUE,
  tenant_id INTEGER NOT NULL,
  approval_type TEXT NOT NULL,
  scope_type TEXT NOT NULL CHECK(scope_type IN ('SITE', 'CLIENT', 'TENANT')),
  scope_id INTEGER,
  route_key TEXT NOT NULL CHECK(route_key IN (
    'legacy_current',
    'admin_direct',
    'supervisor_primary',
    'supervisor_then_admin',
    'coordinator_primary',
    'coordinator_or_admin',
    'coordinator_then_supervisor',
    'coordinator_then_admin',
    'coordinator_then_supervisor_then_admin'
  )),
  sla_minutes INTEGER NOT NULL CHECK(sla_minutes BETWEEN 1 AND 525600),
  takeover_after_sla INTEGER NOT NULL DEFAULT 0 CHECK(takeover_after_sla IN (0, 1)),
  risk_rules_json TEXT NOT NULL DEFAULT '{}',
  version INTEGER NOT NULL CHECK(version >= 1),
  effective_from TEXT NOT NULL,
  effective_to TEXT,
  status TEXT NOT NULL DEFAULT 'DRAFT' CHECK(status IN ('DRAFT', 'ACTIVE', 'INACTIVE', 'EXPIRED')),
  activated_by_user_id INTEGER,
  activated_at TEXT,
  deactivated_by_user_id INTEGER,
  deactivated_at TEXT,
  created_by_user_id INTEGER NOT NULL,
  created_at TEXT NOT NULL,
  updated_by_user_id INTEGER NOT NULL,
  updated_at TEXT NOT NULL,
  CHECK(
    (scope_type = 'TENANT' AND scope_id IS NULL) OR
    (scope_type IN ('SITE', 'CLIENT') AND scope_id IS NOT NULL)
  ),
  CHECK(effective_to IS NULL OR effective_to >= effective_from),
  FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
  FOREIGN KEY(activated_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(deactivated_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(created_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(updated_by_user_id) REFERENCES users(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS approval_approver_assignments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  assignment_key TEXT NOT NULL UNIQUE,
  tenant_id INTEGER NOT NULL,
  approval_type TEXT NOT NULL,
  scope_type TEXT NOT NULL CHECK(scope_type IN ('SITE', 'CLIENT', 'TENANT')),
  scope_id INTEGER,
  step_type TEXT NOT NULL CHECK(step_type IN ('SUPERVISOR', 'ADMIN')),
  user_id INTEGER NOT NULL,
  assignment_role TEXT NOT NULL CHECK(assignment_role IN ('PRIMARY', 'BACKUP')),
  priority INTEGER NOT NULL DEFAULT 0 CHECK(priority BETWEEN 0 AND 100),
  effective_from TEXT NOT NULL,
  effective_to TEXT,
  status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE', 'ENDED', 'EXPIRED', 'REVOKED')),
  ended_by_user_id INTEGER,
  ended_at TEXT,
  end_reason TEXT CHECK(end_reason IS NULL OR length(end_reason) <= 500),
  created_by_user_id INTEGER NOT NULL,
  created_at TEXT NOT NULL,
  updated_by_user_id INTEGER NOT NULL,
  updated_at TEXT NOT NULL,
  CHECK(
    (scope_type = 'TENANT' AND scope_id IS NULL) OR
    (scope_type IN ('SITE', 'CLIENT') AND scope_id IS NOT NULL)
  ),
  CHECK(effective_to IS NULL OR effective_to >= effective_from),
  CHECK(
    (assignment_role = 'PRIMARY' AND priority = 0) OR
    (assignment_role = 'BACKUP' AND priority >= 1)
  ),
  FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
  FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(ended_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(created_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(updated_by_user_id) REFERENCES users(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS approval_instances (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  task_key TEXT NOT NULL UNIQUE,
  tenant_id INTEGER NOT NULL,
  approval_type TEXT NOT NULL,
  domain_reference TEXT NOT NULL,
  domain_status TEXT NOT NULL,
  domain_revision INTEGER NOT NULL CHECK(domain_revision >= 1),
  material_checksum TEXT NOT NULL CHECK(length(material_checksum) = 64),
  adapter_key TEXT NOT NULL,
  adapter_version INTEGER NOT NULL DEFAULT 1 CHECK(adapter_version >= 1),
  policy_id INTEGER NOT NULL,
  policy_key_snapshot TEXT NOT NULL,
  policy_version INTEGER NOT NULL CHECK(policy_version >= 1),
  route_key TEXT NOT NULL,
  scope_type TEXT NOT NULL CHECK(scope_type IN ('SITE', 'CLIENT', 'TENANT')),
  scope_id INTEGER,
  client_id INTEGER,
  site_id INTEGER,
  requester_user_id INTEGER,
  routing_status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(routing_status IN ('ACTIVE', 'BLOCKED', 'COMPLETED', 'CANCELLED', 'INVALIDATED')),
  current_step_sequence INTEGER NOT NULL DEFAULT 1 CHECK(current_step_sequence >= 1),
  revision INTEGER NOT NULL DEFAULT 1 CHECK(revision >= 1),
  sla_due_at TEXT NOT NULL,
  takeover_after_at TEXT,
  completed_at TEXT,
  cancelled_at TEXT,
  invalidated_at TEXT,
  consistency_checked_at TEXT,
  consistency_state TEXT CHECK(consistency_state IS NULL OR consistency_state IN ('CONSISTENT', 'MISMATCH')),
  created_by_user_id INTEGER NOT NULL,
  created_at TEXT NOT NULL,
  updated_by_user_id INTEGER NOT NULL,
  updated_at TEXT NOT NULL,
  CHECK(
    (scope_type = 'TENANT' AND scope_id IS NULL) OR
    (scope_type IN ('SITE', 'CLIENT') AND scope_id IS NOT NULL)
  ),
  FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
  FOREIGN KEY(policy_id) REFERENCES approval_routing_policies(id) ON DELETE RESTRICT,
  FOREIGN KEY(requester_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(created_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(updated_by_user_id) REFERENCES users(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS approval_delegations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  delegation_key TEXT NOT NULL UNIQUE,
  tenant_id INTEGER NOT NULL,
  approval_type TEXT NOT NULL,
  scope_type TEXT NOT NULL CHECK(scope_type IN ('SITE', 'CLIENT', 'TENANT')),
  scope_id INTEGER,
  delegator_user_id INTEGER NOT NULL,
  delegatee_user_id INTEGER NOT NULL,
  effective_from TEXT NOT NULL,
  effective_to TEXT NOT NULL,
  reason_code TEXT NOT NULL,
  reason_note TEXT CHECK(reason_note IS NULL OR length(reason_note) <= 500),
  status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE', 'ENDED', 'EXPIRED', 'REVOKED')),
  created_by_user_id INTEGER NOT NULL,
  created_at TEXT NOT NULL,
  updated_by_user_id INTEGER NOT NULL,
  updated_at TEXT NOT NULL,
  CHECK(delegator_user_id <> delegatee_user_id),
  CHECK(effective_to >= effective_from),
  CHECK(
    (scope_type = 'TENANT' AND scope_id IS NULL) OR
    (scope_type IN ('SITE', 'CLIENT') AND scope_id IS NOT NULL)
  ),
  FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
  FOREIGN KEY(delegator_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(delegatee_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(created_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(updated_by_user_id) REFERENCES users(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS approval_steps (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  step_key TEXT NOT NULL UNIQUE,
  tenant_id INTEGER NOT NULL,
  instance_id INTEGER NOT NULL,
  sequence INTEGER NOT NULL CHECK(sequence >= 1),
  step_type TEXT NOT NULL CHECK(step_type IN ('COORDINATOR', 'SUPERVISOR', 'ADMIN')),
  status TEXT NOT NULL CHECK(status IN ('WAITING', 'PENDING', 'APPROVED', 'REJECTED', 'CANCELLED', 'INVALIDATED')),
  assignment_id INTEGER,
  original_assigned_user_id INTEGER NOT NULL,
  assigned_user_id INTEGER NOT NULL,
  delegation_id INTEGER,
  expected_domain_revision INTEGER NOT NULL CHECK(expected_domain_revision >= 1),
  expected_material_checksum TEXT NOT NULL CHECK(length(expected_material_checksum) = 64),
  due_at TEXT NOT NULL,
  reminder_sent_at TEXT,
  escalated_at TEXT,
  decision TEXT CHECK(decision IS NULL OR decision IN ('APPROVE', 'REJECT')),
  reason_code TEXT,
  decision_note TEXT CHECK(decision_note IS NULL OR length(decision_note) <= 500),
  decided_by_user_id INTEGER,
  decided_at TEXT,
  decision_request_key TEXT,
  decision_payload_checksum TEXT CHECK(decision_payload_checksum IS NULL OR length(decision_payload_checksum) = 64),
  decision_result_json TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
  FOREIGN KEY(instance_id) REFERENCES approval_instances(id) ON DELETE RESTRICT,
  FOREIGN KEY(assignment_id) REFERENCES approval_approver_assignments(id) ON DELETE RESTRICT,
  FOREIGN KEY(original_assigned_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(assigned_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(delegation_id) REFERENCES approval_delegations(id) ON DELETE RESTRICT,
  FOREIGN KEY(decided_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  UNIQUE(instance_id, sequence)
);

CREATE TABLE IF NOT EXISTS approval_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tenant_id INTEGER NOT NULL,
  instance_id INTEGER NOT NULL,
  step_id INTEGER,
  event_type TEXT NOT NULL,
  actor_user_id INTEGER,
  actor_role TEXT,
  reason_code TEXT,
  details_json TEXT NOT NULL DEFAULT '{}',
  dedupe_key TEXT,
  correlation_key TEXT,
  created_at TEXT NOT NULL,
  FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
  FOREIGN KEY(instance_id) REFERENCES approval_instances(id) ON DELETE RESTRICT,
  FOREIGN KEY(step_id) REFERENCES approval_steps(id) ON DELETE RESTRICT,
  FOREIGN KEY(actor_user_id) REFERENCES users(id) ON DELETE RESTRICT
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_approval_policy_version
  ON approval_routing_policies(tenant_id, approval_type, scope_type, COALESCE(scope_id, 0), version);
CREATE INDEX IF NOT EXISTS idx_approval_policy_resolution
  ON approval_routing_policies(tenant_id, approval_type, status, scope_type, scope_id, effective_from, effective_to, version);
CREATE INDEX IF NOT EXISTS idx_approval_assignment_resolution
  ON approval_approver_assignments(tenant_id, approval_type, scope_type, scope_id, step_type, status, effective_from, effective_to, assignment_role, priority);
CREATE INDEX IF NOT EXISTS idx_approval_assignment_user
  ON approval_approver_assignments(tenant_id, user_id, status, effective_from, effective_to);
CREATE UNIQUE INDEX IF NOT EXISTS uq_approval_active_assignment_priority
  ON approval_approver_assignments(
    tenant_id, approval_type, scope_type, COALESCE(scope_id, 0), step_type,
    assignment_role, priority, effective_from
  ) WHERE status = 'ACTIVE';
CREATE UNIQUE INDEX IF NOT EXISTS uq_approval_active_domain_revision
  ON approval_instances(tenant_id, approval_type, domain_reference, domain_revision)
  WHERE routing_status IN ('ACTIVE', 'BLOCKED');
CREATE INDEX IF NOT EXISTS idx_approval_instance_inbox
  ON approval_instances(tenant_id, routing_status, approval_type, sla_due_at, id);
CREATE INDEX IF NOT EXISTS idx_approval_instance_scope
  ON approval_instances(tenant_id, scope_type, scope_id, routing_status, id);
CREATE INDEX IF NOT EXISTS idx_approval_step_assignee
  ON approval_steps(tenant_id, assigned_user_id, status, due_at, id);
CREATE INDEX IF NOT EXISTS idx_approval_step_sla
  ON approval_steps(tenant_id, status, due_at, reminder_sent_at, escalated_at, id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_approval_decision_request_key
  ON approval_steps(tenant_id, decision_request_key)
  WHERE decision_request_key IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_approval_delegation_resolution
  ON approval_delegations(tenant_id, approval_type, delegator_user_id, status, effective_from, effective_to);
CREATE INDEX IF NOT EXISTS idx_approval_event_instance
  ON approval_events(tenant_id, instance_id, id);
CREATE INDEX IF NOT EXISTS idx_approval_event_type_created
  ON approval_events(tenant_id, event_type, created_at, id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_approval_event_dedupe
  ON approval_events(tenant_id, instance_id, event_type, dedupe_key)
  WHERE dedupe_key IS NOT NULL;

CREATE TRIGGER IF NOT EXISTS trg_approval_events_no_update
BEFORE UPDATE ON approval_events BEGIN
  SELECT RAISE(ABORT, 'approval_events are immutable');
END;
CREATE TRIGGER IF NOT EXISTS trg_approval_events_no_delete
BEFORE DELETE ON approval_events BEGIN
  SELECT RAISE(ABORT, 'approval_events are immutable');
END;
CREATE TRIGGER IF NOT EXISTS trg_approval_policies_no_delete
BEFORE DELETE ON approval_routing_policies BEGIN
  SELECT RAISE(ABORT, 'approval_routing_policies cannot be deleted');
END;
CREATE TRIGGER IF NOT EXISTS trg_approval_assignments_no_delete
BEFORE DELETE ON approval_approver_assignments BEGIN
  SELECT RAISE(ABORT, 'approval_approver_assignments cannot be deleted');
END;
CREATE TRIGGER IF NOT EXISTS trg_approval_instances_no_delete
BEFORE DELETE ON approval_instances BEGIN
  SELECT RAISE(ABORT, 'approval_instances cannot be deleted');
END;
CREATE TRIGGER IF NOT EXISTS trg_approval_steps_no_delete
BEFORE DELETE ON approval_steps BEGIN
  SELECT RAISE(ABORT, 'approval_steps cannot be deleted');
END;
CREATE TRIGGER IF NOT EXISTS trg_approval_delegations_no_delete
BEFORE DELETE ON approval_delegations BEGIN
  SELECT RAISE(ABORT, 'approval_delegations cannot be deleted');
END;
