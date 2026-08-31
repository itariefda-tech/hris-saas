from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sqlite3
import time

import pytest

import app as presensi
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app
from tests.test_duty_coverage_phase5_emergency import (
    _emergency_apply,
    _emergency_payload,
    _review,
    _setup_emergency,
)
from tests.test_overtime_coverage_compensation_phase2 import (
    _actor,
    _apply_off_day_coverage,
    _create_policy,
    _persist_completed_attendance,
)
from tests.test_overtime_coverage_compensation_phase3 import (
    _approved_timesheet,
    _set_overtime_rate,
)
from tests.test_outsource_enterprise_playwright_smoke import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    _login_browser_context,
    sync_playwright,
)


def _eligible_coverage(application, contexts, tenant_id):
    context = contexts[tenant_id]
    case_key, candidate = _apply_off_day_coverage(application, presensi.DB_PATH, context)
    _create_policy(context)
    _persist_completed_attendance(candidate, tenant_id)
    evidence = presensi._classify_overtime_coverage_extra_duty(
        tenant_id=tenant_id, case_key=case_key
    )["evidence"]
    timesheet = _approved_timesheet(candidate, context)
    _set_overtime_rate(candidate, context)
    return context, case_key, candidate, evidence, timesheet


def test_phase6_csrf_idor_and_actor_scope_fail_closed(duty_coverage_app):
    application, _db_path, contexts, tenant_id, tenant_b = duty_coverage_app
    context, _case_key, _candidate, evidence, _timesheet = _eligible_coverage(
        application, contexts, tenant_id
    )
    with application.test_client() as client:
        _login(client, context)
        missing_csrf = client.post(
            "/api/overtime/coverage-candidates", json={"evidence_id": evidence["id"]}
        )
        created = client.post(
            "/api/overtime/coverage-candidates",
            json={"evidence_id": evidence["id"]},
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        request_id = created.get_json()["data"]["id"]
        _login(client, contexts[tenant_b])
        foreign_detail = client.get(f"/api/overtime/requests/{request_id}")
        foreign_mutation = client.post(
            f"/api/overtime/requests/{request_id}/submit",
            json={},
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        foreign_policy = client.post(
            "/api/overtime/coverage-policies",
            json={
                "overtime_policy_id": 1,
                "client_id": context["client_id"],
                "site_id": context["site_id"],
                "name": "Foreign scope",
                "effective_from": "2026-08-01",
                "compensation_mode": "FULL_SHIFT_OVERTIME",
            },
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )

    assert missing_csrf.status_code == 403
    assert created.status_code == 201
    assert foreign_detail.status_code == 403
    assert foreign_mutation.status_code == 403
    assert foreign_policy.status_code == 403


def test_phase6_concurrent_candidate_retry_creates_exactly_one_request(
    duty_coverage_app,
):
    application, _db_path, contexts, tenant_id, _tenant_b = duty_coverage_app
    context, _case_key, _candidate, evidence, _timesheet = _eligible_coverage(
        application, contexts, tenant_id
    )

    def create_candidate():
        return presensi._create_overtime_coverage_candidate(
            evidence_id=evidence["id"], actor=_actor(context)
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _index: create_candidate(), range(2)))

    assert results[0]["id"] == results[1]["id"]
    conn = presensi._db_connect()
    try:
        assert conn.execute(
            "SELECT COUNT(*) FROM overtime_requests WHERE coverage_evidence_id = ?",
            (evidence["id"],),
        ).fetchone()[0] == 1
        assert conn.execute(
            "SELECT COUNT(*) FROM overtime_calculations WHERE overtime_request_id = ?",
            (results[0]["id"],),
        ).fetchone()[0] == 1
    finally:
        conn.close()


def test_phase6_migration_backup_restore_rehearsal_on_disposable_sqlite(
    tmp_path, monkeypatch
):
    source_path = tmp_path / "coverage-phase6-source.db"
    backup_path = tmp_path / "coverage-phase6-backup.db"
    restore_path = tmp_path / "coverage-phase6-restored.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(source_path))
    presensi._init_db()
    source = sqlite3.connect(source_path)
    try:
        source.execute("PRAGMA foreign_keys = ON")
        source.execute("CREATE TABLE phase6_rehearsal_sentinel(value TEXT NOT NULL)")
        source.execute("INSERT INTO phase6_rehearsal_sentinel VALUES ('before-migration')")
        for migration_name in (
            "20260830_overtime_coverage_compensation_phase1.sql",
            "20260830_overtime_coverage_compensation_phase2.sql",
            "20260830_overtime_coverage_compensation_phase3.sql",
        ):
            migration = Path("migrations", migration_name).read_text(encoding="utf-8")
            source.executescript(migration)
            source.executescript(migration)
        source.commit()
        backup = sqlite3.connect(backup_path)
        try:
            source.backup(backup)
        finally:
            backup.close()
    finally:
        source.close()

    backup = sqlite3.connect(backup_path)
    restored = sqlite3.connect(restore_path)
    try:
        backup.backup(restored)
        assert restored.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert restored.execute("PRAGMA foreign_key_check").fetchall() == []
        assert restored.execute("SELECT value FROM phase6_rehearsal_sentinel").fetchone()[0] == "before-migration"
        objects = {
            row[0]
            for row in restored.execute(
                "SELECT name FROM sqlite_master WHERE type IN ('table','index','trigger')"
            )
        }
        assert {
            "overtime_coverage_compensation_policies",
            "overtime_coverage_extra_duty_evidence",
            "uq_overtime_request_coverage_evidence",
            "trg_overtime_coverage_extra_duty_evidence_no_update",
        } <= objects
    finally:
        backup.close()
        restored.close()


def test_phase6_evidence_list_is_bounded_and_query_stable_at_250_rows(
    duty_coverage_app, monkeypatch
):
    application, _db_path, contexts, tenant_id, _tenant_b = duty_coverage_app
    context, _case_key, _candidate, evidence, _timesheet = _eligible_coverage(
        application, contexts, tenant_id
    )
    conn = presensi._db_connect()
    try:
        original_calculation = conn.execute(
            "SELECT * FROM attendance_calculations WHERE id = ?",
            (evidence["attendance_calculation_id"],),
        ).fetchone()
        columns = [row["name"] for row in conn.execute("PRAGMA table_info(attendance_calculations)") if row["name"] != "id"]
        for index in range(249):
            values = [original_calculation[column] for column in columns]
            if "is_active" in columns:
                values[columns.index("is_active")] = 0
            if "calculation_key" in columns:
                values[columns.index("calculation_key")] = f"phase6-performance-{index}"
            placeholders = ",".join("?" for _ in columns)
            calculation_id = conn.execute(
                f"INSERT INTO attendance_calculations ({','.join(columns)}) VALUES ({placeholders})",
                values,
            ).lastrowid
            snapshot = dict(evidence["evidence_snapshot"] if "evidence_snapshot" in evidence else {})
            snapshot["performance_row"] = index
            conn.execute(
                """
                INSERT INTO overtime_coverage_extra_duty_evidence (
                    evidence_key, tenant_id, coverage_case_id, coverage_case_key,
                    replacement_roster_id, attendance_calculation_id, coverage_policy_id,
                    work_date, classification_status, blocker_code, policy_version,
                    evidence_snapshot_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'eligible', NULL, ?, ?, ?)
                """,
                (
                    f"phase6-performance-{index}", tenant_id, evidence["coverage_case_id"],
                    evidence["coverage_case_key"], evidence["replacement_roster_id"],
                    calculation_id, evidence["coverage_policy_id"], evidence["work_date"],
                    evidence["policy_version"], json.dumps(snapshot), presensi._now_ts(),
                ),
            )
        conn.commit()
    finally:
        conn.close()

    original_connect = presensi._db_connect
    selects = []

    def traced_connect():
        traced = original_connect()
        traced.set_trace_callback(
            lambda statement: selects.append(statement)
            if statement.lstrip().upper().startswith("SELECT")
            else None
        )
        return traced

    monkeypatch.setattr(presensi, "_db_connect", traced_connect)
    started = time.perf_counter()
    rows = presensi._list_overtime_coverage_evidence(_actor(context), limit=200)
    elapsed = time.perf_counter() - started

    assert len(rows) == 200
    assert elapsed < 1.5
    assert len(selects) <= 5


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase6_browser_reviewed_emergency_extra_duty_reaches_overtime_owner(
    duty_coverage_app, monkeypatch
):
    application, db_path, contexts, tenant_id, _tenant_b = duty_coverage_app
    context = contexts[tenant_id]
    case, preview, candidates, _locked = _setup_emergency(
        application, db_path, context, candidate_query="OffDay", lock_off_day=True
    )
    conn = presensi._db_connect()
    try:
        reviewer_id = int(
            conn.execute(
                """
                INSERT INTO users(email, name, role, password_hash, is_active, tier, tenant_id, created_at)
                VALUES ('phase6-emergency-reviewer@test.local', 'Phase 6 Reviewer',
                        'manager_operational', 'hash', 1, 'enterprise', ?, ?)
                """,
                (tenant_id, presensi._now_ts()),
            ).lastrowid
        )
        conn.commit()
    finally:
        conn.close()
    with application.test_client() as client:
        _login(client, context)
        applied = _emergency_apply(
            client, case["case_key"], _emergency_payload(preview, request_key="phase6-emergency-apply")
        )
        _login(
            client, context, role="manager_operational", user_id=reviewer_id,
            email="phase6-emergency-reviewer@test.local",
        )
        reviewed = _review(
            client, case["case_key"], applied.get_json()["data"]["case"]["revision"],
            request_key="phase6-emergency-review",
        )
    assert reviewed.status_code == 200
    candidate = candidates["off_day"]
    _create_policy(context)
    _persist_completed_attendance(candidate, tenant_id)
    evidence = presensi._classify_overtime_coverage_extra_duty(
        tenant_id=tenant_id, case_key=case["case_key"]
    )["evidence"]
    _approved_timesheet(candidate, context)
    _set_overtime_rate(candidate, context)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_a, **_k: None)
    monkeypatch.setattr(presensi, "_require_subscription_status", lambda *_a, **_k: None)
    conn = presensi._db_connect()
    try:
        conn.execute(
            "UPDATE users SET password_hash = ?, role = 'hr_superadmin' WHERE id = ?",
            (presensi._generate_password_hash("secret123"), context["manager_id"]),
        )
        conn.commit()
    finally:
        conn.close()
    port = _free_port()
    server = _ServerThread(application, port)
    server.start()
    base_url = f"http://127.0.0.1:{port}"
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            browser_context = browser.new_context(base_url=base_url, viewport={"width": 1280, "height": 900})
            _login_browser_context(browser_context, base_url, context["manager_email"])
            page = browser_context.new_page()
            page.goto(
                f"{base_url}/dashboard/admin/overtime?coverage_evidence_id={evidence['id']}",
                wait_until="networkidle",
            )
            card = page.locator(f'[data-coverage-evidence-id="{evidence["id"]}"]')
            card.filter(has_text="emergency").wait_for()
            card.locator('[data-tso-create-coverage]').click()
            with page.expect_response(
                lambda response: response.url.endswith("/api/overtime/coverage-candidates")
            ) as response:
                page.locator('[data-tso-action-dialog] [data-tso-action-submit]').click()
            assert response.value.status == 201
            card.filter(has_text="draft").wait_for()
            browser_context.close()
            browser.close()
    finally:
        server.stop()
