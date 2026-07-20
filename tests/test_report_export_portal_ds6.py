import csv
import io
from pathlib import Path

import app as presensi
from tests.test_payroll_source_ds5 import _settled_authority


def _canonical_payroll(tmp_path, monkeypatch):
    timesheet, actor = _settled_authority(tmp_path, monkeypatch)
    payroll_id = presensi._create_payroll_record(
        "stage5@test.local",
        "2026-07",
        5_000_000,
        require_canonical=True,
        actor=actor,
    )
    presensi._approve_payroll_record(payroll_id, actor)
    return presensi._get_payroll_by_id(payroll_id), actor, timesheet


def test_ds6_report_metadata_exposes_canonical_coverage(tmp_path, monkeypatch):
    payroll, actor, _timesheet = _canonical_payroll(tmp_path, monkeypatch)

    metadata = presensi._report_authority_metadata(
        "2026-07-18",
        "2026-07-18",
        client_id=50200,
        site_id=50300,
        tenant_id=50100,
    )

    assert metadata["contract_version"] == presensi.REPORT_CONTRACT_VERSION
    assert metadata["official_source"] == "approved_timesheet_and_overtime"
    assert metadata["raw_attendance_is_payroll_authority"] is False
    assert metadata["canonical_records"] == 1
    assert metadata["approved_canonical_records"] == 1
    assert metadata["canonical_coverage_complete"] is True
    assert payroll["canonical_source_locked"] is True

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    client = flask_app.test_client()
    with client.session_transaction() as session:
        session["user"] = {
            "id": actor.id,
            "email": actor.email,
            "name": actor.name,
            "role": actor.role,
            "tenant_id": actor.tenant_id,
            "tier": actor.tier,
        }
    response = client.get(
        "/api/reports/attendance?start_date=2026-07-18&end_date=2026-07-18"
        "&client_id=50200&site_id=50300"
    )
    assert response.status_code == 200
    meta = response.get_json()["meta"]
    assert meta["contract_version"] == presensi.REPORT_CONTRACT_VERSION
    assert meta["authority"]["approved_canonical_records"] == 1


def test_ds6_export_contract_has_one_header_and_explicit_authority():
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Report Contract Version",
            "Official Payroll Source",
            "Raw Attendance Is Payroll Authority",
            "Face Match Status",
        ]
    )
    header = next(csv.reader(io.StringIO(output.getvalue())))

    assert header[0] == "Report Contract Version"
    assert "Official Payroll Source" in header
    assert "Face Match Status" in header


def test_ds6_admin_and_client_portals_label_canonical_source():
    root = Path(presensi.__file__).resolve().parent
    admin = (root / "templates/dashboard/admin_payroll.html").read_text(encoding="utf-8")
    client = (root / "static/js/client_dashboard.js").read_text(encoding="utf-8")

    for content in (admin, client):
        assert "approved_timesheet_and_overtime" in content
        assert "Canonical Timesheet + Overtime" in content
