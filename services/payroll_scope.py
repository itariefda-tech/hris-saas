"""Read-only Payroll cohorts from dated canonical Assignment and Site identity."""


def project_employees(conn, *, tenant_id, site_id, period_start, period_end):
    return [dict(row) for row in conn.execute(
        """SELECT e.id, e.name, e.email FROM employees e
           WHERE e.tenant_id=? AND EXISTS (
               SELECT 1 FROM assignments a JOIN sites s ON s.id=a.site_id
               WHERE a.employee_id=e.id AND a.tenant_id=e.tenant_id
                 AND s.tenant_id=e.tenant_id AND s.id=?
                 AND upper(a.status) IN ('ACTIVE','ENDED')
                 AND a.start_date<=?
                 AND (a.end_date IS NULL OR a.end_date='' OR a.end_date>=?))
           ORDER BY e.name, e.id""",
        (tenant_id, site_id, period_end, period_start),
    ).fetchall()]


def employee_in_project(conn, *, tenant_id, site_id, employee_email,
                        period_start, period_end, exclusive=False):
    """Historical cohort membership; an existing run cannot span other Sites."""
    rows = conn.execute(
        """SELECT a.site_id, s.tenant_id AS site_tenant_id
           FROM assignments a JOIN employees e ON e.id=a.employee_id
           LEFT JOIN sites s ON s.id=a.site_id
           WHERE e.tenant_id=? AND a.tenant_id=e.tenant_id AND lower(e.email)=lower(?)
             AND upper(a.status) IN ('ACTIVE','ENDED') AND a.start_date<=?
             AND (a.end_date IS NULL OR a.end_date='' OR a.end_date>=?)""",
        (tenant_id, employee_email, period_end, period_start),
    ).fetchall()
    matches = [row['site_id'] == site_id and row['site_tenant_id'] == tenant_id for row in rows]
    return bool(matches) and (all(matches) if exclusive else any(matches))
