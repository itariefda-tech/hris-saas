from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from io import BytesIO
import json
import sqlite3
import threading
from itertools import count
import time
import tracemalloc

from openpyxl import load_workbook
import pytest

import app as presensi
from services.employee import (
    EMPLOYEE_IMPORT_V1_CONTRACT,
    EmployeeImportCommitService,
    EmployeeImportTemplateGenerator,
    employee_import_manifest_secret,
)
from services.employee.errors import EmployeeServiceError, EmployeeValidationError
from services.employee.import_validation import resolve_import_structure_codes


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
    conn.execute("INSERT OR IGNORE INTO tenants(id,name,slug,organization_type,status,created_at) VALUES(2,'P5 Other','p5-other','company','active',CURRENT_TIMESTAMP)")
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


def _append(worksheet, **values):
    headers = [cell.value for cell in worksheet[1]]
    worksheet.append([values.get(header) for header in headers])


def _ready_batch(app, count=2, *, child_sheet=None, fallback_contacts=False, duplicate_names=False,
                 structure=None):
    sequence = next(_BATCH_SEQUENCE)
    with app.test_client() as client:
        _login(client)
        if fallback_contacts:
            conn = sqlite3.connect(presensi.DB_PATH)
            conn.row_factory = sqlite3.Row
            legacy = EmployeeImportTemplateGenerator(
                conn,
                manifest_secret=employee_import_manifest_secret(APPLICATION_SECRET),
                contract=EMPLOYEE_IMPORT_V1_CONTRACT,
            ).generate(ACTOR, tenant_id=1)
            conn.close()
            filename, payload = legacy.filename, legacy.payload
        else:
            template = client.get("/dashboard/admin/employees/import/template.xlsx")
            filename = template.headers["Content-Disposition"].split('filename="', 1)[1].rstrip('"')
            payload = template.data
        workbook = load_workbook(BytesIO(payload))
        for index in range(count):
            number = f"P5-{sequence:04d}-{index:04d}"
            full_name = "Phase Five Duplicate" if duplicate_names else f"Phase Five {index}"
            join_date = f"202{1 + index}-01-07" if duplicate_names else None
            _append(
                workbook["Employees"], employee_number=number, full_name=full_name,
                email=None if fallback_contacts else f"p5-{number}@example.test",
                phone=None if fallback_contacts else f"0812{sequence:04d}{index:04d}",
                work_email=None if fallback_contacts else f"p5-{number}@example.test",
                primary_phone=None if fallback_contacts else f"0812{sequence:04d}{index:04d}",
                gender="male", marital_status=None if fallback_contacts else "single",
                join_date=join_date, nationality="Indonesia", employment_type="permanent",
                organization_unit_code=(structure or {}).get("organization_unit_code"),
                position_code=(structure or {}).get("position_code"),
                job_level_code=(structure or {}).get("job_level_code"),
                example_only=False,
            )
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


def _seed_v5_structure(conn):
    conn.execute("""INSERT INTO departments(id,tenant_id,unit_code,name,status,is_active,sort_order,created_at)
                    VALUES(9101,1,'UNIT-OPS','Operations','ACTIVE',1,1,CURRENT_TIMESTAMP)""")
    conn.execute("""INSERT INTO job_levels(id,tenant_id,level_code,name,status,is_active,hierarchy_rank,created_at)
                    VALUES(9102,1,'LEVEL-2','Supervisor','ACTIVE',1,2,CURRENT_TIMESTAMP)""")
    conn.execute("""INSERT INTO positions(id,tenant_id,position_code,name,organization_unit_id,department_id,
                    job_level_id,status,is_active,sort_order,created_at)
                    VALUES(9103,1,'POS-SUP','Security Supervisor',9101,9101,9102,'ACTIVE',1,1,CURRENT_TIMESTAMP)""")
    conn.commit()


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


