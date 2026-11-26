"""Configuration, Compensation linkage and migration checks on disposable SQLite."""
from copy import deepcopy
import json
import sqlite3
import pytest
import app as p
from services.approval_routing import ensure_schema
from services.payroll_compensation import CompensationService, install_schema as install_compensation
from services.payroll_setup_configuration import SetupConfigurationService, SetupConfigurationError, install_employee_policy_schema, install_schema, OTHER_CODES, program_defaults, empty_policy_components
from tests.test_payroll_setup import payroll, pmr_setup  # noqa: F401


@pytest.fixture
def configured_setup(pmr_setup):
    fixture,source,directory,other_site=pmr_setup
    application,actor,_,_=fixture
    application.config['PAYROLL_COMPENSATION_ENABLED']='1'
    source['configuration_defaults']={'period':'2026-07','inactive_blank_components':True,'reason':'Operator decision in disposable test.',
        'tax_method':'GROSS','rounding':'HALF_UP_IDR','tax_rule_reference':'Disposable tax recommendation reference',
        'recommendation_reference':'Gross follows deduction trace; final non-statutory earning uses half-up IDR.'}
    (directory/'50100'/'50300.json').write_text(json.dumps(source),encoding='utf-8')
    conn=p._db_connect();ensure_schema(conn);conn.commit();install_compensation(conn);install_schema(conn);install_employee_policy_schema(conn);install_employee_policy_schema(conn)
    pid=conn.execute("INSERT INTO positions(tenant_id,name,status,created_at) VALUES (50100,'Security Officer','ACTIVE',?)",(p._now_ts(),)).lastrowid
    pid2=conn.execute("INSERT INTO positions(tenant_id,name,status,created_at) VALUES (50100,'DANRU','ACTIVE',?)",(p._now_ts(),)).lastrowid
    conn.execute('UPDATE assignments SET position_id=? WHERE employee_id=50500 AND tenant_id=50100',(pid,))
    original=dict(conn.execute('SELECT * FROM employees WHERE id=50500').fetchone())
    original.update(id=50501,nik='employee-fixture-50501',email='employee50501@test.local',employee_number='FIX-50501',name='Second fixture employee',no_hp='085050100001')
    conn.execute('INSERT INTO employees ('+','.join(original)+') VALUES ('+','.join('?' for _ in original)+')',list(original.values()))
    assignment=dict(conn.execute('SELECT * FROM assignments WHERE employee_id=50500').fetchone())
    account=dict(conn.execute('SELECT * FROM users WHERE id=?',(assignment['employee_user_id'],)).fetchone())
    account.update(id=conn.execute('SELECT COALESCE(MAX(id), 0) + 1 FROM users').fetchone()[0],email='employee50501@test.local',name='Second fixture employee')
    conn.execute('INSERT INTO users ('+','.join(account)+') VALUES ('+','.join('?' for _ in account)+')',list(account.values()))
    assignment.update(id=conn.execute('SELECT MAX(id)+1 FROM assignments').fetchone()[0],employee_id=50501,employee_user_id=account['id'],position_id=pid2)
    conn.execute('INSERT INTO assignments ('+','.join(assignment)+') VALUES ('+','.join('?' for _ in assignment)+')',list(assignment.values()));conn.commit()
    yield fixture,source,conn,int(pid),int(pid2),other_site
    conn.close()


def rate_draft(fixture,source,conn,pid,key='configuration-rate-001',rate_key='07:SO',value='3500000',employee_id=None):
    actor=fixture[1]
    scope={'user_id':actor.id,'tenant_id':actor.tenant_id,'role':actor.role,'permissions':{'view_payroll','manage_payroll'},'client_id':None,'site_id':None}
    service=CompensationService(conn,actor.tenant_id,enabled=True)
    return service.create(scope,dict(record_type='EMPLOYEE_RATE' if employee_id else 'SITE_POSITION_RATE',site_id=50300,position_id=pid,employee_id=employee_id,
        effective_from='2026-06-16',effective_to='2026-07-15',policy_version='PROJECT_SETUP_DRAFT_V1',reason='Workbook setup draft',
        source_references=[{'fingerprint':source['fingerprint'],'rate_key':rate_key}],
        lines=[{'component_code':'BASE','value_decimal':value,'currency':'IDR','unit':'MONTHLY'},
               {'component_code':'FIX_OT','value_decimal':'500000','currency':'IDR','unit':'MONTHLY'}]),key)


def config_payload(source,pid,revision,rate_key='07:SO',expected=0):
    settings=dict(effective_from='2026-06-16',effective_to='2026-07-15',pay_date='',tax_period='2026-07',bpjs_period='2026-07',
        rounding='UNRESOLVED',absence_method='UNRESOLVED',tax_method='UNRESOLVED',tax_rule_reference='',bpjs_rule_reference='',bpjs_programs=program_defaults())
    return dict(period='2026-07',expected_version=expected,source_fingerprint=source['fingerprint'],settings=settings,
        components=[{'code':c,'mode':'REFERENCE' if c=='WORKBOOK_TOTALS' else 'CANONICAL' if c in ('ACTUAL_OT','UNPAID_ABSENCE') else 'UNRESOLVED','reference':''} for c in sorted(OTHER_CODES)],
        rate_setup={'rate_key':rate_key,'position_id':pid,'compensation_revision_id':revision,
            'participation':[{'code':c['code'],'mode':'ACTIVE' if c['code'] in ('BASE','FIX_OT') else 'INACTIVE'} for c in source['rates'][0]['components']]},reason='Normal attendance period setup; source blanks remain null.')


