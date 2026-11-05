import sqlite3
import sys
import zipfile
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from xml.sax.saxutils import escape

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services import pkwt


def _db():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript("""
      CREATE TABLE employees(id INTEGER PRIMARY KEY,nik TEXT,employee_number TEXT,full_name TEXT,name TEXT,email TEXT,address TEXT,ktp_number TEXT,tenant_id INTEGER,deleted_at TEXT);
      CREATE TABLE employee_personal_profiles(employee_id INTEGER,national_id_number TEXT,deleted_at TEXT);
      CREATE TABLE employee_addresses(employee_id INTEGER,address_line TEXT,is_primary INTEGER,deleted_at TEXT);
      CREATE TABLE users(id INTEGER PRIMARY KEY,email TEXT);
      CREATE TABLE clients(id INTEGER PRIMARY KEY,name TEXT);
      CREATE TABLE sites(id INTEGER PRIMARY KEY,name TEXT);
      CREATE TABLE assignments(id INTEGER PRIMARY KEY,employee_id INTEGER,employee_user_id INTEGER,client_id INTEGER,site_id INTEGER,job_title TEXT,start_date TEXT,end_date TEXT,status TEXT,archived_at TEXT,tenant_id INTEGER);
      CREATE TABLE employee_employment_periods(id INTEGER PRIMARY KEY,employee_id INTEGER,start_date TEXT,end_date TEXT,status TEXT,deleted_at TEXT);
      CREATE TABLE employee_contracts(id INTEGER PRIMARY KEY AUTOINCREMENT,employee_id INTEGER NOT NULL,employment_id INTEGER,contract_number TEXT,contract_type TEXT,contract_status TEXT NOT NULL DEFAULT 'draft',start_date TEXT,end_date TEXT,document_id INTEGER,notes TEXT,is_active INTEGER DEFAULT 0,migration_source TEXT DEFAULT 'service',created_at TEXT NOT NULL,created_by_user_id INTEGER,updated_at TEXT,updated_by_user_id INTEGER,deleted_at TEXT,deleted_by INTEGER,delete_reason TEXT);
    """)
    conn.execute("INSERT INTO employees VALUES(1,'EMP-1','EMP-1','Budi','Budi','budi@example.test','Jl. Mawar','3201',7,NULL)")
    conn.execute("INSERT INTO users VALUES(10,'budi@example.test')")
    conn.execute("INSERT INTO clients VALUES(20,'Project A')")
    conn.execute("INSERT INTO sites VALUES(30,'Jakarta')")
    conn.execute("INSERT INTO assignments VALUES(40,1,10,20,30,'Guard','2026-01-01',NULL,'ACTIVE',NULL,7)")
    conn.execute("INSERT INTO employee_employment_periods VALUES(50,1,'2026-01-01',NULL,'ACTIVE',NULL)")
    return conn


ACTOR = SimpleNamespace(id=99, email="hr@example.test")


def _write_reference_workbook(path: Path) -> None:
    columns = {
        "B": "nik",
        "C": "name",
        "D": "project",
        "E": "position",
        "F": "start_date",
        "H": "end_date",
        "J": "address",
        "K": "agreement_date",
        "L": "contract_sequence",
        "M": "contract_number",
        "N": "status",
        "O": "id_card_number",
        "P": "placement",
    }
    sample = {
        "B": "EMP-TEST-001",
        "C": "Test Employee",
        "D": "Test Project",
        "E": "Test Position",
        "F": "2026-01-01",
        "H": "2026-12-31",
        "J": "Test Address",
        "K": "2025-12-20",
        "L": "1",
        "M": "PKWT-TEST-001",
        "N": "ACTIVE",
        "O": "ID-TEST-001",
        "P": "Test Site",
    }
    shared = list(columns.values()) + list(sample.values())
    shared_xml = "".join(f"<si><t>{escape(value)}</t></si>" for value in shared)
    header_cells = "".join(
        f'<c r="{column}1" t="s"><v>{index}</v></c>'
        for index, column in enumerate(columns)
    )
    data_offset = len(columns)
    data_cells = "".join(
        f'<c r="{column}2" t="s"><v>{data_offset + index}</v></c>'
        for index, column in enumerate(sample)
    )
    namespace = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "xl/sharedStrings.xml",
            f'<?xml version="1.0" encoding="UTF-8"?><sst xmlns="{namespace}" count="{len(shared)}" uniqueCount="{len(shared)}">{shared_xml}</sst>',
        )
        archive.writestr(
            "xl/worksheets/sheet1.xml",
            f'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="{namespace}"><sheetData><row r="1">{header_cells}</row><row r="2">{data_cells}</row></sheetData></worksheet>',
        )


