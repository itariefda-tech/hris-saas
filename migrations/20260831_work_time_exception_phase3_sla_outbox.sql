PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS work_time_sla_notification_outbox (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tenant_id INTEGER NOT NULL,
  source_owner TEXT NOT NULL CHECK(source_owner = 'approval_routing'),
  source_event_id INTEGER NOT NULL,
  source_event_type TEXT NOT NULL,
  canonical_type TEXT NOT NULL,
  canonical_id INTEGER NOT NULL,
  source_revision TEXT NOT NULL,
  recipient_user_id INTEGER NOT NULL,
  title TEXT NOT NULL CHECK(length(title) BETWEEN 1 AND 160),
  message TEXT NOT NULL CHECK(length(message) BETWEEN 1 AND 1000),
  notification_type TEXT NOT NULL DEFAULT 'warning',
  status TEXT NOT NULL DEFAULT 'pending'
    CHECK(status IN ('pending', 'processing', 'failed', 'delivered')),
  attempt_count INTEGER NOT NULL DEFAULT 0 CHECK(attempt_count >= 0),
  max_attempts INTEGER NOT NULL DEFAULT 5 CHECK(max_attempts BETWEEN 1 AND 10),
  next_attempt_at TEXT NOT NULL,
  last_error_code TEXT,
  delivered_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
  FOREIGN KEY(source_event_id) REFERENCES approval_events(id) ON DELETE RESTRICT,
  FOREIGN KEY(recipient_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  UNIQUE(tenant_id, source_owner, source_event_id)
);

CREATE INDEX IF NOT EXISTS idx_work_time_sla_notification_due
  ON work_time_sla_notification_outbox(tenant_id, status, next_attempt_at, id);

CREATE INDEX IF NOT EXISTS idx_work_time_sla_notification_source
  ON work_time_sla_notification_outbox(
    tenant_id, source_owner, canonical_type, canonical_id, status, id
  );
