import json
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.employee import (
    DraftEmployeeCreateCommand,
    EmployeeCreateConflict,
    EmployeeCreateCoordinator,
    EmployeeCreateInvariantError,
    EmployeeDirectoryService,
    EmployeeService,
    EmployeeServiceForbidden,
    EmployeeValidationError,
    normalize_employee_phone,
    validate_draft_employee_create_command,
)


@pytest.fixture(scope="module")
def employee_import_phase1_schema(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("employee_import_phase1") / "schema.db"
    original_path = presensi.DB_PATH
    presensi.DB_PATH = str(db_path)
    try:
        presensi._init_db()
    finally:
        presensi.DB_PATH = original_path
    return db_path


@pytest.fixture()
def phase1_conn(employee_import_phase1_schema):
    source = sqlite3.connect(employee_import_phase1_schema)
    conn = sqlite3.connect(":memory:")
    try:
        source.backup(conn)
    finally:
        source.close()
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute(
        """
        INSERT INTO tenants (id, name, slug, organization_type, status, created_at)
        VALUES (701, 'Tenant Import One', 'tenant-import-one',
                'outsourcing_workforce', 'active', CURRENT_TIMESTAMP)
        """
    )
    conn.execute(
        """
        INSERT INTO tenants (id, name, slug, organization_type, status, created_at)
        VALUES (702, 'Tenant Import Two', 'tenant-import-two',
                'outsourcing_workforce', 'active', CURRENT_TIMESTAMP)
        """
    )
    conn.execute(
        """
        INSERT INTO tenants (id, name, slug, organization_type, status, created_at)
        VALUES (703, 'Tenant Suspended', 'tenant-suspended',
                'outsourcing_workforce', 'suspended', CURRENT_TIMESTAMP)
        """
    )
    conn.commit()
    try:
        yield conn
    finally:
        conn.close()


def _actor(*, tenant_id=701, permissions=None, role="admin_asistent"):
    return {
        "id": 9701,
        "email": "phase1.admin@test.local",
        "role": role,
        "tenant_id": tenant_id,
        "permissions": permissions if permissions is not None else {"manage_employees_add": True},
    }


def _payload(**overrides):
    payload = {
        "employee_number": "IMP-P1-001",
        "full_name": "Employee Import Phase One",
        "work_email": "IMPORT.PHASE1@Test.Local",
        "primary_phone": "+62 812-3456-7890",
        "gender": "female",
        "marital_status": "single",
        "birth_place": "Bandung",
        "birth_date": "1994-04-12",
        "religion": "Islam",
        "blood_type": "O",
        "nationality": "Indonesia",
        "personal_email": "PERSONAL.PHASE1@Test.Local",
        "secondary_phone": "0812 0000 1111",
        "employment_type": "contract",
        "join_date": "2026-08-12",
        "probation_start_date": "2026-08-12",
        "probation_end_date": "2026-11-12",
        "work_phone": "021-5555-0000",
        "project_or_division_name": "Employee Master Snapshot",
        "registered_address": {
            "address_type": "registered",
            "address_line": "Jl. Canonical Coordinator No. 1",
            "province": "Jawa Barat",
            "city": "Bandung",
            "district": "Coblong",
            "subdistrict": "Dago",
            "postal_code": "40135",
            "is_primary": True,
            "is_same_as_registered": False,
        },
    }
    payload.update(overrides)
    return payload


def _count(conn, table):
    return int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])


def _begin(conn):
    conn.execute("BEGIN IMMEDIATE")


def test_phase1_requires_caller_owned_transaction(phase1_conn):
    with pytest.raises(EmployeeCreateInvariantError) as exc:
        EmployeeCreateCoordinator(phase1_conn).create_draft(
            _actor(), tenant_id=701, payload=_payload()
        )
    assert exc.value.details == {"requirement": "caller_owned_transaction"}
    assert _count(phase1_conn, "employees") == 0


