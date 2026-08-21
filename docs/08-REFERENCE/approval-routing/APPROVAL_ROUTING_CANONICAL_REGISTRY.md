---
title: Approval Routing Canonical Registry
document_type: reference
status: ACTIVE
module: saas-platform
concern: approval-routing-delegation
owner: platform
last_verified: 2026-08-17
verified_against_commit: 0b28a4e
supersedes: []
code_references:
  - app.py
  - services/employee/core_service.py
  - services/duty_coverage.py
  - docs/04-DECISIONS/ADR-001-tenant-scoped-saas-authority.md
  - docs/04-DECISIONS/ADR-005-attendance-payroll-authority.md
  - docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_PHASE0_RUNTIME_AUDIT.md
  - docs/06-EXECUTION/active-roadmaps/approval-routing-delegation.md
  - docs/06-EXECUTION/active-roadmaps/duty-coverage-layered-approval.md
---

# Approval Routing Canonical Registry

Tanggal contract freeze: 2026-08-17

Baseline commit: `0b28a4e`

Status: **PHASE 1 COMPLETE — CONTRACT ONLY, NOT A RUNTIME REGISTRY**

## 1. Tujuan dan Authority

Dokumen ini adalah registry nama tunggal untuk Approval Routing. Ia menetapkan
identifier yang kelak menjadi constant machine-readable, tetapi tidak mengambil
alih state, validation, table, event, atau side effect owner domain.

Aturan:

- satu semantic hanya mempunyai satu nama canonical;
- nama UI berbahasa Indonesia tidak menjadi identifier API/schema;
- `approval_type`, route, scope, permission, event, endpoint, dan selector tidak
  boleh dibuat ulang di adapter/domain;
- semua identifier lower snake case, kecuali event memakai lower dot notation dan
  persisted status memakai uppercase;
- generic `approve_requests` hanya compatibility input dan bukan permission final;
- registry runtime tunggal baru dibuat pada Phase 2; dokumen/JSON/constant paralel
  dilarang.

## 2. Canonical Route Keys

Hanya tujuh nilai berikut yang valid:

| Route key | Step sequence | Penggunaan |
| --- | --- | --- |
| `legacy_current` | owner domain existing | Request existing, feature off, atau approval type belum dimigrasikan |
| `admin_direct` | `ADMIN` | Keputusan Admin/non-delegable tenant control |
| `supervisor_primary` | `SUPERVISOR` | Approval rutin default setelah opt-in |
| `supervisor_then_admin` | `SUPERVISOR -> ADMIN` | High-risk dengan final Admin |
| `coordinator_then_supervisor` | `COORDINATOR -> SUPERVISOR` | Kontrol lapangan lalu routine Supervisor |
| `coordinator_then_admin` | `COORDINATOR -> ADMIN` | Coordinator + compatibility direct Admin |
| `coordinator_then_supervisor_then_admin` | `COORDINATOR -> SUPERVISOR -> ADMIN` | Kontrol lapangan dan final high-risk Admin |

Tidak ada alias `direct`, `supervisor_only`, `head_then_supervisor`, `layered`, atau
nama route lain. `legacy_current` bukan fallback bila policy aktif gagal resolve.

## 3. Canonical Scope

Persisted `scope_type` hanya:

```text
SITE -> CLIENT -> TENANT -> legacy_current
```

Nilai uppercase adalah `SITE`, `CLIENT`, dan `TENANT`. Runtime lama memakai sejumlah
field `branch_id`, tetapi Organization/Assignment canonical saat ini membuktikan
Client dan Site, bukan entity Branch terpisah. Adapter boleh membaca `branch_id`
sebagai compatibility alias menuju canonical `site_id`; policy, assignment,
snapshot, endpoint, dan event baru tidak boleh menyimpan `BRANCH`.

UI tenant boleh menampilkan label “Branch/Cabang”, tetapi request/response tetap
memakai `site_id` dan `scope_type=SITE`. Scope selalu di-resolve dari resource domain,
bukan dari payload decision.

## 4. Approval Type Registry

