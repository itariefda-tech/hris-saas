"""Automated tests for Project-scoped 5-field deduction matrix and XLSX import/export."""
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook
import pytest

import app as p
from payroll_engine import loads_breakdown, update_payroll_breakdown_adjustments
from services.payroll_project_deductions import (
    build_project_deduction_template_xlsx,
    parse_project_deduction_xlsx,
)
from tests.test_payroll_batch1_safety import payroll  # noqa: F401


def _make_workbook_bytes(rows: list[list[object]], headers: list[str] | None = None) -> bytes:
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(["Template Import Potongan"])
    ws.append(["Petunjuk"])
    ws.append([])
    ws.append(
        headers
        or [
            "Employee ID",
            "NIP",
            "Nama Karyawan",
            "Jabatan",
            "Koperasi",
            "Pinjaman",
            "Wagely",
            "Gajiku",
            "Lain-lain",
        ]
    )
    for row in rows:
        ws.append(row)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_project_deductions_matrix_template_and_import_updates_profile_and_draft(payroll):
    application, actor, pid, _ = payroll
    site_id = 50300
    emp_id = 50500
    period = "2026-07"

    with application.test_client() as client:
        with client.session_transaction() as sess:
            sess["user"] = {"id": actor.id, "tenant_id": actor.tenant_id}
            sess["csrf_token"] = "test-csrf"

        # 1. Matrix list returns project employee with 5 deduction keys (no medical)
        res_list = client.get(f"/api/payroll/project-deductions?site_id={site_id}&period={period}")
        assert res_list.status_code == 200
        payload = res_list.get_json()
        assert payload["ok"] is True
        rows = payload["data"]["rows"]
        assert len(rows) == 1
        assert rows[0]["employee_id"] == emp_id
        assert set(rows[0]["deductions"].keys()) == {"loan", "loan_office", "wagely", "gajiku", "potongan_lain"}
        assert "medical" not in rows[0]["deductions"]

        # 2. Export template XLSX contains all project employees and 5 deduction columns
        res_tpl = client.get(f"/api/payroll/project-deductions/template?site_id={site_id}&period={period}")
        assert res_tpl.status_code == 200
        assert "spreadsheetml.sheet" in res_tpl.content_type
        wb = load_workbook(BytesIO(res_tpl.data), data_only=True)
        ws = wb.active
        header_row = [ws.cell(row=4, column=c).value for c in range(1, 10)]
        assert header_row == [
            "Employee ID",
            "NIP",
            "Nama Karyawan",
            "Jabatan",
            "Koperasi",
            "Pinjaman",
            "Wagely",
            "Gajiku",
            "Lain-lain",
        ]
        assert ws.cell(row=5, column=1).value == emp_id

        # 3. Import filled XLSX updates both payroll_employee_profiles and existing draft payroll
        xlsx_bytes = _make_workbook_bytes(
            [[emp_id, "EMP-50500", "Synthetic Employee", "Security", 150000, 200000, 300000, 100000, 50000]]
        )
        res_imp = client.post(
            "/api/payroll/project-deductions/import",
            data={
                "csrf_token": "test-csrf",
                "site_id": str(site_id),
                "period": period,
                "file": (BytesIO(xlsx_bytes), "potongan.xlsx"),
            },
            content_type="multipart/form-data",
        )
        assert res_imp.status_code == 200
        imp_json = res_imp.get_json()
        assert imp_json["ok"] is True
        assert imp_json["data"]["updated_profiles"] == 1
        assert imp_json["data"]["updated_drafts"] == 1
        assert imp_json["data"]["approved_skipped"] == 0

    # Verify Setup Payroll profile persistence
    conn = p._db_connect()
    try:
        prof = conn.execute(
            "SELECT default_deduction_json, potongan_lain FROM payroll_employee_profiles WHERE employee_id = ?",
            (emp_id,),
        ).fetchone()
        assert prof is not None
        prof_deds = loads_breakdown(prof["default_deduction_json"])
        assert prof_deds["loan"] == 150000.0
        assert prof_deds["loan_office"] == 200000.0
        assert prof_deds["wagely"] == 300000.0
        assert prof_deds["gajiku"] == 100000.0
        assert prof_deds["potongan_lain"] == 50000.0
        assert float(prof["potongan_lain"]) == 800000.0

        # Verify Draft Payroll record (Detail page) persistence without double counting
        pay = conn.execute(
            "SELECT potongan_lain, deduction_json, breakdown_json FROM payroll WHERE id = ?",
            (pid,),
        ).fetchone()
        assert pay is not None
        assert float(pay["potongan_lain"]) == 50000.0
        pay_deds = loads_breakdown(pay["deduction_json"])
        assert pay_deds["loan"] == 150000.0
        assert pay_deds["loan_office"] == 200000.0
        assert pay_deds["wagely"] == 300000.0
        assert pay_deds["gajiku"] == 100000.0
        assert pay_deds["period_adjustment"] == 50000.0
        bdown = loads_breakdown(pay["breakdown_json"])
        assert float(bdown["deductions"]["custom"]["total"]) == 800000.0
    finally:
        conn.close()


