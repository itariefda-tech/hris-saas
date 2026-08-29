from __future__ import annotations

import sqlite3

import pytest

import app as presensi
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
            INSERT INTO attendance_policies (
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
