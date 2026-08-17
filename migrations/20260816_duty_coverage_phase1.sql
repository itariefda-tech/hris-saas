-- Duty Coverage Phase 1 additive persistence foundation.
-- Runtime bootstrap uses services.duty_coverage.ensure_schema for the equivalent
-- idempotent SQLite contract. This migration does not mutate canonical rosters,
-- Leave, Assignment, Attendance, Timesheet, Overtime, or Payroll data.

CREATE TABLE IF NOT EXISTS duty_coverage_cases (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  case_key TEXT NOT NULL UNIQUE,
  tenant_id INTEGER NOT NULL,
  mode TEXT NOT NULL CHECK (mode IN ('planned', 'emergency')),
  status TEXT NOT NULL CHECK (status IN (
    'DRAFT', 'READY', 'PENDING_APPROVAL', 'APPROVED', 'APPLIED', 'CLOSED',
    'EMERGENCY_APPLIED', 'REVIEW_PENDING', 'REVIEWED', 'REVIEW_REJECTED',
    'REVIEW_OVERDUE', 'RECOVERY_REQUIRED', 'REJECTED', 'CANCELLED',
    'EXPIRED', 'APPLY_FAILED'
  )),
  original_roster_id INTEGER NOT NULL,
  absent_employee_id INTEGER NOT NULL,
  absent_employee_user_id INTEGER,
  leave_request_id INTEGER,
  replacement_employee_id INTEGER,
  replacement_employee_user_id INTEGER,
  replacement_assignment_id INTEGER,
  replacement_roster_id INTEGER,
  client_id INTEGER,
  site_id INTEGER NOT NULL,
  shift_id INTEGER NOT NULL,
  duty_date TEXT NOT NULL,
  timezone_snapshot TEXT NOT NULL DEFAULT 'Asia/Jakarta',
  shift_snapshot_json TEXT NOT NULL,
  work_mode_snapshot_json TEXT NOT NULL,
  original_roster_snapshot_json TEXT NOT NULL,
  replacement_before_snapshot_json TEXT,
  replacement_after_snapshot_json TEXT,
  reason_code TEXT NOT NULL,
  reason_note TEXT CHECK (reason_note IS NULL OR length(reason_note) <= 500),
  confirmation_method TEXT CHECK (
    confirmation_method IS NULL OR confirmation_method IN ('self_service', 'in_person', 'phone', 'chat')
  ),
  confirmed_by_user_id INTEGER,
  confirmed_at TEXT,
  approved_by_user_id INTEGER,
  approved_at TEXT,
  emergency_applied_by_user_id INTEGER,
  emergency_applied_at TEXT,
  review_due_at TEXT,
  reviewed_by_user_id INTEGER,
  reviewed_at TEXT,
  review_note TEXT CHECK (review_note IS NULL OR length(review_note) <= 500),
  apply_claim_token TEXT,
  apply_claimed_by_user_id INTEGER,
  apply_claimed_at TEXT,
  applied_at TEXT,
  revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
  created_by_user_id INTEGER NOT NULL,
  updated_by_user_id INTEGER NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  CHECK (replacement_employee_id IS NULL OR replacement_employee_id <> absent_employee_id),
  FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
  FOREIGN KEY(original_roster_id) REFERENCES employee_rosters(id) ON DELETE RESTRICT,
  FOREIGN KEY(absent_employee_id) REFERENCES employees(id) ON DELETE RESTRICT,
  FOREIGN KEY(absent_employee_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(leave_request_id) REFERENCES leave_requests(id) ON DELETE RESTRICT,
  FOREIGN KEY(replacement_employee_id) REFERENCES employees(id) ON DELETE RESTRICT,
  FOREIGN KEY(replacement_employee_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(replacement_assignment_id) REFERENCES assignments(id) ON DELETE RESTRICT,
  FOREIGN KEY(replacement_roster_id) REFERENCES employee_rosters(id) ON DELETE RESTRICT,
  FOREIGN KEY(client_id) REFERENCES clients(id) ON DELETE RESTRICT,
  FOREIGN KEY(site_id) REFERENCES sites(id) ON DELETE RESTRICT,
  FOREIGN KEY(shift_id) REFERENCES shifts(id) ON DELETE RESTRICT,
  FOREIGN KEY(created_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(updated_by_user_id) REFERENCES users(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS duty_coverage_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tenant_id INTEGER NOT NULL,
  case_id INTEGER NOT NULL,
  event_type TEXT NOT NULL,
  from_status TEXT,
  to_status TEXT,
  actor_user_id INTEGER NOT NULL,
  actor_role TEXT NOT NULL,
  reason_code TEXT,
  details_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL,
  FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
  FOREIGN KEY(case_id) REFERENCES duty_coverage_cases(id) ON DELETE RESTRICT,
  FOREIGN KEY(actor_user_id) REFERENCES users(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS duty_coverage_security_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tenant_id INTEGER NOT NULL,
  actor_user_id INTEGER NOT NULL,
  actor_role TEXT NOT NULL,
  denial_code TEXT NOT NULL,
  route_name TEXT NOT NULL,
  case_key_digest TEXT,
  site_id INTEGER,
  created_at TEXT NOT NULL,
  FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
  FOREIGN KEY(actor_user_id) REFERENCES users(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS duty_coverage_notification_outbox (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tenant_id INTEGER NOT NULL,
  case_id INTEGER NOT NULL,
  event_key TEXT NOT NULL,
  recipient_user_id INTEGER NOT NULL,
  title TEXT NOT NULL CHECK(length(title) <= 160),
  message TEXT NOT NULL CHECK(length(message) <= 1000),
  notification_type TEXT NOT NULL DEFAULT 'info',
  status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending', 'processing', 'failed', 'delivered')),
  attempt_count INTEGER NOT NULL DEFAULT 0 CHECK(attempt_count >= 0),
  max_attempts INTEGER NOT NULL DEFAULT 5 CHECK(max_attempts BETWEEN 1 AND 10),
  next_attempt_at TEXT NOT NULL,
  last_error_code TEXT,
  delivered_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
  FOREIGN KEY(case_id) REFERENCES duty_coverage_cases(id) ON DELETE RESTRICT,
  FOREIGN KEY(recipient_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  UNIQUE(tenant_id, case_id, event_key, recipient_user_id)
);

CREATE INDEX IF NOT EXISTS idx_duty_coverage_cases_tenant_status ON duty_coverage_cases(tenant_id, status, updated_at);
CREATE INDEX IF NOT EXISTS idx_duty_coverage_cases_tenant_site_date ON duty_coverage_cases(tenant_id, site_id, duty_date);
CREATE INDEX IF NOT EXISTS idx_duty_coverage_cases_review_due ON duty_coverage_cases(tenant_id, status, review_due_at);
CREATE INDEX IF NOT EXISTS idx_duty_coverage_cases_original_roster ON duty_coverage_cases(tenant_id, original_roster_id);
CREATE INDEX IF NOT EXISTS idx_duty_coverage_cases_leave ON duty_coverage_cases(tenant_id, leave_request_id);
CREATE INDEX IF NOT EXISTS idx_duty_coverage_cases_replacement_roster ON duty_coverage_cases(tenant_id, replacement_roster_id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_duty_coverage_active_origin ON duty_coverage_cases(tenant_id, original_roster_id)
  WHERE status NOT IN ('CLOSED', 'REJECTED', 'CANCELLED', 'EXPIRED');
CREATE UNIQUE INDEX IF NOT EXISTS uq_duty_coverage_apply_claim ON duty_coverage_cases(apply_claim_token)
  WHERE apply_claim_token IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_duty_coverage_events_case ON duty_coverage_events(tenant_id, case_id, id);
CREATE INDEX IF NOT EXISTS idx_duty_coverage_events_type_created ON duty_coverage_events(tenant_id, event_type, created_at);
CREATE INDEX IF NOT EXISTS idx_duty_coverage_security_events_tenant_created ON duty_coverage_security_events(tenant_id, created_at, denial_code);
CREATE INDEX IF NOT EXISTS idx_duty_coverage_notification_due ON duty_coverage_notification_outbox(tenant_id, status, next_attempt_at, id);

CREATE TRIGGER IF NOT EXISTS trg_duty_coverage_events_no_update
BEFORE UPDATE ON duty_coverage_events BEGIN
  SELECT RAISE(ABORT, 'duty_coverage_events are immutable');
END;
CREATE TRIGGER IF NOT EXISTS trg_duty_coverage_events_no_delete
BEFORE DELETE ON duty_coverage_events BEGIN
  SELECT RAISE(ABORT, 'duty_coverage_events are immutable');
END;
CREATE TRIGGER IF NOT EXISTS trg_duty_coverage_cases_no_delete
BEFORE DELETE ON duty_coverage_cases BEGIN
  SELECT RAISE(ABORT, 'duty_coverage_cases cannot be deleted');
END;
CREATE TRIGGER IF NOT EXISTS trg_duty_coverage_security_events_no_update
BEFORE UPDATE ON duty_coverage_security_events BEGIN
  SELECT RAISE(ABORT, 'duty_coverage_security_events are immutable');
END;
CREATE TRIGGER IF NOT EXISTS trg_duty_coverage_security_events_no_delete
BEFORE DELETE ON duty_coverage_security_events BEGIN
  SELECT RAISE(ABORT, 'duty_coverage_security_events are immutable');
END;
