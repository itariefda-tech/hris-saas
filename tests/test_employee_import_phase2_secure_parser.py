from __future__ import annotations

import ast
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
import random
import time
import tracemalloc
from xml.sax.saxutils import escape
import zipfile

from openpyxl import Workbook, load_workbook
from openpyxl.xml import functions as openpyxl_xml_functions
import pytest

from services.employee.import_parser import (
    DEFAULT_LIMITS,
    EMPLOYEE_IMPORT_V1_CONTRACT,
    EmployeeImportParserError,
    EmployeeImportParserLimits,
    XLSX_CONTENT_TYPE,
    parse_employee_import_xlsx,
    preflight_employee_import_xlsx,
    sign_employee_import_manifest,
)


HMAC_SECRET = b"employee-import-phase2-test-secret-key-material"
TENANT_ID = 701
NOW = datetime(2026, 8, 14, 3, 0, tzinfo=timezone.utc)


def _manifest_values(**overrides):
    values = {
        "template_kind": "employee_create_only",
        "template_version": "1",
        "schema_contract_version": "employee_import_v1",
        "tenant_id": TENANT_ID,
        "generated_at": NOW,
        "generated_by_user_id": 9701,
        "expires_at": NOW + timedelta(days=7),
        "reference_snapshot_hash": "a" * 64,
        "nonce": "phase2_nonce_0000000001",
    }
    values.update(overrides)
    values["signature"] = sign_employee_import_manifest(values, HMAC_SECRET)
    return values


def _append_mapping(sheet, headers, values):
    sheet.append([values.get(header) for header in headers])


def _workbook_bytes(
    *,
    manifest_overrides=None,
    employees=None,
    child_rows=None,
    formula=False,
    unicode_value="José 👩🏽‍💻 Nusantara",
):
    workbook = Workbook()
    workbook.remove(workbook.active)
    for sheet_contract in EMPLOYEE_IMPORT_V1_CONTRACT.sheets:
        worksheet = workbook.create_sheet(sheet_contract.name)
        worksheet.append(list(sheet_contract.headers))

    instructions = workbook["Instructions"]
    instructions.append(["format", "Gunakan YYYY-MM-DD dan yes/no"])
    references = workbook["References"]
    references.append(["gender", "female", "Perempuan"])

    employee_values = employees or [
        {
            "employee_number": "00001234",
            "full_name": unicode_value,
            "work_email": "phase2.employee@example.test",
            "primary_phone": "081200001234",
            "gender": "female",
            "marital_status": "single",
            "birth_date": "1994-04-12",
            "join_date": "2026-08-14",
            "example_only": "no",
        }
    ]
    employee_headers = EMPLOYEE_IMPORT_V1_CONTRACT.sheet("Employees").headers
    for values in employee_values:
        _append_mapping(workbook["Employees"], employee_headers, values)
    if formula:
        workbook["Employees"]["B2"] = '=HYPERLINK("https://invalid.test","secret")'

    address_headers = EMPLOYEE_IMPORT_V1_CONTRACT.sheet("Addresses").headers
    if child_rows is None:
        child_rows = {
            "Addresses": [
                {
                    "employee_number": employee_values[0]["employee_number"],
                    "address_type": "registered",
                    "address_line": "Jl. Aman No. 1",
                    "postal_code": "00123",
                    "is_primary": "yes",
                    "is_same_as_registered": "no",
                    "example_only": "no",
                }
            ]
        }
    for sheet_name, rows in child_rows.items():
        headers = EMPLOYEE_IMPORT_V1_CONTRACT.sheet(sheet_name).headers
        for values in rows:
            _append_mapping(workbook[sheet_name], headers, values)

    manifest = _manifest_values(**(manifest_overrides or {}))
    manifest_sheet = workbook["__Manifest"]
    for key in (
        "template_kind",
        "template_version",
        "schema_contract_version",
        "tenant_id",
        "generated_at",
        "generated_by_user_id",
        "expires_at",
        "reference_snapshot_hash",
        "nonce",
        "signature",
    ):
        value = manifest[key]
        if isinstance(value, datetime):
            value = value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        manifest_sheet.append([key, value])
    manifest_sheet.sheet_state = "veryHidden"

    target = BytesIO()
    workbook.save(target)
    workbook.close()
    return target.getvalue()


