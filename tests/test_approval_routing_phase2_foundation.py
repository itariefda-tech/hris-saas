from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
import shutil
import sqlite3

import pytest

import app as presensi
from services.approval_routing import (
    APPROVAL_TYPE_REGISTRY,
    ApprovalRoutingError,
    ApprovalRoutingService,
    ensure_schema,
    rollback_schema,
)
from services.approval_routing.foundation import material_checksum
from services.approval_routing.registry import APPROVAL_PERMISSION_LABELS, ROUTE_STEPS


class MutableClock:
    def __init__(self, value: datetime):
        self.value = value

    def __call__(self) -> datetime:
        return self.value


@pytest.fixture()
def routing_db(tmp_path):
    db_path = tmp_path / "approval-routing-phase2.db"
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(
        """
        CREATE TABLE tenants (
          id INTEGER PRIMARY KEY,
          name TEXT NOT NULL
        );
        CREATE TABLE users (
          id INTEGER PRIMARY KEY,
          email TEXT NOT NULL UNIQUE,
          role TEXT NOT NULL,
          is_active INTEGER NOT NULL DEFAULT 1,
          tenant_id INTEGER,
          FOREIGN KEY(tenant_id) REFERENCES tenants(id)
        );
        CREATE TABLE clients (
          id INTEGER PRIMARY KEY,
          name TEXT NOT NULL,
          tenant_id INTEGER NOT NULL,
          FOREIGN KEY(tenant_id) REFERENCES tenants(id)
        );
        CREATE TABLE sites (
          id INTEGER PRIMARY KEY,
          name TEXT NOT NULL,
          client_id INTEGER NOT NULL,
          tenant_id INTEGER NOT NULL,
          FOREIGN KEY(client_id) REFERENCES clients(id),
          FOREIGN KEY(tenant_id) REFERENCES tenants(id)
        );
        CREATE TABLE domain_stub (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          tenant_id INTEGER NOT NULL,
          domain_reference TEXT NOT NULL,
          decision TEXT NOT NULL
        );
        INSERT INTO tenants(id, name) VALUES (1, 'Tenant A'), (2, 'Tenant B');
        INSERT INTO clients(id, name, tenant_id) VALUES
          (10, 'Client A1', 1), (11, 'Client A2', 1), (20, 'Client B1', 2);
        INSERT INTO sites(id, name, client_id, tenant_id) VALUES
          (100, 'Site A1', 10, 1), (101, 'Site A1-2', 10, 1),
          (110, 'Site A2', 11, 1), (200, 'Site B1', 20, 2);
        INSERT INTO users(id, email, role, is_active, tenant_id) VALUES
          (1, 'admin-a@test.local', 'hr_superadmin', 1, 1),
          (2, 'supervisor-a@test.local', 'supervisor', 1, 1),
          (3, 'backup-a@test.local', 'supervisor', 1, 1),
          (4, 'requester-a@test.local', 'employee', 1, 1),
          (5, 'manager-a@test.local', 'manager_operational', 1, 1),
          (6, 'coordinator-a@test.local', 'employee', 1, 1),
          (21, 'admin-b@test.local', 'hr_superadmin', 1, 2),
          (22, 'supervisor-b@test.local', 'supervisor', 1, 2),
          (24, 'requester-b@test.local', 'employee', 1, 2);
        """
    )
    ensure_schema(conn)
    conn.commit()
    yield db_path, conn
    conn.close()


def _actor(user_id: int, tenant_id: int, role: str, *permissions: str) -> dict:
    return {
        "user_id": user_id,
        "tenant_id": tenant_id,
        "role": role,
        "permissions": set(permissions),
    }


def _admin(*permissions: str) -> dict:
    return _actor(1, 1, "hr_superadmin", *permissions)


def _supervisor(user_id: int = 2, *permissions: str) -> dict:
    return _actor(user_id, 1, "supervisor", *permissions)


def _service(conn: sqlite3.Connection, *, enabled: bool = True, clock=None) -> ApprovalRoutingService:
    return ApprovalRoutingService(
        conn,
        1,
        feature_enabled=enabled,
        clock=clock or MutableClock(datetime(2026, 8, 17, 8, 0, 0)),
    )


