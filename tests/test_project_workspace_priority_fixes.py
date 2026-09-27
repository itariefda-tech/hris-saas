"""Regression evidence for Project Workspace audit F01/F02/F03. Synthetic DB only."""
import re
import sqlite3
from types import SimpleNamespace

import pytest

import app as presensi
from project_workspace import queries
from tests.test_project_workspace import project_workspace_db, _login


@pytest.mark.parametrize("permissions", [
    {"manage_assignments": True},
    {"view_reports": True},
])
def test_overview_and_reports_do_not_read_denied_domains(project_workspace_db, monkeypatch, permissions):
    monkeypatch.setattr(presensi, "_effective_permissions_for", lambda _user: permissions)
    def denied_projection(*args, **kwargs):
        pytest.fail("Denied Attendance/Work Time projection was invoked")
    monkeypatch.setattr(queries, "attendance_projection", denied_projection)
    monkeypatch.setattr(queries, "work_time_projection", denied_projection)
    application = presensi.create_app()
    application.config.update(TESTING=True)
    with application.test_client() as client:
        _login(client)
        for suffix in ("", "/reports"):
            response = client.get("/dashboard/admin/projects/901" + suffix)
            if suffix and not permissions.get("view_reports"):
                assert response.status_code == 403
                continue
            assert response.status_code == 200
            content = response.get_data(as_text=True).split('<main class="content">', 1)[1]
            content = re.sub(r"<style\b[^>]*>[\s\S]*?</style>", "", content)
            for denied in ("Live Activity Feed", "Tren Kehadiran", "Attendance Events",
                           "Work Time status", "Total Lembur", "Export Attendance CSV"):
                assert denied not in content
            if not permissions.get("manage_assignments"):
                assert "Project Employee" not in content
        assert client.get("/dashboard/admin/projects/901/attendance").status_code == 403
        assert client.get("/dashboard/admin/projects/901/reports/attendance.csv").status_code == 403


def test_overview_queries_follow_domain_permissions(project_workspace_db):
    conn = presensi._db_connect()
    statements = []
    conn.set_trace_callback(statements.append)
    result = queries.overview_projection(
        SimpleNamespace(tenant_id=901, site_id=901, allowed_modules=("workforce",),
                        site_name="Synthetic", client_id=901),
        [], conn=conn, on_date="2026-09-07",
    )
    conn.close()
    assert result["recent_activities"] == []
    assert result["attendance_trend"] == []
    sql = "\n".join(statements).lower()
    for table in ("attendance_events", "attendance_calculations", "leave_requests", "overtime_requests", "employee_rosters"):
        assert table not in sql


def _client():
    application = presensi.create_app()
    application.config.update(TESTING=True)
    client = application.test_client()
    _login(client)
    with client.session_transaction() as session:
        session["csrf_token"] = "project-priority-test"
    return client


HEADERS = {"X-CSRF-Token": "project-priority-test"}


