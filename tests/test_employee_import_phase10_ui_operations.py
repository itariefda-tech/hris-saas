from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO
import json
from pathlib import Path
import sqlite3
import time
import tracemalloc

from openpyxl import load_workbook
import pytest

import app as presensi
from services.employee import EmployeeImportOperationsService


SECRET = "phase10-ui-operations-secret"


@pytest.fixture()
def phase10_app(tmp_path, monkeypatch):
    db_path = tmp_path / "phase10.db"
    storage = tmp_path / "private"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", SECRET)
    presensi._init_db()
    conn = sqlite3.connect(db_path)
    conn.execute(
        "INSERT OR IGNORE INTO tenants(id,name,slug,organization_type,status,created_at) "
        "VALUES(1,'Phase 10','phase-10','company','active',CURRENT_TIMESTAMP)"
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
        "VALUES(1010,'phase10@test.local','Phase 10','hr_superadmin','hash',1,'enterprise',1,"
        "CURRENT_TIMESTAMP)"
    )
    conn.commit(); conn.close()
    application = presensi.create_app()
    application.config.update(
        TESTING=True,
        EMPLOYEE_IMPORT_STORAGE_ROOT=str(storage),
        EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED=True,
    )
    presensi._set_owner_console_independent_features(
        {presensi.EMPLOYEE_IMPORT_FEATURE_FLAG: True}, 1
    )
    return application, db_path, storage


def _login(client, user_id=1010):
    with client.session_transaction() as session:
        session["user"] = {
            "id": user_id, "email": "phase10@test.local", "role": "hr_superadmin",
            "name": "Phase 10", "tier": "enterprise", "tenant_id": 1,
        }
        session["csrf_token"] = "phase10-csrf"


def _append(worksheet, **values):
    headers = [cell.value for cell in worksheet[1]]
    worksheet.append([values.get(header) for header in headers])


def _valid_workbook(application, *, number="P10-001"):
    with application.test_client() as client:
        _login(client)
        template = client.get("/dashboard/admin/employees/import/template.xlsx")
    filename = template.headers["Content-Disposition"].split('filename="', 1)[1].rstrip('"')
    workbook = load_workbook(BytesIO(template.data))
    _append(
        workbook["Employees"], employee_number=number, full_name=f"Employee {number}",
        email=f"{number.lower()}@example.test", phone="081200001010",
        gender="male", marital_status="single", nationality="Indonesia",
        employment_type="permanent", example_only=False,
    )
    _append(
        workbook["Addresses"], employee_number=number, address_type="registered",
        address_line="Jl Phase 10", province="DKI", city="Jakarta", postal_code="10110",
        is_primary=True, is_same_as_registered=False, example_only=False,
    )
    output = BytesIO(); workbook.save(output); workbook.close()
    return output.getvalue(), filename


def _calibrated_workbook(application, employee_count):
    with application.test_client() as client:
        _login(client)
        template = client.get("/dashboard/admin/employees/import/template.xlsx")
    filename = template.headers["Content-Disposition"].split('filename="', 1)[1].rstrip('"')
    workbook = load_workbook(BytesIO(template.data))
    for index in range(employee_count):
        number = f"P10-LOAD-{employee_count:03d}-{index:04d}"
        _append(
            workbook["Employees"], employee_number=number, full_name=f"Load Employee {index}",
            email=f"load-{employee_count}-{index}@example.test",
            phone=f"0812{employee_count:03d}{index:04d}", gender="male",
            marital_status="single", nationality="Indonesia", employment_type="permanent",
            example_only=False,
        )
        _append(
            workbook["Addresses"], employee_number=number, address_type="registered",
            address_line=f"Jl Load {index}", province="DKI", city="Jakarta",
            postal_code="10110", is_primary=True, is_same_as_registered=False,
            example_only=False,
        )
        _append(workbook["Skills"], employee_number=number, skill_name="Python",
                skill_level="advanced", sort_order=10, example_only=False)
        _append(workbook["Skills"], employee_number=number, skill_name="SQL",
                skill_level="advanced", sort_order=20, example_only=False)
        _append(workbook["Languages"], employee_number=number, language_name="Bahasa Indonesia",
                language_level="native", sort_order=10, example_only=False)
        _append(workbook["Languages"], employee_number=number, language_name="English",
                language_level="advanced", sort_order=20, example_only=False)
    output = BytesIO(); workbook.save(output); workbook.close()
    return output.getvalue(), filename


