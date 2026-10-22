import re

import pytest
from services.roster_matrix_service import build_roster_matrix
import app as presensi
from tests.test_shift_employee_canonical_r1b import r1b_db
from tests.test_roster_selected_copy import _sources
from tests.test_shift_rotation_routes_rcr3a import _enable_http_actor, _login
from tests.test_shift_rotation_ui_rcr3b import _flask_app


def test_build_roster_matrix_calendar_bounds():
    # September 2026 has 30 days
    matrix = build_roster_matrix([], [], month_key="2026-09")
    assert matrix["year"] == 2026
    assert matrix["month"] == 9
    assert matrix["days_in_month"] == 30
    assert len(matrix["days"]) == 30
    assert matrix["days"][0]["date"] == "2026-09-01"
    assert matrix["days"][-1]["date"] == "2026-09-30"

    # February 2024 has 29 days (leap year)
    matrix_leap = build_roster_matrix([], [], month_key="2024-02")
    assert matrix_leap["days_in_month"] == 29
    assert len(matrix_leap["days"]) == 29

    # February 2026 has 28 days
    matrix_feb = build_roster_matrix([], [], month_key="2026-02")
    assert matrix_feb["days_in_month"] == 28
    assert len(matrix_feb["days"]) == 28


def test_build_roster_matrix_employee_schedule_and_totals():
    assignments = [
        {"assignment_id": 1, "employee_user_id": 10, "employee_name": "Cevi Priyaji", "job_title": "Danru"},
        {"assignment_id": 2, "employee_user_id": 11, "employee_name": "Budi Chief", "job_title": "Chief"},
        {"assignment_id": 3, "employee_user_id": 12, "employee_name": "Susi Secwan", "job_title": "Secwan"},
    ]
    rosters = [
        # Cevi: Day 1 Pagi, Day 2 Malam, Day 3 Off
        {"id": 101, "employee_user_id": 10, "roster_date": "2026-09-01", "shift_code": "P", "shift_name": "Pagi", "is_off_day": 0, "status": "scheduled"},
        {"id": 102, "employee_user_id": 10, "roster_date": "2026-09-02", "shift_code": "M", "shift_name": "Malam", "is_off_day": 0, "status": "scheduled"},
        {"id": 103, "employee_user_id": 10, "roster_date": "2026-09-03", "shift_code": "O", "shift_name": "Libur", "is_off_day": 1, "status": "scheduled"},
        # Chief: Day 1 Pagi, Day 2 Pagi
        {"id": 104, "employee_user_id": 11, "roster_date": "2026-09-01", "shift_code": "P", "shift_name": "Pagi", "is_off_day": 0, "status": "scheduled"},
        {"id": 105, "employee_user_id": 11, "roster_date": "2026-09-02", "shift_code": "P", "shift_name": "Pagi", "is_off_day": 0, "status": "scheduled"},
    ]

    matrix = build_roster_matrix(rosters, assignments, month_key="2026-09", project_name="Indragraha Nusaplasindo")

    # Order should put Chief first, then Danru, then Secwan
    assert len(matrix["rows"]) == 3
    assert matrix["rows"][0]["employee_name"] == "Budi Chief"
    assert matrix["rows"][0]["job_title"] == "Chief"
    assert matrix["rows"][1]["employee_name"] == "Cevi Priyaji"
    assert matrix["rows"][1]["job_title"] == "Danru"
    assert matrix["rows"][2]["employee_name"] == "Susi Secwan"
    assert matrix["rows"][2]["job_title"] == "Secwan"

    # Cevi's totals
    cevi = matrix["rows"][1]
    assert cevi["total_hk"] == 2
    assert cevi["total_off"] == 1
    assert "2026-09-01" in cevi["cells"]
    assert cevi["cells"]["2026-09-01"]["shift_code"] == "P"
    assert cevi["cells"]["2026-09-01"]["badge_class"] == "shift-badge-pagi"
    assert cevi["cells"]["2026-09-03"]["shift_code"] == "O"
    assert cevi["cells"]["2026-09-03"]["is_off"] is True
    assert cevi["cells"]["2026-09-03"]["badge_class"] == "shift-badge-off"

    # Grand total HK
    # Chief (2) + Cevi (2) + Susi (0) = 4
    assert matrix["grand_total_hk"] == 4
    assert matrix["grand_total_off"] == 1

    # Daily totals
    d1 = matrix["daily_totals"]["2026-09-01"]
    assert d1["working_count"] == 2  # Chief + Cevi
    assert d1["off_count"] == 0
    assert d1["shift_counts"]["P"] == 2

    d3 = matrix["daily_totals"]["2026-09-03"]
    assert d3["working_count"] == 0
    assert d3["off_count"] == 1
    assert d3["shift_counts"]["O"] == 1

    # Legend check
    legend_codes = [item["code"] for item in matrix["legend"]]
    assert "P" in legend_codes
    assert "M" in legend_codes
    assert "O" in legend_codes

    # Header shift strip: sequential codes separated by ' | '
    assert matrix["header_shift_strip"] == "P | M | OFF"
    assert matrix["header_shift_codes"] == ["P", "M", "OFF"]


