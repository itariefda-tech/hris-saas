import os
import sys
import re
import pytest

sys.path.insert(0, os.path.abspath('.'))

import app as p

def test_list_payroll_by_period_masterdata_enrichment():
    """Verify that _list_payroll_by_period enriches payroll records with Masterdata columns."""
    conn = p._db_connect()
    try:
        cur = conn.cursor()
        periods = [r[0] for r in cur.execute("SELECT DISTINCT period FROM payroll ORDER BY period DESC").fetchall()]
        if not periods:
            pytest.skip("No payroll records in test db")
        period = periods[0]
        rows = p._list_payroll_by_period(period)
        assert len(rows) > 0
        r0 = rows[0]
        # Verify required Masterdata fields
        assert "ump_umk_2026" in r0
        assert r0["ump_umk_2026"] == 4800000.0
        assert "employee_npwp" in r0
        assert "employee_ptkp" in r0
        assert "employee_ter_category" in r0
        assert "employee_job_title" in r0
        assert "employee_bank_account" in r0
    finally:
        conn.close()

def test_template_admin_payroll_has_clean_masterdata_headers_and_col_manager():
    """Verify templates/dashboard/admin_payroll.html has clean headers without letter/number codes, and column manager."""
    tmpl_path = os.path.join("templates", "dashboard", "admin_payroll.html")
    with open(tmpl_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Verify UMP / UMK 2026 header without (Pajangan) or sub-code
    assert "UMP / UMK 2026" in content
    assert "I (Pajangan)" not in content
    # Verify groups are clean without (Masterdata ...)
    assert "(Masterdata" not in content
    assert "Identitas &amp; Pajak" in content
    assert "Gaji Pokok &amp; Kehadiran" in content
    assert "Tunjangan / Allowances" in content
    assert "Gross Salary" in content
    assert "Overtime / Lembur" in content
    assert "Gross after OT" in content
    assert "Potongan / Deduction" in content
    assert "Salary Net" in content
    # Verify separate employee detail columns
    assert 'class="col-nip">NIP<' in content
    assert 'class="col-jabatan">Jabatan<' in content
    assert 'class="col-rekening">No Rekening<' in content
    # Verify Column Manager Button and Panel
    assert 'id="btnToggleColManager"' in content
    assert 'id="payrollColManagerPanel"' in content
    # Verify total 54 columns colspan
    assert 'colspan="54"' in content

def test_js_payroll_workspace_masterdata_rendering_and_export():
    """Verify static/js/payroll_workspace.js renders all Masterdata columns and handles CSV export."""
    js_path = os.path.join("static", "js", "payroll_workspace.js")
    with open(js_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Colspan 54
    assert 'colspan="54"' in content
    # Check Masterdata variable extractions
    assert "const umpUmk2026 = Number(record.ump_umk_2026 || 4800000);" in content
    assert "const fixOt = Number(allowanceItems.fix_ot || 0);" in content
    assert "const jkkJkm = Number(bpjsCompany.jkk || 0) + Number(bpjsCompany.jkm || 0);" in content
    assert "const otRate = Number(overtime.rate || 0);" in content
    assert "const wagely = Number(customDeductions.wagely || customDeductions.kasbon_wagely || 0);" in content
    assert "td-col-ump" in content
    # Column manager function
    assert "initPayrollColumnManager" in content
    # CSV export headers
    assert "'NIP'" in content
    assert "'Jabatan'" in content
    assert "'No Rekening'" in content
    assert "'UMP / UMK 2026'" in content
    assert "'Total Allowances'" in content
    assert "'Gross After OT'" in content
    assert "'Total Deductions'" in content

def test_css_payroll_workspace_masterdata_and_col_manager_styles():
    """Verify static/css/payroll_workspace.css contains styling for condensed detail button & column manager."""
    css_path = os.path.join("static", "css", "payroll_workspace.css")
    with open(css_path, "r", encoding="utf-8") as f:
        content = f.read()

    assert "th-group-tax" in content
    assert "th-group-allowance" in content
    assert "th-group-deduction" in content
    assert "th-group-net" in content
    assert "th-col-ump" in content
    assert "td-col-ump" in content
    assert "position: sticky" in content
    assert "payroll-col-manager-panel" in content
    assert "hide-col-nip" in content
    assert "padding: 0 6px !important;" in content
