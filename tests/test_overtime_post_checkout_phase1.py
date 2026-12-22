import sqlite3

import pytest

import app as presensi


def _prepare_phase1_db(tmp_path, monkeypatch):
    db_path = tmp_path / "overtime_post_checkout_phase1.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret-phase1-overtime-post-checkout")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    now = presensi._now_ts()
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute(
            "INSERT INTO tenants (id, name, slug, status, created_at) VALUES (?, ?, ?, 'active', ?)",
            (9100, "OT Phase1 Tenant", "ot-phase1-tenant", now),
        )
        conn.execute(
            """INSERT INTO clients (
                id, tenant_id, name, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (9200, 9100, "OT Phase1 Client", "Jakarta", "client@phase1.test", "021", "PIC", "Ops", "0800", now),
        )
        conn.execute(
            """INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at)
               VALUES (?, ?, ?, ?, 'Asia/Jakarta', 1, ?)""",
            (9300, 9100, 9200, "OT Phase1 Site", now),
        )
        admin_hash = presensi.generate_password_hash("AdminPass123!")
        conn.execute(
            """INSERT INTO users (id, email, name, role, password_hash, is_active, tenant_id, created_at)
               VALUES (?, ?, ?, ?, ?, 1, ?, ?)""",
            (9400, "ot.admin@phase1.test", "OT Admin", "hr_superadmin", admin_hash, 9100, now),
        )
        conn.commit()
    finally:
        conn.close()
    return db_path, presensi.User(
        id=9400,
        email="ot.admin@phase1.test",
        name="OT Admin",
        role="hr_superadmin",
        tenant_id=9100,
    )


def _csrf_token(client):
    with client.session_transaction() as sess:
        token = sess.get("csrf_token") or "test-csrf-token"
        sess["csrf_token"] = token
    return token


def test_overtime_policy_post_checkout_defaults_and_idempotent_schema_upgrade(tmp_path, monkeypatch):
    db_path, admin = _prepare_phase1_db(tmp_path, monkeypatch)

    policy = presensi._create_overtime_policy(
        {
            "name": "Default Policy",
            "effective_from": "2026-12-01",
            "minimum_eligible_minutes": 30,
            "rounding_minutes": 30,
            "maximum_daily_minutes": 240,
            "weekday_multiplier": 1.5,
            "rest_day_multiplier": 2.0,
            "holiday_multiplier": 2.0,
            "holiday_duty_multiplier": 2.0,
        },
        admin,
    )
    assert int(policy["allow_post_checkout_approval"]) == 0
    assert int(policy["post_checkout_max_days"]) == 3
    assert int(policy["post_checkout_sla_hours"]) == 48

    # Verify additive columns exist on overtime_authorizations and schema re-run is idempotent.
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        presensi._ensure_overtime_schema(conn)
        presensi._ensure_overtime_schema(conn)
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(overtime_authorizations)").fetchall()}
        for expected in (
            "approval_timing",
            "policy_id",
            "policy_version",
            "instructed_by_name",
            "instructed_by_role",
            "instruction_channel",
            "instruction_confirmed_at",
        ):
            assert expected in cols
        pcols = {row["name"] for row in conn.execute("PRAGMA table_info(overtime_policies)").fetchall()}
        for expected in (
            "allow_post_checkout_approval",
            "post_checkout_max_days",
            "post_checkout_sla_hours",
        ):
            assert expected in pcols
    finally:
        conn.close()


def test_overtime_policy_api_toggle_validation_and_scope_precedence(tmp_path, monkeypatch):
    db_path, _admin = _prepare_phase1_db(tmp_path, monkeypatch)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        login = client.post(
            "/api/auth/login",
            json={"identifier": "ot.admin@phase1.test", "password": "AdminPass123!", "login_type": "email"},
        )
        assert login.status_code == 200
        csrf = _csrf_token(client)

        # Create tenant-wide policy with default OFF
        base_resp = client.post(
            "/api/overtime/policies",
            json={
                "name": "Tenant Baseline",
                "effective_from": "2026-12-01",
                "minimum_eligible_minutes": 30,
                "rounding_minutes": 30,
                "maximum_daily_minutes": 240,
                "weekday_multiplier": 1.5,
                "rest_day_multiplier": 2.0,
                "holiday_multiplier": 2.0,
                "holiday_duty_multiplier": 2.0,
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert base_resp.status_code == 201, base_resp.get_data(as_text=True)
        base_policy = base_resp.get_json()["data"]
        assert int(base_policy["allow_post_checkout_approval"]) == 0

        # Invalid bounds rejected
        bad_days = client.post(
            "/api/overtime/policies",
            json={
                "name": "Bad Days Policy",
                "effective_from": "2026-12-01",
                "minimum_eligible_minutes": 30,
                "rounding_minutes": 30,
                "maximum_daily_minutes": 240,
                "weekday_multiplier": 1.5,
                "rest_day_multiplier": 2.0,
                "holiday_multiplier": 2.0,
                "holiday_duty_multiplier": 2.0,
                "allow_post_checkout_approval": True,
                "post_checkout_max_days": 0,
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert bad_days.status_code == 400
        assert bad_days.get_json()["reason"] == "invalid_post_checkout_max_days"

        bad_sla = client.put(
            f"/api/overtime/policies/{base_policy['id']}",
            json={"post_checkout_sla_hours": 900},
            headers={"X-CSRF-Token": csrf},
        )
        assert bad_sla.status_code == 400
        assert bad_sla.get_json()["reason"] == "invalid_post_checkout_sla_hours"

        # Enable post-checkout on site-scoped policy
        site_resp = client.post(
            "/api/overtime/policies",
            json={
                "name": "Site Post Checkout ON",
                "client_id": 9200,
                "site_id": 9300,
                "effective_from": "2026-12-01",
                "minimum_eligible_minutes": 30,
                "rounding_minutes": 30,
                "maximum_daily_minutes": 240,
                "weekday_multiplier": 1.5,
                "rest_day_multiplier": 2.0,
                "holiday_multiplier": 2.0,
                "holiday_duty_multiplier": 2.0,
                "allow_post_checkout_approval": True,
                "post_checkout_max_days": 5,
                "post_checkout_sla_hours": 24,
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert site_resp.status_code == 201, site_resp.get_data(as_text=True)
        site_policy = site_resp.get_json()["data"]
        assert int(site_policy["allow_post_checkout_approval"]) == 1
        assert int(site_policy["post_checkout_max_days"]) == 5
        assert int(site_policy["post_checkout_sla_hours"]) == 24

        # Toggle OFF via PUT without losing configured days/sla
        toggle_off = client.put(
            f"/api/overtime/policies/{site_policy['id']}",
            json={"allow_post_checkout_approval": False},
            headers={"X-CSRF-Token": csrf},
        )
        assert toggle_off.status_code == 200
        updated = toggle_off.get_json()["data"]
        assert int(updated["allow_post_checkout_approval"]) == 0
        assert int(updated["post_checkout_max_days"]) == 5
        assert int(updated["post_checkout_sla_hours"]) == 24

        # Toggle back ON and verify resolver precedence (Site overrides Tenant)
        toggle_on = client.put(
            f"/api/overtime/policies/{site_policy['id']}",
            json={"allow_post_checkout_approval": True},
            headers={"X-CSRF-Token": csrf},
        )
        assert toggle_on.status_code == 200

        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        try:
            site_effective = presensi._resolve_overtime_policy(
                conn, tenant_id=9100, client_id=9200, site_id=9300, work_date="2026-12-10"
            )
            other_effective = presensi._resolve_overtime_policy(
                conn, tenant_id=9100, client_id=9200, site_id=9999, work_date="2026-12-10"
            )
            assert int(site_effective["allow_post_checkout_approval"]) == 1
            assert int(other_effective["allow_post_checkout_approval"]) == 0
        finally:
            conn.close()

        # Verify Work Time -> Overtime renders toggle unchecked by default + helper text
        monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
        page = client.get("/dashboard/admin/overtime")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert 'name="allow_post_checkout_approval"' in html
        assert 'name="post_checkout_max_days"' in html
        assert 'name="post_checkout_sla_hours"' in html
        assert "Izinkan approval lembur setelah check-out" in html
        assert "Checkout terlambat saja tidak membuat pengajuan lembur. Employee harus mengajukan pekerjaan tambahan secara eksplisit." in html
        assert 'name="effective_to"' in html
        assert 'name="status"' in html
        assert "data-tso-policy-feedback" in html


def test_overtime_policy_resolution_clarity_deactivate_and_delete_guard(tmp_path, monkeypatch):
    db_path, _admin = _prepare_phase1_db(tmp_path, monkeypatch)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        login = client.post(
            "/api/auth/login",
            json={"identifier": "ot.admin@phase1.test", "password": "AdminPass123!", "login_type": "email"},
        )
        assert login.status_code == 200
        csrf = _csrf_token(client)

        old_resp = client.post(
            "/api/overtime/policies",
            json={
                "name": "Standard Overtime",
                "effective_from": "2026-10-31",
                "minimum_eligible_minutes": 30,
                "rounding_minutes": 30,
                "maximum_daily_minutes": 240,
                "weekday_multiplier": 1.5,
                "rest_day_multiplier": 2.0,
                "holiday_multiplier": 2.0,
                "holiday_duty_multiplier": 2.0,
                "allow_post_checkout_approval": False,
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert old_resp.status_code == 201
        old_id = old_resp.get_json()["data"]["id"]

        new_resp = client.post(
            "/api/overtime/policies",
            json={
                "name": "Standard Overtime 01",
                "effective_from": "2026-11-30",
                "minimum_eligible_minutes": 30,
                "rounding_minutes": 30,
                "maximum_daily_minutes": 240,
                "weekday_multiplier": 1.5,
                "rest_day_multiplier": 2.0,
                "holiday_multiplier": 2.0,
                "holiday_duty_multiplier": 2.0,
                "allow_post_checkout_approval": True,
                "post_checkout_max_days": 3,
                "post_checkout_sla_hours": 48,
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert new_resp.status_code == 201
        new_id = new_resp.get_json()["data"]["id"]

        listed = client.get("/api/overtime/policies").get_json()["data"]
        by_id = {int(p["id"]): p for p in listed}
        assert by_id[new_id]["resolution_state"] == "effective"
        assert by_id[new_id]["is_effective_now"] is True
        assert by_id[old_id]["resolution_state"] == "superseded"
        assert by_id[old_id]["is_effective_now"] is False
        assert by_id[old_id]["superseded_by_name"] == "Standard Overtime 01"
        assert by_id[old_id]["can_delete"] is True

        # Simulate historical authorization referencing old_id -> DELETE must return 409 (not 500)
        conn = sqlite3.connect(str(db_path))
        try:
            now = presensi._now_ts()
            conn.execute(
                """INSERT INTO overtime_authorizations (
                    request_key, idempotency_key, authorization_type, approval_timing,
                    policy_id, tenant_id, employee_id, roster_id, work_date,
                    scheduled_start, scheduled_end, requested_minutes, reason,
                    source_snapshot_json, submitted_at, created_at, updated_at
                ) VALUES ('rk-guard', 'ik-guard', 'hours', 'post_checkout', ?, 9100, 1, 1, '2026-11-01',
                          '08:00', '17:00', 60, 'Test', '{}', ?, ?, ?)""",
                (old_id, now, now, now),
            )
            conn.commit()
        finally:
            conn.close()

        listed2 = {int(p["id"]): p for p in client.get("/api/overtime/policies").get_json()["data"]}
        assert listed2[old_id]["can_delete"] is False
        assert "Nonaktifkan" in listed2[old_id]["delete_block_reason"]

        blocked_del = client.delete(
            f"/api/overtime/policies/{old_id}",
            headers={"X-CSRF-Token": csrf},
        )
        assert blocked_del.status_code == 409
        assert blocked_del.get_json()["code"] == "overtime_policy_in_use"
        assert blocked_del.get_json()["can_deactivate"] is True

        # Deactivate old policy via PUT
        deact = client.put(
            f"/api/overtime/policies/{old_id}",
            json={"status": "inactive"},
            headers={"X-CSRF-Token": csrf},
        )
        assert deact.status_code == 200
        assert deact.get_json()["data"]["status"] == "inactive"
        assert deact.get_json()["data"]["resolution_state"] == "inactive"

        # Unreferenced new policy can still be deleted cleanly
        ok_del = client.delete(
            f"/api/overtime/policies/{new_id}",
            headers={"X-CSRF-Token": csrf},
        )
        assert ok_del.status_code == 200


def test_overtime_policy_project_override_and_fallback_inheritance(tmp_path, monkeypatch):
    db_path, _admin = _prepare_phase1_db(tmp_path, monkeypatch)
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute(
            """INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at)
               VALUES (?, ?, ?, ?, 'Asia/Jakarta', 1, ?)""",
            (9301, 9100, 9200, "OT Phase1 Site B", presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        login = client.post(
            "/api/auth/login",
            json={"identifier": "ot.admin@phase1.test", "password": "AdminPass123!", "login_type": "email"},
        )
        assert login.status_code == 200
        csrf = _csrf_token(client)

        # Create tenant fallback (OFF)
        fb = client.post(
            "/api/overtime/policies",
            json={
                "name": "Tenant Fallback",
                "effective_from": "2026-11-01",
                "minimum_eligible_minutes": 30,
                "rounding_minutes": 30,
                "maximum_daily_minutes": 240,
                "weekday_multiplier": 1.5,
                "rest_day_multiplier": 2.0,
                "holiday_multiplier": 2.0,
                "holiday_duty_multiplier": 2.0,
                "allow_post_checkout_approval": False,
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert fb.status_code == 201
        fb_id = fb.get_json()["data"]["id"]

        # Create project-only override passing only site_id -> client_id auto-derived from sites.client_id
        proj = client.post(
            "/api/overtime/policies",
            json={
                "name": "Project A Override",
                "site_id": 9300,
                "effective_from": "2026-12-01",
                "minimum_eligible_minutes": 30,
                "rounding_minutes": 30,
                "maximum_daily_minutes": 180,
                "weekday_multiplier": 1.5,
                "rest_day_multiplier": 2.0,
                "holiday_multiplier": 2.0,
                "holiday_duty_multiplier": 2.0,
                "allow_post_checkout_approval": True,
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert proj.status_code == 201, proj.get_data(as_text=True)
        proj_data = proj.get_json()["data"]
        assert proj_data["site_id"] == 9300
        assert proj_data["client_id"] == 9200
        proj_id = proj_data["id"]

        # Mismatched client_id/site_id rejected
        bad = client.post(
            "/api/overtime/policies",
            json={
                "name": "Mismatch Scope",
                "client_id": 99999,
                "site_id": 9300,
                "effective_from": "2026-12-01",
                "minimum_eligible_minutes": 30,
                "rounding_minutes": 30,
                "maximum_daily_minutes": 180,
                "weekday_multiplier": 1.5,
                "rest_day_multiplier": 2.0,
                "holiday_multiplier": 2.0,
                "holiday_duty_multiplier": 2.0,
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert bad.status_code == 400
        assert bad.get_json()["reason"] == "overtime_policy_site_client_mismatch"

        # Site A (9300): override wins, tenant fallback is inherited & skipped
        site_a = client.get("/api/overtime/policies?site_id=9300&include_fallbacks=1").get_json()["data"]
        by_a = {int(p["id"]): p for p in site_a}
        assert by_a[proj_id]["scope_tier"] == "project"
        assert by_a[proj_id]["is_inherited_for_site"] is False
        assert by_a[proj_id]["is_effective_for_site"] is True
        assert by_a[fb_id]["scope_tier"] == "tenant"
        assert by_a[fb_id]["is_inherited_for_site"] is True
        assert by_a[fb_id]["is_effective_for_site"] is False

        # Site B (9301): no override -> inherits tenant fallback as effective
        site_b = client.get("/api/overtime/policies?site_id=9301&include_fallbacks=1").get_json()["data"]
        assert len(site_b) == 1
        assert int(site_b[0]["id"]) == fb_id
        assert site_b[0]["is_inherited_for_site"] is True
        assert site_b[0]["is_effective_for_site"] is True

        # Strict mode without include_fallbacks returns only Project A policy
        strict_a = client.get("/api/overtime/policies?site_id=9300").get_json()["data"]
        assert [int(p["id"]) for p in strict_a] == [proj_id]

        # Admin HTML carries selected site/client and scope banner
        monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
        html = client.get("/dashboard/admin/overtime?site_id=9300").get_data(as_text=True)
        assert 'data-tso-policy-scope-banner' in html
        assert 'data-selected-site-id="9300"' in html
        assert 'data-selected-client-id="9200"' in html
        assert 'data-tso-policy-clone' in html
        assert 'Client Default' in html
        assert 'Global Tenant Default' in html
        assert 'data-tso-policy-sim-form' in html
        assert 'data-tso-policy-audit-modal' in html


def test_overtime_policy_enterprise_simulator_audit_client_default_and_lock_guard(tmp_path, monkeypatch):
    db_path, _admin = _prepare_phase1_db(tmp_path, monkeypatch)
    conn = sqlite3.connect(str(db_path))
    try:
        now = presensi._now_ts()
        conn.execute(
            """INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at)
               VALUES (?, ?, ?, ?, 'Asia/Jakarta', 1, ?)""",
            (9301, 9100, 9200, "OT Phase1 Site B", now),
        )
        conn.execute(
            """INSERT INTO timesheets (
                timesheet_key, timesheet_version, contract_version, tenant_id, employee_id,
                client_id, site_id, period_start, period_end, status, attendance_calculation_version,
                summary_json, source_calculation_ids_json, is_active, locked_at, created_at
            ) VALUES ('ts-lock-9300', 1, 'v1', 9100, 1, 9200, 9300, '2026-08-16', '2026-09-15',
                      'approved', 'v1', '{}', '[]', 1, ?, ?)""",
            (now, now),
        )
        ts_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
        conn.execute(
            """INSERT INTO overtime_period_locks (
                timesheet_id, tenant_id, employee_id, period_start, period_end,
                lock_version, status, is_active, reason, locked_at, created_at
            ) VALUES (?, 9100, 1, '2026-08-16', '2026-09-15', 1, 'locked', 1, 'Closed payroll', ?, ?)""",
            (ts_id, now, now),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        login = client.post(
            "/api/auth/login",
            json={"identifier": "ot.admin@phase1.test", "password": "AdminPass123!", "login_type": "email"},
        )
        assert login.status_code == 200
        csrf = _csrf_token(client)

        def _base_payload(**overrides):
            body = {
                "name": "Base",
                "effective_from": "2026-10-01",
                "minimum_eligible_minutes": 30,
                "rounding_minutes": 30,
                "maximum_daily_minutes": 240,
                "weekday_multiplier": 1.5,
                "rest_day_multiplier": 2.0,
                "holiday_multiplier": 2.0,
                "holiday_duty_multiplier": 2.0,
            }
            body.update(overrides)
            return body

        # 1) Effective-date lock guard blocks creating policy overlapping locked period 2026-08-16..2026-09-15
        retro = client.post(
            "/api/overtime/policies",
            json=_base_payload(name="Retro Policy", site_id=9300, effective_from="2026-09-01"),
            headers={"X-CSRF-Token": csrf},
        )
        assert retro.status_code == 400
        assert "terkunci" in retro.get_json()["message"]

        # 2) Create 3-tier hierarchy after locked period: Global Default -> Client Default -> Project A Override
        g_resp = client.post(
            "/api/overtime/policies",
            json=_base_payload(name="Global Default", effective_from="2026-10-01", allow_post_checkout_approval=False),
            headers={"X-CSRF-Token": csrf},
        )
        assert g_resp.status_code == 201, g_resp.get_data(as_text=True)
        g_id = g_resp.get_json()["data"]["id"]

        c_resp = client.post(
            "/api/overtime/policies",
            json=_base_payload(name="Client Default", client_id=9200, effective_from="2026-10-15", allow_post_checkout_approval=False),
            headers={"X-CSRF-Token": csrf},
        )
        assert c_resp.status_code == 201, c_resp.get_data(as_text=True)
        c_id = c_resp.get_json()["data"]["id"]

        p_resp = client.post(
            "/api/overtime/policies",
            json=_base_payload(name="Project A Policy", site_id=9300, effective_from="2026-11-01", allow_post_checkout_approval=True),
            headers={"X-CSRF-Token": csrf},
        )
        assert p_resp.status_code == 201, p_resp.get_data(as_text=True)
        p_id = p_resp.get_json()["data"]["id"]

        # 3) Effective Policy Simulator
        sim_a = client.get("/api/overtime/policies/simulate?site_id=9300&work_date=2026-12-01").get_json()["data"]
        assert sim_a["effective_tier"] == "project"
        assert sim_a["effective_policy"]["id"] == p_id
        chain_a = {c["tier"]: c["status"] for c in sim_a["resolution_chain"]}
        assert chain_a == {"project": "winner", "client": "skipped", "tenant": "skipped"}

        sim_b = client.get("/api/overtime/policies/simulate?site_id=9301&work_date=2026-12-01").get_json()["data"]
        assert sim_b["effective_tier"] == "client"
        assert sim_b["effective_policy"]["id"] == c_id
        chain_b = {c["tier"]: c["status"] for c in sim_b["resolution_chain"]}
        assert chain_b == {"project": "missing", "client": "winner", "tenant": "skipped"}

        sim_early = client.get("/api/overtime/policies/simulate?site_id=9301&work_date=2026-10-05").get_json()["data"]
        assert sim_early["effective_tier"] == "tenant"
        assert sim_early["effective_policy"]["id"] == g_id

        sim_locked = client.get("/api/overtime/policies/simulate?site_id=9300&work_date=2026-09-01").get_json()["data"]
        assert sim_locked["locked_period"] is not None

        # 4) Moving Project A effective_from backward into locked period fails with 409
        retro_upd = client.put(
            f"/api/overtime/policies/{p_id}",
            json={"effective_from": "2026-09-10"},
            headers={"X-CSRF-Token": csrf},
        )
        assert retro_upd.status_code == 409
        assert retro_upd.get_json()["code"] == "overtime_policy_locked_period"

        # 5) Normal update + deactivate + delete generate Audit Trail entries with diffs
        upd = client.put(
            f"/api/overtime/policies/{p_id}",
            json={"maximum_daily_minutes": 300},
            headers={"X-CSRF-Token": csrf},
        )
        assert upd.status_code == 200
        deact = client.put(
            f"/api/overtime/policies/{p_id}",
            json={"status": "inactive"},
            headers={"X-CSRF-Token": csrf},
        )
        assert deact.status_code == 200
        dele = client.delete(
            f"/api/overtime/policies/{p_id}",
            headers={"X-CSRF-Token": csrf},
        )
        assert dele.status_code == 200

        audits = client.get(f"/api/overtime/policies/audit?policy_id={p_id}").get_json()["data"]
        actions = [a["action"] for a in audits]
        assert "CREATE" in actions
        assert "UPDATE" in actions
        assert "DEACTIVATE" in actions
        assert "DELETE" in actions
        upd_entry = next(a for a in audits if a["action"] == "UPDATE")
        assert upd_entry["changed_fields"]["maximum_daily_minutes"] == {"from": 240, "to": 300}
