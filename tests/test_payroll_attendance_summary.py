"""Canonical employee Attendance counts and scoped GET, with disposable data."""
import json
import sqlite3
import pytest
import app as p
from werkzeug.exceptions import HTTPException
from services.attendance_employee_summary import employee_summary
from tests.test_payroll_batch1_safety import payroll  # noqa: F401


@pytest.fixture
def database():
    c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
    c.executescript('''
      CREATE TABLE employees(id INTEGER,tenant_id INTEGER);
      CREATE TABLE sites(id INTEGER,tenant_id INTEGER);
      CREATE TABLE assignments(employee_id INTEGER,tenant_id INTEGER,site_id INTEGER,start_date TEXT,end_date TEXT,status TEXT);
      CREATE TABLE shifts(id INTEGER,tenant_id INTEGER,is_off_day INTEGER);
      CREATE TABLE employee_rosters(employee_id INTEGER,tenant_id INTEGER,site_id INTEGER,roster_date TEXT,shift_id INTEGER,status TEXT);
      CREATE TABLE attendance_events(employee_id INTEGER,tenant_id INTEGER,site_id INTEGER,work_date TEXT,event_type TEXT,event_status TEXT);
      CREATE TABLE attendance_calculations(id INTEGER,employee_id INTEGER,tenant_id INTEGER,site_id INTEGER,work_date TEXT,is_active INTEGER,lifecycle_status TEXT,status TEXT,actual_checkin TEXT,actual_checkout TEXT,late_minutes INTEGER,early_checkin_minutes INTEGER,early_checkout_minutes INTEGER,net_work_minutes INTEGER,calculation_version TEXT,result_json TEXT,work_plan_snapshot_json TEXT);
      INSERT INTO employees VALUES (1,10),(2,10),(3,20);
      INSERT INTO sites VALUES(7,10),(8,10),(9,20);
      INSERT INTO assignments VALUES(1,10,7,'2026-01-01','2026-09-30','ENDED'),(2,10,7,'2026-01-01',NULL,'ACTIVE'),(3,20,9,'2026-01-01',NULL,'ACTIVE');
      INSERT INTO shifts VALUES(1,10,0),(2,10,1);
      INSERT INTO employee_rosters VALUES(1,10,7,'2026-09-01',1,'scheduled'),(1,10,7,'2026-09-02',2,'scheduled'),(2,10,7,'2026-09-01',1,'scheduled');
      INSERT INTO attendance_events VALUES(1,10,7,'2026-09-01','checkin','raw'),(1,10,7,'2026-09-01','checkin','raw'),(1,10,7,'2026-09-01','checkout','raw'),(1,10,7,'2026-09-02','checkin','void'),(1,10,8,'2026-09-02','checkin','raw'),(1,20,7,'2026-09-02','checkin','raw'),(2,10,7,'2026-09-01','checkin','raw'),(2,10,7,'2026-09-02','checkin','raw');
    ''')
    yield c
    c.close()


def summary(c,employee=1,**kwargs):
    return employee_summary(c,tenant_id=10,site_id=7,employee_id=employee,
        start_date='2026-09-01',end_date='2026-09-02',summarize_days=p._attendance_summary_contract_from_days,**kwargs)


def test_counts_employee_dates_and_scope_without_writes_or_workbook(database):
    before=list(database.iterdump())
    a=summary(database);b=summary(database,2)
    assert a['schedule']['scheduled_work_days']==1 and a['schedule']['off_days']==1
    assert a['attendance']['observed_present_days']==1 and a['attendance']['paired_punch_days']==1
    assert b['attendance']['observed_present_days']==2
    assert a['attendance']['final_summary'] is None and a['attendance']['status']=='PENDING_FINAL'
    assert not a['excel_fallback_used'] and not a['can_calculate_payroll']
    assert list(database.iterdump())==before


def test_empty_database_is_zero_not_a_role_schedule_fallback(database):
    database.execute('DELETE FROM attendance_events')
    a=summary(database)
    assert a['database_available'] and a['attendance']['observed_present_days']==0
    assert not a['excel_fallback_used']


