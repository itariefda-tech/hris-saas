---
title: Employee Import Phase 18 Local UAT Rehearsal
document_type: evidence
status: ACTIVE
module: employee
last_verified: 2026-08-24
verified_against_commit: worktree
supersedes: []
code_references:
  - tests/test_employee_import_phase11_controlled_rollout.py
  - tests/test_assignment_phase_f_regression.py
  - docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE11_ROLLOUT_HANDOVER.md
---

# Employee Import Phase 18 — Local UAT Rehearsal

## Status

**IN_REVIEW — rehearsal lokal selesai; UAT target dan keputusan release belum dapat
dilakukan.**

Pengguna mengarahkan kelanjutan Phase 18 dengan menganggap review manual sebelumnya
sementara cukup. Arahan tersebut mengizinkan rehearsal lokal, tetapi tidak mengubah
Phase 13, 14, atau 17 menjadi `COMPLETE`, tidak menggantikan bukti editor, dan bukan
persetujuan untuk rollout eksternal atau mutasi tenant nyata.

## Scope proved on disposable resources

| Scenario | Evidence | Result |
| --- | --- | --- |
| Feature default-off dan exact-tenant enablement | Phase 11 flag/toggle test | PASS |
| Kill switch menghentikan mutation baru tetapi menjaga history read-only | Phase 11 kill-switch test | PASS |
| Fresh template, 25 Employee synthetic, commit draft-only, metrics, cleanup, dan backup/restore | Phase 11 controlled pilot test | PASS |
| Import Review -> Employee Draft -> readiness -> explicit activation -> Assignment candidate -> Assignment | Assignment Phase F handoff test | PASS |

Pilot memakai SQLite sementara dan data synthetic. Import tidak membuat User,
Assignment, Attendance, atau Payroll secara otomatis. Handoff Assignment terjadi
hanya sesudah data dilengkapi, readiness diperiksa, dan aktivasi dilakukan eksplisit.

## Verification

```text
tests/test_employee_import_phase11_controlled_rollout.py::test_phase11_disposable_25_employee_pilot_metrics_and_backup_restore
1 passed in 22.95s

tests/test_assignment_phase_f_regression.py::test_phase_f_import_review_activation_candidate_and_assignment_handoff
1 passed in 23.16s
```

The feature-toggle and kill-switch checks were also rerun as part of the local
rehearsal suite. No non-disposable database, deployment, feature toggle outside the
test application, or employee operational data was changed.

## Required target UAT before release decision

The following inputs are still absent, so this evidence cannot be promoted to a
target UAT completion or Phase 11 rollout resumption:

1. Exact non-production/staging tenant and named operator/reviewer.
2. Change window, database backup owner, incident owner, and rollback authority.
3. Target-native backup and restore evidence.
4. Fresh-template operator walkthrough with the Phase 18 scenario matrix.
5. Product/HR/Operations/Security sign-off and a recorded `GO`, `HOLD`, or
   `ROLLBACK` decision.

Until those inputs are explicitly supplied, the correct decision is **HOLD**. The
existing Phase 11 controlled-rollout handover remains the authoritative target
operation runbook.
