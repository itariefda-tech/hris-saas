from __future__ import annotations

import sqlite3

import pytest

import app as presensi
from services.account_provisioning import ensure_employee_account_phase_k_schema
from services.assignment_identity_migration import AssignmentIdentityMigration
from tests.test_attendance_payroll_playwright_e2e import _seed_canonical_browser_flow
from tests.test_outsource_enterprise_playwright_smoke import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    _login_browser_context,
    sync_playwright,
)
from tests.test_workforce_saas_phase2_3_baseline import (
    _session_user,
    workforce_saas_baseline_db,
)


def _seed_overview_tenant_boundary(db_path):
    tenant_a = presensi._provision_tenant_foundation(
        tenant_name="Overview Tenant A",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
    )["tenant_id"]
    tenant_b = presensi._provision_tenant_foundation(
        tenant_name="Overview Tenant B",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
    )["tenant_id"]
    admin_a_id = presensi._create_user(
        name="Overview Admin A",
        email="overview.admin.a@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=tenant_a,
        tier="enterprise",
    )
    admin_b_id = presensi._create_user(
        name="Overview Admin B",
        email="overview.admin.b@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=tenant_b,
        tier="enterprise",
    )
    employee_a_id = presensi._create_user(
        name="Own Employee Visible",
        email="overview.employee.a@test.local",
        role="employee",
        password="secret123",
        tenant_id=tenant_a,
    )
    employee_b_id = presensi._create_user(
        name="Foreign Employee Hidden",
        email="overview.employee.b@test.local",
        role="employee",
        password="secret123",
        tenant_id=tenant_b,
    )
    today = presensi._today_key()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.executemany(
            """
            INSERT INTO clients (
                tenant_id,name,address,office_email,office_phone,
                pic_name,pic_title,pic_phone,is_active,created_at
            ) VALUES (?,?, 'Jakarta', ?, '021', 'PIC', 'Ops', '0811', 1, CURRENT_TIMESTAMP)
            """,
            [
                (tenant_a, "Own Client Visible", "own.client@test.local"),
                (tenant_b, "Foreign Client Hidden", "foreign.client@test.local"),
            ],
        )
        own_client_id = int(
            conn.execute("SELECT id FROM clients WHERE name='Own Client Visible'").fetchone()["id"]
        )
        foreign_client_id = int(
            conn.execute("SELECT id FROM clients WHERE name='Foreign Client Hidden'").fetchone()["id"]
        )
        conn.executemany(
            """
            INSERT INTO sites (tenant_id,client_id,name,is_active,created_at)
            VALUES (?,?,?,1,CURRENT_TIMESTAMP)
            """,
            [
                (tenant_a, own_client_id, "Own Site Visible"),
                (tenant_b, foreign_client_id, "Foreign Site Hidden"),
            ],
        )
        own_site_id = int(
            conn.execute("SELECT id FROM sites WHERE name='Own Site Visible'").fetchone()["id"]
        )
        foreign_site_id = int(
            conn.execute("SELECT id FROM sites WHERE name='Foreign Site Hidden'").fetchone()["id"]
        )
        conn.execute(
            """
            UPDATE tenant_settings
            SET company_profile_required=0, company_profile_completed=1
            WHERE tenant_id IN (?,?)
            """,
            (tenant_a, tenant_b),
        )
        conn.executemany(
            """
            INSERT INTO attendance (
                tenant_id,employee_name,employee_email,date,time,action,method,created_at
            ) VALUES (?,?,?,?,?,'checkin','manual',CURRENT_TIMESTAMP)
            """,
            [
                (tenant_a, "Own Employee Visible", "overview.employee.a@test.local", today, "08:00"),
                (tenant_b, "Foreign Employee Hidden", "overview.employee.b@test.local", today, "08:00"),
            ],
        )
        conn.executemany(
            """
            INSERT INTO audit_logs (
                entity_type,entity_id,action,actor_email,actor_user_id,tenant_id,
                client_id,site_id,actor_role,summary,details_json,created_at
            ) VALUES ('assignment',?,'UPDATE',?,?,?,?,?,'hr_superadmin',?,'{}',CURRENT_TIMESTAMP)
            """,
            [
                (
                    91001,
                    "overview.admin.a@test.local",
                    admin_a_id,
                    tenant_a,
                    own_client_id,
                    own_site_id,
                    "Own Audit Visible",
                ),
                (
                    91002,
                    "overview.admin.b@test.local",
                    admin_b_id,
                    tenant_b,
                    foreign_client_id,
                    foreign_site_id,
                    "Foreign Audit Hidden",
                ),
            ],
        )
        conn.executemany(
            """
            INSERT INTO calendar_events (
                title,event_type,start_datetime,client_id,created_by,
                visibility,status,created_at,updated_at
            ) VALUES (?,'meeting',?,?,?,'admin','scheduled',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
            """,
            [
                ("Own Event Visible", f"{today} 09:00:00", own_client_id, admin_a_id),
                ("Foreign Event Hidden", f"{today} 10:00:00", foreign_client_id, admin_a_id),
            ],
        )
        conn.executemany(
            """
            INSERT INTO calendar_tasks (
                title,assigned_to,assigned_by,client_id,site_id,due_date,
                priority,status,created_at,updated_at
            ) VALUES (?,?,?,?,?,?,'medium','pending',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
            """,
            [
                (
                    "Own Task Visible",
                    employee_a_id,
                    admin_a_id,
                    own_client_id,
                    own_site_id,
                    today,
                ),
                (
                    "Foreign Task Hidden",
                    employee_a_id,
                    admin_a_id,
                    foreign_client_id,
                    foreign_site_id,
                    today,
                ),
            ],
        )
        conn.executemany(
            """
            INSERT INTO employee_schedules (
                employee_id,client_id,site_id,shift_name,schedule_date,
                start_time,end_time,status,created_by,created_at,updated_at
            ) VALUES (?,?,?,?,?,'09:00','17:00','scheduled',?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
            """,
            [
                (employee_a_id, own_client_id, own_site_id, "Own Shift", today, admin_a_id),
                (employee_a_id, foreign_client_id, foreign_site_id, "Foreign Shift", today, admin_b_id),
            ],
        )
        conn.execute(
            """
            INSERT INTO employee_capability_attendance_rules (
                tenant_id,scope_type,site_id,effective_from,created_at
            ) VALUES (?,'SITE',?,?,CURRENT_TIMESTAMP)
            """,
            (tenant_b, own_site_id, today),
        )
        conn.commit()
    finally:
        conn.close()
    presensi._set_owner_console_addons([presensi.ADDON_CALENDAR], tenant_a)
    return {
        "tenant_a": tenant_a,
        "tenant_b": tenant_b,
        "admin_a_id": admin_a_id,
        "own_site_id": own_site_id,
        "today": today,
    }


