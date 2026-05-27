import hashlib
import hmac
import json
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


def _payment_signature(payload: dict, secret: str) -> tuple[bytes, str]:
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    signature = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
    return raw, signature


@pytest.fixture()
def workforce_saas_baseline_db(tmp_path, monkeypatch):
    db_path = tmp_path / "workforce_saas_baseline.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-workforce-saas")
    presensi._init_db()

    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            INSERT INTO clients (
                id, name, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, created_at
            ) VALUES
                (1, 'Client Alpha', 'Jakarta', 'alpha@test.local', '021',
                 'PIC Alpha', 'Ops', '0811', '2026-05-01 08:00:00'),
                (2, 'Client Beta', 'Bandung', 'beta@test.local', '022',
                 'PIC Beta', 'Ops', '0822', '2026-05-01 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO sites (id, client_id, name, is_active, created_at)
            VALUES
                (10, 1, 'Alpha Site', 1, '2026-05-01 08:00:00'),
                (20, 2, 'Beta Site', 1, '2026-05-01 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, client_id, site_id, created_at
            ) VALUES
                (100, 'alpha-admin@test.local', 'Alpha Admin', 'client_admin',
                 'hash', 1, 'enterprise', 1, 10, '2026-05-01 08:00:00'),
                (200, 'global-admin@test.local', 'Global Admin', 'hr_superadmin',
                 'hash', 1, 'enterprise', NULL, NULL, '2026-05-01 08:00:00'),
                (300, 'worker@test.local', 'Worker', 'employee',
                 'hash', 1, 'enterprise', 1, 10, '2026-05-01 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO assignments (
                id, employee_user_id, client_id, site_id, branch_id,
                start_date, status, created_at
            ) VALUES
                (1000, 300, 1, 10, 10, '2026-05-01', 'ACTIVE', '2026-05-01 08:00:00'),
                (1001, 300, 2, 20, 20, '2026-05-01', 'ENDED', '2026-05-01 08:00:00')
            """
        )
        conn.commit()
    finally:
        conn.close()

    return db_path


def _session_user(client, *, user_id: int, email: str, role: str, client_id=None, site_id=None, tenant_id=None):
    with client.session_transaction() as sess:
        sess["user"] = {
            "id": user_id,
            "email": email,
            "role": role,
            "name": email,
            "tier": "enterprise",
            "client_id": client_id,
            "site_id": site_id,
            "tenant_id": tenant_id,
        }
        sess["csrf_token"] = "csrf-workforce-saas-baseline"


def test_client_admin_clients_api_is_limited_to_own_client(workforce_saas_baseline_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=100,
            email="alpha-admin@test.local",
            role="client_admin",
            client_id=1,
            site_id=10,
        )

        response = client.get("/api/clients")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert payload["data"] == [{"id": 1, "name": "Client Alpha"}]


def test_client_admin_sites_api_ignores_cross_client_filter(workforce_saas_baseline_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=100,
            email="alpha-admin@test.local",
            role="client_admin",
            client_id=1,
            site_id=10,
        )

        response = client.get("/api/sites?client_id=2")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert [site["id"] for site in payload["data"]] == [10]
    assert all(site["client_id"] == 1 for site in payload["data"])


def test_global_admin_sites_api_can_filter_by_requested_client(workforce_saas_baseline_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=200,
            email="global-admin@test.local",
            role="hr_superadmin",
        )

        response = client.get("/api/sites?client_id=2")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert [site["id"] for site in payload["data"]] == [20]
    assert all(site["client_id"] == 2 for site in payload["data"])


def test_assignment_listing_remains_anchored_to_site_client(workforce_saas_baseline_db):
    alpha_assignments = presensi._list_assignments_by_client(1)
    beta_assignments = presensi._list_assignments_by_client(2)

    assert [assignment["id"] for assignment in alpha_assignments] == [1000]
    assert [assignment["id"] for assignment in beta_assignments] == [1001]


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}


def test_phase2_3_schema_adds_tenant_and_hierarchy_foundation(workforce_saas_baseline_db):
    presensi._init_db()

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
        }
        assert {
            "tenants",
            "tenant_settings",
            "branches",
            "projects",
            "tenant_modules",
            "subscription_packages",
            "billing_plans",
            "subscriptions",
            "subscription_addons",
            "payment_webhook_events",
            "invoices",
            "tenant_api_keys",
            "tenant_api_usage_logs",
            "tenant_webhook_endpoints",
            "tenant_integrations",
            "operational_metric_snapshots",
            "patrol_analytics_snapshots",
            "workforce_intelligence_snapshots",
            "tenant_role_policies",
            "user_sessions",
            "sensitive_documents",
            "security_retention_runs",
            "login_monitoring_snapshots",
            "platform_background_jobs",
            "platform_health_snapshots",
            "platform_scaling_readiness_checks",
            "disaster_recovery_runs",
        } <= tables

        assert {"tenant_id", "organization_type"} <= _columns(conn, "clients")
        assert {"tenant_id", "branch_id", "project_id"} <= _columns(conn, "sites")
        assert {"tenant_id", "project_id"} <= _columns(conn, "assignments")
        assert {"tenant_id", "project_id"} <= _columns(conn, "attendance")
        assert {"tenant_id", "project_id", "site_id"} <= _columns(conn, "audit_logs")
        assert {"tenant_id", "branch_id", "project_id"} <= _columns(conn, "user_scopes")

        tenant = conn.execute(
            "SELECT id, organization_type, status FROM tenants WHERE slug = ?",
            (presensi.TENANT_DEFAULT_SLUG,),
        ).fetchone()
        assert tenant is not None
        assert tenant[1] == presensi.TENANT_ORG_OUTSOURCING
        assert tenant[2] == "active"

        settings = conn.execute(
            "SELECT tenant_id, timezone, locale FROM tenant_settings WHERE tenant_id = ?",
            (tenant[0],),
        ).fetchone()
        assert settings == (tenant[0], "Asia/Jakarta", "id-ID")
    finally:
        conn.close()


def test_phase4_subscription_catalog_and_default_subscription_are_seeded(workforce_saas_baseline_db):
    presensi._init_db()

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        packages = {
            row["package_key"]
            for row in conn.execute("SELECT package_key FROM subscription_packages").fetchall()
        }
        assert {
            presensi.SUBSCRIPTION_PACKAGE_BASIC,
            presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
            presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO_PLUS,
            presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        } <= packages

        tenant = conn.execute(
            "SELECT id FROM tenants WHERE slug = ?",
            (presensi.TENANT_DEFAULT_SLUG,),
        ).fetchone()
        subscription = conn.execute(
            """
            SELECT package_key, status, is_current
            FROM subscriptions
            WHERE tenant_id = ? AND is_current = 1
            """,
            (tenant["id"],),
        ).fetchone()
        assert subscription["package_key"] == presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO
        assert subscription["status"] == presensi.SUBSCRIPTION_STATUS_ACTIVE
        assert subscription["is_current"] == 1
    finally:
        conn.close()


def test_phase4_subscription_activation_enables_package_and_addon_modules(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Phase 4 Tenant", "outsourcing")

    subscription = presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        addons=[presensi.ADDON_PATROL, presensi.ADDON_API_ACCESS],
        source="test",
    )
    summary = presensi._tenant_subscription_summary(tenant_id)

    assert subscription["package_key"] == presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE
    assert summary["access_allowed"] is True
    assert presensi.ADDON_PATROL in summary["addons"]
    assert presensi._tenant_module_enabled(tenant_id, presensi.MODULE_CLIENT_ORGANIZATION) is True
    assert presensi._tenant_module_enabled(tenant_id, presensi.MODULE_GUARD_TOUR) is True
    assert presensi._tenant_module_enabled(tenant_id, presensi.MODULE_API_ACCESS) is True


def test_phase4_subscription_lifecycle_controls_module_access(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Lifecycle Tenant", "multi_branch")
    subscription = presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO_PLUS,
        status=presensi.SUBSCRIPTION_STATUS_ACTIVE,
        addons=[presensi.ADDON_REPORTING_ADVANCED],
        source="test",
    )

    presensi._set_tenant_subscription_status(
        subscription["id"],
        presensi.SUBSCRIPTION_STATUS_PAST_DUE,
        grace_until="2099-12-31",
    )
    assert presensi._tenant_module_enabled(tenant_id, presensi.MODULE_ADVANCED_REPORTING) is True

    presensi._set_tenant_subscription_status(
        subscription["id"],
        presensi.SUBSCRIPTION_STATUS_SUSPENDED,
    )
    summary = presensi._tenant_subscription_summary(tenant_id)
    assert summary["access_allowed"] is False
    assert presensi._tenant_module_enabled(tenant_id, presensi.MODULE_MULTI_BRANCH) is False


def test_phase5_payment_webhook_activates_subscription_invoice_and_api_key(workforce_saas_baseline_db, monkeypatch):
    monkeypatch.setenv("PAYMENT_WEBHOOK_SECRET", "payment-secret")
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    payload = {
        "event_id": "evt-paid-001",
        "type": presensi.PAYMENT_EVENT_PAYMENT_SUCCEEDED,
        "gateway": "test_gateway",
        "data": {
            "tenant": {
                "name": "Paid Tenant",
                "slug": "paid-tenant",
                "organization_type": "outsourcing",
            },
            "client_id": 1,
            "package_key": presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
            "addons": [presensi.ADDON_API_ACCESS],
            "invoice_id": "INV-PAID-001",
            "amount": 1500000,
            "currency": "IDR",
            "period_start": "2026-05-01",
            "period_end": "2026-05-31",
            "auto_generate_api_key": True,
        },
    }
    raw, signature = _payment_signature(payload, "payment-secret")

    with flask_app.test_client() as client:
        response = client.post(
            "/api/payment/webhook",
            data=raw,
            content_type="application/json",
            headers={"X-Payment-Signature": signature},
        )
        duplicate = client.post(
            "/api/payment/webhook",
            data=raw,
            content_type="application/json",
            headers={"X-Payment-Signature": signature},
        )

    assert response.status_code == 200
    body = response.get_json()
    assert body["ok"] is True
    assert body["duplicate"] is False
    assert body["result"]["api_key"]["plaintext_token"].startswith("gmi_")
    assert duplicate.status_code == 200
    assert duplicate.get_json()["duplicate"] is True

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        tenant = conn.execute("SELECT id FROM tenants WHERE slug = 'paid-tenant'").fetchone()
        subscription = conn.execute(
            "SELECT package_key, status FROM subscriptions WHERE tenant_id = ? AND is_current = 1",
            (tenant["id"],),
        ).fetchone()
        invoice = conn.execute("SELECT status, amount_paid FROM invoices WHERE external_invoice_id = 'INV-PAID-001'").fetchone()
        events = conn.execute("SELECT processing_status FROM payment_webhook_events WHERE event_id = 'evt-paid-001'").fetchall()
        tenant_keys = conn.execute("SELECT token_hash, token_prefix FROM tenant_api_keys WHERE tenant_id = ?", (tenant["id"],)).fetchall()
        client_tokens = conn.execute("SELECT token_hash, token_prefix FROM api_client_tokens WHERE client_id = 1").fetchall()
    finally:
        conn.close()

    assert subscription["package_key"] == presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE
    assert subscription["status"] == presensi.SUBSCRIPTION_STATUS_ACTIVE
    assert invoice["status"] == presensi.INVOICE_STATUS_PAID
    assert invoice["amount_paid"] == 1500000
    assert [row["processing_status"] for row in events] == ["processed"]
    assert len(tenant_keys) == 1
    assert len(client_tokens) == 1
    assert tenant_keys[0]["token_hash"] != tenant_keys[0]["token_prefix"]


def test_phase5_payment_webhook_rejects_invalid_signature(workforce_saas_baseline_db, monkeypatch):
    monkeypatch.setenv("PAYMENT_WEBHOOK_SECRET", "payment-secret")
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    payload = {
        "event_id": "evt-bad-signature",
        "type": presensi.PAYMENT_EVENT_PAYMENT_SUCCEEDED,
        "data": {"tenant_name": "Bad Signature Tenant"},
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")

    with flask_app.test_client() as client:
        response = client.post(
            "/api/payment/webhook",
            data=raw,
            content_type="application/json",
            headers={"X-Payment-Signature": "bad"},
        )

    assert response.status_code == 401
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        event = conn.execute(
            "SELECT signature_valid, processing_status FROM payment_webhook_events WHERE event_id = 'evt-bad-signature'"
        ).fetchone()
    finally:
        conn.close()
    assert event == (0, "rejected")


def test_phase5_payment_failed_sets_past_due_grace_and_invoice(workforce_saas_baseline_db, monkeypatch):
    monkeypatch.setenv("PAYMENT_WEBHOOK_SECRET", "payment-secret")
    tenant_id = presensi._provision_tenant("Grace Tenant", "multi_branch", slug="grace-tenant")
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO_PLUS,
        status=presensi.SUBSCRIPTION_STATUS_ACTIVE,
        addons=[presensi.ADDON_REPORTING_ADVANCED],
        source="test",
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    payload = {
        "event_id": "evt-failed-001",
        "type": presensi.PAYMENT_EVENT_PAYMENT_FAILED,
        "data": {
            "tenant_id": tenant_id,
            "package_key": presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO_PLUS,
            "addons": [presensi.ADDON_REPORTING_ADVANCED],
            "invoice_id": "INV-FAILED-001",
            "amount_due": 900000,
            "grace_until": "2099-12-31",
        },
    }
    raw, signature = _payment_signature(payload, "payment-secret")

    with flask_app.test_client() as client:
        response = client.post(
            "/api/payment/webhook",
            data=raw,
            content_type="application/json",
            headers={"X-Payment-Signature": signature},
        )

    assert response.status_code == 200
    summary = presensi._tenant_subscription_summary(tenant_id)
    assert summary["subscription"]["status"] == presensi.SUBSCRIPTION_STATUS_PAST_DUE
    assert summary["subscription"]["grace_until"] == "2099-12-31"
    assert presensi._tenant_module_enabled(tenant_id, presensi.MODULE_ADVANCED_REPORTING) is True

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        invoice = conn.execute(
            "SELECT status, amount_due FROM invoices WHERE external_invoice_id = 'INV-FAILED-001'"
        ).fetchone()
    finally:
        conn.close()
    assert invoice == (presensi.INVOICE_STATUS_PAST_DUE, 900000)


def test_phase6_tenant_api_key_management_rotation_and_revocation(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("API Tenant", "outsourcing", slug="api-tenant")
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        addons=[presensi.ADDON_API_ACCESS],
        source="test",
    )
    key_row, plaintext = presensi._generate_tenant_api_key(
        tenant_id,
        label="ERP Key",
        scopes=["attendance", "employee"],
        source="test",
    )

    lookup = presensi._tenant_api_key_lookup(plaintext)
    assert lookup["id"] == key_row["id"]
    assert presensi._tenant_api_key_has_scope(lookup, "attendance") is True
    assert presensi._tenant_api_key_has_scope(lookup, "payroll") is False

    rotated, rotated_plaintext = presensi._rotate_tenant_api_key(key_row["id"])
    assert rotated is not None
    assert rotated_plaintext.startswith("gmi_")
    assert presensi._tenant_api_key_lookup(plaintext) is None
    assert presensi._tenant_api_key_lookup(rotated_plaintext)["id"] == rotated["id"]

    revoked = presensi._revoke_tenant_api_key(rotated["id"])
    assert revoked["status"] == presensi.TENANT_API_KEY_STATUS_REVOKED
    assert presensi._tenant_api_key_lookup(rotated_plaintext) is None


def test_phase6_tenant_api_authorization_logs_usage_and_rate_limits(workforce_saas_baseline_db, monkeypatch):
    tenant_id = presensi._provision_tenant("Usage Tenant", "outsourcing", slug="usage-tenant")
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        addons=[presensi.ADDON_API_ACCESS],
        source="test",
    )
    key_row, plaintext = presensi._generate_tenant_api_key(
        tenant_id,
        label="BI Key",
        scopes=["reporting"],
        source="test",
    )

    ok, key, reason = presensi._authorize_tenant_api_request(plaintext, "reporting", "/api/platform/reports")
    assert ok is True
    assert key["id"] == key_row["id"]
    assert reason is None

    ok, _, reason = presensi._authorize_tenant_api_request(plaintext, "payroll", "/api/platform/payroll")
    assert ok is False
    assert reason == "scope_denied"

    monkeypatch.setattr(presensi, "TENANT_API_DEFAULT_DAILY_LIMIT", 2)
    ok, _, reason = presensi._authorize_tenant_api_request(plaintext, "reporting", "/api/platform/reports")
    assert ok is False
    assert reason == "rate_limited"

    state = presensi._tenant_api_rate_state(tenant_id, key_row["id"])
    assert state["key_total"] == 3
    assert state["key_blocked"] is True

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        rows = conn.execute(
            """
            SELECT status_code, scope, error_reason
            FROM tenant_api_usage_logs
            WHERE tenant_id = ?
            ORDER BY id
            """,
            (tenant_id,),
        ).fetchall()
    finally:
        conn.close()
    assert rows == [(200, "reporting", None), (403, "payroll", "scope_denied"), (429, "reporting", "rate_limited")]


def test_phase6_webhook_and_integration_registry(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Integration Tenant", "multi_branch", slug="integration-tenant")

    endpoint = presensi._register_tenant_webhook_endpoint(
        tenant_id,
        "ERP Webhook",
        "https://erp.example.test/webhooks/hris",
        ["attendance.created", "employee.updated"],
        secret="webhook-secret",
    )
    assert endpoint["status"] == presensi.WEBHOOK_ENDPOINT_STATUS_ACTIVE
    listed = presensi._list_tenant_webhook_endpoints(tenant_id)
    assert listed[0]["event_types"] == ["attendance.created", "employee.updated"]
    assert "secret_hash" not in listed[0]
    paused = presensi._set_tenant_webhook_status(endpoint["id"], presensi.WEBHOOK_ENDPOINT_STATUS_PAUSED)
    assert paused["status"] == presensi.WEBHOOK_ENDPOINT_STATUS_PAUSED
    assert presensi._list_tenant_webhook_endpoints(tenant_id) == []

    integration = presensi._upsert_tenant_integration(
        tenant_id,
        "External ERP",
        "External ERP",
        provider="custom_erp",
        config={"base_url": "https://erp.example.test"},
    )
    assert integration["integration_key"] == "external_erp"
    integrations = presensi._list_tenant_integrations(tenant_id)
    assert integrations[0]["provider"] == "custom_erp"
    assert integrations[0]["config"]["base_url"] == "https://erp.example.test"


def test_phase7_enterprise_security_foundation_covers_policy_sessions_documents_retention_and_login_monitoring(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Security Tenant", "outsourcing", slug="security-tenant")
    user = presensi.User(
        id=701,
        email="security.admin@test.local",
        role="client_admin",
        name="Security Admin",
        tier="enterprise",
        tenant_id=tenant_id,
        client_id=1,
        site_id=10,
    )

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE sites SET tenant_id = ?, client_id = 1 WHERE id = 10", (tenant_id,))
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, client_id, site_id, created_at
            ) VALUES (701, 'security.admin@test.local', 'Security Admin', 'client_admin',
                'hash', 1, 'enterprise', ?, 1, 10, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    policy = presensi._set_tenant_role_policy(
        tenant_id,
        "client_admin",
        {"sensitive_document.view": True, "audit.view": True},
    )
    assert policy["scope_type"] == "TENANT"
    assert presensi._tenant_user_has_permission(user, "sensitive_document.view") is True

    presensi._log_audit_event(
        "security_test",
        1,
        "CHECK",
        user,
        "Security audit check.",
        {"client_id": 1, "site_id": 10},
    )
    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        audit = conn.execute(
            """
            SELECT tenant_id, site_id
            FROM audit_logs
            WHERE entity_type = 'security_test'
            ORDER BY id DESC
            LIMIT 1
            """
        ).fetchone()
    finally:
        conn.close()
    assert audit["tenant_id"] == tenant_id
    assert audit["site_id"] == 10

    session_row = presensi._record_user_session(user)
    assert session_row["status"] == presensi.SECURITY_SESSION_ACTIVE
    assert presensi._list_user_sessions(701)[0]["id"] == session_row["id"]
    revoked = presensi._revoke_user_session(session_row["id"])
    assert revoked["status"] == presensi.SECURITY_SESSION_REVOKED
    assert presensi._list_user_sessions(701) == []

    document = presensi._register_sensitive_document(
        tenant_id,
        "Kontrak Rahasia",
        "contract",
        content="secret-content",
        classification=presensi.SECURITY_DOCUMENT_CONFIDENTIAL,
        employee_email="security.admin@test.local",
    )
    assert document["content_hash"]
    assert presensi._document_access_allowed(user, document) is True
    other_user = presensi.User(
        id=702,
        email="other@test.local",
        role="employee",
        tenant_id=tenant_id,
    )
    assert presensi._document_access_allowed(other_user, document) is False

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO audit_logs (
                entity_type, entity_id, action, actor_email, actor_user_id,
                tenant_id, client_id, branch_id, actor_role, summary,
                details_json, created_at
            ) VALUES ('retention_test', 1, 'OLD', 'system@test.local', NULL,
                ?, 1, 10, 'system', 'Old audit', '{}', '2020-01-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()
    retention = presensi._record_retention_evaluation(tenant_id, as_of="2026-05-28")
    assert any(item["data_type"] == "audit_logs" and item["eligible_count"] >= 1 for item in retention)

    for _ in range(5):
        presensi._record_login_attempt("security.admin@test.local", "10.1.1.1", False)
    monitoring = presensi._login_monitoring_summary(
        tenant_id,
        "security.admin@test.local",
        "10.1.1.1",
        window_minutes=60,
    )
    assert monitoring["failed_count"] >= 5
    assert monitoring["risk_level"] in {
        presensi.OPERATIONAL_RISK_HIGH,
        presensi.OPERATIONAL_RISK_CRITICAL,
    }


def test_phase9_1_login_monitoring_is_tenant_scoped(workforce_saas_baseline_db):
    tenant_a = presensi._provision_tenant("Login Tenant A", "outsourcing", slug="login-tenant-a")
    tenant_b = presensi._provision_tenant("Login Tenant B", "outsourcing", slug="login-tenant-b")

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES
                (801, 'login.a@test.local', 'Login A', 'employee', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00'),
                (802, 'login.b@test.local', 'Login B', 'employee', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_a, tenant_b),
        )
        conn.commit()
    finally:
        conn.close()

    for _ in range(2):
        presensi._record_login_attempt("login.a@test.local", "10.9.0.1", False)
    for _ in range(4):
        presensi._record_login_attempt("login.b@test.local", "10.9.0.2", False)

    summary_a = presensi._login_monitoring_summary(tenant_a, window_minutes=60)
    summary_b = presensi._login_monitoring_summary(tenant_b, window_minutes=60)

    assert summary_a["failed_count"] == 2
    assert summary_b["failed_count"] == 4


def test_phase9_1_retention_evaluation_is_tenant_scoped(workforce_saas_baseline_db):
    tenant_a = presensi._provision_tenant("Retention Tenant A", "outsourcing", slug="retention-tenant-a")
    tenant_b = presensi._provision_tenant("Retention Tenant B", "outsourcing", slug="retention-tenant-b")

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO audit_logs (
                entity_type, entity_id, action, actor_email, actor_user_id,
                tenant_id, actor_role, summary, details_json, created_at
            ) VALUES
                ('retention_test', 1, 'OLD', 'system@test.local', NULL, ?, 'system', 'Tenant A old audit', '{}', '2020-01-01 00:00:00'),
                ('retention_test', 2, 'OLD', 'system@test.local', NULL, ?, 'system', 'Tenant B old audit', '{}', '2020-01-01 00:00:00')
            """,
            (tenant_a, tenant_b),
        )
        conn.commit()
    finally:
        conn.close()

    retention_a = presensi._record_retention_evaluation(tenant_a, as_of="2026-05-28")
    retention_b = presensi._record_retention_evaluation(tenant_b, as_of="2026-05-28")
    audit_a = next(item for item in retention_a if item["data_type"] == "audit_logs")
    audit_b = next(item for item in retention_b if item["data_type"] == "audit_logs")

    assert audit_a["eligible_count"] == 1
    assert audit_b["eligible_count"] == 1


