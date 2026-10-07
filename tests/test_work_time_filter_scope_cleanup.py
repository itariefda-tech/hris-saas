from __future__ import annotations

import pytest
import app as presensi
from tests.test_duty_coverage_phase1_foundation import duty_coverage_app


def test_work_time_review_and_reconciliation_no_redundant_client_site_filters(duty_coverage_app, monkeypatch):
    """
    Ensure 'Perlu Ditangani' (work-time-review) and 'Rekonsiliasi' (work-time-reconciliation)
    have no redundant client/site dropdowns in their sub-filter forms, but maintain hidden site_id
    and top project scope filter.
    """
    application, _db_path, contexts, tenant_id, _tenant_b = duty_coverage_app
    context = contexts[tenant_id]
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_a, **_k: None)
    monkeypatch.setattr(presensi, "_require_subscription_status", lambda *_a, **_k: None)
    monkeypatch.setattr(
        presensi,
        "_effective_permissions_for",
        lambda _user: {"view_attendance": True, "view_payroll": True},
    )
    monkeypatch.setattr(presensi, "_payroll_enabled", lambda _user: True)
    monkeypatch.setattr(presensi, "_is_pro", lambda _user: True)
    monkeypatch.setattr(
        presensi,
        "_current_user",
        lambda: presensi.User(
            id=context["manager_id"], email=context["manager_email"],
            role="hr_superadmin", name="Manager", tier="enterprise",
            tenant_id=tenant_id,
        ),
    )

    with application.test_client() as client:
        # 1. Perlu Ditangani (work_time_review)
        resp_review = client.get("/dashboard/admin/work-time-review?site_id=99")
        assert resp_review.status_code == 200
        html_review = resp_review.get_data(as_text=True)

        # Top project scope filter exists
        assert "work-time-project-filter" in html_review
        assert 'name="site_id"' in html_review

        # Sub-form data-wtex-filter-form does NOT have dropdowns for client or site
        assert '<select class="input" id="wtexClient"' not in html_review
        assert '<select class="input" id="wtexSite"' not in html_review
        # But DOES have hidden site_id input populated with site_id
        assert '<input type="hidden" name="site_id" value="99"' in html_review

        # 2. Rekonsiliasi (work_time_reconciliation)
        resp_recon = client.get("/dashboard/admin/work-time-reconciliation?site_id=99")
        assert resp_recon.status_code == 200
        html_recon = resp_recon.get_data(as_text=True)

        # Top project scope filter exists
        assert "work-time-project-filter" in html_recon
        assert 'name="site_id"' in html_recon

        # Sub-form data-wtrc-filter-form does NOT have dropdowns for client or site
        assert '<select class="input" id="wtrcClient"' not in html_recon
        assert '<select class="input" id="wtrcSite"' not in html_recon
        # But DOES have hidden site_id input populated with site_id
        assert '<input type="hidden" name="site_id" value="99"' in html_recon

