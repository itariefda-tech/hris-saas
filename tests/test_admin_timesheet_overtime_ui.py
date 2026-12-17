from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as presensi
from tests.test_overtime_engine_ds4 import _prepare_ds4


def test_admin_timesheet_overtime_ui_is_available_in_hr_management(tmp_path, monkeypatch):
    _timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)
    monkeypatch.setattr(presensi, "_current_user", lambda: actor)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {"id": 0, "role": actor.role, "email": actor.email}
        timesheet_response = client.get("/dashboard/admin/timesheets")
        overtime_response = client.get("/dashboard/admin/overtime")
        legacy_response = client.get("/dashboard/admin/timesheet-overtime")

    assert timesheet_response.status_code == 200
    assert overtime_response.status_code == 200
    assert legacy_response.status_code == 302
    assert legacy_response.headers["Location"].endswith("/dashboard/admin/timesheets")
    timesheet_html = timesheet_response.get_data(as_text=True)
    overtime_html = overtime_response.get_data(as_text=True)
    assert 'data-workspace-mode="timesheet"' in timesheet_html
    assert 'data-workspace-mode="overtime"' in overtime_html
    assert 'aria-label="Work Time Workspace Tabs"' in timesheet_html
    assert 'aria-label="Work Time Workspace Tabs"' in overtime_html
    assert 'aria-label="HR Management submenu"' in timesheet_html
    assert 'href="/dashboard/admin/timesheets"' in timesheet_html
    assert 'title="Work Time"' in timesheet_html
    assert 'aria-current="page"' in timesheet_html
    assert '<span class="nav-child-label nav-label">Work Time</span>' in timesheet_html
    assert "Work Time" in timesheet_html
    assert "Work Time" in overtime_html
    assert "data-tso-generate-form" in timesheet_html
    assert 'grid-template-columns:minmax(240px,1.4fr) minmax(200px,1fr) max-content' in timesheet_html
    assert "data-tso-bulk-toolbar" in timesheet_html
    assert "data-tso-single-modal" in timesheet_html
    assert "data-tso-cohort-modal" in timesheet_html
    assert '<button class="btn secondary" type="button" data-tso-refresh>Refresh</button>' in timesheet_html
    assert "Refresh daftar" not in timesheet_html
    assert '<form class="tso-form-grid" data-tso-policy-form>' not in timesheet_html
    assert '<form class="tso-form-grid tso-overtime-policy-grid" data-tso-policy-form>' in overtime_html
    assert ".tso-overtime-policy-grid { grid-template-columns:repeat(4,minmax(0,1fr)); }" in overtime_html
    assert ".tso-overtime-policy-grid .tso-actions { grid-column:1 / -1; justify-content:flex-end; }" in overtime_html
    assert "Generate Canonical Timesheet" not in overtime_html
    assert "/api/timesheets/generate" in timesheet_html
    assert "/api/overtime/requests" in overtime_html
    assert "Otorisasi overtime dari Client" in overtime_html
    assert "/api/overtime/authorizations?limit=100" in overtime_html
    assert "/api/overtime/periods/" in overtime_html
    assert "Pilih Timesheet untuk melihat entry dan mengelola Overtime." not in timesheet_html
    assert "Pilih Timesheet untuk melihat entry dan mengelola Overtime." not in overtime_html
    assert '<aside class="tso-card" data-tso-detail hidden></aside>' in timesheet_html
    assert '<aside class="tso-card" data-tso-detail hidden></aside>' in overtime_html
    assert "work-time-kpi-toggle-btn" in timesheet_html
    assert 'id="workTimeKpiToggleBtn"' in timesheet_html
    assert "hide-work-time-kpis" in timesheet_html
    assert "data-tso-period-label" in timesheet_html
    assert '<label for="tsoEmployee" class="sr-only">Pegawai</label>' in timesheet_html
    assert '<label for="tsoMonth" class="sr-only">Bulan Periode</label>' in timesheet_html
    assert "data-tso-table-month-badge" in timesheet_html
    assert "data-tso-table-project-badge" in timesheet_html