def api(fixture,method='GET',body=None,key='',site=50300,period='2026-07'):
    application,actor,_,_=fixture
    with application.test_request_context(f'/api/payroll/setup/configuration?site_id={site}&period={period}',method=method,json=body,headers={'Idempotency-Key':key}):
        p.session['user']={'tenant_id':actor.tenant_id}
        return application.make_response(application.view_functions['payroll_project_configuration']())


def review_api(fixture,period='2026-07',site=50300):
    application,actor,_,_=fixture
    with application.test_request_context(f'/api/payroll/setup/review-drafts?period={period}&site_id={site}'):
        p.session['user']={'tenant_id':actor.tenant_id}
        return application.make_response(application.view_functions['payroll_setup_review_drafts']())


def policy_payload(expected=0):
    return dict(period='2026-07', expected_version=expected,
        payroll_calculation_scheme='PRORATED_ATTENDANCE',
        settings=dict(pay_date='',tax_period='2026-07',bpjs_period='2026-07',rounding='UNRESOLVED',
                      absence_method='UNRESOLVED',tax_method='UNRESOLVED',tax_rule_reference='',bpjs_rule_reference='',
                      bpjs_programs=program_defaults()),
        project_policy=dict(project_schedule_days='21',project_schedule_status='OBSERVED_PATTERN',
            corp_rate_formula='BASE_PLUS_FIX_OT_OVER_PROJECT_SCHEDULE',corp_rate_status='OBSERVED_PATTERN',
            daily_treatment='UNRESOLVED',daily_status='UNRESOLVED',
            external_overtime_treatment='UNRESOLVED',external_overtime_status='UNRESOLVED',
            source_reference='Synthetic workbook, Project Matrix row 4'),
        components=empty_policy_components(),reason='Review observed Project policy.')


def test_v8_policy_evidence_is_versioned_without_approval(configured_setup):
    fixture, _, conn, _, _, _ = configured_setup
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=50300 AND tenant_id=50100")
    conn.commit()
    payload = policy_payload()
    payload['project_policy']['daily_treatment'] = 'ATTENDANCE_DUTY_BASED'
    payload['project_policy']['evidence'] = {
        rule: {'classification': 'UNRESOLVED', 'reference': '', 'source_version': ''}
        for rule in ('project_schedule', 'corp_rate', 'daily', 'external_overtime')
    }
    payload['project_policy']['evidence']['daily'] = {
        'classification': 'DESIGN_DEFAULT', 'reference': '41_Engine_Master!ENG-07',
        'source_version': 'Payroll v8',
    }
    saved = policy_api(fixture, 'POST', payload, 'v8-evidence-save-001')
    assert saved.status_code == 200, saved.get_json()
    data = saved.get_json()['data']
    assert data['state'] == 'DRAFT' and data['can_calculate_payroll'] is False
    assert data['project_policy']['evidence']['daily']['classification'] == 'DESIGN_DEFAULT'
    loaded = policy_api(fixture).get_json()['data']
    assert loaded['project_policy']['evidence'] == data['project_policy']['evidence']
    assert conn.execute("SELECT state FROM payroll_setup_configuration_revisions WHERE id=?", (data['saved']['id'],)).fetchone()[0] == 'DRAFT'

    bad = deepcopy(payload)
    bad['expected_version'] = 1
    bad['project_policy']['evidence']['daily']['reference'] = ''
    rejected = policy_api(fixture, 'POST', bad, 'v8-evidence-save-002')
    assert rejected.status_code == 422
    assert rejected.get_json()['reason'] == 'SETUP_INVALID_POLICY_EVIDENCE'
    assert conn.execute('SELECT COUNT(*) FROM payroll_setup_configuration_revisions').fetchone()[0] == 1

    employee_default = policy_api(fixture, employee_id=50500).get_json()['data']
    assert employee_default['effective_scope'] == 'project'
    assert employee_default['project_policy']['evidence']['daily']['classification'] == 'DESIGN_DEFAULT'
    employee_payload = deepcopy(payload)
    employee_payload['expected_project_version'] = 1
    employee_payload['project_policy']['evidence']['daily']['reference'] = 'Employee contract review of v8 design'
    employee_saved = policy_api(fixture, 'POST', employee_payload, 'v8-employee-evidence-001', employee_id=50500)
    assert employee_saved.status_code == 200, employee_saved.get_json()
    employee_loaded = policy_api(fixture, employee_id=50500).get_json()['data']
    assert employee_loaded['effective_scope'] == 'employee'
    assert employee_loaded['project_policy']['evidence']['daily']['reference'] == 'Employee contract review of v8 design'
    assert loaded['project_policy']['evidence']['daily']['reference'] == '41_Engine_Master!ENG-07'


def policy_api(fixture,method='GET',body=None,key='',site=50300,employee_id=None,employee_ids=None):
    application,actor,_,_=fixture
    if employee_id is not None and body is not None and 'expected_project_version' not in body:
        body = {**body, 'expected_project_version': 0}
    if employee_ids is not None:
        scope = '&scope=employee'
        if body is not None and 'employee_ids' not in body:
            body = {**body, 'employee_ids': employee_ids}
    elif employee_id is not None:
        scope = '&scope=employee&employee_id='+str(employee_id)
    else:
        scope = '&scope=project'
    with application.test_request_context(f'/api/payroll/setup/policy?site_id={site}&period=2026-07{scope}',method=method,json=body,headers={'Idempotency-Key':key}):
        p.session['user']={'tenant_id':actor.tenant_id}
        return application.make_response(application.view_functions['payroll_project_policy']())


