from __future__ import annotations

import sqlite3
import sys
from datetime import date
from datetime import timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.employee import (
    EmployeeArchiveService,
    EmployeeBulkConflict,
    EmployeeBulkLifecycleCoordinator,
    EmployeeServiceForbidden,
    EmployeeServiceNotFound,
    EmployeeValidationError,
    ResignationService,
    ensure_employee_bulk_phase_j_schema,
)
from tests.test_employee_bulk_phase_h import _login, employee_bulk_phase_h_db
from tests.test_employee_bulk_phase_i import employee_bulk_phase_i_db
from tests.test_employee_import_phase10_playwright_e2e import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    _login as browser_login,
    sync_playwright,
)


@pytest.fixture()
def employee_bulk_phase_j_db(employee_bulk_phase_i_db):
    data = employee_bulk_phase_i_db
    conn = sqlite3.connect(data["path"])
    conn.row_factory = sqlite3.Row
    try:
        presensi._ensure_employee_movement_status_rehire_schema(conn)
        ensure_employee_bulk_phase_j_schema(conn)
        account_1 = int(
            conn.execute(
                """
                INSERT INTO users (email,name,role,password_hash,is_active,tier,tenant_id,created_at,updated_at)
                VALUES ('bulk-active@test.local','Bulk Active','employee','hash',1,'enterprise',?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
                """,
                (data["tenant_a"],),
            ).lastrowid
        )
        account_2 = int(
            conn.execute("SELECT id FROM users WHERE email='bulk-registered@test.local'").fetchone()[0]
        )
        site_id = int(
            conn.execute("SELECT id FROM sites WHERE tenant_id=? ORDER BY id LIMIT 1", (data["tenant_a"],)).fetchone()[0]
        )
        for employee_id, user_id in ((81001, account_1), (81002, account_2)):
            conn.execute(
                """
                INSERT INTO assignments (
                    tenant_id,employee_id,employee_user_id,site_id,start_date,status,created_at,updated_at
                ) VALUES (?,?,?,?,?,'ACTIVE',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
                """,
                (data["tenant_a"], employee_id, user_id, site_id, "2026-01-01"),
            )
        for employee_id, suffix in ((81005, "ARCHIVE-A"), (81006, "ARCHIVE-B")):
            email = f"bulk-{suffix.lower()}@test.local"
            conn.execute(
                """
                INSERT INTO employees (
                    id,nik,employee_number,name,full_name,email,no_hp,address,gender,
                    status_nikah,is_active,tenant_id,created_at,updated_at
                ) VALUES (?,?,?,?,?,?,?,'Synthetic','male','single',0,?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
                """,
                (
                    employee_id,
                    f"BULK-J-{suffix}",
                    f"BULK-J-{suffix}",
                    f"Bulk {suffix}",
                    f"Bulk {suffix}",
                    email,
                    f"0812{employee_id:08d}",
                    data["tenant_a"],
                ),
            )
            conn.execute(
                """
                INSERT INTO employee_employments (
                    employee_id,tenant_id,employee_number,employment_status,employment_type,
                    join_date,work_email,created_at,updated_at
                ) VALUES (?,?,?,'inactive','contract','2025-01-01',?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
                """,
                (employee_id, data["tenant_a"], f"BULK-J-{suffix}", email),
            )
        conn.commit()
    finally:
        conn.close()
    return {**data, "account_1": account_1, "account_2": account_2, "site_id": site_id}


def _connect(data):
    conn = sqlite3.connect(data["path"])
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _actor(data, *, user_id=None, role="hr_superadmin", tenant_id=None, permissions=None):
    return {
        "id": user_id or data["admin_id"],
        "role": role,
        "tenant_id": data["tenant_a"] if tenant_id is None else tenant_id,
        "permissions": permissions or {
            "manage_employees": True,
            "manage_employees_actions": True,
            "manage_employees_view": True,
            "employee.resign.bulk": True,
            "employee.archive.bulk": True,
        },
    }


