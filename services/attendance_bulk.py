"""Bulk self-service adapter; correction rows remain the Attendance authority."""
from __future__ import annotations

import hashlib
import io
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from flask import Blueprint, abort, current_app, jsonify, make_response, render_template, request, send_file, url_for
from PIL import Image, UnidentifiedImageError


class BulkError(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def _hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _metadata(row):
    return json.loads(row.get("after_json") or "{}").get("bulk", {})


def _evidence_root():
    return Path(current_app.config.get("ATTENDANCE_BULK_EVIDENCE_ROOT") or
                Path(current_app.instance_path) / "private" / "attendance-bulk")


def _routing_task(conn, row):
    return conn.execute("""SELECT task_key, revision FROM approval_instances WHERE tenant_id = ?
        AND approval_type = 'attendance_regularization' AND domain_reference = ?
        AND routing_status IN ('ACTIVE', 'BLOCKED') ORDER BY id DESC LIMIT 1""",
        (row["tenant_id"], row["correction_key"])).fetchone()


def _lock_guard(conn, tenant_id, employee_id, work_date):
    calculation = conn.execute(
        """SELECT 1 FROM attendance_calculations WHERE tenant_id = ? AND employee_id = ?
           AND work_date = ? AND is_active = 1 AND (locked_at IS NOT NULL OR lower(lifecycle_status) = 'locked')""",
        (tenant_id, employee_id, work_date),
    ).fetchone()
    timesheet = conn.execute(
        """SELECT 1 FROM timesheets WHERE tenant_id = ? AND employee_id = ? AND is_active = 1
           AND period_start <= ? AND period_end >= ?
           AND (locked_at IS NOT NULL OR lower(status) IN ('approved', 'locked'))""",
        (tenant_id, employee_id, work_date, work_date),
    ).fetchone()
    payroll = conn.execute(
        """SELECT 1 FROM payroll WHERE employee_id = ? AND lower(status) IN ('approved', 'paid')
           AND ((period_start <= ? AND period_end >= ?)
             OR ((period_start IS NULL OR period_end IS NULL) AND period = ?))""",
        (employee_id, work_date, work_date, work_date[:7]),
    ).fetchone()
    if calculation or timesheet or payroll:
        raise BulkError(f"{work_date}: Attendance, Timesheet, atau Payroll telah disetujui atau dikunci. Selesaikan proses reopen terlebih dahulu.", 409)


def _conflicts(r, conn, employee_id, tenant_id, work_date, punches, exclude_id=0):
    events = conn.execute(
        "SELECT event_type FROM attendance_events WHERE tenant_id = ? AND employee_id = ? AND work_date = ?",
        (tenant_id, employee_id, work_date),
    ).fetchall()
    if any(row["event_type"] in punches for row in events):
        raise BulkError(f"{work_date}: sudah ada catatan presensi untuk jam yang diajukan.", 409)
    corrections = conn.execute(
        """SELECT * FROM attendance_correction_requests WHERE tenant_id = ? AND employee_id = ?
           AND work_date = ? AND status IN ('DRAFT', 'PENDING', 'APPROVED') AND id != ?""",
        (tenant_id, employee_id, work_date, exclude_id),
    ).fetchall()
    if any(set(action for action, _ in r._attendance_correction_punches(dict(row))) & set(punches) for row in corrections):
        raise BulkError(f"{work_date}: sudah ada pengajuan koreksi aktif.", 409)
    leave = conn.execute(
        """SELECT 1 FROM leave_requests WHERE employee_id = ? AND date_from <= ? AND date_to >= ?
           AND status IN ('pending', 'approved')""", (employee_id, work_date, work_date),
    ).fetchone()
    if leave:
        raise BulkError(f"{work_date}: terdapat pengajuan izin aktif.", 409)


def _plan(r, conn, user_id, tenant_id, work_date):
    plan = r._resolve_employee_work_plan_context_with_conn(conn, employee_user_id=user_id, date_key=work_date)
    contract = plan.get("contract") or r._work_plan_contract(plan)
    if int(contract.get("tenant_id") or 0) != tenant_id or not contract.get("employee_id"):
        raise BulkError(f"{work_date}: Assignment Employee pada tenant ini tidak tersedia.")
    if not contract.get("ready") and not contract.get("is_off_day"):
        raise BulkError(f"{work_date}: roster belum siap. Periksa jadwal dan publication.")
    return contract


def preview(r, conn, user, payload):
    try:
        start = date.fromisoformat(str(payload.get("date_from") or ""))
        end = date.fromisoformat(str(payload.get("date_to") or ""))
    except ValueError:
        raise BulkError("Isi tanggal mulai dan selesai yang valid.")
    if not 0 <= (end - start).days < 31:
        raise BulkError("Rentang pengajuan harus 1–31 hari kalender per kiriman.")
    kind = payload.get("kind", "missing_day")
    if kind not in {"missing_day", "missing_checkin"}:
        raise BulkError("Jenis koreksi tidak valid.")
    tenant = int(r._resolve_tenant_id_for_user(user) or 0)
    rows, skipped = [], []
    for offset in range((end - start).days + 1):
        day = (start + timedelta(days=offset)).isoformat()
        plan = _plan(r, conn, user.id, tenant, day)
        if day >= datetime.now(ZoneInfo(plan["timezone"])).date().isoformat():
            raise BulkError(f"{day}: pengajuan susulan hanya untuk tanggal sebelum hari ini.")
        if plan.get("is_off_day"):
            skipped.append(day)
            continue
        punches = ["checkin", "checkout"] if kind == "missing_day" else ["checkin"]
        _lock_guard(conn, tenant, plan["employee_id"], day)
        _conflicts(r, conn, plan["employee_id"], tenant, day, punches)
        site = conn.execute("SELECT name FROM sites WHERE id = ? AND tenant_id = ?", (plan["site_id"], tenant)).fetchone()
        rows.append({"work_date": day, "employee_id": plan["employee_id"], "site_id": plan["site_id"], "site_name": site["name"] if site else "",
                     "assignment_id": plan["assignment_id"], "checkin": plan["scheduled_start"][:5],
                     "checkout": plan["scheduled_end"][:5] if kind == "missing_day" else "",
                     "overnight": plan["is_overnight"], "plan_hash": _hash(plan)})
    if not rows:
        raise BulkError("Tidak ada hari kerja dalam rentang tersebut.")
    return {"days": rows, "skipped_dates": skipped, "preview_token": _hash(rows), "kind": kind}


def validate_bulk_correction(r, conn, row):
    meta = _metadata(row)
    if not meta:
        return
    evidence = _evidence_root() / str(row["tenant_id"]) / str(row["employee_user_id"]) / Path(meta["evidence_file"]).name
    if not evidence.is_file() or hashlib.sha256(evidence.read_bytes()).hexdigest() != meta["evidence_sha256"]:
        raise BulkError("Bukti foto tidak tersedia atau berubah. Approval diblokir.", 409)
    tenant = int(row["tenant_id"])
    plan = _plan(r, conn, row["employee_user_id"], tenant, row["work_date"])
    if _hash(plan) != meta["plan_hash"]:
        raise BulkError(f"{row['work_date']}: jadwal berubah sejak pengajuan. Tolak dan ajukan ulang.", 409)
    _lock_guard(conn, tenant, row["employee_id"], row["work_date"])
    _conflicts(r, conn, row["employee_id"], tenant, row["work_date"],
               [action for action, _ in r._attendance_correction_punches(row)], row["id"])
    _validate_checkin_order(r, conn, row["employee_id"], row["work_date"],
                           json.loads(row["after_json"]), plan["is_overnight"])


def _validate_checkin_order(r, conn, employee_id, work_date, after, overnight):
    if after.get("checkout") or overnight:
        return
    existing = r._attendance_calculation_dry_run(employee_id=employee_id,
        start_date=work_date, end_date=work_date, conn=conn)
    checkout = (existing.get("days") or [{}])[0].get("actual_checkout")
    if checkout and after["checkin"] >= str(checkout)[:5]:
        raise BulkError(f"{work_date}: jam masuk harus sebelum check-out yang sudah tercatat.", 409)


def recalculate_bulk_correction(r, conn, row):
    if not _metadata(row):
        return
    # Match the Employee-owned calculation identity used by finalization/Timesheet.
    result = r._attendance_calculation_dry_run(employee_id=row["employee_id"],
        start_date=row["work_date"], end_date=row["work_date"], conn=conn)
    if result.get("blockers") or any(day.get("blockers") for day in result["days"]):
        raise BulkError(f"{row['work_date']}: perhitungan Attendance belum siap.", 409)
    for day in result["days"]:
        r._persist_attendance_calculation(conn, day)


def _photo(file):
    if not file or not file.filename:
        raise BulkError("Bukti foto wajib diunggah.")
    content = file.stream.read(2 * 1024 * 1024 + 1)
    if not content or len(content) > 2 * 1024 * 1024:
        raise BulkError("Bukti foto maksimal 2 MB.")
    try:
        with Image.open(io.BytesIO(content)) as photo:
            if photo.format not in {"JPEG", "PNG", "WEBP"}:
                raise BulkError("Gunakan foto JPG, PNG, atau WebP.")
            extension = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}[photo.format]
            photo.verify()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise BulkError("Isi file bukan foto yang valid.")
    return content, extension


