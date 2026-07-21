from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as presensi
from tests.test_overtime_engine_ds4 import _prepare_ds4


def test_admin_timesheet_overtime_ui_is_available_in_hr_management(tmp_path, monkeypatch):
    _timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)
    monkeypatch.setattr(presensi, "_current_user", lambda: actor)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {"id": 0, "role": actor.role, "email": actor.email}
        timesheet_response = client.get("/dashboard/admin/timesheets")
        overtime_response = client.get("/dashboard/admin/overtime")
        legacy_response = client.get("/dashboard/admin/timesheet-overtime")

    assert timesheet_response.status_code == 200
    assert overtime_response.status_code == 200
    assert legacy_response.status_code == 302
    assert legacy_response.headers["Location"].endswith("/dashboard/admin/timesheets")
    timesheet_html = timesheet_response.get_data(as_text=True)
    overtime_html = overtime_response.get_data(as_text=True)
    assert 'data-workspace-mode="timesheet"' in timesheet_html
    assert 'data-workspace-mode="overtime"' in overtime_html
    assert "data-tso-generate-form" in timesheet_html
    assert '<form class="tso-form-grid" data-tso-policy-form>' not in timesheet_html
    assert '<form class="tso-form-grid" data-tso-policy-form>' in overtime_html
    assert "Generate Canonical Timesheet" not in overtime_html
    assert "/api/timesheets/generate" in timesheet_html
    assert "/api/overtime/requests" in overtime_html
    assert "/api/overtime/periods/" in overtime_html
    assert "Pilih Timesheet untuk melihat entry dan mengelola Overtime." not in timesheet_html
    assert "Pilih Timesheet untuk melihat entry dan mengelola Overtime." not in overtime_html
    assert '<aside class="tso-card" data-tso-detail hidden></aside>' in timesheet_html
    assert '<aside class="tso-card" data-tso-detail hidden></aside>' in overtime_html


def test_admin_timesheet_overtime_tab_and_contract_markers_exist():
    root = Path(presensi.__file__).resolve().parent
    tabs = (root / "templates/dashboard/_hr_management_tabs.html").read_text(encoding="utf-8")
    page = (root / "templates/dashboard/admin_timesheet_overtime.html").read_text(encoding="utf-8")

    assert "admin.timesheets" in tabs
    assert "admin.overtime" in tabs
    assert "Canonical Timesheet" in page
    assert "Overtime Policy" in page
    assert "Lock periode Overtime" in page
    assert ".tso-layout.has-detail" in page
    assert "detail.hidden = false" in page
