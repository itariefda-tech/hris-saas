"""Comprehensive regression test suite for the 5 Payroll Recommendations (Phase 6).

Verifies:
1. Fallback Inheritance to Employee Form (GET /api/payroll/profile).
2. Approval & Lifecycle Transition for Project Position Rates (POST /api/payroll/compensation/project-rates/approve-drafts).
3. Idempotency Header & Concurrency Guard on /api/payroll/generate.
4. Dynamic Loan / Kasbon Deductions in _calculate_payroll.
5. Cohort Batch Generate for Project Scope (POST /api/payroll/generate-batch).
"""
import json
import sqlite3
import pytest

import app as p
from services.payroll_compensation import install_schema
from tests.test_payroll_batch1_safety import payroll, call


def test_fallback_project_position_rate_in_profile(payroll, monkeypatch):
    """Recommendation 1: When employee has no individual profile, inherit Project Position Rate."""
    application, actor, pid, _ = payroll
    conn = p._db_connect()
    try:
        install_schema(conn)
        # Create a new employee without a payroll profile
        conn.execute("""
            INSERT INTO employees (id, tenant_id, nik, email, name, no_hp, address, gender, status_nikah, is_active)
            VALUES (9001, 50100, 'NIK-9001', 'worker_fallback@test.local', 'Worker Fallback', '08123456789', 'Jl. Test', 'L', 'TK', 1)
        """)
        # Assign to site 50300 with position 100
        conn.execute("""
            INSERT INTO positions (id, tenant_id, name, status, is_active, created_at)
            VALUES (100, 50100, 'Security Guard', 'ACTIVE', 1, '2026-01-01')
        """)
        conn.execute("""
            INSERT INTO assignments (tenant_id, employee_id, employee_user_id, site_id, position_id, start_date, status)
            VALUES (50100, 9001, ?, 50300, 100, '2026-01-01', 'ACTIVE')
        """, (actor.id,))
        # Create compensation record and revision for site 50300 and position 100
        conn.execute("""
            INSERT INTO payroll_compensation_records (id, tenant_id, record_type, site_id, position_id, record_key, created_by_user_id, created_at)
            VALUES (2001, 50100, 'SITE_POSITION_RATE', 50300, 100, 'rec-2001', ?, '2026-01-01')
        """, (actor.id,))
        conn.execute("""
            INSERT INTO payroll_compensation_revisions
            (id, tenant_id, record_id, revision_key, version_no, status, state_revision, policy_version, reason, source_manifest_json, effective_from, created_by_user_id, created_at)
            VALUES (3001, 50100, 2001, 'rev-3001', 1, 'DRAFT', 1, 'v1', 'Setup test', '{}', '2026-01-01', ?, '2026-01-01')
        """, (actor.id,))
        conn.execute("""
            INSERT INTO payroll_compensation_lines (tenant_id, revision_id, component_code, component_version, component_snapshot_json, value_decimal, currency, unit)
            VALUES
                (50100, 3001, 'BASE', 1, '{}', 4750000, 'IDR', 'MONTHLY'),
                (50100, 3001, 'POSITION_ALLOWANCE', 1, '{}', 350000, 'IDR', 'MONTHLY'),
                (50100, 3001, 'DAILY_ALLOWANCE', 1, '{}', 200000, 'IDR', 'MONTHLY'),
                (50100, 3001, 'OTHER_DEDUCTION', 1, '{}', 45000, 'IDR', 'MONTHLY')
        """)
        conn.commit()
    finally:
        conn.close()

    # Call GET /api/payroll/profile
    with application.test_request_context(
        "/api/payroll/profile?email=worker_fallback@test.local&site_id=50300&period=2026-07",
        method="GET"
    ):
        p.session["user"] = {"tenant_id": actor.tenant_id}
        response = application.make_response(application.view_functions["payroll_profile"]())
        assert response.status_code == 200
        body = response.get_json()
        assert body["ok"] is True
        data = body["data"]
        assert data.get("is_fallback") is True
        assert data.get("salary_base") == 4750000.0
        assert data.get("potongan_telat_rate") == 45000.0
        assert data.get("allowances", {}).get("jabatan") == 350000.0
        assert data.get("allowances", {}).get("makan") == 200000.0
        assert data.get("fallback_position_name") == "Security Guard"


def test_project_rates_approve_drafts(payroll):
    """Recommendation 2: Batch approve draft rates for a project scope."""
    application, actor, pid, _ = payroll
    conn = p._db_connect()
    try:
        install_schema(conn)
        conn.execute("""
            INSERT INTO positions (id, tenant_id, name, status, is_active, created_at)
            VALUES (101, 50100, 'Field Supervisor', 'ACTIVE', 1, '2026-01-01')
        """)
        conn.execute("""
            INSERT INTO payroll_compensation_records (id, tenant_id, record_type, site_id, position_id, record_key, created_by_user_id, created_at)
            VALUES (2002, 50100, 'SITE_POSITION_RATE', 50300, 101, 'rec-2002', ?, '2026-01-01')
        """, (actor.id,))
        conn.execute("""
            INSERT INTO payroll_compensation_revisions
            (id, tenant_id, record_id, revision_key, version_no, status, state_revision, policy_version, reason, source_manifest_json, effective_from, created_by_user_id, created_at)
            VALUES (3002, 50100, 2002, 'rev-3002', 1, 'DRAFT', 1, 'v1', 'Setup test', '{}', '2026-01-01', ?, '2026-01-01')
        """, (actor.id,))
        conn.commit()
    finally:
        conn.close()

    with application.test_request_context(
        "/api/payroll/compensation/project-rates/approve-drafts",
        method="POST",
        json={"site_id": 50300}
    ):
        p.session["user"] = {"tenant_id": actor.tenant_id}
        response = application.make_response(
            application.view_functions["payroll_compensation_project_rates_approve_drafts"]()
        )
        assert response.status_code == 200
        body = response.get_json()
        assert body["ok"] is True
        assert body["approved_count"] >= 1
        assert 3002 in body["approved_revision_ids"]

    # Verify db status is now APPROVED
    conn = p._db_connect()
    try:
        rev = conn.execute("SELECT status, state_revision FROM payroll_compensation_revisions WHERE id = 3002").fetchone()
        assert rev["status"] == "APPROVED"
        assert rev["state_revision"] == 2
    finally:
        conn.close()


