"""Payroll component contract and proposed GMI mapping; no rates or calculation."""
from __future__ import annotations
from dataclasses import asdict, dataclass
from datetime import date
from typing import Literal


COMPONENT_CONTRACT_VERSION = "payroll.components.v1"
CATEGORIES = {"EARNING", "DEDUCTION", "EMPLOYER_CONTRIBUTION", "TAX", "INFORMATION_ONLY"}
POLICY_IDS = tuple(f"GMI-POL-{n:02d}" for n in range(1, 12))


@dataclass(frozen=True)
class PayrollComponent:
    code: str
    name: str
    category: str
    source: str
    source_locator: str
    policy_ids: tuple[str, ...]
    cash_payable: bool | None = None
    taxable_pph21: bool | None = None
    bpjs_tk_base: bool | None = None
    bpjs_health_base: bool | None = None
    fixed_variable: Literal["FIXED", "VARIABLE"] | None = None
    regular_irregular: Literal["REGULAR", "IRREGULAR"] | None = None
    employee_employer: Literal["EMPLOYEE", "EMPLOYER", "NEITHER"] | None = None
    calculation_method: str | None = None
    effective_from: str | None = None
    effective_to: str | None = None
    policy_version: str | None = None
    state: str = "PROPOSED"

    def __post_init__(self):
        if self.category not in CATEGORIES or not self.code or not self.source or not self.name or not self.source_locator:
            raise ValueError("invalid_component_contract")
        if not self.policy_ids or set(self.policy_ids) - set(POLICY_IDS):
            raise ValueError("invalid_component_policy_reference")
        for key in ("cash_payable", "taxable_pph21", "bpjs_tk_base", "bpjs_health_base"):
            if getattr(self, key) is not None and type(getattr(self, key)) is not bool:
                raise ValueError("component_treatment_must_be_boolean_or_unknown")
        for value in (self.effective_from, self.effective_to):
            if value is not None:
                if date.fromisoformat(value).isoformat() != value:
                    raise ValueError("invalid_component_effective_date")
        for key, allowed in (("fixed_variable", {"FIXED", "VARIABLE"}), ("regular_irregular", {"REGULAR", "IRREGULAR"}), ("employee_employer", {"EMPLOYEE", "EMPLOYER", "NEITHER"})):
            if getattr(self, key) is not None and getattr(self, key) not in allowed:
                raise ValueError("invalid_component_classification")
        if self.effective_to and (not self.effective_from or self.effective_to < self.effective_from):
            raise ValueError("invalid_component_effective_interval")
        if self.state not in {"PROPOSED", "CONFIRMED", "REGULATED"}:
            raise ValueError("invalid_component_state")

    def activation_errors(self) -> list[str]:
        errors = []
        if self.state not in {"CONFIRMED", "REGULATED"}:
            errors.append("component_policy_not_accepted")
        for key in ("cash_payable", "taxable_pph21", "bpjs_tk_base", "bpjs_health_base",
                    "fixed_variable", "regular_irregular", "employee_employer",
                    "calculation_method", "effective_from", "policy_version"):
            if getattr(self, key) is None or getattr(self, key) == "":
                errors.append(f"{key}_unresolved")
        if self.category in {"EMPLOYER_CONTRIBUTION", "INFORMATION_ONLY"} and self.cash_payable is True:
            errors.append("noncash_category_cannot_be_employee_cash")
        return errors


