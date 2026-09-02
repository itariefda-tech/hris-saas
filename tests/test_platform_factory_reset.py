import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


OWNER_EMAIL = "factory.owner@test.local"
OWNER_PASSWORD = "factory-owner-password"


@pytest.fixture()
def factory_reset_db(tmp_path, monkeypatch):
    db_path = tmp_path / "factory-reset.db"
    backup_dir = tmp_path / "recovery"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setattr(presensi, "OWNER_USERNAME", OWNER_EMAIL)
    monkeypatch.setattr(presensi, "OWNER_PASSWORD", OWNER_PASSWORD)
    monkeypatch.setattr(presensi, "OWNER_NAME", "Factory Owner")
    monkeypatch.setattr(presensi, "ENABLE_SEED_DATA", False)
    monkeypatch.setattr(presensi, "DEMO_TENANT_ENABLED", False)
    monkeypatch.setenv("FACTORY_RESET_BACKUP_DIR", str(backup_dir))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("SQLALCHEMY_DATABASE_URI", raising=False)
    monkeypatch.setenv("FLASK_SECRET", "test-secret-platform-factory-reset")
    presensi._init_db()

    tenant_id = presensi._provision_tenant(
        "Factory Reset Customer",
        presensi.TENANT_ORG_SINGLE_BRANCH,
        slug="factory-reset-customer",
    )
    presensi._create_employee(
        employee_number="FACTORY-001",
        name="Factory Reset Employee",
        email="factory.employee@test.local",
        no_hp="081200000001",
        address="Test Address",
        gender="L",
        status_nikah="single",
        tenant_id=tenant_id,
    )
    conn = sqlite3.connect(db_path)
    try:
        owner_id = int(conn.execute("SELECT id FROM users WHERE email = ?", (OWNER_EMAIL,)).fetchone()[0])
        tenant_admin_id = int(
            conn.execute(
                """
                INSERT INTO users (
                    email, name, role, password_hash, is_active, tier, tenant_id, created_at
                ) VALUES (?, 'Tenant Admin', 'hr_superadmin', ?, 1, 'enterprise', ?, ?)
                """,
                (
                    "tenant.admin@test.local",
                    presensi._generate_password_hash("tenant-admin-password"),
                    tenant_id,
                    presensi._now_ts(),
                ),
            ).lastrowid
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    return {
        "app": flask_app,
        "path": db_path,
        "backup_dir": backup_dir,
        "tenant_id": tenant_id,
        "owner_id": owner_id,
        "tenant_admin_id": tenant_admin_id,
    }


def _owner_session(client, owner_id):
    with client.session_transaction() as session:
        session["user"] = {
            "id": owner_id,
            "email": OWNER_EMAIL,
            "role": presensi.OWNER_ROLE_PLATFORM,
            "name": "Factory Owner",
            "tier": "enterprise",
        }
        session["csrf_token"] = "csrf-platform-factory-reset"


def _confirmation(client):
    response = client.get("/platform/setup")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    with client.session_transaction() as session:
        token = session["factory_reset_confirmation_token"]
    return html, token


def _counts(db_path):
    conn = sqlite3.connect(db_path)
    try:
        return {
            "tenants": conn.execute("SELECT COUNT(*) FROM tenants").fetchone()[0],
            "customer_tenants": conn.execute(
                "SELECT COUNT(*) FROM tenants WHERE slug <> ?", (presensi.TENANT_DEFAULT_SLUG,)
            ).fetchone()[0],
            "employees": conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0],
            "users": conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],
            "factory_events": conn.execute(
                "SELECT COUNT(*) FROM audit_logs WHERE action = 'PLATFORM_FACTORY_RESET_COMPLETED'"
            ).fetchone()[0],
            "integrity": conn.execute("PRAGMA integrity_check").fetchone()[0],
            "fk": len(conn.execute("PRAGMA foreign_key_check").fetchall()),
        }
    finally:
        conn.close()


