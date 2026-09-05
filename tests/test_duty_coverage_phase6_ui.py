from __future__ import annotations

import sqlite3
from pathlib import Path

import app as presensi
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app
from tests.test_duty_coverage_phase2_candidates import _prepare_phase2
from tests.test_duty_coverage_phase3_planned import (
    _create_from_leave,
    _enable_phase3,
    _insert_absent_leave,
)
from tests.test_duty_coverage_phase4_apply import _setup_approved
from tests.test_duty_coverage_phase5_emergency import _create_emergency


def test_phase6_operational_launchers_load_duty_coverage_global_switch():
    root = Path(presensi.__file__).resolve().parent
    for relative_path in (
        "scripts/run-dev.sh",
        "scripts/run-flask.sh",
        "scripts/run-dev.cmd",
        "scripts/run-flask.cmd",
    ):
        source = (root / relative_path).read_text(encoding="utf-8")
        assert "DUTY_COVERAGE_ENABLED" in source


def test_phase6_dialog_cancel_controls_bypass_required_field_validation():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/_duty_coverage_workspace.html").read_text(
        encoding="utf-8"
    )
    script = (root / "static/js/duty_coverage_phase6.js").read_text(
        encoding="utf-8"
    )

    assert template.count('type="button" data-dc-close-dialog') == 4
    assert 'event.target.closest("[data-dc-close-dialog]")' in script
    assert 'event.target === dialog' in script
    assert 'dialog.close("cancel")' in script


