import app as presensi
from tests.test_attendance_calculation_stage5 import _seed_stage5_base


def _stage8_setup(tmp_path, monkeypatch):
    db_path = tmp_path / "attendance_downstream_stage8.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        context = presensi._resolve_attendance_context_with_conn(
            conn,
            employee_id=50500,
            work_date="2026-07-18",
        )
        for payload in (
            {"action": "checkin", "event_source": "self_service", "event_time": "2026-07-18 08:16:00", "work_date": "2026-07-18"},
            {"action": "checkout", "event_source": "self_service", "event_time": "2026-07-18 17:05:00", "work_date": "2026-07-18"},
            {"action": "checkin", "event_source": "self_service", "event_time": "2026-07-19 08:00:00", "work_date": "2026-07-19"},
        ):
            event = presensi._attendance_event_contract_from_payload(payload, context=context)
            presensi._insert_attendance_event_contract_with_conn(conn, event)
        conn.commit()
    finally:
        conn.close()
    return db_path


def test_stage8_downstream_contract_maps_calculation_to_summary_and_payroll(tmp_path, monkeypatch):
    _stage8_setup(tmp_path, monkeypatch)

    payload = presensi._attendance_downstream_output_contract(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-19",
    )
    summary = payload["attendance_summary_contract"]
    payroll_input = payload["payroll_input_contract"]

    assert payload["ready_for_stage8"] is True
    assert payload["dry_run_only"] is True
    assert payload["official_report_payroll_cutover"] is False
    assert payload["no_payroll_rebuild"] is True
    assert summary["scheduled_work_days"] == 2
    assert summary["present_days"] == 2
    assert summary["late_days"] == 1
    assert summary["late_minutes"] == 6
    assert summary["missing_punch_days"] == 1
    assert summary["net_work_minutes"] == 529
    assert summary["source_summary"]["attendance_events"] == 2
    assert payroll_input["attendance_days"] == 2
    assert payroll_input["working_days"] == 2
    assert payroll_input["candidate_calculation_source"] == "attendance_downstream_contract"
    assert payroll_input["official_calculation_source"] == "existing_payroll_path"
    assert payroll_input["official_report_payroll_cutover"] is False


def test_stage8_csv_export_contract_preserves_legacy_metadata(tmp_path, monkeypatch):
    _stage8_setup(tmp_path, monkeypatch)

    payload = presensi._attendance_downstream_output_contract(
        employee_email="stage5@test.local",
        start_date="2026-07-18",
        end_date="2026-07-18",
    )
    csv_contract = payload["csv_export_contract"]

    assert csv_contract["compatible_with_existing_exports"] is True
    assert "calculation_version" in csv_contract["required_metadata_columns"]
    assert "source_system" in csv_contract["required_metadata_columns"]
    assert {"employee_email", "date", "time", "action", "method"} <= set(csv_contract["legacy_columns_preserved"])


def test_stage8_cli_report_outputs_read_only_contract(tmp_path, monkeypatch):
    _stage8_setup(tmp_path, monkeypatch)

    result = presensi.create_app().test_cli_runner().invoke(
        args=[
            "attendance-downstream-contract-report",
            "--employee-id",
            "50500",
            "--start-date",
            "2026-07-18",
            "--end-date",
            "2026-07-18",
            "--json-output",
        ]
    )

    assert result.exit_code == 0
    assert '"stage": "STAGE 8"' in result.output
    assert '"dry_run_only": true' in result.output
    assert '"official_report_payroll_cutover": false' in result.output
