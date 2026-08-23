from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO
from itertools import count
import json
import sqlite3

from openpyxl import load_workbook
import pytest

import app as presensi
from services.employee import EmployeeImportCommitService, employee_import_manifest_secret


SECRET_TEXT = "phase6-application-secret"
ACTOR = {"id": 660, "email": "phase6@test.local", "role": "hr_superadmin", "tenant_id": 1,
         "permissions": {"manage_employees_add": True}}
_SEQUENCE = count(1)


@pytest.fixture()
def phase6_app(tmp_path, monkeypatch):
    path = tmp_path / "phase6.db"; storage = tmp_path / "private"
    monkeypatch.setattr(presensi, "DB_PATH", str(path))
    monkeypatch.setenv("FLASK_SECRET", SECRET_TEXT)
    presensi._init_db()
    conn = sqlite3.connect(path); conn.row_factory = sqlite3.Row
    conn.execute("INSERT OR IGNORE INTO tenants(id,name,slug,organization_type,status,created_at) VALUES(1,'P6','p6','company','active',CURRENT_TIMESTAMP)")
    conn.execute("INSERT OR IGNORE INTO tenants(id,name,slug,organization_type,status,created_at) VALUES(2,'Other','other','company','active',CURRENT_TIMESTAMP)")
    conn.execute("INSERT OR REPLACE INTO tenant_settings(tenant_id,timezone,locale,attendance_policy_json,payroll_policy_json,api_policy_json,module_preferences_json,company_profile_required,company_profile_completed,company_profile_completed_at,created_at,updated_at) VALUES(1,'Asia/Jakarta','id-ID','{}','{}','{}','{}',0,1,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO users(id,email,name,role,password_hash,is_active,tier,tenant_id,created_at) VALUES(660,'phase6@test.local','Phase 6','hr_superadmin','hash',1,'enterprise',1,CURRENT_TIMESTAMP)")
    for employee_id, tenant_id, number, email in ((800, 1, "EXISTING-SUP", "sup@example.test"),
                                                   (801, 2, "CROSS-TENANT", "cross@example.test")):
        conn.execute("""INSERT INTO employees(id,nik,name,email,no_hp,address,gender,status_nikah,is_active,
            tenant_id,employee_number,full_name,created_at,updated_at)
            VALUES(?,?,?,?,?,'Jl Existing','male','single',1,?,?,?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)""",
            (employee_id, number, number, email, f"08129999{employee_id}", tenant_id, number, number))
        conn.execute("""INSERT INTO employee_employments(employee_id,tenant_id,employee_number,
            employment_status,work_email,created_at,updated_at)
            VALUES(?,?,?,'active',?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)""",
            (employee_id, tenant_id, number, email))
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
        session["user"] = {"id": 660, "email": "phase6@test.local", "role": "hr_superadmin",
                           "name": "Phase 6", "tier": "enterprise", "tenant_id": 1}
        session["csrf_token"] = "phase6-csrf"


def _append(worksheet, **values):
    headers = [cell.value for cell in worksheet[1]]
    worksheet.append([values.get(header) for header in headers])


