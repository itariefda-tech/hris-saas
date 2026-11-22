from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi

ROOT = Path(__file__).resolve().parents[1]


def test_payroll_top_nav_bar_and_panel_separation():
    css_content = (ROOT / "static" / "css" / "payroll_workspace.css").read_text(encoding="utf-8")
    payroll_html = (ROOT / "templates" / "dashboard" / "admin_payroll.html").read_text(encoding="utf-8")

    # CSS verifies 16px gap
    assert "--payroll-panel-gap: 16px;" in css_content

    # CSS verifies standalone top-nav wrapper and binder-tabs
    assert ".payroll-tabs-header" in css_content
    assert ".payroll-top-nav-wrap" in css_content
    assert ".payroll-parent-tabs.hr-binder-tabs" in css_content
    assert "#gmiTabs .tab-btn.hr-binder-tab" in css_content
    assert "#gmiTabs .hr-binder-tab__index" in css_content
    assert "#gmiTabs .hr-binder-tab__label" in css_content

    # HTML template verifies top nav wrapper and binder tab buttons
    assert 'class="payroll-tabs-header payroll-top-nav-wrap"' in payroll_html
    assert 'class="tabs hr-binder-tabs payroll-parent-tabs payroll-top-nav payroll-cockpit-nav"' in payroll_html
    assert 'id="gmiTabs"' in payroll_html
    assert '<span class="hr-binder-tab__index">01</span>' in payroll_html
    assert ('<span class="hr-binder-tab__label">Setup Payroll</span>' in payroll_html or '<span class="hr-binder-tab__label">Mulai di sini</span>' in payroll_html)
    assert '<span class="hr-binder-tab__index">02</span>' in payroll_html
    assert ('<span class="hr-binder-tab__label">Analisa Data</span>' in payroll_html or '<span class="hr-binder-tab__label">Sumber Data</span>' in payroll_html or '<span class="hr-binder-tab__label">Setup Payroll</span>' in payroll_html)
    assert '<span class="hr-binder-tab__index">03</span>' in payroll_html
    assert ('<span class="hr-binder-tab__label">Records Existing</span>' in payroll_html or '<span class="hr-binder-tab__label">Analisa Data</span>' in payroll_html or '<span class="hr-binder-tab__label">Sumber Data</span>' in payroll_html)
    assert '<span class="hr-binder-tab__index">04</span>' in payroll_html
    assert ('<span class="hr-binder-tab__label">Pengaturan Existing</span>' in payroll_html or '<span class="hr-binder-tab__label">Records Existing</span>' in payroll_html)


def test_recruitment_admin_light_theme_conformance():
    css_content = (ROOT / "static" / "css" / "recruitment_admin.css").read_text(encoding="utf-8")
    recruitment_html = (ROOT / "templates" / "dashboard" / "admin_recruitment.html").read_text(encoding="utf-8")

    # CSS conformance
    assert "--recruitment-gap: 16px;" in css_content
    assert ".recruitment-workspace-shell" in css_content
    assert ".recruitment-kpis" in css_content
    assert "grid-template-columns: repeat(4, minmax(0, 1fr))" in css_content
    assert ".recruitment-kpi" in css_content
    assert ".recruitment-list-header" in css_content
    assert ".recruitment-filters" in css_content
    assert ".applicant-status" in css_content
    assert ".accept-switch" in css_content

    # HTML structure conformance
    assert 'class="recruitment-admin recruitment-workspace-shell"' in recruitment_html
    assert "recruitment-kpi recruitment-kpi--blue" in recruitment_html
    assert "recruitment-kpi recruitment-kpi--amber" in recruitment_html
    assert "recruitment-kpi recruitment-kpi--purple" in recruitment_html
    assert "recruitment-kpi recruitment-kpi--green" in recruitment_html
    assert 'data-recruitment-admin' in recruitment_html
    assert 'data-recruitment-detail' in recruitment_html
    assert 'data-recruitment-feedback' in recruitment_html


def test_barcode_qr_light_theme_conformance():
    css_content = (ROOT / "static" / "css" / "barcode_workspace.css").read_text(encoding="utf-8")
    qr_html = (ROOT / "templates" / "dashboard" / "admin_qr.html").read_text(encoding="utf-8")

    # CSS conformance
    assert "--qr-gap: 16px;" in css_content
    assert ".qr-workspace-shell" in css_content
    assert ".qr-kpis" in css_content
    assert "grid-template-columns: repeat(4, minmax(0, 1fr))" in css_content
    assert ".qr-kpi" in css_content
    assert ".qr-toggle" in css_content
    assert ".qr-toggle-btn" in css_content
    assert ".qr-canvas-wrap" in css_content

    # HTML structure conformance
    assert 'href="{{ url_for(\'static\', filename=\'css/barcode_workspace.css\') }}' in qr_html
    assert 'class="qr-workspace-shell"' in qr_html
    assert 'project_scope_filter' in qr_html
    assert 'id="qrSiteSelect"' in qr_html
    assert 'id="qrExpiry"' in qr_html
    assert 'id="qrRemaining"' in qr_html
    assert 'id="qrCanvas"' in qr_html
    assert 'id="qrStatus"' in qr_html
    assert 'id="btnRefreshQr"' in qr_html
    assert 'id="btnCopyQr"' in qr_html
    assert 'data-qr-action="IN"' in qr_html
    assert 'data-qr-action="OUT"' in qr_html


@pytest.fixture()
def ui_test_client(tmp_path, monkeypatch):
    db_path = tmp_path / "ui_test.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setattr(
        presensi,
        "_company_profile_onboarding_gate_denial",
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setenv("FLASK_SECRET", "test-secret-ui")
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
            session["csrf_token"] = "csrf-test-token"
        yield client


def test_qr_page_renders_with_new_light_theme(ui_test_client):
    response = ui_test_client.get("/dashboard/admin/qr")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "barcode_workspace.css" in html
    assert "qr-workspace-shell" in html
    assert "qr-scope-card" in html
    assert "qr-kpis" in html
    assert "qrCanvas" in html
    assert "btnRefreshQr" in html
    assert "btnCopyQr" in html


def test_recruitment_applications_page_renders_with_new_light_theme(ui_test_client):
    response = ui_test_client.get("/dashboard/admin/recruitment")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "recruitment_admin.css" in html
    assert "recruitment-workspace-shell" in html
    assert "recruitment-kpi--blue" in html
    assert "recruitment-kpi--green" in html
    assert "data-recruitment-admin" in html


def test_payroll_page_renders_with_new_light_theme(ui_test_client):
    response = ui_test_client.get("/dashboard/admin/payroll")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "payroll_workspace.css" in html
    assert "payroll-top-nav-wrap" in html
    assert "payroll-parent-tabs" in html
    assert "hr-binder-tab__index" in html
