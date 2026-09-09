from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_employee_list_uses_scoped_column_widths_with_employee_name_expansion():
    template = (ROOT / "templates" / "dashboard" / "admin_employees.html").read_text(encoding="utf-8")
    styles = (ROOT / "static" / "css" / "dashboard.css").read_text(encoding="utf-8")

    assert 'class="table employee-list-table" data-column-selector-table' in template
    assert ".employee-list-table th:nth-child(1),\n.employee-list-table td:nth-child(1){\n  width:14%;" in styles
    assert ".employee-list-table th:nth-child(2),\n.employee-list-table td:nth-child(2){\n  width:26%;" in styles
    assert ".employee-list-table th:nth-child(3),\n.employee-list-table td:nth-child(3){\n  width:calc(22% + 4ch);" in styles
    assert ".employee-list-table th:nth-child(4),\n.employee-list-table td:nth-child(4){\n  width:calc(16% - 1ch);" in styles
    assert ".employee-list-table th:nth-child(5),\n.employee-list-table td:nth-child(5){\n  width:calc(16% - 2ch);" in styles
    assert ".employee-list-table th:nth-child(6),\n.employee-list-table td:nth-child(6){\n  width:calc(10% - 1ch);" in styles


def test_employee_list_gives_assignment_six_extra_characters_from_neighbor_columns():
    template = (ROOT / "templates" / "dashboard" / "admin_employees.html").read_text(encoding="utf-8")

    assert '[data-column-key="nip"] { width: calc(12% - 2ch);' in template
    assert '[data-column-key="name"] { width: 24%;' in template
    assert '[data-column-key="assignment"] { width: calc(10% + 6ch);' in template
    assert '[data-column-key="status"] { width: calc(8% - 2ch);' in template
