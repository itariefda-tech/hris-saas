"""F05-F09 regression: disposable fixtures, no operational database."""
import csv
from datetime import datetime, timezone
import io
import re
import sqlite3
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

import app as presensi
from project_workspace import queries
from tests.test_project_workspace import project_workspace_db, _login


BASE = "/dashboard/admin/projects/901"
FILTER = "from=2026-09-07&to=2026-09-07&period=2026-09"


def _client():
    application = presensi.create_app()
    application.config.update(TESTING=True)
    client = application.test_client()
    _login(client)
    return client


def _context():
    return SimpleNamespace(tenant_id=901, site_id=901, site_name="Synthetic",
                           client_id=901, allowed_modules=("attendance", "work_time", "workforce", "scheduling"),
                           site={"timezone": "Asia/Jakarta"})


def _events(conn, count, *, tenant=901, site=901, prefix="bulk"):
    conn.executemany(
        """INSERT INTO attendance_events
           (idempotency_key, tenant_id, site_id, employee_id, event_type, event_source,
            event_time, work_date, event_status, raw_payload_json, created_at)
           VALUES (?, ?, ?, 901, 'checkin', 'synthetic', '2026-09-07 08:00:00',
                   '2026-09-07', 'accepted', '{}', CURRENT_TIMESTAMP)""",
        [(f"{prefix}-{index}", tenant, site) for index in range(count)],
    )


def _csv_ids(response):
    lines = response.get_data(as_text=True).lstrip("\ufeff").splitlines()
    header = next(i for i, line in enumerate(lines) if line.startswith("work_date,employee,"))
    return [int(row["event_id"]) for row in csv.DictReader(io.StringIO("\n".join(lines[header:])))]


def test_not_arrived_is_not_final_absence(project_workspace_db):
    with presensi._db_connect() as conn:
        conn.execute("DELETE FROM attendance_events WHERE tenant_id=901 AND site_id=901")
        conn.execute("DELETE FROM leave_requests WHERE assignment_id=901")
        result = queries.overview_projection(_context(), [], conn, "2026-09-07")
    assert result["not_arrived_today"] == 1
    assert "alpa_today" not in result
    assert result["status"] == "AVAILABLE"


