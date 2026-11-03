"""Batch 1 controls using disposable SQLite and canonical approved time fixtures."""
from copy import deepcopy
import json

import pytest

import app as p
from payroll_engine import run_payroll_engine, update_payroll_breakdown_adjustments
from tests.test_payroll_source_ds5 import _settled_authority


@pytest.fixture
def payroll(tmp_path, monkeypatch):
    timesheet, actor = _settled_authority(tmp_path, monkeypatch)
    p._upsert_payroll_profile_for_employee(
        "stage5@test.local", salary_base=10_000_000, tax_status="TK0",
        allowances={"tetap": 200_000}, deductions={"loan": 50_000},
    )
    pid = p._create_payroll_record("stage5@test.local", "2026-07", 10_000_000, actor=actor)
    application = p.create_app()
    application.config["TESTING"] = True
    application.config["PAYROLL_COMPENSATION_ENABLED"] = '0'
    monkeypatch.setattr(p, "_require_subscription_status", lambda *a, **k: None)
    monkeypatch.setattr(p, "_require_module_access", lambda *a, **k: None)
    monkeypatch.setattr(p, "_is_pro", lambda *a: True)
    monkeypatch.setattr(p, "_payroll_enabled", lambda *a: True)
    monkeypatch.setattr(p, "_tenant_user_has_permission", lambda *a: True)
    monkeypatch.setattr(p, "_current_user", lambda: actor)
    return application, actor, pid, timesheet


def call(application, actor, endpoint, method="GET", payload=None, **kwargs):
    with application.test_request_context("/api/payroll/test", method=method, json=payload or {}):
        p.session["user"] = {"tenant_id": actor.tenant_id}
        response = application.make_response(application.view_functions[endpoint](**kwargs))
        return response.status_code, response.get_json()


def test_action_permissions_are_separate(payroll, monkeypatch):
    application, actor, pid, _ = payroll
    actions = [
        ("payroll_generate", {}), ("payroll_profile", {}),
        ("payroll_update", {"payroll_id": pid}),
        ("payroll_approve", {"payroll_id": pid}),
        ("payroll_work_plan_review_approve", {"payroll_id": pid}),
        ("payroll_work_plan_review_bulk_approve", {}),
    ]
    monkeypatch.setattr(p, "_tenant_user_has_permission", lambda u, key: key == "view_payroll")
    for endpoint, kwargs in actions:
        assert call(application, actor, endpoint, "POST", **kwargs)[0] == 403, endpoint
    assert call(application, actor, "payroll_detail", payroll_id=pid)[0] == 200

    monkeypatch.setattr(p, "_tenant_user_has_permission", lambda u, key: key == "manage_payroll")
    assert call(application, actor, "payroll_update", "POST", {"tunjangan": 1000}, payroll_id=pid)[0] == 200
    assert call(application, actor, "payroll_approve", "POST", payroll_id=pid)[0] == 403
    monkeypatch.setattr(p, "_tenant_user_has_permission", lambda u, key: key == "approve_requests")
    assert call(application, actor, "payroll_update", "POST", payroll_id=pid)[0] == 403
    assert call(application, actor, "payroll_approve", "POST", payroll_id=pid)[0] == 200
    status, body = call(application, actor, "payroll_work_plan_review_bulk_approve", "POST", {"period": "2026-07"})
    assert status == 409 and body["reason"] == "legacy_work_plan_review_retired"
    unscoped = p.User(id=59998, email="unscoped@test.local", role="hr_superadmin", name="Unscoped", tier="enterprise")
    monkeypatch.setattr(p, "_current_user", lambda: unscoped)
    assert call(application, unscoped, "payroll_list")[0] == 403


