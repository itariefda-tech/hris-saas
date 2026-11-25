"""Project-scoped 5-field deduction matrix and XLSX template/import service."""

from __future__ import annotations

from io import BytesIO
import math
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.utils.exceptions import InvalidFileException

from payroll_engine import loads_breakdown
from services.payroll_scope import project_employees

DEDUCTION_IMPORT_FIELDS: tuple[tuple[str, str], ...] = (
    ("loan", "Koperasi"),
    ("loan_office", "Pinjaman"),
    ("wagely", "Wagely"),
    ("gajiku", "Gajiku"),
    ("potongan_lain", "Lain-lain"),
)

DEDUCTION_FIELD_KEYS: tuple[str, ...] = tuple(k for k, _ in DEDUCTION_IMPORT_FIELDS)

MAX_DEDUCTION_XLSX_BYTES = 5 * 1024 * 1024  # 5 MB


def _clean_amount(value: Any) -> float:
    if value is None or value == "":
        return 0.0
    if isinstance(value, bool):
        raise ValueError("Nilai potongan tidak valid.")
    try:
        num = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("Nilai potongan harus berupa angka.") from exc
    if not math.isfinite(num) or num < 0:
        raise ValueError("Nilai potongan tidak boleh negatif atau tidak terbatas.")
    return round(num, 2)


def _extract_five_deductions(
    profile_deductions: dict[str, Any] | None,
    profile_potongan_lain: Any = 0,
    payroll_row: dict[str, Any] | None = None,
) -> dict[str, float]:
    """Extract the 5 canonical deduction values from payroll draft (if any) or profile."""
    if payroll_row:
        ded_items = loads_breakdown(payroll_row.get("deduction_json"))
        breakdown = loads_breakdown(payroll_row.get("breakdown_json"))
        b_items = ((breakdown.get("deductions") or {}).get("custom") or {}).get("items") or {}
        adj = breakdown.get("adjustment") if isinstance(breakdown.get("adjustment"), dict) else {}
        calc_cfg = ((breakdown.get("calculation_inputs") or {}).get("config") or {})

        def _pick(key: str, default: float = 0.0) -> float:
            for src in (ded_items, b_items):
                if isinstance(src, dict) and key in src and src[key] is not None:
                    return float(src[key] or 0)
            return default

        potongan_lain_val = (
            adj.get("potongan_lain")
            if "potongan_lain" in adj
            else calc_cfg.get("potongan_lain")
            if "potongan_lain" in calc_cfg
            else ded_items.get("period_adjustment")
            if "period_adjustment" in ded_items
            else ded_items.get("potongan_lain")
            if "potongan_lain" in ded_items
            else b_items.get("potongan_lain")
            if "potongan_lain" in b_items
            else payroll_row.get("potongan_lain") or 0
        )
        return {
            "loan": round(_pick("loan"), 2),
            "loan_office": round(_pick("loan_office"), 2),
            "wagely": round(_pick("wagely"), 2),
            "gajiku": round(_pick("gajiku"), 2),
            "potongan_lain": round(float(potongan_lain_val or 0), 2),
        }

    items = profile_deductions if isinstance(profile_deductions, dict) else {}
    has_explicit_other = "potongan_lain" in items
    other_val = float(items.get("potongan_lain") or 0) if has_explicit_other else 0.0
    if not has_explicit_other and not items and float(profile_potongan_lain or 0) > 0:
        other_val = float(profile_potongan_lain or 0)
    return {
        "loan": round(float(items.get("loan") or 0), 2),
        "loan_office": round(float(items.get("loan_office") or 0), 2),
        "wagely": round(float(items.get("wagely") or 0), 2),
        "gajiku": round(float(items.get("gajiku") or 0), 2),
        "potongan_lain": round(other_val, 2),
    }