def _resign_request(employee_ids=(81001, 81002)):
    values = {
        81001: {"merit_pay": 100, "severance": 200, "compensation_pay": 50, "time_off_compensation": 2, "amount_per_day": 25},
        81002: {"merit_pay": 500, "severance": 1000, "compensation_pay": 250, "time_off_compensation": 3, "amount_per_day": 50},
    }
    return {
        "resign_date": date.today().isoformat(),
        "reason": "Mengundurkan Diri Dengan Kesepakatan",
        "notes": "Phase J synthetic",
        "financial_by_employee": {str(employee_id): values[employee_id] for employee_id in employee_ids},
    }


def test_phase_j_migration_is_additive_and_repeatable(employee_bulk_phase_j_db):
    data = employee_bulk_phase_j_db
    conn = _connect(data)
    try:
        before = conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
        conn.execute("DROP TABLE employee_bulk_lifecycle_results")
        conn.execute("DROP TABLE employee_lifecycle_events")
        migration = Path("migrations/20260825_employee_bulk_phase_j.sql").read_text()
        conn.executescript(migration)
        conn.executescript(migration)
        assert conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == before
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        conn.close()


def test_phase_j_single_resignation_uses_caller_transaction_and_canonical_lifecycle(employee_bulk_phase_j_db):
    data = employee_bulk_phase_j_db
    conn = _connect(data)
    actor = _actor(data)
    payload = {**_resign_request((81001,)), **_resign_request((81001,))["financial_by_employee"]["81001"]}
    try:
        with pytest.raises(EmployeeValidationError):
            ResignationService(conn).prepare(
                actor,
                81001,
                {**payload, "resign_date": (date.today() + timedelta(days=1)).isoformat()},
            )
        with pytest.raises(EmployeeValidationError):
            ResignationService(conn).prepare(actor, 81001, {**payload, "merit_pay": "bukan angka"})
        with pytest.raises(EmployeeValidationError):
            ResignationService(conn).prepare(
                actor,
                81001,
                {**payload, "time_off_compensation": "999999999999999.99", "amount_per_day": "2"},
            )
        result = ResignationService(conn).execute(actor, 81001, payload)
        assert result["total_amount"] == 400.0
        assert result["status"] == "completed"
        conn.rollback()
        assert conn.execute("SELECT COUNT(*) FROM employee_resignations WHERE employee_id=81001").fetchone()[0] == 0
        assert conn.execute("SELECT is_active FROM employees WHERE id=81001").fetchone()[0] == 1

        result = ResignationService(conn).execute(actor, 81001, payload)
        conn.commit()
        assert result["lifecycle"]["effects"]["assignments_ended"] == 1
        assert result["lifecycle"]["effects"]["accounts_deactivated"] == 1
        assert conn.execute("SELECT employment_status FROM employee_employments WHERE employee_id=81001").fetchone()[0] == "resigned"
        assert conn.execute("SELECT status FROM assignments WHERE employee_id=81001").fetchone()[0] == "ENDED"
        assert conn.execute("SELECT is_active FROM users WHERE id=?", (data["account_1"],)).fetchone()[0] == 0
        assert conn.execute("SELECT change_type FROM employee_employment_histories WHERE employee_id=81001 ORDER BY id DESC LIMIT 1").fetchone()[0] == "employee_exit"
    finally:
        conn.close()


@pytest.mark.parametrize(
    ("exit_type", "expected_status"),
    [
        ("voluntary_resignation", "resigned"),
        ("mutual_separation", "resigned"),
        ("retirement", "retired"),
        ("termination", "terminated"),
        ("contract_end", "inactive"),
        ("job_abandonment", "terminated"),
        ("death", "inactive"),
        ("other", "inactive"),
    ],
)
def test_employee_exit_classification_drives_canonical_lifecycle_status(
    employee_bulk_phase_j_db,
    exit_type,
    expected_status,
):
    data = employee_bulk_phase_j_db
    conn = _connect(data)
    try:
        payload = {
            **_resign_request((81001,)),
            **_resign_request((81001,))["financial_by_employee"]["81001"],
            "exit_date": date.today().isoformat(),
            "exit_type": exit_type,
            "reason": f"Synthetic Employee Exit: {exit_type}",
        }
        result = ResignationService(conn).execute(_actor(data), 81001, payload)
        conn.commit()

        assert result["exit_type"] == exit_type
        assert result["exit_status"] == expected_status
        record = conn.execute(
            "SELECT exit_type FROM employee_resignations WHERE employee_id=81001"
        ).fetchone()
        assert record["exit_type"] == exit_type
        assert conn.execute(
            "SELECT employment_status FROM employee_employments WHERE employee_id=81001"
        ).fetchone()[0] == expected_status
    finally:
        conn.close()


