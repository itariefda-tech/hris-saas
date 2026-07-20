import pytest

import app as presensi
from tests.test_attendance_calculation_stage5 import (
    _seed_stage5_attendance_events,
    _seed_stage5_base,
)


def _actor(*, tenant_id: int = 50100, role: str = "hr_superadmin") -> presensi.User:
    return presensi.User(
        id=59800,
        email="ds3.approver@test.local",
        role=role,
        name="DS3 Approver",
        tier="enterprise",
        tenant_id=tenant_id,
    )


def _prepare_database(tmp_path, monkeypatch, *, with_final_attendance: bool = True):
    db_path = tmp_path / "canonical_timesheet_ds3.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        _seed_stage5_attendance_events(conn)
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tenant_id, tier, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                59800,
                "ds3.approver@test.local",
                "DS3 Approver",
                "hr_superadmin",
                "hash",
                1,
                50100,
                "enterprise",
                presensi._now_ts(),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    if with_final_attendance:
        result = presensi._canonical_attendance_calculation_run(
            employee_id=50500,
            start_date="2026-07-18",
            end_date="2026-07-18",
            final=True,
        )
        assert result["ready_for_ds1"] is True
        assert result["result_status"] == "final"
    return db_path


def test_ds3_generation_requires_final_complete_attendance(tmp_path, monkeypatch):
    _prepare_database(tmp_path, monkeypatch, with_final_attendance=False)

    missing = presensi._canonical_timesheet_generate(
        employee_id=50500,
        period_start="2026-07-18",
        period_end="2026-07-18",
        actor=_actor(),
    )

    assert missing["ready_for_ds3"] is False
    assert missing["blockers"][0]["code"] == "attendance_calculation_missing"

    draft = presensi._canonical_attendance_calculation_run(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-18",
    )
    assert draft["result_status"] == "draft"

    unready = presensi._canonical_timesheet_generate(
        employee_id=50500,
        period_start="2026-07-18",
        period_end="2026-07-18",
        actor=_actor(),
    )

    assert unready["ready_for_ds3"] is False
    assert unready["blockers"][0]["code"] == "attendance_calculation_not_final"


def test_ds3_approval_locks_snapshot_and_reopen_appends_version(tmp_path, monkeypatch):
    _prepare_database(tmp_path, monkeypatch)
    actor = _actor()

    generated = presensi._canonical_timesheet_generate(
        employee_id=50500,
        period_start="2026-07-18",
        period_end="2026-07-18",
        actor=actor,
    )
    repeated = presensi._canonical_timesheet_generate(
        employee_id=50500,
        period_start="2026-07-18",
        period_end="2026-07-18",
        actor=actor,
    )

    assert generated["ready_for_ds3"] is True
    assert generated["timesheet_version"] == 1
    assert generated["status"] == "draft"
    assert len(generated["entries"]) == 1
    assert generated["entries"][0]["lifecycle_status"] == "final"
    assert generated["summary"]["source_row_count"] == 1
    assert repeated["id"] == generated["id"]
    assert repeated["idempotent"] is True

    submitted = presensi._transition_timesheet(
        generated["id"],
        action="SUBMIT",
        actor=actor,
    )
    approved = presensi._transition_timesheet(
        generated["id"],
        action="APPROVE",
        actor=actor,
        note="Daily result verified.",
    )

    assert submitted["status"] == "submitted"
    assert approved["status"] == "approved"
    assert approved["approved_at"]
    assert approved["locked_at"]
    assert [item["action"] for item in approved["history"]] == [
        "GENERATE",
        "SUBMIT",
        "APPROVE",
    ]
    authority = presensi._approved_timesheet_for_period(
        employee_id=50500,
        period_start="2026-07-18",
        period_end="2026-07-18",
        actor=actor,
    )
    assert authority["id"] == approved["id"]
    conn = presensi._db_connect()
    try:
        source = conn.execute(
            "SELECT lifecycle_status, locked_at FROM attendance_calculations WHERE id = ?",
            (approved["source_calculation_ids"][0],),
        ).fetchone()
    finally:
        conn.close()
    assert source["lifecycle_status"] == "locked"
    assert source["locked_at"]

    with pytest.raises(ValueError, match="timesheet_approved_immutable"):
        presensi._canonical_timesheet_generate(
            employee_id=50500,
            period_start="2026-07-18",
            period_end="2026-07-18",
            actor=actor,
        )

    reopened = presensi._canonical_timesheet_generate(
        employee_id=50500,
        period_start="2026-07-18",
        period_end="2026-07-18",
        actor=actor,
        reopen_reason="Approved correction requires a new review.",
    )

    assert reopened["timesheet_version"] == 2
    assert reopened["status"] == "draft"
    assert reopened["reopened_from_id"] == approved["id"]
    assert reopened["history"][0]["action"] == "REOPEN"
    assert presensi._get_timesheet(approved["id"], actor=actor)["is_active"] is False


