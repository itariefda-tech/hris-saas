"""GMI diagnostic contract; fixtures never use operational data."""
from dataclasses import replace
import json

import pytest
import app as p
from services.payroll_components import (
    proposed_gmi_components, component_contract_summary,
    gmi_component_display_groups, gmi_component_reference_only,
)
from services.payroll_readiness import PayrollReadinessService, aggregate_status
from tests.test_payroll_batch1_safety import payroll


def test_component_unknowns_and_validation():
    components = proposed_gmi_components()
    assert len(components) == len({c.code for c in components}) == 27
    assert component_contract_summary()["activation_ready"] is False
    for c in components:
        assert c.cash_payable is None and c.taxable_pph21 is None
        assert c.activation_errors()
    for changes in ({"cash_payable": 0}, {"fixed_variable": "guess"},
                    {"effective_from": "20260926"}, {"policy_ids": ("unknown",)},
                    {"source_locator": ""}):
        with pytest.raises(ValueError):
            replace(components[0], **changes)
    noncash = replace(components[7], cash_payable=True)
    assert "noncash_category_cannot_be_employee_cash" in noncash.activation_errors()


def test_gmi_component_presentation_groups_preserve_contract_categories():
    groups = gmi_component_display_groups()
    assert [group["key"] for group in groups] == ["earning", "benefit", "deduction"]
    grouped = [component for group in groups for component in group["components"]]
    reference_only = gmi_component_reference_only()
    assert len(grouped) == 25
    assert len(reference_only) == 2
    assert {component.category for component in groups[0]["components"]} == {"EARNING"}
    assert {component.category for component in groups[1]["components"]} == {"EMPLOYER_CONTRIBUTION", "EARNING"}
    assert "MEDICAL" in {component.code for component in groups[1]["components"]}
    assert {component.category for component in groups[2]["components"]} == {"DEDUCTION", "TAX"}
    assert len({component.code for component in (*grouped, *reference_only)}) == 27


def test_payment_only_blocker_does_not_block_calculation():
    checks = [{"status": "READY", "stages": ["CALCULATION", "PAYMENT"]},
              {"status": "BLOCKED", "stages": ["PAYMENT"]}]
    assert aggregate_status(checks, "CALCULATION") == "READY"
    assert aggregate_status(checks, "PAYMENT") == "BLOCKED"


def test_readiness_canonical_sources_and_read_only(payroll):
    application, actor, pid, sheet = payroll
    conn = p._db_connect()
    params = dict(tenant_id=50100, employee_id=50500, period_start="2026-07-18", period_end="2026-07-18", run_type="REGULAR")
    def evaluate():
        conn.execute("PRAGMA query_only=ON")
        before = conn.total_changes
        result = PayrollReadinessService(conn).evaluate(**params)
        assert conn.total_changes == before
        conn.execute("PRAGMA query_only=OFF")
        return result
    try:
        original = evaluate()
        checks = {c["key"]: c for c in original["checks"]}
        assert checks["timesheet"]["status"] == checks["attendance"]["status"] == checks["overtime"]["status"] == "READY"
        assert original["status"] == "BLOCKED"
        assert original["can_calculate_real_gmi"] is False
        assert original["source_revision"] == evaluate()["source_revision"]
        serialized = json.dumps(original)
        assert "stage5@test.local" not in serialized and "salary_base" not in serialized
        assert checks["bank"]["stages"] == ["PAYMENT"]
        # Active source replacement invalidates the Timesheet reference immediately.
        conn.execute("SAVEPOINT stale")
        conn.execute("UPDATE attendance_calculations SET is_active=0 WHERE employee_id=50500")
        assert next(c for c in evaluate()["checks"] if c["key"] == "attendance")["status"] == "BLOCKED"
        conn.execute("ROLLBACK TO stale")
        conn.execute("RELEASE stale")
        # Zero approved overtime is valid only with an explicit period lock.
        conn.execute("SAVEPOINT zero_ot")
        conn.execute("UPDATE overtime_calculations SET is_active=0 WHERE timesheet_id=?", (sheet["id"],))
        conn.execute("UPDATE overtime_requests SET status='rejected' WHERE timesheet_id=?", (sheet["id"],))
        assert next(c for c in evaluate()["checks"] if c["key"] == "overtime")["status"] == "READY"
        conn.execute("ROLLBACK TO zero_ot")
        conn.execute("RELEASE zero_ot")
        conn.execute("UPDATE payroll_employee_profiles SET salary_base=0 WHERE employee_id=50500")
        conn.commit()
        changed = evaluate()
        assert changed["source_revision"] != original["source_revision"]
        assert next(c for c in changed["checks"] if c["key"] == "salary")["status"] == "BLOCKED"
        conn.execute("UPDATE overtime_period_locks SET status='reopened' WHERE timesheet_id=?", (sheet["id"],))
        conn.commit()
        assert next(c for c in evaluate()["checks"] if c["key"] == "overtime")["status"] == "BLOCKED"
        for override in ({"tenant_id": 99999}, {"site_id": 99999}, {"client_id": 99999}):
            with pytest.raises(PermissionError):
                PayrollReadinessService(conn).evaluate(**(params | override))
        for override in ({"period_start": "20260718"}, {"period_end": "2026-07-17"}, {"run_type": "GUESS"}, {"period_end": "2028-07-18"}):
            with pytest.raises(ValueError):
                PayrollReadinessService(conn).evaluate(**(params | override))
    finally:
        conn.close()


