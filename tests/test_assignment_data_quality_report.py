import json
from pathlib import Path

import pytest

import app as presensi
from services.assignment import AssignmentService
from services.employee.errors import EmployeeValidationError


@pytest.fixture()
def assignment_quality_db(tmp_path, monkeypatch):
    db_path = tmp_path / "presensi.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    return db_path


def test_assignment_data_quality_report_clean_db_is_ready(assignment_quality_db):
    payload = presensi._assignment_data_quality_report(sample_limit=5)

    assert payload["ready_for_additive_schema"] is True
    assert payload["blocker_count"] == 0
    assert {check["key"] for check in payload["checks"]} >= {
        "duplicate_user_emails",
        "duplicate_employee_emails",
        "assignment_employee_email_mapping_not_one",
        "assignment_site_client_mismatch",
        "pending_assignment_identity_ambiguous",
    }


def test_assignment_data_quality_report_cli_blocks_unmapped_assignment(assignment_quality_db):
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO users (email, name, role, password_hash, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            ("missing.employee@example.com", "Missing Employee", "employee", "hash", presensi._now_ts()),
        )
        user_id = conn.execute("SELECT id FROM users WHERE email = ?", ("missing.employee@example.com",)).fetchone()["id"]
        conn.execute(
            """
            INSERT INTO sites (name, address, created_at)
            VALUES (?, ?, ?)
            """,
            ("Main Site", "Address", presensi._now_ts()),
        )
        site_id = conn.execute("SELECT id FROM sites WHERE name = ?", ("Main Site",)).fetchone()["id"]
        conn.execute(
            """
            INSERT INTO assignments (employee_user_id, site_id, start_date, status, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, site_id, "2026-07-18", "ACTIVE", presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    runner = flask_app.test_cli_runner()

    result = runner.invoke(args=["assignment-data-quality-report", "--json-output"])

    assert result.exit_code == 1
    payload = json.loads(result.output)
    assert payload["ready_for_additive_schema"] is False
    assert payload["blocker_count"] >= 1
    checks = {check["key"]: check for check in payload["checks"]}
    assert checks["assignment_employee_email_mapping_not_one"]["count"] == 1
    assert checks["assignment_employee_email_mapping_not_one"]["rows"][0]["assignment_id"] == 1


def test_assignment_employee_id_backfill_preserves_user_and_branch(assignment_quality_db):
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO users (email, name, role, password_hash, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            ("mapped.employee@example.com", "Mapped Employee", "employee", "hash", presensi._now_ts()),
        )
        user_id = conn.execute("SELECT id FROM users WHERE email = ?", ("mapped.employee@example.com",)).fetchone()["id"]
        conn.execute(
            """
            INSERT INTO employees (
                nik, name, email, no_hp, address, gender, status_nikah, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "EMP-001",
                "Mapped Employee",
                "mapped.employee@example.com",
                "0800000001",
                "Address",
                "M",
                "single",
                presensi._now_ts(),
            ),
        )
        employee_id = conn.execute("SELECT id FROM employees WHERE email = ?", ("mapped.employee@example.com",)).fetchone()["id"]
        conn.execute(
            """
            INSERT INTO sites (name, address, created_at)
            VALUES (?, ?, ?)
            """,
            ("Mapped Site", "Address", presensi._now_ts()),
        )
        site_id = conn.execute("SELECT id FROM sites WHERE name = ?", ("Mapped Site",)).fetchone()["id"]
        conn.execute(
            """
            INSERT INTO assignments (
                employee_user_id, employee_id, site_id, branch_id, start_date, status, created_at
            ) VALUES (?, NULL, ?, ?, ?, ?, ?)
            """,
            (user_id, site_id, 99, "2026-07-18", "ACTIVE", presensi._now_ts()),
        )

        presensi._ensure_assignment_employee_identity_schema(conn)
        conn.commit()

        row = conn.execute("SELECT employee_user_id, employee_id, branch_id FROM assignments").fetchone()
        assert row["employee_user_id"] == user_id
        assert row["employee_id"] == employee_id
        assert row["branch_id"] == 99
    finally:
        conn.close()


