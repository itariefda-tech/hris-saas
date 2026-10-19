from __future__ import annotations

import sqlite3
import sys
import uuid
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.mobile_api import (
    MobileIdempotencyConflict,
    MobileIdempotencyService,
    MobileRefreshReuse,
    MobileTokenService,
    ensure_mobile_api_schema,
    request_digest,
)
from services.account_provisioning import ensure_employee_account_phase_k_schema


@pytest.fixture()
def mobile_api_a1(tmp_path, monkeypatch):
    db_path = tmp_path / "mobile-a1.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "mobile-a1-test-secret")
    monkeypatch.setenv("DISABLE_PLATFORM_OWNER_SEED", "1")
    monkeypatch.setenv("ENABLE_SEED_DATA", "0")
    monkeypatch.setenv("DEMO_TENANT_ENABLED", "0")
    monkeypatch.setenv("MOBILE_API_ENABLED", "1")
    monkeypatch.setenv("MOBILE_MIN_SUPPORTED_VERSION", "1.0.0")
    monkeypatch.setenv("MOBILE_RECOMMENDED_VERSION", "1.2.0")
    monkeypatch.setattr(presensi, "ENABLE_SEED_DATA", False, raising=False)
    monkeypatch.setattr(presensi, "DEMO_TENANT_ENABLED", False, raising=False)
    monkeypatch.setattr(presensi, "OWNER_USERNAME", "", raising=False)
    monkeypatch.setattr(presensi, "OWNER_PASSWORD", "", raising=False)
    monkeypatch.setattr(presensi, "DEMO_TENANT_ADMIN_USERNAME", "", raising=False)
    monkeypatch.setattr(presensi, "DEMO_TENANT_ADMIN_PASSWORD", "", raising=False)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        now = "2026-08-31T00:00:00Z"
        for tenant_id, code in ((9101, "MOB-A"), (9102, "MOB-B")):
            conn.execute(
                """
                INSERT INTO tenants (id,name,legal_name,slug,company_code,status,created_at,updated_at)
                VALUES (?,?,?,?,?,'active',?,?)
                """,
                (tenant_id, f"Mobile {code}", f"Mobile {code}", code.lower(), code, now, now),
            )
            client_id = tenant_id + 100
            site_id = tenant_id + 200
            conn.execute(
                """
                INSERT INTO clients (
                    id,name,legal_name,status,address,office_email,office_phone,
                    pic_name,pic_title,pic_phone,tenant_id,created_at,updated_at
                ) VALUES (?,?,?,'ACTIVE','Synthetic',?,'0800000000','PIC','Tester','0800000000',?,?,?)
                """,
                (client_id, f"Client {code}", f"Client {code}", f"{code.lower()}@test.local", tenant_id, now, now),
            )
            conn.execute(
                """
                INSERT INTO sites (id,client_id,name,address,timezone,is_active,tenant_id,created_at,updated_at)
                VALUES (?,?,?,'Synthetic','Asia/Jakarta',1,?,?,?)
                """,
                (site_id, client_id, f"Site {code}", tenant_id, now, now),
            )
        users = []
        for user_id, employee_id, tenant_id, suffix in (
            (9201, 9301, 9101, "a"),
            (9202, 9302, 9102, "b"),
        ):
            email = f"mobile-{suffix}@test.local"
            password = f"Mobile-{suffix}-Password-123!"
            conn.execute(
                """
                INSERT INTO users (
                    id,email,name,role,password_hash,is_active,created_at,updated_at,
                    must_change_password,tier,theme_preference,tenant_id
                ) VALUES (?,?,?,'employee',?,1,?,?,0,'pro','light',?)
                """,
                (user_id, email, f"Mobile {suffix.upper()}", presensi._generate_password_hash(password), now, now, tenant_id),
            )
            conn.execute(
                """
                INSERT INTO employees (
                    id,nik,employee_number,name,full_name,email,no_hp,address,gender,status_nikah,
                    is_active,tenant_id,created_at,updated_at
                ) VALUES (?,?,?,?,?,?,?,'Synthetic','male','single',1,?,?,?)
                """,
                (
                    employee_id, f"MOB-{suffix.upper()}", f"MOB-{suffix.upper()}",
                    f"Mobile {suffix.upper()}", f"Mobile {suffix.upper()}", email,
                    f"08120000{employee_id}", tenant_id, now, now,
                ),
            )
            conn.execute(
                """
                INSERT INTO assignments (
                    id,employee_user_id,employee_id,tenant_id,client_id,site_id,
                    job_title,start_date,status,created_at,updated_at
                ) VALUES (?,?,?,?,?,?,?,'2025-01-01','ACTIVE',?,?)
                """,
                (
                    9400 + user_id, user_id, employee_id, tenant_id,
                    tenant_id + 100, tenant_id + 200, "Field Employee", now, now,
                ),
            )
            users.append({"id": user_id, "employee_id": employee_id, "tenant_id": tenant_id, "email": email, "password": password})
        conn.commit()
    finally:
        conn.close()
    return {"path": db_path, "app": flask_app, "users": users}


