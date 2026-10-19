"""Continuation uses canonical rotation batches on disposable SQLite fixtures."""
from urllib.parse import parse_qs, urlparse

import pytest

import app as presensi
from tests.test_shift_employee_canonical_r1b import r1b_db
from tests.test_shift_rotation_preview_rcr2 import _actor_a, _actor_b, _apply_schema
from tests.test_shift_rotation_routes_rcr3a import _enable_http_actor, _login
from tests.test_shift_rotation_ui_rcr3b import _flask_app
from tests.roster_browser_transport import buffer_roster_documents
from tests.test_outsource_enterprise_playwright_smoke import (
    sync_playwright, _ServerThread, _free_port, _launch_chromium, _login_browser_context,
)


def _setup():
    _apply_schema()
    actor = _actor_a()
    template = presensi._create_shift_rotation_template(
        tenant_id=91000, client_id=91100, site_id=91200, name="Pola 2-2-2",
        code="CONTINUE", cycle_length_days=6, default_work_mode_policy_id=1,
        effective_from="2026-09-16", actor=actor,
    )
    presensi._set_shift_rotation_template_days(template, [91500,91500,91501,91501,90500,90500], actor)
    presensi._activate_shift_rotation_template(template, actor)
    crew = presensi._create_shift_crew(
        tenant_id=91000, client_id=91100, site_id=91200, template_id=template,
        name="Regu Lanjutan", code="CONTINUE-A", phase_offset_days=1,
        effective_from="2026-09-16", actor=actor,
    )
    presensi._add_shift_crew_membership(
        crew_id=crew, employee_id=91300, assignment_id=91600, role="leader",
        effective_from="2026-09-16", effective_to=None, actor=actor,
    )
    with presensi._db_connect() as conn:
        conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=91200")
    return dict(template_id=template, crew_ids=[crew], site_id=91200, continuation="1",
                date_from="2026-10-16", date_to="2026-11-15")


def _rows():
    with presensi._db_connect() as conn:
        return [dict(row) for row in conn.execute("SELECT * FROM employee_rosters ORDER BY roster_date")]


def test_continuation_keeps_phase_across_periods_and_replay(r1b_db):
    payload = _setup()
    prior = presensi._shift_rotation_create_dry_run(
        dict(payload, date_from="2026-09-16", date_to="2026-10-15"), _actor_a())
    presensi._shift_rotation_apply_batch(prior["batch_key"], prior["source_checksum"], _actor_a())
    before = _rows()
    preview = presensi._shift_rotation_create_dry_run(payload, _actor_a())
    assert _rows() == before  # Preview only persists evidence, never roster.
    assert preview["summary"]["would_create"] == 31
    assert preview["rows"][0]["cycle_index"] == 1
    assert preview["rows"][0]["shift_id"] == before[-1]["shift_id"] == 91500
    assert "hari ke-1" in preview["continuation"][0]["previous_position"]
    assert "hari ke-2" in preview["continuation"][0]["next_position"]
    assert preview["rows"][1]["shift_id"] == 91501
    result = presensi._shift_rotation_apply_batch(preview["batch_key"], preview["source_checksum"], _actor_a())
    assert result["processed"] == 31
    assert _rows()[:30] == before
    assert len(_rows()) == 61
    replay = presensi._shift_rotation_apply_batch(preview["batch_key"], preview["source_checksum"], _actor_a())
    assert replay["idempotent_replay"] and len(_rows()) == 61


def test_existing_and_locked_rows_are_preserved_and_stale_preview_rejected(r1b_db):
    payload = _setup()
    first = presensi._shift_rotation_create_dry_run(payload, _actor_a())
    presensi._shift_rotation_apply_batch(first["batch_key"], first["source_checksum"], _actor_a())
    with presensi._db_connect() as conn:
        conn.execute("UPDATE employee_rosters SET shift_id=91501 WHERE roster_date='2026-10-16'")
        conn.execute("UPDATE employee_rosters SET shift_id=91500, locked_at='2026-10-19' WHERE roster_date='2026-10-17'")
    before = _rows()
    preview = presensi._shift_rotation_create_dry_run(payload, _actor_a())
    assert preview["summary"]["existing_preserved"] == 1
    assert preview["summary"]["locked_preserved"] == 1
    assert presensi._shift_rotation_apply_batch(preview["batch_key"], preview["source_checksum"], _actor_a())["processed"] == 0
    assert _rows() == before
    stale = presensi._shift_rotation_create_dry_run(dict(payload, date_from="2026-11-16", date_to="2026-11-20"), _actor_a())
    with presensi._db_connect() as conn:
        conn.execute("UPDATE shift_crew_memberships SET effective_to='2026-11-18'")
    with pytest.raises(ValueError, match="berubah"):
        presensi._shift_rotation_apply_batch(stale["batch_key"], stale["source_checksum"], _actor_a())
    assert _rows() == before


def test_continuation_scope_dates_membership_and_tenant_guards(r1b_db):
    payload = _setup()
    for change, message in [
        ({"site_id":92200}, "Project"), ({"crew_ids":[]}, "minimal satu"),
        ({"crew_ids":[99999]}, "Crew"), ({"date_to":"2026-11-16"}, "31"),
        ({"date_to":"2026-10-15"}, "Tanggal|tanggal|Periode|periode"),
    ]:
        with pytest.raises(ValueError, match=message):
            presensi._shift_rotation_create_dry_run(dict(payload, **change), _actor_a())
    with pytest.raises(ValueError, match="tenant"):
        presensi._shift_rotation_create_dry_run(payload, _actor_b())
    with presensi._db_connect() as conn:
        conn.execute("UPDATE shift_crew_memberships SET effective_to='2026-10-15'")
    with pytest.raises(ValueError, match="membership"):
        presensi._shift_rotation_create_dry_run(payload, _actor_a())
    assert _rows() == []


