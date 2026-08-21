from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from io import BytesIO
import sqlite3
import threading
from itertools import count
import time
import tracemalloc

from openpyxl import load_workbook
import pytest

import app as presensi
from services.employee import EmployeeImportCommitService, employee_import_manifest_secret
from services.employee.errors import EmployeeServiceError


APPLICATION_SECRET = "phase5-application-secret"
ACTOR = {"id": 550, "email": "phase5@test.local", "role": "hr_superadmin", "tenant_id": 1,
         "permissions": {"manage_employees_add": True}}
SIDE_EFFECT_TABLES = ("users", "assignments", "pending_employee_assignments", "attendance",
                      "attendance_events", "manual_attendance_requests", "payroll",
                      "payroll_employee_profiles", "employee_payroll_finance_profiles", "notifications")
_BATCH_SEQUENCE = count(1)


@pytest.fixture()
def phase5_app(tmp_path, monkeypatch):
    db_path = tmp_path / "phase5.db"
    storage = tmp_path / "private"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", APPLICATION_SECRET)
    presensi._init_db()
    conn = sqlite3.connect(db_path); conn.row_factory = sqlite3.Row
    conn.execute("INSERT OR IGNORE INTO tenants(id,name,slug,organization_type,status,created_at) VALUES(1,'P5','p5','company','active',CURRENT_TIMESTAMP)")
    conn.execute("INSERT OR REPLACE INTO tenant_settings(tenant_id,timezone,locale,attendance_policy_json,payroll_policy_json,api_policy_json,module_preferences_json,company_profile_required,company_profile_completed,company_profile_completed_at,created_at,updated_at) VALUES(1,'Asia/Jakarta','id-ID','{}','{}','{}','{}',0,1,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO users(id,email,name,role,password_hash,is_active,tier,tenant_id,created_at) VALUES(550,'phase5@test.local','Phase 5','hr_superadmin','hash',1,'enterprise',1,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO users(id,email,name,role,password_hash,is_active,tier,tenant_id,created_at) VALUES(551,'other@test.local','Other','hr_superadmin','hash',1,'enterprise',1,CURRENT_TIMESTAMP)")
    conn.commit(); conn.close()
    app = presensi.create_app()
    app.config.update(
        TESTING=True,
        EMPLOYEE_IMPORT_STORAGE_ROOT=str(storage),
        EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED=True,
    )
    presensi._set_owner_console_independent_features(
        {presensi.EMPLOYEE_IMPORT_FEATURE_FLAG: True}, 1
    )
    return app, db_path, storage


def _login(client, user_id=550):
    with client.session_transaction() as session:
        session["user"] = {"id": user_id, "email": "phase5@test.local", "role": "hr_superadmin",
                           "name": "Phase 5", "tier": "enterprise", "tenant_id": 1}
        session["csrf_token"] = "phase5-csrf"


def _ready_batch(app, count=2, *, child_sheet=None):
    sequence = next(_BATCH_SEQUENCE)
    with app.test_client() as client:
        _login(client)
        template = client.get("/dashboard/admin/employees/import/template.xlsx")
        filename = template.headers["Content-Disposition"].split('filename="', 1)[1].rstrip('"')
        workbook = load_workbook(BytesIO(template.data))
        for index in range(count):
            number = f"P5-{sequence:04d}-{index:04d}"
            workbook["Employees"].append(
                [number, f"Phase Five {index}", f"p5-{number}@example.test",
                 f"0812{sequence:04d}{index:04d}",
                 "male", "single", None, None, None, None, "Indonesia", None, None, "permanent",
                 None, None, None, None, None, None, None, None, None, None, None, None, False])
            workbook["Addresses"].append(
                [number, "registered", f"Jl. Phase 5 No {index}", "DKI", "Jakarta", None, None,
                 "10110", True, False, False])
            if child_sheet == "Skills":
                workbook["Skills"].append([number, "Python", "advanced", None, 0, False])
            if child_sheet == "ExtraAddress":
                workbook["Addresses"].append(
                    [number, "domicile", "Jl. Domicile", "DKI", "Jakarta", None, None,
                     "10110", False, True, False])
        output = BytesIO(); workbook.save(output); workbook.close()
        response = client.post("/dashboard/admin/employees/import/batches", data={
            "csrf_token": "phase5-csrf", "file": (BytesIO(output.getvalue()), filename)})
        assert response.status_code == 201, response.get_data(as_text=True)
        assert response.get_json()["status"] == "READY"
        return response.get_json()["batch_id"]


