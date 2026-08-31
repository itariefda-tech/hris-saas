-- Phase 3 binds one draft Overtime request to one immutable Phase 2 evidence row.
-- `app.py:_ensure_overtime_schema` performs idempotent additive column upgrades for
-- source_type and coverage_evidence_id before this migration is run.

CREATE UNIQUE INDEX IF NOT EXISTS uq_overtime_request_coverage_evidence
ON overtime_requests(coverage_evidence_id)
WHERE coverage_evidence_id IS NOT NULL;
