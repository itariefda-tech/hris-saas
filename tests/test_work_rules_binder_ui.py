from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_work_rules_is_an_hr_management_sidebar_child():
    sidebar = (ROOT / "templates/dashboard/_hr_management_sidebar_children.html").read_text(encoding="utf-8")

    assert 'title="Work Rules"' in sidebar
    assert '>Work Rules</span>' in sidebar
    assert sidebar.count('href="{{ url_for(\'admin.policies\'') == 1
    assert "tab='shift', shift_tab='shift-setup'" in sidebar
    assert "['admin.policies', 'admin.employee_capabilities']" in sidebar


def test_work_rules_parent_tabs_keep_combined_policies_and_schedule_setup_together():
    template = (ROOT / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")
    tabs = (ROOT / "templates/dashboard/_work_rules_parent_tabs.html").read_text(encoding="utf-8")

    for label in ("Policies", "Shift", "Break Time", "Holiday", "Employee Capability"):
        assert f">{label}</span>" in tabs
    assert tabs.index('>Shift</span>') < tabs.index('>Break Time</span>') < tabs.index('>Holiday</span>') < tabs.index('>Employee Capability</span>') < tabs.index('>Policies</span>')
    assert '>Leave Policy</span>' not in template
    assert 'aria-label="Work Rules Workspace Tabs"' in tabs
    assert '{% if not employee_capability_cutover_active and legacy_employee_policy_writes_enabled %}' in tabs
    assert '{% include "dashboard/_work_rules_parent_tabs.html" %}' in template
    assert ">Break Management</span>" not in template
    assert ">Shift Setup</span>" not in template
    assert ">Work Mode Setup</span>" not in template
    assert ">Holiday Calendar</span>" not in template
    assert 'work-rules-project-filter-panel' in template
    assert 'data-project-filter' in template


def test_attendance_and_leave_forms_render_in_the_same_policy_workspace():
    template = (ROOT / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")

    assert template.count('policy_child_tab in ["create", "list", "leave-policy"]') == 3
    assert template.index('id="attendance-policy"') < template.index('class="table table-wide policy-list-table"') < template.index('id="leave-policy-section"')
    assert 'id="policy-effective-preview"' in template
    assert 'id="leave-policy-create"' in template
    assert ">Daftar Policy</span>" not in template


def test_work_rules_parent_tabs_use_scrollable_binder_style():
    stylesheet = (ROOT / "static/css/dashboard.css").read_text(encoding="utf-8")

    assert ".tabs.hr-binder-tabs" in stylesheet
    assert "overflow-x:auto;" in stylesheet


def test_in_form_project_fields_are_hidden_across_work_rules_sections():
    admin_policies = (ROOT / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")
    holiday_panel = (ROOT / "templates/dashboard/_holiday_calendar_panel.html").read_text(encoding="utf-8")
    break_panel = (ROOT / "templates/dashboard/_break_management_panel.html").read_text(encoding="utf-8")
    scope_css = (ROOT / "static/css/policy_scope.css").read_text(encoding="utf-8")

    # Shift create form has hidden project field
    assert 'policy-scope-site-row" style="display:none;"><label class="label">Project</label><select class="input" name="site_id" data-shift-owner-site' in admin_policies

    # Attendance policy create form has hidden project field
    assert 'class="form-row policy-scope-site-row" style="display:none;"' in admin_policies
    assert 'id="policy-site" name="site_id"' in admin_policies

    # Leave policy create form has hidden project field
    assert 'id="leave-policy-site" name="site_id"' in admin_policies

    # Holiday calendar panel has hidden project field
    assert 'class="field-group policy-scope-site-row" style="display:none;"' in holiday_panel
    assert 'id="holidaySite" name="site_id"' in holiday_panel

    # Break management panel has hidden project field
    assert 'class="field-group policy-scope-site-row" style="display:none;"' in break_panel
    assert 'id="breakSite" name="site_id"' in break_panel

    # CSS enforces hidden display
    assert ".policy-scope-site-row" in scope_css
    assert "display: none !important;" in scope_css
