"""Native Android Overtime Auto-First endpoints for /api/v1/mobile/overtime/*."""
from __future__ import annotations

from flask import request

_OVERTIME_CREATE_ERROR_MESSAGES = {
    "overtime_duty_date_required": "Tanggal duty wajib dipilih.",
    "overtime_duty_date_past": "Tanggal duty tidak boleh sudah lewat.",
    "overtime_duty_mode_invalid": "Pilih Penambahan personel atau Penggantian.",
    "overtime_instruction_confirmation_required": "Centang konfirmasi bahwa tugas/lembur dilakukan atas perintah atasan / PIC Client.",
    "overtime_instructed_by_name_required": "Nama pemberi perintah / instruksi wajib diisi.",
    "overtime_instructed_by_role_required": "Jabatan / peran pemberi perintah wajib diisi.",
    "overtime_instruction_channel_invalid": "Pilih kanal instruksi yang valid (Verbal, WhatsApp, Email, Memo, atau Lainnya).",
    "overtime_reason_required": "Alasan pengajuan overtime wajib diisi.",
    "overtime_reason_too_long": "Alasan overtime terlalu panjang (maksimal 1000 karakter).",
    "overtime_duty_assignment_unavailable": "Assignment aktif Site belum tersedia pada tanggal tersebut.",
    "overtime_duty_assignment_ambiguous": "Assignment pada tanggal tersebut tidak tunggal; minta Admin merapikan data Assignment.",
    "overtime_duty_employee_already_scheduled": "Tanggal tersebut sudah memiliki roster kerja. Lembur duty hanya tersedia pada hari Off atau tanpa roster.",
    "overtime_duty_roster_protected": "Roster tanggal tersebut sudah Final, terpublikasi, atau digunakan Attendance.",
    "overtime_duty_attendance_exists": "Attendance tanggal tersebut sudah dimulai; roster duty tidak dapat dibuat retroaktif.",
    "overtime_duty_authorization_already_exists": "Sudah ada pengajuan duty aktif pada tanggal tersebut.",
    "overtime_policy_missing": "Policy Overtime aktif belum tersedia untuk Site ini.",
    "overtime_post_duty_disabled": "Policy Overtime Site ini belum mengizinkan pengajuan 1 hari duty setelah bertugas.",
    "overtime_post_checkout_disabled": "Policy Overtime Site ini belum mengizinkan pengajuan lembur setelah check-out.",
    "overtime_post_checkout_window_expired": "Batas hari pengajuan susulan telah terlewati.",
    "overtime_post_checkout_date_required": "Tanggal kerja lembur aktual wajib dipilih.",
    "overtime_authorization_schedule_unavailable": "Jadwal Employee Roster aktif tidak ditemukan untuk tanggal tersebut.",
    "overtime_authorization_today_only": "Pengajuan lembur dibuat saat Employee bertugas pada hari yang sama.",
    "overtime_authorization_checkin_required": "Bukti check-in pada tanggal tersebut wajib tercatat terlebih dahulu.",
    "overtime_authorization_already_checked_out": "Pengajuan overtime pre-checkout tidak dapat dibuat setelah check-out.",
    "overtime_authorization_exceeds_policy_maximum": "Durasi melebihi batas harian policy Overtime pada Site ini.",
    "overtime_authorization_already_exists": "Sudah ada pengajuan atau persetujuan lembur aktif untuk jadwal ini.",
    "overtime_post_checkout_checkout_required": "Bukti check-out pada tanggal tersebut belum tercatat.",
    "overtime_post_duty_not_eligible_day": "Tanggal ini memiliki jadwal shift kerja normal (gunakan lembur jam, bukan 1 hari duty).",
    "overtime_post_duty_below_minimum": "Durasi hadir terlalu singkat di bawah batas minimum policy Overtime.",
    "overtime_post_checkout_below_minimum": "Durasi kelebihan kerja di bawah batas minimum policy Overtime.",
    "open_attendance_correction": "Masih ada pengajuan koreksi absensi terbuka untuk tanggal ini. Selesaikan terlebih dahulu.",
    "timesheet_locked": "Timesheet periode ini sudah disubmit/disetujui atau dikunci sehingga overtime tidak dapat diajukan.",
    "overtime_request_exists": "Sudah ada klaim Overtime untuk tanggal tersebut.",
}