# Category is a proposal. None deliberately means unknown, never False/zero.
# Subtotals are reference rows, not extra earnings. AA/AL require linked settlement.
_GMI_MAPPING = (
    ("BASE", "Gaji Pokok", "EARNING", "compensation", "Masterdata!J", ("02",)),
    ("FIX_OT", "FIX OT (definisi perlu keputusan)", "EARNING", "compensation", "Masterdata!O", ("02", "03")),
    ("POSITION_ALLOWANCE", "Tunjangan Jabatan", "EARNING", "compensation", "Masterdata!P", ("02",)),
    ("DAILY_ALLOWANCE", "Tunjangan Harian", "EARNING", "compensation_timesheet", "Masterdata!Q", ("02", "05")),
    ("SHIFT_ALLOWANCE", "Tunjangan Shift", "EARNING", "compensation_timesheet", "Masterdata!R", ("02", "05")),
    ("TRANSPORT", "Transport", "EARNING", "compensation_timesheet", "Masterdata!S", ("02", "05")),
    ("OTHER", "Lain-lain (perlu klasifikasi)", "EARNING", "adjustment", "Masterdata!T", ("07", "10")),
    ("JKK_EMPLOYER", "JKK Pemberi Kerja", "EMPLOYER_CONTRIBUTION", "bpjs", "Masterdata!U/AO (aggregate)", ("09", "10")),
    ("JKM_EMPLOYER", "JKM Pemberi Kerja", "EMPLOYER_CONTRIBUTION", "bpjs", "Masterdata!U/AO (aggregate)", ("09", "10")),
    ("JHT_EMPLOYER", "JHT Pemberi Kerja", "EMPLOYER_CONTRIBUTION", "bpjs", "Masterdata!V/AO", ("09", "10")),
    ("JP_EMPLOYER", "JP Pemberi Kerja", "EMPLOYER_CONTRIBUTION", "bpjs", "Masterdata!W/AO", ("09", "10")),
    ("HEALTH_EMPLOYER", "BPJS Kesehatan Pemberi Kerja", "EMPLOYER_CONTRIBUTION", "bpjs", "Masterdata!X/AQ", ("09", "10")),
    ("MEDICAL", "Pengobatan (perlu klasifikasi)", "EARNING", "adjustment", "Masterdata!Y", ("07", "10")),
    ("THR", "THR", "EARNING", "payroll_run", "Masterdata!AA", ("06", "10")),
    ("BACKPAY_CANDIDATE", "Less Salary (makna belum disahkan)", "EARNING", "adjustment", "Masterdata!AB", ("07",)),
    ("ACTUAL_OT", "Lembur Disetujui", "EARNING", "approved_overtime", "Masterdata!AE:AG", ("03", "04")),
    ("LOAN", "Pinjaman/Kasbon", "DEDUCTION", "deduction_ledger", "Masterdata!AI", ("08",)),
    ("REG", "REG (definisi perlu keputusan)", "DEDUCTION", "deduction_ledger", "Masterdata!AJ", ("08",)),
    ("WAGELY", "Wagely", "DEDUCTION", "deduction_ledger", "Masterdata!AK", ("08",)),
    ("THR_OFFSET", "Alokasi THR (perlu bukti pembayaran)", "INFORMATION_ONLY", "payment_allocation", "Masterdata!AL", ("06",)),
    ("OTHER_DEDUCTION", "Potongan Lain", "DEDUCTION", "deduction_ledger", "Masterdata!AM", ("08",)),
    ("UNPAID_ABSENCE", "Ketidakhadiran Tidak Berbayar", "DEDUCTION", "approved_timesheet", "Masterdata!AN", ("04", "05")),
    ("JHT_EMPLOYEE", "JHT Employee", "DEDUCTION", "bpjs", "Masterdata!AP (aggregate)", ("09", "10")),
    ("JP_EMPLOYEE", "JP Employee", "DEDUCTION", "bpjs", "Masterdata!AP (aggregate)", ("09", "10")),
    ("HEALTH_EMPLOYEE", "BPJS Kesehatan Employee", "DEDUCTION", "bpjs", "Masterdata!AR", ("09", "10")),
    ("PPH21", "PPh21", "TAX", "tax", "Masterdata!AS:AU", ("01", "10")),
    ("WORKBOOK_TOTALS", "Total Referensi Workbook", "INFORMATION_ONLY", "workbook_reference", "Masterdata!AC:AD/AH/AV:AW", ("11",)),
)


def proposed_gmi_components() -> tuple[PayrollComponent, ...]:
    return tuple(PayrollComponent(code, name, category, source, locator,
                                 tuple(f"GMI-POL-{key}" for key in policies))
                 for code, name, category, source, locator, policies in _GMI_MAPPING)


def gmi_component_display_groups() -> list[dict]:
    """Presentation-only grouping; it does not change the component contract."""
    components = proposed_gmi_components()
    groups = (
        ("earning", "Pendapatan (Earning)"),
        ("benefit", "Benefit"),
        ("deduction", "Potongan"),
    )
    def belongs_to(key, component):
        if component.code == "MEDICAL":
            return key == "benefit"  # Candidate benefit by label; owner confirmation is still required.
        if key == "earning":
            return component.category == "EARNING"
        if key == "benefit":
            return component.category == "EMPLOYER_CONTRIBUTION"
        return component.category in {"DEDUCTION", "TAX"}

    result = []
    for key, label in groups:
        result.append({
            "key": key,
            "label": label,
            "components": [component for component in components if belongs_to(key, component)],
        })
    return result


def gmi_component_reference_only() -> tuple[PayrollComponent, ...]:
    """Workbook reference rows are intentionally outside the three pay groups."""
    return tuple(component for component in proposed_gmi_components()
                 if component.category == "INFORMATION_ONLY")


def component_contract_summary() -> dict:
    components = proposed_gmi_components()
    return {"version": COMPONENT_CONTRACT_VERSION, "state": "PROPOSED",
            "activation_ready": False, "count": len(components),
            "components": [{**asdict(c), "activation_errors": c.activation_errors()} for c in components]}
