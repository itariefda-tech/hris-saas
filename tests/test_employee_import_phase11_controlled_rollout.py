from __future__ import annotations

from io import BytesIO
import json
import sqlite3

from openpyxl import load_workbook
import pytest

import app as presensi


@pytest.fixture()
def phase11_app(tmp_path, monkeypatch):
    db_path = tmp_path / "phase11.db"
    storage = tmp_path / "private"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "phase11-controlled-rollout-secret")
    monkeypatch.delenv("EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED", raising=False)
    monkeypatch.setattr(
        presensi, "_require_enterprise_route_guard", lambda *_args, **_kwargs: None
    )
    presensi._init_db()
    conn = sqlite3.connect(db_path)
    for tenant_id, name in ((1, "Internal Development"), (2, "Outside Allowlist")):
        conn.execute(
            "INSERT OR IGNORE INTO tenants(id,name,slug,organization_type,status,created_at) "
            "VALUES(?,?,?,'company','active',CURRENT_TIMESTAMP)",
            (tenant_id, name, f"phase11-{tenant_id}"),
        )
        conn.execute(
            "INSERT OR REPLACE INTO tenant_settings(tenant_id,timezone,locale,attendance_policy_json,"
            "payroll_policy_json,api_policy_json,module_preferences_json,company_profile_required,"
            "company_profile_completed,company_profile_completed_at,created_at,updated_at) "
            "VALUES(?,'Asia/Jakarta','id-ID','{}','{}','{}','{}',0,1,CURRENT_TIMESTAMP,"
            "CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)",
            (tenant_id,),
        )
        conn.execute(
            "INSERT INTO users(id,email,name,role,password_hash,is_active,tier,tenant_id,created_at) "
            "VALUES(?,?,?,'hr_superadmin','hash',1,'enterprise',?,CURRENT_TIMESTAMP)",
            (1100 + tenant_id, f"phase11-{tenant_id}@test.local", name, tenant_id),
        )
    conn.commit()
    conn.close()
    application = presensi.create_app()
    application.config.update(TESTING=True, EMPLOYEE_IMPORT_STORAGE_ROOT=str(storage))
    return application, db_path


def _login(client, tenant_id=1):
    with client.session_transaction() as session:
        session["user"] = {
            "id": 1100 + tenant_id,
            "email": f"phase11-{tenant_id}@test.local",
            "role": "hr_superadmin",
            "name": f"Phase 11 Tenant {tenant_id}",
            "tier": "enterprise",
            "tenant_id": tenant_id,
        }
        session["csrf_token"] = "phase11-csrf"


def _enable_internal_tenant(application):
    application.config.update(
        EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED=True,
    )
    presensi._set_owner_console_independent_features(
        {presensi.EMPLOYEE_IMPORT_FEATURE_FLAG: True}, 1
    )


def _filled_workbook(template_payload: bytes, employee_count: int) -> bytes:
    workbook = load_workbook(BytesIO(template_payload))
    employee_headers = [cell.value for cell in workbook["Employees"][1]]
    address_headers = [cell.value for cell in workbook["Addresses"][1]]
    skill_headers = [cell.value for cell in workbook["Skills"][1]]
    language_headers = [cell.value for cell in workbook["Languages"][1]]

    def append(sheet_name, headers, values):
        workbook[sheet_name].append([values.get(header) for header in headers])

    for index in range(employee_count):
        number = f"P11-PILOT-{index + 1:03d}"
        append("Employees", employee_headers, {
            "employee_number": number,
            "full_name": f"Phase 11 Pilot {index + 1}",
            "email": f"p11-pilot-{index + 1}@example.test",
            "phone": f"0812555{index + 1:04d}",
            "gender": "male",
            "marital_status": "single",
            "nationality": "Indonesia",
            "employment_type": "permanent",
            "example_only": False,
        })
        append("Addresses", address_headers, {
            "employee_number": number,
            "address_type": "registered",
            "address_line": f"Jl Pilot Phase 11 No {index + 1}",
            "province": "DKI Jakarta",
            "city": "Jakarta",
            "postal_code": "10110",
            "is_primary": True,
            "is_same_as_registered": False,
            "example_only": False,
        })
        for sort_order, skill in ((10, "Python"), (20, "SQL")):
            append("Skills", skill_headers, {
                "employee_number": number,
                "skill_name": skill,
                "skill_level": "advanced",
                "sort_order": sort_order,
                "example_only": False,
            })
        for sort_order, language, level in (
            (10, "Bahasa Indonesia", "native"), (20, "English", "advanced")
        ):
            append("Languages", language_headers, {
                "employee_number": number,
                "language_name": language,
                "language_level": level,
                "sort_order": sort_order,
                "example_only": False,
            })
    output = BytesIO()
    workbook.save(output)
    workbook.close()
    return output.getvalue()


