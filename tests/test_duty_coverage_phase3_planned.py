from __future__ import annotations

import json
import sqlite3

import pytest

import app as presensi
from services.duty_coverage import DutyCoverageError, DutyCoveragePlannedService
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app
from tests.test_duty_coverage_phase2_candidates import _prepare_phase2


def _insert_absent_leave(conn, context, *, status="pending", date_from="2026-08-20", date_to="2026-08-20"):
    cursor = conn.execute(
        """
        INSERT INTO leave_requests(
            employee_id, employee_user_id, employee_email, client_id, site_id,
            site_id_snapshot, leave_type, date_from, date_to, reason, status,
            created_at, updated_at
        )
        SELECT ?, ?, u.email, ?, ?, ?, 'permission', ?, ?,
               'Phase 3 planned fixture', ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        FROM users u WHERE u.id = ?
        """,
        (
            context["employee_id"],
            context["employee_user_id"],
            context["client_id"],
            context["site_id"],
            context["site_id"],
            date_from,
            date_to,
            status,
            context["employee_user_id"],
        ),
    )
    return int(cursor.lastrowid)


def _enable_phase3(application, tenant_id):
    application.config["DUTY_COVERAGE_TUKAR_JAGA_ENABLED"] = True
    presensi._set_owner_console_independent_features(
        {presensi.DUTY_COVERAGE_FEATURE_FLAG: True}, tenant_id
    )


def _protected_snapshot(conn):
    tables = (
        "employee_rosters",
        "assignments",
        "leave_requests",
        "attendance_events",
        "attendance_calculations",
        "timesheets",
        "overtime_requests",
        "payroll",
        "notifications",
    )
    snapshot = {}
    for table in tables:
        rows = conn.execute(f"SELECT * FROM {table} ORDER BY id").fetchall()
        snapshot[table] = [tuple(row) for row in rows]
    return snapshot


def _json_post(client, endpoint, payload):
    return client.post(
        endpoint,
        json=payload,
        headers={"X-CSRF-Token": "duty-coverage-csrf"},
    )


def _create_from_leave(client, leave_id, *, request_key="phase3-create-0001"):
    return _json_post(
        client,
        "/dashboard/admin/rosters/duty-coverage/cases/from-leave",
        {
            "leave_request_id": leave_id,
            "duty_date": "2026-08-20",
            "request_key": request_key,
            "reason_note": "Koordinasi planned dari Leave.",
        },
    )


def _candidate_preview(client, case_key, query):
    response = client.get(
        f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/candidates",
        query_string={"q": query, "page_size": 10},
    )
    assert response.status_code == 200
    rows = response.get_json()["data"]["candidates"]
    assert len(rows) == 1
    return rows[0]


def _select(client, case_key, revision, candidate, request_key):
    return _json_post(
        client,
        f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/planned/candidate",
        {
            "expected_revision": revision,
            "candidate_key": candidate["candidate_key"],
            "freshness_token": candidate["freshness_token"],
            "request_key": request_key,
        },
    )


def _confirm(client, case_key, revision, request_key):
    return _json_post(
        client,
        f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/planned/confirmation",
        {
            "expected_revision": revision,
            "confirmation_method": "phone",
            "confirmation_note": "Kandidat menyatakan bersedia melalui telepon.",
            "request_key": request_key,
        },
    )


def _coordinate(client, case_key, revision, command, request_key):
    return _json_post(
        client,
        f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/planned/coordinate",
        {
            "expected_revision": revision,
            "command": command,
            "request_key": request_key,
        },
    )


def _decision(client, case_key, revision, command, request_key, **extra):
    payload = {
        "expected_revision": revision,
        "command": command,
        "request_key": request_key,
    }
    payload.update(extra)
    return _json_post(
        client,
        f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/planned/decision",
        payload,
    )


