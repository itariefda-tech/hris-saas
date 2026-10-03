"""Independent P0 arithmetic and blockers, with synthetic data and no database."""
from copy import deepcopy
from decimal import Decimal, localcontext

import pytest

from scripts.payroll.gmi_p0_reference import (
    adjustment, cash_reference, evaluate_case, load_contract, loan_balance,
    money, monthly_component, payroll_calendar, quantity_component,
    reconciliation_report,
)
from services.payroll_components import proposed_gmi_components


@pytest.mark.parametrize("case", load_contract()["cases"], ids=lambda case: case["id"])
def test_golden_reference_expected_arithmetic_or_explicit_statutory_blocker(case):
    result = evaluate_case(case)
    assert result["reference_status"] == (
        "BLOCKED" if case["id"] in {"REC-07", "REC-08"} else "PASS"
    )
    assert result["missing_sources"]


def test_dictionary_covers_existing_contract_without_activating_it():
    pack = load_contract()
    definitions = {row["code"]: row for row in pack["components"]}
    assert len(definitions) == len(pack["components"]) == 27
    assert pack["synthetic_only"] and not pack["production_authorized"]
    for existing in proposed_gmi_components():
        row = definitions[existing.code]
        assert (row["runtime_category"], row["runtime_source"], row["locator"]) == (
            existing.category, existing.source, existing.source_locator
        )
        assert row["source_group"] in pack["source_requirements"]
        assert row["policy_ids"] == list(existing.policy_ids)
        assert row["state"] == "DRAFT_REFERENCE" and not row["runtime_activation_ready"]
        assert row["proposed_metadata"]["effective_from"] is None
        assert existing.state == "PROPOSED" and existing.activation_errors()
        assert existing.taxable_pph21 is None and existing.cash_payable is None


def test_report_never_turns_synthetic_match_into_real_reconciliation_or_final_pay():
    result = reconciliation_report()
    assert result["formula_gate"] == "BLOCKED"
    assert not result["production_authorized"] and not result["real_reconciliation_complete"]
    assert result["final_net_pay"] is None
    assert sum(case["reference_status"] == "PASS" for case in result["cases"]) == 8
    assert sum(case["reference_status"] == "BLOCKED" for case in result["cases"]) == 2
    for case in result["cases"]:
        assert case["reason"] == "UNKNOWN"
        assert case["workbook"] is None and case["corrected_statutory"] is None
        assert case["difference"] is None


@pytest.mark.parametrize("value", [True, 0.1, "NaN", "Infinity", "-Infinity", "-1", "n/a"])
def test_inexact_or_invalid_money_is_rejected(value):
    with pytest.raises(ValueError):
        money(value)


@pytest.mark.parametrize("year,month,scheme,expected", [
    (2027, 2, "CUTOFF_16_15", ("2027-01-16", "2027-02-15", "2027-02-28", "2027-02-26")),
    (2028, 2, "CUTOFF_16_15", ("2028-01-16", "2028-02-15", "2028-02-29", "2028-02-29")),
    (2026, 12, "CALENDAR_MONTH", ("2026-12-01", "2026-12-31", "2027-01-10", "2027-01-08")),
    (2027, 1, "CUTOFF_16_15", ("2026-12-16", "2027-01-15", "2027-01-30", "2027-01-29")),
])
def test_payday_calendar_handles_february_leap_and_year_boundaries(year, month, scheme, expected):
    result = payroll_calendar(year, month, scheme, [])
    assert tuple(result.values()) == expected


def test_explicit_bank_holiday_moves_payday_back_past_weekend():
    result = payroll_calendar(2026, 9, "CALENDAR_MONTH", ["2026-10-09"])
    assert result["planned_payday"] == "2026-10-08"
    with pytest.raises(ValueError, match="explicit_holiday_calendar_required"):
        payroll_calendar(2026, 9, "CALENDAR_MONTH", None)


@pytest.mark.parametrize("args", [(True, 9, "CALENDAR_MONTH", []),
                                 (2026, 9, "GUESS", []),
                                 (2026, 13, "CALENDAR_MONTH", []),
                                 (2026, 9, "CALENDAR_MONTH", ["20261009"])])
