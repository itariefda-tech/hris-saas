import app as presensi
from tests.test_leave_policy_toggle import _prepare_leave_db


def _authenticated_client(tmp_path, monkeypatch):
    actor, employee = _prepare_leave_db(tmp_path, monkeypatch)
    monkeypatch.setattr(
        presensi,
        "_company_profile_onboarding_gate_denial",
        lambda *_args, **_kwargs: None,
    )
    current_user = {"user": actor}
    monkeypatch.setattr(presensi, "_current_user", lambda: current_user["user"])
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    client = flask_app.test_client()
    with client.session_transaction() as session:
        session["user"] = {
            "id": actor.id,
            "role": actor.role,
            "email": actor.email,
        }
        session["csrf_token"] = "csrf-test"
    return actor, employee, current_user, client


def test_phase3_canonical_writer_endpoint_uses_revision_and_effective_read(tmp_path, monkeypatch):
    actor, _employee, _current_user, client = _authenticated_client(tmp_path, monkeypatch)
    headers = {"X-CSRF-Token": "csrf-test"}

    created = client.post(
        "/api/admin/employee-capabilities/settings",
        json={
            "scope_type": "TENANT",
            "effective_from": "2026-01-01",
            "capabilities": {
                "attendance.break_time": False,
                "leave.request": True,
            },
        },
        headers=headers,
    )
    assert created.status_code == 200
    setting = created.get_json()["data"]["setting"]
    assert setting["tenant_id"] == actor.tenant_id
    assert setting["revision"] == 1
    assert setting["capabilities"]["attendance.break_time"] is False

    effective = client.get(
        "/api/admin/employee-capabilities/effective?scope_type=TENANT&date=2026-09-25"
    )
    assert effective.status_code == 200
    effective_data = effective.get_json()["data"]
    assert effective_data["capabilities"]["attendance.break_time"]["enabled"] is False
    assert effective_data["capabilities"]["attendance.break_time"]["source"] == "tenant_setting"
    assert effective_data["revision"] == 1

    updated = client.post(
        "/api/admin/employee-capabilities/settings",
        json={
            "setting_id": setting["id"],
            "expected_revision": 1,
            "scope_type": "TENANT",
            "effective_from": "2026-01-01",
            "capabilities": {"attendance.break_time": True},
        },
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.get_json()["data"]["setting"]["revision"] == 2

    stale = client.post(
        "/api/admin/employee-capabilities/settings",
        json={
            "setting_id": setting["id"],
            "expected_revision": 1,
            "scope_type": "TENANT",
            "effective_from": "2026-01-01",
            "capabilities": {"attendance.break_time": False},
        },
        headers=headers,
    )
    assert stale.status_code == 409
    assert stale.get_json()["code"] == "CAPABILITY_STALE_REVISION"
    assert stale.get_json()["current_revision"] == 2


def test_phase3_canonical_save_creates_history_and_supersedes_prior_set(tmp_path, monkeypatch):
    _actor, _employee, _current_user, client = _authenticated_client(tmp_path, monkeypatch)
    headers = {"X-CSRF-Token": "csrf-test"}

    created = client.post(
        "/api/admin/employee-capabilities/settings",
        json={
            "scope_type": "TENANT",
            "effective_from": "2026-01-01",
            "effective_to": "2026-12-31",
            "capabilities": {"leave.request": True, "leave.annual": True},
        },
        headers=headers,
    )
    assert created.status_code == 200
    original = created.get_json()["data"]["setting"]

    saved = client.post(
        "/api/admin/employee-capabilities/settings",
        json={
            "setting_id": original["id"],
            "expected_revision": original["revision"],
            "scope_type": "TENANT",
            "effective_from": "2026-09-25",
            "capabilities": {"leave.request": False},
        },
        headers=headers,
    )
    assert saved.status_code == 200
    replacement = saved.get_json()["data"]["setting"]
    assert replacement["id"] != original["id"]
    assert replacement["revision"] == 2
    assert replacement["capabilities"]["leave.annual"] is True

    history = client.get("/api/admin/employee-capabilities/history?scope_type=TENANT")
    assert history.status_code == 200
    history_rows = history.get_json()["data"]["items"]
    assert [row["id"] for row in history_rows[:2]] == [replacement["id"], original["id"]]
    assert history_rows[0]["status"] == "effective"
    assert history_rows[1]["status"] == "superseded"
    assert history_rows[1]["superseded_by_setting_id"] == replacement["id"]
    assert history_rows[1]["effective_to"] == "2026-09-24"

    effective = client.get(
        "/api/admin/employee-capabilities/effective?scope_type=TENANT&date=2026-09-25"
    )
    assert effective.status_code == 200
    capabilities = effective.get_json()["data"]["capabilities"]
    assert capabilities["leave.request"]["enabled"] is False
    assert capabilities["leave.annual"]["enabled"] is False
    assert capabilities["leave.annual"]["reason"] == "disabled_by_leave_request"
    assert capabilities["leave.annual"]["blocked_by"] == "leave.request"


def test_phase3_canonical_writer_rejects_foreign_tenant_scope(tmp_path, monkeypatch):
    _actor, _employee, _current_user, client = _authenticated_client(tmp_path, monkeypatch)
    response = client.post(
        "/api/admin/employee-capabilities/settings",
        json={
            "tenant_id": 999999,
            "scope_type": "TENANT",
            "effective_from": "2026-01-01",
            "capabilities": {"leave.request": False},
        },
        headers={"X-CSRF-Token": "csrf-test"},
    )
    assert response.status_code == 403


def test_phase3_position_scope_persists_and_applies_to_employee_position(tmp_path, monkeypatch):
    actor, _employee, _current_user, client = _authenticated_client(tmp_path, monkeypatch)
    conn = presensi._db_connect()
    try:
        position_id = conn.execute(
            """
            INSERT INTO positions (
                tenant_id, position_code, name, status, is_active, sort_order, created_at
            ) VALUES (?, 'SECURITY-OFFICER', 'Security Officer', 'ACTIVE', 1, 1, ?)
            """,
            (actor.tenant_id, presensi._now_ts()),
        ).lastrowid
        conn.execute(
            "UPDATE assignments SET position_id = ? WHERE employee_id = 50500",
            (position_id,),
        )
        conn.commit()
    finally:
        conn.close()

    created = client.post(
        "/api/admin/employee-capabilities/settings",
        json={
            "scope_type": "POSITION",
            "position_id": position_id,
            "effective_from": "2026-01-01",
            "capabilities": {"attendance.break_time": False},
        },
        headers={"X-CSRF-Token": "csrf-test"},
    )
    assert created.status_code == 200
    setting = created.get_json()["data"]["setting"]
    assert setting["scope_type"] == "POSITION"
    assert setting["position_id"] == position_id
    assert setting["employee_id"] is None

    effective = client.get(
        "/api/admin/employee-capabilities/effective"
        f"?scope_type=POSITION&position_id={position_id}&date=2026-07-18"
    )
    assert effective.status_code == 200
    decision = effective.get_json()["data"]["capabilities"]["attendance.break_time"]
    assert decision["source"] == "position_setting"
    assert decision["enabled"] is False

    conn = presensi._db_connect()
    try:
        employee_result = presensi._resolve_employee_capabilities_shadow(
            conn,
            tenant_id=actor.tenant_id,
            client_id=50200,
            site_id=50300,
            employee_id=50500,
            as_of_date="2026-07-18",
            compatibility_values={"attendance.break_time": True},
        )
    finally:
        conn.close()
    inherited = employee_result["capabilities"]["attendance.break_time"]
    assert inherited["source"] == "position_setting"
    assert inherited["enabled"] is False


def test_phase3_legacy_leave_writer_delegates_availability_and_keeps_regulation_owner(tmp_path, monkeypatch):
    actor, _employee, _current_user, client = _authenticated_client(tmp_path, monkeypatch)
    response = client.post(
        "/dashboard/admin/policies/leave-policy/save",
        data={
            "csrf_token": "csrf-test",
            "name": "Delegated Leave",
            "scope_type": "SITE",
            "client_id": "50200",
            "site_id": "50300",
            "effective_from": "2026-01-01",
            "enable_leave_request": "1",
            "annual_enabled": "0",
            "sick_enabled": "1",
            "permission_enabled": "1",
            "special_enabled": "1",
            "unpaid_enabled": "1",
            "status": "active",
        },
        headers={"X-CSRF-Token": "csrf-test"},
    )
    assert response.status_code == 302

    conn = presensi._db_connect()
    try:
        leave_policy = conn.execute(
            "SELECT * FROM employee_capability_leave_rules WHERE tenant_id = ? ORDER BY id DESC LIMIT 1",
            (actor.tenant_id,),
        ).fetchone()
        assert leave_policy is not None
        assert leave_policy["annual_enabled"] == 0
        setting = conn.execute(
            """
            SELECT * FROM employee_capability_settings
            WHERE tenant_id = ? AND source_type = 'leave_policy' AND source_id = ?
            """,
            (actor.tenant_id, leave_policy["id"]),
        ).fetchone()
        assert setting is not None
        annual = conn.execute(
            """
            SELECT enabled FROM employee_capability_values
            WHERE setting_id = ? AND capability_key = 'leave.annual'
            """,
            (setting["id"],),
        ).fetchone()
        assert annual["enabled"] == 0
        audit = conn.execute(
            """
            SELECT action, details_json FROM audit_logs
            WHERE entity_type = 'employee_capability_setting' AND entity_id = ?
            ORDER BY id DESC LIMIT 1
            """,
            (setting["id"],),
        ).fetchone()
        assert audit is not None
        assert audit["action"] == "COMPATIBILITY_WRITE"
        assert "legacy_leave_policy" in audit["details_json"]
    finally:
        conn.close()


def test_phase3_legacy_attendance_writer_delegates_only_availability(tmp_path, monkeypatch):
    actor, _employee, _current_user, client = _authenticated_client(tmp_path, monkeypatch)
    response = client.post(
        "/dashboard/admin/policies/create",
        data={
            "csrf_token": "csrf-test",
            "scope_type": "SITE",
            "client_id": "50200",
            "site_id": "50300",
            "effective_from": "2026-01-01",
            "allow_gps": "0",
            "require_selfie": "0",
            "allow_qr": "1",
            "auto_checkout": "0",
            "strict_proof_required": "1",
        },
        headers={"X-CSRF-Token": "csrf-test"},
    )
    assert response.status_code == 302

    conn = presensi._db_connect()
    try:
        policy = conn.execute(
            "SELECT * FROM employee_capability_attendance_rules WHERE tenant_id = ? ORDER BY id DESC LIMIT 1",
            (actor.tenant_id,),
        ).fetchone()
        assert policy is not None
        assert policy["strict_proof_required"] == 1
        setting = conn.execute(
            """
            SELECT * FROM employee_capability_settings
            WHERE tenant_id = ? AND source_type = 'attendance_policy' AND source_id = ?
            """,
            (actor.tenant_id, policy["id"]),
        ).fetchone()
        assert setting is not None
        values = {
            row["capability_key"]: bool(row["enabled"])
            for row in conn.execute(
                "SELECT capability_key, enabled FROM employee_capability_values WHERE setting_id = ?",
                (setting["id"],),
            ).fetchall()
        }
        assert values["attendance.gps"] is False
        assert values["attendance.qr"] is True
        assert "strict_proof_required" not in values
    finally:
        conn.close()


def test_phase3_break_schedule_legacy_writer_delegates_break_capability(tmp_path, monkeypatch):
    actor, _employee, _current_user, _client = _authenticated_client(tmp_path, monkeypatch)
    schedule = presensi._create_break_schedule(
        {
            "scope_type": "SITE",
            "client_id": 50200,
            "site_id": 50300,
            "name": "Optional Break",
            "break_type": "event_based",
            "break_minutes": 30,
            "break_paid": 0,
            "effective_from": "2026-01-01",
            "status": "active",
        },
        actor,
    )
    conn = presensi._db_connect()
    try:
        setting = conn.execute(
            """
            SELECT * FROM employee_capability_settings
            WHERE tenant_id = ? AND source_type = 'break_schedule' AND source_id = ?
            """,
            (actor.tenant_id, schedule["id"]),
        ).fetchone()
        assert setting is not None
        value = conn.execute(
            """
            SELECT enabled FROM employee_capability_values
            WHERE setting_id = ? AND capability_key = 'attendance.break_time'
            """,
            (setting["id"],),
        ).fetchone()
        assert value["enabled"] == 1
    finally:
        conn.close()