def test_phase_j_batch_resign_financial_grid_atomic_replay_reload(employee_bulk_phase_j_db):
    data = employee_bulk_phase_j_db
    conn = _connect(data)
    try:
        actor = _actor(data)
        coordinator = EmployeeBulkLifecycleCoordinator(conn)
        preview = coordinator.preview(
            actor,
            tenant_id=data["tenant_a"],
            action="resign",
            employee_ids=[81001, 81002],
            request_payload=_resign_request(),
        )
        assert preview["eligible_count"] == 2
        assert preview["typed_confirmation"] == "EXIT 2 EMPLOYEE"
        assert [item["preview"]["total_amount"] for item in preview["items"]] == [400.0, 1900.0]
        with pytest.raises(EmployeeValidationError):
            coordinator.execute(
                actor,
                tenant_id=data["tenant_a"],
                preview_token=preview["preview_token"],
                preview_digest=preview["preview_digest"],
                idempotency_key="phase-j-resign-001",
                typed_confirmation="RESIGN EMPLOYEE",
            )
        result = coordinator.execute(
            actor,
            tenant_id=data["tenant_a"],
            preview_token=preview["preview_token"],
            preview_digest=preview["preview_digest"],
            idempotency_key="phase-j-resign-001",
            typed_confirmation="RESIGN 2 EMPLOYEE",
        )
        conn.commit()
        assert result["completed_count"] == 2
        assert [item["total_amount"] for item in result["results"]] == [400.0, 1900.0]
        assert conn.execute("SELECT COUNT(*) FROM employee_resignations WHERE employee_id IN (81001,81002)").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM assignments WHERE employee_id IN (81001,81002) AND status='ENDED'").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM users WHERE id IN (?,?) AND is_active=0", (data["account_1"], data["account_2"])).fetchone()[0] == 2
        replay = coordinator.execute(
            actor,
            tenant_id=data["tenant_a"],
            preview_token=preview["preview_token"],
            preview_digest=preview["preview_digest"],
            idempotency_key="phase-j-resign-001",
            typed_confirmation="RESIGN 2 EMPLOYEE",
        )
        assert replay["idempotent_replay"] is True
        detail = coordinator.get_batch(actor, tenant_id=data["tenant_a"], batch_id=preview["batch_id"])
        assert detail["batch_status"] == "COMPLETED"
        assert len(detail["items"]) == 2
        assert [event["event_type"] for event in detail["events"]] == ["PREVIEW_CREATED", "EXECUTE_COMPLETED"]
    finally:
        conn.close()


def test_phase_j_resign_stale_and_second_row_failure_have_no_partial_mutation(employee_bulk_phase_j_db, monkeypatch):
    data = employee_bulk_phase_j_db
    conn = _connect(data)
    try:
        actor = _actor(data)
        coordinator = EmployeeBulkLifecycleCoordinator(conn)
        stale = coordinator.preview(actor, tenant_id=data["tenant_a"], action="resign", employee_ids=[81001], request_payload=_resign_request((81001,)))
        conn.execute("UPDATE employee_employments SET updated_at='2099-01-01T00:00:00+00:00' WHERE employee_id=81001")
        with pytest.raises(EmployeeBulkConflict):
            coordinator.execute(
                actor,
                tenant_id=data["tenant_a"],
                preview_token=stale["preview_token"],
                preview_digest=stale["preview_digest"],
                idempotency_key="phase-j-stale-001",
                typed_confirmation="RESIGN 1 EMPLOYEE",
            )
        conn.commit()
        assert conn.execute("SELECT status FROM employee_bulk_batches WHERE id=?", (stale["batch_id"],)).fetchone()[0] == "STALE"
        assert conn.execute("SELECT COUNT(*) FROM employee_resignations").fetchone()[0] == 0

        rollback_preview = coordinator.preview(actor, tenant_id=data["tenant_a"], action="resign", employee_ids=[81001, 81002], request_payload=_resign_request())
        original = ResignationService.execute
        calls = {"count": 0}

        def fail_second(self, *args, **kwargs):
            calls["count"] += 1
            if calls["count"] == 2:
                raise RuntimeError("synthetic second resignation failure")
            return original(self, *args, **kwargs)

        monkeypatch.setattr(ResignationService, "execute", fail_second)
        with pytest.raises(EmployeeBulkConflict):
            coordinator.execute(
                actor,
                tenant_id=data["tenant_a"],
                preview_token=rollback_preview["preview_token"],
                preview_digest=rollback_preview["preview_digest"],
                idempotency_key="phase-j-rollback-001",
                typed_confirmation="RESIGN 2 EMPLOYEE",
            )
        conn.commit()
        assert conn.execute("SELECT COUNT(*) FROM employee_resignations").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM assignments WHERE employee_id IN (81001,81002) AND status='ACTIVE'").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM users WHERE id IN (?,?) AND is_active=1", (data["account_1"], data["account_2"])).fetchone()[0] == 2
    finally:
        conn.close()


