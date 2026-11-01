import json

import pytest

import app as presensi
from tests.test_shift_employee_canonical_r1b import r1b_db


def _actor_a():
    return presensi.User(
        id=91400,
        email="r1b.alice@test.local",
        role="hr_superadmin",
        name="RCR1 HR A",
        tenant_id=91000,
        tier="enterprise",
    )


def _actor_b():
    return presensi.User(
        id=92400,
        email="r1b.tenant-b@test.local",
        role="hr_superadmin",
        name="RCR1 HR B",
        tenant_id=92000,
        tier="enterprise",
    )


def _apply_schema():
    conn = presensi._db_connect()
    try:
        preflight = presensi._shift_rotation_migration_preflight_with_conn(conn)
        return presensi._shift_rotation_apply_migration_with_conn(
            conn,
            apply_changes=True,
            expected_source_checksum=preflight["source_checksum"],
        )
    finally:
        conn.close()


def _active_template():
    template_id = presensi._create_shift_rotation_template(
        tenant_id=91000,
        client_id=91100,
        site_id=91200,
        name="3 Shift 4 Regu",
        code="RCR1-3S4R",
        cycle_length_days=8,
        effective_from="2026-07-01",
        actor=_actor_a(),
    )
    pattern = [91500, 91500, 91501, 91501, 91500, 91500, 91501, 91501]
    presensi._set_shift_rotation_template_days(template_id, pattern, _actor_a())
    presensi._activate_shift_rotation_template(template_id, _actor_a())
    return template_id, pattern


def test_rcr1_cli_exposes_side_effect_free_preflight(r1b_db):
    flask_app = presensi.create_app()
    result = flask_app.test_cli_runner().invoke(
        args=["shift-rotation-schema-migrate", "--json-output"]
    )

    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload["migration_key"] == presensi.SHIFT_ROTATION_MIGRATION_KEY
    assert payload["rehearsed"] is True
    assert payload["applied"] is False

    conn = presensi._db_connect()
    try:
        assert all(
            not presensi._table_exists(conn, table_name)
            for table_name in presensi.SHIFT_ROTATION_DOMAIN_TABLES
        )
    finally:
        conn.close()


def test_rcr1_migration_rehearsal_checksum_apply_and_zero_use_rollback(r1b_db):
    conn = presensi._db_connect()
    try:
        before = presensi._shift_rotation_migration_preflight_with_conn(conn)
        rehearsal = presensi._shift_rotation_apply_migration_with_conn(conn)

        assert before["ready"] is True
        assert rehearsal["rehearsed"] is True
        assert rehearsal["applied"] is False
        assert all(
            not presensi._table_exists(conn, table_name)
            for table_name in presensi.SHIFT_ROTATION_DOMAIN_TABLES
        )

        with pytest.raises(ValueError, match="checksum preflight"):
            presensi._shift_rotation_apply_migration_with_conn(
                conn,
                apply_changes=True,
                expected_source_checksum="wrong",
            )

        applied = presensi._shift_rotation_apply_migration_with_conn(
            conn,
            apply_changes=True,
            expected_source_checksum=before["source_checksum"],
        )
        replay = presensi._shift_rotation_apply_migration_with_conn(
            conn,
            apply_changes=True,
            expected_source_checksum=before["source_checksum"],
        )

        assert applied["applied"] is True
        assert applied["idempotent_replay"] is False
        assert applied["foreign_key_violations"] == []
        assert replay["idempotent_replay"] is True
        assert all(
            presensi._table_exists(conn, table_name)
            for table_name in presensi.SHIFT_ROTATION_DOMAIN_TABLES
        )
        assert "operation_type" in presensi._table_columns(
            conn, "shift_r1g_bulk_batches"
        )
        ledger = conn.execute(
            """
            SELECT status, source_checksum, schema_before_json, schema_after_json
            FROM shift_rotation_schema_migrations
            WHERE migration_key = ?
            """,
            (presensi.SHIFT_ROTATION_MIGRATION_KEY,),
        ).fetchone()
        assert ledger["status"] == "applied"
        assert ledger["source_checksum"] == before["source_checksum"]
        assert json.loads(ledger["schema_before_json"])["tables"]
        assert json.loads(ledger["schema_after_json"])["tables"]

        rollback = presensi._shift_rotation_rollback_with_conn(conn)
        assert rollback["rolled_back"] is True
        assert rollback["operation_type_preserved"] is True
        assert rollback["foreign_key_violations"] == []
        assert all(
            not presensi._table_exists(conn, table_name)
            for table_name in presensi.SHIFT_ROTATION_DOMAIN_TABLES
        )
        ledger_after = conn.execute(
            """
            SELECT status, rolled_back_at
            FROM shift_rotation_schema_migrations
            WHERE migration_key = ?
            """,
            (presensi.SHIFT_ROTATION_MIGRATION_KEY,),
        ).fetchone()
        assert ledger_after["status"] == "rolled_back"
        assert ledger_after["rolled_back_at"]
    finally:
        conn.close()