def test_phase1_creates_atomic_draft_and_persists_compatibility_after_reload(phase1_conn):
    side_effect_tables = [
        "users",
        "assignments",
        "pending_employee_assignments",
        "attendance",
        "attendance_events",
        "manual_attendance_requests",
        "payroll",
        "payroll_employee_profiles",
        "employee_payroll_finance_profiles",
        "notifications",
    ]
    before_counts = {table: _count(phase1_conn, table) for table in side_effect_tables}
    _begin(phase1_conn)
    result = EmployeeCreateCoordinator(phase1_conn).create_draft(
        _actor(), tenant_id=701, payload=_payload()
    )
    assert phase1_conn.in_transaction is True
    phase1_conn.commit()

    employee = phase1_conn.execute("SELECT * FROM employees WHERE id = ?", (result.employee_id,)).fetchone()
    personal = phase1_conn.execute(
        "SELECT * FROM employee_personal_profiles WHERE employee_id = ?", (result.employee_id,)
    ).fetchone()
    address = phase1_conn.execute(
        "SELECT * FROM employee_addresses WHERE employee_id = ?", (result.employee_id,)
    ).fetchone()
    employment = phase1_conn.execute(
        "SELECT * FROM employee_employments WHERE employee_id = ?", (result.employee_id,)
    ).fetchone()

    assert result.to_dict()["employment_status"] == "draft"
    assert employee["tenant_id"] == 701
    assert employee["nik"] == employee["employee_number"] == "IMP-P1-001"
    assert employee["name"] == employee["full_name"] == "Employee Import Phase One"
    assert employee["email"] == employment["work_email"] == "import.phase1@test.local"
    assert employee["no_hp"] == personal["primary_phone"] == "6281234567890"
    assert employee["address"] == address["address_line"] == "Jl. Canonical Coordinator No. 1"
    assert employee["gender"] == personal["gender"] == "female"
    assert employee["status_nikah"] == personal["marital_status"] == "single"
    assert employee["place_of_birth"] == personal["birth_place"] == "Bandung"
    assert employee["village"] == address["subdistrict"] == "Dago"
    assert employee["first_join_date"] == employment["join_date"] == "2026-08-12"
    assert employee["is_active"] == 0
    assert employee["site_id"] is None and employee["client_id"] is None and employee["branch_id"] is None
    assert address["address_type"] == "registered" and address["is_primary"] == 1
    assert employment["employment_status"] == "draft"

    viewer = {
        "id": 9702,
        "role": "admin_asistent",
        "tenant_id": 701,
        "permissions": {"manage_employees_view": True},
    }
    directory = EmployeeDirectoryService(phase1_conn).search(
        viewer,
        tenant_id=701,
        filters={"q": "IMP-P1-001"},
    )
    assert directory["total"] == 1
    assert directory["items"][0]["directory_status"] == "draft"
    assert directory["items"][0]["directory_full_name"] == "Employee Import Phase One"
    detail = EmployeeService(phase1_conn).get_personal_detail(viewer, result.employee_id)
    assert detail["summary"]["employment_status"] == "draft"
    assert detail["personal"]["primary_phone"] == "6281234567890"
    assert len(detail["addresses"]) == 1
    assert detail["addresses"][0]["address_type"] == "registered"

    after_counts = {table: _count(phase1_conn, table) for table in side_effect_tables}
    assert after_counts == before_counts


def test_phase1_audit_is_atomic_and_contains_no_raw_personal_values(phase1_conn):
    _begin(phase1_conn)
    result = EmployeeCreateCoordinator(phase1_conn).create_draft(
        _actor(), tenant_id=701, payload=_payload()
    )
    phase1_conn.commit()
    audit = phase1_conn.execute(
        "SELECT * FROM audit_logs WHERE entity_id = ? AND action = 'EMPLOYEE_DRAFT_CREATE'",
        (result.employee_id,),
    ).fetchone()
    log = phase1_conn.execute(
        "SELECT * FROM logs WHERE entity_id = ? AND action = 'EMPLOYEE_DRAFT_CREATE'",
        (result.employee_id,),
    ).fetchone()
    assert audit is not None and log is not None
    assert audit["tenant_id"] == 701
    details = json.loads(audit["details_json"])
    assert details["source"] == "employee_create_coordinator"
    assert details["employment_status"] == "draft"
    serialized = " ".join(
        str(audit[column] or "")
        for column in ("summary", "details_json", "before_json", "after_json")
    )
    for forbidden in (
        "Employee Import Phase One",
        "import.phase1@test.local",
        "6281234567890",
        "Jl. Canonical Coordinator",
        "personal.phase1@test.local",
    ):
        assert forbidden not in serialized


