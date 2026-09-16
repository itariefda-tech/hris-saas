from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest
from werkzeug.security import check_password_hash

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.account_provisioning import (
    AccountProvisioningService,
    EmployeeBulkAccountCoordinator,
    ensure_employee_account_phase_k_schema,
)
from services.assignment_identity_migration import AssignmentIdentityMigration
from services.employee import EmployeeBulkConflict, EmployeeServiceForbidden, EmployeeServiceNotFound
from services.employee.errors import EmployeeValidationError
from tests.test_employee_bulk_phase_h import _login, employee_bulk_phase_h_db
from tests.test_employee_import_phase10_playwright_e2e import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    _login as browser_login,
    sync_playwright,
)


@pytest.fixture()
def employee_account_phase_k_db(employee_bulk_phase_h_db):
    data = employee_bulk_phase_h_db
    conn = sqlite3.connect(data["path"])
    conn.row_factory = sqlite3.Row
    try:
        ensure_employee_account_phase_k_schema(conn)
        for employee_id, suffix in ((81005, "PROVISION-A"), (81006, "PROVISION-B")):
            email = f"bulk-{suffix.lower()}@test.local"
            conn.execute(
                """
                INSERT INTO employees (
                    id,nik,employee_number,name,full_name,email,no_hp,address,gender,
                    status_nikah,is_active,tenant_id,created_at,updated_at
                ) VALUES (?,?,?,?,?,?,?,'Synthetic','male','single',1,?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
                """,
                (
                    employee_id,
                    f"BULK-K-{suffix}",
                    f"BULK-K-{suffix}",
                    f"Bulk {suffix}",
                    f"Bulk {suffix}",
                    email,
                    f"0813{employee_id:08d}",
                    data["tenant_a"],
                ),
            )
            conn.execute(
                """
                INSERT INTO employee_employments (
                    employee_id,tenant_id,employee_number,employment_status,employment_type,
                    join_date,work_email,created_at,updated_at
                ) VALUES (?,?,?,'active','contract','2025-01-01',?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
                """,
                (employee_id, data["tenant_a"], f"BULK-K-{suffix}", email),
            )
        conn.commit()
    finally:
        conn.close()
    admin_id = sqlite3.connect(data["path"]).execute(
        "SELECT id FROM users WHERE email='bulk-h-admin@test.local'"
    ).fetchone()[0]
    return {**data, "admin_id": int(admin_id)}


def _connect(data):
    conn = sqlite3.connect(data["path"])
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _actor(data, *, tenant_id=None, role="hr_superadmin", permissions=None):
    return {
        "id": data["admin_id"],
        "role": role,
        "tenant_id": data["tenant_a"] if tenant_id is None else tenant_id,
        "permissions": permissions if permissions is not None else {"employee_account.provision": True},
    }


def _coordinator(conn):
    return EmployeeBulkAccountCoordinator(conn, password_hasher=presensi._generate_password_hash)


def _state_snapshot(conn, employee_ids=(81001, 81005, 81006)):
    placeholders = ",".join("?" for _ in employee_ids)
    return {
        "employees": [tuple(row) for row in conn.execute(
            f"SELECT id,is_active,updated_at FROM employees WHERE id IN ({placeholders}) ORDER BY id",
            employee_ids,
        )],
        "employments": [tuple(row) for row in conn.execute(
            f"SELECT employee_id,employment_status,updated_at FROM employee_employments WHERE employee_id IN ({placeholders}) ORDER BY employee_id",
            employee_ids,
        )],
        "assignments": int(conn.execute("SELECT COUNT(*) FROM assignments").fetchone()[0]),
        "attendance": int(conn.execute("SELECT COUNT(*) FROM attendance").fetchone()[0]),
    }