def test_explicit_zero_deduction_rates_survive_profile_save_partial_update_and_generate(payroll):
    application, actor, _, _ = payroll
    payload = {"employee_email": "stage5@test.local", "salary_base": 6000000,
               "potongan_telat_rate": 0, "potongan_absen_rate": 0}
    status, body = call(application, actor, "payroll_profile", "POST", payload)
    assert status == 200
    assert body["data"]["potongan_telat_rate"] == body["data"]["potongan_absen_rate"] == 0
    p._upsert_payroll_profile_for_employee("stage5@test.local", salary_base=6000000)
    profile = p._get_payroll_profile_for_employee("stage5@test.local")
    assert profile["potongan_telat_rate"] == profile["potongan_absen_rate"] == 0
    status, body = call(application, actor, "payroll_generate", "POST", dict(payload, period="2026-07"))
    assert status == 200
    assert body["data"]["late_deduction_rate"] == body["data"]["absent_deduction_rate"] == 0
    assert body["data"]["official_calculation_source"] == "approved_timesheet_and_overtime"
    latest = p._latest_payroll_input_for_employee("stage5@test.local")
    assert latest["potongan_telat_rate"] == latest["potongan_absen_rate"] == 0
    workflow = p._canonical_workflow_process_item(
        stage="payroll", employee=p._employee_by_email("stage5@test.local"),
        period_start="2026-07-18", period_end="2026-07-18", payroll_period="2026-07",
        actor=actor, batch_key="synthetic-zero-rates",
    )
    record = p._get_payroll_by_id(workflow["payroll_id"])
    assert record["late_deduction_rate"] == record["absent_deduction_rate"] == 0
    assert workflow["approval_bypassed"] is False


def test_foreign_tenant_resource_reads_and_writes_are_denied(payroll, monkeypatch):
    application, actor, pid, _ = payroll
    conn = p._db_connect()
    conn.execute("INSERT INTO tenants (id,name,slug,organization_type,status,created_at) VALUES (50999,'Foreign','foreign-safety','outsourcing_workforce','active',?)", (p._now_ts(),))
    conn.commit(); conn.close()
    foreign = p.User(id=59901, email="foreign@test.local", role="hr_superadmin", name="Foreign", tier="enterprise", tenant_id=50999)
    monkeypatch.setattr(p, "_current_user", lambda: foreign)
    before = p._get_payroll_by_id(pid)
    profile = p._get_payroll_profile_for_employee("stage5@test.local")
    for endpoint, method in [("payroll_detail", "GET"), ("payroll_update", "POST"), ("payroll_approve", "POST"), ("payroll_work_plan_review_approve", "POST")]:
        assert call(application, foreign, endpoint, method, payroll_id=pid)[0] == 403
    for endpoint, method in [("payroll_profile", "GET"), ("payroll_profile", "POST"), ("payroll_latest_input", "GET"), ("payroll_generate", "POST")]:
        with application.test_request_context("/api/payroll/test?employee_email=stage5@test.local", method=method, json={"employee_email": "stage5@test.local", "period": "2026-07", "salary_base": 123}):
            p.session["user"] = {"tenant_id": foreign.tenant_id}
            response = application.make_response(application.view_functions[endpoint]())
            assert response.status_code == 403, endpoint
    assert p._get_payroll_by_id(pid) == before
    assert p._get_payroll_profile_for_employee("stage5@test.local") == profile

    # Current placement/denormalized joins must not override canonical Employee tenant.
    foreign_site = p._create_site(None, "Foreign Site", 0, 0, 100, None, "Asia/Jakarta", "ONSITE", tenant_id=50999)
    conn = p._db_connect()
    conn.execute("UPDATE employees SET site_id=? WHERE id=50500", (foreign_site,))
    conn.commit(); conn.close()
    assert p._list_payroll_by_period("2026-07", tenant_id=50999) == []
    assert p._list_payroll_by_period("2026-07", tenant_id=50100, site_id=foreign_site) == []
    own_rows = p._list_payroll_by_period("2026-07", tenant_id=50100, site_id=50300)
    assert [row["id"] for row in own_rows] == [pid]
    assert own_rows[0]["site_name"] != "Foreign Site"