def _connect(path):
    conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _counts(conn, tables=SIDE_EFFECT_TABLES):
    return {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables}


def _service(conn, storage, failure_hook=None):
    return EmployeeImportCommitService(
        conn, storage_root=storage, manifest_secret=employee_import_manifest_secret(APPLICATION_SECRET),
        failure_hook=failure_hook)


def test_phase5_http_commit_is_atomic_draft_reload_safe_and_side_effect_free(phase5_app):
    app, db_path, _ = phase5_app
    batch_id = _ready_batch(app, 2)
    conn = _connect(db_path); before_side_effects = _counts(conn); before_employees = conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]; conn.close()
    with app.test_client() as client:
        _login(client)
        denied = client.post(f"/dashboard/admin/employees/import/batches/{batch_id}/commit",
                             json={"confirmed": True, "warnings_acknowledged": True})
        assert denied.status_code == 403  # CSRF is mandatory before service validation.
        response = client.post(
            f"/dashboard/admin/employees/import/batches/{batch_id}/commit",
            json={"confirmed": True, "warnings_acknowledged": True},
            headers={"X-CSRF-Token": "phase5-csrf", "Idempotency-Key": "phase5-commit-0001"})
        assert response.status_code == 200, response.get_data(as_text=True)
        result = response.get_json()
        assert result["status"] == "COMMITTED" and result["created_count"] == 2
        restored = client.get(f"/dashboard/admin/employees/import/batches/{batch_id}/result")
        assert restored.status_code == 200
        assert restored.get_json()["created_records"] == result["created_records"]
    conn = _connect(db_path)
    assert conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == before_employees + 2
    rows = conn.execute("""SELECT e.is_active,em.employment_status FROM employees e
        JOIN employee_employments em ON em.employee_id=e.id
        JOIN employee_import_created_records r ON r.employee_id=e.id WHERE r.batch_id=?""", (batch_id,)).fetchall()
    assert [(row["is_active"], row["employment_status"]) for row in rows] == [(0, "draft"), (0, "draft")]
    assert conn.execute("SELECT COUNT(*) FROM employee_import_created_records WHERE batch_id=?", (batch_id,)).fetchone()[0] == 2
    assert conn.execute("SELECT commit_status FROM employee_import_batches WHERE batch_id=?", (batch_id,)).fetchone()[0] == "COMMITTED"
    assert conn.execute("SELECT COUNT(*) FROM audit_logs WHERE action='EMPLOYEE_DRAFT_CREATE' AND entity_id IN (SELECT employee_id FROM employee_import_created_records WHERE batch_id=?)", (batch_id,)).fetchone()[0] == 2
    assert conn.execute("SELECT COUNT(*) FROM audit_logs WHERE action='EMPLOYEE_IMPORT_BATCH_COMMIT' AND details_json LIKE ?", (f'%{batch_id}%',)).fetchone()[0] == 1
    assert _counts(conn) == before_side_effects
    conn.close()


def test_phase5_replay_same_or_new_key_never_duplicates(phase5_app):
    app, db_path, storage = phase5_app
    batch_id = _ready_batch(app, 1)
    conn = _connect(db_path); service = _service(conn, storage)
    first = service.commit(ACTOR, tenant_id=1, batch_id=batch_id, idempotency_key="replay-key-0001",
                           confirmed=True, warnings_acknowledged=True)
    same = service.commit(ACTOR, tenant_id=1, batch_id=batch_id, idempotency_key="replay-key-0001",
                          confirmed=True, warnings_acknowledged=True)
    different = service.commit(ACTOR, tenant_id=1, batch_id=batch_id, idempotency_key="replay-key-0002",
                               confirmed=True, warnings_acknowledged=True)
    assert first["created_records"] == same["created_records"] == different["created_records"]
    assert same["replay"] is True and same["idempotency_key_match"] is True
    assert different["replay"] is True and different["idempotency_key_match"] is False
    assert conn.execute("SELECT COUNT(*) FROM employee_import_created_records WHERE batch_id=?", (batch_id,)).fetchone()[0] == 1
    conn.close()


