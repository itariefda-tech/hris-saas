---
title: Approval Routing Phase 0 Runtime Audit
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
  - services/employee/permissions.py
  - services/duty_coverage.py
  - docs/04-DECISIONS/ADR-001-tenant-scoped-saas-authority.md
  - docs/04-DECISIONS/ADR-005-attendance-payroll-authority.md
  - docs/06-EXECUTION/active-roadmaps/approval-routing-delegation.md
---

# Approval Routing Phase 0 Runtime Audit

Tanggal audit: 2026-08-17

Baseline commit: `0b28a4e`

Status phase: **COMPLETE — READ-ONLY AUDIT, NO RUNTIME OR TENANT MUTATION**

## 1. Kesimpulan

Runtime mempunyai beberapa workflow approval yang berfungsi, tetapi belum mempunyai
satu kontrak routing lintas-domain. Authority saat ini tersebar antara hard-coded
role, generic permission, domain permission, dan scope helper. Supervisor sudah
dapat mengerjakan sebagian approval, tetapi masih masuk ke dashboard Admin dan
belum mempunyai inbox, assignment, delegation, atau policy snapshot sendiri.

Phase 0 tidak mengubah kode, schema, data, permission, redirect, ataupun Tenant 19.
Audit ini membekukan baseline existing dan menjadi input wajib Phase 1. Temuan
security/ownership di bawah harus diselesaikan sebelum pilot Supervisor diaktifkan.

## 2. Authority yang Dibekukan

- Approval Routing kelak hanya menjadi orchestrator; owner domain tetap menulis
  status dan side effect canonical.
- Leave tetap menjadi owner request izin. Hanya Leave berstatus `approved` yang
  boleh memengaruhi Attendance.
- Attendance tetap menjadi owner correction/manual evidence dan materialisasi
  attendance event.
- Duty Coverage tetap menjadi owner koordinasi pengganti; hanya Apply yang boleh
  menulis canonical `employee_rosters`.
- Timesheet dan Overtime tetap menjadi authority approved/locked sebelum Payroll.
- Movement/Rehire tetap dimiliki Employee/Assignment workflow.
- Payroll tetap memakai `approved_timesheet_and_overtime` sebagai official source.
- Kepala Regu tetap Employee dengan responsibility tambahan; ia bukan Supervisor
  dan tidak memperoleh dashboard Admin/Supervisor.

## 3. Inventory dan Traceability Runtime

Nama route di tabel adalah runtime existing, bukan nama canonical baru. Kolom
`Class` adalah rekomendasi input Phase 1 dan belum mengubah policy produksi.

