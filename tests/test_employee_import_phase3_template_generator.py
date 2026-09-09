from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from io import BytesIO
import ast
import json
from pathlib import Path
import sqlite3
import zipfile

from openpyxl import load_workbook
import pytest

import app as presensi
from services.employee import (
    EMPLOYEE_IMPORT_V1_CONTRACT,
    EMPLOYEE_IMPORT_V4_CONTRACT,
    EMPLOYEE_IMPORT_V5_CONTRACT,
    EmployeeImportTemplateGenerator,
    EmployeeServiceForbidden,
    EmployeeValidationError,
    employee_import_contract_hash,
    employee_import_manifest_secret,
    parse_employee_import_xlsx,
    reference_snapshot_hash,
)
from services.employee.import_parser import EmployeeImportParserError, XLSX_CONTENT_TYPE
from services.employee.import_template import EmployeeImportReference


NOW = datetime(2026, 8, 14, 4, 0, tzinfo=timezone.utc)
TENANT_ID = 701
ACTOR = {
    "id": 9701,
    "role": "hr_superadmin",
    "tenant_id": TENANT_ID,
    "permissions": {"manage_employees_add": True},
}
APPLICATION_SECRET = "phase3-application-secret"
MANIFEST_SECRET = employee_import_manifest_secret(APPLICATION_SECRET)


