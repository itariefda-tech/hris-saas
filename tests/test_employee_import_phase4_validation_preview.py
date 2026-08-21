from __future__ import annotations

from datetime import datetime, timedelta, timezone
from io import BytesIO
import sqlite3
import time
import tracemalloc

from openpyxl import load_workbook
import pytest

import app as presensi

from services.employee import (
    EmployeeImportTemplateGenerator,
    EmployeeImportValidationService,
    EmployeeServiceNotFound,
    employee_import_manifest_secret,
)
from services.employee.import_parser import XLSX_CONTENT_TYPE


NOW = datetime(2026, 8, 14, 5, 0, tzinfo=timezone.utc)
TENANT = 41
SECRET = employee_import_manifest_secret("phase4-test-secret")
ACTOR = {"id": 9, "role": "hr_superadmin", "tenant_id": TENANT,
         "permissions": {"manage_employees_add": True, "employee.sensitive.view": True}}


@pytest.fixture()
def phase4(tmp_path):
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        PRAGMA foreign_keys=ON;
        CREATE TABLE tenants(id INTEGER PRIMARY KEY, slug TEXT, status TEXT);
        CREATE TABLE positions(id INTEGER PRIMARY KEY,tenant_id INTEGER,position_code TEXT,name TEXT,
          sort_order INTEGER,status TEXT,is_active INTEGER,deleted_at TEXT);
        CREATE TABLE job_levels(id INTEGER PRIMARY KEY,tenant_id INTEGER,level_code TEXT,name TEXT,
          hierarchy_rank INTEGER,status TEXT,is_active INTEGER,deleted_at TEXT);
        CREATE TABLE grades(id INTEGER PRIMARY KEY,tenant_id INTEGER,grade_code TEXT,grade_name TEXT,
          grade_rank INTEGER,status TEXT,deleted_at TEXT);
        CREATE TABLE employees(id INTEGER PRIMARY KEY,tenant_id INTEGER,employee_number TEXT,full_name TEXT,
          name TEXT,email TEXT,no_hp TEXT,is_active INTEGER,deleted_at TEXT);
        CREATE TABLE employee_personal_profiles(id INTEGER PRIMARY KEY, employee_id INTEGER);
        CREATE TABLE employee_addresses(id INTEGER PRIMARY KEY, employee_id INTEGER);
        CREATE TABLE employee_employments(id INTEGER PRIMARY KEY, employee_id INTEGER);
        INSERT INTO tenants VALUES(41,'phase-4','active');
        """
    )
    generator = EmployeeImportTemplateGenerator(
        conn, manifest_secret=SECRET, clock=lambda: NOW,
        nonce_factory=lambda: "phase4_nonce_0000000001")
    template = generator.generate(ACTOR, tenant_id=TENANT)
    service = EmployeeImportValidationService(conn, storage_root=tmp_path / "private",
                                              manifest_secret=SECRET, clock=lambda: NOW)
    yield conn, service, template
    conn.close()


def _workbook(template, *, duplicate=False, bad_reference=False):
    workbook = load_workbook(BytesIO(template.payload))
    employee = ["EMP-0041", "Nama Import", "import@example.test", "081234567890", "male",
                "single", None, None, None, None, "Indonesia", None, None, "permanent",
                None, None, None, None, None, None, None, None, None, None, None, None, False]
    if bad_reference:
        employee[4] = "not-a-gender"
    workbook["Employees"].append(employee)
    if duplicate:
        workbook["Employees"].append(employee)
    workbook["Addresses"].append(
        ["EMP-0041", "registered", "Jl. Aman 1", "DKI", "Jakarta", None, None,
         "10110", True, False, False])
    output = BytesIO()
    workbook.save(output)
    workbook.close()
    return output.getvalue()


def _counts(conn):
    return tuple(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                 for table in ("employees", "employee_personal_profiles", "employee_addresses",
                               "employee_employments"))


def test_valid_preview_is_ready_reload_safe_and_never_mutates_employee(phase4):
    conn, service, template = phase4
    before = _counts(conn)
    result = service.upload_and_validate(ACTOR, tenant_id=TENANT, filename=template.filename,
                                         content_type=XLSX_CONTENT_TYPE, payload=_workbook(template))
    reloaded = service.get_batch(ACTOR, tenant_id=TENANT, batch_id=result["batch_id"])
    assert result["status"] == "READY", service.list_issues(
        ACTOR, tenant_id=TENANT, batch_id=result["batch_id"], per_page=100)
    assert reloaded["status"] == "READY"
    assert reloaded["employee_count"] == 1
    assert reloaded["child_count"] == 1
    assert reloaded["preview"][0]["work_email"] == "im***st"
    assert "import@example.test" not in str(reloaded["preview"])
    assert _counts(conn) == before


def test_invalid_preview_persists_stable_safe_issues_and_error_workbook(phase4):
    conn, service, template = phase4
    before = _counts(conn)
    result = service.upload_and_validate(ACTOR, tenant_id=TENANT, filename=template.filename,
                                         content_type=XLSX_CONTENT_TYPE,
                                         payload=_workbook(template, duplicate=True, bad_reference=True))
    issues = service.list_issues(ACTOR, tenant_id=TENANT, batch_id=result["batch_id"], per_page=100)
    assert result["status"] == "INVALID"
    assert {item["code"] for item in issues["items"]} >= {"DUPLICATE_IN_BATCH", "REFERENCE_NOT_FOUND"}
    assert all(item["sheet"] and item["row"] and item["column"] for item in issues["items"])
    report = load_workbook(BytesIO(service.error_workbook(ACTOR, tenant_id=TENANT,
                                                          batch_id=result["batch_id"])), read_only=True)
    assert sum(1 for _ in report["Validation_Issues"].iter_rows()) == issues["total"] + 1
    report.close()
    assert _counts(conn) == before


def test_validation_blocks_duplicate_normalized_identity_before_commit(phase4):
    _conn, service, template = phase4
    workbook = load_workbook(BytesIO(template.payload))
    employee = ["EMP-0041", "Nama Import", "import@example.test", "0812-3456-7890", "male",
                "single", None, None, None, None, "Indonesia", None, None, "permanent",
                None, None, None, None, None, None, None, None, None, None, None, None, False]
    duplicate = list(employee)
    duplicate[0] = "EMP-0042"
    duplicate[2] = "IMPORT@example.test"
    duplicate[3] = "0812 3456 7890"
    workbook["Employees"].append(employee)
    workbook["Employees"].append(duplicate)
    for number in ("EMP-0041", "EMP-0042"):
        workbook["Addresses"].append(
            [number, "registered", "Jl. Aman 1", "DKI", "Jakarta", None, None,
             "10110", True, False, False])
    output = BytesIO()
    workbook.save(output)
    workbook.close()

    result = service.upload_and_validate(
        ACTOR, tenant_id=TENANT, filename=template.filename,
        content_type=XLSX_CONTENT_TYPE, payload=output.getvalue())
    issues = service.list_issues(
        ACTOR, tenant_id=TENANT, batch_id=result["batch_id"], per_page=100)["items"]

    assert result["status"] == "INVALID"
    duplicate_columns = {
        item["column"] for item in issues if item["code"] == "DUPLICATE_IDENTITY_IN_BATCH"
    }
    assert duplicate_columns == {"work_email", "primary_phone"}


def test_batch_and_file_are_actor_tenant_scoped_and_cleanup_is_idempotent(phase4):
    conn, service, template = phase4
    result = service.upload_and_validate(ACTOR, tenant_id=TENANT, filename=template.filename,
                                         content_type=XLSX_CONTENT_TYPE, payload=_workbook(template))
    batch_id = result["batch_id"]
    row = conn.execute("SELECT storage_key FROM employee_import_batches WHERE batch_id=?", (batch_id,)).fetchone()
    staged = service._storage_path(row["storage_key"])
    assert staged.exists() and staged.stat().st_mode & 0o077 == 0
    with pytest.raises(EmployeeServiceNotFound):
        service.get_batch({**ACTOR, "id": 10}, tenant_id=TENANT, batch_id=batch_id)
    conn.execute("UPDATE employee_import_batches SET expires_at=? WHERE batch_id=?",
                 ("2026-08-14T04:00:00Z", batch_id)); conn.commit()
    other_key = "42/other-tenant.xlsx"; other_file = service._storage_path(other_key)
    other_file.parent.mkdir(parents=True, exist_ok=True); other_file.write_bytes(b"other")
    conn.execute("""INSERT INTO employee_import_batches
        (batch_id,tenant_id,actor_user_id,status,original_filename,storage_key,file_sha256,file_size,
         created_at,updated_at,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
        ("other_tenant_batch_0000000001", 42, 99, "READY", "other.xlsx", other_key, "0" * 64,
         5, "2026-08-14T04:00:00Z", "2026-08-14T04:00:00Z", "2026-08-15T04:00:00Z")); conn.commit()
    assert service.cleanup_expired(now=NOW) == 1
    assert service.cleanup_expired(now=NOW) == 0
    assert not staged.exists()
    assert other_file.exists()
    assert conn.execute("SELECT status FROM employee_import_batches WHERE batch_id=?", (batch_id,)).fetchone()[0] == "EXPIRED"


