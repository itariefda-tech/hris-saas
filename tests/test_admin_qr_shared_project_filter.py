from pathlib import Path
import sqlite3
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def qr_test_client(tmp_path, monkeypatch):
    db_path = tmp_path / "qr_shared_filter_test.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setattr(
        presensi,
        "_company_profile_onboarding_gate_denial",
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setenv("FLASK_SECRET", "test-secret-qr-filter")
    monkeypatch.setenv("QR_SECRET", "test-qr-secret-key-12345")
    presensi._init_db()

    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            INSERT OR IGNORE INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (1, 'PT Antigravity Nusantara', 'antigravity-nusantara', 'outsourcing_workforce', 'active', CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO users (id, email, name, role, password_hash, is_active, tier, tenant_id, created_at)
            VALUES (1, 'hr.superadmin@test.local', 'HR Superadmin', 'hr_superadmin', 'hash', 1, 'enterprise', 1, CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO tenant_settings (
                tenant_id, timezone, locale, attendance_policy_json,
                payroll_policy_json, api_policy_json, module_preferences_json,
                company_profile_required, company_profile_completed, created_at, updated_at
            ) VALUES (1, 'Asia/Jakarta', 'id-ID', '{}', '{}', '{}', '{}', 0, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT INTO clients (
                id, tenant_id, name, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, created_at
            ) VALUES (
                1, 1, 'Client Utama PT ABC', 'Jl. Jend. Sudirman No. 1', 'ops@abc.test', '021',
                'PIC', 'Ops', '0812', CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            INSERT INTO sites (id, tenant_id, client_id, name, latitude, longitude, radius_meters, created_at)
            VALUES
                (101, 1, 1, 'Head Office', -6.200000, 106.816666, 100, CURRENT_TIMESTAMP),
                (102, 1, 1, 'Project Alpha Site', -6.250000, 106.850000, 150, CURRENT_TIMESTAMP)
            """
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {
                "id": 1,
                "email": "hr.superadmin@test.local",
                "name": "HR Superadmin",
                "role": "hr_superadmin",
                "tier": "enterprise",
                "tenant_id": 1,
            }
            session["csrf_token"] = "csrf-test-token"
        yield client


def test_qr_page_shared_project_filter_structure(qr_test_client):
    response = qr_test_client.get("/dashboard/admin/qr")
    assert response.status_code == 200
    html = response.get_data(as_text=True)

    # Must contain shared project scope filter macro elements
    assert "project-scope-card" in html
    assert "project-scope-header" in html
    assert "project-scope-form" in html
    assert 'name="site_id"' in html
    assert 'id="qrSiteSelect"' in html
    assert "Project Aktif:" in html

    # Must NOT contain old Client filter
    assert 'id="qrClientSelect"' not in html
    assert "Client Operasional" not in html

    # Must contain token expiry and remaining KPI elements
    assert 'id="qrRemaining"' in html
    assert 'id="qrExpiry"' in html


def test_qr_page_shared_project_filter_explicit_selection(qr_test_client):
    response = qr_test_client.get("/dashboard/admin/qr?site_id=102")
    assert response.status_code == 200
    html = response.get_data(as_text=True)

    assert 'value="102" selected' in html
    assert "Project Alpha Site" in html


def test_qr_payload_api_without_client_id(qr_test_client):
    response = qr_test_client.get("/dashboard/admin/qr/payload?site_id=101")
    assert response.status_code == 200
    data = response.get_json()
    assert data["ok"] is True
    assert "payload_in" in data["data"]
    assert "payload_out" in data["data"]
    assert "image_in" in data["data"]
    assert "image_out" in data["data"]
    assert data["data"]["window_end"] > data["data"]["window_start"]
