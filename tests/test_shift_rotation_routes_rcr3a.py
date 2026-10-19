import inspect
from urllib.parse import parse_qs, urlparse

import pytest
from werkzeug.datastructures import MultiDict

import app as presensi
from tests.test_shift_employee_canonical_r1b import r1b_db
from tests.test_shift_rotation_preview_rcr2 import _apply_schema, _setup_rotation


RCR3A_ENDPOINTS = {
    "admin.roster_rotation_template_create",
    "admin.roster_rotation_template_days",
    "admin.roster_rotation_template_activate",
    "admin.roster_rotation_template_version",
    "admin.roster_rotation_template_archive",
    "admin.roster_rotation_crew_create",
    "admin.roster_rotation_membership_create",
    "admin.roster_rotation_membership_end",
    "admin.roster_rotation_membership_update",
    "admin.roster_rotation_membership_delete",
    "admin.roster_rotation_preview",
    "admin.roster_rotation_apply",
    "admin.roster_rotation_bulk_preview",
    "admin.roster_rotation_bulk_apply",
}


def _enable_http_actor(*, user_id=91400, tenant_id=91000):
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            UPDATE users
            SET role = 'hr_superadmin', tier = 'enterprise'
            WHERE id = ?
            """,
            (user_id,),
        )
        conn.execute(
            """
            INSERT OR REPLACE INTO tenant_settings (
                tenant_id, timezone, locale, attendance_policy_json,
                payroll_policy_json, api_policy_json, module_preferences_json,
                company_profile_required, company_profile_completed,
                company_profile_completed_at, created_at, updated_at
            ) VALUES (
                ?, 'Asia/Jakarta', 'id-ID', '{}', '{}', '{}', '{}',
                0, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
            )
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()


def _login(client, *, user_id=91400, tenant_id=91000, role="hr_superadmin"):
    with client.session_transaction() as session:
        session["user"] = {
            "id": user_id,
            "email": f"rcr3a-{user_id}@test.local",
            "role": role,
            "name": "RCR3A Actor",
            "tier": "enterprise",
            "tenant_id": tenant_id,
        }
        session["csrf_token"] = "csrf-rcr3a"


def _app():
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    return flask_app


def test_rcr3a_all_mutations_have_permission_module_and_post_only_contract(r1b_db):
    flask_app = _app()
    rules = {rule.endpoint: rule for rule in flask_app.url_map.iter_rules()}

    assert presensi._permission_for_admin_endpoint("admin.rosters_bulk_apply") == "manage_project"
    assert presensi._admin_endpoint_menu_key("admin.rosters_bulk_apply") == "rosters"
    for endpoint in RCR3A_ENDPOINTS:
        assert presensi._permission_for_admin_endpoint(endpoint) == "manage_schedule"
        assert presensi._admin_endpoint_menu_key(endpoint) == "rosters"
        assert endpoint in rules
        assert rules[endpoint].methods == {"OPTIONS", "POST"}


def test_rcr3a_routes_are_thin_service_adapters_without_route_sql(r1b_db):
    flask_app = _app()
    for endpoint in RCR3A_ENDPOINTS:
        source = inspect.getsource(flask_app.view_functions[endpoint])
        assert "_db_connect" not in source
        assert ".execute(" not in source
        assert "SELECT " not in source
        assert "INSERT " not in source
        assert "UPDATE " not in source


def test_rcr3a_global_csrf_blocks_mutation_before_service(r1b_db, monkeypatch):
    _enable_http_actor()
    flask_app = _app()
    called = False

    def forbidden_service(*args, **kwargs):
        nonlocal called
        called = True
        raise AssertionError("service must not run without CSRF")

    monkeypatch.setattr(presensi, "_shift_rotation_template_from_form", forbidden_service)
    with flask_app.test_client() as client:
        _login(client)
        response = client.post(
            "/dashboard/admin/rosters/rotations/templates/create",
            data={"name": "Blocked"},
        )

    assert response.status_code == 403
    assert called is False


def test_rcr3a_non_admin_role_cannot_reach_service(r1b_db, monkeypatch):
    flask_app = _app()
    called = False

    def forbidden_service(*args, **kwargs):
        nonlocal called
        called = True
        raise AssertionError("service must not run for employee role")

    monkeypatch.setattr(presensi, "_shift_rotation_template_from_form", forbidden_service)
    with flask_app.test_client() as client:
        _login(client, role="employee")
        response = client.post(
            "/dashboard/admin/rosters/rotations/templates/create",
            data={"csrf_token": "csrf-rcr3a", "name": "Blocked"},
        )

    assert response.status_code == 302
    assert "/dashboard/pegawai" in response.headers["Location"]
    assert called is False


