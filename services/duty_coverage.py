from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
import hashlib
import hmac
import json
from pathlib import Path
import re
import secrets
import sqlite3
import tempfile
from typing import Callable, Iterable


DUTY_COVERAGE_MODES = {"planned", "emergency"}
DUTY_COVERAGE_STATUSES = {
    "DRAFT",
    "READY",
    "PENDING_APPROVAL",
    "APPROVED",
    "APPLIED",
    "CLOSED",
    "EMERGENCY_APPLIED",
    "REVIEW_PENDING",
    "REVIEWED",
    "REVIEW_REJECTED",
    "REVIEW_OVERDUE",
    "RECOVERY_REQUIRED",
    "REJECTED",
    "CANCELLED",
    "EXPIRED",
    "APPLY_FAILED",
}
DUTY_COVERAGE_TERMINAL_STATUSES = {"CLOSED", "REJECTED", "CANCELLED", "EXPIRED"}
DUTY_COVERAGE_SAFE_COMMANDS = {
    "mark_ready": ({"DRAFT"}, "READY", "CASE_READY"),
    "submit_for_approval": ({"READY"}, "PENDING_APPROVAL", "APPROVAL_REQUESTED"),
    "approve": ({"PENDING_APPROVAL"}, "APPROVED", "APPROVED"),
    "reject": ({"PENDING_APPROVAL"}, "REJECTED", "REJECTED"),
    "cancel": ({"DRAFT", "READY", "PENDING_APPROVAL", "APPROVED"}, "CANCELLED", "CANCELLED"),
    "expire": ({"DRAFT", "READY"}, "EXPIRED", "EXPIRED"),
}
DUTY_COVERAGE_REASON_CODES = {
    "approved_leave",
    "sick",
    "no_show",
    "emergency",
    "permission",
    "other",
}

_CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_EMAIL_IN_NOTE = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
_PHONE_IN_NOTE = re.compile(r"(?<!\d)(?:\+?62|0)[\d\s().-]{7,}\d(?!\d)")

_CANDIDATE_PREVIEW_STATUSES = {
    "DRAFT",
    "READY",
    "PENDING_APPROVAL",
    "APPROVED",
    "APPLY_FAILED",
}
_CANDIDATE_NOT_EVALUATED_RULES = (
    "minimum_rest_hours",
    "maximum_work_hours",
    "consecutive_work_days",
    "required_certification",
    "required_position",
)
_COORDINATOR_CONFIRMATION_METHODS = {"in_person", "phone", "chat"}
_COMMAND_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{7,127}$")


@dataclass(frozen=True)
class DutyCoverageError(ValueError):
    code: str
    message: str
    http_status: int = 400

    def __str__(self) -> str:
        return self.message


def _now_ts() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _row_dict(row: sqlite3.Row | dict | None) -> dict | None:
    return dict(row) if row is not None else None


def _bounded_note(value: object, *, field: str, limit: int = 500) -> str | None:
    raw = _CONTROL_CHARACTERS.sub("", str(value or ""))
    normalized = " ".join(raw.split()).strip()
    if not normalized:
        return None
    if len(normalized) > limit:
        raise DutyCoverageError(
            "coverage_invalid_payload",
            f"{field} maksimal {limit} karakter.",
            422,
        )
    return normalized


def _redacted_confirmation_note(value: object) -> str | None:
    note = _bounded_note(value, field="Confirmation note", limit=300)
    if not note:
        return None
    note = _EMAIL_IN_NOTE.sub("[redacted-email]", note)
    return _PHONE_IN_NOTE.sub("[redacted-phone]", note)


def _redacted_note(
    value: object, *, field: str, limit: int = 500
) -> str | None:
    note = _bounded_note(value, field=field, limit=limit)
    if not note:
        return None
    note = _EMAIL_IN_NOTE.sub("[redacted-email]", note)
    return _PHONE_IN_NOTE.sub("[redacted-phone]", note)


def _json_text(value: object) -> str:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def new_case_key() -> str:
    return f"dc_{secrets.token_urlsafe(18)}"


def _stable_digest(value: object) -> str:
    return hashlib.sha256(_json_text(value).encode("utf-8")).hexdigest()


def _parse_json_object(raw: object) -> dict:
    if isinstance(raw, dict):
        return raw
    try:
        parsed = json.loads(str(raw or "{}"))
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _parse_clock(value: object) -> tuple[int, int, int] | None:
    parts = str(value or "").strip().split(":")
    if len(parts) not in {2, 3}:
        return None
    try:
        hour, minute = int(parts[0]), int(parts[1])
        second = int(parts[2]) if len(parts) == 3 else 0
    except ValueError:
        return None
    if not (0 <= hour <= 23 and 0 <= minute <= 59 and 0 <= second <= 59):
        return None
    return hour, minute, second


def _duty_interval(
    duty_date: object,
    start_time: object,
    end_time: object,
    is_overnight: object,
) -> tuple[datetime, datetime] | None:
    try:
        day = date.fromisoformat(str(duty_date))
    except ValueError:
        return None
    start_clock = _parse_clock(start_time)
    end_clock = _parse_clock(end_time)
    if not start_clock or not end_clock:
        return None
    start = datetime.combine(day, datetime.min.time()).replace(
        hour=start_clock[0], minute=start_clock[1], second=start_clock[2]
    )
    end = datetime.combine(day, datetime.min.time()).replace(
        hour=end_clock[0], minute=end_clock[1], second=end_clock[2]
    )
    if bool(int(is_overnight or 0)) or end <= start:
        end += timedelta(days=1)
    return start, end


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the additive Phase 1 persistence contract without committing."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS duty_coverage_cases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_key TEXT NOT NULL UNIQUE,
            tenant_id INTEGER NOT NULL,
            mode TEXT NOT NULL CHECK (mode IN ('planned', 'emergency')),
            status TEXT NOT NULL CHECK (status IN (
                'DRAFT', 'READY', 'PENDING_APPROVAL', 'APPROVED', 'APPLIED',
                'CLOSED', 'EMERGENCY_APPLIED', 'REVIEW_PENDING', 'REVIEWED',
                'REVIEW_REJECTED', 'REVIEW_OVERDUE', 'RECOVERY_REQUIRED',
                'REJECTED', 'CANCELLED', 'EXPIRED', 'APPLY_FAILED'
            )),
            original_roster_id INTEGER NOT NULL,
            absent_employee_id INTEGER NOT NULL,
            absent_employee_user_id INTEGER,
            leave_request_id INTEGER,
            replacement_employee_id INTEGER,
            replacement_employee_user_id INTEGER,
            replacement_assignment_id INTEGER,
            replacement_roster_id INTEGER,
            client_id INTEGER,
            site_id INTEGER NOT NULL,
            shift_id INTEGER NOT NULL,
            duty_date TEXT NOT NULL,
            timezone_snapshot TEXT NOT NULL DEFAULT 'Asia/Jakarta',
            shift_snapshot_json TEXT NOT NULL,
            work_mode_snapshot_json TEXT NOT NULL,
            original_roster_snapshot_json TEXT NOT NULL,
            replacement_before_snapshot_json TEXT,
            replacement_after_snapshot_json TEXT,
            reason_code TEXT NOT NULL,
            reason_note TEXT CHECK (reason_note IS NULL OR length(reason_note) <= 500),
            confirmation_method TEXT CHECK (
                confirmation_method IS NULL OR
                confirmation_method IN ('self_service', 'in_person', 'phone', 'chat')
            ),
            confirmed_by_user_id INTEGER,
            confirmed_at TEXT,
            approved_by_user_id INTEGER,
            approved_at TEXT,
            emergency_applied_by_user_id INTEGER,
            emergency_applied_at TEXT,
            review_due_at TEXT,
            reviewed_by_user_id INTEGER,
            reviewed_at TEXT,
            review_note TEXT CHECK (review_note IS NULL OR length(review_note) <= 500),
            apply_claim_token TEXT,
            apply_claimed_by_user_id INTEGER,
            apply_claimed_at TEXT,
            applied_at TEXT,
            revision INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
            created_by_user_id INTEGER NOT NULL,
            updated_by_user_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            CHECK (
                replacement_employee_id IS NULL OR
                replacement_employee_id <> absent_employee_id
            ),
            FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY(original_roster_id) REFERENCES employee_rosters(id) ON DELETE RESTRICT,
            FOREIGN KEY(absent_employee_id) REFERENCES employees(id) ON DELETE RESTRICT,
            FOREIGN KEY(absent_employee_user_id) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY(leave_request_id) REFERENCES leave_requests(id) ON DELETE RESTRICT,
            FOREIGN KEY(replacement_employee_id) REFERENCES employees(id) ON DELETE RESTRICT,
            FOREIGN KEY(replacement_employee_user_id) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY(replacement_assignment_id) REFERENCES assignments(id) ON DELETE RESTRICT,
            FOREIGN KEY(replacement_roster_id) REFERENCES employee_rosters(id) ON DELETE RESTRICT,
            FOREIGN KEY(client_id) REFERENCES clients(id) ON DELETE RESTRICT,
            FOREIGN KEY(site_id) REFERENCES sites(id) ON DELETE RESTRICT,
            FOREIGN KEY(shift_id) REFERENCES shifts(id) ON DELETE RESTRICT,
            FOREIGN KEY(created_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY(updated_by_user_id) REFERENCES users(id) ON DELETE RESTRICT
        );

        CREATE TABLE IF NOT EXISTS duty_coverage_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tenant_id INTEGER NOT NULL,
            case_id INTEGER NOT NULL,
            event_type TEXT NOT NULL,
            from_status TEXT,
            to_status TEXT,
            actor_user_id INTEGER NOT NULL,
            actor_role TEXT NOT NULL,
            reason_code TEXT,
            details_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL,
            FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY(case_id) REFERENCES duty_coverage_cases(id) ON DELETE RESTRICT,
            FOREIGN KEY(actor_user_id) REFERENCES users(id) ON DELETE RESTRICT
        );

        CREATE TABLE IF NOT EXISTS duty_coverage_security_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tenant_id INTEGER NOT NULL,
            actor_user_id INTEGER NOT NULL,
            actor_role TEXT NOT NULL,
            denial_code TEXT NOT NULL,
            route_name TEXT NOT NULL,
            case_key_digest TEXT,
            site_id INTEGER,
            created_at TEXT NOT NULL,
            FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY(actor_user_id) REFERENCES users(id) ON DELETE RESTRICT
        );

        CREATE TABLE IF NOT EXISTS duty_coverage_notification_outbox (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tenant_id INTEGER NOT NULL,
            case_id INTEGER NOT NULL,
            event_key TEXT NOT NULL,
            recipient_user_id INTEGER NOT NULL,
            title TEXT NOT NULL CHECK(length(title) <= 160),
            message TEXT NOT NULL CHECK(length(message) <= 1000),
            notification_type TEXT NOT NULL DEFAULT 'info',
            status TEXT NOT NULL DEFAULT 'pending'
                CHECK(status IN ('pending', 'processing', 'failed', 'delivered')),
            attempt_count INTEGER NOT NULL DEFAULT 0 CHECK(attempt_count >= 0),
            max_attempts INTEGER NOT NULL DEFAULT 5 CHECK(max_attempts BETWEEN 1 AND 10),
            next_attempt_at TEXT NOT NULL,
            last_error_code TEXT,
            delivered_at TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY(case_id) REFERENCES duty_coverage_cases(id) ON DELETE RESTRICT,
            FOREIGN KEY(recipient_user_id) REFERENCES users(id) ON DELETE RESTRICT,
            UNIQUE(tenant_id, case_id, event_key, recipient_user_id)
        );

        CREATE INDEX IF NOT EXISTS idx_duty_coverage_cases_tenant_status
            ON duty_coverage_cases(tenant_id, status, updated_at);
        CREATE INDEX IF NOT EXISTS idx_duty_coverage_cases_tenant_site_date
            ON duty_coverage_cases(tenant_id, site_id, duty_date);
        CREATE INDEX IF NOT EXISTS idx_duty_coverage_cases_review_due
            ON duty_coverage_cases(tenant_id, status, review_due_at);
        CREATE INDEX IF NOT EXISTS idx_duty_coverage_cases_original_roster
            ON duty_coverage_cases(tenant_id, original_roster_id);
        CREATE INDEX IF NOT EXISTS idx_duty_coverage_cases_leave
            ON duty_coverage_cases(tenant_id, leave_request_id);
        CREATE INDEX IF NOT EXISTS idx_duty_coverage_cases_replacement_roster
            ON duty_coverage_cases(tenant_id, replacement_roster_id);
        CREATE UNIQUE INDEX IF NOT EXISTS uq_duty_coverage_active_origin
            ON duty_coverage_cases(tenant_id, original_roster_id)
            WHERE status NOT IN ('CLOSED', 'REJECTED', 'CANCELLED', 'EXPIRED');
        CREATE UNIQUE INDEX IF NOT EXISTS uq_duty_coverage_apply_claim
            ON duty_coverage_cases(apply_claim_token)
            WHERE apply_claim_token IS NOT NULL;
        CREATE INDEX IF NOT EXISTS idx_duty_coverage_events_case
            ON duty_coverage_events(tenant_id, case_id, id);
        CREATE INDEX IF NOT EXISTS idx_duty_coverage_events_type_created
            ON duty_coverage_events(tenant_id, event_type, created_at);
        CREATE INDEX IF NOT EXISTS idx_duty_coverage_security_events_tenant_created
            ON duty_coverage_security_events(tenant_id, created_at, denial_code);
        CREATE INDEX IF NOT EXISTS idx_duty_coverage_notification_due
            ON duty_coverage_notification_outbox(
                tenant_id, status, next_attempt_at, id
            );

        CREATE TRIGGER IF NOT EXISTS trg_duty_coverage_events_no_update
        BEFORE UPDATE ON duty_coverage_events
        BEGIN
            SELECT RAISE(ABORT, 'duty_coverage_events are immutable');
        END;
        CREATE TRIGGER IF NOT EXISTS trg_duty_coverage_events_no_delete
        BEFORE DELETE ON duty_coverage_events
        BEGIN
            SELECT RAISE(ABORT, 'duty_coverage_events are immutable');
        END;
        CREATE TRIGGER IF NOT EXISTS trg_duty_coverage_cases_no_delete
        BEFORE DELETE ON duty_coverage_cases
        BEGIN
            SELECT RAISE(ABORT, 'duty_coverage_cases cannot be deleted');
        END;
        CREATE TRIGGER IF NOT EXISTS trg_duty_coverage_security_events_no_update
        BEFORE UPDATE ON duty_coverage_security_events
        BEGIN
            SELECT RAISE(ABORT, 'duty_coverage_security_events are immutable');
        END;
        CREATE TRIGGER IF NOT EXISTS trg_duty_coverage_security_events_no_delete
        BEFORE DELETE ON duty_coverage_security_events
        BEGIN
            SELECT RAISE(ABORT, 'duty_coverage_security_events are immutable');
        END;
        """
    )


def rollback_schema(conn: sqlite3.Connection) -> None:
    """Rollback Duty Coverage only on an empty disposable database."""
    for table_name in (
        "leave_duty_coverage_link_events",
        "leave_duty_coverage_links",
        "duty_coverage_coordinator_assignments",
        "duty_coverage_notification_outbox",
        "duty_coverage_security_events",
        "duty_coverage_events",
        "duty_coverage_cases",
    ):
        row = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
            (table_name,),
        ).fetchone()
        if row and int(conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]) > 0:
            raise DutyCoverageError(
                "coverage_rollback_not_empty",
                "Rollback Duty Coverage ditolak karena history sudah tersedia.",
                409,
            )
    conn.executescript(
        """
        DROP TRIGGER IF EXISTS trg_leave_dc_link_events_no_update;
        DROP TRIGGER IF EXISTS trg_leave_dc_link_events_no_delete;
        DROP TRIGGER IF EXISTS trg_leave_dc_links_no_delete;
        DROP TRIGGER IF EXISTS trg_dc_coordinator_no_delete;
        DROP TRIGGER IF EXISTS trg_duty_coverage_events_no_update;
        DROP TRIGGER IF EXISTS trg_duty_coverage_events_no_delete;
        DROP TRIGGER IF EXISTS trg_duty_coverage_cases_no_delete;
        DROP TRIGGER IF EXISTS trg_duty_coverage_security_events_no_update;
        DROP TRIGGER IF EXISTS trg_duty_coverage_security_events_no_delete;
        DROP TABLE IF EXISTS leave_duty_coverage_link_events;
        DROP TABLE IF EXISTS leave_duty_coverage_links;
        DROP TABLE IF EXISTS duty_coverage_coordinator_assignments;
        DROP TABLE IF EXISTS duty_coverage_notification_outbox;
        DROP TABLE IF EXISTS duty_coverage_security_events;
        DROP TABLE IF EXISTS duty_coverage_events;
        DROP TABLE IF EXISTS duty_coverage_cases;
        """
    )


class DutyCoverageRepository:
    """Tenant-bound repository. The caller owns commit and rollback."""

    def __init__(self, conn: sqlite3.Connection, tenant_id: int):
        normalized_tenant_id = int(tenant_id or 0)
        if normalized_tenant_id <= 0:
            raise DutyCoverageError(
                "coverage_scope_mismatch", "Tenant Duty Coverage wajib tersedia.", 403
            )
        self.conn = conn
        self.tenant_id = normalized_tenant_id

    def resolve_original_roster(self, roster_id: int) -> dict:
        row = self.conn.execute(
            """
            SELECT r.id, r.tenant_id, r.employee_id, r.employee_user_id,
                   r.assignment_id, r.client_id, r.site_id, r.shift_id,
                   r.work_mode_policy_id, r.work_mode_policy_version_id,
                   r.work_mode, r.roster_date, r.status, r.source,
                   r.source_reference, r.locked_at, r.published_at, r.updated_at,
                   s.timezone AS site_timezone,
                   sh.code AS shift_code, sh.name AS shift_name,
                   sh.start_time, sh.end_time, sh.is_overnight, sh.is_off_day
            FROM employee_rosters r
            LEFT JOIN sites s ON s.id = r.site_id
            LEFT JOIN shifts sh ON sh.id = r.shift_id
            WHERE r.id = ? AND r.tenant_id = ?
            LIMIT 1
            """,
            (int(roster_id or 0), self.tenant_id),
        ).fetchone()
        origin = _row_dict(row)
        if not origin:
            raise DutyCoverageError(
                "coverage_original_roster_not_found",
                "Roster asal tidak ditemukan dalam scope tenant.",
                404,
            )
        if str(origin.get("status") or "").lower() != "scheduled":
            raise DutyCoverageError(
                "coverage_original_roster_invalid",
                "Roster asal harus berstatus scheduled.",
                409,
            )
        required = ("employee_id", "site_id", "shift_id", "roster_date")
        if any(not origin.get(key) for key in required):
            raise DutyCoverageError(
                "coverage_original_roster_invalid",
                "Roster asal belum memenuhi kontrak canonical.",
                409,
            )
        return origin

    def create_case(
        self,
        payload: dict,
        *,
        actor_user_id: int,
        actor_role: str,
        origin: dict | None = None,
    ) -> dict:
        mode = str(payload.get("mode") or "planned").strip().lower()
        if mode not in DUTY_COVERAGE_MODES:
            raise DutyCoverageError(
                "coverage_invalid_payload", "Mode Duty Coverage tidak valid.", 422
            )
        reason_code = str(payload.get("reason_code") or "").strip().lower()
        if reason_code not in DUTY_COVERAGE_REASON_CODES:
            raise DutyCoverageError(
                "coverage_invalid_payload", "Reason code Duty Coverage tidak valid.", 422
            )
        reason_note = _redacted_note(payload.get("reason_note"), field="Reason note")
        origin = origin or self.resolve_original_roster(int(payload.get("original_roster_id") or 0))
        supplied_site_id = int(payload.get("site_id") or 0) or None
        if supplied_site_id and supplied_site_id != int(origin["site_id"]):
            raise DutyCoverageError(
                "coverage_scope_mismatch",
                "Site request tidak cocok dengan roster asal.",
                403,
            )
        existing = self.conn.execute(
            """
            SELECT case_key FROM duty_coverage_cases
            WHERE tenant_id = ? AND original_roster_id = ?
              AND status NOT IN ('CLOSED', 'REJECTED', 'CANCELLED', 'EXPIRED')
            LIMIT 1
            """,
            (self.tenant_id, int(origin["id"])),
        ).fetchone()
        if existing:
            raise DutyCoverageError(
                "coverage_case_active_exists",
                "Kasus aktif untuk roster asal ini sudah tersedia.",
                409,
            )
        leave_request_id = int(payload.get("leave_request_id") or 0) or None
        if leave_request_id:
            leave_row = self.conn.execute(
                """
                SELECT id, employee_id, employee_user_id, site_id, site_id_snapshot,
                       date_from, date_to, deleted_at
                FROM leave_requests WHERE id = ?
                """,
                (leave_request_id,),
            ).fetchone()
            leave = _row_dict(leave_row)
            leave_site_id = int(
                (leave or {}).get("site_id_snapshot") or (leave or {}).get("site_id") or 0
            )
            if (
                not leave
                or leave.get("deleted_at")
                or int(leave.get("employee_id") or 0) != int(origin["employee_id"])
                or leave_site_id != int(origin["site_id"])
                or str(leave.get("date_from") or "") > str(origin["roster_date"])
                or str(leave.get("date_to") or "") < str(origin["roster_date"])
            ):
                raise DutyCoverageError(
                    "coverage_leave_scope_mismatch",
                    "Leave link tidak cocok dengan Employee, site, atau tanggal duty.",
                    422,
                )
        now = _now_ts()
        shift_snapshot = {
            "shift_id": int(origin["shift_id"]),
            "code": origin.get("shift_code"),
            "name": origin.get("shift_name"),
            "start_time": origin.get("start_time"),
            "end_time": origin.get("end_time"),
            "is_overnight": int(origin.get("is_overnight") or 0),
            "is_off_day": int(origin.get("is_off_day") or 0),
        }
        work_mode_snapshot = {
            "work_mode_policy_id": origin.get("work_mode_policy_id"),
            "work_mode_policy_version_id": origin.get("work_mode_policy_version_id"),
            "work_mode": origin.get("work_mode"),
        }
        roster_snapshot = {
            key: origin.get(key)
            for key in (
                "id", "tenant_id", "employee_id", "employee_user_id", "assignment_id",
                "client_id", "site_id", "shift_id", "work_mode_policy_id",
                "work_mode_policy_version_id", "work_mode", "roster_date", "status",
                "source", "source_reference", "locked_at", "published_at", "updated_at",
            )
        }
        last_error: sqlite3.IntegrityError | None = None
        for _attempt in range(3):
            case_key = new_case_key()
            try:
                cursor = self.conn.execute(
                    """
                    INSERT INTO duty_coverage_cases (
                        case_key, tenant_id, mode, status, original_roster_id,
                        absent_employee_id, absent_employee_user_id, leave_request_id,
                        client_id, site_id, shift_id, duty_date, timezone_snapshot,
                        shift_snapshot_json, work_mode_snapshot_json,
                        original_roster_snapshot_json, reason_code, reason_note,
                        revision, created_by_user_id, updated_by_user_id, created_at, updated_at
                    ) VALUES (?, ?, ?, 'DRAFT', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?)
                    """,
                    (
                        case_key,
                        self.tenant_id,
                        mode,
                        int(origin["id"]),
                        int(origin["employee_id"]),
                        int(origin.get("employee_user_id") or 0) or None,
                        leave_request_id,
                        int(origin.get("client_id") or 0) or None,
                        int(origin["site_id"]),
                        int(origin["shift_id"]),
                        str(origin["roster_date"]),
                        str(origin.get("site_timezone") or "Asia/Jakarta"),
                        _json_text(shift_snapshot),
                        _json_text(work_mode_snapshot),
                        _json_text(roster_snapshot),
                        reason_code,
                        reason_note,
                        int(actor_user_id),
                        int(actor_user_id),
                        now,
                        now,
                    ),
                )
                case_id = int(cursor.lastrowid)
                self._append_event(
                    case_id=case_id,
                    event_type="CASE_CREATED",
                    from_status=None,
                    to_status="DRAFT",
                    actor_user_id=actor_user_id,
                    actor_role=actor_role,
                    reason_code=reason_code,
                    details={"mode": mode, "original_roster_id": int(origin["id"])},
                    created_at=now,
                )
                return self.get_case(case_key)
            except sqlite3.IntegrityError as exc:
                last_error = exc
                if "case_key" not in str(exc).lower():
                    raise DutyCoverageError(
                        "coverage_case_conflict",
                        "Kasus Duty Coverage bertabrakan dengan state terbaru.",
                        409,
                    ) from exc
        raise DutyCoverageError(
            "coverage_case_key_collision",
            "Case key belum dapat dibuat. Silakan ulangi.",
            409,
        ) from last_error

    def get_case(self, case_key: str, *, include_events: bool = False) -> dict:
        row = self.conn.execute(
            """
            SELECT dc.*,
                   absent.name AS absent_employee_name,
                   absent.employee_number AS absent_employee_number,
                   replacement.name AS replacement_employee_name,
                   replacement.employee_number AS replacement_employee_number,
                   site.name AS site_name,
                   shift.name AS shift_name,
                   shift.code AS shift_code
            FROM duty_coverage_cases dc
            LEFT JOIN employees absent
              ON absent.id = dc.absent_employee_id
             AND absent.tenant_id = dc.tenant_id
            LEFT JOIN employees replacement
              ON replacement.id = dc.replacement_employee_id
             AND replacement.tenant_id = dc.tenant_id
            LEFT JOIN sites site
              ON site.id = dc.site_id
             AND site.tenant_id = dc.tenant_id
            LEFT JOIN shifts shift
              ON shift.id = dc.shift_id
             AND (shift.tenant_id = dc.tenant_id OR shift.tenant_id IS NULL)
            WHERE dc.tenant_id = ? AND dc.case_key = ?
            LIMIT 1
            """,
            (self.tenant_id, str(case_key or "").strip()),
        ).fetchone()
        case = _row_dict(row)
        if not case:
            raise DutyCoverageError(
                "coverage_case_not_found", "Kasus Duty Coverage tidak ditemukan.", 404
            )
        if include_events:
            case["events"] = [
                dict(event)
                for event in self.conn.execute(
                    """
                    SELECT * FROM duty_coverage_events
                    WHERE tenant_id = ? AND case_id = ? ORDER BY id
                    """,
                    (self.tenant_id, int(case["id"])),
                ).fetchall()
            ]
        return case

    def list_cases(
        self,
        *,
        statuses: Iterable[str] | None = None,
        site_ids: Iterable[int] | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        limit: int = 100,
    ) -> list[dict]:
        clauses = ["dc.tenant_id = ?"]
        params: list[object] = [self.tenant_id]
        normalized_statuses = sorted(
            {str(status).strip().upper() for status in (statuses or []) if str(status).strip()}
        )
        if any(status not in DUTY_COVERAGE_STATUSES for status in normalized_statuses):
            raise DutyCoverageError(
                "coverage_invalid_filter", "Filter status Duty Coverage tidak valid.", 422
            )
        if normalized_statuses:
            placeholders = ",".join("?" for _ in normalized_statuses)
            clauses.append(f"dc.status IN ({placeholders})")
            params.extend(normalized_statuses)
        if site_ids is not None:
            normalized_site_ids = sorted({int(site_id) for site_id in site_ids if int(site_id) > 0})
            if not normalized_site_ids:
                return []
            placeholders = ",".join("?" for _ in normalized_site_ids)
            clauses.append(f"dc.site_id IN ({placeholders})")
            params.extend(normalized_site_ids)
        if date_from:
            clauses.append("dc.duty_date >= ?")
            params.append(str(date_from))
        if date_to:
            clauses.append("dc.duty_date <= ?")
            params.append(str(date_to))
        bounded_limit = min(max(int(limit or 100), 1), 250)
        params.append(bounded_limit)
        rows = self.conn.execute(
            f"""
            SELECT dc.*,
                   absent.name AS absent_employee_name,
                   absent.employee_number AS absent_employee_number,
                   replacement.name AS replacement_employee_name,
                   replacement.employee_number AS replacement_employee_number,
                   site.name AS site_name,
                   shift.name AS shift_name,
                   shift.code AS shift_code
            FROM duty_coverage_cases dc
            LEFT JOIN employees absent
              ON absent.id = dc.absent_employee_id
             AND absent.tenant_id = dc.tenant_id
            LEFT JOIN employees replacement
              ON replacement.id = dc.replacement_employee_id
             AND replacement.tenant_id = dc.tenant_id
            LEFT JOIN sites site
              ON site.id = dc.site_id
             AND site.tenant_id = dc.tenant_id
            LEFT JOIN shifts shift
              ON shift.id = dc.shift_id
             AND (shift.tenant_id = dc.tenant_id OR shift.tenant_id IS NULL)
            WHERE {' AND '.join(clauses)}
            ORDER BY dc.duty_date DESC, dc.id DESC LIMIT ?
            """,
            tuple(params),
        ).fetchall()
        return [dict(row) for row in rows]

    def transition(
        self,
        case_key: str,
        *,
        command: str,
        expected_revision: int,
        actor_user_id: int,
        actor_role: str,
        reason_code: str | None = None,
        reason_note: object = None,
    ) -> dict:
        normalized_command = str(command or "").strip().lower()
        contract = DUTY_COVERAGE_SAFE_COMMANDS.get(normalized_command)
        if not contract:
            raise DutyCoverageError(
                "coverage_invalid_transition",
                "Command transition belum diizinkan pada Phase 1.",
                409,
            )
        allowed_from, target_status, event_type = contract
        current = self.get_case(case_key)
        current_status = str(current["status"])
        if int(current["revision"]) != int(expected_revision or 0):
            raise DutyCoverageError(
                "coverage_stale_revision",
                "Kasus berubah sejak terakhir dibuka. Muat ulang sebelum melanjutkan.",
                409,
            )
        if current_status not in allowed_from:
            raise DutyCoverageError(
                "coverage_invalid_transition",
                f"Command {normalized_command} tidak valid dari state {current_status}.",
                409,
            )
        note = _redacted_note(reason_note, field="Transition note")
        if normalized_command in {"reject", "cancel"} and not note:
            raise DutyCoverageError(
                "coverage_reason_required", "Alasan wajib diisi untuk command ini.", 422
            )
        now = _now_ts()
        cursor = self.conn.execute(
            """
            UPDATE duty_coverage_cases
            SET status = ?, revision = revision + 1,
                updated_by_user_id = ?, updated_at = ?
            WHERE tenant_id = ? AND id = ? AND revision = ? AND status = ?
            """,
            (
                target_status,
                int(actor_user_id),
                now,
                self.tenant_id,
                int(current["id"]),
                int(expected_revision),
                current_status,
            ),
        )
        if cursor.rowcount != 1:
            raise DutyCoverageError(
                "coverage_stale_revision",
                "Kasus berubah bersamaan dengan request ini.",
                409,
            )
        self._append_event(
            case_id=int(current["id"]),
            event_type=event_type,
            from_status=current_status,
            to_status=target_status,
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            reason_code=reason_code,
            details={"note": note} if note else {},
            created_at=now,
        )
        return self.get_case(case_key)

    def claim_apply(
        self,
        case_key: str,
        *,
        expected_revision: int,
        actor_user_id: int,
        actor_role: str,
        claim_token: str | None = None,
    ) -> dict:
        current = self.get_case(case_key)
        if str(current["status"]) != "APPROVED":
            raise DutyCoverageError(
                "coverage_invalid_transition", "Apply claim hanya valid dari APPROVED.", 409
            )
        normalized_token = str(claim_token or "").strip() or f"dc_claim_{secrets.token_urlsafe(18)}"
        if current.get("apply_claim_token"):
            if str(current["apply_claim_token"]) == normalized_token:
                return current
            raise DutyCoverageError(
                "coverage_apply_in_progress", "Apply claim sedang dimiliki request lain.", 409
            )
        if int(current["revision"]) != int(expected_revision or 0):
            raise DutyCoverageError(
                "coverage_stale_revision", "Kasus berubah sebelum apply claim.", 409
            )
        now = _now_ts()
        cursor = self.conn.execute(
            """
            UPDATE duty_coverage_cases
            SET apply_claim_token = ?, apply_claimed_by_user_id = ?,
                apply_claimed_at = ?, revision = revision + 1,
                updated_by_user_id = ?, updated_at = ?
            WHERE tenant_id = ? AND id = ? AND revision = ?
              AND status = 'APPROVED' AND apply_claim_token IS NULL
            """,
            (
                normalized_token,
                int(actor_user_id),
                now,
                int(actor_user_id),
                now,
                self.tenant_id,
                int(current["id"]),
                int(expected_revision),
            ),
        )
        if cursor.rowcount != 1:
            raise DutyCoverageError(
                "coverage_apply_in_progress",
                "Apply claim gagal karena state berubah atau claim sudah dimiliki.",
                409,
            )
        self._append_event(
            case_id=int(current["id"]),
            event_type="APPLY_CLAIMED",
            from_status="APPROVED",
            to_status="APPROVED",
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            reason_code=None,
            details={"claim_token_present": True},
            created_at=now,
        )
        return self.get_case(case_key)

    def _append_event(
        self,
        *,
        case_id: int,
        event_type: str,
        from_status: str | None,
        to_status: str | None,
        actor_user_id: int,
        actor_role: str,
        reason_code: str | None,
        details: dict,
        created_at: str,
    ) -> int:
        cursor = self.conn.execute(
            """
            INSERT INTO duty_coverage_events (
                tenant_id, case_id, event_type, from_status, to_status,
                actor_user_id, actor_role, reason_code, details_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                self.tenant_id,
                int(case_id),
                str(event_type),
                from_status,
                to_status,
                int(actor_user_id),
                str(actor_role or "system")[:64],
                str(reason_code or "")[:64] or None,
                _json_text(details or {}),
                created_at,
            ),
        )
        return int(cursor.lastrowid)


