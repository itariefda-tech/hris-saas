from __future__ import annotations

import json
import re
import subprocess
import sqlite3
import sys
from pathlib import Path

import pytest
from werkzeug.datastructures import MultiDict

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


CSRF = "csrf-operational-workflow"


@pytest.fixture()
def operational_workflow_db(tmp_path, monkeypatch):
    db_path = tmp_path / "operational_workflow.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-operational-workflow")
    presensi._init_db()
    conn = presensi._db_connect()
    presensi._shift_r1h_install_legacy_test_contract_with_conn(conn)
    conn.commit()
    conn.close()
    return db_path


def _session_user(client, *, user_id: int, email: str, role: str, tenant_id=None, client_id=None, site_id=None):
    with client.session_transaction() as sess:
        sess["user"] = {
            "id": user_id,
            "email": email,
            "role": role,
            "name": email,
            "tier": "enterprise",
            "tenant_id": tenant_id,
            "client_id": client_id,
            "site_id": site_id,
        }
        sess["csrf_token"] = CSRF


def _one(db_path, query: str, params: tuple = ()):  # noqa: ANN001
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        return conn.execute(query, params).fetchone()
    finally:
        conn.close()


def _all(db_path, query: str, params: tuple = ()):  # noqa: ANN001
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        return conn.execute(query, params).fetchall()
    finally:
        conn.close()


def _employee_payload(**overrides):
    payload = {
        "csrf_token": CSRF,
        "nik": "NIK-E2E-001",
        "name": "E2E Employee",
        "email": "e2e.employee@test.local",
        "no_hp": "0812000001",
        "address": "Jakarta",
        "gender": "L",
        "status_nikah": "single",
        "start_date": "2026-06-01",
        "status": "ACTIVE",
    }
    payload.update(overrides)
    return payload


def test_company_profile_phase1_schema_and_backfill(operational_workflow_db):
    tenant_id = presensi._provision_tenant(
        name="Company Profile Phase 1 Tenant",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        legal_name="PT Company Profile Phase 1",
    )

    profile = _one(
        operational_workflow_db,
        """
        SELECT tenant_id, company_name, legal_name, country, timezone,
               default_currency, is_completed
        FROM company_profiles
        WHERE tenant_id = ?
        """,
        (tenant_id,),
    )
    settings = _one(
        operational_workflow_db,
        """
        SELECT company_profile_required, company_profile_completed,
               company_profile_completed_at
        FROM tenant_settings
        WHERE tenant_id = ?
        """,
        (tenant_id,),
    )

    assert dict(profile) == {
        "tenant_id": tenant_id,
        "company_name": "Company Profile Phase 1 Tenant",
        "legal_name": "PT Company Profile Phase 1",
        "country": "Indonesia",
        "timezone": "Asia/Jakarta",
        "default_currency": "IDR",
        "is_completed": 0,
    }
    assert settings["company_profile_required"] == 1
    assert settings["company_profile_completed"] == 0
    assert settings["company_profile_completed_at"] is None
    assert presensi._get_company_profile(tenant_id)["company_name"] == "Company Profile Phase 1 Tenant"
    assert presensi._company_profile_completed(tenant_id) is False


def test_company_profile_phase1_existing_tenant_gets_empty_profile_on_migration(operational_workflow_db):
    conn = sqlite3.connect(operational_workflow_db)
    try:
        conn.execute(
            """
            INSERT INTO tenants (
                name, legal_name, slug, company_code, organization_type,
                status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'active', ?, ?)
            """,
            (
                "Legacy Company Profile Tenant",
                None,
                "legacy-company-profile-tenant",
                "LCPT001",
                presensi.TENANT_ORG_OUTSOURCING,
                "2026-06-01 08:00:00",
                "2026-06-01 08:00:00",
            ),
        )
        tenant_id = int(conn.execute("SELECT last_insert_rowid() AS id").fetchone()[0])
        conn.commit()
    finally:
        conn.close()

    presensi._init_db()

    profile = _one(
        operational_workflow_db,
        "SELECT company_name, legal_name, is_completed FROM company_profiles WHERE tenant_id = ?",
        (tenant_id,),
    )
    settings = _one(
        operational_workflow_db,
        """
        SELECT enable_internal_ho_attendance, company_profile_required,
               company_profile_completed
        FROM tenant_settings
        WHERE tenant_id = ?
        """,
        (tenant_id,),
    )

    assert dict(profile) == {
        "company_name": "Legacy Company Profile Tenant",
        "legal_name": "Legacy Company Profile Tenant",
        "is_completed": 0,
    }
    assert settings["enable_internal_ho_attendance"] == 1
    assert settings["company_profile_required"] == 1
    assert settings["company_profile_completed"] == 0


def test_outsourcing_tenant_provisioning_allows_same_internal_ho_client_name(operational_workflow_db):
    first = presensi._provision_tenant_foundation(
        tenant_name="Tenant Alpha",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        initial_admin_email="alpha-provision@test.local",
        initial_admin_name="Alpha Admin",
        pic_name="Alpha Admin",
    )
    second = presensi._provision_tenant_foundation(
        tenant_name="Tenant Beta",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        initial_admin_email="beta-provision@test.local",
        initial_admin_name="Beta Admin",
        pic_name="Beta Admin",
    )

    assert first["ok"] is True
    assert second["ok"] is True

    rows = _all(
        operational_workflow_db,
        """
        SELECT tenant_id, name
        FROM clients
        WHERE scope_type = ? AND name = 'Head Office'
        ORDER BY tenant_id
        """,
        (presensi.WORKFORCE_SCOPE_INTERNAL_HO,),
    )

    assert [row["tenant_id"] for row in rows] == [first["tenant_id"], second["tenant_id"]]


