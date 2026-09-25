from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from pathlib import Path

import app as presensi
import pytest
from services.assignment import AssignmentService
from services.assignment_bulk import (
    AssignmentBulkOperationsCoordinator,
    ensure_assignment_bulk_workspace_schema,
)
from tests.test_assignment_ui_phase_d import assignment_phase_d_db, _login as assignment_login
from tests.test_employee_bulk_phase_i import employee_bulk_phase_i_db
from tests.test_employee_bulk_phase_h import employee_bulk_phase_h_db, _login as bulk_login
from tests.test_employee_import_phase10_playwright_e2e import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    sync_playwright,
)


def _assignment_actor():
    return {
        "id": 811,
        "role": "hr_superadmin",
        "tenant_id": 1,
        "permissions": {"manage_employees": True, "manage_employees_actions": True},
    }


def _post(client, path: str, payload: dict, *, csrf: str, key: str | None = None):
    headers = {"X-CSRF-Token": csrf}
    if key:
        headers["Idempotency-Key"] = key
    return client.post(path, json=payload, headers=headers)


def test_batch2_assignment_migration_is_additive_repeatable_and_preserves_domain_rows(
    assignment_phase_d_db,
):
    conn = sqlite3.connect(assignment_phase_d_db)
    try:
        before = {
            "employees": conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0],
            "employments": conn.execute("SELECT COUNT(*) FROM employee_employments").fetchone()[0],
            "assignments": conn.execute("SELECT COUNT(*) FROM assignments").fetchone()[0],
        }
        migration = Path("migrations/20260926_assignment_bulk_workspace.sql").read_text(encoding="utf-8")
        conn.executescript(migration)
        conn.executescript(migration)
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'assignment_bulk_%'"
            )
        }
        assert tables == {"assignment_bulk_batches", "assignment_bulk_items", "assignment_bulk_events"}
        after = {
            "employees": conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0],
            "employments": conn.execute("SELECT COUNT(*) FROM employee_employments").fetchone()[0],
            "assignments": conn.execute("SELECT COUNT(*) FROM assignments").fetchone()[0],
        }
        assert after == before
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        conn.close()


def test_batch2_assignment_preview_apply_replace_history_and_replay(assignment_phase_d_db):
    conn = sqlite3.connect(assignment_phase_d_db)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        ensure_assignment_bulk_workspace_schema(conn)
        coordinator = AssignmentBulkOperationsCoordinator(conn)
        preview = coordinator.preview(
            _assignment_actor(),
            tenant_id=1,
            employee_ids=[81101, 81102],
            selection_digest="batch2-assignment-selection",
            command={
                "client_id": 811,
                "site_id": 811,
                "position_id": 8112,
                "start_date": "2026-09-01",
                "replace_existing": False,
            },
        )
        assert preview["execute_available"] is True
        assert preview["eligible_count"] == 2
        assert conn.execute("SELECT COUNT(*) FROM assignments").fetchone()[0] == 0
        result, status = coordinator.apply(
            _assignment_actor(), tenant_id=1,
            preview_token=preview["preview_token"],
            preview_digest=preview["preview_digest"],
            idempotency_key="batch2-assignment-create-001",
        )
        conn.commit()
        assert status == 201
        assert result["created_count"] == 2
        assert conn.execute("SELECT COUNT(*) FROM assignments WHERE status='ACTIVE'").fetchone()[0] == 2
        replay, replay_status = coordinator.apply(
            _assignment_actor(), tenant_id=1,
            preview_token=preview["preview_token"],
            preview_digest=preview["preview_digest"],
            idempotency_key="batch2-assignment-create-001",
        )
        assert replay_status == 200 and replay["idempotent_replay"] is True

        replacement = coordinator.preview(
            _assignment_actor(), tenant_id=1, employee_ids=[81101],
            selection_digest="batch2-assignment-replace",
            command={
                "client_id": 811, "site_id": 811, "position_id": 8113,
                "start_date": "2026-10-01", "replace_existing": True,
            },
        )
        assert replacement["items"][0]["outcome"] == "WARNING"
        replaced, _ = coordinator.apply(
            _assignment_actor(), tenant_id=1,
            preview_token=replacement["preview_token"],
            preview_digest=replacement["preview_digest"],
            idempotency_key="batch2-assignment-replace-001",
        )
        conn.commit()
        rows = conn.execute(
            "SELECT status,position_id,job_title,start_date,end_date FROM assignments WHERE employee_id=81101 ORDER BY id"
        ).fetchall()
        assert [row["status"] for row in rows] == ["ENDED", "ACTIVE"]
        assert rows[0]["job_title"] == "Operator"
        assert rows[1]["position_id"] == 8113
        assert replaced["created_count"] == 1
        employment = conn.execute("SELECT position_id,position_name FROM employee_employments WHERE employee_id=81101").fetchone()
        assert tuple(employment) == (8113, "Senior Operator")
    finally:
        conn.close()