def test_admin_overview_is_tenant_scoped_across_operational_sources(
    workforce_saas_baseline_db,
):
    data = _seed_overview_tenant_boundary(workforce_saas_baseline_db)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=data["admin_a_id"],
            email="overview.admin.a@test.local",
            role="hr_superadmin",
            tenant_id=data["tenant_a"],
        )
        response = client.get("/dashboard/admin/")
        widgets = client.get("/api/admin/calendar/dashboard/widgets")

    assert response.status_code == 200
    assert widgets.status_code == 200
    html = response.get_data(as_text=True)
    assert "Own Client Visible" in html
    assert "Own Site Visible" in html
    assert "Own Audit Visible" in html
    assert "Own Event Visible" in html
    assert "Foreign Client Hidden" not in html
    assert "Foreign Site Hidden" not in html
    assert "Foreign Employee Hidden" not in html
    assert "Foreign Audit Hidden" not in html
    assert "Foreign Event Hidden" not in html
    widget_payload = widgets.get_json()
    assert widget_payload["schedule_summary"]["total_scheduled"] == 1
    assert widget_payload["tasks_summary"]["pending"] == 1
    assert [row["title"] for row in widget_payload["upcoming_events"]] == [
        "Own Event Visible"
    ]

    assert presensi._attendance_today_count(
        data["today"], tenant_id=data["tenant_a"]
    ) == 1
    assert {
        row["summary"]
        for row in presensi._fetch_audit_logs(10, tenant_id=data["tenant_a"])
    } == {"Own Audit Visible"}
    assert [
        row["title"]
        for row in presensi._calendar_upcoming_events(
            days_ahead=7, tenant_id=data["tenant_a"]
        )
    ] == ["Own Event Visible"]
    assert presensi._calendar_today_schedule_summary(
        tenant_id=data["tenant_a"]
    )["total_scheduled"] == 1
    assert presensi._calendar_today_tasks_summary(
        tenant_id=data["tenant_a"]
    )["pending"] == 1
    scoped_site_policy_ids, _ = presensi._active_policy_sets(
        data["today"],
        tenant_id=data["tenant_a"],
    )
    assert data["own_site_id"] not in scoped_site_policy_ids