### 4.1 Routable dan tenant-admin control

| `approval_type` | Disposition | Owner/adapter | Domain table dan actionable state | UI label | Default route | Decision permission |
| --- | --- | --- | --- | --- | --- | --- |
| `leave_absence` | V1 routine | Leave / `LeaveAbsenceApprovalAdapter` | `leave_requests`; `pending`; wajib mengecualikan `guard_tour_setup` | Izin & Cuti | `supervisor_primary` | `leave.approve` |
| `attendance_regularization` | V1 routine, local adapter Phase 7 | Attendance / `AttendanceRegularizationApprovalAdapter` | `attendance_correction_requests`; `PENDING` | Koreksi Kehadiran | `admin_direct` (initial opt-in) | `attendance.regularization.approve` |
| `attendance_manual_legacy` | compatibility-only, tidak boleh opt-in policy baru | Attendance / `AttendanceManualLegacyApprovalAdapter` | `manual_attendance_requests`; `pending` | Kehadiran Manual (Legacy) | `legacy_current` | `attendance.manual.approve` setelah compatibility migration |
| `timesheet_period` | V1 high-risk, local adapter Phase 7 | Timesheet / `TimesheetPeriodApprovalAdapter` | `timesheets`; `submitted` | Timesheet | `admin_direct` (initial opt-in) | `timesheet.approve` |
| `overtime_request` | V1 routine/high-risk by rule | Overtime / `OvertimeRequestApprovalAdapter` | `overtime_requests`; `submitted` | Lembur | `supervisor_primary` atau `supervisor_then_admin` dari risk rule | `overtime.approve` |
| `overtime_period_control` | final tenant control, bukan pilot awal | Overtime / `OvertimePeriodControlAdapter` | `overtime_period_locks`; unlocked/locked sesuai command | Kunci Periode Lembur | `admin_direct` | `overtime.period.control` |
| `duty_coverage_planned` | V1 routine | Duty Coverage / `DutyCoveragePlannedApprovalAdapter` | `duty_coverage_cases`; `PENDING_APPROVAL`; planned mode only | Penggantian | `supervisor_primary`, coordinator variants, atau high-risk route | existing `duty_coverage.approve` |
| `employee_movement` | V1 high-risk | Employee/Assignment workflow / `EmployeeMovementApprovalAdapter` | `employee_movement_requests`; `PENDING_APPROVAL`; non-Rehire | Perubahan Karyawan | `supervisor_then_admin` | existing `employee_movement.approve` |
| `employee_rehire` | V1 high-risk | Employee/Assignment workflow / `EmployeeRehireApprovalAdapter` | `employee_movement_requests`; `PENDING_APPROVAL`; `movement_type=REHIRE` | Rehire | `supervisor_then_admin` | existing family permission `employee_movement.approve` |
| `payroll_final` | non-delegable to Supervisor V1 | Payroll / `PayrollFinalApprovalAdapter` | `payroll`; `draft`; canonical authority required | Finalisasi Payroll | `admin_direct` | `payroll.approve` |
| `guard_tour_setup` | compatibility-blocked sampai dipisahkan dari Leave | Patrol / future `GuardTourSetupApprovalAdapter` | legacy row `leave_requests`; `pending` | Setup Guard Tour | `legacy_current` | future `patrol.guard_tour_setup.approve` |

Sharing `employee_movement_requests` dan `employee_movement.approve` oleh Movement dan
Rehire adalah family contract existing yang disengaja, bukan owner/permission
duplikat. Kedua adapter tetap memfilter subtype dan tidak saling membaca row.

### 4.2 Explicitly excluded atau retired

| Reserved identifier | Disposition | Alasan |
| --- | --- | --- |
| `tenant_registration` | platform non-delegable | Provision tenant hanya Platform Owner dan tidak mempunyai tenant routing instance |
| `duty_coverage_emergency_review` | domain emergency control | Tetap memakai flow dan permission Duty Coverage existing, bukan routine inbox V1 |
| `attendance_forensic_review` | operational review | Review fraud/flag bukan approval request Employee |
| `ai_alert_review` | operational review | Review alert bukan domain approval |
| `payroll_work_plan_review_retired` | tombstone; tidak boleh dipakai ulang | Runtime helper sudah retired; endpoint existing harus ditangani melalui deprecation work |

