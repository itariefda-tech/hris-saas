from dataclasses import replace
import sqlite3
import pytest
from services.payroll_compensation import CompensationService, CompensationError, install_schema
from services.payroll_components import proposed_gmi_components
from services.approval_routing import ApprovalRoutingService
from tests.test_approval_routing_phase2_foundation import routing_db, _actor

@pytest.fixture
def compensation(routing_db):
    path,conn=routing_db
    conn.executescript('''
      CREATE TABLE positions(id INTEGER PRIMARY KEY,tenant_id INTEGER,status TEXT,deleted_at TEXT);
      CREATE TABLE employees(id INTEGER PRIMARY KEY,tenant_id INTEGER,is_active INTEGER);
      CREATE TABLE assignments(id INTEGER PRIMARY KEY,tenant_id INTEGER,employee_id INTEGER,employee_user_id INTEGER,site_id INTEGER,position_id INTEGER,start_date TEXT,end_date TEXT,status TEXT);
      CREATE TABLE employee_account_provisionings(user_id INTEGER,employee_id INTEGER,tenant_id INTEGER);
      CREATE TABLE employee_employment_periods(id INTEGER PRIMARY KEY,tenant_id INTEGER,employee_id INTEGER,start_date TEXT,end_date TEXT,status TEXT,deleted_at TEXT);
      INSERT INTO positions VALUES(1,1,'ACTIVE',NULL),(2,2,'ACTIVE',NULL);
      INSERT INTO employees VALUES(1,1,1),(2,2,1);
      INSERT INTO assignments VALUES(1,1,1,4,100,1,'2026-01-01',NULL,'ACTIVE');
      INSERT INTO employee_employment_periods VALUES(1,1,1,'2026-01-01',NULL,'ACTIVE',NULL);
    ''')
    install_schema(conn);install_schema(conn)
    component=replace(proposed_gmi_components()[0],cash_payable=True,taxable_pph21=True,bpjs_tk_base=True,bpjs_health_base=True,fixed_variable='FIXED',regular_irregular='REGULAR',employee_employer='EMPLOYEE',calculation_method='FIXED_RATE',effective_from='2026-01-01',policy_version='synthetic-v1',state='CONFIRMED')
    maker=_actor(5,1,'manager_operational','view_payroll','manage_payroll')
    approver=_actor(1,1,'hr_superadmin','view_payroll','approve_requests','approval.routine.decide')
    manager=_actor(1,1,'hr_superadmin','approval.routing.manage')
    routing=ApprovalRoutingService(conn,1,feature_enabled=True)
    for kind in ('payroll_compensation_rate','payroll_compensation_exception'):
        routing.create_assignment(dict(approval_type=kind,scope_type='TENANT',scope_id=None,step_type='ADMIN',user_id=1,assignment_role='PRIMARY',priority=0,effective_from='2026-01-01'),actor=manager)
        policy=routing.create_policy(dict(approval_type=kind,scope_type='TENANT',scope_id=None,route_key='admin_direct',sla_minutes=1440,takeover_after_sla=False,risk_rules={},effective_from='2026-01-01'),actor=manager)
        routing.activate_policy(policy['policy_key'],actor=manager)
    conn.commit()
    service=CompensationService(conn,1,enabled=True,components=[component])
    yield conn,service,maker,approver


def payload(value='5000000',**kw):
    return dict(record_type='SITE_POSITION_RATE',site_id=100,position_id=1,employee_id=None,effective_from='2026-07-01',effective_to=None,policy_version='synthetic-v1',reason='Synthetic contract test',lines=[dict(component_code='BASE',value_decimal=value,currency='IDR',unit='MONTHLY')],**kw)


def approve(s,m,a,p,key):
    d=s.create(m,p,key+'-create')
    submitted=s.submit(m,d['revision_id'],d['state_revision'],key+'-submit')
    return s.decide(a,d['revision_id'],submitted['state_revision'],submitted['routing_revision'],'APPROVE',key+'-approve')


def test_lifecycle_retry_and_immutable(compensation):
    conn,s,m,a=compensation
    p=payload()
    d=s.create(m,p,'draft-key-001')
    assert s.create(m,payload('5000000.00'),'draft-key-001')==d
    with pytest.raises(CompensationError,match='IDEMPOTENCY_KEY_REUSED'): s.create(m,payload('6000000'),'draft-key-001')
    sub=s.submit(m,d['revision_id'],1,'submit-key-001')
    assert sub['status']=='PENDING_APPROVAL'
    result=s.decide(a,d['revision_id'],sub['state_revision'],sub['routing_revision'],'APPROVE','approve-key-001')
    assert result['status']=='APPROVED'
    assert s.decide(a,d['revision_id'],sub['state_revision'],sub['routing_revision'],'APPROVE','approve-key-001')==result
    with pytest.raises(sqlite3.IntegrityError): conn.execute("UPDATE payroll_compensation_lines SET value_decimal='1'")
    conn.rollback()
    assert conn.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    assert not conn.execute('PRAGMA foreign_key_check').fetchall()