class DutyCoverageCandidatePreviewService:
    """Read-only, tenant-bound Phase 2 candidate eligibility preview."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        tenant_id: int,
        *,
        identity_secret: str,
    ):
        self.repository = DutyCoverageRepository(conn, tenant_id)
        self.conn = conn
        self.tenant_id = self.repository.tenant_id
        self.identity_secret = str(identity_secret or "").encode("utf-8")
        if not self.identity_secret:
            raise DutyCoverageError(
                "coverage_preview_configuration_invalid",
                "Secret identity preview Duty Coverage belum tersedia.",
                500,
            )

    def preview(
        self,
        case_key: str,
        *,
        query: object = None,
        page: int = 1,
        page_size: int = 25,
    ) -> dict:
        normalized_query = " ".join(str(query or "").split()).strip()[:100]
        bounded_page = max(int(page or 1), 1)
        bounded_page_size = min(max(int(page_size or 25), 1), 100)
        case, origin, target_shift = self._validated_origin(case_key)
        candidates, total = self._candidate_page(
            case,
            query=normalized_query,
            page=bounded_page,
            page_size=bounded_page_size,
        )
        rows = self._evaluate_candidates(case, target_shift, candidates)
        checksum = _stable_digest(
            {
                "case_key": case["case_key"],
                "case_revision": int(case["revision"]),
                "origin_updated_at": origin.get("updated_at"),
                "query": normalized_query.lower(),
                "page": bounded_page,
                "page_size": bounded_page_size,
                "total": total,
                "candidate_tokens": [row["freshness_token"] for row in rows],
            }
        )
        return {
            "case_key": case["case_key"],
            "case_revision": int(case["revision"]),
            "target": {
                "duty_date": case["duty_date"],
                "site_id": int(case["site_id"]),
                "shift": {
                    "code": target_shift.get("code"),
                    "name": target_shift.get("name"),
                    "start_time": target_shift.get("start_time"),
                    "end_time": target_shift.get("end_time"),
                    "is_overnight": bool(target_shift.get("is_overnight")),
                },
                "work_mode": target_shift["work_mode"],
            },
            "candidates": rows,
            "pagination": {
                "page": bounded_page,
                "page_size": bounded_page_size,
                "total": total,
                "has_next": bounded_page * bounded_page_size < total,
            },
            "evaluated_rules": [
                "active_dated_assignment",
                "same_tenant_site",
                "active_target_shift",
                "explicit_work_mode",
                "leave_conflict",
                "same_day_roster",
                "overnight_interval_overlap",
                "attendance_evidence",
                "active_coverage_conflict",
            ],
            "not_evaluated_rules": list(_CANDIDATE_NOT_EVALUATED_RULES),
            "preview_checksum": f"dc_preview_{checksum}",
            "read_only": True,
        }

    def _validated_origin(self, case_key: str) -> tuple[dict, dict, dict]:
        case = self.repository.get_case(case_key)
        if str(case.get("status") or "") not in _CANDIDATE_PREVIEW_STATUSES:
            raise DutyCoverageError(
                "coverage_candidate_preview_unavailable",
                "Candidate preview hanya tersedia sebelum roster pengganti diterapkan.",
                409,
            )
        origin = self.repository.resolve_original_roster(int(case["original_roster_id"]))
        material_fields = (
            "employee_id",
            "employee_user_id",
            "site_id",
            "shift_id",
            "roster_date",
            "status",
            "work_mode_policy_id",
            "work_mode_policy_version_id",
            "work_mode",
        )
        original_snapshot = _parse_json_object(case.get("original_roster_snapshot_json"))
        if any(
            str(origin.get(field) or "") != str(original_snapshot.get(field) or "")
            for field in material_fields
        ):
            raise DutyCoverageError(
                "coverage_origin_changed",
                "Roster asal berubah setelah kasus dibuat. Buat ulang kasus dari roster terbaru.",
                409,
            )
        if (
            int(origin.get("tenant_id") or 0) != self.tenant_id
            or int(origin.get("site_id") or 0) != int(case["site_id"])
            or str(origin.get("roster_date") or "") != str(case["duty_date"])
        ):
            raise DutyCoverageError(
                "coverage_scope_mismatch",
                "Konteks roster asal tidak cocok dengan tenant, site, atau tanggal kasus.",
                403,
            )
        work_mode_snapshot = _parse_json_object(case.get("work_mode_snapshot_json"))
        policy_id = int(work_mode_snapshot.get("work_mode_policy_id") or 0)
        version_id = int(work_mode_snapshot.get("work_mode_policy_version_id") or 0)
        work_mode = str(work_mode_snapshot.get("work_mode") or "").strip().upper()
        target_shift = self.conn.execute(
            """
            SELECT sh.id, sh.tenant_id, sh.code, sh.name, sh.start_time, sh.end_time,
                   sh.is_active, sh.is_overnight, sh.is_off_day, sh.updated_at,
                   p.id AS policy_id, p.tenant_id AS policy_tenant_id,
                   p.is_active AS policy_is_active,
                   v.id AS version_id, v.tenant_id AS version_tenant_id,
                   v.is_active AS version_is_active, v.status AS version_status,
                   v.key AS version_key, v.version AS policy_version,
                   v.name AS version_name, v.description AS version_description,
                   v.requires_site_geofence, v.allows_mobile_gps,
                   v.requires_selfie, v.requires_task_context,
                   v.requires_client_context, v.requires_approval,
                   v.effective_from, v.effective_to
            FROM shifts sh
            LEFT JOIN work_mode_policies p ON p.id = ?
            LEFT JOIN work_mode_policy_versions v
              ON v.id = ? AND v.policy_id = p.id
            WHERE sh.id = ?
              AND sh.is_active = 1
              AND (sh.tenant_id = ? OR sh.tenant_id IS NULL)
            LIMIT 1
            """,
            (policy_id, version_id, int(case["shift_id"]), self.tenant_id),
        ).fetchone()
        target = _row_dict(target_shift)
        duty_date = str(case["duty_date"])
        if (
            not target
            or int(target.get("is_off_day") or 0) == 1
            or work_mode not in {"ONSITE", "CLIENT_VISIT", "REMOTE"}
            or int(target.get("policy_id") or 0) != policy_id
            or int(target.get("version_id") or 0) != version_id
            or int(target.get("policy_is_active") or 0) != 1
            or int(target.get("version_is_active") or 0) != 1
            or str(target.get("version_status") or "").lower() != "active"
            or str(target.get("version_key") or "").strip().upper() != work_mode
            or int(target.get("policy_tenant_id") or 0) not in {0, self.tenant_id}
            or int(target.get("version_tenant_id") or 0) not in {0, self.tenant_id}
            or str(target.get("effective_from") or "") > duty_date
            or (
                target.get("effective_to")
                and str(target.get("effective_to")) < duty_date
            )
        ):
            raise DutyCoverageError(
                "coverage_work_plan_unresolved",
                "Shift aktif dan snapshot Work Mode target belum dapat divalidasi.",
                409,
            )
        shift_snapshot = _parse_json_object(case.get("shift_snapshot_json"))
        for field in ("start_time", "end_time", "is_overnight", "is_off_day"):
            if str(target.get(field) or "") != str(shift_snapshot.get(field) or ""):
                raise DutyCoverageError(
                    "coverage_origin_changed",
                    "Konfigurasi Shift target berubah setelah kasus dibuat.",
                    409,
                )
        target_interval = _duty_interval(
            duty_date,
            target.get("start_time"),
            target.get("end_time"),
            target.get("is_overnight"),
        )
        if not target_interval:
            raise DutyCoverageError(
                "coverage_shift_interval_invalid",
                "Interval waktu Shift target tidak valid.",
                409,
            )
        target["work_mode"] = work_mode
        target["interval"] = target_interval
        return case, origin, target

    def _candidate_page(
        self,
        case: dict,
        *,
        query: str,
        page: int,
        page_size: int,
    ) -> tuple[list[dict], int]:
        escaped_query = (
            query.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )
        pattern = f"%{escaped_query}%"
        offset = (page - 1) * page_size
        rows = self.conn.execute(
            """
            WITH scoped AS (
                SELECT a.id AS assignment_id, a.employee_id, a.employee_user_id,
                       a.client_id, a.site_id, a.job_title, a.start_date, a.end_date,
                       a.updated_at AS assignment_updated_at,
                       e.nik, e.employee_number, e.name, e.email,
                       e.updated_at AS employee_updated_at,
                       u.updated_at AS user_updated_at,
                       s.name AS site_name,
                       COUNT(*) OVER (PARTITION BY a.employee_id) AS assignment_count,
                       ROW_NUMBER() OVER (
                           PARTITION BY a.employee_id ORDER BY a.id
                       ) AS assignment_rank
                FROM assignments a
                JOIN employees e
                  ON e.id = a.employee_id AND e.tenant_id = a.tenant_id
                JOIN users u
                  ON u.id = a.employee_user_id AND u.tenant_id = a.tenant_id
                JOIN sites s
                  ON s.id = a.site_id AND s.tenant_id = a.tenant_id
                WHERE a.tenant_id = ?
                  AND a.site_id = ?
                  AND UPPER(a.status) = 'ACTIVE'
                  AND a.archived_at IS NULL
                  AND a.start_date <= ?
                  AND (a.end_date IS NULL OR a.end_date >= ?)
                  AND e.is_active = 1 AND e.deleted_at IS NULL
                  AND u.is_active = 1 AND s.is_active = 1
                  AND a.employee_id <> ?
                  AND (
                      lower(COALESCE(e.name, '')) LIKE ? ESCAPE '\\'
                      OR lower(COALESCE(e.email, '')) LIKE ? ESCAPE '\\'
                      OR lower(COALESCE(e.nik, '')) LIKE ? ESCAPE '\\'
                      OR lower(COALESCE(e.employee_number, '')) LIKE ? ESCAPE '\\'
                  )
            ), selected AS (
                SELECT *, COUNT(*) OVER () AS total_count
                FROM scoped WHERE assignment_rank = 1
            )
            SELECT * FROM selected
            ORDER BY lower(name), employee_id
            LIMIT ? OFFSET ?
            """,
            (
                self.tenant_id,
                int(case["site_id"]),
                str(case["duty_date"]),
                str(case["duty_date"]),
                int(case["absent_employee_id"]),
                pattern,
                pattern,
                pattern,
                pattern,
                page_size,
                offset,
            ),
        ).fetchall()
        candidates = [dict(row) for row in rows]
        total = int(candidates[0].get("total_count") or 0) if candidates else 0
        if not candidates and offset:
            total_row = self.conn.execute(
                """
                SELECT COUNT(DISTINCT a.employee_id)
                FROM assignments a
                JOIN employees e ON e.id = a.employee_id AND e.tenant_id = a.tenant_id
                JOIN users u ON u.id = a.employee_user_id AND u.tenant_id = a.tenant_id
                JOIN sites s ON s.id = a.site_id AND s.tenant_id = a.tenant_id
                WHERE a.tenant_id = ? AND a.site_id = ?
                  AND UPPER(a.status) = 'ACTIVE' AND a.archived_at IS NULL
                  AND a.start_date <= ? AND (a.end_date IS NULL OR a.end_date >= ?)
                  AND e.is_active = 1 AND e.deleted_at IS NULL
                  AND u.is_active = 1 AND s.is_active = 1 AND a.employee_id <> ?
                  AND (lower(COALESCE(e.name, '')) LIKE ? ESCAPE '\\'
                    OR lower(COALESCE(e.email, '')) LIKE ? ESCAPE '\\'
                    OR lower(COALESCE(e.nik, '')) LIKE ? ESCAPE '\\'
                    OR lower(COALESCE(e.employee_number, '')) LIKE ? ESCAPE '\\')
                """,
                (
                    self.tenant_id,
                    int(case["site_id"]),
                    str(case["duty_date"]),
                    str(case["duty_date"]),
                    int(case["absent_employee_id"]),
                    pattern,
                    pattern,
                    pattern,
                    pattern,
                ),
            ).fetchone()
            total = int(total_row[0] or 0)
        return candidates, total

    def _evaluate_candidates(
        self,
        case: dict,
        target_shift: dict,
        candidates: list[dict],
    ) -> list[dict]:
        if not candidates:
            return []
        employee_ids = [int(row["employee_id"]) for row in candidates]
        user_ids = [int(row["employee_user_id"]) for row in candidates]
        employee_placeholders = ",".join("?" for _ in employee_ids)
        user_placeholders = ",".join("?" for _ in user_ids)
        duty_date = str(case["duty_date"])
        day = date.fromisoformat(duty_date)
        date_from = (day - timedelta(days=1)).isoformat()
        date_to = (day + timedelta(days=1)).isoformat()

        leave_rows = self.conn.execute(
            f"""
            SELECT id, employee_id, status, leave_type, date_from, date_to,
                   site_id, site_id_snapshot, updated_at
            FROM leave_requests
            WHERE employee_id IN ({employee_placeholders})
              AND deleted_at IS NULL AND date_from <= ? AND date_to >= ?
            ORDER BY employee_id, id
            """,
            (*employee_ids, duty_date, duty_date),
        ).fetchall()
        roster_rows = self.conn.execute(
            f"""
            SELECT r.id, r.employee_id, r.employee_user_id, r.assignment_id,
                   r.roster_date, r.status, r.site_id, r.shift_id, r.locked_at,
                   r.updated_at, sh.code AS shift_code, sh.name AS shift_name,
                   sh.start_time, sh.end_time, sh.is_overnight, sh.is_off_day,
                   sh.is_active AS shift_is_active,
                   sh.tenant_id AS shift_tenant_id
            FROM employee_rosters r
            LEFT JOIN shifts sh ON sh.id = r.shift_id
            WHERE r.tenant_id = ? AND r.employee_id IN ({employee_placeholders})
              AND r.roster_date BETWEEN ? AND ?
            ORDER BY r.employee_id, r.roster_date, r.id
            """,
            (self.tenant_id, *employee_ids, date_from, date_to),
        ).fetchall()
        attendance_rows = self.conn.execute(
            f"""
            SELECT id, employee_id, employee_user_id, event_type, event_status,
                   work_date, created_at
            FROM attendance_events
            WHERE tenant_id = ? AND work_date = ?
              AND (employee_id IN ({employee_placeholders})
                   OR employee_user_id IN ({user_placeholders}))
            ORDER BY employee_id, employee_user_id, id
            """,
            (self.tenant_id, duty_date, *employee_ids, *user_ids),
        ).fetchall()
        calculation_rows = self.conn.execute(
            f"""
            SELECT id, employee_id, employee_user_id, work_date, status,
                   lifecycle_status, is_active, created_at
            FROM attendance_calculations
            WHERE tenant_id = ? AND work_date = ? AND is_active = 1
              AND (employee_id IN ({employee_placeholders})
                   OR employee_user_id IN ({user_placeholders}))
            ORDER BY employee_id, employee_user_id, id
            """,
            (self.tenant_id, duty_date, *employee_ids, *user_ids),
        ).fetchall()
        coverage_rows = self.conn.execute(
            f"""
            SELECT id, replacement_employee_id, status, duty_date,
                   shift_snapshot_json, updated_at
            FROM duty_coverage_cases
            WHERE tenant_id = ? AND duty_date BETWEEN ? AND ?
              AND replacement_employee_id IN ({employee_placeholders})
              AND id <> ?
              AND status NOT IN ('CLOSED', 'REJECTED', 'CANCELLED', 'EXPIRED')
            ORDER BY replacement_employee_id, id
            """,
            (self.tenant_id, date_from, date_to, *employee_ids, int(case["id"])),
        ).fetchall()

        leaves = self._group_rows(leave_rows, "employee_id")
        rosters = self._group_rows(roster_rows, "employee_id")
        attendance = self._group_identity_rows(attendance_rows, candidates)
        calculations = self._group_identity_rows(calculation_rows, candidates)
        coverage = self._group_rows(coverage_rows, "replacement_employee_id")
        return [
            self._candidate_result(
                case,
                target_shift,
                candidate,
                leaves.get(int(candidate["employee_id"]), []),
                rosters.get(int(candidate["employee_id"]), []),
                attendance.get(int(candidate["employee_id"]), []),
                calculations.get(int(candidate["employee_id"]), []),
                coverage.get(int(candidate["employee_id"]), []),
            )
            for candidate in candidates
        ]

    def resolve_candidate(
        self,
        case_key: str,
        *,
        candidate_key: object,
        freshness_token: object,
    ) -> tuple[dict, dict, dict]:
        """Resolve an opaque preview identity and revalidate it server-side."""
        normalized_key = str(candidate_key or "").strip()
        normalized_freshness = str(freshness_token or "").strip()
        if not normalized_key or not normalized_freshness:
            raise DutyCoverageError(
                "coverage_candidate_selection_invalid",
                "Candidate key dan freshness token wajib dikirim dari preview terbaru.",
                422,
            )
        case, _origin, target_shift = self._validated_origin(case_key)
        candidate = self._find_candidate(case, normalized_key)
        if not candidate:
            raise DutyCoverageError(
                "coverage_candidate_not_found",
                "Kandidat tidak lagi tersedia dalam scope tenant, site, dan tanggal duty.",
                404,
            )
        result = self._evaluate_candidates(case, target_shift, [candidate])[0]
        if not hmac.compare_digest(str(result["freshness_token"]), normalized_freshness):
            raise DutyCoverageError(
                "coverage_candidate_stale",
                "Data kandidat berubah sejak preview. Muat ulang daftar kandidat.",
                409,
            )
        if not bool(result["eligible_by_evaluated_rules"]):
            blocker = result["blockers"][0]
            raise DutyCoverageError(
                str(blocker["code"]),
                f"{blocker['message']} {blocker['action']}",
                409,
            )
        return case, candidate, result

    def resolve_selected_candidate(self, case_key: str) -> tuple[dict, dict, dict]:
        """Revalidate the currently persisted replacement identity."""
        case, _origin, target_shift = self._validated_origin(case_key)
        selected_identity = (
            int(case.get("replacement_employee_id") or 0),
            int(case.get("replacement_employee_user_id") or 0),
            int(case.get("replacement_assignment_id") or 0),
        )
        if not all(selected_identity):
            raise DutyCoverageError(
                "coverage_candidate_required",
                "Pilih kandidat pengganti sebelum melanjutkan koordinasi.",
                409,
            )
        candidate = self._find_candidate(case, selected_identity=selected_identity)
        if not candidate:
            raise DutyCoverageError(
                "coverage_candidate_assignment_invalid",
                "Assignment kandidat terpilih tidak lagi aktif untuk site dan tanggal duty.",
                409,
            )
        result = self._evaluate_candidates(case, target_shift, [candidate])[0]
        if not bool(result["eligible_by_evaluated_rules"]):
            blocker = result["blockers"][0]
            raise DutyCoverageError(
                str(blocker["code"]),
                f"{blocker['message']} {blocker['action']}",
                409,
            )
        return case, candidate, result

    def _find_candidate(
        self,
        case: dict,
        candidate_key: str | None = None,
        *,
        selected_identity: tuple[int, int, int] | None = None,
    ) -> dict | None:
        page = 1
        while True:
            candidates, total = self._candidate_page(
                case,
                query="",
                page=page,
                page_size=100,
            )
            for candidate in candidates:
                if candidate_key and hmac.compare_digest(
                    self._candidate_key(case, candidate), candidate_key
                ):
                    return candidate
                if selected_identity and (
                    int(candidate["employee_id"]),
                    int(candidate["employee_user_id"]),
                    int(candidate["assignment_id"]),
                ) == selected_identity:
                    return candidate
            if page * 100 >= total or not candidates:
                return None
            page += 1

    @staticmethod
    def _group_rows(rows: Iterable[sqlite3.Row], key: str) -> dict[int, list[dict]]:
        grouped: dict[int, list[dict]] = {}
        for raw in rows:
            row = dict(raw)
            grouped.setdefault(int(row.get(key) or 0), []).append(row)
        return grouped

    @staticmethod
    def _group_identity_rows(
        rows: Iterable[sqlite3.Row], candidates: list[dict]
    ) -> dict[int, list[dict]]:
        by_user = {
            int(candidate["employee_user_id"]): int(candidate["employee_id"])
            for candidate in candidates
        }
        grouped: dict[int, list[dict]] = {}
        for raw in rows:
            row = dict(raw)
            employee_id = int(row.get("employee_id") or 0)
            if not employee_id:
                employee_id = by_user.get(int(row.get("employee_user_id") or 0), 0)
            if employee_id:
                grouped.setdefault(employee_id, []).append(row)
        return grouped

    def _candidate_result(
        self,
        case: dict,
        target_shift: dict,
        candidate: dict,
        leaves: list[dict],
        rosters: list[dict],
        attendance: list[dict],
        calculations: list[dict],
        coverage: list[dict],
    ) -> dict:
        blockers: list[dict] = []
        warnings: list[dict] = []
        duty_date = str(case["duty_date"])
        same_day_roster = next(
            (row for row in rosters if str(row.get("roster_date")) == duty_date), None
        )
        roster_state = "none"
        invalid_roster_context = any(
            str(row.get("status") or "").lower() == "scheduled"
            and (
                not row.get("shift_id")
                or int(row.get("shift_is_active") or 0) != 1
                or int(row.get("shift_tenant_id") or 0) not in {0, self.tenant_id}
            )
            for row in rosters
        )
        if invalid_roster_context:
            blockers.append(
                self._issue(
                    "coverage_candidate_roster_context_invalid",
                    "Roster kandidat merujuk Shift yang tidak aktif atau di luar scope tenant.",
                    "Perbaiki konteks roster melalui owner Roster sebelum memilih kandidat.",
                )
            )
        if int(candidate.get("assignment_count") or 0) > 1:
            blockers.append(
                self._issue(
                    "coverage_candidate_assignment_ambiguous",
                    "Kandidat memiliki lebih dari satu Assignment aktif untuk site dan tanggal ini.",
                    "Rapikan Assignment kandidat sebelum dipilih.",
                )
            )
        for leave in leaves:
            leave_status = str(leave.get("status") or "").lower()
            if leave_status == "approved":
                blockers.append(
                    self._issue(
                        "coverage_candidate_approved_leave",
                        "Kandidat memiliki Leave approved pada tanggal duty.",
                        "Pilih kandidat lain atau selesaikan Leave melalui modul Leave.",
                    )
                )
                break
            if leave_status == "pending":
                warnings.append(
                    self._issue(
                        "coverage_candidate_pending_leave",
                        "Kandidat memiliki Leave pending pada tanggal duty.",
                        "Tinjau permohonan Leave sebelum kandidat dikonfirmasi.",
                    )
                )
                break
        if same_day_roster:
            roster_status = str(same_day_roster.get("status") or "").lower()
            if (
                roster_status == "scheduled"
                and int(same_day_roster.get("is_off_day") or 0) == 1
                and not invalid_roster_context
            ):
                roster_state = "off_day"
                warnings.append(
                    self._issue(
                        "coverage_candidate_off_day_override_required",
                        "Kandidat memiliki roster off-day yang dapat dipakai hanya melalui apply khusus.",
                        "Konfirmasi kesediaan dan gunakan workflow Duty Coverage saat apply.",
                    )
                )
            elif roster_status == "scheduled":
                roster_state = "scheduled"
                blockers.append(
                    self._issue(
                        "coverage_candidate_scheduled_roster_conflict",
                        "Kandidat sudah memiliki roster scheduled pada tanggal duty.",
                        "Pilih kandidat dengan roster kosong atau off-day.",
                    )
                )
            else:
                roster_state = "blocked"
                blockers.append(
                    self._issue(
                        "coverage_candidate_roster_state_conflict",
                        "Kandidat memiliki roster dengan state yang tidak dapat diganti pada V1.",
                        "Tinjau roster kandidat atau pilih kandidat lain.",
                    )
                )
        target_start, target_end = target_shift["interval"]
        for roster in rosters:
            if str(roster.get("roster_date")) == duty_date:
                continue
            if str(roster.get("status") or "").lower() != "scheduled":
                continue
            if int(roster.get("is_off_day") or 0) == 1:
                continue
            interval = _duty_interval(
                roster.get("roster_date"),
                roster.get("start_time"),
                roster.get("end_time"),
                roster.get("is_overnight"),
            )
            if interval and interval[0] < target_end and target_start < interval[1]:
                blockers.append(
                    self._issue(
                        "coverage_candidate_overnight_overlap",
                        "Roster kandidat pada hari berdekatan bertumpang tindih dengan Shift target.",
                        "Pilih kandidat lain atau koreksi roster melalui owner Roster.",
                    )
                )
                break
        if attendance or calculations:
            blockers.append(
                self._issue(
                    "coverage_candidate_attendance_conflict",
                    "Kandidat sudah memiliki Attendance evidence pada tanggal duty.",
                    "Gunakan Attendance Correction bila evidence salah; jangan ubah melalui Duty Coverage.",
                )
            )
        for active_case in coverage:
            other_date = str(active_case.get("duty_date") or "")
            conflict = other_date == duty_date
            if not conflict:
                other_shift = _parse_json_object(active_case.get("shift_snapshot_json"))
                other_interval = _duty_interval(
                    other_date,
                    other_shift.get("start_time"),
                    other_shift.get("end_time"),
                    other_shift.get("is_overnight"),
                )
                conflict = bool(
                    other_interval
                    and other_interval[0] < target_end
                    and target_start < other_interval[1]
                )
            if conflict:
                blockers.append(
                    self._issue(
                        "coverage_candidate_active_case_conflict",
                        "Kandidat sedang dipakai oleh kasus Duty Coverage aktif yang waktunya konflik.",
                        "Selesaikan kasus aktif tersebut atau pilih kandidat lain.",
                    )
                )
                break
        candidate_key = self._candidate_key(case, candidate)
        not_evaluated = [
            {
                "code": rule,
                "status": "not_evaluated",
                "message": "Belum dievaluasi karena policy canonical belum tersedia.",
            }
            for rule in _CANDIDATE_NOT_EVALUATED_RULES
        ]
        token_payload = {
            "case": {
                "key": case["case_key"],
                "site_id": case["site_id"],
                "shift_id": case["shift_id"],
                "duty_date": case["duty_date"],
                "origin_snapshot": _stable_digest(
                    _parse_json_object(case.get("original_roster_snapshot_json"))
                ),
            },
            "candidate": {
                key: candidate.get(key)
                for key in (
                    "assignment_id",
                    "employee_id",
                    "employee_user_id",
                    "site_id",
                    "client_id",
                    "start_date",
                    "end_date",
                    "assignment_updated_at",
                    "employee_updated_at",
                    "user_updated_at",
                )
            },
            "leave": leaves,
            "rosters": rosters,
            "attendance": attendance,
            "calculations": calculations,
            "coverage": coverage,
            "blocker_codes": [item["code"] for item in blockers],
            "warning_codes": [item["code"] for item in warnings],
            "not_evaluated": list(_CANDIDATE_NOT_EVALUATED_RULES),
        }
        freshness_token = f"dc_fresh_{_stable_digest(token_payload)}"
        eligible = not blockers
        if eligible and roster_state == "off_day":
            action = "Konfirmasi kesediaan; kandidat memerlukan off-day override saat apply."
        elif eligible:
            action = "Konfirmasi kesediaan kandidat sebelum melanjutkan workflow."
        else:
            action = blockers[0]["action"]
        return {
            "candidate_key": candidate_key,
            "display": {
                "name": candidate.get("name"),
                "nip": candidate.get("employee_number") or candidate.get("nik"),
                "email": candidate.get("email"),
            },
            "assignment": {
                "assignment_key": self._assignment_key(case, candidate),
                "site_id": int(candidate["site_id"]),
                "site_name": candidate.get("site_name"),
                "job_title": candidate.get("job_title"),
                "effective_from": candidate.get("start_date"),
                "effective_to": candidate.get("end_date"),
            },
            "current_day_roster_state": roster_state,
            "eligible_by_evaluated_rules": eligible,
            "blockers": blockers,
            "warnings": warnings,
            "not_evaluated": not_evaluated,
            "action": action,
            "freshness_token": freshness_token,
        }

    @staticmethod
    def _issue(code: str, message: str, action: str) -> dict:
        return {"code": code, "message": message, "action": action}

    def _candidate_key(self, case: dict, candidate: dict) -> str:
        raw = "|".join(
            str(value)
            for value in (
                self.tenant_id,
                case["case_key"],
                candidate["employee_id"],
                candidate["employee_user_id"],
                candidate["assignment_id"],
            )
        ).encode("utf-8")
        return f"dc_candidate_{hmac.new(self.identity_secret, raw, hashlib.sha256).hexdigest()}"

    def _assignment_key(self, case: dict, candidate: dict) -> str:
        raw = f"{self.tenant_id}|{case['case_key']}|assignment|{candidate['assignment_id']}".encode(
            "utf-8"
        )
        return f"dc_assignment_{hmac.new(self.identity_secret, raw, hashlib.sha256).hexdigest()}"


class DutyCoveragePlannedService:
    """Phase 3 planned coordination; never writes Roster or Leave owners."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        tenant_id: int,
        *,
        identity_secret: str,
    ):
        self.repository = DutyCoverageRepository(conn, tenant_id)
        self.preview_service = DutyCoverageCandidatePreviewService(
            conn,
            tenant_id,
            identity_secret=identity_secret,
        )
        self.conn = conn
        self.tenant_id = self.repository.tenant_id

    def create_from_leave(
        self,
        payload: dict,
        *,
        actor_user_id: int,
        actor_role: str,
        allowed_site_ids: Iterable[int] | None = None,
    ) -> dict:
        request_key = self._request_key(payload.get("request_key"))
        leave_id = int(payload.get("leave_request_id") or 0)
        leave = self._resolve_leave(leave_id)
        leave_status = str(leave.get("status") or "").lower()
        if leave_status not in {"pending", "approved"}:
            raise DutyCoverageError(
                "coverage_leave_not_active",
                "CTA Duty Coverage hanya tersedia untuk Leave pending atau approved.",
                409,
            )
        date_from = str(leave.get("date_from") or "")
        date_to = str(leave.get("date_to") or "")
        duty_date = str(payload.get("duty_date") or "").strip()
        if not duty_date and date_from == date_to:
            duty_date = date_from
        try:
            date.fromisoformat(duty_date)
        except ValueError as exc:
            raise DutyCoverageError(
                "coverage_duty_date_required",
                "Pilih tanggal duty yang berada di dalam rentang Leave.",
                422,
            ) from exc
        if duty_date < date_from or duty_date > date_to:
            raise DutyCoverageError(
                "coverage_leave_scope_mismatch",
                "Tanggal duty tidak berada di dalam rentang Leave.",
                422,
            )
        site_id = int(leave.get("site_id_snapshot") or leave.get("site_id") or 0)
        if not site_id:
            raise DutyCoverageError(
                "coverage_leave_scope_mismatch",
                "Leave belum memiliki snapshot site yang diperlukan untuk Duty Coverage.",
                422,
            )
        if allowed_site_ids is not None and site_id not in {
            int(value) for value in allowed_site_ids
        }:
            raise DutyCoverageError(
                "coverage_case_not_found",
                "Leave tidak ditemukan dalam scope site actor.",
                404,
            )
        roster = self.conn.execute(
            """
            SELECT id FROM employee_rosters
            WHERE tenant_id = ? AND employee_id = ? AND site_id = ?
              AND roster_date = ? AND status = 'scheduled'
            ORDER BY id LIMIT 2
            """,
            (self.tenant_id, int(leave["employee_id"]), site_id, duty_date),
        ).fetchall()
        if len(roster) != 1:
            raise DutyCoverageError(
                "coverage_original_roster_not_found",
                "Tidak ditemukan tepat satu roster scheduled yang cocok dengan Leave.",
                404,
            )
        origin = self.repository.resolve_original_roster(int(roster[0]["id"]))
        checksum = _stable_digest(
            {
                "leave_request_id": leave_id,
                "duty_date": duty_date,
                "original_roster_id": origin["id"],
            }
        )
        existing = self.conn.execute(
            """
            SELECT * FROM duty_coverage_cases
            WHERE tenant_id = ? AND original_roster_id = ?
              AND status NOT IN ('CLOSED', 'REJECTED', 'CANCELLED', 'EXPIRED')
            LIMIT 1
            """,
            (self.tenant_id, int(origin["id"])),
        ).fetchone()
        if existing:
            replay = self._event_replay(int(existing["id"]), request_key, checksum)
            if replay:
                return self.coordination_detail(str(existing["case_key"]), replayed=True)
            raise DutyCoverageError(
                "coverage_case_active_exists",
                "Kasus aktif untuk roster asal ini sudah tersedia.",
                409,
            )
        case = self.repository.create_case(
            {
                "original_roster_id": int(origin["id"]),
                "leave_request_id": leave_id,
                "mode": "planned",
                "reason_code": str(payload.get("reason_code") or "approved_leave"),
                "reason_note": payload.get("reason_note") or "Dibuat dari CTA Leave.",
            },
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            origin=origin,
        )
        self.repository._append_event(
            case_id=int(case["id"]),
            event_type="CASE_CREATED_FROM_LEAVE",
            from_status="DRAFT",
            to_status="DRAFT",
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            reason_code="approved_leave",
            details={
                "request_key": request_key,
                "payload_checksum": checksum,
                "leave_request_id": leave_id,
                "duty_date": duty_date,
                "notification_intent": {
                    "event": "coverage_case_created",
                    "audience": ["coordinator"],
                },
            },
            created_at=_now_ts(),
        )
        return self.coordination_detail(case["case_key"])

    def select_candidate(
        self,
        case_key: str,
        payload: dict,
        *,
        actor_user_id: int,
        actor_role: str,
    ) -> dict:
        request_key = self._request_key(payload.get("request_key"))
        checksum = _stable_digest(
            {
                "candidate_key": str(payload.get("candidate_key") or ""),
                "freshness_token": str(payload.get("freshness_token") or ""),
            }
        )
        current = self._planned_case(case_key)
        replay = self._event_replay(int(current["id"]), request_key, checksum)
        if replay:
            return self.coordination_detail(case_key, replayed=True)
        self._require_revision(current, payload.get("expected_revision"))
        if str(current["status"]) not in _CANDIDATE_PREVIEW_STATUSES:
            raise DutyCoverageError(
                "coverage_invalid_transition",
                "Kandidat tidak dapat diubah setelah roster diterapkan atau kasus ditutup.",
                409,
            )
        if current.get("apply_claim_token"):
            raise DutyCoverageError(
                "coverage_apply_in_progress",
                "Kandidat tidak dapat diubah karena apply claim sudah aktif.",
                409,
            )
        _case, candidate, result = self.preview_service.resolve_candidate(
            case_key,
            candidate_key=payload.get("candidate_key"),
            freshness_token=payload.get("freshness_token"),
        )
        replacement_identity = (
            int(candidate["employee_id"]),
            int(candidate["employee_user_id"]),
            int(candidate["assignment_id"]),
        )
        previous_identity = (
            int(current.get("replacement_employee_id") or 0),
            int(current.get("replacement_employee_user_id") or 0),
            int(current.get("replacement_assignment_id") or 0),
        )
        if replacement_identity == previous_identity:
            return self.coordination_detail(case_key)
        now = _now_ts()
        target_status = "DRAFT"
        cursor = self.conn.execute(
            """
            UPDATE duty_coverage_cases
            SET replacement_employee_id = ?, replacement_employee_user_id = ?,
                replacement_assignment_id = ?, status = ?,
                confirmation_method = NULL, confirmed_by_user_id = NULL,
                confirmed_at = NULL, approved_by_user_id = NULL, approved_at = NULL,
                apply_claim_token = NULL, apply_claimed_by_user_id = NULL,
                apply_claimed_at = NULL, revision = revision + 1,
                updated_by_user_id = ?, updated_at = ?
            WHERE tenant_id = ? AND id = ? AND revision = ?
            """,
            (
                *replacement_identity,
                target_status,
                int(actor_user_id),
                now,
                self.tenant_id,
                int(current["id"]),
                int(current["revision"]),
            ),
        )
        if cursor.rowcount != 1:
            raise DutyCoverageError(
                "coverage_stale_revision",
                "Kasus berubah bersamaan dengan pemilihan kandidat.",
                409,
            )
        event_type = "CANDIDATE_REPLACED" if any(previous_identity) else "CANDIDATE_SELECTED"
        self.repository._append_event(
            case_id=int(current["id"]),
            event_type=event_type,
            from_status=str(current["status"]),
            to_status=target_status,
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            reason_code=None,
            details={
                "request_key": request_key,
                "payload_checksum": checksum,
                "previous": {
                    "employee_id": previous_identity[0] or None,
                    "assignment_id": previous_identity[2] or None,
                },
                "selected": {
                    "employee_id": replacement_identity[0],
                    "assignment_id": replacement_identity[2],
                    "freshness_token": result["freshness_token"],
                    "warning_codes": [item["code"] for item in result["warnings"]],
                },
                "confirmation_cleared": True,
                "approval_cleared": True,
                "notification_intent": {
                    "event": "coverage_candidate_selected",
                    "audience": ["replacement_employee", "coordinator"],
                },
            },
            created_at=now,
        )
        return self.coordination_detail(case_key)

    def record_confirmation(
        self,
        case_key: str,
        payload: dict,
        *,
        actor_user_id: int,
        actor_role: str,
    ) -> dict:
        request_key = self._request_key(payload.get("request_key"))
        method = str(payload.get("confirmation_method") or "").strip().lower()
        if method not in _COORDINATOR_CONFIRMATION_METHODS:
            raise DutyCoverageError(
                "coverage_confirmation_method_invalid",
                "Metode consent harus in_person, phone, atau chat.",
                422,
            )
        note = _redacted_confirmation_note(payload.get("confirmation_note"))
        if not note:
            raise DutyCoverageError(
                "coverage_confirmation_required",
                "Catatan consent singkat wajib diisi.",
                422,
            )
        checksum = _stable_digest({"method": method, "note": note})
        current = self._planned_case(case_key)
        replay = self._event_replay(int(current["id"]), request_key, checksum)
        if replay:
            return self.coordination_detail(case_key, replayed=True)
        self._require_revision(current, payload.get("expected_revision"))
        if str(current["status"]) != "DRAFT":
            raise DutyCoverageError(
                "coverage_invalid_transition",
                "Consent hanya dapat dicatat ketika kasus masih DRAFT.",
                409,
            )
        _case, _candidate, result = self.preview_service.resolve_selected_candidate(case_key)
        now = _now_ts()
        cursor = self.conn.execute(
            """
            UPDATE duty_coverage_cases
            SET confirmation_method = ?, confirmed_by_user_id = ?, confirmed_at = ?,
                revision = revision + 1, updated_by_user_id = ?, updated_at = ?
            WHERE tenant_id = ? AND id = ? AND revision = ? AND status = 'DRAFT'
            """,
            (
                method,
                int(actor_user_id),
                now,
                int(actor_user_id),
                now,
                self.tenant_id,
                int(current["id"]),
                int(current["revision"]),
            ),
        )
        if cursor.rowcount != 1:
            raise DutyCoverageError(
                "coverage_stale_revision",
                "Kasus berubah bersamaan dengan pencatatan consent.",
                409,
            )
        self.repository._append_event(
            case_id=int(current["id"]),
            event_type="CONFIRMATION_RECORDED",
            from_status="DRAFT",
            to_status="DRAFT",
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            reason_code=None,
            details={
                "request_key": request_key,
                "payload_checksum": checksum,
                "confirmation_method": method,
                "confirmation_note": note,
                "candidate_freshness_token": result["freshness_token"],
                "notification_intent": {
                    "event": "coverage_confirmation_recorded",
                    "audience": ["coordinator"],
                },
            },
            created_at=now,
        )
        return self.coordination_detail(case_key)

    def coordinate(
        self,
        case_key: str,
        payload: dict,
        *,
        actor_user_id: int,
        actor_role: str,
    ) -> dict:
        command = str(payload.get("command") or "").strip().lower()
        contracts = {
            "mark_ready": ("DRAFT", "READY", "CASE_READY"),
            "submit_for_approval": ("READY", "PENDING_APPROVAL", "APPROVAL_REQUESTED"),
        }
        if command not in contracts:
            raise DutyCoverageError(
                "coverage_invalid_transition",
                "Command koordinasi planned tidak valid.",
                422,
            )
        expected_status, target_status, event_type = contracts[command]
        return self._planned_transition(
            case_key,
            payload,
            expected_status=expected_status,
            target_status=target_status,
            event_type=event_type,
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            require_candidate=True,
            require_confirmation=True,
            notification_intent={
                "event": "coverage_submitted" if command == "submit_for_approval" else "coverage_ready",
                "audience": ["planned_approver"] if command == "submit_for_approval" else ["coordinator"],
            },
        )

    def decide(
        self,
        case_key: str,
        payload: dict,
        *,
        actor_user_id: int,
        actor_role: str,
    ) -> dict:
        command = str(payload.get("command") or "").strip().lower()
        if command == "approve":
            return self._planned_transition(
                case_key,
                payload,
                expected_status="PENDING_APPROVAL",
                target_status="APPROVED",
                event_type="APPROVED",
                actor_user_id=actor_user_id,
                actor_role=actor_role,
                require_candidate=True,
                require_confirmation=True,
                set_approval=True,
                notification_intent={
                    "event": "coverage_approved",
                    "audience": ["coordinator", "replacement_employee", "original_employee"],
                },
            )
        if command == "reject":
            note = _redacted_note(payload.get("reason_note"), field="Rejection note")
            if not note:
                raise DutyCoverageError(
                    "coverage_reason_required",
                    "Alasan rejection wajib diisi.",
                    422,
                )
            payload = dict(payload)
            payload["normalized_note"] = note
            return self._planned_transition(
                case_key,
                payload,
                expected_status="PENDING_APPROVAL",
                target_status="REJECTED",
                event_type="REJECTED",
                actor_user_id=actor_user_id,
                actor_role=actor_role,
                notification_intent={
                    "event": "coverage_rejected",
                    "audience": ["coordinator"],
                },
            )
        raise DutyCoverageError(
            "coverage_invalid_transition",
            "Decision planned hanya approve atau reject.",
            422,
        )

    def cancel(
        self,
        case_key: str,
        payload: dict,
        *,
        actor_user_id: int,
        actor_role: str,
    ) -> dict:
        note = _redacted_note(payload.get("reason_note"), field="Cancellation note")
        if not note:
            raise DutyCoverageError(
                "coverage_reason_required",
                "Alasan cancellation wajib diisi.",
                422,
            )
        payload = dict(payload)
        payload["normalized_note"] = note
        current = self._planned_case(case_key)
        if str(current["status"]) not in {"DRAFT", "READY", "PENDING_APPROVAL", "APPROVED"}:
            raise DutyCoverageError(
                "coverage_invalid_transition",
                "Kasus pada state ini tidak dapat dibatalkan.",
                409,
            )
        return self._planned_transition(
            case_key,
            payload,
            expected_status=str(current["status"]),
            target_status="CANCELLED",
            event_type="CANCELLED",
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            notification_intent={
                "event": "coverage_cancelled",
                "audience": ["coordinator", "replacement_employee", "original_employee"],
            },
        )

    def coordination_detail(self, case_key: str, *, replayed: bool = False) -> dict:
        case = self._planned_case(case_key, include_events=True)
        leave = self.leave_readiness(case)
        recovery = (
            DutyCoverageRecoveryService(self.conn, self.tenant_id).preview(case_key)
            if str(case.get("status")) == "APPLIED"
            else None
        )
        candidate_result = None
        candidate_error = None
        if case.get("replacement_employee_id"):
            try:
                _current, _candidate, candidate_result = (
                    self.preview_service.resolve_selected_candidate(case_key)
                )
            except DutyCoverageError as error:
                candidate_error = {
                    "code": error.code,
                    "message": error.message,
                    "action": "Muat ulang kandidat dan pilih pengganti yang masih eligible.",
                }
        confirmation_recorded = bool(
            case.get("confirmation_method")
            and case.get("confirmed_by_user_id")
            and case.get("confirmed_at")
        )
        return {
            "case": case,
            "leave": leave,
            "candidate": candidate_result,
            "candidate_error": candidate_error,
            "confirmation": {
                "recorded": confirmation_recorded,
                "method": case.get("confirmation_method"),
                "confirmed_by_user_id": case.get("confirmed_by_user_id"),
                "confirmed_at": case.get("confirmed_at"),
            },
            "requirements": {
                "candidate_selected": bool(case.get("replacement_employee_id")),
                "candidate_eligible_now": bool(
                    candidate_result
                    and candidate_result.get("eligible_by_evaluated_rules")
                ),
                "confirmation_recorded": confirmation_recorded,
                "leave_ready_for_apply": bool(leave["ready_for_apply"]),
                "roster_apply_available": False,
            },
            "recovery": recovery,
            "command_replayed": bool(replayed),
            "reload_safe": True,
        }

    def leave_readiness(self, case: dict) -> dict:
        leave_id = int(case.get("leave_request_id") or 0)
        if not leave_id:
            return {
                "linked": False,
                "status": "missing",
                "ready_for_apply": False,
                "code": "coverage_leave_not_ready",
                "message": "Planned apply memerlukan Leave approved yang sesuai duty.",
            }
        try:
            leave = self._resolve_leave(leave_id)
        except DutyCoverageError:
            return {
                "linked": True,
                "leave_request_id": leave_id,
                "status": "invalid",
                "ready_for_apply": False,
                "code": "coverage_leave_scope_mismatch",
                "message": "Leave tidak lagi valid dalam scope tenant Employee.",
            }
        leave_site_id = int(leave.get("site_id_snapshot") or leave.get("site_id") or 0)
        scope_valid = (
            int(leave.get("employee_id") or 0) == int(case["absent_employee_id"])
            and leave_site_id == int(case["site_id"])
            and str(leave.get("date_from") or "") <= str(case["duty_date"])
            and str(leave.get("date_to") or "") >= str(case["duty_date"])
            and not leave.get("deleted_at")
        )
        status = str(leave.get("status") or "unknown").lower()
        ready = scope_valid and status == "approved"
        messages = {
            "approved": "Leave approved dan siap direvalidasi kembali saat apply.",
            "pending": "Leave masih pending; coverage boleh dikoordinasikan tetapi belum siap apply.",
            "rejected": "Leave rejected; planned coverage belum siap apply.",
            "cancelled": "Leave cancelled; planned coverage belum siap apply.",
            "canceled": "Leave cancelled; planned coverage belum siap apply.",
        }
        return {
            "linked": True,
            "leave_request_id": leave_id,
            "status": status if scope_valid else "invalid",
            "ready_for_apply": ready,
            "code": None if ready else "coverage_leave_not_ready",
            "message": messages.get(status, "Leave belum memenuhi readiness planned apply.")
            if scope_valid
            else "Leave tidak cocok dengan Employee, site, atau tanggal duty.",
        }

    def _planned_transition(
        self,
        case_key: str,
        payload: dict,
        *,
        expected_status: str,
        target_status: str,
        event_type: str,
        actor_user_id: int,
        actor_role: str,
        require_candidate: bool = False,
        require_confirmation: bool = False,
        set_approval: bool = False,
        notification_intent: dict,
    ) -> dict:
        request_key = self._request_key(payload.get("request_key"))
        note = payload.get("normalized_note")
        checksum = _stable_digest(
            {
                "command": event_type,
                "expected_status": expected_status,
                "target_status": target_status,
                "note": note,
            }
        )
        current = self._planned_case(case_key)
        replay = self._event_replay(int(current["id"]), request_key, checksum)
        if replay:
            return self.coordination_detail(case_key, replayed=True)
        self._require_revision(current, payload.get("expected_revision"))
        if str(current["status"]) != expected_status:
            raise DutyCoverageError(
                "coverage_invalid_transition",
                f"Command {event_type} tidak valid dari state {current['status']}.",
                409,
            )
        candidate_result = None
        if require_candidate:
            _case, _candidate, candidate_result = self.preview_service.resolve_selected_candidate(
                case_key
            )
        if require_confirmation and not (
            current.get("confirmation_method")
            and current.get("confirmed_by_user_id")
            and current.get("confirmed_at")
        ):
            raise DutyCoverageError(
                "coverage_confirmation_required",
                "Consent kandidat wajib dicatat sebelum melanjutkan.",
                409,
            )
        leave = self.leave_readiness(current)
        now = _now_ts()
        approval_sql = ", approved_by_user_id = ?, approved_at = ?" if set_approval else ""
        params: list[object] = [target_status, int(actor_user_id), now]
        if set_approval:
            params.extend((int(actor_user_id), now))
        params.extend(
            (
                self.tenant_id,
                int(current["id"]),
                int(current["revision"]),
                expected_status,
            )
        )
        cursor = self.conn.execute(
            f"""
            UPDATE duty_coverage_cases
            SET status = ?, revision = revision + 1,
                updated_by_user_id = ?, updated_at = ?{approval_sql}
            WHERE tenant_id = ? AND id = ? AND revision = ? AND status = ?
            """,
            tuple(params),
        )
        if cursor.rowcount != 1:
            raise DutyCoverageError(
                "coverage_stale_revision",
                "Kasus berubah bersamaan dengan command planned.",
                409,
            )
        details = {
            "request_key": request_key,
            "payload_checksum": checksum,
            "leave_status": leave["status"],
            "leave_ready_for_apply": leave["ready_for_apply"],
            "notification_intent": notification_intent,
        }
        if note:
            details["note"] = note
        if candidate_result:
            details["candidate_freshness_token"] = candidate_result["freshness_token"]
        self.repository._append_event(
            case_id=int(current["id"]),
            event_type=event_type,
            from_status=expected_status,
            to_status=target_status,
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            reason_code=None,
            details=details,
            created_at=now,
        )
        return self.coordination_detail(case_key)

    def _planned_case(self, case_key: str, *, include_events: bool = False) -> dict:
        case = self.repository.get_case(case_key, include_events=include_events)
        if str(case.get("mode") or "") != "planned":
            raise DutyCoverageError(
                "coverage_mode_mismatch",
                "Command Phase 3 hanya tersedia untuk planned coverage.",
                409,
            )
        return case

    def _resolve_leave(self, leave_request_id: int) -> dict:
        row = self.conn.execute(
            """
            SELECT lr.*, e.tenant_id AS employee_tenant_id
            FROM leave_requests lr
            JOIN employees e ON e.id = lr.employee_id
            WHERE lr.id = ? AND e.tenant_id = ?
            LIMIT 1
            """,
            (int(leave_request_id or 0), self.tenant_id),
        ).fetchone()
        leave = _row_dict(row)
        if not leave:
            raise DutyCoverageError(
                "coverage_leave_scope_mismatch",
                "Leave tidak ditemukan dalam scope tenant Employee.",
                404,
            )
        return leave

    @staticmethod
    def _require_revision(case: dict, expected_revision: object) -> None:
        try:
            normalized_revision = int(expected_revision or 0)
        except (TypeError, ValueError):
            normalized_revision = 0
        if normalized_revision != int(case["revision"]):
            raise DutyCoverageError(
                "coverage_stale_revision",
                "Kasus berubah sejak terakhir dibuka. Muat ulang detail.",
                409,
            )

    @staticmethod
    def _request_key(value: object) -> str:
        normalized = str(value or "").strip()
        if not _COMMAND_KEY.fullmatch(normalized):
            raise DutyCoverageError(
                "coverage_request_key_invalid",
                "Request key idempotency harus 8–128 karakter aman.",
                422,
            )
        return normalized

    def _event_replay(self, case_id: int, request_key: str, checksum: str) -> bool:
        rows = self.conn.execute(
            """
            SELECT details_json FROM duty_coverage_events
            WHERE tenant_id = ? AND case_id = ? ORDER BY id DESC
            """,
            (self.tenant_id, int(case_id)),
        ).fetchall()
        for row in rows:
            details = _parse_json_object(row["details_json"])
            if str(details.get("request_key") or "") != request_key:
                continue
            if not hmac.compare_digest(str(details.get("payload_checksum") or ""), checksum):
                raise DutyCoverageError(
                    "coverage_idempotency_conflict",
                    "Request key sudah dipakai untuk payload yang berbeda.",
                    409,
                )
            return True
        return False