def _headers(*, version="1.2.0", build="12", access=None, session_id=None, correlation=None):
    result = {
        "X-Mobile-API-Version": "1",
        "X-Mobile-App-Version": version,
        "X-Mobile-Build": build,
        "X-Mobile-Platform": "android",
    }
    if access:
        result["Authorization"] = f"Bearer {access}"
    if session_id:
        result["X-Mobile-Device-Session-ID"] = session_id
    if correlation:
        result["X-Correlation-ID"] = correlation
    return result


def _login(client, user, *, installation="installation-00000001", replace=None, version="1.2.0"):
    payload = {
        "email": user["email"],
        "password": user["password"],
        "login_attempt_id": str(uuid.uuid4()),
        "device": {"installation_id": installation, "label": installation[-4:], "os_version": "15"},
    }
    if replace:
        payload["replace_session_id"] = replace
    return client.post("/api/v1/mobile/auth/login", json=payload, headers=_headers(version=version))


def _auth_headers(tokens, **kwargs):
    return _headers(access=tokens["access_token"], session_id=tokens["device_session_id"], **kwargs)


def test_profile_photo_is_account_scoped_private_and_session_protected(mobile_api_a1, tmp_path, monkeypatch):
    from PIL import Image

    root = tmp_path / "uploads"
    (root / "profiles").mkdir(parents=True)
    monkeypatch.setenv("PRESENSI_UPLOAD_ROOT", str(root))
    for name, color in (("a", "red"), ("b", "blue")):
        Image.new("RGB", (64, 64), color).save(root / "profiles" / f"{name}.jpg")
    with sqlite3.connect(mobile_api_a1["path"]) as conn:
        conn.execute("UPDATE users SET selfie_path='uploads/profiles/a.jpg' WHERE id=9201")
        conn.execute("UPDATE users SET selfie_path='uploads/profiles/b.jpg' WHERE id=9202")
    client = mobile_api_a1["app"].test_client()
    tokens_a = _login(client, mobile_api_a1["users"][0]).get_json()["data"]
    tokens_b = _login(client, mobile_api_a1["users"][1]).get_json()["data"]
    endpoint = "/api/v1/mobile/me/profile-photo"
    assert client.get(endpoint, headers=_headers()).status_code == 401
    assert client.get(endpoint, headers=_headers(access=tokens_a["access_token"])).status_code == 401
    a = client.get(endpoint, headers=_auth_headers(tokens_a))
    b = client.get(endpoint, headers=_auth_headers(tokens_b))
    assert a.status_code == b.status_code == 200
    assert a.get_json()["data"]["available"] is True
    assert a.get_json()["data"] != b.get_json()["data"]
    assert "no-store" in a.headers["Cache-Control"]
    assert "private" in a.headers["Cache-Control"]
    # A caller cannot select another tenant, user, or upload path.
    selected = client.get(endpoint + "?user_id=9202&tenant_id=9102&path=uploads/profiles/b.jpg",
                          headers=_auth_headers(tokens_a))
    assert selected.get_json()["data"] == a.get_json()["data"]
    mixed = _auth_headers(tokens_a)
    mixed["X-Mobile-Device-Session-ID"] = tokens_b["device_session_id"]
    assert client.get(endpoint, headers=mixed).status_code == 401
    client.delete(f"/api/v1/mobile/auth/sessions/{tokens_a['device_session_id']}", headers=_auth_headers(tokens_a))
    assert client.get(endpoint, headers=_auth_headers(tokens_a)).status_code == 401


