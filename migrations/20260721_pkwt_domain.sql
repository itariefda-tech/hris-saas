-- PKWT is an additive extension of canonical employee_contracts.
-- Runtime bootstrap uses services.pkwt.ensure_schema for idempotent SQLite ALTERs.
CREATE TABLE IF NOT EXISTS pkwt_audit_trails (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  contract_id INTEGER NOT NULL,
  employee_id INTEGER NOT NULL,
  assignment_id INTEGER,
  action TEXT NOT NULL,
  actor_user_id INTEGER,
  actor_email TEXT,
  old_value_json TEXT,
  new_value_json TEXT,
  reason TEXT,
  source TEXT NOT NULL DEFAULT 'API',
  created_at TEXT NOT NULL,
  FOREIGN KEY(contract_id) REFERENCES employee_contracts(id) ON DELETE RESTRICT
);
CREATE INDEX IF NOT EXISTS idx_pkwt_audit_contract ON pkwt_audit_trails(contract_id, created_at);
