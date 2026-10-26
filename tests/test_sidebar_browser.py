"""Exercise the real dashboard shell/assets with synthetic context and no database.

Requires Playwright and a local Chrome installation; no application server or login.
"""
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from jinja2 import Environment, FileSystemLoader


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def page(request):
    playwright = pytest.importorskip("playwright.sync_api")
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=True)
    permission_keys = set()
    for template in ("base.html", "_hr_management_sidebar_children.html"):
        source = (ROOT / "templates/dashboard" / template).read_text(encoding="utf-8")
        permission_keys.update(re.findall(r'permissions\.get\("([^"]+)"', source))
    render_context = dict(
        user=SimpleNamespace(role="hr_superadmin", email="sidebar@example.test"),
        permissions=dict.fromkeys(permission_keys, True),
        request=SimpleNamespace(endpoint="admin.employees"),
        active="employees", employee_tab="list", theme="dark",
        url_for=lambda endpoint, **kw: "/static/" + kw["filename"]
        if endpoint == "static" else "/" + endpoint,
        get_flashed_messages=lambda **kwargs: [],
    )
    overrides = getattr(request, "param", {})
    render_context["permissions"].update(overrides.get("permissions", {}))
    render_context.update({key: value for key, value in overrides.items() if key != "permissions"})
    html = env.get_template("dashboard/base.html").render(**render_context)
    # Only sidebar JS runs: unrelated APIs/theme polling cannot leave this fixture.
    def serve(route):
        path = route.request.url.split("sidebar.test", 1)[-1].split("?", 1)[0]
        if path in ("/static/css/dashboard.css", "/static/js/sidebar.js"):
            route.fulfill(path=str(ROOT / path.lstrip("/")))
        elif path == "/":
            route.fulfill(body=html, content_type="text/html")
        else:
            route.fulfill(body="", content_type="application/javascript")

    with playwright.sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, timeout=15000)
        context = browser.new_context(viewport={"width": 1440, "height": 1000})
        context.route("**/*", serve)
        tab = context.new_page()
        errors = []
        tab.on("pageerror", lambda error: errors.append(str(error)))
        tab.goto("http://sidebar.test/")
        yield tab
        assert errors == []
        context.close()
        browser.close()


@pytest.mark.parametrize("page", [
    {"active": "bulk_operations", "request": SimpleNamespace(endpoint="admin.bulk_operations")},
    {"active": "employees"},
    {"active": "assignments", "request": SimpleNamespace(endpoint="admin.assignments")},
    {"active": "projects", "project_workspace_available": True,
     "request": SimpleNamespace(endpoint="admin.project_workforce")},
    {"active": "bulk_operations", "permissions": {"view_calendar": False}},
], indirect=True)
def test_bulk_is_one_features_child(page):
    nav = page.locator('#dashboardNavigation')
    bulk = nav.locator('#featuresSubmenu a[href="/admin.bulk_operations"]')
    assert bulk.count() == 1
    parent = nav.locator('.features-disclosure [data-nav-disclosure]')
    assert parent.get_attribute('title') == 'Features'
    assert parent.get_attribute('href') == '/admin.bulk_operations'
    assert bulk.evaluate('node => node.parentElement.id') == 'featuresSubmenu'
    if parent.get_attribute('aria-expanded') == 'false':
        # Keep this synthetic page in place to inspect the open state.
        parent.evaluate("el => el.addEventListener('click', e => e.preventDefault())")
        parent.click()
    for width, collapsed in ((1440, False), (1440, True), (390, True)):
        page.set_viewport_size({'width': width, 'height': 844})
        page.evaluate('(value) => document.querySelector(".shell").classList.toggle("sidebar-collapsed", value)', collapsed)
        bulk.scroll_into_view_if_needed()
        assert bulk.is_visible()
        assert bulk.locator('svg').is_visible()
        if collapsed:
            assert bulk.locator('.nav-child-label').is_hidden()
        assert bulk.bounding_box()['x'] + bulk.bounding_box()['width'] <= page.locator('.sidebar').bounding_box()['width']