class DutyCoverageApplyService:
    """Phase 4 atomic planned apply into canonical employee_rosters."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        tenant_id: int,
        *,
        identity_secret: str,
    ):
        self.conn = conn
        self.tenant_id = int(tenant_id or 0)
        self.planned_service = DutyCoveragePlannedService(
            conn,
            tenant_id,
            identity_secret=identity_secret,
        )
        self.repository = self.planned_service.repository
        self.preview_service = self.planned_service.preview_service

    def apply_planned(
        self,
        case_key: str,
        payload: dict,
        *,
        actor_user_id: int,
        actor_role: str,
        failure_injector: Callable[[str], None] | None = None,
    ) -> dict:
        request_key = self.planned_service._request_key(payload.get("request_key"))
        candidate_freshness = str(payload.get("candidate_freshness_token") or "").strip()
        if not candidate_freshness:
            raise DutyCoverageError(
                "coverage_candidate_selection_invalid",
                "Candidate freshness token dari detail terbaru wajib tersedia.",
                422,
            )
        checksum = _stable_digest(
            {
                "case_key": str(case_key),
                "candidate_freshness_token": candidate_freshness,
                "command": "planned_apply",
            }
        )
        current = self.repository.get_case(case_key)
        if str(current.get("mode") or "") != "planned":
            raise DutyCoverageError(
                "coverage_mode_mismatch",
                "Planned apply tidak dapat dipakai untuk emergency case.",
                409,
            )
        replay = self.planned_service._event_replay(
            int(current["id"]), request_key, checksum
        )
        if replay and str(current.get("status")) == "APPLIED":
            return self._result(case_key, replayed=True)
        self.planned_service._require_revision(current, payload.get("expected_revision"))
        if str(current.get("status")) != "APPROVED":
            raise DutyCoverageError(
                "coverage_invalid_transition",
                "Planned apply hanya valid dari case APPROVED.",
                409,
            )
        if not (
            current.get("confirmation_method")
            and current.get("confirmed_by_user_id")
            and current.get("confirmed_at")
            and current.get("approved_by_user_id")
            and current.get("approved_at")
        ):
            raise DutyCoverageError(
                "coverage_confirmation_required",
                "Consent dan approval planned wajib lengkap sebelum apply.",
                409,
            )
        claim_token = f"dc_apply_{_stable_digest({'tenant': self.tenant_id, 'case': case_key, 'request': request_key})}"
        if current.get("apply_claim_token"):
            raise DutyCoverageError(
                "coverage_apply_in_progress",
                "Apply claim sudah dimiliki request lain.",
                409,
            )
        now = _now_ts()
        claimed = self.conn.execute(
            """
            UPDATE duty_coverage_cases
            SET apply_claim_token = ?, apply_claimed_by_user_id = ?,
                apply_claimed_at = ?, revision = revision + 1,
                updated_by_user_id = ?, updated_at = ?
            WHERE tenant_id = ? AND id = ? AND revision = ?
              AND status = 'APPROVED' AND apply_claim_token IS NULL
            """,
            (
                claim_token,
                int(actor_user_id),
                now,
                int(actor_user_id),
                now,
                self.tenant_id,
                int(current["id"]),
                int(current["revision"]),
            ),
        )
        if claimed.rowcount != 1:
            raise DutyCoverageError(
                "coverage_apply_in_progress",
                "Case berubah atau apply claim sudah dimiliki request lain.",
                409,
            )
        self.repository._append_event(
            case_id=int(current["id"]),
            event_type="APPLY_CLAIMED",
            from_status="APPROVED",
            to_status="APPROVED",
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            reason_code=None,
            details={
                "request_key": request_key,
                "payload_checksum": checksum,
                "claim_token_checksum": _stable_digest(claim_token),
            },
            created_at=now,
        )
        self._inject(failure_injector, "after_claim")

        claimed_case, candidate, candidate_result = (
            self.preview_service.resolve_selected_candidate(case_key)
        )
        if not hmac.compare_digest(
            str(candidate_result["freshness_token"]), candidate_freshness
        ):
            raise DutyCoverageError(
                "coverage_candidate_stale",
                "Kandidat berubah sejak detail terakhir. Muat ulang sebelum apply.",
                409,
            )
        leave = self.planned_service.leave_readiness(claimed_case)
        if not bool(leave["ready_for_apply"]):
            raise DutyCoverageError(
                "coverage_leave_not_ready",
                f"{leave['message']} Planned apply dibatalkan tanpa perubahan roster.",
                409,
            )
        origin_case, origin, target_shift = self.preview_service._validated_origin(case_key)
        if int(candidate.get("client_id") or 0) not in {
            0,
            int(origin_case.get("client_id") or 0),
        }:
            raise DutyCoverageError(
                "coverage_candidate_assignment_invalid",
                "Client Assignment kandidat tidak cocok dengan duty target.",
                409,
            )
        existing_rows = self.conn.execute(
            """
            SELECT r.*, sh.is_off_day, sh.is_active AS shift_is_active,
                   sh.tenant_id AS shift_tenant_id
            FROM employee_rosters r
            LEFT JOIN shifts sh ON sh.id = r.shift_id
            WHERE r.tenant_id = ? AND (
                    (r.employee_id = ? AND r.roster_date = ?)
                 OR (r.employee_user_id = ? AND r.roster_date = ?)
            )
            ORDER BY r.id LIMIT 2
            """,
            (
                self.tenant_id,
                int(candidate["employee_id"]),
                str(origin_case["duty_date"]),
                int(candidate["employee_user_id"]),
                str(origin_case["duty_date"]),
            ),
        ).fetchall()
        if len(existing_rows) > 1:
            raise DutyCoverageError(
                "coverage_candidate_roster_conflict",
                "Constraint canonical dan compatibility roster kandidat tidak konsisten.",
                409,
            )
        existing = _row_dict(existing_rows[0]) if existing_rows else None
        if self._has_attendance_evidence(candidate, str(origin_case["duty_date"])):
            raise DutyCoverageError(
                "coverage_candidate_attendance_conflict",
                "Kandidat sudah memiliki Attendance evidence; apply harus memakai correction owner.",
                409,
            )
        if existing:
            if existing.get("locked_at"):
                raise DutyCoverageError(
                    "coverage_roster_locked_permission_required",
                    "Roster off-day kandidat sudah locked; override baru tersedia pada Phase 5.",
                    409,
                )
            if not (
                str(existing.get("status") or "").lower() == "scheduled"
                and int(existing.get("is_off_day") or 0) == 1
                and int(existing.get("shift_is_active") or 0) == 1
                and int(existing.get("shift_tenant_id") or 0) in {0, self.tenant_id}
            ):
                raise DutyCoverageError(
                    "coverage_candidate_roster_conflict",
                    "Roster existing kandidat bukan off-day unlocked yang dapat diganti.",
                    409,
                )
        policy_snapshot = self._policy_snapshot(target_shift)
        provenance = {
            "strategy": "duty_coverage_planned_apply",
            "authoritative_source": "duty_coverage_case_and_work_mode_policy_version",
            "case_key": str(case_key),
            "original_roster_id": int(origin["id"]),
            "policy_id": int(target_shift["policy_id"]),
            "policy_version_id": int(target_shift["version_id"]),
            "fallback_used": False,
            "legacy_sources_consulted": [],
            "resolved_at": now,
        }
        before_snapshot = self._roster_snapshot(existing) if existing else {"state": "absent"}
        roster_values = {
            "tenant_id": self.tenant_id,
            "employee_id": int(candidate["employee_id"]),
            "employee_user_id": int(candidate["employee_user_id"]),
            "assignment_id": int(candidate["assignment_id"]),
            "client_id": int(origin_case.get("client_id") or 0) or None,
            "site_id": int(origin_case["site_id"]),
            "shift_id": int(origin_case["shift_id"]),
            "work_mode_policy_id": int(target_shift["policy_id"]),
            "work_mode_policy_version_id": int(target_shift["version_id"]),
            "work_mode": str(target_shift["work_mode"]),
            "work_mode_policy_snapshot": _json_text(policy_snapshot),
            "work_mode_resolution_provenance": _json_text(provenance),
            "published_at": now,
            "roster_date": str(origin_case["duty_date"]),
            "status": "scheduled",
            "source": "duty_coverage",
            "notes": "Duty Coverage planned approved.",
            "source_reference": str(case_key),
        }
        if existing:
            roster_id = int(existing["id"])
            updated = self.conn.execute(
                """
                UPDATE employee_rosters
                SET tenant_id = ?, employee_id = ?, employee_user_id = ?,
                    assignment_id = ?, client_id = ?, site_id = ?, shift_id = ?,
                    work_mode_policy_id = ?, work_mode_policy_version_id = ?,
                    work_mode = ?, work_mode_policy_snapshot = ?,
                    work_mode_resolution_provenance = ?, published_at = ?,
                    status = 'scheduled', source = 'duty_coverage', notes = ?,
                    source_reference = ?, updated_by_user_id = ?, updated_at = ?
                WHERE id = ? AND locked_at IS NULL AND updated_at IS ?
                """,
                (
                    roster_values["tenant_id"],
                    roster_values["employee_id"],
                    roster_values["employee_user_id"],
                    roster_values["assignment_id"],
                    roster_values["client_id"],
                    roster_values["site_id"],
                    roster_values["shift_id"],
                    roster_values["work_mode_policy_id"],
                    roster_values["work_mode_policy_version_id"],
                    roster_values["work_mode"],
                    roster_values["work_mode_policy_snapshot"],
                    roster_values["work_mode_resolution_provenance"],
                    roster_values["published_at"],
                    roster_values["notes"],
                    roster_values["source_reference"],
                    int(actor_user_id),
                    now,
                    roster_id,
                    existing.get("updated_at"),
                ),
            )
            if updated.rowcount != 1:
                raise DutyCoverageError(
                    "coverage_candidate_roster_stale",
                    "Roster off-day berubah bersamaan dengan apply.",
                    409,
                )
            roster_event = "OFF_DAY_ROSTER_REPLACED"
        else:
            try:
                cursor = self.conn.execute(
                    """
                    INSERT INTO employee_rosters(
                        tenant_id, employee_id, employee_user_id, assignment_id,
                        client_id, site_id, shift_id, work_mode_policy_id,
                        work_mode_policy_version_id, work_mode,
                        work_mode_policy_snapshot, work_mode_resolution_provenance,
                        published_at, roster_date, status, source, notes,
                        source_reference, created_by_user_id, updated_by_user_id,
                        created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'scheduled',
                              'duty_coverage', ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        roster_values["tenant_id"],
                        roster_values["employee_id"],
                        roster_values["employee_user_id"],
                        roster_values["assignment_id"],
                        roster_values["client_id"],
                        roster_values["site_id"],
                        roster_values["shift_id"],
                        roster_values["work_mode_policy_id"],
                        roster_values["work_mode_policy_version_id"],
                        roster_values["work_mode"],
                        roster_values["work_mode_policy_snapshot"],
                        roster_values["work_mode_resolution_provenance"],
                        roster_values["published_at"],
                        roster_values["roster_date"],
                        roster_values["notes"],
                        roster_values["source_reference"],
                        int(actor_user_id),
                        int(actor_user_id),
                        now,
                        now,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise DutyCoverageError(
                    "coverage_candidate_roster_race",
                    "Roster kandidat dibuat bersamaan oleh proses lain; apply dibatalkan.",
                    409,
                ) from exc
            roster_id = int(cursor.lastrowid)
            roster_event = "ROSTER_CREATED"
        self._inject(failure_injector, "after_roster_write")
        after = self.conn.execute(
            "SELECT * FROM employee_rosters WHERE id = ? AND tenant_id = ?",
            (roster_id, self.tenant_id),
        ).fetchone()
        after_snapshot = self._roster_snapshot(_row_dict(after))
        finalized = self.conn.execute(
            """
            UPDATE duty_coverage_cases
            SET status = 'APPLIED', replacement_roster_id = ?,
                replacement_before_snapshot_json = ?,
                replacement_after_snapshot_json = ?, applied_at = ?,
                revision = revision + 1, updated_by_user_id = ?, updated_at = ?
            WHERE tenant_id = ? AND id = ? AND status = 'APPROVED'
              AND revision = ? AND apply_claim_token = ?
            """,
            (
                roster_id,
                _json_text(before_snapshot),
                _json_text(after_snapshot),
                now,
                int(actor_user_id),
                now,
                self.tenant_id,
                int(current["id"]),
                int(current["revision"]) + 1,
                claim_token,
            ),
        )
        if finalized.rowcount != 1:
            raise DutyCoverageError(
                "coverage_stale_revision",
                "Case berubah setelah roster ditulis; seluruh apply harus rollback.",
                409,
            )
        self._inject(failure_injector, "after_case_update")
        self.repository._append_event(
            case_id=int(current["id"]),
            event_type=roster_event,
            from_status="APPROVED",
            to_status="APPROVED",
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            reason_code=None,
            details={
                "request_key": request_key,
                "payload_checksum": checksum,
                "roster_id": roster_id,
                "before_checksum": _stable_digest(before_snapshot),
                "after_checksum": _stable_digest(after_snapshot),
                "source": "duty_coverage",
                "source_reference": str(case_key),
            },
            created_at=now,
        )
        self._inject(failure_injector, "after_roster_event")
        self.repository._append_event(
            case_id=int(current["id"]),
            event_type="PLANNED_APPLIED",
            from_status="APPROVED",
            to_status="APPLIED",
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            reason_code=None,
            details={
                "request_key": request_key,
                "payload_checksum": checksum,
                "roster_id": roster_id,
                "candidate_freshness_token": candidate_freshness,
                "leave_request_id": int(origin_case["leave_request_id"]),
                "notification_intent": {
                    "event": "coverage_applied",
                    "audience": ["coordinator", "replacement_employee", "original_employee"],
                },
            },
            created_at=now,
        )
        self._inject(failure_injector, "after_applied_event")
        return self._result(case_key)

    def _has_attendance_evidence(self, candidate: dict, duty_date: str) -> bool:
        employee_id = int(candidate["employee_id"])
        user_id = int(candidate["employee_user_id"])
        email = str(candidate.get("email") or "").strip().lower()
        event = self.conn.execute(
            """
            SELECT 1 FROM attendance_events
            WHERE tenant_id = ? AND work_date = ?
              AND (employee_id = ? OR employee_user_id = ?)
            LIMIT 1
            """,
            (self.tenant_id, duty_date, employee_id, user_id),
        ).fetchone()
        calculation = self.conn.execute(
            """
            SELECT 1 FROM attendance_calculations
            WHERE tenant_id = ? AND work_date = ? AND is_active = 1
              AND (employee_id = ? OR employee_user_id = ?)
            LIMIT 1
            """,
            (self.tenant_id, duty_date, employee_id, user_id),
        ).fetchone()
        legacy = self.conn.execute(
            """
            SELECT 1 FROM attendance
            WHERE date = ? AND (employee_id = ? OR lower(employee_email) = ?)
              AND (tenant_id = ? OR tenant_id IS NULL)
            LIMIT 1
            """,
            (duty_date, employee_id, email, self.tenant_id),
        ).fetchone()
        return bool(event or calculation or legacy)

    @staticmethod
    def _policy_snapshot(target_shift: dict) -> dict:
        return {
            "policy_id": int(target_shift["policy_id"]),
            "policy_version_id": int(target_shift["version_id"]),
            "version": int(target_shift.get("policy_version") or 0) or None,
            "tenant_id": int(
                target_shift.get("version_tenant_id")
                or target_shift.get("policy_tenant_id")
                or 0
            )
            or None,
            "key": str(target_shift["version_key"]),
            "name": target_shift.get("version_name"),
            "description": target_shift.get("version_description"),
            "requires_site_geofence": bool(target_shift.get("requires_site_geofence")),
            "allows_mobile_gps": bool(target_shift.get("allows_mobile_gps")),
            "requires_selfie": bool(target_shift.get("requires_selfie")),
            "requires_task_context": bool(target_shift.get("requires_task_context")),
            "requires_client_context": bool(target_shift.get("requires_client_context")),
            "requires_approval": bool(target_shift.get("requires_approval")),
            "is_active": True,
            "effective_from": target_shift.get("effective_from"),
            "effective_to": target_shift.get("effective_to"),
        }

    @staticmethod
    def _roster_snapshot(roster: dict | None) -> dict:
        if not roster:
            return {"state": "absent"}
        fields = (
            "id",
            "tenant_id",
            "employee_id",
            "employee_user_id",
            "assignment_id",
            "client_id",
            "site_id",
            "shift_id",
            "work_mode_policy_id",
            "work_mode_policy_version_id",
            "work_mode",
            "work_mode_policy_snapshot",
            "work_mode_resolution_provenance",
            "published_at",
            "roster_date",
            "status",
            "source",
            "source_reference",
            "notes",
            "locked_at",
            "created_by_user_id",
            "updated_by_user_id",
            "created_at",
            "updated_at",
        )
        return {field: roster.get(field) for field in fields}

    def _result(self, case_key: str, *, replayed: bool = False) -> dict:
        case = self.repository.get_case(case_key, include_events=True)
        roster = None
        if case.get("replacement_roster_id"):
            row = self.conn.execute(
                """
                SELECT * FROM employee_rosters
                WHERE tenant_id = ? AND id = ? LIMIT 1
                """,
                (self.tenant_id, int(case["replacement_roster_id"])),
            ).fetchone()
            roster = _row_dict(row)
        return {
            "case": case,
            "replacement_roster": roster,
            "idempotent_replay": bool(replayed),
            "canonical_source": "employee_rosters" if roster else None,
        }

    @staticmethod
    def _inject(
        failure_injector: Callable[[str], None] | None,
        step: str,
    ) -> None:
        if failure_injector:
            failure_injector(step)


class DutyCoverageEmergencyService:
    """Phase 5 atomic emergency apply and retrospective review."""

    REVIEW_SLA_HOURS = 24
    EMERGENCY_REASON_CODES = {"emergency", "no_show", "sick"}

    def __init__(
        self,
        conn: sqlite3.Connection,
        tenant_id: int,
        *,
        identity_secret: str,
        now_provider: Callable[[], datetime] | None = None,
    ):
        self.conn = conn
        self.tenant_id = int(tenant_id or 0)
        self.planned_service = DutyCoveragePlannedService(
            conn,
            tenant_id,
            identity_secret=identity_secret,
        )
        self.repository = self.planned_service.repository
        self.preview_service = self.planned_service.preview_service
        self.apply_helpers = DutyCoverageApplyService(
            conn,
            tenant_id,
            identity_secret=identity_secret,
        )
        self._now_provider = now_provider or datetime.now

    def apply_emergency(
        self,
        case_key: str,
        payload: dict,
        *,
        actor_user_id: int,
        actor_role: str,
        failure_injector: Callable[[str], None] | None = None,
    ) -> dict:
        request_key = self.planned_service._request_key(payload.get("request_key"))
        candidate_key = str(payload.get("candidate_key") or "").strip()
        candidate_freshness = str(
            payload.get("candidate_freshness_token") or ""
        ).strip()
        confirmation_method = str(
            payload.get("confirmation_method") or ""
        ).strip().lower()
        confirmation_note = _redacted_confirmation_note(
            payload.get("confirmation_note")
        )
        reason_code = str(payload.get("reason_code") or "").strip().lower()
        reason_note = self._redacted_note(
            payload.get("reason_note"), field="Emergency reason"
        )
        if payload.get("explicit_confirmation") is not True:
            raise DutyCoverageError(
                "coverage_emergency_confirmation_required",
                "Konfirmasi eksplisit Emergency Apply wajib diberikan.",
                422,
            )
        if confirmation_method not in _COORDINATOR_CONFIRMATION_METHODS:
            raise DutyCoverageError(
                "coverage_confirmation_method_invalid",
                "Metode consent harus in_person, phone, atau chat.",
                422,
            )
        if not confirmation_note:
            raise DutyCoverageError(
                "coverage_confirmation_required",
                "Catatan consent kandidat wajib diisi untuk Emergency Apply.",
                422,
            )
        if reason_code not in self.EMERGENCY_REASON_CODES or not reason_note:
            raise DutyCoverageError(
                "coverage_reason_required",
                "Emergency Apply memerlukan reason code dan catatan alasan.",
                422,
            )
        if not candidate_key or not candidate_freshness:
            raise DutyCoverageError(
                "coverage_candidate_selection_invalid",
                "Candidate key dan freshness token dari preview wajib tersedia.",
                422,
            )
        checksum = _stable_digest(
            {
                "command": "emergency_apply",
                "case_key": str(case_key),
                "candidate_key": candidate_key,
                "candidate_freshness_token": candidate_freshness,
                "confirmation_method": confirmation_method,
                "confirmation_note": confirmation_note,
                "reason_code": reason_code,
                "reason_note": reason_note,
                "explicit_confirmation": True,
            }
        )
        current = self._emergency_case(case_key)
        replay = self.planned_service._event_replay(
            int(current["id"]), request_key, checksum
        )
        if replay and str(current.get("status")) in {
            "REVIEW_PENDING",
            "REVIEW_OVERDUE",
            "REVIEWED",
            "REVIEW_REJECTED",
        }:
            return self.detail(case_key, replayed=True)
        self.planned_service._require_revision(
            current, payload.get("expected_revision")
        )
        current_status = str(current.get("status") or "")
        if current_status not in {"DRAFT", "READY"}:
            raise DutyCoverageError(
                "coverage_invalid_transition",
                "Emergency Apply hanya valid dari case DRAFT atau READY.",
                409,
            )
        if current.get("apply_claim_token"):
            raise DutyCoverageError(
                "coverage_apply_in_progress",
                "Apply claim sudah dimiliki request lain.",
                409,
            )
        claim_token = (
            "dc_emergency_"
            + _stable_digest(
                {
                    "tenant": self.tenant_id,
                    "case": case_key,
                    "request": request_key,
                }
            )
        )
        now_dt = self._now_provider()
        now = now_dt.strftime("%Y-%m-%d %H:%M:%S")
        review_due_at = (now_dt + timedelta(hours=self.REVIEW_SLA_HOURS)).strftime(
            "%Y-%m-%d %H:%M:%S"
        )
        claimed = self.conn.execute(
            """
            UPDATE duty_coverage_cases
            SET apply_claim_token = ?, apply_claimed_by_user_id = ?,
                apply_claimed_at = ?, revision = revision + 1,
                updated_by_user_id = ?, updated_at = ?
            WHERE tenant_id = ? AND id = ? AND revision = ?
              AND status = ? AND apply_claim_token IS NULL
            """,
            (
                claim_token,
                int(actor_user_id),
                now,
                int(actor_user_id),
                now,
                self.tenant_id,
                int(current["id"]),
                int(current["revision"]),
                current_status,
            ),
        )
        if claimed.rowcount != 1:
            raise DutyCoverageError(
                "coverage_apply_in_progress",
                "Case berubah atau emergency claim sudah dimiliki request lain.",
                409,
            )
        self.repository._append_event(
            case_id=int(current["id"]),
            event_type="APPLY_CLAIMED",
            from_status=current_status,
            to_status=current_status,
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            reason_code=reason_code,
            details={
                "request_key": request_key,
                "payload_checksum": checksum,
                "apply_mode": "emergency",
                "claim_token_checksum": _stable_digest(claim_token),
            },
            created_at=now,
        )
        self._inject(failure_injector, "after_claim")

        origin_case, origin, target_shift = self.preview_service._validated_origin(
            case_key
        )
        candidate = self.preview_service._find_candidate(origin_case, candidate_key)
        if not candidate:
            raise DutyCoverageError(
                "coverage_candidate_not_found",
                "Kandidat tidak lagi tersedia dalam scope tenant, site, dan tanggal duty.",
                404,
            )
        candidate_result = self.preview_service._evaluate_candidates(
            origin_case, target_shift, [candidate]
        )[0]
        blocker_codes = {
            str(item.get("code") or "") for item in candidate_result["blockers"]
        }
        if "coverage_candidate_attendance_conflict" in blocker_codes:
            raise DutyCoverageError(
                "coverage_attendance_snapshot_locked",
                "Attendance evidence kandidat sudah tersedia; Emergency Apply dibatalkan.",
                409,
            )
        if not hmac.compare_digest(
            str(candidate_result["freshness_token"]), candidate_freshness
        ):
            raise DutyCoverageError(
                "coverage_candidate_stale",
                "Data kandidat berubah sejak preview. Muat ulang daftar kandidat.",
                409,
            )
        if not bool(candidate_result["eligible_by_evaluated_rules"]):
            blocker = candidate_result["blockers"][0]
            raise DutyCoverageError(
                str(blocker["code"]),
                f"{blocker['message']} {blocker['action']}",
                409,
            )
        if int(candidate.get("client_id") or 0) not in {
            0,
            int(origin_case.get("client_id") or 0),
        }:
            raise DutyCoverageError(
                "coverage_candidate_assignment_invalid",
                "Client Assignment kandidat tidak cocok dengan duty target.",
                409,
            )
        self._inject(failure_injector, "before_attendance_check")
        if self.apply_helpers._has_attendance_evidence(
            candidate, str(origin_case["duty_date"])
        ):
            raise DutyCoverageError(
                "coverage_attendance_snapshot_locked",
                "Attendance evidence kandidat sudah tersedia; gunakan Attendance Correction.",
                409,
            )
        existing_rows = self.conn.execute(
            """
            SELECT r.*, sh.is_off_day, sh.is_active AS shift_is_active,
                   sh.tenant_id AS shift_tenant_id
            FROM employee_rosters r
            LEFT JOIN shifts sh ON sh.id = r.shift_id
            WHERE r.tenant_id = ? AND (
                    (r.employee_id = ? AND r.roster_date = ?)
                 OR (r.employee_user_id = ? AND r.roster_date = ?)
            )
            ORDER BY r.id LIMIT 2
            """,
            (
                self.tenant_id,
                int(candidate["employee_id"]),
                str(origin_case["duty_date"]),
                int(candidate["employee_user_id"]),
                str(origin_case["duty_date"]),
            ),
        ).fetchall()
        if len(existing_rows) > 1:
            raise DutyCoverageError(
                "coverage_candidate_roster_conflict",
                "Constraint roster kandidat tidak konsisten.",
                409,
            )
        existing = _row_dict(existing_rows[0]) if existing_rows else None
        if existing and not (
            str(existing.get("status") or "").lower() == "scheduled"
            and int(existing.get("is_off_day") or 0) == 1
            and int(existing.get("shift_is_active") or 0) == 1
            and int(existing.get("shift_tenant_id") or 0) in {0, self.tenant_id}
        ):
            raise DutyCoverageError(
                "coverage_candidate_roster_conflict",
                "Emergency Apply tidak boleh menimpa roster scheduled non-off-day.",
                409,
            )
        locked_override = bool(existing and existing.get("locked_at"))
        policy_snapshot = self.apply_helpers._policy_snapshot(target_shift)
        target_interval = target_shift.get("interval")
        shift_start = target_interval[0] if target_interval else None
        time_to_shift_start_minutes = (
            int((shift_start - now_dt).total_seconds() // 60)
            if shift_start
            else None
        )
        provenance = {
            "strategy": "duty_coverage_emergency_apply",
            "authoritative_source": "duty_coverage_case_and_work_mode_policy_version",
            "case_key": str(case_key),
            "original_roster_id": int(origin["id"]),
            "policy_id": int(target_shift["policy_id"]),
            "policy_version_id": int(target_shift["version_id"]),
            "locked_off_day_override": locked_override,
            "fallback_used": False,
            "legacy_sources_consulted": [],
            "resolved_at": now,
        }
        before_snapshot = (
            self.apply_helpers._roster_snapshot(existing)
            if existing
            else {"state": "absent"}
        )
        roster_values = {
            "tenant_id": self.tenant_id,
            "employee_id": int(candidate["employee_id"]),
            "employee_user_id": int(candidate["employee_user_id"]),
            "assignment_id": int(candidate["assignment_id"]),
            "client_id": int(origin_case.get("client_id") or 0) or None,
            "site_id": int(origin_case["site_id"]),
            "shift_id": int(origin_case["shift_id"]),
            "work_mode_policy_id": int(target_shift["policy_id"]),
            "work_mode_policy_version_id": int(target_shift["version_id"]),
            "work_mode": str(target_shift["work_mode"]),
            "work_mode_policy_snapshot": _json_text(policy_snapshot),
            "work_mode_resolution_provenance": _json_text(provenance),
            "published_at": now,
            "roster_date": str(origin_case["duty_date"]),
            "notes": "Duty Coverage emergency; retrospective review wajib.",
            "source_reference": str(case_key),
        }
        if existing:
            roster_id = int(existing["id"])
            updated = self.conn.execute(
                """
                UPDATE employee_rosters
                SET tenant_id = ?, employee_id = ?, employee_user_id = ?,
                    assignment_id = ?, client_id = ?, site_id = ?, shift_id = ?,
                    work_mode_policy_id = ?, work_mode_policy_version_id = ?,
                    work_mode = ?, work_mode_policy_snapshot = ?,
                    work_mode_resolution_provenance = ?, published_at = ?,
                    status = 'scheduled', source = 'duty_coverage', notes = ?,
                    source_reference = ?, updated_by_user_id = ?, updated_at = ?
                WHERE id = ? AND updated_at IS ? AND locked_at IS ?
                """,
                (
                    roster_values["tenant_id"],
                    roster_values["employee_id"],
                    roster_values["employee_user_id"],
                    roster_values["assignment_id"],
                    roster_values["client_id"],
                    roster_values["site_id"],
                    roster_values["shift_id"],
                    roster_values["work_mode_policy_id"],
                    roster_values["work_mode_policy_version_id"],
                    roster_values["work_mode"],
                    roster_values["work_mode_policy_snapshot"],
                    roster_values["work_mode_resolution_provenance"],
                    roster_values["published_at"],
                    roster_values["notes"],
                    roster_values["source_reference"],
                    int(actor_user_id),
                    now,
                    roster_id,
                    existing.get("updated_at"),
                    existing.get("locked_at"),
                ),
            )
            if updated.rowcount != 1:
                raise DutyCoverageError(
                    "coverage_candidate_roster_stale",
                    "Roster off-day berubah bersamaan dengan Emergency Apply.",
                    409,
                )
            roster_event = (
                "OFF_DAY_ROSTER_EMERGENCY_OVERRIDDEN"
                if locked_override
                else "OFF_DAY_ROSTER_REPLACED"
            )
        else:
            try:
                cursor = self.conn.execute(
                    """
                    INSERT INTO employee_rosters(
                        tenant_id, employee_id, employee_user_id, assignment_id,
                        client_id, site_id, shift_id, work_mode_policy_id,
                        work_mode_policy_version_id, work_mode,
                        work_mode_policy_snapshot, work_mode_resolution_provenance,
                        published_at, roster_date, status, source, notes,
                        source_reference, created_by_user_id, updated_by_user_id,
                        created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'scheduled',
                              'duty_coverage', ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        roster_values["tenant_id"],
                        roster_values["employee_id"],
                        roster_values["employee_user_id"],
                        roster_values["assignment_id"],
                        roster_values["client_id"],
                        roster_values["site_id"],
                        roster_values["shift_id"],
                        roster_values["work_mode_policy_id"],
                        roster_values["work_mode_policy_version_id"],
                        roster_values["work_mode"],
                        roster_values["work_mode_policy_snapshot"],
                        roster_values["work_mode_resolution_provenance"],
                        roster_values["published_at"],
                        roster_values["roster_date"],
                        roster_values["notes"],
                        roster_values["source_reference"],
                        int(actor_user_id),
                        int(actor_user_id),
                        now,
                        now,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise DutyCoverageError(
                    "coverage_candidate_roster_race",
                    "Roster kandidat dibuat bersamaan; Emergency Apply dibatalkan.",
                    409,
                ) from exc
            roster_id = int(cursor.lastrowid)
            roster_event = "ROSTER_CREATED"
        self._inject(failure_injector, "after_roster_write")
        after_row = self.conn.execute(
            "SELECT * FROM employee_rosters WHERE id = ? AND tenant_id = ?",
            (roster_id, self.tenant_id),
        ).fetchone()
        after_snapshot = self.apply_helpers._roster_snapshot(_row_dict(after_row))
        if locked_override and after_snapshot.get("locked_at") != before_snapshot.get(
            "locked_at"
        ):
            raise DutyCoverageError(
                "coverage_locked_roster_contract_invalid",
                "Emergency override tidak boleh melepas atau mengganti lock roster.",
                409,
            )
        applied = self.conn.execute(
            """
            UPDATE duty_coverage_cases
            SET status = 'EMERGENCY_APPLIED',
                replacement_employee_id = ?, replacement_employee_user_id = ?,
                replacement_assignment_id = ?, replacement_roster_id = ?,
                replacement_before_snapshot_json = ?,
                replacement_after_snapshot_json = ?, reason_code = ?, reason_note = ?,
                confirmation_method = ?, confirmed_by_user_id = ?, confirmed_at = ?,
                emergency_applied_by_user_id = ?, emergency_applied_at = ?,
                review_due_at = ?, applied_at = ?, revision = revision + 1,
                updated_by_user_id = ?, updated_at = ?
            WHERE tenant_id = ? AND id = ? AND status = ? AND revision = ?
              AND apply_claim_token = ?
            """,
            (
                int(candidate["employee_id"]),
                int(candidate["employee_user_id"]),
                int(candidate["assignment_id"]),
                roster_id,
                _json_text(before_snapshot),
                _json_text(after_snapshot),
                reason_code,
                reason_note,
                confirmation_method,
                int(actor_user_id),
                now,
                int(actor_user_id),
                now,
                review_due_at,
                now,
                int(actor_user_id),
                now,
                self.tenant_id,
                int(current["id"]),
                current_status,
                int(current["revision"]) + 1,
                claim_token,
            ),
        )
        if applied.rowcount != 1:
            raise DutyCoverageError(
                "coverage_stale_revision",
                "Case berubah setelah roster ditulis; Emergency Apply harus rollback.",
                409,
            )
        self._inject(failure_injector, "after_case_applied")
        self.repository._append_event(
            case_id=int(current["id"]),
            event_type=roster_event,
            from_status=current_status,
            to_status="EMERGENCY_APPLIED",
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            reason_code=reason_code,
            details={
                "request_key": request_key,
                "payload_checksum": checksum,
                "roster_id": roster_id,
                "locked_off_day_override": locked_override,
                "before_checksum": _stable_digest(before_snapshot),
                "after_checksum": _stable_digest(after_snapshot),
                "lock_retained": bool(
                    locked_override
                    and after_snapshot.get("locked_at")
                    == before_snapshot.get("locked_at")
                ),
            },
            created_at=now,
        )
        self.repository._append_event(
            case_id=int(current["id"]),
            event_type="EMERGENCY_APPLIED",
            from_status=current_status,
            to_status="EMERGENCY_APPLIED",
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            reason_code=reason_code,
            details={
                "request_key": request_key,
                "payload_checksum": checksum,
                "roster_id": roster_id,
                "candidate_freshness_token": candidate_result["freshness_token"],
                "confirmation_method": confirmation_method,
                "confirmation_note": confirmation_note,
                "reason_note": reason_note,
                "time_to_shift_start_minutes": time_to_shift_start_minutes,
                "shift_start": shift_start.strftime("%Y-%m-%d %H:%M:%S")
                if shift_start
                else None,
            },
            created_at=now,
        )
        self._inject(failure_injector, "after_emergency_event")
        pending = self.conn.execute(
            """
            UPDATE duty_coverage_cases
            SET status = 'REVIEW_PENDING', revision = revision + 1,
                updated_by_user_id = ?, updated_at = ?
            WHERE tenant_id = ? AND id = ? AND status = 'EMERGENCY_APPLIED'
              AND revision = ? AND apply_claim_token = ?
            """,
            (
                int(actor_user_id),
                now,
                self.tenant_id,
                int(current["id"]),
                int(current["revision"]) + 2,
                claim_token,
            ),
        )
        if pending.rowcount != 1:
            raise DutyCoverageError(
                "coverage_stale_revision",
                "Case tidak dapat masuk antrean review; seluruh apply harus rollback.",
                409,
            )
        self._inject(failure_injector, "after_review_pending")
        self.repository._append_event(
            case_id=int(current["id"]),
            event_type="REVIEW_REQUIRED",
            from_status="EMERGENCY_APPLIED",
            to_status="REVIEW_PENDING",
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            reason_code=reason_code,
            details={
                "request_key": request_key,
                "payload_checksum": checksum,
                "review_due_at": review_due_at,
                "review_sla_hours": self.REVIEW_SLA_HOURS,
                "notification_intent": {
                    "event": "coverage_emergency_review_required",
                    "audience": ["emergency_reviewer"],
                },
            },
            created_at=now,
        )
        self._inject(failure_injector, "after_review_event")
        return self.detail(case_key)

    def review(
        self,
        case_key: str,
        payload: dict,
        *,
        actor_user_id: int,
        actor_role: str,
    ) -> dict:
        request_key = self.planned_service._request_key(payload.get("request_key"))
        decision = str(payload.get("decision") or "").strip().lower()
        if decision not in {"approve", "reject"}:
            raise DutyCoverageError(
                "coverage_review_decision_invalid",
                "Review emergency hanya menerima approve atau reject.",
                422,
            )
        review_note = self._redacted_note(payload.get("review_note"), field="Review note")
        if not review_note:
            raise DutyCoverageError(
                "coverage_review_note_required",
                "Catatan review emergency wajib diisi.",
                422,
            )
        checksum = _stable_digest(
            {"command": "emergency_review", "decision": decision, "note": review_note}
        )
        current = self._emergency_case(case_key)
        replay = self.planned_service._event_replay(
            int(current["id"]), request_key, checksum
        )
        if replay and str(current.get("status")) in {"REVIEWED", "REVIEW_REJECTED"}:
            return self.detail(case_key, replayed=True)
        self.planned_service._require_revision(current, payload.get("expected_revision"))
        current_status = str(current.get("status") or "")
        if current_status not in {"REVIEW_PENDING", "REVIEW_OVERDUE"}:
            raise DutyCoverageError(
                "coverage_invalid_transition",
                "Case emergency belum berada pada antrean review.",
                409,
            )
        if int(current.get("emergency_applied_by_user_id") or 0) == int(actor_user_id):
            raise DutyCoverageError(
                "coverage_review_self_denied",
                "Pelaku Emergency Apply tidak boleh mereview tindakannya sendiri.",
                403,
            )
        now_dt = self._now_provider()
        now = now_dt.strftime("%Y-%m-%d %H:%M:%S")
        due_at = self._parse_timestamp(current.get("review_due_at"))
        overdue = bool(
            current_status == "REVIEW_OVERDUE" or (due_at and now_dt > due_at)
        )
        working_revision = int(current["revision"])
        if current_status == "REVIEW_PENDING" and overdue:
            marked = self.conn.execute(
                """
                UPDATE duty_coverage_cases
                SET status = 'REVIEW_OVERDUE', revision = revision + 1,
                    updated_by_user_id = ?, updated_at = ?
                WHERE tenant_id = ? AND id = ? AND status = 'REVIEW_PENDING'
                  AND revision = ?
                """,
                (
                    int(actor_user_id),
                    now,
                    self.tenant_id,
                    int(current["id"]),
                    working_revision,
                ),
            )
            if marked.rowcount != 1:
                raise DutyCoverageError(
                    "coverage_stale_revision",
                    "Status review berubah bersamaan dengan pemeriksaan SLA.",
                    409,
                )
            self.repository._append_event(
                case_id=int(current["id"]),
                event_type="REVIEW_OVERDUE",
                from_status="REVIEW_PENDING",
                to_status="REVIEW_OVERDUE",
                actor_user_id=actor_user_id,
                actor_role=actor_role,
                reason_code="review_sla_exceeded",
                details={
                    "review_due_at": current.get("review_due_at"),
                    "detected_at": now,
                    "notification_intent": {
                        "event": "coverage_review_overdue",
                        "audience": ["emergency_reviewer", "operations_manager"],
                    },
                },
                created_at=now,
            )
            current_status = "REVIEW_OVERDUE"
            working_revision += 1
        target_status = "REVIEWED" if decision == "approve" else "REVIEW_REJECTED"
        anomaly_codes = [item["code"] for item in self._alerts(current, now_dt)]
        reviewed = self.conn.execute(
            """
            UPDATE duty_coverage_cases
            SET status = ?, reviewed_by_user_id = ?, reviewed_at = ?,
                review_note = ?, revision = revision + 1,
                updated_by_user_id = ?, updated_at = ?
            WHERE tenant_id = ? AND id = ? AND status = ? AND revision = ?
            """,
            (
                target_status,
                int(actor_user_id),
                now,
                review_note,
                int(actor_user_id),
                now,
                self.tenant_id,
                int(current["id"]),
                current_status,
                working_revision,
            ),
        )
        if reviewed.rowcount != 1:
            raise DutyCoverageError(
                "coverage_stale_revision",
                "Case berubah bersamaan dengan review emergency.",
                409,
            )
        self.repository._append_event(
            case_id=int(current["id"]),
            event_type="REVIEW_COMPLETED",
            from_status=current_status,
            to_status=target_status,
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            reason_code="emergency_review_approved"
            if decision == "approve"
            else "emergency_review_rejected",
            details={
                "request_key": request_key,
                "payload_checksum": checksum,
                "decision": decision,
                "review_note": review_note,
                "overdue": overdue,
                "alert_codes": anomaly_codes,
                "notification_intent": {
                    "event": "coverage_emergency_review_completed",
                    "audience": ["coordinator", "replacement_employee", "original_employee"],
                },
            },
            created_at=now,
        )
        return self.detail(case_key)

    def detail(self, case_key: str, *, replayed: bool = False) -> dict:
        case = self._emergency_case(case_key, include_events=True)
        now_dt = self._now_provider()
        alerts = self._alerts(case, now_dt)
        roster = None
        if case.get("replacement_roster_id"):
            row = self.conn.execute(
                "SELECT * FROM employee_rosters WHERE tenant_id = ? AND id = ?",
                (self.tenant_id, int(case["replacement_roster_id"])),
            ).fetchone()
            roster = _row_dict(row)
        due_at = self._parse_timestamp(case.get("review_due_at"))
        overdue = bool(
            str(case.get("status")) == "REVIEW_OVERDUE"
            or (
                str(case.get("status")) == "REVIEW_PENDING"
                and due_at
                and now_dt > due_at
            )
        )
        effective_status = (
            "REVIEW_OVERDUE"
            if overdue and str(case.get("status")) == "REVIEW_PENDING"
            else str(case.get("status"))
        )
        recovery = (
            DutyCoverageRecoveryService(self.conn, self.tenant_id).preview(case_key)
            if str(case.get("status"))
            in {
                "EMERGENCY_APPLIED",
                "REVIEW_PENDING",
                "REVIEW_OVERDUE",
                "REVIEWED",
                "REVIEW_REJECTED",
            }
            else None
        )
        return {
            "case": case,
            "replacement_roster": roster,
            "review": {
                "required": str(case.get("status"))
                in {"REVIEW_PENDING", "REVIEW_OVERDUE"},
                "due_at": case.get("review_due_at"),
                "overdue": overdue,
                "effective_status": effective_status,
                "self_review_forbidden": True,
            },
            "alerts": alerts,
            "recovery": recovery,
            "idempotent_replay": bool(replayed),
            "reload_safe": True,
        }

    def _alerts(self, case: dict, now_dt: datetime) -> list[dict]:
        alerts: list[dict] = []
        due_at = self._parse_timestamp(case.get("review_due_at"))
        if str(case.get("status")) == "REVIEW_OVERDUE" or (
            str(case.get("status")) == "REVIEW_PENDING"
            and due_at
            and now_dt > due_at
        ):
            alerts.append(
                {
                    "code": "coverage_review_overdue",
                    "severity": "critical",
                    "message": "Emergency review telah melewati SLA 24 jam.",
                }
            )
        roster_id = int(case.get("replacement_roster_id") or 0)
        if roster_id:
            roster = self.conn.execute(
                """
                SELECT tenant_id, source, source_reference
                FROM employee_rosters WHERE id = ? LIMIT 1
                """,
                (roster_id,),
            ).fetchone()
            if not roster or not (
                int(roster["tenant_id"] or 0) == self.tenant_id
                and str(roster["source"] or "") == "duty_coverage"
                and str(roster["source_reference"] or "") == str(case["case_key"])
            ):
                alerts.append(
                    {
                        "code": "coverage_apply_anomaly",
                        "severity": "critical",
                        "message": "Roster canonical hasil Emergency Apply tidak konsisten.",
                    }
                )
        return alerts

    def _emergency_case(self, case_key: str, *, include_events: bool = False) -> dict:
        case = self.repository.get_case(case_key, include_events=include_events)
        if str(case.get("mode") or "") != "emergency":
            raise DutyCoverageError(
                "coverage_mode_mismatch",
                "Command Phase 5 hanya tersedia untuk emergency coverage.",
                409,
            )
        return case

    @staticmethod
    def _parse_timestamp(value: object) -> datetime | None:
        try:
            return datetime.fromisoformat(str(value or ""))
        except ValueError:
            return None

    @staticmethod
    def _redacted_note(value: object, *, field: str) -> str | None:
        return _redacted_note(value, field=field)

    @staticmethod
    def _inject(
        failure_injector: Callable[[str], None] | None,
        step: str,
    ) -> None:
        if failure_injector:
            failure_injector(step)


class DutyCoverageRecoveryService:
    """Phase 7 exact roster recovery before any downstream evidence exists."""

    RECOVERABLE_STATUSES = {"APPLIED", "REVIEWED", "REVIEW_REJECTED"}
    _RESTORE_FIELDS = (
        "tenant_id",
        "employee_id",
        "employee_user_id",
        "assignment_id",
        "client_id",
        "site_id",
        "shift_id",
        "work_mode_policy_id",
        "work_mode_policy_version_id",
        "work_mode",
        "work_mode_policy_snapshot",
        "work_mode_resolution_provenance",
        "published_at",
        "roster_date",
        "status",
        "source",
        "source_reference",
        "notes",
        "locked_at",
        "created_by_user_id",
        "updated_by_user_id",
        "created_at",
        "updated_at",
    )

    def __init__(self, conn: sqlite3.Connection, tenant_id: int):
        self.conn = conn
        self.tenant_id = int(tenant_id or 0)
        self.repository = DutyCoverageRepository(conn, self.tenant_id)

    def preview(self, case_key: str) -> dict:
        case = self.repository.get_case(case_key)
        status = str(case.get("status") or "")
        blockers: list[dict] = []
        if status not in self.RECOVERABLE_STATUSES:
            if status in {"REVIEW_PENDING", "REVIEW_OVERDUE", "EMERGENCY_APPLIED"}:
                blockers.append(
                    self._blocker(
                        "coverage_recovery_review_required",
                        "Review emergency wajib diselesaikan sebelum recovery roster.",
                        "Gunakan reviewer berbeda untuk menyelesaikan review, lalu muat ulang kasus.",
                    )
                )
            else:
                blockers.append(
                    self._blocker(
                        "coverage_recovery_state_invalid",
                        f"Recovery tidak tersedia dari state {status or 'UNKNOWN'}.",
                        "Gunakan Cancel sebelum apply; recovery hanya tersedia setelah roster diterapkan.",
                    )
                )

        roster, snapshot_blocker = self._validated_applied_roster(case)
        if snapshot_blocker:
            blockers.append(snapshot_blocker)
        if roster:
            blockers.extend(self._downstream_blockers(case))

        before = _parse_json_object(case.get("replacement_before_snapshot_json"))
        operation = "delete_inserted_roster" if before.get("state") == "absent" else "restore_replaced_roster"
        return {
            "eligible": not blockers and status in self.RECOVERABLE_STATUSES,
            "operation": operation,
            "blockers": blockers,
            "incident_guidance": (
                "Jika evidence Attendance, Timesheet, Overtime, atau Payroll sudah ada, "
                "pertahankan roster sebagai histori dan lakukan correction melalui owner downstream."
            ),
        }

    def recover(
        self,
        case_key: str,
        payload: dict,
        *,
        actor_user_id: int,
        actor_role: str,
        failure_injector: Callable[[str], None] | None = None,
    ) -> dict:
        request_key = DutyCoveragePlannedService._request_key(payload.get("request_key"))
        reason_note = _redacted_note(payload.get("reason_note"), field="Recovery reason")
        if not reason_note:
            raise DutyCoverageError(
                "coverage_reason_required",
                "Alasan recovery wajib diisi untuk audit.",
                422,
            )
        if payload.get("explicit_confirmation") is not True:
            raise DutyCoverageError(
                "coverage_recovery_confirmation_required",
                "Konfirmasi eksplisit recovery roster wajib diberikan.",
                422,
            )
        checksum = _stable_digest(
            {
                "command": "recover_roster",
                "case_key": str(case_key),
                "reason_note": reason_note,
                "explicit_confirmation": True,
            }
        )
        current = self.repository.get_case(case_key)
        replayed = DutyCoveragePlannedService._event_replay(
            self, int(current["id"]), request_key, checksum
        )
        if replayed and str(current.get("status")) == "CLOSED":
            return self._result(case_key, replayed=True)
        DutyCoveragePlannedService._require_revision(
            current, payload.get("expected_revision")
        )
        readiness = self.preview(case_key)
        if not readiness["eligible"]:
            blocker = readiness["blockers"][0]
            raise DutyCoverageError(
                str(blocker["code"]),
                f"{blocker['message']} {blocker['action']}",
                409,
            )

        before = _parse_json_object(current.get("replacement_before_snapshot_json"))
        after = _parse_json_object(current.get("replacement_after_snapshot_json"))
        roster_id = int(current.get("replacement_roster_id") or 0)
        from_status = str(current["status"])
        now = _now_ts()
        claimed = self.conn.execute(
            """
            UPDATE duty_coverage_cases
            SET status = 'RECOVERY_REQUIRED', revision = revision + 1,
                updated_by_user_id = ?, updated_at = ?
            WHERE tenant_id = ? AND id = ? AND status = ? AND revision = ?
            """,
            (
                int(actor_user_id),
                now,
                self.tenant_id,
                int(current["id"]),
                from_status,
                int(current["revision"]),
            ),
        )
        if claimed.rowcount != 1:
            raise DutyCoverageError(
                "coverage_stale_revision",
                "Kasus berubah bersamaan dengan recovery. Muat ulang detail.",
                409,
            )
        self.repository._append_event(
            case_id=int(current["id"]),
            event_type="RECOVERY_REQUESTED",
            from_status=from_status,
            to_status="RECOVERY_REQUIRED",
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            reason_code="operator_recovery",
            details={
                "request_key": request_key,
                "payload_checksum": checksum,
                "reason_note": reason_note,
                "roster_id": roster_id,
                "before_checksum": _stable_digest(before),
                "applied_checksum": _stable_digest(after),
                "downstream_blocker_count": 0,
            },
            created_at=now,
        )
        self._inject(failure_injector, "after_recovery_claim")

        if before.get("state") == "absent":
            detached = self.conn.execute(
                """
                UPDATE duty_coverage_cases
                SET replacement_roster_id = NULL
                WHERE tenant_id = ? AND id = ? AND status = 'RECOVERY_REQUIRED'
                  AND revision = ? AND replacement_roster_id = ?
                """,
                (
                    self.tenant_id,
                    int(current["id"]),
                    int(current["revision"]) + 1,
                    roster_id,
                ),
            )
            if detached.rowcount != 1:
                raise DutyCoverageError(
                    "coverage_recovery_roster_stale",
                    "Referensi roster berubah sebelum recovery dapat dilakukan.",
                    409,
                )
            deleted = self.conn.execute(
                """
                DELETE FROM employee_rosters
                WHERE id = ? AND tenant_id = ? AND source = 'duty_coverage'
                  AND source_reference = ? AND updated_at IS ?
                """,
                (roster_id, self.tenant_id, str(case_key), after.get("updated_at")),
            )
            if deleted.rowcount != 1:
                raise DutyCoverageError(
                    "coverage_recovery_roster_stale",
                    "Roster hasil apply berubah; recovery otomatis dibatalkan.",
                    409,
                )
            restored_snapshot = {"state": "absent"}
            operation = "delete_inserted_roster"
        else:
            assignments = ", ".join(f"{field} = ?" for field in self._RESTORE_FIELDS)
            values = [before.get(field) for field in self._RESTORE_FIELDS]
            restored = self.conn.execute(
                f"""
                UPDATE employee_rosters SET {assignments}
                WHERE id = ? AND tenant_id = ? AND source = 'duty_coverage'
                  AND source_reference = ? AND updated_at IS ?
                """,
                (*values, roster_id, self.tenant_id, str(case_key), after.get("updated_at")),
            )
            if restored.rowcount != 1:
                raise DutyCoverageError(
                    "coverage_recovery_roster_stale",
                    "Roster hasil apply berubah; exact restore otomatis dibatalkan.",
                    409,
                )
            restored_row = self.conn.execute(
                "SELECT * FROM employee_rosters WHERE id = ? AND tenant_id = ?",
                (roster_id, self.tenant_id),
            ).fetchone()
            restored_snapshot = DutyCoverageApplyService._roster_snapshot(
                _row_dict(restored_row)
            )
            if restored_snapshot != before:
                raise DutyCoverageError(
                    "coverage_recovery_restore_mismatch",
                    "Exact before state tidak dapat dipulihkan; seluruh recovery dibatalkan.",
                    409,
                )
            operation = "restore_replaced_roster"
        self._inject(failure_injector, "after_roster_recovery")

        closed = self.conn.execute(
            """
            UPDATE duty_coverage_cases
            SET status = 'CLOSED', apply_claim_token = NULL,
                revision = revision + 1, updated_by_user_id = ?, updated_at = ?
            WHERE tenant_id = ? AND id = ? AND status = 'RECOVERY_REQUIRED'
              AND revision = ?
            """,
            (
                int(actor_user_id),
                now,
                self.tenant_id,
                int(current["id"]),
                int(current["revision"]) + 1,
            ),
        )
        if closed.rowcount != 1:
            raise DutyCoverageError(
                "coverage_stale_revision",
                "Kasus berubah setelah roster dipulihkan; seluruh recovery dibatalkan.",
                409,
            )
        self.repository._append_event(
            case_id=int(current["id"]),
            event_type="RECOVERY_COMPLETED",
            from_status="RECOVERY_REQUIRED",
            to_status="CLOSED",
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            reason_code="operator_recovery",
            details={
                "request_key": request_key,
                "payload_checksum": checksum,
                "reason_note": reason_note,
                "operation": operation,
                "roster_id": roster_id,
                "restored_checksum": _stable_digest(restored_snapshot),
                "event_history_retained": True,
                "official_calculation_source_changed": False,
                "notification_intent": {
                    "event": "coverage_recovered",
                    "audience": ["coordinator", "replacement_employee", "original_employee"],
                },
            },
            created_at=now,
        )
        self._inject(failure_injector, "after_recovery_event")
        return self._result(case_key)

    def _validated_applied_roster(self, case: dict) -> tuple[dict | None, dict | None]:
        roster_id = int(case.get("replacement_roster_id") or 0)
        after = _parse_json_object(case.get("replacement_after_snapshot_json"))
        before = _parse_json_object(case.get("replacement_before_snapshot_json"))
        if not roster_id or not after or not before:
            return None, self._blocker(
                "coverage_recovery_evidence_missing",
                "Snapshot before/after atau referensi roster tidak lengkap.",
                "Pertahankan histori dan eskalasikan ke operator database; jangan lakukan restore manual.",
            )
        row = self.conn.execute(
            "SELECT * FROM employee_rosters WHERE id = ? AND tenant_id = ? LIMIT 1",
            (roster_id, self.tenant_id),
        ).fetchone()
        roster = _row_dict(row)
        if not roster:
            return None, self._blocker(
                "coverage_recovery_roster_missing",
                "Roster hasil apply tidak ditemukan pada tenant kasus.",
                "Periksa audit event dan lakukan incident handling; jangan membuat roster pengganti baru otomatis.",
            )
        current_snapshot = DutyCoverageApplyService._roster_snapshot(roster)
        if current_snapshot != after:
            return roster, self._blocker(
                "coverage_recovery_roster_stale",
                "Roster hasil apply sudah berubah setelah Duty Coverage diterapkan.",
                "Pertahankan state saat ini dan gunakan correction melalui owner Roster/Attendance.",
            )
        if not (
            str(roster.get("source") or "") == "duty_coverage"
            and str(roster.get("source_reference") or "") == str(case["case_key"])
        ):
            return roster, self._blocker(
                "coverage_recovery_provenance_invalid",
                "Provenance roster tidak lagi menunjuk ke kasus Duty Coverage ini.",
                "Periksa audit event dan tangani sebagai incident data integrity.",
            )
        return roster, None

    def _downstream_blockers(self, case: dict) -> list[dict]:
        employee_id = int(case.get("replacement_employee_id") or 0)
        user_id = int(case.get("replacement_employee_user_id") or 0)
        duty_date = str(case.get("duty_date") or "")
        blockers: list[dict] = []

        if self._exists(
            """
            SELECT 1 FROM attendance_events
            WHERE tenant_id = ? AND work_date = ?
              AND (employee_id = ? OR employee_user_id = ?) LIMIT 1
            """,
            (self.tenant_id, duty_date, employee_id, user_id),
        ) or self._exists(
            """
            SELECT 1 FROM attendance_calculations
            WHERE tenant_id = ? AND work_date = ? AND is_active = 1
              AND (employee_id = ? OR employee_user_id = ?) LIMIT 1
            """,
            (self.tenant_id, duty_date, employee_id, user_id),
        ) or self._exists(
            """
            SELECT 1 FROM attendance
            WHERE date = ? AND employee_id = ?
              AND (tenant_id = ? OR tenant_id IS NULL) LIMIT 1
            """,
            (duty_date, employee_id, self.tenant_id),
        ):
            blockers.append(
                self._blocker(
                    "coverage_recovery_attendance_evidence",
                    "Attendance snapshot atau punch sudah tercatat untuk employee pengganti.",
                    "Jangan ubah roster; gunakan Attendance Correction lalu proses ulang Timesheet melalui owner Attendance.",
                )
            )

        if self._exists(
            """
            SELECT 1 FROM timesheets t
            JOIN timesheet_entries te ON te.timesheet_id = t.id
            WHERE t.tenant_id = ? AND t.is_active = 1 AND te.work_date = ?
              AND (t.employee_id = ? OR t.employee_user_id = ?) LIMIT 1
            """,
            (self.tenant_id, duty_date, employee_id, user_id),
        ):
            blockers.append(
                self._blocker(
                    "coverage_recovery_timesheet_evidence",
                    "Timesheet aktif sudah memuat tanggal duty penggantian.",
                    "Reopen/correct Timesheet melalui owner Timesheet; recovery roster otomatis tetap ditolak.",
                )
            )

        if self._exists(
            """
            SELECT 1 FROM overtime_requests
            WHERE tenant_id = ? AND employee_id = ? AND work_date = ? LIMIT 1
            """,
            (self.tenant_id, employee_id, duty_date),
        ) or self._exists(
            """
            SELECT 1 FROM overtime_period_locks l
            JOIN timesheets t ON t.id = l.timesheet_id
            WHERE l.tenant_id = ? AND l.employee_id = ? AND l.is_active = 1
              AND l.status = 'locked' AND ? BETWEEN l.period_start AND l.period_end
            LIMIT 1
            """,
            (self.tenant_id, employee_id, duty_date),
        ):
            blockers.append(
                self._blocker(
                    "coverage_recovery_overtime_evidence",
                    "Overtime request/calculation atau period lock sudah menyentuh tanggal duty.",
                    "Reopen Overtime period melalui owner Overtime sebelum correction downstream; roster tidak dipulihkan otomatis.",
                )
            )

        if self._exists(
            """
            SELECT 1 FROM payroll p
            JOIN employees e ON e.id = p.employee_id
            WHERE e.tenant_id = ? AND p.employee_id = ?
              AND (
                    (? BETWEEN p.period_start AND p.period_end)
                 OR (p.period_start IS NULL AND substr(?, 1, 7) = p.period)
              )
            LIMIT 1
            """,
            (self.tenant_id, employee_id, duty_date, duty_date),
        ):
            blockers.append(
                self._blocker(
                    "coverage_recovery_payroll_evidence",
                    "Payroll record sudah dibentuk untuk period yang mencakup tanggal duty.",
                    "Gunakan payroll correction/recalculation melalui owner Payroll; jangan mengubah roster historis.",
                )
            )
        return blockers

    def _result(self, case_key: str, *, replayed: bool = False) -> dict:
        case = self.repository.get_case(case_key, include_events=True)
        roster = None
        if case.get("replacement_roster_id"):
            row = self.conn.execute(
                "SELECT * FROM employee_rosters WHERE id = ? AND tenant_id = ?",
                (int(case["replacement_roster_id"]), self.tenant_id),
            ).fetchone()
            roster = _row_dict(row)
        return {
            "case": case,
            "replacement_roster": roster,
            "recovery": {
                "completed": str(case.get("status")) == "CLOSED",
                "exact_before_state_restored": True,
                "event_history_retained": True,
            },
            "idempotent_replay": bool(replayed),
        }

    def _exists(self, sql: str, params: tuple[object, ...]) -> bool:
        return self.conn.execute(sql, params).fetchone() is not None

    @staticmethod
    def _blocker(code: str, message: str, action: str) -> dict:
        return {"code": code, "message": message, "action": action}

    @staticmethod
    def _inject(
        failure_injector: Callable[[str], None] | None,
        step: str,
    ) -> None:
        if failure_injector:
            failure_injector(step)


class DutyCoverageNotificationOutboxService:
    """Durable, tenant-scoped notification delivery with bounded retry."""

    RETRY_MINUTES = (1, 5, 15, 60, 240)

    def __init__(
        self,
        conn: sqlite3.Connection,
        tenant_id: int,
        *,
        now_provider: Callable[[], datetime] | None = None,
    ):
        self.conn = conn
        self.tenant_id = DutyCoverageRepository(conn, tenant_id).tenant_id
        self._now_provider = now_provider or datetime.now

    def enqueue(
        self,
        *,
        case_id: int,
        event_key: str,
        recipients: Iterable[int],
        title: str,
        message: str,
        notification_type: str = "info",
    ) -> dict:
        case = self.conn.execute(
            "SELECT id FROM duty_coverage_cases WHERE id = ? AND tenant_id = ?",
            (int(case_id), self.tenant_id),
        ).fetchone()
        if not case:
            raise DutyCoverageError(
                "coverage_case_not_found", "Kasus notification tidak tersedia.", 404
            )
        normalized_event = re.sub(
            r"[^A-Za-z0-9_.:-]", "_", str(event_key or "")
        )[:160]
        if not normalized_event:
            raise DutyCoverageError(
                "coverage_notification_event_invalid",
                "Event key notification wajib tersedia.",
                422,
            )
        bounded_title = _bounded_note(title, field="Notification title", limit=160)
        bounded_message = _bounded_note(
            message, field="Notification message", limit=1000
        )
        if not bounded_title or not bounded_message:
            raise DutyCoverageError(
                "coverage_notification_payload_invalid",
                "Title dan message notification wajib tersedia.",
                422,
            )
        now = self._now_provider().strftime("%Y-%m-%d %H:%M:%S")
        inserted = 0
        existing = 0
        ids: list[int] = []
        for recipient_id in sorted({int(value) for value in recipients if int(value) > 0}):
            cursor = self.conn.execute(
                """
                INSERT OR IGNORE INTO duty_coverage_notification_outbox(
                    tenant_id, case_id, event_key, recipient_user_id, title,
                    message, notification_type, status, attempt_count,
                    max_attempts, next_attempt_at, created_at, updated_at
                )
                SELECT ?, ?, ?, u.id, ?, ?, ?, 'pending', 0, 5, ?, ?, ?
                FROM users u WHERE u.id = ? AND u.tenant_id = ? AND u.is_active = 1
                """,
                (
                    self.tenant_id,
                    int(case_id),
                    normalized_event,
                    bounded_title,
                    bounded_message,
                    str(notification_type or "info")[:32],
                    now,
                    now,
                    now,
                    recipient_id,
                    self.tenant_id,
                ),
            )
            if cursor.rowcount == 1:
                inserted += 1
            else:
                existing += 1
            row = self.conn.execute(
                """
                SELECT id FROM duty_coverage_notification_outbox
                WHERE tenant_id = ? AND case_id = ? AND event_key = ?
                  AND recipient_user_id = ?
                """,
                (self.tenant_id, int(case_id), normalized_event, recipient_id),
            ).fetchone()
            if row:
                ids.append(int(row["id"] if isinstance(row, sqlite3.Row) else row[0]))
        return {"inserted": inserted, "existing": existing, "outbox_ids": ids}

    def process_due(
        self,
        deliver: Callable[[int, str, str, str], None],
        *,
        limit: int = 100,
        outbox_ids: Iterable[int] | None = None,
    ) -> dict:
        now_dt = self._now_provider()
        now = now_dt.strftime("%Y-%m-%d %H:%M:%S")
        stale_before = (now_dt - timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S")
        recovered = self.conn.execute(
            """
            UPDATE duty_coverage_notification_outbox
            SET status = 'failed', next_attempt_at = ?,
                last_error_code = 'worker_lease_expired', updated_at = ?
            WHERE tenant_id = ? AND status = 'processing' AND updated_at <= ?
              AND attempt_count < max_attempts
            """,
            (now, now, self.tenant_id, stale_before),
        ).rowcount
        self.conn.commit()
        clauses = [
            "tenant_id = ?",
            "status IN ('pending', 'failed')",
            "next_attempt_at <= ?",
            "attempt_count < max_attempts",
        ]
        params: list[object] = [self.tenant_id, now]
        normalized_ids = sorted({int(value) for value in (outbox_ids or []) if int(value) > 0})
        if outbox_ids is not None:
            if not normalized_ids:
                return {"selected": 0, "delivered": 0, "failed": 0, "exhausted": 0, "stale_recovered": recovered}
            placeholders = ",".join("?" for _ in normalized_ids)
            clauses.append(f"id IN ({placeholders})")
            params.extend(normalized_ids)
        params.append(min(max(int(limit or 100), 1), 500))
        rows = self.conn.execute(
            f"""
            SELECT * FROM duty_coverage_notification_outbox
            WHERE {' AND '.join(clauses)} ORDER BY id LIMIT ?
            """,
            tuple(params),
        ).fetchall()
        delivered_count = 0
        failed_count = 0
        exhausted_count = 0
        for raw in rows:
            row = dict(raw)
            claimed = self.conn.execute(
                """
                UPDATE duty_coverage_notification_outbox
                SET status = 'processing', attempt_count = attempt_count + 1,
                    updated_at = ?
                WHERE id = ? AND tenant_id = ?
                  AND status IN ('pending', 'failed')
                  AND attempt_count = ? AND next_attempt_at <= ?
                """,
                (
                    now,
                    int(row["id"]),
                    self.tenant_id,
                    int(row["attempt_count"]),
                    now,
                ),
            )
            self.conn.commit()
            if claimed.rowcount != 1:
                continue
            attempt = int(row["attempt_count"]) + 1
            try:
                deliver(
                    int(row["recipient_user_id"]),
                    str(row["title"]),
                    str(row["message"]),
                    str(row["notification_type"]),
                )
            except Exception as exc:
                failed_count += 1
                exhausted = attempt >= int(row["max_attempts"])
                if exhausted:
                    exhausted_count += 1
                delay_index = min(attempt - 1, len(self.RETRY_MINUTES) - 1)
                next_at = (now_dt + timedelta(minutes=self.RETRY_MINUTES[delay_index])).strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
                self.conn.execute(
                    """
                    UPDATE duty_coverage_notification_outbox
                    SET status = 'failed', next_attempt_at = ?,
                        last_error_code = ?, updated_at = ?
                    WHERE id = ? AND tenant_id = ? AND status = 'processing'
                    """,
                    (
                        next_at,
                        type(exc).__name__[:80],
                        now,
                        int(row["id"]),
                        self.tenant_id,
                    ),
                )
            else:
                delivered_count += 1
                self.conn.execute(
                    """
                    UPDATE duty_coverage_notification_outbox
                    SET status = 'delivered', delivered_at = ?,
                        last_error_code = NULL, updated_at = ?
                    WHERE id = ? AND tenant_id = ? AND status = 'processing'
                    """,
                    (now, now, int(row["id"]), self.tenant_id),
                )
            self.conn.commit()
        return {
            "selected": len(rows),
            "delivered": delivered_count,
            "failed": failed_count,
            "exhausted": exhausted_count,
            "stale_recovered": recovered,
        }


class DutyCoverageOperationsService:
    """Phase 8 tenant-scoped security and operational control plane."""

    STALE_CLAIM_MINUTES = 15
    APPLIED_EVENT_TYPES = {
        "PLANNED_APPLIED",
        "EMERGENCY_APPLIED",
        "ROSTER_CREATED",
        "OFF_DAY_ROSTER_REPLACED",
        "LOCKED_OFF_DAY_ROSTER_REPLACED",
    }
    CONSISTENCY_STATUSES = {
        "APPLIED",
        "EMERGENCY_APPLIED",
        "REVIEW_PENDING",
        "REVIEW_OVERDUE",
        "REVIEWED",
        "REVIEW_REJECTED",
        "RECOVERY_REQUIRED",
    }

    def __init__(
        self,
        conn: sqlite3.Connection,
        tenant_id: int,
        *,
        now_provider: Callable[[], datetime] | None = None,
    ):
        self.conn = conn
        self.repository = DutyCoverageRepository(conn, tenant_id)
        self.tenant_id = self.repository.tenant_id
        self._now_provider = now_provider or datetime.now

    def record_security_denial(
        self,
        *,
        actor_user_id: int,
        actor_role: str,
        denial_code: str,
        route_name: str,
        case_key: object = None,
        site_id: int | None = None,
    ) -> int:
        normalized_code = re.sub(
            r"[^a-z0-9_.-]", "_", str(denial_code or "coverage_denied").lower()
        )[:80]
        normalized_route = re.sub(
            r"[^a-zA-Z0-9_.-]", "_", str(route_name or "unknown")
        )[:120]
        case_digest = (
            _stable_digest({"case_key": str(case_key)}) if case_key else None
        )
        cursor = self.conn.execute(
            """
            INSERT INTO duty_coverage_security_events(
                tenant_id, actor_user_id, actor_role, denial_code, route_name,
                case_key_digest, site_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                self.tenant_id,
                int(actor_user_id),
                str(actor_role or "unknown")[:64],
                normalized_code,
                normalized_route,
                case_digest,
                int(site_id or 0) or None,
                _now_ts(),
            ),
        )
        return int(cursor.lastrowid)

    def snapshot(self, *, site_ids: Iterable[int] | None = None) -> dict:
        site_scope = self._site_scope(site_ids)
        cases = self._cases(site_scope)
        case_ids = [int(case["id"]) for case in cases]
        events = self._events(case_ids)
        security_events = self._security_events(site_scope)
        notification_rows = self._notification_rows(site_scope)
        now = self._now_provider()
        consistency = self.consistency_check(cases=cases)
        stale_claims = [
            self._stale_claim_summary(case, now)
            for case in cases
            if self._is_stale_claim(case, now)
        ]

        mode_counts: dict[str, int] = {}
        status_counts: dict[str, int] = {}
        for case in cases:
            mode = str(case.get("mode") or "unknown")
            status = str(case.get("status") or "UNKNOWN")
            mode_counts[mode] = mode_counts.get(mode, 0) + 1
            status_counts[status] = status_counts.get(status, 0) + 1
        event_counts: dict[str, int] = {}
        for event in events:
            event_type = str(event.get("event_type") or "UNKNOWN")
            event_counts[event_type] = event_counts.get(event_type, 0) + 1
        denial_counts: dict[str, int] = {}
        for event in security_events:
            code = str(event.get("denial_code") or "coverage_denied")
            denial_counts[code] = denial_counts.get(code, 0) + 1

        blocker_counts = {
            code: count
            for code, count in denial_counts.items()
            if code.startswith("coverage_candidate_")
            or code.endswith("_locked")
            or "permission" in code
            or "scope" in code
        }
        for issue in consistency["issues"]:
            for code in issue["codes"]:
                blocker_counts[code] = blocker_counts.get(code, 0) + 1

        alerts: list[dict] = []
        for case in cases:
            due_at = self._parse_timestamp(case.get("review_due_at"))
            if str(case.get("status")) == "REVIEW_OVERDUE" or (
                str(case.get("status")) == "REVIEW_PENDING"
                and due_at is not None
                and now > due_at
            ):
                alerts.append(
                    self._alert(
                        "coverage_review_overdue",
                        "critical",
                        case,
                        "Emergency review melewati SLA 24 jam.",
                    )
                )
        alerts.extend(
            self._alert(
                "coverage_apply_inconsistent",
                "critical",
                issue,
                "Case applied tidak cocok dengan roster canonical.",
            )
            for issue in consistency["issues"]
        )
        alerts.extend(
            self._alert(
                "coverage_apply_claim_stale",
                "warning",
                claim,
                "Apply claim melewati batas aman dan perlu recovery terkontrol.",
            )
            for claim in stale_claims
        )
        recent_denials = sum(
            1
            for item in security_events
            if (self._parse_timestamp(item.get("created_at")) or datetime.min)
            >= now - timedelta(hours=1)
        )
        if recent_denials >= 5:
            alerts.append(
                {
                    "code": "coverage_security_denial_spike",
                    "severity": "critical",
                    "message": "Security denial Duty Coverage meningkat dalam satu jam terakhir.",
                    "count": recent_denials,
                }
            )
        recent_emergency: dict[tuple[int, int], list[dict]] = {}
        for case in cases:
            created_at = self._parse_timestamp(case.get("created_at"))
            if (
                str(case.get("mode")) == "emergency"
                and created_at is not None
                and created_at >= now - timedelta(days=30)
            ):
                key = (
                    int(case.get("absent_employee_id") or 0),
                    int(case.get("site_id") or 0),
                )
                recent_emergency.setdefault(key, []).append(case)
        for repeated in recent_emergency.values():
            if len(repeated) >= 3:
                alerts.append(
                    self._alert(
                        "coverage_repeated_emergency",
                        "warning",
                        repeated[-1],
                        "Employee dan site yang sama memiliki emergency berulang dalam 30 hari.",
                    )
                    | {"count": len(repeated)}
                )
        repeated_notification_failures = [
            row
            for row in notification_rows
            if str(row.get("status")) == "failed"
            and int(row.get("attempt_count") or 0) >= 3
        ]
        for row in repeated_notification_failures:
            alerts.append(
                {
                    "code": "coverage_notification_delivery_repeated_failure",
                    "severity": "critical"
                    if int(row.get("attempt_count") or 0)
                    >= int(row.get("max_attempts") or 5)
                    else "warning",
                    "case_key": row.get("case_key"),
                    "site_id": row.get("site_id"),
                    "message": "Notification Duty Coverage gagal berulang dan perlu pemeriksaan worker/in-app delivery.",
                    "attempt_count": int(row.get("attempt_count") or 0),
                }
            )

        return {
            "generated_at": now.strftime("%Y-%m-%d %H:%M:%S"),
            "scope": {
                "tenant_id": self.tenant_id,
                "site_ids": sorted(site_scope) if site_scope is not None else None,
            },
            "metrics": {
                "cases_total": len(cases),
                "cases_by_mode": mode_counts,
                "cases_by_status": status_counts,
                "events_by_type": event_counts,
                "apply_claims": event_counts.get("APPLY_CLAIMED", 0),
                "apply_success": event_counts.get("PLANNED_APPLIED", 0)
                + event_counts.get("EMERGENCY_APPLIED", 0),
                "apply_failure": status_counts.get("APPLY_FAILED", 0),
                "apply_replay": None,
                "apply_replay_available": False,
                "emergency_count": mode_counts.get("emergency", 0),
                "review_overdue": sum(
                    1 for alert in alerts if alert["code"] == "coverage_review_overdue"
                ),
                "locked_roster_override": sum(
                    1
                    for event in events
                    if bool(
                        _parse_json_object(event.get("details_json")).get(
                            "locked_off_day_override"
                        )
                    )
                ),
                "recovery_count": event_counts.get("RECOVERY_COMPLETED", 0),
                "cancellation_count": event_counts.get("CANCELLED", 0),
                "minutes_to_candidate_selected_avg": self._average_minutes(
                    cases, events, {"CANDIDATE_SELECTED", "CANDIDATE_REPLACED"}
                ),
                "minutes_to_confirmed_avg": self._average_minutes(
                    cases, events, {"CONFIRMATION_RECORDED"}
                ),
                "minutes_to_applied_avg": self._average_minutes(
                    cases, events, {"PLANNED_APPLIED", "EMERGENCY_APPLIED"}
                ),
                "no_candidate_rate": None,
                "no_candidate_rate_available": False,
                "blocker_code_distribution": blocker_counts,
                "security_denials": len(security_events),
                "security_denials_by_code": denial_counts,
                "consistency_issues": len(consistency["issues"]),
                "stale_apply_claims": len(stale_claims),
                "notification_pending": sum(
                    1 for row in notification_rows if row.get("status") == "pending"
                ),
                "notification_failed": sum(
                    1 for row in notification_rows if row.get("status") == "failed"
                ),
                "notification_delivered": sum(
                    1 for row in notification_rows if row.get("status") == "delivered"
                ),
                "notification_retry_exhausted": sum(
                    1
                    for row in notification_rows
                    if row.get("status") == "failed"
                    and int(row.get("attempt_count") or 0)
                    >= int(row.get("max_attempts") or 5)
                ),
            },
            "alerts": alerts,
            "consistency": consistency,
            "stale_apply_claims": stale_claims,
        }

    def consistency_check(self, *, cases: list[dict] | None = None) -> dict:
        rows = cases if cases is not None else self._cases(None)
        issues: list[dict] = []
        checked = 0
        for case in rows:
            if str(case.get("status")) not in self.CONSISTENCY_STATUSES:
                continue
            checked += 1
            roster_id = int(case.get("replacement_roster_id") or 0)
            roster = self.conn.execute(
                "SELECT * FROM employee_rosters WHERE tenant_id = ? AND id = ? LIMIT 1",
                (self.tenant_id, roster_id),
            ).fetchone() if roster_id else None
            codes: list[str] = []
            if not roster:
                codes.append("coverage_applied_roster_missing")
            else:
                roster_dict = dict(roster)
                if str(roster_dict.get("source") or "") != "duty_coverage":
                    codes.append("coverage_roster_source_mismatch")
                if str(roster_dict.get("source_reference") or "") != str(
                    case.get("case_key") or ""
                ):
                    codes.append("coverage_roster_reference_mismatch")
                expected = _parse_json_object(
                    case.get("replacement_after_snapshot_json")
                )
                if expected and DutyCoverageApplyService._roster_snapshot(
                    roster_dict
                ) != expected:
                    codes.append("coverage_roster_after_snapshot_mismatch")
            if codes:
                issues.append(
                    {
                        "case_key": str(case.get("case_key")),
                        "site_id": int(case.get("site_id") or 0),
                        "status": str(case.get("status")),
                        "replacement_roster_id": roster_id or None,
                        "codes": codes,
                    }
                )
        return {"checked": checked, "issues": issues, "ok": not issues}

    def audit_sample(self, case_key: str) -> dict:
        case = self.repository.get_case(case_key, include_events=True)
        events = []
        for row in case.pop("events", []):
            event = dict(row)
            event["details"] = _parse_json_object(event.pop("details_json", "{}"))
            events.append(event)
        return {
            "case": case,
            "events": events,
            "reconstruction": {
                "who": sorted({int(event["actor_user_id"]) for event in events}),
                "when": [event["created_at"] for event in events],
                "why": [
                    event["reason_code"]
                    for event in events
                    if event.get("reason_code")
                ],
                "before": _parse_json_object(case.get("replacement_before_snapshot_json")),
                "after": _parse_json_object(case.get("replacement_after_snapshot_json")),
            },
        }

    def migration_backup_restore_rehearsal(self, *, migration_path: str | Path) -> dict:
        """Apply migration twice and restore a disposable online backup copy."""
        migration = Path(migration_path).resolve()
        if not migration.is_file():
            raise DutyCoverageError(
                "coverage_migration_not_found", "Migration Duty Coverage tidak ditemukan.", 404
            )
        tracked = (
            "duty_coverage_cases",
            "duty_coverage_events",
            "duty_coverage_security_events",
            "duty_coverage_notification_outbox",
            "employee_rosters",
        )
        before = {
            table: int(
                self.conn.execute(
                    f"SELECT COUNT(*) FROM {table} WHERE tenant_id = ?",
                    (self.tenant_id,),
                ).fetchone()[0]
            )
            for table in tracked
        }
        with tempfile.TemporaryDirectory(prefix="duty-coverage-rehearsal-") as directory:
            backup_path = Path(directory) / "migration-backup.sqlite3"
            restored_path = Path(directory) / "restored.sqlite3"
            backup = sqlite3.connect(backup_path)
            try:
                self.conn.backup(backup)
            finally:
                backup.close()
            migrated = sqlite3.connect(backup_path)
            try:
                sql = migration.read_text(encoding="utf-8")
                migrated.executescript(sql)
                migrated.executescript(sql)
                migration_integrity = str(
                    migrated.execute("PRAGMA integrity_check").fetchone()[0]
                )
                migration_fk_errors = len(
                    migrated.execute("PRAGMA foreign_key_check").fetchall()
                )
                restored = sqlite3.connect(restored_path)
                try:
                    migrated.backup(restored)
                finally:
                    restored.close()
            finally:
                migrated.close()
            restored = sqlite3.connect(restored_path)
            try:
                restore_integrity = str(
                    restored.execute("PRAGMA integrity_check").fetchone()[0]
                )
                restore_fk_errors = len(
                    restored.execute("PRAGMA foreign_key_check").fetchall()
                )
                after = {
                    table: int(
                        restored.execute(
                            f"SELECT COUNT(*) FROM {table} WHERE tenant_id = ?",
                            (self.tenant_id,),
                        ).fetchone()[0]
                    )
                    for table in tracked
                }
                required_objects = {
                    str(row[0])
                    for row in restored.execute(
                        """
                        SELECT name FROM sqlite_master
                        WHERE name IN (
                            'duty_coverage_notification_outbox',
                            'idx_duty_coverage_notification_due',
                            'trg_duty_coverage_events_no_update',
                            'trg_duty_coverage_security_events_no_update'
                        )
                        """
                    ).fetchall()
                }
            finally:
                restored.close()
        expected_objects = {
            "duty_coverage_notification_outbox",
            "idx_duty_coverage_notification_due",
            "trg_duty_coverage_events_no_update",
            "trg_duty_coverage_security_events_no_update",
        }
        ok = bool(
            migration_integrity == "ok"
            and migration_fk_errors == 0
            and restore_integrity == "ok"
            and restore_fk_errors == 0
            and before == after
            and required_objects == expected_objects
        )
        return {
            "ok": ok,
            "tenant_id": self.tenant_id,
            "migration_applied_twice": True,
            "migration_integrity_check": migration_integrity,
            "migration_foreign_key_errors": migration_fk_errors,
            "restore_integrity_check": restore_integrity,
            "restore_foreign_key_errors": restore_fk_errors,
            "counts_match": before == after,
            "tenant_row_counts": after,
            "required_objects_present": required_objects == expected_objects,
            "disposable_rehearsal": True,
            "production_environment_proven": False,
        }

    def recover_stale_claim(
        self,
        case_key: str,
        payload: dict,
        *,
        actor_user_id: int,
        actor_role: str,
    ) -> dict:
        if payload.get("explicit_confirmation") is not True:
            raise DutyCoverageError(
                "coverage_stale_claim_confirmation_required",
                "Konfirmasi eksplisit recovery stale apply claim wajib diberikan.",
                422,
            )
        reason_note = _redacted_note(
            payload.get("reason_note"), field="Stale claim recovery reason"
        )
        if not reason_note:
            raise DutyCoverageError(
                "coverage_reason_required", "Alasan recovery stale claim wajib diisi.", 422
            )
        case = self.repository.get_case(case_key)
        if int(case.get("revision") or 0) != int(payload.get("expected_revision") or 0):
            raise DutyCoverageError(
                "coverage_stale_revision",
                "Kasus berubah sejak stale claim diperiksa.",
                409,
            )
        now = self._now_provider()
        if not self._is_stale_claim(case, now):
            raise DutyCoverageError(
                "coverage_apply_claim_not_stale",
                "Apply claim belum stale atau tidak berada pada state yang dapat dipulihkan.",
                409,
            )
        case_id = int(case["id"])
        if case.get("replacement_roster_id") or case.get("applied_at"):
            raise DutyCoverageError(
                "coverage_stale_claim_roster_proof_failed",
                "Recovery ditolak karena case sudah memiliki bukti apply roster.",
                409,
            )
        if self.conn.execute(
            """
            SELECT 1 FROM employee_rosters
            WHERE tenant_id = ? AND source = 'duty_coverage' AND source_reference = ?
            LIMIT 1
            """,
            (self.tenant_id, str(case_key)),
        ).fetchone():
            raise DutyCoverageError(
                "coverage_stale_claim_roster_proof_failed",
                "Recovery ditolak karena roster dengan source reference kasus sudah tersedia.",
                409,
            )
        applied_types = sorted(self.APPLIED_EVENT_TYPES)
        placeholders = ",".join("?" for _ in applied_types)
        if self.conn.execute(
            f"""
            SELECT 1 FROM duty_coverage_events
            WHERE tenant_id = ? AND case_id = ? AND event_type IN ({placeholders})
            LIMIT 1
            """,
            (self.tenant_id, case_id, *applied_types),
        ).fetchone():
            raise DutyCoverageError(
                "coverage_stale_claim_roster_proof_failed",
                "Recovery ditolak karena audit event menunjukkan roster pernah diterapkan.",
                409,
            )
        claim_token = str(case.get("apply_claim_token") or "")
        recovered_at = now.strftime("%Y-%m-%d %H:%M:%S")
        cursor = self.conn.execute(
            """
            UPDATE duty_coverage_cases
            SET apply_claim_token = NULL, apply_claimed_by_user_id = NULL,
                apply_claimed_at = NULL, revision = revision + 1,
                updated_by_user_id = ?, updated_at = ?
            WHERE tenant_id = ? AND id = ? AND revision = ?
              AND apply_claim_token = ? AND replacement_roster_id IS NULL
              AND applied_at IS NULL
            """,
            (
                int(actor_user_id),
                recovered_at,
                self.tenant_id,
                case_id,
                int(case["revision"]),
                claim_token,
            ),
        )
        if cursor.rowcount != 1:
            raise DutyCoverageError(
                "coverage_stale_revision",
                "Apply claim berubah bersamaan dengan recovery.",
                409,
            )
        self.repository._append_event(
            case_id=case_id,
            event_type="STALE_APPLY_CLAIM_RECOVERED",
            from_status=str(case["status"]),
            to_status=str(case["status"]),
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            reason_code="stale_apply_claim",
            details={
                "reason_note": reason_note,
                "claim_token_checksum": _stable_digest(claim_token),
                "claimed_at": case.get("apply_claimed_at"),
                "recovered_at": recovered_at,
                "roster_mutated": False,
                "proof": {
                    "replacement_roster_absent": True,
                    "source_reference_absent": True,
                    "applied_event_absent": True,
                },
            },
            created_at=recovered_at,
        )
        return {
            "case": self.repository.get_case(case_key, include_events=True),
            "roster_mutated": False,
            "stale_claim_recovered": True,
        }

    def _cases(self, site_scope: set[int] | None) -> list[dict]:
        clauses = ["tenant_id = ?"]
        params: list[object] = [self.tenant_id]
        if site_scope is not None:
            if not site_scope:
                return []
            placeholders = ",".join("?" for _ in site_scope)
            clauses.append(f"site_id IN ({placeholders})")
            params.extend(sorted(site_scope))
        return [
            dict(row)
            for row in self.conn.execute(
                f"SELECT * FROM duty_coverage_cases WHERE {' AND '.join(clauses)} ORDER BY id",
                tuple(params),
            ).fetchall()
        ]

    def _events(self, case_ids: list[int]) -> list[dict]:
        if not case_ids:
            return []
        placeholders = ",".join("?" for _ in case_ids)
        return [
            dict(row)
            for row in self.conn.execute(
                f"""
                SELECT * FROM duty_coverage_events
                WHERE tenant_id = ? AND case_id IN ({placeholders}) ORDER BY id
                """,
                (self.tenant_id, *case_ids),
            ).fetchall()
        ]

    def _security_events(self, site_scope: set[int] | None) -> list[dict]:
        clauses = ["tenant_id = ?"]
        params: list[object] = [self.tenant_id]
        if site_scope is not None:
            if not site_scope:
                return []
            placeholders = ",".join("?" for _ in site_scope)
            clauses.append(f"site_id IN ({placeholders})")
            params.extend(sorted(site_scope))
        return [
            dict(row)
            for row in self.conn.execute(
                f"""
                SELECT denial_code, site_id, created_at
                FROM duty_coverage_security_events
                WHERE {' AND '.join(clauses)} ORDER BY id
                """,
                tuple(params),
            ).fetchall()
        ]

    def _notification_rows(self, site_scope: set[int] | None) -> list[dict]:
        clauses = ["o.tenant_id = ?"]
        params: list[object] = [self.tenant_id]
        if site_scope is not None:
            if not site_scope:
                return []
            placeholders = ",".join("?" for _ in site_scope)
            clauses.append(f"c.site_id IN ({placeholders})")
            params.extend(sorted(site_scope))
        return [
            dict(row)
            for row in self.conn.execute(
                f"""
                SELECT o.status, o.attempt_count, o.max_attempts,
                       c.case_key, c.site_id
                FROM duty_coverage_notification_outbox o
                JOIN duty_coverage_cases c
                  ON c.id = o.case_id AND c.tenant_id = o.tenant_id
                WHERE {' AND '.join(clauses)} ORDER BY o.id
                """,
                tuple(params),
            ).fetchall()
        ]

    def _is_stale_claim(self, case: dict, now: datetime) -> bool:
        allowed = {"APPROVED"} if str(case.get("mode")) == "planned" else {"DRAFT", "READY"}
        claimed_at = self._parse_timestamp(case.get("apply_claimed_at"))
        return bool(
            case.get("apply_claim_token")
            and str(case.get("status")) in allowed
            and claimed_at is not None
            and claimed_at <= now - timedelta(minutes=self.STALE_CLAIM_MINUTES)
            and not case.get("applied_at")
        )

    @classmethod
    def _average_minutes(
        cls,
        cases: list[dict],
        events: list[dict],
        target_types: set[str],
    ) -> float | None:
        created_by_case = {
            int(case["id"]): cls._parse_timestamp(case.get("created_at"))
            for case in cases
        }
        first_target: dict[int, datetime] = {}
        for event in events:
            if str(event.get("event_type")) not in target_types:
                continue
            case_id = int(event.get("case_id") or 0)
            occurred_at = cls._parse_timestamp(event.get("created_at"))
            if occurred_at is not None and case_id not in first_target:
                first_target[case_id] = occurred_at
        durations = [
            max((occurred_at - created_by_case[case_id]).total_seconds() / 60, 0.0)
            for case_id, occurred_at in first_target.items()
            if created_by_case.get(case_id) is not None
        ]
        return round(sum(durations) / len(durations), 2) if durations else None

    @staticmethod
    def _stale_claim_summary(case: dict, now: datetime) -> dict:
        claimed_at = DutyCoverageOperationsService._parse_timestamp(
            case.get("apply_claimed_at")
        )
        age_minutes = int((now - claimed_at).total_seconds() // 60) if claimed_at else None
        return {
            "case_key": str(case.get("case_key")),
            "mode": str(case.get("mode")),
            "status": str(case.get("status")),
            "site_id": int(case.get("site_id") or 0),
            "revision": int(case.get("revision") or 0),
            "claimed_at": case.get("apply_claimed_at"),
            "claim_age_minutes": age_minutes,
        }

    @staticmethod
    def _site_scope(site_ids: Iterable[int] | None) -> set[int] | None:
        if site_ids is None:
            return None
        return {int(site_id) for site_id in site_ids if int(site_id) > 0}

    @staticmethod
    def _parse_timestamp(value: object) -> datetime | None:
        try:
            return datetime.fromisoformat(str(value or ""))
        except ValueError:
            return None

    @staticmethod
    def _alert(code: str, severity: str, subject: dict, message: str) -> dict:
        return {
            "code": code,
            "severity": severity,
            "case_key": subject.get("case_key"),
            "site_id": subject.get("site_id"),
            "message": message,
            "details": subject.get("codes") or None,
        }