def test_admin_timesheet_overtime_tab_and_contract_markers_exist():
    root = Path(presensi.__file__).resolve().parent
    tabs = (root / "templates/dashboard/_hr_management_sidebar_children.html").read_text(encoding="utf-8")
    page = (root / "templates/dashboard/admin_timesheet_overtime.html").read_text(encoding="utf-8")

    assert "admin.timesheets" in tabs
    assert "admin.overtime" in tabs
    assert 'title="Work Time"' in tabs
    assert ">Work Time</span>" in tabs
    assert "admin.work_time_reconciliation" in tabs
    assert 'aria-label="Work Time Workspace Tabs"' in page
    assert page.count('class="tab-btn hr-binder-tab') == 4
    for mode, endpoint in (("timesheet", "timesheets"), ("overtime", "overtime"),
                           ("exceptions", "work_time_review"), ("reconciliation", "work_time_reconciliation")):
        assert f"url_for('admin.{endpoint}'" in page
    assert "Canonical Timesheet" in page
    assert ".tso-card-head .tso-actions { flex:0 0 auto; flex-wrap:nowrap; }" in page
    assert "Overtime Policy" in page
    assert "Lock periode Overtime" in page
    assert ".tso-layout.has-detail" in page
    assert "detail.hidden = false" in page


def test_hr_management_sidebar_children_follow_operational_lifecycle_order():
    root = Path(presensi.__file__).resolve().parent
    tabs = (root / "templates/dashboard/_hr_management_sidebar_children.html").read_text(
        encoding="utf-8"
    )

    labels = [
        ">Assignment</span>",
        ">Work Rules</span>",
        ">Work Schedule</span>",
        ">Work Time</span>",
    ]
    assert [tabs.index(label) for label in labels] == sorted(
        tabs.index(label) for label in labels
    )
    assert tabs.count('class="nav-child-link') == len(labels)


def test_admin_timesheet_employee_list_filtered_by_site(tmp_path, monkeypatch):
    _timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)
    monkeypatch.setattr(presensi, "_current_user", lambda: actor)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    
    conn = presensi._db_connect()
    try:
        # Create site 10 and site 20 for actor's tenant
        conn.execute("INSERT OR IGNORE INTO sites (id, name, tenant_id) VALUES (10, 'Site 10', ?)", (actor.tenant_id,))
        conn.execute("INSERT OR IGNORE INTO sites (id, name, tenant_id) VALUES (20, 'Site 20', ?)", (actor.tenant_id,))
        conn.commit()
    finally:
        conn.close()

    presensi._create_employee(
        name='Pegawai Site Sepuluh',
        email='sepuluh@example.com',
        site_id=10,
        tenant_id=actor.tenant_id,
        is_active=1,
    )
    presensi._create_employee(
        name='Pegawai Site Duapuluh',
        email='duapuluh@example.com',
        site_id=20,
        tenant_id=actor.tenant_id,
        is_active=1,
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {"id": 0, "role": actor.role, "email": actor.email}
        # Filter by site 10
        resp_10 = client.get("/dashboard/admin/timesheets?site_id=10")
        assert resp_10.status_code == 200
        html_10 = resp_10.get_data(as_text=True)
        assert 'Pegawai Site Sepuluh' in html_10
        assert 'Pegawai Site Duapuluh' not in html_10

        # Filter by site 20
        resp_20 = client.get("/dashboard/admin/timesheets?site_id=20")
        assert resp_20.status_code == 200
        html_20 = resp_20.get_data(as_text=True)
        assert 'Pegawai Site Duapuluh' in html_20
        assert 'Pegawai Site Sepuluh' not in html_20


def test_timesheet_month_picker_and_bulk_transition(tmp_path, monkeypatch):
    timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)
    # Reset status to draft for testing bulk transitions
    conn = presensi._db_connect()
    conn.execute("UPDATE timesheets SET status = 'draft', locked_at = NULL WHERE id = ?", (timesheet["id"],))
    conn.commit()
    conn.close()

    monkeypatch.setattr(presensi, "_current_user", lambda: actor)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {"id": actor.id, "role": actor.role, "email": actor.email}
            session["csrf_token"] = "test-csrf"

        headers = {"X-CSRF-Token": "test-csrf"}

        # Bulk transition SUBMIT
        resp_bulk_submit = client.post(
            "/api/timesheets/bulk-transition",
            json={"action": "SUBMIT", "timesheet_ids": [timesheet["id"]]},
            headers=headers,
        )
        assert resp_bulk_submit.status_code == 200
        data_submit = resp_bulk_submit.get_json()["data"]
        assert data_submit["succeeded_count"] == 1
        assert data_submit["succeeded"][0]["status"] == "submitted"

        # Bulk transition APPROVE
        resp_bulk_approve = client.post(
            "/api/timesheets/bulk-transition",
            json={"action": "APPROVE", "timesheet_ids": [timesheet["id"]]},
            headers=headers,
        )
        assert resp_bulk_approve.status_code == 200
        data_approve = resp_bulk_approve.get_json()["data"]
        assert data_approve["succeeded_count"] == 1
        assert data_approve["succeeded"][0]["status"] == "approved"


