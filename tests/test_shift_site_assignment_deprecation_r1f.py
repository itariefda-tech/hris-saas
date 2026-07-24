from pathlib import Path
import sys

from werkzeug.datastructures import MultiDict

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


def test_r1f_legacy_payloads_receive_explicit_compatibility_warning():
    assignment_warning = presensi._deprecated_shift_input_warning(
        MultiDict([("shift_id", "42")]),
        owner="Assignment",
    )
    site_warning = presensi._deprecated_shift_input_warning(
        MultiDict(
            [
                ("available_shift_ids", "42"),
                ("default_shift_id", "42"),
            ]
        ),
        owner="Site",
    )

    assert assignment_warning
    assert "deprecated" in assignment_warning
    assert "Employee Roster" in assignment_warning
    assert site_warning
    assert "deprecated" in site_warning
    assert "Employee Roster" in site_warning


def test_r1f_assignment_form_parser_ignores_deprecated_shift_input():
    payload, error = presensi._assignment_shift_workmode_payload(
        MultiDict(
            [
                ("shift_id", "not-even-a-valid-id"),
                ("default_work_mode", "REMOTE"),
            ]
        ),
        site_id=999999,
        tenant_id=None,
    )

    assert error is None
    assert payload
    assert payload["shift_id"] is None
    assert payload["default_work_mode"] is None
    assert payload["work_mode_policy_id"] is None


def test_assignment_without_work_mode_does_not_create_implicit_default():
    payload, error = presensi._assignment_shift_workmode_payload(
        MultiDict(),
        site_id=999999,
        tenant_id=None,
    )

    assert error is None
    assert payload
    assert payload["work_mode_policy_id"] is None
    assert payload["default_work_mode"] is None


def test_r1f_templates_remove_site_and_assignment_shift_ownership():
    root = Path(presensi.__file__).resolve().parent
    site_template = (
        root / "templates" / "organization" / "locations" / "index.html"
    ).read_text(encoding="utf-8")
    assignment_template = (
        root / "templates" / "dashboard" / "admin_assignments.html"
    ).read_text(encoding="utf-8")
    roster_template = (
        root / "templates" / "dashboard" / "admin_rosters.html"
    ).read_text(encoding="utf-8")

    for marker in (
        "data-site-shift-availability-ui",
        'name="available_shift_ids"',
        'name="default_shift_id"',
        "Shift Tersedia Site",
        "Shift Tersedia<br>",
    ):
        assert marker not in site_template

    for marker in (
        "data-assignment-shift-ui",
        "data-assignment-shift-select",
        "data-assignment-workmode-ui",
        'name="work_mode_policy_id"',
        'name="shift_id"',
        "site_shift_availability|tojson",
        "Default Shift",
        "No shift",
    ):
        assert marker not in assignment_template

    assert 'name="work_mode_policy_id"' in roster_template
    assert "Work Mode" in roster_template


def test_r1f_active_site_routes_do_not_replace_legacy_availability():
    source = Path(presensi.__file__).read_text(encoding="utf-8")
    create_route = source.split(
        'def settings_sites_create():', 1
    )[1].split('def settings_sites_update(', 1)[0]
    update_route = source.split(
        'def settings_sites_update(', 1
    )[1].split('def settings_sites_toggle(', 1)[0]

    assert "_set_site_shift_availability(" not in create_route
    assert "_set_site_shift_availability(" not in update_route
    assert "_parse_site_shift_availability_form(" not in create_route
    assert "_parse_site_shift_availability_form(" not in update_route
    assert "_deprecated_shift_input_warning(" in create_route
    assert "_deprecated_shift_input_warning(" in update_route