def test_rcr1_template_slots_allow_duplicates_and_active_version_is_immutable(r1b_db):
    _apply_schema()
    template_id, pattern = _active_template()

    conn = presensi._db_connect()
    try:
        days = conn.execute(
            """
            SELECT day_index, shift_id
            FROM shift_rotation_template_days
            WHERE template_id = ?
            ORDER BY day_index
            """,
            (template_id,),
        ).fetchall()
        template = conn.execute(
            "SELECT status, version FROM shift_rotation_templates WHERE id = ?",
            (template_id,),
        ).fetchone()
    finally:
        conn.close()

    assert [row["day_index"] for row in days] == list(range(8))
    assert [row["shift_id"] for row in days] == pattern
    assert template["status"] == "active"
    assert template["version"] == 1

    with pytest.raises(ValueError, match="immutable"):
        presensi._set_shift_rotation_template_days(
            template_id,
            list(reversed(pattern)),
            _actor_a(),
        )

    version_two_id = presensi._version_shift_rotation_template(template_id, _actor_a())
    presensi._archive_shift_rotation_template(template_id, _actor_a())
    conn = presensi._db_connect()
    try:
        archived_source = conn.execute(
            "SELECT status FROM shift_rotation_templates WHERE id = ?",
            (template_id,),
        ).fetchone()
        version_two = conn.execute(
            """
            SELECT status, version, supersedes_template_id
            FROM shift_rotation_templates
            WHERE id = ?
            """,
            (version_two_id,),
        ).fetchone()
        copied = conn.execute(
            """
            SELECT shift_id
            FROM shift_rotation_template_days
            WHERE template_id = ?
            ORDER BY day_index
            """,
            (version_two_id,),
        ).fetchall()
        audit_actions = [
            row["action"]
            for row in conn.execute(
                """
                SELECT action
                FROM audit_logs
                WHERE entity_type = 'shift_rotation_template'
                ORDER BY id
                """
            ).fetchall()
        ]
    finally:
        conn.close()

    assert dict(version_two) == {
        "status": "draft",
        "version": 2,
        "supersedes_template_id": template_id,
    }
    assert archived_source["status"] == "archived"
    assert [row["shift_id"] for row in copied] == pattern
    assert audit_actions == ["CREATE", "ACTIVATE", "VERSION", "ARCHIVE"]


