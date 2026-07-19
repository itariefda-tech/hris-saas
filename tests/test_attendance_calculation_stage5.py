import json

import app as presensi


def _seed_stage5_base(conn):
    presensi._shift_r1h_install_legacy_test_contract_with_conn(conn)
    now = presensi._now_ts()
    conn.execute(
        """
        INSERT INTO tenants (id, name, slug, organization_type, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (50100, "Stage5 Tenant", "stage5-tenant", "outsourcing_workforce", "active", now),
    )
    conn.execute(
        """
        INSERT INTO clients (
            id, tenant_id, name, address, office_email, office_phone,
            pic_name, pic_title, pic_phone, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (50200, 50100, "Stage5 Client", "Jakarta", "client.stage5@test.local", "021", "PIC", "Ops", "0800", now),
    )
    conn.execute(
        """
        INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (50300, 50100, 50200, "Stage5 Site", "Asia/Jakarta", 1, now),
    )
    conn.execute(
        """
        INSERT INTO users (id, email, name, role, password_hash, is_active, tenant_id, client_id, site_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (50400, "stage5@test.local", "Stage5 Worker", "employee", "hash", 1, 50100, 50200, 50300, now),
    )
    conn.execute(
        """
        INSERT INTO employees (
            id, tenant_id, nik, name, email, no_hp, address, gender,
            status_nikah, is_active, client_id, site_id, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (50500, 50100, "NIK-STAGE5", "Stage5 Worker", "stage5@test.local", "0800", "Address", "M", "single", 1, 50200, 50300, now),
    )
    conn.execute(
        """
        INSERT INTO shifts (
            id, tenant_id, name, code, start_time, end_time, grace_minutes,
            minimum_work_minutes, is_overnight, is_off_day, is_active, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (50600, 50100, "Day Shift", "DAY", "08:00", "17:00", 10, 420, 0, 0, 1, now),
    )
    conn.execute(
        """
        INSERT INTO assignments (
            id, tenant_id, employee_user_id, employee_id, client_id, site_id, branch_id,
            shift_id, start_date, status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (50700, 50100, 50400, 50500, 50200, 50300, 50300, 50600, "2026-07-01", "ACTIVE", now),
    )
    conn.execute(
        """
        INSERT INTO site_shift_availability (tenant_id, site_id, shift_id, is_default, is_active, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (50100, 50300, 50600, 1, 1, now),
    )
    roster_dates = {"2026-07-18", presensi._today_key()}
    conn.executemany(
        """
        INSERT INTO employee_rosters (
            tenant_id, employee_id, employee_user_id, assignment_id,
            client_id, site_id, shift_id, work_mode, roster_date,
            status, source, created_at
        ) VALUES (50100, 50500, 50400, 50700, 50200, 50300,
                  50600, 'ONSITE', ?, 'scheduled', 'test_fixture', ?)
        """,
        [(roster_date, now) for roster_date in sorted(roster_dates)],
    )


def test_stage5_dry_run_calculates_from_attendance_events(tmp_path, monkeypatch):
    db_path = tmp_path / "attendance_calc_stage5.db"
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
            {"action": "checkin", "event_source": "self_service", "event_time": "2026-07-18 08:20:00", "work_date": "2026-07-18"},
            {"action": "checkout", "event_source": "self_service", "event_time": "2026-07-18 17:05:00", "work_date": "2026-07-18"},
        ):
            event = presensi._attendance_event_contract_from_payload(payload, context=context)
            conn.execute(
                """
                INSERT INTO attendance_events (
                    idempotency_key, tenant_id, employee_id, employee_user_id, employee_email,
                    assignment_id, client_id, site_id, event_type, event_source, event_time,
                    work_date, timezone, raw_payload_json, context_snapshot_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event["idempotency_key"],
                    event["tenant_id"],
                    event["employee_id"],
                    event["employee_user_id"],
                    event["employee_email"],
                    event["assignment_id"],
                    event["client_id"],
                    event["site_id"],
                    event["event_type"],
                    event["event_source"],
                    event["event_time"],
                    event["work_date"],
                    event["timezone"],
                    event["raw_payload_json"],
                    event["context_snapshot_json"],
                    event["created_at"],
                ),
            )
        conn.commit()
    finally:
        conn.close()

    payload = presensi._attendance_calculation_dry_run(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-18",
    )
    day = payload["days"][0]

    assert payload["ready_for_stage5"] is True
    assert day["source_system"] == "attendance_events"
    assert day["status"] == "late"
    assert day["actual_checkin"] == "08:16"
    assert day["actual_checkout"] == "17:05"
    assert day["late_minutes"] == 6
    assert day["gross_work_minutes"] == 529
    assert day["net_work_minutes"] == 529
    assert day["multiple_punch_policy"] == "earliest_checkin_latest_checkout"
    assert any(warning["code"] == "multiple_punches" for warning in day["warnings"])


def test_stage5_dry_run_handles_overnight_and_persist(tmp_path, monkeypatch):
    db_path = tmp_path / "attendance_calc_stage5_overnight.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()

    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        conn.execute("UPDATE shifts SET start_time = '20:00', end_time = '04:00', is_overnight = 1 WHERE id = 50600")
        context = presensi._resolve_attendance_context_with_conn(conn, employee_id=50500, work_date="2026-07-18")
        for payload in (
            {"action": "checkin", "event_source": "device", "event_time": "2026-07-18 20:00:00", "work_date": "2026-07-18"},
            {"action": "checkout", "event_source": "device", "event_time": "2026-07-19 03:50:00", "work_date": "2026-07-18"},
        ):
            event = presensi._attendance_event_contract_from_payload(payload, context=context)
            conn.execute(
                """
                INSERT INTO attendance_events (
                    idempotency_key, tenant_id, employee_id, employee_user_id, employee_email,
                    assignment_id, client_id, site_id, event_type, event_source, event_time,
                    work_date, raw_payload_json, context_snapshot_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event["idempotency_key"],
                    event["tenant_id"],
                    event["employee_id"],
                    event["employee_user_id"],
                    event["employee_email"],
                    event["assignment_id"],
                    event["client_id"],
                    event["site_id"],
                    event["event_type"],
                    event["event_source"],
                    event["event_time"],
                    event["work_date"],
                    event["raw_payload_json"],
                    event["context_snapshot_json"],
                    event["created_at"],
                ),
            )
        conn.commit()
    finally:
        conn.close()

    payload = presensi._attendance_calculation_dry_run(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-18",
        persist=True,
    )
    day = payload["days"][0]

    assert day["is_overnight"] is True
    assert day["status"] == "early_checkout"
    assert day["gross_work_minutes"] == 470
    assert day["early_checkout_minutes"] == 10

    conn = presensi._db_connect()
    try:
        row = conn.execute("SELECT result_json FROM attendance_calculation_dry_runs WHERE calculation_key = ?", (day["calculation_key"],)).fetchone()
        assert row is not None
        assert json.loads(row["result_json"])["status"] == "early_checkout"
    finally:
        conn.close()


def test_stage5_dry_run_falls_back_to_legacy_attendance(tmp_path, monkeypatch):
    db_path = tmp_path / "attendance_calc_stage5_legacy.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()

    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        conn.execute(
            """
            INSERT INTO attendance (
                tenant_id, employee_id, client_id, branch_id, employee_name, employee_email,
                date, time, action, method, source, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (50100, 50500, 50200, 50300, "Stage5 Worker", "stage5@test.local", "2026-07-18", "08:00", "checkin", "gps", "test", presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    payload = presensi._attendance_calculation_dry_run(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-18",
    )
    day = payload["days"][0]

    assert day["source_system"] == "legacy_attendance"
    assert day["status"] == "missing_checkout"
    assert any(warning["code"] == "legacy_source" for warning in day["warnings"])
