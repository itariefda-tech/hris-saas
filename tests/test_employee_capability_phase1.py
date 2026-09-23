import sqlite3

import app


def _seed_setting(conn, *, tenant_id, scope_type, client_id=None, site_id=None, employee_id=None, enabled=True):
    now = "2026-09-24T00:00:00Z"
    cur = conn.execute(
        """
        INSERT INTO employee_capability_settings
            (tenant_id, scope_type, client_id, site_id, employee_id, effective_from, status, revision, created_at)
        VALUES (?, ?, ?, ?, ?, '2026-01-01', 'active', 1, ?)
        """,
        (tenant_id, scope_type, client_id, site_id, employee_id, now),
    )
    conn.execute(
        "INSERT INTO employee_capability_values (setting_id, capability_key, enabled, updated_at) VALUES (?, 'attendance.break_time', ?, ?)",
        (cur.lastrowid, int(enabled), now),
    )


def test_phase1_schema_seeds_catalog_and_resolves_scope_precedence(tmp_path, monkeypatch):
    db_path = tmp_path / "capability.db"
    monkeypatch.setattr(app, "DB_PATH", str(db_path))
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    app._ensure_employee_capability_schema(conn)
    _seed_setting(conn, tenant_id=7, scope_type="TENANT", enabled=False)
    _seed_setting(conn, tenant_id=7, scope_type="SITE", site_id=11, enabled=True)
    _seed_setting(conn, tenant_id=7, scope_type="EMPLOYEE", site_id=None, employee_id=42, enabled=False)
    conn.commit()

    result = app._resolve_employee_capabilities_shadow(
        conn,
        tenant_id=7,
        client_id=3,
        site_id=11,
        employee_id=42,
        as_of_date="2026-09-24",
        compatibility_values={"attendance.break_time": True},
    )

    assert result["capabilities"]["attendance.break_time"]["enabled"] is False
    assert result["capabilities"]["attendance.break_time"]["source"] == "employee_setting"
    assert result["capabilities"]["attendance.break_time"]["revision"] == 1
    assert result["capabilities"]["attendance.break_time"]["reason"] == "disabled_by_tenant"
    assert result["mismatch_count"] == 1
    assert result["capabilities"]["attendance.gps"]["enabled"] is True
    conn.close()


def test_phase1_shadow_report_is_read_only_for_legacy_tables(tmp_path, monkeypatch):
    db_path = tmp_path / "report.db"
    monkeypatch.setattr(app, "DB_PATH", str(db_path))
    app._init_db()
    payload = app._employee_capability_shadow_report()
    assert payload["status"] == "READY_FOR_SHADOW"
    assert payload["runtime_cutover"] is False
    assert payload["catalog_count"] == len(app.EMPLOYEE_CAPABILITY_CATALOG)


def test_attendance_enforcement_is_default_off_and_rejects_disabled_checkin(monkeypatch):
    shadow = {
        "capabilities": {
            "attendance": {"enabled": True, "source": "tenant_setting"},
            "attendance.gps": {"enabled": False, "source": "site_setting"},
        }
    }
    monkeypatch.delenv("EMPLOYEE_CAPABILITY_ENFORCEMENT_ENABLED", raising=False)
    assert app._employee_capability_attendance_rejection(shadow, action="checkin", method="gps") is None

    monkeypatch.setenv("EMPLOYEE_CAPABILITY_ENFORCEMENT_ENABLED", "1")
    rejection = app._employee_capability_attendance_rejection(shadow, action="checkin", method="gps")
    assert rejection["code"] == "CAPABILITY_DISABLED"
    assert rejection["capability_key"] == "attendance.gps"
    assert rejection["source"] == "site_setting"


def test_attendance_checkout_remains_recovery_path_when_capability_disabled(monkeypatch):
    monkeypatch.setenv("EMPLOYEE_CAPABILITY_ENFORCEMENT_ENABLED", "true")
    shadow = {
        "capabilities": {
            "attendance": {"enabled": False, "source": "tenant_setting"},
            "attendance.gps": {"enabled": False, "source": "tenant_setting"},
        }
    }
    assert app._employee_capability_attendance_rejection(shadow, action="checkout", method="gps") is None


def test_break_end_remains_recovery_path_when_break_time_is_disabled(monkeypatch):
    monkeypatch.setenv("EMPLOYEE_CAPABILITY_ENFORCEMENT_ENABLED", "1")
    shadow = {
        "capabilities": {
            "attendance": {"enabled": True, "source": "tenant_setting"},
            "attendance.break_time": {"enabled": False, "source": "site_setting"},
        }
    }
    rejection = app._employee_capability_break_rejection(shadow, action="break_start")
    assert rejection["code"] == "CAPABILITY_DISABLED"
    assert rejection["capability_key"] == "attendance.break_time"
    assert app._employee_capability_break_rejection(shadow, action="break_end") is None
