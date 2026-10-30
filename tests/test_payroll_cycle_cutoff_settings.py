import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as presensi


def test_payroll_cycle_cutoff_persists_in_tenant_payroll_policy(tmp_path, monkeypatch):
    database = tmp_path / "payroll-cutoff.db"
    conn = sqlite3.connect(database)
    conn.execute("CREATE TABLE tenant_settings(id INTEGER PRIMARY KEY, tenant_id INTEGER UNIQUE, payroll_policy_json TEXT, created_at TEXT, updated_at TEXT)")
    conn.execute("INSERT INTO tenant_settings(tenant_id,payroll_policy_json) VALUES(7,'{}')")
    conn.commit(); conn.close()
    monkeypatch.setattr(presensi, "DB_PATH", str(database))
    monkeypatch.setattr(presensi, "_ensure_workforce_saas_core", lambda _conn: None)

    saved = presensi._save_payroll_cycle_cutoff_config(7, {
        "payroll_schedule": "MID_MONTH", "cutoff_day": "15", "cutoff_time": "23:59",
        "review_days": "2", "effective_from": "2026-08-01",
    })
    assert saved["payroll_schedule"] == "MID_MONTH"
    assert saved["cutoff_day"] == 15
    assert presensi._payroll_cycle_cutoff_config(7) == saved

    conn = sqlite3.connect(database)
    payload = json.loads(conn.execute("SELECT payroll_policy_json FROM tenant_settings WHERE tenant_id=7").fetchone()[0])
    conn.close()
    assert payload["pay_cycle_cutoff"]["close_behavior"] == "REVIEW"


def test_attendance_policy_ui_no_longer_contains_payroll_schedule_or_cutoff():
    source = (Path(__file__).resolve().parents[1] / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")
    assert "policy-cutoff" not in source
    assert "policy-payroll-schedule" not in source
    assert 'name="cutoff_time"' not in source
    assert 'name="payroll_schedule"' not in source
    assert 'name="payroll_scheme"' not in source
    assert "Attendance Policies" not in source


def test_payroll_scheme_is_owned_by_project_policy():
    root = Path(__file__).resolve().parents[1]
    payroll_ui = (root / "templates/dashboard/admin_payroll.html").read_text(encoding="utf-8")
    payroll_design_ui = (root / "templates/dashboard/_payroll_design.html").read_text(encoding="utf-8")
    payroll_existing_ui = (root / "templates/dashboard/_payroll_existing_profile.html").read_text(encoding="utf-8")
    combined_ui = payroll_design_ui + payroll_existing_ui
    policy_ui = (root / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")

    assert 'id="payrollProfileScheme"' not in combined_ui
    assert 'id="payrollProjectCalculationScheme"' in combined_ui
    assert 'id="payrollProjectCalculationScheme"' not in payroll_existing_ui
    assert 'name="payroll_calculation_scheme"' in payroll_design_ui
    assert 'form="pdProjectPolicyForm"' in payroll_design_ui
    assert 'id="payrollProjectCalculationSchemeSave"' not in payroll_design_ui
    assert 'id="payrollProjectCalculationSchemeStatus"' not in payroll_design_ui
    assert 'value="PRORATED_ATTENDANCE"' in combined_ui
    assert 'value="FULL_MONTHLY_DEDUCTION"' in combined_ui
    assert 'id="payrollProjectCalculationSchemeRow"' in payroll_design_ui
    policy_fields = payroll_design_ui.split('pd-policy-fields-shelf', 1)[1].split('id="pdPolicyDraftFields"', 1)[0]
    assert 'id="payrollProjectCalculationSchemeRow"' in policy_fields
    assert "Ikuti konfigurasi sebelumnya" not in combined_ui
    assert 'name="payroll_scheme"' not in policy_ui
    project_policy_ui = (root / "templates/dashboard/projects/workspace.html").read_text(encoding="utf-8")
    assert 'name="payroll_calculation_scheme"' not in project_policy_ui


def test_payroll_project_rate_position_options_are_loaded_from_selected_project():
    root = Path(__file__).resolve().parents[1]
    source = (root / "templates/dashboard/_payroll_design.html").read_text(encoding="utf-8")
    assert 'data-project-position-options-endpoint="{{ url_for(\'payroll_project_position_options\') }}"' in source
    assert 'for position in payroll_matrix_positions' not in source


def test_payroll_ui_places_schedule_and_cutoff_together():
    source = (Path(__file__).resolve().parents[1] / "templates/dashboard/admin_payroll.html").read_text(encoding="utf-8")
    card = source.split('payroll-cycle-cutoff-card', 1)[1].split('</form>', 1)[0]
    assert "Skema Gaji &amp; Cutoff" in card
    assert 'name="payroll_schedule"' in card
    assert 'name="cutoff_day"' in card
    assert 'name="cutoff_time"' in card
    assert "Review FINAL" in card


def test_cutoff_status_moves_from_open_to_review():
    cycle = presensi._payroll_period_info("2026-08", "MID_MONTH")
    config = {"cutoff_day": 15, "cutoff_time": "23:59", "review_days": 2}
    opened = presensi._payroll_cycle_with_cutoff(cycle, config, now=datetime(2026, 8, 15, 23, 58))
    review = presensi._payroll_cycle_with_cutoff(cycle, config, now=datetime(2026, 8, 16, 0, 0))
    assert opened["cutoff_status"] == "OPEN"
    assert review["cutoff_status"] == "REVIEW"
    assert review["cutoff_at"] == "2026-08-15 23:59:00"
