from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import app as presensi


def _set_db(path: Path) -> None:
    presensi.DB_PATH = str(path)
    os.environ["PRESENSI_DB_PATH"] = str(path)
    os.environ.setdefault("FLASK_SECRET", "staff-ho-seed-local-secret")


def _create_employee_with_scope(
    *,
    tenant_id: int,
    email: str,
    name: str,
    nik: str,
    phone: str,
    site_id: int,
    client_id: int,
    scope_label: str,
) -> dict:
    presensi._create_employee(
        nik=nik,
        name=name,
        email=email,
        no_hp=phone,
        address="Jakarta",
        gender="Laki-laki",
        status_nikah="Belum menikah",
        notes=scope_label,
        site_id=site_id,
        client_id=client_id,
        tenant_id=tenant_id,
    )
    user_id = presensi._create_user(
        name=name,
        email=email,
        role="employee",
        password="secret123",
        must_change_password=1,
        tenant_id=tenant_id,
        client_id=client_id,
        site_id=site_id,
        tier="enterprise",
    )
    assignment_id = presensi._create_assignment(
        user_id,
        site_id,
        None,
        scope_label,
        "2026-06-01",
        None,
        "ACTIVE",
    )
    return {
        "email": email,
        "user_id": user_id,
        "site_id": site_id,
        "client_id": client_id,
        "assignment_id": assignment_id,
    }


def seed_staff_ho(db_path: Path) -> dict:
    _set_db(db_path)
    presensi._init_db()
    result = presensi._provision_tenant_foundation(
        tenant_name="Staff HO Production-like Seed Tenant",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        initial_admin_email="staff.ho.seed.admin@test.local",
        initial_admin_name="Staff HO Seed Admin",
    )
    tenant_id = int(result["tenant_id"])
    presensi._set_tenant_ho_attendance_enabled(tenant_id, True)
    ho_status = presensi._internal_ho_scope_status(tenant_id, create=True)
    customer_site = next(
        site for site in presensi._list_sites_for_tenant(tenant_id)
        if presensi._normalize_workforce_scope_type(site.get("scope_type")) == presensi.WORKFORCE_SCOPE_CUSTOMER
    )
    staff_ho = _create_employee_with_scope(
        tenant_id=tenant_id,
        email="seed.staff.ho@test.local",
        name="Seed Staff HO",
        nik="SEED-HO-001",
        phone="081277700001",
        site_id=int(ho_status["site"]["id"]),
        client_id=int(ho_status["client"]["id"]),
        scope_label="Staff HO",
    )
    staff_outsource = _create_employee_with_scope(
        tenant_id=tenant_id,
        email="seed.staff.outsource@test.local",
        name="Seed Staff Outsource",
        nik="SEED-OUT-001",
        phone="081277700002",
        site_id=int(customer_site["id"]),
        client_id=int(customer_site["client_id"]),
        scope_label="Staff Outsource",
    )
    checklist = presensi._internal_ho_operator_checklist(tenant_id)
    return {
        "ok": checklist["ready"],
        "db_path": str(db_path),
        "tenant_id": tenant_id,
        "ho_scope": {
            "client_id": int(ho_status["client"]["id"]),
            "site_id": int(ho_status["site"]["id"]),
            "policy_id": int(ho_status["policy"]["policy_id"]),
        },
        "staff_ho": staff_ho,
        "staff_outsource": staff_outsource,
        "checklist": checklist,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed a production-like Staff HO outsource tenant.")
    parser.add_argument("--db", required=True, help="SQLite database path to seed.")
    args = parser.parse_args()
    payload = seed_staff_ho(Path(args.db).resolve())
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0 if payload.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
