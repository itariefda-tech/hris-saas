"""Official BPJS rules and scoped persistence on disposable fixtures only."""
from copy import deepcopy
import json
import pytest
import app as p
from payroll_engine import run_payroll_engine
from services.payroll_bpjs import defaults, calculate, rules, normalize, contract, BpjsError, resolve_for_payroll, PROGRAMS
from tests.test_payroll_setup import payroll, pmr_setup  # noqa: F401
from tests.test_payroll_setup_configuration import configured_setup, policy_payload, policy_api, review_api


def policy(employee=False, wage='15000000'):
    result = defaults()
    result.update(minimum_wage='5000000', minimum_wage_region='Wilayah fixture',
                  minimum_wage_reference='Keputusan fixture 2026', company_registration_number='NPP-FIXTURE', jkk_risk='LOW')
    if employee:
        result.update(health_wage=wage, tk_wage=wage, participation={program:'ACTIVE' for program in PROGRAMS})
    return result


def seed_finance(conn):
    p._ensure_employee_core7_phase7_schema(conn)
    conn.execute('''INSERT INTO employee_payroll_finance_profiles
        (employee_id,bpjs_health_number,bpjs_employment_number,bpjs_health_status,bpjs_employment_status,created_at)
        VALUES (50500,'9999999999999','99999999999','ACTIVE','ACTIVE',?)''', (p._now_ts(),))
    conn.commit()


def save_official(fixture, *, employee=False, value=None, expected=0, project_version=0):
    payload = policy_payload(expected)
    payload['settings']['bpjs_policy'] = value or policy(employee)
    if employee:
        payload['expected_project_version'] = project_version
    return policy_api(fixture, 'POST', payload, f'official-{employee}-{expected}-{project_version}',
                      employee_id=50500 if employee else None)


@pytest.mark.parametrize('period,cap,total', [('2026-01','10547400',525474),('2026-02','10547400',525474),
    ('2026-03','11086300',530863),('2026-12','11086300',530863)])
def test_official_rates_and_effective_jp_cap(period,cap,total):
    result = calculate(policy(True),period)
    assert next(row for row in result['programs'] if row['program']=='JP')['base']==cap
    assert result['employee_total']==total
    if period>='2026-03': assert result['company_total']==1382726
    assert result['items']['employee']['kesehatan']==120000
    assert result['items']['company']['jht']==555000
    assert result['jkp_additional_employee_amount']=='0'


@pytest.mark.parametrize('wage,expected', [('4000000',50000),('5000000',50000),('12000000',120000),('15000000',120000)])
def test_jkn_floor_and_cap(wage,expected):
    result=calculate(policy(True,wage),'2026-07')
    assert result['items']['employee']['kesehatan']==expected
    assert result['items']['employee']['jht']==float(wage)*.02


def test_fractional_reported_wage_keeps_exact_program_amounts():
    result=calculate(policy(True,'5010377.25'),'2026-07')
    jht=next(row for row in result['programs'] if row['program']=='JHT')
    assert jht['employee_amount']=='100207.545'
    assert jht['employer_amount']=='185383.95825'
    assert result['employee_total']==200415.09


@pytest.mark.parametrize('risk,expected', [('VERY_LOW',36000),('LOW',81000),('MEDIUM',133500),('HIGH',190500),('VERY_HIGH',261000)])
def test_jkk_risk_classes(risk,expected):
    value=policy(True);value['jkk_risk']=risk
    assert calculate(value,'2026-07')['items']['company']['jkk']==expected


def test_additional_family_requires_consent_and_adds_only_employee_share():
    value=policy(True); value['health_extra_dependents']='2'
    with pytest.raises(BpjsError,match='surat kuasa'): normalize(value,employee=True)
    value['health_family_consent']='Kuasa fixture-2026'
    result=calculate(value,'2026-07')
    assert result['employee_total']==770863
    assert result['company_total']==1382726
    assert result['items']['employee']['kesehatan_keluarga']==240000


