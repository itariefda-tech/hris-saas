"""Configuration, Compensation linkage and migration checks on disposable SQLite."""
from copy import deepcopy
import json
import sqlite3
import pytest
import app as p
from services.approval_routing import ensure_schema
from services.payroll_compensation import CompensationService, install_schema as install_compensation
from services.payroll_setup_configuration import SetupConfigurationService, SetupConfigurationError, install_schema, OTHER_CODES, program_defaults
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
    conn=p._db_connect();ensure_schema(conn);conn.commit();install_compensation(conn);install_schema(conn);install_schema(conn)
    pid=conn.execute("INSERT INTO positions(tenant_id,name,status,created_at) VALUES (50100,'Security Officer','ACTIVE',?)",(p._now_ts(),)).lastrowid
    pid2=conn.execute("INSERT INTO positions(tenant_id,name,status,created_at) VALUES (50100,'DANRU','ACTIVE',?)",(p._now_ts(),)).lastrowid
    conn.execute('UPDATE assignments SET position_id=? WHERE employee_id=50500 AND tenant_id=50100',(pid,))
    original=dict(conn.execute('SELECT * FROM employees WHERE id=50500').fetchone())
    original.update(id=50501,nik='employee-fixture-50501',email='employee50501@test.local',employee_number='FIX-50501',name='Second fixture employee',no_hp='085050100001')
    conn.execute('INSERT INTO employees ('+','.join(original)+') VALUES ('+','.join('?' for _ in original)+')',list(original.values()))
    assignment=dict(conn.execute('SELECT * FROM assignments WHERE employee_id=50500').fetchone())
    account=dict(conn.execute('SELECT * FROM users WHERE id=?',(assignment['employee_user_id'],)).fetchone())
    account.update(id=59901,email='employee50501@test.local',name='Second fixture employee')
    conn.execute('INSERT INTO users ('+','.join(account)+') VALUES ('+','.join('?' for _ in account)+')',list(account.values()))
    assignment.update(id=conn.execute('SELECT MAX(id)+1 FROM assignments').fetchone()[0],employee_id=50501,employee_user_id=59901,position_id=pid2)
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
    assert api(fixture,'POST',{},'missing-schema-key').status_code==409
    assert api(fixture,site=other).status_code==409
    assert api(fixture,period='2026-13').status_code==422
    monkeypatch.setattr(p,'_tenant_user_has_permission',lambda actor,key:key=='view_payroll')
    assert api(fixture,'POST',{},'permission-key-001').status_code==403