def test_rcr3a_template_route_uses_session_tenant_and_preserves_duplicate_day_order(r1b_db):
    _apply_schema()
    _enable_http_actor()
    flask_app = _app()
    with flask_app.test_client() as client:
        _login(client)
        response = client.post(
            "/dashboard/admin/rosters/rotations/templates/create",
            data={
                "csrf_token": "csrf-rcr3a",
                "tenant_id": "92000",
                "client_id": "91100",
                "site_id": "91200",
                "name": "RCR3A Template",
                "code": "RCR3A",
                "cycle_length_days": "4",
                "effective_from": "2026-09-01",
                "default_work_mode_policy_id": "1",
            },
        )
        assert response.status_code == 302

        conn = presensi._db_connect()
        try:
            template = conn.execute(
                "SELECT id, tenant_id FROM shift_rotation_templates WHERE code = 'RCR3A'"
            ).fetchone()
        finally:
            conn.close()
        assert template["tenant_id"] == 91000

        response = client.post(
            f"/dashboard/admin/rosters/rotations/templates/{template['id']}/days",
            data=MultiDict(
                [
                    ("csrf_token", "csrf-rcr3a"),
                    ("shift_ids", "91500"),
                    ("shift_ids", "91500"),
                    ("shift_ids", "91501"),
                    ("shift_ids", "91501"),
                ]
            ),
        )
        assert response.status_code == 302

    conn = presensi._db_connect()
    try:
        day_ids = [
            row["shift_id"]
            for row in conn.execute(
                "SELECT shift_id FROM shift_rotation_template_days WHERE template_id = ? ORDER BY day_index",
                (template["id"],),
            ).fetchall()
        ]
    finally:
        conn.close()
    assert day_ids == [91500, 91500, 91501, 91501]


def test_rcr3a_foreign_tenant_cannot_activate_template(r1b_db):
    setup = _setup_rotation()
    _enable_http_actor(user_id=92400, tenant_id=92000)
    flask_app = _app()
    with flask_app.test_client() as client:
        _login(client, user_id=92400, tenant_id=92000)
        response = client.post(
            f"/dashboard/admin/rosters/rotations/templates/{setup['template_id']}/archive",
            data={"csrf_token": "csrf-rcr3a"},
        )
        assert response.status_code == 302

    conn = presensi._db_connect()
    try:
        status = conn.execute(
            "SELECT status FROM shift_rotation_templates WHERE id = ?",
            (setup["template_id"],),
        ).fetchone()["status"]
    finally:
        conn.close()
    assert status == "active"


def test_rcr3a_preview_and_apply_routes_delegate_to_rcr2_services(r1b_db):
    setup = _setup_rotation(date_to="2026-09-02")
    _enable_http_actor()
    flask_app = _app()
    with flask_app.test_client() as client:
        _login(client)
        preview_response = client.post(
            "/dashboard/admin/rosters/rotations/preview",
            data=MultiDict(
                [
                    ("csrf_token", "csrf-rcr3a"),
                    ("template_id", str(setup["template_id"])),
                    ("crew_ids", str(setup["crew_id"])),
                    ("date_from", "2026-09-01"),
                    ("date_to", "2026-09-02"),
                    ("work_mode_policy_id", "1"),
                ]
            ),
        )
        assert preview_response.status_code == 302
        batch_key = parse_qs(urlparse(preview_response.headers["Location"]).query)["batch_key"][0]
        batch = presensi._shift_rotation_get_batch(batch_key, presensi._current_user())
        assert batch["status"] == "dry_run_completed"

        apply_response = client.post(
            "/dashboard/admin/rosters/rotations/apply",
            data={
                "csrf_token": "csrf-rcr3a",
                "batch_key": batch_key,
                "source_checksum": batch["source_checksum"],
            },
        )
        assert apply_response.status_code == 302

    conn = presensi._db_connect()
    try:
        count = conn.execute(
            "SELECT COUNT(*) FROM employee_rosters WHERE source_reference = ?",
            (batch_key,),
        ).fetchone()[0]
    finally:
        conn.close()
    assert count == 2
