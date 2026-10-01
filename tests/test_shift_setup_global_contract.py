import json
import sqlite3
from pathlib import Path

import pytest
from werkzeug.datastructures import MultiDict

import app as presensi


def _setup_tenant_and_sites(conn, tenant_id):
    client_id = int(
        conn.execute(
            """INSERT INTO clients(name,address,office_email,office_phone,pic_name,pic_title,pic_phone,tenant_id,is_active,created_at)
               VALUES('Client Test', 'Jakarta', 'client@test.local', '021', 'PIC', 'Manager', '081', ?, 1, CURRENT_TIMESTAMP)""",
            (tenant_id,),
        ).lastrowid
    )
    site_a = int(
        conn.execute(
            "INSERT INTO sites(client_id,name,is_active,tenant_id,created_at) VALUES(?, 'Project Alpha', 1, ?, CURRENT_TIMESTAMP)",
            (client_id, tenant_id),
        ).lastrowid
    )
    site_b = int(
        conn.execute(
            "INSERT INTO sites(client_id,name,is_active,tenant_id,created_at) VALUES(?, 'Project Beta', 1, ?, CURRENT_TIMESTAMP)",
            (client_id, tenant_id),
        ).lastrowid
    )
    conn.commit()
    return client_id, site_a, site_b


def test_shift_initials_from_name():
    assert presensi._shift_initials_from_name("Shift Reguler") == "SR"
    assert presensi._shift_initials_from_name("Shift malam") == "SM"
    assert presensi._shift_initials_from_name("Shift Pagi") == "SP"
    assert presensi._shift_initials_from_name("Pagi") == "PA"
    assert presensi._shift_initials_from_name("Off") == "OF"
    assert presensi._shift_initials_from_name("Rest Day") == "RD"
    assert presensi._shift_initials_from_name("") == "SH"


def test_shift_payload_word_count_contract():
    tenant_id = 1
    # 2 kata valid
    payload, error = presensi._shift_payload_from_form(
        MultiDict({
            "name": "Shift Reguler",
            "start_time": "08:00",
            "end_time": "17:00",
            "grace_minutes": "10",
            "minimum_work_minutes": "480",
            "is_active": "1",
        }),
        tenant_id,
    )
    assert error is None
    assert payload is not None
    assert payload["name"] == "Shift Reguler"
    assert payload["code"] == "SR"

    # 1 kata valid
    payload, error = presensi._shift_payload_from_form(
        MultiDict({
            "name": "Pagi",
            "start_time": "08:00",
            "end_time": "17:00",
            "grace_minutes": "10",
            "minimum_work_minutes": "480",
            "is_active": "1",
        }),
        tenant_id,
    )
    assert error is None
    assert payload["code"] == "PA"

    # Lebih dari 2 kata DILARANG (contoh: 'Shift tengah malam')
    payload, error = presensi._shift_payload_from_form(
        MultiDict({
            "name": "Shift tengah malam",
            "start_time": "22:00",
            "end_time": "06:00",
            "grace_minutes": "10",
            "minimum_work_minutes": "420",
            "is_active": "1",
        }),
        tenant_id,
    )
    assert payload is None
    assert "Nama shift hanya boleh diisi maksimal 2 kata" in error
    assert "Shift Malam" in error

    # 4 kata dilarang
    payload, error = presensi._shift_payload_from_form(
        MultiDict({
            "name": "Shift pagi reguler lapangan",
            "start_time": "08:00",
            "end_time": "17:00",
            "is_active": "1",
        }),
        tenant_id,
    )
    assert payload is None
    assert "Nama shift hanya boleh diisi maksimal 2 kata" in error


