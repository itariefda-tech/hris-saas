"""Read-only Project Workspace projections over canonical domain tables."""

from __future__ import annotations

from datetime import date, timedelta
import calendar
import sqlite3
import logging


logger = logging.getLogger(__name__)


def live_presence_projection(
    conn: sqlite3.Connection, *, tenant_id: int, site_id: int, work_date: str
) -> dict:
    """Unique Employees currently checked in and scheduled Employees yet to arrive.

    This is an operational read model, not an absence/payroll decision. Completed
    attendance, off days and approved leave are not counted as missing check-ins.
    """
    row = conn.execute(
        """
        WITH evidence AS (
            SELECT employee_id,
                   MAX(CASE WHEN lower(event_type) = 'checkin' THEN 1 ELSE 0 END) AS checked_in,
                   MAX(CASE WHEN lower(event_type) = 'checkout' THEN 1 ELSE 0 END) AS checked_out
            FROM attendance_events
            WHERE tenant_id = :tenant AND site_id = :site AND work_date = :day
              AND employee_id IS NOT NULL
              AND lower(COALESCE(event_status, 'raw')) NOT IN ('rejected', 'superseded', 'void')
            GROUP BY employee_id
        ), expected AS (
            SELECT DISTINCT r.employee_id
            FROM employee_rosters r
            JOIN shifts sh ON sh.id = r.shift_id
              AND (sh.tenant_id = r.tenant_id OR sh.tenant_id IS NULL)
            WHERE r.tenant_id = :tenant AND r.site_id = :site AND r.roster_date = :day
              AND r.employee_id IS NOT NULL AND COALESCE(sh.is_off_day, 0) = 0
              AND lower(COALESCE(r.status, 'scheduled')) <> 'cancelled'
              AND NOT EXISTS (
                  SELECT 1 FROM leave_requests l
                  JOIN assignments a ON a.id = l.assignment_id
                  WHERE a.tenant_id = r.tenant_id AND a.site_id = r.site_id
                    AND a.employee_id = r.employee_id
                    AND lower(l.status) = 'approved'
                    AND l.date_from <= :day AND l.date_to >= :day
              )
        )
        SELECT (SELECT COUNT(*) FROM evidence WHERE checked_in = 1 AND checked_out = 0) AS present,
               (SELECT COUNT(*) FROM expected x WHERE NOT EXISTS (
                   SELECT 1 FROM evidence e WHERE e.employee_id = x.employee_id AND e.checked_in = 1
               )) AS not_arrived
        """,
        {"tenant": tenant_id, "site": site_id, "day": work_date},
    ).fetchone()
    return {"work_date": work_date, "present": int(row[0]), "not_arrived": int(row[1])}


def workforce_projection(
    conn: sqlite3.Connection,
    *,
    tenant_id: int,
    site_id: int,
    on_date: str | None = None,
) -> list[dict]:
    effective_date = on_date or date.today().isoformat()
    contract_columns = {
        str(row[1]) for row in conn.execute("PRAGMA table_info(employee_contracts)").fetchall()
    }
    contract_scope = ["0"]
    if {"assignment_id", "tenant_id"}.issubset(contract_columns):
        contract_scope = [
            "ec2.employee_id = a.employee_id",
            "ec2.assignment_id = a.id",
            "ec2.tenant_id = a.tenant_id",
        ]
    contract_scope_sql = "\n              AND ".join(contract_scope)
    rows = conn.execute(
        f"""
        SELECT
            a.id AS assignment_id,
            a.employee_id,
            a.position_id AS position_id,
            COALESCE(NULLIF(e.full_name, ''), NULLIF(e.name, ''), NULLIF(u.name, ''), '-') AS employee_name,
            COALESCE(NULLIF(ee.employee_number, ''), NULLIF(e.employee_number, ''), NULLIF(e.nik, ''), '-') AS employee_number,
            COALESCE(NULLIF(p.name, ''), NULLIF(a.job_title, ''), '-') AS position_name,
            a.start_date,
            a.end_date,
            a.status AS assignment_status,
            ec.id AS contract_id,
            ec.contract_status,
            ec.end_date AS contract_end_date
        FROM assignments a
        JOIN sites s ON s.id = a.site_id AND s.tenant_id = a.tenant_id
        LEFT JOIN clients c ON c.id = s.client_id AND c.tenant_id = a.tenant_id
        LEFT JOIN users u ON u.id = a.employee_user_id AND u.tenant_id = a.tenant_id
        LEFT JOIN employees e ON e.id = a.employee_id AND e.tenant_id = a.tenant_id
        LEFT JOIN employee_employments ee
          ON ee.employee_id = e.id AND ee.deleted_at IS NULL
        LEFT JOIN positions p
          ON p.id = a.position_id AND p.tenant_id = a.tenant_id
        LEFT JOIN employee_contracts ec ON ec.id = (
            SELECT ec2.id
            FROM employee_contracts ec2
            WHERE {contract_scope_sql}
              AND ec2.deleted_at IS NULL
              AND upper(ec2.contract_type) = 'PKWT'
            ORDER BY
              CASE WHEN upper(ec2.contract_status) IN ('ACTIVE', 'EXPIRING') THEN 0 ELSE 1 END,
              ec2.end_date DESC,
              ec2.id DESC
            LIMIT 1
        )
        WHERE a.tenant_id = ?
          AND a.site_id = ?
          AND (s.client_id IS NULL OR c.id IS NOT NULL)
          AND (a.employee_user_id IS NULL OR u.id IS NOT NULL)
          AND (a.employee_id IS NULL OR e.id IS NOT NULL)
          AND upper(a.status) = 'ACTIVE'
          AND date(a.start_date) <= date(?)
          AND date(COALESCE(NULLIF(a.end_date, ''), '9999-12-31')) >= date(?)
        ORDER BY employee_name, a.id
        """,
        (int(tenant_id), int(site_id), effective_date, effective_date),
    ).fetchall()
    return [dict(row) for row in rows]


