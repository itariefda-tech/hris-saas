import re

import pytest

import app as presensi
from tests.test_shift_employee_canonical_r1b import r1b_db
from tests.test_shift_rotation_preview_rcr2 import _apply_schema, _setup_rotation
from tests.test_shift_rotation_routes_rcr3a import _app, _enable_http_actor, _login


def _client_admin(client_id=91100):
    return presensi.User(
        id=91400,
        email="r1b.alice@test.local",
        role="client_admin",
        name="RCR4A Client Admin",
        tenant_id=91000,
        client_id=client_id,
        site_id=91200,
        tier="enterprise",
    )


def _add_second_client_scope():
    conn = presensi._db_connect()
    now = presensi._now_ts()
    try:
        conn.execute(
            """
            INSERT INTO clients (
                id, tenant_id, name, status, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, is_active, created_at
            ) VALUES (91101, 91000, 'RCR4A Client Foreign', 'ACTIVE', '-',
                      'foreign@test.local', '0800', 'PIC', 'Manager', '0800', 1, ?)
            """,
            (now,),
        )
        conn.execute(
            """
            INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at)
            VALUES (91201, 91000, 91101, 'RCR4A Site Foreign', 'Asia/Jakarta', 1, ?)
            """,
            (now,),
        )
        conn.commit()
    finally:
        conn.close()


def test_rcr4a_client_admin_enters_only_rotation_admin_and_uses_schedule_permission(r1b_db):
    _apply_schema()
    _enable_http_actor()
    conn = presensi._db_connect()
    try:
        conn.execute("UPDATE users SET role = 'client_admin' WHERE id = 91400")
        conn.commit()
    finally:
        conn.close()

    assert presensi._permission_for_admin_endpoint("admin.rosters") == "manage_schedule"
    assert presensi._permission_for_admin_endpoint(
        "admin.roster_rotation_apply"
    ) == "manage_schedule"

    flask_app = _app()
    with flask_app.test_client() as client:
        _login(client, role="client_admin")
        rotation = client.get("/dashboard/admin/rosters?roster_tab=rotation")
        daily = client.get("/dashboard/admin/rosters?roster_tab=daily")
        assignments = client.get("/dashboard/admin/assignments")

    assert rotation.status_code == 200
    rotation_html = rotation.get_data(as_text=True)
    assert '>Matriks Roster</a>' in rotation_html
    assert 'data-roster-group-setup' not in rotation_html
    assert ">Add Roster</a>" in rotation_html
    assert 'data-roster-form' not in rotation_html
    assert 'aria-label="Work Schedule Workspace Tabs"' not in rotation_html
    assert 'aria-label="Roster Group Child Tabs"' not in rotation_html
    assert re.search(r"<[^>]+data-roster-lock(?:\s|>)", rotation_html) is None
    assert daily.status_code == 302
    assert "/dashboard/pegawai" in daily.headers["Location"]
    assert assignments.status_code == 302
    assert "/dashboard/pegawai" in assignments.headers["Location"]


def test_rcr4a_client_admin_scope_is_enforced_for_objects_context_and_batches(r1b_db):
    setup = _setup_rotation(date_to="2026-09-02")
    _add_second_client_scope()
    foreign_template = presensi._create_shift_rotation_template(
        tenant_id=91000,
        client_id=91101,
        site_id=91201,
        name="Foreign client template",
        code="RCR4A-FOREIGN",
        cycle_length_days=2,
        effective_from="2026-09-01",
        actor=presensi.User(
            id=91400,
            email="r1b.alice@test.local",
            role="hr_superadmin",
            tenant_id=91000,
        ),
    )
    actor = _client_admin()

    context = presensi._shift_rotation_ui_context(actor)
    assert {row["id"] for row in context["templates"]} == {setup["template_id"]}
    assert {row["client_id"] for row in context["crews"]} == {91100}
    assert {row["client_id"] for row in context["assignment_options"]} == {91100}

    with pytest.raises(ValueError, match="Client scope"):
        presensi._set_shift_rotation_template_days(
            foreign_template,
            [91500, 91501],
            actor,
        )
    with pytest.raises(ValueError, match="Client scope"):
        presensi._shift_rotation_create_dry_run(
            {
                "template_id": foreign_template,
                "date_from": "2026-09-01",
                "date_to": "2026-09-02",
                "work_mode_policy_id": 1,
            },
            actor,
        )

    own_preview = presensi._shift_rotation_create_dry_run(setup["request"], actor)
    assert presensi._shift_rotation_get_batch(own_preview["batch_key"], actor)
    hr_preview = presensi._shift_rotation_create_dry_run(
        setup["request"],
        presensi.User(
            id=91400,
            email="r1b.alice@test.local",
            role="hr_superadmin",
            tenant_id=91000,
        ),
    )
    assert presensi._shift_rotation_get_batch(hr_preview["batch_key"], actor) is None