@pytest.mark.parametrize('change', ['rate','negative','nan','risk','program','state','project-wage','family'])
def test_tampered_or_invalid_setup_is_rejected(change):
    value=policy(True)
    if change=='rate':value['employee_rate']='0.5'
    if change=='negative':value['tk_wage']='-1'
    if change=='nan':value['health_wage']='NaN'
    if change=='risk':value['jkk_risk']='0.24'
    if change=='program':value['participation']['OTHER']='ACTIVE'
    if change=='state':value['participation']['HEALTH']='IGNORED'
    if change=='family':value['health_extra_dependents']='-1'
    with pytest.raises(BpjsError): normalize(value,employee=change!='project-wage')


def test_unsupported_period_and_unresolved_participation_fail_closed():
    with pytest.raises(BpjsError): rules('2027-01')
    with pytest.raises(BpjsError): calculate(defaults(),'2026-07')
    value=policy(True);value['participation']['JP']='INACTIVE'
    with pytest.raises(BpjsError,match='alasan'): calculate(value,'2026-07')
    value['nonparticipation_reason']='Fixture pengecualian JP'
    assert calculate(value,'2026-07')['items']['employee']['jp']==0


def test_official_calculation_ignores_attendance_and_legacy_rates():
    official=calculate(policy(True),'2026-07')
    result=run_payroll_engine({'email':'fixture@test.local'},{'working_days':20,'attendance_days':10},
        {'salary_base':15000000,'payroll_mode':'advanced','official_bpjs':official,
         'bpjs_rates':{'employee':{'kesehatan':.005}},'bpjs_caps':{'jp':1}})
    assert result['breakdown']['basic_salary']['gross_salary']==7500000
    assert result['breakdown']['bpjs']['employee_total']==530863
    assert result['breakdown']['bpjs']['programs'][3]['base']=='15000000'
    assert result['total_gaji']==6969137  # Employer contribution never reduces Employee pay.


def test_project_defaults_employee_snapshot_and_canonical_finance(configured_setup):
    fixture,_,conn,_,_,_=configured_setup
    seed_finance(conn)
    project=save_official(fixture)
    assert project.status_code==200,project.get_json()
    inherited=policy_api(fixture,employee_id=50500).get_json()['data']
    assert inherited['bpjs']['policy']['jkk_risk']=='LOW'
    assert inherited['bpjs']['policy']['tk_wage']==''
    assert inherited['bpjs']['ready'] is False
    employee=save_official(fixture,employee=True,project_version=1)
    assert employee.status_code==200,employee.get_json()
    bpjs=employee.get_json()['data']['bpjs']
    assert bpjs['ready'] is True
    assert bpjs['calculation']['employee_total']==530863
    assert bpjs['membership']['bpjs_health_number']=='••••9999'
    assert '9999999999999' not in json.dumps(employee.get_json())
    resolved=resolve_for_payroll(conn,50100,50300,50500,'2026-07')
    assert resolved['configuration_revision_id']==employee.get_json()['data']['saved']['id']
    assert resolved['policy_snapshot']['tk_wage']=='15000000'
    updated=policy();updated['jkk_risk']='HIGH'
    assert save_official(fixture,value=updated,expected=1).status_code==200
    assert resolve_for_payroll(conn,50100,50300,50500,'2026-07')['policy_snapshot']['jkk_risk']=='LOW'
    drafts=review_api(fixture).get_json()['data']['drafts']
    assert next(row for row in drafts if row['scope']=='EMPLOYEE')['bpjs_official']['ready'] is True
    conn.execute("UPDATE employee_payroll_finance_profiles SET bpjs_health_status='INACTIVE' WHERE employee_id=50500")
    conn.commit()
    with pytest.raises(BpjsError,match='Employee Finance'): resolve_for_payroll(conn,50100,50300,50500,'2026-07')


def test_missing_setup_and_foreign_scope_cannot_resolve(configured_setup):
    _,_,conn,_,_,other=configured_setup
    assert resolve_for_payroll(conn,50100,50300,50500,'2026-07') is None
    with pytest.raises(BpjsError):resolve_for_payroll(conn,50100,50300,50500,'2026-07',required=True)
    with pytest.raises(ValueError):resolve_for_payroll(conn,50100,other,50500,'2026-07')
    with pytest.raises(ValueError):resolve_for_payroll(conn,50999,50300,50500,'2026-07')


