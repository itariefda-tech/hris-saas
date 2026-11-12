"""Payroll Generation Readiness Diagnostic Service.

Pre-flight verification for Payroll Generation. Determines whether payroll
can be successfully calculated and saved for a project cohort or individual
employee, reporting all missing requirements and explaining why employee X
cannot be generated.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import sqlite3
from typing import Any

from services.payroll_scope import project_employees


def _table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table_name,)
    ).fetchone()
    return bool(row)


def evaluate_employee_generate_readiness(
    conn: sqlite3.Connection,
    *,
    tenant_id: int,
    site_id: int,
    employee_id: int,
    period: str,
    period_start: str,
    period_end: str,
    cutoff_scheme: str = "MID_MONTH",
    site_dict: dict | None = None,
) -> dict[str, Any]:
    """Evaluate whether an individual employee is ready for Payroll Generate."""
    emp_row = conn.execute(
        "SELECT id, tenant_id, nik, email, name, status_nikah, number_of_dependents, is_active "
        "FROM employees WHERE id = ? AND tenant_id = ?",
        (employee_id, tenant_id),
    ).fetchone()

    if not emp_row:
        return {
            "employee_id": employee_id,
            "employee_name": "Tidak Ditemukan",
            "employee_email": "",
            "position_id": None,
            "position_name": None,
            "is_ready": False,
            "status": "BLOCKED",
            "blockers": ["Data karyawan tidak ditemukan dalam tenant ini."],
            "warnings": [],
            "explanation": f"Employee ID #{employee_id} tidak ditemukan dalam tenant aktif.",
            "details": {},
            "action_links": [],
        }

    employee = dict(emp_row)
    emp_email = (employee.get("email") or "").strip().lower()
    emp_name = employee.get("name") or emp_email

    blockers: list[str] = []
    warnings: list[str] = []
    action_links: list[dict[str, str]] = []

    # 1. Assignment & Position
    assignment_row = conn.execute(
        """
        SELECT a.id, a.position_id, p.name AS position_name, a.status AS assignment_status
        FROM assignments a
        LEFT JOIN positions p ON p.id = a.position_id AND p.tenant_id = a.tenant_id
        WHERE a.tenant_id = ? AND a.employee_id = ? AND a.site_id = ?
          AND upper(COALESCE(a.status, 'ACTIVE')) IN ('ACTIVE', 'ENDED')
          AND a.start_date <= ? AND (a.end_date IS NULL OR a.end_date = '' OR a.end_date >= ?)
        ORDER BY a.start_date DESC LIMIT 1
        """,
        (tenant_id, employee_id, site_id, period_end, period_start),
    ).fetchone()

    pos_id = assignment_row["position_id"] if assignment_row else None
    pos_name = assignment_row["position_name"] if assignment_row else None

    if not assignment_row:
        warnings.append(
            f"Tidak ada penempatan (assignment) aktif atau tercatat untuk {emp_name} di Project ini pada periode {period_start} s/d {period_end}."
        )

    # 2. Salary Base / Compensation Rate
    salary_amount = 0.0
    salary_source = "none"
    salary_label = "Belum ada nominal gaji"

    # Check 2a: Direct payroll profile
    if _table_exists(conn, "payroll_employee_profiles"):
        profile_row = conn.execute(
            """
            SELECT id, salary_base, late_deduction_rate, absent_deduction_rate, bpjs_enabled, tax_status
            FROM payroll_employee_profiles
            WHERE employee_id = ?
            ORDER BY id DESC LIMIT 1
            """,
            (employee_id,),
        ).fetchone()
        if profile_row and float(profile_row["salary_base"] or 0) > 0:
            salary_amount = float(profile_row["salary_base"])
            salary_source = "profile"
            salary_label = f"Profil Gaji Karyawan (Rp {salary_amount:,.0f})"

    # Check 2b: Latest payroll record
    if salary_amount <= 0 and _table_exists(conn, "payroll"):
        latest_row = conn.execute(
            """
            SELECT salary_base FROM payroll
            WHERE lower(employee_email) = ? AND (site_id = ? OR branch_id = ?) AND salary_base > 0
            ORDER BY period DESC, id DESC LIMIT 1
            """,
            (emp_email, site_id, site_id),
        ).fetchone()
        if latest_row and float(latest_row["salary_base"] or 0) > 0:
            salary_amount = float(latest_row["salary_base"])
            salary_source = "latest"
            salary_label = f"Riwayat Payroll Sebelumnya (Rp {salary_amount:,.0f})"

    # Check 2c: Project Position Rate fallback
    if salary_amount <= 0 and pos_id and _table_exists(conn, "payroll_compensation_revisions"):
        rev_row = conn.execute(
            """
            SELECT v.id, v.status, l.value_decimal
            FROM payroll_compensation_revisions v
            JOIN payroll_compensation_records r ON r.id = v.record_id AND r.tenant_id = v.tenant_id
            JOIN payroll_compensation_lines l ON l.revision_id = v.id AND l.component_code = 'BASE'
            WHERE v.tenant_id = ? AND r.site_id = ? AND r.position_id = ? AND r.record_type = 'SITE_POSITION_RATE'
              AND v.status IN ('APPROVED', 'PENDING_APPROVAL', 'DRAFT')
            ORDER BY CASE v.status WHEN 'APPROVED' THEN 1 WHEN 'PENDING_APPROVAL' THEN 2 ELSE 3 END, v.id DESC LIMIT 1
            """,
            (tenant_id, site_id, pos_id),
        ).fetchone()
        if rev_row and float(rev_row["value_decimal"] or 0) > 0:
            salary_amount = float(rev_row["value_decimal"])
            salary_source = "position_fallback"
            salary_label = f"Tarif Standar Jabatan '{pos_name}' (Rp {salary_amount:,.0f} - {rev_row['status']})"

    salary_ready = salary_amount > 0
    if not salary_ready:
        blockers.append(
            f"Gaji Pokok belum ada: Belum ada profil gaji karyawan {emp_name} maupun tarif standar untuk jabatan '{pos_name or 'Posisi Belum Diatur'}' di Project ini."
        )
        action_links.append({"type": "salary", "label": "Atur Gaji / Tarif Jabatan", "target": "#pdProjectRatesCard"})

    # 3. Timesheet Status & Lock (ADR-005 Authority)
    timesheet_ready = False
    ts_row = None
    if _table_exists(conn, "timesheets"):
        # First check with site_id scoping
        ts_row = conn.execute(
            """
            SELECT id, status, is_active, locked_at, timesheet_version
            FROM timesheets
            WHERE employee_id = ? AND period_start = ? AND period_end = ?
              AND (site_id = ? OR site_id IS NULL)
              AND is_active = 1
            ORDER BY CASE WHEN site_id = ? THEN 1 ELSE 2 END, timesheet_version DESC, id DESC LIMIT 1
            """,
            (employee_id, period_start, period_end, site_id, site_id),
        ).fetchone()

    if not ts_row:
        blockers.append(
            f"Timesheet periode {period_start} s/d {period_end} belum dibuat untuk karyawan ini."
        )
        action_links.append({"type": "timesheet", "label": "Buka Modul Timesheet", "target": "/admin/timesheets"})
    else:
        ts_status = str(ts_row["status"] or "").lower()
        ts_locked = bool(ts_row["locked_at"])
        if ts_status != "approved":
            blockers.append(
                f"Timesheet periode {period_start} s/d {period_end} masih berstatus '{ts_row['status']}' (wajib disetujui / approved oleh atasan)."
            )
            action_links.append({"type": "timesheet", "label": "Approve Timesheet", "target": "/admin/timesheets"})
        elif not ts_locked:
            blockers.append(
                f"Timesheet periode {period_start} s/d {period_end} sudah approved tetapi belum dikunci ('locked_at' kosong). Wajib di-lock sebelum Payroll diproses."
            )
            action_links.append({"type": "timesheet", "label": "Kunci Timesheet", "target": "/admin/timesheets"})
        else:
            timesheet_ready = True

    # 4. Overtime Period Lock (ADR-005 Authority)
    overtime_ready = False
    ot_lock_row = None
    if timesheet_ready and ts_row and _table_exists(conn, "overtime_period_locks"):
        ot_lock_row = conn.execute(
            """
            SELECT id, status, locked_at, lock_version
            FROM overtime_period_locks
            WHERE timesheet_id = ? AND is_active = 1 AND status = 'locked'
            ORDER BY lock_version DESC, id DESC LIMIT 1
            """,
            (ts_row["id"],),
        ).fetchone()

        if not ot_lock_row:
            blockers.append(
                "Periode lembur (Overtime Period Lock) belum berstatus 'locked' untuk timesheet ini. Wajib dikunci di modul Overtime (termasuk bila lembur nihil)."
            )
            action_links.append({"type": "overtime", "label": "Kunci Periode Overtime", "target": "/admin/overtime"})
        else:
            overtime_ready = True

        if _table_exists(conn, "overtime_requests"):
            pending_ot = conn.execute(
                """
                SELECT count(*) FROM overtime_requests
                WHERE timesheet_id = ? AND status IN ('draft', 'submitted', 'pending')
                """,
                (ts_row["id"],),
            ).fetchone()
            if pending_ot and pending_ot[0] > 0:
                warnings.append(
                    f"Ada {pending_ot[0]} pengajuan lembur yang masih berstatus draft/pending untuk periode ini."
                )
    elif not timesheet_ready:
        blockers.append("Pemeriksaan lembur terhalang karena Timesheet belum disetujui & dikunci.")

    # 5. BPJS Setup (PPU 2026)
    bpjs_ready = True
    bpjs_active_in_finance = False
    if _table_exists(conn, "employee_payroll_finance_profiles"):
        fin_row = conn.execute(
            """
            SELECT bpjs_health_status, bpjs_employment_status, bpjs_health_number, bpjs_employment_number,
                   ptkp_status, tax_status, tax_number
            FROM employee_payroll_finance_profiles
            WHERE employee_id = ? AND deleted_at IS NULL
            """,
            (employee_id,),
        ).fetchone()
        if fin_row:
            bpjs_active_in_finance = any(
                str(fin_row[k] or "").upper() == "ACTIVE"
                for k in ("bpjs_health_status", "bpjs_employment_status")
            )

    # If employee has BPJS active, check if official BPJS setup is complete
    if bpjs_active_in_finance and _table_exists(conn, "payroll_setup_employee_policy_revisions"):
        # Check employee policy
        emp_bpjs_rev = conn.execute(
            """
            SELECT id, settings_json FROM payroll_setup_employee_policy_revisions
            WHERE tenant_id = ? AND site_id = ? AND employee_id = ?
            ORDER BY id DESC LIMIT 1
            """,
            (tenant_id, site_id, employee_id),
        ).fetchone()
        if not emp_bpjs_rev and _table_exists(conn, "payroll_setup_configuration_revisions"):
            emp_bpjs_rev = conn.execute(
                """
                SELECT id, settings_json FROM payroll_setup_configuration_revisions
                WHERE tenant_id = ? AND site_id = ? AND period = ?
                ORDER BY version_no DESC LIMIT 1
                """,
                (tenant_id, site_id, period),
            ).fetchone()
        if not emp_bpjs_rev:
            warnings.append(
                f"Setup BPJS Employee {emp_name} belum disimpan resmi. Generator akan menggunakan aturan default BPJS PPU 2026."
            )
        else:
            try:
                settings = json.loads(emp_bpjs_rev["settings_json"] or "{}")
                bpjs_policy = settings.get("bpjs_policy") or {}
                health_wage = float(bpjs_policy.get("health_wage") or 0)
                tk_wage = float(bpjs_policy.get("tk_wage") or 0)
                participation = bpjs_policy.get("participation") or {}
                if participation.get("HEALTH") == "ACTIVE" and health_wage <= 0:
                    warnings.append(
                        f"Nominal upah yang dilaporkan untuk BPJS Kesehatan belum diisi lengkap."
                    )
                if any(participation.get(p) == "ACTIVE" for p in ("JHT", "JKK", "JKM")) and tk_wage <= 0:
                    warnings.append(
                        f"Nominal upah yang dilaporkan untuk BPJS Ketenagakerjaan belum diisi lengkap."
                    )
            except Exception:
                pass

    # 6. PPh21 Setup (PP58/PMK168 2026)
    tax_ready = True
    if _table_exists(conn, "payroll_setup_employee_policy_revisions"):
        emp_tax_rev = conn.execute(
            """
            SELECT id, settings_json FROM payroll_setup_employee_policy_revisions
            WHERE tenant_id = ? AND site_id = ? AND employee_id = ?
            ORDER BY id DESC LIMIT 1
            """,
            (tenant_id, site_id, employee_id),
        ).fetchone()
        if not emp_tax_rev and _table_exists(conn, "payroll_setup_configuration_revisions"):
            emp_tax_rev = conn.execute(
                """
                SELECT id, settings_json FROM payroll_setup_configuration_revisions
                WHERE tenant_id = ? AND site_id = ? AND period = ?
                ORDER BY version_no DESC LIMIT 1
                """,
                (tenant_id, site_id, period),
            ).fetchone()
        if emp_tax_rev:
            try:
                settings = json.loads(emp_tax_rev["settings_json"] or "{}")
                tax_policy = settings.get("pph21_policy") or {}
                if str(tax_policy.get("identity_status") or "").upper() == "NO_VALID_ID":
                    blockers.append("Identitas pajak (NIK/NPWP) berstatus 'NO_VALID_ID' (belum valid). Lengkapi sebelum Generate.")
                if str(tax_policy.get("facility") or "").upper() == "DTP_REVIEW":
                    blockers.append("Perlakuan fasilitas PPh21 berstatus DTP_REVIEW (belum didukung dan memblokir Generate).")
                if str(tax_policy.get("tax_subject") or "").upper() == "NON_RESIDENT":
                    blockers.append("Kewajiban pajak luar negeri (PPh26) belum didukung dan memblokir Generate.")
            except Exception:
                pass

    # 7. Existing Payroll Record Status
    existing_payroll_row = None
    existing_payroll_status = None
    if _table_exists(conn, "payroll"):
        existing_payroll_row = conn.execute(
            """
            SELECT id, status, total_gaji, updated_at
            FROM payroll
            WHERE lower(employee_email) = ? AND period = ?
            ORDER BY id DESC LIMIT 1
            """,
            (emp_email, period),
        ).fetchone()
        if existing_payroll_row:
            existing_payroll_status = str(existing_payroll_row["status"] or "").lower()
            if existing_payroll_status == "approved":
                blockers.append(
                    f"Payroll periode {period} untuk {emp_name} sudah berstatus 'approved' dan telah dikunci. Tidak dapat digenerate ulang."
                )

    # 8. Tier 1 (Scope Project / Fallback): Gross Salary Readiness
    # Gross salary can be calculated globally from base salary / position rate without real attendance/overtime
    gross_ready = salary_ready and (salary_amount > 0)
    gross_blockers: list[str] = []
    if not gross_ready:
        gross_blockers.append("Gaji Pokok / Rate Kompensasi Jabatan belum ada (Scope Project belum lengkap).")

    # 9. Tier 2 (Scope Personal & Kehadiran): Net Salary Final Readiness
    # Net salary requires gross components + approved/locked timesheet + overtime locked + statutory policies
    is_ready = len(blockers) == 0
    status = "READY" if is_ready and not warnings else "WARNING" if is_ready else "BLOCKED"
    tier_status = "NET_READY" if is_ready else ("GROSS_READY" if gross_ready else "BLOCKED")

    if is_ready:
        explanation = (
            f"Karyawan {emp_name} (Jabatan: {pos_name or 'Umum'}) SIAP untuk Generate Payroll (Net Final). "
            f"Prasyarat utama terpenuhi: Gaji Bruto {salary_label}, Timesheet #{ts_row['id'] if ts_row else '-'} "
            f"approved & locked, Overtime locked."
        )
    elif gross_ready:
        explanation = (
            f"Karyawan {emp_name} (Jabatan: {pos_name or 'Umum'}) SUDAH SIAP Gaji Bruto (Gross) Rp {salary_amount:,.0f} "
            f"({salary_label}). Namun untuk Gaji Net final masih menunggu penguncian operasional:\n"
            + "\n".join(f"• {b}" for b in blockers)
        )
    else:
        explanation = (
            f"Karyawan {emp_name} (Jabatan: {pos_name or 'Belum Diatur'}) BELUM BISA di-generate "
            f"karena komponen gaji belum diatur dan terdapat kendala operasional:\n"
            + "\n".join(f"• {b}" for b in blockers)
        )

    return {
        "employee_id": employee_id,
        "employee_name": emp_name,
        "employee_nik": (employee.get("nik") or "") if isinstance(employee, dict) else "",
        "employee_email": emp_email,
        "position_id": pos_id,
        "position_name": pos_name,
        "is_ready": is_ready,
        "net_ready": is_ready,
        "gross_ready": gross_ready,
        "tier_status": tier_status,
        "gross_amount": salary_amount,
        "gross_source": salary_source,
        "gross_label": salary_label,
        "gross_blockers": gross_blockers,
        "status": status,
        "blockers": blockers,
        "warnings": warnings,
        "explanation": explanation,
        "details": {
            "salary": {
                "ready": salary_ready,
                "amount": salary_amount,
                "source": salary_source,
                "label": salary_label,
            },
            "timesheet": {
                "ready": timesheet_ready,
                "exists": bool(ts_row),
                "timesheet_id": ts_row["id"] if ts_row else None,
                "status": ts_row["status"] if ts_row else None,
                "is_locked": bool(ts_row["locked_at"]) if ts_row else False,
                "locked_at": ts_row["locked_at"] if ts_row else None,
            },
            "overtime": {
                "ready": overtime_ready,
                "is_locked": bool(ot_lock_row),
                "lock_id": ot_lock_row["id"] if ot_lock_row else None,
            },
            "bpjs": {
                "ready": bpjs_ready,
                "active_in_finance": bpjs_active_in_finance,
            },
            "tax": {
                "ready": tax_ready,
            },
            "existing_payroll": {
                "exists": bool(existing_payroll_row),
                "status": existing_payroll_status,
                "payroll_id": existing_payroll_row["id"] if existing_payroll_row else None,
            },
        },
        "action_links": action_links,
    }


def evaluate_project_generate_readiness(
    conn: sqlite3.Connection,
    *,
    tenant_id: int,
    site_id: int,
    period: str,
    period_start: str,
    period_end: str,
    employee_id: int | None = None,
    site_dict: dict | None = None,
) -> dict[str, Any]:
    """Evaluate generate readiness for all employees in a project cohort."""
    site_name = (site_dict.get("name") if site_dict else None) or f"Site #{site_id}"
    cutoff_scheme = (
        (site_dict.get("payroll_cutoff_scheme") if site_dict else None)
        or "MID_MONTH"
    )

    cohort = project_employees(
        conn,
        tenant_id=tenant_id,
        site_id=site_id,
        period_start=period_start,
        period_end=period_end,
    )

    if employee_id is not None:
        cohort = [emp for emp in cohort if emp.get("id") == employee_id]
        if not cohort:
            # Maybe the employee is not in cohort but assigned, try anyway
            cohort = [{"id": employee_id, "name": f"Employee #{employee_id}", "email": ""}]

    evaluated_employees: list[dict[str, Any]] = []
    ready_count = 0
    blocked_count = 0
    warning_count = 0

    for emp in cohort:
        emp_id = emp.get("id")
        res = evaluate_employee_generate_readiness(
            conn,
            tenant_id=tenant_id,
            site_id=site_id,
            employee_id=emp_id,
            period=period,
            period_start=period_start,
            period_end=period_end,
            cutoff_scheme=cutoff_scheme,
            site_dict=site_dict,
        )
        if res["status"] == "READY":
            ready_count += 1
        elif res["status"] == "WARNING":
            warning_count += 1
            ready_count += 1
        else:
            blocked_count += 1

        evaluated_employees.append(res)

    # Sort evaluated employees: BLOCKED first, then WARNING, then READY
    status_order = {"BLOCKED": 0, "WARNING": 1, "READY": 2}
    evaluated_employees.sort(key=lambda item: (status_order.get(item["status"], 3), item["employee_name"]))

    total = len(evaluated_employees)
    gross_ready_count = sum(1 for e in evaluated_employees if e.get("gross_ready"))
    gross_blocked_count = total - gross_ready_count
    gross_only_count = sum(1 for e in evaluated_employees if e.get("gross_ready") and not e.get("net_ready"))
    net_ready_count = ready_count
    net_blocked_count = blocked_count

    # Check project-level setup presence
    has_project_policy = False
    if _table_exists(conn, "payroll_setup_configuration_revisions"):
        rev_count = conn.execute(
            "SELECT count(*) as cnt FROM payroll_setup_configuration_revisions WHERE tenant_id = ? AND site_id = ? AND period = ?",
            (tenant_id, site_id, period)
        ).fetchone()
        has_project_policy = bool(rev_count and rev_count["cnt"] > 0)

    # Tier 1 Gross Summary (Scope Project)
    if total == 0:
        gross_status = "EMPTY"
        gross_title = "Tidak Ada Karyawan"
        gross_message = f"Tidak ada karyawan aktif pada Project {site_name}."
    elif gross_ready_count == total:
        gross_status = "GROSS_ALL_READY"
        gross_title = "Gaji Bruto (Gross) Siap Semua"
        gross_message = f"Seluruh {total} karyawan telah memiliki komponen gaji (Gross Salary siap dihitung secara global)."
    elif gross_ready_count > 0:
        gross_status = "GROSS_PARTIAL"
        gross_title = "Sebagian Gaji Bruto Siap"
        gross_message = f"{gross_ready_count} dari {total} karyawan memiliki komponen gaji (Gross), {gross_blocked_count} belum memiliki gaji pokok/rate jabatan."
    else:
        gross_status = "GROSS_NONE"
        gross_title = "Gaji Bruto Belum Diatur"
        gross_message = f"Belum ada komponen gaji pokok / rate jabatan yang terpetakan untuk karyawan di Project {site_name}."

    # Tier 2 Net Final & Overall Summary
    if total == 0:
        overall_status = "EMPTY"
        overall_status_code = "EMPTY"
        overall_title = "Tidak Ada Karyawan"
        overall_message = f"Tidak ada karyawan dengan penempatan aktif di Project {site_name} pada periode {period} ({period_start} s/d {period_end})."
    elif blocked_count == 0:
        overall_status = "READY"
        overall_status_code = "ALL_READY"
        overall_title = "Sudah Siap Semua (Net Final)"
        overall_message = f"Seluruh {total} karyawan pada Project {site_name} periode {period} SUDAH SIAP untuk Generate Slip Gaji Net final! Prasyarat lengkap: Gaji Pokok, Timesheet approved & locked, Overtime locked."
    elif blocked_count == total:
        overall_status = "BLOCKED"
        overall_status_code = "ALL_BLOCKED"
        if gross_ready_count == total:
            overall_title = "Belum Siap Semua (Menunggu Kehadiran)"
            overall_message = (
                f"Gaji Bruto (Gross) sudah siap untuk seluruh ({total}) karyawan dari Scope Project. "
                f"Namun untuk Gaji Net final, seluruh karyawan belum bisa digenerate karena Timesheet/Lembur belum disetujui & dikunci di modul Kehadiran."
            )
        elif gross_ready_count > 0:
            overall_title = "Belum Siap Semua"
            overall_message = (
                f"Gaji Bruto (Gross) siap untuk {gross_ready_count} karyawan ({gross_blocked_count} belum ada gaji). "
                f"Untuk Gaji Net final, semua ({total}) karyawan masih menunggu Timesheet/Lembur dikunci atau kelengkapan personal."
            )
        else:
            overall_title = "Belum Siap Semua"
            overall_message = (
                f"Semua ({total}) karyawan pada Project {site_name} periode {period} belum siap untuk digenerate. "
                f"Komponen gaji Scope Project belum diatur dan data kehadiran belum dikunci."
            )
    else:
        overall_status = "BLOCKED"
        overall_status_code = "PARTIAL_BLOCKED"
        overall_title = "Ada yang Belum Siap"
        overall_message = (
            f"Ada {blocked_count} dari {total} karyawan yang belum siap digenerate Net final ({ready_count} karyawan sudah siap). "
            f"Gaji Bruto (Gross) siap untuk {gross_ready_count} karyawan. Periksa rincian kendala karyawan di bawah."
        )

    return {
        "site_id": site_id,
        "site_name": site_name,
        "period": period,
        "period_start": period_start,
        "period_end": period_end,
        "cutoff_scheme": cutoff_scheme,
        "total_employees": total,
        "ready_count": ready_count,
        "blocked_count": blocked_count,
        "unready_count": blocked_count,
        "warning_count": warning_count,
        "gross_ready_count": gross_ready_count,
        "gross_blocked_count": gross_blocked_count,
        "gross_only_count": gross_only_count,
        "gross_status": gross_status,
        "gross_title": gross_title,
        "gross_message": gross_message,
        "net_ready_count": net_ready_count,
        "net_blocked_count": net_blocked_count,
        "has_project_policy": has_project_policy,
        "overall_status": overall_status,
        "overall_status_code": overall_status_code,
        "overall_title": overall_title,
        "overall_message": overall_message,
        "is_all_ready": blocked_count == 0 and total > 0,
        "is_all_blocked": blocked_count == total and total > 0,
        "is_partial_blocked": 0 < blocked_count < total,
        "employees": evaluated_employees,
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
    }