def test_phase_k_migration_additive_repeatable_and_no_plaintext_columns(employee_account_phase_k_db):
    data = employee_account_phase_k_db
    conn = _connect(data)
    try:
        before = _state_snapshot(conn)
        conn.execute("DROP TABLE employee_bulk_account_results")
        conn.execute("DROP TABLE employee_account_credential_issues")
        conn.execute("DROP TABLE employee_account_provisionings")
        migration = Path("migrations/20260825_employee_account_provisioning_phase_k.sql").read_text()
        conn.executescript(migration)
        conn.executescript(migration)
        assert _state_snapshot(conn) == before
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        schema = " ".join(
            row[0]
            for row in conn.execute(
                "SELECT sql FROM sqlite_master WHERE name LIKE 'employee_account_%' AND sql IS NOT NULL"
            )
        ).lower()
        assert "plaintext" not in schema
        assert "temporary_password" not in schema
    finally:
        conn.close()


def test_phase_k_bulk_create_one_time_credentials_and_no_domain_side_effect(employee_account_phase_k_db):
    data = employee_account_phase_k_db
    conn = _connect(data)
    try:
        before = _state_snapshot(conn)
        coordinator = _coordinator(conn)
        preview = coordinator.preview(
            _actor(data),
            tenant_id=data["tenant_a"],
            employee_ids=[81001, 81002],
            private_delivery_acknowledged=True,
        )
        assert preview["eligible_count"] == 1
        assert preview["unchanged_count"] == 1
        result = coordinator.execute(
            _actor(data),
            tenant_id=data["tenant_a"],
            preview_token=preview["preview_token"],
            preview_digest=preview["preview_digest"],
            idempotency_key="phase-k-create-001",
        )
        assert result["created_count"] == 1
        assert result["unchanged_count"] == 1
        assert result["credentials_one_time"] is True
        credential = result["credentials"][0]
        password = credential["temporary_password"]
        assert len(password) == 8
        assert password.startswith("GMI-")
        assert password[4:].isalnum()
        assert any(char.isalpha() for char in password[4:])
        assert any(char.isdigit() for char in password[4:])
        user = conn.execute(
            "SELECT * FROM users WHERE id=?",
            (credential["user_id"],),
        ).fetchone()
        assert check_password_hash(user["password_hash"], password)
        assert user["role"] == "employee"
        assert int(user["tenant_id"]) == data["tenant_a"]
        assert int(user["must_change_password"]) == 1
        assert user["selfie_path"] is None
        assert conn.execute(
            "SELECT status FROM employee_account_provisionings WHERE user_id=?",
            (credential["user_id"],),
        ).fetchone()[0] == "SETUP_PENDING"
        persisted = "\n".join(conn.iterdump())
        assert password not in persisted
        assert _state_snapshot(conn) == before
        replay = coordinator.execute(
            _actor(data),
            tenant_id=data["tenant_a"],
            preview_token=preview["preview_token"],
            preview_digest=preview["preview_digest"],
            idempotency_key="phase-k-create-001",
        )
        assert replay["idempotent_replay"] is True
        assert replay["credentials"] == []
        assert replay["credentials_one_time"] is False
    finally:
        conn.close()


def test_phase_k_provisioned_user_resolves_preexisting_employee_first_assignment(
    employee_account_phase_k_db,
):
    data = employee_account_phase_k_db
    conn = _connect(data)
    try:
        AssignmentIdentityMigration(conn).apply()
        site = conn.execute(
            """
            SELECT s.id,s.client_id
            FROM sites s
            WHERE s.tenant_id=? AND s.client_id IS NOT NULL
            ORDER BY s.id
            LIMIT 1
            """,
            (data["tenant_a"],),
        ).fetchone()
        assert site is not None
        assignment_id = int(
            conn.execute(
                """
                INSERT INTO assignments (
                    tenant_id,employee_id,employee_user_id,client_id,site_id,
                    job_title,start_date,status,created_at,updated_at
                ) VALUES (?,?,NULL,?,?,?,'2025-01-01','ACTIVE',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
                """,
                (
                    data["tenant_a"],
                    81005,
                    site["client_id"],
                    site["id"],
                    "Employee First Operator",
                ),
            ).lastrowid
        )
        coordinator = _coordinator(conn)
        preview = coordinator.preview(
            _actor(data),
            tenant_id=data["tenant_a"],
            employee_ids=[81005],
            private_delivery_acknowledged=True,
        )
        result = coordinator.execute(
            _actor(data),
            tenant_id=data["tenant_a"],
            preview_token=preview["preview_token"],
            preview_digest=preview["preview_digest"],
            idempotency_key="phase-k-employee-first-assignment-001",
        )
        conn.commit()
        user_id = int(result["credentials"][0]["user_id"])
        stored = conn.execute(
            "SELECT employee_user_id FROM assignments WHERE id=?",
            (assignment_id,),
        ).fetchone()
        assert stored["employee_user_id"] is None
    finally:
        conn.close()

    resolved = presensi._get_active_assignment(user_id)
    assert resolved is not None
    assert int(resolved["id"]) == assignment_id
    assert int(resolved["employee_id"]) == 81005
    assert resolved["job_title"] == "Employee First Operator"


