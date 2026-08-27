import io
import json
import sqlite3
from pathlib import Path

import pytest

import app as presensi


@pytest.fixture()
def r1b_db(tmp_path, monkeypatch):
    db_path = tmp_path / "shift_r1b.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    conn = presensi._db_connect()
    now = presensi._now_ts()
    try:
        # Historical R1B/R1C fixtures intentionally recreate the retired
        # pre-R1H contract as migration evidence.
        if "shift_id" not in presensi._table_columns(conn, "assignments"):
            conn.execute("ALTER TABLE assignments ADD COLUMN shift_id INTEGER")
        if "shift_id" not in presensi._table_columns(conn, "pending_employee_assignments"):
            conn.execute("ALTER TABLE pending_employee_assignments ADD COLUMN shift_id INTEGER")
        if "default_shift_id" not in presensi._table_columns(conn, "employee_employments"):
            conn.execute("ALTER TABLE employee_employments ADD COLUMN default_shift_id INTEGER")
        if "shift_mode" not in presensi._table_columns(conn, "sites"):
            conn.execute("ALTER TABLE sites ADD COLUMN shift_mode TEXT")
        if "shift_data" not in presensi._table_columns(conn, "sites"):
            conn.execute("ALTER TABLE sites ADD COLUMN shift_data TEXT")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS site_shift_availability (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tenant_id INTEGER,
                site_id INTEGER NOT NULL,
                shift_id INTEGER NOT NULL,
                is_default INTEGER DEFAULT 0,
                is_active INTEGER DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT,
                UNIQUE(site_id, shift_id)
            )
            """
        )
        conn.executemany(
            """
            INSERT INTO tenants (id, name, slug, status, created_at)
            VALUES (?, ?, ?, 'active', ?)
            """,
            (
                (91000, "R1B Tenant A", "r1b-tenant-a", now),
                (92000, "R1B Tenant B", "r1b-tenant-b", now),
            ),
        )
        conn.executemany(
            """
            INSERT INTO clients (
                id, tenant_id, name, status, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, is_active, created_at
            ) VALUES (?, ?, ?, 'ACTIVE', '-', 'office@test.local', '0800',
                      'PIC', 'Manager', '0800', 1, ?)
            """,
            (
                (91100, 91000, "R1B Client A", now),
                (92100, 92000, "R1B Client B", now),
            ),
        )
        conn.executemany(
            """
            INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at)
            VALUES (?, ?, ?, ?, 'Asia/Jakarta', 1, ?)
            """,
            (
                (91200, 91000, 91100, "R1B Site A", now),
                (92200, 92000, 92100, "R1B Site B", now),
            ),
        )
        conn.executemany(
            """
                INSERT INTO employees (
                    id, tenant_id, client_id, site_id, nik, name, email, no_hp,
                    address, gender, status_nikah, is_active, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, '-', 'L', 'single', ?, ?)
                """,
                (
                    (91300, 91000, 91100, 91200, "R1B-001", "Alice", "r1b.alice@test.local", "08001", 1, now),
                    (91301, 91000, 91100, 91200, "R1B-002", "Bob", "r1b.bob@test.local", "08002", 1, now),
                    (91302, 91000, 91100, 91200, "R1B-003", "Inactive", "r1b.inactive@test.local", "08003", 0, now),
                    (91303, 91000, 91100, 91200, "R1B-004", "Ambiguous A", "r1b.ambiguous@test.local", "08004", 1, now),
                    (91304, 91000, 91100, 91200, "R1B-005", "Ambiguous B", "r1b.ambiguous-2@test.local", "08005", 1, now),
                    (92300, 92000, 92100, 92200, "R1B-101", "Tenant B", "r1b.tenant-b@test.local", "08006", 1, now),
                ),
            )
        conn.executemany(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tenant_id, client_id, site_id, created_at
            ) VALUES (?, ?, ?, 'employee', 'hash', 1, ?, ?, ?, ?)
            """,
            (
                (91400, "r1b.alice@test.local", "Alice", 91000, 91100, 91200, now),
                (91401, "r1b.bob@test.local", "Bob", 91000, 91100, 91200, now),
                (91402, "r1b.inactive@test.local", "Inactive", 91000, 91100, 91200, now),
                (91403, "r1b.ambiguous@test.local", "Ambiguous", 91000, 91100, 91200, now),
                (92400, "r1b.tenant-b@test.local", "Tenant B", 92000, 92100, 92200, now),
            ),
        )
        conn.execute(
            """
            INSERT INTO employee_employments (
                employee_id, tenant_id, employee_number, employment_status,
                work_email, created_at
            ) VALUES (91304, 91000, 'R1B-005', 'active',
                      'r1b.ambiguous@test.local', ?)
            """,
            (now,),
        )
        conn.executemany(
            """
            INSERT INTO shifts (
                id, tenant_id, name, code, start_time, end_time,
                grace_minutes, minimum_work_minutes, is_overnight,
                is_off_day, is_active, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, 0, 0, 0, 0, ?, ?)
            """,
            (
                (91500, 91000, "R1B Day", "R1B-DAY", "08:00", "17:00", 1, now),
                (91501, 91000, "R1B Alt", "R1B-ALT", "09:00", "18:00", 1, now),
                (91502, 91000, "R1B Retired", "R1B-OLD", "07:00", "16:00", 0, now),
                (92500, 92000, "R1B Tenant B", "R1B-B", "08:00", "17:00", 1, now),
                (90500, None, "R1B Global", "R1B-GLOBAL", "10:00", "19:00", 1, now),
            ),
        )
        conn.execute(
            """
            INSERT INTO site_shift_availability (
                tenant_id, site_id, shift_id, is_default, is_active, created_at
            ) VALUES (91000, 91200, 91500, 1, 1, ?)
            """,
            (now,),
        )
        conn.execute(
            """
            INSERT INTO assignments (
                id, tenant_id, employee_id, employee_user_id, client_id, site_id,
                shift_id, start_date, status, created_at
            ) VALUES (91600, 91000, 91300, 91400, 91100, 91200,
                      91500, '2026-07-01', 'ACTIVE', ?)
            """,
            (now,),
        )
        conn.commit()
    finally:
        conn.close()
    return db_path


