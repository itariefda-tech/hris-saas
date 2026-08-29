from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_work_rules_is_an_hr_management_sidebar_child():
    sidebar = (ROOT / "templates/dashboard/_hr_management_sidebar_children.html").read_text(encoding="utf-8")

    assert '>Work Rules</a>' in sidebar
    assert sidebar.count('href="{{ url_for(\'admin.policies\'') == 1
    assert "hr_management_endpoint == 'admin.policies'" in sidebar


def test_work_rules_parent_tabs_keep_policies_and_schedule_setup_together():
    template = (ROOT / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")

    for label in ("Policies", "Shift", "Work Mode", "Holiday Calendar", "Leave Policy", "Break Time"):
        assert f">{label}</span>" in template
    assert 'aria-label="Work Rules Workspace Tabs"' in template
    assert template.count('class="tab-btn hr-binder-tab') == 6
    assert ">Break Management</span>" not in template
    assert ">Shift Setup</span>" not in template
    assert ">Work Mode Setup</span>" not in template


def test_policy_form_and_list_render_in_the_same_workspace_with_list_after_form():
    template = (ROOT / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")

    assert template.count('policy_child_tab in ["create", "list"]') == 2
    assert template.index('id="attendance-policy"') < template.index('class="table table-wide policy-list-table"')
    assert ">Daftar Policy</span>" not in template


def test_work_rules_parent_tabs_use_scrollable_binder_style():
    stylesheet = (ROOT / "static/css/dashboard.css").read_text(encoding="utf-8")

    assert ".tabs.hr-binder-tabs" in stylesheet
    assert "overflow-x:auto;" in stylesheet
