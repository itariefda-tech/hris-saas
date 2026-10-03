"""Payroll-owned draft design preview using only explicit synthetic inputs.

This service has no database/source lookup, approval, payment or payslip writer.
Draft rules are adjustable examples, not active compensation/statutory policies.
"""
from __future__ import annotations

import calendar
import re
from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext

from services.payroll_components import proposed_gmi_components


VERSION = "gmi.design-preview.v1"
METHODS = {"MONTHLY_PRORATA", "PAYABLE_DAY", "PAYABLE_SHIFT", "AMOUNT"}
EARNINGS = tuple(c for c in proposed_gmi_components() if c.category == "EARNING")
EARNING_CODES = {c.code for c in EARNINGS}
LABELS = {"FIX_OT": "Tunjangan FIX OT", "BACKPAY_CANDIDATE": "Kekurangan gaji / Backpay",
          "OTHER": "Penyesuaian lain", "MEDICAL": "Klaim medical contoh"}


def decimal_input(value, *, maximum="1000000000000"):
    if not isinstance(value, str) or not re.fullmatch(r"\d{1,13}(?:\.\d{1,4})?", value):
        raise ValueError("Gunakan angka desimal tanpa pemisah ribuan.")
    try:
        result = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError("Angka contoh tidak valid.") from exc
    if not result.is_finite() or result > Decimal(maximum):
        raise ValueError("Angka contoh melebihi batas simulasi.")
    return result


def _round(value):
    return value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def _date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("Tanggal contoh harus berformat YYYY-MM-DD.")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("Tanggal contoh tidak valid.") from exc


def _components(base, fixed):
    monthly = {"BASE", "FIX_OT", "POSITION_ALLOWANCE", "DAILY_ALLOWANCE", "SHIFT_ALLOWANCE", "TRANSPORT"}
    return [{"code": c.code, "value": base if c.code == "BASE" else fixed if c.code == "FIX_OT" else "0",
             "method": "MONTHLY_PRORATA" if c.code in monthly else "AMOUNT"} for c in EARNINGS]


def design_contract():
    common = dict(sample_period="2026-09", wage_basis="MONTHLY", scheduled_days="26",
                  payable_days="26", payable_shifts="26", unpaid_days="0",
                  absence_basis="BASE_PLUS_FIX_OT", employment_start="", employment_end="",
                  holidays=[], loan="0", other_deduction="0", ewa_allocation="0", thr_allocation="0")
    return {
        "version": VERSION, "mode": "DRAFT_SYNTHETIC", "production_authorized": False,
        "schemes": ["CUTOFF_16_15", "CALENDAR_MONTH"],
        "methods": sorted(METHODS),
        "components": [{"code": c.code, "name": LABELS.get(c.code, c.name),
                        "category": c.category, "locator": c.source_locator}
                       for c in proposed_gmi_components()],
        "presets": {
            "HEAD_OFFICE": {**deepcopy(common), "preset": "HEAD_OFFICE", "components": _components("5000000", "0")},
            "OUTSOURCE": {**deepcopy(common), "preset": "OUTSOURCE", "components": _components("3500000", "500000")},
        },
    }


