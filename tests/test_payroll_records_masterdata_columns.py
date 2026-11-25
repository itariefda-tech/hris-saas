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
    # Verify separated Overtime columns (Jam vs Duty)
    assert "Jam Lembur" in content
    assert "Hari / Duty Lembur" in content
    assert 'colspan="7"' in content
    assert 'colspan="15"' in content
    # Verify Wagely and Gajiku columns exist without orphan mark **
    assert '<th class="text-right col-potongan-detail">Wagely</th>' in content
    assert '<th class="text-right col-potongan-detail">Gajiku</th>' in content
    assert '<th class="text-right col-tunjangan-detail">FIX OT</th>' in content
    # Verify Detail Modal inputs and summary elements
    assert 'id="editMedicalClaim"' in content
    assert 'id="editLoanOffice"' in content
    assert 'id="editLoanWagely"' in content
    assert 'id="editLoanGajiku"' in content
    assert 'id="editLoanDeduction"' in content
    assert 'id="editFixOt"' not in content  # FIX OT moved to Setup Payroll, not in detail modal form
    assert 'id="calcFixOt"' in content
    assert 'id="calcMedicalClaim"' in content
    assert 'id="calcLoanOffice"' in content
    assert 'id="calcWagely"' in content
    assert 'id="calcGajiku"' in content
    # Verify Overtime 4 variables KPI cards in Detail Modal
    assert 'id="detailOvertimeHours"' in content
    assert 'id="detailOvertimeDuty"' in content
    assert 'id="detailOvertimeHoursHoliday"' in content
    assert 'id="detailOvertimeDutyHoliday"' in content
    # Verify clean concise labels in Detail Modal
    assert "Medical (Rp)" in content
    assert "Potongan Koperasi (Rp)" in content
    assert "Potongan Pinjaman (Rp)" in content
    assert "Potongan Wagely (Rp)" in content
    assert "Potongan Gajiku (Rp)" in content
    assert "medicalClaimStatusBadge" not in content
    # Verify BPJS-TK labels (no Jamsostek)
    assert "BPJS-TK Prsh" in content
    assert "BPJS-TK Karyawan" in content
    assert "Jamsostek" not in content
    # Verify Column Manager Button and Panel
    assert 'id="btnToggleColManager"' in content
    assert 'id="payrollColManagerPanel"' in content
    # Verify default unchecked columns in template markup
    assert '<input type="checkbox" data-col-target="col-rekening"><span class="col-toggle-label">No Rekening</span>' in content
    assert '<input type="checkbox" data-col-target="col-site"><span class="col-toggle-label">Site / Penempatan</span>' in content
    assert '<input type="checkbox" data-col-target="col-periode"><span class="col-toggle-label">Periode Absensi</span>' in content
    assert '<input type="checkbox" data-col-target="col-skema"><span class="col-toggle-label">Skema &amp; Sumber</span>' in content
    assert 'hide-col-rekening hide-col-site hide-col-periode hide-col-skema' in content
    # Verify total 59 columns colspan
    assert 'colspan="59"' in content

