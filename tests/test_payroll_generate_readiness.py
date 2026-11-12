"""Tests for Payroll Generation Readiness Diagnostic Tool."""
import sqlite3
import pytest

import app as p
from services.payroll_generate_readiness import (
    evaluate_employee_generate_readiness,
    evaluate_project_generate_readiness,
)
from tests.test_payroll_batch1_safety import payroll


def test_evaluate_employee_missing_salary_and_timesheet(payroll):
    application, actor, pid, _ = payroll
    conn = p._db_connect()
    try:
        # Create an employee in site 50300
        conn.execute("""
            INSERT INTO employees (id, tenant_id, nik, email, name, no_hp, address, gender, status_nikah, is_active)
            VALUES (8801, 50100, 'NIK-8801', 'tester_readiness_1@test.local', 'Tester Readiness 1', '0812345678', 'Jl. Test 1', 'L', 'TK', 1)
        """)
        conn.execute("""
            INSERT INTO assignments (tenant_id, employee_id, employee_user_id, site_id, start_date, status)
            VALUES (50100, 8801, ?, 50300, '2026-01-01', 'ACTIVE')
        """, (actor.id,))
        conn.commit()

        result = evaluate_employee_generate_readiness(
            conn,
            tenant_id=50100,
            site_id=50300,
            employee_id=8801,
            period="2026-05",
            period_start="2026-04-16",
            period_end="2026-05-15",
        )

        assert result["is_ready"] is False
        assert result["gross_ready"] is False
        assert result["net_ready"] is False
        assert result["status"] == "BLOCKED"
        assert len(result["blockers"]) >= 2
        # Should explain salary and timesheet missing
        assert any("Gaji Pokok belum ada" in b for b in result["blockers"])
        assert any("Timesheet" in b for b in result["blockers"])
        assert "BELUM BISA di-generate" in result["explanation"]
        assert "Tester Readiness 1" in result["explanation"]
    finally:
        conn.close()


def test_evaluate_employee_with_timesheet_and_fallback_salary(payroll):
    application, actor, pid, _ = payroll
    conn = p._db_connect()
    try:
        # Create employee with profile and approved/locked timesheet + overtime lock
        conn.execute("""
            INSERT INTO employees (id, tenant_id, nik, email, name, no_hp, address, gender, status_nikah, is_active)
            VALUES (8802, 50100, 'NIK-8802', 'tester_readiness_2@test.local', 'Tester Readiness 2', '0812345679', 'Jl. Test 2', 'L', 'TK', 1)
        """)
        conn.execute("""
            INSERT INTO assignments (tenant_id, employee_id, employee_user_id, site_id, start_date, status)
            VALUES (50100, 8802, ?, 50300, '2026-01-01', 'ACTIVE')
        """, (actor.id,))
        conn.execute("""
            INSERT INTO payroll_employee_profiles (employee_id, site_id, salary_base, late_deduction_rate, absent_deduction_rate, created_at, updated_at)
            VALUES (8802, 50300, 6000000.0, 50000.0, 100000.0, '2026-01-01', '2026-01-01')
        """)
        conn.execute("""
            INSERT INTO timesheets (id, tenant_id, timesheet_key, contract_version, attendance_calculation_version, summary_json, source_calculation_ids_json, employee_id, site_id, period_start, period_end, status, locked_at, is_active, timesheet_version, created_at, updated_at)
            VALUES (7701, 50100, 'ts-8802-2026-05', 'timesheet.v1', 'v1', '{}', '[]', 8802, 50300, '2026-04-16', '2026-05-15', 'approved', '2026-05-16 10:00:00', 1, 1, '2026-05-16', '2026-05-16')
        """)
        conn.execute("""
            INSERT INTO overtime_period_locks (id, tenant_id, timesheet_id, employee_id, period_start, period_end, status, locked_at, is_active, lock_version, reason, created_at)
            VALUES (9901, 50100, 7701, 8802, '2026-04-16', '2026-05-15', 'locked', '2026-05-16 10:00:00', 1, 1, 'UAT Monthly Lock', '2026-05-16')
        """)
        conn.commit()

        result = evaluate_employee_generate_readiness(
            conn,
            tenant_id=50100,
            site_id=50300,
            employee_id=8802,
            period="2026-05",
            period_start="2026-04-16",
            period_end="2026-05-15",
        )

        assert result["is_ready"] is True
        assert result["gross_ready"] is True
        assert result["net_ready"] is True
        assert result["status"] == "READY"
        assert len(result["blockers"]) == 0
        assert "SIAP untuk Generate Payroll" in result["explanation"]
        assert result["details"]["salary"]["ready"] is True
        assert result["details"]["salary"]["amount"] == 6000000.0
        assert result["details"]["timesheet"]["ready"] is True
        assert result["details"]["overtime"]["ready"] is True
    finally:
        conn.close()