def test_create_activate_and_single_active_constraint():
    conn = _db()
    first = pkwt.create_contract(conn, {"employee_id":1,"assignment_id":40,"contract_number":"PKWT-1","agreement_date":"2026-01-01","start_date":"2026-01-01","end_date":"2026-12-31"}, ACTOR)
    assert first["contract_sequence"] == 1
    active = pkwt.activate(conn, first["id"], ACTOR)
    assert active["contract_status"] == "ACTIVE"
    second = pkwt.create_contract(conn, {"employee_id":1,"assignment_id":40,"contract_number":"PKWT-2","agreement_date":"2027-01-01","start_date":"2027-01-01","end_date":"2027-12-31"}, ACTOR)
    assert second["contract_sequence"] == 2
    with pytest.raises(pkwt.PKWTError, match="ACTIVE_CONTRACT_ALREADY_EXISTS"):
        pkwt.activate(conn, second["id"], ACTOR)


def test_pkwt_operational_location_contract_uses_site_for_every_alias():
    conn = _db()
    item = pkwt.create_contract(
        conn,
        {
            "employee_id": 1,
            "assignment_id": 40,
            "contract_number": "PKWT-LOCATION-1",
            "agreement_date": "2026-01-01",
            "start_date": "2026-01-01",
            "end_date": "2026-12-31",
        },
        ACTOR,
    )

    assignment = item["assignment"]
    assert assignment["client"] == "Project A"
    assert assignment["site_id"] == 30
    assert assignment["site"] == "Jakarta"
    assert assignment["branch"] == assignment["project"] == assignment["placement"] == "Jakarta"
    assert assignment["location_contract"] == {
        "version": "site-branch-project.v1",
        "canonical_field": "site_id",
        "canonical_label": "Site",
        "aliases": ["branch", "project", "placement"],
    }

    context = pkwt.document_context(conn, item["id"])
    assert context["assignment"] == assignment


def test_active_pkwt_can_be_edited_and_ended_but_not_deleted():
    conn = _db()
    first = pkwt.create_contract(conn, {"employee_id":1,"assignment_id":40,"contract_number":"PKWT-1","agreement_date":"2026-01-01","start_date":"2026-01-01","end_date":"2026-12-31"}, ACTOR)
    pkwt.activate(conn, first["id"], ACTOR)
    updated = pkwt.update_draft(conn, first["id"], {"end_date":"2027-12-31"}, ACTOR)
    assert updated["contract_status"] == "ACTIVE"
    assert updated["end_date"] == "2027-12-31"
    with pytest.raises(pkwt.PKWTError, match="PKWT_DELETE_DRAFT_ONLY"):
        pkwt.delete_draft(conn, first["id"], ACTOR)
    ended = pkwt.terminate(conn, first["id"], ACTOR, "Kontrak berakhir")
    assert ended["contract_status"] == "ENDED"
    with pytest.raises(pkwt.PKWTError, match="PKWT_EDIT_NOT_ALLOWED"):
        pkwt.update_draft(conn, first["id"], {"notes":"Tidak dapat diedit lagi"}, ACTOR)


