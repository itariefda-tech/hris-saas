-- Reference-only GMI calculation evidence. This is not a Payroll run or writer.
CREATE TABLE IF NOT EXISTS payroll_gmi_reference_snapshots (
 id INTEGER PRIMARY KEY,
 tenant_id INTEGER NOT NULL REFERENCES tenants(id),
 site_id INTEGER NOT NULL REFERENCES sites(id),
 period_start TEXT NOT NULL,
 period_end TEXT NOT NULL,
 policy_version TEXT NOT NULL,
 source_manifest_json TEXT NOT NULL,
 inputs_json TEXT NOT NULL,
 results_json TEXT NOT NULL,
 reconciliation_json TEXT NOT NULL,
 snapshot_hash TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('REVIEW_REQUIRED','REFERENCE_ONLY')),
 created_at TEXT NOT NULL,
 UNIQUE(tenant_id, id),
 UNIQUE(tenant_id, snapshot_hash),
 CHECK(period_start <= period_end),
 CHECK(status = 'REVIEW_REQUIRED')
);
CREATE INDEX IF NOT EXISTS ix_payroll_gmi_reference_scope
 ON payroll_gmi_reference_snapshots(tenant_id, site_id, period_start, period_end, id);
CREATE TRIGGER IF NOT EXISTS trg_payroll_gmi_reference_snapshot_no_update
 BEFORE UPDATE ON payroll_gmi_reference_snapshots BEGIN SELECT RAISE(ABORT,'payroll_gmi_reference_snapshot_immutable'); END;
CREATE TRIGGER IF NOT EXISTS trg_payroll_gmi_reference_snapshot_no_delete
 BEFORE DELETE ON payroll_gmi_reference_snapshots BEGIN SELECT RAISE(ABORT,'payroll_gmi_reference_snapshot_immutable'); END;
