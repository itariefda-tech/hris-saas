import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from repositories.employee import EmployeeCore7Repository
from services.employee import EmployeeService, FamilyMemberService


@pytest.fixture()
def employee_core7_db(tmp_path, monkeypatch):
    db_path = tmp_path / "employee_core7_phase2.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-employee-core7")
    presensi._init_db()
    return db_path


def _tables(conn: sqlite3.Connection) -> set[str]:
    return {
        row["name"]
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    }


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}


def test_employee_core7_phase2_schema_is_additive_and_idempotent(employee_core7_db):
    presensi._init_db()
    presensi._init_db()

    conn = sqlite3.connect(employee_core7_db)
    conn.row_factory = sqlite3.Row
    try:
        assert {
            "employee_personal_profiles",
            "employee_addresses",
            "employee_emergency_contacts",
            "employee_employments",
        } <= _tables(conn)

        assert {"nik", "name", "email", "employee_number", "full_name", "core7_migrated_at"} <= _columns(conn, "employees")
        assert {"employee_id", "gender", "marital_status", "primary_phone", "deleted_at"} <= _columns(conn, "employee_personal_profiles")
        assert {"employee_id", "address_type", "address_line", "is_primary", "deleted_at"} <= _columns(conn, "employee_addresses")
        assert {"employee_id", "full_name", "phone_number", "priority_order", "is_primary"} <= _columns(conn, "employee_emergency_contacts")
        assert {"employee_id", "relationship", "full_name", "national_id_number", "is_dependent", "sort_order"} <= _columns(conn, "employee_family_members")
        assert {"employee_id", "tenant_id", "employee_number", "employment_status", "work_email"} <= _columns(conn, "employee_employments")
    finally:
        conn.close()