def test_ambiguous_calendar_inputs_blocked(args):
    with pytest.raises(ValueError):
        payroll_calendar(*args)


def monthly_inputs():
    return deepcopy(load_contract()["cases"][0]["inputs"])


def test_round_once_after_slices_and_ignore_ambient_decimal_precision():
    inputs = dict(period_start="2026-05-01", period_end="2026-05-03",
                  episodes=[dict(start="2026-05-01", end="2026-05-03")],
                  rate_slices=[dict(start=f"2026-05-0{i}", end=f"2026-05-0{i}",
                                    rate="1", unit="MONTHLY", version_ref=f"SYNTHETIC-{i}")
                               for i in (1, 2, 3)])
    with localcontext() as ctx:
        ctx.prec = 2
        result = monthly_component(**inputs)
    assert result["amount"] == "1"  # Rounding each 1/3 slice separately would give zero.
    assert result["eligible_days"] == 3


def test_leap_day_joiner_and_episode_outside_period():
    inputs = dict(period_start="2028-02-01", period_end="2028-02-29",
                  episodes=[dict(start="2028-02-29", end="2028-02-29")],
                  rate_slices=[dict(start="2028-02-01", end="2028-02-29",
                                    rate="2900000", unit="MONTHLY", version_ref="SYNTHETIC")])
    assert monthly_component(**inputs)["amount"] == "100000"
    inputs["episodes"] = [dict(start="2028-03-01", end="2028-03-10")]
    assert monthly_component(**inputs)["amount"] == "0"


def test_missing_employment_is_not_assumed_zero_entitlement():
    inputs = monthly_inputs()
    inputs["episodes"] = []
    with pytest.raises(ValueError, match="employment_episode_source_required"):
        monthly_component(**inputs)


@pytest.mark.parametrize("issue,error", [
    ("gap", "eligible_rate_gap"), ("overlap", "rate_slice_overlap"),
    ("episode_overlap", "employment_episode_overlap"), ("unit", "monthly_rate_unit_required"),
    ("reference", "source_reference_required"), ("outside", "rate_slice_outside_period"),
])
def test_rate_and_episode_authority_cannot_be_guessed(issue, error):
    inputs = monthly_inputs()
    if issue == "gap":
        inputs["rate_slices"][0]["end"] = "2026-09-14"
    elif issue == "overlap":
        inputs["rate_slices"].append(deepcopy(inputs["rate_slices"][0]))
    elif issue == "episode_overlap":
        inputs["episodes"].append(deepcopy(inputs["episodes"][0]))
    elif issue == "unit":
        inputs["rate_slices"][0]["unit"] = "DAY"
    elif issue == "reference":
        inputs["rate_slices"][0]["version_ref"] = ""
    elif issue == "outside":
        inputs["rate_slices"][0]["start"] = "2026-08-15"
    with pytest.raises(ValueError, match=error):
        monthly_component(**inputs)


def test_daily_pay_uses_supplied_payable_units_once():
    assert quantity_component("100000", "22", unit="DAY", rate_ref="SYNTHETIC-RATE",
                              time_ref="SYNTHETIC-TIMESHEET") == Decimal("2200000")
    # Monthly employment eligibility includes paid leave/off; unpaid pricing is separate.
    assert monthly_component(**monthly_inputs())["amount"] == "3100000"
    with pytest.raises(ValueError, match="component_requires_separate_policy"):
        cash_reference({"BASE": "2200000"}, {}, {"UNPAID_ABSENCE": "100000"}, [], "0")


def test_signed_adjustment_requires_type_and_reversal_lineage():
    assert adjustment("150000", kind="EARNING", source_ref="SYNTHETIC-ADJ") == Decimal("150000")
    assert adjustment("150000", kind="REVERSAL", source_ref="SYNTHETIC-REV",
                      original_ref="SYNTHETIC-ADJ") == Decimal("-150000")
    with pytest.raises(ValueError, match="source_reference_required"):
        adjustment("150000", kind="REVERSAL", source_ref="SYNTHETIC-REV")


def cash_inputs():
    return deepcopy(load_contract()["cases"][5]["inputs"])