def test_roster_child_tabs_and_global_replacement_label_follow_workspace_contract(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _prepare_phase2(db_path, context, create_case=False)
    _enable_phase3(application, tenant_a)

    with application.test_client() as client:
        _login(client, context, role="hr_superadmin")
        response = client.get("/dashboard/admin/rosters?month=2026-08")
        legacy = client.get(
            "/dashboard/admin/rosters?roster_tab=list&month=2026-08"
        )
        copy_child = client.get(
            "/dashboard/admin/rosters?roster_tab=daily&daily_view=copy&month=2026-08"
        )
        import_legacy = client.get(
            "/dashboard/admin/rosters?roster_tab=import&month=2026-08"
        )

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert ">Roster Harian</span>" in body
    parent_nav = body.split('aria-label="Work Schedule Workspace Tabs"', 1)[1].split("</nav>", 1)[0]
    parent_tabs = [
        ">Roster Harian</span>",
        ">Rotasi &amp; Regu</span>",
        ">Lock Roster</span>",
        ">Penggantian</span>",
    ]
    assert [parent_nav.index(label) for label in parent_tabs] == sorted(
        parent_nav.index(label) for label in parent_tabs
    )
    assert ">Salin Roster</span>" not in parent_nav
    assert ">Import Roster</span>" not in parent_nav
    daily_nav = body.split('aria-label="Roster Harian Child Tabs"', 1)[1].split("</nav>", 1)[0]
    daily_tabs = [">Daftar Roster</span>"]
    assert [daily_nav.index(label) for label in daily_tabs] == sorted(
        daily_nav.index(label) for label in daily_tabs
    )
    assert 'daily_view=list' in daily_nav
    assert 'daily_view=copy' not in daily_nav
    assert 'data-roster-select-toggle' in body
    assert 'daily_view=import' not in daily_nav
    assert 'data-modal-open="rosterImportModal"' in body
    assert daily_nav.index("active") < daily_nav.index(">Daftar Roster</span>")
    assert ">Penggantian</span>" in body
    assert "roster_tab=duty-coverage" in body
    assert body.index('aria-label="Roster Harian Child Tabs"') < body.index(
        '<section class="card roster-list-panel">'
    )
    assert body.index('<section class="card roster-list-panel">') < body.index(
        '<section class="roster-daily-editor" data-roster-form'
    )
    assert body.count('<section class="card roster-list-panel">') == 1
    assert '<div class="table-wrap roster-list-table">' in body
    assert body.index("roster-list-filter-grid") < body.index(
        '<div class="table-wrap roster-list-table">'
    )
    assert "{{ rosters|length }}" not in body
    assert " roster</span>" in body
    assert ">Apply</button>" in body
    assert "Daftar Roster" in body
    assert "Periksa kesiapan lalu lock roster untuk operasional" in body
    assert "Belum di-lock" in body
    assert "Sumber · Roster Harian" in body

    legacy_body = legacy.get_data(as_text=True)
    assert legacy.status_code == 200
    assert "data-roster-form" in legacy_body
    assert "roster-list-panel" in legacy_body
    assert "roster-list-table" in legacy_body
    assert copy_child.status_code == 200
    assert "data-roster-form" in copy_child.get_data(as_text=True)
    assert "data-roster-copy" in copy_child.get_data(as_text=True)
    assert '<section class="card roster-list-panel">' in copy_child.get_data(as_text=True)
    assert import_legacy.status_code == 200
    assert "data-roster-form" in import_legacy.get_data(as_text=True)
    assert 'data-open-on-load="true"' in import_legacy.get_data(as_text=True)
    assert "data-roster-import" in import_legacy.get_data(as_text=True)


def test_phase6_workspace_is_feature_and_permission_gated_and_case_list_is_presentable(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _prepare_phase2(db_path, context, create_case=False)

    with application.test_client() as client:
        _login(client, context)
        disabled = client.get(
            "/dashboard/admin/rosters?roster_tab=duty-coverage&month=2026-08"
        )
        assert disabled.status_code == 200
        assert b'data-duty-coverage-root' not in disabled.data

    _enable_phase3(application, tenant_a)
    with application.test_client() as client:
        _login(client, context)
        created = _create_emergency(client, context, request_suffix="phase6-ui")
        page = client.get(
            "/dashboard/admin/rosters?roster_tab=duty-coverage&month=2026-08"
        )
        assert page.status_code == 200
        assert b'data-duty-coverage-root' in page.data
        assert b'Perlu Ditangani' in page.data
        assert b'Sedang Diproses' in page.data
        assert b'Riwayat' in page.data
        assert b'duty_coverage_phase6.js' in page.data
        assert b'duty_coverage_phase6.css' in page.data

        listing = client.get("/dashboard/admin/rosters/duty-coverage/cases")
        row = next(
            item
            for item in listing.get_json()["data"]["cases"]
            if item["case_key"] == created["case_key"]
        )
        assert row["absent_employee_name"] == "Absent A"
        assert row["site_name"] == "Duty Site A"
        assert row["shift_name"] == "Duty Shift A"


def test_phase6_leave_approval_returns_roster_owned_cta_without_creating_case(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _prepare_phase2(db_path, context, create_case=False)
    conn = sqlite3.connect(db_path)
    leave_id = _insert_absent_leave(conn, context, status="pending")
    conn.execute(
        "UPDATE users SET client_id = ?, site_id = ? WHERE id = ?",
        (context["client_id"], context["site_id"], context["manager_id"]),
    )
    conn.commit()
    conn.close()
    _enable_phase3(application, tenant_a)

    with application.test_client() as client:
        _login(client, context, role="hr_superadmin")
        response = client.post(
            "/api/leave/approve",
            json={"id": leave_id, "action": "approve", "note": "Coverage diperlukan."},
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        assert response.status_code == 200, response.get_json()
        payload = response.get_json()
        assert payload["coverage_badge"] == "Perlu Pengganti"
        assert "roster_tab=duty-coverage" in payload["coverage_url"]
        assert f"leave_request_id={leave_id}" in payload["coverage_url"]

    conn = sqlite3.connect(db_path)
    assert conn.execute("SELECT COUNT(*) FROM duty_coverage_cases").fetchone()[0] == 0
    assert conn.execute(
        "SELECT status FROM leave_requests WHERE id = ?", (leave_id,)
    ).fetchone()[0] == "approved"
    conn.close()


def test_phase6_notification_failure_never_falsifies_successful_planned_apply(
    duty_coverage_app,
    monkeypatch,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case_key, approved, _, _ = _setup_approved(application, db_path, context)

    def fail_delivery(*_args, **_kwargs):
        raise RuntimeError("simulated notification outage")

    monkeypatch.setattr(presensi, "_send_notification", fail_delivery)
    with application.test_client() as client:
        _login(client, context)
        response = client.post(
            f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/planned/apply",
            json={
                "expected_revision": approved["case"]["revision"],
                "candidate_freshness_token": approved["candidate"]["freshness_token"],
                "request_key": "phase6-notification-failure-0001",
            },
            headers={
                "X-CSRF-Token": "duty-coverage-csrf",
                "X-Duty-Coverage-UI": "phase6",
            },
        )
        assert response.status_code == 200
        result = response.get_json()["data"]
        assert result["case"]["status"] == "APPLIED"
        assert result["notification_delivery"]["status"] == "partial_failure"
        assert result["notification_delivery"]["failed"] >= 1

    conn = sqlite3.connect(db_path)
    applied = conn.execute(
        "SELECT status, replacement_roster_id FROM duty_coverage_cases WHERE case_key = ?",
        (case_key,),
    ).fetchone()
    assert applied[0] == "APPLIED"
    assert int(applied[1]) > 0
    conn.close()
