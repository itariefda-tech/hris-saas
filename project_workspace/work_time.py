"""Project entrypoint adapters; all lifecycle writes remain in canonical handlers."""
import secrets

from flask import abort, current_app, g, has_request_context, jsonify, request, session
from services.work_time_scope import timesheet_is_contained


def context():
    return getattr(g, "project_work_time_context", None) if has_request_context() else None


def scope_kwargs():
    scope = context()
    return {"project_site_id": scope.site_id} if scope else {}


def request_data(owner):
    return getattr(g, "project_work_time_data", None) if context() else owner._get_json()


def resolve(owner, site_id):
    user = owner._current_user()
    scope = owner._resolve_project_workspace_context(user, site_id)
    if "work_time" not in scope.allowed_modules or not scope.permissions.get("manage_policies"):
        abort(403)
    owner._require_hr_or_client_admin(user)
    return scope


def check_scope_values(scope, values):
    for key, expected in (("site_id", scope.site_id), ("project_site_id", scope.site_id),
                          ("client_id", scope.client_id), ("tenant_id", scope.tenant_id)):
        supplied = values.getlist(key) if hasattr(values, "getlist") else [values[key]] if key in values else []
        if any(str(value or "") != str(expected or "") for value in supplied):
            abort(403)


def employee_options(owner, scope, start, end):
    """Dated Assignment cohort, including historical leavers, never global Employees."""
    conn = owner._db_connect()
    try:
        rows = conn.execute(
            """SELECT DISTINCT e.id, COALESCE(NULLIF(e.full_name,''), e.name) AS name, e.email
               FROM employees e JOIN assignments a ON a.employee_id=e.id AND a.tenant_id=e.tenant_id
               WHERE a.tenant_id=? AND a.site_id=? AND upper(a.status) IN ('ACTIVE','ENDED')
                 AND date(a.start_date)<=date(?)
                 AND date(COALESCE(NULLIF(a.end_date,''),'9999-12-31'))>=date(?)
               ORDER BY name, e.id""", (scope.tenant_id, scope.site_id, end, start),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def period(owner, scope, values):
    today = owner._attendance_local_now(scope.site.get("timezone") or "Asia/Jakarta").date().isoformat()
    _, default_start, default_end = owner._project_workspace_month_bounds(values.get("period"), today=today)
    start = owner._normalize_date_input(values.get("period_start")) or default_start
    end = owner._normalize_date_input(values.get("period_end")) or default_end
    if (any(values.get(key) and not owner._normalize_date_input(values.get(key))
            for key in ("period_start", "period_end")) or end < start):
        abort(400, description="Periode Work Time tidak valid.")
    return start, end


def resource(owner, scope, table, resource_id):
    try:
        resource_id = int(resource_id)
        if not 0 < resource_id <= 9223372036854775807:
            raise ValueError()
    except (ValueError, TypeError):
        abort(400)
    conn = owner._db_connect()
    try:
        # Table names below are an internal allowlist, never request values.
        if table == "evidence":
            row = conn.execute(
                """SELECT e.tenant_id, c.site_id FROM overtime_coverage_extra_duty_evidence e
                   JOIN duty_coverage_cases c ON c.id=e.coverage_case_id AND c.tenant_id=e.tenant_id
                   WHERE e.id=?""", (resource_id,),
            ).fetchone()
        elif table in {"timesheets", "overtime_requests", "overtime_policies"}:
            row = conn.execute(f"SELECT * FROM {table} WHERE id=?", (resource_id,)).fetchone()
        else:
            raise ValueError("Unknown Project Work Time resource")
        if not row or int(row["tenant_id"] or 0) != scope.tenant_id or int(row["site_id"] or 0) != scope.site_id:
            abort(404)
        if table == "timesheets":
            if not timesheet_is_contained(conn, resource_id, scope.site_id):
                abort(409, description="Periode lintas Project harus ditangani melalui Work Time global.")
        elif table == "overtime_requests":
            resource(owner, scope, "timesheets", row["timesheet_id"])
        return dict(row)
    finally:
        conn.close()


def register(app, owner):
    # Explicit aliases preserve canonical HTTP methods, permissions, routing, and writers.
    endpoints = (
        ("timesheet_generate", "/timesheets/generate", ("POST",)),
        ("timesheet_generate_cohort", "/timesheets/generate-cohort", ("POST",)),
        ("timesheet_bulk_transition", "/timesheets/bulk-transition", ("POST",)),
        ("timesheet_list", "/timesheets", ("GET",)),
        ("timesheet_detail", "/timesheets/<int:timesheet_id>", ("GET",)),
        ("timesheet_export_csv", "/timesheets/<int:timesheet_id>/export.csv", ("GET",)),
        ("timesheet_submit", "/timesheets/<int:timesheet_id>/submit", ("POST",)),
        ("timesheet_reopen", "/timesheets/<int:timesheet_id>/reopen", ("POST",)),
        ("timesheet_approval", "/timesheets/<int:timesheet_id>/<action>", ("POST",)),
        ("overtime_policy_create", "/overtime/policies", ("GET", "POST")),
        ("overtime_policy_simulate", "/overtime/policies/simulate", ("GET",)),
        ("overtime_authorization_list", "/overtime/authorizations", ("GET",)),
        ("overtime_coverage_policy_collection", "/overtime/coverage-policies", ("GET", "POST")),
        ("overtime_coverage_evidence_list", "/overtime/coverage-evidence", ("GET",)),
        ("overtime_coverage_evidence_export", "/overtime/coverage-evidence/export.csv", ("GET",)),
        ("overtime_coverage_candidate_create", "/overtime/coverage-candidates", ("POST",)),
        ("overtime_request_list", "/overtime/requests", ("GET",)),
        ("overtime_request_create", "/overtime/requests", ("POST",)),
        ("overtime_request_detail", "/overtime/requests/<int:request_id>", ("GET",)),
        ("overtime_request_transition", "/overtime/requests/<int:request_id>/<action>", ("POST",)),
        ("overtime_period_detail", "/overtime/periods/<int:timesheet_id>", ("GET",)),
        ("overtime_period_transition", "/overtime/periods/<int:timesheet_id>/<action>", ("POST",)),
        ("overtime_period_bulk_transition", "/overtime/periods/bulk-transition", ("POST",)),
        ("work_time_exception_list", "/work-time/exceptions", ("GET",)),
        ("work_time_reconciliation_list", "/work-time/reconciliation", ("GET",)),
        ("work_time_reconciliation_export", "/work-time/reconciliation/export.csv", ("GET",)),
    )

    def adapter(endpoint):
        def handle(project_site_id, **kwargs):
            scope = resolve(owner, project_site_id)
            check_scope_values(scope, request.args)
            data = owner._get_json()
            if not isinstance(data, dict):
                abort(400)
            check_scope_values(scope, data)
            if request.method == "POST":
                token = session.get("csrf_token")
                supplied = request.headers.get("X-CSRF-Token") or request.headers.get("X-CSRFToken") or ""
                if not token or not secrets.compare_digest(str(token), supplied):
                    abort(403)
            if endpoint.startswith("work_time_reconciliation") and not scope.permissions.get("view_payroll"):
                abort(403)
            timesheet_id = kwargs.get("timesheet_id") or data.get("timesheet_id") or request.args.get("timesheet_id")
            if timesheet_id:
                resource(owner, scope, "timesheets", timesheet_id)
            if isinstance(data.get("timesheet_ids"), list):
                for tid in data.get("timesheet_ids"):
                    resource(owner, scope, "timesheets", tid)
            if kwargs.get("request_id"):
                resource(owner, scope, "overtime_requests", kwargs["request_id"])
            if data.get("evidence_id"):
                resource(owner, scope, "evidence", data["evidence_id"])
            if data.get("overtime_policy_id"):
                resource(owner, scope, "overtime_policies", data["overtime_policy_id"])
            if endpoint == "timesheet_generate":
                start, end = period(owner, scope, data)
                eligible = {item["id"] for item in employee_options(owner, scope, start, end)}
                try:
                    employee_id = int(data.get("employee_id") or 0)
                except (ValueError, TypeError):
                    abort(400)
                if employee_id not in eligible:
                    abort(404)
            g.project_work_time_context = scope
            g.project_work_time_data = {**data, "tenant_id": scope.tenant_id,
                                       "client_id": scope.client_id, "site_id": scope.site_id}
            try:
                response = current_app.make_response(current_app.view_functions[endpoint](**kwargs))
                response.headers["Cache-Control"] = "no-store"
                return response
            finally:
                g.pop("project_work_time_context", None)
                g.pop("project_work_time_data", None)
        return handle

    for endpoint, suffix, methods in endpoints:
        app.add_url_rule("/api/projects/<int:project_site_id>" + suffix,
                         endpoint="project_work_time_" + endpoint,
                         view_func=adapter(endpoint), methods=list(methods))

    @app.get("/api/projects/<int:project_site_id>/work-time/employees")
    def project_work_time_employees(project_site_id):
        scope = resolve(owner, project_site_id)
        check_scope_values(scope, request.args)
        start, end = period(owner, scope, request.args)
        response = jsonify(ok=True, data=employee_options(owner, scope, start, end))
        response.headers["Cache-Control"] = "no-store"
        return response
