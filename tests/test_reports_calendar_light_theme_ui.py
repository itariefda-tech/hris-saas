from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi

ROOT = Path(__file__).resolve().parents[1]


def test_reports_css_conforms_to_modern_light_theme():
    css_content = (ROOT / "static" / "css" / "reports_workspace.css").read_text(encoding="utf-8")

    # Tokens & Light Mode Variables
    assert "--rep-primary: #2563eb;" in css_content
    assert "--rep-primary-gradient: linear-gradient(135deg, #2563eb, #1d4ed8);" in css_content
    assert "--rep-bg-surface: linear-gradient(145deg, #ffffff 0%, #f8fafc 100%);" in css_content
    assert "--rep-kpi-1: linear-gradient(90deg, #3b82f6, #60a5fa);" in css_content
    assert "--rep-kpi-green: linear-gradient(90deg, #10b981, #34d399);" in css_content

    # Uniform 16px Spacing
    assert "gap: 16px !important;" in css_content

    # Standalone Top Bar Nav & Decoupled Panels (persis Timesheet)
    assert ".reports-tabs-header" in css_content
    assert ".reports-top-nav-wrap" in css_content
    assert ".reports-top-nav" in css_content
    assert ".reports-parent-binder" in css_content
    assert ".reports-parent-binder__panel" in css_content
    assert ".reports-nav-btn" in css_content
    assert ".reports-nav-btn--dashboard" in css_content

    # Thematic Headers
    assert ".reports-panel-head" in css_content
    assert ".reports-panel-head--blue" in css_content
    assert ".reports-panel-head--indigo" in css_content
    assert ".reports-panel-head--purple" in css_content
    assert ".reports-panel-head--amber" in css_content

    # 4-Column KPI Cards
    assert ".reports-kpis" in css_content
    assert "grid-template-columns: repeat(4, minmax(0, 1fr))" in css_content
    assert ".reports-kpi" in css_content
    assert "border-radius: 16px" in css_content

    # Filter Toolbar & Tables
    assert ".reports-filter-toolbar" in css_content
    assert "height: 40px" in css_content
    assert "border-radius: 10px" in css_content
    assert ".reports-table-wrap" in css_content
    assert "border-radius: 14px" in css_content


def test_calendar_css_conforms_to_modern_light_theme():
    css_content = (ROOT / "static" / "css" / "calendar_workspace.css").read_text(encoding="utf-8")

    # Tokens & Light Mode Variables
    assert "--cal-primary: #2563eb;" in css_content
    assert "--cal-primary-gradient: linear-gradient(135deg, #2563eb, #1d4ed8);" in css_content
    assert "--cal-bg-surface: linear-gradient(145deg, #ffffff 0%, #f8fafc 100%);" in css_content
    assert "--cal-kpi-1: linear-gradient(90deg, #3b82f6, #60a5fa);" in css_content

    # Uniform 16px Spacing
    assert ".calendar-workspace-shell" in css_content
    assert "gap: 16px !important;" in css_content

    # Thematic Panel Head & Action Buttons
    assert ".calendar-panel-head" in css_content
    assert ".calendar-head-btn--purple" in css_content
    assert ".calendar-head-btn--emerald" in css_content
    assert ".calendar-head-btn--blue" in css_content

    # 4-Column KPIs
    assert ".calendar-kpis" in css_content
    assert "grid-template-columns: repeat(4, minmax(0, 1fr))" in css_content
    assert ".calendar-kpi" in css_content

    # Calendar Card, Days, and Cells
    assert ".calendar-card" in css_content
    assert ".calendar-day" in css_content
    assert ".calendar-item-mini" in css_content
    assert ".calendar-summary" in css_content
    assert ".calendar-summary-grid" in css_content