def test_converted_request_repair_does_not_recreate_admin_after_email_change(operational_workflow_db):
    tenant_id = presensi._provision_tenant(
        "Email Change Tenant",
        presensi.TENANT_ORG_OUTSOURCING,
        status="active",
    )
    admin_id = presensi._create_user(
        name="Tenant Admin",
        email="new-admin-email@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=tenant_id,
        tier="enterprise",
    )
    conn = sqlite3.connect(operational_workflow_db)
    try:
        conn.execute(
            """
            INSERT INTO tenant_registration_requests (
                company_name, organization_type, recommended_package,
                contact_name, contact_email, status, converted_tenant_id,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "Email Change Tenant",
                presensi.TENANT_ORG_OUTSOURCING,
                presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
                "Tenant Admin",
                "old-admin-email@test.local",
                presensi.TENANT_REGISTRATION_CONVERTED,
                tenant_id,
                "2026-07-01 08:00:00",
                "2026-07-01 08:00:00",
            ),
        )
        request_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
        conn.commit()
    finally:
        conn.close()

    result = presensi._ensure_initial_tenant_admin_for_registration(
        {
            "id": request_id,
            "company_name": "Email Change Tenant",
            "organization_type": presensi.TENANT_ORG_OUTSOURCING,
            "contact_name": "Tenant Admin",
            "contact_email": "old-admin-email@test.local",
            "converted_tenant_id": tenant_id,
        }
    )

    assert result["id"] == admin_id
    assert result["email"] == "new-admin-email@test.local"
    assert _one(
        operational_workflow_db,
        "SELECT id FROM users WHERE email = ?",
        ("old-admin-email@test.local",),
    ) is None
    registration = _one(
        operational_workflow_db,
        "SELECT contact_email FROM tenant_registration_requests WHERE id = ?",
        (request_id,),
    )
    assert registration["contact_email"] == "new-admin-email@test.local"


def _complete_company_profile(db_path, tenant_id: int) -> None:
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            UPDATE company_profiles
            SET business_type = 'PT',
                industry = 'Workforce',
                tax_id = '09.123.456.7-890.000',
                registration_number = 'NIB-123456',
                email = 'company.profile@test.local',
                phone = '021-123456',
                address_line_1 = 'Jl. Company Profile No. 1',
                address_line_2 = 'Gedung A Lantai 2',
                province = 'DKI Jakarta',
                city = 'Jakarta Selatan',
                district = 'Setiabudi',
                village = 'Karet Kuningan',
                postal_code = '12910',
                country = 'Indonesia',
                timezone = 'Asia/Jakarta',
                default_currency = 'IDR',
                primary_contact_name = 'Profile PIC',
                primary_contact_title = 'HR Manager',
                primary_contact_email = 'pic.profile@test.local',
                primary_contact_phone = '081200000001',
                bank_name = 'Bank Mandiri',
                payroll_signer_name = 'Profile Signer',
                payroll_signer_title = 'HR Director',
                is_completed = 1,
                completed_at = '2026-06-28 09:00:00'
            WHERE tenant_id = ?
            """,
            (tenant_id,),
        )
        conn.execute(
            """
            UPDATE tenant_settings
            SET company_profile_completed = 1,
                company_profile_completed_at = '2026-06-28 09:00:00'
            WHERE tenant_id = ?
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()


def _company_profile_form_payload(**overrides):
    payload = {
        "csrf_token": CSRF,
        "company_name": "Company Profile Form Tenant",
        "legal_name": "PT Company Profile Form Tenant",
        "business_type": "PT",
        "industry": "Workforce",
        "tax_id": "09.123.456.7-890.000",
        "registration_number": "NIB-123456",
        "email": "company.form@test.local",
        "phone": "021-123456",
        "address_line_1": "Jl. Company Profile Form No. 1",
        "address_line_2": "Gedung A Lantai 2",
        "province": "DKI Jakarta",
        "city": "Jakarta Selatan",
        "district": "Setiabudi",
        "village": "Karet Kuningan",
        "postal_code": "12910",
        "country": "Indonesia",
        "timezone": "Asia/Jakarta",
        "default_currency": "IDR",
        "primary_contact_name": "Profile Form PIC",
        "primary_contact_title": "HR Manager",
        "primary_contact_email": "pic.form@test.local",
        "primary_contact_phone": "081200000001",
        "bank_name": "Bank Mandiri",
        "payroll_signer_name": "Profile Form Signer",
        "payroll_signer_title": "HR Director",
    }
    payload.update(overrides)
    return payload


def test_company_profile_phase2_validation_and_readiness(operational_workflow_db):
    tenant_id = presensi._provision_tenant(
        name="Company Profile Phase 2 Tenant",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        legal_name="PT Company Profile Phase 2",
    )

    errors = presensi._validate_company_profile_payload(
        {
            "company_name": "Company Profile Phase 2 Tenant",
            "legal_name": "PT Company Profile Phase 2",
            "country": "Indonesia",
            "email": "not-an-email",
            "timezone": "Jakarta",
            "default_currency": "RUPIAH",
        }
    )
    assert errors["email"] == "Format email tidak valid."
    assert errors["timezone"] == "Timezone harus memakai format area/lokasi, contoh Asia/Jakarta."
    assert errors["default_currency"] == "Currency harus memakai kode ISO 3 huruf, contoh IDR."

    blocked = presensi._company_profile_readiness_status(tenant_id)
    assert blocked["status"] == "blocked"
    assert blocked["ready"] is False
    assert "address_line_2" in blocked["missing_fields"]
    assert "bank_name" in blocked["missing_fields"]

    _complete_company_profile(operational_workflow_db, tenant_id)
    repairable = presensi._company_profile_readiness_status(tenant_id)
    assert repairable["status"] == "repairable"
    assert repairable["repairable"] is True

    synced = presensi._apply_company_profile_to_ho_site(tenant_id, force=True)
    assert synced["ok"] is True
    assert synced["created"] is True
    assert synced["site"]["name"] == "Head Office - Main Office"
    assert synced["site"]["address"] == "Jl. Company Profile No. 1, Gedung A Lantai 2, Karet Kuningan, Setiabudi, Jakarta Selatan, DKI Jakarta, 12910, Indonesia"
    assert synced["site"]["timezone"] == "Asia/Jakarta"

    ready = presensi._company_profile_readiness_status(tenant_id)
    assert ready["status"] == "ready"
    assert ready["ready"] is True


def test_company_profile_phase2_syncs_outsource_internal_ho_client_site(operational_workflow_db):
    tenant_id = presensi._provision_tenant(
        name="Company Profile Outsource Phase 2",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        legal_name="PT Company Profile Outsource",
    )
    _set = presensi._set_tenant_ho_attendance_enabled(tenant_id, True)
    assert _set is True
    _complete_company_profile(operational_workflow_db, tenant_id)

    status_before = presensi._company_profile_readiness_status(tenant_id)
    assert status_before["status"] == "repairable"
    assert status_before["internal_ho_required"] is True

    result = presensi._apply_company_profile_to_internal_ho_client(tenant_id, force=True)
    assert result["ok"] is True
    assert result["created"] is True
    assert result["client"]["legal_name"] == "PT Company Profile Outsource"
    assert result["client"]["tax_id"] == "09.123.456.7-890.000"
    assert result["client"]["address"] == "Jl. Company Profile No. 1, Gedung A Lantai 2, Karet Kuningan, Setiabudi, Jakarta Selatan, DKI Jakarta, 12910, Indonesia"
    assert result["site"]["address"] == "Jl. Company Profile No. 1, Gedung A Lantai 2, Karet Kuningan, Setiabudi, Jakarta Selatan, DKI Jakarta, 12910, Indonesia"
    assert result["site"]["pic_email"] == "pic.profile@test.local"

    status_after = presensi._company_profile_readiness_status(tenant_id)
    assert status_after["status"] == "ready"
    assert status_after["internal_ho_ready"] is True


def test_company_profile_phase4_admin_gate_redirects_until_onboarding_complete(operational_workflow_db):
    tenant_id = presensi._provision_tenant(
        name="Company Profile Gate Tenant",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        legal_name="PT Company Profile Gate",
    )
    admin_id = presensi._create_user(
        name="Company Profile Gate Admin",
        email="company.profile.gate.admin@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=tenant_id,
        tier="enterprise",
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=admin_id,
            email="company.profile.gate.admin@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )

        blocked = client.get("/dashboard/admin/")
        assert blocked.status_code == 302
        assert blocked.headers["Location"].endswith("/dashboard/admin/onboarding/company-profile")

        onboarding = client.get("/dashboard/admin/onboarding/company-profile")
        assert onboarding.status_code == 200
        assert b"Company Profile" in onboarding.data

        saved = client.post(
            "/dashboard/admin/onboarding/company-profile",
            data=_company_profile_form_payload(company_name="Company Profile Gate Tenant", legal_name="PT Company Profile Gate"),
        )
        assert saved.status_code == 302
        assert saved.headers["Location"].endswith("/dashboard/admin/")

        dashboard = client.get("/dashboard/admin/")
        assert dashboard.status_code == 200

    profile = presensi._get_company_profile(tenant_id)
    readiness = presensi._company_profile_readiness_status(tenant_id)
    assert profile["is_completed"] == 1
    assert readiness["status"] == "ready"


def test_company_profile_phase4_readiness_checklist_includes_profile_gate(operational_workflow_db):
    tenant_id = presensi._provision_tenant(
        name="Company Profile Readiness Tenant",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        legal_name="PT Company Profile Readiness",
    )

    blocked = presensi._tenant_operational_readiness(tenant_id)
    blocked_gate = next(item for item in blocked["items"] if item["key"] == "company_profile")
    operator_blocked = presensi._operator_readiness_checklist(tenant_id)
    operator_gate = next(item for item in operator_blocked["gates"] if item["key"] == "company_profile")

    assert blocked_gate["ok"] is False
    assert blocked_gate["href"] == "/admin/organization/company"
    assert operator_gate["ok"] is False
    assert operator_blocked["ready"] is False

    _complete_company_profile(operational_workflow_db, tenant_id)
    repairable = presensi._tenant_operational_readiness(tenant_id)
    repairable_gate = next(item for item in repairable["items"] if item["key"] == "company_profile")
    assert repairable_gate["ok"] is False
    assert repairable_gate["repairable"] is True
    assert "Site HO" in repairable_gate["detail"]

    presensi._apply_company_profile_to_ho_site(tenant_id, force=True)
    ready = presensi._tenant_operational_readiness(tenant_id)
    ready_gate = next(item for item in ready["items"] if item["key"] == "company_profile")
    assert ready_gate["ok"] is True


def test_company_profile_phase5_settings_status_and_existing_incomplete_smoke(operational_workflow_db):
    conn = sqlite3.connect(operational_workflow_db)
    try:
        conn.execute(
            """
            INSERT INTO tenants (
                name, legal_name, slug, company_code, organization_type,
                status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'active', ?, ?)
            """,
            (
                "Existing Incomplete Profile Tenant",
                "PT Existing Incomplete Profile",
                "existing-incomplete-profile-tenant",
                "EIP001",
                presensi.TENANT_ORG_SINGLE_BRANCH,
                "2026-06-01 08:00:00",
                "2026-06-01 08:00:00",
            ),
        )
        existing_tenant_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
        conn.commit()
    finally:
        conn.close()
    presensi._init_db()
    existing_admin_id = presensi._create_user(
        name="Existing Incomplete Admin",
        email="existing.incomplete.admin@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=existing_tenant_id,
        tier="enterprise",
    )

    tenant_id = presensi._provision_tenant(
        name="Company Profile Settings Tenant",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        legal_name="PT Company Profile Settings",
    )
    admin_id = presensi._create_user(
        name="Company Profile Settings Admin",
        email="company.profile.settings.admin@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=tenant_id,
        tier="enterprise",
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=existing_admin_id,
            email="existing.incomplete.admin@test.local",
            role="hr_superadmin",
            tenant_id=existing_tenant_id,
        )
        existing_dashboard = client.get("/dashboard/admin/")
        assert existing_dashboard.status_code == 302
        assert existing_dashboard.headers["Location"].endswith("/dashboard/admin/onboarding/company-profile")

        _session_user(
            client,
            user_id=admin_id,
            email="company.profile.settings.admin@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )

        incomplete_dashboard = client.get("/dashboard/admin/")
        assert incomplete_dashboard.status_code == 302
        assert incomplete_dashboard.headers["Location"].endswith("/dashboard/admin/onboarding/company-profile")

        saved = client.post(
            "/dashboard/admin/onboarding/company-profile",
            data=_company_profile_form_payload(company_name="Company Profile Settings Tenant", legal_name="PT Company Profile Settings"),
        )
        assert saved.status_code == 302

        settings_page = client.get("/dashboard/admin/settings?tab=opr_readiness")
        settings_html = settings_page.get_data(as_text=True)
        assert settings_page.status_code == 200
        assert "Company Profile" in settings_html
        assert "Company Profile lengkap dan target HO siap." in settings_html

        legacy_profile_page = client.get("/dashboard/admin/settings/company-profile")
        legacy_clients_page = client.get("/dashboard/admin/clients")
        legacy_locations_page = client.get("/dashboard/admin/sites")
        profile_page = client.get("/admin/organization/company")
        canonical_clients_page = client.get("/admin/organization/clients")
        canonical_locations_page = client.get("/admin/organization/locations")
        profile_html = profile_page.get_data(as_text=True)
        assert legacy_profile_page.status_code == 200
        assert legacy_clients_page.status_code == 200
        assert legacy_locations_page.status_code == 200
        assert profile_page.status_code == 200
        assert canonical_clients_page.status_code == 200
        assert canonical_locations_page.status_code == 200
        assert "Completion" in profile_html
        assert "Site HO" in profile_html


def test_company_profile_phase6_document_identity_for_report_payroll_and_billing(operational_workflow_db):
    tenant_id = presensi._provision_tenant(
        name="Document Identity Tenant",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        legal_name="PT Document Identity Fallback",
    )
    _complete_company_profile(operational_workflow_db, tenant_id)
    synced = presensi._apply_company_profile_to_ho_site(tenant_id, force=True)
    site = synced["site"]

    identity = presensi._tenant_document_identity(tenant_id, site_id=site["id"])
    assert identity["display_name"] == "PT Document Identity Fallback"
    assert identity["source"] == "company_profile"
    assert identity["tax_id"] == "09.123.456.7-890.000"

    report_meta = presensi._basic_report_empty_meta(
        [],
        "2026-06-01",
        "2026-06-30",
        site_id=site["id"],
        tenant_id=tenant_id,
    )
    assert report_meta["company"]["display_name"] == "PT Document Identity Fallback"

    billing_scope = _create_customer_client_site(
        operational_workflow_db,
        tenant_id,
        client_name="Document Identity Billing Client",
        site_name="Document Identity Billing Site",
    )
    billing_summary = presensi._client_billing_summary(billing_scope["client_id"], "2026-06")
    assert billing_summary["company"]["display_name"] == "PT Document Identity Fallback"

    fallback_tenant_id = presensi._provision_tenant(
        name="Document Fallback Tenant",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        legal_name=None,
    )
    fallback_identity = presensi._tenant_document_identity(fallback_tenant_id)
    assert fallback_identity["display_name"] == "Document Fallback Tenant"
    assert fallback_identity["source"] == "company_profile"


def _create_customer_client_site(db_path, tenant_id: int, *, client_name: str = "Customer Client", site_name: str = "Customer Site") -> dict:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        now = "2026-06-27 08:00:00"
        conn.execute(
            """
            INSERT INTO clients (
                tenant_id, name, legal_name, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, organization_type,
                scope_type, is_internal, is_default, is_active, created_at
            ) VALUES (?, ?, ?, 'Jakarta', 'customer@example.test', '-',
                'Customer PIC', 'Operations', '-', 'client_organization',
                ?, 0, 0, 1, ?)
            """,
            (tenant_id, client_name, client_name, presensi.WORKFORCE_SCOPE_CUSTOMER, now),
        )
        client_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
        conn.execute(
            """
            INSERT INTO sites (
                tenant_id, client_id, client_name, name, timezone, work_mode,
                latitude, longitude, radius_meters, scope_type, is_internal,
                is_default, is_active, created_at
            ) VALUES (?, ?, ?, ?, 'Asia/Jakarta', 'office',
                -6.2, 106.816666, 100, ?, 0, 0, 1, ?)
            """,
            (tenant_id, client_id, client_name, site_name, presensi.WORKFORCE_SCOPE_CUSTOMER, now),
        )
        site_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
        conn.commit()
        return {"client_id": client_id, "site_id": site_id}
    finally:
        conn.close()


def _ensure_approved_payroll_authority(db_path, employee_email: str, period: str) -> int:
    employee = dict(presensi._employee_by_email(employee_email, only_active=False))
    cycle = presensi._resolve_pay_cycle(employee_email, period)
    conn = sqlite3.connect(db_path)
    try:
        presensi._ensure_timesheet_schema(conn)
        presensi._ensure_overtime_schema(conn)
        now = presensi._now_ts()
        conn.execute(
            """
            INSERT INTO timesheets (
                timesheet_key, timesheet_version, contract_version, tenant_id,
                employee_id, employee_user_id, employee_email, client_id, site_id,
                period_start, period_end, status, attendance_calculation_version,
                summary_json, source_calculation_ids_json, is_active,
                submitted_at, approved_at, locked_at, created_at, updated_at
            ) VALUES (?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'approved', ?, ?, '[]', 1,
                      ?, ?, ?, ?, ?)
            """,
            (
                f"operational-workflow:{employee['id']}:{cycle['period_start']}:{cycle['period_end']}",
                presensi.TIMESHEET_VERSION,
                int(employee["tenant_id"]),
                int(employee["id"]),
                int(employee.get("user_id") or employee["id"]),
                employee_email,
                employee.get("client_id"),
                employee.get("site_id"),
                cycle["period_start"],
                cycle["period_end"],
                presensi.ATTENDANCE_CALCULATION_VERSION,
                json.dumps(
                    {
                        "attendance_days": 1,
                        "present_days": 1,
                        "scheduled_work_days": 1,
                        "absent_days": 0,
                        "late_days": 0,
                        "under_minimum_work_days": 0,
                        "off_days": 0,
                        "net_work_minutes": 480,
                    },
                    sort_keys=True,
                ),
                now,
                now,
                now,
                now,
                now,
            ),
        )
        timesheet_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
        conn.execute(
            """
            INSERT INTO overtime_period_locks (
                timesheet_id, tenant_id, employee_id, period_start, period_end,
                lock_version, status, is_active, reason, locked_at, created_at
            ) VALUES (?, ?, ?, ?, ?, 1, 'locked', 1, ?, ?, ?)
            """,
            (
                timesheet_id,
                int(employee["tenant_id"]),
                int(employee["id"]),
                cycle["period_start"],
                cycle["period_end"],
                "Operational workflow canonical cutoff",
                now,
                now,
            ),
        )
        conn.commit()
        return timesheet_id
    finally:
        conn.close()


def _ensure_today_roster(
    employee_email: str,
    tenant_id: int,
    *,
    shift_name: str,
    roster_date: str | None = None,
) -> int:
    employee = dict(presensi._employee_by_email(employee_email, only_active=False))
    user = dict(presensi._get_user_by_email(employee_email))
    assignment = dict(presensi._get_active_assignment(int(user["id"])))
    conn = presensi._db_connect()
    try:
        onsite_policy = conn.execute(
            """
            SELECT id FROM work_mode_policies
            WHERE key = 'ONSITE' AND is_active = 1
              AND (tenant_id = ? OR tenant_id IS NULL)
            ORDER BY CASE WHEN tenant_id = ? THEN 0 ELSE 1 END, id
            LIMIT 1
            """,
            (tenant_id, tenant_id),
        ).fetchone()
    finally:
        conn.close()
    shift_id = presensi._create_shift(
        shift_name,
        "08:00",
        "17:00",
        0,
        tenant_id=tenant_id,
        minimum_work_minutes=480,
    )
    return presensi._upsert_employee_roster(
        {
            "tenant_id": tenant_id,
            "employee_id": int(employee["id"]),
            "employee_user_id": int(user["id"]),
            "assignment_id": int(assignment["id"]),
            "client_id": assignment.get("client_id"),
            "site_id": int(assignment["site_id"]),
            "shift_id": shift_id,
            "work_mode_policy_id": int(onsite_policy["id"]),
            "work_mode": "ONSITE",
            "roster_date": roster_date or presensi._today_key(),
            "status": "scheduled",
            "source": "operational_workflow_test",
        }
    )


def test_staff_ho_phase1_schema_defaults_are_additive(operational_workflow_db):
    tenant_id = presensi._provision_tenant_foundation(
        tenant_name="Staff HO Phase 1 Tenant",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        initial_admin_email="staff.ho.phase1.admin@test.local",
        initial_admin_name="Staff HO Phase 1 Admin",
    )["tenant_id"]

    assert presensi._tenant_ho_attendance_enabled(tenant_id) is True

    settings = _one(
        operational_workflow_db,
        "SELECT enable_internal_ho_attendance FROM tenant_settings WHERE tenant_id = ?",
        (tenant_id,),
    )
    customer_client_count = _one(
        operational_workflow_db,
        "SELECT COUNT(*) AS total FROM clients WHERE tenant_id = ? AND scope_type = ?",
        (tenant_id, presensi.WORKFORCE_SCOPE_CUSTOMER),
    )
    customer_site_count = _one(
        operational_workflow_db,
        "SELECT COUNT(*) AS total FROM sites WHERE tenant_id = ? AND scope_type = ?",
        (tenant_id, presensi.WORKFORCE_SCOPE_CUSTOMER),
    )
    ho_client = _one(
        operational_workflow_db,
        "SELECT scope_type, is_internal, is_default FROM clients WHERE tenant_id = ? AND scope_type = ? ORDER BY id LIMIT 1",
        (tenant_id, presensi.WORKFORCE_SCOPE_INTERNAL_HO),
    )
    ho_site = _one(
        operational_workflow_db,
        "SELECT scope_type, is_internal, is_default FROM sites WHERE tenant_id = ? AND scope_type = ? ORDER BY id LIMIT 1",
        (tenant_id, presensi.WORKFORCE_SCOPE_INTERNAL_HO),
    )

    assert settings["enable_internal_ho_attendance"] == 1
    assert customer_client_count["total"] == 0
    assert customer_site_count["total"] == 0
    assert dict(ho_client) == {"scope_type": presensi.WORKFORCE_SCOPE_INTERNAL_HO, "is_internal": 1, "is_default": 1}
    assert dict(ho_site) == {"scope_type": presensi.WORKFORCE_SCOPE_INTERNAL_HO, "is_internal": 1, "is_default": 1}
    assert presensi._internal_ho_scope_status(tenant_id)["ready"] is True
    assert presensi._tenant_operational_readiness(tenant_id)["active_site_count"] == 1
    assert presensi._normalize_workforce_scope_type("staff_ho") == presensi.WORKFORCE_SCOPE_INTERNAL_HO
    assert presensi._normalize_workforce_scope_type("fallback") == presensi.WORKFORCE_SCOPE_SYSTEM_DEFAULT
    assert presensi._normalize_workforce_scope_type("unknown") == presensi.WORKFORCE_SCOPE_CUSTOMER

    conn = sqlite3.connect(operational_workflow_db)
    try:
        conn.execute(
            "UPDATE tenant_settings SET enable_internal_ho_attendance = 0 WHERE tenant_id = ?",
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    assert presensi._tenant_ho_attendance_enabled(tenant_id) is False


def test_staff_ho_phase2_helpers_and_readiness_gate_are_explicit(operational_workflow_db):
    tenant_id = presensi._provision_tenant_foundation(
        tenant_name="Staff HO Phase 2 Tenant",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        initial_admin_email="staff.ho.phase2.admin@test.local",
        initial_admin_name="Staff HO Phase 2 Admin",
    )["tenant_id"]
    presensi._repair_operational_orphans(tenant_id)

    readiness_on = presensi._tenant_operational_readiness(tenant_id)
    ho_gate_on = next(item for item in readiness_on["items"] if item["key"] == "internal_ho_attendance")
    ho_client = presensi._get_or_create_internal_ho_client(tenant_id)
    ho_site = presensi._get_or_create_internal_ho_site(tenant_id, ho_client["id"])
    ho_policy = presensi._internal_ho_policy_for_tenant(tenant_id)

    assert ho_gate_on["ok"] is True
    assert ho_gate_on["skipped"] is False
    assert ho_client["scope_type"] == presensi.WORKFORCE_SCOPE_INTERNAL_HO
    assert ho_client["is_internal"] == 1
    assert ho_site["scope_type"] == presensi.WORKFORCE_SCOPE_INTERNAL_HO
    assert ho_site["is_internal"] == 1
    assert ho_policy["scope_type"] == "SITE"
    assert int(ho_policy["site_id"]) == int(ho_site["id"])
    assert presensi._employee_scope_type({"site_id": ho_site["id"]}) == presensi.WORKFORCE_SCOPE_INTERNAL_HO

    presensi._set_tenant_ho_attendance_enabled(tenant_id, False)
    readiness_off = presensi._tenant_operational_readiness(tenant_id)
    ho_gate_off = next(item for item in readiness_off["items"] if item["key"] == "internal_ho_attendance")

    assert ho_gate_off["ok"] is True
    assert ho_gate_off["skipped"] is True
    assert presensi._internal_ho_scope_status(tenant_id)["ready"] is True

    presensi._set_tenant_ho_attendance_enabled(tenant_id, True)
    repair = presensi._repair_operational_orphans(tenant_id)
    ho_repair = repair["repairs"]["internal_ho_scope"]
    assert ho_repair["ready"] is True

    readiness_repaired = presensi._tenant_operational_readiness(tenant_id)
    ho_gate_ready = next(item for item in readiness_repaired["items"] if item["key"] == "internal_ho_attendance")
    assert ho_gate_ready["ok"] is True
    assert ho_gate_ready["skipped"] is False


def test_staff_ho_phase3_settings_ui_toggle_and_repair(operational_workflow_db):
    tenant_id = presensi._provision_tenant_foundation(
        tenant_name="Staff HO Phase 3 Tenant",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        initial_admin_email="staff.ho.phase3.owner@test.local",
        initial_admin_name="Staff HO Phase 3 Owner",
    )["tenant_id"]
    _complete_company_profile(operational_workflow_db, tenant_id)
    presensi._repair_operational_orphans(tenant_id)
    presensi._set_tenant_ho_attendance_enabled(tenant_id, False)
    admin_id = presensi._create_user(
        name="Staff HO Phase 3 Admin",
        email="staff.ho.phase3.admin@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=tenant_id,
        tier="enterprise",
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=admin_id,
            email="staff.ho.phase3.admin@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )

        off_page = client.get("/dashboard/admin/settings?tab=opr_readiness")
        ho_client_before_toggle = presensi._get_or_create_internal_ho_client(tenant_id)
        toggle_on = client.post(
            "/dashboard/admin/settings/internal-ho/toggle",
            data=MultiDict([
                ("csrf_token", CSRF),
                ("enable_internal_ho_attendance", "0"),
                ("enable_internal_ho_attendance", "1"),
            ]),
            follow_redirects=True,
        )
        ho_gate_after_toggle_on = next(
            item for item in presensi._tenant_operational_readiness(tenant_id)["items"]
            if item["key"] == "internal_ho_attendance"
        )
        toggle_off = client.post(
            "/dashboard/admin/settings/internal-ho/toggle",
            data={"csrf_token": CSRF, "enable_internal_ho_attendance": "0"},
            follow_redirects=True,
        )

    assert off_page.status_code == 200
    off_html = off_page.get_data(as_text=True)
    assert "Internal HO Attendance" in off_html
    assert "Toggle Internal HO Attendance OFF; gate dilewati dan tidak blocking." in off_html
    assert "Create/Repair HO Scope" not in off_html
    assert ">Add-on</a>" not in off_html
    assert ho_client_before_toggle is not None

    assert toggle_on.status_code == 200
    toggle_on_html = toggle_on.get_data(as_text=True)
    assert "Internal HO Attendance diaktifkan." in toggle_on_html
    assert "Client, site, dan policy Head Office siap." in toggle_on_html
    assert ho_gate_after_toggle_on["ok"] is True

    assert presensi._internal_ho_scope_status(tenant_id)["ready"] is True

    assert toggle_off.status_code == 200
    assert "Internal HO Attendance dinonaktifkan." in toggle_off.get_data(as_text=True)
    ho_gate_off = next(
        item for item in presensi._tenant_operational_readiness(tenant_id)["items"]
        if item["key"] == "internal_ho_attendance"
    )
    assert ho_gate_off["ok"] is True
    assert ho_gate_off["skipped"] is True


def test_staff_ho_phase4_employee_form_scope_validation_and_auto_assign(operational_workflow_db):
    tenant_id = presensi._provision_tenant_foundation(
        tenant_name="Staff HO Phase 4 Tenant",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        initial_admin_email="staff.ho.phase4.owner@test.local",
        initial_admin_name="Staff HO Phase 4 Owner",
    )["tenant_id"]
    _complete_company_profile(operational_workflow_db, tenant_id)
    presensi._repair_operational_orphans(tenant_id)
    presensi._set_tenant_ho_attendance_enabled(tenant_id, False)
    customer_scope = _create_customer_client_site(
        operational_workflow_db,
        tenant_id,
        client_name="Phase 4 Customer",
        site_name="Phase 4 Customer Site",
    )
    admin_id = presensi._create_user(
        name="Staff HO Phase 4 Admin",
        email="staff.ho.phase4.admin@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=tenant_id,
        tier="enterprise",
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=admin_id,
            email="staff.ho.phase4.admin@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )

        rejected = client.post(
            "/dashboard/admin/employees/create",
            data=_employee_payload(
                nik="NIK-HO-OFF-001",
                name="HO Toggle Off",
                email="ho.toggle.off@test.local",
                no_hp="081244440001",
                workforce_scope=presensi.WORKFORCE_SCOPE_INTERNAL_HO,
                gender="Laki-laki",
                status_nikah="Belum menikah",
            ),
            follow_redirects=True,
        )
        client.post(
            "/dashboard/admin/settings/internal-ho/toggle",
            data={"csrf_token": CSRF, "enable_internal_ho_attendance": "1"},
            follow_redirects=True,
        )
        employee_page = client.get("/dashboard/admin/employees/create")
        created_ho = client.post(
            "/dashboard/admin/employees/create",
            data=_employee_payload(
                nik="NIK-HO-ON-001",
                name="HO Staff Active",
                email="ho.staff.active@test.local",
                no_hp="081244440002",
                workforce_scope=presensi.WORKFORCE_SCOPE_INTERNAL_HO,
                gender="Laki-laki",
                status_nikah="Belum menikah",
            ),
            follow_redirects=True,
        )
        created_outsource = client.post(
            "/dashboard/admin/employees/create",
            data=_employee_payload(
                nik="NIK-OUTSOURCE-001",
                name="Pegawai Penempatan Client Active",
                email="outsource.staff.active@test.local",
                no_hp="081244440003",
                site_id=str(customer_scope["site_id"]),
                workforce_scope=presensi.WORKFORCE_SCOPE_CUSTOMER,
                gender="Laki-laki",
                status_nikah="Belum menikah",
            ),
            follow_redirects=True,
        )

    assert rejected.status_code == 200
    assert "Internal HO Attendance belum aktif untuk tenant ini." in rejected.get_data(as_text=True)
    assert presensi._employee_by_email("ho.toggle.off@test.local", only_active=False) is None

    assert employee_page.status_code == 200
    employee_page_html = employee_page.get_data(as_text=True)
    assert "Tipe Pegawai" in employee_page_html
    assert "Internal Head Office" in employee_page_html

    assert created_ho.status_code == 200
    assert "Pegawai berhasil ditambahkan" in created_ho.get_data(as_text=True)
    ho_employee = dict(presensi._employee_by_email("ho.staff.active@test.local", only_active=False))
    ho_status = presensi._internal_ho_scope_status(tenant_id)
    assert presensi._employee_scope_type(ho_employee) == presensi.WORKFORCE_SCOPE_INTERNAL_HO
    assert int(ho_employee["site_id"]) == int(ho_status["site"]["id"])
    ho_user = presensi._get_user_by_email("ho.staff.active@test.local")
    ho_assignment = presensi._get_active_assignment(int(ho_user["id"]))
    assert int(ho_assignment["site_id"]) == int(ho_status["site"]["id"])

    assert created_outsource.status_code == 200
    outsource_employee = dict(presensi._employee_by_email("outsource.staff.active@test.local", only_active=False))
    assert presensi._employee_scope_type(outsource_employee) == presensi.WORKFORCE_SCOPE_CUSTOMER


def test_employee_form_assignment_entry_keeps_divisi_project_separate(operational_workflow_db):
    tenant_id = presensi._provision_tenant_foundation(
        tenant_name="Employee Assignment Entry Tenant",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        initial_admin_email="assignment.entry.owner@test.local",
        initial_admin_name="Assignment Entry Owner",
    )["tenant_id"]
    _complete_company_profile(operational_workflow_db, tenant_id)
    presensi._repair_operational_orphans(tenant_id)
    first_scope = _create_customer_client_site(
        operational_workflow_db, tenant_id,
        client_name="Assignment Entry Client A", site_name="Papertech Site",
    )
    second_scope = _create_customer_client_site(
        operational_workflow_db, tenant_id,
        client_name="Assignment Entry Client B", site_name="Papertech Site 2",
    )
    admin_id = presensi._create_user(
        name="Assignment Entry Admin",
        email="assignment.entry.admin@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=tenant_id,
        tier="enterprise",
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=admin_id,
            email="assignment.entry.admin@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )
        create_form = client.get("/dashboard/admin/employees/create")
        created = client.post(
            "/dashboard/admin/employees/create",
            data=_employee_payload(
                nik="NIK-ASSIGNMENT-ENTRY-001",
                name="Employee Assignment Entry",
                email="employee.assignment.entry@test.local",
                no_hp="081277700001",
                assignment_site_id=str(first_scope["site_id"]),
                project_or_division_name="Divisi Project Import Tetap",
                workforce_scope=presensi.WORKFORCE_SCOPE_CUSTOMER,
                gender="Laki-laki",
                status_nikah="Belum menikah",
            ),
        )

        employee = dict(
            presensi._employee_by_email(
                "employee.assignment.entry@test.local", only_active=False
            )
        )
        updated = client.post(
            f"/dashboard/admin/employees/{employee['id']}/update",
            data=_employee_payload(
                nik="NIK-ASSIGNMENT-ENTRY-001",
                name="Employee Assignment Entry",
                email="employee.assignment.entry@test.local",
                no_hp="081277700001",
                assignment_site_id=str(second_scope["site_id"]),
                project_or_division_name="Divisi Project Import Tetap",
                workforce_scope=presensi.WORKFORCE_SCOPE_CUSTOMER,
                gender="Laki-laki",
                status_nikah="Belum menikah",
            ),
            follow_redirects=True,
        )
        assignment_master = client.get("/dashboard/admin/assignments?tab=list")

    create_html = create_form.get_data(as_text=True)
    assert 'id="employee-assignment" name="assignment_site_id"' in create_html
    assert "Divisi Project" in create_html
    assert created.status_code == 302
    assert updated.status_code == 200
    assert "Assignment aktif tersambung ke Master Assignment" in updated.get_data(as_text=True)

    employment = _one(
        operational_workflow_db,
        """SELECT project_or_division_name FROM employee_employments
           WHERE employee_id = ? AND deleted_at IS NULL LIMIT 1""",
        (employee["id"],),
    )
    assignments = _all(
        operational_workflow_db,
        """SELECT site_id, status FROM assignments
           WHERE employee_id = ? ORDER BY id""",
        (employee["id"],),
    )
    assert employment["project_or_division_name"] == "Divisi Project Import Tetap"
    assert [(row["site_id"], row["status"]) for row in assignments] == [
        (first_scope["site_id"], "ENDED"),
        (second_scope["site_id"], "ACTIVE"),
    ]
    employee_user = presensi._get_user_by_email("employee.assignment.entry@test.local")
    active_assignment = presensi._get_active_assignment(int(employee_user["id"]))
    assert int(active_assignment["site_id"]) == second_scope["site_id"]
    assignment_html = assignment_master.get_data(as_text=True)
    assert "Employee Assignment Entry" in assignment_html
    assert "Papertech Site 2" in assignment_html


def test_staff_ho_phase5_reports_and_payroll_workforce_filters(operational_workflow_db):
    tenant_id = presensi._provision_tenant_foundation(
        tenant_name="Staff HO Phase 5 Tenant",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        initial_admin_email="staff.ho.phase5.owner@test.local",
        initial_admin_name="Staff HO Phase 5 Owner",
    )["tenant_id"]
    _complete_company_profile(operational_workflow_db, tenant_id)
    presensi._repair_operational_orphans(tenant_id)
    presensi._set_tenant_ho_attendance_enabled(tenant_id, True)
    presensi._internal_ho_scope_status(tenant_id, create=True)
    customer_scope = _create_customer_client_site(
        operational_workflow_db,
        tenant_id,
        client_name="Phase 5 Customer",
        site_name="Phase 5 Customer Site",
    )
    admin_id = presensi._create_user(
        name="Staff HO Phase 5 Admin",
        email="staff.ho.phase5.admin@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=tenant_id,
        tier="enterprise",
    )

    attendance_date = "2026-06-27"
    period = "2026-06"
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=admin_id,
            email="staff.ho.phase5.admin@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )
        create_ho = client.post(
            "/dashboard/admin/employees/create",
            data=_employee_payload(
                nik="NIK-HO-FILTER-001",
                name="HO Filter Staff",
                email="ho.filter.staff@test.local",
                no_hp="081255550001",
                workforce_scope=presensi.WORKFORCE_SCOPE_INTERNAL_HO,
                gender="Laki-laki",
                status_nikah="Belum menikah",
            ),
            follow_redirects=True,
        )
        create_outsource = client.post(
            "/dashboard/admin/employees/create",
            data=_employee_payload(
                nik="NIK-OUT-FILTER-001",
                name="Outsource Filter Staff",
                email="outsource.filter.staff@test.local",
                no_hp="081255550002",
                site_id=str(customer_scope["site_id"]),
                workforce_scope=presensi.WORKFORCE_SCOPE_CUSTOMER,
                gender="Laki-laki",
                status_nikah="Belum menikah",
            ),
            follow_redirects=True,
        )

    assert create_ho.status_code == 200
    assert create_outsource.status_code == 200

    ho_employee = dict(presensi._employee_by_email("ho.filter.staff@test.local", only_active=False))
    outsource_employee = dict(presensi._employee_by_email("outsource.filter.staff@test.local", only_active=False))
    conn = sqlite3.connect(operational_workflow_db)
    try:
        conn.execute(
            """
            INSERT INTO attendance (
                tenant_id, employee_id, client_id, site_id, branch_id,
                employee_name, employee_email, date, time, action, method, source, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'checkin', 'gps', 'test', ?)
            """,
            (
                tenant_id,
                ho_employee["id"],
                ho_employee["client_id"],
                ho_employee["site_id"],
                ho_employee["site_id"],
                ho_employee["name"],
                ho_employee["email"],
                attendance_date,
                "08:00",
                f"{attendance_date} 08:00:00",
            ),
        )
        conn.execute(
            """
            INSERT INTO attendance (
                tenant_id, employee_id, client_id, site_id, branch_id,
                employee_name, employee_email, date, time, action, method, source, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'checkin', 'gps', 'test', ?)
            """,
            (
                tenant_id,
                outsource_employee["id"],
                outsource_employee["client_id"],
                outsource_employee["site_id"],
                outsource_employee["site_id"],
                outsource_employee["name"],
                outsource_employee["email"],
                attendance_date,
                "08:10",
                f"{attendance_date} 08:10:00",
            ),
        )
        conn.commit()
    finally:
        conn.close()

    _ensure_approved_payroll_authority(
        operational_workflow_db,
        "ho.filter.staff@test.local",
        period,
    )
    _ensure_approved_payroll_authority(
        operational_workflow_db,
        "outsource.filter.staff@test.local",
        period,
    )

    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=admin_id,
            email="staff.ho.phase5.admin@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )
        generate_ho = client.post(
            "/api/payroll/generate",
            json={
                "csrf_token": CSRF,
                "period": period,
                "employee_email": "ho.filter.staff@test.local",
                "salary_base": 4000000,
                "workforce_scope": presensi.WORKFORCE_SCOPE_INTERNAL_HO,
            },
        )
        generate_outsource = client.post(
            "/api/payroll/generate",
            json={
                "csrf_token": CSRF,
                "period": period,
                "employee_email": "outsource.filter.staff@test.local",
                "salary_base": 3500000,
                "workforce_scope": presensi.WORKFORCE_SCOPE_CUSTOMER,
            },
        )
        report_all = client.get(f"/api/reports/attendance?start_date={attendance_date}&end_date={attendance_date}")
        report_ho = client.get(
            f"/api/reports/attendance?start_date={attendance_date}&end_date={attendance_date}&workforce_scope=internal_ho"
        )
        report_outsource = client.get(
            f"/api/reports/attendance?start_date={attendance_date}&end_date={attendance_date}&workforce_scope=customer"
        )
        summary_ho = client.get(
            f"/api/reports/summary?start_date={attendance_date}&end_date={attendance_date}&workforce_scope=internal_ho"
        )
        payroll_all = client.get(f"/api/payroll/list?period={period}")
        payroll_ho = client.get(f"/api/payroll/list?period={period}&workforce_scope=internal_ho")
        payroll_outsource = client.get(f"/api/payroll/list?period={period}&workforce_scope=customer")

    assert generate_ho.status_code == 200, generate_ho.get_json()
    assert generate_ho.get_json()["data"]["workforce_scope"] == presensi.WORKFORCE_SCOPE_INTERNAL_HO
    assert generate_outsource.status_code == 200, generate_outsource.get_json()
    assert generate_outsource.get_json()["data"]["workforce_scope"] == presensi.WORKFORCE_SCOPE_CUSTOMER

    assert report_all.status_code == 200
    assert sorted(row["employee_email"] for row in report_all.get_json()["data"]) == [
        "ho.filter.staff@test.local",
        "outsource.filter.staff@test.local",
    ]
    assert report_ho.status_code == 200
    assert [row["employee_email"] for row in report_ho.get_json()["data"]] == ["ho.filter.staff@test.local"]
    assert report_ho.get_json()["data"][0]["workforce_scope"] == presensi.WORKFORCE_SCOPE_INTERNAL_HO
    assert report_ho.get_json()["data"][0]["site_scope_type"] == presensi.WORKFORCE_SCOPE_INTERNAL_HO
    assert report_outsource.status_code == 200
    assert [row["employee_email"] for row in report_outsource.get_json()["data"]] == ["outsource.filter.staff@test.local"]
    assert report_outsource.get_json()["data"][0]["workforce_scope"] == presensi.WORKFORCE_SCOPE_CUSTOMER
    assert summary_ho.status_code == 200
    assert summary_ho.get_json()["data"]["workforce_summary"][presensi.WORKFORCE_SCOPE_INTERNAL_HO] == 1

    assert payroll_all.status_code == 200
    assert sorted(row["employee_email"] for row in payroll_all.get_json()["data"]) == [
        "ho.filter.staff@test.local",
        "outsource.filter.staff@test.local",
    ]
    assert payroll_ho.status_code == 200
    assert [row["employee_email"] for row in payroll_ho.get_json()["data"]] == ["ho.filter.staff@test.local"]
    assert payroll_ho.get_json()["data"][0]["workforce_scope"] == presensi.WORKFORCE_SCOPE_INTERNAL_HO
    assert payroll_outsource.status_code == 200
    assert [row["employee_email"] for row in payroll_outsource.get_json()["data"]] == ["outsource.filter.staff@test.local"]
    assert payroll_outsource.get_json()["data"][0]["workforce_scope"] == presensi.WORKFORCE_SCOPE_CUSTOMER


def test_staff_ho_phase6_production_hardening_surfaces_and_seed_script(operational_workflow_db, tmp_path):
    tenant_id = presensi._provision_tenant_foundation(
        tenant_name="Staff HO Phase 6 Tenant",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        initial_admin_email="staff.ho.phase6.owner@test.local",
        initial_admin_name="Staff HO Phase 6 Owner",
    )["tenant_id"]
    _complete_company_profile(operational_workflow_db, tenant_id)
    presensi._repair_operational_orphans(tenant_id)
    customer_scope = _create_customer_client_site(
        operational_workflow_db,
        tenant_id,
        client_name="Phase 6 Customer",
        site_name="Phase 6 Customer Site",
    )
    admin_id = presensi._create_user(
        name="Staff HO Phase 6 Admin",
        email="staff.ho.phase6.admin@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=tenant_id,
        tier="enterprise",
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=admin_id,
            email="staff.ho.phase6.admin@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )
        client.post(
            "/dashboard/admin/settings/internal-ho/toggle",
            data={"csrf_token": CSRF, "enable_internal_ho_attendance": "1"},
            follow_redirects=True,
        )
        create_ho = client.post(
            "/dashboard/admin/employees/create",
            data=_employee_payload(
                nik="NIK-HO-HARDEN-001",
                name="HO Harden Staff",
                email="ho.harden.staff@test.local",
                no_hp="081266660001",
                workforce_scope=presensi.WORKFORCE_SCOPE_INTERNAL_HO,
                gender="Laki-laki",
                status_nikah="Belum menikah",
            ),
            follow_redirects=True,
        )
        create_outsource = client.post(
            "/dashboard/admin/employees/create",
            data=_employee_payload(
                nik="NIK-OUT-HARDEN-001",
                name="Outsource Harden Staff",
                email="outsource.harden.staff@test.local",
                no_hp="081266660002",
                site_id=str(customer_scope["site_id"]),
                workforce_scope=presensi.WORKFORCE_SCOPE_CUSTOMER,
                gender="Laki-laki",
                status_nikah="Belum menikah",
            ),
            follow_redirects=True,
        )
        settings_page = client.get("/dashboard/admin/settings?tab=opr_readiness")
        employees_page = client.get("/dashboard/admin/employees")
        reports_page = client.get("/dashboard/admin/reports")
        payroll_page = client.get("/dashboard/admin/payroll")

    assert create_ho.status_code == 200
    assert create_outsource.status_code == 200
    checklist = presensi._internal_ho_operator_checklist(tenant_id)
    assert checklist["ready"] is True
    assert checklist["ho_employee_count"] == 1
    assert checklist["customer_employee_count"] >= 1

    assert settings_page.status_code == 200
    assert "Client, site, dan policy Head Office siap." in settings_page.get_data(as_text=True)
    assert employees_page.status_code == 200
    employees_html = employees_page.get_data(as_text=True)
    assert "Employee List" in employees_html
    assert "HO Harden Staff" in employees_html
    assert reports_page.status_code == 200
    reports_html = reports_page.get_data(as_text=True)
    assert "workforceScopeSelect" in reports_html
    assert "Workforce Scope" in reports_html
    assert payroll_page.status_code == 200
    payroll_html = payroll_page.get_data(as_text=True)
    assert "workforceScopeSelect" in payroll_html
    assert "Client Scope Type" in payroll_html

    seed_db = tmp_path / "staff_ho_seed.db"
    result = subprocess.run(
        [
            sys.executable,
            "scripts/staff_ho_seed.py",
            "--db",
            str(seed_db),
        ],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["ok"] is True
    assert payload["checklist"]["ready"] is True
    assert payload["checklist"]["ho_employee_count"] == 1
    assert payload["checklist"]["customer_employee_count"] >= 1


def test_staff_ho_phase7_default_on_and_protected_ho_scope(operational_workflow_db):
    tenant_id = presensi._provision_tenant_foundation(
        tenant_name="Staff HO Phase 7 Tenant",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        initial_admin_email="staff.ho.phase7.owner@test.local",
        initial_admin_name="Staff HO Phase 7 Owner",
    )["tenant_id"]
    _complete_company_profile(operational_workflow_db, tenant_id)
    status = presensi._internal_ho_scope_status(tenant_id)
    ho_client_id = int(status["client"]["id"])
    ho_site_id = int(status["site"]["id"])
    ho_policy_id = int(status["policy"]["policy_id"])
    admin_id = presensi._create_user(
        name="Staff HO Phase 7 Admin",
        email="staff.ho.phase7.admin@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=tenant_id,
        tier="enterprise",
    )

    assert presensi._tenant_ho_attendance_enabled(tenant_id) is True
    assert status["ready"] is True

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=admin_id,
            email="staff.ho.phase7.admin@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )
        clients_page = client.get("/dashboard/admin/clients")
        sites_page = client.get("/dashboard/admin/sites")
        policies_page = client.get("/dashboard/admin/policies")
        delete_client = client.post(
            f"/dashboard/admin/clients/{ho_client_id}/delete",
            data={"csrf_token": CSRF},
            follow_redirects=True,
        )
        toggle_site = client.post(
            f"/dashboard/admin/settings/sites/{ho_site_id}/toggle",
            data={"csrf_token": CSRF},
            follow_redirects=True,
        )
        delete_site = client.post(
            f"/dashboard/admin/settings/sites/{ho_site_id}/delete",
            data={"csrf_token": CSRF},
            follow_redirects=True,
        )
        delete_policy = client.post(
            f"/dashboard/admin/policies/{ho_policy_id}/delete",
            data={"csrf_token": CSRF},
            follow_redirects=True,
        )
        end_policy = client.post(
            f"/dashboard/admin/policies/{ho_policy_id}/end",
            data={"csrf_token": CSRF},
            follow_redirects=True,
        )
        toggle_off = client.post(
            "/dashboard/admin/settings/internal-ho/toggle",
            data={"csrf_token": CSRF, "enable_internal_ho_attendance": "0"},
            follow_redirects=True,
        )

    assert clients_page.status_code == 200
    clients_html = clients_page.get_data(as_text=True)
    assert "Protected" in clients_html
    assert sites_page.status_code == 200
    sites_html = sites_page.get_data(as_text=True)
    assert "Head Office - Main Office" in sites_html
    assert "Protected" in sites_html
    assert policies_page.status_code == 200
    policies_html = policies_page.get_data(as_text=True)
    assert "Head Office - Main Office" in policies_html
    assert "Protected" in policies_html

    assert delete_client.status_code == 200
    assert "Client Head Office internal tidak dapat dihapus." in delete_client.get_data(as_text=True)
    assert toggle_site.status_code == 200
    assert "Site Head Office internal wajib tetap aktif." in toggle_site.get_data(as_text=True)
    assert delete_site.status_code == 200
    assert "Site Head Office internal tidak dapat dihapus." in delete_site.get_data(as_text=True)
    assert delete_policy.status_code == 200
    assert "Policy Head Office internal tidak dapat dihapus." in delete_policy.get_data(as_text=True)
    assert end_policy.status_code == 200
    assert "Policy Head Office internal tidak dapat ditutup." in end_policy.get_data(as_text=True)

    ho_client = _one(operational_workflow_db, "SELECT is_active FROM clients WHERE id = ?", (ho_client_id,))
    ho_site = _one(operational_workflow_db, "SELECT is_active FROM sites WHERE id = ?", (ho_site_id,))
    assert ho_client["is_active"] == 1
    assert ho_site["is_active"] == 1
    assert toggle_off.status_code == 200
    assert "Internal HO Attendance dinonaktifkan." in toggle_off.get_data(as_text=True)
    assert presensi._tenant_ho_attendance_enabled(tenant_id) is False
    assert presensi._internal_ho_scope_status(tenant_id)["ready"] is True
    policy_status = presensi._annotate_policy_statuses([presensi._get_policy_by_id(ho_policy_id)])[0]
    assert policy_status["effective_status"] == "ended"
    assert "Internal HO Attendance OFF" in policy_status["effective_status_help"]


def test_single_branch_registration_to_report_operational_workflow(operational_workflow_db):
    owner_id = presensi._create_user(
        name="Workflow Owner",
        email="workflow.owner@test.local",
        role=presensi.OWNER_ROLE_PLATFORM,
        password="secret123",
        tier="enterprise",
    )
    presensi._set_global_addons([])

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        registration = client.post(
            "/api/tenant/register",
            json={
                "company_name": "E2E Workflow Tenant",
                "organization_type": presensi.TENANT_ORG_SINGLE_BRANCH,
                "estimated_employees": 12,
                "estimated_branches": 1,
                "contact_name": "E2E PIC",
                "contact_email": "e2e.pic@test.local",
                "contact_phone": "0812000000",
                "notes": "E2E operational continuity smoke.",
            },
        )
        assert registration.status_code == 200
        request_id = registration.get_json()["data"]["id"]

        _session_user(client, user_id=owner_id, email="workflow.owner@test.local", role=presensi.OWNER_ROLE_PLATFORM)
        request_page = client.get(f"/platform/tenant-requests/{request_id}")
        approved = client.post(
            f"/platform/tenant-requests/{request_id}/approve",
            data={"csrf_token": CSRF},
        )
        assert request_page.status_code == 200
        assert approved.status_code == 200
        assert approved.headers["Cache-Control"] == "no-store, private"
        initial_password_match = re.search(r'data-initial-admin-password>([^<]+)', approved.get_data(as_text=True))
        assert initial_password_match is not None
        initial_password = initial_password_match.group(1)
        assert initial_password != "trial1234"
        assert initial_password not in approved.headers.get("Set-Cookie", "")
        repeated = client.post(
            f"/platform/tenant-requests/{request_id}/approve",
            data={"csrf_token": CSRF},
        )
        assert repeated.status_code == 302
        assert initial_password not in repeated.headers.get("Set-Cookie", "")

        provisioned = presensi._get_tenant_registration_request(request_id)
        tenant_id = provisioned["converted_tenant_id"]
        assert tenant_id
        assert provisioned["contact_email"] == "e2e.pic@test.local"
        assert presensi._tenant_module_enabled(tenant_id, presensi.MODULE_PAYROLL) is True
        onboarding_audits = _all(
            operational_workflow_db,
            """
            SELECT action, entity_type
            FROM audit_logs
            WHERE tenant_id = ? AND entity_type = 'tenant_onboarding'
            """,
            (tenant_id,),
        )
        onboarding_actions = {row["action"] for row in onboarding_audits}
        assert "tenant_provision_started" in onboarding_actions
        assert "tenant_provision_completed" in onboarding_actions

        foundation_profile = presensi._get_company_profile(tenant_id)
        assert foundation_profile is not None
        assert foundation_profile["primary_contact_email"] == "e2e.pic@test.local"
        assert int(foundation_profile["is_completed"] or 0) == 0
        assert presensi._company_profile_completed(tenant_id) is False

        pic = presensi._get_user_by_email("e2e.pic@test.local")
        assert pic is not None
        assert pic["theme_preference"] == "light"
        login_response = client.post(
            "/api/auth/login",
            json={
                "identifier": "e2e.pic@test.local",
                "email": "e2e.pic@test.local",
                "password": initial_password,
                "login_type": "email",
                "theme": "light",
            },
        )
        assert login_response.status_code == 200
        assert login_response.get_json()["ok"] is True
        pic_id = int(pic["id"])
        _session_user(client, user_id=pic_id, email="e2e.pic@test.local", role="hr_superadmin", tenant_id=tenant_id)
        gated_dashboard = client.get("/dashboard/admin/")
        assert gated_dashboard.status_code == 302
        assert gated_dashboard.headers["Location"].endswith("/dashboard/admin/onboarding/company-profile")

        _complete_company_profile(operational_workflow_db, tenant_id)
        presensi._apply_company_profile_to_ho_site(tenant_id, force=True)

        site = _one(
            operational_workflow_db,
            "SELECT id, client_id FROM sites WHERE tenant_id = ? ORDER BY id LIMIT 1",
            (tenant_id,),
        )
        assert site is not None

        _session_user(client, user_id=pic_id, email="e2e.pic@test.local", role="hr_superadmin", tenant_id=tenant_id)
        assert client.get("/tenant/console").status_code == 200
        assert client.get("/dashboard/admin/").status_code == 200

        role_setup = client.post(
            "/dashboard/admin/settings/roles/update",
            data={
                "csrf_token": CSRF,
                "role": "admin_asistent",
                "view_attendance": "1",
                "manage_employees": "1",
                "manage_payroll": "1",
                "view_reports": "1",
            },
        )
        assert role_setup.status_code == 302

        site_update = client.post(
            f"/dashboard/admin/settings/sites/{site['id']}/update",
            data={
                "csrf_token": CSRF,
                "client_id": str(site["client_id"] or ""),
                "name": "Kantor Utama E2E",
                "pic_name": "Koordinator E2E",
                "pic_email": "koordinator.e2e@test.local",
                "timezone": "Asia/Jakarta",
                "work_mode": "ONSITE",
                "shift_mode": "2",
                "latitude": "-6.200000",
                "longitude": "106.800000",
                "radius_meters": "100",
                "notes": "Lokasi utama E2E.",
            },
        )
        assert site_update.status_code == 302

        policy = client.post(
            "/dashboard/admin/policies/create",
            data={
                "csrf_token": CSRF,
                "scope_type": "GLOBAL",
                "effective_from": "2026-06-01",
                "work_duration_minutes": "480",
                "grace_minutes": "15",
                "allow_gps": "1",
                "allow_qr": "0",
                "require_selfie": "0",
                "auto_checkout": "0",
                "payroll_scheme": presensi.PAYROLL_SCHEME_PRORATED,
                "payroll_schedule": presensi.PAYROLL_SCHEDULE_MONTH_END,
                "strict_proof_required": "0",
                "high_risk_behavior": "allow_with_flag",
            },
        )
        assert policy.status_code == 302

        employee_create = client.post(
            "/dashboard/admin/employees/create",
            data=_employee_payload(),
        )
        assert employee_create.status_code == 302

        employee_user = presensi._get_user_by_email("e2e.employee@test.local")
        assert employee_user is not None
        employee_user_id = int(employee_user["id"])
        assignment = presensi._get_active_assignment(employee_user_id)
        assert assignment is not None
        assert int(assignment["tenant_id"]) == int(tenant_id)
        employee_row = dict(presensi._employee_by_email("e2e.employee@test.local", only_active=False))
        onsite_policy = _one(
            operational_workflow_db,
            """
            SELECT id FROM work_mode_policies
            WHERE key = 'ONSITE' AND is_active = 1
              AND (tenant_id = ? OR tenant_id IS NULL)
            ORDER BY CASE WHEN tenant_id = ? THEN 0 ELSE 1 END, id
            LIMIT 1
            """,
            (tenant_id, tenant_id),
        )
        shift_id = presensi._create_shift(
            "Single Branch E2E Shift",
            "08:00",
            "17:00",
            0,
            tenant_id=tenant_id,
            minimum_work_minutes=480,
        )
        presensi._upsert_employee_roster(
            {
                "tenant_id": tenant_id,
                "employee_id": int(employee_row["id"]),
                "employee_user_id": employee_user_id,
                "assignment_id": int(assignment["id"]),
                "client_id": site["client_id"],
                "site_id": int(site["id"]),
                "shift_id": shift_id,
                "work_mode_policy_id": int(onsite_policy["id"]),
                "work_mode": "ONSITE",
                "roster_date": presensi._today_key(),
                "status": "scheduled",
                "source": "operational_workflow_test",
            }
        )

        _session_user(
            client,
            user_id=employee_user_id,
            email="e2e.employee@test.local",
            role="employee",
            tenant_id=tenant_id,
            client_id=site["client_id"],
            site_id=site["id"],
        )
        readiness = client.get("/api/attendance/readiness?action=checkin&method=gps")
        assert readiness.status_code == 200, readiness.get_json()
        readiness_data = readiness.get_json()["data"]
        assert readiness_data["ready"] is True
        assert readiness_data["blockers"] == []
        assert readiness_data["requires"]["location"] is True
        proof = client.get("/api/attendance/proof?action=checkin&method=gps")
        assert proof.status_code == 200
        assert proof.get_json()["data"]["readiness"]["ready"] is True
        checkin = client.post(
            "/api/attendance/checkin",
            data={
                "csrf_token": CSRF,
                "method": "gps",
                "lat": "-6.200000",
                "lng": "106.800000",
                "accuracy": "5",
                "attendance_proof": proof.get_json()["data"]["attendance_proof"],
            },
        )
        assert checkin.status_code == 200
        _session_user(
            client,
            user_id=pic_id,
            email="e2e.pic@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )
        live_attendance = client.get(f"/dashboard/admin/attendance?site_id={site['id']}")
        assert live_attendance.status_code == 200
        live_attendance_html = live_attendance.get_data(as_text=True)
        assert ("Live Report" in live_attendance_html or 'value="live" selected' in live_attendance_html)
        assert "e2e.employee@test.local" in live_attendance_html
        _session_user(
            client,
            user_id=employee_user_id,
            email="e2e.employee@test.local",
            role="employee",
            tenant_id=tenant_id,
            client_id=site["client_id"],
            site_id=site["id"],
        )
        checkout_proof = client.get("/api/attendance/proof?action=checkout&method=gps")
        checkout = client.post(
            "/api/attendance/checkout",
            data={
                "csrf_token": CSRF,
                "method": "gps",
                "lat": "-6.200000",
                "lng": "106.800000",
                "accuracy": "5",
                "attendance_proof": checkout_proof.get_json()["data"]["attendance_proof"],
            },
        )
        assert checkout.status_code == 200
        today_payload = client.get("/api/attendance/today?method=gps")
        assert today_payload.status_code == 200
        assert today_payload.get_json()["readiness"]["attendance_state"]["checked_in"] is True
        presensi._set_owner_console_addons([presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE], tenant_id)
        attendance_page = client.get("/dashboard/pegawai-enterprise/attendance")
        assert attendance_page.status_code == 200
        page_html = attendance_page.get_data(as_text=True)
        assert "data-v2-attendance-readiness-panel" in page_html
        assert "data-v2-attendance-readiness-list" in page_html
        assert "data-v2-attendance-action=\"checkin\"" in page_html

        attendance_date = checkin.get_json()["data"]["date"]
        period = (presensi.date.today().replace(day=1) - presensi.timedelta(days=1)).strftime("%Y-%m")
        attendance_row = _one(
            operational_workflow_db,
            """
            SELECT tenant_id, site_id, branch_id
            FROM attendance
            WHERE lower(employee_email) = ? AND lower(action) = 'checkin'
            ORDER BY id DESC LIMIT 1
            """,
            ("e2e.employee@test.local",),
        )
        assert attendance_row is not None
        assert int(attendance_row["tenant_id"]) == int(tenant_id)
        assert int(attendance_row["site_id"] or attendance_row["branch_id"]) == int(site["id"])
        _ensure_approved_payroll_authority(
            operational_workflow_db,
            "e2e.employee@test.local",
            period,
        )

        _session_user(client, user_id=pic_id, email="e2e.pic@test.local", role="hr_superadmin", tenant_id=tenant_id)
        generated = client.post(
            "/api/payroll/generate",
            json={
                "csrf_token": CSRF,
                "period": period,
                "employee_email": "e2e.employee@test.local",
                "salary_base": 3500000,
            },
        )
        assert generated.status_code == 200, generated.get_json()
        payroll_id = generated.get_json()["data"]["id"]
        listed = client.get(f"/api/payroll/list?period={period}")
        detail = client.get(f"/api/payroll/{payroll_id}")
        report = client.get(f"/api/reports/attendance?start_date={attendance_date}&end_date={attendance_date}&site_id={site['id']}")
        summary = client.get(f"/api/reports/summary?start_date={attendance_date}&end_date={attendance_date}&site_id={site['id']}")
        empty_report = client.get(f"/api/reports/attendance?start_date=2026-01-01&end_date=2026-01-01&site_id={site['id']}")
        admin_attendance = client.get(f"/dashboard/admin/attendance?site_id={site['id']}&from={attendance_date}&to={attendance_date}")
        attendance_csv = client.get(f"/dashboard/admin/attendance/csv?site_id={site['id']}&from={attendance_date}&to={attendance_date}")
        report_page = client.get("/dashboard/admin/reports")

    assert listed.status_code == 200
    assert [row["employee_email"] for row in listed.get_json()["data"]] == ["e2e.employee@test.local"]
    assert detail.status_code == 200
    assert detail.get_json()["data"]["employee_email"] == "e2e.employee@test.local"
    assert report.status_code == 200
    assert [row["employee_email"] for row in report.get_json()["data"]] == ["e2e.employee@test.local"]
    assert report.get_json()["meta"]["empty"] is False
    assert empty_report.status_code == 200
    assert empty_report.get_json()["meta"]["empty"] is True
    assert empty_report.get_json()["meta"]["empty_reason"] == "no_data"
    assert summary.status_code == 200
    assert summary.get_json()["data"]["total_checkins"] == 1
    assert admin_attendance.status_code == 200
    assert "e2e.employee@test.local" in admin_attendance.get_data(as_text=True)
    assert attendance_csv.status_code == 200
    assert attendance_csv.mimetype == "text/csv"
    assert "e2e.employee@test.local" in attendance_csv.get_data(as_text=True)
    assert report_page.status_code == 200


def test_tenant_registration_api_allows_active_session_with_csrf_header(operational_workflow_db):
    owner_id = presensi._create_user(
        name="Tenant Register Active Session Owner",
        email="tenant.register.active.session@test.local",
        role=presensi.OWNER_ROLE_PLATFORM,
        password="secret123",
        tier="enterprise",
    )
    payload = {
        "company_name": "Active Session Register Tenant",
        "organization_type": presensi.TENANT_ORG_SINGLE_BRANCH,
        "estimated_employees": 20,
        "estimated_branches": 1,
        "contact_name": "Active Session PIC",
        "contact_email": "active.session.pic@test.local",
        "contact_phone": "081200009999",
    }

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=owner_id,
            email="tenant.register.active.session@test.local",
            role=presensi.OWNER_ROLE_PLATFORM,
        )
        denied = client.post("/api/tenant/register", json=payload)
        assert denied.status_code == 403

        allowed = client.post(
            "/api/tenant/register",
            json=payload,
            headers={"X-CSRF-Token": CSRF},
        )
        assert allowed.status_code == 200
        body = allowed.get_json()
        assert body["ok"] is True
        assert body["data"]["company_name"] == "Active Session Register Tenant"


def test_attendance_readiness_reports_assignment_blocker_before_checkin(operational_workflow_db):
    tenant_id = presensi._provision_tenant_foundation(
        tenant_name="Readiness Blocker Tenant",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]
    employee_user_id = presensi._create_user(
        name="Readiness No Assignment",
        email="readiness.no.assignment@test.local",
        role="employee",
        password="secret123",
        tenant_id=tenant_id,
        tier="pro",
    )
    presensi._create_employee(
        nik="READY-NO-ASSIGN",
        name="Readiness No Assignment",
        email="readiness.no.assignment@test.local",
        no_hp="081288804",
        address="Jakarta",
        gender="L",
        status_nikah="single",
        notes=None,
        is_active=1,
        tenant_id=tenant_id,
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=employee_user_id,
            email="readiness.no.assignment@test.local",
            role="employee",
            tenant_id=tenant_id,
        )
        readiness = client.get("/api/attendance/readiness?action=checkin&method=gps")
        proof = client.get("/api/attendance/proof?action=checkin&method=gps")

    assert readiness.status_code == 409
    payload = readiness.get_json()
    assert payload["ok"] is False
    assert payload["data"]["ready"] is False
    assert payload["data"]["blockers"][0]["code"] == "assignment_missing"
    assert "penempatan aktif" in payload["message"]
    assert proof.status_code == 400
    assert proof.get_json()["data"]["readiness"]["blockers"][0]["code"] == "assignment_missing"


def test_attendance_gps_requires_site_geofence_and_admin_surfaces_render(operational_workflow_db):
    tenant_id = presensi._provision_tenant_foundation(
        tenant_name="GPS Fallback Tenant",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]
    _complete_company_profile(operational_workflow_db, tenant_id)
    admin_id = presensi._create_user(
        name="GPS Fallback Admin",
        email="gps.fallback.admin@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=tenant_id,
        tier="pro",
    )
    employee_user_id = presensi._create_user(
        name="GPS Fallback Employee",
        email="gps.fallback.employee@test.local",
        role="employee",
        password="secret123",
        tenant_id=tenant_id,
        tier="pro",
    )
    presensi._create_employee(
        nik="GPS-FALLBACK-001",
        name="GPS Fallback Employee",
        email="gps.fallback.employee@test.local",
        no_hp="081288806",
        address="Jakarta",
        gender="L",
        status_nikah="single",
        notes=None,
        is_active=1,
        tenant_id=tenant_id,
    )
    site = _one(
        operational_workflow_db,
        "SELECT id, client_id FROM sites WHERE tenant_id = ? ORDER BY id LIMIT 1",
        (tenant_id,),
    )
    assert site is not None
    presensi._create_assignment(employee_user_id, site["id"], None, "Staff", "2026-06-01", None, "ACTIVE")

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=admin_id,
            email="gps.fallback.admin@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )
        policy = client.post(
            "/dashboard/admin/policies/create",
            data={
                "csrf_token": CSRF,
                "scope_type": "GLOBAL",
                "effective_from": "2026-06-01",
                "work_duration_minutes": "480",
                "grace_minutes": "15",
                "allow_gps": "1",
                "allow_qr": "0",
                "require_selfie": "0",
                "auto_checkout": "0",
                "payroll_scheme": presensi.PAYROLL_SCHEME_PRORATED,
                "payroll_schedule": presensi.PAYROLL_SCHEDULE_MONTH_END,
                "strict_proof_required": "0",
                "high_risk_behavior": "allow_with_flag",
            },
        )
        assert policy.status_code == 302
        _ensure_today_roster(
            "gps.fallback.employee@test.local",
            tenant_id,
            shift_name="GPS Fallback Shift",
        )

        attendance_page = client.get(f"/dashboard/admin/attendance?site_id={site['id']}")
        payroll_page = client.get("/dashboard/admin/payroll")
        reports_page = client.get("/dashboard/admin/reports")

        _session_user(
            client,
            user_id=employee_user_id,
            email="gps.fallback.employee@test.local",
            role="employee",
            tenant_id=tenant_id,
            client_id=site["client_id"],
            site_id=site["id"],
        )
        readiness = client.get("/api/attendance/readiness?action=checkin&method=gps")

    assert attendance_page.status_code == 200
    attendance_html = attendance_page.get_data(as_text=True)
    assert "Live Report" in attendance_html
    assert 'data-attendance-project-filter' in attendance_html
    assert 'id="attendance-project-filter" name="site_id" aria-label="Pilih Project"' in attendance_html
    assert "Attendance per Site" not in attendance_html
    assert "site-toggle-grid" not in attendance_html
    assert payroll_page.status_code == 200
    payroll_html = payroll_page.get_data(as_text=True)
    assert "Payroll Management" in payroll_html
    assert "Skema Gaji &amp; Cutoff" in payroll_html
    assert reports_page.status_code == 200
    reports_html = reports_page.get_data(as_text=True)
    assert "Reports" in reports_html
    assert "Reports Sections" in reports_html
    assert readiness.status_code == 409, readiness.get_json()
    payload = readiness.get_json()["data"]
    assert payload["location_validation"]["site_geofence_configured"] is False
    assert payload["location_validation"]["fallback"] == "platform_default_radius"
    assert payload["blockers"][0]["code"] == "site_geofence_missing"


def test_summary_report_site_filter_does_not_mix_tenant_sites(operational_workflow_db):
    tenant_a = presensi._provision_tenant_foundation(
        tenant_name="Summary Site A",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]
    tenant_b = presensi._provision_tenant_foundation(
        tenant_name="Summary Site B",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]
    site_a = _one(
        operational_workflow_db,
        "SELECT id, client_id FROM sites WHERE tenant_id = ? ORDER BY id LIMIT 1",
        (tenant_a,),
    )
    site_b = _one(
        operational_workflow_db,
        "SELECT id, client_id FROM sites WHERE tenant_id = ? ORDER BY id LIMIT 1",
        (tenant_b,),
    )

    user_a = presensi._create_user(
        name="Summary Employee A",
        email="summary.employee.a@test.local",
        role="employee",
        password="secret123",
        tenant_id=tenant_a,
        site_id=site_a["id"],
        client_id=site_a["client_id"],
        tier="pro",
    )
    user_b = presensi._create_user(
        name="Summary Employee B",
        email="summary.employee.b@test.local",
        role="employee",
        password="secret123",
        tenant_id=tenant_b,
        site_id=site_b["id"],
        client_id=site_b["client_id"],
        tier="pro",
    )
    presensi._create_employee(
        nik="SUMMARY-A",
        name="Summary Employee A",
        email="summary.employee.a@test.local",
        no_hp="0812000011",
        address="Jakarta",
        gender="L",
        status_nikah="single",
        notes=None,
        is_active=1,
        site_id=site_a["id"],
        client_id=site_a["client_id"],
        tenant_id=tenant_a,
    )
    presensi._create_employee(
        nik="SUMMARY-B",
        name="Summary Employee B",
        email="summary.employee.b@test.local",
        no_hp="0812000012",
        address="Jakarta",
        gender="L",
        status_nikah="single",
        notes=None,
        is_active=1,
        site_id=site_b["id"],
        client_id=site_b["client_id"],
        tenant_id=tenant_b,
    )
    presensi._create_assignment(user_a, site_a["id"], None, "Staff", "2026-06-01", None, "ACTIVE")
    presensi._create_assignment(user_b, site_b["id"], None, "Staff", "2026-06-01", None, "ACTIVE")
    _ensure_today_roster(
        "summary.employee.a@test.local",
        tenant_a,
        shift_name="Summary Tenant A Shift",
        roster_date="2026-06-10",
    )
    _ensure_today_roster(
        "summary.employee.b@test.local",
        tenant_b,
        shift_name="Summary Tenant B Shift",
        roster_date="2026-06-10",
    )

    site_a_summary = presensi._generate_summary_report("2026-06-10", "2026-06-10", site_id=site_a["id"])
    all_sites_summary = presensi._generate_summary_report("2026-06-10", "2026-06-10")

    assert site_a_summary["total_employees"] == 1
    assert site_a_summary["total_absent"] == 1
    assert all_sites_summary["total_employees"] == 2


def test_multi_branch_site_selected_employee_workflow_reaches_report(operational_workflow_db):
    result = presensi._provision_tenant_foundation(
        tenant_name="Multi Branch Workflow Tenant",
        organization_type=presensi.TENANT_ORG_MULTI_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO_PLUS,
    )
    tenant_id = result["tenant_id"]
    _complete_company_profile(operational_workflow_db, tenant_id)
    admin_id = presensi._create_user(
        name="Multi Branch Admin",
        email="multi.branch.admin@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=tenant_id,
        tier="enterprise",
    )
    default_site = _one(
        operational_workflow_db,
        "SELECT id, client_id FROM sites WHERE tenant_id = ? ORDER BY id LIMIT 1",
        (tenant_id,),
    )
    assert default_site is not None

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=admin_id,
            email="multi.branch.admin@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )
        default_update = client.post(
            f"/dashboard/admin/settings/sites/{default_site['id']}/update",
            data={
                "csrf_token": CSRF,
                "client_id": str(default_site["client_id"] or ""),
                "name": "Cabang Utama",
                "pic_name": "Koordinator Utama",
                "pic_email": "koordinator.utama.multi@test.local",
                "timezone": "Asia/Jakarta",
                "work_mode": "ONSITE",
                "shift_mode": "2",
                "latitude": "-6.200000",
                "longitude": "106.800000",
                "radius_meters": "120",
            },
        )
        branch_create = client.post(
            "/dashboard/admin/settings/sites/create",
            data={
                "csrf_token": CSRF,
                "name": "Cabang Selatan",
                "pic_name": "Koordinator Selatan",
                "pic_email": "koordinator.selatan.multi@test.local",
                "timezone": "Asia/Jakarta",
                "work_mode": "ONSITE",
                "shift_mode": "2",
                "latitude": "-6.210000",
                "longitude": "106.810000",
                "radius_meters": "120",
            },
        )

    assert default_update.status_code == 302
    assert branch_create.status_code == 302
    target_site = _one(
        operational_workflow_db,
        "SELECT id, client_id FROM sites WHERE tenant_id = ? AND name = ? ORDER BY id DESC LIMIT 1",
        (tenant_id, "Cabang Selatan"),
    )
    assert target_site is not None

    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=admin_id,
            email="multi.branch.admin@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )
        policy = client.post(
            "/dashboard/admin/policies/create",
            data={
                "csrf_token": CSRF,
                "scope_type": "SITE",
                "site_id": str(target_site["id"]),
                "effective_from": "2026-06-01",
                "work_duration_minutes": "480",
                "grace_minutes": "15",
                "allow_gps": "1",
                "allow_qr": "0",
                "require_selfie": "0",
                "auto_checkout": "0",
                "payroll_scheme": presensi.PAYROLL_SCHEME_PRORATED,
                "payroll_schedule": presensi.PAYROLL_SCHEDULE_MONTH_END,
                "strict_proof_required": "0",
                "high_risk_behavior": "allow_with_flag",
            },
        )
        employee_create = client.post(
            "/dashboard/admin/employees/create",
            data=_employee_payload(
                nik="NIK-MULTI-001",
                name="Multi Branch Employee",
                email="multi.branch.employee@test.local",
                no_hp="081288802",
                site_id=str(target_site["id"]),
            ),
        )

    assert policy.status_code == 302
    assert employee_create.status_code == 302
    employee_user = presensi._get_user_by_email("multi.branch.employee@test.local")
    assert employee_user is not None
    assignment = presensi._get_active_assignment(int(employee_user["id"]))
    assert assignment is not None
    assert int(assignment["tenant_id"]) == tenant_id
    assert int(assignment["site_id"]) == int(target_site["id"])
    _ensure_today_roster(
        "multi.branch.employee@test.local",
        tenant_id,
        shift_name="Multi Branch Workflow Shift",
    )

    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=int(employee_user["id"]),
            email="multi.branch.employee@test.local",
            role="employee",
            tenant_id=tenant_id,
            client_id=target_site["client_id"],
            site_id=target_site["id"],
        )
        proof = client.get("/api/attendance/proof?action=checkin&method=gps")
        checkin = client.post(
            "/api/attendance/checkin",
            data={
                "csrf_token": CSRF,
                "method": "gps",
                "lat": "-6.210000",
                "lng": "106.810000",
                "accuracy": "5",
                "attendance_proof": proof.get_json()["data"]["attendance_proof"],
            },
        )
        checkout_proof = client.get("/api/attendance/proof?action=checkout&method=gps")
        checkout = client.post(
            "/api/attendance/checkout",
            data={
                "csrf_token": CSRF,
                "method": "gps",
                "lat": "-6.210000",
                "lng": "106.810000",
                "accuracy": "5",
                "attendance_proof": checkout_proof.get_json()["data"]["attendance_proof"],
            },
        )

    assert proof.status_code == 200
    assert checkin.status_code == 200
    assert checkout.status_code == 200
    attendance_date = checkin.get_json()["data"]["date"]
    period = (presensi.date.today().replace(day=1) - presensi.timedelta(days=1)).strftime("%Y-%m")
    _ensure_approved_payroll_authority(
        operational_workflow_db,
        "multi.branch.employee@test.local",
        period,
    )

    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=admin_id,
            email="multi.branch.admin@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )
        generated = client.post(
            "/api/payroll/generate",
            json={
                "csrf_token": CSRF,
                "period": period,
                "employee_email": "multi.branch.employee@test.local",
                "salary_base": 3600000,
            },
        )
        listed = client.get(f"/api/payroll/list?period={period}&site_id={target_site['id']}")
        attendance_report = client.get(
            f"/api/reports/attendance?start_date={attendance_date}&end_date={attendance_date}&site_id={target_site['id']}"
        )
        summary = client.get(
            f"/api/reports/summary?start_date={attendance_date}&end_date={attendance_date}&site_id={target_site['id']}"
        )

    assert generated.status_code == 200
    assert generated.get_json()["data"]["attendance_days"] == 1
    assert listed.status_code == 200
    assert [row["employee_email"] for row in listed.get_json()["data"]] == ["multi.branch.employee@test.local"]
    assert attendance_report.status_code == 200
    assert [row["employee_email"] for row in attendance_report.get_json()["data"]] == ["multi.branch.employee@test.local"]
    assert summary.status_code == 200
    assert summary.get_json()["data"]["total_checkins"] == 1


def test_outsource_client_site_employee_workflow_reaches_report(operational_workflow_db):
    result = presensi._provision_tenant_foundation(
        tenant_name="Outsource Workflow Tenant",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
    )
    tenant_id = result["tenant_id"]
    _complete_company_profile(operational_workflow_db, tenant_id)
    admin_id = presensi._create_user(
        name="Outsource Admin",
        email="outsource.admin@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=tenant_id,
        tier="enterprise",
    )
    client_admin_id = presensi._create_user(
        name="Outsource Client Admin",
        email="outsource.client@test.local",
        role="client_admin",
        password="secret123",
        tenant_id=tenant_id,
        tier="enterprise",
    )
    customer_scope = _create_customer_client_site(
        operational_workflow_db,
        tenant_id,
        client_name="Outsource Workflow Customer",
        site_name="Outsource Workflow Site",
    )
    client_row = {"id": customer_scope["client_id"]}
    site = {"id": customer_scope["site_id"], "client_id": customer_scope["client_id"]}
    conn = sqlite3.connect(operational_workflow_db)
    try:
        conn.execute(
            "UPDATE users SET client_id = ?, site_id = ? WHERE id = ?",
            (client_row["id"], site["id"], client_admin_id),
        )
        conn.commit()
    finally:
        conn.close()
    presensi._set_owner_console_addons(
        [presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE],
        tenant_id,
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=admin_id,
            email="outsource.admin@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )
        site_update = client.post(
            f"/dashboard/admin/settings/sites/{site['id']}/update",
            data={
                "csrf_token": CSRF,
                "client_id": str(client_row["id"]),
                "name": "Site Outsource Utama",
                "pic_name": "Koordinator Outsource",
                "pic_email": "koordinator.outsource@test.local",
                "timezone": "Asia/Jakarta",
                "work_mode": "ONSITE",
                "shift_mode": "2",
                "latitude": "-6.220000",
                "longitude": "106.820000",
                "radius_meters": "150",
            },
        )
        policy = client.post(
            "/dashboard/admin/policies/create",
            data={
                "csrf_token": CSRF,
                "scope_type": "CLIENT",
                "client_id": str(client_row["id"]),
                "effective_from": "2026-06-01",
                "work_duration_minutes": "480",
                "grace_minutes": "15",
                "allow_gps": "1",
                "allow_qr": "0",
                "require_selfie": "0",
                "auto_checkout": "0",
                "payroll_scheme": presensi.PAYROLL_SCHEME_PRORATED,
                "payroll_schedule": presensi.PAYROLL_SCHEDULE_MONTH_END,
                "strict_proof_required": "0",
                "high_risk_behavior": "allow_with_flag",
            },
        )
        employee_create = client.post(
            "/dashboard/admin/employees/create",
            data=_employee_payload(
                nik="NIK-OUTSOURCE-001",
                name="Outsource Employee",
                email="outsource.employee@test.local",
                no_hp="081288803",
                site_id=str(site["id"]),
            ),
        )

    assert site_update.status_code == 302
    assert policy.status_code == 302
    assert employee_create.status_code == 302
    employee_user = presensi._get_user_by_email("outsource.employee@test.local")
    assert employee_user is not None
    assignment = presensi._get_active_assignment(int(employee_user["id"]))
    assert assignment is not None
    assert int(assignment["tenant_id"]) == tenant_id
    assert int(assignment["client_id"]) == int(client_row["id"])
    assert int(assignment["site_id"]) == int(site["id"])
    _ensure_today_roster(
        "outsource.employee@test.local",
        tenant_id,
        shift_name="Outsource Workflow Shift",
    )

    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=admin_id,
            email="outsource.admin@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )
        admin_routes = [
            "/dashboard/admin/",
            "/dashboard/admin/clients",
            "/dashboard/admin/sites",
            "/dashboard/admin/employees",
        ]
        for route in admin_routes:
            response = client.get(route)
            assert response.status_code == 200

    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=client_admin_id,
            email="outsource.client@test.local",
            role="client_admin",
            tenant_id=tenant_id,
            client_id=client_row["id"],
            site_id=site["id"],
        )
        client_dashboard = client.get("/dashboard/client")
        assert client_dashboard.status_code == 200

    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=int(employee_user["id"]),
            email="outsource.employee@test.local",
            role="employee",
            tenant_id=tenant_id,
            client_id=client_row["id"],
            site_id=site["id"],
        )
        employee_home = client.get("/dashboard/pegawai-enterprise")
        employee_attendance = client.get("/dashboard/pegawai-enterprise/attendance")
        employee_payload = client.get("/api/employee/dashboard-v2")
        proof = client.get("/api/attendance/proof?action=checkin&method=gps")
        checkin = client.post(
            "/api/attendance/checkin",
            data={
                "csrf_token": CSRF,
                "method": "gps",
                "lat": "-6.220000",
                "lng": "106.820000",
                "accuracy": "5",
                "attendance_proof": proof.get_json()["data"]["attendance_proof"],
            },
        )
        checkout_proof = client.get("/api/attendance/proof?action=checkout&method=gps")
        checkout = client.post(
            "/api/attendance/checkout",
            data={
                "csrf_token": CSRF,
                "method": "gps",
                "lat": "-6.220000",
                "lng": "106.820000",
                "accuracy": "5",
                "attendance_proof": checkout_proof.get_json()["data"]["attendance_proof"],
            },
        )

    assert employee_home.status_code == 200
    assert employee_attendance.status_code == 200
    assert employee_payload.status_code == 200
    employee_payload_data = employee_payload.get_json()["data"]
    assert employee_payload_data["capabilities"]["employee_dashboard_enterprise"] is True
    assert employee_payload_data["profile"]["site"] == "Site Outsource Utama"
    assert proof.status_code == 200
    assert checkin.status_code == 200
    assert checkout.status_code == 200
    attendance_date = checkin.get_json()["data"]["date"]
    period = (presensi.date.today().replace(day=1) - presensi.timedelta(days=1)).strftime("%Y-%m")
    _ensure_approved_payroll_authority(
        operational_workflow_db,
        "outsource.employee@test.local",
        period,
    )

    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=admin_id,
            email="outsource.admin@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )
        generated = client.post(
            "/api/payroll/generate",
            json={
                "csrf_token": CSRF,
                "period": period,
                "employee_email": "outsource.employee@test.local",
                "salary_base": 3700000,
            },
        )
        payroll_id = generated.get_json()["data"]["id"] if generated.status_code == 200 else None
        approved = client.post(
            f"/api/payroll/{payroll_id}/approve",
            json={"csrf_token": CSRF},
        )
        listed = client.get(f"/api/payroll/list?period={period}&client_id={client_row['id']}&site_id={site['id']}")
        attendance_report = client.get(
            f"/api/reports/attendance?start_date={attendance_date}&end_date={attendance_date}&client_id={client_row['id']}&site_id={site['id']}"
        )
        summary = client.get(
            f"/api/reports/summary?start_date={attendance_date}&end_date={attendance_date}&client_id={client_row['id']}&site_id={site['id']}"
        )
        attendance_csv = client.get(
            f"/dashboard/admin/attendance/csv?site_id={site['id']}&from={attendance_date}&to={attendance_date}"
        )

    assert generated.status_code == 200
    assert generated.get_json()["data"]["attendance_days"] == 1
    assert approved.status_code == 200
    assert listed.status_code == 200
    assert [row["employee_email"] for row in listed.get_json()["data"]] == ["outsource.employee@test.local"]
    assert attendance_report.status_code == 200
    assert [row["employee_email"] for row in attendance_report.get_json()["data"]] == ["outsource.employee@test.local"]
    assert summary.status_code == 200
    assert summary.get_json()["data"]["total_checkins"] == 1
    assert attendance_csv.status_code == 200
    assert attendance_csv.mimetype == "text/csv"

    audits = _all(
        operational_workflow_db,
        """
        SELECT entity_type, action, actor_email, tenant_id, site_id, details_json
        FROM audit_logs
        WHERE tenant_id = ?
        """,
        (tenant_id,),
    )
    audit_pairs = {(row["entity_type"], row["action"]) for row in audits}
    assert ("assignment", "CREATE") in audit_pairs
    assert ("attendance", "PROOF_ISSUED") in audit_pairs
    assert ("attendance", "CHECKIN") in audit_pairs
    assert ("payroll", "APPROVE") in audit_pairs
    assert ("payroll", "payroll_update") in audit_pairs
    assert ("attendance_export", "EXPORT_CSV") in audit_pairs

    export_log = next(row for row in audits if row["entity_type"] == "attendance_export")
    export_details = json.loads(export_log["details_json"])
    assert export_details["row_count"] >= 1
    assert int(export_details["site_id"]) == int(site["id"])
    assert export_details["date_from"] == attendance_date

def test_operational_orphan_repair_is_idempotent(operational_workflow_db):
    tenant_id = presensi._provision_tenant_foundation(
        tenant_name="Orphan Repair Tenant",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]
    site = _one(
        operational_workflow_db,
        "SELECT id, client_id FROM sites WHERE tenant_id = ? ORDER BY id LIMIT 1",
        (tenant_id,),
    )
    assert site is not None
    conn = sqlite3.connect(operational_workflow_db)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("DELETE FROM employee_capability_attendance_rules WHERE tenant_id = ?", (tenant_id,))
        conn.execute(
            """
            INSERT INTO employees (
                nik, name, email, no_hp, address, gender, status_nikah,
                notes, is_active, created_at, tenant_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (
                "ORPHAN-EMP-1",
                "Orphan Employee No User",
                "orphan.no.user@test.local",
                "0812777001",
                "Jakarta",
                "L",
                "single",
                None,
                "2026-06-01 08:00:00",
                tenant_id,
            ),
        )
        conn.execute(
            """
            INSERT INTO users (
                email, name, role, password_hash, is_active, tier, tenant_id,
                site_id, client_id, created_at, updated_at
            ) VALUES (?, ?, 'employee', 'hash', 1, 'pro', ?, ?, ?, ?, ?)
            """,
            (
                "orphan.no.assignment@test.local",
                "Orphan No Assignment",
                tenant_id,
                site["id"],
                site["client_id"],
                "2026-06-01 08:00:00",
                "2026-06-01 08:00:00",
            ),
        )
        lower_status_user = conn.execute(
            """
            INSERT INTO users (
                email, name, role, password_hash, is_active, tier, tenant_id,
                site_id, client_id, created_at, updated_at
            ) VALUES (?, ?, 'employee', 'hash', 1, 'pro', ?, ?, ?, ?, ?)
            RETURNING id
            """,
            (
                "orphan.lower.status@test.local",
                "Orphan Lower Status",
                tenant_id,
                site["id"],
                site["client_id"],
                "2026-06-01 08:00:00",
                "2026-06-01 08:00:00",
            ),
        ).fetchone()["id"]
        conn.execute(
            """
            INSERT INTO assignments (
                employee_user_id, client_id, site_id, branch_id, shift_id,
                job_title, start_date, end_date, status, tenant_id, created_at, updated_at
            ) VALUES (?, ?, ?, ?, NULL, 'Staff', ?, NULL, 'active', NULL, ?, ?)
            """,
            (
                lower_status_user,
                site["client_id"],
                site["id"],
                site["id"],
                "2026-06-01",
                "2026-06-01 08:00:00",
                "2026-06-01 08:00:00",
            ),
        )
        conn.commit()
    finally:
        conn.close()

    before = presensi._scan_operational_orphans(tenant_id)
    assert before["counts"]["employees_without_user"] == 1
    assert before["counts"]["employee_users_without_assignment"] >= 1
    assert before["counts"]["assignments_missing_tenant"] == 1
    assert before["counts"]["assignments_invalid_status"] == 1
    assert before["counts"]["sites_without_policy"] == 1
    readiness = presensi._tenant_operational_readiness(tenant_id)
    assert readiness["ready"] is False
    assert readiness["next_action"] is not None

    _complete_company_profile(operational_workflow_db, tenant_id)
    presensi._apply_company_profile_to_ho_site(tenant_id, force=True)

    admin_id = presensi._create_user(
        name="Repair Admin",
        email="repair.admin@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=tenant_id,
        tier="enterprise",
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=admin_id, email="repair.admin@test.local", role="hr_superadmin", tenant_id=tenant_id)
        status_page = client.get("/tenant/onboarding/status")
        console_page = client.get("/tenant/console")
        admin_overview = client.get("/dashboard/admin/")
        admin_readiness_settings = client.get("/dashboard/admin/settings?tab=opr_readiness")
        employees_before_repair = client.get("/dashboard/admin/employees")
        repaired_response = client.post("/tenant/onboarding/repair", data={"csrf_token": CSRF})
        employees_after_repair = client.get("/dashboard/admin/employees")

    assert status_page.status_code == 200
    assert "Operational Readiness" in status_page.get_data(as_text=True)
    assert "Repair" in status_page.get_data(as_text=True)
    assert console_page.status_code == 200
    assert "Operational Readiness" in console_page.get_data(as_text=True)
    assert admin_overview.status_code == 200
    admin_overview_html = admin_overview.get_data(as_text=True)
    assert "Operational Readiness" not in admin_overview_html
    assert "tab=opr_readiness" not in admin_overview_html
    assert "Ada dependency workflow yang perlu dilengkapi." not in admin_overview_html
    assert admin_readiness_settings.status_code == 200
    admin_readiness_html = admin_readiness_settings.get_data(as_text=True)
    assert "Operational Readiness" in admin_readiness_html
    assert "Ada dependency workflow yang perlu dilengkapi." in admin_readiness_html
    assert "Repair" in admin_readiness_html
    assert employees_before_repair.status_code == 200
    employees_before_html = employees_before_repair.get_data(as_text=True)
    assert "Employee List" in employees_before_html
    assert repaired_response.status_code == 302
    assert employees_after_repair.status_code == 200
    assert "Employee List" in employees_after_repair.get_data(as_text=True)

    repaired = {"after": presensi._scan_operational_orphans(tenant_id), "repairs": {"links": {}, "policy": {}}}
    after = repaired["after"]
    assert after["counts"]["employees_without_user"] == 0
    assert after["counts"]["employee_users_without_assignment"] == 0
    assert after["counts"]["assignments_missing_tenant"] == 0
    assert after["counts"]["assignments_invalid_status"] == 0
    assert after["counts"]["sites_without_policy"] == 0
    assert presensi._tenant_operational_readiness(tenant_id)["ready"] is True

    employee_user = presensi._get_user_by_email("orphan.no.user@test.local")
    assert employee_user is not None
    assert presensi._get_active_assignment(int(employee_user["id"])) is not None

    second = presensi._repair_operational_orphans(tenant_id)
    assert second["after"]["counts"]["employees_without_user"] == 0
    assert second["after"]["counts"]["employee_users_without_assignment"] == 0
    assert second["after"]["counts"]["assignments_missing_tenant"] == 0
    assert second["after"]["counts"]["assignments_invalid_status"] == 0
    assert second["repairs"]["links"]["created_users"] == 0
    assert second["repairs"]["links"]["created_assignments"] == 0
    assert second["repairs"]["policy"]["created_policy"] is False


def test_phase3_admin_user_create_is_tenant_aware_and_role_permissions_are_tenant_scoped(operational_workflow_db):
    tenant_a = presensi._provision_tenant_foundation(
        tenant_name="Phase 3 Tenant A",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]
    tenant_b = presensi._provision_tenant_foundation(
        tenant_name="Phase 3 Tenant B",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]
    _complete_company_profile(operational_workflow_db, tenant_a)
    admin_a = presensi._create_user(
        name="Phase 3 HR A",
        email="phase3.hr.a@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=tenant_a,
        tier="enterprise",
    )
    presensi._create_user(
        name="Phase 3 HR B",
        email="phase3.hr.b@test.local",
        role="admin_asistent",
        password="secret123",
        tenant_id=tenant_b,
        tier="enterprise",
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=admin_a, email="phase3.hr.a@test.local", role="hr_superadmin", tenant_id=tenant_a)
        settings_before = client.get("/dashboard/admin/settings?tab=users")
        created = client.post(
            "/dashboard/admin/settings/users/create",
            data={
                "csrf_token": CSRF,
                "name": "Tenant A Operator",
                "email": "tenant.a.operator@test.local",
                "role": "admin_asistent",
                "password": "secret123",
            },
        )
        role_update = client.post(
            "/dashboard/admin/settings/roles/update",
            data={
                "csrf_token": CSRF,
                "role": "admin_asistent",
                "view_overview": "1",
                "manage_employees": "1",
                "manage_employees_view": "1",
                "manage_employees_add": "1",
                "manage_assignments": "1",
                "manage_policies": "1",
                "view_attendance": "1",
                "view_payroll": "1",
                "manage_payroll": "1",
                "view_reports": "1",
            },
        )

    assert settings_before.status_code == 200
    settings_html = settings_before.get_data(as_text=True)
    assert "phase3.hr.b@test.local" not in settings_html
    assert created.status_code == 302
    operator = presensi._get_user_by_email("tenant.a.operator@test.local")
    assert operator is not None
    assert int(operator["tenant_id"]) == tenant_a
    assert operator["client_id"] is None
    assert int(operator["must_change_password"]) == 1
    assert role_update.status_code == 302
    permissions = presensi._tenant_role_permissions(tenant_a, "admin_asistent")
    assert permissions["manage_employees_add"] is True
    assert permissions["manage_policies"] is True
    assert permissions["manage_payroll"] is True
    assert permissions["view_reports"] is True


def test_phase2_single_branch_policy_normalizes_dates_and_shows_active_state(operational_workflow_db):
    tenant_id = presensi._provision_tenant_foundation(
        tenant_name="Phase 2 Policy Tenant",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]
    _complete_company_profile(operational_workflow_db, tenant_id)
    admin_id = presensi._create_user(
        name="Phase 2 Policy Admin",
        email="phase2.policy.admin@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=tenant_id,
        tier="enterprise",
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=admin_id, email="phase2.policy.admin@test.local", role="hr_superadmin", tenant_id=tenant_id)
        before_page = client.get("/dashboard/admin/policies")
        created = client.post(
            "/dashboard/admin/policies/create",
            data={
                "csrf_token": CSRF,
                "scope_type": "CLIENT",
                "client_id": "9999",
                "site_id": "9999",
                "effective_from": "01-06-2026",
                "effective_to": "",
                "work_duration_minutes": "480",
                "grace_minutes": "15",
                "allow_gps": "1",
                "allow_qr": "0",
                "require_selfie": "0",
                "auto_checkout": "0",
                "payroll_scheme": presensi.PAYROLL_SCHEME_PRORATED,
                "payroll_schedule": presensi.PAYROLL_SCHEDULE_MONTH_END,
            },
        )
        after_page = client.get("/dashboard/admin/policies")

    assert before_page.status_code == 200
    before_html = before_page.get_data(as_text=True)
    assert "Policy attendance belum aktif" not in before_html
    assert "data-policy-form" in before_html
    assert created.status_code == 302
    policy = _one(
        operational_workflow_db,
        "SELECT scope_type, client_id, site_id, tenant_id, effective_from FROM employee_capability_attendance_rules WHERE tenant_id = ? ORDER BY id DESC LIMIT 1",
        (tenant_id,),
    )
    assert policy is not None
    assert policy["scope_type"] == "SITE"
    assert policy["client_id"] is None
    assert policy["site_id"] is not None
    assert int(policy["tenant_id"]) == tenant_id
    assert policy["effective_from"] == "2026-06-01"
    assert after_page.status_code == 200
    after_html = after_page.get_data(as_text=True)
    assert "Policy attendance aktif hari ini" not in after_html
    assert "Aktif hari ini" in after_html


def test_phase2_client_policy_normalizes_dates_for_outsource_site(operational_workflow_db):
    tenant_id = presensi._provision_tenant_foundation(
        tenant_name="Phase 2 Client Policy Tenant",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
    )["tenant_id"]
    client_row = _one(
        operational_workflow_db,
        "SELECT id FROM clients WHERE tenant_id = ? ORDER BY id LIMIT 1",
        (tenant_id,),
    )
    site = _one(
        operational_workflow_db,
        "SELECT id, client_id FROM sites WHERE tenant_id = ? ORDER BY id LIMIT 1",
        (tenant_id,),
    )
    assert client_row is not None
    assert site is not None
    client_admin_id = presensi._create_user(
        name="Phase 2 Client Admin",
        email="phase2.client.admin@test.local",
        role="client_admin",
        password="secret123",
        tenant_id=tenant_id,
        client_id=client_row["id"],
        site_id=site["id"],
        tier="enterprise",
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=client_admin_id,
            email="phase2.client.admin@test.local",
            role="client_admin",
            tenant_id=tenant_id,
            client_id=client_row["id"],
            site_id=site["id"],
        )
        created = client.post(
            "/client/policies/create",
            data={
                "csrf_token": CSRF,
                "effective_from": "01-06-2026",
                "effective_to": "30-06-2026",
                "work_duration_minutes": "480",
                "grace_minutes": "10",
                "late_threshold_minutes": "20",
                "allow_gps": "1",
                "allow_qr": "0",
                "require_selfie": "0",
                "auto_checkout": "0",
                "payroll_scheme": presensi.PAYROLL_SCHEME_PRORATED,
                "payroll_schedule": presensi.PAYROLL_SCHEDULE_MONTH_END,
            },
        )

    assert created.status_code == 302
    policy = _one(
        operational_workflow_db,
        """
        SELECT scope_type, client_id, site_id, tenant_id, effective_from, effective_to
        FROM employee_capability_attendance_rules
        WHERE tenant_id = ? AND site_id = ?
        ORDER BY id DESC LIMIT 1
        """,
        (tenant_id, site["id"]),
    )
    assert policy is not None
    assert policy["scope_type"] == "SITE"
    assert policy["client_id"] is None
    assert int(policy["site_id"]) == int(site["id"])
    assert int(policy["tenant_id"]) == int(tenant_id)
    assert policy["effective_from"] == "2026-06-01"
    assert policy["effective_to"] == "2026-06-30"


def test_platform_owner_sees_aggregate_operational_readiness(operational_workflow_db):
    owner_id = presensi._create_user(
        name="Platform Readiness Owner",
        email="platform.readiness.owner@test.local",
        role=presensi.OWNER_ROLE_PLATFORM,
        password="secret123",
        tier="enterprise",
    )
    tenant_id = presensi._provision_tenant_foundation(
        tenant_name="Platform Readiness Tenant",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=owner_id,
            email="platform.readiness.owner@test.local",
            role=presensi.OWNER_ROLE_PLATFORM,
        )
        tenant_list = client.get("/platform/tenants")
        tenant_detail = client.get(f"/platform/tenants/{tenant_id}")

    assert tenant_list.status_code == 200
    list_html = tenant_list.get_data(as_text=True)
    assert "Readiness" in list_html
    assert "Platform Readiness Tenant" in list_html
    assert "Needs setup" in list_html
    assert tenant_detail.status_code == 200
    detail_html = tenant_detail.get_data(as_text=True)
    assert "Operational Readiness" in detail_html
    assert "Policy attendance/payroll" in detail_html


def test_advanced_reports_are_tenant_scoped_without_client_filter(operational_workflow_db):
    presensi._set_global_addons([presensi.ADDON_REPORTING_ADVANCED])
    tenant_a = presensi._provision_tenant_foundation(
        tenant_name="Advanced Scope Tenant A",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]
    tenant_b = presensi._provision_tenant_foundation(
        tenant_name="Advanced Scope Tenant B",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]
    subscription_a = (presensi._tenant_subscription_summary(tenant_a).get("subscription") or {})
    presensi._set_subscription_addons(subscription_a["id"], [presensi.ADDON_REPORTING_ADVANCED])
    site_a = _one(
        operational_workflow_db,
        "SELECT id, client_id FROM sites WHERE tenant_id = ? ORDER BY id LIMIT 1",
        (tenant_a,),
    )
    site_b = _one(
        operational_workflow_db,
        "SELECT id, client_id FROM sites WHERE tenant_id = ? ORDER BY id LIMIT 1",
        (tenant_b,),
    )
    admin_a = presensi._create_user(
        name="Advanced Scope Admin A",
        email="advanced.scope.admin.a@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=tenant_a,
        tier="enterprise",
    )
    employee_a = presensi._create_user(
        name="Advanced Employee A",
        email="advanced.employee.a@test.local",
        role="employee",
        password="secret123",
        tenant_id=tenant_a,
        site_id=site_a["id"],
        client_id=site_a["client_id"],
        tier="enterprise",
    )
    employee_b = presensi._create_user(
        name="Advanced Employee B",
        email="advanced.employee.b@test.local",
        role="employee",
        password="secret123",
        tenant_id=tenant_b,
        site_id=site_b["id"],
        client_id=site_b["client_id"],
        tier="enterprise",
    )
    presensi._create_employee(
        nik="ADV-A",
        name="Advanced Employee A",
        email="advanced.employee.a@test.local",
        no_hp="081288807",
        address="Jakarta",
        gender="L",
        status_nikah="single",
        notes=None,
        is_active=1,
        site_id=site_a["id"],
        client_id=site_a["client_id"],
        tenant_id=tenant_a,
    )
    presensi._create_employee(
        nik="ADV-B",
        name="Advanced Employee B",
        email="advanced.employee.b@test.local",
        no_hp="081288808",
        address="Jakarta",
        gender="L",
        status_nikah="single",
        notes=None,
        is_active=1,
        site_id=site_b["id"],
        client_id=site_b["client_id"],
        tenant_id=tenant_b,
    )
    presensi._create_assignment(employee_a, site_a["id"], None, "Staff", "2026-06-01", None, "ACTIVE")
    presensi._create_assignment(employee_b, site_b["id"], None, "Staff", "2026-06-01", None, "ACTIVE")

    conn = sqlite3.connect(operational_workflow_db)
    try:
        conn.executemany(
            """
            INSERT INTO attendance (
                tenant_id, employee_id, client_id, branch_id, site_id,
                employee_name, employee_email, date, time, action, method, source, created_at
            ) VALUES (?, NULL, ?, ?, ?, ?, ?, '2026-06-10', '08:00', 'checkin', 'gps', 'app', '2026-06-10 08:00:00')
            """,
            [
                (tenant_a, site_a["client_id"], site_a["id"], site_a["id"], "Advanced Employee A", "advanced.employee.a@test.local"),
                (tenant_b, site_b["client_id"], site_b["id"], site_b["id"], "Advanced Employee B", "advanced.employee.b@test.local"),
            ],
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=admin_a,
            email="advanced.scope.admin.a@test.local",
            role="hr_superadmin",
            tenant_id=tenant_a,
        )
        report = client.get("/api/report/attendance/by-employee?start_date=2026-06-10&end_date=2026-06-10")
        export = client.get(
            "/api/report/export?report_type=attendance_by_employee&start_date=2026-06-10&end_date=2026-06-10"
        )

    assert report.status_code == 200
    payload = report.get_json()
    assert payload["filters"]["tenant_id"] == tenant_a
    assert [row["employee_email"] for row in payload["data"]] == ["advanced.employee.a@test.local"]
    assert export.status_code == 200
    csv_text = export.get_data(as_text=True)
    assert "advanced.employee.a@test.local" in csv_text
    assert "advanced.employee.b@test.local" not in csv_text
