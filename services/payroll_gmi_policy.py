"""GMI reference policy and immutable reconciliation snapshots.

This service is deliberately not connected to the official Payroll writer. Its
outputs remain review-required evidence until the GMI run lifecycle and policy
acceptance gates exist.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path
import hashlib
import json
import re
import sqlite3


POLICY_VERSION = "gmi.source-policy.v1"
MIGRATION = Path(__file__).resolve().parents[1] / "migrations/20261022_payroll_gmi_reference_snapshots.sql"

SAMPLE_PROJECT_AUDIT_STATUS = {
    "PMR BITUNG": "USER_CONFIRMED",
    "PMR CENGKARENG": "OBSERVED_PATTERN",
    "ROYALINDO": "OBSERVED_PATTERN",
    "PAPERTECH": "MIXED_OPEN",
    "TORO": "OPEN_VERIFY",
}

# This catalogue records source treatment, not approved statutory calculation.
SOURCE_RULES = {
    "PMR_CORP_RATE": {"status": "USER_CONFIRMED", "project_scope": "PMR BITUNG", "formula": "(BASIC_SALARY + FIX_OT) / PROJECT_SCHEDULE"},
    "TITLE_ALLOWANCE": {"status": "OBSERVED_PATTERN", "formula": None},
    "REGULAR_OVERTIME": {"status": "OBSERVED_PATTERN", "formula": None},
    "ABSENCE_DEDUCTION": {"status": "OBSERVED_PATTERN", "formula": None},
    "PAPERTECH_EXTERNAL_OVERTIME": {"status": "USER_CONFIRMED", "project_scope": "PAPERTECH", "formula": "SOURCE_AMOUNT"},
    "PAPERTECH_HEALTH_EMPLOYER": {"status": "USER_CONFIRMED", "project_scope": "PAPERTECH", "formula": "SOURCE_AMOUNT"},
    "PAPERTECH_HEALTH_EMPLOYEE": {"status": "USER_CONFIRMED", "project_scope": "PAPERTECH", "formula": "SOURCE_AMOUNT"},
    "PAPERTECH_DAILY_PRORATION": {"status": "REVIEW_REQUIRED", "project_scope": "PAPERTECH", "formula": None},
    "PPH21": {"status": "REVIEW_REQUIRED", "formula": None},
    "BPJS_RATE": {"status": "REVIEW_REQUIRED", "formula": None},
    "ROUNDING": {"status": "REVIEW_REQUIRED", "formula": None},
}


class GmiReferenceError(ValueError):
    pass


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _hash(value):
    return hashlib.sha256(_json(value).encode("utf-8")).hexdigest()


def _amount(value, *, signed=False):
    if isinstance(value, (bool, float)) or not re.fullmatch(r"-?\d{1,24}(?:\.\d{1,12})?", str(value)):
        raise GmiReferenceError("exact_decimal_required")
    try:
        result = Decimal(str(value))
    except InvalidOperation as exc:
        raise GmiReferenceError("invalid_decimal") from exc
    if not result.is_finite() or (not signed and result < 0):
        raise GmiReferenceError("invalid_decimal")
    return result


def _iso(value):
    if not isinstance(value, str):
        raise GmiReferenceError("explicit_iso_date_required")
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise GmiReferenceError("explicit_iso_date_required") from exc
    if parsed.isoformat() != value:
        raise GmiReferenceError("explicit_iso_date_required")
    return value


def project_audit_status(source_project):
    """Return the audit workbook's pattern status; never selects a Site or policy."""
    label = re.sub(r"\s+", " ", str(source_project or "").strip().upper())
    status = SAMPLE_PROJECT_AUDIT_STATUS.get(label)
    if status is None:
        return {"source_project": source_project, "audit_status": "UNMAPPED",
                "policy_approved": False, "review_required": True}
    return {"source_project": source_project, "audit_status": status,
            "policy_approved": False, "review_required": True}


