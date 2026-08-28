from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_hr_parent_binder_groups_pkwt_under_assignment():
    binder = (ROOT / "templates/dashboard/_hr_management_tabs.html").read_text(encoding="utf-8")
    assignment = (ROOT / "templates/dashboard/admin_assignments.html").read_text(encoding="utf-8")

    assert "url_for('admin.pkwt')" not in binder
    assert 'href="{{ url_for(\'admin.assignments\', tab=\'assignment\') }}"' in assignment
    assert 'href="{{ url_for(\'admin.assignments\', tab=\'pkwt\') }}"' in assignment
    assert 'include "dashboard/_pkwt_assignment_workspace.html"' in assignment


def test_assignment_workspace_places_create_before_list_and_removes_optional_hint():
    assignment = (ROOT / "templates/dashboard/admin_assignments.html").read_text(encoding="utf-8")

    assert "Pilih client untuk menampilkan assignment." not in assignment
    assert assignment.index('id="add-assignment"') < assignment.index('id="assignment-list"')
    assert 'Tambah Assignment</span>' not in assignment
    assert 'Daftar Assignment</span>' not in assignment


def test_pkwt_child_workspace_places_form_before_list():
    workspace = (ROOT / "templates/dashboard/_pkwt_assignment_workspace.html").read_text(encoding="utf-8")

    assert "Buat draft PKWT" in workspace
    assert "Daftar PKWT" in workspace
    assert workspace.index("Buat draft PKWT") < workspace.index("Daftar PKWT")
    assert 'data-pkwt-form' in workspace
    assert 'data-pkwt-rows' in workspace
