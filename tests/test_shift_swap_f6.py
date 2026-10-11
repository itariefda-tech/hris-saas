from __future__ import annotations

from datetime import datetime
import sqlite3

try:
    import pytest
except ImportError:
    class _PytestFallback:
        @staticmethod
        def raises(expected_exception):
            class _Context:
                def __enter__(self):
                    return self
                def __exit__(self, exc_type, exc_val, exc_tb):
                    if exc_type is None or not issubclass(exc_type, expected_exception):
                        raise AssertionError(f"Expected {expected_exception}, but got {exc_type}")
                    self.value = exc_val
                    return True
            return _Context()
    pytest = _PytestFallback()

import app as presensi

from services.approval_routing import ApprovalRoutingService
from services.shift_swap import ShiftSwapError, ShiftSwapService
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app
from tests.test_duty_coverage_phase2_candidates import _add_candidate
from tests.test_duty_coverage_phase3_planned import _enable_phase3


NOW = datetime(2026, 8, 1, 8, 0, 0)


def _actor(user_id, employee_id, tenant_id, role="employee", *permissions):
    return {
        "user_id": user_id,
        "employee_id": employee_id,
        "tenant_id": tenant_id,
        "role": role,
        "permissions": set(permissions),
    }


def _setup(db_path, context, *, first_date="2026-08-20", second_date="2026-08-21"):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    tenant_id = context["tenant_id"]
    requester_assignment = conn.execute(
        """INSERT INTO assignments(employee_id,employee_user_id,tenant_id,client_id,site_id,
           job_title,start_date,status,created_at,updated_at)
           VALUES(?,?,?,?,?,'Security Officer','2026-01-01','ACTIVE',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)""",
        (context["employee_id"],context["employee_user_id"],tenant_id,context["client_id"],context["site_id"]),
    ).lastrowid
    partner = _add_candidate(conn, context, "ShiftSwapPartner")
    off_shift = conn.execute(
        """INSERT INTO shifts(name,code,start_time,end_time,is_active,tenant_id,scope_type,site_id,is_overnight,is_off_day,created_at,updated_at)
           VALUES('Off Tukar','SS-OFF','00:00','00:00',1,?,'SITE',?,0,1,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)""",
        (tenant_id,context["site_id"]),
    ).lastrowid
    night_shift = conn.execute(
        """INSERT INTO shifts(name,code,start_time,end_time,is_active,tenant_id,scope_type,site_id,is_overnight,is_off_day,created_at,updated_at)
           VALUES('Malam Tukar','SS-NIGHT','23:00','07:00',1,?,'SITE',?,1,0,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)""",
        (tenant_id,context["site_id"]),
    ).lastrowid
    conn.execute("UPDATE employee_rosters SET assignment_id=?,roster_date=?,updated_at='v1' WHERE id=?", (requester_assignment,first_date,context["roster_id"]))
    rows = {}
    for key, employee, duty_date, shift_id in (
        ("requester_off", {"employee_id":context["employee_id"],"user_id":context["employee_user_id"],"assignment_id":requester_assignment}, second_date, off_shift),
        ("partner_off", partner, first_date, off_shift),
        ("partner_duty", partner, second_date, night_shift),
    ):
        rows[key] = conn.execute(
            """INSERT INTO employee_rosters(tenant_id,employee_id,employee_user_id,assignment_id,client_id,site_id,shift_id,roster_date,status,source,created_by_user_id,updated_by_user_id,created_at,updated_at)
               VALUES(?,?,?,?,?,?,?,?, 'scheduled','manual',?,?,CURRENT_TIMESTAMP,'v1')""",
            (tenant_id,employee["employee_id"],employee["user_id"],employee["assignment_id"],context["client_id"],context["site_id"],shift_id,duty_date,context["manager_id"],context["manager_id"]),
        ).lastrowid
    rows["night_shift"] = night_shift
    rows["off_shift"] = off_shift
    routing = ApprovalRoutingService(conn, tenant_id, feature_enabled=True, clock=lambda: NOW)
    admin = _actor(context["manager_id"], 0, tenant_id, "manager_operational", "approval.routing.manage", "approval.routine.decide")
    routing.create_assignment(
        {"approval_type":"shift_swap","scope_type":"SITE","scope_id":context["site_id"],"step_type":"ADMIN","user_id":context["manager_id"],"assignment_role":"PRIMARY","effective_from":"2026-01-01"},
        actor=admin,
    )
    policy = routing.create_policy(
        {"approval_type":"shift_swap","scope_type":"SITE","scope_id":context["site_id"],"route_key":"coordinator_or_admin","sla_minutes":240,"effective_from":"2026-01-01"},
        actor=admin,
    )
    routing.activate_policy(policy["policy_key"], actor=admin)
    conn.commit()
    return conn, partner, rows, admin