def _upload(application, *, number="P10-001"):
    payload, filename = _valid_workbook(application, number=number)
    with application.test_client() as client:
        _login(client)
        response = client.post(
            "/dashboard/admin/employees/import/batches",
            data={"csrf_token": "phase10-csrf", "file": (BytesIO(payload), filename)},
        )
    assert response.status_code == 201
    return response.get_json()


def _connect(path):
    conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def test_phase10_list_toolbar_and_workspace_are_separate_accessible_and_single_init(phase10_app):
    application, _, _ = phase10_app
    with application.test_client() as client:
        _login(client)
        employee_list = client.get("/dashboard/admin/employees")
        add_employee = client.get("/dashboard/admin/employees/create")
        legacy_workspace = client.get("/dashboard/admin/employees/import")
        workspace = client.get("/dashboard/admin/employees/import?embed=1")
        restored = client.get("/dashboard/admin/employees/import?embed=1&batch_id=opaque-batch")
    assert employee_list.status_code == add_employee.status_code == workspace.status_code == restored.status_code == 200
    assert legacy_workspace.status_code == 302
    assert "/dashboard/admin/employees/create?import=1" in legacy_workspace.headers["Location"]
    list_html = employee_list.get_data(as_text=True)
    assert "employee-toolbar--actions" in list_html
    assert "Add Employee" in list_html
    assert "Unduh Template Import" not in list_html
    assert ">Import XLSX<" not in list_html
    assert list_html.index("employee-toolbar--actions") < list_html.index("data-employee-filter")
    add_html = add_employee.get_data(as_text=True)
    assert 'data-employee-import-open' in add_html and ">Import<" in add_html
    assert 'data-employee-import-modal' in add_html
    assert "employee_import_modal.js" in add_html
    assert "data-employee-import-root" not in add_html
    assert add_html.index('class="tabs hr-binder-tabs employee-create-parent-tabs"') < add_html.index('data-employee-import-open')
    html = workspace.get_data(as_text=True)
    assert "employee_import_phase10.js" not in html
    assert "data-employee-import-root" in html
    assert 'data-embedded-modal="true"' in html
    assert 'role="status"' in html and 'role="alert"' in html
    assert 'aria-label="Employee import workspace"' in html
    assert "Import Employee dari XLSX" not in html
    assert "Kembali ke List" not in html
    assert ">Unduh Template<" in html and "Unduh Template v3" not in html
    assert 'class="employee-import-hero card"' not in html
    assert "Employee · Create-only · Review buffer" not in html
    assert 'class="card hr-binder employee-import-binder"' in html
    assert 'class="employee-import-binder-toolbar"' in html
    assert 'class="employee-import-binder-actions"' in html
    assert 'class="tabs hr-binder-tabs employee-import-tabs"' in html
    assert 'data-import-view-tab="upload"' in html
    assert 'data-import-view-tab="buffer"' in html
    assert "data-import-buffer-ready" not in html
    assert "data-import-open-buffer" not in html
    assert "Kandidat siap direview" not in html
    assert 'data-buffer-refresh hidden' in html
    assert 'data-buffer-filter-reset hidden' in html
    assert ">Apply<" in html
    assert ">Terapkan<" not in html
    assert "data-buffer-pagination-actions hidden" in html
    assert 'id="employee-import-panel-upload"' in html
    assert 'id="employee-import-panel-buffer"' in html
    assert 'class="hr-binder-tab__index">01<' in html
    assert 'class="hr-binder-tab__index">02<' in html
    assert "Review Buffer" in html
    assert "data-buffer-select-visible" in html
    assert "data-buffer-approve" in html and "data-buffer-reject" in html
    assert "data-buffer-discard" in html and "Hapus Buffer Batch Ini" in html
    assert "data-buffer-discard-guidance" in html and "data-discard-url-template" in html
    assert "data-buffer-discard-dialog" not in html
    script = (Path(presensi.__file__).parent / "static/js/employee_import_phase10.js").read_text()
    assert "Yakin ingin menghapus Review Buffer batch ini?" in script
    assert "Employee yang sudah tersimpan tidak akan dihapus" in script
    assert "data-import-open-confirm" not in html
    assert "Commit Employee draft" not in html
    assert 'data-initial-batch-id="opaque-batch"' in restored.get_data(as_text=True)


