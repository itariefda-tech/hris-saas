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
