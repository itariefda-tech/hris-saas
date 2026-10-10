"""Automated tests for 15-row pagination on daily, rotation (group), and global roster lists."""
import re
import pytest
import app as presensi
from tests.test_shift_employee_canonical_r1b import r1b_db, _actor, _payload
from tests.test_shift_rotation_preview_rcr2 import _apply_schema
from tests.test_shift_rotation_routes_rcr3a import _enable_http_actor, _login
from tests.test_shift_rotation_ui_rcr3b import _flask_app
from tests.test_outsource_enterprise_playwright_smoke import (
    _ServerThread, _free_port, _launch_chromium, _login_browser_context, sync_playwright,
)


def _seed_rosters(count: int = 20, site_id: int = 91200, client_id: int = 91100, month: str = "2026-09"):
    """Seed multiple rosters in the disposable database for testing pagination."""
    actor = _actor()
    created_ids = []
    for i in range(1, count + 1):
        day = f"{i:02d}"
        date_str = f"{month}-{day}"
        rid = presensi._upsert_employee_roster(
            _payload(
                employee_id=91300,
                date=date_str,
                site_id=site_id,
                client_id=client_id,
                shift_id=91500,
                status="scheduled",
            ),
            actor,
        )
        created_ids.append(rid)
    return created_ids


def test_roster_table_pagination_markup_is_owned_by_table_page(r1b_db):
    """Verify pagination belongs to the dedicated Table page, not Matrix or Add."""
    _apply_schema()
    _enable_http_actor()
    _seed_rosters(count=3, site_id=91200)

    with _flask_app().test_client() as client:
        _login(client)

        matrix_res = client.get("/dashboard/admin/rosters?roster_tab=daily&month=2026-09&site_id=91200")
        assert matrix_res.status_code == 200
        matrix_html = matrix_res.get_data(as_text=True)
        assert 'class="roster-matrix-table"' in matrix_html
        assert 'class="table-wrap roster-list-table"' not in matrix_html

        add_res = client.get("/dashboard/admin/rosters/add?roster_tab=daily&site_id=91200")
        assert add_res.status_code == 200
        assert 'class="table-wrap roster-list-table"' not in add_res.get_data(as_text=True)

        # Dedicated Table page supports both authoring methods as a filter.
        daily_res = client.get("/dashboard/admin/rosters/table?roster_tab=daily&month=2026-09&site_id=91200")
        assert daily_res.status_code == 200
        daily_html = daily_res.get_data(as_text=True)
        assert 'class="table-wrap roster-list-table"' in daily_html
        assert 'data-page-size="15"' in daily_html
        assert 'data-roster-pagination' in daily_html
        assert 'data-roster-page-numbers' in daily_html
        assert 'data-roster-page="prev"' in daily_html
        assert 'data-roster-page="next"' in daily_html
        assert daily_html.index('data-roster-select-page aria-label=') < daily_html.index('data-roster-select-all aria-label=')

        group_res = client.get("/dashboard/admin/rosters/table?roster_tab=rotation&month=2026-09&site_id=91200")
        assert group_res.status_code == 200
        group_html = group_res.get_data(as_text=True)
        assert 'class="table-wrap roster-list-table"' in group_html
        assert 'data-page-size="15"' in group_html
        assert 'data-roster-pagination' in group_html
        assert 'data-roster-page-numbers' in group_html
        assert 'data-roster-page="prev"' in group_html
        assert 'data-roster-page="next"' in group_html

        # Legacy list URL remains compatible and resolves to Table.
        global_res = client.get("/dashboard/admin/rosters?roster_tab=list&month=2026-09&site_id=91200")
        assert global_res.status_code == 200
        global_html = global_res.get_data(as_text=True)
        assert 'class="table-wrap roster-list-table"' in global_html
        assert 'data-page-size="15"' in global_html
        assert 'data-roster-pagination' in global_html
        assert 'data-roster-page-numbers' in global_html
        assert 'data-roster-page="prev"' in global_html
        assert 'data-roster-page="next"' in global_html


def test_roster_pagination_preserves_all_rows_for_client_side_slicing(r1b_db):
    """When > 15 rows exist, HTML contains all rows so client-side pagination can slice and select accurately."""
    _enable_http_actor()
    roster_ids = _seed_rosters(count=22, site_id=91200)
    assert len(roster_ids) == 22

    with _flask_app().test_client() as client:
        _login(client)

        # Dedicated Table page
        daily_html = client.get("/dashboard/admin/rosters/table?roster_tab=daily&month=2026-09&site_id=91200").get_data(as_text=True)
        for rid in roster_ids:
            assert f'data-roster-select-row value="{rid}"' in daily_html

        row_matches = re.findall(r'data-roster-select-row value="\d+"', daily_html)
        assert len(row_matches) == 22

        # Legacy list query remains an alias for Table.
        global_html = client.get("/dashboard/admin/rosters?roster_tab=list&month=2026-09&site_id=91200").get_data(as_text=True)
        global_row_matches = re.findall(r'data-roster-select-row value="\d+"', global_html)
        assert len(global_row_matches) == 22


