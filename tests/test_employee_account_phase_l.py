from __future__ import annotations

from io import BytesIO
import json
from pathlib import Path
import sqlite3
import sys

from PIL import Image
import pytest
from werkzeug.security import check_password_hash

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.account_onboarding import (
    AccountOnboardingService,
    ensure_employee_account_phase_l_schema,
)
from services.account_provisioning import AccountProvisioningService
from services.employee import EmployeeServiceForbidden
from tests.test_employee_account_phase_k import (
    _actor,
    _connect,
    employee_account_phase_k_db,
)
from tests.test_employee_bulk_phase_h import employee_bulk_phase_h_db
from tests.test_employee_import_phase10_playwright_e2e import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    sync_playwright,
)


@pytest.fixture()
def employee_account_phase_l_db(employee_account_phase_k_db, tmp_path, monkeypatch):
    upload_root = tmp_path / "private-uploads"
    monkeypatch.setenv("PRESENSI_UPLOAD_ROOT", str(upload_root))
    conn = _connect(employee_account_phase_k_db)
    try:
        ensure_employee_account_phase_l_schema(conn)
        conn.commit()
    finally:
        conn.close()
    return {**employee_account_phase_k_db, "upload_root": upload_root}


def _provision(data, employee_id=81005):
    conn = _connect(data)
    try:
        result = AccountProvisioningService(
            conn,
            password_hasher=presensi._generate_password_hash,
        ).create(_actor(data), tenant_id=data["tenant_a"], employee_id=employee_id)
        conn.commit()
        return result
    finally:
        conn.close()


def _login(client, provisioned, password=None):
    return client.post(
        "/api/auth/login",
        json={
            "identifier": provisioned["work_email"],
            "password": password or provisioned["temporary_password"],
            "login_type": "email",
        },
    )


def _csrf_and_session_id(client):
    with client.session_transaction() as flask_session:
        return flask_session["csrf_token"], int(flask_session["session_record_id"])


def _png_bytes(size=(180, 180), color=(42, 132, 95)):
    output = BytesIO()
    Image.new("RGB", size, color=color).save(output, format="PNG")
    return output.getvalue()


def _upload_photo(client, csrf_token, *, content=None, mime="image/png", source="upload"):
    return client.post(
        "/account/setup/photo",
        data={
            "csrf_token": csrf_token,
            "capture_source": source,
            "photo": (BytesIO(content if content is not None else _png_bytes()), "reference.png", mime),
        },
        content_type="multipart/form-data",
    )


def test_phase_l_migration_is_repeatable_additive_and_has_no_sensitive_payload_columns(employee_account_phase_l_db):
    data = employee_account_phase_l_db
    conn = _connect(data)
    try:
        employee_count = conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
        conn.execute("DROP TABLE employee_account_onboarding_events")
        migration = Path("migrations/20260825_employee_account_onboarding_phase_l.sql").read_text()
        conn.executescript(migration)
        conn.executescript(migration)
        columns = {
            row[1].lower()
            for row in conn.execute("PRAGMA table_info(employee_account_onboarding_events)")
        }
        assert not ({"password", "password_hash", "photo_bytes", "biometric_template"} & columns)
        assert conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == employee_count
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        conn.close()


