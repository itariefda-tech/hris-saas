-- Explicit additive installation. Configuration orchestrates Compensation; it owns no rates.
CREATE TABLE IF NOT EXISTS payroll_setup_configuration_revisions (
 id INTEGER PRIMARY KEY, tenant_id INTEGER NOT NULL REFERENCES tenants(id),
 site_id INTEGER NOT NULL REFERENCES sites(id), period TEXT NOT NULL,
 version_no INTEGER NOT NULL CHECK(version_no > 0), previous_revision_id INTEGER,
 state TEXT NOT NULL DEFAULT 'DRAFT' CHECK(state = 'DRAFT'),
 source_fingerprint TEXT NOT NULL, settings_json TEXT NOT NULL,
 components_json TEXT NOT NULL, rate_setups_json TEXT NOT NULL,
 reason TEXT NOT NULL, created_by_user_id INTEGER NOT NULL REFERENCES users(id),
 created_at TEXT NOT NULL, request_key_hash TEXT NOT NULL, payload_hash TEXT NOT NULL,
 UNIQUE(tenant_id,site_id,period,version_no), UNIQUE(tenant_id,request_key_hash),
 UNIQUE(tenant_id,id),
 FOREIGN KEY(tenant_id,previous_revision_id) REFERENCES payroll_setup_configuration_revisions(tenant_id,id)
);
CREATE TABLE IF NOT EXISTS payroll_setup_configuration_rate_links (
 configuration_revision_id INTEGER NOT NULL, tenant_id INTEGER NOT NULL,
 rate_key TEXT NOT NULL, position_id INTEGER NOT NULL REFERENCES positions(id),
 compensation_revision_id INTEGER NOT NULL,
 PRIMARY KEY(configuration_revision_id,rate_key),
 UNIQUE(configuration_revision_id,position_id),
 FOREIGN KEY(tenant_id,configuration_revision_id) REFERENCES payroll_setup_configuration_revisions(tenant_id,id),
 FOREIGN KEY(tenant_id,compensation_revision_id) REFERENCES payroll_compensation_revisions(tenant_id,id)
);
CREATE INDEX IF NOT EXISTS ix_payroll_setup_configuration_scope
 ON payroll_setup_configuration_revisions(tenant_id,site_id,period,version_no);
CREATE TRIGGER IF NOT EXISTS trg_payroll_setup_configuration_no_update
 BEFORE UPDATE ON payroll_setup_configuration_revisions BEGIN SELECT RAISE(ABORT,'payroll_setup_history_immutable'); END;
CREATE TRIGGER IF NOT EXISTS trg_payroll_setup_configuration_no_delete
 BEFORE DELETE ON payroll_setup_configuration_revisions BEGIN SELECT RAISE(ABORT,'payroll_setup_history_immutable'); END;
CREATE TRIGGER IF NOT EXISTS trg_payroll_setup_rate_link_no_update
 BEFORE UPDATE ON payroll_setup_configuration_rate_links BEGIN SELECT RAISE(ABORT,'payroll_setup_history_immutable'); END;
CREATE TRIGGER IF NOT EXISTS trg_payroll_setup_rate_link_no_delete
 BEFORE DELETE ON payroll_setup_configuration_rate_links BEGIN SELECT RAISE(ABORT,'payroll_setup_history_immutable'); END;