def test_phase_k_two_account_atomic_rollback_on_second_failure(employee_account_phase_k_db, monkeypatch):
    data = employee_account_phase_k_db
    conn = _connect(data)
    try:
        coordinator = _coordinator(conn)
        preview = coordinator.preview(
            _actor(data),
            tenant_id=data["tenant_a"],
            employee_ids=[81005, 81006],
            private_delivery_acknowledged=True,
        )
        original = AccountProvisioningService.create
        calls = {"count": 0}

        def fail_second(self, *args, **kwargs):
            calls["count"] += 1
            if calls["count"] == 2:
                raise RuntimeError("synthetic second account failure")
            return original(self, *args, **kwargs)

        monkeypatch.setattr(AccountProvisioningService, "create", fail_second)
        with pytest.raises(EmployeeBulkConflict):
            coordinator.execute(
                _actor(data),
                tenant_id=data["tenant_a"],
                preview_token=preview["preview_token"],
                preview_digest=preview["preview_digest"],
                idempotency_key="phase-k-rollback-001",
            )
        conn.commit()
        assert conn.execute(
            "SELECT COUNT(*) FROM users WHERE email IN ('bulk-provision-a@test.local','bulk-provision-b@test.local')"
        ).fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM employee_account_provisionings").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM employee_account_credential_issues").fetchone()[0] == 0
        assert conn.execute("SELECT status FROM employee_bulk_batches WHERE id=?", (preview["batch_id"],)).fetchone()[0] == "FAILED"
    finally:
        conn.close()


def test_phase_k_reissue_revokes_old_password_sessions_and_replay_hides_password(employee_account_phase_k_db):
    data = employee_account_phase_k_db
    conn = _connect(data)
    try:
        service = AccountProvisioningService(conn, password_hasher=presensi._generate_password_hash)
        created = service.create(_actor(data), tenant_id=data["tenant_a"], employee_id=81005)
        old_password = created["temporary_password"]
        conn.execute(
            """
            INSERT INTO user_sessions (
                user_id,tenant_id,session_fingerprint,status,created_at,last_seen_at
            ) VALUES (?,?,?,'active',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
            """,
            (created["user_id"], data["tenant_a"], "synthetic-session"),
        )
        reissued = service.reissue(
            _actor(data),
            tenant_id=data["tenant_a"],
            employee_id=81005,
            idempotency_key="phase-k-reissue-001",
        )
        new_password = reissued["temporary_password"]
        assert new_password != old_password
        password_hash = conn.execute("SELECT password_hash FROM users WHERE id=?", (created["user_id"],)).fetchone()[0]
        assert not check_password_hash(password_hash, old_password)
        assert check_password_hash(password_hash, new_password)
        assert conn.execute("SELECT status FROM user_sessions WHERE user_id=?", (created["user_id"],)).fetchone()[0] == "revoked"
        assert conn.execute(
            "SELECT COUNT(*) FROM employee_account_credential_issues WHERE provisioning_id=? AND status='REVOKED'",
            (created["provisioning_id"],),
        ).fetchone()[0] == 1
        replay = service.reissue(
            _actor(data),
            tenant_id=data["tenant_a"],
            employee_id=81005,
            idempotency_key="phase-k-reissue-001",
        )
        assert replay["idempotent_replay"] is True
        assert replay["temporary_password"] is None
        assert new_password not in "\n".join(conn.iterdump())
    finally:
        conn.close()


