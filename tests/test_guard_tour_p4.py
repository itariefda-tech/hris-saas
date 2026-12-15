from __future__ import annotations

import sqlite3
import uuid

import app as presensi
from tests.test_guard_tour_p2 import _enable_patrol_addons, _web_login_session
from tests.test_mobile_api_attendance import _login_mobile, mobile_attendance_fixture  # noqa: F401
from tests.test_mobile_guard_tour_p1 import _set_guard_tour_cap


def test_tight_checkpoint_radius_clamp_and_high_precision_gps_accuracy(
    mobile_attendance_fixture, monkeypatch
):
    _enable_patrol_addons(monkeypatch)
    _set_guard_tour_cap(True)
    site_id = mobile_attendance_fixture["site_id"]
    conn = sqlite3.connect(presensi.DB_PATH)
    conn.execute(
        """
        INSERT INTO users (id, name, email, password_hash, role, tier, client_id, site_id, tenant_id, is_active)
        VALUES (9741, 'Admin P4', 'admin.p4@test.local', 'x', 'hr_superadmin', 'enterprise', 9601, ?, 9501, 1)
        """,
        (site_id,),
    )
    conn.commit()
    conn.close()

    client = mobile_attendance_fixture["app"].test_client()
    _web_login_session(client, user_id=9741, email="admin.p4@test.local", role="hr_superadmin", site_id=site_id)

    # Default radius is 15m, and oversized radius (e.g. 120m) is clamped to 50m max
    create_route = client.post(
        "/api/admin/guard_tour/setup/route",
        headers={"X-CSRF-Token": "csrf-p2-9741"},
        json={
            "site_id": site_id,
            "route_mode": "new",
            "route_name": "Rute Presisi P4",
            "scan_mode": "nfc",
            "require_gps": True,
            "require_selfie": False,
            "latitude": "-6.175392",
            "longitude": "106.827153",
            "initial_checkpoint_name": "Pos Ketat 15m",
        },
    )
    assert create_route.status_code == 200
    setup = create_route.get_json()["data"]["setup"]
    route_id = setup["route"]["id"]
    assert setup["checkpoints"][0]["radius_meters"] == 15

    # Tight 10m checkpoint & oversized 120m clamped to 50m
    cp2 = client.post(
        "/api/admin/guard_tour/setup/checkpoints/create",
        headers={"X-CSRF-Token": "csrf-p2-9741"},
        json={
            "site_id": site_id,
            "route_id": route_id,
            "checkpoint_name": "Pos Clamped 50m",
            "latitude": "-6.175450",
            "longitude": "106.827153",
            "radius_meters": "120",
        },
    )
    assert cp2.status_code == 200
    assert cp2.get_json()["data"]["setup"]["checkpoints"][1]["radius_meters"] == 50
    cp1_tag = setup["checkpoints"][0]["nfc_tag"]

    # Seed check-in for mobile guard
    conn = sqlite3.connect(presensi.DB_PATH)
    conn.execute(
        """
        INSERT INTO attendance (
            employee_id, client_id, employee_name, employee_email,
            date, time, action, method, source, assignment_id,
            scheduled_shift_id, scheduled_shift_name, scheduled_start, scheduled_end,
            scheduled_is_overnight, created_at
        ) VALUES (9901, 9601, 'Field Officer', ?, ?, ?, 'checkin', 'gps', 'mobile_app', 99991, 9881, 'Day', '08:00', '17:00', 0, ?)
        """,
        (
            mobile_attendance_fixture["email"],
            mobile_attendance_fixture["today"],
            f"{mobile_attendance_fixture['today']} 08:00:00",
            f"{mobile_attendance_fixture['today']} 08:00:00",
        ),
    )
    conn.commit()
    conn.close()

    mobile_client = mobile_attendance_fixture["app"].test_client()
    headers = _login_mobile(mobile_client, mobile_attendance_fixture["email"], mobile_attendance_fixture["password"])

    status_res = mobile_client.get("/api/v1/mobile/patrol/status", headers=headers)
    assert status_res.status_code == 200
    sdata = status_res.get_json()["data"]
    assert sdata["checkpoints"][0]["latitude"] == -6.175392
    assert sdata["checkpoints"][0]["longitude"] == 106.827153
    assert sdata["checkpoints"][0]["radius_meters"] == 15
    assert sdata["site"]["latitude"] is not None

    started = mobile_client.post(
        "/api/v1/mobile/patrol/start",
        json={"client_event_id": str(uuid.uuid4()), "route_id": route_id},
        headers=headers,
    )
    assert started.status_code == 200
    tour_id = started.get_json()["data"]["tour"]["id"]

    # 1) Coarse GPS accuracy (>35m) rejected even at exact coordinates
    low_acc = mobile_client.post(
        "/api/v1/mobile/patrol/scan",
        json={
            "client_event_id": str(uuid.uuid4()),
            "tour_id": tour_id,
            "method": "nfc",
            "scan_data": cp1_tag,
            "lat": -6.175392,
            "lon": 106.827153,
            "accuracy": 75,
        },
        headers=headers,
    )
    assert low_acc.status_code == 400
    assert low_acc.get_json()["code"] == "GPS_INVALID"

    # 2) Outside tight 15m radius (~22m north) rejected
    outside = mobile_client.post(
        "/api/v1/mobile/patrol/scan",
        json={
            "client_event_id": str(uuid.uuid4()),
            "tour_id": tour_id,
            "method": "nfc",
            "scan_data": cp1_tag,
            "lat": -6.175192,
            "lon": 106.827153,
            "accuracy": 8,
        },
        headers=headers,
    )
    assert outside.status_code == 400
    assert outside.get_json()["code"] == "GPS_INVALID"

    # 3) High-precision GPS (accuracy 8m) inside 15m radius succeeds
    valid_scan = mobile_client.post(
        "/api/v1/mobile/patrol/scan",
        json={
            "client_event_id": str(uuid.uuid4()),
            "tour_id": tour_id,
            "method": "nfc",
            "scan_data": cp1_tag,
            "lat": -6.175392,
            "lon": 106.827153,
            "accuracy": 8,
        },
        headers=headers,
    )
    assert valid_scan.status_code == 200
    vdata = valid_scan.get_json()["data"]
    assert len(vdata["recent_scans"]) >= 1
    assert vdata["recent_scans"][0]["validation_status"] == "valid"


