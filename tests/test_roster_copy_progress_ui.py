from pathlib import Path

import app as presensi
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app


def test_roster_copy_progress_ui_waits_for_server_confirmation():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/admin_rosters.html").read_text(encoding="utf-8")

    assert 'id="rosterCopyProgressModal"' in template
    assert 'aria-valuemax="100"' in template
    assert 'data-roster-copy-progress-fill' in template
    assert 'data-roster-copy-progress-value' in template
    assert 'headers: { "X-Requested-With": "XMLHttpRequest" }' in template
    assert "if (!response.ok || !payload.ok)" in template
    assert 'setProgress(100, "Penyalinan roster berhasil. Membuka Daftar Roster...")' in template
    assert "window.location.assign(payload.redirect_url)" in template
    assert 'modal.dataset.modalLocked = "true"' in template


def test_roster_list_compacts_status_and_source_metadata():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/admin_rosters.html").read_text(encoding="utf-8")

    assert ".roster-status { display:inline; padding:0;" in template
    assert ".roster-source-extra,\n  .roster-source-audit { display:none; }" in template
    assert 'class="attendance-cell-sub roster-source"' in template
    assert ".roster-list-table table { table-layout:fixed; min-width:1240px; }" in template
    assert ".roster-list-table th:nth-child(1), .roster-list-table td:nth-child(1) { width:25%; }" in template
    assert ".roster-list-table th:nth-child(4), .roster-list-table td:nth-child(4) { width:45%; }" in template
    assert ".roster-proof { display:flex; flex-wrap:wrap;" in template


def test_roster_copy_async_success_returns_notification_and_list_redirect(
    duty_coverage_app, monkeypatch
):
    application, _, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    monkeypatch.setattr(
        presensi,
        "_roster_copy_from_form",
        lambda _form, _actor: {
            "processed": 6,
            "error_count": 0,
            "errors": [],
            "target_from": "2026-09-07",
            "target_to": "2026-09-12",
        },
    )

    with application.test_client() as client:
        _login(client, context, role="hr_superadmin")
        response = client.post(
            "/dashboard/admin/rosters/copy",
            data={"month": "2026-09", "csrf_token": "duty-coverage-csrf"},
            headers={"X-Requested-With": "XMLHttpRequest"},
        )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload == {
        "ok": True,
        "message": "Penyalinan roster berhasil. Silakan cek di Daftar Roster.",
        "processed": 6,
        "redirect_url": "/dashboard/admin/rosters?roster_tab=daily&daily_view=list&month=2026-09",
    }
