from __future__ import annotations

from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
import json
import sqlite3
import threading

import pytest

from services.duty_coverage import (
    DutyCoverageError,
    DutyCoverageOperationsService,
    DutyCoverageRepository,
)
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app
from tests.test_duty_coverage_phase3_planned import _enable_phase3, _json_post
from tests.test_duty_coverage_phase4_apply import _apply, _setup_approved


def _operations(client):
    return client.get("/dashboard/admin/rosters/duty-coverage/operations")


def _recover_stale(client, case_key: str, revision: int, *, csrf: bool = True):
    headers = {"X-CSRF-Token": "duty-coverage-csrf"} if csrf else {}
    return client.post(
        (
            "/dashboard/admin/rosters/duty-coverage/operations/"
            f"stale-claims/{case_key}/recover"
        ),
        json={
            "expected_revision": revision,
            "explicit_confirmation": True,
            "reason_note": "Claim macet; hubungi ops@example.test atau 081234567890.",
        },
        headers=headers,
    )


def test_phase8_stale_claim_recovery_is_kill_switch_permission_and_proof_bound(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case_key, approved, _, _ = _setup_approved(application, db_path, context)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    repository = DutyCoverageRepository(conn, tenant_a)
    claimed = repository.claim_apply(
        case_key,
        expected_revision=approved["case"]["revision"],
        actor_user_id=context["manager_id"],
        actor_role="manager_operational",
        claim_token="phase8-stale-claim-token",
    )
    conn.execute(
        """
        UPDATE duty_coverage_cases
        SET apply_claimed_at = '2026-08-16 08:00:00'
        WHERE tenant_id = ? AND case_key = ?
        """,
        (tenant_a, case_key),
    )
    conn.commit()
    stale_revision = int(claimed["revision"])
    roster_count = conn.execute("SELECT COUNT(*) FROM employee_rosters").fetchone()[0]
    conn.close()

    application.config["DUTY_COVERAGE_ENABLED"] = False
    with application.test_client() as client:
        _login(client, context)
        history = _operations(client)
        assert history.status_code == 200
        assert history.get_json()["data"]["metrics"]["stale_apply_claims"] == 1
        blocked = _recover_stale(client, case_key, stale_revision)
        assert blocked.status_code == 404
        assert blocked.get_json()["code"] == "coverage_feature_disabled"

    application.config["DUTY_COVERAGE_ENABLED"] = True
    with application.test_client() as client:
        _login(
            client,
            context,
            role="admin_asistent",
            user_id=context["assistant_id"],
            email="duty-assistant@test.local",
        )
        denied = _recover_stale(client, case_key, stale_revision)
        assert denied.status_code == 403
        assert denied.get_json()["code"] == "coverage_stale_claim_privilege_denied"

        _login(client, context)
        assert _recover_stale(client, case_key, stale_revision, csrf=False).status_code == 403
        recovered = _recover_stale(client, case_key, stale_revision)
        assert recovered.status_code == 200
        result = recovered.get_json()["data"]
        assert result["stale_claim_recovered"] is True
        assert result["roster_mutated"] is False
        assert result["case"]["apply_claim_token"] is None

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    assert conn.execute("SELECT COUNT(*) FROM employee_rosters").fetchone()[0] == roster_count
    event = conn.execute(
        """
        SELECT details_json FROM duty_coverage_events
        WHERE case_id = (SELECT id FROM duty_coverage_cases WHERE case_key = ?)
          AND event_type = 'STALE_APPLY_CLAIM_RECOVERED'
        """,
        (case_key,),
    ).fetchone()
    details = json.loads(event["details_json"])
    assert details["reason_note"] == (
        "Claim macet; hubungi [redacted-email] atau [redacted-phone]."
    )
    assert details["roster_mutated"] is False
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "UPDATE duty_coverage_security_events SET denial_code = 'tampered'"
        )
    conn.rollback()
    assert conn.execute(
        """
        SELECT COUNT(*) FROM duty_coverage_security_events
        WHERE tenant_id = ? AND denial_code = 'coverage_stale_claim_privilege_denied'
        """,
        (tenant_a,),
    ).fetchone()[0] == 1
    conn.close()


