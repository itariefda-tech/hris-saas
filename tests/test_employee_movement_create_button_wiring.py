from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_create_movement_button_has_direct_dialog_contract():
    template = (
        ROOT / "templates" / "dashboard" / "employees" / "movement_status.html"
    ).read_text(encoding="utf-8")

    assert 'data-movement-open-create aria-controls="movement-create-modal"' in template
    assert 'id="movement-create-modal" data-movement-modal' in template
    assert "Back to Employee List" not in template
    filter_form = template.split("data-movement-filter-form", 1)[1].split("</form>", 1)[0]
    assert "data-movement-open-create" not in filter_form


def test_create_movement_uses_direct_listener_and_body_level_overlay():
    script = (
        ROOT / "static" / "js" / "employee_movement_status.js"
    ).read_text(encoding="utf-8")

    assert 'root.querySelectorAll("[data-movement-open-create]")' in script
    assert "movementOpenButtons.forEach" in script
    assert "document.body.appendChild(modal)" in script
    assert 'document.querySelector("[data-movement-modal]")' in script
    assert 'root.dataset.movementUiInitialized === "true"' in script
    assert 'root.dataset.movementUiReady = "true"' in script
    assert 'Form Create Movement gagal dibuka:' in script
    assert 'event.target.closest("[data-movement-open-create]")' not in script
