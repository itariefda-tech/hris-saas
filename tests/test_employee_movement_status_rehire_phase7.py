import sys
import sqlite3
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import app as presensi
from test_employee_movement_status_rehire_phase6 import rehire_phase6_db


def _complete_onboarding(db_path):
    conn = sqlite3.connect(db_path)
    try:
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
                tenant_id, company_name, legal_name, address_line_1, province,
                city, country, timezone, default_currency, primary_contact_name,
                primary_contact_email, payroll_signer_name, payroll_signer_title,
                is_completed, completed_at, created_at, updated_at
            ) VALUES (
                1, 'Rehire Phase 7 Tenant', 'Rehire Phase 7 Legal', 'Jl Rehire 7',
                'DKI Jakarta', 'Jakarta', 'Indonesia', 'Asia/Jakarta', 'IDR',
                'PIC Phase 7', 'pic.phase7@test.local', 'PIC Phase 7',
                'HR Manager', 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            UPDATE tenant_settings
            SET company_profile_required = 0,
                company_profile_completed = 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE tenant_id = 1
            """
        )
        conn.execute(
            """
            UPDATE company_profiles
            SET company_name = 'Rehire Phase 7 Tenant',
                legal_name = 'Rehire Phase 7 Legal',
                address_line_1 = 'Jl Rehire 7',
                province = 'DKI Jakarta',
                city = 'Jakarta',
                country = 'Indonesia',
                timezone = 'Asia/Jakarta',
                default_currency = 'IDR',
                primary_contact_name = 'PIC Phase 7',
                primary_contact_email = 'pic.phase7@test.local',
                payroll_signer_name = 'PIC Phase 7',
                payroll_signer_title = 'HR Manager',
                is_completed = 1,
                completed_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP
            WHERE tenant_id = 1
            """
        )
        conn.commit()
    finally:
        conn.close()


def _session_user(client, *, user_id=962, email="rehire.hr@test.local", role="hr_superadmin"):
    with client.session_transaction() as sess:
        sess["user"] = {
            "id": user_id,
            "email": email,
            "role": role,
            "name": email,
            "tier": "enterprise",
            "tenant_id": 1,
        }
        sess["csrf_token"] = "csrf-phase7-rehire"


def _rehire_payload(**overrides):
    payload = {
        "employee_id": 9601,
        "rehire_number": "REH-PHASE7-ROUTE",
        "rehire_date": date.today().isoformat(),
        "reason": "Phase 7 rehire route test",
        "notes": "Route and UI smoke test",
        "employment_type": "contract",
        "department_name": "Command Center",
        "position_name": "Route Guard",
        "job_level_name": "Senior Staff",
        "contract_number": "REH-P7-PKWT",
        "contract_end_date": "2026-12-31",
        "assignment_payload": {"site_id": 31, "shift_id": 7, "work_mode": "onsite"},
        "reactivate_account": True,
        "payroll_payload": {"payroll_group": "monthly_guard"},
        "benefit_payload": {"plan_code": "standard"},
        "leave_payload": {"policy_code": "annual_standard"},
        "bpjs_payload": {"class": "standard"},
        "tax_payload": {"ptkp_status": "TK0"},
    }
    payload.update(overrides)
    return payload


def test_rehire_phase7_routes_apply_integration_status_and_page(rehire_phase6_db):
    _complete_onboarding(rehire_phase6_db)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-phase7-rehire"}

    with flask_app.test_client() as client:
        _session_user(client)
        lookup = client.get("/dashboard/admin/employees/rehire-requests/former?query=former")
        created = client.post("/dashboard/admin/employees/rehire-requests", json=_rehire_payload(), headers=headers)
        assert created.status_code == 201, created.get_data(as_text=True)
        rehire_id = created.get_json()["data"]["id"]
        detail = client.get(f"/dashboard/admin/employees/rehire-requests/{rehire_id}")
        submitted = client.post(f"/dashboard/admin/employees/rehire-requests/{rehire_id}/submit", json={}, headers=headers)
        approved = client.post(f"/dashboard/admin/employees/rehire-requests/{rehire_id}/approve", json={}, headers=headers)
        applied = client.post(f"/dashboard/admin/employees/rehire-requests/{rehire_id}/apply", json={}, headers=headers)
        listing = client.get("/dashboard/admin/employees/rehire-requests?status=APPLIED&query=phase7")
        history = client.get("/dashboard/admin/employees/9601/rehires")
        page = client.get("/dashboard/admin/employees/movement-status?rehire_status=APPLIED&rehire_query=phase7")

    page_html = page.get_data(as_text=True)
    applied_data = applied.get_json()["data"]

    assert lookup.status_code == 200
    assert lookup.get_json()["data"][0]["eligibility"]["eligible"] is True
    assert detail.status_code == 200
    assert submitted.get_json()["data"]["request_status"] == "PENDING_APPROVAL"
    assert approved.get_json()["data"]["request_status"] == "APPROVED"
    assert applied.status_code == 200
    assert applied_data["request_status"] == "APPLIED"
    assert applied_data["integration_status"]["assignment"]["status"] == "applied"
    assert applied_data["integration_status"]["assignment"]["assignment"]["site_id"] == 31
    assert applied_data["integration_status"]["account"]["status"] == "pending_policy_review"
    assert applied_data["integration_status"]["payroll"]["components"]["bpjs"]["status"] == "pending_manual_setup"
    assert listing.status_code == 200
    assert listing.get_json()["data"]["pagination"]["total"] == 1
    assert history.status_code == 200
    assert history.get_json()["data"][0]["integration_status"]["account"]["status"] == "pending_policy_review"
    assert page.status_code == 200
    assert "Rehire Requests" in page_html
    assert 'data-rehire-api-base="/dashboard/admin/employees/rehire-requests"' in page_html
    assert 'data-rehire-open-detail="' in page_html
    assert "Integration Status" in page_html


def test_rehire_phase7_routes_require_employee_permission(rehire_phase6_db):
    _complete_onboarding(rehire_phase6_db)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_user(client, user_id=964, email="rehire.employee@test.local", role="employee")
        response = client.get("/dashboard/admin/employees/rehire-requests")

    assert response.status_code in {302, 403}