def test_profile_photo_empty_and_corrupt_states(mobile_api_a1, tmp_path, monkeypatch):
    monkeypatch.setenv("PRESENSI_UPLOAD_ROOT", str(tmp_path))
    client = mobile_api_a1["app"].test_client()
    tokens = _login(client, mobile_api_a1["users"][0]).get_json()["data"]
    endpoint = "/api/v1/mobile/me/profile-photo"
    result = client.get(endpoint, headers=_auth_headers(tokens))
    assert result.status_code == 200
    assert result.get_json()["data"]["available"] is False
    (tmp_path / "bad.jpg").write_text("invalid")
    with sqlite3.connect(mobile_api_a1["path"]) as conn:
        conn.execute("UPDATE users SET selfie_path='uploads/bad.jpg' WHERE id=9201")
    unavailable = client.get(endpoint, headers=_auth_headers(tokens))
    assert unavailable.status_code == 404
    assert unavailable.get_json()["code"] == "PROFILE_PHOTO_UNAVAILABLE"
    assert "bad.jpg" not in unavailable.get_data(as_text=True)


def test_update_profile_photo_endpoint(mobile_api_a1, tmp_path, monkeypatch):
    import io
    from PIL import Image

    root = tmp_path / "uploads"
    (root / "profiles").mkdir(parents=True)
    monkeypatch.setenv("PRESENSI_UPLOAD_ROOT", str(root))

    client = mobile_api_a1["app"].test_client()
    tokens = _login(client, mobile_api_a1["users"][0]).get_json()["data"]
    endpoint = "/api/v1/mobile/me/profile-photo"

    # Test without photo
    no_file = client.post(endpoint, headers=_auth_headers(tokens), data={})
    assert no_file.status_code == 400
    assert no_file.get_json()["code"] == "PHOTO_REQUIRED"

    # Test with valid photo
    buffer = io.BytesIO()
    Image.new("RGB", (100, 100), "green").save(buffer, format="JPEG")
    buffer.seek(0)
    data = {"photo": (buffer, "new_selfie.jpg", "image/jpeg")}
    success = client.post(endpoint, headers=_auth_headers(tokens), data=data, content_type="multipart/form-data")
    assert success.status_code == 200
    res_body = success.get_json()
    assert res_body["ok"] is True
    assert res_body["data"]["available"] is True
    assert res_body["data"]["mime_type"] == "image/jpeg"

    # Verify GET returns the updated photo
    get_res = client.get(endpoint, headers=_auth_headers(tokens))
    assert get_res.status_code == 200
    assert get_res.get_json()["data"]["available"] is True


def test_a1_migration_is_additive_repeatable_and_stores_no_plaintext_tokens(mobile_api_a1):
    conn = sqlite3.connect(mobile_api_a1["path"])
    try:
        migration = Path("migrations/20260831_mobile_api_foundation.sql").read_text()
        conn.executescript(migration)
        conn.executescript(migration)
        ensure_mobile_api_schema(conn)
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        schema = " ".join(
            row[0] for row in conn.execute(
                "SELECT sql FROM sqlite_master WHERE name LIKE 'mobile_%' AND sql IS NOT NULL"
            )
        ).lower()
        assert "password" not in schema
        assert "access_token text" not in schema
        assert "refresh_token text" not in schema
        assert "token_hash" in schema
        assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM assignments").fetchone()[0] == 2
        domain_counts = tuple(
            conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("users", "employees", "assignments")
        )
        for table in (
            "mobile_access_tokens", "mobile_refresh_tokens", "mobile_refresh_token_families",
            "mobile_device_sessions", "mobile_idempotency_records",
        ):
            conn.execute(f"DROP TABLE {table}")
        conn.executescript(migration)
        assert tuple(
            conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("users", "employees", "assignments")
        ) == domain_counts
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        conn.close()