def test_v5_structure_codes_resolve_to_canonical_employment_references(phase5_app):
    app, db_path, _ = phase5_app
    conn = _connect(db_path)
    _seed_v5_structure(conn)
    conn.close()
    batch_id = _ready_batch(app, 1, structure={
        "organization_unit_code": "UNIT-OPS", "position_code": "POS-SUP", "job_level_code": "LEVEL-2",
    })
    with app.test_client() as client:
        _login(client)
        response = client.post(
            f"/dashboard/admin/employees/import/batches/{batch_id}/commit",
            json={"confirmed": True, "warnings_acknowledged": True},
            headers={"X-CSRF-Token": "phase5-csrf", "Idempotency-Key": "phase5-v5-structure-0001"},
        )
    assert response.status_code == 200, response.get_data(as_text=True)
    conn = _connect(db_path)
    row = conn.execute(
        """SELECT department_id,organization_unit_id,position_id,job_level_id,department_name,position_name,job_level_name
           FROM employee_employments em JOIN employee_import_created_records r ON r.employee_id=em.employee_id
           WHERE r.batch_id=?""", (batch_id,)
    ).fetchone()
    assert dict(row) == {
        "department_id": 9101, "organization_unit_id": 9101, "position_id": 9103, "job_level_id": 9102,
        "department_name": "Operations", "position_name": "Security Supervisor", "job_level_name": "Supervisor",
    }
    conn.close()


def test_v5_structure_triple_survives_canonical_review_buffer_approval(phase5_app):
    app, db_path, _ = phase5_app
    app.config["EMPLOYEE_IMPORT_REVIEW_BUFFER_ENABLED"] = True
    conn = _connect(db_path)
    _seed_v5_structure(conn)
    conn.close()
    batch_id = _ready_batch(app, 1, structure={
        "organization_unit_code": "unit-ops",
        "position_code": "pos-sup",
        "job_level_code": "level-2",
    })

    conn = _connect(db_path)
    candidate_id = conn.execute(
        "SELECT candidate_id FROM employee_import_candidates WHERE batch_id=?",
        (batch_id,),
    ).fetchone()[0]
    conn.close()
    with app.test_client() as client:
        _login(client)
        response = client.post(
            "/dashboard/admin/employees/import/candidates/approve",
            json={"batch_id": batch_id, "candidate_ids": [candidate_id]},
            headers={
                "X-CSRF-Token": "phase5-csrf",
                "Idempotency-Key": "phase5-v5-buffer-approval-0001",
            },
        )
    assert response.status_code == 200, response.get_data(as_text=True)
    assert (response.get_json()["imported_count"], response.get_json()["failed_count"]) == (1, 0)

    conn = _connect(db_path)
    row = conn.execute(
        """SELECT department_id,organization_unit_id,position_id,job_level_id,
                  department_name,position_name,job_level_name
             FROM employee_employments em
             JOIN employee_import_created_records r ON r.employee_id=em.employee_id
            WHERE r.batch_id=?""",
        (batch_id,),
    ).fetchone()
    assert dict(row) == {
        "department_id": 9101, "organization_unit_id": 9101,
        "position_id": 9103, "job_level_id": 9102,
        "department_name": "Operations", "position_name": "Security Supervisor",
        "job_level_name": "Supervisor",
    }
    conn.close()


