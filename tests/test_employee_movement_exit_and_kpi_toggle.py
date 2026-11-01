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
    # Requirement 1: modal card isi penjelasan autofit full width
    assert '.resignation-info-panel .movement-modal-body' in css
    assert 'display: block !important;' in css
    assert 'width: 100% !important;' in css


def test_employee_selects_show_only_name_without_nip():
    template = (ROOT / "templates" / "dashboard" / "employees" / "movement_status.html").read_text(encoding="utf-8")
    reprimand = (ROOT / "templates" / "dashboard" / "employees" / "_reprimand_panel.html").read_text(encoding="utf-8")

    # Requirement 2: Employee exit, list movement, and reprimand do not show NIP
    # Employee Exit:
    exit_snippet = template.split('data-resignation-employee')[1].split('</select>')[0]
    assert 'employee.directory_employee_number' not in exit_snippet
    assert '>{{ employee_name }}</option>' in exit_snippet

    # List movement:
    list_snippet = template.split('data-movement-filter-form')[1].split('</select>')[0]
    assert 'employee.directory_employee_number' not in list_snippet
    assert '>{{ option_name }}</option>' in list_snippet

    # Reprimand:
    rep_snippet = reprimand.split('class="reprimand-form"')[1].split('</select>')[0]
    assert 'employee.directory_employee_number' not in rep_snippet
    assert '>{{ employee.directory_full_name or employee.full_name or employee.name or \'-\' }}</option>' in rep_snippet


def test_shared_project_filter_scopes_employee_lists_on_movement_page(movement_phase4_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    # Insert client, sites, and two employees with assignments
    conn = presensi._db_connect()
    try:
        conn.execute("INSERT OR REPLACE INTO clients(id, tenant_id, name, address, office_email, office_phone, pic_name, pic_title, pic_phone, is_active) "
                     "VALUES(4401, 1, 'Client One', 'Jl Test', 'c1@test.local', '021', 'PIC', 'Manager', '081', 1)")
        conn.execute("INSERT OR REPLACE INTO sites(id, tenant_id, client_id, name, address, is_active, created_at) VALUES(5501, 1, 4401, 'Site Alpha', 'Addr A', 1, CURRENT_TIMESTAMP)")
        conn.execute("INSERT OR REPLACE INTO sites(id, tenant_id, client_id, name, address, is_active, created_at) VALUES(5502, 1, 4401, 'Site Beta', 'Addr B', 1, CURRENT_TIMESTAMP)")
        conn.execute("INSERT OR IGNORE INTO employees(id, tenant_id, nik, employee_number, name, full_name, email, no_hp, address, gender, status_nikah, is_active) "
                     "VALUES(9501, 1, 'NIK-501', 'EMP-501', 'Employee Alpha', 'Employee Alpha', 'alpha@test.local', '08501', 'Addr', 'male', 'single', 1)")
        conn.execute("INSERT OR IGNORE INTO employees(id, tenant_id, nik, employee_number, name, full_name, email, no_hp, address, gender, status_nikah, is_active) "
                     "VALUES(9502, 1, 'NIK-502', 'EMP-502', 'Employee Beta', 'Employee Beta', 'beta@test.local', '08502', 'Addr', 'male', 'single', 1)")
        conn.execute("INSERT OR REPLACE INTO assignments(employee_id, employee_user_id, tenant_id, client_id, site_id, job_title, start_date, status) "
                     "VALUES(9501, 941, 1, 4401, 5501, 'Guard Alpha', '2026-01-01', 'ACTIVE')")
        conn.execute("INSERT OR REPLACE INTO assignments(employee_id, employee_user_id, tenant_id, client_id, site_id, job_title, start_date, status) "
                     "VALUES(9502, 941, 1, 4401, 5502, 'Guard Beta', '2026-01-01', 'ACTIVE')")
        conn.commit()
    finally:
        conn.close()

    with flask_app.test_client() as client:
        _session_user(client)

        # 1. Unfiltered query: both employees appear
        all_resp = client.get("/dashboard/admin/employees/movement-status")
        assert all_resp.status_code == 200
        all_html = all_resp.get_data(as_text=True)
        assert 'Employee Alpha' in all_html
        assert 'Employee Beta' in all_html

        # 2. Filtered by Site Alpha: only Employee Alpha appears in employee selects
        alpha_resp = client.get("/dashboard/admin/employees/movement-status?site_id=5501")
        assert alpha_resp.status_code == 200
        alpha_html = alpha_resp.get_data(as_text=True)
        assert 'value="9501"' in alpha_html
        assert 'value="9502"' not in alpha_html

        # 3. Filtered by Site Beta: only Employee Beta appears in employee selects
        beta_resp = client.get("/dashboard/admin/employees/movement-status?site_id=5502")
        assert beta_resp.status_code == 200
        beta_html = beta_resp.get_data(as_text=True)
        assert 'value="9502"' in beta_html
        assert 'value="9501"' not in beta_html



