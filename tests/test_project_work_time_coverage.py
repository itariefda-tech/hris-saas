import app as presensi
from tests.test_duty_coverage_phase1_foundation import duty_coverage_app, _login
from tests.test_overtime_coverage_compensation_phase2 import _apply_off_day_coverage, _create_policy, _persist_completed_attendance
from tests.test_overtime_coverage_compensation_phase3 import _approved_timesheet, _set_overtime_rate


def test_project_coverage_uses_same_evidence_idempotency_and_denies_foreign_site(duty_coverage_app):
    application, db_path, contexts, tenant_id, tenant_b = duty_coverage_app
    context = contexts[tenant_id]
    key, candidate = _apply_off_day_coverage(application, db_path, context)
    _create_policy(context)
    _persist_completed_attendance(candidate, tenant_id)
    evidence = presensi._classify_overtime_coverage_extra_duty(tenant_id=tenant_id, case_key=key)["evidence"]
    sheet = _approved_timesheet(candidate, context)
    _set_overtime_rate(candidate, context)
    conn = presensi._db_connect()
    conn.execute("UPDATE tenants SET organization_type='outsourcing_workforce' WHERE id=?", (tenant_id,))
    conn.commit()
    conn.close()
    prefix = f"/api/projects/{context['site_id']}"
    with application.test_client() as client:
        _login(client, context)
        with client.session_transaction() as session:
            session["csrf_token"] = "project-coverage-csrf"
        headers = {"X-CSRF-Token": "project-coverage-csrf"}
        response = client.get(prefix + "/overtime/coverage-evidence")
        assert response.status_code == 200, response.json
        assert response.json["data"][0]["id"] == evidence["id"]
        assert key in client.get(prefix + "/overtime/coverage-evidence/export.csv").get_data(as_text=True)
        created = client.post(prefix + "/overtime/coverage-candidates", json={"evidence_id": evidence["id"]}, headers=headers)
        assert created.status_code == 201, created.json
        replay = client.post("/api/overtime/coverage-candidates", json={"evidence_id": evidence["id"]}, headers=headers)
        assert replay.json["data"]["id"] == created.json["data"]["id"]
        assert created.json["data"]["timesheet_id"] == sheet["id"]
        # Corrupt only a disposable snapshot to prove the adapter fails closed.
        conn = presensi._db_connect()
        conn.execute("UPDATE timesheets SET source_calculation_ids_json='[99999999]' WHERE id=?", (sheet["id"],))
        conn.commit()
        conn.close()
        rejected = client.post(prefix + "/overtime/coverage-candidates", json={"evidence_id": evidence["id"]}, headers=headers)
        assert rejected.status_code == 403
        assert client.get(prefix + "/overtime/requests").json["data"] == []
        _login(client, contexts[tenant_b])
        assert client.get(prefix + "/overtime/coverage-evidence").status_code in (403, 404)
