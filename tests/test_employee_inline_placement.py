import sqlite3
from pathlib import Path

import app as presensi
import pytest
from tests.test_employee_bulk_phase_h import (
    employee_bulk_phase_h_browser,
    employee_bulk_phase_h_db,
)
from tests.test_employee_import_phase10_playwright_e2e import (
    _launch_chromium,
    _login as browser_login,
    sync_playwright,
)
from tests.test_employee_readiness_phase_b import (
    _login,
    employee_readiness_phase_b_db,
)


def _seed_organization_masters(db_path, tenant_id=1, foreign_tenant_id=2):
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        INSERT INTO departments (
            id, tenant_id, name, is_active, status, created_at
        ) VALUES (9011, ?, 'Operations', 1, 'ACTIVE', CURRENT_TIMESTAMP),
                 (9013, ?, 'Finance', 1, 'ACTIVE', CURRENT_TIMESTAMP),
                 (9021, ?, 'Foreign Tenant', 1, 'ACTIVE', CURRENT_TIMESTAMP)
        """
        , (tenant_id, tenant_id, foreign_tenant_id)
    )
    conn.execute(
        """
        INSERT INTO positions (
            id, tenant_id, name, department_id, organization_unit_id,
            is_active, status, created_at
        ) VALUES (9012, ?, 'Operator', 9011, 9011, 1, 'ACTIVE', CURRENT_TIMESTAMP),
                 (9014, ?, 'Finance Officer', 9013, 9013, 1, 'ACTIVE', CURRENT_TIMESTAMP),
                 (9022, ?, 'Foreign Position', 9021, 9021, 1, 'ACTIVE', CURRENT_TIMESTAMP)
        """
        , (tenant_id, tenant_id, foreign_tenant_id)
    )
    conn.commit()
    conn.close()


def test_inline_placement_ui_is_draft_only_and_auto_saves_without_apply_button():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/admin_employees.html").read_text(encoding="utf-8")
    script = (root / "static/js/employee_inline_placement.js").read_text(encoding="utf-8")

    action_menu = template.split('data-employee-action-menu role="menu"', 1)[1]
    assert action_menu.index(">Detail</a>") < action_menu.index(">Editabel posisi</button>")
    assert action_menu.index(">Editabel posisi</button>") < action_menu.index(">Aktifkan Kesiapan</button>")
    assert 'employee_status|lower == "draft"' in template
    assert "data-inline-placement-department" in template
    assert "data-inline-placement-position" in template
    assert "data-inline-placement-status" in template
    assert 'department?.addEventListener("change"' in script
    assert 'position?.addEventListener("change"' in script
    assert 'fetch(row.dataset.inlinePlacementEndpoint' in script
    assert "data-inline-activation-trigger" in template
    assert "activationReadinessEndpoint" in script
    assert "expected_readiness_version: readiness.readiness_version" in script
    assert "data-inline-placement-apply" not in template
    assert "Apply" not in script


def test_employee_list_groups_department_above_position_and_separates_assignment():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/admin_employees.html").read_text(encoding="utf-8")

    assert '("department-position", "Department / Jabatan")' in template
    assert '("assignment", "Assignment")' in template
    assert '<th class="employee-view-compact" data-column-key="department-position">Department / Jabatan</th>' in template
    assert '<th data-column-key="assignment">Assignment</th>' in template

    structure_cell = template.split('<td class="employee-view-compact" data-column-key="department-position">', 1)[1].split("</td>", 1)[0]
    assert structure_cell.index('data-inline-placement-display="department"') < structure_cell.index(
        'data-inline-placement-display="position"'
    )
    assert "employee-assignment-value" not in structure_cell

    assignment_cell = template.split('<td data-column-key="assignment">', 1)[1].split("</td>", 1)[0]
    assert "employee-assignment-value" in assignment_cell
    assert ".employee-list-table tbody td .employee-assignment-value," in template
    assert "font-family: inherit; font-size: 13px; line-height: 1.4;" in template


def test_employee_list_declares_compact_and_single_row_view_contracts():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/admin_employees.html").read_text(encoding="utf-8")
    script = (root / "static/js/employee_inline_placement.js").read_text(encoding="utf-8")

    assert 'data-employee-view-mode="compact"' in template
    assert 'aria-label="Ringkas"' in template
    assert 'data-employee-view-mode="straight"' in template
    assert 'aria-label="Satu Baris"' in template
    assert "hris.employeeList.ViewMode.v1" in template
    assert 'data-view-mode="compact"' in template
    for field_key in (
        "employee-number",
        "join-date",
        "employee-name",
        "work-email",
        "department",
        "position",
    ):
        assert f'data-field-key="{field_key}"' in template
    assert 'data-inline-placement-controls="compact"' in template
    assert 'data-inline-placement-controls="straight"' in template
    assert 'data-employee-table-scroll data-view-mode="straight" tabindex="0" role="region"' in template
    assert '.employee-table-wrap[data-view-mode="straight"] {' in template
    assert 'scrollbar-gutter: stable;' in template
    assert '.employee-list-table[data-view-mode="straight"] {' in template
    assert '[data-field-key="work-email"]' in template
    assert '.col-freeze-no' in template
    assert '.col-freeze-name' in template
    assert '.col-freeze-action' in template
    assert 'position: sticky;' in template
    assert 'right: 0;' in template
    assert 'left: 0;' in template
    assert 'employeeTableScroll.dataset.viewMode = nextMode;' in template
    assert 'employeeTableScroll.scrollLeft = 0;' in template
    assert 'root.dataset.employeeListView === "straight"' in script
    assert 'document.addEventListener("employee-list-view-change"' in script


def test_employee_bulk_header_and_row_checkboxes_share_the_compact_size():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/admin_employees.html").read_text(encoding="utf-8")

    assert ".employee-bulk-checkbox input," in template
    assert ".employee-bulk-selection-label input { width: 17px; height: 17px;" in template


def test_inline_placement_updates_canonical_draft_employment_and_history(
    employee_readiness_phase_b_db,
):
    _seed_organization_masters(employee_readiness_phase_b_db)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)
        response = client.post(
            "/dashboard/admin/employees/80102/placement",
            json={"department_id": 9011, "position_id": 9012},
            headers={"X-CSRF-Token": "csrf-phase-b"},
        )

    assert response.status_code == 200
    assert response.get_json()["data"] | {
        "department_id": 9011,
        "department_name": "Operations",
        "position_id": 9012,
        "position_name": "Operator",
    } == response.get_json()["data"]
    conn = sqlite3.connect(employee_readiness_phase_b_db)
    row = conn.execute(
        """SELECT employment_status, department_id, organization_unit_id,
                  department_name, position_id, position_name
           FROM employee_employments WHERE employee_id = 80102"""
    ).fetchone()
    history_count = conn.execute(
        "SELECT COUNT(*) FROM employee_employment_histories WHERE employee_id = 80102 AND change_type = 'employment_update'"
    ).fetchone()[0]
    conn.close()
    assert row == ("draft", 9011, 9011, "Operations", 9012, "Operator")
    assert history_count == 1


def test_inline_placement_rejects_active_and_cross_tenant_position(
    employee_readiness_phase_b_db,
):
    _seed_organization_masters(employee_readiness_phase_b_db)
    conn = sqlite3.connect(employee_readiness_phase_b_db)
    conn.execute(
        "UPDATE employee_employments SET employment_status='active' WHERE employee_id=80101"
    )
    conn.commit()
    conn.close()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)
        active_response = client.post(
            "/dashboard/admin/employees/80101/placement",
            json={"department_id": 9011, "position_id": 9012},
            headers={"X-CSRF-Token": "csrf-phase-b"},
        )
        foreign_response = client.post(
            "/dashboard/admin/employees/80102/placement",
            json={"department_id": 9011, "position_id": 9022},
            headers={"X-CSRF-Token": "csrf-phase-b"},
        )

    assert active_response.status_code == 422
    assert active_response.get_json()["details"]["required_flow"] == "employee_movement"
    assert foreign_response.status_code == 422
    assert foreign_response.get_json()["details"]["field"] == "position_id"


def test_inline_placement_activation_uses_fresh_readiness_and_hides_after_success(
    employee_readiness_phase_b_db,
):
    _seed_organization_masters(employee_readiness_phase_b_db)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)
        placement = client.post(
            "/dashboard/admin/employees/80101/placement",
            json={"department_id": 9011, "position_id": 9012},
            headers={"X-CSRF-Token": "csrf-phase-b"},
        )
        readiness = client.get("/dashboard/admin/employees/80101/activation-readiness")
        activation = client.post(
            "/dashboard/admin/employees/80101/activate",
            json={
                "target_status": "active",
                "expected_readiness_version": readiness.get_json()["data"]["readiness_version"],
            },
            headers={"X-CSRF-Token": "csrf-phase-b"},
        )
        listing = client.get("/dashboard/admin/employees")

    assert placement.status_code == 200
    assert placement.get_json()["data"]["ready_for_activation"] is True
    assert readiness.status_code == 200
    assert readiness.get_json()["data"]["ready_for_activation"] is True
    assert activation.status_code == 200
    assert activation.get_json()["data"]["status"] == "activated"
    row_html = listing.get_data(as_text=True).split('data-employee-id="80101"', 1)[1].split("</tr>", 1)[0]
    assert "data-inline-activation-trigger" not in row_html
    assert "data-inline-placement-open" not in row_html
    conn = sqlite3.connect(employee_readiness_phase_b_db)
    row = conn.execute(
        "SELECT is_active FROM employees WHERE id = 80101"
    ).fetchone()
    employment = conn.execute(
        "SELECT employment_status FROM employee_employments WHERE employee_id = 80101"
    ).fetchone()
    conn.close()
    assert row == (1,)
    assert employment == ("active",)


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_inline_placement_browser_auto_saves_department_then_position(
    employee_bulk_phase_h_browser,
):
    base_url = employee_bulk_phase_h_browser["base_url"]
    db = employee_bulk_phase_h_browser["db"]
    _seed_organization_masters(db["path"], db["tenant_a"], db["tenant_b"])

    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        context = browser.new_context(viewport={"width": 1366, "height": 900})
        browser_login(context, base_url, "bulk-h-admin@test.local")
        page = context.new_page()
        page.goto(f"{base_url}/dashboard/admin/employees", wait_until="networkidle")
        row = page.locator("[data-inline-placement-row]").filter(has_text="Bulk Draft")
        row.locator("[data-employee-action-toggle]").click()
        row.get_by_role("menuitem", name="Editabel posisi").click()
        department = row.locator('[data-inline-placement-controls="compact"] [data-inline-placement-department]')
        position = row.locator('[data-inline-placement-controls="compact"] [data-inline-placement-position]')
        assert department.is_visible()
        assert position.is_visible()
        department.select_option("9011")
        row.locator("[data-inline-placement-status].is-success").wait_for()
        position.select_option("9012")
        row.locator("[data-inline-placement-status].is-success").wait_for()
        row.locator("[data-employee-action-toggle]").click()
        assert row.get_by_role("menuitem", name="Aktifkan Kesiapan").is_visible()
        page.reload(wait_until="networkidle")
        refreshed = page.locator("[data-inline-placement-row]").filter(has_text="Bulk Draft")
        assert refreshed.locator('[data-inline-placement-controls="compact"] [data-inline-placement-display="department"]').inner_text() == "Operations"
        assert refreshed.locator('[data-inline-placement-controls="compact"] [data-inline-placement-display="position"]').inner_text() == "Operator"
        refreshed.locator("[data-employee-action-toggle]").click()
        assert refreshed.get_by_role("menuitem", name="Aktifkan Kesiapan").is_visible()
        context.close()
        browser.close()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_employee_list_view_toggle_persists_and_keeps_straight_editor_available(
    employee_bulk_phase_h_browser,
):
    base_url = employee_bulk_phase_h_browser["base_url"]
    db = employee_bulk_phase_h_browser["db"]
    _seed_organization_masters(db["path"], db["tenant_a"], db["tenant_b"])

    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        context = browser.new_context(viewport={"width": 1366, "height": 900})
        browser_login(context, base_url, "bulk-h-admin@test.local")
        page = context.new_page()
        page_errors = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.goto(f"{base_url}/dashboard/admin/employees", wait_until="networkidle")

        table = page.locator("[data-column-selector-table]")
        compact_header = table.locator('th.employee-view-compact[data-column-key="nip"]')
        straight_no_header = table.locator('th.employee-view-straight[data-field-key="row-number"]')
        straight_name_header = table.locator('th.employee-view-straight[data-field-key="employee-name"]')
        straight_nip_header = table.locator('th.employee-view-straight[data-field-key="employee-number"]')
        action_header = table.locator('th.col-freeze-action')
        table_wrap = page.locator("#employee-list-table")

        assert table.get_attribute("data-view-mode") == "straight"
        assert straight_no_header.is_visible()
        assert compact_header.is_hidden()

        page.get_by_role("button", name="Ringkas", exact=True).click()
        assert table.get_attribute("data-view-mode") == "compact"
        assert compact_header.is_visible()
        assert straight_no_header.is_hidden()

        page.get_by_role("button", name="Satu Baris", exact=True).click()
        assert table.get_attribute("data-view-mode") == "straight"
        assert compact_header.is_hidden()
        assert straight_no_header.is_visible()
        assert straight_name_header.is_visible()
        assert straight_nip_header.is_visible()
        assert table.locator('th[data-field-key="join-date"]').is_visible()
        assert table.locator('th[data-field-key="work-email"]').is_visible()

        # Verify column ordering: No -> Employee -> NIP
        headers_order = table.locator('thead tr th.employee-view-straight:visible').evaluate_all(
            "elements => elements.map(el => el.getAttribute('data-field-key') || el.className)"
        )
        assert headers_order.index("row-number") < headers_order.index("employee-name")
        assert headers_order.index("employee-name") < headers_order.index("employee-number")

        # Verify frozen classes: No and Employee are frozen, NIP is not frozen
        assert "col-freeze-no" in (straight_no_header.get_attribute("class") or "")
        assert "col-freeze-name" in (straight_name_header.get_attribute("class") or "")
        assert "col-freeze" not in (straight_nip_header.get_attribute("class") or "")

        # Verify unified font size across table cells (13.5px)
        first_email_cell = table.locator('tbody td[data-field-key="work-email"]').first
        first_nip_cell = table.locator('tbody td[data-field-key="employee-number"]').first
        first_name_cell = table.locator('tbody td[data-field-key="employee-name"]').first
        assert first_email_cell.evaluate("element => getComputedStyle(element).whiteSpace") == "nowrap"
        assert first_email_cell.evaluate("element => getComputedStyle(element).fontSize") == "13.5px"
        assert first_nip_cell.evaluate("element => getComputedStyle(element).fontSize") == "13.5px"
        assert first_name_cell.evaluate("element => getComputedStyle(element).fontSize") == "13.5px"
        assert page.evaluate("localStorage.getItem('hris.employeeList.ViewMode.v1')") == "straight"

        # Verify desktop viewport (1366px standard width): table wrap has slider and window doesn't overflow
        action_box = action_header.bounding_box()
        assert action_box is not None
        assert action_box["x"] + action_box["width"] <= 1366
        assert page.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth")

        # Verify horizontal scroll buttons in notice bar
        scroll_right_btn = page.locator('[data-straight-scroll-btn="right"]')
        assert scroll_right_btn.is_visible()
        initial_scroll = table_wrap.evaluate("el => el.scrollLeft")
        scroll_right_btn.click()
        page.wait_for_timeout(400)
        assert table_wrap.evaluate("el => el.scrollLeft") >= initial_scroll

        draft_row = page.locator("[data-inline-placement-row]").filter(has_text="Bulk Draft")
        draft_row.locator("[data-employee-action-toggle]").click()
        page.locator("[data-employee-action-menu]:visible").get_by_role("menuitem", name="Editabel posisi").click()
        assert draft_row.locator('[data-inline-placement-controls="straight"] [data-inline-placement-department]').is_visible()
        assert draft_row.locator('[data-inline-placement-controls="straight"] [data-inline-placement-position]').is_visible()
        assert draft_row.locator('[data-inline-placement-controls="compact"] [data-inline-placement-department]').is_hidden()

        page.reload(wait_until="networkidle")
        table = page.locator("[data-column-selector-table]")
        assert table.get_attribute("data-view-mode") == "straight"
        assert page.get_by_role("button", name="Satu Baris", exact=True).get_attribute("aria-pressed") == "true"
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.locator("[data-employee-view-toggle]").is_visible()
        assert page.locator("#employee-list-table").evaluate(
            "element => element.scrollWidth > element.clientWidth && getComputedStyle(element).overflowX === 'auto'"
        )
        assert not page_errors
        context.close()
        browser.close()
