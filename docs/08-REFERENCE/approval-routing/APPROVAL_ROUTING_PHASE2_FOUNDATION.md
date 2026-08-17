---
title: Approval Routing Phase 2 Foundation Evidence
document_type: reference
status: ACTIVE
module: saas-platform
concern: approval-routing-delegation
owner: platform
last_verified: 2026-08-17
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - migrations/20260817_approval_routing_phase2.sql
  - services/approval_routing/registry.py
  - services/approval_routing/foundation.py
  - tests/test_approval_routing_phase2_foundation.py
  - docs/06-EXECUTION/active-roadmaps/approval-routing-delegation.md
---

# Approval Routing Phase 2 Foundation Evidence

Tanggal verifikasi: 2026-08-17

Status: **COMPLETE — ADDITIVE FOUNDATION DEFAULT-OFF, NO DOMAIN ADAPTER OR TENANT MUTATION**

## 1. Outcome dan Boundary

Phase 2 membuat foundation routing lintas-domain tanpa mengambil alih status,
validation, atau side effect owner domain. `app.py` hanya mendaftarkan schema
initializer, global kill switch `APPROVAL_ROUTING_ENABLED` yang default `0`, dan
permission vocabulary baru yang default nonaktif untuk Supervisor serta role
non-owner. Tidak ada endpoint, UI, login redirect, policy aktif, synthetic task,
backfill, ataupun perubahan Tenant 19.

Terminal decision tidak dapat menyatakan sukses sendiri. Service mewajibkan
callback command dari owner domain di dalam transaksi/savepoint yang sama. Bila
callback gagal atau tidak mengembalikan revision, checksum, status, dan konfirmasi
commit contract, perubahan routing ikut di-rollback.

## 2. Runtime Authority

Machine-readable registry tunggal berada di
`services/approval_routing/registry.py` dan memuat tepat 11 approval type serta
tujuh route key hasil Phase 1. Registry immutable dan tidak membuat alias route,
domain owner, atau table authority kedua.

Persistence additive terdiri dari tepat enam tabel:

1. `approval_routing_policies`;
2. `approval_approver_assignments`;
3. `approval_instances`;
4. `approval_delegations`;
5. `approval_steps`;
6. `approval_events`.

Scope persisted hanya `SITE`, `CLIENT`, dan `TENANT`. `branch_id` hanya diterima
sebagai compatibility input dan dinormalisasi ke `site_id`; nilai `BRANCH` tidak
tersimpan. Resolution policy berhenti secara fail-closed bila policy/assignment
ambigu, sementara tidak adanya opt-in tetap mengembalikan `legacy_current` tanpa
menulis instance.

## 3. Safety Contract yang Terbukti

- Policy memakai version dan effective period; activation menolak overlap aktif.
- Resolution memakai precedence `SITE -> CLIENT -> TENANT -> legacy_current`.
- Primary harus tepat satu; backup terurut deterministik berdasarkan priority,
  user, lalu assignment key.
- Instance menyimpan policy, route, scope, adapter, domain revision, dan material
  checksum snapshot.
- Decision memakai routing/domain revision CAS dan request-key idempotency;
  request key yang dipakai untuk payload berbeda atau direplay actor lain ditolak,
  dan terminal owner result wajib membawa domain revision yang lebih baru.
- Requester self-decision dan actor yang memutuskan dua layer ditolak.
- Event tidak dapat di-update atau di-delete oleh trigger database.
- SLA hanya reminder, reassign ke backup, atau status `BLOCKED`; tidak pernah
  auto-approve dan tidak menulis owner domain.
- Admin takeover memerlukan `approval.takeover`, lewat SLA, reason code, note,
  revision CAS, audit event, dan redaction email/nomor telepon.
- Consistency detector hanya memperbarui metadata routing dan event mismatch; ia
  tidak menyelaraskan status/revision/checksum domain secara diam-diam.
- Repository lookup selalu tenant-scoped; actor, requester, resource Site/Client,
  assignee, dan task lintas tenant ditolak atau dibuat opaque.

## 4. Migration, Backup, Restore, dan Rollback

Migration `20260817_approval_routing_phase2.sql` idempotent dan tidak melakukan
seed data. Rehearsal memakai file SQLite disposable buatan pytest:

```text
source disposable DB
-> ensure_schema dua kali
-> PRAGMA integrity_check = ok
-> PRAGMA foreign_key_check = []
-> sqlite native backup
-> copy/restore ke disposable DB baru
-> ensure_schema ulang
-> empty rollback berhasil
```

Rollback sengaja hanya diizinkan bila keenam tabel kosong. Jika policy,
assignment, instance, step, delegation, atau event tersedia, rollback ditolak
dengan `approval_rollback_not_empty` agar audit tidak terhapus.

## 5. Automated Verification

Environment: virtualenv lokal `.venv`, SQLite disposable di pytest temporary
directory. Tidak ada database aktif atau Tenant 19 yang digunakan.

| Gate | Command/scope | PASS | FAIL | SKIP | Hasil |
| --- | --- | ---: | ---: | ---: | --- |
| Phase 2 focused | `pytest -q tests/test_approval_routing_phase2_foundation.py` | 14 | 0 | 0 | Green |
| Existing dependency/regression | 10 suite Leave, Attendance, Timesheet, Overtime, Payroll, Movement/Rehire, Duty Coverage, Workforce SaaS | 166 | 3 | 0 | Tiga baseline failure dijelaskan di bawah |
| Baseline control | Tiga failing test yang sama pada detached clean `HEAD` `0b28a4e` | 0 | 3 | 0 | Failure identik sebelum diff Phase 2 |

Focused coverage mencakup unit registry/permission/default config, repository,
migration idempotence, database constraints/immutability, backup/restore/rollback,
policy precedence/version, tenant/scope boundary, deterministic assignment,
default-off/no-write, constructor tanpa implicit transaction commit, instance
snapshot/replay, CAS, duplicate request, transaction rollback, SLA, takeover/
redaction, consistency detector, dan competing-connection race.

Tiga failure existing yang muncul identik pada worktree Phase 2 maupun detached
clean `HEAD`:

- dua fixture `test_workforce_saas_phase2_3_baseline.py` mem-publish roster
  `MOBILE` tanpa versioned Work Mode policy snapshot sehingga trigger canonical
  `work_mode_publish_contract_invalid` menolaknya;
- satu test single-branch attendance policy mengharapkan `grace_minutes=10`, tetapi
  runtime clean `HEAD` menyimpan `NULL`.

Ketiganya tidak berada pada file/diff Approval Routing dan tidak diubah pada phase
ini untuk menghindari perluasan scope. Browser/E2E tidak relevan karena Phase 2
tidak menambah route, template, selector, atau UI.

## 6. Gate dan Langkah Berikutnya

Gate Phase 2 lulus: feature/policy default-off tidak membuat task atau mengubah
workflow existing; cross-tenant/scope, ambiguity, duplicate/mismatched request,
stale revision, dan silent fallback ditolak; disposable backup/restore/rollback
lulus.

Langkah berikutnya adalah Phase 3: implementasikan adapter `leave_absence` dan link
idempotent ke `duty_coverage_planned` melalui owner service masing-masing. Phase 3
tidak boleh membuat generic routing writer ke `leave_requests`,
`duty_coverage_cases`, atau `employee_rosters`, dan tetap memerlukan opt-in terpisah.