def test_roster_pagination_css_and_script_present(r1b_db):
    """Verify that CSS classes for roster pagination and JS initializer are included in admin_rosters.html."""
    _enable_http_actor()
    with _flask_app().test_client() as client:
        _login(client)
        html = client.get("/dashboard/admin/rosters?roster_tab=daily&month=2026-09").get_data(as_text=True)

        # Check CSS classes
        assert ".roster-pagination {" in html
        assert ".roster-page-btn" in html
        assert ".roster-page-numbers" in html
        assert ".roster-pagination-ellipsis" in html

        # Check JS initialization
        assert "function initRosterPagination()" in html
        assert "pageSize = parseInt(table.dataset.pageSize || '15', 10);" in html
        assert "createPageBtn" in html


@pytest.mark.skipif(sync_playwright is None, reason="Playwright unavailable")
def test_roster_pagination_browser_interaction(r1b_db):
    """Verify in a headless browser: 15 rows visible initially, numeric pagination buttons, Prev/Next, and selection."""
    _apply_schema()
    _enable_http_actor()
    presensi._create_user(
        name="Pagination Admin",
        email="pagination.admin@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=91000,
        tier="enterprise",
    )
    _seed_rosters(count=20, site_id=91200)

    server = _ServerThread(_flask_app(), _free_port())
    server.start()
    base = f"http://127.0.0.1:{server.server.server_port}"
    daily_url = "/dashboard/admin/rosters/table?roster_tab=daily&month=2026-09&site_id=91200"

    try:
        with sync_playwright() as pw:
            browser = _launch_chromium(pw)
            context = browser.new_context(base_url=base, viewport={"width": 1360, "height": 960})
            _login_browser_context(context, base, "pagination.admin@test.local")
            page = context.new_page()

            # --- Test dedicated Table page ---
            page.goto(daily_url)
            page.wait_for_selector(".roster-list-table tbody tr")

            all_rows = page.locator(".roster-list-table tbody tr")
            assert all_rows.count() == 20

            # Only 15 rows visible on Page 1
            visible_rows_p1 = [r for r in all_rows.all() if r.is_visible()]
            assert len(visible_rows_p1) == 15

            # Summary info and navigation state
            info_text = page.locator("[data-roster-pagination-info]").text_content()
            assert "1\u201315 dari 20 roster" in info_text
            assert page.locator('[data-roster-page="prev"]').is_disabled()
            assert page.locator('[data-roster-page="next"]').is_enabled()

            # Numeric page buttons
            num_buttons = page.locator("[data-roster-page-numbers] button")
            assert num_buttons.count() == 2
            assert num_buttons.nth(0).text_content().strip() == "1"
            assert "active" in (num_buttons.nth(0).get_attribute("class") or "")
            assert num_buttons.nth(1).text_content().strip() == "2"

            # Page selection only checks visible rows; All spans both pages.
            page.locator('[data-roster-select-toggle]').click()
            page_box = page.locator('[data-roster-select-page]')
            all_box = page.locator('[data-roster-select-all]')
            page_box.check()
            assert page.locator('[data-roster-select-row]:checked').count() == 15
            assert page_box.is_checked()
            assert all_box.evaluate('(el) => el.indeterminate')

            # Click Page 2
            num_buttons.nth(1).click()
            assert not page_box.is_checked()
            assert all_box.evaluate('(el) => el.indeterminate')
            page.locator('.roster-list-table tbody tr:visible [data-roster-select-row]').first.check()
            assert page_box.evaluate('(el) => el.indeterminate')
            page_box.check()
            assert page.locator('[data-roster-select-row]:checked').count() == 20
            assert all_box.is_checked()
            page_box.uncheck()
            assert page.locator('[data-roster-select-row]:checked').count() == 15
            assert all_box.evaluate('(el) => el.indeterminate')

            visible_rows_p2 = [r for r in all_rows.all() if r.is_visible()]
            assert len(visible_rows_p2) == 5
            info_text_p2 = page.locator("[data-roster-pagination-info]").text_content()
            assert "16\u201320 dari 20 roster" in info_text_p2
            assert page.locator('[data-roster-page="prev"]').is_enabled()
            assert page.locator('[data-roster-page="next"]').is_disabled()
            assert "active" in (num_buttons.nth(1).get_attribute("class") or "")

            # Click Prev to return to Page 1
            page.locator('[data-roster-page="prev"]').click()
            assert page_box.is_checked()
            # A partial selection is indeterminate with checked=False. Select
            # all first, then clear it; uncheck alone is a browser no-op here.
            all_box.check()
            assert page.locator('[data-roster-select-row]:checked').count() == 20
            all_box.uncheck()
            assert page.locator('[data-roster-select-row]:checked').count() == 0
            assert not page_box.is_checked()
            visible_rows_p1_back = [r for r in all_rows.all() if r.is_visible()]
            assert len(visible_rows_p1_back) == 15
            assert "1\u201315 dari 20 roster" in page.locator("[data-roster-pagination-info]").text_content()

            # --- Test legacy list URL compatibility ---
            global_url = "/dashboard/admin/rosters?roster_tab=list&month=2026-09&site_id=91200"
            page.goto(global_url)
            page.wait_for_selector(".roster-list-table tbody tr")

            global_rows = page.locator(".roster-list-table tbody tr")
            assert global_rows.count() == 20
            global_visible_p1 = [r for r in global_rows.all() if r.is_visible()]
            assert len(global_visible_p1) == 15
            assert "1\u201315 dari 20 roster" in page.locator("[data-roster-pagination-info]").text_content()

            # Click Next on global tab
            page.locator('[data-roster-page="next"]').click()
            global_visible_p2 = [r for r in global_rows.all() if r.is_visible()]
            assert len(global_visible_p2) == 5
            assert "16\u201320 dari 20 roster" in page.locator("[data-roster-pagination-info]").text_content()

            page.locator('[data-roster-columns-toggle]').click()
            manager = page.locator('[data-roster-columns-panel]')
            assert manager.is_visible()
            manager.locator('[data-roster-column-option][value="shift_code_time"]').uncheck()
            assert page.locator('.roster-list-table th[data-roster-column="shift_code_time"]').is_hidden()
            assert page.locator('.roster-list-table th[data-roster-column="actions"]').is_visible()
            assert len([r for r in global_rows.all() if r.is_visible()]) == 5
            page.reload()
            assert page.locator('.roster-list-table th[data-roster-column="shift_code_time"]').is_hidden()
            page.locator('[data-roster-columns-toggle]').click()
            page.locator('[data-roster-columns-show-all]').click()
            assert page.locator('.roster-list-table th[data-roster-column="shift_code_time"]').is_visible()

            browser.close()
    finally:
        server.stop()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright unavailable")
