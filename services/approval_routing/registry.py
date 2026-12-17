from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType


ROUTE_STEPS = MappingProxyType(
    {
        "legacy_current": (),
        "admin_direct": ("ADMIN",),
        "supervisor_primary": ("SUPERVISOR",),
        "supervisor_then_admin": ("SUPERVISOR", "ADMIN"),
        "coordinator_primary": ("COORDINATOR",),
        "coordinator_or_admin": ("COORDINATOR",),
        "coordinator_then_supervisor": ("COORDINATOR", "SUPERVISOR"),
        "coordinator_then_admin": ("COORDINATOR", "ADMIN"),
        "coordinator_then_supervisor_then_admin": (
            "COORDINATOR",
            "SUPERVISOR",
            "ADMIN",
        ),
    }
)

SCOPE_TYPES = frozenset({"SITE", "CLIENT", "TENANT"})
POLICY_STATUSES = frozenset({"DRAFT", "ACTIVE", "INACTIVE", "EXPIRED"})
ASSIGNMENT_STATUSES = frozenset({"ACTIVE", "ENDED", "EXPIRED", "REVOKED"})
INSTANCE_STATUSES = frozenset(
    {"ACTIVE", "BLOCKED", "COMPLETED", "CANCELLED", "INVALIDATED"}
)
STEP_STATUSES = frozenset(
    {"WAITING", "PENDING", "APPROVED", "REJECTED", "CANCELLED", "INVALIDATED"}
)

APPROVAL_EVENT_TYPES = frozenset(
    {
        "approval.policy.resolved",
        "approval.instance.created",
        "approval.instance.blocked",
        "approval.instance.completed",
        "approval.instance.cancelled",
        "approval.instance.invalidated",
        "approval.step.assigned",
        "approval.step.approved",
        "approval.step.rejected",
        "approval.step.invalidated",
        "approval.assignment.reassigned",
        "approval.delegation.started",
        "approval.delegation.ended",
        "approval.sla.reminder_due",
        "approval.sla.escalated",
        "approval.takeover.completed",
        "approval.access.denied",
        "approval.consistency.mismatch_detected",
    }
)

APPROVAL_PERMISSION_LABELS = MappingProxyType(
    {
        "approval.workspace.view": "Approval: Supervisor Workspace",
        "approval.routine.decide": "Approval: Keputusan Rutin",
        "approval.delegation.manage_own": "Approval: Delegasi Sendiri",
        "approval.routing.manage": "Approval: Kelola Routing",
        "approval.takeover": "Approval: Takeover",
        "leave.approve": "Leave: Approve",
        "attendance.regularization.approve": "Attendance: Approve Koreksi",
        "attendance.manual.approve": "Attendance: Approve Manual Legacy",
        "timesheet.approve": "Timesheet: Approve",
        "overtime.approve": "Overtime: Approve",
        "overtime.period.control": "Overtime: Kontrol Periode",
        "payroll.approve": "Payroll: Final Approve",
        "patrol.guard_tour_setup.approve": "Patrol: Approve Setup Guard Tour",
    }
)


@dataclass(frozen=True)
class ApprovalTypeSpec:
    approval_type: str
    disposition: str
    owner: str
    adapter_key: str
    domain_table: str
    actionable_statuses: tuple[str, ...]
    ui_label: str
    allowed_routes: tuple[str, ...]
    decision_permission: str
    module_key: str
    redaction_policy: str = "standard"
    policy_eligible: bool = True


def _spec(
    approval_type: str,
    disposition: str,
    owner: str,
    adapter_key: str,
    domain_table: str,
    actionable_statuses: tuple[str, ...],
    ui_label: str,
    allowed_routes: tuple[str, ...],
    decision_permission: str,
    module_key: str,
    *,
    redaction_policy: str = "standard",
    policy_eligible: bool = True,
) -> ApprovalTypeSpec:
    return ApprovalTypeSpec(
        approval_type=approval_type,
        disposition=disposition,
        owner=owner,
        adapter_key=adapter_key,
        domain_table=domain_table,
        actionable_statuses=actionable_statuses,
        ui_label=ui_label,
        allowed_routes=allowed_routes,
        decision_permission=decision_permission,
        module_key=module_key,
        redaction_policy=redaction_policy,
        policy_eligible=policy_eligible,
    )