@pytest.mark.parametrize("kind", ["holidays", "break-schedules"])
def test_project_rules_scope_crud_and_global_compatibility(project_workspace_db, kind):
    with sqlite3.connect(project_workspace_db) as conn:
        conn.execute("INSERT INTO sites (id, tenant_id, client_id, name, is_active) VALUES (904, 901, 901, 'Sibling Project', 1)")
    client = _client()
    base = "/api/" + kind
    scoped = "/api/projects/901/" + kind
    data = dict(name="Synthetic scoped rule", scope_type="SITE", site_id=901,
                client_id=901, tenant_id=901, status="active", effective_from="2026-09-01")
    if kind == "holidays":
        data.update(holiday_date="2026-09-28", holiday_type="site", pay_status="paid")
    else:
        data.update(break_type="fixed", break_minutes=60, break_paid=0)
    own = client.post(scoped, json=data, headers=HEADERS)
    assert own.status_code == 201, own.data
    own_id = own.json["data"]["id"]
    assert client.patch(f"{scoped}/{own_id}", json={"name": "Missing CSRF"}).status_code == 403
    assert client.get(f"{scoped}/{own_id}").json["data"]["name"] == data["name"]
    sibling = client.post(base, json={**data, "site_id": 904}, headers=HEADERS)
    assert sibling.status_code == 201, sibling.data
    sibling_id = sibling.json["data"]["id"]
    # Tenant/Client-wide records stay global; they must never become editable Project records.
    broad = {**data, "site_id": None, "client_id": None if kind == "holidays" else 901,
             "scope_type": "TENANT" if kind == "holidays" else "CLIENT"}
    inherited = client.post(base, json=broad, headers=HEADERS)
    assert inherited.status_code == 201, inherited.data
    inherited_id = inherited.json["data"]["id"]
    listed = client.get(scoped + "?limit=1")
    assert listed.status_code == 200
    assert [row["id"] for row in listed.json["data"]] == [own_id]  # Scope BEFORE limit.
    assert client.get(scoped + "?site_id=904").status_code == 403
    for key, value in (("site_id", 904), ("site_id", None), ("tenant_id", 902),
                       ("client_id", 902), ("scope_type", broad["scope_type"])):
        assert client.post(scoped, json={**data, key: value}, headers=HEADERS).status_code == 403
        assert client.patch(f"{scoped}/{own_id}", json={key: value}, headers=HEADERS).status_code == 403
    for foreign_id in (sibling_id, inherited_id):
        assert client.get(f"{scoped}/{foreign_id}").status_code == 403
        assert client.patch(f"{scoped}/{foreign_id}", json={"name": "Forbidden"}, headers=HEADERS).status_code == 403
        assert client.post(f"{scoped}/{foreign_id}/archive", json={}, headers=HEADERS).status_code == 403
        assert client.delete(f"{scoped}/{foreign_id}/archive", json={}, headers=HEADERS).status_code == 403
        assert client.get(f"{base}/{foreign_id}").json["data"]["status"] == "active"
    updated = client.patch(f"{scoped}/{own_id}", json={"name": "Updated scoped rule"}, headers=HEADERS)
    assert updated.status_code == 200, updated.data
    assert client.get(f"{scoped}/{own_id}").json["data"]["name"] == "Updated scoped rule"
    assert client.post(f"{scoped}/{own_id}/archive", json={}, headers=HEADERS).status_code == 200
    assert client.get(scoped).json["data"] == []
    assert client.get(scoped + "?status=archived").json["data"][0]["id"] == own_id
    assert client.get("/api/projects/902/" + kind).status_code == 404
    # Global workflow is deliberately independent and remains authorized.
    assert client.patch(f"{base}/{sibling_id}", json={"name": "Global edit"}, headers=HEADERS).status_code == 200
    assert client.get(f"{base}/{sibling_id}").json["data"]["name"] == "Global edit"
    # PUT (the real form method) is guarded as well as PATCH.
    assert client.put(f"{scoped}/{sibling_id}", json=data, headers=HEADERS).status_code == 403
    if kind == "break-schedules":
        assert client.post(scoped, json={**data, "shift_id": 999999}, headers=HEADERS).status_code == 403
        assert client.post(scoped, json={**data, "scope_type": "EMPLOYEE", "employee_id": 999999}, headers=HEADERS).status_code == 400
        employee_rule = client.post(scoped, json={**data, "scope_type": "EMPLOYEE", "employee_id": 901, "shift_id": 901}, headers=HEADERS)
        assert employee_rule.status_code == 201, employee_rule.data
        assert employee_rule.json["data"]["site_id"] == 901
        employee_rule_id = employee_rule.json["data"]["id"]
        assert client.delete(f"{scoped}/{employee_rule_id}/archive", json={}, headers=HEADERS).status_code == 200


@pytest.mark.parametrize("kind,route", [("break", "break-time"), ("holiday", "holiday")])
def test_project_rule_form_has_locked_scope(project_workspace_db, kind, route):
    client = _client()
    response = client.get("/dashboard/admin/projects/901/scheduling/" + route)
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    panel = html.split(f"<div data-{kind}-root", 1)[1].split("</script>", 1)[0]
    assert 'data-project-site-id="901"' in panel
    assert 'value="TENANT"' not in panel
    assert 'value="CLIENT"' not in panel
    assert 'value="902" data-client-id' not in panel
    assert "/api/projects/${projectSiteId}/" in panel
    assert "if (projectSiteId)" in panel


def _readiness(conn):
    return queries.payroll_readiness_projection(
        conn, tenant_id=901, site_id=901, period="2026-09",
        period_start="2026-09-01", period_end="2026-09-30",
    )