@pytest.mark.parametrize("failure_step", ["root", "personal", "address", "employment", "audit"])
def test_phase1_failure_at_every_mutation_step_rolls_back_full_aggregate(phase1_conn, failure_step):
    def fail(step, _employee_id):
        if step == failure_step:
            raise RuntimeError(f"forced failure: {step}")

    _begin(phase1_conn)
    with pytest.raises(RuntimeError, match=f"forced failure: {failure_step}"):
        EmployeeCreateCoordinator(phase1_conn, failure_hook=fail).create_draft(
            _actor(), tenant_id=701, payload=_payload()
        )
    assert phase1_conn.in_transaction is True
    assert _count(phase1_conn, "employees") == 1
    phase1_conn.rollback()

    for table in (
        "employees",
        "employee_personal_profiles",
        "employee_addresses",
        "employee_employments",
        "employee_employment_histories",
        "audit_logs",
        "logs",
    ):
        assert _count(phase1_conn, table) == 0


@pytest.mark.parametrize(
    ("existing", "payload_override", "expected_field"),
    [
        ({"nik": "OTHER", "email": "import.phase1@test.local", "no_hp": "081299999999"}, {}, "work_email"),
        ({"nik": "IMP-P1-001", "email": "other1@test.local", "no_hp": "081299999998"}, {}, "employee_number"),
        ({"nik": "OTHER-2", "email": "other2@test.local", "no_hp": "+62 812-3456-7890"}, {}, "primary_phone"),
    ],
)
def test_phase1_rejects_existing_and_soft_deleted_identity(
    phase1_conn, existing, payload_override, expected_field
):
    phase1_conn.execute(
        """
        INSERT INTO employees (
            nik, name, email, no_hp, address, gender, status_nikah,
            tenant_id, employee_number, full_name, is_active, deleted_at
        ) VALUES (?, 'Existing Employee', ?, ?, 'Existing Address', 'male',
                  'single', 701, ?, 'Existing Employee', 0, CURRENT_TIMESTAMP)
        """,
        (existing["nik"], existing["email"], existing["no_hp"], existing["nik"]),
    )
    phase1_conn.commit()
    _begin(phase1_conn)
    with pytest.raises(EmployeeCreateConflict) as exc:
        EmployeeCreateCoordinator(phase1_conn).create_draft(
            _actor(), tenant_id=701, payload=_payload(**payload_override)
        )
    phase1_conn.rollback()
    assert exc.value.status_code == 409
    assert exc.value.details["field"] == expected_field
    assert exc.value.details["soft_deleted_included"] is True
    assert _count(phase1_conn, "employees") == 1


def test_phase1_rejects_email_reserved_by_auth_without_mutating_user(phase1_conn):
    users_before = _count(phase1_conn, "users")
    phase1_conn.execute(
        """
        INSERT INTO users (email, name, role, password_hash, tenant_id, created_at)
        VALUES ('import.phase1@test.local', 'Existing Login', 'employee', 'hash', 701, CURRENT_TIMESTAMP)
        """
    )
    phase1_conn.commit()
    _begin(phase1_conn)
    with pytest.raises(EmployeeCreateConflict) as exc:
        EmployeeCreateCoordinator(phase1_conn).create_draft(
            _actor(), tenant_id=701, payload=_payload()
        )
    phase1_conn.rollback()
    assert exc.value.details == {
        "field": "work_email",
        "scope": "tenant_auth",
        "soft_deleted_included": True,
    }
    assert _count(phase1_conn, "users") == users_before + 1
    assert _count(phase1_conn, "employees") == 0


