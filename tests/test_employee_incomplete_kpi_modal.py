from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_incomplete_employee_kpi_opens_a_detailable_modal():
    source = (ROOT / "templates/dashboard/admin_employees.html").read_text(encoding="utf-8")

    assert 'data-employee-incomplete-open' in source
    assert 'id="employee-incomplete-modal"' in source
    assert 'data-employee-incomplete-modal' in source
    assert 'employee.missing_required_fields|join' in source
    assert "url_for('admin.employees_detail', employee_id=employee.id, tab='employment', section='employment-detail')" in source
    assert '>Lengkapi</a>' in source
    assert 'data-employee-incomplete-close' in source


def test_employee_detail_uses_only_login_email_while_personal_email_api_remains_compatible():
    source = (ROOT / "static/js/employee_data_tab6_detail.js").read_text(encoding="utf-8")

    assert '["personal_email", "email"]' not in source
    assert '["Email Pribadi", personal.personal_email]' not in source
    assert 'work_email: "Email Login"' in source
    assert "Email Login digunakan untuk akses akun Employee dan status Perlu dilengkapi." not in source
    assert "Gunakan satu Email Login untuk akses akun Employee dan KPI kelengkapan." not in source
    assert "employee-login-email-guidance" not in source
    assert "href=\"?tab=employment&amp;section=employment-detail\"" not in source


def test_employee_route_loads_all_incomplete_records_for_the_kpi_modal():
    source = (ROOT / "app.py").read_text(encoding="utf-8")

    assert 'filters={"profile_completeness": "incomplete", "sort": "name", "direction": "asc"}' in source
    assert 'page=1, per_page=100, export_all=True,' in source
    assert 'incomplete_employees=incomplete_employees,' in source