def test_phase_l_full_api_gate_photo_password_session_rotation_and_logout(employee_account_phase_l_db):
    data = employee_account_phase_l_db
    provisioned = _provision(data)
    application = presensi.create_app()
    application.config.update(TESTING=True)
    client = application.test_client()

    login = _login(client, provisioned)
    assert login.status_code == 200
    assert login.get_json()["next_url"].endswith("/account/setup")

    direct_page = client.get("/dashboard/pegawai")
    assert direct_page.status_code == 302
    assert direct_page.headers["Location"].endswith("/account/setup")
    bypass = client.get("/api/attendance/proof?action=checkin&method=gps")
    assert bypass.status_code == 423
    assert bypass.get_json()["code"] == "employee_account_onboarding_required"
    setup_page = client.get("/account/setup")
    assert setup_page.status_code == 200
    html = setup_page.get_data(as_text=True)
    assert "bukan verifikasi biometrik" in html
    assert "bukan bukti presensi" in html
    assert "account_onboarding.js" in html
    assert "dashboard_employee.js" not in html
    csrf_token, initial_session_id = _csrf_and_session_id(client)

    password_before_photo = client.post(
        "/account/setup/password",
        json={
            "current_password": provisioned["temporary_password"],
            "new_password": "FinalSecret987!",
            "new_password2": "FinalSecret987!",
        },
        headers={"X-CSRF-Token": csrf_token},
    )
    assert password_before_photo.status_code == 422
    assert "foto referensi" in password_before_photo.get_json()["message"].lower()

    missing = client.post(
        "/account/setup/photo",
        data={"csrf_token": csrf_token, "capture_source": "upload"},
    )
    assert missing.status_code == 400
    invalid = _upload_photo(client, csrf_token, content=b"not-an-image")
    assert invalid.status_code == 400
    assert "bukan gambar" in invalid.get_json()["message"].lower()
    invalid_source = _upload_photo(client, csrf_token, source="attendance")
    assert invalid_source.status_code == 422
    assert "camera atau upload" in invalid_source.get_json()["message"]

    photo = _upload_photo(client, csrf_token)
    assert photo.status_code == 200
    assert photo.get_json()["data"]["biometric_verified"] is False
    assert "no-store" in photo.headers["Cache-Control"]

    conn = _connect(data)
    try:
        user = conn.execute("SELECT selfie_path FROM users WHERE id=?", (provisioned["user_id"],)).fetchone()
        stored_path = str(user["selfie_path"])
        assert stored_path.startswith("uploads/profiles/")
        assert (data["upload_root"] / stored_path.removeprefix("uploads/")).is_file()
        photo_event = conn.execute(
            "SELECT capture_source,event_payload_json FROM employee_account_onboarding_events WHERE provisioning_id=? AND event_type='PHOTO_RECORDED' ORDER BY id DESC LIMIT 1",
            (provisioned["provisioning_id"],),
        ).fetchone()
        assert photo_event["capture_source"] == "upload"
        assert json.loads(photo_event["event_payload_json"]) == {
            "biometric_verified": False,
            "reference_photo": True,
        }
    finally:
        conn.close()

    wrong_current = client.post(
        "/account/setup/password",
        json={
            "current_password": "wrong-password",
            "new_password": "FinalSecret987!",
            "new_password2": "FinalSecret987!",
        },
        headers={"X-CSRF-Token": csrf_token},
    )
    assert wrong_current.status_code == 422
    mismatch = client.post(
        "/account/setup/password",
        json={
            "current_password": provisioned["temporary_password"],
            "new_password": "FinalSecret987!",
            "new_password2": "DifferentSecret987!",
        },
        headers={"X-CSRF-Token": csrf_token},
    )
    assert mismatch.status_code == 422

    complete = client.post(
        "/account/setup/password",
        json={
            "current_password": provisioned["temporary_password"],
            "new_password": "FinalSecret987!",
            "new_password2": "FinalSecret987!",
        },
        headers={"X-CSRF-Token": csrf_token},
    )
    assert complete.status_code == 200
    payload = complete.get_json()
    assert payload["data"] == {"ready": True, "session_regenerated": True}
    rotated_csrf, rotated_session_id = _csrf_and_session_id(client)
    assert rotated_session_id != initial_session_id
    assert rotated_csrf != csrf_token
    assert client.get(payload["next_url"]).status_code == 200

    conn = _connect(data)
    try:
        account = conn.execute(
            "SELECT status FROM employee_account_provisionings WHERE id=?",
            (provisioned["provisioning_id"],),
        ).fetchone()
        user = conn.execute(
            "SELECT password_hash,must_change_password FROM users WHERE id=?",
            (provisioned["user_id"],),
        ).fetchone()
        sessions = {
            int(row["id"]): row["status"]
            for row in conn.execute("SELECT id,status FROM user_sessions WHERE user_id=?", (provisioned["user_id"],))
        }
        events = [
            row[0]
            for row in conn.execute(
                "SELECT event_type FROM employee_account_onboarding_events WHERE provisioning_id=? ORDER BY id",
                (provisioned["provisioning_id"],),
            )
        ]
        assert account["status"] == "READY"
        assert int(user["must_change_password"]) == 0
        assert check_password_hash(user["password_hash"], "FinalSecret987!")
        assert sessions[initial_session_id] == "revoked"
        assert sessions[rotated_session_id] == "active"
        assert events == ["PHOTO_RECORDED", "PASSWORD_CHANGED", "ONBOARDING_COMPLETED"]
    finally:
        conn.close()

    logout = client.post("/logout", data={"csrf_token": rotated_csrf})
    assert logout.status_code == 302
    conn = _connect(data)
    try:
        assert conn.execute("SELECT status FROM user_sessions WHERE id=?", (rotated_session_id,)).fetchone()[0] == "revoked"
    finally:
        conn.close()


