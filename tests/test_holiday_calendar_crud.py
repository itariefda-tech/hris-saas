import json
from datetime import date, timedelta
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from tests.test_attendance_calculation_stage5 import (
    _seed_stage5_attendance_events,
    _seed_stage5_base,
)


def _holiday_actor() -> presensi.User:
    return presensi.User(
        id=59910,
        email="holiday.admin@test.local",
        role="hr_superadmin",
        name="Holiday Admin",
        tier="enterprise",
        tenant_id=50100,
    )


def _prepare_holiday_db(tmp_path, monkeypatch) -> presensi.User:
    db_path = tmp_path / "holiday_calendar.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    actor = _holiday_actor()
    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        _seed_stage5_attendance_events(conn)
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tenant_id, tier, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                actor.id,
                actor.email,
                actor.name,
                actor.role,
                "hash",
                1,
                actor.tenant_id,
                actor.tier,
                presensi._now_ts(),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return actor


def test_holiday_calendar_page_and_api_crud(tmp_path, monkeypatch):
    actor = _prepare_holiday_db(tmp_path, monkeypatch)
    monkeypatch.setattr(presensi, "_current_user", lambda: actor)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    headers = {"X-CSRF-Token": "csrf-test"}
    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {"id": actor.id, "role": actor.role, "email": actor.email}
            session["csrf_token"] = "csrf-test"

        page_response = client.get("/dashboard/admin/policies?tab=shift&shift_tab=holiday-calendar")
        legacy_response = client.get("/dashboard/admin/holidays")
        create_response = client.post(
            "/api/holidays",
            json={
                "name": "Company Foundation Day",
                "holiday_date": "2026-07-18",
                "holiday_type": "company",
                "pay_status": "paid",
                "status": "active",
                "client_id": 50200,
                "site_id": 50300,
                "recurrence_type": "yearly",
                "effective_from": "2026-01-01",
            },
            headers=headers,
        )
        created = create_response.get_json()["data"]
        list_response = client.get("/api/holidays")
        update_response = client.put(
            f"/api/holidays/{created['id']}",
            json={**created, "name": "Updated Foundation Day", "pay_status": "premium"},
            headers=headers,
        )
        archive_response = client.post(f"/api/holidays/{created['id']}/archive", json={}, headers=headers)
        archived = archive_response.get_json()["data"]

    assert page_response.status_code == 200
    assert legacy_response.status_code == 302
    assert legacy_response.headers["Location"].endswith("/dashboard/admin/policies?tab=shift&shift_tab=holiday-calendar")
    page_html = page_response.get_data(as_text=True)
    assert "Schedule Rules" in page_html
    assert "Holiday Calendar" in page_html
    assert 'data-holiday-form' in page_html
    assert 'class="form-grid holiday-calendar-form"' in page_html
    assert 'class="policy-scope-header holiday-scope-header"' in page_html
    assert 'data-holiday-scope-radio' in page_html
    assert 'id="holidayScope" name="scope_type"' in page_html
    assert "siteSelect.disabled = scope !== 'SITE';" in page_html
    assert 'data-holiday-root class="holiday-calendar-workspace"' in page_html
    assert 'class="card-header-actions holiday-list-header"' in page_html
    assert 'class="input holiday-status-filter"' in page_html
    assert 'data-holiday-refresh' not in page_html
    assert 'class="muted small holiday-form-status" data-holiday-status' in page_html
    assert page_html.index('data-holiday-submit') < page_html.index('data-holiday-status')
    assert "querySelector('[data-holiday-refresh]')" not in page_html
    assert '> Semua</label>' in page_html
    assert '<option value="TENANT" selected>Semua</option>' in page_html
    assert page_html.index('id="holidayClient"') < page_html.index('id="holidaySite"') < page_html.index('id="holidayDate"') < page_html.index('id="holidayPayStatus"')
    assert "Tenant/global scope" not in page_html
    assert 'shift_tab=holiday-calendar' in page_html
    assert create_response.status_code == 201
    assert created["scope"] == "site"
    assert created["recurrence_type"] == "yearly"
    assert "roster_sync" in created
    assert list_response.status_code == 200
    assert list_response.get_json()["total"] == 1
    assert update_response.status_code == 200
    assert update_response.get_json()["data"]["pay_status"] == "premium"
    assert archive_response.status_code == 200
    assert archived["status"] == "archived"

    styles = (Path(__file__).resolve().parents[1] / "static" / "css" / "dashboard.css").read_text(encoding="utf-8")
    assert ".holiday-calendar-form{\n  grid-template-columns:repeat(4, minmax(0, 1fr));\n}" in styles
    assert ".holiday-scope-header{\n  grid-column:1 / -1;\n  grid-template-columns:minmax(0, 3fr) minmax(220px, 1fr);" in styles
    assert ".holiday-calendar-workspace{\n  display:grid;\n  gap:16px;\n}" in styles


