"""Bounded read projection of canonical readiness; no calculation or persistence."""
from services.payroll_readiness import PayrollReadinessService, RUN_TYPES, _iso


def readiness_matrix(conn, *, tenant_id, period_start, period_end, run_type,
                     client_id=None, site_id=None, search='', after=0, owner_links=None):
    start, end = _iso(period_start), _iso(period_end)
    if not tenant_id or end < start or (end-start).days > 365 or run_type not in RUN_TYPES or not 0 <= after <= 9223372036854775807 or len(search) > 100:
        raise ValueError('invalid_matrix_query')
    if site_id is not None and not 0 < site_id <= 9223372036854775807:
        raise ValueError('invalid_site')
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
    candidates = conn.execute('SELECT e.id,e.name FROM employees e WHERE ' + ' AND '.join(where) + ' ORDER BY e.id LIMIT 26', params).fetchall()
    service = PayrollReadinessService(conn)
    items = []
    for row in candidates[:25]:
        try:
            result = service.evaluate(tenant_id=tenant_id, employee_id=row['id'],
                period_start=period_start, period_end=period_end, run_type=run_type,
                client_id=client_id, site_id=site_id, owner_links=owner_links)
        except PermissionError:
            # Mixed scope histories must not leak a partial Employee projection.
            continue
        items.append({'employee_id': row['id'], 'name': row['name'], 'readiness': result})
    return {'items': items, 'next_after': candidates[24]['id'] if len(candidates)>25 else None,
            'enforcement': 'DIAGNOSTIC_ONLY', 'can_calculate_real_gmi': False}
