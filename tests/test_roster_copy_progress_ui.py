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
    assert ".roster-list-table table { width:100%; table-layout:fixed; min-width:0; }" in template
    assert ".roster-list-table col:nth-child(1) { width:19%; }" in template
    assert ".roster-list-table col:nth-child(2) { width:31%; }" in template
    assert ".roster-list-table col:nth-child(3) { width:18%; }" in template
    assert ".roster-list-table col:nth-child(5) { width:88px; }" in template
    assert "<colgroup>" in template
    assert ".roster-proof { display:flex; flex-wrap:wrap;" in template
    assert '<label class="label" for="roster-month">Pilih Bulan</label>' in template
    assert 'class="input roster-month-picker" id="roster-month" type="month"' in template
    assert 'aria-label="Pilih bulan roster"' in template


def test_roster_copy_form_prioritizes_employee_and_groups_target_below_source_dates():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/admin_rosters.html").read_text(encoding="utf-8")

    assert ".roster-copy-form-grid { grid-template-columns:minmax(0, 2fr) repeat(2, minmax(0, 1fr)); }" in template
    assert ".roster-copy-employee { grid-row:span 2; }" in template
    assert ".roster-copy-target { grid-column:2 / -1; }" in template
    assert 'class="roster-holiday-form-grid roster-copy-form-grid"' in template
    assert 'class="form-row roster-copy-employee"' in template
    assert 'class="form-row roster-copy-target"' in template


def test_bulk_shift_groups_dates_and_mode_status_around_a_wide_pattern_field():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/admin_rosters.html").read_text(encoding="utf-8")

    assert ".roster-bulk-schedule-grid { grid-template-columns:minmax(160px, 1fr) minmax(0, 2fr) minmax(160px, 1fr); }" in template
    assert ".roster-bulk-date-from { grid-column:1; grid-row:1; }" in template
    assert ".roster-bulk-date-to { grid-column:1; grid-row:2; }" in template
    assert ".roster-bulk-pattern { grid-column:2; grid-row:1 / span 2; }" in template
    assert ".roster-bulk-work-mode { grid-column:3; grid-row:1; }" in template
    assert ".roster-bulk-status { grid-column:3; grid-row:2; }" in template
    assert 'class="form-row roster-bulk-date-from"' in template
    assert 'class="form-row roster-bulk-date-to"' in template
    assert 'class="form-row roster-bulk-pattern"' in template
    assert 'class="form-row roster-bulk-work-mode"' in template
    assert 'class="form-row roster-bulk-status"' in template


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
