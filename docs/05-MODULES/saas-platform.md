---
title: SaaS Platform
document_type: canonical
status: ACTIVE
module: saas-platform
owner: platform
last_verified: 2026-08-25
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/completed-roadmaps/SAAS_TRANSFORMATION_ROADMAP.md
  - docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/00-product-positioning.md
code_references:
  - app.py
  - deploy.sh
  - services/approval_routing/
  - migrations/20260817_approval_routing_phase2.sql
  - tests/test_approval_routing_phase2_foundation.py
  - tests/test_workforce_saas_phase2_3_baseline.py
---

# SaaS Platform

Owns tenant registration/provisioning, package and subscription state, module availability, role/permission/scope governance, API keys, onboarding gates, platform-owner management, and tenant administration.

Active persistence includes tenants, clients, sites, package/subscription/module tables, roles/permissions/scopes, API keys/usage/integrations/webhooks, registration requests, company profiles, audit/security/operational tables, and platform background-job records.

Company Profile completion can gate tenant admin workflows. Tests must establish it before interpreting a redirect as a module failure. Package/module enablement never replaces permission and tenant-resource checks.

Status is `PARTIAL`: local runtime foundations are broad, while production billing/provider orchestration, hosted workers/schedulers, PostgreSQL equivalence, and deployment observability require external evidence.

Employee assisted-account Phase G membekukan Platform/Auth sebagai future credential
dan first-login onboarding owner. Unique expiring temporary credential dan audited
reissue disetujui; reissue menghasilkan kode baru serta merevoke kode/session lama,
bukan membaca plaintext password. Shared Employee password, reversible password
storage, dan password retrieval API dilarang. Phase H kini menyediakan Employee-owned
selection serta read-only identity/account eligibility preview; Platform/Auth belum
membuat credential atau mengubah onboarding. Credential mutation tetap menunggu Phase
K–L dan regression gate.

Production deployment dari `main` memakai `deploy.sh` executable yang versioned.
Script menolak checkout kotor/deploy paralel, memakai SQLite native backup yang
divalidasi, memberi immutable image per commit, melakukan health/database gate, dan
memulihkan image aplikasi sebelumnya bila release baru gagal. Restore database dan
migration/cutover domain tetap tindakan terpisah yang membutuhkan keputusan eksplisit.
Build context Docker dibatasi oleh `.dockerignore`; `.env`, database, upload, backup,
test, dan dokumentasi tidak disalin ke image. Data produksi tetap berada di mount
`/opt/hris-saas-data`, bukan di checkout Git.

Approval Routing Phase 0–7 menyediakan local implementation additive dan default-off berupa
registry approval type/route/permission tunggal, policy ber-version dengan
precedence `SITE -> CLIENT -> TENANT -> legacy_current`, approver assignment
primary/backup berperiode, task/step snapshot, CAS dan request-key idempotency,
immutable event, SLA escalation tanpa auto-approve, permissioned Admin takeover,
serta consistency detector yang tidak menulis status owner domain. Phase 3 menambah
adapter `leave_absence` default-off, responsibility Kepala Regu efektif, canonical
roster-derived coverage requirement, idempotent link ke planned Duty Coverage, dan
candidate/consent command dengan CAS/rollback. Routing tidak mengambil alih authority
Leave, Attendance, Timesheet, Overtime, Duty Coverage, Employee, atau Payroll.
Belum ada Supervisor endpoint/UI/redirect, policy aktif, atau tenant rollout;
workflow existing tetap `legacy_current` sampai opt-in. Phase 6 menyediakan workspace
Supervisor terbatas dan Phase 7 menambahkan callback-owner adapter Attendance
regularization, Timesheet, normal/high-risk Overtime, Movement, dan Rehire dengan
legacy-bypass guard. Policy tenant, external rollout, dan final Payroll control tetap
belum diaktifkan.
