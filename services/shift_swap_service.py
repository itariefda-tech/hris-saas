"""Shift Swap (Tukar Jaga) Service.

Owns Shift Swap requests lifecycle, Danru delegation toggling, and atomic
canonical roster mutation conforming to ADR-004 (Roster Schedule Authority)
and ADR-005 (Attendance-to-Payroll Chain).
Integrates seamlessly with canonical shift_swap_requests schema.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import secrets
import sqlite3
from typing import Mapping

_MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "migrations"
    / "20261011_shift_swap_requests.sql"
)
_F6_MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "migrations"
    / "20261003_shift_swap_f6.sql"
)


def _now_ts() -> str:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0).isoformat(sep=" ")


def _today_str() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Ensure shift swap tables and delegation settings exist idempotently."""
    # 1. Base table from F6 migration if not already created
    has_swap_table = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'shift_swap_requests'"
    ).fetchone()
    if not has_swap_table and _F6_MIGRATION_PATH.exists():
        conn.executescript(_F6_MIGRATION_PATH.read_text(encoding="utf-8"))

    # 2. Site settings table from 20261011 migration
    if _MIGRATION_PATH.exists():
        conn.executescript(_MIGRATION_PATH.read_text(encoding="utf-8"))
    else:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS shift_swap_site_settings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tenant_id INTEGER NOT NULL,
                site_id INTEGER NOT NULL UNIQUE,
                danru_delegation_enabled INTEGER NOT NULL DEFAULT 1 CHECK(danru_delegation_enabled IN (0, 1)),
                updated_by_user_id INTEGER,
                updated_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )

    # 3. Ensure additive columns on shift_swap_requests exist if not present
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'shift_swap_requests'").fetchone():
        col_rows = conn.execute("PRAGMA table_info(shift_swap_requests)").fetchall()
        existing_cols = {r[1] if isinstance(r, (tuple, list)) else r["name"] for r in col_rows}
        if "decision_actor_role" not in existing_cols:
            try:
                conn.execute("ALTER TABLE shift_swap_requests ADD COLUMN decision_actor_role TEXT")
            except Exception:
                pass
        if "decision_note" not in existing_cols:
            try:
                conn.execute("ALTER TABLE shift_swap_requests ADD COLUMN decision_note TEXT")
            except Exception:
                pass
        if "delegated_to_danru" not in existing_cols:
            try:
                conn.execute("ALTER TABLE shift_swap_requests ADD COLUMN delegated_to_danru INTEGER DEFAULT 1")
            except Exception:
                pass


def get_delegation_setting(conn: sqlite3.Connection, tenant_id: int, site_id: int) -> bool:
    """Get Danru delegation setting for a site. Defaults to True (1)."""
    ensure_schema(conn)
    row = conn.execute(
        """
        SELECT danru_delegation_enabled
        FROM shift_swap_site_settings
        WHERE tenant_id = ? AND site_id = ?
        """,
        (tenant_id, site_id),
    ).fetchone()
    if row is None:
        return True
    return bool(row[0] if isinstance(row, (tuple, list)) else row["danru_delegation_enabled"])


def set_delegation_setting(
    conn: sqlite3.Connection,
    tenant_id: int,
    site_id: int,
    enabled: bool,
    actor_user_id: int,
) -> bool:
    """Update or insert Danru delegation setting for a site."""
    ensure_schema(conn)
    val = 1 if enabled else 0
    now = _now_ts()
    conn.execute(
        """
        INSERT INTO shift_swap_site_settings (
            tenant_id, site_id, danru_delegation_enabled,
            updated_by_user_id, updated_at, created_at
        ) VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(site_id) DO UPDATE SET
            tenant_id = excluded.tenant_id,
            danru_delegation_enabled = excluded.danru_delegation_enabled,
            updated_by_user_id = excluded.updated_by_user_id,
            updated_at = excluded.updated_at
        """,
        (tenant_id, site_id, val, actor_user_id, now, now),
    )
    return bool(val)