def test_employee_core7_phase2_backfills_legacy_employee(employee_core7_db):
    conn = sqlite3.connect(employee_core7_db)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT INTO tenants (id, name, slug, organization_type, created_at)
            VALUES (10, 'Tenant Core', 'tenant-core', 'outsourcing_workforce', '2026-07-10 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO employees (
                nik, name, email, no_hp, address, gender, status_nikah,
                is_active, created_at, tenant_id, place_of_birth, date_of_birth,
                nationality, province, city, district, village, postal_code,
                ktp_number, npwp_number, emergency_contact_name,
                emergency_contact_phone, emergency_contact_relation,
                number_of_dependents, family_contact_name,
                family_contact_phone, family_contact_relation
            ) VALUES (
                'EMP-001', 'Sari Core', 'sari.core@test.local', '08123456789',
                'Jl. Employee Data Tab 6', 'Perempuan', 'Menikah', 1,
                '2026-07-10 08:00:00', 10, 'Jakarta', '1991-01-02',
                'Indonesia', 'DKI Jakarta', 'Jakarta Selatan', 'Kebayoran',
                'Gandaria', '12140', '3174000000000001', '099999999999999',
                'Budi Core', '0811111111', 'spouse',
                1, 'Anak Core', '0822222222', 'child'
            )
            """
        )
        conn.commit()

        presensi._ensure_employee_core7_phase2_schema(conn)
        conn.commit()

        employee = conn.execute("SELECT * FROM employees WHERE nik = 'EMP-001'").fetchone()
        assert employee["employee_number"] == "EMP-001"
        assert employee["full_name"] == "Sari Core"

        personal = conn.execute(
            "SELECT * FROM employee_personal_profiles WHERE employee_id = ?",
            (employee["id"],),
        ).fetchone()
        assert personal["gender"] == "female"
        assert personal["marital_status"] == "married"
        assert personal["primary_phone"] == "08123456789"
        assert personal["national_id_number"] == "3174000000000001"

        address = conn.execute(
            "SELECT * FROM employee_addresses WHERE employee_id = ?",
            (employee["id"],),
        ).fetchone()
        assert address["address_type"] == "registered"
        assert address["address_line"] == "Jl. Employee Data Tab 6"
        assert address["subdistrict"] == "Gandaria"

        emergency = conn.execute(
            "SELECT * FROM employee_emergency_contacts WHERE employee_id = ?",
            (employee["id"],),
        ).fetchone()
        assert emergency["full_name"] == "Budi Core"
        assert emergency["phone_number"] == "0811111111"

        family = conn.execute(
            "SELECT * FROM employee_family_members WHERE employee_id = ?",
            (employee["id"],),
        ).fetchone()
        assert family["full_name"] == "Anak Core"
        assert family["relationship"] == "child"
        assert family["is_dependent"] == 1

        employment = conn.execute(
            "SELECT * FROM employee_employments WHERE employee_id = ?",
            (employee["id"],),
        ).fetchone()
        assert employment["tenant_id"] == 10
        assert employment["employee_number"] == "EMP-001"
        assert employment["employment_status"] == "active"
        assert employment["work_email"] == "sari.core@test.local"
    finally:
        conn.close()


def test_employee_core7_phase2_family_member_service_repeatable_and_masked(employee_core7_db):
    conn = sqlite3.connect(employee_core7_db)
    conn.row_factory = sqlite3.Row
    actor = {"id": 900, "role": "hr_superadmin", "tenant_id": 40, "permissions": {"manage_employees_actions": True}}
    try:
        conn.execute(
            """
            INSERT INTO tenants (id, name, slug, organization_type, created_at)
            VALUES (40, 'Tenant Family', 'tenant-family', 'outsourcing_workforce', '2026-07-10 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO employees (id, nik, name, email, no_hp, address, gender, status_nikah, tenant_id)
            VALUES (4001, 'EMP-FAM', 'Family Core', 'family@test.local', '0804', 'Family Address', 'Laki-laki', 'Menikah', 40)
            """
        )
        presensi._ensure_employee_core7_phase2_schema(conn)
        service = FamilyMemberService(conn)
        member = service.upsert_member(
            actor,
            4001,
            {
                "full_name": "Child Family",
                "relationship": "child",
                "gender": "female",
                "birth_date": "2018-03-04",
                "national_id_number": "3174000000000002",
                "phone_number": "0812340002",
                "is_dependent": True,
            },
        )
        conn.commit()

        detail = EmployeeService(conn).get_personal_detail(actor, 4001)
        revealed = EmployeeService(conn).get_personal_detail(actor, 4001, reveal_sensitive=True)
        archived = service.archive_member(actor, 4001, member["id"], reason="test archive")
        conn.commit()

        assert member["full_name"] == "Child Family"
        assert detail["family_members"][0]["national_id_number"].endswith("0002")
        assert detail["family_members"][0]["national_id_number"].startswith("****")
        assert revealed["family_members"][0]["national_id_number"] == "3174000000000002"
        assert archived["deleted_at"] is not None
    finally:
        conn.close()


def test_employee_core7_phase2_rejects_duplicate_employee_number_per_tenant(employee_core7_db):
    conn = sqlite3.connect(employee_core7_db)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT INTO tenants (id, name, slug, organization_type, created_at)
            VALUES (20, 'Tenant Duplicate', 'tenant-duplicate', 'outsourcing_workforce', '2026-07-10 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO employees (id, nik, name, email, no_hp, address, gender, status_nikah, tenant_id)
            VALUES
                (2001, 'EMP-A', 'Employee A', 'a@test.local', '0801', 'A', 'Laki-laki', 'Belum menikah', 20),
                (2002, 'EMP-B', 'Employee B', 'b@test.local', '0802', 'B', 'Laki-laki', 'Belum menikah', 20)
            """
        )
        presensi._ensure_employee_core7_phase2_schema(conn)
        conn.execute(
            """
            INSERT INTO employees (id, nik, name, email, no_hp, address, gender, status_nikah, tenant_id)
            VALUES (2003, 'EMP-C', 'Employee C', 'c@test.local', '0803', 'C', 'Laki-laki', 'Belum menikah', 20)
            """
        )
        conn.commit()

        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO employee_employments (
                    employee_id, tenant_id, employee_number, employment_status, created_at
                ) VALUES (?, ?, ?, 'active', ?)
                """,
                (2003, 20, "EMP-A", "2026-07-10 08:00:00"),
            )
    finally:
        conn.close()


def test_employee_core7_repository_reads_core_with_legacy_fallback(employee_core7_db):
    conn = sqlite3.connect(employee_core7_db)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT INTO tenants (id, name, slug, organization_type, created_at)
            VALUES (30, 'Tenant Repository', 'tenant-repository', 'outsourcing_workforce', '2026-07-10 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO employees (id, nik, name, email, no_hp, address, gender, status_nikah, tenant_id, is_active)
            VALUES (3001, 'EMP-REPO', 'Repo Legacy', 'repo@test.local', '0899', 'Repo Address', 'Laki-laki', 'Belum menikah', 30, 1)
            """
        )
        presensi._ensure_employee_core7_phase2_schema(conn)
        conn.commit()

        repo = EmployeeCore7Repository(conn)
        summary = repo.get_summary(3001)
        assert summary is not None
        assert summary.employee_number == "EMP-REPO"
        assert summary.full_name == "Repo Legacy"
        assert summary.work_email == "repo@test.local"
        assert summary.gender == "male"
        assert summary.marital_status == "single"
        assert summary.employment_status == "active"

        summaries = repo.list_summaries(tenant_id=30)
        assert [item.employee_id for item in summaries] == [3001]
    finally:
        conn.close()
