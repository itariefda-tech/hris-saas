"""Bearer-only Employee projections; canonical owners still create all requests."""
from __future__ import annotations

import json
import re
from datetime import date, timedelta

from flask import make_response, request

from services.mobile_api import MobileIdempotencyConflict, MobileIdempotencyService, request_digest


class MobileCapabilityDisabled(ValueError):
    def __init__(self, message, details):
        super().__init__(message)
        self.details = details


def register_employee_routes(bp, h):
    def identity():
        actor, _, denied = h._mobile_bearer_identity()
        if denied is not None:
            return None, denied
        if actor[0].role != "employee":
            return None, h._mobile_error("FORBIDDEN", "Fitur ini khusus Employee.", 403)
        return actor, None

    def page():
        try:
            cursor = int(request.args.get("cursor") or 0)
            if cursor < 0:
                raise ValueError()
            return cursor
        except ValueError:
            raise ValueError("Cursor tidak valid.")

    def team_approval_runtime():
        actor, denied = identity()
        if denied is not None:
            return None, denied
        user, _employee, tenant = actor
        conn = h._db_connect()
        is_danru = False
        try:
            from services import shift_swap_service
            is_danru = shift_swap_service.is_danru_user(conn, int(tenant), user.id)
        except Exception:
            pass
        if (
            not h._bool_setting(h.current_app.config.get(h.APPROVAL_ROUTING_ENABLED_CONFIG), False)
            or not h._duty_coverage_feature_enabled(int(tenant))
            or (not is_danru and (
                not h._tenant_user_has_permission(user, "approval.routine.decide")
                or not h._tenant_user_has_permission(user, "leave.approve")
            ))
        ):
            conn.close()
            return None, h._mobile_error(
                "TEAM_APPROVALS_DISABLED",
                "Mandat Persetujuan Tim belum aktif untuk akun ini.",
                404,
            )
        from services.approval_routing import AbsenceCoverageRoutingService

        service = AbsenceCoverageRoutingService(
            conn,
            int(tenant),
            feature_enabled=True,
            identity_secret=str(h.current_app.secret_key or ""),
        )
        return (
            service,
            {
                "user_id": int(user.id),
                "tenant_id": int(tenant),
                "role": user.role,
                "permissions": {"approval.routine.decide", "leave.approve"},
            },
        ), None

    def team_approval_failure(error):
        from services.approval_routing import ApprovalRoutingError
        from services.duty_coverage import DutyCoverageError

        if isinstance(error, (ApprovalRoutingError, DutyCoverageError)):
            return h._mobile_error(
                error.code.upper(),
                error.message,
                error.http_status,
                retryable=error.http_status >= 500,
            )
        return h._mobile_error(
            "TEAM_APPROVAL_FAILED",
            "Persetujuan Tim gagal diproses.",
            500,
            retryable=True,
        )

    def shift_swap_runtime():
        actor, denied = identity()
        if denied is not None:
            return None, denied
        user, employee, tenant = actor
        if (
            not h._bool_setting(h.current_app.config.get(h.APPROVAL_ROUTING_ENABLED_CONFIG), False)
            or not h._duty_coverage_feature_enabled(int(tenant))
        ):
            return None, h._mobile_error(
                "SHIFT_SWAP_DISABLED", "Fitur Tukar Tugas belum aktif untuk tenant ini.", 404
            )
        from services.shift_swap import ShiftSwapService

        conn = h._db_connect()
        is_danru = False
        try:
            from services import shift_swap_service
            is_danru = shift_swap_service.is_danru_user(conn, int(tenant), user.id)
        except Exception:
            pass
        permissions = {
            key for key in ("approval.routine.decide",)
            if h._tenant_user_has_permission(user, key) or is_danru
        }
        return (
            ShiftSwapService(conn, int(tenant), feature_enabled=True),
            {
                "user_id": int(user.id),
                "employee_id": int(employee["id"]),
                "tenant_id": int(tenant),
                "role": user.role,
                "permissions": permissions,
            },
        ), None

    def shift_swap_failure(error):
        from services.approval_routing import ApprovalRoutingError
        from services.shift_swap import ShiftSwapError

        if isinstance(error, (ShiftSwapError, ApprovalRoutingError)):
            return h._mobile_error(
                error.code.upper(), error.message, error.http_status,
                retryable=error.http_status >= 500,
            )
        return h._mobile_error(
            "SHIFT_SWAP_FAILED", "Tukar Tugas gagal diproses.", 500, retryable=True
        )

    @bp.get("/employee/shift-swaps/options")
    def mobile_shift_swap_options():
        value, denied = shift_swap_runtime()
        if denied is not None:
            return denied
        service, swap_actor = value
        try:
            return h._mobile_success(service.options(actor=swap_actor))
        except Exception as error:
            return shift_swap_failure(error)
        finally:
            service.conn.close()

    @bp.get("/employee/shift-swaps")
    def mobile_shift_swap_list():
        value, denied = shift_swap_runtime()
        if denied is not None:
            return denied
        service, swap_actor = value
        try:
            items = service.list_for_employee(actor=swap_actor)
            return h._mobile_success({"items": items, "count": len(items)})
        except Exception as error:
            return shift_swap_failure(error)
        finally:
            service.conn.close()

    @bp.post("/employee/shift-swaps")
    def mobile_shift_swap_create():
        value, denied = shift_swap_runtime()
        if denied is not None:
            return denied
        service, swap_actor = value
        try:
            payload = request.get_json(silent=True)
            if not isinstance(payload, dict):
                return h._mobile_error("VALIDATION_FAILED", "Body JSON object diperlukan.", 422)
            result = service.create(payload, actor=swap_actor)
            service.conn.commit()
            return h._mobile_success(result, 201)
        except Exception as error:
            service.conn.rollback()
            return shift_swap_failure(error)
        finally:
            service.conn.close()

    @bp.get("/employee/shift-swaps/<swap_key>")
    def mobile_shift_swap_detail(swap_key):
        value, denied = shift_swap_runtime()
        if denied is not None:
            return denied
        service, swap_actor = value
        try:
            return h._mobile_success(service.detail(swap_key, actor=swap_actor))
        except Exception as error:
            return shift_swap_failure(error)
        finally:
            service.conn.close()

    @bp.post("/employee/shift-swaps/<swap_key>/partner-decision")
    def mobile_shift_swap_partner_decision(swap_key):
        value, denied = shift_swap_runtime()
        if denied is not None:
            return denied
        service, swap_actor = value
        try:
            payload = request.get_json(silent=True)
            if not isinstance(payload, dict) or not isinstance(payload.get("accept"), bool):
                return h._mobile_error("VALIDATION_FAILED", "Keputusan pasangan wajib boolean.", 422)
            result = service.partner_decide(swap_key, accept=payload["accept"], actor=swap_actor)
            service.conn.commit()
            return h._mobile_success(result)
        except Exception as error:
            service.conn.rollback()
            return shift_swap_failure(error)
        finally:
            service.conn.close()

    @bp.post("/employee/shift-swaps/<swap_key>/cancel")
    def mobile_shift_swap_cancel(swap_key):
        value, denied = shift_swap_runtime()
        if denied is not None:
            return denied
        service, swap_actor = value
        try:
            result = service.cancel(swap_key, actor=swap_actor)
            service.conn.commit()
            return h._mobile_success(result)
        except Exception as error:
            service.conn.rollback()
            return shift_swap_failure(error)
        finally:
            service.conn.close()

    @bp.get("/employee/team-shift-swaps")
    def mobile_team_shift_swap_list():
        value, denied = shift_swap_runtime()
        if denied is not None:
            return denied
        service, swap_actor = value
        if "approval.routine.decide" not in swap_actor["permissions"]:
            service.conn.close()
            return h._mobile_error("TEAM_APPROVALS_DISABLED", "Mandat DANRU belum aktif untuk akun ini.", 404)
        try:
            items = service.list_for_approver(actor=swap_actor)
            return h._mobile_success({"items": items, "count": len(items)})
        except Exception as error:
            return shift_swap_failure(error)
        finally:
            service.conn.close()

    @bp.post("/employee/team-shift-swaps/<swap_key>/decision")
    def mobile_team_shift_swap_decision(swap_key):
        value, denied = shift_swap_runtime()
        if denied is not None:
            return denied
        service, swap_actor = value
        try:
            payload = request.get_json(silent=True)
            if not isinstance(payload, dict):
                return h._mobile_error("VALIDATION_FAILED", "Body JSON object diperlukan.", 422)
            result = service.decide(swap_key, payload, actor=swap_actor)
            service.conn.commit()
            return h._mobile_success(result)
        except Exception as error:
            service.conn.rollback()
            return shift_swap_failure(error)
        finally:
            service.conn.close()

    @bp.get("/employee/team-approvals")
    def mobile_team_approval_list():
        value, denied = team_approval_runtime()
        if denied is not None:
            return denied
        service, approval_actor = value
        try:
            tasks = service.list_for_coordinator(actor=approval_actor)
            return h._mobile_success({"items": tasks, "count": len(tasks)})
        except Exception as error:
            return team_approval_failure(error)
        finally:
            service.conn.close()

    @bp.get("/employee/team-approvals/<link_key>")
    def mobile_team_approval_detail(link_key):
        value, denied = team_approval_runtime()
        if denied is not None:
            return denied
        service, approval_actor = value
        try:
            service._authorized(link_key, approval_actor)
            return h._mobile_success(service.detail(link_key))
        except Exception as error:
            return team_approval_failure(error)
        finally:
            service.conn.close()

    @bp.get("/employee/team-approvals/<link_key>/candidates")
    def mobile_team_approval_candidates(link_key):
        value, denied = team_approval_runtime()
        if denied is not None:
            return denied
        service, approval_actor = value
        try:
            return h._mobile_success(
                service.candidates(
                    link_key,
                    actor=approval_actor,
                    query=str(request.args.get("q") or ""),
                )
            )
        except Exception as error:
            return team_approval_failure(error)
        finally:
            service.conn.close()

    @bp.post("/employee/team-approvals/<link_key>/decision")
    def mobile_team_approval_decision(link_key):
        value, denied = team_approval_runtime()
        if denied is not None:
            return denied
        service, approval_actor = value
        try:
            payload = request.get_json(silent=True)
            if not isinstance(payload, dict):
                return h._mobile_error(
                    "VALIDATION_FAILED", "Body JSON object diperlukan.", 422
                )
            result = service.decide(link_key, payload, actor=approval_actor)
            service.conn.commit()
            return h._mobile_success(result)
        except Exception as error:
            service.conn.rollback()
            return team_approval_failure(error)
        finally:
            service.conn.close()

    def item(kind, row):
        keys = ("id", "leave_type", "request_kind", "date_from", "date_to", "reason", "status", "created_at", "updated_at") if kind == "leave" else (
            "id", "work_date", "correction_type", "reason", "status", "created_at", "updated_at")
        result = {key: row[key] for key in keys}
        if kind != "leave":
            projection = h._attendance_regularization_payload(row)
            result.update({key: projection[key] for key in ("regularization_type", "action", "time")})
        return result

    def history(kind):
        actor, denied = identity()
        if denied is not None:
            return denied
        user, employee, tenant = actor
        try:
            cursor = page()
        except ValueError as exc:
            return h._mobile_error("VALIDATION_FAILED", str(exc), 422)
        table = "leave_requests" if kind == "leave" else "attendance_correction_requests"
        conn = h._db_connect()
        try:
            rows = conn.execute(
                f"SELECT r.* FROM {table} r JOIN employees e ON e.id=r.employee_id "
                "WHERE r.employee_id=? AND r.employee_user_id=? AND e.tenant_id=? "
                "AND (?=0 OR r.id<?) ORDER BY r.id DESC LIMIT 31",
                (employee["id"], user.id, tenant, cursor, cursor),
            ).fetchall()
            return h._mobile_success({"items": [item(kind, r) for r in rows[:30]],
                                      "next_cursor": str(rows[29]["id"]) if len(rows) > 30 else None})
        finally:
            conn.close()

    def submit(kind):
        actor, denied = identity()
        if denied is not None:
            return denied
        user, employee, tenant = actor
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict) or not h._mobile_uuid4(payload.get("client_event_id")):
            return h._mobile_error("VALIDATION_FAILED", "JSON dan client_event_id UUIDv4 diperlukan.", 422)
        allowed = {"client_event_id", "permission_type", "date_from", "date_to", "reason", "attachment_base64"} if kind == "leave" else {
            "client_event_id", "regularization_type", "date", "time", "before_time", "reason", "attachment_base64"}
        if set(payload) - allowed or any(not isinstance(value, str) for value in payload.values()):
            return h._mobile_error("VALIDATION_FAILED", "Field pengajuan tidak valid.", 422)
        if len(payload.get("reason", "")) > 2000 or len(payload.get("attachment_base64", "")) > 3_000_000:
            return h._mobile_error("VALIDATION_FAILED", "Alasan/lampiran melebihi batas.", 422)
        conn = h._db_connect()
        try:
            service = MobileIdempotencyService(conn)
            reservation = service.reserve(tenant_id=tenant, user_id=user.id,
                operation_type=f"{kind}.request", client_event_id=payload["client_event_id"], digest=request_digest(payload))
            conn.commit()
            if reservation["is_replay"]:
                if reservation["status"] == "accepted":
                    return h._mobile_success(json.loads(reservation["response_json"]), 201)
                if reservation["status"] == "rejected":
                    response = json.loads(reservation["response_json"])
                    return h._mobile_error(
                        response.get("code") or "VALIDATION_FAILED",
                        response["message"],
                        reservation["response_status"],
                        extra={"data": response.get("data") or {}},
                    )
                # A dead process before domain commit can be retried after its bounded lease.
                changed = conn.execute("UPDATE mobile_idempotency_records SET updated_at=? WHERE id=? AND status='processing' "
                    "AND updated_at < strftime('%Y-%m-%dT%H:%M:%SZ','now','-120 seconds')",
                    (h._mobile_server_time(), reservation["id"])).rowcount
                conn.commit()
                if not changed:
                    return h._mobile_error("OPERATION_PROCESSING", "Pengajuan masih diproses. Coba lagi dengan ID yang sama.", 409, retryable=True)
        except MobileIdempotencyConflict:
            return h._mobile_error("IDEMPOTENCY_CONFLICT", "ID telah digunakan untuk pengajuan berbeda.", 409)
        finally:
            conn.close()

        receipt = {}

        def created(conn, request_id):
            # Domain row and receipt commit together. Failure rolls back both.
            table = "leave_requests" if kind == "leave" else "attendance_correction_requests"
            row = conn.execute(f"SELECT * FROM {table} WHERE id=?", (request_id,)).fetchone()
            receipt.update(item(kind, row))
            receipt["client_event_id"] = payload["client_event_id"]
            MobileIdempotencyService(conn).complete(reservation["id"], tenant_id=tenant, user_id=user.id,
                status="accepted", response_status=201, response=receipt)

        try:
            if kind == "leave":
                result = make_response(h._submit_employee_leave(payload, user, on_created=created))
                if result.status_code >= 400:
                    error_payload = result.get_json() or {}
                    error_details = error_payload.get("data") or {}
                    if result.status_code == 403 and error_details.get("code") == "CAPABILITY_DISABLED":
                        raise MobileCapabilityDisabled(
                            error_payload.get("message") or "Fasilitas pengajuan izin dinonaktifkan.",
                            error_details,
                        )
                    raise ValueError(error_payload.get("message") or "Pengajuan tidak valid.")
            else:
                values = h._attendance_regularization_payload_from_request(payload, user, submit=True)
                assignment, site, client, owner, _ = h._active_assignment_context(user, values["work_date"])
                if not assignment or not site or not owner or int(owner["id"]) != int(employee["id"]) or int(h._row_get(assignment, "tenant_id") or 0) != tenant:
                    raise ValueError("Koreksi membutuhkan Assignment Employee pada tanggal tersebut.")
                values["employee_id"] = employee["id"]
                values["correction_key"] = f"mobile:{tenant}:{user.id}:{payload['client_event_id']}"
                h._create_attendance_correction_request(values, user, submit=True, on_created=created)
            return h._mobile_success(receipt, 201)
        except MobileCapabilityDisabled as exc:
            response_payload = {"code": "CAPABILITY_DISABLED", "message": str(exc), "data": exc.details}
            conn = h._db_connect()
            try:
                MobileIdempotencyService(conn).complete(
                    reservation["id"], tenant_id=tenant, user_id=user.id,
                    status="rejected", response_status=403, response=response_payload,
                )
                conn.commit()
            finally:
                conn.close()
            return h._mobile_error(
                "CAPABILITY_DISABLED", str(exc), 403, extra={"data": exc.details},
            )
        except (ValueError, h.DuplicateSubmissionError) as exc:
            conn = h._db_connect()
            try:
                row = MobileIdempotencyService(conn).status(tenant_id=tenant, user_id=user.id, client_event_id=payload["client_event_id"])
                if row and row["status"] == "accepted":
                    return h._mobile_success(row["response"], 201)
                MobileIdempotencyService(conn).complete(reservation["id"], tenant_id=tenant, user_id=user.id,
                    status="rejected", response_status=422, response={"message": str(exc)})
                conn.commit()
            finally:
                conn.close()
            return h._mobile_error("VALIDATION_FAILED", str(exc), 422)

    bp.add_url_rule("/leave/requests", "mobile_leave_history", lambda: history("leave"), methods=["GET"])
    bp.add_url_rule("/leave/requests", "mobile_leave_submit", lambda: submit("leave"), methods=["POST"])
    bp.add_url_rule("/regularizations", "mobile_regularization_history", lambda: history("regularization"), methods=["GET"])
    bp.add_url_rule("/regularizations", "mobile_regularization_submit", lambda: submit("regularization"), methods=["POST"])

    def submit_bulk_regularization():
        actor, denied = identity()
        if denied is not None:
            return denied
        user, employee, tenant = actor
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict) or not h._mobile_uuid4(payload.get("client_event_id")):
            return h._mobile_error("VALIDATION_FAILED", "JSON dan client_event_id UUIDv4 diperlukan.", 422)

        client_event_id = payload["client_event_id"]
        date_from_str = str(payload.get("date_from") or "").strip()
        date_to_str = str(payload.get("date_to") or "").strip()
        reason = str(payload.get("reason") or "").strip()
        rows = payload.get("rows")

        # 1. Capability check
        shadow = h._employee_capability_shadow_for_user(
            user,
            tenant_id=tenant,
            client_id=int(h._row_get(employee, "client_id") or 0) or None,
            site_id=int(h._row_get(employee, "site_id") or 0) or None,
            employee_id=int(employee["id"] or 0) or None,
            date_key=date_from_str or h._today_key(),
        )
        cap = (shadow.get("capabilities") or {}).get("attendance.bulk_regularization") or {}
        if not cap.get("enabled"):
            return h._mobile_error(
                "CAPABILITY_DISABLED",
                "Fasilitas pengajuan koreksi kehadiran bulk belum diaktifkan untuk akun Anda.",
                403,
                extra={"data": {"code": "CAPABILITY_DISABLED", "capability": "attendance.bulk_regularization"}},
            )

        # 2. Date and payload validations
        try:
            start_date = date.fromisoformat(date_from_str)
            end_date = date.fromisoformat(date_to_str)
        except ValueError:
            return h._mobile_error("VALIDATION_FAILED", "Format tanggal tidak valid. Gunakan YYYY-MM-DD.", 422)

        if start_date > end_date:
            return h._mobile_error("VALIDATION_FAILED", "Tanggal mulai tidak boleh lebih besar dari tanggal selesai.", 422)

        diff_days = (end_date - start_date).days + 1
        if diff_days > 31:
            return h._mobile_error("VALIDATION_FAILED", "Maksimal pengajuan adalah 31 hari (1 periode gaji).", 422)

        if not reason:
            return h._mobile_error("VALIDATION_FAILED", "Catatan alasan pengajuan wajib diisi.", 422)

        if not isinstance(rows, list) or len(rows) != diff_days:
            return h._mobile_error("VALIDATION_FAILED", f"Rincian kehadiran harus memiliki {diff_days} hari.", 422)

        # 3. Idempotency reservation
        conn = h._db_connect()
        try:
            service = MobileIdempotencyService(conn)
            reservation = service.reserve(
                tenant_id=tenant,
                user_id=user.id,
                operation_type="regularization.bulk_request",
                client_event_id=client_event_id,
                digest=request_digest(payload),
            )
            conn.commit()
            if reservation["is_replay"]:
                if reservation["status"] == "accepted":
                    return h._mobile_success(json.loads(reservation["response_json"]), 201)
                if reservation["status"] == "rejected":
                    response = json.loads(reservation["response_json"])
                    return h._mobile_error(
                        response.get("code") or "VALIDATION_FAILED",
                        response.get("message") or "Pengajuan ditolak.",
                        reservation["response_status"],
                        extra={"data": response.get("data") or {}},
                    )
                changed = conn.execute(
                    "UPDATE mobile_idempotency_records SET updated_at=? WHERE id=? AND status='processing' "
                    "AND updated_at < strftime('%Y-%m-%dT%H:%M:%SZ','now','-120 seconds')",
                    (h._mobile_server_time(), reservation["id"]),
                ).rowcount
                conn.commit()
                if not changed:
                    return h._mobile_error("OPERATION_PROCESSING", "Pengajuan masih diproses.", 409, retryable=True)
        except MobileIdempotencyConflict:
            return h._mobile_error("IDEMPOTENCY_CONFLICT", "ID telah digunakan untuk pengajuan berbeda.", 409)
        finally:
            conn.close()

        # 4. Process each row
        created_ids = []
        conn = h._db_connect()
        try:
            for item in rows:
                if not isinstance(item, dict):
                    raise ValueError("Item rincian kehadiran harus berupa objek.")
                row_date_str = str(item.get("date") or "").strip()
                checkin_str = str(item.get("checkin") or "").strip()
                checkout_str = str(item.get("checkout") or "").strip()

                checkin_min = h._parse_hhmm(checkin_str)
                checkout_min = h._parse_hhmm(checkout_str)
                if checkin_min is None or checkout_min is None:
                    raise ValueError(f"Jam masuk atau pulang tidak valid pada tanggal {row_date_str}.")

                after = {
                    "checkin": h._format_minutes(checkin_min),
                    "checkout": h._format_minutes(checkout_min),
                    "action": "checkin",
                    "time": h._format_minutes(checkin_min),
                }
                correction_key = f"mobile:bulk:{tenant}:{user.id}:{client_event_id}:{row_date_str}"
                command = {
                    "employee_id": employee["id"],
                    "employee_user_id": user.id,
                    "employee_email": user.email,
                    "work_date": row_date_str,
                    "correction_key": correction_key,
                    "correction_type": "missing_punch",
                    "after": after,
                    "reason": reason,
                }
                created_req = h._create_attendance_correction_request(command, user, submit=True, conn=conn)
                created_ids.append(created_req.get("id"))

            receipt = {
                "client_event_id": client_event_id,
                "date_from": date_from_str,
                "date_to": date_to_str,
                "days_count": len(created_ids),
                "request_ids": created_ids,
                "status": "pending",
                "reason": reason,
            }
            MobileIdempotencyService(conn).complete(
                reservation["id"],
                tenant_id=tenant,
                user_id=user.id,
                status="accepted",
                response_status=201,
                response=receipt,
            )
            conn.commit()
            return h._mobile_success(receipt, 201)
        except Exception as exc:
            conn.rollback()
            try:
                MobileIdempotencyService(conn).complete(
                    reservation["id"],
                    tenant_id=tenant,
                    user_id=user.id,
                    status="rejected",
                    response_status=422,
                    response={"message": str(exc)},
                )
                conn.commit()
            except Exception:
                pass
            return h._mobile_error("VALIDATION_FAILED", str(exc), 422)
        finally:
            conn.close()

    bp.add_url_rule("/regularizations/bulk", "mobile_regularization_bulk_submit", submit_bulk_regularization, methods=["POST"])

    def clean_text(raw_text, default_val=""):
        if not raw_text:
            return default_val
        cleaned = re.sub(r"<[^>]*>", "", str(raw_text)).strip()
        return cleaned or default_val

    @bp.get("/notifications")
    def mobile_notifications():
        actor, denied = identity()
        if denied is not None:
            return denied
        user, _, tenant = actor
        try:
            cursor = page()
        except ValueError as exc:
            return h._mobile_error("VALIDATION_FAILED", str(exc), 422)
        conn = h._db_connect()
        try:
            h._ensure_notifications_table(conn)
            rows = conn.execute("SELECT n.id, n.title, n.message, COALESCE(n.notification_type, 'info') AS notification_type, "
                "n.is_read, n.created_at FROM notifications n JOIN users u ON u.id=n.user_id "
                "WHERE n.user_id=? AND u.tenant_id=? AND (?=0 OR n.id<?) ORDER BY n.id DESC LIMIT 31",
                (user.id, tenant, cursor, cursor)).fetchall()
            items = []
            for r in rows[:30]:
                title = clean_text(r["title"], "Pemberitahuan HRIS")
                msg = clean_text(r["message"], "Ada pembaruan untuk akun Anda. Periksa status pengajuan.")
                ntype = clean_text(r["notification_type"], "info").lower()
                items.append({
                    "id": r["id"],
                    "title": title,
                    "message": msg,
                    "type": ntype,
                    "is_read": bool(r["is_read"]),
                    "created_at": r["created_at"],
                })
            return h._mobile_success({"items": items, "next_cursor": str(rows[29]["id"]) if len(rows) > 30 else None})
        finally:
            conn.close()

    @bp.post("/notifications/<int:notification_id>/ack")
    def mobile_notification_ack(notification_id):
        actor, denied = identity()
        if denied is not None:
            return denied
        user, _, tenant = actor
        conn = h._db_connect()
        try:
            changed = conn.execute("UPDATE notifications SET is_read=1,read_at=COALESCE(read_at,?) "
                "WHERE id=? AND user_id=? AND EXISTS(SELECT 1 FROM users WHERE id=? AND tenant_id=?)",
                (h._now_ts(), notification_id, user.id, user.id, tenant)).rowcount
            conn.commit()
            if not changed:
                return h._mobile_error("NOT_FOUND", "Notifikasi tidak ditemukan.", 404)
            return h._mobile_success({"id": notification_id, "is_read": True})
        finally:
            conn.close()

    @bp.post("/notifications/ack-all")
    def mobile_notifications_ack_all():
        actor, denied = identity()
        if denied is not None:
            return denied
        user, _, tenant = actor
        conn = h._db_connect()
        try:
            conn.execute("UPDATE notifications SET is_read=1,read_at=COALESCE(read_at,?) "
                "WHERE user_id=? AND is_read=0 AND EXISTS(SELECT 1 FROM users WHERE id=? AND tenant_id=?)",
                (h._now_ts(), user.id, user.id, tenant))
            conn.commit()
            return h._mobile_success({"updated": True})
        finally:
            conn.close()

    @bp.get("/announcements")
    def mobile_announcements():
        actor, denied = identity()
        if denied is not None:
            return denied
        user, _, _ = actor
        try:
            raw_announcements = h._list_announcements_for_user(user)
            items = []
            for a in raw_announcements:
                title = clean_text(a.get("title"), "Pengumuman")
                msg = clean_text(a.get("message"), "")
                items.append({
                    "id": a["id"],
                    "title": title,
                    "message": msg,
                    "target_type": str(a.get("target_type") or "global").lower(),
                    "is_mandatory": bool(a.get("is_mandatory")),
                    "is_read": bool(a.get("read_at")),
                    "created_at": a.get("created_at") or "",
                    "read_at": a.get("read_at"),
                })
            return h._mobile_success({"items": items})
        except Exception as exc:
            return h._mobile_error("SERVER_ERROR", str(exc), 500)

    @bp.post("/announcements/<int:announcement_id>/ack")
    def mobile_announcement_ack(announcement_id):
        actor, denied = identity()
        if denied is not None:
            return denied
        user, _, _ = actor
        try:
            h._mark_announcement_read(user, announcement_id)
            return h._mobile_success({"id": announcement_id, "is_read": True})
        except Exception as exc:
            return h._mobile_error("SERVER_ERROR", str(exc), 500)

    @bp.get("/schedule")
    def mobile_schedule():
        actor, denied = identity()
        if denied is not None:
            return denied
        user, _, _ = actor
        try:
            today_date = date.fromisoformat(h._attendance_business_date_for_user(user))
            start_param = request.args.get("from")
            end_param = request.args.get("to")
            if not start_param and not end_param:
                start = today_date - timedelta(days=3)
                end = today_date + timedelta(days=6)
            else:
                start = date.fromisoformat(start_param or today_date.isoformat())
                end = date.fromisoformat(end_param or start.isoformat())
            if not 0 <= (end - start).days <= 30:
                raise ValueError()
        except (ValueError, TypeError):
            return h._mobile_error("VALIDATION_FAILED", "Rentang jadwal maksimal 31 hari.", 422)
        items = []
        for offset in range((end - start).days + 1):
            day = (start + timedelta(days=offset)).isoformat()
            plan = h._resolve_employee_work_plan(user.id, day)
            items.append({
                "date": day,
                "shift_name": plan.get("shift_name"),
                "start_time": plan.get("start_time") or plan.get("shift_start_time"),
                "end_time": plan.get("end_time") or plan.get("shift_end_time"),
                "site_name": plan.get("site_name"),
                "ready": bool(plan.get("ready")),
                "off_day": bool(plan.get("is_off_day")),
                "work_mode": plan.get("work_mode"),
            })
        return h._mobile_success({"items": items})

    @bp.get("/attendance/summary")
    def mobile_attendance_summary():
        actor, denied = identity()
        if denied is not None:
            return denied
        user, _, _ = actor
        month_param = (request.args.get("month") or "").strip() or None
        data = dict(h._attendance_pay_cycle_summary_for_user(user, month_param))

        period_start = data.get("period_start")
        period_end = data.get("period_end")
        days = []
        if period_start and period_end:
            try:
                start_dt = date.fromisoformat(period_start)
                end_dt = date.fromisoformat(period_end)
                if start_dt > end_dt:
                    start_dt, end_dt = end_dt, start_dt
                today = date.today()

                conn = h._db_connect()
                try:
                    cur = conn.execute(
                        "SELECT date, time, action FROM attendance "
                        "WHERE lower(employee_email) = ? AND date >= ? AND date <= ? "
                        "ORDER BY date ASC, time ASC",
                        (user.email.lower(), start_dt.isoformat(), end_dt.isoformat()),
                    )
                    punches_by_date = {}
                    for row in cur.fetchall():
                        d_str = row["date"]
                        if d_str not in punches_by_date:
                            punches_by_date[d_str] = []
                        punches_by_date[d_str].append(row)

                    leaves_by_date = {}
                    if h._table_exists(conn, "leave_requests"):
                        leave_cur = conn.execute(
                            "SELECT permission_type, date_from, date_to FROM leave_requests "
                            "WHERE user_id = ? AND status = 'APPROVED' AND date_from <= ? AND date_to >= ?",
                            (user.id, end_dt.isoformat(), start_dt.isoformat()),
                        )
                        for lrow in leave_cur.fetchall():
                            l_start = date.fromisoformat(lrow["date_from"])
                            l_end = date.fromisoformat(lrow["date_to"])
                            cur_l = max(l_start, start_dt)
                            while cur_l <= min(l_end, end_dt):
                                leaves_by_date[cur_l.isoformat()] = lrow["permission_type"]
                                cur_l += timedelta(days=1)
                finally:
                    conn.close()

                cur_dt = start_dt
                while cur_dt <= end_dt:
                    d_iso = cur_dt.isoformat()
                    day_punches = punches_by_date.get(d_iso, [])
                    cin_row = next((p for p in day_punches if h._normalize_attendance_action(p.get("action")) == "checkin"), None)
                    cout_row = next((p for p in day_punches if h._normalize_attendance_action(p.get("action")) == "checkout"), None)
                    cin_time = str(cin_row["time"])[:5] if cin_row and cin_row.get("time") else None
                    cout_time = str(cout_row["time"])[:5] if cout_row and cout_row.get("time") else None

                    leave_type = leaves_by_date.get(d_iso)
                    is_weekend = cur_dt.weekday() in (5, 6)

                    if cin_time:
                        cin_min = h._parse_hhmm(cin_time) or 0
                        if cin_min > 8 * 60:
                            status = "telat"
                            status_label = "Telat"
                        else:
                            status = "hadir"
                            status_label = "Hadir"
                    elif leave_type:
                        norm_leave = h._normalize_leave_type_key(leave_type)
                        if norm_leave in ("sick", "sakit"):
                            status = "sakit"
                            status_label = "Sakit"
                        elif norm_leave in ("annual", "cuti"):
                            status = "cuti"
                            status_label = "Cuti"
                        elif norm_leave == "special":
                            status = "izin_khusus"
                            status_label = "Izin Khusus"
                        else:
                            status = "izin"
                            status_label = "Izin"
                    elif is_weekend:
                        status = "libur"
                        status_label = "Libur"
                    elif cur_dt <= today:
                        status = "tidak_hadir"
                        status_label = "Tidak Hadir"
                    else:
                        status = "upcoming"
                        status_label = "—"

                    days.append({
                        "date": d_iso,
                        "status": status,
                        "status_label": status_label,
                        "checkin": cin_time,
                        "checkout": cout_time,
                    })
                    cur_dt += timedelta(days=1)
            except Exception:
                pass
        data["days"] = days
        return h._mobile_success(data)

    @bp.get("/attendance/daily")
    def mobile_attendance_daily():
        actor, denied = identity()
        if denied is not None:
            return denied
        user, employee, _ = actor
        date_param = (request.args.get("date") or "").strip()
        current_date_str = h._attendance_business_date_for_user(user)
        if not date_param:
            date_param = current_date_str
        try:
            target_date = date.fromisoformat(date_param)
            current_date = date.fromisoformat(current_date_str)
        except (ValueError, TypeError):
            return h._mobile_error("VALIDATION_FAILED", "Format tanggal harus YYYY-MM-DD.", 422)

        emp_id = int(h._row_get(employee, "id") or 0) or None
        rows = h._list_attendance_today(user.email, date_param, limit=20, employee_id=emp_id)
        checkin = next((r for r in rows if h._normalize_attendance_action(r.get("action")) == "checkin"), None)
        checkout = next((r for r in rows if h._normalize_attendance_action(r.get("action")) == "checkout"), None)

        plan = h._resolve_employee_work_plan(user.id, date_param)

        leave_record = None
        conn = h._db_connect()
        try:
            leave_row = conn.execute(
                "SELECT permission_type, reason, status FROM leave_requests "
                "WHERE user_id=? AND ? BETWEEN date_from AND date_to AND status='APPROVED' LIMIT 1",
                (user.id, date_param)
            ).fetchone()
            if leave_row:
                leave_record = {
                    "type": leave_row["permission_type"],
                    "reason": leave_row["reason"],
                    "status": leave_row["status"]
                }
        except Exception:
            pass
        finally:
            conn.close()

        if checkin and checkout:
            status = "COMPLETED"
        elif checkin:
            status = "ON_DUTY" if target_date == current_date else "INCOMPLETE"
        elif leave_record:
            status = "LEAVE"
        elif plan.get("is_off_day"):
            status = "OFF_DAY"
        elif target_date > current_date:
            status = "UPCOMING"
        elif target_date == current_date:
            status = "NOT_YET"
        else:
            status = "ABSENT"

        return h._mobile_success({
            "date": date_param,
            "status": status,
            "checkin_time": (checkin or {}).get("time"),
            "checkout_time": (checkout or {}).get("time"),
            "shift_name": plan.get("shift_name"),
            "shift_start": plan.get("start_time") or plan.get("shift_start_time"),
            "shift_end": plan.get("end_time") or plan.get("shift_end_time"),
            "site_name": plan.get("site_name"),
            "is_off_day": bool(plan.get("is_off_day")),
            "leave": leave_record,
            "method": (checkin or {}).get("method") or "GPS"
        })

    @bp.post("/documents/upload")
    @bp.post("/me/documents/upload")
    def mobile_document_upload():
        actor, denied = identity()
        if denied is not None:
            return denied
        user, employee, tenant = actor

        uploaded_file = request.files.get("file")
        if not uploaded_file or not getattr(uploaded_file, "filename", ""):
            return h._mobile_error("VALIDATION_FAILED", "File dokumen wajib diunggah.", 422)

        doc_type = (request.form.get("document_type") or "other").strip().lower()
        doc_name = (request.form.get("document_name") or "").strip() or None
        doc_number = (request.form.get("document_number") or "").strip() or None
        issued_date = (request.form.get("issued_date") or "").strip() or None
        expiry_date = (request.form.get("expiry_date") or "").strip() or None
        notes = (request.form.get("notes") or "").strip() or None

        storage_key = ""
        conn = h._db_connect()
        try:
            h._ensure_employee_core7_phase10_schema(conn)
            file_payload = h._employee_document_file_payload(uploaded_file)
            storage_key = file_payload["storage_key"]
            h._save_employee_document_file(uploaded_file, storage_key)

            # Check if there is an existing active document of the same type to archive / supersede
            existing_rows = conn.execute(
                "SELECT id, document_name FROM employee_documents WHERE employee_id=? AND document_type=? AND deleted_at IS NULL",
                (employee["id"], doc_type)
            ).fetchall()
            for ex in existing_rows:
                conn.execute(
                    """
                    UPDATE employee_documents
                    SET deleted_at = CURRENT_TIMESTAMP,
                        deleted_by = ?,
                        delete_reason = 'Digantikan oleh upload baru dari Android App',
                        updated_at = CURRENT_TIMESTAMP,
                        updated_by_user_id = ?
                    WHERE id = ?
                    """,
                    (user.id, user.id, ex["id"])
                )

            # Fetch document type label if exists
            type_row = conn.execute(
                "SELECT id, label FROM employee_document_types WHERE code=? AND is_active=1",
                (doc_type,)
            ).fetchone()
            type_id = type_row["id"] if type_row else None
            type_label = type_row["label"] if type_row else doc_type.upper()

            final_name = doc_name or f"{type_label}"

            # Insert new document with pending verification
            cur = conn.execute(
                """
                INSERT INTO employee_documents (
                    employee_id, document_type_id, document_type, document_name, document_number,
                    storage_key, original_filename, mime_type, file_size, file_sha256,
                    issued_date, expiry_date, verification_status, uploaded_by, uploaded_at,
                    is_confidential, notes, antivirus_status, migration_source,
                    created_at, created_by_user_id, updated_at, updated_by_user_id
                ) VALUES (
                    ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?,
                    ?, ?, 'pending', ?, CURRENT_TIMESTAMP,
                    0, ?, 'pending', 'mobile_app',
                    CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?
                )
                """,
                (
                    employee["id"], type_id, doc_type, final_name, doc_number,
                    storage_key, file_payload["original_filename"], file_payload["mime_type"],
                    file_payload["file_size"], file_payload["file_sha256"],
                    issued_date, expiry_date, user.id,
                    notes or "[Upload dari Android App]",
                    user.id, user.id
                )
            )
            doc_id = cur.lastrowid
            conn.commit()

            # Audit event
            h._log_audit_event(
                entity_type="employee_document",
                entity_id=doc_id,
                action="EMPLOYEE_DOCUMENT_UPLOAD_MOBILE",
                actor=user,
                summary=f"Dokumen {final_name} ({doc_type}) berhasil diunggah via Mobile Android.",
                details={
                    "employee_id": employee["id"],
                    "document_id": doc_id,
                    "document_type": doc_type,
                    "document_name": final_name,
                    "source": "mobile_app",
                }
            )

            return h._mobile_success({
                "id": doc_id,
                "document_type": doc_type,
                "document_type_label": type_label,
                "document_name": final_name,
                "document_number": doc_number,
                "verification_status": "pending",
                "original_filename": file_payload["original_filename"],
                "file_size": file_payload["file_size"],
                "message": f"Dokumen {final_name} berhasil diunggah dan masuk antrean verifikasi admin.",
            }, 201)
        except Exception as exc:
            conn.rollback()
            if storage_key:
                try:
                    import os
                    os.remove(h._employee_document_storage_path(storage_key))
                except OSError:
                    pass
            return h._mobile_error("UPLOAD_FAILED", str(exc), 400)
        finally:
            conn.close()

    @bp.get("/documents")
    @bp.get("/me/documents")
    def mobile_documents_list():
        actor, denied = identity()
        if denied is not None:
            return denied
        user, employee, tenant = actor
        conn = h._db_connect()
        try:
            h._ensure_employee_core7_phase10_schema(conn)
            rows = conn.execute(
                """
                SELECT d.id, d.document_type, d.document_name, d.document_number,
                       d.original_filename, d.file_size, d.issued_date, d.expiry_date,
                       d.verification_status, d.notes, d.uploaded_at, d.migration_source,
                       COALESCE(t.label, d.document_type) AS document_type_label
                FROM employee_documents d
                LEFT JOIN employee_document_types t ON t.id = d.document_type_id
                WHERE d.employee_id = ? AND d.deleted_at IS NULL
                ORDER BY d.id DESC
                """,
                (employee["id"],)
            ).fetchall()
            items = []
            for r in rows:
                items.append({
                    "id": r["id"],
                    "document_type": r["document_type"],
                    "document_type_label": r["document_type_label"] or r["document_type"].upper(),
                    "document_name": r["document_name"],
                    "document_number": r["document_number"] or "",
                    "original_filename": r["original_filename"] or "",
                    "file_size": r["file_size"] or 0,
                    "issued_date": r["issued_date"] or "",
                    "expiry_date": r["expiry_date"] or "",
                    "verification_status": r["verification_status"] or "pending",
                    "notes": r["notes"] or "",
                    "uploaded_at": r["uploaded_at"] or "",
                    "is_from_mobile": r["migration_source"] == "mobile_app",
                })
            return h._mobile_success({"items": items})
        finally:
            conn.close()

