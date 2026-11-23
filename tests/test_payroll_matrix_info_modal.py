import pytest
import re
from pathlib import Path


def test_payroll_matrix_info_modal_template():
    template_path = Path("templates/dashboard/_payroll_matrix.html")
    assert template_path.exists(), "Template _payroll_matrix.html must exist"
    content = template_path.read_text(encoding="utf-8")

    # 1. Verify button "!" exists with correct ID and accessibility attributes
    assert 'id="btnGmiMatrixInfo"' in content
    assert 'class="btn secondary sm gmi-matrix-info-btn"' in content
    assert 'aria-controls="gmiMatrixInfoModal"' in content
    assert 'aria-haspopup="dialog"' in content
    assert '!' in content

    # 2. Verify button position is immediately after column management button
    col_manage_idx = content.find('id="btnManageGmiCols"')
    info_btn_idx = content.find('id="btnGmiMatrixInfo"')
    assert col_manage_idx != -1, "btnManageGmiCols must exist"
    assert info_btn_idx != -1, "btnGmiMatrixInfo must exist"
    assert info_btn_idx > col_manage_idx, "btnGmiMatrixInfo must be placed after btnManageGmiCols"

    # Make sure no other form controls are placed between them
    snippet_between = content[col_manage_idx:info_btn_idx]
    assert 'name=' not in snippet_between, "No form input fields should separate column management and info button"

    # 3. Verify modal markup exists
    assert 'id="gmiMatrixInfoModal"' in content
    assert 'class="modal gmi-matrix-info-modal"' in content
    assert 'id="gmiMatrixInfoTitle"' in content
    assert 'id="btnCloseGmiMatrixInfo"' in content
    assert 'id="btnCloseGmiMatrixInfoFooter"' in content

    # 4. Verify explanation for BLOCKED, READY, WARNING
    assert 'BLOCKED' in content
    assert 'READY' in content
    assert 'WARNING' in content
    assert 'Terblokir' in content
    assert 'Siap' in content
    assert 'Peringatan' in content

    # 5. Verify the 8 parameters are described
    for param in ['Salary', 'Assignment', 'Attendance', 'OT', 'BPJS', 'Tax', 'Bank', 'Payroll']:
        assert param in content, f"Parameter {param} must be mentioned in explanation modal"


def test_payroll_matrix_info_modal_script():
    js_path = Path("static/js/payroll_matrix.js")
    assert js_path.exists(), "static/js/payroll_matrix.js must exist"
    js_content = js_path.read_text(encoding="utf-8")

    # Verify modal initialization in JS
    assert 'initMatrixInfoModal' in js_content
    assert 'btnGmiMatrixInfo' in js_content
    assert 'gmiMatrixInfoModal' in js_content
    assert 'btnCloseGmiMatrixInfo' in js_content
    assert 'btnCloseGmiMatrixInfoFooter' in js_content
    assert 'Escape' in js_content


def test_payroll_matrix_info_modal_styles():
    css_path = Path("static/css/payroll_workspace.css")
    assert css_path.exists(), "static/css/payroll_workspace.css must exist"
    css_content = css_path.read_text(encoding="utf-8")

    assert '.gmi-matrix-info-modal' in css_content
    assert '.gmi-matrix-info-btn' in css_content
    assert '38px 38px' in css_content
