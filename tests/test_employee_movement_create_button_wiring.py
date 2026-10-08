from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from test_employee_movement_status_rehire_phase4 import _session_user, movement_phase4_db


ROOT = Path(__file__).resolve().parents[1]


def test_movement_page_has_five_parent_binder_tabs_and_owned_filters():
    template = (
        ROOT / "templates" / "dashboard" / "employees" / "movement_status.html"
    ).read_text(encoding="utf-8")

    assert 'data-movement-parent-binder' in template
    assert template.count("data-movement-parent-tab=") == 5
    assert 'data-movement-parent-tab="create"' in template
    assert 'data-movement-parent-tab="list"' in template
    assert 'data-movement-parent-tab="reprimand"' in template
    assert 'data-movement-parent-tab="resign"' in template
    assert 'data-movement-parent-tab="rehire"' in template
    assert 'data-movement-parent-panel="create"' in template
    assert 'data-movement-parent-panel="list"' in template
    assert '{% include "dashboard/employees/_reprimand_panel.html" %}' in template
    assert 'data-movement-parent-panel="resign"' in template
    assert 'data-movement-parent-panel="rehire"' in template
    assert 'class="hr-binder-tab__index">03<' in template
    assert 'class="hr-binder-tab__index">04<' in template
    assert 'class="hr-binder-tab__index">05<' in template
    assert 'data-resignation-form' in template
    assert 'data-resignation-url-template' in template
    assert 'id="movement-create-modal"' not in template
    assert 'data-movement-modal hidden' not in template
    assert "Back to Employee List" not in template
    filter_form = template.split("data-movement-filter-form", 1)[1].split("</form>", 1)[0]
    assert 'name="movement_section" value="list"' in filter_form
    assert 'data-movement-form' not in filter_form
    assert 'class="movement-status-tabs"' not in template
    assert 'Pilih movement request' not in template
    assert '<dialog class="movement-detail-panel movement-detail-dialog" data-movement-detail-panel' in template
    assert 'Pilih rehire request' not in template
    assert '<dialog class="movement-detail-panel rehire-detail-dialog" data-rehire-detail-panel' in template
    assert 'movement-list-message' in template
    assert '.movement-detail-dialog:not([open]),\n.rehire-detail-dialog:not([open]) {\n  display: none;\n}' in (
        ROOT / "static" / "css" / "employee_movement_status.css"
    ).read_text(encoding="utf-8")


def test_create_movement_is_inline_and_parent_tab_controller_is_idempotent():
    script = (
        ROOT / "static" / "js" / "employee_movement_status.js"
    ).read_text(encoding="utf-8")

    assert 'root.querySelectorAll("[data-movement-parent-tab]")' in script
    assert "movementParentTabs.forEach" in script
    assert "const activateMovementParentTab" in script
    assert "const openMovementForm = (movement = null)" in script
    assert "document.body.appendChild(modal)" not in script
    assert 'document.querySelector("[data-movement-modal]")' not in script
    assert 'root.dataset.movementUiInitialized === "true"' in script
    assert 'root.dataset.movementUiReady = "true"' in script
    assert 'Form Create Movement gagal dibuka:' in script
    assert 'activateMovementParentTab("list")' in script
    assert 'data-movement-detail-close' in script
    assert 'detailPanel.showModal' in script
    assert 'rehireDetailPanel.showModal' in script
    assert 'const resignationForm = root.querySelector("[data-resignation-form]")' in script
    assert 'resignationUrlTemplate.replace("__EMPLOYEE_ID__"' in script
    assert 'activateMovementParentTab("list")' in script


def test_create_movement_form_uses_five_columns_with_two_column_reason_and_notes():
    template = (
        ROOT / "templates" / "dashboard" / "employees" / "movement_status.html"
    ).read_text(encoding="utf-8")
    sidebar = (ROOT / "templates" / "dashboard" / "base.html").read_text(encoding="utf-8")
    styles = (ROOT / "static" / "css" / "employee_movement_status.css").read_text(
        encoding="utf-8"
    )

    create_form = template.split("data-movement-form", 1)[1].split("</form>", 1)[0]
    assert '{% set heading = "Transaction HR Documents" %}' in template
    assert 'title="Data Pelamar"' in sidebar
    assert '<span class="nav-child-label nav-label">Data Pelamar</span>' in sidebar
    assert 'title="Transaction"' in sidebar
    assert '<span class="nav-child-label nav-label">Transaction</span>' in sidebar
    assert 'class="movement-reason-notes-grid"' in create_form
    assert '>{{ option_name }}</option>' in create_form
    assert "directory_employee_number or employee.employee_number or employee.nik" not in create_form
    assert "Shift dan work mode tetap dikelola melalui Employee Roster." not in create_form
    assert 'name="reason" rows="4"' in create_form
    assert 'name="notes" rows="4"' in create_form
    assert '.movement-form-card .movement-modal-body {\n  grid-template-columns: repeat(5, minmax(0, 1fr));\n}' in styles
    assert '.movement-reason-notes-grid {\n  display: grid;\n  grid-column: 1 / -1;\n  grid-template-columns: repeat(2, minmax(0, 1fr));\n  gap: 12px;\n}' in styles
    assert '.movement-reason-notes-grid textarea {\n  box-sizing: border-box;\n  height: 8.25rem;\n  resize: none;\n}' in styles
    assert '.movement-form-card .movement-contract-grid {\n  grid-template-columns: repeat(5, minmax(0, 1fr));\n}' in styles


def test_parent_binder_server_default_and_explicit_sections(movement_phase4_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_user(client)
        default_page = client.get("/dashboard/admin/employees/movement-status")
        list_page = client.get("/dashboard/admin/employees/movement-status?movement_section=list")
        resign_page = client.get("/dashboard/admin/employees/movement-status?movement_section=resign")
        exit_page = client.get("/dashboard/admin/employees/movement-status?movement_section=exit")
        rehire_page = client.get("/dashboard/admin/employees/movement-status?movement_section=rehire")

    assert default_page.status_code == 200
    assert 'data-active-tab="create"' in default_page.get_data(as_text=True)
    assert 'data-active-tab="list"' in list_page.get_data(as_text=True)
    assert 'data-active-tab="resign"' in resign_page.get_data(as_text=True)
    assert 'data-resignation-form' in resign_page.get_data(as_text=True)
    assert 'data-active-tab="resign"' in exit_page.get_data(as_text=True)
    assert '<span class="hr-binder-tab__label">Employee Exit</span>' in exit_page.get_data(as_text=True)
    assert 'data-active-tab="rehire"' in rehire_page.get_data(as_text=True)
