from services.payroll_gmi_source_mapping import MAPPING_VERSION, map_source_column


def test_duplicate_title_and_total_headers_are_resolved_by_position():
    role = map_source_column(sheet="REPORT", column_index=4, header="Title", source_project="PMR BITUNG")
    allowance = map_source_column(sheet="REPORT", column_index=11, header="Title", source_project="PMR BITUNG")
    total_allowance = map_source_column(sheet="REPORT", column_index=21, header="Total", source_project="PMR BITUNG")
    total_deduction = map_source_column(sheet="REPORT", column_index=36, header="Total", source_project="PMR BITUNG")

    assert role["canonical_code"] == "POSITION_TITLE"
    assert allowance["canonical_code"] == "TITLE_ALLOWANCE"
    assert total_allowance["canonical_code"] == "TOTAL_ALLOWANCE_SOURCE"
    assert total_deduction["canonical_code"] == "TOTAL_DEDUCTION_SOURCE"
    assert allowance["mapping_version"] == MAPPING_VERSION
    assert allowance["source"]["column_index"] == 11


def test_papertech_health_columns_and_less_salary_have_distinct_treatment():
    employer = map_source_column(sheet="REPORT", column_index=33, header="Kesehatan 1", source_project="Papertech")
    employee = map_source_column(sheet="REPORT", column_index=34, header="Kesehatan 1", source_project="Papertech")
    less_salary = map_source_column(sheet="REPORT", column_index=29, header="Less Salary", source_project="Papertech")

    assert (employer["canonical_code"], employer["category"], employer["payer"]) == (
        "BPJS_HEALTH_EMPLOYER", "EMPLOYER_CONTRIBUTION", "EMPLOYER"
    )
    assert (employee["canonical_code"], employee["category"], employee["payer"]) == (
        "BPJS_HEALTH_EMPLOYEE", "DEDUCTION", "EMPLOYEE"
    )
    assert (less_salary["canonical_code"], less_salary["category"], less_salary["payer"]) == (
        "LEMBUR_EKSTERNAL", "EARNING", "EMPLOYEE"
    )


def test_mapping_does_not_infer_papertech_rules_for_other_source_project():
    assert map_source_column(
        sheet="REPORT", column_index=33, header="Kesehatan 1", source_project="Royalindo"
    ) is None


def test_source_locator_is_required():
    try:
        map_source_column(sheet="REPORT", column_index=0, header="Title", source_project="PMR BITUNG")
    except ValueError as exc:
        assert str(exc) == "source_locator_required"
    else:
        raise AssertionError("invalid source locator should be rejected")
