from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_dashboard_base_header_has_scoped_cosmetic_structure():
    source = (ROOT / "templates/dashboard/base.html").read_text(encoding="utf-8")

    assert 'class="topbar__identity"' in source
    assert 'class="topbar__title"' in source
    assert 'class="topbar__subtitle"' in source
    assert 'class="user"' in source


def test_dashboard_header_decoration_is_theme_aware_and_non_interactive():
    styles = (ROOT / "static/css/dashboard.css").read_text(encoding="utf-8")

    assert ".topbar::before{" in styles
    assert ".topbar::after{" in styles
    assert "pointer-events:none;" in styles
    assert 'html[data-theme="light"] .topbar{' in styles
    assert ".topbar__identity::before{" not in styles
    assert "repeating-linear-gradient(115deg" in styles