def test_recurring_holiday_is_used_by_attendance_processing(tmp_path, monkeypatch):
    actor = _prepare_holiday_db(tmp_path, monkeypatch)
    presensi._create_holiday(
        {
            "name": "Recurring Site Holiday",
            "holiday_date": "2025-07-18",
            "holiday_type": "site",
            "pay_status": "paid",
            "status": "active",
            "site_id": 50300,
            "recurrence_type": "yearly",
            "effective_from": "2025-01-01",
        },
        actor,
    )

    result = presensi._canonical_attendance_calculation_run(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-18",
        final=False,
    )

    assert result["ready_for_stage5"] is True
    assert result["days"][0]["status"] == "holiday"
    assert result["days"][0]["precedence_source"] == "holidays"
    assert result["days"][0]["holiday_context"]["name"] == "Recurring Site Holiday"


def test_holiday_materializes_off_rosters_and_restores_unlocked_changes(tmp_path, monkeypatch):
    actor = _prepare_holiday_db(tmp_path, monkeypatch)
    first_day = (date.today() + timedelta(days=2)).isoformat()
    second_day = (date.today() + timedelta(days=3)).isoformat()
    third_day = (date.today() + timedelta(days=4)).isoformat()
    conn = presensi._db_connect()
    try:
        policy = conn.execute(
            "SELECT * FROM employee_rosters WHERE employee_id = 50500 LIMIT 1"
        ).fetchone()
        for day, locked in ((first_day, None), (third_day, presensi._now_ts())):
            conn.execute(
                """INSERT INTO employee_rosters (
                     tenant_id, employee_id, employee_user_id, assignment_id, client_id, site_id,
                     roster_date, shift_id, work_mode_policy_id, work_mode_policy_version_id,
                     work_mode, work_mode_policy_snapshot, work_mode_resolution_provenance,
                     status, source, locked_at, created_at, updated_at
                   ) VALUES (50100,50500,50400,50700,50200,50300,?,?,?,?,?,?,?,
                             'scheduled','manual',?,?,?)""",
                (day, 50600, policy["work_mode_policy_id"], policy["work_mode_policy_version_id"],
                 policy["work_mode"], policy["work_mode_policy_snapshot"],
                 policy["work_mode_resolution_provenance"], locked, presensi._now_ts(), presensi._now_ts()),
            )
        conn.commit()
    finally:
        conn.close()

    def holiday(day):
        return {"name": "Libur Project", "holiday_date": day, "holiday_type": "site",
                "pay_status": "paid", "status": "active", "site_id": 50300}

    changed = presensi._create_holiday(holiday(first_day), actor)
    assert changed["roster_sync"]["changed"] == 1
    roster = presensi._list_employee_rosters(tenant_id=50100, site_id=50300,
                                            date_from=first_day, date_to=first_day)[0]
    assert roster["is_off_day"] == 1
    assert roster["source"] == "manual"
    assert presensi._resolve_employee_work_plan(50400, first_day)["is_off_day"] is True

    inactive = presensi._update_holiday(changed["id"], {"status": "inactive"}, actor)
    assert inactive["roster_sync"]["restored"] == 1
    restored = presensi._list_employee_rosters(tenant_id=50100, site_id=50300,
                                              date_from=first_day, date_to=first_day)[0]
    assert restored["shift_id"] == 50600
    moved_day = (date.today() + timedelta(days=8)).isoformat()
    moved = presensi._update_holiday(
        changed["id"], {"status": "active", "holiday_date": moved_day,
                        "effective_from": moved_day}, actor,
    )
    assert moved["roster_sync"]["created"] == 1
    assert presensi._list_employee_rosters(tenant_id=50100, site_id=50300,
                                          date_from=moved_day, date_to=moved_day)[0]["is_off_day"] == 1
    assert presensi._archive_holiday(changed["id"], actor)["roster_sync"]["removed"] == 1

    created = presensi._create_holiday(holiday(second_day), actor)
    assert created["roster_sync"]["created"] == 1
    new_roster = presensi._list_employee_rosters(tenant_id=50100, site_id=50300,
                                                date_from=second_day, date_to=second_day)[0]
    assert new_roster["source"] == "holiday_calendar"
    assert new_roster["is_off_day"] == 1
    monkeypatch.setattr(presensi, "_current_user", lambda: actor)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_a, **_k: None)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {"id": actor.id, "role": actor.role, "email": actor.email}
        html = client.get(
            f"/dashboard/admin/rosters?roster_tab=daily&month={second_day[:7]}&site_id=50300"
        ).get_data(as_text=True)
    assert 'data-roster-column="source">Holiday Calendar</td>' in html
    assert f'data-roster-column="shift_code_time">HOLIDAY_50300 | OFF</td>' in html
    assert "Libur: Libur Project" in html
    archived = presensi._archive_holiday(created["id"], actor)
    assert archived["roster_sync"]["removed"] == 1
    assert presensi._list_employee_rosters(tenant_id=50100, site_id=50300,
                                          date_from=second_day, date_to=second_day) == []

    locked_holiday = presensi._create_holiday(holiday(third_day), actor)
    assert locked_holiday["roster_sync"]["locked"] == 1
    locked_roster = presensi._list_employee_rosters(tenant_id=50100, site_id=50300,
                                                   date_from=third_day, date_to=third_day)[0]
    assert locked_roster["shift_id"] == 50600
    past_day = (date.today() - timedelta(days=1)).isoformat()
    past_holiday = presensi._create_holiday(holiday(past_day), actor)
    assert past_holiday["roster_sync"]["historical"] == 1
    assert presensi._list_employee_rosters(tenant_id=50100, site_id=50300,
                                          date_from=past_day, date_to=past_day) == []


