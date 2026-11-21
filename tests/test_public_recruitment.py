import base64
import io
import json
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


@pytest.fixture()
def recruitment_app(tmp_path, monkeypatch):
    database = tmp_path / "recruitment.db"
    documents = tmp_path / "private-recruitment"
    monkeypatch.setattr(presensi, "DB_PATH", str(database))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-public-recruitment")
    monkeypatch.setenv("PRESENSI_RECRUITMENT_DOCUMENT_ROOT", str(documents))
    monkeypatch.setattr(presensi, "ENABLE_SEED_DATA", False)
    monkeypatch.setattr(presensi, "DEMO_TENANT_ENABLED", False)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    assert Path(flask_app.config["RECRUITMENT_DOCUMENT_STORAGE_ROOT"]).resolve() == documents.resolve()
    assert Path(flask_app.static_folder).resolve() not in documents.resolve().parents
    conn = sqlite3.connect(database)
    try:
        conn.execute(
            """
            UPDATE tenants
            SET name = 'Recruitment Tenant', slug = 'recruitment-tenant', company_code = 'REC001',
                organization_type = 'outsourcing_workforce', status = 'active', updated_at = CURRENT_TIMESTAMP
            WHERE id = 1
            """
        )
        conn.execute(
            """
            INSERT INTO users (id, email, name, role, password_hash, is_active, tenant_id, tier, created_at)
            VALUES (91, 'hr.recruitment@test.local', 'HR Recruitment', 'hr_superadmin', 'hash', 1, 1, 'enterprise', CURRENT_TIMESTAMP)
            """
        )
        conn.commit()
    finally:
        conn.close()
    return flask_app, database, documents


def _submission(csrf="csrf-recruitment", idempotency="a" * 40):
    return {
        "csrf_token": csrf,
        "idempotency_key": idempotency,
        "company_code": "REC001",
        "preferred_location": "Jakarta Selatan",
        "full_name": "Kandidat Security",
        "nickname": "Kandidat",
        "nik": "3174010101010001",
        "email": "kandidat@example.test",
        "phone": "081234567890",
        "whatsapp": "081234567890",
        "birth_place": "Jakarta",
        "birth_date": "1995-01-01",
        "gender": "Laki-laki",
        "marital_status": "Belum Menikah",
        "address_id": "Jl. Contoh No. 1",
        "province": "DKI Jakarta",
        "city": "Jakarta Selatan",
        "last_education": "SMA / SMK / sederajat",
        "education_institution": "SMK Negeri Contoh",
        "security_certificate_level": "GADA_PRATAMA",
        "security_experience_years": "2.5",
        "emergency_name": "Kontak Darurat",
        "emergency_relationship": "Saudara",
        "emergency_phone": "081298765432",
        "shirt_size": "L",
        "pants_size": "L",
        "shoe_size": "42",
        "ready_for_shift": "on",
        "ready_for_placement": "on",
        "data_accuracy": "on",
        "privacy_consent": "on",
        "profile_photo": (io.BytesIO(PNG_1X1), "photo.png", "image/png"),
        "cv": (io.BytesIO(b"%PDF-1.4\n%%EOF"), "cv.pdf", "application/pdf"),
        "ktp": (io.BytesIO(PNG_1X1), "ktp.png", "image/png"),
    }


def _set_csrf(client, token="csrf-recruitment"):
    with client.session_transaction() as session:
        session["csrf_token"] = token


def _set_admin(client, token="csrf-recruitment"):
    with client.session_transaction() as session:
        session["user"] = {
            "id": 91,
            "email": "hr.recruitment@test.local",
            "name": "HR Recruitment",
            "role": "hr_superadmin",
            "tenant_id": 1,
            "tier": "enterprise",
        }
        session["csrf_token"] = token