def test_phase_k_permission_cross_tenant_ack_and_conflict_fail_closed(employee_account_phase_k_db):
    data = employee_account_phase_k_db
    conn = _connect(data)
    try:
        coordinator = _coordinator(conn)
        with pytest.raises(EmployeeServiceForbidden):
            coordinator.preview(
                _actor(data, role="admin_asistent", permissions={}),
                tenant_id=data["tenant_a"],
                employee_ids=[81001],
                private_delivery_acknowledged=True,
            )
        with pytest.raises(EmployeeServiceForbidden):
            coordinator.preview(
                _actor(data, tenant_id=data["tenant_b"]),
                tenant_id=data["tenant_a"],
                employee_ids=[81001],
                private_delivery_acknowledged=True,
            )
        with pytest.raises(EmployeeValidationError):
            coordinator.preview(
                _actor(data),
                tenant_id=data["tenant_a"],
                employee_ids=[81001],
                private_delivery_acknowledged=False,
            )
        with pytest.raises(EmployeeServiceNotFound) as foreign:
            coordinator.preview(
                _actor(data),
                tenant_id=data["tenant_a"],
                employee_ids=[82001],
                private_delivery_acknowledged=True,
            )
        assert "Foreign Private Employee" not in str(foreign.value)

        conn.execute(
            """
            INSERT INTO users (
                email,name,role,password_hash,is_active,tier,tenant_id,created_at,updated_at
            ) VALUES ('bulk-provision-a@test.local','Foreign account','employee','hash',1,
                      'basic',?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
            """,
            (data["tenant_b"],),
        )
        conflict = coordinator.preview(
            _actor(data),
            tenant_id=data["tenant_a"],
            employee_ids=[81005],
            private_delivery_acknowledged=True,
        )
        assert conflict["blocked_count"] == 1
        assert conflict["execute_available"] is False
        assert conflict["items"][0]["blockers"] == [
            {
                "code": "account_identity_conflict",
                "message": "Email sudah dipakai User role atau tenant lain dan tidak boleh diambil alih.",
            }
        ]
    finally:
        conn.close()


def test_phase_k_expired_temporary_credential_fails_closed(employee_account_phase_k_db):
    data = employee_account_phase_k_db
    conn = _connect(data)
    try:
        created = AccountProvisioningService(
            conn,
            password_hasher=presensi._generate_password_hash,
        ).create(_actor(data), tenant_id=data["tenant_a"], employee_id=81005)
        conn.execute(
            """
            UPDATE employee_account_provisionings
            SET credential_expires_at='2000-01-01T00:00:00+00:00'
            WHERE id=?
            """,
            (created["provisioning_id"],),
        )
        conn.commit()
    finally:
        conn.close()

    application = presensi.create_app()
    application.config.update(TESTING=True)
    response = application.test_client().post(
        "/api/auth/login",
        json={
            "identifier": created["work_email"],
            "password": created["temporary_password"],
            "login_type": "email",
        },
    )
    assert response.status_code == 400
    assert "kedaluwarsa" in response.get_json()["message"]