Reserved identifier mencegah developer menghidupkan kembali semantic lama dengan
nama yang tampak baru.

## 5. Permission Registry

### 5.1 Cross-domain capabilities

| Permission | Actor | Contract |
| --- | --- | --- |
| `approval.workspace.view` | Supervisor | Membuka shell/list/detail sesuai assigned task; tidak memberi hak decision |
| `approval.routine.decide` | Supervisor | Capability umum decision; tetap wajib domain permission + assignment + scope |
| `approval.delegation.manage_own` | Supervisor | Delegasi task miliknya sesuai policy/effective period |
| `approval.routing.manage` | Admin | Policy dan approver assignment configuration |
| `approval.takeover` | Admin tertentu | Takeover beralasan dan audited; tidak melewati domain validation |

### 5.2 Domain decision capabilities

Canonical new keys adalah `leave.approve`, `attendance.regularization.approve`,
`attendance.manual.approve`, `timesheet.approve`, `overtime.approve`,
`overtime.period.control`, `payroll.approve`, dan
`patrol.guard_tour_setup.approve`. Existing keys `duty_coverage.approve` dan
`employee_movement.approve` dipertahankan.

Authorization decision selalu AND:

```text
authenticated
AND tenant/subscription/module eligible
AND workspace capability
AND domain decision permission
AND assigned active step
AND resource scope
AND separation of duties
AND current revision/checksum
AND owner-domain validation
```

`approve_requests`, role `supervisor`, atau visibility menu saja tidak memenuhi
formula tersebut.

## 6. Endpoint dan Flask Endpoint-Name Registry

### 6.1 Supervisor UI

| Method/path | Flask endpoint | Purpose |
| --- | --- | --- |
| `GET /dashboard/supervisor` | `supervisor.home` | Beranda Supervisor |
| `GET /dashboard/supervisor/approvals` | `supervisor.approval_list` | Inbox/filter/history shell |
| `GET /dashboard/supervisor/approvals/<task_key>` | `supervisor.approval_detail` | Detail task sanitized |

### 6.2 Supervisor API

| Method/path | Flask endpoint | Purpose |
| --- | --- | --- |
| `GET /api/supervisor/approvals` | `supervisor_api.approval_list` | Assigned task collection |
| `GET /api/supervisor/approvals/<task_key>` | `supervisor_api.approval_detail` | Projection detail dan action availability |
| `POST /api/supervisor/approvals/<task_key>/decision` | `supervisor_api.approval_decision` | Satu approve/reject command |
| `POST /api/supervisor/approvals/<task_key>/delegate` | `supervisor_api.approval_delegate` | Delegation command sesuai policy |

### 6.3 Admin configuration dan operations

| Method/path | Flask endpoint | Purpose |
| --- | --- | --- |
| `GET /dashboard/admin/approval-routing/policies` | `admin.approval_routing_policies` | Policy list/configuration shell |
| `GET /dashboard/admin/approval-routing/assignments` | `admin.approval_routing_assignments` | Approver assignment shell |
| `GET /api/admin/approval-routing/policies` | `approval_admin_api.policy_list` | Scoped/versioned policy collection |
| `POST /api/admin/approval-routing/policies` | `approval_admin_api.policy_create` | Create policy draft |
| `POST /api/admin/approval-routing/policies/<policy_key>/activate` | `approval_admin_api.policy_activate` | Activate version setelah preview/validation |
| `POST /api/admin/approval-routing/policies/<policy_key>/deactivate` | `approval_admin_api.policy_deactivate` | Stop policy untuk request baru |
| `GET /api/admin/approval-routing/assignments` | `approval_admin_api.assignment_list` | Scoped approver assignment collection |
| `POST /api/admin/approval-routing/assignments` | `approval_admin_api.assignment_create` | Create effective assignment |
| `POST /api/admin/approval-routing/assignments/<assignment_key>/end` | `approval_admin_api.assignment_end` | End assignment tanpa delete history |
| `POST /api/admin/approval-routing/<task_key>/takeover` | `approval_admin_api.task_takeover` | Audited takeover |
| `GET /api/admin/approval-routing/audit` | `approval_admin_api.audit_list` | Scoped audit query |

