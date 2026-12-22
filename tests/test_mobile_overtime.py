from __future__ import annotations

import sqlite3
import uuid

import app as presensi
from tests.test_mobile_api_attendance import _login_mobile, mobile_attendance_fixture  # noqa: F401


def _seed_overtime_policy(
    conn: sqlite3.Connection,
    site_id: int,
    client_id: int,
    *,
    tenant_id: int = 9501,
    post_checkout: int = 1,
    post_duty: int = 1,
    emergency_checkin: int = 1,
):
    presensi._ensure_overtime_schema(conn)
    conn.execute(
        """
        INSERT INTO overtime_policies (
            tenant_id, client_id, site_id, name, policy_version, effective_from,
            allow_post_checkout_approval, post_checkout_max_days,
            allow_post_duty_approval, allow_emergency_unscheduled_checkin,
            duty_shortfall_tolerance_minutes, duty_maximum_minutes,
            status, created_at
        ) VALUES (?, ?, ?, 'Site Overtime Policy', '1.0', '2025-01-01', ?, 5, ?, ?, 90, 720, 'active', '2025-01-01T00:00:00Z')
        """,
        (tenant_id, client_id, site_id, post_checkout, post_duty, emergency_checkin),
    )


def test_mobile_bootstrap_dossier_and_overtime_endpoints(mobile_attendance_fixture):
    app = mobile_attendance_fixture["app"]
    today = mobile_attendance_fixture["today"]

    conn = presensi._db_connect()
    try:
        _seed_overtime_policy(conn, mobile_attendance_fixture["site_id"], 9601)
        conn.commit()
    finally:
        conn.close()

    with app.test_client() as client:
        headers = _login_mobile(
            client,
            mobile_attendance_fixture["email"],
            mobile_attendance_fixture["password"],
        )

        boot = client.get("/api/v1/mobile/bootstrap", headers=headers)
        assert boot.status_code == 200
        caps = boot.get_json()["data"]["authorization"]["capabilities"]
        assert caps["overtime"]["enabled"] is True
        assert "attendance.break_time" in caps
        assert "communication.chat" in caps

        dossier = client.get("/api/v1/mobile/me/profile-dossier", headers=headers)
        assert dossier.status_code == 200
        dossier_data = dossier.get_json()["data"]
        assert dossier_data["source"] == "dsbev1"
        assert dossier_data["profile"]["email"] == mobile_attendance_fixture["email"]
        assert "employee" in dossier_data
        assert "archive" in dossier_data

        today_res = client.get("/api/v1/mobile/attendance/today", headers=headers)
        assert today_res.status_code == 200
        today_data = today_res.get_json()["data"]
        assert "break" in today_data
        assert today_data["overtime_policy"]["allow_post_checkout_approval"] is True
        assert today_data["overtime_policy"]["allow_post_duty_approval"] is True
        assert today_data["overtime_policy"]["allow_emergency_unscheduled_checkin"] is True

        # Candidates endpoints return 200 with policy metadata
        pc = client.get("/api/v1/mobile/overtime/authorizations/post-checkout-candidates", headers=headers)
        assert pc.status_code == 200
        assert "items" in pc.get_json()["data"]
        assert "policy" in pc.get_json()["data"]

        pd = client.get("/api/v1/mobile/overtime/authorizations/post-duty-candidates", headers=headers)
        assert pd.status_code == 200
        assert "items" in pd.get_json()["data"]

        # Must check-in before pre-checkout overtime hours request
        checkin = client.post(
            "/api/v1/mobile/attendance/checkin",
            json={
                "client_event_id": str(uuid.uuid4()),
                "method": "gps",
                "lat": mobile_attendance_fixture["site_lat"],
                "lon": mobile_attendance_fixture["site_lng"],
                "accuracy": 10.0,
            },
            headers=headers,
        )
        assert checkin.status_code == 201, checkin.get_data(as_text=True)

        ot_key = str(uuid.uuid4())
        create_ot = client.post(
            "/api/v1/mobile/overtime/authorizations",
            json={
                "authorization_type": "hours",
                "requested_minutes": 120,
                "reason": "Arahan PIC Client selesaikan serah terima pos",
                "work_date": today,
                "idempotency_key": ot_key,
            },
            headers=headers,
        )
        assert create_ot.status_code in (200, 201), create_ot.get_data(as_text=True)
        ot_id = create_ot.get_json()["data"]["id"]

        listed = client.get("/api/v1/mobile/overtime/authorizations", headers=headers)
        assert listed.status_code == 200
        assert any(item["id"] == ot_id for item in listed.get_json()["data"]["items"])

        cancelled = client.post(
            f"/api/v1/mobile/overtime/authorizations/{ot_id}/cancel",
            json={},
            headers=headers,
        )
        assert cancelled.status_code == 200
        assert cancelled.get_json()["data"]["status"].lower() == "cancelled"


def test_mobile_emergency_checkin_policy_guard_and_acceptance(mobile_attendance_fixture):
    app = mobile_attendance_fixture["app"]
    today = mobile_attendance_fixture["today"]

    # Remove today's roster so employee is unscheduled (emergency duty scenario)
    conn = presensi._db_connect()
    try:
        conn.execute(
            "DELETE FROM employee_rosters WHERE roster_date = ?",
            (today,),
        )
        _seed_overtime_policy(
            conn,
            mobile_attendance_fixture["site_id"],
            9601,
            post_checkout=1,
            post_duty=1,
            emergency_checkin=0,
        )
        conn.commit()
    finally:
        conn.close()

    with app.test_client() as client:
        headers = _login_mobile(
            client,
            mobile_attendance_fixture["email"],
            mobile_attendance_fixture["password"],
        )

        blocked = client.post(
            "/api/v1/mobile/attendance/checkin",
            json={
                "client_event_id": str(uuid.uuid4()),
                "method": "gps",
                "lat": mobile_attendance_fixture["site_lat"],
                "lon": mobile_attendance_fixture["site_lng"],
                "accuracy": 10.0,
                "emergency_duty": True,
            },
            headers=headers,
        )
        assert blocked.status_code == 409
        assert blocked.get_json()["code"] == "EMERGENCY_DUTY_DISABLED"

        # Enable emergency unscheduled checkin in policy
        conn = presensi._db_connect()
        try:
            conn.execute(
                "UPDATE overtime_policies SET allow_emergency_unscheduled_checkin = 1 WHERE site_id = ?",
                (mobile_attendance_fixture["site_id"],),
            )
            conn.commit()
        finally:
            conn.close()

        today_res = client.get("/api/v1/mobile/attendance/today", headers=headers)
        assert today_res.status_code == 200
        assert today_res.get_json()["data"]["overtime_policy"]["emergency_checkin_available"] is True

        allowed = client.post(
            "/api/v1/mobile/attendance/checkin",
            json={
                "client_event_id": str(uuid.uuid4()),
                "method": "gps",
                "lat": mobile_attendance_fixture["site_lat"],
                "lon": mobile_attendance_fixture["site_lng"],
                "accuracy": 10.0,
                "emergency_duty": True,
            },
            headers=headers,
        )
        assert allowed.status_code == 201, allowed.get_data(as_text=True)
        assert allowed.get_json()["data"]["status"] == "accepted"