@pytest.mark.parametrize('page', [{'active': 'bulk_operations'}, {'active': 'calendar'}, {'active': 'reports'}], indirect=True)
def test_features_parent_closes_and_reopens_without_leaving_current_page(page):
    parent = page.locator('.features-disclosure [data-nav-disclosure]')
    children = page.locator('#featuresSubmenu')
    for width in (1440, 390):
        page.set_viewport_size({'width': width, 'height': 844})
        assert parent.get_attribute('aria-expanded') == 'true'
        parent.click()
        assert children.is_hidden()
        assert parent.get_attribute('aria-expanded') == 'false'
        assert page.url == 'http://sidebar.test/'
        parent.focus()
        page.keyboard.press('Enter')
        assert children.is_visible()
        assert parent.get_attribute('aria-expanded') == 'true'
    page.add_script_tag(path=str(ROOT / 'static/js/sidebar.js'))
    parent.click()
    assert children.is_hidden()
    page.reload()
    assert children.is_visible()


@pytest.mark.parametrize('page,expected', [
    ({'permissions': {'manage_employees_view': False}}, '/admin.calendar_page'),
    ({'permissions': {'manage_employees_view': False, 'view_calendar': False}}, '/admin.reports'),
    ({'permissions': {'manage_employees_view': False, 'view_calendar': False, 'view_reports': False}}, None),
], indirect=['page'])
def test_features_default_respects_child_access(page, expected):
    parent = page.locator('.features-disclosure [data-nav-disclosure]')
    if expected is None:
        assert parent.count() == 0
    else:
        assert parent.get_attribute('href') == expected
        assert page.locator('#featuresSubmenu').is_hidden()
        with page.expect_navigation():
            parent.click()
        assert page.url == 'http://sidebar.test' + expected


@pytest.mark.parametrize("page", [
    {"permissions": {"manage_employees_view": False}},
    {"dashboard_menu_visibility": {"employees": False}},
    {"user": SimpleNamespace(role="supervisor", email="supervisor@example.test")},
], indirect=True)
def test_bulk_sidebar_respects_existing_access(page):
    assert page.locator('#dashboardNavigation a[href="/admin.bulk_operations"]').count() == 0


def geometry(page):
    return page.evaluate("""() => {
      const shell = document.querySelector('.shell');
      const sidebar = document.querySelector('.sidebar');
      const main = document.querySelector('main');
      const button = document.querySelector('#btnToggleSidebar');
      return {
        width: sidebar.getBoundingClientRect().width,
        contentLeft: main.getBoundingClientRect().left,
        padding: getComputedStyle(sidebar).padding,
        buttonWidth: button.getBoundingClientRect().width,
        buttonRight: button.getBoundingClientRect().right,
        expanded: button.getAttribute('aria-expanded'),
        submenuVisible: !!document.querySelector('.nav-children').getClientRects().length,
        animations: [shell, sidebar, document.querySelector('.collapse-icon')]
          .flatMap(el => el.getAnimations()).length
      };
    }""")


@pytest.mark.parametrize("theme", ["dark", "light", "silver_line", "sage_calm", "noir_warm"])
def test_repeated_toggle_has_atomic_geometry_and_no_layout_animation(page, theme):
    page.evaluate("theme => document.documentElement.dataset.theme = theme", theme)
    button = page.locator("#btnToggleSidebar")
    for collapsed in [True, False] * 10:
        # Immediate state, without Playwright's animation-stability wait.
        button.dispatch_event("click")
        state = geometry(page)
        assert state["width"] == state["contentLeft"] == (84 if collapsed else 220)
        assert state["expanded"] == str(not collapsed).lower()
        assert state["submenuVisible"] is True
        assert state["animations"] == 0
        assert state["buttonWidth"] == 41
        assert state["buttonRight"] <= state["width"]


@pytest.mark.parametrize("width", [390, 768, 900])
def test_mobile_geometry_does_not_change_when_preference_toggles(page, width):
    page.set_viewport_size({"width": width, "height": 844})
    before = geometry(page)
    for _ in range(10):
        page.locator("#btnToggleSidebar").dispatch_event("click")
        after = geometry(page)
        assert after["width"] == after["contentLeft"] == 72
        assert after["padding"] == before["padding"]
        assert after["buttonWidth"] == 41
        assert after["submenuVisible"] is False
        assert after["animations"] == 0


