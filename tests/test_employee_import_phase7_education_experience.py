from __future__ import annotations

from datetime import datetime
from io import BytesIO
import json
import sqlite3

from openpyxl import load_workbook
import pytest

import app as presensi
from services.employee import EmployeeImportCommitService, employee_import_manifest_secret


SECRET_TEXT = "phase7-application-secret"
ACTOR = {"id": 770, "email": "phase7@test.local", "role": "hr_superadmin", "tenant_id": 1,
         "permissions": {"manage_employees_add": True}}


@pytest.fixture()
def phase7_app(tmp_path, monkeypatch):
    path = tmp_path / "phase7.db"; storage = tmp_path / "private"
    monkeypatch.setattr(presensi, "DB_PATH", str(path))
    monkeypatch.setenv("FLASK_SECRET", SECRET_TEXT)
    presensi._init_db()
    conn = sqlite3.connect(path)
    conn.execute("INSERT OR IGNORE INTO tenants(id,name,slug,organization_type,status,created_at) VALUES(1,'P7','p7','company','active',CURRENT_TIMESTAMP)")
    conn.execute("INSERT OR REPLACE INTO tenant_settings(tenant_id,timezone,locale,attendance_policy_json,payroll_policy_json,api_policy_json,module_preferences_json,company_profile_required,company_profile_completed,company_profile_completed_at,created_at,updated_at) VALUES(1,'Asia/Jakarta','id-ID','{}','{}','{}','{}',0,1,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO users(id,email,name,role,password_hash,is_active,tier,tenant_id,created_at) VALUES(770,'phase7@test.local','Phase 7','hr_superadmin','hash',1,'enterprise',1,CURRENT_TIMESTAMP)")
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
        session["user"] = {"id": 770, "email": "phase7@test.local", "role": "hr_superadmin",
                           "name": "Phase 7", "tier": "enterprise", "tenant_id": 1}
        session["csrf_token"] = "phase7-csrf"


def _append(worksheet, **values):
    headers = [cell.value for cell in worksheet[1]]
    worksheet.append([values.get(header) for header in headers])


def _upload(app, *, invalid=None, duplicate=None):
    with app.test_client() as client:
        _login(client)
        template = client.get("/dashboard/admin/employees/import/template.xlsx")
        filename = template.headers["Content-Disposition"].split('filename="', 1)[1].rstrip('"')
        workbook = load_workbook(BytesIO(template.data)); number = "P7-001"
        _append(
            workbook["Employees"], employee_number=number, full_name="Phase Seven",
            email="phase7.employee@example.test", phone="081277700001", gender="male",
            marital_status="single", nationality="Indonesia", employment_type="permanent",
            example_only=False,
        )
        workbook["Addresses"].append(
            [number, "registered", "Jl Phase 7", "DKI", "Jakarta", None, None, "10110", True, False, False])
        education = [number, "bachelor", "Universitas Satu", "Informatika", 2014, 2018, 3.7,
                     "EDU-1", None, 2, False]
        experience = [number, "Company Satu", "Engineer", "Technology", datetime(2019, 1, 1),
                      datetime(2020, 1, 1), True, None, None, None, 2, False]
        certification = [number, "Cloud One", "Issuer", "CERT-1", datetime(2024, 1, 1),
                         datetime(2027, 1, 1), None, 2, False]
        if invalid == "education": education[4], education[5] = 2020, 2018
        if invalid == "gpa": education[6] = 4.5
        if invalid == "experience": experience[4], experience[5], experience[6] = datetime(2022, 1, 1), datetime(2021, 1, 1), False
        if invalid == "certification": certification[4], certification[5] = datetime(2027, 1, 1), datetime(2026, 1, 1)
        for sheet, row in (("Educations", education), ("Work_Experiences", experience),
                           ("Certifications", certification)):
            workbook[sheet].append(row)
            second = list(row); second[-2] = 1
            if duplicate == sheet:
                workbook[sheet].append(second)
            elif invalid is None:
                second[2] = f"{second[2]} Dua"
                workbook[sheet].append(second)
        output = BytesIO(); workbook.save(output); workbook.close()
        response = client.post("/dashboard/admin/employees/import/batches", data={
            "csrf_token": "phase7-csrf", "file": (BytesIO(output.getvalue()), filename)})
        assert response.status_code == 201
        return response.get_json(), number


def _connect(path):
    conn = sqlite3.connect(path, timeout=30); conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _service(conn, storage, failure_hook=None):
    return EmployeeImportCommitService(conn, storage_root=storage,
        manifest_secret=employee_import_manifest_secret(SECRET_TEXT), failure_hook=failure_hook)