def test_create_assignment_sets_employee_id_when_mapping_is_unambiguous(assignment_quality_db):
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO users (email, name, role, password_hash, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            ("new.assignment@example.com", "New Assignment", "employee", "hash", presensi._now_ts()),
        )
        user_id = conn.execute("SELECT id FROM users WHERE email = ?", ("new.assignment@example.com",)).fetchone()["id"]
        conn.execute(
            """
            INSERT INTO employees (
                nik, name, email, no_hp, address, gender, status_nikah, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "EMP-002",
                "New Assignment",
                "new.assignment@example.com",
                "0800000002",
                "Address",
                "F",
                "single",
                presensi._now_ts(),
            ),
        )
        employee_id = conn.execute("SELECT id FROM employees WHERE email = ?", ("new.assignment@example.com",)).fetchone()["id"]
        conn.execute(
            """
            INSERT INTO sites (name, address, created_at)
            VALUES (?, ?, ?)
            """,
            ("New Assignment Site", "Address", presensi._now_ts()),
        )
        site_id = conn.execute("SELECT id FROM sites WHERE name = ?", ("New Assignment Site",)).fetchone()["id"]
        assignment_id = presensi._create_assignment_with_conn(
            conn,
            employee_user_id=user_id,
            site_id=site_id,
            shift_id=None,
            job_title="Operator",
            start_date="2026-07-18",
            end_date=None,
            status="ACTIVE",
        )
        conn.commit()

        row = conn.execute("SELECT employee_user_id, employee_id, branch_id, site_id FROM assignments WHERE id = ?", (assignment_id,)).fetchone()
        assert row["employee_user_id"] == user_id
        assert row["employee_id"] == employee_id
        assert row["site_id"] == site_id
        assert row["branch_id"] == site_id
    finally:
        conn.close()


def _seed_assignment_identity(conn, email="service.assignment@example.com"):
    conn.execute(
        """
        INSERT INTO users (email, name, role, password_hash, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (email, "Service Assignment", "employee", "hash", presensi._now_ts()),
    )
    user_id = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()["id"]
    conn.execute(
        """
        INSERT INTO employees (
            nik, name, email, no_hp, address, gender, status_nikah, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            f"NIK-{user_id}",
            "Service Assignment",
            email,
            f"08100000{user_id}",
            "Address",
            "M",
            "single",
            presensi._now_ts(),
        ),
    )
    employee_id = conn.execute("SELECT id FROM employees WHERE email = ?", (email,)).fetchone()["id"]
    conn.execute(
        """
        INSERT INTO sites (name, address, created_at)
        VALUES (?, ?, ?)
        """,
        (f"Service Site {user_id}", "Address", presensi._now_ts()),
    )
    site_id = conn.execute("SELECT id FROM sites WHERE name = ?", (f"Service Site {user_id}",)).fetchone()["id"]
    return user_id, employee_id, site_id


def test_assignment_service_create_ends_previous_active_and_emits_audit(assignment_quality_db):
    conn = presensi._db_connect()
    audit_events = []
    try:
        user_id, employee_id, site_id = _seed_assignment_identity(conn)
        service = AssignmentService(conn, audit_hook=audit_events.append)

        first = service.create_assignment(
            {
                "employee_user_id": user_id,
                "site_id": site_id,
                "job_title": "Operator",
                "start_date": "2026-07-18",
                "status": "ACTIVE",
            }
        )
        second = service.create_assignment(
            {
                "employee_id": employee_id,
                "site_id": site_id,
                "job_title": "Supervisor",
                "start_date": "2026-08-01",
                "status": "ACTIVE",
            }
        )
        conn.commit()

        first_row = conn.execute("SELECT status, end_date FROM assignments WHERE id = ?", (first["id"],)).fetchone()
        assert dict(first_row) == {"status": "ENDED", "end_date": "2026-07-31"}
        assert second["employee_user_id"] == user_id
        assert second["employee_id"] == employee_id
        assert second["status"] == "ACTIVE"
        assert [event["action"] for event in audit_events] == ["assignment.create", "assignment.create"]
    finally:
        conn.close()


def test_assignment_service_update_stale_guard_blocks_overwrite(assignment_quality_db):
    conn = presensi._db_connect()
    try:
        user_id, _employee_id, site_id = _seed_assignment_identity(conn, email="stale.assignment@example.com")
        service = AssignmentService(conn)
        created = service.create_assignment(
            {
                "employee_user_id": user_id,
                "site_id": site_id,
                "start_date": "2026-07-18",
                "status": "ACTIVE",
            }
        )
        conn.commit()

        with pytest.raises(EmployeeValidationError):
            service.update_assignment(
                created["id"],
                {
                    "employee_user_id": user_id,
                    "site_id": site_id,
                    "start_date": "2026-07-18",
                    "status": "ACTIVE",
                },
                expected_updated_at="stale-value",
            )
    finally:
        conn.close()


def test_assignment_service_archive_is_non_destructive(assignment_quality_db):
    conn = presensi._db_connect()
    try:
        user_id, _employee_id, site_id = _seed_assignment_identity(conn, email="archive.assignment@example.com")
        service = AssignmentService(conn)
        created = service.create_assignment(
            {
                "employee_user_id": user_id,
                "site_id": site_id,
                "start_date": "2026-07-18",
                "status": "ACTIVE",
            }
        )
        archived = service.archive_assignment(created["id"])
        conn.commit()

        row = conn.execute("SELECT id, status, end_date, archived_at FROM assignments WHERE id = ?", (created["id"],)).fetchone()
        assert row is not None
        assert archived["status"] == "ARCHIVED"
        assert row["status"] == "ARCHIVED"
        assert row["end_date"]
        assert row["archived_at"]
    finally:
        conn.close()


def test_legacy_delete_assignment_helper_archives_without_deleting(assignment_quality_db):
    conn = presensi._db_connect()
    try:
        user_id, _employee_id, site_id = _seed_assignment_identity(conn, email="legacy.archive@example.com")
        created = AssignmentService(conn).create_assignment(
            {
                "employee_user_id": user_id,
                "site_id": site_id,
                "start_date": "2026-07-18",
                "status": "ACTIVE",
            }
        )
        conn.commit()
        assignment_id = created["id"]
    finally:
        conn.close()

    presensi._delete_assignment(assignment_id)

    conn = presensi._db_connect()
    try:
        row = conn.execute("SELECT id, status, archived_at FROM assignments WHERE id = ?", (assignment_id,)).fetchone()
        assert row is not None
        assert row["status"] == "ARCHIVED"
        assert row["archived_at"]
    finally:
        conn.close()


def test_assignment_admin_template_uses_archive_copy():
    html = Path("templates/dashboard/admin_assignments.html").read_text(encoding="utf-8")

    assert "Archive</button>" in html
    assert "Arsipkan assignment ini?" in html
    assert "Delete</button>" not in html
