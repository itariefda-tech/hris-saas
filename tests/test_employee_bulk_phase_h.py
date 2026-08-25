from __future__ import annotations

import sqlite3

import pytest

import app as presensi
from services.employee import (
    EmployeeBulkPreviewService,
    EmployeeServiceForbidden,
    EmployeeServiceNotFound,
    EmployeeValidationError,
)
from tests.test_employee_import_phase10_playwright_e2e import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    _login as browser_login,
    sync_playwright,
)


@pytest.fixture()
def employee_bulk_phase_h_db(tmp_path, monkeypatch):
    db_path = tmp_path / "employee-bulk-phase-h.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "employee-bulk-phase-h-secret")
    monkeypatch.setattr(
        presensi,
        "_company_profile_onboarding_gate_denial",
        lambda *_args, **_kwargs: None,
    )
    presensi._init_db()
    tenant_a = presensi._provision_tenant_foundation(
        tenant_name="Employee Bulk Phase H A",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
    )["tenant_id"]
    tenant_b = presensi._provision_tenant_foundation(
        tenant_name="Employee Bulk Phase H B",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
    )["tenant_id"]
    presensi._create_user(
        "Bulk H Superadmin",
        "bulk-h-admin@test.local",
        "hr_superadmin",
        "secret123",
        tenant_id=tenant_a,
        tier="enterprise",
    )
    presensi._create_user(
        "Bulk H Assistant",
        "bulk-h-assistant@test.local",
        "admin_asistent",
        "secret123",
        tenant_id=tenant_a,
        tier="enterprise",
    )

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    employee_rows = (
        (81001, tenant_a, "BULK-H-ACTIVE", "Bulk Active", "bulk-active@test.local", 1),
        (81002, tenant_a, "BULK-H-REGISTERED", "Bulk Registered", "bulk-registered@test.local", 1),
        (81003, tenant_a, "BULK-H-DRAFT", "Bulk Draft", "bulk-draft@test.local", 0),
        (81004, tenant_a, "BULK-H-INACTIVE", "Bulk Inactive Dependency", "bulk-inactive@test.local", 0),
        (82001, tenant_b, "BULK-H-FOREIGN", "Foreign Private Employee", "foreign-private@test.local", 1),
    )
    for employee_id, tenant_id, number, name, email, is_active in employee_rows:
        conn.execute(
            """
            INSERT INTO employees (
                id, nik, employee_number, name, full_name, email, no_hp, address,
                gender, status_nikah, is_active, tenant_id, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Synthetic Address',
                          'male', 'single', ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                """,
                (
                    employee_id,
                    number,
                    number,
                    name,
                    name,
                    email,
                    f"0812{employee_id:08d}",
                    is_active,
                    tenant_id,
                ),
            )
    presensi._ensure_employee_core7_phase10_schema(conn)
    for employee_id, status in (
        (81001, "active"),
        (81002, "active"),
        (81003, "draft"),
        (81004, "inactive"),
        (82001, "active"),
    ):
        conn.execute(
            "UPDATE employee_employments SET employment_status=?, updated_at=CURRENT_TIMESTAMP WHERE employee_id=?",
            (status, employee_id),
        )
    conn.execute(
        """
        INSERT INTO users (email,name,role,password_hash,is_active,tier,tenant_id,created_at)
        VALUES ('bulk-registered@test.local','Bulk Registered','employee','hash',1,'enterprise',?,CURRENT_TIMESTAMP)
        """,
        (tenant_a,),
    )
    dependency_user_id = conn.execute(
        """
        INSERT INTO users (email,name,role,password_hash,is_active,tier,tenant_id,created_at)
        VALUES ('bulk-inactive@test.local','Bulk Inactive Dependency','employee','hash',0,'enterprise',?,CURRENT_TIMESTAMP)
        """,
        (tenant_a,),
    ).lastrowid
    site_id = conn.execute(
        "SELECT id FROM sites WHERE tenant_id=? ORDER BY id LIMIT 1",
        (tenant_a,),
    ).fetchone()[0]
    conn.execute(
        """
        INSERT INTO assignments (
            tenant_id, employee_id, employee_user_id, site_id, start_date, status, created_at
        ) VALUES (?, 81004, ?, ?, '2026-08-01', 'ACTIVE', CURRENT_TIMESTAMP)
        """,
        (tenant_a, dependency_user_id, site_id),
    )
    conn.commit()
    conn.close()
    return {
        "path": db_path,
        "tenant_a": tenant_a,
        "tenant_b": tenant_b,
    }


def _actor(tenant_id, *, role="hr_superadmin", permissions=None):
    return {
        "id": 1,
        "role": role,
        "tenant_id": tenant_id,
        "permissions": permissions or {},
    }


