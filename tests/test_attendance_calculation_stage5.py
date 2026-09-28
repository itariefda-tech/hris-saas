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
                minimum_work_minutes, is_overnight, is_off_day, is_active, created_at,
                scope_type, site_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'SITE', ?)
            """,
            (50600, 50100, "Day Shift", "DAY", "08:00", "17:00", 10, 420, 0, 0, 1, now, 50300),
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
    work_mode_policy = conn.execute(
        """
        SELECT p.id, v.id AS version_id, v.*
        FROM work_mode_policies p
        JOIN work_mode_policy_versions v ON v.id = p.current_version_id
        WHERE p.tenant_id IS NULL AND p.key = 'ONSITE'
        """
    ).fetchone()
    versioned_policy = presensi._work_mode_policy_version_by_id_with_conn(
        conn,
        int(work_mode_policy["version_id"]),
    )
    work_mode_snapshot = json.dumps(
        presensi._work_mode_policy_snapshot(versioned_policy),
        ensure_ascii=True,
        sort_keys=True,
    )
    work_mode_provenance = json.dumps(
        {
            "strategy": "explicit_roster_policy_version",
            "authoritative_source": "work_mode_policy_versions",
            "policy_id": int(work_mode_policy["id"]),
            "policy_version_id": int(work_mode_policy["version_id"]),
            "source": "test_fixture",
            "fallback_used": False,
            "legacy_sources_consulted": [],
            "resolved_at": now,
        },
        ensure_ascii=True,
        sort_keys=True,
    )
    conn.executemany(
        """
        INSERT INTO employee_rosters (
            tenant_id, employee_id, employee_user_id, assignment_id,
            client_id, site_id, shift_id, work_mode_policy_id,
            work_mode_policy_version_id, work_mode, work_mode_policy_snapshot,
            work_mode_resolution_provenance, published_at, roster_date,
            status, source, created_at
        ) VALUES (50100, 50500, 50400, 50700, 50200, 50300,
                  50600, ?, ?, 'ONSITE', ?, ?, ?, ?,
                  'scheduled', 'test_fixture', ?)
        """,
        [
            (
                int(work_mode_policy["id"]),
                int(work_mode_policy["version_id"]),
                work_mode_snapshot,
                work_mode_provenance,
                now,
                roster_date,
                now,
            )
            for roster_date in sorted(roster_dates)
        ],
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


def _seed_stage5_attendance_events(conn):
    context = presensi._resolve_attendance_context_with_conn(conn, employee_id=50500, work_date="2026-07-18")
    for payload in (
        {"action": "checkin", "event_source": "self_service", "event_time": "2026-07-18 08:05:00", "work_date": "2026-07-18"},
        {"action": "checkout", "event_source": "self_service", "event_time": "2026-07-18 17:00:00", "work_date": "2026-07-18"},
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


def test_ds1_canonical_attendance_appends_versions(tmp_path, monkeypatch):
    db_path = tmp_path / "attendance_calc_ds1_append.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()

    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        _seed_stage5_attendance_events(conn)
        conn.commit()
    finally:
        conn.close()

    first = presensi._canonical_attendance_calculation_run(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-18",
        final=True,
    )
    second = presensi._canonical_attendance_calculation_run(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-18",
        final=True,
    )

    assert first["ready_for_ds1"] is True
    assert first["days"][0]["calculation_version"] == presensi.ATTENDANCE_CANONICAL_CALCULATION_VERSION
    assert first["days"][0]["result_version"] == 1
    assert first["days"][0]["status"] == "present"
    assert first["days"][0]["lifecycle_status"] == "final"
    assert second["days"][0]["result_version"] == 2

    conn = presensi._db_connect()
    try:
        rows = conn.execute(
            """
            SELECT result_version, status, lifecycle_status, is_active
            FROM attendance_calculations
            ORDER BY result_version
            """
        ).fetchall()
    finally:
        conn.close()
    assert [(row["result_version"], row["status"], row["lifecycle_status"], row["is_active"]) for row in rows] == [
        (1, "present", "final", 0),
        (2, "present", "final", 1),
    ]


def test_ds1_locked_attendance_requires_reopen_reason(tmp_path, monkeypatch):
    db_path = tmp_path / "attendance_calc_ds1_lock.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()

    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        _seed_stage5_attendance_events(conn)
        conn.commit()
    finally:
        conn.close()

    locked = presensi._canonical_attendance_calculation_run(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-18",
        lock=True,
    )
    blocked = presensi._canonical_attendance_calculation_run(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-18",
    )
    reopened = presensi._canonical_attendance_calculation_run(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-18",
        reopen_reason="approved correction recalculation",
    )

    assert locked["days"][0]["lifecycle_status"] == "locked"
    assert blocked["ready_for_ds1"] is False
    assert blocked["blockers"][0]["code"] == "locked_attendance_calculation"
    assert reopened["ready_for_ds1"] is True
    assert reopened["days"][0]["result_version"] == 2
    assert reopened["days"][0]["reopened_from_id"] == locked["days"][0]["id"]
    assert reopened["days"][0]["reopen_reason"] == "approved correction recalculation"


def test_ds1_canonical_attendance_fails_closed_on_day_blocker(tmp_path, monkeypatch):
    db_path = tmp_path / "attendance_calc_ds1_blocker.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()

    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        conn.commit()
    finally:
        conn.close()

    payload = presensi._canonical_attendance_calculation_run(
        employee_id=50500,
        start_date="2026-08-20",
        end_date="2026-08-20",
    )

    assert payload["ready_for_ds1"] is False
    assert payload["persisted"] is False
    assert any(blocker["code"] in {"schedule_unresolved", "shift_unresolved"} for blocker in payload["blockers"])


def test_ds1_canonical_attendance_cli_outputs_json(tmp_path, monkeypatch):
    db_path = tmp_path / "attendance_calc_ds1_cli.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()

    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        _seed_stage5_attendance_events(conn)
        conn.commit()
    finally:
        conn.close()

    runner = presensi.create_app().test_cli_runner()
    result = runner.invoke(
        args=[
            "attendance-calculation-canonical-run",
            "--employee-id",
            "50500",
            "--start-date",
            "2026-07-18",
            "--end-date",
            "2026-07-18",
            "--final",
            "--json-output",
        ]
    )

    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload["ready_for_ds1"] is True
    assert payload["days"][0]["lifecycle_status"] == "final"
    assert payload["days"][0]["calculation_version"] == presensi.ATTENDANCE_CANONICAL_CALCULATION_VERSION


def test_ds2_attendance_policy_fixed_break_is_deducted(tmp_path, monkeypatch):
    db_path = tmp_path / "attendance_calc_ds2_fixed_break.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()

    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        presensi._ensure_attendance_rule_schema(conn)
        conn.execute(
            """
            INSERT INTO employee_capability_attendance_rules (
                tenant_id, scope_type, site_id, shift_id, effective_from,
                break_type, break_minutes, break_paid, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (50100, "SITE", 50300, 50600, "2026-07-01", "fixed", 60, 0, presensi._now_ts()),
        )
        _seed_stage5_attendance_events(conn)
        conn.commit()
    finally:
        conn.close()

    payload = presensi._canonical_attendance_calculation_run(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-18",
        final=True,
    )
    day = payload["days"][0]

    assert day["ready_for_ds1"] if "ready_for_ds1" in day else payload["ready_for_ds1"]
    assert day["break_minutes"] == 60
    assert day["gross_work_minutes"] == 535
    assert day["net_work_minutes"] == 475
    assert day["work_plan_snapshot"]["break_policy"]["source"] == "attendance_policy"
    assert day["work_plan_snapshot"]["break_policy"]["applied_minutes"] == 60


