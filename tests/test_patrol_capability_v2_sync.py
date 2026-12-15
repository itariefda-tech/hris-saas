import io
import json
import sqlite3
from pathlib import Path

import app as presensi
from tests.test_employee_capability_phase3 import _authenticated_client


def _setup_employee_and_patrol_world(tmp_path, monkeypatch):
    actor, emp_user_obj, current_user, client = _authenticated_client(tmp_path, monkeypatch)
    tenant_id = int(actor.tenant_id)
    employee = presensi._employee_for_user(emp_user_obj, only_active=False)
    active_asg = presensi._get_active_assignment(emp_user_obj.id)
    conn = presensi._db_connect()
    try:
        site_id = int(_row["site_id"] if (_row := active_asg) else conn.execute(
            "SELECT id FROM sites WHERE tenant_id = ? ORDER BY id LIMIT 1", (tenant_id,)
        ).fetchone()[0])
        client_id = int(
            conn.execute("SELECT client_id FROM sites WHERE id = ?", (site_id,)).fetchone()[0]
        )
        if active_asg:
            assignment_id = int(active_asg["id"])
        else:
            cur = conn.execute(
                """
                INSERT INTO assignments (tenant_id, employee_id, employee_email, client_id, site_id, start_date, status, created_at)
                VALUES (?, ?, ?, ?, ?, '2026-01-01', 'active', '2026-01-01 00:00:00')
                """,
                (tenant_id, int(employee["id"]), emp_user_obj.email, client_id, site_id),
            )
            assignment_id = int(cur.lastrowid)
        conn.commit()
    finally:
        conn.close()

    monkeypatch.setattr(presensi, "_employee_vertical_addon_enabled", lambda *_a, **_k: True)
    monkeypatch.setattr(
        presensi,
        "_tenant_product_access_context",
        lambda *_a, **_k: {
            "effective_addons": [
                presensi.ADDON_PATROL,
                presensi.ADDON_PATROL_OPS,
                presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE,
            ]
        },
    )
    monkeypatch.setattr(presensi, "_employee_dashboard_enterprise_enabled", lambda *_a, **_k: True)
    monkeypatch.setattr(presensi, "_assignment_working_period_contains", lambda *_a, **_k: True)
    conn = presensi._db_connect()
    try:
        conn.execute(
            "UPDATE assignments SET start_date = '2026-01-01', end_date = NULL, status = 'active' WHERE id = ?",
            (assignment_id,),
        )
        conn.commit()
    finally:
        conn.close()
    emp_user = presensi.User(
        id=int(emp_user_obj.id),
        email=emp_user_obj.email,
        role="employee",
        name=emp_user_obj.name or "Employee",
        tenant_id=tenant_id,
        client_id=client_id,
        site_id=site_id,
    )
    return {
        "actor": actor,
        "employee": employee,
        "emp_user": emp_user,
        "current_user": current_user,
        "client": client,
        "tenant_id": tenant_id,
        "client_id": client_id,
        "site_id": site_id,
        "assignment_id": assignment_id,
    }


def _switch_to(current_user, user):
    current_user["user"] = user


