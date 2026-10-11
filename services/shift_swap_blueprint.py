"""Shift Swap Blueprint.

Provides REST and View endpoints for:
1. Superadmin Approval fallback & Danru delegation toggling.
2. Danru Approval workspace & actions.
3. Employee Shift Swap submissions & colleague roster lookup.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
import secrets
import sqlite3
from flask import Blueprint, abort, current_app, jsonify, redirect, render_template, request, session, url_for

from services import shift_swap_service


def shift_swap_bp(app_module) -> Blueprint:
    bp = Blueprint("shift_swap", __name__)

    def _csrf_token() -> str:
        token = session.get("csrf_token")
        if not token:
            token = secrets.token_urlsafe(32)
            session["csrf_token"] = token
        return token

    def _user():
        return app_module._current_user()

    def _tenant_id(user):
        return app_module._resolve_tenant_id_for_user(user)

    def _conn():
        return app_module._db_connect()

    def _is_admin(user):
        if not user:
            return False
        return user.role in app_module.APPROVER_ROLES or user.role in app_module.OWNER_ROLES

    # -------------------------------------------------------------------------
    # 1. Superadmin Approval & Delegation Endpoints
    # -------------------------------------------------------------------------

    @bp.route("/api/admin/approvals/shift-swap/list", methods=["GET"])
    @bp.route("/dashboard/admin/approvals/shift-swap/list", methods=["GET"])
    def admin_list():
        user = _user()
        if not _is_admin(user):
            return jsonify(ok=False, message="Unauthorized"), 403
        site_id_raw = (request.args.get("site_id") or "").strip()
        status = (request.args.get("status") or "").strip()
        site_id = int(site_id_raw) if site_id_raw.isdigit() else None
        tenant_id = _tenant_id(user)
        conn = _conn()
        try:
            items = shift_swap_service.list_requests(
                conn, tenant_id, site_id=site_id, status=status or None, limit=100
            )
            kpis = shift_swap_service.get_kpis(conn, tenant_id, site_id=site_id)
            delegation_enabled = (
                shift_swap_service.get_delegation_setting(conn, tenant_id, site_id)
                if site_id
                else True
            )
            return jsonify(ok=True, data=items, kpis=kpis, delegation_enabled=delegation_enabled)
        finally:
            conn.close()

    @bp.route("/api/admin/approvals/shift-swap/delegation", methods=["POST"])
    @bp.route("/dashboard/admin/approvals/shift-swap/delegation", methods=["POST"])
    def admin_toggle_delegation():
        user = _user()
        if not _is_admin(user):
            return jsonify(ok=False, message="Unauthorized"), 403
        body = request.get_json(silent=True) or request.form
        site_id = int(body.get("site_id") or 0)
        if not site_id:
            return jsonify(ok=False, message="site_id wajib diisi."), 400
        enabled = bool(body.get("enabled"))
        tenant_id = _tenant_id(user)
        conn = _conn()
        try:
            val = shift_swap_service.set_delegation_setting(
                conn, tenant_id, site_id, enabled, user.id
            )
            conn.commit()
            msg = (
                "Delegasi mandat ke Danru diaktifkan."
                if val
                else "Delegasi mandat ke Danru dinonaktifkan (Penuh Superadmin)."
            )
            return jsonify(ok=True, enabled=val, message=msg)
        finally:
            conn.close()

    @bp.route("/api/admin/approvals/shift-swap/<int:swap_id>/approve", methods=["POST"])
    @bp.route("/dashboard/admin/approvals/shift-swap/<int:swap_id>/approve", methods=["POST"])
    def admin_approve(swap_id: int):
        user = _user()
        if not _is_admin(user):
            return jsonify(ok=False, message="Unauthorized"), 403
        body = request.get_json(silent=True) or request.form
        note = (body.get("note") or "").strip()
        tenant_id = _tenant_id(user)
        conn = _conn()
        try:
            result = shift_swap_service.approve_swap_request(
                conn,
                tenant_id=tenant_id,
                swap_id=swap_id,
                actor_user_id=user.id,
                actor_role="ADMIN_SUPERADMIN",
                note=note,
            )
            conn.commit()
            return jsonify(ok=True, data=result, message="Tukar jaga berhasil disetujui (Fallback Takeover).")
        except ValueError as exc:
            conn.rollback()
            return jsonify(ok=False, message=str(exc)), 400
        except Exception as exc:
            conn.rollback()
            current_app.logger.exception("Error approving shift swap as admin")
            return jsonify(ok=False, message=f"Gagal memproses approval: {str(exc)}"), 500
        finally:
            conn.close()

    @bp.route("/api/admin/approvals/shift-swap/<int:swap_id>/reject", methods=["POST"])
    @bp.route("/dashboard/admin/approvals/shift-swap/<int:swap_id>/reject", methods=["POST"])
    def admin_reject(swap_id: int):
        user = _user()
        if not _is_admin(user):
            return jsonify(ok=False, message="Unauthorized"), 403
        body = request.get_json(silent=True) or request.form
        note = (body.get("note") or "").strip()
        if not note:
            return jsonify(ok=False, message="Alasan penolakan wajib diisi."), 400
        reason_code = (body.get("reason_code") or "REJECTED_BY_ADMIN").strip()
        tenant_id = _tenant_id(user)
        conn = _conn()
        try:
            result = shift_swap_service.reject_swap_request(
                conn,
                tenant_id=tenant_id,
                swap_id=swap_id,
                actor_user_id=user.id,
                actor_role="ADMIN_SUPERADMIN",
                reason_code=reason_code,
                note=note,
            )
            conn.commit()
            return jsonify(ok=True, data=result, message="Tukar jaga ditolak.")
        except ValueError as exc:
            conn.rollback()
            return jsonify(ok=False, message=str(exc)), 400
        except Exception as exc:
            conn.rollback()
            current_app.logger.exception("Error rejecting shift swap as admin")
            return jsonify(ok=False, message=f"Gagal memproses penolakan: {str(exc)}"), 500
        finally:
            conn.close()

    # -------------------------------------------------------------------------
    # 2. Danru (Komandan Regu / Supervisor) Approval Endpoints
    # -------------------------------------------------------------------------

    @bp.route("/dashboard/employee/shift-swap/danru", methods=["GET"])
    @bp.route("/dashboard/employee/shift-swap/danru-approvals", methods=["GET"])
    def danru_workspace():
        user = _user()
        if not user:
            return redirect(url_for("index"))
        tenant_id = _tenant_id(user)
        conn = _conn()
        try:
            is_danru = shift_swap_service.is_danru_user(conn, tenant_id, user.id)
            if not is_danru and not _is_admin(user):
                abort(403)
            items = shift_swap_service.list_requests(
                conn, tenant_id, for_danru_user_id=user.id, limit=50
            )
            kpis = shift_swap_service.get_kpis(conn, tenant_id)
            danru_sites = shift_swap_service.get_danru_sites(conn, tenant_id, user.id)
            return render_template(
                "dashboard/employee_shift_swap_danru.html",
                user=user,
                items=items,
                kpis=kpis,
                danru_sites=danru_sites,
                csrf_token=_csrf_token(),
            )
        finally:
            conn.close()

    @bp.route("/api/employee/shift-swap/danru/list", methods=["GET"])
    def danru_list():
        user = _user()
        if not user:
            return jsonify(ok=False, message="Unauthorized"), 401
        tenant_id = _tenant_id(user)
        status = (request.args.get("status") or "").strip()
        conn = _conn()
        try:
            if not shift_swap_service.is_danru_user(conn, tenant_id, user.id) and not _is_admin(user):
                return jsonify(ok=False, message="Akses khusus Danru / Supervisor."), 403
            items = shift_swap_service.list_requests(
                conn,
                tenant_id,
                status=status or None,
                for_danru_user_id=user.id,
                limit=50,
            )
            return jsonify(ok=True, data=items)
        finally:
            conn.close()

    @bp.route("/api/employee/shift-swap/danru/<int:swap_id>/approve", methods=["POST"])
    def danru_approve(swap_id: int):
        user = _user()
        if not user:
            return jsonify(ok=False, message="Unauthorized"), 401
        tenant_id = _tenant_id(user)
        body = request.get_json(silent=True) or request.form
        note = (body.get("note") or "").strip()
        conn = _conn()
        try:
            if not shift_swap_service.is_danru_user(conn, tenant_id, user.id) and not _is_admin(user):
                return jsonify(ok=False, message="Akses khusus Danru / Supervisor."), 403
            result = shift_swap_service.approve_swap_request(
                conn,
                tenant_id=tenant_id,
                swap_id=swap_id,
                actor_user_id=user.id,
                actor_role="DANRU",
                note=note,
            )
            conn.commit()
            return jsonify(ok=True, data=result, message="Tukar jaga disetujui oleh Danru.")
        except ValueError as exc:
            conn.rollback()
            return jsonify(ok=False, message=str(exc)), 400
        except Exception as exc:
            conn.rollback()
            current_app.logger.exception("Error in Danru approve")
            return jsonify(ok=False, message=f"Gagal memproses approval: {str(exc)}"), 500
        finally:
            conn.close()

    @bp.route("/api/employee/shift-swap/danru/<int:swap_id>/reject", methods=["POST"])
    def danru_reject(swap_id: int):
        user = _user()
        if not user:
            return jsonify(ok=False, message="Unauthorized"), 401
        tenant_id = _tenant_id(user)
        body = request.get_json(silent=True) or request.form
        note = (body.get("note") or "").strip()
        if not note:
            return jsonify(ok=False, message="Alasan penolakan wajib diisi."), 400
        conn = _conn()
        try:
            if not shift_swap_service.is_danru_user(conn, tenant_id, user.id) and not _is_admin(user):
                return jsonify(ok=False, message="Akses khusus Danru / Supervisor."), 403
            result = shift_swap_service.reject_swap_request(
                conn,
                tenant_id=tenant_id,
                swap_id=swap_id,
                actor_user_id=user.id,
                actor_role="DANRU",
                reason_code="REJECTED_BY_DANRU",
                note=note,
            )
            conn.commit()
            return jsonify(ok=True, data=result, message="Tukar jaga ditolak oleh Danru.")
        except ValueError as exc:
            conn.rollback()
            return jsonify(ok=False, message=str(exc)), 400
        except Exception as exc:
            conn.rollback()
            current_app.logger.exception("Error in Danru reject")
            return jsonify(ok=False, message=f"Gagal memproses penolakan: {str(exc)}"), 500
        finally:
            conn.close()

    # -------------------------------------------------------------------------
    # 3. Employee Submission & Colleague Lookup Endpoints
    # -------------------------------------------------------------------------

    @bp.route("/api/employee/shift-swap/colleagues", methods=["GET"])
    def employee_colleagues():
        user = _user()
        if not user:
            return jsonify(ok=False, message="Unauthorized"), 401
        target_date = (request.args.get("date") or date.today().isoformat()).strip()
        tenant_id = _tenant_id(user)
        conn = _conn()
        conn.row_factory = sqlite3.Row
        try:
            emp = conn.execute(
                """
                SELECT e.id FROM employees e
                JOIN users u ON lower(u.email) = lower(e.email)
                WHERE u.id = ? AND e.tenant_id = ?
                """,
                (user.id, tenant_id),
            ).fetchone()
            if not emp:
                try:
                    emp = conn.execute(
                        "SELECT id FROM employees WHERE user_id = ? AND tenant_id = ?",
                        (user.id, tenant_id),
                    ).fetchone()
                except Exception:
                    pass
            if not emp:
                return jsonify(ok=True, data=[])
            emp_id = int(emp["id"])
            assign = conn.execute(
                """
                SELECT site_id FROM assignments
                WHERE (employee_id = ? OR employee_user_id = ?)
                  AND status = 'ACTIVE'
                  AND start_date <= ? AND (end_date IS NULL OR end_date = '' OR end_date >= ?)
                ORDER BY start_date DESC LIMIT 1
                """,
                (emp_id, user.id, target_date, target_date),
            ).fetchone()
            if not assign or not assign["site_id"]:
                return jsonify(ok=True, data=[])
            site_id = int(assign["site_id"])

            rows = conn.execute(
                """
                SELECT DISTINCT e.id, e.name, COALESCE(e.employee_number, e.nik) AS nip,
                       ros.id AS roster_id, sh.name AS shift_name, sh.start_time, sh.end_time
                FROM assignments a
                JOIN employees e ON e.id = a.employee_id
                LEFT JOIN employee_rosters ros ON ros.employee_id = e.id AND ros.roster_date = ?
                LEFT JOIN shifts sh ON sh.id = ros.shift_id
                WHERE a.site_id = ? AND a.tenant_id = ? AND a.status = 'ACTIVE'
                  AND a.employee_id != ?
                  AND a.start_date <= ? AND (a.end_date IS NULL OR a.end_date = '' OR a.end_date >= ?)
                  AND (e.is_active = 1)
                ORDER BY e.name ASC
                """,
                (target_date, site_id, tenant_id, emp_id, target_date, target_date),
            ).fetchall()
            colleagues = []
            for r in rows:
                st = r["start_time"] or ""
                et = r["end_time"] or ""
                shift_info = f"{r['shift_name']} ({st} - {et})" if r["shift_name"] else "Belum dijadwalkan"
                colleagues.append({
                    "id": r["id"],
                    "name": r["name"],
                    "nip": r["nip"],
                    "roster_id": r["roster_id"],
                    "shift_info": shift_info,
                    "has_roster": bool(r["roster_id"]),
                })
            return jsonify(ok=True, data=colleagues)
        finally:
            conn.close()

    @bp.route("/api/employee/shift-swap/my-rosters", methods=["GET"])
    def employee_my_rosters():
        user = _user()
        if not user:
            return jsonify(ok=False, message="Unauthorized"), 401
        tenant_id = _tenant_id(user)
        conn = _conn()
        conn.row_factory = sqlite3.Row
        try:
            emp = conn.execute(
                """
                SELECT e.id FROM employees e
                JOIN users u ON lower(u.email) = lower(e.email)
                WHERE u.id = ? AND e.tenant_id = ?
                """,
                (user.id, tenant_id),
            ).fetchone()
            if not emp:
                try:
                    emp = conn.execute(
                        "SELECT id FROM employees WHERE user_id = ? AND tenant_id = ?",
                        (user.id, tenant_id),
                    ).fetchone()
                except Exception:
                    pass
            if not emp:
                return jsonify(ok=True, data=[])
            emp_id = int(emp["id"])
            today = date.today().isoformat()
            two_weeks = (date.today() + timedelta(days=21)).isoformat()
            rows = conn.execute(
                """
                SELECT ros.id, ros.roster_date, ros.shift_id, sh.name AS shift_name,
                       sh.start_time, sh.end_time, sh.is_off_day, ros.locked_at
                FROM employee_rosters ros
                JOIN shifts sh ON sh.id = ros.shift_id
                WHERE ros.employee_id = ? AND ros.tenant_id = ?
                  AND ros.roster_date >= ? AND ros.roster_date <= ?
                  AND (ros.locked_at IS NULL)
                ORDER BY ros.roster_date ASC
                """,
                (emp_id, tenant_id, today, two_weeks),
            ).fetchall()
            rosters = [
                {
                    "id": r["id"],
                    "date": r["roster_date"],
                    "shift_id": r["shift_id"],
                    "shift_name": r["shift_name"],
                    "time": f"{r['start_time']} - {r['end_time']}",
                    "is_off": bool(r["is_off_day"]),
                }
                for r in rows
            ]
            return jsonify(ok=True, data=rosters)
        finally:
            conn.close()

    @bp.route("/api/employee/shift-swap/submit", methods=["POST"])
    def employee_submit():
        user = _user()
        if not user:
            return jsonify(ok=False, message="Unauthorized"), 401
        body = request.get_json(silent=True) or request.form
        requester_date = (body.get("requester_date") or "").strip()
        counterpart_id = int(body.get("counterpart_employee_id") or 0)
        counterpart_date = (body.get("counterpart_date") or requester_date).strip()
        reason = (body.get("reason") or "").strip()

        if not requester_date or not counterpart_id or not reason:
            return jsonify(
                ok=False,
                message="Tanggal dinas, rekan pengganti, dan alasan tukar jaga wajib diisi.",
            ), 400

        tenant_id = _tenant_id(user)
        conn = _conn()
        try:
            result = shift_swap_service.create_swap_request(
                conn,
                tenant_id=tenant_id,
                requester_user_id=user.id,
                requester_date=requester_date,
                counterpart_employee_id=counterpart_id,
                counterpart_date=counterpart_date,
                reason=reason,
            )
            conn.commit()
            return jsonify(ok=True, data=result, message="Pengajuan tukar jaga berhasil dikirim.")
        except ValueError as exc:
            conn.rollback()
            return jsonify(ok=False, message=str(exc)), 400
        except Exception as exc:
            conn.rollback()
            current_app.logger.exception("Error submitting shift swap")
            return jsonify(ok=False, message=f"Gagal mengajukan tukar jaga: {str(exc)}"), 500
        finally:
            conn.close()

    @bp.route("/api/employee/shift-swap/my-requests", methods=["GET"])
    def employee_my_requests():
        user = _user()
        if not user:
            return jsonify(ok=False, message="Unauthorized"), 401
        tenant_id = _tenant_id(user)
        conn = _conn()
        conn.row_factory = sqlite3.Row
        try:
            emp = conn.execute(
                """
                SELECT e.id FROM employees e
                JOIN users u ON lower(u.email) = lower(e.email)
                WHERE u.id = ? AND e.tenant_id = ?
                """,
                (user.id, tenant_id),
            ).fetchone()
            if not emp:
                try:
                    emp = conn.execute(
                        "SELECT id FROM employees WHERE user_id = ? AND tenant_id = ?",
                        (user.id, tenant_id),
                    ).fetchone()
                except Exception:
                    pass
            if not emp:
                return jsonify(ok=True, data=[])
            emp_id = int(emp["id"])
            rows = conn.execute(
                """
                SELECT r.*,
                       e1.name AS requester_name,
                       e2.name AS counterpart_name,
                       sh1.name AS requester_shift_name,
                       sh2.name AS counterpart_shift_name
                FROM shift_swap_requests r
                LEFT JOIN employees e1 ON e1.id = r.requester_employee_id
                LEFT JOIN employees e2 ON e2.id = r.partner_employee_id
                LEFT JOIN employee_rosters ros1 ON ros1.id = r.requester_roster_id
                LEFT JOIN shifts sh1 ON sh1.id = ros1.shift_id
                LEFT JOIN employee_rosters ros2 ON ros2.id = r.partner_roster_id
                LEFT JOIN shifts sh2 ON sh2.id = ros2.shift_id
                WHERE r.tenant_id = ? AND (r.requester_employee_id = ? OR r.partner_employee_id = ?)
                ORDER BY r.id DESC LIMIT 30
                """,
                (tenant_id, emp_id, emp_id),
            ).fetchall()
            data = [dict(r) for r in rows]
            return jsonify(ok=True, data=data)
        finally:
            conn.close()

    return bp
