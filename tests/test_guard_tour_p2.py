from __future__ import annotations

import io
import sqlite3
import uuid
from datetime import datetime, timedelta

import app as presensi
from tests.test_mobile_api_attendance import _login_mobile, mobile_attendance_fixture  # noqa: F401
from tests.test_mobile_guard_tour_p1 import _sample_selfie_base64, _set_guard_tour_cap


def _web_login_session(client, *, user_id: int, email: str, role: str, tenant_id: int = 9501, site_id: int | None = None, tier: str = "enterprise"):
    with client.session_transaction() as sess:
        sess["csrf_token"] = f"csrf-p2-{user_id}"
        sess["user"] = {
            "id": user_id,
            "email": email,
            "role": role,
            "name": f"User {user_id}",
            "tier": tier,
            "tenant_id": tenant_id,
            "site_id": site_id,
        }


def _enable_patrol_addons(monkeypatch):
    monkeypatch.setattr(presensi, "_employee_vertical_addon_enabled", lambda *_a, **_k: True)
    monkeypatch.setattr(presensi, "_admin_enterprise_addon_enabled", lambda *_a, **_k: True)
    monkeypatch.setattr(presensi, "_require_enterprise_route_guard", lambda *_a, **_k: None)
    monkeypatch.setattr(presensi, "has_addon", lambda *_a, **_k: True)
    monkeypatch.setattr(
        presensi,
        "_tenant_product_access_context",
        lambda *_a, **_k: {"effective_addons": [presensi.ADDON_PATROL, presensi.ADDON_PATROL_OPS]},
    )