def test_employee_capability_toggles_patrol_guard_tour_and_ops_in_v2_without_cutover(tmp_path, monkeypatch):
    ctx = _setup_employee_and_patrol_world(tmp_path, monkeypatch)
    client = ctx["client"]
    current_user = ctx["current_user"]
    actor = ctx["actor"]
    emp_user = ctx["emp_user"]

    assert presensi._employee_capability_cutover_active(ctx["tenant_id"]) is False

    # Legacy policy OFF before any Employee Capability toggle -> both disabled in V2
    _switch_to(current_user, emp_user)
    before = client.get("/api/employee/dashboard-v2").get_json()["data"]
    if before["capabilities"]["vertical_policy_source"] == "addon_fallback":
        # If test fixture didn't seed a tenant attendance_policy row, verify explicit OFF then ON
        _switch_to(current_user, actor)
        client.post(
            "/api/admin/employee-capabilities/settings",
            json={
                "scope_type": "TENANT",
                "effective_from": "2026-01-01",
                "capabilities": {"patrol.guard_tour": False, "patrol.ops": False},
            },
            headers={"X-CSRF-Token": "csrf-test"},
        )
        _switch_to(current_user, emp_user)
        before = client.get("/api/employee/dashboard-v2").get_json()["data"]
    assert before["capabilities"]["guard_tour"] is False
    assert before["capabilities"]["patrol_ops"] is False
    assert before["nav"]["guardtur"] is False
    assert before["nav"]["patrol"] is False

    # Admin turns ON both patol.guard_tour and patrol.ops in Employee Capability (no cutover)
    _switch_to(current_user, actor)
    save_on = client.post(
        "/api/admin/employee-capabilities/settings",
        json={
            "scope_type": "TENANT",
            "effective_from": "2026-01-01",
            "capabilities": {"patrol.guard_tour": True, "patrol.ops": True},
        },
        headers={"X-CSRF-Token": "csrf-test"},
    )
    assert save_on.status_code == 200
    assert presensi._employee_capability_cutover_active(ctx["tenant_id"]) is False

    # Employee V2 immediately reflects ON across API, facilities, nav, HTML pages, and endpoints
    _switch_to(current_user, emp_user)
    after_on = client.get("/api/employee/dashboard-v2").get_json()["data"]
    assert after_on["capabilities"]["guard_tour"] is True
    assert after_on["capabilities"]["patrol_ops"] is True
    assert after_on["capabilities"]["vertical_policy_source"] == "employee_capability"
    assert after_on["nav"]["guardtur"] is True
    assert after_on["nav"]["patrol"] is True
    facility_keys = {item["key"] for item in after_on["facilities"] if item.get("enabled")}
    assert "guard_mission" in facility_keys
    assert "emergency_command" in facility_keys

    assert client.get("/dashboard/pegawai-enterprise").status_code == 200
    assert client.get("/dashboard/pegawai-enterprise/patrol").status_code == 200
    assert client.get("/dashboard/pegawai-enterprise/guardtur").status_code == 200
    assert client.get("/api/patrol/status").status_code == 200
    assert client.get("/api/patrol_ops/timeline").status_code == 200

    with client.application.test_request_context(headers={"X-Mobile-App-Version": "1.0.0"}):
        mobile_on = presensi._mobile_bootstrap_payload(emp_user, ctx["employee"], ctx["tenant_id"])
    assert mobile_on["authorization"]["capabilities"]["patrol.guard_tour"]["enabled"] is True
    assert mobile_on["authorization"]["capabilities"]["patrol.ops"]["enabled"] is True

    # Admin turns OFF both in Employee Capability
    _switch_to(current_user, actor)
    save_off = client.post(
        "/api/admin/employee-capabilities/settings",
        json={
            "scope_type": "TENANT",
            "effective_from": "2026-01-01",
            "capabilities": {"patrol.guard_tour": False, "patrol.ops": False},
        },
        headers={"X-CSRF-Token": "csrf-test"},
    )
    assert save_off.status_code == 200

    _switch_to(current_user, emp_user)
    after_off = client.get("/api/employee/dashboard-v2").get_json()["data"]
    assert after_off["capabilities"]["guard_tour"] is False
    assert after_off["capabilities"]["patrol_ops"] is False
    assert after_off["nav"]["guardtur"] is False
    assert after_off["nav"]["patrol"] is False
    assert client.get("/dashboard/pegawai-enterprise/guardtur").status_code == 302
    assert client.get("/dashboard/pegawai-enterprise/patrol").status_code == 302
    patrol_api = client.get("/api/patrol/status")
    ops_api = client.get("/api/patrol_ops/timeline")
    assert patrol_api.status_code == 409
    assert patrol_api.get_json()["code"] == "CAPABILITY_DISABLED"
    assert ops_api.status_code == 409
    assert ops_api.get_json()["code"] == "CAPABILITY_DISABLED"