def test_adjustment_recalculates_snapshot_and_all_projections_without_profile_write(payroll):
    _, _, pid, _ = payroll
    before = p._get_payroll_by_id(pid)
    # Current master changes must not become draft calculation inputs.
    p._upsert_payroll_profile_for_employee("stage5@test.local", salary_base=99_000_000, tax_status="K3")
    profile = p._get_payroll_profile_for_employee("stage5@test.local")
    inputs = deepcopy(before["breakdown"]["calculation_inputs"])
    inputs["config"].update(allowances={}, deductions={}, tunjangan=5_000_000, potongan_lain=100_000)
    expected = run_payroll_engine(inputs["employee"], inputs["attendance_summary"], inputs["config"])["breakdown"]
    result = p._update_payroll_adjustments(pid, 100_000, 5_000_000)
    assert result["total_gaji"] == pytest.approx(expected["net"])
    assert result["breakdown"]["tax"] == expected["tax"]
    assert result["breakdown"]["tax"]["monthly_tax"] > before["breakdown"]["tax"]["monthly_tax"]
    for component in ("tax", "bpjs", "thr", "overtime"):
        assert json.loads(result[component + "_json"]) == expected[component]
    assert sum(json.loads(result["allowance_json"]).values()) == result["tunjangan"]
    assert sum(json.loads(result["deduction_json"]).values()) == result["potongan_lain"]
    assert result["payroll_authority_json"] == before["payroll_authority_json"]
    assert p._get_payroll_profile_for_employee("stage5@test.local") == profile
    again = p._update_payroll_adjustments(pid, 100_000, 5_000_000)
    assert again["breakdown"] == result["breakdown"]


def test_approved_stale_and_old_snapshot_adjustments_fail_closed(payroll):
    _, actor, pid, timesheet = payroll
    conn = p._db_connect()
    original = conn.execute("SELECT breakdown_json FROM payroll WHERE id=?", (pid,)).fetchone()[0]
    old = json.loads(original); old.pop("calculation_inputs")
    conn.execute("UPDATE payroll SET breakdown_json=? WHERE id=?", (json.dumps(old), pid)); conn.commit()
    with pytest.raises(ValueError, match="snapshot_required"):
        p._update_payroll_adjustments(pid, 0, 1000)
    conn.execute("UPDATE payroll SET breakdown_json=? WHERE id=?", (original, pid)); conn.commit(); conn.close()
    approved = p._approve_payroll_record(pid, actor)
    with pytest.raises(ValueError, match="not_editable"):
        p._update_payroll_adjustments(pid, 0, 1000)
    assert p._get_payroll_by_id(pid) == approved
    conn = p._db_connect()
    conn.execute("UPDATE payroll SET status='draft',approved_at=NULL WHERE id=?", (pid,))
    conn.execute("UPDATE overtime_period_locks SET is_active=0 WHERE timesheet_id=?", (timesheet["id"],))
    conn.commit(); conn.close()
    before = p._get_payroll_by_id(pid)
    with pytest.raises(ValueError, match="authority_stale"):
        p._update_payroll_adjustments(pid, 0, 1000)
    assert p._get_payroll_by_id(pid) == before


def test_employee_publication_uses_identity_not_contact_email(payroll, monkeypatch):
    application, actor, pid, _ = payroll
    employee = p.User(id=50400, email="changed-contact@test.local", role="employee", name="Employee", tier="enterprise", tenant_id=50100)
    assert p._employee_for_user(employee)["id"] == 50500
    monkeypatch.setattr(p, "_current_user", lambda: employee)
    assert p._get_published_payroll_for_user(employee, "2026-07") is None
    with application.test_request_context("/api/payroll/my?period=2026-07"):
        response = application.make_response(application.view_functions["payroll_my"]())
        assert response.get_json()["data"] == {}
    p._approve_payroll_record(pid, actor)
    assert p._get_published_payroll_for_user(employee, "2026-07")["id"] == pid
    impostor = p.User(id=59999, email="stage5@test.local", role="employee", name="Unlinked", tier="enterprise", tenant_id=50100)
    assert p._get_published_payroll_for_user(impostor, "2026-07") is None
    for clause in ["approved_at=NULL", "official_calculation_source='legacy_preview_only'"]:
        conn = p._db_connect(); conn.execute(f"UPDATE payroll SET {clause} WHERE id=?", (pid,)); conn.commit(); conn.close()
        assert p._get_published_payroll_for_user(employee, "2026-07") is None


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -1])
def test_nonfinite_or_negative_adjustment_rejected(value):
    with pytest.raises(ValueError, match="invalid_payroll_adjustment"):
        update_payroll_breakdown_adjustments({}, value, 0)


def test_client_scope_does_not_follow_employee_movement(monkeypatch):
    monkeypatch.setattr(p, "_employee_email_in_payroll_scope", lambda *a, **k: True)
    assert not p._payroll_record_in_scope({"client_id": 1, "site_id": 10}, client_id=1, site_id=20)
