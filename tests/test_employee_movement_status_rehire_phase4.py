import sqlite3
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


@pytest.fixture()
def movement_phase4_db(tmp_path, monkeypatch):
    db_path = tmp_path / "employee_movement_phase4.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-employee-movement-phase4")
    presensi._init_db()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT OR IGNORE INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (1, 'Movement Phase 4 Tenant', 'movement-phase-4', 'outsourcing_workforce', 'active', CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (2, 'Movement Phase 4 Other Tenant', 'movement-phase-4-other', 'outsourcing_workforce', 'active', CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO tenant_settings (
                tenant_id, timezone, locale, attendance_policy_json,
                payroll_policy_json, api_policy_json, module_preferences_json,
                company_profile_required, company_profile_completed, created_at, updated_at
            ) VALUES (1, 'Asia/Jakarta', 'id-ID', '{}', '{}', '{}', '{}', 0, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO company_profiles (
                tenant_id, company_name, legal_name, address_line_1, address_line_2,
                province, city, district, village, postal_code, country, timezone,
                default_currency, primary_contact_name, primary_contact_email,
                payroll_signer_name, payroll_signer_title, is_completed, completed_at,
                created_at, updated_at
            ) VALUES (
                1, 'Movement Phase 4 Tenant', 'Movement Phase 4 Legal', 'Jl Movement 4',
                'Tower 4', 'DKI Jakarta', 'Jakarta', 'Kebayoran', 'Gandaria',
                '12140', 'Indonesia', 'Asia/Jakarta', 'IDR', 'PIC Phase 4',
                'pic.phase4@test.local', 'PIC Phase 4', 'HR Manager', 1,
                CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            UPDATE company_profiles
            SET company_name = 'Movement Phase 4 Tenant',
                legal_name = 'Movement Phase 4 Legal',
                address_line_1 = 'Jl Movement 4',
                address_line_2 = 'Tower 4',
                province = 'DKI Jakarta',
                city = 'Jakarta',
                district = 'Kebayoran',
                village = 'Gandaria',
                postal_code = '12140',
                country = 'Indonesia',
                timezone = 'Asia/Jakarta',
                default_currency = 'IDR',
                primary_contact_name = 'PIC Phase 4',
                primary_contact_email = 'pic.phase4@test.local',
                payroll_signer_name = 'PIC Phase 4',
                payroll_signer_title = 'HR Manager',
                is_completed = 1,
                completed_at = CURRENT_TIMESTAMP
            WHERE tenant_id = 1
            """
        )
        for user_id, email, role in (
            (940, "movement.phase4.admin@test.local", "hr_superadmin"),
            (941, "movement.phase4.employee@test.local", "employee"),
            (942, "movement.phase4.scoped.admin@test.local", "supervisor"),
        ):
            conn.execute(
                """
                INSERT OR IGNORE INTO users (id, email, name, role, password_hash, is_active, tier, tenant_id, created_at)
                VALUES (?, ?, ?, ?, 'hash', 1, 'enterprise', 1, CURRENT_TIMESTAMP)
                """,
                (user_id, email, email, role),
            )
        conn.execute(
            """
            INSERT OR IGNORE INTO employees (
                id, nik, name, email, no_hp, address, gender, status_nikah,
                is_active, created_at, tenant_id, employee_number
            ) VALUES (
                9401, 'EMP-MOV-P4', 'Movement Phase Four', 'movement.p4@test.local',
                '0894000001', 'Jl Movement 4', 'Laki-laki', 'Belum Menikah',
                1, CURRENT_TIMESTAMP, 1, 'EMP-MOV-P4'
            )
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO employees (
                id, nik, name, email, no_hp, address, gender, status_nikah,
                is_active, created_at, tenant_id, employee_number
            ) VALUES (
                9402, 'EMP-MOV-P4-OTHER', 'Other Tenant Movement', 'movement.p4.other@test.local',
                '0894000002', 'Jl Other Movement', 'Laki-laki', 'Belum Menikah',
                1, CURRENT_TIMESTAMP, 2, 'EMP-MOV-P4-OTHER'
            )
            """
        )
        presensi._ensure_employee_movement_status_rehire_schema(conn)
        conn.execute(
            """
            INSERT INTO employee_employments (
                employee_id, tenant_id, employee_number, employment_status,
                employment_type, join_date, department_name, position_name,
                job_level_name, created_at, updated_at
            ) VALUES (
                9401, 1, 'EMP-MOV-P4', 'active', 'contract', '2026-01-01',
                'Operations', 'Guard', 'Staff', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
            )
            ON CONFLICT(employee_id) DO UPDATE SET
                employment_status = excluded.employment_status,
                employment_type = excluded.employment_type,
                join_date = excluded.join_date,
                department_name = excluded.department_name,
                position_name = excluded.position_name,
                job_level_name = excluded.job_level_name,
                updated_at = CURRENT_TIMESTAMP
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO employee_movement_requests (
                id, tenant_id, employee_id, movement_number, movement_type,
                request_status, requested_by_user_id, requested_at,
                effective_date, reason, source, created_at, created_by_user_id,
                updated_at, updated_by_user_id
            ) VALUES (
                9499, 2, 9402, 'MOV-TENANT-OTHER-P4', 'PROMOTION',
                'DRAFT', 940, CURRENT_TIMESTAMP, '2026-07-18',
                'Other tenant movement', 'phase4_fixture', CURRENT_TIMESTAMP, 940,
                CURRENT_TIMESTAMP, 940
            )
            """
        )
        conn.commit()
    finally:
        conn.close()
    return db_path


def _session_user(client, *, user_id=940, email="movement.phase4.admin@test.local", role="hr_superadmin"):
    with client.session_transaction() as sess:
        sess["user"] = {
            "id": user_id,
            "email": email,
            "role": role,
            "name": email,
            "tier": "enterprise",
            "tenant_id": 1,
        }
        sess["csrf_token"] = "csrf-phase4-movement"


def _payload(**overrides):
    payload = {
        "employee_id": 9401,
        "movement_type": "PROMOTION",
        "effective_date": date.today().isoformat(),
        "reason": "Promotion route phase 4",
        "notes": "Phase 4 route test",
        "items": [
            {
                "field_name": "position_name",
                "after_value": "Senior Guard",
                "after_display": "Senior Guard",
                "value_type": "text",
            }
        ],
    }
    payload.update(overrides)
    return payload


def test_movement_phase4_routes_create_submit_approve_apply_list_and_history(movement_phase4_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-phase4-movement"}

    with flask_app.test_client() as client:
        _session_user(client)
        created = client.post("/dashboard/admin/employees/movements", json=_payload(), headers=headers)
        movement_id = created.get_json()["data"]["id"]
        detail = client.get(f"/dashboard/admin/employees/movements/{movement_id}")
        updated = client.post(
            f"/dashboard/admin/employees/movements/{movement_id}",
            json=_payload(reason="Updated movement reason", items=[{"field_name": "job_level_name", "after_value": "Senior Staff"}]),
            headers=headers,
        )
        submitted = client.post(f"/dashboard/admin/employees/movements/{movement_id}/submit", json={}, headers=headers)
        approved = client.post(f"/dashboard/admin/employees/movements/{movement_id}/approve", json={}, headers=headers)
        applied = client.post(f"/dashboard/admin/employees/movements/{movement_id}/apply", json={}, headers=headers)
        listing = client.get("/dashboard/admin/employees/movements?status=APPLIED&movement_type=PROMOTION&department=Operations")
        history = client.get("/dashboard/admin/employees/9401/movements")

    assert created.status_code == 201
    assert detail.status_code == 200
    assert updated.status_code == 200
    assert updated.get_json()["data"]["items"][0]["field_name"] == "job_level_name"
    assert submitted.get_json()["data"]["request_status"] == "PENDING_APPROVAL"
    assert approved.get_json()["data"]["request_status"] == "APPROVED"
    assert applied.status_code == 200
    assert applied.get_json()["data"]["request_status"] == "APPLIED"
    assert listing.status_code == 200
    assert listing.get_json()["data"]["pagination"]["total"] == 1
    assert history.status_code == 200
    assert history.get_json()["data"][0]["request_status"] == "APPLIED"

    conn = sqlite3.connect(movement_phase4_db)
    conn.row_factory = sqlite3.Row
    try:
        employment = conn.execute("SELECT job_level_name FROM employee_employments WHERE employee_id=9401").fetchone()
        assert employment["job_level_name"] == "Senior Staff"
    finally:
        conn.close()


def test_movement_apply_http_persists_failed_status_and_rolls_back_business_changes(movement_phase4_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-phase4-movement"}

    with flask_app.test_client() as client:
        _session_user(client)
        created = client.post(
            "/dashboard/admin/employees/movements",
            json=_payload(
                movement_number="MOV-HTTP-FAILED-P4",
                items=[{"field_name": "position_name", "after_value": "Supervisor Guard"}],
            ),
            headers=headers,
        )
        movement_id = created.get_json()["data"]["id"]
        client.post(f"/dashboard/admin/employees/movements/{movement_id}/submit", json={}, headers=headers)
        client.post(f"/dashboard/admin/employees/movements/{movement_id}/approve", json={}, headers=headers)

        # Simulate an external/current-state change after approval. Apply must
        # reject the stale baseline while keeping the workflow failure record.
        conn = sqlite3.connect(movement_phase4_db)
        try:
            conn.execute(
                "UPDATE employee_employments SET position_name = 'Changed Outside Movement' WHERE employee_id = 9401"
            )
            conn.commit()
        finally:
            conn.close()

        failed_response = client.post(
            f"/dashboard/admin/employees/movements/{movement_id}/apply",
            json={},
            headers=headers,
        )

    assert failed_response.status_code == 422
    assert "Movement conflict" in failed_response.get_json()["message"]

    conn = sqlite3.connect(movement_phase4_db)
    conn.row_factory = sqlite3.Row
    try:
        movement = conn.execute(
            "SELECT request_status, apply_error, applied_at FROM employee_movement_requests WHERE id = ?",
            (movement_id,),
        ).fetchone()
        employment = conn.execute(
            "SELECT position_name FROM employee_employments WHERE employee_id = 9401"
        ).fetchone()
        assert movement["request_status"] == "FAILED"
        assert "Movement conflict" in movement["apply_error"]
        assert movement["applied_at"] is None
        assert employment["position_name"] == "Changed Outside Movement"
    finally:
        conn.close()


def test_movement_phase4_routes_reject_cancel_validation_and_permission(movement_phase4_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-phase4-movement"}

    with flask_app.test_client() as client:
        _session_user(client)
        invalid = client.post(
            "/dashboard/admin/employees/movements",
            json=_payload(movement_type="UNKNOWN"),
            headers=headers,
        )
        rejected_create = client.post(
            "/dashboard/admin/employees/movements",
            json=_payload(movement_number="MOV-REJECT-P4"),
            headers=headers,
        )
        rejected_id = rejected_create.get_json()["data"]["id"]
        client.post(f"/dashboard/admin/employees/movements/{rejected_id}/submit", json={}, headers=headers)
        rejected = client.post(
            f"/dashboard/admin/employees/movements/{rejected_id}/reject",
            json={"reason": "Insufficient evidence"},
            headers=headers,
        )
        cancel_create = client.post(
            "/dashboard/admin/employees/movements",
            json=_payload(movement_number="MOV-CANCEL-P4"),
            headers=headers,
        )
        cancelled = client.post(
            f"/dashboard/admin/employees/movements/{cancel_create.get_json()['data']['id']}/cancel",
            json={"reason": "No longer needed"},
            headers=headers,
        )

    with flask_app.test_client() as client:
        _session_user(client, user_id=941, email="movement.phase4.employee@test.local", role="employee")
        forbidden = client.get("/dashboard/admin/employees/movements")
    with flask_app.test_client() as client:
        _session_user(client, user_id=942, email="movement.phase4.scoped.admin@test.local", role="supervisor")
        tenant_isolated = client.get("/dashboard/admin/employees/movements/9499")

    assert invalid.status_code == 422
    assert invalid.get_json()["details"]["field"] == "movement_type"
    assert rejected.status_code == 200
    assert rejected.get_json()["data"]["request_status"] == "REJECTED"
    assert cancelled.status_code == 200
    assert cancelled.get_json()["data"]["request_status"] == "CANCELLED"
    assert forbidden.status_code in {302, 403}
    assert tenant_isolated.status_code == 403
