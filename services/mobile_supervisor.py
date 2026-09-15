"""Bearer-only Mobile Supervisor projection over canonical Approval Routing."""
from __future__ import annotations

from flask import request

from services.approval_routing import (
    ApprovalRoutingError,
    DirectLeaveSupervisorApprovalAdapter,
    DutyCoveragePlannedApprovalAdapter,
    SupervisorApprovalInbox,
)


def register_supervisor_routes(bp, h):
    def runtime():
        identity, _, denied = h._mobile_bearer_identity()
        if denied is not None:
            return None, denied
        user, _employee, tenant_id = identity
        if user.role != "supervisor":
            return None, h._mobile_error("FORBIDDEN", "Fitur ini khusus Supervisor.", 403)
        if not h._bool_setting(h.current_app.config.get(h.APPROVAL_ROUTING_ENABLED_CONFIG), False):
            return None, h._mobile_error("SUPERVISOR_APPROVALS_DISABLED", "Persetujuan Supervisor belum diaktifkan.", 404)
        permission_keys = {
            key for key in (
                "approval.workspace.view", "approval.routine.decide",
                "leave.approve", "duty_coverage.approve",
            ) if h._tenant_user_has_permission(user, key)
        }
        if not {"approval.workspace.view", "approval.routine.decide"} <= permission_keys:
            return None, h._mobile_error("FORBIDDEN", "Izin Workspace Persetujuan belum lengkap.", 403)
        if not permission_keys & {"leave.approve", "duty_coverage.approve"}:
            return None, h._mobile_error("FORBIDDEN", "Tipe persetujuan Supervisor belum diizinkan.", 403)
        conn = h._db_connect()
        actor = {"user_id": int(user.id), "tenant_id": int(tenant_id), "role": user.role, "permissions": permission_keys}
        inbox = SupervisorApprovalInbox(conn, int(tenant_id), feature_enabled=True)
        adapters = {
            "leave_absence": DirectLeaveSupervisorApprovalAdapter(conn, int(tenant_id), feature_enabled=True),
            "duty_coverage_planned": DutyCoveragePlannedApprovalAdapter(
                conn, int(tenant_id), feature_enabled=True,
                identity_secret=str(h.current_app.secret_key or ""),
            ),
        }
        return (inbox, adapters, actor), None

    def failure(error):
        if isinstance(error, ApprovalRoutingError):
            return h._mobile_error(error.code.upper(), error.message, error.http_status,
                                   retryable=error.http_status >= 500)
        return h._mobile_error("SUPERVISOR_APPROVAL_FAILED", "Permintaan persetujuan gagal.", 500, retryable=True)

    @bp.get("/supervisor/approvals/summary")
    def mobile_supervisor_summary():
        value, denied = runtime()
        if denied is not None:
            return denied
        inbox, _adapters, actor = value
        try:
            return h._mobile_success(inbox.summary_for_supervisor(actor=actor))
        except Exception as error:
            return failure(error)
        finally:
            inbox.conn.close()

    @bp.get("/supervisor/approvals/history")
    def mobile_supervisor_history():
        value, denied = runtime()
        if denied is not None:
            return denied
        inbox, _adapters, actor = value
        try:
            return h._mobile_success(inbox.history_for_supervisor(
                actor=actor, limit=request.args.get("limit") or 25,
                offset=request.args.get("offset") or 0,
            ))
        except Exception as error:
            return failure(error)
        finally:
            inbox.conn.close()

    @bp.get("/supervisor/approvals")
    def mobile_supervisor_list():
        value, denied = runtime()
        if denied is not None:
            return denied
        inbox, _adapters, actor = value
        try:
            return h._mobile_success(inbox.list_for_supervisor(
                actor=actor, approval_type=request.args.get("approval_type"),
                routing_status=request.args.get("routing_status"),
                sla_state=request.args.get("sla_state"), limit=request.args.get("limit") or 50,
                offset=request.args.get("offset") or 0,
            ))
        except Exception as error:
            return failure(error)
        finally:
            inbox.conn.close()

    @bp.get("/supervisor/approvals/<task_key>")
    def mobile_supervisor_detail(task_key):
        value, denied = runtime()
        if denied is not None:
            return denied
        inbox, _adapters, actor = value
        try:
            return h._mobile_success(inbox.detail_for_supervisor(task_key, actor=actor))
        except Exception as error:
            return failure(error)
        finally:
            inbox.conn.close()

    @bp.post("/supervisor/approvals/<task_key>/decision")
    def mobile_supervisor_decision(task_key):
        value, denied = runtime()
        if denied is not None:
            return denied
        inbox, adapters, actor = value
        try:
            payload = request.get_json(silent=True)
            if not isinstance(payload, dict):
                return h._mobile_error("VALIDATION_FAILED", "Body JSON object diperlukan.", 422)
            task = inbox.detail_for_supervisor(task_key, actor=actor)
            result = adapters[task["approval_type"]].decide(
                task_key, decision=str(payload.get("decision") or ""),
                expected_routing_revision=payload.get("expected_routing_revision"),
                expected_domain_revision=payload.get("expected_domain_revision"),
                request_key=str(payload.get("request_key") or ""),
                reason_code=payload.get("reason_code"), note=payload.get("note"), actor=actor,
            )
            inbox.conn.commit()
            return h._mobile_success(result)
        except Exception as error:
            inbox.conn.rollback()
            return failure(error)
        finally:
            inbox.conn.close()
