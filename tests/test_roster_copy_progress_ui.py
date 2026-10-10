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
    assert 'setProgress(100, "Penyalinan roster berhasil. Pilih tanggal kosong lain untuk menyalin lagi, atau tutup modal.")' in template
    assert 'data-roster-copy-progress-dismiss' in template
    assert 'closeButton.addEventListener("click", reopenTarget)' in template
    assert 'let copyNeedsRefresh = false' in template
    assert 'copyNeedsRefresh = true' in template
    assert 'clearRosterCoverageUrl();\n      window.location.reload()' in template
    assert 'window.location.reload()' in template
    assert 'modal.dataset.modalLocked = "true"' in template


def test_roster_list_exposes_operational_fields_with_column_manager():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/admin_rosters.html").read_text(encoding="utf-8")
    table_markup = template.split('{% macro roster_table(rosters, table_label) %}', 1)[1].split('{% endmacro %}', 1)[0]

    for column in ('date', 'employee', 'job', 'shift', 'shift_code_time',
                   'work_mode', 'status', 'lock', 'source', 'notes',
                   'locked_at', 'created_at'):
        assert f'data-roster-column="{column}"' in table_markup
    for column in ('email', 'client', 'site', 'shift_code', 'shift_time',
                   'policy_version', 'policy_version_id', 'approver',
                   'updated_at', 'updated_by'):
        assert f'data-roster-column="{column}"' not in table_markup
    assert "('shift_code_time', 'Kode & Jam Shift')" in template
    assert 'attendance-cell-sub' not in table_markup
    assert 'roster-list-date' in table_markup
    assert 'roster-lock-action' in table_markup
    assert 'data-roster-column-manager' in template
    assert 'data-roster-column-option checked' in template
    assert 'data-roster-column-table' in table_markup
    assert ".roster-list-table table { width:max-content; min-width:100%; table-layout:auto; }" in template
    assert ".roster-list-table { max-width:100%; overflow-x:auto;" in template
    assert ".roster-list-table table { min-width:820px; }" in template
    assert 'id="rosterBulkStatus"' in template
    assert 'aria-describedby="rosterBulkStatus"' in template
    assert 'role="menu" aria-label="Aksi roster terpilih"' in template
    assert 'role="menuitem" data-roster-lock-selected' in template
    assert ".roster-list-table tbody td > strong { display:block; overflow:hidden; white-space:nowrap; text-overflow:ellipsis; }" in template
    assert '<label class="label" for="roster-period-month">Bulan</label>' in template
    assert 'id="roster-period-month" type="month" name="month"' in template
    assert 'id="roster-list-date-filter" type="date" name="list_date"' in template


def test_roster_copy_target_modal_uses_selected_rows():
    template = (Path(presensi.__file__).resolve().parent / "templates/dashboard/admin_rosters.html").read_text()
    assert 'id="rosterCopyTargetModal"' in template
    assert 'name="copy_mode" value="selected"' in template
    assert 'name="target_from" required' in template
    assert 'data-roster-select-toggle' in template
    assert 'data-roster-select-row' in template
    assert 'data-roster-copy-selected' in template
    assert 'aria-label="Pilih Banyak Roster (Bulk)"' in template
    assert 'data-roster-select-toggle-label>Bulk</span>' in template
    assert 'data-roster-lock-selected' in template
    assert 'data-roster-delete-selected' in template
    assert "url_for('admin.rosters_selected_action')" in template
    assert 'data-roster-selected-action-inputs' in template
    assert 'id="copy-employee-ids"' not in template


def test_bulk_shift_uses_daily_form_mode_and_employee_selection():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/admin_rosters.html").read_text(encoding="utf-8")
    form = template.split('<section class="roster-daily-editor card"', 1)[1].split('</section>', 1)[0]
    assert 'name="site_filter_id" value="{{ daily_project.id if daily_project else \'\' }}"' in form
    assert form.index('name="site_filter_id"') < form.index('id="roster-mode"') < form.index('id="roster-date"')
    assert 'id="roster-mode" type="hidden" name="roster_mode"' in form
    assert 'data-roster-mode-toggle' in form
    assert 'roster-mode-toggle__icon--employee' in form
    assert 'roster-mode-toggle__icon--bulk' in form
    assert 'id="roster-bulk-field" hidden' in form
    assert 'name="employee_ids"' in form
    assert 'id="roster-work-mode"' in form
    assert 'roster-bulk-schedule-grid' not in template


def test_roster_copy_async_success_returns_notification_and_workspace_redirect(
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
        "message": "Penyalinan roster berhasil. Silakan cek di Daftar Hasil Roster.",
        "processed": 6,
        "redirect_url": "/dashboard/admin/rosters?roster_tab=daily&list_month=2026-09&site_id=&month=2026-09",
    }


def test_roster_copy_async_conflict_returns_clear_retry_message(duty_coverage_app, monkeypatch):
    application, _, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]

    def reject_copy(_form, _actor):
        raise ValueError(
            "Penyalinan ditolak: tanggal target sudah memiliki roster pada "
            "2026-09-10 (Employee 100). Pilih tanggal target yang kosong."
        )

    monkeypatch.setattr(presensi, "_roster_copy_from_form", reject_copy)
    with application.test_client() as client:
        _login(client, context, role="hr_superadmin")
        response = client.post(
            "/dashboard/admin/rosters/copy",
            data={"month": "2026-09", "csrf_token": "duty-coverage-csrf"},
            headers={"X-Requested-With": "XMLHttpRequest"},
        )

    assert response.status_code == 400
    payload = response.get_json()
    assert payload["ok"] is False
    assert "tanggal target" in payload["message"]
    assert "tanggal target yang kosong" in payload["message"]
