import json
import os
import shutil
import sqlite3
import stat
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.employee_child_fk_recovery import (
    RecoveryError,
    build_manifest,
    rehearse_exact_duplicates,
    rehearse_history_rekey_rollback,
    rehearse_orphan_only_merge_rollback,
    validate_expected,
    validate_disposable_target,
    write_private_json,
)
from scripts.employee_child_data_owner_decision_pack import (
    DecisionPackError,
    SHEET_HISTORY_POLICY,
    SHEET_MODIFIED,
    SHEET_ORPHAN,
    build_pack_model,
    load_pack_manifest,
    validate_workbook,
    write_private_workbook,
)


@pytest.fixture()
def recovery_source(tmp_path):
    path = tmp_path / "source.sqlite3"
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        PRAGMA foreign_keys = OFF;
        CREATE TABLE employees (
            id INTEGER PRIMARY KEY,
            name TEXT,
            full_name TEXT,
            email TEXT,
            no_hp TEXT,
            address TEXT,
            ktp_number TEXT,
            npwp_number TEXT,
            date_of_birth TEXT
        );
        CREATE TABLE employee_personal_profiles (
            id INTEGER PRIMARY KEY,
            employee_id INTEGER NOT NULL UNIQUE,
            preferred_name TEXT,
            personal_email TEXT,
            primary_phone TEXT,
            secondary_phone TEXT,
            national_id_number TEXT,
            tax_number TEXT,
            birth_date TEXT,
            marital_status TEXT,
            created_at TEXT NOT NULL,
            deleted_at TEXT,
            FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE
        );
        CREATE TABLE employee_addresses (
            id INTEGER PRIMARY KEY,
            employee_id INTEGER NOT NULL,
            address_type TEXT,
            address_line TEXT,
            is_primary INTEGER,
            created_at TEXT NOT NULL,
            deleted_at TEXT,
            FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE
        );
        CREATE TABLE employee_employments (
            id INTEGER PRIMARY KEY,
            employee_id INTEGER NOT NULL,
            tenant_id INTEGER,
            employment_status TEXT,
            deleted_at TEXT,
            FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE
        );
        CREATE TABLE employee_employment_histories (
            id INTEGER PRIMARY KEY,
            employee_id INTEGER NOT NULL,
            employment_id INTEGER,
            change_type TEXT NOT NULL,
            before_json TEXT,
            after_json TEXT,
            changed_at TEXT NOT NULL,
            FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE,
            FOREIGN KEY (employment_id) REFERENCES employee_employments(id) ON DELETE SET NULL
        );
        CREATE TABLE audit_logs (
            id INTEGER PRIMARY KEY,
            action TEXT,
            details_json TEXT,
            created_at TEXT
        );
        """
    )
    connection.execute(
        """
        INSERT INTO employees (
            id, name, full_name, email, no_hp, address,
            ktp_number, npwp_number, date_of_birth
        ) VALUES (
            100, 'Current Person', 'Current Person', 'current.person@test.local',
            '081200000100', 'Current Address', 'ID-CURRENT-100', 'TAX-CURRENT-100',
            '1990-01-01'
        )
        """
    )
    connection.executemany(
        """
        INSERT INTO employee_personal_profiles (
            id, employee_id, preferred_name, personal_email, primary_phone,
            national_id_number, tax_number, birth_date, marital_status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, '1990-01-01', ?, ?)
        """,
        [
            (1, 100, "Current Person", "current.person@test.local", "081200000100", "ID-CURRENT-100", "TAX-CURRENT-100", "single", "2026-08-24 09:00:00"),
            (10, 10, "Current Person", "current.person@test.local", "081200000100", "ID-CURRENT-100", "TAX-CURRENT-100", "single", "2026-08-23 06:00:00"),
            (20, 20, "Current Person", "old.contact@test.local", "081200000100", "ID-CURRENT-100", "TAX-CURRENT-100", "married", "2026-08-23 18:00:00"),
        ],
    )
    connection.executemany(
        """
        INSERT INTO employee_addresses (
            id, employee_id, address_type, address_line, is_primary, created_at
        ) VALUES (?, ?, ?, ?, ?, '2026-08-23 06:00:00')
        """,
        [
            (1, 100, "registered", "Current Address", 1),
            (10, 10, "registered", "Current Address", 1),
            (20, 20, "mailing", "Historical Mailing Address", 0),
        ],
    )
    connection.execute(
        "INSERT INTO employee_employments (id, employee_id, tenant_id, employment_status) VALUES (500, 100, 1, 'active')"
    )
    connection.executemany(
        """
        INSERT INTO employee_employment_histories (
            id, employee_id, employment_id, change_type,
            before_json, after_json, changed_at
        ) VALUES (?, ?, ?, 'employment_update', ?, ?, '2026-08-23 06:30:00')
        """,
        [
            (1, 100, 500, '{"id":500,"employee_id":100,"employment_status":"draft"}', '{"id":500,"employee_id":100,"employment_status":"active"}'),
            (10, 10, 1000, '{"id":1000,"employee_id":10,"employment_status":"draft"}', '{"id":1000,"employee_id":10,"employment_status":"inactive"}'),
        ],
    )
    connection.executemany(
        "INSERT INTO audit_logs (id, action, details_json, created_at) VALUES (?, 'TENANT_WIPED', ?, ?)",
        [
            (1, json.dumps({"deleted_counts": {"employees": 1}}), "2026-08-23 07:00:00"),
            (2, json.dumps({"deleted_counts": {"employees": 1}}), "2026-08-24 07:00:00"),
        ],
    )
    connection.commit()
    connection.close()
    return path


def test_preview_manifest_is_deterministic_and_contains_no_raw_pii(recovery_source, tmp_path):
    first = build_manifest(recovery_source)
    second = build_manifest(recovery_source)

    assert first == second
    assert first["source"]["integrity_check"] == "ok"
    assert first["source"]["foreign_keys"]["count"] == 6
    assert first["identity_mapping_summary"]["mapped_old_employee_ids"] == 2
    assert first["identity_mapping_summary"]["distinct_current_employee_ids"] == 1
    assert first["child_summary"]["totals"] == {
        "exact_duplicate": 2,
        "orphan_only_key": 1,
        "same_key_modified": 1,
    }
    assert first["history_summary"]["classifications"] == {"history_policy_required": 1}
    assert first["raw_sensitive_values_included"] is False

    serialized = json.dumps(first, sort_keys=True)
    for raw_value in (
        "Current Person",
        "current.person@test.local",
        "old.contact@test.local",
        "081200000100",
        "ID-CURRENT-100",
        "TAX-CURRENT-100",
        "Historical Mailing Address",
    ):
        assert raw_value not in serialized

    output = tmp_path / "private" / "manifest.json"
    write_private_json(output, first)
    assert stat.S_IMODE(output.stat().st_mode) == 0o600


def test_preview_fails_closed_on_expected_baseline_mismatch(recovery_source):
    manifest = build_manifest(recovery_source)

    with pytest.raises(RecoveryError, match="foreign-key count mismatch"):
        validate_expected(manifest, expected_fk_count=999)


def test_exact_duplicate_commit_is_bounded_and_preserves_current_employee(recovery_source, tmp_path):
    manifest = build_manifest(recovery_source)
    working = tmp_path / "commit.sqlite3"
    shutil.copy2(recovery_source, working)

    result = rehearse_exact_duplicates(
        working,
        manifest,
        rollback=False,
        disposable_copy_confirmed=True,
    )

    assert result["candidate_rows"] == 2
    assert result["before_fk"]["count"] == 6
    assert result["in_transaction_fk"]["count"] == 4
    assert result["after_fk"]["count"] == 4
    assert result["integrity_check"] == "ok"
    assert result["current_employee_aggregate_unchanged"] is True
    assert result["transaction_rolled_back"] is False

    connection = sqlite3.connect(working)
    try:
        assert connection.execute("SELECT COUNT(*) FROM employees WHERE id=100").fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM employee_personal_profiles WHERE id=1").fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM employee_personal_profiles WHERE id=10").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM employee_addresses WHERE id=10").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM employee_personal_profiles WHERE id=20").fetchone()[0] == 1
        assert connection.execute("SELECT COUNT(*) FROM employee_addresses WHERE id=20").fetchone()[0] == 1
    finally:
        connection.close()


def test_exact_duplicate_rollback_restores_original_fk_fingerprint(recovery_source, tmp_path):
    manifest = build_manifest(recovery_source)
    working = tmp_path / "rollback.sqlite3"
    shutil.copy2(recovery_source, working)

    result = rehearse_exact_duplicates(
        working,
        manifest,
        rollback=True,
        disposable_copy_confirmed=True,
    )

    assert result["candidate_rows"] == 2
    assert result["in_transaction_fk"]["count"] == 4
    assert result["after_fk"] == result["before_fk"]
    assert result["integrity_check"] == "ok"
    assert result["current_employee_aggregate_unchanged"] is True
    assert result["transaction_rolled_back"] is True


def test_orphan_only_merge_preview_deduplicates_and_rolls_back(recovery_source, tmp_path):
    manifest = build_manifest(recovery_source)
    working = tmp_path / "orphan-only-rollback.sqlite3"
    shutil.copy2(recovery_source, working)

    result = rehearse_orphan_only_merge_rollback(
        working,
        manifest,
        disposable_copy_confirmed=True,
    )

    assert result["exact_duplicate_rows_deleted_in_transaction"] == 2
    assert result["orphan_only_source_rows"] == 1
    assert result["orphan_only_target_key_groups"] == 1
    assert result["orphan_only_rows_rekeyed"] == 1
    assert result["orphan_only_redundant_rows_deleted"] == 0
    assert result["before_fk"]["count"] == 6
    assert result["in_transaction_fk"]["count"] == 3
    assert result["after_fk"] == result["before_fk"]
    assert result["current_employee_aggregate_restored"] is True
    assert result["business_approval_granted"] is False
    assert result["transaction_rolled_back"] is True


def test_history_rekey_preview_rewrites_snapshot_identity_and_rolls_back(recovery_source, tmp_path):
    manifest = build_manifest(recovery_source)
    working = tmp_path / "history-rollback.sqlite3"
    shutil.copy2(recovery_source, working)

    result = rehearse_history_rekey_rollback(
        working,
        manifest,
        disposable_copy_confirmed=True,
    )

    assert result["history_rows_rekeyed_in_transaction"] == 1
    assert result["snapshot_identity_fields_rewritten"] == 4
    assert result["before_fk"]["count"] == 6
    assert result["in_transaction_fk"]["count"] == 4
    assert result["after_fk"] == result["before_fk"]
    assert result["current_employee_aggregate_restored"] is True
    assert result["business_approval_granted"] is False
    assert result["transaction_rolled_back"] is True


def test_rehearsal_rejects_source_database_as_mutation_target(recovery_source):
    manifest = build_manifest(recovery_source)

    with pytest.raises(RecoveryError, match="must not be the source database"):
        validate_disposable_target(
            recovery_source,
            recovery_source,
            manifest,
            confirmed=True,
        )

    with pytest.raises(RecoveryError, match="confirmation is required"):
        rehearse_exact_duplicates(recovery_source, manifest, rollback=True)


def test_data_owner_pack_is_private_bound_and_contains_no_raw_values_in_manifest(
    recovery_source, tmp_path
):
    recovery_manifest = build_manifest(recovery_source)
    model = build_pack_model(recovery_source, recovery_manifest)
    pack_path = tmp_path / "private" / "pack-manifest.json"
    workbook_path = tmp_path / "private" / "decision-pack.xlsx"
    write_private_json(pack_path, model["manifest"])
    write_private_workbook(workbook_path, model)

    assert model["manifest"]["counts"] == {
        "modified_source_rows": 1,
        "modified_decision_groups": 1,
        "orphan_source_rows": 1,
        "orphan_decision_groups": 1,
        "ambiguous_cases": 0,
        "history_rows": 1,
        "history_policy_decisions": 1,
    }
    serialized = json.dumps(model["manifest"], sort_keys=True)
    for raw_value in (
        "Current Person",
        "current.person@test.local",
        "old.contact@test.local",
        "081200000100",
        "Historical Mailing Address",
    ):
        assert raw_value not in serialized
    assert stat.S_IMODE(pack_path.stat().st_mode) == 0o600
    assert stat.S_IMODE(workbook_path.stat().st_mode) == 0o600
    assert load_pack_manifest(pack_path)["pack_sha256"] == model["manifest"]["pack_sha256"]

    result = validate_workbook(workbook_path, model["manifest"])
    assert result["status"] == "IN_REVIEW"
    assert result["summary"] == {"approved": 0, "deferred": 0, "pending": 3}
    assert result["production_mutation_authorized"] is False


def test_data_owner_pack_accepts_complete_controlled_choices(recovery_source, tmp_path):
    recovery_manifest = build_manifest(recovery_source)
    model = build_pack_model(recovery_source, recovery_manifest)
    workbook_path = tmp_path / "decision-pack.xlsx"
    write_private_workbook(workbook_path, model)

    from openpyxl import load_workbook

    workbook = load_workbook(workbook_path)
    for sheet_name, decision in (
        (SHEET_MODIFIED, "KEEP_CURRENT"),
        (SHEET_ORPHAN, "RESTORE"),
        (SHEET_HISTORY_POLICY, "PRESERVE_REKEY_AND_REWRITE_SNAPSHOT"),
    ):
        sheet = workbook[sheet_name]
        headers = {cell.value: cell.column for cell in sheet[1]}
        sheet.cell(2, headers["decision"], decision)
        sheet.cell(2, headers["rationale"], "Approved synthetic fixture policy")
        sheet.cell(2, headers["reviewer"], "Fixture Owner")
        sheet.cell(2, headers["decision_date"], "2026-08-30")
    workbook.save(workbook_path)
    os.chmod(workbook_path, 0o600)

    result = validate_workbook(workbook_path, model["manifest"], require_complete=True)
    assert result["status"] == "COMPLETE"
    assert result["summary"] == {"approved": 3, "deferred": 0, "pending": 0}


def test_data_owner_pack_rejects_edited_evidence_and_invalid_variant(recovery_source, tmp_path):
    recovery_manifest = build_manifest(recovery_source)
    model = build_pack_model(recovery_source, recovery_manifest)
    workbook_path = tmp_path / "decision-pack.xlsx"
    write_private_workbook(workbook_path, model)

    from openpyxl import load_workbook

    workbook = load_workbook(workbook_path)
    sheet = workbook[SHEET_MODIFIED]
    headers = {cell.value: cell.column for cell in sheet[1]}
    sheet.cell(2, headers["employee_name"], "Tampered")
    workbook.save(workbook_path)
    with pytest.raises(DecisionPackError, match="displayed evidence was edited"):
        validate_workbook(workbook_path, model["manifest"])

    write_private_workbook(workbook_path, model)
    workbook = load_workbook(workbook_path)
    sheet = workbook[SHEET_MODIFIED]
    headers = {cell.value: cell.column for cell in sheet[1]}
    sheet.cell(2, headers["decision"], "RESTORE_HISTORICAL_VARIANT")
    sheet.cell(2, headers["selected_variant_digest"], "not-a-generated-variant")
    sheet.cell(2, headers["rationale"], "Synthetic invalid choice")
    sheet.cell(2, headers["reviewer"], "Fixture Owner")
    sheet.cell(2, headers["decision_date"], "2026-08-30")
    workbook.save(workbook_path)
    with pytest.raises(DecisionPackError, match="variant selection is invalid"):
        validate_workbook(workbook_path, model["manifest"])