def test_phase9_1_login_monitoring_background_job_is_tenant_scoped(workforce_saas_baseline_db):
    tenant_a = presensi._provision_tenant("Job Tenant A", "outsourcing", slug="job-tenant-a")
    tenant_b = presensi._provision_tenant("Job Tenant B", "outsourcing", slug="job-tenant-b")

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES
                (811, 'job.a@test.local', 'Job A', 'employee', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00'),
                (812, 'job.b@test.local', 'Job B', 'employee', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_a, tenant_b),
        )
        conn.commit()
    finally:
        conn.close()

    for _ in range(3):
        presensi._record_login_attempt("job.a@test.local", "10.9.1.1", False)
    for _ in range(6):
        presensi._record_login_attempt("job.b@test.local", "10.9.1.2", False)

    job = presensi._enqueue_background_job(
        presensi.SCALING_JOB_LOGIN_MONITORING,
        tenant_a,
        {"window_minutes": 60},
        priority=1,
    )
    completed = presensi._run_background_job(job["id"])
    result = json.loads(completed["result_json"])

    assert completed["status"] == presensi.SCALING_JOB_COMPLETED
    assert result["tenant_id"] == tenant_a
    assert result["failed_count"] == 3

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        snapshot = conn.execute(
            """
            SELECT tenant_id, failed_count, payload_json
            FROM login_monitoring_snapshots
            WHERE tenant_id = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (tenant_a,),
        ).fetchone()
    finally:
        conn.close()
    assert snapshot["tenant_id"] == tenant_a
    assert snapshot["failed_count"] == 3
    assert json.loads(snapshot["payload_json"])["tenant_id"] == tenant_a


def test_phase10_session_route_guard_denies_employee_and_missing_module(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Guard Tenant Basic", "outsourcing", slug="guard-tenant-basic")
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_BASIC,
        source="test",
    )
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES
                (901, 'guard.basic.admin@test.local', 'Basic Admin', 'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00'),
                (902, 'guard.basic.employee@test.local', 'Basic Employee', 'employee', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id, tenant_id),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=902,
            email="guard.basic.employee@test.local",
            role="employee",
            tenant_id=tenant_id,
        )
        employee_response = client.post(
            "/api/tenant/operational/snapshot",
            json={"csrf_token": "csrf-workforce-saas-baseline"},
        )

        _session_user(
            client,
            user_id=901,
            email="guard.basic.admin@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )
        module_response = client.post(
            "/api/tenant/operational/snapshot",
            json={"csrf_token": "csrf-workforce-saas-baseline"},
        )

    assert employee_response.status_code == 403
    assert module_response.status_code == 403
    assert module_response.get_json()["reason"] == "module_access_denied"


def test_phase10_session_route_guard_denies_suspended_and_expired_trial_subscription(workforce_saas_baseline_db):
    suspended_tenant = presensi._provision_tenant("Guard Suspended Tenant", "outsourcing", slug="guard-suspended-tenant")
    trial_tenant = presensi._provision_tenant("Guard Trial Tenant", "outsourcing", slug="guard-trial-tenant")
    suspended_subscription = presensi._activate_tenant_subscription(
        suspended_tenant,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        status=presensi.SUBSCRIPTION_STATUS_ACTIVE,
        source="test",
    )
    presensi._set_tenant_subscription_status(suspended_subscription["id"], presensi.SUBSCRIPTION_STATUS_SUSPENDED)
    presensi._activate_tenant_subscription(
        trial_tenant,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        status=presensi.SUBSCRIPTION_STATUS_TRIAL,
        period_end="2000-01-01",
        source="test",
    )
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES
                (911, 'guard.suspended@test.local', 'Suspended Admin', 'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00'),
                (912, 'guard.trial@test.local', 'Trial Admin', 'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (suspended_tenant, trial_tenant),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=911,
            email="guard.suspended@test.local",
            role="hr_superadmin",
            tenant_id=suspended_tenant,
        )
        suspended_response = client.post(
            "/api/tenant/operational/snapshot",
            json={"csrf_token": "csrf-workforce-saas-baseline"},
        )

        _session_user(
            client,
            user_id=912,
            email="guard.trial@test.local",
            role="hr_superadmin",
            tenant_id=trial_tenant,
        )
        trial_response = client.post(
            "/api/tenant/operational/snapshot",
            json={"csrf_token": "csrf-workforce-saas-baseline"},
        )

    assert suspended_response.status_code == 402
    assert suspended_response.get_json()["reason"] == "subscription_inactive"
    assert trial_response.status_code == 402
    assert trial_response.get_json()["reason"] == "subscription_inactive"


def test_phase10_tenant_api_key_guard_enforces_scope_and_subscription(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("API Guard Tenant", "outsourcing", slug="api-guard-tenant")
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        addons=[presensi.ADDON_API_ACCESS],
        source="test",
    )
    key_row, plaintext = presensi._generate_tenant_api_key(
        tenant_id,
        label="Attendance Only",
        scopes=["attendance"],
        source="test",
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        ok_response = client.get(
            "/api/platform/attendance/summary",
            headers={"X-API-Key": plaintext},
        )
        denied_response = client.get(
            "/api/platform/payroll/summary",
            headers={"X-API-Key": plaintext},
        )

    assert ok_response.status_code == 200
    assert ok_response.get_json()["data"]["tenant_id"] == tenant_id
    assert denied_response.status_code == 403
    assert denied_response.get_json()["reason"] == "scope_denied"

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        rows = conn.execute(
            """
            SELECT status_code, scope, error_reason
            FROM tenant_api_usage_logs
            WHERE tenant_id = ? AND api_key_id = ?
            ORDER BY id
            """,
            (tenant_id, key_row["id"]),
        ).fetchall()
    finally:
        conn.close()
    assert rows == [(200, "attendance", None), (403, "payroll", "scope_denied")]


def test_phase10_tenant_api_key_guard_denies_inactive_subscription(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("API Suspended Tenant", "outsourcing", slug="api-suspended-tenant")
    subscription = presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        addons=[presensi.ADDON_API_ACCESS],
        source="test",
    )
    key_row, plaintext = presensi._generate_tenant_api_key(
        tenant_id,
        label="Suspended API Key",
        scopes=["attendance"],
        source="test",
    )
    presensi._set_tenant_subscription_status(subscription["id"], presensi.SUBSCRIPTION_STATUS_SUSPENDED)

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        response = client.get(
            "/api/platform/attendance/summary",
            headers={"X-API-Key": plaintext},
        )

    assert response.status_code == 402
    assert response.get_json()["reason"] == "subscription_inactive"

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        row = conn.execute(
            """
            SELECT status_code, scope, error_reason
            FROM tenant_api_usage_logs
            WHERE tenant_id = ? AND api_key_id = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (tenant_id, key_row["id"]),
        ).fetchone()
    finally:
        conn.close()
    assert row == (402, "attendance", "subscription_inactive")


