import re
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_ROOT = PROJECT_ROOT / "templates"


def _literal_visible_copy(source: str) -> str:
    source = re.sub(r"{#.*?#}", " ", source, flags=re.DOTALL)
    source = re.sub(
        r"<(?:script|style)\b.*?</(?:script|style)>",
        " ",
        source,
        flags=re.DOTALL | re.IGNORECASE,
    )
    source = re.sub(r"{[%{].*?[}%]}", " ", source, flags=re.DOTALL)
    return re.sub(r"<[^>]+>", " ", source)


def test_templates_do_not_expose_tenant_as_literal_visible_copy():
    violations = []
    for template_path in sorted(TEMPLATE_ROOT.rglob("*.html")):
        visible_copy = _literal_visible_copy(template_path.read_text(encoding="utf-8"))
        if re.search(r"\btenants?\b", visible_copy, flags=re.IGNORECASE):
            violations.append(str(template_path.relative_to(PROJECT_ROOT)))

    assert violations == []


def test_primary_business_account_surfaces_use_preferred_label_and_keep_internal_routes():
    expected_labels = {
        "templates/index.html": "Daftar Akun Bisnis",
        "templates/tenant_register.html": "Pendaftaran Akun Bisnis",
        "templates/dashboard/platform_console.html": "Akun Bisnis Terblokir",
        "templates/dashboard/platform_tenants.html": "Daftar Akun Bisnis",
        "templates/dashboard/platform_tenant_requests.html": "Permintaan Akun Bisnis",
        "templates/dashboard/tenant_console.html": "Konsol Akun Bisnis",
        "templates/dashboard/platform_setup.html": "seluruh akun bisnis",
    }
    for relative_path, expected_label in expected_labels.items():
        source = (PROJECT_ROOT / relative_path).read_text(encoding="utf-8")
        assert expected_label in source

    platform_source = (TEMPLATE_ROOT / "dashboard" / "platform_console.html").read_text(encoding="utf-8")
    assert "url_for('platform_tenants')" in platform_source
    assert "payload.tenant_count" in platform_source


def test_login_business_account_registration_uses_the_uat_triple_click_gate():
    login_template = (TEMPLATE_ROOT / "index.html").read_text(encoding="utf-8")
    public_script = (PROJECT_ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")

    assert 'data-go="3"' in login_template
    assert "data-uat-registration-gate" in login_template
    assert 'data-uat-click-window-ms="700"' in login_template
    assert 'document.querySelector("[data-uat-registration-gate]")' in public_script
    assert "uatRegistrationClickCount >= 3" in public_script
    assert "now - uatRegistrationLastClickAt > clickWindowMs" in public_script


def test_browser_copy_uses_business_account_while_internal_api_contract_stays_tenant():
    public_script = (PROJECT_ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
    owner_script = (PROJECT_ROOT / "static" / "js" / "owner_console.js").read_text(encoding="utf-8")

    assert '"Mengirim permintaan akun bisnis."' in public_script
    assert '"/api/tenant/register"' in public_script
    assert "Akun Bisnis: ${tenant.name}" in owner_script
    assert "tenant_id=${encodeURIComponent(selectedTenantId)}" in owner_script
