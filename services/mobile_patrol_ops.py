"""Native Android Patrol Ops endpoints for /api/v1/mobile/patrol-ops/*."""
from __future__ import annotations

import base64
from io import BytesIO

from flask import request
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename


def register_patrol_ops_routes(bp, h):
    """Register mobile Patrol Ops create & timeline endpoints mirroring DSBEV1."""

    def _authorized_patrol_ops_employee():
        actor, _, denied = h._mobile_bearer_identity()
        if denied is not None:
            return None, denied
        user, employee, tenant_id = actor
        if user.role not in h.EMPLOYEE_ROLES:
            return None, h._mobile_error("FORBIDDEN", "Patroli Ops khusus untuk akun employee.", 403)
        assignment = h._get_active_assignment(user.id)
        if not employee or not assignment:
            return None, h._mobile_error("NO_ACTIVE_ASSIGNMENT", "Pegawai belum memiliki assignment aktif.", 400)
        site = h._get_site_by_id(h._row_get(assignment, "site_id"))
        if not site:
            return None, h._mobile_error("SITE_NOT_FOUND", "Site aktif tidak ditemukan.", 400)
        client_id = int(h._row_get(site, "client_id") or h._row_get(assignment, "client_id") or 0) or None
        blocked = h._require_client_addon(user, h.ADDON_PATROL_OPS, "Patroli Notes & Report", client_id)
        if blocked is not None:
            resp, code = blocked if isinstance(blocked, tuple) else (blocked, 403)
            payload = resp.get_json(silent=True) if hasattr(resp, "get_json") else {}
            err_code = str((payload or {}).get("code") or ("CAPABILITY_DISABLED" if int(code) == 409 else "ADDON_REQUIRED"))
            err_msg = str((payload or {}).get("message") or "Akses Patroli Ops tidak aktif.")
            extra = {"capability_key": "patrol.ops"} if err_code == "CAPABILITY_DISABLED" else None
            return None, h._mobile_error(err_code, err_msg, int(code), extra=extra)
        today_key = h._attendance_local_now(h._row_get(site, "timezone")).date().isoformat()
        cap_shadow = h._employee_capability_shadow_for_user(
            user,
            tenant_id=tenant_id,
            client_id=client_id,
            site_id=int(h._row_get(site, "id") or 0) or None,
            employee_id=int(h._row_get(employee, "id") or 0) or None,
            date_key=today_key,
        )
        if cap_shadow and h._employee_capability_decision_is_authoritative(cap_shadow, "patrol.ops"):
            caps_map = (cap_shadow.get("capabilities") or {}) if isinstance(cap_shadow, dict) else {}
            if not bool((caps_map.get("patrol.ops") or {}).get("enabled")):
                return None, h._mobile_error(
                    "CAPABILITY_DISABLED",
                    "Fitur Patroli Ops dinonaktifkan oleh admin pada Employee Capability.",
                    409,
                    extra={"capability_key": "patrol.ops"},
                )
        return (user, employee, assignment, site, tenant_id), None

    def _save_base64_evidence(raw_b64: str, raw_name: str, *, allow_evidence: bool) -> tuple[str, str]:
        cleaned = str(raw_b64 or "").strip()
        mime = "image/jpeg"
        if cleaned.startswith("data:") and "," in cleaned:
            header, cleaned = cleaned.split(",", 1)
            if ";" in header:
                mime = header[5:].split(";", 1)[0].strip() or mime
        raw_bytes = base64.b64decode(cleaned, validate=True)
        if len(raw_bytes) > 10 * 1024 * 1024:
            raise ValueError("Ukuran file evidence maksimal 10 MB.")
        ext_map = {
            "image/jpeg": ".jpg",
            "image/jpg": ".jpg",
            "image/png": ".png",
            "image/webp": ".webp",
            "application/pdf": ".pdf",
            "video/mp4": ".mp4",
        }
        safe_name = secure_filename(raw_name or "") or f"evidence{ext_map.get(mime, '.jpg')}"
        storage = FileStorage(stream=BytesIO(raw_bytes), filename=safe_name, content_type=mime)
        photo_sha256 = h._upload_sha256(storage)
        photo_path = h._save_upload(storage, "uploads/patrol_ops", 10 * 1024 * 1024, allow_evidence=allow_evidence)
        return photo_path, photo_sha256

    @bp.get("/patrol-ops/timeline")
    @bp.get("/patrol_ops/timeline")
    def mobile_patrol_ops_timeline():
        identity, denied = _authorized_patrol_ops_employee()
        if denied is not None:
            return denied
        user, _employee, assignment, site, _tenant_id = identity
        local_today = h._attendance_local_now(h._row_get(site, "timezone")).date().isoformat()
        date_value = h._normalize_date_input(request.args.get("date") or "") or local_today
        rows = h._patrol_ops_events(
            employee_email=user.email,
            date_from=date_value,
            date_to=date_value,
            limit=80,
        )
        site_id = int(h._row_get(site, "id") or h._row_get(assignment, "site_id") or 0) or None
        site_rows = (
            h._patrol_ops_events(site_id=site_id, date_from=date_value, date_to=date_value, limit=100)
            if site_id
            else rows
        )
        return h._mobile_success(
            {
                "date": date_value,
                "items": [h._patrol_ops_event_payload(row) for row in rows],
                "summary": h._patrol_ops_summary(site_rows),
            }
        )

    @bp.post("/patrol-ops/create")
    @bp.post("/patrol_ops/create")
    def mobile_patrol_ops_create():
        identity, denied = _authorized_patrol_ops_employee()
        if denied is not None:
            return denied
        user, employee, assignment, site, _tenant_id = identity
        data = request.form if request.form else (request.get_json(silent=True) or {})
        if not isinstance(data, dict) and not request.form:
            return h._mobile_error("VALIDATION_FAILED", "Body JSON object diperlukan.", 422)

        category = h._normalize_patrol_ops_category(data.get("category"))
        if not category:
            return h._mobile_error("VALIDATION_FAILED", "Kategori patroli tidak valid.", 400)

        raw_client_req_id = data.get("client_request_id") or data.get("client_event_id")
        client_request_id = h._normalize_patrol_ops_client_request_id(raw_client_req_id)
        existing_request = (
            h._patrol_ops_event_by_client_request_id(user.id, client_request_id)
            if client_request_id
            else None
        )
        if existing_request:
            report_id = h._patrol_ops_report_id_for_event(int(h._row_get(existing_request, "id") or 0))
            if h._patrol_ops_is_critical(existing_request) and not int(h._row_get(existing_request, "chat_room_id") or 0):
                try:
                    h._ensure_patrol_ops_incident_room(
                        int(h._row_get(existing_request, "id") or 0),
                        actor=user,
                        site=site,
                        note=h._row_get(existing_request, "note") or "",
                        photo_path=h._row_get(existing_request, "photo_path") or "",
                    )
                except Exception as exc:
                    h._log_patrol_ops_audit(
                        "INCIDENT_ROOM_FAILED",
                        user,
                        int(h._row_get(existing_request, "id") or 0),
                        "Gagal membuat room koordinasi untuk request Patrol Ops idempotent.",
                        {"error": str(exc)},
                    )
            return h._mobile_success(
                {
                    "id": int(h._row_get(existing_request, "id") or 0),
                    "report_id": report_id,
                    "idempotent": True,
                    "message": "Aktivitas patroli sudah tersimpan.",
                },
                200,
            )

        note = str(data.get("note") or data.get("description") or "").strip()
        event_type = str(data.get("event_type") or data.get("type") or "").strip()
        is_emergency = h._parse_patrol_ops_bool(data.get("is_emergency")) or event_type.lower() == "emergency"
        if is_emergency:
            category = "incident"
            event_type = "emergency"

        direction = str(data.get("direction") or "").strip().lower()
        vehicle_plate = str(data.get("vehicle_plate") or "").strip().upper()
        vehicle_type = str(data.get("vehicle_type") or "").strip()
        area_condition = str(data.get("area_condition") or "").strip()[:240]
        pending_issue = str(data.get("pending_issue") or "").strip()[:240]
        visitor_name = str(data.get("visitor_name") or "").strip()[:160]
        location = str(data.get("location") or "").strip()[:240]
        patrol_area = str(data.get("patrol_area") or "").strip()[:160]

        structured_parts = []
        if category == "handover":
            if area_condition:
                structured_parts.append(f"Kondisi area: {area_condition}")
            if pending_issue:
                structured_parts.append(f"Pending issue: {pending_issue}")
        elif category == "gate" and visitor_name:
            structured_parts.append(f"Visitor/Driver: {visitor_name}")
        elif category == "incident" and location:
            structured_parts.append(f"Lokasi: {location}")
        elif category == "activity" and event_type.lower() != "evidence" and patrol_area:
            structured_parts.append(f"Area/post: {patrol_area}")
        if structured_parts:
            prefix = " | ".join(structured_parts)
            note = f"{prefix} — {note}" if note else prefix

        severity = h._normalize_patrol_ops_severity(data.get("severity"), category)
        if is_emergency:
            severity = "critical"
        checklist = h._parse_patrol_ops_checklist(data.get("checklist"))
        lat = h._parse_optional_float(data.get("lat") if data.get("lat") is not None else data.get("latitude"))
        lng = h._parse_optional_float(
            data.get("lng")
            if data.get("lng") is not None
            else (data.get("lon") if data.get("lon") is not None else data.get("longitude"))
        )
        gps_accuracy = str(data.get("gps_accuracy") or data.get("accuracy") or "").strip()[:80]
        gps_unavailable_reason = str(data.get("gps_unavailable_reason") or "").strip()[:200]
        device_time = str(data.get("device_time") or data.get("device_timestamp") or "").strip()[:80]
        if is_emergency and not note:
            note = "Emergency signal from field"

        report_time = h._now_ts()
        photo_path = ""
        photo_sha256 = ""
        allow_evidence = event_type.lower() == "evidence"
        if "photo" in request.files and request.files["photo"].filename:
            try:
                photo_file = request.files["photo"]
                photo_sha256 = h._upload_sha256(photo_file)
                photo_path = h._save_upload(
                    photo_file,
                    "uploads/patrol_ops",
                    10 * 1024 * 1024,
                    allow_evidence=allow_evidence,
                )
            except ValueError as err:
                return h._mobile_error("VALIDATION_FAILED", str(err), 400)
        elif data.get("photo_base64"):
            try:
                photo_path, photo_sha256 = _save_base64_evidence(
                    str(data.get("photo_base64")),
                    str(data.get("photo_filename") or "evidence.jpg"),
                    allow_evidence=allow_evidence,
                )
            except Exception as err:
                return h._mobile_error("VALIDATION_FAILED", f"File evidence tidak valid: {err}", 400)

        if not h._assignment_working_period_contains(assignment, report_time):
            return h._mobile_error("ASSIGNMENT_PERIOD_INVALID", "Waktu report tidak sesuai periode kerja assignment.", 400)
        if category == "activity" and event_type.lower() == "evidence" and not photo_path:
            return h._mobile_error("VALIDATION_FAILED", "File evidence wajib dipilih.", 400)
        if category == "activity" and not (event_type or note or photo_path):
            return h._mobile_error("VALIDATION_FAILED", "Catatan wajib berisi jenis aktivitas, catatan, atau foto.", 400)
        if category == "gate":
            if direction not in {"in", "out"}:
                return h._mobile_error("VALIDATION_FAILED", "Gate log wajib memilih masuk atau keluar.", 400)
            if not vehicle_plate and not (event_type.lower() in {"visitor", "goods"} and visitor_name):
                return h._mobile_error("VALIDATION_FAILED", "Plat nomor wajib diisi.", 400)
        if category == "incident" and not note:
            return h._mobile_error("VALIDATION_FAILED", "Deskripsi insiden wajib diisi.", 400)
        if category == "incident" and severity == "critical" and not (lat is not None and lng is not None):
            gps_unavailable_reason = gps_unavailable_reason or "gps_unavailable"
        if category == "handover" and not (checklist or note or photo_path):
            return h._mobile_error("VALIDATION_FAILED", "Handover wajib berisi checklist, catatan, atau foto.", 400)

        try:
            event_id, report_id = h._create_patrol_ops_event_with_report(
                category=category,
                event_type=event_type or category,
                severity=severity,
                direction=direction,
                vehicle_plate=vehicle_plate,
                vehicle_type=vehicle_type,
                note=note,
                checklist=checklist,
                photo_path=photo_path,
                photo_sha256=photo_sha256,
                lat=lat,
                lng=lng,
                gps_accuracy=gps_accuracy,
                gps_unavailable_reason=gps_unavailable_reason,
                device_time=device_time,
                is_emergency=is_emergency,
                user=user,
                employee=employee,
                assignment=assignment,
                site=site,
                client_request_id=client_request_id,
            )
        except h.DuplicateSubmissionError as err:
            return h._mobile_error("DUPLICATE_SUBMISSION", str(err), 409)

        h._log_patrol_ops_audit(
            "CREATE",
            user,
            event_id,
            "Patroli Ops event dibuat dari aplikasi mobile.",
            {
                "report_id": report_id,
                "client_id": int(h._row_get(site, "client_id") or 0),
                "site_id": int(h._row_get(site, "id") or 0),
                "category": category,
                "severity": severity,
                "status": "open",
                "is_emergency": is_emergency,
                "has_location": lat is not None and lng is not None,
                "gps_unavailable_reason": gps_unavailable_reason,
                "has_photo_sha256": bool(photo_sha256),
                "client_request_id": client_request_id,
            },
        )
        if category == "incident" and severity == "critical":
            try:
                h._ensure_patrol_ops_incident_room(event_id, actor=user, site=site, note=note, photo_path=photo_path)
            except Exception as exc:
                h._log_patrol_ops_audit(
                    "INCIDENT_ROOM_FAILED",
                    user,
                    event_id,
                    "Gagal membuat room koordinasi untuk Patrol Ops critical incident.",
                    {"error": str(exc)},
                )
            h._notify_patrol_ops_critical_incident(event_id, user, site, note)
        return h._mobile_success(
            {
                "id": event_id,
                "report_id": report_id,
                "message": "Aktivitas patroli tersimpan.",
            },
            201,
        )