def test_patrol_ops_handover_gate_incident_evidence_real_metrics_and_fields(tmp_path, monkeypatch):
    ctx = _setup_employee_and_patrol_world(tmp_path, monkeypatch)
    client = ctx["client"]
    current_user = ctx["current_user"]
    actor = ctx["actor"]
    emp_user = ctx["emp_user"]

    _switch_to(current_user, actor)
    assert (
        client.post(
            "/api/admin/employee-capabilities/settings",
            json={
                "scope_type": "TENANT",
                "effective_from": "2026-01-01",
                "capabilities": {"patrol.ops": True},
            },
            headers={"X-CSRF-Token": "csrf-test"},
        ).status_code
        == 200
    )

    _switch_to(current_user, emp_user)
    headers = {"X-CSRF-Token": "csrf-test"}

    # 1. Handover with area_condition, pending_issue & checklist
    handover_resp = client.post(
        "/api/patrol_ops/create",
        data={
            "csrf_token": "csrf-test",
            "category": "handover",
            "event_type": "handover",
            "severity": "low",
            "area_condition": "Lobi bersih & aman",
            "pending_issue": "Kunci gudang cadangan dicek",
            "checklist": json.dumps(["HT: Ready", "Senter: Ready"]),
            "note": "Serah terima malam",
            "client_request_id": "req-handover-1",
        },
        headers=headers,
    )
    assert handover_resp.status_code == 200, handover_resp.get_json()

    # 2. Gate IN vehicle (verified via GPS) + Gate OUT visitor without plate
    gate_in = client.post(
        "/api/patrol_ops/create",
        data={
            "csrf_token": "csrf-test",
            "category": "gate",
            "event_type": "vehicle",
            "direction": "in",
            "vehicle_plate": "B1234CD",
            "lat": "-6.2000",
            "lng": "106.8000",
            "note": "Tamu direksi",
            "client_request_id": "req-gate-in-1",
        },
        headers=headers,
    )
    assert gate_in.status_code == 200

    gate_out = client.post(
        "/api/patrol_ops/create",
        data={
            "csrf_token": "csrf-test",
            "category": "gate",
            "event_type": "visitor",
            "direction": "out",
            "visitor_name": "Budi Santoso",
            "note": "Selesai kunjungan",
            "client_request_id": "req-gate-out-1",
        },
        headers=headers,
    )
    assert gate_out.status_code == 200

    # 3. Incident with location + acknowledged/in_progress status update
    inc_resp = client.post(
        "/api/patrol_ops/create",
        data={
            "csrf_token": "csrf-test",
            "category": "incident",
            "event_type": "security",
            "severity": "warning",
            "location": "Gerbang Timur",
            "note": "Lampu sorot mati",
            "client_request_id": "req-inc-1",
        },
        headers=headers,
    )
    assert inc_resp.status_code == 200
    inc_id = inc_resp.get_json()["data"]["id"]

    conn = presensi._db_connect()
    try:
        conn.execute("UPDATE patrol_operational_events SET status = 'reviewed' WHERE id = ?", (inc_id,))
        notes = [r["note"] for r in conn.execute("SELECT note FROM patrol_operational_events ORDER BY id").fetchall()]
        conn.commit()
    finally:
        conn.close()

    assert any("Kondisi area: Lobi bersih & aman" in n and "Pending issue: Kunci gudang cadangan dicek" in n for n in notes)
    assert any("Visitor/Driver: Budi Santoso" in n for n in notes)
    assert any("Lokasi: Gerbang Timur" in n for n in notes)

    # 4. Evidence PDF + Evidence image
    pdf_resp = client.post(
        "/api/patrol_ops/create",
        data={
            "csrf_token": "csrf-test",
            "category": "activity",
            "event_type": "evidence",
            "severity": "low",
            "note": "BA serah terima",
            "photo": (io.BytesIO(b"%PDF-1.4 sample"), "berita-acara.pdf", "application/pdf"),
            "client_request_id": "req-ev-pdf-1",
        },
        content_type="multipart/form-data",
        headers=headers,
    )
    assert pdf_resp.status_code == 200

    img_resp = client.post(
        "/api/patrol_ops/create",
        data={
            "csrf_token": "csrf-test",
            "category": "activity",
            "event_type": "evidence",
            "severity": "low",
            "note": "Foto gerbang",
            "photo": (io.BytesIO(b"\x89PNG\r\n\x1a\nfake"), "gerbang.png", "image/png"),
            "client_request_id": "req-ev-img-1",
        },
        content_type="multipart/form-data",
        headers=headers,
    )
    assert img_resp.status_code == 200

    timeline_json = client.get("/api/patrol_ops/timeline").get_json()
    assert timeline_json["ok"] is True
    summary = timeline_json["summary"]
    assert summary["gate_in"] == 1
    assert summary["gate_out"] == 1
    assert summary["gate_verified"] == 1
    assert summary["incident_progress"] == 1
    assert summary["photo_count"] == 1
    assert summary["document_count"] == 1
    assert summary["video_count"] == 0

    gate_html = client.get("/dashboard/pegawai-enterprise/patrol/gate").get_data(as_text=True)
    assert 'data-v2-ops-kpi="gate_in">1<' in gate_html
    assert 'data-v2-ops-kpi="gate_out">1<' in gate_html
    assert 'data-v2-ops-kpi="gate_verified">1<' in gate_html
    incident_html = client.get("/dashboard/pegawai-enterprise/patrol/incident").get_data(as_text=True)
    assert 'data-v2-ops-kpi="incident_progress">1<' in incident_html
    evidence_html = client.get("/dashboard/pegawai-enterprise/patrol/evidence").get_data(as_text=True)
    assert 'data-v2-ops-kpi="photo_count">1<' in evidence_html
    assert 'data-v2-ops-kpi="document_count">1<' in evidence_html