def _actor():
    return presensi.User(
        id=99900,
        email="r1b.hr@test.local",
        role="hr_superadmin",
        name="R1B HR",
        tenant_id=91000,
        tier="enterprise",
    )


def _payload(employee_id=91300, date="2026-08-01", shift_id=91500, **extra):
    return {
        "tenant_id": 91000,
        "employee_id": employee_id,
        "roster_date": date,
        "shift_id": shift_id,
        "work_mode_policy_id": 1,
        "work_mode": "ONSITE",
        "status": "scheduled",
        "source": "manual",
        "notes": "R1B explicit schedule",
        **extra,
    }


def test_r1b_roster_daily_template_includes_three_employee_uat_guide():
    template = (
        Path(presensi.__file__).resolve().parent
        / "templates"
        / "dashboard"
        / "admin_rosters.html"
    ).read_text()
    assert 'data-roster-uat-guide' in template
    assert 'Panduan UAT · 3 Employee untuk Roster Harian' in template
    assert 'Tanpa data otomatis' in template
    assert 'Uji Edit pada Employee 1.' in template
    assert 'Uji Hapus pada Employee 2.' in template
    assert 'Uji proteksi pada Employee 3.' in template
    assert 'Attendance snapshot' in template


def test_r1b_roster_list_uses_compact_accessible_icon_actions_without_notes_column():
    template = (
        Path(presensi.__file__).resolve().parent
        / "templates"
        / "dashboard"
        / "admin_rosters.html"
    ).read_text()
    assert '<th>Notes</th>' not in template
    assert 'colspan="5"' in template
    assert 'roster-row-actions' in template
    assert template.count('roster-action-btn') >= 3
    assert 'aria-label="Edit roster' in template
    assert 'aria-label="Hapus roster' in template
    assert '.roster-action-btn.btn' in template
    assert '.roster-list-table th:last-child' in template


def test_r1b_canonical_create_without_operational_context(r1b_db):
    roster_id = presensi._upsert_employee_roster(_payload(), _actor())
    conn = presensi._db_connect()
    try:
        row = conn.execute(
            """
            SELECT tenant_id, employee_id, employee_user_id, assignment_id,
                   client_id, site_id, shift_id, created_by_user_id,
                   updated_by_user_id
            FROM employee_rosters WHERE id = ?
            """,
            (roster_id,),
        ).fetchone()
        audit = conn.execute(
            """
            SELECT details_json
            FROM audit_logs
            WHERE entity_type = 'employee_roster' AND entity_id = ? AND action = 'CREATE'
            ORDER BY id DESC LIMIT 1
            """,
            (roster_id,),
        ).fetchone()
    finally:
        conn.close()

    assert row["tenant_id"] == 91000
    assert row["employee_id"] == 91300
    assert row["employee_user_id"] == 91400
    assert row["assignment_id"] is None
    assert row["client_id"] is None
    assert row["site_id"] is None
    assert row["shift_id"] == 91500
    assert row["created_by_user_id"] == 99900
    assert row["updated_by_user_id"] == 99900
    assert json.loads(audit["details_json"])["new_shift_id"] == 91500


