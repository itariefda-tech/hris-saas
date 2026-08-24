import json

import pytest

import app as presensi


@pytest.fixture()
def attendance_context_db(tmp_path, monkeypatch):
    db_path = tmp_path / "attendance_context.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    return db_path


def _seed_employee_assignment_pair(
    conn,
    *,
    user_id=9100,
    employee_id=9200,
    tenant_id=9300,
    client_id=9400,
    old_site_id=9500,
    new_site_id=9501,
    email="attendance.stage2@test.local",
):
    now = presensi._now_ts()
    conn.execute(
        """
        INSERT INTO tenants (id, name, slug, organization_type, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (tenant_id, "Attendance Stage2 Tenant", f"attendance-stage2-{tenant_id}", "outsourcing_workforce", "active", now),
    )
    conn.execute(
        """
        INSERT INTO clients (
            id, tenant_id, name, address, office_email, office_phone,
            pic_name, pic_title, pic_phone, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (client_id, tenant_id, "Stage2 Client", "Jakarta", "client@test.local", "021", "PIC", "Ops", "0800", now),
    )
    conn.execute(
        """
        INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?), (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            old_site_id,
            tenant_id,
            client_id,
            "Old Site",
            "Asia/Jakarta",
            1,
            now,
            new_site_id,
            tenant_id,
            client_id,
            "New Site",
            "Asia/Jakarta",
            1,
            now,
        ),
    )
    conn.execute(
        """
        INSERT INTO users (id, email, name, role, password_hash, is_active, tenant_id, client_id, site_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (user_id, email, "Attendance Worker", "employee", "hash", 1, tenant_id, client_id, new_site_id, now),
    )
    conn.execute(
        """
        INSERT INTO employees (
            id, tenant_id, nik, name, email, no_hp, address, gender,
            status_nikah, is_active, client_id, site_id, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (employee_id, tenant_id, f"NIK-{employee_id}", "Attendance Worker", email, "080000", "Address", "M", "single", 1, client_id, new_site_id, now),
    )
    conn.execute(
        """
        INSERT INTO assignments (
            id, tenant_id, employee_user_id, employee_id, client_id, site_id, branch_id,
            start_date, end_date, status, created_at
        ) VALUES
            (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?),
            (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            9600,
            tenant_id,
            user_id,
            employee_id,
            client_id,
            old_site_id,
            old_site_id,
            "2026-07-01",
            "2026-07-31",
            "ACTIVE",
            now,
            9601,
            tenant_id,
            user_id,
            employee_id,
            client_id,
            new_site_id,
            new_site_id,
            "2026-08-01",
            None,
            "ACTIVE",
            now,
        ),
    )


def test_stage2_attendance_context_resolves_canonical_employee_assignment_as_of_date(attendance_context_db):
    conn = presensi._db_connect()
    try:
        _seed_employee_assignment_pair(conn)
        conn.commit()

        july = presensi._resolve_attendance_context_with_conn(
            conn,
            employee_id=9200,
            user_id=9100,
            work_date="2026-07-18",
            tenant_id=9300,
            client_id=9400,
        )
        august = presensi._resolve_attendance_context_with_conn(
            conn,
            employee_id=9200,
            user_id=9100,
            work_date="2026-08-18",
            tenant_id=9300,
            client_id=9400,
        )

        assert july["ready"] is True
        assert july["identity"]["employee_id"] == 9200
        assert july["assignment"]["assignment_id"] == 9600
        assert july["site"]["id"] == 9500
        assert august["ready"] is True
        assert august["assignment"]["assignment_id"] == 9601
        assert august["site"]["id"] == 9501
    finally:
        conn.close()


def test_stage2_attendance_context_reports_scope_mismatch_without_writing(attendance_context_db):
    conn = presensi._db_connect()
    try:
        _seed_employee_assignment_pair(conn)
        conn.commit()

        before = conn.total_changes
        payload = presensi._resolve_attendance_context_with_conn(
            conn,
            employee_id=9200,
            user_id=9100,
            work_date="2026-08-18",
            tenant_id=9999,
            client_id=9400,
            site_id=9501,
        )
        after = conn.total_changes

        assert payload["ready"] is False
        assert {item["code"] for item in payload["blockers"]} == {"tenant_scope_mismatch"}
        assert after == before
    finally:
        conn.close()


def test_stage2_attendance_context_uses_assignment_account_link_not_email(attendance_context_db):
    conn = presensi._db_connect()
    try:
        _seed_employee_assignment_pair(conn)
        conn.commit()

        payload = presensi._resolve_attendance_context_with_conn(
            conn,
            user_id=9100,
            employee_email="wrong-email-must-not-resolve@test.local",
            work_date="2026-08-18",
        )

        assert payload["ready"] is True
        assert payload["identity"]["employee_id"] == 9200
        assert payload["identity"]["source"] == "employee_id"
        assert payload["assignment"]["assignment_id"] == 9601
    finally:
        conn.close()


def test_stage2_email_alone_cannot_establish_canonical_employee_identity(attendance_context_db):
    conn = presensi._db_connect()
    try:
        _seed_employee_assignment_pair(conn)
        conn.commit()

        identity = presensi._attendance_context_identity_with_conn(
            conn,
            employee_email="attendance.stage2@test.local",
        )

        assert identity["employee_id"] is None
        assert {item["code"] for item in identity["blockers"]} == {"employee_unresolved"}
    finally:
        conn.close()


def test_stage2_attendance_rejects_unlinked_login_account(attendance_context_db):
    conn = presensi._db_connect()
    try:
        _seed_employee_assignment_pair(conn)
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tenant_id, client_id, site_id, created_at
            ) VALUES (?, ?, ?, 'employee', 'hash', 1, ?, ?, ?, ?)
            """,
            (
                9101,
                "other-account@test.local",
                "Other Account",
                9300,
                9400,
                9501,
                presensi._now_ts(),
            ),
        )
        conn.commit()

        payload = presensi._resolve_attendance_context_with_conn(
            conn,
            employee_id=9200,
            user_id=9101,
            work_date="2026-08-18",
        )

        assert payload["ready"] is False
        assert "assignment_account_mismatch" in {
            item["code"] for item in payload["blockers"]
        }
    finally:
        conn.close()


def test_stage2_attendance_context_handles_rehire_gap_as_unresolved_then_new_assignment(attendance_context_db):
    conn = presensi._db_connect()
    try:
        _seed_employee_assignment_pair(conn, user_id=9110, employee_id=9210, tenant_id=9310, client_id=9410, old_site_id=9510, new_site_id=9511)
        conn.execute(
            """
            UPDATE assignments
            SET start_date = ?, end_date = ?
            WHERE id = ?
            """,
            ("2026-01-01", "2026-01-31", 9600),
        )
        conn.execute(
            """
            UPDATE assignments
            SET start_date = ?, end_date = NULL
            WHERE id = ?
            """,
            ("2026-03-01", 9601),
        )
        conn.commit()

        gap = presensi._resolve_attendance_context_with_conn(
            conn,
            employee_id=9210,
            user_id=9110,
            work_date="2026-02-15",
            tenant_id=9310,
        )
        rehired = presensi._resolve_attendance_context_with_conn(
            conn,
            employee_id=9210,
            user_id=9110,
            work_date="2026-03-15",
            tenant_id=9310,
        )

        assert gap["ready"] is False
        assert {item["code"] for item in gap["blockers"]} == {"assignment_unresolved"}
        assert rehired["ready"] is True
        assert rehired["assignment"]["assignment_id"] == 9601
        assert rehired["site"]["id"] == 9511
    finally:
        conn.close()


def test_stage2_attendance_context_data_quality_cli_blocks_unmapped_active_assignment(attendance_context_db):
    conn = presensi._db_connect()
    try:
        now = presensi._now_ts()
        conn.execute(
            """
            INSERT INTO users (id, email, name, role, password_hash, is_active, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (9700, "unmapped.stage2@test.local", "Unmapped", "employee", "hash", 1, now),
        )
        conn.execute(
            """
            INSERT INTO sites (id, name, is_active, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (9800, "Unmapped Site", 1, now),
        )
        conn.execute(
            """
            INSERT INTO assignments (id, employee_user_id, employee_id, site_id, start_date, status, created_at)
            VALUES (?, ?, NULL, ?, ?, ?, ?)
            """,
            (9900, 9700, 9800, "2026-07-18", "ACTIVE", now),
        )
        conn.commit()
    finally:
        conn.close()

    result = presensi.create_app().test_cli_runner().invoke(
        args=["attendance-context-data-quality-report", "--json-output"]
    )

    assert result.exit_code == 1
    payload = json.loads(result.output)
    assert payload["ready_for_stage2"] is False
    checks = {check["key"]: check for check in payload["checks"]}
    assert checks["active_assignments_missing_employee_id"]["count"] == 1
    assert checks["active_assignments_missing_employee_id"]["rows"][0]["assignment_id"] == 9900


def test_stage2_attendance_context_data_quality_report_allows_branch_warning(attendance_context_db):
    conn = presensi._db_connect()
    try:
        _seed_employee_assignment_pair(conn)
        conn.execute("UPDATE assignments SET branch_id = ? WHERE id = ?", (9999, 9601))
        conn.commit()

        payload = presensi._attendance_context_data_quality_report(sample_limit=5)

        assert payload["blocker_count"] == 0
        checks = {check["key"]: check for check in payload["checks"]}
        assert checks["assignment_branch_site_warning"]["count"] == 1
        assert payload["warning_count"] == 1
    finally:
        conn.close()