def test_employee_v2_real_map_export_csv_and_setup_capability_gate(
    mobile_attendance_fixture, monkeypatch
):
    _enable_patrol_addons(monkeypatch)
    monkeypatch.setattr(presensi, "_employee_dashboard_enterprise_enabled", lambda *_a, **_k: True)
    _set_guard_tour_cap(True)

    client = mobile_attendance_fixture["app"].test_client()
    _web_login_session(
        client,
        user_id=9801,
        email=mobile_attendance_fixture["email"],
        role="employee",
        site_id=mobile_attendance_fixture["site_id"],
        tier="pro",
    )

    map_page = client.get("/dashboard/pegawai-enterprise/guardtur/map")
    assert map_page.status_code == 200
    map_html = map_page.get_data(as_text=True)
    assert "employee_v2_patrol_map.js" in map_html
    assert "leaflet" in map_html.lower()
    assert "data-v2-map-gps-status" in map_html
    assert "data-v2-patrol-live-timer" in map_html

    report_page = client.get("/dashboard/pegawai-enterprise/guardtur/report")
    assert report_page.status_code == 200
    report_html = report_page.get_data(as_text=True)
    assert "/api/patrol/report/export" in report_html
    assert "data-v2-report-scans-body" in report_html
    assert "mengikuti integrasi report enterprise" not in report_html

    csv_resp = client.get("/api/patrol/report/export")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.mimetype
    assert b"scan_id,tour_id,date,round_no,route_name" in csv_resp.data

    # Granular capability patrol.guard_tour_setup = False blocks setup requests with 409
    presensi._write_employee_capability_setting(
        tenant_id=9501,
        scope_type="TENANT",
        client_id=None,
        site_id=None,
        position_id=None,
        employee_id=None,
        effective_from="2025-01-01",
        effective_to=None,
        status="ACTIVE",
        capabilities={"patrol.guard_tour": True, "patrol.guard_tour_setup": False},
        actor=presensi.User(id=1, email="admin@test.local", role="hr_superadmin", tenant_id=9501),
    )
    blocked = client.post(
        "/api/employee/guard_tour/setup/request",
        headers={"X-CSRF-Token": "csrf-p2-9801"},
        json={
            "setup_action": "route",
            "route_name": "Should Block",
            "checkpoint_name": "CP Block",
        },
    )
    assert blocked.status_code == 409
    assert blocked.get_json()["code"] == "CAPABILITY_DISABLED"
