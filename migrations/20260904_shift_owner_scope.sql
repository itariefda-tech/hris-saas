ALTER TABLE shifts ADD COLUMN scope_type TEXT;
ALTER TABLE shifts ADD COLUMN client_id INTEGER REFERENCES clients(id) ON DELETE RESTRICT;
ALTER TABLE shifts ADD COLUMN site_id INTEGER REFERENCES sites(id) ON DELETE RESTRICT;
ALTER TABLE shifts ADD COLUMN employee_id INTEGER REFERENCES employees(id) ON DELETE RESTRICT;

CREATE TEMP TRIGGER shift_scope_backfill_guard
BEFORE UPDATE OF scope_type ON shifts
WHEN NEW.scope_type = '__BLOCKED__'
BEGIN
  SELECT RAISE(ABORT, 'shift owner scope backfill is ambiguous or missing');
END;

UPDATE shifts
SET scope_type = '__BLOCKED__'
WHERE tenant_id IS NOT NULL
  AND (scope_type IS NULL OR trim(scope_type) = '')
  AND (
    SELECT COUNT(DISTINCT evidence.site_id)
    FROM (
      SELECT site_id FROM site_shift_bindings WHERE shift_id = shifts.id
      UNION
      SELECT site_id FROM employee_rosters WHERE shift_id = shifts.id AND site_id IS NOT NULL
    ) evidence
  ) <> 1;

DROP TRIGGER shift_scope_backfill_guard;

UPDATE shifts
SET scope_type = 'SITE',
    site_id = (
      SELECT MIN(evidence.site_id)
      FROM (
        SELECT site_id FROM site_shift_bindings WHERE shift_id = shifts.id
        UNION
        SELECT site_id FROM employee_rosters WHERE shift_id = shifts.id AND site_id IS NOT NULL
      ) evidence
    ),
    client_id = NULL,
    employee_id = NULL,
    name = CASE
      WHEN lower(name) LIKE '%-pr' THEN trim(substr(name, 1, length(name) - 3))
      WHEN lower(name) LIKE '% pmr' THEN trim(substr(name, 1, length(name) - 4))
      ELSE name
    END,
    code = upper(replace(CASE
      WHEN lower(name) LIKE '%-pr' THEN trim(substr(name, 1, length(name) - 3))
      WHEN lower(name) LIKE '% pmr' THEN trim(substr(name, 1, length(name) - 4))
      ELSE name
    END, ' ', '_')) || '_ST_' || (
      SELECT MIN(evidence.site_id)
      FROM (
        SELECT site_id FROM site_shift_bindings WHERE shift_id = shifts.id
        UNION
        SELECT site_id FROM employee_rosters WHERE shift_id = shifts.id AND site_id IS NOT NULL
      ) evidence
    )
WHERE tenant_id IS NOT NULL
  AND (scope_type IS NULL OR trim(scope_type) = '');

UPDATE shifts
SET code = upper(replace(name, ' ', '_')) || '_ST_' || site_id
WHERE tenant_id IS NOT NULL
  AND scope_type = 'SITE'
  AND site_id IS NOT NULL
  AND (upper(code) LIKE '%_PR' OR upper(code) LIKE '%_PMR');

CREATE INDEX IF NOT EXISTS idx_shifts_owner_scope
ON shifts(tenant_id, scope_type, client_id, site_id, employee_id, is_active);

CREATE TRIGGER IF NOT EXISTS trg_shifts_owner_scope_insert
BEFORE INSERT ON shifts
WHEN NEW.tenant_id IS NOT NULL AND NOT (
  (NEW.scope_type = 'CLIENT' AND NEW.client_id IS NOT NULL AND NEW.site_id IS NULL AND NEW.employee_id IS NULL)
  OR (NEW.scope_type = 'SITE' AND NEW.client_id IS NULL AND NEW.site_id IS NOT NULL AND NEW.employee_id IS NULL)
  OR (NEW.scope_type = 'EMPLOYEE' AND NEW.client_id IS NULL AND NEW.site_id IS NULL AND NEW.employee_id IS NOT NULL)
)
BEGIN
  SELECT RAISE(ABORT, 'tenant shift must have exactly one owner scope');
END;

CREATE TRIGGER IF NOT EXISTS trg_shifts_owner_scope_update
BEFORE UPDATE OF tenant_id, scope_type, client_id, site_id, employee_id ON shifts
WHEN NEW.tenant_id IS NOT NULL AND NOT (
  (NEW.scope_type = 'CLIENT' AND NEW.client_id IS NOT NULL AND NEW.site_id IS NULL AND NEW.employee_id IS NULL)
  OR (NEW.scope_type = 'SITE' AND NEW.client_id IS NULL AND NEW.site_id IS NOT NULL AND NEW.employee_id IS NULL)
  OR (NEW.scope_type = 'EMPLOYEE' AND NEW.client_id IS NULL AND NEW.site_id IS NULL AND NEW.employee_id IS NOT NULL)
)
BEGIN
  SELECT RAISE(ABORT, 'tenant shift must have exactly one owner scope');
END;
