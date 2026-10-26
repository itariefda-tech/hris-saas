import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services import logistics_onboarding


def _setup_db():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript("""
      CREATE TABLE employees (
        id INTEGER PRIMARY KEY,
        nik TEXT,
        employee_number TEXT,
        full_name TEXT,
        name TEXT,
        email TEXT,
        tenant_id INTEGER DEFAULT 1,
        deleted_at TEXT
      );
      CREATE TABLE sites (
        id INTEGER PRIMARY KEY,
        name TEXT,
        client_id INTEGER,
        tenant_id INTEGER DEFAULT 1
      );
      CREATE TABLE assignments (
        id INTEGER PRIMARY KEY,
        employee_id INTEGER,
        site_id INTEGER,
        job_title TEXT,
        status TEXT,
        tenant_id INTEGER DEFAULT 1
      );
    """)
    conn.execute("INSERT INTO employees VALUES(101, 'SEC-001', 'SEC-001', 'WIWIT', 'WIWIT', 'wiwit@example.test', 1, NULL)")
    conn.execute("INSERT INTO sites VALUES(201, 'PMR Bitung', 10, 1)")
    conn.execute("INSERT INTO assignments VALUES(301, 101, 201, 'Security', 'ACTIVE', 1)")
    return conn


def test_schema_and_defaults():
    conn = _setup_db()
    logistics_onboarding.ensure_schema(conn)

    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    assert "employee_onboarding_checklists" in tables
    assert "employee_registration_fees" in tables
    assert "employee_recruitment_admin_docs" in tables
    assert "employee_logistics_distributions" in tables

    docs = logistics_onboarding.DEFAULT_RECRUITMENT_ADMIN_DOCS
    assert len(docs) == 6
    assert any(d["code"] == "reg_statement" for d in docs)
    assert any(d["code"] == "bank_account_form" for d in docs)

    items = logistics_onboarding.DEFAULT_LOGISTICS_ITEMS
    assert len(items) == 34
    assert any(i["code"] == "seragam_pdh" for i in items)
    assert any(i["code"] == "sepatu_pdl" for i in items)
    assert any(i["code"] == "pr24" for i in items)


def test_fee_breakdown_calculation():
    calc = logistics_onboarding.calculate_fee_breakdown(1500000, 250000, 3)
    assert calc["total_fee"] == 1500000.0
    assert calc["down_payment"] == 250000.0
    assert calc["remaining_balance"] == 1250000.0
    assert calc["tenor_months"] == 3
    assert calc["monthly_installment"] == 416666.67

    calc2 = logistics_onboarding.calculate_fee_breakdown(2500000, 0, 6)
    assert calc2["remaining_balance"] == 2500000.0
    assert calc2["monthly_installment"] == 416666.67