@pytest.mark.parametrize('scheme,start,end', [
    ('MONTH_END', '2026-07-01', '2026-07-31'),
    ('MID_MONTH', '2026-06-16', '2026-07-15'),
])
def test_policy_scopes_follow_site_cutoff_on_load_and_save(configured_setup, scheme, start, end):
    fixture, _, conn, *_ = configured_setup
    conn.execute("UPDATE sites SET payroll_cutoff_scheme=? WHERE id=50300", (scheme,))
    conn.commit()
    for employee_id in (None, 50500):
        loaded = policy_api(fixture, employee_id=employee_id)
        assert loaded.status_code == 200, loaded.get_json()
        settings = loaded.get_json()['data']['settings']
        assert (settings['effective_from'], settings['effective_to']) == (start, end)
        payload = policy_payload()
        if employee_id is not None:
            payload['expected_project_version'] = 1
        saved = policy_api(fixture, 'POST', payload,
                           f'cutoff-policy-{scheme}-{employee_id}', employee_id=employee_id)
        assert saved.status_code == 200, saved.get_json()
        settings = saved.get_json()['data']['saved']['settings']
        assert (settings['effective_from'], settings['effective_to']) == (start, end)
        assert policy_api(fixture, employee_id=employee_id).get_json()['data']['saved']['settings'] == settings


def test_month_end_employee_scope_excludes_prior_month_assignment(configured_setup):
    fixture, _, conn, *_ = configured_setup
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MONTH_END' WHERE id=50300")
    conn.execute("UPDATE assignments SET start_date='2026-06-01', end_date='2026-06-30', status='ENDED' WHERE employee_id=50500")
    conn.commit()
    response = policy_api(fixture, employee_id=50500)
    assert response.status_code == 403
    assert response.get_json()['reason'] == 'SETUP_EMPLOYEE_SCOPE_DENIED'


@pytest.mark.parametrize('method', ['GET', 'POST'])
def test_policy_api_reports_missing_live_storage_as_actionable_503(configured_setup, method):
    fixture, _source, conn, *_ = configured_setup
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=50300")
    conn.execute('DROP TABLE payroll_setup_configuration_rate_links')
    conn.execute('DROP TABLE payroll_setup_configuration_employee_links')
    conn.execute('DROP TABLE payroll_setup_configuration_revisions')
    conn.commit()

    response = policy_api(fixture, method=method, body=policy_payload() if method == 'POST' else None)
    assert response.status_code == 503
    assert response.get_json()['reason'] == 'SETUP_STORAGE_UNAVAILABLE'
    assert 'belum terpasang' in response.get_json()['message']


def test_project_policy_form_revision_is_independent_of_rate_source_and_preserves_links(configured_setup):
    fixture,source,conn,pid,_,_=configured_setup
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=50300 AND tenant_id=50100")
    conn.commit()
    initial=policy_payload()
    initial['payroll_calculation_scheme']='FULL_MONTHLY_DEDUCTION'
    initial['settings']['bpjs_programs'][0].update(employer_rate_percent='1.74',employee_rate_percent='0',
        wage_basis='EMPLOYEE_MEMBERSHIP_WAGE',minimum_base='0',cap_mode='NONE',risk_class='synthetic-risk',
        rule_reference='Synthetic applicable rule')
    initial['components'][0]['reference']='Synthetic Project period evidence'
    first=policy_api(fixture,'POST',initial,'policy-form-001')
    assert first.status_code==200,first.get_json()
    saved=first.get_json()['data']['saved']
    assert first.get_json()['data']['payroll_calculation_scheme']=='FULL_MONTHLY_DEDUCTION'
    assert conn.execute('SELECT payroll_calculation_scheme FROM sites WHERE id=50300').fetchone()[0]=='FULL_MONTHLY_DEDUCTION'
    assert saved['version_no']==1 and saved['state']=='DRAFT' and saved['rate_setups']==[]
    assert saved['settings']['project_policy']['corp_rate_status']=='OBSERVED_PATTERN'
    assert saved['settings']['bpjs_programs'][0]['employer_rate_percent']=='1.74'
    assert saved['components'][0]['reference']=='Synthetic Project period evidence'
    assert policy_api(fixture,'POST',initial,'policy-form-001').get_json()['data']['saved']['id']==saved['id']
    assert policy_api(fixture,'POST',policy_payload(),'policy-form-002').status_code==409
    rate=rate_draft(fixture,source,conn,pid)
    setup=SetupConfigurationService(conn,50100,50300,source)
    linked=setup.save(fixture[1].id,config_payload(source,pid,rate['revision_id'],expected=1),'policy-rate-001')
    assert linked['settings']['project_policy']==saved['settings']['project_policy']
    updated=policy_payload(expected=2)
    updated['settings']['bpjs_programs']=saved['settings']['bpjs_programs']
    updated['components']=saved['components']
    updated['project_policy']['project_schedule_status']='USER_CONFIRMED'
    revised=policy_api(fixture,'POST',updated,'policy-form-003')
    assert revised.status_code==200,revised.get_json()
    final=revised.get_json()['data']['saved']
    assert final['version_no']==3 and len(final['rate_setups'])==1
    assert conn.execute('SELECT COUNT(*) FROM payroll_setup_configuration_rate_links WHERE configuration_revision_id=?',(final['id'],)).fetchone()[0]==1
    assert policy_api(fixture).get_json()['data']['saved']['id']==final['id']
    assert not conn.execute('PRAGMA foreign_key_check').fetchall()