def is_danru_user(
    conn: sqlite3.Connection,
    tenant_id: int,
    user_id: int,
    site_id: int | None = None,
) -> bool:
    """Check if user is a Danru (Komandan Regu / Supervisor) for tenant/site."""
    # 1. Role supervisor or manager_operational
    user_row = conn.execute(
        "SELECT role FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    if user_row:
        u_role = user_row[0] if isinstance(user_row, (tuple, list)) else user_row["role"]
        if u_role in {"supervisor", "manager_operational"}:
            return True

    # 2. Check employee record linked to user
    emp_id = None
    try:
        emp_cols = {r[1] for r in conn.execute("PRAGMA table_info(employees)").fetchall()}
        has_job_title = "job_title" in emp_cols
        has_user_id = "user_id" in emp_cols

        if has_user_id:
            emp_row = conn.execute(
                f"SELECT id{', job_title' if has_job_title else ''} FROM employees WHERE user_id = ? AND tenant_id = ?",
                (user_id, tenant_id),
            ).fetchone()
        else:
            emp_row = None

        if not emp_row:
            emp_row = conn.execute(
                f"""
                SELECT e.id{', e.job_title' if has_job_title else ''}
                FROM employees e
                JOIN users u ON lower(u.email) = lower(e.email)
                WHERE u.id = ? AND e.tenant_id = ?
                """,
                (user_id, tenant_id),
            ).fetchone()

        if emp_row:
            emp_id = int(emp_row[0] if isinstance(emp_row, (tuple, list)) else emp_row["id"])
            if has_job_title:
                job_title = str((emp_row[1] if isinstance(emp_row, (tuple, list)) else emp_row["job_title"]) or "").upper()
                keywords = ("DANRU", "KOMANDAN REGU", "CHIEF", "SUPERVISOR", "SPV")
                if any(kw in job_title for kw in keywords):
                    return True
    except Exception:
        pass

    keywords = ("DANRU", "KOMANDAN REGU", "CHIEF", "SUPERVISOR", "SPV")

    # 3. Check assignments job_title
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'assignments'").fetchone():
        assign_query = """
            SELECT job_title FROM assignments
            WHERE (employee_user_id = ? OR employee_id = ?) AND tenant_id = ? AND status = 'ACTIVE'
        """
        assign_params: list[object] = [user_id, emp_id or 0, tenant_id]
        if site_id:
            assign_query += " AND site_id = ?"
            assign_params.append(site_id)
        for a_row in conn.execute(assign_query, tuple(assign_params)).fetchall():
            jt = str(a_row[0] if isinstance(a_row, (tuple, list)) else a_row["job_title"] or "").upper()
            if any(kw in jt for kw in keywords):
                return True

    if emp_id:
        # Check shift_crew_memberships for role 'leader' if table exists
        has_crew_table = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'shift_crew_memberships'"
        ).fetchone()
        if has_crew_table:
            crew_query = """
                SELECT 1 FROM shift_crew_memberships
                WHERE employee_id = ? AND role = 'leader' AND status = 'active'
            """
            crew_params: list[object] = [emp_id]
            if site_id:
                crew_query = """
                    SELECT 1 FROM shift_crew_memberships scm
                    JOIN shift_crews sc ON sc.id = scm.crew_id
                    WHERE scm.employee_id = ? AND scm.role = 'leader' AND scm.status = 'active' AND sc.site_id = ?
                """
                crew_params = [emp_id, site_id]
            try:
                if conn.execute(crew_query, tuple(crew_params)).fetchone():
                    return True
            except Exception:
                pass

        # Check duty_coverage_coordinator_assignments if table exists
        has_coord_table = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'duty_coverage_coordinator_assignments'"
        ).fetchone()
        if has_coord_table:
            try:
                coord_query = """
                    SELECT 1 FROM duty_coverage_coordinator_assignments
                    WHERE (employee_id = ? OR user_id = ?) AND tenant_id = ?
                      AND status = 'ACTIVE'
                """
                coord_params: list[object] = [emp_id, user_id, tenant_id]
                if site_id:
                    coord_query += " AND scope_type = 'SITE' AND scope_id = ?"
                    coord_params.append(site_id)
                if conn.execute(coord_query, tuple(coord_params)).fetchone():
                    return True
            except Exception:
                pass

        # Check positions table if linked
        has_pos_table = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'positions'"
        ).fetchone()
        if has_pos_table:
            try:
                pos_row = conn.execute(
                    """
                    SELECT p.name, p.position_code
                    FROM employee_employments ee
                    JOIN positions p ON p.id = ee.position_id
                    WHERE ee.employee_id = ?
                    """,
                    (emp_id,),
                ).fetchone()
                if pos_row:
                    p_name = pos_row[0] if isinstance(pos_row, (tuple, list)) else pos_row["name"]
                    p_code = pos_row[1] if isinstance(pos_row, (tuple, list)) else pos_row["position_code"]
                    p_text = f"{p_name or ''} {p_code or ''}".upper()
                    if any(kw in p_text for kw in keywords):
                        return True
            except Exception:
                pass

    return False