def test_factory_reset_ui_requires_all_confirmation_layers_and_invalid_phrase_is_non_mutating(factory_reset_db):
    with factory_reset_db["app"].test_client() as client:
        _owner_session(client, factory_reset_db["owner_id"])
        html, token = _confirmation(client)

        assert "Back to Factory" in html
        assert presensi._factory_reset_confirmation_phrase() in html
        assert "confirmation_token" in html
        assert "current_password" in html
        assert "confirm_factory_reset" in html
        assert "window.confirm" in html

        before = _counts(factory_reset_db["path"])
        response = client.post(
            "/platform/setup/factory-reset",
            data={
                "csrf_token": "csrf-platform-factory-reset",
                "confirmation_token": token,
                "confirmation_phrase": "RESET DATABASE WRONG",
                "confirm_factory_reset": "1",
                "current_password": OWNER_PASSWORD,
            },
        )

    assert response.status_code == 302
    assert _counts(factory_reset_db["path"]) == before
    assert not list(factory_reset_db["backup_dir"].glob("*.sqlite3"))


def test_factory_reset_creates_dated_verified_backup_then_restores_canonical_baseline(factory_reset_db):
    with factory_reset_db["app"].test_client() as client:
        _owner_session(client, factory_reset_db["owner_id"])
        _, token = _confirmation(client)
        response = client.post(
            "/platform/setup/factory-reset",
            data={
                "csrf_token": "csrf-platform-factory-reset",
                "confirmation_token": token,
                "confirmation_phrase": presensi._factory_reset_confirmation_phrase(),
                "confirm_factory_reset": "1",
                "current_password": OWNER_PASSWORD,
            },
        )
        with client.session_transaction() as session:
            assert "user" not in session

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")
    current = _counts(factory_reset_db["path"])
    assert current == {
        "tenants": 1,
        "customer_tenants": 0,
        "employees": 0,
        "users": 1,
        "factory_events": 1,
        "integrity": "ok",
        "fk": 0,
    }

    backups = list(factory_reset_db["backup_dir"].glob("factory-reset-before-*.sqlite3"))
    assert len(backups) == 1
    assert re.fullmatch(r"factory-reset-before-\d{8}-\d{6}-WIB\.sqlite3", backups[0].name)
    backup_conn = sqlite3.connect(backups[0])
    try:
        assert backup_conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert backup_conn.execute("SELECT COUNT(*) FROM tenants").fetchone()[0] == 2
        assert backup_conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == 1
    finally:
        backup_conn.close()


def test_factory_reset_rolls_back_when_live_postflight_fails(factory_reset_db, monkeypatch):
    actor = presensi.User(
        id=factory_reset_db["owner_id"],
        email=OWNER_EMAIL,
        role=presensi.OWNER_ROLE_PLATFORM,
        name="Factory Owner",
        tier="enterprise",
    )
    before = _counts(factory_reset_db["path"])
    original_validate = presensi._validate_factory_reset_baseline

    def failing_live_validation(database_path=None):
        result = original_validate(database_path)
        if str(database_path or presensi.DB_PATH) == str(presensi.DB_PATH):
            raise RuntimeError("synthetic live baseline failure")
        return result

    monkeypatch.setattr(presensi, "_validate_factory_reset_baseline", failing_live_validation)
    fixed_time = datetime(2026, 9, 3, 10, 11, 12, tzinfo=ZoneInfo("Asia/Jakarta"))
    with pytest.raises(presensi.FactoryResetError, match="berhasil dipulihkan otomatis"):
        presensi._execute_platform_factory_reset(actor, now=fixed_time)

    assert _counts(factory_reset_db["path"]) == before
    backups = list(factory_reset_db["backup_dir"].glob("factory-reset-before-20260903-101112-WIB.sqlite3"))
    assert len(backups) == 1
    assert not Path(presensi._factory_reset_lock_path()).exists()


def test_tenant_admin_cannot_factory_reset(factory_reset_db):
    with factory_reset_db["app"].test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {
                "id": factory_reset_db["tenant_admin_id"],
                "email": "tenant.admin@test.local",
                "role": "hr_superadmin",
                "name": "Tenant Admin",
                "tier": "enterprise",
                "tenant_id": factory_reset_db["tenant_id"],
            }
            session["csrf_token"] = "csrf-platform-factory-reset"
        response = client.post(
            "/platform/setup/factory-reset",
            data={"csrf_token": "csrf-platform-factory-reset"},
        )

    assert response.status_code == 403
    assert _counts(factory_reset_db["path"])["customer_tenants"] == 1
    assert not list(factory_reset_db["backup_dir"].glob("*.sqlite3"))