def test_phase8_metrics_consistency_alert_and_audit_are_tenant_scoped(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, tenant_b = duty_coverage_app
    context = contexts[tenant_a]
    case_key, approved, _, _ = _setup_approved(application, db_path, context)
    with application.test_client() as client:
        _login(client, context)
        applied = _apply(
            client,
            case_key,
            approved["case"]["revision"],
            approved["candidate"]["freshness_token"],
            "phase8-observability-apply-0001",
        )
        assert applied.status_code == 200

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    case = dict(
        conn.execute(
            "SELECT * FROM duty_coverage_cases WHERE case_key = ?", (case_key,)
        ).fetchone()
    )
    service = DutyCoverageOperationsService(
        conn,
        tenant_a,
        now_provider=lambda: datetime(2026, 8, 16, 12, 0, 0),
    )
    healthy = service.snapshot()
    assert healthy["metrics"]["apply_claims"] == 1
    assert healthy["metrics"]["apply_success"] == 1
    assert healthy["consistency"] == {"checked": 1, "issues": [], "ok": True}
    audit = service.audit_sample(case_key)
    assert audit["reconstruction"]["who"]
    assert audit["reconstruction"]["when"]
    assert audit["reconstruction"]["before"] == {"state": "absent"}
    assert audit["reconstruction"]["after"]["source_reference"] == case_key

    conn.execute(
        "UPDATE employee_rosters SET source_reference = 'tampered-reference' WHERE id = ?",
        (case["replacement_roster_id"],),
    )
    conn.commit()
    anomalous = service.snapshot()
    assert anomalous["metrics"]["consistency_issues"] == 1
    assert anomalous["consistency"]["issues"][0]["codes"] == [
        "coverage_roster_reference_mismatch",
        "coverage_roster_after_snapshot_mismatch",
    ]
    assert "coverage_apply_inconsistent" in {
        alert["code"] for alert in anomalous["alerts"]
    }
    foreign = DutyCoverageOperationsService(conn, tenant_b).snapshot()
    assert foreign["metrics"]["cases_total"] == 0
    assert foreign["metrics"]["consistency_issues"] == 0
    conn.close()


def test_phase8_security_denials_are_redacted_and_operation_endpoint_has_no_side_effect(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, tenant_b = duty_coverage_app
    context_a = contexts[tenant_a]
    context_b = contexts[tenant_b]
    _enable_phase3(application, tenant_a)
    with application.test_client() as client:
        _login(client, context_a)
        created = _json_post(
            client,
            "/dashboard/admin/rosters/duty-coverage/cases",
            {
                "original_roster_id": context_a["roster_id"],
                "mode": "planned",
                "reason_code": "other",
                "reason_note": "Kontak ops@example.test / 081234567890",
            },
        )
        assert created.status_code == 201
        case_key = created.get_json()["data"]["case_key"]

        before = sqlite3.connect(db_path).execute(
            "SELECT COUNT(*) FROM duty_coverage_events"
        ).fetchone()[0]
        snapshot = _operations(client)
        assert snapshot.status_code == 200
        after = sqlite3.connect(db_path).execute(
            "SELECT COUNT(*) FROM duty_coverage_events"
        ).fetchone()[0]
        assert after == before

        _login(client, context_b)
        foreign = client.get(
            f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}"
        )
        assert foreign.status_code == 404

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    case = conn.execute(
        "SELECT reason_note FROM duty_coverage_cases WHERE case_key = ?", (case_key,)
    ).fetchone()
    assert case["reason_note"] == "Kontak [redacted-email] / [redacted-phone]"
    denial = conn.execute(
        """
        SELECT * FROM duty_coverage_security_events
        WHERE tenant_id = ? ORDER BY id DESC LIMIT 1
        """,
        (tenant_b,),
    ).fetchone()
    assert denial["denial_code"] == "coverage_case_not_found"
    assert denial["case_key_digest"]
    assert case_key not in denial["case_key_digest"]
    conn.close()


def test_phase8_two_admin_stale_claim_race_has_one_cas_winner_and_no_roster_write(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case_key, approved, _, _ = _setup_approved(application, db_path, context)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    claimed = DutyCoverageRepository(conn, tenant_a).claim_apply(
        case_key,
        expected_revision=approved["case"]["revision"],
        actor_user_id=context["manager_id"],
        actor_role="manager_operational",
        claim_token="phase8-race-claim-token",
    )
    conn.execute(
        "UPDATE duty_coverage_cases SET apply_claimed_at = '2026-08-16 08:00:00' WHERE case_key = ?",
        (case_key,),
    )
    conn.commit()
    roster_count = conn.execute("SELECT COUNT(*) FROM employee_rosters").fetchone()[0]
    conn.close()

    barrier = threading.Barrier(2)

    def recover(actor_suffix: int):
        race_conn = sqlite3.connect(db_path, timeout=10)
        race_conn.row_factory = sqlite3.Row
        try:
            barrier.wait(timeout=5)
            race_conn.execute("BEGIN IMMEDIATE")
            service = DutyCoverageOperationsService(
                race_conn,
                tenant_a,
                now_provider=lambda: datetime(2026, 8, 16, 12, 0, 0),
            )
            try:
                service.recover_stale_claim(
                    case_key,
                    {
                        "expected_revision": int(claimed["revision"]),
                        "explicit_confirmation": True,
                        "reason_note": f"Concurrent recovery actor {actor_suffix}",
                    },
                    actor_user_id=context["manager_id"],
                    actor_role="manager_operational",
                )
                race_conn.commit()
                return "recovered"
            except DutyCoverageError as error:
                race_conn.rollback()
                return error.code
        finally:
            race_conn.close()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(recover, (1, 2)))
    assert results.count("recovered") == 1
    assert sorted(code for code in results if code != "recovered") == [
        "coverage_stale_revision"
    ]

    conn = sqlite3.connect(db_path)
    assert conn.execute("SELECT COUNT(*) FROM employee_rosters").fetchone()[0] == roster_count
    assert conn.execute(
        """
        SELECT COUNT(*) FROM duty_coverage_events
        WHERE event_type = 'STALE_APPLY_CLAIM_RECOVERED'
          AND case_id = (SELECT id FROM duty_coverage_cases WHERE case_key = ?)
        """,
        (case_key,),
    ).fetchone()[0] == 1
    conn.close()