def test_batch2_assignment_http_scope_stale_and_receipt(assignment_phase_d_db):
    application = presensi.create_app()
    application.config.update(TESTING=True)
    with application.test_client() as client:
        assignment_login(client)
        page = client.get("/dashboard/admin/bulk-operations?domain=assignment")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert "Assignment / Penempatan" in html
        assert "Employment / Status" in html
        assert "bulk_operations_workspace_batch2.js" in html

        selection = _post(
            client, "/dashboard/admin/bulk-operations/employee/selection",
            {"mode": "explicit", "employee_ids": [81101], "filters": {}}, csrf="csrf-phase-d",
        ).get_json()["data"]
        preview_response = _post(
            client, "/dashboard/admin/bulk-operations/assignment/preview",
            {
                "selection_token": selection["selection_token"],
                "command": {"client_id": 811, "site_id": 811, "position_id": 8112, "start_date": "2026-09-01"},
            }, csrf="csrf-phase-d",
        )
        assert preview_response.status_code == 200
        preview = preview_response.get_json()["data"]

        conn = sqlite3.connect(assignment_phase_d_db)
        conn.execute("UPDATE sites SET is_active=0 WHERE id=811")
        conn.commit()
        conn.close()
        stale = _post(
            client, "/dashboard/admin/bulk-operations/assignment/apply",
            {"preview_token": preview["preview_token"], "preview_digest": preview["preview_digest"]},
            csrf="csrf-phase-d", key="batch2-assignment-stale-001",
        )
        assert stale.status_code == 409
        conn = sqlite3.connect(assignment_phase_d_db)
        assert conn.execute("SELECT COUNT(*) FROM assignments").fetchone()[0] == 0
        assert conn.execute("SELECT status FROM assignment_bulk_batches WHERE id=?", (preview["batch_id"],)).fetchone()[0] == "STALE"
        conn.close()


def test_batch2_assignment_rolls_back_whole_batch_on_second_writer_failure(
    assignment_phase_d_db, monkeypatch
):
    conn = sqlite3.connect(assignment_phase_d_db)
    conn.row_factory = sqlite3.Row
    try:
        ensure_assignment_bulk_workspace_schema(conn)
        coordinator = AssignmentBulkOperationsCoordinator(conn)
        preview = coordinator.preview(
            _assignment_actor(), tenant_id=1, employee_ids=[81101, 81102],
            selection_digest="batch2-rollback",
            command={"client_id": 811, "site_id": 811, "position_id": 8112, "start_date": "2026-09-01"},
        )
        conn.commit()
        original = AssignmentService.create_assignment
        calls = {"count": 0}

        def fail_second(self, *args, **kwargs):
            calls["count"] += 1
            if calls["count"] == 2:
                raise RuntimeError("synthetic second Assignment failure")
            return original(self, *args, **kwargs)

        monkeypatch.setattr(AssignmentService, "create_assignment", fail_second)
        conn.execute("BEGIN IMMEDIATE")
        try:
            coordinator.apply(
                _assignment_actor(), tenant_id=1,
                preview_token=preview["preview_token"], preview_digest=preview["preview_digest"],
                idempotency_key="batch2-assignment-rollback-001",
            )
        except RuntimeError:
            conn.rollback()
        else:
            raise AssertionError("Synthetic writer failure was not raised")
        assert conn.execute("SELECT COUNT(*) FROM assignments").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM assignment_bulk_items WHERE result_status='APPLIED'").fetchone()[0] == 0
    finally:
        conn.close()


