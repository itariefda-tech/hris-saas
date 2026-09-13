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
def page():
    playwright = pytest.importorskip("playwright.sync_api")
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=True)
    permission_keys = set()
    for template in ("base.html", "_hr_management_sidebar_children.html"):
        source = (ROOT / "templates/dashboard" / template).read_text(encoding="utf-8")
        permission_keys.update(re.findall(r'permissions\.get\("([^"]+)"', source))
    html = env.get_template("dashboard/base.html").render(
        user=SimpleNamespace(role="hr_superadmin", email="sidebar@example.test"),
        permissions=dict.fromkeys(permission_keys, True),
        request=SimpleNamespace(endpoint="admin.employees"),
        active="employees", employee_tab="list", theme="dark",
        url_for=lambda endpoint, **kw: "/static/" + kw["filename"]
        if endpoint == "static" else "/" + endpoint,
        get_flashed_messages=lambda: [],
    )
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
        assert state["submenuVisible"] is not collapsed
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
    link = page.locator('.nav-child-link:not(.active)').first
    before = link.evaluate("el => el.getBoundingClientRect().left + parseFloat(getComputedStyle(el).paddingLeft)")
    link.hover()
    after = link.evaluate("el => el.getBoundingClientRect().left + parseFloat(getComputedStyle(el).paddingLeft)")
    assert before == after
    active = page.locator('.nav-child-link.active')
    assert active.evaluate("el => getComputedStyle(el).borderLeftColor") == "rgb(183, 121, 31)"