def test_a1_openapi_contract_is_parseable_and_matches_foundation_routes(mobile_api_a1):
    contract = json.loads(Path("contracts/mobile/openapi-v1.yaml").read_text())
    assert contract["openapi"] == "3.1.0"
    declared = set(contract["paths"])
    expected = {
        "/auth/login", "/auth/refresh", "/auth/logout", "/auth/sessions",
        "/auth/sessions/{session_id}", "/bootstrap", "/me", "/me/profile-photo",
        "/operations/{client_event_id}",
        "/attendance/today", "/attendance/checkin", "/attendance/checkout",
        "/leave/requests", "/regularizations", "/notifications", "/notifications/{notification_id}/ack", "/schedule",
        "/payroll/payslips", "/payroll/payslips/{reference}",
        "/supervisor/approvals", "/supervisor/approvals/summary", "/supervisor/approvals/history",
        "/supervisor/approvals/{task_key}", "/supervisor/approvals/{task_key}/decision",
    }
    assert declared == expected
    runtime = {
        str(rule).removeprefix("/api/v1/mobile").replace("<session_key>", "{session_id}").replace(
            "<client_event_id>", "{client_event_id}"
        ).replace("<int:notification_id>", "{notification_id}").replace(
            "<reference>", "{reference}"
        ).replace("<task_key>", "{task_key}")
        for rule in mobile_api_a1["app"].url_map.iter_rules()
        if str(rule).startswith("/api/v1/mobile")
    }
    assert runtime == expected
    client = mobile_api_a1["app"].test_client()
    non_v4 = client.post(
        "/api/v1/mobile/auth/login",
        json={
            "email": mobile_api_a1["users"][0]["email"],
            "password": mobile_api_a1["users"][0]["password"],
            "login_attempt_id": str(uuid.uuid1()),
            "device": {"installation_id": "installation-non-v4"},
        },
        headers=_headers(),
    )
    assert non_v4.status_code == 422
    invalid_event = client.get(f"/api/v1/mobile/operations/{uuid.uuid1()}", headers=_headers())
    assert invalid_event.status_code == 422
    missing_contract_headers = client.get("/api/v1/mobile/bootstrap")
    assert missing_contract_headers.status_code == 400
    assert missing_contract_headers.get_json()["code"] == "INVALID_MOBILE_HEADERS"
    malformed_body = client.post("/api/v1/mobile/auth/login", json=[], headers=_headers())
    assert malformed_body.status_code == 422
    oversized_version = client.get(
        "/api/v1/mobile/bootstrap", headers={**_headers(), "X-Mobile-App-Version": "1" * 1000}
    )
    assert oversized_version.status_code == 400


def test_login_me_bootstrap_envelope_compatibility_and_no_token_plaintext(mobile_api_a1, monkeypatch):
    client = mobile_api_a1["app"].test_client()
    response = _login(client, mobile_api_a1["users"][0])
    assert response.status_code == 201
    body = response.get_json()
    assert body["ok"] is True
    assert body["meta"]["api_version"] == "1"
    assert body["data"]["compatibility"]["status"] == "SUPPORTED"
    assert response.headers["Cache-Control"] == "no-store, private, max-age=0"
    tokens = body["data"]

    me = client.get("/api/v1/mobile/me", headers=_auth_headers(tokens, correlation="not-a-uuid"))
    assert me.status_code == 200
    assert me.get_json()["data"]["employee_number"] == "MOB-A"
    assert me.headers["X-Correlation-ID"] != "not-a-uuid"

    bootstrap = client.get("/api/v1/mobile/bootstrap", headers=_auth_headers(tokens))
    assert bootstrap.status_code == 200
    data = bootstrap.get_json()["data"]
    assert data["identity"]["employee_id"].startswith("emp_")
    assert "permissions" not in data["authorization"]
    assert data["policy_capabilities"]["attendance"]["offline_enabled"] is False
    assert data["today"]["roster_ready"] is False
    assert data["assignment"] is not None

    conn = sqlite3.connect(mobile_api_a1["path"])
    conn.execute("UPDATE assignments SET start_date='2099-01-01' WHERE employee_user_id=9201")
    conn.commit()
    conn.close()
    future = client.get("/api/v1/mobile/bootstrap", headers=_auth_headers(tokens))
    assert future.get_json()["data"]["assignment"] is None

    conn = sqlite3.connect(mobile_api_a1["path"])
    conn.execute(
        "UPDATE assignments SET start_date='2000-01-01',end_date='2001-01-01' WHERE employee_user_id=9201"
    )
    conn.commit()
    conn.close()
    expired = client.get("/api/v1/mobile/bootstrap", headers=_auth_headers(tokens))
    assert expired.get_json()["data"]["assignment"] is None
    monkeypatch.setenv("MOBILE_ATTENDANCE_OFFLINE_MAX_AGE_SECONDS", "3600")
    expired_offline = client.get("/api/v1/mobile/bootstrap", headers=_auth_headers(tokens))
    assert expired_offline.get_json()["data"]["policy_capabilities"]["attendance"]["offline_enabled"] is False

    conn = sqlite3.connect(mobile_api_a1["path"])
    try:
        dump = "\n".join(conn.iterdump())
        assert tokens["access_token"] not in dump
        assert tokens["refresh_token"] not in dump
        assert "installation-00000001" not in dump
    finally:
        conn.close()

    monkeypatch.setenv("MOBILE_RECOMMENDED_VERSION", "2.0.0")
    recommended = client.get("/api/v1/mobile/bootstrap", headers=_auth_headers(tokens))
    assert recommended.get_json()["data"]["compatibility"]["status"] == "UPDATE_RECOMMENDED"
    monkeypatch.setenv("MOBILE_MIN_SUPPORTED_VERSION", "2.0.0")
    required = client.get("/api/v1/mobile/bootstrap", headers=_auth_headers(tokens))
    assert required.get_json()["data"]["compatibility"]["status"] == "UPDATE_REQUIRED"


