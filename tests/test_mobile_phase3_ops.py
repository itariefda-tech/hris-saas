from __future__ import annotations

import base64
import io
import uuid

from PIL import Image

import app as presensi
from tests.test_mobile_api_attendance import _login_mobile, mobile_attendance_fixture  # noqa: F401
from tests.test_mobile_guard_tour_p1 import _sample_selfie_base64


def _sample_evidence_png_base64() -> str:
    buf = io.BytesIO()
    Image.new("RGB", (48, 48), color=(16, 185, 129)).save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _enable_patrol_addons_and_caps(monkeypatch, *, setup_enabled: bool = True, patrol_ops_enabled: bool = True):
    monkeypatch.setattr(presensi, "_employee_vertical_addon_enabled", lambda *_a, **_k: True)
    monkeypatch.setattr(
        presensi,
        "_tenant_product_access_context",
        lambda *_a, **_k: {"effective_addons": [presensi.ADDON_PATROL, presensi.ADDON_PATROL_OPS]},
    )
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
        capabilities={
            "patrol.guard_tour": True,
            "patrol.guard_tour_setup": setup_enabled,
            "patrol.ops": patrol_ops_enabled,
            "attendance.break_time": True,
        },
        actor=presensi.User(id=1, email="admin@test.local", role="hr_superadmin", tenant_id=9501),
    )


