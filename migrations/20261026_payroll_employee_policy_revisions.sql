-- Additive immutable policy drafts for one Employee within a canonical Site/pay period.
CREATE TABLE IF NOT EXISTS payroll_setup_employee_policy_revisions (
 id INTEGER PRIMARY KEY,
 tenant_id INTEGER NOT NULL REFERENCES tenants(id),
 site_id INTEGER NOT NULL REFERENCES sites(id),
 employee_id INTEGER NOT NULL REFERENCES employees(id),
 period TEXT NOT NULL CHECK(period GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'),
 version_no INTEGER NOT NULL CHECK(version_no > 0),
 previous_revision_id INTEGER,
 state TEXT NOT NULL DEFAULT 'DRAFT' CHECK(state = 'DRAFT'),
 source_fingerprint TEXT NOT NULL,
 settings_json TEXT NOT NULL,
 components_json TEXT NOT NULL,
 rate_setups_json TEXT NOT NULL DEFAULT '[]',
 reason TEXT NOT NULL,
 created_by_user_id INTEGER NOT NULL REFERENCES users(id),
 created_at TEXT NOT NULL,
 request_key_hash TEXT NOT NULL,
 payload_hash TEXT NOT NULL,
 UNIQUE(tenant_id,site_id,employee_id,period,version_no),
 UNIQUE(tenant_id,request_key_hash),
 UNIQUE(tenant_id,id),
 FOREIGN KEY(tenant_id,previous_revision_id)
   REFERENCES payroll_setup_employee_policy_revisions(tenant_id,id)
);

CREATE INDEX IF NOT EXISTS ix_payroll_setup_employee_policy_scope
 ON payroll_setup_employee_policy_revisions(tenant_id,site_id,employee_id,period,version_no);

CREATE TRIGGER IF NOT EXISTS trg_payroll_setup_employee_policy_no_update
 BEFORE UPDATE ON payroll_setup_employee_policy_revisions
 BEGIN SELECT RAISE(ABORT,'payroll_setup_history_immutable'); END;

CREATE TRIGGER IF NOT EXISTS trg_payroll_setup_employee_policy_no_delete
 BEFORE DELETE ON payroll_setup_employee_policy_revisions
 BEGIN SELECT RAISE(ABORT,'payroll_setup_history_immutable'); END;

CREATE TRIGGER IF NOT EXISTS trg_payroll_setup_employee_policy_scope
 BEFORE INSERT ON payroll_setup_employee_policy_revisions
 WHEN NOT EXISTS (
   SELECT 1
   FROM employees e
   JOIN sites s ON s.id=NEW.site_id AND s.tenant_id=NEW.tenant_id
   JOIN assignments a ON a.employee_id=e.id AND a.tenant_id=e.tenant_id
   WHERE e.id=NEW.employee_id AND e.tenant_id=NEW.tenant_id
     AND a.site_id=NEW.site_id AND upper(a.status) IN ('ACTIVE','ENDED')
     AND a.start_date<=date(substr(NEW.period,1,7)||'-15')
     AND (a.end_date IS NULL OR a.end_date='' OR
          a.end_date>=date(substr(NEW.period,1,7)||'-01','-1 month','+15 days'))
 )
 BEGIN SELECT RAISE(ABORT,'payroll_setup_employee_policy_scope_denied'); END;

CREATE TRIGGER IF NOT EXISTS trg_payroll_setup_employee_policy_previous_scope
 BEFORE INSERT ON payroll_setup_employee_policy_revisions
 WHEN NEW.previous_revision_id IS NOT NULL AND NOT EXISTS (
   SELECT 1 FROM payroll_setup_employee_policy_revisions p
   WHERE p.id=NEW.previous_revision_id AND p.tenant_id=NEW.tenant_id
     AND p.site_id=NEW.site_id AND p.employee_id=NEW.employee_id
     AND p.period=NEW.period AND p.version_no=NEW.version_no-1
 )
 BEGIN SELECT RAISE(ABORT,'payroll_setup_employee_policy_previous_scope_denied'); END;
