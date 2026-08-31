from __future__ import annotations

import json
import sqlite3
import time

import app as presensi
from services.work_time_exceptions import (
    CONTRACT_VERSION,
    ProjectionScope,
    WorkTimeExceptionProjection,
)
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app


def _seed_attendance_exception(conn, context, *, suffix="a"):
    return int(conn.execute(
        """
        INSERT INTO attendance_calculations (
            calculation_key, result_version, calculation_version, tenant_id,
            employee_id, client_id, site_id, work_date, source_system, status,
            lifecycle_status, blockers_json, warnings_json, result_json, is_active,
            created_at
        ) VALUES (?, 1, 'attendance.v1', ?, ?, ?, ?, '2026-08-20',
                  'canonical', 'draft', 'draft', ?, '[]', '{}', 1, CURRENT_TIMESTAMP)
        """,
        (
            f"wtex-attendance-{suffix}", context["tenant_id"], context["employee_id"],
            context["client_id"], context["site_id"],
            json.dumps([{"code": "missing_checkout"}]),
        ),
    ).lastrowid)


def _seed_timesheet_exception(conn, context, *, suffix, status="draft"):
    return int(conn.execute(
        """
        INSERT INTO timesheets (
            timesheet_key, timesheet_version, contract_version, tenant_id,
            employee_id, client_id, site_id, period_start, period_end, status,
            attendance_calculation_version, summary_json, source_calculation_ids_json,
            is_active, approval_revision, created_at, updated_at
        ) VALUES (?, 1, 'timesheet.v1', ?, ?, ?, ?, '2026-08-01', '2026-08-31', ?,
                  'attendance.v1', '{}', '[]', 1, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        (
            f"wtex-timesheet-{suffix}", context["tenant_id"], context["employee_id"],
            context["client_id"], context["site_id"], status,
        ),
    ).lastrowid)


def _seed_payroll_exception(conn, context):
    employee_email = conn.execute(
        "SELECT email FROM employees WHERE id = ?", (context["employee_id"],)
    ).fetchone()[0]
    return int(conn.execute(
        """
        INSERT INTO payroll (
            employee_id, client_id, site_id, employee_email, period,
            salary_base, total_gaji, period_start, period_end, status,
            official_calculation_source, created_at, updated_at
        ) VALUES (?, ?, ?, ?, '2026-08', 5000000, 5000000,
                  '2026-08-01', '2026-08-31', 'draft',
                  'attendance_summary_by_cycle', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        (context["employee_id"], context["client_id"], context["site_id"], employee_email),
    ).lastrowid)


def _scope(context, **overrides):
    values = {
        "tenant_id": context["tenant_id"],
        "can_view_attendance": True,
        "can_view_payroll": True,
        "can_view_coverage": True,
        "can_view_approvals": True,
    }
    values.update(overrides)
    return ProjectionScope(**values)


def test_phase1_projection_is_tenant_safe_stable_and_permission_aware(duty_coverage_app):
    _application, db_path, contexts, tenant_a, tenant_b = duty_coverage_app
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    attendance_id = _seed_attendance_exception(conn, contexts[tenant_a], suffix="a")
    _seed_attendance_exception(conn, contexts[tenant_b], suffix="b")
    timesheet_id = _seed_timesheet_exception(conn, contexts[tenant_a], suffix="a")
    _seed_timesheet_exception(conn, contexts[tenant_b], suffix="b")
    payroll_id = _seed_payroll_exception(conn, contexts[tenant_a])
    conn.commit()

    projection = WorkTimeExceptionProjection(conn, _scope(contexts[tenant_a]))
    first = projection.list_exceptions(period_start="2026-08-01", period_end="2026-08-31")
    assert first["contract_version"] == CONTRACT_VERSION
    assert {item["tenant_id"] for item in first["items"]} == {tenant_a}
    projected_ids = {(item["owner_type"], item["canonical_id"]) for item in first["items"]}
    assert {
        ("attendance", attendance_id),
        ("timesheet", timesheet_id),
        ("payroll", payroll_id),
    } <= projected_ids
    attendance = next(item for item in first["items"] if item["owner_type"] == "attendance")
    assert attendance["severity"] == "BLOCKER"
    assert attendance["metadata"]["source_blocker_code"] == "missing_checkout"
    assert "@" not in attendance["exception_key"]

    conn.execute(
        "UPDATE attendance_calculations SET result_version = 2 WHERE id = ?",
        (attendance_id,),
    )
    conn.commit()
    second = projection.list_exceptions(period_start="2026-08-01", period_end="2026-08-31")
    updated = next(item for item in second["items"] if item["owner_type"] == "attendance")
    assert updated["exception_key"] == attendance["exception_key"]
    assert updated["source_revision"] == "2"

    without_attendance = WorkTimeExceptionProjection(
        conn, _scope(contexts[tenant_a], can_view_attendance=False)
    ).list_exceptions(period_start="2026-08-01", period_end="2026-08-31")
    assert all(item["owner_type"] != "attendance" for item in without_attendance["items"])
    without_payroll = WorkTimeExceptionProjection(
        conn, _scope(contexts[tenant_a], can_view_payroll=False)
    ).list_exceptions(period_start="2026-08-01", period_end="2026-08-31")
    assert all(item["owner_type"] != "payroll" for item in without_payroll["items"])
    blockers = projection.list_exceptions(
        period_start="2026-08-01", period_end="2026-08-31", severity="BLOCKER"
    )
    assert blockers["items"]
    assert all(item["severity"] == "BLOCKER" for item in blockers["items"])
    conn.close()


def test_phase1_api_rejects_cross_tenant_scope_and_invalid_contract(duty_coverage_app):
    application, db_path, contexts, tenant_a, tenant_b = duty_coverage_app
    conn = sqlite3.connect(db_path)
    _seed_timesheet_exception(conn, contexts[tenant_a], suffix="api-a")
    conn.commit()
    conn.close()

    with application.test_client() as client:
        _login(client, contexts[tenant_a])
        response = client.get(
            "/api/work-time/exceptions?period_start=2026-08-01&period_end=2026-08-31"
        )
        foreign = client.get(
            "/api/work-time/exceptions",
            query_string={
                "period_start": "2026-08-01",
                "period_end": "2026-08-31",
                "client_id": contexts[tenant_b]["client_id"],
            },
        )
        invalid_period = client.get(
            "/api/work-time/exceptions?period_start=2026-09-01&period_end=2026-08-01"
        )
        read_only = client.post(
            "/api/work-time/exceptions",
            json={"period_start": "2026-08-01", "period_end": "2026-08-31"},
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        _login(
            client,
            contexts[tenant_a],
            role="employee",
            user_id=contexts[tenant_a]["employee_user_id"],
            email="duty-absent-a@test.local",
        )
        employee_denied = client.get(
            "/api/work-time/exceptions?period_start=2026-08-01&period_end=2026-08-31"
        )

    assert response.status_code == 200
    assert response.get_json()["data"]["items"][0]["tenant_id"] == tenant_a
    assert foreign.status_code == 403
    assert invalid_period.status_code == 400
    assert invalid_period.get_json()["code"] == "invalid_work_time_period"
    assert read_only.status_code == 405
    assert employee_denied.status_code == 403


def test_phase1_keyset_cursor_has_no_duplicate(duty_coverage_app):
    _application, db_path, contexts, tenant_a, _tenant_b = duty_coverage_app
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    for index in range(5):
        _seed_timesheet_exception(conn, contexts[tenant_a], suffix=f"page-{index}")
    conn.commit()
    projection = WorkTimeExceptionProjection(conn, _scope(contexts[tenant_a]))

    first = projection.list_exceptions(
        period_start="2026-08-01", period_end="2026-08-31",
        owner_type="timesheet", limit=2,
    )
    second = projection.list_exceptions(
        period_start="2026-08-01", period_end="2026-08-31",
        owner_type="timesheet", limit=2, cursor=first["next_cursor"],
    )
    assert len(first["items"]) == 2
    assert len(second["items"]) == 2
    assert first["next_cursor"]
    assert {item["exception_key"] for item in first["items"]}.isdisjoint(
        {item["exception_key"] for item in second["items"]}
    )
    assert min(item["canonical_id"] for item in second["items"]) > max(
        item["canonical_id"] for item in first["items"]
    )
    conn.close()


def test_phase1_projection_query_count_is_bounded(duty_coverage_app):
    _application, db_path, contexts, tenant_a, _tenant_b = duty_coverage_app
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    for index in range(1_000):
        employee_context = dict(contexts[tenant_a])
        if index:
            employee_context["employee_id"] = int(conn.execute(
                """
                INSERT INTO employees (
                    nik, name, email, no_hp, address, gender, status_nikah,
                    is_active, tenant_id, client_id, site_id, created_at, updated_at
                ) VALUES (?, ?, ?, ?, 'Test address', 'male', 'single', 1, ?, ?, ?,
                          CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                """,
                (
                    f"WTEX-{index:04d}", f"WTEX Employee {index}",
                    f"wtex-{index}@test.local", f"0899{index:08d}", tenant_a,
                    contexts[tenant_a]["client_id"], contexts[tenant_a]["site_id"],
                ),
            ).lastrowid)
        _seed_timesheet_exception(conn, employee_context, suffix=f"bounded-{index}")
    conn.commit()
    statements = []
    conn.set_trace_callback(lambda sql: statements.append(sql) if sql.lstrip().upper().startswith("SELECT") else None)
    changes_before = conn.total_changes
    started = time.perf_counter()
    result = WorkTimeExceptionProjection(conn, _scope(contexts[tenant_a])).list_exceptions(
        period_start="2026-08-01", period_end="2026-08-31", limit=200,
    )
    elapsed = time.perf_counter() - started
    conn.set_trace_callback(None)
    assert len(result["items"]) == 200
    assert result["next_cursor"]
    assert len(statements) <= 12
    assert elapsed < 1.5
    assert conn.total_changes == changes_before
    conn.close()
