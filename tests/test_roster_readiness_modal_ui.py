from pathlib import Path

import app as presensi


def test_roster_readiness_details_are_restricted_to_owner_modal():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/admin_rosters.html").read_text(encoding="utf-8")
    source = (root / "app.py").read_text(encoding="utf-8")

    assert 'readiness_detail_visible=bool(user and user.role == "hr_superadmin")' in source
    assert '{% if readiness_detail_visible %}' in template
    assert 'id="rosterReadinessModal"' in template
    assert 'data-modal-open="rosterReadinessModal"' in template
    assert 'class="btn secondary roster-readiness-trigger' in template
    assert 'Informasi internal untuk pemilik Work Schedule.' in template
    assert "Hubungi pemilik Work Schedule untuk memeriksa kesiapan roster." in source
    assert ".roster-readiness-modal-card { width:min(1040px, calc(100vw - 32px)); }" in template
    assert "Belum siap untuk difinalisasi" in template
    assert "Belum ada roster yang dapat difinalisasi" in template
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
