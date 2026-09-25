import sqlite3

import app


def _seed_setting(
    conn,
    *,
    tenant_id,
    scope_type,
    client_id=None,
    site_id=None,
    position_id=None,
    employee_id=None,
    enabled=True,
):
    now = "2026-09-24T00:00:00Z"
    cur = conn.execute(
        """
        INSERT INTO employee_capability_settings
            (tenant_id, scope_type, client_id, site_id, position_id, employee_id, effective_from, status, revision, created_at)
        VALUES (?, ?, ?, ?, ?, ?, '2026-01-01', 'active', 1, ?)
        """,
        (tenant_id, scope_type, client_id, site_id, position_id, employee_id, now),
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
    _seed_setting(conn, tenant_id=7, scope_type="POSITION", position_id=9, enabled=True)
    _seed_setting(conn, tenant_id=7, scope_type="EMPLOYEE", site_id=None, employee_id=42, enabled=False)
    conn.commit()

    result = app._resolve_employee_capabilities_shadow(
        conn,
        tenant_id=7,
        client_id=3,
        site_id=11,
        position_id=9,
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

    position_result = app._resolve_employee_capabilities_shadow(
        conn,
        tenant_id=7,
        client_id=3,
        site_id=11,
        position_id=9,
        employee_id=None,
        as_of_date="2026-09-24",
        compatibility_values={"attendance.break_time": True},
    )
    assert position_result["capabilities"]["attendance.break_time"]["source"] == "position_setting"
    conn.close()


def test_phase1_schema_upgrade_adds_position_scope_without_losing_values(tmp_path):
    db_path = tmp_path / "capability_position_upgrade.db"
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute(
        """
        CREATE TABLE capability_catalog (
            capability_key TEXT PRIMARY KEY,
            label TEXT NOT NULL,
            domain TEXT NOT NULL,
            commercial_mode TEXT NOT NULL,
            tenant_control TEXT NOT NULL,
            default_enabled INTEGER NOT NULL DEFAULT 0,
            regulation_owner TEXT,
            version INTEGER NOT NULL DEFAULT 1,
            status TEXT NOT NULL DEFAULT 'active',
            created_at TEXT NOT NULL,
            updated_at TEXT
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE employee_capability_settings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tenant_id INTEGER NOT NULL,
            scope_type TEXT NOT NULL CHECK (scope_type IN ('TENANT','CLIENT','SITE','EMPLOYEE')),
            client_id INTEGER,
            site_id INTEGER,
            employee_id INTEGER,
            effective_from TEXT NOT NULL,
            effective_to TEXT,
            status TEXT NOT NULL DEFAULT 'active',
            revision INTEGER NOT NULL DEFAULT 1,
            created_by_user_id INTEGER,
            updated_by_user_id INTEGER,
            created_at TEXT NOT NULL,
            updated_at TEXT,
            source_type TEXT,
            source_id INTEGER,
            CHECK ((scope_type = 'TENANT' AND client_id IS NULL AND site_id IS NULL AND employee_id IS NULL)
                OR (scope_type = 'CLIENT' AND client_id IS NOT NULL AND site_id IS NULL AND employee_id IS NULL)
                OR (scope_type = 'SITE' AND site_id IS NOT NULL AND employee_id IS NULL)
                OR (scope_type = 'EMPLOYEE' AND employee_id IS NOT NULL))
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE employee_capability_values (
            setting_id INTEGER NOT NULL,
            capability_key TEXT NOT NULL,
            enabled INTEGER NOT NULL CHECK (enabled IN (0,1)),
            updated_at TEXT,
            PRIMARY KEY (setting_id, capability_key),
            FOREIGN KEY (setting_id) REFERENCES employee_capability_settings(id) ON DELETE CASCADE,
            FOREIGN KEY (capability_key) REFERENCES capability_catalog(capability_key)
        )
        """
    )
    conn.execute(
        """
        INSERT INTO capability_catalog (
            capability_key, label, domain, commercial_mode, tenant_control,
            default_enabled, created_at
        ) VALUES ('attendance.break_time', 'Break Time', 'attendance', 'CORE', 'CONFIGURABLE', 1, '2026-01-01')
        """
    )
    setting_id = conn.execute(
        """
        INSERT INTO employee_capability_settings (
            tenant_id, scope_type, site_id, effective_from, status, revision, created_at
        ) VALUES (7, 'SITE', 11, '2026-01-01', 'active', 1, '2026-01-01')
        """
    ).lastrowid
    conn.execute(
        """
        INSERT INTO employee_capability_values
            (setting_id, capability_key, enabled, updated_at)
        VALUES (?, 'attendance.break_time', 0, '2026-01-01')
        """,
        (setting_id,),
    )
    conn.commit()

    app._ensure_employee_capability_schema(conn)
    columns = app._table_columns(conn, "employee_capability_settings")
    assert "position_id" in columns
    preserved = conn.execute(
        "SELECT enabled FROM employee_capability_values WHERE setting_id = ?",
        (setting_id,),
    ).fetchone()
    assert preserved["enabled"] == 0
    conn.execute(
        """
        INSERT INTO employee_capability_settings (
            tenant_id, scope_type, position_id, effective_from, status, revision, created_at
        ) VALUES (7, 'POSITION', 77, '2026-01-01', 'active', 1, '2026-01-01')
        """
    )
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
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