def test_phase5_concurrent_two_tabs_create_once_and_both_receive_result(phase5_app):
    app, db_path, storage = phase5_app
    batch_id = _ready_batch(app, 2)
    barrier = threading.Barrier(2)
    def run(key):
        conn = _connect(db_path); service = _service(conn, storage)
        barrier.wait()
        try:
            return service.commit(ACTOR, tenant_id=1, batch_id=batch_id, idempotency_key=key,
                                  confirmed=True, warnings_acknowledged=True)
        finally:
            conn.close()
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run, ("two-tabs-key-01", "two-tabs-key-02")))
    assert {result["status"] for result in results} == {"COMMITTED"}
    assert {result["created_count"] for result in results} == {2}
    conn = _connect(db_path)
    assert conn.execute("SELECT COUNT(*) FROM employee_import_created_records WHERE batch_id=?", (batch_id,)).fetchone()[0] == 2
    conn.close()


@pytest.mark.parametrize("failure_stage", [
    "before_employee:0", "before_employee:1", "after_employee:2",
    "employee:address", "batch_audit", "finalize",
])
def test_phase5_failure_injection_rolls_back_every_mutation(phase5_app, failure_stage):
    app, db_path, storage = phase5_app
    batch_id = _ready_batch(app, 3)
    conn = _connect(db_path); before = _counts(conn, ("employees", "employee_personal_profiles",
        "employee_addresses", "employee_employments", "employee_import_created_records", "audit_logs"))
    def fail(stage, _identifier):
        if stage == failure_stage or (failure_stage == "employee:address" and stage == "employee:address"):
            raise RuntimeError("injected phase5 failure")
    with pytest.raises(RuntimeError, match="injected"):
        _service(conn, storage, fail).commit(ACTOR, tenant_id=1, batch_id=batch_id,
            idempotency_key=f"failure-{failure_stage.replace(':', '-')}", confirmed=True,
            warnings_acknowledged=True)
    assert _counts(conn, tuple(before)) == before
    assert conn.execute("SELECT commit_status FROM employee_import_batches WHERE batch_id=?", (batch_id,)).fetchone()[0] == "FAILED_RETRYABLE"
    conn.close()


def test_phase5_supported_skill_repeatable_address_and_cross_actor_boundaries(phase5_app):
    app, db_path, storage = phase5_app
    skill_batch = _ready_batch(app, 1, child_sheet="Skills")
    conn = _connect(db_path)
    skill_result = _service(conn, storage).commit(
        ACTOR, tenant_id=1, batch_id=skill_batch,
        idempotency_key="supported-skill-01", confirmed=True, warnings_acknowledged=True)
    assert skill_result["created_records"][0]["skill_count"] == 1
    extra_address_batch = _ready_batch(app, 1, child_sheet="ExtraAddress")
    address_result = _service(conn, storage).commit(
        ACTOR, tenant_id=1, batch_id=extra_address_batch,
        idempotency_key="extra-address-key-01", confirmed=True, warnings_acknowledged=True)
    employee_id = address_result["created_records"][0]["employee_id"]
    addresses = conn.execute(
        """SELECT address_type,is_primary,is_same_as_registered
           FROM employee_addresses WHERE employee_id=? AND deleted_at IS NULL
           ORDER BY address_type""",
        (employee_id,),
    ).fetchall()
    assert [(row["address_type"], row["is_primary"], row["is_same_as_registered"])
            for row in addresses] == [("domicile", 0, 1), ("registered", 1, 0)]
    cross_actor_batch = _ready_batch(app, 1)
    cross_actor = {**ACTOR, "id": 551}
    with pytest.raises(EmployeeServiceError):
        _service(conn, storage).commit(cross_actor, tenant_id=1, batch_id=cross_actor_batch,
            idempotency_key="cross-actor-key-01", confirmed=True, warnings_acknowledged=True)
    assert conn.execute("SELECT COUNT(*) FROM employee_import_created_records WHERE batch_id=?", (extra_address_batch,)).fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM employee_import_created_records WHERE batch_id=?", (cross_actor_batch,)).fetchone()[0] == 0
    conn.close()


