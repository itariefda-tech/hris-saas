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
