from __future__ import annotations

import csv
import io
import json
import sqlite3
from time import perf_counter

import pytest

import app as presensi
from services.work_time_exceptions import (
    ProjectionScope,
    WorkTimeReconciliationProjection,
)
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app
from tests.test_outsource_enterprise_playwright_smoke import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    _login_browser_context,
    sync_playwright,
)
from tests.test_overtime_coverage_compensation_phase4 import (
    _closed_cycle,
    _prepare_reconciliation,
)
from tests.test_work_time_exception_phase1 import _seed_timesheet_exception


def _scope(context, **overrides):
    values = {
        "tenant_id": context["tenant_id"],
        "can_view_attendance": True,
        "can_view_payroll": True,
    }
    values.update(overrides)
    return ProjectionScope(**values)


def test_phase4_projects_full_chain_and_so_reconciliation_without_salary_transfer(
    duty_coverage_app, monkeypatch
):
    actor, origin, replacement, origin_sheet, replacement_sheet, draft = (
        _prepare_reconciliation(duty_coverage_app, scheme="FULL_MONTHLY_DEDUCTION")
    )
    monkeypatch.setattr(presensi, "_resolve_pay_cycle", _closed_cycle)
    payroll_id = presensi._create_payroll_record(
        replacement["employee_email"], "2026-08", 5_000_000,
        require_canonical=True, actor=actor,
    )
    _, db_path, contexts, tenant_id, _ = duty_coverage_app
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    projection = WorkTimeReconciliationProjection(conn, _scope(contexts[tenant_id]))
    result = projection.list_chains(period_start="2026-08-01", period_end="2026-08-21")
    replacement_chain = next(
        row for row in result["items"] if row["timesheet"]["id"] == replacement_sheet["id"]
    )
    origin_chain = next(
        row for row in result["items"] if row["timesheet"]["id"] == origin_sheet["id"]
    )

    assert replacement_chain["contract_version"] == "work_time_reconciliation.v1"
    assert replacement_chain["authority_state"] == "PAYROLL_DRAFT"
    assert replacement_chain["attendance"]["source_count"] == 21
    assert replacement_chain["timesheet"]["summary"]["present_days"] == 21
    assert replacement_chain["overtime"]["period_status"] == "locked"
    assert replacement_chain["overtime"]["approved_request_count"] == 1
    assert replacement_chain["overtime"]["approved_amount"] == 800_000
    assert replacement_chain["payroll"]["id"] == payroll_id
    assert replacement_chain["payroll"]["authority_snapshot_matches"] is True
    assert {event["owner_type"] for event in replacement_chain["canonical_history"]} == {
        "timesheet", "overtime"
    }
    assert origin_chain["authority_state"] == "READY_FOR_PAYROLL"

    coverage = replacement_chain["duty_coverage_reconciliation"]
    assert coverage["origin_employee_id"] == origin["employee_id"]
    assert (coverage["origin_present_days"], coverage["origin_scheduled_days"]) == (19, 20)
    assert coverage["origin_absent_days"] == 1
    assert coverage["replacement_employee_id"] == replacement["employee_id"]
    assert (coverage["replacement_present_days"], coverage["replacement_scheduled_days"]) == (21, 21)
    assert coverage["overtime_request_id"] == draft["id"]
    assert coverage["approved_overtime_amount"] == 800_000
    assert coverage["salary_transfer"] is False
    assert coverage["compensation_owner"] == "overtime"

    exported = projection.export_rows(
        period_start="2026-08-01", period_end="2026-08-21"
    )
    replacement_export = next(row for row in exported if row["timesheet_id"] == replacement_sheet["id"])
    assert replacement_export["salary_transfer"] == "false"
    assert replacement_export["coverage_amount"] == 800_000
    assert "employee_email" not in replacement_export
    conn.close()


