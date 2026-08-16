-- Employee import Phase 10 operational timing metrics.
-- Apply after 20260815_employee_import_phase5.sql. Runtime applies equivalent
-- idempotent column checks in ensure_employee_import_phase4_schema().
ALTER TABLE employee_import_batches ADD COLUMN validation_duration_ms REAL;
ALTER TABLE employee_import_batches ADD COLUMN commit_duration_ms REAL;
ALTER TABLE employee_import_batches ADD COLUMN transaction_duration_ms REAL;
