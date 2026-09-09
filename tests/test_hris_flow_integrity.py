import io
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


@pytest.fixture()
def flow_db(tmp_path, monkeypatch):
    db_path = tmp_path / "flow.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-flow")
    presensi._init_db()
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            INSERT INTO clients (
                id, name, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, created_at
            ) VALUES (1, 'Client A', 'Jakarta', 'client@test.local', '021',
                'PIC', 'Ops', '0812', '2026-05-01 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO sites (id, client_id, name, is_active, created_at)
            VALUES (10, 1, 'Site A', 1, '2026-05-01 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO clients (
                id, name, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, created_at
            ) VALUES (2, 'Client B', 'Bandung', 'clientb@test.local', '022',
                'PIC B', 'Ops', '0813', '2026-05-01 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO sites (id, client_id, name, is_active, created_at)
            VALUES (20, 2, 'Site B', 1, '2026-05-01 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO users (id, email, name, role, password_hash, is_active, tier, created_at)
            VALUES
                (100, 'emp@test.local', 'Employee', 'employee', 'x', 1, 'enterprise', '2026-05-01 08:00:00'),
                (200, 'admin@test.local', 'Admin', 'hr_superadmin', 'x', 1, 'enterprise', '2026-05-01 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO employees (
                id, nik, name, email, no_hp, address, gender, status_nikah,
                is_active, site_id, client_id, branch_id, created_at
            ) VALUES (300, 'NIK300', 'Employee', 'emp@test.local', '0812',
                'Jakarta', 'L', 'single', 1, 10, 1, 10, '2026-05-01 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO assignments (
                id, employee_user_id, client_id, site_id, branch_id,
                start_date, status, created_at
            ) VALUES (400, 100, 1, 10, 10, '2026-05-01', 'ACTIVE', '2026-05-01 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO assignments (
                id, employee_user_id, client_id, site_id, branch_id,
                start_date, status, created_at
            ) VALUES (401, 100, 2, 20, 20, '2026-05-01', 'ENDED', '2026-05-01 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO patrol_routes (
                id, client_id, site_id, name, scan_mode, strict_mode, is_active, created_at
            ) VALUES (500, 1, 10, 'Route A', 'nfc', 1, 1, '2026-05-01 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO patrol_checkpoints (
                id, route_id, site_id, sequence_no, sequence_order, name, nfc_tag,
                latitude, longitude, radius_meters, is_active, created_at
            ) VALUES
                (501, 500, 10, 1, 1, 'CP 1', 'CP1', 0, 0, 50, 1, '2026-05-01 08:00:00'),
                (502, 500, 10, 2, 2, 'CP 2', 'CP2', 0, 0, 50, 1, '2026-05-01 08:00:00')
            """
        )
        conn.commit()
    finally:
        conn.close()
    return db_path


def test_admin_guard_tour_setup_is_server_endpoint_for_route_and_checkpoint(flow_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-flow")
    presensi._set_global_addons([presensi.ADDON_PATROL])
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user"] = {
                "id": 200,
                "email": "admin@test.local",
                "role": "hr_superadmin",
                "name": "Admin",
                "tier": "enterprise",
            }
            sess["csrf_token"] = "csrf-admin-guard-tour"
        headers = {"X-CSRF-Token": "csrf-admin-guard-tour"}

        clients_payload = client.get("/api/clients").get_json()
        assert clients_payload["ok"] is True
        assert {item["id"] for item in clients_payload["data"]} >= {1, 2}
        sites_payload = client.get("/api/sites?client_id=1").get_json()
        assert sites_payload["ok"] is True
        assert [item["id"] for item in sites_payload["data"]] == [10]

        route_response = client.post(
            "/api/admin/guard_tour/setup/route",
            json={
                "site_id": 10,
                "route_name": "Server Route Admin",
                "scan_mode": "qr",
                "require_gps": True,
                "require_selfie": True,
                "strict_mode": True,
                "min_scan_interval_seconds": 30,
            },
            headers=headers,
        )
        assert route_response.status_code == 200
        route_payload = route_response.get_json()
        assert route_payload["ok"] is True
        assert route_payload["data"]["setup"]["route"]["name"] == "Server Route Admin"
        assert route_payload["data"]["setup"]["route"]["require_gps"] is True
        assert route_payload["data"]["setup"]["route"]["strict_mode"] is True

        new_route_response = client.post(
            "/api/admin/guard_tour/setup/route",
            json={
                "site_id": 10,
                "route_mode": "new",
                "route_name": "Server Route Dua",
                "scan_mode": "nfc",
                "require_gps": False,
                "require_selfie": False,
                "strict_mode": False,
                "min_scan_interval_seconds": 15,
            },
            headers=headers,
        )
        assert new_route_response.status_code == 200
        new_route_payload = new_route_response.get_json()
        new_route_id = new_route_payload["data"]["setup"]["route"]["id"]
        assert new_route_payload["data"]["setup"]["route"]["name"] == "Server Route Dua"
        assert len(new_route_payload["data"]["setup"]["routes"]) == 2

        checkpoint_response = client.post(
            "/api/admin/guard_tour/setup/checkpoints/create",
            json={
                "site_id": 10,
                "route_id": 500,
                "checkpoint_name": "Server Checkpoint Admin",
                "latitude": "-6.2",
                "longitude": "106.8",
                "radius_meters": "45",
            },
            headers=headers,
        )
        assert checkpoint_response.status_code == 200
        checkpoint_payload = checkpoint_response.get_json()
        assert checkpoint_payload["ok"] is True
        assert checkpoint_payload["data"]["setup"]["checkpoint_count"] == 3
        assert any(
            item["nama"] == "Server Checkpoint Admin" and item["marker_value"]
            for item in checkpoint_payload["data"]["setup"]["checkpoints"]
        )

        dashboard_payload = client.get("/api/admin/guard_tour/dashboard?site_id=10&route_id=500").get_json()
        assert dashboard_payload["ok"] is True
        assert dashboard_payload["data"]["setup"]["route"]["name"] == "Server Route Admin"
        assert any(item["id"] == new_route_id for item in dashboard_payload["data"]["setup"]["routes"])
        assert all("latitude" not in item for item in dashboard_payload["data"]["setup"]["routes"])
        assert all("longitude" not in item for item in dashboard_payload["data"]["setup"]["routes"])
        assert all("radius_meters" not in item for item in dashboard_payload["data"]["setup"]["routes"])
        assert any(
            item["nama"] == "Server Checkpoint Admin"
            for item in dashboard_payload["data"]["setup"]["checkpoints"]
        )

        leave_id = presensi._create_leave_request(
            employee_email="emp@test.local",
            employee_id=300,
            employee_user_id=100,
            assignment_id=400,
            client_id=1,
            site_id=10,
            leave_type="izin_terlambat",
            date_from="2026-05-02",
            date_to="2026-05-02",
            reason="Permission dari Employee v2",
            attachment=None,
            attachment_path=None,
        )
        permissions_payload = client.get("/api/admin/guard_tour/permissions?site_id=10").get_json()
        assert permissions_payload["ok"] is True
        assert any(item["id"] == leave_id for item in permissions_payload["data"]["pending"])
        approve_response = client.post(
            "/api/leave/approve",
            json={"id": leave_id, "action": "approve", "note": "Approved from Guard Tour admin"},
            headers=headers,
        )
        assert approve_response.status_code == 200

    conn = sqlite3.connect(flow_db)
    try:
        route = conn.execute(
            "SELECT name, scan_mode, strict_mode, require_gps, min_scan_interval_seconds FROM patrol_routes WHERE id = 500"
        ).fetchone()
        assert route == ("Server Route Admin", "qr", 1, 1, 30)
        route_count = conn.execute("SELECT COUNT(*) FROM patrol_routes WHERE site_id = 10").fetchone()[0]
        assert route_count == 2
        checkpoint = conn.execute(
            "SELECT name, qr_code, latitude, longitude, radius_meters FROM patrol_checkpoints WHERE name = 'Server Checkpoint Admin'"
        ).fetchone()
        assert checkpoint[0] == "Server Checkpoint Admin"
        assert checkpoint[1]
        assert checkpoint[2:] == (-6.2, 106.8, 45)
        leave_status = conn.execute("SELECT status FROM leave_requests WHERE id = ?", (leave_id,)).fetchone()[0]
        assert leave_status == "approved"
    finally:
        conn.close()


def test_guard_tour_setup_reset_is_site_scoped_and_allows_empty_routes(flow_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-flow")
    presensi._set_global_addons([presensi.ADDON_PATROL])
    conn = sqlite3.connect(flow_db)
    try:
        conn.execute(
            """
            INSERT INTO patrol_routes (
                id, client_id, site_id, name, scan_mode, strict_mode, is_active, created_at
            ) VALUES (600, 2, 20, 'Route B', 'qr', 0, 1, '2026-05-01 08:00:00')
            """
        )
        conn.commit()
    finally:
        conn.close()
    pending_setup_id = presensi._create_leave_request(
        employee_email="emp@test.local",
        employee_id=300,
        employee_user_id=100,
        assignment_id=400,
        client_id=1,
        site_id=10,
        leave_type="guard_tour_setup",
        date_from="2026-05-03",
        date_to="2026-05-03",
        reason='[Guard Tour Setup] {"kind":"guard_tour_setup","setup_action":"route","route_name":"Reset Pending","checkpoint_name":"CP Pending"}',
        attachment=None,
        attachment_path=None,
    )
    approved_setup_id = presensi._create_leave_request(
        employee_email="emp@test.local",
        employee_id=300,
        employee_user_id=100,
        assignment_id=400,
        client_id=1,
        site_id=10,
        leave_type="guard_tour_setup",
        date_from="2026-05-04",
        date_to="2026-05-04",
        reason='[Guard Tour Setup] {"kind":"guard_tour_setup","setup_action":"checkpoint","route_id":500,"checkpoint_name":"CP Approved"}',
        attachment=None,
        attachment_path=None,
    )
    conn = sqlite3.connect(flow_db)
    try:
        conn.execute("UPDATE leave_requests SET status = 'approved' WHERE id = ?", (approved_setup_id,))
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user"] = {
                "id": 200,
                "email": "admin@test.local",
                "role": "hr_superadmin",
                "name": "Admin",
                "tier": "enterprise",
            }
            sess["csrf_token"] = "csrf-admin-guard-tour"
        headers = {"X-CSRF-Token": "csrf-admin-guard-tour"}

        reset_response = client.post(
            "/api/admin/guard_tour/setup/routes/reset",
            json={"site_id": 10},
            headers=headers,
        )
        assert reset_response.status_code == 200
        reset_payload = reset_response.get_json()
        assert reset_payload["ok"] is True
        assert reset_payload["reset"]["routes_reset"] == 1
        assert reset_payload["reset"]["setup_requests_reset"] == 2
        assert reset_payload["data"]["setup"]["route"]["id"] is None
        assert reset_payload["data"]["setup"]["routes"] == []
        assert reset_payload["data"]["setup"]["checkpoint_count"] == 0

    conn = sqlite3.connect(flow_db)
    try:
        active_site_10 = conn.execute(
            "SELECT COUNT(*) FROM patrol_routes WHERE site_id = 10 AND is_active = 1"
        ).fetchone()[0]
        active_site_20 = conn.execute(
            "SELECT COUNT(*) FROM patrol_routes WHERE site_id = 20 AND is_active = 1"
        ).fetchone()[0]
        active_cp_10 = conn.execute(
            "SELECT COUNT(*) FROM patrol_checkpoints WHERE site_id = 10 AND is_active = 1"
        ).fetchone()[0]
        assert active_site_10 == 0
        assert active_site_20 == 1
        assert active_cp_10 == 0
        setup_statuses = {
            row[0]: row[1]
            for row in conn.execute(
                "SELECT id, status FROM leave_requests WHERE id IN (?, ?)",
                (pending_setup_id, approved_setup_id),
            ).fetchall()
        }
        assert setup_statuses == {
            pending_setup_id: "cancelled",
            approved_setup_id: "cancelled",
        }
    finally:
        conn.close()


def test_guard_tour_setup_requests_can_repeat_same_day(flow_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-flow")
    presensi._set_global_addons([presensi.ADDON_PATROL])
    presensi.create_app().config.update(TESTING=True)

    first_id = presensi._create_leave_request(
        employee_email="emp@test.local",
        employee_id=300,
        employee_user_id=100,
        assignment_id=400,
        client_id=1,
        site_id=10,
        leave_type="guard_tour_setup",
        date_from="2026-05-02",
        date_to="2026-05-02",
        reason='[Guard Tour Setup] {"kind":"guard_tour_setup","setup_action":"route"}',
        attachment=None,
        attachment_path=None,
    )
    second_id = presensi._create_leave_request(
        employee_email="emp@test.local",
        employee_id=300,
        employee_user_id=100,
        assignment_id=400,
        client_id=1,
        site_id=10,
        leave_type="guard_tour_setup",
        date_from="2026-05-02",
        date_to="2026-05-02",
        reason='[Guard Tour Setup] {"kind":"guard_tour_setup","setup_action":"checkpoint"}',
        attachment=None,
        attachment_path=None,
    )

    assert first_id != second_id


def test_guard_tour_setup_approval_applies_and_leaves_pending(flow_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-flow")
    presensi._set_global_addons([presensi.ADDON_PATROL])
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    setup_reason = (
        '[Guard Tour Setup] {"kind":"guard_tour_setup","setup_action":"route",'
        '"route_name":"Route Approval","checkpoint_name":"CP Approval",'
        '"scan_mode":"qr","require_selfie":1,"require_gps":0,"strict_mode":0,'
        '"min_scan_interval_seconds":45,"radius_meters":"35"}'
    )
    leave_id = presensi._create_leave_request(
        employee_email="emp@test.local",
        employee_id=300,
        employee_user_id=100,
        assignment_id=400,
        client_id=1,
        site_id=10,
        leave_type="guard_tour_setup",
        date_from="2026-05-02",
        date_to="2026-05-02",
        reason=setup_reason,
        attachment=None,
        attachment_path=None,
    )

    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user"] = {
                "id": 200,
                "email": "admin@test.local",
                "role": "hr_superadmin",
                "name": "Admin",
                "tier": "enterprise",
            }
            sess["csrf_token"] = "csrf-admin-guard-tour"
        response = client.post(
            "/api/leave/approve",
            json={"id": leave_id, "action": "approve", "note": "OK"},
            headers={"X-CSRF-Token": "csrf-admin-guard-tour"},
        )
        assert response.status_code == 200
        assert response.get_json()["ok"] is True
        permissions_payload = client.get("/api/admin/guard_tour/permissions?site_id=10").get_json()
        assert not any(item["id"] == leave_id for item in permissions_payload["data"]["pending"])

    conn = sqlite3.connect(flow_db)
    conn.row_factory = sqlite3.Row
    try:
        status = conn.execute("SELECT status FROM leave_requests WHERE id = ?", (leave_id,)).fetchone()[0]
        route = conn.execute("SELECT id FROM patrol_routes WHERE name = 'Route Approval' AND is_active = 1").fetchone()
        checkpoint = conn.execute("SELECT id FROM patrol_checkpoints WHERE name = 'CP Approval' AND is_active = 1").fetchone()
        assert status == "approved"
        assert route is not None
        assert checkpoint is not None
        assert presensi._approved_leave_for_user_date(100, "2026-05-02") is None
        assert presensi._attendance_leave_context(
            conn,
            employee_id=300,
            employee_user_id=100,
            employee_email="emp@test.local",
            work_date="2026-05-02",
        ) is None
        assert presensi._leave_active_for_email_date_with_conn(
            conn, "emp@test.local", "2026-05-02"
        ) is False
    finally:
        conn.close()


def test_leave_uses_assignment_relation_and_locks_final_status(flow_db):
    leave_id = presensi._create_leave_request(
        employee_email="emp@test.local",
        employee_id=300,
        employee_user_id=100,
        assignment_id=400,
        client_id=1,
        site_id=10,
        leave_type="izin",
        date_from="2026-05-01",
        date_to="2026-05-01",
        reason="Keperluan keluarga",
        attachment=None,
        attachment_path=None,
    )
    admin = presensi.User(id=200, email="admin@test.local", role="hr_superadmin")

    record = presensi._get_leave_request_by_id(leave_id)
    assert record["employee_id"] == 300
    assert record["assignment_id"] == 400
    assert record["site_id"] == 10

    assert presensi._update_leave_request_status(leave_id, "approved", admin, None) is True
    assert presensi._update_leave_request_status(leave_id, "rejected", admin, "late") is False

    approved = presensi._get_leave_request_by_id(leave_id)
    assert approved["status"] == "approved"
    assert approved["approved_by_id"] == 200
    assert approved["approved_by_role"] == "hr_superadmin"


def test_duplicate_leave_request_is_rejected_atomically(flow_db):
    kwargs = dict(
        employee_email="emp@test.local",
        employee_id=300,
        employee_user_id=100,
        assignment_id=400,
        client_id=1,
        site_id=10,
        leave_type="izin",
        date_from="2026-05-02",
        date_to="2026-05-02",
        reason="Keperluan keluarga",
        attachment=None,
        attachment_path=None,
    )
    presensi._create_leave_request(**kwargs)
    with pytest.raises(presensi.DuplicateSubmissionError):
        presensi._create_leave_request(**kwargs)


def test_leave_snapshot_survives_employee_reassignment(flow_db):
    leave_id = presensi._create_leave_request(
        employee_email="emp@test.local",
        employee_id=300,
        employee_user_id=100,
        assignment_id=400,
        client_id=1,
        site_id=10,
        leave_type="izin",
        date_from="2026-05-03",
        date_to="2026-05-03",
        reason="Urusan keluarga",
        attachment=None,
        attachment_path=None,
    )
    conn = sqlite3.connect(flow_db)
    try:
        conn.execute("UPDATE assignments SET client_id = 2, site_id = 20 WHERE id = 400")
        conn.commit()
        row = conn.execute(
            "SELECT client_id_snapshot, site_id_snapshot FROM leave_requests WHERE id = ?",
            (leave_id,),
        ).fetchone()
        assert row == (1, 10)
    finally:
        conn.close()


def test_patrol_ops_writes_report_and_locks_closed_status(flow_db):
    user = presensi.User(id=100, email="emp@test.local", role="employee")
    reviewer = presensi.User(id=200, email="admin@test.local", role="hr_superadmin")
    employee = {"id": 300, "name": "Employee"}
    assignment = {"id": 400, "site_id": 10}
    site = {"id": 10, "client_id": 1, "name": "Site A"}

    event_id = presensi._insert_patrol_ops_event(
        category="incident",
        event_type="incident",
        severity="critical",
        direction="",
        vehicle_plate="",
        vehicle_type="",
        note="Incident critical",
        checklist=[],
        photo_path="",
        lat=None,
        lng=None,
        user=user,
        employee=employee,
        assignment=assignment,
        site=site,
    )
    report_id = presensi._create_patrol_report_from_event(
        event_id=event_id,
        user=user,
        employee=employee,
        assignment=assignment,
        site=site,
        category="incident",
        severity="critical",
        note="Incident critical",
        photo_path="",
    )
    presensi._sync_patrol_report_status_from_event(event_id, "resolved", reviewer)

    conn = sqlite3.connect(flow_db)
    try:
        report = conn.execute("SELECT * FROM patrol_reports WHERE id = ?", (report_id,)).fetchone()
        assert report[3] == 100
        assert report[4] == 400
        assert report[6] == 1
        assert report[12] == "closed"
    finally:
        conn.close()

    assert presensi._patrol_ops_status_transition_allowed("resolved", "reviewed") is False


def test_patrol_ops_update_is_compare_and_set(flow_db):
    user = presensi.User(id=100, email="emp@test.local", role="employee")
    reviewer = presensi.User(id=200, email="admin@test.local", role="hr_superadmin")
    event_id = presensi._insert_patrol_ops_event(
        category="activity",
        event_type="round",
        severity="low",
        direction="",
        vehicle_plate="",
        vehicle_type="",
        note="Routine check",
        checklist=[],
        photo_path="",
        lat=None,
        lng=None,
        user=user,
        employee={"id": 300, "name": "Employee"},
        assignment={"id": 400, "site_id": 10},
        site={"id": 10, "client_id": 1, "name": "Site A"},
    )
    assert presensi._update_patrol_ops_event_status(event_id, "reviewed", "", reviewer, "open") is True
    assert presensi._update_patrol_ops_event_status(event_id, "resolved", "", reviewer, "open") is False


def test_duplicate_patrol_ops_report_is_rejected(flow_db):
    user = presensi.User(id=100, email="emp@test.local", role="employee")
    payload = dict(
        category="activity",
        event_type="round",
        severity="low",
        direction="",
        vehicle_plate="",
        vehicle_type="",
        note="Duplicate check",
        checklist=[],
        photo_path="",
        lat=None,
        lng=None,
        user=user,
        employee={"id": 300, "name": "Employee"},
        assignment={"id": 400, "site_id": 10},
        site={"id": 10, "client_id": 1, "name": "Site A"},
    )
    presensi._insert_patrol_ops_event(**payload)
    with pytest.raises(presensi.DuplicateSubmissionError):
        presensi._insert_patrol_ops_event(**payload)


def test_gate_patrol_ops_duplicate_key_keeps_vehicle_context(flow_db):
    user = presensi.User(id=100, email="emp@test.local", role="employee")
    base_payload = dict(
        category="gate",
        event_type="gate",
        severity="low",
        direction="in",
        vehicle_type="Mobil",
        note="Gate masuk cepat",
        checklist=[],
        photo_path="",
        lat=None,
        lng=None,
        user=user,
        employee={"id": 300, "name": "Employee"},
        assignment={"id": 400, "site_id": 10},
        site={"id": 10, "client_id": 1, "name": "Site A"},
    )
    first_id = presensi._insert_patrol_ops_event(vehicle_plate="B1234AA", **base_payload)
    second_id = presensi._insert_patrol_ops_event(vehicle_plate="B5678BB", **base_payload)
    assert first_id != second_id


def test_patrol_ops_event_and_report_create_in_single_transaction(flow_db, monkeypatch):
    user = presensi.User(id=100, email="emp@test.local", role="employee")

    def fail_report(*args, **kwargs):
        raise RuntimeError("report insert failed")

    monkeypatch.setattr(presensi, "_create_patrol_report_from_event_with_conn", fail_report)
    with pytest.raises(RuntimeError):
        presensi._create_patrol_ops_event_with_report(
            category="activity",
            event_type="round",
            severity="low",
            direction="",
            vehicle_plate="",
            vehicle_type="",
            note="Rollback event",
            checklist=[],
            photo_path="",
            lat=None,
            lng=None,
            user=user,
            employee={"id": 300, "name": "Employee"},
            assignment={"id": 400, "site_id": 10},
            site={"id": 10, "client_id": 1, "name": "Site A"},
        )

    conn = sqlite3.connect(flow_db)
    try:
        event_count = conn.execute(
            "SELECT COUNT(*) FROM patrol_operational_events WHERE note = ?",
            ("Rollback event",),
        ).fetchone()[0]
        report_count = conn.execute(
            "SELECT COUNT(*) FROM patrol_reports WHERE description = ?",
            ("Rollback event",),
        ).fetchone()[0]
        assert event_count == 0
        assert report_count == 0
    finally:
        conn.close()


def test_patrol_ops_query_respects_client_scope(flow_db):
    user = presensi.User(id=100, email="emp@test.local", role="employee")
    presensi._insert_patrol_ops_event(
        category="activity",
        event_type="client-a",
        severity="low",
        direction="",
        vehicle_plate="",
        vehicle_type="",
        note="Client A event",
        checklist=[],
        photo_path="",
        lat=None,
        lng=None,
        user=user,
        employee={"id": 300, "name": "Employee"},
        assignment={"id": 400, "site_id": 10},
        site={"id": 10, "client_id": 1, "name": "Site A"},
    )
    presensi._insert_patrol_ops_event(
        category="activity",
        event_type="client-b",
        severity="low",
        direction="",
        vehicle_plate="",
        vehicle_type="",
        note="Client B event",
        checklist=[],
        photo_path="",
        lat=None,
        lng=None,
        user=user,
        employee={"id": 300, "name": "Employee"},
        assignment={"id": 401, "site_id": 20},
        site={"id": 20, "client_id": 2, "name": "Site B"},
    )
    rows = presensi._patrol_ops_events(client_id=1)
    assert {row["client_id"] for row in rows} == {1}


def _enable_patrol_ops_for_tests() -> None:
    presensi._set_global_addons([presensi.ADDON_PATROL_OPS])
    presensi._set_client_addons(1, [presensi.ADDON_PATROL_OPS])


def _session_for(client, *, user_id: int, email: str, role: str, csrf: str = "csrf-test-token") -> None:
    with client.session_transaction() as sess:
        sess["user"] = {
            "id": user_id,
            "email": email,
            "role": role,
            "name": email.split("@")[0],
            "tier": "enterprise",
        }
        sess["csrf_token"] = csrf


def test_signup_with_existing_admin_session_is_not_blocked_by_csrf(flow_db):
    presensi._create_employee(
        nik="NIK-SIGNUP-1",
        name="Signup Employee",
        email="signup.employee@test.local",
        no_hp="08129990001",
        address="Jakarta",
        gender="L",
        status_nikah="single",
        notes=None,
        is_active=0,
        tenant_id=presensi._default_tenant_id(),
    )
    flask_app = presensi.create_app()
    client = flask_app.test_client()
    _session_for(client, user_id=200, email="admin@test.local", role="hr_superadmin")

    response = client.post(
        "/api/auth/signup",
        data={
            "company_code": presensi.TENANT_DEFAULT_COMPANY_CODE,
            "invite_code": "SUDAHBYADMIN",
            "login_type": "email",
            "identifier": "signup.employee@test.local",
            "email": "signup.employee@test.local",
            "password": "secret123",
            "password2": "secret123",
            "selfie": (io.BytesIO(b"\xff\xd8\xff\xe0testjpeg\xff\xd9"), "selfie.jpg"),
        },
        content_type="multipart/form-data",
    )

    assert response.status_code == 200
    assert response.get_json()["ok"] is True

    conn = sqlite3.connect(flow_db)
    conn.row_factory = sqlite3.Row
    try:
        user = conn.execute(
            "SELECT selfie_path FROM users WHERE lower(email) = ?",
            ("signup.employee@test.local",),
        ).fetchone()
        employee = conn.execute(
            "SELECT is_active FROM employees WHERE lower(email) = ?",
            ("signup.employee@test.local",),
        ).fetchone()
    finally:
        conn.close()
    assert user is not None
    assert user["selfie_path"]
    assert employee is not None
    assert employee["is_active"] == 1

    selfie_file = Path(presensi.__file__).resolve().parent / "static" / user["selfie_path"]
    if selfie_file.exists():
        selfie_file.unlink()


def test_patrol_ops_scope_blocks_cross_site_read_and_update(flow_db):
    conn = sqlite3.connect(flow_db)
    try:
        conn.execute(
            """
            INSERT INTO users (id, email, name, role, password_hash, is_active, tier, created_at)
            VALUES (201, 'supervisor@test.local', 'Supervisor', 'supervisor', 'x', 1, 'enterprise', '2026-05-01 08:00:00')
            """
        )
        conn.execute("INSERT INTO supervisor_sites (supervisor_user_id, site_id) VALUES (201, 10)")
        conn.commit()
    finally:
        conn.close()
    user = presensi.User(id=100, email="emp@test.local", role="employee")
    event_a = presensi._insert_patrol_ops_event(
        category="activity",
        event_type="round-a",
        severity="low",
        direction="",
        vehicle_plate="",
        vehicle_type="",
        note="Site A event",
        checklist=[],
        photo_path="",
        lat=None,
        lng=None,
        user=user,
        employee={"id": 300, "name": "Employee"},
        assignment={"id": 400, "site_id": 10},
        site={"id": 10, "client_id": 1, "name": "Site A"},
    )
    event_b = presensi._insert_patrol_ops_event(
        category="activity",
        event_type="round-b",
        severity="low",
        direction="",
        vehicle_plate="",
        vehicle_type="",
        note="Site B event",
        checklist=[],
        photo_path="",
        lat=None,
        lng=None,
        user=user,
        employee={"id": 300, "name": "Employee"},
        assignment={"id": 401, "site_id": 20},
        site={"id": 20, "client_id": 2, "name": "Site B"},
    )
    _enable_patrol_ops_for_tests()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_for(client, user_id=201, email="supervisor@test.local", role="supervisor")
        allowed = client.get("/api/admin/patrol_ops/events?site_id=10")
        assert allowed.status_code == 200
        blocked_read = client.get("/api/admin/patrol_ops/events?site_id=20")
        assert blocked_read.status_code == 403
        blocked_update = client.post(
            "/api/admin/patrol_ops/events/update",
            json={"id": event_b, "status": "reviewed", "csrf_token": "csrf-test-token"},
            headers={"X-CSRF-Token": "csrf-test-token"},
        )
        assert blocked_update.status_code == 403
        allowed_update = client.post(
            "/api/admin/patrol_ops/events/update",
            json={"id": event_a, "status": "reviewed", "csrf_token": "csrf-test-token"},
            headers={"X-CSRF-Token": "csrf-test-token"},
        )
        assert allowed_update.status_code == 200


def test_client_patrol_ops_is_read_only(flow_db):
    conn = sqlite3.connect(flow_db)
    try:
        conn.execute(
            """
            INSERT INTO users (id, email, name, role, password_hash, is_active, tier, client_id, site_id, created_at)
            VALUES (202, 'client@test.local', 'Client Admin', 'client_admin', 'x', 1, 'enterprise', 1, 10, '2026-05-01 08:00:00')
            """
        )
        conn.commit()
    finally:
        conn.close()
    user = presensi.User(id=100, email="emp@test.local", role="employee")
    event_id = presensi._insert_patrol_ops_event(
        category="activity",
        event_type="round",
        severity="low",
        direction="",
        vehicle_plate="",
        vehicle_type="",
        note="Client readonly event",
        checklist=[],
        photo_path="",
        lat=None,
        lng=None,
        user=user,
        employee={"id": 300, "name": "Employee"},
        assignment={"id": 400, "site_id": 10},
        site={"id": 10, "client_id": 1, "name": "Site A"},
    )
    _enable_patrol_ops_for_tests()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_for(client, user_id=202, email="client@test.local", role="client_admin")
        response = client.post(
            "/api/client/patrol_ops/events/update",
            json={"id": event_id, "status": "resolved", "csrf_token": "csrf-test-token"},
            headers={"X-CSRF-Token": "csrf-test-token"},
        )
        assert response.status_code == 403
        payload = response.get_json()
        assert payload["ok"] is False
        assert "hanya dapat melihat" in payload["message"]


def test_patrol_ops_list_is_limited_but_summary_uses_full_data(flow_db):
    user = presensi.User(id=100, email="emp@test.local", role="employee")
    for index in range(105):
        presensi._insert_patrol_ops_event(
            category="activity",
            event_type=f"bulk-{index}",
            severity="low",
            direction="",
            vehicle_plate="",
            vehicle_type="",
            note=f"Bulk event {index}",
            checklist=[],
            photo_path="",
            lat=None,
            lng=None,
            user=user,
            employee={"id": 300, "name": "Employee"},
            assignment={"id": 400, "site_id": 10},
            site={"id": 10, "client_id": 1, "name": "Site A"},
        )
    _enable_patrol_ops_for_tests()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_for(client, user_id=200, email="admin@test.local", role="hr_superadmin")
        response = client.get("/api/admin/patrol_ops/events?site_id=10")
        assert response.status_code == 200
        payload = response.get_json()
        assert len(payload["data"]) == 100
        assert payload["summary"]["total"] == 105
        assert payload["meta"]["displayed"] == 100
        assert payload["meta"]["total"] == 105
        assert payload["meta"]["has_more"] is True


def test_patrol_ops_realtime_meta_tracks_latest_unacknowledged_critical(flow_db):
    user = presensi.User(id=100, email="emp@test.local", role="employee")
    event_id = presensi._insert_patrol_ops_event(
        category="incident",
        event_type="emergency",
        severity="critical",
        direction="",
        vehicle_plate="",
        vehicle_type="",
        note="Realtime emergency",
        checklist=[],
        photo_path="",
        lat=None,
        lng=None,
        is_emergency=True,
        user=user,
        employee={"id": 300, "name": "Employee"},
        assignment={"id": 400, "site_id": 10},
        site={"id": 10, "client_id": 1, "name": "Site A"},
    )
    _enable_patrol_ops_for_tests()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_for(client, user_id=200, email="admin@test.local", role="hr_superadmin")
        response = client.get("/api/admin/patrol_ops/events?site_id=10")
        assert response.status_code == 200
        payload = response.get_json()
        assert payload["meta"]["latest_critical_id"] == event_id
        assert payload["meta"]["unacknowledged_critical_count"] == 1
        assert payload["summary"]["latest_critical_id"] == event_id
        assert payload["summary"]["unacknowledged_critical_count"] == 1

        ack_response = client.post(
            "/api/admin/patrol_ops/events/update",
            json={"id": event_id, "status": "acknowledged", "csrf_token": "csrf-test-token"},
            headers={"X-CSRF-Token": "csrf-test-token"},
        )
        assert ack_response.status_code == 200
        refreshed = client.get("/api/admin/patrol_ops/events?site_id=10").get_json()
        assert refreshed["meta"]["latest_critical_id"] == event_id
        assert refreshed["meta"]["unacknowledged_critical_count"] == 0


def test_patrol_ops_audit_create_review_and_export(flow_db):
    _enable_patrol_ops_for_tests()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_for(client, user_id=100, email="emp@test.local", role="employee")
        create_response = client.post(
            "/api/patrol_ops/create",
            data={
                "csrf_token": "csrf-test-token",
                "category": "activity",
                "event_type": "round",
                "note": "Audit trail event",
            },
            headers={"X-CSRF-Token": "csrf-test-token"},
        )
        assert create_response.status_code == 200
        event_id = create_response.get_json()["data"]["id"]

        _session_for(client, user_id=200, email="admin@test.local", role="hr_superadmin")
        update_response = client.post(
            "/api/admin/patrol_ops/events/update",
            json={"id": event_id, "status": "reviewed", "csrf_token": "csrf-test-token"},
            headers={"X-CSRF-Token": "csrf-test-token"},
        )
        assert update_response.status_code == 200
        export_response = client.get("/api/admin/patrol_ops/events?site_id=10&format=csv")
        assert export_response.status_code == 200

    conn = sqlite3.connect(flow_db)
    try:
        rows = conn.execute(
            """
            SELECT action, entity_id, details_json
            FROM audit_logs
            WHERE entity_type = 'patrol_operational_event'
            ORDER BY id ASC
            """
        ).fetchall()
        actions = [row[0] for row in rows]
        assert "CREATE" in actions
        assert "REVIEW" in actions
        assert "EXPORT" in actions
        create_row = next(row for row in rows if row[0] == "CREATE")
        assert create_row[1] == event_id
        assert '"source_of_truth": "patrol_operational_events"' in create_row[2]
        report = conn.execute("SELECT source_event_id FROM patrol_reports WHERE source_event_id = ?", (event_id,)).fetchone()
        assert report == (event_id,)
    finally:
        conn.close()


def test_patrol_ops_create_is_idempotent_by_client_request_id(flow_db):
    _enable_patrol_ops_for_tests()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    payload = {
        "csrf_token": "csrf-test-token",
        "client_request_id": "req-patrol-ops-1",
        "category": "activity",
        "event_type": "round",
        "note": "Idempotent event",
    }
    with flask_app.test_client() as client:
        _session_for(client, user_id=100, email="emp@test.local", role="employee")
        first = client.post("/api/patrol_ops/create", data=payload, headers={"X-CSRF-Token": "csrf-test-token"})
        second = client.post("/api/patrol_ops/create", data=payload, headers={"X-CSRF-Token": "csrf-test-token"})
        assert first.status_code == 200
        assert second.status_code == 200
        first_data = first.get_json()["data"]
        second_data = second.get_json()["data"]
        assert second_data["id"] == first_data["id"]
        assert second_data["report_id"] == first_data["report_id"]
        assert second_data["idempotent"] is True

    conn = sqlite3.connect(flow_db)
    try:
        event_count = conn.execute(
            "SELECT COUNT(*) FROM patrol_operational_events WHERE client_request_id = ?",
            ("req-patrol-ops-1",),
        ).fetchone()[0]
        report_count = conn.execute(
            """
            SELECT COUNT(*)
            FROM patrol_reports r
            JOIN patrol_operational_events e ON e.id = r.source_event_id
            WHERE e.client_request_id = ?
            """,
            ("req-patrol-ops-1",),
        ).fetchone()[0]
        assert event_count == 1
        assert report_count == 1
    finally:
        conn.close()


def test_patrol_ops_upload_validation_returns_json(flow_db):
    _enable_patrol_ops_for_tests()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_for(client, user_id=100, email="emp@test.local", role="employee")
        response = client.post(
            "/api/patrol_ops/create",
            data={
                "csrf_token": "csrf-test-token",
                "category": "activity",
                "event_type": "",
                "note": "",
                "photo": (io.BytesIO(b"not an image"), "patrol.txt"),
            },
            content_type="multipart/form-data",
            headers={"X-CSRF-Token": "csrf-test-token"},
        )
        assert response.status_code == 400
        payload = response.get_json()
        assert payload["ok"] is False
        assert "gambar" in payload["message"].lower()


def test_attendance_stores_policy_snapshot(flow_db):
    tenant_id = presensi._default_tenant_id()
    conn = sqlite3.connect(flow_db)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE sites SET tenant_id = ? WHERE id = 10", (tenant_id,))
        conn.execute("UPDATE users SET tenant_id = ? WHERE id = 100", (tenant_id,))
        conn.execute("UPDATE employees SET tenant_id = ? WHERE id = 300", (tenant_id,))
        conn.execute(
            "UPDATE assignments SET tenant_id = ?, employee_id = 300 WHERE id = 400",
            (tenant_id,),
        )
        policy = conn.execute(
            """
            SELECT id FROM work_mode_policies
            WHERE key = 'ONSITE' AND is_active = 1
              AND (tenant_id = ? OR tenant_id IS NULL)
            ORDER BY CASE WHEN tenant_id = ? THEN 0 ELSE 1 END, id
            LIMIT 1
            """,
            (tenant_id, tenant_id),
        ).fetchone()
        conn.commit()
    finally:
        conn.close()
    shift_id = presensi._create_shift(
        "Flow Attendance Shift",
        "08:00",
        "17:00",
        0,
        tenant_id=tenant_id,
        minimum_work_minutes=480,
    )
    presensi._upsert_employee_roster(
        {
            "tenant_id": tenant_id,
            "employee_id": 300,
            "employee_user_id": 100,
            "assignment_id": 400,
            "client_id": 1,
            "site_id": 10,
            "shift_id": shift_id,
            "work_mode_policy_id": int(policy["id"]),
            "work_mode": "ONSITE",
            "roster_date": presensi._today_key(),
            "status": "scheduled",
            "source": "flow_integrity_test",
        }
    )
    record = presensi._create_attendance_record(
        employee={"id": 300, "name": "Employee"},
        employee_email="emp@test.local",
        action="checkin",
        method="gps",
        device_time="1999-01-01T00:00:00Z",
        source="app",
        assignment={"id": 400, "client_id": 1, "site_id": 10},
        site={"id": 10, "client_id": 1},
        policy={"policy_id": 9, "allow_gps": 1, "require_selfie": 0},
        accuracy="7",
    )
    conn = sqlite3.connect(flow_db)
    try:
        row = conn.execute(
            "SELECT assignment_id, site_id, client_id, policy_snapshot, device_time FROM attendance WHERE id = ?",
            (record["id"],),
        ).fetchone()
        assert row[0:3] == (400, 10, 1)
        assert '"policy_id": 9' in row[3]
        assert row[4] == "1999-01-01T00:00:00Z"
    finally:
        conn.close()


def test_guard_tour_syncs_session_and_logs(flow_db):
    user = presensi.User(id=100, email="emp@test.local", role="employee")
    route = {"id": 500, "client_id": 1, "scan_mode": "qr", "strict_mode": 1}
    assignment = {"id": 400, "site_id": 10, "shift_id": None}
    employee = {"id": 300}

    tour = presensi._create_patrol_tour(
        route=route,
        assignment=assignment,
        employee=employee,
        user=user,
        total_checkpoints=2,
    )
    tour_id = int(tour["id"])
    presensi._insert_patrol_scan(
        tour_id=tour_id,
        route_id=500,
        employee_email="emp@test.local",
        checkpoint_id=None,
        checkpoint_sequence=1,
        expected_sequence=1,
        is_expected_sequence=True,
        method="qr",
        scan_payload="CP1",
        timestamp_value="2026-05-01 09:00:00",
        lat=None,
        lng=None,
        gps_distance_m=None,
        gps_valid=True,
        selfie_path=None,
        selfie_required=False,
        selfie_valid=True,
        interval_seconds=None,
        validation_status=presensi.PATROL_SCAN_VALID,
        validation_note=None,
    )

    conn = sqlite3.connect(flow_db)
    try:
        session = conn.execute("SELECT assignment_id, site_id, status FROM patrol_sessions WHERE id = ?", (tour_id,)).fetchone()
        log = conn.execute("SELECT session_id, status FROM patrol_logs WHERE session_id = ?", (tour_id,)).fetchone()
        assert session == (400, 10, presensi.PATROL_STATUS_ONGOING)
        assert log == (tour_id, "valid")
    finally:
        conn.close()


def test_guard_tour_rejects_skip_sequence(flow_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-flow")
    presensi._set_global_addons([presensi.ADDON_PATROL])
    conn = sqlite3.connect(flow_db)
    try:
        conn.execute(
            """
            INSERT INTO attendance (
                employee_id, client_id, branch_id, employee_name, employee_email,
                date, time, action, method, source, created_at
            ) VALUES (300, 1, 10, 'Employee', 'emp@test.local', ?, '08:00',
                'checkin', 'gps', 'test', '2026-05-01 08:00:00')
            """,
            (presensi._today_key(),),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["csrf_token"] = "csrf-test-token"
            sess["user"] = {
                "id": 100,
                "email": "emp@test.local",
                "role": "employee",
                "name": "Employee",
                "tier": "enterprise",
                "client_id": 1,
                "site_id": 10,
            }
        start = client.post("/api/patrol/start", data={"csrf_token": "csrf-test-token"})
        assert start.status_code == 200
        start_payload = start.get_json()["data"]
        tour_id = start_payload["tour"]["id"]
        scan_proof = start_payload["scan_proof"]["value"]
        skipped = client.post(
            "/api/patrol/scan",
            data={
                "csrf_token": "csrf-test-token",
                "tour_id": str(tour_id),
                "method": "nfc",
                "scan_data": "CP2",
                "client_request_id": "guard-scan-skip-1",
                "scan_proof": scan_proof,
                "lat": "0",
                "lng": "0",
            },
        )
        assert skipped.status_code == 400
        assert "Urutan checkpoint salah" in skipped.get_json()["message"]
        assert skipped.get_json()["data"]["tour"]["status"] == presensi.PATROL_STATUS_ONGOING
        assert skipped.get_json()["data"]["allowed"]["can_scan"] is True

    conn = sqlite3.connect(flow_db)
    try:
        status = conn.execute("SELECT status FROM patrol_tours WHERE id = ?", (tour_id,)).fetchone()[0]
        rejected = conn.execute(
            "SELECT validation_status FROM patrol_scans WHERE tour_id = ? AND client_request_id = ?",
            (tour_id, "guard-scan-skip-1"),
        ).fetchone()[0]
        rejected_audit = conn.execute(
            "SELECT action FROM audit_logs WHERE entity_type = 'patrol_tour' AND entity_id = ? AND action = 'PATROL_SCAN_REJECTED'",
            (tour_id,),
        ).fetchone()
        assert status == presensi.PATROL_STATUS_ONGOING
        assert rejected == "wrong_sequence"
        assert rejected_audit is not None
    finally:
        conn.close()


def test_guard_tour_scan_is_idempotent_by_client_request_id(flow_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-flow")
    presensi._set_global_addons([presensi.ADDON_PATROL])
    conn = sqlite3.connect(flow_db)
    try:
        conn.execute(
            """
            INSERT INTO attendance (
                employee_id, client_id, branch_id, employee_name, employee_email,
                date, time, action, method, source, created_at
            ) VALUES (300, 1, 10, 'Employee', 'emp@test.local', ?, '08:00',
                'checkin', 'gps', 'test', '2026-05-01 08:00:00')
            """,
            (presensi._today_key(),),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["csrf_token"] = "csrf-test-token"
            sess["user"] = {
                "id": 100,
                "email": "emp@test.local",
                "role": "employee",
                "name": "Employee",
                "tier": "enterprise",
                "client_id": 1,
                "site_id": 10,
            }
        start = client.post("/api/patrol/start", data={"csrf_token": "csrf-test-token"})
        assert start.status_code == 200
        start_payload = start.get_json()["data"]
        tour_id = start_payload["tour"]["id"]
        scan_proof = start_payload["scan_proof"]["value"]
        scan_data = {
            "csrf_token": "csrf-test-token",
            "tour_id": str(tour_id),
            "method": "nfc",
            "scan_data": "CP1",
            "client_request_id": "guard-scan-ok-1",
            "scan_proof": scan_proof,
        }
        first = client.post("/api/patrol/scan", data=scan_data)
        second = client.post("/api/patrol/scan", data=scan_data)
        assert first.status_code == 200
        assert second.status_code == 200

    conn = sqlite3.connect(flow_db)
    try:
        count = conn.execute(
            "SELECT COUNT(*) FROM patrol_scans WHERE tour_id = ? AND client_request_id = ?",
            (tour_id, "guard-scan-ok-1"),
        ).fetchone()[0]
        audit_count = conn.execute(
            "SELECT COUNT(*) FROM audit_logs WHERE entity_type = 'patrol_scan' AND action = 'PATROL_SCAN_VALID'",
        ).fetchone()[0]
        assert count == 1
        assert audit_count >= 1
    finally:
        conn.close()


def test_admin_guard_tour_report_returns_total_and_full_csv(flow_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-flow")
    presensi._set_global_addons([presensi.ADDON_PATROL])
    user = presensi.User(id=100, email="emp@test.local", role="employee")
    route = {"id": 500, "client_id": 1, "scan_mode": "nfc", "strict_mode": 1}
    assignment = {"id": 400, "site_id": 10, "client_id": 1, "shift_id": None}
    employee = {"id": 300}
    tour_ids = []
    for idx in range(3):
        tour = presensi._create_patrol_tour(
            route=route,
            assignment=assignment,
            employee=employee,
            user=user,
            total_checkpoints=2,
        )
        tour_id = int(tour["id"])
        tour_ids.append(tour_id)
        presensi._insert_patrol_scan(
            tour_id=tour_id,
            route_id=500,
            employee_email="emp@test.local",
            checkpoint_id=501,
            checkpoint_sequence=1,
            expected_sequence=1,
            is_expected_sequence=True,
            method="nfc",
            scan_payload=f"CP1-{idx}",
            timestamp_value=f"2026-05-01 09:0{idx}:00",
            lat=None,
            lng=None,
            gps_distance_m=None,
            gps_valid=True,
            selfie_path=None,
            selfie_required=False,
            selfie_valid=True,
            interval_seconds=None,
            validation_status=presensi.PATROL_SCAN_VALID,
            validation_note="Checkpoint tervalidasi.",
            client_request_id=f"report-scan-{idx}",
        )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user"] = {
                "id": 200,
                "email": "admin@test.local",
                "role": "hr_superadmin",
                "name": "Admin",
                "tier": "enterprise",
            }
        payload = client.get("/api/admin/guard_tour/report?site_id=10&limit=2").get_json()
        assert payload["ok"] is True
        assert len(payload["records"]) == 2
        assert payload["meta"]["records_total"] == 3
        assert payload["meta"]["truncated"] is True

        csv_response = client.get("/api/admin/guard_tour/report?site_id=10&format=csv")
        assert csv_response.status_code == 200
        csv_text = csv_response.get_data(as_text=True)
        assert csv_text.count("\n") >= 4
        assert "gps_accuracy,device_time,selfie_sha256" in csv_text.splitlines()[0]

    conn = sqlite3.connect(flow_db)
    try:
        export_audit = conn.execute(
            "SELECT action FROM audit_logs WHERE entity_type = 'patrol_report' AND action = 'PATROL_REPORT_EXPORT'"
        ).fetchone()
        assert export_audit is not None
    finally:
        conn.close()