def bulk_attendance_bp(r):
    bp = Blueprint("attendance_bulk", __name__)

    @bp.errorhandler(BulkError)
    def error(exc):
        return jsonify(ok=False, message=str(exc)), exc.status

    def user_for(review=False):
        user = r._current_user()
        if not user or (review and not r._can_approve_manual(user)) or (not review and user.role not in r.EMPLOYEE_ROLES):
            abort(403)
        if not r._resolve_tenant_id_for_user(user):
            abort(403)
        if review:
            denied = r._require_enterprise_route_guard(user, allowed_roles=r.APPROVER_ROLES,
                module_key=r.MODULE_ATTENDANCE, permission_keys=["manage_attendance", "approve_requests"])
            if denied:
                abort(make_response(denied))
        return user

    def can_review(user, row):
        return (r._can_approve_manual(user) and int(row["employee_user_id"]) != user.id
                and int(row["tenant_id"]) == int(r._resolve_tenant_id_for_user(user) or 0)
                and r._approver_can_handle(user, row["employee_email"], row))

    def load(conn, key, user, review=False):
        rows = [dict(row) for row in conn.execute(
            """SELECT * FROM attendance_correction_requests WHERE tenant_id = ?
               AND correction_key LIKE ? ORDER BY work_date, id""",
            (r._resolve_tenant_id_for_user(user), "bulk:" + key + ":%"),
        ).fetchall()]
        rows = [row for row in rows if _metadata(row).get("key") == key]
        if not rows or any(not can_review(user, row) if review else row["employee_user_id"] != user.id for row in rows):
            abort(404)
        return rows

    def batch_payload(rows, conn):
        first = rows[0]
        key = _metadata(first)["key"]
        statuses = {row["status"] for row in rows}
        routing = {row["id"]: _routing_task(conn, row) for row in rows}
        return {"key": key, "employee": first["employee_email"], "reason": first["reason"],
                "status": next(iter(statuses)) if len(statuses) == 1 else "PARTIAL",
                "created_at": first["created_at"], "evidence_url": url_for("attendance_bulk.evidence", key=key),
                "days": [{"id": row["id"], "work_date": row["work_date"], "site_id": row["site_id"],
                          "status": row["status"], "revision": row["approval_revision"],
                          "routing_revision": routing[row["id"]]["revision"] if routing[row["id"]] else None,
                          "checkin": json.loads(row["after_json"]).get("checkin", ""),
                          "checkout": json.loads(row["after_json"]).get("checkout", ""),
                          "note": row["review_note"] or ""} for row in rows]}

    @bp.get("/dashboard/employee/attendance-bulk")
    def employee_page():
        user = user_for()
        return render_template("dashboard/attendance_bulk.html", user=user, review=False,
                               permissions={}, project_workspace_available=False)

    @bp.get("/dashboard/approvals/attendance-bulk")
    def review_page():
        user = user_for(True)
        tenant_id = r._resolve_tenant_id_for_user(user)
        sites = [site for site in r._list_sites_for_user_scope(user)
                 if int(site.get("tenant_id") or 0) == int(tenant_id)] if tenant_id else []
        site_id_raw = (request.args.get("site_id") or "").strip()
        selected_site = next(
            (s for s in sites if site_id_raw.isdigit() and int(s.get("id") or 0) == int(site_id_raw)),
            None,
        )
        if "site_id" not in request.args:
            selected_site = r._attendance_default_project(sites)
        return render_template(
            "dashboard/attendance_bulk.html",
            user=user,
            review=True,
            can_approve_manual=r._can_approve_manual(user),
            sites=sites,
            selected_site=selected_site,
        )

    @bp.post("/api/attendance/bulk/preview")
    def preview_api():
        user = user_for()
        conn = r._db_connect()
        try:
            return jsonify(ok=True, data=preview(r, conn, user, r._get_json()))
        finally:
            conn.close()

    @bp.post("/api/attendance/bulk")
    def create_api():
        user = user_for()
        data = dict(request.form)
        try:
            request_key = str(UUID(str(data.get("request_key") or "")))
            submitted_days = json.loads(data.get("days") or "[]")
        except (ValueError, TypeError):
            raise BulkError("Identitas pengajuan atau rincian tanggal tidak valid.")
        if not isinstance(submitted_days, list) or not submitted_days or len(submitted_days) > 31 or any(not isinstance(day, dict) for day in submitted_days):
            raise BulkError("Rincian hari wajib diisi (maksimal 31).")
        reason = str(data.get("reason") or "").strip()
        if not reason or len(reason) > 2000:
            raise BulkError("Alasan wajib diisi, maksimal 2.000 karakter.")
        photo, extension = _photo(request.files.get("attachment"))
        tenant = int(r._resolve_tenant_id_for_user(user))
        key = f"{tenant}-{user.id}-{request_key}"
        checksum = _hash({"form": {k: v for k, v in data.items() if k != "csrf_token"}, "photo": hashlib.sha256(photo).hexdigest()})
        conn = r._db_connect()
        saved = None
        try:
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute("SELECT * FROM attendance_correction_requests WHERE correction_key LIKE ?", ("bulk:" + key + ":%",)).fetchall()
            if existing:
                rows = load(conn, key, user)
                if _metadata(rows[0])["submission_hash"] != checksum:
                    raise BulkError("Identitas pengajuan sudah digunakan untuk isi berbeda. Muat ulang form.", 409)
                return jsonify(ok=True, data=batch_payload(rows, conn), message="Pengajuan sudah tersimpan.")
            checked = preview(r, conn, user, data)
            if data.get("preview_token") != checked["preview_token"]:
                raise BulkError("Jadwal berubah. Tampilkan ulang rincian tanggal sebelum mengirim.", 409)
            if [day.get("work_date") for day in submitted_days] != [day["work_date"] for day in checked["days"]]:
                raise BulkError("Rincian tanggal harus sama dengan preview.")
            commands = []
            evidence_file = str(uuid4()) + extension
            for actual, planned in zip(submitted_days, checked["days"]):
                after = {}
                for action in (["checkin", "checkout"] if checked["kind"] == "missing_day" else ["checkin"]):
                    value = str(actual.get(action) or "")
                    try:
                        datetime.strptime(value, "%H:%M")
                    except ValueError:
                        raise BulkError(f"{planned['work_date']}: jam {action} tidak valid.")
                    if len(value) != 5:
                        raise BulkError("Gunakan format jam HH:MM.")
                    after[action] = value
                if after.get("checkout"):
                    checkin_minute = r._parse_hhmm(after["checkin"])
                    checkout_minute = r._parse_hhmm(after["checkout"])
                    if planned["overnight"]:
                        start_minute = r._parse_hhmm(planned["checkin"])
                        end_minute = r._parse_hhmm(planned["checkout"])
                        if checkin_minute < start_minute and checkin_minute <= end_minute:
                            checkin_minute += 24 * 60
                        if checkout_minute < start_minute:
                            checkout_minute += 24 * 60
                    if not 0 < checkout_minute - checkin_minute < 24 * 60:
                        raise BulkError(f"{planned['work_date']}: jam pulang tidak sesuai urutan shift.")
                _validate_checkin_order(r, conn, planned["employee_id"], planned["work_date"], after, planned["overnight"])
                after["bulk"] = {"key": key, "plan_hash": planned["plan_hash"], "submission_hash": checksum,
                                 "evidence_file": evidence_file, "evidence_sha256": hashlib.sha256(photo).hexdigest()}
                commands.append({"employee_id": planned["employee_id"], "employee_user_id": user.id,
                                 "employee_email": user.email, "work_date": planned["work_date"],
                                 "correction_key": f"bulk:{key}:{planned['work_date']}",
                                 "correction_type": "missing_punch", "after": after, "reason": reason})
            folder = _evidence_root() / str(tenant) / str(user.id)
            folder.mkdir(parents=True, exist_ok=True)
            candidate = folder / evidence_file
            # Unique request ID plus exclusive creation prevents overwriting evidence.
            with candidate.open("xb") as stream:
                saved = candidate
                stream.write(photo)
            rows = [r._create_attendance_correction_request(command, user, submit=True, conn=conn) for command in commands]
            response = jsonify(ok=True, data=batch_payload(rows, conn), message=f"{len(rows)} hari dikirim untuk approval.")
            conn.commit()
            saved = None  # After commit the evidence belongs to the persisted request.
            return response, 201
        except Exception:
            conn.rollback()
            if saved and saved.exists():
                saved.unlink()
            raise
        finally:
            conn.close()

    def list_batches(conn, user, review):
        rows = conn.execute("""SELECT * FROM attendance_correction_requests WHERE tenant_id = ?
            AND correction_key LIKE 'bulk:%' ORDER BY id DESC""", (r._resolve_tenant_id_for_user(user),)).fetchall()
        groups = {}
        for raw in rows:
            row = dict(raw)
            if review or row["employee_user_id"] == user.id:
                groups.setdefault(_metadata(row)["key"], []).append(row)
        cutoff = (date.fromisoformat(r._today_key()) - timedelta(days=6)).isoformat() if review else None
        return [batch_payload(sorted(rows, key=lambda row: row["work_date"]), conn)
            for rows in groups.values()
            if not review or (all(can_review(user, row) for row in rows)
                              and min(str(row["created_at"] or "")[:10] for row in rows) >= cutoff)]

    @bp.get("/api/attendance/bulk")
    def list_api():
        review = request.args.get("review") == "1"
        user = user_for(review)
        conn = r._db_connect()
        try:
            return jsonify(ok=True, data=list_batches(conn, user, review))
        finally:
            conn.close()

    @bp.get("/api/attendance/approvals/recent")
    def recent_approvals_api():
        user = user_for(True)
        tenant_id = r._resolve_tenant_id_for_user(user)
        sites = [site for site in r._list_sites_for_user_scope(user)
                 if int(site.get("tenant_id") or 0) == int(tenant_id)]
        site_by_id = {int(site["id"]): site for site in sites}
        cutoff = (date.fromisoformat(r._today_key()) - timedelta(days=6)).isoformat()
        items = []
        conn = r._db_connect()
        try:
            for row in r._fetch_manual_requests("pending", user):
                if str(row.get("created_at") or "")[:10] < cutoff:
                    continue
                site = site_by_id.get(int(row.get("site_id") or 0)) if row.get("site_id") else None
                if site is None and row.get("request_kind") == "manual":
                    # Manual requests retain a legacy branch_id, which is not a Site ID.
                    # Resolve the canonical placement on the requested work date instead.
                    placements = conn.execute("""
                        SELECT DISTINCT a.site_id FROM assignments a
                        JOIN users u ON u.id = a.employee_user_id
                        JOIN sites s ON s.id = a.site_id
                        WHERE lower(u.email) = lower(?) AND s.tenant_id = ?
                          AND a.start_date <= ?
                          AND (a.end_date IS NULL OR a.end_date = '' OR a.end_date >= ?)
                          AND upper(COALESCE(a.status, 'ACTIVE')) IN ('ACTIVE', 'ENDED')
                    """, (row.get("employee_email"), tenant_id, row.get("date"), row.get("date"))).fetchall()
                    if len(placements) == 1:
                        site = site_by_id.get(int(placements[0]["site_id"]))
                    elif not placements:
                        legacy_sites = conn.execute("""
                            SELECT DISTINCT site_id FROM employees
                            WHERE lower(email) = lower(?) AND tenant_id = ? AND site_id IS NOT NULL
                        """, (row.get("employee_email"), tenant_id)).fetchall()
                        if len(legacy_sites) == 1:
                            site = site_by_id.get(int(legacy_sites[0]["site_id"]))
                if site is None:
                    continue
                scoped_row = {**row, "site_id": int(site["id"]), "client_id": site.get("client_id")}
                if not r._approver_can_handle(user, row.get("employee_email") or "", scoped_row):
                    continue
                items.append({**scoped_row,
                               "project_name": site.get("name") or f"Project #{site['id']}"})
            for batch in list_batches(conn, user, True):
                pending = [day for day in batch["days"] if day["status"] == "PENDING"]
                if not pending or any(int(day["site_id"]) not in site_by_id for day in batch["days"]):
                    continue
                projects = list(dict.fromkeys(
                    site_by_id[int(day["site_id"])].get("name") or f"Project #{day['site_id']}"
                    for day in batch["days"]
                ))
                employee = conn.execute("""SELECT COALESCE(NULLIF(full_name, ''), NULLIF(name, ''), ?)
                    FROM employees WHERE lower(email) = lower(?) AND tenant_id = ? LIMIT 1""",
                    (batch["employee"], batch["employee"], tenant_id)).fetchone()
                dates = [day["work_date"] for day in batch["days"]]
                items.append({"request_kind": "bulk", "id": batch["key"],
                              "project_name": ", ".join(projects),
                              "employee_name": employee[0] if employee else batch["employee"],
                              "employee_email": batch["employee"],
                              "created_at": batch["created_at"],
                              "date": dates[0] if len(dates) == 1 else f"{dates[0]} – {dates[-1]}",
                              "action": f"Presensi susulan · {len(pending)} hari menunggu",
                              "reason": batch["reason"], "has_attachment": True,
                              "attachment_url": batch["evidence_url"], "batch": batch})
        finally:
            conn.close()
        items.sort(key=lambda item: str(item.get("created_at") or ""), reverse=True)
        return jsonify(ok=True, data=items)

    @bp.get("/api/attendance/bulk/<key>/evidence")
    def evidence(key):
        user = r._current_user()
        if not user:
            abort(403)
        user = user_for(review=user.role not in r.EMPLOYEE_ROLES)
        conn = r._db_connect()
        try:
            rows = load(conn, key, user, review=user.role not in r.EMPLOYEE_ROLES)
            row = rows[0]
            path = _evidence_root() / str(row["tenant_id"]) / str(row["employee_user_id"]) / Path(_metadata(row)["evidence_file"]).name
            if not path.is_file():
                abort(404)
            response = send_file(path)
            response.headers["Cache-Control"] = "private, no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
            return response
        finally:
            conn.close()

    @bp.post("/api/attendance/bulk/<key>/decision")
    def decision(key):
        user = user_for(True)
        data = r._get_json()
        action = str(data.get("action") or "").upper()
        note = str(data.get("note") or "").strip()
        if action not in {"APPROVE", "REJECT"} or (action == "REJECT" and not note):
            raise BulkError("Pilih aksi yang valid; alasan penolakan wajib diisi.")
        if len(note) > 2000:
            raise BulkError("Catatan maksimal 2.000 karakter.")
        revisions = data.get("revisions")
        if not isinstance(revisions, dict):
            raise BulkError("Revision wajib disertakan.")
        conn = r._db_connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            rows = load(conn, key, user, review=True)
            if any(revisions.get(str(row["id"])) != row["approval_revision"] for row in rows):
                raise BulkError("Status pengajuan sudah berubah. Muat ulang untuk meninjau keputusan per hari.", 409)
            rows = [row for row in rows if row["status"] == "PENDING"]
            if not rows:
                raise BulkError("Tidak ada hari yang masih menunggu keputusan.", 409)
            for row in rows:
                task = _routing_task(conn, row)
                if task:
                    from services.approval_routing import AttendanceRegularizationApprovalAdapter, ApprovalRoutingError
                    permission_keys = {"approval.routine.decide", "attendance.regularization.approve"}
                    if (not r._bool_setting(current_app.config.get(r.APPROVAL_ROUTING_ENABLED_CONFIG), False)
                            or not all(r._tenant_user_has_permission(user, permission) for permission in permission_keys)):
                        raise BulkError("Approval Routing membutuhkan approver yang ditugaskan dan permission keputusan koreksi.", 403)
                    routing_revisions = data.get("routing_revisions") or {}
                    if not isinstance(routing_revisions, dict) or routing_revisions.get(str(row["id"])) != task["revision"]:
                        raise BulkError("Routing berubah. Muat ulang pengajuan sebelum memutuskan.", 409)
                    adapter = AttendanceRegularizationApprovalAdapter(conn, row["tenant_id"], feature_enabled=True)
                    try:
                        adapter.decide(task["task_key"], decision=action,
                            expected_routing_revision=task["revision"], expected_domain_revision=row["approval_revision"],
                            request_key=f"bulk-decision:{row['id']}:{row['approval_revision']}:{action}",
                            reason_code="OTHER" if action == "REJECT" else None, note=note,
                            actor={"user_id": user.id, "tenant_id": row["tenant_id"], "role": user.role, "permissions": permission_keys},
                            domain_command_factory=lambda correction: r._attendance_regularization_decision_command(correction, actor=user, note=note))
                    except ApprovalRoutingError as exc:
                        raise BulkError(exc.message, exc.http_status) from exc
                else:
                    r._transition_attendance_correction_request(row["id"], action=action, actor=user, note=note, conn=conn, commit=False)
            conn.commit()
            return jsonify(ok=True, message=f"Keputusan tersimpan untuk {len(rows)} hari yang menunggu approval.")
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @bp.post("/api/attendance/bulk/<key>/cancel")
    def cancel(key):
        user = user_for()
        revisions = r._get_json().get("revisions")
        if not isinstance(revisions, dict):
            raise BulkError("Revision wajib disertakan.")
        conn = r._db_connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            rows = load(conn, key, user)
            if any(revisions.get(str(row["id"])) != row["approval_revision"] for row in rows):
                raise BulkError("Pengajuan sudah berubah. Muat ulang sebelum membatalkan.", 409)
            pending = [row for row in rows if row["status"] == "PENDING"]
            if not pending:
                raise BulkError("Tidak ada hari menunggu approval yang dapat dibatalkan.", 409)
            for row in pending:
                task = _routing_task(conn, row)
                if task:
                    from services.approval_routing import ApprovalRoutingService
                    ApprovalRoutingService(conn, row["tenant_id"], feature_enabled=True).invalidate(
                        task["task_key"], expected_routing_revision=task["revision"], reason_code="REQUESTER_CANCELLED",
                        actor={"user_id": user.id, "tenant_id": row["tenant_id"], "role": user.role, "permissions": set()})
                r._transition_attendance_correction_request(row["id"], action="CANCEL", actor=user,
                    note="Dibatalkan Employee.", conn=conn, commit=False)
            conn.commit()
            return jsonify(ok=True, message=f"{len(pending)} hari pengajuan dibatalkan.")
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    return bp
