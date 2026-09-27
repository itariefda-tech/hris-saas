"""Containment checks for Site-only projections of canonical period snapshots."""


def contained_timesheet_sql(alias):
    # Alias is supplied only by internal queries, never by request data.
    return f"""NOT EXISTS (
        SELECT 1 FROM timesheet_entries scope_entry
        LEFT JOIN attendance_calculations scope_calc ON scope_calc.id=scope_entry.attendance_calculation_id
        WHERE scope_entry.timesheet_id={alias}.id
          AND (scope_calc.id IS NULL OR scope_calc.tenant_id<>{alias}.tenant_id
               OR COALESCE(scope_calc.site_id,0)<>COALESCE({alias}.site_id,0))
    ) AND NOT EXISTS (
        SELECT 1 FROM json_each(CASE WHEN json_valid({alias}.source_calculation_ids_json)
            THEN {alias}.source_calculation_ids_json ELSE '[]' END) scope_source
        LEFT JOIN attendance_calculations scope_source_calc ON scope_source_calc.id=scope_source.value
        WHERE scope_source_calc.id IS NULL OR scope_source_calc.tenant_id<>{alias}.tenant_id
           OR COALESCE(scope_source_calc.site_id,0)<>COALESCE({alias}.site_id,0)
    )"""


def timesheet_is_contained(conn, timesheet_id, site_id):
    return bool(conn.execute(
        f"SELECT 1 FROM timesheets t WHERE t.id=? AND t.site_id=? AND {contained_timesheet_sql('t')}",
        (timesheet_id, site_id),
    ).fetchone())
