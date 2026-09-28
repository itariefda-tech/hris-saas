"""Contract probes: run with both switch values to identify pre-existing cutover gaps."""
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
        # The method offered by the stale UI is correctly blocked by the shared backend.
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
        conn.execute("UPDATE attendance_policies SET guard_tour_enabled=1, patrol_ops_enabled=1 WHERE tenant_id=50100")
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
