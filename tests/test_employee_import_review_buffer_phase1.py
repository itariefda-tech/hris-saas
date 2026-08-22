from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3

import pytest

from services.employee import (
    CandidateChildDraft,
    EmployeeImportBufferConflict,
    EmployeeImportBufferService,
    EmployeeImportCandidateDraft,
    EmployeeServiceForbidden,
    EmployeeServiceNotFound,
    ensure_employee_import_phase4_schema,
    ensure_employee_import_review_buffer_schema,
)


NOW = datetime(2026, 8, 22, 4, 0, tzinfo=timezone.utc)
BATCH_1 = "buffer_batch_tenant_1_0001"
BATCH_2 = "buffer_batch_tenant_2_0001"
ACTOR_1 = {
    "id": 101,
    "role": "admin",
    "tenant_id": 1,
    "permissions": {"manage_employees_add": True},
}
ACTOR_2 = {
    "id": 202,
    "role": "admin",
    "tenant_id": 2,
    "permissions": {"manage_employees_add": True},
}


@pytest.fixture()
def buffer_db():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("CREATE TABLE employees(id INTEGER PRIMARY KEY)")
    ensure_employee_import_phase4_schema(conn)
    for batch_id, tenant_id, actor_id in ((BATCH_1, 1, 101), (BATCH_2, 2, 202)):
        conn.execute(
            """INSERT INTO employee_import_batches(
                   batch_id,tenant_id,actor_user_id,status,original_filename,storage_key,
                   file_sha256,file_size,created_at,updated_at,expires_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
            (
                batch_id, tenant_id, actor_id, "READY", "employees.xlsx",
                f"{tenant_id}/{batch_id}.xlsx", str(tenant_id) * 64, 1024,
                "2026-08-22T04:00:00Z", "2026-08-22T04:00:00Z", "2026-08-23T04:00:00Z",
            ),
        )
    conn.commit()
    yield conn
    conn.close()


def _draft(number: str, row: int, *, status: str = "NEEDS_REVIEW", errors: int = 0):
    return EmployeeImportCandidateDraft(
        source_row_number=row,
        employee_number=number,
        full_name="  Nama Kandidat  ",
        join_date=date(2026, 1, row),
        payload={
            "employee_number": number,
            "full_name": "Nama Kandidat",
            "work_email": f"{number.lower()}@example.test",
            "primary_phone": f"081200000{row:03d}",
        },
        children=(CandidateChildDraft(
            sheet_name="Addresses",
            source_row_number=row,
            payload={"employee_number": number, "address_line": "Data sensitif"},
        ),),
        warning_count=1,
        error_count=errors,
        status=status,
    )


def test_buffer_schema_is_idempotent_and_has_tenant_scoped_foreign_keys(buffer_db):
    ensure_employee_import_review_buffer_schema(buffer_db)
    ensure_employee_import_review_buffer_schema(buffer_db)

    tables = {
        row[0] for row in buffer_db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'employee_import_candidate%'"
        ).fetchall()
    }
    assert tables == {
        "employee_import_candidates",
        "employee_import_candidate_children",
        "employee_import_candidate_events",
    }
    assert buffer_db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='employee_import_batch_events'"
    ).fetchone() is not None
    assert buffer_db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_review_buffer_migration_rehearsal_is_additive_on_disposable_database():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("CREATE TABLE employees(id INTEGER PRIMARY KEY)")
    conn.executescript(Path("migrations/20260814_employee_import_phase4.sql").read_text(encoding="utf-8"))
    conn.executescript(Path("migrations/20260822_employee_import_review_buffer.sql").read_text(encoding="utf-8"))

    batch_columns = {row[1] for row in conn.execute("PRAGMA table_info(employee_import_batches)")}
    assert {"review_status", "buffered_at", "buffer_expires_at"} <= batch_columns
    candidate_columns = {row[1] for row in conn.execute("PRAGMA table_info(employee_import_candidates)")}
    assert {
        "display_name", "failure_code", "failure_message", "employee_id", "payload_purged_at",
    } <= candidate_columns
    assert conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='employee_import_batch_events'"
    ).fetchone() is not None
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    assert conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == 0
    conn.close()


def test_stage_candidates_persists_private_payload_and_safe_review_projection(buffer_db):
    service = EmployeeImportBufferService(buffer_db, clock=lambda: NOW)
    result = service.stage_batch_candidates(
        ACTOR_1,
        tenant_id=1,
        batch_id=BATCH_1,
        candidates=[_draft("BUF-001", 2), _draft("BUF-002", 3, status="BLOCKED", errors=1)],
    )

    assert result["candidate_count"] == 2
    candidates = service.list_candidates(ACTOR_1, tenant_id=1, batch_id=BATCH_1)
    assert candidates["total"] == 2
    assert candidates["batch_ids"] == [BATCH_1]
    assert [item["status"] for item in candidates["items"]] == ["NEEDS_REVIEW", "BLOCKED"]
    assert "payload_json" not in candidates["items"][0]
    stored = buffer_db.execute(
        "SELECT payload_json,expires_at FROM employee_import_candidates WHERE tenant_id=1 AND employee_number='BUF-001'"
    ).fetchone()
    assert json.loads(stored["payload_json"])["work_email"] == "buf-001@example.test"
    assert stored["expires_at"] == "2026-09-21T04:00:00Z"
    assert buffer_db.execute(
        "SELECT COUNT(*) FROM employee_import_candidate_children WHERE tenant_id=1 AND batch_id=?", (BATCH_1,)
    ).fetchone()[0] == 2
    assert buffer_db.execute(
        "SELECT COUNT(*) FROM employee_import_candidate_events WHERE tenant_id=1 AND action='CANDIDATE_STAGED'"
    ).fetchone()[0] == 2
    assert buffer_db.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == 0


def test_retention_cleanup_purges_private_payload_but_preserves_audit_metadata(buffer_db):
    service = EmployeeImportBufferService(buffer_db, clock=lambda: NOW)
    staged = service.stage_batch_candidates(
        ACTOR_1, tenant_id=1, batch_id=BATCH_1, candidates=[_draft("BUF-RETENTION", 2)]
    )
    candidate_id = staged["candidates"][0]["candidate_id"]

    assert service.cleanup_expired_payloads(now=NOW + timedelta(days=29)) == 0
    assert service.cleanup_expired_payloads(now=NOW + timedelta(days=31)) == 1
    assert service.cleanup_expired_payloads(now=NOW + timedelta(days=32)) == 0

    row = buffer_db.execute(
        """SELECT employee_number,status,payload_json,payload_purged_at
             FROM employee_import_candidates WHERE candidate_id=?""", (candidate_id,),
    ).fetchone()
    assert (row["employee_number"], row["status"], row["payload_json"]) == (
        "BUF-RETENTION", "NEEDS_REVIEW", "{}",
    )
    assert row["payload_purged_at"] == "2026-09-22T04:00:00Z"
    assert buffer_db.execute(
        "SELECT COUNT(*) FROM employee_import_candidate_children WHERE candidate_id=?", (candidate_id,),
    ).fetchone()[0] == 0
    assert buffer_db.execute(
        """SELECT COUNT(*) FROM employee_import_candidate_events
             WHERE candidate_id=? AND action='CANDIDATE_PAYLOAD_PURGED'""", (candidate_id,),
    ).fetchone()[0] == 1
    listed = service.list_candidates(ACTOR_1, tenant_id=1, batch_id=BATCH_1)
    assert listed["items"][0]["expired"] is True


def test_buffer_cross_tenant_access_is_denied_and_listing_never_leaks(buffer_db):
    service = EmployeeImportBufferService(buffer_db, clock=lambda: NOW)
    service.stage_batch_candidates(
        ACTOR_1, tenant_id=1, batch_id=BATCH_1, candidates=[_draft("BUF-003", 2)]
    )

    with pytest.raises(EmployeeServiceForbidden):
        service.list_candidates(ACTOR_1, tenant_id=2, batch_id=BATCH_2)
    assert service.list_candidates(ACTOR_2, tenant_id=2, batch_id=BATCH_2)["total"] == 0
    with pytest.raises(EmployeeServiceNotFound):
        service.discard_batch(ACTOR_2, tenant_id=2, batch_id=BATCH_1)
    assert service.list_candidates(ACTOR_1, tenant_id=1, batch_id=BATCH_1)["total"] == 1


def test_bulk_reject_is_atomic_audited_and_cannot_reject_imported_candidate(buffer_db):
    service = EmployeeImportBufferService(buffer_db, clock=lambda: NOW)
    staged = service.stage_batch_candidates(
        ACTOR_1,
        tenant_id=1,
        batch_id=BATCH_1,
        candidates=[_draft("BUF-004", 2), _draft("BUF-005", 3, status="BLOCKED", errors=1)],
    )
    ids = [item["candidate_id"] for item in staged["candidates"]]
    rejected = service.reject_candidates(
        ACTOR_1, tenant_id=1, candidate_ids=ids, reason="Tidak digunakan pada batch final"
    )
    assert rejected["rejected_count"] == 2
    rows = buffer_db.execute(
        "SELECT status,rejection_reason,review_version FROM employee_import_candidates WHERE tenant_id=1 ORDER BY source_row_number"
    ).fetchall()
    assert [(row["status"], row["review_version"]) for row in rows] == [("REJECTED", 2), ("REJECTED", 2)]
    assert all(row["rejection_reason"] == "Tidak digunakan pada batch final" for row in rows)
    assert buffer_db.execute(
        "SELECT COUNT(*) FROM employee_import_candidate_events WHERE action='CANDIDATE_REJECTED'"
    ).fetchone()[0] == 2

    with pytest.raises(EmployeeImportBufferConflict):
        service.reject_candidates(
            ACTOR_1, tenant_id=1, candidate_ids=[ids[0]], reason="Tidak boleh dua kali"
        )
    assert buffer_db.execute(
        "SELECT status FROM employee_import_candidates WHERE candidate_id=?", (ids[0],)
    ).fetchone()[0] == "REJECTED"


def test_discard_batch_removes_unpromoted_buffer_private_file_and_keeps_tombstone(buffer_db, tmp_path):
    storage_root = tmp_path / "private"
    stored_file = storage_root / "1" / f"{BATCH_1}.xlsx"
    stored_file.parent.mkdir(parents=True)
    stored_file.write_bytes(b"private workbook")
    service = EmployeeImportBufferService(buffer_db, clock=lambda: NOW, storage_root=storage_root)
    service.stage_batch_candidates(
        ACTOR_1,
        tenant_id=1,
        batch_id=BATCH_1,
        candidates=[_draft("BUF-DISCARD-1", 2), _draft("BUF-DISCARD-2", 3, status="BLOCKED", errors=1)],
    )
    buffer_db.execute(
        """INSERT INTO employee_import_issues(
               tenant_id,batch_id,severity,code,safe_message,created_at)
           VALUES(1,?,'warning','DISCARD_TEST','Safe warning','2026-08-22T04:00:00Z')""",
        (BATCH_1,),
    )
    buffer_db.commit()

    result = service.discard_batch(ACTOR_1, tenant_id=1, batch_id=BATCH_1)

    assert result == {
        "batch_id": BATCH_1,
        "discarded_count": 2,
        "status_counts": {"BLOCKED": 1, "NEEDS_REVIEW": 1},
        "review_status": "DISCARDED",
        "already_discarded": False,
        "file_deleted": True,
    }
    assert not stored_file.exists()
    for table in (
        "employee_import_candidates", "employee_import_candidate_children",
        "employee_import_candidate_events", "employee_import_issues",
    ):
        assert buffer_db.execute(
            f"SELECT COUNT(*) FROM {table} WHERE tenant_id=1 AND batch_id=?", (BATCH_1,)
        ).fetchone()[0] == 0
    batch = buffer_db.execute(
        """SELECT review_status,preview_json,employee_count,child_count,issue_count,
                  error_count,warning_count,file_cleaned_at
             FROM employee_import_batches WHERE tenant_id=1 AND batch_id=?""",
        (BATCH_1,),
    ).fetchone()
    assert tuple(batch) == ("DISCARDED", "[]", 0, 0, 0, 0, 0, "2026-08-22T04:00:00Z")
    event = buffer_db.execute(
        """SELECT action,actor_user_id,safe_details_json FROM employee_import_batch_events
             WHERE tenant_id=1 AND batch_id=?""",
        (BATCH_1,),
    ).fetchone()
    assert (event["action"], event["actor_user_id"]) == ("REVIEW_BUFFER_DISCARDED", 101)
    assert json.loads(event["safe_details_json"])["candidate_count"] == 2
    assert buffer_db.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == 0

    replay = service.discard_batch(ACTOR_1, tenant_id=1, batch_id=BATCH_1)
    assert replay["already_discarded"] is True and replay["discarded_count"] == 0
    assert buffer_db.execute(
        "SELECT COUNT(*) FROM employee_import_batch_events WHERE tenant_id=1 AND batch_id=?",
        (BATCH_1,),
    ).fetchone()[0] == 1


def test_discard_batch_refuses_imported_candidate_without_deleting_anything(buffer_db, tmp_path):
    service = EmployeeImportBufferService(buffer_db, clock=lambda: NOW, storage_root=tmp_path / "private")
    staged = service.stage_batch_candidates(
        ACTOR_1, tenant_id=1, batch_id=BATCH_1, candidates=[_draft("BUF-IMPORTED", 2)]
    )
    candidate_id = staged["candidates"][0]["candidate_id"]
    buffer_db.execute("INSERT INTO employees(id) VALUES(901)")
    buffer_db.execute(
        "UPDATE employee_import_candidates SET status='IMPORTED',employee_id=901 WHERE candidate_id=?",
        (candidate_id,),
    )
    buffer_db.commit()

    with pytest.raises(EmployeeImportBufferConflict):
        service.discard_batch(ACTOR_1, tenant_id=1, batch_id=BATCH_1)

    assert buffer_db.execute(
        "SELECT status FROM employee_import_candidates WHERE candidate_id=?", (candidate_id,)
    ).fetchone()[0] == "IMPORTED"
    assert buffer_db.execute(
        "SELECT review_status FROM employee_import_batches WHERE batch_id=?", (BATCH_1,)
    ).fetchone()[0] == "STAGED"
    assert buffer_db.execute(
        "SELECT COUNT(*) FROM employee_import_batch_events WHERE batch_id=?", (BATCH_1,)
    ).fetchone()[0] == 0
