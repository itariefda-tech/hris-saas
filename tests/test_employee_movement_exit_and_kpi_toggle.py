from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from test_employee_movement_status_rehire_phase4 import _session_user, movement_phase4_db

ROOT = Path(__file__).resolve().parents[1]


def test_project_scope_filter_hides_label_text():
    template = (ROOT / "templates" / "dashboard" / "employees" / "movement_status.html").read_text(encoding="utf-8")

    # Point 1: show_label=false in project_scope_filter
    assert 'show_label=false,' in template


def test_kpi_toggle_mode_on_off_present_and_styled():
    template = (ROOT / "templates" / "dashboard" / "employees" / "movement_status.html").read_text(encoding="utf-8")
    css = (ROOT / "static" / "css" / "employee_movement_status.css").read_text(encoding="utf-8")

    # Point 2: Anti-flicker script & style
    assert "html.hide-movement-kpis .movement-kpis" in template
    assert "movement_kpi_state" in template
    assert "id=\"movementKpiToggleBtn\"" in template
    assert "movement-kpi-toggle-btn__badge" in template
    assert "org-kpi-toggle-btn__badge" in template
    assert "movement-kpi-toggle-btn__status" in template
    assert "org-kpi-toggle-btn__status" in template
    assert "id=\"movementKpiToggleStatus\">ON</span>" in template

    # Point 2 CSS styles matching organization standard
    assert ".movement-kpi-toggle-btn" in css
    assert "html.hide-movement-kpis .movement-kpis" in css
    assert ".movement-kpi-toggle-btn__badge" in css
    assert ".movement-kpi-toggle-btn__status" in css
    assert '.movement-kpi-toggle-btn[data-state="on"]' in css
    assert '.movement-kpi-toggle-btn[data-state="off"]' in css


def test_labels_are_left_aligned_vertically():
    css = (ROOT / "static" / "css" / "employee_movement_status.css").read_text(encoding="utf-8")

    # Point 3: Vertical label-field with left-aligned labels
    assert "text-align: left !important;" in css
    assert "align-self: flex-start !important;" in css
    assert ".employee-movement-shell .form-row" in css
    assert ".resignation-form-grid .form-row > span" in css


def test_resignation_form_uses_four_columns_and_two_column_notes():
    template = (ROOT / "templates" / "dashboard" / "employees" / "movement_status.html").read_text(encoding="utf-8")
    css = (ROOT / "static" / "css" / "employee_movement_status.css").read_text(encoding="utf-8")

    # Point 4: Resignation grid 4 col, employee not wide, keterangan and catatan col 2
    assert '<label class="form-row"><span>Employee</span>' in template
    assert '<label class="form-row form-row--col-2"><span>Keterangan / Alasan</span>' in template
    assert '<label class="form-row form-row--col-2"><span>Catatan Internal</span>' in template

    assert ".resignation-form-grid {\n  display: grid;\n  grid-template-columns: repeat(4, minmax(0, 1fr));" in css or \
           ".resignation-form-grid {\r\n  display: grid;\r\n  grid-template-columns: repeat(4, minmax(0, 1fr));" in css
    assert ".resignation-form-grid .form-row--col-2" in css
    assert "grid-column: span 2;" in css


def test_rendered_page_verifies_kpi_toggle_and_project_filter(movement_phase4_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_user(client)
        resp = client.get("/dashboard/admin/employees/movement-status?movement_section=resign")
        assert resp.status_code == 200
        html = resp.get_data(as_text=True)

        # Toggle button rendered
        assert 'id="movementKpiToggleBtn"' in html
        assert 'id="movementKpiToggleStatus">ON<' in html
        # Form field employee exit rendered with new structure
        assert 'data-resignation-form' in html
        assert 'data-resignation-employee' in html
        assert 'form-row--col-2' in html

        # Point 5: Header info modal button "!" and modal dialog
        assert 'data-resignation-info-trigger' in html
        assert 'data-resignation-info-modal' in html
        assert 'Perhatian' in html
        assert 'Gunakan <strong>Rehire</strong> untuk mengaktifkan kembali Employee' in html


def test_resignation_perhatian_modal_and_header_button():
    template = (ROOT / "templates" / "dashboard" / "employees" / "movement_status.html").read_text(encoding="utf-8")
    js = (ROOT / "static" / "js" / "employee_movement_status.js").read_text(encoding="utf-8")
    css = (ROOT / "static" / "css" / "employee_movement_status.css").read_text(encoding="utf-8")

    # 1. Inline alert is removed from Employee Exit panel body
    exit_panel_snippet = template.split('id="movement-parent-panel-resign"')[1].split('</section>')[0]
    assert 'class="movement-operational-alert"' not in exit_panel_snippet

    # 2. Header button "!" (icon !) aligned right in .tso-actions
    assert 'data-resignation-info-trigger' in exit_panel_snippet
    assert 'class="resignation-info-btn"' in exit_panel_snippet
    assert 'resignation-info-btn__icon' in exit_panel_snippet
    assert '!' in exit_panel_snippet
    assert 'title="Perhatian"' in exit_panel_snippet

    # 3. Modal exists with title and guidance
    assert 'data-resignation-info-modal' in template
    assert 'resignation-info-panel' in template
    assert 'id="resignation-info-title"' in template
    assert 'data-resignation-info-close' in template
    assert 'Gunakan <strong>Rehire</strong> untuk mengaktifkan kembali Employee yang telah keluar.' in template

    # 4. JS handles open/close modal, backdrop click, Escape key
    assert 'const resignationInfoModal = root.querySelector("[data-resignation-info-modal]");' in js
    assert 'const resignationInfoTrigger = root.querySelector("[data-resignation-info-trigger]");' in js
    assert 'openResignationInfo' in js
    assert 'closeResignationInfo' in js
    assert 'resignationInfoTrigger?.addEventListener("click", openResignationInfo);' in js
    assert 'resignationInfoModal?.addEventListener("click"' in js

    # 5. CSS styling
    assert '.resignation-info-btn' in css
    assert '.resignation-info-panel' in css
    assert '.resignation-info-callout' in css


