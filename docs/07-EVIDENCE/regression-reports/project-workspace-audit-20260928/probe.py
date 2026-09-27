"""Disposable audit probes. No operational database or production writes."""
import os
import sys
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit
import json
import sqlite3
import uuid

ROOT = Path(__file__).resolve().parents[4]
AUDIT_TMP = ROOT / '.tmp-project-audit-20260928'
AUDIT_TMP.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT))
os.environ['PRESENSI_DB_PATH'] = str(AUDIT_TMP / 'unused.db')
os.environ['ENABLE_SEED_DATA'] = '0'
import pytest
import app as appmod
from flask import template_rendered
from tests.test_project_workspace import project_workspace_db, _login
from project_workspace.queries import overview_projection, workforce_projection, payroll_readiness_projection, attendance_projection
from types import SimpleNamespace

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.targets = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'a':
            self.targets.append(('GET', a.get('href', '')))
        elif tag == 'form':
            self.targets.append((a.get('method', 'GET').upper(), a.get('action', '')))

def emit(name, value):
    print(json.dumps({'probe': name, 'result': value}, ensure_ascii=True), flush=True)

mp = pytest.MonkeyPatch()
dbdir = AUDIT_TMP / ('probe-db-' + uuid.uuid4().hex[:8])
dbdir.mkdir(exist_ok=True)
db = project_workspace_db.__wrapped__(dbdir, mp)
appmod._activate_tenant_subscription(901, appmod.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE, source='test')
appmod._set_owner_console_addons([appmod.ADDON_PAYROLL], 901)
application = appmod.create_app()
application.config.update(TESTING=True)
client = application.test_client()
_login(client)
captured = {}
def capture(sender, template, context, **extra):
    captured.clear()
    captured.update(context)
template_rendered.connect(capture, application)
emit('routes', [{'rule': str(r), 'endpoint': r.endpoint, 'methods': sorted(r.methods - {'HEAD', 'OPTIONS'})} for r in application.url_map.iter_rules() if '/projects' in str(r)])
suffixes = ['', '/workforce', '/workforce/employees', '/assignments', '/pkwt', '/workforce/positions', '/workforce/employee-capabilities', '/scheduling', '/scheduling/shift-setup', '/scheduling/break-time', '/scheduling/holiday', '/attendance', '/work-time', '/payroll', '/reports', '/setup']
if '--logic-only' in sys.argv:
    suffixes = []
targets = set()
pages = []
adapter = application.url_map.bind('localhost')
for suffix in suffixes:
    url = '/dashboard/admin/projects/901' + suffix + '?from=2026-09-07&to=2026-09-07&period=2026-09&month=2026-09'
    resp = client.get(url, follow_redirects=True)
    html = resp.get_data(as_text=True)
    parser = Links()
    parser.feed(html)
    targets.update(parser.targets)
    pages.append({'path': suffix or '/', 'status': resp.status_code, 'redirects': len(resp.history), 'project_selector': 'projectWorkspaceSelector' in html})
    if suffix == '/reports':
        emit('reports_page', {'report_title': 'Project Operational Report' in html, 'advanced_reports_links': html.count('Advanced Reports'), 'same_view_as_overview': '<!-- 8 Real Operational KPI Cards -->' in html})
    if suffix in ('/assignments', '/pkwt', '/scheduling/shift-setup', '/scheduling/break-time', '/scheduling/holiday'):
        emit('selector_options_' + suffix, [{'id': s.get('id'), 'name': s.get('name')} for s in captured.get('project_sites', [])])
emit('page_smoke', pages)
unresolved = []
empty = []
for method, target in sorted(targets):
    if not target or target == '#' or target.startswith('javascript:'):
        empty.append({'method': method, 'target': target})
    elif target.startswith('/'):
        try:
            adapter.match(urlsplit(target).path, method=method)
        except Exception as exc:
            unresolved.append({'method': method, 'target': target, 'error': type(exc).__name__})
emit('rendered_links', {'unique_targets': len(targets), 'unresolved': unresolved, 'empty_or_js': empty})

