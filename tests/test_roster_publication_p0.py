from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

import app as presensi
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app
from tests.test_duty_coverage_phase2_candidates import _prepare_phase2


def _actor(context: dict) -> presensi.User:
    return presensi.User(
        id=context["manager_id"],
        email=context["manager_email"],
        role="hr_superadmin",
        name="Publication Manager",
        tier="enterprise",
        tenant_id=context["tenant_id"],
    )


def _insert_assignment(conn: sqlite3.Connection, context: dict, employee_id: int, user_id: int) -> None:
    conn.execute(
        """
        INSERT INTO assignments(
            employee_id, employee_user_id, tenant_id, client_id, site_id,
            job_title, start_date, end_date, status, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, 'Publication UAT', '2026-08-20', '2026-08-21',
                  'ACTIVE', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        (
            employee_id,
            user_id,
            context["tenant_id"],
            context["client_id"],
            context["site_id"],
        ),
    )


def test_p0_publication_is_atomic_idempotent_and_gates_attendance(duty_coverage_app):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    _prepare_phase2(db_path, context, create_case=False)
    actor = _actor(context)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    _insert_assignment(conn, context, context["employee_id"], context["employee_user_id"])
    conn.commit()
    conn.close()

    with pytest.raises(ValueError, match="belum memiliki roster"):
        presensi._publish_employee_rosters(
            tenant_id=tenant_id,
            site_id=context["site_id"],
            employee_user_id=context["employee_user_id"],
            date_from="2026-08-20",
            date_to="2026-08-21",
            actor=actor,
        )

    conn = sqlite3.connect(db_path)
    assert conn.execute(
        "SELECT locked_at FROM employee_rosters WHERE id = ?", (context["roster_id"],)
    ).fetchone()[0] is None
    assert conn.execute("SELECT COUNT(*) FROM roster_publications").fetchone()[0] == 0
    conn.commit()
    conn.close()

    presensi._set_app_setting(
        presensi._tenant_app_setting_key(tenant_id, presensi.ROSTER_PUBLICATION_GATE_SETTING),
        True,
    )
    before = presensi._resolve_employee_work_plan(
        context["employee_user_id"], "2026-08-20"
    )
    assert before["source"] == "roster"
    assert before["ready"] is False
    assert {item["code"] for item in before["blockers"]} == {"roster_not_published"}

    dry_run = presensi._publish_employee_rosters(
        tenant_id=tenant_id,
        site_id=context["site_id"],
        employee_user_id=context["employee_user_id"],
        date_from="2026-08-20",
        date_to="2026-08-20",
        actor=actor,
        dry_run=True,
    )
    assert dry_run["status"] == "DRY_RUN"
    assert dry_run["roster_count"] == 1
    assert len(dry_run["source_checksum"]) == 64

    published = presensi._publish_employee_rosters(
        tenant_id=tenant_id,
        site_id=context["site_id"],
        employee_user_id=context["employee_user_id"],
        date_from="2026-08-20",
        date_to="2026-08-20",
        actor=actor,
        expected_source_checksum=dry_run["source_checksum"],
    )
    assert published["status"] == "PUBLISHED"
    assert published["employee_count"] == 1
    assert published["roster_count"] == 1
    assert published["idempotent_replay"] is False

    listed = presensi._list_employee_rosters(
        tenant_id=tenant_id,
        site_id=context["site_id"],
        employee_user_id=context["employee_user_id"],
        date_from="2026-08-20",
        date_to="2026-08-20",
    )
    assert listed[0]["lock_state"] == "published"
    assert listed[0]["active_publication_key"] == published["publication_key"]

    replay = presensi._publish_employee_rosters(
        tenant_id=tenant_id,
        site_id=context["site_id"],
        employee_user_id=context["employee_user_id"],
        date_from="2026-08-20",
        date_to="2026-08-20",
        actor=actor,
    )
    assert replay["id"] == published["id"]
    assert replay["idempotent_replay"] is True

    after = presensi._resolve_employee_work_plan(
        context["employee_user_id"], "2026-08-20"
    )
    assert after["source"] == "roster"
    assert after["ready"] is True
    assert after["resolution_provenance"]["publication_gate_enabled"] is True
    assert after["resolution_provenance"]["publication_key"] == published["publication_key"]

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    context_snapshot = {
        "identity": {
            "employee_id": context["employee_id"],
            "user_id": context["employee_user_id"],
            "employee_email": "publication@test.local",
        },
        "assignment": {
            "tenant_id": tenant_id,
            "client_id": context["client_id"],
            "site_id": context["site_id"],
        },
        "work_plan_contract": presensi._work_plan_contract(after),
    }
    event = presensi._attendance_event_contract_from_payload(
        {
            "event_type": "checkin",
            "event_source": "self_service",
            "event_time": "2026-08-20 07:00:00",
            "work_date": "2026-08-20",
            "source_request_id": "publication-provenance-test",
        },
        context=context_snapshot,
    )
    event_id = presensi._insert_attendance_event_contract_with_conn(conn, event)
    conn.commit()
    persisted_event = conn.execute(
        "SELECT roster_publication_key FROM attendance_events WHERE id=?", (event_id,)
    ).fetchone()
    conn.close()
    assert persisted_event["roster_publication_key"] == published["publication_key"]
    chain = presensi._roster_attendance_chain_verification(
        tenant_id=tenant_id,
        site_id=context["site_id"],
        work_date="2026-08-20",
    )
    assert chain["status"] == "EVIDENCE_RECORDED"
    assert chain["matched_event_count"] == 1
    assert chain["mismatched_event_count"] == 0

    history = presensi._list_roster_publications(tenant_id, site_id=context["site_id"])
    assert len(history) == 1
    assert history[0]["publication_key"] == published["publication_key"]
    assert history[0]["summary"]["roster_count"] == 1

    with application.test_client() as client:
        _login(client, context, role="hr_superadmin", user_id=0)
        history_page = client.get(
            "/dashboard/admin/rosters?roster_tab=lock&month=2026-08"
            f"&site_id={context['site_id']}"
        )
    assert history_page.status_code == 302
    assert "roster_tab=list" in history_page.location and "open_lock=1" in history_page.location
    with application.test_client() as client:
        _login(client, context, role="hr_superadmin", user_id=0)
        history_html = client.get(history_page.location).get_data(as_text=True)
    # Legacy list URLs now resolve to Daily; publication evidence remains in
    # the status modal and the dedicated detail endpoint.
    assert 'id="rosterPublicationInfoModal"' in history_html
    assert published["publication_key"] in history_html
    assert "Work Schedule 2026-08 sudah aktif" in history_html

    with application.test_client() as client:
        _login(client, context, role="hr_superadmin", user_id=0)
        detail = client.get(
            f"/dashboard/admin/rosters/publications/{published['publication_key']}"
        )
        exported = client.get(
            f"/dashboard/admin/rosters/publications/{published['publication_key']}/export.csv"
        )
        daily = client.get(
            "/dashboard/admin/rosters?roster_tab=list&month=2026-08"
            f"&site_id={context['site_id']}"
        )
    assert detail.status_code == 200
    assert "Export Data Tersimpan (CSV)" in detail.get_data(as_text=True)
    assert exported.status_code == 200
    assert "work_schedule_" in exported.headers["Content-Disposition"]
    assert published["publication_key"] in exported.get_data(as_text=True)
    assert "Work Schedule 2026-08 sudah aktif" in daily.get_data(as_text=True)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    publication = conn.execute("SELECT * FROM roster_publications").fetchone()
    item = conn.execute("SELECT * FROM roster_publication_items").fetchone()
    roster = conn.execute(
        "SELECT * FROM employee_rosters WHERE id = ?", (context["roster_id"],)
    ).fetchone()
    audit = conn.execute(
        "SELECT action, details_json FROM audit_logs WHERE entity_type='roster_publication'"
    ).fetchone()
    assert publication["locked_count"] == 1
    assert publication["approved_count"] == 1
    assert item["roster_id"] == context["roster_id"]
    assert roster["locked_at"] and roster["approved_at"]
    assert audit["action"] == "PUBLISH"
    assert json.loads(audit["details_json"])["publication_key"] == published["publication_key"]
    conn.execute(
        "UPDATE employee_rosters SET notes='drift', updated_at='2099-01-01 00:00:00' WHERE id = ?",
        (context["roster_id"],),
    )
    conn.commit()
    conn.close()

    drift = presensi._resolve_employee_work_plan(
        context["employee_user_id"], "2026-08-20"
    )
    assert drift["ready"] is False
    assert {item["code"] for item in drift["blockers"]} == {"roster_publication_drift"}
    drift_report = presensi._roster_publication_drift_report(tenant_id)
    assert drift_report["ok"] is False
    assert drift_report["issues"][0]["publication_key"] == published["publication_key"]
    first_monitor = presensi._process_roster_publication_monitor(tenant_id)
    second_monitor = presensi._process_roster_publication_monitor(tenant_id)
    assert first_monitor["notifications_created"] >= 1
    assert second_monitor["notifications_created"] == 0

    revised = presensi._publish_employee_rosters(
        tenant_id=tenant_id,
        site_id=context["site_id"],
        employee_user_id=context["employee_user_id"],
        date_from="2026-08-20",
        date_to="2026-08-20",
        actor=actor,
    )
    assert revised["superseded_publication_id"] == published["id"]
    assert revised["id"] != published["id"]
    conn = sqlite3.connect(db_path)
    statuses = conn.execute(
        "SELECT id, status, superseded_by_publication_id FROM roster_publications ORDER BY id"
    ).fetchall()
    conn.close()
    assert statuses == [
        (published["id"], "SUPERSEDED", revised["id"]),
        (revised["id"], "PUBLISHED", None),
    ]
    assert presensi._resolve_employee_work_plan(
        context["employee_user_id"], "2026-08-20"
    )["ready"] is True
    assert presensi._roster_publication_drift_report(tenant_id)["ok"] is True
    recovered_monitor = presensi._process_roster_publication_monitor(tenant_id)
    assert recovered_monitor["state"]["notified_fingerprint"] is None

    conn = sqlite3.connect(db_path)
    conn.execute(
        "UPDATE employee_rosters SET notes='drift-again', updated_at='2099-01-02 00:00:00' WHERE id = ?",
        (context["roster_id"],),
    )
    conn.commit()
    conn.close()
    recurring_monitor = presensi._process_roster_publication_monitor(tenant_id)
    assert recurring_monitor["notifications_created"] >= 1


def test_p2_chain_verifier_waits_without_fake_attendance(duty_coverage_app):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    _prepare_phase2(db_path, context, create_case=False)
    conn = sqlite3.connect(db_path)
    _insert_assignment(conn, context, context["employee_id"], context["employee_user_id"])
    conn.commit()
    conn.close()
    publication = presensi._publish_employee_rosters(
        tenant_id=tenant_id,
        site_id=context["site_id"],
        employee_user_id=context["employee_user_id"],
        date_from="2026-08-20",
        date_to="2026-08-20",
        actor=_actor(context),
    )
    waiting = presensi._roster_attendance_chain_verification(
        tenant_id=tenant_id, site_id=context["site_id"], work_date="2026-08-20"
    )
    assert waiting["status"] == "WAITING_ATTENDANCE"
    assert waiting["attendance_event_count"] == 0
    assert waiting["evidenced_employee_count"] == 0
    assert waiting["missing_employee_count"] == 1

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    event = presensi._attendance_event_contract_from_payload(
        {
            "event_type": "checkin",
            "event_source": "self_service",
            "event_time": "2026-08-20 07:00:00",
            "work_date": "2026-08-20",
            "source_request_id": "p2-mismatch",
            "tenant_id": tenant_id,
            "site_id": context["site_id"],
            "employee_id": context["employee_id"],
            "employee_user_id": context["employee_user_id"],
            "roster_publication_key": "wrong-publication",
        }
    )
    presensi._insert_attendance_event_contract_with_conn(conn, event)
    conn.commit()
    conn.close()
    mismatch = presensi._roster_attendance_chain_verification(
        tenant_id=tenant_id, site_id=context["site_id"], work_date="2026-08-20"
    )
    assert mismatch["status"] == "PROVENANCE_MISMATCH"
    assert mismatch["publication_key"] == publication["publication_key"]
    first_alert = presensi._process_roster_publication_monitor(
        tenant_id, work_date="2026-08-20"
    )
    repeated_alert = presensi._process_roster_publication_monitor(
        tenant_id, work_date="2026-08-20"
    )
    assert first_alert["ok"] is False
    assert first_alert["operational_alerts"][0]["provenance_mismatch_count"] == 1
    assert first_alert["notifications_created"] >= 1
    assert repeated_alert["notifications_created"] == 0

    conn = sqlite3.connect(db_path)
    conn.execute("DELETE FROM attendance_events")
    conn.commit()
    conn.row_factory = sqlite3.Row
    event = presensi._attendance_event_contract_from_payload(
        {
            "event_type": "checkin",
            "event_source": "self_service",
            "event_time": "2026-08-20 07:00:00",
            "work_date": "2026-08-20",
            "source_request_id": "p2-matched",
            "tenant_id": tenant_id,
            "site_id": context["site_id"],
            "employee_id": context["employee_id"],
            "employee_user_id": context["employee_user_id"],
            "roster_publication_key": publication["publication_key"],
        }
    )
    presensi._insert_attendance_event_contract_with_conn(conn, event)
    conn.commit()
    conn.close()
    evidenced = presensi._roster_attendance_chain_verification(
        tenant_id=tenant_id, site_id=context["site_id"], work_date="2026-08-20"
    )
    assert evidenced["status"] == "EVIDENCE_RECORDED"
    assert evidenced["evidenced_employee_count"] == 1
    assert evidenced["missing_employee_count"] == 0
    coverage = presensi._roster_attendance_coverage_dashboard(
        tenant_id=tenant_id,
        date_from="2026-08-20",
        date_to="2026-08-20",
    )
    assert coverage["summary"] == {
        "site_count": 1,
        "expected_employee_days": 1,
        "evidenced_employee_days": 1,
        "gap_employee_days": 0,
        "provenance_mismatch_count": 0,
        "publication_missing_days": 0,
    }

    conn = sqlite3.connect(db_path)
    conn.execute("UPDATE roster_publications SET site_id=NULL WHERE id=?", (publication["id"],))
    conn.commit()
    conn.close()
    all_site_publication = presensi._roster_attendance_chain_verification(
        tenant_id=tenant_id, site_id=context["site_id"], work_date="2026-08-20"
    )
    assert all_site_publication["status"] == "EVIDENCE_RECORDED"

    conn = sqlite3.connect(db_path)
    conn.execute(
        "UPDATE shifts SET is_off_day=1 WHERE id=(SELECT shift_id FROM employee_rosters WHERE id=?)",
        (context["roster_id"],),
    )
    conn.commit()
    conn.close()
    off_day = presensi._roster_attendance_chain_verification(
        tenant_id=tenant_id, site_id=context["site_id"], work_date="2026-08-20"
    )
    assert off_day["status"] == "EVIDENCE_RECORDED"
    assert off_day["expected_employee_count"] == 0
    assert off_day["missing_employee_count"] == 0

    conn = sqlite3.connect(db_path)
    conn.execute(
        "UPDATE shifts SET is_off_day=0 WHERE id=(SELECT shift_id FROM employee_rosters WHERE id=?)",
        (context["roster_id"],),
    )
    conn.commit()
    conn.close()

    with application.test_client() as client:
        _login(client, context, role="hr_superadmin", user_id=0)
        dashboard = client.get(
            "/dashboard/admin/rosters?roster_tab=lock&month=2026-08"
        )
    assert dashboard.status_code == 302
    assert "roster_tab=list" in dashboard.location and "open_lock=1" in dashboard.location
    with application.test_client() as client:
        _login(client, context, role="hr_superadmin", user_id=0)
        dashboard_html = client.get(dashboard.location).get_data(as_text=True)
    assert 'id="rosterPublicationInfoModal"' in dashboard_html
    assert publication["publication_key"] in dashboard_html
    assert coverage["summary"]["evidenced_employee_days"] == 1


def test_p0_migration_is_repeatable_on_disposable_database(tmp_path):
    db_path = tmp_path / "publication-migration.db"
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE users(id INTEGER PRIMARY KEY)")
    conn.execute("CREATE TABLE employee_rosters(id INTEGER PRIMARY KEY)")
    migration = Path("migrations/20260827_roster_publication_p0.sql").read_text(
        encoding="utf-8"
    )
    conn.executescript(migration)
    conn.executescript(migration)
    tables = {
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    assert {"roster_publications", "roster_publication_items"} <= tables
    assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    conn.close()


def test_p1_attendance_provenance_migration_rehearsal(tmp_path, monkeypatch):
    db_path = tmp_path / "publication-p1.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    conn = sqlite3.connect(db_path)
    columns = {
        row[1] for row in conn.execute("PRAGMA table_info(attendance_events)").fetchall()
    }
    assert "roster_publication_key" in columns
    indexes = {
        row[1] for row in conn.execute("PRAGMA index_list(attendance_events)").fetchall()
    }
    assert "idx_attendance_events_publication" in indexes
    assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    conn.close()


def test_p0_backfill_cli_requires_checksum_for_apply(duty_coverage_app):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    _prepare_phase2(db_path, context, create_case=False)
    conn = sqlite3.connect(db_path)
    _insert_assignment(conn, context, context["employee_id"], context["employee_user_id"])
    conn.execute(
        "UPDATE assignments SET status='INACTIVE' WHERE employee_id != ?",
        (context["employee_id"],),
    )
    conn.execute(
        "DELETE FROM employee_rosters WHERE tenant_id=? AND employee_id != ?",
        (tenant_id, context["employee_id"]),
    )
    conn.execute(
        "UPDATE employee_rosters SET locked_at=CURRENT_TIMESTAMP, approved_at=CURRENT_TIMESTAMP "
        "WHERE id=?",
        (context["roster_id"],),
    )
    conn.commit()
    conn.close()

    runner = application.test_cli_runner()
    dry_run = runner.invoke(
        args=[
            "roster-publication-backfill",
            "--tenant-id", str(tenant_id),
            "--site-id", str(context["site_id"]),
            "--date-from", "2026-08-20",
            "--date-to", "2026-08-20",
            "--actor-user-id", str(context["manager_id"]),
            "--json-output",
        ]
    )
    assert dry_run.exit_code == 0, dry_run.output
    payload = json.loads(dry_run.output)
    assert payload["status"] == "DRY_RUN"
    assert payload["locked_backfill"] is True

    denied = runner.invoke(
        args=[
            "roster-publication-backfill",
            "--tenant-id", str(tenant_id),
            "--site-id", str(context["site_id"]),
            "--date-from", "2026-08-20",
            "--date-to", "2026-08-20",
            "--actor-user-id", str(context["manager_id"]),
            "--apply",
        ]
    )
    assert denied.exit_code != 0
    assert "expected-checksum" in denied.output

    applied = runner.invoke(
        args=[
            "roster-publication-backfill",
            "--tenant-id", str(tenant_id),
            "--site-id", str(context["site_id"]),
            "--date-from", "2026-08-20",
            "--date-to", "2026-08-20",
            "--actor-user-id", str(context["manager_id"]),
            "--apply",
            "--expected-checksum", payload["source_checksum"],
            "--enable-gate",
            "--json-output",
        ]
    )
    assert applied.exit_code == 0, applied.output
    result = json.loads(applied.output)
    assert result["status"] == "PUBLISHED"
    assert result["publication_gate_enabled"] is True
    assert presensi._roster_publication_gate_enabled(tenant_id) is True
    assert presensi._resolve_employee_work_plan(
        context["employee_user_id"], "2026-08-20"
    )["ready"] is True
