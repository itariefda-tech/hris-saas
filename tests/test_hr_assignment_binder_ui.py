from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_hr_parent_binder_groups_pkwt_under_assignment():
    sidebar = (ROOT / "templates/dashboard/_hr_management_sidebar_children.html").read_text(encoding="utf-8")
    assignment = (ROOT / "templates/dashboard/admin_assignments.html").read_text(encoding="utf-8")

    assert 'aria-label="HR Management submenu"' in sidebar
    assert 'class="nav-child-link' in sidebar
    assert "url_for('admin.pkwt')" not in sidebar
    assert 'aria-label="Assignment Workspace Tabs"' in assignment
    assert assignment.count('class="tab-btn hr-binder-tab') == 3
    assert 'href="{{ url_for(\'admin.project_assignments\', site_id=project_context.site_id) if project_context else url_for(\'admin.assignments\', tab=\'assignment\') }}"' in assignment
    assert 'href="{{ url_for(\'admin.project_pkwt\', site_id=project_context.site_id) if project_context else url_for(\'admin.assignments\', tab=\'pkwt\') }}"' in assignment
    assert 'href="{{ url_for(\'admin.project_logistics\', site_id=project_context.site_id) if project_context else url_for(\'admin.assignments\', tab=\'logistics\') }}"' in assignment
    assert 'include "dashboard/_pkwt_assignment_workspace.html"' in assignment
    assert 'include "dashboard/_logistics_assignment_workspace.html"' in assignment


def test_assignment_workspace_places_create_before_list_and_removes_optional_hint():
    assignment = (ROOT / "templates/dashboard/admin_assignments.html").read_text(encoding="utf-8")

    assert "Pilih client untuk menampilkan assignment." not in assignment
    assert assignment.index('id="add-assignment"') < assignment.index('id="assignment-list"')
    assert "request.args.get('tab') or 'assignment'" in assignment
    assert 'Tambah Assignment</span>' not in assignment
    assert 'Daftar Assignment</span>' not in assignment


def test_assignment_form_uses_the_pkwt_grid_and_label_standard():
    assignment = (ROOT / "templates/dashboard/admin_assignments.html").read_text(encoding="utf-8")

    assert 'class="form-grid assignment-form-grid" id="assignment-create-form"' in assignment
    assert 'class="form-grid assignment-form-grid" method="post" action="{{ url_for(\'admin.assignments_update\', assignment_id=a.id, project_site_id=project_context.site_id if project_context else none) }}"' in assignment
    assert ".assignment-form-grid { grid-template-columns:repeat(4, minmax(0, 1fr)); gap:12px; }" in assignment
    assert ".assignment-form-grid .form-row { display:grid; grid-template-columns:1fr; gap:5px; align-items:normal; }" in assignment
    assert ".assignment-form-grid .form-row .label { font-size:12px; color:var(--muted); font-weight:700; }" in assignment


def test_pkwt_child_workspace_places_form_before_list():
    workspace = (ROOT / "templates/dashboard/_pkwt_assignment_workspace.html").read_text(encoding="utf-8")

    assert "Buat draft PKWT" in workspace
    assert "Daftar PKWT" in workspace
    assert workspace.index("Buat draft PKWT") < workspace.index("Daftar PKWT")
    assert 'data-pkwt-form' in workspace
    assert 'data-pkwt-rows' in workspace


def test_logistics_child_workspace_structure():
    workspace = (ROOT / "templates/dashboard/_logistics_assignment_workspace.html").read_text(encoding="utf-8")
    assert "project-kpis" not in workspace
    assert "project-kpi" not in workspace
    assert 'class="exec-card__icon' not in workspace
    assert "FORM CEKLIST PROSES KEPEGAWAIAN" in workspace
    assert "Daftar Form Ceklist Proses Kepegawaian" in workspace
    site_idx = workspace.index('name="site_id"')
    emp_idx = workspace.index('name="employee_id"')
    pos_idx = workspace.index('name="position_name"')
    assert site_idx < emp_idx < pos_idx