def _advance_to_pending(client, case_key, candidate_query="Available", prefix="phase3-flow"):
    candidate = _candidate_preview(client, case_key, candidate_query)
    selected = _select(client, case_key, 1, candidate, f"{prefix}-select")
    assert selected.status_code == 200
    confirmed = _confirm(client, case_key, 2, f"{prefix}-confirm")
    assert confirmed.status_code == 200
    ready = _coordinate(client, case_key, 3, "mark_ready", f"{prefix}-ready")
    assert ready.status_code == 200
    submitted = _coordinate(
        client, case_key, 4, "submit_for_approval", f"{prefix}-submit"
    )
    assert submitted.status_code == 200
    assert submitted.get_json()["data"]["case"]["status"] == "PENDING_APPROVAL"
    return candidate


def test_phase3_planned_flow_reaches_approved_is_idempotent_and_never_mutates_owners(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _prepare_phase2(db_path, context, create_case=False)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    leave_id = _insert_absent_leave(conn, context)
    conn.commit()
    before = _protected_snapshot(conn)
    conn.close()
    _enable_phase3(application, tenant_a)

    with application.test_client() as client:
        _login(client, context)
        created = _create_from_leave(client, leave_id)
        assert created.status_code == 201
        created_data = created.get_json()["data"]
        case_key = created_data["case"]["case_key"]
        assert created_data["case"]["revision"] == 1
        assert created_data["leave"]["status"] == "pending"
        assert created_data["leave"]["ready_for_apply"] is False
        assert created_data["requirements"]["roster_apply_available"] is False
        assert created_data["detail_url"].endswith(f"/{case_key}/planned")

        replay_create = _create_from_leave(client, leave_id)
        assert replay_create.status_code == 201
        assert replay_create.get_json()["data"]["command_replayed"] is True
        duplicate = _create_from_leave(client, leave_id, request_key="phase3-create-other")
        assert duplicate.status_code == 409
        assert duplicate.get_json()["code"] == "coverage_case_active_exists"

        candidate = _candidate_preview(client, case_key, "Available")
        selected = _select(client, case_key, 1, candidate, "phase3-select-0001")
        assert selected.status_code == 200
        assert selected.get_json()["data"]["case"]["revision"] == 2
        replay_select = _select(client, case_key, 1, candidate, "phase3-select-0001")
        assert replay_select.status_code == 200
        assert replay_select.get_json()["data"]["command_replayed"] is True
        idempotency_conflict = _select(
            client,
            case_key,
            2,
            _candidate_preview(client, case_key, "OffDay"),
            "phase3-select-0001",
        )
        assert idempotency_conflict.status_code == 409
        assert idempotency_conflict.get_json()["code"] == "coverage_idempotency_conflict"

        confirmed = _confirm(client, case_key, 2, "phase3-confirm-0001")
        assert confirmed.status_code == 200
        assert confirmed.get_json()["data"]["confirmation"]["recorded"] is True
        replay_confirm = _confirm(client, case_key, 2, "phase3-confirm-0001")
        assert replay_confirm.status_code == 200
        assert replay_confirm.get_json()["data"]["command_replayed"] is True
        ready = _coordinate(client, case_key, 3, "mark_ready", "phase3-ready-0001")
        submitted = _coordinate(
            client, case_key, 4, "submit_for_approval", "phase3-submit-0001"
        )
        assert ready.status_code == submitted.status_code == 200
        approved = _decision(client, case_key, 5, "approve", "phase3-approve-0001")
        assert approved.status_code == 200
        approved_data = approved.get_json()["data"]
        assert approved_data["case"]["status"] == "APPROVED"
        assert approved_data["case"]["revision"] == 6
        assert approved_data["case"]["approved_by_user_id"] == context["manager_id"]
        assert approved_data["leave"]["status"] == "pending"
        assert approved_data["leave"]["ready_for_apply"] is False
        assert approved_data["requirements"]["roster_apply_available"] is False
        replay_approve = _decision(
            client, case_key, 5, "approve", "phase3-approve-0001"
        )
        assert replay_approve.status_code == 200
        assert replay_approve.get_json()["data"]["command_replayed"] is True
        detail = client.get(approved_data["detail_url"])
        assert detail.status_code == 200
        assert detail.get_json()["data"]["case"]["status"] == "APPROVED"
        assert detail.get_json()["data"]["reload_safe"] is True

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    assert _protected_snapshot(conn) == before
    case = conn.execute(
        "SELECT * FROM duty_coverage_cases WHERE case_key = ?", (case_key,)
    ).fetchone()
    events = [
        dict(row)
        for row in conn.execute(
            "SELECT * FROM duty_coverage_events WHERE case_id = ? ORDER BY id",
            (case["id"],),
        ).fetchall()
    ]
    assert [event["event_type"] for event in events] == [
        "CASE_CREATED",
        "CASE_CREATED_FROM_LEAVE",
        "CANDIDATE_SELECTED",
        "CONFIRMATION_RECORDED",
        "CASE_READY",
        "APPROVAL_REQUESTED",
        "APPROVED",
    ]
    for event in events[1:]:
        details = json.loads(event["details_json"])
        assert details.get("notification_intent")
    conn.close()


def test_phase3_candidate_change_clears_consent_and_approval_but_preserves_history(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _prepare_phase2(db_path, context, create_case=False)
    conn = sqlite3.connect(db_path)
    leave_id = _insert_absent_leave(conn, context, status="approved")
    conn.commit()
    conn.close()
    _enable_phase3(application, tenant_a)

    with application.test_client() as client:
        _login(client, context)
        case_key = _create_from_leave(
            client, leave_id, request_key="phase3-change-create"
        ).get_json()["data"]["case"]["case_key"]
        _advance_to_pending(client, case_key, prefix="phase3-change")
        approved = _decision(
            client, case_key, 5, "approve", "phase3-change-approve"
        )
        assert approved.get_json()["data"]["leave"]["ready_for_apply"] is True
        replacement = _candidate_preview(client, case_key, "OffDay")
        changed = _select(
            client, case_key, 6, replacement, "phase3-change-replacement"
        )
        assert changed.status_code == 200
        data = changed.get_json()["data"]
        assert data["case"]["status"] == "DRAFT"
        assert data["case"]["revision"] == 7
        assert data["case"]["approved_by_user_id"] is None
        assert data["confirmation"]["recorded"] is False
        assert data["candidate"]["current_day_roster_state"] == "off_day"
        event_types = [event["event_type"] for event in data["case"]["events"]]
        assert event_types.count("CANDIDATE_SELECTED") == 1
        assert event_types.count("CANDIDATE_REPLACED") == 1
        assert event_types.index("CANDIDATE_SELECTED") < event_types.index("CANDIDATE_REPLACED")

        stale_preview = _candidate_preview(client, case_key, "Available")
        conn = sqlite3.connect(db_path)
        available_employee_id = conn.execute(
            "SELECT id FROM employees WHERE name = 'Candidate Available'"
        ).fetchone()[0]
        available_user_id = conn.execute(
            "SELECT employee_user_id FROM assignments WHERE employee_id = ?",
            (available_employee_id,),
        ).fetchone()[0]
        conn.execute(
            """
            INSERT INTO employee_rosters(
                tenant_id, employee_id, employee_user_id, client_id, site_id,
                shift_id, roster_date, status, source, created_by_user_id,
                updated_by_user_id, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, '2026-08-20', 'scheduled', 'manual', ?, ?,
                      CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (
                tenant_a,
                available_employee_id,
                available_user_id,
                context["client_id"],
                context["site_id"],
                context["shift_id"],
                context["manager_id"],
                context["manager_id"],
            ),
        )
        conn.commit()
        conn.close()
        stale = _select(
            client, case_key, 7, stale_preview, "phase3-change-stale"
        )
        assert stale.status_code == 409
        assert stale.get_json()["code"] == "coverage_candidate_stale"


def test_phase3_leave_readiness_tracks_owner_state_and_cta_is_tenant_site_safe(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, tenant_b = duty_coverage_app
    context = contexts[tenant_a]
    _prepare_phase2(db_path, context, create_case=False)
    conn = sqlite3.connect(db_path)
    leave_id = _insert_absent_leave(conn, context)
    conn.commit()
    conn.close()

    with application.test_client() as client:
        _login(client, context)
        disabled = _create_from_leave(client, leave_id, request_key="phase3-disabled")
    assert disabled.status_code == 404
    _enable_phase3(application, tenant_a)
    with application.test_client() as client:
        _login(client, contexts[tenant_b])
        foreign = _create_from_leave(client, leave_id, request_key="phase3-foreign")
        _login(
            client,
            context,
            role="supervisor",
            user_id=context["supervisor_id"],
            email="duty-supervisor@test.local",
        )
        site_denied = _create_from_leave(client, leave_id, request_key="phase3-site-denied")
        _login(client, context)
        invalid_date = _json_post(
            client,
            "/dashboard/admin/rosters/duty-coverage/cases/from-leave",
            {
                "leave_request_id": leave_id,
                "duty_date": "2026-08-21",
                "request_key": "phase3-invalid-date",
            },
        )
        created = _create_from_leave(client, leave_id, request_key="phase3-readiness")
        case_key = created.get_json()["data"]["case"]["case_key"]
    assert foreign.status_code == 404
    assert site_denied.status_code == 404
    assert invalid_date.status_code == 422

    endpoint = f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/planned"
    expected = {
        "pending": False,
        "approved": True,
        "rejected": False,
        "cancelled": False,
    }
    for status, ready in expected.items():
        conn = sqlite3.connect(db_path)
        conn.execute(
            "UPDATE leave_requests SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (status, leave_id),
        )
        conn.commit()
        conn.close()
        with application.test_client() as client:
            _login(client, context)
            detail = client.get(endpoint)
        assert detail.status_code == 200
        leave = detail.get_json()["data"]["leave"]
        assert leave["status"] == status
        assert leave["ready_for_apply"] is ready


def test_phase3_validation_reject_cancel_permissions_and_no_partial_write(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _prepare_phase2(db_path, context, create_case=False)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    leave_id = _insert_absent_leave(conn, context, status="approved")
    conn.commit()
    protected_before = _protected_snapshot(conn)
    conn.close()
    _enable_phase3(application, tenant_a)

    with application.test_client() as client:
        _login(client, context)
        case_key = _create_from_leave(client, leave_id, request_key="phase3-validate-create").get_json()["data"]["case"]["case_key"]
        candidate = _candidate_preview(client, case_key, "Available")
        selected = _select(client, case_key, 1, candidate, "phase3-validate-select")
        assert selected.status_code == 200
        no_consent = _coordinate(
            client, case_key, 2, "mark_ready", "phase3-validate-no-consent"
        )
        assert no_consent.status_code == 409
        assert no_consent.get_json()["code"] == "coverage_confirmation_required"
        invalid_method = _json_post(
            client,
            f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/planned/confirmation",
            {
                "expected_revision": 2,
                "confirmation_method": "self_service",
                "confirmation_note": "Tidak boleh dicatat koordinator.",
                "request_key": "phase3-invalid-method",
            },
        )
        assert invalid_method.status_code == 422
        stale_confirmation = _confirm(client, case_key, 1, "phase3-stale-confirm")
        assert stale_confirmation.status_code == 409
        assert stale_confirmation.get_json()["code"] == "coverage_stale_revision"
        redacted_confirmation = _json_post(
            client,
            f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/planned/confirmation",
            {
                "expected_revision": 2,
                "confirmation_method": "phone",
                "confirmation_note": "Dikonfirmasi 081234567890 oleh ops@test.local.",
                "request_key": "phase3-validate-confirm",
            },
        )
        assert redacted_confirmation.status_code == 200
        assert _coordinate(
            client, case_key, 3, "mark_ready", "phase3-validate-ready"
        ).status_code == 200
        assert _coordinate(
            client, case_key, 4, "submit_for_approval", "phase3-validate-submit"
        ).status_code == 200

        _login(
            client,
            context,
            role="admin_asistent",
            user_id=context["assistant_id"],
            email="duty-assistant@test.local",
        )
        denied_approve = _decision(
            client, case_key, 5, "approve", "phase3-denied-approve"
        )
        assert denied_approve.status_code == 403
        _login(client, context)
        rejected = _decision(
            client,
            case_key,
            5,
            "reject",
            "phase3-validate-reject",
            reason_note="Kebutuhan operasional berubah.",
        )
        assert rejected.status_code == 200
        assert rejected.get_json()["data"]["case"]["status"] == "REJECTED"
        replay_reject = _decision(
            client,
            case_key,
            5,
            "reject",
            "phase3-validate-reject",
            reason_note="Kebutuhan operasional berubah.",
        )
        assert replay_reject.status_code == 200
        assert replay_reject.get_json()["data"]["command_replayed"] is True

        second = _create_from_leave(client, leave_id, request_key="phase3-cancel-create")
        second_key = second.get_json()["data"]["case"]["case_key"]
        cancelled = _json_post(
            client,
            f"/dashboard/admin/rosters/duty-coverage/cases/{second_key}/planned/cancel",
            {
                "expected_revision": 1,
                "reason_note": "Coverage tidak lagi diperlukan.",
                "request_key": "phase3-cancel-command",
            },
        )
        assert cancelled.status_code == 200
        assert cancelled.get_json()["data"]["case"]["status"] == "CANCELLED"

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    assert _protected_snapshot(conn) == protected_before
    assert conn.execute(
        "SELECT COUNT(*) FROM employee_rosters WHERE source = 'duty_coverage'"
    ).fetchone()[0] == 0
    confirmation_event = conn.execute(
        """
        SELECT details_json FROM duty_coverage_events
        WHERE event_type = 'CONFIRMATION_RECORDED' ORDER BY id LIMIT 1
        """
    ).fetchone()[0]
    assert "081234567890" not in confirmation_event
    assert "ops@test.local" not in confirmation_event
    assert "[redacted-phone]" in confirmation_event
    assert "[redacted-email]" in confirmation_event
    conn.close()


def test_phase3_event_failure_rolls_back_case_selection_atomically(
    duty_coverage_app, monkeypatch
):
    _, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _prepare_phase2(db_path, context, create_case=False)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    leave_id = _insert_absent_leave(conn, context)
    service = DutyCoveragePlannedService(
        conn, tenant_a, identity_secret="phase3-rollback-secret"
    )
    created = service.create_from_leave(
        {
            "leave_request_id": leave_id,
            "duty_date": "2026-08-20",
            "request_key": "phase3-rollback-create",
        },
        actor_user_id=context["manager_id"],
        actor_role="manager_operational",
    )
    conn.commit()
    case_key = created["case"]["case_key"]
    preview = service.preview_service.preview(case_key, query="Available")
    candidate = preview["candidates"][0]
    before_case = dict(
        conn.execute(
            "SELECT * FROM duty_coverage_cases WHERE case_key = ?", (case_key,)
        ).fetchone()
    )
    before_events = conn.execute(
        "SELECT COUNT(*) FROM duty_coverage_events WHERE case_id = ?",
        (before_case["id"],),
    ).fetchone()[0]

    def _fail_event(**_kwargs):
        raise sqlite3.OperationalError("phase3 injected event failure")

    monkeypatch.setattr(service.repository, "_append_event", _fail_event)
    with pytest.raises(sqlite3.OperationalError, match="injected event failure"):
        service.select_candidate(
            case_key,
            {
                "expected_revision": 1,
                "candidate_key": candidate["candidate_key"],
                "freshness_token": candidate["freshness_token"],
                "request_key": "phase3-rollback-select",
            },
            actor_user_id=context["manager_id"],
            actor_role="manager_operational",
        )
    conn.rollback()
    after_case = dict(
        conn.execute(
            "SELECT * FROM duty_coverage_cases WHERE case_key = ?", (case_key,)
        ).fetchone()
    )
    after_events = conn.execute(
        "SELECT COUNT(*) FROM duty_coverage_events WHERE case_id = ?",
        (before_case["id"],),
    ).fetchone()[0]
    assert after_case == before_case
    assert after_events == before_events
    conn.close()