@pytest.mark.parametrize("mutation,missing", [
    ("UPDATE timesheets SET employee_id=999 WHERE id=901", "missing_timesheet_employee_ids"),
    ("UPDATE overtime_period_locks SET employee_id=999 WHERE id=901", "missing_overtime_employee_ids"),
    ("UPDATE overtime_period_locks SET period_end='2026-09-29' WHERE id=901", "missing_overtime_employee_ids"),
    ("UPDATE overtime_period_locks SET locked_at=NULL WHERE id=901", "missing_overtime_employee_ids"),
    ("UPDATE employee_rosters SET employee_id=999 WHERE id=901", "missing_roster_employee_ids"),
    ("UPDATE attendance_calculations SET employee_id=999", "missing_attendance_employee_ids"),
    ("UPDATE timesheets SET is_active=0 WHERE id=901", "missing_timesheet_employee_ids"),
])
def test_payroll_counts_cannot_substitute_employee_coverage(project_workspace_db, mutation, missing):
    conn = presensi._db_connect()
    assert _readiness(conn)["ready"] is True
    conn.execute(mutation)
    result = _readiness(conn)
    assert result["ready"] is False
    assert result["status"] == "BLOCKED"
    assert 901 in result["employee_coverage"][missing]
    conn.rollback()
    conn.close()


def test_payroll_historical_ended_assignment_keeps_employee_in_cohort(project_workspace_db):
    conn = presensi._db_connect()
    conn.execute("UPDATE assignments SET status='ENDED', end_date='2026-09-30' WHERE id=901")
    result = _readiness(conn)
    assert result["ready"] is True
    assert result["employee_coverage"]["expected_employee_ids"] == [901]
    conn.execute("UPDATE timesheets SET status='draft', locked_at=NULL WHERE id=901")
    result = _readiness(conn)
    assert result["ready"] is False
    assert result["employee_coverage"]["missing_timesheet_employee_ids"] == [901]
    conn.close()


def _clone(conn, table, source_id, **changes):
    row = dict(conn.execute(f"SELECT * FROM {table} WHERE id=?", (source_id,)).fetchone())
    row.update(changes)
    columns = ", ".join(row)
    conn.execute(f"INSERT INTO {table} ({columns}) VALUES ({', '.join('?' for _ in row)})", tuple(row.values()))


def test_payroll_equal_counts_do_not_hide_missing_employee_or_duplicate_sheets(project_workspace_db):
    conn = presensi._db_connect()
    _clone(conn, "employees", 901, id=904, nik="PW-904", employee_number="PW-904",
           email="second.employee@example.test", no_hp="0800000904",
           name="Second Employee", full_name="Second Employee")
    _clone(conn, "assignments", 901, id=904, employee_id=904, status="ENDED", end_date="2026-09-30")
    _clone(conn, "timesheets", 901, id=904, timesheet_key="duplicate-project-sheet")
    _clone(conn, "overtime_period_locks", 901, id=904, timesheet_id=904)
    result = _readiness(conn)
    assert result["counts"]["active_workforce"] == result["counts"]["approved_locked_timesheets"] == 2
    assert result["ready"] is False
    assert result["employee_coverage"]["missing_timesheet_employee_ids"] == [901, 904]
    assert result["employee_coverage"]["missing_roster_employee_ids"] == [904]
    work_time = queries.work_time_projection(conn, tenant_id=901, site_id=901,
                                            period_start="2026-09-01", period_end="2026-09-30")
    assert work_time["status"] == "NEEDS_ATTENTION"
    conn.close()


def test_payroll_duplicate_overtime_lock_is_not_ready(project_workspace_db):
    conn = presensi._db_connect()
    _clone(conn, "overtime_period_locks", 901, id=904, lock_version=5)
    result = _readiness(conn)
    assert result["ready"] is False
    assert result["employee_coverage"]["missing_overtime_employee_ids"] == [901]
    conn.close()


def test_payroll_missing_overtime_lock_version_still_fails_closed(project_workspace_db):
    conn = presensi._db_connect()
    assert _readiness(conn)["ready"] is True
    conn.execute("UPDATE overtime_period_locks SET lock_version=0 WHERE id=901")
    result = _readiness(conn)
    assert result["ready"] is False
    assert result["employee_coverage"]["missing_overtime_employee_ids"] == [901]
    conn.close()


def test_project_rule_api_requires_scheduling_permission(project_workspace_db, monkeypatch):
    monkeypatch.setattr(presensi, "_effective_permissions_for", lambda _user: {"view_attendance": True})
    client = _client()
    for kind in ("holidays", "break-schedules"):
        assert client.get("/api/projects/901/" + kind).status_code == 403
        assert client.post("/api/projects/901/" + kind, json={}, headers=HEADERS).status_code == 403
