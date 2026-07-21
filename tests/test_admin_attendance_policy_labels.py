from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as presensi


def test_create_attendance_policy_labels_do_not_end_with_colon():
    root = Path(__file__).resolve().parents[1]
    source = (root / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")
    form = source.split('data-policy-form>', 1)[1].split('</form>', 1)[0]
    labels = re.findall(r'<label[^>]*>(.*?)</label>', form, flags=re.DOTALL)
    assert labels
    assert all(not re.sub(r'<[^>]+>', '', label).strip().endswith(':') for label in labels)


def test_attendance_policy_grace_is_hidden_but_shift_grace_remains():
    root = Path(__file__).resolve().parents[1]
    source = (root / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")
    assert "policy-grace" not in source
    assert "Toleransi Telat" not in source
    assert 'id="shift-create-grace"' in source
    assert 'id="shift-grace-{{ sh.id }}"' in source


def test_empty_policy_duration_falls_back_to_shift_setup():
    contract = presensi._work_plan_contract({
        "ready": True,
        "source": "roster",
        "start_time": "08:00",
        "end_time": "17:00",
        "minimum_work_minutes": 480,
        "shift": {"id": 1, "minimum_work_minutes": 480},
        "attendance_policy": {"policy_id": 2, "work_duration_minutes": None},
    })
    assert contract["minimum_work_minutes"] == 480


def test_filled_policy_duration_still_overrides_shift_setup():
    contract = presensi._work_plan_contract({
        "ready": True,
        "source": "roster",
        "start_time": "08:00",
        "end_time": "17:00",
        "minimum_work_minutes": 480,
        "shift": {"id": 1, "minimum_work_minutes": 480},
        "attendance_policy": {"policy_id": 2, "work_duration_minutes": 420},
    })
    assert contract["minimum_work_minutes"] == 420


def test_employee_policy_scope_has_dependent_client_site_employee_fields():
    root = Path(__file__).resolve().parents[1]
    source = (root / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")

    assert '{"value": "EMPLOYEE", "label": "Employee"}' in source
    assert 'id="policy-employee" name="employee_id" disabled' in source
    assert 'data-client-id="{{ s.client_id or \'\' }}"' in source
    assert 'data-site-id="{{ employee.site_id or \'\' }}"' in source
    assert 'filterOptions(siteSelect, "clientId", clientId)' in source
    assert 'siteSelect.disabled = !clientId' in source
    assert 'filterOptions(employeeSelect, "siteId", siteId)' in source
    assert 'employeeSelect.disabled = !siteId' in source


def test_policy_ui_only_exposes_dashboard_feature_controls():
    root = Path(__file__).resolve().parents[1]
    admin_source = (root / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")
    client_source = (root / "templates/dashboard/client.html").read_text(encoding="utf-8")

    assert 'name="work_duration_minutes"' not in admin_source
    assert 'name="work_duration_minutes"' not in client_source
    assert "Policies mengontrol fitur dan akses pada Employee Dashboard" in admin_source
    assert "Tambahkan policy untuk mengatur fitur Employee Dashboard" in admin_source
