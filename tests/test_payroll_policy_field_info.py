from pathlib import Path
import re


def test_payroll_design_has_info_buttons_on_all_eight_policy_fields():
    root = Path(__file__).resolve().parents[1]
    template = (root / "templates/dashboard/_payroll_design.html").read_text(encoding="utf-8")

    expected_fields = [
        ("calculation_scheme", "payrollProjectCalculationScheme"),
        ("schedule_days", "pdPolicySchedule"),
        ("daily_treatment", "pdPolicyDaily"),
        ("pay_date", "pdPolicyPayDate"),
        ("corp_rate", "pdPolicyCorp"),
        ("external_overtime", "pdPolicyExternalOt"),
        ("rounding", "pdPolicyRounding"),
        ("absence_method", "pdPolicyAbsence"),
    ]

    for key, input_id in expected_fields:
        # Check input/select exists
        assert f'id="{input_id}"' in template, f"Missing input id={input_id}"
        # Check info button with data-pd-field-info exists
        pattern = rf'data-pd-field-info="{key}"'
        assert pattern in template, f"Missing info button for {key}"
        # Check button has class pd-field-info-btn and content '!'
        button_pattern = rf'<button[^>]*class="[^"]*pd-field-info-btn[^"]*"[^>]*data-pd-field-info="{key}"[^>]*>!</button>'
        assert re.search(button_pattern, template), f"Button '!' with pd-field-info-btn not found for {key}"


def test_payroll_design_has_info_modal_structure():
    root = Path(__file__).resolve().parents[1]
    template = (root / "templates/dashboard/_payroll_design.html").read_text(encoding="utf-8")

    assert 'id="pdFieldInfoModal"' in template
    assert 'class="modal pd-field-info-modal"' in template
    assert 'id="pdFieldInfoTitle"' in template
    assert 'id="pdFieldInfoSubtitle"' in template
    # Badges removed from modal to prevent collision
    assert 'id="pdFieldInfoBadge"' not in template
    assert 'id="pdFieldInfoBody"' in template
    assert 'id="btnClosePdFieldInfoModal"' in template
    assert 'id="btnClosePdFieldInfoModalFooter"' in template
    assert 'payroll_policy_field_info.js' in template
    assert "20261118-field-info-v3-nobadge" in template


def test_payroll_policy_field_info_js_has_all_detailed_explanations():
    root = Path(__file__).resolve().parents[1]
    js_content = (root / "static/js/payroll_policy_field_info.js").read_text(encoding="utf-8")

    required_keys = [
        "calculation_scheme",
        "schedule_days",
        "daily_treatment",
        "pay_date",
        "corp_rate",
        "external_overtime",
        "rounding",
        "absence_method",
    ]

    for key in required_keys:
        assert f"{key}: {{" in js_content or f'"{key}": {{' in js_content, f"Key {key} not found in JS dictionary"

    # Specific checks requested by user
    assert "PRORATED_ATTENDANCE" in js_content
    assert "FULL_MONTHLY_DEDUCTION" in js_content
    assert "Prorated berdasarkan kehadiran" in js_content
    assert "Gaji bulanan penuh dikurangi potongan" in js_content
    assert "Hari Terjadwal adalah value yang digunakan untuk menghitung" in js_content or "value yang digunakan untuk menghitung" in js_content
    assert "Corp Rate" in js_content
    assert "Daily Rate" in js_content

    # Badges & tags must NOT be present in options or cards to prevent collision
    assert "badgeClass" not in js_content
    assert "tagClass" not in js_content
    assert "opt.tag" not in js_content
    assert "opt.badge" not in js_content


def test_payroll_workspace_css_has_field_info_styles():
    root = Path(__file__).resolve().parents[1]
    css_content = (root / "static/css/payroll_workspace.css").read_text(encoding="utf-8")

    assert ".pd-form-label-row" in css_content
    assert ".pd-field-info-btn" in css_content
    assert ".pd-field-info-modal" in css_content
    assert ".pd-field-info-modal.show" in css_content
