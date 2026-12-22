"""Native Android Communication endpoints for /api/v1/mobile/communication/*."""
from __future__ import annotations

import base64
from io import BytesIO

from flask import request
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename


def register_communication_routes(bp, h):
    """Register mobile employee Chat, Thread, and Incident endpoints mirroring DSBEV1."""

    def _authorized_comm(feature: str, label: str):
        actor, _, denied = h._mobile_bearer_identity()
        if denied is not None:
            return None, denied
        user, _employee, _tenant_id = actor
        if user.role not in h.EMPLOYEE_ROLES:
            return None, h._mobile_error("FORBIDDEN", "Komunikasi khusus untuk akun employee.", 403)
        client_id = h._communication_client_id_for_user(user)
        if not h._communication_feature_available(user, feature, client_id):
            return None, h._mobile_error(
                "COMMUNICATION_DISABLED",
                f"{label} belum aktif untuk site atau tenant saat ini.",
                403,
                extra={"feature": feature},
            )
        return user, None

    def _user_names_map(emails: set[str]) -> dict[str, str]:
        cleaned = sorted({e.strip().lower() for e in emails if e and e.strip()})
        if not cleaned:
            return {}
        conn = h._db_connect()
        try:
            placeholders = ",".join("?" for _ in cleaned)
            rows = conn.execute(
                f"SELECT lower(email) AS email_key, name FROM users WHERE lower(email) IN ({placeholders})",
                tuple(cleaned),
            ).fetchall()
            return {str(r["email_key"]): str(r["name"] or "") for r in rows}
        finally:
            conn.close()

    def _serialize_room(row: dict) -> dict:
        room_type = str(row.get("type") or row.get("room_type") or "").strip().lower()
        title = str(row.get("name") or row.get("title") or room_type or "Room").strip()
        preview = str(row.get("last_message_preview") or row.get("last_message") or "").strip()
        target_role = str(row.get("role_name") or row.get("target_role") or "").strip()
        return {
            **row,
            "title": title,
            "room_type": room_type,
            "target_role": target_role,
            "last_message": preview,
        }

    def _save_base64_photo(raw_b64: str, raw_name: str, max_bytes: int) -> str:
        cleaned = str(raw_b64 or "").strip()
        mime = "image/jpeg"
        if cleaned.startswith("data:") and "," in cleaned:
            header, cleaned = cleaned.split(",", 1)
            if ";" in header:
                mime = header[5:].split(";", 1)[0].strip() or mime
        raw_bytes = base64.b64decode(cleaned, validate=True)
        if len(raw_bytes) > max_bytes:
            raise ValueError(f"Ukuran lampiran maksimal {max_bytes // (1024 * 1024)} MB.")
        ext_map = {"image/jpeg": ".jpg", "image/jpg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
        safe_name = secure_filename(raw_name or "") or f"incident{ext_map.get(mime, '.jpg')}"
        storage = FileStorage(stream=BytesIO(raw_bytes), filename=safe_name, content_type=mime)
        return h._save_upload(storage, "uploads/incidents", max_bytes)

    @bp.get("/communication/rooms")
    def mobile_comm_rooms():
        user, denied = _authorized_comm("chat", "Chat")
        if denied is not None:
            return denied
        raw_rooms = h._chat_list_for_user(user, ensure_defaults=True)
        items = [_serialize_room(r) for r in raw_rooms]
        unread_total = sum(int(item.get("unread_count") or 0) for item in items)
        return h._mobile_success({"items": items, "total": len(items), "unread_total": unread_total})

    @bp.get("/communication/rooms/<int:room_id>/messages")
    def mobile_comm_room_messages(room_id: int):
        user, denied = _authorized_comm("chat", "Chat")
        if denied is not None:
            return denied
        rows = h._chat_room_messages(room_id, user, mark_read=True)
        if rows is None:
            return h._mobile_error("NOT_FOUND", "Room chat tidak ditemukan.", 404)
        thread_raw = (request.args.get("thread_id") or "").strip()
        thread_id = int(thread_raw) if thread_raw.isdigit() and int(thread_raw) > 0 else None
        if thread_id is not None:
            rows = [r for r in rows if int(r.get("thread_id") or 0) == thread_id]

        email_lower = (user.email or "").strip().lower()
        is_admin = user.role in h.ADMIN_ROLES
        names_map = _user_names_map({str(r.get("sender_email") or "") for r in rows})

        conn = h._db_connect()
        try:
            room_row = conn.execute("SELECT * FROM chat_rooms WHERE id = ?", (room_id,)).fetchone()
            room_dict = _serialize_room(dict(room_row)) if room_row else {"id": room_id, "title": "Room"}
        finally:
            conn.close()

        messages = []
        for r in rows:
            sender = str(r.get("sender_email") or "").strip()
            is_own = sender.lower() == email_lower
            messages.append({
                **r,
                "sender_name": names_map.get(sender.lower()) or sender or "Pengguna",
                "is_own": is_own,
                "can_delete": bool(is_own or is_admin),
            })

        h._log_audit_event("chat_room", room_id, "READ", user, "Room chat dibuka dari aplikasi mobile.")
        return h._mobile_success({"room": room_dict, "messages": messages})

    @bp.post("/communication/messages")
    def mobile_comm_send_message():
        user, denied = _authorized_comm("chat", "Chat")
        if denied is not None:
            return denied
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return h._mobile_error("VALIDATION_FAILED", "Body JSON object diperlukan.", 422)
        try:
            room_id = int(data.get("room_id") or 0)
        except (TypeError, ValueError):
            room_id = 0
        try:
            thread_id = int(data.get("thread_id") or 0) or None
        except (TypeError, ValueError):
            thread_id = None
        if thread_id is not None and not h._communication_feature_available(
            user, "thread", h._communication_client_id_for_user(user)
        ):
            return h._mobile_error("COMMUNICATION_DISABLED", "Thread discussion belum aktif.", 403)
        try:
            payload = h._send_chat_message(user, room_id, data.get("message"), thread_id=thread_id)
        except h.CommunicationRateLimitError as err:
            return h._mobile_error("RATE_LIMITED", str(err), 429)
        except ValueError as err:
            return h._mobile_error("VALIDATION_FAILED", str(err), 400)
        return h._mobile_success({"message": "Pesan terkirim.", "item": payload}, 201)

    @bp.post("/communication/messages/<int:message_id>/delete")
    def mobile_comm_delete_message(message_id: int):
        user, denied = _authorized_comm("chat", "Chat")
        if denied is not None:
            return denied
        if message_id <= 0:
            return h._mobile_error("VALIDATION_FAILED", "Pesan chat tidak valid.", 400)
        try:
            h._delete_chat_message(user, message_id)
        except ValueError as err:
            return h._mobile_error("VALIDATION_FAILED", str(err), 400)
        return h._mobile_success({"id": message_id, "message": "Pesan chat dihapus."}, 200)

    @bp.get("/communication/rooms/<int:room_id>/threads")
    def mobile_comm_room_threads(room_id: int):
        user, denied = _authorized_comm("thread", "Thread discussion")
        if denied is not None:
            return denied
        rows = h._list_threads_for_room(room_id, user)
        return h._mobile_success({"items": rows, "total": len(rows)})

    @bp.post("/communication/threads")
    def mobile_comm_create_thread():
        user, denied = _authorized_comm("thread", "Thread discussion")
        if denied is not None:
            return denied
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return h._mobile_error("VALIDATION_FAILED", "Body JSON object diperlukan.", 422)
        try:
            room_id = int(data.get("room_id") or 0)
        except (TypeError, ValueError):
            room_id = 0
        if room_id <= 0:
            return h._mobile_error("VALIDATION_FAILED", "Room thread tidak valid.", 400)
        conn = h._db_connect()
        try:
            room = (
                conn.execute("SELECT * FROM chat_rooms WHERE id = ?", (room_id,)).fetchone()
                if h._table_exists(conn, "chat_rooms")
                else None
            )
        finally:
            conn.close()
        if not room or not h._user_can_access_chat_room(user, room):
            return h._mobile_error("NOT_FOUND", "Room chat tidak ditemukan.", 404)
        try:
            thread_id = h._create_thread(room_id=room_id, title=data.get("title"), actor=user)
        except ValueError as err:
            return h._mobile_error("VALIDATION_FAILED", str(err), 400)
        return h._mobile_success({"id": thread_id, "message": "Thread dibuat."}, 201)

    @bp.get("/communication/incidents")
    def mobile_comm_incidents():
        user, denied = _authorized_comm("incident", "Incident")
        if denied is not None:
            return denied
        rows = h._list_incidents_for_user(user, include_all=False)
        return h._mobile_success({"items": rows, "total": len(rows)})

    @bp.post("/communication/incidents")
    def mobile_comm_create_incident():
        user, denied = _authorized_comm("incident", "Incident")
        if denied is not None:
            return denied
        data = request.form if request.form else (request.get_json(silent=True) or {})
        if not isinstance(data, dict) and not request.form:
            return h._mobile_error("VALIDATION_FAILED", "Body JSON object diperlukan.", 422)
        title = str(data.get("title") or "").strip()
        description = str(data.get("description") or "").strip()
        config = h._communication_site_config(
            h._communication_site_id_for_user(user),
            h._communication_client_id_for_user(user),
        )
        upload_limit = max(1, int(config["attachment_limit_mb"])) * 1024 * 1024
        photo_path = None
        photo_file = request.files.get("photo")
        if photo_file and photo_file.filename:
            try:
                photo_path = h._save_upload(photo_file, "uploads/incidents", upload_limit)
            except ValueError as err:
                return h._mobile_error("VALIDATION_FAILED", str(err), 400)
        elif data.get("photo_base64"):
            try:
                photo_path = _save_base64_photo(
                    str(data.get("photo_base64")),
                    str(data.get("photo_filename") or "incident.jpg"),
                    upload_limit,
                )
            except Exception as err:
                return h._mobile_error("VALIDATION_FAILED", f"Lampiran foto tidak valid: {err}", 400)

        try:
            payload = h._save_incident(actor=user, title=title, description=description, photo_path=photo_path)
        except h.CommunicationRateLimitError as err:
            if photo_path:
                h._delete_uploaded_file(photo_path)
            return h._mobile_error("RATE_LIMITED", str(err), 429)
        except ValueError as err:
            if photo_path:
                h._delete_uploaded_file(photo_path)
            return h._mobile_error("VALIDATION_FAILED", str(err), 400)
        return h._mobile_success({"message": "Incident berhasil dilaporkan.", "item": payload}, 201)
