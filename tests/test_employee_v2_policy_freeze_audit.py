"""Employee cutover contracts, independent of the temporary legacy write switch."""
import shutil

import pytest

import app as presensi
from tests.test_employee_capability_phase3 import _authenticated_client
from tests.test_employee_capability_full_migration import _seed_legacy_values_and_attendance


@pytest.fixture(params=["0", "1"], ids=["frozen", "writes-enabled"])
def migrated_employee(request, tmp_path, monkeypatch):
    actor, employee, current_user, client = _authenticated_client(tmp_path, monkeypatch)
    _seed_legacy_values_and_attendance(actor)
    presensi._set_global_addons([
        presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE,
        presensi.ADDON_PATROL, presensi.ADDON_PATROL_OPS,
    ])
    backup = tmp_path / "before-cutover.db"
    shutil.copy2(presensi.DB_PATH, backup)
    preflight = presensi._employee_capability_migration_preflight(tenant_id=actor.tenant_id)
    assert preflight["ready"]
    presensi._employee_capability_migration_apply(
        tenant_id=actor.tenant_id, expected_checksum=preflight["source_checksum"],
        backup_path=str(backup),
    )
    presensi._write_employee_capability_setting(
        tenant_id=actor.tenant_id, scope_type="SITE", client_id=None,
        site_id=50300, position_id=None, employee_id=None,
        effective_from="2026-01-01", effective_to=None, status="active",
        capabilities={
            "attendance.gps": True, "attendance.qr": False,
            "attendance.selfie": False, "leave.request": True,
            "leave.annual": True, "patrol.guard_tour": True, "patrol.ops": True,
        }, actor=actor,
    )
    monkeypatch.setenv("LEGACY_EMPLOYEE_POLICY_WRITES_ENABLED", request.param)
    current_user["user"] = employee
    with client.session_transaction() as session:
        session["user"] = {"id": employee.id, "role": employee.role, "email": employee.email}
        session["csrf_token"] = "csrf-test"
    return client, employee


def test_v2_leave_choices_follow_capability_after_cutover(migrated_employee):
    client, employee = migrated_employee
    caps = client.get("/api/employee/capabilities").get_json()["data"]
    assert caps["cutover_active"] is True
    assert caps["capabilities"]["leave.annual"]["enabled"] is True
    submitted = client.post(
        "/api/leave/request", json={
            "request_action": "draft", "permission_type": "annual",
            "date_from": presensi._today_key(), "date_to": presensi._today_key(),
            "reason": "Disposable cutover contract probe",
        }, headers={"X-CSRF-Token": "csrf-test"},
    )
    assert submitted.status_code == 200, submitted.get_json()
    payload = presensi._employee_dashboard_v2_permission_payload(employee)
    choices = {option["value"] for option in payload["type_options"]}
    page = client.get("/dashboard/pegawai-enterprise/attendance/permission")
    assert page.status_code == 200
    assert "annual" in choices, f"Backend accepts annual but V2 offers {sorted(choices)}"
    assert b'name="permission_type" value="annual"' in page.data


def test_v2_attendance_method_matches_effective_capability(migrated_employee):
    client, _employee = migrated_employee
    data = client.get("/api/employee/dashboard-v2").get_json()["data"]
    caps = data["capabilities"]["employee_capabilities"]
    assert caps["attendance.gps"]["enabled"] is True
    assert caps["attendance.qr"]["enabled"] is False
    method = data["attendance"]["method_config"]
    assert method["policy"]["allow_gps"] == 1, method
    assert method["policy"]["allow_qr"] == 0, method
    assert method["policy"]["require_selfie"] == 0, method


def test_v2_visible_guard_tour_opens_full_and_partial_pages(migrated_employee):
    client, _employee = migrated_employee
    data = client.get("/api/employee/dashboard-v2").get_json()["data"]
    assert data["capabilities"]["guard_tour"] is True
    assert "guard_mission" in {item["key"] for item in data["facilities"]}
    partial = client.get("/api/employee/dashboard-v2/partial/guardtur")
    page = client.get("/dashboard/pegawai-enterprise/guardtur")
    assert (partial.status_code, page.status_code) == (200, 200), {
        "partial": partial.status_code, "full": page.status_code,
        "redirect": page.headers.get("Location"),
    }


def test_freeze_switch_keeps_employee_projection_and_qr_rejection(migrated_employee, monkeypatch):
    client, _employee = migrated_employee
    snapshots = []
    for enabled in ("1", "0"):
        monkeypatch.setenv("LEGACY_EMPLOYEE_POLICY_WRITES_ENABLED", enabled)
        response = client.get("/api/employee/dashboard-v2")
        assert response.status_code == 200
        data = response.get_json()["data"]
        snapshots.append({
            "capabilities": data["capabilities"], "facilities": data["facilities"],
            "nav": data["nav"], "method": data["attendance"]["method_config"],
        })
        # Direct calls cannot select a method disabled in the canonical builder.
        readiness = client.get("/api/attendance/readiness?action=checkin&method=qr")
        assert readiness.status_code == 409
        blockers = readiness.get_json()["data"]["blockers"]
        assert any(item.get("code") == "CAPABILITY_DISABLED" and
                   item.get("capability_key") == "attendance.qr" for item in blockers), blockers
    assert snapshots[0] == snapshots[1]