def register_overtime_routes(bp, h):
    """Register mobile employee overtime endpoints mirroring DSBEV1 contracts."""

    def _authorized_employee():
        actor, _, denied = h._mobile_bearer_identity()
        if denied is not None:
            return None, denied
        user, _employee, _tenant_id = actor
        if user.role not in h.EMPLOYEE_ROLES:
            return None, h._mobile_error("FORBIDDEN", "Overtime khusus untuk akun employee.", 403)
        return user, None

    @bp.get("/overtime/authorizations")
    def mobile_overtime_authorizations_list():
        user, denied = _authorized_employee()
        if denied is not None:
            return denied
        try:
            limit = max(1, min(int(request.args.get("limit") or 100), 200))
            items = h._list_overtime_authorizations(
                user,
                status=request.args.get("status"),
                limit=limit,
                approval_timing=request.args.get("approval_timing"),
            )
        except ValueError as exc:
            return h._mobile_error("VALIDATION_FAILED", str(exc), 400)
        return h._mobile_success({"items": items, "total": len(items)})

    @bp.get("/overtime/authorizations/post-checkout-candidates")
    def mobile_overtime_post_checkout_candidates():
        user, denied = _authorized_employee()
        if denied is not None:
            return denied
        try:
            limit = max(1, min(int(request.args.get("limit") or 10), 31))
            items = h._list_overtime_post_checkout_candidates(user, limit=limit)
            policy_meta = h._overtime_post_checkout_policy_meta(user, candidates=items)
        except ValueError as exc:
            return h._mobile_error("VALIDATION_FAILED", str(exc), 400)
        return h._mobile_success({"items": items, "total": len(items), "policy": policy_meta})

    @bp.get("/overtime/authorizations/post-duty-candidates")
    def mobile_overtime_post_duty_candidates():
        user, denied = _authorized_employee()
        if denied is not None:
            return denied
        try:
            limit = max(1, min(int(request.args.get("limit") or 10), 31))
            items = h._list_overtime_post_duty_candidates(user, limit=limit)
            policy_meta = h._overtime_post_duty_policy_meta(user, candidates=items)
        except ValueError as exc:
            return h._mobile_error("VALIDATION_FAILED", str(exc), 400)
        return h._mobile_success({"items": items, "total": len(items), "policy": policy_meta})

    @bp.post("/overtime/authorizations")
    def mobile_overtime_authorizations_create():
        user, denied = _authorized_employee()
        if denied is not None:
            return denied
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return h._mobile_error("VALIDATION_FAILED", "Body JSON object diperlukan.", 422)

        auth_type = str(data.get("authorization_type") or "hours").strip().lower()
        timing = str(data.get("approval_timing") or "pre_checkout").strip().lower()
        idempotency_key = (
            request.headers.get("Idempotency-Key")
            or data.get("idempotency_key")
            or data.get("client_event_id")
        )

        if auth_type not in {"hours", "duty"}:
            return h._mobile_error("INVALID_AUTHORIZATION_TYPE", "Jenis otorisasi lembur tidak valid.", 400)
        if timing not in {"pre_checkout", "post_checkout"}:
            return h._mobile_error("INVALID_APPROVAL_TIMING", "Waktu persetujuan lembur tidak valid.", 400)

        try:
            if auth_type == "duty" and timing == "post_checkout":
                payload = h._create_overtime_post_duty_authorization(
                    work_date=data.get("work_date"),
                    duty_mode=data.get("duty_mode"),
                    reason=data.get("reason"),
                    employee_instruction_confirmed=data.get("employee_instruction_confirmed"),
                    instructed_by_name=data.get("instructed_by_name"),
                    instructed_by_role=data.get("instructed_by_role"),
                    instruction_channel=data.get("instruction_channel"),
                    incident_reference=data.get("incident_reference"),
                    actor=user,
                    idempotency_key=idempotency_key,
                )
            elif auth_type == "duty":
                payload = h._create_overtime_duty_authorization(
                    work_date=data.get("work_date"),
                    duty_mode=data.get("duty_mode"),
                    reason=data.get("reason"),
                    actor=user,
                    idempotency_key=idempotency_key,
                )
            elif timing == "post_checkout":
                payload = h._create_overtime_post_checkout_authorization(
                    work_date=data.get("work_date"),
                    reason=data.get("reason"),
                    employee_instruction_confirmed=data.get("employee_instruction_confirmed"),
                    instructed_by_name=data.get("instructed_by_name"),
                    instructed_by_role=data.get("instructed_by_role"),
                    instruction_channel=data.get("instruction_channel"),
                    actor=user,
                    idempotency_key=idempotency_key,
                )
            else:
                try:
                    requested_minutes = int(data.get("requested_minutes") or 0)
                except (TypeError, ValueError):
                    return h._mobile_error("INVALID_OVERTIME_MINUTES", "Durasi lembur tidak valid.", 400)
                payload = h._create_overtime_authorization(
                    work_date=data.get("work_date"),
                    requested_minutes=requested_minutes,
                    reason=data.get("reason"),
                    actor=user,
                    idempotency_key=idempotency_key,
                )
        except PermissionError:
            return h._mobile_error("FORBIDDEN", "Akses otorisasi overtime ditolak.", 403)
        except ValueError as exc:
            reason_code = str(exc)
            message = _OVERTIME_CREATE_ERROR_MESSAGES.get(reason_code, "Pengajuan overtime tidak dapat dibuat.")
            return h._mobile_error(reason_code.upper(), message, 409)

        status_code = 200 if payload.get("idempotent") else 201
        return h._mobile_success(payload, status_code)

    @bp.post("/overtime/authorizations/<int:authorization_id>/<action>")
    def mobile_overtime_authorization_transition(authorization_id: int, action: str):
        action_key = str(action or "").strip().lower()
        if action_key != "cancel":
            return h._mobile_error("NOT_FOUND", "Aksi otorisasi Overtime employee hanya mendukung cancel.", 404)
        user, denied = _authorized_employee()
        if denied is not None:
            return denied
        try:
            existing = h._get_overtime_authorization(authorization_id, actor=user)
        except PermissionError:
            return h._mobile_error("FORBIDDEN", "Akses otorisasi overtime ditolak.", 403)
        if not existing:
            return h._mobile_error("NOT_FOUND", "Otorisasi Overtime tidak ditemukan.", 404)
        scope_denied = h._require_self_or_admin_scope(
            user, existing.get("employee_user_id"), existing.get("employee_email"), strict=True
        )
        if scope_denied is not None:
            return h._mobile_error("FORBIDDEN", "Anda hanya dapat membatalkan pengajuan milik sendiri.", 403)
        data = request.get_json(silent=True) or {}
        try:
            payload = h._transition_overtime_authorization(
                authorization_id,
                action=action_key.upper(),
                actor=user,
                note=data.get("note"),
            )
        except PermissionError:
            return h._mobile_error("FORBIDDEN", "Akses otorisasi overtime ditolak.", 403)
        except ValueError as exc:
            code = str(exc)
            return h._mobile_error(code.upper(), "Pengajuan overtime tidak dapat dibatalkan.", 409)
        return h._mobile_success(payload)