def test_proposed_metadata_and_missing_routing_fail_closed(compensation):
    conn,s,m,a=compensation
    proposed=CompensationService(conn,1,enabled=True)
    d=proposed.create(m,payload(),'proposed-create')
    with pytest.raises(CompensationError,match='METADATA_REQUIRED'): proposed.submit(m,d['revision_id'],1,'proposed-submit')
    assert proposed.load(d['revision_id'])['status']=='DRAFT'
    disabled=CompensationService(conn,1,enabled=True,routing_enabled=False,components=list(s.components.values()))
    blocked=disabled.create(m,payload(),'disabled-route-create')
    with pytest.raises(CompensationError,match='ROUTING_REQUIRED'):
        disabled.submit(m,blocked['revision_id'],1,'disabled-route-submit')
    assert disabled.load(blocked['revision_id'])['status']=='DRAFT'
    d=s.create(m,payload(),'noroute-create')
    conn.execute("UPDATE approval_routing_policies SET status='INACTIVE'");conn.commit()
    with pytest.raises(CompensationError,match='ROUTING_REQUIRED'): s.submit(m,d['revision_id'],1,'noroute-submit')
    assert s.load(d['revision_id'])['status']=='DRAFT'


def test_scope_conflict_and_revision(compensation):
    conn,s,m,a=compensation
    p=payload();p['site_id']=200
    with pytest.raises(CompensationError,match='SCOPE_DENIED'): s.create(m,p,'foreign-create')
    d=s.create(m,payload(),'revise-create')
    sub=s.submit(m,d['revision_id'],1,'revise-submit')
    new=s.create(m,payload('6000000'),'revise-new',previous_id=d['revision_id'],expected_revision=sub['state_revision'])
    assert new['version_no']==2 and s.load(d['revision_id'])['status']=='CANCELLED'
    assert s.routing.repository.task(sub['task_key'])['routing_status']=='INVALIDATED'
    approve(s,m,a,payload(),'first-rate')
    dup=s.create(m,payload(),'overlap-create')
    with pytest.raises(CompensationError,match='SOURCE_AMBIGUOUS'): s.submit(m,dup['revision_id'],1,'overlap-submit')


def test_exception_resolver_supersession_and_stale(compensation):
    conn,s,m,a=compensation
    base=approve(s,m,a,payload(),'resolve-base')
    line=s.lines(base['revision_id'])[0]
    p=payload('5500000');p.update(record_type='EMPLOYEE_EXCEPTION',employee_id=1)
    p['lines'][0]['baseline_line_id']=line['id']
    exc=approve(s,m,a,p,'resolve-exception')
    params=dict(employee_id=1,earning_start='2026-07-01',earning_end='2026-07-02',component_codes=['BASE'],policy_version='synthetic-v1',actor_scope={'tenant_id':1})
    conn.execute('PRAGMA query_only=ON')
    before=conn.total_changes
    resolved=s.resolve(**params)
    assert conn.total_changes==before
    assert resolved['resolution_status']=='RESOLVED',resolved
    assert resolved['slices'][0]['rate_value']=='5500000'
    assert resolved['calculation_authorized'] is False
    assert s.resolve(**params)['source_revision']==resolved['source_revision']
    conn.execute('PRAGMA query_only=OFF')
    p=payload('6000000');p['effective_from']='2026-08-01';p['lines'][0]['supersedes']=[line['id']]
    approve(s,m,a,p,'resolve-successor')
    assert s.resolve(**params)['resolution_status']=='RESOLVED'
    later=s.resolve(**(params|{'earning_start':'2026-08-01','earning_end':'2026-08-01'}))
    assert later['resolution_status']=='POLICY_REQUIRED'
    assert later['issues'][0]['reason_code']=='COMPENSATION_EXCEPTION_BASELINE_MISMATCH'
    assert s.resolve(**params,expected_source_revision='outdated')['resolution_status']=='STALE'
    with pytest.raises(CompensationError,match='SCOPE_DENIED'): s.resolve(**(params|{'actor_scope':{'tenant_id':1,'site_id':200}}))