def test_roster_columns_are_hidden_before_table_script_runs(r1b_db):
    """A saved selection must control the first painted table, before late page scripts."""
    _apply_schema()
    _enable_http_actor()
    presensi._create_user(
        name="Column Admin",
        email="column.admin@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=91000,
        tier="enterprise",
    )
    _seed_rosters(count=1, site_id=91200)

    server = _ServerThread(_flask_app(), _free_port())
    server.start()
    base = f"http://127.0.0.1:{server.server.server_port}"
    url = "/dashboard/admin/rosters/table?roster_tab=daily&month=2026-09&site_id=91200"
    try:
        with sync_playwright() as pw:
            browser = _launch_chromium(pw)
            context = browser.new_context(base_url=base)
            _login_browser_context(context, base, "column.admin@test.local")
            page = context.new_page()
            page.add_init_script("localStorage.setItem('hris.rosterList.columns.v2', JSON.stringify(['date', 'employee']));")

            def probe_before_late_script(route):
                response = route.fetch()
                html = response.text()
                table_start = html.index('data-roster-column-table')
                table_end = html.index('</table>', table_start) + len('</table>')
                probe = '''<script>
                  window.__rosterColumnFirstRender = {
                    hidden: document.documentElement.getAttribute('data-roster-hidden-columns'),
                    shift: getComputedStyle(document.querySelector('.roster-list-table th[data-roster-column="shift"]')).display,
                    actions: getComputedStyle(document.querySelector('.roster-list-table th[data-roster-column="actions"]')).display
                  };
                </script>'''
                route.fulfill(response=response, body=html[:table_end] + probe + html[table_end:])

            page.route("**/dashboard/admin/rosters/table?**", probe_before_late_script)
            page.goto(url, wait_until="networkidle")
            first = page.evaluate("window.__rosterColumnFirstRender")
            assert "shift" in first["hidden"].split()
            assert first["shift"] == "none"
            assert first["actions"] != "none"
            assert page.locator('.roster-list-table th[data-roster-column="shift"]').is_hidden()
            assert page.locator('.roster-list-table th[data-roster-column="actions"]').is_visible()
            assert page.locator('[data-roster-column-option][value="shift"]').is_checked() is False
            browser.close()
    finally:
        server.stop()

