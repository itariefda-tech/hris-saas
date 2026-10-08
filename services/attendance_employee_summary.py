"""Read-only employee Attendance projection; never a Payroll calculation authority."""
from datetime import date
import json


def employee_summary(conn, *, tenant_id, site_id, employee_id, start_date, end_date,
                     summarize_days):
    start, end = date.fromisoformat(start_date), date.fromisoformat(end_date)
    if start.isoformat() != start_date or end.isoformat() != end_date or end < start or (end-start).days > 365:
        raise ValueError('ATTENDANCE_PERIOD_INVALID')
    employee = conn.execute('''SELECT e.id FROM employees e JOIN sites s ON s.tenant_id=e.tenant_id
        WHERE e.id=? AND e.tenant_id=? AND s.id=? AND EXISTS (
          SELECT 1 FROM assignments a WHERE a.tenant_id=e.tenant_id AND a.employee_id=e.id
          AND a.site_id=s.id AND upper(a.status) IN ('ACTIVE','ENDED')
          AND a.start_date<=? AND (a.end_date IS NULL OR a.end_date='' OR a.end_date>=?))''',
        (employee_id, tenant_id, site_id, end_date, start_date)).fetchone()
    if not employee:
        raise PermissionError('ATTENDANCE_EMPLOYEE_SCOPE_DENIED')
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    params = (tenant_id, site_id, employee_id, start_date, end_date)
    missing = sorted({'employee_rosters','shifts','attendance_events','attendance_calculations'} - tables)
    roster = []
    if not {'employee_rosters','shifts'} - tables:
        roster = [dict(r) for r in conn.execute('''SELECT r.roster_date, sh.is_off_day, sh.id AS shift_id
            FROM employee_rosters r LEFT JOIN shifts sh ON sh.id=r.shift_id
              AND (sh.tenant_id=r.tenant_id OR sh.tenant_id IS NULL)
            WHERE r.tenant_id=? AND r.site_id=? AND r.employee_id=? AND r.roster_date BETWEEN ? AND ?
              AND lower(COALESCE(r.status,'scheduled'))<>'cancelled' ''', params)]
    by_date = {}
    for row in roster:
        by_date.setdefault(row['roster_date'], []).append(row)
    duplicate_roster = sum(len(rows)>1 for rows in by_date.values())
    valid_roster = {day: rows[0] for day, rows in by_date.items() if len(rows)==1 and rows[0]['shift_id'] is not None}
    schedule = dict(available=not {'employee_rosters','shifts'} - tables,
        roster_days=len(by_date), scheduled_work_days=sum(not r['is_off_day'] for r in valid_roster.values()),
        off_days=sum(bool(r['is_off_day']) for r in valid_roster.values()),
        unresolved_days=len(by_date)-len(valid_roster), duplicate_days=duplicate_roster,
        source='employee_rosters')
    punches = {}
    if 'attendance_events' in tables:
        for row in conn.execute('''SELECT work_date,lower(event_type) AS event_type FROM attendance_events
            WHERE tenant_id=? AND site_id=? AND employee_id=? AND work_date BETWEEN ? AND ?
              AND lower(COALESCE(event_status,'raw')) NOT IN ('rejected','superseded','void')
              AND lower(event_type) IN ('checkin','checkout')''', params):
            punches.setdefault(row['work_date'], set()).add(row['event_type'])
    calculations = []
    if 'attendance_calculations' in tables:
        calculations = [dict(r) for r in conn.execute('''SELECT * FROM attendance_calculations
            WHERE tenant_id=? AND site_id=? AND employee_id=? AND work_date BETWEEN ? AND ?
              AND is_active=1 ORDER BY work_date,id''', params)]
    grouped = {}
    for row in calculations:
        grouped.setdefault(row['work_date'], []).append(row)
    final_days = []
    for day, rows in grouped.items():
        if len(rows)!=1 or rows[0]['lifecycle_status'] not in ('final','locked'):
            continue
        row = rows[0]
        try:
            snapshot = json.loads(row['result_json'])
            plan = json.loads(row['work_plan_snapshot_json'])
        except (ValueError, TypeError) as exc:
            raise ValueError('ATTENDANCE_RESULT_INVALID') from exc
        if not isinstance(snapshot, dict):
            raise ValueError('ATTENDANCE_RESULT_INVALID')
        snapshot.update({key: row[key] for key in ('status','actual_checkin','actual_checkout',
            'late_minutes','early_checkin_minutes','early_checkout_minutes','net_work_minutes','calculation_version')})
        if not isinstance(plan, dict):
            raise ValueError('ATTENDANCE_RESULT_INVALID')
        snapshot['work_plan_snapshot'] = plan
        final_days.append(snapshot)
    final_dates = {day for day, rows in grouped.items() if len(rows)==1 and rows[0]['lifecycle_status'] in ('final','locked')}
    final_summary = summarize_days(final_days) if final_days else None
    complete = bool(by_date) and not missing and not schedule['unresolved_days'] and set(by_date)==final_dates
    formula_divisor = final_summary['present_days'] if complete and final_summary else None
    return dict(version='attendance.employee_summary.v1', employee_id=employee_id, site_id=site_id,
        period_start=start_date, period_end=end_date, database_available=not missing, missing_tables=missing,
        schedule=schedule, attendance=dict(available='attendance_events' in tables,
            source='attendance_events', observed_present_days=sum('checkin' in p for p in punches.values()),
            paired_punch_days=sum({'checkin','checkout'}<=p for p in punches.values()),
            final_calculation_days=len(final_dates), final_summary=final_summary,
            formula_divisor=formula_divisor, formula_divisor_source='attendance_calculations.final_summary.present_days',
            status='FINAL' if complete else 'PENDING_FINAL', duplicate_calculation_days=sum(len(r)>1 for r in grouped.values())),
        official_calculation_source='approved_timesheet_and_overtime', can_calculate_payroll=False,
        excel_fallback_used=False)
