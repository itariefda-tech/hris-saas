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

    def search_directory(self, *, tenant_id: int | None, filters: dict, page: int = 1, per_page: int = 25, export_all: bool = False) -> dict:
        clauses = ["e.deleted_at IS NULL"]
        params: list[object] = []
        profile_incomplete_clause = """
            (
                NULLIF(trim(COALESCE(NULLIF(ee.employee_number, ''), NULLIF(e.employee_number, ''), NULLIF(e.nik, ''), '')), '') IS NULL
                OR NULLIF(trim(COALESCE(NULLIF(e.full_name, ''), NULLIF(e.name, ''), '')), '') IS NULL
                OR NULLIF(trim(COALESCE(NULLIF(ee.work_email, ''), NULLIF(e.email, ''), '')), '') IS NULL
                OR lower(trim(COALESCE(NULLIF(ee.work_email, ''), NULLIF(e.email, ''), ''))) LIKE '%@example.invalid'
                OR NULLIF(trim(COALESCE(NULLIF(pp.primary_phone, ''), NULLIF(e.no_hp, ''), '')), '') IS NULL
                OR trim(COALESCE(NULLIF(pp.primary_phone, ''), NULLIF(e.no_hp, ''), '')) LIKE '000%'
                OR NULLIF(trim(COALESCE(NULLIF(pp.gender, ''), NULLIF(e.gender, ''), '')), '') IS NULL
                OR NULLIF(trim(COALESCE(NULLIF(pp.marital_status, ''), NULLIF(e.status_nikah, ''), '')), '') IS NULL
                OR lower(trim(COALESCE(NULLIF(pp.marital_status, ''), NULLIF(e.status_nikah, ''), ''))) = 'unknown'
                OR (
                    NOT EXISTS(
                        SELECT 1 FROM employee_addresses ea
                        WHERE ea.employee_id = e.id AND ea.address_type = 'registered'
                          AND ea.is_primary = 1 AND ea.deleted_at IS NULL
                          AND NULLIF(trim(ea.address_line), '') IS NOT NULL
                    )
                    AND NULLIF(trim(COALESCE(e.address, '')), '') IS NULL
                )
            )
        """
        registered_account_clause = """
            EXISTS(
                SELECT 1
                FROM users account_user
                WHERE account_user.tenant_id = COALESCE(ee.tenant_id, e.tenant_id)
                  AND account_user.role = 'employee'
                  AND NULLIF(
                      trim(COALESCE(NULLIF(ee.work_email, ''), NULLIF(e.email, ''), '')),
                      ''
                  ) IS NOT NULL
                  AND lower(trim(account_user.email)) = lower(
                      trim(COALESCE(NULLIF(ee.work_email, ''), NULLIF(e.email, ''), ''))
                  )
            )
        """
        account_state_expression = f"""
            CASE
                WHEN NOT ({registered_account_clause}) THEN 'unregistered'
                WHEN EXISTS(
                    SELECT 1 FROM users account_user
                    WHERE account_user.tenant_id = COALESCE(ee.tenant_id,e.tenant_id)
                      AND account_user.role='employee'
                      AND lower(trim(account_user.email))=lower(trim(COALESCE(NULLIF(ee.work_email,''),NULLIF(e.email,''),'')))
                      AND COALESCE(account_user.is_active,0)=0
                ) THEN 'registered_disabled'
                WHEN EXISTS(
                    SELECT 1 FROM users account_user
                    WHERE account_user.tenant_id = COALESCE(ee.tenant_id,e.tenant_id)
                      AND account_user.role='employee'
                      AND lower(trim(account_user.email))=lower(trim(COALESCE(NULLIF(ee.work_email,''),NULLIF(e.email,''),'')))
                      AND COALESCE(account_user.is_active,0)=1
                      AND COALESCE(account_user.must_change_password,0)=0
                      AND NULLIF(trim(COALESCE(account_user.selfie_path,'')),'') IS NOT NULL
                ) THEN 'registered_ready'
                ELSE 'registered_setup_pending'
            END
        """
        if tenant_id is not None:
            clauses.append("COALESCE(ee.tenant_id,e.tenant_id)=?")
            params.append(tenant_id)
        query = str(filters.get("q") or "").strip().lower()
        if query:
            like = f"%{query}%"
            clauses.append("(lower(COALESCE(ee.employee_number,e.employee_number,e.nik,'')) LIKE ? OR lower(COALESCE(e.full_name,e.name,'')) LIKE ? OR lower(COALESCE(ee.work_email,e.email,'')) LIKE ? OR COALESCE(pp.primary_phone,e.no_hp,'') LIKE ?)")
            params.extend([like, like, like, like])
        if filters.get("status"):
            clauses.append("COALESCE(ee.employment_status, CASE WHEN e.is_active=1 THEN 'active' ELSE 'inactive' END)=?")
            params.append(filters["status"])
        if filters.get("profile_completeness") == "incomplete":
            clauses.append(profile_incomplete_clause)
        account_registration = str(filters.get("account_registration") or "").strip().lower()
        if account_registration == "registered":
            clauses.append(registered_account_clause)
        elif account_registration == "unregistered":
            clauses.append(f"NOT ({registered_account_clause})")
        elif account_registration in {"registered_setup_pending", "registered_ready", "registered_disabled"}:
            clauses.append(f"({account_state_expression})=?")
            params.append(account_registration)
        for key, column in (("department_id", "ee.department_id"), ("position_id", "ee.position_id"), ("job_level_id", "ee.job_level_id")):
            if filters.get(key):
                clauses.append(f"{column}=?")
                params.append(int(filters[key]))
        if filters.get("certificate_type_id"):
            clauses.append(
                """
                EXISTS (
                    SELECT 1
                    FROM employee_certifications certification_filter
                    JOIN certificate_types certificate_master
                      ON certificate_master.id = ?
                     AND certificate_master.tenant_id = COALESCE(ee.tenant_id, e.tenant_id)
                     AND certificate_master.deleted_at IS NULL
                    WHERE certification_filter.employee_id = e.id
                      AND (
                          certification_filter.certificate_type_id = certificate_master.id
                          OR (
                              certification_filter.certificate_type_id IS NULL
                              AND lower(trim(certification_filter.certification_name)) = lower(trim(certificate_master.certificate_name))
                          )
                      )
                      AND certification_filter.deleted_at IS NULL
                )
                """
            )
            params.append(int(filters["certificate_type_id"]))
        if filters.get("assignment_id"):
            clauses.append(
                """
                EXISTS (
                    SELECT 1
                    FROM assignments assignment_filter
                    WHERE assignment_filter.id = ?
                      AND assignment_filter.employee_id = e.id
                      AND assignment_filter.tenant_id = COALESCE(ee.tenant_id, e.tenant_id)
                      AND upper(COALESCE(assignment_filter.status, '')) = 'ACTIVE'
                      AND assignment_filter.archived_at IS NULL
                      AND date(assignment_filter.start_date) <= date('now')
                      AND (
                          assignment_filter.end_date IS NULL
                          OR trim(assignment_filter.end_date) = ''
                          OR date(assignment_filter.end_date) >= date('now')
                      )
                )
                """
            )
            params.append(int(filters["assignment_id"]))
        if filters.get("site_id"):
            clauses.append(
                """
                (
                    EXISTS (
                        SELECT 1 FROM assignments site_filter
                        WHERE site_filter.site_id = ?
                          AND site_filter.employee_id = e.id
                          AND site_filter.tenant_id = COALESCE(ee.tenant_id, e.tenant_id)
                          AND upper(COALESCE(site_filter.status, '')) = 'ACTIVE'
                          AND site_filter.archived_at IS NULL
                          AND (site_filter.start_date IS NULL OR trim(site_filter.start_date) = '' OR date(site_filter.start_date) <= date('now'))
                          AND (site_filter.end_date IS NULL OR trim(site_filter.end_date) = '' OR date(site_filter.end_date) >= date('now'))
                    )
                    OR (
                        NOT EXISTS (
                            SELECT 1 FROM assignments any_active_asgn
                            WHERE any_active_asgn.employee_id = e.id
                              AND any_active_asgn.tenant_id = COALESCE(ee.tenant_id, e.tenant_id)
                              AND upper(COALESCE(any_active_asgn.status, '')) = 'ACTIVE'
                              AND any_active_asgn.archived_at IS NULL
                        )
                        AND (COALESCE(e.site_id, e.branch_id) = ?)
                    )
                )
                """
            )
            params.extend([int(filters["site_id"]), int(filters["site_id"])])
        if filters.get("join_from"):
            clauses.append("date(COALESCE(ee.join_date,e.created_at)) >= date(?)")
            params.append(filters["join_from"])
        if filters.get("join_to"):
            clauses.append("date(COALESCE(ee.join_date,e.created_at)) <= date(?)")
            params.append(filters["join_to"])
        for key, table, date_column in (("contract_expiry_days", "employee_contracts", "end_date"), ("compliance_expiry_days", "employee_compliance_records", "expiry_date")):
            if filters.get(key):
                days = max(1, min(int(filters[key]), 3650))
                clauses.append(f"EXISTS (SELECT 1 FROM {table} x WHERE x.employee_id=e.id AND x.deleted_at IS NULL AND x.{date_column} IS NOT NULL AND date(x.{date_column}) BETWEEN date('now') AND date('now', ?))")
                params.append(f"+{days} days")
        where = " AND ".join(clauses)
        sort_map = {
            "name": "COALESCE(e.full_name,e.name)", "employee_number": "COALESCE(ee.employee_number,e.employee_number,e.nik)",
            "status": "COALESCE(ee.employment_status,'')", "created_at": "e.created_at",
        }
        sort = sort_map.get(filters.get("sort"), sort_map["name"])
        direction = "DESC" if str(filters.get("direction") or "asc").lower() == "desc" else "ASC"
        total = int(self.conn.execute(f"SELECT COUNT(*) FROM employees e LEFT JOIN employee_employments ee ON ee.employee_id=e.id AND ee.deleted_at IS NULL LEFT JOIN employee_personal_profiles pp ON pp.employee_id=e.id AND pp.deleted_at IS NULL WHERE {where}", tuple(params)).fetchone()[0])
        has_assisted_provisioning = self.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='employee_account_provisionings'"
        ).fetchone() is not None
        assisted_projection = (
            """
            (SELECT p.id FROM employee_account_provisionings p
             WHERE p.employee_id=e.id AND p.tenant_id=COALESCE(ee.tenant_id,e.tenant_id)
             LIMIT 1) AS directory_assisted_provisioning_id,
            (SELECT p.credential_expires_at FROM employee_account_provisionings p
             WHERE p.employee_id=e.id AND p.tenant_id=COALESCE(ee.tenant_id,e.tenant_id)
             LIMIT 1) AS directory_credential_expires_at,
            """
            if has_assisted_provisioning
            else "NULL AS directory_assisted_provisioning_id, NULL AS directory_credential_expires_at,"
        )
        sql = f"""
            SELECT e.*, COALESCE(ee.employee_number,e.employee_number,e.nik) AS directory_employee_number,
                   COALESCE(e.full_name,e.name) AS directory_full_name,
                   COALESCE(NULLIF(ee.work_email,''),e.email) AS directory_work_email,
                   COALESCE(NULLIF(pp.primary_phone,''),e.no_hp) AS directory_phone,
                   COALESCE(NULLIF(pp.gender,''),e.gender) AS directory_gender,
                   COALESCE(NULLIF(pp.marital_status,''),e.status_nikah) AS directory_marital_status,
                   EXISTS(
                       SELECT 1
                       FROM employee_addresses ea
                       WHERE ea.employee_id = e.id
                         AND ea.address_type = 'registered'
                         AND ea.is_primary = 1
                         AND ea.deleted_at IS NULL
                         AND NULLIF(trim(ea.address_line), '') IS NOT NULL
                   ) AS directory_has_registered_address,
                   CASE WHEN {profile_incomplete_clause} THEN 1 ELSE 0 END AS directory_is_profile_incomplete,
                   ({account_state_expression}) AS directory_account_state,
                   {assisted_projection}
                   COALESCE(ee.employment_status,CASE WHEN e.is_active=1 THEN 'active' ELSE 'inactive' END) AS directory_status,
                   COALESCE(ee.organization_unit_id, ee.department_id) AS directory_department_id,
                   ee.position_id AS directory_position_id,
                   ee.job_level_id AS directory_job_level_id,
                   COALESCE(NULLIF(directory_department.name, ''), ee.department_name) AS directory_department_name,
                   ee.position_name AS directory_position_name,
                   ee.job_level_name AS directory_job_level_name,
                   (
                       SELECT COALESCE(NULLIF(trim(assignment_site.name), ''),
                                       NULLIF(trim(assignment_client.name), ''),
                                       NULLIF(trim(active_assignment.job_title), ''))
                       FROM assignments active_assignment
                       LEFT JOIN sites assignment_site ON assignment_site.id = active_assignment.site_id
                       LEFT JOIN clients assignment_client ON assignment_client.id = active_assignment.client_id
                       WHERE active_assignment.employee_id = e.id
                         AND active_assignment.tenant_id = COALESCE(ee.tenant_id, e.tenant_id)
                         AND upper(COALESCE(active_assignment.status, '')) = 'ACTIVE'
                         AND active_assignment.archived_at IS NULL
                         AND date(active_assignment.start_date) <= date('now')
                         AND (
                             active_assignment.end_date IS NULL
                             OR trim(active_assignment.end_date) = ''
                             OR date(active_assignment.end_date) >= date('now')
                         )
                       ORDER BY date(active_assignment.start_date) DESC, active_assignment.id DESC
                       LIMIT 1
                   ) AS directory_assignment_label,
                   e.site_id AS directory_site_id,
                   COALESCE(ee.join_date,e.created_at) AS directory_join_date,
                   ee.last_working_date AS directory_last_working_date,
                   ee.employment_type AS directory_employment_type
            FROM employees e
            LEFT JOIN employee_employments ee ON ee.employee_id=e.id AND ee.deleted_at IS NULL
            LEFT JOIN employee_personal_profiles pp ON pp.employee_id=e.id AND pp.deleted_at IS NULL
            LEFT JOIN departments directory_department
              ON directory_department.id = COALESCE(ee.organization_unit_id, ee.department_id)
             AND directory_department.deleted_at IS NULL
             AND directory_department.tenant_id = COALESCE(ee.tenant_id, e.tenant_id)
            WHERE {where} ORDER BY {sort} {direction}, e.id {direction}
        """
        query_params = list(params)
        if not export_all:
            sql += " LIMIT ? OFFSET ?"
            query_params.extend([per_page, (page - 1) * per_page])
        rows = [dict(row) for row in self.conn.execute(sql, tuple(query_params)).fetchall()]
        return {"items": rows, "total": total, "page": page, "per_page": per_page, "pages": max(1, (total + per_page - 1) // per_page)}