def test_r1b_deterministic_user_bridge_and_identity_failures(r1b_db):
    roster_id = presensi._upsert_employee_roster(
        _payload(
            employee_id=None,
            employee_user_id=91401,
            date="2026-08-02",
        ),
        _actor(),
    )
    conn = presensi._db_connect()
    try:
        row = conn.execute(
            "SELECT employee_id, employee_user_id FROM employee_rosters WHERE id = ?",
            (roster_id,),
        ).fetchone()
    finally:
        conn.close()
    assert (row["employee_id"], row["employee_user_id"]) == (91301, 91401)

    with pytest.raises(ValueError, match="tidak ditemukan"):
        presensi._upsert_employee_roster(
            _payload(employee_id=None, employee_user_id=999999, date="2026-08-03"),
            _actor(),
        )
    with pytest.raises(ValueError, match="ambigu"):
        presensi._upsert_employee_roster(
            _payload(employee_id=None, employee_user_id=91403, date="2026-08-03"),
            _actor(),
        )
    with pytest.raises(ValueError, match="tenant berbeda"):
        presensi._upsert_employee_roster(
            _payload(employee_id=92300, date="2026-08-03"),
            _actor(),
        )


def test_r1b_canonical_uniqueness_and_database_race_guard(r1b_db):
    first_id = presensi._upsert_employee_roster(_payload(date="2026-08-04"), _actor())
    replay_id = presensi._upsert_employee_roster(_payload(date="2026-08-04"), _actor())
    assert replay_id == first_id

    presensi._upsert_employee_roster(
        _payload(employee_id=91301, date="2026-08-04"),
        _actor(),
    )
    presensi._upsert_employee_roster(_payload(date="2026-08-05"), _actor())

    conn = presensi._db_connect()
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO employee_rosters (
                    tenant_id, employee_id, employee_user_id, shift_id,
                    roster_date, status, source, created_at
                ) VALUES (91000, 91300, 91401, 91500,
                          '2026-08-04', 'scheduled', 'system', ?)
                """,
                (presensi._now_ts(),),
            )
    finally:
        conn.rollback()
        conn.close()


def test_r1b_independent_from_assignment_site_and_availability(r1b_db):
    global_roster_id = presensi._upsert_employee_roster(
        _payload(date="2026-08-06", shift_id=90500),
        _actor(),
    )
    conn = presensi._db_connect()
    try:
        conn.execute(
            "UPDATE assignments SET site_id = 92200, shift_id = 92500 WHERE id = 91600"
        )
        conn.execute("UPDATE sites SET name = 'Changed Site' WHERE id = 91200")
        conn.commit()
        row = conn.execute(
            """
            SELECT assignment_id, site_id, client_id, shift_id
            FROM employee_rosters WHERE id = ?
            """,
            (global_roster_id,),
        ).fetchone()
    finally:
        conn.close()
    assert tuple(row) == (None, None, None, 90500)

    payload, error = presensi._roster_payload_from_values(
        assignment_id=91600,
        roster_date="2026-08-07",
        shift_id=None,
        actor=_actor(),
    )
    assert payload is None
    assert "eksplisit" in error


def test_r1b_shift_employee_and_context_validation(r1b_db):
    with pytest.raises(ValueError, match="inactive"):
        presensi._upsert_employee_roster(
            _payload(date="2026-08-08", shift_id=91502),
            _actor(),
        )
    with pytest.raises(ValueError, match="tenant berbeda"):
        presensi._upsert_employee_roster(
            _payload(date="2026-08-08", shift_id=92500),
            _actor(),
        )
    with pytest.raises(ValueError, match="Employee inactive"):
        presensi._upsert_employee_roster(
            _payload(employee_id=91302, date="2026-08-08"),
            _actor(),
        )
    with pytest.raises(ValueError, match="Context Site berasal"):
        presensi._upsert_employee_roster(
            _payload(date="2026-08-08", site_id=92200),
            _actor(),
        )


def test_r1b_historical_inactive_shift_remains_readable(r1b_db):
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO employee_rosters (
                tenant_id, employee_id, employee_user_id, shift_id, roster_date,
                status, source, created_at
            ) VALUES (91000, 91300, 91400, 91502, '2020-01-01',
                      'scheduled', 'migration', ?)
            """,
            (presensi._now_ts(),),
        )
        conn.execute(
            """
            INSERT INTO employee_rosters (
                tenant_id, employee_id, employee_user_id, shift_id, roster_date,
                status, source, created_at
            ) VALUES (91000, 91302, 91402, 91500, '2020-01-01',
                      'scheduled', 'migration', ?)
            """,
            (presensi._now_ts(),),
        )
        conn.commit()
    finally:
        conn.close()
    rows = presensi._list_employee_rosters(
        tenant_id=91000,
        employee_id=91300,
        date_from="2020-01-01",
        date_to="2020-01-01",
    )
    assert rows[0]["shift_name"] == "R1B Retired"
    inactive_employee_rows = presensi._list_employee_rosters(
        tenant_id=91000,
        employee_id=91302,
        date_from="2020-01-01",
        date_to="2020-01-01",
    )
    assert inactive_employee_rows[0]["employee_name"] == "Inactive"