Policy/assignment mutations kelak memakai API resource di namespace
`/api/admin/approval-routing`; jangan membuat POST page-form dan API owner ganda.
Tidak ada alias `/approvals/supervisor`, `/api/approval-v2`, atau reuse
`/api/approval/pending`.

### 6.4 Employee Kepala Regu extension

| Method/path | Flask endpoint | Purpose |
| --- | --- | --- |
| `GET /dashboard/employee/duty-coverage/approvals` | `employee_duty_coverage_approval_list` | Contextual `Persetujuan Regu` shell |
| `GET /api/employee/duty-coverage/approvals/<case_key>` | `employee_duty_coverage_approval_detail` | Linked Leave/Coverage sanitized detail |
| `POST /api/employee/duty-coverage/approvals/<case_key>/decision` | `employee_duty_coverage_approval_decision` | Coordinator decision + replacement/escalation command |

Extension ini dimiliki child Duty Coverage dan belum dibuat sampai DC-L3. Ia memakai
route keys, routing instance/step, error, redaction, dan event registry parent; tidak
membuat engine approval Employee kedua.

## 7. Persistence dan Status Registry

Tabel routing yang direservasi:

1. `approval_routing_policies`;
2. `approval_approver_assignments`;
3. `approval_instances`;
4. `approval_steps`;
5. `approval_events`;
6. `approval_delegations`.

Tidak ada `approval_requests` atau generic domain-status table. Domain reference
disimpan opaque dan tidak memakai email sebagai identity.

Status canonical:

| Aggregate | Values |
| --- | --- |
| Policy | `DRAFT`, `ACTIVE`, `INACTIVE`, `EXPIRED` |
| Approver assignment/delegation | `ACTIVE`, `ENDED`, `EXPIRED`, `REVOKED` |
| Routing instance | `ACTIVE`, `BLOCKED`, `COMPLETED`, `CANCELLED`, `INVALIDATED` |
| Step | `WAITING`, `PENDING`, `APPROVED`, `REJECTED`, `CANCELLED`, `INVALIDATED` |

Status routing tidak dipetakan menjadi status domain tanpa adapter command berhasil.

## 8. Event Registry

Routing event memakai namespace `approval.*`:

```text
approval.policy.resolved
approval.instance.created
approval.instance.blocked
approval.instance.completed
approval.instance.cancelled
approval.instance.invalidated
approval.step.assigned
approval.step.approved
approval.step.rejected
approval.step.invalidated
approval.assignment.reassigned
approval.delegation.started
approval.delegation.ended
approval.sla.reminder_due
approval.sla.escalated
approval.takeover.completed
approval.access.denied
approval.consistency.mismatch_detected
```

Domain event tetap memakai vocabulary owner domain. Routing tidak menyalin nama
`APPROVED`, `REJECTED`, `APPLIED`, atau `REVIEWED` sebagai event domain baru.

## 9. UI Selector Registry

Prefix yang direservasi:

- Admin config: `approval-routing-*`;
- Supervisor workspace: `supervisor-approval-*`;
- Employee Kepala Regu: `employee-coordinator-approval-*`.

Selector wajib berada dalam root binder masing-masing dan initialization harus
idempotent setelah reload/back-forward. Generic selector seperti `.approval-button`,
`#approve`, atau reuse selector Admin existing dilarang.

## 10. Collision Scan dan Resolution

Scan dilakukan terhadap `app.py`, `services/`, `models/`, `migrations/`, `templates/`,
`static/`, `tests/`, canonical docs, ADR, serta dua active roadmap.