def test_create_and_get_checklist_wiwit_form():
    conn = _setup_db()
    logistics_onboarding.ensure_schema(conn)

    payload = {
        "employee_id": 101,
        "site_id": 201,
        "assignment_id": 301,
        "candidate_name": "WIWIT",
        "project_name": "PMR Bitung",
        "position_name": "Security",
        "form_date": "2026-10-19",
        "operational_induction_passed": 1,
        "induction_date": "2026-10-19",
        "completeness_status": "KURANG",
        "shortage_items": ["1. Kaos kaki"],
        "notes": "Menunggu kiriman kaos kaki tambahan dari gudang pusat.",
        "registration_fee": {
            "payment_date": "2026-10-19",
            "duty_start_date": "2026-10-20",
            "total_fee": 1500000,
            "down_payment": 250000,
            "tenor_months": 3,
            "deduction_start_period": "2026-12-01",
            "cashier_name": "Siti",
            "receiver_name": "Budi",
            "hrd_officer_name": "Dewi",
        },
        "admin_docs": [
            {"code": "reg_statement", "name": "Surat Pernyataan Registrasi", "is_checked": 1},
            {"code": "bank_account_form", "name": "Form Rekening Bank", "is_checked": 1},
            {"code": "pre_employment_induction", "name": "Pre Employment Induction", "is_checked": 1},
            {"code": "assignment_letter_spt", "name": "Surat Tugas (SPT)", "is_checked": 1},
            {"code": "training_statement", "name": "Surat Pernyataan Training", "is_checked": 0},
            {"code": "photo", "name": "Foto", "is_checked": 0},
        ],
        "logistics_items": [
            {"category": "UNIFORM_SHOES", "code": "seragam_pdh", "name": "Seragam PDH", "size": "L", "quantity": 1},
            {"category": "UNIFORM_SHOES", "code": "seragam_pdl", "name": "Seragam PDL", "size": "L", "quantity": 1},
            {"category": "UNIFORM_SHOES", "code": "sepatu_pdh", "name": "Sepatu PDH", "size": "43", "quantity": 1},
            {"category": "UNIFORM_SHOES", "code": "sepatu_pdl", "name": "Sepatu PDL", "size": "43", "quantity": 1},
            {"category": "ACCESSORIES", "code": "kopel_hitam", "name": "Kopel Hitam", "size": "", "quantity": 1},
            {"category": "ACCESSORIES", "code": "talikur_pluit_hitam", "name": "Talikur Pluit Hitam", "size": "", "quantity": 1},
            {"category": "TACTICAL_ID", "code": "id_card", "name": "ID Card", "size": "", "quantity": 1},
            {"category": "TACTICAL_ID", "code": "pin_kewenangan", "name": "Pin Kewenangan", "size": "", "quantity": 1},
        ]
    }

    created = logistics_onboarding.create_checklist(conn, payload, user_id=10)
    assert created["id"] is not None
    assert created["candidate_name"] == "WIWIT"
    assert created["completeness_status"] == "KURANG"
    assert created["operational_induction_passed"] == 1
    assert created["induction_date"] == "2026-10-19"

    reg = created["registration_fee"]
    assert reg["total_fee"] == 1500000.0
    assert reg["down_payment"] == 250000.0
    assert reg["remaining_balance"] == 1250000.0
    assert reg["monthly_installment"] == 416666.67
    assert reg["installment_count"] == 3
    assert reg["deduction_start_period"] == "2026-12-01"
    assert reg["status"] == "ACTIVE"

    docs = created["admin_docs"]
    assert len(docs) == 6
    checked_codes = [d["doc_code"] for d in docs if d["is_checked"] == 1]
    assert "reg_statement" in checked_codes
    assert "bank_account_form" in checked_codes
    assert "photo" not in checked_codes

    logs = created["logistics_items"]
    assert len(logs) == 8
    pdh = next(i for i in logs if i["item_code"] == "seragam_pdh")
    assert pdh["size"] == "L"
    assert pdh["quantity"] == 1


def test_update_and_sync_payroll():
    conn = _setup_db()
    logistics_onboarding.ensure_schema(conn)

    payload = {
        "employee_id": 101,
        "site_id": 201,
        "candidate_name": "WIWIT",
        "form_date": "2026-10-19",
        "registration_fee": {
            "total_fee": 1500000,
            "down_payment": 250000,
            "tenor_months": 3,
        }
    }
    created = logistics_onboarding.create_checklist(conn, payload, user_id=10)
    cid = created["id"]

    updated = logistics_onboarding.update_checklist(conn, cid, {
        "completeness_status": "LENGKAP",
        "shortage_items": [],
        "notes": "Semua seragam dan atribut sudah lengkap diserahkan.",
    }, user_id=10)

    assert updated["completeness_status"] == "LENGKAP"
    assert updated["notes"] == "Semua seragam dan atribut sudah lengkap diserahkan."

    synced = logistics_onboarding.sync_registration_fee_to_payroll(conn, cid, user_id=10)
    assert synced["status"] == "VERIFIED"
    assert synced["registration_fee"]["status"] == "SYNCED_PAYROLL"
    assert "REG-CHK" in synced["registration_fee"]["payroll_ledger_ref"]


def test_list_checklists_filtering():
    conn = _setup_db()
    logistics_onboarding.ensure_schema(conn)

    p1 = {
        "employee_id": 101,
        "site_id": 201,
        "candidate_name": "WIWIT",
        "form_date": "2026-10-19",
        "registration_fee": {"total_fee": 1500000, "down_payment": 250000, "tenor_months": 3}
    }
    logistics_onboarding.create_checklist(conn, p1)

    all_rows = logistics_onboarding.list_checklists(conn)
    assert len(all_rows) >= 1
    assert all_rows[0]["candidate_name"] == "WIWIT"
    assert all_rows[0]["remaining_balance"] == 1250000.0

    site_rows = logistics_onboarding.list_checklists(conn, site_id=201)
    assert len(site_rows) >= 1

    empty_rows = logistics_onboarding.list_checklists(conn, site_id=999)
    assert len(empty_rows) == 0


