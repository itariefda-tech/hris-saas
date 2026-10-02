"""Read-only field-supervisor relationship preview for Admin Approval Routing."""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Any


class FieldSupervisorDiagnostic:
    """Explain source relationships; never confer an approval permission."""

    def __init__(self, conn: sqlite3.Connection, tenant_id: int):
        self.conn = conn
        self.tenant_id = int(tenant_id)

    @staticmethod
    def _positive_id(value: object, label: str) -> int:
        if isinstance(value, bool):
            raise ValueError(f"{label} tidak valid.")
        try:
            parsed = int(str(value))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{label} tidak valid.") from exc
        if parsed <= 0:
            raise ValueError(f"{label} tidak valid.")
        return parsed

    @staticmethod
    def _date(value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("Tanggal tidak valid.")
        try:
            parsed = date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("Tanggal tidak valid.") from exc
        if parsed.isoformat() != value:
            raise ValueError("Tanggal tidak valid.")
        return value

    def _has_table(self, table: str) -> bool:
        return self.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)
        ).fetchone() is not None

    def sites(self) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            """SELECT id, name FROM sites
               WHERE tenant_id = ? AND COALESCE(is_active, 1) = 1
               ORDER BY name, id""",
            (self.tenant_id,),
        ).fetchall()
        return [dict(row) for row in rows]

    def employees(self, site_id: object, on_date: object) -> list[dict[str, Any]]:
        site_id = self._positive_id(site_id, "Site")
        on_date = self._date(on_date)
        site = self.conn.execute(
            "SELECT id FROM sites WHERE id = ? AND tenant_id = ? AND COALESCE(is_active, 1) = 1",
            (site_id, self.tenant_id),
        ).fetchone()
        if site is None:
            return []
        rows = self.conn.execute(
            """
            SELECT DISTINCT e.id, e.name
            FROM assignments a
            JOIN employees e ON e.id = a.employee_id AND e.tenant_id = ?
                AND COALESCE(e.is_active, 1) = 1 AND e.deleted_at IS NULL
            WHERE a.tenant_id = ? AND a.site_id = ?
              AND upper(COALESCE(a.status, 'ACTIVE')) = 'ACTIVE'
              AND a.start_date <= ? AND (a.end_date IS NULL OR a.end_date >= ?)
            ORDER BY e.name, e.id
            """,
            (self.tenant_id, self.tenant_id, site_id, on_date, on_date),
        ).fetchall()
        return [dict(row) for row in rows]

    def _assignments(self, employee_id: int, on_date: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            """
            SELECT id, employee_id, employee_user_id, site_id, position_id,
                   start_date, end_date
            FROM assignments
            WHERE tenant_id = ? AND employee_id = ?
              AND upper(COALESCE(status, 'ACTIVE')) = 'ACTIVE'
              AND start_date <= ? AND (end_date IS NULL OR end_date >= ?)
            ORDER BY id
            """,
            (self.tenant_id, employee_id, on_date, on_date),
        ).fetchall()
        return [dict(row) for row in rows]

    def _employment_position(self, employee_id: int) -> dict[str, Any] | None:
        row = self.conn.execute(
            """
            SELECT p.id, p.name, p.reports_to_position_id
            FROM employee_employments ee
            JOIN positions p ON p.id = ee.position_id AND p.tenant_id = ?
                AND p.deleted_at IS NULL AND COALESCE(p.is_active, 1) = 1
                AND upper(COALESCE(p.status, 'ACTIVE')) = 'ACTIVE'
            WHERE ee.employee_id = ? AND ee.tenant_id = ? AND ee.deleted_at IS NULL
            """,
            (self.tenant_id, employee_id, self.tenant_id),
        ).fetchone()
        return dict(row) if row else None

    def _lineage(self, position: dict[str, Any]) -> tuple[list[dict[str, Any]], bool]:
        lineage: list[dict[str, Any]] = []
        visited: set[int] = set()
        current: dict[str, Any] | None = position
        while current is not None:
            position_id = int(current["id"])
            if position_id in visited or len(lineage) >= 32:
                return lineage, False
            visited.add(position_id)
            lineage.append({
                "position_id": position_id,
                "name": current["name"],
                "reports_to_position_id": current["reports_to_position_id"],
            })
            parent_id = current["reports_to_position_id"]
            if parent_id is None:
                break
            parent = self.conn.execute(
                """SELECT id, name, reports_to_position_id FROM positions
                   WHERE id = ? AND tenant_id = ? AND deleted_at IS NULL
                     AND COALESCE(is_active, 1) = 1
                     AND upper(COALESCE(status, 'ACTIVE')) = 'ACTIVE'""",
                (parent_id, self.tenant_id),
            ).fetchone()
            if parent is None:
                return lineage, False
            current = dict(parent)
        return lineage, True

    def preview(self, site_id: object, employee_id: object, on_date: object) -> dict[str, Any]:
        site_id = self._positive_id(site_id, "Site")
        employee_id = self._positive_id(employee_id, "Employee")
        on_date = self._date(on_date)
        result: dict[str, Any] = {
            "read_only": True, "date": on_date, "status": "MISSING",
            "site": None, "employee": None, "assignment": None, "crew": None,
            "danru": None, "chief": None, "reports_to_chain": [], "issues": [],
        }
        issues = result["issues"]

        def issue(status: str, source: str, message: str) -> None:
            issues.append({"status": status, "source": source, "message": message})

        site = self.conn.execute(
            """SELECT id, name FROM sites WHERE id = ? AND tenant_id = ?
               AND COALESCE(is_active, 1) = 1""",
            (site_id, self.tenant_id),
        ).fetchone()
        employee = self.conn.execute(
            """SELECT id, name FROM employees WHERE id = ? AND tenant_id = ?
               AND COALESCE(is_active, 1) = 1 AND deleted_at IS NULL""",
            (employee_id, self.tenant_id),
        ).fetchone()
        if site is None or employee is None:
            issue("OUT_OF_SCOPE", "identity", "Site atau Employee tidak tersedia dalam tenant ini.")
            result["status"] = "OUT_OF_SCOPE"
            return result
        result["site"] = dict(site)
        result["employee"] = dict(employee)

        assignments = self._assignments(employee_id, on_date)
        matched = [row for row in assignments if int(row["site_id"] or 0) == site_id]
        if not matched:
            status = "OUT_OF_SCOPE" if assignments else "MISSING"
            issue(status, "assignment", "Employee tidak memiliki Assignment aktif pada Site dan tanggal ini.")
        elif len(assignments) != 1:
            issue("AMBIGUOUS", "assignment", "Lebih dari satu Assignment aktif pada tanggal ini.")
        else:
            result["assignment"] = matched[0]

        requester_position = self._employment_position(employee_id)
        if requester_position is None:
            issue("MISSING", "reports_to", "Position Employment Employee belum tersedia atau tidak aktif.")
        else:
            lineage, valid = self._lineage(requester_position)
            result["reports_to_chain"] = lineage
            if not valid:
                issue("CONFLICT", "reports_to", "Rantai Reports To terputus atau bersiklus.")
            if result["assignment"] and result["assignment"]["position_id"] and int(result["assignment"]["position_id"]) != int(requester_position["id"]):
                issue("CONFLICT", "position", "Position Assignment dan Employment Employee tidak sama.")

        if result["assignment"] and self._has_table("shift_crews") and self._has_table("shift_crew_memberships"):
            memberships = [dict(row) for row in self.conn.execute(
                """
                SELECT m.id AS membership_id, m.crew_id, m.assignment_id,
                       m.effective_from AS member_from, m.effective_to AS member_to,
                       c.name AS crew_name, c.effective_from AS crew_from,
                       c.effective_to AS crew_to
                FROM shift_crew_memberships m
                JOIN shift_crews c ON c.id = m.crew_id AND c.tenant_id = ?
                    AND c.site_id = ? AND c.status = 'active'
                    AND c.effective_from <= ?
                    AND (c.effective_to IS NULL OR c.effective_to >= ?)
                WHERE m.tenant_id = ? AND m.employee_id = ? AND m.status = 'active'
                  AND m.effective_from <= ?
                  AND (m.effective_to IS NULL OR m.effective_to >= ?)
                ORDER BY m.id
                """,
                (self.tenant_id, site_id, on_date, on_date,
                 self.tenant_id, employee_id, on_date, on_date),
            ).fetchall()]
            if not memberships:
                issue("MISSING", "crew", "Employee belum memiliki membership Roster Group efektif.")
            elif len(memberships) != 1:
                issue("AMBIGUOUS", "crew", "Employee memiliki lebih dari satu membership Crew efektif.")
            else:
                member = memberships[0]
                result["crew"] = member
                if int(member["assignment_id"]) != int(result["assignment"]["id"]):
                    issue("CONFLICT", "crew", "Membership Crew menunjuk Assignment yang berbeda.")
                leaders = [dict(row) for row in self.conn.execute(
                    """
                    SELECT m.id AS membership_id, m.employee_id, m.assignment_id,
                           m.effective_from, m.effective_to, e.name,
                           a.employee_user_id AS user_id, a.position_id AS assignment_position_id,
                           u.is_active AS user_active
                    FROM shift_crew_memberships m
                    JOIN employees e ON e.id = m.employee_id AND e.tenant_id = ?
                        AND COALESCE(e.is_active, 1) = 1 AND e.deleted_at IS NULL
                    LEFT JOIN assignments a ON a.id = m.assignment_id
                        AND a.employee_id = m.employee_id AND a.tenant_id = ?
                        AND a.site_id = ? AND upper(COALESCE(a.status, 'ACTIVE')) = 'ACTIVE'
                        AND a.start_date <= ? AND (a.end_date IS NULL OR a.end_date >= ?)
                    LEFT JOIN users u ON u.id = a.employee_user_id AND u.tenant_id = ?
                    WHERE m.tenant_id = ? AND m.crew_id = ? AND m.role = 'leader'
                      AND m.status = 'active' AND m.effective_from <= ?
                      AND (m.effective_to IS NULL OR m.effective_to >= ?)
                    ORDER BY m.id
                    """,
                    (self.tenant_id, self.tenant_id, site_id, on_date, on_date,
                     self.tenant_id, self.tenant_id, member["crew_id"], on_date, on_date),
                ).fetchall()]
                if not leaders:
                    issue("MISSING", "danru", "Crew belum memiliki DANRU efektif.")
                elif len(leaders) != 1:
                    issue("AMBIGUOUS", "danru", "Crew memiliki lebih dari satu DANRU efektif.")
                else:
                    leader = leaders[0]
                    result["danru"] = leader
                    if int(leader["employee_id"]) == employee_id:
                        issue("CONFLICT", "danru", "DANRU tidak dapat meninjau pengajuannya sendiri.")
                    if not leader["user_id"] or not leader["user_active"]:
                        issue("MISSING", "danru", "DANRU tidak memiliki akun dan Assignment aktif yang cocok.")
                    leader_position = self._employment_position(int(leader["employee_id"]))
                    if leader_position is None:
                        issue("MISSING", "reports_to", "Position Employment DANRU belum tersedia atau tidak aktif.")
                    else:
                        leader["position_id"] = int(leader_position["id"])
                        if leader["assignment_position_id"] and int(leader["assignment_position_id"]) != int(leader_position["id"]):
                            issue("CONFLICT", "position", "Position Assignment dan Employment DANRU tidak sama.")
                        chain_ids = [item["position_id"] for item in result["reports_to_chain"]]
                        if requester_position and int(leader_position["id"]) not in chain_ids[1:]:
                            issue("CONFLICT", "reports_to", "Position pemohon tidak Reports To ke Position DANRU.")
        else:
            issue("MISSING", "crew", "Roster Group atau Assignment efektif belum tersedia.")

        if not self._has_table("roster_operational_signatures"):
            issue("MISSING", "chief", "Pengesahan roster Chief belum tersedia.")
        else:
            signature = self.conn.execute(
                """SELECT id, tenant_id, acknowledged_user_id, acknowledged_name,
                          acknowledged_title
                   FROM roster_operational_signatures
                   WHERE site_id = ? AND month_key = ?
                     AND (tenant_id = ? OR tenant_id IS NULL)""",
                (site_id, on_date[:7], self.tenant_id),
            ).fetchone()
            if signature is None or not signature["acknowledged_user_id"]:
                issue("MISSING", "chief", "Chief pada pengesahan roster belum terikat akun Employee.")
            else:
                chief_user_id = int(signature["acknowledged_user_id"])
                candidates = [dict(row) for row in self.conn.execute(
                    """
                    SELECT a.id AS assignment_id, a.employee_id, a.employee_user_id AS user_id,
                           a.position_id AS assignment_position_id,
                           a.start_date, a.end_date, e.name
                    FROM assignments a
                    JOIN users u ON u.id = a.employee_user_id AND u.tenant_id = ?
                        AND COALESCE(u.is_active, 1) = 1
                    JOIN employees e ON e.id = a.employee_id AND e.tenant_id = ?
                        AND COALESCE(e.is_active, 1) = 1 AND e.deleted_at IS NULL
                    WHERE a.tenant_id = ? AND a.employee_user_id = ? AND a.site_id = ?
                      AND upper(COALESCE(a.status, 'ACTIVE')) = 'ACTIVE'
                      AND a.start_date <= ? AND (a.end_date IS NULL OR a.end_date >= ?)
                    ORDER BY a.id
                    """,
                    (self.tenant_id, self.tenant_id, self.tenant_id, chief_user_id,
                     site_id, on_date, on_date),
                ).fetchall()]
                if not candidates:
                    issue("OUT_OF_SCOPE", "chief", "Akun Chief tidak memiliki Assignment aktif pada Site dan tanggal ini.")
                elif len(candidates) != 1:
                    issue("AMBIGUOUS", "chief", "Akun Chief memiliki lebih dari satu Assignment aktif.")
                else:
                    chief = candidates[0]
                    chief["signature_id"] = int(signature["id"])
                    result["chief"] = chief
                    chief_position = self._employment_position(int(chief["employee_id"]))
                    if chief_position is None:
                        issue("MISSING", "reports_to", "Position Employment Chief belum tersedia atau tidak aktif.")
                    else:
                        chief["position_id"] = int(chief_position["id"])
                        if chief["assignment_position_id"] and int(chief["assignment_position_id"]) != int(chief_position["id"]):
                            issue("CONFLICT", "position", "Position Assignment dan Employment Chief tidak sama.")
                        chain_ids = [item["position_id"] for item in result["reports_to_chain"]]
                        leader_id = result["danru"].get("position_id") if result["danru"] else None
                        if leader_id in chain_ids:
                            leader_index = chain_ids.index(leader_id)
                            if int(chief_position["id"]) not in chain_ids[leader_index + 1:]:
                                issue("CONFLICT", "reports_to", "Position DANRU tidak Reports To ke Position Chief.")
                    if result["danru"] and chief["user_id"] == result["danru"]["user_id"]:
                        issue("CONFLICT", "chief", "DANRU dan Chief tidak boleh orang yang sama untuk dua tahap.")

        for status in ("OUT_OF_SCOPE", "AMBIGUOUS", "CONFLICT", "MISSING"):
            if any(item["status"] == status for item in issues):
                result["status"] = status
                break
        else:
            result["status"] = "READY"
        return result
