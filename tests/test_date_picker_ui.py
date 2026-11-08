from pathlib import Path


def test_assignment_and_policy_effective_dates_use_native_date_pickers():
    root = Path(__file__).resolve().parents[1]
    assignment = (root / "templates/dashboard/admin_assignments.html").read_text(
        encoding="utf-8"
    )
    capabilities = (root / "templates/dashboard/admin_employee_capabilities.html").read_text(
        encoding="utf-8"
    )

    assert 'id="assignment-start" type="date" name="start_date"' in assignment
    assert 'id="assignment-end" type="date" name="end_date"' in assignment
    assert 'id="capability-effective-from" type="date"' in capabilities
    assert 'id="capability-effective-to" type="date"' in capabilities