@pytest.mark.parametrize(
    ("values", "mutation", "expected_code"),
    [
        ({"organization_unit_code": "UNIT-OPS"}, None, "STRUCTURE_TRIPLE_REQUIRED"),
        ({"organization_unit_code": "UNIT-OPS", "position_code": "POS-SUP", "job_level_code": "LEVEL-2"},
         "position_unit", "STRUCTURE_POSITION_UNIT_MISMATCH"),
        ({"organization_unit_code": "UNIT-OPS", "position_code": "POS-SUP", "job_level_code": "LEVEL-2"},
         "position_level", "STRUCTURE_POSITION_LEVEL_MISMATCH"),
        ({"organization_unit_code": "UNIT-OPS", "position_code": "POS-SUP", "job_level_code": "LEVEL-2"},
         "inactive_unit", "STRUCTURE_REFERENCE_NOT_FOUND"),
    ],
)
def test_v5_structure_triple_rejects_partial_inactive_or_inconsistent_references(
    phase5_app, values, mutation, expected_code,
):
    _, db_path, _ = phase5_app
    conn = _connect(db_path)
    _seed_v5_structure(conn)
    if mutation == "position_unit":
        conn.execute("""INSERT INTO departments(id,tenant_id,unit_code,name,status,is_active,sort_order,created_at)
                        VALUES(9201,1,'UNIT-OTHER','Other','ACTIVE',1,2,CURRENT_TIMESTAMP)""")
        conn.execute("UPDATE positions SET organization_unit_id=9201,department_id=9201 WHERE id=9103")
    elif mutation == "position_level":
        conn.execute("""INSERT INTO job_levels(id,tenant_id,level_code,name,status,is_active,hierarchy_rank,created_at)
                        VALUES(9202,1,'LEVEL-OTHER','Other Level','ACTIVE',1,3,CURRENT_TIMESTAMP)""")
        conn.execute("UPDATE positions SET job_level_id=9202 WHERE id=9103")
    elif mutation == "inactive_unit":
        conn.execute("UPDATE departments SET is_active=0,status='INACTIVE' WHERE id=9101")
    conn.commit()

    with pytest.raises(EmployeeValidationError) as captured:
        resolve_import_structure_codes(conn, tenant_id=1, values=values)
    assert captured.value.details["code"] == expected_code
    conn.close()


def test_review_buffer_enabled_route_stages_without_employee_and_blocks_legacy_commit(phase5_app):
    app, db_path, _storage = phase5_app
    app.config["EMPLOYEE_IMPORT_REVIEW_BUFFER_ENABLED"] = True
    batch_id = _ready_batch(app, 1)
    conn = _connect(db_path)
    assert conn.execute(
        "SELECT review_status FROM employee_import_batches WHERE batch_id=?", (batch_id,)
    ).fetchone()[0] == "STAGED"
    assert conn.execute(
        "SELECT COUNT(*) FROM employee_import_candidates WHERE batch_id=?", (batch_id,)
    ).fetchone()[0] == 1
    before = conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
    conn.close()

    with app.test_client() as client:
        _login(client)
        response = client.post(
            f"/dashboard/admin/employees/import/batches/{batch_id}/commit",
            json={"confirmed": True, "warnings_acknowledged": True},
            headers={"X-CSRF-Token": "phase5-csrf", "Idempotency-Key": "buffer-route-cutover-01"},
        )
    assert response.status_code == 409
    assert response.get_json()["code"] == "employee_import_buffer_conflict"
    conn = _connect(db_path)
    assert conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == before
    conn.close()