def _database_snapshot(db_path):
    conn = sqlite3.connect(db_path)
    try:
        return {
            table: conn.execute(f"SELECT COUNT(*), COALESCE(MAX(updated_at), '') FROM {table}").fetchone()
            for table in ("employees", "employee_employments", "users", "assignments")
        }
    finally:
        conn.close()


def _login(client, email, role, tenant_id):
    conn = sqlite3.connect(presensi.DB_PATH)
    user_id = conn.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()[0]
    conn.close()
    with client.session_transaction() as session:
        session["user"] = {
            "id": user_id,
            "email": email,
            "role": role,
            "name": email,
            "tier": "enterprise",
            "tenant_id": tenant_id,
        }
        session["csrf_token"] = "csrf-bulk-phase-h"


def test_phase_h_service_classifies_account_archive_and_remains_read_only(employee_bulk_phase_h_db):
    db_path = employee_bulk_phase_h_db["path"]
    tenant_id = employee_bulk_phase_h_db["tenant_a"]
    before = _database_snapshot(db_path)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        service = EmployeeBulkPreviewService(conn)
        account = service.preview(
            _actor(tenant_id),
            tenant_id=tenant_id,
            action="account_provision",
            employee_ids=[81001, 81002, 81003],
        )
        archive = service.preview(
            _actor(tenant_id),
            tenant_id=tenant_id,
            action="archive",
            employee_ids=[81003, 81004],
        )
    finally:
        conn.close()

    assert account["read_only"] is True
    assert account["execute_available"] is False
    assert [item["outcome"] for item in account["items"]] == ["eligible", "unchanged", "blocked"]
    assert [item["outcome"] for item in archive["items"]] == ["eligible", "blocked"]
    assert any(
        issue["code"] == "active_assignment_dependency"
        for issue in archive["items"][1]["blockers"]
    )
    assert _database_snapshot(db_path) == before


def test_phase_h_service_enforces_action_permission_and_limits(employee_bulk_phase_h_db):
    tenant_id = employee_bulk_phase_h_db["tenant_a"]
    conn = sqlite3.connect(employee_bulk_phase_h_db["path"])
    conn.row_factory = sqlite3.Row
    try:
        service = EmployeeBulkPreviewService(conn)
        with pytest.raises(EmployeeServiceForbidden):
            service.preview(
                _actor(tenant_id, role="admin_asistent", permissions={"manage_employees_view": True}),
                tenant_id=tenant_id,
                action="account_provision",
                employee_ids=[81001],
            )
        with pytest.raises(EmployeeValidationError):
            service.preview(
                _actor(tenant_id),
                tenant_id=tenant_id,
                action="resign",
                employee_ids=list(range(1, 22)),
            )
        with pytest.raises(EmployeeValidationError):
            service.preview(
                _actor(tenant_id),
                tenant_id=tenant_id,
                action="movement",
                employee_ids=[],
            )
    finally:
        conn.close()
    assert presensi._default_role_permissions("hr_superadmin")["employee_account.provision"] is True
    assert presensi._default_role_permissions("admin_asistent")["employee_account.provision"] is False
    assert presensi._default_role_permissions("manager_operational")["employee.resign.bulk"] is False
    assert presensi._default_role_permissions("supervisor")["employee.archive.bulk"] is False


def test_phase_h_service_hides_cross_tenant_employee_identity(employee_bulk_phase_h_db):
    tenant_id = employee_bulk_phase_h_db["tenant_a"]
    conn = sqlite3.connect(employee_bulk_phase_h_db["path"])
    conn.row_factory = sqlite3.Row
    try:
        with pytest.raises(EmployeeServiceNotFound) as exc_info:
            EmployeeBulkPreviewService(conn).preview(
                _actor(tenant_id),
                tenant_id=tenant_id,
                action="movement",
                employee_ids=[82001],
            )
    finally:
        conn.close()
    assert "Foreign Private Employee" not in exc_info.value.message
    assert "foreign-private@test.local" not in exc_info.value.message