def test_rcr1_effective_membership_requires_assignment_and_blocks_overlap(r1b_db):
    _apply_schema()
    template_id, _ = _active_template()
    crew_one = presensi._create_shift_crew(
        tenant_id=91000,
        client_id=91100,
        site_id=91200,
        template_id=template_id,
        name="Regu I",
        code="REGU-I",
        phase_offset_days=0,
        effective_from="2026-07-01",
        actor=_actor_a(),
    )
    crew_two = presensi._create_shift_crew(
        tenant_id=91000,
        client_id=91100,
        site_id=91200,
        template_id=template_id,
        name="Regu II",
        code="REGU-II",
        phase_offset_days=2,
        effective_from="2026-07-01",
        actor=_actor_a(),
    )
    membership_id = presensi._add_shift_crew_membership(
        crew_id=crew_one,
        employee_id=91300,
        assignment_id=91600,
        role="leader",
        effective_from="2026-09-01",
        effective_to="2026-09-30",
        actor=_actor_a(),
    )

    with pytest.raises(ValueError, match="overlap"):
        presensi._add_shift_crew_membership(
            crew_id=crew_two,
            employee_id=91300,
            assignment_id=91600,
            role="member",
            effective_from="2026-09-15",
            effective_to="2026-10-15",
            actor=_actor_a(),
        )
    with pytest.raises(ValueError, match="periode Assignment"):
        presensi._add_shift_crew_membership(
            crew_id=crew_two,
            employee_id=91300,
            assignment_id=91600,
            role="member",
            effective_from="2026-06-01",
            effective_to="2026-06-30",
            actor=_actor_a(),
        )
    with pytest.raises(ValueError, match="tidak cocok dengan Employee"):
        presensi._add_shift_crew_membership(
            crew_id=crew_two,
            employee_id=91301,
            assignment_id=91600,
            role="member",
            effective_from="2026-10-01",
            effective_to="2026-10-31",
            actor=_actor_a(),
        )

    presensi._end_shift_crew_membership(
        membership_id,
        "2026-09-30",
        _actor_a(),
    )
    next_membership_id = presensi._add_shift_crew_membership(
        crew_id=crew_two,
        employee_id=91300,
        assignment_id=91600,
        role="member",
        effective_from="2026-10-01",
        effective_to="2026-10-31",
        actor=_actor_a(),
    )

    conn = presensi._db_connect()
    try:
        membership = conn.execute(
            """
            SELECT tenant_id, crew_id, employee_id, assignment_id, role,
                   effective_from, effective_to, status
            FROM shift_crew_memberships
            WHERE id = ?
            """,
            (membership_id,),
        ).fetchone()
        next_membership = conn.execute(
            """
            SELECT crew_id, effective_from, effective_to, status
            FROM shift_crew_memberships
            WHERE id = ?
            """,
            (next_membership_id,),
        ).fetchone()
        with pytest.raises(ValueError, match="sudah memiliki data"):
            presensi._shift_rotation_rollback_with_conn(conn)
    finally:
        conn.close()

    assert dict(membership) == {
        "tenant_id": 91000,
        "crew_id": crew_one,
        "employee_id": 91300,
        "assignment_id": 91600,
        "role": "leader",
        "effective_from": "2026-09-01",
        "effective_to": "2026-09-30",
        "status": "ended",
    }
    assert dict(next_membership) == {
        "crew_id": crew_two,
        "effective_from": "2026-10-01",
        "effective_to": "2026-10-31",
        "status": "active",
    }


def test_rcr1_crew_edit_and_unused_membership_delete_are_tenant_safe(r1b_db):
    _apply_schema()
    template_id, _ = _active_template()
    editable_crew = presensi._create_shift_crew(
        tenant_id=91000,
        client_id=91100,
        site_id=91200,
        template_id=template_id,
        name="Regu Typo",
        code="REGU-TYPO",
        phase_offset_days=1,
        effective_from="2026-09-01",
        actor=_actor_a(),
    )
    removable_crew = presensi._create_shift_crew(
        tenant_id=91000,
        client_id=91100,
        site_id=91200,
        template_id=template_id,
        name="Regu Zero Use",
        code="REGU-ZERO",
        phase_offset_days=2,
        effective_from="2026-09-01",
        actor=_actor_a(),
    )

    presensi._update_shift_crew_identity(
        editable_crew,
        name="Regu III",
        code="REGU-III",
        actor=_actor_a(),
    )
    with pytest.raises(ValueError, match="scope tenant"):
        presensi._update_shift_crew_identity(
            editable_crew,
            name="Foreign Edit",
            code="FOREIGN-EDIT",
            actor=_actor_b(),
        )
    with pytest.raises(ValueError, match="sudah digunakan"):
        presensi._update_shift_crew_identity(
            removable_crew,
            name="Duplicate Code",
            code="REGU-III",
            actor=_actor_a(),
        )

    presensi._delete_unused_shift_crew(removable_crew, _actor_a())
    membership_id = presensi._add_shift_crew_membership(
        crew_id=editable_crew,
        employee_id=91300,
        assignment_id=91600,
        role="leader",
        effective_from="2026-09-01",
        actor=_actor_a(),
    )
    presensi._correct_shift_crew_membership(
        membership_id, role="member", effective_from="2026-09-02",
        effective_to="2026-09-03", actor=_actor_a(),
    )
    presensi._update_shift_crew_identity(
        editable_crew, name="Regu III", code="REGU-III",
        phase_offset_days=3, actor=_actor_a(),
    )
    presensi._delete_unused_shift_crew(editable_crew, _actor_a())

    conn = presensi._db_connect()
    try:
        edited = conn.execute(
            "SELECT name, code FROM shift_crews WHERE id = ?",
            (editable_crew,),
        ).fetchone()
        removed = conn.execute(
            "SELECT id FROM shift_crews WHERE id = ?",
            (removable_crew,),
        ).fetchone()
        membership = conn.execute(
            "SELECT crew_id FROM shift_crew_memberships WHERE id = ?",
            (membership_id,),
        ).fetchone()
        audit_actions = [
            row["action"]
            for row in conn.execute(
                """
                SELECT action FROM audit_logs
                WHERE entity_type = 'shift_crew' AND entity_id IN (?, ?)
                ORDER BY id
                """,
                (editable_crew, removable_crew),
            ).fetchall()
        ]
    finally:
        conn.close()

    assert edited is None
    assert removed is None
    assert membership is None
    assert audit_actions == ["CREATE", "CREATE", "UPDATE", "DELETE", "UPDATE", "DELETE"]