def test_phase5_repeatable_address_failure_rolls_back_employee(phase5_app):
    app, db_path, storage = phase5_app
    batch_id = _ready_batch(app, 1, child_sheet="ExtraAddress")
    conn = _connect(db_path)
    before = _counts(conn, ("employees", "employee_addresses", "employee_import_created_records"))

    def fail(stage, _identifier):
        if stage == "address:1":
            raise RuntimeError("injected repeatable address failure")

    with pytest.raises(RuntimeError, match="repeatable address"):
        _service(conn, storage, fail).commit(
            ACTOR, tenant_id=1, batch_id=batch_id,
            idempotency_key="extra-address-rollback-01",
            confirmed=True, warnings_acknowledged=True)

    assert _counts(conn, tuple(before)) == before
    assert conn.execute(
        "SELECT commit_status FROM employee_import_batches WHERE batch_id=?", (batch_id,)
    ).fetchone()[0] == "FAILED_RETRYABLE"
    conn.close()


def test_phase5_rechecks_duplicate_file_hash_expiry_and_confirmation(phase5_app):
    app, db_path, storage = phase5_app
    batch_id = _ready_batch(app, 1)
    conn = _connect(db_path); service = _service(conn, storage)
    with pytest.raises(EmployeeServiceError):
        service.commit(ACTOR, tenant_id=1, batch_id=batch_id, idempotency_key="short",
                       confirmed=True, warnings_acknowledged=True)
    with pytest.raises(EmployeeServiceError):
        service.commit(ACTOR, tenant_id=1, batch_id=batch_id, idempotency_key="confirmation-key-01",
                       confirmed=False, warnings_acknowledged=True)
    with pytest.raises(EmployeeServiceError):
        service.commit(ACTOR, tenant_id=1, batch_id=batch_id, idempotency_key="warnings-key-0001",
                       confirmed=True, warnings_acknowledged=False)
    number = conn.execute("SELECT json_extract(preview_json,'$[0].employee_number') FROM employee_import_batches WHERE batch_id=?", (batch_id,)).fetchone()[0]
    conn.execute("""INSERT INTO employees(nik,name,email,no_hp,address,gender,status_nikah,is_active,
        tenant_id,employee_number,full_name,created_at,updated_at)
        VALUES(?,?,?,?,?,'male','single',0,1,?,?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)""",
        (number, "Stale Duplicate", "stale@example.test", "089999999999", "Jl Stale", number, "Stale Duplicate")); conn.commit()
    employee_count = conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
    with pytest.raises(EmployeeServiceError):
        service.commit(ACTOR, tenant_id=1, batch_id=batch_id, idempotency_key="stale-duplicate-01",
                       confirmed=True, warnings_acknowledged=True)
    assert conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == employee_count
    assert conn.execute("SELECT commit_status FROM employee_import_batches WHERE batch_id=?", (batch_id,)).fetchone()[0] == "FAILED_FINAL"

    tampered_batch = _ready_batch(app, 1)
    row = conn.execute("SELECT storage_key FROM employee_import_batches WHERE batch_id=?", (tampered_batch,)).fetchone()
    (storage / row["storage_key"]).write_bytes(b"tampered")
    with pytest.raises(EmployeeServiceError):
        service.commit(ACTOR, tenant_id=1, batch_id=tampered_batch, idempotency_key="tampered-file-key",
                       confirmed=True, warnings_acknowledged=True)
    expired_batch = _ready_batch(app, 1)
    conn.execute("UPDATE employee_import_batches SET expires_at='2020-01-01T00:00:00Z' WHERE batch_id=?", (expired_batch,)); conn.commit()
    with pytest.raises(EmployeeServiceError):
        service.commit(ACTOR, tenant_id=1, batch_id=expired_batch, idempotency_key="expired-batch-key",
                       confirmed=True, warnings_acknowledged=True)
    conn.close()


def test_phase5_maximum_500_employee_commit_stays_within_budget(phase5_app):
    app, db_path, storage = phase5_app
    batch_id = _ready_batch(app, 500)
    conn = _connect(db_path); service = _service(conn, storage)
    tracemalloc.start(); started = time.perf_counter()
    result = service.commit(ACTOR, tenant_id=1, batch_id=batch_id,
                            idempotency_key="maximum-500-commit", confirmed=True,
                            warnings_acknowledged=True)
    elapsed = time.perf_counter() - started
    _, peak = tracemalloc.get_traced_memory(); tracemalloc.stop()
    assert result["created_count"] == 500
    assert elapsed < 30
    assert peak < 80 * 1024 * 1024
    assert conn.execute("SELECT COUNT(*) FROM employee_import_created_records WHERE batch_id=?", (batch_id,)).fetchone()[0] == 500
    conn.close()
