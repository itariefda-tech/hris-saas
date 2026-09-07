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

def test_daily_roster_employee_picker_filters_by_client_and_site():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/admin_rosters.html").read_text(encoding="utf-8")

    assert 'id="roster-client-filter" data-roster-client-filter' in template
    assert 'id="roster-site-filter" data-roster-site-filter disabled' in template
    assert 'id="roster-assignment" name="assignment_id" data-roster-employee-filter disabled required' in template
    assert '<label class="label" for="roster-assignment">Employee</label>' in template
    assert 'data-client-id="{{ site.client_id or \'\' }}"' in template
    assert 'data-site-id="{{ item.site_id or \'\' }}"' in template
    assert 'filterOptions(siteSelect, "clientId", clientSelect.value);' in template
    assert 'filterOptions(employeeSelect, "siteId", siteSelect.value);' in template
    assert 'option.style.display = matches ? "" : "none";' in template
