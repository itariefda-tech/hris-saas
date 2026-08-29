import sqlite3
from types import SimpleNamespace

import pytest

import app as presensi
from scripts.assignment_identity_phase_c_cutover import (
    ACKNOWLEDGEMENT,
    _apply as apply_phase_c_cutover,
    _preview as preview_phase_c_cutover,
)
from services.assignment import AssignmentService
from services.assignment_identity_migration import AssignmentIdentityMigration
from services.employee.errors import EmployeeValidationError


@pytest.fixture()
def phase_c_db(tmp_path, monkeypatch):
    db_path = tmp_path / "assignment-phase-c.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "assignment-phase-c-test-secret")
    presensi._init_db()
    conn = presensi._db_connect()
    conn.execute(
        """
        INSERT INTO tenants (id, name, slug, organization_type, status, created_at)
        VALUES (901, 'Phase C Tenant', 'phase-c-tenant', 'company', 'active', CURRENT_TIMESTAMP)
        """
    )
    conn.execute(
        """
        INSERT INTO clients (
            id, name, legal_name, address, office_email, office_phone,
            pic_name, pic_title, pic_phone, tenant_id, created_at
        ) VALUES (
            901, 'Phase C Client', 'Phase C Client Ltd', 'Synthetic Address',
            'client@example.test', '0800000901', 'Synthetic PIC', 'PIC',
            '0800000902', 901, CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO sites (id, client_id, name, address, is_active, tenant_id, created_at)
        VALUES (901, 901, 'Phase C Site', 'Synthetic Address', 1, 901, CURRENT_TIMESTAMP)
        """
    )
    conn.commit()
    conn.close()
    return db_path


