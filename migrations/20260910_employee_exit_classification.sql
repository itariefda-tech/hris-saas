-- Expand the legacy resignation record into the canonical Employee Exit umbrella.
-- Existing rows remain voluntary resignations unless classified later by an authorized flow.
ALTER TABLE employee_resignations
ADD COLUMN exit_type TEXT NOT NULL DEFAULT 'legacy_resignation';

CREATE INDEX IF NOT EXISTS idx_employee_resignations_exit_type
ON employee_resignations(tenant_id, exit_type, resign_date, deleted_at);
