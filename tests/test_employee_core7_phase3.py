import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.employee import (
    AddressService,
    EmergencyContactService,
    EmployeeService,
    EmployeeServiceForbidden,
    EmployeeValidationError,
    EmploymentService,
    PersonalProfileService,
)


@pytest.fixture()
def employee_core7_phase3_db(tmp_path, monkeypatch):
    db_path = tmp_path / "employee_core7_phase3.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-employee-core7-phase3")
    presensi._init_db()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT INTO tenants (id, name, slug, organization_type, created_at)
            VALUES (100, 'Tenant Service', 'tenant-service', 'outsourcing_workforce', '2026-07-10 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO employees (
                id, nik, name, email, no_hp, address, gender, status_nikah,
                tenant_id, is_active, created_at
            ) VALUES (
                9001, 'EMP-SVC', 'Service Legacy', 'service@test.local',
                '0812000000', 'Jl Service', 'Laki-laki', 'Belum menikah',
                100, 1, '2026-07-10 08:00:00'
            )
            """
        )
        presensi._ensure_employee_core7_phase2_schema(conn)
        conn.commit()
    finally:
        conn.close()
    return db_path


def _conn(db_path):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def _manager_actor():
    return {
        "id": 501,
        "role": "manager_operational",
        "tenant_id": 100,
        "permissions": {"manage_employees_view": True, "manage_employees_actions": True},
    }


def _viewer_actor():
    return {
        "id": 502,
        "role": "auditor",
        "tenant_id": 100,
        "permissions": {"manage_employees_view": True},
    }


def test_employee_service_lists_and_gets_summary_without_template(employee_core7_phase3_db):
    conn = _conn(employee_core7_phase3_db)
    try:
        service = EmployeeService(conn)
        rows = service.list_employees(_viewer_actor(), tenant_id=100)
        assert len(rows) == 1
        assert rows[0]["employee_number"] == "EMP-SVC"
        assert rows[0]["full_name"] == "Service Legacy"
        assert rows[0]["employment_status"] == "active"

        detail = service.get_employee(_viewer_actor(), 9001)
        assert detail["work_email"] == "service@test.local"
        assert detail["gender"] == "male"
    finally:
        conn.close()


def test_personal_profile_service_validates_permission_and_emits_audit(employee_core7_phase3_db):
    conn = _conn(employee_core7_phase3_db)
    audit_events = []
    try:
        service = PersonalProfileService(conn, audit_hook=audit_events.append)
        updated = service.update_profile(
            _manager_actor(),
            9001,
            {
                "gender": "female",
                "birth_date": "1990-01-01",
                "marital_status": "married",
                "primary_phone": "0812999999",
                "personal_email": "PERSONAL@Test.Local",
            },
        )
        conn.commit()

        assert updated["gender"] == "female"
        assert updated["personal_email"] == "personal@test.local"
        assert audit_events[-1]["action"] == "employee_personal_profile_update"
        assert audit_events[-1]["actor_user_id"] == 501
    finally:
        conn.close()


def test_employee_core_service_rejects_unauthorized_update(employee_core7_phase3_db):
    conn = _conn(employee_core7_phase3_db)
    try:
        service = PersonalProfileService(conn)
        with pytest.raises(EmployeeServiceForbidden):
            service.update_profile(
                {"id": 503, "role": "employee", "tenant_id": 100, "permissions": []},
                9001,
                {"gender": "male"},
            )
    finally:
        conn.close()


def test_employee_core_service_rejects_invalid_payload(employee_core7_phase3_db):
    conn = _conn(employee_core7_phase3_db)
    try:
        service = PersonalProfileService(conn)
        with pytest.raises(EmployeeValidationError) as exc:
            service.update_profile(_manager_actor(), 9001, {"gender": "other"})
        assert exc.value.details["field"] == "gender"
    finally:
        conn.close()


def test_address_emergency_and_employment_services_update_core_tables(employee_core7_phase3_db):
    conn = _conn(employee_core7_phase3_db)
    audit_events = []
    actor = _manager_actor()
    try:
        address = AddressService(conn, audit_hook=audit_events.append).upsert_address(
            actor,
            9001,
            {
                "address_type": "domicile",
                "address_line": "Jl Domicile",
                "city": "Jakarta",
                "postal_code": "12345",
            },
        )
        emergency = EmergencyContactService(conn, audit_hook=audit_events.append).upsert_contact(
            actor,
            9001,
            {
                "full_name": "Emergency Contact",
                "relationship": "spouse",
                "phone_number": "0800000001",
            },
        )
        employment = EmploymentService(conn, audit_hook=audit_events.append).update_employment(
            actor,
            9001,
            {
                "employment_status": "probation",
                "employment_type": "contract",
                "join_date": "2026-07-10",
                "work_email": "SERVICE.NEW@Test.Local",
            },
        )
        conn.commit()

        assert address["address_type"] == "domicile"
        assert address["address_line"] == "Jl Domicile"
        assert emergency["full_name"] == "Emergency Contact"
        assert emergency["priority_order"] == 1
        assert employment["employment_status"] == "probation"
        assert employment["work_email"] == "service.new@test.local"
        assert [event["action"] for event in audit_events] == [
            "employee_address_upsert",
            "employee_emergency_contact_upsert",
            "employee_employment_update",
        ]
    finally:
        conn.close()
