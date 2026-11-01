import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from tests.test_employee_movement_status_rehire_phase4 import _payload, _session_user, movement_phase4_db


def test_movement_phase5_page_renders_active_ui_and_contextual_links(movement_phase4_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-phase4-movement"}

    with flask_app.test_client() as client:
        _session_user(client)
        created = client.post("/dashboard/admin/employees/movements", json=_payload(), headers=headers)
        movement_id = created.get_json()["data"]["id"]

        page = client.get("/dashboard/admin/employees/movement-status")
        filtered = client.get("/dashboard/admin/employees/movement-status?employee_id=9401")
        directory = client.get("/dashboard/admin/employees")
        detail = client.get("/dashboard/admin/employees/9401")

    page_html = page.get_data(as_text=True)
    filtered_html = filtered.get_data(as_text=True)
    directory_html = directory.get_data(as_text=True)
    detail_html = detail.get_data(as_text=True)

    assert page.status_code == 200
    assert filtered.status_code == 200
    assert ("Employee Movement &amp; Status" in page_html or "Transaction HR Documents" in page_html)
    assert 'data-employee-movement' in page_html
    assert f'data-movement-open-detail="{movement_id}"' in page_html
    assert 'href="/dashboard/admin/employees/movement-status"' in page_html
    assert 'aria-current="page"' in page_html
    assert 'data-prefill-employee-id="9401"' in filtered_html
    assert "Create Movement" in directory_html
    assert 'data-employee-action-mock="Transfer"' not in directory_html
    assert "/dashboard/admin/employees/movement-status?employee_id=9401" in detail_html
    assert "Movement History" in detail_html


def test_movement_phase5_page_requires_employee_permission(movement_phase4_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_user(client, user_id=941, email="movement.phase4.employee@test.local", role="employee")
        response = client.get("/dashboard/admin/employees/movement-status")

    assert response.status_code in {302, 403}