def test_ds3_reject_requires_reason_and_can_be_resubmitted(tmp_path, monkeypatch):
    _prepare_database(tmp_path, monkeypatch)
    actor = _actor()
    generated = presensi._canonical_timesheet_generate(
        employee_id=50500,
        period_start="2026-07-18",
        period_end="2026-07-18",
        actor=actor,
    )
    presensi._transition_timesheet(generated["id"], action="SUBMIT", actor=actor)

    with pytest.raises(ValueError, match="timesheet_rejection_reason_required"):
        presensi._transition_timesheet(generated["id"], action="REJECT", actor=actor)

    rejected = presensi._transition_timesheet(
        generated["id"],
        action="REJECT",
        actor=actor,
        note="Missing supporting evidence.",
    )
    resubmitted = presensi._transition_timesheet(
        generated["id"],
        action="SUBMIT",
        actor=actor,
    )

    assert rejected["status"] == "rejected"
    assert rejected["rejection_reason"] == "Missing supporting evidence."
    assert resubmitted["status"] == "submitted"


def test_ds3_approval_rejects_stale_attendance_source(tmp_path, monkeypatch):
    _prepare_database(tmp_path, monkeypatch)
    actor = _actor()
    generated = presensi._canonical_timesheet_generate(
        employee_id=50500,
        period_start="2026-07-18",
        period_end="2026-07-18",
        actor=actor,
    )
    presensi._transition_timesheet(generated["id"], action="SUBMIT", actor=actor)
    recalculated = presensi._canonical_attendance_calculation_run(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-18",
        final=True,
    )
    assert recalculated["days"][0]["result_version"] == 2

    with pytest.raises(ValueError, match="timesheet_source_stale"):
        presensi._transition_timesheet(
            generated["id"],
            action="APPROVE",
            actor=actor,
        )


def test_ds3_enforces_tenant_scope_and_data_quality(tmp_path, monkeypatch):
    _prepare_database(tmp_path, monkeypatch)
    generated = presensi._canonical_timesheet_generate(
        employee_id=50500,
        period_start="2026-07-18",
        period_end="2026-07-18",
        actor=_actor(),
    )

    with pytest.raises(PermissionError, match="timesheet_tenant_scope_denied"):
        presensi._get_timesheet(generated["id"], actor=_actor(tenant_id=59999))

    report = presensi._timesheet_data_quality_report()

    assert report["contract_version"] == presensi.TIMESHEET_VERSION
    assert report["ready_for_ds3"] is True
    assert report["blocker_count"] == 0


def test_ds3_approved_csv_export_uses_canonical_snapshot(tmp_path, monkeypatch):
    _prepare_database(tmp_path, monkeypatch)
    actor = _actor()
    generated = presensi._canonical_timesheet_generate(
        employee_id=50500,
        period_start="2026-07-18",
        period_end="2026-07-18",
        actor=actor,
    )
    presensi._transition_timesheet(generated["id"], action="SUBMIT", actor=actor)
    presensi._transition_timesheet(generated["id"], action="APPROVE", actor=actor)

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    client = flask_app.test_client()
    with client.session_transaction() as session:
        session["user"] = {
            "id": actor.id,
            "email": actor.email,
            "name": actor.name,
            "role": actor.role,
            "tenant_id": actor.tenant_id,
            "tier": actor.tier,
        }

    response = client.get(f"/api/timesheets/{generated['id']}/export.csv")
    list_response = client.get("/api/timesheets?status=approved")

    assert response.status_code == 200
    assert response.mimetype == "text/csv"
    assert "timesheet_50500_2026-07-18_2026-07-18_v1.csv" in response.headers["Content-Disposition"]
    csv_text = response.get_data(as_text=True)
    assert "attendance_calculation_id" in csv_text
    assert "2026-07-18" in csv_text
    assert list_response.status_code == 200
    assert list_response.get_json()["data"][0]["id"] == generated["id"]
