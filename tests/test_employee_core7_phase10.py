import io
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


@pytest.fixture()
def employee_core7_phase10_db(tmp_path, monkeypatch):
    db_path = tmp_path / "employee_core7_phase10.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-employee-core7-phase10")
    monkeypatch.setenv("PRESENSI_EMPLOYEE_DOCUMENT_ROOT", str(tmp_path / "private_docs"))
    presensi._init_db()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT OR IGNORE INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (1, 'Phase 10 Tenant', 'phase-10-tenant', 'outsourcing_workforce', 'active', '2026-07-11 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO tenant_settings (
                tenant_id, timezone, locale, attendance_policy_json,
                payroll_policy_json, api_policy_json, module_preferences_json,
                company_profile_required, company_profile_completed, created_at, updated_at
            ) VALUES (1, 'Asia/Jakarta', 'id-ID', '{}', '{}', '{}', '{}', 0, 1, '2026-07-11 08:00:00', '2026-07-11 08:00:00')
            """
        )
        conn.execute(
            """
            UPDATE tenant_settings
            SET company_profile_required = 0,
                company_profile_completed = 1,
                company_profile_completed_at = '2026-07-11 08:00:00'
            WHERE tenant_id = 1
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO company_profiles (
                tenant_id, company_name, legal_name, address_line_1, address_line_2,
                province, city, district, village, postal_code, country, timezone,
                default_currency, primary_contact_name, primary_contact_email,
                payroll_signer_name, payroll_signer_title, is_completed, completed_at,
                created_at, updated_at
            ) VALUES (
                1, 'Phase 10 Tenant', 'Phase 10 Tenant Legal', 'Jl Tenant', 'Tower 10',
                'DKI Jakarta', 'Jakarta', 'Kebayoran', 'Gandaria', '12140',
                'Indonesia', 'Asia/Jakarta', 'IDR', 'PIC Phase 10',
                'pic.phase10@test.local', 'PIC Phase 10', 'HR Manager', 1,
                '2026-07-11 08:00:00', '2026-07-11 08:00:00', '2026-07-11 08:00:00'
            )
            """
        )
        conn.execute(
            """
            INSERT INTO users (id, email, name, role, password_hash, is_active, tier, tenant_id, created_at)
            VALUES (900, 'phase10.admin@test.local', 'Phase 10 Admin', 'hr_superadmin', 'hash', 1, 'enterprise', 1, '2026-07-11 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO employees (
                id, nik, name, email, no_hp, address, gender, is_active,
                created_at, tenant_id, employee_number, status_nikah
            ) VALUES (
                9001, 'EMP-P10', 'Phase Ten', 'phase10@test.local',
                '0812101010', 'Jl Phase 10', 'Laki-laki', 1,
                '2026-07-11 08:00:00', 1, 'EMP-P10', 'Belum Menikah'
            )
            """
        )
        presensi._ensure_employee_core7_phase10_schema(conn)
        conn.commit()
    finally:
        conn.close()
    return db_path


def _session_admin(client):
    with client.session_transaction() as sess:
        sess["user"] = {
            "id": 900,
            "email": "phase10.admin@test.local",
            "role": "hr_superadmin",
            "name": "Phase 10 Admin",
            "tier": "enterprise",
            "tenant_id": 1,
        }
        sess["csrf_token"] = "csrf-phase10"


def _columns(conn, table):
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}


def test_employee_phase10_schema_and_admin_page_expose_documents_inside_add_on_tab(employee_core7_phase10_db):
    conn = sqlite3.connect(employee_core7_phase10_db)
    conn.row_factory = sqlite3.Row
    try:
        assert {"document_type", "storage_key", "mime_type", "is_confidential", "antivirus_status"} <= _columns(conn, "employee_documents")
        type_codes = {row["code"] for row in conn.execute("SELECT code FROM employee_document_types").fetchall()}
        assert {"ktp", "contract", "medical_document", "other"} <= type_codes
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_admin(client)
        response = client.get("/dashboard/admin/employees/9001?tab=additional-information")
        html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'data-employee-tab="' + 'documents"' not in html
    assert 'data-employee-tab="additional-information"' in html
    assert 'data-action-upload="/dashboard/admin/employees/9001/documents/upload"' in html
    assert 'data-document-base="/dashboard/admin/employees/9001/documents"' in html


def test_employee_phase10_document_upload_shortcut_does_not_navigate_history(employee_core7_phase10_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_admin(client)
        response = client.get(
            "/dashboard/admin/employees/9001?tab=additional-information&section=documents"
        )
        html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'data-doc-scroll-to-upload aria-controls="employee-doc-upload-box"' in html
    assert 'href="#employee-doc-upload-box"' not in html
    assert "scrollToUploadButton?.addEventListener('click', (event) => {" in html
    assert "uploadPanel.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });" in html


def test_employee_phase10_upload_download_verify_and_archive(employee_core7_phase10_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-phase10"}

    with flask_app.test_client() as client:
        _session_admin(client)
        upload = client.post(
            "/dashboard/admin/employees/9001/documents/upload",
            data={
                "csrf_token": "csrf-phase10",
                "document_type": "ktp",
                "document_name": "KTP Phase 10",
                "file": (io.BytesIO(b"%PDF-1.4 phase10"), "ktp.pdf"),
            },
            headers=headers,
            content_type="multipart/form-data",
        )
        payload = upload.get_json()
        document_id = payload["data"]["id"]
        detail = client.get("/dashboard/admin/employees/9001/documents").get_json()
        download = client.get(f"/dashboard/admin/employees/9001/documents/{document_id}/download")
        verify = client.post(
            f"/dashboard/admin/employees/9001/documents/{document_id}/verify",
            json={"verification_status": "verified"},
            headers=headers,
        )
        archive = client.post(
            f"/dashboard/admin/employees/9001/documents/{document_id}/archive",
            json={"reason": "test archive"},
            headers=headers,
        )
        after_archive = client.get("/dashboard/admin/employees/9001/documents").get_json()

    assert upload.status_code == 201
    assert "storage_key" not in payload["data"]
    assert detail["data"]["documents"][0]["document_name"] == "KTP Phase 10"
    assert "storage_key" not in detail["data"]["documents"][0]
    assert download.status_code == 200
    assert download.data == b"%PDF-1.4 phase10"
    assert verify.status_code == 200
    assert verify.get_json()["data"]["verification_status"] == "verified"
    assert archive.status_code == 200
    assert after_archive["data"]["documents"] == []


def test_employee_phase10_confidential_filter_and_file_validation(employee_core7_phase10_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-phase10"}

    with flask_app.test_client() as client:
        _session_admin(client)
        invalid = client.post(
            "/dashboard/admin/employees/9001/documents/upload",
            data={
                "csrf_token": "csrf-phase10",
                "document_type": "ktp",
                "document_name": "Bad",
                "file": (io.BytesIO(b"bad"), "bad.exe"),
            },
            headers=headers,
            content_type="multipart/form-data",
        )
        confidential = client.post(
            "/dashboard/admin/employees/9001/documents/upload",
            data={
                "csrf_token": "csrf-phase10",
                "document_type": "medical_document",
                "document_name": "Medical Confidential",
                "is_confidential": "1",
                "file": (io.BytesIO(b"\x89PNG\r\n\x1a\nphase10"), "medical.png"),
            },
            headers=headers,
            content_type="multipart/form-data",
        )
        default_detail = client.get("/dashboard/admin/employees/9001/documents").get_json()
        confidential_detail = client.get("/dashboard/admin/employees/9001/documents?include_confidential=1").get_json()

    assert invalid.status_code == 400
    assert confidential.status_code == 201
    assert default_detail["data"]["documents"] == []
    assert confidential_detail["data"]["documents"][0]["document_name"] == "Medical Confidential"


def test_employee_phase10_replace_document_and_inline_preview(employee_core7_phase10_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-phase10"}

    with flask_app.test_client() as client:
        _session_admin(client)
        # 1. Initial upload
        upload1 = client.post(
            "/dashboard/admin/employees/9001/documents/upload",
            data={
                "csrf_token": "csrf-phase10",
                "document_type": "ktp",
                "document_name": "KTP Lama",
                "file": (io.BytesIO(b"%PDF-1.4 ktp-lama"), "ktp_lama.pdf"),
            },
            headers=headers,
            content_type="multipart/form-data",
        )
        doc1_id = upload1.get_json()["data"]["id"]

        # 2. Preview inline vs attachment
        dl_preview = client.get(f"/dashboard/admin/employees/9001/documents/{doc1_id}/download?preview=1")
        assert dl_preview.status_code == 200
        assert dl_preview.headers.get("Content-Disposition", "").startswith("inline")

        dl_attach = client.get(f"/dashboard/admin/employees/9001/documents/{doc1_id}/download")
        assert dl_attach.status_code == 200
        assert "attachment" in dl_attach.headers.get("Content-Disposition", "")

        # 3. Replace document
        upload2 = client.post(
            "/dashboard/admin/employees/9001/documents/upload",
            data={
                "csrf_token": "csrf-phase10",
                "replace_document_id": str(doc1_id),
                "document_type": "ktp",
                "document_name": "KTP Baru Diganti",
                "notes": "Pembaruan KTP dari Document Hub",
                "file": (io.BytesIO(b"%PDF-1.4 ktp-baru"), "ktp_baru.pdf"),
            },
            headers=headers,
            content_type="multipart/form-data",
        )
        assert upload2.status_code == 201
        doc2_id = upload2.get_json()["data"]["id"]
        assert doc2_id != doc1_id

        # 4. Active document list should now contain KTP Baru Diganti, older one archived
        active_docs = client.get("/dashboard/admin/employees/9001/documents").get_json()["data"]["documents"]
        assert len(active_docs) == 1
        assert active_docs[0]["id"] == doc2_id
        assert active_docs[0]["document_name"] == "KTP Baru Diganti"

        # 5. Detail HTML with ?tab=additional-information&section=documents
        detail_view = client.get("/dashboard/admin/employees/9001?tab=additional-information&section=documents")
        assert detail_view.status_code == 200
        html = detail_view.get_data(as_text=True)
        assert 'data-initial-section="documents"' in html
        assert 'data-employee-doc-workspace' in html
        assert 'KTP Baru Diganti' in html
