from datetime import date
import json
from pathlib import Path
import sys
import threading

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from tests.test_attendance_calculation_stage5 import _seed_stage5_base
from tests.test_outsource_enterprise_playwright_smoke import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    _login_browser_context,
    sync_playwright,
)


def _day_cycle(period_key: str, work_date: str) -> dict:
    return {
        "period": period_key,
        "period_start": work_date,
        "period_end": work_date,
        "pay_date": work_date,
        "payroll_schedule": "MONTH_END",
        "payroll_scheme": "FULL_MONTHLY_DEDUCTION",
        "policy_id": None,
        "policy": presensi.DEFAULT_ATTENDANCE_POLICY.copy(),
        "cutoff_status": "REVIEW",
        "cutoff_config": {
            "payroll_schedule": "MONTH_END",
            "cutoff_day": 0,
            "cutoff_time": "00:00",
            "review_days": 0,
        },
    }


def _seed_canonical_browser_flow(tmp_path, monkeypatch):
    database = tmp_path / "attendance_payroll_browser_e2e.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret-attendance-payroll-browser")
    monkeypatch.setattr(presensi, "DB_PATH", str(database))
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(presensi, "_require_subscription_status", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(presensi, "_require_permission", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(presensi, "_require_module_access", lambda *_args, **_kwargs: None)
    presensi._init_db()
    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = 50400",
            (presensi._generate_password_hash("secret123"),),
        )
        conn.execute(
            "UPDATE sites SET latitude = ?, longitude = ?, radius_meters = ? WHERE id = 50300",
            (-6.2, 106.816666, 250),
        )
        conn.executemany(
            """
            INSERT INTO tenant_modules (tenant_id, module_key, source, is_enabled, created_at, updated_at)
            VALUES (50100, ?, 'test_fixture', 1, ?, ?)
            ON CONFLICT(tenant_id, module_key) DO UPDATE SET is_enabled = 1, updated_at = excluded.updated_at
            """,
            [
                (presensi.MODULE_EMPLOYEE, presensi._now_ts(), presensi._now_ts()),
                (presensi.MODULE_PAYROLL, presensi._now_ts(), presensi._now_ts()),
            ],
        )
        conn.commit()
    finally:
        conn.close()
    admin_id = presensi._create_user(
        name="Canonical Payroll Admin",
        email="canonical.payroll.admin@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=50100,
        client_id=50200,
        site_id=50300,
        tier="enterprise",
    )
    presensi._set_owner_console_addons(
        [presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE, presensi.ADDON_PAYROLL],
        50100,
    )
    work_date = presensi._today_key()
    period_key = work_date[:7]
    monkeypatch.setattr(
        presensi,
        "_resolve_pay_cycle",
        lambda *_args, **_kwargs: _day_cycle(period_key, work_date),
    )
    return {
        "database": database,
        "admin_id": admin_id,
        "admin_email": "canonical.payroll.admin@test.local",
        "employee_email": "stage5@test.local",
        "employee_id": 50500,
        "work_date": work_date,
        "period": period_key,
    }


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_canonical_attendance_to_payroll_browser_flow_persists_and_revalidates_authority(tmp_path, monkeypatch):
    seeded = _seed_canonical_browser_flow(tmp_path, monkeypatch)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    port = _free_port()
    server = _ServerThread(flask_app, port)
    # Drain in-flight requests before monkeypatch restores the fixture DB path.
    # Employee pages prefetch panels and poll settings; shutting only the accept
    # loop can leave a request using a different DB after test teardown.
    request_threads = []
    process_request_thread = server.server.process_request_thread
    def tracked_request_thread(request, client_address):
        request_threads.append(threading.current_thread())
        process_request_thread(request, client_address)
    server.server.process_request_thread = tracked_request_thread
    server.start()
    base_url = f"http://127.0.0.1:{port}"
    page_errors = []

    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)

            employee_context = browser.new_context(
                base_url=base_url,
                viewport={"width": 1280, "height": 900},
                geolocation={"latitude": -6.2, "longitude": 106.816666},
                permissions=["geolocation"],
            )
            _login_browser_context(employee_context, base_url, seeded["employee_email"])
            employee_page = employee_context.new_page()
            employee_page.on(
                "pageerror",
                lambda error: page_errors.append(f"{employee_page.url}: {error}"),
            )
            employee_page.goto(f"{base_url}/dashboard/pegawai-enterprise/attendance", wait_until="domcontentloaded")
            employee_page.locator("[data-v2-capture-gps]:enabled").wait_for()
            assert employee_page.locator("[data-v2-att-method]").get_attribute("value") == "gps"
            employee_page.locator("[data-v2-capture-gps]").click()
            employee_page.locator("[data-v2-coordinate-line]").filter(has_text="/").wait_for()

            with employee_page.expect_response(
                lambda response: response.url.endswith("/api/attendance/checkin")
                and response.request.method == "POST"
            ) as checkin_response:
                employee_page.locator('[data-v2-attendance-action="checkin"]').click()
            assert checkin_response.value.status == 200
            employee_page.locator("[data-v2-attendance-status-line]").filter(has_text="Presensi tercatat").wait_for()

            with employee_page.expect_response(
                lambda response: response.url.endswith("/api/attendance/checkout")
                and response.request.method == "POST"
            ) as checkout_response:
                employee_page.locator('[data-v2-attendance-action="checkout"]').click()
            assert checkout_response.value.status == 200
            employee_page.locator("[data-v2-attendance-status-line]").filter(has_text="Check-out tercatat").wait_for()
            employee_page.reload(wait_until="domcontentloaded")
            employee_page.locator("[data-v2-attendance-list]:visible").filter(has_text="checkout").wait_for()
            attendance_text = employee_page.locator("[data-v2-attendance-list]:visible").inner_text().lower()
            assert "checkin" in attendance_text
            assert "checkout" in attendance_text
            employee_context.close()

            conn = presensi._db_connect()
            try:
                conn.execute(
                    "UPDATE attendance_events SET event_time = ? WHERE employee_id = ? AND event_type = 'checkin'",
                    (f'{seeded["work_date"]} 08:05:00', seeded["employee_id"]),
                )
                conn.execute(
                    "UPDATE attendance_events SET event_time = ? WHERE employee_id = ? AND event_type = 'checkout'",
                    (f'{seeded["work_date"]} 18:35:00', seeded["employee_id"]),
                )
                conn.execute(
                    "UPDATE attendance SET time = '08:05' WHERE employee_id = ? AND action = 'checkin'",
                    (seeded["employee_id"],),
                )
                conn.execute(
                    "UPDATE attendance SET time = '18:35' WHERE employee_id = ? AND action = 'checkout'",
                    (seeded["employee_id"],),
                )
                conn.commit()
            finally:
                conn.close()
            calculation = presensi._canonical_attendance_calculation_run(
                employee_id=seeded["employee_id"],
                start_date=seeded["work_date"],
                end_date=seeded["work_date"],
                final=True,
            )
            assert calculation["ready_for_ds1"] is True
            assert calculation["days"][0]["actual_checkout"] == "18:35"

            admin_context = browser.new_context(base_url=base_url, viewport={"width": 1440, "height": 1000})
            _login_browser_context(admin_context, base_url, seeded["admin_email"])
            page = admin_context.new_page()
            page.on("pageerror", lambda error: page_errors.append(f"{page.url}: {error}"))

            page.goto(f"{base_url}/dashboard/admin/timesheets", wait_until="networkidle")
            page.locator("#tsoEmployee").select_option(str(seeded["employee_id"]))
            page.locator("#tsoMonth").fill(seeded["period"])
            page.evaluate(
                """(workDate) => {
                    document.querySelector('#tsoPeriodStart').value = workDate;
                    document.querySelector('#tsoPeriodEnd').value = workDate;
                }""",
                seeded["work_date"],
            )
            with page.expect_response(lambda response: response.url.endswith("/api/timesheets/generate")) as generated_response:
                page.locator("[data-tso-generate-form] button[type=submit]").click()
            assert generated_response.value.status == 201
            timesheet_id = (generated_response.value.json().get("data") or {})["id"]
            page.locator("[data-tso-single-modal][open]").wait_for(state="visible", timeout=5000)
            page.locator("[data-tso-single-modal] [data-tso-single-close]").first.click()
            row = page.locator("[data-tso-timesheet-body] tr").filter(has_text="Stage5 Worker")
            row.locator('[data-tso-transition="submit"]').click()
            row = page.locator("[data-tso-timesheet-body] tr").filter(has_text="Stage5 Worker")
            row.locator('[data-tso-transition="approve"]').click()
            page.locator('[data-tso-kpi="approved"]').filter(has_text="1").wait_for()
            page.reload(wait_until="networkidle")
            assert "approved" in page.locator("[data-tso-timesheet-body]").inner_text().lower()
            assert "Locked" in page.locator("[data-tso-timesheet-body]").inner_text()

            page.goto(f"{base_url}/dashboard/admin/overtime", wait_until="networkidle")
            policy_form = page.locator("[data-tso-policy-form]")
            policy_form.locator('[name="effective_from"]').fill(seeded["work_date"])
            with page.expect_response(lambda response: response.url.endswith("/api/overtime/policies")) as policy_response:
                policy_form.locator('button[type="submit"]').click()
            assert policy_response.value.status == 201
            page.locator('[data-tso-detail-id]').click()
            page.locator('[data-tso-manual-fallback] summary').click()
            overtime_form = page.locator("[data-tso-ot-form]")
            overtime_form.locator('[name="work_date"]').fill(seeded["work_date"])
            overtime_form.locator('[name="requested_minutes"]').fill("120")
            overtime_form.locator('[name="reason"]').fill("Canonical browser operational extension")
            with page.expect_response(
                lambda response: response.url.endswith("/api/overtime/requests")
                and response.request.method == "POST"
            ) as overtime_response:
                overtime_form.locator('button[type="submit"]').click()
            assert overtime_response.value.status == 201
            overtime_id = (overtime_response.value.json().get("data") or {})["id"]
            page.locator(f'[data-ot-action="approve"][data-id="{overtime_id}"]').click()
            page.locator('[data-tso-action-dialog] [data-tso-action-submit]').click()
            page.locator("[data-tso-ot-list]").filter(has_text="approved").wait_for()
            page.locator('[data-tso-period-action="lock"]').click()
            action_dialog = page.locator('[data-tso-action-dialog]')
            action_dialog.locator('[name="note"]').fill("Canonical Payroll cutoff")
            with page.expect_response(
                lambda response: response.url.endswith(f"/api/overtime/periods/{timesheet_id}/lock")
            ) as lock_response:
                action_dialog.locator('[data-tso-action-submit]').click()
            assert lock_response.value.status == 200
            page.locator("[data-tso-period-status]").filter(has_text="locked").wait_for()
            page.reload(wait_until="networkidle")
            page.locator('[data-tso-detail-id]').click()
            page.locator("[data-tso-period-status]").filter(has_text="locked").wait_for()
            assert page.locator('[data-tso-period-action="lock"]').count() == 0

            page.goto(f"{base_url}/dashboard/admin/payroll?payroll_tab=gmiDesign&site_id=50300&setup_period={seeded['period']}", wait_until="networkidle")
            page.locator('[data-pd-setup-scope="bulk"]').check()
            page.locator(f'.pd-employee-bulk-checkbox[value="{seeded["employee_id"]}"]').wait_for(state="attached")
            page.locator(f'.pd-employee-bulk-checkbox[value="{seeded["employee_id"]}"]').check()
            page.locator('#salaryBase:enabled').wait_for()
            page.locator("#salaryBase").fill("5000000")
            with page.expect_response(lambda response: "/api/payroll/generate?" in response.url) as payroll_response:
                page.locator("#payrollGenerateForm button[type=submit]").click()
            assert payroll_response.value.status == 200, payroll_response.value.text()
            payroll = payroll_response.value.json()["data"]
            assert payroll["official_calculation_source"] == "approved_timesheet_and_overtime"
            page.locator("#payrollRows").filter(has_text="Canonical Timesheet + Overtime").wait_for()
            page.reload(wait_until="networkidle")
            page.locator("#periodSelect").evaluate(
                "(node, value) => { if (![...node.options].some(o => o.value === value)) node.add(new Option(value, value)); }",
                seeded["period"],
            )
            page.locator("#periodSelect").select_option(seeded["period"])
            page.locator("#btnLoadPayroll").click()
            page.locator("#payrollRows").filter(has_text="Canonical Timesheet + Overtime").wait_for()
            page.locator("#payrollRows button", has_text="Detail").click()
            page.locator("#payrollDetailModal.show").wait_for()
            assert page.locator("#detailOfficialSource").inner_text() == "Canonical Timesheet + Overtime"
            assert page_errors == []
            admin_context.close()
            browser.close()
    finally:
        server.stop()
        server.join(timeout=5)
        for thread in request_threads:
            thread.join(timeout=10)
        assert not any(thread.is_alive() for thread in request_threads), "Fixture requests must finish before DB teardown"
        server.server.server_close()

    conn = presensi._db_connect()
    try:
        timesheet = conn.execute(
            "SELECT status, locked_at FROM timesheets WHERE id = ?",
            (timesheet_id,),
        ).fetchone()
        overtime = conn.execute(
            "SELECT status, locked_at FROM overtime_requests WHERE id = ?",
            (overtime_id,),
        ).fetchone()
        period_lock = conn.execute(
            "SELECT status, locked_at FROM overtime_period_locks WHERE timesheet_id = ? AND is_active = 1",
            (timesheet_id,),
        ).fetchone()
        payroll_row = conn.execute(
            "SELECT status, official_calculation_source, payroll_authority_json FROM payroll WHERE id = ?",
            (payroll["id"],),
        ).fetchone()
    finally:
        conn.close()
    authority = json.loads(payroll_row["payroll_authority_json"])
    assert timesheet["status"] == "approved" and timesheet["locked_at"]
    assert overtime["status"] == "approved" and overtime["locked_at"]
    assert period_lock["status"] == "locked" and period_lock["locked_at"]
    assert payroll_row["status"] == "draft"
    assert payroll_row["official_calculation_source"] == "approved_timesheet_and_overtime"
    assert authority["contract_version"] == presensi.PAYROLL_SOURCE_VERSION
    assert authority["timesheet_id"] == timesheet_id
    assert authority["approved_overtime_minutes"] == 90