APPROVAL_TYPE_REGISTRY = MappingProxyType(
    {
        "payroll_compensation_rate": _spec(
            "payroll_compensation_rate", "high_risk_initial_adapter", "payroll",
            "CompensationRateApprovalAdapter", "payroll_compensation_revisions",
            ("PENDING_APPROVAL",), "Rate Kompensasi", ("admin_direct",),
            "approve_requests", "payroll", redaction_policy="restricted",
        ),
        "payroll_compensation_exception": _spec(
            "payroll_compensation_exception", "high_risk_initial_adapter", "payroll",
            "CompensationExceptionApprovalAdapter", "payroll_compensation_revisions",
            ("PENDING_APPROVAL",), "Exception Kompensasi", ("admin_direct",),
            "approve_requests", "payroll", redaction_policy="restricted",
        ),
        "leave_absence": _spec(
            "leave_absence",
            "routine",
            "leave",
            "LeaveAbsenceApprovalAdapter",
            "leave_requests",
            ("pending",),
            "Izin & Cuti",
            (
                "admin_direct",
                "supervisor_primary",
                "supervisor_then_admin",
                "coordinator_primary",
                "coordinator_or_admin",
                "coordinator_then_supervisor",
                "coordinator_then_admin",
                "coordinator_then_supervisor_then_admin",
            ),
            "leave.approve",
            "leave",
        ),
        "attendance_regularization": _spec(
            "attendance_regularization",
            "routine",
            "attendance",
            "AttendanceRegularizationApprovalAdapter",
            "attendance_correction_requests",
            ("PENDING",),
            "Koreksi Kehadiran",
            ("admin_direct",),
            "attendance.regularization.approve",
            "attendance",
        ),
        "attendance_manual_legacy": _spec(
            "attendance_manual_legacy",
            "compatibility_only",
            "attendance",
            "AttendanceManualLegacyApprovalAdapter",
            "manual_attendance_requests",
            ("pending",),
            "Kehadiran Manual (Legacy)",
            ("legacy_current",),
            "attendance.manual.approve",
            "attendance",
            policy_eligible=False,
        ),
        "timesheet_period": _spec(
            "timesheet_period",
            "high_risk_initial_adapter",
            "timesheet",
            "TimesheetPeriodApprovalAdapter",
            "timesheets",
            ("submitted",),
            "Timesheet",
            ("admin_direct",),
            "timesheet.approve",
            "attendance",
        ),
        "overtime_request": _spec(
            "overtime_request",
            "routine_or_high_risk",
            "overtime",
            "OvertimeRequestApprovalAdapter",
            "overtime_requests",
            ("submitted",),
            "Lembur",
            ("admin_direct", "supervisor_primary", "supervisor_then_admin"),
            "overtime.approve",
            "attendance",
        ),
        "overtime_authorization": _spec(
            "overtime_authorization",
            "routine_or_high_risk",
            "overtime",
            "OvertimeAuthorizationApprovalAdapter",
            "overtime_authorizations",
            ("submitted",),
            "Otorisasi Lembur",
            ("admin_direct", "supervisor_primary", "supervisor_then_admin"),
            "overtime.approve",
            "attendance",
        ),
        "overtime_period_control": _spec(
            "overtime_period_control",
            "final_control",
            "overtime",
            "OvertimePeriodControlAdapter",
            "overtime_period_locks",
            ("open", "locked"),
            "Kunci Periode Lembur",
            ("admin_direct",),
            "overtime.period.control",
            "attendance",
        ),
        "duty_coverage_planned": _spec(
            "duty_coverage_planned",
            "routine",
            "duty_coverage",
            "DutyCoveragePlannedApprovalAdapter",
            "duty_coverage_cases",
            ("PENDING_APPROVAL",),
            "Penggantian",
            (
                "admin_direct",
                "supervisor_primary",
                "supervisor_then_admin",
                "coordinator_then_supervisor",
                "coordinator_then_admin",
                "coordinator_then_supervisor_then_admin",
            ),
            "duty_coverage.approve",
            "scheduling",
        ),
        "shift_swap": _spec(
            "shift_swap",
            "routine",
            "roster",
            "ShiftSwapApprovalAdapter",
            "shift_swap_requests",
            ("PENDING_APPROVAL",),
            "Tukar Jaga",
            ("coordinator_or_admin", "admin_direct"),
            "approval.routine.decide",
            "scheduling",
        ),
        "employee_movement": _spec(
            "employee_movement",
            "high_risk",
            "employee",
            "EmployeeMovementApprovalAdapter",
            "employee_movement_requests",
            ("PENDING_APPROVAL",),
            "Perubahan Karyawan",
            ("admin_direct", "supervisor_then_admin"),
            "employee_movement.approve",
            "employee_management",
        ),
        "employee_rehire": _spec(
            "employee_rehire",
            "high_risk",
            "employee",
            "EmployeeRehireApprovalAdapter",
            "employee_movement_requests",
            ("PENDING_APPROVAL",),
            "Rehire",
            ("admin_direct", "supervisor_then_admin"),
            "employee_movement.approve",
            "employee_management",
        ),
        "payroll_final": _spec(
            "payroll_final",
            "non_delegable_supervisor_v1",
            "payroll",
            "PayrollFinalApprovalAdapter",
            "payroll",
            ("draft",),
            "Finalisasi Payroll",
            ("admin_direct",),
            "payroll.approve",
            "payroll",
            redaction_policy="restricted",
        ),
        "guard_tour_setup": _spec(
            "guard_tour_setup",
            "compatibility_blocked",
            "patrol",
            "GuardTourSetupApprovalAdapter",
            "leave_requests",
            ("pending",),
            "Setup Guard Tour",
            ("legacy_current",),
            "patrol.guard_tour_setup.approve",
            "patrol_ops",
            policy_eligible=False,
        ),
    }
)

