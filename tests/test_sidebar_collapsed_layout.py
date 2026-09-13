from pathlib import Path


def test_collapsed_sidebar_resizes_shell_grid_and_content():
    css = (Path(__file__).resolve().parents[1] / "static/css/dashboard.css").read_text()
    assert "transition: grid-template-columns" not in css
    assert "transition: width .25s ease, padding .25s ease;" not in css
    assert "grid-template-columns: 220px minmax(0, 1fr);" in css
    assert ".shell.sidebar-collapsed{" in css
    assert "grid-template-columns: 84px minmax(0, 1fr);" in css
    assert "@media (min-width: 901px){\n  .shell.sidebar-collapsed .sidebar{" in css
    assert "grid-template-columns: 72px minmax(0, 1fr);" in css