def test_shift_swap_requires_partner_then_applies_all_rosters_atomically(duty_coverage_app):
    _, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    conn, partner, rows, admin = _setup(db_path, context)
    service = ShiftSwapService(conn, tenant_id, feature_enabled=True, clock=lambda: NOW)
    requester = _actor(context["employee_user_id"], context["employee_id"], tenant_id)
    partner_actor = _actor(partner["user_id"], partner["employee_id"], tenant_id)

    created = service.create(
        {"requester_roster_id":context["roster_id"],"partner_roster_id":rows["partner_duty"],"reason":"Tukar jadwal keluarga"},
        actor=requester,
    )
    assert created["status"] == "PENDING_PARTNER"
    consented = service.partner_decide(created["swap_key"], accept=True, actor=partner_actor)
    assert consented["status"] == "PENDING_APPROVAL"
    assert consented["approval"]["steps"][0]["step_type"] == "ADMIN"

    result = service.decide(
        created["swap_key"],
        {"decision":"APPROVE","request_key":"shift-swap-decision-0001"},
        actor=admin,
    )
    assert result["shift_swap"]["status"] == "APPLIED"
    rosters = {row["id"]: dict(row) for row in conn.execute(
        "SELECT id,shift_id,source,source_reference FROM employee_rosters WHERE id IN (?,?,?,?)",
        (context["roster_id"],rows["requester_off"],rows["partner_off"],rows["partner_duty"]),
    )}
    assert rosters[context["roster_id"]]["shift_id"] == rows["off_shift"]
    assert rosters[rows["partner_off"]]["shift_id"] == context["shift_id"]
    assert rosters[rows["requester_off"]]["shift_id"] == rows["night_shift"]
    assert {row["source"] for row in rosters.values()} == {"shift_swap"}
    assert conn.execute("SELECT COUNT(*) FROM shift_swap_events WHERE event_type='APPROVED_APPLIED'").fetchone()[0] == 1
    conn.close()


def test_shift_swap_cutoff_and_locked_roster_fail_without_request(duty_coverage_app):
    _, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    conn, partner, rows, _admin = _setup(db_path, context)
    requester = _actor(context["employee_user_id"], context["employee_id"], tenant_id)
    service = ShiftSwapService(conn, tenant_id, feature_enabled=True, clock=lambda: datetime(2026,8,20,0,0,0))
    with pytest.raises(ShiftSwapError) as cutoff:
        service.create({"requester_roster_id":context["roster_id"],"partner_roster_id":rows["partner_duty"],"reason":"Terlambat"}, actor=requester)
    assert cutoff.value.code == "shift_swap_cutoff_closed"
    conn.execute("""UPDATE employee_rosters
                    SET work_mode_policy_id=1,work_mode_policy_version_id=1,
                        work_mode_policy_snapshot='{}',work_mode='ONSITE',
                        locked_at='2026-08-01 00:00:00'
                    WHERE id=?""", (rows["partner_off"],))
    service = ShiftSwapService(conn, tenant_id, feature_enabled=True, clock=lambda: NOW)
    with pytest.raises(ShiftSwapError) as locked:
        service.create({"requester_roster_id":context["roster_id"],"partner_roster_id":rows["partner_duty"],"reason":"Locked"}, actor=requester)
    assert locked.value.code == "shift_swap_roster_locked"
    assert conn.execute("SELECT COUNT(*) FROM shift_swap_requests").fetchone()[0] == 0
    conn.close()


def test_shift_swap_apply_failure_rolls_back_every_roster(duty_coverage_app):
    _, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    conn, partner, rows, admin = _setup(db_path, context)
    service = ShiftSwapService(conn, tenant_id, feature_enabled=True, clock=lambda: NOW)
    requester = _actor(context["employee_user_id"], context["employee_id"], tenant_id)
    partner_actor = _actor(partner["user_id"], partner["employee_id"], tenant_id)
    created = service.create({"requester_roster_id":context["roster_id"],"partner_roster_id":rows["partner_duty"],"reason":"Uji rollback"}, actor=requester)
    service.partner_decide(created["swap_key"], accept=True, actor=partner_actor)
    before = {row["id"]: row["shift_id"] for row in conn.execute("SELECT id,shift_id FROM employee_rosters WHERE id IN (?,?,?,?)", (context["roster_id"],rows["requester_off"],rows["partner_off"],rows["partner_duty"]))}
    conn.execute(
        f"""CREATE TRIGGER fail_second_swap BEFORE UPDATE OF source ON employee_rosters
            WHEN NEW.source='shift_swap' AND NEW.id={int(rows['partner_off'])}
            BEGIN SELECT RAISE(ABORT,'forced atomic failure'); END"""
    )
    with pytest.raises(sqlite3.IntegrityError):
        service.decide(created["swap_key"], {"decision":"APPROVE","request_key":"shift-swap-decision-rollback"}, actor=admin)
    after = {row["id"]: row["shift_id"] for row in conn.execute("SELECT id,shift_id FROM employee_rosters WHERE id IN (?,?,?,?)", (context["roster_id"],rows["requester_off"],rows["partner_off"],rows["partner_duty"]))}
    assert after == before
    assert conn.execute("SELECT status FROM shift_swap_requests WHERE swap_key=?", (created["swap_key"],)).fetchone()[0] == "PENDING_APPROVAL"
    conn.close()


