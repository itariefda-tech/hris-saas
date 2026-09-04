ALTER TABLE assignments ADD COLUMN position_id INTEGER REFERENCES positions(id) ON DELETE RESTRICT;

CREATE INDEX IF NOT EXISTS idx_assignments_position_id
ON assignments(position_id);

UPDATE assignments
SET position_id = (
    SELECT positions.id
    FROM positions
    WHERE positions.deleted_at IS NULL
      AND lower(trim(positions.name)) = lower(trim(assignments.job_title))
      AND COALESCE(positions.tenant_id, 0) = COALESCE(assignments.tenant_id, 0)
    ORDER BY positions.id
    LIMIT 1
)
WHERE position_id IS NULL
  AND trim(COALESCE(job_title, '')) <> '';
