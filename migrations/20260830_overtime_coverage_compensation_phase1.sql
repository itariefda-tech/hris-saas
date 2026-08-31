-- Additive Overtime-owned policy foundation for paid extra duties from Duty Coverage.
-- This migration creates no roster, attendance, timesheet, overtime request, or payroll row.
CREATE TABLE IF NOT EXISTS overtime_coverage_compensation_policies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    overtime_policy_id INTEGER NOT NULL,
    tenant_id INTEGER NOT NULL,
    client_id INTEGER,
    site_id INTEGER,
    name TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    effective_from TEXT NOT NULL,
    effective_to TEXT,
    compensation_mode TEXT NOT NULL CHECK(compensation_mode IN ('FULL_SHIFT_OVERTIME', 'EXTRA_DAY_RATE')),
    eligible_prior_roster_state TEXT NOT NULL DEFAULT 'off_day' CHECK(eligible_prior_roster_state = 'off_day'),
    auto_candidate_behavior TEXT NOT NULL DEFAULT 'draft_only' CHECK(auto_candidate_behavior = 'draft_only'),
    rate_source TEXT NOT NULL DEFAULT 'payroll_profile_overtime_rate' CHECK(rate_source = 'payroll_profile_overtime_rate'),
    minimum_rest_hours INTEGER,
    rest_enforcement_mode TEXT NOT NULL DEFAULT 'manual_optional' CHECK(rest_enforcement_mode IN ('manual_optional', 'enforced')),
    maximum_work_minutes INTEGER NOT NULL DEFAULT 480,
    maximum_consecutive_work_days INTEGER NOT NULL DEFAULT 24,
    status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active', 'inactive')),
    created_by_user_id INTEGER,
    created_by_email TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT,
    FOREIGN KEY (overtime_policy_id) REFERENCES overtime_policies(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_overtime_coverage_comp_policy_scope
ON overtime_coverage_compensation_policies(
    tenant_id, client_id, site_id, effective_from, status
);

CREATE TRIGGER IF NOT EXISTS trg_overtime_coverage_comp_policy_no_overlap
BEFORE INSERT ON overtime_coverage_compensation_policies
WHEN NEW.status = 'active'
BEGIN
    SELECT CASE WHEN EXISTS (
        SELECT 1 FROM overtime_coverage_compensation_policies existing
        WHERE existing.tenant_id = NEW.tenant_id
          AND COALESCE(existing.client_id, -1) = COALESCE(NEW.client_id, -1)
          AND COALESCE(existing.site_id, -1) = COALESCE(NEW.site_id, -1)
          AND existing.status = 'active'
          AND existing.effective_from <= COALESCE(NEW.effective_to, '9999-12-31')
          AND COALESCE(existing.effective_to, '9999-12-31') >= NEW.effective_from
    ) THEN RAISE(ABORT, 'overtime_coverage_compensation_policy_overlap') END;
END;