def test_policy_save_rejects_invalid_payroll_calculation_scheme(configured_setup):
    fixture, _, conn, *_ = configured_setup
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=50300")
    conn.commit()
    payload = policy_payload()
    payload['payroll_calculation_scheme'] = 'UNSUPPORTED_SCHEME'
    response = policy_api(fixture, 'POST', payload, 'invalid-calculation-scheme-001')
    assert response.status_code == 422
    assert response.get_json()['reason'] == 'PAYROLL_CALCULATION_SCHEME_INVALID'
    assert conn.execute('SELECT payroll_calculation_scheme FROM sites WHERE id=50300').fetchone()[0] == 'PRORATED_ATTENDANCE'
    assert conn.execute('SELECT COUNT(*) FROM payroll_setup_configuration_revisions').fetchone()[0] == 0


def test_employee_policy_scope_saves_immutable_independent_revisions_and_review(configured_setup):
    fixture,_,conn,_,_,other_site=configured_setup
    compensation_counts_before=tuple(conn.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
        for table in ('payroll_compensation_records','payroll_compensation_revisions'))
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id IN (50300,?)",(other_site,))
    conn.commit()

    initial=policy_api(fixture,employee_id=50500)
    assert initial.status_code==200,initial.get_json()
    assert initial.get_json()['data']['scope']=='employee'
    assert initial.get_json()['data']['employee']['id']==50500
    assert initial.get_json()['data']['saved'] is None

    first_payload=policy_payload()
    first_payload['payroll_calculation_scheme']='FULL_MONTHLY_DEDUCTION'
    first=policy_api(fixture,'POST',first_payload,'employee-policy-50500-v1',employee_id=50500)
    assert first.status_code==200,first.get_json()
    assert first.get_json()['data']['scope']=='employee'
    assert first.get_json()['data']['saved']['version_no']==1
    assert first.get_json()['data']['payroll_calculation_scheme']=='FULL_MONTHLY_DEDUCTION'
    assert conn.execute('SELECT payroll_calculation_scheme FROM sites WHERE id=50300').fetchone()[0]=='FULL_MONTHLY_DEDUCTION'
    assert first.get_json()['data']['saved']['settings']['project_policy']['project_schedule_days']=='21'
    assert conn.execute('SELECT COUNT(*) FROM payroll_setup_employee_policy_revisions').fetchone()[0]==1

    project=policy_api(fixture)
    other_employee=policy_api(fixture,employee_id=50501)
    assert project.get_json()['data']['payroll_calculation_scheme']=='FULL_MONTHLY_DEDUCTION'
    assert other_employee.get_json()['data']['payroll_calculation_scheme']=='FULL_MONTHLY_DEDUCTION'
    assert project.get_json()['data']['saved'] is None
    assert other_employee.get_json()['data']['saved'] is None
    assert policy_api(fixture,employee_id=50500).get_json()['data']['saved']['id']==first.get_json()['data']['saved']['id']

    second_payload=policy_payload(expected=1)
    second_payload['settings']['tax_method']='NET'
    second=policy_api(fixture,'POST',second_payload,'employee-policy-50500-v2',employee_id=50500)
    assert second.status_code==200,second.get_json()
    assert second.get_json()['data']['saved']['version_no']==2
    independent=policy_api(fixture,'POST',policy_payload(),'employee-policy-50501-v1',employee_id=50501)
    assert independent.status_code==200 and independent.get_json()['data']['saved']['version_no']==1

    assert policy_api(fixture,employee_id=50500).get_json()['data']['saved']['settings']['tax_method']=='NET'
    assert policy_api(fixture,employee_id=50501).get_json()['data']['saved']['settings']['tax_method']=='UNRESOLVED'
    review=review_api(fixture)
    assert review.status_code==200
    employees=[draft for draft in review.get_json()['data']['drafts'] if draft['scope']=='EMPLOYEE']
    by_id={draft['employee_id']:draft for draft in employees}
    assert set(by_id)=={50500,50501}
    assert by_id[50500]['version_no']==2
    assert by_id[50501]['employee_name']=='Second fixture employee'
    assert by_id[50501]['version_no']==1
    assert tuple(conn.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
        for table in ('payroll_compensation_records','payroll_compensation_revisions'))==compensation_counts_before

    with pytest.raises(sqlite3.IntegrityError,match='payroll_setup_history_immutable'):
        conn.execute("UPDATE payroll_setup_employee_policy_revisions SET reason='mutated' WHERE employee_id=50500")
    conn.rollback()
    denied=policy_api(fixture,employee_id=50500,site=other_site)
    assert denied.status_code==403


def test_bulk_employee_policy_scope_saves_revisions_and_resolves_ptkp(configured_setup):
    fixture, _, conn, _, _, _ = configured_setup
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=50300")
    conn.commit()

    payload = policy_payload()
    payload['settings']['tax_method'] = 'GROSS'
    payload['employee_ids'] = [50500, 50501]

    res = policy_api(fixture, 'POST', payload, 'bulk-policy-50500-50501-v1', employee_ids=[50500, 50501])
    assert res.status_code == 200, res.get_json()
    data = res.get_json()['data']
    assert data['bulk_saved_count'] == 2
    assert set(data['employee_ids']) == {50500, 50501}
    assert data['mode'] == 'bulk'

    revs = conn.execute("SELECT employee_id, version_no FROM payroll_setup_employee_policy_revisions WHERE tenant_id=50100 AND site_id=50300 AND period='2026-07'").fetchall()
    by_emp = {r[0]: r[1] for r in revs}
    assert set(by_emp) == {50500, 50501}
    assert by_emp[50500] == 1
    assert by_emp[50501] == 1

    review = review_api(fixture)
    assert review.status_code == 200
    emp_drafts = [d for d in review.get_json()['data']['drafts'] if d['scope'] == 'EMPLOYEE']
    assert len(emp_drafts) == 2