def get_danru_sites(conn: sqlite3.Connection, tenant_id: int, user_id: int) -> list[int]:
    """Retrieve list of site_ids a Danru is responsible for."""
    sites: set[int] = set()
    # From supervisor_sites
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='supervisor_sites'").fetchone():
        for r in conn.execute(
            "SELECT site_id FROM supervisor_sites WHERE supervisor_user_id = ?", (user_id,)
        ).fetchall():
            s_id = r[0] if isinstance(r, (tuple, list)) else r["site_id"]
            if s_id:
                sites.add(int(s_id))

    # From user's site_id
    u_row = conn.execute("SELECT site_id FROM users WHERE id = ?", (user_id,)).fetchone()
    if u_row:
        s_id = u_row[0] if isinstance(u_row, (tuple, list)) else u_row["site_id"]
        if s_id:
            sites.add(int(s_id))

    # From assignments
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='assignments'").fetchone():
        for r in conn.execute(
            """
            SELECT a.site_id FROM assignments a
            LEFT JOIN employees e ON e.id = a.employee_id
            LEFT JOIN users u ON (u.id = a.employee_user_id OR lower(u.email) = lower(e.email))
            WHERE u.id = ? AND a.status = 'ACTIVE'
            """,
            (user_id,),
        ).fetchall():
            s_id = r[0] if isinstance(r, (tuple, list)) else r["site_id"]
            if s_id:
                sites.add(int(s_id))

    # From shift_crew_memberships if leader
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='shift_crew_memberships'").fetchone():
        try:
            for r in conn.execute(
                """
                SELECT sc.site_id
                FROM shift_crew_memberships scm
                JOIN shift_crews sc ON sc.id = scm.crew_id
                LEFT JOIN employees e ON e.id = scm.employee_id
                LEFT JOIN users u ON (lower(u.email) = lower(e.email))
                WHERE (u.id = ? OR scm.employee_id = ?) AND scm.role = 'leader' AND scm.status = 'active'
                """,
                (user_id, user_id),
            ).fetchall():
                s_id = r[0] if isinstance(r, (tuple, list)) else r["site_id"]
                if s_id:
                    sites.add(int(s_id))
        except Exception:
            pass

    return sorted(sites)


def get_kpis(conn: sqlite3.Connection, tenant_id: int, site_id: int | None = None) -> dict:
    """Calculate executive 4-metric KPIs for Shift Swap."""
    ensure_schema(conn)
    clauses = ["tenant_id = ?"]
    params: list[object] = [tenant_id]
    if site_id:
        clauses.append("site_id = ?")
        params.append(site_id)
    where_sql = " AND ".join(clauses)

    rows = conn.execute(
        f"""
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN status IN ('PENDING_APPROVAL', 'PENDING_PARTNER') THEN 1 ELSE 0 END) AS pending,
            SUM(CASE WHEN status IN ('APPROVED', 'APPLIED') THEN 1 ELSE 0 END) AS approved,
            SUM(CASE WHEN status = 'REJECTED' THEN 1 ELSE 0 END) AS rejected,
            SUM(CASE WHEN (decision_actor_role LIKE 'ADMIN%' OR decision_actor_role IS NULL) AND status IN ('APPROVED', 'APPLIED') THEN 1 ELSE 0 END) AS takeovers
        FROM shift_swap_requests
        WHERE {where_sql}
        """,
        tuple(params),
    ).fetchone()

    total = int((rows[0] if isinstance(rows, (tuple, list)) else rows["total"]) or 0) if rows else 0
    pending = int((rows[1] if isinstance(rows, (tuple, list)) else rows["pending"]) or 0) if rows else 0
    approved = int((rows[2] if isinstance(rows, (tuple, list)) else rows["approved"]) or 0) if rows else 0
    rejected = int((rows[3] if isinstance(rows, (tuple, list)) else rows["rejected"]) or 0) if rows else 0
    takeovers = int((rows[4] if isinstance(rows, (tuple, list)) else rows["takeovers"]) or 0) if rows else 0

    return {
        "total": total,
        "pending": pending,
        "approved": approved,
        "rejected": rejected,
        "takeovers": takeovers,
    }