def _upload(app, *, cycle=False, cross_tenant=False, duplicate_primary=False,
            duplicate_family=False, duplicate_contract=False, contract_count=2):
    sequence = next(_SEQUENCE); first = f"P6-{sequence:03d}-A"; second = f"P6-{sequence:03d}-B"
    with app.test_client() as client:
        _login(client)
        template = client.get("/dashboard/admin/employees/import/template.xlsx")
        filename = template.headers["Content-Disposition"].split('filename="', 1)[1].rstrip('"')
        workbook = load_workbook(BytesIO(template.data))
        first_supervisor = second if cycle else "CROSS-TENANT" if cross_tenant else "EXISTING-SUP"
        first_manager = second if not cross_tenant else None
        second_supervisor = first if cycle else "EXISTING-SUP"
        for index, (number, supervisor, manager) in enumerate(
            ((first, first_supervisor, first_manager), (second, second_supervisor, None))):
            _append(
                workbook["Employees"], employee_number=number, full_name=f"Phase Six {index}",
                email=f"{number.lower()}@example.test", phone=f"08126666{sequence:03d}{index}",
                gender="male", marital_status="single", nationality="Indonesia",
                employment_type="permanent", supervisor_employee_number=supervisor,
                manager_employee_number=manager, example_only=False,
            )
            workbook["Addresses"].append(
                [number, "registered", "Jl Phase 6", "DKI", "Jakarta", None, None,
                 "10110", True, False, False])
            workbook["Family_Members"].append(
                [number, "spouse", f"Family {index}", "female", None, None, None, None,
                 True, 0, None, False])
            if duplicate_family and index == 0:
                workbook["Family_Members"].append(
                    [number, "spouse", f"Family {index}", "female", None, None, None, None,
                     True, 1, None, False])
            workbook["Emergency_Contacts"].append(
                [number, f"Emergency {index}", "spouse", f"08127777{sequence:03d}{index}",
                 None, None, 1, True, False])
            if duplicate_primary and index == 0:
                workbook["Emergency_Contacts"].append(
                    [number, "Emergency Duplicate", "sibling", "081288888888", None, None,
                     2, True, False])
            for contract_index in range(contract_count):
                workbook["Contracts"].append(
                    [number, f"CTR-{sequence}-{index}-{contract_index}", "permanent",
                     datetime(2026, 8, 15), None, None, False])
            if duplicate_contract and index == 0:
                workbook["Contracts"].append(
                    [number, f"CTR-{sequence}-{index}-0", "permanent",
                     datetime(2026, 8, 15), None, None, False])
        output = BytesIO(); workbook.save(output); workbook.close()
        response = client.post("/dashboard/admin/employees/import/batches", data={
            "csrf_token": "phase6-csrf", "file": (BytesIO(output.getvalue()), filename)})
        assert response.status_code == 201
        return response.get_json(), first, second


def _connect(path):
    conn = sqlite3.connect(path, timeout=30); conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _service(conn, storage, failure_hook=None):
    return EmployeeImportCommitService(conn, storage_root=storage,
        manifest_secret=employee_import_manifest_secret(SECRET_TEXT), failure_hook=failure_hook)


def test_phase6_commits_repeatable_children_and_resolves_existing_and_batch_hierarchy(phase6_app):
    app, path, storage = phase6_app
    batch, first, second = _upload(app)
    assert batch["status"] == "READY"
    conn = _connect(path)
    pkwt_table_before = conn.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='pkwt_audit_trails'").fetchone()[0]
    result = _service(conn, storage).commit(ACTOR, tenant_id=1, batch_id=batch["batch_id"],
        idempotency_key="phase6-happy-commit", confirmed=True, warnings_acknowledged=True)
    assert result["created_count"] == 2
    assert {(item["family_count"], item["emergency_count"], item["contract_count"])
            for item in result["created_records"]} == {(1, 1, 2)}
    employees = {row["employee_number"]: dict(row) for row in conn.execute(
        """SELECT e.employee_number,e.id,em.supervisor_employee_id,em.manager_employee_id
           FROM employees e JOIN employee_employments em ON em.employee_id=e.id
           WHERE e.employee_number IN (?,?)""", (first, second)).fetchall()}
    assert employees[first]["supervisor_employee_id"] == 800
    assert employees[first]["manager_employee_id"] == employees[second]["id"]
    assert employees[second]["supervisor_employee_id"] == 800
    assert conn.execute("SELECT COUNT(*) FROM employee_family_members WHERE employee_id IN (?,?)",
                        (employees[first]["id"], employees[second]["id"])).fetchone()[0] == 2
    assert conn.execute("SELECT COUNT(*) FROM employee_emergency_contacts WHERE is_primary=1 AND employee_id IN (?,?)",
                        (employees[first]["id"], employees[second]["id"])).fetchone()[0] == 2
    contracts = conn.execute("SELECT contract_status,is_active FROM employee_contracts WHERE employee_id IN (?,?)",
                             (employees[first]["id"], employees[second]["id"])).fetchall()
    assert len(contracts) == 4 and {(row["contract_status"], row["is_active"]) for row in contracts} == {("draft", 0)}
    assert conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='pkwt_audit_trails'").fetchone()[0] == pkwt_table_before
    audit = conn.execute("SELECT details_json FROM audit_logs WHERE action='EMPLOYEE_IMPORT_BATCH_COMMIT' ORDER BY id DESC LIMIT 1").fetchone()
    details = json.loads(audit["details_json"])
    assert details["repeatable_counts"] == {"family": 2, "emergency": 2, "contract": 4}
    assert set(details["service_actions"]) >= {
        "employee_family_member_create", "employee_emergency_contact_upsert",
        "employee_contract_create", "employee_employment_update",
    }
    restored = _service(conn, storage).result(ACTOR, tenant_id=1, batch_id=batch["batch_id"])
    assert restored["created_records"] == result["created_records"]
    conn.close()


