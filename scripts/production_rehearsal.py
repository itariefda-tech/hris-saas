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


def _seed_attendance_scheduler(db_path: Path) -> dict:
    _set_db(db_path)
    presensi._init_db()
    conn = presensi._db_connect()
    try:
        presensi._shift_r1h_install_legacy_test_contract_with_conn(conn)
        now = presensi._now_ts()
        tenant_id = 85100
        client_id = 85200
        site_id = 85300
        user_id = 85400
        employee_id = 85500
        shift_id = 85600
        assignment_id = 85700
        work_date = "2026-07-18"
        conn.execute(
            "INSERT INTO tenants (id, name, slug, organization_type, status, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (tenant_id, "Attendance Scheduler Rehearsal", "attendance-scheduler-rehearsal", "outsourcing_workforce", "active", now),
        )
        conn.execute(
            """
            INSERT INTO clients (
                id, tenant_id, name, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (client_id, tenant_id, "Rehearsal Client", "Jakarta", "client.rehearsal@test.local", "021", "PIC", "Ops", "0800", now),
        )
        conn.execute(
            "INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (site_id, tenant_id, client_id, "Rehearsal Site", "Asia/Jakarta", 1, now),
        )
        conn.execute(
            """
            INSERT INTO users (id, email, name, role, password_hash, is_active, tenant_id, client_id, site_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, "attendance.scheduler@test.local", "Scheduler Worker", "employee", "hash", 1, tenant_id, client_id, site_id, now),
        )
        conn.execute(
            """
            INSERT INTO employees (
                id, tenant_id, nik, name, email, no_hp, address, gender,
                status_nikah, is_active, client_id, site_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (employee_id, tenant_id, "NIK-SCHEDULER", "Scheduler Worker", "attendance.scheduler@test.local", "0800", "Jakarta", "M", "single", 1, client_id, site_id, now),
        )
        conn.execute(
            """
            INSERT INTO shifts (
                id, tenant_id, name, code, start_time, end_time, grace_minutes,
                minimum_work_minutes, is_overnight, is_off_day, is_active, created_at,
                scope_type, site_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'SITE', ?)
            """,
            (shift_id, tenant_id, "Day Shift", "DAY", "08:00", "17:00", 10, 420, 0, 0, 1, now, site_id),
        )
        conn.execute(
            """
            INSERT INTO assignments (
                id, tenant_id, employee_user_id, employee_id, client_id, site_id, branch_id,
                shift_id, start_date, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (assignment_id, tenant_id, user_id, employee_id, client_id, site_id, site_id, shift_id, "2026-07-01", "ACTIVE", now),
        )
        conn.execute(
            "INSERT INTO site_shift_availability (tenant_id, site_id, shift_id, is_default, is_active, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (tenant_id, site_id, shift_id, 1, 1, now),
        )
        policy = conn.execute(
            """
            SELECT p.id, v.id AS version_id
            FROM work_mode_policies p
            JOIN work_mode_policy_versions v ON v.id = p.current_version_id
            WHERE p.tenant_id IS NULL AND p.key = 'ONSITE'
            """
        ).fetchone()
        versioned_policy = presensi._work_mode_policy_version_by_id_with_conn(conn, int(policy["version_id"]))
        conn.execute(
            """
            INSERT INTO employee_rosters (
                tenant_id, employee_id, employee_user_id, assignment_id, client_id, site_id,
                shift_id, work_mode_policy_id, work_mode_policy_version_id, work_mode,
                work_mode_policy_snapshot, work_mode_resolution_provenance, published_at,
                roster_date, status, source, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'ONSITE', ?, ?, ?, ?, 'scheduled', 'rehearsal', ?)
            """,
            (
                tenant_id,
                employee_id,
                user_id,
                assignment_id,
                client_id,
                site_id,
                shift_id,
                int(policy["id"]),
                int(policy["version_id"]),
                json.dumps(presensi._work_mode_policy_snapshot(versioned_policy), ensure_ascii=True, sort_keys=True),
                json.dumps({"strategy": "scheduler_rehearsal", "fallback_used": False}, ensure_ascii=True, sort_keys=True),
                now,
                work_date,
                now,
            ),
        )
        conn.execute(
            """
            INSERT INTO employee_capability_attendance_rules (
                tenant_id, scope_type, site_id, shift_id, effective_from, auto_checkout, created_at
            ) VALUES (?, 'SITE', ?, ?, ?, 1, ?)
            """,
            (tenant_id, site_id, shift_id, "2026-07-01", now),
        )
        context = presensi._resolve_attendance_context_with_conn(conn, employee_id=employee_id, work_date=work_date)
        event = presensi._attendance_event_contract_from_payload(
            {
                "action": "checkin",
                "event_source": "self_service",
                "event_time": "2026-07-18 07:45:00",
                "work_date": work_date,
            },
            context=context,
        )
        checkin_event_id = presensi._insert_attendance_event_contract_with_conn(conn, event)
        conn.commit()
    finally:
        conn.close()
    return {
        "tenant_id": tenant_id,
        "employee_id": employee_id,
        "work_date": work_date,
        "checkin_event_id": int(checkin_event_id),
    }


def _run_auto_checkout_cli(db_path: Path, *, tenant_id: int, as_of: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.update(
        {
            "PRESENSI_DB_PATH": str(db_path),
            "FLASK_SECRET": "attendance-scheduler-rehearsal-secret",
            "ENABLE_SEED_DATA": "0",
            "DISABLE_PLATFORM_OWNER_SEED": "1",
        }
    )
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "flask",
            "--app",
            "app",
            "attendance-auto-checkout-process",
            "--as-of",
            as_of,
            "--tenant-id",
            str(tenant_id),
            "--json-output",
        ],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _attendance_scheduler_rehearsal(workdir: Path) -> dict:
    db_path = workdir / "attendance_scheduler_rehearsal.db"
    seed = _seed_attendance_scheduler(db_path)
    first = _run_auto_checkout_cli(db_path, tenant_id=seed["tenant_id"], as_of="2026-07-18T10:00:00+00:00")
    second = _run_auto_checkout_cli(db_path, tenant_id=seed["tenant_id"], as_of="2026-07-18T11:00:00+00:00")
    first_payload = json.loads(first.stdout) if first.returncode == 0 else {}
    second_payload = json.loads(second.stdout) if second.returncode == 0 else {}

    _set_db(db_path)
    calculation = presensi._canonical_attendance_calculation_run(
        employee_id=seed["employee_id"],
        start_date=seed["work_date"],
        end_date=seed["work_date"],
        final=True,
    )
    timesheet = presensi._canonical_timesheet_generate(
        employee_id=seed["employee_id"],
        period_start=seed["work_date"],
        period_end=seed["work_date"],
    )
    conn = presensi._db_connect()
    try:
        checkout_events = conn.execute(
            "SELECT id, event_time, source_request_id FROM attendance_events WHERE event_type = 'checkout' ORDER BY id"
        ).fetchall()
        attendance_rows = conn.execute(
            "SELECT action, method, date, time FROM attendance WHERE action = 'checkout' ORDER BY id"
        ).fetchall()
    finally:
        conn.close()

    expected_key = f"attendance-auto-checkout:{seed['checkin_event_id']}:{seed['work_date']}"
    day = calculation["days"][0]
    ok = all(
        [
            first.returncode == 0,
            second.returncode == 0,
            first_payload.get("created_count") == 1,
            first_payload.get("error_count") == 0,
            second_payload.get("candidate_count") == 0,
            len(checkout_events) == 1,
            len(attendance_rows) == 1,
            checkout_events[0]["source_request_id"] == expected_key,
            day.get("actual_checkout") == "17:00",
            day.get("early_checkin_minutes") == 15,
            timesheet.get("ready_for_ds3") is True,
        ]
    )
    return {
        "mode": "attendance-scheduler",
        "database": str(db_path),
        "seed": seed,
        "first_invocation": first_payload,
        "second_invocation": second_payload,
        "checkout_event_count": len(checkout_events),
        "attendance_checkout_count": len(attendance_rows),
        "source_request_id": checkout_events[0]["source_request_id"] if checkout_events else None,
        "calculation": {
            "status": day.get("status"),
            "actual_checkin": day.get("actual_checkin"),
            "actual_checkout": day.get("actual_checkout"),
            "early_checkin_minutes": day.get("early_checkin_minutes"),
        },
        "timesheet_ready": bool(timesheet.get("ready_for_ds3")),
        "stderr": [item for item in [first.stderr.strip(), second.stderr.strip()] if item],
        "ok": ok,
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
    parser.add_argument("--mode", choices=["sqlite", "postgres", "attendance-scheduler", "all"], default="sqlite")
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
    if args.mode in {"attendance-scheduler", "all"}:
        results.append(_attendance_scheduler_rehearsal(workdir))

    print(json.dumps({"results": results}, indent=2, ensure_ascii=True))
    if temp_ctx:
        temp_ctx.cleanup()
    return 0 if all(item.get("ok") or item.get("skipped") for item in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