def get_project_deduction_matrix(
    conn,
    *,
    tenant_id: int,
    site_id: int,
    period: str,
    period_start: str,
    period_end: str,
) -> list[dict[str, Any]]:
    """Build the per-employee 5-deduction matrix for the selected Project & period."""
    employees = project_employees(
        conn,
        tenant_id=tenant_id,
        site_id=site_id,
        period_start=period_start,
        period_end=period_end,
    )
    if not employees:
        return []

    emp_ids = [int(e["id"]) for e in employees]
    placeholders = ",".join("?" for _ in emp_ids)

    emp_numbers: dict[int, str] = {}
    for row in conn.execute(
        f"SELECT id, employee_number FROM employees WHERE id IN ({placeholders})",
        tuple(emp_ids),
    ).fetchall():
        emp_numbers[int(row["id"])] = str(row["employee_number"] or "")

    profiles_by_emp: dict[int, dict[str, Any]] = {}
    has_profiles = bool(
        conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='payroll_employee_profiles'").fetchone()
    )
    if has_profiles:
        for row in conn.execute(
            f"""
            SELECT employee_id, default_deduction_json, potongan_lain, updated_at
            FROM payroll_employee_profiles
            WHERE employee_id IN ({placeholders})
            """,
            tuple(emp_ids),
        ).fetchall():
            profiles_by_emp[int(row["employee_id"])] = dict(row)

    payroll_by_emp: dict[int, dict[str, Any]] = {}
    has_payroll = bool(
        conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='payroll'").fetchone()
    )
    if has_payroll:
        for row in conn.execute(
            f"""
            SELECT id, employee_id, status, potongan_lain, deduction_json, breakdown_json, updated_at
            FROM payroll
            WHERE period = ? AND employee_id IN ({placeholders})
              AND (site_id = ? OR site_id IS NULL)
            ORDER BY id DESC
            """,
            (period, *emp_ids, site_id),
        ).fetchall():
            eid = int(row["employee_id"])
            if eid not in payroll_by_emp:
                payroll_by_emp[eid] = dict(row)

    matrix: list[dict[str, Any]] = []
    for emp in employees:
        eid = int(emp["id"])
        prof = profiles_by_emp.get(eid) or {}
        prof_ded = loads_breakdown(prof.get("default_deduction_json"))
        pay_row = payroll_by_emp.get(eid)
        ded_values = _extract_five_deductions(
            prof_ded,
            prof.get("potongan_lain"),
            payroll_row=pay_row,
        )
        pay_status = str((pay_row or {}).get("status") or "none").lower()
        matrix.append(
            {
                "employee_id": eid,
                "employee_number": emp_numbers.get(eid, ""),
                "name": emp.get("name") or "",
                "email": emp.get("email") or "",
                "position_name": emp.get("position_name") or "",
                "deductions": ded_values,
                "profile_saved": bool(prof),
                "payroll_id": int(pay_row["id"]) if pay_row else None,
                "payroll_status": pay_status if pay_row else "none",
                "updated_at": prof.get("updated_at") or (pay_row or {}).get("updated_at") or "",
            }
        )
    return matrix


