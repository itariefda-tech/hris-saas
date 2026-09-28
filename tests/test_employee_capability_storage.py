import sqlite3
import subprocess
import sys
import json
from pathlib import Path
from contextlib import closing

import pytest

from services import employee_capability_storage as storage


@pytest.fixture
def legacy_store(tmp_path):
    path = tmp_path / "legacy.db"
    backup = tmp_path / "backup.db"
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript("""
            PRAGMA foreign_keys=ON;
            CREATE TABLE clients(id INTEGER PRIMARY KEY);
            INSERT INTO clients VALUES(2);
            CREATE TABLE attendance_policies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tenant_id INTEGER NOT NULL, client_id INTEGER REFERENCES clients(id),
                effective_from TEXT NOT NULL, shift_id INTEGER,
                allow_gps INTEGER DEFAULT 1 CHECK(allow_gps IN (0,1)),
                gps_accuracy_warning_m REAL DEFAULT 100, extension BLOB
            );
            CREATE INDEX idx_attendance_policies_date ON attendance_policies(effective_from);
            CREATE TABLE leave_policies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tenant_id INTEGER NOT NULL, name TEXT NOT NULL,
                annual_enabled INTEGER NOT NULL DEFAULT 1, status TEXT NOT NULL DEFAULT 'active'
            );
            CREATE UNIQUE INDEX idx_leave_name ON leave_policies(tenant_id,name) WHERE status='active';
            CREATE TABLE attendance_events(id INTEGER PRIMARY KEY, attendance_policy_id INTEGER, payload TEXT);
            INSERT INTO attendance_events VALUES(1,7,'immutable event');
            INSERT INTO attendance_policies(id,tenant_id,client_id,effective_from,shift_id,allow_gps,gps_accuracy_warning_m,extension)
                VALUES(7,1,2,'2020-01-01',9,0,123.5,X'00FF');
            INSERT INTO attendance_policies(id,tenant_id,client_id,effective_from) VALUES(50,1,2,'2020-01-01');
            DELETE FROM attendance_policies WHERE id=50;
            INSERT INTO leave_policies VALUES(4,1,'Annual historical',0,'archived');
            INSERT INTO leave_policies VALUES(5,2,'Other tenant',1,'active');
        """)
        with closing(sqlite3.connect(backup)) as target:
            conn.backup(target)
    return path, backup


def migrate(legacy_store):
    path, backup = legacy_store
    report = storage.preflight(path)
    assert report["ready"], report
    result = storage.apply(path, backup_path=backup, expected_checksum=report["source_checksum"])
    return result


def test_lossless_copy_preserves_ids_all_tenants_schema_sequence_and_facts(legacy_store):
    result = migrate(legacy_store)
    assert result["status"] == "applied"
    assert result["legacy_tables_deleted"] is False
    path, _backup = legacy_store
    with closing(sqlite3.connect(path)) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        storage.require_canonical_storage(conn)
        for source, target in storage.TABLES.items():
            assert conn.execute(f"SELECT * FROM {source} ORDER BY id").fetchall() == conn.execute(f"SELECT * FROM {target} ORDER BY id").fetchall()
        assert conn.execute("SELECT * FROM attendance_events").fetchall() == [(1, 7, "immutable event")]
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            conn.execute("UPDATE employee_capability_attendance_rules SET allow_gps=9")
        with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
            conn.execute("UPDATE employee_capability_attendance_rules SET client_id=999")
        new_id = conn.execute("INSERT INTO employee_capability_attendance_rules(tenant_id,client_id,effective_from) VALUES(1,2,'2030-01-01')").lastrowid
        assert new_id == 51
        for table in storage.TABLES:
            with pytest.raises(sqlite3.IntegrityError, match="policy_storage_retired"):
                conn.execute(f"DELETE FROM {table}")
        conn.commit()
    repeated = migrate(legacy_store)
    assert repeated["status"] == "already_applied"