def test_bulk_employee_policy_rejects_empty_or_unscoped_employees(configured_setup):
    fixture, _, conn, _, _, other_site = configured_setup
    payload = policy_payload()

    res_empty = policy_api(fixture, 'POST', payload, 'bulk-empty-v1', employee_ids=[])
    assert res_empty.status_code == 422
    assert res_empty.get_json()['reason'] == 'SETUP_EMPLOYEES_REQUIRED'

    res_unscoped = policy_api(fixture, 'POST', payload, 'bulk-unscoped-v1', employee_ids=[99999])
    assert res_unscoped.status_code == 403
    assert res_unscoped.get_json()['reason'] == 'SETUP_EMPLOYEE_SCOPE_DENIED'


def test_employee_policy_uses_project_default_until_employee_override(configured_setup):
    fixture,_,conn,_,_,_=configured_setup
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=50300")
    conn.commit()
    project_v1=policy_payload()
    project_v1['settings']['tax_method']='GROSS'
    project_v1['components'][0]['reference']='Default Project evidence'
    assert policy_api(fixture,'POST',project_v1,'project-default-v1').status_code==200

    inherited=policy_api(fixture,employee_id=50500).get_json()['data']
    assert inherited['saved'] is None
    assert inherited['effective_scope']=='project'
    assert inherited['project_default_version']==1
    assert inherited['settings']['tax_method']=='GROSS'
    assert inherited['components'][0]['reference']=='Default Project evidence'

    stale=policy_payload()
    assert policy_api(fixture,'POST',stale,'employee-stale-default',employee_id=50500).status_code==409
    override=policy_payload()
    override['expected_project_version']=1
    override['settings']['tax_method']='NET'
    saved=policy_api(fixture,'POST',override,'employee-override-v1',employee_id=50500)
    assert saved.status_code==200,saved.get_json()
    assert saved.get_json()['data']['effective_scope']=='employee'
    assert policy_api(fixture).get_json()['data']['settings']['tax_method']=='GROSS'

    project_v2=policy_payload(expected=1)
    project_v2['settings']['tax_method']='GROSS_UP'
    assert policy_api(fixture,'POST',project_v2,'project-default-v2').status_code==200
    assert policy_api(fixture,employee_id=50500).get_json()['data']['settings']['tax_method']=='NET'
    other=policy_api(fixture,employee_id=50501).get_json()['data']
    assert other['saved'] is None and other['settings']['tax_method']=='GROSS_UP'
    assert other['project_default_version']==2


def test_employee_policy_storage_migration_is_explicit_and_actionable(configured_setup):
    fixture,_,conn,_,_,_=configured_setup
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=50300 AND tenant_id=50100")
    conn.execute('DROP TABLE payroll_setup_employee_policy_revisions')
    conn.commit()

    install_schema(conn)
    assert not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='payroll_setup_employee_policy_revisions'").fetchone()
    unavailable=policy_api(fixture,employee_id=50500)
    assert unavailable.status_code==503
    assert unavailable.get_json()['reason']=='SETUP_EMPLOYEE_POLICY_MIGRATION_REQUIRED'

    install_employee_policy_schema(conn)
    assert conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='payroll_setup_employee_policy_revisions'").fetchone()
    assert policy_api(fixture,employee_id=50500).status_code==200


def test_project_policy_rejects_unverified_confirmation_and_preserves_permissions(configured_setup,monkeypatch):
    fixture,_,conn,_,_,other_site=configured_setup
    assert policy_api(fixture).status_code==200
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=50300 AND tenant_id=50100")
    conn.commit()
    assert policy_api(fixture, site=other_site).status_code==200
    with monkeypatch.context() as denied:
        denied.setattr(p,'_tenant_user_has_permission',lambda actor,key:key=='view_payroll')
        assert policy_api(fixture,'POST',policy_payload(),'policy-permission-001').status_code==403
    payload=policy_payload()
    payload['project_policy']['corp_rate_status']='USER_CONFIRMED'
    payload['project_policy']['source_reference']=''
    assert policy_api(fixture,'POST',payload,'policy-invalid-001').status_code==422
    payload=policy_payload()
    payload['settings']['bpjs_programs'][0]['employer_rate_percent']='101'
    assert policy_api(fixture,'POST',payload,'policy-invalid-002').status_code==422
    assert conn.execute('SELECT COUNT(*) FROM payroll_setup_configuration_revisions').fetchone()[0]==0


def test_period_recommendations_are_scoped_and_saved_settings_take_precedence(configured_setup):
    fixture,source,conn,pid,_,_=configured_setup
    selected=api(fixture).get_json()['data']
    assert selected['defaults']['tax_method']=='GROSS' and selected['defaults']['rounding']=='HALF_UP_IDR'
    assert selected['recommendation_reference']==source['configuration_defaults']['recommendation_reference']
    other=api(fixture,period='2026-08').get_json()['data']
    assert other['defaults']['tax_method']=='UNRESOLVED' and other['defaults']['rounding']=='UNRESOLVED'
    assert other['defaults']['tax_rule_reference']=='' and other['recommendation_reference']==''
    revision=rate_draft(fixture,source,conn,pid)
    payload=config_payload(source,pid,revision['revision_id'])
    payload['settings'].update(tax_method='NET',rounding='UNRESOLVED')
    assert api(fixture,'POST',payload,'period-choice-001').status_code==200
    loaded=api(fixture).get_json()['data']
    assert loaded['saved']['settings']['tax_method']=='NET'
    assert loaded['saved']['settings']['rounding']=='UNRESOLVED'