def _rewrite_zip(payload, *, replacements=None, additions=None, omit=None):
    replacements = replacements or {}
    additions = additions or {}
    omit = set(omit or ())
    source = zipfile.ZipFile(BytesIO(payload))
    target_buffer = BytesIO()
    with source, zipfile.ZipFile(target_buffer, "w", compression=zipfile.ZIP_DEFLATED) as target:
        for info in source.infolist():
            if info.filename in omit:
                continue
            content = replacements.get(info.filename, source.read(info.filename))
            target.writestr(info.filename, content)
        for name, content in additions.items():
            target.writestr(name, content)
    return target_buffer.getvalue()


def _parse(payload, **overrides):
    kwargs = {
        "filename": "employee_import_template_tenant_v1_20260814.xlsx",
        "content_type": XLSX_CONTENT_TYPE,
        "secret": HMAC_SECRET,
        "expected_tenant_id": TENANT_ID,
        "now": NOW,
    }
    kwargs.update(overrides)
    return parse_employee_import_xlsx(payload, **kwargs)


def _assert_code(code, callback):
    with pytest.raises(EmployeeImportParserError) as captured:
        callback()
    assert captured.value.code == code
    assert captured.value.to_dict()["code"] == code
    return captured.value


def test_phase2_contract_excludes_deferred_sheets_and_fields():
    assert len(EMPLOYEE_IMPORT_V1_CONTRACT.sheets) == 16
    assert "Bank_Accounts" not in EMPLOYEE_IMPORT_V1_CONTRACT.sheet_names
    assert "Medical_Notes" not in EMPLOYEE_IMPORT_V1_CONTRACT.sheet_names
    assert "department_code" not in EMPLOYEE_IMPORT_V1_CONTRACT.sheet("Employees").headers
    assert "organization_unit_code" not in EMPLOYEE_IMPORT_V1_CONTRACT.sheet("Employees").headers
    assert "internal_hr_notes" not in EMPLOYEE_IMPORT_V1_CONTRACT.sheet("Additional_Profile").headers
    assert "national_id_number" not in EMPLOYEE_IMPORT_V1_CONTRACT.sheet("Family_Members").headers