def test_phase_j_archive_blocks_dependencies_and_soft_archives_without_deleting_children(employee_bulk_phase_j_db):
    data = employee_bulk_phase_j_db
    conn = _connect(data)
    try:
        actor = _actor(data)
        coordinator = EmployeeBulkLifecycleCoordinator(conn)
        blocked = coordinator.preview(
            actor,
            tenant_id=data["tenant_a"],
            action="archive",
            employee_ids=[81001],
            request_payload={"reason": "Data aktif tidak boleh diarsipkan"},
        )
        assert blocked["execute_available"] is False
        assert blocked["blocked_count"] == 1
        with pytest.raises(EmployeeValidationError):
            coordinator.preview(
                actor,
                tenant_id=data["tenant_a"],
                action="archive",
                employee_ids=[81005],
                request_payload={"reason": "x" * 501},
            )

        preview = coordinator.preview(
            actor,
            tenant_id=data["tenant_a"],
            action="archive",
            employee_ids=[81005, 81006],
            request_payload={"reason": "Data inactive duplikat hasil persiapan"},
        )
        persisted_preview = " ".join(
            row[0]
            for row in conn.execute(
                "SELECT preview_payload_json FROM employee_bulk_batch_items WHERE batch_id=?",
                (preview["batch_id"],),
            )
        )
        assert "Bulk ARCHIVE" not in persisted_preview
        assert "@test.local" not in persisted_preview
        result = coordinator.execute(
            actor,
            tenant_id=data["tenant_a"],
            preview_token=preview["preview_token"],
            preview_digest=preview["preview_digest"],
            idempotency_key="phase-j-archive-001",
            typed_confirmation="ARSIPKAN 2 EMPLOYEE",
        )
        conn.commit()
        assert result["hard_delete_used"] is False
        assert conn.execute("SELECT COUNT(*) FROM employees WHERE id IN (81005,81006)").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM employees WHERE id IN (81005,81006) AND deleted_at IS NOT NULL").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM employee_employments WHERE employee_id IN (81005,81006)").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM employee_lifecycle_events WHERE employee_id IN (81005,81006) AND event_type='ARCHIVED'").fetchone()[0] == 2
    finally:
        conn.close()


def test_phase_j_archive_second_row_failure_rolls_back_soft_archive_and_events(employee_bulk_phase_j_db, monkeypatch):
    data = employee_bulk_phase_j_db
    conn = _connect(data)
    try:
        actor = _actor(data)
        coordinator = EmployeeBulkLifecycleCoordinator(conn)
        preview = coordinator.preview(
            actor,
            tenant_id=data["tenant_a"],
            action="archive",
            employee_ids=[81005, 81006],
            request_payload={"reason": "Rollback archive synthetic"},
        )
        original = EmployeeArchiveService.execute
        calls = {"count": 0}

        def fail_second(self, *args, **kwargs):
            calls["count"] += 1
            if calls["count"] == 2:
                raise RuntimeError("synthetic archive failure")
            return original(self, *args, **kwargs)

        monkeypatch.setattr(EmployeeArchiveService, "execute", fail_second)
        with pytest.raises(EmployeeBulkConflict):
            coordinator.execute(
                actor,
                tenant_id=data["tenant_a"],
                preview_token=preview["preview_token"],
                preview_digest=preview["preview_digest"],
                idempotency_key="phase-j-archive-rollback",
                typed_confirmation="ARSIPKAN 2 EMPLOYEE",
            )
        conn.commit()
        assert conn.execute("SELECT COUNT(*) FROM employees WHERE id IN (81005,81006) AND deleted_at IS NULL").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM employee_lifecycle_events WHERE employee_id IN (81005,81006)").fetchone()[0] == 0
        assert conn.execute("SELECT status FROM employee_bulk_batches WHERE id=?", (preview["batch_id"],)).fetchone()[0] == "FAILED"
    finally:
        conn.close()