def test_versioned_server_persistence_read_only_reload_and_no_operational_mutation(configured_setup):
    fixture,source,conn,pid,pid2,_=configured_setup
    before={t:list(conn.execute(f'SELECT * FROM {t}')) for t in ('payroll','payroll_employee_profiles','attendance_events','attendance_calculations','timesheets','overtime_period_locks')}
    draft=rate_draft(fixture,source,conn,pid)
    payload=config_payload(source,pid,draft['revision_id'])
    response=api(fixture,'POST',payload,'setup-save-key-001')
    assert response.status_code==200,response.get_json()
    saved=response.get_json()['data']['saved']
    assert saved['version_no']==1 and saved['state']=='DRAFT'
    assert saved['rate_setups'][0]['values'][0]['value']=='3500000'
    assert saved['rate_setups'][0]['compensation_status']=='DRAFT'
    changes=conn.total_changes
    loaded=api(fixture).get_json()['data']
    assert loaded['saved']==saved and loaded['production_authorized'] is False and loaded['can_calculate_real_gmi'] is False
    assert loaded['cohort']==[{'position_id':pid,'employee_count':1},{'position_id':pid2,'employee_count':1}]
    assert conn.total_changes==changes
    assert source['rates'][0]['components'][-1]['value'] is None
    assert 'value' not in json.loads(conn.execute('SELECT rate_setups_json FROM payroll_setup_configuration_revisions').fetchone()[0])[0]
    for t,rows in before.items(): assert list(conn.execute(f'SELECT * FROM {t}'))==rows
    assert not conn.execute('PRAGMA foreign_key_check').fetchall()
    assert conn.execute('PRAGMA integrity_check').fetchone()[0]=='ok'


def test_idempotency_stale_version_immutable_and_multiple_role_merge(configured_setup):
    fixture,source,conn,pid,pid2,_=configured_setup
    d=rate_draft(fixture,source,conn,pid)
    service=SetupConfigurationService(conn,50100,50300,source)
    payload=config_payload(source,pid,d['revision_id'])
    first=service.save(fixture[1].id,payload,'idempotency-config-001')
    assert service.save(fixture[1].id,payload,'idempotency-config-001')==first
    changed=deepcopy(payload);changed['reason']='different material'
    with pytest.raises(SetupConfigurationError,match='REQUEST_KEY_REUSED'):service.save(fixture[1].id,changed,'idempotency-config-001')
    with pytest.raises(SetupConfigurationError,match='STALE_VERSION'):service.save(fixture[1].id,payload,'stale-version-001')
    second_rate=rate_draft(fixture,source,conn,pid2,'configuration-rate-002','07:DANRU','4000000')
    second=service.save(fixture[1].id,config_payload(source,pid2,second_rate['revision_id'],'07:DANRU',1),'idempotency-config-002')
    assert second['version_no']==2 and len(second['rate_setups'])==2
    assert service.latest('2026-07')['id']==second['id']
    with pytest.raises(sqlite3.IntegrityError,match='immutable'):conn.execute("UPDATE payroll_setup_configuration_revisions SET reason='override'")
    conn.rollback()
    assert conn.execute('SELECT COUNT(*) FROM payroll_setup_configuration_revisions').fetchone()[0]==2


def test_unresolved_site_period_review_draft_is_empty_idempotent_and_non_operational(configured_setup):
    fixture,source,conn,_,_,other_site=configured_setup
    actor=fixture[1].id
    service=SetupConfigurationService(conn,50100,50300,source)
    before={t:list(conn.execute(f'SELECT * FROM {t}')) for t in ('payroll','payroll_employee_profiles','attendance_events','attendance_calculations','timesheets','overtime_period_locks')}
    created=service.create_unresolved_review_draft(actor,'2026-07','unresolved-review-001','Review period; policy values await owner verification.')
    assert created['version_no']==1 and created['state']=='DRAFT'
    assert created['settings']['effective_from']=='2026-06-16' and created['settings']['effective_to']=='2026-07-15'
    assert created['settings']['pay_date']=='' and created['settings']['rounding']=='UNRESOLVED'
    assert created['rate_setups']==[] and created['source_current'] is True
    assert service.create_unresolved_review_draft(actor,'2026-07','unresolved-review-001','Review period; policy values await owner verification.')==created
    assert conn.execute('SELECT COUNT(*) FROM payroll_setup_configuration_revisions').fetchone()[0]==1
    for table,rows in before.items(): assert list(conn.execute(f'SELECT * FROM {table}'))==rows
    assert not conn.execute('PRAGMA foreign_key_check').fetchall()
    assert conn.execute('PRAGMA integrity_check').fetchone()[0]=='ok'


def test_unresolved_site_period_review_draft_rejects_cross_tenant_actor_and_key_reuse(configured_setup):
    fixture,source,conn,_,_,_=configured_setup
    service=SetupConfigurationService(conn,50100,50300,source)
    with pytest.raises(SetupConfigurationError,match='ACTOR_SCOPE_DENIED'):
        service.create_unresolved_review_draft(999999,'2026-07','unresolved-review-002','review')
    service.create_unresolved_review_draft(fixture[1].id,'2026-07','unresolved-review-003','review')
    with pytest.raises(SetupConfigurationError,match='REQUEST_KEY_REUSED'):
        service.create_unresolved_review_draft(fixture[1].id,'2026-07','unresolved-review-003','different reason')
    assert conn.execute('SELECT COUNT(*) FROM payroll_setup_configuration_revisions').fetchone()[0]==1