def test_readiness_api_scope_and_contract(payroll, monkeypatch):
    application, actor, _, _ = payroll
    path = "/api/payroll/readiness?employee_id=50500&period_start=2026-07-18&period_end=2026-07-18&run_type=REGULAR"
    def get(url=path):
        with application.test_request_context(url):
            p.session["user"] = {"tenant_id": actor.tenant_id}
            return application.make_response(application.view_functions["payroll_readiness"]())
    response = get()
    assert response.status_code == 200, response.get_json()
    assert response.headers["Cache-Control"] == "no-store"
    assert response.get_json()["data"]["enforcement"] == "DIAGNOSTIC_ONLY"
    assert get(path + "&policy_approved=true&tenant_id=99999").get_json()["data"]["can_calculate_real_gmi"] is False
    assert get("/api/payroll/readiness").status_code == 400
    assert get(path.replace("50500", "99999")).status_code == 403
    assert get(path.replace("REGULAR", "")).status_code == 400
    foreign = p.User(id=59901, email="foreign@test.local", role="hr_superadmin", name="Foreign", tier="enterprise", tenant_id=50999)
    monkeypatch.setattr(p, "_current_user", lambda: foreign)
    assert get().status_code == 403
    monkeypatch.setattr(p, "_current_user", lambda: actor)
    monkeypatch.setattr(p, "_tenant_user_has_permission", lambda *args: False)
    assert get().status_code == 403


def test_historical_employment_tax_conflict_and_missing_sources(payroll):
    _, _, _, _ = payroll
    conn = p._db_connect()
    params = dict(tenant_id=50100, employee_id=50500, period_start="2026-07-18", period_end="2026-07-18", run_type="FINAL_PAY")
    def checks():
        return {c["key"]: c for c in PayrollReadinessService(conn).evaluate(**params)["checks"]}
    try:
        conn.execute("UPDATE employees SET is_active=0 WHERE id=50500")
        conn.execute("INSERT INTO employee_employment_periods (tenant_id,employee_id,period_number,start_date,end_date,status,created_at) VALUES (50100,50500,900,'2026-07-01','2026-07-18','ENDED','2026-07-18')")
        conn.execute("INSERT INTO employee_payroll_finance_profiles (employee_id,ptkp_status,tax_number,created_at) VALUES (50500,'K/3','synthetic-tax','2026-07-18') ON CONFLICT(employee_id) DO UPDATE SET ptkp_status='K/3',tax_number='synthetic-tax',deleted_at=NULL")
        assert checks()["employment"]["status"] == "READY"
        assert checks()["tax"]["reason_code"] == "tax_source_conflict"
        conn.execute("UPDATE employee_payroll_finance_profiles SET ptkp_status='TK/0' WHERE employee_id=50500")
        assert checks()["tax"]["reason_code"] == "tax_authority_policy_pending"
        # A larger requested range cannot reuse a one-day approved source.
        params["period_end"] = "2026-07-19"
        assert checks()["attendance"]["status"] == "BLOCKED"
        params["period_end"] = "2026-07-18"
        # Rehearse missing optional source table on this disposable fixture only.
        conn.execute("ALTER TABLE employee_bank_accounts RENAME TO readiness_missing_bank_fixture")
        assert checks()["bank"]["status"] == "BLOCKED"
    finally:
        conn.rollback()
        conn.close()


