"""Integration and workflow tests for Shift Swap (Tukar Jaga) approval and delegation."""
from __future__ import annotations

from datetime import date, datetime, timedelta
import sqlite3

import app as presensi
from services import shift_swap_service
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app
from tests.test_duty_coverage_phase2_candidates import _add_candidate
from tests.test_duty_coverage_phase3_planned import _enable_phase3


def _setup_shift_swap_scenario(db_path, context):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    tenant_id = context["tenant_id"]
    site_id = context["site_id"]
    client_id = context["client_id"]

    # Ensure schema
    shift_swap_service.ensure_schema(conn)

    # 1. Requester assignment
    req_assign = conn.execute(
        """INSERT INTO assignments(employee_id, employee_user_id, tenant_id, client_id, site_id,
           job_title, start_date, status, created_at, updated_at)
           VALUES(?, ?, ?, ?, ?, 'Security Officer', '2026-01-01', 'ACTIVE', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)""",
        (context["employee_id"], context["employee_user_id"], tenant_id, client_id, site_id),
    ).lastrowid

    req_u = conn.execute("SELECT email FROM users WHERE id = ?", (context["employee_user_id"],)).fetchone()
    requester_email = req_u["email"] if req_u else "requester@test.local"

    # 2. Partner employee and assignment
    partner = _add_candidate(conn, context, "PartnerGuard")
    part_assign = partner["assignment_id"]

    # 3. Danru user and assignment
    danru = _add_candidate(conn, context, "Danru")
    danru_user_id = danru["user_id"]
    danru_emp_id = danru["employee_id"]
    conn.execute(
        """UPDATE assignments SET job_title = 'Danru Security' WHERE id = ?""",
        (danru["assignment_id"],),
    )
    danru_u = conn.execute("SELECT email FROM users WHERE id = ?", (danru_user_id,)).fetchone()
    danru_email = danru_u["email"] if danru_u else "danru@test.local"

    # 4. Shifts
    shift_pagi = conn.execute(
        """INSERT INTO shifts(name, code, start_time, end_time, is_active, tenant_id, scope_type, site_id, is_overnight, is_off_day, created_at, updated_at)
           VALUES('Shift Pagi', 'SS-PAGI', '07:00', '15:00', 1, ?, 'SITE', ?, 0, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)""",
        (tenant_id, site_id),
    ).lastrowid
    shift_malam = conn.execute(
        """INSERT INTO shifts(name, code, start_time, end_time, is_active, tenant_id, scope_type, site_id, is_overnight, is_off_day, created_at, updated_at)
           VALUES('Shift Malam', 'SS-MALAM', '23:00', '07:00', 1, ?, 'SITE', ?, 1, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)""",
        (tenant_id, site_id),
    ).lastrowid

    # 5. Rosters
    target_date = (date.today() + timedelta(days=2)).isoformat()
    ros_req = conn.execute(
        """INSERT INTO employee_rosters(tenant_id, employee_id, employee_user_id, assignment_id, client_id, site_id, shift_id, roster_date, status, source, created_by_user_id, updated_by_user_id, created_at, updated_at)
           VALUES(?, ?, ?, ?, ?, ?, ?, ?, 'scheduled', 'manual', ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)""",
        (tenant_id, context["employee_id"], context["employee_user_id"], req_assign, client_id, site_id, shift_pagi, target_date, context["manager_id"], context["manager_id"]),
    ).lastrowid
    ros_part = conn.execute(
        """INSERT INTO employee_rosters(tenant_id, employee_id, employee_user_id, assignment_id, client_id, site_id, shift_id, roster_date, status, source, created_by_user_id, updated_by_user_id, created_at, updated_at)
           VALUES(?, ?, ?, ?, ?, ?, ?, ?, 'scheduled', 'manual', ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)""",
        (tenant_id, partner["employee_id"], partner["user_id"], part_assign, client_id, site_id, shift_malam, target_date, context["manager_id"], context["manager_id"]),
    ).lastrowid

    conn.commit()
    conn.close()

    return {
        "tenant_id": tenant_id,
        "site_id": site_id,
        "client_id": client_id,
        "target_date": target_date,
        "requester_roster_id": ros_req,
        "partner_roster_id": ros_part,
        "requester_employee_id": context["employee_id"],
        "requester_user_id": context["employee_user_id"],
        "requester_email": requester_email,
        "partner_employee_id": partner["employee_id"],
        "partner_user_id": partner["user_id"],
        "danru_user_id": danru_user_id,
        "danru_employee_id": danru_emp_id,
        "danru_email": danru_email,
        "shift_pagi": shift_pagi,
        "shift_malam": shift_malam,
    }