def _assignment(
    service: ApprovalRoutingService,
    *,
    scope_type: str = "SITE",
    scope_id: int | None = 100,
    step_type: str = "SUPERVISOR",
    user_id: int = 2,
    assignment_role: str = "PRIMARY",
    priority: int = 0,
    approval_type: str = "leave_absence",
    effective_to: str | None = None,
) -> dict:
    return service.create_assignment(
        {
            "approval_type": approval_type,
            "scope_type": scope_type,
            "scope_id": scope_id,
            "step_type": step_type,
            "user_id": user_id,
            "assignment_role": assignment_role,
            "priority": priority,
            "effective_from": "2026-08-01",
            "effective_to": effective_to,
        },
        actor=_admin("approval.routing.manage"),
    )


def _policy(
    service: ApprovalRoutingService,
    *,
    scope_type: str = "SITE",
    scope_id: int | None = 100,
    route_key: str = "supervisor_primary",
    approval_type: str = "leave_absence",
    sla_minutes: int = 60,
    takeover_after_sla: bool = True,
) -> dict:
    created = service.create_policy(
        {
            "approval_type": approval_type,
            "scope_type": scope_type,
            "scope_id": scope_id,
            "route_key": route_key,
            "sla_minutes": sla_minutes,
            "takeover_after_sla": takeover_after_sla,
            "effective_from": "2026-08-01",
        },
        actor=_admin("approval.routing.manage"),
    )
    return service.activate_policy(
        created["policy_key"], actor=_admin("approval.routing.manage")
    )


def _instance(
    service: ApprovalRoutingService,
    *,
    reference: str = "leave:opaque-request-0001",
    material: dict | None = None,
    requester_user_id: int = 4,
) -> dict:
    return service.create_instance(
        approval_type="leave_absence",
        domain_reference=reference,
        domain_status="pending",
        domain_revision=1,
        material_payload=material or {"requester": requester_user_id, "date": "2026-08-20"},
        on_date="2026-08-17",
        actor=_actor(requester_user_id, 1, "employee"),
        requester_user_id=requester_user_id,
        client_id=10,
        site_id=100,
    )


def test_registry_is_single_validated_source_and_permissions_default_off(monkeypatch):
    assert set(ROUTE_STEPS) == {
        "legacy_current",
        "admin_direct",
        "supervisor_primary",
        "supervisor_then_admin",
        "coordinator_primary",
        "coordinator_or_admin",
        "coordinator_then_supervisor",
        "coordinator_then_admin",
        "coordinator_then_supervisor_then_admin",
    }
    assert len(APPROVAL_TYPE_REGISTRY) == 14
    assert APPROVAL_TYPE_REGISTRY["payroll_compensation_rate"].decision_permission == "approve_requests"
    assert APPROVAL_TYPE_REGISTRY["payroll_compensation_exception"].allowed_routes == ("admin_direct",)
    assert APPROVAL_TYPE_REGISTRY["leave_absence"].owner == "leave"
    assert APPROVAL_TYPE_REGISTRY["duty_coverage_planned"].owner == "duty_coverage"
    assert APPROVAL_TYPE_REGISTRY["shift_swap"].owner == "roster"
    assert APPROVAL_TYPE_REGISTRY["shift_swap"].allowed_routes == ("coordinator_or_admin",)
    with pytest.raises(TypeError):
        APPROVAL_TYPE_REGISTRY["parallel_owner"] = object()

    supervisor_defaults = presensi._default_role_permissions("supervisor")
    assert all(not supervisor_defaults[key] for key in APPROVAL_PERMISSION_LABELS)
    assert "approval.workspace.view" in presensi.ROLE_PERMISSION_KEYS
    assert presensi.ROLE_PERMISSION_LABELS["approval.takeover"] == "Approval: Takeover"

    monkeypatch.setenv("FLASK_SECRET", "approval-routing-phase2-secret")
    monkeypatch.delenv("APPROVAL_ROUTING_ENABLED", raising=False)
    application = presensi.create_app()
    assert application.config["APPROVAL_ROUTING_ENABLED"] == "0"
    supervisor_routes = {
        rule.rule for rule in application.url_map.iter_rules()
        if rule.rule.startswith("/dashboard/supervisor")
        or rule.rule.startswith("/api/supervisor/")
    }
    assert supervisor_routes == {
        "/dashboard/supervisor",
        "/dashboard/supervisor/home",
        "/dashboard/supervisor/approvals",
        "/dashboard/supervisor/approvals/<task_key>",
            "/api/supervisor/approvals",
            "/api/supervisor/approvals/history",
            "/api/supervisor/approvals/summary",
            "/api/supervisor/approvals/<task_key>",
        "/api/supervisor/approvals/<task_key>/decision",
    }


