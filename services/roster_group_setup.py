"""Site-first setup orchestration over the canonical Rotation/Crew writers."""
import hashlib
import json
import re
from datetime import date, timedelta

from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired


def _integer(value, label, minimum=1, maximum=366):
    if isinstance(value, bool) or not re.fullmatch(r"\d+", str(value if value is not None else "")):
        raise ValueError(f"{label} wajib angka bulat.")
    value = int(value)
    if not minimum <= value <= maximum:
        raise ValueError(f"{label} harus {minimum}–{maximum}.")
    return value


def _digest(payload):
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def execute(runtime, payload, actor, *, secret, save=False, token=None):
    if not isinstance(payload, dict):
        raise ValueError("Susunan roster tidak valid.")
    request_key = str(payload.get("request_key") or "")
    if not re.fullmatch(r"[a-f0-9-]{32,36}", request_key):
        raise ValueError("Identitas form tidak valid. Muat ulang halaman.")
    tenant = runtime._shift_rotation_actor_tenant(actor, runtime._resolve_tenant_id_for_user(actor))
    signature = {"digest": _digest(payload), "actor": actor.id, "tenant": tenant}
    signer = URLSafeTimedSerializer(secret, salt="roster-group-setup-v1")
    if save:
        if not isinstance(token, str):
            raise ValueError("Jalankan Preview sebelum Apply roster.")
        try:
            if signer.loads(token or "", max_age=1800) != signature:
                raise ValueError("Susunan berubah. Jalankan Preview kembali.")
        except (BadSignature, SignatureExpired) as exc:
            raise ValueError("Preview kedaluwarsa atau tidak valid. Jalankan Preview kembali.") from exc
    conn = runtime._db_connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        runtime._shift_rotation_require_schema_with_conn(conn)
        client_id, site_id = runtime._shift_rotation_validate_scope_with_conn(
            conn, tenant_id=tenant, site_id=_integer(payload.get("site_id"), "Site", maximum=2**63-1), require_site=True,
        )
        runtime._shift_rotation_require_actor_client_scope(actor, client_id)
        start, end = runtime._shift_rotation_effective_range(payload.get("effective_from"), payload.get("effective_to"))
        code = runtime._shift_code_from_name("SETUP-" + hashlib.sha256(f"{tenant}:{actor.id}:{request_key}".encode()).hexdigest()[:24])
        existing = conn.execute("SELECT id, effective_from FROM shift_rotation_templates WHERE tenant_id=? AND code=?", (tenant, code)).fetchone()
        if existing:
            if not save:
                raise ValueError("Setup ini sudah disimpan. Muat ulang untuk membuat setup baru.")
            audit = conn.execute("SELECT details_json FROM audit_logs WHERE entity_type='roster_group_setup' AND entity_id=? AND tenant_id=? AND action='CREATE'", (existing["id"], tenant)).fetchone()
            if not audit or json.loads(audit["details_json"]).get("request_digest") != signature["digest"]:
                raise ValueError("Identitas setup sudah digunakan untuk susunan berbeda.")
            return {"template_id": existing["id"], "replayed": True,
                    "output_month": str(existing["effective_from"] or start)[:7]}
        site = conn.execute("SELECT name FROM sites WHERE id=?", (site_id,)).fetchone()
        name = str(payload.get("name") or f"{site['name']} — Rotasi").strip()
        segments = payload.get("pattern") or []
        crews = payload.get("crews")
        if not isinstance(crews, list) or not 1 <= len(crews) <= 100:
            raise ValueError("Isi 1–100 regu.")
        setup_shifts = payload.get("setup_shifts") or []
        if not isinstance(setup_shifts, list) or len(setup_shifts) > 20:
            raise ValueError("Setup Shift maksimal 20 baris.")
        created_shift_ids = []
        setup_shift_ids = {}
        setup_names = set()
        setup_code_prefix = runtime._shift_code_from_name(
            f"RG_{site_id}_{str(payload.get('request_key') or '')[-8:]}"
        )
        for index, entry in enumerate(setup_shifts):
            if not isinstance(entry, dict):
                raise ValueError("Baris Setup Shift tidak valid.")
            key = str(entry.get("key") or "")
            if key != f"setup-{index}" or key in setup_shift_ids:
                raise ValueError("Identitas baris Setup Shift tidak valid.")
            normalized = runtime._normalize_shift_master_values(
                name=entry.get("name"), start_time=entry.get("start_time"),
                end_time=entry.get("end_time"), grace_minutes=entry.get("grace_minutes") or 0,
                minimum_work_minutes=entry.get("minimum_work_minutes") or 0,
                is_off_day=1 if entry.get("is_off_day") else 0, is_active=1,
            )
            name_key = normalized["name"].casefold()
            if name_key in setup_names:
                raise ValueError("Nama pada Setup Shift tidak boleh sama.")
            setup_names.add(name_key)
            normalized.update({
                "code": runtime._shift_code_from_name(f"{setup_code_prefix}_{index + 1}"),
                "scope_type": "SITE", "client_id": None, "site_id": site_id,
                "employee_id": None,
            })
            shift_id = runtime._insert_shift_with_conn(
                conn, normalized, tenant_id=tenant, actor_user_id=actor.id,
            )
            setup_shift_ids[key] = shift_id
            created_shift_ids.append(shift_id)
        if setup_shifts:
            segments = [
                {"shift_id": entry.get("key"), "days": entry.get("duration_days")}
                for entry in setup_shifts
            ]
        if not isinstance(segments, list) or not 1 <= len(segments) <= 366:
            raise ValueError("Isi Setup Shift beserta durasinya, maksimal 366 baris.")
        # Shared site schedule choices: exact Site first, Client if Site has none.
        shifts = [dict(row) for row in conn.execute("SELECT * FROM shifts WHERE tenant_id=? AND is_active=1", (tenant,))]
        choices = runtime._daily_roster_shift_choices(shifts, employee_id=None, site_id=site_id, client_id=client_id)
        shift_map = {int(row["id"]): row for row in choices}
        pattern = []
        for segment in segments:
            if not isinstance(segment, dict):
                raise ValueError("Bagian pola tidak valid.")
            selected_shift = segment.get("shift_id")
            shift_id = setup_shift_ids.get(str(selected_shift))
            if shift_id is None and str(selected_shift or "").isdigit():
                candidate = int(selected_shift)
                if candidate in shift_map:
                    shift_id = candidate
            if shift_id is None:
                shift_id = _integer(selected_shift, "Shift", maximum=2**63-1)
            if shift_id not in shift_map:
                raise ValueError("Shift tidak aktif atau tidak tersedia untuk Site terpilih.")
            pattern.extend([shift_id] * _integer(segment.get("days"), "Durasi Shift"))
            if len(pattern) > 366:
                raise ValueError("Total siklus maksimal 366 hari.")
        mode = _integer(payload.get("work_mode_policy_id"), "Work Mode", maximum=2**63-1)
        template_id = runtime._create_shift_rotation_template(
            tenant_id=tenant, client_id=client_id, site_id=site_id, name=name, code=code,
            cycle_length_days=len(pattern), default_work_mode_policy_id=mode,
            effective_from=start, effective_to=end, actor=actor, _conn=conn,
        )
        runtime._set_shift_rotation_template_days(template_id, pattern, actor, _conn=conn)
        runtime._activate_shift_rotation_template(template_id, actor, _conn=conn)
        summaries, names = [], set()
        crew_ids = []
        total_members = 0
        for index, crew in enumerate(crews):
            if not isinstance(crew, dict):
                raise ValueError("Regu tidak valid.")
            crew_name = str(crew.get("name") or "").strip()
            if not crew_name or crew_name.casefold() in names:
                raise ValueError("Nama setiap regu wajib diisi dan berbeda.")
            names.add(crew_name.casefold())
            raw_phase = crew.get("phase_offset_days")
            if isinstance(raw_phase, bool) or not re.fullmatch(r"\d+", str(raw_phase if raw_phase is not None else "")):
                raise ValueError(f"Posisi awal regu harus 1-{len(pattern)}.")
            phase = int(raw_phase)
            if phase < 0 or phase >= len(pattern):
                raise ValueError(f"Posisi awal regu harus 1-{len(pattern)}.")
            crew_id = runtime._create_shift_crew(
                tenant_id=tenant, client_id=client_id, site_id=site_id, template_id=template_id,
                name=crew_name, code=f"{code}-R{index+1}", phase_offset_days=phase,
                effective_from=start, effective_to=end, actor=actor, _conn=conn,
            )
            crew_ids.append(crew_id)
            members = crew.get("members")
            if not isinstance(members, list) or not members:
                raise ValueError(f"Pilih anggota untuk {crew_name}.")
            total_members += len(members)
            if total_members > 1000:
                raise ValueError("Maksimal 1000 keanggotaan per setup.")
            leader = _integer(crew.get("leader_employee_id") or 0, "Danru", 0, 2**63-1)
            member_ids = set()
            member_summary = []
            for member in members:
                if not isinstance(member, dict):
                    raise ValueError("Keanggotaan tidak valid.")
                employee_id = _integer(member.get("employee_id"), "Employee", maximum=2**63-1)
                member_ids.add(employee_id)
                runtime._add_shift_crew_membership(
                    crew_id=crew_id, employee_id=employee_id,
                    assignment_id=_integer(member.get("assignment_id"), "Assignment", maximum=2**63-1),
                    role="leader" if employee_id == leader else "member",
                    effective_from=member.get("effective_from") or start,
                    effective_to=member.get("effective_to") or end,
                    actor=actor, _conn=conn,
                )
                employee_name = conn.execute("SELECT name FROM employees WHERE id=? AND tenant_id=?", (employee_id, tenant)).fetchone()["name"]
                member_summary.append({"name": employee_name, "leader": employee_id == leader,
                                       "effective_from": member.get("effective_from") or start,
                                       "effective_to": member.get("effective_to") or end})
            if leader and leader not in member_ids:
                raise ValueError("Danru harus dipilih dari anggota regu tersebut.")
            summaries.append({"name": crew_name, "members": len(members), "phase": phase, "member_details": member_summary})
        start_date = date.fromisoformat(start)
        next_month = date(start_date.year + (1 if start_date.month == 12 else 0), 1 if start_date.month == 12 else start_date.month + 1, 1)
        output_end = next_month - timedelta(days=1)
        if end:
            output_end = min(output_end, date.fromisoformat(end))
        rotation_request = {
            "tenant_id": tenant,
            "client_scope_id": runtime._shift_rotation_actor_client_scope(actor),
            "template_id": template_id,
            "crew_ids": crew_ids,
            "date_from": start,
            "date_to": output_end.isoformat(),
            "work_mode_policy_id": mode,
            "notes": "Diterapkan dari Buat Roster Group.",
        }
        roster_preview = runtime._shift_rotation_preview_with_conn(conn, rotation_request)
        preview_rows = [{key: row.get(key) for key in (
            "employee_name", "crew_name", "roster_date", "shift_name", "action", "message"
        )} for row in roster_preview["rows"]]
        horizon = min(len(pattern), (date.fromisoformat(end)-start_date).days+1 if end else len(pattern))
        matrix = [{"date": (date.fromisoformat(start)+timedelta(days=day)).isoformat(),
                   "shifts": [shift_map[pattern[(day+c["phase"]) % len(pattern)]]["name"] for c in summaries]}
                  for day in range(horizon)]
        result = {"template_id": template_id, "name": name, "site_name": site["name"],
                  "effective_from": start, "effective_to": end, "cycle_days": len(pattern),
                  "crews": summaries, "member_count": total_members, "matrix": matrix,
                  "roster_preview": {"status": roster_preview["status"],
                                     "date_from": start, "date_to": output_end.isoformat(),
                                     "summary": roster_preview["summary"], "rows": preview_rows},
                  "output_month": start[:7]}
        if save:
            if roster_preview["status"] != "dry_run_completed":
                raise ValueError("Preview Roster Group masih memiliki error. Kembali Edit dan perbaiki susunan.")
            roster_ids = []
            for row in roster_preview["rows"]:
                if row["action"] != "would_create":
                    continue
                roster_payload = dict(row["payload"])
                roster_payload["source"] = "rotation_template"
                roster_payload["source_reference"] = f"group-setup:{request_key}"
                roster_id = runtime._insert_shift_rotation_roster_with_conn(conn, roster_payload, actor)
                roster_ids.append(roster_id)
                runtime._log_audit_event(
                    "employee_roster", roster_id, "CREATE", actor,
                    "Roster dibuat dari penerapan Roster Group.",
                    {"tenant_id": tenant, "site_id": site_id, "source": "rotation_template"}, _conn=conn,
                )
            for shift_id in created_shift_ids:
                runtime._log_audit_event("shift", shift_id, "CREATE", actor,
                    "Master shift dibuat dari Setup Roster Group.",
                    {"tenant_id": tenant, "site_id": site_id, "source": "roster_group_setup"}, _conn=conn)
            runtime._log_audit_event("roster_group_setup", template_id, "CREATE", actor,
                "Setup Roster Group disimpan atomik.",
                {"tenant_id": tenant, "site_id": site_id, "client_id": client_id,
                 "request_digest": signature["digest"], "crew_count": len(crews), "member_count": total_members,
                 "setup_shift_count": len(created_shift_ids), "roster_count": len(roster_ids)}, _conn=conn)
            if runtime._table_exists(conn, "shift_r1g_bulk_batches") and "operation_type" in runtime._table_columns(conn, "shift_r1g_bulk_batches"):
                batch_key = f"rcr2-{hashlib.sha256(f'{tenant}:{actor.id}:{request_key}'.encode()).hexdigest()[:24]}"
                now = runtime._now_ts()
                batch_result = {
                    "batch_key": batch_key,
                    "processed": len(roster_ids),
                    "roster_ids": roster_ids,
                    "summary": roster_preview["summary"],
                    "source_checksum": roster_preview.get("source_checksum") or "",
                    "idempotent_replay": False,
                }
                conn.execute(
                    """
                    INSERT INTO shift_r1g_bulk_batches (
                        batch_key, tenant_id, actor_user_id, operation_type, status,
                        request_json, preview_json, source_checksum, result_json,
                        created_at, applied_at, updated_at
                    ) VALUES (?, ?, ?, 'rotation_generate', 'applied', ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        batch_key,
                        tenant,
                        actor.id if actor else None,
                        json.dumps(rotation_request, ensure_ascii=True, sort_keys=True),
                        json.dumps(roster_preview, ensure_ascii=True, sort_keys=True),
                        roster_preview.get("source_checksum") or "",
                        json.dumps(batch_result, ensure_ascii=True, sort_keys=True),
                        now,
                        now,
                        now,
                    ),
                )
            result["roster_ids"] = roster_ids
            result["roster_count"] = len(roster_ids)
            conn.commit()
        else:
            conn.rollback()
            result.pop("template_id")
            result["preview_token"] = (
                signer.dumps(signature)
                if roster_preview["status"] == "dry_run_completed"
                else None
            )
        return result
    finally:
        conn.rollback()
        conn.close()