def test_phase_j_cross_tenant_and_permission_denials_do_not_disclose_identity(employee_bulk_phase_j_db):
    data = employee_bulk_phase_j_db
    conn = _connect(data)
    try:
        coordinator = EmployeeBulkLifecycleCoordinator(conn)
        with pytest.raises(EmployeeServiceNotFound) as foreign:
            coordinator.preview(
                _actor(data),
                tenant_id=data["tenant_a"],
                action="resign",
                employee_ids=[82001],
                request_payload={**_resign_request((81001,)), "financial_by_employee": {"82001": {}}},
            )
        assert "Foreign Private Employee" not in str(foreign.value)
        with pytest.raises(EmployeeServiceForbidden):
            coordinator.preview(
                _actor(data, role="tenant_admin", permissions={"manage_employees_actions": True}),
                tenant_id=data["tenant_a"],
                action="resign",
                employee_ids=[81001],
                request_payload=_resign_request((81001,)),
            )
    finally:
        conn.close()


def test_phase_j_api_resign_execute_and_hard_delete_route_is_non_mutating(employee_bulk_phase_j_db):
    data = employee_bulk_phase_j_db
    application = presensi.create_app()
    application.config.update(TESTING=True)
    client = application.test_client()
    _login(client, "bulk-h-admin@test.local", "hr_superadmin", data["tenant_a"])
    preview_response = client.post(
        "/dashboard/admin/employees/bulk/lifecycle/preview",
        json={"action": "resign", "employee_ids": [81001, 81002], "request": _resign_request()},
        headers={"X-CSRF-Token": "csrf-bulk-phase-h"},
    )
    assert preview_response.status_code == 200
    preview = preview_response.get_json()["data"]
    execute = client.post(
        "/dashboard/admin/employees/bulk/lifecycle/execute",
        json={
            "preview_token": preview["preview_token"],
            "preview_digest": preview["preview_digest"],
            "typed_confirmation": preview["typed_confirmation"],
        },
        headers={"X-CSRF-Token": "csrf-bulk-phase-h", "Idempotency-Key": "phase-j-api-001"},
    )
    assert execute.status_code == 201
    before = _connect(data).execute("SELECT COUNT(*) FROM employees WHERE id=81005").fetchone()[0]
    blocked_hard_delete = client.post(
        "/dashboard/admin/employees/81005/hard-delete",
        data={"csrf_token": "csrf-bulk-phase-h"},
    )
    assert blocked_hard_delete.status_code == 302
    conn = _connect(data)
    try:
        assert conn.execute("SELECT COUNT(*) FROM employees WHERE id=81005").fetchone()[0] == before
    finally:
        conn.close()