def test_startup_refuses_unmigrated_database_and_incomplete_destination(legacy_store):
    path, _backup = legacy_store
    with closing(sqlite3.connect(path)) as conn:
        with pytest.raises(RuntimeError, match="migration required"):
            storage.require_canonical_storage(conn)
    migrate(legacy_store)
    with closing(sqlite3.connect(path)) as conn:
        conn.execute("DROP TABLE employee_capability_leave_rules")
        with pytest.raises(RuntimeError, match="incomplete"):
            storage.require_canonical_storage(conn)


def test_stale_backup_and_checksum_rejected_without_partial_copy(legacy_store):
    path, backup = legacy_store
    old = storage.preflight(path)
    with closing(sqlite3.connect(path)) as conn:
        conn.execute("UPDATE leave_policies SET annual_enabled=0 WHERE id=5")
        conn.commit()
    with pytest.raises(ValueError, match="source_changed"):
        storage.apply(path, backup_path=backup, expected_checksum=old["source_checksum"])
    current = storage.preflight(path)
    with pytest.raises(ValueError, match="backup_does_not_match"):
        storage.apply(path, backup_path=backup, expected_checksum=current["source_checksum"])
    with pytest.raises(ValueError, match="separate_file"):
        storage.apply(path, backup_path=path, expected_checksum=current["source_checksum"])
    with closing(sqlite3.connect(path)) as conn:
        assert not storage._exists(conn, "employee_capability_attendance_rules")


def test_copy_failure_rolls_back_every_table_index_trigger_and_marker(legacy_store, monkeypatch):
    original = storage._create_target

    def fail_second(conn, source, target, data):
        if source == "leave_policies":
            raise ValueError("injected_copy_failure")
        return original(conn, source, target, data)

    monkeypatch.setattr(storage, "_create_target", fail_second)
    with pytest.raises(ValueError, match="injected_copy_failure"):
        migrate(legacy_store)
    path, _backup = legacy_store
    with closing(sqlite3.connect(path)) as conn:
        assert not storage._exists(conn, storage.MARKER)
        assert not storage._exists(conn, "employee_capability_attendance_rules")
        assert not conn.execute("SELECT 1 FROM sqlite_master WHERE name LIKE 'ec_retired_%'").fetchone()
    assert storage.preflight(path)["ready"]


def test_backup_must_include_unchanged_transaction_facts(legacy_store):
    path, backup = legacy_store
    checksum = storage.preflight(path)["source_checksum"]
    with closing(sqlite3.connect(backup)) as conn:
        conn.execute("UPDATE attendance_events SET payload='incomplete recovery copy'")
        conn.commit()
    with pytest.raises(ValueError, match="full_database"):
        storage.apply(path, backup_path=backup, expected_checksum=checksum)
    with closing(sqlite3.connect(path)) as conn:
        assert not storage._exists(conn, "employee_capability_attendance_rules")
        with closing(sqlite3.connect(backup)) as target:
            conn.backup(target)
    migrate(legacy_store)
    with closing(sqlite3.connect(backup)) as conn:
        conn.execute("UPDATE attendance_events SET payload='changed recovery copy'")
        conn.commit()
    with pytest.raises(ValueError, match="recovery_backup_changed"):
        storage.prepare_drop(path, backup_path=backup)


def test_unknown_sql_consumer_blocks_migration(legacy_store):
    path, _backup = legacy_store
    with closing(sqlite3.connect(path)) as conn:
        conn.execute("CREATE VIEW external_policy_consumer AS SELECT id FROM attendance_policies")
    report = storage.preflight(path)
    assert not report["ready"]
    assert "legacy_sql_dependencies" in report["blockers"]