def test_overtime_period_bulk_transition(tmp_path, monkeypatch):
    timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)
    conn = presensi._db_connect()
    conn.execute("UPDATE timesheets SET status = 'approved', locked_at = datetime('now') WHERE id = ?", (timesheet["id"],))
    conn.commit()
    conn.close()

    monkeypatch.setattr(presensi, "_current_user", lambda: actor)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {"id": actor.id, "role": actor.role, "email": actor.email}
            session["csrf_token"] = "test-csrf"

        headers = {"X-CSRF-Token": "test-csrf"}

        # Bulk LOCK
        resp_lock = client.post(
            "/api/overtime/periods/bulk-transition",
            json={"action": "LOCK", "timesheet_ids": [timesheet["id"]], "reason": "Bulk lock unit test"},
            headers=headers,
        )
        assert resp_lock.status_code == 200
        data_lock = resp_lock.get_json()["data"]
        assert data_lock["succeeded_count"] == 1
        assert data_lock["succeeded"][0]["status"] == "locked"

        # Verify timesheet list returns overtime_period_status == 'locked'
        resp_list = client.get("/api/timesheets", headers=headers)
        assert resp_list.status_code == 200
        matching = [item for item in resp_list.get_json()["data"] if item["id"] == timesheet["id"]]
        assert len(matching) == 1
        assert matching[0]["overtime_period_status"] == "locked"

        # Bulk REOPEN
        resp_reopen = client.post(
            "/api/overtime/periods/bulk-transition",
            json={"action": "REOPEN", "timesheet_ids": [timesheet["id"]], "reason": "Bulk reopen unit test"},
            headers=headers,
        )
        assert resp_reopen.status_code == 200
        data_reopen = resp_reopen.get_json()["data"]
        assert data_reopen["succeeded_count"] == 1
        assert data_reopen["succeeded"][0]["status"] == "open"


def test_timesheet_generate_cohort_endpoint(tmp_path, monkeypatch):
    timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)
    monkeypatch.setattr(presensi, "_current_user", lambda: actor)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {"id": actor.id, "role": actor.role, "email": actor.email}
            session["csrf_token"] = "test-csrf"

        headers = {"X-CSRF-Token": "test-csrf"}

        resp = client.post(
            "/api/timesheets/generate-cohort",
            json={
                "site_id": timesheet["site_id"],
                "period_start": timesheet["period_start"],
                "period_end": timesheet["period_end"],
            },
            headers=headers,
        )
        assert resp.status_code == 200
        data = resp.get_json()["data"]
        assert data["site_id"] == timesheet["site_id"]
        assert "site_name" in data
        assert isinstance(data["results"], list)





