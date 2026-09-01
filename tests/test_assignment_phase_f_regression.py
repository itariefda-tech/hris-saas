from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import sqlite3
import threading

import app as presensi
from services.assignment_identity_migration import AssignmentIdentityMigration
from tests.test_employee_import_phase5_core_batch_commit import (
    _connect,
    _login as _phase5_login,
    _ready_batch,
    phase5_app,
)
from tests.test_employee_readiness_phase_b import (
    _login as _phase_b_login,
    _state,
    employee_readiness_phase_b_db,
)


NO_AUTO_SIDE_EFFECT_TABLES = (
    "users",
    "notifications",
    "attendance",
    "attendance_events",
    "payroll",
    "payroll_employee_profiles",
)


def _counts(conn) -> dict[str, int]:
    return {
        table: int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
        for table in NO_AUTO_SIDE_EFFECT_TABLES
    }


def test_phase_f_concurrent_activation_is_single_transition_without_partial_state(
    employee_readiness_phase_b_db,
):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _phase_b_login(client)
        readiness = client.get(
            "/dashboard/admin/employees/80101/activation-readiness"
        ).get_json()["data"]

    barrier = threading.Barrier(2)

    def activate_from_separate_session() -> tuple[int, str | None]:
        with flask_app.test_client() as client:
            _phase_b_login(client)
            barrier.wait(timeout=10)
            response = client.post(
                "/dashboard/admin/employees/80101/activate",
                json={
                    "target_status": "active",
                    "expected_readiness_version": readiness["readiness_version"],
                    "reason": "Phase F concurrent activation evidence",
                },
                headers={"X-CSRF-Token": "csrf-phase-b"},
            )
            payload = response.get_json() or {}
            return response.status_code, payload.get("code")

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = sorted(
            executor.map(lambda _index: activate_from_separate_session(), range(2))
        )

    assert outcomes == [(200, None), (409, "employee_readiness_conflict")]
    assert _state(employee_readiness_phase_b_db) == {
        "root_is_active": 1,
        "employment_status": "active",
        "employee_users": 0,
        "assignments": 0,
        "activation_histories": 1,
    }