def test_new_api_policy_ignores_legacy_workbook_rates_and_checks_scope(configured_setup,monkeypatch,tmp_path):
    fixture,_,conn,_,_,_=configured_setup
    fixture[0].config['PAYROLL_SETUP_SOURCE_DIR']=str(tmp_path/'no-workbook-source')
    seed_finance(conn)
    payload=policy_payload();payload['settings']['bpjs_policy']=policy(True)
    payload['expected_project_version']=0
    payload['settings']['bpjs_programs'][2]['employee_rate_percent']='99'
    result=policy_api(fixture,'POST',payload,'official-ignore-legacy',employee_id=50500)
    assert result.status_code==200,result.get_json()
    assert result.get_json()['data']['bpjs']['calculation']['items']['employee']['jht']==300000
    before=conn.execute('SELECT COUNT(*) FROM payroll_setup_employee_policy_revisions').fetchone()[0]
    invalid=deepcopy(payload);invalid['settings']['bpjs_policy']['employee_rate']='0.5';invalid['expected_version']=1
    assert policy_api(fixture,'POST',invalid,'official-invalid-rate',employee_id=50500).status_code==422
    assert conn.execute('SELECT COUNT(*) FROM payroll_setup_employee_policy_revisions').fetchone()[0]==before
    monkeypatch.setattr(p,'_tenant_user_has_permission',lambda actor,key:key=='view_payroll')
    assert policy_api(fixture,'POST',payload,'official-view-only',employee_id=50500).status_code==403


def test_active_finance_requires_official_setup_even_when_legacy_flag_is_off(configured_setup):
    _,_,conn,_,_,_=configured_setup
    seed_finance(conn)
    with pytest.raises(BpjsError,match='Simpan setup BPJS'):
        resolve_for_payroll(conn,50100,50300,50500,'2026-07',required=False)
    with pytest.raises(BpjsError,match='Pilih satu Project'):
        p._create_payroll_record('stage5@test.local','2026-07',15000000,actor=configured_setup[0][1])


def test_profile_save_preserves_absent_bpjs_and_compensation_fields(configured_setup):
    from tests.test_payroll_batch1_safety import call
    fixture,_,_,_,_,_=configured_setup
    application,actor,_,_=fixture
    p._upsert_payroll_profile_for_employee('stage5@test.local',bpjs_enabled=True,
        bpjs_kesehatan_enabled=True,bpjs_tk_enabled=True,allowances={'tetap':700000})
    status,result=call(application,actor,'payroll_profile','POST',
        {'employee_email':'stage5@test.local','salary_base':6000000})
    assert status==200,result
    saved=p._get_payroll_profile_for_employee('stage5@test.local')
    assert saved['bpjs_enabled'] and saved['bpjs_kesehatan_enabled'] and saved['bpjs_tk_enabled']
    assert saved['allowances']['tetap']==700000


