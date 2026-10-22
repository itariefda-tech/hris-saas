"""GMI reference policy checks use disposable Payroll fixtures only."""
import json
import sqlite3

import pytest

from services.payroll_gmi_policy import (
    GmiReferenceError,
    GmiReferenceSnapshotService,
    POLICY_VERSION,
    SAMPLE_PROJECT_AUDIT_STATUS,
    SOURCE_RULES,
    calculate_pmr_corp_rate,
    install_schema,
    project_audit_status,
    reconcile_amounts,
)
from tests.test_payroll_batch1_safety import payroll  # noqa: F401
from tests.test_payroll_setup import pmr_setup  # noqa: F401


def test_confirmed_pmr_divisor_keeps_employee_schedule_separate():
    result = calculate_pmr_corp_rate(
        source_project="PMR Bitung", basic_salary="5000000", fix_ot="200000", project_schedule="21",
        employee_schedule="22", roster_workdays="20",
    )
    assert result["amount_unrounded"] == "247619.0476190476190476190476"
    assert result["project_schedule"] == "21"
    assert result["employee_schedule_roster_mismatch"] is True
    assert result["review_required"] is True
    assert result["final_net_pay"] is None


@pytest.mark.parametrize("bad", ["0", "-1", "21.5", 21.0, True])
def test_pmr_project_schedule_must_be_explicit_positive_integer(bad):
    with pytest.raises(GmiReferenceError, match="positive_integer_project_schedule_required|exact_decimal_required|invalid_decimal"):
        calculate_pmr_corp_rate(source_project="PMR Bitung", basic_salary="1", fix_ot="0", project_schedule=bad)


def test_confirmed_pmr_formula_cannot_be_extrapolated_to_the_other_sample_sites():
    assert SAMPLE_PROJECT_AUDIT_STATUS == {
        "PMR BITUNG": "USER_CONFIRMED",
        "PMR CENGKARENG": "OBSERVED_PATTERN",
        "ROYALINDO": "OBSERVED_PATTERN",
        "PAPERTECH": "MIXED_OPEN",
        "TORO": "OPEN_VERIFY",
    }
    assert project_audit_status("PMR Cengkareng")["policy_approved"] is False
    assert project_audit_status("Unknown Site")["audit_status"] == "UNMAPPED"
    with pytest.raises(GmiReferenceError, match="not_confirmed_for_project"):
        calculate_pmr_corp_rate(source_project="Papertech", basic_salary="1", fix_ot="0", project_schedule="21")


def test_unresolved_rules_stay_review_required():
    assert SOURCE_RULES["PMR_CORP_RATE"]["status"] == "USER_CONFIRMED"
    assert SOURCE_RULES["PAPERTECH_DAILY_PRORATION"]["status"] == "REVIEW_REQUIRED"
    assert SOURCE_RULES["PPH21"]["status"] == "REVIEW_REQUIRED"
    assert SOURCE_RULES["BPJS_RATE"]["formula"] is None


def test_reconciliation_uses_explicit_decimal_tolerance():
    assert reconcile_amounts(source_amount="100", engine_amount="100.02", tolerance="0.02")["status"] == "MATCH"
    assert reconcile_amounts(source_amount="100", engine_amount="100.03", tolerance="0.02")["status"] == "MISMATCH"


def test_immutable_reference_snapshot_keeps_lineage_and_policy_version(pmr_setup):
    fixture, source, directory, other_site = pmr_setup
    import app as app_module
    conn = app_module._db_connect()
    try:
        install_schema(conn)
        manifest = [{"project_label": "PMR BITUNG", "sheet": "REPORT", "source_row": 17,
                     "column_index": 12, "header": "Corp Rate"}]
        service = GmiReferenceSnapshotService(conn, fixture[1].tenant_id, 50300)
        row = service.create(period_start="2026-04-16", period_end="2026-05-15",
                             source_manifest=manifest,
                             inputs={"basic_salary": "5000000", "fix_ot": "200000", "project_schedule": "21"},
                             results={"corp_rate": "247619.0476190476190476190476"},
                             reconciliation={"status": "REVIEW_REQUIRED"})
        conn.commit()
        stored = dict(row)
        assert stored["policy_version"] == POLICY_VERSION
        assert stored["status"] == "REVIEW_REQUIRED"
        assert json.loads(stored["source_manifest_json"]) == manifest
        with pytest.raises(sqlite3.IntegrityError, match="immutable"):
            conn.execute("UPDATE payroll_gmi_reference_snapshots SET status='REFERENCE_ONLY' WHERE id=?", (stored["id"],))
        with pytest.raises(sqlite3.IntegrityError, match="immutable"):
            conn.execute("DELETE FROM payroll_gmi_reference_snapshots WHERE id=?", (stored["id"],))
    finally:
        conn.close()


def test_snapshot_rejects_foreign_site_and_missing_source_locator(pmr_setup):
    fixture, source, directory, other_site = pmr_setup
    import app as app_module
    conn = app_module._db_connect()
    try:
        install_schema(conn)
        common = dict(period_start="2026-04-16", period_end="2026-05-15", inputs={}, results={}, reconciliation={})
        with pytest.raises(GmiReferenceError, match="site_scope_denied"):
            GmiReferenceSnapshotService(conn, fixture[1].tenant_id, 999999).create(
                source_manifest=[{"project_label": "X", "sheet": "REPORT", "source_row": 1, "column_index": 1, "header": "A"}], **common)
        with pytest.raises(GmiReferenceError, match="source_locator_incomplete"):
            GmiReferenceSnapshotService(conn, fixture[1].tenant_id, 50300).create(
                source_manifest=[{"project_label": "X"}], **common)
    finally:
        conn.close()
