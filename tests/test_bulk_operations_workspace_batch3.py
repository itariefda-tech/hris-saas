from __future__ import annotations

import sqlite3
import time
from datetime import datetime, timedelta

import pytest
from werkzeug.datastructures import MultiDict

import app as presensi
from tests.test_bulk_operations_workspace_batch1 import (
    CSRF as BATCH1_CSRF,
    _login as batch1_login,
    batch1_app,
)
from tests.test_daily_roster_bulk_mode import _setup as setup_second_assignment
from tests.test_employee_import_phase10_playwright_e2e import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    sync_playwright,
)
from tests.test_shift_employee_canonical_r1b import _actor, r1b_db
from tests.test_shift_rotation_routes_rcr3a import _enable_http_actor, _login
from tests.test_shift_rotation_ui_rcr3b import _flask_app


def _post(client, path: str, payload: dict):
    return client.post(path, json=payload, headers={"X-CSRF-Token": "csrf-rcr3a"})


def _native_form() -> MultiDict:
    form = MultiDict(
        {
            "roster_mode": "bulk",
            "month": "2026-09",
            "roster_date": "2026-09-10",
            "client_id": "91100",
            "site_filter_id": "91200",
            "shift_id": "91500",
            "work_mode_policy_id": "1",
            "notes": "Batch 3 Roster",
        }
    )
    form.setlist("employee_ids", ["91300", "91301"])
    return form


def _enable_workspace_module():
    conn = presensi._db_connect()
    presensi._ensure_default_tenant_subscription(conn, 91000)
    conn.execute(
        """INSERT OR REPLACE INTO tenant_modules(
               tenant_id,module_key,source,is_enabled,created_at,updated_at
           ) VALUES(91000,'employee_management','test',1,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)"""
    )
    conn.commit()
    conn.close()


def test_batch3_roster_routes_have_schedule_permission_and_module_contract(r1b_db):
    application = _flask_app()
    rules = {rule.endpoint: rule for rule in application.url_map.iter_rules()}
    expected_methods = {
        "admin.bulk_operations_roster_preview": {"OPTIONS", "POST"},
        "admin.bulk_operations_roster_apply": {"OPTIONS", "POST"},
        "admin.bulk_operations_roster_batch_detail": {"HEAD", "OPTIONS", "GET"},
    }
    for endpoint, methods in expected_methods.items():
        assert endpoint in rules
        assert rules[endpoint].methods == methods
        assert presensi._permission_for_admin_endpoint(endpoint) == "manage_schedule"
        assert presensi._admin_endpoint_menu_key(endpoint) == "rosters"


def test_batch3_roster_http_preview_apply_receipt_replay_and_attendance_projection(r1b_db):
    setup_second_assignment()
    _enable_http_actor()
    _enable_workspace_module()
    application = _flask_app()
    with application.test_client() as client:
        _login(client)
        page = client.get("/dashboard/admin/bulk-operations?domain=roster")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert 'data-bulk-domain="roster"' in html
        assert "bulk_operations_workspace_batch3.js" in html
        assert "Roster / Work Schedule" in html

        selection = _post(
            client,
            "/dashboard/admin/bulk-operations/employee/selection",
            {"mode": "explicit", "employee_ids": [91300, 91301], "filters": {}},
        ).get_json()["data"]
        preview_response = _post(
            client,
            "/dashboard/admin/bulk-operations/roster/preview",
            {
                "selection_token": selection["selection_token"],
                "command": {
                    "site_id": 91200,
                    "roster_date": "2026-09-10",
                    "shift_id": 91500,
                    "work_mode_policy_id": 1,
                    "notes": "Workspace Roster",
                },
            },
        )
        assert preview_response.status_code == 200
        preview = preview_response.get_json()["data"]
        assert preview["execute_available"] is True
        assert preview["eligible_count"] == 2
        assert {item["outcome"] for item in preview["items"]} == {"VALID"}

        assert client.post(
            "/dashboard/admin/bulk-operations/roster/apply",
            json={"batch_key": preview["batch_key"], "preview_digest": preview["preview_digest"]},
        ).status_code == 403
        applied_response = _post(
            client,
            "/dashboard/admin/bulk-operations/roster/apply",
            {"batch_key": preview["batch_key"], "preview_digest": preview["preview_digest"]},
        )
        assert applied_response.status_code == 201
        applied = applied_response.get_json()["data"]
        assert applied["processed"] == 2 and applied["error_count"] == 0
        replay = _post(
            client,
            "/dashboard/admin/bulk-operations/roster/apply",
            {"batch_key": preview["batch_key"], "preview_digest": preview["preview_digest"]},
        )
        assert replay.status_code == 200
        assert replay.get_json()["data"]["idempotent_replay"] is True

        receipt = client.get(f'/dashboard/admin/bulk-operations/roster/batches/{preview["batch_key"]}')
        assert receipt.status_code == 200
        receipt_text = receipt.get_data(as_text=True)
        assert receipt.get_json()["data"]["status"] == "applied"
        assert "@test.local" not in receipt_text

    rows = presensi._list_employee_rosters(
        tenant_id=91000, site_id=91200, date_from="2026-09-10", date_to="2026-09-10"
    )
    assert len(rows) == 2
    plan = presensi._resolve_employee_work_plan(91400, "2026-09-10")
    assert plan["ready"] is True
    assert plan["source"] == "roster"
    assert plan["resolution_provenance"]["authoritative_source"] == "employee_rosters"
    assert plan["resolution_provenance"]["roster_id"] in {row["id"] for row in rows}