@pytest.fixture()
def reports_calendar_ui_db(tmp_path, monkeypatch):
    db_path = tmp_path / "reports_calendar_ui.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setattr(
        presensi,
        "_company_profile_onboarding_gate_denial",
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setattr(
        presensi,
        "_calendar_feature_enabled",
        lambda *_args, **_kwargs: True,
    )
    monkeypatch.setenv("FLASK_SECRET", "test-secret-reports-cal-ui")
    presensi._init_db()

    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            INSERT OR IGNORE INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (1, 'PT Antigravity Nusantara', 'antigravity-nusantara', 'outsourcing_workforce', 'active', CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO users (id, email, name, role, password_hash, is_active, tier, tenant_id, created_at)
            VALUES (1, 'hr.superadmin@test.local', 'HR Superadmin', 'hr_superadmin', 'hash', 1, 'enterprise', 1, CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO tenant_settings (
                tenant_id, timezone, locale, attendance_policy_json,
                payroll_policy_json, api_policy_json, module_preferences_json,
                company_profile_required, company_profile_completed, created_at, updated_at
            ) VALUES (1, 'Asia/Jakarta', 'id-ID', '{}', '{}', '{}', '{}', 0, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """
        )
        conn.commit()
    finally:
        conn.close()

    return db_path


def test_reports_page_renders_with_light_theme_elements(reports_calendar_ui_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {
                "id": 1,
                "email": "hr.superadmin@test.local",
                "name": "HR Superadmin",
                "role": "hr_superadmin",
                "tier": "enterprise",
                "tenant_id": 1,
            }
            session["csrf_token"] = "csrf-reports-cal-token"

        resp = client.get("/dashboard/admin/reports")
        assert resp.status_code == 200
        html = resp.get_data(as_text=True)

        # Dedicated Stylesheet & Shell
        assert "reports_workspace.css" in html
        assert 'class="reports-shell"' in html

        # Executive Top Nav Buttons & Decoupled Header
        assert "reports-tabs-header" in html
        assert "reports-parent-binder" in html
        assert "reports-top-nav" in html
        assert "reports-nav-btn--dashboard" in html

        # Thematic Decorative Header
        assert "reports-panel-head reports-panel-head--blue" in html
        assert "Reports Dashboard &amp; Analytics" in html or "Reports Dashboard & Analytics" in html

        # Filter Toolbar
        assert "reports-filter-toolbar" in html
        assert "reports-dashboard-filter-grid" in html

        # 4-Column KPI Summary Cards (IDs preserved for JS)
        assert 'id="summaryCards"' in html
        assert 'id="totalEmployees"' in html
        assert 'id="totalDays"' in html
        assert 'id="attendanceRate"' in html
        assert 'id="lateRate"' in html
        assert "reports-kpis" in html
        assert "reports-kpi--blue" in html
        assert "reports-kpi--green" in html

        # Table Wraps
        assert "reports-table-wrap" in html


def test_calendar_page_renders_with_light_theme_elements(reports_calendar_ui_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {
                "id": 1,
                "email": "hr.superadmin@test.local",
                "name": "HR Superadmin",
                "role": "hr_superadmin",
                "tier": "enterprise",
                "tenant_id": 1,
            }
            session["csrf_token"] = "csrf-reports-cal-token"

        resp = client.get("/dashboard/admin/calendar")
        assert resp.status_code == 200
        html = resp.get_data(as_text=True)

        # Dedicated Stylesheet & Shell
        assert "calendar_workspace.css" in html
        assert 'class="calendar-workspace-shell"' in html

        # Thematic Decorative Header & Action Buttons
        assert "calendar-panel-head" in html
        assert "Global Operational Calendar" in html
        assert "calendar-head-btn--purple" in html
        assert "calendar-head-btn--emerald" in html
        assert "calendar-head-btn--blue" in html

        # 4-Column KPIs
        assert "calendar-kpis" in html
        assert "calendar-kpi--blue" in html
        assert "calendar-kpi--green" in html
        assert "calendar-kpi--purple" in html
        assert "calendar-kpi--amber" in html

        # Month Card & Days Grid
        assert "calendar-card" in html
        assert "calendar-month-head" in html
        assert "calendar-month-title" in html
        assert "calendar-grid calendar-days" in html

        # Selected Date Summary Section
        assert "calendar-summary" in html
        assert "calendar-summary-grid" in html
