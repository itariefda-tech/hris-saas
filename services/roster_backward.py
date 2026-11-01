"""One-period, assignment-checked backward roster generation for UAT."""
from datetime import date, timedelta
import secrets


def generate(runtime, actor, site, month, cycles, *, expected_from=None, expected_to=None):
    tenant = int(runtime._resolve_tenant_id_for_user(actor) or 0)
    site_id = int(site['id'])
    if not tenant or int(site.get('tenant_id') or 0) != tenant:
        raise ValueError('Project berada di luar tenant.')
    if not runtime._normalize_period_input(month):
        raise ValueError('Bulan periode Project tidak valid.')
    if not isinstance(cycles, list) or not 1 <= len(cycles) <= 50:
        raise ValueError('Pilih satu sampai 50 pola yang valid.')
    conn = runtime._db_connect()
    batch_key = 'backward-' + secrets.token_hex(12)
    try:
        runtime._shift_rotation_require_schema_with_conn(conn)
        conn.commit()
        conn.execute('BEGIN IMMEDIATE')
        fresh = conn.execute('SELECT * FROM sites WHERE id=? AND tenant_id=?', (site_id, tenant)).fetchone()
        if not fresh:
            raise ValueError('Project tidak ditemukan dalam tenant.')
        current = runtime._roster_matrix_period(dict(fresh), month)
        previous = (date.fromisoformat(current['date_from']) - timedelta(days=1)).isoformat()
        target = runtime._roster_matrix_period(dict(fresh), legacy_period_start=previous)
        if expected_from is not None and (expected_from, expected_to) != (target['date_from'], target['date_to']):
            raise ValueError('Periode Project berubah. Muat ulang halaman sebelum membuat roster mundur.')
        dates = runtime._date_keys_between(target['date_from'], target['date_to'], limit_days=31)
        planned, selected_templates, selections = [], set(), []
        skipped, preserved = 0, 0
        candidates = set()
        for cycle in cycles:
            if not isinstance(cycle, dict):
                raise ValueError('Pilihan pola tidak valid.')
            template_id = runtime._shift_rotation_positive_int(cycle.get('template_id'), 'Pola')
            if template_id in selected_templates:
                raise ValueError('Pola tidak boleh dipilih lebih dari sekali.')
            selected_templates.add(template_id)
            values = cycle.get('crew_ids') or []
            if not isinstance(values, list) or not values:
                raise ValueError('Pilih minimal satu regu pada setiap pola.')
            crews = sorted({runtime._shift_rotation_positive_int(v, 'Regu') for v in values})
            template = conn.execute('SELECT * FROM shift_rotation_templates WHERE id=? AND tenant_id=? AND site_id=?',
                                    (template_id, tenant, site_id)).fetchone()
            if not template:
                raise ValueError('Pola tidak berada pada Project terpilih.')
            ref = current['date_to']
            request = {'tenant_id': tenant, 'client_scope_id': runtime._shift_rotation_actor_client_scope(actor),
                       'template_id': template_id, 'crew_ids': crews, 'date_from': ref, 'date_to': ref,
                       'work_mode_policy_id': None, 'notes': None}
            source = runtime._shift_rotation_collect_source_with_conn(conn, request)
            crew_map = {int(c['id']): c for c in source['crews']}
            if any(int(c['phase_offset_days']) < 0 for c in source['crews']):
                raise ValueError('Posisi awal regu tidak valid.')
            if set(crews) != {int(m['crew_id']) for m in source['memberships']}:
                raise ValueError('Setiap regu terpilih harus memiliki anggota efektif pada akhir periode acuan.')
            selections.append({'template_id': template_id, 'crew_ids': crews,
                               'membership_ids': sorted(int(m['id']) for m in source['memberships'])})
            for crew_id in crews:
                has_reference = conn.execute('''SELECT 1 FROM employee_rosters r
                    JOIN shift_crew_memberships m ON m.employee_id=r.employee_id AND m.assignment_id=r.assignment_id
                    WHERE m.crew_id=? AND r.tenant_id=? AND r.site_id=? AND r.source='rotation_template'
                      AND r.roster_date BETWEEN ? AND ? AND r.roster_date>=m.effective_from
                      AND (m.effective_to IS NULL OR m.effective_to='' OR r.roster_date<=m.effective_to)
                      AND lower(r.status)='scheduled' LIMIT 1''',
                    (crew_id, tenant, site_id, current['date_from'], current['date_to'])).fetchone()
                if not has_reference:
                    raise ValueError('Regu yang dipilih belum memiliki roster Rotation pada periode acuan.')
            identities = {int(i['employee_id']): i for i in source['identities']}
            employees = {int(e['id']): e for e in source['employees']}
            days = {int(d['day_index']): int(d['shift_id']) for d in source['template_days']}
            policy = source['work_mode_policy']
            anchor = date.fromisoformat(source['template']['effective_from'])
            for member in source['memberships']:
                employee_id = int(member['employee_id'])
                identity = identities[employee_id]
                crew = crew_map[int(member['crew_id'])]
                user_id = identity.get('employee_user_id')
                ref_assignments = [a for a in source['assignments']
                    if int(a.get('effective_employee_id') or 0) == employee_id
                    and int(a.get('tenant_id') or a.get('site_tenant_id') or 0) == tenant
                    and str(a.get('status') or '').upper() in ('ACTIVE', 'ENDED')
                    and a.get('start_date') and a['start_date'] <= ref
                    and (not a.get('end_date') or a['end_date'] >= ref)
                    and (str(a.get('status') or '').upper() != 'ENDED' or a.get('end_date'))]
                if (len(ref_assignments) != 1 or int(ref_assignments[0]['id']) != int(member['assignment_id'])
                        or int(ref_assignments[0]['site_id'] or 0) != site_id):
                    raise ValueError(f"Assignment {employees[employee_id]['name']} pada periode acuan tidak valid atau ambigu.")
                assignments = [dict(a) for a in conn.execute('''
                    SELECT a.*, s.tenant_id AS site_tenant_id, COALESCE(a.client_id,s.client_id) AS effective_client_id
                    FROM assignments a JOIN sites s ON s.id=a.site_id
                    WHERE (a.employee_id=? OR (a.employee_id IS NULL AND a.employee_user_id=?))
                      AND COALESCE(a.tenant_id,s.tenant_id)=? AND upper(a.status) IN ('ACTIVE','ENDED')
                      AND a.start_date<=? AND (a.end_date IS NULL OR a.end_date='' OR a.end_date>=?)
                      AND (upper(a.status)='ACTIVE' OR (a.end_date IS NOT NULL AND a.end_date<>''))
                ''', (employee_id, user_id, tenant, target['date_to'], target['date_from']))]
                for day in dates:
                    effective = [a for a in assignments if a['start_date'] <= day and (not a['end_date'] or a['end_date'] >= day)]
                    if len(effective) > 1:
                        raise ValueError(f"Assignment {employees[employee_id]['name']} tumpang tindih pada {day}.")
                    if not effective or int(effective[0]['site_id'] or 0) != site_id:
                        skipped += 1
                        continue
                    if identity.get('error') or not user_id:
                        raise ValueError(identity.get('error') or 'Akun Employee tidak tersedia.')
                    key = (employee_id, day)
                    if key in candidates:
                        raise ValueError(f"Employee {employees[employee_id]['name']} terpilih pada lebih dari satu regu.")
                    candidates.add(key)
                    existing = conn.execute('''SELECT 1 FROM employee_rosters WHERE roster_date=? AND
                        ((tenant_id=? AND employee_id=?) OR employee_user_id=?) LIMIT 1''',
                        (day, tenant, employee_id, user_id)).fetchone()
                    if existing:
                        preserved += 1
                        continue
                    conflicting = conn.execute('''SELECT 1 FROM shift_crew_memberships m JOIN shift_crews c ON c.id=m.crew_id
                        WHERE m.tenant_id=? AND m.employee_id=? AND c.site_id=? AND m.crew_id<>?
                        AND m.status IN ('active','ended') AND m.effective_from<=?
                        AND (m.effective_to IS NULL OR m.effective_to='' OR m.effective_to>=?) LIMIT 1''',
                        (tenant, employee_id, site_id, crew['id'], day, day)).fetchone()
                    if conflicting:
                        raise ValueError(f"Keanggotaan historis {employees[employee_id]['name']} berada pada regu lain pada {day}.")
                    if runtime._table_exists(conn, 'roster_publications') and conn.execute('''SELECT 1 FROM roster_publications
                        WHERE tenant_id=? AND site_id=? AND status='PUBLISHED' AND date_from<=? AND date_to>=?
                          AND (employee_user_id IS NULL OR employee_user_id=?) LIMIT 1''',
                        (tenant, site_id, day, day, user_id)).fetchone():
                        raise ValueError(f'Periode {day} sudah dipublikasikan; roster mundur ditahan.')
                    for table in ('attendance_events', 'attendance_calculations'):
                        if runtime._table_exists(conn, table) and conn.execute(
                            f'SELECT 1 FROM {table} WHERE tenant_id=? AND (employee_id=? OR employee_user_id=?) AND work_date=? LIMIT 1',
                            (tenant, employee_id, user_id, day)).fetchone():
                            raise ValueError(f"{employees[employee_id]['name']} memiliki data Attendance pada {day}; roster mundur ditahan.")
                    if runtime._table_exists(conn, 'timesheets') and conn.execute('''SELECT 1 FROM timesheets
                        WHERE tenant_id=? AND (employee_id=? OR employee_user_id=?) AND is_active=1 AND period_start<=? AND period_end>=? LIMIT 1''',
                        (tenant, employee_id, user_id, day, day)).fetchone():
                        raise ValueError(f"{employees[employee_id]['name']} memiliki Timesheet pada {day}; roster mundur ditahan.")
                    if runtime._table_exists(conn, 'payroll'):
                        columns = runtime._table_columns(conn, 'payroll')
                        if not {'employee_id', 'period', 'period_start', 'period_end'}.issubset(columns):
                            raise ValueError('Struktur Payroll tidak dapat diverifikasi; roster mundur ditahan.')
                        if conn.execute('''SELECT 1 FROM payroll WHERE employee_id=? AND
                            ((period_start IS NOT NULL AND period_start<>'' AND period_end IS NOT NULL AND period_end<>''
                              AND period_start<=? AND period_end>=?) OR
                             ((period_start IS NULL OR period_start='' OR period_end IS NULL OR period_end='') AND period=?)) LIMIT 1''',
                            (employee_id, day, day, target['month_key'])).fetchone():
                            raise ValueError(f"{employees[employee_id]['name']} memiliki Payroll pada periode ini; roster mundur ditahan.")
                    index = ((date.fromisoformat(day) - anchor).days + int(crew['phase_offset_days'])) % len(days)
                    planned.append({'tenant_id': tenant, 'employee_id': employee_id, 'employee_user_id': user_id,
                        'assignment_id': int(effective[0]['id']), 'client_id': int(crew['client_id']), 'site_id': site_id,
                        'roster_date': day, 'shift_id': days[index], 'work_mode_policy_id': int(policy['policy_id']),
                        'work_mode_policy_version_id': int(policy['version_id'] or 0) or None, 'work_mode': policy['key'],
                        'status': 'scheduled', 'source': 'rotation_template', 'source_reference': batch_key,
                        'notes': 'Roster mundur berdasarkan regu periode acuan.'})
        if len(planned) + preserved > 3100:
            raise ValueError('Roster mundur melebihi 3.100 Employee/tanggal.')
        for payload in planned:
            roster_id = runtime._insert_shift_rotation_roster_with_conn(conn, payload, actor)
            runtime._log_audit_event('employee_roster', roster_id, 'CREATE', actor, 'Roster mundur dibuat.',
                {'tenant_id': tenant, 'site_id': site_id, 'source_reference': batch_key,
                 'reference_period': current['month_key']}, _conn=conn)
        runtime._log_audit_event('roster_backward', None, 'GENERATE', actor, 'Roster mundur satu periode dibuat.',
            {'tenant_id': tenant, 'site_id': site_id, 'source_reference': batch_key,
             'date_from': target['date_from'], 'date_to': target['date_to'], 'reference_date': current['date_to'],
             'cycles': selections, 'created': len(planned), 'preserved': preserved,
             'assignment_dates_skipped': skipped}, _conn=conn)
        conn.commit()
        return {'created': len(planned), 'preserved': preserved, 'skipped': skipped, 'period': target}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
