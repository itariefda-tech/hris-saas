from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from tests.test_attendance_calculation_stage5 import (
    _seed_stage5_attendance_events,
    _seed_stage5_base,
)


def _break_actor() -> presensi.User:
    return presensi.User(
        id=59920,
        email="break.admin@test.local",
        role="hr_superadmin",
        name="Break Admin",
        tier="enterprise",
        tenant_id=50100,
    )


def _prepare_break_db(tmp_path, monkeypatch) -> presensi.User:
    db_path = tmp_path / "break_management.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    actor = _break_actor()
    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tenant_id, tier, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                actor.id,
                actor.email,
                actor.name,
                actor.role,
                "hash",
                1,
                actor.tenant_id,
                actor.tier,
                presensi._now_ts(),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return actor


def test_break_management_page_and_api_crud(tmp_path, monkeypatch):
    actor = _prepare_break_db(tmp_path, monkeypatch)
    monkeypatch.setattr(presensi, "_current_user", lambda: actor)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    headers = {"X-CSRF-Token": "csrf-test"}
    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {"id": actor.id, "role": actor.role, "email": actor.email}
            session["csrf_token"] = "csrf-test"

        page_response = client.get("/dashboard/admin/policies?tab=policies&policy_child_tab=break-management")
        create_response = client.post(
            "/api/break-schedules",
            json={
                "name": "Site Lunch Break",
                "scope_type": "SITE",
                "site_id": 50300,
                "shift_id": 50600,
                "break_type": "fixed",
                "break_minutes": 45,
                "break_paid": 0,
                "break_start": "12:00",
                "break_end": "12:45",
                "break_min_minutes": 0,
                "break_max_minutes": None,
                "status": "active",
                "effective_from": "2026-07-01",
            },
            headers=headers,
        )
        tenant_scope_response = client.post(
            "/api/break-schedules",
            json={
                "name": "Tenant Break Should Not Be Public",
                "scope_type": "TENANT",
                "break_type": "fixed",
                "break_minutes": 30,
                "status": "active",
                "effective_from": "2026-07-01",
            },
            headers=headers,
        )
        created = create_response.get_json()["data"]
        list_response = client.get("/api/break-schedules")
        update_response = client.put(
            f"/api/break-schedules/{created['id']}",
            json={**created, "name": "Updated Lunch Break", "break_minutes": 30},
            headers=headers,
        )
        archive_response = client.post(f"/api/break-schedules/{created['id']}/archive", json={}, headers=headers)
        archived = archive_response.get_json()["data"]

    assert page_response.status_code == 200
    page_html = page_response.get_data(as_text=True)
    assert "Break Management" in page_html
    assert 'data-break-form' in page_html
    assert 'data-break-root class="break-management-workspace"' in page_html
    assert "data-break-refresh" not in page_html
    assert 'class="card-header-actions break-list-header"' in page_html
    assert 'class="input break-status-filter"' in page_html
    assert 'class="muted small break-form-status" data-break-status' in page_html
    assert ".break-management-workspace [data-break-form] .actions{\n  grid-column:1 / -1;\n  width:100%;\n  flex-wrap:nowrap;\n}" in (Path(__file__).resolve().parents[1] / "static/css/dashboard.css").read_text(encoding="utf-8")
    assert ".break-form-status{\n  margin-left:auto;\n  text-align:right;\n  white-space:nowrap;\n}" in (Path(__file__).resolve().parents[1] / "static/css/dashboard.css").read_text(encoding="utf-8")
    assert "querySelector('[data-break-refresh]')" not in page_html
    assert 'policy_child_tab=break-management' in page_html
    assert 'value="TENANT"' not in page_html
    assert "Tenant scope" not in page_html
    assert create_response.status_code == 201
    assert tenant_scope_response.status_code == 400
    assert created["scope_type"] == "SITE"
    assert created["break_minutes"] == 45
    assert list_response.status_code == 200
    assert list_response.get_json()["total"] == 1
    assert update_response.status_code == 200
    assert update_response.get_json()["data"]["break_minutes"] == 30
    assert archive_response.status_code == 200
    assert archived["status"] == "archived"


def test_break_schedule_overrides_policy_and_policy_remains_fallback(tmp_path, monkeypatch):
    actor = _prepare_break_db(tmp_path, monkeypatch)
    conn = presensi._db_connect()
    try:
        presensi._ensure_attendance_rule_schema(conn)
        conn.execute(
            """
            INSERT INTO employee_capability_attendance_rules (
                tenant_id, scope_type, site_id, shift_id, effective_from,
                break_type, break_minutes, break_paid, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (50100, "SITE", 50300, 50600, "2026-07-01", "fixed", 60, 0, presensi._now_ts()),
        )
        fallback_plan = presensi._resolve_employee_work_plan_context_with_conn(
            conn,
            employee_id=50500,
            date_key="2026-07-18",
        )
        conn.commit()
    finally:
        conn.close()

    assert fallback_plan["contract"]["break_policy"]["source"] == "attendance_policy"
    assert fallback_plan["contract"]["break_policy"]["break_minutes"] == 60

    presensi._create_break_schedule(
        {
            "name": "Optional Site Lunch Break",
            "scope_type": "SITE",
            "site_id": 50300,
            "shift_id": 50600,
            "break_type": "fixed",
            "break_minutes": 30,
            "break_paid": 0,
            "status": "active",
            "effective_from": "2026-07-01",
        },
        actor,
    )
    conn = presensi._db_connect()
    try:
        _seed_stage5_attendance_events(conn)
        conn.commit()
    finally:
        conn.close()
    override = presensi._canonical_attendance_calculation_run(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-18",
    )
    override_day = override["days"][0]

    assert override_day["break_minutes"] == 30
    assert override_day["net_work_minutes"] == override_day["gross_work_minutes"] - 30
    assert override_day["work_plan_snapshot"]["break_policy"]["source"] == "break_schedule"
    assert override_day["work_plan_snapshot"]["break_policy"]["fallback_used"] is False
