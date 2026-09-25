import json

import app as presensi
from tests.test_employee_capability_phase3 import _authenticated_client


def test_phase4_records_configuration_routes_and_writers_without_android_routes(tmp_path, monkeypatch):
    actor, _employee, _current_user, client = _authenticated_client(tmp_path, monkeypatch)
    headers = {"X-CSRF-Token": "csrf-test"}

    assert client.get("/dashboard/admin/employee-capabilities").status_code == 200
    assert client.get("/dashboard/admin/policies?tab=policies").status_code == 200
    saved = client.post(
        "/api/admin/employee-capabilities/settings",
        json={
            "scope_type": "TENANT",
            "effective_from": "2026-01-01",
            "capabilities": {"attendance.break_time": False},
        },
        headers=headers,
    )
    assert saved.status_code == 200

    report = presensi._employee_capability_phase4_report(tenant_id=actor.tenant_id)
    assert report["canonical_route_hits"] >= 2
    assert report["canonical_writer_hits"] >= 1
    assert report["legacy_route_hits"] >= 1
    assert report["legacy_removal_allowed"] is False
    assert report["external_zero_use_proven"] is False
    assert report["android_attendance_routes_instrumented"] is False

    observed = set(presensi.EMPLOYEE_CAPABILITY_PHASE4_OBSERVED_ROUTES)
    assert "mobile_api.mobile_attendance_today" not in observed
    assert "mobile_api.mobile_attendance_checkin" not in observed
    assert "mobile_api.mobile_attendance_checkout" not in observed
    assert "attendance_checkin" not in observed
    assert "attendance_checkout" not in observed


def test_phase4_legacy_writer_telemetry_is_explicit_and_fail_closed_for_removal(tmp_path, monkeypatch):
    actor, _employee, _current_user, client = _authenticated_client(tmp_path, monkeypatch)
    response = client.post(
        "/dashboard/admin/policies/leave-policy/save",
        data={
            "csrf_token": "csrf-test",
            "name": "Phase 4 Legacy Evidence",
            "scope_type": "SITE",
            "client_id": "50200",
            "site_id": "50300",
            "effective_from": "2026-01-01",
            "enable_leave_request": "1",
            "annual_enabled": "1",
            "sick_enabled": "1",
            "permission_enabled": "1",
            "special_enabled": "1",
            "unpaid_enabled": "1",
            "status": "active",
        },
        headers={"X-CSRF-Token": "csrf-test"},
    )
    assert response.status_code == 302

    report = presensi._employee_capability_phase4_report(tenant_id=actor.tenant_id)
    assert report["legacy_writer_hits"] >= 1
    assert "legacy_writer_usage_observed" in report["blockers"]
    assert report["legacy_removal_allowed"] is False


def test_phase4_disposable_rehearsal_restores_capability_and_legacy_fingerprints(tmp_path, monkeypatch):
    actor, _employee, _current_user, client = _authenticated_client(tmp_path, monkeypatch)
    client.post(
        "/dashboard/admin/policies/leave-policy/save",
        data={
            "csrf_token": "csrf-test",
            "name": "Phase 4 Rehearsal Leave",
            "scope_type": "SITE",
            "client_id": "50200",
            "site_id": "50300",
            "effective_from": "2026-01-01",
            "enable_leave_request": "1",
            "annual_enabled": "0",
            "sick_enabled": "1",
            "permission_enabled": "1",
            "special_enabled": "1",
            "unpaid_enabled": "1",
            "status": "active",
        },
        headers={"X-CSRF-Token": "csrf-test"},
    )
    client.post(
        "/dashboard/admin/policies/create",
        data={
            "csrf_token": "csrf-test",
            "scope_type": "SITE",
            "client_id": "50200",
            "site_id": "50300",
            "effective_from": "2026-01-01",
            "allow_gps": "1",
            "allow_qr": "1",
            "require_selfie": "0",
            "auto_checkout": "0",
            "strict_proof_required": "1",
        },
        headers={"X-CSRF-Token": "csrf-test"},
    )
    presensi._create_break_schedule(
        {
            "scope_type": "SITE",
            "client_id": 50200,
            "site_id": 50300,
            "name": "Phase 4 Rehearsal Break",
            "break_type": "event_based",
            "break_minutes": 30,
            "break_paid": 0,
            "effective_from": "2026-01-01",
            "status": "active",
        },
        actor,
    )

    result = presensi._employee_capability_phase4_rehearsal(tenant_id=actor.tenant_id)

    assert result["status"] == "PASS"
    assert result["projected_compatibility_writes"] >= 3
    assert result["projection_errors"] == []
    assert result["legacy_unchanged_during_projection"] is True
    assert result["rollback_verified"] is True
    assert result["production_database_mutated"] is False
    assert presensi._employee_capability_snapshot_equal(
        result["before_snapshot"], result["restored_snapshot"]
    )


def test_phase4_rehearsal_cli_requires_three_disposable_guards(tmp_path, monkeypatch):
    actor, _employee, _current_user, _client = _authenticated_client(tmp_path, monkeypatch)
    monkeypatch.delenv("EMPLOYEE_CAPABILITY_ENFORCEMENT_ENABLED", raising=False)
    application = presensi.create_app()
    runner = application.test_cli_runner()

    denied = runner.invoke(
        args=["employee-capability-phase4-rehearsal", "--tenant-id", str(actor.tenant_id)]
    )
    assert denied.exit_code != 0
    assert "Rehearsal ditolak" in denied.output

    report = runner.invoke(
        args=[
            "employee-capability-phase4-report",
            "--tenant-id",
            str(actor.tenant_id),
            "--json-output",
        ]
    )
    assert report.exit_code == 0
    payload = json.loads(report.output)
    assert payload["legacy_removal_allowed"] is False
    assert payload["runtime_cutover"] is False
    assert payload["local_zero_use_candidate"] is False
    assert "observation_window_not_declared" in payload["blockers"]

    monkeypatch.setenv("PRESENSI_DB_PATH", str(presensi.DB_PATH))
    monkeypatch.setenv("EMPLOYEE_CAPABILITY_REHEARSAL_DISPOSABLE", "1")
    rehearsed = runner.invoke(
        args=[
            "employee-capability-phase4-rehearsal",
            "--tenant-id",
            str(actor.tenant_id),
            "--confirm-disposable",
            "--json-output",
        ]
    )
    assert rehearsed.exit_code == 0, rehearsed.output
    rehearsal_payload = json.loads(rehearsed.output)
    assert rehearsal_payload["status"] == "PASS"
    assert rehearsal_payload["rollback_verified"] is True
    assert rehearsal_payload["production_database_mutated"] is False
