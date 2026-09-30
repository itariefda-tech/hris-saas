from __future__ import annotations

from pathlib import Path
import sys
from threading import Thread

import pytest
from werkzeug.serving import make_server

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from tests.test_leave_policy_toggle import _prepare_leave_db


def test_manual_approval_project_filter_scopes_attendance_and_leave(tmp_path, monkeypatch):
    actor, _employee = _prepare_leave_db(tmp_path, monkeypatch)
    monkeypatch.setattr(presensi, "_current_user", lambda: actor)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    conn = presensi._db_connect()
    try:
        conn.execute(
            "INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at) "
            "VALUES (50301, 50100, 50200, 'Other Project', 'Asia/Jakarta', 1, CURRENT_TIMESTAMP)"
        )
        conn.execute(
            "INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at) "
            "VALUES (50302, 99999, 50200, 'Foreign Project', 'Asia/Jakarta', 1, CURRENT_TIMESTAMP)"
        )
        conn.execute(
            "INSERT INTO manual_attendance_requests "
            "(employee_id, employee_email, employee_name, date, time, action, reason, "
            "status, created_by_user_id, created_by_email, created_by_role, created_at) "
            "VALUES (50500, 'stage5@test.local', 'Stage5 Worker', '2026-07-18', '08:00', "
            "'checkin', 'Manual test', 'PENDING', 50400, 'stage5@test.local', 'employee', CURRENT_TIMESTAMP)"
        )
        conn.execute(
            "INSERT INTO leave_requests "
            "(employee_id, employee_user_id, assignment_id, employee_email, client_id, site_id, "
            "leave_type, date_from, date_to, reason, status, created_at) "
            "VALUES (50500, 50400, 50700, 'stage5@test.local', 50200, 50300, "
            "'sick', '2026-07-19', '2026-07-19', 'Sick test', 'pending', CURRENT_TIMESTAMP)"
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {"id": actor.id, "email": actor.email, "role": actor.role}

        initial = client.get("/dashboard/admin/approvals")
        selected = client.get("/dashboard/admin/approvals?site_id=50300")
        attendance = client.get("/api/attendance/pending?site_id=50300")
        leave = client.get("/api/leave/pending?site_id=50300")
        other_attendance = client.get("/api/attendance/pending?site_id=50301")
        other_leave = client.get("/api/leave/pending?site_id=50301")
        foreign_attendance = client.get("/api/attendance/pending?site_id=50302")
        foreign_leave = client.get("/api/leave/pending?site_id=50302")
        invalid_attendance = client.get("/api/attendance/pending?site_id=invalid")
        invalid_leave = client.get("/api/leave/pending?site_id=invalid")

    assert initial.status_code == selected.status_code == 200
    assert 'id="manual-approval-project-filter" name="site_id" aria-label="Pilih Project"' in initial.get_data(as_text=True)
    assert "Pilih Project untuk melihat Manual Approval Attendance." in initial.get_data(as_text=True)
    assert 'id="attendanceRows"' not in initial.get_data(as_text=True)
    assert '<option value="50300" selected>' in selected.get_data(as_text=True)
    assert 'id="attendanceRows"' in selected.get_data(as_text=True)
    assert [row["employee_email"] for row in attendance.get_json()["data"]] == ["stage5@test.local"]
    assert [row["employee_email"] for row in leave.get_json()["data"]] == ["stage5@test.local"]
    assert other_attendance.get_json()["data"] == []
    assert other_leave.get_json()["data"] == []
    assert foreign_attendance.status_code == foreign_leave.status_code == 400
    assert invalid_attendance.status_code == invalid_leave.status_code == 400


def test_manual_approval_project_selector_submits_in_browser(tmp_path, monkeypatch):
    actor, _employee = _prepare_leave_db(tmp_path, monkeypatch)
    monkeypatch.setattr(presensi, "_current_user", lambda: actor)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    conn = presensi._db_connect()
    try:
        conn.execute(
            "INSERT INTO manual_attendance_requests "
            "(employee_id, employee_email, employee_name, date, time, action, reason, "
            "status, created_by_user_id, created_by_email, created_by_role, created_at) "
            "VALUES (50500, 'stage5@test.local', 'Stage5 Worker', '2026-07-18', '08:00', "
            "'checkin', 'Browser project filter proof', 'PENDING', 50400, 'stage5@test.local', 'employee', CURRENT_TIMESTAMP)"
        )
        conn.commit()
    finally:
        conn.close()
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        pytest.skip("Playwright is unavailable")

    edge = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
    if not edge.exists():
        pytest.skip("Edge is unavailable")
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as test_client:
        with test_client.session_transaction() as session:
            session["user"] = {"id": actor.id, "email": actor.email, "role": actor.role}
        session_cookie = test_client.get_cookie("session")
    server = make_server("127.0.0.1", 0, flask_app)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=str(edge), headless=True)
            try:
                context = browser.new_context()
                context.add_cookies([{"name": "session", "value": session_cookie.value, "url": f"http://127.0.0.1:{server.server_port}"}])
                page = context.new_page()
                page.goto(f"http://127.0.0.1:{server.server_port}/dashboard/admin/approvals")
                page.locator("#manual-approval-project-filter").select_option("50300")
                page.wait_for_url("**/dashboard/admin/approvals?tab=attendance&site_id=50300")
                assert page.locator("#manual-approval-project-filter").input_value() == "50300"
                assert page.locator("#attendanceRows").count() == 1
                page.locator("#attendanceRows").get_by_text("Browser project filter proof").wait_for()
            finally:
                browser.close()
    finally:
        server.shutdown()
        thread.join(timeout=5)


def test_attendance_tabs_default_to_visible_head_office(tmp_path, monkeypatch):
    actor, _employee = _prepare_leave_db(tmp_path, monkeypatch)
    monkeypatch.setattr(presensi, "_current_user", lambda: actor)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    conn = presensi._db_connect()
    try:
        conn.execute("UPDATE sites SET name = 'Head Office' WHERE id = 50300")
        conn.commit()
    finally:
        conn.close()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {"id": actor.id, "email": actor.email, "role": actor.role}
        live = client.get("/dashboard/admin/attendance")
        manual = client.get("/dashboard/admin/approvals")
        cleared = client.get("/dashboard/admin/approvals?site_id=")
    assert live.status_code == manual.status_code == cleared.status_code == 200
    assert '<option value="50300" selected>Head Office</option>' in live.get_data(as_text=True)
    assert '<option value="50300" selected>Head Office</option>' in manual.get_data(as_text=True)
    assert 'id="attendanceRows"' in manual.get_data(as_text=True)
    assert 'id="attendanceRows"' not in cleared.get_data(as_text=True)
