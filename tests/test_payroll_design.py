"""Draft Payroll calculations and HTTP isolation on synthetic/disposable inputs."""
from copy import deepcopy
from decimal import localcontext
import sqlite3

import pytest

import app as p
from services.payroll_design import design_contract, preview_design
from tests.test_payroll_batch1_safety import payroll


def draft(preset="HEAD_OFFICE"):
    return deepcopy(design_contract()["presets"][preset])


def line(payload, code):
    return next(row for row in payload["components"] if row["code"] == code)


def test_two_schemes_work_without_site_employee_attendance_or_operator_data():
    result = preview_design(draft())
    cutoff, calendar = result["calendars"]
    assert (cutoff["period_start"], cutoff["period_end"], cutoff["planned_payday"]) == (
        "2026-08-16", "2026-09-15", "2026-09-30")
    assert (calendar["period_start"], calendar["period_end"], calendar["planned_payday"]) == (
        "2026-09-01", "2026-09-30", "2026-10-09")
    assert cutoff["cash_gross"] == calendar["cash_gross"] == "5000000"
    for period in result["calendars"]:
        assert period["pph21"] is None and period["bpjs"] is None
        assert period["final_net_pay"] is None and period["taxable_gross"] is None
    assert result["source_mode"] == "SYNTHETIC" and result["mode"] == "DRAFT_SYNTHETIC"
    assert result["production_authorized"] is result["can_calculate_real_gmi"] is False
    assert result["official_calculation_source"] is None


def test_outsource_sample_unpaid_loan_ewa_and_thr_separate_from_earnings():
    payload = draft("OUTSOURCE")
    payload.update(scheduled_days="20", unpaid_days="1", loan="250000",
                   ewa_allocation="500000", thr_allocation="1000000")
    line(payload, "THR")["value"] = "1000000"
    for result in preview_design(payload)["calendars"]:
        assert result["cash_gross"] == "5000000"
        assert result["unpaid_deduction"] == "200000"
        assert result["known_deductions"] == "450000"
        assert result["prior_payment_allocations"] == "1500000"
        assert result["cash_before_statutory"] == "3050000"


def test_daily_does_not_deduct_unpaid_from_base_twice():
    payload = draft()
    payload.update(wage_basis="DAILY", payable_days="22", unpaid_days="4")
    line(payload, "BASE").update(value="100000", method="PAYABLE_DAY")
    for result in preview_design(payload)["calendars"]:
        assert result["cash_gross"] == result["cash_before_statutory"] == "2200000"
        assert result["unpaid_deduction"] == "0"


def test_explicit_shift_allowance_and_monthly_joiner_use_distinct_units():
    payload = draft()
    payload.update(employment_start="2026-09-16", payable_shifts="10")
    line(payload, "SHIFT_ALLOWANCE").update(value="10000", method="PAYABLE_SHIFT")
    line(payload, "BASE")["value"] = "3000000"
    cutoff, calendar = preview_design(payload)["calendars"]
    # Quantity inputs are explicit examples, not interpreted as real time entitlement.
    assert next(row for row in cutoff["components"] if row["code"] == "BASE")["amount"] == "0"
    assert next(row for row in calendar["components"] if row["code"] == "BASE")["amount"] == "1500000"
    assert next(row for row in calendar["components"] if row["code"] == "SHIFT_ALLOWANCE")["amount"] == "100000"


@pytest.mark.parametrize("period,cutoff_payday,calendar_end", [
    ("2027-02", "2027-02-26", "2027-02-28"),
    ("2028-02", "2028-02-29", "2028-02-29"),
    ("2026-12", "2026-12-30", "2026-12-31"),
])
def test_calendar_leap_year_and_february_substitution(period, cutoff_payday, calendar_end):
    payload = draft()
    payload["sample_period"] = period
    cutoff, calendar = preview_design(payload)["calendars"]
    assert cutoff["planned_payday"] == cutoff_payday
    assert calendar["period_end"] == calendar_end


def test_explicit_holiday_and_component_rounding_ignore_global_decimal_context():
    payload = draft()
    payload.update(holidays=["2026-10-09"], loan="0.5", other_deduction="0.5")
    with localcontext() as context:
        context.prec = 2
        cutoff, calendar = preview_design(payload)["calendars"]
    assert calendar["planned_payday"] == "2026-10-08"
    assert cutoff["known_deductions"] == "2"  # Each deduction rounded independently.


def test_presets_do_not_share_mutable_rules_or_become_production_policy():
    contract = design_contract()
    contract["presets"]["HEAD_OFFICE"]["holidays"].append("2026-09-30")
    assert contract["presets"]["OUTSOURCE"]["holidays"] == []
    assert len(contract["components"]) == 27
    assert not contract["production_authorized"]