def test_service_construction_does_not_commit_an_existing_domain_transaction(routing_db):
    _, conn = routing_db
    conn.execute(
        "INSERT INTO domain_stub(tenant_id, domain_reference, decision) VALUES (1, ?, ?)",
        ("leave:uncommitted-constructor-proof", "PENDING"),
    )
    ApprovalRoutingService(conn, 1, feature_enabled=False)
    conn.rollback()
    assert conn.execute(
        "SELECT COUNT(*) FROM domain_stub WHERE domain_reference = ?",
        ("leave:uncommitted-constructor-proof",),
    ).fetchone()[0] == 0


def test_migration_idempotent_immutable_and_backup_restore_rehearsal(routing_db, tmp_path):
    db_path, conn = routing_db
    ensure_schema(conn)
    ensure_schema(conn)
    tables = {
        row["name"]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name LIKE 'approval_%'"
        )
    }
    assert tables == {
        "approval_routing_policies",
        "approval_approver_assignments",
        "approval_instances",
        "approval_delegations",
        "approval_steps",
        "approval_events",
    }
    assert sum(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables) == 0
    assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []

    backup_path = tmp_path / "approval-routing-native-backup.db"
    backup = sqlite3.connect(backup_path)
    conn.backup(backup)
    backup.close()
    restored_path = tmp_path / "approval-routing-restored.db"
    shutil.copy2(backup_path, restored_path)
    restored = sqlite3.connect(restored_path)
    restored.row_factory = sqlite3.Row
    restored.execute("PRAGMA foreign_keys = ON")
    ensure_schema(restored)
    assert restored.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert restored.execute("PRAGMA foreign_key_check").fetchall() == []
    rollback_schema(restored)
    assert restored.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE name LIKE 'approval_%'"
    ).fetchone()[0] == 0
    restored.close()


def test_danru_primary_schema_upgrade_preserves_policy_instance_and_guards(routing_db):
    _, conn = routing_db
    service = _service(conn)
    _assignment(service)
    policy = _policy(service)
    instance = _instance(service)
    policy_id = int(
        conn.execute(
            "SELECT id FROM approval_routing_policies WHERE policy_key = ?",
            (policy["policy_key"],),
        ).fetchone()[0]
    )
    conn.commit()

    current_sql = str(
        conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'approval_routing_policies'"
        ).fetchone()[0]
    )
    legacy_sql = current_sql.replace(
        "CREATE TABLE approval_routing_policies",
        "CREATE TABLE approval_routing_policies_legacy",
        1,
    ).replace("    'coordinator_primary',\n", "")
    assert "'coordinator_primary'" not in legacy_sql
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.executescript(
        f"""
        BEGIN IMMEDIATE;
        DROP TRIGGER trg_approval_policies_no_delete;
        {legacy_sql};
        INSERT INTO approval_routing_policies_legacy
        SELECT * FROM approval_routing_policies;
        DROP TABLE approval_routing_policies;
        ALTER TABLE approval_routing_policies_legacy RENAME TO approval_routing_policies;
        CREATE UNIQUE INDEX uq_approval_policy_version
          ON approval_routing_policies(tenant_id, approval_type, scope_type, COALESCE(scope_id, 0), version);
        CREATE INDEX idx_approval_policy_resolution
          ON approval_routing_policies(tenant_id, approval_type, status, scope_type, scope_id, effective_from, effective_to, version);
        CREATE TRIGGER trg_approval_policies_no_delete
        BEFORE DELETE ON approval_routing_policies BEGIN
          SELECT RAISE(ABORT, 'approval_routing_policies cannot be deleted');
        END;
        COMMIT;
        """
    )
    conn.execute("PRAGMA foreign_keys = ON")

    ensure_schema(conn)
    upgraded_sql = str(
        conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'approval_routing_policies'"
        ).fetchone()[0]
    )
    assert "'coordinator_primary'" in upgraded_sql
    assert "'coordinator_or_admin'" in upgraded_sql
    assert conn.execute(
        "SELECT id FROM approval_routing_policies WHERE policy_key = ?",
        (policy["policy_key"],),
    ).fetchone()[0] == policy_id
    assert conn.execute(
        "SELECT policy_id FROM approval_instances WHERE task_key = ?",
        (instance["task"]["task_key"],),
    ).fetchone()[0] == policy_id
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    danru_policy = service.create_policy(
        {
            "approval_type": "leave_absence",
            "scope_type": "SITE",
            "scope_id": 101,
            "route_key": "coordinator_primary",
            "sla_minutes": 60,
            "takeover_after_sla": True,
            "effective_from": "2026-08-01",
        },
        actor=_admin("approval.routing.manage"),
    )
    assert danru_policy["route_key"] == "coordinator_primary"
    with pytest.raises(sqlite3.IntegrityError, match="cannot be deleted"):
        conn.execute(
            "DELETE FROM approval_routing_policies WHERE policy_key = ?",
            (danru_policy["policy_key"],),
        )