def test_missing_table_is_explicit_not_zero_or_workbook(database):
    database.execute('DROP TABLE attendance_events')
    a=summary(database)
    assert not a['database_available'] and not a['attendance']['available']
    assert a['missing_tables']==['attendance_events'] and not a['excel_fallback_used']


def final_row(c,key,day,status='present'):
    snapshot=json.dumps({'leave_context':{},'work_date':day})
    c.execute('INSERT INTO attendance_calculations VALUES(?,1,10,7,?,1,?,?,?,?,0,0,0,480,?,?,?)',
        (key,day,'final',status,'2026-09-01T07:00' if status=='present' else None,
         '2026-09-01T15:00' if status=='present' else None,'v1',snapshot,json.dumps({'is_off_day':status=='off_day'})))


def test_final_calculation_coverage_and_duplicate_never_authorize_payroll(database):
    final_row(database,1,'2026-09-01');final_row(database,2,'2026-09-02','off_day')
    a=summary(database)
    assert a['attendance']['status']=='FINAL' and a['attendance']['final_summary']['present_days']==1
    assert a['attendance']['final_summary']['scheduled_work_days']==1
    assert not a['can_calculate_payroll']
    final_row(database,3,'2026-09-01')
    a=summary(database)
    assert a['attendance']['status']=='PENDING_FINAL' and a['attendance']['duplicate_calculation_days']==1
    assert a['attendance']['final_summary']['present_days']==0


def test_roster_duplicates_and_foreign_identity_fail_closed(database):
    database.execute("INSERT INTO employee_rosters VALUES(1,10,7,'2026-09-01',1,'scheduled')")
    a=summary(database)
    assert a['schedule']['unresolved_days']==1 and a['schedule']['duplicate_days']==1
    assert a['schedule']['scheduled_work_days']==0
    with pytest.raises(PermissionError):summary(database,3)


def call(fixture,**args):
    application,actor,_,_=fixture
    params=dict(site_id=50300,employee_id=50500,start_date='2026-07-18',end_date='2026-07-18')
    params.update(args)
    from urllib.parse import urlencode
    with application.test_request_context('/api/attendance/employee-summary?'+urlencode(params)):
        p.session['user']={'tenant_id':actor.tenant_id}
        return application.make_response(application.view_functions['attendance_employee_summary']())


def test_endpoint_reads_existing_final_attendance_and_cannot_write(payroll):
    c=p._db_connect();before=list(c.iterdump())
    r=call(payroll);assert r.status_code==200,r.get_data(as_text=True)
    data=r.get_json()['data'];assert data['attendance']['final_summary']['present_days']==1
    assert data['attendance']['status']=='FINAL' and r.headers['Cache-Control']=='no-store'
    assert list(c.iterdump())==before;c.close()


def test_endpoint_permissions_scope_and_dates(payroll,monkeypatch):
    for permission in ('view_payroll','view_attendance'):
        monkeypatch.setattr(p,'_tenant_user_has_permission',lambda user,key:key!=permission)
        assert call(payroll).status_code==403
    monkeypatch.setattr(p,'_tenant_user_has_permission',lambda *args:True)
    for key,value,expected in [('employee_id',999999,403),('employee_id','bad',422),('employee_id','²',422),
                               ('employee_id','99999999999999999999999999',422),
                               ('site_id',999999,403),('start_date','bad',422),('end_date','2026-07-17',422)]:
        application,actor,_,_=payroll
        from urllib.parse import urlencode
        args=dict(site_id=50300,employee_id=50500,start_date='2026-07-18',end_date='2026-07-18');args[key]=value
        with application.test_request_context('/api/attendance/employee-summary?'+urlencode(args)):
            p.session['user']={'tenant_id':actor.tenant_id}
            try:
                response=application.view_functions['attendance_employee_summary']()
            except HTTPException as exc:
                response=exc
            assert application.make_response(response).status_code==expected


def test_endpoint_schema_failure_reports_unavailable_without_excel_fallback(payroll,monkeypatch):
    from services import attendance_employee_summary as source
    def unavailable(*args,**kwargs):
        raise sqlite3.OperationalError('fixture read failure')
    monkeypatch.setattr(source,'employee_summary',unavailable)
    response=call(payroll)
    assert response.status_code==503 and response.get_json()['ok'] is False
    assert 'data' not in response.get_json()
