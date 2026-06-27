from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import app as presensi


def _set_db(path: Path) -> None:
    presensi.DB_PATH = str(path)
    os.environ["PRESENSI_DB_PATH"] = str(path)
    os.environ.setdefault("FLASK_SECRET", "rehearsal-local-secret")


def _seed_sqlite(db_path: Path) -> dict:
    _set_db(db_path)
    presensi._init_db()
    result = presensi._provision_tenant_foundation(
        tenant_name="Production Rehearsal Tenant",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
    )
    tenant_id = result["tenant_id"]
    site = presensi._list_sites_for_tenant(tenant_id)[0]
    user_id = presensi._create_user(
        name="Rehearsal Employee",
        email="rehearsal.employee@test.local",
        role="employee",
        password="secret123",
        tenant_id=tenant_id,
        client_id=site.get("client_id"),
        site_id=site.get("id"),
        tier="enterprise",
    )
    presensi._create_employee(
        nik="REHEARSAL-001",
        name="Rehearsal Employee",
        email="rehearsal.employee@test.local",
        no_hp="0812999000",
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
    return {"tenant_id": tenant_id, "site_id": int(site["id"]), "employee_user_id": user_id}


def _smoke_sqlite(db_path: Path, tenant_id: int) -> dict:
    _set_db(db_path)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    checklist = presensi._operator_readiness_checklist(tenant_id)
    with flask_app.test_client() as client:
        login = client.post(
            "/api/auth/login",
            json={
                "identifier": "rehearsal.employee@test.local",
                "password": "secret123",
                "login_type": "email",
            },
        )
        employee_home = client.get("/dashboard/pegawai-enterprise")
        readiness = client.get("/api/attendance/readiness?action=checkin&method=gps")
    return {
        "checklist_ready": bool(checklist.get("ready")),
        "login_status": login.status_code,
        "employee_home_status": employee_home.status_code,
        "attendance_readiness_status": readiness.status_code,
    }


def _sqlite_rehearsal(workdir: Path) -> dict:
    source = workdir / "rehearsal_source.db"
    backup = workdir / "rehearsal_backup.db"
    restored = workdir / "rehearsal_restored.db"
    seed = _seed_sqlite(source)
    shutil.copy2(source, backup)
    shutil.copy2(backup, restored)
    smoke = _smoke_sqlite(restored, int(seed["tenant_id"]))
    with sqlite3.connect(restored) as conn:
        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ["tenants", "users", "employees", "assignments", "audit_logs"]
        }
    return {
        "mode": "sqlite",
        "source": str(source),
        "backup": str(backup),
        "restored": str(restored),
        "seed": seed,
        "counts": counts,
        "smoke": smoke,
        "ok": smoke["login_status"] == 200 and smoke["employee_home_status"] in {200, 302},
    }


def _postgres_rehearsal_available() -> tuple[bool, str]:
    if not os.environ.get("POSTGRES_REHEARSAL_URL"):
        return False, "POSTGRES_REHEARSAL_URL is not set"
    if not shutil.which("psql"):
        return False, "psql is not available"
    if not shutil.which("pg_dump"):
        return False, "pg_dump is not available"
    return True, "available"


def _postgres_rehearsal() -> dict:
    available, reason = _postgres_rehearsal_available()
    if not available:
        return {"mode": "postgres", "ok": False, "skipped": True, "reason": reason}
    url = os.environ["POSTGRES_REHEARSAL_URL"]
    check = subprocess.run(["psql", url, "-c", "select 1"], capture_output=True, text=True, check=False)
    return {
        "mode": "postgres",
        "ok": check.returncode == 0,
        "skipped": False,
        "psql_returncode": check.returncode,
        "stderr": check.stderr.strip(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Production cutover rehearsal helper.")
    parser.add_argument("--mode", choices=["sqlite", "postgres", "all"], default="sqlite")
    parser.add_argument("--workdir", default=None)
    args = parser.parse_args()

    temp_ctx = tempfile.TemporaryDirectory() if not args.workdir else None
    workdir = Path(args.workdir or temp_ctx.name)
    workdir.mkdir(parents=True, exist_ok=True)

    results = []
    if args.mode in {"sqlite", "all"}:
        results.append(_sqlite_rehearsal(workdir))
    if args.mode in {"postgres", "all"}:
        results.append(_postgres_rehearsal())

    print(json.dumps({"results": results}, indent=2, ensure_ascii=True))
    if temp_ctx:
        temp_ctx.cleanup()
    return 0 if all(item.get("ok") or item.get("skipped") for item in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