def test_phase10_http_upload_commit_replay_metrics_reload_and_detail(phase10_app):
    application, db_path, _ = phase10_app
    batch = _upload(application)
    assert batch["status"] == "READY" and batch["validation_duration_ms"] >= 0
    with application.test_client() as client:
        _login(client)
        commit = client.post(
            f"/dashboard/admin/employees/import/batches/{batch['batch_id']}/commit",
            json={"confirmed": True, "warnings_acknowledged": True},
            headers={"X-CSRF-Token": "phase10-csrf", "Idempotency-Key": "phase10-http-commit"},
        )
        replay = client.post(
            f"/dashboard/admin/employees/import/batches/{batch['batch_id']}/commit",
            json={"confirmed": True, "warnings_acknowledged": True},
            headers={"X-CSRF-Token": "phase10-csrf", "Idempotency-Key": "phase10-http-commit"},
        )
        detail = client.get(f"/dashboard/admin/employees/import/batches/{batch['batch_id']}")
        result = client.get(f"/dashboard/admin/employees/import/batches/{batch['batch_id']}/result")
        restored = client.get(f"/dashboard/admin/employees/import?batch_id={batch['batch_id']}")
    assert commit.status_code == replay.status_code == detail.status_code == result.status_code == 200
    assert replay.get_json()["replay"] is True
    latest = detail.get_json()
    assert latest["commit_status"] == "COMMITTED" and latest["commit_duration_ms"] >= 0
    assert 0 <= latest["transaction_duration_ms"] <= latest["commit_duration_ms"]
    record = result.get_json()["created_records"][0]
    assert record["employee_number"] == "P10-001" and record["employment_status"] == "draft"
    assert batch["batch_id"] in restored.get_data(as_text=True)
    conn = _connect(db_path)
    assert conn.execute(
        "SELECT COUNT(*) FROM employees WHERE employee_number='P10-001' AND is_active=0"
    ).fetchone()[0] == 1
    assert conn.execute(
        "SELECT COUNT(*) FROM employee_import_created_records WHERE batch_id=?",
        (batch["batch_id"],),
    ).fetchone()[0] == 1
    conn.close()


def test_phase10_issue_filter_and_pagination_contract(phase10_app):
    application, db_path, _ = phase10_app
    batch = _upload(application, number="P10-ISSUES")
    conn = _connect(db_path)
    timestamp = datetime.now(timezone.utc).isoformat()
    for index in range(23):
        severity = "warning" if index % 3 == 0 else "error"
        conn.execute(
            """INSERT INTO employee_import_issues
               (tenant_id,batch_id,severity,code,sheet_name,row_number,column_name,safe_message,created_at)
               VALUES(1,?,?,?,?,?,?,?,?)""",
            (batch["batch_id"], severity, f"CODE_{index:02d}", "Employees", index + 2,
             "employee_number", "Safe issue message.", timestamp),
        )
    conn.execute(
        "UPDATE employee_import_batches SET issue_count=23,error_count=15,warning_count=8,status='INVALID' WHERE batch_id=?",
        (batch["batch_id"],),
    )
    conn.commit(); conn.close()
    with application.test_client() as client:
        _login(client)
        first = client.get(
            f"/dashboard/admin/employees/import/batches/{batch['batch_id']}/issues?page=1&per_page=10"
        ).get_json()
        warnings = client.get(
            f"/dashboard/admin/employees/import/batches/{batch['batch_id']}/issues?page=2&per_page=5&severity=warning"
        ).get_json()
        exact = client.get(
            f"/dashboard/admin/employees/import/batches/{batch['batch_id']}/issues?sheet=Employees&code=CODE_00"
        ).get_json()
        csv_report = client.get(
            f"/dashboard/admin/employees/import/batches/{batch['batch_id']}/errors.csv?severity=warning&code=CODE_00"
        )
        acknowledgement = client.post(
            f"/dashboard/admin/employees/import/batches/{batch['batch_id']}/warnings/acknowledgement",
            json={}, headers={"X-CSRF-Token": "phase10-csrf"},
        )
    assert first["total"] == 23 and len(first["items"]) == 10
    assert warnings["total"] == 8 and len(warnings["items"]) == 3
    assert {item["severity"] for item in warnings["items"]} == {"warning"}
    assert exact["total"] == 1 and exact["items"][0]["field_label"] == "NIP / Employee Number"
    assert csv_report.status_code == 200 and b"severity,code" in csv_report.data
    assert acknowledgement.status_code == 200 and acknowledgement.get_json()["warnings_acknowledged"] is True


