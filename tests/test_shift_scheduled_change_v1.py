import sqlite3
from pathlib import Path

import pytest

import app as presensi
from tests.test_outsource_enterprise_playwright_smoke import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    _login_browser_context,
    sync_playwright,
)
from tests.test_shift_employee_canonical_r1b import r1b_db
from tests.test_shift_rotation_routes_rcr3a import _enable_http_actor, _login
from tests.test_shift_rotation_ui_rcr3b import _flask_app


@pytest.fixture(autouse=True)
def scheduled_change_clock(monkeypatch):
    # The scenarios below use September 2026 future-dated requests.
    monkeypatch.setattr(presensi, "_today_key", lambda: "2026-08-29")


def _actor(user_id: int, name: str = "Scheduler"):
    return presensi.User(
        id=user_id,
        email=f"scheduled-{user_id}@test.local",
        role="hr_superadmin",
        name=name,
        tenant_id=91000,
        tier="enterprise",
    )


def _apply_schemas():
    conn = presensi._db_connect()
    try:
        rotation = presensi._shift_rotation_migration_preflight_with_conn(conn)
        presensi._shift_rotation_apply_migration_with_conn(
            conn,
            apply_changes=True,
            expected_source_checksum=rotation["source_checksum"],
        )
        scheduled = presensi._shift_scheduled_change_migration_preflight_with_conn(conn)
        result = presensi._shift_scheduled_change_apply_migration_with_conn(
            conn,
            apply_changes=True,
            expected_source_checksum=scheduled["source_checksum"],
        )
        replay = presensi._shift_scheduled_change_apply_migration_with_conn(conn)
        assert result["applied"] is True
        assert replay["idempotent_replay"] is True
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        conn.close()


def _setup_swap():
    _apply_schemas()
    requester = _actor(91400, "Requester")
    approver = _actor(91401, "Approver")
    conn = presensi._db_connect()
    try:
        now = presensi._now_ts()
        conn.execute(
            """
            INSERT INTO assignments (
                id, tenant_id, employee_id, employee_user_id, client_id, site_id,
                shift_id, start_date, status, created_at
            ) VALUES (91601, 91000, 91301, 91401, 91100, 91200,
                      91500, '2026-07-01', 'ACTIVE', ?)
            """,
            (now,),
        )
        conn.commit()
    finally:
        conn.close()
    template_id = presensi._create_shift_rotation_template(
        tenant_id=91000,
        client_id=91100,
        site_id=91200,
        name="Scheduled Change Pattern",
        code="SCHG-V1",
        cycle_length_days=2,
        default_work_mode_policy_id=1,
        effective_from="2026-09-01",
        actor=requester,
    )
    presensi._set_shift_rotation_template_days(template_id, [91500, 91501], requester)
    presensi._activate_shift_rotation_template(template_id, requester)
    crew_a = presensi._create_shift_crew(
        tenant_id=91000,
        client_id=91100,
        site_id=91200,
        template_id=template_id,
        name="Regu A",
        code="SCHG-A",
        phase_offset_days=0,
        effective_from="2026-09-01",
        actor=requester,
    )
    crew_b = presensi._create_shift_crew(
        tenant_id=91000,
        client_id=91100,
        site_id=91200,
        template_id=template_id,
        name="Regu B",
        code="SCHG-B",
        phase_offset_days=1,
        effective_from="2026-09-01",
        actor=requester,
    )
    membership_a = presensi._add_shift_crew_membership(
        crew_id=crew_a,
        employee_id=91300,
        assignment_id=91600,
        role="leader",
        effective_from="2026-09-01",
        actor=requester,
    )
    membership_b = presensi._add_shift_crew_membership(
        crew_id=crew_b,
        employee_id=91301,
        assignment_id=91601,
        role="member",
        effective_from="2026-09-01",
        actor=requester,
    )
    original = presensi._shift_rotation_create_dry_run(
        {
            "template_id": template_id,
            "crew_ids": [crew_a, crew_b],
            "date_from": "2026-09-03",
            "date_to": "2026-09-05",
            "work_mode_policy_id": 1,
            "notes": "Original Rotation",
        },
        requester,
    )
    presensi._shift_rotation_apply_batch(
        original["batch_key"], original["source_checksum"], requester
    )
    payload = {
        "effective_from": "2026-09-03",
        "revision_to": "2026-09-05",
        "work_mode_policy_id": 1,
        "reason_source": "client_request",
        "reason_note": "Client meminta refresh komposisi regu.",
        "moves": [
            {"membership_id": membership_a, "target_crew_id": crew_b},
            {"membership_id": membership_b, "target_crew_id": crew_a},
        ],
    }
    return {
        "requester": requester,
        "approver": approver,
        "payload": payload,
        "membership_a": membership_a,
        "membership_b": membership_b,
        "crew_a": crew_a,
        "crew_b": crew_b,
    }


