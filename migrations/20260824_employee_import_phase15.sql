-- Employee import Phase 15 parser telemetry and actionable issue metadata.
-- Apply after 20260822_employee_import_review_buffer.sql.
-- Runtime applies equivalent idempotent column checks from
-- services.employee.import_validation.ensure_employee_import_phase4_schema().
-- This migration is additive and never creates, updates, or deletes Employee rows.

ALTER TABLE employee_import_issues
    ADD COLUMN recommended_action TEXT NOT NULL DEFAULT '';

ALTER TABLE employee_import_batches ADD COLUMN parser_duration_ms REAL;
ALTER TABLE employee_import_batches
    ADD COLUMN parser_physical_rows INTEGER NOT NULL DEFAULT 0;
ALTER TABLE employee_import_batches
    ADD COLUMN parser_physical_cells INTEGER NOT NULL DEFAULT 0;
ALTER TABLE employee_import_batches
    ADD COLUMN parser_effective_rows INTEGER NOT NULL DEFAULT 0;
ALTER TABLE employee_import_batches
    ADD COLUMN parser_effective_cells INTEGER NOT NULL DEFAULT 0;
ALTER TABLE employee_import_batches
    ADD COLUMN parser_employee_rows INTEGER NOT NULL DEFAULT 0;
ALTER TABLE employee_import_batches
    ADD COLUMN parser_child_rows INTEGER NOT NULL DEFAULT 0;
ALTER TABLE employee_import_batches
    ADD COLUMN parser_normalization_count INTEGER NOT NULL DEFAULT 0;
ALTER TABLE employee_import_batches ADD COLUMN parser_rejection_class TEXT;