def test_build_roster_matrix_header_shift_strip_custom_sequence():
    shift_options = [
        {"code": "SR", "name": "Shift Reguler", "start_time": "08:00", "is_off_day": 0},
        {"code": "SM", "name": "Shift Malam", "start_time": "20:00", "is_off_day": 0},
    ]
    matrix = build_roster_matrix([], shift_options=shift_options, month_key="2026-09")
    assert matrix["header_shift_strip"] == "SR | SM | OFF"
    assert matrix["header_shift_codes"] == ["SR", "SM", "OFF"]

    # 3 work shifts + off
    shift_options_3 = [
        {"code": "P", "name": "Shift Pagi", "start_time": "07:00", "is_off_day": 0},
        {"code": "S", "name": "Shift Siang", "start_time": "15:00", "is_off_day": 0},
        {"code": "M", "name": "Shift Malam", "start_time": "23:00", "is_off_day": 0},
    ]
    matrix_3 = build_roster_matrix([], shift_options=shift_options_3, month_key="2026-09")
    assert matrix_3["header_shift_strip"] == "P | S | M | OFF"
    assert matrix_3["header_shift_codes"] == ["P", "S", "M", "OFF"]


def test_roster_matrix_ui_rendering(r1b_db):
    _sources()
    _enable_http_actor()

    url_daily = '/dashboard/admin/rosters?roster_tab=daily&month=2026-09&site_id=91200'
    url_list = '/dashboard/admin/rosters/table?roster_tab=daily&month=2026-09&site_id=91200'
    url_add = '/dashboard/admin/rosters/add?roster_tab=daily&site_id=91200'

    with _flask_app().test_client() as client:
        _login(client)

        unscoped = client.get('/dashboard/admin/rosters?roster_tab=daily&month=2026-09').get_data(as_text=True)
        assert 'class="matrix-row"' not in unscoped

        # 1. Test Daily Roster Tab
        res_daily = client.get(url_daily)
        assert res_daily.status_code == 200
        html_daily = res_daily.get_data(as_text=True)

        # Matrix and operational result list have separate pages; the old
        # local-storage view switcher no longer owns either surface.
        assert re.search(r"<[^>]+data-roster-view-toggle(?:\s|=|>)", html_daily) is None
        assert re.search(r"<[^>]+data-roster-view-panel(?:\s|=|>)", html_daily) is None
        assert 'aria-label="Navigasi Roster"' in html_daily
        assert html_daily.index('>Matriks Roster</a>') < html_daily.index('>Tabel Roster</a>') < html_daily.index('>Add Roster</a>')

        # Matrix table structure exists
        assert 'class="roster-matrix-table"' in html_daily
        assert 'sticky-col col-no' in html_daily
        assert 'sticky-col col-emp-compact' in html_daily
        assert 'matrix-emp-compact' in html_daily
        assert 'matrix-emp-name' in html_daily
        assert 'matrix-emp-job' in html_daily
        assert 'matrix-hk-stat' in html_daily
        assert 'PENGESAHAN OPERASIONAL' in html_daily
        assert 'class="table-wrap roster-list-table"' not in html_daily

        # 2. Test Combined / List Roster Tab
        res_list = client.get(url_list)
        assert res_list.status_code == 200
        html_list = res_list.get_data(as_text=True)

        assert re.search(r"<[^>]+data-roster-view-toggle(?:\s|=|>)", html_list) is None
        assert re.search(r"<[^>]+data-roster-view-panel(?:\s|=|>)", html_list) is None

        # Dedicated Table page owns the roster result list.
        assert 'class="roster-matrix-table"' not in html_list
        assert 'class="table-wrap roster-list-table"' in html_list
        assert 'Daftar Hasil Roster' in html_list

        # Shift Legend is read-only; Setup Shift remains available through roster authoring.
        assert 'KODE &amp; JAM SHIFT' in html_daily
        assert 'data-modal-open="matrixShiftSetupModal"' not in html_daily
        assert 'id="matrixShiftSetupModal"' in html_daily
        assert 'id="btnMatrixShiftAddRow"' in html_daily
        assert 'id="btnSaveMatrixShiftSetup"' in html_daily

        add_res = client.get(url_add)
        assert add_res.status_code == 200
        html_add = add_res.get_data(as_text=True)
        assert 'data-daily-roster-authoring' in html_add
        assert 'class="roster-matrix-table"' not in html_add
        assert 'class="table-wrap roster-list-table"' not in html_add


