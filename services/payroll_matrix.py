"""Bounded read projection of canonical readiness; no calculation or persistence."""
from services.payroll_readiness import PayrollReadinessService, RUN_TYPES, _iso


def readiness_matrix(conn, *, tenant_id, period_start, period_end, run_type,
                     client_id=None, site_id=None, position_id=None, search='', after=0, owner_links=None, limit=25):
    start, end = _iso(period_start), _iso(period_end)
    if not tenant_id or end < start or (end-start).days > 365 or run_type not in RUN_TYPES or not 0 <= after <= 9223372036854775807 or len(search) > 100:
        raise ValueError('invalid_matrix_query')
    if limit is not None and not 0 < limit <= 1000:
        raise ValueError('invalid_limit')
    limit = limit or 25
    if site_id is not None and not 0 < site_id <= 9223372036854775807:
        raise ValueError('invalid_site')
    if position_id is not None and not 0 < position_id <= 9223372036854775807:
        raise ValueError('invalid_position')
    params = [tenant_id, after]
    where = ['e.tenant_id=?', 'e.id>?']
    if search:
        where.append("(instr(lower(e.name),lower(?))>0 OR CAST(e.id AS TEXT)=?)")
        params.extend([search, search])
    # Filters use dated canonical Assignment, never current Employee placement.
    if client_id is not None or site_id is not None:
        scope = ['s.tenant_id=e.tenant_id']
        scope_params = []
        if client_id is not None:
            scope.append('s.client_id=?'); scope_params.append(client_id)
        if site_id is not None:
            scope.append('s.id=?'); scope_params.append(site_id)
        where.append("""EXISTS (SELECT 1 FROM assignments a JOIN sites s ON s.id=a.site_id
            WHERE a.employee_id=e.id AND a.tenant_id=e.tenant_id
            AND upper(a.status) IN ('ACTIVE','ENDED') AND a.start_date<=?
            AND (a.end_date IS NULL OR a.end_date='' OR a.end_date>=?) AND """ + ' AND '.join(scope) + ')')
        params.extend([period_end, period_start, *scope_params])
    if position_id is not None:
        where.append("""EXISTS (SELECT 1 FROM assignments a JOIN positions p ON p.id=a.position_id
            WHERE a.employee_id=e.id AND a.tenant_id=e.tenant_id AND p.tenant_id=e.tenant_id
            AND a.position_id=? AND upper(a.status) IN ('ACTIVE','ENDED')
            AND a.start_date<=? AND (a.end_date IS NULL OR a.end_date='' OR a.end_date>=?))""")
        params.extend([position_id, period_end, period_start])
    candidates = conn.execute('SELECT e.id,e.name FROM employees e WHERE ' + ' AND '.join(where) + ' ORDER BY e.id LIMIT ?', [*params, limit + 1]).fetchall()
    service = PayrollReadinessService(conn)
    items = []
    for row in candidates[:limit]:
        try:
            result = service.evaluate(tenant_id=tenant_id, employee_id=row['id'],
                period_start=period_start, period_end=period_end, run_type=run_type,
                client_id=client_id, site_id=site_id, owner_links=owner_links)
        except PermissionError:
            # Mixed scope histories must not leak a partial Employee projection.
            continue
        snapshots = []
        if run_type == 'REGULAR' and 'payroll' in service.tables:
            snapshot_params = [row['id'], tenant_id, period_start, period_end]
            snapshot_scope = ''
            if client_id is not None:
                snapshot_scope += ' AND p.client_id=?'
                snapshot_params.append(client_id)
            if site_id is not None:
                snapshot_scope += ' AND p.site_id=?'
                snapshot_params.append(site_id)
            snapshots = [dict(record) for record in conn.execute(
                """SELECT p.id,p.period,p.status,p.gross_salary,p.total_gaji,
                    p.official_calculation_source,p.engine_version
                    FROM payroll p JOIN employees e ON e.id=p.employee_id
                    WHERE p.employee_id=? AND e.tenant_id=?
                    AND p.period_start=? AND p.period_end=?""" + snapshot_scope +
                ' ORDER BY p.id DESC LIMIT 10', snapshot_params)]
        pos_name = '—'
        emp_nik = ''
        if 'positions' in service.tables and 'assignments' in service.tables:
            try:
                pos_row = conn.execute(
                    """SELECT p.name, e.nik FROM assignments a
                       JOIN positions p ON p.id=a.position_id
                       JOIN employees e ON e.id=a.employee_id
                       WHERE a.employee_id=? AND a.tenant_id=?
                       AND upper(COALESCE(a.status, 'ACTIVE')) IN ('ACTIVE','ENDED')
                       ORDER BY a.start_date DESC LIMIT 1""",
                    (row['id'], tenant_id)
                ).fetchone()
                pos_name = pos_row[0] if (pos_row and pos_row[0]) else '—'
                emp_nik = pos_row[1] if (pos_row and pos_row[1]) else ''
            except Exception:
                pass
        items.append({'employee_id': row['id'], 'name': row['name'], 'nik': emp_nik,
                      'position_name': pos_name, 'readiness': result, 'snapshots': snapshots})
    return {'items': items, 'next_after': candidates[limit - 1]['id'] if len(candidates) > limit else None,
            'enforcement': 'DIAGNOSTIC_ONLY', 'can_calculate_real_gmi': False}
