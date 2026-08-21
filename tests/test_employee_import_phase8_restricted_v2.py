from __future__ import annotations

from datetime import datetime
from io import BytesIO
import json
import sqlite3

from openpyxl import load_workbook
import pytest

import app as presensi
from services.employee import (
    EMPLOYEE_IMPORT_V1_CONTRACT, EMPLOYEE_IMPORT_V2_CONTRACT,
    EmployeeImportCommitService, EmployeeImportTemplateGenerator,
    EmployeeImportValidationService,
    employee_import_manifest_secret,
)


SECRET_TEXT = "phase8-application-secret"
ACTOR = {"id": 880, "email": "phase8@test.local", "role": "hr_superadmin", "tenant_id": 1,
         "permissions": {"manage_employees_add": True}}


@pytest.fixture()
def phase8_app(tmp_path, monkeypatch):
    path = tmp_path / "phase8.db"; storage = tmp_path / "private"
    monkeypatch.setattr(presensi, "DB_PATH", str(path)); monkeypatch.setenv("FLASK_SECRET", SECRET_TEXT)
    presensi._init_db()
    conn = sqlite3.connect(path)
    conn.execute("INSERT OR IGNORE INTO tenants(id,name,slug,organization_type,status,created_at) VALUES(1,'P8','p8','company','active',CURRENT_TIMESTAMP)")
    conn.execute("INSERT OR REPLACE INTO tenant_settings(tenant_id,timezone,locale,attendance_policy_json,payroll_policy_json,api_policy_json,module_preferences_json,company_profile_required,company_profile_completed,company_profile_completed_at,created_at,updated_at) VALUES(1,'Asia/Jakarta','id-ID','{}','{}','{}','{}',0,1,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO users(id,email,name,role,password_hash,is_active,tier,tenant_id,created_at) VALUES(880,'phase8@test.local','Phase 8','hr_superadmin','hash',1,'enterprise',1,CURRENT_TIMESTAMP)")
    conn.commit(); conn.close()
    app = presensi.create_app(); app.config.update(
        TESTING=True, EMPLOYEE_IMPORT_STORAGE_ROOT=str(storage),
        EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED=True,
    )
    presensi._set_owner_console_independent_features(
        {presensi.EMPLOYEE_IMPORT_FEATURE_FLAG: True}, 1
    )
    return app, path, storage


def _login(client):
    with client.session_transaction() as session:
        session["user"] = {"id": 880, "email": "phase8@test.local", "role": "hr_superadmin",
                           "name": "Phase 8", "tier": "enterprise", "tenant_id": 1}
        session["csrf_token"] = "phase8-csrf"