def test_batch2_position_and_employment_create_movement_drafts_only(employee_bulk_phase_i_db):
    data = employee_bulk_phase_i_db
    application = presensi.create_app()
    application.config.update(TESTING=True)
    conn = sqlite3.connect(data["path"])
    department_id = int(conn.execute(
        """INSERT INTO departments (
               tenant_id,unit_code,name,status,is_active,created_at
           ) VALUES (?,'BATCH2-DEPT','Batch 2 Department','ACTIVE',1,CURRENT_TIMESTAMP)""",
        (data["tenant_a"],),
    ).lastrowid)
    conn.commit()
    conn.close()
    with application.test_client() as client:
        bulk_login(client, "bulk-h-admin@test.local", "hr_superadmin", data["tenant_a"])
        selection = _post(
            client, "/dashboard/admin/bulk-operations/employee/selection",
            {"mode": "explicit", "employee_ids": [81001, 81002], "filters": {}}, csrf="csrf-bulk-phase-h",
        ).get_json()["data"]
        effective = (date.today() + timedelta(days=5)).isoformat()
        mismatched_dependency = _post(
            client, "/dashboard/admin/bulk-operations/movement/preview",
            {
                "selection_token": selection["selection_token"], "domain": "position",
                "movement": {
                    "movement_type": "MUTATION", "effective_date": effective,
                    "reason": "Dependency invalid", "items": [
                        {"field_name": "department_id", "after_value": str(department_id), "value_type": "integer"},
                        {"field_name": "position_id", "after_value": str(data["target_position_id"]), "value_type": "integer"},
                    ],
                },
            }, csrf="csrf-bulk-phase-h",
        )
        assert mismatched_dependency.status_code == 422
        position_preview_response = _post(
            client, "/dashboard/admin/bulk-operations/movement/preview",
            {
                "selection_token": selection["selection_token"],
                "domain": "position",
                "movement": {
                    "movement_type": "PROMOTION", "effective_date": effective,
                    "reason": "Batch 2 Position", "items": [{
                        "field_name": "position_id", "after_value": str(data["target_position_id"]), "value_type": "integer",
                    }],
                },
            }, csrf="csrf-bulk-phase-h",
        )
        assert position_preview_response.status_code == 200
        position_preview = position_preview_response.get_json()["data"]
        created = _post(
            client, "/dashboard/admin/bulk-operations/movement/apply",
            {"preview_token": position_preview["preview_token"], "preview_digest": position_preview["preview_digest"]},
            csrf="csrf-bulk-phase-h", key="batch2-position-draft-001",
        )
        assert created.status_code == 201
        assert created.get_json()["data"]["created_count"] == 2

    conn = sqlite3.connect(data["path"])
    conn.row_factory = sqlite3.Row
    try:
        statuses = conn.execute("SELECT request_status,source FROM employee_movement_requests ORDER BY id").fetchall()
        assert [row["request_status"] for row in statuses] == ["DRAFT", "DRAFT"]
        assert [row["source"] for row in statuses] == ["bulk_workspace", "bulk_workspace"]
        employments = conn.execute(
            "SELECT employee_id,employment_status,position_id FROM employee_employments WHERE employee_id IN (81001,81002) ORDER BY employee_id"
        ).fetchall()
        assert all(row["employment_status"] == "active" for row in employments)
        assert all(row["position_id"] == data["old_position_id"] for row in employments)
    finally:
        conn.close()


