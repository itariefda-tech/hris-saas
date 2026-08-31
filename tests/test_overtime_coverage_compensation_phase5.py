from __future__ import annotations

from pathlib import Path

import pytest

import app as presensi
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app
from tests.test_overtime_coverage_compensation_phase2 import (
    _apply_off_day_coverage,
    _create_policy,
    _persist_completed_attendance,
)
from tests.test_overtime_coverage_compensation_phase3 import (
    _approved_timesheet,
    _set_overtime_rate,
)
from tests.test_outsource_enterprise_playwright_smoke import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    _login_browser_context,
    sync_playwright,
)


def _api_post(client, url, payload):
    return client.post(
        url,
        json=payload,
        headers={"X-CSRF-Token": "duty-coverage-csrf"},
    )


def test_phase5_overtime_api_lists_policy_and_creates_tenant_scoped_coverage_draft(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_id, tenant_b = duty_coverage_app
    context = contexts[tenant_id]
    case_key, candidate = _apply_off_day_coverage(application, db_path, context)
    coverage_policy = _create_policy(context)
    _persist_completed_attendance(candidate, tenant_id)
    evidence = presensi._classify_overtime_coverage_extra_duty(
        tenant_id=tenant_id, case_key=case_key
    )["evidence"]
    _approved_timesheet(candidate, context)
    _set_overtime_rate(candidate, context)

    with application.test_client() as client:
        _login(client, context)
        parent_policies = client.get("/api/overtime/policies")
        coverage_policies = client.get("/api/overtime/coverage-policies")
        evidence_rows = client.get("/api/overtime/coverage-evidence")
        evidence_export = client.get("/api/overtime/coverage-evidence/export.csv")
        created = _api_post(
            client, "/api/overtime/coverage-candidates", {"evidence_id": evidence["id"]}
        )
        replay = _api_post(
            client, "/api/overtime/coverage-candidates", {"evidence_id": evidence["id"]}
        )
        submitted = _api_post(
            client,
            f"/api/overtime/requests/{created.get_json()['data']['id']}/submit",
            {},
        )
        scoped_requests = client.get(
            f"/api/overtime/requests?timesheet_id={created.get_json()['data']['timesheet_id']}"
        )
        _login(client, contexts[tenant_b])
        foreign_rows = client.get("/api/overtime/coverage-evidence")
        foreign_export = client.get("/api/overtime/coverage-evidence/export.csv")
        foreign_create = _api_post(
            client, "/api/overtime/coverage-candidates", {"evidence_id": evidence["id"]}
        )

    assert parent_policies.status_code == 200
    assert {row["id"] for row in parent_policies.get_json()["data"]} == {
        coverage_policy["overtime_policy_id"]
    }
    assert coverage_policies.status_code == 200
    assert coverage_policies.get_json()["data"][0]["id"] == coverage_policy["id"]
    assert evidence_rows.status_code == 200
    assert evidence_rows.get_json()["data"][0]["id"] == evidence["id"]
    assert evidence_rows.get_json()["data"][0]["replacement_employee_name"] == candidate["name"]
    assert evidence_export.status_code == 200
    assert case_key in evidence_export.get_data(as_text=True)
    assert candidate["name"] in evidence_export.get_data(as_text=True)
    assert created.status_code == 201
    assert created.get_json()["data"]["status"] == "draft"
    assert created.get_json()["data"]["source_type"] == "duty_coverage_full_shift"
    assert replay.status_code == 201
    assert replay.get_json()["data"]["id"] == created.get_json()["data"]["id"]
    assert submitted.status_code == 200
    assert scoped_requests.get_json()["data"][0]["allowed_actions"]["approve"] is False
    assert scoped_requests.get_json()["data"][0]["allowed_actions"]["reject"] is False
    assert foreign_rows.status_code == 200
    assert foreign_rows.get_json()["data"] == []
    assert foreign_export.status_code == 200
    assert case_key not in foreign_export.get_data(as_text=True)
    assert foreign_create.status_code == 403


def test_phase5_ui_contract_keeps_coverage_actions_in_overtime_owner():
    template = Path("templates/dashboard/admin_timesheet_overtime.html").read_text()
    duty_script = Path("static/js/duty_coverage_phase6.js").read_text()

    assert "data-tso-coverage-evidence" in template
    assert "/api/overtime/coverage-evidence" in template
    assert "/api/overtime/coverage-candidates" in template
    assert "Hari tambahan dari Penggantian" in template
    assert "data-tso-action-dialog" in template
    assert "Lanjut ke Overtime" in duty_script
    assert "/api/overtime/coverage-candidates" not in duty_script


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase5_browser_candidate_review_audit_reload_mobile_and_cross_tenant(
    duty_coverage_app, monkeypatch
):
    application, db_path, contexts, tenant_id, tenant_b = duty_coverage_app
    context = contexts[tenant_id]
    case_key, candidate = _apply_off_day_coverage(application, db_path, context)
    _create_policy(context)
    _persist_completed_attendance(candidate, tenant_id)
    evidence = presensi._classify_overtime_coverage_extra_duty(
        tenant_id=tenant_id, case_key=case_key
    )["evidence"]
    _approved_timesheet(candidate, context)
    _set_overtime_rate(candidate, context)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_a, **_k: None)
    monkeypatch.setattr(presensi, "_require_subscription_status", lambda *_a, **_k: None)
    conn = presensi._db_connect()
    try:
        conn.execute(
            "UPDATE users SET password_hash = ?, role = 'hr_superadmin' WHERE id IN (?, ?)",
            (
                presensi._generate_password_hash("secret123"),
                contexts[tenant_id]["manager_id"],
                contexts[tenant_b]["manager_id"],
            ),
        )
        conn.commit()
    finally:
        conn.close()
    port = _free_port()
    server = _ServerThread(application, port)
    server.start()
    base_url = f"http://127.0.0.1:{port}"
    page_errors = []
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            browser_context = browser.new_context(base_url=base_url, viewport={"width": 1440, "height": 1000})
            _login_browser_context(browser_context, base_url, context["manager_email"])
            page = browser_context.new_page()
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            page.goto(
                f"{base_url}/dashboard/admin/overtime?coverage_evidence_id={evidence['id']}",
                wait_until="networkidle",
            )
            evidence_card = page.locator(f'[data-coverage-evidence-id="{evidence["id"]}"]')
            evidence_card.get_by_text("Hari tambahan dari Penggantian").wait_for()
            assert "SO asal:" in evidence_card.inner_text()
            assert "SO pengganti:" in evidence_card.inner_text()
            assert page.evaluate("document.activeElement?.dataset?.coverageEvidenceId") == str(evidence["id"])

            evidence_card.locator('[data-tso-create-coverage]').click()
            dialog = page.locator('[data-tso-action-dialog]')
            assert dialog.get_attribute("aria-labelledby") == "tso-action-title"
            page.keyboard.press("Escape")
            evidence_card.locator('[data-tso-create-coverage]').click()
            with page.expect_response(lambda response: response.url.endswith("/api/overtime/coverage-candidates")) as create_response:
                dialog.locator('[data-tso-action-submit]').click()
            assert create_response.value.status == 201
            request_id = create_response.value.json()["data"]["id"]

            page.locator(f'[data-coverage-evidence-id="{evidence["id"]}"] [data-tso-open-request]').click()
            source_panel = page.locator('.tso-source-card').filter(has_text="Hari tambahan dari Penggantian")
            source_panel.get_by_text("SO pengganti:").wait_for()
            assert case_key in source_panel.inner_text()
            page.locator(f'[data-ot-action="submit"][data-id="{request_id}"]').click()
            with page.expect_response(lambda response: response.url.endswith(f"/api/overtime/requests/{request_id}/submit")) as submit_response:
                dialog.locator('[data-tso-action-submit]').click()
            assert submit_response.value.status == 200
            page.locator(f'[data-ot-action="approve"][data-id="{request_id}"]').click()
            with page.expect_response(lambda response: response.url.endswith(f"/api/overtime/requests/{request_id}/approve")) as approve_response:
                dialog.locator('[data-tso-action-submit]').click()
            assert approve_response.value.status == 200
            source_panel.filter(has_text="approved").wait_for()

            page.reload(wait_until="networkidle")
            persisted = page.locator(f'[data-coverage-evidence-id="{evidence["id"]}"]')
            persisted.filter(has_text="approved").wait_for()
            page.set_viewport_size({"width": 390, "height": 844})
            overflow = page.locator('[data-tso-coverage-evidence]').evaluate("""node => ({
                scrollWidth: node.scrollWidth, clientWidth: node.clientWidth,
                offenders: [...node.querySelectorAll('*')].filter(child => child.scrollWidth > child.clientWidth + 1).map(child => ({tag:child.tagName, cls:child.className, text:(child.textContent || '').trim().slice(0,80), scrollWidth:child.scrollWidth, clientWidth:child.clientWidth})).slice(0,10)
            })""")
            assert overflow["scrollWidth"] <= overflow["clientWidth"] + 1, overflow
            page.goto(f"{base_url}/dashboard/admin/timesheets", wait_until="networkidle")
            page.go_back(wait_until="networkidle")
            page.wait_for_url("**/dashboard/admin/", timeout=15000)
            assert page.url.rstrip("/").endswith("/dashboard/admin")
            page.goto(
                f"{base_url}/dashboard/admin/overtime?coverage_evidence_id={evidence['id']}",
                wait_until="networkidle",
            )
            page.locator(f'[data-coverage-evidence-id="{evidence["id"]}"]').filter(has_text="approved").wait_for()

            other_context = browser.new_context(base_url=base_url, viewport={"width": 390, "height": 844})
            _login_browser_context(other_context, base_url, contexts[tenant_b]["manager_email"])
            foreign_page = other_context.new_page()
            foreign_page.goto(f"{base_url}/dashboard/admin/overtime", wait_until="networkidle")
            assert foreign_page.locator('[data-coverage-evidence-id]').count() == 0
            export_response = other_context.request.get(f"{base_url}/api/overtime/coverage-evidence/export.csv")
            assert export_response.status == 200
            assert case_key not in export_response.text()
            other_context.close()
            browser_context.close()
            browser.close()
    finally:
        server.stop()
    assert page_errors == []