def test_compensation_api_default_off_and_durable_draft(payroll, monkeypatch):
    from services.payroll_compensation import install_schema
    application, actor, _, _ = payroll
    def api(method='GET', rid=None, action=None, body=None, key='api-compensation-key'):
        with application.test_request_context('/api/payroll/compensation',method=method,json=body,headers={'Idempotency-Key':key}):
            p.session['user']={'tenant_id':actor.tenant_id}
            return application.make_response(application.view_functions['payroll_compensation'](revision_id=rid,action=action))
    assert api().status_code==404
    application.config['PAYROLL_COMPENSATION_ENABLED']='1'
    assert api().status_code==503
    conn=p._db_connect()
    install_schema(conn)
    position=conn.execute("SELECT id FROM positions WHERE tenant_id=50100 AND deleted_at IS NULL LIMIT 1").fetchone()
    if not position:
        conn.execute("INSERT INTO positions(tenant_id,name,is_active,created_at) VALUES (50100,'Synthetic Position',1,?)",(p._now_ts(),))
        conn.commit()
        position=conn.execute("SELECT id FROM positions WHERE tenant_id=50100 AND name='Synthetic Position'").fetchone()
    conn.close()
    body=dict(record_type='SITE_POSITION_RATE',site_id=50300,position_id=position[0],employee_id=None,effective_from='2026-07-01',effective_to=None,policy_version='GMI-POL-02',reason='Synthetic draft',lines=[dict(component_code='BASE',value_decimal='1000000',currency='IDR',unit='MONTHLY')])
    created=api('POST',body=body)
    assert created.status_code==200,created.get_json()
    rid=created.get_json()['data']['revision_id']
    assert api('POST',body=body).get_json()==created.get_json()
    detail=api(rid=rid)
    assert detail.status_code==200 and detail.headers['Cache-Control']=='no-store'
    assert detail.get_json()['data']['lines'][0]['value_decimal']=='1000000'
    submit=api('POST',rid,'submit',{'expected_domain_revision':1},key='api-comp-submit-key')
    assert submit.status_code==409 and submit.get_json()['reason']=='COMPENSATION_METADATA_REQUIRED'
    assert api(rid=rid).get_json()['data']['status']=='DRAFT'
    with application.test_client() as client:
        with client.session_transaction() as session:
            session['user']={'tenant_id':actor.tenant_id,'id':actor.id,'role':actor.role,'email':actor.email}
        http=client.get('/api/payroll/compensation/'+str(rid))
        assert http.status_code==200,http.get_data(as_text=True)[:300]
        assert http.get_json()['data']['revision_id']==rid
    with application.test_request_context('/api/payroll/readiness?employee_id=50500&period_start=2026-07-18&period_end=2026-07-18&run_type=REGULAR'):
        p.session['user']={'tenant_id':actor.tenant_id}
        readiness=application.make_response(application.view_functions['payroll_readiness']())
        assert readiness.status_code==200,readiness.get_json()
        assert next(c for c in readiness.get_json()['data']['checks'] if c['key']=='compensation')['status']=='BLOCKED'
    foreign=p.User(id=59901,email='foreign@test.local',role='hr_superadmin',name='Foreign',tier='enterprise',tenant_id=50999)
    monkeypatch.setattr(p,'_current_user',lambda:foreign)
    assert api(rid=rid).status_code==403