def preview_design(payload):
    contract = design_contract()
    allowed = set(contract["presets"]["HEAD_OFFICE"])
    if not isinstance(payload, dict) or set(payload) != allowed:
        raise ValueError("Draf tidak lengkap atau berisi field di luar rancangan contoh.")
    if payload["preset"] not in contract["presets"]:
        raise ValueError("Jenis contoh tidak tersedia.")
    period = payload["sample_period"]
    if not isinstance(period, str) or not re.fullmatch(r"\d{4}-\d{2}", period):
        raise ValueError("Bulan contoh harus berformat YYYY-MM.")
    year, month = map(int, period.split("-"))
    if not 1900 <= year <= 9998 or not 1 <= month <= 12:
        raise ValueError("Bulan contoh tidak valid.")
    if payload["wage_basis"] not in {"MONTHLY", "DAILY"}:
        raise ValueError("Basis gaji harus MONTHLY atau DAILY.")
    if payload["absence_basis"] not in {"BASE_ONLY", "BASE_PLUS_FIX_OT"}:
        raise ValueError("Basis potongan contoh tidak tersedia.")
    units = {key: decimal_input(payload[key], maximum="366") for key in
             ("scheduled_days", "payable_days", "payable_shifts", "unpaid_days")}
    if units["scheduled_days"] == 0 or units["unpaid_days"] > units["scheduled_days"]:
        raise ValueError("Hari jadwal harus positif dan unpaid tidak melebihi jadwal contoh.")
    if any(not isinstance(payload[key], str) for key in ("employment_start", "employment_end")):
        raise ValueError("Tanggal employment contoh harus teks tanggal atau kosong.")
    first_employment = _date(payload["employment_start"]) if payload["employment_start"] else None
    last_employment = _date(payload["employment_end"]) if payload["employment_end"] else None
    if first_employment and last_employment and first_employment > last_employment:
        raise ValueError("Rentang employment contoh terbalik.")
    if not isinstance(payload["holidays"], list) or len(payload["holidays"]) > 366:
        raise ValueError("Daftar libur contoh tidak valid.")
    holidays = {_date(value) for value in payload["holidays"]}
    deductions = {key: decimal_input(payload[key]) for key in
                  ("loan", "other_deduction", "ewa_allocation", "thr_allocation")}
    rows = payload["components"]
    if not isinstance(rows, list) or len(rows) != len(EARNINGS):
        raise ValueError("Komponen earning contoh tidak lengkap.")
    parsed, seen = [], set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"code", "value", "method"}:
            raise ValueError("Format komponen contoh tidak valid.")
        code, method = row["code"], row["method"]
        if code not in EARNING_CODES or code in seen or method not in METHODS:
            raise ValueError("Kode/metode komponen tidak valid atau ganda.")
        seen.add(code)
        if code == "BASE" and method != ("MONTHLY_PRORATA" if payload["wage_basis"] == "MONTHLY" else "PAYABLE_DAY"):
            raise ValueError("Metode gaji pokok harus sesuai basis gaji contoh.")
        if code in {"ACTUAL_OT", "THR", "MEDICAL", "OTHER", "BACKPAY_CANDIDATE"} and method != "AMOUNT":
            raise ValueError("Transaksi khusus memakai amount contoh, bukan formula entitlement otomatis.")
        parsed.append((code, decimal_input(row["value"]), method))
    rates = {code: value for code, value, _method in parsed}
    first = date(year, month, 1)
    last = first.replace(day=calendar.monthrange(year, month)[1])
    previous = first - timedelta(days=1)
    calendars = (
        ("CUTOFF_16_15", previous.replace(day=16), first.replace(day=15), first.replace(day=min(30, last.day))),
        ("CALENDAR_MONTH", first, last, (last + timedelta(days=1)).replace(day=10)),
    )
    results = []
    with localcontext() as context:
        context.prec = 28
        for scheme, start, end, scheduled in calendars:
            planned = scheduled
            while planned.weekday() >= 5 or planned in holidays:
                planned -= timedelta(days=1)
            days = (end - start).days + 1
            eligible = max(0, (min(end, last_employment or end) - max(start, first_employment or start)).days + 1)
            lines = []
            for code, rate, method in parsed:
                factor = (Decimal(eligible) / days if method == "MONTHLY_PRORATA" else
                          units["payable_days"] if method == "PAYABLE_DAY" else
                          units["payable_shifts"] if method == "PAYABLE_SHIFT" else Decimal("1"))
                lines.append(dict(code=code, method=method, rate=str(rate), factor=str(factor),
                                  amount=str(_round(rate * factor))))
            gross = sum((Decimal(row["amount"]) for row in lines), Decimal("0"))
            absence_rate = rates["BASE"] + (rates["FIX_OT"] if payload["absence_basis"] == "BASE_PLUS_FIX_OT" else 0)
            unpaid = (_round(absence_rate * units["unpaid_days"] / units["scheduled_days"])
                      if payload["wage_basis"] == "MONTHLY" else Decimal("0"))
            known_deductions = _round(deductions["loan"]) + _round(deductions["other_deduction"]) + unpaid
            allocations = _round(deductions["ewa_allocation"]) + _round(deductions["thr_allocation"])
            thr = next(Decimal(row["amount"]) for row in lines if row["code"] == "THR")
            if _round(deductions["thr_allocation"]) > thr:
                raise ValueError("Alokasi THR contoh melebihi earning THR contoh.")
            remaining = gross - known_deductions - allocations
            if remaining < 0:
                raise ValueError("Potongan/alokasi contoh melebihi earning; sesuaikan contoh untuk review.")
            results.append(dict(scheme=scheme, period_start=start.isoformat(), period_end=end.isoformat(),
                                scheduled_payday=scheduled.isoformat(), planned_payday=planned.isoformat(),
                                period_days=days, eligible_days=eligible, components=lines,
                                cash_gross=str(gross), unpaid_deduction=str(unpaid),
                                known_deductions=str(known_deductions), prior_payment_allocations=str(allocations),
                                cash_before_statutory=str(remaining), pph21=None, bpjs=None,
                                taxable_gross=None, final_net_pay=None))
    return dict(version=VERSION, mode="DRAFT_SYNTHETIC", production_authorized=False,
                can_calculate_real_gmi=False, official_calculation_source=None,
                source_mode="SYNTHETIC", preset=payload["preset"], calendars=results,
                pending=["Konfigurasi treatment dan formula pajak/BPJS",
                         "Sumber waktu, rate dan transaksi approved untuk penggunaan nyata"])