def build_project_deduction_template_xlsx(
    matrix_rows: list[dict[str, Any]],
    *,
    site_name: str,
    period: str,
) -> bytes:
    """Create a styled XLSX template pre-filled with all Project employees and 5 deduction columns."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Potongan Project"

    title_font = Font(name="Calibri", size=13, bold=True, color="1E293B")
    meta_font = Font(name="Calibri", size=10, italic=True, color="475569")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="1D4ED8", end_color="1D4ED8", fill_type="solid")
    id_fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
    thin_border = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="CBD5E1"),
        bottom=Side(style="thin", color="CBD5E1"),
    )

    ws["A1"] = f"Template Import Potongan Payroll — {site_name} ({period})"
    ws["A1"].font = title_font
    ws["A2"] = "Isi nominal (>= 0) pada 5 kolom potongan (Koperasi, Pinjaman, Wagely, Gajiku, Lain-lain). Jangan ubah kolom Employee ID."
    ws["A2"].font = meta_font

    headers = [
        "Employee ID",
        "NIP",
        "Nama Karyawan",
        "Jabatan",
        "Koperasi",
        "Pinjaman",
        "Wagely",
        "Gajiku",
        "Lain-lain",
    ]
    header_row = 4
    for col_idx, text in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=text)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center" if col_idx >= 5 or col_idx == 1 else "left", vertical="center")
        cell.border = thin_border
    ws.row_dimensions[header_row].height = 24

    for idx, row in enumerate(matrix_rows, start=header_row + 1):
        deds = row.get("deductions") or {}
        values = [
            int(row["employee_id"]),
            row.get("employee_number") or "",
            row.get("name") or "",
            row.get("position_name") or "",
            float(deds.get("loan") or 0),
            float(deds.get("loan_office") or 0),
            float(deds.get("wagely") or 0),
            float(deds.get("gajiku") or 0),
            float(deds.get("potongan_lain") or 0),
        ]
        for col_idx, val in enumerate(values, start=1):
            cell = ws.cell(row=idx, column=col_idx, value=val)
            cell.border = thin_border
            if col_idx <= 4:
                cell.fill = id_fill
                cell.alignment = Alignment(horizontal="center" if col_idx == 1 else "left", vertical="center")
            else:
                cell.number_format = "#,##0"
                cell.alignment = Alignment(horizontal="right", vertical="center")

    widths = [14, 18, 30, 24, 16, 16, 16, 16, 16]
    for col_idx, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(col_idx)].width = width
    ws.freeze_panes = f"A{header_row + 1}"

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def parse_project_deduction_xlsx(
    file_bytes: bytes,
    *,
    valid_employee_ids: set[int],
) -> list[dict[str, Any]]:
    """Parse and validate an uploaded 5-column deduction XLSX against Project employee IDs."""
    if not file_bytes:
        raise ValueError("File XLSX kosong.")
    if len(file_bytes) > MAX_DEDUCTION_XLSX_BYTES:
        raise ValueError("Ukuran file XLSX melebihi batas maksimal 5 MB.")

    try:
        wb = load_workbook(BytesIO(file_bytes), read_only=True, data_only=True)
    except (InvalidFileException, OSError, ValueError) as exc:
        raise ValueError("File tidak dapat dibaca sebagai workbook XLSX yang valid.") from exc

    try:
        ws = wb.active
        if ws is None:
            raise ValueError("Workbook XLSX tidak memiliki worksheet aktif.")

        header_map: dict[str, int] | None = None
        header_row_idx = 0
        expected_headers = {
            "employee id": "employee_id",
            "koperasi": "loan",
            "pinjaman": "loan_office",
            "wagely": "wagely",
            "gajiku": "gajiku",
            "lain-lain": "potongan_lain",
            "lain lain": "potongan_lain",
            "other deductions": "potongan_lain",
        }

        rows_iter = ws.iter_rows(values_only=True)
        for row_idx, row_vals in enumerate(rows_iter, start=1):
            if not row_vals:
                continue
            normalized = [str(c or "").strip().lower() for c in row_vals]
            if "employee id" in normalized and "koperasi" in normalized:
                header_map = {}
                for col_idx, col_name in enumerate(normalized):
                    key = expected_headers.get(col_name)
                    if key and key not in header_map:
                        header_map[key] = col_idx
                header_row_idx = row_idx
                break

        if not header_map or "employee_id" not in header_map:
            raise ValueError("Header template tidak ditemukan. Gunakan tombol Export Template XLSX terlebih dahulu.")

        missing_cols = [label for key, label in DEDUCTION_IMPORT_FIELDS if key not in header_map]
        if missing_cols:
            raise ValueError(f"Kolom potongan wajib tidak ditemukan: {', '.join(missing_cols)}.")

        parsed: list[dict[str, Any]] = []
        seen_ids: set[int] = set()
        for row_idx, row_vals in enumerate(rows_iter, start=header_row_idx + 1):
            if not row_vals or all(v is None or str(v).strip() == "" for v in row_vals):
                continue

            raw_emp_id = row_vals[header_map["employee_id"]] if header_map["employee_id"] < len(row_vals) else None
            if raw_emp_id is None or str(raw_emp_id).strip() == "":
                raise ValueError(f"Baris {row_idx}: Employee ID wajib diisi.")
            try:
                if isinstance(raw_emp_id, bool):
                    raise ValueError()
                emp_id = int(float(str(raw_emp_id).strip()))
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Baris {row_idx}: Employee ID '{raw_emp_id}' tidak valid.") from exc

            if emp_id not in valid_employee_ids:
                raise ValueError(f"Baris {row_idx}: Employee ID {emp_id} bukan anggota Project terpilih.")
            if emp_id in seen_ids:
                raise ValueError(f"Baris {row_idx}: Employee ID {emp_id} duplikat di file XLSX.")
            seen_ids.add(emp_id)

            item: dict[str, Any] = {"employee_id": emp_id}
            for key, label in DEDUCTION_IMPORT_FIELDS:
                col_idx = header_map[key]
                raw_val = row_vals[col_idx] if col_idx < len(row_vals) else 0
                try:
                    item[key] = _clean_amount(raw_val)
                except ValueError as exc:
                    raise ValueError(f"Baris {row_idx} ({label}): {exc}") from exc
            parsed.append(item)

        if not parsed:
            raise ValueError("Tidak ada baris karyawan pada file XLSX yang diunggah.")
        return parsed
    finally:
        wb.close()
