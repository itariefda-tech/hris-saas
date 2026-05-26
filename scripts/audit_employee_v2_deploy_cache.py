from __future__ import annotations

import argparse
import re
import sys
from html.parser import HTMLParser
from urllib.parse import urljoin
from urllib.request import Request, urlopen


EXPECTED_VERSION = "phase49-no-swap-cache-debug-20260527"
OLD_MARKERS = (
    "employee-v2-is-swapping",
    "employee-v2-swap-enter",
    "employee-v2-page-swap-in",
    "is-swap-pending",
    "swapDirection",
    "setSwapDirection",
    "playSwapEnter",
    "employeeV2SwapDirection",
)


class AssetParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.assets: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = dict(attrs)
        if tag == "link" and attr.get("rel") == "stylesheet" and attr.get("href"):
            self.assets.append(attr["href"] or "")
        if tag == "script" and attr.get("src"):
            self.assets.append(attr["src"] or "")


def fetch(url: str, timeout: int) -> tuple[str, dict[str, str]]:
    request = Request(url, headers={"User-Agent": "EmployeeV2CacheAudit/1.0"})
    with urlopen(request, timeout=timeout) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace"), dict(response.headers.items())


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit deployed Employee V2 asset cache/version.")
    parser.add_argument("url", help="Employee V2 page URL, for example https://host/dashboard/pegawai-enterprise/attendance")
    parser.add_argument("--timeout", type=int, default=20)
    args = parser.parse_args()

    html, headers = fetch(args.url, args.timeout)
    asset_parser = AssetParser()
    asset_parser.feed(html)
    targets = [
        urljoin(args.url, asset)
        for asset in asset_parser.assets
        if "employee_v2.base.css" in asset
        or "employee_v2_navigation.js" in asset
        or "employee_v2_cache_debug.js" in asset
    ]

    failures: list[str] = []
    print(f"page: {args.url}")
    print(f"page-cache-control: {headers.get('Cache-Control', '-')}")
    if EXPECTED_VERSION not in html:
        failures.append(f"page html does not contain {EXPECTED_VERSION}")

    for asset_url in targets:
        text, asset_headers = fetch(asset_url, args.timeout)
        print(f"asset: {asset_url}")
        print(f"  cache-control: {asset_headers.get('Cache-Control', '-')}")
        for marker in OLD_MARKERS:
            if re.search(re.escape(marker), text):
                failures.append(f"old swap marker found in {asset_url}: {marker}")

    if not any("employee_v2_cache_debug.js" in item for item in targets):
        failures.append("employee_v2_cache_debug.js is not included in deployed page")

    if failures:
        print("\nFAILED")
        for failure in failures:
            print(f"- {failure}")
        return 1
    print("\nOK: deployed page uses the new cache-busted no-swap assets.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
