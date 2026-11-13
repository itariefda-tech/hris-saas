"""Read-only Payroll cohorts from dated canonical Assignment and Site identity."""


def resolve_employee_ptkp(conn, *, tenant_id, employee_id, period):
    period_key = str(period)[:7] if period else ""
    has_history = bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='employee_ptkp_history'").fetchone())
    has_finance = bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='employee_payroll_finance_profiles'").fetchone())
    ptkp = None
    if has_history and period_key:
        h = conn.execute("""SELECT ptkp_status FROM employee_ptkp_history
            WHERE employee_id=? AND tenant_id=? AND deleted_at IS NULL
              AND effective_month <= ?
              AND (effective_month_end IS NULL OR effective_month_end = '' OR effective_month_end >= ?)
            ORDER BY effective_month DESC, id DESC LIMIT 1""",
            (employee_id, tenant_id, period_key, period_key)).fetchone()
        if h and h[0]:
            ptkp = str(h[0]).strip().upper()
    if not ptkp and has_history:
        h2 = conn.execute("""SELECT ptkp_status FROM employee_ptkp_history
            WHERE employee_id=? AND tenant_id=? AND deleted_at IS NULL
            ORDER BY effective_month DESC, id DESC LIMIT 1""",
            (employee_id, tenant_id)).fetchone()
        if h2 and h2[0]:
            ptkp = str(h2[0]).strip().upper()
    if not ptkp and has_finance:
        f = conn.execute("SELECT ptkp_status FROM employee_payroll_finance_profiles WHERE employee_id=? AND deleted_at IS NULL", (employee_id,)).fetchone()
        if f and f[0]:
            ptkp = str(f[0]).strip().upper()
    if not ptkp:
        r = conn.execute("SELECT status_nikah, number_of_dependents FROM employees WHERE id=? AND tenant_id=?", (employee_id, tenant_id)).fetchone()
        if r:
            mar = str(r['status_nikah'] or '').strip().lower() in ('married', 'menikah', 'kawin')
            dep = max(0, min(3, int(r['number_of_dependents'] or 0)))
            sp = 0
            if has_finance:
                s_row = conn.execute("SELECT spouse_has_income FROM employee_payroll_finance_profiles WHERE employee_id=? AND deleted_at IS NULL", (employee_id,)).fetchone()
                if s_row and s_row[0]:
                    sp = 1
            if not mar:
                ptkp = f"TK/{dep}"
            elif sp == 1:
                ptkp = f"K/I/{dep}"
            else:
                ptkp = f"K/{dep}"
        else:
            ptkp = "TK/0"
    return ptkp or "TK/0"


def project_employees(conn, *, tenant_id, site_id, period_start, period_end):
    clean_site_id = int(site_id) if str(site_id).isdigit() else site_id
    rows = conn.execute(
        """SELECT e.id, e.name, e.email, e.status_nikah, e.number_of_dependents,
                  (SELECT COALESCE(NULLIF(p.name, ''), NULLIF(a.job_title, ''), '')
                   FROM assignments a
                   LEFT JOIN positions p ON p.id = a.position_id AND p.tenant_id = a.tenant_id AND p.deleted_at IS NULL
                   WHERE a.employee_id = e.id AND a.tenant_id = e.tenant_id
                     AND a.site_id = ?
                     AND upper(a.status) IN ('ACTIVE','ENDED')
                     AND a.start_date <= ?
                     AND (a.end_date IS NULL OR a.end_date = '' OR a.end_date >= ?)
                   ORDER BY CASE WHEN upper(a.status) = 'ACTIVE' THEN 0 ELSE 1 END, a.start_date DESC, a.id DESC
                   LIMIT 1
                  ) AS position_name
           FROM employees e
           WHERE e.tenant_id=? AND EXISTS (
               SELECT 1 FROM assignments a JOIN sites s ON s.id=a.site_id
               WHERE a.employee_id=e.id AND a.tenant_id=e.tenant_id
                 AND s.tenant_id=e.tenant_id AND s.id=?
                 AND upper(a.status) IN ('ACTIVE','ENDED')
                 AND a.start_date<=?
                 AND (a.end_date IS NULL OR a.end_date='' OR a.end_date>=?))
           ORDER BY e.name, e.id""",
        (clean_site_id, period_end, period_start, tenant_id, clean_site_id, period_end, period_start),
    ).fetchall()

    result = []
    for r in rows:
        item = dict(
            id=r['id'],
            name=r['name'],
            email=r['email'],
            status_nikah=r['status_nikah'] or '',
            number_of_dependents=int(r['number_of_dependents'] or 0),
            position_name=r['position_name'] or '',
            job_title=r['position_name'] or '',
        )
        item['ptkp_status'] = resolve_employee_ptkp(conn, tenant_id=tenant_id, employee_id=r['id'], period=period_start)
        result.append(item)
    return result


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
