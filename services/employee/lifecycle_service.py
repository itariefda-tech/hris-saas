from __future__ import annotations

import calendar
import json
import re
import sqlite3
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Callable

from .bulk_preview import EmployeeBulkPreviewService
from .core_service import EmploymentService
from .errors import EmployeeServiceForbidden, EmployeeValidationError
from .permissions import EmployeeActor, EmployeePermissionChecker


AuditHook = Callable[[dict], None]
RESIGNABLE_STATUSES = {"active", "probation", "contract", "permanent", "suspended"}
EMPLOYEE_EXIT_TYPES = {
    "legacy_resignation": "resigned",
    "voluntary_resignation": "resigned",
    "mutual_separation": "resigned",
    "retirement": "retired",
    "termination": "terminated",
    "contract_end": "inactive",
    "job_abandonment": "terminated",
    "death": "inactive",
    "other": "inactive",
}
MONEY_FIELDS = (
    "merit_pay",
    "severance",
    "compensation_pay",
    "time_off_compensation",
    "amount_per_day",
)
MAX_FINANCIAL_AMOUNT = Decimal("999999999999999.99")


def _date_value(value: object, *, field: str) -> str:
    text = str(value or "").strip()
    try:
        date.fromisoformat(text)
    except ValueError as exc:
        raise EmployeeValidationError(
            "Tanggal keluar wajib menggunakan format YYYY-MM-DD.",
            details={"field": field},
        ) from exc
    return text


