from __future__ import annotations

import json
from pathlib import Path
import shutil
import sqlite3
import socket
import threading

import pytest
from werkzeug.serving import make_server

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

import app as presensi
from services.employee import EmployeeUniformBulkOperationsService


CSRF = "bulk-batch1-csrf"


def _free_port():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return int(port)


class _ServerThread(threading.Thread):
    def __init__(self, application, port):
        super().__init__(daemon=True)
        self.server = make_server("127.0.0.1", port, application, threaded=True)

    def run(self):
        self.server.serve_forever()

    def stop(self):
        self.server.shutdown()


def _launch_chromium(playwright):
    candidates = [
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("msedge"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return playwright.chromium.launch(executable_path=str(candidate))
    try:
        return playwright.chromium.launch()
    except Exception as exc:
        pytest.skip(f"Chromium browser binary is not available: {exc}")


def _login(client, *, user_id=9901, role="hr_superadmin", tenant_id=1):
    with client.session_transaction() as session:
        session["user"] = {
            "id": user_id,
            "email": f"{role}@bulk.test",
            "role": role,
            "name": "Bulk Operator",
            "tier": "enterprise",
            "tenant_id": tenant_id,
        }
        session["csrf_token"] = CSRF


def _post(client, path, payload, *, idempotency_key=None):
    headers = {"X-CSRF-Token": CSRF}
    if idempotency_key:
        headers["Idempotency-Key"] = idempotency_key
    return client.post(path, json=payload, headers=headers)


def _profile(path, employee_id):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        "SELECT * FROM employee_additional_profiles WHERE employee_id=?",
        (employee_id,),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


@pytest.fixture()
def batch1_app(tmp_path, monkeypatch):
    path = tmp_path / "bulk-operations-batch1.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(path))
    monkeypatch.setenv("FLASK_SECRET", "bulk-operations-batch1-secret")
    presensi._init_db()
    conn = presensi._db_connect()
    conn.execute(
        "INSERT OR IGNORE INTO tenants(id,name,slug,organization_type,status,created_at) "
        "VALUES(2,'Tenant Lain','tenant-lain','company','active',CURRENT_TIMESTAMP)"
    )
    conn.execute(
        "UPDATE tenant_settings SET company_profile_required=0, company_profile_completed=1 WHERE tenant_id=1"
    )
    conn.execute(
        "INSERT OR REPLACE INTO tenant_modules(tenant_id,module_key,source,is_enabled,created_at,updated_at) "
        "VALUES(1,'employee_management','test',1,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)"
    )
    conn.execute(
        "INSERT INTO users(id,email,name,role,password_hash,is_active,tier,tenant_id,created_at) "
        "VALUES(9901,'hr_superadmin@bulk.test','Bulk Operator','hr_superadmin',?,1,'enterprise',1,CURRENT_TIMESTAMP)",
        (presensi._generate_password_hash("secret123"),),
    )
    conn.execute(
        "INSERT INTO users(id,email,name,role,password_hash,is_active,tier,tenant_id,created_at) "
        "VALUES(9902,'supervisor@bulk.test','Scoped Supervisor','supervisor','hash',1,'enterprise',1,CURRENT_TIMESTAMP)"
    )
    employee_rows = (
        (9101, "BULK-001", "Alpha Employee", "alpha@bulk.test", "0812000001", 1),
        (9102, "BULK-002", "Beta Employee", "beta@bulk.test", "0812000002", 1),
        (9201, "OTHER-001", "Other Tenant", "other@bulk.test", "0812000003", 2),
    )
    for employee_id, number, name, email, phone, tenant_id in employee_rows:
        conn.execute(
            """
            INSERT INTO employees(
                id,nik,employee_number,name,full_name,email,no_hp,address,gender,status_nikah,
                is_active,tenant_id,created_at,updated_at
            ) VALUES(?,?,?,?,?,?,?,'Alamat','male','single',1,?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
            """,
            (employee_id, number, number, name, name, email, phone, tenant_id),
        )
    conn.execute(
        """
        INSERT INTO employee_additional_profiles(
            employee_id,shirt_size,pants_size,jacket_size,shoe_size,helmet_size,
            height_cm,weight_kg,general_notes,internal_hr_notes,special_requirements,hobbies,
            migration_source,created_at,updated_at
        ) VALUES(9101,'M','31','M','41','M',170,65,'General tetap','Rahasia tetap',
                 'Kebutuhan tetap','Membaca','test',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
        """
    )
    conn.commit()
    conn.close()
    application = presensi.create_app()
    application.config.update(TESTING=True)
    return application, path


def test_batch1_workspace_preview_atomic_apply_conflict_and_rollback(batch1_app, monkeypatch):
    application, path = batch1_app
    with application.test_client() as client:
        _login(client)

        page = client.get("/dashboard/admin/bulk-operations?q=Employee&status=active")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert "Matriks Sheet" in html
        assert 'title="Matriks sheet"' in html
        assert '<span class="nav-child-label nav-label">Matriks sheet</span>' in html
        assert "Ukuran perlengkapan Employee" in html
        assert 'data-bulk-domain="assignment"' in html
        assert 'data-bulk-domain="roster"' in html
        page.close()

        employee_list = client.get("/dashboard/admin/employees?q=Alpha&status=active")
        list_html = employee_list.get_data(as_text=True)
        assert employee_list.status_code == 200
        assert "Ringkas" in list_html and "Satu Baris" in list_html
        assert "/dashboard/admin/bulk-operations?q=Alpha&amp;status=active" in list_html
        employee_list.close()

        rows_response = client.get("/dashboard/admin/bulk-operations/employee/rows?per_page=50")
        assert rows_response.status_code == 200
        rows_payload = rows_response.get_json()["data"]
        assert rows_payload["pagination"]["total"] == 2
        assert {row["employee_id"] for row in rows_payload["items"]} == {9101, 9102}
        assert all("internal_hr_notes" not in row for row in rows_payload["items"])
        rows = {row["employee_id"]: row for row in rows_payload["items"]}
        rows_response.close()

        foreign_selection = _post(
            client,
            "/dashboard/admin/bulk-operations/employee/selection",
            {"mode": "explicit", "employee_ids": [9201], "filters": {}},
        )
        assert foreign_selection.status_code == 403

        all_filtered = _post(
            client,
            "/dashboard/admin/bulk-operations/employee/selection",
            {"mode": "all_filtered", "filters": {"q": "Alpha"}},
        )
        assert all_filtered.status_code == 200
        assert all_filtered.get_json()["data"]["count"] == 1

        selection = _post(
            client,
            "/dashboard/admin/bulk-operations/employee/selection",
            {"mode": "explicit", "employee_ids": [9101, 9102], "filters": {}},
        )
        assert selection.status_code == 200
        selection_token = selection.get_json()["data"]["selection_token"]

        unknown_field = _post(
            client,
            "/dashboard/admin/bulk-operations/employee/preview",
            {
                "selection_token": selection_token,
                "patches": [
                    {
                        "employee_id": 9101,
                        "expected_version": rows[9101]["row_version"],
                        "changes": {"internal_hr_notes": "forbidden"},
                    }
                ],
            },
        )
        assert unknown_field.status_code == 400
        assert unknown_field.get_json()["error"]["code"] == "employee_bulk_request_invalid"

        preview = _post(
            client,
            "/dashboard/admin/bulk-operations/employee/preview",
            {
                "selection_token": selection_token,
                "patches": [
                    {
                        "employee_id": 9101,
                        "expected_version": rows[9101]["row_version"],
                        "changes": {"shirt_size": "L", "pants_size": None, "shoe_size": "42"},
                    },
                    {
                        "employee_id": 9102,
                        "expected_version": rows[9102]["row_version"],
                        "changes": {"helmet_size": "XL"},
                    },
                ],
            },
        )
        assert preview.status_code == 200
        preview_data = preview.get_json()["data"]
        assert preview_data["can_apply"] is True
        assert preview_data["summary"] == {
            "selected_count": 2,
            "reviewed_count": 2,
            "changed_employee_count": 2,
            "changed_cell_count": 4,
            "blocked_count": 0,
        }

        # Preview persists control evidence only; domain data is untouched.
        assert _profile(path, 9101)["shirt_size"] == "M"
        assert _profile(path, 9102) is None

        apply_response = _post(
            client,
            "/dashboard/admin/bulk-operations/employee/apply",
            {"preview_token": preview_data["preview_token"]},
            idempotency_key="batch1-apply-0001",
        )
        assert apply_response.status_code == 200
        applied = apply_response.get_json()["data"]
        assert applied["applied_employee_count"] == 2
        assert applied["applied_cell_count"] == 4
        assert applied["replayed"] is False

        alpha = _profile(path, 9101)
        beta = _profile(path, 9102)
        assert (alpha["shirt_size"], alpha["shoe_size"]) == ("L", "42")
        assert alpha["pants_size"] is None
        assert alpha["internal_hr_notes"] == "Rahasia tetap"
        assert alpha["general_notes"] == "General tetap"
        assert alpha["height_cm"] == 170
        assert beta["helmet_size"] == "XL"

        replay = _post(
            client,
            "/dashboard/admin/bulk-operations/employee/apply",
            {"preview_token": preview_data["preview_token"]},
            idempotency_key="batch1-apply-0001",
        )
        assert replay.status_code == 200
        assert replay.get_json()["data"]["replayed"] is True

        detail = client.get(f"/dashboard/admin/bulk-operations/batches/{applied['batch_id']}")
        assert detail.status_code == 200
        assert detail.get_json()["data"]["status"] == "COMPLETED"

        # A concurrent profile change invalidates the full preview.
        fresh_rows = client.get("/dashboard/admin/bulk-operations/employee/rows?per_page=50").get_json()["data"]["items"]
        fresh = {row["employee_id"]: row for row in fresh_rows}
        stale_selection = _post(
            client,
            "/dashboard/admin/bulk-operations/employee/selection",
            {"mode": "explicit", "employee_ids": [9101, 9102], "filters": {}},
        ).get_json()["data"]["selection_token"]
        stale_preview = _post(
            client,
            "/dashboard/admin/bulk-operations/employee/preview",
            {
                "selection_token": stale_selection,
                "patches": [
                    {"employee_id": 9101, "expected_version": fresh[9101]["row_version"], "changes": {"jacket_size": "XL"}},
                    {"employee_id": 9102, "expected_version": fresh[9102]["row_version"], "changes": {"jacket_size": "L"}},
                ],
            },
        ).get_json()["data"]
        conn = sqlite3.connect(path)
        conn.execute(
            "UPDATE employee_additional_profiles SET shirt_size='CONCURRENT', updated_at=CURRENT_TIMESTAMP WHERE employee_id=9102"
        )
        conn.commit()
        conn.close()
        stale_apply = _post(
            client,
            "/dashboard/admin/bulk-operations/employee/apply",
            {"preview_token": stale_preview["preview_token"]},
            idempotency_key="batch1-stale-0001",
        )
        assert stale_apply.status_code == 409
        assert stale_apply.get_json()["code"] == "row_version_conflict"
        assert _profile(path, 9101)["jacket_size"] == "M"

        # If audit persistence fails on row two, both canonical writes and row-one audit roll back.
        latest_rows = client.get("/dashboard/admin/bulk-operations/employee/rows?per_page=50").get_json()["data"]["items"]
        latest = {row["employee_id"]: row for row in latest_rows}
        rollback_selection = _post(
            client,
            "/dashboard/admin/bulk-operations/employee/selection",
            {"mode": "explicit", "employee_ids": [9101, 9102], "filters": {}},
        ).get_json()["data"]["selection_token"]
        rollback_preview = _post(
            client,
            "/dashboard/admin/bulk-operations/employee/preview",
            {
                "selection_token": rollback_selection,
                "patches": [
                    {"employee_id": 9101, "expected_version": latest[9101]["row_version"], "changes": {"pants_size": "33"}},
                    {"employee_id": 9102, "expected_version": latest[9102]["row_version"], "changes": {"pants_size": "34"}},
                ],
            },
        ).get_json()["data"]
        before_9101 = _profile(path, 9101)["pants_size"]
        before_9102 = _profile(path, 9102)["pants_size"]
        original_audit = EmployeeUniformBulkOperationsService._insert_audit_log

        def fail_second_audit(
            self,
            raw_actor,
            actor,
            *,
            tenant_id,
            batch_id,
            employee_id,
            diff,
            request_digest,
            changed_employee_count,
            changed_cell_count,
        ):
            if int(employee_id) == 9102:
                raise RuntimeError("simulated second-row audit failure")
            return original_audit(
                self,
                raw_actor,
                actor,
                tenant_id=tenant_id,
                batch_id=batch_id,
                employee_id=employee_id,
                diff=diff,
                request_digest=request_digest,
                changed_employee_count=changed_employee_count,
                changed_cell_count=changed_cell_count,
            )

        with monkeypatch.context() as scoped_patch:
            scoped_patch.setattr(
                EmployeeUniformBulkOperationsService,
                "_insert_audit_log",
                fail_second_audit,
            )
            failed_apply = _post(
                client,
                "/dashboard/admin/bulk-operations/employee/apply",
                {"preview_token": rollback_preview["preview_token"]},
                idempotency_key="batch1-rollback-0001",
            )
        assert failed_apply.status_code == 500
        assert failed_apply.get_json()["code"] == "bulk_apply_failed"
        assert _profile(path, 9101)["pants_size"] == before_9101
        assert _profile(path, 9102)["pants_size"] == before_9102

    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    audits = [
        dict(row)
        for row in conn.execute(
            "SELECT details_json FROM audit_logs WHERE action='employee_uniform_bulk_update' ORDER BY id"
        ).fetchall()
    ]
    batches = {
        int(row["id"]): row["status"]
        for row in conn.execute("SELECT id,status FROM bulk_operation_batches").fetchall()
    }
    conn.close()
    assert len(audits) == 2
    for audit in audits:
        details = json.loads(audit["details_json"])
        assert details["source"] == "bulk_workspace"
        assert details["operation"] == "employee.uniform.update"
        assert len(details["request_digest"]) == 64
        assert details["changed_employee_count"] == 2
        assert details["changed_cell_count"] == 4
        assert set(details["diff"]).issubset({"shirt_size", "pants_size", "jacket_size", "shoe_size", "helmet_size"})
        assert "internal_hr_notes" not in audit["details_json"]
        assert "general_notes" not in audit["details_json"]
    assert "STALE" in batches.values()


def test_batch1_workspace_denies_unresolved_scoped_role(batch1_app):
    application, _path = batch1_app
    with application.test_client() as client:
        _login(client, user_id=9902, role="supervisor")
        response = client.get("/dashboard/admin/bulk-operations")
    assert response.status_code == 403


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_batch1_browser_stages_previews_applies_and_reloads(batch1_app):
    application, path = batch1_app
    port = _free_port()
    server = _ServerThread(application, port)
    server.start()
    base_url = f"http://127.0.0.1:{port}"
    session_client = application.test_client()
    _login(session_client)
    session_cookie = session_client.get_cookie("session")
    assert session_cookie is not None
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(base_url=base_url, viewport={"width": 1440, "height": 1000})
            context.add_cookies([{"name": "session", "value": session_cookie.value, "url": base_url}])
            page = context.new_page()
            page_errors = []
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            page.goto(f"{base_url}/dashboard/admin/bulk-operations", wait_until="networkidle", timeout=60000)
            page.locator('[data-employee-id="9101"][data-field="shirt_size"]').wait_for(timeout=30000)
            shirt = page.locator('[data-employee-id="9101"][data-field="shirt_size"]')
            shirt.fill("XXL")
            shirt.press("Enter")
            assert page.locator("[data-kpi-dirty]").inner_text() == "1"
            assert _profile(path, 9101)["shirt_size"] == "M"

            page.locator("[data-bulk-review]").click()
            page.locator("[data-review-modal]").wait_for(state="visible", timeout=30000)
            assert page.locator("[data-review-rows]").get_by_text("VALID", exact=True).is_visible()
            page.once("dialog", lambda dialog: dialog.accept())
            page.locator("[data-bulk-apply]").click()
            page.locator("[data-review-message]").filter(has_text="berhasil diperbarui").wait_for(timeout=30000)
            assert _profile(path, 9101)["shirt_size"] == "XXL"
            assert page_errors == []
            context.close()
            browser.close()
    finally:
        server.stop()


def test_batch1_frontend_staging_contract_is_memory_only():
    source = (Path(presensi.BASE_DIR) / "static/js/bulk_operations_workspace.js").read_text(encoding="utf-8")
    assert "localStorage" not in source
    assert "beforeunload" in source
    assert "addEventListener('paste'" in source
    assert "event.key !== 'Enter'" in source
    assert "Idempotency-Key" in source
