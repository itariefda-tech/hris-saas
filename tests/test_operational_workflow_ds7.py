import app as presensi
from tests.test_overtime_engine_ds4 import _actor, _prepare_ds4
from tests.test_payroll_source_ds5 import _day_cycle


def test_ds7_prepare_batch_is_idempotent_and_never_approves(tmp_path, monkeypatch):
    timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)

    first = presensi._run_canonical_workflow_batch(
        batch_key="ds7-prepare-001",
        stage="prepare",
        employee_ids=[50500],
        period_start="2026-07-18",
        period_end="2026-07-18",
        actor=actor,
    )
    replay = presensi._run_canonical_workflow_batch(
        batch_key="ds7-prepare-001",
        stage="prepare",
        employee_ids=[50500],
        period_start="2026-07-18",
        period_end="2026-07-18",
        actor=actor,
    )

    assert first["status"] == "completed"
    assert first["succeeded_count"] == 1
    assert first["items"][0]["attempt_count"] == 1
    assert first["items"][0]["result"]["timesheet_id"] == timesheet["id"]
    assert first["items"][0]["result"]["approval_bypassed"] is False
    assert replay["idempotent_replay"] is True
    assert replay["items"][0]["attempt_count"] == 1
    report = presensi._canonical_workflow_data_quality_report()
    assert report["contract_version"] == presensi.WORKFLOW_CONTRACT_VERSION
    assert report["ready_for_ds7"] is True


def test_ds7_failed_item_can_retry_without_reprocessing_success(tmp_path, monkeypatch):
    timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)
    monkeypatch.setattr(presensi, "_resolve_pay_cycle", _day_cycle)
    conn = presensi._db_connect()
    try:
        conn.execute("DELETE FROM payroll_employee_profiles WHERE employee_id = 50500")
        conn.commit()
    finally:
        conn.close()

    failed = presensi._run_canonical_workflow_batch(
        batch_key="ds7-payroll-001",
        stage="settle_payroll",
        employee_ids=[50500],
        period_start="2026-07-18",
        period_end="2026-07-18",
        payroll_period="2026-07",
        actor=actor,
    )
    assert failed["status"] == "failed"
    assert failed["items"][0]["last_error_code"] == "payroll_profile_salary_required"
    assert failed["items"][0]["attempt_count"] == 1

    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO payroll_employee_profiles (
                employee_id, client_id, site_id, salary_base, overtime_rate, created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (50500, 50200, 50300, 5_000_000, 100_000, presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    retried = presensi._run_canonical_workflow_batch(
        batch_key="ds7-payroll-001",
        stage="settle_payroll",
        employee_ids=[50500],
        period_start="2026-07-18",
        period_end="2026-07-18",
        payroll_period="2026-07",
        actor=actor,
        retry_failed=True,
    )

    assert retried["status"] == "completed"
    assert retried["items"][0]["attempt_count"] == 2
    assert retried["items"][0]["result"]["timesheet_id"] == timesheet["id"]
    assert retried["items"][0]["result"]["payroll_status"] == "draft"
    payroll = presensi._get_payroll_by_id(retried["items"][0]["result"]["payroll_id"])
    assert payroll["official_calculation_source"] == "approved_timesheet_and_overtime"
    assert payroll["status"] == "draft"


def test_ds7_batch_is_bounded_and_tenant_scoped(tmp_path, monkeypatch):
    _timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)

    try:
        presensi._run_canonical_workflow_batch(
            batch_key="ds7-cross-tenant",
            stage="prepare",
            employee_ids=[50500],
            period_start="2026-07-18",
            period_end="2026-07-18",
            actor=_actor(tenant_id=59999),
        )
        assert False, "cross-tenant batch should fail"
    except PermissionError as exc:
        assert str(exc) == "workflow_employee_tenant_scope_denied"

    try:
        presensi._run_canonical_workflow_batch(
            batch_key="ds7-too-large",
            stage="prepare",
            employee_ids=list(range(1, 102)),
            period_start="2026-07-18",
            period_end="2026-07-18",
            actor=actor,
        )
        assert False, "unbounded batch should fail"
    except ValueError as exc:
        assert str(exc) == "workflow_batch_employee_limit"
