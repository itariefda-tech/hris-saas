import json
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from repositories.employee import EmployeeCore7Repository


CONTRACT_PATH = (
    Path(__file__).resolve().parent
    / "fixtures"
    / "assignment"
    / "employee_readiness_phase_a.json"
)


@pytest.fixture()
def readiness_phase_a_db(tmp_path, monkeypatch):
    db_path = tmp_path / "assignment-readiness-phase-a.db"
    monkeypatch.setenv("FLASK_SECRET", "phase-a-synthetic-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        INSERT OR IGNORE INTO tenants (
            id, name, slug, organization_type, status, created_at
        ) VALUES (701, 'Synthetic Phase A', 'synthetic-phase-a', 'company', 'active', CURRENT_TIMESTAMP)
        """
    )
    conn.execute(
        """
        INSERT INTO employees (
            id, nik, employee_number, name, full_name, email, no_hp, address,
            gender, status_nikah, is_active, tenant_id, created_at
        ) VALUES (
            70101, 'SYN-A-001', 'SYN-A-001', 'Synthetic Employee',
            'Synthetic Employee', 'phase-a.employee@example.invalid',
            '081700000001', 'Synthetic Address', 'male', 'single', 0, 701,
            CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO employee_employments (
            employee_id, tenant_id, employee_number, employment_status,
            join_date, work_email, work_phone, migration_source, created_at
        ) VALUES (
            70101, 701, 'SYN-A-001', 'active', '2026-08-01',
            'phase-a.employee@example.invalid', '081700000001',
            'phase_a_synthetic', CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    conn.close()
    return db_path


def _load_contract() -> dict:
    return json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))


def _contract_candidate(case: dict, contract: dict) -> tuple[bool, str]:
    if case["deleted_or_archived"]:
        return False, "employee_not_current"
    if case["employment_status"] not in set(contract["eligible_statuses"]):
        return False, "employment_status_not_eligible"
    if int(case["completeness_percent"]) < int(contract["threshold_percent"]):
        return False, "profile_completeness_below_threshold"
    if not case["critical_fields_complete"]:
        return False, "critical_field_incomplete"
    return True, "ready"


def test_phase_a_contract_fixture_freezes_readiness_matrix_without_account_dependency():
    contract = _load_contract()

    assert contract["threshold_percent"] == 40
    assert contract["first_passing_discrete_percent"] == 50
    assert contract["critical_fields"] == [
        "tenant_id",
        "employee_number",
        "full_name",
        "canonical_email",
        "primary_phone",
        "primary_registered_address",
        "join_date",
        "department_id",
        "position_id",
    ]
    assert [round(done * 100 / 6) for done in range(7)] == [0, 17, 33, 50, 67, 83, 100]

    results = {}
    for case in contract["cases"]:
        actual_candidate, actual_reason = _contract_candidate(case, contract)
        assert actual_candidate is case["expected_candidate"], case["key"]
        assert actual_reason == case["expected_reason"], case["key"]
        results[case["key"]] = actual_candidate

    assert results["active_ready_without_account"] is True
    assert results["active_ready_with_account"] is True


def test_phase_a_reproduces_active_directory_employee_missing_from_assignment_selector(
    readiness_phase_a_db,
):
    conn = presensi._db_connect()
    try:
        directory = EmployeeCore7Repository(conn).search_directory(
            tenant_id=701,
            filters={},
            page=1,
            per_page=25,
        )
        employee = directory["items"][0]
        counts_before = {
            "users": int(conn.execute("SELECT COUNT(*) FROM users WHERE tenant_id=701").fetchone()[0]),
            "assignments": int(
                conn.execute("SELECT COUNT(*) FROM assignments WHERE tenant_id=701").fetchone()[0]
            ),
        }
    finally:
        conn.close()

    # Phase A historical characterization: the legacy User selector was empty for
    # this Employee. Phase D regression now proves the replacement Employee-owned
    # selector separately; this fixture remains evidence of the original defect.
    assert employee["directory_status"] == "active"
    assert employee["is_active"] == 0
    assert presensi._list_employee_users(tenant_id=701) == []
    assert counts_before == {"users": 0, "assignments": 0}