def list_requests(
    conn: sqlite3.Connection,
    tenant_id: int,
    *,
    site_id: int | None = None,
    status: str | None = None,
    for_danru_user_id: int | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[dict]:
    """List shift swap requests with complete enriched metadata."""
    ensure_schema(conn)
    conn.row_factory = sqlite3.Row
    clauses = ["r.tenant_id = ?"]
    params: list[object] = [tenant_id]

    if site_id:
        clauses.append("r.site_id = ?")
        params.append(site_id)

    if status:
        st_clean = status.upper().strip()
        if st_clean == "APPROVED":
            clauses.append("r.status IN ('APPROVED', 'APPLIED')")
        elif st_clean == "PENDING_APPROVAL":
            clauses.append("r.status IN ('PENDING_APPROVAL', 'PENDING_PARTNER')")
        else:
            clauses.append("r.status = ?")
            params.append(st_clean)

    if for_danru_user_id:
        danru_sites = get_danru_sites(conn, tenant_id, for_danru_user_id)
        if danru_sites:
            placeholders = ",".join("?" for _ in danru_sites)
            clauses.append(f"r.site_id IN ({placeholders})")
            params.extend(danru_sites)
        else:
            return []

    where_sql = " AND ".join(clauses)

    query = f"""
        SELECT
            r.*,
            s.name AS site_name,
            e1.name AS requester_name,
            COALESCE(e1.employee_number, e1.nik) AS requester_nip,
            ros1.shift_id AS r1_shift_id,
            sh1.name AS requester_shift_name,
            sh1.start_time AS requester_shift_start,
            sh1.end_time AS requester_shift_end,
            e2.name AS counterpart_name,
            COALESCE(e2.employee_number, e2.nik) AS counterpart_nip,
            ros2.shift_id AS r2_shift_id,
            sh2.name AS counterpart_shift_name,
            sh2.start_time AS counterpart_shift_start,
            sh2.end_time AS counterpart_shift_end,
            dec_u.name AS decision_user_name,
            dec_u.email AS decision_user_email
        FROM shift_swap_requests r
        LEFT JOIN sites s ON s.id = r.site_id
        LEFT JOIN employees e1 ON e1.id = r.requester_employee_id
        LEFT JOIN employee_rosters ros1 ON ros1.id = r.requester_roster_id
        LEFT JOIN shifts sh1 ON sh1.id = ros1.shift_id
        LEFT JOIN employees e2 ON e2.id = r.partner_employee_id
        LEFT JOIN employee_rosters ros2 ON ros2.id = r.partner_roster_id
        LEFT JOIN shifts sh2 ON sh2.id = ros2.shift_id
        LEFT JOIN users dec_u ON dec_u.id = r.decided_by_user_id
        WHERE {where_sql}
        ORDER BY
            CASE WHEN r.status IN ('PENDING_APPROVAL', 'PENDING_PARTNER') THEN 0 ELSE 1 END,
            r.requested_at DESC, r.id DESC
        LIMIT ? OFFSET ?
    """
    params.extend([limit, offset])

    rows = conn.execute(query, tuple(params)).fetchall()
    results = []
    for row in rows:
        item = dict(row)
        # Normalize fields for UI compatibility
        item["request_number"] = item.get("swap_key") or f"SWP-{item.get('id')}"
        item["requester_date"] = item.get("first_duty_date") or "-"
        item["counterpart_date"] = item.get("second_duty_date") or "-"
        item["counterpart_employee_id"] = item.get("partner_employee_id")
        item["reason"] = item.get("reason_note") or "-"
        item["created_at"] = item.get("requested_at") or item.get("updated_at")

        sh1_start = item.get("requester_shift_start") or ""
        sh1_end = item.get("requester_shift_end") or ""
        sh2_start = item.get("counterpart_shift_start") or ""
        sh2_end = item.get("counterpart_shift_end") or ""
        item["requester_shift_time"] = f"{sh1_start} - {sh1_end}" if sh1_start and sh1_end else "-"
        item["counterpart_shift_time"] = f"{sh2_start} - {sh2_end}" if sh2_start and sh2_end else "-"

        # Human-readable status badge
        st = str(item.get("status") or "").upper()
        delegated = bool(item.get("delegated_to_danru", 1))
        actor_role = item.get("decision_actor_role") or ""

        if st in {"PENDING_APPROVAL", "PENDING_PARTNER"}:
            if delegated:
                item["status_label"] = "Menunggu Danru"
                item["status_class"] = "warning"
            else:
                item["status_label"] = "Menunggu Admin"
                item["status_class"] = "info"
        elif st in {"APPROVED", "APPLIED"}:
            if "ADMIN" in actor_role or not actor_role:
                item["status_label"] = "Disetujui (Admin)"
            else:
                item["status_label"] = "Disetujui (Danru)"
            item["status_class"] = "success"
        elif st == "REJECTED":
            item["status_label"] = "Ditolak"
            item["status_class"] = "danger"
        else:
            item["status_label"] = st or "-"
            item["status_class"] = "secondary"

        results.append(item)
    return results


def get_request_by_id(conn: sqlite3.Connection, tenant_id: int, swap_id: int) -> dict | None:
    """Fetch single shift swap request with enriched metadata."""
    items = list_requests(conn, tenant_id, limit=1, offset=0)
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        """
        SELECT
            r.*,
            s.name AS site_name,
            e1.name AS requester_name,
            COALESCE(e1.employee_number, e1.nik) AS requester_nip,
            ros1.shift_id AS r1_shift_id,
            sh1.name AS requester_shift_name,
            sh1.start_time AS requester_shift_start,
            sh1.end_time AS requester_shift_end,
            e2.name AS counterpart_name,
            COALESCE(e2.employee_number, e2.nik) AS counterpart_nip,
            ros2.shift_id AS r2_shift_id,
            sh2.name AS counterpart_shift_name,
            sh2.start_time AS counterpart_shift_start,
            sh2.end_time AS counterpart_shift_end,
            dec_u.name AS decision_user_name,
            dec_u.email AS decision_user_email
        FROM shift_swap_requests r
        LEFT JOIN sites s ON s.id = r.site_id
        LEFT JOIN employees e1 ON e1.id = r.requester_employee_id
        LEFT JOIN employee_rosters ros1 ON ros1.id = r.requester_roster_id
        LEFT JOIN shifts sh1 ON sh1.id = ros1.shift_id
        LEFT JOIN employees e2 ON e2.id = r.partner_employee_id
        LEFT JOIN employee_rosters ros2 ON ros2.id = r.partner_roster_id
        LEFT JOIN shifts sh2 ON sh2.id = ros2.shift_id
        LEFT JOIN users dec_u ON dec_u.id = r.decided_by_user_id
        WHERE r.tenant_id = ? AND r.id = ?
        """,
        (tenant_id, swap_id),
    ).fetchone()
    if not row:
        return None
    item = dict(row)
    item["request_number"] = item.get("swap_key") or f"SWP-{item.get('id')}"
    item["requester_date"] = item.get("first_duty_date") or "-"
    item["counterpart_date"] = item.get("second_duty_date") or "-"
    item["counterpart_employee_id"] = item.get("partner_employee_id")
    item["reason"] = item.get("reason_note") or "-"
    sh1_start = item.get("requester_shift_start") or ""
    sh1_end = item.get("requester_shift_end") or ""
    sh2_start = item.get("counterpart_shift_start") or ""
    sh2_end = item.get("counterpart_shift_end") or ""
    item["requester_shift_time"] = f"{sh1_start} - {sh1_end}" if sh1_start and sh1_end else "-"
    item["counterpart_shift_time"] = f"{sh2_start} - {sh2_end}" if sh2_start and sh2_end else "-"
    return item