def test_mobile_break_start_end_and_today_projection(mobile_attendance_fixture):
    app = mobile_attendance_fixture["app"]
    today = mobile_attendance_fixture["today"]
    site_id = mobile_attendance_fixture["site_id"]

    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO break_schedules (
                tenant_id, scope_type, client_id, site_id, shift_id, name,
                break_type, break_minutes, break_paid, break_min_minutes, break_max_minutes,
                status, effective_from, created_at, updated_at
            ) VALUES (9501, 'SITE', 9601, ?, NULL, 'Istirahat Shift', 'event_based', 60, 0, 15, 60, 'active', '2025-01-01', '2025-01-01T00:00:00Z', '2025-01-01T00:00:00Z')
            """,
            (site_id,),
        )
        wm_id = conn.execute("SELECT id FROM work_mode_policies WHERE tenant_id = 9501 ORDER BY id DESC LIMIT 1").fetchone()[0]
        wm_ver = conn.execute("SELECT id FROM work_mode_policy_versions WHERE policy_id = ? ORDER BY version DESC LIMIT 1", (wm_id,)).fetchone()[0]
        conn.commit()
    finally:
        conn.close()

    # Rebuild roster so break_policy snapshot includes the new event_based schedule
    payload, err = presensi._roster_payload_from_values(
        assignment_id=99991,
        tenant_id=9501,
        roster_date=today,
        shift_id=9881,
        work_mode_policy_id=wm_id,
        work_mode_policy_version_id=wm_ver,
        source="break_test_fixture",
    )
    assert err is None
    presensi._upsert_employee_roster(payload)

    with app.test_client() as client:
        headers = _login_mobile(
            client,
            mobile_attendance_fixture["email"],
            mobile_attendance_fixture["password"],
        )

        # Cannot break-start before checkin
        before_checkin = client.post(
            "/api/v1/mobile/attendance/break-start",
            json={
                "client_event_id": str(uuid.uuid4()),
                "method": "gps",
                "lat": mobile_attendance_fixture["site_lat"],
                "lon": mobile_attendance_fixture["site_lng"],
            },
            headers=headers,
        )
        assert before_checkin.status_code == 409
        assert before_checkin.get_json()["code"] == "CHECKIN_MISSING"

        # Checkin first
        checkin = client.post(
            "/api/v1/mobile/attendance/checkin",
            json={
                "client_event_id": str(uuid.uuid4()),
                "method": "gps",
                "lat": mobile_attendance_fixture["site_lat"],
                "lon": mobile_attendance_fixture["site_lng"],
                "accuracy": 8.0,
            },
            headers=headers,
        )
        assert checkin.status_code == 201, checkin.get_data(as_text=True)

        # Break start + idempotent replay
        bstart_id = str(uuid.uuid4())
        bstart_body = {
            "client_event_id": bstart_id,
            "method": "gps",
            "lat": mobile_attendance_fixture["site_lat"],
            "lon": mobile_attendance_fixture["site_lng"],
            "accuracy": 8.0,
        }
        bstart = client.post("/api/v1/mobile/attendance/break-start", json=bstart_body, headers=headers)
        assert bstart.status_code == 200, bstart.get_data(as_text=True)
        bstart_data = bstart.get_json()["data"]
        assert bstart_data["action"] == "break_start"
        assert bstart_data["break"]["break_open"] is True

        replay = client.post("/api/v1/mobile/attendance/break-start", json=bstart_body, headers=headers)
        assert replay.status_code == 200
        assert replay.get_json()["data"]["server_event_id"] == bstart_data["server_event_id"]

        # Break end
        bend = client.post(
            "/api/v1/mobile/attendance/break-end",
            json={
                "client_event_id": str(uuid.uuid4()),
                "method": "gps",
                "lat": mobile_attendance_fixture["site_lat"],
                "lon": mobile_attendance_fixture["site_lng"],
                "accuracy": 8.0,
            },
            headers=headers,
        )
        assert bend.status_code == 200, bend.get_data(as_text=True)
        bend_data = bend.get_json()["data"]
        assert bend_data["action"] == "break_end"
        assert bend_data["break"]["break_open"] is False
        assert bend_data["break"]["break_ended"] is True

        today_res = client.get("/api/v1/mobile/attendance/today", headers=headers)
        assert today_res.status_code == 200
        today_break = today_res.get_json()["data"]["break"]
        assert today_break["enabled"] is True
        assert today_break["break_started"] is True
        assert today_break["break_ended"] is True
        assert today_break["start_time"] is not None
        assert today_break["end_time"] is not None


def test_mobile_guard_tour_setup_request_and_clear_rejected(mobile_attendance_fixture, monkeypatch):
    app = mobile_attendance_fixture["app"]
    _enable_patrol_addons_and_caps(monkeypatch, setup_enabled=True, patrol_ops_enabled=True)

    with app.test_client() as client:
        headers = _login_mobile(
            client,
            mobile_attendance_fixture["email"],
            mobile_attendance_fixture["password"],
        )

        boot = client.get("/api/v1/mobile/bootstrap", headers=headers)
        assert boot.status_code == 200
        caps = boot.get_json()["data"]["authorization"]["capabilities"]
        assert caps["patrol.guard_tour"]["enabled"] is True
        assert caps["patrol.guard_tour_setup"]["enabled"] is True
        assert caps["patrol.ops"]["enabled"] is True

        create_res = client.post(
            "/api/v1/mobile/patrol/setup/request",
            json={
                "setup_action": "route",
                "route_name": "Rute Perimeter Gudang",
                "checkpoint_name": "Pos Loading A",
                "scan_mode": "qr",
                "rounds_per_shift": 2,
                "round_interval_minutes": 60,
                "sla_window_minutes": 45,
                "radius_meters": 20,
                "require_gps": 1,
                "require_selfie": 1,
                "strict_mode": 1,
                "latitude": str(mobile_attendance_fixture["site_lat"]),
                "longitude": str(mobile_attendance_fixture["site_lng"]),
                "notes": "Mohon aktifkan rute patroli gudang.",
            },
            headers=headers,
        )
        assert create_res.status_code in (200, 201), create_res.get_data(as_text=True)
        req_id = create_res.get_json()["data"]["item"]["id"]

        listed = client.get("/api/v1/mobile/patrol/setup/requests", headers=headers)
        assert listed.status_code == 200
        items = listed.get_json()["data"]["items"]
        assert any(int(row["id"]) == int(req_id) for row in items)

        # Reject and clear via mobile endpoint
        conn = presensi._db_connect()
        try:
            conn.execute(
                "UPDATE guard_tour_setup_requests SET status = 'rejected', reviewed_note = 'Koordinat kurang akurat' WHERE id = ?",
                (req_id,),
            )
            conn.commit()
        finally:
            conn.close()

        cleared = client.post(f"/api/v1/mobile/patrol/setup/request/{req_id}/clear-rejected", json={}, headers=headers)
        assert cleared.status_code == 200, cleared.get_data(as_text=True)


def test_mobile_patrol_ops_create_and_timeline(mobile_attendance_fixture, monkeypatch):
    app = mobile_attendance_fixture["app"]
    _enable_patrol_addons_and_caps(monkeypatch, setup_enabled=True, patrol_ops_enabled=True)
    conn = presensi._db_connect()
    try:
        conn.execute("UPDATE shifts SET start_time = '00:00', end_time = '23:59' WHERE id = 9881")
        conn.commit()
    finally:
        conn.close()

    with app.test_client() as client:
        headers = _login_mobile(
            client,
            mobile_attendance_fixture["email"],
            mobile_attendance_fixture["password"],
        )

        # 1. Incident
        inc_req_id = f"mob-inc-{uuid.uuid4().hex[:8]}"
        inc_payload = {
            "category": "incident",
            "event_type": "security",
            "severity": "high",
            "location": "Gerbang Timur",
            "note": "Kunci gembok pagar luar rusak.",
            "client_request_id": inc_req_id,
        }
        inc_res = client.post("/api/v1/mobile/patrol-ops/create", json=inc_payload, headers=headers)
        assert inc_res.status_code == 201, inc_res.get_data(as_text=True)
        inc_id = inc_res.get_json()["data"]["id"]

        # Idempotent replay
        inc_replay = client.post("/api/v1/mobile/patrol-ops/create", json=inc_payload, headers=headers)
        assert inc_replay.status_code == 200
        assert inc_replay.get_json()["data"]["idempotent"] is True
        assert inc_replay.get_json()["data"]["id"] == inc_id

        # 2. Evidence upload via JSON base64
        ev_res = client.post(
            "/api/v1/mobile/patrol-ops/create",
            json={
                "category": "activity",
                "event_type": "evidence",
                "note": "Foto gembok pagar rusak",
                "photo_base64": _sample_evidence_png_base64(),
                "photo_filename": "gembok.png",
                "client_request_id": f"mob-ev-{uuid.uuid4().hex[:8]}",
            },
            headers=headers,
        )
        assert ev_res.status_code == 201, ev_res.get_data(as_text=True)

        # 3. Routine patrol round
        act_res = client.post(
            "/api/v1/mobile/patrol-ops/create",
            json={
                "category": "activity",
                "event_type": "routine_patrol",
                "patrol_area": "Perimeter Utara",
                "note": "Pagar aman dan lampu menyala normal.",
                "client_request_id": f"mob-act-{uuid.uuid4().hex[:8]}",
            },
            headers=headers,
        )
        assert act_res.status_code == 201, act_res.get_data(as_text=True)

        # 4. Gate log
        gate_res = client.post(
            "/api/v1/mobile/patrol-ops/create",
            json={
                "category": "gate",
                "event_type": "vehicle",
                "direction": "in",
                "visitor_name": "Budi",
                "vehicle_plate": "B 1234 XYZ",
                "vehicle_type": "Box Truck",
                "note": "Pengiriman logistik gudang",
                "client_request_id": f"mob-gate-{uuid.uuid4().hex[:8]}",
            },
            headers=headers,
        )
        assert gate_res.status_code == 201, gate_res.get_data(as_text=True)

        # 5. Handover
        ho_res = client.post(
            "/api/v1/mobile/patrol-ops/create",
            json={
                "category": "handover",
                "event_type": "handover",
                "area_condition": "Area kondusif",
                "pending_issue": "Periksa pagar timur saat shift malam",
                "checklist": ["HT: Ready", "Senter: Ready"],
                "note": "Diserahterimakan ke regu malam.",
                "client_request_id": f"mob-ho-{uuid.uuid4().hex[:8]}",
            },
            headers=headers,
        )
        assert ho_res.status_code == 201, ho_res.get_data(as_text=True)

        # 6. Timeline + summary
        tl = client.get("/api/v1/mobile/patrol-ops/timeline", headers=headers)
        assert tl.status_code == 200, tl.get_data(as_text=True)
        tl_data = tl.get_json()["data"]
        assert len(tl_data["items"]) >= 5
        assert tl_data["summary"]["total"] >= 5
        assert tl_data["summary"]["gate"] >= 1
        assert tl_data["summary"]["incident"] >= 1
