"""Offline P0 design reference. No database, production imports, or payment output.

Synthetic inputs illustrate proposed nonstatutory rules, not approved GMI facts.
Run: python scripts/payroll/gmi_p0_reference.py
"""
from __future__ import annotations

import calendar
import json
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from pathlib import Path


PACK_PATH = Path(__file__).with_name("gmi_p0_contract.json")


def load_contract():
    return json.loads(PACK_PATH.read_text(encoding="utf-8"))


def money(value, *, signed=False):
    if isinstance(value, bool) or not isinstance(value, (str, int, Decimal)):
        raise ValueError("exact_decimal_required")
    try:
        amount = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError("invalid_money") from exc
    if not amount.is_finite() or (not signed and amount < 0):
        raise ValueError("invalid_money")
    return amount


def rounded(value):
    with localcontext() as ctx:
        ctx.prec = 28
        try:
            return money(value, signed=True).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        except InvalidOperation as exc:
            raise ValueError("money_out_of_reference_range") from exc


def iso_date(value):
    if not isinstance(value, str):
        raise ValueError("explicit_iso_date_required")
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError("explicit_iso_date_required")
    return parsed


def interval(start, end):
    first, last = iso_date(start), iso_date(end)
    if last < first or (last - first).days > 365:
        raise ValueError("invalid_reference_interval")
    return first, last


def dates_between(first, last):
    return {first + timedelta(days=i) for i in range((last - first).days + 1)}


