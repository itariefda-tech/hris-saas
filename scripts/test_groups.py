"""Deterministic test-file grouping for bounded local regression runs."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TESTS_ROOT = ROOT / "tests"

GROUP_ORDER = (
    "fast",
    "employee_organization",
    "scheduling",
    "attendance_payroll",
    "platform_operations",
    "browser",
)

BROWSER_FILES = {
    "test_attendance_local_release_verification.py",
    "test_attendance_payroll_playwright_e2e.py",
    "test_outsource_enterprise_playwright_smoke.py",
    "test_shift_rotation_downstream_rcr4b.py",
    "test_shift_rotation_ui_rcr3b.py",
    "test_shift_rotation_ui_rcr3c.py",
}

FAST_FILES = {
    "test_admin_attendance_policy_labels.py",
    "test_admin_pkwt_ui.py",
    "test_admin_timesheet_overtime_ui.py",
    "test_global_dropdown_floating.py",
    "test_jinja_template_integrity.py",
    "test_validate_docs.py",
}

EMPLOYEE_PREFIXES = (
    "test_assignment_",
    "test_employee_",
    "test_organization_",
    "test_pkwt_",
)

SCHEDULING_PREFIXES = (
    "test_shift_",
    "test_work_mode_",
    "test_work_plan_",
)

ATTENDANCE_PAYROLL_PREFIXES = (
    "test_attendance_",
    "test_break_",
    "test_canonical_",
    "test_holiday_",
    "test_leave_",
    "test_legacy_retirement_",
    "test_overtime_",
    "test_payroll_",
)

PLATFORM_PREFIXES = (
    "test_ai_",
    "test_api_",
    "test_client_",
    "test_hris_",
    "test_operational_",
    "test_phase15_",
    "test_phase16_",
    "test_production_",
    "test_report_",
    "test_theme_",
    "test_workforce_",
)


def classify_test_file(name: str) -> str:
    if name in BROWSER_FILES:
        return "browser"
    if name in FAST_FILES:
        return "fast"
    if name.startswith(EMPLOYEE_PREFIXES):
        return "employee_organization"
    if name.startswith(SCHEDULING_PREFIXES):
        return "scheduling"
    if name.startswith(ATTENDANCE_PAYROLL_PREFIXES):
        return "attendance_payroll"
    if name.startswith(PLATFORM_PREFIXES):
        return "platform_operations"
    raise ValueError(f"unclassified test file: {name}")


def test_files() -> list[Path]:
    return sorted(TESTS_ROOT.glob("test_*.py"))


def grouped_files() -> dict[str, list[Path]]:
    groups = {name: [] for name in GROUP_ORDER}
    for path in test_files():
        groups[classify_test_file(path.name)].append(path)
    return groups


def validate_manifest() -> dict[str, int]:
    files = test_files()
    groups = grouped_files()
    assigned = [path for values in groups.values() for path in values]
    counts = Counter(assigned)
    duplicates = sorted(path.name for path, count in counts.items() if count != 1)
    missing = sorted(path.name for path in files if path not in counts)
    if duplicates or missing or len(assigned) != len(files):
        raise RuntimeError(
            f"invalid test manifest: duplicates={duplicates}, missing={missing}, "
            f"files={len(files)}, assigned={len(assigned)}"
        )
    return {name: len(groups[name]) for name in GROUP_ORDER}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--group", choices=GROUP_ORDER)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    counts = validate_manifest()
    if args.check:
        print(f"test files={sum(counts.values())} assigned_once=true")
        for name in GROUP_ORDER:
            print(f"{name}={counts[name]}")
        return 0
    if not args.group:
        parser.error("provide --check or --group")
    for path in grouped_files()[args.group]:
        print(path.relative_to(ROOT).as_posix())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