def test_login_hero_links_to_public_security_officer_form(recruitment_app):
    flask_app, _database, _documents = recruitment_app
    with flask_app.test_client() as client:
        login = client.get("/")
        form = client.get("/recruitment/apply?project=Project%20Alpha")
    assert login.status_code == 200
    assert 'href="/recruitment/apply"' in login.get_data(as_text=True)
    html = form.get_data(as_text=True)
    assert form.status_code == 200
    assert "Security Officer" in html
    assert 'name="project_reference" value="Project Alpha"' in html
    assert 'name="privacy_consent"' in html
    assert 'name="security_certificate_level"' in html


def test_public_submission_persists_aggregate_and_private_documents(recruitment_app):
    flask_app, database, documents = recruitment_app
    with flask_app.test_client() as client:
        _set_csrf(client)
        response = client.post(
            "/api/recruitment/applications",
            data=_submission(),
            content_type="multipart/form-data",
        )
    payload = response.get_json()
    assert response.status_code == 201
    assert payload["ok"] is True
    assert payload["data"]["application_number"].startswith("REC-")

    conn = sqlite3.connect(database)
    conn.row_factory = sqlite3.Row
    try:
        application = conn.execute("SELECT * FROM recruitment_applications").fetchone()
        stored = json.loads(application["payload_json"])
        document_rows = conn.execute("SELECT * FROM recruitment_documents ORDER BY document_type").fetchall()
    finally:
        conn.close()
    assert application["status"] == "SUBMITTED"
    assert application["position_code"] == "SECURITY_OFFICER"
    assert stored["ready_for_shift"] is True
    assert "csrf_token" not in stored
    assert "idempotency_key" not in stored
    assert "company_code" not in stored
    assert {row["document_type"] for row in document_rows} == {"profile_photo", "cv", "ktp"}
    assert all((documents / row["storage_key"]).is_file() for row in document_rows)
    assert all("_recruitment_private" not in rule.rule for rule in flask_app.url_map.iter_rules())


def test_public_submission_is_idempotent(recruitment_app):
    flask_app, database, _documents = recruitment_app
    with flask_app.test_client() as client:
        _set_csrf(client)
        first = client.post("/api/recruitment/applications", data=_submission(), content_type="multipart/form-data")
        second = client.post("/api/recruitment/applications", data=_submission(), content_type="multipart/form-data")
    assert first.status_code == 201
    assert second.status_code == 200
    assert first.get_json()["data"]["application_number"] == second.get_json()["data"]["application_number"]
    conn = sqlite3.connect(database)
    try:
        assert conn.execute("SELECT COUNT(*) FROM recruitment_applications").fetchone()[0] == 1
    finally:
        conn.close()


def test_public_submission_rejects_invalid_csrf_and_nik(recruitment_app):
    flask_app, database, _documents = recruitment_app
    with flask_app.test_client() as client:
        _set_csrf(client)
        csrf_error = client.post("/api/recruitment/applications", data=_submission(csrf="wrong"), content_type="multipart/form-data")
        invalid = _submission(idempotency="b" * 40)
        invalid["nik"] = "123"
        nik_error = client.post("/api/recruitment/applications", data=invalid, content_type="multipart/form-data")
        wrong_tenant = _submission(idempotency="g" * 40)
        wrong_tenant["company_code"] = "UNKNOWN"
        tenant_error = client.post("/api/recruitment/applications", data=wrong_tenant, content_type="multipart/form-data")
        form_error = client.get("/recruitment/apply?company_code=UNKNOWN")
    assert csrf_error.status_code == 403
    assert nik_error.status_code == 422
    assert nik_error.get_json()["details"]["field"] == "nik"
    assert tenant_error.status_code == 422
    assert tenant_error.get_json()["code"] == "recruitment_tenant_not_found"
    assert form_error.status_code == 404
    conn = sqlite3.connect(database)
    try:
        assert conn.execute("SELECT COUNT(*) FROM recruitment_applications").fetchone()[0] == 0
    finally:
        conn.close()


