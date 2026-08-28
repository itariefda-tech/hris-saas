from pathlib import Path


def test_assignment_and_policy_effective_dates_use_native_date_pickers():
    root = Path(__file__).resolve().parents[1]
    assignment = (root / "templates/dashboard/admin_assignments.html").read_text(
        encoding="utf-8"
    )
    policies = (root / "templates/dashboard/admin_policies.html").read_text(
        encoding="utf-8"
    )

    assert 'id="assignment-start" type="date" name="start_date"' in assignment
    assert 'id="assignment-end" type="date" name="end_date"' in assignment
    assert 'id="policy-from" type="date" name="effective_from"' in policies
    assert 'id="policy-to" type="date" name="effective_to"' in policies
    assert 'id="leave-policy-from" type="date" name="effective_from"' in policies
    assert 'id="leave-policy-to" type="date" name="effective_to"' in policies
