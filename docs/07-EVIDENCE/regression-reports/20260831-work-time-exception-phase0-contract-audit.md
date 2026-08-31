---
title: Work Time Exception Phase 0 Contract and Ownership Audit
document_type: evidence
status: ACTIVE
module: cross-module
concern: work-time-exception-reconciliation
environment: local-read-only-audit
verified_at: 2026-08-31
verified_against_commit: worktree
canonical_references:
  - ../../04-DECISIONS/ADR-004-roster-daily-schedule-authority.md
  - ../../04-DECISIONS/ADR-005-attendance-payroll-authority.md
  - ../../05-MODULES/attendance.md
  - ../../05-MODULES/timesheet-overtime.md
  - ../../05-MODULES/payroll.md
code_references:
  - ../../../app.py
  - ../../../services/duty_coverage.py
  - ../../../services/approval_routing/foundation.py
  - ../../../services/approval_routing/supervisor_inbox.py
---

# Work Time Exception Phase 0 Contract and Ownership Audit

Audit ini membekukan contract teknis MVP. Tidak ada runtime, schema, policy, atau
data operasional yang diubah selama audit.

## 1. Canonical owner dan source aktif

| Owner | Source/version | Exception family yang terbukti | Canonical action |
| --- | --- | --- | --- |
| Roster/Work Plan | `employee_rosters`, publication provenance | roster missing/unpublished/drift, site/Shift/policy unresolved | Work Schedule/Roster |
| Duty Coverage | case revision, candidate checksum, applied roster | replacement missing, candidate conflict/stale, review overdue, recovery blocker | Penggantian |
| Attendance | active `attendance_calculations.result_version` | calculation missing/not final/blocked, missing punch, locked correction | Attendance review/correction |
| Timesheet | active `timesheets.timesheet_version` dan `approval_revision` | draft/submitted/rejected, missing/not-final Attendance, source stale | Timesheet submit/review/reopen |
| Overtime | request `approval_revision`, calculation version, period lock version | pending/rejected/ineligible, stale coverage evidence, unsettled request, period open | Overtime review/correction/lock |
| Approval Routing | instance/domain revision dan material checksum | pending/blocked/overdue/stale/invalidated | Existing Approval workspace |
| Payroll | immutable authority IDs/versions | cutoff open, approved Timesheet missing, Overtime period unlocked, authority stale/missing | Perbaiki upstream atau correction cycle |

Owner tersebut tetap authoritative. Center hanya membaca dan menormalisasi kondisi
menjadi contract UI yang seragam.

## 2. Frozen projection contract

Setiap row MVP wajib mempunyai:

```text
contract_version = work_time_exception.v1
exception_key
exception_code
severity = BLOCKER | ACTION_REQUIRED | WARNING
lifecycle = OPEN
owner_type
canonical_type + canonical_id
source_revision + source_updated_at
tenant_id + client_id + site_id
employee_id + period_start + period_end/work_date
title + message + next_owner_type + deep_link
sla_state = ON_TRACK | OVERDUE | NOT_APPLICABLE
due_at (nullable)
```

`exception_key` adalah digest deterministic dari contract version, tenant, owner,
exception code, canonical type/ID, dan period/date. Nama, email, dan PII lain tidak
boleh menjadi key. `source_revision` tidak menjadi bagian key agar perubahan revision
memperbarui exception yang sama dan tidak menggandakan inbox.

Resolution tidak disimpan. Exception dianggap `RESOLVED` hanya ketika refresh
terhadap canonical owner tidak lagi menghasilkan `exception_key` tersebut. Phase 1
tidak memiliki dismiss, resolve, retry mutation, escalation, atau audit table sendiri.

## 3. Severity dan readiness

- `BLOCKER`: authority Payroll atau integritas source tidak dapat dilanjutkan.
- `ACTION_REQUIRED`: workflow valid menunggu actor/owner, termasuk draft, submitted,
  rejected, period open, atau Approval Routing pending/overdue.
- `WARNING`: kondisi dapat ditampilkan tetapi tidak sendiri membatalkan authority.
- `READY` bukan exception dan hanya dihitung sebagai summary terpisah.

Severity tidak mengubah status canonical dan tidak boleh digunakan untuk auto-approve.

## 4. SLA dan Approval Routing

Approval Routing tetap satu-satunya owner SLA generik untuk workflow yang dirutekan.
`sla_due_at`, routing/domain revision, blocked state, delegation, dan takeover hanya
diproyeksikan. Duty Coverage `review_due_at` juga dapat diproyeksikan dari ownernya.
Source tanpa `due_at` memakai `NOT_APPLICABLE`; Center dilarang membuat SLA semu.

## 5. Permission dan scope

- API/page tidak tersedia untuk Employee self-service pada MVP.
- Base Work Time projection mengikuti HR/client-admin workspace dan permission
  existing, tidak menambah permission mutation.
- Attendance detail hanya ditampilkan kepada actor dengan `view_attendance`.
- Payroll readiness/reconciliation hanya ditampilkan kepada actor dengan
  `view_payroll`.
- Approval task hanya membawa projection sanitized sesuai permission/routing actor;
  identitas approver lain tidak diekspos.
- Tenant wajib berasal dari session/actor. Client/Site filter hanya mempersempit
  scope yang sudah diizinkan; ID lintas scope fail closed.
- Deep-link bukan otorisasi. Endpoint tujuan tetap mengulang permission, scope, dan
  lifecycle guard miliknya sendiri.

## 6. Projection, performance, dan retention

MVP memakai on-read projection karena seluruh source sudah versioned dan kebutuhan
utama adalah current operational truth. Persisted read model ditolak untuk Phase 1
karena menambah migration, sync/recovery, retention, serta risiko status stale.

Target Phase 1:

- default 50 row, maksimum 200 row;
- keyset cursor; tidak memakai unbounded offset;
- maksimum 12 SELECT per page dan tidak ada per-row query;
- p95 kurang dari 1,5 detik pada disposable SQLite dengan 1.000 Employee, periode
  31 hari, dan source rows representatif;
- export belum termasuk Phase 1;
- tidak ada retention Center karena tidak ada row yang dipersist. History mengikuti
  retention owner canonical.

## 7. Phase 1 implementation boundary

Phase 1 diizinkan hanya untuk service/query projection dan GET API tenant-safe.
Tidak ada UI mutation, schema/migration, notification, SLA processor, atau Payroll
calculation baru. Jika target tidak dapat memenuhi query bound secara on-read,
implementation harus berhenti dan membawa evidence sebelum persisted projection
dipertimbangkan.
