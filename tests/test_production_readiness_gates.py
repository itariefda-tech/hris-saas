import json
import io
import subprocess
import sys
from pathlib import Path

import pytest
from werkzeug.datastructures import FileStorage

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


@pytest.fixture()
def readiness_db(tmp_path, monkeypatch):
    db_path = tmp_path / "readiness.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("PRESENSI_DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-readiness-gates")
    presensi._init_db()
    return db_path


def _seed_ready_tenant() -> int:
    result = presensi._provision_tenant_foundation(
        tenant_name="Readiness Gates Tenant",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
    )
    tenant_id = int(result["tenant_id"])
    site = presensi._list_sites_for_tenant(tenant_id)[0]
    user_id = presensi._create_user(
        name="Readiness Employee",
        email="readiness.employee@test.local",
        role="employee",
        password="secret123",
        tenant_id=tenant_id,
        client_id=site.get("client_id"),
        site_id=site.get("id"),
        tier="enterprise",
    )
    presensi._create_employee(
        nik="READY-001",
        name="Readiness Employee",
        email="readiness.employee@test.local",
        no_hp="0812888000",
        address="Jakarta",
        gender="L",
        status_nikah="single",
        notes=None,
        site_id=int(site["id"]),
        client_id=int(site["client_id"]),
        tenant_id=tenant_id,
    )
    presensi._create_assignment(
        user_id,
        int(site["id"]),
        None,
        "Security Guard",
        "2026-06-01",
        None,
        "ACTIVE",
    )
    presensi._save_company_profile(
        tenant_id,
        {
            "company_name": "Readiness Gates Tenant",
            "legal_name": "PT Readiness Gates Tenant",
            "business_type": "PT",
            "industry": "Workforce",
            "tax_id": "09.123.456.7-890.000",
            "registration_number": "NIB-123456",
            "email": "readiness.company@test.local",
            "phone": "021-123456",
            "address_line_1": "Jl. Readiness No. 1",
            "address_line_2": "Gedung Readiness",
            "province": "DKI Jakarta",
            "city": "Jakarta Selatan",
            "district": "Setiabudi",
            "village": "Karet Kuningan",
            "postal_code": "12910",
            "country": "Indonesia",
            "timezone": "Asia/Jakarta",
            "default_currency": "IDR",
            "primary_contact_name": "Readiness PIC",
            "primary_contact_title": "HR Manager",
            "primary_contact_email": "readiness.pic@test.local",
            "primary_contact_phone": "081200000001",
            "bank_name": "Bank Mandiri",
            "payroll_signer_name": "Readiness Signer",
            "payroll_signer_title": "HR Director",
        },
    )
    presensi._apply_company_profile_to_ho_site(tenant_id, force=True)
    presensi._apply_company_profile_to_internal_ho_client(tenant_id, force=True)
    return tenant_id


def test_operator_readiness_checklist_exposes_production_gates(readiness_db):
    tenant_id = _seed_ready_tenant()

    payload = presensi._operator_readiness_checklist(tenant_id)

    assert payload["tenant_id"] == tenant_id
    gate_keys = {gate["key"] for gate in payload["gates"]}
    assert gate_keys == {
        "tenant_onboarding",
        "company_profile",
        "client_scope",
        "employee_assignment",
        "attendance_proof",
        "payroll_report_export",
        "audit_logging",
    }
    assert all("label" in gate and "detail" in gate for gate in payload["gates"])


def test_readiness_checklist_cli_returns_json(readiness_db):
    tenant_id = _seed_ready_tenant()
    flask_app = presensi.create_app()
    runner = flask_app.test_cli_runner()

    result = runner.invoke(args=["readiness-checklist", "--tenant-id", str(tenant_id), "--json-output"])

    assert result.exit_code in {0, 1}
    payload = json.loads(result.output)
    assert payload["tenant_id"] == tenant_id
    assert {gate["key"] for gate in payload["gates"]} >= {"tenant_onboarding", "audit_logging"}


def test_health_probe_and_runtime_files_use_persistent_roots(readiness_db, tmp_path, monkeypatch):
    upload_root = tmp_path / "persistent-uploads"
    generated_root = tmp_path / "persistent-generated"
    employee_import_root = tmp_path / "persistent-employee-imports"
    monkeypatch.setenv("PRESENSI_UPLOAD_ROOT", str(upload_root))
    monkeypatch.setenv("PRESENSI_GENERATED_ROOT", str(generated_root))
    monkeypatch.setenv("EMPLOYEE_IMPORT_STORAGE_ROOT", str(employee_import_root))
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    response = flask_app.test_client().get("/healthz")
    assert response.status_code == 200
    assert response.get_json()["checks"] == {
        "database": True,
        "employee_imports": True,
        "generated": True,
        "uploads": True,
    }
    compatibility = flask_app.test_client().get("/health")
    assert compatibility.status_code == 200
    assert "database_path" not in compatibility.get_json()
    assert flask_app.test_client().get("/uploads/leave/private.pdf").status_code == 401

    upload = FileStorage(
        stream=io.BytesIO(b"%PDF-production-readiness"),
        filename="evidence.pdf",
        content_type="application/pdf",
    )
    relative = presensi._save_leave_attachment(upload, "uploads/leave", 2 * 1024 * 1024)

    assert relative.startswith("uploads/leave/")
    assert (upload_root / relative.removeprefix("uploads/")).exists()
    assert presensi._generated_storage_root() == str(generated_root)


def test_sqlite_backup_restore_rehearsal_script_runs(tmp_path):
    result = subprocess.run(
        [
            sys.executable,
            "scripts/production_rehearsal.py",
            "--mode",
            "sqlite",
            "--workdir",
            str(tmp_path),
        ],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    rehearsal = payload["results"][0]
    assert rehearsal["mode"] == "sqlite"
    assert rehearsal["ok"] is True
    assert rehearsal["counts"]["tenants"] >= 1
    assert rehearsal["smoke"]["login_status"] == 200


def test_attendance_scheduler_rehearsal_runs_cli_out_of_process_and_is_idempotent(tmp_path):
    result = subprocess.run(
        [
            sys.executable,
            "scripts/production_rehearsal.py",
            "--mode",
            "attendance-scheduler",
            "--workdir",
            str(tmp_path),
        ],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    rehearsal = payload["results"][0]
    assert rehearsal["mode"] == "attendance-scheduler"
    assert rehearsal["ok"] is True
    assert rehearsal["first_invocation"]["created_count"] == 1
    assert rehearsal["second_invocation"]["candidate_count"] == 0
    assert rehearsal["checkout_event_count"] == 1
    assert rehearsal["attendance_checkout_count"] == 1
    assert rehearsal["calculation"]["actual_checkout"] == "17:00"
    assert rehearsal["calculation"]["early_checkin_minutes"] == 15
    assert rehearsal["timesheet_ready"] is True