def test_review_draft_projection_is_read_only_sanitized_and_tenant_scoped(configured_setup):
    fixture,source,conn,_,_,other_site=configured_setup
    actor=fixture[1].id
    SetupConfigurationService(conn,50100,50300,source).create_unresolved_review_draft(
        actor,'2026-07','review-projection-001','Owner review pending.')
    before=conn.total_changes
    rows=SetupConfigurationService.list_review_drafts(conn,50100,'2026-07')
    assert len(rows)==1
    row=rows[0]
    assert row['site_id']==50300 and row['site_name']
    assert SetupConfigurationService.list_review_drafts(conn,50100,'2026-07',site_id=other_site)==[]
    assert row['effective_from']=='2026-06-16' and row['effective_to']=='2026-07-15'
    assert row['state']=='DRAFT' and row['component_counts']=={'unresolved':17,'canonical':2,'reference':1}
    assert row['rate_setup_count']==0 and row['employee_link_count']==0
    assert all(program['status']=='OPEN' for program in row['bpjs_programs'])
    assert 'source_fingerprint' not in row and 'values' not in row
    assert SetupConfigurationService.list_review_drafts(conn,999999,'2026-07')==[]
    assert conn.total_changes==before


def test_review_draft_api_is_read_only_guarded_and_lists_saved_policy(configured_setup,monkeypatch):
    fixture,source,conn,_,_,other_site=configured_setup
    SetupConfigurationService(conn,50100,50300,source).create_unresolved_review_draft(
        fixture[1].id,'2026-07','review-api-001','Owner review pending.')
    before=conn.total_changes
    response=review_api(fixture)
    assert response.status_code==200,response.get_json()
    assert response.headers['Cache-Control']=='no-store'
    assert response.get_json()['data']['drafts'][0]['site_id']==50300
    assert response.get_json()['data']['site_id']==50300
    assert conn.total_changes==before
    other_site_response=review_api(fixture,site=other_site)
    assert other_site_response.status_code==200 and other_site_response.get_json()['data']['drafts']==[]
    assert review_api(fixture,'2026-13').status_code==422
    monkeypatch.setattr(p,'_tenant_user_has_permission',lambda actor,key:False)
    assert review_api(fixture).status_code==403


@pytest.mark.parametrize('issue',['foreign-position','foreign-revision','source','missing-component','disable-tax','disable-overtime','unknown-setting','effective-date','rate-participation','actor','rate-negative','bpjs-percent','bpjs-cap','bpjs-duplicate','bpjs-float'])
def test_scope_and_configuration_guards_reject_without_partial_config(configured_setup,issue):
    fixture,source,conn,pid,_,_=configured_setup
    draft=rate_draft(fixture,source,conn,pid,value='-1' if issue=='rate-negative' else '3500000')
    payload=config_payload(source,pid,draft['revision_id']);actor=fixture[1].id
    if issue=='foreign-position':payload['rate_setup']['position_id']=999999
    if issue=='foreign-revision':payload['rate_setup']['compensation_revision_id']=999999
    if issue=='source':payload['source_fingerprint']='stale-workbook'
    if issue=='missing-component':payload['components'].pop()
    if issue in ('disable-tax','disable-overtime'):
        next(r for r in payload['components'] if r['code']==('PPH21' if issue=='disable-tax' else 'ACTUAL_OT'))['mode']='INACTIVE'
    if issue=='unknown-setting':payload['settings']['final_net_pay']='1'
    if issue=='effective-date':payload['settings']['effective_from']='2026-06-15'
    if issue=='rate-participation':payload['rate_setup']['participation'][0]['mode']='INACTIVE'
    if issue=='actor':actor=999999
    if issue=='bpjs-percent':payload['settings']['bpjs_programs'][0]['employer_rate_percent']='101'
    if issue=='bpjs-cap':payload['settings']['bpjs_programs'][0]['cap_mode']='AMOUNT'
    if issue=='bpjs-duplicate':payload['settings']['bpjs_programs'][1]['program']='JKK'
    if issue=='bpjs-float':payload['settings']['bpjs_programs'][0]['employer_rate_percent']=1.74
    result=api(fixture,'POST',payload,'invalid-'+issue) if issue!='actor' else None
    if result:assert result.status_code in (403,404,409,422),result.get_json()
    else:
        with pytest.raises(SetupConfigurationError):SetupConfigurationService(conn,50100,50300,source).save(actor,payload,'invalid-actor-001')
    assert conn.execute('SELECT COUNT(*) FROM payroll_setup_configuration_revisions').fetchone()[0]==0


def test_bpjs_rule_parameters_preserve_zero_unresolved_and_source_change(configured_setup):
    fixture,source,conn,pid,_,_=configured_setup
    draft=rate_draft(fixture,source,conn,pid)
    payload=config_payload(source,pid,draft['revision_id'])
    program=payload['settings']['bpjs_programs'][0]
    program.update(employer_rate_percent='1.74',employee_rate_percent='0',wage_basis='EMPLOYEE_MEMBERSHIP_WAGE',minimum_base='0',cap_mode='NONE',risk_class='fixture-only-risk',rule_reference='disposable-reference')
    service=SetupConfigurationService(conn,50100,50300,source)
    saved=service.save(fixture[1].id,payload,'parameters-save-001')
    assert saved['settings']['bpjs_programs'][0]==program
    assert saved['settings']['bpjs_programs'][1]['employer_rate_percent']==''
    changed=deepcopy(source);changed['fingerprint']='new-fingerprint'
    read=SetupConfigurationService(conn,50100,50300,changed).contract('2026-07')
    assert read['saved']['source_current'] is False
    assert read['saved']['rate_setups'][0]['source_current'] is False
    assert read['production_authorized'] is False