def calculate_pmr_corp_rate(*, source_project, basic_salary, fix_ot, project_schedule,
                            employee_schedule=None, roster_workdays=None):
    """Calculate a reference daily rate; Employee Schedule never replaces divisor."""
    if re.sub(r"\s+", " ", str(source_project or "").strip().upper()) != "PMR BITUNG":
        raise GmiReferenceError("pmr_corp_rate_rule_not_confirmed_for_project")
    base = _amount(basic_salary)
    overtime = _amount(fix_ot)
    divisor = _amount(project_schedule)
    if divisor <= 0 or divisor != divisor.to_integral_value():
        raise GmiReferenceError("positive_integer_project_schedule_required")
    with localcontext() as ctx:
        ctx.prec = 28
        value = (base + overtime) / divisor
    employee_days = None if employee_schedule is None else _amount(employee_schedule)
    roster_days = None if roster_workdays is None else _amount(roster_workdays)
    mismatch = employee_days is not None and roster_days is not None and employee_days != roster_days
    return {
        "policy_version": POLICY_VERSION,
        "rule": "PMR_CORP_RATE",
        "source_project": source_project,
        "status": "USER_CONFIRMED",
        "amount_unrounded": format(value, "f"),
        "project_schedule": format(divisor, "f"),
        "employee_schedule": None if employee_days is None else format(employee_days, "f"),
        "roster_workdays": None if roster_days is None else format(roster_days, "f"),
        "employee_schedule_roster_mismatch": mismatch,
        "review_required": mismatch,
        "final_net_pay": None,
    }


def reconcile_amounts(*, source_amount, engine_amount, tolerance="0"):
    source = _amount(source_amount, signed=True)
    engine = _amount(engine_amount, signed=True)
    allowed = _amount(tolerance)
    delta = engine - source
    return {"source_amount": format(source, "f"), "engine_amount": format(engine, "f"),
            "delta": format(delta, "f"), "tolerance": format(allowed, "f"),
            "status": "MATCH" if abs(delta) <= allowed else "MISMATCH"}


def install_schema(conn):
    if conn.in_transaction:
        raise GmiReferenceError("migration_transaction_open")
    script = MIGRATION.read_text(encoding="utf-8")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(script)
    if conn.execute("PRAGMA foreign_key_check").fetchall():
        raise GmiReferenceError("migration_foreign_key_failure")


class GmiReferenceSnapshotService:
    """Persist reference evidence for a tenant/Site without employee payroll rows."""

    def __init__(self, conn, tenant_id, site_id):
        self.conn, self.tenant_id, self.site_id = conn, int(tenant_id), int(site_id)

    def create(self, *, period_start, period_end, source_manifest, inputs, results, reconciliation):
        start, end = _iso(period_start), _iso(period_end)
        if end < start:
            raise GmiReferenceError("invalid_period")
        site = self.conn.execute("SELECT 1 FROM sites WHERE id=? AND tenant_id=?", (self.site_id, self.tenant_id)).fetchone()
        if not site:
            raise GmiReferenceError("site_scope_denied")
        if not isinstance(source_manifest, list) or not source_manifest:
            raise GmiReferenceError("source_lineage_required")
        for ref in source_manifest:
            if not isinstance(ref, dict) or not all(k in ref for k in ("project_label", "sheet", "source_row", "column_index", "header")):
                raise GmiReferenceError("source_locator_incomplete")
            if type(ref["source_row"]) is not int or ref["source_row"] < 1 or type(ref["column_index"]) is not int or ref["column_index"] < 1:
                raise GmiReferenceError("source_locator_invalid")
        if not all(isinstance(obj, (dict, list)) for obj in (inputs, results, reconciliation)):
            raise GmiReferenceError("snapshot_payload_invalid")
        material = {"tenant_id": self.tenant_id, "site_id": self.site_id,
                    "period_start": start, "period_end": end,
                    "policy_version": POLICY_VERSION, "source_manifest": source_manifest,
                    "inputs": inputs, "results": results, "reconciliation": reconciliation,
                    "status": "REVIEW_REQUIRED"}
        snapshot_hash = _hash(material)
        self.conn.execute("""INSERT INTO payroll_gmi_reference_snapshots
            (tenant_id,site_id,period_start,period_end,policy_version,source_manifest_json,
             inputs_json,results_json,reconciliation_json,snapshot_hash,status,created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (self.tenant_id, self.site_id, start, end, POLICY_VERSION,
             _json(source_manifest), _json(inputs), _json(results), _json(reconciliation),
             snapshot_hash, "REVIEW_REQUIRED", datetime.now(timezone.utc).isoformat()))
        return self.conn.execute("SELECT * FROM payroll_gmi_reference_snapshots WHERE tenant_id=? AND snapshot_hash=?",
                                 (self.tenant_id, snapshot_hash)).fetchone()
