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

def test_work_schedule_starts_with_project_filter_and_payroll_period_matrix():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/admin_rosters.html").read_text(encoding="utf-8")

    assert 'data-roster-workspace-filter' in template
    assert 'class="card work-rules-project-filter-panel"' in template
    assert 'class="work-rules-project-filter-grid"' in template
    assert 'id="roster-daily-project-filter" name="site_id" data-roster-project-filter aria-label="Pilih Project" onchange="this.form.submit()"' in template
    assert '<label class="label" for="roster-daily-project-filter">Project</label>' in template
    daily_filter = template.split('data-roster-workspace-filter', 1)[1].split('</form>', 1)[0]
    assert '>Reset</a>' not in daily_filter
    assert 'name="period_start" value="{{ period_start }}"' in daily_filter
    assert 'type="month"' not in daily_filter
    assert '>Aplly</button>' not in daily_filter
    assert 'class="card roster-period-matrix-panel"' in template
    assert '<label class="label" for="roster-period-start">Tanggal Mulai</label>' in template
    assert 'id="roster-period-start" type="date" name="period_start" value="{{ period_start }}" aria-label="Tanggal mulai periode" required' in template
    assert 'data-roster-period-filter' in template
    assert 'reorderable=filters.site_id' in template
    assert 'data-matrix-row-move="up"' in (root / "templates/dashboard/_roster_matrix_table.html").read_text(encoding="utf-8")
    assert 'data-matrix-row-move="down"' in (root / "templates/dashboard/_roster_matrix_table.html").read_text(encoding="utf-8")
    assert 'class="roster-daily-editor card" data-roster-form' in template
    assert "css/policy_scope.css" in template
    assert '.roster-period-filter-bar { display:flex; align-items:flex-end; gap:16px; flex-wrap:wrap;' in template
    assert '.roster-period-filter-bar .input { width:100%; min-width:0; height:40px;' in template
    assert 'Pilih Project untuk menampilkan form Roster Harian.' not in template
    assert 'class="roster-daily-form-fieldset"{% if not daily_project %} disabled{% endif %}' in template
    assert 'name="site_filter_id" value="{{ daily_project.id if daily_project else \'\' }}"' in template
    assert 'name="client_id" value="{{ daily_project.client_id if daily_project else \'\' }}"' in template
    assert 'id="roster-client-filter"' not in template
    assert 'id="roster-site-filter"' not in template
    assert 'id="roster-assignment" name="assignment_id" data-roster-employee-filter{% if daily_roster_mode == \'bulk\' or not daily_project %} disabled{% endif %} required' in template
    assert '<label class="label" for="roster-assignment">Employee</label>' in template
    assert 'data-site-id="{{ item.site_id or \'\' }}"' in template
    assert 'const projectSelect = document.querySelector("[data-roster-project-filter]");' in template
    assert 'const monthValue = () => independentAuthoring' in template
    assert "document.getElementById('roster-date')?.value?.slice(0, 7)" in template
    assert ': periodStart?.value?.slice(0, 7)' in template
    assert 'employeeSelect.disabled = bulk || !projectSelected() || !selectedMonth;' in template
