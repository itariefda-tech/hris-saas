import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


@pytest.fixture()
def shift3_db(tmp_path, monkeypatch):
    db_path = tmp_path / "shift3.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    conn = presensi._db_connect()
    presensi._shift_r1h_install_legacy_test_contract_with_conn(conn)
    conn.commit()
    conn.close()
    tenant_a = presensi._provision_tenant(
        "Resolver Tenant A",
        presensi.TENANT_ORG_OUTSOURCING,
        slug="resolver-tenant-a",
    )
    tenant_b = presensi._provision_tenant(
        "Resolver Tenant B",
        presensi.TENANT_ORG_OUTSOURCING,
        slug="resolver-tenant-b",
    )
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO clients (
                id, tenant_id, name, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, created_at
            )
            VALUES
                (9101, ?, 'Resolver Client A', 'Jakarta', 'a@test.local',
                 '021', 'PIC A', 'Ops', '0811', ?),
                (9201, ?, 'Resolver Client B', 'Bandung', 'b@test.local',
                 '022', 'PIC B', 'Ops', '0822', ?)
            """,
            (tenant_a, presensi._now_ts(), tenant_b, presensi._now_ts()),
        )
        conn.execute(
            """
            INSERT INTO sites (
                id, tenant_id, client_id, name, timezone, is_active, created_at
            ) VALUES
                (9101, ?, 9101, 'Resolver Site A', 'Asia/Jakarta', 1, ?),
                (9201, ?, 9201, 'Resolver Site B', 'Asia/Jakarta', 1, ?)
            """,
            (tenant_a, presensi._now_ts(), tenant_b, presensi._now_ts()),
        )
        conn.execute(
            """
            INSERT INTO users (
                id, tenant_id, email, name, role, password_hash,
                is_active, tier, created_at
            ) VALUES (
                9101, ?, 'resolver.worker@test.local', 'Resolver Worker',
                'employee', 'hash', 1, 'enterprise', ?
            )
            """,
            (tenant_a, presensi._now_ts()),
        )
        conn.execute(
            """
            INSERT INTO employees (
                id, tenant_id, nik, name, email, no_hp, address, gender,
                status_nikah, is_active, client_id, site_id, created_at
            ) VALUES (
                9102, ?, 'RESOLVER-001', 'Resolver Worker',
                'resolver.worker@test.local', '0800', '-', 'L',
                'single', 1, 9101, 9101, ?
            )
            """,
            (tenant_a, presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()
    shift_a = presensi._create_shift(
        "Resolver Shift A", "08:00", "17:00", 5, tenant_id=tenant_a,
        minimum_work_minutes=420, scope_type="SITE", site_id=9101,
    )
    shift_b = presensi._create_shift(
        "Resolver Shift B", "09:00", "18:00", 5, tenant_id=tenant_b,
        minimum_work_minutes=420, scope_type="SITE", site_id=9201,
    )
    inactive_shift = presensi._create_shift(
        "Resolver Inactive", "07:00", "16:00", 5, tenant_id=tenant_a,
        minimum_work_minutes=420, is_active=0, scope_type="SITE", site_id=9101,
    )
    return {
        "tenant_a": tenant_a,
        "tenant_b": tenant_b,
        "shift_a": shift_a,
        "shift_b": shift_b,
        "inactive_shift": inactive_shift,
    }


def _insert_assignment(
    *,
    shift_id,
    start_date="2026-01-01",
    end_date=None,
    status="ACTIVE",
    tenant_id=None,
):
    conn = presensi._db_connect()
    try:
        cur = conn.execute(
            """
            INSERT INTO assignments (
                tenant_id, employee_id, employee_user_id, client_id, site_id, branch_id,
                shift_id, start_date, end_date, status, created_at, updated_at
            ) VALUES (?, 9102, 9101, 9101, 9101, 9101, ?, ?, ?, ?, ?, ?)
            """,
            (
                tenant_id,
                shift_id,
                start_date,
                end_date,
                status,
                presensi._now_ts(),
                presensi._now_ts(),
            ),
        )
        conn.commit()
        return int(cur.lastrowid)
    finally:
        conn.close()


def _insert_roster(*, tenant_id, shift_id, roster_date, assignment_id=None):
    conn = presensi._db_connect()
    try:
        policy_result = presensi._resolve_work_mode_policy_strict_with_conn(
            conn,
            tenant_id=tenant_id,
            work_mode="ONSITE",
        )
        assert policy_result["ok"] is True
        policy_id = int(policy_result["policy"]["id"])
    finally:
        conn.close()
    return presensi._upsert_employee_roster(
        {
            "tenant_id": tenant_id,
            "employee_id": 9102,
            "employee_user_id": 9101,
            "assignment_id": assignment_id,
            "client_id": 9101,
            "site_id": 9101,
            "shift_id": shift_id,
            "work_mode_policy_id": policy_id,
            "work_mode": "ONSITE",
            "roster_date": roster_date,
            "status": "scheduled",
            "source": "shift3_test",
        }
    )


def test_shift3_ended_assignment_is_not_a_runtime_schedule_after_r1d(shift3_db):
    _insert_assignment(
        tenant_id=shift3_db["tenant_a"],
        shift_id=shift3_db["shift_a"],
        start_date="2026-01-01",
        end_date="2026-01-31",
        status="ENDED",
    )

    plan = presensi._resolve_employee_work_plan(9101, "2026-01-15")
    contract = presensi._work_plan_contract(plan)

    assert plan["assignment_id"] is None
    assert plan["resolution_reason"] == "employee_roster_missing"
    assert plan["resolution_provenance"]["fallback_used"] is False
    assert contract["ready"] is False


def test_shift3_assignment_overlap_does_not_enter_runtime_resolver_after_r1d(shift3_db):
    _insert_assignment(
        tenant_id=shift3_db["tenant_a"],
        shift_id=shift3_db["shift_a"],
        start_date="2026-02-01",
        end_date="2026-02-28",
        status="ENDED",
    )
    _insert_assignment(
        tenant_id=shift3_db["tenant_a"],
        shift_id=shift3_db["shift_a"],
        start_date="2026-02-15",
        status="ACTIVE",
    )

    plan = presensi._resolve_employee_work_plan(9101, "2026-02-20")

    assert plan["ready"] is False
    assert plan["resolution_reason"] == "employee_roster_missing"
    assert plan["resolution_provenance"]["candidate_count"] == 0
    assert {item["code"] for item in plan["blockers"]} == {"employee_roster_missing"}


@pytest.mark.parametrize("shift_key, blocker", [
    ("inactive_shift", "shift_inactive"),
    ("shift_b", "shift_tenant_mismatch"),
])
def test_shift3_unsafe_assignment_shift_references_are_not_consulted_after_r1d(
    shift3_db,
    shift_key,
    blocker,
):
    _insert_assignment(
        tenant_id=shift3_db["tenant_a"],
        shift_id=shift3_db[shift_key],
    )

    plan = presensi._resolve_employee_work_plan(9101, "2026-03-01")

    assert plan["ready"] is False
    assert blocker not in {item["code"] for item in plan["blockers"]}
    assert "employee_roster_missing" in {item["code"] for item in plan["blockers"]}


def test_shift3_policy_time_rules_are_retired_and_shift_grace_wins(shift3_db):
    assignment_id = _insert_assignment(
        tenant_id=shift3_db["tenant_a"],
        shift_id=shift3_db["shift_a"],
    )
    _insert_roster(
        tenant_id=shift3_db["tenant_a"],
        shift_id=shift3_db["shift_a"],
        roster_date="2026-03-01",
        assignment_id=assignment_id,
    )
    conn = presensi._db_connect()
    try:
        cur = conn.execute(
            """
            INSERT INTO employee_capability_attendance_rules (
                tenant_id, scope_type, client_id, site_id, shift_id,
                effective_from, work_duration_minutes, grace_minutes,
                late_threshold_minutes, cutoff_time, created_at, updated_at
            ) VALUES (?, 'SITE', 9101, 9101, ?, '2026-01-01',
                      450, 12, 20, '10:30', ?, ?)
            """,
            (
                shift3_db["tenant_a"],
                shift3_db["shift_a"],
                presensi._now_ts(),
                presensi._now_ts(),
            ),
        )
        policy_id = int(cur.lastrowid)
        conn.commit()
    finally:
        conn.close()

    plan = presensi._resolve_employee_work_plan(9101, "2026-03-01")
    contract = presensi._work_plan_contract(plan)

    assert plan["assignment_id"] == assignment_id
    assert contract["scheduled_start"] == "08:00"
    assert contract["scheduled_end"] == "17:00"
    assert contract["grace_minutes"] == 5
    assert contract["late_threshold_minutes"] == 0
    assert contract["allowed_late_minutes"] == 5
    assert contract["minimum_work_minutes"] == 450
    assert contract["attendance_policy_id"] == policy_id
    assert contract["attendance_policy_match"] == "shift_specific"


def test_shift3_roster_override_has_explicit_provenance(shift3_db):
    assignment_id = _insert_assignment(
        tenant_id=shift3_db["tenant_a"],
        shift_id=shift3_db["shift_a"],
    )
    roster_id = _insert_roster(
        tenant_id=shift3_db["tenant_a"],
        shift_id=shift3_db["shift_a"],
        roster_date="2026-03-01",
        assignment_id=assignment_id,
    )

    plan = presensi._resolve_employee_work_plan(9101, "2026-03-01")

    assert plan["source"] == "roster"
    assert plan["resolution_reason"] == "roster_date_override"
    assert plan["resolution_provenance"]["strategy"] == "employee_roster_business_date"
    assert plan["resolution_provenance"]["roster_id"] == roster_id
    assert plan["ready"] is True


def test_shift3_work_plan_resolves_by_employee_without_user_compatibility(shift3_db):
    assignment_id = _insert_assignment(
        tenant_id=shift3_db["tenant_a"],
        shift_id=shift3_db["shift_a"],
    )
    roster_id = _insert_roster(
        tenant_id=shift3_db["tenant_a"],
        shift_id=shift3_db["shift_a"],
        roster_date="2026-03-02",
        assignment_id=assignment_id,
    )
    conn = presensi._db_connect()
    try:
        plan = presensi._resolve_employee_work_plan_with_conn(
            conn,
            None,
            "2026-03-02",
            employee_id=9102,
        )
    finally:
        conn.close()

    assert plan["ready"] is True
    assert plan["employee_id"] == 9102
    assert plan["employee_user_id"] is None
    assert plan["resolution_provenance"]["roster_id"] == roster_id


def test_shift3_does_not_use_site_default_as_live_resolver_fallback(shift3_db):
    presensi._set_site_shift_availability(
        9101,
        [shift3_db["shift_a"]],
        shift3_db["shift_a"],
        tenant_id=shift3_db["tenant_a"],
    )
    _insert_assignment(
        tenant_id=shift3_db["tenant_a"],
        shift_id=None,
    )

    plan = presensi._resolve_employee_work_plan(9101, "2026-03-01")

    assert plan["shift_id"] is None
    assert plan["ready"] is False
    assert "employee_roster_missing" in {item["code"] for item in plan["blockers"]}


def test_shift3_ignores_policy_owned_by_another_tenant(shift3_db):
    _insert_assignment(
        tenant_id=shift3_db["tenant_a"],
        shift_id=shift3_db["shift_a"],
    )
    _insert_roster(
        tenant_id=shift3_db["tenant_a"],
        shift_id=shift3_db["shift_a"],
        roster_date="2026-03-01",
    )
    conn = presensi._db_connect()
    try:
        cur = conn.execute(
            """
            INSERT INTO employee_capability_attendance_rules (
                tenant_id, scope_type, client_id, site_id, shift_id,
                effective_from, grace_minutes, late_threshold_minutes,
                created_at, updated_at
            ) VALUES (?, 'SITE', 9101, 9101, ?, '2026-01-01', 99, 99, ?, ?)
            """,
            (
                shift3_db["tenant_b"],
                shift3_db["shift_a"],
                presensi._now_ts(),
                presensi._now_ts(),
            ),
        )
        foreign_policy_id = int(cur.lastrowid)
        conn.commit()
    finally:
        conn.close()

    contract = presensi._work_plan_contract(
        presensi._resolve_employee_work_plan(9101, "2026-03-01")
    )

    assert contract["attendance_policy_id"] != foreign_policy_id
    assert contract["grace_minutes"] == 5
    assert contract["late_threshold_minutes"] == 0


def test_shift3_has_no_hidden_nine_am_fallback(shift3_db):
    assert presensi._late_cutoff_minutes_for_assignment({}) is None
    assert presensi.calculate_late(11 * 60, {}) == 0
    assert presensi._is_late_checkin(11 * 60, {}) is False
    assert presensi._late_category_for_checkin(11 * 60, {}) == "ON_TIME"
