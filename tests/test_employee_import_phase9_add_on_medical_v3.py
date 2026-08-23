from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO
import json
import sqlite3

from openpyxl import load_workbook
import pytest

import app as presensi
from services.employee import (
    AdditionalInfoService,
    EMPLOYEE_IMPORT_V2_CONTRACT,
    EMPLOYEE_IMPORT_V3_CONTRACT,
    EmployeeImportCommitService,
    EmployeeImportTemplateGenerator,
    EmployeeImportValidationService,
    EmployeeServiceError,
    EmployeeServiceForbidden,
    employee_import_manifest_secret,
)


SECRET_TEXT = "phase9-application-secret"
ACTOR = {
    "id": 990,
    "email": "phase9@test.local",
    "role": "hr_superadmin",
    "tenant_id": 1,
    "permissions": {"manage_employees_add": True},
}
MEDICAL_VALUES = (
    "Raw allergy phase9",
    "Raw medical condition phase9",
    "Raw medication phase9",
    "Raw work restriction phase9",
)


@pytest.fixture()
def phase9_app(tmp_path, monkeypatch):
    path = tmp_path / "phase9.db"
    storage = tmp_path / "private"
    monkeypatch.setattr(presensi, "DB_PATH", str(path))
    monkeypatch.setenv("FLASK_SECRET", SECRET_TEXT)
    presensi._init_db()
    conn = sqlite3.connect(path)
    conn.execute(
        "INSERT OR IGNORE INTO tenants(id,name,slug,organization_type,status,created_at) "
        "VALUES(1,'P9','p9','company','active',CURRENT_TIMESTAMP)"
    )
    conn.execute(
        "INSERT OR IGNORE INTO tenants(id,name,slug,organization_type,status,created_at) "
        "VALUES(2,'Other','other','company','active',CURRENT_TIMESTAMP)"
    )
    conn.execute(
        "INSERT OR REPLACE INTO tenant_settings(tenant_id,timezone,locale,attendance_policy_json,"
        "payroll_policy_json,api_policy_json,module_preferences_json,company_profile_required,"
        "company_profile_completed,company_profile_completed_at,created_at,updated_at) "
        "VALUES(1,'Asia/Jakarta','id-ID','{}','{}','{}','{}',0,1,CURRENT_TIMESTAMP,"
        "CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)"
    )
    conn.execute(
        "INSERT INTO users(id,email,name,role,password_hash,is_active,tier,tenant_id,created_at) "
        "VALUES(990,'phase9@test.local','Phase 9','hr_superadmin','hash',1,'enterprise',1,"
        "CURRENT_TIMESTAMP)"
    )
    conn.commit()
    conn.close()
    application = presensi.create_app()
    application.config.update(
        TESTING=True,
        EMPLOYEE_IMPORT_STORAGE_ROOT=str(storage),
        EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED=True,
    )
    presensi._set_owner_console_independent_features(
        {presensi.EMPLOYEE_IMPORT_FEATURE_FLAG: True}, 1
    )
    return application, path, storage


def _login(client):
    with client.session_transaction() as session:
        session["user"] = {
            "id": 990,
            "email": "phase9@test.local",
            "role": "hr_superadmin",
            "name": "Phase 9",
            "tier": "enterprise",
            "tenant_id": 1,
        }
        session["csrf_token"] = "phase9-csrf"


def _append(worksheet, **values):
    headers = [cell.value for cell in worksheet[1]]
    worksheet.append([values.get(header) for header in headers])


