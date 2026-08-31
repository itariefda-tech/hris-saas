from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_incomplete_employee_kpi_opens_a_detailable_modal():
    source = (ROOT / "templates/dashboard/admin_employees.html").read_text(encoding="utf-8")

    assert 'data-employee-incomplete-open' in source
    assert 'id="employee-incomplete-modal"' in source
    assert 'data-employee-incomplete-modal' in source
    assert 'employee.missing_required_fields|join' in source
    assert "url_for('admin.employees_detail', employee_id=employee.id)" in source
    assert 'data-employee-incomplete-close' in source


def test_employee_route_loads_all_incomplete_records_for_the_kpi_modal():
    source = (ROOT / "app.py").read_text(encoding="utf-8")

    assert 'filters={"profile_completeness": "incomplete", "sort": "name", "direction": "asc"}' in source
    assert 'page=1, per_page=100, export_all=True,' in source
    assert 'incomplete_employees=incomplete_employees,' in source
