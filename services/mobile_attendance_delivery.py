"""Transport guards for durable Attendance delivery and canonical QR validation."""
import json
import math
import os
from datetime import datetime, timezone

from services.mobile_api import MobileIdempotencyConflict, MobileIdempotencyService


def reserve(h, user, tenant, action, event_id, digest):
    conn = h._db_connect()
    try:
        service = MobileIdempotencyService(conn)
        row = service.reserve(tenant_id=tenant, user_id=user.id, operation_type=f"attendance.{action}",
                              client_event_id=event_id, digest=digest)
        conn.commit()
        if row["is_new"]:
            return row, None
        if row["status"] == "accepted":
            return None, h._mobile_success(json.loads(row["response_json"]), row["response_status"])
        if row["status"] in {"rejected", "failed"}:
            data = json.loads(row["response_json"] or "{}")
            return None, h._mobile_error(data.get("error", "REQUEST_REJECTED"), data.get("message", "Presensi ditolak."),
                                         row["response_status"] or 422)
        # Recover a committed event whose response/receipt completion was lost.
        key = f"mobile:{tenant}:{user.id}:{action}:{event_id}"
        record = h._attendance_idempotent_replay_with_conn(conn, key)
        if record:
            receipt = {"receipt_id": f"rcpt_{row['id']}", "client_event_id": event_id,
                "server_event_id": record.get("canonical_writer_event_id") or record["id"], "action": action,
                "status": "accepted", "occurred_at": record.get("created_at"), "date": record["date"],
                "time": record["time"], "message": "Presensi tersimpan; bukti dipulihkan."}
            service.complete(row["id"], tenant_id=tenant, user_id=user.id, status="accepted", response_status=200, response=receipt)
            conn.commit()
            return None, h._mobile_success(receipt)
        changed = conn.execute("UPDATE mobile_idempotency_records SET updated_at=? WHERE id=? AND status='processing' "
            "AND updated_at < strftime('%Y-%m-%dT%H:%M:%SZ','now','-120 seconds')",
            (h._mobile_server_time(), row["id"])).rowcount
        conn.commit()
        if changed:
            return row, None
        return None, h._mobile_error("OPERATION_PROCESSING", "Presensi masih diproses. ID transaksi tetap sama.", 409, retryable=True)
    except MobileIdempotencyConflict:
        return None, h._mobile_error("IDEMPOTENCY_CONFLICT", "ID transaksi sudah dipakai untuk payload berbeda.", 409)
    finally:
        conn.close()


def proof_error(h, payload, site, policy, action):
    method = str(payload.get("method") or "gps").lower()
    if method == "qr":
        if not int(policy.get("allow_qr", 0) or 0):
            return "METHOD_NOT_ALLOWED", "QR tidak diizinkan oleh policy."
        valid, message = h._validate_qr_data(str(payload.get("qr_data") or ""),
            client_id=site.get("client_id"), site_id=site.get("id"), action=action)
        if not valid:
            return "QR_INVALID", message
    else:
        if not int(policy.get("allow_gps", 0) or 0):
            return "METHOD_NOT_ALLOWED", "GPS tidak diizinkan oleh policy."
        try:
            lat, lon = float(payload.get("lat")), float(payload.get("lon", payload.get("lng")))
            if not math.isfinite(lat) or not math.isfinite(lon) or not -90 <= lat <= 90 or not -180 <= lon <= 180:
                raise ValueError()
        except (ValueError, TypeError):
            return "LOCATION_INVALID", "Koordinat GPS tidak valid."
    if int(policy.get("require_selfie", 0) or 0) and not payload.get("selfie_base64"):
        return "SELFIE_REQUIRED", "Selfie wajib untuk presensi ini."
    if payload.get("delivery_version") == 1:
        try:
            captured = datetime.fromisoformat(str(payload["device_timestamp"]).replace("Z", "+00:00"))
            if captured.tzinfo is None:
                raise ValueError()
            age = (datetime.now(timezone.utc) - captured).total_seconds()
            max_age = max(0, int(os.environ.get("MOBILE_ATTENDANCE_OFFLINE_MAX_AGE_SECONDS") or 900))
            if age < -300 or age > max(60, max_age):
                return "CAPTURE_EXPIRED", "Batas waktu pengiriman terlewati. Ajukan koreksi presensi."
            if int(payload.get("site_id") or 0) != int(site.get("id") or 0):
                return "SITE_CHANGED", "Penempatan berubah. Ajukan koreksi presensi."
            if payload.get("business_date") != h._attendance_local_now(site.get("timezone")).strftime("%Y-%m-%d"):
                return "CAPTURE_EXPIRED", "Tanggal kerja berubah. Ajukan koreksi presensi."
        except (ValueError, TypeError, KeyError):
            return "CAPTURE_INVALID", "Waktu capture tidak valid."
    return None
