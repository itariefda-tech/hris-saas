from __future__ import annotations

import sqlite3
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.employee import (
    EmployeeBulkConflict,
    EmployeeBulkMovementCoordinator,
    EmployeeServiceForbidden,
    MovementService,
    ensure_employee_bulk_phase_i_schema,
)
from tests.test_employee_bulk_phase_h import (
    _login,
    employee_bulk_phase_h_db,
)
from tests.test_employee_import_phase10_playwright_e2e import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    _login as browser_login,
    sync_playwright,
)


@pytest.fixture()
def employee_bulk_phase_i_db(employee_bulk_phase_h_db):
    db_path = employee_bulk_phase_h_db["path"]
    tenant_id = employee_bulk_phase_h_db["tenant_a"]
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        presensi._ensure_employee_movement_status_rehire_schema(conn)
        ensure_employee_bulk_phase_i_schema(conn)
        admin_id = int(
            conn.execute(
                "SELECT id FROM users WHERE email='bulk-h-admin@test.local'"
            ).fetchone()[0]
        )
        other_actor_id = int(
            conn.execute(
                "SELECT id FROM users WHERE email='bulk-h-assistant@test.local'"
            ).fetchone()[0]
        )
        old_position_id = int(
            conn.execute(
                """
                INSERT INTO positions (
                    tenant_id, position_code, name, status, is_active,
                    created_at, updated_at
                ) VALUES (?, 'BULK-I-OLD', 'Security Officer', 'ACTIVE', 1,
                          '2026-08-25T00:00:00+00:00', '2026-08-25T00:00:00+00:00')
                """,
                (tenant_id,),
            ).lastrowid
        )
        target_position_id = int(
            conn.execute(
                """
                INSERT INTO positions (
                    tenant_id, position_code, name, status, is_active,
                    created_at, updated_at
                ) VALUES (?, 'BULK-I-TARGET', 'Senior Security Officer', 'ACTIVE', 1,
                          '2026-08-25T00:00:00+00:00', '2026-08-25T00:00:00+00:00')
                """,
                (tenant_id,),
            ).lastrowid
        )
        conn.execute(
            """
            UPDATE employee_employments
            SET position_id=?, position_name='Security Officer',
                updated_at='2026-08-25T00:00:00+00:00'
            WHERE employee_id IN (81001,81002)
            """,
            (old_position_id,),
        )
        conn.commit()
    finally:
        conn.close()
    return {
        **employee_bulk_phase_h_db,
        "admin_id": admin_id,
        "other_actor_id": other_actor_id,
        "old_position_id": old_position_id,
        "target_position_id": target_position_id,
    }


def _actor(data, *, user_id=None, tenant_id=None, permitted=True):
    permissions = {
        "manage_employees": True,
        "manage_employees_actions": True,
        "employee_movement.create": permitted,
    }
    return {
        "id": user_id or data["admin_id"],
        "role": "tenant_admin",
        "tenant_id": tenant_id or data["tenant_a"],
        "permissions": permissions,
    }


def _movement(data, **overrides):
    payload = {
        "movement_type": "PROMOTION",
        "effective_date": date.today().isoformat(),
        "reason": "Promosi kolektif hasil evaluasi operasional",
        "notes": "Phase I atomic batch test",
        "items": [
            {
                "field_name": "position_id",
                "after_value": str(data["target_position_id"]),
                "value_type": "integer",
            }
        ],
    }
    payload.update(overrides)
    return payload


def _connect(data):
    conn = sqlite3.connect(data["path"])
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _operational_snapshot(conn):
    return {
        "employees": [tuple(row) for row in conn.execute(
            "SELECT id,is_active,updated_at FROM employees WHERE id IN (81001,81002) ORDER BY id"
        )],
        "employments": [tuple(row) for row in conn.execute(
            "SELECT employee_id,employment_status,position_id,position_name,updated_at FROM employee_employments WHERE employee_id IN (81001,81002) ORDER BY employee_id"
        )],
        "assignments": [tuple(row) for row in conn.execute(
            "SELECT id,employee_id,status FROM assignments WHERE employee_id IN (81001,81002) ORDER BY id"
        )],
    }


