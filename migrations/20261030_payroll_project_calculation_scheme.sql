-- Project-level Payroll calculation policy.
-- Apply once to the application database; app startup also guards older schemas.
ALTER TABLE sites
    ADD COLUMN payroll_calculation_scheme TEXT NOT NULL DEFAULT 'PRORATED_ATTENDANCE';