def test_guard_tour_start_binding_scan_area_checks_note_and_missed_progress(tmp_path, monkeypatch):
    pages_js = Path("static/js/employee_v2_pages.js").read_text(encoding="utf-8")
    assert 'if (G) qs("[data-v2-patrol-start]")?.addEventListener("click", startPatrol);' in pages_js
    assert 'if (O) qs("[data-v2-patrol-start]")' not in pages_js

    ctx = _setup_employee_and_patrol_world(tmp_path, monkeypatch)
    client = ctx["client"]
    current_user = ctx["current_user"]
    actor = ctx["actor"]
    emp_user = ctx["emp_user"]

    _switch_to(current_user, actor)
    assert (
        client.post(
            "/api/admin/employee-capabilities/settings",
            json={
                "scope_type": "TENANT",
                "effective_from": "2026-01-01",
                "capabilities": {"patrol.guard_tour": True},
            },
            headers={"X-CSRF-Token": "csrf-test"},
        ).status_code
        == 200
    )

    today = presensi._today_key()
    conn = presensi._db_connect()
    try:
        cur = conn.execute(
            """
            INSERT INTO patrol_routes (client_id, site_id, name, scan_mode, strict_mode, require_selfie, require_gps, min_scan_interval_seconds, is_active, created_at)
            VALUES (?, ?, 'Rute Audit V2', 'qr', 1, 0, 0, 0, 1, '2026-01-01 00:00:00')
            """,
            (ctx["client_id"], ctx["site_id"]),
        )
        route_id = int(cur.lastrowid)
        conn.execute(
            """
            INSERT INTO patrol_checkpoints (route_id, site_id, sequence_no, name, qr_code, radius_meters, is_active, created_at)
            VALUES (?, ?, 1, 'Pos 1', 'QR-POS-1', 50, 1, '2026-01-01 00:00:00'),
                   (?, ?, 2, 'Pos 2', 'QR-POS-2', 50, 1, '2026-01-01 00:00:00')
            """,
            (route_id, ctx["site_id"], route_id, ctx["site_id"]),
        )
        conn.execute(
            """
            INSERT INTO attendance (employee_email, action, method, date, time, created_at)
            VALUES (?, 'checkin', 'gps', ?, ?, ?)
            """,
            (emp_user.email, today, f"{today} 07:00:00", f"{today} 07:00:00"),
        )
        conn.commit()
    finally:
        conn.close()

    _switch_to(current_user, emp_user)
    start_resp = client.post(
        "/api/patrol/start",
        data={"csrf_token": "csrf-test", "route_id": str(route_id)},
        headers={"X-CSRF-Token": "csrf-test"},
    )
    assert start_resp.status_code == 200
    start_data = start_resp.get_json()["data"]
    tour_id = start_data["tour"]["id"]
    scan_proof = start_data["scan_proof"]["value"]

    scan_resp = client.post(
        "/api/patrol/scan",
        data={
            "csrf_token": "csrf-test",
            "tour_id": str(tour_id),
            "method": "qr",
            "scan_data": "QR-POS-1",
            "scan_proof": scan_proof,
            "note": "Gerbang timur aman terkunci",
            "area_checks": json.dumps(["Aman: Check", "Lampu: On"]),
            "client_request_id": "scan-audit-1",
        },
        headers={"X-CSRF-Token": "csrf-test"},
    )
    assert scan_resp.status_code == 200
    status_after_scan = scan_resp.get_json()["data"]
    assert status_after_scan["checkpoints"][0]["note"] == "Gerbang timur aman terkunci"
    assert status_after_scan["checkpoints"][0]["checklist"] == ["Aman: Check", "Lampu: On"]
    assert status_after_scan["progress"]["completed"] == 1
    assert status_after_scan["progress"]["pending"] == 1
    assert status_after_scan["progress"]["missed"] == 0

    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO attendance (employee_email, action, method, date, time, created_at)
            VALUES (?, 'checkout', 'gps', ?, ?, ?)
            """,
            (emp_user.email, today, f"{today} 16:00:00", f"{today} 16:00:00"),
        )
        conn.commit()
    finally:
        conn.close()

    after_checkout = client.get("/api/patrol/status").get_json()["data"]
    assert after_checkout["progress"]["missed"] == 1
