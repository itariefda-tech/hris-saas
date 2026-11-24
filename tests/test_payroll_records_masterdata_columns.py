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

def test_template_admin_payroll_has_masterdata_columns():
    """Verify templates/dashboard/admin_payroll.html has 2-tier Masterdata F-AW headers."""
    tmpl_path = os.path.join("templates", "dashboard", "admin_payroll.html")
    with open(tmpl_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Verify UMP / UMK 2026 header
    assert "UMP / UMK 2026" in content
    assert "I (Pajangan)" in content
    # Verify groups
    assert "Identitas &amp; Pajak (Masterdata F–I)" in content
    assert "Gaji Pokok &amp; Kehadiran (Masterdata J–N)" in content
    assert "Tunjangan / Allowances (Masterdata O–AC)" in content
    assert "Gross Salary" in content
    assert "Overtime / Lembur (Masterdata AE–AG)" in content
    assert "Gross after OT" in content
    assert "Potongan / DEDUCTION (Masterdata AI–AV)" in content
    assert "Salary Net" in content
    # Verify subheaders
    assert "NPWP" in content
    assert "Base Salary" in content
    assert "FIX OT" in content
    assert "JKK JKM" in content
    assert "Corp Rate" in content
    assert "Total Potongan" in content
    assert 'colspan="51"' in content

def test_js_payroll_workspace_masterdata_rendering_and_export():
    """Verify static/js/payroll_workspace.js renders all Masterdata columns and handles CSV export."""
    js_path = os.path.join("static", "js", "payroll_workspace.js")
    with open(js_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Colspan 51
    assert 'colspan="51"' in content
    # Check Masterdata variable extractions
    assert "const umpUmk2026 = Number(record.ump_umk_2026 || 4800000);" in content
    assert "const fixOt = Number(allowanceItems.fix_ot || 0);" in content
    assert "const jkkJkm = Number(bpjsCompany.jkk || 0) + Number(bpjsCompany.jkm || 0);" in content
    assert "const otRate = Number(overtime.rate || 0);" in content
    assert "const wagely = Number(customDeductions.wagely || customDeductions.kasbon_wagely || 0);" in content
    assert "td-col-ump" in content
    # CSV export headers
    assert "'UMP / UMK 2026'" in content
    assert "'Total Allowances'" in content
    assert "'Gross After OT'" in content
    assert "'Total Deductions'" in content

def test_css_payroll_workspace_masterdata_styles():
    """Verify static/css/payroll_workspace.css contains styling for multi-tier header & sticky freezes."""
    css_path = os.path.join("static", "css", "payroll_workspace.css")
    with open(css_path, "r", encoding="utf-8") as f:
        content = f.read()

    assert "th-group-tax" in content
    assert "th-group-allowance" in content
    assert "th-group-deduction" in content
    assert "th-group-net" in content
    assert "th-formula-badge" in content
    assert "th-col-ump" in content
    assert "td-col-ump" in content
    assert "position: sticky" in content