def _workbook(application, *, duplicate_add_on=False, invalid_physical=False,
              invalid_medical=False, duplicate_repeatable=False):
    conn = _connect(presensi.DB_PATH)
    try:
        template = EmployeeImportTemplateGenerator(
            conn,
            manifest_secret=employee_import_manifest_secret(SECRET_TEXT),
            contract=EMPLOYEE_IMPORT_V3_CONTRACT,
        ).generate(ACTOR, tenant_id=1)
    finally:
        conn.close()
    filename = template.filename
    workbook = load_workbook(BytesIO(template.payload))
    assert workbook.sheetnames == list(EMPLOYEE_IMPORT_V3_CONTRACT.sheet_names)
    number = "P9-001"
    _append(
        workbook["Employees"], employee_number=number, full_name="Phase Nine",
        work_email="phase9.employee@example.test", primary_phone="081299900001",
        gender="male", marital_status="single", nationality="Indonesia",
        employment_type="permanent", example_only=False,
    )
    _append(
        workbook["Addresses"], employee_number=number, address_type="registered",
        address_line="Jl Phase 9", province="DKI", city="Jakarta", postal_code="10110",
        is_primary=True, is_same_as_registered=False, example_only=False,
    )
    profile = {
        "employee_number": number, "shirt_size": "L", "pants_size": "32",
        "jacket_size": "L", "shoe_size": "42", "helmet_size": "M",
        "height_cm": 999 if invalid_physical else 175, "weight_kg": 72,
        "general_notes": "General note", "hobbies": "Reading", "example_only": False,
    }
    _append(workbook["Additional_Profile"], **profile)
    if duplicate_add_on:
        _append(workbook["Additional_Profile"], **profile)
    medical = {
        "employee_number": number,
        "allergy_notes": MEDICAL_VALUES[0],
        "medical_condition_notes": MEDICAL_VALUES[1],
        "medication_notes": MEDICAL_VALUES[2],
        "work_restriction_notes": MEDICAL_VALUES[3],
        "last_medical_check_date": datetime(2026, 8, 1),
        "medical_clearance_status": "not-valid" if invalid_medical else "fit_with_restriction",
        "example_only": False,
    }
    _append(workbook["Medical_Notes"], **medical)
    _append(workbook["Skills"], employee_number=number, skill_name="Python",
            skill_level="advanced", notes="Internal skill", sort_order=20, example_only=False)
    _append(workbook["Skills"], employee_number=number,
            skill_name="python" if duplicate_repeatable else "SQL", skill_level="advanced",
            notes=None, sort_order=10, example_only=False)
    _append(workbook["Languages"], employee_number=number, language_name="Bahasa Indonesia",
            language_level="native", notes=None, sort_order=20, example_only=False)
    _append(workbook["Languages"], employee_number=number,
            language_name="bahasa indonesia" if duplicate_repeatable else "English",
            language_level="advanced", notes=None, sort_order=10, example_only=False)
    output = BytesIO()
    workbook.save(output)
    workbook.close()
    return output.getvalue(), filename, number


def _upload(application, **kwargs):
    payload, filename, number = _workbook(application, **kwargs)
    with application.test_client() as client:
        _login(client)
        response = client.post(
            "/dashboard/admin/employees/import/batches",
            data={"csrf_token": "phase9-csrf", "file": (BytesIO(payload), filename)},
        )
    assert response.status_code == 201
    return response.get_json(), number, payload, filename


def _connect(path):
    conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _service(conn, storage, failure_hook=None):
    return EmployeeImportCommitService(
        conn,
        storage_root=storage,
        manifest_secret=employee_import_manifest_secret(SECRET_TEXT),
        failure_hook=failure_hook,
    )


