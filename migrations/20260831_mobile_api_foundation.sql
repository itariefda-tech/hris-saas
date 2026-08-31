PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS mobile_device_sessions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_key TEXT NOT NULL UNIQUE,
  user_id INTEGER NOT NULL,
  tenant_id INTEGER NOT NULL,
  credential_fingerprint TEXT NOT NULL,
  installation_hash TEXT,
  login_attempt_id TEXT,
  device_label TEXT NOT NULL,
  platform TEXT NOT NULL CHECK(platform = 'android'),
  os_version TEXT,
  app_version TEXT,
  app_build INTEGER,
  status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','revoked')),
  created_at TEXT NOT NULL,
  last_seen_at TEXT NOT NULL,
  revoked_at TEXT,
  revocation_reason TEXT,
  FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
  UNIQUE(user_id, login_attempt_id)
);
CREATE INDEX IF NOT EXISTS idx_mobile_device_sessions_user_status
  ON mobile_device_sessions(user_id,status,last_seen_at DESC,id DESC);
CREATE INDEX IF NOT EXISTS idx_mobile_device_sessions_tenant
  ON mobile_device_sessions(tenant_id,user_id,status);

CREATE TABLE IF NOT EXISTS mobile_refresh_token_families (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  family_key TEXT NOT NULL UNIQUE,
  session_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL,
  tenant_id INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','revoked')),
  current_generation INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  idle_expires_at TEXT NOT NULL,
  absolute_expires_at TEXT NOT NULL,
  revoked_at TEXT,
  revocation_reason TEXT,
  FOREIGN KEY(session_id) REFERENCES mobile_device_sessions(id) ON DELETE CASCADE,
  FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT
);
CREATE INDEX IF NOT EXISTS idx_mobile_refresh_families_session
  ON mobile_refresh_token_families(session_id,status);

CREATE TABLE IF NOT EXISTS mobile_refresh_tokens (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  family_id INTEGER NOT NULL,
  generation INTEGER NOT NULL,
  token_hash TEXT NOT NULL UNIQUE,
  status TEXT NOT NULL DEFAULT 'active'
    CHECK(status IN ('active','rotated','revoked','reused')),
  issued_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  used_at TEXT,
  replaced_by_id INTEGER,
  FOREIGN KEY(family_id) REFERENCES mobile_refresh_token_families(id) ON DELETE CASCADE,
  FOREIGN KEY(replaced_by_id) REFERENCES mobile_refresh_tokens(id) ON DELETE SET NULL,
  UNIQUE(family_id,generation)
);
CREATE INDEX IF NOT EXISTS idx_mobile_refresh_tokens_family_status
  ON mobile_refresh_tokens(family_id,status,generation DESC);

CREATE TABLE IF NOT EXISTS mobile_access_tokens (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id INTEGER NOT NULL,
  family_id INTEGER NOT NULL,
  token_hash TEXT NOT NULL UNIQUE,
  issued_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  revoked_at TEXT,
  FOREIGN KEY(session_id) REFERENCES mobile_device_sessions(id) ON DELETE CASCADE,
  FOREIGN KEY(family_id) REFERENCES mobile_refresh_token_families(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_mobile_access_tokens_session
  ON mobile_access_tokens(session_id,expires_at);

CREATE TABLE IF NOT EXISTS mobile_idempotency_records (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tenant_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL,
  operation_type TEXT NOT NULL,
  client_event_id TEXT NOT NULL,
  request_digest TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'processing'
    CHECK(status IN ('processing','accepted','rejected','failed')),
  response_status INTEGER,
  response_json TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
  FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE RESTRICT,
  UNIQUE(tenant_id,user_id,operation_type,client_event_id)
);
CREATE INDEX IF NOT EXISTS idx_mobile_idempotency_status
  ON mobile_idempotency_records(tenant_id,user_id,status,updated_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS idx_mobile_idempotency_event_scope
  ON mobile_idempotency_records(tenant_id,user_id,client_event_id);
