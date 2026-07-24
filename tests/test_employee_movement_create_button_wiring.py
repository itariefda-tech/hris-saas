from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from test_employee_movement_status_rehire_phase4 import _session_user, movement_phase4_db


ROOT = Path(__file__).resolve().parents[1]


def test_movement_page_has_three_parent_binder_tabs_and_owned_filters():
    template = (
        ROOT / "templates" / "dashboard" / "employees" / "movement_status.html"
    ).read_text(encoding="utf-8")

    assert 'data-movement-parent-binder' in template
    assert template.count("data-movement-parent-tab=") == 3
    assert 'data-movement-parent-tab="create"' in template
    assert 'data-movement-parent-tab="list"' in template
    assert 'data-movement-parent-tab="rehire"' in template
    assert 'data-movement-parent-panel="create"' in template
    assert 'data-movement-parent-panel="list"' in template
    assert 'data-movement-parent-panel="rehire"' in template
    assert 'id="movement-create-modal"' not in template
    assert 'data-movement-modal hidden' not in template
    assert "Back to Employee List" not in template
    filter_form = template.split("data-movement-filter-form", 1)[1].split("</form>", 1)[0]
    assert 'name="movement_section" value="list"' in filter_form
    assert 'data-movement-form' not in filter_form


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


def test_parent_binder_server_default_and_explicit_sections(movement_phase4_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_user(client)
        default_page = client.get("/dashboard/admin/employees/movement-status")
        list_page = client.get("/dashboard/admin/employees/movement-status?movement_section=list")
        rehire_page = client.get("/dashboard/admin/employees/movement-status?movement_section=rehire")

    assert default_page.status_code == 200
    assert 'data-active-tab="create"' in default_page.get_data(as_text=True)
    assert 'data-active-tab="list"' in list_page.get_data(as_text=True)
    assert 'data-active-tab="rehire"' in rehire_page.get_data(as_text=True)