def test_api_payroll_generate_readiness(payroll):
    application, actor, pid, _ = payroll
    with application.test_request_context(
        "/api/payroll/generate-readiness?site_id=50300&period=2026-05",
        method="GET"
    ):
        p.session["user"] = {"tenant_id": actor.tenant_id}
        response = application.make_response(application.view_functions["payroll_generate_readiness"]())
        assert response.status_code == 200
        body = response.get_json()
        assert body["ok"] is True
        data = body["data"]
        assert data["site_id"] == 50300
        assert data["period"] == "2026-05"
        assert "total_employees" in data
        assert "ready_count" in data
        assert "blocked_count" in data
        assert "overall_status" in data
        assert "overall_title" in data
        assert "overall_status_code" in data
        assert "unready_count" in data
        assert "gross_ready_count" in data
        assert "gross_status" in data
        assert any(t in data["overall_title"] for t in ("Siap", "Belum", "Tidak Ada"))
        assert "employees" in data
        assert isinstance(data["employees"], list)


def test_project_generate_readiness_overall_status_and_blockers(payroll):
    application, actor, pid, _ = payroll
    conn = p._db_connect()
    try:
        # Create 2 employees in site 50300: one ready, one blocked
        conn.execute("""
            INSERT INTO employees (id, tenant_id, nik, email, name, no_hp, address, gender, status_nikah, is_active)
            VALUES (8803, 50100, 'NIK-8803', 'tester_readiness_3@test.local', 'Tester Readiness 3', '0812345680', 'Jl. Test 3', 'L', 'TK', 1)
        """)
        conn.execute("""
            INSERT INTO assignments (tenant_id, employee_id, employee_user_id, site_id, start_date, status)
            VALUES (50100, 8803, ?, 50300, '2026-01-01', 'ACTIVE')
        """, (actor.id,))

        conn.execute("""
            INSERT INTO employees (id, tenant_id, nik, email, name, no_hp, address, gender, status_nikah, is_active)
            VALUES (8804, 50100, 'NIK-8804', 'tester_readiness_4@test.local', 'Tester Readiness 4', '0812345681', 'Jl. Test 4', 'L', 'TK', 1)
        """)
        conn.execute("""
            INSERT INTO assignments (tenant_id, employee_id, employee_user_id, site_id, start_date, status)
            VALUES (50100, 8804, ?, 50300, '2026-01-01', 'ACTIVE')
        """, (actor.id,))
        conn.execute("""
            INSERT INTO payroll_employee_profiles (employee_id, site_id, salary_base, created_at, updated_at)
            VALUES (8804, 50300, 5500000.0, '2026-01-01', '2026-01-01')
        """)
        conn.execute("""
            INSERT INTO timesheets (id, tenant_id, timesheet_key, contract_version, attendance_calculation_version, summary_json, source_calculation_ids_json, employee_id, site_id, period_start, period_end, status, locked_at, is_active, timesheet_version, created_at, updated_at)
            VALUES (7704, 50100, 'ts-8804-2026-05', 'timesheet.v1', 'v1', '{}', '[]', 8804, 50300, '2026-04-16', '2026-05-15', 'approved', '2026-05-16 10:00:00', 1, 1, '2026-05-16', '2026-05-16')
        """)
        conn.execute("""
            INSERT INTO overtime_period_locks (id, tenant_id, timesheet_id, employee_id, period_start, period_end, status, locked_at, is_active, lock_version, reason, created_at)
            VALUES (9904, 50100, 7704, 8804, '2026-04-16', '2026-05-15', 'locked', '2026-05-16 10:00:00', 1, 1, 'UAT Lock', '2026-05-16')
        """)
        conn.commit()

        project_res = evaluate_project_generate_readiness(
            conn,
            tenant_id=50100,
            site_id=50300,
            period="2026-05",
            period_start="2026-04-16",
            period_end="2026-05-15",
            site_dict={"name": "Project UAT 50300", "payroll_cutoff_scheme": "MID_MONTH"}
        )

        assert project_res["total_employees"] >= 2
        assert project_res["blocked_count"] >= 1
        assert project_res["ready_count"] >= 1
        assert project_res["overall_status_code"] == "PARTIAL_BLOCKED"
        assert "Ada yang Belum Siap" in project_res["overall_title"]
        assert project_res["gross_ready_count"] >= 1
        assert project_res["is_partial_blocked"] is True

        unready_emp = [e for e in project_res["employees"] if e["employee_id"] == 8803][0]
        assert unready_emp["is_ready"] is False
        assert len(unready_emp["blockers"]) >= 2
        assert unready_emp["employee_nik"] == "NIK-8803"
    finally:
        conn.close()
