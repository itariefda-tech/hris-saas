import pytest
import app as presensi
from services.roster_matrix_service import (
    build_roster_matrix,
    _normalize_operational_signatures,
    DEFAULT_OPERATIONAL_SIGNATURES,
)
from tests.test_shift_employee_canonical_r1b import r1b_db
from tests.test_roster_selected_copy import _sources
from tests.test_shift_rotation_routes_rcr3a import _enable_http_actor, _login
from tests.test_shift_rotation_ui_rcr3b import _flask_app


def test_normalize_operational_signatures_defaults():
    sigs = _normalize_operational_signatures(None)
    assert sigs["reviewed_1_title"] == "HRD. Department"
    assert sigs["reviewed_2_title"] == "Operation Dept."
    assert sigs["acknowledged_title"] == "Koord. Chief"
    assert sigs["submitted_title"] == "Danru"
    assert sigs["reviewed_1_name"] == ""
    assert sigs["submitted_name"] == ""

    assert sigs["reviewed_1"]["label"] == "Diperiksa & Disetujui Oleh,"
    assert sigs["reviewed_1"]["title"] == "HRD. Department"
    assert sigs["submitted"]["label"] == "Diserahkan Oleh,"
    assert sigs["submitted"]["title"] == "Danru"


def test_normalize_operational_signatures_custom_values():
    custom = {
        "reviewed_1_name": "Dr. Sarah",
        "reviewed_1_title": "Head of People",
        "reviewed_2_name": "Bambang Ops",
        "reviewed_2_title": "Field Director",
        "acknowledged_name": "Chief Agus",
        "acknowledged_title": "Koordinator Wilayah",
        "submitted_name": "Danru Joko",
        "submitted_title": "Komandan Regu A",
    }
    sigs = _normalize_operational_signatures(custom)
    assert sigs["reviewed_1_name"] == "Dr. Sarah"
    assert sigs["reviewed_1_title"] == "Head of People"
    assert sigs["reviewed_2_name"] == "Bambang Ops"
    assert sigs["reviewed_2_title"] == "Field Director"
    assert sigs["acknowledged_name"] == "Chief Agus"
    assert sigs["acknowledged_title"] == "Koordinator Wilayah"
    assert sigs["submitted_name"] == "Danru Joko"
    assert sigs["submitted_title"] == "Komandan Regu A"


def test_build_roster_matrix_with_signatures():
    sigs = {
        "reviewed_1_name": "Sarah HR",
        "reviewed_1_title": "HR Manager",
        "submitted_name": "Cevi Priyaji",
        "submitted_title": "Danru",
    }
    matrix = build_roster_matrix([], [], month_key="2026-09", signatures=sigs)
    assert matrix["signatures"]["reviewed_1_name"] == "Sarah HR"
    assert matrix["signatures"]["reviewed_1_title"] == "HR Manager"
    assert matrix["signatures"]["submitted_name"] == "Cevi Priyaji"
    assert matrix["signatures"]["submitted_title"] == "Danru"
    assert matrix["signatures"]["reviewed_2_title"] == "Operation Dept."


def test_roster_operational_signatures_db_lifecycle(r1b_db):
    site_id = 91200
    month_key = "2026-09"

    # Initially empty / default
    initial = presensi._get_roster_operational_signatures(site_id, month_key)
    assert initial["reviewed_1_name"] == ""
    assert initial["reviewed_1_title"] == "HRD. Department"

    # Save signatures
    save_data = {
        "reviewed_1_name": "Ibu Maya",
        "reviewed_1_title": "HRBP Lead",
        "reviewed_1_user_id": 101,
        "reviewed_2_name": "Pak Hendra",
        "reviewed_2_title": "Operations Lead",
        "acknowledged_name": "Budi Chief",
        "acknowledged_title": "Chief Security",
        "submitted_name": "Cevi Danru",
        "submitted_title": "Danru Shift 1",
    }
    saved = presensi._save_roster_operational_signatures(site_id, month_key, save_data)
    assert saved["reviewed_1_name"] == "Ibu Maya"
    assert saved["submitted_name"] == "Cevi Danru"

    # Fetch back
    fetched = presensi._get_roster_operational_signatures(site_id, month_key)
    assert fetched["reviewed_1_name"] == "Ibu Maya"
    assert fetched["reviewed_1_title"] == "HRBP Lead"
    assert fetched["reviewed_1_user_id"] == 101
    assert fetched["reviewed_2_name"] == "Pak Hendra"
    assert fetched["acknowledged_name"] == "Budi Chief"
    assert fetched["submitted_name"] == "Cevi Danru"
    assert fetched["submitted_title"] == "Danru Shift 1"


