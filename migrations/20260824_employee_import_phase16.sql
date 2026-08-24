-- Employee import Phase 16 actionable repair UX acknowledgement metadata.
-- Apply after 20260824_employee_import_phase15.sql. Runtime applies equivalent
-- idempotent checks from ensure_employee_import_phase4_schema(). This migration is
-- additive; it never creates, changes, or deletes Employee/candidate data.

ALTER TABLE employee_import_batches ADD COLUMN warnings_acknowledged_at TEXT;
ALTER TABLE employee_import_batches ADD COLUMN warnings_acknowledged_by_user_id INTEGER;