def test_phase_k_api_one_time_result_phase_l_handoff_batch_reload_and_reissue(employee_account_phase_k_db):
    data = employee_account_phase_k_db
    application = presensi.create_app()
    application.config.update(TESTING=True)
    client = application.test_client()
    _login(client, "bulk-h-admin@test.local", "hr_superadmin", data["tenant_a"])
    preview_response = client.post(
        "/dashboard/admin/employees/bulk/account/preview",
        json={
            "employee_ids": [81005],
            "private_delivery_acknowledged": True,
        },
        headers={"X-CSRF-Token": "csrf-bulk-phase-h"},
    )
    assert preview_response.status_code == 200
    preview = preview_response.get_json()["data"]
    execute_response = client.post(
        "/dashboard/admin/employees/bulk/account/execute",
        json={
            "preview_token": preview["preview_token"],
            "preview_digest": preview["preview_digest"],
        },
        headers={
            "X-CSRF-Token": "csrf-bulk-phase-h",
            "Idempotency-Key": "phase-k-api-create-001",
        },
    )
    assert execute_response.status_code == 201
    assert "no-store" in execute_response.headers["Cache-Control"]
    result = execute_response.get_json()["data"]
    password = result["credentials"][0]["temporary_password"]
    login_client = application.test_client()
    login = login_client.post(
        "/api/auth/login",
        json={
            "identifier": "bulk-provision-a@test.local",
            "password": password,
            "login_type": "email",
        },
    )
    assert login.status_code == 200
    assert login.get_json()["next_url"].endswith("/account/setup")
    assert login_client.get("/dashboard/pegawai").status_code == 302
    blocked_api = login_client.get("/api/attendance/proof?action=checkin&method=gps")
    assert blocked_api.status_code == 423
    assert blocked_api.get_json()["code"] == "employee_account_onboarding_required"
    batch_detail = client.get(
        f"/dashboard/admin/employees/bulk/account/batches/{preview['batch_id']}"
    )
    assert batch_detail.status_code == 200
    assert password not in batch_detail.get_data(as_text=True)
    reissue = client.post(
        "/dashboard/admin/employees/81005/account/reissue",
        json={},
        headers={
            "X-CSRF-Token": "csrf-bulk-phase-h",
            "Idempotency-Key": "phase-k-api-reissue-001",
        },
    )
    assert reissue.status_code == 201
    assert "no-store" in reissue.headers["Cache-Control"]
    assert reissue.get_json()["data"]["temporary_password"] != password


def test_phase_k_directory_projects_four_account_states(employee_account_phase_k_db):
    from services.employee import EmployeeDirectoryService

    data = employee_account_phase_k_db
    conn = _connect(data)
    try:
        AccountProvisioningService(
            conn,
            password_hasher=presensi._generate_password_hash,
        ).create(_actor(data), tenant_id=data["tenant_a"], employee_id=81005)
        conn.execute(
            "UPDATE users SET is_active=0 WHERE email='bulk-registered@test.local'"
        )
        conn.execute(
            """
            INSERT INTO users (
                email,name,role,password_hash,is_active,must_change_password,selfie_path,
                tier,tenant_id,created_at,updated_at
            ) VALUES ('bulk-provision-b@test.local','Bulk Ready','employee','hash',1,0,
                      'private/selfie-ready.jpg','basic',?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
            """,
            (data["tenant_a"],),
        )
        result = EmployeeDirectoryService(conn).search(
            _actor(data, permissions={"manage_employees_view": True}),
            tenant_id=data["tenant_a"],
            filters={},
            page=1,
            per_page=100,
            export_all=True,
        )
        states = {int(row["id"]): row["directory_account_state"] for row in result["items"]}
        assert states[81001] == "unregistered"
        assert states[81002] == "registered_disabled"
        assert states[81005] == "registered_setup_pending"
        assert states[81006] == "registered_ready"
        assert next(
            row["directory_assisted_provisioning_id"]
            for row in result["items"]
            if int(row["id"]) == 81005
        )
    finally:
        conn.close()


def test_phase_k_revoked_flask_session_record_is_rejected(employee_account_phase_k_db):
    data = employee_account_phase_k_db
    conn = _connect(data)
    try:
        created = AccountProvisioningService(
            conn,
            password_hasher=presensi._generate_password_hash,
        ).create(_actor(data), tenant_id=data["tenant_a"], employee_id=81005)
        session_id = conn.execute(
            """
            INSERT INTO user_sessions (
                user_id,tenant_id,session_fingerprint,status,created_at,last_seen_at,revoked_at
            ) VALUES (?,?,?,'revoked',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
            """,
            (created["user_id"], data["tenant_a"], "revoked-browser-session"),
        ).lastrowid
        conn.commit()
    finally:
        conn.close()
    application = presensi.create_app()
    application.config.update(TESTING=True)
    client = application.test_client()
    with client.session_transaction() as flask_session:
        flask_session["user"] = {
            "id": created["user_id"],
            "email": created["work_email"],
            "role": "employee",
            "tenant_id": data["tenant_a"],
        }
        flask_session["session_record_id"] = int(session_id)
    response = client.get("/api/attendance/proof?action=checkin&method=gps")
    assert response.status_code == 401
    assert "Session sudah dicabut" in response.get_data(as_text=True)


