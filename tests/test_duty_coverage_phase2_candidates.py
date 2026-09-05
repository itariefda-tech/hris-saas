from __future__ import annotations

from time import perf_counter
import json
import sqlite3

import pytest

import app as presensi
from services.duty_coverage import (
    DutyCoverageCandidatePreviewService,
    DutyCoverageError,
    DutyCoverageRepository,
)
from tests.test_duty_coverage_phase1_foundation import (
    _case_payload,
    _login,
    duty_coverage_app,
)


def _add_candidate(conn, context, suffix, *, assignment_status="ACTIVE"):
    email = f"dc-phase2-{suffix}@test.local"
    user = conn.execute(
        """
        INSERT INTO users(
            email, name, role, password_hash, is_active, tier, tenant_id,
            client_id, site_id, created_at, updated_at
        ) VALUES (?, ?, 'employee', 'hash', 1, 'enterprise', ?, ?, ?,
                  CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        (
            email,
            f"Candidate {suffix}",
            context["tenant_id"],
            context["client_id"],
            context["site_id"],
        ),
    )
    user_id = int(user.lastrowid)
    employee = conn.execute(
        """
        INSERT INTO employees(
            nik, employee_number, name, email, no_hp, address, gender,
            status_nikah, is_active, tenant_id, client_id, site_id,
            created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, 'Test address', 'male', 'single', 1, ?, ?, ?,
                  CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        (
            f"DC-P2-{suffix}",
            f"EMP-{suffix}",
            f"Candidate {suffix}",
            email,
            f"089{context['tenant_id']:03d}{suffix.replace('-', '')[-8:]}",
            context["tenant_id"],
            context["client_id"],
            context["site_id"],
        ),
    )
    employee_id = int(employee.lastrowid)
    assignment = conn.execute(
        """
        INSERT INTO assignments(
            employee_id, employee_user_id, tenant_id, client_id, site_id,
            job_title, start_date, end_date, status, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, 'Security Officer', '2026-01-01', NULL, ?,
                  CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        (
            employee_id,
            user_id,
            context["tenant_id"],
            context["client_id"],
            context["site_id"],
            assignment_status,
        ),
    )
    return {
        "employee_id": employee_id,
        "user_id": user_id,
        "assignment_id": int(assignment.lastrowid),
        "email": email,
        "name": f"Candidate {suffix}",
    }


def _prepare_phase2(db_path, context, *, create_case=True):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    policy = conn.execute(
        """
        INSERT INTO work_mode_policies(
            tenant_id, key, name, is_active, created_at, updated_at
        ) VALUES (?, 'ONSITE', 'Duty Coverage Onsite', 1,
                  CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        (context["tenant_id"],),
    )
    policy_id = int(policy.lastrowid)
    version = conn.execute(
        """
        INSERT INTO work_mode_policy_versions(
            policy_id, tenant_id, key, version, name, is_active, status,
            effective_from, created_at
        ) VALUES (?, ?, 'ONSITE', 1, 'Duty Coverage Onsite', 1,
                  'active', '2026-01-01', CURRENT_TIMESTAMP)
        """,
        (policy_id, context["tenant_id"]),
    )
    version_id = int(version.lastrowid)
    conn.execute(
        "UPDATE work_mode_policies SET current_version_id = ? WHERE id = ?",
        (version_id, policy_id),
    )
    work_mode_snapshot = json.dumps(
        {
            "policy_id": policy_id,
            "policy_version_id": version_id,
            "work_mode": "ONSITE",
            "key": "ONSITE",
        },
        sort_keys=True,
    )
    conn.execute(
        """
        UPDATE employee_rosters
        SET work_mode_policy_id = ?, work_mode_policy_version_id = ?,
            work_mode = 'ONSITE', work_mode_policy_snapshot = ?,
            work_mode_resolution_provenance = 'phase2_test',
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (policy_id, version_id, work_mode_snapshot, context["roster_id"]),
    )
    available = _add_candidate(conn, context, "Available")
    off_day = _add_candidate(conn, context, "OffDay")
    scheduled = _add_candidate(conn, context, "Scheduled")
    approved_leave = _add_candidate(conn, context, "ApprovedLeave")
    pending_leave = _add_candidate(conn, context, "PendingLeave")
    attendance = _add_candidate(conn, context, "Attendance")
    overnight = _add_candidate(conn, context, "Overnight")
    inactive = _add_candidate(conn, context, "InactiveAssignment", assignment_status="INACTIVE")
    off_shift = conn.execute(
        """
        INSERT INTO shifts(
            name, code, start_time, end_time, is_active, tenant_id,
            scope_type, site_id, is_overnight, is_off_day, created_at, updated_at
        ) VALUES ('Duty Coverage Off', 'DC-OFF', '00:00', '00:00', 1, ?, 'SITE', ?, 0, 1,
                  CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        (context["tenant_id"], context["site_id"]),
    )
    overnight_shift = conn.execute(
        """
        INSERT INTO shifts(
            name, code, start_time, end_time, is_active, tenant_id,
            scope_type, site_id, is_overnight, is_off_day, created_at, updated_at
        ) VALUES ('Duty Coverage Night', 'DC-NIGHT', '23:00', '08:00', 1, ?, 'SITE', ?, 1, 0,
                  CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        (context["tenant_id"], context["site_id"]),
    )
    for candidate, roster_date, shift_id in (
        (off_day, "2026-08-20", int(off_shift.lastrowid)),
        (scheduled, "2026-08-20", context["shift_id"]),
        (overnight, "2026-08-19", int(overnight_shift.lastrowid)),
    ):
        conn.execute(
            """
            INSERT INTO employee_rosters(
                tenant_id, employee_id, employee_user_id, assignment_id,
                client_id, site_id, shift_id, roster_date, status, source,
                created_by_user_id, updated_by_user_id, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'scheduled', 'manual', ?, ?,
                      CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (
                context["tenant_id"],
                candidate["employee_id"],
                candidate["user_id"],
                candidate["assignment_id"],
                context["client_id"],
                context["site_id"],
                shift_id,
                roster_date,
                context["manager_id"],
                context["manager_id"],
            ),
        )
    for candidate, status in (
        (approved_leave, "approved"),
        (pending_leave, "pending"),
    ):
        conn.execute(
            """
            INSERT INTO leave_requests(
                employee_id, employee_user_id, assignment_id, employee_email,
                client_id, site_id, leave_type, date_from, date_to, reason,
                status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'permission', '2026-08-20', '2026-08-20',
                      'Phase 2 fixture', ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (
                candidate["employee_id"],
                candidate["user_id"],
                candidate["assignment_id"],
                candidate["email"],
                context["client_id"],
                context["site_id"],
                status,
            ),
        )
    conn.execute(
        """
        INSERT INTO attendance_events(
            idempotency_key, tenant_id, employee_id, employee_user_id,
            employee_email, assignment_id, client_id, site_id, event_type,
            event_source, event_time, work_date, event_status, raw_payload_json,
            created_at
        ) VALUES ('dc-phase2-attendance', ?, ?, ?, ?, ?, ?, ?, 'checkin', 'manual',
                  '2026-08-20 06:55:00', '2026-08-20', 'accepted', '{}',
                  CURRENT_TIMESTAMP)
        """,
        (
            context["tenant_id"],
            attendance["employee_id"],
            attendance["user_id"],
            attendance["email"],
            attendance["assignment_id"],
            context["client_id"],
            context["site_id"],
        ),
    )
    case = None
    if create_case:
        repository = DutyCoverageRepository(conn, context["tenant_id"])
        case = repository.create_case(
            _case_payload(context),
            actor_user_id=context["manager_id"],
            actor_role="manager_operational",
        )
    conn.commit()
    conn.close()
    return case, {
        "available": available,
        "off_day": off_day,
        "scheduled": scheduled,
        "approved_leave": approved_leave,
        "pending_leave": pending_leave,
        "attendance": attendance,
        "overnight": overnight,
        "inactive": inactive,
    }


def _preview_by_name(preview):
    return {row["display"]["name"]: row for row in preview["candidates"]}


def _table_counts(conn):
    tables = (
        "duty_coverage_cases",
        "duty_coverage_events",
        "employee_rosters",
        "assignments",
        "leave_requests",
        "attendance_events",
        "attendance_calculations",
    )
    return {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables}


def test_phase2_preview_is_deterministic_read_only_and_classifies_conflicts(
    duty_coverage_app,
):
    _, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case, _ = _prepare_phase2(db_path, context)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    before_counts = _table_counts(conn)
    before_case = dict(
        conn.execute(
            "SELECT status, revision, updated_at FROM duty_coverage_cases WHERE id = ?",
            (case["id"],),
        ).fetchone()
    )
    statements = []
    conn.set_trace_callback(lambda sql: statements.append(sql) if sql.lstrip().upper().startswith("SELECT") else None)
    service = DutyCoverageCandidatePreviewService(
        conn, tenant_a, identity_secret="phase2-preview-secret"
    )
    first = service.preview(case["case_key"], page_size=100)
    first_query_count = len(statements)
    statements.clear()
    second = service.preview(case["case_key"], page_size=100)
    assert first == second
    assert first_query_count <= 9
    assert len(statements) == first_query_count
    assert first["read_only"] is True
    assert first["pagination"]["total"] == 7
    assert first["preview_checksum"].startswith("dc_preview_")
    assert _table_counts(conn) == before_counts
    after_case = dict(
        conn.execute(
            "SELECT status, revision, updated_at FROM duty_coverage_cases WHERE id = ?",
            (case["id"],),
        ).fetchone()
    )
    assert after_case == before_case
    rows = _preview_by_name(first)
    filtered = service.preview(case["case_key"], query="Available", page_size=1)
    assert filtered["candidates"][0]["freshness_token"] == rows["Candidate Available"][
        "freshness_token"
    ]
    assert rows["Candidate Available"]["eligible_by_evaluated_rules"] is True
    assert rows["Candidate Available"]["current_day_roster_state"] == "none"
    assert rows["Candidate OffDay"]["eligible_by_evaluated_rules"] is True
    assert rows["Candidate OffDay"]["current_day_roster_state"] == "off_day"
    assert {item["code"] for item in rows["Candidate OffDay"]["warnings"]} == {
        "coverage_candidate_off_day_override_required"
    }
    expected_blockers = {
        "Candidate Scheduled": "coverage_candidate_scheduled_roster_conflict",
        "Candidate ApprovedLeave": "coverage_candidate_approved_leave",
        "Candidate Attendance": "coverage_candidate_attendance_conflict",
        "Candidate Overnight": "coverage_candidate_overnight_overlap",
    }
    for name, blocker_code in expected_blockers.items():
        assert rows[name]["eligible_by_evaluated_rules"] is False
        assert blocker_code in {item["code"] for item in rows[name]["blockers"]}
        assert all(item["message"] and item["action"] for item in rows[name]["blockers"])
    assert rows["Candidate PendingLeave"]["eligible_by_evaluated_rules"] is True
    assert {item["code"] for item in rows["Candidate PendingLeave"]["warnings"]} == {
        "coverage_candidate_pending_leave"
    }
    for row in first["candidates"]:
        assert row["candidate_key"].startswith("dc_candidate_")
        assert row["assignment"]["assignment_key"].startswith("dc_assignment_")
        assert "employee_id" not in row and "assignment_id" not in row["assignment"]
        assert {item["status"] for item in row["not_evaluated"]} == {"not_evaluated"}
        assert {item["code"] for item in row["not_evaluated"]} == set(
            first["not_evaluated_rules"]
        )
    conn.close()


def test_phase2_http_feature_permission_tenant_site_and_search_isolation(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, tenant_b = duty_coverage_app
    context_a = contexts[tenant_a]
    case, candidates = _prepare_phase2(db_path, context_a)
    endpoint = f"/dashboard/admin/rosters/duty-coverage/cases/{case['case_key']}/candidates"
    with application.test_client() as client:
        _login(client, context_a)
        disabled = client.get(endpoint)
    assert disabled.status_code == 404
    assert disabled.get_json()["code"] == "coverage_feature_disabled"

    application.config["DUTY_COVERAGE_ENABLED"] = True
    presensi._set_owner_console_independent_features(
        {presensi.DUTY_COVERAGE_FEATURE_FLAG: True}, tenant_a
    )
    with application.test_client() as client:
        _login(client, context_a)
        result = client.get(f"{endpoint}?q=Available&page=1&page_size=2")
        invalid_page = client.get(f"{endpoint}?page=invalid")
        _login(client, contexts[tenant_b])
        foreign = client.get(endpoint)
        _login(
            client,
            context_a,
            role="supervisor",
            user_id=context_a["supervisor_id"],
            email="duty-supervisor@test.local",
        )
        unassigned_supervisor = client.get(endpoint)
    assert result.status_code == 200
    assert result.get_json()["data"]["pagination"]["total"] == 1
    assert result.get_json()["data"]["candidates"][0]["display"]["name"] == candidates["available"]["name"]
    assert invalid_page.status_code == 422
    assert foreign.status_code == 404
    assert unassigned_supervisor.status_code == 404


def test_phase2_scale_query_count_and_pagination_do_not_grow_per_candidate(
    duty_coverage_app,
):
    _, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case, _ = _prepare_phase2(db_path, context)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    for index in range(120):
        _add_candidate(conn, context, f"Scale-{index:03d}")
    conn.commit()
    service = DutyCoverageCandidatePreviewService(
        conn, tenant_a, identity_secret="phase2-scale-secret"
    )
    counts = []
    elapsed = []
    for page_size in (1, 100):
        statements = []
        conn.set_trace_callback(
            lambda sql: statements.append(sql)
            if sql.lstrip().upper().startswith("SELECT")
            else None
        )
        started = perf_counter()
        preview = service.preview(case["case_key"], query="Scale", page_size=page_size)
        elapsed.append(perf_counter() - started)
        counts.append(len(statements))
        assert preview["pagination"]["total"] == 120
        assert len(preview["candidates"]) == page_size
    conn.set_trace_callback(None)
    assert counts[0] == counts[1] <= 9
    assert max(elapsed) < 1.5
    first_page = service.preview(case["case_key"], query="Scale", page=1, page_size=50)
    second_page = service.preview(case["case_key"], query="Scale", page=2, page_size=50)
    assert set(row["candidate_key"] for row in first_page["candidates"]).isdisjoint(
        row["candidate_key"] for row in second_page["candidates"]
    )
    conn.close()


def test_phase2_invalid_work_plan_fails_closed_without_mutation(duty_coverage_app):
    _, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case, candidates = _prepare_phase2(db_path, context)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    off_day_shift_id = conn.execute(
        "SELECT shift_id FROM employee_rosters WHERE employee_id = ?",
        (candidates["off_day"]["employee_id"],),
    ).fetchone()[0]
    conn.execute("UPDATE shifts SET is_active = 0 WHERE id = ?", (off_day_shift_id,))
    conn.commit()
    service = DutyCoverageCandidatePreviewService(
        conn, tenant_a, identity_secret="phase2-invalid-secret"
    )
    invalid_candidate = service.preview(case["case_key"], query="OffDay")
    assert invalid_candidate["candidates"][0]["eligible_by_evaluated_rules"] is False
    assert "coverage_candidate_roster_context_invalid" in {
        item["code"] for item in invalid_candidate["candidates"][0]["blockers"]
    }
    conn.execute("UPDATE shifts SET is_active = 0 WHERE id = ?", (context["shift_id"],))
    conn.commit()
    before = _table_counts(conn)
    with pytest.raises(DutyCoverageError) as error:
        service.preview(case["case_key"])
    assert error.value.code == "coverage_work_plan_unresolved"
    assert _table_counts(conn) == before
    conn.close()