def test_phase_l_concurrent_login_reset_and_identity_fail_closed(employee_account_phase_l_db):
    data = employee_account_phase_l_db
    provisioned = _provision(data)
    application = presensi.create_app()
    application.config.update(TESTING=True)
    first = application.test_client()
    second = application.test_client()
    assert _login(first, provisioned).status_code == 200
    assert first.get("/account/setup").status_code == 200
    _first_csrf, first_session_id = _csrf_and_session_id(first)
    assert _login(second, provisioned).status_code == 200
    assert first.get("/account/setup/status").status_code == 401
    assert second.get("/account/setup/status").status_code == 200
    conn = _connect(data)
    try:
        assert conn.execute("SELECT status FROM user_sessions WHERE id=?", (first_session_id,)).fetchone()[0] == "revoked"
    finally:
        conn.close()

    reset_password = "ResetStillPending987!"
    token = presensi._create_password_reset_token(provisioned["user_id"], "phase-l-reset-token")
    reset = application.test_client().post(
        "/api/auth/reset_password",
        json={"token": token, "new_password": reset_password, "new_password2": reset_password},
    )
    assert reset.status_code == 200
    reset_client = application.test_client()
    reset_login = _login(reset_client, provisioned, reset_password)
    assert reset_login.status_code == 200
    assert reset_login.get_json()["next_url"].endswith("/account/setup")
    assert reset_client.get("/api/attendance/proof?action=checkin&method=gps").status_code == 423

    conn = _connect(data)
    try:
        state = AccountOnboardingService(
            conn,
            password_hasher=presensi._generate_password_hash,
            password_checker=check_password_hash,
        ).state(provisioned["user_id"])
        assert state["status"] == "SETUP_PENDING"
        assert state["password_complete"] is True
        assert state["ready"] is False
        conn.execute("UPDATE users SET tenant_id=? WHERE id=?", (data["tenant_b"], provisioned["user_id"]))
        conn.commit()
    finally:
        conn.close()
    foreign_login = _login(application.test_client(), provisioned, reset_password)
    assert foreign_login.status_code == 400
    assert "tidak valid" in foreign_login.get_json()["message"]

    conn = _connect(data)
    try:
        conn.execute(
            "UPDATE users SET tenant_id=?,is_active=0 WHERE id=?",
            (data["tenant_a"], provisioned["user_id"]),
        )
        conn.commit()
    finally:
        conn.close()
    disabled_login = _login(application.test_client(), provisioned, reset_password)
    assert disabled_login.status_code == 400
    assert "tidak aktif" in disabled_login.get_json()["message"]