def test_r1b_locked_nonmanual_and_attendance_snapshot_overwrite_guards(r1b_db):
    locked_id = presensi._upsert_employee_roster(_payload(date="2026-08-09"), _actor())
    presensi._lock_employee_rosters(
        tenant_id=91000,
        employee_user_id=91400,
        date_from="2026-08-09",
        date_to="2026-08-09",
        actor=_actor(),
    )
    with pytest.raises(ValueError, match="locked"):
        presensi._upsert_employee_roster(
            _payload(date="2026-08-09", shift_id=91501),
            _actor(),
        )

    import_id = presensi._upsert_employee_roster(_payload(date="2026-08-10"), _actor())
    with pytest.raises(ValueError, match="existing"):
        presensi._upsert_employee_roster(
            _payload(date="2026-08-10", shift_id=91501, source="import"),
            _actor(),
        )

    snapshot_id = presensi._upsert_employee_roster(_payload(date="2026-08-11"), _actor())
    snapshot = {"resolution_provenance": {"roster_id": snapshot_id}}
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO attendance (
                tenant_id, employee_id, employee_email, date, time, action,
                source, work_plan_snapshot, created_at
            ) VALUES (91000, 91300, 'r1b.alice@test.local', '2026-08-11',
                      '08:00', 'checkin', 'app', ?, ?)
            """,
            (json.dumps(snapshot), presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(ValueError, match="Attendance snapshot"):
        presensi._upsert_employee_roster(
            _payload(date="2026-08-11", shift_id=91501),
            _actor(),
        )
    assert locked_id and import_id


def test_r1b_roster_list_edit_moves_date_and_delete_preserves_final_rosters(r1b_db):
    roster_id = presensi._upsert_employee_roster(
        _payload(date="2026-08-31"),
        _actor(),
    )
    conn = presensi._db_connect()
    try:
        before = conn.execute(
            "SELECT updated_at FROM employee_rosters WHERE id=?",
            (roster_id,),
        ).fetchone()
    finally:
        conn.close()

    presensi._update_employee_roster_by_id(
        roster_id,
        _payload(
            date="2026-09-01",
            shift_id=91501,
            notes="Corrected roster date",
            expected_updated_at=before["updated_at"],
        ),
        _actor(),
    )
    conn = presensi._db_connect()
    try:
        moved = conn.execute(
            "SELECT roster_date, shift_id, notes, updated_at FROM employee_rosters WHERE id=?",
            (roster_id,),
        ).fetchone()
        audit = conn.execute(
            "SELECT action FROM audit_logs WHERE entity_type='employee_roster' AND entity_id=? ORDER BY id DESC LIMIT 1",
            (roster_id,),
        ).fetchone()
    finally:
        conn.close()
    assert tuple(moved[:3]) == ("2026-09-01", 91501, "Corrected roster date")
    assert audit["action"] == "UPDATE"

    deleted = presensi._delete_employee_roster_by_id(
        roster_id,
        expected_updated_at=moved["updated_at"],
        actor=_actor(),
    )
    assert deleted["roster_date"] == "2026-09-01"
    conn = presensi._db_connect()
    try:
        assert conn.execute("SELECT COUNT(*) FROM employee_rosters WHERE id=?", (roster_id,)).fetchone()[0] == 0
        delete_audit = conn.execute(
            "SELECT action FROM audit_logs WHERE entity_type='employee_roster' AND entity_id=? ORDER BY id DESC LIMIT 1",
            (roster_id,),
        ).fetchone()
    finally:
        conn.close()
    assert delete_audit["action"] == "DELETE"

    final_id = presensi._upsert_employee_roster(_payload(date="2026-09-02"), _actor())
    presensi._lock_employee_rosters(
        tenant_id=91000,
        employee_user_id=91400,
        date_from="2026-09-02",
        date_to="2026-09-02",
        actor=_actor(),
    )
    with pytest.raises(ValueError, match="Final"):
        presensi._delete_employee_roster_by_id(final_id, actor=_actor())


def test_r1b_schedule_sync_is_employee_centric_idempotent_and_no_fallback(r1b_db):
    conn = presensi._db_connect()
    try:
        conn.executemany(
            """
            INSERT INTO employee_schedules (
                employee_id, shift_name, schedule_date, start_time, end_time,
                status, created_by, created_at
            ) VALUES (?, ?, ?, ?, ?, 'scheduled', 99900, ?)
            """,
            (
                (91400, "R1B Alt", "2026-08-12", "09:00", "18:00", presensi._now_ts()),
                (91400, "Unknown Shift", "2026-08-13", "11:00", "20:00", presensi._now_ts()),
            ),
        )
        conn.commit()
    finally:
        conn.close()

    first = presensi._sync_employee_schedules_to_rosters(
        tenant_id=91000,
        date_from="2026-08-12",
        date_to="2026-08-13",
        actor=_actor(),
    )
    replay = presensi._sync_employee_schedules_to_rosters(
        tenant_id=91000,
        date_from="2026-08-12",
        date_to="2026-08-13",
        actor=_actor(),
    )
    assert first["created_or_updated"] == 1
    assert any(row["reason"] == "missing_explicit_shift" for row in first["skipped"])
    assert replay["created_or_updated"] == 0
    assert any(row["reason"] == "existing_roster_wins" for row in replay["skipped"])

    conn = presensi._db_connect()
    try:
        row = conn.execute(
            """
            SELECT employee_id, assignment_id, site_id, shift_id, source
            FROM employee_rosters WHERE roster_date = '2026-08-12'
            """
        ).fetchone()
        missing = conn.execute(
            "SELECT COUNT(*) AS total FROM employee_rosters WHERE roster_date = '2026-08-13'"
        ).fetchone()["total"]
    finally:
        conn.close()
    assert tuple(row) == (91300, None, None, 91501, "schedule_sync")
    assert missing == 0


def test_r1b_import_adapter_uses_canonical_validation_and_preserves_existing(r1b_db):
    presensi._upsert_employee_roster(_payload(date="2026-08-14"), _actor())

    class CsvFile(io.BytesIO):
        filename = "r1b.csv"

    csv_file = CsvFile(
        b"employee_id,roster_date,shift_id,work_mode_policy_id,status,notes\n"
        b"91300,2026-08-14,91501,1,scheduled,Must not overwrite\n"
    )
    result = presensi._roster_import_csv_from_file(csv_file, _actor())
    assert result["processed"] == 0
    assert result["error_count"] == 1
    assert "existing" in result["errors"][0]


def test_r1b_data_quality_exposes_canonical_checks(r1b_db):
    report = presensi._work_plan_data_quality_report(sample_limit=5)
    checks = {item["key"]: item for item in report["checks"]}
    required = {
        "roster_employee_mapping_missing",
        "roster_employee_mapping_ambiguous",
        "rosters_missing_canonical_employee",
        "roster_canonical_employee_overlap",
        "roster_employee_tenant_mismatch",
        "roster_shift_missing",
        "roster_inactive_shift_future",
        "roster_inactive_shift_historical",
        "roster_shift_tenant_mismatch",
        "roster_operational_context_mismatch",
        "roster_used_by_attendance_snapshot",
        "roster_unlocked_sync_overwrite_risk",
    }
    assert required <= checks.keys()
    assert checks["roster_shift_not_available_for_site"]["severity"] == "info"