def test_review_buffer_bulk_approval_isolated_replay_safe_filterable_and_rejectable(phase5_app):
    app, db_path, _storage = phase5_app
    app.config["EMPLOYEE_IMPORT_REVIEW_BUFFER_ENABLED"] = True
    batch_id = _ready_batch(app, 2)
    with app.test_client() as client:
        _login(client)
        listed = client.get(
            f"/dashboard/admin/employees/import/candidates?batch_id={batch_id}&status=NEEDS_REVIEW"
        )
        assert listed.status_code == 200
        candidates = listed.get_json()["items"]
        assert len(candidates) == 2

    conn = _connect(db_path)
    failed_id = candidates[0]["candidate_id"]
    payload = json.loads(conn.execute(
        "SELECT payload_json FROM employee_import_candidates WHERE candidate_id=?", (failed_id,)
    ).fetchone()[0])
    payload["full_name"] = ""
    conn.execute(
        "UPDATE employee_import_candidates SET payload_json=? WHERE candidate_id=?",
        (json.dumps(payload, separators=(",", ":")), failed_id),
    )
    before = conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
    conn.commit(); conn.close()

    request_body = {"batch_id": batch_id, "candidate_ids": [item["candidate_id"] for item in candidates]}
    with app.test_client() as client:
        _login(client)
        approved = client.post(
            "/dashboard/admin/employees/import/candidates/approve",
            json=request_body,
            headers={"X-CSRF-Token": "phase5-csrf", "Idempotency-Key": "buffer-bulk-approval-01"},
        )
        assert approved.status_code == 200, approved.get_data(as_text=True)
        result = approved.get_json()
        assert (result["imported_count"], result["failed_count"]) == (1, 1)
        replay = client.post(
            "/dashboard/admin/employees/import/candidates/approve",
            json=request_body,
            headers={"X-CSRF-Token": "phase5-csrf", "Idempotency-Key": "buffer-bulk-approval-01"},
        )
        assert replay.status_code == 200
        assert replay.get_json()["replay"] is True

        failed_list = client.get(
            f"/dashboard/admin/employees/import/candidates?batch_id={batch_id}&status=FAILED&issue=error"
        )
        assert failed_list.status_code == 200
        assert failed_list.get_json()["total"] == 1
        rejected = client.post(
            "/dashboard/admin/employees/import/candidates/reject",
            json={"candidate_ids": [failed_id], "reason": "Data sumber harus diperbaiki"},
            headers={"X-CSRF-Token": "phase5-csrf"},
        )
        assert rejected.status_code == 200
        assert rejected.get_json()["rejected_count"] == 1

    conn = _connect(db_path)
    assert conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == before + 1
    assert conn.execute(
        "SELECT COUNT(*) FROM employee_import_created_records WHERE batch_id=?", (batch_id,)
    ).fetchone()[0] == 1
    assert conn.execute(
        "SELECT COUNT(*) FROM employee_import_approval_runs WHERE batch_id=?", (batch_id,)
    ).fetchone()[0] == 1
    states = {
        row["status"] for row in conn.execute(
            "SELECT status FROM employee_import_candidates WHERE batch_id=?", (batch_id,)
        ).fetchall()
    }
    assert states == {"IMPORTED", "REJECTED"}
    assert conn.execute(
        "SELECT review_status FROM employee_import_batches WHERE batch_id=?", (batch_id,)
    ).fetchone()[0] == "COMPLETED"
    assert conn.execute(
        "SELECT COUNT(*) FROM audit_logs WHERE action='EMPLOYEE_IMPORT_CANDIDATE_APPROVED'"
    ).fetchone()[0] == 1
    conn.close()


def test_review_buffer_approval_allows_identity_used_only_by_another_tenant(phase5_app):
    app, db_path, _storage = phase5_app
    app.config["EMPLOYEE_IMPORT_REVIEW_BUFFER_ENABLED"] = True
    batch_id = _ready_batch(app, 1)

    conn = _connect(db_path)
    candidate = conn.execute(
        """
        SELECT candidate_id, payload_json
        FROM employee_import_candidates
        WHERE tenant_id=1 AND batch_id=?
        """,
        (batch_id,),
    ).fetchone()
    payload = json.loads(candidate["payload_json"])
    employee_number = str(payload["employee_number"])
    work_email = str(payload["work_email"])
    primary_phone = "".join(character for character in str(payload["primary_phone"]) if character.isdigit())
    conn.execute(
        """
        INSERT INTO employees (
            nik, name, email, no_hp, address, gender, status_nikah,
            tenant_id, employee_number, full_name, is_active, created_at
        ) VALUES (?, 'Existing Other Tenant', ?, ?, 'Other Tenant Address',
                  'male', 'single', 2, ?, 'Existing Other Tenant', 1,
                  CURRENT_TIMESTAMP)
        """,
        (employee_number, work_email, primary_phone, employee_number),
    )
    conn.commit()
    conn.close()

    with app.test_client() as client:
        _login(client)
        approved = client.post(
            "/dashboard/admin/employees/import/candidates/approve",
            json={"batch_id": batch_id, "candidate_ids": [candidate["candidate_id"]]},
            headers={
                "X-CSRF-Token": "phase5-csrf",
                "Idempotency-Key": "cross-tenant-identity-approval-01",
            },
        )

    assert approved.status_code == 200, approved.get_data(as_text=True)
    result = approved.get_json()
    assert (result["imported_count"], result["failed_count"]) == (1, 0)
    assert result["items"][0]["status"] == "IMPORTED"

    conn = _connect(db_path)
    try:
        rows = conn.execute(
            """
            SELECT id, tenant_id, employee_number, lower(email) AS email, no_hp
            FROM employees
            WHERE employee_number=?
            ORDER BY tenant_id
            """,
            (employee_number,),
        ).fetchall()
        assert len(rows) == 2
        assert {int(row["tenant_id"]) for row in rows} == {1, 2}
        assert len({int(row["id"]) for row in rows}) == 2
        assert conn.execute(
            """
            SELECT status FROM employee_import_candidates
            WHERE tenant_id=1 AND candidate_id=?
            """,
            (candidate["candidate_id"],),
        ).fetchone()[0] == "IMPORTED"
    finally:
        conn.close()