def test_restricted_sheet_without_permission_is_blocking(phase4):
    conn, service, template = phase4
    payload = _workbook(template)
    workbook = load_workbook(BytesIO(payload))
    workbook["Legal_Compliance"].append(["EMP-0041", "ktp", "123456", None, None, None, None, None, False])
    output = BytesIO(); workbook.save(output); workbook.close()
    actor = {**ACTOR, "role": "admin_asistent", "permissions": {"manage_employees_add": True}}
    result = service.upload_and_validate(actor, tenant_id=TENANT, filename=template.filename,
                                         content_type=XLSX_CONTENT_TYPE, payload=output.getvalue())
    issues = service.list_issues(actor, tenant_id=TENANT, batch_id=result["batch_id"], per_page=100)
    assert result["status"] == "INVALID"
    assert "RESTRICTED_PERMISSION_REQUIRED" in {item["code"] for item in issues["items"]}


@pytest.fixture()
def phase4_route(tmp_path, monkeypatch):
    path = tmp_path / "phase4-route.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(path))
    monkeypatch.setenv("FLASK_SECRET", "phase4-route-secret")
    presensi._init_db()
    conn = sqlite3.connect(path); conn.row_factory = sqlite3.Row
    conn.execute("INSERT OR IGNORE INTO tenants(id,name,slug,organization_type,status,created_at) VALUES(1,'P4','p4','company','active',CURRENT_TIMESTAMP)")
    conn.execute("INSERT OR REPLACE INTO tenant_settings(tenant_id,timezone,locale,attendance_policy_json,payroll_policy_json,api_policy_json,module_preferences_json,company_profile_required,company_profile_completed,company_profile_completed_at,created_at,updated_at) VALUES(1,'Asia/Jakarta','id-ID','{}','{}','{}','{}',0,1,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO users(id,email,name,role,password_hash,is_active,tier,tenant_id,created_at) VALUES(44,'p4@test.local','P4 Admin','hr_superadmin','hash',1,'enterprise',1,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO users(id,email,name,role,password_hash,is_active,tier,tenant_id,created_at) VALUES(45,'p4-other@test.local','P4 Other','hr_superadmin','hash',1,'enterprise',1,CURRENT_TIMESTAMP)")
    conn.commit(); conn.close()
    app = presensi.create_app()
    app.config.update(
        TESTING=True,
        EMPLOYEE_IMPORT_STORAGE_ROOT=str(tmp_path / "route-private"),
        EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED=True,
    )
    presensi._set_owner_console_independent_features(
        {presensi.EMPLOYEE_IMPORT_FEATURE_FLAG: True}, 1
    )
    return app