def test_login_accepts_canonical_provisioning_and_rejects_missing_employee(mobile_api_a1):
    user = mobile_api_a1["users"][0]
    conn = sqlite3.connect(mobile_api_a1["path"])
    conn.row_factory = sqlite3.Row
    try:
        ensure_employee_account_phase_k_schema(conn)
        conn.execute("UPDATE users SET selfie_path='synthetic/reference.jpg' WHERE id=?", (user["id"],))
        conn.execute(
            """
            INSERT INTO employee_account_provisionings (
                tenant_id,employee_id,user_id,status,credential_version,
                credential_issued_at,credential_expires_at,created_by_user_id,
                updated_by_user_id,created_at,updated_at
            ) VALUES (?,?,?,'READY',1,'2026-08-01T00:00:00Z','2026-09-30T00:00:00Z',?,?,
                      '2026-08-01T00:00:00Z','2026-08-31T00:00:00Z')
            """,
            (user["tenant_id"], user["employee_id"], user["id"], user["id"], user["id"]),
        )
        missing_id = 9299
        conn.execute(
            """
            INSERT INTO users (
                id,email,name,role,password_hash,is_active,created_at,updated_at,
                must_change_password,tier,theme_preference,tenant_id
            ) VALUES (?,'mobile-missing@test.local','Missing Employee','employee',?,1,
                      CURRENT_TIMESTAMP,CURRENT_TIMESTAMP,0,'pro','light',?)
            """,
            (missing_id, presensi._generate_password_hash("Missing-Employee-123!"), user["tenant_id"]),
        )
        conn.commit()
    finally:
        conn.close()

    client = mobile_api_a1["app"].test_client()
    canonical = _login(client, user, installation="installation-canonical")
    assert canonical.status_code == 201
    missing = _login(
        client,
        {"email": "mobile-missing@test.local", "password": "Missing-Employee-123!"},
        installation="installation-no-employee",
    )
    assert missing.status_code == 403
    assert missing.get_json()["code"] == "EMPLOYEE_IDENTITY_INVALID"


