import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


@pytest.fixture()
def readiness_db(tmp_path, monkeypatch):
    db_path = tmp_path / "readiness.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("PRESENSI_DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-readiness-gates")
    presensi._init_db()
    return db_path


def _seed_ready_tenant() -> int:
    result = presensi._provision_tenant_foundation(
        tenant_name="Readiness Gates Tenant",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
    )
    tenant_id = int(result["tenant_id"])
    site = presensi._list_sites_for_tenant(tenant_id)[0]
    user_id = presensi._create_user(
        name="Readiness Employee",
        email="readiness.employee@test.local",
        role="employee",
        password="secret123",
        tenant_id=tenant_id,
        client_id=site.get("client_id"),
        site_id=site.get("id"),
        tier="enterprise",
    )
    presensi._create_employee(
        nik="READY-001",
        name="Readiness Employee",
        email="readiness.employee@test.local",
        no_hp="0812888000",
        address="Jakarta",
        gender="L",
        status_nikah="single",
        notes=None,
        site_id=int(site["id"]),
        client_id=int(site["client_id"]),
        tenant_id=tenant_id,
    )
    presensi._create_assignment(
        user_id,
        int(site["id"]),
        None,
        "Security Guard",
        "2026-06-01",
        None,
        "ACTIVE",
    )
    return tenant_id


def test_operator_readiness_checklist_exposes_production_gates(readiness_db):
    tenant_id = _seed_ready_tenant()

    payload = presensi._operator_readiness_checklist(tenant_id)

    assert payload["tenant_id"] == tenant_id
    gate_keys = {gate["key"] for gate in payload["gates"]}
    assert gate_keys == {
        "tenant_onboarding",
        "client_scope",
        "employee_assignment",
        "attendance_proof",
        "payroll_report_export",
        "audit_logging",
    }
    assert all("label" in gate and "detail" in gate for gate in payload["gates"])


def test_readiness_checklist_cli_returns_json(readiness_db):
    tenant_id = _seed_ready_tenant()
    flask_app = presensi.create_app()
    runner = flask_app.test_cli_runner()

    result = runner.invoke(args=["readiness-checklist", "--tenant-id", str(tenant_id), "--json-output"])

    assert result.exit_code in {0, 1}
    payload = json.loads(result.output)
    assert payload["tenant_id"] == tenant_id
    assert {gate["key"] for gate in payload["gates"]} >= {"tenant_onboarding", "audit_logging"}


def test_sqlite_backup_restore_rehearsal_script_runs(tmp_path):
    result = subprocess.run(
        [
            sys.executable,
            "scripts/production_rehearsal.py",
            "--mode",
            "sqlite",
            "--workdir",
            str(tmp_path),
        ],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    rehearsal = payload["results"][0]
    assert rehearsal["mode"] == "sqlite"
    assert rehearsal["ok"] is True
    assert rehearsal["counts"]["tenants"] >= 1
    assert rehearsal["smoke"]["login_status"] == 200