def test_shift_code_shared_across_projects_with_hidden_metadata(tmp_path, monkeypatch):
    db_path = tmp_path / "shift-global-contract.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    tenant_id = presensi._default_tenant_id()
    conn = presensi._db_connect()
    presensi._ensure_shift_workmode_payroll_schema(conn)
    client_id, site_a, site_b = _setup_tenant_and_sites(conn, tenant_id)
    conn.close()

    # 1. Buat shift "Shift Reguler" (Kode SR) untuk Project Alpha (site_a)
    payload_a, err_a = presensi._shift_payload_from_form(
        MultiDict({
            "name": "Shift Reguler",
            "start_time": "08:00",
            "end_time": "17:00",
            "grace_minutes": "10",
            "minimum_work_minutes": "480",
            "is_active": "1",
            "scope_type": "SITE",
            "site_id": str(site_a),
        }),
        tenant_id,
    )
    assert err_a is None
    assert payload_a["code"] == "SR"
    shift_a_id = presensi._create_shift(
        payload_a["name"],
        payload_a["start_time"],
        payload_a["end_time"],
        payload_a["grace_minutes"],
        tenant_id=tenant_id,
        code=payload_a["code"],
        minimum_work_minutes=payload_a["minimum_work_minutes"],
        is_active=payload_a["is_active"],
        scope_type=payload_a["scope_type"],
        site_id=payload_a["site_id"],
        rules_json=payload_a.get("rules_json"),
    )
    assert shift_a_id > 0

    # 2. Buat shift "Shift Reguler" (Kode SR SAMA) untuk Project Beta (site_b) -> DIIZINKAN
    payload_b, err_b = presensi._shift_payload_from_form(
        MultiDict({
            "name": "Shift Reguler",
            "start_time": "09:00",
            "end_time": "18:00",
            "grace_minutes": "15",
            "minimum_work_minutes": "480",
            "is_active": "1",
            "scope_type": "SITE",
            "site_id": str(site_b),
        }),
        tenant_id,
    )
    assert err_b is None
    assert payload_b["code"] == "SR"
    shift_b_id = presensi._create_shift(
        payload_b["name"],
        payload_b["start_time"],
        payload_b["end_time"],
        payload_b["grace_minutes"],
        tenant_id=tenant_id,
        code=payload_b["code"],
        minimum_work_minutes=payload_b["minimum_work_minutes"],
        is_active=payload_b["is_active"],
        scope_type=payload_b["scope_type"],
        site_id=payload_b["site_id"],
        rules_json=payload_b.get("rules_json"),
    )
    assert shift_b_id > 0
    assert shift_a_id != shift_b_id

    # 3. Buat shift duplikat "Shift Reguler" (Kode SR) pada Project Alpha (site_a) LAGI -> HARUS DITOLAK
    with pytest.raises(ValueError, match="Kode shift sudah digunakan"):
        presensi._create_shift(
            payload_a["name"],
            payload_a["start_time"],
            payload_a["end_time"],
            payload_a["grace_minutes"],
            tenant_id=tenant_id,
            code=payload_a["code"],
            minimum_work_minutes=payload_a["minimum_work_minutes"],
            is_active=payload_a["is_active"],
            scope_type=payload_a["scope_type"],
            site_id=payload_a["site_id"],
            rules_json=payload_a.get("rules_json"),
        )

    # 4. Verifikasi isi tabel global shift
    shifts = presensi._list_shifts(tenant_id=tenant_id, include_global=False)
    assert len(shifts) >= 2
    shift_rows = [s for s in shifts if s["name"] == "Shift Reguler"]
    assert len(shift_rows) == 2

    # Keduanya memiliki kode inisial yang sama "SR"
    assert [s["code"] for s in shift_rows] == ["SR", "SR"]

    collision_id = presensi._create_shift(
        "Siang Reguler", "12:00", "18:00", 0,
        tenant_id=tenant_id, code="SR", scope_type="SITE", site_id=site_a,
    )
    collision = next(s for s in presensi._list_shifts(tenant_id, include_global=False)
                     if s["id"] == collision_id)
    assert len(collision["code"]) == 2
    assert collision["code"] != "SR"

    # Tetapi masing-masing memiliki catatan tersembunyi checksum dan batch tag milik project berbeda
    alpha_shift = next(s for s in shift_rows if s["site_id"] == site_a)
    beta_shift = next(s for s in shift_rows if s["site_id"] == site_b)

    assert alpha_shift["project_batch_tag"] == f"PRJ-{site_a}"
    assert beta_shift["project_batch_tag"] == f"PRJ-{site_b}"
    assert alpha_shift["scope_checksum"] != beta_shift["scope_checksum"]
    assert alpha_shift["scope_name"] == "Project Alpha"
    assert beta_shift["scope_name"] == "Project Beta"


def test_shift_setup_ui_contracts_in_template():
    root = Path(presensi.__file__).resolve().parent
    policies_template = (root / "templates" / "dashboard" / "admin_policies.html").read_text(encoding="utf-8")

    # Kontrak form: Maksimal 2 kata dan pola pattern
    assert 'for="shift-create-name">Nama Shift <span class="muted" style="font-weight: normal; font-size: 11px;">(Maksimal 2 kata)</span>' in policies_template
    assert 'pattern="^\\s*\\S+(\\s+\\S+)?\\s*$"' in policies_template
    assert "Nama shift hanya boleh diisi maksimal 2 kata (contoh: 'Shift Malam')" in policies_template

    # Kontrak kode otomatis: Inisial otomatis dari nama shift
    assert 'placeholder="Inisial otomatis (contoh: SR)" data-shift-code-target disabled' in policies_template

    # Kontrak tabel global: badge inisial + label tersembunyi project & checksum
    assert 'class="badge shift-code-badge"' in policies_template
    assert 'class="shift-hidden-meta muted"' in policies_template
    assert 'class="shift-batch-tag"' in policies_template
    assert 'class="shift-checksum-hash"' in policies_template
    assert 'data-checksum="{{ sh.scope_checksum }}"' in policies_template

    # Kontrak JS: shiftCodeFromName mengambil inisial 2 kata
    assert "function shiftCodeFromName(value)" in policies_template
    assert '(clean.toUpperCase() + "H").slice(0, 2)' in policies_template
    assert "(c1 + c2).toUpperCase()" in policies_template