def test_superadmin_delegation_toggle_and_kpis(duty_coverage_app):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    data = _setup_shift_swap_scenario(db_path, context)

    with application.test_client() as client:
        _login(client, context)  # logs in as manager_operational (admin)
        csrf_hdr = {"X-CSRF-Token": "duty-coverage-csrf"}

        # 1. Test get list
        resp = client.get(f"/api/admin/approvals/shift-swap/list?site_id={data['site_id']}")
        assert resp.status_code == 200
        json_data = resp.get_json()
        assert json_data["ok"] is True
        assert "kpis" in json_data
        assert json_data["delegation_enabled"] is True

        # 2. Toggle delegation OFF
        toggle_resp = client.post(
            "/api/admin/approvals/shift-swap/delegation",
            json={"site_id": data["site_id"], "enabled": False},
            headers=csrf_hdr,
        )
        assert toggle_resp.status_code == 200
        assert toggle_resp.get_json()["enabled"] is False

        # 3. Verify it is now OFF
        resp2 = client.get(f"/api/admin/approvals/shift-swap/list?site_id={data['site_id']}")
        assert resp2.get_json()["delegation_enabled"] is False

        # 4. Toggle delegation back ON
        toggle_on = client.post(
            "/api/admin/approvals/shift-swap/delegation",
            json={"site_id": data["site_id"], "enabled": True},
            headers=csrf_hdr,
        )
        assert toggle_on.status_code == 200
        assert toggle_on.get_json()["enabled"] is True


def test_danru_workflow_and_atomic_roster_swap(duty_coverage_app):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    data = _setup_shift_swap_scenario(db_path, context)
    csrf_hdr = {"X-CSRF-Token": "duty-coverage-csrf"}

    # Log in as requester employee
    with application.test_client() as client:
        _login(client, context, role="employee", user_id=data["requester_user_id"], email=data["requester_email"])

        # 1. Fetch own rosters
        rosters_resp = client.get("/api/employee/shift-swap/my-rosters")
        assert rosters_resp.status_code == 200
        rosters_json = rosters_resp.get_json()
        assert rosters_json["ok"] is True
        assert len(rosters_json["data"]) >= 1

        # 2. Fetch colleagues
        colleagues_resp = client.get(f"/api/employee/shift-swap/colleagues?date={data['target_date']}")
        assert colleagues_resp.status_code == 200
        colleagues_json = colleagues_resp.get_json()
        assert colleagues_json["ok"] is True
        assert any(c["id"] == data["partner_employee_id"] for c in colleagues_json["data"])

        # 3. Submit swap request
        submit_resp = client.post(
            "/api/employee/shift-swap/submit",
            json={
                "requester_date": data["target_date"],
                "counterpart_employee_id": data["partner_employee_id"],
                "counterpart_date": data["target_date"],
                "reason": "Ada keperluan mendadak keluarga",
            },
            headers=csrf_hdr,
        )
        assert submit_resp.status_code == 200
        submit_json = submit_resp.get_json()
        assert submit_json["ok"] is True
        swap_id = submit_json["data"]["swap_id"]
        assert swap_id > 0

        # 4. Check my-requests
        my_req_resp = client.get("/api/employee/shift-swap/my-requests")
        assert my_req_resp.status_code == 200
        my_requests = my_req_resp.get_json()["data"]
        assert len(my_requests) >= 1
        assert my_requests[0]["id"] == swap_id

    # Now login as Danru
    with application.test_client() as danru_client:
        _login(danru_client, context, role="employee", user_id=data["danru_user_id"], email=data["danru_email"])

        # Danru views workspace
        ws_resp = danru_client.get("/dashboard/employee/shift-swap/danru")
        assert ws_resp.status_code == 200
        assert b"Otorisasi Tukar Jaga" in ws_resp.data

        # Danru fetches list
        list_resp = danru_client.get("/api/employee/shift-swap/danru/list")
        assert list_resp.status_code == 200
        danru_items = list_resp.get_json()["data"]
        assert any(item["id"] == swap_id for item in danru_items)

        # Danru approves request
        approve_resp = danru_client.post(
            f"/api/employee/shift-swap/danru/{swap_id}/approve",
            json={"note": "Disetujui Danru, personil pengganti terkonfirmasi siap."},
            headers=csrf_hdr,
        )
        assert approve_resp.status_code == 200
        assert approve_resp.get_json()["ok"] is True

    # Verify atomic roster swap in database
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    roster_rows = {
        r["id"]: r["shift_id"]
        for r in conn.execute(
            "SELECT id, shift_id FROM employee_rosters WHERE id IN (?, ?)",
            (data["requester_roster_id"], data["partner_roster_id"]),
        ).fetchall()
    }
    # Requester originally had shift_pagi, partner had shift_malam.
    # Now they must be swapped!
    assert roster_rows[data["requester_roster_id"]] == data["shift_malam"]
    assert roster_rows[data["partner_roster_id"]] == data["shift_pagi"]

    # Verify shift_swap_requests status is APPROVED / APPLIED
    swap_row = conn.execute(
        "SELECT status, decided_by_user_id FROM shift_swap_requests WHERE id = ?",
        (swap_id,),
    ).fetchone()
    assert swap_row["status"] in ("APPROVED", "APPLIED")
    assert swap_row["decided_by_user_id"] == data["danru_user_id"]
    conn.close()