def test_overview_site_today_is_independent_of_historical_report_filter(project_workspace_db, monkeypatch):
    instant = datetime(2026, 9, 6, 18, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(presensi, "_attendance_local_now", lambda zone: instant.astimezone(ZoneInfo(zone)))
    # Simulate a host whose calendar is still yesterday.
    monkeypatch.setattr(presensi, "_today_key", lambda: "2026-09-06")
    client = _client()
    overview = client.get(BASE + "?from=2026-08-01&to=2026-08-01").get_data(as_text=True)
    assert "Ringkasan hari ini: 07-09-2026" in overview
    assert "Asia/Jakarta" in overview
    assert re.search(r"Hadir Hari Ini</span>\s*<strong>1</strong>", overview)
    assert "Belum Hadir" in overview and "bukan keputusan Alpa" in overview
    assert "Mangkir / Alpa" not in overview
    assert "Project Operational Report" not in overview
    assert "Buka Reports" in overview
    assert "/attendance?from=2026-09-07&amp;to=2026-09-07" in overview
    report = client.get(BASE + "/reports?from=2026-08-01&to=2026-08-01").get_data(as_text=True)
    assert "Project Operational Report" in report
    assert "Tren Kehadiran" not in report and "Hadir Hari Ini" not in report
    assert "Advanced Reports" not in report
    assert re.search(r'class="project-nav-tab active" href="/dashboard/admin/projects/901/reports"[^>]*aria-current="page"', report)
    assert 'value="2026-08-01"' in report
    default_report = client.get(BASE + "/reports").get_data(as_text=True)
    assert 'value="2026-09-07"' in default_report
    assert client.get(BASE + "/presence").json["work_date"] == "2026-09-07"


def test_overview_query_failures_are_unavailable_and_log_no_private_details(project_workspace_db, caplog):
    class FaultConnection:
        def __init__(self, connection, needle):
            self.connection, self.needle = connection, needle

        def execute(self, sql, *args):
            if self.needle in sql:
                raise sqlite3.OperationalError("PRIVATE_PAYROLL_SECRET synthetic")
            return self.connection.execute(sql, *args)

    cases = (
        ("FROM attendance_events", {"presence", "trend", "activities"}, ("present_today", "not_arrived_today")),
        ("FROM attendance_calculations", {"late"}, ("late_today",)),
        ("FROM leave_requests", {"presence", "leave", "alerts"}, ("leave_today",)),
        ("FROM overtime_requests", {"overtime", "alerts"}, ("total_overtime_minutes", "overtime_display")),
        ("FROM assignments", {"turnover"}, ("turnover_rate", "turnover_rate_display")),
        ("FROM employee_rosters", {"presence", "trend", "alerts"}, ("not_arrived_today",)),
    )
    conn = presensi._db_connect()
    try:
        for needle, unavailable, metrics in cases:
            result = queries.overview_projection(_context(), [{"contract_status": "ACTIVE"}],
                                                 FaultConnection(conn, needle), "2026-09-07")
            assert unavailable <= set(result["unavailable_metrics"]), (needle, result)
            assert result["status"] == "UNAVAILABLE"
            for metric in metrics:
                assert result[metric] is None
            if "alerts" in unavailable:
                assert result["operational_alerts"] == []
    finally:
        conn.close()
    assert "project_overview_unavailable" in caplog.text
    assert "PRIVATE_PAYROLL_SECRET" not in caplog.text


def test_overview_and_presence_recover_from_query_failure(project_workspace_db, monkeypatch):
    real = queries.live_presence_projection
    def fail(*args, **kwargs):
        raise sqlite3.OperationalError("PRIVATE_TOKEN")
    monkeypatch.setattr(queries, "live_presence_projection", fail)
    client = _client()
    page = client.get(BASE)
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "Sebagian data tidak tersedia" in html and "Coba lagi" in html
    assert re.search(r"Hadir Hari Ini</span>\s*<strong>—</strong>", html)
    assert "PRIVATE_TOKEN" not in html
    unavailable = client.get(BASE + "/presence")
    assert unavailable.status_code == 503 and unavailable.json["unavailable"] is True
    assert unavailable.headers["Cache-Control"] == "no-store"
    monkeypatch.setattr(queries, "live_presence_projection", real)
    assert client.get(BASE + "/presence").status_code == 200
    assert "Sebagian data tidak tersedia" not in client.get(BASE).get_data(as_text=True)


def test_workforce_failure_never_looks_empty_or_healthy(project_workspace_db, monkeypatch):
    def fail(*args, **kwargs):
        raise sqlite3.OperationalError("synthetic")
    monkeypatch.setattr(queries, "workforce_projection", fail)
    html = _client().get(BASE).get_data(as_text=True)
    assert re.search(r"Active Manpower</span>\s*<strong>—</strong>", html)
    assert "Data posisi tidak tersedia" in html
    assert "Alert tidak tersedia" in html
    assert "Tidak ada alert pada domain yang dapat diakses" not in html
    assert _client().get(BASE + "/workforce").status_code == 503


def test_default_reporting_month_follows_site_at_month_boundary(project_workspace_db, monkeypatch):
    instant = datetime(2026, 9, 30, 16, 30, tzinfo=timezone.utc)
    monkeypatch.setattr(presensi, "_attendance_local_now", lambda zone: instant.astimezone(ZoneInfo(zone)))
    monkeypatch.setattr(presensi, "_today_key", lambda: "2026-09-30")
    client = _client()
    for zone, expected_date, expected_period in (
        ("Asia/Jakarta", "2026-09-30", "2026-09"),
        ("Asia/Jayapura", "2026-10-01", "2026-10"),
    ):
        with sqlite3.connect(project_workspace_db) as conn:
            conn.execute("UPDATE sites SET timezone=? WHERE id=901 AND tenant_id=901", (zone,))
        report = client.get(BASE + "/reports").get_data(as_text=True)
        assert f'value="{expected_date}"' in report
        assert f'value="{expected_period}"' in report
        assert client.get(BASE + "/presence").json["work_date"] == expected_date


def test_attendance_pagination_and_export_cover_all_rows_with_stable_cutoff(project_workspace_db):
    with sqlite3.connect(project_workspace_db) as conn:
        _events(conn, 5001)
        _events(conn, 1, tenant=902, site=902, prefix="foreign")
        _events(conn, 1, tenant=901, site=904, prefix="sibling")
        expected = {row[0] for row in conn.execute(
            "SELECT id FROM attendance_events WHERE tenant_id=901 AND site_id=901")}
    assert len(expected) == 5002
    with presensi._db_connect() as conn:
        first = queries.attendance_projection(conn, tenant_id=901, site_id=901,
                                             date_from="2026-09-07", date_to="2026-09-07")
        cutoff = first["snapshot_id"]
        assert first["event_count"] == 5002 and first["total_pages"] == 51
        _events(conn, 1, prefix="after-cutoff")
        conn.commit()
        seen = []
        for page in range(1, 52):
            projection = queries.attendance_projection(conn, tenant_id=901, site_id=901,
                date_from="2026-09-07", date_to="2026-09-07", page=page, snapshot_id=cutoff)
            seen.extend(row["id"] for row in projection["rows"])
        assert len(seen) == len(set(seen)) == 5002 and set(seen) == expected
        assert projection["row_start"] == 5001 and projection["row_end"] == 5002
    client = _client()
    for suffix in ("/attendance", "/reports"):
        html = client.get(BASE + suffix + "?" + FILTER + f"&snapshot={cutoff}").get_data(as_text=True)
        assert "dari 5002" in html and 'rel="next"' in html
        next_url = re.search(r'rel="next" href="([^"]+)"', html).group(1).replace("&amp;", "&")
        assert "snapshot=" in next_url and "period=2026-09" in next_url
        assert client.get(next_url).status_code == 200
        assert "bagian 1/2" in html and "bagian 2/2" in html
    base_export = BASE + "/reports/attendance.csv?" + FILTER + f"&snapshot={cutoff}"
    rejected = client.get(base_export)
    assert rejected.status_code == 400 and rejected.json["error"] == "export_requires_parts"
    parts = [client.get(base_export + f"&part={part}") for part in (1, 2)]
    assert [response.status_code for response in parts] == [200, 200]
    assert [len(_csv_ids(response)) for response in parts] == [5000, 2]
    exported = _csv_ids(parts[0]) + _csv_ids(parts[1])
    assert len(exported) == len(set(exported)) == 5002 and set(exported) == expected
    for number, response in enumerate(parts, 1):
        assert response.headers["X-Report-Total-Rows"] == "5002"
        assert response.headers["X-Report-Total-Parts"] == "2"
        assert response.headers["X-Report-Snapshot-ID"] == str(cutoff)
        assert f"part-{number}-of-2.csv" in response.headers["Content-Disposition"]
        assert response.headers["Cache-Control"] == "no-store"
    assert client.get(base_export + "&part=3").status_code == 400
    assert client.get(BASE + "/reports/attendance.csv?" + FILTER + "&part=2").status_code == 400
    with sqlite3.connect(project_workspace_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM attendance_events WHERE tenant_id=901 AND site_id=901").fetchone()[0] == 5003


def test_report_parameters_empty_export_and_permissions(project_workspace_db, monkeypatch):
    client = _client()
    for parameter in ("page=0", "page=-1", "snapshot=-1", "snapshot=no", "page=1.5", "page="):
        assert client.get(BASE + "/reports?" + parameter).status_code == 400
    for parameter in ("part=0", "part=-1", "part=abc", "snapshot=-1", "part=9999999999999999999999999999999"):
        assert client.get(BASE + "/reports/attendance.csv?" + parameter).status_code == 400
    empty = client.get(BASE + "/reports/attendance.csv?from=2025-01-01&to=2025-01-01")
    assert empty.status_code == 200 and empty.headers["X-Report-Total-Rows"] == "0"
    assert empty.headers["X-Report-Exported-Rows"] == "0"
    monkeypatch.setattr(presensi, "_effective_permissions_for", lambda user: {"view_attendance": True})
    assert client.get(BASE + "/reports/attendance.csv?part=1&snapshot=999999").status_code == 403
    html = client.get(BASE + "/attendance").get_data(as_text=True)
    assert "Export Attendance CSV" not in html
    assert 'href="/dashboard/admin/projects/901/reports"' not in html


def test_csv_formula_protection_survives_pagination(project_workspace_db):
    with sqlite3.connect(project_workspace_db) as conn:
        conn.execute("UPDATE employees SET full_name='=FORMULA_TEST' WHERE id=901 AND tenant_id=901")
    response = _client().get(BASE + "/reports/attendance.csv?" + FILTER)
    assert response.status_code == 200 and "'=FORMULA_TEST" in response.get_data(as_text=True)
