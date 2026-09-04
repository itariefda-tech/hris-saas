from __future__ import annotations

import sqlite3
from typing import Any

from services.employee.errors import EmployeeValidationError


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {str(row[1]) for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}


def ensure_assignment_position_schema(conn: sqlite3.Connection) -> None:
    if not conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'assignments'"
    ).fetchone():
        return
    if "position_id" not in _columns(conn, "assignments"):
        conn.execute("ALTER TABLE assignments ADD COLUMN position_id INTEGER")
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_assignments_position_id ON assignments(position_id)"
    )
    if not conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'positions'"
    ).fetchone():
        return
    conn.execute(
        """
        UPDATE assignments
        SET position_id = (
            SELECT p.id
            FROM positions p
            WHERE p.deleted_at IS NULL
              AND lower(trim(p.name)) = lower(trim(assignments.job_title))
              AND COALESCE(p.tenant_id, 0) = COALESCE(assignments.tenant_id, 0)
            ORDER BY p.id
            LIMIT 1
        )
        WHERE position_id IS NULL
          AND trim(COALESCE(job_title, '')) <> ''
        """
    )


def canonical_position(
    conn: sqlite3.Connection,
    *,
    position_id: int,
    tenant_id: int | None,
) -> dict[str, Any]:
    columns = _columns(conn, "positions")
    filters = ["id = ?"]
    params: list[Any] = [position_id]
    if "deleted_at" in columns:
        filters.append("deleted_at IS NULL")
    if "is_active" in columns:
        filters.append("COALESCE(is_active, 1) = 1")
    if "status" in columns:
        filters.append("upper(COALESCE(status, 'ACTIVE')) = 'ACTIVE'")
    if "tenant_id" in columns:
        filters.append("COALESCE(tenant_id, 0) = COALESCE(?, 0)")
        params.append(tenant_id)
    tenant_select = "tenant_id" if "tenant_id" in columns else "NULL AS tenant_id"
    department_select = "department_id" if "department_id" in columns else "NULL AS department_id"
    unit_select = (
        "organization_unit_id"
        if "organization_unit_id" in columns
        else "NULL AS organization_unit_id"
    )
    row = conn.execute(
        f"""
        SELECT id, {tenant_select}, name, {department_select}, {unit_select}
        FROM positions
        WHERE {' AND '.join(filters)}
        LIMIT 1
        """,
        tuple(params),
    ).fetchone()
    if not row:
        raise EmployeeValidationError(
            "Jabatan tidak tersedia pada tenant ini.",
            details={"field": "position_id", "position_id": position_id},
        )
    return dict(row)


def sync_employee_position(
    conn: sqlite3.Connection,
    *,
    employee_id: int,
    position_id: int,
    tenant_id: int | None,
    source: str,
) -> dict[str, Any]:
    ensure_assignment_position_schema(conn)
    position = canonical_position(conn, position_id=position_id, tenant_id=tenant_id)
    position_name = str(position["name"])
    employment_updated_at = (
        ", updated_at = CURRENT_TIMESTAMP"
        if "updated_at" in _columns(conn, "employee_employments")
        else ""
    )
    employment_deleted_filter = (
        " AND deleted_at IS NULL"
        if "deleted_at" in _columns(conn, "employee_employments")
        else ""
    )
    conn.execute(
        f"""
        UPDATE employee_employments
        SET position_id = ?, position_name = ?{employment_updated_at}
        WHERE employee_id = ?{employment_deleted_filter}
        """,
        (position_id, position_name, employee_id),
    )
    if conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'assignments'"
    ).fetchone():
        assignment_updated_at = (
            ", updated_at = CURRENT_TIMESTAMP"
            if "updated_at" in _columns(conn, "assignments")
            else ""
        )
        conn.execute(
            f"""
            UPDATE assignments
            SET position_id = ?, job_title = ?{assignment_updated_at}
            WHERE employee_id = ?
              AND upper(COALESCE(status, 'ACTIVE')) = 'ACTIVE'
              AND (end_date IS NULL OR end_date = '' OR end_date >= date('now'))
            """,
            (position_id, position_name, employee_id),
        )
    return {
        "employee_id": employee_id,
        "position_id": position_id,
        "position_name": position_name,
        "source": source,
    }