def test_policy_precedence_versioning_branch_alias_and_no_silent_fallback(routing_db):
    _, conn = routing_db
    service = _service(conn)
    for scope_type, scope_id in (("TENANT", None), ("CLIENT", 10), ("SITE", 100)):
        _assignment(service, scope_type=scope_type, scope_id=scope_id)
        _policy(service, scope_type=scope_type, scope_id=scope_id)

    site_policy = service.resolve_policy(
        "leave_absence", on_date="2026-08-17", site_id=100, client_id=10
    )
    assert site_policy["resolved"] is True
    assert site_policy["scope_type"] == "SITE"
    assert service.resolve_policy(
        "leave_absence", on_date="2026-08-17", branch_id=100, client_id=10
    )["policy_key"] == site_policy["policy_key"]
    assert service.resolve_policy(
        "leave_absence", on_date="2026-08-17", site_id=101, client_id=10
    )["scope_type"] == "CLIENT"
    assert service.resolve_policy(
        "leave_absence", on_date="2026-08-17", site_id=110, client_id=11
    )["scope_type"] == "TENANT"
    with pytest.raises(ApprovalRoutingError) as mismatch:
        service.resolve_policy(
            "leave_absence", on_date="2026-08-17", site_id=100, branch_id=101
        )
    assert mismatch.value.code == "approval_invalid_payload"

    draft_v2 = service.create_policy(
        {
            "approval_type": "leave_absence",
            "scope_type": "SITE",
            "scope_id": 100,
            "route_key": "supervisor_primary",
            "sla_minutes": 90,
            "effective_from": "2026-08-01",
        },
        actor=_admin("approval.routing.manage"),
    )
    assert draft_v2["version"] == 2
    with pytest.raises(ApprovalRoutingError) as overlap:
        service.activate_policy(
            draft_v2["policy_key"], actor=_admin("approval.routing.manage")
        )
    assert overlap.value.code == "approval_policy_ambiguous"

    disabled = _service(conn, enabled=False)
    assert disabled.resolve_policy(
        "leave_absence", on_date="2026-08-17", site_id=100
    ) == {
        "resolved": False,
        "route_key": "legacy_current",
        "reason": "feature_or_type_disabled",
    }


def test_assignment_is_tenant_scoped_deterministic_and_overlap_safe(routing_db):
    _, conn = routing_db
    service = _service(conn)
    with pytest.raises(ApprovalRoutingError) as supervisor_configurator:
        service.create_policy(
            {
                "approval_type": "leave_absence",
                "scope_type": "SITE",
                "scope_id": 100,
                "route_key": "supervisor_primary",
                "sla_minutes": 60,
                "effective_from": "2026-08-01",
            },
            actor=_supervisor(2, "approval.routing.manage"),
        )
    assert supervisor_configurator.value.code == "approval_permission_denied"
    primary = _assignment(service)
    backup_two = _assignment(
        service, user_id=3, assignment_role="BACKUP", priority=2
    )
    conn.execute(
        """
        INSERT INTO users(id, email, role, is_active, tenant_id)
        VALUES (7, 'backup-priority-one@test.local', 'supervisor', 1, 1)
        """
    )
    backup_one = _assignment(
        service, user_id=7, assignment_role="BACKUP", priority=1
    )
    resolved = service._resolved_assignments(
        approval_type="leave_absence",
        scope_type="SITE",
        scope_id=100,
        step_type="SUPERVISOR",
        on_date="2026-08-17",
    )
    assert resolved["primary"]["assignment_key"] == primary["assignment_key"]
    assert [row["assignment_key"] for row in resolved["backups"]] == [
        backup_one["assignment_key"],
        backup_two["assignment_key"],
    ]
    with pytest.raises(ApprovalRoutingError) as duplicate:
        _assignment(service, user_id=3)
    assert duplicate.value.code == "approval_assignment_ambiguous"
    with pytest.raises(ApprovalRoutingError) as cross_tenant:
        _assignment(service, user_id=22, assignment_role="BACKUP", priority=3)
    assert cross_tenant.value.code == "approval_tenant_scope_denied"