def test_phase_l_reissue_preserves_reference_photo_and_requires_new_credential(employee_account_phase_l_db):
    data = employee_account_phase_l_db
    provisioned = _provision(data)
    conn = _connect(data)
    try:
        onboarding = AccountOnboardingService(
            conn,
            password_hasher=presensi._generate_password_hash,
            password_checker=check_password_hash,
        )
        actor = {
            "id": provisioned["user_id"],
            "role": "employee",
            "tenant_id": data["tenant_a"],
        }
        onboarding.record_photo(actor, selfie_path="uploads/profiles/reference-existing.png", capture_source="camera")
        conn.execute(
            "INSERT INTO user_sessions (user_id,tenant_id,session_fingerprint,status,created_at,last_seen_at) VALUES (?,?,?,'active',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)",
            (provisioned["user_id"], data["tenant_a"], "phase-l-before-reissue"),
        )
        reissued = AccountProvisioningService(
            conn,
            password_hasher=presensi._generate_password_hash,
        ).reissue(
            _actor(data),
            tenant_id=data["tenant_a"],
            employee_id=81005,
            idempotency_key="phase-l-reissue",
        )
        conn.commit()
        state = onboarding.state(provisioned["user_id"])
        assert state["status"] == "SETUP_PENDING"
        assert state["photo_complete"] is True
        assert state["password_complete"] is False
        assert state["capture_source"] == "camera"
        assert reissued["credential_version"] == 2
        assert reissued["temporary_password"] != provisioned["temporary_password"]
        assert conn.execute("SELECT selfie_path FROM users WHERE id=?", (provisioned["user_id"],)).fetchone()[0] == "uploads/profiles/reference-existing.png"
        assert conn.execute("SELECT status FROM user_sessions WHERE user_id=?", (provisioned["user_id"],)).fetchone()[0] == "revoked"
        with pytest.raises(EmployeeServiceForbidden):
            onboarding.pending_state({"id": provisioned["user_id"], "role": "employee", "tenant_id": data["tenant_b"]})
    finally:
        conn.close()


@pytest.fixture()
def employee_account_phase_l_browser(employee_account_phase_l_db):
    provisioned = _provision(employee_account_phase_l_db)
    application = presensi.create_app()
    application.config.update(TESTING=True)
    port = _free_port()
    server = _ServerThread(application, port)
    server.start()
    yield {
        "base_url": f"http://127.0.0.1:{port}",
        "provisioned": provisioned,
    }
    server.stop()


@pytest.mark.parametrize(
    ("viewport_name", "viewport"),
    (
        ("mobile", {"width": 390, "height": 844}),
        ("desktop", {"width": 1366, "height": 950}),
    ),
)
@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase_l_browser_desktop_mobile_upload_reload_and_completion(
    employee_account_phase_l_browser,
    viewport_name,
    viewport,
):
    base_url = employee_account_phase_l_browser["base_url"]
    provisioned = employee_account_phase_l_browser["provisioned"]
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        context = browser.new_context(viewport=viewport)
        response = context.request.post(
            f"{base_url}/api/auth/login",
            data={
                "identifier": provisioned["work_email"],
                "password": provisioned["temporary_password"],
                "login_type": "email",
            },
        )
        assert response.status == 200
        page = context.new_page()
        page_errors = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.goto(f"{base_url}/account/setup", wait_until="networkidle")
        assert page.get_by_role("heading", name="Aktivasi akun Employee").is_visible()
        assert page.get_by_role("button", name="Ambil selfie").is_visible()
        assert page.get_by_text("Unggah foto", exact=True).is_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
        page.locator("[data-photo-input]").set_input_files({
            "name": "reference.png",
            "mimeType": "image/png",
            "buffer": _png_bytes(),
        })
        page.get_by_text("Sudah tersimpan", exact=True).wait_for()
        page.reload(wait_until="networkidle")
        assert page.get_by_text("Sudah tersimpan", exact=True).is_visible()
        assert page.get_by_role("button", name="Selesaikan aktivasi").is_enabled()
        assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth"), viewport_name
        page.locator('[name="current_password"]').fill(provisioned["temporary_password"])
        page.locator('[name="new_password"]').fill("BrowserFinal987!")
        page.locator('[name="new_password2"]').fill("BrowserFinal987!")
        with page.expect_response("**/account/setup/password") as password_response:
            page.get_by_role("button", name="Selesaikan aktivasi").click()
        assert password_response.value.status == 200
        page.wait_for_url(lambda url: "/dashboard/" in url, timeout=20_000)
        assert not page_errors, page_errors
        context.close()
