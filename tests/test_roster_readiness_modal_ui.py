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