def test_feature_off_writes_nothing_and_enabled_instance_snapshots_policy(routing_db):
    _, conn = routing_db
    disabled = _service(conn, enabled=False)
    result = _instance(disabled)
    assert result == {
        "routed": False,
        "route_key": "legacy_current",
        "reason": "feature_disabled",
    }
    assert conn.execute("SELECT COUNT(*) FROM approval_instances").fetchone()[0] == 0

    service = _service(conn)
    _assignment(service)
    policy = _policy(service)
    created = _instance(service)
    assert created["routed"] is True
    task = created["task"]
    assert task["policy_key_snapshot"] == policy["policy_key"]
    assert task["scope_type"] == "SITE"
    assert task["route_key"] == "supervisor_primary"
    assert task["steps"][0]["status"] == "PENDING"
    assert task["steps"][0]["assigned_user_id"] == 2
    event_types = [event["event_type"] for event in service.repository.events(task["task_key"])]
    assert event_types == [
        "approval.policy.resolved",
        "approval.step.assigned",
        "approval.instance.created",
    ]
    event_id = conn.execute(
        "SELECT id FROM approval_events WHERE instance_id = ? ORDER BY id LIMIT 1",
        (task["id"],),
    ).fetchone()[0]
    with pytest.raises(sqlite3.IntegrityError, match="immutable"):
        conn.execute(
            "UPDATE approval_events SET reason_code = 'TAMPERED' WHERE id = ?",
            (event_id,),
        )
    with pytest.raises(sqlite3.IntegrityError, match="immutable"):
        conn.execute("DELETE FROM approval_events WHERE id = ?", (event_id,))
    replay = _instance(service)
    assert replay["replayed"] is True
    assert conn.execute("SELECT COUNT(*) FROM approval_instances").fetchone()[0] == 1

    other_tenant = ApprovalRoutingService(conn, 2, feature_enabled=True)
    assert other_tenant.repository.task(task["task_key"]) is None
    with pytest.raises(ApprovalRoutingError) as actor_scope:
        service.create_instance(
            approval_type="leave_absence",
            domain_reference="leave:opaque-request-tenant-b",
            domain_status="pending",
            domain_revision=1,
            material_payload={"requester": 24},
            on_date="2026-08-17",
            actor=_actor(24, 2, "employee"),
            requester_user_id=24,
            client_id=10,
            site_id=100,
        )
    assert actor_scope.value.code == "approval_tenant_scope_denied"
    with pytest.raises(ApprovalRoutingError) as requester_scope:
        service.create_instance(
            approval_type="leave_absence",
            domain_reference="leave:opaque-cross-tenant-requester",
            domain_status="pending",
            domain_revision=1,
            material_payload={"requester": 24},
            on_date="2026-08-17",
            actor=_actor(4, 1, "employee"),
            requester_user_id=24,
            client_id=10,
            site_id=100,
        )
    assert requester_scope.value.code == "approval_tenant_scope_denied"


def test_missing_assignment_fails_closed_without_instance(routing_db):
    _, conn = routing_db
    service = _service(conn)
    draft = service.create_policy(
        {
            "approval_type": "leave_absence",
            "scope_type": "SITE",
            "scope_id": 100,
            "route_key": "supervisor_primary",
            "sla_minutes": 60,
            "effective_from": "2026-08-01",
        },
        actor=_admin("approval.routing.manage"),
    )
    with pytest.raises(ApprovalRoutingError) as activation:
        service.activate_policy(
            draft["policy_key"], actor=_admin("approval.routing.manage")
        )
    assert activation.value.code == "approval_assignment_required"
    assert conn.execute("SELECT COUNT(*) FROM approval_instances").fetchone()[0] == 0