def _login_route(client):
    with client.session_transaction() as session:
        session["user"] = {"id": 44, "email": "p4@test.local", "role": "hr_superadmin",
                           "name": "P4 Admin", "tier": "enterprise", "tenant_id": 1}
        session["csrf_token"] = "phase4-csrf"


def test_phase4_routes_enforce_csrf_and_restore_same_batch(phase4_route):
    with phase4_route.test_client() as client:
        _login_route(client)
        template_response = client.get("/dashboard/admin/employees/import/template.xlsx")
        filename = template_response.headers["Content-Disposition"].split('filename="', 1)[1].rstrip('"')
        denied = client.post("/dashboard/admin/employees/import/batches", data={
            "file": (BytesIO(template_response.data), filename)})
        assert denied.status_code == 403
        uploaded = client.post("/dashboard/admin/employees/import/batches", data={
            "csrf_token": "phase4-csrf", "file": (BytesIO(template_response.data), filename)})
        assert uploaded.status_code == 201
        batch = uploaded.get_json()
        assert batch["status"] == "READY"
        reloaded = client.get(f"/dashboard/admin/employees/import/batches/{batch['batch_id']}")
        assert reloaded.status_code == 200
        assert reloaded.get_json()["batch_id"] == batch["batch_id"]
        cross_actor = dict()
        with client.session_transaction() as session:
            cross_actor.update(session["user"]); cross_actor["id"] = 45; session["user"] = cross_actor
        assert client.get(f"/dashboard/admin/employees/import/batches/{batch['batch_id']}").status_code == 404


def test_phase4_maximum_500_employee_validation_stays_within_budget(phase4):
    conn, service, template = phase4
    workbook = load_workbook(BytesIO(template.payload))
    for index in range(500):
        number = f"LOAD-{index:04d}"
        workbook["Employees"].append(
            [number, f"Employee {index}", f"employee{index}@example.test", f"0812{index:08d}",
             "male", "single", None, None, None, None, "Indonesia", None, None,
             "permanent", None, None, None, None, None, None, None, None, None, None,
             None, None, False])
        workbook["Addresses"].append(
            [number, "registered", "Jl. Load Test", "DKI", "Jakarta", None, None,
             "10110", True, False, False])
    output = BytesIO(); workbook.save(output); workbook.close()
    tracemalloc.start(); started = time.perf_counter()
    result = service.upload_and_validate(ACTOR, tenant_id=TENANT, filename=template.filename,
                                         content_type=XLSX_CONTENT_TYPE, payload=output.getvalue())
    elapsed = time.perf_counter() - started
    _, peak = tracemalloc.get_traced_memory(); tracemalloc.stop()
    assert result["status"] == "READY"
    assert result["employee_count"] == 500
    assert elapsed < 30
    assert peak < 80 * 1024 * 1024
