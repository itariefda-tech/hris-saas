from __future__ import annotations

import sqlite3

from models.employee import EmployeeCore7Summary


class EmployeeCore7Repository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def list_summaries(self, tenant_id: int | None = None) -> list[EmployeeCore7Summary]:
        params: list[object] = []
        where = "WHERE e.deleted_at IS NULL"
        if tenant_id is not None:
            where += " AND COALESCE(ee.tenant_id, e.tenant_id) = ?"
            params.append(tenant_id)
        rows = self.conn.execute(
            f"""
            SELECT
                e.id AS employee_id,
                COALESCE(ee.tenant_id, e.tenant_id) AS tenant_id,
                COALESCE(NULLIF(ee.employee_number, ''), NULLIF(e.employee_number, ''), e.nik) AS employee_number,
                COALESCE(NULLIF(e.full_name, ''), e.name) AS full_name,
                COALESCE(NULLIF(ee.work_email, ''), e.email) AS work_email,
                COALESCE(NULLIF(pp.primary_phone, ''), e.no_hp) AS primary_phone,
                pp.gender AS gender,
                pp.marital_status AS marital_status,
                COALESCE(NULLIF(ee.employment_status, ''), CASE WHEN COALESCE(e.is_active, 1) = 1 THEN 'active' ELSE 'inactive' END) AS employment_status
            FROM employees e
            LEFT JOIN employee_employments ee ON ee.employee_id = e.id AND ee.deleted_at IS NULL
            LEFT JOIN employee_personal_profiles pp ON pp.employee_id = e.id AND pp.deleted_at IS NULL
            {where}
            ORDER BY e.created_at DESC, e.id DESC
            """,
            tuple(params),
        ).fetchall()
        return [EmployeeCore7Summary.from_row(dict(row)) for row in rows]

    def get_summary(self, employee_id: int) -> EmployeeCore7Summary | None:
        rows = self.conn.execute(
            """
            SELECT
                e.id AS employee_id,
                COALESCE(ee.tenant_id, e.tenant_id) AS tenant_id,
                COALESCE(NULLIF(ee.employee_number, ''), NULLIF(e.employee_number, ''), e.nik) AS employee_number,
                COALESCE(NULLIF(e.full_name, ''), e.name) AS full_name,
                COALESCE(NULLIF(ee.work_email, ''), e.email) AS work_email,
                COALESCE(NULLIF(pp.primary_phone, ''), e.no_hp) AS primary_phone,
                pp.gender AS gender,
                pp.marital_status AS marital_status,
                COALESCE(NULLIF(ee.employment_status, ''), CASE WHEN COALESCE(e.is_active, 1) = 1 THEN 'active' ELSE 'inactive' END) AS employment_status
            FROM employees e
            LEFT JOIN employee_employments ee ON ee.employee_id = e.id AND ee.deleted_at IS NULL
            LEFT JOIN employee_personal_profiles pp ON pp.employee_id = e.id AND pp.deleted_at IS NULL
            WHERE e.id = ? AND e.deleted_at IS NULL
            LIMIT 1
            """,
            (employee_id,),
        ).fetchone()
        return EmployeeCore7Summary.from_row(dict(rows)) if rows else None