| Approval type | Class | UI/action -> endpoint | Guard dan scope existing | Owner, state, table | Side effect/downstream | Audit/notification |
| --- | --- | --- | --- | --- | --- | --- |
| Tenant registration | non-delegable | Platform Tenant Requests -> `POST /platform/tenant-requests/<id>/approve` atau `/reject` | `_require_platform_owner`; platform-global | Platform; pending/rejected/approved-converted; `tenant_registration_requests` | Provision tenant, subscription, modules, initial tenant admin | Registration review/provision audit; bukan tenant notification route |
| Leave/izin | routine | Admin Approvals -> `POST /api/leave/approve` atau `/api/leave/reject` | Hard-coded `APPROVER_ROLES`; `_approver_can_handle` memakai client/site/email scope | Leave; draft/pending/approved/rejected/cancelled; `leave_requests` | Approved Leave menjadi input Attendance; CTA dapat membuat planned Duty Coverage | `audit_logs`; belum ada durable routing notification contract |
| Guard Tour setup request | high-risk domain exception | Employee Guard Tour request -> endpoint Leave yang sama | Guard dan scope Leave | Patrol intent disimpan sebagai `leave_type='guard_tour_setup'` di `leave_requests` | Approval memprovision Patrol route/checkpoint | Audit memakai entity Leave; ownership semantic bercampur |
| Attendance regularization | routine, currently orphaned | Employee -> `POST /api/attendance/regularizations/<id>/submit` atau `/cancel`; **tidak ada decision endpoint** | Submit/cancel self-scope; service mempunyai transition `APPROVE`/`REJECT`, tetapi tidak terhubung ke approver route | Attendance; DRAFT/PENDING/APPROVED/REJECTED/CANCELLED; `attendance_correction_requests` dan history | APPROVE service dapat menulis canonical attendance event dan memicu calculation path | Correction history ada; approver UI/notification belum tersambung |
| Manual Attendance legacy | routine compatibility | Admin Approvals -> `POST /api/attendance/approve|reject`; juga HTML `POST /dashboard/admin/manual_attendance/<id>/approve|reject` | API: `ADMIN_ROLES` + Attendance module + salah satu `manage_attendance`/`approve_requests`; HTML: hard-coded `APPROVER_ROLES`; `_approver_can_handle` | Attendance; pending/approved/rejected; `manual_attendance_requests` | Approve menulis legacy `attendance` dan canonical attendance event bila writer aktif | API sensitive audit; HTML path tidak mempunyai parity audit yang sama; notification belum durable |
| Attendance forensic review | operational review, not V1 approval | Attendance forensic UI -> `POST /api/attendance/forensic/<id>/review` | `ADMIN_ROLES | CLIENT_ROLES` dan record scope | Attendance fraud review; legacy attendance review fields | Mengubah hasil review/flag, bukan request employee | Sensitive audit; dikecualikan dari routine routing sampai ada keputusan produk |
| Timesheet | high-risk | Timesheet UI -> `POST /api/timesheets/<id>/<approve|reject>`; reopen terpisah | Role-only `ADMIN_ROLES | client_admin | client_supervisor`; tenant assertion + `_approver_can_handle`; tidak ada domain permission/module guard pada decision route | Timesheet; draft/submitted/approved/rejected; `timesheets`, `timesheet_entries`, `timesheet_histories` | Approve mengunci Timesheet dan source Attendance Calculation | Domain history; belum ada routing notification/explicit separation-of-duty |
| Overtime request | high-risk | Overtime UI -> `POST /api/overtime/requests/<id>/<approve|reject>` | Role-only `ADMIN_ROLES | client_admin | client_supervisor`; tenant assertion + `_approver_can_handle`; tidak ada domain permission/module guard pada decision route | Overtime; draft/submitted/approved/rejected/cancelled; `overtime_requests`, calculations, histories | Approve mengevaluasi eligibility lalu mengunci request/calculation | Domain history; belum ada routing notification/explicit separation-of-duty |
| Overtime period lock/reopen | final operational control | Overtime period UI -> `POST /api/overtime/periods/<timesheet_id>/<lock|reopen>` | Role-only `ADMIN_ROLES | client_admin | client_supervisor`; tenant assertion + `_approver_can_handle` | Overtime; open/locked/reopened version; `overtime_period_locks` | Lock menjadi prerequisite Payroll canonical | Domain history; alasan reopen wajib; bukan task routine V1 |
| Duty Coverage planned | routine + separate apply | Roster/Penggantian -> `POST .../planned/decision`; Apply endpoint terpisah | Tenant feature + `duty_coverage.approve`; tenant/site check; Apply membutuhkan `duty_coverage.apply` | Shift & Work Mode/Duty Coverage; DRAFT/READY/PENDING_APPROVAL/APPROVED/REJECTED/CANCELLED/APPLIED; `duty_coverage_cases`, events | Hanya Apply atomik menulis `employee_rosters` | Immutable domain events + tenant outbox/retry |
| Duty Coverage emergency review | emergency | Roster/Penggantian -> `POST .../emergency-apply`, lalu `POST .../review` | Tenant feature; permission `duty_coverage.emergency_apply` dan `.emergency_review`; tenant/site; reviewer terpisah | Duty Coverage; EMERGENCY_APPLIED/REVIEW_PENDING/REVIEWED dan recovery states | Emergency roster mutation lalu retrospective review/recovery | Domain/security events + tenant outbox/retry |
| Employee Movement | high-risk | Admin Employee Movement -> `POST /dashboard/admin/employees/movements/<id>/approve|reject`; Apply terpisah | Employee module + `employee_movement.approve`; service actor/tenant check; requester self-approval ditolak kecuali owner/hr_superadmin | Employee/Assignment workflow; DRAFT/PENDING_APPROVAL/APPROVED/SCHEDULED/REJECTED dan apply states; `employee_movement_requests`, items | Apply mengubah Employee/Assignment lifecycle sesuai effective date | Workflow audit + requester/approver notification |
| Rehire | high-risk | Admin Rehire -> `POST /dashboard/admin/employees/rehire-requests/<id>/approve|reject`; Apply terpisah | Sama dengan Movement | Employee/Assignment workflow; movement table dengan `movement_type='REHIRE'` | Apply mengaktifkan kembali lifecycle Employee dan Assignment | Workflow audit + requester/approver notification |
| Payroll approve | final, non-delegable V1 | Payroll UI -> `POST /api/payroll/<id>/approve` | Payroll module; `ADMIN_ROLES | client_admin`; salah satu `manage_payroll`/`approve_requests`/`view_payroll`; record scope hanya eksplisit untuk `client_admin` | Payroll; draft/approved; `payroll` | Memfinalkan Payroll hanya bila Timesheet dan Overtime canonical masih approved/locked | Payroll audit + sensitive-route audit; tidak ada routine notification |
| Payroll Work Plan Review | retired compatibility path | `POST /api/payroll/<id>/work-plan-review/approve` dan bulk endpoint masih terdaftar | Guard Payroll existing | Retired; helper selalu melempar `legacy_work_plan_review_retired` | Tidak boleh dihidupkan kembali; endpoint dapat menghasilkan unhandled error | Stale endpoint harus ditutup/mapped eksplisit pada phase implementasi |