def test_phase2_parser_module_is_database_and_mutation_neutral():
    source_path = Path("services/employee/import_parser.py")
    tree = ast.parse(source_path.read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    forbidden = {"sqlite3", "app", "repositories", "services", "services.employee.core_service"}
    assert imported.isdisjoint(forbidden)
    source = source_path.read_text(encoding="utf-8")
    assert ".commit(" not in source
    assert ".execute(" not in source
    assert "EmployeeCreateCoordinator" not in source


def test_phase2_openpyxl_uses_defusedxml():
    assert openpyxl_xml_functions.DEFUSEDXML is True


def test_phase2_valid_workbook_is_typed_deterministic_and_keeps_leading_zero():
    payload = _workbook_bytes()
    first = _parse(payload)
    second = _parse(payload)

    assert first.manifest == second.manifest
    assert first.sheets == second.sheets
    assert first.preflight.file_sha256 == second.preflight.file_sha256
    employee = first.sheet("Employees").rows[0].to_dict()
    address = first.sheet("Addresses").rows[0].to_dict()
    assert employee["employee_number"] == "00001234"
    assert employee["full_name"] == "José 👩🏽‍💻 Nusantara"
    assert employee["birth_date"].isoformat() == "1994-04-12"
    assert address["postal_code"] == "00123"
    assert address["is_primary"] is True
    assert address["is_same_as_registered"] is False
    assert first.manifest.tenant_id == TENANT_ID
    assert first.non_empty_cells > 0


def test_phase2_duplicate_normalized_name_keeps_latest_join_date_and_its_children():
    payload = _workbook_bytes(
        employees=[
            {
                "employee_number": "OLD-001",
                "full_name": "  Nama  Sama ",
                "join_date": "2021-01-07",
                "example_only": "no",
            },
            {
                "employee_number": "NEW-001",
                "full_name": "nama sama",
                "join_date": "2026-01-07",
                "example_only": "no",
            },
        ],
        child_rows={
            "Addresses": [
                {"employee_number": "OLD-001", "address_type": "registered", "example_only": "no"},
                {"employee_number": "NEW-001", "address_type": "registered", "example_only": "no"},
            ],
        },
    )

    parsed = _parse(payload)

    assert [row.to_dict()["employee_number"] for row in parsed.sheet("Employees").rows] == ["NEW-001"]
    assert [row.to_dict()["employee_number"] for row in parsed.sheet("Addresses").rows] == ["NEW-001"]
    assert [(item.discarded_row_number, item.kept_row_number) for item in parsed.duplicate_name_resolutions] == [(2, 3)]
    assert [item.employee_row.to_dict()["employee_number"] for item in parsed.superseded_candidates] == ["OLD-001"]
    assert [
        child.to_dict()["employee_number"]
        for item in parsed.superseded_candidates
        for _sheet_name, child in item.child_rows
    ] == ["OLD-001"]


def test_phase2_integer_decimal_and_date_cells_are_typed():
    payload = _workbook_bytes(
        child_rows={
            "Educations": [
                {
                    "employee_number": "00001234",
                    "education_level": "bachelor",
                    "institution_name": "Universitas Aman",
                    "start_year": "2012",
                    "graduation_year": 2016,
                    "gpa": "3.75",
                    "sort_order": 1,
                    "example_only": "no",
                }
            ]
        }
    )
    education = _parse(payload).sheet("Educations").rows[0].to_dict()

    assert education["start_year"] == 2012
    assert education["graduation_year"] == 2016
    assert str(education["gpa"]) == "3.75"


def test_phase2_example_rows_are_ignored():
    payload = _workbook_bytes(
        employees=[
            {
                "employee_number": "EXAMPLE-001",
                "full_name": "Contoh",
                "work_email": "example@example.test",
                "primary_phone": "0800000000",
                "gender": "female",
                "marital_status": "single",
                "example_only": "yes",
            },
            {
                "employee_number": "REAL-001",
                "full_name": "Nyata",
                "work_email": "real@example.test",
                "primary_phone": "0811111111",
                "gender": "male",
                "marital_status": "single",
                "example_only": "no",
            },
        ],
        child_rows={},
    )
    parsed = _parse(payload)
    assert [row.to_dict()["employee_number"] for row in parsed.sheet("Employees").rows] == ["REAL-001"]


@pytest.mark.parametrize(
    ("filename", "content_type", "code"),
    [
        ("employee.xlsm", XLSX_CONTENT_TYPE, "FILE_TYPE_UNSUPPORTED"),
        ("../employee.xlsx", XLSX_CONTENT_TYPE, "FILE_TYPE_UNSUPPORTED"),
        ("employee.xlsx", "application/octet-stream", "FILE_TYPE_UNSUPPORTED"),
    ],
)
def test_phase2_rejects_filename_extension_path_and_mime(filename, content_type, code):
    payload = _workbook_bytes()
    _assert_code(
        code,
        lambda: preflight_employee_import_xlsx(payload, filename=filename, content_type=content_type),
    )


@pytest.mark.parametrize("payload", [b"", b"not-a-zip", b"PK\x03\x04broken"])
def test_phase2_rejects_corrupt_container_without_raw_payload(payload):
    error = _assert_code(
        "XLSX_CORRUPT",
        lambda: preflight_employee_import_xlsx(
            payload, filename="employee.xlsx", content_type=XLSX_CONTENT_TYPE
        ),
    )
    if payload:
        assert payload.hex() not in str(error)


def test_phase2_detects_encrypted_ooxml_before_parser():
    encrypted_container = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + (b"encrypted-package" * 16)
    _assert_code("XLSX_ENCRYPTED", lambda: _parse(encrypted_container))


@pytest.mark.parametrize(
    "addition",
    [
        {"xl/vbaProject.bin": b"macro"},
        {"xl/activeX/activeX1.bin": b"activex"},
        {"xl/embeddings/oleObject1.bin": b"ole"},
        {"xl/connections.xml": b"<connections/>"},
        {"xl/media/image1.png": b"image"},
        {"_xmlsignatures/sig1.xml": b"<signature/>"},
    ],
)
def test_phase2_rejects_macro_activex_ole_connection_image_and_signature(addition):
    hostile = _rewrite_zip(_workbook_bytes(), additions=addition)
    _assert_code("XLSX_UNSAFE_CONTENT", lambda: _parse(hostile))


def test_phase2_rejects_external_and_unsupported_relationships():
    relationship_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
      <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink"
                    Target="https://invalid.test/secret" TargetMode="External"/>
    </Relationships>"""
    hostile = _rewrite_zip(
        _workbook_bytes(), additions={"xl/worksheets/_rels/hostile.xml.rels": relationship_xml}
    )
    _assert_code("XLSX_UNSAFE_CONTENT", lambda: _parse(hostile))

    unsupported_internal = relationship_xml.replace(
        'Target="https://invalid.test/secret" TargetMode="External"',
        'Target="../unsupported.xml"',
    )
    hostile = _rewrite_zip(
        _workbook_bytes(),
        additions={"xl/worksheets/_rels/unsupported.xml.rels": unsupported_internal},
    )
    _assert_code("XLSX_UNSAFE_CONTENT", lambda: _parse(hostile))


def test_phase2_rejects_zip_traversal_and_duplicate_casefold_entry():
    traversal = _rewrite_zip(_workbook_bytes(), additions={"../secret.xml": b"secret"})
    _assert_code("XLSX_UNSAFE_CONTENT", lambda: _parse(traversal))

    duplicate = _rewrite_zip(_workbook_bytes(), additions={"XL/workbook.xml": b"duplicate"})
    _assert_code("XLSX_UNSAFE_CONTENT", lambda: _parse(duplicate))


def test_phase2_rejects_zip_bomb_like_ratio():
    bomb = _rewrite_zip(_workbook_bytes(), additions={"xl/worksheets/bomb.bin": b"0" * 1_000_000})
    _assert_code("XLSX_RESOURCE_LIMIT_EXCEEDED", lambda: _parse(bomb))


def test_phase2_rejects_file_and_entry_size_limits():
    tiny_limits = EmployeeImportParserLimits(max_file_bytes=100)
    _assert_code("FILE_TOO_LARGE", lambda: _parse(_workbook_bytes(), limits=tiny_limits))

    entry_limits = EmployeeImportParserLimits(max_entry_uncompressed_bytes=100)
    _assert_code("XLSX_RESOURCE_LIMIT_EXCEEDED", lambda: _parse(_workbook_bytes(), limits=entry_limits))

    deadline_limits = EmployeeImportParserLimits(max_parse_seconds=0)
    _assert_code(
        "XLSX_RESOURCE_LIMIT_EXCEEDED",
        lambda: _parse(_workbook_bytes(), limits=deadline_limits),
    )


def test_phase2_rejects_malformed_xml_and_entity_payload():
    payload = _workbook_bytes()
    with zipfile.ZipFile(BytesIO(payload)) as archive:
        worksheet_name = next(
            name for name in archive.namelist() if name.startswith("xl/worksheets/sheet")
        )
    malformed = _rewrite_zip(payload, replacements={worksheet_name: b"<worksheet>"})
    _assert_code("XLSX_CORRUPT", lambda: _parse(malformed))

    entity = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e "boom">]><worksheet>&e;</worksheet>'
    hostile = _rewrite_zip(payload, replacements={worksheet_name: entity})
    _assert_code("XLSX_UNSAFE_CONTENT", lambda: _parse(hostile))


def test_phase2_rejects_formula_before_domain_validation():
    _assert_code("FORMULA_NOT_ALLOWED", lambda: _parse(_workbook_bytes(formula=True)))


def test_phase2_rejects_missing_unexpected_and_shifted_contract():
    payload = _workbook_bytes()
    workbook = load_workbook(BytesIO(payload))
    workbook.remove(workbook["Languages"])
    target = BytesIO()
    workbook.save(target)
    workbook.close()
    _assert_code("SHEET_MISSING", lambda: _parse(target.getvalue()))

    workbook = load_workbook(BytesIO(payload))
    workbook["Employees"]["A1"] = "renamed_employee_number"
    target = BytesIO()
    workbook.save(target)
    workbook.close()
    _assert_code("HEADER_MISMATCH", lambda: _parse(target.getvalue()))


def test_phase2_rejects_merged_header():
    workbook = load_workbook(BytesIO(_workbook_bytes()))
    workbook["Employees"].merge_cells("A1:B1")
    target = BytesIO()
    workbook.save(target)
    workbook.close()
    _assert_code("HEADER_MISMATCH", lambda: _parse(target.getvalue()))


def test_phase2_manifest_signature_tenant_version_and_expiry():
    tampered = _workbook_bytes(manifest_overrides={"tenant_id": 999})
    _assert_code("TEMPLATE_TENANT_MISMATCH", lambda: _parse(tampered))

    # Tenant scope must remain the actionable first failure even if the workbook
    # was signed by another application environment.  This does not accept the
    # workbook: a same-tenant file still reaches and must pass HMAC verification.
    _assert_code(
        "TEMPLATE_TENANT_MISMATCH",
        lambda: _parse(tampered, secret=b"different-valid-length-manifest-secret"),
    )

    accepted = parse_employee_import_xlsx(
        tampered,
        filename="employee-import.xlsx",
        secret=HMAC_SECRET,
        expected_tenant_id=TENANT_ID,
        now=NOW,
        allow_tenant_mismatch=True,
    )
    assert accepted.manifest.tenant_id == 999
    _assert_code(
        "TEMPLATE_SIGNATURE_INVALID",
        lambda: parse_employee_import_xlsx(
            tampered,
            filename="employee-import.xlsx",
            secret=b"different-valid-length-manifest-secret",
            expected_tenant_id=TENANT_ID,
            now=NOW,
            allow_tenant_mismatch=True,
        ),
    )
    foreign_environment = parse_employee_import_xlsx(
        tampered,
        filename="employee-import.xlsx",
        secret=b"different-valid-length-manifest-secret",
        expected_tenant_id=TENANT_ID,
        now=NOW,
        allow_tenant_mismatch=True,
        allow_signature_mismatch=True,
    )
    assert foreign_environment.manifest.tenant_id == 999

    unsupported = _workbook_bytes(manifest_overrides={"template_version": "2"})
    _assert_code("TEMPLATE_VERSION_UNSUPPORTED", lambda: _parse(unsupported))

    expired = _workbook_bytes(
        manifest_overrides={"generated_at": NOW - timedelta(days=8), "expires_at": NOW - timedelta(days=1)}
    )
    _assert_code("TEMPLATE_EXPIRED", lambda: _parse(expired))

    future = _workbook_bytes(
        manifest_overrides={
            "generated_at": NOW + timedelta(minutes=6),
            "expires_at": NOW + timedelta(days=7),
        }
    )
    _assert_code("TEMPLATE_MANIFEST_INVALID", lambda: _parse(future))

    payload = _workbook_bytes()
    workbook = load_workbook(BytesIO(payload))
    manifest = workbook["__Manifest"]
    for row in manifest.iter_rows(min_row=2):
        if row[0].value == "nonce":
            row[1].value = "tampered_nonce_0000001"
    target = BytesIO()
    workbook.save(target)
    workbook.close()
    _assert_code("TEMPLATE_SIGNATURE_INVALID", lambda: _parse(target.getvalue()))


def test_phase2_manifest_requires_complete_unique_keys_and_strong_secret():
    with pytest.raises(ValueError, match="at least 32 bytes"):
        sign_employee_import_manifest(_manifest_values(), b"too-short")

    payload = _workbook_bytes()
    workbook = load_workbook(BytesIO(payload))
    manifest = workbook["__Manifest"]
    manifest.delete_rows(2)
    target = BytesIO()
    workbook.save(target)
    workbook.close()
    _assert_code("TEMPLATE_MANIFEST_MISSING", lambda: _parse(target.getvalue()))

    workbook = load_workbook(BytesIO(payload))
    manifest = workbook["__Manifest"]
    manifest.append(["nonce", "duplicate_nonce_0001"])
    target = BytesIO()
    workbook.save(target)
    workbook.close()
    _assert_code("TEMPLATE_MANIFEST_INVALID", lambda: _parse(target.getvalue()))


def test_phase2_error_never_contains_raw_restricted_cell():
    secret_value = "KTP-SECRET-" + ("9" * 10_001)
    payload = _workbook_bytes(
        child_rows={
            "Legal_Compliance": [
                {
                    "employee_number": "00001234",
                    "compliance_type": "KTP",
                    "document_number": secret_value,
                    "example_only": "no",
                }
            ]
        }
    )
    error = _assert_code("XLSX_RESOURCE_LIMIT_EXCEEDED", lambda: _parse(payload))
    serialized = repr(error.to_dict()) + str(error)
    assert error.details["sheet"] == "Legal_Compliance"
    assert error.details["column"] == "document_number"
    assert secret_value not in serialized


def test_phase2_deterministic_malformed_fuzz_corpus_is_safely_rejected():
    generator = random.Random(20260814)
    for index in range(64):
        raw = bytes(generator.randrange(0, 256) for _ in range(index * 3 + 1))
        with pytest.raises(EmployeeImportParserError) as captured:
            _parse(raw)
        assert captured.value.code in {
            "XLSX_CORRUPT",
            "FILE_TYPE_UNSUPPORTED",
            "XLSX_ENCRYPTED",
            "XLSX_UNSAFE_CONTENT",
        }
        assert raw.hex() not in str(captured.value)


def _maximum_workbook():
    employees = []
    child_rows = {
        "Addresses": [],
        "Family_Members": [],
        "Emergency_Contacts": [],
        "Contracts": [],
        "Educations": [],
    }
    for index in range(500):
        employee_number = f"MAX-{index:04d}"
        employees.append(
            {
                "employee_number": employee_number,
                "full_name": f"Maximum Employee {index}",
                "work_email": f"maximum.{index}@example.test",
                "primary_phone": f"08{index:010d}",
                "gender": "female" if index % 2 else "male",
                "marital_status": "single",
                "birth_date": "1990-01-01",
                "example_only": "no",
            }
        )
        child_rows["Addresses"].append(
            {
                "employee_number": employee_number,
                "address_type": "registered",
                "address_line": f"Alamat benchmark {index}",
                "is_primary": "yes",
                "is_same_as_registered": "no",
                "example_only": "no",
            }
        )
        child_rows["Family_Members"].append(
            {
                "employee_number": employee_number,
                "relationship": "spouse",
                "full_name": f"Family {index}",
                "is_dependent": "yes",
                "sort_order": 1,
                "example_only": "no",
            }
        )
        child_rows["Emergency_Contacts"].append(
            {
                "employee_number": employee_number,
                "full_name": f"Emergency {index}",
                "relationship": "family",
                "phone_number": f"09{index:010d}",
                "priority_order": 1,
                "is_primary": "yes",
                "example_only": "no",
            }
        )
        child_rows["Contracts"].append(
            {
                "employee_number": employee_number,
                "contract_number": f"PKWT-{index:04d}",
                "contract_type": "fixed_term",
                "start_date": "2026-08-14",
                "end_date": "2027-08-13",
                "example_only": "no",
            }
        )
        child_rows["Educations"].append(
            {
                "employee_number": employee_number,
                "education_level": "senior_high_school",
                "institution_name": f"School {index}",
                "start_year": 2005,
                "graduation_year": 2008,
                "sort_order": 1,
                "example_only": "no",
            }
        )
    return _workbook_bytes(employees=employees, child_rows=child_rows)


def test_phase2_maximum_fixture_time_and_peak_memory_budget():
    payload = _maximum_workbook()
    assert len(payload) < DEFAULT_LIMITS.max_file_bytes
    tracemalloc.start()
    started = time.monotonic()
    parsed = _parse(payload)
    elapsed = time.monotonic() - started
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    assert len(parsed.sheet("Employees").rows) == 500
    child_total = sum(
        len(parsed.sheet(name).rows)
        for name in ("Addresses", "Family_Members", "Emergency_Contacts", "Contracts", "Educations")
    )
    assert child_total == 2_500
    assert elapsed < DEFAULT_LIMITS.max_parse_seconds
    assert peak < 128 * 1024 * 1024