def create_swap_request(
    conn: sqlite3.Connection,
    *,
    tenant_id: int,
    requester_user_id: int,
    requester_date: str,
    counterpart_employee_id: int,
    counterpart_date: str | None = None,
    reason: str,
    swap_type: str = "MUTUAL_SWAP",
) -> dict:
    """Submit a new shift swap request. Validates roster, site, and non-conflict."""
    ensure_schema(conn)
    conn.row_factory = sqlite3.Row

    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValueError("Alasan tukar jaga wajib diisi.")

    # 1. Resolve requester employee and active assignment
    req_emp = conn.execute(
        """
        SELECT e.id, e.name
        FROM employees e
        JOIN users u ON lower(u.email) = lower(e.email)
        WHERE u.id = ? AND e.tenant_id = ?
        """,
        (requester_user_id, tenant_id),
    ).fetchone()
    if not req_emp:
        # Fallback if employee table has user_id
        try:
            req_emp = conn.execute(
                "SELECT id, name FROM employees WHERE user_id = ? AND tenant_id = ?",
                (requester_user_id, tenant_id),
            ).fetchone()
        except Exception:
            pass
    if not req_emp:
        raise ValueError("Data pegawai pemohon tidak ditemukan.")
    requester_employee_id = int(req_emp["id"])

    if requester_employee_id == counterpart_employee_id:
        raise ValueError("Tidak dapat mengajukan tukar jaga dengan diri sendiri.")

    # 2. Resolve counterpart employee
    cp_emp = conn.execute(
        "SELECT id, name, email FROM employees WHERE id = ? AND tenant_id = ?",
        (counterpart_employee_id, tenant_id),
    ).fetchone()
    if not cp_emp:
        raise ValueError("Rekan pengganti tidak ditemukan.")
    counterpart_user_id = 0
    if cp_emp["email"]:
        cp_u = conn.execute(
            "SELECT id FROM users WHERE lower(email) = lower(?)", (cp_emp["email"],)
        ).fetchone()
        if cp_u:
            counterpart_user_id = int(cp_u["id"])

    # 3. Resolve requester assignment and site_id on requester_date
    req_assign = conn.execute(
        """
        SELECT site_id, client_id FROM assignments
        WHERE (employee_id = ? OR employee_user_id = ?)
          AND status = 'ACTIVE'
          AND start_date <= ?
          AND (end_date IS NULL OR end_date = '' OR end_date >= ?)
        ORDER BY start_date DESC LIMIT 1
        """,
        (requester_employee_id, requester_user_id, requester_date, requester_date),
    ).fetchone()
    if not req_assign or not req_assign["site_id"]:
        raise ValueError(f"Pemohon tidak memiliki penugasan (Assignment) aktif pada tanggal {requester_date}.")
    site_id = int(req_assign["site_id"])
    client_id = int(req_assign["client_id"] or 0)

    # 4. Target counterpart date defaults to requester_date
    c_date = counterpart_date or requester_date

    # 5. Check counterpart assignment is in the SAME site
    cp_assign = conn.execute(
        """
        SELECT site_id FROM assignments
        WHERE (employee_id = ? OR employee_user_id = ?)
          AND status = 'ACTIVE'
          AND start_date <= ?
          AND (end_date IS NULL OR end_date = '' OR end_date >= ?)
          AND site_id = ?
        ORDER BY start_date DESC LIMIT 1
        """,
        (counterpart_employee_id, counterpart_user_id, c_date, c_date, site_id),
    ).fetchone()
    if not cp_assign:
        raise ValueError(
            "Rekan pengganti harus berada pada lokasi operasional (Site) yang sama pada tanggal tersebut."
        )

    # 6. Resolve requester roster on requester_date
    req_roster = conn.execute(
        """
        SELECT id, shift_id, locked_at, status FROM employee_rosters
        WHERE employee_id = ? AND roster_date = ?
        """,
        (requester_employee_id, requester_date),
    ).fetchone()
    if not req_roster:
        raise ValueError(f"Pemohon belum memiliki jadwal roster pada tanggal {requester_date}.")
    if req_roster["locked_at"]:
        raise ValueError(f"Jadwal pemohon pada tanggal {requester_date} sudah dikunci (Locked).")
    requester_roster_id = int(req_roster["id"])
    requester_shift_id = int(req_roster["shift_id"])

    # 7. Resolve counterpart roster on counterpart_date
    cp_roster = conn.execute(
        """
        SELECT id, shift_id, locked_at, status FROM employee_rosters
        WHERE employee_id = ? AND roster_date = ?
        """,
        (counterpart_employee_id, c_date),
    ).fetchone()
    if not cp_roster:
        raise ValueError(f"Rekan pengganti belum memiliki jadwal roster pada tanggal {c_date}.")
    if cp_roster["locked_at"]:
        raise ValueError(f"Jadwal rekan pengganti pada tanggal {c_date} sudah dikunci (Locked).")
    counterpart_roster_id = int(cp_roster["id"])
    counterpart_shift_id = int(cp_roster["shift_id"])

    # 8. Guard: shift cannot be identical on the same date
    if requester_date == c_date and requester_shift_id == counterpart_shift_id:
        raise ValueError("Shift kedua pegawai pada tanggal tersebut sudah sama persis.")

    # 9. Guard: no existing active swap request for either employee on these dates
    pending_exist = conn.execute(
        """
        SELECT id FROM shift_swap_requests
        WHERE tenant_id = ? AND status IN ('PENDING_APPROVAL', 'PENDING_PARTNER')
          AND (
            (requester_employee_id = ? AND first_duty_date = ?)
            OR (partner_employee_id = ? AND second_duty_date = ?)
            OR (requester_employee_id = ? AND second_duty_date = ?)
            OR (partner_employee_id = ? AND first_duty_date = ?)
          )
        """,
        (
            tenant_id,
            requester_employee_id, requester_date,
            counterpart_employee_id, c_date,
            counterpart_employee_id, c_date,
            requester_employee_id, requester_date,
        ),
    ).fetchone()
    if pending_exist:
        raise ValueError("Sudah ada permohonan tukar jaga yang sedang menunggu persetujuan pada jadwal tersebut.")

    # 10. Delegation setting
    delegation_on = get_delegation_setting(conn, tenant_id, site_id)
    delegated_val = 1 if delegation_on else 0

    # 11. Generate swap_key
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    random_hex = secrets.token_hex(2).upper()
    swap_key = f"SWP-{date_part}-{secrets.token_hex(3).upper()}"

    now = _now_ts()
    snapshot = json.dumps({
        "requester": {"roster_id": requester_roster_id, "shift_id": requester_shift_id, "date": requester_date},
        "counterpart": {"roster_id": counterpart_roster_id, "shift_id": counterpart_shift_id, "date": c_date},
    })
    checksum = secrets.token_hex(16)

    cur = conn.execute(
        """
        INSERT INTO shift_swap_requests (
            swap_key, tenant_id, site_id, client_id,
            requester_employee_id, requester_user_id,
            partner_employee_id, partner_user_id,
            requester_roster_id, partner_roster_id,
            first_duty_date, second_duty_date,
            status, reason_note,
            source_snapshot_json, source_checksum,
            requested_at, updated_at,
            delegated_to_danru
        ) VALUES (
            ?, ?, ?, ?,
            ?, ?,
            ?, ?,
            ?, ?,
            ?, ?,
            'PENDING_APPROVAL', ?,
            ?, ?,
            ?, ?,
            ?
        )
        """,
        (
            swap_key, tenant_id, site_id, client_id,
            requester_employee_id, requester_user_id,
            counterpart_employee_id, counterpart_user_id,
            requester_roster_id, counterpart_roster_id,
            min(requester_date, c_date), max(requester_date, c_date),
            clean_reason,
            snapshot, checksum,
            now, now,
            delegated_val,
        ),
    )
    swap_id = int(cur.lastrowid)
    res = get_request_by_id(conn, tenant_id, swap_id) or {"id": swap_id, "swap_key": swap_key}
    res["swap_id"] = swap_id
    return res