def test_phase1_allows_same_employee_identity_in_a_different_tenant(phase1_conn):
    phase1_conn.execute(
        """
        INSERT INTO employees (
            nik, name, email, no_hp, address, gender, status_nikah,
            tenant_id, employee_number, full_name, is_active, deleted_at
        ) VALUES (
            'IMP-P1-001', 'Other Tenant Employee', 'import.phase1@test.local',
            '6281234567890', 'Other Tenant Address', 'male', 'single',
            702, 'IMP-P1-001', 'Other Tenant Employee', 1, NULL
        )
        """
    )
    phase1_conn.execute(
        """
        INSERT INTO users(email,name,role,password_hash,tenant_id,created_at)
        VALUES('import.phase1@test.local','Other Tenant Login','employee','hash',702,CURRENT_TIMESTAMP)
        """
    )
    phase1_conn.execute(
        """
        INSERT INTO employees (
            nik, name, email, no_hp, address, gender, status_nikah,
            tenant_id, employee_number, full_name, is_active, deleted_at
        ) VALUES (
            'IMP-P1-001', 'Legacy Unscoped Employee', 'import.phase1@test.local',
            '6281234567890', 'Legacy Address', 'male', 'single',
            NULL, 'IMP-P1-001', 'Legacy Unscoped Employee', 0, NULL
        )
        """
    )
    phase1_conn.commit()

    _begin(phase1_conn)
    result = EmployeeCreateCoordinator(phase1_conn).create_draft(
        _actor(), tenant_id=701, payload=_payload()
    )
    phase1_conn.commit()

    rows = phase1_conn.execute(
        """
        SELECT id, tenant_id, employee_number, email, no_hp
        FROM employees
        WHERE employee_number = 'IMP-P1-001'
        ORDER BY tenant_id
        """
    ).fetchall()
    assert len(rows) == 3
    assert {int(row["tenant_id"]) for row in rows if row["tenant_id"] is not None} == {701, 702}
    assert sum(row["tenant_id"] is None for row in rows) == 1
    assert int(result.tenant_id) == 701
    assert len({int(row["id"]) for row in rows}) == 3

    presensi._dedupe_employees(phase1_conn)
    preserved = phase1_conn.execute(
        """
        SELECT tenant_id, name, email, nik, no_hp, is_active
        FROM employees
        WHERE employee_number = 'IMP-P1-001'
        ORDER BY tenant_id
        """
    ).fetchall()
    assert [row["name"] for row in preserved] == [
        "Legacy Unscoped Employee",
        "Employee Import Phase One",
        "Other Tenant Employee",
    ]
    assert [int(row["is_active"]) for row in preserved] == [0, 0, 1]


def test_phase1_employee_identity_unique_indexes_are_tenant_scoped(phase1_conn):
    definitions = {
        row["name"]: str(row["sql"] or "").lower()
        for row in phase1_conn.execute(
            """
            SELECT name, sql FROM sqlite_master
            WHERE type='index' AND name IN (
                'idx_employees_unique_email',
                'idx_employees_unique_nik',
                'idx_employees_unique_phone'
            )
            """
        ).fetchall()
    }
    assert set(definitions) == {
        "idx_employees_unique_email",
        "idx_employees_unique_nik",
        "idx_employees_unique_phone",
    }
    assert all("coalesce(tenant_id, 0)" in sql for sql in definitions.values())