def test_cas_idempotency_multilayer_and_domain_callback_atomicity(routing_db):
    _, conn = routing_db
    service = _service(conn)
    _assignment(service)
    _assignment(service, step_type="ADMIN", user_id=5)
    _policy(service, route_key="supervisor_then_admin")
    task = _instance(service)["task"]

    first = service.decide(
        task["task_key"],
        decision="APPROVE",
        expected_routing_revision=1,
        expected_domain_revision=1,
        request_key="request:supervisor:0001",
        actor=_supervisor(2, "approval.routine.decide", "leave.approve"),
    )
    assert first["next_action"] == "WAITING_NEXT_STEP"
    assert service.repository.task(task["task_key"])["current_step_sequence"] == 2
    with pytest.raises(ApprovalRoutingError) as stale:
        service.decide(
            task["task_key"],
            decision="APPROVE",
            expected_routing_revision=1,
            expected_domain_revision=1,
            request_key="request:stale:00000001",
            actor=_supervisor(2, "approval.routine.decide", "leave.approve"),
        )
    assert stale.value.code == "approval_stale_revision"

    callback_count = {"value": 0}

    def commit_domain(domain_conn, decision):
        callback_count["value"] += 1
        domain_conn.execute(
            "INSERT INTO domain_stub(tenant_id, domain_reference, decision) VALUES (1, ?, ?)",
            (task["domain_reference"], decision),
        )
        return {
            "committed": True,
            "domain_status": "approved",
            "domain_revision": 2,
            "material_checksum": material_checksum({"status": "approved", "revision": 2}),
        }

    manager = _actor(
        5,
        1,
        "manager_operational",
        "approval.routine.decide",
        "leave.approve",
    )
    terminal = service.decide(
        task["task_key"],
        decision="APPROVE",
        expected_routing_revision=2,
        expected_domain_revision=1,
        request_key="request:admin:00000001",
        actor=manager,
        domain_command=commit_domain,
    )
    conn.commit()
    assert terminal["next_action"] == "COMPLETED"
    assert callback_count["value"] == 1
    replay = service.decide(
        task["task_key"],
        decision="APPROVE",
        expected_routing_revision=2,
        expected_domain_revision=1,
        request_key="request:admin:00000001",
        actor=manager,
        domain_command=commit_domain,
    )
    assert replay["replayed"] is True
    assert callback_count["value"] == 1
    with pytest.raises(ApprovalRoutingError) as replay_actor:
        service.decide(
            task["task_key"],
            decision="APPROVE",
            expected_routing_revision=2,
            expected_domain_revision=1,
            request_key="request:admin:00000001",
            actor=_supervisor(3, "approval.routine.decide", "leave.approve"),
            domain_command=commit_domain,
        )
    assert replay_actor.value.code == "approval_task_not_found"
    with pytest.raises(ApprovalRoutingError) as mismatch:
        service.decide(
            task["task_key"],
            decision="REJECT",
            reason_code="POLICY_REJECTED",
            expected_routing_revision=2,
            expected_domain_revision=1,
            request_key="request:admin:00000001",
            actor=manager,
            domain_command=commit_domain,
        )
    assert mismatch.value.code == "approval_duplicate_request_mismatch"
    assert conn.execute("SELECT COUNT(*) FROM domain_stub").fetchone()[0] == 1


