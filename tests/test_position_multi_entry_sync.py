import sqlite3

import pytest

from services.employee.errors import EmployeeValidationError
from services.position_sync import ensure_assignment_position_schema, sync_employee_position


@pytest.fixture()
def conn():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.executescript(
        """
        CREATE TABLE positions (
            id INTEGER PRIMARY KEY, tenant_id INTEGER, name TEXT NOT NULL,
            is_active INTEGER DEFAULT 1, status TEXT DEFAULT 'ACTIVE', deleted_at TEXT
        );
        CREATE TABLE employee_employments (
            employee_id INTEGER PRIMARY KEY, tenant_id INTEGER, position_id INTEGER,
            position_name TEXT, updated_at TEXT, deleted_at TEXT
        );
        CREATE TABLE assignments (
            id INTEGER PRIMARY KEY, employee_id INTEGER, tenant_id INTEGER,
            job_title TEXT, status TEXT, end_date TEXT, updated_at TEXT
        );
        INSERT INTO positions(id, tenant_id, name) VALUES
            (10, 1, 'Operator'), (11, 1, 'Supervisor'), (20, 2, 'Other Tenant');
        INSERT INTO employee_employments(employee_id, tenant_id, position_id, position_name)
        VALUES (100, 1, 10, 'Operator');
        INSERT INTO assignments(id, employee_id, tenant_id, job_title, status, end_date)
        VALUES
            (1000, 100, 1, 'Operator', 'ACTIVE', NULL),
            (1001, 100, 1, 'Historical Operator', 'ENDED', '2025-01-01');
        """
    )
    yield connection
    connection.close()


def test_assignment_schema_backfills_same_canonical_position_id(conn):
    ensure_assignment_position_schema(conn)

    row = conn.execute(
        "SELECT position_id, job_title FROM assignments WHERE id = 1000"
    ).fetchone()
    assert dict(row) == {"position_id": 10, "job_title": "Operator"}


def test_last_write_updates_employee_and_current_assignment_only(conn):
    sync_employee_position(
        conn,
        employee_id=100,
        position_id=11,
        tenant_id=1,
        source="employee_inline",
    )

    employment = conn.execute(
        "SELECT position_id, position_name FROM employee_employments WHERE employee_id = 100"
    ).fetchone()
    current = conn.execute(
        "SELECT position_id, job_title FROM assignments WHERE id = 1000"
    ).fetchone()
    historical = conn.execute(
        "SELECT position_id, job_title FROM assignments WHERE id = 1001"
    ).fetchone()
    assert dict(employment) == {"position_id": 11, "position_name": "Supervisor"}
    assert dict(current) == {"position_id": 11, "job_title": "Supervisor"}
    assert dict(historical) == {"position_id": None, "job_title": "Historical Operator"}


def test_cross_tenant_position_is_rejected(conn):
    with pytest.raises(EmployeeValidationError):
        sync_employee_position(
            conn,
            employee_id=100,
            position_id=20,
            tenant_id=1,
            source="assignment",
        )
