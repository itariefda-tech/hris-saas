import sys
from pathlib import Path

from jinja2 import Environment, FileSystemLoader


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def test_pkwt_template_uses_dashboard_body_block():
    source = (ROOT / "templates/dashboard/admin_pkwt.html").read_text(encoding="utf-8")
    assert "{% block body %}" in source
    assert "{% block content %}" not in source


def test_pkwt_template_renders_workspace_and_api_loader():
    environment = Environment(loader=FileSystemLoader(str(ROOT / "templates")))
    environment.globals["url_for"] = lambda endpoint, **values: f"/{endpoint}"
    environment.globals["get_flashed_messages"] = lambda **kwargs: []
    template = environment.get_template("dashboard/admin_pkwt.html")
    html = template.render(
        user=type("User", (), {"email": "hr@example.test", "role": "hr_superadmin", "selfie_path": None, "must_change_password": False})(),
        employees=[], assignments=[], permissions={"pkwt_view": True, "pkwt_generate_document": True}, menu_visibility={},
        csrf_token="test", enabled_theme_options=[], current_theme="light",
    )
    assert "data-pkwt-root" in html
    assert "Buat draft PKWT" in html
    assert 'class="pkwt-form pkwt-create-form"' in html
    assert ".pkwt-create-form{grid-template-columns:repeat(3,minmax(0,1fr));gap:9px}" in html
    assert 'data-pkwt-tab="list"' in html
    assert 'data-pkwt-tab="create"' in html
    assert 'class="hr-settings-shell"' in html
    assert 'class="card hr-binder"' in html
    assert 'class="hr-binder-panel pkwt-shell"' in html
    assert 'data-pkwt-can-generate="1"' in html
    assert 'data-pkwt-col="action">Aksi</th>' in html
    assert 'data-pkwt-col="history">Riwayat PKWT' in html
    assert 'name="wage_amount" type="number"' in html
    assert "headers['X-CSRF-Token']=csrfToken" in html
    assert "meta[name=\"csrf-token\"]" in html
    assert 'aria-label="Assignment Workspace Tabs"' in html
    assert 'class="tab-btn hr-binder-tab active"' in html
    assert 'data-pkwt-panel="list"' in html and 'data-pkwt-panel="list" hidden' not in html
    assert 'class="pkwt-filter-row"' in html
    assert "min-width:300px" in html
    assert "overflow-x:auto" in html
    assert "font-size:14px" in html
    assert "background:var(--card-light)" in html
    assert "Preview import XLSX" not in html
    assert "data-pkwt-import" not in html
    assert "/api/employment-contracts" in html


def test_pkwt_form_labels_use_the_standard_label_size():
    source = (ROOT / "templates/dashboard/_pkwt_assignment_workspace.html").read_text(encoding="utf-8")

    assert ".pkwt-field label{font-size:12px;color:var(--muted);font-weight:700}" in source


def test_pkwt_create_api_sends_csrf_header_in_both_views():
    for relative_path in (
        "templates/dashboard/admin_pkwt.html",
        "templates/dashboard/_pkwt_assignment_workspace.html",
    ):
        source = (ROOT / relative_path).read_text(encoding="utf-8")
        assert "headers['X-CSRF-Token']=csrfToken" in source
        assert "meta[name=\"csrf-token\"]" in source


def test_pkwt_submit_keeps_form_reference_after_async_request():
    for relative_path in (
        "templates/dashboard/admin_pkwt.html",
        "templates/dashboard/_pkwt_assignment_workspace.html",
    ):
        source = (ROOT / relative_path).read_text(encoding="utf-8")
        assert "const form=event.currentTarget" in source
        assert "new FormData(form)" in source
        assert "form.reset()" in source
        assert "event.currentTarget.reset()" not in source


def test_pkwt_create_panel_uses_assignment_spacing_without_an_empty_status_gap():
    source = (ROOT / "templates/dashboard/_pkwt_assignment_workspace.html").read_text(encoding="utf-8")

    assert ".pkwt-shell{display:grid;gap:18px}" in source
    assert ".pkwt-shell>.pkwt-note:empty{display:none}" in source
    assert ".pkwt-card{border:1px solid color-mix(in srgb,var(--accent) 15%,var(--border));border-radius:16px;padding:20px 22px" in source


def test_pkwt_list_uses_standard_two_label_columns():
    source = (ROOT / "templates/dashboard/admin_pkwt.html").read_text(encoding="utf-8")
    export_js = (ROOT / "static/js/pkwt_pdf_export.js").read_text(encoding="utf-8")

    assert 'class="table pkwt-table"' in source
    assert source.count('class="pkwt-head-sub"') == 8
    assert "NIK<span" in source and ">Nama</span>" in source
    assert "Site / Branch / Project<span" in source and ">Jabatan</span>" in source
    assert "Awal<span" in source and ">Akhir</span>" in source
    assert "PKWT Ke-<span" in source and ">Nomor</span>" in source
    assert "Status<span" in source and ">Sisa</span>" in source
    assert "Keputusan<span" in source and ">Client</span>" in source
    assert "Dokumen<span" in source and ">Status</span>" in source
    assert 'data-pkwt-col="action">Aksi</th>' in source
    assert 'data-pkwt-col="history">Riwayat PKWT' in source
    assert 'value="history" checked disabled' in source
    assert 'i.employee_pkwt_history?.contract_count' in source
    assert 'i.employee_pkwt_history?.duration_days' in source
    assert 'data-export-pdf=' in source and 'aria-label="Ekspor PDF PKWT' in source
    assert "filename='js/pkwt_pdf_export.js'" in source
    assert 'colspan="9"' in source
    assert "X-CSRF-Token" in export_js
    assert "document.pdf" in export_js


def test_pkwt_detail_exposes_edit_delete_draft_and_end_active_actions():
    for relative_path in (
        "templates/dashboard/admin_pkwt.html",
        "templates/dashboard/_pkwt_assignment_workspace.html",
    ):
        source = (ROOT / relative_path).read_text(encoding="utf-8")
        assert "data-pkwt-edit-dialog" in source
        assert "data-action=\"activate\"" in source
        assert "data-action=\"delete\"" in source
        assert "data-action=\"terminate\"" in source
        assert "method:'PATCH'" in source
        assert "method:'DELETE'" in source
        assert "PKWT dihapus permanen" in source