def _workbook(app, *, duplicate_primary=False, bank_code=None, account_number="1234567890"):
    conn = sqlite3.connect(presensi.DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        template = EmployeeImportTemplateGenerator(
            conn,
            manifest_secret=employee_import_manifest_secret(SECRET_TEXT),
            contract=EMPLOYEE_IMPORT_V2_CONTRACT,
        ).generate(ACTOR, tenant_id=1)
    finally:
        conn.close()
    filename = template.filename
    workbook = load_workbook(BytesIO(template.payload)); number = "P8-001"
    assert workbook.sheetnames == list(EMPLOYEE_IMPORT_V2_CONTRACT.sheet_names)
    workbook["Employees"].append(
        [number, "Phase Eight", "phase8.employee@example.test", "081288800001", "male", "single",
         None, None, None, None, "Indonesia", None, None, "permanent", None, None, None, None,
         None, None, None, None, None, None, None, None, False])
    workbook["Addresses"].append(
        [number, "registered", "Jl Phase 8", "DKI", "Jakarta", None, None, "10110", True, False, False])
    workbook["Bank_Accounts"].append(
        [number, bank_code, "Bank Aman", "Jakarta", account_number, "Phase Eight", True, False])
    if duplicate_primary:
        workbook["Bank_Accounts"].append(
            [number, None, "Bank Dua", "Jakarta", "9876543210", "Phase Eight", True, False])
    workbook["Payroll_Finance"].append(
        [number, "employee", "TK0", "bank_transfer", datetime(2026, 8, 15), "IDR", False])
    for compliance_type, document_number in (("ktp", "3174000011112222"),
                                              ("npwp", "123456789012345"),
                                              ("bpjs_kesehatan", "0000111122223"),
                                              ("bpjs_tk", "0000999988887")):
        workbook["Legal_Compliance"].append(
            [number, compliance_type, document_number, datetime(2020, 1, 1), None,
             "Authority", None, None, False])
    output = BytesIO(); workbook.save(output); workbook.close()
    return output.getvalue(), filename, number


def _upload(app, **kwargs):
    payload, filename, number = _workbook(app, **kwargs)
    with app.test_client() as client:
        _login(client)
        response = client.post("/dashboard/admin/employees/import/batches", data={
            "csrf_token": "phase8-csrf", "file": (BytesIO(payload), filename)})
    assert response.status_code == 201
    return response.get_json(), number, payload, filename


def _connect(path):
    conn = sqlite3.connect(path, timeout=30); conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON"); return conn


def _service(conn, storage, failure_hook=None):
    return EmployeeImportCommitService(conn, storage_root=storage,
        manifest_secret=employee_import_manifest_secret(SECRET_TEXT), failure_hook=failure_hook)


def test_phase8_v2_atomic_restricted_commit_defaults_mirrors_and_redaction(phase8_app):
    app, path, storage = phase8_app; batch, number, payload, _ = _upload(app)
    assert batch["status"] == "READY" and batch["template_version"] == "2"
    sensitive = ("1234567890", "3174000011112222", "123456789012345", "0000111122223")
    serialized_preview = json.dumps(batch, sort_keys=True)
    assert all(value not in serialized_preview for value in sensitive)
    conn = _connect(path); docs_before = conn.execute("SELECT COUNT(*) FROM employee_documents").fetchone()[0]
    payroll_before = conn.execute("SELECT COUNT(*) FROM payroll").fetchone()[0]
    result = _service(conn, storage).commit(ACTOR, tenant_id=1, batch_id=batch["batch_id"],
        idempotency_key="phase8-happy-commit", confirmed=True, warnings_acknowledged=True)
    record = result["created_records"][0]
    assert (record["bank_account_count"], record["payroll_finance_count"],
            record["legal_compliance_count"]) == (1, 1, 4)
    employee_id = conn.execute("SELECT id FROM employees WHERE employee_number=?", (number,)).fetchone()[0]
    bank = dict(conn.execute("SELECT * FROM employee_bank_accounts WHERE employee_id=?", (employee_id,)).fetchone())
    assert (bank["bank_id"], bank["bank_name"], bank["verification_status"], bank["document_id"], bank["is_primary"]) == (None, "Bank Aman", "unverified", None, 1)
    compliance = {row["compliance_type"]: dict(row) for row in conn.execute(
        "SELECT * FROM employee_compliance_records WHERE employee_id=?", (employee_id,)).fetchall()}
    assert len(compliance) == 4 and {row["status"] for row in compliance.values()} == {"pending_verification"}
    assert {row["document_id"] for row in compliance.values()} == {None}
    personal = dict(conn.execute("SELECT * FROM employee_personal_profiles WHERE employee_id=?", (employee_id,)).fetchone())
    finance = dict(conn.execute("SELECT * FROM employee_payroll_finance_profiles WHERE employee_id=?", (employee_id,)).fetchone())
    assert personal["national_id_number"] == compliance["ktp"]["document_number"]
    assert personal["tax_number"] == finance["tax_number"] == compliance["npwp"]["document_number"]
    assert finance["bpjs_health_number"] == compliance["bpjs_kesehatan"]["document_number"]
    assert finance["bpjs_employment_number"] == compliance["bpjs_tk"]["document_number"]
    assert finance["verification_status"] == "unverified"
    assert conn.execute("SELECT COUNT(*) FROM employee_documents").fetchone()[0] == docs_before
    assert conn.execute("SELECT COUNT(*) FROM payroll").fetchone()[0] == payroll_before
    audit = conn.execute("SELECT details_json FROM audit_logs WHERE action='EMPLOYEE_IMPORT_BATCH_COMMIT' ORDER BY id DESC LIMIT 1").fetchone()[0]
    assert all(value not in audit for value in sensitive)
    assert json.loads(audit)["repeatable_counts"] == {"bank_account": 1, "payroll_finance": 1,
                                                      "legal_compliance": 4}
    assert _service(conn, storage).result(ACTOR, tenant_id=1, batch_id=batch["batch_id"])["created_records"] == result["created_records"]
    conn.close()


def test_phase8_restricted_permission_bank_policy_and_primary_are_blockers(phase8_app):
    app, path, storage = phase8_app
    duplicate, _, payload, filename = _upload(app, duplicate_primary=True)
    assert duplicate["status"] == "INVALID"
    coded, _, _, _ = _upload(app, bank_code="BCA")
    assert coded["status"] == "INVALID"
    conn = _connect(path)
    validator = EmployeeImportValidationService(conn, storage_root=storage,
        manifest_secret=employee_import_manifest_secret(SECRET_TEXT))
    unauthorized = {"id": 881, "role": "site_admin", "tenant_id": 1,
                    "permissions": {"manage_employees_add": True}}
    denied = validator.upload_and_validate(unauthorized, tenant_id=1, filename=filename,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", payload=payload)
    assert denied["status"] == "INVALID" and denied["preview"]
    codes = {row[0] for row in conn.execute("SELECT code FROM employee_import_issues WHERE batch_id=?",
                                             (denied["batch_id"],)).fetchall()}
    assert "RESTRICTED_PERMISSION_REQUIRED" in codes
    assert conn.execute("SELECT COUNT(*) FROM employee_import_created_records WHERE batch_id=?",
                        (denied["batch_id"],)).fetchone()[0] == 0
    conn.close()


def test_phase8_excel_text_prefix_on_account_number_is_normalized(phase8_app):
    app, path, storage = phase8_app
    batch, number, _, _ = _upload(app, account_number="'001234567890")

    assert batch["status"] == "READY"
    conn = _connect(path)
    result = _service(conn, storage).commit(
        ACTOR,
        tenant_id=1,
        batch_id=batch["batch_id"],
        idempotency_key="phase8-excel-text-prefix",
        confirmed=True,
        warnings_acknowledged=True,
    )
    assert result["created_count"] == 1
    assert result["created_records"][0]["employee_number"] == number
    conn.close()


def test_phase8_last_restricted_failure_rolls_back_everything(phase8_app):
    app, path, storage = phase8_app; batch, _, _, _ = _upload(app)
    conn = _connect(path)
    tables = ("employees", "employee_bank_accounts", "employee_payroll_finance_profiles",
              "employee_compliance_records", "employee_documents", "payroll",
              "employee_import_created_records", "audit_logs")
    before = {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables}
    def fail(stage, _identifier):
        if stage == "legal_compliance:3": raise RuntimeError("phase8 last restricted failure")
    with pytest.raises(RuntimeError, match="last restricted"):
        _service(conn, storage, fail).commit(ACTOR, tenant_id=1, batch_id=batch["batch_id"],
            idempotency_key="phase8-rollback-last", confirmed=True, warnings_acknowledged=True)
    assert {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables} == before
    conn.close()


def test_phase8_v1_contract_remains_available_for_existing_downloads():
    assert EMPLOYEE_IMPORT_V1_CONTRACT.template_version == "1"
    assert "Bank_Accounts" not in EMPLOYEE_IMPORT_V1_CONTRACT.sheet_names
    assert EMPLOYEE_IMPORT_V2_CONTRACT.template_version == "2"
    assert "Bank_Accounts" in EMPLOYEE_IMPORT_V2_CONTRACT.sheet_names
