from __future__ import annotations

import sqlite3

import app as presensi
from services.duty_coverage import DutyCoverageOperationsService
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app
from tests.test_duty_coverage_phase4_apply import _setup_approved
from tests.test_duty_coverage_phase5_emergency import (
    _emergency_payload,
    _setup_emergency,
)


TARGET_TENANT_ID = 19


def _retarget_fixture_to_tenant19(db_path, contexts, tenant_id):
    """Relabel one disposable fixture tenant without touching the repository DB."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    assert conn.execute(
        "SELECT 1 FROM tenants WHERE id = ?", (TARGET_TENANT_ID,)
    ).fetchone() is None
    tables = [
        str(row[0])
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        )
    ]
    for table in tables:
        columns = {
            str(row[1]) for row in conn.execute(f'PRAGMA table_info("{table}")')
        }
        if "tenant_id" in columns:
            conn.execute(
                f'UPDATE "{table}" SET tenant_id = ? WHERE tenant_id = ?',
                (TARGET_TENANT_ID, int(tenant_id)),
            )
    conn.execute(
        "UPDATE tenants SET id = ?, name = 'PT. GOTONG ROYONG - Phase 10 Disposable' WHERE id = ?",
        (TARGET_TENANT_ID, int(tenant_id)),
    )
    conn.commit()
    conn.execute("PRAGMA foreign_keys = ON")
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    conn.close()
    context = dict(contexts[tenant_id])
    context["tenant_id"] = TARGET_TENANT_ID
    return context


def _post(client, endpoint, payload):
    return client.post(
        endpoint,
        json=payload,
        headers={
            "X-CSRF-Token": "duty-coverage-csrf",
            "X-Duty-Coverage-UI": "phase6",
        },
    )


def _recover(client, case_key, revision, request_key):
    return _post(
        client,
        f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/recovery",
        {
            "expected_revision": revision,
            "reason_note": "Phase 10 disposable pilot selesai sebelum evidence downstream.",
            "explicit_confirmation": True,
            "request_key": request_key,
        },
    )


def test_phase10_tenant19_planned_pilot_backup_kill_switch_idor_and_recovery(
    duty_coverage_app, tmp_path
):
    application, db_path, contexts, tenant_a, tenant_b = duty_coverage_app
    context = _retarget_fixture_to_tenant19(db_path, contexts, tenant_a)

    backup_path = tmp_path / "tenant19-pre-pilot.sqlite3"
    restored_path = tmp_path / "tenant19-restored.sqlite3"
    source = sqlite3.connect(db_path)
    backup = sqlite3.connect(backup_path)
    source.backup(backup)
    backup.close()
    source.close()
    backup = sqlite3.connect(backup_path)
    restored = sqlite3.connect(restored_path)
    backup.backup(restored)
    backup.close()
    assert restored.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert restored.execute("PRAGMA foreign_key_check").fetchall() == []
    assert restored.execute(
        "SELECT COUNT(*) FROM tenants WHERE id = ?", (TARGET_TENANT_ID,)
    ).fetchone()[0] == 1
    restored.close()

    case_key, approved, _, _ = _setup_approved(application, db_path, context)
    conn = sqlite3.connect(db_path)
    roster_count_before = conn.execute(
        "SELECT COUNT(*) FROM employee_rosters WHERE tenant_id = ?",
        (TARGET_TENANT_ID,),
    ).fetchone()[0]
    conn.close()

    presensi._set_owner_console_independent_features(
        {presensi.DUTY_COVERAGE_FEATURE_FLAG: False}, TARGET_TENANT_ID
    )
    with application.test_client() as client:
        _login(client, context)
        history = client.get(
            f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/planned"
        )
        assert history.status_code == 200
        assert history.get_json()["data"]["mutations_enabled"] is False
        disabled = _post(
            client,
            f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/planned/apply",
            {
                "expected_revision": approved["case"]["revision"],
                "candidate_freshness_token": approved["candidate"]["freshness_token"],
                "request_key": "phase10-tenant19-disabled",
            },
        )
        assert disabled.status_code == 404
        assert disabled.get_json()["code"] == "coverage_feature_disabled"

    presensi._set_owner_console_independent_features(
        {presensi.DUTY_COVERAGE_FEATURE_FLAG: True}, TARGET_TENANT_ID
    )
    with application.test_client() as client:
        _login(client, contexts[tenant_b])
        assert client.get(
            f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/planned"
        ).status_code == 404
        _login(client, context)
        applied_response = _post(
            client,
            f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/planned/apply",
            {
                "expected_revision": approved["case"]["revision"],
                "candidate_freshness_token": approved["candidate"]["freshness_token"],
                "request_key": "phase10-tenant19-planned-apply",
            },
        )
        assert applied_response.status_code == 200, applied_response.get_json()
        applied = applied_response.get_json()["data"]
        assert applied["case"]["status"] == "APPLIED"
        operations = client.get(
            "/dashboard/admin/rosters/duty-coverage/operations"
        )
        assert operations.status_code == 200
        assert operations.get_json()["data"]["metrics"]["cases_total"] == 1
        recovered = _recover(
            client,
            case_key,
            applied["case"]["revision"],
            "phase10-tenant19-planned-recovery",
        )
        assert recovered.status_code == 200, recovered.get_json()
        assert recovered.get_json()["data"]["case"]["status"] == "CLOSED"

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    assert conn.execute(
        "SELECT COUNT(*) FROM employee_rosters WHERE tenant_id = ?",
        (TARGET_TENANT_ID,),
    ).fetchone()[0] == roster_count_before
    case_id = int(
        conn.execute(
            "SELECT id FROM duty_coverage_cases WHERE case_key = ?", (case_key,)
        ).fetchone()[0]
    )
    assert conn.execute(
        "SELECT COUNT(*) FROM duty_coverage_notification_outbox WHERE tenant_id = ? AND status = 'delivered'",
        (TARGET_TENANT_ID,),
    ).fetchone()[0] >= 1
    audit = DutyCoverageOperationsService(
        conn, TARGET_TENANT_ID
    ).audit_sample(case_key)
    assert audit["case"]["id"] == case_id
    assert audit["reconstruction"]["who"]
    assert audit["reconstruction"]["when"]
    assert audit["reconstruction"]["why"]
    conn.close()


def test_phase10_tenant19_emergency_review_metrics_notification_and_exact_recovery(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = _retarget_fixture_to_tenant19(db_path, contexts, tenant_a)
    case, preview, candidates, locked_before = _setup_emergency(
        application,
        db_path,
        context,
        candidate_query="OffDay",
        lock_off_day=True,
    )
    assert locked_before is not None

    with application.test_client() as client:
        _login(client, context)
        applied_response = _post(
            client,
            f"/dashboard/admin/rosters/duty-coverage/cases/{case['case_key']}/emergency-apply",
            _emergency_payload(
                preview, request_key="phase10-tenant19-emergency-apply"
            ),
        )
        assert applied_response.status_code == 200, applied_response.get_json()
        applied = applied_response.get_json()["data"]
        assert applied["case"]["status"] == "REVIEW_PENDING"

    conn = sqlite3.connect(db_path)
    reviewer = conn.execute(
        """
        INSERT INTO users(email, name, role, password_hash, is_active, tier,
                          tenant_id, created_at)
        VALUES ('phase10-tenant19-reviewer@test.local', 'Phase 10 Reviewer',
                'manager_operational', 'hash', 1, 'enterprise', ?, CURRENT_TIMESTAMP)
        """,
        (TARGET_TENANT_ID,),
    )
    reviewer_id = int(reviewer.lastrowid)
    conn.commit()
    conn.close()

    with application.test_client() as client:
        _login(
            client,
            context,
            user_id=reviewer_id,
            email="phase10-tenant19-reviewer@test.local",
        )
        reviewed_response = _post(
            client,
            f"/dashboard/admin/rosters/duty-coverage/cases/{case['case_key']}/review",
            {
                "expected_revision": applied["case"]["revision"],
                "decision": "reject",
                "review_note": "Phase 10 reviewer memverifikasi bukti emergency.",
                "request_key": "phase10-tenant19-emergency-review",
            },
        )
        assert reviewed_response.status_code == 200, reviewed_response.get_json()
        reviewed = reviewed_response.get_json()["data"]
        assert reviewed["case"]["status"] == "REVIEW_REJECTED"
        operations = client.get(
            "/dashboard/admin/rosters/duty-coverage/operations"
        ).get_json()["data"]
        assert operations["metrics"]["emergency_count"] == 1
        assert operations["metrics"]["review_overdue"] == 0
        assert "coverage_apply_inconsistent" not in {
            alert["code"] for alert in operations["alerts"]
        }
        recovered = _recover(
            client,
            case["case_key"],
            reviewed["case"]["revision"],
            "phase10-tenant19-emergency-recovery",
        )
        assert recovered.status_code == 200, recovered.get_json()
        assert recovered.get_json()["data"]["case"]["status"] == "CLOSED"

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    locked_after = dict(
        conn.execute(
            "SELECT * FROM employee_rosters WHERE employee_id = ? AND roster_date = '2026-08-20'",
            (candidates["off_day"]["employee_id"],),
        ).fetchone()
    )
    assert locked_after == locked_before
    events = {
        str(row[0])
        for row in conn.execute(
            "SELECT event_type FROM duty_coverage_events WHERE case_id = (SELECT id FROM duty_coverage_cases WHERE case_key = ?)",
            (case["case_key"],),
        )
    }
    assert {"EMERGENCY_APPLIED", "REVIEW_COMPLETED", "RECOVERY_COMPLETED"}.issubset(
        events
    )
    assert conn.execute(
        "SELECT COUNT(*) FROM duty_coverage_notification_outbox WHERE tenant_id = ? AND status = 'delivered'",
        (TARGET_TENANT_ID,),
    ).fetchone()[0] >= 1
    conn.close()
