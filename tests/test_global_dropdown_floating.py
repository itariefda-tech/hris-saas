from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_dashboard_dropdown_menu_uses_viewport_floating_layer():
    base = (ROOT / "templates/dashboard/base.html").read_text(encoding="utf-8")
    css = (ROOT / "static/css/dashboard.css").read_text(encoding="utf-8")

    assert "positionFloatingMenu" in base
    assert "trigger.getBoundingClientRect()" in base
    assert "menu.dataset.dropdownPlacement = openAbove ? 'top' : 'bottom'" in base
    assert "document.addEventListener('scroll', refreshOpenDropdowns" in base
    assert ".dropdown-menu.dropdown-menu--floating" in css
    assert "position: fixed" in css
    assert "z-index: 10000" in css
    assert "overflow-y: auto" in css


def test_action_dropdown_templates_keep_menu_as_direct_details_child():
    template_paths = [
        ROOT / "templates/dashboard/admin_assignments.html",
        ROOT / "templates/dashboard/admin_policies.html",
        ROOT / "templates/organization/clients/index.html",
        ROOT / "templates/organization/locations/index.html",
    ]

    for path in template_paths:
        source = path.read_text(encoding="utf-8")
        assert 'class="dropdown"' in source
        assert 'class="dropdown-menu"' in source