def test_phase1_repeated_schema_init_preserves_cross_tenant_identity(tmp_path, monkeypatch):
    db_path = tmp_path / "cross_tenant_identity_init.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            "INSERT OR IGNORE INTO tenants(id,name,slug,status,created_at) VALUES(971,'Identity A','identity-a','active',CURRENT_TIMESTAMP)"
        )
        conn.execute(
            "INSERT OR IGNORE INTO tenants(id,name,slug,status,created_at) VALUES(972,'Identity B','identity-b','active',CURRENT_TIMESTAMP)"
        )
        for name, column in (
            ("idx_employees_unique_email", "lower(email)"),
            ("idx_employees_unique_nik", "nik"),
            ("idx_employees_unique_phone", "no_hp"),
        ):
            conn.execute(f"DROP INDEX {name}")
            conn.execute(
                f"CREATE UNIQUE INDEX {name} ON employees({column}) "
                f"WHERE {column if column != 'lower(email)' else 'email'} IS NOT NULL"
            )
        conn.execute(
            """
            INSERT INTO employees(
                id,nik,name,email,no_hp,address,gender,status_nikah,
                tenant_id,employee_number,full_name,is_active,created_at
            ) VALUES(97101, 'SHARED-IDENTITY', 'Identity Tenant A',
                     'shared.identity@test.local', '628111111111', 'Address',
                     'male', 'single', 971, 'SHARED-IDENTITY',
                     'Identity Tenant A', 1, CURRENT_TIMESTAMP)
            """
        )
        conn.commit()
    finally:
        conn.close()

    # Startup upgrades legacy global identity indexes before another tenant
    # receives the same Employee identity.
    presensi._init_db()
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            INSERT INTO employees(
                id,nik,name,email,no_hp,address,gender,status_nikah,
                tenant_id,employee_number,full_name,is_active,created_at
            ) VALUES(97201, 'SHARED-IDENTITY', 'Identity Tenant B',
                     'shared.identity@test.local', '628111111111', 'Address',
                     'male', 'single', 972, 'SHARED-IDENTITY',
                     'Identity Tenant B', 1, CURRENT_TIMESTAMP)
            """
        )
        conn.commit()
    finally:
        conn.close()

    presensi._init_db()

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT id,tenant_id,name,email,nik,no_hp,is_active
            FROM employees
            WHERE employee_number='SHARED-IDENTITY'
            ORDER BY tenant_id
            """
        ).fetchall()
        assert [(int(row["tenant_id"]), row["name"]) for row in rows] == [
            (971, "Identity Tenant A"),
            (972, "Identity Tenant B"),
        ]
        assert all(int(row["is_active"]) == 1 for row in rows)
    finally:
        conn.close()


def test_phase1_rejects_reserved_nip_without_assigning_reservation(phase1_conn):
    phase1_conn.execute(
        """
        INSERT INTO employee_nip_reservations (
            nip, sequence_value, first_join_date, employee_group_code,
            employee_group_name, source, created_at
        ) VALUES ('IMP-P1-001', 900001, '2026-08-12', 'IMP',
                  'Import Reserved', 'TEST', CURRENT_TIMESTAMP)
        """
    )
    phase1_conn.commit()
    _begin(phase1_conn)
    with pytest.raises(EmployeeCreateConflict) as exc:
        EmployeeCreateCoordinator(phase1_conn).create_draft(
            _actor(), tenant_id=701, payload=_payload()
        )
    phase1_conn.rollback()
    assert exc.value.details["scope"] == "nip_reservation"
    reservation = phase1_conn.execute(
        "SELECT employee_id, assigned_at FROM employee_nip_reservations WHERE nip = 'IMP-P1-001'"
    ).fetchone()
    assert reservation["employee_id"] is None and reservation["assigned_at"] is None


@pytest.mark.parametrize(
    ("actor", "tenant_id"),
    [
        (_actor(permissions={}), 701),
        (_actor(tenant_id=702), 701),
        (_actor(tenant_id=None), 701),
    ],
)
def test_phase1_rejects_missing_permission_and_cross_tenant_scope(phase1_conn, actor, tenant_id):
    _begin(phase1_conn)
    with pytest.raises(EmployeeServiceForbidden):
        EmployeeCreateCoordinator(phase1_conn).create_draft(
            actor, tenant_id=tenant_id, payload=_payload()
        )
    phase1_conn.rollback()
    assert _count(phase1_conn, "employees") == 0