def test_phase9_v3_atomic_add_on_medical_commit_reload_redaction_and_cleanup(phase9_app):
    application, path, storage = phase9_app
    batch, number, _, _ = _upload(application)
    assert batch["status"] == "READY" and batch["template_version"] == "3"
    serialized_preview = json.dumps(batch, sort_keys=True)
    assert all(value not in serialized_preview for value in MEDICAL_VALUES)

    conn = _connect(path)
    documents_before = conn.execute("SELECT COUNT(*) FROM employee_documents").fetchone()[0]
    result = _service(conn, storage).commit(
        ACTOR, tenant_id=1, batch_id=batch["batch_id"], idempotency_key="phase9-happy-commit",
        confirmed=True, warnings_acknowledged=True,
    )
    record = result["created_records"][0]
    assert (
        record["additional_profile_count"], record["medical_notes_count"],
        record["skill_count"], record["language_count"],
    ) == (1, 1, 2, 2)
    employee_id = conn.execute(
        "SELECT id FROM employees WHERE employee_number=?", (number,)
    ).fetchone()[0]
    detail = AdditionalInfoService(conn).get_detail(ACTOR, employee_id, reveal_sensitive=True)
    assert detail["profile"]["height_cm"] == 175
    assert detail["medical"]["allergy_notes"] == MEDICAL_VALUES[0]
    assert [row["skill_name"] for row in detail["skills"]] == ["SQL", "Python"]
    assert [row["language_name"] for row in detail["languages"]] == ["English", "Bahasa Indonesia"]
    masked = AdditionalInfoService(conn).get_detail(ACTOR, employee_id)
    assert "allergy_notes" not in masked["medical"] and masked["medical"]["restricted"] is True
    audit_events = []
    AdditionalInfoService(conn, audit_hook=audit_events.append).update_medical(
        ACTOR,
        employee_id,
        {
            "allergy_notes": MEDICAL_VALUES[0],
            "medical_condition_notes": MEDICAL_VALUES[1],
            "medication_notes": MEDICAL_VALUES[2],
            "work_restriction_notes": MEDICAL_VALUES[3],
            "last_medical_check_date": "2026-08-01",
            "medical_clearance_status": "fit_with_restriction",
        },
    )
    serialized_service_audit = json.dumps(audit_events, sort_keys=True)
    assert all(value not in serialized_service_audit for value in MEDICAL_VALUES)
    assert audit_events[-1]["after"]["medical_condition_notes"] == "[REDACTED]"
    assert conn.execute("SELECT COUNT(*) FROM employee_documents").fetchone()[0] == documents_before
    audit = conn.execute(
        "SELECT details_json FROM audit_logs WHERE action='EMPLOYEE_IMPORT_BATCH_COMMIT' "
        "ORDER BY id DESC LIMIT 1"
    ).fetchone()[0]
    assert all(value not in audit for value in MEDICAL_VALUES)
    assert json.loads(audit)["repeatable_counts"] == {
        "additional_profile": 1, "language": 2, "medical_notes": 1, "skill": 2,
    }
    persisted = _service(conn, storage).result(ACTOR, tenant_id=1, batch_id=batch["batch_id"])
    assert persisted["created_records"] == result["created_records"]
    batch_row = conn.execute(
        "SELECT storage_key,file_cleaned_at FROM employee_import_batches WHERE batch_id=?",
        (batch["batch_id"],),
    ).fetchone()
    assert batch_row["file_cleaned_at"] and not (storage / batch_row["storage_key"]).exists()
    conn.close()


def test_phase9_medical_requires_sensitive_permission_and_tenant_scope(phase9_app):
    application, path, storage = phase9_app
    ready, _, payload, filename = _upload(application)
    conn = _connect(path)
    validator = EmployeeImportValidationService(
        conn, storage_root=storage, manifest_secret=employee_import_manifest_secret(SECRET_TEXT)
    )
    unauthorized = {
        "id": 991, "role": "site_admin", "tenant_id": 1,
        "permissions": {"manage_employees_add": True},
    }
    denied = validator.upload_and_validate(
        unauthorized, tenant_id=1, filename=filename,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        payload=payload,
    )
    assert denied["status"] == "INVALID"
    issues = [dict(row) for row in conn.execute(
        "SELECT code,safe_message FROM employee_import_issues WHERE batch_id=?",
        (denied["batch_id"],),
    ).fetchall()]
    assert "RESTRICTED_PERMISSION_REQUIRED" in {row["code"] for row in issues}
    serialized = json.dumps({"batch": denied, "issues": issues}, sort_keys=True)
    assert all(value not in serialized for value in MEDICAL_VALUES)
    with pytest.raises(EmployeeServiceError):
        _service(conn, storage).commit(
            {**unauthorized, "id": 990}, tenant_id=1, batch_id=ready["batch_id"],
            idempotency_key="phase9-permission-recheck", confirmed=True,
            warnings_acknowledged=True,
        )
    assert conn.execute(
        "SELECT COUNT(*) FROM employee_import_created_records WHERE batch_id=?",
        (ready["batch_id"],),
    ).fetchone()[0] == 0
    with pytest.raises(EmployeeServiceForbidden):
        validator.upload_and_validate(
            {**unauthorized, "tenant_id": 2}, tenant_id=1, filename=filename,
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            payload=payload,
        )
    staged = conn.execute(
        "SELECT storage_key FROM employee_import_batches WHERE batch_id=?",
        (denied["batch_id"],),
    ).fetchone()[0]
    assert (storage / staged).exists()
    assert validator.cleanup_expired(now=datetime(2030, 1, 1, tzinfo=timezone.utc)) >= 1
    assert not (storage / staged).exists()
    conn.close()