def _scenario_source():
    return {
        "template": {
            "id": 10,
            "tenant_id": 1,
            "cycle_length_days": 3,
            "effective_from": "2026-09-01",
            "effective_to": None,
        },
        "template_days": [
            {"day_index": 0, "shift_id": 1},
            {"day_index": 1, "shift_id": 2},
            {"day_index": 2, "shift_id": 3},
        ],
        "shifts": [
            {"id": 1, "name": "Day", "is_overnight": 0, "is_off_day": 0},
            {"id": 2, "name": "Night", "is_overnight": 1, "is_off_day": 0},
            {"id": 3, "name": "Off Day", "is_overnight": 0, "is_off_day": 1},
        ],
        "crews": [
            {"id": 101, "name": "Old Site", "client_id": 20, "site_id": 30,
             "phase_offset_days": 0, "effective_from": "2026-09-01", "effective_to": "2026-09-02"},
            {"id": 102, "name": "New Site", "client_id": 20, "site_id": 31,
             "phase_offset_days": 0, "effective_from": "2026-09-03", "effective_to": None},
        ],
        "memberships": [
            {"id": 201, "crew_id": 101, "employee_id": 300, "assignment_id": 401,
             "effective_from": "2026-09-01", "effective_to": "2026-09-02"},
            {"id": 202, "crew_id": 102, "employee_id": 300, "assignment_id": 402,
             "effective_from": "2026-09-03", "effective_to": None},
        ],
        "employees": [{"id": 300, "name": "Transferred Employee"}],
        "identities": [{"employee_id": 300, "employee_user_id": 500, "error": None}],
        "assignments": [
            {"id": 401, "employee_id": 300, "effective_employee_id": 300,
             "tenant_id": 1, "effective_client_id": 20, "site_id": 30,
             "status": "ACTIVE", "start_date": "2026-09-01", "end_date": "2026-09-02"},
            {"id": 402, "employee_id": 300, "effective_employee_id": 300,
             "tenant_id": 1, "effective_client_id": 20, "site_id": 31,
             "status": "ACTIVE", "start_date": "2026-09-03", "end_date": None},
        ],
        "work_mode_policy": {"policy_id": 1, "version_id": 1, "key": "ONSITE", "snapshot": {}},
        "existing_rosters": [],
    }


def test_rcr4a_effective_transfer_overnight_and_explicit_off_day_contract():
    request = {
        "tenant_id": 1,
        "client_scope_id": 20,
        "template_id": 10,
        "crew_ids": [101, 102],
        "date_from": "2026-09-01",
        "date_to": "2026-09-03",
        "work_mode_policy_id": 1,
        "notes": None,
    }
    plan = presensi._shift_rotation_plan(request, _scenario_source())

    assert plan["status"] == "dry_run_completed"
    assert [(row["roster_date"], row["assignment_id"], row["site_id"], row["shift_id"])
            for row in plan["rows"]] == [
        ("2026-09-01", 401, 30, 1),
        ("2026-09-02", 401, 30, 2),
        ("2026-09-03", 402, 31, 3),
    ]
    assert len({(row["employee_id"], row["roster_date"]) for row in plan["rows"]}) == 3
    assert plan["rows"][1]["payload"]["roster_date"] == "2026-09-02"
    assert plan["rows"][2]["payload"]["shift_id"] == 3


def test_rcr4a_roster_lock_remains_non_overwrite_contract(r1b_db):
    setup = _setup_rotation(date_to="2026-09-02")
    roster_id = presensi._upsert_employee_roster(
        {
            "tenant_id": 91000,
            "employee_id": 91300,
            "assignment_id": 91600,
            "client_id": 91100,
            "site_id": 91200,
            "roster_date": "2026-09-01",
            "shift_id": 91501,
            "work_mode_policy_id": 1,
            "work_mode": "ONSITE",
            "status": "scheduled",
            "source": "manual",
        },
        presensi.User(id=91400, email="hr@test.local", role="hr_superadmin", tenant_id=91000),
    )
    conn = presensi._db_connect()
    try:
        conn.execute("UPDATE employee_rosters SET locked_at = ? WHERE id = ?", (presensi._now_ts(), roster_id))
        conn.commit()
    finally:
        conn.close()

    preview = presensi._shift_rotation_create_dry_run(
        setup["request"],
        presensi.User(id=91400, email="hr@test.local", role="hr_superadmin", tenant_id=91000),
    )
    assert preview["summary"]["locked_preserved"] == 1
    applied = presensi._shift_rotation_apply_batch(
        preview["batch_key"], preview["source_checksum"],
        presensi.User(id=91400, email="hr@test.local", role="hr_superadmin", tenant_id=91000),
    )
    assert applied["processed"] == 1
    conn = presensi._db_connect()
    try:
        locked = conn.execute("SELECT shift_id, source, locked_at FROM employee_rosters WHERE id = ?", (roster_id,)).fetchone()
    finally:
        conn.close()
    assert locked["shift_id"] == 91501
    assert locked["source"] == "manual"
    assert locked["locked_at"]