@pytest.fixture()
def employee_bulk_phase_j_browser(employee_bulk_phase_j_db):
    application = presensi.create_app()
    application.config.update(TESTING=True)
    port = _free_port()
    server = _ServerThread(application, port)
    server.start()
    yield {"base_url": f"http://127.0.0.1:{port}", "db": employee_bulk_phase_j_db}
    server.stop()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase_j_browser_resign_financial_grid_and_typed_confirmation(employee_bulk_phase_j_browser):
    base_url = employee_bulk_phase_j_browser["base_url"]
    data = employee_bulk_phase_j_browser["db"]
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        context = browser.new_context(viewport={"width": 1366, "height": 900})
        browser_login(context, base_url, "bulk-h-admin@test.local")
        page = context.new_page()
        page_errors = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.on("dialog", lambda dialog: dialog.accept())
        page.goto(f"{base_url}/dashboard/admin/employees", wait_until="networkidle")
        page.get_by_role("button", name="Pilih", exact=True).click()
        for name in ("Bulk Active", "Bulk Registered"):
            page.locator("[data-employee-bulk-row]").filter(has_text=name).locator("[data-employee-bulk-checkbox]").check()
        page.locator("[data-employee-bulk-menu-toggle]").click()
        page.get_by_role("menuitem", name="Preview Resign", exact=True).click()
        form = page.locator("[data-employee-bulk-lifecycle-form]")
        form.locator('[name="resign_date"]').fill(date.today().isoformat())
        form.locator('[name="reason"]').select_option(label="Mengundurkan Diri Dengan Kesepakatan")
        rows = form.locator("[data-financial-employee]")
        assert rows.count() == 2
        rows.nth(0).locator('[data-financial-field="merit_pay"]').fill("100")
        rows.nth(1).locator('[data-financial-field="merit_pay"]').fill("500")
        form.get_by_role("button", name="Buat Preview").click()
        page.get_by_text("Preview lifecycle tersimpan", exact=False).wait_for()
        confirmation = page.locator("[data-employee-bulk-lifecycle-confirm]")
        confirmation.fill("RESIGN 2 EMPLOYEE")
        page.get_by_role("button", name="Proses seluruh Resign").click()
        page.get_by_role("heading", name="Resign berhasil diproses").wait_for()
        assert not page_errors
        context.close()
        browser.close()
    conn = _connect(data)
    try:
        assert conn.execute("SELECT COUNT(*) FROM employee_resignations WHERE employee_id IN (81001,81002)").fetchone()[0] == 2
    finally:
        conn.close()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase_j_browser_archive_uses_soft_archive_and_never_delete_label(employee_bulk_phase_j_browser):
    base_url = employee_bulk_phase_j_browser["base_url"]
    data = employee_bulk_phase_j_browser["db"]
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        context = browser.new_context(viewport={"width": 1366, "height": 900})
        browser_login(context, base_url, "bulk-h-admin@test.local")
        page = context.new_page()
        page_errors = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.on("dialog", lambda dialog: dialog.accept())
        page.goto(f"{base_url}/dashboard/admin/employees", wait_until="networkidle")
        assert page.get_by_role("menuitem", name="Delete", exact=True).count() == 0
        page.get_by_role("button", name="Pilih", exact=True).click()
        for name in ("Bulk ARCHIVE-A", "Bulk ARCHIVE-B"):
            page.locator("[data-employee-bulk-row]").filter(has_text=name).locator("[data-employee-bulk-checkbox]").check()
        page.locator("[data-employee-bulk-menu-toggle]").click()
        page.get_by_role("menuitem", name="Preview Nonaktifkan / Arsipkan", exact=True).click()
        form = page.locator("[data-employee-bulk-lifecycle-form]")
        form.locator('[name="archive_reason"]').fill("Data inactive duplikat untuk archive")
        form.get_by_role("button", name="Buat Preview").click()
        page.get_by_text("Preview lifecycle tersimpan", exact=False).wait_for()
        page.locator("[data-employee-bulk-lifecycle-confirm]").fill("ARSIPKAN 2 EMPLOYEE")
        page.get_by_role("button", name="Arsipkan seluruh Employee").click()
        page.get_by_role("heading", name="Employee berhasil diarsipkan").wait_for()
        page.get_by_role("button", name="Muat ulang daftar Employee").click()
        page.wait_for_load_state("networkidle")
        assert page.get_by_text("Bulk ARCHIVE-A", exact=False).count() == 0
        assert page.get_by_text("Bulk ARCHIVE-B", exact=False).count() == 0
        assert not page_errors
        context.close()
        browser.close()
    conn = _connect(data)
    try:
        assert conn.execute("SELECT COUNT(*) FROM employees WHERE id IN (81005,81006)").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM employees WHERE id IN (81005,81006) AND deleted_at IS NOT NULL").fetchone()[0] == 2
    finally:
        conn.close()