def test_scheduled_change_schema_rehearsal_is_zero_write_and_backup_restores(r1b_db, tmp_path):
    conn = presensi._db_connect()
    try:
        before = presensi._shift_scheduled_change_migration_preflight_with_conn(conn)
        rehearsal = presensi._shift_scheduled_change_apply_migration_with_conn(conn)
        after = presensi._shift_scheduled_change_migration_preflight_with_conn(conn)
        applied = presensi._shift_scheduled_change_apply_migration_with_conn(
            conn,
            apply_changes=True,
            expected_source_checksum=after["source_checksum"],
        )
        backup_path = tmp_path / "scheduled-change-backup.db"
        backup = sqlite3.connect(str(backup_path))
        conn.backup(backup)
        backup.close()
    finally:
        conn.close()
    assert rehearsal["rehearsed"] is True
    assert rehearsal["applied"] is False
    assert before["schema_snapshot"] == after["schema_snapshot"]
    assert applied["foreign_key_violations"] == []
    restored = sqlite3.connect(str(backup_path))
    try:
        tables = {
            row[0]
            for row in restored.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        assert set(presensi.SHIFT_SCHEDULED_CHANGE_TABLES) <= tables
        assert restored.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        restored.close()


def test_scheduled_change_sql_migration_is_repeatable_on_disposable_database(r1b_db):
    sql = Path("migrations/20260829_shift_scheduled_change_v1.sql").read_text(
        encoding="utf-8"
    )
    conn = presensi._db_connect()
    try:
        conn.executescript(sql)
        conn.executescript(sql)
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert all(
            presensi._table_exists(conn, table)
            for table in presensi.SHIFT_SCHEDULED_CHANGE_TABLES
        )
    finally:
        conn.close()


def test_scheduled_change_migration_preserves_preexisting_fk_baseline(r1b_db):
    conn = presensi._db_connect()
    try:
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute(
            """
            CREATE TABLE legacy_scheduled_change_fk_fixture (
                id INTEGER PRIMARY KEY,
                tenant_id INTEGER NOT NULL,
                FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT
            )
            """
        )
        conn.execute(
            "INSERT INTO legacy_scheduled_change_fk_fixture (id, tenant_id) VALUES (1, 99999999)"
        )
        conn.commit()
        conn.execute("PRAGMA foreign_keys = ON")
        preflight = presensi._shift_scheduled_change_migration_preflight_with_conn(conn)
        result = presensi._shift_scheduled_change_apply_migration_with_conn(
            conn,
            apply_changes=True,
            expected_source_checksum=preflight["source_checksum"],
        )
        violations = conn.execute("PRAGMA foreign_key_check").fetchall()
    finally:
        conn.close()
    assert result["foreign_key_violations"] == []
    assert result["foreign_key_violation_count_before"] == 1
    assert result["foreign_key_violation_count_after"] == 1
    assert len(violations) == 1


def test_scheduled_swap_preview_approval_atomic_apply_and_replay(r1b_db):
    setup = _setup_swap()
    preview = presensi._shift_scheduled_change_create_preview(
        setup["payload"], setup["requester"]
    )
    assert preview["status"] == "preview_ready", [
        (row["action"], row["message"], row.get("before"))
        for row in preview["preview"]["rows"]
    ]
    assert preview["preview"]["summary"] == {
        "move_count": 2,
        "candidate_count": 6,
        "would_create": 0,
        "would_update": 6,
        "unchanged": 0,
        "blocked": 0,
    }
    with pytest.raises(ValueError, match="tidak boleh menyetujui"):
        presensi._shift_scheduled_change_approve(
            preview["change_key"],
            expected_revision=1,
            expected_source_checksum=preview["preview"]["source_checksum"],
            actor=setup["requester"],
        )
    approved = presensi._shift_scheduled_change_approve(
        preview["change_key"],
        expected_revision=1,
        expected_source_checksum=preview["preview"]["source_checksum"],
        actor=setup["approver"],
    )
    assert approved["status"] == "approved"
    result = presensi._shift_scheduled_change_apply(
        preview["change_key"],
        expected_revision=approved["revision"],
        expected_source_checksum=preview["preview"]["source_checksum"],
        actor=setup["approver"],
    )
    replay = presensi._shift_scheduled_change_apply(
        preview["change_key"],
        expected_revision=approved["revision"],
        expected_source_checksum=preview["preview"]["source_checksum"],
        actor=setup["approver"],
    )
    assert len(result["membership_ids"]) == 2
    assert len(result["updated_roster_ids"]) == 6
    assert replay["idempotent_replay"] is True
    conn = presensi._db_connect()
    try:
        old_rows = conn.execute(
            "SELECT id, effective_to, status FROM shift_crew_memberships WHERE id IN (?, ?) ORDER BY id",
            (setup["membership_a"], setup["membership_b"]),
        ).fetchall()
        new_rows = conn.execute(
            "SELECT employee_id, crew_id, effective_from, status FROM shift_crew_memberships WHERE id IN (?, ?) ORDER BY employee_id",
            tuple(result["membership_ids"]),
        ).fetchall()
        roster_refs = conn.execute(
            "SELECT DISTINCT source, source_reference FROM employee_rosters WHERE employee_id IN (91300, 91301) AND roster_date BETWEEN '2026-09-03' AND '2026-09-05'",
        ).fetchall()
        event_types = [
            row["event_type"]
            for row in conn.execute(
                "SELECT event_type FROM shift_scheduled_change_events ORDER BY id"
            ).fetchall()
        ]
        plan = presensi._resolve_employee_work_plan_with_conn(
            conn, 91400, "2026-09-03", employee_id=91300
        )
    finally:
        conn.close()
    assert {(row["effective_to"], row["status"]) for row in old_rows} == {("2026-09-02", "ended")}
    assert {(row["employee_id"], row["crew_id"]) for row in new_rows} == {
        (91300, setup["crew_b"]),
        (91301, setup["crew_a"]),
    }
    assert {(row["source"], row["source_reference"]) for row in roster_refs} == {
        ("rotation_template", preview["change_key"])
    }
    assert event_types == ["PREVIEW", "APPROVE", "APPLY"]
    expected_shift = next(
        change["after"]["shift_id"]
        for change in result["changes"]
        if change["after"]["employee_id"] == 91300
        and change["after"]["roster_date"] == "2026-09-03"
    )
    assert plan["source"] == "roster"
    assert plan["shift_id"] == expected_shift
    assert all(change["before"] and change["after"] for change in result["changes"])


@pytest.mark.parametrize("blocker_kind", ["manual", "locked", "attendance"])
def test_scheduled_change_blocks_roster_exceptions(r1b_db, blocker_kind):
    setup = _setup_swap()
    conn = presensi._db_connect()
    try:
        roster = conn.execute(
            "SELECT * FROM employee_rosters WHERE employee_id = 91300 AND roster_date = '2026-09-03'"
        ).fetchone()
        if blocker_kind == "manual":
            conn.execute("UPDATE employee_rosters SET source = 'manual' WHERE id = ?", (roster["id"],))
        elif blocker_kind == "locked":
            conn.execute(
                "UPDATE employee_rosters SET locked_at = ?, published_at = ? WHERE id = ?",
                (presensi._now_ts(), presensi._now_ts(), roster["id"]),
            )
        else:
            conn.execute(
                """
                INSERT INTO attendance (
                    tenant_id, employee_id, employee_email, date, time, action,
                    work_plan_snapshot, created_at
                ) VALUES (91000, 91300, 'r1b.alice@test.local', '2026-09-03',
                          '08:00', 'check_in', ?, ?)
                """,
                (f'{{"roster_id": {roster["id"]}}}', presensi._now_ts()),
            )
        conn.commit()
    except sqlite3.IntegrityError as exc:
        pytest.fail(f"fixture blocker invalid: {exc}")
    finally:
        conn.close()
    preview = presensi._shift_scheduled_change_create_preview(
        setup["payload"], setup["requester"]
    )
    assert preview["status"] == "blocked"
    assert preview["preview"]["summary"]["blocked"] >= 1
    stored = presensi._shift_scheduled_change_get(preview["change_key"], setup["approver"])
    assert stored["status"] == "blocked"
    with pytest.raises(ValueError, match="Hanya preview tanpa blocker"):
        presensi._shift_scheduled_change_approve(
            preview["change_key"],
            expected_revision=1,
            expected_source_checksum=preview["preview"]["source_checksum"],
            actor=setup["approver"],
        )


def test_scheduled_change_apply_rolls_back_membership_when_roster_update_fails(r1b_db):
    setup = _setup_swap()
    preview = presensi._shift_scheduled_change_create_preview(setup["payload"], setup["requester"])
    approved = presensi._shift_scheduled_change_approve(
        preview["change_key"],
        expected_revision=1,
        expected_source_checksum=preview["preview"]["source_checksum"],
        actor=setup["approver"],
    )
    real_connect = presensi._db_connect

    # Force the first roster UPDATE to fail without weakening the production transaction.
    conn = real_connect()
    conn.execute(
        """
        CREATE TRIGGER fail_scheduled_roster_update
        BEFORE UPDATE OF shift_id ON employee_rosters
        WHEN NEW.source_reference LIKE 'schg-%'
        BEGIN SELECT RAISE(ABORT, 'forced scheduled change failure'); END
        """
    )
    conn.commit()
    conn.close()
    with pytest.raises(sqlite3.IntegrityError, match="forced scheduled change failure"):
        presensi._shift_scheduled_change_apply(
            preview["change_key"],
            expected_revision=approved["revision"],
            expected_source_checksum=preview["preview"]["source_checksum"],
            actor=setup["approver"],
        )
    conn = real_connect()
    try:
        old = conn.execute(
            "SELECT effective_to, status FROM shift_crew_memberships WHERE id = ?",
            (setup["membership_a"],),
        ).fetchone()
        change = conn.execute(
            "SELECT status FROM shift_scheduled_changes WHERE change_key = ?",
            (preview["change_key"],),
        ).fetchone()
        new_count = conn.execute(
            "SELECT COUNT(*) FROM shift_crew_memberships WHERE effective_from = '2026-09-03'"
        ).fetchone()[0]
    finally:
        conn.close()
    assert (old["effective_to"], old["status"]) == (None, "active")
    assert change["status"] == "approved"
    assert new_count == 0


def test_scheduled_change_routes_use_manage_schedule_and_complete_reload_flow(r1b_db):
    setup = _setup_swap()
    app = _flask_app()
    rules = {rule.endpoint: rule for rule in app.url_map.iter_rules()}
    endpoints = {
        "admin.roster_scheduled_change_preview",
        "admin.roster_scheduled_change_approve",
        "admin.roster_scheduled_change_apply",
    }
    for endpoint in endpoints:
        assert presensi._permission_for_admin_endpoint(endpoint) == "manage_schedule"
        assert presensi._admin_endpoint_menu_key(endpoint) == "rosters"
        assert rules[endpoint].methods == {"OPTIONS", "POST"}

    _enable_http_actor(user_id=91400)
    with app.test_client() as client:
        _login(client, user_id=91400)
        response = client.post(
            "/dashboard/admin/rosters/rotations/scheduled-changes/preview",
            data={
                "csrf_token": "csrf-rcr3a",
                "effective_from": "2026-09-03",
                "revision_to": "2026-09-05",
                "work_mode_policy_id": "1",
                "reason_source": "so_request",
                "reason_note": "SO meminta pertukaran regu rutin.",
                "membership_id_1": str(setup["membership_a"]),
                "target_crew_id_1": str(setup["crew_b"]),
                "membership_id_2": str(setup["membership_b"]),
                "target_crew_id_2": str(setup["crew_a"]),
            },
        )
        assert response.status_code == 302
        assert "rotation_view=scheduled_changes" in response.headers["Location"]
        change_key = response.headers["Location"].split("change_key=")[1]
        detail = client.get(response.headers["Location"])
        assert detail.status_code == 200
        assert b"Requester tidak dapat menyetujui request sendiri" in detail.data

    _enable_http_actor(user_id=91401)
    change = presensi._shift_scheduled_change_get(change_key, setup["approver"])
    with app.test_client() as client:
        _login(client, user_id=91401)
        approve = client.post(
            f"/dashboard/admin/rosters/rotations/scheduled-changes/{change_key}/approve",
            data={
                "csrf_token": "csrf-rcr3a",
                "expected_revision": str(change["revision"]),
                "source_checksum": change["source_checksum"],
            },
        )
        assert approve.status_code == 302
        approved = presensi._shift_scheduled_change_get(change_key, setup["approver"])
        apply = client.post(
            f"/dashboard/admin/rosters/rotations/scheduled-changes/{change_key}/apply",
            data={
                "csrf_token": "csrf-rcr3a",
                "expected_revision": str(approved["revision"]),
                "source_checksum": approved["source_checksum"],
            },
        )
        assert apply.status_code == 302
        reloaded = client.get(apply.headers["Location"])
        assert reloaded.status_code == 200
        assert b"Perubahan Terjadwal diterapkan" in reloaded.data
        assert b"applied" in reloaded.data


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_scheduled_change_browser_tab_is_usable_on_desktop_and_mobile(r1b_db):
    _setup_swap()
    _enable_http_actor()
    presensi._create_user(
        name="Scheduled Change Browser HR",
        email="scheduled.browser@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=91000,
        client_id=None,
        site_id=None,
        tier="enterprise",
    )
    app = _flask_app()
    port = _free_port()
    server = _ServerThread(app, port)
    server.start()
    base_url = f"http://127.0.0.1:{port}"
    failures = []
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(base_url=base_url, viewport={"width": 1440, "height": 1000})
            _login_browser_context(context, base_url, "scheduled.browser@test.local")
            page = context.new_page()
            page.on("pageerror", lambda error: failures.append(f"pageerror: {error}"))
            page.on(
                "response",
                lambda response: failures.append(f"http {response.status}: {response.url}")
                if response.url.startswith(base_url) and response.status >= 500
                else None,
            )
            page.goto(
                f"{base_url}/dashboard/admin/rosters?roster_tab=rotation&rotation_view=scheduled_changes",
                wait_until="networkidle",
            )
            assert page.locator("[data-scheduled-change-workspace]").is_visible()
            assert page.get_by_role("dialog", name="Perubahan Terjadwal", exact=True).is_visible()
            form = page.locator("[data-scheduled-change-preview]")
            assert form.locator('[name="reason_source"]').is_visible()
            assert form.locator('[name="effective_from"]').get_attribute("type") == "date"
            assert form.locator('[name="membership_id_1"] option').count() >= 3
            form.locator("[data-scheduled-change-add]").click()
            assert form.locator('[name="membership_id_3"]').is_visible()
            assert form.locator('[name="target_crew_id_3"]').is_visible()
            page.reload(wait_until="networkidle")
            assert page.locator("[data-scheduled-change-workspace]").is_visible()
            page.set_viewport_size({"width": 390, "height": 844})
            assert form.locator('[name="target_crew_id_1"]').is_visible()
            widths = page.evaluate(
                "() => ({scroll: document.body.scrollWidth, client: document.documentElement.clientWidth})"
            )
            assert widths["scroll"] <= widths["client"] + 2
            context.close()
            browser.close()
    finally:
        server.stop()
    assert failures == []