def _upload_and_commit(application, employee_count):
    with application.test_client() as client:
        _login(client)
        template = client.get("/dashboard/admin/employees/import/template.xlsx")
        assert template.status_code == 200
        filename = template.headers["Content-Disposition"].split('filename="', 1)[1].rstrip('"')
        payload = _filled_workbook(template.data, employee_count)
        upload = client.post(
            "/dashboard/admin/employees/import/batches",
            data={"csrf_token": "phase11-csrf", "file": (BytesIO(payload), filename)},
        )
        assert upload.status_code == 201, upload.get_data(as_text=True)
        batch = upload.get_json()
        commit = client.post(
            f"/dashboard/admin/employees/import/batches/{batch['batch_id']}/commit",
            json={"confirmed": True, "warnings_acknowledged": True},
            headers={"X-CSRF-Token": "phase11-csrf", "Idempotency-Key": f"phase11-{employee_count}-pilot"},
        )
        assert commit.status_code == 200, commit.get_data(as_text=True)
    return batch, commit.get_json()


def test_phase11_feature_flag_defaults_off_and_requires_exact_tenant_toggle(phase11_app):
    application, _ = phase11_app
    with application.test_client() as client:
        _login(client, 1)
        employee_list = client.get("/dashboard/admin/employees")
        workspace = client.get("/dashboard/admin/employees/import?embed=1")
        template = client.get("/dashboard/admin/employees/import/template.xlsx")
        upload = client.post(
            "/dashboard/admin/employees/import/batches",
            data={"csrf_token": "phase11-csrf"},
        )
        commit = client.post(
            "/dashboard/admin/employees/import/batches/not-a-real-batch-id-123456/commit",
            json={"confirmed": True, "warnings_acknowledged": True},
            headers={"X-CSRF-Token": "phase11-csrf"},
        )
    assert employee_list.status_code == workspace.status_code == 200
    assert "Unduh Template Import" not in employee_list.get_data(as_text=True)
    assert 'data-mutations-enabled="false"' in workspace.get_data(as_text=True)
    assert "rollout kill switch" in workspace.get_data(as_text=True)
    for response in (template, upload, commit):
        assert response.status_code == 404
        assert response.get_json()["code"] == "EMPLOYEE_IMPORT_DISABLED"

    _enable_internal_tenant(application)
    with application.test_client() as client:
        _login(client, 1)
        assert client.get("/dashboard/admin/employees/import/template.xlsx").status_code == 200
        enabled_list = client.get("/dashboard/admin/employees").get_data(as_text=True)
        enabled_add = client.get("/dashboard/admin/employees/create").get_data(as_text=True)
        assert "Unduh Template Import" not in enabled_list
        assert ">Import XLSX<" not in enabled_list
        assert 'data-employee-import-open' in enabled_add and ">Import<" in enabled_add
        _login(client, 2)
        denied_other_tenant = client.get("/dashboard/admin/employees/import/template.xlsx")
    assert denied_other_tenant.status_code == 404
    assert denied_other_tenant.get_json()["code"] == "EMPLOYEE_IMPORT_DISABLED"


