"""Matrix uses only disposable synthetic Payroll fixtures."""
import pytest
import app as p
from tests.test_payroll_batch1_safety import payroll
from services.payroll_matrix import readiness_matrix


def test_matrix_readonly_scope_history_and_redaction(payroll):
    conn = p._db_connect()
    params = dict(tenant_id=50100, period_start='2026-07-18', period_end='2026-07-18', run_type='REGULAR')
    try:
        conn.execute('PRAGMA query_only=ON')
        before = conn.total_changes
        result = readiness_matrix(conn, **params, site_id=50300)
        assert [item['employee_id'] for item in result['items']] == [50500]
        assert result['items'][0]['readiness']['can_calculate_real_gmi'] is False
        assert 'salary_base' not in str(result) and 'stage5@test.local' not in str(result)
        assert readiness_matrix(conn, **params, site_id=99999)['items'] == []
        assert readiness_matrix(conn, **(params | {'tenant_id':99999}))['items'] == []
        assert readiness_matrix(conn, **params, search="' OR 1=1 --")['items'] == []
        assert readiness_matrix(conn, **params, after=50500)['items'] == []
        assert conn.total_changes == before
        for override in [{'period_start':'20260718'}, {'period_end':'2026-07-17'}, {'after':-1}, {'tenant_id':None}]:
            with pytest.raises(ValueError): readiness_matrix(conn, **(params | override))
    finally:
        conn.close()


def test_matrix_http_permission_validation(payroll, monkeypatch):
    application, actor, _, _ = payroll
    path='/api/payroll/readiness/matrix?period_start=2026-07-18&period_end=2026-07-18&run_type=REGULAR'
    def get(suffix=''):
        with application.test_request_context(path+suffix):
            p.session['user']={'tenant_id':actor.tenant_id}
            return application.make_response(application.view_functions['payroll_readiness']())
    assert get().status_code == 200
    assert get().headers['Cache-Control'] == 'no-store'
    checks=get().get_json()['data']['items'][0]['readiness']['checks']
    assert next(c for c in checks if c['key']=='tax')['resolution_url'].endswith('/employees/50500?tab=payroll-finance')
    assert get('&site_id=bad').status_code == 400
    assert get('&position_id=bad').status_code == 400
    assert get('&position_id=-1').status_code == 400
    assert get('&after=bad').status_code == 400
    assert get('&after=999999999999999999999999').status_code == 400
    assert get('&site_id=999999999999999999999999').status_code == 400
    monkeypatch.setattr(p, '_tenant_user_has_permission', lambda *a: False)
    assert get().status_code == 403


def test_matrix_cursor_and_mixed_scope_no_partial_leak(monkeypatch):
    import sqlite3
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    conn.executescript('''
        CREATE TABLE employees(id INTEGER PRIMARY KEY, tenant_id INTEGER,name TEXT);
        CREATE TABLE sites(id INTEGER,tenant_id INTEGER,client_id INTEGER);
        CREATE TABLE assignments(id INTEGER,tenant_id INTEGER,employee_id INTEGER,site_id INTEGER,status TEXT,start_date TEXT,end_date TEXT);
        INSERT INTO sites VALUES(1,1,10);
    ''')
    conn.executemany('INSERT INTO employees VALUES(?,1,?)', [(i,f'Synthetic {i}') for i in range(1,28)])
    conn.executemany("INSERT INTO assignments VALUES(?,1,?,1,'ENDED','2026-01-01','2026-01-31')", [(i,i) for i in range(1,28)])
    conn.commit()
    def evaluate(self, **params):
        if params['employee_id'] == 25:
            raise PermissionError('mixed_scope')
        return {'can_calculate_real_gmi':False}
    monkeypatch.setattr('services.payroll_matrix.PayrollReadinessService.evaluate',evaluate)
    params=dict(tenant_id=1,period_start='2026-01-01',period_end='2026-01-31',run_type='REGULAR',site_id=1)
    first=readiness_matrix(conn,**params)
    assert len(first['items'])==24 and first['next_after']==25
    assert 25 not in [r['employee_id'] for r in first['items']]
    last=readiness_matrix(conn,**params,after=first['next_after'])
    assert [r['employee_id'] for r in last['items']]==[26,27]
    assert last['next_after'] is None
    conn.executescript('''
        ALTER TABLE assignments ADD COLUMN position_id INTEGER;
        CREATE TABLE positions(id INTEGER PRIMARY KEY,tenant_id INTEGER);
        INSERT INTO positions VALUES(5,1),(6,2);
        UPDATE assignments SET position_id=5 WHERE employee_id=1;
        UPDATE assignments SET position_id=6 WHERE employee_id=2;
    ''')
    assert [r['employee_id'] for r in readiness_matrix(conn,**params,position_id=5)['items']]==[1]
    assert readiness_matrix(conn,**params,position_id=6)['items']==[]
    assert readiness_matrix(conn,**params,position_id=999)['items']==[]
    conn.close()


def test_context_filters_and_persisted_snapshots(payroll):
    application, actor, pid, sheet = payroll
    conn=p._db_connect()
    params=dict(tenant_id=50100,period_start='2026-07-18',period_end='2026-07-18',run_type='REGULAR')
    try:
        conn.execute('PRAGMA query_only=ON')
        record=next(i for i in readiness_matrix(conn,**params)['items'] if i['employee_id']==50500)
        assert record['snapshots'][0]['id']==pid
        stored=conn.execute('SELECT total_gaji FROM payroll WHERE id=?',(pid,)).fetchone()[0]
        assert record['snapshots'][0]['total_gaji']==stored
        assert readiness_matrix(conn,**(params | {'run_type':'THR'}))['items'][0]['snapshots']==[]
        assert readiness_matrix(conn,**(params | {'period_end':'2026-07-19'}))['items'][0]['snapshots']==[]
    finally:
        conn.close()
    assert [s['id'] for s in p._list_timesheets(actor,employee_id=50500)]==[sheet['id']]
    assert p._list_timesheets(actor,employee_id=99999)==[]
    foreign=p.User(id=59901,email='foreign@test.local',role='hr_superadmin',name='Foreign',tier='enterprise',tenant_id=50999)
    assert p._list_timesheets(foreign,employee_id=50500)==[]
    for value in ['bad','0','-1','999999999999999999999']:
        with pytest.raises(ValueError): p._list_timesheets(actor,employee_id=value)
    assert all(a['employee_id']==50500 for a in p._list_assignments(tenant_id=50100,employee_id=50500))
    assert p._list_assignments(tenant_id=50100,employee_id=99999)==[]
    assert p._list_assignments(tenant_id=50999,employee_id=50500)==[]
