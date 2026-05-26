from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

RAW_BUDGETS = {
    "static/css/employee_v2.css": 275_000,
    "static/js/employee_v2.js": 35_000,
    "static/js/employee_v2_pages.js": 65_000,
    "static/js/employee_v2_api.js": 12_000,
    "static/js/employee_v2_lifecycle.js": 12_000,
    "static/js/employee_v2_navigation.js": 12_000,
    "static/js/employee_v2_page_modules.js": 12_000,
    "static/js/employee_v2_cache_debug.js": 12_000,
    "static/css/employee_v2.base.css": 12_000,
    "static/css/employee_v2.home.css": 12_000,
    "static/css/employee_v2.attendance.css": 55_000,
    "static/css/employee_v2.patrol.css": 90_000,
    "static/css/employee_v2.personal.css": 25_000,
    "static/css/employee_v2.groups.css": 12_000,
}

EMPLOYEE_V2_JS = [
    "static/js/employee_v2.js",
    "static/js/employee_v2_pages.js",
    "static/js/employee_v2_api.js",
    "static/js/employee_v2_lifecycle.js",
    "static/js/employee_v2_navigation.js",
    "static/js/employee_v2_page_modules.js",
    "static/js/employee_v2_cache_debug.js",
]

EMPLOYEE_V2_TEMPLATES = [
    "templates/dashboard/employee_v2.html",
    "templates/dashboard/employee_v2_page.html",
]


def fail(message: str) -> None:
    print(f"[employee-v2-guardrail] {message}", file=sys.stderr)
    raise SystemExit(1)


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def main() -> None:
    for relative, budget in RAW_BUDGETS.items():
        path = ROOT / relative
        if not path.exists():
            fail(f"missing file: {relative}")
        size = path.stat().st_size
        if size > budget:
            fail(f"{relative} is {size} bytes, budget {budget}")

    for relative in EMPLOYEE_V2_JS:
        text = read(relative)
        if "console.log" in text:
            fail(f"debug console.log found in {relative}")
        if "employee_v2_mock" in text:
            fail(f"mock reference found in {relative}")

    page_template = read("templates/dashboard/employee_v2_page.html")
    if "qrcode@1.5.3" in page_template and '{% if v2_page.key == "guardtur_setup" %}' not in page_template:
        fail("qrcode CDN must remain conditional to guardtur_setup")

    for relative in EMPLOYEE_V2_TEMPLATES:
        if "employee_v2_mock" in read(relative):
            fail(f"mock reference found in {relative}")

    print("[employee-v2-guardrail] ok")


if __name__ == "__main__":
    main()
