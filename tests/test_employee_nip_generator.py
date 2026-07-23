import sqlite3
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import app as presensi


@pytest.fixture()
def nip_db(tmp_path, monkeypatch):
    db_path = tmp_path / "employee-nip.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    return db_path


def test_nip_groups_format_and_global_sequence(nip_db):
    head_office = presensi._reserve_employee_nip("2026-07-21", "02")
    operational = presensi._reserve_employee_nip("2027-01-02", "03")

    assert head_office["nip"] == "26072102" + head_office["sequence_component"]
    assert head_office["employee_group_name"] == "Head Office"
    assert operational["nip"] == "27010203" + operational["sequence_component"]
    assert operational["employee_group_name"] == "Site / Branch"
    assert operational["sequence"] == head_office["sequence"] + 1
    assert len(head_office["sequence_component"]) == 5
    assert len(head_office["nip"]) == 13
    assert head_office["nip"].isdigit()
    assert head_office["nip"] != operational["nip"]


@pytest.mark.parametrize(
    ("join_date", "group_code", "error_code"),
    [
        ("", "02", "FIRST_JOIN_DATE_REQUIRED"),
        ("21-07-2026", "02", "FIRST_JOIN_DATE_INVALID"),
        ("2026-07-21", "", "EMPLOYEE_GROUP_REQUIRED"),
        ("2026-07-21", "99", "EMPLOYEE_GROUP_INVALID"),
    ],
)
def test_nip_generation_rejects_invalid_inputs(nip_db, join_date, group_code, error_code):
    with pytest.raises(ValueError, match=error_code):
        presensi._reserve_employee_nip(join_date, group_code)


def test_nip_sequence_is_concurrency_safe(nip_db):
    def generate(index):
        return presensi._reserve_employee_nip("2026-07-21", "02" if index % 2 else "03")["nip"]

    with ThreadPoolExecutor(max_workers=4) as executor:
        values = list(executor.map(generate, range(8)))

    assert len(values) == len(set(values)) == 8
    conn = sqlite3.connect(nip_db)
    try:
        sequences = [row[0] for row in conn.execute("SELECT sequence_value FROM employee_nip_reservations ORDER BY sequence_value")]
        assert sequences == list(range(min(sequences), max(sequences) + 1))
    finally:
        conn.close()


def test_employee_customer_scope_can_be_created_before_site_is_selected(monkeypatch):
    monkeypatch.setattr(
        presensi,
        "_get_tenant_by_id",
        lambda tenant_id: {"id": tenant_id, "organization_type": "OUTSOURCING"},
    )

    resolved, error = presensi._resolve_employee_workforce_scope_payload(
        1,
        {"workforce_scope": "customer", "site_id": None},
    )

    assert error is None
    assert resolved["tenant_id"] == 1
    assert resolved["site_id"] is None
    assert resolved["client_id"] is None


def test_created_employee_is_immediately_returned_in_tenant_list(nip_db):
    employee_id = presensi._create_employee(
        employee_number="MANUAL-LIST-001",
        name="Pegawai Daftar",
        email="pegawai-daftar@example.test",
        no_hp="081200000001",
        address="Jakarta",
        gender="male",
        status_nikah="single",
        is_active=0,
        tenant_id=1,
    )

    assert employee_id > 0
    listed = presensi._list_employees(tenant_id=1)
    assert any(row["id"] == employee_id for row in listed)

def test_employee_form_has_generator_without_touching_ktp_field():
    source = (ROOT / "templates/dashboard/partials/employee_create_form.html").read_text(encoding="utf-8")

    assert 'data-employee-nip-open' in source
    assert 'id="employee-nip" type="text" name="employee_number"' in source
    assert "form.addEventListener('invalid'" in source
    assert "control.closest('[data-employee-create-parent-panel]')" in source
    assert source.count('class="employee-required-mark"') == 7
    assert "data-employee-submit-alert" in source
    assert "Gagal submit. Lengkapi atau perbaiki:" in source
    assert "form.querySelectorAll(':invalid')" in source
    for field_id in (
        "employee-nip",
        "employee-name",
        "employee-email",
        "employee-phone",
        "employee-gender",
        "employee-marital-status",
        "employee-address",
    ):
        field = source.split(f'id="{field_id}"', 1)[1].split(">", 1)[0]
        assert " required" in field
    hire_date_field = source.split('id="employee-hire-date"', 1)[1].split("/>", 1)[0]
    assert " required" not in hire_date_field
    assert "Generate Nomor Induk Pegawai" in source
    assert 'data-employee-nip-first-join-date' in source
    groups = presensi._employee_nip_group_options()
    assert [(group["code"], group["name"]) for group in groups] == [
        ("02", "Head Office"),
        ("03", "Site / Branch"),
    ]
    assert "YYMMDDKKXXXXX" in source
    assert "fetch('/api/employees/nip/generate'" in source
    assert 'name="national_id_number"' in source
    assert ">Nomor KTP</label>" in source


def test_reserved_nip_assignment_sets_metadata_without_changing_ktp(nip_db):
    generated = presensi._reserve_employee_nip("2026-07-21", "03")
    conn = sqlite3.connect(nip_db)
    try:
        conn.execute(
            """
            INSERT INTO employees (
                id, nik, employee_number, name, email, no_hp, address, gender,
                status_nikah, is_active, created_at, ktp_number
            ) VALUES (9901, ?, ?, 'NIP Test', 'nip-test@example.test', '-', '-', '-', '-', 1,
                      '2026-07-21 00:00:00', '3174000000000001')
            """,
            (generated["nip"], generated["nip"]),
        )
        conn.commit()
    finally:
        conn.close()

    reservation = presensi._assign_employee_nip_reservation(9901, generated["nip"])
    assert reservation is not None
    conn = sqlite3.connect(nip_db)
    conn.row_factory = sqlite3.Row
    try:
        employee = conn.execute(
            "SELECT employee_number, first_join_date, employee_group_code, employee_sequence, ktp_number FROM employees WHERE id=9901"
        ).fetchone()
        assert dict(employee) == {
            "employee_number": generated["nip"],
            "first_join_date": "2026-07-21",
            "employee_group_code": "03",
            "employee_sequence": generated["sequence"],
            "ktp_number": "3174000000000001",
        }
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        conn.close()


def test_manual_nip_override_is_stronger_than_generated_reservation(nip_db):
    generated = presensi._reserve_employee_nip("2026-07-21", "02")
    manual_nip = "NIP-MANUAL-001"
    conn = sqlite3.connect(nip_db)
    try:
        conn.execute(
            """
            INSERT INTO employees (
                id, nik, employee_number, name, email, no_hp, address, gender,
                status_nikah, is_active, created_at
            ) VALUES (9902, ?, ?, 'Manual NIP', 'manual-nip@example.test', '-', '-', '-', '-', 1,
                      '2026-07-21 00:00:00')
            """,
            (manual_nip, manual_nip),
        )
        conn.commit()
    finally:
        conn.close()

    assert presensi._assign_employee_nip_reservation(9902, manual_nip) is None
    conn = sqlite3.connect(nip_db)
    conn.row_factory = sqlite3.Row
    try:
        employee = conn.execute(
            "SELECT employee_number, employee_sequence FROM employees WHERE id=9902"
        ).fetchone()
        reservation = conn.execute(
            "SELECT employee_id FROM employee_nip_reservations WHERE nip=?",
            (generated["nip"],),
        ).fetchone()
        assert employee["employee_number"] == manual_nip
        assert employee["employee_sequence"] is None
        assert reservation["employee_id"] is None
    finally:
        conn.close()
