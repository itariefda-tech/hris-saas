"""Roster Monthly Calendar Matrix Service.

Transforms flat employee roster records and assignment options into a structured
monthly calendar matrix (horizontal view):
- Columns: Calendar dates 1..28/29/30/31 with weekday names and weekend indicators.
- Rows: Employees assigned to the project/site, ordered by role hierarchy and name.
- Intersecting Cells: Shift schedule codes (e.g. P, M, O/OFF) with visual badges,
  distinct red highlights for Off/Libur, tooltips, and edit bindings.
- Right Summary Columns: H.K (Total Hari Kerja) and OFF (Total Libur).
- Footer: Daily headcount breakdown, Grand Total HK, Shift Legend, and Operational Approval boxes.
"""

from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta
from typing import Any


DAY_NAMES_ID = ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"]
MONTH_NAMES_ID = [
    "",
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
]


def _role_rank(job_title: str | None) -> int:
    jt = (job_title or "").strip().casefold()
    if not jt:
        return 99
    if "chief" in jt:
        return 1
    if "danru" in jt or "leader" in jt or "komandan" in jt:
        return 2
    if "secwan" in jt:
        return 3
    if "so" in jt or "security" in jt or "satpam" in jt or "anggota" in jt:
        return 4
    return 10


def _normalize_shift_code(shift_code: str | None, shift_name: str | None, is_off_day: bool) -> str:
    if is_off_day:
        return "O"
    raw_code = (shift_code or "").strip()
    if len(raw_code) > 2:
        words = (shift_name or "").upper().split()
        raw_code = ((words[0][:1] + words[1][:1]) if len(words) > 1 else
                    ((words[0] + "H")[:2] if words else "SH"))
    if raw_code:
        # If code is 'OFF' or 'LIBUR', normalize to 'O'
        if raw_code.upper() in {"OFF", "LIBUR", "L"}:
            return "O"
        return raw_code.upper()
    raw_name = (shift_name or "").strip()
    if not raw_name:
        return "?"
    lower_name = raw_name.lower()
    if "off" in lower_name or "libur" in lower_name:
        return "O"
    if "pagi" in lower_name:
        return "P"
    if "malam" in lower_name:
        return "M"
    if "siang" in lower_name or "sore" in lower_name:
        return "S"
    # Take first character uppercase
    return raw_name[0].upper()


def _get_badge_class(code: str, is_off: bool, shift_name: str | None = None) -> str:
    if is_off or code in {"O", "OFF", "L"}:
        return "shift-badge-off"
    lower_name = (shift_name or "").lower()
    if code == "P" or "pagi" in lower_name:
        return "shift-badge-pagi"
    if code == "M" or "malam" in lower_name:
        return "shift-badge-malam"
    if code == "S" or "siang" in lower_name or "sore" in lower_name:
        return "shift-badge-siang"
    return "shift-badge-custom"


DEFAULT_OPERATIONAL_SIGNATURES: dict[str, Any] = {
    "reviewed_1_name": "",
    "reviewed_1_title": "HRD. Department",
    "reviewed_1_user_id": None,
    "reviewed_2_name": "",
    "reviewed_2_title": "Operation Dept.",
    "reviewed_2_user_id": None,
    "acknowledged_name": "",
    "acknowledged_title": "Koord. Chief",
    "acknowledged_user_id": None,
    "submitted_name": "",
    "submitted_title": "Danru",
    "submitted_user_id": None,
}