def test_overlapping_holidays_keep_off_roster_until_last_rule_is_archived(tmp_path, monkeypatch):
    actor = _prepare_holiday_db(tmp_path, monkeypatch)
    day = (date.today() + timedelta(days=5)).isoformat()
    payload = {"holiday_date": day, "holiday_type": "site", "pay_status": "paid",
               "status": "active", "site_id": 50300}
    first = presensi._create_holiday({**payload, "name": "Libur Pertama"}, actor)
    second = presensi._create_holiday({**payload, "name": "Libur Kedua"}, actor)
    assert first["roster_sync"]["created"] == 1
    assert second["roster_sync"]["already_off"] == 1
    archived_first = presensi._archive_holiday(first["id"], actor)
    assert archived_first["roster_sync"]["transferred"] == 1
    assert presensi._list_employee_rosters(tenant_id=50100, site_id=50300,
                                          date_from=day, date_to=day)[0]["is_off_day"] == 1
    archived_second = presensi._archive_holiday(second["id"], actor)
    assert archived_second["roster_sync"]["removed"] == 1
    assert presensi._list_employee_rosters(tenant_id=50100, site_id=50300,
                                          date_from=day, date_to=day) == []


def test_holiday_roster_sync_respects_project_scope(tmp_path, monkeypatch):
    actor = _prepare_holiday_db(tmp_path, monkeypatch)
    day = (date.today() + timedelta(days=6)).isoformat()
    conn = presensi._db_connect()
    try:
        now = presensi._now_ts()
        conn.execute(
            "INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at) VALUES (50301,50100,50200,'Other Site','Asia/Jakarta',1,?)",
            (now,),
        )
        conn.execute(
            """INSERT INTO users (id,email,name,role,password_hash,is_active,tenant_id,client_id,site_id,created_at)
               VALUES (50401,'other@test.local','Other Worker','employee','hash',1,50100,50200,50301,?)""",
            (now,),
        )
        conn.execute(
            """INSERT INTO employees (id,tenant_id,nik,name,email,no_hp,address,gender,
                   status_nikah,is_active,client_id,site_id,created_at)
               VALUES (50501,50100,'NIK-OTHER','Other Worker','other@test.local','0801',
                       'Address','M','single',1,50200,50301,?)""",
            (now,),
        )
        conn.execute(
            """INSERT INTO assignments (id,tenant_id,employee_user_id,employee_id,client_id,
                   site_id,branch_id,shift_id,start_date,status,created_at)
               VALUES (50701,50100,50401,50501,50200,50301,50301,50600,'2026-07-01','ACTIVE',?)""",
            (now,),
        )
        conn.commit()
    finally:
        conn.close()
    site_holiday = presensi._create_holiday(
        {"name": "Project Only", "holiday_date": day, "holiday_type": "site",
         "pay_status": "paid", "status": "active", "site_id": 50300}, actor,
    )
    assert site_holiday["roster_sync"]["created"] == 1
    assert presensi._list_employee_rosters(tenant_id=50100, site_id=50301,
                                          date_from=day, date_to=day) == []