Endpoint agregasi existing juga belum canonical:

- `GET /api/approval/pending` hanya menggabungkan Manual Attendance dan Leave;
- `/dashboard/admin/approvals` menampilkan Manual Attendance dan Movement serta
  analytics, bukan seluruh approval type;
- karena itu keduanya tidak boleh dianggap sebagai registry atau inbox lintas-domain.

## 4. Role, Permission, Redirect, dan Scope Audit

| Concern | Runtime existing | Contract/finding Phase 0 |
| --- | --- | --- |
| `ADMIN_ROLES` | `hr_superadmin`, `manager_operational`, `supervisor`, `admin_asistent` | Membership role administratif tidak boleh menjadi authority approval universal atau penentu shell UI |
| `APPROVER_ROLES` | `hr_superadmin`, `manager_operational`, `supervisor` | Dipakai Leave/Manual secara hard-coded dan mengabaikan tenant overlay; harus diganti bertahap oleh domain permission/adapters |
| Login Supervisor | Semua `ADMIN_ROLES` diarahkan ke `/dashboard/admin` | Supervisor dashboard belum ada; redirect baru hanya setelah parity dan escape path terbukti |
| `approve_requests` | Permission generic; default Supervisor aktif | Guard menerima **salah satu** permission yang dikirim. Pada Payroll, `approve_requests` saja dapat membuka approval final |
| Tenant role overlay | `_tenant_user_has_permission` menggabungkan `tenant_role_policies` | `_effective_permissions_for` memakai global role permissions, sehingga menu/capability payload dapat berbeda dari enforcement overlay |
| Supervisor scope | `supervisor_sites` + active Assignment/email | Cocok sebagai compatibility input, tetapi assignment approver snapshot dan effective date belum ada |
| Client/Branch/Site | Beberapa helper memakai Client atau Site; `branch_id` sering compatibility alias Site | Phase 1 wajib memilih vocabulary canonical dan menyimpan scope snapshot, tanpa membuat owner Organization baru |
| Legacy admin session | `_require_enterprise_route_guard` dapat melewati tenant/module checks jika session admin tidak membawa tenant context | Compatibility behavior wajib tetap diuji saat feature off, tetapi tidak boleh dipakai Supervisor workspace baru |
| Timesheet/Overtime | Tenant record assertion ada; site/client filtering melalui `_approver_can_handle` | Role guard dan domain permission belum seragam; client/site scope perlu fail-closed test per approval type |
| Movement/Rehire | Employee permission service memasukkan beberapa admin role dalam `EMPLOYEE_GLOBAL_ROLES` | Resource-ID lintas tenant harus dibuktikan ditolak sebelum Supervisor routing; role global tidak boleh menjadi alasan bypass tenant |
| Payroll | `ADMIN_ROLES` diberi `client_scope=None`; `_get_payroll_by_id` tidak tenant-scoped | Record-ID lintas tenant berisiko diproses actor tenant lain; blocker security sebelum delegation/pilot |

