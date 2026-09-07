from pathlib import Path

import app as presensi


def test_roster_readiness_details_are_restricted_to_owner_modal():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/admin_rosters.html").read_text(encoding="utf-8")
    source = (root / "app.py").read_text(encoding="utf-8")

    assert 'readiness_detail_visible=bool(user and user.role == "hr_superadmin")' in source
    assert '{% if readiness_detail_visible %}' in template
    assert 'id="rosterReadinessModal"' in template
    assert 'id="rosterLockModal"' in template
    assert 'data-open-on-load="{{ \'true\' if open_roster_lock else \'false\' }}"' in template
    assert 'row.lock_state == "published"' in template
    assert 'row.lock_state in ["locked_unpublished", "drifted"]' in template
    assert 'data-modal-open="rosterReadinessModal"' in template
    assert 'class="btn secondary roster-readiness-trigger' in template
    assert 'Informasi internal untuk pemilik Work Schedule.' in template
    assert "Hubungi pemilik Work Schedule untuk memeriksa kesiapan roster." in source
    assert ".roster-readiness-modal-card { width:min(1040px, calc(100vw - 32px)); }" in template
    assert "Belum siap di-lock" in template
    assert "Belum ada roster yang dapat di-lock" in template
    assert "Artinya, sistem tidak menemukan roster berstatus Scheduled" in template
    assert "Buka Roster Harian" in template


def test_finalization_page_compacts_coverage_and_publication_history():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/admin_rosters.html").read_text(encoding="utf-8")

    assert "sistem tidak membuat Attendance sintetis" not in template
    assert "roster-publication-header" in template
    assert "roster-panel-header" in template
    assert "roster-panel-header > .roster-readiness-trigger" in template
    assert "roster-publication-table" in template
    assert "<th>Periode</th><th>Scope</th><th>Data Tersimpan</th><th>Status Attendance</th><th>Publikasi</th><th>Aksi</th>" in template
    assert "roster-attendance-status" in template
    assert "roster-publication-actions" in template
    assert "checksum {{ item.source_checksum[:12] }}" not in template

def test_daily_roster_filter_panel_scopes_form_by_project_and_month():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/admin_rosters.html").read_text(encoding="utf-8")

    assert 'data-roster-daily-filter' in template
    assert 'id="roster-daily-project-filter" name="site_id" data-roster-project-filter aria-label="Pilih Project"' in template
    assert 'id="roster-create-month" type="month" name="month" value="{{ month_key }}" aria-label="Pilih bulan roster" required' in template
    assert 'Filter Roster Harian</h3>' not in template
    assert '<label class="label" for="roster-daily-project-filter">Project</label>' not in template
    assert '>Terapkan</button>' not in template
    daily_filter = template.split('data-roster-daily-filter', 1)[1].split('</form>', 1)[0]
    assert '>Reset</a>' not in daily_filter
    assert 'class="card roster-daily-filter-panel"' in template
    assert 'class="roster-daily-editor card" data-roster-form' in template
    assert '.roster-daily-filter-grid { display:grid; width:100%; grid-template-columns:minmax(0, 516px) 172px; justify-content:space-between;' in template
    assert '.roster-daily-filter-grid .form-row { display:block; width:100%; }' in template
    assert '.roster-daily-filter-grid .input { width:100%; min-width:0; }' in template
    assert 'Pilih Project untuk menampilkan form Roster Harian.' not in template
    assert 'class="roster-daily-form-fieldset"{% if not daily_project %} disabled{% endif %}' in template
    assert 'name="site_filter_id" value="{{ daily_project.id if daily_project else \'\' }}"' in template
    assert 'name="client_id" value="{{ daily_project.client_id if daily_project else \'\' }}"' in template
    assert 'id="roster-client-filter"' not in template
    assert 'id="roster-site-filter"' not in template
    assert 'id="roster-assignment" name="assignment_id" data-roster-employee-filter disabled required' in template
    assert '<label class="label" for="roster-assignment">Employee</label>' in template
    assert 'data-site-id="{{ item.site_id or \'\' }}"' in template
    assert 'const projectSelect = document.querySelector("[data-roster-project-filter]");' in template
    assert 'projectSelect.addEventListener("change", () => dailyFilter.requestSubmit());' in template
    assert 'month.addEventListener("change", () => dailyFilter.requestSubmit());' in template
    assert 'employeeSelect.disabled = bulk || !projectSelect.value || !month.value;' in template
