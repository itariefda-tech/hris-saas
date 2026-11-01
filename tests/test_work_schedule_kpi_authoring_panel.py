import pytest
from pathlib import Path


def test_work_schedule_kpi_toggle_ui_elements():
    """Verify admin_rosters.html contains KPI toggle button matching global organization pattern."""
    root = Path(__file__).resolve().parent.parent
    template = (root / "templates" / "dashboard" / "admin_rosters.html").read_text(encoding="utf-8")
    css = (root / "static" / "css" / "roster_workspace.css").read_text(encoding="utf-8")

    # 1. Template contains KPI toggle button and status badge in roster-top-nav
    assert 'id="rosterKpiToggleBtn"' in template
    assert 'class="roster-kpi-toggle-btn"' in template
    assert 'roster-kpi-toggle-btn__badge' in template
    assert 'roster-kpi-toggle-btn__status' in template
    assert 'id="rosterKpiToggleStatus"' in template
    assert 'STORAGE_KEY = \'roster_kpi_state\'' in template
    assert 'hide-roster-kpis' in template

    # 2. CSS contains hide-roster-kpis and toggle button styling tokens
    assert 'html.hide-roster-kpis .roster-kpis' in css
    assert '.roster-kpi-toggle-btn' in css
    assert '.roster-kpi-toggle-btn__badge' in css
    assert '.roster-kpi-toggle-btn__status' in css
    assert '.roster-kpi-toggle-btn[data-state="on"]' in css
    assert '.roster-kpi-toggle-btn[data-state="off"]' in css


def test_add_roster_authoring_toolbar_panel():
    """Verify admin_rosters.html contains the single-row toolbar panel on Add Roster."""
    root = Path(__file__).resolve().parent.parent
    template = (root / "templates" / "dashboard" / "admin_rosters.html").read_text(encoding="utf-8")
    css = (root / "static" / "css" / "roster_workspace.css").read_text(encoding="utf-8")

    # 1. Authoring toolbar container
    assert 'roster-authoring-toolbar' in template
    assert 'roster-filter-toolbar__cluster' in template

    # 2. Tanggal Mulai date picker (pick date lengkap)
    assert 'id="rosterAuthoringDate"' in template
    assert 'type="date"' in template
    assert 'Tanggal Mulai' in template

    # 3. Metode Pembuatan Roster segmented radio options
    assert 'Metode Pembuatan Roster' in template
    assert 'roster_method_option' in template
    assert 'data-roster-method-radio="daily"' in template
    assert 'data-roster-method-radio="rotation"' in template
    assert 'Roster Harian' in template
    assert 'Roster Group' in template

    # 4. Mode status badge with dot
    assert 'roster-filter-status-card' in template
    assert 'roster-filter-status-dot' in template
    assert 'rosterToolbarModeDisplay' in template

    # 5. CSS tokens for authoring toolbar (Vertical layout & fieldset border reset)
    assert '.roster-authoring-toolbar' in css
    assert '.roster-authoring-toolbar::before' in css
    assert '.roster-authoring-toolbar .roster-segmented-control' in css
    assert '.roster-authoring-toolbar .roster-segmented-option' in css
    assert '.roster-authoring-toolbar .roster-filter-status-card' in css
    assert '.roster-authoring-toolbar .roster-filter-status-dot' in css
    assert '.roster-authoring-toolbar fieldset' in css
    assert 'border: 0 !important;' in css or 'border: none !important;' in css
    assert 'flex-direction: column !important;' in css

    # 6. Template uses roster-filter-item for vertical alignment
    assert 'roster-filter-item' in template
    assert 'roster-setup-scope' in template

    # 7. Wrapping binder panel removed; content panels are independent
    assert 'class="tabs hr-binder-tabs roster-method-toggle"' not in template
    assert 'Penjadwalan &amp; Pembuatan Roster' not in template
    assert 'roster-method-panel roster-authoring-content' in template
    assert 'roster-daily-editor' in template

