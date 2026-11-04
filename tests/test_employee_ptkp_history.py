import sqlite3
import pytest
from decimal import Decimal
import app as p
from services.payroll_pph21 import (
    PTKP, CATEGORY, normalize, finance_tax, Pph21Error
)


@pytest.fixture
def ptkp_test_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test_ptkp.db"
    monkeypatch.setattr(p, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-ptkp-history")
    p._init_db()

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT OR IGNORE INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (1, 'Test PTKP Tenant', 'test-ptkp-tenant', 'outsourcing_workforce', 'active', '2026-05-01 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO users (id, email, name, role, password_hash, is_active, tier, tenant_id, created_at)
            VALUES (901, 'admin.ptkp@test.local', 'Admin PTKP', 'hr_superadmin', 'hash', 1, 'enterprise', 1, '2026-05-01 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT OR REPLACE INTO tenant_settings (
                tenant_id, timezone, locale, attendance_policy_json,
                payroll_policy_json, api_policy_json, module_preferences_json,
                company_profile_required, company_profile_completed, company_profile_completed_at,
                created_at, updated_at
            ) VALUES (1, 'Asia/Jakarta', 'id-ID', '{}', '{}', '{}', '{}', 0, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT OR REPLACE INTO company_profiles (
                tenant_id, company_name, legal_name, country, timezone,
                address_line_1, address_line_2, province, city, district, village, postal_code,
                is_completed, completed_at, created_at, updated_at
            ) VALUES (
                1, 'PT Test PTKP', 'PT Test PTKP Legal', 'Indonesia', 'Asia/Jakarta',
                'Jl Sudirman No 1', 'Lantai 5', 'DKI Jakarta', 'Jakarta Selatan', 'Kebayoran Baru', 'Senayan', '12190',
                1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO employees (
                id, nik, name, email, no_hp, address, gender, is_active,
                created_at, tenant_id, employee_number, status_nikah, number_of_dependents
            ) VALUES (
                1001, 'EMP-1001', 'Budi Santoso', 'budi.santoso@test.local',
                '0812345678', 'Jl Melati No 1', 'Laki-laki', 1,
                '2026-05-01 08:00:00', 1, 'EMP-1001', 'Menikah', 1
            )
            """
        )
        p._ensure_employee_core7_phase7_schema(conn)
        conn.commit()
    finally:
        conn.close()
    return db_path


def _login_client(client):
    with client.session_transaction() as sess:
        sess["user"] = {
            "id": 901,
            "email": "admin.ptkp@test.local",
            "role": "hr_superadmin",
            "name": "Admin PTKP",
            "tier": "enterprise",
            "tenant_id": 1,
        }
        sess["csrf_token"] = "csrf-ptkp-test"


def test_ptkp_code_normalization():
    assert p._normalize_ptkp_code("tk0") == "TK/0"
    assert p._normalize_ptkp_code("TK/0") == "TK/0"
    assert p._normalize_ptkp_code("k1") == "K/1"
    assert p._normalize_ptkp_code("K/1") == "K/1"
    assert p._normalize_ptkp_code("ki0") == "K/I/0"
    assert p._normalize_ptkp_code("K/I/0") == "K/I/0"
    assert p._normalize_ptkp_code("KI2") == "K/I/2"
    assert p._normalize_ptkp_code("K/I/3") == "K/I/3"


def test_ptkp_nominals_and_categories():
    assert PTKP["TK0"] == 54_000_000
    assert PTKP["TK1"] == 58_500_000
    assert PTKP["TK2"] == 63_000_000
    assert PTKP["TK3"] == 67_500_000
    assert PTKP["K0"] == 58_500_000
    assert PTKP["K1"] == 63_000_000
    assert PTKP["K2"] == 67_500_000
    assert PTKP["K3"] == 72_000_000
    assert PTKP["KI0"] == 112_500_000
    assert PTKP["KI1"] == 117_000_000
    assert PTKP["KI2"] == 121_500_000
    assert PTKP["KI3"] == 126_000_000

    # All KI are TER Category C under PP58/2023
    assert CATEGORY["KI0"] == "C"
    assert CATEGORY["KI1"] == "C"
    assert CATEGORY["KI2"] == "C"
    assert CATEGORY["KI3"] == "C"


def test_employee_update_saves_ptkp_and_spouse_toggle(ptkp_test_db):
    flask_app = p.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login_client(client)
        resp = client.post(
            "/dashboard/admin/employees/1001/update",
            data={
                "csrf_token": "csrf-ptkp-test",
                "name": "Budi Santoso",
                "employee_number": "EMP-1001",
                "email": "budi.santoso@test.local",
                "no_hp": "0812345678",
                "address": "Jl Melati No 1",
                "gender": "Laki-laki",
                "status_nikah": "married",
                "marital_status": "married",
                "number_of_dependents": "2",
                "spouse_has_income": "1",
                "ptkp_status": "K/I/2",
                "tax_number": "1234567890123456",
            },
            follow_redirects=False,
        )
        assert resp.status_code == 302

    conn = sqlite3.connect(ptkp_test_db)
    conn.row_factory = sqlite3.Row
    try:
        profile = conn.execute(
            "SELECT * FROM employee_payroll_finance_profiles WHERE employee_id = 1001"
        ).fetchone()
        assert profile is not None
        assert profile["spouse_has_income"] == 1
        assert p._normalize_ptkp_code(profile["ptkp_status"]) == "K/I/2"

        # Check history was recorded
        history = conn.execute(
            "SELECT * FROM employee_ptkp_history WHERE employee_id = 1001 AND deleted_at IS NULL"
        ).fetchall()
        assert len(history) >= 1
        latest = history[-1]
        assert latest["ptkp_status"] == "K/I/2"
        assert latest["nominal"] == 121_500_000
        assert latest["spouse_has_income"] == 1
        assert latest["number_of_dependents"] == 2
    finally:
        conn.close()


def test_ptkp_history_api_get_post_and_delete(ptkp_test_db):
    flask_app = p.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login_client(client)

        # 1. GET history (initially empty)
        res = client.get("/dashboard/admin/employees/1001/ptkp-history")
        assert res.status_code == 200
        data = res.get_json()
        assert data["ok"] is True
        assert data["employee_name"] == "Budi Santoso"
        assert len(data["history"]) == 0

        # 2. POST history: Mei 2026 s/d Juli 2026 as TK/0
        post_res = client.post(
            "/dashboard/admin/employees/1001/ptkp-history",
            json={
                "effective_month": "2026-05",
                "effective_month_end": "2026-07",
                "marital_status": "single",
                "number_of_dependents": 0,
                "spouse_has_income": 0,
                "ptkp_status": "TK/0",
                "reason": "Status awal masa Mei 2026 UAT",
            },
            headers={"X-CSRF-Token": "csrf-ptkp-test"},
        )
        assert post_res.status_code == 200
        assert post_res.get_json()["ok"] is True

        # 3. POST history: Agustus 2026 to present as K/1
        post_res2 = client.post(
            "/dashboard/admin/employees/1001/ptkp-history",
            json={
                "effective_month": "2026-08",
                "effective_month_end": "",
                "marital_status": "married",
                "number_of_dependents": 1,
                "spouse_has_income": 0,
                "ptkp_status": "K/1",
                "reason": "Menikah & punya anak 1",
            },
            headers={"X-CSRF-Token": "csrf-ptkp-test"},
        )
        assert post_res2.status_code == 200

        # 4. GET history: should have 2 entries ordered by effective_month DESC
        res2 = client.get("/dashboard/admin/employees/1001/ptkp-history")
        hist = res2.get_json()["history"]
        assert len(hist) == 2
        assert hist[0]["effective_month"] == "2026-08"
        assert hist[0]["ptkp_status"] == "K/1"
        assert hist[0]["nominal"] == 63_000_000
        assert hist[1]["effective_month"] == "2026-05"
        assert hist[1]["ptkp_status"] == "TK/0"
        assert hist[1]["nominal"] == 54_000_000

        # 5. Delete an entry
        del_id = hist[0]["id"]
        del_res = client.post(
            f"/dashboard/admin/employees/1001/ptkp-history/{del_id}/delete",
            json={},
            headers={"X-CSRF-Token": "csrf-ptkp-test"},
        )
        assert del_res.status_code == 200

        # Verify only 1 remaining
        res3 = client.get("/dashboard/admin/employees/1001/ptkp-history")
        assert len(res3.get_json()["history"]) == 1


def test_finance_tax_resolves_historical_ptkp_by_period(ptkp_test_db):
    conn = sqlite3.connect(ptkp_test_db)
    conn.row_factory = sqlite3.Row
    try:
        # Seed May 2026 as TK/0
        conn.execute(
            """
            INSERT INTO employee_ptkp_history (
                tenant_id, employee_id, ptkp_status, nominal, marital_status,
                number_of_dependents, spouse_has_income, effective_month, effective_month_end,
                reason, created_at
            ) VALUES (1, 1001, 'TK/0', 54000000, 'single', 0, 0, '2026-05', '2026-07', 'Masa Mei', '2026-05-01')
            """
        )
        # Seed August 2026 to present as K/I/1
        conn.execute(
            """
            INSERT INTO employee_ptkp_history (
                tenant_id, employee_id, ptkp_status, nominal, marital_status,
                number_of_dependents, spouse_has_income, effective_month, effective_month_end,
                reason, created_at
            ) VALUES (1, 1001, 'K/I/1', 117000000, 'married', 1, 1, '2026-08', NULL, 'Masa Agustus', '2026-08-01')
            """
        )
        conn.commit()

        # For period 2026-05 (Mei 2026) -> should resolve to TK0
        tax_may = finance_tax(conn, tenant_id=1, employee_id=1001, period='2026-05')
        assert tax_may["ptkp_status"] == "TK0"

        # For period 2026-06 (Juni 2026) -> should resolve to TK0
        tax_june = finance_tax(conn, tenant_id=1, employee_id=1001, period='2026-06')
        assert tax_june["ptkp_status"] == "TK0"

        # For period 2026-08 (Agustus 2026) -> should resolve to KI1
        tax_aug = finance_tax(conn, tenant_id=1, employee_id=1001, period='2026-08')
        assert tax_aug["ptkp_status"] == "KI1"

        # For period 2026-11 (November 2026) -> should resolve to KI1
        tax_nov = finance_tax(conn, tenant_id=1, employee_id=1001, period='2026-11')
        assert tax_nov["ptkp_status"] == "KI1"
    finally:
        conn.close()