def test_roster_matrix_shift_setup_save_api(r1b_db):
    _sources()
    _enable_http_actor()

    with _flask_app().test_client() as client:
        _login(client)

        payload = {
            "csrf_token": "csrf-rcr3a",
            "site_id": 91200,
            "month": "2026-09",
            "shifts": [
                {
                    "name": "Shift Pagi",
                    "code": "SP",
                    "start_time": "07:00",
                    "end_time": "15:00",
                    "grace_minutes": 10,
                    "minimum_work_minutes": 0,
                    "is_off_day": 0,
                },
                {
                    "name": "Shift Malam",
                    "code": "SM",
                    "start_time": "23:00",
                    "end_time": "07:00",
                    "grace_minutes": 10,
                    "minimum_work_minutes": 0,
                    "is_off_day": 0,
                },
            ],
        }

        res = client.post(
            "/dashboard/admin/rosters/shift-setup/save",
            json=payload,
            headers={
                "X-Requested-With": "XMLHttpRequest",
                "X-CSRF-Token": "csrf-rcr3a",
            },
        )
        assert res.status_code == 200, res.get_json()
        data = res.get_json()
        assert data["ok"] is True
        assert data["saved_count"] == 2
        assert len(data["shifts"]) == 2

        # Verify updating an existing shift
        created_id = data["shifts"][0]["id"]
        update_payload = {
            "csrf_token": "csrf-rcr3a",
            "site_id": 91200,
            "month": "2026-09",
            "shifts": [
                {
                    "id": created_id,
                    "name": "Shift Pagi",
                    "code": "SP",
                    "start_time": "06:30",
                    "end_time": "14:30",
                    "grace_minutes": 15,
                    "minimum_work_minutes": 0,
                    "is_off_day": 0,
                }
            ],
        }
        res_update = client.post(
            "/dashboard/admin/rosters/shift-setup/save",
            json=update_payload,
            headers={
                "X-Requested-With": "XMLHttpRequest",
                "X-CSRF-Token": "csrf-rcr3a",
            },
        )
        assert res_update.status_code == 200
        update_data = res_update.get_json()
        assert update_data["ok"] is True
        assert update_data["shifts"][0]["action"] == "updated"