def test_roster_operational_signatures_routes_and_ui(r1b_db):
    _sources()
    _enable_http_actor()

    conn = presensi._db_connect()
    try:
        conn.execute("UPDATE assignments SET job_title = 'Security Officer' WHERE id = 91600")
        conn.commit()
    finally:
        conn.close()

    site_id = 91200
    month_key = "2026-09"

    # Pre-save signatures
    presensi._save_roster_operational_signatures(
        site_id,
        month_key,
        {
            "reviewed_1_name": "Maya HRD",
            "reviewed_1_title": "HR Manager",
            "reviewed_2_name": "Hendra Ops",
            "reviewed_2_title": "Ops Manager",
            "acknowledged_name": "Budi Chief",
            "acknowledged_title": "Chief Guard",
            "submitted_name": "Cevi Danru",
            "submitted_title": "Danru Utama",
        },
    )

    url_daily = f"/dashboard/admin/rosters?roster_tab=daily&month={month_key}&site_id={site_id}"

    with _flask_app().test_client() as client:
        _login(client)

        # 1. The signature data and its editor remain owned by the matrix card.
        res = client.get(url_daily)
        assert res.status_code == 200
        html = res.get_data(as_text=True)

        # Modal exists
        assert 'id="rosterSignaturesModal"' in html
        assert 'class="modal roster-signatures-modal-layer" id="rosterSignaturesModal"' in html
        assert 'id="rosterSignaturesForm"' in html
        assert html.count('data-modal-open="rosterSignaturesModal"') == 1

        # The dropdown displays only the Employee name while retaining job data
        # for the existing automatic Jabatan / Dept. field population.
        select_html = html.split('id="sig-select-rev1"', 1)[1].split("</select>", 1)[0]
        assert 'data-name="Alice" data-job="Security Officer"' in select_html
        assert ">Alice</option>" in select_html
        assert "Alice (Security Officer)" not in select_html

        # Signatures rendered in HTML matrix table
        assert "Maya HRD" in html
        assert "Hendra Ops" in html
        assert "Budi Chief" in html
        assert "Cevi Danru" in html
        assert "Chief Guard" in html
        assert "Danru Utama" in html

        # 2. Test AJAX save via route
        post_data = {
            "csrf_token": "csrf-rcr3a",
            "site_id": site_id,
            "month": month_key,
            "return_roster_tab": "daily",
            "sig_reviewed_1_name": "Anindita HR",
            "sig_reviewed_1_title": "VP Human Capital",
            "sig_reviewed_2_name": "Kurniawan",
            "sig_reviewed_2_title": "Senior Ops",
            "sig_acknowledged_name": "Budi Chief",
            "sig_acknowledged_title": "Chief Security",
            "sig_submitted_name": "Cevi Priyaji",
            "sig_submitted_title": "Danru",
        }
        res_save = client.post(
            "/dashboard/admin/rosters/signatures/save",
            data=post_data,
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        assert res_save.status_code == 200
        json_resp = res_save.get_json()
        assert json_resp["ok"] is True
        assert json_resp["signatures"]["reviewed_1_name"] == "Anindita HR"
        assert json_resp["signatures"]["reviewed_1_title"] == "VP Human Capital"

        # 3. Re-fetch daily roster page and confirm updated signature values appear
        res_after = client.get(url_daily)
        html_after = res_after.get_data(as_text=True)
        assert "Anindita HR" in html_after
        assert "VP Human Capital" in html_after
