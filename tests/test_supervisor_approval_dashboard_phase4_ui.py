from pathlib import Path


def test_phase4_supervisor_workspace_has_mobile_filters_and_state_contract():
    root = Path(__file__).resolve().parents[1]
    template = (root / "templates/dashboard/supervisor_workspace.html").read_text()
    script = (root / "static/js/supervisor_workspace.js").read_text()
    stylesheet = (root / "static/css/supervisor_workspace.css").read_text()

    assert "data-supervisor-type-filter" in template
    assert "data-supervisor-sla-filter" in template
    assert "data-supervisor-clear-filter" in template
    assert "aria-busy" in template
    assert "approval_stale_revision" in script
    assert "Menyimpan…" in script
    assert "data-supervisor-retry" in script
    assert "focus({preventScroll:true})" in script
    assert "position:sticky" in stylesheet
    assert "env(safe-area-inset-bottom)" in stylesheet