def test_batch2_employment_preview_preserves_dedicated_lifecycle_boundaries(employee_bulk_phase_i_db):
    data = employee_bulk_phase_i_db
    application = presensi.create_app()
    application.config.update(TESTING=True)
    with application.test_client() as client:
        bulk_login(client, "bulk-h-admin@test.local", "hr_superadmin", data["tenant_a"])
        selection = _post(
            client, "/dashboard/admin/bulk-operations/employee/selection",
            {"mode": "explicit", "employee_ids": [81001], "filters": {}}, csrf="csrf-bulk-phase-h",
        ).get_json()["data"]
        rejected = _post(
            client, "/dashboard/admin/bulk-operations/movement/preview",
            {
                "selection_token": selection["selection_token"], "domain": "employment",
                "movement": {"movement_type": "EMPLOYMENT_STATUS_CHANGE", "effective_date": date.today().isoformat(), "reason": "Tidak boleh bypass Exit", "items": [{"field_name": "employment_status", "after_value": "resigned", "value_type": "text"}]},
            }, csrf="csrf-bulk-phase-h",
        )
        assert rejected.status_code == 422
        allowed = _post(
            client, "/dashboard/admin/bulk-operations/movement/preview",
            {
                "selection_token": selection["selection_token"], "domain": "employment",
                "movement": {"movement_type": "EMPLOYMENT_STATUS_CHANGE", "effective_date": (date.today() + timedelta(days=3)).isoformat(), "reason": "Kontrak operasional", "items": [{"field_name": "employment_status", "after_value": "contract", "value_type": "text"}]},
            }, csrf="csrf-bulk-phase-h",
        )
        assert allowed.status_code == 200
        assert allowed.get_json()["data"]["execute_available"] is True

    conn = sqlite3.connect(data["path"])
    try:
        assert conn.execute("SELECT employment_status FROM employee_employments WHERE employee_id=81001").fetchone()[0] == "active"
        assert conn.execute("SELECT COUNT(*) FROM employee_movement_requests").fetchone()[0] == 0
    finally:
        conn.close()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_batch2_browser_assignment_command_previews_applies_and_reloads(assignment_phase_d_db):
    application = presensi.create_app()
    application.config.update(TESTING=True)
    port = _free_port()
    server = _ServerThread(application, port)
    server.start()
    base_url = f"http://127.0.0.1:{port}"
    session_client = application.test_client()
    assignment_login(session_client)
    session_cookie = session_client.get_cookie("session")
    assert session_cookie is not None
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(base_url=base_url, viewport={"width": 1440, "height": 1000})
            context.add_cookies([{"name": "session", "value": session_cookie.value, "url": base_url}])
            page = context.new_page()
            page_errors = []
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            page.goto(f"{base_url}/dashboard/admin/bulk-operations", wait_until="networkidle", timeout=60000)
            row = page.locator('tr[data-employee-id="81101"]')
            row.wait_for(timeout=30000)
            row.locator('input[type="checkbox"]').check()
            page.locator('[data-bulk-domain="assignment"]').click()
            form = page.locator('[data-assignment-command]')
            form.locator('[name="client_id"]').select_option("811")
            form.locator('[name="site_id"]').select_option("811")
            form.locator('[name="position_id"]').select_option("8112")
            form.locator('[name="start_date"]').fill("2026-09-01")
            form.get_by_role("button", name="Preview Assignment").click()
            page.locator('[data-command-review-modal]').wait_for(state="visible", timeout=30000)
            assert page.locator('[data-command-review-rows]').get_by_text("VALID", exact=True).is_visible()
            page.once("dialog", lambda dialog: dialog.accept())
            page.locator('[data-command-apply]').click()
            page.locator('[data-command-review-message]').filter(has_text="Assignment tersimpan").wait_for(timeout=30000)
            assert page_errors == []
            context.close()
            browser.close()
    finally:
        server.stop()

    conn = sqlite3.connect(assignment_phase_d_db)
    try:
        assert conn.execute("SELECT COUNT(*) FROM assignments WHERE employee_id=81101 AND status='ACTIVE'").fetchone()[0] == 1
    finally:
        conn.close()
