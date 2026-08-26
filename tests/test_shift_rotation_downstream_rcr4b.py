import json

import pytest

import app as presensi
from tests.test_outsource_enterprise_playwright_smoke import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    _login_browser_context,
    sync_playwright,
)
from tests.test_shift_employee_canonical_r1b import r1b_db
from tests.test_shift_rotation_preview_rcr2 import _apply_schema
from tests.test_shift_rotation_ui_rcr3b import _flask_app


WORK_DATES = ("2026-09-01", "2026-09-02", "2026-09-03")


def _hr_actor():
    return presensi.User(
        id=91900,
        email="rcr4b.hr@test.local",
        role="hr_superadmin",
        name="RCR4B HR",
        tenant_id=91000,
        tier="enterprise",
    )


def _seed_transfer_foundation():
    conn = presensi._db_connect()
    now = presensi._now_ts()
    try:
        conn.execute(
            """
            INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at)
            VALUES (91201, 91000, 91100, 'RCR4B Site Transfer', 'Asia/Jakarta', 1, ?)
            """,
            (now,),
        )
        conn.execute(
            "UPDATE assignments SET end_date = '2026-09-02', updated_at = ? WHERE id = 91600",
            (now,),
        )
        conn.execute(
            """
            INSERT INTO assignments (
                id, tenant_id, employee_id, employee_user_id, client_id, site_id,
                start_date, end_date, status, created_at, updated_at
            ) VALUES (91601, 91000, 91300, 91400, 91100, 91201,
                      '2026-09-03', NULL, 'ACTIVE', ?, ?)
            """,
            (now, now),
        )
        conn.executemany(
            """
            INSERT INTO shifts (
                id, tenant_id, name, code, start_time, end_time, grace_minutes,
                minimum_work_minutes, is_overnight, is_off_day, is_active, created_at
            ) VALUES (?, 91000, ?, ?, ?, ?, 0, ?, ?, ?, 1, ?)
            """,
            (
                (91510, "RCR4B Overnight", "RCR4B-NIGHT", "23:00", "07:00", 420, 1, 0, now),
                (91511, "RCR4B Off Day", "RCR4B-OFF", "00:00", "00:00", 0, 0, 1, now),
            ),
        )
        conn.executemany(
            """
            INSERT OR IGNORE INTO site_shift_availability (
                tenant_id, site_id, shift_id, is_default, is_active, created_at
            ) VALUES (91000, ?, ?, 0, 1, ?)
            """,
            [
                (site_id, shift_id, now)
                for site_id in (91200, 91201)
                for shift_id in (91500, 91510, 91511)
            ],
        )
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tenant_id, client_id, site_id, tier, created_at
            ) VALUES (91900, 'rcr4b.hr@test.local', 'RCR4B HR', 'hr_superadmin',
                      'hash', 1, 91000, 91100, 91200, 'enterprise', ?)
            """,
            (now,),
        )
        conn.execute(
            """
            INSERT OR REPLACE INTO tenant_settings (
                tenant_id, timezone, locale, attendance_policy_json,
                payroll_policy_json, api_policy_json, module_preferences_json,
                company_profile_required, company_profile_completed,
                company_profile_completed_at, created_at, updated_at
            ) VALUES (
                91000, 'Asia/Jakarta', 'id-ID', '{}', '{}', '{}', '{}',
                0, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def _create_transfer_rotation(actor):
    template_id = presensi._create_shift_rotation_template(
        tenant_id=91000,
        client_id=91100,
        site_id=None,
        name="RCR4B Transfer Night Off",
        code="RCR4B-TNO",
        cycle_length_days=3,
        default_work_mode_policy_id=1,
        effective_from=WORK_DATES[0],
        actor=actor,
    )
    presensi._set_shift_rotation_template_days(
        template_id,
        [91510, 91511, 91500],
        actor,
    )
    presensi._activate_shift_rotation_template(template_id, actor)
    old_crew = presensi._create_shift_crew(
        tenant_id=91000,
        client_id=91100,
        site_id=91200,
        template_id=template_id,
        name="RCR4B Crew Lama",
        code="RCR4B-OLD",
        phase_offset_days=0,
        effective_from=WORK_DATES[0],
        effective_to=WORK_DATES[1],
        actor=actor,
    )
    new_crew = presensi._create_shift_crew(
        tenant_id=91000,
        client_id=91100,
        site_id=91201,
        template_id=template_id,
        name="RCR4B Crew Baru",
        code="RCR4B-NEW",
        phase_offset_days=0,
        effective_from=WORK_DATES[2],
        actor=actor,
    )
    presensi._add_shift_crew_membership(
        crew_id=old_crew,
        employee_id=91300,
        assignment_id=91600,
        role="leader",
        effective_from=WORK_DATES[0],
        effective_to=WORK_DATES[1],
        actor=actor,
    )
    presensi._add_shift_crew_membership(
        crew_id=new_crew,
        employee_id=91300,
        assignment_id=91601,
        role="leader",
        effective_from=WORK_DATES[2],
        actor=actor,
    )
    return template_id, old_crew, new_crew


def _insert_event(conn, *, work_date, event_time, action):
    context = presensi._resolve_attendance_context_with_conn(
        conn,
        employee_id=91300,
        work_date=work_date,
    )
    event = presensi._attendance_event_contract_from_payload(
        {
            "action": action,
            "event_source": "device",
            "event_time": event_time,
            "work_date": work_date,
        },
        context=context,
    )
    presensi._insert_attendance_event_contract_with_conn(conn, event)
    return context, event


def _rcr4b_cycle(*_args, **_kwargs):
    return {
        "period": "2026-09",
        "period_start": WORK_DATES[0],
        "period_end": WORK_DATES[-1],
        "pay_date": WORK_DATES[-1],
        "payroll_schedule": "MONTHLY",
        "payroll_scheme": "FULL_MONTHLY_DEDUCTION",
        "policy_id": None,
        "policy": presensi.DEFAULT_ATTENDANCE_POLICY.copy(),
    }


def test_rcr4b_rotation_roster_flows_through_attendance_timesheet_and_payroll(
    r1b_db,
    monkeypatch,
):
    _apply_schema()
    _seed_transfer_foundation()
    actor = _hr_actor()
    template_id, old_crew, new_crew = _create_transfer_rotation(actor)
    preview = presensi._shift_rotation_create_dry_run(
        {
            "template_id": template_id,
            "crew_ids": [old_crew, new_crew],
            "date_from": WORK_DATES[0],
            "date_to": WORK_DATES[-1],
            "work_mode_policy_id": 1,
            "notes": "RCR4B downstream proof",
        },
        actor,
    )
    applied = presensi._shift_rotation_apply_batch(
        preview["batch_key"],
        preview["source_checksum"],
        actor,
    )
    assert applied["processed"] == 3

    conn = presensi._db_connect()
    try:
        rosters = [
            dict(row)
            for row in conn.execute(
                """
                SELECT roster_date, assignment_id, client_id, site_id, shift_id,
                       source, source_reference
                FROM employee_rosters
                WHERE employee_id = 91300 AND roster_date BETWEEN ? AND ?
                ORDER BY roster_date
                """,
                (WORK_DATES[0], WORK_DATES[-1]),
            ).fetchall()
        ]
        overnight_context, overnight_in = _insert_event(
            conn,
            work_date=WORK_DATES[0],
            event_time="2026-09-01 23:00:00",
            action="checkin",
        )
        _, overnight_out = _insert_event(
            conn,
            work_date=WORK_DATES[0],
            event_time="2026-09-02 07:00:00",
            action="checkout",
        )
        off_context = presensi._resolve_attendance_context_with_conn(
            conn,
            employee_id=91300,
            work_date=WORK_DATES[1],
        )
        transfer_context, _ = _insert_event(
            conn,
            work_date=WORK_DATES[2],
            event_time="2026-09-03 08:00:00",
            action="checkin",
        )
        _insert_event(
            conn,
            work_date=WORK_DATES[2],
            event_time="2026-09-03 17:00:00",
            action="checkout",
        )
        conn.commit()
    finally:
        conn.close()

    assert [
        (row["roster_date"], row["assignment_id"], row["site_id"], row["shift_id"])
        for row in rosters
    ] == [
        ("2026-09-01", 91600, 91200, 91510),
        ("2026-09-02", 91600, 91200, 91511),
        ("2026-09-03", 91601, 91201, 91500),
    ]
    assert all(row["source"] == "rotation_template" for row in rosters)
    assert all(row["source_reference"] == preview["batch_key"] for row in rosters)
    assert overnight_context["work_plan"]["source"] == "roster"
    assert overnight_context["work_plan"]["is_overnight"] is True
    assert overnight_in["work_date"] == overnight_out["work_date"] == WORK_DATES[0]
    assert off_context["work_plan"]["source"] == "roster"
    assert off_context["work_plan"]["is_off_day"] is True
    assert transfer_context["work_plan"]["assignment_id"] == 91601
    assert transfer_context["work_plan"]["site_id"] == 91201

    calculation = presensi._canonical_attendance_calculation_run(
        employee_id=91300,
        start_date=WORK_DATES[0],
        end_date=WORK_DATES[-1],
        final=True,
    )
    days = {row["work_date"]: row for row in calculation["days"]}
    assert calculation["ready_for_ds1"] is True
    assert days[WORK_DATES[0]]["is_overnight"] is True
    assert days[WORK_DATES[0]]["gross_work_minutes"] == 480
    assert days[WORK_DATES[1]]["status"] == "off_day"
    assert days[WORK_DATES[1]]["work_plan_snapshot"]["is_off_day"] is True
    assert days[WORK_DATES[2]]["assignment_id"] == 91601
    assert days[WORK_DATES[2]]["site_id"] == 91201

    timesheet = presensi._canonical_timesheet_generate(
        employee_id=91300,
        period_start=WORK_DATES[0],
        period_end=WORK_DATES[-1],
        actor=actor,
    )
    presensi._transition_timesheet(timesheet["id"], action="SUBMIT", actor=actor)
    approved_timesheet = presensi._transition_timesheet(
        timesheet["id"],
        action="APPROVE",
        actor=actor,
        note="RCR4B canonical roster verified.",
    )
    assert approved_timesheet["summary"]["off_days"] == 1
    assert approved_timesheet["summary"]["source_row_count"] == 3

    period = presensi._transition_overtime_period(
        timesheet["id"],
        action="LOCK",
        actor=actor,
        reason="RCR4B no overtime requests.",
    )
    assert period["status"] == "locked"
    monkeypatch.setattr(presensi, "_resolve_pay_cycle", _rcr4b_cycle)
    payroll_id = presensi._create_payroll_record(
        "r1b.alice@test.local",
        "2026-09",
        5_000_000,
        require_canonical=True,
        actor=actor,
    )
    payroll = presensi._get_payroll_by_id(payroll_id)
    assert payroll["official_calculation_source"] == "approved_timesheet_and_overtime"
    assert payroll["canonical_source_locked"] is True
    assert payroll["payroll_authority"]["timesheet_id"] == timesheet["id"]
    assert payroll["payroll_authority"]["approved_overtime_minutes"] == 0

    conn = presensi._db_connect()
    try:
        event_snapshots = [
            json.loads(row["context_snapshot_json"])
            for row in conn.execute(
                """
                SELECT context_snapshot_json FROM attendance_events
                WHERE employee_id = 91300 ORDER BY event_time
                """
            ).fetchall()
        ]
    finally:
        conn.close()
    assert event_snapshots[0]["work_plan"]["source"] == "roster"
    assert event_snapshots[-1]["work_plan"]["assignment_id"] == 91601


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_rcr4b_client_admin_browser_transfer_preview_apply_reload_persists(r1b_db):
    _apply_schema()
    _seed_transfer_foundation()
    presensi._create_user(
        name="RCR4B Client Admin",
        email="rcr4b.client.admin@test.local",
        role="client_admin",
        password="secret123",
        tenant_id=91000,
        client_id=91100,
        site_id=91200,
        tier="enterprise",
    )
    flask_app = _flask_app()
    port = _free_port()
    server = _ServerThread(flask_app, port)
    server.start()
    base_url = f"http://127.0.0.1:{port}"
    failures = []

    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(base_url=base_url, viewport={"width": 1440, "height": 1000})
            _login_browser_context(context, base_url, "rcr4b.client.admin@test.local")
            page = context.new_page()
            page.on("pageerror", lambda error: failures.append(f"pageerror: {error}"))
            page.on(
                "console",
                lambda message: failures.append(f"console: {message.text}")
                if message.type == "error" and "Failed to load resource" not in message.text
                else None,
            )
            page.on(
                "response",
                lambda response: failures.append(f"http {response.status}: {response.url}")
                if response.url.startswith(base_url) and response.status >= 500
                else None,
            )
            page.goto(
                f"{base_url}/dashboard/admin/rosters?roster_tab=rotation&rotation_view=templates",
                wait_until="networkidle",
            )
            assert page.locator("[data-rotation-ui]").is_visible()
            assert page.get_by_role("link", name="Rotasi & Regu").is_visible()
            assert page.get_by_role("link", name="Daftar Roster").count() == 0

            create = page.locator("[data-rotation-template-create]")
            create.locator('[name="name"]').fill("RCR4B Browser Transfer")
            create.locator('[name="code"]').fill("RCR4B-BROWSER")
            create.locator('[name="cycle_length_days"]').fill("3")
            create.locator('[name="effective_from"]').fill(WORK_DATES[0])
            create.locator('[name="client_id"]').select_option("91100")
            create.locator('[name="default_work_mode_policy_id"]').select_option("1")
            create.locator('button[type="submit"]').click()
            page.wait_for_load_state("networkidle")

            template = page.locator("[data-rotation-template]").filter(has_text="RCR4B Browser Transfer")
            day_selects = template.locator('[data-rotation-day-form] select[name="shift_ids"]')
            day_selects.nth(0).select_option("91510")
            day_selects.nth(1).select_option("91511")
            day_selects.nth(2).select_option("91500")
            template.locator('[data-rotation-day-form] button[type="submit"]').click()
            page.wait_for_load_state("networkidle")
            template = page.locator("[data-rotation-template]").filter(has_text="RCR4B Browser Transfer")
            page.once("dialog", lambda dialog: dialog.accept())
            template.locator('form[action$="/activate"] button').click()
            page.wait_for_load_state("networkidle")

            page.get_by_role("link", name="Crew & Membership").click()
            page.wait_for_load_state("networkidle")
            crew_form = page.locator("[data-rotation-crew-create]")
            for name, code, site_id, start, end in (
                ("Browser Crew Lama", "BROWSER-OLD", "91200", WORK_DATES[0], WORK_DATES[1]),
                ("Browser Crew Baru", "BROWSER-NEW", "91201", WORK_DATES[2], ""),
            ):
                crew_form.locator('[name="name"]').fill(name)
                crew_form.locator('[name="code"]').fill(code)
                crew_form.locator('[name="template_id"]').select_option(label="RCR4B Browser Transfer · v1")
                start_position = crew_form.get_by_label("Jadwal pada Tanggal Mulai")
                assert start_position.locator("option").first.text_content() == (
                    "Hari 1 · RCR4B Overnight · hari ke-1"
                )
                start_position.select_option(label="Hari 1 · RCR4B Overnight · hari ke-1")
                crew_form.locator('[name="client_id"]').select_option("91100")
                crew_form.locator('[name="site_id"]').select_option(site_id)
                crew_form.locator('[name="effective_from"]').fill(start)
                crew_form.locator('[name="effective_to"]').fill(end)
                crew_form.locator('button[type="submit"]').click()
                page.wait_for_load_state("networkidle")
                crew_form = page.locator("[data-rotation-crew-create]")

            membership = page.locator("[data-rotation-membership-create]")
            for crew_label, assignment, start, end in (
                ("Browser Crew Lama · R1B Client A / R1B Site A", "91600:91300", WORK_DATES[0], WORK_DATES[1]),
                ("Browser Crew Baru · R1B Client A / RCR4B Site Transfer", "91601:91300", WORK_DATES[2], ""),
            ):
                membership.locator('[name="crew_id"]').select_option(label=crew_label)
                membership.locator('[name="assignment_ref"]').select_option(assignment)
                membership.locator('[name="role"]').select_option("leader")
                membership.locator('[name="effective_from"]').fill(start)
                membership.locator('[name="effective_to"]').fill(end)
                membership.locator('button[type="submit"]').click()
                page.wait_for_load_state("networkidle")
                membership = page.locator("[data-rotation-membership-create]")

            page.get_by_role("link", name="Generate Roster").click()
            page.wait_for_load_state("networkidle")
            preview_form = page.locator("[data-rotation-preview-form]")
            preview_form.locator('[name="template_id"]').select_option(label="RCR4B Browser Transfer · v1")
            preview_form.locator('[name="date_from"]').fill(WORK_DATES[0])
            preview_form.locator('[name="date_to"]').fill(WORK_DATES[-1])
            preview_form.locator('[name="work_mode_policy_id"]').select_option("1")
            preview_form.get_by_text("Browser Crew Lama").click()
            preview_form.get_by_text("Browser Crew Baru").click()
            preview_form.locator('button[type="submit"]').click()
            page.wait_for_load_state("networkidle")

            preview_panel = page.locator("[data-rotation-preview]")
            assert preview_panel.is_visible()
            assert preview_panel.get_by_text("3", exact=True).first.is_visible()
            page.once("dialog", lambda dialog: dialog.accept())
            preview_panel.locator("[data-rotation-apply] button").click()
            page.wait_for_load_state("networkidle")
            assert page.get_by_text("Batch sudah diterapkan").is_visible()
            page.reload(wait_until="networkidle")
            assert page.get_by_text("Batch sudah diterapkan").is_visible()
            assert page.locator("[data-rotation-apply]").count() == 0
            assert failures == []
            context.close()
            browser.close()
    finally:
        server.stop()

    conn = presensi._db_connect()
    try:
        rows = [
            tuple(row)
            for row in conn.execute(
                """
                SELECT roster_date, assignment_id, site_id, shift_id, source
                FROM employee_rosters
                WHERE employee_id = 91300 AND roster_date BETWEEN ? AND ?
                ORDER BY roster_date
                """,
                (WORK_DATES[0], WORK_DATES[-1]),
            ).fetchall()
        ]
        batch = conn.execute(
            """
            SELECT status, request_json FROM shift_r1g_bulk_batches
            WHERE operation_type = 'rotation_generate' ORDER BY id DESC LIMIT 1
            """
        ).fetchone()
    finally:
        conn.close()
    assert rows == [
        ("2026-09-01", 91600, 91200, 91510, "rotation_template"),
        ("2026-09-02", 91600, 91200, 91511, "rotation_template"),
        ("2026-09-03", 91601, 91201, 91500, "rotation_template"),
    ]
    assert batch["status"] == "applied"
    assert json.loads(batch["request_json"])["client_scope_id"] == 91100