def test_generate_persists_official_bpjs_snapshot_and_blocks_missing_setup(configured_setup,monkeypatch):
    from tests.test_payroll_source_ds5 import _day_cycle
    monkeypatch.setattr(p,'_resolve_pay_cycle',lambda *a,**k: {**_day_cycle(),'site_id':50300})
    fixture,_,conn,_,_,_=configured_setup
    actor=fixture[1]
    p._upsert_payroll_profile_for_employee('stage5@test.local',salary_base=15000000,bpjs_enabled=True)
    before=conn.execute('SELECT bpjs_json FROM payroll WHERE id=?',(fixture[2],)).fetchone()[0]
    with pytest.raises(BpjsError,match='Simpan setup BPJS'):
        p._create_payroll_record('stage5@test.local','2026-07',15000000,actor=actor)
    assert conn.execute('SELECT bpjs_json FROM payroll WHERE id=?',(fixture[2],)).fetchone()[0]==before
    seed_finance(conn)
    saved=save_official(fixture,employee=True)
    assert saved.status_code==200,saved.get_json()
    payroll_id=p._create_payroll_record('stage5@test.local','2026-07',15000000,actor=actor,
        advanced_config={'official_bpjs':{'employee_total':0},'bpjs_rates':{'employee':{'kesehatan':0}}})
    result=p._get_payroll_by_id(payroll_id)
    assert result['breakdown']['bpjs']['employee_total']==530863
    assert result['breakdown']['bpjs']['company_total']==1382726
    assert result['breakdown']['bpjs']['configuration_revision_id']==saved.get_json()['data']['saved']['id']
    snapshot=json.loads(conn.execute('SELECT bpjs_json FROM payroll WHERE id=?',(payroll_id,)).fetchone()[0])
    assert snapshot['policy_snapshot']['health_wage']=='15000000'
    assert snapshot['membership_snapshot']['bpjs_health_status']=='ACTIVE'
    assert snapshot['membership_snapshot']['bpjs_health_number']=='••••9999'
    assert snapshot['rule_version']=='ID_BPJS_PPU_2026_V1'
    inputs=result['breakdown']['calculation_inputs']['config']
    assert inputs['bpjs_rates']==inputs['bpjs_caps']=={}
    assert inputs['bpjs_kesehatan_enabled'] and inputs['bpjs_tk_enabled']
    assert result['official_calculation_source']=='approved_timesheet_and_overtime'
    p._upsert_payroll_profile_for_employee('stage5@test.local',bpjs_enabled=False)
    regenerated=p._create_payroll_record('stage5@test.local','2026-07',15000000,actor=actor)
    assert p._get_payroll_by_id(regenerated)['breakdown']['bpjs']['employee_total']==530863


def test_indonesian_provincial_minimum_wages_and_endpoint(configured_setup):
    from services.payroll_bpjs import indonesian_provincial_minimum_wages
    wages = indonesian_provincial_minimum_wages()
    assert len(wages) == 38
    sulut = next(item for item in wages if item['code'] == 'SULAWESI_UTARA')
    assert sulut['name'] == 'SULAWESI UTARA'
    assert sulut['ump'] == '4002630'
    assert 'Bitung' in sulut['reference']

    dki = next(item for item in wages if item['code'] == 'DKI_JAKARTA')
    assert dki['ump'] == '5729876'

    fixture, _, _, _, _, _ = configured_setup
    application, actor, _, _ = fixture
    with application.test_request_context('/api/payroll/reference/minimum-wages', method='GET'):
        p.session['user'] = {'tenant_id': actor.tenant_id, 'role': actor.role, 'email': actor.email, 'id': actor.id}
        resp = application.make_response(application.view_functions['payroll_reference_minimum_wages']())
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['status'] == 'success'
        assert len(data['data']) == 38


def test_project_coverage_2_programs_jkk_jkm(configured_setup):
    """Project only covers 2 BPJS TK programs: JKK & JKM. JHT & JP are toggled off."""
    fixture, _, conn, _, _, _ = configured_setup
    seed_finance(conn)

    proj_policy = policy(employee=False)
    proj_policy['participation'] = {
        'HEALTH': 'ACTIVE',
        'JKK': 'ACTIVE',
        'JKM': 'ACTIVE',
        'JHT': 'INACTIVE',
        'JP': 'INACTIVE'
    }
    proj_res = save_official(fixture, value=proj_policy, expected=0)
    assert proj_res.status_code == 200, proj_res.get_json()
    proj_bpjs = proj_res.get_json()['data']['bpjs']
    assert proj_bpjs['ready'] is True
    assert proj_bpjs['project_coverage'] is not None

    # Employee inherits coverage
    emp_policy = policy(employee=True)
    emp_policy['participation'] = {
        'HEALTH': 'ACTIVE',
        'JKK': 'ACTIVE',
        'JKM': 'ACTIVE',
        'JHT': 'INACTIVE',
        'JP': 'INACTIVE'
    }
    emp_res = save_official(fixture, employee=True, value=emp_policy, project_version=1)
    assert emp_res.status_code == 200, emp_res.get_json()
    calc = emp_res.get_json()['data']['bpjs']['calculation']

    # TK deduction for employee is 0 because JHT and JP are inactive!
    assert calc['items']['employee']['jkk'] == 0
    assert calc['items']['employee']['jkm'] == 0
    assert calc['items']['employee']['jht'] == 0
    assert calc['items']['employee']['jp'] == 0
    assert calc['employee_total'] == 120000  # Only Health (1% of 12M cap)

    # Employer pays Health + JKK + JKM, 0 for JHT and JP
    assert calc['items']['company']['jkk'] == 81000   # 0.54% of 15M
    assert calc['items']['company']['jkm'] == 45000   # 0.3% of 15M
    assert calc['items']['company']['jht'] == 0
    assert calc['items']['company']['jp'] == 0
    assert calc['company_total'] == 480000 + 81000 + 45000  # Health 4% + JKK + JKM = 606000

    # resolve_for_payroll produces identical exact amounts
    resolved = resolve_for_payroll(conn, 50100, 50300, 50500, '2026-07')
    assert resolved['employee_total'] == 120000
    assert resolved['company_total'] == 606000