def test_project_deductions_import_skips_approved_and_rejects_invalid(payroll):
    application, actor, pid, _ = payroll
    site_id = 50300
    emp_id = 50500
    period = "2026-07"

    conn = p._db_connect()
    try:
        conn.execute("UPDATE payroll SET status = 'approved' WHERE id = ?", (pid,))
        conn.commit()
    finally:
        conn.close()

    with application.test_client() as client:
        with client.session_transaction() as sess:
            sess["user"] = {"id": actor.id, "tenant_id": actor.tenant_id}
            sess["csrf_token"] = "test-csrf"

        # Negative value rejected
        bad_bytes = _make_workbook_bytes([[emp_id, "", "Emp", "Sec", -100, 0, 0, 0, 0]])
        res_bad = client.post(
            "/api/payroll/project-deductions/import",
            data={"csrf_token": "test-csrf", "site_id": str(site_id), "period": period, "file": (BytesIO(bad_bytes), "bad.xlsx")},
            content_type="multipart/form-data",
        )
        assert res_bad.status_code == 400

        # Cross-project employee rejected
        cross_bytes = _make_workbook_bytes([[999999, "", "Other", "Sec", 100, 0, 0, 0, 0]])
        res_cross = client.post(
            "/api/payroll/project-deductions/import",
            data={"csrf_token": "test-csrf", "site_id": str(site_id), "period": period, "file": (BytesIO(cross_bytes), "cross.xlsx")},
            content_type="multipart/form-data",
        )
        assert res_cross.status_code == 400

        # Approved payroll record is skipped while profile still updates
        ok_bytes = _make_workbook_bytes([[emp_id, "", "Emp", "Sec", 10000, 20000, 0, 0, 5000]])
        res_ok = client.post(
            "/api/payroll/project-deductions/import",
            data={"csrf_token": "test-csrf", "site_id": str(site_id), "period": period, "file": (BytesIO(ok_bytes), "ok.xlsx")},
            content_type="multipart/form-data",
        )
        assert res_ok.status_code == 200
        data = res_ok.get_json()["data"]
        assert data["updated_profiles"] == 1
        assert data["updated_drafts"] == 0
        assert data["approved_skipped"] == 1


def test_update_payroll_breakdown_adjustments_does_not_double_count_potongan_lain():
    breakdown = {
        "calculation_inputs": {
            "employee": {"id": 1, "name": "A", "email": "a@example.com"},
            "attendance_summary": {"working_days": 22, "present_days": 22, "late_days": 0, "absent_days": 0},
            "config": {
                "salary_base": 5000000,
                "deductions": {"loan": 100000, "potongan_lain": 50000},
            },
        }
    }
    updated = update_payroll_breakdown_adjustments(
        breakdown,
        potongan_lain=50000,
        tunjangan=0,
        loan=100000,
        loan_office=0,
        wagely=0,
        gajiku=0,
    )
    assert float(updated["deductions"]["custom"]["total"]) == 150000.0


def test_update_payroll_breakdown_adjustments_potongan_thr_and_less_salary():
    breakdown = {
        "calculation_inputs": {
            "employee": {"id": 1, "name": "A", "email": "a@example.com"},
            "attendance_summary": {"working_days": 22, "present_days": 22, "late_days": 0, "absent_days": 0},
            "config": {
                "salary_base": 5000000,
                "payroll_scheme": "FULL_MONTHLY_DEDUCTION",
                "allowances": {},
                "deductions": {},
            },
        }
    }
    updated = update_payroll_breakdown_adjustments(
        breakdown,
        potongan_lain=0,
        tunjangan=0,
        potongan_thr=250000,
        less_salary=500000,
    )
    assert float(updated["allowances"]["items"]["less_salary"]) == 500000.0
    assert float(updated["deductions"]["custom"]["items"]["potongan_thr"]) == 250000.0
    assert float(updated["net"]) == 5250000.0


def test_project_deduction_ui_wiring_present():
    root = Path(__file__).resolve().parent.parent
    profile_html = (root / "templates/dashboard/_payroll_existing_profile.html").read_text(encoding="utf-8")
    design_html = (root / "templates/dashboard/_payroll_design.html").read_text(encoding="utf-8")
    admin_html = (root / "templates/dashboard/admin_payroll.html").read_text(encoding="utf-8")
    import_js = (root / "static/js/payroll_project_deduction_import.js").read_text(encoding="utf-8")
    assert 'data-project-component="DEDUCTION_IMPORT"' in profile_html
    assert 'id="btnOpenProjectDeductionImportModal"' in profile_html
    assert 'id="projectDeductionImportModal"' in profile_html
    assert 'Import Potongan Bulk Project (XLSX)' in profile_html
    assert 'Import Potongan Massal Project' not in profile_html
    assert '>Status</th>' not in profile_html
    assert 'colspan="8"' in profile_html
    assert 'data-payroll-deduction="loan"' in profile_html
    assert 'data-payroll-deduction="loan_office"' in profile_html
    assert 'data-payroll-deduction="wagely"' in profile_html
    assert 'data-payroll-deduction="gajiku"' in profile_html
    assert 'data-payroll-deduction="potongan_lain"' in profile_html
    assert "payroll_project_deduction_import.js" in design_html
    assert "classList.add('show')" in import_js
    assert "classList.remove('show')" in import_js
    assert "classList.add('open')" not in import_js
    assert 'colspan="8"' in import_js
    assert 'statusBadge' not in import_js
    assert 'id="editPotonganThr"' in admin_html
    assert 'id="editLessSalary"' in admin_html
    assert 'id="calcPotonganThr"' in admin_html
    assert 'id="calcLessSalary"' in admin_html
    assert 'class="payroll-adjustment-grid"' in admin_html