def test_phase10_stale_committing_dry_run_safe_recovery_and_cli(phase10_app):
    application, db_path, storage = phase10_app
    batch = _upload(application, number="P10-RECOVERY")
    conn = _connect(db_path)
    conn.execute(
        """UPDATE employee_import_batches
           SET commit_status='COMMITTING',claim_token='stale-claim',
               commit_started_at='2020-01-01T00:00:00Z',updated_at='2020-01-01T00:00:00Z'
           WHERE batch_id=?""",
        (batch["batch_id"],),
    )
    conn.commit()
    operations = EmployeeImportOperationsService(
        conn, storage_root=storage, clock=lambda: datetime(2026, 8, 16, tzinfo=timezone.utc)
    )
    report = operations.stale_committing_report(stale_minutes=15)
    assert report["count"] == 1 and report["items"][0]["recovery_action"] == "RESET_RETRYABLE"
    dry_run = operations.recover_stale_committing(
        batch_id=batch["batch_id"], tenant_id=1, stale_minutes=15
    )
    assert dry_run["applied"] is False
    assert conn.execute(
        "SELECT commit_status FROM employee_import_batches WHERE batch_id=?", (batch["batch_id"],)
    ).fetchone()[0] == "COMMITTING"
    applied = operations.recover_stale_committing(
        batch_id=batch["batch_id"], tenant_id=1, stale_minutes=15, apply=True
    )
    assert applied["applied"] is True
    assert conn.execute(
        "SELECT commit_status FROM employee_import_batches WHERE batch_id=?", (batch["batch_id"],)
    ).fetchone()[0] == "FAILED_RETRYABLE"
    conn.close()

    runner = application.test_cli_runner()
    stale_report = runner.invoke(args=["employee-import-stale-report", "--stale-minutes", "15"])
    cleanup = runner.invoke(args=["employee-import-cleanup"])
    assert stale_report.exit_code == cleanup.exit_code == 0
    assert json.loads(stale_report.output)["count"] == 0
    assert "expired_batches_cleaned" in json.loads(cleanup.output)


@pytest.mark.parametrize("employee_count", [25, 100, 500])
def test_phase10_calibrated_load_validation_commit_and_sqlite_transaction_budget(
    phase10_app, employee_count,
):
    application, db_path, _ = phase10_app
    payload, filename = _calibrated_workbook(application, employee_count)
    child_count = employee_count * 5
    with application.test_client() as client:
        _login(client)
        tracemalloc.start(); validation_started = time.perf_counter()
        upload = client.post(
            "/dashboard/admin/employees/import/batches",
            data={"csrf_token": "phase10-csrf", "file": (BytesIO(payload), filename)},
        )
        validation_wall_ms = (time.perf_counter() - validation_started) * 1000
        _, validation_peak = tracemalloc.get_traced_memory(); tracemalloc.stop()
        assert upload.status_code == 201, upload.get_data(as_text=True)
        batch = upload.get_json()
        assert batch["status"] == "READY"
        assert batch["employee_count"] == employee_count and batch["child_count"] == child_count

        tracemalloc.start(); commit_started = time.perf_counter()
        commit = client.post(
            f"/dashboard/admin/employees/import/batches/{batch['batch_id']}/commit",
            json={"confirmed": True, "warnings_acknowledged": True},
            headers={"X-CSRF-Token": "phase10-csrf",
                     "Idempotency-Key": f"phase10-load-{employee_count}"},
        )
        commit_wall_ms = (time.perf_counter() - commit_started) * 1000
        _, commit_peak = tracemalloc.get_traced_memory(); tracemalloc.stop()
        assert commit.status_code == 200, commit.get_data(as_text=True)
        assert commit.get_json()["created_count"] == employee_count

    conn = _connect(db_path)
    metrics = dict(conn.execute(
        """SELECT validation_duration_ms,commit_duration_ms,transaction_duration_ms
           FROM employee_import_batches WHERE batch_id=?""", (batch["batch_id"],)
    ).fetchone())
    assert conn.execute(
        "SELECT COUNT(*) FROM employee_import_created_records WHERE batch_id=?",
        (batch["batch_id"],),
    ).fetchone()[0] == employee_count
    conn.close()
    evidence = {
        "employees": employee_count,
        "child_rows": child_count,
        "validation_wall_ms": round(validation_wall_ms, 3),
        "validation_service_ms": metrics["validation_duration_ms"],
        "validation_peak_mib": round(validation_peak / (1024 * 1024), 3),
        "commit_wall_ms": round(commit_wall_ms, 3),
        "commit_service_ms": metrics["commit_duration_ms"],
        "sqlite_transaction_ms": metrics["transaction_duration_ms"],
        "commit_peak_mib": round(commit_peak / (1024 * 1024), 3),
    }
    print("PHASE10_BENCHMARK=" + json.dumps(evidence, sort_keys=True))
    assert validation_wall_ms < 30_000 and commit_wall_ms < 30_000
    assert validation_peak < 80 * 1024 * 1024 and commit_peak < 80 * 1024 * 1024
    assert 0 <= metrics["transaction_duration_ms"] <= metrics["commit_duration_ms"]