def test_phase_i_migration_is_additive_and_repeatable(employee_bulk_phase_i_db):
    data = employee_bulk_phase_i_db
    conn = _connect(data)
    try:
        before = _operational_snapshot(conn)
        # Rehearse the versioned migration from its true pre-Phase-I state. This
        # database is a disposable per-test fixture; operational domain rows remain.
        conn.execute("DROP TABLE employee_bulk_batch_events")
        conn.execute("DROP TABLE employee_bulk_batch_items")
        conn.execute("DROP TABLE employee_bulk_batches")
        migration = Path("migrations/20260825_employee_bulk_phase_i.sql").read_text()
        conn.executescript(migration)
        conn.executescript(migration)
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'employee_bulk_batch%'"
            )
        }
        assert tables == {
            "employee_bulk_batches",
            "employee_bulk_batch_items",
            "employee_bulk_batch_events",
        }
        assert _operational_snapshot(conn) == before
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        conn.close()


def test_phase_i_preview_execute_replay_reload_and_history(employee_bulk_phase_i_db):
    data = employee_bulk_phase_i_db
    conn = _connect(data)
    audit_events = []
    try:
        actor = _actor(data)
        before = _operational_snapshot(conn)
        coordinator = EmployeeBulkMovementCoordinator(conn, audit_hook=audit_events.append)
        preview = coordinator.preview(
            actor,
            tenant_id=data["tenant_a"],
            employee_ids=[81001, 81002],
            movement=_movement(data),
        )
        assert preview["execute_available"] is True
        assert preview["eligible_count"] == 2
        assert conn.execute("SELECT COUNT(*) FROM employee_movement_requests").fetchone()[0] == 0
        stored = conn.execute(
            "SELECT preview_token_hash,request_payload_json FROM employee_bulk_batches WHERE id=?",
            (preview["batch_id"],),
        ).fetchone()
        assert stored["preview_token_hash"] != preview["preview_token"]
        assert "bulk-active@test.local" not in stored["request_payload_json"]
        persisted_item_json = " ".join(
            row[0]
            for row in conn.execute(
                "SELECT preview_payload_json FROM employee_bulk_batch_items WHERE batch_id=?",
                (preview["batch_id"],),
            )
        )
        assert "bulk-active@test.local" not in persisted_item_json
        assert "Bulk Active" not in persisted_item_json
        assert _operational_snapshot(conn) == before

        with pytest.raises(EmployeeBulkConflict):
            coordinator.execute(
                actor,
                tenant_id=data["tenant_a"],
                preview_token=preview["preview_token"],
                preview_digest="tampered-preview-digest",
                idempotency_key="phase-i-tamper-001",
            )

        result = coordinator.execute(
            actor,
            tenant_id=data["tenant_a"],
            preview_token=preview["preview_token"],
            preview_digest=preview["preview_digest"],
            idempotency_key="phase-i-success-001",
        )
        conn.commit()
        assert result["batch_status"] == "COMPLETED"
        assert result["created_count"] == 2
        assert result["approval_bypassed"] is False
        assert result["apply_bypassed"] is False
        rows = conn.execute(
            """
            SELECT employee_id,request_status,requested_by_user_id,requested_at,source
            FROM employee_movement_requests ORDER BY employee_id
            """
        ).fetchall()
        assert [tuple(row) for row in rows] == [
            (81001, "DRAFT", None, None, "employee_bulk_movement_phase_i"),
            (81002, "DRAFT", None, None, "employee_bulk_movement_phase_i"),
        ]
        assert _operational_snapshot(conn) == before
        assert len(audit_events) == 2
        persisted_key_hash = conn.execute(
            "SELECT idempotency_key_hash FROM employee_bulk_batches WHERE id=?",
            (preview["batch_id"],),
        ).fetchone()[0]
        assert persisted_key_hash != "phase-i-success-001"

        replay = coordinator.execute(
            actor,
            tenant_id=data["tenant_a"],
            preview_token=preview["preview_token"],
            preview_digest=preview["preview_digest"],
            idempotency_key="phase-i-success-001",
        )
        assert replay["idempotent_replay"] is True
        assert conn.execute("SELECT COUNT(*) FROM employee_movement_requests").fetchone()[0] == 2
        with pytest.raises(EmployeeBulkConflict):
            coordinator.execute(
                actor,
                tenant_id=data["tenant_a"],
                preview_token=preview["preview_token"],
                preview_digest=preview["preview_digest"],
                idempotency_key="phase-i-success-other",
            )

        reloaded = coordinator.get_batch(
            actor,
            tenant_id=data["tenant_a"],
            batch_id=preview["batch_id"],
        )
        assert reloaded["batch_status"] == "COMPLETED"
        assert [item["request_status"] for item in reloaded["items"]] == ["DRAFT", "DRAFT"]
        assert [event["event_type"] for event in reloaded["events"]] == [
            "PREVIEW_CREATED",
            "EXECUTE_COMPLETED",
        ]
        assert all("expected_version" not in item for item in reloaded["items"])
        history = MovementService(conn).get_history(actor, 81001)
        assert history[0]["request_status"] == "DRAFT"
    finally:
        conn.close()


