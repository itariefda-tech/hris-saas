import json
from pathlib import Path

import pytest
from werkzeug.datastructures import MultiDict

import app as presensi
from tests.test_shift_employee_canonical_r1b import r1b_db


WORK_MODE_POLICY_ID = 1
WORK_MODE_KEY = "ONSITE"


def _actor():
    return presensi.User(
        id=99900,
        email="r1g.hr@test.local",
        role="hr_superadmin",
        name="R1G HR",
        tenant_id=91000,
        tier="enterprise",
    )


def _form(*employee_ids, date_from="2026-09-01", date_to="2026-09-02"):
    values = [
        ("employee_ids", str(employee_id))
        for employee_id in employee_ids
    ]
    values.extend(
        [
            ("date_from", date_from),
            ("date_to", date_to),
            ("shift_pattern_ids", "91500"),
            ("shift_pattern_ids", "91501"),
            ("work_mode_policy_id", str(WORK_MODE_POLICY_ID)),
            ("status", "scheduled"),
            ("notes", "R1G canonical bulk"),
        ]
    )
    return MultiDict(values)


def test_r1g_dry_run_then_apply_creates_individual_employee_date_rows(r1b_db):
    dry_run = presensi._shift_r1g_create_dry_run(
        _form(91300, 91301),
        _actor(),
    )

    assert dry_run["status"] == "dry_run_completed"
    assert dry_run["summary"]["selected_employee_count"] == 2
    assert dry_run["summary"]["candidate_count"] == 4
    assert dry_run["summary"]["would_create"] == 4
    assert all(row["action"] == "would_create" for row in dry_run["rows"])
    assert all(row["payload"]["assignment_id"] is None for row in dry_run["rows"])

    applied = presensi._shift_r1g_apply_batch(
        dry_run["batch_key"],
        dry_run["source_checksum"],
        _actor(),
    )
    replay = presensi._shift_r1g_apply_batch(
        dry_run["batch_key"],
        dry_run["source_checksum"],
        _actor(),
    )

    assert applied["processed"] == 4
    assert applied["error_count"] == 0
    assert replay["processed"] == 4
    assert replay["idempotent_replay"] is True

    conn = presensi._db_connect()
    try:
        rows = conn.execute(
            """
            SELECT employee_id, roster_date, shift_id, assignment_id, source,
                   source_reference
            FROM employee_rosters
            ORDER BY employee_id, roster_date
            """
        ).fetchall()
        batch = conn.execute(
            """
            SELECT status, source_checksum
            FROM shift_r1g_bulk_batches
            WHERE batch_key = ?
            """,
            (dry_run["batch_key"],),
        ).fetchone()
        audit_rows = conn.execute(
            """
            SELECT action, details_json
            FROM audit_logs
            WHERE entity_type = 'employee_roster_batch'
            ORDER BY id
            """
        ).fetchall()
    finally:
        conn.close()

    assert len(rows) == 4
    assert {(row["employee_id"], row["roster_date"]) for row in rows} == {
        (91300, "2026-09-01"),
        (91300, "2026-09-02"),
        (91301, "2026-09-01"),
        (91301, "2026-09-02"),
    }
    assert all(row["assignment_id"] is None for row in rows)
    assert all(row["source"] == "bulk_employee_shift" for row in rows)
    assert all(row["source_reference"] == dry_run["batch_key"] for row in rows)
    assert batch["status"] == "applied"
    assert batch["source_checksum"] == dry_run["source_checksum"]
    assert [row["action"] for row in audit_rows] == ["DRY_RUN", "APPLY"]
    assert json.loads(audit_rows[-1]["details_json"])["processed"] == 4


def test_r1g_existing_roster_wins_and_is_not_overwritten(r1b_db):
    existing_id = presensi._upsert_employee_roster(
        {
            "tenant_id": 91000,
            "employee_id": 91300,
            "roster_date": "2026-09-01",
            "shift_id": 91500,
            "work_mode_policy_id": WORK_MODE_POLICY_ID,
            "work_mode": WORK_MODE_KEY,
            "status": "scheduled",
            "source": "manual",
            "notes": "Existing wins",
        },
        _actor(),
    )
    dry_run = presensi._shift_r1g_create_dry_run(
        _form(91300, 91301, date_to="2026-09-01"),
        _actor(),
    )

    assert dry_run["summary"]["existing_preserved"] == 1
    assert dry_run["summary"]["would_create"] == 1
    applied = presensi._shift_r1g_apply_batch(
        dry_run["batch_key"],
        dry_run["source_checksum"],
        _actor(),
    )
    assert applied["processed"] == 1

    conn = presensi._db_connect()
    try:
        existing = conn.execute(
            "SELECT shift_id, notes, source FROM employee_rosters WHERE id = ?",
            (existing_id,),
        ).fetchone()
        count = conn.execute(
            "SELECT COUNT(*) FROM employee_rosters WHERE roster_date = '2026-09-01'"
        ).fetchone()[0]
    finally:
        conn.close()
    assert dict(existing) == {
        "shift_id": 91500,
        "notes": "Existing wins",
        "source": "manual",
    }
    assert count == 2