def test_login_accepts_hr_superadmin_tenant_admin_without_employee_record(mobile_api_a1):
    user_email = "demo.admin.mobile@test.local"
    password = "Demo-Admin-123!"
    conn = sqlite3.connect(mobile_api_a1["path"])
    try:
        conn.execute(
            """
            INSERT INTO users (
                id,email,name,role,password_hash,is_active,created_at,updated_at,
                must_change_password,tier,theme_preference,tenant_id
            ) VALUES (?,?,?,?,?,1,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP,0,'enterprise','light',?)
            """,
            (
                9999,
                user_email,
                "Demo Admin",
                "hr_superadmin",
                presensi._generate_password_hash(password),
                9101,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    client = mobile_api_a1["app"].test_client()
    response = _login(
        client,
        {"email": user_email, "password": password},
        installation="installation-demo-admin",
    )
    assert response.status_code == 201
    assert response.get_json()["data"]["identity"]["roles"] == ["hr_superadmin"]


def test_refresh_rotation_ancestor_reuse_revokes_family_and_logout_is_idempotent(mobile_api_a1):
    client = mobile_api_a1["app"].test_client()
    original = _login(client, mobile_api_a1["users"][0]).get_json()["data"]
    other_session = _login(
        client, mobile_api_a1["users"][0], installation="installation-other-session"
    ).get_json()["data"]
    mismatched = client.post(
        "/api/v1/mobile/auth/refresh",
        json={"refresh_token": original["refresh_token"]},
        headers=_headers(session_id=other_session["device_session_id"]),
    )
    assert mismatched.status_code == 401
    rotated_response = client.post(
        "/api/v1/mobile/auth/refresh",
        json={"refresh_token": original["refresh_token"]},
        headers=_headers(session_id=original["device_session_id"]),
    )
    assert rotated_response.status_code == 200
    rotated = rotated_response.get_json()["data"]
    assert rotated["refresh_token"] != original["refresh_token"]
    assert client.get("/api/v1/mobile/me", headers=_auth_headers(original)).status_code == 401

    reused = client.post(
        "/api/v1/mobile/auth/refresh",
        json={"refresh_token": original["refresh_token"]},
        headers=_headers(session_id=original["device_session_id"]),
    )
    assert reused.status_code == 401
    assert reused.get_json()["code"] == "REFRESH_TOKEN_REUSE"
    assert client.get("/api/v1/mobile/me", headers=_auth_headers(rotated)).status_code == 401

    logout = client.post(
        "/api/v1/mobile/auth/logout", json={"refresh_token": rotated["refresh_token"]},
        headers=_headers(session_id=rotated["device_session_id"]),
    )
    retry = client.post(
        "/api/v1/mobile/auth/logout", json={"refresh_token": rotated["refresh_token"]},
        headers=_headers(session_id=rotated["device_session_id"]),
    )
    assert logout.status_code == retry.status_code == 200


def test_access_idle_and_absolute_expiry_fail_closed(mobile_api_a1):
    client = mobile_api_a1["app"].test_client()
    access_expired = _login(client, mobile_api_a1["users"][0], installation="installation-exp-access").get_json()["data"]
    conn = sqlite3.connect(mobile_api_a1["path"])
    conn.execute("UPDATE mobile_access_tokens SET expires_at='2000-01-01T00:00:00Z'")
    conn.commit()
    conn.close()
    assert client.get("/api/v1/mobile/me", headers=_auth_headers(access_expired)).status_code == 401

    idle_expired = _login(client, mobile_api_a1["users"][0], installation="installation-exp-idle").get_json()["data"]
    conn = sqlite3.connect(mobile_api_a1["path"])
    conn.execute(
        "UPDATE mobile_refresh_tokens SET expires_at='2000-01-01T00:00:00Z' WHERE token_hash=?",
        (presensi._hash_token(idle_expired["refresh_token"]),),
    )
    conn.commit()
    conn.close()
    idle = client.post(
        "/api/v1/mobile/auth/refresh", json={"refresh_token": idle_expired["refresh_token"]},
        headers=_headers(session_id=idle_expired["device_session_id"]),
    )
    assert idle.status_code == 401

    absolute_expired = _login(client, mobile_api_a1["users"][0], installation="installation-exp-absolute").get_json()["data"]
    conn = sqlite3.connect(mobile_api_a1["path"])
    conn.execute(
        """
        UPDATE mobile_refresh_token_families SET absolute_expires_at='2000-01-01T00:00:00Z'
        WHERE id=(SELECT family_id FROM mobile_refresh_tokens WHERE token_hash=?)
        """,
        (presensi._hash_token(absolute_expired["refresh_token"]),),
    )
    conn.commit()
    conn.close()
    absolute = client.post(
        "/api/v1/mobile/auth/refresh", json={"refresh_token": absolute_expired["refresh_token"]},
        headers=_headers(session_id=absolute_expired["device_session_id"]),
    )
    assert absolute.status_code == 401


def test_concurrent_refresh_has_one_descendant_and_reuse_revokes_family(mobile_api_a1):
    client = mobile_api_a1["app"].test_client()
    original = _login(client, mobile_api_a1["users"][0]).get_json()["data"]

    def rotate():
        conn = sqlite3.connect(mobile_api_a1["path"], timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            pair, _context = MobileTokenService(conn).refresh(
                original["refresh_token"], session_key=original["device_session_id"]
            )
            conn.commit()
            return ("ok", pair.access_token)
        except MobileRefreshReuse:
            conn.commit()
            return ("reuse", None)
        finally:
            conn.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _index: rotate(), range(2)))
    assert sorted(item[0] for item in results) == ["ok", "reuse"]
    conn = sqlite3.connect(mobile_api_a1["path"])
    assert conn.execute("SELECT status FROM mobile_refresh_token_families").fetchone()[0] == "revoked"
    conn.close()


def test_three_session_limit_requires_explicit_same_user_replacement(mobile_api_a1):
    client = mobile_api_a1["app"].test_client()
    user = mobile_api_a1["users"][0]
    sessions = [
        _login(client, user, installation=f"installation-device-{index:02d}").get_json()["data"]
        for index in range(3)
    ]
    blocked = _login(client, user, installation="installation-device-04")
    assert blocked.status_code == 409
    assert blocked.get_json()["code"] == "SESSION_LIMIT_REACHED"
    replacement = _login(
        client,
        user,
        installation="installation-device-05",
        replace=sessions[0]["device_session_id"],
    )
    assert replacement.status_code == 201
    assert client.get("/api/v1/mobile/me", headers=_auth_headers(sessions[0])).status_code == 401


def test_password_change_disabled_user_and_foreign_session_fail_closed(mobile_api_a1):
    client = mobile_api_a1["app"].test_client()
    user_a, user_b = mobile_api_a1["users"]
    token_a = _login(client, user_a, installation="installation-user-a").get_json()["data"]
    token_b = _login(client, user_b, installation="installation-user-b").get_json()["data"]
    token_b_unpresented = _login(
        client, user_b, installation="installation-user-b-unpresented"
    ).get_json()["data"]

    foreign = client.delete(
        f"/api/v1/mobile/auth/sessions/{token_b['device_session_id']}",
        headers=_auth_headers(token_a),
    )
    assert foreign.status_code == 404
    assert client.get("/api/v1/mobile/me", headers=_auth_headers(token_b)).status_code == 200

    token_a_second = _login(client, user_a, installation="installation-user-a-second").get_json()["data"]
    token_a_third = _login(client, user_a, installation="installation-user-a-third").get_json()["data"]

    conn = sqlite3.connect(mobile_api_a1["path"])
    conn.execute(
        "UPDATE users SET password_hash=?,updated_at='2026-09-01T00:00:00Z' WHERE id=?",
        (presensi._generate_password_hash("Changed-Password-123!"), user_a["id"]),
    )
    conn.execute(
        "UPDATE users SET is_active=0,updated_at='2026-09-01T00:00:00Z' WHERE id=?",
        (user_b["id"],),
    )
    conn.commit()
    conn.close()
    changed = client.get("/api/v1/mobile/me", headers=_auth_headers(token_a))
    disabled = client.get("/api/v1/mobile/me", headers=_auth_headers(token_b))
    assert changed.status_code == 401 and changed.get_json()["code"] == "AUTH_STATE_CHANGED"
    assert disabled.status_code == 401 and disabled.get_json()["code"] == "ACCOUNT_DISABLED"
    relogin_user_a = {**user_a, "password": "Changed-Password-123!"}
    relogin = _login(client, relogin_user_a, installation="installation-user-a-after-change")
    assert relogin.status_code == 201
    assert client.get("/api/v1/mobile/me", headers=_auth_headers(token_a_second)).status_code == 401
    assert client.get("/api/v1/mobile/me", headers=_auth_headers(token_a_third)).status_code == 401

    conn = sqlite3.connect(mobile_api_a1["path"])
    conn.execute(
        "UPDATE users SET is_active=1,updated_at='2026-09-02T00:00:00Z' WHERE id=?",
        (user_b["id"],),
    )
    conn.commit()
    conn.close()
    resurrected = client.get("/api/v1/mobile/me", headers=_auth_headers(token_b_unpresented))
    assert resurrected.status_code == 401
    assert resurrected.get_json()["code"] == "AUTH_STATE_CHANGED"

    conn = sqlite3.connect(mobile_api_a1["path"])
    conn.execute("UPDATE employees SET is_active=0 WHERE id=?", (user_b["employee_id"],))
    conn.commit()
    conn.close()
    inactive_employee = _login(client, user_b, installation="installation-inactive-employee")
    assert inactive_employee.status_code == 403
    assert inactive_employee.get_json()["code"] == "EMPLOYEE_IDENTITY_INVALID"

    conn = sqlite3.connect(mobile_api_a1["path"])
    conn.execute(
        "UPDATE employees SET is_active=1,tenant_id=? WHERE id=?",
        (user_a["tenant_id"], user_b["employee_id"]),
    )
    conn.commit()
    conn.close()
    cross_tenant = _login(client, user_b, installation="installation-cross-tenant")
    assert cross_tenant.status_code == 403
    assert cross_tenant.get_json()["code"] == "EMPLOYEE_IDENTITY_INVALID"


def test_login_rate_limit_ignores_untrusted_forwarded_for(mobile_api_a1):
    client = mobile_api_a1["app"].test_client()
    user = mobile_api_a1["users"][0]
    statuses = []
    for index in range(6):
        response = client.post(
            "/api/v1/mobile/auth/login",
            json={
                "email": user["email"], "password": "wrong-password",
                "login_attempt_id": str(uuid.uuid4()),
                "device": {"installation_id": f"installation-rate-{index:02d}"},
            },
            headers={**_headers(), "X-Forwarded-For": f"203.0.113.{index + 1}"},
        )
        statuses.append(response.status_code)
    assert statuses == [401, 401, 401, 401, 401, 429]


def test_idempotency_replay_conflict_receipt_and_foreign_status_isolation(mobile_api_a1):
    event_id = str(uuid.uuid4())
    conn = sqlite3.connect(mobile_api_a1["path"])
    conn.row_factory = sqlite3.Row
    try:
        service = MobileIdempotencyService(conn)
        digest = request_digest({"action": "checkin", "value": 1})
        first = service.reserve(
            tenant_id=9101, user_id=9201, operation_type="attendance.event",
            client_event_id=event_id, digest=digest,
        )
        receipt = {"client_event_id": event_id, "status": "accepted", "replayed": False}
        with pytest.raises(MobileIdempotencyConflict):
            service.complete(
                first["id"], tenant_id=9102, user_id=9201,
                status="accepted", response_status=201, response=receipt,
            )
        service.complete(
            first["id"], tenant_id=9101, user_id=9201,
            status="accepted", response_status=201, response=receipt,
        )
        replay = service.reserve(
            tenant_id=9101, user_id=9201, operation_type="attendance.event",
            client_event_id=event_id, digest=digest,
        )
        assert replay["is_replay"] is True
        assert replay["status"] == "accepted"
        with pytest.raises(MobileIdempotencyConflict):
            service.reserve(
                tenant_id=9101, user_id=9201, operation_type="attendance.event",
                client_event_id=event_id, digest=request_digest({"action": "checkout"}),
            )
        with pytest.raises(MobileIdempotencyConflict):
            service.reserve(
                tenant_id=9101, user_id=9201, operation_type="leave.request",
                client_event_id=event_id, digest=request_digest({"action": "create"}),
            )
        conn.commit()
    finally:
        conn.close()

    client = mobile_api_a1["app"].test_client()
    token_a = _login(client, mobile_api_a1["users"][0]).get_json()["data"]
    token_b = _login(client, mobile_api_a1["users"][1]).get_json()["data"]
    own = client.get(f"/api/v1/mobile/operations/{event_id}", headers=_auth_headers(token_a))
    foreign = client.get(f"/api/v1/mobile/operations/{event_id}", headers=_auth_headers(token_b))
    assert own.status_code == 200
    assert own.get_json()["data"]["response"]["status"] == "accepted"
    assert foreign.status_code == 404

    concurrent_event = str(uuid.uuid4())

    def reserve_once():
        thread_conn = sqlite3.connect(mobile_api_a1["path"], timeout=10)
        thread_conn.row_factory = sqlite3.Row
        try:
            thread_conn.execute("BEGIN IMMEDIATE")
            result = MobileIdempotencyService(thread_conn).reserve(
                tenant_id=9101, user_id=9201, operation_type="attendance.event",
                client_event_id=concurrent_event, digest=request_digest({"action": "checkin"}),
            )
            thread_conn.commit()
            return result["is_new"]
        finally:
            thread_conn.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        concurrent_results = list(pool.map(lambda _index: reserve_once(), range(2)))
    assert sorted(concurrent_results) == [False, True]


def test_mobile_api_default_off_does_not_change_web_auth_surface(mobile_api_a1, monkeypatch):
    monkeypatch.setenv("MOBILE_API_ENABLED", "0")
    client = mobile_api_a1["app"].test_client()
    mobile = client.get("/api/v1/mobile/bootstrap", headers=_headers())
    assert mobile.status_code == 503
    assert mobile.get_json()["code"] == "MOBILE_API_DISABLED"
    web = client.post(
        "/api/auth/login",
        json={"login_type": "email", "identifier": mobile_api_a1["users"][0]["email"], "password": mobile_api_a1["users"][0]["password"]},
    )
    assert web.status_code == 200
    assert web.get_json()["ok"] is True
