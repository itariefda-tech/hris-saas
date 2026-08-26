from concurrent.futures import ThreadPoolExecutor
import sqlite3
import threading

import pytest

import app as presensi
from services.assignment_identity_migration import AssignmentIdentityMigration


@pytest.fixture()
def assignment_phase_d_db(tmp_path, monkeypatch):
    db_path = tmp_path / "assignment-phase-d.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "assignment-phase-d-secret")
    presensi._init_db()
    conn = presensi._db_connect()
    conn.execute(
        """
        INSERT OR IGNORE INTO tenants (
            id, name, slug, organization_type, status, created_at
        ) VALUES (1, 'Synthetic Phase D', 'synthetic-phase-d', 'company', 'active', CURRENT_TIMESTAMP)
        """
    )
    conn.execute(
        """
        INSERT OR REPLACE INTO tenant_settings (
            tenant_id, timezone, locale, attendance_policy_json,
            payroll_policy_json, api_policy_json, module_preferences_json,
            company_profile_required, company_profile_completed,
            company_profile_completed_at, created_at, updated_at
        ) VALUES (
            1, 'Asia/Jakarta', 'id-ID', '{}', '{}', '{}', '{}',
            0, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO users (
            id, email, name, role, password_hash, is_active, tier, tenant_id, created_at
        ) VALUES (
            811, 'phase-d.admin@example.test', 'Phase D Admin', 'hr_superadmin',
            'hash', 1, 'enterprise', 1, CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO clients (
            id, name, legal_name, address, office_email, office_phone,
            pic_name, pic_title, pic_phone, tenant_id, created_at
        ) VALUES (
            811, 'Phase D Client', 'Phase D Client Ltd', 'Synthetic Address',
            'client.phase-d@example.test', '0800000811', 'Synthetic PIC', 'PIC',
            '0800000812', 1, CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO sites (
            id, client_id, name, address, is_active, tenant_id, created_at
        ) VALUES (811, 811, 'Phase D Site', 'Synthetic Address', 1, 1, CURRENT_TIMESTAMP)
        """
    )
    for employee_id, number, name, email, active in (
        (81101, "PHD-NO-ACCOUNT", "Eligible No Account", "eligible.no-account@example.test", 1),
        (81102, "PHD-ACCOUNT", "Eligible With Account", "eligible.account@example.test", 1),
        (81103, "PHD-DRAFT", "Complete Draft Employee", "complete.draft@example.test", 0),
        (81104, "PHD-INCOMPLETE", "Incomplete Active Employee", "incomplete.active@example.test", 1),
    ):
        conn.execute(
            """
            INSERT INTO employees (
                id, nik, employee_number, name, full_name, email, no_hp, address,
                gender, status_nikah, is_active, tenant_id, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Synthetic Registered Address',
                      'male', 'single', ?, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (
                employee_id,
                number,
                number,
                name,
                name,
                email,
                f"0818{employee_id}",
                active,
            ),
        )
    presensi._ensure_employee_core7_phase10_schema(conn)

    for employee_id, status, email in (
        (81101, "active", "eligible.no-account@example.test"),
        (81102, "active", "eligible.account@example.test"),
        (81103, "draft", "complete.draft@example.test"),
    ):
        conn.execute(
            """
            UPDATE employee_personal_profiles
            SET gender='male', primary_phone=?, updated_at=CURRENT_TIMESTAMP
            WHERE employee_id=?
            """,
            (f"0818{employee_id}", employee_id),
        )
        conn.execute(
            """
            UPDATE employee_addresses
            SET address_type='registered', address_line='Synthetic Registered Address',
                is_primary=1, updated_at=CURRENT_TIMESTAMP
            WHERE employee_id=?
            """,
            (employee_id,),
        )
        conn.execute(
            """
            INSERT INTO employee_emergency_contacts (
                employee_id, full_name, relationship, phone_number, priority_order,
                is_primary, created_at
            ) VALUES (?, 'Synthetic Contact', 'sibling', ?, 1, 1, CURRENT_TIMESTAMP)
            """,
            (employee_id, f"0828{employee_id}"),
        )
        conn.execute(
            """
            UPDATE employee_employments
            SET employment_status=?, join_date='2026-08-01', department_id=8111,
                position_id=8112, work_email=?, work_phone=?, updated_at=CURRENT_TIMESTAMP
            WHERE employee_id=?
            """,
            (status, email, f"0818{employee_id}", employee_id),
        )
        conn.execute(
            """
            INSERT INTO employee_educations (
                employee_id, education_level, institution_name, graduation_year, created_at
            ) VALUES (?, 'bachelor', 'Synthetic University', 2025, CURRENT_TIMESTAMP)
            """,
            (employee_id,),
        )
        conn.execute(
            """
            INSERT INTO employee_bank_accounts (
                employee_id, bank_name, account_number, account_holder_name,
                is_primary, verification_status, created_at
            ) VALUES (?, 'Synthetic Bank', ?, 'Synthetic Employee', 1,
                      'unverified', CURRENT_TIMESTAMP)
            """,
            (employee_id, f"SYN-{employee_id}"),
        )

    conn.execute(
        """
        UPDATE employee_employments
        SET employment_status='active', work_email='incomplete.active@example.test',
            updated_at=CURRENT_TIMESTAMP
        WHERE employee_id=81104
        """
    )
    # Phase F hardens the Draft boundary with a genuinely 100% complete Employee.
    # Completeness must never activate or expose a Draft implicitly.
    conn.execute(
        """
        INSERT INTO employee_compliance_records (
            employee_id, compliance_type, document_number, status, created_at
        ) VALUES (81103, 'ktp', 'SYN-PHD-DRAFT', 'verified', CURRENT_TIMESTAMP)
        """
    )
    conn.execute(
        """
        INSERT INTO employee_additional_profiles (
            employee_id, general_notes, created_at
        ) VALUES (81103, 'Synthetic Phase F completeness evidence', CURRENT_TIMESTAMP)
        """
    )
    conn.execute(
        """
        INSERT INTO employee_documents (
            employee_id, document_type, file_path, file_name, verification_status,
            created_at
        ) VALUES (
            81103, 'ktp', 'synthetic/phase-f/ktp.pdf', 'ktp.pdf', 'verified',
            CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO users (
            id, email, name, role, password_hash, is_active, tier, tenant_id, created_at
        ) VALUES (
            812, 'eligible.account@example.test', 'Eligible With Account', 'employee',
            'hash', 1, 'pro', 1, CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    AssignmentIdentityMigration(conn).apply()
    conn.close()
    return db_path


def _login(client):
    with client.session_transaction() as session:
        session["user"] = {
            "id": 811,
            "email": "phase-d.admin@example.test",
            "role": "hr_superadmin",
            "name": "Phase D Admin",
            "tier": "enterprise",
            "tenant_id": 1,
        }
        session["csrf_token"] = "csrf-phase-d"


def _post_assignment(client, employee_id: int, **overrides):
    payload = {
        "csrf_token": "csrf-phase-d",
        "employee_id": str(employee_id),
        "site_id": "811",
        "job_title": "Operator",
        "start_date": "2026-08-24",
        "end_date": "",
        "status": "ACTIVE",
    }
    payload.update(overrides)
    return client.post(
        "/dashboard/admin/assignments/create",
        data=payload,
        follow_redirects=False,
    )


def test_phase_d_selector_is_employee_owned_and_explains_exclusions(assignment_phase_d_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _login(client)
        response = client.get("/dashboard/admin/assignments?tab=create")
        candidates = client.get("/dashboard/admin/assignments/employee-candidates")

    html = response.get_data(as_text=True)
    payload = candidates.get_json()["data"]
    assert response.status_code == 200
    assert 'name="employee_id"' in html
    assert 'name="employee_user_id"' not in html
    assert '<option value="81101">' in html
    assert '<option value="81102">' in html
    assert '<option value="81103">' not in html
    assert "Akun belum tersedia" in html
    assert 'data-assignment-excluded-employee="81103"' in html
    assert "Employee masih Draft" in html
    assert {row["employee_id"] for row in payload["eligible"]} == {81101, 81102}
    assert {row["employee_id"] for row in payload["excluded"]} == {81103, 81104}
    assert "@example.test" not in candidates.get_data(as_text=True)


def test_phase_d_create_userless_employee_persists_and_reloads_without_provisioning(
    assignment_phase_d_db,
):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _login(client)
        created = _post_assignment(client, 81101)
        reloaded = client.get("/dashboard/admin/assignments?tab=list")

    assert created.status_code == 302
    assert "tab=list" in created.headers["Location"]
    html = reloaded.get_data(as_text=True)
    assert "Eligible No Account" in html
    assert "PHD-NO-ACCOUNT" in html
    assert "Akun belum tersedia" in html

    conn = sqlite3.connect(assignment_phase_d_db)
    conn.row_factory = sqlite3.Row
    try:
        assignment = dict(conn.execute("SELECT * FROM assignments").fetchone())
        employee_users = int(
            conn.execute("SELECT COUNT(*) FROM users WHERE role='employee'").fetchone()[0]
        )
        conn.execute(
            "UPDATE assignments SET end_date='2026-08-25' WHERE id=?",
            (assignment["id"],),
        )
        conn.commit()
    finally:
        conn.close()
    assert assignment["employee_id"] == 81101
    assert assignment["employee_user_id"] is None
    assert assignment["tenant_id"] == 1
    assert employee_users == 1
    assert presensi._list_assignments_by_client(811, tenant_id=1)[0]["employee_id"] == 81101
    assert presensi._list_expired_assignments("2026-08-26")[0]["employee_name"] == "Eligible No Account"


def test_assignment_list_filters_client_site_and_effective_period(
    assignment_phase_d_db,
):
    conn = sqlite3.connect(assignment_phase_d_db)
    try:
        conn.execute(
            """
            INSERT INTO sites (
                id, client_id, name, address, is_active, tenant_id, created_at
            ) VALUES (812, 811, 'Phase D Site Two', 'Synthetic Address', 1, 1, CURRENT_TIMESTAMP)
            """
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _login(client)
        first = _post_assignment(
            client,
            81101,
            site_id="811",
            start_date="2026-01-15",
            end_date="2026-02-15",
        )
        second = _post_assignment(
            client,
            81102,
            site_id="812",
            start_date="2026-08-01",
            end_date="2026-08-31",
        )
        client_scope = client.get(
            "/dashboard/admin/assignments?tab=list&scope=client&client_id=811"
        )
        site_missing = client.get(
            "/dashboard/admin/assignments?tab=list&scope=site&client_id=811"
        )
        site_scope = client.get(
            "/dashboard/admin/assignments?tab=list&scope=site&client_id=811&site_id=812"
        )
        date_scope = client.get(
            "/dashboard/admin/assignments?tab=list&scope=client&client_id=811&date_mode=date&filter_date=2026-02-01"
        )
        month_scope = client.get(
            "/dashboard/admin/assignments?tab=list&scope=client&client_id=811&date_mode=month&filter_month=2026-08"
        )
        year_scope = client.get(
            "/dashboard/admin/assignments?tab=list&scope=client&client_id=811&date_mode=year&filter_year=2025"
        )

    assert first.status_code == 302
    assert second.status_code == 302
    client_html = client_scope.get_data(as_text=True)
    assert "Eligible No Account" in client_html
    assert "Eligible With Account" in client_html
    assert 'name="scope" value="client" checked' in client_html
    assert 'name="date_mode" value="month"' in client_html
    assert 'name="date_mode" value="year"' in client_html

    missing_html = site_missing.get_data(as_text=True)
    assert "Pilih site setelah client" in missing_html
    assert 'data-assignment-employee-id="81101"' not in missing_html
    assert 'data-assignment-employee-id="81102"' not in missing_html

    site_html = site_scope.get_data(as_text=True)
    assert 'data-assignment-employee-id="81101"' not in site_html
    assert 'data-assignment-employee-id="81102"' in site_html

    date_html = date_scope.get_data(as_text=True)
    assert 'data-assignment-employee-id="81101"' in date_html
    assert 'data-assignment-employee-id="81102"' not in date_html

    month_html = month_scope.get_data(as_text=True)
    assert 'data-assignment-employee-id="81101"' not in month_html
    assert 'data-assignment-employee-id="81102"' in month_html

    year_html = year_scope.get_data(as_text=True)
    assert 'data-assignment-employee-id="81101"' not in year_html
    assert 'data-assignment-employee-id="81102"' not in year_html


def test_create_selector_excludes_active_assignment_and_reallows_ended_history(
    assignment_phase_d_db,
):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _login(client)
        created = _post_assignment(client, 81101)
        selector = client.get("/dashboard/admin/assignments?tab=create")
        candidates = client.get(
            "/dashboard/admin/assignments/employee-candidates"
        ).get_json()["data"]
        duplicate = _post_assignment(client, 81101)
        with client.session_transaction() as session:
            messages = [message for _category, message in session.get("_flashes", [])]

    assert created.status_code == 302
    assert '<option value="81101">' not in selector.get_data(as_text=True)
    assert 81101 not in {row["employee_id"] for row in candidates["eligible"]}
    excluded = next(row for row in candidates["excluded"] if row["employee_id"] == 81101)
    assert excluded["assignment_eligible"] is True
    assert excluded["assignment_available"] is False
    assert excluded["has_active_assignment"] is True
    assert {
        reason["code"] for reason in excluded["exclusion_reasons"]
    } >= {"employee_already_has_active_assignment"}
    assert duplicate.status_code == 302
    assert any("sudah memiliki Assignment aktif" in message for message in messages)

    conn = sqlite3.connect(assignment_phase_d_db)
    try:
        assert conn.execute("SELECT COUNT(*) FROM assignments").fetchone()[0] == 1
        conn.execute(
            "UPDATE assignments SET status='ENDED', end_date='2026-08-25' WHERE employee_id=81101"
        )
        conn.commit()
    finally:
        conn.close()

    with flask_app.test_client() as client:
        _login(client)
        after_end = client.get(
            "/dashboard/admin/assignments/employee-candidates"
        ).get_json()["data"]

    restored = next(row for row in after_end["eligible"] if row["employee_id"] == 81101)
    assert restored["assignment_available"] is True
    assert restored["has_active_assignment"] is False


def test_concurrent_create_for_same_employee_persists_only_one_assignment(
    assignment_phase_d_db,
):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    barrier = threading.Barrier(2)

    def create_from_separate_session() -> tuple[int, tuple[str, ...]]:
        with flask_app.test_client() as client:
            _login(client)
            barrier.wait(timeout=10)
            response = _post_assignment(client, 81101)
            with client.session_transaction() as session:
                messages = tuple(
                    message for _category, message in session.get("_flashes", [])
                )
            return response.status_code, messages

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(
            executor.map(lambda _index: create_from_separate_session(), range(2))
        )

    assert [status for status, _messages in outcomes] == [302, 302]
    flattened_messages = [message for _status, messages in outcomes for message in messages]
    assert sum("Assignment berhasil ditambahkan" in message for message in flattened_messages) == 1
    assert sum("sudah memiliki Assignment aktif" in message for message in flattened_messages) == 1

    conn = sqlite3.connect(assignment_phase_d_db)
    try:
        rows = conn.execute(
            "SELECT employee_id, status FROM assignments WHERE employee_id=81101"
        ).fetchall()
    finally:
        conn.close()
    assert rows == [(81101, "ACTIVE")]


def test_phase_d_backend_rejects_tampered_ineligible_employee(assignment_phase_d_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _login(client)
        rejected = _post_assignment(client, 81103)
        with client.session_transaction() as session:
            messages = [message for _category, message in session.get("_flashes", [])]

    assert rejected.status_code == 302
    assert any("belum eligible" in message for message in messages)
    conn = sqlite3.connect(assignment_phase_d_db)
    try:
        assert conn.execute("SELECT COUNT(*) FROM assignments").fetchone()[0] == 0
    finally:
        conn.close()


def test_phase_d_linked_account_is_compatibility_relation_not_selector_identity(
    assignment_phase_d_db,
):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _login(client)
        created = _post_assignment(client, 81102)

    assert created.status_code == 302
    conn = sqlite3.connect(assignment_phase_d_db)
    conn.row_factory = sqlite3.Row
    try:
        assignment = dict(conn.execute("SELECT * FROM assignments").fetchone())
    finally:
        conn.close()
    assert assignment["employee_id"] == 81102
    assert assignment["employee_user_id"] == 812


def test_phase_d_update_uses_employee_id_and_blocks_switch_to_ineligible(
    assignment_phase_d_db,
):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _login(client)
        _post_assignment(client, 81101)
        conn = sqlite3.connect(assignment_phase_d_db)
        assignment_id = int(conn.execute("SELECT id FROM assignments").fetchone()[0])
        conn.close()

        updated = client.post(
            f"/dashboard/admin/assignments/{assignment_id}/update",
            data={
                "csrf_token": "csrf-phase-d",
                "employee_id": "81101",
                "site_id": "811",
                "job_title": "Senior Operator",
                "start_date": "2026-08-24",
                "end_date": "",
                "status": "ACTIVE",
            },
            follow_redirects=False,
        )
        rejected = client.post(
            f"/dashboard/admin/assignments/{assignment_id}/update",
            data={
                "csrf_token": "csrf-phase-d",
                "employee_id": "81103",
                "site_id": "811",
                "job_title": "Invalid Switch",
                "start_date": "2026-08-24",
                "end_date": "",
                "status": "ACTIVE",
            },
            follow_redirects=False,
        )

    assert updated.status_code == 302
    assert rejected.status_code == 302
    conn = sqlite3.connect(assignment_phase_d_db)
    conn.row_factory = sqlite3.Row
    try:
        assignment = dict(
            conn.execute("SELECT employee_id, job_title FROM assignments WHERE id=?", (assignment_id,)).fetchone()
        )
    finally:
        conn.close()
    assert assignment == {"employee_id": 81101, "job_title": "Senior Operator"}
