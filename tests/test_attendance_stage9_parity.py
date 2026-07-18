import app as presensi
from tests.test_attendance_calculation_stage5 import _seed_stage5_base


def _stage9_setup(tmp_path, monkeypatch):
    db_path = tmp_path / "attendance_stage9_parity.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        context = presensi._resolve_attendance_context_with_conn(conn, employee_id=50500, work_date="2026-07-18")
        for payload in (
            {"action": "checkin", "event_source": "self_service", "event_time": "2026-07-18 08:16:00", "work_date": "2026-07-18"},
            {"action": "checkout", "event_source": "self_service", "event_time": "2026-07-18 17:05:00", "work_date": "2026-07-18"},
            {"action": "checkin", "event_source": "self_service", "event_time": "2026-07-19 08:00:00", "work_date": "2026-07-19"},
        ):
            event = presensi._attendance_event_contract_from_payload(payload, context=context)
            presensi._insert_attendance_event_contract_with_conn(conn, event)
        for attendance in (
            ("2026-07-18", "08:16", "checkin", "2026-07-18 08:16:00"),
            ("2026-07-18", "17:05", "checkout", "2026-07-18 17:05:00"),
            ("2026-07-19", "08:00", "checkin", "2026-07-19 08:00:00"),
        ):
            conn.execute(
                """
                INSERT INTO attendance (
                    tenant_id, employee_id, client_id, branch_id, assignment_id, site_id,
                    employee_name, employee_email, date, time, action, method, source, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    50100,
                    50500,
                    50200,
                    50300,
                    50700,
                    50300,
                    "Stage5 Worker",
                    "stage5@test.local",
                    attendance[0],
                    attendance[1],
                    attendance[2],
                    "gps",
                    "stage9_test",
                    attendance[3],
                ),
            )
        conn.commit()
    finally:
        conn.close()
    return db_path


def test_stage9_parity_checklist_compares_report_payroll_and_stage8_contract(tmp_path, monkeypatch):
    _stage9_setup(tmp_path, monkeypatch)

    payload = presensi._attendance_stage9_parity_checklist(
        employee_id=50500,
        period="2026-07",
    )
    sections = {section["section"]: section for section in payload["checks"]}
    report_items = {item["key"]: item for item in sections["attendance_report"]["items"]}
    payroll_items = {item["key"]: item for item in sections["payroll"]["items"]}
    cutover_items = {item["key"]: item for item in sections["cutover_guard"]["items"]}

    assert payload["ready_for_handover"] is True
    assert payload["official_report_payroll_cutover"] is False
    assert payload["employee"]["employee_id"] == 50500
    assert report_items["attendance_report_present_days"]["match"] is True
    assert report_items["attendance_report_late_days"]["match"] is True
    assert payroll_items["payroll_attendance_days"]["match"] is True
    assert payroll_items["payroll_late_days"]["match"] is True
    assert payroll_items["payroll_absent_days"]["match"] is True
    assert cutover_items["official_report_payroll_cutover"]["match"] is True
    assert cutover_items["stage8_dry_run_only"]["match"] is True


def test_stage9_cli_auto_picks_canonical_employee(tmp_path, monkeypatch):
    _stage9_setup(tmp_path, monkeypatch)

    result = presensi.create_app().test_cli_runner().invoke(
        args=[
            "attendance-stage9-parity-checklist",
            "--period",
            "2026-07",
            "--json-output",
        ]
    )

    assert result.exit_code == 0
    assert '"stage": "STAGE 9"' in result.output
    assert '"employee_id": 50500' in result.output
    assert '"official_report_payroll_cutover": false' in result.output