def test_calendar_overview_helpers_can_enforce_client_scope(
    workforce_saas_baseline_db,
):
    data = _seed_overview_tenant_boundary(workforce_saas_baseline_db)
    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        own_client = conn.execute(
            "SELECT id FROM clients WHERE name='Own Client Visible'"
        ).fetchone()
        own_site = conn.execute(
            "SELECT id FROM sites WHERE name='Own Site Visible'"
        ).fetchone()
        assert own_client is not None
        assert own_site is not None
        own_client_id = int(own_client["id"])
        own_site_id = int(own_site["id"])
        sibling_client_id = int(
            conn.execute(
                """
                INSERT INTO clients (
                    tenant_id,name,address,office_email,office_phone,
                    pic_name,pic_title,pic_phone,is_active,created_at
                ) VALUES (
                    ?,'Sibling Client Hidden','Jakarta','sibling.client@test.local',
                    '021','PIC','Ops','0812',1,CURRENT_TIMESTAMP
                )
                """,
                (data["tenant_a"],),
            ).lastrowid
        )
        sibling_site_id = int(
            conn.execute(
                """
                INSERT INTO sites (tenant_id,client_id,name,is_active,created_at)
                VALUES (? ,?,'Sibling Site Hidden',1,CURRENT_TIMESTAMP)
                """,
                (data["tenant_a"], sibling_client_id),
            ).lastrowid
        )
        sibling_employee_id = int(
            conn.execute(
                """
                INSERT INTO users (
                    email,name,role,password_hash,is_active,tier,tenant_id,
                    client_id,site_id,created_at
                ) VALUES (
                    'overview.sibling.employee@test.local','Sibling Employee Hidden',
                    'employee','hash',1,'basic',?,?,?,CURRENT_TIMESTAMP
                )
                """,
                (data["tenant_a"], sibling_client_id, sibling_site_id),
            ).lastrowid
        )
        conn.execute(
            """
            INSERT INTO calendar_events (
                title,event_type,start_datetime,client_id,created_by,
                visibility,status,created_at,updated_at
            ) VALUES (
                'Sibling Event Hidden','meeting',?,?,?,'admin','scheduled',
                CURRENT_TIMESTAMP,CURRENT_TIMESTAMP
            )
            """,
            (
                f"{data['today']} 11:00:00",
                sibling_client_id,
                data["admin_a_id"],
            ),
        )
        conn.execute(
            """
            INSERT INTO employee_schedules (
                employee_id,client_id,site_id,shift_name,schedule_date,
                start_time,end_time,status,created_by,created_at,updated_at
            ) VALUES (
                ?,?,?,'Sibling Shift Hidden',?,'09:00','17:00','scheduled',
                ?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP
            )
            """,
            (
                sibling_employee_id,
                sibling_client_id,
                sibling_site_id,
                data["today"],
                data["admin_a_id"],
            ),
        )
        conn.commit()
    finally:
        conn.close()

    assert presensi._calendar_today_schedule_summary(
        tenant_id=data["tenant_a"],
        client_id=own_client_id,
    )["total_scheduled"] == 1
    assert [
        row["title"]
        for row in presensi._calendar_upcoming_events(
            days_ahead=7,
            tenant_id=data["tenant_a"],
            client_id=own_client_id,
        )
    ] == [
        "Own Event Visible"
    ]


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_admin_overview_browser_mobile_hides_foreign_tenant_data(
    workforce_saas_baseline_db,
):
    data = _seed_overview_tenant_boundary(workforce_saas_baseline_db)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    port = _free_port()
    server = _ServerThread(flask_app, port)
    server.start()
    base_url = f"http://127.0.0.1:{port}"

    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(
                base_url=base_url,
                viewport={"width": 390, "height": 844},
            )
            _login_browser_context(
                context,
                base_url,
                "overview.admin.a@test.local",
            )
            page = context.new_page()
            page_errors: list[str] = []
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            page.goto(f"{base_url}/dashboard/admin/", wait_until="networkidle")
            body = page.locator("body").inner_text()

            assert "Own Client Visible" in body
            assert "Own Site Visible" in body
            assert "Own Audit Visible" in body
            assert "Own Event Visible" in body
            assert "Foreign Client Hidden" not in body
            assert "Foreign Site Hidden" not in body
            assert "Foreign Employee Hidden" not in body
            assert "Foreign Audit Hidden" not in body
            assert "Foreign Event Hidden" not in body
            assert page_errors == []
            assert page.evaluate(
                "() => document.documentElement.scrollWidth <= document.documentElement.clientWidth"
            )
            browser.close()
    finally:
        server.stop()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_two_session_admin_assignment_and_employee_attendance_refresh_cross_dashboard(
    tmp_path,
    monkeypatch,
):
    """Prove both dashboard directions with independent authenticated sessions."""
    seeded = _seed_canonical_browser_flow(tmp_path, monkeypatch)
    monkeypatch.setattr(
        presensi,
        "_assisted_account_onboarding_state",
        lambda _user_id: None,
    )
    conn = presensi._db_connect()
    try:
        ensure_employee_account_phase_k_schema(conn)
        conn.commit()
        AssignmentIdentityMigration(conn).apply()
        target_position_id = int(
            conn.execute(
                """
                INSERT INTO positions (
                    tenant_id, name, position_code, status, is_active, created_at
                ) VALUES (
                    50100, 'Cross-dashboard Supervisor', 'CROSS-SUP', 'ACTIVE', 1,
                    CURRENT_TIMESTAMP
                )
                """
            ).lastrowid
        )
        conn.execute(
            """
            UPDATE assignments
            SET employee_user_id=NULL, job_title='Initial Cross-dashboard Role'
            WHERE id=50700
            """
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    port = _free_port()
    server = _ServerThread(flask_app, port)
    server.start()
    base_url = f"http://127.0.0.1:{port}"
    page_errors: list[str] = []

    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            admin_context = browser.new_context(
                base_url=base_url,
                viewport={"width": 1440, "height": 1000},
            )
            employee_context = browser.new_context(
                base_url=base_url,
                viewport={"width": 1280, "height": 900},
                geolocation={"latitude": -6.2, "longitude": 106.816666},
                permissions=["geolocation"],
            )
            _login_browser_context(admin_context, base_url, seeded["admin_email"])
            _login_browser_context(employee_context, base_url, seeded["employee_email"])
            # Install the canonical account link after the fixture's legacy login.
            # The operational pages below must resolve through provisioning because
            # the Phase C Assignment no longer carries employee_user_id.
            conn = presensi._db_connect()
            try:
                conn.execute(
                    """
                    INSERT INTO employee_account_provisionings (
                        tenant_id,employee_id,user_id,status,credential_version,
                        credential_issued_at,credential_expires_at,created_by_user_id,
                        updated_by_user_id,created_at,updated_at
                    ) VALUES (
                        50100,50500,50400,'READY',1,CURRENT_TIMESTAMP,
                        '2099-01-01T00:00:00+00:00',50400,50400,
                        CURRENT_TIMESTAMP,CURRENT_TIMESTAMP
                    )
                    """
                )
                conn.commit()
            finally:
                conn.close()
            admin_page = admin_context.new_page()
            employee_page = employee_context.new_page()
            revision_response = '{"ok":true,"revision":"0"}'
            admin_page.route(
                "**/api/app/settings-revision",
                lambda route: route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=revision_response,
                ),
            )
            employee_page.route(
                "**/api/app/settings-revision",
                lambda route: route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=revision_response,
                ),
            )
            deferred_partial_response = (
                '{"ok":true,"data":{"html":"<main id=\\"v2-page-main\\">'
                '<section>Deferred optional panel</section></main>","v2_page":{}}}'
            )
            employee_page.route(
                "**/api/employee/dashboard-v2/partial/**",
                lambda route: route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=deferred_partial_response,
                ),
            )
            admin_page.on(
                "pageerror",
                lambda error: page_errors.append(f"admin:{admin_page.url}: {error}"),
            )
            employee_page.on(
                "pageerror",
                lambda error: page_errors.append(f"employee:{employee_page.url}: {error}"),
            )

            employee_page.goto(
                f"{base_url}/dashboard/pegawai-enterprise",
                wait_until="domcontentloaded",
            )
            employee_page.locator("[data-v2-job-title]").wait_for()
            assert employee_page.locator("[data-v2-job-title]").inner_text() == (
                "Initial Cross-dashboard Role"
            )

            admin_page.goto(
                f"{base_url}/dashboard/admin/assignments?tab=list&scope=client&client_id=50200",
                wait_until="domcontentloaded",
            )
            assignment_row = admin_page.locator('[data-assignment-row="50700"]')
            assignment_row.wait_for()
            assignment_row.locator("details.dropdown > summary").click()
            assignment_row.locator('[data-modal-open="assignment-edit-50700"]').click()
            edit_modal = admin_page.locator("#assignment-edit-50700")
            edit_modal.locator('[name="position_id"]').select_option(str(target_position_id))
            with admin_page.expect_response(
                lambda response: response.url.endswith("/assignments/50700/update")
                and response.request.method == "POST"
            ) as assignment_response:
                edit_modal.locator('button[type="submit"]').click()
            assert assignment_response.value.status == 302
            admin_page.wait_for_load_state("domcontentloaded")
            assert "Cross-dashboard Supervisor" in admin_page.locator(
                '[data-assignment-row="50700"]'
            ).inner_text()

            employee_cdp = employee_context.new_cdp_session(employee_page)
            employee_cdp.send("Network.enable")
            employee_cdp.send(
                "Network.setCacheDisabled",
                {"cacheDisabled": True},
            )
            employee_page.reload(wait_until="domcontentloaded")
            employee_page.locator("[data-v2-job-title]").wait_for()
            assert employee_page.locator("[data-v2-job-title]").inner_text() == (
                "Cross-dashboard Supervisor"
            )

            admin_page.goto(f"{base_url}/dashboard/admin/", wait_until="domcontentloaded")
            present_card = admin_page.locator(".kpi-card").filter(has_text="Pegawai hadir")
            present_card.wait_for()
            assert present_card.locator(".kpi-card__value").inner_text() == "0"

            employee_page.goto(
                f"{base_url}/dashboard/pegawai-enterprise/attendance",
                wait_until="domcontentloaded",
            )
            assert employee_page.locator("[data-v2-att-method]").get_attribute("value") == "gps"
            employee_page.locator("[data-v2-capture-gps]").click()
            employee_page.locator("[data-v2-coordinate-line]").filter(has_text="/").wait_for()
            with employee_page.expect_response(
                lambda response: response.url.endswith("/api/attendance/checkin")
                and response.request.method == "POST"
            ) as checkin_response:
                employee_page.locator('[data-v2-attendance-action="checkin"]').click()
            assert checkin_response.value.status == 200
            employee_page.locator("[data-v2-attendance-status-line]").filter(
                has_text="Presensi tercatat"
            ).wait_for()

            admin_cdp = admin_context.new_cdp_session(admin_page)
            admin_cdp.send("Network.enable")
            admin_cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})
            admin_page.reload(wait_until="domcontentloaded")
            present_card = admin_page.locator(".kpi-card").filter(has_text="Pegawai hadir")
            present_card.wait_for()
            assert present_card.locator(".kpi-card__value").inner_text() == "1"

            conn = presensi._db_connect()
            try:
                attendance = conn.execute(
                    """
                    SELECT tenant_id,employee_id,assignment_id,action
                    FROM attendance
                    WHERE employee_id=? AND date=? AND action='checkin'
                    """,
                    (seeded["employee_id"], seeded["work_date"]),
                ).fetchone()
            finally:
                conn.close()
            assert attendance is not None
            assert int(attendance["tenant_id"]) == 50100
            assert int(attendance["employee_id"]) == seeded["employee_id"]
            assert int(attendance["assignment_id"]) == 50700
            assert attendance["action"] == "checkin"
            assert page_errors == []

            employee_context.close()
            admin_context.close()
            browser.close()
    finally:
        server.stop()