def test_pkwt_list_counts_every_status_and_unique_duration_in_site_scope():
    conn = _db()
    conn.execute("INSERT INTO sites VALUES(31,'Bandung')")
    conn.execute("INSERT INTO assignments VALUES(41,1,10,20,31,'Guard','2026-01-01',NULL,'ACTIVE',NULL,7)")
    first = pkwt.create_contract(
        conn,
        {"employee_id": 1, "assignment_id": 40, "contract_number": "PKWT-HISTORY-1", "agreement_date": "2026-01-01", "start_date": "2026-01-01", "end_date": "2026-06-30"},
        ACTOR,
    )
    second = pkwt.create_contract(
        conn,
        {"employee_id": 1, "assignment_id": 40, "contract_number": "PKWT-HISTORY-2", "agreement_date": "2026-06-01", "start_date": "2026-06-01", "end_date": "2026-12-31"},
        ACTOR,
    )
    other_site = pkwt.create_contract(
        conn,
        {"employee_id": 1, "assignment_id": 41, "contract_number": "PKWT-HISTORY-3", "agreement_date": "2026-01-01", "start_date": "2026-01-01", "end_date": "2026-02-28"},
        ACTOR,
    )
    draft = pkwt.create_contract(
        conn,
        {"employee_id": 1, "assignment_id": 40, "contract_number": "PKWT-HISTORY-DRAFT", "agreement_date": "2026-12-20", "start_date": "2026-12-20", "end_date": "2026-12-31"},
        ACTOR,
    )
    cancelled = pkwt.create_contract(
        conn,
        {"employee_id": 1, "assignment_id": 40, "contract_number": "PKWT-HISTORY-CANCELLED", "agreement_date": "2026-01-01", "start_date": "2026-01-01", "end_date": "2026-12-31"},
        ACTOR,
    )
    conn.execute("UPDATE employee_contracts SET contract_status='RENEWED' WHERE id=?", (first["id"],))
    conn.execute("UPDATE employee_contracts SET contract_status='EXPIRED' WHERE id IN (?,?)", (second["id"], other_site["id"]))
    conn.execute("UPDATE employee_contracts SET contract_status='CANCELLED' WHERE id=?", (cancelled["id"],))

    site_items = pkwt.list_contracts(conn, employee_id=1, tenant_id=7, site_id=30)
    tenant_items = pkwt.list_contracts(conn, employee_id=1, tenant_id=7)
    site_summary = site_items[0]["employee_pkwt_history"]
    tenant_summary = tenant_items[0]["employee_pkwt_history"]

    assert site_summary == {"contract_count": 4, "duration_days": 365, "duration_label": "~ 1 thn"}
    assert tenant_summary["contract_count"] == 5
    assert tenant_summary["duration_days"] == 365
    assert draft["contract_status"] == "DRAFT"


def test_pkwt_history_resets_for_each_employment_period_and_counts_incomplete_draft():
    conn = _db()
    conn.execute("UPDATE employee_employment_periods SET end_date='2026-12-31', status='ENDED' WHERE id=50")
    conn.execute("INSERT INTO employee_employment_periods VALUES(51,1,'2027-01-01',NULL,'ACTIVE',NULL)")
    old_contract = pkwt.create_contract(
        conn,
        {"employee_id": 1, "assignment_id": 40, "contract_number": "PKWT-OLD-PERIOD", "agreement_date": "2025-12-20", "start_date": "2026-01-01", "end_date": "2026-12-31"},
        ACTOR,
    )
    pkwt.activate(conn, old_contract["id"], ACTOR)
    pkwt.terminate(conn, old_contract["id"], ACTOR, "Akhir periode kontrak")
    new_contract = pkwt.create_contract(
        conn,
        {"employee_id": 1, "assignment_id": 40, "contract_number": "PKWT-NEW-PERIOD", "agreement_date": "2026-12-20", "start_date": "2027-01-01", "end_date": "2027-12-31"},
        ACTOR,
    )
    pkwt.activate(conn, new_contract["id"], ACTOR)
    pkwt.create_contract(
        conn,
        {"employee_id": 1, "assignment_id": 40, "contract_number": "PKWT-NEW-DRAFT", "agreement_date": "2027-06-01"},
        ACTOR,
    )

    items = pkwt.list_contracts(conn, employee_id=1, tenant_id=7, site_id=30)
    by_number = {item["contract_number"]: item["employee_pkwt_history"] for item in items}

    assert by_number["PKWT-OLD-PERIOD"] == {"contract_count": 1, "duration_days": 365, "duration_label": "~ 1 thn"}
    assert by_number["PKWT-NEW-PERIOD"] == {"contract_count": 2, "duration_days": 365, "duration_label": "~ 1 thn"}
    assert by_number["PKWT-NEW-DRAFT"] == by_number["PKWT-NEW-PERIOD"]


def test_h98_boundary_and_date_words():
    conn = _db(); today = date(2026, 7, 21)
    first = pkwt.create_contract(conn, {"employee_id":1,"assignment_id":40,"contract_number":"PKWT-1","agreement_date":"2026-01-01","start_date":"2026-01-01","end_date":(today+timedelta(days=98)).isoformat()}, ACTOR)
    pkwt.activate(conn, first["id"], ACTOR)
    result = pkwt.refresh_expiry(conn, today)
    assert result == {"changed": 1, "notifications_created": 1}
    assert pkwt.get_contract(conn, first["id"])["contract_status"] == "EXPIRING"
    assert pkwt.date_in_indonesian_words("2026-01-07") == "Tanggal Tujuh Bulan Januari Tahun Dua Ribu Dua Puluh Enam"


