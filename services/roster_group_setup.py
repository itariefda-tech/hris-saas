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
    key = str(payload.get("request_key") or "")
    if not re.fullmatch(r"[a-f0-9-]{32,36}", key):
        raise ValueError("Identitas form tidak valid. Muat ulang halaman.")
    tenant = runtime._shift_rotation_actor_tenant(actor, runtime._resolve_tenant_id_for_user(actor))
    signature = {"digest": _digest(payload), "actor": actor.id, "tenant": tenant}
    signer = URLSafeTimedSerializer(secret, salt="roster-group-setup-v1")
    if save:
        if not isinstance(token, str):
            raise ValueError("Jalankan Preview Susunan sebelum Simpan Setup.")
        try:
            if signer.loads(token or "", max_age=1800) != signature:
                raise ValueError("Susunan berubah. Jalankan Preview Susunan kembali.")
        except (BadSignature, SignatureExpired) as exc:
            raise ValueError("Preview kedaluwarsa atau tidak valid. Jalankan Preview Susunan kembali.") from exc
    conn = runtime._db_connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        runtime._shift_rotation_require_schema_with_conn(conn)
        client_id, site_id = runtime._shift_rotation_validate_scope_with_conn(
            conn, tenant_id=tenant, site_id=_integer(payload.get("site_id"), "Site", maximum=2**63-1), require_site=True,
        )
        runtime._shift_rotation_require_actor_client_scope(actor, client_id)
        start, end = runtime._shift_rotation_effective_range(payload.get("effective_from"), payload.get("effective_to"))
        code = runtime._shift_code_from_name("SETUP-" + hashlib.sha256(f"{tenant}:{actor.id}:{key}".encode()).hexdigest()[:24])
        existing = conn.execute("SELECT id FROM shift_rotation_templates WHERE tenant_id=? AND code=?", (tenant, code)).fetchone()
        if existing:
            if not save:
                raise ValueError("Setup ini sudah disimpan. Muat ulang untuk membuat setup baru.")
            audit = conn.execute("SELECT details_json FROM audit_logs WHERE entity_type='roster_group_setup' AND entity_id=? AND tenant_id=? AND action='CREATE'", (existing["id"], tenant)).fetchone()
            if not audit or json.loads(audit["details_json"]).get("request_digest") != signature["digest"]:
                raise ValueError("Identitas setup sudah digunakan untuk susunan berbeda.")
            return {"template_id": existing["id"], "replayed": True}
        site = conn.execute("SELECT name FROM sites WHERE id=?", (site_id,)).fetchone()
        name = str(payload.get("name") or f"{site['name']} — Rotasi").strip()
        segments = payload.get("pattern")
        crews = payload.get("crews")
        if not isinstance(segments, list) or not 1 <= len(segments) <= 366:
            raise ValueError("Isi urutan Shift/Libur, maksimal 366 bagian.")
        if not isinstance(crews, list) or not 1 <= len(crews) <= 100:
            raise ValueError("Isi 1–100 regu.")
        # Shared site schedule choices: exact Site first, Client if Site has none.
        shifts = [dict(row) for row in conn.execute("SELECT * FROM shifts WHERE tenant_id=? AND is_active=1", (tenant,))]
        choices = runtime._daily_roster_shift_choices(shifts, employee_id=None, site_id=site_id, client_id=client_id)
        shift_map = {int(row["id"]): row for row in choices}
        pattern = []
        for segment in segments:
            if not isinstance(segment, dict):
                raise ValueError("Bagian pola tidak valid.")
            shift_id = _integer(segment.get("shift_id"), "Shift", maximum=2**63-1)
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
        total_members = 0
        for index, crew in enumerate(crews):
            if not isinstance(crew, dict):
                raise ValueError("Regu tidak valid.")
            crew_name = str(crew.get("name") or "").strip()
            if not crew_name or crew_name.casefold() in names:
                raise ValueError("Nama setiap regu wajib diisi dan berbeda.")
            names.add(crew_name.casefold())
            phase = _integer(crew.get("phase_offset_days"), "Posisi awal regu", 0, len(pattern)-1)
            crew_id = runtime._create_shift_crew(
                tenant_id=tenant, client_id=client_id, site_id=site_id, template_id=template_id,
                name=crew_name, code=f"{code}-R{index+1}", phase_offset_days=phase,
                effective_from=start, effective_to=end, actor=actor, _conn=conn,
            )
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
        horizon = min(len(pattern), (date.fromisoformat(end)-date.fromisoformat(start)).days+1 if end else len(pattern))
        matrix = [{"date": (date.fromisoformat(start)+timedelta(days=day)).isoformat(),
                   "shifts": [shift_map[pattern[(day+c["phase"]) % len(pattern)]]["name"] for c in summaries]}
                  for day in range(horizon)]
        result = {"template_id": template_id, "name": name, "site_name": site["name"],
                  "effective_from": start, "effective_to": end, "cycle_days": len(pattern),
                  "crews": summaries, "member_count": total_members, "matrix": matrix}
        if save:
            runtime._log_audit_event("roster_group_setup", template_id, "CREATE", actor,
                "Setup Roster Group disimpan atomik.",
                {"tenant_id": tenant, "site_id": site_id, "client_id": client_id,
                 "request_digest": signature["digest"], "crew_count": len(crews), "member_count": total_members}, _conn=conn)
            conn.commit()
        else:
            conn.rollback()
            result.pop("template_id")
            result["preview_token"] = signer.dumps(signature)
        return result
    finally:
        conn.rollback()
        conn.close()