# Keep real request guards; vary only the effective permission policy returned to them.
for permissions in ([] if '--logic-only' in sys.argv else ({'manage_assignments': True}, {'view_reports': True}, {'view_attendance': True})):
    with mp.context() as scoped:
        scoped.setattr(appmod, '_effective_permissions_for', lambda user: permissions)
        direct = client.get('/dashboard/admin/projects/901/attendance?from=2026-09-07&to=2026-09-07')
        resp = client.get('/dashboard/admin/projects/901?from=2026-09-07&to=2026-09-07')
        html = resp.get_data(as_text=True)
        emit('permission_projection', {'permissions': permissions, 'direct_attendance': direct.status_code, 'overview': resp.status_code, 'employee_name_exposed': 'Project Employee' in html, 'attendance_kpi_exposed': 'Hadir Hari Ini' in html, 'work_time_status_exposed': 'READY_FOR_PAYROLL' in html, 'modules': list(captured.get('project_context').allowed_modules) if captured.get('project_context') else []})

conn = sqlite3.connect(db)
conn.row_factory = sqlite3.Row
context = SimpleNamespace(tenant_id=901, site_id=901, site_name='Project Alpha', client_id=901)
workforce = workforce_projection(conn, tenant_id=901, site_id=901, on_date='2026-09-07')
baseline = overview_projection(context, workforce, conn=conn, on_date='2026-09-07')
emit('overview_baseline', {k: baseline[k] for k in ('present_today', 'alpa_today', 'work_time', 'payroll')})
conn.execute('SAVEPOINT no_checkin')
conn.execute("DELETE FROM attendance_events WHERE tenant_id=901")
conn.execute("DELETE FROM leave_requests WHERE employee_id=901")
no_checkin = overview_projection(context, workforce, conn=conn, on_date='2026-09-07')
emit('alpa_without_final_absence', {'alpa_today': no_checkin['alpa_today'], 'calculation_status': conn.execute('SELECT status FROM attendance_calculations WHERE employee_id=901').fetchone()[0]})
conn.execute('ROLLBACK TO no_checkin')
conn.execute('RELEASE no_checkin')

class FailingAttendance:
    def execute(self, sql, params=()):
        if 'attendance_calculations' in sql:
            raise sqlite3.OperationalError('injected disposable audit read failure')
        return conn.execute(sql, params)
fault = overview_projection(context, workforce, conn=FailingAttendance(), on_date='2026-09-07')
emit('silent_read_failure', {'late_today': fault['late_today'], 'error_indicator_keys': [k for k in fault if 'error' in k or 'unavailable' in k]})

ready_args = dict(tenant_id=901, site_id=901, period='2026-09', period_start='2026-09-01', period_end='2026-09-30')
emit('payroll_baseline', payroll_readiness_projection(conn, **ready_args))
conn.execute('SAVEPOINT identity_mismatch')
conn.execute("INSERT INTO employees (id,nik,employee_number,name,full_name,email,no_hp,address,gender,status_nikah,is_active,tenant_id,created_at) VALUES (904,'AUDIT-904','AUDIT-904','Unassigned Employee','Unassigned Employee','unassigned@example.test','0800000904','Synthetic Address','male','single',1,901,CURRENT_TIMESTAMP)")
conn.execute("INSERT INTO users (id,email,name,role,password_hash,is_active,tier,tenant_id,created_at) VALUES (99004,'unassigned@example.test','Unassigned Employee','employee','hash',1,'pro',901,CURRENT_TIMESTAMP)")
conn.execute("INSERT INTO assignments (id,employee_user_id,employee_id,client_id,site_id,position_id,job_title,start_date,end_date,status,tenant_id,created_at) VALUES (904,99004,904,901,901,901,'Operator','2026-09-01','2026-09-15','ENDED',901,CURRENT_TIMESTAMP)")
conn.execute('UPDATE timesheets SET employee_id=904,employee_user_id=99004,employee_email=\'unassigned@example.test\',assignment_id=904 WHERE id=901')
conn.execute('UPDATE overtime_period_locks SET employee_id=904 WHERE id=901')
conn.execute('UPDATE employee_rosters SET employee_id=904,employee_user_id=99004,assignment_id=904 WHERE id=901')
conn.execute('UPDATE roster_publication_items SET employee_id=904 WHERE publication_id=901')
conn.execute('UPDATE attendance_calculations SET employee_id=904,employee_user_id=99004,assignment_id=904 WHERE employee_id=901')
conn.execute('UPDATE attendance_events SET employee_id=904,employee_user_id=99004,assignment_id=904 WHERE employee_id=901')
mismatch = payroll_readiness_projection(conn, **ready_args)
emit('payroll_wrong_employee_same_count', {'ready': mismatch['ready'], 'counts': mismatch['counts'], 'blockers': mismatch['blockers'], 'timesheet_employee': 904, 'assigned_employee': 901})
conn.execute('ROLLBACK TO identity_mismatch')
conn.execute('RELEASE identity_mismatch')