def test_phase1_global_owner_requires_explicit_active_target_tenant(phase1_conn):
    owner = _actor(tenant_id=None, permissions={}, role="owner")
    _begin(phase1_conn)
    result = EmployeeCreateCoordinator(phase1_conn).create_draft(
        owner, tenant_id=702, payload=_payload()
    )
    phase1_conn.commit()
    employee = phase1_conn.execute("SELECT tenant_id FROM employees WHERE id = ?", (result.employee_id,)).fetchone()
    assert employee["tenant_id"] == 702

    _begin(phase1_conn)
    with pytest.raises(EmployeeServiceForbidden, match="Tenant tidak aktif"):
        EmployeeCreateCoordinator(phase1_conn).create_draft(
            owner,
            tenant_id=703,
            payload=_payload(
                employee_number="IMP-P1-002",
                work_email="import.phase1.2@test.local",
                primary_phone="081200002222",
            ),
        )
    phase1_conn.rollback()


@pytest.mark.parametrize(
    ("override", "field"),
    [
        ({"is_active": 1}, "employee"),
        ({"employment_status": "active"}, "employee"),
        ({"tenant_id": 702}, "employee"),
        ({"primary_phone": "0812-NOT-A-PHONE"}, "primary_phone"),
        ({"registered_address": {"address_line": "Valid", "is_primary": False}}, "registered_address.is_primary"),
    ],
)
def test_phase1_rejects_system_fields_and_invalid_core_contract(phase1_conn, override, field):
    _begin(phase1_conn)
    with pytest.raises(EmployeeValidationError) as exc:
        EmployeeCreateCoordinator(phase1_conn).create_draft(
            _actor(), tenant_id=701, payload=_payload(**override)
        )
    phase1_conn.rollback()
    assert exc.value.details["field"] == field
    assert _count(phase1_conn, "employees") == 0


def test_phase1_phone_normalizer_is_deterministic_and_rejects_ambiguous_text():
    assert normalize_employee_phone("+62 (812) 000-1234") == "628120001234"
    assert normalize_employee_phone("08120001234") == "08120001234"
    with pytest.raises(EmployeeValidationError):
        normalize_employee_phone("0812 phone 1234")


def test_phase1_translates_atomic_audit_failure_without_exposing_sql_and_caller_rolls_back(phase1_conn):
    phase1_conn.execute(
        """
        CREATE TRIGGER block_employee_draft_audit
        BEFORE INSERT ON audit_logs
        WHEN NEW.action = 'EMPLOYEE_DRAFT_CREATE'
        BEGIN
            SELECT RAISE(ABORT, 'sensitive database reason');
        END
        """
    )
    phase1_conn.commit()
    _begin(phase1_conn)
    with pytest.raises(EmployeeCreateInvariantError) as exc:
        EmployeeCreateCoordinator(phase1_conn).create_draft(
            _actor(), tenant_id=701, payload=_payload()
        )
    assert exc.value.details == {"stage": "audit"}
    assert "sensitive database reason" not in str(exc.value)
    assert _count(phase1_conn, "employees") == 1
    phase1_conn.rollback()
    assert _count(phase1_conn, "employees") == 0


def test_phase1_revalidates_typed_command_and_forces_draft_server_invariant(phase1_conn):
    valid = validate_draft_employee_create_command(_payload())
    malicious = DraftEmployeeCreateCommand(
        employee_number=valid.employee_number,
        full_name=valid.full_name,
        work_email=valid.work_email,
        primary_phone=valid.primary_phone,
        personal=valid.personal,
        registered_address=valid.registered_address,
        employment=type(valid.employment)(**{**valid.employment.__dict__, "employment_status": "active"}),
    )
    _begin(phase1_conn)
    result = EmployeeCreateCoordinator(phase1_conn).create_draft(
        _actor(), tenant_id=701, payload=malicious
    )
    phase1_conn.commit()
    employment = phase1_conn.execute(
        "SELECT employment_status FROM employee_employments WHERE employee_id = ?",
        (result.employee_id,),
    ).fetchone()
    assert employment["employment_status"] == "draft"