def test_project_coverage_3_programs_jkk_jkm_jht(configured_setup):
    """Project covers 3 BPJS TK programs: JKK, JKM, & JHT. JP is toggled off."""
    fixture, _, conn, _, _, _ = configured_setup
    seed_finance(conn)

    proj_policy = policy(employee=False)
    proj_policy['participation'] = {
        'HEALTH': 'ACTIVE',
        'JKK': 'ACTIVE',
        'JKM': 'ACTIVE',
        'JHT': 'ACTIVE',
        'JP': 'INACTIVE'
    }
    proj_res = save_official(fixture, value=proj_policy, expected=0)
    assert proj_res.status_code == 200, proj_res.get_json()

    emp_policy = policy(employee=True)
    emp_policy['participation'] = {
        'HEALTH': 'ACTIVE',
        'JKK': 'ACTIVE',
        'JKM': 'ACTIVE',
        'JHT': 'ACTIVE',
        'JP': 'INACTIVE'
    }
    emp_res = save_official(fixture, employee=True, value=emp_policy, project_version=1)
    assert emp_res.status_code == 200, emp_res.get_json()
    calc = emp_res.get_json()['data']['bpjs']['calculation']

    # JHT is active, JP is inactive
    assert calc['items']['employee']['jht'] == 300000  # 2% of 15M
    assert calc['items']['employee']['jp'] == 0
    assert calc['items']['company']['jht'] == 555000   # 3.7% of 15M
    assert calc['items']['company']['jp'] == 0
    assert calc['employee_total'] == 120000 + 300000   # Health + JHT = 420000
    assert calc['company_total'] == 480000 + 81000 + 45000 + 555000  # 1161000


def test_project_coverage_overrides_older_employee_snapshot_in_payroll_generation(configured_setup):
    """If project policy toggles off JHT & JP, resolve_for_payroll enforces project exclusion."""
    fixture, _, conn, _, _, _ = configured_setup
    seed_finance(conn)

    # First save project with all active
    save_official(fixture, value=policy(employee=False), expected=0)
    # Save employee with all active
    save_official(fixture, employee=True, value=policy(employee=True), project_version=1)

    # Before update, all 4 are active
    res_before = resolve_for_payroll(conn, 50100, 50300, 50500, '2026-07')
    assert res_before['items']['employee']['jht'] == 300000
    assert res_before['items']['employee']['jp'] > 0

    # Project updates coverage to 2 programs only (JKK + JKM)
    proj_2 = policy(employee=False)
    proj_2['participation'] = {
        'HEALTH': 'ACTIVE',
        'JKK': 'ACTIVE',
        'JKM': 'ACTIVE',
        'JHT': 'INACTIVE',
        'JP': 'INACTIVE'
    }
    save_official(fixture, value=proj_2, expected=1)

    # Payroll generation now respects project non-coverage!
    res_after = resolve_for_payroll(conn, 50100, 50300, 50500, '2026-07')
    assert res_after['items']['employee']['jht'] == 0
    assert res_after['items']['employee']['jp'] == 0
    assert res_after['items']['company']['jht'] == 0
    assert res_after['items']['company']['jp'] == 0
    assert res_after['employee_total'] == 120000
    assert res_after['company_total'] == 606000