def test_phase_f_import_review_activation_candidate_and_assignment_handoff(phase5_app):
    flask_app, db_path, _storage = phase5_app
    flask_app.config["EMPLOYEE_IMPORT_REVIEW_BUFFER_ENABLED"] = True
    batch_id = _ready_batch(flask_app, 1)

    with flask_app.test_client() as client:
        _phase5_login(client)
        listed = client.get(
            f"/dashboard/admin/employees/import/candidates?batch_id={batch_id}&status=NEEDS_REVIEW"
        )
        assert listed.status_code == 200
        candidates = listed.get_json()["items"]
        assert len(candidates) == 1
        approved = client.post(
            "/dashboard/admin/employees/import/candidates/approve",
            json={
                "batch_id": batch_id,
                "candidate_ids": [candidates[0]["candidate_id"]],
            },
            headers={
                "X-CSRF-Token": "phase5-csrf",
                "Idempotency-Key": "phase-f-import-handoff-01",
            },
        )
        assert approved.status_code == 200, approved.get_data(as_text=True)
        assert approved.get_json()["imported_count"] == 1

    conn = _connect(db_path)
    employee_id = int(
        conn.execute(
            """
            SELECT employee_id FROM employee_import_created_records
            WHERE batch_id=? ORDER BY id DESC LIMIT 1
            """,
            (batch_id,),
        ).fetchone()[0]
    )
    imported = conn.execute(
        """
        SELECT e.is_active, ee.employment_status
        FROM employees e
        JOIN employee_employments ee ON ee.employee_id=e.id AND ee.deleted_at IS NULL
        WHERE e.id=?
        """,
        (employee_id,),
    ).fetchone()
    assert tuple(imported) == (0, "draft")

    presensi._ensure_employee_core7_phase10_schema(conn)
    conn.execute(
        """
        UPDATE employee_personal_profiles
        SET gender='male', primary_phone='081299990001', updated_at=CURRENT_TIMESTAMP
        WHERE employee_id=?
        """,
        (employee_id,),
    )
    conn.execute(
        """
        UPDATE employee_addresses
        SET address_type='registered', address_line='Jl. Phase F Handoff',
            is_primary=1, updated_at=CURRENT_TIMESTAMP
        WHERE employee_id=?
        """,
        (employee_id,),
    )
    conn.execute(
        """
        UPDATE employee_employments
        SET employment_status='draft', join_date='2026-08-24', department_id=951,
            position_id=952, work_email=?, work_phone='081299990001',
            updated_at=CURRENT_TIMESTAMP
        WHERE employee_id=?
        """,
        (f"phase-f-{employee_id}@example.test", employee_id),
    )
    conn.execute(
        """
        UPDATE employees SET email=?, no_hp='081299990001', updated_at=CURRENT_TIMESTAMP
        WHERE id=?
        """,
        (f"phase-f-{employee_id}@example.test", employee_id),
    )
    conn.execute(
        """
        INSERT INTO employee_emergency_contacts (
            employee_id, full_name, relationship, phone_number, priority_order,
            is_primary, created_at
        ) VALUES (?, 'Phase F Contact', 'sibling', '081299990002', 1, 1, CURRENT_TIMESTAMP)
        """,
        (employee_id,),
    )
    conn.execute(
        """
        INSERT INTO employee_educations (
            employee_id, education_level, institution_name, graduation_year, created_at
        ) VALUES (?, 'bachelor', 'Phase F University', 2025, CURRENT_TIMESTAMP)
        """,
        (employee_id,),
    )
    conn.execute(
        """
        INSERT INTO employee_bank_accounts (
            employee_id, bank_name, account_number, account_holder_name,
            is_primary, verification_status, created_at
        ) VALUES (?, 'Phase F Bank', ?, 'Phase F Employee', 1, 'unverified', CURRENT_TIMESTAMP)
        """,
        (employee_id, f"PHF-{employee_id}"),
    )
    conn.execute(
        """
        INSERT INTO employee_compliance_records (
            employee_id, compliance_type, document_number, status, created_at
        ) VALUES (?, 'ktp', ?, 'verified', CURRENT_TIMESTAMP)
        """,
        (employee_id, f"KTP-PHF-{employee_id}"),
    )
    conn.execute(
        """
        INSERT INTO employee_additional_profiles (
            employee_id, general_notes, created_at
        ) VALUES (?, 'Phase F handoff evidence', CURRENT_TIMESTAMP)
        """,
        (employee_id,),
    )
    conn.execute(
        """
        INSERT INTO employee_documents (
            employee_id, document_type, file_path, file_name,
            verification_status, created_at
        ) VALUES (?, 'ktp', ?, 'ktp.pdf', 'verified', CURRENT_TIMESTAMP)
        """,
        (employee_id, f"synthetic/phase-f/{employee_id}/ktp.pdf"),
    )
    conn.execute(
        """
        INSERT INTO clients (
            id, name, legal_name, address, office_email, office_phone,
            pic_name, pic_title, pic_phone, tenant_id, created_at
        ) VALUES (
            951, 'Phase F Client', 'Phase F Client Ltd', 'Synthetic Address',
            'client.phase-f@example.test', '0800000951', 'Phase F PIC', 'PIC',
            '0800000952', 1, CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO sites (
            id, client_id, name, address, is_active, tenant_id, created_at
        ) VALUES (951, 951, 'Phase F Site', 'Synthetic Address', 1, 1, CURRENT_TIMESTAMP)
        """
    )
    conn.execute(
        """
        INSERT INTO positions (
            id, name, is_active, tenant_id, position_code, status,
            sort_order, created_at
        ) VALUES (
            952, 'Phase F Operator', 1, 1, 'POS-PHASE-F', 'ACTIVE',
            1, CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    AssignmentIdentityMigration(conn).apply()
    before_side_effects = _counts(conn)
    conn.close()

    with flask_app.test_client() as client:
        _phase5_login(client)
        readiness_response = client.get(
            f"/dashboard/admin/employees/{employee_id}/activation-readiness"
        )
        assert readiness_response.status_code == 200
        readiness = readiness_response.get_json()["data"]
        assert readiness["employment_status"] == "draft"
        assert readiness["completeness"]["percent"] == 100
        assert readiness["assignment_eligible"] is False

        before_candidates = client.get(
            "/dashboard/admin/assignments/employee-candidates"
        ).get_json()["data"]
        assert employee_id in {
            row["employee_id"] for row in before_candidates["excluded"]
        }
        assert employee_id not in {
            row["employee_id"] for row in before_candidates["eligible"]
        }

        activated = client.post(
            f"/dashboard/admin/employees/{employee_id}/activate",
            json={
                "target_status": "active",
                "expected_readiness_version": readiness["readiness_version"],
                "reason": "Phase F import handoff",
            },
            headers={"X-CSRF-Token": "phase5-csrf"},
        )
        assert activated.status_code == 200, activated.get_data(as_text=True)
        assert activated.get_json()["data"]["side_effects"] == {
            "account_status": "not_available",
            "assignments": 0,
            "user_accounts": 0,
        }

        after_candidates = client.get(
            "/dashboard/admin/assignments/employee-candidates"
        ).get_json()["data"]
        assert employee_id in {
            row["employee_id"] for row in after_candidates["eligible"]
        }
        assert employee_id not in {
            row["employee_id"] for row in after_candidates["excluded"]
        }

        created = client.post(
            "/dashboard/admin/assignments/create",
            data={
                "csrf_token": "phase5-csrf",
                "employee_id": str(employee_id),
                "site_id": "951",
                "position_id": "952",
                "start_date": "24-08-2026",
                "end_date": "",
                "status": "ACTIVE",
            },
            follow_redirects=False,
        )
        assert created.status_code == 302
        assert "tab=list" in created.headers["Location"]

    conn = _connect(db_path)
    try:
        assignment = conn.execute(
            "SELECT employee_id, employee_user_id, site_id FROM assignments WHERE employee_id=?",
            (employee_id,),
        ).fetchone()
        assert tuple(assignment) == (employee_id, None, 951)
        assert conn.execute(
            """
            SELECT COUNT(*) FROM employee_employment_histories
            WHERE employee_id=? AND change_type='employee_activation'
            """,
            (employee_id,),
        ).fetchone()[0] == 1
        assert _counts(conn) == before_side_effects
    finally:
        conn.close()
