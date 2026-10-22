"""PMR setup uses only disposable sources and retains canonical Payroll authority."""
import json
from copy import deepcopy
from types import SimpleNamespace

import pytest

import app as p
from services.payroll_setup import COMPONENTS, VERSION, extract_workbook, load_source, validate_setup
from tests.test_payroll_batch1_safety import payroll  # noqa: F401


@pytest.fixture
def pmr_setup(payroll, tmp_path):
    application, actor, _, _ = payroll
    directory = tmp_path / 'setup-sources'
    source = dict(version=VERSION, tenant_id=50100, site_id=50300,
                  source_project='PMR BITUNG', filename='fixture.xlsx', fingerprint='fixture-source-v1',
                  source_notes=['Periode sumber berbeda. Pilih periode setup.'], rates=[])
    for month in (7, 8):
        for position, base in [('DANRU', '4000000'), ('SO', '3500000')]:
            source['rates'].append(dict(key=f'{month:02d}:{position}', month=month, position=position,
                scheduled_days='20', components=[dict(code=code, name=name, locator=f'Lookup!{col}6',
                value=base if code == 'BASE' else '500000' if code == 'FIX_OT' else None if code == 'OTHER' else '0')
                for code, name, col in COMPONENTS]))
    target = directory / '50100' / '50300.json'
    target.parent.mkdir(parents=True)
    target.write_text(json.dumps(source), encoding='utf-8')
    application.config['PAYROLL_SETUP_SOURCE_DIR'] = str(directory)
    conn = p._db_connect()
    conn.execute("UPDATE sites SET name='PT. PRIMA MAKMUR BITUNG' WHERE id=50300")
    other_site_id = int(conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM sites").fetchone()[0])
    conn.execute("INSERT INTO sites (id,tenant_id,client_id,name) VALUES (?,?,50200,'Other Project')",
                 (other_site_id, 50100))
    conn.commit(); conn.close()
    return payroll, source, directory, other_site_id


def request_setup(fixture, site_id='50300', method='GET', payload=None):
    application, actor, _, _ = fixture
    with application.test_request_context('/api/payroll/setup?site_id='+site_id, method=method, json=payload):
        p.session['user'] = {'tenant_id': actor.tenant_id}
        return application.make_response(application.view_functions['payroll_project_setup']())


def test_external_source_directory_from_environment(pmr_setup, monkeypatch):
    fixture, source, directory, _ = pmr_setup
    monkeypatch.setenv('PAYROLL_SETUP_SOURCE_DIR', str(directory))
    application = p.create_app()
    application.config['TESTING'] = True
    assert application.config['PAYROLL_SETUP_SOURCE_DIR'] == str(directory)
    response = request_setup((application, *fixture[1:]))
    assert response.status_code == 200
    assert response.get_json()['data']['source']['fingerprint'] == source['fingerprint']


def setup_payload(source):
    rate = source['rates'][0]
    return dict(period='2026-07', rate_key=rate['key'], source_fingerprint=source['fingerprint'],
                components=[dict(code=row['code'], value=row['value'] if row['value'] is not None else '0') for row in rate['components']])


def test_setup_reads_exact_bound_source_without_operational_mutation(pmr_setup):
    fixture, source, _, _ = pmr_setup
    conn = p._db_connect()
    before = {table: conn.execute(f'SELECT * FROM {table}').fetchall() for table in
              ('payroll', 'payroll_employee_profiles', 'timesheets', 'overtime_period_locks', 'assignments')}
    response = request_setup(fixture)
    assert response.status_code == 200 and response.headers['Cache-Control'] == 'no-store'
    assert response.get_json()['data']['source']['source_project'] == 'PMR BITUNG'
    assert response.get_json()['data']['project']['name'] == 'PT. PRIMA MAKMUR BITUNG'
    assert response.get_json()['data']['rates'] == source['rates']
    assert response.get_json()['data']['rates'][0]['components'][-1]['value'] is None
    result = request_setup(fixture, method='POST', payload=setup_payload(source))
    assert result.status_code == 200
    data = result.get_json()['data']
    assert (data['period_start'], data['period_end']) == ('2026-06-16', '2026-07-15')
    assert data['final_net_pay'] is None and data['production_authorized'] is False
    assert data['can_calculate_real_gmi'] is False
    for table, rows in before.items():
        assert conn.execute(f'SELECT * FROM {table}').fetchall() == rows
    conn.close()


def test_unprepared_project_no_project_permission_and_tenant_guards(pmr_setup, monkeypatch):
    fixture, _, directory, other_site_id = pmr_setup
    assert request_setup(fixture, str(other_site_id)).status_code == 409
    assert 'belum memiliki sumber Setup Payroll private' in request_setup(fixture, str(other_site_id)).get_json()['reason']
    assert request_setup(fixture, '').status_code == 422
    assert load_source(directory, tenant_id=50999, site_id=50300) is None
    monkeypatch.setattr(p, '_tenant_user_has_permission', lambda *a: False)
    assert request_setup(fixture).status_code == 403


@pytest.mark.parametrize('issue', ['tenant', 'site', 'shape', 'duplicate', 'rate', 'json'])
def test_private_source_corruption_or_wrong_binding_is_unavailable(pmr_setup, issue):
    fixture, source, directory, other_site_id = pmr_setup
    broken = deepcopy(source)
    if issue == 'tenant': broken['tenant_id'] = 50999
    if issue == 'site': broken['site_id'] = other_site_id
    if issue == 'shape': broken['rates'] = [{}]
    if issue == 'duplicate': broken['rates'].append(deepcopy(broken['rates'][0]))
    if issue == 'rate': broken['rates'][0]['components'][0]['value'] = '-1'
    text = '{' if issue == 'json' else json.dumps(broken)
    (directory / '50100' / '50300.json').write_text(text, encoding='utf-8')
    assert request_setup(fixture).status_code == 409


@pytest.mark.parametrize('issue', ['blank', 'negative', 'duplicate', 'missing', 'unknown', 'month', 'fingerprint', 'year'])
def test_invalid_setup_rejected_without_inferred_values(pmr_setup, issue):
    fixture, source, _, _ = pmr_setup
    payload = setup_payload(source)
    if issue == 'blank': payload['components'][-1]['value'] = ''
    if issue == 'negative': payload['components'][0]['value'] = '-1'
    if issue == 'duplicate': payload['components'][-1] = deepcopy(payload['components'][0])
    if issue == 'missing': payload['components'].pop()
    if issue == 'unknown': payload['employee_id'] = 50500
    if issue == 'month': payload['period'] = '2026-08'
    if issue == 'fingerprint': payload['source_fingerprint'] = 'old'
    if issue == 'year': payload['period'] = '0000-07'
    response = request_setup(fixture, method='POST', payload=payload)
    assert response.status_code == 422
    assert 'contoh' not in response.get_json()['reason'].lower()
    assert 'simulasi' not in response.get_json()['reason'].lower()


def test_extract_only_lookup_pmr_preserves_blanks_and_excludes_identity(monkeypatch, tmp_path):
    import openpyxl
    header = {1: 'Project', 2: 'Month', 4: 'Title', 6: 'Base Salary', 13: 'Schedule'}
    def cells(values, row):
        return [SimpleNamespace(value=value, row=row) for value in values]
    values = ['PMR BITUNG', 'July', 'ignored', 'SO', 'ignored', 3500000, 500000, 0, 0, 0, 0, None, 20]
    lookup = SimpleNamespace(cell=lambda row, col: SimpleNamespace(value=header.get(col)),
        iter_rows=lambda **kwargs: iter([cells(values, 6), cells(['Other Project']+values[1:], 7)]))
    reports = {'D3': SimpleNamespace(value='source period')}
    timesheet = {'N6': SimpleNamespace(value='source start'), 'AB6': SimpleNamespace(value='source end')}
    class Workbook(dict):
        def close(self): self.closed = True
    workbook = Workbook(Lookup=lookup, REPORT=reports, Timesheet=timesheet)
    monkeypatch.setattr(openpyxl, 'load_workbook', lambda *args, **kwargs: workbook)
    path = tmp_path / 'fixture.xlsx'; path.write_bytes(b'disposable-source')
    result = extract_workbook(path, tenant_id=50100, site_id=50300)
    assert len(result['rates']) == 1 and result['rates'][0]['components'][-1]['value'] is None
    assert result['source_project'] == 'PT. PRIMA MAKMUR BITUNG'
    assert result['rates'][0]['components'][0]['locator'] == 'Lookup!F6'
    assert 'ignored' not in json.dumps(result)
    assert workbook.closed is True
    values[0] = 'PT. PRIMA MAKMUR BITUNG'
    assert len(extract_workbook(path, tenant_id=50100, site_id=50300)['rates']) == 1
    values[1] = 'unknown'
    with pytest.raises(ValueError): extract_workbook(path, tenant_id=50100, site_id=50300)