def position_projection(workforce: list[dict]) -> list[dict]:
    counts: dict[str, int] = {}
    for item in workforce:
        name = str(item.get("position_name") or "-")
        counts[name] = counts.get(name, 0) + 1
    return [
        {"name": name, "active_manpower": count}
        for name, count in sorted(counts.items(), key=lambda value: value[0].lower())
    ]


def overview_projection(
    context,
    workforce: list[dict],
    conn: sqlite3.Connection | None = None,
    on_date: str | None = None,
) -> dict:
    modules = set(getattr(context, "allowed_modules", ()))
    can_attendance = "attendance" in modules
    can_work_time = "work_time" in modules
    can_workforce = "workforce" in modules
    effective_date = on_date or date.today().isoformat()
    try:
        curr_date = date.fromisoformat(effective_date)
    except Exception:
        curr_date = date.today()
        effective_date = curr_date.isoformat()

    thirty_days_later = (curr_date + timedelta(days=30)).isoformat()
    month_start = curr_date.replace(day=1).isoformat()
    last_day = calendar.monthrange(curr_date.year, curr_date.month)[1]
    month_end = curr_date.replace(day=last_day).isoformat()

    active_contracts = sum(
        1 for item in workforce if str(item.get("contract_status") or "").upper() in {"ACTIVE", "EXPIRING"}
    )
    pkwt_expiring_count = sum(
        1 for item in workforce
        if item.get("contract_end_date")
        and effective_date <= str(item["contract_end_date"]) <= thirty_days_later
        and str(item.get("contract_status") or "").upper() in {"ACTIVE", "EXPIRING"}
    )
    project_profile_ready = bool(getattr(context, "site_name", None) and getattr(context, "client_id", None))
    workforce_ready = bool(workforce)

    present_today = 0
    late_today = 0
    not_arrived_today = 0
    leave_today = 0
    total_overtime_minutes = 0
    turnover_rate = 0.0
    attendance_trend = []
    recent_activities = []
    operational_alerts = []
    unavailable_metrics = []

    def unavailable(metric, exc):
        unavailable_metrics.append(metric)
        # Never include SQL, names, parameters, or exception messages in diagnostics.
        logger.warning("project_overview_unavailable metric=%s error_type=%s", metric, type(exc).__name__)

    if conn is not None and getattr(context, "tenant_id", None) and getattr(context, "site_id", None):
        t_id = int(context.tenant_id)
        s_id = int(context.site_id)

        if can_attendance:
            # 1. Live presence is not a finalized absence decision.
            try:
                presence = live_presence_projection(conn, tenant_id=t_id, site_id=s_id, work_date=effective_date)
                checkin_row = conn.execute(
                    """
                    SELECT COUNT(DISTINCT employee_id)
                    FROM attendance_events
                    WHERE tenant_id = ? AND site_id = ? AND work_date = ?
                      AND lower(event_type) = 'checkin'
                      AND lower(COALESCE(event_status, 'raw')) NOT IN ('rejected', 'superseded', 'void')
                    """,
                    (t_id, s_id, effective_date),
                ).fetchone()
                checkin_count = int(checkin_row[0]) if checkin_row else 0
                present_today = max(checkin_count, int(presence.get("present") or 0))
                not_arrived_today = int(presence.get("not_arrived") or 0)
            except Exception as exc:
                unavailable("presence", exc)
                present_today = not_arrived_today = None

        if can_attendance:
            # 2. Terlambat Hari Ini
            try:
                late_row = conn.execute(
                    """
                    SELECT COUNT(DISTINCT employee_id)
                    FROM attendance_calculations
                    WHERE tenant_id = ? AND site_id = ? AND work_date = ?
                      AND late_minutes > 0
                      AND COALESCE(is_active, 1) = 1
                    """,
                    (t_id, s_id, effective_date),
                ).fetchone()
                late_today = int(late_row[0]) if late_row else 0
            except Exception as exc:
                unavailable("late", exc)
                late_today = None

        if can_attendance:
            # 3. Cuti / Izin Hari Ini
            try:
                leave_row = conn.execute(
                    """
                    SELECT COUNT(DISTINCT l.employee_id)
                    FROM leave_requests l
                    JOIN assignments a ON a.id = l.assignment_id AND a.tenant_id = ? AND a.site_id = ?
                    WHERE lower(l.status) = 'approved'
                      AND l.date_from <= ? AND l.date_to >= ?
                    """,
                    (t_id, s_id, effective_date, effective_date),
                ).fetchone()
                leave_today = int(leave_row[0]) if leave_row else 0
            except Exception as exc:
                unavailable("leave", exc)
                leave_today = None

        if can_work_time:
            # 4. Total Lembur Bulan Berjalan
            try:
                ot_row = conn.execute(
                    """
                    SELECT COALESCE(SUM(requested_minutes), 0)
                    FROM overtime_requests
                    WHERE tenant_id = ? AND site_id = ?
                      AND work_date BETWEEN ? AND ?
                      AND lower(status) NOT IN ('rejected', 'cancelled', 'draft')
                    """,
                    (t_id, s_id, month_start, month_end),
                ).fetchone()
                total_overtime_minutes = int(ot_row[0]) if ot_row else 0
            except Exception as exc:
                unavailable("overtime", exc)
                total_overtime_minutes = None

        if can_workforce:
            # 5. Turnover Rate Bulan Berjalan
            try:
                ended_row = conn.execute(
                    """
                    SELECT COUNT(DISTINCT employee_id)
                    FROM assignments
                    WHERE tenant_id = ? AND site_id = ?
                      AND upper(COALESCE(status, '')) IN ('RESIGNED', 'TERMINATED', 'COMPLETED', 'ENDED')
                      AND date(end_date) BETWEEN date(?) AND date(?)
                    """,
                    (t_id, s_id, month_start, month_end),
                ).fetchone()
                ended_count = int(ended_row[0]) if ended_row else 0
                denom = len(workforce) + ended_count
                turnover_rate = round((ended_count / denom) * 100, 1) if denom > 0 else 0.0
            except Exception as exc:
                unavailable("turnover", exc)
                turnover_rate = None

        if can_attendance:
            # 6. Tren Kehadiran 7 Hari Terakhir
            try:
                seven_days_ago = (curr_date - timedelta(days=6)).isoformat()
                trend_rows = conn.execute(
                    """
                    SELECT work_date, COUNT(DISTINCT employee_id) AS checkins
                    FROM attendance_events
                    WHERE tenant_id = ? AND site_id = ?
                      AND work_date BETWEEN ? AND ?
                      AND lower(event_type) = 'checkin'
                      AND lower(COALESCE(event_status, 'raw')) NOT IN ('rejected', 'superseded', 'void')
                    GROUP BY work_date
                    """,
                    (t_id, s_id, seven_days_ago, effective_date),
                ).fetchall()
                trend_map = {row[0]: int(row[1]) for row in trend_rows}

                roster_rows = conn.execute(
                    """
                    SELECT roster_date, COUNT(DISTINCT employee_id) AS scheduled
                    FROM employee_rosters
                    WHERE tenant_id = ? AND site_id = ?
                      AND roster_date BETWEEN ? AND ?
                      AND lower(COALESCE(status, 'scheduled')) <> 'cancelled'
                    GROUP BY roster_date
                    """,
                    (t_id, s_id, seven_days_ago, effective_date),
                ).fetchall()
                roster_map = {row[0]: int(row[1]) for row in roster_rows}

                id_day_names = ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"]
                for offset in range(6, -1, -1):
                    day_obj = curr_date - timedelta(days=offset)
                    day_iso = day_obj.isoformat()
                    c_val = trend_map.get(day_iso, 0)
                    s_val = roster_map.get(day_iso, 0)
                    rate = round((c_val / s_val) * 100) if s_val > 0 else (100 if c_val > 0 else 0)
                    attendance_trend.append({
                        "date": day_iso,
                        "day_name": id_day_names[day_obj.weekday()],
                        "day_number": day_obj.strftime("%d/%m"),
                        "checkins": c_val,
                        "scheduled": s_val,
                        "rate": min(rate, 100),
                    })
            except Exception as exc:
                unavailable("trend", exc)
                attendance_trend = []

        if can_attendance:
            # 7. Recent Live Activities (from attendance_events)
            try:
                recent_rows = conn.execute(
                    """
                    SELECT ev.id, ev.work_date, ev.event_time, ev.event_type, ev.event_status,
                           COALESCE(NULLIF(e.full_name, ''), NULLIF(e.name, ''), NULLIF(u.name, ''), '-') AS employee_name
                    FROM attendance_events ev
                    LEFT JOIN employees e ON e.id = ev.employee_id AND e.tenant_id = ev.tenant_id
                    LEFT JOIN users u ON u.id = ev.employee_user_id AND u.tenant_id = ev.tenant_id
                    WHERE ev.tenant_id = ? AND ev.site_id = ?
                      AND lower(COALESCE(ev.event_status, 'raw')) NOT IN ('rejected', 'superseded', 'void')
                    ORDER BY ev.work_date DESC, ev.event_time DESC, ev.id DESC
                    LIMIT 5
                    """,
                    (t_id, s_id),
                ).fetchall()
                recent_activities = [dict(r) for r in recent_rows]
            except Exception as exc:
                unavailable("activities", exc)
                recent_activities = []

        # 8. Operational Alerts & Exceptions
        try:
            if pkwt_expiring_count > 0:
                operational_alerts.append({
                    "title": "PKWT Expiring",
                    "message": f"{pkwt_expiring_count} kontrak PKWT berakhir dalam 30 hari ke depan.",
                    "severity": "warning",
                })

            if workforce and "scheduling" in modules:
                scheduled_today_row = conn.execute(
                    """
                    SELECT COUNT(DISTINCT employee_id)
                    FROM employee_rosters
                    WHERE tenant_id = ? AND site_id = ? AND roster_date = ?
                      AND lower(COALESCE(status, 'scheduled')) <> 'cancelled'
                    """,
                    (t_id, s_id, effective_date),
                ).fetchone()
                sched_count = int(scheduled_today_row[0]) if scheduled_today_row else 0
                missing_sched = max(0, len(workforce) - sched_count)
                if missing_sched > 0:
                    operational_alerts.append({
                        "title": "Schedule Notice",
                        "message": f"{missing_sched} karyawan aktif belum terdaftar di roster hari ini.",
                        "severity": "warning",
                    })

            if can_attendance:
                pending_leave_row = conn.execute(
                    """
                    SELECT COUNT(*)
                    FROM leave_requests l
                    JOIN assignments a ON a.id = l.assignment_id AND a.tenant_id = ? AND a.site_id = ?
                    WHERE lower(l.status) = 'pending'
                    """,
                    (t_id, s_id),
                ).fetchone()
                pending_leave = int(pending_leave_row[0]) if pending_leave_row else 0
                if pending_leave > 0:
                    operational_alerts.append({
                        "title": "Leave Approval",
                        "message": f"{pending_leave} pengajuan cuti/izin menunggu review.",
                        "severity": "info",
                    })
            if can_work_time:
                pending_ot_row = conn.execute(
                    """
                    SELECT COUNT(*)
                    FROM overtime_requests
                    WHERE tenant_id = ? AND site_id = ?
                      AND lower(status) IN ('draft', 'submitted')
                    """,
                    (t_id, s_id),
                ).fetchone()
                pending_ot = int(pending_ot_row[0]) if pending_ot_row else 0
                if pending_ot > 0:
                    operational_alerts.append({
                        "title": "Overtime Review",
                        "message": f"{pending_ot} pengajuan lembur menunggu verifikasi.",
                        "severity": "info",
                    })
        except Exception as exc:
            unavailable("alerts", exc)
            operational_alerts = []

    ot_hours = (total_overtime_minutes or 0) // 60
    ot_rem_minutes = (total_overtime_minutes or 0) % 60
    if ot_hours > 0 and ot_rem_minutes > 0:
        overtime_display = f"{ot_hours}h {ot_rem_minutes}m"
    elif ot_hours > 0:
        overtime_display = f"{ot_hours}h"
    else:
        overtime_display = f"{total_overtime_minutes}m" if (total_overtime_minutes or 0) > 0 else "0h"

    return {
        "work_date": effective_date,
        "unavailable_metrics": unavailable_metrics,
        "status": "UNAVAILABLE" if unavailable_metrics else "AVAILABLE",
        "active_manpower": len(workforce),
        "active_pkwt": active_contracts,
        "pkwt_expiring_count": pkwt_expiring_count,
        "present_today": present_today,
        "late_today": late_today,
        "not_arrived_today": not_arrived_today,
        "leave_today": leave_today,
        "total_overtime_minutes": total_overtime_minutes,
        "overtime_display": overtime_display if total_overtime_minutes is not None else None,
        "turnover_rate": turnover_rate,
        "turnover_rate_display": f"{turnover_rate:.1f}%" if turnover_rate is not None else None,
        "attendance_trend": attendance_trend,
        "recent_activities": recent_activities,
        "operational_alerts": operational_alerts,
        "project_profile": "READY" if project_profile_ready else "NEEDS_ATTENTION",
        "workforce": "READY" if workforce_ready else "NOT_CONFIGURED",
        "scheduling": "NEEDS_ATTENTION" if workforce_ready else "BLOCKED",
        "attendance": "NEEDS_ATTENTION" if workforce_ready else "BLOCKED",
        "work_time": "BLOCKED",
        "payroll": "BLOCKED",
    }