def test_rcr1_crew_action_ui_has_menu_edit_modal_and_delete_guard():
    template = open(
        "templates/dashboard/_roster_rotation.html",
        encoding="utf-8",
    ).read()

    assert "<th>Aksi</th>" in template
    assert "data-rotation-crew-menu" in template
    assert 'data-modal-open="rotation-crew-edit-' in template
    assert "admin.roster_rotation_crew_update" in template
    assert "admin.roster_rotation_crew_delete" in template
    assert "Hapus Crew beserta Membership yang belum dipakai roster" in template
    assert "admin.roster_rotation_membership_update" in template
    assert "admin.roster_rotation_membership_delete" in template
    assert "<th>Scope</th>" not in template
    assert "{{ crew.template_name }}" not in template
    assert "Pola v{{ crew.template_version }}" in template
    assert "data-rotation-crew-select-all" in template
    assert "data-rotation-crew-select" in template
    assert "data-rotation-crew-bulk-menu" in template
    assert "data-rotation-crew-bulk-generate" in template
    assert "admin.roster_rotation_crews_bulk_delete" in template


def test_rcr1_bulk_delete_is_atomic_and_guards_live_roster(r1b_db):
    _apply_schema()
    template_id, _ = _active_template()
    crew_ids = [
        presensi._create_shift_crew(
            tenant_id=91000,
            client_id=91100,
            site_id=91200,
            template_id=template_id,
            name=name,
            code=code,
            phase_offset_days=index,
            effective_from="2026-09-01",
            actor=_actor_a(),
        )
        for index, (name, code) in enumerate(
            (("Bulk Aman A", "BULK-A"), ("Bulk Aman B", "BULK-B"), ("Bulk Terpakai", "BULK-USED"))
        )
    ]
    used_membership_id = presensi._add_shift_crew_membership(
        crew_id=crew_ids[2],
        employee_id=91300,
        assignment_id=91600,
        role="member",
        effective_from="2026-09-01",
        actor=_actor_a(),
    )

    conn = presensi._db_connect()
    try:
        conn.execute(
            """INSERT INTO employee_rosters
               (tenant_id, employee_id, employee_user_id, assignment_id, client_id,
                site_id, shift_id, roster_date, status, source, created_at)
               VALUES (91000,91300,91400,91600,91100,91200,91500,
                       '2026-09-02','scheduled','rotation_template',?)""",
            (presensi._now_ts(),),
        )
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(ValueError, match="masih dipakai roster"):
        presensi._delete_unused_shift_crews([crew_ids[0], crew_ids[2]], _actor_a())
    with pytest.raises(ValueError, match="masih dipakai roster"):
        presensi._correct_shift_crew_membership(
            used_membership_id, role="", effective_from="", effective_to=None,
            actor=_actor_a(), delete=True,
        )
    with pytest.raises(ValueError, match="masih dipakai roster"):
        presensi._update_shift_crew_identity(
            crew_ids[2], name="Bulk Terpakai", code="BULK-USED",
            phase_offset_days=4, actor=_actor_a(),
        )
    conn = presensi._db_connect()
    try:
        assert conn.execute(
            "SELECT COUNT(*) FROM shift_crews WHERE id IN (?, ?, ?)",
            tuple(crew_ids),
        ).fetchone()[0] == 3
    finally:
        conn.close()

    assert presensi._delete_unused_shift_crews(crew_ids[:2], _actor_a()) == 2
    conn = presensi._db_connect()
    try:
        remaining = conn.execute(
            "SELECT id FROM shift_crews WHERE id IN (?, ?, ?) ORDER BY id",
            tuple(crew_ids),
        ).fetchall()
    finally:
        conn.close()
    assert [row["id"] for row in remaining] == [crew_ids[2]]


