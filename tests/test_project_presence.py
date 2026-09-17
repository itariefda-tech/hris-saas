"""Small synthetic databases for the read-only Project header counters."""
import sqlite3

from project_workspace.queries import live_presence_projection


def test_presence_deduplicates_and_separates_departed_off_leave_and_other_scopes():
    with sqlite3.connect(":memory:") as conn:
        conn.executescript("""
            CREATE TABLE attendance_events(tenant_id, site_id, employee_id, work_date, event_type, event_status);
            CREATE TABLE employee_rosters(tenant_id, site_id, employee_id, roster_date, shift_id, status);
            CREATE TABLE shifts(id, tenant_id, is_off_day);
            INSERT INTO shifts VALUES(10, 1, 0), (11, 1, 1);
            CREATE TABLE assignments(id, tenant_id, site_id, employee_id);
            CREATE TABLE leave_requests(assignment_id, date_from, date_to, status);
        """)
        day = "2026-09-17"
        conn.executemany("INSERT INTO attendance_events VALUES(?,?,?,?,?,?)", [
            (1, 10, 1, day, "checkin", "accepted"),
            (1, 10, 1, day, "checkin", "accepted"),  # one Employee, not two events
            (1, 10, 1, day, "checkout", "void"),
            (1, 10, 2, day, "checkin", "accepted"),
            (1, 10, 2, day, "checkout", "accepted"),
            (1, 10, 3, day, "checkin", "rejected"),
            (1, 10, 4, "2026-09-16", "checkin", "accepted"),
            (1, 11, 3, day, "checkin", "accepted"),
            (2, 10, 3, day, "checkin", "accepted"),
            (1, 10, 8, day, "checkin", "superseded"),
        ])
        conn.executemany("INSERT INTO employee_rosters VALUES(?,?,?,?,?,?)", [
            (1, 10, employee, day, 10, "scheduled") for employee in (1, 2, 3, 3, 4, 5, 8)
        ] + [(1, 10, 6, day, 11, "scheduled"), (1, 10, 7, day, 10, "cancelled"),
             (1, 11, 9, day, 10, "scheduled"), (2, 10, 9, day, 10, "scheduled"),
             (1, 10, 9, "2026-09-16", 10, "scheduled")])
        conn.executemany("INSERT INTO assignments VALUES(?,?,?,?)", [(5, 1, 10, 5), (8, 1, 10, 8), (3, 2, 10, 3)])
        conn.executemany("INSERT INTO leave_requests VALUES(?,?,?,?)", [
            (5, day, day, "approved"), (8, day, day, "pending"), (3, day, day, "approved")
        ])
        result = live_presence_projection(conn, tenant_id=1, site_id=10, work_date=day)
        assert result == {"work_date": day, "present": 1, "not_arrived": 3}
        assert live_presence_projection(conn, tenant_id=1, site_id=99, work_date=day) == {
            "work_date": day, "present": 0, "not_arrived": 0,
        }


def test_header_coordinates_accept_zero_and_omit_address():
    from types import SimpleNamespace
    from jinja2 import Environment, FileSystemLoader, select_autoescape

    env = Environment(loader=FileSystemLoader("templates"), autoescape=select_autoescape(["html"]))
    env.globals["url_for"] = lambda endpoint, **kwargs: "/" + endpoint
    template = env.get_template("dashboard/projects/_header.html")
    context = SimpleNamespace(site_id=10, site={"latitude": 0, "longitude": 0, "address": "Do not display", "is_active": 1})
    html = template.render(project_context=context, project_presence={"present": 2, "not_arrived": 3, "updated_at": "17-09-2026 10:00"})
    assert "0, 0" in html and "Do not display" not in html
    assert "Hadir live" in html and "Belum hadir" in html
    context.site = {"latitude": None, "longitude": None}
    html = template.render(project_context=context, project_presence=None)
    assert "Belum diatur" in html and "data-project-presence-url" not in html