def _normalize_operational_signatures(signatures: dict[str, Any] | None = None) -> dict[str, Any]:
    raw = dict(signatures or {})
    rev1_name = str(raw.get("reviewed_1_name") or raw.get("sig_reviewed_1_name") or "").strip()
    rev1_title = str(raw.get("reviewed_1_title") or raw.get("sig_reviewed_1_title") or "HRD. Department").strip() or "HRD. Department"
    rev1_user = raw.get("reviewed_1_user_id") or raw.get("sig_reviewed_1_user_id")

    rev2_name = str(raw.get("reviewed_2_name") or raw.get("sig_reviewed_2_name") or "").strip()
    rev2_title = str(raw.get("reviewed_2_title") or raw.get("sig_reviewed_2_title") or "Operation Dept.").strip() or "Operation Dept."
    rev2_user = raw.get("reviewed_2_user_id") or raw.get("sig_reviewed_2_user_id")

    ack_name = str(raw.get("acknowledged_name") or raw.get("sig_acknowledged_name") or "").strip()
    ack_title = str(raw.get("acknowledged_title") or raw.get("sig_acknowledged_title") or "Koord. Chief").strip() or "Koord. Chief"
    ack_user = raw.get("acknowledged_user_id") or raw.get("sig_acknowledged_user_id")

    sub_name = str(raw.get("submitted_name") or raw.get("sig_submitted_name") or "").strip()
    sub_title = str(raw.get("submitted_title") or raw.get("sig_submitted_title") or "Danru").strip() or "Danru"
    sub_user = raw.get("submitted_user_id") or raw.get("sig_submitted_user_id")

    return {
        "reviewed_1_name": rev1_name,
        "reviewed_1_title": rev1_title,
        "reviewed_1_user_id": rev1_user,
        "reviewed_2_name": rev2_name,
        "reviewed_2_title": rev2_title,
        "reviewed_2_user_id": rev2_user,
        "acknowledged_name": ack_name,
        "acknowledged_title": ack_title,
        "acknowledged_user_id": ack_user,
        "submitted_name": sub_name,
        "submitted_title": sub_title,
        "submitted_user_id": sub_user,
        "reviewed_1": {
            "label": "Diperiksa & Disetujui Oleh,",
            "name": rev1_name,
            "title": rev1_title,
        },
        "reviewed_2": {
            "label": "Diperiksa & Disetujui Oleh,",
            "name": rev2_name,
            "title": rev2_title,
        },
        "acknowledged": {
            "label": "Diketahui Oleh,",
            "name": ack_name,
            "title": ack_title,
        },
        "submitted": {
            "label": "Diserahkan Oleh,",
            "name": sub_name,
            "title": sub_title,
        },
        "reviewed_hrd": rev1_title,
        "reviewed_ops": rev2_title,
    }