def test_approval_revocation_self_decision_and_rollback(compensation,monkeypatch):
    conn,s,m,a=compensation
    d=s.create(m,payload(),'rollback-create');sub=s.submit(m,d['revision_id'],1,'rollback-submit')
    manager=dict(m,permissions=set(m['permissions'])|{'approve_requests','approval.routine.decide'})
    with pytest.raises(CompensationError,match='SELF_APPROVAL'): s.decide(manager,d['revision_id'],2,sub['routing_revision'],'APPROVE','self-decision-key')
    conn.execute("UPDATE approval_approver_assignments SET status='REVOKED' WHERE approval_type='payroll_compensation_rate'");conn.commit()
    with pytest.raises(CompensationError,match='APPROVER_REQUIRED'): s.decide(a,d['revision_id'],2,sub['routing_revision'],'APPROVE','revoked-decision')
    conn.execute("UPDATE approval_approver_assignments SET status='ACTIVE' WHERE approval_type='payroll_compensation_rate'");conn.commit()
    original=s._event
    def crash(*args,**kwargs):
        if args[-1]=='APPROVE': raise RuntimeError('synthetic crash')
        return original(*args,**kwargs)
    monkeypatch.setattr(s,'_event',crash)
    with pytest.raises(RuntimeError,match='synthetic crash'): s.decide(a,d['revision_id'],2,sub['routing_revision'],'APPROVE','crash-decision-key')
    assert s.load(d['revision_id'])['status']=='PENDING_APPROVAL'
    assert s.routing.repository.task(sub['task_key'])['revision']==sub['routing_revision']
    monkeypatch.setattr(s,'_event',original)
    assert s.decide(a,d['revision_id'],2,sub['routing_revision'],'APPROVE','crash-decision-key')['status']=='APPROVED'


def test_concurrent_approval_and_database_overlap_guard(compensation,monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    conn,s,m,a=compensation
    first=s.create(m,payload(),'concurrent-first')
    second=s.create(m,payload(),'concurrent-second')
    first=s.submit(m,first['revision_id'],1,'concurrent-first-submit')
    second=s.submit(m,second['revision_id'],1,'concurrent-second-submit')
    db=conn.execute('PRAGMA database_list').fetchone()[2]
    def decide(item):
        other=sqlite3.connect(db,timeout=15);other.execute('PRAGMA foreign_keys=ON')
        service=CompensationService(other,1,enabled=True,components=list(s.components.values()))
        try:
            return service.decide(a,item['revision_id'],2,item['routing_revision'],'APPROVE','concurrent-decision-'+str(item['revision_id']))['status']
        except CompensationError as e:
            return e.code
        finally: other.close()
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes=list(pool.map(decide,[first,second]))
    assert sorted(outcomes)==['APPROVED','COMPENSATION_SOURCE_AMBIGUOUS']
    loser=first if s.load(first['revision_id'])['status']=='PENDING_APPROVAL' else second
    monkeypatch.setattr(s,'_validate',lambda row:None)
    with pytest.raises(sqlite3.IntegrityError,match='compensation_approved_overlap'):
        s.decide(a,loser['revision_id'],2,loser['routing_revision'],'APPROVE','raw-overlap-decision')
    assert s.load(loser['revision_id'])['status']=='PENDING_APPROVAL'


def test_reject_resubmit_cancel_and_adapter_type(compensation):
    from services.approval_routing.compensation import CompensationRateApprovalAdapter, CompensationExceptionApprovalAdapter
    conn,s,m,a=compensation
    adapter=CompensationRateApprovalAdapter(conn,1,feature_enabled=True,components=list(s.components.values()))
    d=s.create(m,payload(),'reject-create')
    with pytest.raises(CompensationError,match='NOT_FOUND'):
        CompensationExceptionApprovalAdapter(conn,1).load(d['revision_id'])
    sub=adapter.start(d['revision_id'],actor=m,expected_domain_revision=1,request_key='reject-submit')
    rejected=adapter.decide(d['revision_id'],actor=a,expected_domain_revision=2,expected_routing_revision=sub['routing_revision'],decision='REJECT',request_key='reject-decision',reason_code='INCORRECT_RATE')
    assert rejected['status']=='REJECTED'
    new=s.create(m,payload('7000000'),'reject-revised',previous_id=d['revision_id'],expected_revision=rejected['state_revision'])
    assert s.cancel(m,new['revision_id'],1,'cancel-new-draft')['status']=='CANCELLED'
    assert s.cancel(m,new['revision_id'],1,'cancel-new-draft')['status']=='CANCELLED'


def test_schema_drift_rehearsal_and_beneficiary_guard(compensation):
    conn,s,m,a=compensation
    conn.execute('DROP INDEX ix_compensation_dates')
    conn.execute('CREATE INDEX ix_compensation_dates ON payroll_compensation_revisions(status)');conn.commit()
    with pytest.raises(CompensationError,match='SCHEMA_DRIFT'): install_schema(conn)
    # Fixture recovery restores only this disposable index.
    conn.execute('DROP INDEX ix_compensation_dates');conn.commit();install_schema(conn)
    conn.execute('INSERT INTO employee_account_provisionings VALUES(1,1,1)');conn.commit()
    d=s.create(m,payload(),'beneficiary-create');sub=s.submit(m,d['revision_id'],1,'beneficiary-submit')
    with pytest.raises(CompensationError,match='BENEFICIARY_CONFLICT'): s.decide(a,d['revision_id'],2,sub['routing_revision'],'APPROVE','beneficiary-decision')
    assert s.load(d['revision_id'])['status']=='PENDING_APPROVAL'
