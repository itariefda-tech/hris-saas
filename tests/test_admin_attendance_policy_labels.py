from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as presensi


def test_create_attendance_policy_labels_do_not_end_with_colon():
    root = Path(__file__).resolve().parents[1]
    source = (root / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")
    assert "data-policy-form" not in source
    cap_source = (root / "templates/dashboard/admin_employee_capabilities.html").read_text(encoding="utf-8")
    labels = re.findall(r'<label[^>]*>(.*?)</label>', cap_source, flags=re.DOTALL)
    assert labels
    assert all(not re.sub(r'<[^>]+>', '', label).strip().endswith(':') for label in labels)


def test_attendance_policy_grace_is_hidden_but_shift_grace_remains():
    root = Path(__file__).resolve().parents[1]
    source = (root / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")
    assert "policy-grace" not in source
    assert "Toleransi Telat" not in source
    assert 'id="shift-create-grace"' in source
    assert 'id="shift-grace-{{ sh.id }}"' in source
    client_source = (root / "templates/dashboard/client.html").read_text(encoding="utf-8")
    assert 'name="grace_minutes"' not in client_source
    assert 'name="late_threshold_minutes"' not in client_source


def test_policy_grace_and_late_threshold_cannot_override_shift():
    contract = presensi._work_plan_contract({
        "ready": True,
        "source": "roster",
        "start_time": "08:00",
        "end_time": "17:00",
        "grace_minutes": 10,
        "shift": {"id": 1, "grace_minutes": 10},
        "attendance_policy": {
            "policy_id": 2,
            "grace_minutes": 45,
            "late_threshold_minutes": 60,
        },
    })

    assert contract["grace_minutes"] == 10
    assert contract["late_threshold_minutes"] == 0
    assert contract["allowed_late_minutes"] == 10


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
    assert 'id="policy-employee"' not in source
    assert 'data-policy-form' not in source

    cap_source = (root / "templates/dashboard/admin_employee_capabilities.html").read_text(encoding="utf-8")
    assert '<option value="EMPLOYEE">Employee</option>' in cap_source
    assert 'id="capability-employee-id"' in cap_source
    assert 'data-site-id="{{ employee.site_id or \'\' }}"' in cap_source


def test_leave_policy_scope_reuses_policy_dependency_behavior():
    root = Path(__file__).resolve().parents[1]
    source = (root / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")
    assert 'leave-policy-scope' not in source
    assert 'const isLeavePolicy =' not in source
    assert 'id="leave-policy-section"' not in source


def test_break_time_scope_uses_policy_dependency_behavior():
    root = Path(__file__).resolve().parents[1]
    source = (root / "templates/dashboard/_break_management_panel.html").read_text(encoding="utf-8")

    assert "clientSelect.disabled = false;" in source
    assert "siteSelect.disabled = false;" in source
    assert "employeeSelect.disabled = scope !== 'EMPLOYEE' || !siteId;" in source
    assert "option.disabled = !matches;" in source
    assert "option.style.display = matches ? '' : 'none';" in source


def test_policy_ui_only_exposes_dashboard_feature_controls():
    root = Path(__file__).resolve().parents[1]
    admin_source = (root / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")
    client_source = (root / "templates/dashboard/client.html").read_text(encoding="utf-8")

    assert 'name="work_duration_minutes"' not in admin_source
    assert 'name="work_duration_minutes"' not in client_source
    assert "Policies mengontrol fitur dan akses pada Employee Dashboard" not in admin_source
    assert "Tambahkan policy untuk mengatur fitur Employee Dashboard" not in admin_source
    assert "Shift setup, break management, dan holiday calendar" in admin_source


def test_policy_information_uses_help_modal_and_opposed_form_actions():
    root = Path(__file__).resolve().parents[1]
    source = (root / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")

    assert 'id="policyInfoModal"' not in source
    assert 'data-policy-form' not in source


def test_policy_expiry_is_opt_in_and_empty_value_returns_to_off():
    root = Path(__file__).resolve().parents[1]
    source = (root / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")

    assert 'name="expiry_enabled"' not in source
    assert 'data-policy-expiry-value' not in source
    assert 'id="policy-from"' not in source
    assert 'id="policy-to"' not in source

    cap_source = (root / "templates/dashboard/admin_employee_capabilities.html").read_text(encoding="utf-8")
    assert 'id="capability-effective-from"' in cap_source
    assert 'id="capability-effective-to"' in cap_source
    assert 'Berlaku sampai <span class="optional-label">opsional</span>' in cap_source


def test_policy_status_warns_within_thirty_days_of_expiry():
    status = presensi._policy_effective_status(
        {"effective_from": "2026-01-01", "effective_to": "2026-07-31"},
        today="2026-07-24",
    )

    assert status["effective_status"] == "expiring"
    assert status["effective_status_label"] == "Akan berakhir"
    assert "7 hari" in status["effective_status_help"]


def test_policy_binary_answers_use_accessible_toggle_controls():
    root = Path(__file__).resolve().parents[1]
    source = (root / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")
    binary_names = (
        "allow_gps",
        "require_selfie",
        "allow_qr",
        "auto_checkout",
        "guard_tour_enabled",
        "patrol_ops_enabled",
    )

    for name in binary_names:
        assert f'name="{name}"' not in source

    catalog_keys = {c[0] for c in presensi.EMPLOYEE_CAPABILITY_CATALOG}
    capability_keys = (
        "attendance.gps",
        "attendance.selfie",
        "attendance.qr",
        "attendance.auto_checkout",
        "patrol.guard_tour",
        "patrol.ops",
    )
    for key in capability_keys:
        assert key in catalog_keys

    cap_source = (root / "templates/dashboard/admin_employee_capabilities.html").read_text(encoding="utf-8")
    assert 'data-capability-toggle' in cap_source
    assert 'class="capability-switch"' in cap_source


def test_create_policy_form_uses_three_column_desktop_grid():
    root = Path(__file__).resolve().parents[1]
    source = (root / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")

    assert 'policy-form-grid' not in source
    assert 'id="attendance-policy"' not in source


def test_leave_policy_forms_match_break_time_auto_fit_field_grid():
    root = Path(__file__).resolve().parents[1]
    source = (root / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")

    assert 'leave-policy-form-grid' not in source
    assert 'id="leave-policy-section"' not in source


def test_leave_policy_save_buttons_align_left():
    root = Path(__file__).resolve().parents[1]
    source = (root / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")

    assert 'leave-policy-form-grid' not in source


def test_work_mode_is_information_dialog_outside_binder_tabs():
    from jinja2 import Environment
    root = Path(__file__).resolve().parents[1]
    source = (root / 'templates/dashboard/admin_policies.html').read_text()
    Environment().parse(source)
    assert 'hr-binder-tab__label">Work Mode</span>' not in source
    assert 'aria-label="Informasi Work Mode"' in source
    assert source.count('<dialog id="work-mode-info"') == 1
    assert 'modal.showModal()' in source
    assert 'settings_work_mode_policy_update' not in source
    assert 'Simpan Work Mode' not in source
