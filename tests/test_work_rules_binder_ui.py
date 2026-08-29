from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_work_rules_is_the_single_visible_hr_parent_for_policies_and_schedule_rules():
    binder = (ROOT / "templates/dashboard/_hr_management_tabs.html").read_text(encoding="utf-8")

    assert ">Work Rules</span>" in binder
    assert binder.count('href="{{ url_for(\'admin.policies\'') == 1
    assert "hr_management_active in ['policies', 'shift', 'work_rules']" in binder


def test_work_rules_child_tabs_keep_policies_and_schedule_setup_together():
    template = (ROOT / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")

    for label in ("Policies", "Shift", "Work Mode", "Holiday Calendar", "Leave Policy", "Break Time"):
        assert f">{label}</span>" in template
    assert ">Break Management</span>" not in template
    assert ">Shift Setup</span>" not in template
    assert ">Work Mode Setup</span>" not in template


def test_policy_form_and_list_render_in_the_same_workspace_with_list_after_form():
    template = (ROOT / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")

    assert template.count('policy_child_tab in ["create", "list"]') == 2
    assert template.index('id="attendance-policy"') < template.index('class="table table-wide policy-list-table"')
    assert ">Daftar Policy</span>" not in template


def test_work_rules_child_tabs_stay_in_one_scrollable_row():
    stylesheet = (ROOT / "static/css/dashboard.css").read_text(encoding="utf-8")

    assert ".hr-management-child-tabs--compact.work-rules-child-tabs" in stylesheet
    assert "grid-template-columns:repeat(6, minmax(140px, 1fr));" in stylesheet
    assert "overflow-x:auto;" in stylesheet
