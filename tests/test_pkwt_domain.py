import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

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
      CREATE TABLE employee_contracts(id INTEGER PRIMARY KEY AUTOINCREMENT,employee_id INTEGER NOT NULL,employment_id INTEGER,contract_number TEXT,contract_type TEXT,contract_status TEXT NOT NULL DEFAULT 'draft',start_date TEXT,end_date TEXT,document_id INTEGER,notes TEXT,is_active INTEGER DEFAULT 0,migration_source TEXT DEFAULT 'service',created_at TEXT NOT NULL,created_by_user_id INTEGER,updated_at TEXT,updated_by_user_id INTEGER,deleted_at TEXT,deleted_by INTEGER,delete_reason TEXT);
    """)
    conn.execute("INSERT INTO employees VALUES(1,'EMP-1','EMP-1','Budi','Budi','budi@example.test','Jl. Mawar','3201',7,NULL)")
    conn.execute("INSERT INTO users VALUES(10,'budi@example.test')")
    conn.execute("INSERT INTO clients VALUES(20,'Project A')")
    conn.execute("INSERT INTO sites VALUES(30,'Jakarta')")
    conn.execute("INSERT INTO assignments VALUES(40,1,10,20,30,'Guard','2026-01-01',NULL,'ACTIVE',NULL,7)")
    return conn


ACTOR = SimpleNamespace(id=99, email="hr@example.test")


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


def test_renew_keeps_history_and_creates_next_draft():
    conn = _db()
    first = pkwt.create_contract(conn, {"employee_id":1,"assignment_id":40,"contract_number":"PKWT-1","agreement_date":"2026-01-01","start_date":"2026-01-01","end_date":"2026-12-31"}, ACTOR)
    pkwt.activate(conn, first["id"], ACTOR)
    result = pkwt.decide(conn, first["id"], "renew", ACTOR, "Lanjut")
    assert result["decision_status"] == "RENEW"
    assert result["renewal_draft"]["contract_sequence"] == 2
    assert result["renewal_draft"]["renewed_from_contract_id"] == first["id"]
    renewal_id = result["renewal_draft"]["id"]
    pkwt.update_draft(conn, renewal_id, {"contract_number":"PKWT-2","agreement_date":"2026-12-01","start_date":"2027-01-01","end_date":"2027-12-31"}, ACTOR)
    assert pkwt.activate(conn, renewal_id, ACTOR)["contract_status"] == "ACTIVE"
    assert pkwt.get_contract(conn, first["id"])["contract_status"] == "RENEWED"


def test_h98_boundary_and_date_words():
    conn = _db(); today = date(2026, 7, 21)
    first = pkwt.create_contract(conn, {"employee_id":1,"assignment_id":40,"contract_number":"PKWT-1","agreement_date":"2026-01-01","start_date":"2026-01-01","end_date":(today+timedelta(days=98)).isoformat()}, ACTOR)
    pkwt.activate(conn, first["id"], ACTOR)
    result = pkwt.refresh_expiry(conn, today)
    assert result == {"changed": 1, "notifications_created": 1}
    assert pkwt.get_contract(conn, first["id"])["contract_status"] == "EXPIRING"
    assert pkwt.date_in_indonesian_words("2026-01-07") == "Tanggal Tujuh Bulan Januari Tahun Dua Ribu Dua Puluh Enam"


def test_reference_workbook_is_readable():
    rows = pkwt.parse_xlsx_rows("/Users/ariefda/Downloads/pkwt.xlsx")
    assert rows[0]["nik"] == "2601070301222"
    assert rows[0]["contract_number"] == "070126"