def build_roster_matrix(
    rosters: list[dict[str, Any]],
    assignments: list[dict[str, Any]] | None = None,
    month_key: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    shift_options: list[dict[str, Any]] | None = None,
    project_name: str | None = None,
    signatures: dict[str, Any] | None = None,
    site_id: int | None = None,
    client_id: int | None = None,
) -> dict[str, Any]:
    """Build a monthly calendar matrix for horizontal roster rendering."""
    # 1. Parse month and determine calendar bounds
    today = datetime.now()
    year = today.year
    month = today.month

    if month_key and "-" in month_key:
        try:
            parts = month_key.split("-")
            year = int(parts[0])
            month = int(parts[1])
        except (ValueError, IndexError):
            pass
    elif date_from and "-" in date_from:
        try:
            parts = date_from.split("-")
            year = int(parts[0])
            month = int(parts[1])
        except (ValueError, IndexError):
            pass

    _, days_in_month = calendar.monthrange(year, month)
    month_label = f"{MONTH_NAMES_ID[month]} {year}"
    actual_month_key = f"{year:04d}-{month:02d}"

    # 2. Build the selected calendar slice. A period can begin mid-month and cross month boundaries.
    start_dt = None
    end_dt = None
    if date_from:
        try:
            start_dt = datetime.strptime(date_from[:10], "%Y-%m-%d").date()
        except (TypeError, ValueError):
            pass
    if date_to:
        try:
            end_dt = datetime.strptime(date_to[:10], "%Y-%m-%d").date()
        except (TypeError, ValueError):
            pass

    if not start_dt:
        start_dt = date(year, month, 1)
    if not end_dt:
        _, last_day = calendar.monthrange(year, month)
        end_dt = date(year, month, last_day)

    days = []
    curr = start_dt
    while curr <= end_dt:
        d = curr.day
        weekday = curr.weekday()  # 0=Monday .. 6=Sunday
        date_str = curr.strftime("%Y-%m-%d")
        days.append({
            "day": d,
            "day_two_digits": f"{d:02d}",
            "date": date_str,
            "day_name": DAY_NAMES_ID[weekday],
            "is_weekend": weekday in (5, 6),  # Sabtu / Minggu
            "weekday": weekday,
        })
        curr += timedelta(days=1)

    # 3. Index assignments by employee_user_id and employee_id
    employee_dict: dict[str, dict[str, Any]] = {}
    # Legacy dated rows without employee_id reuse a proven account-to-Employee
    # link from this exact projection. Ambiguous account links stay separate.
    candidates_by_user: dict[Any, set] = {}
    for item in list(assignments or []) + rosters:
        if item.get("employee_user_id") and item.get("employee_id"):
            candidates_by_user.setdefault(item["employee_user_id"], set()).add(item["employee_id"])
    employee_by_user = {user: next(iter(ids)) for user, ids in candidates_by_user.items() if len(ids) == 1}

    if assignments:
        for a in assignments:
            user_id = a.get("employee_user_id")
            emp_id = a.get("employee_id") or employee_by_user.get(user_id)
            key = f"emp_{emp_id}" if emp_id else f"user_{user_id}"
            if key not in employee_dict:
                name = a.get("employee_name") or a.get("employee_email") or "Employee"
                job_title = a.get("job_title") or "-"
                employee_dict[key] = {
                    "key": key,
                    "employee_user_id": user_id,
                    "employee_id": emp_id,
                    "assignment_id": a.get("assignment_id") or a.get("id"),
                    "employee_name": name,
                    "employee_email": a.get("employee_email") or "",
                    "job_title": job_title,
                    "site_id": a.get("site_id"),
                    "site_name": a.get("site_name") or "",
                    "cells": {},
                    "total_hk": 0,
                    "total_off": 0,
                    "total_scheduled": 0,
                }

    # 4. Process roster records
    for r in rosters:
        user_id = r.get("employee_user_id")
        emp_id = r.get("employee_id") or employee_by_user.get(user_id)
        key = f"emp_{emp_id}" if emp_id else f"user_{user_id}"

        if key not in employee_dict:
            name = r.get("employee_name") or r.get("employee_email") or "Employee"
            job_title = r.get("job_title") or "-"
            employee_dict[key] = {
                "key": key,
                "employee_user_id": user_id,
                "employee_id": emp_id,
                "assignment_id": r.get("assignment_id"),
                "employee_name": name,
                "employee_email": r.get("employee_email") or "",
                "job_title": job_title,
                "site_id": r.get("site_id"),
                "site_name": r.get("site_name") or "",
                "cells": {},
                "total_hk": 0,
                "total_off": 0,
                "total_scheduled": 0,
            }

        # If job_title wasn't known from assignment, update it from roster
        if not employee_dict[key]["employee_user_id"] and user_id:
            employee_dict[key]["employee_user_id"] = user_id
        if employee_dict[key]["job_title"] in ("-", "", None) and r.get("job_title"):
            employee_dict[key]["job_title"] = r["job_title"]

        r_date = r.get("roster_date")
        if not r_date:
            continue

        is_off = bool(r.get("is_off_day")) or str(r.get("status") or "").lower() == "off"
        shift_name = r.get("shift_name") or ("Off Day" if is_off else "Shift")
        shift_code = _normalize_shift_code(r.get("shift_code"), shift_name, is_off)
        if shift_code == "O":
            is_off = True

        status = (r.get("status") or "scheduled").lower()
        badge_class = _get_badge_class(shift_code, is_off, shift_name)

        start_time = r.get("start_time") or ""
        end_time = r.get("end_time") or ""
        time_str = "OFF" if is_off else (
            f"{start_time} - {end_time}" if start_time and end_time else "-"
        )

        work_mode = r.get("work_mode") or r.get("work_mode_key") or "Office"
        if work_mode == "ONSITE":
            work_mode = "Office"
        elif work_mode == "CLIENT_VISIT":
            work_mode = "Visit"

        lock_state = r.get("lock_state") or ("locked" if r.get("locked_at") else "unlocked")

        cell_data = {
            "roster_id": r.get("id"),
            "assignment_id": r.get("assignment_id"),
            "employee_user_id": user_id,
            "employee_id": emp_id,
            "date": r_date,
            "shift_id": r.get("shift_id"),
            "shift_name": shift_name,
            "shift_code": shift_code,
            "is_off": is_off,
            "start_time": start_time,
            "end_time": end_time,
            "time_str": time_str,
            "work_mode": work_mode,
            "work_mode_policy_id": r.get("work_mode_policy_id"),
            "status": status,
            "lock_state": lock_state,
            "locked_at": r.get("locked_at"),
            "notes": r.get("notes") or "",
            "updated_at": r.get("updated_at") or "",
            "badge_class": badge_class,
            "tooltip": f"{shift_name} ({time_str}) · {work_mode} · {status.title()}"
                       + (f" · Libur: {r['holiday_name']}" if r.get("holiday_name") else ""),
        }

        employee_dict[key]["cells"][r_date] = cell_data

        if status != "cancelled":
            employee_dict[key]["total_scheduled"] += 1
            if is_off:
                employee_dict[key]["total_off"] += 1
            else:
                employee_dict[key]["total_hk"] += 1

    # 5. Sort employee rows: Rank by Job Title, then by Name
    rows = list(employee_dict.values())
    rows.sort(key=lambda x: (_role_rank(x.get("job_title")), (x.get("employee_name") or "").casefold()))

    # Assign sequential No (1, 2, 3...)
    for idx, row in enumerate(rows, start=1):
        row["no"] = idx

    # 6. Daily totals and shift counts
    daily_totals: dict[str, dict[str, Any]] = {}
    grand_total_hk = sum(row["total_hk"] for row in rows)
    grand_total_off = sum(row["total_off"] for row in rows)

    for d in days:
        d_str = d["date"]
        working_count = 0
        off_count = 0
        shift_counts: dict[str, int] = {}

        for row in rows:
            cell = row["cells"].get(d_str)
            if cell and cell["status"] != "cancelled":
                code = cell["shift_code"]
                shift_counts[code] = shift_counts.get(code, 0) + 1
                if cell["is_off"]:
                    off_count += 1
                else:
                    working_count += 1

        daily_totals[d_str] = {
            "working_count": working_count,
            "off_count": off_count,
            "total_count": working_count + off_count,
            "shift_counts": shift_counts,
        }

    # 7. Build unique Shift Legend
    legend_map: dict[str, dict[str, Any]] = {}

    # Off legend item always exists
    legend_map["O"] = {
        "id": None,
        "code": "O",
        "header_code": "OFF",
        "name": "Libur",
        "time": "OFF",
        "start_time": "",
        "end_time": "",
        "grace_minutes": 0,
        "minimum_work_minutes": 0,
        "is_off": True,
        "badge_class": "shift-badge-off",
    }

    # Find project / site id if any
    matrix_site_id = site_id
    if not matrix_site_id:
        matrix_site_id = next((r.get("site_id") for r in rosters if r.get("site_id")), None)
    if not matrix_site_id and assignments:
        matrix_site_id = next((a.get("site_id") for a in assignments if a.get("site_id")), None)
    try:
        matrix_site_id = int(matrix_site_id) if matrix_site_id is not None else None
    except (ValueError, TypeError):
        matrix_site_id = None

    matrix_client_id = client_id
    if not matrix_client_id:
        matrix_client_id = next((r.get("client_id") for r in rosters if r.get("client_id")), None)
    if not matrix_client_id and assignments:
        matrix_client_id = next((a.get("client_id") for a in assignments if a.get("client_id")), None)
    try:
        matrix_client_id = int(matrix_client_id) if matrix_client_id is not None else None
    except (ValueError, TypeError):
        matrix_client_id = None

    matrix_employee_ids: set[int] = set()
    for a in (assignments or []):
        emp_id = a.get("employee_id")
        if emp_id:
            try:
                matrix_employee_ids.add(int(emp_id))
            except (ValueError, TypeError):
                pass
    for r in rosters:
        emp_id = r.get("employee_id")
        if emp_id:
            try:
                matrix_employee_ids.add(int(emp_id))
            except (ValueError, TypeError):
                pass

    if shift_options:
        for sh in shift_options:
            sh_scope_type = str(sh.get("scope_type") or "").upper()
            sh_site_id = sh.get("site_id") or sh.get("scope_site_id")
            try:
                sh_site_id = int(sh_site_id) if sh_site_id is not None else None
            except (ValueError, TypeError):
                sh_site_id = None

            sh_emp_id = sh.get("employee_id")
            try:
                sh_emp_id = int(sh_emp_id) if sh_emp_id is not None else None
            except (ValueError, TypeError):
                sh_emp_id = None

            sh_client_id = sh.get("client_id") or sh.get("scope_client_id")
            try:
                sh_client_id = int(sh_client_id) if sh_client_id is not None else None
            except (ValueError, TypeError):
                sh_client_id = None

            # Filter shift options to those relevant to this project / site
            if matrix_site_id is not None:
                # 1. EMPLOYEE-scoped shift: must belong to an employee active in this project/matrix
                if sh_scope_type == "EMPLOYEE" or sh_emp_id is not None:
                    if sh_emp_id is not None and sh_emp_id not in matrix_employee_ids:
                        continue
                    if sh_site_id is not None and sh_site_id != matrix_site_id:
                        continue

                # 2. SITE-scoped shift: must belong to this specific site
                elif sh_scope_type == "SITE":
                    if sh_site_id is not None and sh_site_id != matrix_site_id:
                        continue
                    if sh_site_id is None:
                        continue

                # 3. CLIENT-scoped shift: must match matrix client
                elif sh_scope_type == "CLIENT":
                    if matrix_client_id is not None and sh_client_id is not None and sh_client_id != matrix_client_id:
                        continue
                    if sh_site_id is not None and sh_site_id != matrix_site_id:
                        continue

                # 4. Any other shift with an explicit site_id:
                elif sh_site_id is not None and sh_site_id != matrix_site_id:
                    continue
            is_off = bool(sh.get("is_off_day"))
            sh_name = sh.get("name") or "Shift"
            sh_code = _normalize_shift_code(sh.get("code"), sh_name, is_off)
            start = sh.get("start_time") or ""
            end = sh.get("end_time") or ""
            time_label = f"{start} - {end} WIB" if start and end else ("OFF" if is_off else "-")
            header_code = "OFF" if is_off and sh_code in {"O", "OFF", "L", "LIBUR"} else sh_code
            key = "O" if is_off else sh_code
            if key not in legend_map or (is_off and not legend_map[key].get("start_time")):
                legend_map[key] = {
                    "id": sh.get("id"),
                    "code": "O" if is_off else sh_code,
                    "header_code": header_code,
                    "name": sh_name,
                    "time": time_label,
                    "start_time": start,
                    "end_time": end,
                    "grace_minutes": sh.get("grace_minutes", 10),
                    "minimum_work_minutes": sh.get("minimum_work_minutes", 0),
                    "is_off": is_off,
                    "badge_class": _get_badge_class(sh_code, is_off, sh_name),
                }

    # Also capture shifts from roster records that might not be in shift_options
    for r in rosters:
        is_off = bool(r.get("is_off_day"))
        sh_name = r.get("shift_name") or ("Off Day" if is_off else "Shift")
        sh_code = _normalize_shift_code(r.get("shift_code"), sh_name, is_off)
        start = r.get("start_time") or ""
        end = r.get("end_time") or ""
        time_label = f"{start} - {end} WIB" if start and end else ("OFF" if is_off else "-")
        header_code = "OFF" if is_off and sh_code in {"O", "OFF", "L", "LIBUR"} else sh_code
        key = "O" if is_off else sh_code
        if key not in legend_map:
            legend_map[key] = {
                "id": r.get("shift_id"),
                "code": "O" if is_off else sh_code,
                "header_code": header_code,
                "name": sh_name,
                "time": time_label,
                "start_time": start,
                "end_time": end,
                "grace_minutes": r.get("grace_minutes", 10),
                "minimum_work_minutes": r.get("minimum_work_minutes", 0),
                "is_off": is_off,
                "badge_class": _get_badge_class(sh_code, is_off, sh_name),
            }

    # Order legend: Work shifts first by operational sequence, Off (O) last
    work_legends = [v for k, v in legend_map.items() if not v["is_off"]]

    def _shift_order_key(item: dict[str, Any]) -> tuple:
        code_upper = (item.get("code") or "").upper()
        name_lower = (item.get("name") or "").lower()
        start_time = item.get("start_time") or ""

        if "pagi" in name_lower or code_upper in {"P", "SP", "P1"} or ("06:00" <= start_time < "12:00"):
            rank = 1
        elif "siang" in name_lower or "sore" in name_lower or code_upper in {"S", "SS", "S1", "SR"} or ("12:00" <= start_time < "18:00"):
            rank = 2
        elif "malam" in name_lower or code_upper in {"M", "SM", "M1"} or (start_time >= "18:00" or ("00:00" <= start_time < "06:00")):
            rank = 3
        else:
            rank = 4

        return (rank, start_time or "99:99", code_upper)

    work_legends.sort(key=_shift_order_key)
    off_legends = [v for k, v in legend_map.items() if v["is_off"]]
    ordered_legend = work_legends + off_legends

    # Header shift codes: sequential codes separated by ' | '
    raw_header_codes = [
        item.get("header_code") or ("OFF" if item.get("is_off") else item.get("code", ""))
        for item in ordered_legend
        if item.get("code")
    ]
    seen_codes = set()
    header_shift_codes = []
    for c in raw_header_codes:
        if c not in seen_codes:
            seen_codes.add(c)
            header_shift_codes.append(c)

    if not work_legends:
        header_shift_codes = ["P", "S", "M", "OFF"]

    header_shift_strip = " | ".join(header_shift_codes)

    return {
        "month_key": actual_month_key,
        "month_label": month_label,
        "year": year,
        "month": month,
        "days_in_month": days_in_month,
        "days": days,
        "rows": rows,
        "row_count": len(rows),
        "daily_totals": daily_totals,
        "grand_total_hk": grand_total_hk,
        "grand_total_off": grand_total_off,
        "legend": ordered_legend,
        "header_shift_codes": header_shift_codes,
        "header_shift_strip": header_shift_strip,
        "project_name": project_name or "",
        "period_label": (
            f"{start_dt.day:02d} - {end_dt.day:02d} {MONTH_NAMES_ID[start_dt.month]} {start_dt.year}"
            if start_dt.year == end_dt.year and start_dt.month == end_dt.month
            else f"{start_dt.day:02d} {MONTH_NAMES_ID[start_dt.month]} {start_dt.year} - {end_dt.day:02d} {MONTH_NAMES_ID[end_dt.month]} {end_dt.year}"
        ),
        "signatures": _normalize_operational_signatures(signatures),
    }
