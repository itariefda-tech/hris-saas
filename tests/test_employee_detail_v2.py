"""Tests for Employee Detail V2 (Executive Dossier & Document Vault) dual-mode architecture."""
import re
import pytest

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


def test_employee_detail_executive_edit_form_parity_and_no_binder(phase13_db):
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)

        # 1. Fetch employee in V2 mode
        res_v2 = client.get('/dashboard/admin/employees/9131?mode=v2')
        assert res_v2.status_code == 200
        html_v2 = res_v2.get_data(as_text=True)

        # Assert executive edit form is present
        assert 'id="exec-employee-edit-form"' in html_v2
        assert 'class="exec-edit-form"' in html_v2

        # Assert sticky section anchor navigator is present
        assert 'class="exec-edit-nav-anchor"' in html_v2
        assert 'href="#section-edit-personal"' in html_v2
        assert 'href="#section-edit-contacts"' in html_v2
        assert 'href="#section-edit-employment"' in html_v2
        assert 'href="#section-edit-payroll"' in html_v2
        assert 'href="#section-edit-education"' in html_v2
        assert 'href="#section-edit-physical"' in html_v2

        # Assert 6 structured executive sections are present
        assert 'id="section-edit-personal"' in html_v2
        assert 'id="section-edit-contacts"' in html_v2
        assert 'id="section-edit-employment"' in html_v2
        assert 'id="section-edit-payroll"' in html_v2
        assert 'id="section-edit-education"' in html_v2
        assert 'id="section-edit-physical"' in html_v2

        # Assert field parity with backend _parse_employee_form
        assert 'name="employee_number"' in html_v2
        assert 'name="name"' in html_v2
        assert 'name="email"' in html_v2
        assert 'name="phone"' in html_v2
        assert 'name="department_name"' in html_v2
        assert 'name="position_name"' in html_v2
        assert 'name="job_level_name"' in html_v2
        assert 'name="bank_name"' in html_v2
        assert 'name="account_number"' in html_v2
        assert 'name="tax_number"' in html_v2
        assert 'name="bpjs_health_number"' in html_v2
        assert 'name="bpjs_pension_number"' in html_v2
        assert 'name="education_degree"' in html_v2
        assert 'name="shirt_size"' in html_v2
        assert 'name="shoe_size"' in html_v2

        # Assert integrated NIP dialog is present
        assert 'data-employee-nip-dialog' in html_v2
        assert 'data-employee-nip-open' in html_v2
        assert 'data-employee-nip-generator-form' in html_v2

        # Assert sticky footer action buttons
        assert 'class="exec-edit-actions-footer"' in html_v2
        assert 'data-exec-cancel-edit' in html_v2
        assert 'data-exec-submit-edit' in html_v2

        # Assert NO legacy tab binder inside V2 edit pane
        assert 'employee-create-parent-tabs' not in html_v2
        assert 'employee-create-binder' not in html_v2

        # 2. Assert classic mode STILL retains the legacy binder tabs
        res_classic = client.get('/dashboard/admin/employees/9131?mode=classic')
        assert res_classic.status_code == 200
        html_classic = res_classic.get_data(as_text=True)
        assert 'employee-create-parent-tabs' in html_classic
        assert 'employee-create-binder' in html_classic


def test_employee_update_submission_persists_data(phase13_db):
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)

        # Perform POST update matching the schema
        post_data = {
            'csrf_token': 'csrf-p13',
            'name': 'Budi Santoso Executive',
            'employee_number': 'EMP-13',
            'phone': '0813131313',
            'email': 'employee13@test.local',
            'address': 'Jl Sudirman No. 45, Jakarta',
            'gender': 'male',
            'marital_status': 'married',
            'department_name': 'Operations',
            'position_name': 'Site Coordinator',
            'bank_name': 'Bank Mandiri',
            'account_number': '1400012345678',
            'account_holder_name': 'Budi Santoso Executive',
            'shirt_size': 'XL',
            'shoe_size': '43',
            'is_active': '1',
        }
        res_post = client.post(
            '/dashboard/admin/employees/9131/update',
            data=post_data,
            follow_redirects=True
        )
        assert res_post.status_code == 200
        html_after = res_post.get_data(as_text=True)

        # Verify flash success message and updated data reflected in V2 dossier
        assert 'Data pegawai berhasil diperbarui' in html_after
        assert 'Budi Santoso Executive' in html_after
        assert 'Bank Mandiri' in html_after
        assert '1400012345678' in html_after