def test_superadmin_fallback_takeover_and_rejection(duty_coverage_app):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    data = _setup_shift_swap_scenario(db_path, context)
    csrf_hdr = {"X-CSRF-Token": "duty-coverage-csrf"}

    # Create swap request directly using service
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    created = shift_swap_service.create_swap_request(
        conn,
        tenant_id=tenant_id,
        requester_user_id=data["requester_user_id"],
        requester_date=data["target_date"],
        counterpart_employee_id=data["partner_employee_id"],
        counterpart_date=data["target_date"],
        reason="Uji fallback takeover superadmin",
    )
    conn.commit()
    conn.close()
    swap_id = created["swap_id"]

    # Superadmin logs in and takes over approval
    with application.test_client() as client:
        _login(client, context)

        admin_approve = client.post(
            f"/api/admin/approvals/shift-swap/{swap_id}/approve",
            json={"note": "Fallback takeover disetujui langsung oleh Superadmin."},
            headers=csrf_hdr,
        )
        assert admin_approve.status_code == 200
        assert admin_approve.get_json()["ok"] is True

    # Verify atomic swap in DB
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    roster_rows = {
        r["id"]: r["shift_id"]
        for r in conn.execute(
            "SELECT id, shift_id FROM employee_rosters WHERE id IN (?, ?)",
            (data["requester_roster_id"], data["partner_roster_id"]),
        ).fetchall()
    }
    assert roster_rows[data["requester_roster_id"]] == data["shift_malam"]
    assert roster_rows[data["partner_roster_id"]] == data["shift_pagi"]
    conn.close()

    # Create another request to test rejection
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    # Reset rosters for another test
    conn.execute("UPDATE employee_rosters SET shift_id = ? WHERE id = ?", (data["shift_pagi"], data["requester_roster_id"]))
    conn.execute("UPDATE employee_rosters SET shift_id = ? WHERE id = ?", (data["shift_malam"], data["partner_roster_id"]))
    created2 = shift_swap_service.create_swap_request(
        conn,
        tenant_id=tenant_id,
        requester_user_id=data["requester_user_id"],
        requester_date=data["target_date"],
        counterpart_employee_id=data["partner_employee_id"],
        counterpart_date=data["target_date"],
        reason="Uji penolakan superadmin",
    )
    conn.commit()
    conn.close()
    swap_id2 = created2["swap_id"]

    with application.test_client() as client:
        _login(client, context)

        reject_resp = client.post(
            f"/api/admin/approvals/shift-swap/{swap_id2}/reject",
            json={"note": "Penugasan tidak memungkinkan untuk ditukar pada hari tersebut."},
            headers=csrf_hdr,
        )
        assert reject_resp.status_code == 200
        assert reject_resp.get_json()["ok"] is True

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    swap_row = conn.execute("SELECT status, decision_note FROM shift_swap_requests WHERE id = ?", (swap_id2,)).fetchone()
    assert swap_row["status"] in ("REJECTED", "CANCELLED")
    assert "tidak memungkinkan" in swap_row["decision_note"]
    conn.close()