def test_either_participant_can_cancel_before_danru_decision(duty_coverage_app):
    _, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    conn, partner, rows, _admin = _setup(db_path, context)
    service = ShiftSwapService(conn, tenant_id, feature_enabled=True, clock=lambda: NOW)
    requester = _actor(context["employee_user_id"], context["employee_id"], tenant_id)
    partner_actor = _actor(partner["user_id"], partner["employee_id"], tenant_id)
    created = service.create({"requester_roster_id":context["roster_id"],"partner_roster_id":rows["partner_duty"],"reason":"Batal setelah consent"}, actor=requester)
    consented = service.partner_decide(created["swap_key"], accept=True, actor=partner_actor)
    cancelled = service.cancel(created["swap_key"], actor=partner_actor)
    assert cancelled["status"] == "CANCELLED"
    task = ApprovalRoutingService(conn, tenant_id, feature_enabled=True).repository.task(consented["approval_task_key"])
    assert task["routing_status"] == "INVALIDATED"
    assert all(step["status"] == "INVALIDATED" for step in task["steps"])
    conn.close()


def test_mobile_employee_can_load_options_and_create_shift_swap(duty_coverage_app, monkeypatch):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    conn, _partner, rows, _admin = _setup(
        db_path, context, first_date="2026-10-20", second_date="2026-10-21"
    )
    employee = dict(conn.execute("SELECT * FROM employees WHERE id=?", (context["employee_id"],)).fetchone())
    conn.close()
    application.config["APPROVAL_ROUTING_ENABLED"] = True
    _enable_phase3(application, tenant_id)
    monkeypatch.setenv("MOBILE_API_ENABLED", "1")
    user = presensi.User(
        id=context["employee_user_id"], email="requester@test.local", role="employee",
        name="Requester", tier="enterprise", tenant_id=tenant_id,
    )
    monkeypatch.setattr(presensi, "_mobile_bearer_identity", lambda: ((user, employee, tenant_id), {}, None))
    headers = {
        "X-Mobile-API-Version":"1", "X-Mobile-App-Version":"1.2.0",
        "X-Mobile-Build":"12", "X-Mobile-Platform":"android",
    }
    with application.test_client() as client:
        options = client.get("/api/v1/mobile/employee/shift-swaps/options", headers=headers)
        assert options.status_code == 200, options.get_json()
        assert len(options.get_json()["data"]["own_rosters"]) == 1
        created = client.post(
            "/api/v1/mobile/employee/shift-swaps",
            json={"requester_roster_id":context["roster_id"],"partner_roster_id":rows["partner_duty"],"reason":"Dari Android"},
            headers=headers,
        )
        assert created.status_code == 201, created.get_json()
        assert created.get_json()["data"]["status"] == "PENDING_PARTNER"
        history = client.get("/api/v1/mobile/employee/shift-swaps", headers=headers)
        assert history.status_code == 200
        assert history.get_json()["data"]["items"][0]["participant_role"] == "REQUESTER"


def test_central_fallback_can_decide_from_admin_control_plane(duty_coverage_app):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    conn, partner, rows, _admin = _setup(db_path, context)
    service = ShiftSwapService(conn, tenant_id, feature_enabled=True, clock=lambda: NOW)
    requester = _actor(context["employee_user_id"], context["employee_id"], tenant_id)
    partner_actor = _actor(partner["user_id"], partner["employee_id"], tenant_id)
    created = service.create({"requester_roster_id":context["roster_id"],"partner_roster_id":rows["partner_duty"],"reason":"Fallback pusat"}, actor=requester)
    service.partner_decide(created["swap_key"], accept=True, actor=partner_actor)
    conn.commit()
    conn.close()
    application.config["APPROVAL_ROUTING_ENABLED"] = True
    _enable_phase3(application, tenant_id)
    permissions = presensi._default_role_permissions("manager_operational")
    permissions.update({"approval.routing.manage":True,"approval.routine.decide":True})
    presensi._set_tenant_role_policy(tenant_id, "manager_operational", permissions)
    with application.test_client() as client:
        _login(client, context)
        overview = client.get("/dashboard/admin/approval-routing/api")
        assert overview.status_code == 200, overview.get_json()
        item = overview.get_json()["data"]["shift_swaps"][0]
        decision = client.post(
            f"/dashboard/admin/approval-routing/api/shift-swaps/{created['swap_key']}/decision",
            json={"decision":"APPROVE","expected_domain_revision":item["revision"],"expected_routing_revision":item["approval"]["revision"],"request_key":"central-shift-swap-decision"},
            headers={"X-CSRF-Token":"duty-coverage-csrf"},
        )
        assert decision.status_code == 200, decision.get_json()
        assert decision.get_json()["data"]["shift_swap"]["status"] == "APPLIED"