def test_v2_disabled_guard_tour_denies_direct_entry(migrated_employee):
    client, _employee = migrated_employee
    conn = presensi._db_connect()
    try:
        conn.execute("UPDATE employee_capability_attendance_rules SET guard_tour_enabled=1, patrol_ops_enabled=1 WHERE tenant_id=50100")
        conn.execute("UPDATE employee_capability_values SET enabled=0 WHERE capability_key IN ('patrol.guard_tour','patrol.ops')")
        conn.commit()
    finally:
        conn.close()
    data = client.get("/api/employee/dashboard-v2").get_json()["data"]
    assert data["capabilities"]["guard_tour"] is False
    assert data["capabilities"]["patrol_ops"] is False
    statuses = {
        key: (
            client.get(f"/api/employee/dashboard-v2/partial/{key}").status_code,
            client.get(f"/dashboard/pegawai-enterprise/{key}").status_code,
        ) for key in ("guardtur", "emergency")
    }
    assert statuses == {"guardtur": (404, 302), "emergency": (404, 302)}, statuses
    for method, url, key in (
        ("get", "/api/patrol/status", "patrol.guard_tour"),
        ("post", "/api/patrol/start", "patrol.guard_tour"),
        ("post", "/api/patrol/scan", "patrol.guard_tour"),
        ("post", "/api/employee/guard_tour/setup/request", "patrol.guard_tour"),
        ("get", "/api/patrol/ops/timeline", "patrol.ops"),
        ("post", "/api/patrol/ops/create", "patrol.ops"),
    ):
        kwargs = {"json": {}} if method == "post" else {}
        response = getattr(client, method)(url, headers={"X-CSRF-Token": "csrf-test"}, **kwargs)
        assert response.status_code == 409, (url, response.get_json())
        assert response.get_json()["capability_key"] == key


def test_migrated_leave_resolver_does_not_read_legacy_table(migrated_employee, monkeypatch):
    _client, employee = migrated_employee
    statements = []
    connect = presensi._db_connect

    def traced_connect():
        conn = connect()
        conn.set_trace_callback(statements.append)
        return conn

    monkeypatch.setattr(presensi, "_db_connect", traced_connect)
    policy = presensi._resolve_leave_policy_for_user(employee)
    assert policy["annual_enabled"] == 1
    assert policy["capability_authority"] == "employee_capability"
    assert not any("FROM LEAVE_POLICIES" in sql.upper() for sql in statements)
    assert not any("FROM EMPLOYEE_CAPABILITY_LEAVE_RULES" in sql.upper() for sql in statements)


def test_cutover_permanently_retires_old_authoring(tmp_path, monkeypatch):
    actor, _employee, _current, client = _authenticated_client(tmp_path, monkeypatch)
    policy_id, leave_id = _seed_legacy_values_and_attendance(actor)
    backup = tmp_path / "before-retirement.db"
    shutil.copy2(presensi.DB_PATH, backup)
    preflight = presensi._employee_capability_migration_preflight(tenant_id=actor.tenant_id)
    presensi._employee_capability_migration_apply(
        tenant_id=actor.tenant_id, expected_checksum=preflight["source_checksum"], backup_path=str(backup),
    )
    monkeypatch.setenv("LEGACY_EMPLOYEE_POLICY_WRITES_ENABLED", "1")
    for url in (
        "/dashboard/admin/policies/create",
        f"/dashboard/admin/policies/{policy_id}/update",
        f"/dashboard/admin/policies/{policy_id}/end",
        f"/dashboard/admin/policies/{policy_id}/delete",
        "/dashboard/admin/policies/leave-policy/save",
    ):
        response = client.post(url, data={"policy_id": leave_id, "csrf_token": "csrf-test"})
        assert response.status_code == 409
        assert response.get_json()["code"] == "LEGACY_EMPLOYEE_POLICY_RETIRED"
    _current["user"] = presensi.User(
        id=actor.id, email=actor.email, name=actor.name, role="client_admin",
        tenant_id=actor.tenant_id, tier="enterprise", client_id=50200, site_id=50300,
    )
    for url in ("/client/policies/create", f"/client/policies/{policy_id}/update", f"/client/policies/{policy_id}/end"):
        response = client.post(url, data={"csrf_token": "csrf-test"})
        assert response.status_code == 409
        assert response.get_json()["code"] == "LEGACY_EMPLOYEE_POLICY_RETIRED"


def test_new_auto_checkout_snapshot_uses_capability_and_preserves_old_event(tmp_path, monkeypatch):
    from tests.test_attendance_auto_checkout import _prepare_auto_checkout_db

    event_id, original = _prepare_auto_checkout_db(tmp_path, monkeypatch, enabled=False)
    backup = tmp_path / "before-auto-checkout-cutover.db"
    shutil.copy2(presensi.DB_PATH, backup)
    preflight = presensi._employee_capability_migration_preflight(tenant_id=50100)
    assert preflight["ready"], preflight
    presensi._employee_capability_migration_apply(
        tenant_id=50100, expected_checksum=preflight["source_checksum"], backup_path=str(backup),
    )
    conn = presensi._db_connect()
    try:
        old_event = dict(conn.execute("SELECT * FROM attendance_events WHERE id=?", (event_id,)).fetchone())
        conn.execute("UPDATE employee_capability_values SET enabled=1 WHERE capability_key='attendance.auto_checkout'")
        conn.commit()
        current = presensi._resolve_attendance_context_with_conn(conn, employee_id=50500, work_date="2026-07-18")
        assert presensi._work_plan_contract(current["work_plan"])["auto_checkout"] is True
        assert presensi._work_plan_contract(original["work_plan"])["auto_checkout"] is False
        assert dict(conn.execute("SELECT * FROM attendance_events WHERE id=?", (event_id,)).fetchone()) == old_event
    finally:
        conn.close()
