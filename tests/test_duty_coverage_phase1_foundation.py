from __future__ import annotations

from pathlib import Path
import json
import shutil
import sqlite3

import pytest

import app as presensi
from services.duty_coverage import (
    DutyCoverageError,
    DutyCoverageRepository,
    ensure_schema,
    rollback_schema,
)


@pytest.fixture()
def duty_coverage_app(tmp_path, monkeypatch):
    db_path = tmp_path / "duty-coverage-phase1.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "duty-coverage-phase1-secret")
    monkeypatch.setattr(
        presensi, "_company_profile_onboarding_gate_denial", lambda *_args: None
    )
    presensi._init_db()
    tenant_a = presensi._provision_tenant(
        "Duty Coverage Tenant A", "company", slug="duty-coverage-a"
    )
    tenant_b = presensi._provision_tenant(
        "Duty Coverage Tenant B", "company", slug="duty-coverage-b"
    )
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    contexts = {}
    for tenant_id, suffix in ((tenant_a, "a"), (tenant_b, "b")):
        client = conn.execute(
            """
            INSERT INTO clients(
                name, status, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, tenant_id, is_active,
                created_at, updated_at
            ) VALUES (?, 'ACTIVE', 'Test address', ?, '021000000',
                      'Test PIC', 'Manager', '0800000000', ?, 1,
                      CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (f"Duty Client {suffix.upper()}", f"duty-client-{suffix}@test.local", tenant_id),
        )
        client_id = int(client.lastrowid)
        conn.execute(
            """
            INSERT INTO sites(
                client_id, client_name, name, timezone, is_active, tenant_id,
                created_at, updated_at
            ) VALUES (?, ?, ?, 'Asia/Jakarta', 1, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (
                client_id,
                f"Duty Client {suffix.upper()}",
                f"Duty Site {suffix.upper()}",
                tenant_id,
            ),
        )
        site = conn.execute(
            "SELECT id, client_id FROM sites WHERE tenant_id = ? ORDER BY id LIMIT 1",
            (tenant_id,),
        ).fetchone()
        assert site is not None
        manager = conn.execute(
            """
            INSERT INTO users(email, name, role, password_hash, is_active, tier, tenant_id, created_at)
            VALUES (?, ?, 'manager_operational', 'hash', 1, 'enterprise', ?, CURRENT_TIMESTAMP)
            """,
            (f"duty-manager-{suffix}@test.local", f"Duty Manager {suffix.upper()}", tenant_id),
        )
        manager_id = int(manager.lastrowid)
        employee_email = f"duty-absent-{suffix}@test.local"
        employee_user = conn.execute(
            """
            INSERT INTO users(email, name, role, password_hash, is_active, tier, tenant_id, client_id, site_id, created_at)
            VALUES (?, ?, 'employee', 'hash', 1, 'enterprise', ?, ?, ?, CURRENT_TIMESTAMP)
            """,
            (
                employee_email,
                f"Absent {suffix.upper()}",
                tenant_id,
                int(site["client_id"]),
                int(site["id"]),
            ),
        )
        employee_user_id = int(employee_user.lastrowid)
        employee = conn.execute(
            """
            INSERT INTO employees(
                nik, name, email, no_hp, address, gender, status_nikah,
                is_active, tenant_id, client_id, site_id, created_at, updated_at
            ) VALUES (?, ?, ?, ?, 'Test address', 'male', 'single', 1, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (
                f"DC-{suffix.upper()}-001",
                f"Absent {suffix.upper()}",
                employee_email,
                f"08000000{tenant_id}",
                tenant_id,
                int(site["client_id"]),
                int(site["id"]),
            ),
        )
        employee_id = int(employee.lastrowid)
        shift = conn.execute(
            """
            INSERT INTO shifts(
                name, code, start_time, end_time, is_active, tenant_id,
                is_overnight, is_off_day, created_at, updated_at
            ) VALUES (?, ?, '07:00', '15:00', 1, ?, 0, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (f"Duty Shift {suffix.upper()}", f"DC-{suffix.upper()}", tenant_id),
        )
        shift_id = int(shift.lastrowid)
        roster = conn.execute(
            """
            INSERT INTO employee_rosters(
                tenant_id, employee_id, employee_user_id, client_id, site_id,
                shift_id, roster_date, status, source, created_by_user_id,
                updated_by_user_id, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, '2026-08-20', 'scheduled', 'manual', ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (
                tenant_id,
                employee_id,
                employee_user_id,
                int(site["client_id"]),
                int(site["id"]),
                shift_id,
                manager_id,
                manager_id,
            ),
        )
        contexts[tenant_id] = {
            "tenant_id": tenant_id,
            "site_id": int(site["id"]),
            "client_id": int(site["client_id"]),
            "manager_id": manager_id,
            "manager_email": f"duty-manager-{suffix}@test.local",
            "employee_id": employee_id,
            "employee_user_id": employee_user_id,
            "shift_id": shift_id,
            "roster_id": int(roster.lastrowid),
        }
    supervisor = conn.execute(
        """
        INSERT INTO users(email, name, role, password_hash, is_active, tier, tenant_id, created_at)
        VALUES ('duty-supervisor@test.local', 'Duty Supervisor', 'supervisor', 'hash', 1, 'enterprise', ?, CURRENT_TIMESTAMP)
        """,
        (tenant_a,),
    )
    assistant = conn.execute(
        """
        INSERT INTO users(email, name, role, password_hash, is_active, tier, tenant_id, created_at)
        VALUES ('duty-assistant@test.local', 'Duty Assistant', 'admin_asistent', 'hash', 1, 'enterprise', ?, CURRENT_TIMESTAMP)
        """,
        (tenant_a,),
    )
    contexts[tenant_a]["supervisor_id"] = int(supervisor.lastrowid)
    contexts[tenant_a]["assistant_id"] = int(assistant.lastrowid)
    conn.commit()
    conn.close()
    application = presensi.create_app()
    application.config.update(
        TESTING=True,
        DUTY_COVERAGE_TUKAR_JAGA_ENABLED=False,
        EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED=True,
    )
    return application, db_path, contexts, tenant_a, tenant_b


def _login(client, context, *, role="manager_operational", user_id=None, email=None):
    if user_id is None:
        user_id = context["manager_id"]
    if email is None:
        email = context["manager_email"]
    with client.session_transaction() as session:
        session["user"] = {
            "id": user_id,
            "email": email,
            "role": role,
            "name": "Duty Coverage Actor",
            "tier": "enterprise",
            "tenant_id": context["tenant_id"],
        }
        session["csrf_token"] = "duty-coverage-csrf"


def _case_payload(context, **overrides):
    payload = {
        "original_roster_id": context["roster_id"],
        "mode": "planned",
        "reason_code": "approved_leave",
        "reason_note": "Izin operasional terencana",
    }
    payload.update(overrides)
    return payload


def test_phase1_schema_idempotent_indexes_immutable_events_and_safe_rollback(
    duty_coverage_app,
):
    _, db_path, contexts, tenant_a, _ = duty_coverage_app
    migration_sql = (
        Path(presensi.__file__).resolve().parent
        / "migrations"
        / "20260816_duty_coverage_phase1.sql"
    ).read_text(encoding="utf-8")
    rehearsal_path = db_path.with_name("duty-coverage-phase1-rehearsal.db")
    shutil.copy2(db_path, rehearsal_path)
    rehearsal = sqlite3.connect(rehearsal_path)
    rehearsal.row_factory = sqlite3.Row
    rehearsal.execute("PRAGMA foreign_keys = ON")
    rollback_schema(rehearsal)
    rehearsal.executescript(migration_sql)
    rehearsal.executescript(migration_sql)
    assert rehearsal.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert rehearsal.execute("PRAGMA foreign_key_check").fetchall() == []
    rehearsal_columns = {
        row["name"] for row in rehearsal.execute("PRAGMA table_info(duty_coverage_cases)")
    }
    rollback_schema(rehearsal)
    assert rehearsal.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE name LIKE 'duty_coverage_%'"
    ).fetchone()[0] == 0
    rehearsal.close()

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_schema(conn)
    ensure_schema(conn)
    runtime_columns = {
        row["name"] for row in conn.execute("PRAGMA table_info(duty_coverage_cases)")
    }
    assert runtime_columns == rehearsal_columns
    indexes = {
        row["name"]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'index' AND name LIKE '%duty_coverage%'"
        )
    }
    assert {
        "idx_duty_coverage_cases_tenant_status",
        "idx_duty_coverage_cases_tenant_site_date",
        "idx_duty_coverage_cases_review_due",
        "uq_duty_coverage_active_origin",
        "uq_duty_coverage_apply_claim",
        "idx_duty_coverage_events_case",
    }.issubset(indexes)
    repository = DutyCoverageRepository(conn, tenant_a)
    created = repository.create_case(
        _case_payload(contexts[tenant_a]),
        actor_user_id=contexts[tenant_a]["manager_id"],
        actor_role="manager_operational",
    )
    conn.commit()
    event_id = conn.execute(
        "SELECT id FROM duty_coverage_events WHERE case_id = ?", (created["id"],)
    ).fetchone()[0]
    with pytest.raises(sqlite3.IntegrityError, match="immutable"):
        conn.execute(
            "UPDATE duty_coverage_events SET event_type = 'TAMPERED' WHERE id = ?",
            (event_id,),
        )
    conn.rollback()
    with pytest.raises(sqlite3.IntegrityError, match="cannot be deleted"):
        conn.execute("DELETE FROM duty_coverage_cases WHERE id = ?", (created["id"],))
    conn.rollback()
    with pytest.raises(DutyCoverageError) as rollback_error:
        rollback_schema(conn)
    assert rollback_error.value.code == "coverage_rollback_not_empty"
    conn.close()

    empty_db = sqlite3.connect(":memory:")
    empty_db.row_factory = sqlite3.Row
    empty_db.execute("PRAGMA foreign_keys = ON")
    empty_db.executescript(migration_sql)
    empty_db.executescript(migration_sql)
    rollback_schema(empty_db)
    assert empty_db.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE name LIKE 'duty_coverage_%'"
    ).fetchone()[0] == 0
    empty_db.close()


def test_phase1_repository_is_tenant_scoped_atomic_and_never_mutates_domain_owners(
    duty_coverage_app,
):
    _, db_path, contexts, tenant_a, tenant_b = duty_coverage_app
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    protected_tables = (
        "employee_rosters",
        "assignments",
        "leave_requests",
        "attendance_events",
        "attendance_calculations",
        "timesheets",
        "overtime_requests",
        "payroll",
    )
    before = {
        table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in protected_tables
    }
    repository_a = DutyCoverageRepository(conn, tenant_a)
    created_then_rolled_back = repository_a.create_case(
        _case_payload(contexts[tenant_a]),
        actor_user_id=contexts[tenant_a]["manager_id"],
        actor_role="manager_operational",
    )
    assert created_then_rolled_back["status"] == "DRAFT"
    conn.rollback()
    assert conn.execute("SELECT COUNT(*) FROM duty_coverage_cases").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM duty_coverage_events").fetchone()[0] == 0

    created = repository_a.create_case(
        _case_payload(contexts[tenant_a]),
        actor_user_id=contexts[tenant_a]["manager_id"],
        actor_role="manager_operational",
    )
    conn.commit()
    assert created["case_key"].startswith("dc_")
    assert created["tenant_id"] == tenant_a
    assert json.loads(created["original_roster_snapshot_json"])["id"] == contexts[tenant_a]["roster_id"]
    assert len(repository_a.get_case(created["case_key"], include_events=True)["events"]) == 1
    with pytest.raises(DutyCoverageError) as duplicate_active:
        repository_a.create_case(
            _case_payload(contexts[tenant_a]),
            actor_user_id=contexts[tenant_a]["manager_id"],
            actor_role="manager_operational",
        )
    assert duplicate_active.value.code == "coverage_case_active_exists"
    repository_b = DutyCoverageRepository(conn, tenant_b)
    with pytest.raises(DutyCoverageError) as tenant_error:
        repository_b.get_case(created["case_key"])
    assert tenant_error.value.code == "coverage_case_not_found"
    with pytest.raises(DutyCoverageError) as cross_site_error:
        repository_b.create_case(
            _case_payload(contexts[tenant_b], site_id=contexts[tenant_a]["site_id"]),
            actor_user_id=contexts[tenant_b]["manager_id"],
            actor_role="manager_operational",
        )
    assert cross_site_error.value.code == "coverage_scope_mismatch"
    after = {
        table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in protected_tables
    }
    assert after == before
    conn.close()


def test_phase1_state_revision_claim_and_invalid_transition_are_fail_closed(
    duty_coverage_app,
):
    _, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    repository = DutyCoverageRepository(conn, tenant_a)
    case = repository.create_case(
        _case_payload(context),
        actor_user_id=context["manager_id"],
        actor_role="manager_operational",
    )
    case = repository.transition(
        case["case_key"],
        command="mark_ready",
        expected_revision=1,
        actor_user_id=context["manager_id"],
        actor_role="manager_operational",
    )
    assert (case["status"], case["revision"]) == ("READY", 2)
    with pytest.raises(DutyCoverageError) as stale:
        repository.transition(
            case["case_key"],
            command="submit_for_approval",
            expected_revision=1,
            actor_user_id=context["manager_id"],
            actor_role="manager_operational",
        )
    assert stale.value.code == "coverage_stale_revision"
    case = repository.transition(
        case["case_key"],
        command="submit_for_approval",
        expected_revision=2,
        actor_user_id=context["manager_id"],
        actor_role="manager_operational",
    )
    case = repository.transition(
        case["case_key"],
        command="approve",
        expected_revision=3,
        actor_user_id=context["manager_id"],
        actor_role="manager_operational",
    )
    claimed = repository.claim_apply(
        case["case_key"],
        expected_revision=4,
        actor_user_id=context["manager_id"],
        actor_role="manager_operational",
        claim_token="phase1-idempotency-claim",
    )
    replay = repository.claim_apply(
        case["case_key"],
        expected_revision=4,
        actor_user_id=context["manager_id"],
        actor_role="manager_operational",
        claim_token="phase1-idempotency-claim",
    )
    assert claimed["revision"] == replay["revision"] == 5
    with pytest.raises(DutyCoverageError) as competing:
        repository.claim_apply(
            case["case_key"],
            expected_revision=5,
            actor_user_id=context["manager_id"],
            actor_role="manager_operational",
            claim_token="other-claim",
        )
    assert competing.value.code == "coverage_apply_in_progress"
    with pytest.raises(DutyCoverageError) as false_apply:
        repository.transition(
            case["case_key"],
            command="mark_applied",
            expected_revision=5,
            actor_user_id=context["manager_id"],
            actor_role="manager_operational",
        )
    assert false_apply.value.code == "coverage_invalid_transition"
    events = repository.get_case(case["case_key"], include_events=True)["events"]
    assert [event["event_type"] for event in events] == [
        "CASE_CREATED",
        "CASE_READY",
        "APPROVAL_REQUESTED",
        "APPROVED",
        "APPLY_CLAIMED",
    ]
    conn.rollback()
    conn.close()


def test_phase1_feature_flag_history_permission_and_http_tenant_site_isolation(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, tenant_b = duty_coverage_app
    context_a = contexts[tenant_a]
    context_b = contexts[tenant_b]
    with application.test_client() as client:
        _login(client, context_a)
        disabled = client.post(
            "/dashboard/admin/rosters/duty-coverage/cases",
            json=_case_payload(context_a),
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        empty_history = client.get("/dashboard/admin/rosters/duty-coverage/cases")
    assert disabled.status_code == 404
    assert disabled.get_json()["code"] == "coverage_feature_disabled"
    assert empty_history.status_code == 200
    assert empty_history.get_json()["data"]["cases"] == []

    application.config["DUTY_COVERAGE_TUKAR_JAGA_ENABLED"] = True
    presensi._set_owner_console_independent_features(
        {presensi.DUTY_COVERAGE_FEATURE_FLAG: True}, tenant_a
    )
    with application.test_client() as client:
        _login(client, context_a)
        cross_site = client.post(
            "/dashboard/admin/rosters/duty-coverage/cases",
            json=_case_payload(context_a, site_id=context_b["site_id"]),
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        created = client.post(
            "/dashboard/admin/rosters/duty-coverage/cases",
            json=_case_payload(context_a),
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
    assert cross_site.status_code == 403
    assert cross_site.get_json()["code"] == "coverage_scope_mismatch"
    assert created.status_code == 201
    case_key = created.get_json()["data"]["case_key"]

    application.config["DUTY_COVERAGE_TUKAR_JAGA_ENABLED"] = False
    with application.test_client() as client:
        _login(client, context_a)
        history = client.get("/dashboard/admin/rosters/duty-coverage/cases")
        detail = client.get(
            f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}"
        )
        _login(client, context_b)
        foreign = client.get(
            f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}"
        )
    assert history.status_code == detail.status_code == 200
    assert history.get_json()["data"]["mutations_enabled"] is False
    assert detail.get_json()["data"]["case"]["case_key"] == case_key
    assert foreign.status_code == 404

    assert presensi._default_role_permissions("admin_asistent")["duty_coverage.coordinate"] is True
    assert presensi._default_role_permissions("admin_asistent")["duty_coverage.approve"] is False
    assert presensi._default_role_permissions("supervisor")["duty_coverage.emergency_apply"] is True
    assert presensi._default_role_permissions("supervisor")["duty_coverage.emergency_review"] is False
    assert presensi._default_role_permissions("client_admin")["duty_coverage.view"] is False

    presensi._set_tenant_role_policy(
        tenant_a,
        "manager_operational",
        {"duty_coverage.view": True, "duty_coverage.coordinate": False},
    )
    application.config["DUTY_COVERAGE_TUKAR_JAGA_ENABLED"] = True
    with application.test_client() as client:
        _login(client, context_a)
        denied_by_tenant_policy = client.post(
            "/dashboard/admin/rosters/duty-coverage/cases",
            json=_case_payload(context_a),
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
    assert denied_by_tenant_policy.status_code == 403

    conn = sqlite3.connect(db_path)
    conn.execute(
        "INSERT OR IGNORE INTO supervisor_sites(supervisor_user_id, site_id) VALUES (?, ?)",
        (context_a["supervisor_id"], context_a["site_id"]),
    )
    conn.commit()
    conn.close()
    with application.test_client() as client:
        _login(
            client,
            context_a,
            role="supervisor",
            user_id=context_a["supervisor_id"],
            email="duty-supervisor@test.local",
        )
        supervisor_history = client.get(
            "/dashboard/admin/rosters/duty-coverage/cases"
        )
    assert supervisor_history.status_code == 200
    assert [row["case_key"] for row in supervisor_history.get_json()["data"]["cases"]] == [case_key]


def test_phase1_owner_feature_builder_toggles_duty_coverage_without_package_change(
    duty_coverage_app,
):
    application, _, _, tenant_a, _ = duty_coverage_app
    application.config["DUTY_COVERAGE_TUKAR_JAGA_ENABLED"] = True
    with application.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {
                "id": 0,
                "email": "owner-duty-coverage@test.local",
                "role": presensi.OWNER_ROLE_PLATFORM,
                "name": "Platform Owner",
                "tier": "enterprise",
            }
            session["csrf_token"] = "duty-coverage-csrf"
        before = client.get(f"/api/owner/addons?tenant_id={tenant_a}").get_json()["data"]
        update = client.post(
            "/api/owner/addons",
            json={
                "tenant_id": tenant_a,
                "independent_features": {
                    presensi.DUTY_COVERAGE_FEATURE_FLAG: True,
                },
            },
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        page = client.get("/dashboard/owner")
    assert update.status_code == 200
    after = update.get_json()["data"]
    assert before["addons"] == after["addons"]
    assert after["independent_features"][presensi.DUTY_COVERAGE_FEATURE_FLAG] is True
    assert after["independent_feature_states"][presensi.DUTY_COVERAGE_FEATURE_FLAG]["enabled"] is True
    assert "Tukar Jaga / Duty Coverage" in page.get_data(as_text=True)