def _money_value(value: object, *, field: str) -> Decimal:
    if isinstance(value, bool):
        raise EmployeeValidationError("Nilai finansial tidak valid.", details={"field": field})
    raw = str(value if value is not None else "0").strip()
    if len(raw) > 64:
        raise EmployeeValidationError("Nilai finansial terlalu panjang.", details={"field": field})
    cleaned = re.sub(r"[^\d,.\-]", "", raw)
    if not cleaned or cleaned in {"-", ".", ","}:
        if raw and raw != "0":
            raise EmployeeValidationError("Nilai finansial tidak valid.", details={"field": field})
        cleaned = "0"
    if "," in cleaned and "." in cleaned:
        cleaned = (
            cleaned.replace(".", "").replace(",", ".")
            if cleaned.rfind(",") > cleaned.rfind(".")
            else cleaned.replace(",", "")
        )
    elif "," in cleaned:
        parts = cleaned.split(",")
        cleaned = "".join(parts) if len(parts) > 1 and all(len(part) == 3 for part in parts[1:]) else cleaned.replace(",", ".")
    elif cleaned.count(".") > 1:
        cleaned = cleaned.replace(".", "")
    try:
        amount = Decimal(cleaned)
    except InvalidOperation as exc:
        raise EmployeeValidationError("Nilai finansial tidak valid.", details={"field": field}) from exc
    if amount < 0:
        raise EmployeeValidationError("Nilai finansial tidak boleh negatif.", details={"field": field})
    if amount > MAX_FINANCIAL_AMOUNT:
        raise EmployeeValidationError("Nilai finansial melebihi batas.", details={"field": field})
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _length_of_service(join_date: object, resign_date: str) -> str:
    try:
        start = date.fromisoformat(str(join_date or "")[:10])
        end = date.fromisoformat(resign_date)
    except ValueError:
        return "0 Day"
    if end < start:
        return "0 Day"
    total_months = (end.year - start.year) * 12 + (end.month - start.month)
    if end.day < start.day:
        total_months -= 1
    total_months = max(total_months, 0)
    anchor_year = start.year + ((start.month - 1 + total_months) // 12)
    anchor_month = ((start.month - 1 + total_months) % 12) + 1
    anchor_day = min(start.day, calendar.monthrange(anchor_year, anchor_month)[1])
    days = max((end - date(anchor_year, anchor_month, anchor_day)).days, 0)
    years, months = divmod(total_months, 12)
    parts: list[str] = []
    if years:
        parts.append(f"{years} Year" + ("" if years == 1 else "s"))
    if months:
        parts.append(f"{months} Month" + ("" if months == 1 else "s"))
    if days or not parts:
        parts.append(f"{days} Day" + ("" if days == 1 else "s"))
    return " ".join(parts)


class ResignationService:
    """Compatibility-named canonical immediate Employee Exit command."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        *,
        audit_hook: AuditHook | None = None,
        permission_checker: EmployeePermissionChecker | None = None,
    ):
        self.conn = conn
        self.audit_hook = audit_hook or (lambda _event: None)
        self.permission_checker = permission_checker or EmployeePermissionChecker()

    def _employee(self, employee_id: int) -> dict:
        row = self.conn.execute(
            """
            SELECT e.id,e.email,e.is_active,e.updated_at AS employee_updated_at,
                   COALESCE(NULLIF(e.full_name,''),e.name) AS employee_name,
                   COALESCE(NULLIF(ee.employee_number,''),NULLIF(e.employee_number,''),e.nik) AS employee_number,
                   COALESCE(NULLIF(ee.job_level_name,''),CAST(ee.job_level_id AS TEXT),'') AS job_level,
                   COALESCE(ee.join_date,e.created_at) AS join_date,
                   COALESCE(ee.tenant_id,e.tenant_id) AS tenant_id,
                   lower(COALESCE(NULLIF(ee.employment_status,''),CASE WHEN e.is_active=1 THEN 'active' ELSE 'inactive' END)) AS employment_status,
                   COALESCE(NULLIF(ee.work_email,''),e.email) AS work_email,
                   ee.id AS employment_id,ee.updated_at AS employment_updated_at
            FROM employees e
            LEFT JOIN employee_employments ee ON ee.employee_id=e.id AND ee.deleted_at IS NULL
            WHERE e.id=? AND e.deleted_at IS NULL
            LIMIT 1
            """,
            (employee_id,),
        ).fetchone()
        if not row:
            from .errors import EmployeeServiceNotFound

            raise EmployeeServiceNotFound("Employee tidak ditemukan.", details={"employee_id": employee_id})
        return dict(row)

    def prepare(self, actor: Any, employee_id: int, payload: dict) -> dict:
        employee = self._employee(employee_id)
        scoped_actor = EmployeeActor.from_obj(actor)
        if scoped_actor.role != "owner" and (
            scoped_actor.tenant_id is None
            or int(scoped_actor.tenant_id) != int(employee.get("tenant_id") or 0)
        ):
            raise EmployeeServiceForbidden("Employee berada di tenant berbeda.")
        actor_user = self.permission_checker.assert_can_manage(
            actor,
            employee_tenant_id=employee.get("tenant_id"),
        )
        if int(employee.get("is_active") or 0) != 1 or employee["employment_status"] not in RESIGNABLE_STATUSES:
            raise EmployeeValidationError(
                "Employee bukan lifecycle aktif yang dapat diproses keluar.",
                details={"employee_id": employee_id, "employment_status": employee["employment_status"]},
            )
        existing = self.conn.execute(
            """
            SELECT id,status FROM employee_resignations
            WHERE employee_id=? AND deleted_at IS NULL
              AND lower(COALESCE(status,'submitted')) IN ('submitted','approved','completed')
            LIMIT 1
            """,
            (employee_id,),
        ).fetchone()
        if existing:
            raise EmployeeValidationError(
                "Employee Exit sudah tercatat.",
                details={"employee_id": employee_id, "resignation_id": int(existing["id"])},
            )
        exit_date = _date_value(
            payload.get("exit_date") or payload.get("resign_date"),
            field="exit_date",
        )
        exit_type = str(payload.get("exit_type") or "legacy_resignation").strip().lower()
        if exit_type not in EMPLOYEE_EXIT_TYPES:
            raise EmployeeValidationError(
                "Klasifikasi keluar Employee tidak valid.",
                details={"field": "exit_type", "allowed": sorted(EMPLOYEE_EXIT_TYPES)},
            )
        exit_status = EMPLOYEE_EXIT_TYPES[exit_type]
        if date.fromisoformat(exit_date) > date.today():
            raise EmployeeValidationError(
                "Tanggal keluar masa depan tidak boleh langsung mengubah lifecycle. Gunakan workflow effective-date Movement.",
                details={"field": "exit_date", "required_flow": "employee_movement_effective_date"},
            )
        join_text = str(employee.get("join_date") or "")[:10]
        if join_text:
            try:
                if date.fromisoformat(exit_date) < date.fromisoformat(join_text):
                    raise EmployeeValidationError(
                        "Tanggal keluar tidak boleh sebelum tanggal bergabung.",
                        details={"field": "exit_date", "join_date": join_text},
                    )
            except ValueError:
                pass
        reason = str(payload.get("reason") or "").strip()
        if not reason:
            raise EmployeeValidationError("Keterangan keluar wajib diisi.", details={"field": "reason"})
        if len(reason) > 500:
            raise EmployeeValidationError("Keterangan keluar maksimum 500 karakter.", details={"field": "reason"})
        notes = str(payload.get("notes") or "").strip()
        if len(notes) > 2000:
            raise EmployeeValidationError("Catatan keluar maksimum 2.000 karakter.", details={"field": "notes"})
        financial = {field: _money_value(payload.get(field), field=field) for field in MONEY_FIELDS}
        total = (
            financial["merit_pay"]
            + financial["severance"]
            + financial["compensation_pay"]
            + financial["time_off_compensation"] * financial["amount_per_day"]
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if total > MAX_FINANCIAL_AMOUNT:
            raise EmployeeValidationError(
                "Total finansial Employee Exit melebihi batas.",
                details={"field": "total_amount"},
            )
        active_assignments = int(
            self.conn.execute(
                "SELECT COUNT(*) FROM assignments WHERE employee_id=? AND upper(COALESCE(status,'ACTIVE'))='ACTIVE'",
                (employee_id,),
            ).fetchone()[0]
            or 0
        )
        user = self.conn.execute(
            """
            SELECT id,is_active FROM users
            WHERE lower(email)=lower(?) AND role='employee' AND tenant_id=?
            ORDER BY id LIMIT 1
            """,
            (employee.get("work_email") or "", employee.get("tenant_id")),
        ).fetchone()
        payroll_records = 0
        for table in ("payroll", "payrolls", "payroll_records"):
            exists = self.conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                (table,),
            ).fetchone()
            if not exists:
                continue
            columns = {str(row[1]) for row in self.conn.execute(f"PRAGMA table_info({table})")}
            if "employee_id" in columns:
                payroll_records += int(
                    self.conn.execute(
                        f"SELECT COUNT(*) FROM {table} WHERE employee_id=?",
                        (employee_id,),
                    ).fetchone()[0]
                    or 0
                )
        return {
            "actor_user": actor_user,
            "employee": employee,
            "employee_id": employee_id,
            "tenant_id": int(employee["tenant_id"]),
            "resign_date": exit_date,
            "exit_date": exit_date,
            "exit_type": exit_type,
            "exit_status": exit_status,
            "reason": reason,
            "notes": notes,
            "length_of_service": _length_of_service(employee.get("join_date"), exit_date),
            "financial": {key: float(value) for key, value in financial.items()},
            "total_amount": float(total),
            "impact": {
                "active_assignments_to_end": active_assignments,
                "account_id": int(user["id"]) if user else None,
                "account_will_disable": bool(user and int(user["is_active"] or 0) == 1),
                "employee_will_deactivate": True,
                "payroll_records_for_review": payroll_records,
            },
        }

    def execute(self, actor: Any, employee_id: int, payload: dict, *, source: str = "employee_resignation_service") -> dict:
        prepared = self.prepare(actor, employee_id, payload)
        employee = prepared["employee"]
        actor_user: EmployeeActor = prepared["actor_user"]
        financial = prepared["financial"]
        now = datetime.now().isoformat(timespec="seconds")
        cursor = self.conn.execute(
            """
            INSERT INTO employee_resignations (
                employee_id,tenant_id,employee_number,employee_name,job_level,
                join_date,resign_date,length_of_service,reason,exit_type,merit_pay,severance,
                compensation_pay,time_off_compensation,amount_per_day,total_amount,
                notes,status,created_at,created_by_user_id,updated_at,updated_by_user_id
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, 'completed',?,?,?,?)
            """,
            (
                employee_id,
                prepared["tenant_id"],
                employee.get("employee_number"),
                employee.get("employee_name"),
                employee.get("job_level"),
                employee.get("join_date"),
                prepared["resign_date"],
                prepared["length_of_service"],
                prepared["reason"],
                prepared["exit_type"],
                financial["merit_pay"],
                financial["severance"],
                financial["compensation_pay"],
                financial["time_off_compensation"],
                financial["amount_per_day"],
                prepared["total_amount"],
                prepared["notes"],
                now,
                actor_user.user_id,
                now,
                actor_user.user_id,
            ),
        )
        lifecycle_audits: list[dict] = []
        lifecycle = EmploymentService(
            self.conn,
            audit_hook=lifecycle_audits.append,
            permission_checker=self.permission_checker,
        ).apply_exit_status(
            actor_user,
            employee_id,
            exit_status=prepared["exit_status"],
            effective_date=prepared["resign_date"],
            reason=prepared["reason"],
            change_type="employee_exit",
        )
        result = {
            "resignation_id": int(cursor.lastrowid),
            "employee_id": employee_id,
            "employee_number": employee.get("employee_number"),
            "employee_name": employee.get("employee_name"),
            "tenant_id": prepared["tenant_id"],
            "resign_date": prepared["resign_date"],
            "exit_date": prepared["exit_date"],
            "exit_type": prepared["exit_type"],
            "exit_status": prepared["exit_status"],
            "reason": prepared["reason"],
            "length_of_service": prepared["length_of_service"],
            "total_amount": prepared["total_amount"],
            "status": "completed",
            "lifecycle": lifecycle,
            "source": str(source or "employee_resignation_service")[:100],
        }
        for event in lifecycle_audits:
            self.audit_hook(event)
        self.audit_hook(
            {
                "entity_type": "employee_resignation",
                "entity_id": int(cursor.lastrowid),
                "action": "employee_exit_complete",
                "actor_user_id": actor_user.user_id,
                "before": {"employment_status": employee.get("employment_status")},
                "after": {
                    "employee_id": employee_id,
                    "employment_status": prepared["exit_status"],
                    "exit_type": prepared["exit_type"],
                    "exit_date": prepared["exit_date"],
                    "total_amount": prepared["total_amount"],
                },
            }
        )
        return result


class EmployeeArchiveService:
    """Soft-archive a non-operational Employee while preserving every child row."""

    def __init__(self, conn: sqlite3.Connection, *, audit_hook: AuditHook | None = None):
        self.conn = conn
        self.audit_hook = audit_hook or (lambda _event: None)

    def prepare(self, actor: Any, employee_id: int) -> dict:
        scope = self.conn.execute(
            "SELECT tenant_id FROM employees WHERE id=? AND deleted_at IS NULL",
            (employee_id,),
        ).fetchone()
        if not scope:
            from .errors import EmployeeServiceNotFound

            raise EmployeeServiceNotFound("Employee tidak ditemukan.", details={"employee_id": employee_id})
        scoped_actor = EmployeeActor.from_obj(actor)
        if scoped_actor.role != "owner" and (
            scoped_actor.tenant_id is None
            or int(scoped_actor.tenant_id) != int(scope["tenant_id"] or 0)
        ):
            raise EmployeeServiceForbidden("Employee berada di tenant berbeda.")
        result = EmployeeBulkPreviewService(self.conn).preview(
            actor,
            tenant_id=int(scope["tenant_id"]),
            action="archive",
            employee_ids=[employee_id],
        )
        item = result["items"][0]
        if item["outcome"] == "blocked":
            raise EmployeeValidationError(
                "Employee belum aman untuk diarsipkan.",
                details={"employee_id": employee_id, "blockers": item["blockers"]},
            )
        return item

    def execute(self, actor: Any, employee_id: int, *, reason: str, batch_id: int | None = None) -> dict:
        actor_user = EmployeeActor.from_obj(actor)
        item = self.prepare(actor_user, employee_id)
        reason_text = str(reason or "").strip()
        if len(reason_text) < 5:
            raise EmployeeValidationError(
                "Alasan archive minimal 5 karakter.",
                details={"field": "reason"},
            )
        if len(reason_text) > 500:
            raise EmployeeValidationError(
                "Alasan archive maksimum 500 karakter.",
                details={"field": "reason"},
            )
        before = self.conn.execute(
            "SELECT id,is_active,tenant_id,deleted_at,updated_at FROM employees WHERE id=? AND deleted_at IS NULL",
            (employee_id,),
        ).fetchone()
        now = datetime.now().isoformat(timespec="seconds")
        updated = self.conn.execute(
            """
            UPDATE employees
            SET is_active=0,deleted_at=?,deleted_by=?,delete_reason=?,
                updated_at=?,updated_by_user_id=?
            WHERE id=? AND deleted_at IS NULL AND is_active=0
            """,
            (now, actor_user.user_id, reason_text, now, actor_user.user_id, employee_id),
        )
        if int(updated.rowcount or 0) != 1:
            raise EmployeeValidationError(
                "Employee berubah atau tidak lagi eligible untuk diarsipkan.",
                details={"employee_id": employee_id},
            )
        after = {
            "employee_id": employee_id,
            "tenant_id": int(before["tenant_id"]),
            "is_active": False,
            "archived_at": now,
            "archive_reason": reason_text,
        }
        cursor = self.conn.execute(
            """
            INSERT INTO employee_lifecycle_events (
                tenant_id,employee_id,event_type,actor_user_id,batch_id,
                reason,before_json,after_json,created_at
            ) VALUES (?,?,'ARCHIVED',?,?,?,?,?,?)
            """,
            (
                int(before["tenant_id"]),
                employee_id,
                actor_user.user_id,
                batch_id,
                reason_text,
                json.dumps(dict(before), sort_keys=True),
                json.dumps(after, sort_keys=True),
                now,
            ),
        )
        self.audit_hook(
            {
                "entity_type": "employee",
                "entity_id": employee_id,
                "action": "employee_archive",
                "actor_user_id": actor_user.user_id,
                "before": dict(before),
                "after": after,
            }
        )
        return {
            **after,
            "lifecycle_event_id": int(cursor.lastrowid),
            "employee_number": item.get("employee_number"),
            "full_name": item.get("full_name"),
        }