@pytest.fixture()
def template_conn():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        CREATE TABLE tenants (
            id INTEGER PRIMARY KEY,
            slug TEXT,
            status TEXT
        );
        CREATE TABLE positions (
            id INTEGER PRIMARY KEY,
            tenant_id INTEGER,
            position_code TEXT,
            name TEXT,
            sort_order INTEGER,
            status TEXT,
            is_active INTEGER,
            deleted_at TEXT
        );
        CREATE TABLE departments (
            id INTEGER PRIMARY KEY,
            tenant_id INTEGER,
            unit_code TEXT,
            name TEXT,
            sort_order INTEGER,
            status TEXT,
            is_active INTEGER,
            deleted_at TEXT
        );
        CREATE TABLE job_levels (
            id INTEGER PRIMARY KEY,
            tenant_id INTEGER,
            level_code TEXT,
            name TEXT,
            hierarchy_rank INTEGER,
            status TEXT,
            is_active INTEGER,
            deleted_at TEXT
        );
        CREATE TABLE grades (
            id INTEGER PRIMARY KEY,
            tenant_id INTEGER,
            grade_code TEXT,
            grade_name TEXT,
            grade_rank INTEGER,
            minimum_salary NUMERIC,
            maximum_salary NUMERIC,
            status TEXT,
            deleted_at TEXT
        );
        CREATE TABLE employees (
            id INTEGER PRIMARY KEY,
            tenant_id INTEGER,
            employee_number TEXT,
            full_name TEXT,
            name TEXT,
            email TEXT,
            no_hp TEXT,
            is_active INTEGER,
            deleted_at TEXT
        );

        INSERT INTO tenants VALUES (701, 'Tenant Uji / Jakarta', 'active');
        INSERT INTO tenants VALUES (702, 'tenant-lain', 'active');
        INSERT INTO tenants VALUES (703, 'tenant-nonaktif', 'suspended');

        INSERT INTO departments VALUES (1, 701, 'UNIT-ACTIVE', 'Department Aktif', 1, 'ACTIVE', 1, NULL);
        INSERT INTO departments VALUES (2, 701, 'UNIT-INACTIVE', 'Department Nonaktif', 2, 'INACTIVE', 0, NULL);
        INSERT INTO departments VALUES (3, 701, 'UNIT-DELETED', 'Department Deleted', 3, 'ACTIVE', 1, '2026-01-01');
        INSERT INTO departments VALUES (4, 702, 'UNIT-CROSS', 'Department Tenant Lain', 1, 'ACTIVE', 1, NULL);

        INSERT INTO positions VALUES (1, 701, 'POS-ACTIVE', 'Komandan Aktif', 1, 'ACTIVE', 1, NULL);
        INSERT INTO positions VALUES (2, 701, 'POS-INACTIVE', 'Posisi Nonaktif', 2, 'INACTIVE', 0, NULL);
        INSERT INTO positions VALUES (3, 701, 'POS-DELETED', 'Posisi Deleted', 3, 'ACTIVE', 1, '2026-01-01');
        INSERT INTO positions VALUES (4, 702, 'POS-CROSS', 'Posisi Tenant Lain', 1, 'ACTIVE', 1, NULL);

        INSERT INTO job_levels VALUES (1, 701, 'LVL-ACTIVE', 'Level Aktif', 1, 'ACTIVE', 1, NULL);
        INSERT INTO job_levels VALUES (2, 702, 'LVL-CROSS', 'Level Tenant Lain', 1, 'ACTIVE', 1, NULL);
        INSERT INTO grades VALUES (1, 701, 'GRD-ACTIVE', 'Grade Aktif', 1, 10000000, 20000000, 'ACTIVE', NULL);
        INSERT INTO grades VALUES (2, 702, 'GRD-CROSS', 'Grade Tenant Lain', 1, 99999999, 999999999, 'ACTIVE', NULL);

        INSERT INTO employees VALUES (1, 701, '00001234', 'Supervisor Aktif', 'Supervisor Aktif', 'supervisor@tenant.test', '081200001234', 1, NULL);
        INSERT INTO employees VALUES (2, 701, 'EMP-INACTIVE', 'Employee Nonaktif', 'Employee Nonaktif', 'inactive@tenant.test', '081200009999', 0, NULL);
        INSERT INTO employees VALUES (3, 701, 'EMP-DELETED', 'Employee Deleted', 'Employee Deleted', 'deleted@tenant.test', '081200008888', 1, '2026-01-01');
        INSERT INTO employees VALUES (4, 702, 'EMP-CROSS', 'Employee Tenant Lain', 'Employee Tenant Lain', 'cross@tenant.test', '081200007777', 1, NULL);
        """
    )
    try:
        yield conn
    finally:
        conn.close()


def _generator(template_conn, *, now=NOW, nonce="phase3_nonce_0000000001", contract=None):
    kwargs = {
        "manifest_secret": MANIFEST_SECRET,
        "clock": lambda: now,
        "nonce_factory": lambda: nonce,
    }
    if contract is not None:
        kwargs["contract"] = contract
    return EmployeeImportTemplateGenerator(template_conn, **kwargs)


def _result(template_conn, **kwargs):
    return _generator(template_conn, **kwargs).generate(ACTOR, tenant_id=TENANT_ID)


def _reference_values(workbook):
    return [
        tuple(cell.value for cell in row)
        for row in workbook["References"].iter_rows(min_row=2, values_only=False)
        if any(cell.value is not None for cell in row)
    ]


def test_phase3_golden_contract_round_trips_through_phase2_parser(template_conn):
    result = _result(template_conn)

    assert result.contract_hash == "b40edc5074d9c76e468724dd1286e59c84e512227c6d1e214ed7ad7b632d1817"
    assert employee_import_contract_hash() == result.contract_hash
    assert result.filename == "employee_import_template_tenant-uji-jakarta_v1_20260814.xlsx"
    assert result.payload.startswith(b"PK")
    assert result.reference_count > 40

    parsed = parse_employee_import_xlsx(
        result.payload,
        filename=result.filename,
        content_type=XLSX_CONTENT_TYPE,
        secret=MANIFEST_SECRET,
        expected_tenant_id=TENANT_ID,
        now=NOW,
    )
    assert parsed.manifest.tenant_id == TENANT_ID
    assert parsed.manifest.reference_snapshot_hash == result.reference_snapshot_hash
    assert parsed.manifest.generated_by_user_id == ACTOR["id"]
    assert parsed.manifest.expires_at - parsed.manifest.generated_at == timedelta(days=7)
    assert all(
        not sheet.rows
        for sheet in parsed.sheets
        if sheet.name not in {"Instructions", "References"}
    )

    workbook = load_workbook(BytesIO(result.payload), data_only=False, keep_links=False)
    try:
        assert tuple(workbook.sheetnames) == EMPLOYEE_IMPORT_V1_CONTRACT.sheet_names
        assert workbook["__Manifest"].sheet_state == "veryHidden"
        assert workbook["__Manifest"].protection.sheet is True
        assert workbook["Instructions"].protection.sheet is True
        assert workbook["References"].protection.sheet is True

        employees = workbook["Employees"]
        assert employees.freeze_panes == "A2"
        assert employees.protection.sheet is False
        assert employees["A2"].value == "EXAMPLE-001"
        assert employees["A2"].number_format == "@"
        assert employees["A2"].protection.locked is False
        assert employees.column_dimensions["A"].protection.locked is False
        assert employees.max_row == 2
        assert employees["A1"].comment is not None
        assert len(employees.data_validations.dataValidation) >= 8
        assert workbook["Legal_Compliance"]["A1"].fill.fgColor.rgb.endswith("FCE4D6")
    finally:
        workbook.close()

    with zipfile.ZipFile(BytesIO(result.payload)) as archive:
        names = tuple(name.casefold() for name in archive.namelist())
    assert not any("vbaproject" in name or "/activex/" in name or "/embeddings/" in name for name in names)


@pytest.mark.parametrize(
    "contract",
    (EMPLOYEE_IMPORT_V1_CONTRACT, EMPLOYEE_IMPORT_V4_CONTRACT, EMPLOYEE_IMPORT_V5_CONTRACT),
)
def test_generated_data_sheets_are_editable_for_supported_templates(template_conn, contract):
    result = _result(template_conn, contract=contract)
    with zipfile.ZipFile(BytesIO(result.payload), "r") as archive:
        for sheet_index, sheet_contract in enumerate(contract.sheets, 1):
            if sheet_contract.category in {"employee", "child"}:
                sheet_xml = archive.read(f"xl/worksheets/sheet{sheet_index}.xml")
                assert b"<sheetProtection" not in sheet_xml
    workbook = load_workbook(BytesIO(result.payload), data_only=False, keep_links=False)
    try:
        assert workbook.security.lockStructure is True
        assert workbook["Instructions"].protection.sheet is True
        assert workbook["References"].protection.sheet is True
        assert workbook["__Manifest"].protection.sheet is True
        for sheet_contract in contract.sheets:
            if sheet_contract.category not in {"employee", "child"}:
                continue
            worksheet = workbook[sheet_contract.name]
            assert worksheet.protection.sheet is False
            worksheet["A3"] = "INPUT-TEST"
        edited = BytesIO()
        workbook.save(edited)
    finally:
        workbook.close()

    reopened = load_workbook(BytesIO(edited.getvalue()), data_only=False, keep_links=False)
    try:
        for sheet_contract in contract.sheets:
            if sheet_contract.category in {"employee", "child"}:
                assert reopened[sheet_contract.name].protection.sheet is False
                assert reopened[sheet_contract.name]["A3"].value == "INPUT-TEST"
    finally:
        reopened.close()


def test_template_v4_matches_add_employee_primary_contact_names_and_normalizes(template_conn):
    result = _result(template_conn, contract=EMPLOYEE_IMPORT_V4_CONTRACT)
    workbook = load_workbook(BytesIO(result.payload), data_only=False, keep_links=False)
    try:
        headers = tuple(cell.value for cell in workbook["Employees"][1])
        assert "email" in headers and "phone" in headers
        assert "work_email" not in headers
        assert "primary_phone" not in headers
        assert "personal_email" not in headers
        assert workbook["__Manifest"].sheet_state == "veryHidden"
        manifest_values = {
            row[0].value: row[1]
            for row in workbook["__Manifest"].iter_rows(min_row=2)
            if row[0].value
        }
        assert manifest_values["generated_at"].data_type == "s"
        assert manifest_values["expires_at"].data_type == "s"
        _append = lambda worksheet, values: worksheet.append(
            [values.get(cell.value) for cell in worksheet[1]]
        )
        _append(workbook["Employees"], {
            "employee_number": "V4-001",
            "full_name": "Employee V4",
            "email": "employee.v4@example.test",
            "phone": "081234567890",
            "gender": "male",
            "marital_status": "single",
            "example_only": "no",
        })
        _append(workbook["Addresses"], {
            "employee_number": "V4-001",
            "address_type": "registered",
            "address_line": "Alamat V4",
            "is_primary": "yes",
            "is_same_as_registered": "no",
            "example_only": "no",
        })
        output = BytesIO()
        workbook.save(output)
    finally:
        workbook.close()

    parsed = parse_employee_import_xlsx(
        output.getvalue(), filename=result.filename, content_type=XLSX_CONTENT_TYPE,
        secret=MANIFEST_SECRET, expected_tenant_id=TENANT_ID, now=NOW,
    )
    employee = parsed.sheet("Employees").rows[0].to_dict()
    assert parsed.manifest.template_version == "4"
    assert employee["work_email"] == "employee.v4@example.test"
    assert employee["primary_phone"] == "081234567890"
    assert "email" not in employee and "phone" not in employee


def test_template_v5_exposes_the_complete_structure_triple_and_round_trips(template_conn):
    result = _result(template_conn, contract=EMPLOYEE_IMPORT_V5_CONTRACT)
    workbook = load_workbook(BytesIO(result.payload), data_only=False, keep_links=False)
    try:
        headers = tuple(cell.value for cell in workbook["Employees"][1])
        start = headers.index("organization_unit_code")
        assert headers[start:start + 3] == (
            "organization_unit_code", "position_code", "job_level_code",
        )
        assert ("organization_unit_code", "UNIT-ACTIVE", "Department Aktif") in _reference_values(workbook)
    finally:
        workbook.close()

    parsed = parse_employee_import_xlsx(
        result.payload, filename=result.filename, content_type=XLSX_CONTENT_TYPE,
        secret=MANIFEST_SECRET, expected_tenant_id=TENANT_ID, now=NOW,
    )
    assert parsed.manifest.template_version == "5"
    assert parsed.manifest.schema_contract_version == "employee_import_v5"


def test_phase3_references_are_active_exact_tenant_and_exclude_restricted_values(template_conn):
    result = _result(template_conn)
    workbook = load_workbook(BytesIO(result.payload), read_only=False, data_only=False)
    try:
        rows = _reference_values(workbook)
    finally:
        workbook.close()

    assert ("position_code", "POS-ACTIVE", "Komandan Aktif") in rows
    assert ("job_level_code", "LVL-ACTIVE", "Level Aktif") in rows
    assert ("organization_unit_code", "UNIT-ACTIVE", "Department Aktif") in rows
    assert ("grade_code", "GRD-ACTIVE", "Grade Aktif") in rows
    assert ("employee_number", "00001234", "Supervisor Aktif") in rows
    flattened = json.dumps(rows, ensure_ascii=False)
    for forbidden in (
        "POS-INACTIVE",
        "POS-DELETED",
        "POS-CROSS",
        "UNIT-INACTIVE",
        "UNIT-DELETED",
        "UNIT-CROSS",
        "LVL-CROSS",
        "GRD-CROSS",
        "EMP-INACTIVE",
        "EMP-DELETED",
        "EMP-CROSS",
        "10000000",
        "20000000",
        "supervisor@tenant.test",
        "081200001234",
    ):
        assert forbidden not in flattened

    canonical = tuple(EmployeeImportReference(*row) for row in rows)
    assert reference_snapshot_hash(canonical) == result.reference_snapshot_hash


def test_phase3_reference_labels_are_forced_to_text_not_excel_formula(template_conn):
    template_conn.execute(
        "UPDATE positions SET name='=HYPERLINK(\"https://invalid.test\",\"x\")' WHERE id=1"
    )
    result = _result(template_conn)
    workbook = load_workbook(BytesIO(result.payload), data_only=False)
    try:
        references = workbook["References"]
        target = next(
            row[2]
            for row in references.iter_rows(min_row=2)
            if row[0].value == "position_code" and row[1].value == "POS-ACTIVE"
        )
        assert target.value.startswith("=HYPERLINK")
        assert target.data_type == "s"
    finally:
        workbook.close()

    parsed = parse_employee_import_xlsx(
        result.payload,
        filename=result.filename,
        secret=MANIFEST_SECRET,
        expected_tenant_id=TENANT_ID,
        now=NOW,
    )
    assert parsed.manifest.tenant_id == TENANT_ID


def test_phase3_generation_is_neutral_and_canonical_output_is_deterministic(template_conn):
    source_path = Path("services/employee/import_template.py")
    source = source_path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    assert "INSERT INTO" not in source
    assert "UPDATE " not in source
    assert "DELETE FROM" not in source
    assert not any(
        isinstance(node, ast.ImportFrom) and node.module == "services.employee.create_service"
        for node in ast.walk(tree)
    )

    first = _result(template_conn)
    second = _result(template_conn)
    first_parsed = parse_employee_import_xlsx(
        first.payload,
        filename=first.filename,
        secret=MANIFEST_SECRET,
        expected_tenant_id=TENANT_ID,
        now=NOW,
    )
    second_parsed = parse_employee_import_xlsx(
        second.payload,
        filename=second.filename,
        secret=MANIFEST_SECRET,
        expected_tenant_id=TENANT_ID,
        now=NOW,
    )
    assert first.filename == second.filename
    assert first.contract_hash == second.contract_hash
    assert first.reference_snapshot_hash == second.reference_snapshot_hash
    assert first_parsed.manifest == second_parsed.manifest
    assert first_parsed.sheets == second_parsed.sheets


def test_phase3_permission_tenant_and_reference_integrity_guards(template_conn):
    generator = _generator(template_conn)
    with pytest.raises(EmployeeServiceForbidden):
        generator.generate(
            {"id": 1, "role": "auditor", "tenant_id": TENANT_ID, "permissions": {}},
            tenant_id=TENANT_ID,
        )
    with pytest.raises(EmployeeServiceForbidden):
        generator.generate(ACTOR, tenant_id=702)
    with pytest.raises(EmployeeServiceForbidden):
        generator.generate({**ACTOR, "tenant_id": 703}, tenant_id=703)

    template_conn.execute(
        "INSERT INTO positions VALUES (9, 701, '=UNSAFE', 'Unsafe', 9, 'ACTIVE', 1, NULL)"
    )
    with pytest.raises(EmployeeValidationError) as captured:
        generator.generate(ACTOR, tenant_id=TENANT_ID)
    assert captured.value.details == {"reference_type": "position_code"}


def test_phase3_generated_template_rejects_wrong_tenant_expiry_version_and_tamper(template_conn):
    result = _result(template_conn)
    with pytest.raises(EmployeeImportParserError) as wrong_tenant:
        parse_employee_import_xlsx(
            result.payload,
            filename=result.filename,
            secret=MANIFEST_SECRET,
            expected_tenant_id=702,
            now=NOW,
        )
    assert wrong_tenant.value.code == "TEMPLATE_TENANT_MISMATCH"

    expired = _result(template_conn, now=NOW - timedelta(days=8), nonce="phase3_expired_nonce_001")
    with pytest.raises(EmployeeImportParserError) as expired_error:
        parse_employee_import_xlsx(
            expired.payload,
            filename=expired.filename,
            secret=MANIFEST_SECRET,
            expected_tenant_id=TENANT_ID,
            now=NOW,
        )
    assert expired_error.value.code == "TEMPLATE_EXPIRED"

    unsupported_contract = replace(EMPLOYEE_IMPORT_V1_CONTRACT, template_version="2")
    unsupported = _result(
        template_conn,
        contract=unsupported_contract,
        nonce="phase3_version_nonce_001",
    )
    with pytest.raises(EmployeeImportParserError) as version_error:
        parse_employee_import_xlsx(
            unsupported.payload,
            filename=unsupported.filename,
            secret=MANIFEST_SECRET,
            expected_tenant_id=TENANT_ID,
            now=NOW,
        )
    assert version_error.value.code == "TEMPLATE_VERSION_UNSUPPORTED"

    workbook = load_workbook(BytesIO(result.payload))
    manifest = workbook["__Manifest"]
    next(row[1] for row in manifest.iter_rows(min_row=2) if row[0].value == "nonce").value = "tampered_nonce_000001"
    target = BytesIO()
    workbook.save(target)
    workbook.close()
    with pytest.raises(EmployeeImportParserError) as tampered:
        parse_employee_import_xlsx(
            target.getvalue(),
            filename=result.filename,
            secret=MANIFEST_SECRET,
            expected_tenant_id=TENANT_ID,
            now=NOW,
        )
    assert tampered.value.code == "TEMPLATE_SIGNATURE_INVALID"


@pytest.mark.parametrize(
    ("mutation", "code"),
    [
        ("missing_sheet", "SHEET_MISSING"),
        ("renamed_sheet", "SHEET_MISSING"),
        ("renamed_header", "HEADER_MISMATCH"),
    ],
)
def test_phase3_generated_template_rejects_contract_mutation(template_conn, mutation, code):
    result = _result(template_conn)
    workbook = load_workbook(BytesIO(result.payload))
    if mutation == "missing_sheet":
        workbook.remove(workbook["Languages"])
    elif mutation == "renamed_sheet":
        workbook["Languages"].title = "Language_Data"
    else:
        workbook["Employees"]["A1"] = "renamed_employee_number"
    target = BytesIO()
    workbook.save(target)
    workbook.close()

    with pytest.raises(EmployeeImportParserError) as captured:
        parse_employee_import_xlsx(
            target.getvalue(),
            filename=result.filename,
            secret=MANIFEST_SECRET,
            expected_tenant_id=TENANT_ID,
            now=NOW,
        )
    assert captured.value.code == code


@pytest.fixture()
def phase3_route_db(tmp_path, monkeypatch):
    path = tmp_path / "phase3-template-route.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(path))
    monkeypatch.setenv("FLASK_SECRET", APPLICATION_SECRET)
    presensi._init_db()
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute(
        "INSERT OR IGNORE INTO tenants (id,name,slug,organization_type,status,created_at) "
        "VALUES (1,'Phase 3 Tenant','phase-3-tenant','company','active',CURRENT_TIMESTAMP)"
    )
    conn.execute(
        "INSERT OR REPLACE INTO tenant_settings "
        "(tenant_id,timezone,locale,attendance_policy_json,payroll_policy_json,api_policy_json,"
        "module_preferences_json,company_profile_required,company_profile_completed,"
        "company_profile_completed_at,created_at,updated_at) "
        "VALUES (1,'Asia/Jakarta','id-ID','{}','{}','{}','{}',0,1,CURRENT_TIMESTAMP,"
        "CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)"
    )
    conn.execute(
        "INSERT INTO users (id,email,name,role,password_hash,is_active,tier,tenant_id,created_at) "
        "VALUES (9303,'phase3@test.local','Phase 3 Admin','hr_superadmin','hash',1,'enterprise',1,CURRENT_TIMESTAMP)"
    )
    conn.commit()
    conn.close()
    return path


def _route_login(client):
    client.application.config.update(
        EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED=True,
    )
    presensi._set_owner_console_independent_features(
        {presensi.EMPLOYEE_IMPORT_FEATURE_FLAG: True}, 1
    )
    with client.session_transaction() as session:
        session["user"] = {
            "id": 9303,
            "email": "phase3@test.local",
            "role": "hr_superadmin",
            "name": "Phase 3 Admin",
            "tier": "enterprise",
            "tenant_id": 1,
        }


def test_phase3_download_endpoint_is_tenant_bound_no_store_and_audited(phase3_route_db):
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        _route_login(client)
        response = client.get("/dashboard/admin/employees/import/template.xlsx?tenant_id=999")

    assert response.status_code == 200
    assert response.mimetype == XLSX_CONTENT_TYPE
    assert response.headers["Cache-Control"] == "no-store, private"
    assert response.headers["Pragma"] == "no-cache"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Content-Disposition"].startswith(
        'attachment; filename="employee_import_template_default-operator_v5_'
    )
    filename = response.headers["Content-Disposition"].split('filename="', 1)[1].rstrip('"')
    parsed = parse_employee_import_xlsx(
        response.data,
        filename=filename,
        secret=employee_import_manifest_secret(APPLICATION_SECRET),
        expected_tenant_id=1,
        now=datetime.now(timezone.utc),
    )
    assert parsed.manifest.tenant_id == 1
    assert parsed.manifest.generated_by_user_id == 9303

    conn = sqlite3.connect(phase3_route_db)
    conn.row_factory = sqlite3.Row
    try:
        audit = conn.execute(
            "SELECT * FROM audit_logs WHERE action = 'employee_import_template_download' "
            "ORDER BY id DESC LIMIT 1"
        ).fetchone()
        export_count_before = conn.execute(
            "SELECT COUNT(*) FROM audit_logs WHERE action = 'employee_export'"
        ).fetchone()[0]
    finally:
        conn.close()
    assert audit is not None
    details = json.loads(audit["details_json"])
    assert details["severity"] == "high"
    assert details["tenant_id"] == 1
    assert details["template_version"] == "5"
    serialized = json.dumps(details)
    assert "signature" not in serialized
    assert "nonce" not in serialized
    assert "document_number" not in serialized
    assert export_count_before == 0


def test_phase3_download_endpoint_keeps_existing_export_unchanged(phase3_route_db):
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        _route_login(client)
        response = client.get("/dashboard/admin/employees/export.xlsx")
    assert response.status_code == 200
    assert response.headers["Content-Disposition"] == "attachment; filename=employees.xlsx"
    workbook = load_workbook(BytesIO(response.data), read_only=True)
    try:
        assert workbook.sheetnames == ["Employees"]
    finally:
        workbook.close()


def test_phase3_download_endpoint_enforces_permission_and_module_guard(
    phase3_route_db,
    monkeypatch,
):
    app = presensi.create_app()
    app.config.update(TESTING=True)
    monkeypatch.setattr(presensi, "_tenant_user_has_permission", lambda *_args, **_kwargs: False)
    with app.test_client() as client:
        _route_login(client)
        denied_permission = client.get("/dashboard/admin/employees/import/template.xlsx")
    assert denied_permission.status_code == 403

    monkeypatch.setattr(presensi, "_tenant_user_has_permission", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(presensi, "_tenant_module_enabled", lambda *_args, **_kwargs: False)
    with app.test_client() as client:
        _route_login(client)
        denied_module = client.get("/dashboard/admin/employees/import/template.xlsx")
    assert denied_module.status_code == 403