RESERVED_APPROVAL_TYPES = MappingProxyType(
    {
        "tenant_registration": "platform_non_delegable",
        "duty_coverage_emergency_review": "domain_emergency_control",
        "attendance_forensic_review": "operational_review",
        "ai_alert_review": "operational_review",
        "payroll_work_plan_review_retired": "retired_tombstone",
    }
)


def validate_registry() -> None:
    adapter_keys: set[str] = set()
    for key, spec in APPROVAL_TYPE_REGISTRY.items():
        if key != spec.approval_type:
            raise RuntimeError(f"approval registry key mismatch: {key}")
        if spec.adapter_key in adapter_keys:
            raise RuntimeError(f"duplicate approval adapter key: {spec.adapter_key}")
        adapter_keys.add(spec.adapter_key)
        if not spec.owner or not spec.domain_table or not spec.actionable_statuses:
            raise RuntimeError(f"incomplete approval type: {key}")
        if spec.decision_permission != "approve_requests" and spec.decision_permission not in APPROVAL_PERMISSION_LABELS and not spec.decision_permission.startswith(
            ("duty_coverage.", "employee_movement.")
        ):
            raise RuntimeError(f"unregistered approval permission: {key}")
        if not spec.allowed_routes or any(route not in ROUTE_STEPS for route in spec.allowed_routes):
            raise RuntimeError(f"invalid approval route: {key}")
        if spec.policy_eligible and spec.allowed_routes == ("legacy_current",):
            raise RuntimeError(f"legacy-only type marked policy eligible: {key}")
    if set(APPROVAL_TYPE_REGISTRY) & set(RESERVED_APPROVAL_TYPES):
        raise RuntimeError("active and reserved approval type collision")


validate_registry()