def test_danru_dashboard_banner_visibility_and_toggle(duty_coverage_app):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    data = _setup_shift_swap_scenario(db_path, context)
    csrf_hdr = {"X-CSRF-Token": "duty-coverage-csrf"}

    # 1. Create a pending swap request for Danru's site
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    shift_swap_service.create_swap_request(
        conn,
        tenant_id=tenant_id,
        requester_user_id=data["requester_user_id"],
        requester_date=data["target_date"],
        counterpart_employee_id=data["partner_employee_id"],
        counterpart_date=data["target_date"],
        reason="Uji Danru banner visibility",
    )
    conn.commit()
    conn.close()

    # 2. Log in as Danru and check dashboards
    with application.test_client() as client:
        _login(client, context, role="employee", user_id=data["danru_user_id"], email=data["danru_email"])

        # Legacy dashboard /dashboard/pegawai
        resp_legacy = client.get("/dashboard/pegawai")
        assert resp_legacy.status_code == 200
        legacy_html = resp_legacy.get_data(as_text=True)
        assert b"Approval Tukar Jaga" in resp_legacy.data
        assert b"/dashboard/employee/shift-swap/danru" in resp_legacy.data
        assert b"1 Antrean" in resp_legacy.data
        requests_pane_html = legacy_html.split('data-dsbev1-pane="requests"', 1)[1].split(
            'data-dsbev1-pane="guard-tour"', 1
        )[0]
        assert "Approval Tukar Jaga" in requests_pane_html
        assert (
            legacy_html.index('id="dsbRegularizationCard"')
            < legacy_html.index("data-dsbev1-danru-card")
            < legacy_html.index('id="daily-report-card"')
        )

        # V2 dashboard /dashboard/pegawai-v2
        resp_v2 = client.get("/dashboard/pegawai-v2")
        assert resp_v2.status_code == 200
        assert b"Approval Tukar Jaga" in resp_v2.data
        assert b"/dashboard/employee/shift-swap/danru" in resp_v2.data

        # Alias URL /dashboard/employee/shift-swap/danru-approvals
        resp_alias = client.get("/dashboard/employee/shift-swap/danru-approvals")
        assert resp_alias.status_code == 200

    # 3. Disable delegation for the site as Admin
    with application.test_client() as admin_client:
        _login(admin_client, context)
        toggle_resp = admin_client.post(
            "/api/admin/approvals/shift-swap/delegation",
            json={"site_id": data["site_id"], "enabled": False},
            headers=csrf_hdr,
        )
        assert toggle_resp.status_code == 200

    # 4. Danru logs in again: banner should now be hidden!
    with application.test_client() as client:
        _login(client, context, role="employee", user_id=data["danru_user_id"], email=data["danru_email"])

        resp_legacy_off = client.get("/dashboard/pegawai")
        assert resp_legacy_off.status_code == 200
        assert b"Approval Tukar Jaga" not in resp_legacy_off.data

        resp_v2_off = client.get("/dashboard/pegawai-v2")
        assert resp_v2_off.status_code == 200
        assert b"Approval Tukar Jaga" not in resp_v2_off.data