def test_phase_h_api_rbac_tenant_scope_and_no_mutation(employee_bulk_phase_h_db):
    db_path = employee_bulk_phase_h_db["path"]
    tenant_id = employee_bulk_phase_h_db["tenant_a"]
    application = presensi.create_app()
    application.config.update(TESTING=True)
    client = application.test_client()
    before = _database_snapshot(db_path)

    _login(client, "bulk-h-admin@test.local", "hr_superadmin", tenant_id)
    success = client.post(
        "/dashboard/admin/employees/bulk/preview",
        json={"action": "account_provision", "employee_ids": [81001, 81002]},
        headers={"X-CSRF-Token": "csrf-bulk-phase-h"},
    )
    assert success.status_code == 200
    assert success.get_json()["data"]["execute_available"] is False

    foreign = client.post(
        "/dashboard/admin/employees/bulk/preview",
        json={"action": "movement", "employee_ids": [82001]},
        headers={"X-CSRF-Token": "csrf-bulk-phase-h"},
    )
    assert foreign.status_code == 404
    assert "Foreign Private Employee" not in foreign.get_data(as_text=True)

    _login(client, "bulk-h-assistant@test.local", "admin_asistent", tenant_id)
    denied = client.post(
        "/dashboard/admin/employees/bulk/preview",
        json={"action": "account_provision", "employee_ids": [81001]},
        headers={"X-CSRF-Token": "csrf-bulk-phase-h"},
    )
    assert denied.status_code == 403
    assert denied.get_json()["code"] == "employee_forbidden"
    assert _database_snapshot(db_path) == before


@pytest.fixture()
def employee_bulk_phase_h_browser(employee_bulk_phase_h_db):
    application = presensi.create_app()
    application.config.update(TESTING=True)
    port = _free_port()
    server = _ServerThread(application, port)
    server.start()
    yield {
        "base_url": f"http://127.0.0.1:{port}",
        "db": employee_bulk_phase_h_db,
    }
    server.stop()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase_h_browser_desktop_selection_and_phase_k_preview_boundary(employee_bulk_phase_h_browser):
    base_url = employee_bulk_phase_h_browser["base_url"]
    db_path = employee_bulk_phase_h_browser["db"]["path"]
    before = _database_snapshot(db_path)
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        context = browser.new_context(viewport={"width": 1366, "height": 900})
        browser_login(context, base_url, "bulk-h-admin@test.local")
        page = context.new_page()
        page_errors = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.goto(f"{base_url}/dashboard/admin/employees", wait_until="networkidle")

        active_row = page.locator("[data-employee-bulk-row]").filter(has_text="Bulk Active")
        registered_row = page.locator("[data-employee-bulk-row]").filter(has_text="Bulk Registered")
        assert active_row.locator("[data-employee-action-toggle]").is_visible()
        page.get_by_role("button", name="Pilih", exact=True).click()
        assert active_row.locator("[data-employee-action-toggle]").is_hidden()
        active_row.locator("[data-employee-bulk-checkbox]").check()
        registered_row.locator("[data-employee-bulk-checkbox]").check()
        assert page.locator("[data-employee-bulk-count]").inner_text() == "2 dipilih"

        page.locator("[data-employee-bulk-menu-toggle]").click()
        page.get_by_role("menuitem", name="Preview Daftarkan Akun").click()
        account_modal = page.locator("[data-employee-account-modal]")
        assert account_modal.is_visible()
        account_modal.locator('[name="private_delivery_acknowledged"]').check()
        account_modal.get_by_role("button", name="Buat Preview Akun").click()
        page.locator("[data-employee-bulk-preview-title]").get_by_text(
            "Preview Daftarkan akun oleh Admin", exact=True
        ).wait_for()
        summary = page.locator("[data-employee-bulk-preview-summary]")
        assert summary.locator('[data-preview-count="selected"]').inner_text() == "2"
        assert summary.locator('[data-preview-count="eligible"]').inner_text() == "1"
        assert summary.locator('[data-preview-count="unchanged"]').inner_text() == "1"
        assert page.get_by_text("Akses tetap dikunci sampai Phase L", exact=False).is_visible()
        assert page.locator("[data-employee-account-execute]").is_enabled()
        assert not page_errors
        context.close()
        browser.close()
    assert _database_snapshot(db_path) == before


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase_h_browser_mobile_selection_toolbar_is_fixed(employee_bulk_phase_h_browser):
    base_url = employee_bulk_phase_h_browser["base_url"]
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        context = browser.new_context(viewport={"width": 390, "height": 844})
        browser_login(context, base_url, "bulk-h-admin@test.local")
        page = context.new_page()
        page.goto(f"{base_url}/dashboard/admin/employees", wait_until="networkidle")
        page.get_by_role("button", name="Pilih", exact=True).click()
        toolbar = page.locator("[data-employee-bulk-toolbar]")
        assert toolbar.evaluate("element => getComputedStyle(element).position") == "fixed"
        page.locator("[data-employee-bulk-checkbox]").first.check()
        assert page.locator("[data-employee-bulk-menu-toggle]").is_enabled()
        assert page.locator("[data-employee-bulk-count]").inner_text() == "1 dipilih"
        context.close()
        browser.close()
