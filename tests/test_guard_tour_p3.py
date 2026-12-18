from __future__ import annotations

import sqlite3
import uuid

import app as presensi
from tests.test_guard_tour_p2 import _enable_patrol_addons, _web_login_session
from tests.test_mobile_api_attendance import _login_mobile, mobile_attendance_fixture  # noqa: F401
from tests.test_mobile_guard_tour_p1 import _set_guard_tour_cap


def _seed_admin_and_client(mobile_attendance_fixture, monkeypatch):
    _enable_patrol_addons(monkeypatch)
    _set_guard_tour_cap(True)
    site_id = mobile_attendance_fixture["site_id"]
    conn = sqlite3.connect(presensi.DB_PATH)
    try:
        conn.execute(
            """
            INSERT INTO users (id, name, email, password_hash, role, tier, client_id, site_id, tenant_id, is_active)
            VALUES
                (9731, 'Admin P3', 'admin.p3@test.local', ?, 'hr_superadmin', 'enterprise', 9601, ?, 9501, 1),
                (9732, 'Client P3', 'client.p3@test.local', ?, 'client_admin', 'pro', 9601, ?, 9501, 1)
            """,
            (
                presensi._generate_password_hash("Admin-P3-123!"),
                site_id,
                presensi._generate_password_hash("Client-P3-123!"),
                site_id,
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return site_id


def test_setup_request_domain_separation_and_admin_approval_without_leave_pollution(
    mobile_attendance_fixture, monkeypatch
):
    site_id = _seed_admin_and_client(mobile_attendance_fixture, monkeypatch)
    client = mobile_attendance_fixture["app"].test_client()

    # Seed an unrelated annual leave pending row -> must NEVER show up in guard tour setup approval
    presensi._create_leave_request(
        employee_email=mobile_attendance_fixture["email"],
        employee_id=9901,
        employee_user_id=9801,
        assignment_id=99991,
        client_id=9601,
        site_id=site_id,
        leave_type="annual",
        date_from="2026-12-20",
        date_to="2026-12-21",
        reason="Cuti tahunan biasa",
        attachment=None,
        attachment_path=None,
    )

    _web_login_session(
        client,
        user_id=9801,
        email=mobile_attendance_fixture["email"],
        role="employee",
        site_id=site_id,
        tier="pro",
    )
    req_resp = client.post(
        "/api/employee/guard_tour/setup/request",
        headers={"X-CSRF-Token": "csrf-p2-9801"},
        json={
            "setup_action": "route",
            "route_name": "Rute Baru P3",
            "checkpoint_name": "CP Awal P3",
            "scan_mode": "qr",
            "require_selfie": False,
            "require_gps": False,
            "rounds_per_shift": 3,
            "round_interval_minutes": 8,
            "sla_window_minutes": 25,
            "notes": "Mohon acc rute baru",
        },
    )
    assert req_resp.status_code == 200
    setup_req_id = req_resp.get_json()["data"]["id"]
    my_requests = client.get("/api/employee/guard_tour/setup/requests")
    assert my_requests.status_code == 200
    assert my_requests.get_json()["data"]["items"][0]["id"] == setup_req_id
    assert my_requests.get_json()["data"]["items"][0]["status"] == "pending"

    # Confirm leave_requests was NOT polluted
    conn = sqlite3.connect(presensi.DB_PATH)
    try:
        leave_guard_count = conn.execute(
            "SELECT COUNT(1) FROM leave_requests WHERE leave_type = 'guard_tour_setup'"
        ).fetchone()[0]
        assert leave_guard_count == 0
    finally:
        conn.close()

    # Admin sees ONLY the Guard Tour setup request, NOT annual leave
    _web_login_session(client, user_id=9731, email="admin.p3@test.local", role="hr_superadmin", site_id=site_id)
    perms = client.get(f"/api/admin/guard_tour/permissions?site_id={site_id}").get_json()["data"]["pending"]
    assert len(perms) == 1
    assert perms[0]["id"] == setup_req_id
    assert perms[0]["source_table"] == "guard_tour_setup_requests"

    # Admin approves via dedicated setup decision endpoint
    decide = client.post(
        f"/api/admin/guard_tour/setup/requests/{setup_req_id}/decision",
        headers={"X-CSRF-Token": "csrf-p2-9731"},
        json={"action": "approve", "note": "OK disetujui"},
    )
    assert decide.status_code == 200
    assert decide.get_json()["data"]["status"] == "approved"

    conn = sqlite3.connect(presensi.DB_PATH)
    try:
        route_row = conn.execute("SELECT require_selfie, rounds_per_shift, round_interval_minutes, sla_window_minutes FROM patrol_routes WHERE name = 'Rute Baru P3' AND is_active = 1").fetchone()
        cp_row = conn.execute("SELECT id FROM patrol_checkpoints WHERE name = 'CP Awal P3' AND is_active = 1").fetchone()
        assert route_row is not None and int(route_row[0]) == 0
        assert tuple(map(int, route_row[1:])) == (3, 8, 25)
        assert cp_row is not None
    finally:
        conn.close()


def test_admin_full_route_checkpoint_crud_shift_nfc_bind_and_qr_pdf(
    mobile_attendance_fixture, monkeypatch
):
    site_id = _seed_admin_and_client(mobile_attendance_fixture, monkeypatch)
    client = mobile_attendance_fixture["app"].test_client()
    _web_login_session(client, user_id=9731, email="admin.p3@test.local", role="hr_superadmin", site_id=site_id)

    # Create route assigned to shift 9881 + initial checkpoint
    r_create = client.post(
        "/api/admin/guard_tour/setup/route",
        headers={"X-CSRF-Token": "csrf-p2-9731"},
        json={
            "site_id": site_id,
            "route_mode": "new",
            "route_name": "Rute CRUD P3",
            "shift_id": 9881,
            "scan_mode": "nfc",
            "require_selfie": False,
            "require_gps": False,
            "rounds_per_shift": 2,
            "initial_checkpoint_name": "CP 1",
        },
    )
    assert r_create.status_code == 200
    setup_data = r_create.get_json()["data"]["setup"]
    route_id = setup_data["route"]["id"]
    assert setup_data["route"]["shift_id"] == 9881
    assert any(s["id"] == 9881 for s in setup_data["shifts"])

    # Add CP 2 and CP 3
    for cp_name in ("CP 2", "CP 3"):
        res = client.post(
            "/api/admin/guard_tour/setup/checkpoints/create",
            headers={"X-CSRF-Token": "csrf-p2-9731"},
            json={"site_id": site_id, "route_id": route_id, "checkpoint_name": cp_name},
        )
        assert res.status_code == 200
    cps = res.get_json()["data"]["setup"]["checkpoints"]
    assert [c["nama"] for c in cps] == ["CP 1", "CP 2", "CP 3"]
    cp1_id, cp2_id, cp3_id = [c["id"] for c in cps]

    # Reorder checkpoints: CP 3, CP 1, CP 2
    reordered = client.post(
        "/api/admin/guard_tour/setup/checkpoints/reorder",
        headers={"X-CSRF-Token": "csrf-p2-9731"},
        json={"route_id": route_id, "checkpoint_ids": [cp3_id, cp1_id, cp2_id]},
    )
    assert reordered.status_code == 200
    assert [c["nama"] for c in reordered.get_json()["data"]["setup"]["checkpoints"]] == ["CP 3", "CP 1", "CP 2"]

    # Update single checkpoint name & bind physical NFC UID via Admin and Mobile
    upd = client.post(
        f"/api/admin/guard_tour/setup/checkpoints/{cp1_id}/update",
        headers={"X-CSRF-Token": "csrf-p2-9731"},
        json={"name": "CP 1 Updated"},
    )
    assert upd.status_code == 200
    assert any(c["nama"] == "CP 1 Updated" for c in upd.get_json()["data"]["setup"]["checkpoints"])

    bind1 = client.post(
        f"/api/admin/guard_tour/setup/checkpoints/{cp1_id}/bind-nfc",
        headers={"X-CSRF-Token": "csrf-p2-9731"},
        json={"nfc_uid": "04:A1:B2:C3:D4:E5"},
    )
    assert bind1.status_code == 200
    assert any(c["nfc_tag"] == "04:A1:B2:C3:D4:E5" for c in bind1.get_json()["data"]["setup"]["checkpoints"])

    # Mobile Kotlin bind-nfc: employee forbidden (403), admin/supervisor succeeds, duplicate UID rejected (409)
    mobile_client = mobile_attendance_fixture["app"].test_client()
    emp_headers = _login_mobile(mobile_client, mobile_attendance_fixture["email"], mobile_attendance_fixture["password"])
    emp_bind = mobile_client.post(
        f"/api/v1/mobile/patrol/checkpoints/{cp2_id}/bind-nfc",
        json={"nfc_uid": "04:FF:EE:DD:CC:BB"},
        headers=emp_headers,
    )
    assert emp_bind.status_code == 403

    admin_headers = _login_mobile(mobile_client, "admin.p3@test.local", "Admin-P3-123!")
    dup_bind = mobile_client.post(
        f"/api/v1/mobile/patrol/checkpoints/{cp2_id}/bind-nfc",
        json={"nfc_uid": "04:A1:B2:C3:D4:E5"},
        headers=admin_headers,
    )
    assert dup_bind.status_code == 409
    ok_bind = mobile_client.post(
        f"/api/v1/mobile/patrol/checkpoints/{cp2_id}/bind-nfc",
        json={"nfc_uid": "04:FF:EE:DD:CC:BB"},
        headers=admin_headers,
    )
    assert ok_bind.status_code == 200
    assert ok_bind.get_json()["data"]["checkpoint"]["nfc_tag"] == "04:FF:EE:DD:CC:BB"

    # Delete single checkpoint & verify re-sequence
    del_cp = client.post(
        f"/api/admin/guard_tour/setup/checkpoints/{cp2_id}/delete",
        headers={"X-CSRF-Token": "csrf-p2-9731"},
        json={},
    )
    assert del_cp.status_code == 200
    remaining = del_cp.get_json()["data"]["setup"]["checkpoints"]
    assert [c["urutan"] for c in remaining] == [1, 2]

    # Batch QR Sticker PDF endpoint (Admin & Client)
    pdf_resp = client.get(f"/api/admin/guard_tour/routes/{route_id}/qr-pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.mimetype == "application/pdf"
    assert pdf_resp.data.startswith(b"%PDF-")

    _web_login_session(client, user_id=9732, email="client.p3@test.local", role="client_admin", site_id=site_id, tier="pro")
    client_pdf = client.get(f"/api/client/patrol/routes/{route_id}/qr-pdf")
    assert client_pdf.status_code == 200
    assert client_pdf.data.startswith(b"%PDF-")

    # Update & deactivate single route via Admin
    _web_login_session(client, user_id=9731, email="admin.p3@test.local", role="hr_superadmin", site_id=site_id)
    r_upd = client.post(
        f"/api/admin/guard_tour/setup/routes/{route_id}/update",
        headers={"X-CSRF-Token": "csrf-p2-9731"},
        json={"route_name": "Rute CRUD Edited", "scan_mode": "qr", "rounds_per_shift": 4},
    )
    assert r_upd.status_code == 200
    assert r_upd.get_json()["data"]["setup"]["route"]["name"] == "Rute CRUD Edited"
    assert r_upd.get_json()["data"]["setup"]["route"]["rounds_per_shift"] == 4

    r_del = client.post(
        f"/api/admin/guard_tour/setup/routes/{route_id}/delete",
        headers={"X-CSRF-Token": "csrf-p2-9731"},
        json={},
    )
    assert r_del.status_code == 200
    assert all(r["id"] != route_id for r in r_del.get_json()["data"]["setup"]["routes"])


def test_dynamic_checkpoint_limit_scales_by_tenant_package(mobile_attendance_fixture, monkeypatch):
    site_id = mobile_attendance_fixture["site_id"]
    # Default/basic -> 30
    monkeypatch.setattr(presensi, "_tenant_product_access_context", lambda *_a, **_k: {"effective_addons": [presensi.ADDON_PATROL]})
    assert presensi._patrol_checkpoint_limit_for_site(site_id, 9601, tenant_id=9501) == 30

    # Pro+ -> 60
    monkeypatch.setattr(
        presensi,
        "_tenant_product_access_context",
        lambda *_a, **_k: {"effective_addons": [presensi.ADDON_PATROL], "plan_code": "pro_plus"},
    )
    assert presensi._patrol_checkpoint_limit_for_site(site_id, 9601, tenant_id=9501) == 60

    # Enterprise -> 120
    monkeypatch.setattr(
        presensi,
        "_tenant_product_access_context",
        lambda *_a, **_k: {"effective_addons": [presensi.ADDON_PATROL, presensi.ADDON_ENTERPRISE_TIER]},
    )
    assert presensi._patrol_checkpoint_limit_for_site(site_id, 9601, tenant_id=9501) == 120
