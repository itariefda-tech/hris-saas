"""Native Android Break Time endpoints for /api/v1/mobile/attendance/break-*."""
from __future__ import annotations

import base64
import hashlib
import uuid
from io import BytesIO
from pathlib import Path

from flask import request


def register_break_routes(bp, h):
    """Register canonical mobile Break In / Break Out endpoints."""

    def _handle_break(action: str):
        identity, _context, denied = h._mobile_bearer_identity()
        if denied:
            return denied
        user, employee, tenant_id = identity
        action_norm = h._normalize_attendance_action(action)
        if action_norm not in {h.ATTENDANCE_ACTION_BREAK_START, h.ATTENDANCE_ACTION_BREAK_END}:
            return h._mobile_error("VALIDATION_FAILED", "Aksi break tidak valid.", 400)

        payload = request.get_json(silent=True) if request.is_json else dict(request.form or {})
        if not isinstance(payload, dict):
            return h._mobile_error("VALIDATION_FAILED", "Body JSON object diperlukan.", 422)
        client_event_id = h._mobile_uuid4(str(payload.get("client_event_id") or ""))
        if not client_event_id:
            return h._mobile_error("VALIDATION_FAILED", "client_event_id UUIDv4 diperlukan.", 422)

        method = str(payload.get("method") or "gps").strip().lower()
        if method not in {"gps", "gps_selfie", "qr"}:
            return h._mobile_error("VALIDATION_FAILED", "Metode presensi tidak valid.", 422)

        lat = payload.get("lat")
        lng = payload.get("lon") if payload.get("lon") is not None else payload.get("lng")
        accuracy = payload.get("accuracy")
        selfie_base64 = payload.get("selfie_base64")
        device_timestamp = payload.get("device_timestamp") or payload.get("device_time") or h._now_ts()

        from services.mobile_api import MobileIdempotencyService, request_digest
        from services.mobile_attendance_delivery import proof_error, reserve

        digest = request_digest(
            {
                "client_event_id": client_event_id,
                "action": action_norm,
                "method": method,
                "lat": str(lat),
                "lng": str(lng),
                "qr_data": str(payload.get("qr_data") or ""),
            }
        )
        reservation, replay = reserve(h, user, tenant_id, action_norm, client_event_id, digest)
        if replay is not None:
            return replay

        def _complete(status: str, response_status: int, response_data: dict):
            c = h._db_connect()
            try:
                MobileIdempotencyService(c).complete(
                    reservation["id"],
                    tenant_id=tenant_id,
                    user_id=user.id,
                    status=status,
                    response_status=response_status,
                    response=response_data,
                )
                c.commit()
            finally:
                c.close()

        current_assignment = h._get_active_assignment(user.id)
        if not current_assignment:
            resp_data = {"error": "NO_ACTIVE_ASSIGNMENT", "message": "Belum ada penempatan aktif."}
            _complete("rejected", 400, resp_data)
            return h._mobile_error("NO_ACTIVE_ASSIGNMENT", "Belum ada penempatan aktif.", 400)

        current_site = h._get_site_by_id(h._row_get(current_assignment, "site_id"))
        local_now = h._attendance_local_now(h._row_get(current_site, "timezone") if current_site else None)
        calendar_date = local_now.strftime("%Y-%m-%d")
        business_date, open_snapshot = h._attendance_open_business_date(
            user.email,
            calendar_date=calendar_date,
            event_time=local_now.strftime("%H:%M"),
        )
        if not open_snapshot:
            business_date = calendar_date
        work_plan = (
            h._work_plan_from_attendance_snapshot(open_snapshot)
            or h._resolve_employee_work_plan(user.id, business_date)
        )
        assignment = (
            h._get_assignment_by_id(int(work_plan.get("assignment_id")))
            if work_plan.get("assignment_id")
            else current_assignment
        )
        if not assignment:
            resp_data = {"error": "NO_ACTIVE_ASSIGNMENT", "message": "Belum ada penempatan aktif."}
            _complete("rejected", 400, resp_data)
            return h._mobile_error("NO_ACTIVE_ASSIGNMENT", "Belum ada penempatan aktif.", 400)

        site = h._get_site_by_id(h._row_get(assignment, "site_id"))
        if not site:
            resp_data = {"error": "SITE_NOT_FOUND", "message": "Site penempatan tidak ditemukan."}
            _complete("rejected", 400, resp_data)
            return h._mobile_error("SITE_NOT_FOUND", "Site penempatan tidak ditemukan.", 400)
        site = dict(site) if hasattr(site, "keys") else site

        policy = (
            dict(work_plan.get("attendance_policy"))
            if isinstance(work_plan.get("attendance_policy"), dict)
            else h._resolve_attendance_policy(
                work_plan.get("site_id"),
                work_plan.get("client_id"),
                work_plan.get("shift_id"),
                business_date,
                employee_id=int(h._row_get(employee, "id") or 0) or None,
            )
        )
        capability_shadow = h._employee_capability_shadow_for_user(
            user,
            tenant_id=tenant_id,
            client_id=int(h._row_get(site, "client_id") or h._row_get(assignment, "client_id") or 0) or None,
            site_id=int(h._row_get(site, "id") or 0) or None,
            employee_id=int(h._row_get(employee, "id") or 0) or None,
            date_key=business_date,
            attendance_policy=policy,
        )
        policy = h._attendance_policy_with_employee_capabilities(policy, capability_shadow)
        capability_rejection = h._employee_capability_break_rejection(
            capability_shadow,
            action=action_norm,
        )
        if capability_rejection:
            response_data = {"error": "CAPABILITY_DISABLED", "message": capability_rejection["message"], **capability_rejection}
            _complete("rejected", 403, response_data)
            return h._mobile_error(
                "CAPABILITY_DISABLED",
                capability_rejection["message"],
                403,
                extra={"data": capability_rejection},
            )

        readiness = h._attendance_break_readiness_for_user(
            user,
            action=action_norm,
            method=method,
            date_key=business_date,
        )
        if not readiness.get("ready"):
            blocker = (readiness.get("blockers") or [{}])[0]
            code = str(blocker.get("code") or "BREAK_NOT_READY").upper()
            msg = str(blocker.get("message") or "Break belum siap dicatat.")
            _complete("rejected", 409, {"error": code, "message": msg})
            return h._mobile_error(code, msg, 409)

        qr_action = "IN" if action_norm == h.ATTENDANCE_ACTION_BREAK_START else "OUT"
        invalid = proof_error(h, payload, site, policy, qr_action if method == "qr" else action_norm)
        if invalid:
            code, message = invalid
            _complete("rejected", 422, {"error": code, "message": message})
            return h._mobile_error(code, message, 422)

        lat_f = None
        lng_f = None
        if method in {"gps", "gps_selfie"}:
            if lat is None or lng is None:
                _complete("rejected", 400, {"error": "LOCATION_REQUIRED", "message": "Lokasi GPS wajib diisi."})
                return h._mobile_error("LOCATION_REQUIRED", "Lokasi GPS wajib diisi.", 400)
            try:
                lat_f = float(lat)
                lng_f = float(lng)
            except (TypeError, ValueError):
                _complete("rejected", 400, {"error": "LOCATION_INVALID", "message": "Lokasi GPS tidak valid."})
                return h._mobile_error("LOCATION_INVALID", "Lokasi GPS tidak valid.", 400)
            work_mode_policy_snapshot = work_plan.get("work_mode_policy_snapshot") or {}
            requires_site_geofence = bool(work_mode_policy_snapshot.get("requires_site_geofence", True))
            if requires_site_geofence and not h._within_site_radius(lat_f, lng_f, site):
                _complete("rejected", 400, {"error": "OUTSIDE_GEOFENCE", "message": "Lokasi di luar radius site penempatan."})
                return h._mobile_error("OUTSIDE_GEOFENCE", "Lokasi di luar radius site penempatan.", 400)

        if method == "gps_selfie" and int(policy.get("require_selfie", 1) or 0) == 1 and not selfie_base64:
            _complete("rejected", 400, {"error": "SELFIE_REQUIRED", "message": "Selfie wajib untuk break ini."})
            return h._mobile_error("SELFIE_REQUIRED", "Selfie wajib untuk break ini.", 400)

        selfie_path = None
        selfie_sha256 = ""
        if selfie_base64:
            raw_b64 = str(selfie_base64).split(",", 1)[-1]
            try:
                img_bytes = base64.b64decode(raw_b64, validate=True)
                if len(img_bytes) > 2 * 1024 * 1024:
                    raise ValueError("Selfie terlalu besar")
                from PIL import Image
                with Image.open(BytesIO(img_bytes)) as image:
                    image.verify()
                selfie_sha256 = hashlib.sha256(img_bytes).hexdigest()
                upload_dir = Path("uploads/attendance")
                upload_dir.mkdir(parents=True, exist_ok=True)
                filename = f"mobile_break_selfie_{uuid.uuid4().hex[:12]}.jpg"
                (upload_dir / filename).write_bytes(img_bytes)
                selfie_path = f"uploads/attendance/{filename}"
            except Exception:
                _complete("rejected", 422, {"error": "SELFIE_INVALID", "message": "Selfie tidak valid atau melebihi 2 MB."})
                return h._mobile_error("SELFIE_INVALID", "Selfie tidak valid atau melebihi 2 MB.", 422)

        try:
            record = h._create_attendance_record(
                employee=employee,
                employee_email=user.email,
                action=action_norm,
                method=method,
                device_time=str(device_timestamp),
                source="mobile_app",
                selfie_path=selfie_path,
                assignment=assignment,
                site=site,
                policy=policy,
                accuracy=str(accuracy) if accuracy is not None else None,
                lat=lat_f,
                lng=lng_f,
                selfie_sha256=selfie_sha256,
                employee_user_id=user.id,
                work_plan=work_plan,
                work_date=business_date,
                source_request_id=f"mobile:{tenant_id}:{user.id}:{action_norm}:{client_event_id}",
                created_by_user_id=user.id,
            )
        except Exception:
            _complete("failed", 500, {"error": "INTERNAL_ERROR", "message": "Gagal mencatat break."})
            return h._mobile_error("INTERNAL_ERROR", "Gagal mencatat break.", 500)

        h._log_audit_event(
            entity_type="attendance",
            entity_id=record.get("id"),
            action="BREAK_START" if action_norm == h.ATTENDANCE_ACTION_BREAK_START else "BREAK_END",
            actor=user,
            summary="Break attendance tercatat dari aplikasi mobile.",
            details={
                "method": record.get("method"),
                "date": record.get("date"),
                "time": record.get("time"),
                "attendance_action": action_norm,
            },
        )
        updated_readiness = h._attendance_break_readiness_for_user(
            user,
            action=h.ATTENDANCE_ACTION_BREAK_END if action_norm == h.ATTENDANCE_ACTION_BREAK_START else h.ATTENDANCE_ACTION_BREAK_START,
            method=method,
            date_key=business_date,
        )
        receipt = {
            "receipt_id": f"rcpt_{uuid.uuid4().hex[:16]}",
            "client_event_id": client_event_id,
            "server_event_id": record.get("id"),
            "action": action_norm,
            "status": "accepted",
            "occurred_at": record.get("created_at") or h._now_ts(),
            "date": record.get("date") or business_date,
            "time": record.get("time"),
            "site_name": site.get("name"),
            "message": "Break In berhasil dicatat." if action_norm == h.ATTENDANCE_ACTION_BREAK_START else "Break Out berhasil dicatat.",
            "break": updated_readiness.get("break") or {},
            "capability_revision": capability_shadow.get("revision"),
        }
        _complete("accepted", 200, receipt)
        return h._mobile_success(receipt, 200)

    @bp.post("/attendance/break-start")
    def mobile_attendance_break_start():
        return _handle_break(h.ATTENDANCE_ACTION_BREAK_START)

    @bp.post("/attendance/break-end")
    def mobile_attendance_break_end():
        return _handle_break(h.ATTENDANCE_ACTION_BREAK_END)