def test_domain_failure_rolls_back_routing_cas_event_and_domain_write(routing_db):
    _, conn = routing_db
    service = _service(conn)
    _assignment(service)
    _policy(service)
    task = _instance(service, reference="leave:opaque-rollback-0001")["task"]

    def failing_domain(domain_conn, decision):
        domain_conn.execute(
            "INSERT INTO domain_stub(tenant_id, domain_reference, decision) VALUES (1, ?, ?)",
            (task["domain_reference"], decision),
        )
        raise RuntimeError("injected-domain-failure")

    with pytest.raises(RuntimeError, match="injected-domain-failure"):
        service.decide(
            task["task_key"],
            decision="APPROVE",
            expected_routing_revision=1,
            expected_domain_revision=1,
            request_key="request:rollback:0001",
            actor=_supervisor(2, "approval.routine.decide", "leave.approve"),
            domain_command=failing_domain,
        )
    current = service.repository.task(task["task_key"])
    assert current["revision"] == 1
    assert current["routing_status"] == "ACTIVE"
    assert current["steps"][0]["status"] == "PENDING"
    assert current["steps"][0]["decision_request_key"] is None
    assert conn.execute("SELECT COUNT(*) FROM domain_stub").fetchone()[0] == 0
    assert [event["event_type"] for event in service.repository.events(task["task_key"])] == [
        "approval.policy.resolved",
        "approval.step.assigned",
        "approval.instance.created",
    ]

    def stale_domain_result(domain_conn, decision):
        domain_conn.execute(
            "INSERT INTO domain_stub(tenant_id, domain_reference, decision) VALUES (1, ?, ?)",
            (task["domain_reference"], decision),
        )
        return {
            "committed": True,
            "domain_status": "approved",
            "domain_revision": 1,
            "material_checksum": material_checksum({"status": "approved"}),
        }

    with pytest.raises(ApprovalRoutingError) as stale_result:
        service.decide(
            task["task_key"],
            decision="APPROVE",
            expected_routing_revision=1,
            expected_domain_revision=1,
            request_key="request:rollback:stale-result",
            actor=_supervisor(2, "approval.routine.decide", "leave.approve"),
            domain_command=stale_domain_result,
        )
    assert stale_result.value.code == "approval_domain_unavailable"
    assert conn.execute("SELECT COUNT(*) FROM domain_stub").fetchone()[0] == 0


def test_sla_reassigns_to_backup_without_auto_approve_and_is_idempotent(routing_db):
    _, conn = routing_db
    clock = MutableClock(datetime(2026, 8, 17, 23, 59, 0))
    service = _service(conn, clock=clock)
    _assignment(service, effective_to="2026-08-17")
    _assignment(service, user_id=3, assignment_role="BACKUP", priority=1)
    _policy(service, sla_minutes=1)
    task = _instance(service, reference="leave:opaque-sla-backup-0001")["task"]
    clock.value += timedelta(minutes=2)
    result = service.process_sla()
    assert result == {
        "checked": 1,
        "reminders": 1,
        "escalations": 1,
        "reassignments": 1,
        "auto_approved": 0,
    }
    current = service.repository.task(task["task_key"])
    assert current["routing_status"] == "ACTIVE"
    assert current["steps"][0]["assigned_user_id"] == 3
    assert current["steps"][0]["status"] == "PENDING"
    repeated = service.process_sla()
    assert repeated["reminders"] == 0
    assert repeated["escalations"] == 0
    assert repeated["auto_approved"] == 0
    assert conn.execute("SELECT COUNT(*) FROM domain_stub").fetchone()[0] == 0


def test_sla_without_backup_blocks_then_permissioned_takeover_is_audited(routing_db):
    _, conn = routing_db
    clock = MutableClock(datetime(2026, 8, 17, 8, 0, 0))
    service = _service(conn, clock=clock)
    _assignment(service)
    _policy(service, sla_minutes=1)
    task = _instance(service, reference="leave:opaque-sla-takeover-0001")["task"]
    with pytest.raises(ApprovalRoutingError) as early:
        service.takeover(
            task["task_key"],
            expected_routing_revision=1,
            reason_code="ADMIN_TAKEOVER",
            note="Sebelum SLA",
            actor=_admin("approval.takeover"),
        )
    assert early.value.code == "approval_task_blocked"
    clock.value += timedelta(minutes=2)
    service.process_sla()
    blocked = service.repository.task(task["task_key"])
    assert blocked["routing_status"] == "BLOCKED"
    with pytest.raises(ApprovalRoutingError) as denied:
        service.takeover(
            task["task_key"],
            expected_routing_revision=2,
            reason_code="ADMIN_TAKEOVER",
            note="Tanpa permission",
            actor=_admin(),
        )
    assert denied.value.code == "approval_permission_denied"
    with pytest.raises(ApprovalRoutingError) as non_admin:
        service.takeover(
            task["task_key"],
            expected_routing_revision=2,
            reason_code="ADMIN_TAKEOVER",
            note="Supervisor bukan Admin takeover actor",
            actor=_supervisor(2, "approval.takeover"),
        )
    assert non_admin.value.code == "approval_permission_denied"
    taken = service.takeover(
        task["task_key"],
        expected_routing_revision=2,
        reason_code="ADMIN_TAKEOVER",
        note="Hubungi admin-a@test.local di 08123456789",
        actor=_admin("approval.takeover"),
    )
    assert taken["routing_status"] == "ACTIVE"
    assert taken["steps"][0]["assigned_user_id"] == 1
    takeover_event = service.repository.events(task["task_key"])[-1]
    assert takeover_event["event_type"] == "approval.takeover.completed"
    assert "admin-a@test.local" not in str(takeover_event["details"])
    assert "08123456789" not in str(takeover_event["details"])