def _insert_employee(conn, employee_id: int, email: str, *, tenant_id: int = 901):
    conn.execute(
        """
        INSERT INTO employees (
            id, nik, employee_number, name, full_name, email, no_hp, address,
            gender, status_nikah, is_active, tenant_id, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Synthetic Address', 'male', 'single',
                  1, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        (
            employee_id,
            f"PHC-{employee_id}",
            f"PHC-{employee_id}",
            f"Employee {employee_id}",
            f"Employee {employee_id}",
            email,
            f"0819{employee_id}",
            tenant_id,
        ),
    )


def _insert_user(conn, user_id: int, email: str, *, tenant_id: int = 901):
    conn.execute(
        """
        INSERT INTO users (
            id, email, name, role, password_hash, is_active, tenant_id, created_at
        ) VALUES (?, ?, ?, 'employee', 'hash', 1, ?, CURRENT_TIMESTAMP)
        """,
        (user_id, email, f"User {user_id}", tenant_id),
    )


def test_phase_c_migration_makes_employee_canonical_and_user_optional(phase_c_db):
    conn = presensi._db_connect()
    try:
        _insert_employee(conn, 90101, "employee.without.user@example.test")
        conn.commit()

        result = AssignmentIdentityMigration(conn).apply()
        columns = {row[1]: row for row in conn.execute("PRAGMA table_info(assignments)")}

        assert result["status"] == "APPLIED"
        assert columns["employee_id"][3] == 1
        assert columns["employee_user_id"][3] == 0

        created = AssignmentService(conn).create_assignment(
            {
                "employee_id": 90101,
                "site_id": 901,
                "start_date": "2026-08-24",
                "status": "ACTIVE",
            }
        )
        conn.commit()

        assert created["employee_id"] == 90101
        assert created["employee_user_id"] is None
        assert created["tenant_id"] == 901
        assert presensi._assignment_data_quality_report()["blocker_count"] == 0
        with pytest.raises(ValueError, match="Phase C"):
            presensi._shift_r1h_cleanup_with_conn(conn)
    finally:
        conn.close()


def test_phase_c_backfill_is_tenant_safe_and_preserves_history(phase_c_db):
    conn = presensi._db_connect()
    try:
        _insert_employee(conn, 90102, "mapped.phase-c@example.test")
        _insert_user(conn, 902, "mapped.phase-c@example.test")
        conn.execute(
            """
            INSERT INTO assignments (
                id, employee_user_id, employee_id, client_id, site_id, branch_id,
                job_title, start_date, status, tenant_id, created_at
            ) VALUES (9011, 902, NULL, 901, 901, 901, 'Operator',
                      '2026-08-01', 'ACTIVE', 901, CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT INTO pending_employee_assignments (
                id, employee_email, site_id, job_title, start_date, status,
                source, created_at
            ) VALUES (9012, 'mapped.phase-c@example.test', 901, 'Operator',
                      '2026-09-01', 'ACTIVE', 'synthetic', CURRENT_TIMESTAMP)
            """
        )
        conn.commit()

        result = AssignmentIdentityMigration(conn).apply()
        assignment = conn.execute(
            "SELECT * FROM assignments WHERE id = 9011"
        ).fetchone()
        pending = conn.execute(
            "SELECT * FROM pending_employee_assignments WHERE id = 9012"
        ).fetchone()

        assert result["backfill"] == {"assignments": 1, "pending_assignments": 1}
        assert assignment["employee_id"] == 90102
        assert assignment["employee_user_id"] == 902
        assert assignment["job_title"] == "Operator"
        assert pending["employee_id"] == 90102
        assert pending["identity_resolution_status"] == "RESOLVED"
        assert pending["consumed_at"] is None
        assert pending["assignment_id"] is None
    finally:
        conn.close()


def test_phase_c_ambiguous_mapping_blocks_and_rolls_back(phase_c_db):
    conn = presensi._db_connect()
    try:
        _insert_employee(conn, 90103, "ambiguous.one@example.test")
        _insert_employee(conn, 90104, "ambiguous.two@example.test")
        presensi._ensure_employee_core7_phase10_schema(conn)
        conn.execute(
            """
            UPDATE employee_employments
            SET work_email = 'ambiguous.phase-c@example.test'
            WHERE employee_id IN (90103, 90104)
            """
        )
        _insert_user(conn, 903, "ambiguous.phase-c@example.test")
        conn.execute(
            """
            INSERT INTO assignments (
                id, employee_user_id, employee_id, client_id, site_id,
                start_date, status, tenant_id, created_at
            ) VALUES (9013, 903, NULL, 901, 901, '2026-08-01',
                      'ACTIVE', 901, CURRENT_TIMESTAMP)
            """
        )
        conn.commit()

        with pytest.raises(ValueError) as exc_info:
            AssignmentIdentityMigration(conn).apply()

        assert "remediation item" in str(exc_info.value)
        row = conn.execute(
            "SELECT employee_id FROM assignments WHERE id = 9013"
        ).fetchone()
        columns = {row[1]: row for row in conn.execute("PRAGMA table_info(assignments)")}
        pending_columns = {row[1] for row in conn.execute("PRAGMA table_info(pending_employee_assignments)")}
        assert row["employee_id"] is None
        assert columns["employee_user_id"][3] == 1
        assert "identity_resolution_status" not in pending_columns
    finally:
        conn.close()


def test_phase_c_database_guards_reject_cross_tenant_and_overlap(phase_c_db):
    conn = presensi._db_connect()
    try:
        _insert_employee(conn, 90105, "guard.phase-c@example.test")
        conn.commit()
        AssignmentIdentityMigration(conn).apply()
        service = AssignmentService(conn)
        first = service.create_assignment(
            {
                "employee_id": 90105,
                "site_id": 901,
                "start_date": "2026-08-01",
                "end_date": "2026-08-31",
                "status": "ACTIVE",
            }
        )
        conn.commit()

        with pytest.raises(sqlite3.IntegrityError, match="active period overlap"):
            conn.execute(
                """
                INSERT INTO assignments (
                    employee_id, employee_user_id, client_id, site_id, branch_id,
                    start_date, end_date, status, tenant_id, created_at
                ) VALUES (90105, NULL, 901, 901, 901, '2026-08-15',
                          '2026-09-15', 'ACTIVE', 901, CURRENT_TIMESTAMP)
                """
            )
        conn.rollback()

        conn.execute(
            """
            INSERT INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (902, 'Other Tenant', 'phase-c-other', 'company', 'active', CURRENT_TIMESTAMP)
            """
        )
        with pytest.raises(sqlite3.IntegrityError, match="employee tenant mismatch"):
            conn.execute(
                "UPDATE assignments SET tenant_id = 902 WHERE id = ?", (first["id"],)
            )
        conn.rollback()
    finally:
        conn.close()


def test_phase_c_legacy_user_input_is_only_a_measured_compatibility_adapter(phase_c_db):
    conn = presensi._db_connect()
    try:
        _insert_employee(conn, 90106, "legacy.phase-c@example.test")
        _insert_user(conn, 906, "legacy.phase-c@example.test")
        conn.commit()
        AssignmentIdentityMigration(conn).apply()
        service = AssignmentService(conn)

        created = service.create_assignment(
            {
                "employee_user_id": 906,
                "site_id": 901,
                "start_date": "2026-08-24",
                "status": "ACTIVE",
            }
        )

        assert created["employee_id"] == 90106
        assert created["employee_user_id"] == 906
        assert any("compatibility adapter" in warning for warning in service.compatibility_warnings)
    finally:
        conn.close()


def test_unmigrated_schema_rejects_employee_without_user_with_actionable_error(phase_c_db):
    conn = presensi._db_connect()
    try:
        _insert_employee(conn, 90107, "migration.required@example.test")
        service = AssignmentService(conn)

        with pytest.raises(EmployeeValidationError) as exc_info:
            service.create_assignment(
                {
                    "employee_id": 90107,
                    "site_id": 901,
                    "start_date": "2026-08-24",
                    "status": "ACTIVE",
                }
            )

        assert exc_info.value.details["migration_required"] is True
    finally:
        conn.close()


def test_phase_c_cutover_preserves_explicit_preexisting_foreign_key_baseline(phase_c_db):
    conn = presensi._db_connect()
    try:
        _insert_employee(conn, 90108, "baseline.phase-c@example.test")
        conn.commit()
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute(
            """
            CREATE TABLE legacy_phase_c_fk_fixture (
                id INTEGER PRIMARY KEY,
                tenant_id INTEGER NOT NULL,
                FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT
            )
            """
        )
        conn.execute(
            "INSERT INTO legacy_phase_c_fk_fixture (id, tenant_id) VALUES (1, 99999999)"
        )
        conn.commit()
        conn.execute("PRAGMA foreign_keys = ON")
        migration = AssignmentIdentityMigration(conn)
        preview = migration.cutover_preview()

        assert preview["ready"] is True
        assert preview["foreign_key_violation_count"] == 1
        assert preview["assignment_foreign_key_violation_count"] == 0
        result = migration.apply(
            expected_source_checksum=preview["source_checksum"],
            preserve_existing_foreign_key_baseline=True,
        )

        assert result["status"] == "APPLIED"
        assert result["foreign_key_violation_count_before"] == 1
        assert result["foreign_key_violation_count_after"] == 1
        assert result["foreign_key_baseline_preserved"] is True
        assert len(conn.execute("PRAGMA foreign_key_check").fetchall()) == 1
    finally:
        conn.close()


def test_phase_c_cutover_rejects_stale_preview_checksum(phase_c_db):
    conn = presensi._db_connect()
    try:
        _insert_employee(conn, 90109, "stale.phase-c@example.test")
        _insert_user(conn, 909, "stale.phase-c@example.test")
        conn.execute(
            """
            INSERT INTO assignments (
                id, employee_user_id, employee_id, client_id, site_id,
                start_date, status, tenant_id, created_at
            ) VALUES (9019, 909, 90109, 901, 901, '2026-08-01',
                      'ACTIVE', 901, CURRENT_TIMESTAMP)
            """
        )
        conn.commit()
        migration = AssignmentIdentityMigration(conn)
        preview = migration.cutover_preview()
        conn.execute(
            "UPDATE assignments SET start_date='2026-08-02' WHERE id=9019"
        )
        conn.commit()

        with pytest.raises(ValueError, match="checksum berubah"):
            migration.apply(
                expected_source_checksum=preview["source_checksum"],
                preserve_existing_foreign_key_baseline=True,
            )

        columns = {row[1]: row for row in conn.execute("PRAGMA table_info(assignments)")}
        assert columns["employee_user_id"][3] == 1
    finally:
        conn.close()


def test_phase_c_cutover_cli_creates_verified_backup_and_preserves_counts(
    phase_c_db,
    tmp_path,
):
    conn = presensi._db_connect()
    try:
        _insert_employee(conn, 90110, "cli.phase-c@example.test")
        conn.commit()
    finally:
        conn.close()
    preview = preview_phase_c_cutover(phase_c_db)
    backup_path = tmp_path / "backups" / "phase-c-pre-cutover.db"

    result = apply_phase_c_cutover(
        SimpleNamespace(
            database=str(phase_c_db),
            backup_file=str(backup_path),
            expected_checksum=preview["cutover"]["source_checksum"],
            application_stopped=True,
            acknowledge_non_disposable=ACKNOWLEDGEMENT,
        )
    )

    assert result["status"] == "APPLIED"
    assert result["before"]["operational_counts"] == result["after"]["operational_counts"]
    assert result["after"]["cutover"]["already_applied"] is True
    assert result["backup"]["integrity"] == "ok"
    assert result["backup"]["mode"] == "0o600"
    assert backup_path.is_file()
    assert backup_path.stat().st_uid == phase_c_db.stat().st_uid
    assert backup_path.stat().st_gid == phase_c_db.stat().st_gid
    backup_conn = sqlite3.connect(backup_path)
    try:
        columns = {
            row[1]: row for row in backup_conn.execute("PRAGMA table_info(assignments)")
        }
        assert columns["employee_user_id"][3] == 1
    finally:
        backup_conn.close()
