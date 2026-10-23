from pathlib import Path

import pytest

import app as presensi
from tests.test_overtime_engine_ds4 import _prepare_ds4
from tests.test_payroll_source_ds5 import _day_cycle


def test_ds9_runtime_flags_cannot_restore_legacy_authority(tmp_path, monkeypatch):
    _timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)
    monkeypatch.setenv("ATTENDANCE_CANONICAL_WRITER_ENABLED", "0")
    monkeypatch.setenv("SHIFT_WORKMODE_PAYROLL_V2", "1")
    monkeypatch.setenv("PAYROLL_V2_DEFAULT_POLICY", "global_default")

    assert presensi._attendance_canonical_writer_enabled() is True
    assert presensi._shift_workmode_payroll_v2_enabled(actor.tenant_id) is False
    with pytest.raises(ValueError, match="legacy_payroll_v2_control_retired"):
        presensi._set_shift_workmode_payroll_v2_enabled(actor.tenant_id, True)
    with pytest.raises(ValueError, match="legacy_payroll_v2_control_retired"):
        presensi._set_payroll_v2_default_policy_mode(actor.tenant_id, "global_default")


def test_ds9_legacy_payroll_is_preview_or_read_only_only(tmp_path, monkeypatch):
    _timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)
    monkeypatch.setattr(presensi, "_resolve_pay_cycle", _day_cycle)

    preview = presensi._calculate_payroll("stage5@test.local", "2026-07", 5_000_000)
    assert preview["official_calculation_source"] == "legacy_preview_only"
    assert preview["persistable"] is False
    assert preview["retirement_contract_version"] == presensi.RETIREMENT_CONTRACT_VERSION

    with pytest.raises(ValueError, match="legacy_payroll_write_retired"):
        presensi._create_payroll_record(
            "stage5@test.local",
            "2026-07",
            5_000_000,
            require_canonical=False,
            actor=actor,
        )

    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO payroll (
                employee_id, employee_email, period, salary_base, total_gaji,
                official_calculation_source, status, created_at
            ) VALUES (50500, 'stage5@test.local', '2026-06', 5000000, 5000000,
                      'work_plan', 'draft', ?)
            """,
            (presensi._now_ts(),),
        )
        payroll_id = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
        conn.commit()
    finally:
        conn.close()
    historical = presensi._get_payroll_by_id(payroll_id)
    assert historical["is_historical_legacy"] is True
    assert historical["read_only"] is True
    before = presensi._get_payroll_by_id(payroll_id)
    with pytest.raises(ValueError, match="canonical_payroll_authority_required"):
        presensi._update_payroll_adjustments(payroll_id, 0, 0)
    assert presensi._get_payroll_by_id(payroll_id) == before


def test_ds9_controls_are_gone_and_contract_is_documented(tmp_path, monkeypatch):
    _timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)
    monkeypatch.setattr(presensi, "_current_user", lambda: actor)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    client = flask_app.test_client()
    with client.session_transaction() as session:
        session["csrf_token"] = "ds9-csrf"
        session["user"] = {
            # Keep the route-contract test independent from the dashboard's
            # persisted-login refresh/redirect behavior.
            "id": 0,
            "email": actor.email,
            "name": actor.name,
            "role": actor.role,
            "tenant_id": actor.tenant_id,
            "tier": actor.tier,
        }

    form = {"csrf_token": "ds9-csrf"}
    for route in (
        "toggle", "default-policy", "pilot-runbook", "sync-schedules",
    ):
        assert client.post(f"/dashboard/admin/settings/payroll-v2/{route}", data=form).status_code == 410

    report = presensi._legacy_retirement_report()
    assert report["contract_version"] == presensi.RETIREMENT_CONTRACT_VERSION
    assert report["ready_for_ds9"] is True
    assert report["official_source"] == "approved_timesheet_and_overtime"

    root = Path(presensi.__file__).resolve().parent
    contract = (root / "docs/04-DECISIONS/ADR-005-attendance-payroll-authority.md").read_text(encoding="utf-8")
    settings = (root / "templates/dashboard/admin_settings.html").read_text(encoding="utf-8")
    assert "ds9.legacy_retirement.v1" in contract
    assert "data-canonical-payroll-authority" in settings
    assert "{% if false %}{# DS-9 archived Payroll V2 controls" in settings
