from __future__ import annotations

import json
import re
import sqlite3
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path
from xml.etree import ElementTree as ET


PKWT_STATUSES = {"DRAFT", "ACTIVE", "EXPIRING", "EXPIRED", "STOPPED", "RENEWED", "CANCELLED"}
PKWT_DECISIONS = {"PENDING", "RENEW", "STOP"}
ACTIVE_STATUSES = {"ACTIVE", "EXPIRING"}
OPERATIONAL_LOCATION_CONTRACT_VERSION = "site-branch-project.v1"


class PKWTError(ValueError):
    def __init__(self, code: str, *, missing: list[str] | None = None):
        super().__init__(code)
        self.code = code
        self.missing = missing or []


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {str(row[1]) for row in conn.execute(f"PRAGMA table_info({table})")}


def _table_exists(conn: sqlite3.Connection, table: str) -> bool:
    return bool(
        conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
        ).fetchone()
    )


def ensure_schema(conn: sqlite3.Connection) -> None:
    # employee_contracts is the existing canonical employee-contract history.
    additions = {
        "assignment_id": "INTEGER",
        "contract_sequence": "INTEGER",
        "agreement_date": "TEXT",
        "decision_status": "TEXT NOT NULL DEFAULT 'PENDING'",
        "decision_date": "TEXT",
        "decision_by_user_id": "INTEGER",
        "decision_note": "TEXT",
        "document_status": "TEXT NOT NULL DEFAULT 'NOT_GENERATED'",
        "document_path": "TEXT",
        "document_snapshot_json": "TEXT",
        "activated_at": "TEXT",
        "activated_by_user_id": "INTEGER",
        "terminated_at": "TEXT",
        "terminated_by_user_id": "INTEGER",
        "termination_reason": "TEXT",
        "renewed_from_contract_id": "INTEGER",
        "expiry_notification_at": "TEXT",
        "tenant_id": "INTEGER",
    }
    existing = _columns(conn, "employee_contracts")
    for name, definition in additions.items():
        if name not in existing:
            conn.execute(f"ALTER TABLE employee_contracts ADD COLUMN {name} {definition}")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_employee_contracts_assignment ON employee_contracts(assignment_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_employee_contracts_pkwt_expiry ON employee_contracts(contract_type, contract_status, end_date)")
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_employee_contracts_pkwt_number "
        "ON employee_contracts(tenant_id, contract_number) "
        "WHERE upper(contract_type)='PKWT' AND deleted_at IS NULL AND contract_number IS NOT NULL"
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS pkwt_audit_trails (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contract_id INTEGER NOT NULL,
            employee_id INTEGER NOT NULL,
            assignment_id INTEGER,
            action TEXT NOT NULL,
            actor_user_id INTEGER,
            actor_email TEXT,
            old_value_json TEXT,
            new_value_json TEXT,
            reason TEXT,
            source TEXT NOT NULL DEFAULT 'API',
            created_at TEXT NOT NULL,
            FOREIGN KEY(contract_id) REFERENCES employee_contracts(id) ON DELETE RESTRICT
        )"""
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_pkwt_audit_contract ON pkwt_audit_trails(contract_id, created_at)")


def _actor_value(actor, key: str, default=None):
    return getattr(actor, key, default) if actor is not None else default


def _audit(conn, row: dict, action: str, actor, *, old=None, new=None, reason=None, source="API") -> None:
    conn.execute(
        """INSERT INTO pkwt_audit_trails
           (contract_id, employee_id, assignment_id, action, actor_user_id, actor_email,
            old_value_json, new_value_json, reason, source, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (row["id"], row["employee_id"], row.get("assignment_id"), action,
         _actor_value(actor, "id"), _actor_value(actor, "email"),
         json.dumps(old, ensure_ascii=False) if old is not None else None,
         json.dumps(new, ensure_ascii=False) if new is not None else None,
         reason, source, _now()),
    )


def _iso(value, code: str, required=True) -> str | None:
    value = str(value or "").strip()
    if not value and not required:
        return None
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise PKWTError(code) from exc


def _tenant_id(actor) -> int | None:
    value = _actor_value(actor, "tenant_id")
    return int(value) if value else None


def _employee_context(conn, employee_id: int) -> dict:
    row = conn.execute(
        """SELECT e.*, COALESCE(NULLIF(e.nik,''), NULLIF(e.employee_number,'')) AS canonical_nik,
                  COALESCE(NULLIF(e.full_name,''), NULLIF(e.name,'')) AS canonical_name,
                  COALESCE(NULLIF(pp.national_id_number,''), NULLIF(e.ktp_number,'')) AS canonical_ktp,
                  COALESCE(NULLIF(a.address_line,''), NULLIF(e.address,'')) AS canonical_address
           FROM employees e
           LEFT JOIN employee_personal_profiles pp ON pp.employee_id=e.id AND pp.deleted_at IS NULL
           LEFT JOIN employee_addresses a ON a.employee_id=e.id AND a.is_primary=1 AND a.deleted_at IS NULL
           WHERE e.id=? AND e.deleted_at IS NULL LIMIT 1""",
        (employee_id,),
    ).fetchone()
    if not row:
        raise PKWTError("EMPLOYEE_NOT_FOUND")
    return dict(row)


def _assignment_context(
    conn, assignment_id: int, employee_id: int, *, require_active: bool = True
) -> dict:
    row = conn.execute(
        """SELECT a.*, c.name AS client_name, s.name AS site_name
           FROM assignments a
           LEFT JOIN clients c ON c.id=a.client_id
           LEFT JOIN sites s ON s.id=a.site_id
           WHERE a.id=? LIMIT 1""",
        (assignment_id,),
    ).fetchone()
    if not row:
        raise PKWTError("ASSIGNMENT_NOT_FOUND")
    result = dict(row)
    if int(result.get("employee_id") or 0) != employee_id:
        raise PKWTError("ASSIGNMENT_EMPLOYEE_MISMATCH")
    employee = _employee_context(conn, employee_id)
    employee_tenant = int(employee.get("tenant_id") or 0)
    assignment_tenant = int(result.get("tenant_id") or 0)
    if employee_tenant and assignment_tenant and employee_tenant != assignment_tenant:
        raise PKWTError("ASSIGNMENT_EMPLOYEE_TENANT_MISMATCH")
    if require_active and (
        str(result.get("status") or "").upper() != "ACTIVE"
        or result.get("archived_at")
    ):
        raise PKWTError("ASSIGNMENT_NOT_ELIGIBLE")
    return result


def _validate_contract_period(
    conn: sqlite3.Connection,
    *,
    employee_id: int,
    assignment: dict,
    start_date: str | None,
    end_date: str | None,
    require_employment_period: bool = False,
) -> None:
    """Freeze PKWT dates inside one Assignment and one employment period.

    Drafts may be saved before both dates are known. Once both are present, the
    complete PKWT range must be contained by its canonical Employee Assignment
    and by one canonical employment period. No User/email identity fallback is
    accepted here.
    """
    if not start_date or not end_date:
        return
    if end_date < start_date:
        raise PKWTError("CONTRACT_DATE_INVALID")

    assignment_start = str(assignment.get("start_date") or "")
    assignment_end = str(assignment.get("end_date") or "")
    if (
        (assignment_start and start_date < assignment_start)
        or (assignment_end and end_date > assignment_end)
    ):
        raise PKWTError("PKWT_ASSIGNMENT_PERIOD_MISMATCH")

    if not _table_exists(conn, "employee_employment_periods"):
        raise PKWTError("PKWT_EMPLOYMENT_PERIOD_REQUIRED")
    period_columns = _columns(conn, "employee_employment_periods")
    deleted_filter = "AND deleted_at IS NULL" if "deleted_at" in period_columns else ""
    has_period = conn.execute(
        f"""SELECT 1 FROM employee_employment_periods
            WHERE employee_id = ? {deleted_filter} LIMIT 1""",
        (employee_id,),
    ).fetchone()
    if not has_period:
        if require_employment_period:
            raise PKWTError("PKWT_EMPLOYMENT_PERIOD_REQUIRED")
        return
    rows = conn.execute(
        f"""
        SELECT id, start_date, end_date, status
        FROM employee_employment_periods
        WHERE employee_id = ?
          AND start_date <= ?
          AND COALESCE(end_date, '9999-12-31') >= ?
          AND upper(COALESCE(status, 'ACTIVE')) IN ('ACTIVE', 'ENDED')
          {deleted_filter}
        ORDER BY start_date DESC, id DESC
        """,
        (employee_id, start_date, end_date),
    ).fetchall()
    if len(rows) != 1:
        raise PKWTError(
            "PKWT_EMPLOYMENT_PERIOD_AMBIGUOUS"
            if len(rows) > 1
            else "PKWT_EMPLOYMENT_PERIOD_MISMATCH"
        )


def _missing_for_activation(employee: dict, assignment: dict, contract: dict) -> list[str]:
    checks = [
        (employee.get("canonical_nik") or employee.get("nik"), "EMPLOYEE_NIK_REQUIRED"),
        (employee.get("canonical_name") or employee.get("name"), "EMPLOYEE_NAME_REQUIRED"),
        (employee.get("canonical_address") or employee.get("address"), "EMPLOYEE_ADDRESS_REQUIRED"),
        (employee.get("canonical_ktp") or employee.get("id_card_number"), "EMPLOYEE_ID_CARD_NUMBER_REQUIRED"),
        (assignment.get("client_id") and assignment.get("client_name"), "ASSIGNMENT_CLIENT_REQUIRED"),
        (assignment.get("job_title"), "ASSIGNMENT_POSITION_REQUIRED"),
        (assignment.get("site_id") and assignment.get("site_name"), "ASSIGNMENT_SITE_REQUIRED"),
        (contract.get("agreement_date"), "CONTRACT_AGREEMENT_DATE_REQUIRED"),
        (contract.get("contract_number"), "CONTRACT_NUMBER_REQUIRED"),
        (contract.get("start_date") and contract.get("end_date"), "CONTRACT_DATE_INVALID"),
    ]
    return [code for value, code in checks if not value]


def _serialize(conn, row) -> dict:
    item = dict(row)
    employee = _employee_context(conn, int(item["employee_id"]))
    assignment = _assignment_context(
        conn,
        int(item["assignment_id"]),
        int(item["employee_id"]),
        require_active=False,
    ) if item.get("assignment_id") else {}
    end = date.fromisoformat(item["end_date"]) if item.get("end_date") else None
    item["days_remaining"] = (end - date.today()).days if end else None
    item["employee"] = {"id": employee["id"], "nik": employee.get("canonical_nik"), "name": employee.get("canonical_name"), "address": employee.get("canonical_address"), "id_card_number": employee.get("canonical_ktp")}
    # Operational placement has one owner and one value.  `project` and
    # `placement` remain output aliases for existing PKWT clients, but never
    # point at Client or a separate Project master.
    site_name = assignment.get("site_name")
    item["assignment"] = {
        "id": assignment.get("id"),
        "client": assignment.get("client_name"),
        "site_id": assignment.get("site_id"),
        "site": site_name,
        "branch": site_name,
        "project": site_name,
        "placement": site_name,
        "position": assignment.get("job_title"),
        "location_contract": {
            "version": OPERATIONAL_LOCATION_CONTRACT_VERSION,
            "canonical_field": "site_id",
            "canonical_label": "Site",
            "aliases": ["branch", "project", "placement"],
        },
    }
    item["audit_trail"] = [dict(r) for r in conn.execute("SELECT * FROM pkwt_audit_trails WHERE contract_id=? ORDER BY id DESC", (item["id"],))]
    return item


def create_contract(conn, payload: dict, actor, *, source="API") -> dict:
    ensure_schema(conn)
    try:
        employee_id = int(payload.get("employee_id"))
    except (TypeError, ValueError):
        raise PKWTError("EMPLOYEE_NOT_FOUND")
    try:
        assignment_id = int(payload.get("assignment_id"))
    except (TypeError, ValueError):
        raise PKWTError("ASSIGNMENT_NOT_FOUND")
    employee = _employee_context(conn, employee_id)
    assignment = _assignment_context(conn, assignment_id, employee_id)
    start = _iso(payload.get("start_date"), "CONTRACT_DATE_INVALID", required=False)
    end = _iso(payload.get("end_date"), "CONTRACT_DATE_INVALID", required=False)
    agreement = _iso(payload.get("agreement_date"), "CONTRACT_DATE_INVALID", required=False)
    if start and end and end < start:
        raise PKWTError("CONTRACT_DATE_INVALID")
    _validate_contract_period(
        conn,
        employee_id=employee_id,
        assignment=assignment,
        start_date=start,
        end_date=end,
    )
    number = str(payload.get("contract_number") or "").strip() or None
    tenant_id = int(employee.get("tenant_id") or assignment.get("tenant_id") or _tenant_id(actor) or 0) or None
    if number and conn.execute("SELECT 1 FROM employee_contracts WHERE tenant_id IS ? AND contract_number=? AND upper(contract_type)='PKWT' AND deleted_at IS NULL", (tenant_id, number)).fetchone():
        raise PKWTError("CONTRACT_NUMBER_ALREADY_EXISTS")
    seq = int(conn.execute("SELECT COALESCE(MAX(contract_sequence),0)+1 FROM employee_contracts WHERE employee_id=? AND upper(contract_type)='PKWT' AND deleted_at IS NULL", (employee_id,)).fetchone()[0])
    now = _now()
    cur = conn.execute(
        """INSERT INTO employee_contracts
           (employee_id, assignment_id, contract_type, contract_number, contract_sequence,
            agreement_date, start_date, end_date, contract_status, decision_status,
            document_status, is_active, tenant_id, migration_source, renewed_from_contract_id,
            created_at, created_by_user_id, updated_at, updated_by_user_id)
           VALUES (?,?,'PKWT',?,?,?,?,?,'DRAFT','PENDING','NOT_GENERATED',0,?,?,?, ?,?,?,?)""",
        (employee_id, assignment_id, number, seq, agreement, start, end, tenant_id, source.lower(), payload.get("renewed_from_contract_id"), now, _actor_value(actor,"id"), now, _actor_value(actor,"id")),
    )
    row = dict(conn.execute("SELECT * FROM employee_contracts WHERE id=?", (cur.lastrowid,)).fetchone())
    _audit(conn, row, "PKWT_CREATED", actor, new=row, source=source)
    return _serialize(conn, row)


def get_contract(conn, contract_id: int) -> dict:
    ensure_schema(conn)
    row = conn.execute("SELECT * FROM employee_contracts WHERE id=? AND upper(contract_type)='PKWT' AND deleted_at IS NULL", (contract_id,)).fetchone()
    if not row:
        raise PKWTError("CONTRACT_NOT_FOUND")
    return _serialize(conn, row)


def update_draft(conn, contract_id: int, payload: dict, actor) -> dict:
    item = get_contract(conn, contract_id)
    if item["contract_status"] != "DRAFT":
        raise PKWTError("PKWT_EDIT_DRAFT_ONLY")
    allowed = {"assignment_id", "contract_number", "agreement_date", "start_date", "end_date", "notes"}
    values = {key: payload[key] for key in allowed if key in payload}
    if "assignment_id" in values:
        values["assignment_id"] = int(values["assignment_id"])
        _assignment_context(conn, values["assignment_id"], int(item["employee_id"]))
    for key in ("agreement_date", "start_date", "end_date"):
        if key in values:
            values[key] = _iso(values[key], "CONTRACT_DATE_INVALID", required=False)
    start = values.get("start_date", item.get("start_date")); end = values.get("end_date", item.get("end_date"))
    if start and end and end < start:
        raise PKWTError("CONTRACT_DATE_INVALID")
    assignment = _assignment_context(
        conn,
        int(values.get("assignment_id") or item["assignment_id"]),
        int(item["employee_id"]),
    )
    _validate_contract_period(
        conn,
        employee_id=int(item["employee_id"]),
        assignment=assignment,
        start_date=start,
        end_date=end,
    )
    if "contract_number" in values:
        values["contract_number"] = str(values["contract_number"] or "").strip() or None
        if values["contract_number"] and conn.execute("SELECT 1 FROM employee_contracts WHERE id!=? AND tenant_id IS ? AND contract_number=? AND upper(contract_type)='PKWT' AND deleted_at IS NULL", (contract_id,item.get("tenant_id"),values["contract_number"])).fetchone():
            raise PKWTError("CONTRACT_NUMBER_ALREADY_EXISTS")
    if not values:
        return item
    values.update({"updated_at": _now(), "updated_by_user_id": _actor_value(actor,"id")})
    conn.execute(f"UPDATE employee_contracts SET {', '.join(f'{key}=?' for key in values)} WHERE id=?", (*values.values(), contract_id))
    updated = get_contract(conn, contract_id)
    _audit(conn, updated, "PKWT_UPDATED", actor, old=item, new=updated)
    return updated


def _pkwt_duration_label(total_days: int) -> str:
    if total_days <= 0:
        return "0 hari"
    years, remainder = divmod(total_days, 365)
    months, days = divmod(remainder, 30)
    if months == 12:
        years += 1
        months = 0
    parts = []
    if years:
        parts.append(f"{years} thn")
    if months:
        parts.append(f"{months} bln")
    if days and not years:
        parts.append(f"{days} hari")
    return "~ " + " ".join(parts or ["1 hari"])


def _employee_pkwt_history(conn, employee_ids, *, tenant_id=None, site_id=None) -> dict[int, dict]:
    """Return PKWT count and unique coverage per canonical employment period."""
    empty = {"contract_count": 0, "duration_days": 0, "duration_label": "0 hari"}
    histories: dict[int, dict] = {}
    ids = [int(employee_id) for employee_id in employee_ids]
    if not ids:
        return histories

    period_columns = _columns(conn, "employee_employment_periods") if _table_exists(conn, "employee_employment_periods") else set()
    periods_by_employee: dict[int, list[dict]] = {employee_id: [] for employee_id in ids}
    contract_buckets: dict[int, tuple[int, int | None]] = {}
    for offset in range(0, len(ids), 500):
        chunk = ids[offset : offset + 500]
        if not chunk or not period_columns:
            continue
        where = [f"employee_id IN ({','.join('?' for _ in chunk)})"]
        params: list = list(chunk)
        if "deleted_at" in period_columns:
            where.append("deleted_at IS NULL")
        if "status" in period_columns:
            where.append("upper(COALESCE(status,'ACTIVE')) IN ('ACTIVE','ENDED')")
        if tenant_id is not None and "tenant_id" in period_columns:
            where.append("(tenant_id IS NULL OR tenant_id=?)")
            params.append(int(tenant_id))
        columns = ["id", "employee_id", "start_date", "end_date"]
        selected = [column for column in columns if column in period_columns]
        rows = conn.execute(
            f"SELECT {', '.join(selected)} FROM employee_employment_periods WHERE {' AND '.join(where)} ORDER BY start_date, id",
            params,
        ).fetchall()
        for row in rows:
            periods_by_employee[int(row["employee_id"])].append(dict(row))

    for offset in range(0, len(ids), 500):
        chunk = ids[offset : offset + 500]
        if not chunk:
            continue
        where = [
            f"ec.employee_id IN ({','.join('?' for _ in chunk)})",
            "upper(ec.contract_type)='PKWT'",
            "ec.deleted_at IS NULL",
        ]
        params = list(chunk)
        if tenant_id is not None:
            where.extend(["a.tenant_id=?", "(ec.tenant_id IS NULL OR ec.tenant_id=?)"])
            params.extend([int(tenant_id), int(tenant_id)])
        if site_id is not None:
            where.append("a.site_id=?")
            params.append(int(site_id))
        rows = conn.execute(
            f"""SELECT ec.id, ec.employee_id, ec.start_date, ec.end_date,
                       ec.agreement_date, ec.created_at
                FROM employee_contracts ec
                LEFT JOIN assignments a ON a.id=ec.assignment_id
                WHERE {' AND '.join(where)}
                ORDER BY ec.employee_id, ec.start_date, ec.end_date, ec.id""",
            params,
        ).fetchall()
        intervals_by_bucket: dict[tuple[int, int | None], list[tuple[date, date]]] = {}
        for row in rows:
            employee_id = int(row["employee_id"])
            periods = periods_by_employee.get(employee_id, [])
            start = _date_or_none(row["start_date"])
            end = _date_or_none(row["end_date"])
            anchors = [
                start,
                _date_or_none(row["agreement_date"]),
                _date_or_none(str(row["created_at"] or "")[:10]),
            ]

            matching = []
            if start is not None and end is not None and end >= start and periods:
                for period in periods:
                    period_start = _date_or_none(period.get("start_date"))
                    period_end = _date_or_none(period.get("end_date"))
                    if (
                        period_start is not None
                        and start >= period_start
                        and (period_end is None or end <= period_end)
                    ):
                        matching.append(period)
            else:
                for anchor in anchors:
                    if anchor is None:
                        continue
                    matching = []
                    for period in periods:
                        period_start = _date_or_none(period.get("start_date"))
                        period_end = _date_or_none(period.get("end_date"))
                        if period_start and anchor >= period_start and (period_end is None or anchor <= period_end):
                            matching.append(period)
                    if len(matching) == 1:
                        break
            period_id = int(matching[0]["id"]) if len(matching) == 1 and matching[0].get("id") is not None else None
            bucket = (employee_id, period_id)
            contract_buckets[int(row["id"])] = bucket
            summary = histories.setdefault(bucket, dict(empty))
            summary["contract_count"] += 1
            if start is None or end is None or end < start:
                continue
            if period_id is not None:
                period = matching[0]
                period_start = _date_or_none(period.get("start_date"))
                period_end = _date_or_none(period.get("end_date"))
                start = max(start, period_start) if period_start else start
                end = min(end, period_end) if period_end else end
            if end >= start:
                intervals_by_bucket.setdefault(bucket, []).append((start, end))

        for bucket, intervals in intervals_by_bucket.items():
            merged: list[list[date]] = []
            for start, end in intervals:
                if merged and start <= merged[-1][1] + timedelta(days=1):
                    merged[-1][1] = max(merged[-1][1], end)
                else:
                    merged.append([start, end])
            histories[bucket]["duration_days"] = sum((end - start).days + 1 for start, end in merged)

    for summary in histories.values():
        summary["duration_label"] = _pkwt_duration_label(summary["duration_days"])
    return {contract_id: histories[bucket] for contract_id, bucket in contract_buckets.items()}


def _date_or_none(value) -> date | None:
    try:
        return date.fromisoformat(str(value or "")[:10])
    except ValueError:
        return None


def list_contracts(
    conn,
    *,
    employee_id=None,
    status=None,
    search=None,
    expiring=False,
    tenant_id=None,
    site_id=None,
) -> list[dict]:
    ensure_schema(conn)
    refresh_expiry(conn)
    where = ["upper(ec.contract_type)='PKWT'", "ec.deleted_at IS NULL"]
    params = []
    if employee_id:
        where.append("ec.employee_id=?"); params.append(int(employee_id))
    if tenant_id is not None:
        where.append("a.tenant_id=?"); params.append(int(tenant_id))
        where.append("(ec.tenant_id IS NULL OR ec.tenant_id=?)"); params.append(int(tenant_id))
    if site_id is not None:
        where.append("a.site_id=?"); params.append(int(site_id))
    if status:
        where.append("upper(ec.contract_status)=?"); params.append(str(status).upper())
    if expiring:
        where.append("upper(ec.contract_status) IN ('EXPIRING','EXPIRED')")
    if search:
        q = f"%{str(search).strip()}%"
        where.append("(e.nik LIKE ? OR e.name LIKE ? OR ec.contract_number LIKE ? OR e.ktp_number LIKE ? OR c.name LIKE ? OR s.name LIKE ?)")
        params.extend([q] * 6)
    rows = conn.execute(
        f"""SELECT ec.* FROM employee_contracts ec JOIN employees e ON e.id=ec.employee_id
            LEFT JOIN assignments a ON a.id=ec.assignment_id LEFT JOIN clients c ON c.id=a.client_id LEFT JOIN sites s ON s.id=a.site_id
            WHERE {' AND '.join(where)} ORDER BY ec.end_date, ec.id DESC""", params).fetchall()
    items = [_serialize(conn, row) for row in rows]
    history = _employee_pkwt_history(
        conn,
        {int(item["employee_id"]) for item in items},
        tenant_id=tenant_id,
        site_id=site_id,
    )
    for item in items:
        item["employee_pkwt_history"] = history.get(
            int(item["id"]),
            {"contract_count": 0, "duration_days": 0, "duration_label": "0 hari"},
        )
    return items


def activate(conn, contract_id: int, actor) -> dict:
    item = get_contract(conn, contract_id)
    if item["contract_status"] != "DRAFT":
        raise PKWTError("CONTRACT_NOT_ACTIVATABLE")
    missing = _missing_for_activation(
        item["employee"],
        {
            "client_id": bool(item["assignment"].get("client")),
            "client_name": item["assignment"].get("client"),
            "job_title": item["assignment"].get("position"),
            "site_id": item["assignment"].get("site_id"),
            "site_name": item["assignment"].get("site"),
        },
        item,
    )
    if missing:
        raise PKWTError("CONTRACT_ACTIVATION_INCOMPLETE", missing=missing)
    assignment = _assignment_context(
        conn, int(item["assignment_id"]), int(item["employee_id"])
    )
    _validate_contract_period(
        conn,
        employee_id=int(item["employee_id"]),
        assignment=assignment,
        start_date=item.get("start_date"),
        end_date=item.get("end_date"),
        require_employment_period=True,
    )
    duplicate = conn.execute("SELECT id FROM employee_contracts WHERE employee_id=? AND id!=? AND id!=COALESCE(?, -1) AND upper(contract_status) IN ('ACTIVE','EXPIRING') AND deleted_at IS NULL", (item["employee_id"], contract_id, item.get("renewed_from_contract_id"))).fetchone()
    if duplicate:
        raise PKWTError("ACTIVE_CONTRACT_ALREADY_EXISTS")
    now = _now()
    if item.get("renewed_from_contract_id"):
        source = get_contract(conn, int(item["renewed_from_contract_id"]))
        if source.get("decision_status") != "RENEW":
            raise PKWTError("CONTRACT_NOT_RENEWABLE")
        conn.execute("UPDATE employee_contracts SET contract_status='RENEWED',is_active=0,updated_at=?,updated_by_user_id=? WHERE id=?", (now,_actor_value(actor,"id"),source["id"]))
        renewed = get_contract(conn, source["id"])
        _audit(conn, renewed, "PKWT_RENEWED", actor, old=source, new=renewed)
    conn.execute("UPDATE employee_contracts SET contract_status='ACTIVE',is_active=1,activated_at=?,activated_by_user_id=?,updated_at=?,updated_by_user_id=? WHERE id=?", (now,_actor_value(actor,"id"),now,_actor_value(actor,"id"),contract_id))
    updated = get_contract(conn, contract_id)
    _audit(conn, updated, "PKWT_ACTIVATED", actor, old=item, new=updated)
    return updated


def decide(conn, contract_id: int, decision: str, actor, note: str = "") -> dict:
    item = get_contract(conn, contract_id)
    decision = decision.upper()
    if decision not in {"RENEW", "STOP"}:
        raise PKWTError("CONTRACT_DECISION_INVALID")
    if item.get("decision_status") not in (None, "PENDING"):
        raise PKWTError("CONTRACT_ALREADY_DECIDED")
    now = _now()
    conn.execute("UPDATE employee_contracts SET decision_status=?,decision_date=?,decision_by_user_id=?,decision_note=?,updated_at=? WHERE id=?", (decision,now,_actor_value(actor,"id"),note,now,contract_id))
    updated = get_contract(conn, contract_id)
    _audit(conn, updated, f"PKWT_{decision}_SELECTED", actor, old=item, new=updated, reason=note)
    if decision == "RENEW":
        draft = create_contract(conn, {"employee_id":item["employee_id"], "assignment_id":item["assignment_id"], "renewed_from_contract_id":contract_id}, actor)
        updated["renewal_draft"] = draft
    return updated


def terminate(conn, contract_id: int, actor, reason: str) -> dict:
    if not str(reason or "").strip():
        raise PKWTError("TERMINATION_REASON_REQUIRED")
    item = get_contract(conn, contract_id); now = _now()
    conn.execute("UPDATE employee_contracts SET contract_status='STOPPED',is_active=0,terminated_at=?,terminated_by_user_id=?,termination_reason=?,updated_at=? WHERE id=?", (now,_actor_value(actor,"id"),reason,now,contract_id))
    updated = get_contract(conn, contract_id)
    _audit(conn, updated, "PKWT_TERMINATED", actor, old=item, new=updated, reason=reason)
    return updated


def refresh_expiry(conn, business_date: date | None = None) -> dict:
    ensure_schema(conn); today = business_date or date.today(); changed = 0; notified = 0
    rows = conn.execute("SELECT * FROM employee_contracts WHERE upper(contract_type)='PKWT' AND upper(contract_status) IN ('ACTIVE','EXPIRING') AND deleted_at IS NULL").fetchall()
    for raw in rows:
        row = dict(raw); remaining = (date.fromisoformat(row["end_date"]) - today).days
        status = "EXPIRED" if remaining < 0 else "EXPIRING" if remaining <= 98 else "ACTIVE"
        if status != row["contract_status"]:
            conn.execute("UPDATE employee_contracts SET contract_status=?,is_active=?,updated_at=? WHERE id=?", (status, 0 if status=="EXPIRED" else 1, _now(), row["id"])); changed += 1
            current = dict(conn.execute("SELECT * FROM employee_contracts WHERE id=?",(row["id"],)).fetchone())
            _audit(conn,current,"PKWT_EXPIRED" if status=="EXPIRED" else "PKWT_EXPIRING",None,old=row,new=current,source="SCHEDULED_JOB")
        if 0 <= remaining <= 98 and not row.get("expiry_notification_at"):
            created_at = _now()
            conn.execute("UPDATE employee_contracts SET expiry_notification_at=? WHERE id=?", (created_at,row["id"])); notified += 1
            current = dict(conn.execute("SELECT * FROM employee_contracts WHERE id=?",(row["id"],)).fetchone())
            _audit(conn,current,"PKWT_EXPIRING_NOTIFICATION_CREATED",None,new={"days_remaining":remaining},source="SCHEDULED_JOB")
            if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='notifications'").fetchone():
                detail = _serialize(conn, current)
                message = (
                    f"{detail['employee']['nik']} · {detail['employee']['name']} · {detail.get('contract_number') or '-'} · "
                    f"PKWT ke-{detail.get('contract_sequence') or '-'} · {detail['assignment'].get('client') or '-'} · "
                    f"{detail['assignment'].get('site') or '-'} · {detail['assignment'].get('position') or '-'} · "
                    f"{detail.get('start_date')} s.d. {detail.get('end_date')} · tersisa {remaining} hari · keputusan PENDING"
                )
                users = conn.execute(
                    "SELECT id FROM users WHERE lower(role) IN ('hr_superadmin','hr_admin','admin') AND is_active=1 AND (? IS NULL OR tenant_id=?)",
                    (row.get("tenant_id"), row.get("tenant_id")),
                ).fetchall()
                for user in users:
                    conn.execute(
                        "INSERT INTO notifications(user_id,title,message,notification_type,type,is_read,created_at) VALUES(?, 'PKWT akan berakhir', ?, 'warning', 'warning', 0, ?)",
                        (user["id"], message, created_at),
                    )
    return {"changed": changed, "notifications_created": notified}


_ONES = ["Nol","Satu","Dua","Tiga","Empat","Lima","Enam","Tujuh","Delapan","Sembilan","Sepuluh","Sebelas"]
def _words(n: int) -> str:
    if n < 12: return _ONES[n]
    if n < 20: return _words(n-10)+" Belas"
    if n < 100: return _words(n//10)+" Puluh"+(" "+_words(n%10) if n%10 else "")
    if n < 200: return "Seratus"+(" "+_words(n-100) if n>100 else "")
    if n < 1000: return _words(n//100)+" Ratus"+(" "+_words(n%100) if n%100 else "")
    if n < 2000: return "Seribu"+(" "+_words(n-1000) if n>1000 else "")
    return _words(n//1000)+" Ribu"+(" "+_words(n%1000) if n%1000 else "")


def date_in_indonesian_words(value: str) -> str:
    parsed = date.fromisoformat(value)
    months = ["Januari","Februari","Maret","April","Mei","Juni","Juli","Agustus","September","Oktober","November","Desember"]
    return f"Tanggal {_words(parsed.day)} Bulan {months[parsed.month-1]} Tahun {_words(parsed.year)}"


def document_context(conn, contract_id: int) -> dict:
    item = get_contract(conn, contract_id)
    return {"employee": item["employee"], "assignment": item["assignment"], "contract": {**{k:item.get(k) for k in ("agreement_date","start_date","end_date","contract_sequence","contract_number","contract_status")}, "status":item["contract_status"], "start_date_in_words":date_in_indonesian_words(item["start_date"]), "end_date_in_words":date_in_indonesian_words(item["end_date"])}}


def mark_document_generated(conn, contract_id: int, actor, path: str, snapshot: dict) -> dict:
    now=_now(); conn.execute("UPDATE employee_contracts SET document_status='GENERATED',document_path=?,document_snapshot_json=?,updated_at=? WHERE id=?",(path,json.dumps(snapshot,ensure_ascii=False),now,contract_id))
    item=get_contract(conn,contract_id); _audit(conn,item,"PKWT_DOCUMENT_GENERATED",actor,new={"document_path":path}); return item


def parse_xlsx_rows(path: str) -> list[dict]:
    ns={"m":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(path) as archive:
        shared=[]
        if "xl/sharedStrings.xml" in archive.namelist():
            root=ET.fromstring(archive.read("xl/sharedStrings.xml"))
            shared=["".join(t.text or "" for t in si.iter("{%s}t"%ns["m"])) for si in root.findall("m:si",ns)]
        sheet=ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))
    matrix=[]
    for row in sheet.findall(".//m:sheetData/m:row",ns):
        values={}
        for cell in row.findall("m:c",ns):
            ref=cell.get("r",""); col=re.match(r"[A-Z]+",ref).group(0); node=cell.find("m:v",ns); value="" if node is None else node.text
            if cell.get("t")=="s" and value: value=shared[int(value)]
            values[col]=value
        matrix.append(values)
    if not matrix: return []
    keys={"B":"nik","C":"name","D":"project","E":"position","F":"start_date","H":"end_date","J":"address","K":"agreement_date","L":"contract_sequence","M":"contract_number","N":"status","O":"id_card_number","P":"placement"}
    return [{key:row.get(col,"") for col,key in keys.items()} for row in matrix[1:] if any(row.get(col) for col in keys)]