def test_review_buffer_bulk_approval_orders_intra_batch_hierarchy_dependencies(phase6_app):
    app, path, _storage = phase6_app
    app.config["EMPLOYEE_IMPORT_REVIEW_BUFFER_ENABLED"] = True
    batch, first, second = _upload(app)
    assert batch["status"] == "READY"
    conn = _connect(path)
    candidates = conn.execute(
        """SELECT candidate_id,employee_number FROM employee_import_candidates
             WHERE batch_id=? ORDER BY source_row_number""", (batch["batch_id"],),
    ).fetchall()
    assert [row["employee_number"] for row in candidates] == [first, second]
    conn.close()

    with app.test_client() as client:
        _login(client)
        approved = client.post(
            "/dashboard/admin/employees/import/candidates/approve",
            json={
                "batch_id": batch["batch_id"],
                "candidate_ids": [row["candidate_id"] for row in candidates],
            },
            headers={"X-CSRF-Token": "phase6-csrf", "Idempotency-Key": "phase6-buffer-hierarchy-01"},
        )
        assert approved.status_code == 200, approved.get_data(as_text=True)
        assert (approved.get_json()["imported_count"], approved.get_json()["failed_count"]) == (2, 0)

    conn = _connect(path)
    employees = {
        row["employee_number"]: dict(row) for row in conn.execute(
            """SELECT e.employee_number,e.id,em.supervisor_employee_id,em.manager_employee_id
                 FROM employees e JOIN employee_employments em ON em.employee_id=e.id
                WHERE e.employee_number IN (?,?)""", (first, second),
        ).fetchall()
    }
    assert employees[first]["supervisor_employee_id"] == 800
    assert employees[first]["manager_employee_id"] == employees[second]["id"]
    assert employees[second]["supervisor_employee_id"] == 800
    conn.close()


@pytest.mark.parametrize(("mode", "expected_code"), [
    ("cycle", "HIERARCHY_CYCLE"),
    ("cross", "REFERENCE_NOT_FOUND"),
    ("primary", "EMERGENCY_PRIMARY_DUPLICATE"),
    ("family", "FAMILY_DUPLICATE"),
    ("contract", "CONTRACT_DUPLICATE"),
])
def test_phase6_validation_blocks_cycle_cross_tenant_and_duplicate_primary(phase6_app, mode, expected_code):
    app, path, _ = phase6_app
    batch, _, _ = _upload(app, cycle=mode == "cycle", cross_tenant=mode == "cross",
                          duplicate_primary=mode == "primary", duplicate_family=mode == "family",
                          duplicate_contract=mode == "contract")
    assert batch["status"] == "INVALID"
    conn = _connect(path)
    codes = {row[0] for row in conn.execute(
        "SELECT code FROM employee_import_issues WHERE batch_id=?", (batch["batch_id"],)).fetchall()}
    assert expected_code in codes
    assert conn.execute("SELECT COUNT(*) FROM employee_import_created_records WHERE batch_id=?",
                        (batch["batch_id"],)).fetchone()[0] == 0
    conn.close()


def test_phase6_last_repeatable_failure_rolls_back_root_children_hierarchy_and_audit(phase6_app):
    app, path, storage = phase6_app
    batch, _, _ = _upload(app, contract_count=2)
    conn = _connect(path)
    tables = ("employees", "employee_family_members", "employee_emergency_contacts",
              "employee_contracts", "employee_import_created_records", "audit_logs")
    before = {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables}
    def fail(stage, _identifier):
        if stage == "contract:3":
            raise RuntimeError("phase6 last child failure")
    with pytest.raises(RuntimeError, match="last child"):
        _service(conn, storage, fail).commit(ACTOR, tenant_id=1, batch_id=batch["batch_id"],
            idempotency_key="phase6-rollback-last", confirmed=True, warnings_acknowledged=True)
    assert {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables} == before
    assert conn.execute("SELECT commit_status FROM employee_import_batches WHERE batch_id=?",
                        (batch["batch_id"],)).fetchone()[0] == "FAILED_RETRYABLE"
    conn.close()
