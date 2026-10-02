"""Tests for Employee Detail V2 (Executive Dossier & Document Vault) dual-mode architecture."""
import pytest
from html.parser import HTMLParser

import app as presensi
from test_employee_core7_phase13 import phase13_db, _login


def test_employee_detail_dual_mode_and_split_concerns(phase13_db):
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)

        # 1. Default load should render V2 Modern Executive Dossier
        res_default = client.get('/dashboard/admin/employees/9131')
        assert res_default.status_code == 200
        html_default = res_default.get_data(as_text=True)

        assert 'data-exec-detail-container' in html_default
        assert 'Biodata &amp; Profil Eksekutif' in html_default
        assert 'Berkas &amp; Arsip Dokumen' in html_default
        assert 'Formulir Edit Lengkap' in html_default
        assert 'Identitas Pribadi &amp; Kependudukan' in html_default
        assert 'Kontak Pribadi &amp; Darurat' in html_default
        assert 'Finansial, BPJS &amp; Perpajakan' in html_default
        assert 'Kepegawaian &amp; Penempatan Operasional' in html_default

        # Mode switcher button in V2 mode should offer link to classic mode
        assert 'mode=classic' in html_default
        assert 'Mode Tab' in html_default

        # 2. Explicit mode=classic should render the classic Tab Binder
        res_classic = client.get('/dashboard/admin/employees/9131?mode=classic')
        assert res_classic.status_code == 200
        html_classic = res_classic.get_data(as_text=True)

        assert 'employee-create-binder' in html_classic
        assert 'employee-create-parent-tabs' in html_classic
        # Mode switcher in classic mode should offer link to v2 mode
        assert 'mode=v2' in html_classic
        assert 'Mode Modern' in html_classic

        # 3. Explicit mode=v2
        res_v2 = client.get('/dashboard/admin/employees/9131?mode=v2')
        assert res_v2.status_code == 200
        html_v2 = res_v2.get_data(as_text=True)
        assert 'data-exec-detail-container' in html_v2

        # 4. Deep linking to documents pane
        res_docs = client.get('/dashboard/admin/employees/9131?section=documents')
        assert res_docs.status_code == 200
        html_docs = res_docs.get_data(as_text=True)
        assert 'data-initial-pane="documents"' in html_docs

        # 5. Deep linking to edit pane
        res_edit = client.get('/dashboard/admin/employees/9131?view=edit')
        assert res_edit.status_code == 200
        html_edit = res_edit.get_data(as_text=True)
        assert 'data-initial-pane="edit"' in html_edit