def test_configuration_transaction_failure_rolls_back_revision_and_links(configured_setup):
    fixture,source,conn,pid,_,_=configured_setup
    draft=rate_draft(fixture,source,conn,pid)
    conn.execute("CREATE TRIGGER fixture_reject_setup BEFORE INSERT ON payroll_setup_configuration_rate_links BEGIN SELECT RAISE(ABORT,'fixture transaction failure'); END;")
    conn.commit()
    with pytest.raises(sqlite3.IntegrityError,match='fixture transaction failure'):
        SetupConfigurationService(conn,50100,50300,source).save(fixture[1].id,config_payload(source,pid,draft['revision_id']),'rollback-config-001')
    assert conn.execute('SELECT COUNT(*) FROM payroll_setup_configuration_revisions').fetchone()[0]==0
    assert conn.execute('SELECT COUNT(*) FROM payroll_setup_configuration_rate_links').fetchone()[0]==0
    assert conn.execute('SELECT status FROM payroll_compensation_revisions WHERE id=?',(draft['revision_id'],)).fetchone()[0]=='DRAFT'


def test_permission_feature_unprepared_scope_and_missing_storage_fail_closed(pmr_setup,monkeypatch):
    fixture,_,_,other=pmr_setup
    response=api(fixture)
    assert response.status_code==200 and response.get_json()['data']['storage_available'] is False
    assert response.get_json()['data']['can_save'] is False
    fixture[0].config['PAYROLL_COMPENSATION_ENABLED']='1'
    missing = api(fixture,'POST',{},'missing-schema-key')
    assert missing.status_code == 503
    assert missing.get_json()['reason'] == 'SETUP_MIGRATION_REQUIRED'
    assert api(fixture,site=other).status_code==409
    assert api(fixture,period='2026-13').status_code==422
    monkeypatch.setattr(p,'_tenant_user_has_permission',lambda actor,key:key=='view_payroll')
    assert api(fixture,'POST',{},'permission-key-001').status_code==403


def test_bulk_profile_save_preserves_personal_fields_and_pph21_cumulative(configured_setup):
    fixture, source, conn, _, _, _ = configured_setup
    application, actor, _, _ = fixture
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=50300 AND tenant_id=50100")
    conn.commit()
    p._upsert_payroll_profile_for_employee(
        'stage5@test.local',
        salary_base=4200000,
        allowances={'jabatan': 100000, 'transport': 150000},
        deductions={'pinjaman_kasbon': 250000},
        tax_status='K/2',
        potongan_telat_rate=10000,
        potongan_absen_rate=50000,
        overtime_rate=20000,
        thr_base_multiplier=1.0,
    )
    with application.test_request_context('/api/payroll/profile/bulk?site_id=50300', method='POST', json={
        'employee_ids': [50500, 50501],
        'salary_base': 5100000,
        'potongan_telat_rate': 15000,
        'potongan_absen_rate': 75000,
        'overtime_rate': 30000,
        'thr_base_multiplier': 1.25,
        'allowances': {'jabatan': 300000, 'shift_allowance': 200000, 'fix_ot': 400000},
    }):
        p.session['user'] = {'tenant_id': actor.tenant_id}
        res = application.make_response(application.view_functions['payroll_profile_bulk']())
    assert res.status_code == 200, res.get_json()
    body = res.get_json()['data']
    assert body['saved_count'] == 2
    saved_50500_profile = p._get_payroll_profile_for_employee('stage5@test.local')
    assert float(saved_50500_profile['salary_base']) == 5100000.0
    assert saved_50500_profile['tax_status'] == 'K2'
    assert saved_50500_profile['deductions']['pinjaman_kasbon'] == 250000
    assert saved_50500_profile['allowances']['jabatan'] == 300000
    assert saved_50500_profile['allowances']['transport'] == 150000

    # Verify save_bulk_employee_policy_draft preserves PPh21 cumulative personal fields
    from services.payroll_pph21 import defaults as pph21_defaults
    from services.payroll_setup_configuration import install_employee_policy_schema
    install_employee_policy_schema(conn)
    svc = SetupConfigurationService(conn, 50100, 50300, source)
    proj_payload = policy_payload()
    svc.save_policy_draft(actor.id, proj_payload, 'proj-baseline-001')

    personal_tax = pph21_defaults()
    personal_tax.update({
        'employer_reference': 'PT_PUSAT',
        'ptkp': 'K/2',
        'ytd_gross': '45000000',
        'ytd_tax': '1200000',
        'same_month_gross': '5000000',
        'ytd_reference': 'BUPOT-001',
    })
    emp_payload = policy_payload()
    emp_payload['expected_project_version'] = 1
    emp_payload['settings']['pph21_policy'] = personal_tax
    svc.save_policy_draft(actor.id, emp_payload, 'emp-personal-001', employee_id=50500)

    bulk_tax = pph21_defaults()
    bulk_tax.update({
        'employer_reference': 'PT_CABANG',
        'ptkp': 'AUTO',
        'ytd_gross': '0',
        'ytd_tax': '0',
        'same_month_gross': '0',
        'ytd_reference': '',
    })
    bulk_payload = policy_payload()
    bulk_payload['expected_project_version'] = 1
    bulk_payload['settings']['pph21_policy'] = bulk_tax
    saved_count = svc.save_bulk_employee_policy_draft(
        actor.id, bulk_payload, 'bulk-pph21-preserve-001', [50500, 50501],
    )
    assert saved_count == 2
    saved_50500 = svc.latest_employee_policy('2026-07', 50500)['settings']['pph21_policy']
    assert saved_50500['employer_reference'] == 'PT_CABANG'
    assert saved_50500['ytd_gross'] == '45000000'
    assert saved_50500['ytd_tax'] == '1200000'
    assert saved_50500['same_month_gross'] == '5000000'
    assert saved_50500['ytd_reference'] == 'BUPOT-001'
