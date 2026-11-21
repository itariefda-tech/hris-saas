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
    assert "20261121-field-info-v7-nounresolved" in template


def test_payroll_design_has_info_button_on_scope_employee():
    root = Path(__file__).resolve().parents[1]
    template = (root / "templates/dashboard/_payroll_design.html").read_text(encoding="utf-8")
    assert 'data-pd-field-info="scope_employee"' in template
    assert 'data-pd-field-info="scope_config"' in template


def test_pph21_setup_has_info_buttons_and_no_clutter_hints():
    root = Path(__file__).resolve().parents[1]
    template = (root / "templates/dashboard/_payroll_pph21_setup.html").read_text(encoding="utf-8")

    expected_pph21_fields = [
        ("tax_employer_source", "pdTaxEmployerSource"),
        ("tax_method", "pdPolicyTaxMethod"),
        ("tax_period", "pdPolicyTaxPeriod"),
        ("tax_facility", "pdTaxFacility"),
        ("tax_class", "pdTaxClass"),
        ("tax_ptkp", "pdTaxPtkp"),
        ("tax_identity", "pdTaxIdentity"),
        ("tax_subject", "pdTaxSubject"),
        ("tax_reviewed", "pdTaxReviewed"),
        ("tax_supporting", "pdTaxSupporting"),
        ("tax_start", "pdTaxStart"),
        ("tax_employment_months", "pdTaxEmploymentMonths"),
        ("tax_final", "pdTaxFinal"),
        ("tax_subject_months", "pdTaxSubjectMonths"),
        ("tax_ytd_ref", "pdTaxYtdRef"),
    ]

    for key, input_id in expected_pph21_fields:
        assert f'id="{input_id}"' in template, f"Missing input id={input_id}"
        pattern = rf'data-pd-field-info="{key}"'
        assert pattern in template, f"Missing info button for {key}"

    # Verify clutter hints beneath fields shown in user screenshot are removed
    assert "Periode kerja 16–15 tidak membagi TER." not in template
    assert "Perhitungan DTP belum terpasang; pilihan ini memblokir Generate" not in template
    assert "PPh26/treaty belum terpasang; pilihan luar negeri memblokir Generate" not in template
    assert "Bulan tanpa hubungan kerja tidak menambah batas biaya jabatan" not in template


def test_bpjs_setup_has_info_buttons_and_clean_layout():
    root = Path(__file__).resolve().parents[1]
    template = (root / "templates/dashboard/_payroll_bpjs_setup.html").read_text(encoding="utf-8")

    expected_bpjs_fields = [
        ("bpjs_period", "pdPolicyBpjsPeriod"),
        ("bpjs_region", "pdBpjsRegion"),
        ("bpjs_minimum", "pdBpjsMinimum"),
        ("bpjs_minimum_ref", "pdBpjsMinimumRef"),
        ("bpjs_npp", "pdBpjsNpp"),
        ("bpjs_risk", "pdBpjsRisk"),
        ("bpjs_health_wage", "pdBpjsHealthWage"),
        ("bpjs_tk_wage", "pdBpjsTkWage"),
        ("bpjs_family", "pdBpjsFamily"),
        ("bpjs_family_consent", "pdBpjsFamilyConsent"),
        ("bpjs_inactive_reason", "pdBpjsInactiveReason"),
    ]

    for key, input_id in expected_bpjs_fields:
        assert f'id="{input_id}"' in template, f"Missing input id={input_id}"
        pattern = rf'data-pd-field-info="{key}"'
        assert pattern in template, f"Missing info button for {key}"


def test_payroll_policy_field_info_js_has_all_detailed_explanations():
    root = Path(__file__).resolve().parents[1]
    js_content = (root / "static/js/payroll_policy_field_info.js").read_text(encoding="utf-8")

    required_keys = [
        # Main policy
        "calculation_scheme",
        "schedule_days",
        "daily_treatment",
        "pay_date",
        "corp_rate",
        "external_overtime",
        "rounding",
        "absence_method",
        # Scope
        "scope_config",
        "scope_employee",
        # PPh21
        "tax_employer_source",
        "tax_method",
        "tax_period",
        "tax_facility",
        "tax_class",
        "tax_ptkp",
        "tax_identity",
        "tax_subject",
        "tax_reviewed",
        "tax_supporting",
        "tax_start",
        "tax_employment_months",
        "tax_final",
        "tax_subject_months",
        "tax_ytd_ref",
        # BPJS
        "bpjs_period",
        "bpjs_region",
        "bpjs_minimum",
        "bpjs_minimum_ref",
        "bpjs_npp",
        "bpjs_risk",
        "bpjs_health_wage",
        "bpjs_tk_wage",
        "bpjs_family",
        "bpjs_family_consent",
        "bpjs_inactive_reason",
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


def test_eight_policy_fields_no_unresolved_options_and_modal_aligned():
    root = Path(__file__).resolve().parents[1]
    template = (root / "templates/dashboard/_payroll_design.html").read_text(encoding="utf-8")
    js_content = (root / "static/js/payroll_policy_field_info.js").read_text(encoding="utf-8")

    # In HTML template, the 4 selects must not have UNRESOLVED / 'Belum ditetapkan' option
    for select_id in ("pdPolicyDaily", "pdPolicyCorp", "pdPolicyExternalOt", "pdPolicyAbsence"):
        match = re.search(rf'<select[^>]*id="{select_id}"[^>]*>(.*?)</select>', template, re.DOTALL)
        assert match, f"Select #{select_id} not found"
        options_html = match.group(1)
        assert 'value="UNRESOLVED"' not in options_html, f"UNRESOLVED option still found in #{select_id}"
        assert 'Belum ditetapkan' not in options_html, f"'Belum ditetapkan' still found in #{select_id}"

    # Verify single-option fields and two-option fields
    corp_options = re.findall(r'<option[^>]*value="([^"]+)"', re.search(r'<select[^>]*id="pdPolicyCorp"[^>]*>(.*?)</select>', template, re.DOTALL).group(1))
    assert corp_options == ['BASE_PLUS_FIX_OT_OVER_PROJECT_SCHEDULE']

    ext_ot_options = re.findall(r'<option[^>]*value="([^"]+)"', re.search(r'<select[^>]*id="pdPolicyExternalOt"[^>]*>(.*?)</select>', template, re.DOTALL).group(1))
    assert ext_ot_options == ['SEPARATE_EARNING']

    absence_options = re.findall(r'<option[^>]*value="([^"]+)"', re.search(r'<select[^>]*id="pdPolicyAbsence"[^>]*>(.*?)</select>', template, re.DOTALL).group(1))
    assert absence_options == ['BASE_FIX_OT_DIVISOR']

    daily_options = re.findall(r'<option[^>]*value="([^"]+)"', re.search(r'<select[^>]*id="pdPolicyDaily"[^>]*>(.*?)</select>', template, re.DOTALL).group(1))
    assert daily_options == ['ATTENDANCE_DUTY_BASED', 'FIXED_FULL']

    # In JS field info dictionary, daily_treatment, corp_rate, external_overtime, absence_method must NOT have UNRESOLVED
    for section_key in ("daily_treatment", "corp_rate", "external_overtime", "absence_method"):
        sec_match = re.search(rf'{section_key}:\s*\{{(.*?)\n\s*\}},', js_content, re.DOTALL)
        assert sec_match, f"Section {section_key} not found in JS"
        sec_text = sec_match.group(1)
        assert 'UNRESOLVED' not in sec_text, f"UNRESOLVED found in JS section {section_key}"
        assert 'Belum ditetapkan' not in sec_text, f"'Belum ditetapkan' found in JS section {section_key}"