conn.execute('SAVEPOINT ended_assignment')
conn.execute("UPDATE assignments SET status='ENDED',end_date='2026-09-15' WHERE id=901")
ended = payroll_readiness_projection(conn, **ready_args)
emit('payroll_ended_in_period', {'ready': ended['ready'], 'active_workforce': ended['counts']['active_workforce'], 'blockers': ended['blockers']})
conn.execute('ROLLBACK TO ended_assignment')
conn.execute('RELEASE ended_assignment')

conn.execute('SAVEPOINT large_export')
conn.executemany("INSERT INTO attendance_events (idempotency_key,tenant_id,employee_id,employee_user_id,assignment_id,client_id,site_id,event_type,event_source,event_time,work_date,event_status,raw_payload_json,created_at) VALUES (?,901,901,903,901,901,901,'checkin','synthetic','2026-09-07 08:00:00','2026-09-07','accepted','{}',CURRENT_TIMESTAMP)", [(f'audit-export-{i}',) for i in range(5001)])
projection = attendance_projection(conn, tenant_id=901, site_id=901, date_from='2026-09-07', date_to='2026-09-07', limit=appmod.REPORT_EXPORT_MAX_ROWS)
emit('export_cap', {'configured_max': appmod.REPORT_EXPORT_MAX_ROWS, 'event_count': projection['event_count'], 'export_rows': len(projection['rows']), 'truncation_flag': projection.get('truncated')})
conn.execute('ROLLBACK TO large_export')
conn.execute('RELEASE large_export')
conn.close()

# Same-tenant sibling Site: Project UI must not silently act as a global editor.
with sqlite3.connect(db) as seed:
    seed.execute("INSERT INTO sites(id,client_id,name,tenant_id,is_active,created_at) VALUES (904,901,'Sibling Audit Project',901,1,CURRENT_TIMESTAMP)")
with client.session_transaction() as session:
    session['csrf_token'] = 'audit-synthetic-csrf'
headers = {'X-CSRFToken': 'audit-synthetic-csrf', 'Referer': 'http://localhost/dashboard/admin/projects/901/scheduling/break-time'}
payload = {'name': 'Sibling Break Audit', 'scope_type': 'SITE', 'site_id': 904, 'client_id': 901, 'break_type': 'fixed', 'break_minutes': 60, 'break_start': '12:00', 'break_end': '13:00', 'break_paid': 0, 'status': 'active', 'effective_from': '2026-09-01'}
created = client.post('/api/break-schedules', json=payload, headers=headers)
listed = client.get('/api/break-schedules')
emit('break_project_scope', {'create_status': created.status_code, 'create_result': created.get_json(), 'list_status': listed.status_code, 'sites_returned': [r.get('site_id') for r in (listed.get_json() or {}).get('data', [])]})
if created.status_code == 201:
    rowid = created.get_json()['data']['id']
    updated = client.put(f'/api/break-schedules/{rowid}', json={**payload, 'name': 'Edited From Project Alpha'}, headers=headers)
    reload_data = client.get(f'/api/break-schedules/{rowid}').get_json()
    emit('break_sibling_edit_reload', {'update_status': updated.status_code, 'reload_name': (reload_data or {}).get('data', {}).get('name'), 'reload_site': (reload_data or {}).get('data', {}).get('site_id')})
holiday = client.post('/api/holidays', json={'name': 'Tenant Wide From Project', 'scope_type': 'TENANT', 'site_id': None, 'client_id': None, 'holiday_date': '2026-09-28', 'pay_status': 'paid', 'holiday_type': 'company', 'recurrence_type': 'none', 'status': 'active'}, headers={**headers, 'Referer': 'http://localhost/dashboard/admin/projects/901/scheduling/holiday'})
emit('holiday_tenant_scope_from_project', {'status': holiday.status_code, 'result': holiday.get_json()})
template_rendered.disconnect(capture, application)
mp.undo()
