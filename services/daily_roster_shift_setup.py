"""Site-scoped Shift master setup used by Daily Roster authoring."""
import hashlib
import json
import re

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer


def _digest(payload):
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def execute(runtime, payload, actor, *, secret, save=False, token=None):
    if not isinstance(payload, dict):
        raise ValueError("Setup Shift tidak valid.")
    request_key = str(payload.get("request_key") or "")
    if not re.fullmatch(r"[a-f0-9-]{32,36}", request_key):
        raise ValueError("Identitas form tidak valid. Muat ulang halaman.")
    tenant_id = runtime._shift_rotation_actor_tenant(actor, runtime._resolve_tenant_id_for_user(actor))
    signature = {"digest": _digest(payload), "actor": actor.id, "tenant": tenant_id}
    signer = URLSafeTimedSerializer(secret, salt="daily-roster-shift-setup-v1")
    if save and token:
        try:
            if not isinstance(token, str) or signer.loads(token, max_age=1800) != signature:
                raise ValueError("Setup Shift berubah. Jalankan Preview terlebih dahulu.")
        except (BadSignature, SignatureExpired) as exc:
            raise ValueError("Preview Setup Shift kedaluwarsa atau tidak valid.") from exc

    entries = payload.get("setup_shifts")
    if not isinstance(entries, list) or not 1 <= len(entries) <= 20:
        raise ValueError("Isi 1–20 baris Setup Shift.")

    conn = runtime._db_connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        runtime._ensure_shift_workmode_payroll_schema(conn)
        client_id, site_id = runtime._shift_rotation_validate_scope_with_conn(
            conn, tenant_id=tenant_id, site_id=payload.get("site_id"), require_site=True,
        )
        runtime._shift_rotation_require_actor_client_scope(actor, client_id)
        names, created = set(), []
        for index, entry in enumerate(entries):
            if not isinstance(entry, dict) or str(entry.get("key") or "") != f"setup-{index}":
                raise ValueError("Identitas baris Setup Shift tidak valid.")
            normalized = runtime._normalize_shift_master_values(
                name=entry.get("name"), start_time=entry.get("start_time"),
                end_time=entry.get("end_time"), grace_minutes=entry.get("grace_minutes") or 0,
                minimum_work_minutes=entry.get("minimum_work_minutes") or 0,
                is_off_day=1 if entry.get("is_off_day") else 0, is_active=1,
            )
            name_key = normalized["name"].casefold()
            if name_key in names:
                raise ValueError("Nama pada Setup Shift tidak boleh sama.")
            names.add(name_key)
            normalized.update({
                "code": runtime._next_short_shift_code_with_conn(
                    conn, tenant_id=tenant_id, scope_type="SITE", site_id=site_id,
                    name=normalized["name"],
                ),
                "scope_type": "SITE", "client_id": None, "site_id": site_id, "employee_id": None,
            })
            shift_id = runtime._insert_shift_with_conn(
                conn, normalized, tenant_id=tenant_id, actor_user_id=actor.id,
            )
            created.append({"id": shift_id, "name": normalized["name"], "is_off_day": bool(normalized["is_off_day"])})
        result = {"site_id": site_id, "shift_count": len(created), "shifts": created}
        if save:
            for item in created:
                runtime._log_audit_event(
                    "shift", item["id"], "CREATE", actor,
                    "Master shift dibuat dari Setup Roster Harian.",
                    {"tenant_id": tenant_id, "site_id": site_id, "source": "daily_roster_shift_setup"}, _conn=conn,
                )
            conn.commit()
        else:
            conn.rollback()
            result["preview_token"] = signer.dumps(signature)
        return result
    finally:
        conn.rollback()
        conn.close()