def test_phase_i_conflict_actor_and_stale_preview_are_blocked(employee_bulk_phase_i_db):
    data = employee_bulk_phase_i_db
    conn = _connect(data)
    try:
        actor = _actor(data)
        existing = MovementService(conn).create_request(
            actor,
            {"employee_id": 81001, **_movement(data)},
        )
        conflict_preview = EmployeeBulkMovementCoordinator(conn).preview(
            actor,
            tenant_id=data["tenant_a"],
            employee_ids=[81001],
            movement=_movement(data),
        )
        assert existing["request_status"] == "DRAFT"
        assert conflict_preview["execute_available"] is False
        assert conflict_preview["blocked_count"] == 1

        clean_preview = EmployeeBulkMovementCoordinator(conn).preview(
            actor,
            tenant_id=data["tenant_a"],
            employee_ids=[81002],
            movement=_movement(data),
        )
        with pytest.raises(EmployeeServiceForbidden):
            EmployeeBulkMovementCoordinator(conn).execute(
                _actor(data, user_id=data["other_actor_id"]),
                tenant_id=data["tenant_a"],
                preview_token=clean_preview["preview_token"],
                preview_digest=clean_preview["preview_digest"],
                idempotency_key="phase-i-other-actor",
            )
        conn.execute(
            "UPDATE employee_employments SET updated_at='2026-08-25T12:00:00+00:00' WHERE employee_id=81002"
        )
        with pytest.raises(EmployeeBulkConflict) as exc_info:
            EmployeeBulkMovementCoordinator(conn).execute(
                actor,
                tenant_id=data["tenant_a"],
                preview_token=clean_preview["preview_token"],
                preview_digest=clean_preview["preview_digest"],
                idempotency_key="phase-i-stale-001",
            )
        assert exc_info.value.details["persist_failure"] is True
        conn.commit()
        batch = conn.execute(
            "SELECT status,failure_code FROM employee_bulk_batches WHERE id=?",
            (clean_preview["batch_id"],),
        ).fetchone()
        assert tuple(batch) == ("STALE", "preview_stale")
        assert conn.execute(
            "SELECT COUNT(*) FROM employee_movement_requests WHERE employee_id=81002"
        ).fetchone()[0] == 0

        baseline = datetime(2026, 8, 25, 0, 0, tzinfo=timezone.utc)
        expiry_preview = EmployeeBulkMovementCoordinator(
            conn,
            now_factory=lambda: baseline,
        ).preview(
            actor,
            tenant_id=data["tenant_a"],
            employee_ids=[81002],
            movement=_movement(data),
        )
        with pytest.raises(EmployeeBulkConflict) as expired_info:
            EmployeeBulkMovementCoordinator(
                conn,
                now_factory=lambda: baseline + timedelta(minutes=31),
            ).execute(
                actor,
                tenant_id=data["tenant_a"],
                preview_token=expiry_preview["preview_token"],
                preview_digest=expiry_preview["preview_digest"],
                idempotency_key="phase-i-expired-001",
            )
        assert expired_info.value.details["persist_failure"] is True
        conn.commit()
        assert conn.execute(
            "SELECT status FROM employee_bulk_batches WHERE id=?",
            (expiry_preview["batch_id"],),
        ).fetchone()[0] == "EXPIRED"
    finally:
        conn.close()


def test_phase_i_execute_rolls_back_every_draft_on_second_failure(employee_bulk_phase_i_db, monkeypatch):
    data = employee_bulk_phase_i_db
    conn = _connect(data)
    try:
        actor = _actor(data)
        coordinator = EmployeeBulkMovementCoordinator(conn)
        preview = coordinator.preview(
            actor,
            tenant_id=data["tenant_a"],
            employee_ids=[81001, 81002],
            movement=_movement(data),
        )
        original = MovementService.create_request
        calls = {"count": 0}

        def fail_second(self, *args, **kwargs):
            calls["count"] += 1
            if calls["count"] == 2:
                raise RuntimeError("synthetic second-row failure")
            return original(self, *args, **kwargs)

        monkeypatch.setattr(MovementService, "create_request", fail_second)
        with pytest.raises(EmployeeBulkConflict) as exc_info:
            coordinator.execute(
                actor,
                tenant_id=data["tenant_a"],
                preview_token=preview["preview_token"],
                preview_digest=preview["preview_digest"],
                idempotency_key="phase-i-rollback-001",
            )
        assert exc_info.value.details["persist_failure"] is True
        conn.commit()
        assert conn.execute("SELECT COUNT(*) FROM employee_movement_requests").fetchone()[0] == 0
        batch = conn.execute(
            "SELECT status,failure_code FROM employee_bulk_batches WHERE id=?",
            (preview["batch_id"],),
        ).fetchone()
        assert tuple(batch) == ("FAILED", "movement_batch_execute_failed")
        items = conn.execute(
            "SELECT result_status,movement_request_id FROM employee_bulk_batch_items WHERE batch_id=? ORDER BY row_order",
            (preview["batch_id"],),
        ).fetchall()
        assert all(item["movement_request_id"] is None for item in items)
    finally:
        conn.close()