def _seed_p2_env(
    mobile_attendance_fixture,
    monkeypatch,
    *,
    scan_mode: str = "qr",
    require_selfie: int = 0,
    rounds_per_shift: int = 1,
    round_interval_minutes: int = 0,
    sla_window_minutes: int = 0,
    checkin_date: str | None = None,
    overnight: bool = False,
):
    _enable_patrol_addons(monkeypatch)
    _set_guard_tour_cap(True)

    target_date = checkin_date or mobile_attendance_fixture["today"]
    conn = sqlite3.connect(presensi.DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.execute(
            """
            INSERT INTO patrol_routes (
                client_id, site_id, name, description, scan_mode, strict_mode,
                require_selfie, require_gps, min_scan_interval_seconds,
                rounds_per_shift, round_interval_minutes, sla_window_minutes,
                is_active, created_at
            ) VALUES (9601, ?, 'Rute P2 Multi', 'Test Priority 2', ?, 1, ?, 0, 1, ?, ?, ?, 1, '2026-01-01 00:00:00')
            """,
            (
                mobile_attendance_fixture["site_id"],
                scan_mode,
                require_selfie,
                rounds_per_shift,
                round_interval_minutes,
                sla_window_minutes,
            ),
        )
        route_id = int(cur.lastrowid)
        conn.execute(
            """
            INSERT INTO patrol_checkpoints (
                route_id, site_id, sequence_no, name, qr_code, nfc_tag,
                latitude, longitude, radius_meters, is_active, created_at
            ) VALUES
                (?, ?, 1, 'Pos Gerbang', 'QR-P2-01', 'NFC-P2-01', -6.175392, 106.827153, 80, 1, '2026-01-01 00:00:00'),
                (?, ?, 2, 'Pos Gudang', 'QR-P2-02', 'NFC-P2-02', -6.175410, 106.827180, 80, 1, '2026-01-01 00:00:00')
            """,
            (route_id, mobile_attendance_fixture["site_id"], route_id, mobile_attendance_fixture["site_id"]),
        )
        conn.execute(
            """
            INSERT INTO attendance (
                employee_id, client_id, employee_name, employee_email,
                date, time, action, method, source, assignment_id,
                scheduled_shift_id, scheduled_shift_name, scheduled_start, scheduled_end,
                scheduled_is_overnight, created_at
            ) VALUES (
                9901, 9601, 'Field Officer', ?,
                ?, ?, 'checkin', 'qr', 'mobile_app', 99991,
                9881, ?, ?, ?, ?, ?
            )
            """,
            (
                mobile_attendance_fixture["email"],
                target_date,
                f"{target_date} 22:00:00" if overnight else f"{target_date} 08:00:00",
                "Night Shift" if overnight else "Day Shift",
                "22:00" if overnight else "08:00",
                "06:00" if overnight else "17:00",
                1 if overnight else 0,
                f"{target_date} 22:00:00" if overnight else f"{target_date} 08:00:00",
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return route_id


def test_admin_and_client_qr_route_respects_explicit_require_selfie_false(
    mobile_attendance_fixture, monkeypatch
):
    _enable_patrol_addons(monkeypatch)
    _set_guard_tour_cap(True)
    site_id = mobile_attendance_fixture["site_id"]

    conn = sqlite3.connect(presensi.DB_PATH)
    try:
        conn.execute(
            """
            INSERT INTO users (id, name, email, password_hash, role, tier, client_id, site_id, tenant_id, is_active)
            VALUES
                (9701, 'Admin P2', 'admin.p2@test.local', 'x', 'hr_superadmin', 'enterprise', 9601, ?, 9501, 1),
                (9702, 'Client P2', 'client.p2@test.local', 'x', 'client_admin', 'pro', 9601, ?, 9501, 1)
            """,
            (site_id, site_id),
        )
        conn.commit()
    finally:
        conn.close()

    client = mobile_attendance_fixture["app"].test_client()
    _web_login_session(client, user_id=9701, email="admin.p2@test.local", role="hr_superadmin", site_id=site_id)

    admin_save = client.post(
        "/api/admin/guard_tour/setup/route",
        headers={"X-CSRF-Token": "csrf-p2-9701"},
        json={
            "site_id": site_id,
            "route_mode": "new",
            "route_name": "Rute QR No Selfie",
            "scan_mode": "qr",
            "require_selfie": False,
            "require_gps": False,
            "strict_mode": True,
            "min_scan_interval_seconds": 0,
            "rounds_per_shift": 3,
            "round_interval_minutes": 15,
            "sla_window_minutes": 40,
            "initial_checkpoint_name": "Lobby QR",
        },
    )
    assert admin_save.status_code == 200
    route_data = admin_save.get_json()["data"]["setup"]["route"]
    assert route_data["scan_mode"] == "qr"
    assert route_data["require_selfie"] is False
    assert route_data["min_scan_interval_seconds"] == 0
    assert route_data["rounds_per_shift"] == 3
    assert route_data["round_interval_minutes"] == 15
    assert route_data["sla_window_minutes"] == 40

    # Client update also preserves require_selfie=False on QR route
    _web_login_session(client, user_id=9702, email="client.p2@test.local", role="client_admin", site_id=site_id)
    client_save = client.post(
        "/api/client/patrol/route",
        headers={"X-CSRF-Token": "csrf-p2-9702"},
        json={
            "route_id": route_data["id"],
            "route_name": "Rute QR Client Adjusted",
            "scan_mode": "qr",
            "require_selfie": False,
            "require_gps": False,
            "strict_mode": True,
            "rounds_per_shift": 2,
            "sla_window_minutes": 30,
        },
    )
    assert client_save.status_code == 200
    updated_route = client_save.get_json()["data"]["setup"]["route"]
    assert updated_route["require_selfie"] is False
    assert updated_route["rounds_per_shift"] == 2
    assert updated_route["sla_window_minutes"] == 30


def test_real_selfie_enforcement_on_web_and_mobile(mobile_attendance_fixture, monkeypatch):
    client = mobile_attendance_fixture["app"].test_client()
    route_id = _seed_p2_env(
        mobile_attendance_fixture,
        monkeypatch,
        scan_mode="qr",
        require_selfie=1,
    )
    headers = _login_mobile(client, mobile_attendance_fixture["email"], mobile_attendance_fixture["password"])

    started = client.post(
        "/api/v1/mobile/patrol/start",
        json={"client_event_id": str(uuid.uuid4()), "route_id": route_id},
        headers=headers,
    )
    assert started.status_code == 200
    tour_id = started.get_json()["data"]["tour"]["id"]

    # Mobile scan without selfie fails 400 SELFIE_MISSING while tour stays ongoing
    missing = client.post(
        "/api/v1/mobile/patrol/scan",
        json={
            "client_event_id": str(uuid.uuid4()),
            "tour_id": tour_id,
            "method": "qr",
            "scan_data": "QR-P2-01",
        },
        headers=headers,
    )
    assert missing.status_code == 400
    assert missing.get_json()["code"] == "SELFIE_MISSING"
    assert missing.get_json()["data"]["tour"]["status"] == presensi.PATROL_STATUS_ONGOING

    # Mobile retry WITH selfie succeeds
    ok_mobile = client.post(
        "/api/v1/mobile/patrol/scan",
        json={
            "client_event_id": str(uuid.uuid4()),
            "tour_id": tour_id,
            "method": "qr",
            "scan_data": "QR-P2-01",
            "selfie_base64": _sample_selfie_base64(),
        },
        headers=headers,
    )
    assert ok_mobile.status_code == 200
    assert ok_mobile.get_json()["data"]["progress"]["completed"] == 1

    # Web V2 scan without selfie also rejected with 400 SELFIE_MISSING, then succeeds with file
    _web_login_session(
        client,
        user_id=9801,
        email=mobile_attendance_fixture["email"],
        role="employee",
        site_id=mobile_attendance_fixture["site_id"],
    )
    status_data = client.get("/api/patrol/status").get_json()["data"]
    scan_proof = status_data["scan_proof"]["value"]
    web_missing = client.post(
        "/api/patrol/scan",
        data={
            "csrf_token": "csrf-p2-9801",
            "tour_id": str(tour_id),
            "method": "qr",
            "scan_data": "QR-P2-02",
            "scan_proof": scan_proof,
            "client_request_id": str(uuid.uuid4()),
        },
    )
    assert web_missing.status_code == 400

    # Valid web scan with uploaded selfie finishes tour
    img_bytes = _sample_selfie_base64().split(",", 1)[1]
    import base64
    raw_img = base64.b64decode(img_bytes)
    web_ok = client.post(
        "/api/patrol/scan",
        data={
            "csrf_token": "csrf-p2-9801",
            "tour_id": str(tour_id),
            "method": "qr",
            "scan_data": "QR-P2-02",
            "scan_proof": scan_proof,
            "client_request_id": str(uuid.uuid4()),
            "selfie": (io.BytesIO(raw_img), "selfie.jpg"),
        },
        content_type="multipart/form-data",
    )
    assert web_ok.status_code == 200
    assert web_ok.get_json()["data"]["tour"]["status"] == presensi.PATROL_STATUS_COMPLETED


def test_multi_round_patrol_and_interval_cooldown(mobile_attendance_fixture, monkeypatch):
    client = mobile_attendance_fixture["app"].test_client()
    route_id = _seed_p2_env(
        mobile_attendance_fixture,
        monkeypatch,
        scan_mode="nfc",
        require_selfie=0,
        rounds_per_shift=3,
        round_interval_minutes=20,
        sla_window_minutes=45,
    )
    headers = _login_mobile(client, mobile_attendance_fixture["email"], mobile_attendance_fixture["password"])

    # Round 1 start & complete
    r1 = client.post(
        "/api/v1/mobile/patrol/start",
        json={"client_event_id": str(uuid.uuid4()), "route_id": route_id},
        headers=headers,
    )
    assert r1.status_code == 200
    r1_data = r1.get_json()["data"]
    assert r1_data["tour"]["round_no"] == 1
    assert r1_data["tour"]["due_at"]
    assert r1_data["rounds"]["target"] == 3
    t1_id = r1_data["tour"]["id"]

    # Complete both checkpoints in Round 1 (space timestamps if needed; offline scan with past timestamps or zero min interval)
    conn = sqlite3.connect(presensi.DB_PATH)
    conn.execute("UPDATE patrol_routes SET min_scan_interval_seconds = 1 WHERE id = ?", (route_id,))
    conn.execute("UPDATE patrol_tours SET min_scan_interval_seconds = 0 WHERE id = ?", (t1_id,))
    conn.commit()
    conn.close()

    for tag in ("NFC-P2-01", "NFC-P2-02"):
        res = client.post(
            "/api/v1/mobile/patrol/scan",
            json={"client_event_id": str(uuid.uuid4()), "tour_id": t1_id, "method": "nfc", "scan_data": tag},
            headers=headers,
        )
        assert res.status_code == 200

    # Immediately starting Round 2 fails cooldown (20m interval configured)
    blocked_cd = client.post(
        "/api/v1/mobile/patrol/start",
        json={"client_event_id": str(uuid.uuid4()), "route_id": route_id},
        headers=headers,
    )
    assert blocked_cd.status_code == 400
    assert blocked_cd.get_json()["code"] == "ROUND_COOLDOWN"

    # Simulate cooldown elapsed by aging Round 1 ended_at 25 minutes ago
    past_end = (datetime.now() - timedelta(minutes=25)).strftime("%Y-%m-%d %H:%M:%S")
    conn = sqlite3.connect(presensi.DB_PATH)
    conn.execute("UPDATE patrol_tours SET ended_at = ? WHERE id = ?", (past_end, t1_id))
    conn.execute("UPDATE patrol_routes SET round_interval_minutes = 0 WHERE id = ?", (route_id,))
    conn.commit()
    conn.close()

    # Round 2 start & complete
    r2 = client.post(
        "/api/v1/mobile/patrol/start",
        json={"client_event_id": str(uuid.uuid4()), "route_id": route_id},
        headers=headers,
    )
    assert r2.status_code == 200
    r2_data = r2.get_json()["data"]
    assert r2_data["tour"]["round_no"] == 2
    assert r2_data["rounds"]["completed"] == 1
    assert r2_data["rounds"]["remaining"] == 1
    t2_id = r2_data["tour"]["id"]
    for tag in ("NFC-P2-01", "NFC-P2-02"):
        conn = sqlite3.connect(presensi.DB_PATH)
        conn.execute("UPDATE patrol_tours SET min_scan_interval_seconds = 0 WHERE id = ?", (t2_id,))
        conn.commit()
        conn.close()
        assert client.post(
            "/api/v1/mobile/patrol/scan",
            json={"client_event_id": str(uuid.uuid4()), "tour_id": t2_id, "method": "nfc", "scan_data": tag},
            headers=headers,
        ).status_code == 200

    # Round 3 start & complete
    r3 = client.post(
        "/api/v1/mobile/patrol/start",
        json={"client_event_id": str(uuid.uuid4()), "route_id": route_id},
        headers=headers,
    )
    assert r3.status_code == 200
    t3_id = r3.get_json()["data"]["tour"]["id"]
    assert r3.get_json()["data"]["tour"]["round_no"] == 3
    for tag in ("NFC-P2-01", "NFC-P2-02"):
        conn = sqlite3.connect(presensi.DB_PATH)
        conn.execute("UPDATE patrol_tours SET min_scan_interval_seconds = 0 WHERE id = ?", (t3_id,))
        conn.commit()
        conn.close()
        assert client.post(
            "/api/v1/mobile/patrol/scan",
            json={"client_event_id": str(uuid.uuid4()), "tour_id": t3_id, "method": "nfc", "scan_data": tag},
            headers=headers,
        ).status_code == 200

    # Round 4 is rejected with ALL_ROUNDS_COMPLETED
    r4 = client.post(
        "/api/v1/mobile/patrol/start",
        json={"client_event_id": str(uuid.uuid4()), "route_id": route_id},
        headers=headers,
    )
    assert r4.status_code == 400
    assert r4.get_json()["code"] == "ALL_ROUNDS_COMPLETED"


def test_overdue_sla_auto_close_and_site_scoped_supervisor_alert_idempotent(
    mobile_attendance_fixture, monkeypatch
):
    client = mobile_attendance_fixture["app"].test_client()
    site_id = mobile_attendance_fixture["site_id"]
    route_id = _seed_p2_env(
        mobile_attendance_fixture,
        monkeypatch,
        scan_mode="qr",
        require_selfie=0,
        rounds_per_shift=2,
        sla_window_minutes=30,
    )
    # Seed site-A supervisor, other-site supervisor (must NOT receive Site A alert!), and hr_superadmin
    conn = sqlite3.connect(presensi.DB_PATH)
    try:
        conn.execute(
            """
            INSERT INTO sites (id, client_id, client_name, name, is_active, created_at)
            VALUES (9799, 9601, 'Test Client', 'Site Lain', 1, '2026-01-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO users (id, name, email, password_hash, role, tier, client_id, site_id, tenant_id, is_active)
            VALUES
                (9711, 'Spv Site A', 'spv.a@test.local', 'x', 'supervisor', 'enterprise', 9601, ?, 9501, 1),
                (9712, 'Spv Site B', 'spv.b@test.local', 'x', 'supervisor', 'enterprise', 9601, 9799, 9501, 1),
                (9713, 'Super Admin', 'sa.p2@test.local', 'x', 'hr_superadmin', 'enterprise', 9601, NULL, 9501, 1)
            """,
            (site_id,),
        )
        conn.commit()
    finally:
        conn.close()

    headers = _login_mobile(client, mobile_attendance_fixture["email"], mobile_attendance_fixture["password"])
    start_resp = client.post(
        "/api/v1/mobile/patrol/start",
        json={"client_event_id": str(uuid.uuid4()), "route_id": route_id},
        headers=headers,
    )
    assert start_resp.status_code == 200
    tour_id = start_resp.get_json()["data"]["tour"]["id"]

    # Force tour due_at into the past (overdue SLA with 0/2 completed)
    expired_due = (datetime.now() - timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S")
    conn = sqlite3.connect(presensi.DB_PATH)
    conn.execute("UPDATE patrol_tours SET due_at = ? WHERE id = ?", (expired_due, tour_id))
    conn.commit()
    conn.close()

    # Admin dashboard poll runs sweep -> closes ongoing tour as incomplete & triggers missed alert
    _web_login_session(client, user_id=9713, email="sa.p2@test.local", role="hr_superadmin", site_id=site_id)
    dash1 = client.get(f"/api/admin/guard_tour/dashboard?site_id={site_id}")
    assert dash1.status_code == 200
    rekap = dash1.get_json()["data"]["rekap"]["rows"]
    assert rekap[0]["status"] == presensi.PATROL_STATUS_INCOMPLETE
    assert rekap[0]["checkpoint_terlewat"] == 2
    assert rekap[0]["missed_alerted_at"]

    # Second dashboard + mobile status poll must NOT emit duplicate notifications
    client.get(f"/api/admin/guard_tour/dashboard?site_id={site_id}")
    status_after = client.get("/api/v1/mobile/patrol/status", headers=headers).get_json()["data"]
    assert status_after["allowed"]["can_start"] is True  # Round 2 still available after Round 1 timed out

    conn = sqlite3.connect(presensi.DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        notifs = [dict(r) for r in conn.execute("SELECT user_id, title, message, notification_type FROM notifications").fetchall()]
        audits = [dict(r) for r in conn.execute("SELECT action, entity_id FROM audit_logs WHERE action = 'PATROL_MISSED_CHECKPOINT_ALERT'").fetchall()]
    finally:
        conn.close()

    notified_users = [n["user_id"] for n in notifs]
    assert 9711 in notified_users  # Site A supervisor notified
    assert 9713 in notified_users  # hr_superadmin notified
    assert 9712 not in notified_users  # Site B supervisor NOT leaked alert
    assert notified_users.count(9711) == 1  # Idempotent: sent only once
    assert len(audits) == 1 and audits[0]["entity_id"] == tour_id


def test_checkout_with_unscanned_checkpoints_triggers_missed_alert(mobile_attendance_fixture, monkeypatch):
    route_id = _seed_p2_env(
        mobile_attendance_fixture,
        monkeypatch,
        scan_mode="qr",
        require_selfie=0,
    )
    conn = sqlite3.connect(presensi.DB_PATH)
    conn.execute(
        """
        INSERT INTO users (id, name, email, password_hash, role, client_id, site_id, tenant_id, is_active)
        VALUES (9721, 'Spv Checkout', 'spv.co@test.local', 'x', 'supervisor', 9601, ?, 9501, 1)
        """,
        (mobile_attendance_fixture["site_id"],),
    )
    conn.commit()
    conn.close()

    client = mobile_attendance_fixture["app"].test_client()
    headers = _login_mobile(client, mobile_attendance_fixture["email"], mobile_attendance_fixture["password"])
    start_resp = client.post(
        "/api/v1/mobile/patrol/start",
        json={"client_event_id": str(uuid.uuid4()), "route_id": route_id},
        headers=headers,
    )
    assert start_resp.status_code == 200
    tour_id = start_resp.get_json()["data"]["tour"]["id"]

    closed = presensi._close_open_patrol_tours_on_checkout(
        mobile_attendance_fixture["email"],
        mobile_attendance_fixture["today"],
    )
    assert closed == 1

    conn = sqlite3.connect(presensi.DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        tour = dict(conn.execute("SELECT status, missed_alerted_at FROM patrol_tours WHERE id = ?", (tour_id,)).fetchone())
        notif = conn.execute("SELECT * FROM notifications WHERE user_id = 9721").fetchone()
    finally:
        conn.close()
    assert tour["status"] == presensi.PATROL_STATUS_INCOMPLETE
    assert tour["missed_alerted_at"]
    assert notif is not None
