from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from tests.test_attendance_calculation_stage5 import _seed_stage5_base


def _leave_actor() -> presensi.User:
    return presensi.User(
        id=59930,
        email="leave.admin@test.local",
        role="hr_superadmin",
        name="Leave Admin",
        tier="enterprise",
        tenant_id=50100,
    )


def _leave_employee() -> presensi.User:
    return presensi.User(
        id=50400,
        email="stage5@test.local",
        role="employee",
        name="Stage5 Worker",
        tier="enterprise",
        tenant_id=50100,
    )


def _prepare_leave_db(tmp_path, monkeypatch) -> tuple[presensi.User, presensi.User]:
    db_path = tmp_path / "leave_policy_toggle.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    actor = _leave_actor()
    employee = _leave_employee()
    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tenant_id, tier, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (actor.id, actor.email, actor.name, actor.role, "hash", 1, actor.tenant_id, actor.tier, presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()
    return actor, employee


def test_leave_policy_can_disable_annual_leave_for_outsource_scope(tmp_path, monkeypatch):
    actor, employee = _prepare_leave_db(tmp_path, monkeypatch)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    presensi._set_global_addons([presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE])
    current_user = {"user": actor}
    monkeypatch.setattr(presensi, "_current_user", lambda: current_user["user"])

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-test"}

    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {"id": actor.id, "role": actor.role, "email": actor.email}
            session["csrf_token"] = "csrf-test"

        page_response = client.get("/dashboard/admin/policies?tab=policies&policy_child_tab=leave-policy")
        assert page_response.status_code == 302
        assert "/dashboard/admin/employee-capabilities" in page_response.headers["Location"]

        save_response = client.post(
            "/dashboard/admin/policies/leave-policy/save",
            data={
                "csrf_token": "csrf-test",
                "name": "Outsource Security Leave Policy",
                "scope_type": "SITE",
                "client_id": "50200",
                "site_id": "50300",
                "employee_id": "",
                "effective_from": "01-07-2026",
                "effective_to": "",
                "enable_leave_request": "1",
                "annual_enabled": "0",
                "sick_enabled": "1",
                "permission_enabled": "1",
                "special_enabled": "1",
                "unpaid_enabled": "1",
                "status": "active",
            },
            headers=headers,
            follow_redirects=False,
        )
        assert save_response.status_code == 302
        assert save_response.headers["Location"].endswith("policy_child_tab=list&site_id=50300#leave-policy-section")
        policy_id = presensi._list_leave_policies(actor)[0]["id"]
        saved_page = client.get("/dashboard/admin/policies?tab=policies&policy_child_tab=leave-policy")
        assert saved_page.status_code == 302
        assert "/dashboard/admin/employee-capabilities" in saved_page.headers["Location"]

        current_user["user"] = employee
        with client.session_transaction() as session:
            session["user"] = {"id": employee.id, "role": employee.role, "email": employee.email}
            session["csrf_token"] = "csrf-test"

        employee_page = client.get("/dashboard/pegawai-enterprise/attendance/permission")
        assert employee_page.status_code == 200
        employee_html = employee_page.get_data(as_text=True)
        assert 'value="annual"' not in employee_html
        assert 'value="sick"' in employee_html

        blocked = client.post(
            "/api/leave/request",
            json={
                "permission_type": "annual",
                "date_from": "2026-07-18",
                "date_to": "2026-07-18",
                "reason": "Annual leave should be disabled.",
            },
            headers=headers,
        )
        assert blocked.status_code == 400
        assert "Annual Leave / Cuti Tahunan tidak aktif" in blocked.get_json()["message"]

        allowed = client.post(
            "/api/leave/request",
            json={
                "permission_type": "sick",
                "date_from": "2026-07-19",
                "date_to": "2026-07-19",
                "reason": "Medical rest.",
            },
            headers=headers,
        )
        assert allowed.status_code == 200
        assert allowed.get_json()["data"]["type"] == "sakit"

        current_user["user"] = actor
        with client.session_transaction() as session:
            session["user"] = {"id": actor.id, "role": actor.role, "email": actor.email}
            session["csrf_token"] = "csrf-test"
        update_response = client.post(
            "/dashboard/admin/policies/leave-policy/save",
            data={
                "csrf_token": "csrf-test",
                "policy_id": str(policy_id),
                "name": "Outsource Security Leave Policy",
                "scope_type": "SITE",
                "client_id": "50200",
                "site_id": "50300",
                "employee_id": "",
                "effective_from": "01-07-2026",
                "effective_to": "",
                "enable_leave_request": "1",
                "annual_enabled": "1",
                "sick_enabled": "1",
                "permission_enabled": "1",
                "special_enabled": "1",
                "unpaid_enabled": "1",
                "status": "active",
            },
            headers=headers,
            follow_redirects=False,
        )
        assert update_response.status_code == 302

        current_user["user"] = employee
        with client.session_transaction() as session:
            session["user"] = {"id": employee.id, "role": employee.role, "email": employee.email}
            session["csrf_token"] = "csrf-test"
        updated_employee_page = client.get("/dashboard/pegawai-enterprise/attendance/permission")
        assert updated_employee_page.status_code == 200
        assert 'value="annual"' in updated_employee_page.get_data(as_text=True)


def test_policy_workspace_preview_resolves_attendance_and_leave_independently(tmp_path, monkeypatch):
    actor, _employee = _prepare_leave_db(tmp_path, monkeypatch)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(presensi, "_current_user", lambda: actor)
    presensi._set_global_addons([presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE])
    attendance_id = presensi._create_policy(
        scope_type="SITE", client_id=None, site_id=50300, shift_id=None,
        effective_from="2026-07-01", effective_to=None, work_duration_minutes=None,
        grace_minutes=None, late_threshold_minutes=None, allow_gps=0, require_selfie=0,
        allow_qr=1, auto_checkout=0, cutoff_time=None, tenant_id=50100,
    )
    leave_policy = presensi._upsert_leave_policy({
        "name": "Project Leave", "scope_type": "SITE", "site_id": "50300",
        "effective_from": "2026-07-01", "enable_leave_request": "1",
        "annual_enabled": "0", "sick_enabled": "1", "permission_enabled": "1",
        "special_enabled": "1", "unpaid_enabled": "1",
    }, actor)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {"id": actor.id, "role": actor.role, "email": actor.email}
            session["csrf_token"] = "csrf-test"
        response = client.get(
            "/dashboard/admin/policies?tab=policies&policy_child_tab=list"
            "&site_id=50300&preview_employee_id=50500&preview_date=2026-07-18"
        )
        assert response.status_code == 302
        assert "/dashboard/admin/employee-capabilities" in response.headers["Location"]
        resolved_attendance = presensi._resolve_attendance_policy(
            site_id=50300, client_id=50200, shift_id=None, as_of_date="2026-07-18",
        )
        resolved_leave = presensi._resolve_leave_policy_for_context(
            employee_id=50500, client_id=50200, site_id=50300, tenant_id=50100, date_key="2026-07-18",
        )
        assert resolved_attendance["policy_id"] == attendance_id
        assert resolved_attendance["allow_gps"] == 0
        assert resolved_attendance["allow_qr"] == 1
        assert resolved_leave["id"] == leave_policy["id"]
        assert resolved_leave["annual_enabled"] == 0
        assert resolved_leave["sick_enabled"] == 1


def test_policy_update_cannot_take_another_tenants_record(tmp_path, monkeypatch):
    actor, _employee = _prepare_leave_db(tmp_path, monkeypatch)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(presensi, "_current_user", lambda: actor)
    presensi._set_global_addons([presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE])
    conn = presensi._db_connect()
    try:
        now = presensi._now_ts()
        conn.execute(
            "INSERT INTO tenants (id, name, slug, organization_type, status, created_at) "
            "VALUES (60100, 'Other Tenant', 'other-policy-tenant', 'outsourcing_workforce', 'active', ?)",
            (now,),
        )
        conn.execute(
            "INSERT INTO clients (id, tenant_id, name, address, office_email, office_phone, "
            "pic_name, pic_title, pic_phone, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (60200, 60100, "Other Client", "Jakarta", "other@test.local", "021", "PIC", "Ops", "0800", now),
        )
        conn.execute(
            "INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at) "
            "VALUES (60300, 60100, 60200, 'Other Site', 'Asia/Jakarta', 1, ?)",
            (now,),
        )
        attendance_id = conn.execute(
            "INSERT INTO employee_capability_attendance_rules (tenant_id, scope_type, site_id, effective_from, allow_gps, allow_qr) "
            "VALUES (60100, 'SITE', 60300, '2026-07-01', 1, 1)"
        ).lastrowid
        leave_id = conn.execute(
            "INSERT INTO employee_capability_leave_rules (tenant_id, scope_type, site_id, name, effective_from) "
            "VALUES (60100, 'SITE', 60300, 'Other Leave', '2026-07-01')"
        ).lastrowid
        mismatched_leave_id = conn.execute(
            "INSERT INTO employee_capability_leave_rules (tenant_id, scope_type, site_id, name, effective_from) "
            "VALUES (60100, 'SITE', 50300, 'Mismatched Tenant', '2026-07-01')"
        ).lastrowid
        conn.commit()
    finally:
        conn.close()

    assert mismatched_leave_id not in {row["id"] for row in presensi._list_leave_policies(actor)}
    resolved_leave = presensi._resolve_leave_policy_for_context(
        employee_id=50500, client_id=50200, site_id=50300,
        tenant_id=50100, date_key="2026-07-18",
    )
    assert resolved_leave["id"] is None

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {"id": actor.id, "role": actor.role, "email": actor.email}
            session["csrf_token"] = "csrf-test"
        for action in ("update", "end", "delete"):
            response = client.post(
                f"/dashboard/admin/policies/{attendance_id}/{action}",
                data={"csrf_token": "csrf-test"},
            )
            assert response.status_code == 403
        create_foreign = client.post(
            "/dashboard/admin/policies/create",
            data={
                "csrf_token": "csrf-test", "scope_type": "SITE", "site_id": "60300",
                "effective_from": "2026-07-01", "allow_gps": "1", "allow_qr": "1",
            },
        )
        assert create_foreign.status_code == 403
        response = client.post(
            "/dashboard/admin/policies/leave-policy/save",
            data={
                "csrf_token": "csrf-test", "policy_id": str(leave_id),
                "name": "Hijacked Leave", "scope_type": "SITE", "site_id": "50300",
                "effective_from": "2026-07-01", "enable_leave_request": "1",
            },
        )
        assert response.status_code == 403
        create_foreign_leave = client.post(
            "/dashboard/admin/policies/leave-policy/save",
            data={
                "csrf_token": "csrf-test", "name": "Foreign Leave", "scope_type": "SITE",
                "site_id": "60300", "effective_from": "2026-07-01",
            },
        )
        assert create_foreign_leave.status_code == 403

    conn = presensi._db_connect()
    try:
        assert conn.execute(
            "SELECT allow_gps FROM employee_capability_attendance_rules WHERE id = ?", (attendance_id,)
        ).fetchone()["allow_gps"] == 1
        assert conn.execute(
            "SELECT name FROM employee_capability_leave_rules WHERE id = ?", (leave_id,)
        ).fetchone()["name"] == "Other Leave"
    finally:
        conn.close()


def test_leave_request_employee_lifecycle_adapter_keeps_approval_internal(tmp_path, monkeypatch):
    _actor, employee = _prepare_leave_db(tmp_path, monkeypatch)
    current_user = {"user": employee}
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(presensi, "_current_user", lambda: current_user["user"])
    presensi._set_global_addons([presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE])

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-test"}

    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {"id": employee.id, "role": employee.role, "email": employee.email}
            session["csrf_token"] = "csrf-test"

        draft = client.post(
            "/api/leave/request",
            json={
                "request_action": "draft",
                "permission_type": "sick",
                "date_from": "2026-07-20",
                "date_to": "2026-07-20",
                "reason": "Medical rest draft.",
            },
            headers=headers,
        )
        assert draft.status_code == 200
        draft_payload = draft.get_json()["data"]
        assert draft_payload["status"] == "draft"
        assert draft_payload["status_label"] == "Draft"
        assert draft_payload["can_submit"] is True
        assert draft_payload["can_cancel"] is True

        page_with_draft = client.get("/dashboard/pegawai-enterprise/attendance/permission")
        assert page_with_draft.status_code == 200
        page_html = page_with_draft.get_data(as_text=True)
        assert 'data-v2-leave-save-draft' in page_html
        assert 'data-v2-leave-submit-main' in page_html
        assert 'data-v2-leave-submit="' in page_html
        assert 'data-v2-leave-cancel="' in page_html

        duplicate = client.post(
            "/api/leave/request",
            json={
                "request_action": "submit",
                "permission_type": "sick",
                "date_from": "2026-07-20",
                "date_to": "2026-07-20",
                "reason": "Duplicate while draft exists.",
            },
            headers=headers,
        )
        assert duplicate.status_code == 400
        assert "Rentang izin sudah memiliki pengajuan aktif" in duplicate.get_json()["message"]

        current_user["user"] = _actor
        with client.session_transaction() as session:
            session["user"] = {"id": _actor.id, "role": _actor.role, "email": _actor.email}
            session["csrf_token"] = "csrf-test"

        pending_queue = client.get("/api/leave/pending", headers=headers)
        assert pending_queue.status_code == 200
        assert pending_queue.get_json()["data"] == []

        draft_approval = client.post(
            "/api/leave/approve",
            json={"id": draft_payload["id"], "action": "approve"},
            headers=headers,
        )
        assert draft_approval.status_code == 400
        assert draft_approval.get_json()["message"] == "Pengajuan sudah diproses."

        current_user["user"] = employee
        with client.session_transaction() as session:
            session["user"] = {"id": employee.id, "role": employee.role, "email": employee.email}
            session["csrf_token"] = "csrf-test"

        submitted = client.post(
            f"/api/leave/requests/{draft_payload['id']}/submit",
            json={},
            headers=headers,
        )
        assert submitted.status_code == 200
        submitted_payload = submitted.get_json()["data"]
        assert submitted_payload["status"] == "pending"
        assert submitted_payload["status_label"] == "Submitted"
        assert submitted_payload["can_submit"] is False
        assert submitted_payload["can_cancel"] is True

        cancelled = client.post(
            f"/api/leave/requests/{draft_payload['id']}/cancel",
            json={"note": "Employee cancelled before approval."},
            headers=headers,
        )
        assert cancelled.status_code == 200
        assert cancelled.get_json()["data"]["status_label"] == "Cancelled"

        current_user["user"] = _actor
        with client.session_transaction() as session:
            session["user"] = {"id": _actor.id, "role": _actor.role, "email": _actor.email}
            session["csrf_token"] = "csrf-test"

        cancelled_queue = client.get("/api/leave/pending", headers=headers)
        assert cancelled_queue.status_code == 200
        assert cancelled_queue.get_json()["data"] == []

        cancelled_approval = client.post(
            "/api/leave/approve",
            json={"id": draft_payload["id"], "action": "approve"},
            headers=headers,
        )
        assert cancelled_approval.status_code == 400
        assert cancelled_approval.get_json()["message"] == "Pengajuan sudah diproses."

        current_user["user"] = employee
        with client.session_transaction() as session:
            session["user"] = {"id": employee.id, "role": employee.role, "email": employee.email}
            session["csrf_token"] = "csrf-test"

        mine = client.get("/api/leave/my")
        assert mine.status_code == 200
        assert mine.get_json()["data"][0]["status_label"] == "Cancelled"

        replacement = client.post(
            "/api/leave/request",
            json={
                "request_action": "submit",
                "permission_type": "sick",
                "date_from": "2026-07-20",
                "date_to": "2026-07-20",
                "reason": "Replacement after cancel.",
            },
            headers=headers,
        )
        assert replacement.status_code == 200
        assert replacement.get_json()["data"]["status_label"] == "Submitted"

        current_user["user"] = _actor
        with client.session_transaction() as session:
            session["user"] = {"id": _actor.id, "role": _actor.role, "email": _actor.email}
            session["csrf_token"] = "csrf-test"

        replacement_queue = client.get("/api/leave/pending", headers=headers)
        assert replacement_queue.status_code == 200
        assert [item["id"] for item in replacement_queue.get_json()["data"]] == [
            replacement.get_json()["data"]["id"]
        ]

    conn = presensi._db_connect()
    try:
        statuses = [
            row["status"]
            for row in conn.execute("SELECT status FROM leave_requests ORDER BY id").fetchall()
        ]
    finally:
        conn.close()
    assert statuses == ["cancelled", "pending"]
    assert presensi._list_leave_active_for_date("2026-07-20") == []


def test_leave_request_capability_enforcement_is_default_off_and_rollout_safe(tmp_path, monkeypatch):
    _actor, employee = _prepare_leave_db(tmp_path, monkeypatch)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(presensi, "_current_user", lambda: employee)
    conn = presensi._db_connect()
    try:
        setting_id = conn.execute(
            """
            INSERT INTO employee_capability_settings
                (tenant_id, scope_type, effective_from, status, revision, created_at)
            VALUES (50100, 'TENANT', '2026-01-01', 'active', 1, ?)
            """,
            (presensi._now_ts(),),
        ).lastrowid
        conn.execute(
            "INSERT INTO employee_capability_values (setting_id, capability_key, enabled, updated_at) VALUES (?, 'leave.permission', 0, ?)",
            (setting_id, presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-test"}
    payload = {
        "request_action": "draft",
        "permission_type": "permission",
        "date_from": "2026-07-25",
        "date_to": "2026-07-25",
        "reason": "Capability rollout verification.",
    }
    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {"id": employee.id, "role": employee.role, "email": employee.email}
            session["csrf_token"] = "csrf-test"

        monkeypatch.delenv("EMPLOYEE_CAPABILITY_ENFORCEMENT_ENABLED", raising=False)
        allowed = client.post("/api/leave/request", json=payload, headers=headers)
        assert allowed.status_code == 200
        draft_id = allowed.get_json()["data"]["id"]

        payload["date_from"] = payload["date_to"] = "2026-07-26"
        monkeypatch.setenv("EMPLOYEE_CAPABILITY_ENFORCEMENT_ENABLED", "1")
        blocked = client.post("/api/leave/request", json=payload, headers=headers)
        assert blocked.status_code == 403
        assert blocked.get_json()["data"]["code"] == "CAPABILITY_DISABLED"
        assert blocked.get_json()["data"]["capability_key"] == "leave.permission"
        submit_blocked = client.post(
            f"/api/leave/requests/{draft_id}/submit", json={}, headers=headers,
        )
        assert submit_blocked.status_code == 403
        assert submit_blocked.get_json()["data"]["capability_key"] == "leave.permission"