def test_phase7_commits_canonical_rows_without_documents_and_restores_ordered_counts(phase7_app):
    app, path, storage = phase7_app; batch, number = _upload(app)
    assert batch["status"] == "READY"
    conn = _connect(path)
    docs_before = conn.execute("SELECT COUNT(*) FROM employee_documents").fetchone()[0]
    result = _service(conn, storage).commit(ACTOR, tenant_id=1, batch_id=batch["batch_id"],
        idempotency_key="phase7-happy-commit", confirmed=True, warnings_acknowledged=True)
    record = result["created_records"][0]
    assert (record["education_count"], record["work_experience_count"],
            record["certification_count"]) == (2, 2, 2)
    employee_id = conn.execute("SELECT id FROM employees WHERE employee_number=?", (number,)).fetchone()[0]
    for table in ("employee_educations", "employee_work_experiences", "employee_certifications"):
        rows = conn.execute(f"SELECT sort_order,document_id FROM {table} WHERE employee_id=? ORDER BY sort_order,id",
                            (employee_id,)).fetchall()
        assert [row["sort_order"] for row in rows] == [1, 2]
        assert {row["document_id"] for row in rows} == {None}
    current = conn.execute("SELECT is_current,end_date FROM employee_work_experiences WHERE employee_id=? AND is_current=1",
                           (employee_id,)).fetchone()
    assert dict(current) == {"is_current": 1, "end_date": None}
    assert conn.execute("SELECT COUNT(*) FROM employee_documents").fetchone()[0] == docs_before
    audit = conn.execute("SELECT details_json FROM audit_logs WHERE action='EMPLOYEE_IMPORT_BATCH_COMMIT' ORDER BY id DESC LIMIT 1").fetchone()
    details = json.loads(audit[0])
    assert details["repeatable_counts"] == {"education": 2, "work_experience": 2,
                                            "certification": 2}
    assert set(details["service_actions"]) >= {"employee_education_create",
                                                "employee_work_experience_create",
                                                "employee_certification_create"}
    restored = _service(conn, storage).result(ACTOR, tenant_id=1, batch_id=batch["batch_id"])
    assert restored["created_records"] == result["created_records"]
    conn.close()


@pytest.mark.parametrize(("invalid", "duplicate", "code"), [
    ("education", None, "CHILD_FIELD_INVALID"), ("gpa", None, "CHILD_FIELD_INVALID"),
    ("experience", None, "CHILD_FIELD_INVALID"), ("certification", None, "CHILD_FIELD_INVALID"),
    (None, "Educations", "EDUCATION_DUPLICATE"),
    (None, "Work_Experiences", "WORK_EXPERIENCE_DUPLICATE"),
    (None, "Certifications", "CERTIFICATION_DUPLICATE"),
])
def test_phase7_validation_rejects_invalid_and_duplicate_rows(phase7_app, invalid, duplicate, code):
    app, path, _ = phase7_app; batch, _ = _upload(app, invalid=invalid, duplicate=duplicate)
    assert batch["status"] == "INVALID"
    conn = _connect(path)
    codes = {row[0] for row in conn.execute("SELECT code FROM employee_import_issues WHERE batch_id=?",
                                             (batch["batch_id"],)).fetchall()}
    assert code in codes
    assert conn.execute("SELECT COUNT(*) FROM employee_import_created_records WHERE batch_id=?",
                        (batch["batch_id"],)).fetchone()[0] == 0
    conn.close()


def test_phase7_last_certification_failure_rolls_back_whole_batch(phase7_app):
    app, path, storage = phase7_app; batch, _ = _upload(app)
    conn = _connect(path)
    tables = ("employees", "employee_educations", "employee_work_experiences",
              "employee_certifications", "employee_documents", "employee_import_created_records", "audit_logs")
    before = {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables}
    def fail(stage, _identifier):
        if stage == "certification:1":
            raise RuntimeError("phase7 last child failure")
    with pytest.raises(RuntimeError, match="last child"):
        _service(conn, storage, fail).commit(ACTOR, tenant_id=1, batch_id=batch["batch_id"],
            idempotency_key="phase7-rollback-last", confirmed=True, warnings_acknowledged=True)
    assert {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables} == before
    assert conn.execute("SELECT commit_status FROM employee_import_batches WHERE batch_id=?",
                        (batch["batch_id"],)).fetchone()[0] == "FAILED_RETRYABLE"
    conn.close()
