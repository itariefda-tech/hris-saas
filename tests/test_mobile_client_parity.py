from __future__ import annotations

import csv
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from tests.test_mobile_api_attendance import _login_mobile, mobile_attendance_fixture  # noqa: F401


def _seed_client_admin_and_modules(
    *,
    client_id: int,
    site_id: int,
    tenant_id: int,
    employee_id: int,
    email: str,
    password: str,
) -> tuple[str, str]:
    client_email = "pic-client@mobfield.local"
    client_pw = "Client-Pic-123!"
    now = "2026-08-31T08:00:00Z"

    conn = presensi._db_connect()
    try:
        client_user_id = 9891
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active, created_at, updated_at,
                must_change_password, tier, theme_preference, tenant_id, client_id, site_id
            ) VALUES (?, ?, 'Budi Santoso', 'client_admin', ?, 1, ?, ?, 0, 'pro', 'light', ?, ?, ?)
            """,
            (
                client_user_id,
                client_email,
                presensi._generate_password_hash(client_pw),
                now,
                now,
                tenant_id,
                client_id,
                site_id,
            ),
        )
        if presensi._table_exists(conn, "client_contacts"):
            conn.execute(
                """
                INSERT INTO client_contacts (
                    client_id, contact_type, user_id, name, title, phone, email, is_primary, created_at, updated_at
                ) VALUES (?, 'operational', ?, 'Budi Santoso', 'Operational Manager', '081122334455', ?, 1, ?, ?)
                """,
                (client_id, client_user_id, client_email, now, now),
            )

        # Seed a Guard Tour route + checkpoint and Patrol Operational Event
        conn.execute(
            """
            INSERT INTO patrol_routes (
                id, client_id, site_id, name, scan_mode, strict_mode,
                require_selfie, require_gps, min_scan_interval_seconds, is_active, created_at, updated_at
            ) VALUES (7101, ?, ?, 'Rute Utama Pos', 'qr', 1, 1, 1, 60, 1, ?, ?)
            """,
            (client_id, site_id, now, now),
        )
        conn.execute(
            """
            INSERT INTO patrol_checkpoints (
                id, site_id, route_id, name, sequence_no, sequence_order, qr_code,
                latitude, longitude, radius_meters, is_active, created_at, updated_at
            ) VALUES (7201, ?, 7101, 'Pos Gerbang Depan', 1, 1, 'CP-DEPAN-01', -6.1754, 106.8272, 50, 1, ?, ?)
            """,
            (site_id, now, now),
        )
        if presensi._table_exists(conn, "patrol_operational_events"):
            conn.execute(
                """
                INSERT INTO patrol_operational_events (
                    id, client_id, site_id, employee_id, employee_email, employee_name,
                    category, event_type, severity, status, direction, vehicle_plate, vehicle_type,
                    note, is_emergency, created_at
                ) VALUES (7301, ?, ?, ?, ?, 'Field Officer', 'gate', 'vehicle', 'low', 'open', 'in', 'B 1234 XYZ', 'Box Truck', 'Pengiriman logistik', 0, '2026-08-31T08:15:00')
                """,
                (client_id, site_id, employee_id, email),
            )

        # Seed canonical timesheet + overtime_period_locks + overtime_requests
        presensi._ensure_timesheet_schema(conn)
        presensi._ensure_overtime_schema(conn)
        conn.execute(
            """
            INSERT INTO timesheets (
                id, timesheet_key, timesheet_version, contract_version, tenant_id,
                employee_id, employee_user_id, employee_email, site_id, client_id,
                period_start, period_end, status, attendance_calculation_version,
                summary_json, source_calculation_ids_json, is_active, locked_at, created_at, updated_at
            ) VALUES (8101, 'ts-9901-2026-08', 1, 'ds3.v1', ?, ?, 9801, ?, ?, ?, '2026-08-01', '2026-08-31', 'approved', 'v1', '{}', '[]', 1, ?, ?, ?)
            """,
            (tenant_id, employee_id, email, site_id, client_id, now, now, now),
        )
        conn.execute(
            """
            INSERT INTO overtime_period_locks (
                id, timesheet_id, tenant_id, employee_id, period_start, period_end,
                lock_version, status, is_active, reason, locked_at, created_at
            ) VALUES (8201, 8101, ?, ?, '2026-08-01', '2026-08-31', 1, 'locked', 1, 'Cutoff August', ?, ?)
            """,
            (tenant_id, employee_id, now, now),
        )
        conn.execute(
            """
            INSERT INTO attendance_calculations (
                id, calculation_key, result_version, calculation_version,
                tenant_id, employee_id, client_id, site_id, work_date,
                source_system, status, result_json, is_active, created_at
            ) VALUES (1, 'calc-9901-2026-08-31', 1, 'v1', ?, ?, ?, ?, '2026-08-31', 'attendance', 'approved', '{}', 1, ?)
            """,
            (tenant_id, employee_id, client_id, site_id, now),
        )
        conn.execute(
            """
            INSERT INTO timesheet_entries (
                id, timesheet_id, attendance_calculation_id, attendance_result_version,
                work_date, attendance_status, lifecycle_status, source_snapshot_json, created_at
            ) VALUES (8111, 8101, 1, 1, '2026-08-31', 'present', 'approved', '{}', ?)
            """,
            (now,),
        )
        conn.execute(
            """
            INSERT INTO overtime_requests (
                id, request_key, contract_version, tenant_id, timesheet_id, timesheet_entry_id,
                employee_id, employee_email, client_id, site_id, work_date,
                requested_minutes, overtime_type, overtime_category, reason, status,
                source_snapshot_json, created_at
            ) VALUES (8301, 'ot-req-8301', 'ds4.v1', ?, 8101, 8111, ?, ?, ?, ?, '2026-08-31', 120, 'hours', 'shift_extension', 'Backup pergantian', 'approved', '{}', ?)
            """,
            (tenant_id, employee_id, email, client_id, site_id, now),
        )
        conn.commit()
    finally:
        conn.close()

    presensi._save_client_dashboard_policy(
        client_id,
        {
            "edit_site": True,
            "tambah_pegawai": True,
            "edit_policy": True,
            "izin_kehadiran": True,
            "izin_overtime": True,
            "report_kehadiran": True,
            "guard_tour": True,
            "patrol_ops": True,
            "payroll": True,
        },
    )
    return client_email, client_pw


def test_mobile_client_parity_endpoints(mobile_attendance_fixture):
    app = mobile_attendance_fixture["app"]
    client_id = 9601
    site_id = mobile_attendance_fixture["site_id"]
    tenant_id = 9501
    employee_id = 9901

    client_email, client_pw = _seed_client_admin_and_modules(
        client_id=client_id,
        site_id=site_id,
        tenant_id=tenant_id,
        employee_id=employee_id,
        email=mobile_attendance_fixture["email"],
        password=mobile_attendance_fixture["password"],
    )

    with app.test_client() as client:
        headers = _login_mobile(client, client_email, client_pw)

        # 1. Dashboard includes client_pic and client_theme
        dash = client.get(f"/api/v1/mobile/client/dashboard?site_id={site_id}", headers=headers)
        assert dash.status_code == 200
        dash_data = dash.get_json()["data"]
        assert dash_data["client_pic"]["name"] == "Budi Santoso"
        assert dash_data["client_pic"]["title"] == "Operational Manager"
        assert dash_data["client_pic"]["phone"] == "081122334455"
        assert dash_data["client_theme"] in {"light", "dark"}

        # 2. Theme update persists and reflects in dashboard
        theme_res = client.post(
            "/api/v1/mobile/client/theme",
            json={"theme": "dark"},
            headers=headers,
        )
        assert theme_res.status_code == 200
        assert theme_res.get_json()["data"]["theme"] == "dark"
        dash_after_theme = client.get(f"/api/v1/mobile/client/dashboard?site_id={site_id}", headers=headers)
        assert dash_after_theme.status_code == 200
        assert dash_after_theme.get_json()["data"]["client_theme"] == "dark"

        # 3. Attendance CSV export supports mode=all, range, and both month formats
        csv_all = client.get(f"/api/v1/mobile/client/attendance/csv?site_id={site_id}&mode=all", headers=headers)
        assert csv_all.status_code == 200
        assert "text/csv" in csv_all.content_type
        parsed_csv = list(csv.reader(io.StringIO(csv_all.get_data(as_text=True))))
        assert parsed_csv[0][:4] == [
            "Report Contract Version",
            "Official Payroll Source",
            "Raw Attendance Is Payroll Authority",
            "Pegawai",
        ]

        csv_month_iso = client.get(
            f"/api/v1/mobile/client/attendance/csv?site_id={site_id}&mode=month&month=2026-08",
            headers=headers,
        )
        assert csv_month_iso.status_code == 200
        csv_month_legacy = client.get(
            f"/api/v1/mobile/client/attendance/csv?site_id={site_id}&mode=month&month=08-2026",
            headers=headers,
        )
        assert csv_month_legacy.status_code == 200

        # 4. Patrol overview returns setup checkpoints, filtered ops events, CSV export, and QR PDF
        patrol_json = client.get(
            f"/api/v1/mobile/client/patrol/overview?site_id={site_id}&category=gate",
            headers=headers,
        )
        assert patrol_json.status_code == 200
        pdata = patrol_json.get_json()["data"]
        assert pdata["guard_tour_enabled"] is True
        assert pdata["patrol_ops_enabled"] is True
        assert pdata["guard_tour"]["setup"]["route"]["name"] == "Rute Utama Pos"
        assert len(pdata["guard_tour"]["setup"]["checkpoints"]) == 1
        assert pdata["guard_tour"]["setup"]["checkpoints"][0]["nama"] == "Pos Gerbang Depan"
        assert len(pdata["patrol_ops_events"]) == 1
        assert pdata["patrol_ops_events"][0]["vehicle_plate"] == "B 1234 XYZ"

        patrol_csv = client.get(
            f"/api/v1/mobile/client/patrol/overview?site_id={site_id}&category=gate&format=csv",
            headers=headers,
        )
        assert patrol_csv.status_code == 200
        assert "text/csv" in patrol_csv.content_type
        assert "B 1234 XYZ" in patrol_csv.get_data(as_text=True)

        qr_pdf = client.get(
            f"/api/v1/mobile/client/patrol/routes/7101/qr-pdf?site_id={site_id}",
            headers=headers,
        )
        assert qr_pdf.status_code == 200
        assert qr_pdf.content_type == "application/pdf"
        assert qr_pdf.data.startswith(b"%PDF")

        # 5. Payroll status accurately aggregates timesheet locks & approved overtime
        payroll = client.get(f"/api/v1/mobile/client/payroll/status?site_id={site_id}", headers=headers)
        assert payroll.status_code == 200
        periods = payroll.get_json()["data"]["periods"]
        assert len(periods) == 1
        p0 = periods[0]
        assert p0["period_start"] == "2026-08-01"
        assert p0["period_end"] == "2026-08-31"
        assert p0["employee_count"] == 1
        assert p0["timesheet_status"] == "locked"
        assert p0["overtime_status"] == "locked"
        assert p0["approved_overtime_minutes"] == 120
        assert p0["pending_overtime_count"] == 0
        assert p0["payroll_ready"] is True