@pytest.fixture()
def employee_account_phase_k_browser(employee_account_phase_k_db):
    application = presensi.create_app()
    application.config.update(TESTING=True)
    port = _free_port()
    server = _ServerThread(application, port)
    server.start()
    yield {
        "base_url": f"http://127.0.0.1:{port}",
        "db": employee_account_phase_k_db,
    }
    server.stop()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase_k_browser_preview_execute_reveal_reload_and_reissue(
    employee_account_phase_k_browser,
):
    base_url = employee_account_phase_k_browser["base_url"]
    db_path = employee_account_phase_k_browser["db"]["path"]
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        context = browser.new_context(viewport={"width": 1366, "height": 950})
        browser_login(context, base_url, "bulk-h-admin@test.local")
        page = context.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.on("dialog", lambda dialog: dialog.accept())
        page.goto(f"{base_url}/dashboard/admin/employees", wait_until="networkidle")

        employee_row = page.locator("[data-employee-bulk-row]").filter(has_text="Bulk PROVISION-A")
        page.get_by_role("button", name="Pilih", exact=True).click()
        employee_row.locator("[data-employee-bulk-checkbox]").check()
        page.locator("[data-employee-bulk-menu-toggle]").click()
        page.get_by_role("menuitem", name="Daftarkan Akun").click()
        account_modal = page.locator("[data-employee-account-modal]")
        assert account_modal.is_visible()
        account_modal.get_by_role("button", name="Buat Preview Akun").click()
        assert account_modal.get_by_text("wajib dicentang", exact=False).is_visible()
        account_modal.locator('[name="private_delivery_acknowledged"]').check()
        account_modal.get_by_role("button", name="Buat Preview Akun").click()

        page.get_by_role("heading", name="Preview Daftarkan akun oleh Admin").wait_for()
        execute = page.locator("[data-employee-account-execute]")
        assert execute.is_enabled()
        execute.click()
        page.get_by_role("heading", name="Akun berhasil didaftarkan").wait_for()
        credential = page.locator(".employee-account-credential")
        assert credential.locator("code").is_hidden()
        credential.get_by_role("button", name="Tampilkan & salin").click()
        assert credential.locator("code").is_visible()
        password = credential.locator("code").inner_text()
        assert len(password) == 8
        page.get_by_role("button", name="Muat ulang daftar Employee").click()
        page.wait_for_load_state("networkidle")

        employee_row = page.locator("[data-employee-bulk-row]").filter(has_text="Bulk PROVISION-A")
        assert employee_row.get_by_text("Registered - Setup pending", exact=True).is_visible()
        employee_row.locator("[data-employee-action-toggle]").click()
        employee_row.get_by_role("menuitem", name="Reset password", exact=True).click()
        page.get_by_role("heading", name="Password sementara berhasil dibuat ulang").wait_for()
        reissue_card = page.locator(".employee-account-credential")
        assert reissue_card.locator("code").is_hidden()
        reissue_card.get_by_role("button", name="Tampilkan & salin").click()
        new_password = reissue_card.locator("code").inner_text()
        assert new_password != password
        assert not page_errors
        context.close()
        browser.close()

    conn = sqlite3.connect(db_path)
    try:
        persisted = "\n".join(conn.iterdump())
        assert password not in persisted
        assert new_password not in persisted
        assert conn.execute(
            "SELECT COUNT(*) FROM employee_account_credential_issues WHERE employee_id=81005"
        ).fetchone()[0] == 2
    finally:
        conn.close()