## 5. Risk Classification yang Dibekukan untuk Phase 1

| Class | Approval/control | Default rekomendasi |
| --- | --- | --- |
| Routine | Leave/izin, Attendance correction/manual, Duty Coverage planned decision | Supervisor dapat menjadi approver langsung bila assignment/scope valid; Admin fallback/escalation |
| High-risk | Timesheet, Overtime request, Movement, Rehire, Guard Tour provisioning | Supervisor step diperbolehkan hanya bila domain permission dan policy eksplisit; final Admin untuk tenant yang mengaktifkan layer |
| Final | Payroll approval, Overtime period lock/reopen, Movement/Rehire Apply, Duty Coverage Apply | Permission terpisah; tidak otomatis diwarisi dari `approve_requests`; Payroll non-delegable ke Supervisor pada V1 |
| Emergency | Duty Coverage emergency apply/review/recovery | Tetap memakai permission dan separation-of-duty domain existing; bukan generic approve task |
| Non-delegable | Platform tenant provisioning/rejection, Payroll final V1 | Tetap Platform Owner/Admin sesuai owner; tidak masuk inbox Supervisor |
| Operational review | Attendance forensic, AI alert review | Bukan approval request V1; tetap pada owner existing sampai keputusan produk terpisah |

## 6. Temuan dan Prioritas

### Blocker sebelum pilot

1. **Attendance regularization tidak mempunyai decision endpoint.** Service domain
   mampu `APPROVE`/`REJECT` dan materialisasi event, tetapi hanya route submit/cancel
   yang terhubung.
2. **Payroll Admin-role record scope belum fail-closed.** Actor pada `ADMIN_ROLES`
   tidak dibandingkan dengan tenant/client/site record sebelum approve.
3. **Movement/Rehire tenant isolation perlu hardening.** Service menganggap beberapa
   role admin global; route ber-ID harus dibuktikan tidak dapat memproses tenant lain.
4. **Payroll Work Plan Review sudah retired tetapi endpoint masih exposed.** Helper
   sengaja melempar error; endpoint harus memberi response retired yang deterministik
   atau dihapus setelah consumer scan, bukan dihidupkan kembali.

### High

1. Payroll final dapat lolos hanya dengan generic `approve_requests` atau bahkan
   `view_payroll` karena guard memakai any-permission semantics.
2. Timesheet dan Overtime decision memakai role set tanpa domain approval permission,
   module gate, atau separation-of-duty eksplisit.
3. Guard Tour provisioning memakai row dan approval endpoint Leave, sehingga owner,
   label, status, dan audit semantiknya bercampur.
4. Supervisor belum mempunyai shell/dashboard sendiri dan masih menerima seluruh
   permukaan Admin yang lolos menu/route guard existing.

### Medium

1. Permission overlay enforcement dan capability/menu payload dapat berbeda.
2. Manual Attendance mempunyai dua decision surface dengan audit parity berbeda;
   kolom `reviewed_by_user_id` juga menyimpan email pada path existing.
3. Generic pending API dan Admin Approvals tidak lengkap, sehingga tidak boleh
   digunakan sebagai source of truth inbox baru.
4. Sebagian domain hanya memiliki audit/history dan belum mempunyai durable,
   recipient-aware notification contract.

Temuan ini adalah bukti gap, bukan izin untuk mengubah policy bisnis pada Phase 0.

## 7. Documentation Drift

- Canonical module documents menjelaskan owner domain dengan benar, tetapi belum
  mendokumentasikan satu model delegasi Supervisor lintas-domain karena runtime-nya
  memang belum ada.
- Nama `/api/approval/pending` dan halaman Admin Approvals memberi kesan unified,
  sedangkan isinya hanya subset.
- Guard Tour setup terlihat sebagai request Leave di schema/runtime meskipun side
  effect dan owner sebenarnya Patrol.
- Roadmap baru menyebut Supervisor workspace sebagai target; runtime redirect masih
  ke Admin. Ini expected implementation gap, bukan runtime regression.
- Global documentation validator sudah mempunyai lima error metadata Employee
  Import Phase 4–8 yang lebih lama dan tidak berkaitan dengan approval routing.