def test_phase11_tenant_admin_client_and_site_api_are_tenant_scoped(workforce_saas_baseline_db):
    tenant_a = presensi._provision_tenant("Management Tenant A", "outsourcing", slug="management-tenant-a")
    tenant_b = presensi._provision_tenant("Management Tenant B", "outsourcing", slug="management-tenant-b")
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_a,))
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 2", (tenant_b,))
        conn.execute("UPDATE sites SET tenant_id = ? WHERE id = 10", (tenant_a,))
        conn.execute("UPDATE sites SET tenant_id = ? WHERE id = 20", (tenant_b,))
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (921, 'tenant.admin.a@test.local', 'Tenant Admin A',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_a,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=921,
            email="tenant.admin.a@test.local",
            role="hr_superadmin",
            tenant_id=tenant_a,
        )
        clients_response = client.get("/api/clients")
        sites_response = client.get("/api/sites")
        cross_site_response = client.get("/api/sites?client_id=2")

    assert [item["id"] for item in clients_response.get_json()["data"]] == [1]
    assert [item["id"] for item in sites_response.get_json()["data"]] == [10]
    assert cross_site_response.get_json()["data"] == []


def test_phase11_branch_admin_site_api_is_branch_scoped(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Branch Scope Tenant", "outsourcing", slug="branch-scope-tenant")
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE sites SET tenant_id = ?, client_id = 1 WHERE id IN (10, 20)", (tenant_id,))
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, client_id, site_id, created_at
            ) VALUES (922, 'branch.admin@test.local', 'Branch Admin',
                'client_admin', 'hash', 1, 'enterprise', ?, 1, 10, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=922,
            email="branch.admin@test.local",
            role="client_admin",
            client_id=1,
            site_id=10,
            tenant_id=tenant_id,
        )
        response = client.get("/api/sites")

    site_ids = [item["id"] for item in response.get_json()["data"]]
    assert site_ids == [10]
    assert 20 not in site_ids