def test_r1g_apply_rejects_source_drift_after_preview(r1b_db):
    dry_run = presensi._shift_r1g_create_dry_run(
        _form(91300, date_to="2026-09-01"),
        _actor(),
    )
    presensi._upsert_employee_roster(
        {
            "tenant_id": 91000,
            "employee_id": 91300,
            "roster_date": "2026-09-01",
            "shift_id": 91501,
            "work_mode_policy_id": WORK_MODE_POLICY_ID,
            "work_mode": WORK_MODE_KEY,
            "status": "scheduled",
            "source": "manual",
        },
        _actor(),
    )

    with pytest.raises(ValueError, match="berubah setelah preview"):
        presensi._shift_r1g_apply_batch(
            dry_run["batch_key"],
            dry_run["source_checksum"],
            _actor(),
        )


def test_r1g_tenant_scope_and_legacy_assignment_payload_fail_closed(r1b_db):
    foreign = presensi._shift_r1g_create_dry_run(
        _form(92300, date_to="2026-09-01"),
        _actor(),
    )
    assert foreign["status"] == "blocked"
    assert foreign["summary"]["error"] == 1
    assert foreign["rows"][0]["employee_name"] == "Employee #92300"

    with pytest.raises(ValueError, match="assignment_ids sudah deprecated"):
        presensi._shift_r1g_create_dry_run(
            MultiDict(
                [
                    ("assignment_ids", "91600"),
                    ("date_from", "2026-09-01"),
                    ("date_to", "2026-09-01"),
                    ("shift_id", "91500"),
                ]
            ),
            _actor(),
        )

    ready = presensi._shift_r1g_create_dry_run(
        _form(91300, date_to="2026-09-01"),
        _actor(),
    )
    foreign_actor = presensi.User(
        id=99800,
        email="foreign.hr@test.local",
        role="hr_superadmin",
        name="Foreign HR",
        tenant_id=92000,
        tier="enterprise",
    )
    with pytest.raises(ValueError, match="tidak ditemukan"):
        presensi._shift_r1g_apply_batch(
            ready["batch_key"],
            ready["source_checksum"],
            foreign_actor,
        )


def test_r1g_batch_limits_are_bounded(r1b_db):
    with pytest.raises(ValueError, match="maksimal 31 hari"):
        presensi._shift_r1g_create_dry_run(
            _form(91300, date_from="2026-09-01", date_to="2026-10-02"),
            _actor(),
        )
    too_many = MultiDict(
        [("employee_ids", str(100000 + idx)) for idx in range(101)]
        + [
            ("date_from", "2026-09-01"),
            ("date_to", "2026-09-01"),
            ("shift_id", "91500"),
        ]
    )
    with pytest.raises(ValueError, match="Maksimal 100 Employee"):
        presensi._shift_r1g_create_dry_run(too_many, _actor())