def scheduling_projection(
    conn: sqlite3.Connection,
    *,
    tenant_id: int,
    site_id: int,
    client_id: int | None,
    date_from: str,
    date_to: str,
) -> dict:
    roster = dict(
        conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                COUNT(DISTINCT employee_id) AS employees,
                SUM(CASE WHEN locked_at IS NOT NULL THEN 1 ELSE 0 END) AS locked,
                SUM(CASE WHEN lower(COALESCE(status, 'scheduled')) = 'cancelled' THEN 1 ELSE 0 END) AS cancelled
            FROM employee_rosters
            WHERE tenant_id = ? AND site_id = ? AND roster_date BETWEEN ? AND ?
            """,
            (tenant_id, site_id, date_from, date_to),
        ).fetchone()
    )
    shift_row = conn.execute(
        """
        SELECT COUNT(*) AS total
        FROM shifts
        WHERE tenant_id = ?
          AND COALESCE(is_active, 1) = 1
          AND (
                (upper(COALESCE(scope_type, '')) = 'SITE' AND site_id = ?)
             OR (upper(COALESCE(scope_type, '')) = 'CLIENT' AND client_id = ?)
          )
        """,
        (tenant_id, site_id, client_id),
    ).fetchone()
    publication = conn.execute(
        """
        SELECT publication_key, date_from, date_to, roster_count, published_at
        FROM roster_publications p
        WHERE p.tenant_id = ? AND p.status = 'PUBLISHED'
          AND p.date_from <= ? AND p.date_to >= ?
          AND (
              p.site_id = ?
              OR EXISTS (
                  SELECT 1 FROM roster_publication_items i
                  JOIN employee_rosters r ON r.id = i.roster_id
                  WHERE i.publication_id = p.id
                    AND r.tenant_id = p.tenant_id AND r.site_id = ?
              )
          )
        ORDER BY p.published_at DESC, p.id DESC
        LIMIT 1
        """,
        (tenant_id, date_to, date_from, site_id, site_id),
    ).fetchone()
    rows = conn.execute(
        """
        SELECT r.id, r.roster_date, r.status, r.locked_at, r.source,
               COALESCE(NULLIF(e.full_name, ''), NULLIF(e.name, ''), NULLIF(u.name, ''), '-') AS employee_name,
               COALESCE(NULLIF(sh.name, ''), '-') AS shift_name,
               COALESCE(sh.is_off_day, 0) AS is_off_day
        FROM employee_rosters r
        LEFT JOIN employees e ON e.id = r.employee_id AND e.tenant_id = r.tenant_id
        LEFT JOIN users u ON u.id = r.employee_user_id AND u.tenant_id = r.tenant_id
        LEFT JOIN shifts sh ON sh.id = r.shift_id
        WHERE r.tenant_id = ? AND r.site_id = ? AND r.roster_date BETWEEN ? AND ?
        ORDER BY r.roster_date, employee_name, r.id
        LIMIT 100
        """,
        (tenant_id, site_id, date_from, date_to),
    ).fetchall()
    roster_total = int(roster.get("total") or 0)
    locked_total = int(roster.get("locked") or 0)
    return {
        "date_from": date_from,
        "date_to": date_to,
        "shift_count": int(shift_row["total"] or 0) if shift_row else 0,
        "roster_count": roster_total,
        "employee_count": int(roster.get("employees") or 0),
        "locked_count": locked_total,
        "cancelled_count": int(roster.get("cancelled") or 0),
        "publication": dict(publication) if publication else None,
        "roster_status": "NOT_CONFIGURED" if not roster_total else "READY" if locked_total == roster_total else "NEEDS_ATTENTION",
        "publication_status": "READY" if publication else "NOT_PUBLISHED" if roster_total else "BLOCKED",
        "rows": [dict(row) for row in rows],
    }


def attendance_projection(
    conn: sqlite3.Connection,
    *,
    tenant_id: int,
    site_id: int,
    date_from: str,
    date_to: str,
    limit: int = 100,
    page: int = 1,
    snapshot_id: int | None = None,
    search: str | None = None,
    event_type: str | None = None,
) -> dict:
    row_limit = max(1, min(int(limit), 5000))
    page = max(1, int(page))
    if snapshot_id is None:
        snapshot_id = int(conn.execute(
            "SELECT COALESCE(MAX(id), 0) FROM attendance_events "
            "WHERE tenant_id = ? AND site_id = ? AND work_date BETWEEN ? AND ?",
            (tenant_id, site_id, date_from, date_to),
        ).fetchone()[0])
    events = dict(
        conn.execute(
            """
            SELECT COUNT(*) AS total,
                   COUNT(DISTINCT employee_id) AS employees,
                   SUM(CASE WHEN lower(event_type) = 'checkin' THEN 1 ELSE 0 END) AS checkins,
                   SUM(CASE WHEN lower(event_type) = 'checkout' THEN 1 ELSE 0 END) AS checkouts
            FROM attendance_events
            WHERE tenant_id = ? AND site_id = ? AND work_date BETWEEN ? AND ? AND id <= ?
            """,
            (tenant_id, site_id, date_from, date_to, snapshot_id),
        ).fetchone()
    )
    calculations = conn.execute(
        """
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN lower(COALESCE(lifecycle_status, status, '')) IN ('approved', 'locked', 'finalized') THEN 1 ELSE 0 END) AS finalized
        FROM attendance_calculations
        WHERE tenant_id = ? AND site_id = ? AND work_date BETWEEN ? AND ?
          AND COALESCE(is_active, 1) = 1
        """,
        (tenant_id, site_id, date_from, date_to),
    ).fetchone()
    roster = conn.execute(
        """
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN locked_at IS NOT NULL THEN 1 ELSE 0 END) AS locked,
               SUM(CASE WHEN EXISTS (
                   SELECT 1 FROM roster_publication_items i
                   JOIN roster_publications p ON p.id = i.publication_id
                   WHERE i.roster_id = employee_rosters.id AND p.status = 'PUBLISHED'
               ) THEN 1 ELSE 0 END) AS published
        FROM employee_rosters
        WHERE tenant_id = ? AND site_id = ? AND roster_date BETWEEN ? AND ?
          AND lower(COALESCE(status, 'scheduled')) <> 'cancelled'
        """,
        (tenant_id, site_id, date_from, date_to),
    ).fetchone()
    leave = conn.execute(
        """
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN lower(l.status) = 'pending' THEN 1 ELSE 0 END) AS pending,
               SUM(CASE WHEN lower(l.status) = 'approved' THEN 1 ELSE 0 END) AS approved
        FROM leave_requests l
        JOIN assignments a
          ON a.id = l.assignment_id AND a.tenant_id = ? AND a.site_id = ?
        WHERE l.date_from <= ? AND l.date_to >= ?
        """,
        (tenant_id, site_id, date_to, date_from),
    ).fetchone()
    event_total = int(events.get("total") or 0)
    total_pages = max(1, (event_total + row_limit - 1) // row_limit)
    page = min(page, total_pages)

    # Filtered recent events
    event_filter_clauses = [
        "ev.tenant_id = ?",
        "ev.site_id = ?",
        "ev.work_date BETWEEN ? AND ?",
        "ev.id <= ?",
    ]
    event_filter_params = [tenant_id, site_id, date_from, date_to, snapshot_id]

    if event_type:
        event_filter_clauses.append("lower(ev.event_type) = ?")
        event_filter_params.append(event_type.strip().lower())
    if search:
        search_pattern = f"%{search.strip().lower()}%"
        event_filter_clauses.append(
            "(lower(COALESCE(e.full_name, e.name, u.name, '')) LIKE ? OR lower(COALESCE(ee.employee_number, e.employee_number, e.nik, '')) LIKE ?)"
        )
        event_filter_params.extend([search_pattern, search_pattern])

    where_sql = " AND ".join(event_filter_clauses)
    recent = conn.execute(
        f"""
        SELECT ev.id, ev.work_date, ev.event_type, ev.event_time, ev.event_status,
               ev.event_source, ev.lat, ev.lng, ev.gps_accuracy_m, ev.device_hash, ev.selfie_sha256,
               COALESCE(NULLIF(e.full_name, ''), NULLIF(e.name, ''), NULLIF(u.name, ''), '-') AS employee_name,
               COALESCE(NULLIF(ee.employee_number, ''), NULLIF(e.employee_number, ''), NULLIF(e.nik, ''), '-') AS employee_number
        FROM attendance_events ev
        LEFT JOIN employees e ON e.id = ev.employee_id AND e.tenant_id = ev.tenant_id
        LEFT JOIN employee_employments ee ON ee.employee_id = e.id AND ee.deleted_at IS NULL
        LEFT JOIN users u ON u.id = ev.employee_user_id AND u.tenant_id = ev.tenant_id
        WHERE {where_sql}
        ORDER BY ev.id DESC
        LIMIT ? OFFSET ?
        """,
        (*event_filter_params, row_limit, (page - 1) * row_limit),
    ).fetchall()

    # Daily attendance calculations projection
    calculations_rows = conn.execute(
        """
        SELECT c.id, c.work_date, c.calculation_key, c.lifecycle_status, c.status,
               c.scheduled_start, c.scheduled_end, c.actual_checkin, c.actual_checkout,
               c.early_checkin_minutes, c.late_minutes, c.early_checkout_minutes,
               c.gross_work_minutes, c.break_minutes, c.net_work_minutes,
               c.finalized_at, c.locked_at,
               COALESCE(NULLIF(e.full_name, ''), NULLIF(e.name, ''), NULLIF(u.name, ''), '-') AS employee_name,
               COALESCE(NULLIF(ee.employee_number, ''), NULLIF(e.employee_number, ''), NULLIF(e.nik, ''), '-') AS employee_number
        FROM attendance_calculations c
        LEFT JOIN employees e ON e.id = c.employee_id AND e.tenant_id = c.tenant_id
        LEFT JOIN employee_employments ee ON ee.employee_id = e.id AND ee.deleted_at IS NULL
        LEFT JOIN users u ON u.id = c.employee_user_id AND u.tenant_id = c.tenant_id
        WHERE c.tenant_id = ? AND c.site_id = ? AND c.work_date BETWEEN ? AND ?
          AND COALESCE(c.is_active, 1) = 1
        ORDER BY c.work_date DESC, employee_name ASC, c.id DESC
        LIMIT 100
        """,
        (tenant_id, site_id, date_from, date_to),
    ).fetchall()

    # Corrections & Regularizations projection
    corrections_list: list[dict] = []
    # Check if attendance_correction_requests table exists
    has_corr_req = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='attendance_correction_requests'"
    ).fetchone()
    if has_corr_req:
        cr_rows = conn.execute(
            """
            SELECT acr.id, acr.correction_key, acr.work_date, acr.correction_type, acr.status, acr.reason,
                   acr.created_at, acr.requested_at, acr.reviewed_at, acr.review_note,
                   COALESCE(NULLIF(e.full_name, ''), NULLIF(e.name, ''), NULLIF(u.name, ''), '-') AS employee_name,
                   COALESCE(NULLIF(ee.employee_number, ''), NULLIF(e.employee_number, ''), NULLIF(e.nik, ''), '-') AS employee_number,
                   'regularization' AS source_kind
            FROM attendance_correction_requests acr
            LEFT JOIN employees e ON e.id = acr.employee_id AND e.tenant_id = acr.tenant_id
            LEFT JOIN employee_employments ee ON ee.employee_id = e.id AND ee.deleted_at IS NULL
            LEFT JOIN users u ON u.id = acr.employee_user_id AND u.tenant_id = acr.tenant_id
            WHERE acr.tenant_id = ? AND acr.site_id = ? AND acr.work_date BETWEEN ? AND ?
            ORDER BY acr.work_date DESC, acr.id DESC
            LIMIT 50
            """,
            (tenant_id, site_id, date_from, date_to),
        ).fetchall()
        corrections_list.extend([dict(r) for r in cr_rows])

    # Check if manual_attendance_requests table exists
    has_man_req = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='manual_attendance_requests'"
    ).fetchone()
    if has_man_req:
        mar_rows = conn.execute(
            """
            SELECT mar.id, ('manual_' || mar.id) AS correction_key, mar.date AS work_date,
                   mar.action AS correction_type, mar.status, mar.reason,
                   mar.created_at, mar.created_at AS requested_at, mar.reviewed_at, mar.review_note,
                   COALESCE(NULLIF(mar.employee_name, ''), NULLIF(e.full_name, ''), NULLIF(e.name, ''), '-') AS employee_name,
                   COALESCE(NULLIF(ee.employee_number, ''), NULLIF(e.employee_number, ''), NULLIF(e.nik, ''), '-') AS employee_number,
                   'manual_request' AS source_kind
            FROM manual_attendance_requests mar
            LEFT JOIN employees e ON e.id = mar.employee_id
            LEFT JOIN employee_employments ee ON ee.employee_id = e.id AND ee.deleted_at IS NULL
            WHERE mar.branch_id = ? AND mar.date BETWEEN ? AND ?
            ORDER BY mar.date DESC, mar.id DESC
            LIMIT 50
            """,
            (site_id, date_from, date_to),
        ).fetchall()
        corrections_list.extend([dict(r) for r in mar_rows])
    corrections_list.sort(key=lambda x: (str(x.get("work_date") or ""), str(x.get("id") or "")), reverse=True)

    # Site Leave & Permission requests projection
    leave_rows = conn.execute(
        """
        SELECT l.id, l.leave_type, COALESCE(NULLIF(l.request_kind, ''), 'permission') AS request_kind,
               l.date_from, l.date_to, l.reason, l.status,
               l.attachment, l.attachment_path, l.approved_by_role, l.approved_at, l.note, l.created_at,
               COALESCE(NULLIF(e.full_name, ''), NULLIF(e.name, ''), NULLIF(u.name, ''), '-') AS employee_name,
               COALESCE(NULLIF(ee.employee_number, ''), NULLIF(e.employee_number, ''), NULLIF(e.nik, ''), '-') AS employee_number
        FROM leave_requests l
        JOIN assignments a
          ON a.id = l.assignment_id AND a.tenant_id = ? AND a.site_id = ?
        LEFT JOIN employees e ON e.id = l.employee_id AND e.tenant_id = a.tenant_id
        LEFT JOIN employee_employments ee ON ee.employee_id = e.id AND ee.deleted_at IS NULL
        LEFT JOIN users u ON u.id = l.employee_user_id AND u.tenant_id = a.tenant_id
        WHERE l.date_from <= ? AND l.date_to >= ?
        ORDER BY l.date_from DESC, l.id DESC
        LIMIT 100
        """,
        (tenant_id, site_id, date_to, date_from),
    ).fetchall()

    roster_total = int(roster["total"] or 0) if roster else 0
    published_total = int(roster["published"] or 0) if roster else 0
    event_total = int(events.get("total") or 0)
    return {
        "page": page,
        "page_size": row_limit,
        "total_pages": total_pages,
        "snapshot_id": snapshot_id,
        "row_start": (page - 1) * row_limit + 1 if event_total else 0,
        "row_end": min(page * row_limit, event_total),
        "date_from": date_from,
        "date_to": date_to,
        "event_count": event_total,
        "employee_count": int(events.get("employees") or 0),
        "checkin_count": int(events.get("checkins") or 0),
        "checkout_count": int(events.get("checkouts") or 0),
        "calculation_count": int(calculations["total"] or 0) if calculations else 0,
        "finalized_calculation_count": int(calculations["finalized"] or 0) if calculations else 0,
        "roster_count": roster_total,
        "published_roster_count": published_total,
        "leave_pending_count": int(leave["pending"] or 0) if leave else 0,
        "leave_approved_count": int(leave["approved"] or 0) if leave else 0,
        "readiness": "EVIDENCE_RECORDED" if event_total else "WAITING_ATTENDANCE" if roster_total and published_total == roster_total else "BLOCKED",
        "rows": [dict(row) for row in recent],
        "calculations_rows": [dict(row) for row in calculations_rows],
        "corrections_rows": corrections_list,
        "leave_rows": [dict(row) for row in leave_rows],
    }


def _period_employee_ids(conn, *, tenant_id, site_id, period_start, period_end) -> set[int]:
    """Dated Assignment cohort, including leavers; current headcount is not payroll eligibility."""
    return {
        int(row[0]) for row in conn.execute(
            """
            SELECT DISTINCT a.employee_id FROM assignments a
            JOIN employees e ON e.id = a.employee_id AND e.tenant_id = a.tenant_id
            WHERE a.tenant_id = ? AND a.site_id = ? AND upper(a.status) IN ('ACTIVE', 'ENDED')
              AND date(a.start_date) <= date(?)
              AND date(COALESCE(NULLIF(a.end_date, ''), '9999-12-31')) >= date(?)
            """, (tenant_id, site_id, period_end, period_start),
        )
    }


def work_time_projection(
    conn: sqlite3.Connection,
    *,
    tenant_id: int,
    site_id: int,
    period_start: str,
    period_end: str,
) -> dict:
    """Project-scoped read model over canonical Timesheet and Overtime owners."""
    rows = conn.execute(
        """
        SELECT ts.id, ts.employee_id, ts.period_start, ts.period_end, ts.status,
               ts.timesheet_version, ts.approval_revision, ts.locked_at,
               COALESCE(NULLIF(e.full_name, ''), NULLIF(e.name, ''),
                        NULLIF(u.name, ''), '-') AS employee_name,
               COUNT(DISTINCT ot.id) AS overtime_count,
               COUNT(DISTINCT CASE WHEN lower(ot.status) IN ('draft', 'submitted', 'pending') THEN ot.id END)
                   AS pending_overtime_count,
               COUNT(DISTINCT opl.id) AS overtime_lock_count,
               MAX(CASE WHEN opl.status = 'locked' AND opl.is_active = 1
                        THEN opl.lock_version END) AS overtime_lock_version,
               MAX(CASE WHEN opl.status = 'locked' AND opl.is_active = 1
                        THEN opl.locked_at END) AS overtime_locked_at
        FROM timesheets ts
        LEFT JOIN employees e ON e.id = ts.employee_id AND e.tenant_id = ts.tenant_id
        LEFT JOIN users u ON u.id = ts.employee_user_id AND u.tenant_id = ts.tenant_id
        LEFT JOIN overtime_requests ot
          ON ot.timesheet_id = ts.id AND ot.tenant_id = ts.tenant_id
        LEFT JOIN overtime_period_locks opl
          ON opl.timesheet_id = ts.id AND opl.tenant_id = ts.tenant_id
         AND opl.employee_id = ts.employee_id AND opl.period_start = ts.period_start
         AND opl.period_end = ts.period_end AND opl.is_active = 1
         AND opl.status = 'locked' AND opl.locked_at IS NOT NULL
        WHERE ts.tenant_id = ? AND ts.site_id = ? AND ts.is_active = 1
          AND ts.period_start = ? AND ts.period_end = ?
        GROUP BY ts.id
        ORDER BY employee_name, ts.id
        """,
        (tenant_id, site_id, period_start, period_end),
    ).fetchall()
    items = [dict(row) for row in rows]
    approved_locked = sum(
        1 for row in items
        if str(row.get("status") or "").lower() == "approved" and row.get("locked_at")
    )
    overtime_locked = sum(1 for row in items if row.get("overtime_lock_version"))
    pending_overtime = sum(int(row.get("pending_overtime_count") or 0) for row in items)
    expected_ids = _period_employee_ids(
        conn, tenant_id=tenant_id, site_id=site_id, period_start=period_start, period_end=period_end,
    )
    by_employee = {}
    for row in items:
        by_employee.setdefault(row["employee_id"], []).append(row)
    approved_ids = {
        employee_id for employee_id, sheets in by_employee.items()
        if employee_id in expected_ids and len(sheets) == 1
        and str(sheets[0]["status"]).lower() == "approved" and sheets[0]["locked_at"]
    }
    locked_ids = {
        employee_id for employee_id in approved_ids
        if by_employee[employee_id][0]["overtime_lock_count"] == 1
        and by_employee[employee_id][0]["overtime_lock_version"]
    }
    return {
        "period_start": period_start,
        "period_end": period_end,
        "timesheet_count": len(items),
        "approved_locked_count": approved_locked,
        "overtime_locked_count": overtime_locked,
        "pending_overtime_count": pending_overtime,
        "expected_employee_ids": sorted(expected_ids),
        "missing_timesheet_employee_ids": sorted(expected_ids - approved_ids),
        "missing_overtime_employee_ids": sorted(expected_ids - locked_ids),
        "unexpected_timesheet_employee_ids": sorted(set(by_employee) - expected_ids),
        "status": (
            "NOT_GENERATED" if not items else
            "READY_FOR_PAYROLL" if expected_ids and approved_ids == expected_ids
            and locked_ids == expected_ids and set(by_employee) == expected_ids
            and pending_overtime == 0 else
            "NEEDS_ATTENTION"
        ),
        "rows": items,
    }


def payroll_readiness_projection(
    conn: sqlite3.Connection,
    *,
    tenant_id: int,
    site_id: int,
    period: str,
    period_start: str,
    period_end: str,
) -> dict:
    """Explain canonical Payroll blockers without calculating or persisting Payroll."""
    expected_ids = _period_employee_ids(
        conn, tenant_id=tenant_id, site_id=site_id, period_start=period_start, period_end=period_end,
    )
    roster = conn.execute(
        """
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN EXISTS (
                   SELECT 1 FROM roster_publication_items i
                   JOIN roster_publications p ON p.id = i.publication_id
                   WHERE i.roster_id = employee_rosters.id
                     AND p.tenant_id = employee_rosters.tenant_id
                     AND p.status = 'PUBLISHED'
               ) THEN 1 ELSE 0 END) AS published
        FROM employee_rosters
        WHERE tenant_id = ? AND site_id = ? AND roster_date BETWEEN ? AND ?
          AND lower(COALESCE(status, 'scheduled')) <> 'cancelled'
        """,
        (tenant_id, site_id, period_start, period_end),
    ).fetchone()
    attendance = conn.execute(
        """
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN lower(COALESCE(lifecycle_status, status, ''))
                   IN ('approved', 'locked', 'finalized', 'final') THEN 1 ELSE 0 END) AS finalized
        FROM attendance_calculations
        WHERE tenant_id = ? AND site_id = ? AND work_date BETWEEN ? AND ?
          AND COALESCE(is_active, 1) = 1
        """,
        (tenant_id, site_id, period_start, period_end),
    ).fetchone()
    work_time = work_time_projection(
        conn, tenant_id=tenant_id, site_id=site_id,
        period_start=period_start, period_end=period_end,
    )
    payroll_rows = conn.execute(
        """
        SELECT id, employee_id, employee_email, status,
               official_calculation_source, total_gaji
        FROM payroll
        WHERE site_id = ? AND period = ?
          AND employee_id IN (SELECT id FROM employees WHERE tenant_id = ?)
        ORDER BY employee_email, id
        """,
        (site_id, period, tenant_id),
    ).fetchall()

    counts = {
        "active_workforce": len(expected_ids),
        "rosters": int(roster["total"] or 0),
        "published_rosters": int(roster["published"] or 0),
        "attendance_calculations": int(attendance["total"] or 0),
        "finalized_attendance_calculations": int(attendance["finalized"] or 0),
        "timesheets": int(work_time["timesheet_count"]),
        "approved_locked_timesheets": int(work_time["approved_locked_count"]),
        "locked_overtime_periods": int(work_time["overtime_locked_count"]),
        "pending_overtime_requests": int(work_time["pending_overtime_count"]),
        "payroll_records": len(payroll_rows),
    }
    blockers: list[dict] = []

    def block(code: str, label: str, owner: str) -> None:
        blockers.append({"code": code, "label": label, "owner": owner})

    if not counts["active_workforce"]:
        block("ACTIVE_WORKFORCE_REQUIRED", "Belum ada Assignment efektif pada periode ini.", "Assignment")
    coverage = conn.execute(
        """
        SELECT r.employee_id, r.roster_date,
               EXISTS (
                   SELECT 1 FROM attendance_calculations ac
                   WHERE ac.tenant_id = r.tenant_id AND ac.site_id = r.site_id
                     AND ac.employee_id = r.employee_id AND ac.work_date = r.roster_date
                     AND COALESCE(ac.is_active, 1) = 1
                     AND lower(COALESCE(ac.lifecycle_status, ac.status, ''))
                         IN ('approved', 'locked', 'finalized', 'final')
               ) AS final_attendance
        FROM employee_rosters r
        WHERE r.tenant_id = ? AND r.site_id = ? AND r.roster_date BETWEEN ? AND ?
          AND lower(COALESCE(r.status, 'scheduled')) <> 'cancelled'
        """, (tenant_id, site_id, period_start, period_end),
    ).fetchall()
    roster_ids = {row["employee_id"] for row in coverage}
    missing_roster_ids = expected_ids - roster_ids
    missing_attendance_ids = missing_roster_ids | {
        row["employee_id"] for row in coverage
        if row["employee_id"] in expected_ids and not row["final_attendance"]
    }
    if missing_roster_ids or not counts["rosters"] or counts["published_rosters"] != counts["rosters"]:
        block("PUBLISHED_ROSTER_REQUIRED", "Semua Roster periode harus published.", "Roster")
    if (
        missing_attendance_ids or not counts["attendance_calculations"]
        or counts["finalized_attendance_calculations"] != counts["attendance_calculations"]
    ):
        block("FINAL_ATTENDANCE_REQUIRED", "Attendance Calculation harus final.", "Attendance")
    if (
        not expected_ids or work_time["missing_timesheet_employee_ids"]
        or work_time["unexpected_timesheet_employee_ids"]
    ):
        block("APPROVED_LOCKED_TIMESHEET_REQUIRED", "Setiap Employee periode memerlukan tepat satu Timesheet approved dan locked.", "Timesheet")
    if work_time["missing_overtime_employee_ids"]:
        block("LOCKED_OVERTIME_PERIOD_REQUIRED", "Setiap Timesheet approved memerlukan periode Overtime locked.", "Overtime")
    if counts["pending_overtime_requests"]:
        block("PENDING_OVERTIME_REQUEST", "Selesaikan request Overtime draft/submitted.", "Overtime")
    noncanonical = sum(
        1 for row in payroll_rows
        if str(row["official_calculation_source"] or "") != "approved_timesheet_and_overtime"
    )
    if noncanonical:
        block("NON_CANONICAL_PAYROLL_SOURCE", "Record Payroll existing memakai sumber non-canonical.", "Payroll")
    return {
        "period": period,
        "period_start": period_start,
        "period_end": period_end,
        "official_calculation_source": "approved_timesheet_and_overtime",
        "ready": not blockers,
        "status": "READY" if not blockers else "BLOCKED",
        "counts": counts,
        "employee_coverage": {
            "expected_employee_ids": sorted(expected_ids),
            "missing_roster_employee_ids": sorted(missing_roster_ids),
            "missing_attendance_employee_ids": sorted(missing_attendance_ids),
            "missing_timesheet_employee_ids": work_time["missing_timesheet_employee_ids"],
            "missing_overtime_employee_ids": work_time["missing_overtime_employee_ids"],
            "unexpected_timesheet_employee_ids": work_time["unexpected_timesheet_employee_ids"],
        },
        "blockers": blockers,
        "records": [dict(row) for row in payroll_rows],
    }