@pytest.mark.parametrize("page,module", [
    (
        {"active": "employees", "request": SimpleNamespace(endpoint="admin.employees")},
        "employee",
    ),
    (
        {"active": "attendance", "request": SimpleNamespace(endpoint="admin.attendance")},
        "attendance",
    ),
    (
        {"active": "assignments", "request": SimpleNamespace(endpoint="admin.assignments")},
        "hr-management",
    ),
], indirect=["page"])
def test_collapsed_sidebar_renders_submenu_icons_with_differentiated_colors(page, module):
    page.locator("#btnToggleSidebar").click()
    assert geometry(page)["width"] == 84

    children = page.locator(f'.{module}-children .nav-child-link')
    assert children.count() >= 2
    for i in range(children.count()):
        item = children.nth(i)
        assert item.is_visible()
        assert item.locator('.nav-child-icon svg').count() == 1
        color = item.evaluate("el => getComputedStyle(el).color")
        is_active = item.evaluate("el => el.classList.contains('active')")
        m = re.search(r'rgb\((\d+),\s*(\d+),\s*(\d+)\)', color)
        assert m, f"Invalid color format: {color}"
        r, g, b = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if is_active:
            assert r >= 245 and g >= 245 and b >= 245, f"Active item {i} not white: {color}"
        else:
            if module == "employee":
                assert b > 200 and r > 120 and g < 180, f"Employee item {i} not violet: {color}"
            elif module == "attendance":
                assert g > 180 and r < 100, f"Attendance item {i} not emerald: {color}"
            elif module == "hr-management":
                assert r > 220 and g > 150 and b < 100, f"HR Management item {i} not amber: {color}"


def test_keyboard_reload_and_duplicate_script_keep_one_toggle(page):
    button = page.locator("#btnToggleSidebar")
    button.focus()
    page.keyboard.press("Enter")
    assert geometry(page)["width"] == 84
    page.reload()
    assert geometry(page)["width"] == 84
    page.add_script_tag(path=str(ROOT / "static/js/sidebar.js"))
    button.focus()
    page.keyboard.press("Space")
    assert geometry(page)["width"] == 220
    assert page.evaluate("localStorage.getItem('gmi_sidebar_collapsed')") == "0"


def test_storage_denied_still_allows_repeated_toggle(page):
    page.add_init_script("""Object.defineProperty(window, 'localStorage', {
      get() { throw new Error('Storage denied for test'); }
    });""")
    page.reload()
    for expected in [84, 220, 84, 220]:
        page.locator("#btnToggleSidebar").click()
        assert geometry(page)["width"] == expected


def test_submenu_hover_keeps_text_position_and_active_theme_style(page):
    page.evaluate("document.documentElement.dataset.theme = 'light'")
    page.evaluate("document.documentElement.dataset.sidebarStyle = 'classic'")
    link = page.locator('.nav-child-link:not(.active)').first
    before = link.evaluate("el => el.getBoundingClientRect().left + parseFloat(getComputedStyle(el).paddingLeft)")
    link.hover()
    after = link.evaluate("el => el.getBoundingClientRect().left + parseFloat(getComputedStyle(el).paddingLeft)")
    assert before == after
    active = page.locator('.nav-child-link.active')
    assert active.evaluate("el => getComputedStyle(el).borderLeftColor") == "rgb(183, 121, 31)"


@pytest.mark.parametrize('theme', ['dark', 'light', 'silver_line', 'sage_calm', 'noir_warm'])
@pytest.mark.parametrize('page', [{'active': 'reports'}], indirect=True)
def test_features_icons_follow_sidebar_theme_and_collapse(page, theme):
    page.evaluate('theme => document.documentElement.dataset.theme = theme', theme)
    page.locator('#btnToggleSidebar').click()
    for child in page.locator('#featuresSubmenu .nav-child-link').all():
        assert child.is_visible()
        assert child.locator('svg').is_visible()
        assert child.bounding_box()['width'] == 34
    page.locator('.features-disclosure [data-nav-disclosure]').click()
    assert page.locator('#featuresSubmenu').is_hidden()


def test_features_is_positioned_below_payroll(page):
    nav = page.locator('#dashboardNavigation')
    payroll = nav.locator('a[href="/admin.payroll"]')
    features = nav.locator('.features-disclosure')
    assert payroll.count() == 1
    assert features.count() == 1
    is_after = page.evaluate("""() => {
        const payroll = document.querySelector('#dashboardNavigation a[href="/admin.payroll"]');
        const features = document.querySelector('#dashboardNavigation .features-disclosure');
        return Boolean(payroll.compareDocumentPosition(features) & Node.DOCUMENT_POSITION_FOLLOWING);
    }""")
    assert is_after is True


