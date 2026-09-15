"""Employee-self, read-only projection of approved canonical Payroll records."""
from __future__ import annotations

from flask import request


def register_payroll_routes(bp, h):
    def identity():
        actor, _, denied = h._mobile_bearer_identity()
        if denied is not None:
            return None, denied
        user, employee, tenant_id = actor
        if user.role != "employee" or not h._payroll_enabled(user):
            return None, h._mobile_error("FORBIDDEN", "Slip gaji tidak tersedia untuk akun ini.", 403)
        return (user, employee, tenant_id), None

    def projection(row, tenant_id):
        allowance = h.loads_breakdown(row["allowance_json"])
        deduction = h.loads_breakdown(row["deduction_json"])
        return {
            "reference": h._mobile_opaque_reference("pay", tenant_id, row["id"]),
            "period": str(row["period"]),
            "status": "PUBLISHED",
            "published_at": str(row["approved_at"]),
            "pay_date": row["pay_date"],
            "currency": "IDR",
            "amounts": {
                "base_salary": float(row["salary_base"] or 0),
                "gross_salary": float(row["gross_salary"] or 0),
                "allowances": float(row["tunjangan"] or 0),
                "deductions": float(row["potongan_telat"] or 0)
                    + float(row["potongan_absen"] or 0)
                    + float(row["potongan_under_minimum_work"] or 0)
                    + float(row["potongan_lain"] or 0),
                "net_salary": float(row["total_gaji"] or 0),
            },
            "attendance": {
                "working_days": int(row["working_days"] or 0),
                "attendance_days": int(row["attendance_days"] or 0),
                "leave_days": int(row["leave_days"] or 0),
                "late_days": int(row["late_days"] or 0),
                "absent_days": int(row["absent_days"] or 0),
            },
            "components": {
                "allowances": allowance if isinstance(allowance, dict) else {},
                "deductions": deduction if isinstance(deduction, dict) else {},
            },
            "document": {"available": True, "format": "in_app", "downloadable": False},
        }

    def rows(employee_id, tenant_id, cursor=0, limit=25):
        conn = h._db_connect()
        try:
            return conn.execute(
                """
                SELECT p.* FROM payroll p
                JOIN employees e ON e.id = p.employee_id
                WHERE p.employee_id = ? AND e.tenant_id = ?
                  AND lower(p.status) = 'approved' AND p.approved_at IS NOT NULL
                  AND p.official_calculation_source = 'approved_timesheet_and_overtime'
                  AND (? = 0 OR p.id < ?)
                ORDER BY p.period DESC, p.id DESC LIMIT ?
                """,
                (employee_id, tenant_id, cursor, cursor, limit),
            ).fetchall()
        finally:
            conn.close()

    @bp.get("/payroll/payslips")
    def mobile_payslip_list():
        actor, denied = identity()
        if denied is not None:
            return denied
        _user, employee, tenant_id = actor
        try:
            cursor = int(request.args.get("cursor") or 0)
            if cursor < 0:
                raise ValueError()
        except ValueError:
            return h._mobile_error("VALIDATION_FAILED", "Cursor tidak valid.", 422)
        result = rows(int(employee["id"]), int(tenant_id), cursor, 26)
        items = [projection(row, int(tenant_id)) for row in result[:25]]
        return h._mobile_success({
            "items": items,
            "next_cursor": str(result[24]["id"]) if len(result) > 25 else None,
            "privacy": "Slip gaji hanya ditampilkan di aplikasi dan tidak disimpan ke penyimpanan publik.",
        })

    @bp.get("/payroll/payslips/<reference>")
    def mobile_payslip_detail(reference):
        actor, denied = identity()
        if denied is not None:
            return denied
        user, employee, tenant_id = actor
        result = rows(int(employee["id"]), int(tenant_id), 0, 500)
        row = next((item for item in result if h.secrets.compare_digest(
            str(reference), str(h._mobile_opaque_reference("pay", tenant_id, item["id"]))
        )), None)
        if row is None:
            return h._mobile_error("PAYSLIP_NOT_FOUND", "Slip gaji tidak ditemukan.", 404)
        h._audit_sensitive_route_event(
            "payroll_access", user, target_resource=f"mobile_payslip:{row['id']}",
            action="view_mobile_payslip", entity_type="payroll", entity_id=int(row["id"]),
        )
        return h._mobile_success(projection(row, int(tenant_id)))
