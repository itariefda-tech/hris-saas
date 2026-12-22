from __future__ import annotations

import base64
import io

from PIL import Image

import app as presensi
from tests.test_mobile_api_attendance import _login_mobile, mobile_attendance_fixture  # noqa: F401


def _sample_incident_png_base64() -> str:
    buf = io.BytesIO()
    Image.new("RGB", (48, 48), color=(220, 38, 38)).save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _enable_communication(site_id: int, client_id: int):
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            UPDATE clients
            SET communication_enabled = 1,
                communication_message_limit_per_day = 200,
                communication_attachment_limit_mb = 5
            WHERE id = ?
            """,
            (client_id,),
        )
        conn.execute(
            """
            UPDATE sites
            SET communication_configured = 1,
                communication_enabled = 1,
                communication_message_limit_per_day = 200,
                communication_attachment_limit_mb = 5
            WHERE id = ?
            """,
            (site_id,),
        )
        conn.commit()
    finally:
        conn.close()


def test_mobile_communication_chat_threads_and_incidents(mobile_attendance_fixture, monkeypatch):
    app = mobile_attendance_fixture["app"]
    site_id = mobile_attendance_fixture["site_id"]
    monkeypatch.setattr(presensi, "_communication_owner_feature_enabled", lambda *_a, **_k: True)
    _enable_communication(site_id, 9601)

    with app.test_client() as client:
        headers = _login_mobile(
            client,
            mobile_attendance_fixture["email"],
            mobile_attendance_fixture["password"],
        )

        boot = client.get("/api/v1/mobile/bootstrap", headers=headers)
        assert boot.status_code == 200
        caps = boot.get_json()["data"]["authorization"]["capabilities"]
        assert caps["communication.chat"]["enabled"] is True
        assert caps["communication.incident"]["enabled"] is True

        # 1. Chat rooms
        rooms_res = client.get("/api/v1/mobile/communication/rooms", headers=headers)
        assert rooms_res.status_code == 200, rooms_res.get_data(as_text=True)
        rooms = rooms_res.get_json()["data"]["items"]
        assert len(rooms) >= 1
        room_id = rooms[0]["id"]

        # 2. Create thread in room
        thread_res = client.post(
            "/api/v1/mobile/communication/threads",
            json={"room_id": room_id, "title": "Koordinasi Serah Terima Kunci"},
            headers=headers,
        )
        assert thread_res.status_code == 201, thread_res.get_data(as_text=True)
        thread_id = thread_res.get_json()["data"]["id"]

        threads_list = client.get(f"/api/v1/mobile/communication/rooms/{room_id}/threads", headers=headers)
        assert threads_list.status_code == 200
        assert any(int(t["id"]) == int(thread_id) for t in threads_list.get_json()["data"]["items"])

        # 3. Send message in thread
        send_res = client.post(
            "/api/v1/mobile/communication/messages",
            json={"room_id": room_id, "thread_id": thread_id, "message": "Kunci pos timur sudah diserahkan."},
            headers=headers,
        )
        assert send_res.status_code == 201, send_res.get_data(as_text=True)
        msg_id = send_res.get_json()["data"]["item"]["id"]

        # 4. Read messages filtered by thread
        msgs_res = client.get(
            f"/api/v1/mobile/communication/rooms/{room_id}/messages?thread_id={thread_id}",
            headers=headers,
        )
        assert msgs_res.status_code == 200, msgs_res.get_data(as_text=True)
        msgs = msgs_res.get_json()["data"]["messages"]
        assert len(msgs) == 1
        assert msgs[0]["is_own"] is True
        assert msgs[0]["can_delete"] is True
        assert msgs[0]["sender_name"]

        # 5. Delete own message
        del_res = client.post(
            f"/api/v1/mobile/communication/messages/{msg_id}/delete",
            json={},
            headers=headers,
        )
        assert del_res.status_code == 200, del_res.get_data(as_text=True)

        # 6. Incident report with optional base64 photo
        inc_res = client.post(
            "/api/v1/mobile/communication/incidents",
            json={
                "title": "Lampu Sorot Timur Padam",
                "description": "Lampu area gerbang timur mati saat patroli malam.",
                "photo_base64": _sample_incident_png_base64(),
                "photo_filename": "lampu_timur.png",
            },
            headers=headers,
        )
        assert inc_res.status_code == 201, inc_res.get_data(as_text=True)
        inc_item = inc_res.get_json()["data"]["item"]
        assert inc_item["chat_room_id"] is not None

        inc_list = client.get("/api/v1/mobile/communication/incidents", headers=headers)
        assert inc_list.status_code == 200
        assert any(int(row["id"]) == int(inc_item["id"]) for row in inc_list.get_json()["data"]["items"])
