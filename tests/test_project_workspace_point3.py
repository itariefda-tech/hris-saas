from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

import app as presensi


@pytest.fixture()
def point3_db(tmp_path, monkeypatch):
    db_path = tmp_path / "project-workspace-point3.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "point3-secret")
    presensi._init_db()

    conn = presensi._db_connect()
    # Tenants
    conn.executemany(
        """
        INSERT OR IGNORE INTO tenants (
            id, name, slug, organization_type, status, created_at
        ) VALUES (?, ?, ?, 'outsourcing_workforce', 'active', CURRENT_TIMESTAMP)
        """,
        (
            (901, "Project Tenant", "project-tenant"),
            (902, "Other Tenant", "other-project-tenant"),
        ),
    )
    conn.executemany(
        """
        INSERT OR REPLACE INTO tenant_settings (
            tenant_id, timezone, locale, attendance_policy_json,
            payroll_policy_json, api_policy_json, module_preferences_json,
            company_profile_required, company_profile_completed,
            company_profile_completed_at, created_at, updated_at
        ) VALUES (?, 'Asia/Jakarta', 'id-ID', '{}', '{}', '{}', '{}',
                  0, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        ((901,), (902,)),
    )
    # Users
    conn.execute(
        """
        INSERT INTO users (
            id, email, name, role, password_hash, is_active, tier, tenant_id, created_at
        ) VALUES (
            901, 'project.admin@example.test', 'Project Admin', 'hr_superadmin',
            'hash', 1, 'enterprise', 901, CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO users (
            id, email, name, role, password_hash, is_active, tier, tenant_id, created_at
        ) VALUES (
            903, 'guard.one@example.test', 'Guard One', 'employee',
            'hash', 1, 'pro', 901, CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO users (
            id, email, name, role, password_hash, is_active, tier, tenant_id, created_at
        ) VALUES (
            904, 'guard.two@example.test', 'Guard Two', 'employee',
            'hash', 1, 'pro', 901, CURRENT_TIMESTAMP
        )
        """
    )
    # Clients & Sites
    conn.executemany(
        """
        INSERT INTO clients (
            id, name, legal_name, address, office_email, office_phone,
            pic_name, pic_title, pic_phone, tenant_id, created_at
        ) VALUES (?, ?, ?, 'Synthetic Address', ?, '0800000901',
                  'Synthetic PIC', 'PIC', '0800000902', ?, CURRENT_TIMESTAMP)
        """,
        (
            (901, "Project Client", "Project Client Ltd", "project.client@example.test", 901),
            (902, "Other Client", "Other Client Ltd", "other.client@example.test", 902),
        ),
    )
    conn.executemany(
        """
        INSERT INTO sites (
            id, client_id, client_name, name, address, timezone, is_active,
            tenant_id, latitude, longitude, radius_meters, created_at
        ) VALUES (?, ?, ?, ?, 'Synthetic Address', 'Asia/Jakarta', 1, ?, -6.200000, 106.816666, 150, CURRENT_TIMESTAMP)
        """,
        (
            (901, 901, "Project Client", "Project Alpha", 901),
            (902, 902, "Other Client", "Opaque Project", 902),
        ),
    )
    # Employees
    conn.executemany(
        """
        INSERT INTO employees (
            id, nik, employee_number, name, full_name, email, no_hp, address,
            gender, status_nikah, is_active, tenant_id, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Synthetic Address',
                  'male', 'single', 1, 901, CURRENT_TIMESTAMP)
        """,
        (
            (901, "PW-901", "PW-901", "Guard One", "Guard One", "guard.one@example.test", "0800000903"),
            (902, "PW-902", "PW-902", "Guard Two", "Guard Two", "guard.two@example.test", "0800000904"),
        ),
    )
    # Positions
    conn.execute(
        """
        INSERT INTO positions (
            id, name, is_active, tenant_id, position_code, status, created_at
        ) VALUES (901, 'Security Guard', 1, 901, 'POS-SEC-01', 'ACTIVE', CURRENT_TIMESTAMP)
        """
    )
    conn.executemany(
        """
        INSERT INTO employee_employments (
            employee_id, tenant_id, employee_number, employment_status,
            position_id, created_at
        ) VALUES (?, 901, ?, 'active', 901, CURRENT_TIMESTAMP)
        """,
        (
            (901, "PW-901"),
            (902, "PW-902"),
        ),
    )
    # Assignments
    conn.executemany(
        """
        INSERT INTO assignments (
            id, employee_user_id, employee_id, client_id, site_id, position_id,
            job_title, start_date, status, tenant_id, created_at
        ) VALUES (?, ?, ?, 901, 901, 901, 'Security Guard', '2026-01-01', 'ACTIVE', 901, CURRENT_TIMESTAMP)
        """,
        (
            (901, 903, 901),
            (902, 904, 902),
        ),
    )
    # Shifts
    conn.execute(
        """
        INSERT INTO shifts (
            id, tenant_id, name, code, start_time, end_time, is_active,
            scope_type, client_id, site_id, created_at
        ) VALUES (
            901, 901, 'Shift Pagi', 'SEC-PAGI', '07:00', '15:00', 1,
            'SITE', NULL, 901, CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO shifts (
            id, tenant_id, name, code, start_time, end_time, is_active,
            scope_type, client_id, site_id, created_at
        ) VALUES (
            902, 901, 'Shift Malam', 'SEC-MALAM', '23:00', '07:00', 1,
            'SITE', NULL, 901, CURRENT_TIMESTAMP
        )
        """
    )
    # Rosters
    conn.execute(
        """
        INSERT INTO employee_rosters (
            id, tenant_id, employee_user_id, employee_id, assignment_id,
            client_id, site_id, shift_id, roster_date, status, source,
            locked_at, created_at, updated_at
        ) VALUES (
            901, 901, 903, 901, 901, 901, 901, 901, '2026-09-07',
            'scheduled', 'manual', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO employee_rosters (
            id, tenant_id, employee_user_id, employee_id, assignment_id,
            client_id, site_id, shift_id, roster_date, status, source,
            locked_at, created_at, updated_at
        ) VALUES (
            902, 901, 904, 902, 902, 901, 901, 902, '2026-09-07',
            'scheduled', 'manual', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO employee_rosters (
            id, tenant_id, employee_user_id, employee_id, assignment_id,
            client_id, site_id, shift_id, roster_date, status, source,
            locked_at, created_at, updated_at
        ) VALUES (
            903, 901, 903, 901, 901, 901, 901, 901, '2026-09-08',
            'scheduled', 'manual', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        )
        """
    )
    # Roster Publication
    conn.execute(
        """
        INSERT INTO roster_publications (
            id, publication_key, tenant_id, client_id, site_id, date_from,
            date_to, status, employee_count, roster_count, workday_count,
            locked_count, source_checksum, summary_json, published_at, created_at
        ) VALUES (
            901, 'pub_project_901', 901, 901, 901, '2026-09-07', '2026-09-07',
            'PUBLISHED', 2, 2, 2, 2, 'synthetic-checksum', '{}',
            CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        )
        """
    )
    # Attendance Correction Requests
    conn.execute(
        """
        INSERT INTO attendance_correction_requests (
            id, correction_key, correction_version, tenant_id, employee_id,
            employee_user_id, employee_email, assignment_id, client_id, site_id,
            work_date, correction_type, status, before_json, after_json, reason,
            payroll_lock_status, report_lock_status, approval_revision,
            requested_at, created_at, updated_at
        ) VALUES (
            901, 'CORR-901', '1', 901, 901,
            903, 'guard.one@example.test', 901, 901, 901,
            '2026-09-07', 'CHECKIN_MISSED', 'PENDING', '{}', '{"check_in": "07:05"}', 'Lupa tapping kartu pos',
            'unlocked', 'unlocked', 1,
            CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO attendance_corrections (
            id, attendance_id, client_id, employee_email, correction_type,
            before_json, after_json, reason, status, created_at
        ) VALUES (
            901, 901, 901, 'guard.one@example.test', 'CHECKIN_MISSED',
            '{}', '{"check_in": "07:05"}', 'Lupa tapping kartu pos', 'PENDING',
            CURRENT_TIMESTAMP
        )
        """
    )
    # Leave Requests
    conn.execute(
        """
        INSERT INTO leave_requests (
            id, employee_id, employee_user_id, assignment_id, employee_email,
            client_id, site_id, client_id_snapshot, site_id_snapshot,
            leave_type, date_from, date_to, reason, status, created_at
        ) VALUES (
            901, 901, 903, 901, 'guard.one@example.test', 901, 901, 901, 901,
            'annual', '2026-09-10', '2026-09-10', 'Acara keluarga mendesak', 'pending',
            CURRENT_TIMESTAMP
        )
        """
    )
    # Patrol Data
    conn.execute(
        """
        INSERT INTO patrol_routes (
            id, client_id, site_id, name, is_active, created_at
        ) VALUES (901, 901, 901, 'Rute Perimeter Luar', 1, CURRENT_TIMESTAMP)
        """
    )
    conn.execute(
        """
        INSERT INTO patrol_checkpoints (
            id, route_id, site_id, name, sequence_no, is_active, created_at
        ) VALUES (901, 901, 901, 'Pos Barat Gerbang Utama', 1, 1, CURRENT_TIMESTAMP)
        """
    )
    conn.execute(
        """
        INSERT INTO patrol_operational_events (
            id, client_id, site_id, employee_id, employee_email, category, severity,
            direction, note, status, created_at
        ) VALUES (
            901, 901, 901, 901, 'guard.one@example.test', 'incident', 'warning',
            'Pos Barat', 'Gembok pintu darurat terbuka', 'active', CURRENT_TIMESTAMP
        )
        """
    )
    # Duty Coverage Data
    conn.execute(
        """
        INSERT INTO duty_coverage_cases (
            id, case_key, tenant_id, mode, status, original_roster_id, absent_employee_id,
            absent_employee_user_id, replacement_employee_id, client_id, site_id, shift_id,
            duty_date, timezone_snapshot, shift_snapshot_json, work_mode_snapshot_json,
            original_roster_snapshot_json, reason_code, reason_note, revision,
            created_by_user_id, updated_by_user_id, created_at, updated_at
        ) VALUES (
            901, 'DCOV-901', 901, 'emergency', 'DRAFT', 901, 901,
            903, 902, 901, 901, 901,
            '2026-09-07', 'Asia/Jakarta', '{}', '{}',
            '{}', 'sick', 'Sakit mendadak', 1,
            901, 901, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        )
        """
    )
    # Shift Swap Data
    from services.shift_swap import ShiftSwapService
    from services.approval_routing.foundation import material_checksum
    import json

    swap_service = ShiftSwapService(conn, 901, feature_enabled=True)
    r1 = swap_service._roster(901)
    r2 = swap_service._roster(902)
    affected_rosters = swap_service._affected(r1, r2)
    swap_snapshot = swap_service._snapshot(affected_rosters)
    swap_checksum = material_checksum(swap_snapshot)
    swap_snapshot_json = json.dumps(swap_snapshot, ensure_ascii=True, sort_keys=True, separators=(",", ":"))

    conn.execute(
        """
        INSERT INTO shift_swap_requests (
            id, swap_key, tenant_id, site_id, client_id, requester_employee_id,
            requester_user_id, partner_employee_id, partner_user_id,
            requester_roster_id, partner_roster_id, first_duty_date,
            second_duty_date, status, reason_note, source_snapshot_json,
            source_checksum, revision, requested_at, updated_at
        ) VALUES (
            901, 'SWAP-POINT3-001', 901, 901, 901, 901,
            903, 902, 904,
            901, 902, '2026-09-07',
            '2026-09-07', 'PENDING_APPROVAL', 'Tukar jaga piket malam', ?,
            ?, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        )
        """,
        (swap_snapshot_json, swap_checksum),
    )

    conn.commit()
    conn.close()
    return db_path


def _login(client):
    with client.session_transaction() as session:
        session["user"] = {
            "id": 901,
            "email": "project.admin@example.test",
            "role": "hr_superadmin",
            "name": "Project Admin",
            "tier": "enterprise",
            "tenant_id": 901,
        }
        session["csrf_token"] = "point3-test-csrf"


# =========================================================================
# 3.A Context Escape Prevention
# =========================================================================

def test_point_3a_in_context_attendance_corrections_modal(point3_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)
        resp = client.get("/dashboard/admin/projects/901/attendance/corrections?from=2026-09-01&to=2026-09-30")
        assert resp.status_code == 200
        html = resp.data.decode("utf-8")

        # Verify modal trigger attribute exists in table row
        assert "data-open-corr-modal" in html
        assert 'data-name="Guard One"' in html
        assert 'data-type="Checkin Missed"' in html

        # Verify in-context modal dialog structure
        assert 'id="modal-project-review-correction"' in html
        assert 'id="modal-corr-name"' in html
        assert 'id="modal-corr-reason"' in html
        assert 'id="btn-corr-reject"' in html
        assert 'id="btn-corr-approve"' in html

        # Verify it stays in context: form contains hidden next parameter with current path
        assert 'name="next"' in html


def test_point_3a_in_context_attendance_leaves_modal(point3_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)
        resp = client.get("/dashboard/admin/projects/901/attendance/leave?from=2026-09-01&to=2026-09-30")
        assert resp.status_code == 200
        html = resp.data.decode("utf-8")

        # Verify modal trigger attribute exists in table row
        assert "data-open-leave-modal" in html
        assert 'data-name="Guard One"' in html
        assert 'data-type="Annual"' in html

        # Verify in-context modal dialog structure
        assert 'id="modal-project-review-leave"' in html
        assert 'id="modal-leave-name"' in html
        assert 'id="modal-leave-reason"' in html
        assert 'id="btn-leave-reject"' in html
        assert 'id="btn-leave-approve"' in html


def test_point_3a_work_time_stays_in_project_context(point3_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)
        resp_ts = client.get("/dashboard/admin/projects/901/work-time/timesheet")
        assert resp_ts.status_code == 200
        html_ts = resp_ts.data.decode("utf-8")

        # Check binder tabs stay within /dashboard/admin/projects/901/work-time/...
        assert "/dashboard/admin/projects/901/work-time/timesheet" in html_ts
        assert "/dashboard/admin/projects/901/work-time/overtime" in html_ts

        resp_ot = client.get("/dashboard/admin/projects/901/work-time/overtime")
        assert resp_ot.status_code == 200
        html_ot = resp_ot.data.decode("utf-8")
        assert "/dashboard/admin/projects/901/work-time/timesheet" in html_ot
        assert "/dashboard/admin/projects/901/work-time/overtime" in html_ot


# =========================================================================
# 3.B Connecting Existing Modules into Project Workspace
# =========================================================================

def test_point_3b_patrol_view_and_api(point3_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)

        # GET Patrol Tab
        resp = client.get("/dashboard/admin/projects/901/patrol")
        assert resp.status_code == 200
        html = resp.data.decode("utf-8")

        # Verify 4 KPI cards and operational events table
        assert "Total Kejadian" in html
        assert "Insiden Kritis" in html
        assert "Dalam Penanganan" in html
        assert "Selesai / Teratasi" in html
        assert "Gembok pintu darurat terbuka" in html
        assert "Pos Barat" in html
        assert "rute ronda" in html

        # POST New Patrol Event via Project-Scoped API
        payload = {
            "category": "incident",
            "severity": "warning",
            "direction": "Pos Selatan",
            "note": "Pintu rolling door tidak terkunci sempurna",
        }
        res_post = client.post(
            "/api/projects/901/patrol/events/create",
            json=payload,
            headers={"X-CSRF-Token": "point3-test-csrf"},
        )
        assert res_post.status_code == 201, res_post.get_json()
        data = res_post.get_json()
        assert data["ok"] is True
        assert data["event_id"] > 0

        # Verify event was persisted in database with site_id=901
        with sqlite3.connect(point3_db) as conn:
            row = conn.execute(
                "SELECT site_id, category, direction, note FROM patrol_operational_events WHERE id = ?",
                (data["event_id"],),
            ).fetchone()
            assert row is not None
            assert row[0] == 901
            assert row[1] == "incident"
            assert row[2] == "pos selatan"
            assert row[3] == "Pintu rolling door tidak terkunci sempurna"

        # Verify Cross-Tenant / Cross-Site is denied (site 902 belongs to tenant 902)
        res_denied = client.post(
            "/api/projects/902/patrol/events/create",
            json=payload,
            headers={"X-CSRF-Token": "point3-test-csrf"},
        )
        assert res_denied.status_code in (403, 404)


def test_point_3b_duty_coverage_view_and_api(point3_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)

        # GET Duty Coverage sub-tab under Scheduling
        resp = client.get("/dashboard/admin/projects/901/scheduling/duty-coverage")
        assert resp.status_code == 200
        html = resp.data.decode("utf-8")

        # Verify 4 KPI cards and cases table
        assert "Total Penggantian" in html
        assert "Aktif / Terjadwal" in html
        assert "Emergency Applied" in html
        assert "Selesai / Closed" in html
        assert "Guard One" in html
        assert "Sakit mendadak" in html

        # POST New Duty Coverage Case via Project-Scoped API
        payload = {
            "duty_date": "2026-09-08",
            "absent_employee_id": 901,
            "replacement_employee_id": 902,
            "mode": "emergency",
            "reason_code": "sakit",
            "reason_note": "Kondisi fisik drop saat dinas pagi",
        }
        res_post = client.post(
            "/api/projects/901/duty-coverage/create",
            json=payload,
            headers={"X-CSRF-Token": "point3-test-csrf"},
        )
        assert res_post.status_code == 201, res_post.get_json()
        data = res_post.get_json()
        assert data["ok"] is True
        assert data["case_id"] > 0

        # Verify case was persisted in database
        with sqlite3.connect(point3_db) as conn:
            row = conn.execute(
                "SELECT site_id, tenant_id, absent_employee_id, reason_note FROM duty_coverage_cases WHERE id = ?",
                (data["case_id"],),
            ).fetchone()
            assert row is not None
            assert row[0] == 901
            assert row[1] == 901
            assert row[2] == 901
            assert row[3] == "Kondisi fisik drop saat dinas pagi"

        # Verify absent employee not in roster for that date fails
        invalid_payload = dict(payload, absent_employee_id=9999)
        res_invalid = client.post(
            "/api/projects/901/duty-coverage/create",
            json=invalid_payload,
            headers={"X-CSRF-Token": "point3-test-csrf"},
        )
        assert res_invalid.status_code == 400


def test_point_3b_shift_swap_view_and_decision_api(point3_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)

        # GET Shift Swap sub-tab under Scheduling
        resp = client.get("/dashboard/admin/projects/901/scheduling/shift-swap")
        assert resp.status_code == 200
        html = resp.data.decode("utf-8")

        # Verify 4 KPI cards and swap table
        assert "Total Pengajuan" in html
        assert "Menunggu Rekan" in html
        assert "Menunggu Otorisasi" in html
        assert "Disetujui" in html
        assert "SWAP-POINT3-001" in html
        assert "data-open-swap-modal" in html
        assert "Guard One" in html
        assert "Guard Two" in html
        assert "PENDING APPROVAL" in html

        # POST Approve decision
        approve_payload = {
            "decision": "approve",
            "note": "Disetujui untuk kontinuitas pos pengamanan",
        }
        res_approve = client.post(
            "/api/projects/901/shift-swap/SWAP-POINT3-001/decision",
            json=approve_payload,
            headers={"X-CSRF-Token": "point3-test-csrf"},
        )
        assert res_approve.status_code == 200, res_approve.get_json()
        data_appr = res_approve.get_json()
        assert data_appr["ok"] is True
        assert data_appr["status"] == "APPLIED"

        # Verify status in database
        with sqlite3.connect(point3_db) as conn:
            status = conn.execute(
                "SELECT status FROM shift_swap_requests WHERE swap_key = ?",
                ("SWAP-POINT3-001",),
            ).fetchone()[0]
            assert status == "APPLIED"

        # Test Reject decision on another swap
        with sqlite3.connect(point3_db) as conn:
            conn.execute(
                """
                INSERT INTO shift_swap_requests (
                    swap_key, tenant_id, site_id, client_id, requester_employee_id,
                    requester_user_id, partner_employee_id, partner_user_id,
                    requester_roster_id, partner_roster_id, first_duty_date,
                    second_duty_date, status, reason_note, source_snapshot_json,
                    source_checksum, requested_at, updated_at
                ) VALUES (
                    'SWAP-POINT3-002', 901, 901, 901, 901,
                    903, 902, 904,
                    901, 902, '2026-09-07',
                    '2026-09-08', 'PENDING_APPROVAL', 'Tukar jaga kedua', '{}',
                    'dummy-checksum-2', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                )
                """
            )
            conn.commit()

        reject_payload = {
            "decision": "reject",
            "note": "Tidak memenuhi kualifikasi pos",
        }
        res_reject = client.post(
            "/api/projects/901/shift-swap/SWAP-POINT3-002/decision",
            json=reject_payload,
            headers={"X-CSRF-Token": "point3-test-csrf"},
        )
        assert res_reject.status_code == 200
        data_rej = res_reject.get_json()
        assert data_rej["ok"] is True
        assert data_rej["status"] == "REJECTED"


# =========================================================================
# 3.C Visibility & Interactivity
# =========================================================================

def test_point_3c_overview_quick_actions(point3_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)

        resp = client.get("/dashboard/admin/projects/901")
        assert resp.status_code == 200
        html = resp.data.decode("utf-8")

        # Verify Quick Actions bar exists
        assert "Aksi Cepat Operasional" in html
        assert "+ Lapor Insiden" in html
        assert "+ Cari Pengganti" in html
        assert "Monitoring Patroli" in html

        # Verify modal elements exist for quick actions
        assert 'id="modal-quick-incident"' in html
        assert 'id="modal-quick-coverage"' in html


def test_point_3c_setup_geofence_map(point3_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)

        resp = client.get("/dashboard/admin/projects/901/setup")
        assert resp.status_code == 200
        html = resp.data.decode("utf-8")

        # Verify Leaflet assets and map container
        assert "leaflet@1.9.4" in html
        assert 'id="project-geofence-map"' in html
        assert "project-geofence-card" in html
        assert "L.map(mapEl)" in html
