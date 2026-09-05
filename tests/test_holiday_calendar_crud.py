import json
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
    assert "clientSelect.disabled = scope === 'TENANT';" in page_html
    assert "siteSelect.disabled = scope !== 'SITE' || !clientId;" in page_html
    assert "option.style.display = matches ? '' : 'none';" in page_html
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
