"""Read-only Payroll source diagnostics. Never authorizes or calculates a GMI run."""
from __future__ import annotations
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import math
import sqlite3

from services.payroll_components import COMPONENT_CONTRACT_VERSION, POLICY_IDS


READINESS_VERSION = "payroll.readiness.v1"
RUN_TYPES = {"REGULAR", "THR", "BONUS", "OFF_CYCLE", "FINAL_PAY", "ADJUSTMENT", "CORRECTION"}
_SEVERITY = {"READY": 0, "WARNING": 1, "BLOCKED": 2}


def aggregate_status(checks: list[dict], stage: str) -> str:
    return max((c["status"] for c in checks if stage in c["stages"]),
               key=lambda status: _SEVERITY[status], default="READY")


def _iso(value: str) -> date:
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError("invalid_readiness_period")
    return parsed


def _positive(value) -> bool:
    try:
        return math.isfinite(float(value)) and float(value) > 0
    except (ValueError, TypeError):
        return False


def _coverage(rows: list[dict], days: set[str]) -> tuple[bool, bool]:
    counts = [sum(row["start_date"] <= day <= (row.get("end_date") or "9999-12-31") for row in rows) for day in days]
    return all(count == 1 for count in counts), any(count > 1 for count in counts)


class PayrollReadinessService:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        self.tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}

    def _rows(self, table: str, where: str, params: tuple) -> list[dict]:
        if table not in self.tables:
            return []
        return [dict(r) for r in self.conn.execute(f"SELECT * FROM {table} WHERE {where} ORDER BY id", params)]

    def evaluate(self, *, tenant_id: int, employee_id: int, period_start: str, period_end: str,
                 run_type: str, client_id: int | None = None, site_id: int | None = None,
                 owner_links: dict[str, str] | None = None) -> dict:
        start, end = _iso(period_start), _iso(period_end)
        if end < start or (end - start).days > 365 or run_type not in RUN_TYPES:
            raise ValueError("invalid_readiness_period_or_run_type")
        employees = self._rows("employees", "id=? AND tenant_id=?", (employee_id, tenant_id))
        if len(employees) != 1:
            raise PermissionError("payroll_readiness_employee_scope_denied")
        employee = employees[0]
        overlap = "employee_id=? AND tenant_id=? AND start_date<=? AND (end_date IS NULL OR end_date='' OR end_date>=?)"
        assignments = self._rows("assignments", overlap + " AND upper(status) IN ('ACTIVE','ENDED')",
                                 (employee_id, tenant_id, period_end, period_start))
        sites = {r["id"]: r for r in self._rows("sites", "tenant_id=? AND id IN (SELECT site_id FROM assignments WHERE employee_id=? AND tenant_id=?)", (tenant_id, employee_id, tenant_id))} if assignments else {}
        # Do not return a partial Employee payroll view that hides another Site slice.
        if client_id is not None or site_id is not None:
            if not assignments or any(
                r.get("site_id") not in sites
                or (site_id is not None and r.get("site_id") != site_id)
                or (client_id is not None and sites[r["site_id"]].get("client_id") != client_id)
                for r in assignments
            ):
                raise PermissionError("payroll_readiness_site_scope_denied")

        facts = {"employee": employee, "assignments": assignments}
        checks = []
        links = owner_links or {}

        def add(key, status, reason, message, owner, rows=(), stages=("CALCULATION", "PAYMENT"), policies=()):
            checks.append({"key": key, "status": status, "reason_code": reason, "message": message,
                           "owner": owner, "resolution_url": links.get(owner), "stages": list(stages),
                           "policy_ids": list(policies),
                           "source_records": [{"id": r.get("id"), "revision": r.get("timesheet_version")
                                               or r.get("lock_version") or r.get("updated_at") or r.get("created_at")}
                                              for r in rows]})

        add("employee", "READY", "canonical_employee_found", "Identitas Employee ditemukan.", "employee", employees)
        periods = self._rows("employee_employment_periods", overlap + " AND status IN ('ACTIVE','ENDED') AND deleted_at IS NULL",
                             (employee_id, tenant_id, period_end, period_start))
        facts["employment_periods"] = periods
        all_days = {(start + timedelta(days=n)).isoformat() for n in range((end - start).days + 1)}
        employed_days = {day for day in all_days if any(r["start_date"] <= day <= (r.get("end_date") or "9999-12-31") for r in periods)}
        full, duplicated = _coverage(periods, all_days)
        if not periods or duplicated:
            add("employment", "BLOCKED", "employment_missing_or_overlapping", "Periksa periode kerja Employee.", "employee", periods)
        else:
            add("employment", "READY" if full else "WARNING", "employment_period_found" if full else "partial_employment_period",
                "Periode kerja tersedia." if full else "Joiner/leaver: perlakuan periode parsial perlu kebijakan.", "employee", periods,
                policies=() if full else ("GMI-POL-01", "GMI-POL-05"))
        # Current is_active is deliberately not eligibility for historical/final pay.
        assignment_full, assignment_duplicate = _coverage(assignments, employed_days or all_days)
        assignment_valid = bool(assignments) and assignment_full and not assignment_duplicate and all(r.get("site_id") in sites for r in assignments)
        add("assignment", "READY" if assignment_valid else "BLOCKED",
            "dated_assignment_found" if assignment_valid else "assignment_gap_overlap_or_scope_invalid",
            "Penempatan tersedia untuk periode kerja." if assignment_valid else "Periksa tanggal dan scope penempatan.", "assignment", assignments)
        facts["sites"] = [sites[r["site_id"]] for r in assignments if r.get("site_id") in sites]

        employment = self._rows("employee_employments", "employee_id=? AND tenant_id=? AND deleted_at IS NULL", (employee_id, tenant_id))
        facts["employment"] = employment
        position_ids = {r.get("position_id") for r in assignments + employment if r.get("position_id")}
        positions = self._rows("positions", "tenant_id=? AND deleted_at IS NULL AND id IN (" + ",".join("?" for _ in position_ids) + ")", (tenant_id, *sorted(position_ids))) if position_ids else []
        valid_positions = {r["id"] for r in positions if r.get("is_active") == 1}
        facts["positions"] = [r for r in positions if r["id"] in position_ids]
        add("position", "BLOCKED" if position_ids - valid_positions else "WARNING",
            "position_invalid" if position_ids - valid_positions else "position_payroll_policy_pending",
            "Position tidak valid." if position_ids - valid_positions else "Periksa keterkaitan Position historis dengan versi kompensasi.",
            "employee", facts["positions"], policies=("GMI-POL-02",))

        profiles = self._rows("payroll_employee_profiles", "employee_id=?", (employee_id,))
        profile = profiles[0] if len(profiles) == 1 else {}
        facts["payroll_profile"] = profiles
        add("salary", "WARNING" if _positive(profile.get("salary_base")) else "BLOCKED",
            "salary_undated_policy_pending" if _positive(profile.get("salary_base")) else "salary_missing_or_invalid",
            "Gaji profil tersedia; profil current bukan authority kompensasi bertanggal efektif." if _positive(profile.get("salary_base")) else "Gaji belum tersedia atau tidak valid.",
            "payroll", profiles, policies=("GMI-POL-02",))

        if "payroll_compensation_revisions" in self.tables:
            from services.payroll_compensation import CompensationService
            compensation = CompensationService(self.conn, tenant_id).resolve(
                employee_id=employee_id, earning_start=period_start, earning_end=period_end,
                component_codes=["BASE"], policy_version="GMI-POL-02",
                actor_scope={"tenant_id": tenant_id, "client_id": client_id, "site_id": site_id},
            )
            facts["compensation_revision"] = compensation["source_revision"]
            add("compensation", "WARNING" if compensation["resolution_status"] == "RESOLVED" else "BLOCKED",
                "compensation_" + compensation["resolution_status"].lower(),
                "Periksa authority kompensasi dan kelengkapan policy; rate tidak mengotorisasi kalkulasi.",
                "payroll", policies=("GMI-POL-02",))
        else:
            add("compensation", "BLOCKED", "compensation_schema_required",
                "Foundation kompensasi belum terpasang; tidak memakai profil sebagai fallback.", "payroll", policies=("GMI-POL-02",))

        sheets = self._rows("timesheets", "employee_id=? AND tenant_id=? AND period_start=? AND period_end=? AND is_active=1",
                            (employee_id, tenant_id, period_start, period_end))
        facts["timesheets"] = sheets
        sheet = sheets[0] if len(sheets) == 1 else {}
        sheet_ready = bool(sheet and sheet.get("status") == "approved" and sheet.get("locked_at"))
        add("timesheet", "READY" if sheet_ready else "BLOCKED", "timesheet_approved_locked" if sheet_ready else "timesheet_missing_ambiguous_or_unlocked",
            "Timesheet approved dan locked." if sheet_ready else "Timesheet periode ini harus tunggal, approved dan locked.", "timesheet", sheets)
        entries = self._rows("timesheet_entries", "timesheet_id=?", (sheet.get("id", -1),))
        calculations = self._rows("attendance_calculations", "employee_id=? AND tenant_id=? AND work_date BETWEEN ? AND ? AND is_active=1",
                                  (employee_id, tenant_id, period_start, period_end))
        facts.update(timesheet_entries=entries, attendance=calculations)
        by_id = {r["id"]: r for r in calculations}
        attendance_valid = (sheet_ready and len(entries) == len(all_days)
                            and len(calculations) == len(all_days)
                            and {e["work_date"] for e in entries} == all_days) and all(
            e["attendance_calculation_id"] in by_id
            and by_id[e["attendance_calculation_id"]].get("result_version") == e["attendance_result_version"]
            and by_id[e["attendance_calculation_id"]].get("work_date") == e["work_date"]
            and by_id[e["attendance_calculation_id"]].get("lifecycle_status") in {"final", "locked"}
            and by_id[e["attendance_calculation_id"]].get("blockers_json") in (None, "", "[]")
            for e in entries)
        add("attendance", "READY" if attendance_valid else "BLOCKED", "attendance_final_source_matches" if attendance_valid else "attendance_missing_or_stale",
            "Sumber Attendance final sesuai Timesheet." if attendance_valid else "Periksa hasil Attendance dan versi sumber Timesheet.", "timesheet", calculations)

        locks = self._rows("overtime_period_locks", "timesheet_id=? AND employee_id=? AND tenant_id=? AND is_active=1",
                           (sheet.get("id", -1), employee_id, tenant_id))
        requests = self._rows("overtime_requests", "timesheet_id=? AND employee_id=? AND tenant_id=?",
                              (sheet.get("id", -1), employee_id, tenant_id))
        ot_calculations = self._rows("overtime_calculations", "timesheet_id=? AND is_active=1", (sheet.get("id", -1),))
        facts.update(overtime_locks=locks, overtime_requests=requests, overtime_calculations=ot_calculations)
        approved_requests = [r for r in requests if r.get("status") == "approved"]
        valid_ot = all(r.get("locked_at") and len([c for c in ot_calculations if c.get("overtime_request_id") == r["id"]
                       and c.get("lifecycle_status") == "approved" and c.get("locked_at")]) == 1 for r in approved_requests)
        approved_ids = {r["id"] for r in approved_requests}
        valid_ot = valid_ot and all(c.get("overtime_request_id") in approved_ids for c in ot_calculations if c.get("lifecycle_status") == "approved")
        ot_ready = bool(sheet_ready and len(locks) == 1 and locks[0].get("status") == "locked" and locks[0].get("locked_at") and valid_ot
                        and locks[0].get("period_start") == period_start and locks[0].get("period_end") == period_end)
        pending_ot = any(r.get("status") in {"draft", "submitted", "pending"} for r in requests)
        pending_auths = []
        conflict_auths = []
        if "overtime_authorizations" in self.tables:
            auths = self._rows(
                "overtime_authorizations",
                "employee_id=? AND tenant_id=? AND work_date BETWEEN ? AND ?",
                (employee_id, tenant_id, period_start, period_end),
            )
            facts["overtime_authorizations"] = auths
            pending_auths = [
                a for a in auths
                if str(a.get("status") or "").lower() == "submitted"
                or (
                    str(a.get("status") or "").lower() == "approved"
                    and not a.get("claim_request_id")
                    and str(a.get("lifecycle_stage") or "").lower() in {"awaiting_checkout", "checkout_recorded", "over_cap"}
                )
            ]
            conflict_auths = [
                a for a in auths
                if str(a.get("lifecycle_stage") or "").lower() in {"claim_conflict", "policy_blocked"}
            ]
        has_auth_warning = bool(pending_auths or conflict_auths)
        ot_status = "BLOCKED" if not ot_ready else "WARNING" if (pending_ot or has_auth_warning) else "READY"
        ot_reason = (
            "overtime_lock_required" if not ot_ready
            else "overtime_requests_pending" if pending_ot
            else "overtime_authorizations_pending" if has_auth_warning
            else "approved_overtime_period_locked"
        )
        ot_message = (
            "Periode Overtime harus locked dengan sumber approval valid." if not ot_ready
            else "Ada permintaan Overtime belum final." if pending_ot
            else "Ada otorisasi Overtime (Client PIC / konflik materialisasi) yang belum selesai." if has_auth_warning
            else "Sumber Overtime terkunci, termasuk bila nihil."
        )
        add(
            "overtime",
            ot_status,
            ot_reason,
            ot_message,
            "work_time_review" if (has_auth_warning and "work_time_review" in links and ot_ready and not pending_ot) else "overtime",
            locks,
        )

        finances = self._rows("employee_payroll_finance_profiles", "employee_id=? AND deleted_at IS NULL", (employee_id,))
        finance = finances[0] if len(finances) == 1 else {}
        facts["finance"] = finances
        normalize_tax = lambda value: str(value or "").upper().replace("/", "").replace(" ", "")
        tax_conflict = bool(profile.get("tax_status") and finance.get("ptkp_status") and normalize_tax(profile["tax_status"]) != normalize_tax(finance["ptkp_status"]))
        tax_present = finance.get("ptkp_status") and finance.get("tax_number")

        from services.payroll_pph21 import resolve_for_payroll as resolve_pph21, Pph21Error
        from services.payroll_setup_configuration import SetupConfigurationError
        tax_site = site_id or (next(iter(sites)) if len(sites)==1 else None)
        tax_ready = False
        if tax_site and tax_present and not tax_conflict:
            try:
                tax_context = resolve_pph21(self.conn, tenant_id, tax_site, employee_id, period_end[:7])
                if tax_context:
                    facts['pph21'] = tax_context
                    tax_ready = True
            except (Pph21Error, SetupConfigurationError) as exc:
                facts['pph21'] = {'pending': str(exc)}

        if tax_conflict:
            add("tax", "BLOCKED", "tax_source_conflict",
                "PTKP pada Profil Payroll tidak sesuai dengan PTKP Employee Finance.", "finance", finances, policies=("GMI-POL-10",))
        elif not tax_present:
            add("tax", "BLOCKED", "tax_profile_incomplete",
                "PTKP/identitas pajak dan penyatuan sumber Tax perlu diverifikasi.", "finance", finances, policies=("GMI-POL-10",))
        elif tax_ready:
            add("tax", "READY", "official_pph21_setup_complete",
                "Setup PPh21 resmi lengkap; saldo dan sumber penghasilan tetap memerlukan review sebelum pembayaran.",
                "payroll", policies=("GMI-POL-10",))
        else:
            add("tax", "WARNING", "tax_authority_policy_pending",
                "Lengkapi atau sahkan setup PPh21 resmi untuk periode Payroll ini.", "finance", finances, policies=("GMI-POL-10",))
        bpjs_present = finance.get("bpjs_health_number") and finance.get("bpjs_employment_number")
        add("bpjs", "WARNING" if bpjs_present else "BLOCKED", "bpjs_program_policy_pending" if bpjs_present else "bpjs_membership_or_exemption_required",
            "Lengkapi kepesertaan atau dasar pengecualian, lalu sahkan kebijakan per program.", "finance", finances, policies=("GMI-POL-09",))
        banks = self._rows("employee_bank_accounts", "employee_id=? AND deleted_at IS NULL AND is_primary=1", (employee_id,))
        facts["banks"] = banks
        bank_ready = len(banks) == 1 and banks[0].get("verification_status") == "verified" and banks[0].get("account_number")
        add("bank", "WARNING" if bank_ready else "BLOCKED", "payment_method_policy_pending" if bank_ready else "primary_bank_or_payment_method_required",
            "Rekening utama dan metode pembayaran perlu diverifikasi sebelum payment.", "finance", banks, stages=("PAYMENT",), policies=("GMI-POL-01",))
        add("deductions", "BLOCKED", "deduction_ledger_authority_unresolved", "Saldo dan otorisasi potongan atau pernyataan nihil belum tersedia sebagai sumber final.",
            "payroll", policies=("GMI-POL-08",))
        add("gmi_policy", "BLOCKED", "gmi_policy_and_component_freeze_required", "Kebijakan, komponen dan formula GMI belum disahkan untuk perhitungan real.",
            "payroll", policies=POLICY_IDS)

        revision = hashlib.sha256(json.dumps({"facts": facts, "period": [period_start, period_end], "run_type": run_type,
                                              "contract": READINESS_VERSION, "components": COMPONENT_CONTRACT_VERSION},
                                             sort_keys=True, default=str).encode()).hexdigest()
        return {"contract_version": READINESS_VERSION, "component_contract_version": COMPONENT_CONTRACT_VERSION,
                "employee_id": employee_id, "tenant_id": tenant_id, "period_start": period_start,
                "period_end": period_end, "run_type": run_type, "status": aggregate_status(checks, "CALCULATION"),
                "stage_status": {stage: aggregate_status(checks, stage) for stage in ("CALCULATION", "PAYMENT")},
                "checks": checks, "source_revision": revision, "evaluated_at": datetime.now(timezone.utc).isoformat(),
                "enforcement": "DIAGNOSTIC_ONLY", "can_calculate_real_gmi": False,
                "requires_revalidation": True, "approval_token": False}
