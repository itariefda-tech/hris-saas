"""Employee initiated two-way duty swap with consent and atomic roster apply."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import secrets
import sqlite3
from typing import Callable, Mapping

from services.approval_routing import (
    ApprovalRoutingError,
    ApprovalRoutingService,
    CoordinatorResponsibilityService,
)
from services.approval_routing.foundation import material_checksum


_MIGRATION = Path(__file__).resolve().parents[1] / "migrations" / "20261003_shift_swap_f6.sql"
_SWAP_FIELDS = (
    "shift_id", "work_mode_policy_id", "work_mode_policy_version_id", "work_mode",
    "work_mode_policy_snapshot", "work_mode_resolution_provenance", "status",
)


class ShiftSwapError(ValueError):
    def __init__(self, code: str, message: str, http_status: int = 409):
        super().__init__(message)
        self.code, self.message, self.http_status = code, message, int(http_status)


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_MIGRATION.read_text(encoding="utf-8"))


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


class ShiftSwapService:
    def __init__(
        self,
        conn: sqlite3.Connection,
        tenant_id: int,
        *,
        feature_enabled: bool,
        clock: Callable[[], datetime] | None = None,
    ):
        self.conn = conn
        self.conn.row_factory = sqlite3.Row
        self.tenant_id = int(tenant_id)
        self.feature_enabled = bool(feature_enabled)
        self.clock = clock or (lambda: datetime.now(timezone.utc).replace(tzinfo=None))
        self.routing = ApprovalRoutingService(conn, tenant_id, feature_enabled=feature_enabled, clock=self.clock)
        self.responsibilities = CoordinatorResponsibilityService(conn, tenant_id, feature_enabled=feature_enabled)

    def _now(self) -> datetime:
        value = self.clock()
        return value.astimezone(timezone.utc).replace(tzinfo=None) if value.tzinfo else value

    def _timestamp(self) -> str:
        return self._now().replace(microsecond=0).isoformat(sep=" ")

    @staticmethod
    def _actor(actor: Mapping[str, object]) -> tuple[int, int]:
        return int(actor.get("user_id") or 0), int(actor.get("employee_id") or 0)

    def _event(self, request_id: int, event_type: str, actor_user_id: int, *, reason_code: str | None = None, details: object = None) -> None:
        self.conn.execute(
            "INSERT INTO shift_swap_events(request_id,tenant_id,event_type,actor_user_id,reason_code,details_json,created_at) VALUES(?,?,?,?,?,?,?)",
            (request_id, self.tenant_id, event_type, actor_user_id, reason_code, _json(details or {}), self._timestamp()),
        )

    def _row(self, swap_key: str) -> dict:
        row = self.conn.execute(
            "SELECT * FROM shift_swap_requests WHERE tenant_id=? AND swap_key=?",
            (self.tenant_id, str(swap_key)),
        ).fetchone()
        if not row:
            raise ShiftSwapError("shift_swap_not_found", "Pengajuan tukar tugas tidak ditemukan.", 404)
        return dict(row)

    def _roster(self, roster_id: int) -> dict:
        row = self.conn.execute(
            """
            SELECT r.*, s.start_time, s.end_time, s.is_overnight, s.is_off_day,
                   s.is_active AS shift_is_active
            FROM employee_rosters r LEFT JOIN shifts s ON s.id=r.shift_id
            WHERE r.id=? AND r.tenant_id=?
            """,
            (int(roster_id), self.tenant_id),
        ).fetchone()
        if not row:
            raise ShiftSwapError("shift_swap_roster_not_found", "Roster terpilih tidak tersedia.", 404)
        return dict(row)

    @staticmethod
    def _interval(row: Mapping[str, object]) -> tuple[datetime, datetime] | None:
        if not row.get("shift_id") or int(row.get("is_off_day") or 0) == 1:
            return None
        try:
            start = datetime.fromisoformat(f"{row['roster_date']} {row['start_time']}")
            end = datetime.fromisoformat(f"{row['roster_date']} {row['end_time']}")
        except (KeyError, TypeError, ValueError):
            return None
        if int(row.get("is_overnight") or 0) == 1 or end <= start:
            end += timedelta(days=1)
        return start, end

    def _affected(self, first: Mapping[str, object], second: Mapping[str, object]) -> list[dict]:
        employee_ids = sorted({int(first["employee_id"]), int(second["employee_id"])})
        dates = sorted({str(first["roster_date"]), str(second["roster_date"])})
        ep = ",".join("?" for _ in employee_ids)
        dp = ",".join("?" for _ in dates)
        rows = self.conn.execute(
            f"""SELECT r.*, s.start_time,s.end_time,s.is_overnight,s.is_off_day,s.is_active AS shift_is_active
                FROM employee_rosters r LEFT JOIN shifts s ON s.id=r.shift_id
                WHERE r.tenant_id=? AND r.employee_id IN ({ep}) AND r.roster_date IN ({dp})
                ORDER BY r.roster_date,r.employee_id""",
            (self.tenant_id, *employee_ids, *dates),
        ).fetchall()
        if len(rows) != len(employee_ids) * len(dates):
            raise ShiftSwapError(
                "shift_swap_roster_pair_incomplete",
                "Kedua Employee harus memiliki roster pada setiap tanggal yang ditukar.",
            )
        return [dict(row) for row in rows]

    def _active_assignment(self, row: Mapping[str, object]) -> None:
        assignment = self.conn.execute(
            """SELECT id,tenant_id,employee_id,employee_user_id,client_id,site_id,status,start_date,end_date
               FROM assignments WHERE id=?""",
            (int(row.get("assignment_id") or 0),),
        ).fetchone()
        duty_date = str(row["roster_date"])
        if (
            not assignment or int(assignment["tenant_id"] or 0) != self.tenant_id
            or int(assignment["employee_id"] or 0) != int(row["employee_id"])
            or int(assignment["employee_user_id"] or 0) != int(row["employee_user_id"])
            or int(assignment["site_id"] or 0) != int(row["site_id"])
            or str(assignment["status"] or "").upper() != "ACTIVE"
            or str(assignment["start_date"] or "") > duty_date
            or (assignment["end_date"] and str(assignment["end_date"]) < duty_date)
        ):
            raise ShiftSwapError("shift_swap_assignment_invalid", "Assignment aktif pada roster tidak lagi valid.")

    def _guard_rows(self, rows: list[dict]) -> None:
        for row in rows:
            if row.get("locked_at"):
                raise ShiftSwapError("shift_swap_roster_locked", "Roster terkunci tidak dapat ditukar.")
            if row.get("published_at") or self.conn.execute(
                "SELECT 1 FROM roster_publication_items WHERE roster_id=? LIMIT 1", (row["id"],)
            ).fetchone():
                raise ShiftSwapError("shift_swap_roster_published", "Roster yang telah dipublikasikan tidak dapat ditukar.")
            if int(row.get("shift_is_active") or 0) != 1:
                raise ShiftSwapError("shift_swap_shift_invalid", "Shift roster tidak aktif.")
            self._active_assignment(row)
            consumed = self.conn.execute(
                """SELECT 1 FROM attendance_events WHERE tenant_id=? AND work_date=?
                   AND (employee_id=? OR employee_user_id=?) LIMIT 1""",
                (self.tenant_id, row["roster_date"], row["employee_id"], row["employee_user_id"]),
            ).fetchone() or self.conn.execute(
                """SELECT 1 FROM attendance_calculations WHERE tenant_id=? AND work_date=? AND is_active=1
                   AND (employee_id=? OR employee_user_id=?) LIMIT 1""",
                (self.tenant_id, row["roster_date"], row["employee_id"], row["employee_user_id"]),
            ).fetchone()
            if consumed:
                raise ShiftSwapError("shift_swap_attendance_consumed", "Roster telah dikonsumsi Attendance.")

    @staticmethod
    def _hypothetical(rows: list[dict]) -> list[dict]:
        grouped: dict[str, list[dict]] = {}
        for row in rows:
            grouped.setdefault(str(row["roster_date"]), []).append(row)
        result = []
        for same_date in grouped.values():
            if len(same_date) != 2:
                raise ShiftSwapError("shift_swap_roster_pair_invalid", "Pasangan roster per tanggal tidak valid.")
            left, right = same_date
            for target, source in ((left, right), (right, left)):
                changed = dict(target)
                for field in _SWAP_FIELDS:
                    changed[field] = source.get(field)
                changed.update({key: source.get(key) for key in ("start_time", "end_time", "is_overnight", "is_off_day", "shift_is_active")})
                result.append(changed)
        return result

    def _schedule_guard(self, changed: list[dict]) -> None:
        by_employee: dict[int, list[tuple[datetime, datetime]]] = {}
        dates = [date.fromisoformat(str(row["roster_date"])) for row in changed]
        low, high = (min(dates) - timedelta(days=1)).isoformat(), (max(dates) + timedelta(days=1)).isoformat()
        changed_ids = {int(row["id"]) for row in changed}
        employee_ids = sorted({int(row["employee_id"]) for row in changed})
        ep = ",".join("?" for _ in employee_ids)
        neighbours = self.conn.execute(
            f"""SELECT r.*,s.start_time,s.end_time,s.is_overnight,s.is_off_day
                FROM employee_rosters r LEFT JOIN shifts s ON s.id=r.shift_id
                WHERE r.tenant_id=? AND r.employee_id IN ({ep}) AND r.roster_date BETWEEN ? AND ?""",
            (self.tenant_id, *employee_ids, low, high),
        ).fetchall()
        combined = changed + [dict(row) for row in neighbours if int(row["id"]) not in changed_ids]
        for row in combined:
            interval = self._interval(row)
            if interval:
                by_employee.setdefault(int(row["employee_id"]), []).append(interval)
        minimum_rest = self._minimum_rest_hours(int(changed[0]["site_id"]), int(changed[0]["client_id"]))
        for intervals in by_employee.values():
            intervals.sort()
            for previous, current in zip(intervals, intervals[1:]):
                if current[0] < previous[1]:
                    raise ShiftSwapError("shift_swap_schedule_overlap", "Hasil pertukaran membuat jadwal bertumpang tindih.")
                if minimum_rest is not None and current[0] - previous[1] < timedelta(hours=minimum_rest):
                    raise ShiftSwapError("shift_swap_minimum_rest", "Hasil pertukaran tidak memenuhi waktu istirahat minimum tenant.")

    def _minimum_rest_hours(self, site_id: int, client_id: int) -> int | None:
        row = self.conn.execute(
            """SELECT minimum_rest_hours,rest_enforcement_mode
               FROM overtime_coverage_compensation_policies
               WHERE tenant_id=? AND status='active' AND effective_from<=?
                 AND (effective_to IS NULL OR effective_to='' OR effective_to>=?)
                 AND (client_id IS NULL OR client_id=?)
                 AND (site_id IS NULL OR site_id=?)
               ORDER BY CASE WHEN site_id IS NOT NULL THEN 3
                             WHEN client_id IS NOT NULL THEN 2 ELSE 1 END DESC,
                        effective_from DESC,id DESC LIMIT 1""",
            (self.tenant_id, self._now().date().isoformat(), self._now().date().isoformat(), client_id, site_id),
        ).fetchone()
        if row and str(row["rest_enforcement_mode"]) == "enforced":
            return int(row["minimum_rest_hours"])
        return None

    def _snapshot(self, rows: list[dict]) -> list[dict]:
        keys = ("id", "employee_id", "employee_user_id", "assignment_id", "client_id", "site_id", "roster_date", *_SWAP_FIELDS, "locked_at", "published_at", "updated_at")
        return [{key: row.get(key) for key in keys} for row in rows]

    def create(self, payload: Mapping[str, object], *, actor: Mapping[str, object]) -> dict:
        user_id, employee_id = self._actor(actor)
        reason = str(payload.get("reason") or "").strip()
        if not user_id or not employee_id or not reason or len(reason) > 1000:
            raise ShiftSwapError("shift_swap_invalid_payload", "Roster dan alasan pengajuan wajib valid.", 422)
        first, second = self._roster(int(payload.get("requester_roster_id") or 0)), self._roster(int(payload.get("partner_roster_id") or 0))
        if int(first["employee_id"]) != employee_id or int(first["employee_user_id"]) != user_id:
            raise ShiftSwapError("shift_swap_scope_denied", "Roster pemohon bukan milik Employee aktif.", 403)
        if int(first["employee_id"]) == int(second["employee_id"]) or int(first["site_id"] or 0) != int(second["site_id"] or 0):
            raise ShiftSwapError("shift_swap_site_scope_invalid", "Pertukaran hanya untuk dua Employee berbeda dalam satu Site.", 422)
        if int(first["client_id"] or 0) != int(second["client_id"] or 0):
            raise ShiftSwapError("shift_swap_site_scope_invalid", "Konteks Client/Site kedua roster harus sama.", 422)
        rows = self._affected(first, second)
        if self._interval(first) is None or self._interval(second) is None:
            raise ShiftSwapError("shift_swap_duty_required", "Kedua pilihan harus berupa Shift tugas aktif.", 422)
        self._guard_rows(rows)
        changed = self._hypothetical(rows)
        self._schedule_guard(changed)
        duty_intervals = [self._interval(row) for row in (first, second)]
        earliest = min(interval[0] for interval in duty_intervals if interval)
        if earliest <= self._now() + timedelta(hours=12):
            raise ShiftSwapError("shift_swap_cutoff_closed", "Batas pengajuan normal 12 jam telah lewat; gunakan Duty Coverage Emergency.")
        active = self.conn.execute(
            """SELECT 1 FROM shift_swap_requests WHERE tenant_id=? AND status IN ('PENDING_PARTNER','PENDING_APPROVAL')
               AND (requester_user_id IN (?,?) OR partner_user_id IN (?,?))
               AND NOT(second_duty_date<? OR first_duty_date>?) LIMIT 1""",
            (self.tenant_id, first["employee_user_id"], second["employee_user_id"], first["employee_user_id"], second["employee_user_id"], min(first["roster_date"], second["roster_date"]), max(first["roster_date"], second["roster_date"])),
        ).fetchone()
        if active:
            raise ShiftSwapError("shift_swap_active_conflict", "Salah satu Employee memiliki pengajuan tukar tugas aktif pada periode ini.")
        snapshot = self._snapshot(rows)
        now, key = self._timestamp(), f"ssw_{secrets.token_urlsafe(18)}"
        cur = self.conn.execute(
            """INSERT INTO shift_swap_requests(
               swap_key,tenant_id,site_id,client_id,requester_employee_id,requester_user_id,
               partner_employee_id,partner_user_id,requester_roster_id,partner_roster_id,
               first_duty_date,second_duty_date,status,reason_note,source_snapshot_json,
               source_checksum,requested_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (key,self.tenant_id,first["site_id"],first["client_id"],first["employee_id"],user_id,
             second["employee_id"],second["employee_user_id"],first["id"],second["id"],
             min(first["roster_date"],second["roster_date"]),max(first["roster_date"],second["roster_date"]),
             "PENDING_PARTNER",reason,_json(snapshot),material_checksum(snapshot),now,now),
        )
        self._event(int(cur.lastrowid), "REQUESTED", user_id, details={"cutoff_hours": 12})
        return self.detail(key, actor=actor)

    def partner_decide(self, swap_key: str, *, accept: bool, actor: Mapping[str, object]) -> dict:
        row = self._row(swap_key)
        user_id, employee_id = self._actor(actor)
        if user_id != int(row["partner_user_id"]) or employee_id != int(row["partner_employee_id"]):
            raise ShiftSwapError("shift_swap_scope_denied", "Hanya Employee pasangan yang dapat memberi persetujuan.", 403)
        if row["status"] != "PENDING_PARTNER":
            raise ShiftSwapError("shift_swap_stale", "Pengajuan sudah berubah. Muat ulang.")
        if not accept:
            self.conn.execute("UPDATE shift_swap_requests SET status='REJECTED',revision=revision+1,decided_at=?,decided_by_user_id=?,updated_at=? WHERE id=? AND status='PENDING_PARTNER'", (self._timestamp(),user_id,self._timestamp(),row["id"]))
            self._event(row["id"], "PARTNER_REJECTED", user_id)
            return self.detail(swap_key, actor=actor)
        source = json.loads(row["source_snapshot_json"])
        current = [self._roster(item["id"]) for item in source]
        self._guard_rows(current)
        current_snapshot = self._snapshot(current)
        if material_checksum(current_snapshot) != row["source_checksum"]:
            raise ShiftSwapError("shift_swap_source_changed", "Roster berubah sejak pengajuan. Buat pengajuan baru.")
        coordinators = []
        for duty_date in sorted({row["first_duty_date"], row["second_duty_date"]}):
            try:
                coordinators.append(int(self.responsibilities.resolve(site_id=row["site_id"], client_id=row["client_id"], on_date=duty_date)["user_id"]))
            except ApprovalRoutingError as exc:
                if exc.code not in {"approval_assignment_required", "approval_assignment_ambiguous"}:
                    raise
                coordinators.append(0)
        coordinator_user_id = coordinators[0] if coordinators and len(set(coordinators)) == 1 else None
        if coordinator_user_id in {int(row["requester_user_id"]), int(row["partner_user_id"])}:
            coordinator_user_id = None
        actor_for_routing = {"user_id": user_id, "tenant_id": self.tenant_id, "role": "employee", "permissions": set()}
        routed = self.routing.create_instance(
            approval_type="shift_swap", domain_reference=row["swap_key"], domain_status="PENDING_APPROVAL",
            domain_revision=int(row["revision"])+1, material_payload={"source_checksum":row["source_checksum"],"participants":[row["requester_employee_id"],row["partner_employee_id"]],"dates":[row["first_duty_date"],row["second_duty_date"]]},
            on_date=row["first_duty_date"], actor=actor_for_routing, requester_user_id=row["requester_user_id"],
            client_id=row["client_id"], site_id=row["site_id"], coordinator_user_id=coordinator_user_id,
        )
        if not routed.get("routed"):
            raise ShiftSwapError("shift_swap_routing_unavailable", "Policy tukar tugas atau penerima fallback pusat belum aktif.")
        task_key = routed["task"]["task_key"]
        changed = self.conn.execute("UPDATE shift_swap_requests SET status='PENDING_APPROVAL',approval_task_key=?,partner_consented_at=?,partner_consented_by_user_id=?,revision=revision+1,updated_at=? WHERE id=? AND status='PENDING_PARTNER'", (task_key,self._timestamp(),user_id,self._timestamp(),row["id"]))
        if changed.rowcount != 1:
            raise ShiftSwapError("shift_swap_stale", "Pengajuan telah berubah.")
        self._event(row["id"], "PARTNER_CONSENTED", user_id, details={"approval_task_key":task_key,"fallback_central":coordinator_user_id is None})
        return self.detail(swap_key, actor=actor)

    def cancel(self, swap_key: str, *, actor: Mapping[str, object]) -> dict:
        row = self._row(swap_key)
        user_id, _ = self._actor(actor)
        if user_id not in {int(row["requester_user_id"]), int(row["partner_user_id"])}:
            raise ShiftSwapError("shift_swap_scope_denied", "Hanya peserta pertukaran yang dapat membatalkan.", 403)
        if row["status"] not in {"PENDING_PARTNER", "PENDING_APPROVAL"}:
            raise ShiftSwapError("shift_swap_reversal_required", "Jadwal yang sudah diterapkan harus dikembalikan melalui pengajuan baru.")
        if row.get("approval_task_key"):
            task = self.routing.repository.task(row["approval_task_key"])
            self.routing.invalidate(row["approval_task_key"], expected_routing_revision=int(task["revision"]), reason_code="PARTICIPANT_CANCELLED", actor={"user_id":user_id,"tenant_id":self.tenant_id,"role":"employee","permissions":set()})
        updated = self.conn.execute("UPDATE shift_swap_requests SET status='CANCELLED',cancelled_at=?,cancelled_by_user_id=?,revision=revision+1,updated_at=? WHERE id=? AND status IN ('PENDING_PARTNER','PENDING_APPROVAL')", (self._timestamp(),user_id,self._timestamp(),row["id"]))
        if updated.rowcount != 1:
            raise ShiftSwapError("shift_swap_stale", "Pengajuan telah berubah.")
        self._event(row["id"], "CANCELLED", user_id)
        return self.detail(swap_key, actor=actor)

    def _apply_decision(self, row: dict, actor_user_id: int, decision: str) -> dict:
        if decision == "REJECT":
            now = self._timestamp()
            self.conn.execute("UPDATE shift_swap_requests SET status='REJECTED',revision=revision+1,decided_at=?,decided_by_user_id=?,updated_at=? WHERE id=? AND status='PENDING_APPROVAL'", (now,actor_user_id,now,row["id"]))
            self._event(row["id"], "APPROVAL_REJECTED", actor_user_id)
        else:
            source = json.loads(row["source_snapshot_json"])
            current = [self._roster(item["id"]) for item in source]
            self._guard_rows(current)
            if material_checksum(self._snapshot(current)) != row["source_checksum"]:
                raise ShiftSwapError("shift_swap_source_changed", "Roster berubah sebelum Apply; tidak ada jadwal yang diubah.")
            changed = self._hypothetical(current)
            self._schedule_guard(changed)
            now = self._timestamp()
            for item in changed:
                values = [item.get(field) for field in _SWAP_FIELDS]
                updated = self.conn.execute(
                    f"UPDATE employee_rosters SET {','.join(field+'=?' for field in _SWAP_FIELDS)},source='shift_swap',source_reference=?,updated_by_user_id=?,updated_at=? WHERE id=? AND tenant_id=? AND locked_at IS NULL AND COALESCE(updated_at,'')=COALESCE(?,'')",
                    (*values,row["swap_key"],actor_user_id,now,item["id"],self.tenant_id,next(source_row.get("updated_at") for source_row in source if int(source_row["id"])==int(item["id"]))),
                )
                if updated.rowcount != 1:
                    raise ShiftSwapError("shift_swap_atomic_conflict", "Roster berubah saat Apply; seluruh perubahan dibatalkan.")
            after = self._snapshot([self._roster(item["id"]) for item in changed])
            result = {"before":source,"after":after,"applied_atomically":True}
            updated = self.conn.execute("UPDATE shift_swap_requests SET status='APPLIED',result_json=?,revision=revision+1,decided_at=?,decided_by_user_id=?,updated_at=? WHERE id=? AND status='PENDING_APPROVAL'", (_json(result),now,actor_user_id,now,row["id"]))
            if updated.rowcount != 1:
                raise ShiftSwapError("shift_swap_stale", "Pengajuan telah diproses actor lain.")
            self._event(row["id"], "APPROVED_APPLIED", actor_user_id, details={"roster_ids":[item["id"] for item in changed]})
        current = self._row(row["swap_key"])
        return {"committed":True,"domain_revision":int(current["revision"]),"material_checksum":material_checksum({"swap_key":current["swap_key"],"status":current["status"],"revision":current["revision"]}),"domain_status":current["status"]}

    def decide(self, swap_key: str, payload: Mapping[str, object], *, actor: Mapping[str, object]) -> dict:
        row = self._row(swap_key)
        if row["status"] != "PENDING_APPROVAL" or not row.get("approval_task_key"):
            raise ShiftSwapError("shift_swap_not_actionable", "Pengajuan tidak menunggu keputusan DANRU/pusat.")
        user_id, _ = self._actor(actor)
        task = self.routing.repository.task(row["approval_task_key"])
        result = self.routing.decide(
            row["approval_task_key"], decision=str(payload.get("decision") or ""),
            expected_routing_revision=int(payload.get("expected_routing_revision") or task["revision"]),
            expected_domain_revision=int(payload.get("expected_domain_revision") or row["revision"]),
            request_key=str(payload.get("request_key") or f"sswd_{secrets.token_urlsafe(16)}"),
            reason_code=payload.get("reason_code"), note=payload.get("note"), actor=actor,
            domain_command=lambda _conn, decision: self._apply_decision(row, user_id, decision),
        )
        return {"approval":result,"shift_swap":self._row(swap_key)}

    def list_for_employee(self, *, actor: Mapping[str, object]) -> list[dict]:
        user_id, _ = self._actor(actor)
        items = [dict(row) for row in self.conn.execute(
            "SELECT * FROM shift_swap_requests WHERE tenant_id=? AND (requester_user_id=? OR partner_user_id=?) ORDER BY id DESC LIMIT 100",
            (self.tenant_id,user_id,user_id),
        ).fetchall()]
        for item in items:
            item["participant_role"] = "REQUESTER" if int(item["requester_user_id"]) == user_id else "PARTNER"
        return items

    def list_for_approver(self, *, actor: Mapping[str, object]) -> list[dict]:
        user_id, _ = self._actor(actor)
        items = [dict(row) for row in self.conn.execute(
            """SELECT s.* FROM shift_swap_requests s JOIN approval_instances i ON i.task_key=s.approval_task_key
               JOIN approval_steps st ON st.instance_id=i.id AND st.sequence=i.current_step_sequence
               WHERE s.tenant_id=? AND s.status='PENDING_APPROVAL' AND i.routing_status IN ('ACTIVE','BLOCKED')
                 AND st.status='PENDING' AND st.assigned_user_id=? ORDER BY s.id""",
            (self.tenant_id,user_id),
        ).fetchall()]
        for item in items:
            item["approval"] = self.routing.repository.task(item["approval_task_key"])
        return items

    def options(self, *, actor: Mapping[str, object]) -> dict:
        user_id, _ = self._actor(actor)
        today, end = self._now().date().isoformat(), (self._now().date()+timedelta(days=31)).isoformat()
        own = [dict(row) for row in self.conn.execute(
            """SELECT r.id,r.employee_id,r.employee_user_id,r.site_id,r.client_id,r.roster_date,r.shift_id,s.code AS shift_code,s.name AS shift_name,s.start_time,s.end_time
               FROM employee_rosters r JOIN shifts s ON s.id=r.shift_id AND s.is_active=1 AND COALESCE(s.is_off_day,0)=0
               WHERE r.tenant_id=? AND r.employee_user_id=? AND r.roster_date BETWEEN ? AND ? AND r.locked_at IS NULL ORDER BY r.roster_date""",
            (self.tenant_id,user_id,today,end),
        ).fetchall()]
        site_ids = sorted({int(row["site_id"]) for row in own if row.get("site_id")})
        partners = []
        if site_ids:
            marks = ",".join("?" for _ in site_ids)
            partners = [dict(row) for row in self.conn.execute(
                f"""SELECT r.id,r.employee_id,r.employee_user_id,r.site_id,r.client_id,r.roster_date,r.shift_id,s.code AS shift_code,s.name AS shift_name,s.start_time,s.end_time,e.name AS employee_name
                    FROM employee_rosters r JOIN shifts s ON s.id=r.shift_id AND s.is_active=1 AND COALESCE(s.is_off_day,0)=0
                    JOIN employees e ON e.id=r.employee_id
                    WHERE r.tenant_id=? AND r.employee_user_id<>? AND r.site_id IN ({marks}) AND r.roster_date BETWEEN ? AND ? AND r.locked_at IS NULL ORDER BY r.roster_date,e.name""",
                (self.tenant_id,user_id,*site_ids,today,end),
            ).fetchall()]
        return {"own_rosters":own,"partner_rosters":partners,"cutoff_hours":12,"same_site_only":True}

    def detail(self, swap_key: str, *, actor: Mapping[str, object]) -> dict:
        row = self._row(swap_key)
        user_id, _ = self._actor(actor)
        authorized = user_id in {int(row["requester_user_id"]), int(row["partner_user_id"])}
        if not authorized and row.get("approval_task_key"):
            task = self.routing.repository.task(row["approval_task_key"])
            step = next((step for step in task["steps"] if int(step["sequence"]) == int(task["current_step_sequence"])), None) if task else None
            authorized = bool(step and int(step["assigned_user_id"] or 0)==user_id)
        if not authorized:
            raise ShiftSwapError("shift_swap_not_found", "Pengajuan tukar tugas tidak ditemukan.", 404)
        row["events"] = [dict(event) for event in self.conn.execute("SELECT event_type,actor_user_id,reason_code,details_json,created_at FROM shift_swap_events WHERE tenant_id=? AND request_id=? ORDER BY id", (self.tenant_id,row["id"])).fetchall()]
        if row.get("approval_task_key"):
            row["approval"] = self.routing.repository.task(row["approval_task_key"])
        return row


__all__ = ["ShiftSwapError", "ShiftSwapService", "ensure_schema"]
