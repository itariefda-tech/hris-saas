---
title: Assignment Downstream Convergence Phase E
document_type: evidence
status: ACTIVE
module: assignment
owner: assignment
last_verified: 2026-08-24
verified_against_commit: worktree
code_references:
  - services/pkwt.py
  - services/organization.py
  - services/approval_routing/absence_coverage.py
  - services/employee/core_service.py
  - app.py
  - tests/test_pkwt_domain.py
  - tests/test_attendance_context_stage2.py
  - tests/test_shift_policy_resolution_shift3.py
  - tests/test_canonical_timesheet_ds3.py
  - tests/test_overtime_engine_ds4.py
  - tests/test_payroll_source_ds5.py
---

# Assignment Downstream Convergence Phase E

## Outcome

Phase E mengonvergensikan jalur PKWT dan downstream utama ke identity
`employees.id` tanpa membuat domain owner atau fallback identity baru. Perubahan
berlaku lokal pada worktree dan disposable test database; tidak ada migration pada
database non-disposable, deployment, provisioning User, atau external mutation.

## Frozen identity and period contract

1. PKWT legal identity adalah `employee_contracts.employee_id`.
2. PKWT hanya menerima Assignment yang exact `assignments.employee_id`-nya sama.
   Kecocokan email atau `employee_user_id` tidak dapat menggantikan mismatch.
3. User account bukan prerequisite create/read/activate PKWT.
4. Draft PKWT boleh belum mempunyai tanggal lengkap. Setelah start dan end lengkap,
   seluruh rentang harus berada di dalam periode Assignment dan tepat satu canonical
   employment period berstatus `ACTIVE` atau `ENDED` yang tidak deleted.
5. Aktivasi mengulang identity, status Assignment, dan period validation.
6. PKWT historical tetap readable ketika Assignment kemudian berstatus ended.

## Downstream audit and convergence matrix

| Consumer | Finding before Phase E | Phase E result | Authority preserved |
| --- | --- | --- | --- |
| PKWT | Assignment mismatch masih dapat fallback melalui email User | Exact `assignment.employee_id`; tenant/status/period fail-closed | PKWT owns legal contract; Assignment owns deployment |
| Movement/Rehire | Assignment effect telah memakai service tetapi perlu dibuktikan | Existing apply payload terbukti meneruskan exact `employee_id`; account reactivation tetap concern terpisah | Movement initiates effect; Assignment remains record owner |
| Organization reporting | Schema fallback dapat join Assignment User ke Employee lewat email | Fallback dihapus; schema tanpa canonical `employee_id` menghasilkan no operational context | Organization structure tetap terpisah dari placement |
| Coordinator Approval Routing | Assignment validity hanya mengikat User dan email Employee | Responsibility mengikat exact Employee + User + Assignment IDs | Approval Routing tidak mengambil alih Assignment/Duty Coverage owner |
| Roster / Work Plan | Work Plan lookup dimulai dari `employee_user_id` | Read resolver memilih canonical Roster melalui `employee_id`; User hanya account metadata | `employee_rosters` tetap daily authority; tidak ada Assignment/Site Shift fallback |
| Attendance | Employee dapat diturunkan dari User/email dan Assignment lookup memiliki email fallback | Login account diarahkan lewat dated Assignment link ke exact Employee; email-only identity ditolak; account mismatch memblokir | `attendance_events -> attendance_calculations` tetap canonical |
| Timesheet / Overtime | Menyimpan User/email snapshot selain Employee | Timesheet key/lookup terbukti memakai `employee_id`; snapshot tidak menjadi authority | Approved/locked Timesheet dan Overtime tetap gate |
| Payroll | Entry UI masih email-oriented, lalu authority mencari Employee ulang lewat email | Exact Employee ID hasil lookup diteruskan ke canonical authority dan approved Timesheet lookup | `official_calculation_source=approved_timesheet_and_overtime` |

## Explicit compatibility boundaries

- `assignments.employee_user_id` dan `employee_rosters.employee_user_id` masih dapat
  menyimpan account relation/snapshot selama compatibility window. Keduanya tidak
  boleh menggantikan `employee_id` sebagai legal/deployment identity.
- Email masih dapat dipakai untuk payroll profile/pay-cycle compatibility dan display
  snapshot, tetapi tidak untuk menghubungkan PKWT/Assignment atau memilih official
  Timesheet authority.
- Roster persistence lama masih mempunyai account compatibility constraint pada
  existing schema. Phase E mengubah read consumer menjadi Employee-first tanpa
  melakukan rebuild database non-disposable. Perubahan constraint membutuhkan
  migration rehearsal dan change window terpisah bila product memutuskan Roster dapat
  dibuat sebelum account tersedia.
- Legacy Payroll calculation tetap preview-only; approve/update final record menolak
  source selain `approved_timesheet_and_overtime`.

## Verification

Combined Phase A–E/domain/downstream gate:

```text
112 passed, 0 failed, 0 skipped
```

Coverage mencakup Employee readiness/activation, Assignment migration/UI, PKWT,
Attendance context dan calculations, Roster/Work Plan, Timesheet, Overtime, Payroll,
Organization reporting, coordinator Approval Routing, serta Movement/Rehire. Seluruh
database test menggunakan SQLite sementara/disposable. Python compile dan
`git diff --check` lulus. Documentation validator lulus untuk 330 Markdown dengan
broken link, duplicate module authority, duplicate active roadmap, metadata violation,
dan stale active reference semuanya 0; documentation test 1 passed.

## Remaining boundary

Phase F tetap wajib untuk combined regression final, browser E2E/hard reload,
failure/concurrency proof, documentation gate, dan UAT. Migration Assignment ke
database non-disposable serta deployment tidak termasuk Phase E dan tetap membutuhkan
backup, preview, change window, dan persetujuan eksplisit.
