"""Employee earnings are independent of Position defaults; disposable data only."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import sqlite3
import json
import pytest
from services.payroll_compensation import CompensationService, install_schema, CompensationError
from services.payroll_setup_configuration import SetupConfigurationService, SetupConfigurationError
from tests.test_payroll_setup_configuration import configured_setup, rate_draft, config_payload, api  # noqa: F401
from tests.test_payroll_setup import pmr_setup, payroll  # noqa: F401
from tests.test_payroll_compensation_batch2 import compensation, routing_db, payload, approve  # noqa: F401


def employee_payload(source,pid,revision,employee_id=50500,expected=0):
    data=config_payload(source,pid,revision,expected=expected)
    data['rate_setup']['employee_id']=employee_id
    return data


def test_same_position_employees_have_independent_rates_and_reload(configured_setup):
    fixture,source,conn,pid,_,_=configured_setup
    conn.execute('UPDATE assignments SET position_id=? WHERE employee_id=50501',(pid,));conn.commit()
    service=SetupConfigurationService(conn,50100,50300,source)
    first=rate_draft(fixture,source,conn,pid,employee_id=50500)
    service.save(fixture[1].id,employee_payload(source,pid,first['revision_id']),'employee-config-first')
    second=rate_draft(fixture,source,conn,pid,key='employee-rate-second',value='4200000',employee_id=50501)
    service.save(fixture[1].id,employee_payload(source,pid,second['revision_id'],50501,1),'employee-config-second')
    loaded=api(fixture).get_json()['data']
    assert loaded['compensation_scope']=='EMPLOYEE'
    slots={r['employee_id']:r for r in loaded['saved']['rate_setups']}
    assert slots[50500]['position_id']==slots[50501]['position_id']==pid
    assert next(v['value'] for v in slots[50500]['values'] if v['code']=='BASE')=='3500000'
    assert next(v['value'] for v in slots[50501]['values'] if v['code']=='BASE')=='4200000'
    assert conn.execute('SELECT COUNT(*) FROM payroll_setup_configuration_rate_links').fetchone()[0]==0
    assert conn.execute('SELECT COUNT(*) FROM payroll_setup_configuration_employee_links WHERE configuration_revision_id=?',(loaded['saved']['id'],)).fetchone()[0]==2
    assert loaded['production_authorized'] is False
    assert not conn.execute('PRAGMA foreign_key_check').fetchall()


@pytest.mark.parametrize('issue',['other-employee','outside-cohort','wrong-position','position-rate'])
def test_employee_link_cannot_widen_scope(configured_setup,issue):
    fixture,source,conn,pid,pid2,_=configured_setup
    draft=rate_draft(fixture,source,conn,pid,employee_id=None if issue=='position-rate' else 50500)
    data=employee_payload(source,pid,draft['revision_id'])
    if issue=='other-employee':
        conn.execute('UPDATE assignments SET position_id=? WHERE employee_id=50501',(pid,));conn.commit()
        data['rate_setup']['employee_id']=50501
    if issue=='outside-cohort':data['rate_setup']['employee_id']=99999
    if issue=='wrong-position':data['rate_setup']['position_id']=pid2
    with pytest.raises(SetupConfigurationError):
        SetupConfigurationService(conn,50100,50300,source).save(fixture[1].id,data,'reject-employee-'+issue)
    assert conn.execute('SELECT COUNT(*) FROM payroll_setup_configuration_revisions').fetchone()[0]==0


def test_position_history_is_not_promoted_to_employee_earnings(configured_setup):
    fixture,source,conn,pid,_,_=configured_setup
    draft=rate_draft(fixture,source,conn,pid)
    service=SetupConfigurationService(conn,50100,50300,source)
    service.save(fixture[1].id,config_payload(source,pid,draft['revision_id']),'legacy-position-save')
    result=service.contract('2026-07')
    assert any('riwayat' in item for item in result['pending'])
    assert any('50500' in item and 'belum tersimpan' in item for item in result['pending'])
    assert 'employee_id' not in result['saved']['rate_setups'][0]


def test_employee_without_position_can_save_base_but_not_position_allowance(configured_setup):
    fixture,source,conn,_,_,_=configured_setup
    conn.execute('UPDATE assignments SET position_id=NULL WHERE employee_id=50500');conn.commit()
    draft=rate_draft(fixture,source,conn,None,employee_id=50500)
    service=SetupConfigurationService(conn,50100,50300,source)
    data=employee_payload(source,None,draft['revision_id'])
    saved=service.save(fixture[1].id,data,'employee-without-position')
    assert saved['rate_setups'][0]['employee_id']==50500
    assert saved['rate_setups'][0]['position_id'] is None
    assert next(e for e in service.contract('2026-07')['employees'] if e['employee_id']==50500)['setup_eligible']
    invalid=deepcopy(data);invalid['expected_version']=1
    next(c for c in invalid['rate_setup']['participation'] if c['code']=='POSITION_ALLOWANCE')['mode']='ACTIVE'
    with pytest.raises(SetupConfigurationError,match='POSITION_ALLOWANCE_REQUIRES_POSITION'):
        service.save(fixture[1].id,invalid,'no-position-allowance')


def test_individual_approved_rate_resolves_without_position_baseline(compensation):
    conn,service,maker,approver=compensation
    data=payload('5100000');data.update(record_type='EMPLOYEE_RATE',employee_id=1)
    approve(service,maker,approver,data,'individual-pay')
    resolved=service.resolve(employee_id=1,earning_start='2026-07-01',earning_end='2026-07-03',component_codes=['BASE'],policy_version='synthetic-v1',actor_scope=maker,rate_scope='EMPLOYEE')
    assert resolved['resolution_status']=='RESOLVED'
    assert {r['source_kind'] for r in resolved['slices']}=={'EMPLOYEE_RATE'}
    assert all(r['baseline_line_id'] is None and r['rate_value']=='5100000' for r in resolved['slices'])
    assert resolved['calculation_authorized'] is False


def test_individual_resolution_does_not_fallback_to_position_salary(compensation):
    _,service,maker,approver=compensation
    approve(service,maker,approver,payload(),'legacy-position-approved')
    result=service.resolve(employee_id=1,earning_start='2026-07-01',earning_end='2026-07-03',component_codes=['BASE'],policy_version='synthetic-v1',actor_scope=maker,rate_scope='EMPLOYEE')
    assert result['resolution_status']=='MISSING' and result['slices']==[]
    assert {r['reason_code'] for r in result['issues']}=={'COMPENSATION_EMPLOYEE_RATE_MISSING'}


def test_position_allowance_follows_dated_position_while_base_is_individual(compensation):
    conn,service,maker,approver=compensation
    service.components['POSITION_ALLOWANCE']=replace(service.components['BASE'],code='POSITION_ALLOWANCE')
    data=payload();data.update(record_type='EMPLOYEE_RATE',employee_id=1)
    data['lines'].append(dict(component_code='POSITION_ALLOWANCE',value_decimal='300000',currency='IDR',unit='MONTHLY'))
    approve(service,maker,approver,data,'employee-position-allowance')
    conn.execute("INSERT INTO positions VALUES(3,1,'ACTIVE',NULL)")
    conn.execute('UPDATE assignments SET position_id=3 WHERE employee_id=1');conn.commit()
    result=service.resolve(employee_id=1,earning_start='2026-07-01',earning_end='2026-07-01',component_codes=['BASE','POSITION_ALLOWANCE'],policy_version='synthetic-v1',actor_scope=maker,rate_scope='EMPLOYEE')
    assert [r['component_code'] for r in result['slices']]==['BASE']
    assert {r['component_code'] for r in result['issues']}=={'POSITION_ALLOWANCE'}
    assert result['slices'][0]['rate_value']=='5000000'


def test_employee_rate_overlap_denied_across_position_context(compensation):
    conn,service,maker,approver=compensation
    data=payload();data.update(record_type='EMPLOYEE_RATE',employee_id=1,position_id=None)
    approve(service,maker,approver,data,'employee-no-position-approved')
    changed=deepcopy(data);changed['position_id']=1
    draft=service.create(maker,changed,'employee-overlap-draft')
    with pytest.raises(CompensationError,match='SOURCE_AMBIGUOUS'):
        service.submit(maker,draft['revision_id'],draft['state_revision'],'employee-overlap-submit')
    assert conn.execute('PRAGMA integrity_check').fetchone()[0]=='ok'


def test_legacy_migration_preserves_sealed_material_ids_and_foreign_keys(compensation):
    conn,service,maker,approver=compensation
    # Build a separate legacy fixture using the existing foundation and old schema.
    legacy=sqlite3.connect(':memory:');conn.backup(legacy)
    legacy.execute('PRAGMA foreign_keys=OFF')
    old=Path('migrations/20260926_payroll_compensation_batch2.sql').read_text()
    tables=[r[0] for r in legacy.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'payroll_compensation_%'")]
    for table in reversed(tables):legacy.execute('DROP TABLE '+table)
    legacy.executescript(old);legacy.execute('PRAGMA foreign_keys=ON')
    oldservice=CompensationService(legacy,1,enabled=True,components=list(service.components.values()))
    approve(oldservice,maker,approver,payload(),'legacy-sealed-approved')
    before={t:[tuple(r) for r in legacy.execute('SELECT * FROM '+t+' ORDER BY id')] for t in tables}
    original_sql=legacy.execute("SELECT sql FROM sqlite_master WHERE name='payroll_compensation_records'").fetchone()[0]
    legacy.set_authorizer(lambda action,*_: sqlite3.SQLITE_DENY if action==sqlite3.SQLITE_CREATE_TRIGGER else sqlite3.SQLITE_OK)
    with pytest.raises(sqlite3.DatabaseError): install_schema(legacy)
    legacy.set_authorizer(None)
    assert legacy.execute("SELECT sql FROM sqlite_master WHERE name='payroll_compensation_records'").fetchone()[0]==original_sql
    assert legacy.execute('PRAGMA foreign_keys').fetchone()[0]==1
    assert before=={t:[tuple(r) for r in legacy.execute('SELECT * FROM '+t+' ORDER BY id')] for t in tables}
    install_schema(legacy);install_schema(legacy)
    assert before=={t:[tuple(r) for r in legacy.execute('SELECT * FROM '+t+' ORDER BY id')] for t in tables}
    assert legacy.execute('PRAGMA foreign_keys').fetchone()[0]==1
    assert not legacy.execute('PRAGMA foreign_key_check').fetchall()
    assert legacy.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    draft=payload();draft.update(record_type='EMPLOYEE_RATE',employee_id=1)
    oldservice.create(maker,draft,'upgraded-employee-draft')
    legacy.close()


def test_upgrade_cli_rehearses_without_mutating_target_and_requires_new_backup(compensation,tmp_path,monkeypatch,capsys):
    from scripts.payroll.install_employee_setup import main
    conn,_,_,_=compensation
    path=conn.execute('PRAGMA database_list').fetchone()[2]
    before=list(conn.execute('SELECT type,name,sql FROM sqlite_master ORDER BY type,name'))
    backup=tmp_path/'private-backup.db'
    monkeypatch.setattr('sys.argv',['installer','--database',path,'--backup',str(backup)])
    main()
    result=json.loads(capsys.readouterr().out)
    assert result['applied'] is False and result['foreign_key_violations']==0
    assert backup.is_file() and Path(str(backup)+'.rehearsal').is_file()
    assert before==list(conn.execute('SELECT type,name,sql FROM sqlite_master ORDER BY type,name'))
    with pytest.raises(SystemExit):main()