def test_public_submission_rejects_spoofed_file_signature(recruitment_app):
    flask_app, _database, _documents = recruitment_app
    with flask_app.test_client() as client:
        _set_csrf(client)
        data = _submission(idempotency="c" * 40)
        data["cv"] = (io.BytesIO(b"not-a-pdf"), "cv.pdf", "application/pdf")
        response = client.post("/api/recruitment/applications", data=data, content_type="multipart/form-data")
    assert response.status_code == 422
    assert response.get_json()["details"]["field"] == "cv"


def test_admin_accept_toggle_creates_one_employee_draft_and_preserves_domain_boundary(recruitment_app):
    flask_app, database, _documents = recruitment_app
    with flask_app.test_client() as client:
        _set_csrf(client)
        submitted = client.post(
            "/api/recruitment/applications",
            data=_submission(idempotency="d" * 40),
            content_type="multipart/form-data",
        )
        assert submitted.status_code == 201
        conn = sqlite3.connect(database)
        application_id = conn.execute("SELECT id FROM recruitment_applications").fetchone()[0]
        conn.close()

        _set_admin(client)
        listing = client.get("/dashboard/admin/recruitment")
        detail = client.get(f"/dashboard/admin/recruitment/{application_id}")
        document_id = detail.get_json()["data"]["documents"][0]["id"]
        downloaded = client.get(f"/dashboard/admin/recruitment/{application_id}/documents/{document_id}/download")
        accepted = client.post(
            f"/dashboard/admin/recruitment/{application_id}/accept",
            json={"expected_revision": 1},
            headers={"X-CSRF-Token": "csrf-recruitment"},
        )
        replay = client.post(
            f"/dashboard/admin/recruitment/{application_id}/accept",
            json={"expected_revision": 1},
            headers={"X-CSRF-Token": "csrf-recruitment"},
        )

    assert listing.status_code == 200
    assert "Kandidat Security" in listing.get_data(as_text=True)
    assert detail.status_code == 200
    assert downloaded.status_code == 200
    assert downloaded.headers["Content-Disposition"].startswith("attachment;")
    assert accepted.status_code == 201, accepted.get_json()
    assert replay.status_code == 200
    employee_id = accepted.get_json()["data"]["employee_id"]
    assert replay.get_json()["data"]["employee_id"] == employee_id

    conn = sqlite3.connect(database)
    conn.row_factory = sqlite3.Row
    try:
        application = conn.execute("SELECT * FROM recruitment_applications WHERE id = ?", (application_id,)).fetchone()
        employee = conn.execute("SELECT * FROM employees WHERE id = ?", (employee_id,)).fetchone()
        employment = conn.execute("SELECT * FROM employee_employments WHERE employee_id = ?", (employee_id,)).fetchone()
        personal = conn.execute("SELECT * FROM employee_personal_profiles WHERE employee_id = ?", (employee_id,)).fetchone()
        users = conn.execute("SELECT COUNT(*) FROM users WHERE tenant_id = 1 AND role = 'employee'").fetchone()[0]
        assignments = conn.execute("SELECT COUNT(*) FROM assignments WHERE employee_id = ?", (employee_id,)).fetchone()[0]
    finally:
        conn.close()
    assert application["status"] == "HIRED"
    assert application["accepted_employee_id"] == employee_id
    assert employee["is_active"] == 0
    assert employee["employee_number"].startswith("REC-")
    assert employee["ktp_number"] == "3174010101010001"
    assert employment["employment_status"] == "draft"
    assert employment["position_name"] == "Security Officer"
    assert personal["gender"] == "male"
    assert users == 0
    assert assignments == 0