@pytest.mark.parametrize(
    ("options", "expected_code"),
    [
        ({"duplicate_add_on": True}, "ADDITIONAL_PROFILE_DUPLICATE"),
        ({"invalid_physical": True}, "CHILD_FIELD_INVALID"),
        ({"invalid_medical": True}, "CHILD_FIELD_INVALID"),
        ({"duplicate_repeatable": True}, "SKILL_DUPLICATE"),
    ],
)
def test_phase9_validation_blocks_cardinality_range_enum_and_duplicate_rows(
    phase9_app, options, expected_code
):
    application, path, _ = phase9_app
    batch, _, _, _ = _upload(application, **options)
    assert batch["status"] == "INVALID"
    conn = _connect(path)
    codes = {row[0] for row in conn.execute(
        "SELECT code FROM employee_import_issues WHERE batch_id=?", (batch["batch_id"],)
    ).fetchall()}
    assert expected_code in codes
    if options.get("duplicate_repeatable"):
        assert "LANGUAGE_DUPLICATE" in codes
    conn.close()


def test_phase9_unknown_document_column_is_rejected_by_exact_contract(phase9_app):
    application, path, _ = phase9_app
    payload, filename, _ = _workbook(application)
    workbook = load_workbook(BytesIO(payload))
    worksheet = workbook["Skills"]
    worksheet.cell(1, worksheet.max_column + 1, "document_id")
    output = BytesIO(); workbook.save(output); workbook.close()
    with application.test_client() as client:
        _login(client)
        response = client.post(
            "/dashboard/admin/employees/import/batches",
            data={"csrf_token": "phase9-csrf", "file": (BytesIO(output.getvalue()), filename)},
        )
    assert response.status_code == 201
    body = response.get_json()
    assert body["status"] == "INVALID"
    conn = _connect(path)
    codes = {row[0] for row in conn.execute(
        "SELECT code FROM employee_import_issues WHERE batch_id=?", (body["batch_id"],)
    ).fetchall()}
    assert "HEADER_MISMATCH" in codes
    conn.close()


def test_phase9_last_add_on_failure_rolls_back_entire_batch(phase9_app):
    application, path, storage = phase9_app
    batch, _, _, _ = _upload(application)
    conn = _connect(path)
    tables = (
        "employees", "employee_additional_profiles", "employee_medical_notes",
        "employee_skills", "employee_languages", "employee_documents",
        "employee_import_created_records", "audit_logs",
    )
    before = {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables}

    def fail(stage, _identifier):
        if stage == "language:1":
            raise RuntimeError("phase9 last add-on failure")

    with pytest.raises(RuntimeError, match="last add-on"):
        _service(conn, storage, fail).commit(
            ACTOR, tenant_id=1, batch_id=batch["batch_id"],
            idempotency_key="phase9-rollback-last", confirmed=True, warnings_acknowledged=True,
        )
    after = {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables}
    assert after == before
    conn.close()


def test_phase9_v2_contract_remains_supported():
    assert EMPLOYEE_IMPORT_V2_CONTRACT.template_version == "2"
    assert "Medical_Notes" not in EMPLOYEE_IMPORT_V2_CONTRACT.sheet_names
    assert EMPLOYEE_IMPORT_V3_CONTRACT.template_version == "3"
    assert "Medical_Notes" in EMPLOYEE_IMPORT_V3_CONTRACT.sheet_names