@pytest.mark.parametrize('page,disclosure_class,submenu_id', [
    ({'active': 'employees', 'request': SimpleNamespace(endpoint='admin.employees')}, '.employee-disclosure', '#employeeSubmenu'),
    ({'active': 'attendance', 'request': SimpleNamespace(endpoint='admin.attendance')}, '.attendance-disclosure', '#attendanceSubmenu'),
    ({'active': 'assignments', 'request': SimpleNamespace(endpoint='admin.assignments')}, '.hr-management-disclosure', '#hrManagementSubmenu'),
    ({'active': 'reports', 'request': SimpleNamespace(endpoint='admin.reports')}, '.features-disclosure', '#featuresSubmenu'),
], indirect=['page'])
def test_collapsed_sidebar_submenus_close_and_reopen_on_repeated_click(page, disclosure_class, submenu_id):
    page.locator('#btnToggleSidebar').click()
    parent = page.locator(f'{disclosure_class} [data-nav-disclosure]')
    children = page.locator(submenu_id)
    assert children.is_visible()
    assert parent.get_attribute('aria-expanded') == 'true'

    # Click once -> closes / collapses
    parent.click()
    assert children.is_hidden()
    assert parent.get_attribute('aria-expanded') == 'false'
    assert page.url == 'http://sidebar.test/'

    # Click again -> reopens
    parent.click()
    assert children.is_visible()
    assert parent.get_attribute('aria-expanded') == 'true'
    assert page.url == 'http://sidebar.test/'


@pytest.mark.parametrize('page,disclosure_class,submenu_id', [
    ({'active': 'employees', 'request': SimpleNamespace(endpoint='admin.employees')}, '.employee-disclosure', '#employeeSubmenu'),
    ({'active': 'attendance', 'request': SimpleNamespace(endpoint='admin.attendance')}, '.attendance-disclosure', '#attendanceSubmenu'),
    ({'active': 'assignments', 'request': SimpleNamespace(endpoint='admin.assignments')}, '.hr-management-disclosure', '#hrManagementSubmenu'),
    ({'active': 'reports', 'request': SimpleNamespace(endpoint='admin.reports')}, '.features-disclosure', '#featuresSubmenu'),
], indirect=['page'])
def test_expanded_sidebar_submenus_close_and_reopen_on_repeated_click(page, disclosure_class, submenu_id):
    parent = page.locator(f'{disclosure_class} [data-nav-disclosure]')
    children = page.locator(submenu_id)
    assert children.is_visible()
    assert parent.get_attribute('aria-expanded') == 'true'

    # Click once -> closes
    parent.click()
    assert children.is_hidden()
    assert parent.get_attribute('aria-expanded') == 'false'
    assert page.url == 'http://sidebar.test/'

    # Click again -> reopens
    parent.click()
    assert children.is_visible()
    assert parent.get_attribute('aria-expanded') == 'true'
    assert page.url == 'http://sidebar.test/'


def test_sidebar_style_toggle_switches_modes_and_modern_style(page):
    switch = page.locator("#btnToggleSidebarMode")
    status = page.locator("#sidebarModeStatusText")
    assert page.evaluate("document.documentElement.dataset.sidebarStyle") == "modern"
    assert switch.get_attribute("aria-checked") == "true"
    assert status.inner_text() == "Mode Baru"

    # Toggle to Classic
    switch.click()
    assert page.evaluate("document.documentElement.dataset.sidebarStyle") == "classic"
    assert switch.get_attribute("aria-checked") == "false"
    assert status.inner_text() == "Mode Lama"
    assert page.evaluate("localStorage.getItem('gmi_sidebar_style')") == "classic"

    # Toggle back to Modern
    switch.click()
    assert page.evaluate("document.documentElement.dataset.sidebarStyle") == "modern"
    assert switch.get_attribute("aria-checked") == "true"
    assert status.inner_text() == "Mode Baru"
    assert page.evaluate("localStorage.getItem('gmi_sidebar_style')") == "modern"


def test_modern_sidebar_theme_styling(page):
    page.evaluate("document.documentElement.dataset.theme = 'light'")
    page.evaluate("document.documentElement.dataset.sidebarStyle = 'modern'")
    sidebar = page.locator(".sidebar")
    bg = sidebar.evaluate("el => getComputedStyle(el).backgroundImage")
    assert "linear-gradient" in bg