def test_reference_workbook_is_readable(tmp_path):
    workbook = tmp_path / "pkwt-reference.xlsx"
    _write_reference_workbook(workbook)

    rows = pkwt.parse_xlsx_rows(str(workbook))

    assert rows == [
        {
            "nik": "EMP-TEST-001",
            "name": "Test Employee",
            "project": "Test Project",
            "position": "Test Position",
            "start_date": "2026-01-01",
            "end_date": "2026-12-31",
            "address": "Test Address",
            "agreement_date": "2025-12-20",
            "contract_sequence": "1",
            "contract_number": "PKWT-TEST-001",
            "status": "ACTIVE",
            "id_card_number": "ID-TEST-001",
            "placement": "Test Site",
        }
    ]


def test_pkwt_assignment_identity_never_falls_back_to_matching_email():
    conn = _db()
    conn.execute("INSERT INTO employees VALUES(2,'EMP-2','EMP-2','Sari','Sari','sari@example.test','Jl. Melati','3202',7,NULL)")
    conn.execute("UPDATE assignments SET employee_id=2 WHERE id=40")

    with pytest.raises(pkwt.PKWTError, match="ASSIGNMENT_EMPLOYEE_MISMATCH"):
        pkwt.create_contract(
            conn,
            {
                "employee_id": 1,
                "assignment_id": 40,
                "start_date": "2026-01-01",
                "end_date": "2026-12-31",
            },
            ACTOR,
        )


@pytest.mark.parametrize(
    ("assignment_start", "assignment_end", "contract_start", "contract_end"),
    [
        ("2026-02-01", None, "2026-01-01", "2026-12-31"),
        ("2026-01-01", "2026-11-30", "2026-01-01", "2026-12-31"),
    ],
)
def test_pkwt_contract_dates_are_independent_of_assignment_dates(
    assignment_start, assignment_end, contract_start, contract_end
):
    conn = _db()
    conn.execute(
        "UPDATE assignments SET start_date=?, end_date=? WHERE id=40",
        (assignment_start, assignment_end),
    )

    contract = pkwt.create_contract(
        conn,
        {"employee_id": 1, "assignment_id": 40, "start_date": contract_start, "end_date": contract_end},
        ACTOR,
    )
    assert contract["start_date"] == contract_start
    assert contract["end_date"] == contract_end


def test_pkwt_contract_dates_do_not_require_employment_period_containment():
    conn = _db()
    conn.execute(
        "UPDATE employee_employment_periods SET end_date='2026-06-30' WHERE id=50"
    )

    contract = pkwt.create_contract(
        conn,
        {"employee_id": 1, "assignment_id": 40, "start_date": "2026-01-01", "end_date": "2026-12-31"},
        ACTOR,
    )
    assert contract["contract_status"] == "DRAFT"


def test_pkwt_draft_period_is_allowed_when_employee_has_no_period_rows():
    conn = _db()
    conn.execute("DELETE FROM employee_employment_periods WHERE employee_id=1")

    contract = pkwt.create_contract(
        conn,
        {
            "employee_id": 1,
            "assignment_id": 40,
            "contract_number": "PKWT-NO-PERIOD-001",
            "agreement_date": "2026-08-20",
            "start_date": "2026-09-01",
            "end_date": "2026-12-31",
        },
        ACTOR,
    )

    assert contract["contract_status"] == "DRAFT"
    assert contract["start_date"] == "2026-09-01"
    assert contract["end_date"] == "2026-12-31"


def test_pkwt_draft_period_uses_its_own_dates_without_assignment_or_employment_period():
    conn = _db()
    conn.execute("DELETE FROM employee_employment_periods WHERE employee_id=1")

    contract = pkwt.create_contract(
        conn,
        {"employee_id": 1, "assignment_id": 40, "start_date": "2025-12-31", "end_date": "2026-12-31"},
        ACTOR,
    )
    assert contract["contract_status"] == "DRAFT"


def test_pkwt_activation_uses_pkwt_dates_without_assignment_or_employment_period():
    conn = _db()
    conn.execute("DELETE FROM employee_employment_periods WHERE employee_id=1")
    conn.execute("UPDATE assignments SET start_date='2026-10-01', end_date='2026-10-31' WHERE id=40")
    draft = pkwt.create_contract(
        conn,
        {
            "employee_id": 1,
            "assignment_id": 40,
            "contract_number": "PKWT-NO-PERIOD-ACTIVATE-001",
            "agreement_date": "2025-08-20",
            "start_date": "2025-09-01",
            "end_date": "2025-12-31",
        },
        ACTOR,
    )

    activated = pkwt.activate(conn, draft["id"], ACTOR)
    assert activated["contract_status"] == "ACTIVE"