def test_consistency_detector_alerts_without_repairing_domain_or_routing_state(routing_db):
    _, conn = routing_db
    service = _service(conn)
    _assignment(service)
    _policy(service)
    task = _instance(service, reference="leave:opaque-consistency-0001")["task"]
    before = service.repository.task(task["task_key"])
    mismatch_checksum = material_checksum({"changed": True})
    result = service.check_consistency(
        task["task_key"],
        domain_status="approved",
        domain_revision=2,
        material_checksum_value=mismatch_checksum,
    )
    assert result["consistent"] is False
    assert set(result["issues"]) == {
        "DOMAIN_STATUS_MISMATCH",
        "DOMAIN_REVISION_MISMATCH",
        "MATERIAL_CHECKSUM_MISMATCH",
    }
    after = service.repository.task(task["task_key"])
    assert after["routing_status"] == before["routing_status"] == "ACTIVE"
    assert after["domain_status"] == before["domain_status"] == "pending"
    assert after["domain_revision"] == before["domain_revision"] == 1
    assert after["material_checksum"] == before["material_checksum"]
    first_count = len(service.repository.events(task["task_key"]))
    service.check_consistency(
        task["task_key"],
        domain_status="approved",
        domain_revision=2,
        material_checksum_value=mismatch_checksum,
    )
    assert len(service.repository.events(task["task_key"])) == first_count


def test_competing_connections_allow_one_cas_winner(routing_db):
    db_path, conn = routing_db
    service = _service(conn)
    _assignment(service)
    _policy(service)
    task = _instance(service, reference="leave:opaque-race-00000001")["task"]
    conn.commit()

    first_conn = sqlite3.connect(db_path)
    first_conn.row_factory = sqlite3.Row
    first_conn.execute("PRAGMA foreign_keys = ON")
    second_conn = sqlite3.connect(db_path)
    second_conn.row_factory = sqlite3.Row
    second_conn.execute("PRAGMA foreign_keys = ON")
    first_service = _service(first_conn)
    second_service = _service(second_conn)

    def committed(_domain_conn, _decision):
        return {
            "committed": True,
            "domain_status": "approved",
            "domain_revision": 2,
            "material_checksum": material_checksum({"race": "winner"}),
        }

    winner = first_service.decide(
        task["task_key"],
        decision="APPROVE",
        expected_routing_revision=1,
        expected_domain_revision=1,
        request_key="request:race:winner:01",
        actor=_supervisor(2, "approval.routine.decide", "leave.approve"),
        domain_command=committed,
    )
    first_conn.commit()
    assert winner["next_action"] == "COMPLETED"
    with pytest.raises(ApprovalRoutingError) as loser:
        second_service.decide(
            task["task_key"],
            decision="APPROVE",
            expected_routing_revision=1,
            expected_domain_revision=1,
            request_key="request:race:loser:0001",
            actor=_supervisor(2, "approval.routine.decide", "leave.approve"),
            domain_command=committed,
        )
    assert loser.value.code in {"approval_domain_not_actionable", "approval_stale_revision"}
    first_conn.close()
    second_conn.close()


def test_nonempty_rollback_is_denied_and_app_init_adds_schema_without_rows(
    routing_db, tmp_path, monkeypatch
):
    _, conn = routing_db
    service = _service(conn)
    _assignment(service)
    with pytest.raises(ApprovalRoutingError) as rollback:
        rollback_schema(conn)
    assert rollback.value.code == "approval_rollback_not_empty"

    app_db = tmp_path / "approval-routing-app-init.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(app_db))
    monkeypatch.setenv("FLASK_SECRET", "approval-routing-app-init-secret")
    presensi._init_db()
    app_conn = sqlite3.connect(app_db)
    app_conn.row_factory = sqlite3.Row
    assert app_conn.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'approval_instances'"
    ).fetchone()[0] == 1
    assert app_conn.execute("SELECT COUNT(*) FROM approval_routing_policies").fetchone()[0] == 0
    assert app_conn.execute("SELECT COUNT(*) FROM approval_instances").fetchone()[0] == 0
    app_conn.close()