def test_phase11_package_downgrade_blocks_enterprise_module(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Downgrade Tenant", "outsourcing", slug="downgrade-tenant")
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (923, 'downgrade.admin@test.local', 'Downgrade Admin',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        source="test",
    )
    assert presensi._tenant_module_enabled(tenant_id, presensi.MODULE_OPERATIONAL_MONITORING) is True
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_BASIC,
        source="test",
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=923,
            email="downgrade.admin@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )
        response = client.post(
            "/api/tenant/operational/snapshot",
            json={"csrf_token": "csrf-workforce-saas-baseline"},
        )

    assert presensi._tenant_module_enabled(tenant_id, presensi.MODULE_OPERATIONAL_MONITORING) is False
    assert response.status_code == 403
    assert response.get_json()["reason"] == "module_access_denied"


def test_phase11_client_admin_cannot_access_platform_owner_route(workforce_saas_baseline_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=100,
            email="alpha-admin@test.local",
            role="client_admin",
            client_id=1,
            site_id=10,
        )
        response = client.get("/api/owner/addons")

    assert response.status_code == 403


def test_phase11_api_key_cannot_request_other_tenant(workforce_saas_baseline_db):
    tenant_a = presensi._provision_tenant("API Tenant A", "outsourcing", slug="api-tenant-a")
    tenant_b = presensi._provision_tenant("API Tenant B", "outsourcing", slug="api-tenant-b")
    presensi._activate_tenant_subscription(
        tenant_a,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        addons=[presensi.ADDON_API_ACCESS],
        source="test",
    )
    _key_row, plaintext = presensi._generate_tenant_api_key(
        tenant_a,
        label="Tenant A Key",
        scopes=["attendance"],
        source="test",
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        response = client.get(
            f"/api/platform/attendance/summary?tenant_id={tenant_b}",
            headers={"X-API-Key": plaintext},
        )

    assert response.status_code == 403
    assert response.get_json()["reason"] == "tenant_scope_denied"


def test_phase12_employee_cannot_access_payroll_route(workforce_saas_baseline_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=300,
            email="worker@test.local",
            role="employee",
            client_id=1,
            site_id=10,
        )
        response = client.get("/api/payroll/list")

    assert response.status_code == 403


def test_phase12_suspended_tenant_denied_on_payroll_route(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Suspended Payroll Tenant", "outsourcing", slug="suspended-payroll-tenant")
    subscription = presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
        source="test",
    )
    presensi._set_global_addons([presensi.ADDON_PAYROLL])
    presensi._set_tenant_subscription_status(subscription["id"], presensi.SUBSCRIPTION_STATUS_SUSPENDED)
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (941, 'suspended.payroll@test.local', 'Suspended Payroll',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=941, email="suspended.payroll@test.local", role="hr_superadmin", tenant_id=tenant_id)
        response = client.get("/api/payroll/list")

    assert response.status_code == 402
    assert response.get_json()["reason"] == "subscription_inactive"


def test_phase12_package_without_payroll_module_denied(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Basic Payroll Tenant", "outsourcing", slug="basic-payroll-tenant")
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_BASIC,
        source="test",
    )
    presensi._set_global_addons([presensi.ADDON_PAYROLL])
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (942, 'basic.payroll@test.local', 'Basic Payroll',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=942, email="basic.payroll@test.local", role="hr_superadmin", tenant_id=tenant_id)
        response = client.get("/api/payroll/list")

    assert response.status_code == 403
    assert response.get_json()["reason"] == "module_access_denied"


def test_phase12_attendance_approval_requires_permission(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Approval Permission Tenant", "outsourcing", slug="approval-permission-tenant")
    presensi._activate_tenant_subscription(tenant_id, presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO, source="test")
    presensi._set_tenant_role_policy(
        tenant_id,
        "hr_superadmin",
        {"approve_requests": False, "manage_attendance": False},
    )
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (943, 'no.approval@test.local', 'No Approval',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=943, email="no.approval@test.local", role="hr_superadmin", tenant_id=tenant_id)
        response = client.post(
            "/api/attendance/approve",
            json={"id": 1, "csrf_token": "csrf-workforce-saas-baseline"},
        )

    assert response.status_code == 403
    assert response.get_json()["reason"] == "permission_denied"


def test_phase12_employee_crud_requires_manage_employees(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Employee Permission Tenant", "outsourcing", slug="employee-permission-tenant")
    presensi._activate_tenant_subscription(tenant_id, presensi.SUBSCRIPTION_PACKAGE_BASIC, source="test")
    presensi._set_tenant_role_policy(
        tenant_id,
        "hr_superadmin",
        {"manage_employees": False, "manage_employees_view": False},
    )
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (944, 'no.employee.manage@test.local', 'No Employee Manage',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=944, email="no.employee.manage@test.local", role="hr_superadmin", tenant_id=tenant_id)
        response = client.get("/api/employees")

    assert response.status_code == 403
    assert response.get_json()["reason"] == "permission_denied"


def test_phase12_package_without_guard_tour_module_denied(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("No Guard Tour Tenant", "outsourcing", slug="no-guard-tour-tenant")
    presensi._activate_tenant_subscription(tenant_id, presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE, source="test")
    presensi._set_global_addons([presensi.ADDON_PATROL])
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE sites SET tenant_id = ?, client_id = 1 WHERE id = 10", (tenant_id,))
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (945, 'no.guardtour@test.local', 'No Guard Tour',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=945, email="no.guardtour@test.local", role="hr_superadmin", tenant_id=tenant_id)
        response = client.post(
            "/api/admin/guard_tour/setup/route",
            json={"site_id": 10, "csrf_token": "csrf-workforce-saas-baseline"},
        )

    assert response.status_code == 403
    assert response.get_json()["reason"] == "module_access_denied"


def test_phase12_sensitive_route_writes_audit_log(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Audit Payroll Tenant", "outsourcing", slug="audit-payroll-tenant")
    presensi._activate_tenant_subscription(tenant_id, presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO, source="test")
    presensi._set_global_addons([presensi.ADDON_PAYROLL])
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (946, 'audit.payroll@test.local', 'Audit Payroll',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=946, email="audit.payroll@test.local", role="hr_superadmin", tenant_id=tenant_id)
        response = client.get("/api/payroll/list?period=2026-05")

    assert response.status_code == 200
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        row = conn.execute(
            "SELECT action, tenant_id, actor_user_id FROM audit_logs WHERE action = 'payroll_access' ORDER BY id DESC LIMIT 1"
        ).fetchone()
    finally:
        conn.close()
    assert row == ("payroll_access", tenant_id, 946)


def _employee_form_payload(**overrides):
    payload = {
        "csrf_token": "csrf-workforce-saas-baseline",
        "nik": "NIK-P13",
        "name": "Phase 13 Employee",
        "email": "phase13.employee@test.local",
        "no_hp": "0812999000",
        "address": "Jakarta",
        "gender": "L",
        "status_nikah": "single",
        "start_date": "2026-05-01",
        "status": "ACTIVE",
    }
    payload.update(overrides)
    return payload


def test_phase13_employee_cannot_access_legacy_employee_form(workforce_saas_baseline_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=300, email="worker@test.local", role="employee", client_id=1, site_id=10)
        response = client.post("/client/employees/create", data=_employee_form_payload())

    assert response.status_code == 403


def test_phase13_branch_admin_cannot_manage_employee_other_site_with_strict_scope(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Strict Employee Tenant", "outsourcing", slug="strict-employee-tenant")
    presensi._activate_tenant_subscription(tenant_id, presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE, source="test")
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE sites SET tenant_id = ?, client_id = 1 WHERE id IN (10, 20)", (tenant_id,))
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, client_id, site_id, created_at
            ) VALUES (951, 'strict.branch@test.local', 'Strict Branch',
                'client_admin', 'hash', 1, 'enterprise', ?, 1, 10, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.execute(
            """
            INSERT INTO employees (
                id, nik, name, email, no_hp, address, gender, status_nikah,
                is_active, site_id, client_id, branch_id, created_at
            ) VALUES (951, 'NIK951', 'Other Site', 'other.site@test.local', '0812951',
                'Jakarta', 'L', 'single', 1, 20, 1, 20, '2026-05-01 00:00:00')
            """
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=951,
            email="strict.branch@test.local",
            role="client_admin",
            tenant_id=tenant_id,
            client_id=1,
            site_id=10,
        )
        response = client.post(
            "/client/employees/951/update",
            data=_employee_form_payload(email="other.site@test.local", nik="NIK951", no_hp="0812951"),
        )

    assert response.status_code == 302
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        row = conn.execute("SELECT name FROM employees WHERE id = 951").fetchone()
    finally:
        conn.close()
    assert row[0] == "Other Site"


def test_phase13_employee_create_and_delete_write_audit_taxonomy(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Employee Audit Tenant", "outsourcing", slug="employee-audit-tenant")
    presensi._activate_tenant_subscription(tenant_id, presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE, source="test")
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE sites SET tenant_id = ? WHERE id = 10", (tenant_id,))
        conn.execute("UPDATE users SET tenant_id = ? WHERE id = 100", (tenant_id,))
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=100,
            email="alpha-admin@test.local",
            role="client_admin",
            tenant_id=tenant_id,
            client_id=1,
            site_id=10,
        )
        create_response = client.post("/client/employees/create", data=_employee_form_payload())
        delete_response = client.post(
            "/client/employees/delete",
            data={"csrf_token": "csrf-workforce-saas-baseline", "email": "phase13.employee@test.local"},
        )

    assert create_response.status_code == 302
    assert delete_response.status_code == 302
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        actions = [
            row[0]
            for row in conn.execute(
                "SELECT action FROM audit_logs WHERE action IN ('employee_create', 'employee_delete') ORDER BY id"
            ).fetchall()
        ]
    finally:
        conn.close()
    assert actions == ["employee_create", "employee_delete"]


def test_phase13_advanced_report_export_requires_module_and_writes_audit(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Report Export Tenant", "outsourcing", slug="report-export-tenant")
    presensi._activate_tenant_subscription(tenant_id, presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE, source="test")
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (952, 'report.export@test.local', 'Report Export',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=952, email="report.export@test.local", role="hr_superadmin", tenant_id=tenant_id)
        denied = client.get("/api/report/export")

    assert denied.status_code == 403
    assert denied.get_json()["reason"] == "module_access_denied"

    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        addons=[presensi.ADDON_REPORTING_ADVANCED],
        source="test",
    )
    presensi._set_global_addons([presensi.ADDON_REPORTING_ADVANCED])
    with flask_app.test_client() as client:
        _session_user(client, user_id=952, email="report.export@test.local", role="hr_superadmin", tenant_id=tenant_id)
        ok = client.get("/api/report/export?start_date=2026-05-01&end_date=2026-05-01")

    assert ok.status_code == 200
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        row = conn.execute("SELECT action FROM audit_logs WHERE action = 'report_export' ORDER BY id DESC LIMIT 1").fetchone()
    finally:
        conn.close()
    assert row == ("report_export",)


def test_phase13_ai_export_requires_module(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("AI Export Tenant", "outsourcing", slug="ai-export-tenant")
    presensi._activate_tenant_subscription(tenant_id, presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE, source="test")
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (953, 'ai.export@test.local', 'AI Export',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=953, email="ai.export@test.local", role="hr_superadmin", tenant_id=tenant_id)
        response = client.get("/api/admin/ai-analysis/export")

    assert response.status_code == 403
    assert response.get_json()["reason"] == "module_access_denied"


def test_phase13_subscription_and_api_key_disabled_routes_write_audit(workforce_saas_baseline_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=200, email="global-admin@test.local", role="hr_superadmin")
        sub_response = client.post("/dashboard/admin/settings/subscription/update", data={"csrf_token": "csrf-workforce-saas-baseline"})
        key_response = client.post("/dashboard/admin/settings/subscription/1/api-access/token", data={"csrf_token": "csrf-workforce-saas-baseline"})

    assert sub_response.status_code == 302
    assert key_response.status_code == 302
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        actions = {
            row[0]
            for row in conn.execute(
                "SELECT action FROM audit_logs WHERE action IN ('subscription_change', 'api_key_create')"
            ).fetchall()
        }
    finally:
        conn.close()
    assert actions == {"subscription_change", "api_key_create"}


def test_phase8_operational_workforce_snapshot_rolls_up_attendance_patrol_and_intelligence(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Operations Tenant", "outsourcing", slug="operations-tenant")
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        addons=[presensi.ADDON_PATROL, presensi.ADDON_AI, presensi.ADDON_REPORTING_ADVANCED],
        source="test",
    )
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE sites SET tenant_id = ?, client_id = 1 WHERE id = 10", (tenant_id,))
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, client_id, site_id, created_at
            ) VALUES (401, 'guard.ops@test.local', 'Guard Ops', 'employee',
                'hash', 1, 'enterprise', ?, 1, 10, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.execute(
            """
            INSERT INTO assignments (
                id, employee_user_id, client_id, site_id, branch_id,
                tenant_id, start_date, status, created_at
            ) VALUES (4001, 401, 1, 10, 10, ?, '2026-05-01', 'ACTIVE', '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.execute(
            """
            INSERT INTO attendance (
                employee_id, client_id, branch_id, employee_name, employee_email,
                date, time, action, method, assignment_id, site_id, late_flag, created_at
            ) VALUES (401, 1, 10, 'Guard Ops', 'guard.ops@test.local',
                '2026-05-28', '08:30', 'checkin', 'qr', 4001, 10, 1, '2026-05-28 08:30:00')
            """
        )
        conn.execute(
            """
            INSERT INTO patrol_routes (
                id, client_id, site_id, name, scan_mode, is_active, created_at
            ) VALUES (810, 1, 10, 'Night Patrol', 'qr', 1, '2026-05-28 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO patrol_checkpoints (
                id, route_id, site_id, sequence_no, name, qr_code, is_active, created_at
            ) VALUES
                (811, 810, 10, 1, 'Gate', 'QR-GATE', 1, '2026-05-28 00:00:00'),
                (812, 810, 10, 2, 'Warehouse', 'QR-WH', 1, '2026-05-28 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO patrol_tours (
                id, route_id, assignment_id, employee_user_id, employee_email,
                site_id, client_id, date, started_at, ended_at, status,
                total_checkpoints, completed_checkpoints, created_at
            ) VALUES (820, 810, 4001, 401, 'guard.ops@test.local',
                10, 1, '2026-05-28', '2026-05-28 20:00:00',
                '2026-05-28 20:30:00', 'completed', 2, 1, '2026-05-28 20:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO patrol_scans (
                tour_id, route_id, employee_email, checkpoint_id, checkpoint_sequence,
                expected_sequence, method, timestamp, validation_status, created_at
            ) VALUES (820, 810, 'guard.ops@test.local', 811, 1, 1,
                'qr', '2026-05-28 20:05:00', ?, '2026-05-28 20:05:00')
            """,
            (presensi.PATROL_SCAN_VALID,),
        )
        conn.execute(
            """
            INSERT INTO patrol_operational_events (
                client_id, site_id, assignment_id, employee_user_id, employee_email,
                employee_name, category, event_type, severity, is_emergency,
                status, note, created_at
            ) VALUES (1, 10, 4001, 401, 'guard.ops@test.local',
                'Guard Ops', 'incident', 'emergency', 'critical', 1,
                'open', 'Gate incident', '2026-05-28 21:00:00')
            """
        )
        conn.commit()
    finally:
        conn.close()

    for _ in range(3):
        presensi._record_login_attempt("guard.ops@test.local", "10.0.0.8", False)

    snapshot = presensi._refresh_operational_workforce_snapshot(
        tenant_id,
        "2026-05-28",
        "2026-05-28",
    )

    assert snapshot["metrics"]["active_clients"] == 1
    assert snapshot["metrics"]["active_sites"] == 1
    assert snapshot["metrics"]["active_assignments"] >= 1
    assert snapshot["metrics"]["late_count"] == 1
    assert snapshot["metrics"]["critical_patrol_events"] == 1
    assert snapshot["metrics"]["security_failed_logins"] == 3
    assert snapshot["patrol_analytics"]["total_tours"] == 1
    assert snapshot["patrol_analytics"]["missed_checkpoints"] == 1
    assert snapshot["patrol_analytics"]["completion_rate"] == 50
    assert any(
        "login monitoring" in recommendation.lower()
        for recommendation in snapshot["workforce_intelligence"]["recommendations"]
    )
    assert snapshot["workforce_intelligence"]["risk_level"] in {
        presensi.OPERATIONAL_RISK_MEDIUM,
        presensi.OPERATIONAL_RISK_HIGH,
        presensi.OPERATIONAL_RISK_CRITICAL,
    }
    assert snapshot["operational_snapshot_id"]
    assert snapshot["patrol_snapshot_id"]
    assert snapshot["intelligence_snapshot_id"]

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        rows = conn.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM operational_metric_snapshots WHERE tenant_id = ?),
                (SELECT COUNT(*) FROM patrol_analytics_snapshots WHERE tenant_id = ?),
                (SELECT COUNT(*) FROM workforce_intelligence_snapshots WHERE tenant_id = ?)
            """,
            (tenant_id, tenant_id, tenant_id),
        ).fetchone()
    finally:
        conn.close()
    assert rows == (1, 1, 1)


def test_phase9_enterprise_scaling_foundation_runs_jobs_health_readiness_and_backup(workforce_saas_baseline_db, tmp_path):
    tenant_id = presensi._provision_tenant("Scaling Tenant", "outsourcing", slug="scaling-tenant")
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE sites SET tenant_id = ?, client_id = 1 WHERE id = 10", (tenant_id,))
        conn.commit()
    finally:
        conn.close()

    jobs = presensi._schedule_tenant_scaling_jobs(tenant_id, for_date="2026-05-28")
    health_job = presensi._enqueue_background_job(presensi.SCALING_JOB_HEALTH_SNAPSHOT, priority=5)
    assert {job["job_type"] for job in jobs} == {
        presensi.SCALING_JOB_OPERATIONAL_SNAPSHOT,
        presensi.SCALING_JOB_SECURITY_RETENTION,
        presensi.SCALING_JOB_LOGIN_MONITORING,
    }
    assert health_job["status"] == presensi.SCALING_JOB_PENDING

    completed = presensi._run_due_background_jobs(limit=10, now="2099-01-01 00:00:00")
    assert len(completed) == 4
    assert {job["status"] for job in completed} == {presensi.SCALING_JOB_COMPLETED}

    readiness = presensi._record_scaling_readiness_check()
    assert readiness["blocker_count"] == 0
    assert readiness["status"] in {
        presensi.SCALING_READINESS_READY,
        presensi.SCALING_READINESS_WARNING,
    }

    backup = presensi._create_disaster_recovery_backup(str(tmp_path / "backups"))
    assert backup["status"] == "completed"
    assert Path(backup["backup_path"]).exists()
    assert backup["backup_size_bytes"] > 0

    health = presensi._record_platform_health_snapshot()
    assert health["tenant_count"] >= 1
    assert health["database_driver"] == "sqlite"
    assert health["last_backup_at"] is not None

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        rows = conn.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM platform_background_jobs WHERE status = ?),
                (SELECT COUNT(*) FROM platform_health_snapshots),
                (SELECT COUNT(*) FROM platform_scaling_readiness_checks),
                (SELECT COUNT(*) FROM disaster_recovery_runs WHERE status = 'completed')
            """,
            (presensi.SCALING_JOB_COMPLETED,),
        ).fetchone()
    finally:
        conn.close()
    assert rows == (4, 2, 1, 1)


def test_phase2_3_backfills_default_tenant_branch_project_and_assignments(workforce_saas_baseline_db):
    presensi._init_db()

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        clients = conn.execute("SELECT id, tenant_id FROM clients ORDER BY id").fetchall()
        assert {row["id"] for row in clients} == {1, 2}
        assert all(row["tenant_id"] for row in clients)

        branches = conn.execute("SELECT id, tenant_id, client_id, code FROM branches ORDER BY client_id").fetchall()
        assert [row["client_id"] for row in branches] == [1, 2]
        assert [row["code"] for row in branches] == ["CLIENT-1-DEFAULT", "CLIENT-2-DEFAULT"]

        projects = conn.execute("SELECT id, tenant_id, client_id, branch_id FROM projects ORDER BY client_id").fetchall()
        assert [row["client_id"] for row in projects] == [1, 2]
        assert all(row["branch_id"] for row in projects)

        sites = conn.execute("SELECT id, tenant_id, branch_id, project_id FROM sites ORDER BY id").fetchall()
        assert [row["id"] for row in sites] == [10, 20]
        assert all(row["tenant_id"] and row["branch_id"] and row["project_id"] for row in sites)

        assignments = conn.execute("SELECT id, tenant_id, branch_id, project_id FROM assignments ORDER BY id").fetchall()
        assert [row["id"] for row in assignments] == [1000, 1001]
        assert all(row["tenant_id"] and row["branch_id"] and row["project_id"] for row in assignments)
    finally:
        conn.close()


def test_tenant_scope_resolution_helpers_preserve_client_site_boundaries(workforce_saas_baseline_db):
    presensi._init_db()

    alpha_user = presensi.User(
        id=100,
        email="alpha-admin@test.local",
        role="client_admin",
        name="Alpha Admin",
        tier="enterprise",
        client_id=1,
        site_id=10,
    )

    assert presensi._resolve_tenant_id_for_client(1)
    assert presensi._resolve_tenant_id_for_site(10) == presensi._resolve_tenant_id_for_client(1)
    assert presensi._resolve_tenant_id_for_user(alpha_user) == presensi._resolve_tenant_id_for_client(1)
    assert presensi._tenant_scope_allows_client(alpha_user, 1) is True
    assert presensi._tenant_scope_allows_client(alpha_user, 2) is False
    assert presensi._tenant_scope_allows_site(alpha_user, 10) is True
    assert presensi._tenant_scope_allows_site(alpha_user, 20) is False


def test_tenant_onboarding_helper_creates_multi_branch_hierarchy(workforce_saas_baseline_db):
    result = presensi._onboard_tenant_organization(
        tenant_name="Tenant Baru",
        organization_type="multi_branch",
        owner_user_id=200,
        client_id=1,
        default_site_name="Tenant Baru HQ",
    )

    assert result["tenant_id"]
    assert result["organization_type"] == presensi.TENANT_ORG_MULTI_BRANCH
    assert result["branch_id"]
    assert result["project_id"]
    assert result["site_id"]

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        owner = conn.execute("SELECT tenant_id FROM users WHERE id = 200").fetchone()
        assert owner["tenant_id"] == result["tenant_id"]

        site = conn.execute(
            "SELECT tenant_id, client_id, branch_id, project_id FROM sites WHERE id = ?",
            (result["site_id"],),
        ).fetchone()
        assert site["tenant_id"] == result["tenant_id"]
        assert site["client_id"] == 1
        assert site["branch_id"] == result["branch_id"]
        assert site["project_id"] == result["project_id"]
    finally:
        conn.close()