def test_admin_recruitment_list_and_detail_are_tenant_isolated(recruitment_app):
    flask_app, database, _documents = recruitment_app
    with flask_app.test_client() as client:
        _set_csrf(client)
        submitted = client.post("/api/recruitment/applications", data=_submission(idempotency="e" * 40), content_type="multipart/form-data")
        assert submitted.status_code == 201
    conn = sqlite3.connect(database)
    try:
        application_id = conn.execute("SELECT id FROM recruitment_applications").fetchone()[0]
        conn.execute("INSERT INTO tenants (id, name, slug, company_code, organization_type, status, created_at) VALUES (2, 'Other Tenant', 'other-tenant', 'OTH001', 'single_branch', 'active', CURRENT_TIMESTAMP)")
        conn.execute("INSERT INTO users (id, email, name, role, password_hash, is_active, tenant_id, tier, created_at) VALUES (92, 'hr.other@test.local', 'Other HR', 'hr_superadmin', 'hash', 1, 2, 'enterprise', CURRENT_TIMESTAMP)")
        conn.commit()
    finally:
        conn.close()
    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {"id": 92, "email": "hr.other@test.local", "name": "Other HR", "role": "hr_superadmin", "tenant_id": 2, "tier": "enterprise"}
            session["csrf_token"] = "csrf-other"
        listing = client.get("/dashboard/admin/recruitment")
        detail = client.get(f"/dashboard/admin/recruitment/{application_id}")
        document = client.get(f"/dashboard/admin/recruitment/{application_id}/documents/1/download")
    assert listing.status_code == 200
    assert "kandidat@example.test" not in listing.get_data(as_text=True)
    assert detail.status_code == 404
    assert document.status_code == 404


def test_acceptance_conflict_rolls_back_and_keeps_application_submitted(recruitment_app):
    flask_app, database, _documents = recruitment_app
    with flask_app.test_client() as client:
        _set_csrf(client)
        submitted = client.post("/api/recruitment/applications", data=_submission(idempotency="f" * 40), content_type="multipart/form-data")
        assert submitted.status_code == 201
    conn = sqlite3.connect(database)
    try:
        application_id = conn.execute("SELECT id FROM recruitment_applications").fetchone()[0]
        conn.execute(
            """
            INSERT INTO employees (id, nik, employee_number, name, full_name, email, no_hp, address, gender, status_nikah, is_active, tenant_id, created_at)
            VALUES (777, 'EXISTING-777', 'EXISTING-777', 'Existing', 'Existing', 'kandidat@example.test', '081111111111', 'Alamat', 'Laki-laki', 'Belum Menikah', 0, 1, CURRENT_TIMESTAMP)
            """
        )
        conn.commit()
    finally:
        conn.close()
    with flask_app.test_client() as client:
        _set_admin(client)
        response = client.post(
            f"/dashboard/admin/recruitment/{application_id}/accept",
            json={"expected_revision": 1},
            headers={"X-CSRF-Token": "csrf-recruitment"},
        )
    assert response.status_code == 409
    assert response.get_json()["code"] == "employee_create_conflict"
    conn = sqlite3.connect(database)
    try:
        application = conn.execute("SELECT status, accepted_employee_id FROM recruitment_applications WHERE id = ?", (application_id,)).fetchone()
        assert application == ("SUBMITTED", None)
        assert conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == 1
    finally:
        conn.close()


def test_public_recruitment_ui_layout_and_navigation_assets(recruitment_app):
    flask_app, _database, _documents = recruitment_app
    with flask_app.test_client() as client:
        response = client.get("/recruitment/apply")
        css_response = client.get("/static/css/recruitment.css")
        js_response = client.get("/static/js/recruitment.js")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert '<header class="recruitment-header">' in html
    assert "recruitment-brand" in html
    assert "recruitment-hero" in html
    assert "form-shell" in html

    assert css_response.status_code == 200
    css = css_response.get_data(as_text=True)
    assert "justify-content: center" in css
    assert ".recruitment-header" in css
    assert ".recruitment-shell" in css
    assert "min(1560px" in css
    assert ".recruitment-hero" in css
    assert "text-align: center" in css

    assert js_response.status_code == 200
    js = js_response.get_data(as_text=True)
    assert "showStep(active + 1)" in js
    assert "showStep(index)" in js
    assert "validateStep(active)" not in js.split("next.addEventListener")[1].split("submit")[0]