def test_phase11_kill_switch_blocks_new_mutation_but_preserves_history(phase11_app):
    application, db_path = phase11_app
    _enable_internal_tenant(application)
    batch, result = _upload_and_commit(application, 1)
    application.config["EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED"] = False

    with application.test_client() as client:
        _login(client)
        workspace = client.get(
            f"/dashboard/admin/employees/import?batch_id={batch['batch_id']}"
        )
        embedded_workspace = client.get(
            f"/dashboard/admin/employees/import?embed=1&batch_id={batch['batch_id']}"
        )
        detail = client.get(
            f"/dashboard/admin/employees/import/batches/{batch['batch_id']}"
        )
        restored = client.get(
            f"/dashboard/admin/employees/import/batches/{batch['batch_id']}/result"
        )
        replay_blocked = client.post(
            f"/dashboard/admin/employees/import/batches/{batch['batch_id']}/commit",
            json={"confirmed": True, "warnings_acknowledged": True},
            headers={"X-CSRF-Token": "phase11-csrf", "Idempotency-Key": "phase11-1-pilot"},
        )
    assert workspace.status_code == 302
    assert "/dashboard/admin/employees/create?import=1" in workspace.headers["Location"]
    assert embedded_workspace.status_code == detail.status_code == restored.status_code == 200
    assert 'data-mutations-enabled="false"' in embedded_workspace.get_data(as_text=True)
    assert detail.get_json()["commit_status"] == "COMMITTED"
    assert restored.get_json()["created_count"] == result["created_count"] == 1
    assert replay_blocked.status_code == 404
    conn = sqlite3.connect(db_path)
    assert conn.execute(
        "SELECT COUNT(*) FROM employees WHERE tenant_id=1 AND employee_number='P11-PILOT-001'"
    ).fetchone()[0] == 1
    conn.close()


def test_phase11_disposable_25_employee_pilot_metrics_and_backup_restore(phase11_app):
    application, db_path = phase11_app
    _enable_internal_tenant(application)
    conn = sqlite3.connect(db_path)
    users_before = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    assignments_before = conn.execute("SELECT COUNT(*) FROM assignments").fetchone()[0]
    conn.close()

    batch, result = _upload_and_commit(application, 25)
    assert result["created_count"] == 25
    runner = application.test_cli_runner()
    report_result = runner.invoke(
        args=["employee-import-rollout-report", "--tenant-id", "1"]
    )
    rehearsal_result = runner.invoke(
        args=["employee-import-backup-restore-rehearsal", "--tenant-id", "1"]
    )
    cleanup_result = runner.invoke(args=["employee-import-cleanup"])
    assert report_result.exit_code == rehearsal_result.exit_code == cleanup_result.exit_code == 0
    report = json.loads(report_result.output)
    rehearsal = json.loads(rehearsal_result.output)
    assert report["feature"]["enabled"] is True
    assert report["batches"]["committed_batches"] == 1
    assert report["batches"]["committed_employees"] == 25
    assert report["batches"]["stale_committing_batches"] == 0
    assert report["commit_audit_count"] == 1
    assert report["error_rate"] == 0
    assert report["alerts"] == []
    assert report["ready_for_pilot_review"] is True
    assert rehearsal["ok"] is True
    assert rehearsal["integrity_check"] == "ok"
    assert rehearsal["foreign_key_errors"] == 0
    assert rehearsal["counts_match"] is True
    assert rehearsal["production_environment_proven"] is False

    conn = sqlite3.connect(db_path)
    assert conn.execute(
        "SELECT COUNT(*) FROM employees WHERE tenant_id=1 AND is_active=0"
    ).fetchone()[0] == 25
    assert conn.execute(
        "SELECT COUNT(*) FROM employee_employments WHERE employment_status='draft'"
    ).fetchone()[0] == 25
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == users_before
    assert conn.execute("SELECT COUNT(*) FROM assignments").fetchone()[0] == assignments_before
    assert conn.execute(
        "SELECT COUNT(*) FROM employee_import_created_records WHERE batch_id=?",
        (batch["batch_id"],),
    ).fetchone()[0] == 25
    conn.close()
