"""Native Android Guard Tour endpoints for /api/v1/mobile/patrol/*."""
from __future__ import annotations

import json
from flask import request

from services.mobile_api import (
    MobileIdempotencyConflict,
    MobileIdempotencyService,
    request_digest,
)


def register_guard_tour_routes(bp, h):
    def _authorized_identity():
        actor, _, denied = h._mobile_bearer_identity()
        if denied is not None:
            return None, denied
        user, employee, tenant_id = actor
        if user.role not in h.EMPLOYEE_ROLES:
            return None, h._mobile_error("FORBIDDEN", "Guard Tour khusus untuk akun employee.", 403)
        blocked = h._require_client_addon(user, h.ADDON_PATROL, "Guard Tour")
        if blocked is not None:
            resp, code = blocked if isinstance(blocked, tuple) else (blocked, 403)
            payload = resp.get_json(silent=True) if hasattr(resp, "get_json") else {}
            err_code = str((payload or {}).get("code") or ("CAPABILITY_DISABLED" if int(code) == 409 else "ADDON_REQUIRED"))
            err_msg = str((payload or {}).get("message") or "Akses Guard Tour tidak aktif.")
            extra = {"capability_key": "patrol.guard_tour"} if err_code == "CAPABILITY_DISABLED" else None
            return None, h._mobile_error(err_code, err_msg, int(code), extra=extra)
        return (user, employee, tenant_id), None

    def _reserve_operation(tenant_id: int, user_id: int, operation_type: str, client_event_id: str, digest: str):
        conn = h._db_connect()
        try:
            service = MobileIdempotencyService(conn)
            row = service.reserve(
                tenant_id=tenant_id,
                user_id=user_id,
                operation_type=operation_type,
                client_event_id=client_event_id,
                digest=digest,
            )
            conn.commit()
            if row["is_new"]:
                return row, None
            if row["status"] == "accepted":
                stored = json.loads(row["response_json"] or "{}")
                return None, h._mobile_success(stored, int(row["response_status"] or 200))
            if row["status"] in {"rejected", "failed"}:
                stored = json.loads(row["response_json"] or "{}")
                return None, h._mobile_error(
                    str(stored.get("error") or "REQUEST_REJECTED"),
                    str(stored.get("message") or "Permintaan Guard Tour ditolak."),
                    int(row["response_status"] or 400),
                    extra={"data": stored.get("data")} if stored.get("data") is not None else None,
                )
            return None, h._mobile_error(
                "OPERATION_PROCESSING",
                "Permintaan Guard Tour masih diproses.",
                409,
                retryable=True,
            )
        except MobileIdempotencyConflict:
            return None, h._mobile_error(
                "IDEMPOTENCY_CONFLICT",
                "client_event_id sudah dipakai untuk payload berbeda.",
                409,
            )
        finally:
            conn.close()

    def _complete_operation(
        reservation_id: int,
        tenant_id: int,
        user_id: int,
        status: str,
        response_status: int,
        payload: dict,
    ) -> None:
        conn = h._db_connect()
        try:
            MobileIdempotencyService(conn).complete(
                reservation_id,
                tenant_id=tenant_id,
                user_id=user_id,
                status=status,
                response_status=response_status,
                response=payload,
            )
            conn.commit()
        finally:
            conn.close()

    def _extract_scan_input():
        if request.is_json:
            payload = request.get_json(silent=True)
            if not isinstance(payload, dict):
                return None, None, h._mobile_error("VALIDATION_FAILED", "Body JSON object diperlukan.", 422)
            return payload, None, None
        form = request.form or {}
        payload = {
            "client_event_id": form.get("client_event_id") or form.get("client_request_id") or "",
            "tour_id": form.get("tour_id") or "",
            "method": form.get("method") or "qr",
            "scan_data": form.get("scan_data") or form.get("scan_payload") or form.get("tag_uid") or form.get("nfc_tag") or "",
            "lat": form.get("lat"),
            "lng": form.get("lng") if form.get("lng") is not None else form.get("lon"),
            "accuracy": form.get("accuracy") or "",
            "device_timestamp": form.get("device_timestamp") or form.get("device_time") or "",
            "note": form.get("note") or form.get("scan_note") or "",
            "area_checks": h._parse_patrol_ops_checklist(form.get("area_checks") or form.get("checklist")),
            "offline_captured": form.get("offline_captured"),
            "mock_location": form.get("mock_location") if form.get("mock_location") is not None else form.get("is_mock_location"),
            "scan_proof": form.get("scan_proof") or "",
            "selfie_base64": form.get("selfie_base64") or "",
        }
        return payload, request.files.get("selfie"), None

    def _run_scan_item(user, payload: dict, *, selfie_file=None, fallback_tour_id: int | None = None):
        scan_payload_value = (
            payload.get("scan_data")
            or payload.get("scan_payload")
            or payload.get("tag_uid")
            or payload.get("nfc_tag")
            or payload.get("qr_code")
            or ""
        )
        raw_tour_id = payload.get("tour_id")
        if raw_tour_id in (None, "") and fallback_tour_id:
            raw_tour_id = fallback_tour_id
        raw_lat = payload.get("lat")
        raw_lng = payload.get("lng") if payload.get("lng") is not None else payload.get("lon")
        area_checks = h._parse_patrol_ops_checklist(payload.get("area_checks") or payload.get("checklist"))
        raw_event_id = str(payload.get("client_event_id") or payload.get("client_request_id") or "").strip()
        device_time_val = str(payload.get("device_timestamp") or payload.get("device_time") or "").strip()
        return h._guard_tour_scan_for_user(
            user,
            method=str(payload.get("method") or "qr").strip().lower(),
            scan_payload=str(scan_payload_value).strip(),
            tour_id_raw="" if raw_tour_id is None else raw_tour_id,
            lat_raw="" if raw_lat is None else str(raw_lat),
            lng_raw="" if raw_lng is None else str(raw_lng),
            accuracy_raw=str(payload.get("accuracy") or ""),
            device_time_raw=device_time_val,
            scan_note=str(payload.get("note") or payload.get("scan_note") or ""),
            area_checks=area_checks,
            client_request_id=raw_event_id,
            scan_proof=str(payload.get("scan_proof") or ""),
            selfie_file=selfie_file,
            selfie_base64=str(payload.get("selfie_base64") or ""),
            skip_scan_proof=True,
            allow_offline_timestamp=True,
            offline_captured=h._parse_patrol_ops_bool(payload.get("offline_captured")) or bool(device_time_val),
            is_mock_location=h._parse_patrol_ops_bool(
                payload.get("mock_location") if payload.get("mock_location") is not None else payload.get("is_mock_location")
            ),
            include_offline_manifest=False,
        )

    @bp.get("/patrol/status")
    def mobile_patrol_status():
        identity, denied = _authorized_identity()
        if denied is not None:
            return denied
        user, _employee, _tenant_id = identity
        route_id_raw = (request.args.get("route_id") or "").strip()
        preferred_route_id = int(route_id_raw) if route_id_raw.isdigit() else None
        return h._mobile_success(
            h._patrol_status_payload(
                user,
                preferred_route_id=preferred_route_id,
                include_offline_manifest=True,
            )
        )

    @bp.post("/patrol/start")
    def mobile_patrol_start():
        identity, denied = _authorized_identity()
        if denied is not None:
            return denied
        user, _employee, tenant_id = identity
        payload = request.get_json(silent=True) if request.is_json else dict(request.form or {})
        if not isinstance(payload, dict):
            return h._mobile_error("VALIDATION_FAILED", "Body JSON object diperlukan.", 422)
        client_event_id = h._mobile_uuid4(str(payload.get("client_event_id") or ""))
        if not client_event_id:
            return h._mobile_error("VALIDATION_FAILED", "client_event_id UUIDv4 diperlukan.", 422)
        try:
            requested_route_id = int(payload.get("route_id") or 0)
        except (TypeError, ValueError):
            return h._mobile_error("VALIDATION_FAILED", "route_id harus berupa angka.", 422)
        started_at = str(payload.get("started_at") or payload.get("device_timestamp") or "").strip() or None

        digest = request_digest({"route_id": requested_route_id, "started_at": started_at or ""})
        reservation, replay = _reserve_operation(tenant_id, user.id, "guard_tour.start", client_event_id, digest)
        if replay is not None:
            return replay

        ok, status_code, err_code, message, data = h._guard_tour_start_for_user(
            user,
            requested_route_id=requested_route_id,
            tour_started_at=started_at,
            include_offline_manifest=False,
        )
        if ok:
            resp = {"client_event_id": client_event_id, "message": message, **(data or {})}
            _complete_operation(reservation["id"], tenant_id, user.id, "accepted", status_code, resp)
            return h._mobile_success(resp, status_code)
        err_record = {"error": err_code or "PATROL_START_REJECTED", "message": message}
        _complete_operation(reservation["id"], tenant_id, user.id, "rejected", status_code, err_record)
        return h._mobile_error(err_record["error"], message, status_code)

    @bp.post("/patrol/scan")
    def mobile_patrol_scan():
        identity, denied = _authorized_identity()
        if denied is not None:
            return denied
        user, _employee, tenant_id = identity
        payload, selfie_file, parse_err = _extract_scan_input()
        if parse_err is not None:
            return parse_err
        client_event_id = h._mobile_uuid4(str(payload.get("client_event_id") or ""))
        if not client_event_id:
            return h._mobile_error("VALIDATION_FAILED", "client_event_id UUIDv4 diperlukan.", 422)

        digest_source = {
            key: value
            for key, value in payload.items()
            if key not in {"selfie", "selfie_base64"}
        }
        if payload.get("selfie_base64"):
            digest_source["has_selfie"] = True
        elif selfie_file and getattr(selfie_file, "filename", None):
            digest_source["selfie_filename"] = selfie_file.filename
        digest = request_digest(digest_source)
        reservation, replay = _reserve_operation(tenant_id, user.id, "guard_tour.scan", client_event_id, digest)
        if replay is not None:
            return replay

        ok, status_code, err_code, message, data = _run_scan_item(user, payload, selfie_file=selfie_file)
        if ok:
            resp = {"client_event_id": client_event_id, "message": message, **(data or {})}
            _complete_operation(reservation["id"], tenant_id, user.id, "accepted", status_code, resp)
            return h._mobile_success(resp, status_code)
        err_record = {"error": err_code or "PATROL_SCAN_REJECTED", "message": message}
        if data is not None:
            err_record["data"] = data
        _complete_operation(reservation["id"], tenant_id, user.id, "rejected", status_code, err_record)
        return h._mobile_error(
            err_record["error"],
            message,
            status_code,
            extra={"data": data} if data is not None else None,
        )

    @bp.post("/patrol/sync")
    def mobile_patrol_sync():
        identity, denied = _authorized_identity()
        if denied is not None:
            return denied
        user, _employee, tenant_id = identity
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return h._mobile_error("VALIDATION_FAILED", "Body JSON object diperlukan.", 422)
        batch_event_id = h._mobile_uuid4(str(payload.get("client_event_id") or ""))
        if not batch_event_id:
            return h._mobile_error("VALIDATION_FAILED", "client_event_id UUIDv4 batch diperlukan.", 422)
        scans = payload.get("scans") if isinstance(payload.get("scans"), list) else []
        if len(scans) > h.PATROL_MAX_CHECKPOINTS:
            return h._mobile_error("VALIDATION_FAILED", "Batch sync maksimal 30 scan.", 422)

        start_spec = payload.get("start") if isinstance(payload.get("start"), dict) else None
        if start_spec is None and not scans:
            return h._mobile_error("VALIDATION_FAILED", "Minimal sertakan start atau scans untuk disinkronkan.", 422)

        digest = request_digest({"start": start_spec or {}, "scans_count": len(scans), "scan_ids": [str(item.get("client_event_id") or "") for item in scans if isinstance(item, dict)]})
        reservation, replay = _reserve_operation(tenant_id, user.id, "guard_tour.sync", batch_event_id, digest)
        if replay is not None:
            return replay

        active_tour_id = None
        start_result = None
        preferred_route_id = None
        if start_spec is not None:
            try:
                req_route_id = int(start_spec.get("route_id") or 0)
            except (TypeError, ValueError):
                req_route_id = 0
            preferred_route_id = req_route_id or None
            s_ok, s_status, s_err, s_msg, s_data = h._guard_tour_start_for_user(
                user,
                requested_route_id=req_route_id,
                tour_started_at=str(start_spec.get("started_at") or start_spec.get("device_timestamp") or "").strip() or None,
                include_offline_manifest=False,
            )
            active_tour_id = ((s_data or {}).get("tour") or {}).get("id")
            start_result = {"ok": s_ok, "status": s_status, "code": s_err or None, "message": s_msg}

        def _scan_sort_key(indexed_item):
            idx, item = indexed_item
            if not isinstance(item, dict):
                return ("", idx)
            ts = str(item.get("device_timestamp") or item.get("device_time") or "").strip()
            return (ts, idx)

        ordered_scans = sorted(enumerate(scans), key=_scan_sort_key)
        results = []
        synced_count = 0
        failed_count = 0
        for _idx, item in ordered_scans:
            if not isinstance(item, dict):
                failed_count += 1
                results.append({"client_event_id": "", "ok": False, "code": "VALIDATION_FAILED", "message": "Item scan harus berupa object."})
                continue
            item_event_id = h._mobile_uuid4(str(item.get("client_event_id") or item.get("client_request_id") or ""))
            if not item_event_id:
                failed_count += 1
                results.append({"client_event_id": str(item.get("client_event_id") or ""), "ok": False, "code": "VALIDATION_FAILED", "message": "client_event_id scan harus UUIDv4 valid."})
                continue
            item_payload = {**item, "client_event_id": item_event_id, "offline_captured": True}
            ok, _code_http, err_code, message, data = _run_scan_item(
                user,
                item_payload,
                fallback_tour_id=active_tour_id,
            )
            if ok:
                synced_count += 1
            else:
                failed_count += 1
            results.append({
                "client_event_id": item_event_id,
                "ok": ok,
                "code": None if ok else (err_code or "PATROL_SCAN_REJECTED"),
                "message": message,
                "scan_id": (data or {}).get("scan_id"),
            })

        latest_status = h._patrol_status_payload(
            user,
            preferred_route_id=preferred_route_id,
            include_offline_manifest=False,
        )
        batch_response = {
            "client_event_id": batch_event_id,
            "start": start_result,
            "synced_count": synced_count,
            "failed_count": failed_count,
            "results": results,
            "patrol": latest_status,
        }
        _complete_operation(reservation["id"], tenant_id, user.id, "accepted", 200, batch_response)
        return h._mobile_success(batch_response, 200)

    @bp.route("/patrol/checkpoints/<int:checkpoint_id>/bind-nfc", methods=["POST"])
    def mobile_patrol_bind_nfc(checkpoint_id: int):
        actor, _, denied = h._mobile_bearer_identity()
        if denied is not None:
            return denied
        user, _employee, tenant_id = actor
        if user.role not in (h.ADMIN_ROLES | {"supervisor", "admin_asistent", "manager_operational"}):
            return h._mobile_error("FORBIDDEN", "Hanya Admin/Supervisor yang dapat mengikat UID NFC fisik.", 403)
        payload = request.get_json(silent=True) or {}
        if not isinstance(payload, dict):
            return h._mobile_error("VALIDATION_FAILED", "Body JSON tidak valid.", 400)
        nfc_uid = str(payload.get("nfc_uid") or payload.get("nfc_tag") or payload.get("tag_uid") or "").strip()
        checkpoint = h._client_patrol_checkpoint_by_id(checkpoint_id)
        if not checkpoint:
            return h._mobile_error("CHECKPOINT_NOT_FOUND", "Checkpoint tidak ditemukan.", 404)
        route = h._patrol_route_by_id(int(h._row_get(checkpoint, "route_id") or 0))
        site_id = int(h._row_get(route, "site_id") or 0) if route else 0
        if user.role in {"supervisor", "admin_asistent", "manager_operational"}:
            allowed_sites = h._patrol_ops_allowed_site_ids(user)
            if allowed_sites is not None and site_id not in allowed_sites:
                return h._mobile_error("FORBIDDEN", "Checkpoint berada di luar site Anda.", 403)
        ok, status_code, message, updated_cp = h._patrol_bind_checkpoint_nfc_uid(
            checkpoint_id,
            nfc_uid,
            site_id=site_id or None,
        )
        if not ok:
            code = "NFC_UID_CONFLICT" if status_code == 409 else "VALIDATION_FAILED"
            return h._mobile_error(code, message, status_code)
        h._log_audit_event(
            entity_type="patrol_checkpoint",
            entity_id=checkpoint_id,
            action="MOBILE_BIND_NFC",
            actor=user,
            summary="UID NFC fisik diikat ke checkpoint dari aplikasi mobile.",
            details={"site_id": site_id, "route_id": int(h._row_get(route, "id") or 0), "nfc_tag": h._row_get(updated_cp, "nfc_tag"), "tenant_id": tenant_id},
        )
        return h._mobile_success(
            {
                "checkpoint_id": checkpoint_id,
                "route_id": int(h._row_get(route, "id") or 0),
                "nfc_tag": h._row_get(updated_cp, "nfc_tag"),
                "checkpoint": updated_cp,
                "message": message,
            },
            200,
        )

    @bp.route("/patrol/checkpoints/<int:checkpoint_id>/bind-nfc", methods=["POST"])
    def mobile_patrol_bind_nfc_uid(checkpoint_id: int):
        h = _h()
        user, auth_err = h._require_mobile_auth()
        if auth_err:
            return auth_err
        allowed_roles = h.ADMIN_ROLES | {"supervisor", "admin_asistent", "manager_operational"}
        if not user or user.role not in allowed_roles:
            return h._mobile_error("FORBIDDEN", "Hanya admin atau supervisor yang dapat mengikat UID NFC.", 403)
        body = request.get_json(silent=True) or {}
        if not isinstance(body, dict):
            return h._mobile_error("VALIDATION_FAILED", "Payload JSON tidak valid.", 400)
        checkpoint = h._client_patrol_checkpoint_by_id(checkpoint_id)
        if not checkpoint:
            return h._mobile_error("CHECKPOINT_NOT_FOUND", "Checkpoint tidak ditemukan.", 404)
        route = h._patrol_route_by_id(int(checkpoint.get("route_id") or 0))
        if not route:
            return h._mobile_error("ROUTE_NOT_FOUND", "Route checkpoint tidak ditemukan.", 404)
        allowed_sites = h._patrol_ops_allowed_site_ids(user)
        route_site_id = int(route.get("site_id") or 0)
        if allowed_sites is not None and route_site_id not in allowed_sites:
            return h._mobile_error("FORBIDDEN", "Checkpoint berada di luar cakupan site akun Anda.", 403)
        ok, status_code, message, updated = h._patrol_bind_checkpoint_nfc_uid(
            checkpoint_id,
            str(body.get("nfc_uid") or body.get("nfc_tag") or ""),
            site_id=route_site_id,
        )
        if not ok:
            err_code = "NFC_UID_CONFLICT" if status_code == 409 else "VALIDATION_FAILED"
            return h._mobile_error(err_code, message, status_code)
        h._log_audit_event(
            entity_type="patrol_checkpoint",
            entity_id=checkpoint_id,
            action="MOBILE_BIND_NFC_UID",
            actor=user,
            summary="UID NFC fisik diikat ke checkpoint dari mobile.",
            details={"site_id": route_site_id, "route_id": int(route.get("id") or 0)},
        )
        return h._mobile_success({"checkpoint": updated}, 200)