def test_each_crew_phase_survives_year_and_leap_day_boundaries(r1b_db):
    from datetime import date
    payload = _setup()
    preview = presensi._shift_rotation_create_dry_run(payload, _actor_a())
    source = preview["source_state"]
    for start, end in [("2026-10-16", "2026-10-17"), ("2026-12-31", "2027-01-01"),
                       ("2028-02-29", "2028-03-01")]:
        request = dict(preview["request"], date_from=start, date_to=end)
        for phase in range(6):
            source["crews"][0]["phase_offset_days"] = phase
            result = presensi._shift_rotation_plan(request, source)
            expected = ((date.fromisoformat(start) - date(2026, 9, 16)).days + phase) % 6
            assert [row["cycle_index"] for row in result["rows"]] == [expected, (expected + 1) % 6]
            assert result["summary"]["error"] == 0


def test_links_preview_apply_and_reload_use_next_payroll_period(r1b_db):
    payload = _setup()
    _enable_http_actor()
    app = _flask_app()
    with app.test_client() as client:
        _login(client)
        for path in ("", "/table", "/add"):
            html = client.get(f"/dashboard/admin/rosters{path}?site_id=91200&month=2026-10").get_data(as_text=True)
            assert 'data-roster-continue-link' in html
            assert 'rotation_view=continue' in html
        response = client.get("/dashboard/admin/rosters/add?roster_tab=rotation&rotation_view=continue&site_id=91200&month=2026-10")
        html = response.get_data(as_text=True)
        assert response.status_code == 200
        assert 'value="2026-10-16"' in html and 'value="2026-11-15"' in html
        assert 'data-roster-group-setup' not in html
        form = dict(payload, csrf_token="csrf-rcr3a", month="2026-10", return_roster_page="add")
        assert client.post("/dashboard/admin/rosters/rotations/preview", data=payload).status_code == 403
        preview_response = client.post("/dashboard/admin/rosters/rotations/preview", data=form)
        location = preview_response.headers["Location"]
        assert "rotation_view=continue" in location
        html = client.get(location).get_data(as_text=True)
        assert 'aria-label="Kelanjutan posisi siklus"' in html
        assert "hari ke-2" in html
        batch_key = parse_qs(urlparse(location).query)["batch_key"][0]
        batch = presensi._shift_rotation_get_batch(batch_key, _actor_a())
        applied = client.post("/dashboard/admin/rosters/rotations/apply", data=dict(
            csrf_token="csrf-rcr3a", batch_key=batch_key, source_checksum=batch["source_checksum"],
            site_id=91200, return_roster_page="add", month="2026-10"))
        assert "/rosters?" in applied.headers["Location"]
        assert "month=2026-11" in applied.headers["Location"]
        assert client.get(applied.headers["Location"]).status_code == 200
        assert len(_rows()) == 31


@pytest.mark.skipif(sync_playwright is None, reason="Playwright unavailable")
def test_browser_continuation_preview_apply_mobile_and_themes(r1b_db, tmp_path):
    _setup()
    _enable_http_actor()
    presensi._create_user(name="Continuation HR", email="continue.hr@test.local", role="hr_superadmin",
                          password="secret123", tenant_id=91000, tier="enterprise")
    server = _ServerThread(_flask_app(), _free_port())
    server.start()
    base = f"http://127.0.0.1:{server.server.server_port}"
    try:
        with sync_playwright() as pw:
            browser = _launch_chromium(pw)
            context = browser.new_context(base_url=base, viewport={"width":1440,"height":950})
            buffer_roster_documents(context)
            _login_browser_context(context, base, "continue.hr@test.local")
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto("/dashboard/admin/rosters?site_id=91200&month=2026-10", wait_until="networkidle")
            page.locator('[data-roster-continue-link]').click()
            page.wait_for_url("**rotation_view=continue*", wait_until="networkidle")
            form = page.locator('[data-roster-continuation-form]')
            assert form.locator('[name=date_from]').input_value() == "2026-10-16"
            assert form.locator('[name=date_to]').input_value() == "2026-11-15"
            for width in (1440,390):
                page.set_viewport_size({"width":width,"height":950})
                for theme in ("light","dark"):
                    page.evaluate("theme => document.documentElement.dataset.theme=theme", theme)
                    box = form.bounding_box()
                    assert box["x"] >= 0 and box["x"] + box["width"] <= width
                    for field in form.locator('input[type=date],button[type=submit]').all():
                        rect = field.bounding_box()
                        assert rect["width"] > 100 and rect["x"] + rect["width"] <= width
                    page.screenshot(path=str(tmp_path / f"continue-{width}-{theme}.png"), full_page=True)
            form.get_by_role('button', name="Preview Kelanjutan").click()
            page.wait_for_url("**batch_key=*", wait_until="networkidle")
            assert page.locator('[aria-label="Kelanjutan posisi siklus"]').is_visible()
            assert "hari ke-2" in page.locator('[aria-label="Kelanjutan posisi siklus"]').inner_text()
            assert _rows() == []
            page.on("dialog", lambda dialog: dialog.accept())
            page.locator('[data-rotation-apply] button').click()
            page.wait_for_url("**month=2026-11*", wait_until="networkidle")
            page.reload(wait_until="networkidle")
            assert len(_rows()) == 31
            assert not errors
            browser.close()
    finally:
        server.stop()
