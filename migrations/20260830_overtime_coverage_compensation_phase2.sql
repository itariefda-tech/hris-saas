-- Immutable extra-duty classification evidence for an already-applied Duty Coverage.
-- This migration never creates Overtime requests, calculations, payroll rows, or roster rows.
CREATE TABLE IF NOT EXISTS overtime_coverage_extra_duty_evidence (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    evidence_key TEXT NOT NULL UNIQUE,
    tenant_id INTEGER NOT NULL,
    coverage_case_id INTEGER NOT NULL,
    coverage_case_key TEXT NOT NULL,
    replacement_roster_id INTEGER NOT NULL,
    attendance_calculation_id INTEGER NOT NULL,
    coverage_policy_id INTEGER NOT NULL,
    work_date TEXT NOT NULL,
    classification_status TEXT NOT NULL CHECK(classification_status IN ('eligible', 'blocked')),
    blocker_code TEXT,
    policy_version TEXT NOT NULL,
    evidence_snapshot_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(coverage_case_id, attendance_calculation_id, coverage_policy_id),
    FOREIGN KEY (coverage_case_id) REFERENCES duty_coverage_cases(id) ON DELETE RESTRICT,
    FOREIGN KEY (replacement_roster_id) REFERENCES employee_rosters(id) ON DELETE RESTRICT,
    FOREIGN KEY (attendance_calculation_id) REFERENCES attendance_calculations(id) ON DELETE RESTRICT,
    FOREIGN KEY (coverage_policy_id) REFERENCES overtime_coverage_compensation_policies(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_overtime_coverage_extra_duty_case
ON overtime_coverage_extra_duty_evidence(tenant_id, coverage_case_id, work_date);

CREATE TRIGGER IF NOT EXISTS trg_overtime_coverage_extra_duty_evidence_no_update
BEFORE UPDATE ON overtime_coverage_extra_duty_evidence
BEGIN
    SELECT RAISE(ABORT, 'overtime_coverage_extra_duty_evidence is immutable');
END;

CREATE TRIGGER IF NOT EXISTS trg_overtime_coverage_extra_duty_evidence_no_delete
BEFORE DELETE ON overtime_coverage_extra_duty_evidence
BEGIN
    SELECT RAISE(ABORT, 'overtime_coverage_extra_duty_evidence is immutable');
END;