def test_phase_i_api_execute_and_idempotent_replay(employee_bulk_phase_i_db):
    data = employee_bulk_phase_i_db
    application = presensi.create_app()
    application.config.update(TESTING=True)
    client = application.test_client()
    _login(client, "bulk-h-admin@test.local", "hr_superadmin", data["tenant_a"])
    payload = {"employee_ids": [81001, 81002], "movement": _movement(data)}
    preview_response = client.post(
        "/dashboard/admin/employees/bulk/movement/preview",
        json=payload,
        headers={"X-CSRF-Token": "csrf-bulk-phase-h"},
    )
    assert preview_response.status_code == 200
    preview = preview_response.get_json()["data"]
    execute_payload = {
        "preview_token": preview["preview_token"],
        "preview_digest": preview["preview_digest"],
    }
    first = client.post(
        "/dashboard/admin/employees/bulk/movement/execute",
        json=execute_payload,
        headers={
            "X-CSRF-Token": "csrf-bulk-phase-h",
            "Idempotency-Key": "phase-i-api-001",
        },
    )
    replay = client.post(
        "/dashboard/admin/employees/bulk/movement/execute",
        json=execute_payload,
        headers={
            "X-CSRF-Token": "csrf-bulk-phase-h",
            "Idempotency-Key": "phase-i-api-001",
        },
    )
    assert first.status_code == 201
    assert replay.status_code == 200
    assert replay.get_json()["data"]["idempotent_replay"] is True
    detail = client.get(
        f"/dashboard/admin/employees/bulk/movement/batches/{preview['batch_id']}"
    )
    assert detail.status_code == 200
    assert detail.get_json()["data"]["batch_status"] == "COMPLETED"


@pytest.fixture()
def employee_bulk_phase_i_browser(employee_bulk_phase_i_db):
    application = presensi.create_app()
    application.config.update(TESTING=True)
    port = _free_port()
    server = _ServerThread(application, port)
    server.start()
    yield {
        "base_url": f"http://127.0.0.1:{port}",
        "db": employee_bulk_phase_i_db,
    }
    server.stop()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase_i_browser_creates_drafts_without_applying_employee(employee_bulk_phase_i_browser):
    base_url = employee_bulk_phase_i_browser["base_url"]
    data = employee_bulk_phase_i_browser["db"]
    conn = _connect(data)
    before = _operational_snapshot(conn)
    conn.close()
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
            page.locator("[data-employee-bulk-row]").filter(has_text=name).locator(
                "[data-employee-bulk-checkbox]"
            ).check()
        page.locator("[data-employee-bulk-menu-toggle]").click()
        page.get_by_role("menuitem", name="Preview Movement", exact=True).click()
        movement_form = page.locator("[data-employee-bulk-movement-form]")
        movement_form.locator('[name="movement_type"]').select_option("PROMOTION")
        movement_form.locator('[name="effective_date"]').fill(date.today().isoformat())
        movement_form.locator('[name="reason"]').fill("Promosi kolektif UAT Phase I")
        movement_form.locator('[name="position_id"]').select_option(
            str(data["target_position_id"])
        )
        movement_form.get_by_role("button", name="Preview Movement").click()
        page.get_by_text("Preview tersimpan sebagai batch", exact=False).wait_for()
        assert page.locator('[data-preview-count="eligible"]').inner_text() == "2"
        page.locator("[data-employee-bulk-movement-ack]").check()
        page.get_by_role("button", name="Buat semua Movement Draft").click()
        page.get_by_role("heading", name="Movement Draft berhasil dibuat", exact=True).wait_for()
        assert page.get_by_text("Draft menunggu review dan Submit", exact=False).count() == 2
        assert not page_errors
        context.close()
        browser.close()
    conn = _connect(data)
    try:
        assert _operational_snapshot(conn) == before
        assert conn.execute(
            "SELECT COUNT(*) FROM employee_movement_requests WHERE request_status='DRAFT'"
        ).fetchone()[0] == 2
    finally:
        conn.close()