def test_ds2_event_based_break_caps_multiple_breaks(tmp_path, monkeypatch):
    db_path = tmp_path / "attendance_calc_ds2_event_break.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()

    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        presensi._ensure_attendance_rule_schema(conn)
        conn.execute(
            """
            INSERT INTO employee_capability_attendance_rules (
                tenant_id, scope_type, site_id, shift_id, effective_from,
                break_type, break_min_minutes, break_max_minutes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (50100, "SITE", 50300, 50600, "2026-07-01", "event_based", 30, 45, presensi._now_ts()),
        )
        context = presensi._resolve_attendance_context_with_conn(conn, employee_id=50500, work_date="2026-07-18")
        for payload in (
            {"action": "checkin", "event_source": "self_service", "event_time": "2026-07-18 08:00:00", "work_date": "2026-07-18"},
            {"action": "break_start", "event_source": "self_service", "event_time": "2026-07-18 12:00:00", "work_date": "2026-07-18"},
            {"action": "break_end", "event_source": "self_service", "event_time": "2026-07-18 12:20:00", "work_date": "2026-07-18"},
            {"action": "break_start", "event_source": "self_service", "event_time": "2026-07-18 15:00:00", "work_date": "2026-07-18"},
            {"action": "break_end", "event_source": "self_service", "event_time": "2026-07-18 15:40:00", "work_date": "2026-07-18"},
            {"action": "checkout", "event_source": "self_service", "event_time": "2026-07-18 17:00:00", "work_date": "2026-07-18"},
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

    payload = presensi._canonical_attendance_calculation_run(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-18",
    )

    assert payload["ready_for_ds1"] is True
    day = payload["days"][0]
    assert day["break_minutes"] == 45
    assert day["net_work_minutes"] == 495
    assert day["work_plan_snapshot"]["break_policy"]["break_type"] == "event_based"


def test_ds2_holiday_precedes_approved_leave(tmp_path, monkeypatch):
    db_path = tmp_path / "attendance_calc_ds2_holiday_leave.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()

    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        presensi._ensure_attendance_rule_schema(conn)
        conn.execute(
            """
            INSERT INTO holidays (
                tenant_id, client_id, site_id, holiday_date, name,
                holiday_type, pay_status, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (50100, 50200, 50300, "2026-07-18", "Founders Day", "company", "paid", "active", presensi._now_ts()),
        )
        conn.execute(
            """
            INSERT INTO leave_requests (
                employee_id, employee_user_id, assignment_id, employee_email, client_id, site_id,
                leave_type, date_from, date_to, reason, status, approved_at, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (50500, 50400, 50700, "stage5@test.local", 50200, 50300, "annual", "2026-07-18", "2026-07-18", "test", "approved", presensi._now_ts(), presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    payload = presensi._canonical_attendance_calculation_run(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-18",
    )
    day = payload["days"][0]

    assert day["status"] == "holiday"
    assert day["day_type"] == "holiday"
    assert day["precedence_source"] == "holidays"
    assert day["holiday_context"]["name"] == "Founders Day"
    assert day["leave_context"]["leave_type"] == "annual"


def test_ds2_approved_leave_precedes_rest_day_and_absence(tmp_path, monkeypatch):
    db_path = tmp_path / "attendance_calc_ds2_leave_rest.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()

    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        conn.execute("UPDATE shifts SET is_off_day = 1 WHERE id = 50600")
        conn.execute(
            """
            INSERT INTO leave_requests (
                employee_id, employee_user_id, assignment_id, employee_email, client_id, site_id,
                leave_type, date_from, date_to, reason, status, approved_at, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (50500, 50400, 50700, "stage5@test.local", 50200, 50300, "sick", "2026-07-18", "2026-07-18", "test", "approved", presensi._now_ts(), presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    payload = presensi._canonical_attendance_calculation_run(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-18",
    )
    day = payload["days"][0]

    assert day["status"] == "on_leave"
    assert day["day_type"] == "leave"
    assert day["precedence_source"] == "leave_requests"


def test_ds2_inactive_employee_precedes_holiday_and_leave(tmp_path, monkeypatch):
    db_path = tmp_path / "attendance_calc_ds2_inactive.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()

    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        presensi._ensure_attendance_rule_schema(conn)
        conn.execute("UPDATE employees SET is_active = 0 WHERE id = 50500")
        conn.execute(
            """
            INSERT INTO holidays (
                tenant_id, holiday_date, name, holiday_type, pay_status, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (50100, "2026-07-18", "Tenant Holiday", "public", "paid", "active", presensi._now_ts()),
        )
        conn.execute(
            """
            INSERT INTO leave_requests (
                employee_id, employee_user_id, assignment_id, employee_email, client_id, site_id,
                leave_type, date_from, date_to, reason, status, approved_at, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (50500, 50400, 50700, "stage5@test.local", 50200, 50300, "annual", "2026-07-18", "2026-07-18", "test", "approved", presensi._now_ts(), presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    payload = presensi._canonical_attendance_calculation_run(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-18",
    )
    day = payload["days"][0]

    assert day["status"] == "inactive_employee"
    assert day["day_type"] == "inactive_employee"
    assert day["precedence_source"] == "employees"