def test_draft_contract_counts_but_does_not_add_to_duration():
    conn = _db()
    draft = pkwt.create_contract(
        conn,
        {"employee_id":1,"assignment_id":40,"contract_number":"PKWT-DRAFT-NO-DURATION","agreement_date":"2026-01-01","start_date":"2026-01-01","end_date":"2026-12-31"},
        ACTOR,
    )
    summary = pkwt.list_contracts(conn, employee_id=1, tenant_id=7, site_id=30)[0]["employee_pkwt_history"]

    assert draft["contract_status"] == "DRAFT"
    assert summary == {"contract_count":1,"duration_days":0,"duration_label":"0 hari"}


def test_draft_delete_removes_contract_and_audit_trail():
    conn = _db()
    draft = pkwt.create_contract(conn, {"employee_id":1,"assignment_id":40,"contract_number":"PKWT-DELETE-DRAFT"}, ACTOR)

    result = pkwt.delete_draft(conn, draft["id"], ACTOR)

    assert result["id"] == draft["id"]
    assert conn.execute("SELECT 1 FROM employee_contracts WHERE id=?", (draft["id"],)).fetchone() is None
    assert conn.execute("SELECT 1 FROM pkwt_audit_trails WHERE contract_id=?", (draft["id"],)).fetchone() is None


def test_editing_contract_dates_invalidates_previous_pdf_snapshot():
    conn = _db()
    draft = pkwt.create_contract(
        conn,
        {"employee_id":1,"assignment_id":40,"contract_number":"PKWT-DOCUMENT-EDIT","agreement_date":"2026-01-01","start_date":"2026-01-01","end_date":"2026-12-31"},
        ACTOR,
    )
    pkwt.mark_document_generated(conn, draft["id"], ACTOR, "generated_documents/pkwt/test.pdf", {"contract_number":"PKWT-DOCUMENT-EDIT"})

    updated = pkwt.update_draft(conn, draft["id"], {"end_date":"2026-11-30"}, ACTOR)

    assert updated["document_status"] == "NOT_GENERATED"
    assert updated["document_path"] is None
    assert updated["document_snapshot_json"] is None
    assert updated["obsolete_document_path"] == "generated_documents/pkwt/test.pdf"


def test_renewal_and_stop_decisions_are_not_available_for_active_contracts():
    conn = _db()
    contract = pkwt.create_contract(conn, {"employee_id":1,"assignment_id":40,"contract_number":"PKWT-NO-RENEW","agreement_date":"2026-01-01","start_date":"2026-01-01","end_date":"2026-12-31"}, ACTOR)
    pkwt.activate(conn, contract["id"], ACTOR)

    with pytest.raises(pkwt.PKWTError, match="CONTRACT_TRANSITION_NOT_ALLOWED"):
        pkwt.decide(conn, contract["id"], "RENEW", ACTOR)
    with pytest.raises(pkwt.PKWTError, match="CONTRACT_TRANSITION_NOT_ALLOWED"):
        pkwt.decide(conn, contract["id"], "STOP", ACTOR)


def test_historical_pkwt_remains_readable_after_assignment_ends():
    conn = _db()
    created = pkwt.create_contract(
        conn,
        {
            "employee_id": 1,
            "assignment_id": 40,
            "contract_number": "PKWT-HISTORY",
            "agreement_date": "2026-01-01",
            "start_date": "2026-01-01",
            "end_date": "2026-12-31",
        },
        ACTOR,
    )
    conn.execute(
        "UPDATE assignments SET status='ENDED', end_date='2026-12-31' WHERE id=40"
    )

    assert pkwt.get_contract(conn, created["id"])["assignment"]["id"] == 40


def test_pkwt_legal_identity_does_not_require_user_account():
    conn = _db()
    conn.execute("UPDATE assignments SET employee_user_id=NULL WHERE id=40")

    created = pkwt.create_contract(
        conn,
        {
            "employee_id": 1,
            "assignment_id": 40,
            "contract_number": "PKWT-NO-ACCOUNT",
            "agreement_date": "2026-01-01",
            "start_date": "2026-01-01",
            "end_date": "2026-12-31",
        },
        ACTOR,
    )

    assert created["employee_id"] == 1
    assert created["assignment_id"] == 40
