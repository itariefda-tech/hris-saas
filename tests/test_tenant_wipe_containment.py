import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


@pytest.fixture()
def tenant_wipe_db(tmp_path, monkeypatch):
    db_path = tmp_path / "tenant-wipe-containment.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-tenant-wipe-containment")
    presensi._init_db()

    tenant_id = presensi._provision_tenant(
        "Containment Tenant",
        presensi.TENANT_ORG_SINGLE_BRANCH,
        slug="containment-tenant",
    )
    employee_id = presensi._create_employee(
        employee_number="CONTAIN-001",
        name="Containment Employee",
        email="containment.employee@test.local",
        no_hp="081200000001",
        address="Test Address",
        gender="L",
        status_nikah="single",
        tenant_id=tenant_id,
    )

    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (
                99, 'tenant.admin@test.local', 'Tenant Admin', 'hr_superadmin',
                'hash', 1, 'enterprise', ?, '2026-08-29 00:00:00'
            )
            """,
            (tenant_id,),
        )
        conn.execute(
            """
            INSERT INTO employee_personal_profiles (
                employee_id, personal_email, migration_source, created_at
            ) VALUES (?, 'containment.employee@test.local', 'service', '2026-08-29 00:00:00')
            """,
            (employee_id,),
        )
        conn.execute(
            """
            INSERT INTO employee_addresses (
                employee_id, address_type, address_line, is_primary,
                migration_source, created_at
            ) VALUES (?, 'registered', 'Test Address', 1, 'service', '2026-08-29 00:00:00')
            """,
            (employee_id,),
        )
        employment = conn.execute(
            """
            INSERT INTO employee_employments (
                employee_id, tenant_id, employee_number, employment_status,
                migration_source, created_at
            ) VALUES (?, ?, 'CONTAIN-001', 'active', 'service', '2026-08-29 00:00:00')
            """,
            (employee_id, tenant_id),
        )
        conn.execute(
            """
            INSERT INTO employee_employment_histories (
                employee_id, employment_id, change_type, before_json,
                after_json, changed_at
            ) VALUES (?, ?, 'employment_update', '{}', '{}', '2026-08-29 00:00:00')
            """,
            (employee_id, int(employment.lastrowid)),
        )
        conn.commit()
    finally:
        conn.close()

    return {"path": db_path, "tenant_id": tenant_id, "employee_id": employee_id}


def _owner_session(client):
    with client.session_transaction() as session:
        session["user"] = {
            "id": 0,
            "email": "owner@test.local",
            "role": presensi.OWNER_ROLE_PLATFORM,
            "name": "Owner",
            "tier": "enterprise",
        }
        session["csrf_token"] = "csrf-tenant-wipe-containment"


def _tenant_admin_session(client, tenant_id: int):
    with client.session_transaction() as session:
        session["user"] = {
            "id": 99,
            "email": "tenant.admin@test.local",
            "role": "hr_superadmin",
            "name": "Tenant Admin",
            "tier": "enterprise",
            "tenant_id": tenant_id,
        }
        session["csrf_token"] = "csrf-tenant-wipe-containment"


def _snapshot(db_path: Path, tenant_id: int) -> dict:
    conn = sqlite3.connect(db_path)
    try:
        return {
            "tenant": conn.execute("SELECT COUNT(*) FROM tenants WHERE id = ?", (tenant_id,)).fetchone()[0],
            "employee": conn.execute("SELECT COUNT(*) FROM employees WHERE tenant_id = ?", (tenant_id,)).fetchone()[0],
            "personal": conn.execute("SELECT COUNT(*) FROM employee_personal_profiles").fetchone()[0],
            "address": conn.execute("SELECT COUNT(*) FROM employee_addresses").fetchone()[0],
            "employment": conn.execute("SELECT COUNT(*) FROM employee_employments WHERE tenant_id = ?", (tenant_id,)).fetchone()[0],
            "history": conn.execute("SELECT COUNT(*) FROM employee_employment_histories").fetchone()[0],
            "wipe_events": conn.execute("SELECT COUNT(*) FROM audit_logs WHERE action = 'TENANT_WIPED'").fetchone()[0],
            "fk_violations": len(conn.execute("PRAGMA foreign_key_check").fetchall()),
        }
    finally:
        conn.close()


def test_internal_wipe_boundary_is_fail_closed_and_non_mutating(tenant_wipe_db):
    before = _snapshot(tenant_wipe_db["path"], tenant_wipe_db["tenant_id"])

    result = presensi._wipe_tenant_completely(tenant_wipe_db["tenant_id"])

    assert result == {
        "ok": False,
        "code": presensi.TENANT_WIPE_CONTAINMENT_CODE,
        "contained": True,
        "message": presensi.TENANT_WIPE_CONTAINMENT_MESSAGE,
    }
    assert _snapshot(tenant_wipe_db["path"], tenant_wipe_db["tenant_id"]) == before
    assert before["fk_violations"] == 0


@pytest.mark.parametrize("endpoint", ["wipe", "clean-records"])
def test_owner_post_routes_are_contained_without_data_loss(tenant_wipe_db, endpoint):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    before = _snapshot(tenant_wipe_db["path"], tenant_wipe_db["tenant_id"])

    with flask_app.test_client() as client:
        _owner_session(client)
        response = client.post(
            f"/platform/tenants/{tenant_wipe_db['tenant_id']}/{endpoint}",
            data={"csrf_token": "csrf-tenant-wipe-containment"},
            follow_redirects=True,
        )

    assert response.status_code == 200
    assert presensi.TENANT_WIPE_CONTAINMENT_MESSAGE in response.get_data(as_text=True)
    assert _snapshot(tenant_wipe_db["path"], tenant_wipe_db["tenant_id"]) == before


@pytest.mark.parametrize("endpoint", ["wipe", "clean-records"])
def test_tenant_admin_cannot_call_platform_wipe_routes(tenant_wipe_db, endpoint):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    before = _snapshot(tenant_wipe_db["path"], tenant_wipe_db["tenant_id"])

    with flask_app.test_client() as client:
        _tenant_admin_session(client, tenant_wipe_db["tenant_id"])
        response = client.post(
            f"/platform/tenants/{tenant_wipe_db['tenant_id']}/{endpoint}",
            data={"csrf_token": "csrf-tenant-wipe-containment"},
        )

    assert response.status_code == 403
    assert _snapshot(tenant_wipe_db["path"], tenant_wipe_db["tenant_id"]) == before


def test_tenant_detail_removes_destructive_form_and_explains_containment(tenant_wipe_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _owner_session(client)
        response = client.get(f"/platform/tenants/{tenant_wipe_db['tenant_id']}")

    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Pembersihan Akun Bisnis Dinonaktifkan" in html
    assert presensi.TENANT_WIPE_CONTAINMENT_MESSAGE in html
    assert "Bersihkan Data Akun Bisnis — Nonaktif" in html
    assert "disabled aria-disabled=\"true\"" in html
    assert f"/platform/tenants/{tenant_wipe_db['tenant_id']}/clean-records" not in html