def test_r1g_copy_and_csv_import_use_employee_identity(r1b_db):
    presensi._upsert_employee_roster(
        {
            "tenant_id": 91000,
            "employee_id": 91300,
            "roster_date": "2026-09-01",
            "shift_id": 91500,
            "work_mode_policy_id": WORK_MODE_POLICY_ID,
            "work_mode": WORK_MODE_KEY,
            "status": "scheduled",
            "source": "manual",
        },
        _actor(),
    )
    copied = presensi._roster_copy_from_form(
        MultiDict(
            [
                ("employee_ids", "91300"),
                ("source_from", "2026-09-01"),
                ("source_to", "2026-09-01"),
                ("target_from", "2026-09-08"),
            ]
        ),
        _actor(),
    )

    class CsvFile:
        filename = "r1g.csv"

        def read(self):
            return (
                "employee_id,roster_date,shift_id,work_mode_policy_id,status,notes\n"
                f"91301,2026-09-09,91501,{WORK_MODE_POLICY_ID},scheduled,R1G import\n"
            ).encode("utf-8")

    imported = presensi._roster_import_csv_from_file(CsvFile(), _actor())

    assert copied["processed"] == 1
    assert imported["processed"] == 1
    conn = presensi._db_connect()
    try:
        rows = conn.execute(
            """
            SELECT employee_id, roster_date, assignment_id, source
            FROM employee_rosters
            WHERE roster_date IN ('2026-09-08', '2026-09-09')
            ORDER BY roster_date
            """
        ).fetchall()
    finally:
        conn.close()
    assert [dict(row) for row in rows] == [
        {
            "employee_id": 91300,
            "roster_date": "2026-09-08",
            "assignment_id": None,
            "source": "copy",
        },
        {
            "employee_id": 91301,
            "roster_date": "2026-09-09",
            "assignment_id": None,
            "source": "import",
        },
    ]

    class LegacyCsv:
        filename = "legacy.csv"

        def read(self):
            return (
                "assignment_id,roster_date,shift_id\n"
                "91600,2026-09-10,91500\n"
            ).encode("utf-8")

    with pytest.raises(ValueError, match="assignment_id CSV sudah deprecated"):
        presensi._roster_import_csv_from_file(LegacyCsv(), _actor())


def test_r1g_ui_is_employee_centric_with_preview_and_apply():
    template = (
        Path(presensi.__file__).resolve().parent
        / "templates"
        / "dashboard"
        / "admin_rosters.html"
    ).read_text(encoding="utf-8")
    assert "roster_tab='bulk'" not in template
    assert '{% elif roster_tab == "bulk" %}' not in template
    daily_section = template.split('<section class="roster-daily-editor card"', 1)[1].split('{% elif daily_view == "copy" %}', 1)[0]
    for marker in (
        'id="roster-mode"',
        "data-r1g-employee-selection",
        'name="employee_ids"',
        "data-r1g-bulk-preview",
        "data-r1g-bulk-apply",
        "admin.rosters_bulk_apply",
    ):
        assert marker in daily_section
    assert 'name="assignment_ids"' not in daily_section
    assert "Default assignment" not in daily_section
    copy_section = template.split('id="rosterCopyTargetModal"', 1)[1].split('id="rosterCopyProgressModal"', 1)[0]
    assert 'name="copy_mode" value="selected"' in copy_section
    assert 'data-copy-selected-inputs' in copy_section
    assert 'name="assignment_ids"' not in copy_section
    assert "employee_id, roster_date" in template


def test_r1g_http_dry_run_redirects_to_persisted_preview(r1b_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "r1g-http-secret")
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tenant_id, tier, created_at
            ) VALUES (
                99900, 'r1g.hr@test.local', 'R1G HR', 'hr_superadmin',
                'hash', 1, 91000, 'enterprise', ?
            )
            """,
            (presensi._now_ts(),),
        )
        conn.execute(
            """
            INSERT OR REPLACE INTO tenant_settings (
                tenant_id, timezone, locale, attendance_policy_json,
                payroll_policy_json, api_policy_json, module_preferences_json,
                company_profile_required, company_profile_completed,
                company_profile_completed_at, created_at, updated_at
            ) VALUES (
                91000, 'Asia/Jakarta', 'id-ID', '{}', '{}', '{}', '{}',
                0, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()
    finally:
        conn.close()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user"] = {
                "id": 99900,
                "email": "r1g.hr@test.local",
                "role": "hr_superadmin",
                "name": "R1G HR",
                "tier": "enterprise",
                "tenant_id": 91000,
            }
            sess["csrf_token"] = "csrf-r1g"
        response = client.post(
            "/dashboard/admin/rosters/bulk-generate",
            data=MultiDict([
                ("csrf_token", "csrf-r1g"),
                ("month", "2026-09"),
                ("employee_ids", "91300"),
                ("date_from", "2026-09-01"),
                ("date_to", "2026-09-01"),
                ("shift_pattern_ids", "91500"),
                ("work_mode_policy_id", str(WORK_MODE_POLICY_ID)),
            ]),
        )
        assert response.status_code == 302
        assert "batch_key=r1g-" in response.headers["Location"]
        preview_page = client.get(response.headers["Location"])
        assert preview_page.status_code == 200
        html = preview_page.get_data(as_text=True)
        assert "Preview Batch r1g-" in html
        assert "Konfirmasi &amp; Simpan Roster" in html
