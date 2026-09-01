from pathlib import Path

import app as presensi


def test_organization_blueprint_contract_and_legacy_aliases(tmp_path, monkeypatch):
    monkeypatch.setattr(presensi, "DB_PATH", str(tmp_path / "organization_domain.db"))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-organization-domain")
    flask_app = presensi.create_app()
    rules = {(rule.endpoint, rule.rule) for rule in flask_app.url_map.iter_rules()}

    assert {
        ("organization.company", "/admin/organization/company"),
        ("organization.clients", "/admin/organization/clients"),
        ("organization.locations", "/admin/organization/locations"),
        ("organization.structure", "/admin/organization/structure"),
    } <= rules
    assert {
        ("admin.company_profile_settings", "/dashboard/admin/settings/company-profile"),
        ("admin.clients", "/dashboard/admin/clients"),
        ("admin.sites", "/dashboard/admin/sites"),
        ("admin.organization_structure_page", "/dashboard/admin/organization-structure"),
    } <= rules


def test_organization_permission_aliases_match_existing_contracts():
    assert presensi._permission_for_admin_endpoint("organization.clients") == "manage_clients_view"
    assert presensi._permission_for_admin_endpoint("organization.clients_create") == "manage_clients_add"
    assert presensi._permission_for_admin_endpoint("organization.locations") == "manage_site"
    assert presensi._permission_for_admin_endpoint("organization.structure") == "manage_employees_view"
    assert presensi._permission_for_admin_endpoint("organization.structure_units_create") == "manage_employees_actions"


def test_organization_templates_use_canonical_namespace():
    root = Path(presensi.__file__).resolve().parent
    template_root = root / "templates" / "organization"
    expected = {
        template_root / "_tabs.html",
        template_root / "company" / "index.html",
        template_root / "clients" / "index.html",
        template_root / "clients" / "profile.html",
        template_root / "locations" / "index.html",
        template_root / "structure" / "index.html",
    }
    assert all(path.is_file() for path in expected)

    source = "\n".join(path.read_text(encoding="utf-8") for path in expected)
    assert "url_for('organization.company')" in source
    assert "url_for('organization.clients'" in source
    assert "url_for('organization.locations'" in source
    assert "url_for('admin.clients')" not in source
    assert "url_for('admin.sites')" not in source


def test_company_profile_light_kpis_use_the_shared_gold_cream_palette():
    root = Path(presensi.__file__).resolve().parent
    source = (root / "templates" / "organization" / "company" / "index.html").read_text(encoding="utf-8")

    assert 'html[data-theme="light"] .company-profile-kpi-grid .kpi-card' in source
    assert "rgba(217,161,44,.22)" in source
    assert "rgba(255,250,235,.98)" in source