## 8. Compatibility Regression yang Wajib Tetap Green

Ketika feature routing baru off atau request belum mempunyai routing snapshot:

- login/route existing tidak berubah sampai Supervisor workspace mencapai parity;
- Leave submit/cancel/approve/reject dan Attendance downstream tetap sama;
- Duty Coverage planned/emergency permission, state, roster Apply, recovery, event,
  dan outbox tetap dimiliki service existing;
- Timesheet approve/reject/reopen dan Overtime approve/reject/lock/reopen tetap
  mempertahankan canonical lock/history;
- Payroll tidak dapat approve tanpa official source, locked approved Timesheet, dan
  locked approved Overtime period;
- Movement/Rehire self-approval denial, notification, effective date, dan Apply
  terpisah tetap berlaku;
- pending request existing tidak diberi synthetic decision atau policy snapshot;
- route/endpoint compatibility existing tidak dihapus sebelum consumer scan dan
  deprecation evidence tersedia;
- feature off tidak mengubah status domain, recipient, atau side effect;
- tidak ada fallback sukses ketika adapter/domain owner gagal.

## 9. Keputusan Terbuka untuk Phase 1

1. Bekukan registry canonical `approval_type`, endpoint, permission, owner, state,
   risk class, dan adapter untuk setiap row inventory.
2. Tentukan apakah Attendance regularization menggantikan Manual Attendance atau
   keduanya dipertahankan sementara melalui satu adapter owner Attendance.
3. Pisahkan Guard Tour setup dari semantic Leave tanpa memutus pending legacy row.
4. Tetapkan domain permission untuk Timesheet, Overtime, Leave, dan Attendance;
   generic `approve_requests` hanya compatibility input sementara.
5. Tetapkan exact final-control matrix. Working recommendation: Payroll tetap Admin,
   lock/apply memakai permission terpisah, dan Supervisor tidak mewarisinya.
6. Putuskan migration/retirement response untuk Payroll Work Plan Review setelah
   consumer scan.
7. Tetapkan canonical scope vocabulary Tenant -> Client -> Site. `Branch` hanya
   boleh dipertahankan bila runtime Organization membuktikan entity berbeda.

## 10. Verification Evidence

### Commands

```text
git rev-parse --short HEAD
rg route/role/permission/scope/state/table/event/notification/side-effect pada
  app.py, services/employee/*, services/duty_coverage.py, migration, dan tests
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
PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -c \
  "filter validate_repository errors for approval-routing scope"
git diff --check
```

### Result

```text
Baseline domain regression: 35 PASS, 0 FAIL, 0 SKIP in 101.17s
Approval-routing scoped documentation: 0 error
Repository documentation governance: 1 FAIL, 0 PASS, 0 SKIP; exactly 5 known
  out-of-scope Employee Import metadata errors (Phase 4-8 status COMPLETE)
git diff --check: PASS
Runtime/data mutation: 0
Tenant 19 mutation: 0
```

Coverage yang terbukti: lifecycle/domain service Leave, Attendance correction,
Timesheet, Overtime, Payroll source, Movement/Rehire, dan Duty Coverage hardening.
Test ini tidak membuktikan Supervisor workspace, routing engine, cross-domain inbox,
hosted scheduler, PostgreSQL, atau target-tenant pilot karena semuanya belum
diimplementasikan pada Phase 0.

## 11. Gate Phase 0

- [x] Seluruh approval/review runtime yang ditemukan telah diberi owner, state,
      scope existing/intended, side effect, dan risk class.
- [x] Traceability UI/action -> endpoint -> guard -> owner -> table -> downstream
      tersimpan di dokumen ini.
- [x] Hard-coded role, permission overlay, Supervisor site scope, redirect, dan
      compatibility bypass telah dicatat.
- [x] Blocker, documentation drift, dan keputusan bisnis terbuka telah dicatat tanpa
      mengasumsikan perubahan policy.
- [x] Legacy compatibility regression telah dibekukan.
- [x] Evidence memuat tanggal, commit, commands, dan PASS/FAIL/SKIP.

Phase 1 boleh dimulai untuk contract/registry design. Coding routing foundation,
redirect Supervisor, perubahan permission, dan rollout tenant tetap belum diizinkan
oleh selesainya audit ini saja.