def test_flask_routes_and_api(tmp_path, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-key-12345678901234567890")
    import app as presensi

    db_path = str(tmp_path / "test_logistics_api.db")

    def _get_test_conn():
        c = sqlite3.connect(db_path)
        c.row_factory = sqlite3.Row
        return c

    # Initialize tables and seed
    init_conn = _get_test_conn()
    init_conn.executescript("""
      CREATE TABLE employees (
        id INTEGER PRIMARY KEY,
        nik TEXT,
        employee_number TEXT,
        full_name TEXT,
        name TEXT,
        email TEXT,
        tenant_id INTEGER DEFAULT 1,
        deleted_at TEXT
      );
      CREATE TABLE sites (
        id INTEGER PRIMARY KEY,
        name TEXT,
        client_id INTEGER,
        tenant_id INTEGER DEFAULT 1
      );
      CREATE TABLE assignments (
        id INTEGER PRIMARY KEY,
        employee_id INTEGER,
        site_id INTEGER,
        job_title TEXT,
        status TEXT,
        tenant_id INTEGER DEFAULT 1
      );
    """)
    init_conn.execute("INSERT INTO employees VALUES(101, 'SEC-001', 'SEC-001', 'WIWIT', 'WIWIT', 'wiwit@example.test', 1, NULL)")
    init_conn.execute("INSERT INTO sites VALUES(201, 'PMR Bitung', 10, 1)")
    init_conn.execute("INSERT INTO assignments VALUES(301, 101, 201, 'Security', 'ACTIVE', 1)")
    logistics_onboarding.ensure_schema(init_conn)
    init_conn.commit()
    init_conn.close()

    test_user = SimpleNamespace(
        id=1,
        role="hr_superadmin",
        tier="enterprise",
        tenant_id=1,
        email="hr@test.local",
        name="HR Admin",
    )
    monkeypatch.setattr(presensi, "_current_user", lambda: test_user)
    monkeypatch.setattr(presensi, "_get_user_by_id", lambda uid: {"id": 1, "email": "hr@test.local", "role": "hr_superadmin", "tier": "enterprise", "tenant_id": 1, "is_active": 1, "name": "HR Admin"})
    monkeypatch.setattr(presensi, "_effective_permissions_for", lambda u: {"manage_assignments": True, "pkwt_view": True, "logistics_view": True})
    monkeypatch.setattr(presensi, "_require_hr_or_client_admin", lambda u: None)
    monkeypatch.setattr(presensi, "_touch_user_session", lambda sid: True)
    monkeypatch.setattr(presensi, "_init_db", lambda: None)
    monkeypatch.setattr(presensi, "_ensure_demo_trial_tenant_from_env", lambda: None)
    monkeypatch.setattr(presensi, "_db_connect", _get_test_conn)

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)

    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {
                "id": 1,
                "email": "hr@test.local",
                "role": "hr_superadmin",
                "name": "HR Admin",
                "tier": "enterprise",
                "tenant_id": 1,
            }
            session["csrf_token"] = "test-csrf"
            session["session_record_id"] = 123

        headers = {"X-CSRF-Token": "test-csrf"}

        # 1. Test POST /api/onboarding-logistics
        post_res = client.post(
            "/api/onboarding-logistics",
            json={
                "employee_id": 101,
                "site_id": 201,
                "candidate_name": "WIWIT",
                "project_name": "PMR Bitung",
                "position_name": "Security",
                "form_date": "2026-10-19",
                "operational_induction_passed": 1,
                "induction_date": "2026-10-19",
                "completeness_status": "KURANG",
                "shortage_items": ["1. Kaos kaki"],
                "registration_fee": {
                    "total_fee": 1500000,
                    "down_payment": 250000,
                    "tenor_months": 3,
                    "deduction_start_period": "2026-12-01",
                },
            },
            headers=headers,
        )
        assert post_res.status_code == 201
        post_data = post_res.get_json()["data"]
        cid = post_data["id"]
        assert post_data["candidate_name"] == "WIWIT"
        assert post_data["registration_fee"]["remaining_balance"] == 1250000.0

        # 2. Test GET /api/onboarding-logistics
        get_res = client.get("/api/onboarding-logistics", headers=headers)
        assert get_res.status_code == 200
        get_data = get_res.get_json()["data"]
        assert len(get_data) >= 1
        assert any(r["candidate_name"] == "WIWIT" for r in get_data)

        # 3. Test GET /api/onboarding-logistics/<id>
        detail_res = client.get(f"/api/onboarding-logistics/{cid}", headers=headers)
        assert detail_res.status_code == 200
        detail_data = detail_res.get_json()["data"]
        assert detail_data["id"] == cid
        assert detail_data["operational_induction_passed"] == 1

        # 4. Test POST /api/onboarding-logistics/<id>/sync-payroll
        sync_res = client.post(f"/api/onboarding-logistics/{cid}/sync-payroll", json={}, headers=headers)
        assert sync_res.status_code == 200
        sync_data = sync_res.get_json()["data"]
        assert sync_data["registration_fee"]["status"] == "SYNCED_PAYROLL"
        assert "REG-CHK" in sync_data["registration_fee"]["payroll_ledger_ref"]