def test_batch3_native_apply_is_atomic_when_second_writer_fails(r1b_db, monkeypatch):
    setup_second_assignment()
    preview = presensi._roster_bulk_generate_from_form(_native_form(), _actor())
    original = presensi._insert_employee_roster_with_conn
    calls = {"count": 0}

    def fail_second(conn, payload, actor):
        calls["count"] += 1
        if calls["count"] == 2:
            raise RuntimeError("synthetic second Roster failure")
        return original(conn, payload, actor)

    monkeypatch.setattr(presensi, "_insert_employee_roster_with_conn", fail_second)
    with pytest.raises(RuntimeError, match="second Roster"):
        presensi._shift_r1g_apply_batch(preview["batch_key"], preview["source_checksum"], _actor())
    conn = presensi._db_connect()
    try:
        assert conn.execute("SELECT COUNT(*) FROM employee_rosters").fetchone()[0] == 0
        assert conn.execute(
            "SELECT status FROM shift_r1g_bulk_batches WHERE batch_key=?", (preview["batch_key"],)
        ).fetchone()[0] == "dry_run_completed"
    finally:
        conn.close()


def test_batch3_roster_actor_expiry_and_changed_reference_fail_closed(r1b_db):
    setup_second_assignment()
    preview = presensi._roster_bulk_generate_from_form(_native_form(), _actor())
    other_actor = presensi.User(
        id=99901,
        email="other.actor@test.local",
        role="hr_superadmin",
        name="Other Actor",
        tenant_id=91000,
        tier="enterprise",
    )
    assert presensi._shift_r1g_get_batch(preview["batch_key"], other_actor) is None
    with pytest.raises(ValueError, match="tidak ditemukan"):
        presensi._shift_r1g_apply_batch(preview["batch_key"], preview["source_checksum"], other_actor)

    foreign_actor = presensi.User(
        id=92400,
        email="foreign.actor@test.local",
        role="hr_superadmin",
        name="Foreign Actor",
        tenant_id=92000,
        tier="enterprise",
    )
    assert presensi._shift_r1g_get_batch(preview["batch_key"], foreign_actor) is None

    conn = presensi._db_connect()
    conn.execute(
        "UPDATE shift_r1g_bulk_batches SET created_at=? WHERE batch_key=?",
        ((datetime.now() - timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S"), preview["batch_key"]),
    )
    conn.commit()
    conn.close()
    with pytest.raises(ValueError, match="kedaluwarsa"):
        presensi._shift_r1g_apply_batch(preview["batch_key"], preview["source_checksum"], _actor())

    fresh = presensi._roster_bulk_generate_from_form(_native_form(), _actor())
    conn = presensi._db_connect()
    conn.execute("UPDATE shifts SET is_active=0 WHERE id=91500")
    conn.commit()
    conn.close()
    with pytest.raises(ValueError, match="berubah setelah preview"):
        presensi._shift_r1g_apply_batch(fresh["batch_key"], fresh["source_checksum"], _actor())

    conn = presensi._db_connect()
    conn.execute("UPDATE shifts SET is_active=1 WHERE id=91500")
    conn.commit()
    conn.close()
    changed_shift = presensi._roster_bulk_generate_from_form(_native_form(), _actor())
    conn = presensi._db_connect()
    conn.execute("UPDATE shifts SET start_time='08:30' WHERE id=91500")
    conn.commit()
    conn.close()
    with pytest.raises(ValueError, match="berubah setelah preview"):
        presensi._shift_r1g_apply_batch(
            changed_shift["batch_key"], changed_shift["source_checksum"], _actor()
        )

    conn = presensi._db_connect()
    try:
        assert conn.execute("SELECT COUNT(*) FROM employee_rosters").fetchone()[0] == 0
    finally:
        conn.close()


def test_batch3_scoped_roles_remain_fail_closed(batch1_app):
    application, _path = batch1_app
    with application.test_client() as client:
        batch1_login(client, user_id=9902, role="supervisor")
        assert client.get("/dashboard/admin/bulk-operations?domain=roster").status_code == 403
        for path in (
            "/dashboard/admin/bulk-operations/roster/preview",
            "/dashboard/admin/bulk-operations/roster/apply",
        ):
            assert client.post(
                path, json={}, headers={"X-CSRF-Token": BATCH1_CSRF}
            ).status_code == 403
        batch1_login(client, user_id=9903, role="client_admin")
        for method, path in (
            (client.get, "/dashboard/admin/bulk-operations?domain=roster"),
            (client.post, "/dashboard/admin/bulk-operations/roster/preview"),
            (client.post, "/dashboard/admin/bulk-operations/roster/apply"),
        ):
            response = method(path)
            assert response.status_code in {302, 403}


def test_batch3_thousand_employee_selection_is_measured_and_roster_limit_is_explicit(batch1_app):
    application, path = batch1_app
    conn = sqlite3.connect(path)
    now = presensi._now_ts()
    rows = []
    for index in range(998):
        employee_id = 10000 + index
        rows.append(
            (
                employee_id,
                f"PERF-{index:04d}",
                f"Performance Employee {index:04d}",
                f"perf-{index:04d}@bulk.test",
                f"08{index:08d}",
                now,
                now,
            )
        )
    conn.executemany(
        """INSERT INTO employees(
               id,nik,employee_number,name,full_name,email,no_hp,address,gender,status_nikah,
               is_active,tenant_id,created_at,updated_at
           ) VALUES(?,?,?,?,?,?,?,'Alamat','male','single',1,1,?,?)""",
        [(employee_id, number, number, name, name, email, phone, created, updated)
         for employee_id, number, name, email, phone, created, updated in rows],
    )
    conn.commit()
    conn.close()

    with application.test_client() as client:
        batch1_login(client)
        started = time.monotonic()
        selection_response = client.post(
            "/dashboard/admin/bulk-operations/employee/selection",
            json={"mode": "all_filtered", "employee_ids": [], "filters": {}},
            headers={"X-CSRF-Token": BATCH1_CSRF},
        )
        elapsed = time.monotonic() - started
        assert selection_response.status_code == 200
        selection = selection_response.get_json()["data"]
        assert selection["count"] == 1000
        assert elapsed < 5.0
        limited = client.post(
            "/dashboard/admin/bulk-operations/roster/preview",
            json={"selection_token": selection["selection_token"], "command": {}},
            headers={"X-CSRF-Token": BATCH1_CSRF},
        )
        assert limited.status_code == 413
        assert limited.get_json()["code"] == "employee_bulk_limit_exceeded"


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_batch3_browser_roster_preview_applies_reloads_and_stays_usable_on_mobile(r1b_db):
    setup_second_assignment()
    _enable_http_actor()
    _enable_workspace_module()
    application = _flask_app()
    port = _free_port()
    server = _ServerThread(application, port)
    server.start()
    base_url = f"http://127.0.0.1:{port}"
    session_client = application.test_client()
    _login(session_client)
    session_cookie = session_client.get_cookie("session")
    assert session_cookie is not None
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(base_url=base_url, viewport={"width": 1440, "height": 1000})
            context.add_cookies([{"name": "session", "value": session_cookie.value, "url": base_url}])
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto("/dashboard/admin/bulk-operations?domain=roster", wait_until="networkidle", timeout=60000)
            for employee_id in (91300, 91301):
                page.locator(f'tr[data-employee-id="{employee_id}"] input[type="checkbox"]').check()
            form = page.locator('[data-roster-command]')
            form.locator('[name="site_id"]').select_option("91200")
            form.locator('[name="roster_date"]').fill("2026-09-10")
            form.locator('[name="shift_id"]').select_option("91500")
            form.locator('[name="work_mode_policy_id"]').select_option("1")
            form.get_by_role("button", name="Preview Roster").click()
            modal = page.locator('[data-roster-review-modal]')
            modal.wait_for(state="visible", timeout=30000)
            assert modal.get_by_text("VALID", exact=True).count() == 2
            page.once("dialog", lambda dialog: dialog.accept())
            modal.get_by_role("button", name="Apply Roster atomik").click()
            page.locator('[data-roster-review-message]').filter(has_text="2 roster berhasil").wait_for(timeout=30000)
            page.set_viewport_size({"width": 390, "height": 844})
            assert modal.is_visible()
            assert modal.get_by_role("link", name="Buka receipt batch").is_visible()
            assert errors == []
            context.close()
            browser.close()
    finally:
        server.stop()

    conn = presensi._db_connect()
    try:
        assert conn.execute("SELECT COUNT(*) FROM employee_rosters").fetchone()[0] == 2
    finally:
        conn.close()