def test_employee_scope_auto_fills_from_project_fallback_and_enforces_off(configured_setup):
    """Scope Project acts as fallback/default: auto-fills personal form, and if project is OFF, personal follows OFF."""
    fixture, _, conn, _, _, _ = configured_setup
    seed_finance(conn)

    # 1. Save project with 3 programs (JKK, JKM, JHT active; JP inactive) and custom fallback fields
    proj = policy(employee=False)
    proj['minimum_wage'] = '5340000'
    proj['minimum_wage_region'] = 'DKI JAKARTA'
    proj['minimum_wage_reference'] = 'Kepgub 1332/2026'
    proj['company_registration_number'] = 'NPP-99887766'
    proj['jkk_risk'] = 'LOW'
    proj['participation'] = {
        'HEALTH': 'ACTIVE',
        'JKK': 'ACTIVE',
        'JKM': 'ACTIVE',
        'JHT': 'ACTIVE',
        'JP': 'INACTIVE'
    }
    save_official(fixture, value=proj, expected=0)

    # 2. Get Employee scope without any previous employee save
    resp = policy_api(fixture, employee_id=50500)
    assert resp.status_code == 200, resp.get_json()
    emp_bpjs = resp.get_json()['data']['bpjs']

    # Inherits project fallback fields automatically
    assert emp_bpjs['policy']['minimum_wage'] == '5340000'
    assert emp_bpjs['policy']['minimum_wage_region'] == 'DKI JAKARTA'
    assert emp_bpjs['policy']['minimum_wage_reference'] == 'Kepgub 1332/2026'
    assert emp_bpjs['policy']['company_registration_number'] == 'NPP-99887766'
    assert emp_bpjs['policy']['jkk_risk'] == 'LOW'

    # Participation follows project: covered programs default to ACTIVE, OFF program (JP) forced to INACTIVE
    part = emp_bpjs['policy']['participation']
    assert part['HEALTH'] == 'ACTIVE'
    assert part['JKK'] == 'ACTIVE'
    assert part['JKM'] == 'ACTIVE'
    assert part['JHT'] == 'ACTIVE'
    assert part['JP'] == 'INACTIVE'
    assert emp_bpjs['policy']['nonparticipation_reason'] == 'Tidak dicover oleh kebijakan Project'

    # Program rules reflection
    jp_rule = next(r for r in emp_bpjs['programs'] if r['program'] == 'JP')
    assert jp_rule['project_covered'] is False
    assert jp_rule['status'] == 'INACTIVE'
    assert jp_rule['covered'] is False

    jht_rule = next(r for r in emp_bpjs['programs'] if r['program'] == 'JHT')
    assert jht_rule['project_covered'] is True
    assert jht_rule['status'] == 'ACTIVE'
    assert jht_rule['covered'] is True

    # 3. If employee tries to save JP as ACTIVE, save enforces Project's OFF status
    emp_attempt = policy(employee=True)
    emp_attempt['participation'] = {
        'HEALTH': 'ACTIVE',
        'JKK': 'ACTIVE',
        'JKM': 'ACTIVE',
        'JHT': 'ACTIVE',
        'JP': 'ACTIVE'  # attempted override to active
    }
    saved_emp = save_official(fixture, employee=True, value=emp_attempt, project_version=1)
    assert saved_emp.status_code == 200, saved_emp.get_json()
    saved_data = saved_emp.get_json()['data']['bpjs']
    assert saved_data['policy']['participation']['JP'] == 'INACTIVE'

    # 4. If personal inputs a custom value (e.g. personal custom minimum wage), personal input takes priority
    emp_custom = policy(employee=True)
    emp_custom['minimum_wage'] = '6000000'
    emp_custom['participation']['JHT'] = 'INACTIVE'
    emp_custom['nonparticipation_reason'] = 'Pengecualian khusus karyawan'
    saved_custom = save_official(fixture, employee=True, value=emp_custom, project_version=1, expected=1)
    assert saved_custom.status_code == 200, saved_custom.get_json()
    custom_data = saved_custom.get_json()['data']['bpjs']
    assert custom_data['policy']['minimum_wage'] == '6000000'  # personal priority
    assert custom_data['policy']['participation']['JHT'] == 'INACTIVE'  # personal exception respected
    assert custom_data['policy']['participation']['JP'] == 'INACTIVE'  # still forced OFF because project is OFF