def test_published_holiday_roster_is_preserved_when_rule_is_archived(tmp_path, monkeypatch):
    actor = _prepare_holiday_db(tmp_path, monkeypatch)
    day = (date.today() + timedelta(days=7)).isoformat()
    holiday = presensi._create_holiday(
        {"name": "Libur Final", "holiday_date": day, "holiday_type": "site",
         "pay_status": "paid", "status": "active", "site_id": 50300}, actor,
    )
    assert holiday["roster_sync"]["created"] == 1
    publication = presensi._publish_employee_rosters(
        tenant_id=50100, site_id=50300, employee_user_id=50400,
        date_from=day, date_to=day, actor=actor,
    )
    assert publication["offday_count"] == 1
    archived = presensi._archive_holiday(holiday["id"], actor)
    assert archived["roster_sync"]["retained"] == 1
    roster = presensi._list_employee_rosters(tenant_id=50100, site_id=50300,
                                            date_from=day, date_to=day)[0]
    assert roster["is_off_day"] == 1
    assert roster["locked_at"] is not None


def test_manual_roster_edit_is_preserved_even_with_same_timestamp(tmp_path, monkeypatch):
    actor = _prepare_holiday_db(tmp_path, monkeypatch)
    day = (date.today() + timedelta(days=8)).isoformat()
    holiday = presensi._create_holiday(
        {"name": "Libur Edit", "holiday_date": day, "holiday_type": "site",
         "pay_status": "paid", "status": "active", "site_id": 50300}, actor,
    )
    roster = presensi._list_employee_rosters(tenant_id=50100, site_id=50300,
                                            date_from=day, date_to=day)[0]
    conn = presensi._db_connect()
    try:
        conn.execute("UPDATE employee_rosters SET notes = 'Operator reviewed' WHERE id = ?", (roster["id"],))
        conn.commit()
    finally:
        conn.close()
    archived = presensi._archive_holiday(holiday["id"], actor)
    assert archived["roster_sync"]["retained"] == 1
    remaining = presensi._list_employee_rosters(tenant_id=50100, site_id=50300,
                                                date_from=day, date_to=day)[0]
    assert remaining["notes"] == "Operator reviewed"
