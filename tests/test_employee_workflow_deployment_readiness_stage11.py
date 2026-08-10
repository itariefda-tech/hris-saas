import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from test_employee_movement_status_rehire_phase6 import rehire_phase6_db


def test_readiness_reports_complete_schema_and_scheduler_warning(rehire_phase6_db):
    conn = sqlite3.connect(rehire_phase6_db)
    conn.row_factory = sqlite3.Row
    try:
        result = presensi._employee_workflow_readiness_check(conn)
    finally:
        conn.close()

    assert result["ready"] is True
    assert result["manual_test_allowed"] is True
    assert result["blocker_count"] == 0
    assert {item["code"] for item in result["warnings"]} == {"sla_job_never_run"}


def test_successful_sla_run_clears_first_deployment_warning(rehire_phase6_db):
    conn = sqlite3.connect(rehire_phase6_db)
    conn.row_factory = sqlite3.Row
    try:
        job = presensi._run_employee_workflow_sla_job(conn)
        conn.commit()
        result = presensi._employee_workflow_readiness_check(conn)
    finally:
        conn.close()

    assert job["status"] == "SUCCESS"
    assert result["ready"] is True
    assert result["warning_count"] == 0
    assert result["operational"]["latest_sla_job"]["id"] == job["job_run_id"]


def test_readiness_on_uninitialized_database_is_blocked_without_mutation(tmp_path):
    db_path = tmp_path / "empty-workflow.db"
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        before = conn.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()[0]
        result = presensi._employee_workflow_readiness_check(conn)
        after = conn.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()[0]
    finally:
        conn.close()

    assert result["ready"] is False
    assert result["manual_test_allowed"] is False
    assert "missing_tables" in {item["code"] for item in result["blockers"]}
    assert before == after == 0


def test_stage11_cli_dry_run_apply_and_readiness_are_idempotent(rehire_phase6_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    runner = flask_app.test_cli_runner()

    dry_run = runner.invoke(args=["employee-workflow-migrate"])
    assert dry_run.exit_code == 0, dry_run.output
    dry_payload = json.loads(dry_run.output)
    assert dry_payload["applied"] is False
    assert dry_payload["after"]["ready"] is True

    applied = runner.invoke(args=["employee-workflow-migrate", "--apply"])
    assert applied.exit_code == 0, applied.output
    applied_payload = json.loads(applied.output)
    assert applied_payload["applied"] is True
    assert applied_payload["after"]["ready"] is True

    checked = runner.invoke(args=["employee-workflow-readiness-check", "--json-output"])
    assert checked.exit_code == 0, checked.output
    assert json.loads(checked.output)["manual_test_allowed"] is True


def test_stage11_runbook_contains_operational_stop_gates():
    runbook = (
        Path(__file__).resolve().parents[1]
        / "docs"
        / "08-REFERENCE"
        / "employee"
        / "EMPLOYEE_WORKFLOW_STAGE11_RUNBOOK.md"
    ).read_text(encoding="utf-8")

    assert "employee-workflow-migrate --apply" in runbook
    assert "employee-workflow-readiness-check --json-output" in runbook
    assert "employee-approval-sla-process" in runbook
    assert "PRAGMA integrity_check" in runbook
    assert "Uji manual terarah" in runbook
    assert "No-Go" in runbook
    assert "tidak pernah auto-approve" in runbook