def test_build_roster_matrix_filters_shifts_by_project_and_employee_scope():
    assignments = [
        {"assignment_id": 101, "employee_id": 21, "employee_name": "Agus Security", "job_title": "Security", "site_id": 13},
        {"assignment_id": 102, "employee_id": 22, "employee_name": "Bambang Danru", "job_title": "Danru", "site_id": 13},
    ]
    rosters = [
        {"id": 1, "employee_id": 21, "roster_date": "2026-10-01", "shift_code": "SP", "shift_name": "Shift Pagi", "is_off_day": 0, "status": "scheduled", "site_id": 13},
        {"id": 2, "employee_id": 22, "roster_date": "2026-10-01", "shift_code": "O", "shift_name": "Libur Kerja", "is_off_day": 1, "status": "scheduled", "site_id": 13},
    ]
    shift_options = [
        # Shift Pagi for Site 13
        {"id": 1, "name": "Shift Pagi", "code": "SP", "scope_type": "SITE", "site_id": 13, "is_off_day": 0, "start_time": "07:00", "end_time": "15:00"},
        # Shift Malam for Site 13
        {"id": 2, "name": "Shift Malam", "code": "SM", "scope_type": "SITE", "site_id": 13, "is_off_day": 0, "start_time": "15:00", "end_time": "23:00"},
        # Shift Consultant: EMPLOYEE scope for employee 10 from Head Office (site 1)
        {"id": 19, "name": "Shift Consultant", "code": "SC", "scope_type": "EMPLOYEE", "employee_id": 10, "site_id": None, "scope_site_id": 1, "is_off_day": 0, "start_time": "11:45", "end_time": "18:00"},
        # Shift Reguler for Head Office (site 1)
        {"id": 16, "name": "Pagi Reguler", "code": "PR", "scope_type": "SITE", "site_id": 1, "is_off_day": 0, "start_time": "07:00", "end_time": "18:00"},
        # Libur for Site 13
        {"id": 20, "name": "Libur Kerja", "code": "OFF", "scope_type": "SITE", "site_id": 13, "is_off_day": 1, "start_time": "00:00", "end_time": "00:00"},
    ]

    matrix = build_roster_matrix(
        rosters,
        assignments,
        month_key="2026-10",
        shift_options=shift_options,
        site_id=13,
    )

    legend_names = [item["name"] for item in matrix["legend"]]
    legend_codes = [item["code"] for item in matrix["legend"]]

    # Shift Consultant (Head Office employee 10) and Pagi Reguler (Site 1) MUST NOT be present
    assert "Shift Consultant" not in legend_names
    assert "SC" not in legend_codes
    assert "Pagi Reguler" not in legend_names
    assert "PR" not in legend_codes

    # Site 13 shifts MUST be present
    assert "Shift Pagi" in legend_names
    assert "Shift Malam" in legend_names
    assert "SP" in legend_codes
    assert "SM" in legend_codes
    assert "O" in legend_codes

    # Header shift strip must only contain Site 13 shifts
    assert "SC" not in matrix["header_shift_strip"]
    assert "PR" not in matrix["header_shift_strip"]
    assert "SP" in matrix["header_shift_strip"]
    assert "SM" in matrix["header_shift_strip"]
    assert "OFF" in matrix["header_shift_strip"]


def test_roster_matrix_shift_legend_ui_compact_and_single_row_badge():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent

    # 1. Template table check
    table_tmpl = (root / "templates/dashboard/_roster_matrix_table.html").read_text(encoding="utf-8")
    assert 'class="matrix-legend-table"' in table_tmpl
    assert 'class="matrix-shift-badge {{ item.badge_class }}"' in table_tmpl

    # 2. admin_rosters.html CSS check
    admin_rosters_css = (root / "templates/dashboard/admin_rosters.html").read_text(encoding="utf-8")
    assert ".matrix-legend-table .matrix-shift-badge" in admin_rosters_css
    assert "white-space: nowrap !important;" in admin_rosters_css
    assert "word-break: keep-all !important;" in admin_rosters_css
    assert "padding: 3.5px 8px;" in admin_rosters_css

    # 3. roster_workspace.css check
    workspace_css = (root / "static/css/roster_workspace.css").read_text(encoding="utf-8")
    assert ".matrix-legend-table .matrix-shift-badge" in workspace_css
    assert "white-space: nowrap !important;" in workspace_css