def test_failed_crew_with_ended_member_and_historical_batch_can_be_recreated(r1b_db):
    _apply_schema()
    template_id, _ = _active_template()
    crew_id = presensi._create_shift_crew(
        tenant_id=91000, client_id=91100, site_id=91200, template_id=template_id,
        name="Regu A", code="REGU-A", phase_offset_days=0,
        effective_from="2026-10-01", actor=_actor_a(),
    )
    membership_id = presensi._add_shift_crew_membership(
        crew_id=crew_id, employee_id=91300, assignment_id=91600,
        role="leader", effective_from="2026-10-01", actor=_actor_a(),
    )
    presensi._end_shift_crew_membership(membership_id, "2026-10-01", _actor_a())
    conn = presensi._db_connect()
    try:
        now = presensi._now_ts()
        conn.execute(
            """INSERT INTO shift_r1g_bulk_batches
               (batch_key, tenant_id, actor_user_id, operation_type, status,
                request_json, preview_json, source_checksum, result_json,
                created_at, applied_at, updated_at)
               VALUES ('old-attempt',91000,91400,'rotation_generate','applied',
                       ?, '{}', 'old', ?, ?, ?, ?)""",
            (json.dumps({"crew_ids": [crew_id]}), json.dumps({"roster_ids": [987654]}),
             now, now, now),
        )
        conn.commit()
    finally:
        conn.close()
    presensi._delete_unused_shift_crew(crew_id, _actor_a())
    replacement_id = presensi._create_shift_crew(
        tenant_id=91000, client_id=91100, site_id=91200, template_id=template_id,
        name="Regu A", code="REGU-A", phase_offset_days=1,
        effective_from="2026-10-01", actor=_actor_a(),
    )
    conn = presensi._db_connect()
    try:
        assert replacement_id != crew_id
        assert conn.execute("SELECT 1 FROM shift_crew_memberships WHERE id=?", (membership_id,)).fetchone() is None
        assert conn.execute("SELECT 1 FROM shift_r1g_bulk_batches WHERE batch_key='old-attempt'").fetchone()
        assert conn.execute("SELECT COUNT(*) FROM audit_logs WHERE entity_type='shift_crew_membership' AND entity_id=? AND action='DELETE'", (membership_id,)).fetchone()[0] == 1
    finally:
        conn.close()


def test_unused_membership_can_be_deleted_and_employee_reassigned(r1b_db):
    _apply_schema()
    template_id, _ = _active_template()
    first = presensi._create_shift_crew(
        tenant_id=91000, client_id=91100, site_id=91200, template_id=template_id,
        name="Old Crew", code="OLD", phase_offset_days=0,
        effective_from="2026-10-01", actor=_actor_a(),
    )
    second = presensi._create_shift_crew(
        tenant_id=91000, client_id=91100, site_id=91200, template_id=template_id,
        name="New Crew", code="NEW", phase_offset_days=1,
        effective_from="2026-10-01", actor=_actor_a(),
    )
    old_member = presensi._add_shift_crew_membership(
        crew_id=first, employee_id=91300, assignment_id=91600,
        role="member", effective_from="2026-10-01", actor=_actor_a(),
    )
    with pytest.raises(ValueError, match="overlap"):
        presensi._add_shift_crew_membership(
            crew_id=second, employee_id=91300, assignment_id=91600,
            role="member", effective_from="2026-10-01", actor=_actor_a(),
        )
    presensi._correct_shift_crew_membership(
        old_member, role="", effective_from="", effective_to=None,
        actor=_actor_a(), delete=True,
    )
    new_member = presensi._add_shift_crew_membership(
        crew_id=second, employee_id=91300, assignment_id=91600,
        role="leader", effective_from="2026-10-01", actor=_actor_a(),
    )
    assert new_member != old_member


