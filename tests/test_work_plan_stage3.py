import json

import pytest

import app as presensi


@pytest.fixture()
def work_plan_db(tmp_path, monkeypatch):
    db_path = tmp_path / "work_plan_stage3.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    return db_path


def _seed_work_plan_base(
    conn,
    *,
    user_id=10100,
    employee_id=10200,
    tenant_id=10300,
    client_id=10400,
    site_id=10500,
    assignment_id=10600,
    shift_id=10700,
    email="work.plan.stage3@test.local",
):
    presensi._shift_r1h_install_legacy_test_contract_with_conn(conn)
    now = presensi._now_ts()
    conn.execute(
        """
        INSERT INTO tenants (id, name, slug, organization_type, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (tenant_id, "Work Plan Stage3 Tenant", f"work-plan-stage3-{tenant_id}", "outsourcing_workforce", "active", now),
    )
    conn.execute(
        """
        INSERT INTO clients (
            id, tenant_id, name, address, office_email, office_phone,
            pic_name, pic_title, pic_phone, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (client_id, tenant_id, "Stage3 Client", "Jakarta", "client@test.local", "021", "PIC", "Ops", "0800", now),
    )
    conn.execute(
        """
        INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (site_id, tenant_id, client_id, "Stage3 Site", "Asia/Jakarta", 1, now),
    )
    conn.execute(
        """
        INSERT INTO users (id, email, name, role, password_hash, is_active, tenant_id, client_id, site_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (user_id, email, "Work Plan Employee", "employee", "hash", 1, tenant_id, client_id, site_id, now),
    )
    conn.execute(
        """
        INSERT INTO employees (
            id, tenant_id, nik, name, email, no_hp, address, gender,
            status_nikah, is_active, client_id, site_id, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (employee_id, tenant_id, f"NIK-{employee_id}", "Work Plan Employee", email, "080000", "Address", "M", "single", 1, client_id, site_id, now),
    )
    conn.execute(
        """
        INSERT INTO shifts (
            id, tenant_id, name, code, start_time, end_time, grace_minutes,
            minimum_work_minutes, is_overnight, is_off_day, is_active, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (shift_id, tenant_id, "Night Shift", "NIGHT", "20:00", "04:00", 10, 420, 1, 0, 1, now),
    )
    conn.execute(
        """
        INSERT INTO site_shift_availability (tenant_id, site_id, shift_id, is_default, is_active, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (tenant_id, site_id, shift_id, 1, 1, now),
    )
    conn.execute(
        """
        INSERT INTO assignments (
            id, tenant_id, employee_user_id, employee_id, client_id, site_id, branch_id,
            shift_id, start_date, status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (assignment_id, tenant_id, user_id, employee_id, client_id, site_id, site_id, shift_id, "2026-07-01", "ACTIVE", now),
    )


def _onsite_policy_id(tenant_id=10300):
    conn = presensi._db_connect()
    try:
        row = conn.execute(
            """
            SELECT id
            FROM work_mode_policies
            WHERE key = 'ONSITE'
              AND is_active = 1
              AND (tenant_id = ? OR tenant_id IS NULL)
            ORDER BY CASE WHEN tenant_id = ? THEN 0 ELSE 1 END, id
            LIMIT 1
            """,
            (tenant_id, tenant_id),
        ).fetchone()
        assert row is not None
        return int(row["id"])
    finally:
        conn.close()


def test_stage3_roster_upsert_fills_employee_id_and_contract(work_plan_db):
    conn = presensi._db_connect()
    try:
        _seed_work_plan_base(conn)
        conn.commit()
    finally:
        conn.close()

    payload, error = presensi._roster_payload_from_values(
        assignment_id=10600,
        roster_date="2026-07-18",
        shift_id=10700,
        work_mode_policy_id=_onsite_policy_id(),
        source="stage3_test",
    )
    assert error is None
    assert payload["employee_id"] == 10200

    roster_id = presensi._upsert_employee_roster(payload)

    conn = presensi._db_connect()
    try:
        row = conn.execute("SELECT employee_id, employee_user_id FROM employee_rosters WHERE id = ?", (roster_id,)).fetchone()
        plan = presensi._resolve_employee_work_plan_context_with_conn(
            conn,
            employee_id=10200,
            date_key="2026-07-18",
        )
        contract = plan["contract"]

        assert row["employee_id"] == 10200
        assert row["employee_user_id"] == 10100
        assert plan["source"] == "roster"
        assert plan["employee_id"] == 10200
        assert contract["ready"] is True
        assert contract["timezone"] == "Asia/Jakarta"
        assert contract["is_overnight"] is True
        assert contract["break_policy"]["status"] == "not_configured"
        assert contract["calendar_policy"]["status"] == "not_configured"
    finally:
        conn.close()


def test_stage3_roster_rejects_canonical_employee_overlap(work_plan_db):
    conn = presensi._db_connect()
    try:
        _seed_work_plan_base(conn)
        now = presensi._now_ts()
        conn.execute(
            """
            INSERT INTO users (id, email, name, role, password_hash, is_active, tenant_id, client_id, site_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (10101, "work.plan.alt@test.local", "Alt Account", "employee", "hash", 1, 10300, 10400, 10500, now),
        )
        conn.execute(
            """
            INSERT INTO assignments (
                id, tenant_id, employee_user_id, employee_id, client_id, site_id, branch_id,
                shift_id, start_date, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (10601, 10300, 10101, 10200, 10400, 10500, 10500, 10700, "2026-07-01", "ACTIVE", now),
        )
        conn.commit()
    finally:
        conn.close()

    policy_id = _onsite_policy_id()
    first, error = presensi._roster_payload_from_values(
        assignment_id=10600,
        roster_date="2026-07-18",
        shift_id=10700,
        work_mode_policy_id=policy_id,
    )
    assert error is None
    presensi._upsert_employee_roster(first)
    second, error = presensi._roster_payload_from_values(
        assignment_id=10601,
        roster_date="2026-07-18",
        shift_id=10700,
        work_mode_policy_id=policy_id,
    )
    assert error is None

    with pytest.raises(ValueError, match="canonical employee"):
        presensi._upsert_employee_roster(second)


def test_stage3_work_plan_report_detects_roster_assignment_scope_mismatch(work_plan_db):
    conn = presensi._db_connect()
    try:
        _seed_work_plan_base(conn)
        conn.execute(
            """
            INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (99999, 10300, 10400, "Other Stage3 Site", "Asia/Jakarta", 1, presensi._now_ts()),
        )
        conn.execute(
            """
            INSERT INTO employee_rosters (
                tenant_id, employee_id, employee_user_id, assignment_id, client_id, site_id,
                shift_id, work_mode, roster_date, status, source, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (10300, 10200, 10100, 10600, 10400, 99999, 10700, "ONSITE", "2026-07-18", "scheduled", "bad_fixture", presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    result = presensi.create_app().test_cli_runner().invoke(
        args=["work-plan-data-quality-report", "--json-output"]
    )

    assert result.exit_code == 1
    payload = json.loads(result.output)
    checks = {check["key"]: check for check in payload["checks"]}
    assert checks["roster_assignment_scope_mismatch"]["count"] == 1
    assert payload["ready_for_stage3"] is False


def test_stage3_work_plan_report_keeps_employee_schedules_supporting_source(work_plan_db):
    conn = presensi._db_connect()
    try:
        _seed_work_plan_base(conn)
        conn.execute(
            """
            INSERT INTO employee_schedules (
                employee_id, client_id, site_id, shift_name, schedule_date,
                start_time, end_time, status, created_by, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (10100, 10400, 10500, "Legacy Schedule", "2026-07-18", "09:00", "17:00", "scheduled", 10100, presensi._now_ts()),
        )
        conn.commit()

        payload = presensi._work_plan_data_quality_report(sample_limit=5)
        checks = {check["key"]: check for check in payload["checks"]}

        assert payload["blocker_count"] == 0
        assert checks["employee_schedules_supporting_source"]["count"] == 1
        assert checks["employee_schedules_supporting_source"]["rows"][0]["schedule_count"] == 1
    finally:
        conn.close()