def test_noncash_employer_cost_never_increases_employee_cash_or_deduction():
    result = cash_reference({"BASE": "3000000", "BACKPAY_CANDIDATE": "150000"},
                            {"JHT_EMPLOYER": "100000"}, {"LOAN": "250000"}, [], "50000")
    assert result["cash_gross"] == "3150000"
    assert result["employer_cost_preview"] == "3250000"
    assert result["remaining_payable_preview"] == "2850000"
    assert result["taxable_gross"] is None and result["final_net_pay"] is None
    with pytest.raises(ValueError, match="component_category_mismatch"):
        cash_reference({"JHT_EMPLOYER": "100000"}, {}, {}, [], "0")


def test_unknown_tax_prevents_net_and_payment_preview():
    result = cash_reference({"BASE": "3000000"}, {}, {}, [], None)
    assert result["net_entitlement_preview"] is None
    assert result["remaining_payable_preview"] is None
    assert result["final_net_pay"] is None


def test_wagely_allocation_does_not_change_cash_gross_or_get_deducted_twice():
    inputs = cash_inputs()
    inputs["earnings"] = {"BASE": "3000000"}
    inputs["allocations"][0].update(code="WAGELY", amount="500000")
    result = cash_reference(**inputs)
    assert result["cash_gross"] == result["net_entitlement_preview"] == "3000000"
    assert result["remaining_payable_preview"] == "2500000"
    inputs["deductions"]["WAGELY"] = "500000"
    with pytest.raises(ValueError, match="component_requires_separate_policy"):
        cash_reference(**inputs)


@pytest.mark.parametrize("issue,error", [
    ("same_allocation", "duplicate_settlement_allocation"),
    ("same_transaction", "duplicate_settlement_allocation"),
    ("over_obligation", "allocation_exceeds_or_conflicts_with_obligation"),
    ("over_net", "allocation_exceeds_net_entitlement"),
    ("missing_evidence", "source_reference_required"),
])
def test_settlement_requires_unique_bounded_allocation_and_evidence(issue, error):
    inputs = cash_inputs()
    row = inputs["allocations"][0]
    if issue in {"same_allocation", "same_transaction"}:
        second = deepcopy(row)
        if issue == "same_transaction":
            second["allocation_ref"] = "SYNTHETIC-ALLOCATION-2"
        inputs["allocations"].append(second)
    elif issue == "over_obligation":
        row["amount"] = "3000001"
    elif issue == "over_net":
        inputs["tax_preview"] = "1"
    elif issue == "missing_evidence":
        row["transaction_ref"] = ""
    with pytest.raises(ValueError, match=error):
        cash_reference(**inputs)


def test_negative_net_and_unrounded_component_require_review():
    with pytest.raises(ValueError, match="negative_net_requires_review"):
        cash_reference({"BASE": "100"}, {}, {"LOAN": "101"}, [], "0")
    with pytest.raises(ValueError, match="component_boundary_rounding_required"):
        cash_reference({"BASE": "100.5"}, {}, {}, [], "0")
    with pytest.raises(ValueError, match="component_requires_separate_policy"):
        cash_reference({"BASE": "100"}, {}, {"REG": "1"}, [], "0")


def test_installment_reversal_and_duplicate_do_not_fabricate_balance():
    inputs = deepcopy(load_contract()["cases"][8]["inputs"])
    assert loan_balance(**inputs) == Decimal("750000")
    inputs["seen_refs"] = [inputs["transaction_ref"]]
    with pytest.raises(ValueError, match="duplicate_ledger_transaction"):
        loan_balance(**inputs)
    inputs.update(seen_refs=[], balance="100", authorized_amount="101")
    with pytest.raises(ValueError, match="installment_exceeds_balance"):
        loan_balance(**inputs)
    inputs.update(action="REVERSAL", balance="750000", authorized_amount="250000",
                  original_ref="SYNTHETIC-ORIGINAL", original_amount="250000")
    assert loan_balance(**inputs) == Decimal("1000000")
    inputs["authorized_amount"] = "250001"
    with pytest.raises(ValueError, match="reversal_exceeds_original"):
        loan_balance(**inputs)
    # A fresh reversal ID cannot exceed the remaining amount of its original.
    inputs.update(authorized_amount="200000", reversed_amount="100000")
    with pytest.raises(ValueError, match="reversal_exceeds_original"):
        loan_balance(**inputs)