def test_idempotency_guard_on_payroll_generate(payroll):
    """Recommendation 4: Replay cached response when Idempotency-Key is repeated."""
    application, actor, pid, _ = payroll
    headers = {"Idempotency-Key": "test-key-phase6-alpha-99"}

    # First call
    with application.test_request_context(
        "/api/payroll/generate",
        method="POST",
        headers=headers,
        json={
            "employee_email": "stage5@test.local",
            "period": "2026-07",
            "salary_base": 10000000,
            "site_id": 50300,
        }
    ):
        p.session["user"] = {"tenant_id": actor.tenant_id}
        response = application.make_response(application.view_functions["payroll_generate"]())
        assert response.status_code == 200
        body1 = response.get_json()
        assert body1["ok"] is True
        assert body1.get("idempotent_replay") is not True

    # Second call with identical idempotency key
    with application.test_request_context(
        "/api/payroll/generate",
        method="POST",
        headers=headers,
        json={
            "employee_email": "stage5@test.local",
            "period": "2026-07",
            "salary_base": 10000000,
            "site_id": 50300,
        }
    ):
        p.session["user"] = {"tenant_id": actor.tenant_id}
        response = application.make_response(application.view_functions["payroll_generate"]())
        assert response.status_code == 200
        body2 = response.get_json()
        assert body2["ok"] is True
        assert body2.get("idempotent_replay") is True
        assert body2["message"] == body1["message"]


def test_dynamic_loan_deductions_in_calculate_payroll(payroll):
    """Recommendation 5: Active loan installments are automatically resolved into deductions['loan']."""
    application, actor, pid, _ = payroll
    conn = p._db_connect()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS employee_loans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tenant_id INTEGER,
                employee_id INTEGER NOT NULL,
                site_id INTEGER,
                loan_type TEXT DEFAULT 'KASBON',
                total_amount REAL NOT NULL,
                monthly_installment REAL NOT NULL,
                installment_count INTEGER NOT NULL,
                start_period TEXT NOT NULL,
                status TEXT DEFAULT 'APPROVED',
                created_at TEXT NOT NULL
            )
        """)
        # 3 monthly installments of 250,000 starting in 2026-06 (periods: 2026-06, 2026-07, 2026-08)
        conn.execute("""
            INSERT INTO employee_loans
            (tenant_id, employee_id, site_id, total_amount, monthly_installment, installment_count, start_period, status, created_at)
            VALUES (50100, 50500, 50300, 750000, 250000, 3, '2026-06', 'APPROVED', '2026-06-01')
        """)
        conn.commit()
    finally:
        conn.close()

    # Active period (2026-07 is month 2 of 3)
    calc1 = p._calculate_payroll("stage5@test.local", "2026-07", 10000000.0, site_id=50300)
    assert calc1.get("deductions", {}).get("loan") == 250000.0

    # Inactive period (a completed loan that ended before 2026-07)
    conn = p._db_connect()
    try:
        conn.execute("DELETE FROM employee_loans WHERE employee_id = 50500")
        conn.execute("""
            INSERT INTO employee_loans
            (tenant_id, employee_id, site_id, total_amount, monthly_installment, installment_count, start_period, status, created_at)
            VALUES (50100, 50500, 50300, 200000, 100000, 2, '2026-01', 'APPROVED', '2026-01-01')
        """)
        conn.commit()
    finally:
        conn.close()

    calc2 = p._calculate_payroll("stage5@test.local", "2026-07", 10000000.0, site_id=50300)
    assert calc2.get("deductions", {}).get("loan", 0.0) == 50000.0


def test_project_cohort_batch_generate(payroll):
    """Recommendation 3: Cohort Batch Generate for Project Scope."""
    application, actor, pid, _ = payroll
    # stage5@test.local has settled timesheet and approved overtime authority in site 50300 for 2026-07
    with application.test_request_context(
        "/api/payroll/generate-batch",
        method="POST",
        headers={"Idempotency-Key": "batch-idemp-test-01"},
        json={
            "site_id": 50300,
            "period": "2026-07",
            "potongan_telat_rate": 50000,
            "potongan_absen_rate": 100000,
        }
    ):
        p.session["user"] = {"tenant_id": actor.tenant_id}
        response = application.make_response(application.view_functions["payroll_generate_batch"]())
        assert response.status_code == 200
        body = response.get_json()
        assert body["ok"] is True
        assert body["total"] >= 1
        assert body["succeeded"] >= 1
        assert len(body["records"]) >= 1

    # Idempotent replay of batch
    with application.test_request_context(
        "/api/payroll/generate-batch",
        method="POST",
        headers={"Idempotency-Key": "batch-idemp-test-01"},
        json={
            "site_id": 50300,
            "period": "2026-07",
        }
    ):
        p.session["user"] = {"tenant_id": actor.tenant_id}
        response = application.make_response(application.view_functions["payroll_generate_batch"]())
        assert response.status_code == 200
        body2 = response.get_json()
        assert body2["ok"] is True
        assert body2.get("idempotent_replay") is True
