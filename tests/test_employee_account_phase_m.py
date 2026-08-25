from __future__ import annotations

import json
from pathlib import Path
import sqlite3
import sys

from werkzeug.security import check_password_hash

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.account_onboarding import AccountOnboardingService
from services.account_provisioning import AccountProvisioningService
from tests.test_employee_account_phase_k import _actor, _connect, employee_account_phase_k_db
from tests.test_employee_account_phase_l import employee_account_phase_l_db
from tests.test_employee_bulk_phase_h import employee_bulk_phase_h_db


CORE_TABLES = (
    "employees",
    "employee_employments",
    "assignments",
    "pkwt_contracts",
    "attendance",
    "attendance_events",
    "payroll",
    "payroll_employee_profiles",
)


def _table_exists(conn: sqlite3.Connection, table: str) -> bool:
    return conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (table,),
    ).fetchone() is not None


def _core_snapshot(conn: sqlite3.Connection) -> dict:
    snapshot = {}
    for table in CORE_TABLES:
        if _table_exists(conn, table):
            snapshot[table] = {
                "count": int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]),
                "digest": [tuple(row) for row in conn.execute(f"SELECT * FROM {table} ORDER BY rowid")],
            }
    return snapshot


def _sqlite_backup(source_path: Path, target_path: Path) -> None:
    source = sqlite3.connect(source_path)
    target = sqlite3.connect(target_path)
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()


def test_phase_m_disposable_backup_migration_restore_rehearsal(employee_bulk_phase_h_db, tmp_path):
    data = employee_bulk_phase_h_db
    db_path = Path(data["path"])
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys=ON")
        before = _core_snapshot(conn)
        for table in (
            "employee_account_onboarding_events",
            "employee_bulk_account_results",
            "employee_account_credential_issues",
            "employee_account_provisionings",
        ):
            if _table_exists(conn, table):
                conn.execute(f"DROP TABLE {table}")
        conn.commit()
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        conn.close()

    pre_migration_backup = tmp_path / "phase-m-pre-migration.sqlite3"
    restored_path = tmp_path / "phase-m-restored.sqlite3"
    _sqlite_backup(db_path, pre_migration_backup)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys=ON")
        phase_k = Path("migrations/20260825_employee_account_provisioning_phase_k.sql").read_text()
        phase_l = Path("migrations/20260825_employee_account_onboarding_phase_l.sql").read_text()
        conn.executescript(phase_k)
        conn.executescript(phase_l)
        conn.executescript(phase_k)
        conn.executescript(phase_l)
        assert _core_snapshot(conn) == before
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert _table_exists(conn, "employee_account_onboarding_events")
    finally:
        conn.close()

    _sqlite_backup(pre_migration_backup, restored_path)
    restored = sqlite3.connect(restored_path)
    restored.row_factory = sqlite3.Row
    try:
        restored.execute("PRAGMA foreign_keys=ON")
        assert _core_snapshot(restored) == before
        assert restored.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert restored.execute("PRAGMA foreign_key_check").fetchall() == []
        assert not _table_exists(restored, "employee_account_provisionings")
        assert not _table_exists(restored, "employee_account_onboarding_events")
    finally:
        restored.close()


def test_phase_m_no_secret_retention_and_zero_operational_side_effect(
    employee_account_phase_l_db,
    caplog,
):
    data = employee_account_phase_l_db
    temporary_password = "TempM9!Credential"
    final_password = "FinalM9!Credential"
    audit_events = []
    conn = _connect(data)
    try:
        before = _core_snapshot(conn)
        provisioning = AccountProvisioningService(
            conn,
            password_hasher=presensi._generate_password_hash,
            audit_hook=audit_events.append,
        )
        original_generator = provisioning.generate_temporary_credential
        provisioning.generate_temporary_credential = lambda: temporary_password
        created = provisioning.create(
            _actor(data),
            tenant_id=data["tenant_a"],
            employee_id=81005,
        )
        provisioning.generate_temporary_credential = original_generator
        onboarding = AccountOnboardingService(
            conn,
            password_hasher=presensi._generate_password_hash,
            password_checker=check_password_hash,
        )
        employee_actor = {
            "id": created["user_id"],
            "role": "employee",
            "tenant_id": data["tenant_a"],
        }
        onboarding.record_photo(
            employee_actor,
            selfie_path="uploads/profiles/phase-m-reference.png",
            capture_source="upload",
        )
        completed = onboarding.change_password(
            employee_actor,
            current_password=temporary_password,
            new_password=final_password,
            new_password2=final_password,
        )
        conn.commit()
        assert completed["ready"] is True
        assert _core_snapshot(conn) == before

        persisted_dump = "\n".join(conn.iterdump())
        persisted_audit = json.dumps(audit_events, sort_keys=True)
        onboarding_payloads = "\n".join(
            row[0]
            for row in conn.execute(
                "SELECT event_payload_json FROM employee_account_onboarding_events WHERE user_id=?",
                (created["user_id"],),
            )
        )
        captured_logs = caplog.text
        for secret in (temporary_password, final_password):
            assert secret not in persisted_dump
            assert secret not in persisted_audit
            assert secret not in onboarding_payloads
            assert secret not in captured_logs

        result_payload = conn.execute(
            "SELECT result_payload_json FROM employee_bulk_account_results LIMIT 1"
        ).fetchone()
        if result_payload:
            assert temporary_password not in result_payload[0]
            assert final_password not in result_payload[0]
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        conn.close()