def test_crew_and_membership_corrections_are_available_via_roster_group_http(r1b_db):
    from tests.test_shift_rotation_routes_rcr3a import _app, _enable_http_actor, _login

    _apply_schema()
    _enable_http_actor()
    template_id, _ = _active_template()
    crew_id = presensi._create_shift_crew(
        tenant_id=91000, client_id=91100, site_id=91200, template_id=template_id,
        name="Retry Crew", code="RETRY", phase_offset_days=0,
        effective_from="2026-10-01", actor=_actor_a(),
    )
    member_id = presensi._add_shift_crew_membership(
        crew_id=crew_id, employee_id=91300, assignment_id=91600,
        role="member", effective_from="2026-10-01", actor=_actor_a(),
    )
    with _app().test_client() as client:
        _login(client)
        page = client.get('/dashboard/admin/rosters/add?roster_tab=rotation&site_id=91200')
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert f'rotation-membership-edit-{member_id}' in html
        assert f'rotation-crew-edit-{crew_id}' in html
        changed = client.post(
            f'/dashboard/admin/rosters/rotations/memberships/{member_id}/update',
            data={"csrf_token": "csrf-rcr3a", "role": "leader",
                  "effective_from": "2026-10-01", "effective_to": "2026-10-02"},
        )
        assert changed.status_code == 302
        deleted = client.post(
            f'/dashboard/admin/rosters/rotations/crews/{crew_id}/delete',
            data={"csrf_token": "csrf-rcr3a", "site_id": "91200"},
        )
        assert deleted.status_code == 302
    conn = presensi._db_connect()
    try:
        assert conn.execute('SELECT 1 FROM shift_crews WHERE id=?', (crew_id,)).fetchone() is None
        assert conn.execute('SELECT 1 FROM shift_crew_memberships WHERE id=?', (member_id,)).fetchone() is None
    finally:
        conn.close()


def test_rcr1_membership_end_ui_uses_compact_trigger_and_date_modal():
    template = open(
        "templates/dashboard/_roster_rotation.html",
        encoding="utf-8",
    ).read()

    assert 'data-modal-open="rotation-membership-end-' in template
    assert 'class="btn secondary icon-btn rotation-membership-end-trigger"' in template
    assert 'aria-label="Akhiri membership {{ membership.employee_name }}"' in template
    assert 'id="rotation-membership-end-date-{{ membership.id }}"' in template
    assert ">Akhiri Membership</button>" in template
    assert "Tindakan ini tidak mengubah roster yang telah dibuat atau difinalisasi." in template


def test_rcr1_tenant_scope_fails_closed_for_template_shift_and_actor(r1b_db):
    _apply_schema()

    with pytest.raises(ValueError, match="scope tenant"):
        presensi._create_shift_rotation_template(
            tenant_id=91000,
            client_id=91100,
            site_id=91200,
            name="Foreign actor template",
            code="FOREIGN-ACTOR",
            cycle_length_days=2,
            effective_from="2026-09-01",
            actor=_actor_b(),
        )
    with pytest.raises(ValueError, match="Client Rotation.*di luar tenant"):
        presensi._create_shift_rotation_template(
            tenant_id=91000,
            client_id=92100,
            name="Foreign client template",
            code="FOREIGN-CLIENT",
            cycle_length_days=2,
            effective_from="2026-09-01",
            actor=_actor_a(),
        )

    template_id = presensi._create_shift_rotation_template(
        tenant_id=91000,
        client_id=91100,
        site_id=91200,
        name="Tenant-safe template",
        code="TENANT-SAFE",
        cycle_length_days=2,
        effective_from="2026-09-01",
        actor=_actor_a(),
    )
    with pytest.raises(ValueError, match="di luar tenant"):
        presensi._set_shift_rotation_template_days(
            template_id,
            [91500, 92500],
            _actor_a(),
        )