@pytest.mark.parametrize("key,value", [
    ("sample_period", "2026-13"), ("sample_period", "26-09"), ("sample_period", "0000-09"),
    ("preset", "UNKNOWN"), ("wage_basis", "HOURLY"), ("absence_basis", "GUESS"),
    ("scheduled_days", "0"), ("unpaid_days", "367"), ("loan", "NaN"),
    ("loan", "Infinity"), ("loan", "-1"), ("loan", 100), ("loan", "1e5"),
    ("loan", "1000000000001"), ("employment_start", "20260901"),
    ("employment_end", False), ("holidays", None), ("holidays", ["2026-02-30"]),
])
def test_invalid_configuration_is_rejected_without_fabricating_pay(key, value):
    payload = draft()
    payload[key] = value
    with pytest.raises(ValueError):
        preview_design(payload)


@pytest.mark.parametrize("issue", ["duplicate", "missing", "noncash", "invalid_method",
                                 "wrong_basis", "special_prorata", "unknown_field", "negative"])
def test_invalid_component_catalog_and_method_rejected(issue):
    payload = draft()
    if issue == "duplicate":
        payload["components"][-1] = deepcopy(payload["components"][0])
    elif issue == "missing":
        payload["components"].pop()
    elif issue == "noncash":
        payload["components"][0]["code"] = "JHT_EMPLOYER"
    elif issue == "invalid_method":
        payload["components"][0]["method"] = "GUESS"
    elif issue == "wrong_basis":
        payload["wage_basis"] = "DAILY"
    elif issue == "special_prorata":
        line(payload, "THR")["method"] = "MONTHLY_PRORATA"
    elif issue == "unknown_field":
        payload["employee_id"] = 50500
    elif issue == "negative":
        payload["loan"] = "6000000"
    with pytest.raises(ValueError):
        preview_design(payload)


def test_unpaid_and_thr_allocation_bounds_and_dates():
    payload = draft()
    payload["unpaid_days"] = "27"
    with pytest.raises(ValueError):
        preview_design(payload)
    payload = draft()
    payload["thr_allocation"] = "1"
    with pytest.raises(ValueError):
        preview_design(payload)
    payload.update(thr_allocation="0", employment_start="2026-09-15", employment_end="2026-09-01")
    with pytest.raises(ValueError):
        preview_design(payload)


def request_preview(application, actor, *, method="GET", payload=None):
    with application.test_request_context("/api/payroll/design-preview", method=method, json=payload):
        p.session["user"] = {"tenant_id": actor.tenant_id}
        return application.make_response(application.view_functions["payroll_design_preview"]())


def test_preview_http_reads_only_access_context_and_does_not_change_payroll(payroll, monkeypatch):
    application, actor, _, _ = payroll
    conn = p._db_connect()
    try:
        before = {table: conn.execute(f"SELECT * FROM {table}").fetchall()
                  for table in ("payroll", "payroll_employee_profiles", "timesheets", "overtime_period_locks")}
        # The real access guard reads tenants. Deny every operational source read
        # and every write, without replacing or bypassing that guard.
        original_connect = p._db_connect
        reads = set()

        def access_only_connect():
            guarded = original_connect()
            guarded.execute("PRAGMA query_only=ON")

            def authorize(action, table, column, database, trigger):
                if action == sqlite3.SQLITE_READ:
                    reads.add(table)
                    return sqlite3.SQLITE_OK if table in {"tenants", "sqlite_master"} else sqlite3.SQLITE_DENY
                return sqlite3.SQLITE_OK

            guarded.set_authorizer(authorize)
            return guarded

        monkeypatch.setattr(p, "_db_connect", access_only_connect)
        get = request_preview(application, actor)
        assert get.status_code == 200 and get.headers["Cache-Control"] == "no-store"
        result = request_preview(application, actor, method="POST", payload=draft("OUTSOURCE"))
        assert result.status_code == 200
        assert result.get_json()["data"]["source_mode"] == "SYNTHETIC"
        assert len(result.get_json()["data"]["calendars"]) == 2
        assert request_preview(application, actor, method="POST", payload={"site_id": 99999}).status_code == 422
        assert reads == {"tenants", "sqlite_master"}
        for table, rows in before.items():
            assert conn.execute(f"SELECT * FROM {table}").fetchall() == rows
    finally:
        conn.close()


def test_preview_http_permissions_tenant_and_payload_are_enforced(payroll, monkeypatch):
    application, actor, _, _ = payroll
    monkeypatch.setattr(p, "_tenant_user_has_permission", lambda user, permission: permission == "view_payroll")
    assert request_preview(application, actor, method="POST", payload=draft()).status_code == 200
    monkeypatch.setattr(p, "_tenant_user_has_permission", lambda *a: False)
    assert request_preview(application, actor).status_code == 403
    monkeypatch.setattr(p, "_tenant_user_has_permission", lambda *a: True)
    monkeypatch.setattr(p, "_current_user", lambda: None)
    assert request_preview(application, actor).status_code == 403
    unscoped = p.User(id=59998, email="design@test.local", role="hr_superadmin",
                      name="Synthetic", tier="enterprise")
    monkeypatch.setattr(p, "_current_user", lambda: unscoped)
    assert request_preview(application, actor).status_code == 403