def test_cli_preflight_is_readonly_and_apply_requires_maintenance(legacy_store):
    path, backup = legacy_store
    script = Path(__file__).resolve().parents[1] / "scripts/migrate_employee_capability_storage.py"
    before = path.read_bytes()
    result = subprocess.run([sys.executable, "-S", str(script), "preflight", "--database", str(path)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["ready"]
    denied = subprocess.run([
        sys.executable, "-S", str(script), "apply", "--database", str(path), "--backup-path", str(backup),
        "--expected-checksum", report["source_checksum"],
    ], capture_output=True, text=True)
    assert denied.returncode != 0
    assert "confirm-maintenance" in denied.stderr
    assert path.read_bytes() == before


def test_drop_rehearsal_requires_parity_and_preserves_canonical_data(legacy_store):
    migrate(legacy_store)
    path, backup = legacy_store
    plan = storage.prepare_drop(path, backup_path=backup)
    assert plan["ready"]
    with closing(sqlite3.connect(path)) as conn:
        conn.execute("UPDATE employee_capability_leave_rules SET annual_enabled=1 WHERE id=4")
        conn.commit()
    with pytest.raises(ValueError, match="original_rows_changed"):
        storage.prepare_drop(path, backup_path=backup)
    # The prepared script also rechecks parity under its write lock.
    with closing(sqlite3.connect(path)) as conn:
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            conn.executescript(plan["sql"])
        conn.rollback()
        assert storage._exists(conn, "leave_policies")
        conn.execute("UPDATE employee_capability_leave_rules SET annual_enabled=0 WHERE id=4")
        conn.commit()
    plan = storage.prepare_drop(path, backup_path=backup)
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript(plan["sql"])
        storage.require_canonical_storage(conn)
        assert all(not storage._exists(conn, table) for table in storage.TABLES)
        assert conn.execute("SELECT id FROM employee_capability_attendance_rules").fetchall() == [(7,)]
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    assert storage.apply(path, backup_path=backup, expected_checksum=plan["source_checksum"])["status"] == "already_retired"


def test_real_app_boots_after_physical_drop_without_recreating_old_tables(tmp_path, monkeypatch):
    import app as presensi
    from tests.test_leave_policy_toggle import _prepare_leave_db

    actor, employee = _prepare_leave_db(tmp_path, monkeypatch)
    from tests.test_employee_capability_full_migration import _seed_legacy_values_and_attendance
    _seed_legacy_values_and_attendance(actor)
    path = presensi.DB_PATH
    backup = tmp_path / "full-app-backup.db"
    with closing(sqlite3.connect(path)) as conn:
        for old, new in storage.TABLES.items():
            conn.execute(f"ALTER TABLE {new} RENAME TO {old}")
        conn.commit()
        with closing(sqlite3.connect(backup)) as target:
            conn.backup(target)
    with pytest.raises(RuntimeError, match="migration required"):
        presensi._init_db()
    migrate((path, backup))
    plan = storage.prepare_drop(path, backup_path=backup)
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript(plan["sql"])
    presensi._init_db()
    assert presensi._resolve_leave_policy_for_user(employee)["annual_enabled"] == 0
    attendance = presensi._resolve_attendance_policy(site_id=50300, client_id=50200, shift_id=None, employee_id=50500)
    assert attendance["allow_gps"] == 0
    assert attendance["allow_qr"] == 1
    with closing(sqlite3.connect(path)) as conn:
        assert all(not storage._exists(conn, table) for table in storage.TABLES)
        assert conn.execute("SELECT COUNT(*) FROM attendance").fetchone()[0] == 1
    # Tenant facility cutover also operates entirely on the replacement store.
    capability_backup = tmp_path / "before-facility-cutover.db"
    with closing(sqlite3.connect(path)) as source, closing(sqlite3.connect(capability_backup)) as target:
        source.backup(target)
    report = presensi._employee_capability_migration_preflight(tenant_id=actor.tenant_id)
    assert report["ready"], report
    presensi._employee_capability_migration_apply(
        tenant_id=actor.tenant_id, expected_checksum=report["source_checksum"], backup_path=str(capability_backup),
    )
    presensi._write_employee_capability_setting(
        tenant_id=actor.tenant_id, scope_type="SITE", client_id=None, site_id=50300,
        position_id=None, employee_id=None, effective_from="2026-01-01", effective_to=None,
        status="active", capabilities={"attendance.gps": True, "attendance.qr": False, "leave.annual": True}, actor=actor,
    )
    assert presensi._resolve_leave_policy_for_user(employee)["annual_enabled"] == 1
    method = presensi._employee_dashboard_v2_attendance_method_config(employee, presensi._today_key())
    assert method["policy"]["allow_gps"] == 1
    assert method["policy"]["allow_qr"] == 0
