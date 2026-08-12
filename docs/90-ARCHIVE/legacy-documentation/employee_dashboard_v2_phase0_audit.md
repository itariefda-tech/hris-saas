---
title: "Employee Dashboard V2 Phase 0 Audit"
document_type: archive
status: ARCHIVED
superseded_by: docs/05-MODULES/employee.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Employee Dashboard V2 Phase 0 Audit

Tanggal: 2026-05-13
Status: implemented foundation for Phase 0-9, with Attendance Action stabilization tracked.

## Capability Decision

Capability key production:

```text
employee_dashboard_enterprise
```

Implementation:

- Constant: `ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE`.
- Client add-on option: `Employee Dashboard Enterprise`.
- Helper: `_employee_dashboard_enterprise_enabled(user, client_id=None)`.
- Standard fallback remains `/dashboard/pegawai`.
- Enterprise production route is `/dashboard/pegawai-enterprise`.
- Preview/internal routes:
  - `/dashboard/pegawai?v=2`
  - `/dashboard/pegawai-v2`

## Login Redirect Flow

Employee login now resolves the experience after auth:

```text
employee with employee_dashboard_enterprise -> /dashboard/pegawai-enterprise
employee without capability -> /dashboard/pegawai
```

Client and admin redirects are unchanged.

## Existing Route Inventory

Routes retained:

- `/dashboard/pegawai`: Employee Standard V1.
- `/api/attendance/checkin`: shared attendance check-in action.
- `/api/attendance/checkout`: shared attendance check-out action.
- `/api/attendance/today`: shared personal attendance feed.
- `/api/attendance/summary`: shared personal attendance summary.
- `/api/leave/request`: shared leave/permission action.
- `/api/leave/my`: shared leave history.
- `/api/patrol/status`: shared Guard Tour status.
- `/api/patrol/start`: shared Guard Tour start.
- `/api/patrol/scan`: shared checkpoint scan.
- `/api/patrol_ops/create`: shared patrol ops, incident, handover, and emergency action.
- `/api/patrol_ops/timeline`: shared patrol ops timeline.

Routes added:

- `/dashboard/pegawai-enterprise`: production Employee Enterprise V2 route.
- `/api/employee/dashboard-v2`: read-only aggregator/presentation payload.
- `/dashboard/pegawai-enterprise/attendance`: Attendance Action MASUK/PULANG route.
- `/dashboard/pegawai-enterprise/attendance/check`: compatibility alias for Attendance Action.
- `/dashboard/pegawai-enterprise/attendance/selfie`: live selfie capture route inside Attendance group.
- `/dashboard/pegawai-enterprise/attendance/selfie-bank`: selfie evidence bank route.
- `/dashboard/pegawai-enterprise/attendance/permission`: employee permission route using shared leave API.
- `/dashboard/pegawai-enterprise/attendance/report`: personal attendance report route.
- `/dashboard/pegawai-enterprise/ai`: legacy AI route, redirect kompatibilitas ke Profile Archive.
- `/dashboard/pegawai-enterprise/ai/investigation`: legacy AI Investigation route, redirect kompatibilitas ke Profile Archive.
- `/dashboard/pegawai-enterprise/personal`: Profile Archive route.
- `/dashboard/pegawai-enterprise/personal/documents`: Document Vault route.
- `/dashboard/pegawai-enterprise/personal/hr`: HR Service route.
- `/dashboard/pegawai-enterprise/personal/payroll`: Payroll & Employment route.
- `/dashboard/pegawai-enterprise/personal/settings`: System Settings route.

## V1 Template And JS Audit

Files audited:

- `templates/dashboard/employee.html`
- `static/js/dashboard_employee_mobile.js`
- Route function: `dashboard_employee`

Important V1 element IDs used by JS:

```text
btnCheckin
btnCheckout
attendanceModeChips
btnScan
checkinStatus
checkoutStatus
leaveSheet
leaveType
leaveFrom
leaveTo
leaveReason
leaveAttachment
btnLeave
leaveStory
attendanceSummaryTitle
attendanceSummaryMeta
patrolRouteLabel
patrolStatusBadge
patrolProgressText
patrolProgressPercent
patrolProgressBar
patrolNextCheckpoint
btnPatrolStart
btnPatrolScan
btnPatrolSubmit
patrolCheckpointList
patrolHistoryList
patrolOpsForm
patrolOpsCategory
patrolOpsEventType
patrolOpsNote
patrolOpsPhoto
btnPatrolOpsSubmit
patrolOpsTimeline
btnPatrolOpsEmergency
employeeChatRoleSelect
```

Decision: V2 does not reuse these IDs in the home shell. V1 JS remains scoped to V1 and is not loaded by V2.

## V1 To V2 Mapping

Kept on home:

- Guard profile summary.
- Duty status.
- Security KPI.
- SOS entry point.
- Quick navigation to core modules.

Moved to dedicated pages in later phases:

- Check-in/check-out controls.
- Selfie and QR camera flows.
- Leave form.
- Attendance detail report.
- Patrol checkpoint scanner.
- Patrol Ops forms for gate log, incident, handover, and notes.
- Communication detail.
- Payroll/profile/archive/settings detail.

Combined as dashboard summary:

- Attendance today becomes `Kehadiran` and `Jam Dinas` KPI.
- Guard Tour status becomes `Patroli Hari Ini` KPI.
- Patrol Ops incident/emergency becomes `Laporan Kejadian`, `Alert Aktif`, and `SOS` KPI.
- Leave/report/history become facility links and summary data, not home forms.

## Backend Rule

V2 endpoint `/api/employee/dashboard-v2` is presentation-only. It reads and summarizes shared attendance, leave, patrol, patrol ops, communication, payroll, and capability helpers. It does not replace check-in, checkout, leave, patrol, or emergency business logic.
