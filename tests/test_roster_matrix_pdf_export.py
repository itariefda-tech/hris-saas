from pathlib import Path

import app as presensi
from services.roster_matrix_pdf import render_roster_matrix_pdf
from services.roster_matrix_service import build_roster_matrix
from tests.test_roster_selected_copy import _sources
from tests.test_shift_employee_canonical_r1b import r1b_db
from tests.test_shift_rotation_routes_rcr3a import _enable_http_actor, _login
from tests.test_shift_rotation_ui_rcr3b import _flask_app


def test_roster_matrix_pdf_renderer_uses_existing_matrix_content():
    assignments = [
        {"assignment_id": 1, "employee_user_id": 10, "employee_name": "Wahyu Adi", "job_title": "SO", "site_id": 91200},
        {"assignment_id": 2, "employee_user_id": 11, "employee_name": "Rifki H", "job_title": "SO", "site_id": 91200},
    ]
    rosters = [
        {"id": 1, "employee_user_id": 10, "site_id": 91200, "roster_date": "2026-09-01", "shift_code": "P", "shift_name": "Shift Pagi", "start_time": "07:00", "end_time": "15:00", "is_off_day": 0, "status": "scheduled"},
        {"id": 2, "employee_user_id": 10, "site_id": 91200, "roster_date": "2026-09-02", "shift_code": "O", "shift_name": "Libur", "is_off_day": 1, "status": "scheduled"},
        {"id": 3, "employee_user_id": 11, "site_id": 91200, "roster_date": "2026-09-01", "shift_code": "M", "shift_name": "Shift Malam", "start_time": "23:00", "end_time": "07:00", "is_off_day": 0, "status": "scheduled"},
    ]
    matrix = build_roster_matrix(rosters, assignments, month_key="2026-09", project_name="Project UAT")
    pdf = render_roster_matrix_pdf(
        matrix,
        company_name="PT. Grup Mitra Indonesia",
        logo_path=Path(presensi.__file__).resolve().parent / "static" / "img" / "00gmi_logo.gif",
    )

    assert pdf.startswith(b"%PDF-")
    assert len(pdf) > 4_000


def test_roster_matrix_pdf_endpoint_scope_and_ui(r1b_db):
    _sources()
    _enable_http_actor()
    app = _flask_app()

    assert presensi._permission_for_admin_endpoint("admin.rosters_matrix_export") == "manage_schedule"
    assert presensi._admin_endpoint_menu_key("admin.rosters_matrix_export") == "rosters"

    with app.test_client() as client:
        _login(client)
        missing_project = client.get("/dashboard/admin/rosters/matrix/export.pdf?period_start=2026-09-01")
        assert missing_project.status_code == 400

        invalid_period = client.get("/dashboard/admin/rosters/matrix/export.pdf?site_id=91200&period_start=not-a-date")
        assert invalid_period.status_code == 400

        denied_project = client.get("/dashboard/admin/rosters/matrix/export.pdf?site_id=999999&period_start=2026-09-01")
        assert denied_project.status_code == 404

        page = client.get("/dashboard/admin/rosters?roster_tab=daily&site_id=91200&period_start=2026-09-01")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert 'aria-label="Export Matriks Work Schedule ke PDF"' in html
        assert 'data-icon="export"' in html
        assert 'data-icon="pdf"' in html
        assert "<span>Export PDF</span>" not in html
        assert "/dashboard/admin/rosters/matrix/export.pdf?site_id=91200" in html

        response = client.get("/dashboard/admin/rosters/matrix/export.pdf?site_id=91200&period_start=2026-09-01")
        assert response.status_code == 200, response.get_data(as_text=True)
        assert response.mimetype == "application/pdf"
        assert response.data.startswith(b"%PDF-")
        assert "attachment;" in response.headers["Content-Disposition"]
        assert response.headers["Content-Disposition"].endswith(".pdf\"")