def test_phase4_api_export_are_tenant_safe_read_only_and_preserve_approved_payroll(
    duty_coverage_app, monkeypatch
):
    monkeypatch.setattr(presensi, "_payroll_enabled", lambda _user: True)
    actor, _origin, replacement, _origin_sheet, replacement_sheet, _draft = (
        _prepare_reconciliation(duty_coverage_app, scheme="PRORATED_ATTENDANCE")
    )
    monkeypatch.setattr(presensi, "_resolve_pay_cycle", _closed_cycle)
    payroll_id = presensi._create_payroll_record(
        replacement["employee_email"], "2026-08", 5_000_000,
        require_canonical=True, actor=actor,
    )
    approved = presensi._approve_payroll_record(payroll_id, actor)
    approved_snapshot = json.dumps(approved["payroll_authority"], sort_keys=True)
    application, db_path, contexts, tenant_id, foreign_tenant = duty_coverage_app

    with application.test_client() as client:
        _login(client, contexts[tenant_id], role="hr_superadmin")
        response = client.get(
            "/api/work-time/reconciliation",
            query_string={"period_start": "2026-08-01", "period_end": "2026-08-21"},
        )
        exported = client.get(
            "/api/work-time/reconciliation/export.csv",
            query_string={"period_start": "2026-08-01", "period_end": "2026-08-21"},
        )
        foreign = client.get(
            "/api/work-time/reconciliation",
            query_string={
                "period_start": "2026-08-01",
                "period_end": "2026-08-21",
                "client_id": contexts[foreign_tenant]["client_id"],
            },
        )
        read_only = client.post(
            "/api/work-time/reconciliation",
            json={"timesheet_id": replacement_sheet["id"]},
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        _login(
            client,
            contexts[tenant_id],
            role="employee",
            user_id=contexts[tenant_id]["employee_user_id"],
            email="duty-absent-a@test.local",
        )
        employee_denied = client.get(
            "/api/work-time/reconciliation",
            query_string={"period_start": "2026-08-01", "period_end": "2026-08-21"},
        )

    assert response.status_code == 200
    item = next(
        row for row in response.get_json()["data"]["items"]
        if row["timesheet"]["id"] == replacement_sheet["id"]
    )
    assert item["authority_state"] == "PAYROLL_APPROVED_IMMUTABLE"
    assert item["payroll"]["immutable"] is True
    assert exported.status_code == 200
    assert exported.headers["X-Content-Type-Options"] == "nosniff"
    csv_rows = list(csv.DictReader(io.StringIO(exported.get_data(as_text=True))))
    assert any(row["timesheet_id"] == str(replacement_sheet["id"]) for row in csv_rows)
    assert all(row["salary_transfer"] == "false" for row in csv_rows)
    assert foreign.status_code == 403
    assert read_only.status_code == 405
    assert employee_denied.status_code == 403

    preserved = presensi._get_payroll_by_id(payroll_id)
    assert preserved["status"] == "approved"
    assert json.dumps(preserved["payroll_authority"], sort_keys=True) == approved_snapshot
    conn = sqlite3.connect(db_path)
    assert conn.execute("SELECT COUNT(*) FROM payroll WHERE id = ?", (payroll_id,)).fetchone()[0] == 1
    conn.close()


def test_phase4_approved_stale_authority_requires_correction_cycle_not_rewrite(
    duty_coverage_app, monkeypatch
):
    actor, _origin, replacement, _origin_sheet, replacement_sheet, _draft = (
        _prepare_reconciliation(duty_coverage_app, scheme="FULL_MONTHLY_DEDUCTION")
    )
    monkeypatch.setattr(presensi, "_resolve_pay_cycle", _closed_cycle)
    payroll_id = presensi._create_payroll_record(
        replacement["employee_email"], "2026-08", 5_000_000,
        require_canonical=True, actor=actor,
    )
    approved = presensi._approve_payroll_record(payroll_id, actor)
    snapshot = json.dumps(approved["payroll_authority"], sort_keys=True)
    presensi._transition_overtime_period(
        replacement_sheet["id"], action="REOPEN", actor=actor,
        reason="Correction after approved payroll.",
    )
    _, db_path, contexts, tenant_id, _ = duty_coverage_app
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    result = WorkTimeReconciliationProjection(
        conn, _scope(contexts[tenant_id])
    ).list_chains(period_start="2026-08-01", period_end="2026-08-21")
    item = next(row for row in result["items"] if row["timesheet"]["id"] == replacement_sheet["id"])
    assert item["authority_state"] == "PAYROLL_APPROVED_STALE_IMMUTABLE"
    assert item["payroll"]["immutable"] is True
    assert item["payroll"]["next_action"] == "CORRECTION_CYCLE"
    conn.close()
    preserved = presensi._get_payroll_by_id(payroll_id)
    assert json.dumps(preserved["payroll_authority"], sort_keys=True) == snapshot


def test_phase4_projection_requires_both_attendance_and_payroll_permissions(
    duty_coverage_app,
):
    _, db_path, contexts, tenant_id, _ = duty_coverage_app
    conn = sqlite3.connect(db_path)
    with pytest.raises(PermissionError, match="work_time_reconciliation_permission_denied"):
        WorkTimeReconciliationProjection(
            conn, _scope(contexts[tenant_id], can_view_payroll=False)
        )
    with pytest.raises(PermissionError, match="work_time_reconciliation_permission_denied"):
        WorkTimeReconciliationProjection(
            conn, _scope(contexts[tenant_id], can_view_attendance=False)
        )
    conn.close()


def test_phase4_projection_is_bounded_and_keyset_paginated_at_250_rows(
    duty_coverage_app,
):
    _, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    timesheet_ids = []
    for index in range(250):
        cursor = conn.execute(
            """
            INSERT INTO timesheets(
                timesheet_key, timesheet_version, contract_version, tenant_id,
                employee_id, client_id, site_id, period_start, period_end, status,
                attendance_calculation_version, summary_json,
                source_calculation_ids_json, is_active, approval_revision,
                locked_at, created_at, updated_at
            ) VALUES (?, 1, 'timesheet.v1', ?, ?, ?, ?, '2026-08-01',
                      '2026-08-31', 'approved', 'attendance.v1', ?, '[]', 1, 1,
                      CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (
                f"wtrc-scale-{index:03d}", tenant_id, context["employee_id"],
                context["client_id"], context["site_id"],
                json.dumps({"scheduled_work_days": 20, "present_days": 20}),
            ),
        )
        timesheet_ids.append(int(cursor.lastrowid))
    conn.executemany(
        """
        INSERT INTO overtime_period_locks(
            timesheet_id, tenant_id, employee_id, period_start, period_end,
            lock_version, status, is_active, reason, locked_at, created_at
        ) VALUES (?, ?, ?, '2026-08-01', '2026-08-31', 1, 'locked', 1,
                  'Scale fixture', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        [(value, tenant_id, context["employee_id"]) for value in timesheet_ids],
    )
    conn.commit()
    projection = WorkTimeReconciliationProjection(conn, _scope(context))
    statements = []
    conn.set_trace_callback(
        lambda sql: statements.append(sql)
        if sql.lstrip().upper().startswith("SELECT") else None
    )
    started = perf_counter()
    first = projection.list_chains(
        period_start="2026-08-01", period_end="2026-08-31", limit=200
    )
    elapsed = perf_counter() - started
    conn.set_trace_callback(None)
    second = projection.list_chains(
        period_start="2026-08-01", period_end="2026-08-31",
        limit=200, cursor=first["next_cursor"],
    )
    filtered_first = projection.list_chains(
        period_start="2026-08-01", period_end="2026-08-31",
        authority_state="READY_FOR_PAYROLL", limit=200,
    )
    filtered_second = projection.list_chains(
        period_start="2026-08-01", period_end="2026-08-31",
        authority_state="READY_FOR_PAYROLL", limit=200,
        cursor=filtered_first["next_cursor"],
    )
    first_keys = {row["chain_key"] for row in first["items"]}
    second_keys = {row["chain_key"] for row in second["items"]}
    assert len(first["items"]) == 200
    assert len(second["items"]) == 50
    assert first_keys.isdisjoint(second_keys)
    assert len(filtered_first["items"]) == 200
    assert len(filtered_second["items"]) == 50
    assert {
        row["chain_key"] for row in filtered_first["items"]
    }.isdisjoint({row["chain_key"] for row in filtered_second["items"]})
    assert len(statements) <= 3
    assert elapsed < 1.5
    conn.close()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase4_browser_reconciliation_reload_export_mobile_and_retry(
    duty_coverage_app, monkeypatch
):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    conn = sqlite3.connect(db_path)
    timesheet_id = _seed_timesheet_exception(conn, context, suffix="phase4-browser")
    conn.execute(
        "UPDATE timesheets SET status = 'approved', locked_at = CURRENT_TIMESTAMP WHERE id = ?",
        (timesheet_id,),
    )
    conn.execute(
        """
        INSERT INTO overtime_period_locks(
            timesheet_id, tenant_id, employee_id, period_start, period_end,
            lock_version, status, is_active, reason, locked_at, created_at
        ) VALUES (?, ?, ?, '2026-08-01', '2026-08-31', 1, 'locked', 1,
                  'Phase 4 browser fixture', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        (timesheet_id, tenant_id, context["employee_id"]),
    )
    conn.execute(
        "UPDATE users SET password_hash = ?, role = 'hr_superadmin' WHERE id = ?",
        (presensi._generate_password_hash("secret123"), context["manager_id"]),
    )
    conn.commit()
    conn.close()
    monkeypatch.setattr(presensi, "_payroll_enabled", lambda _user: True)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_a, **_k: None)
    monkeypatch.setattr(presensi, "_require_subscription_status", lambda *_a, **_k: None)

    port = _free_port()
    server = _ServerThread(application, port)
    server.start()
    base_url = f"http://127.0.0.1:{port}"
    page_errors = []
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            browser_context = browser.new_context(
                base_url=base_url, viewport={"width": 1440, "height": 1000}
            )
            _login_browser_context(browser_context, base_url, context["manager_email"])
            page = browser_context.new_page()
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            page.goto(f"{base_url}/dashboard/admin/work-time-reconciliation", wait_until="networkidle")
            page.locator("#wtrcStart").fill("2026-08-01")
            page.locator("#wtrcEnd").fill("2026-08-31")
            page.get_by_role("button", name="Terapkan filter").click()
            item = page.locator(f'[data-wtrc-key]').filter(has_text=f"Timesheet #{timesheet_id}")
            item.wait_for()
            item.click()
            detail = page.locator("[data-wtrc-detail]")
            detail.get_by_text(f"#{timesheet_id} v1 · approved", exact=True).wait_for()
            assert detail.get_by_text("Tidak ada transfer gaji", exact=False).count() == 0
            selected_key = item.get_attribute("data-wtrc-key")
            assert "chain_key=" in page.url
            assert "period_start=2026-08-01" in page.url
            export_href = page.locator("[data-wtrc-export]").get_attribute("href")
            assert export_href.startswith("/api/work-time/reconciliation/export.csv?")

            page.reload(wait_until="networkidle")
            page.locator(f'[data-wtrc-key="{selected_key}"]').wait_for()
            assert page.locator(f'[data-wtrc-key="{selected_key}"]').get_attribute("aria-pressed") == "true"
            detail = page.locator("[data-wtrc-detail]")
            detail.press("Escape")
            assert page.evaluate("document.activeElement?.dataset?.wtrcKey") == selected_key

            page.set_viewport_size({"width": 390, "height": 844})
            overflow = page.locator("[data-wtrc-root]").evaluate(
                "node => ({scrollWidth: node.scrollWidth, clientWidth: node.clientWidth})"
            )
            assert overflow["scrollWidth"] <= overflow["clientWidth"] + 1, overflow

            failed_once = {"value": False}
            def fail_first(route):
                if not failed_once["value"]:
                    failed_once["value"] = True
                    route.fulfill(status=503, content_type="application/json", body='{"ok":false,"message":"synthetic retry"}')
                else:
                    route.continue_()
            page.route("**/api/work-time/reconciliation?*", fail_first)
            page.locator("[data-wtrc-refresh]").click()
            page.get_by_role("button", name="Coba lagi").wait_for()
            page.get_by_role("button", name="Coba lagi").click()
            page.locator("[data-wtrc-key]").wait_for()
            assert page_errors == []
            browser_context.close()
            browser.close()
    finally:
        server.stop()