def test_js_payroll_workspace_masterdata_rendering_and_export():
    """Verify static/js/payroll_workspace.js renders all Masterdata columns and handles CSV export."""
    js_path = os.path.join("static", "js", "payroll_workspace.js")
    with open(js_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Colspan 59
    assert 'colspan="59"' in content
    # Check Masterdata variable extractions
    assert "const umpUmk2026 = Number(record.ump_umk_2026 || 4800000);" in content
    assert "const fixOt = Number(allowanceItems.fix_ot ?? record.fix_ot ?? 0);" in content
    assert "const medicalClaim = Number(allowanceItems.medical_claim ?? record.medical_claim ?? 0);" in content
    assert "const jkkJkm = Number(bpjsCompany.jkk || 0) + Number(bpjsCompany.jkm || 0);" in content
    assert "const otRate = Number(record.overtime_rate ?? overtime.rate ?? 0);" in content
    assert "const otDutyDays = Number(record.overtime_duty_days ?? record.overtime_duty_count ?? overtime.duty_days ?? (record.overtime_days || 0));" in content
    assert "const wagely = Number(customDeductions.wagely || record.wagely || 0);" in content
    assert "const gajiku = Number(customDeductions.gajiku || record.gajiku || 0);" in content
    assert "bpjsTkCompany" in content
    assert "bpjsTkEmployee" in content
    assert "td-col-ump" in content
    # Column manager function and defaults
    assert "initPayrollColumnManager" in content
    assert "DEFAULT_HIDDEN_COLS" in content
    # CSV export headers
    assert "'NIP'" in content
    assert "'Jabatan'" in content
    assert "'No Rekening'" in content
    assert "'UMP / UMK 2026'" in content
    assert "'FIX OT'" in content
    assert "'Total Allowances'" in content
    assert "'Jam Lembur'" in content
    assert "'Hari/Duty Lembur'" in content
    assert "'Total Lembur'" in content
    assert "'Kasbon Wagely'" in content
    assert "'Kasbon Gajiku'" in content
    assert "'BPJS-TK Company Total'" in content
    assert "'BPJS-TK Employee Total'" in content
    assert "'Gross After OT'" in content
    assert "'Total Deductions'" in content
    # Verify 3-digit decimal formatting for salary net
    assert "payrollNetMoney" in content
    assert "minimumFractionDigits: 3, maximumFractionDigits: 3" in content
    assert "${payrollNetMoney(salaryNet)}" in content
    assert "payrollNetMoney(record.total_gaji)" in content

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
    assert "col-toggle-label" in content
    assert "flex-direction: row !important;" in content
    assert "hide-col-nip" in content
    assert "width: 78px;" in content
    assert "payroll-row-action" in content
    assert "min-width: 130px;" in content
    assert "payroll-detail-kpi--indigo" in content
    assert "payroll-detail-kpi--orange" in content

def test_payroll_breakdown_adjustments_fix_ot_and_medical_claim():
    """Verify update_payroll_breakdown_adjustments supports fix_ot, medical_claim, loan_office, wagely, gajiku."""
    from payroll_engine import run_payroll_engine, update_payroll_breakdown_adjustments
    employee = {"email": "emp1@example.com", "name": "Employee 1"}
    attendance = {"attendance_days": 20, "working_days": 20, "late_days": 0, "absent_days": 0, "under_minimum_work_days": 0}
    config = {
        "salary_base": 5000000,
        "potongan_telat_rate": 50000,
        "potongan_absen_rate": 100000,
        "payroll_scheme": "FULL_MONTHLY_DEDUCTION",
        "allowances": {"jabatan": 500000, "fix_ot": 200000},
        "deductions": {},
        "tunjangan": 0,
        "potongan_lain": 0,
    }
    initial = run_payroll_engine(employee, attendance, config)
    breakdown = initial["breakdown"]

    # When fix_ot is not passed (None), existing fix_ot in profile must be preserved
    updated = update_payroll_breakdown_adjustments(
        breakdown,
        potongan_lain=50000,
        tunjangan=100000,
        loan=200000,
        loan_office=150000,
        wagely=75000,
        gajiku=50000,
        fix_ot=None,
        medical_claim=300000,
    )
    assert updated is not None
    assert updated["adjustment"]["fix_ot"] == 200000.0  # Preserved from profile!
    assert updated["adjustment"]["medical_claim"] == 300000.0
    assert updated["adjustment"]["loan_office"] == 150000.0
    assert updated["adjustment"]["wagely"] == 75000.0
    assert updated["adjustment"]["gajiku"] == 50000.0
    assert updated["allowances"]["items"]["fix_ot"] == 200000.0
    assert updated["allowances"]["items"]["medical_claim"] == 300000.0
    assert updated["deductions"]["custom"]["items"]["loan_office"] == 150000.0
    assert updated["deductions"]["custom"]["items"]["wagely"] == 75000.0
    assert updated["deductions"]["custom"]["items"]["gajiku"] == 50000.0

