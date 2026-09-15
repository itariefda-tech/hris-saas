import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.employee import (
    EmployeeReadinessService,
    EmployeeServiceForbidden,
    EmployeeSummaryService,
)


@pytest.fixture()
def employee_readiness_phase_b_db(tmp_path, monkeypatch):
    db_path = tmp_path / "employee-readiness-phase-b.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "employee-readiness-phase-b-secret")
    presensi._init_db()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        INSERT OR IGNORE INTO tenants (
            id, name, slug, organization_type, status, created_at
        ) VALUES (1, 'Synthetic Phase B', 'synthetic-phase-b', 'company', 'active', CURRENT_TIMESTAMP)
        """
    )
    conn.execute(
        """
        INSERT OR REPLACE INTO tenant_settings (
            tenant_id, timezone, locale, attendance_policy_json,
            payroll_policy_json, api_policy_json, module_preferences_json,
            company_profile_required, company_profile_completed,
            company_profile_completed_at, created_at, updated_at
        ) VALUES (
            1, 'Asia/Jakarta', 'id-ID', '{}', '{}', '{}', '{}',
            0, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO users (
            id, email, name, role, password_hash, is_active, tier, tenant_id, created_at
        ) VALUES (
            801, 'phase-b.admin@example.test', 'Phase B Admin', 'hr_superadmin',
            'hash', 1, 'enterprise', 1, CURRENT_TIMESTAMP
        )
        """
    )
    for employee_id, number, name, email, phone in (
        (80101, "PHB-READY", "Ready Employee", "ready.employee@example.test", "081800000001"),
        (80102, "PHB-BLOCKED", "Blocked Employee", "blocked.employee@example.test", "081800000003"),
    ):
        conn.execute(
            """
            INSERT INTO employees (
                id, nik, employee_number, name, full_name, email, no_hp, address,
                gender, status_nikah, is_active, tenant_id, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Synthetic Registered Address',
                      'male', 'single', 0, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (employee_id, number, number, name, name, email, phone),
        )
    presensi._ensure_employee_core7_phase10_schema(conn)

    conn.execute(
        """
        UPDATE employee_personal_profiles
        SET gender='male', primary_phone='081800000001', updated_at=CURRENT_TIMESTAMP
        WHERE employee_id=80101
        """
    )
    conn.execute(
        """
        UPDATE employee_addresses
        SET address_type='registered', address_line='Synthetic Registered Address',
            is_primary=1, updated_at=CURRENT_TIMESTAMP
        WHERE employee_id=80101
        """
    )
    conn.execute(
        """
        INSERT INTO employee_emergency_contacts (
            employee_id, full_name, relationship, phone_number, priority_order,
            is_primary, created_at
        ) VALUES (80101, 'Synthetic Contact', 'sibling', '081800000002', 1, 1, CURRENT_TIMESTAMP)
        """
    )
    conn.execute(
        """
        UPDATE employee_employments
        SET employment_status='draft', join_date='2026-08-01', department_id=8011,
            position_id=8012, work_email='ready.employee@example.test',
            work_phone='081800000001', updated_at=CURRENT_TIMESTAMP
        WHERE employee_id=80101
        """
    )
    conn.execute(
        """
        INSERT INTO employee_educations (
            employee_id, education_level, institution_name, graduation_year, created_at
        ) VALUES (80101, 'bachelor', 'Synthetic University', 2025, CURRENT_TIMESTAMP)
        """
    )
    conn.execute(
        """
        INSERT INTO employee_bank_accounts (
            employee_id, bank_name, account_number, account_holder_name,
            is_primary, verification_status, created_at
        ) VALUES (80101, 'Synthetic Bank', 'SYNTHETIC-ACCOUNT', 'Ready Employee',
                  1, 'unverified', CURRENT_TIMESTAMP)
        """
    )
    conn.execute(
        """
        UPDATE employee_employments
        SET employment_status='draft', work_email='blocked.employee@example.test',
            updated_at=CURRENT_TIMESTAMP
        WHERE employee_id=80102
        """
    )
    conn.commit()
    conn.close()
    return db_path


def _actor(tenant_id=1):
    return {
        "id": 801,
        "role": "hr_superadmin" if tenant_id == 1 else "tenant_admin",
        "tenant_id": tenant_id,
        "permissions": {"employee.view": True, "employee.manage": True},
    }


def _login(client):
    with client.session_transaction() as session:
        session["user"] = {
            "id": 801,
            "email": "phase-b.admin@example.test",
            "role": "hr_superadmin",
            "name": "Phase B Admin",
            "tier": "enterprise",
            "tenant_id": 1,
        }
        session["csrf_token"] = "csrf-phase-b"


def _state(db_path, employee_id=80101):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        employee = dict(
            conn.execute(
                "SELECT is_active FROM employees WHERE id=?",
                (employee_id,),
            ).fetchone()
        )
        employment = dict(
            conn.execute(
                "SELECT employment_status FROM employee_employments WHERE employee_id=?",
                (employee_id,),
            ).fetchone()
        )
        return {
            "root_is_active": employee["is_active"],
            "employment_status": employment["employment_status"],
            "employee_users": int(
                conn.execute(
                    "SELECT COUNT(*) FROM users WHERE tenant_id=1 AND role='employee'"
                ).fetchone()[0]
            ),
            "assignments": int(conn.execute("SELECT COUNT(*) FROM assignments").fetchone()[0]),
            "activation_histories": int(
                conn.execute(
                    """
                    SELECT COUNT(*) FROM employee_employment_histories
                    WHERE employee_id=? AND change_type='employee_activation'
                    """,
                    (employee_id,),
                ).fetchone()[0]
            ),
        }
    finally:
        conn.close()


def test_phase_b_shared_readiness_drives_summary_without_mutation(employee_readiness_phase_b_db):
    conn = sqlite3.connect(employee_readiness_phase_b_db)
    conn.row_factory = sqlite3.Row
    try:
        before = conn.total_changes
        readiness = EmployeeReadinessService(conn).evaluate(_actor(), 80101)
        summary = EmployeeSummaryService(conn).get_summary(_actor(), 80101)
        assert conn.total_changes == before
    finally:
        conn.close()

    assert readiness["completeness"] == {
        "percent": 67,
        "done": 4,
        "total": 6,
        "threshold": 40,
    }
    assert readiness["critical_fields_complete"] is True
    assert readiness["ready_for_activation"] is True
    assert readiness["assignment_eligible"] is False
    assert readiness["account"] == {
        "status": "not_available",
        "linked_count": 0,
        "active": False,
    }
    assert summary["completeness"] == {"percent": 67, "done": 4, "total": 6}


def test_phase_b_employment_save_cannot_hide_draft_activation(employee_readiness_phase_b_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _login(client)
        response = client.post(
            "/dashboard/admin/employees/80101/employment",
            json={
                "employment_status": "active",
                "join_date": "2026-08-01",
                "department_id": 8011,
                "position_id": 8012,
                "work_email": "ready.employee@example.test",
                "work_phone": "081800000001",
            },
            headers={"X-CSRF-Token": "csrf-phase-b"},
        )
        edit_bypass = client.post(
            "/dashboard/admin/employees/80101/update",
            data={
                "csrf_token": "csrf-phase-b",
                "employee_number": "PHB-READY",
                "name": "Ready Employee",
                "email": "ready.employee@example.test",
                "phone": "081800000001",
                "address": "Synthetic Registered Address",
                "gender": "male",
                "marital_status": "single",
                "is_active": "1",
            },
            follow_redirects=False,
        )
    assert response.status_code == 422
    assert response.get_json()["details"]["required_flow"] == "employee_activation"
    assert edit_bypass.status_code == 302
    assert "tab=employment" in edit_bypass.headers["Location"]
    assert _state(employee_readiness_phase_b_db) == {
        "root_is_active": 0,
        "employment_status": "draft",
        "employee_users": 0,
        "assignments": 0,
        "activation_histories": 0,
    }


def test_phase_b_explicit_activation_is_atomic_audited_and_has_no_provisioning_side_effect(
    employee_readiness_phase_b_db,
):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _login(client)
        readiness_response = client.get(
            "/dashboard/admin/employees/80101/activation-readiness"
        )
        readiness = readiness_response.get_json()["data"]
        activated = client.post(
            "/dashboard/admin/employees/80101/activate",
            json={
                "target_status": "active",
                "expected_readiness_version": readiness["readiness_version"],
                "reason": "Synthetic Phase B activation",
            },
            headers={"X-CSRF-Token": "csrf-phase-b"},
        )

    assert readiness_response.status_code == 200
    assert activated.status_code == 200
    result = activated.get_json()["data"]
    assert result["changed"] is True
    assert result["status"] == "activated"
    assert result["readiness"]["assignment_eligible"] is True
    assert result["side_effects"] == {
        "user_accounts": 0,
        "assignments": 0,
        "account_status": "not_available",
    }
    assert _state(employee_readiness_phase_b_db) == {
        "root_is_active": 1,
        "employment_status": "active",
        "employee_users": 0,
        "assignments": 0,
        "activation_histories": 1,
    }


def test_phase_b_edit_form_cannot_silently_deactivate_active_employee(employee_readiness_phase_b_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _login(client)
        readiness = client.get(
            "/dashboard/admin/employees/80101/activation-readiness"
        ).get_json()["data"]
        activated = client.post(
            "/dashboard/admin/employees/80101/activate",
            json={
                "target_status": "active",
                "expected_readiness_version": readiness["readiness_version"],
            },
            headers={"X-CSRF-Token": "csrf-phase-b"},
        )
        deactivation_bypass = client.post(
            "/dashboard/admin/employees/80101/update",
            data={
                "csrf_token": "csrf-phase-b",
                "employee_number": "PHB-READY",
                "name": "Ready Employee",
                "email": "ready.employee@example.test",
                "phone": "081800000001",
                "address": "Synthetic Registered Address",
                "gender": "male",
                "marital_status": "single",
                "is_active": "0",
            },
            follow_redirects=False,
        )

    assert activated.status_code == 200
    assert deactivation_bypass.status_code == 302
    assert "tab=employment" in deactivation_bypass.headers["Location"]
    assert _state(employee_readiness_phase_b_db) == {
        "root_is_active": 1,
        "employment_status": "active",
        "employee_users": 0,
        "assignments": 0,
        "activation_histories": 1,
    }


def test_phase_b_activation_rejects_blockers_and_stale_readiness(employee_readiness_phase_b_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _login(client)
        blocked = client.get(
            "/dashboard/admin/employees/80102/activation-readiness"
        ).get_json()["data"]
        blocked_activation = client.post(
            "/dashboard/admin/employees/80102/activate",
            json={
                "target_status": "active",
                "expected_readiness_version": blocked["readiness_version"],
            },
            headers={"X-CSRF-Token": "csrf-phase-b"},
        )
        ready = client.get(
            "/dashboard/admin/employees/80101/activation-readiness"
        ).get_json()["data"]

        conn = sqlite3.connect(employee_readiness_phase_b_db)
        conn.execute(
            "UPDATE employee_personal_profiles SET primary_phone='081899999999' WHERE employee_id=80101"
        )
        conn.commit()
        conn.close()

        stale_activation = client.post(
            "/dashboard/admin/employees/80101/activate",
            json={
                "target_status": "active",
                "expected_readiness_version": ready["readiness_version"],
            },
            headers={"X-CSRF-Token": "csrf-phase-b"},
        )

    assert blocked_activation.status_code == 422
    assert blocked_activation.get_json()["details"]["blockers"]
    assert stale_activation.status_code == 409
    assert stale_activation.get_json()["code"] == "employee_readiness_conflict"
    assert _state(employee_readiness_phase_b_db, 80101)["root_is_active"] == 0
    assert _state(employee_readiness_phase_b_db, 80102)["root_is_active"] == 0


def test_phase_b_transaction_rolls_back_both_lifecycle_mirrors_on_history_failure(
    employee_readiness_phase_b_db,
):
    conn = sqlite3.connect(employee_readiness_phase_b_db)
    conn.execute(
        """
        CREATE TRIGGER phase_b_fail_activation_history
        BEFORE INSERT ON employee_employment_histories
        WHEN NEW.change_type='employee_activation'
        BEGIN
            SELECT RAISE(ABORT, 'synthetic activation history failure');
        END
        """
    )
    conn.commit()
    conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _login(client)
        readiness = client.get(
            "/dashboard/admin/employees/80101/activation-readiness"
        ).get_json()["data"]
        response = client.post(
            "/dashboard/admin/employees/80101/activate",
            json={
                "target_status": "active",
                "expected_readiness_version": readiness["readiness_version"],
            },
            headers={"X-CSRF-Token": "csrf-phase-b"},
        )

    assert response.status_code == 400
    assert "synthetic activation history failure" in response.get_json()["message"]
    assert _state(employee_readiness_phase_b_db) == {
        "root_is_active": 0,
        "employment_status": "draft",
        "employee_users": 0,
        "assignments": 0,
        "activation_histories": 0,
    }


def test_phase_b_tenant_scope_and_ui_expose_separate_activation_action(employee_readiness_phase_b_db):
    conn = sqlite3.connect(employee_readiness_phase_b_db)
    conn.row_factory = sqlite3.Row
    try:
        with pytest.raises(EmployeeServiceForbidden):
            EmployeeReadinessService(conn).evaluate(_actor(tenant_id=999), 80101)
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _login(client)
        response = client.get("/dashboard/admin/employees/80101")
        employment = client.get("/dashboard/admin/employees/80101?tab=employment")
    html = response.get_data(as_text=True)
    employment_html = employment.get_data(as_text=True)
    assert response.status_code == 200
    assert 'data-action-activation="/dashboard/admin/employees/80101/activate"' in html
    assert "<form data-employee-activation-form" in html
    assert "Aktifkan Employee" in html
    assert "Kesiapan Employee" not in html
    assert "Status kelengkapan sebelum pengaktifan dan penempatan kerja." not in html
    assert 'class="employee-detail-readiness"' in html
    assert html.index('class="employee-detail-readiness"') < html.index("</header>")
    assert "Kesiapan Pengaktifan" in html
    assert "Kesiapan Assignment" in html
    assert "Unregistered" in html
    assert "Memenuhi Syarat" in html
    assert "Activation Readiness" not in html
    assert employment.status_code == 200
    assert 'class="employee-detail-readiness"' not in employment_html
    assert "<form data-employee-activation-form" not in employment_html


def test_phase_b_default_detail_shows_registered_and_assignment_ready_status(employee_readiness_phase_b_db):
    conn = sqlite3.connect(employee_readiness_phase_b_db)
    conn.execute("UPDATE employees SET is_active=1 WHERE id=80101")
    conn.execute(
        "UPDATE employee_employments SET employment_status='active' WHERE employee_id=80101"
    )
    conn.execute(
        """INSERT INTO users (
               id,email,name,role,password_hash,is_active,tier,tenant_id,created_at
           ) VALUES (802,'ready.employee@example.test','Ready Employee','employee',
                     'hash',1,'enterprise',1,CURRENT_TIMESTAMP)"""
    )
    conn.commit()
    conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _login(client)
        response = client.get("/dashboard/admin/employees/80101")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Registered" in html
    assert "Akun login Employee aktif." in html
    assert "Sudah Aktif" in html
    assert "Employee dapat dipilih untuk Assignment baru." in html
    assert "<form data-employee-activation-form" not in html