def required_ref(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("source_reference_required")
    return value


def payroll_calendar(year, month, scheme, holidays):
    """Holiday list must be supplied explicitly; [] means synthetic weekends only."""
    if type(year) is not int or type(month) is not int or not 1900 <= year <= 9998:
        raise ValueError("explicit_year_month_required")
    first = date(year, month, 1)
    last = date(year, month, calendar.monthrange(year, month)[1])
    if scheme == "CUTOFF_16_15":
        previous = first - timedelta(days=1)
        start, end = previous.replace(day=16), first.replace(day=15)
        scheduled = first.replace(day=min(30, last.day))
    elif scheme == "CALENDAR_MONTH":
        start, end = first, last
        scheduled = (last + timedelta(days=1)).replace(day=10)
    else:
        raise ValueError("unsupported_payroll_scheme")
    if not isinstance(holidays, list):
        raise ValueError("explicit_holiday_calendar_required")
    closed = {iso_date(value) for value in holidays}
    adjusted = scheduled
    while adjusted.weekday() >= 5 or adjusted in closed:
        adjusted -= timedelta(days=1)
    return dict(period_start=start.isoformat(), period_end=end.isoformat(),
                scheduled_payday=scheduled.isoformat(), planned_payday=adjusted.isoformat())


def monthly_component(period_start, period_end, episodes, rate_slices):
    """One full-period denominator, inclusive episodes, exact rate coverage."""
    first, last = interval(period_start, period_end)
    if not isinstance(episodes, list) or not episodes:
        raise ValueError("employment_episode_source_required")
    if not isinstance(rate_slices, list):
        raise ValueError("explicit_rate_slices_required")
    period_days = dates_between(first, last)
    eligible = set()
    for episode in episodes:
        begin, end = interval(episode["start"], episode["end"])
        days = dates_between(max(first, begin), min(last, end))
        if eligible & days:
            raise ValueError("employment_episode_overlap")
        eligible |= days
    covered, trace = set(), []
    with localcontext() as ctx:
        ctx.prec = 28
        total = Decimal("0")
        for item in rate_slices:
            begin, end = interval(item["start"], item["end"])
            if begin < first or end > last:
                raise ValueError("rate_slice_outside_period")
            days = dates_between(begin, end)
            if covered & days:
                raise ValueError("rate_slice_overlap")
            covered |= days
            if item["unit"] != "MONTHLY":
                raise ValueError("monthly_rate_unit_required")
            required_ref(item["version_ref"])
            rate = money(item["rate"])
            count = len(days & eligible)
            raw = rate * count / len(period_days)
            total += raw
            trace.append(dict(version_ref=item["version_ref"], eligible_days=count,
                              denominator_days=len(period_days), unrounded_amount=str(raw)))
        if eligible - covered:
            raise ValueError("eligible_rate_gap")
        return dict(amount=str(rounded(total)), eligible_days=len(eligible),
                    denominator_days=len(period_days), slices=trace)


def quantity_component(rate, payable_units, *, unit, rate_ref, time_ref):
    if unit not in {"DAY", "SHIFT"}:
        raise ValueError("explicit_quantity_unit_required")
    required_ref(rate_ref)
    required_ref(time_ref)
    with localcontext() as ctx:
        ctx.prec = 28
        return rounded(money(rate) * money(payable_units))


def adjustment(amount, *, kind, source_ref, original_ref=None):
    required_ref(source_ref)
    value = money(amount)
    if kind == "EARNING":
        return rounded(value)
    if kind == "REVERSAL":
        required_ref(original_ref)
        return -rounded(value)
    raise ValueError("typed_adjustment_required")


def loan_balance(balance, authorized_amount, *, action, transaction_ref,
                 seen_refs, original_ref=None, original_amount=None, reversed_amount="0"):
    required_ref(transaction_ref)
    if transaction_ref in seen_refs:
        raise ValueError("duplicate_ledger_transaction")
    balance, amount = money(balance), money(authorized_amount)
    with localcontext() as ctx:
        ctx.prec = 28
        if action == "INSTALLMENT":
            if amount > balance:
                raise ValueError("installment_exceeds_balance")
            return balance - amount
        if action == "REVERSAL":
            required_ref(original_ref)
            original, already_reversed = money(original_amount), money(reversed_amount)
            if transaction_ref == original_ref or already_reversed > original or amount > original - already_reversed:
                raise ValueError("reversal_exceeds_original")
            return balance + amount
    raise ValueError("unsupported_ledger_action")


def cash_reference(earnings, employer_non_cash, deductions, allocations, tax_preview):
    """Preview only. tax_preview is synthetic supplied input, never calculated tax."""
    definitions = {row["code"]: row for row in load_contract()["components"]}

    def total(values, category, *, signed=False):
        amounts = []
        for code, value in values.items():
            if code not in definitions or definitions[code]["runtime_category"] != category:
                raise ValueError("component_category_mismatch")
            if code in {"WAGELY", "REG", "UNPAID_ABSENCE"}:
                raise ValueError("component_requires_separate_policy_or_allocation")
            allow_signed = signed and code in {"OTHER", "BACKPAY_CANDIDATE"}
            parsed = money(value, signed=allow_signed)
            if parsed != rounded(parsed):
                raise ValueError("component_boundary_rounding_required")
            amounts.append(parsed)
        return sum(amounts, Decimal("0"))

    with localcontext() as ctx:
        ctx.prec = 28
        gross = total(earnings, "EARNING", signed=True)
        employer = total(employer_non_cash, "EMPLOYER_CONTRIBUTION")
        employee = total(deductions, "DEDUCTION")
        tax = None if tax_preview is None else money(tax_preview, signed=True)
        if tax is not None and tax != rounded(tax):
            raise ValueError("component_boundary_rounding_required")
        net = None if tax is None else gross - employee - tax
        if gross < 0 or (net is not None and net < 0):
            raise ValueError("negative_net_requires_review")
        seen_ids, seen_transactions, obligations = set(), set(), {}
        settled = Decimal("0")
        for row in allocations:
            if row["code"] not in {"THR_OFFSET", "WAGELY"}:
                raise ValueError("unsupported_settlement_allocation")
            for key in ("allocation_ref", "transaction_ref", "obligation_ref"):
                required_ref(row[key])
            transaction = (row["transaction_ref"], row["obligation_ref"])
            if row["allocation_ref"] in seen_ids or transaction in seen_transactions:
                raise ValueError("duplicate_settlement_allocation")
            seen_ids.add(row["allocation_ref"])
            seen_transactions.add(transaction)
            amount, cap = money(row["amount"]), money(row["obligation_net"])
            if amount != rounded(amount) or cap != rounded(cap):
                raise ValueError("component_boundary_rounding_required")
            previous_cap, previous_amount = obligations.get(row["obligation_ref"], (cap, Decimal("0")))
            if cap != previous_cap or previous_amount + amount > cap:
                raise ValueError("allocation_exceeds_or_conflicts_with_obligation")
            obligations[row["obligation_ref"]] = (cap, previous_amount + amount)
            settled += amount
        if net is not None and settled > net:
            raise ValueError("allocation_exceeds_net_entitlement")
        return {
            "cash_gross": str(gross), "employer_contributions": str(employer),
            "employer_cost_preview": str(gross + employer),
            "employee_deductions": str(employee),
            "tax_withholding_preview": None if tax is None else str(tax),
            "net_entitlement_preview": None if net is None else str(net),
            "settled_allocations": str(settled),
            "remaining_payable_preview": None if net is None else str(net - settled),
            "taxable_gross": None, "final_net_pay": None,
        }


def evaluate_case(case):
    kind, inputs = case["kind"], case["inputs"]
    if kind == "STATUTORY_BLOCKER":
        if not case["missing_sources"]:
            raise ValueError("statutory_blocker_requires_missing_sources")
        return dict(reference_status="BLOCKED", actual=None,
                    missing_sources=case["missing_sources"])
    functions = {"MONTHLY": monthly_component, "CALENDAR": payroll_calendar,
                 "CASH": cash_reference, "LOAN": loan_balance}
    if kind not in functions:
        raise ValueError("unsupported_reference_case")
    try:
        actual = functions[kind](**inputs)
    except ValueError as exc:
        if case.get("expected_error") != str(exc):
            raise
        return dict(reference_status="PASS", actual={"error": str(exc)},
                    missing_sources=case["missing_sources"])
    if case.get("expected_error"):
        raise AssertionError(f'{case["id"]}: expected blocker was not enforced')
    if isinstance(actual, Decimal):
        actual = str(actual)
    expected = case["expected"]
    comparison = {key: actual[key] for key in expected} if isinstance(expected, dict) else actual
    if comparison != expected:
        raise AssertionError(f'{case["id"]}: independent expected result differs')
    return dict(reference_status="PASS", actual=actual, missing_sources=case["missing_sources"])


def reconciliation_report():
    pack = load_contract()
    cases = []
    for case in pack["cases"]:
        result = evaluate_case(case)
        cases.append({"id": case["id"], "name": case["name"], **result,
                      "workbook": None, "normalized_synthetic": result["actual"],
                      "corrected_statutory": None, "difference": None, "reason": "UNKNOWN"})
    return dict(version=pack["version"], mode="OFFLINE_SYNTHETIC_REFERENCE",
                production_authorized=False, formula_gate="BLOCKED",
                real_reconciliation_complete=False, final_net_pay=None,
                cases=cases)


if __name__ == "__main__":
    print(json.dumps(reconciliation_report(), ensure_ascii=False, indent=2))