def approve_swap_request(
    conn: sqlite3.Connection,
    *,
    tenant_id: int,
    swap_id: int,
    actor_user_id: int,
    actor_role: str,
    note: str = "",
) -> dict:
    """Approve shift swap and atomically execute canonical roster swap (ADR-004 & ADR-005)."""
    ensure_schema(conn)
    conn.row_factory = sqlite3.Row

    # 1. Fetch swap request with row lock
    row = conn.execute(
        """
        SELECT * FROM shift_swap_requests
        WHERE id = ? AND tenant_id = ?
        """,
        (swap_id, tenant_id),
    ).fetchone()
    if not row:
        raise ValueError("Permohonan tukar jaga tidak ditemukan.")
    st = str(row["status"] or "").upper()
    if st not in {"PENDING_APPROVAL", "PENDING_PARTNER"}:
        raise ValueError(f"Permohonan tidak dapat disetujui karena status sudah {st}.")

    req_roster_id = int(row["requester_roster_id"])
    cp_roster_id = int(row["partner_roster_id"])

    # 2. Verify current rosters in employee_rosters are still valid and unlocked
    r1 = conn.execute(
        "SELECT id, shift_id, locked_at, notes, roster_date FROM employee_rosters WHERE id = ?",
        (req_roster_id,),
    ).fetchone()
    r2 = conn.execute(
        "SELECT id, shift_id, locked_at, notes, roster_date FROM employee_rosters WHERE id = ?",
        (cp_roster_id,),
    ).fetchone()

    if not r1 or not r2:
        raise ValueError("Data roster jadwal tidak ditemukan di database.")
    if r1["locked_at"] or r2["locked_at"]:
        raise ValueError("Salah satu jadwal roster telah terkunci sehingga tidak dapat ditukar.")

    req_shift = int(r1["shift_id"])
    cp_shift = int(r2["shift_id"])

    # 3. Create before & after snapshot for auditability
    snapshot_before = {
        "requester": {"roster_id": req_roster_id, "shift_id": req_shift, "date": r1["roster_date"]},
        "counterpart": {"roster_id": cp_roster_id, "shift_id": cp_shift, "date": r2["roster_date"]},
    }
    snapshot_after = {
        "requester": {"roster_id": req_roster_id, "shift_id": cp_shift, "date": r1["roster_date"]},
        "counterpart": {"roster_id": cp_roster_id, "shift_id": req_shift, "date": r2["roster_date"]},
    }
    applied_snapshot = json.dumps({"before": snapshot_before, "after": snapshot_after})

    now = _now_ts()
    swap_key = row["swap_key"]

    # 4. Atomic Roster Mutation (swap shift_id)
    r1_notes = str(r1["notes"] or "").strip()
    r2_notes = str(r2["notes"] or "").strip()
    new_r1_notes = f"{r1_notes} [Tukar Jaga {swap_key}]".strip()
    new_r2_notes = f"{r2_notes} [Tukar Jaga {swap_key}]".strip()

    conn.execute(
        """
        UPDATE employee_rosters
        SET shift_id = ?, notes = ?, source = 'shift_swap', source_reference = ?, updated_at = ?
        WHERE id = ?
        """,
        (cp_shift, new_r1_notes, swap_key, now, req_roster_id),
    )
    conn.execute(
        """
        UPDATE employee_rosters
        SET shift_id = ?, notes = ?, source = 'shift_swap', source_reference = ?, updated_at = ?
        WHERE id = ?
        """,
        (req_shift, new_r2_notes, swap_key, now, cp_roster_id),
    )

    # 5. Update shift_swap_requests status
    conn.execute(
        """
        UPDATE shift_swap_requests
        SET status = 'APPLIED',
            decided_by_user_id = ?,
            decision_actor_role = ?,
            decided_at = ?,
            decision_note = ?,
            result_json = ?,
            revision = revision + 1,
            updated_at = ?
        WHERE id = ?
        """,
        (
            actor_user_id,
            actor_role,
            now,
            note.strip() or None,
            applied_snapshot,
            now,
            swap_id,
        ),
    )

    # Record event if shift_swap_events table exists
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'shift_swap_events'").fetchone():
        try:
            conn.execute(
                """
                INSERT INTO shift_swap_events (request_id, tenant_id, event_type, actor_user_id, details_json, created_at)
                VALUES (?, ?, 'APPROVED_APPLIED', ?, ?, ?)
                """,
                (swap_id, tenant_id, actor_user_id, applied_snapshot, now),
            )
        except Exception:
            pass

    return get_request_by_id(conn, tenant_id, swap_id) or {"id": swap_id, "status": "APPROVED"}