def test_review_buffer_expired_candidate_is_visible_but_not_approvable(phase5_app):
    app, db_path, _storage = phase5_app
    app.config["EMPLOYEE_IMPORT_REVIEW_BUFFER_ENABLED"] = True
    batch_id = _ready_batch(app, 1)
    conn = _connect(db_path)
    candidate = conn.execute(
        "SELECT candidate_id FROM employee_import_candidates WHERE batch_id=?", (batch_id,),
    ).fetchone()
    conn.execute(
        "UPDATE employee_import_candidates SET expires_at='2020-01-01T00:00:00Z' WHERE candidate_id=?",
        (candidate["candidate_id"],),
    )
    before = conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
    conn.commit(); conn.close()

    with app.test_client() as client:
        _login(client)
        listed = client.get(f"/dashboard/admin/employees/import/candidates?batch_id={batch_id}")
        assert listed.status_code == 200
        assert listed.get_json()["items"][0]["expired"] is True
        approved = client.post(
            "/dashboard/admin/employees/import/candidates/approve",
            json={"batch_id": batch_id, "candidate_ids": [candidate["candidate_id"]]},
            headers={"X-CSRF-Token": "phase5-csrf", "Idempotency-Key": "expired-buffer-candidate-01"},
        )
        assert approved.status_code == 409
        assert "kedaluwarsa" in approved.get_json()["message"]

    conn = _connect(db_path)
    assert conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == before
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


def test_phase5_commit_accepts_acknowledged_incomplete_contact_warnings(phase5_app):
    app, db_path, storage = phase5_app
    batch_id = _ready_batch(app, 1, fallback_contacts=True)
    conn = _connect(db_path)
    batch = conn.execute(
        "SELECT status,error_count,warning_count FROM employee_import_batches WHERE batch_id=?", (batch_id,)
    ).fetchone()
    assert (batch["status"], batch["error_count"], batch["warning_count"]) == ("READY", 0, 3)
    result = _service(conn, storage).commit(
        ACTOR, tenant_id=1, batch_id=batch_id, idempotency_key="fallback-contact-key-01",
        confirmed=True, warnings_acknowledged=True,
    )
    employee_id = result["created_records"][0]["employee_id"]
    row = conn.execute("SELECT email,no_hp,status_nikah FROM employees WHERE id=?", (employee_id,)).fetchone()
    assert row["email"].endswith("@example.invalid")
    assert row["no_hp"].startswith("000")
    assert row["status_nikah"] == "unknown"
    conn.close()


def test_phase5_commit_keeps_only_latest_join_date_for_duplicate_name(phase5_app):
    app, db_path, storage = phase5_app
    batch_id = _ready_batch(app, 2, duplicate_names=True)
    conn = _connect(db_path)
    batch = conn.execute(
        "SELECT status,error_count,warning_count FROM employee_import_batches WHERE batch_id=?", (batch_id,)
    ).fetchone()
    assert (batch["status"], batch["error_count"], batch["warning_count"]) == ("READY", 0, 1)
    result = _service(conn, storage).commit(
        ACTOR, tenant_id=1, batch_id=batch_id, idempotency_key="duplicate-name-key-01",
        confirmed=True, warnings_acknowledged=True,
    )
    assert result["created_count"] == 1
    row = conn.execute(
        "SELECT e.employee_number FROM employees e JOIN employee_import_created_records r ON r.employee_id=e.id WHERE r.batch_id=?",
        (batch_id,),
    ).fetchone()
    assert row["employee_number"].endswith("0001")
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