| Surface | Result | Resolution |
| --- | --- | --- |
| Supervisor UI/API paths dan Flask endpoint names | 0 runtime collision | Namespace direservasi oleh registry ini |
| Enam routing table | 0 runtime/schema collision | Hanya migration Phase 2 boleh membuatnya |
| Cross-domain permission baru | 0 runtime collision | Tambah sekali melalui registry constant Phase 2 |
| Domain permission baru | 0 runtime collision | Compatibility mapping harus eksplisit, tanpa alias permanen |
| Route keys | Hanya muncul konsisten di parent/child roadmap | Nilai dibekukan pada Section 2 |
| Event `approval.*` | 0 runtime collision | Domain event tidak diganti |
| UI selector prefixes | 0 template/JS/test collision | Prefix dibekukan pada Section 9 |
| `attendance_regularization` | Existing function/table semantic | Direferensikan adapter; bukan owner baru |
| `duty_coverage_planned` | Existing endpoint/function/strategy semantic | Direferensikan adapter dan child; tidak membuat service kedua |
| `guard_tour_setup` | Existing Leave compatibility semantic | Diblokir dari policy baru sampai Patrol adapter terpisah |
| `Branch` | Legacy/UX alias terhadap Site | Persisted canonical scope hanya `SITE` |

## 11. Machine-readable Implementation Contract Phase 2

Phase 2 wajib membuat tepat satu constant `APPROVAL_TYPE_REGISTRY` di package owner
`services/approval_routing/registry.py`. Route, policy validation, adapter factory,
permission seeding, UI label, event validation, dan tests harus mengimpor constant
tersebut; tidak boleh mempunyai JSON/YAML/JS registry kedua.

Startup/test validation wajib gagal bila ada:

- duplicate `approval_type`, endpoint name, permission semantic, atau adapter key;
- route/scope/status di luar enum registry;
- type routable tanpa owner, adapter, domain permission, redaction policy, atau
  actionable state;
- adapter yang menunjuk generic routing table sebagai domain owner;
- non-delegable/retired type diaktifkan oleh tenant policy.

Frontend memperoleh subset registry dari guarded server response. Phase 1 sengaja
tidak membuat file constant karena belum ada runtime foundation dan tidak boleh
menghadirkan dead source of truth.

## 12. Verification Evidence

Commands:

```text
rg collision scan untuk proposed route/endpoint, table, approval type, permission,
  event, selector, service/function, dan active documentation vocabulary
PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest -q -p no:cacheprovider \
  tests/test_leave_policy_toggle.py \
  tests/test_attendance_correction_stage6.py \
  tests/test_canonical_timesheet_ds3.py \
  tests/test_overtime_engine_ds4.py \
  tests/test_payroll_source_ds5.py \
  tests/test_employee_movement_semantic_contract.py \
  tests/test_employee_movement_status_rehire_phase9.py \
  tests/test_duty_coverage_phase8_hardening.py
PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest -q -p no:cacheprovider \
  tests/test_validate_docs.py
git diff --check
```

Results:

```text
Collision scan: 0 unresolved collision
Cross-domain runtime baseline: 35 PASS, 0 FAIL, 0 SKIP in 140.18s
Approval-routing scoped documentation: 0 error
Repository documentation governance: 1 FAIL, 0 PASS, 0 SKIP; exactly 5 known
  out-of-scope Employee Import Phase 4-8 metadata status errors
Runtime/schema/data/Tenant 19 mutation: 0
```

Repository-wide documentation failure telah ada sebelum Phase 1, terisolasi pada
lima evidence Employee Import, dan tidak diubah untuk menghindari scope expansion.

## 13. Gate Phase 1 Registry

- [x] Approval type, route, scope, permission, endpoint, table, status, event, label,
      owner, dan adapter key mempunyai nama tunggal.
- [x] Excluded, non-delegable, compatibility-only, dan retired semantic tercatat.
- [x] Tidak ada route/table/permission/event/selector runtime collision yang belum
      mempunyai resolution.
- [x] Parent dan child memakai `duty_coverage_planned`, route keys, serta scope
      `SITE -> CLIENT -> TENANT -> legacy_current` yang sama.
- [x] Lokasi dan validation rule machine-readable registry Phase 2 dibekukan.