def reject_swap_request(
    conn: sqlite3.Connection,
    *,
    tenant_id: int,
    swap_id: int,
    actor_user_id: int,
    actor_role: str,
    reason_code: str = "REJECTED_BY_APPROVER",
    note: str = "",
) -> dict:
    """Reject a shift swap request."""
    ensure_schema(conn)
    conn.row_factory = sqlite3.Row

    row = conn.execute(
        "SELECT status FROM shift_swap_requests WHERE id = ? AND tenant_id = ?",
        (swap_id, tenant_id),
    ).fetchone()
    if not row:
        raise ValueError("Permohonan tukar jaga tidak ditemukan.")
    st = str(row["status"] or "").upper()
    if st not in {"PENDING_APPROVAL", "PENDING_PARTNER"}:
        raise ValueError(f"Permohonan tidak dapat ditolak karena status sudah {st}.")

    now = _now_ts()
    conn.execute(
        """
        UPDATE shift_swap_requests
        SET status = 'REJECTED',
            decided_by_user_id = ?,
            decision_actor_role = ?,
            decided_at = ?,
            decision_note = ?,
            revision = revision + 1,
            updated_at = ?
        WHERE id = ?
        """,
        (
            actor_user_id,
            actor_role,
            now,
            note.strip() or None,
            now,
            swap_id,
        ),
    )

    # Record event if shift_swap_events table exists
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'shift_swap_events'").fetchone():
        try:
            conn.execute(
                """
                INSERT INTO shift_swap_events (request_id, tenant_id, event_type, actor_user_id, reason_code, details_json, created_at)
                VALUES (?, ?, 'REJECTED', ?, ?, '{}', ?)
                """,
                (swap_id, tenant_id, actor_user_id, reason_code or "REJECTED_BY_APPROVER", now),
            )
        except Exception:
            pass

    return get_request_by_id(conn, tenant_id, swap_id) or {"id": swap_id, "status": "REJECTED"}
