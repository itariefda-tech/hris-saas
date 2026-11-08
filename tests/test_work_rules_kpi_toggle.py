from pathlib import Path
import pytest
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi

ROOT = Path(__file__).resolve().parents[1]


def _session_user(client, *, user_id=940, email="admin@test.local", role="hr_superadmin"):
    with client.session_transaction() as sess:
        sess["user"] = {
            "id": user_id,
            "email": email,
            "role": role,
            "name": email,
            "tier": "enterprise",
            "tenant_id": 1,
        }
        sess["csrf_token"] = "csrf-work-rules-kpi-test"


def test_work_rules_parent_tabs_contains_kpi_toggle():
    tabs_template = (ROOT / "templates" / "dashboard" / "_work_rules_parent_tabs.html").read_text(encoding="utf-8")

    # Anti-flicker style & script
    assert "html.hide-work-rules-kpis .work-rules-kpis" in tabs_template
    assert "work_rules_kpi_state" in tabs_template

    # Button elements & identifiers matching organization pattern
    assert 'id="workRulesKpiToggleBtn"' in tabs_template
    assert 'class="work-rules-kpi-toggle-btn org-kpi-toggle-btn"' in tabs_template
    assert 'work-rules-kpi-toggle-btn__badge' in tabs_template
    assert 'org-kpi-toggle-btn__badge' in tabs_template
    assert 'work-rules-kpi-toggle-btn__status' in tabs_template
    assert 'org-kpi-toggle-btn__status' in tabs_template
    assert 'id="workRulesKpiToggleStatus">ON</span>' in tabs_template

    # Toggle handler
    assert "STORAGE_KEY = 'work_rules_kpi_state'" in tabs_template
    assert "hide-work-rules-kpis" in tabs_template


def test_work_rules_subpages_have_anti_flicker_head_tags():
    policies_template = (ROOT / "templates" / "dashboard" / "admin_policies.html").read_text(encoding="utf-8")
    capabilities_template = (ROOT / "templates" / "dashboard" / "admin_employee_capabilities.html").read_text(encoding="utf-8")

    for tmpl in (policies_template, capabilities_template):
        assert "html.hide-work-rules-kpis .work-rules-kpis" in tmpl
        assert "work_rules_kpi_state" in tmpl
        assert "hide-work-rules-kpis" in tmpl


def test_work_rules_all_subpages_have_work_rules_kpis_region():
    policies_template = (ROOT / "templates" / "dashboard" / "admin_policies.html").read_text(encoding="utf-8")
    holiday_template = (ROOT / "templates" / "dashboard" / "_holiday_calendar_panel.html").read_text(encoding="utf-8")
    break_template = (ROOT / "templates" / "dashboard" / "_break_management_panel.html").read_text(encoding="utf-8")
    capabilities_template = (ROOT / "templates" / "dashboard" / "admin_employee_capabilities.html").read_text(encoding="utf-8")

    # Shift sub-page
    assert 'class="work-rules-kpis" role="region" aria-label="Ringkasan Master Shift"' in policies_template
    # Holiday sub-page
    assert 'class="work-rules-kpis" role="region" aria-label="Ringkasan Kalender Holiday"' in holiday_template
    # Break Time sub-page
    assert 'class="work-rules-kpis" role="region" aria-label="Ringkasan Break Schedule"' in break_template
    # Employee Capability sub-page
    assert 'class="work-rules-kpis" role="region" aria-label="Ringkasan Employee Capability"' in capabilities_template


def test_work_rules_workspace_css_contains_kpi_toggle_tokens():
    css = (ROOT / "static" / "css" / "work_rules_workspace.css").read_text(encoding="utf-8")

    assert "html.hide-work-rules-kpis .work-rules-kpis" in css
    assert "display: none !important;" in css
    assert ".work-rules-kpi-toggle-btn" in css
    assert ".work-rules-kpi-toggle-btn__badge" in css
    assert ".work-rules-kpi-toggle-btn__status" in css
    assert '.work-rules-kpi-toggle-btn[data-state="on"]' in css
    assert '.work-rules-kpi-toggle-btn[data-state="off"]' in css
    assert 'html[data-theme="dark"] .work-rules-kpi-toggle-btn[data-state="on"]' in css
    assert 'html[data-theme="dark"] .work-rules-kpi-toggle-btn[data-state="off"]' in css


def test_work_rules_rendered_subpages_all_render_kpi_toggle(monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-work-rules-kpi")
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(
        presensi,
        "_current_user",
        lambda: presensi.User(
            id=1,
            email="admin@test.local",
            name="HR Superadmin",
            role="hr_superadmin",
            tier="enterprise",
            tenant_id=1,
            client_id=None,
            site_id=None,
            theme="light",
        )
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_user(client)

        # 1. Shift Sub-page
        resp_shift = client.get("/dashboard/admin/policies?tab=shift&shift_tab=shift-setup")
        assert resp_shift.status_code == 200
        shift_html = resp_shift.get_data(as_text=True)
        assert 'id="workRulesKpiToggleBtn"' in shift_html
        assert 'id="workRulesKpiToggleStatus">ON<' in shift_html
        assert 'class="work-rules-kpis"' in shift_html

        # 2. Break Time Sub-page
        resp_break = client.get("/dashboard/admin/policies?tab=policies&policy_child_tab=break-management")
        assert resp_break.status_code == 200
        break_html = resp_break.get_data(as_text=True)
        assert 'id="workRulesKpiToggleBtn"' in break_html
        assert 'id="workRulesKpiToggleStatus">ON<' in break_html
        assert 'class="work-rules-kpis"' in break_html

        # 3. Holiday Sub-page
        resp_holiday = client.get("/dashboard/admin/policies?tab=shift&shift_tab=holiday-calendar")
        assert resp_holiday.status_code == 200
        holiday_html = resp_holiday.get_data(as_text=True)
        assert 'id="workRulesKpiToggleBtn"' in holiday_html
        assert 'id="workRulesKpiToggleStatus">ON<' in holiday_html
        assert 'class="work-rules-kpis"' in holiday_html

        # 4. Employee Capability Sub-page
        resp_cap = client.get("/dashboard/admin/employee-capabilities")
        assert resp_cap.status_code == 200
        cap_html = resp_cap.get_data(as_text=True)
        assert 'id="workRulesKpiToggleBtn"' in cap_html
        assert 'id="workRulesKpiToggleStatus">ON<' in cap_html
        assert 'class="work-rules-kpis"' in cap_html
