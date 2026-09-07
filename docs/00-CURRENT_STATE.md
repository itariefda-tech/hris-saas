---
title: HRIS SaaS Current State
document_type: canonical
status: ACTIVE
module: repository
owner: platform
last_verified: 2026-09-07
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/legacy-documentation/root-architecture.md
  - docs/07-EVIDENCE/regression-reports/progress_updated_moudul_HRIS_Enterprise_outsource.md
code_references:
  - app.py
  - services/
  - models/
  - migrations/
  - tests/
---

# HRIS SaaS Current State

This is the first implementation-context document. It is intentionally short; details belong in the linked canonical module documents.

## Project and architecture

The repository is a Flask HRIS/workforce SaaS application. `app.py` remains the runtime composition root and owns substantial legacy-compatible routing and additive schema initialization. Extracted services currently own Employee, Assignment, Organization, and PKWT behavior. SQLite is the locally verified database; PostgreSQL production cutover is not proven by this checkout.

All business data must remain tenant-scoped. Tenant/package/module/permission gates are platform concerns; employee identity, assignment history, schedule resolution, attendance, timesheet/overtime, and payroll each retain separate owners.

## Module state

All active modules are summarized in [03-MODULE_STATUS.md](03-MODULE_STATUS.md). The detailed implementation authorities are under [05-MODULES/](05-MODULES/README.md).

Current active concerns are limited to:

- Project Workspace Batch 4 technical implementation is complete locally as a read-oriented application context
  over canonical Site. It adds an authorized Projects directory, URL-carried tenant/Site/
  Client context, Overview readiness projection, Workforce/Position views, Project Setup,
  scoped links to existing Assignment and PKWT flows, Scheduling/Roster/publication
  projection, exact-Site Attendance/Leave operational projection, period-local Work Time,
  Payroll readiness over the canonical authority chain, Project operational Reports, and
  exact-Site Attendance CSV. No business schema, migration, Project-specific writer, or
  alternate domain owner was added. Focused tests are 20 PASS plus 19 PASS in canonical
  Timesheet/Overtime/Payroll/UI regression;
  desktop/mobile and operator parity UAT remain pending, and no release was performed.
- Android Mobile Phase A1 backend foundation is implemented locally and default-off.
  `/api/v1/mobile` now exposes opaque-token login/rotation/logout/device-session,
  self/bootstrap, compatibility metadata, and same-user receipt-status primitives.
  Only token/install/security-state hashes persist; refresh ancestor reuse revokes its
  family, refresh/logout are bound to their device session, direct-peer login throttling
  cannot be bypassed by a caller forwarding header, current User/tenant/Employee state
  is revalidated, and three active device sessions require explicit replacement. The additive migration and backend-
  owned OpenAPI V1 contract do not add Android source or Attendance mutations and do
  not change browser-cookie/CSRF auth. Local A1 security review plus Employee/Assignment/Attendance/
  Supervisor regression is green. The separately authorized Android repository has A2
  build/device-smoke evidence and an A3 local auth/bootstrap foundation: HTTPS-only client,
  process-memory access token, Keystore-encrypted refresh/session/cache, serialized refresh,
  fail-closed revocation clearing, cached/offline and update-required states. A3 Android unit
  tests (2 PASS) and the default-off backend Mobile API suite (12 PASS) are green; its debug APK
  installed and cold-launched on one Android 13/API 33 device. External enablement, deployment,
  production/pilot use, and live-login UAT remain unauthorized; A2 API 26/current-device matrix
  and A3 live endpoint/device acceptance remain pending.
- Approval Routing/Delegation Phase 0–7 local implementation selesai secara
  additive dan default-off. Foundation registry/policy/assignment/CAS/event/SLA/
  takeover, Leave/Duty Coverage layered flow, Supervisor workspace, serta adapter
  Attendance correction, Timesheet, normal/high-risk Overtime, Movement, dan Rehire
  terhubung ke owner domain masing-masing. Tidak ada policy tenant aktif, rollout
  eksternal, atau final Payroll control; ADR-005 dan canonical Roster authority tetap
  dipertahankan.
- Assignment & Deployment canonicalization: Phase 0 plus Employee Readiness Phase A–B,
  canonical identity Phase C, Employee-owned UI/API Phase D, and PKWT/downstream
  convergence Phase E, plus regression/local UAT Phase F are complete locally.
  Shared readiness drives Summary
  and explicit atomic activation; Assignment service/repository are Employee-first,
  legacy User input is a measured adapter, and a tenant-safe schema runner has rehearsed
  mandatory `employee_id`, optional User relation, FK/tenant/overlap guards, atomic
  ambiguity rollback, and pending bridge preservation on disposable data. The guarded
  non-disposable cutover completed on 2026-08-29 with 35 canonical Assignments,
  zero Assignment blocker/FK violation, unchanged operational row counts, and the
  exact 878-violation historical Employee-child baseline preserved. Assignment selector/form/create/update/list/reload
  now use Employee ID, expose safe eligibility corrections, and retain Employee without
  User. Create Assignment now supports checkbox-based bulk Employee selection: one shared
  placement context creates individual Assignment rows in a single guarded transaction,
  and any tenant/readiness/availability failure rolls back the full batch. Assignment
  position input is now a required tenant-safe dropdown from active Structure Position;
  its canonical name persists as the dated `job_title` snapshot. PKWT now requires exact Assignment Employee ID and contained Assignment/
  employment periods. Attendance account linkage, Work Plan, Organization reporting,
  and coordinator routing are Employee-first; Timesheet/Overtime/Payroll retain the
  ADR-005 authority chain. Chromium hard-reload, concurrent activation, migration/
  history preservation, Employee with/without User, and Import Review -> Draft ->
  activation -> Assignment handoff are proven in a final 122-pass gate. Target schema,
  backup/recovery evidence, HTTP smoke, and deployment are complete; operator business
  UAT and remediation of the unrelated historical Employee-child FK baseline remain.
- Organization Client Create/Edit now requires only `Nama Client`. Legal identity,
  address, office contact, PIC, and notes may be completed later; a minimal Client stays
  tenant-scoped, active by default, and available as the parent source for Site/Project.
- Admin Overview and Employee Dashboard V2 connectivity hardening is deployed online.
  A tenant admin Overview now scopes Client, Site, Employee, Attendance, operational
  summary/alerts, audit log, and Calendar widget reads to the authenticated tenant;
  platform-global reads remain explicit to the Platform Owner, and Calendar helpers
  can additionally enforce Client scope. Employee V2 active Assignment resolution now
  follows the canonical assisted-account relation
  `employee_account_provisionings.user_id -> employee_id -> assignments.employee_id`
  when an Employee-first Assignment has no `employee_user_id`. It does not mutate
  Assignment history or fall back to email identity. This path requires the already
  deployed Phase C schema where `employee_user_id` is optional. Runtime image
  `820a6ae0d8c6` passed local/public HTTP and database postflight. A subsequent local
  closure on 2026-08-30 removes operational Employee/email identity lookup, rejects
  future/expired Assignment fallback, and proves Admin Assignment -> Employee hard
  reload plus Employee GPS Attendance -> Admin KPI refresh in two independent browser
  sessions. The code is deployed online at `792bdbf081d7` with backup/integrity/FK
  postflight green; short operator UAT remains pending.
- Employee import XLSX remains create-only, but validated rows now enter a 30-day
  tenant-scoped review buffer. Upload never creates Employee rows; an authorized
  reviewer filters/selects candidates, may discard an entire unpromoted batch to
  repair and re-upload its workbook, and promotes only `NEEDS_REVIEW` candidates
  atomically per Employee Draft. Discard removes private staging but never Employee
  rows and retains a safe batch tombstone. Local service, route, migration, reload, and Chrome
  E2E evidence are complete; target-environment rollout evidence remains external.
  The default download is template v4: `email` and `phone` match Add Employee,
  ambiguous `personal_email` is absent, required contact and marital fields no longer
  receive fallback placeholders, workbook-side validation catches common entry errors,
  and manifest values are forced to text. Signed v1-v3 workbooks remain compatible.
  A filled v4 operational workbook exposed a false-rejection boundary: missing
  worksheet dimensions and materialized blank styled rows were rejected before valid
  domain data was evaluated. External rollout remains HOLD while Phase 12 forensic
  audit records a deterministic synthetic reproduction and
  frozen v1–v4 field/owner/validator matrix. Phase 13 technical field/vocabulary/
  instruction contract now records Add Employee parity, exact parent/reference rules,
  restricted-data wording, and operator-safe workbook Instructions; Product/HR copy
  review is pending. Phase 14 local generator engineering is also technically green:
  fresh v4 workbooks keep only header plus example as physical rows, expose the official
  row-3001 entry/filter range without materializing blank cells, preserve leading-zero
  identifiers, and round-trip a 32-Employee synthetic fixture with zero domain error.
  The user has confirmed download/open comfort but explicitly skipped manual
  validation, so Phase 14 remains IN_REVIEW. Phase 15 parser resilience is complete
  locally: dimensions are reconstructed only in memory, blank formatted noise is
  warning-only, physical/effective/Employee/child accounting and parser telemetry are
  separate, and sparse/out-of-contract values plus security/resource excess remain
  blockers. Phase 16 actionable repair UX is now complete locally: the workspace
  separates blocker/warning/safe-normalization summaries. Accepted parser
  normalizations are now grouped as one non-actionable status and excluded from the
  operator error report, while all audit rows remain retained. Existing Employee
  collisions explicitly preserve the create-only contract and direct updates to a
  separate workflow. The workspace shows safe issue location, label, cause and repair action, supports filtered formula-safe XLSX/CSV reports,
  offers a fresh template for stale/expired/unsupported cases, and persists warning
  acknowledgement without Employee mutation. Phase 17 automated compatibility,
  security, performance, full non-browser, and Chromium gates are green locally,
  including v1–v4/openpyxl semantics, 32 Employee/full child-sheet, and 20.000
  styled-row noise fixtures. It remains IN_REVIEW until Excel macOS/Windows and
  LibreOffice compatibility evidence (or a supported-product decision) is recorded.
  Phase 18 local synthetic rehearsal is complete, including controlled pilot,
  backup/restore, kill switch, and the Import Draft -> explicit activation ->
  Assignment handoff. Target UAT and external rollout remain HOLD pending a named
  non-production target, owners, target-native recovery proof, and sign-off.
  Production Assignment identity cutover is now complete. Its read-only audit
  classified 878 pre-existing violations across 12 Employee-child FK groups and found
  zero Assignment FK violation. The cutover preserved that exact fingerprint rather
  than repairing or hiding unrelated data-quality debt.
- The follow-up Employee-child integrity audit confirms that the 878 violations are
  811 orphan rows left by two Platform Owner tenant-wipe cycles affecting the same 32
  logical Employees. The active wipe path disables foreign keys, removes Employee
  parents before child tables that lack `tenant_id`, and commits without an FK
  postflight. Normal Employee UI does not render these old-ID rows, but sensitive data
  remains retained. No production data was changed by the audit. Both tenant wipe
  endpoints are now contained online; conflict-aware recovery remains a separately
  approved data operation. See the
  [read-only audit evidence](07-EVIDENCE/migration-verification/20260829-employee-child-fk-data-integrity-audit.md).
- P0 tenant-wipe containment is deployed online at immutable image `df4637a8616f`.
  The shared wipe boundary now returns
  a non-mutating `TENANT_WIPE_CONTAINED` result, both legacy POST routes remain
  permission-guarded but cannot delete, and the Platform detail UI has no destructive
  form. Disposable Employee-child/FK and Platform access regression is green at 14
  PASS plus 3 deployment-contract PASS. Target backup/live integrity are `ok`; both
  preserve the exact 878-FK fingerprint and three historical wipe events. Historical
  FK remediation remains separate. See
  [containment evidence](07-EVIDENCE/migration-verification/20260829-tenant-wipe-p0-containment.md).
- A separate Platform Owner `Back to Factory` database reset is implemented locally
  under Platform Setup. It does not reopen either contained tenant-wipe route. Every
  reset requires CSRF, a single-use ten-minute nonce, current bootstrap-owner password,
  an acknowledgement checkbox, an exact WIB-dated phrase, and a final browser prompt.
  SQLite backup is mandatory before mutation; its dated filename, integrity, FK/table/
  tenant fingerprint, SHA-256, and mode-`0600` artifact are verified first. A clean
  database is built and validated separately before replacing the active database;
  failed live postflight restores the backup automatically. Customer tenants and
  operational data become empty while the canonical `default-operator` tenant and one
  global Platform Owner remain. Seed/demo flags must already be disabled, all sessions
  are invalidated by the reset, and the initiating browser is logged out. This code is
  not deployed by the local implementation task.
- Product-facing Indonesian UI copy now uses `Akun Bisnis` for the customer account,
  independent of whether its commercial model is subscription or perpetual purchase.
  Canonical internals remain `tenant`/`tenant_id` across schema, routes, services,
  permission scope, audit data, and API contracts; `Organisasi` remains the separate
  Organization Structure domain label.
- P1 Employee-child conflict-aware recovery rehearsal is complete on a restricted local
  copy of the verified production backup. The deterministic PII-safe manifest preserves
  the 64-old-ID -> 32-current-Employee mapping and exact 308/359/74/3 plus 67-history
  classification. Exact-delete commit-copy, exact rollback, deduplicated orphan-only
  merge rollback, and history parent/snapshot rewrite rollback all passed with source
  checksum/fingerprint unchanged. The utility also rejects source/hardlink/symlink,
  production-root, and unconfirmed mutation targets. The 359 modified rows collapse to
  212 decision groups;
  the 74 orphan-only rows collapse to 62 groups because 12 Education pairs are identical.
  Production cleanup remains HOLD pending data-owner decisions. See
  [rehearsal evidence](07-EVIDENCE/migration-verification/20260830-employee-child-fk-recovery-rehearsal.md).
- P1-A controlled data-owner decision-pack engineering is complete locally against the
  freshly synchronized repository mirror. A private mode-`0600` workbook exposes only
  the review evidence needed for 212 modified groups, 62 orphan-only groups, 3
  ambiguous cases, and one class policy covering 67 history events. Its PII-safe
  companion manifest binds every displayed row to source/recovery/evidence digests;
  validation rejects edited evidence, invalid candidate selection, formulas, missing
  metadata, and incomplete approval when strict mode is requested. The untouched
  template correctly reports 278 pending decisions and explicitly grants no production
  mutation authority. See the
  [P1-A evidence](07-EVIDENCE/migration-verification/20260830-employee-child-data-owner-decision-pack.md).
- Employee bulk selection Phase H, Movement Phase I, Resign/Archive Phase J,
  assisted account provisioning Phase K, dan first-login onboarding gate Phase L
  selesai secara lokal. Runtime mempunyai
  current-page `Pilih`, persisted/versioned/idempotent
  batch, atomic canonical Movement `DRAFT`, shared single/bulk Resign transaction owner,
  financial/impact preview, lifecycle/account disable, serta dependency-safe soft
  Archive dengan typed confirmation. Phase K menambah Platform/Auth-owned atomic
  provisioning, exact tenant/role/email guard, password sementara unik 16 karakter
  yang berlaku 72 jam dan hanya tampil sekali, audited reissue dengan session
  revocation, serta status `Unregistered`, `Setup pending`, `Ready`, dan `Disabled`.
  Assisted account `Setup pending` kini hanya dapat membuka `/account/setup`, status,
  photo, password, asset, dan logout. Foto referensi camera/upload wajib mendahului
  forced password change; completion mengonsumsi credential, mengubah provisioning
  menjadi `READY`, mencabut sesi lama, membuat sesi/CSRF baru, lalu membuka dashboard.
  Direct URL/API, expiry, tenant/identity mismatch, disabled User, concurrent login,
  dan reset tanpa completion tetap fail closed. Foto tersebut bukan verifikasi
  biometrik atau bukti Attendance. Hard delete tidak tersedia pada Admin List Employee dan child/history tetap
  dipertahankan. Admin dapat membuat kode baru tetapi tidak pernah membaca password
  existing. Phase M technical closeout selesai lokal pada 2026-08-26 dengan satu run
  unik 83 PASS, 0 FAIL, 0 SKIP yang mencakup Phase H–M, Chromium desktop/mobile + hard
  reload, Assignment/PKWT, Attendance→Payroll, migration/backup/restore disposable,
  serta scan retensi password/log. Commit `e521c4d` dipromosikan ke `main` dan
  dideploy online pada 2026-08-26 melalui `deploy.sh`: SQLite backup konsisten,
  local/public HTTP 200, integrity `ok`, dan FK baseline 878 tidak bertambah.
  Deploy tidak menjalankan migration/cutover domain; additive table assisted account
  dibuat hanya saat alur pertama dipakai. Controlled UAT tetap membutuhkan operator
  dan sign-off, tetapi code release untuk UAT sudah tersedia online.
  Auto-provisioning
  legacy pada Add Employee/Internal HO tetap menjadi convergence target yang terukur
  dan tidak dihidupkan sebagai owner baru. Legacy Client
  Dashboard removal juga belum dikonvergensikan ke archive owner dan tetap menjadi
  concern terpisah. Tidak ada migration non-disposable, deployment, atau external
  account mutation yang dilakukan untuk Phase L.
- Rotation & Crew external pilot evidence; RCR-0 through RCR-5 and local disposable rehearsal are complete.
- Rotation & Crew now has a local additive `Perubahan Terjadwal` workflow for future
  Client/SO-requested Crew membership moves and swaps. It preserves ADR-004 by using
  workflow tables only for preview/approval/audit evidence and atomically applying
  approved membership plus eligible `rotation_template` roster changes to
  `employee_rosters`. Separate requester/approver, checksum/revision, tenant/site,
  future-date, Assignment, Final/publication, Attendance, and exception-source guards
  are enforced. Production code and the additive workflow schema were activated at release
  `06487b285a14` on 2026-08-29. Migration kept the historical FK baseline unchanged
  at 878 and both workflow tables started empty; first real two-actor operator UAT
  remains pending.
- Duty Coverage Phase 0–9 and the Phase 10 controlled local tenant-19 rollout are
  complete through atomic planned
  and emergency apply into canonical `employee_rosters`, controlled retained-lock
  off-day override, retrospective review, and the tenant/permission-gated Roster
  workspace. Phase 7 adds exact pre-evidence recovery, emergency-review gating,
  immutable recovery events, and actionable Attendance/Timesheet/Overtime/Payroll
  denials. Phase 8 adds tenant/site security-denial telemetry with opaque case
  digests, consistent PII redaction, a tenant-scoped metrics/alert and consistency
  snapshot, and proof-bound stale apply-claim recovery that never mutates Roster.
  Phase 9 adds a durable tenant-scoped notification outbox with bounded retry,
  repeated-failure alerts and operator CLI, expanded Chromium blocker/race/retry
  proofs, calibrated 1,000-candidate/apply performance, and disposable
  migration/backup/restore rehearsal. The authorized tenant 19 local rollout
  proves the effective feature gate,
  workspace/operations access, native SQLite backup/restore, kill switch, and
  planned/emergency pilots using tenant ID 19 on disposable data. The active
  tenant database remains at zero Duty Coverage case/event/outbox/roster rows.
  Phase 10 local gates are 2 focused, 57 combined non-browser, 5 Chromium, and 58
  dependency/downstream PASS with 0 FAIL/SKIP. Staging/production, hosted
  scheduler/alerts, target operator feedback, named incident/backup owners,
  PostgreSQL proof, and Product/HR/Operations sign-off remain external. Two
  additional legacy Work Mode baseline fixtures remain red
  because they publish the retired `MOBILE` value without a versioned policy
  snapshot; the canonical database trigger correctly rejects that stale contract
  and Phase 6 does not weaken it.
- Duty Coverage Compensation Phase 0–6 engineering is complete locally. The additive Overtime
  bridge requires exact prior off-day, immutable Duty Coverage/Attendance/Timesheet
  evidence, 480-minute/24-day fallback guards, explicit approval, and locked Overtime
  period. Two-sided reconciliation proves SO origin 19/20 and replacement 21 days
  plus one canonical coverage amount under both Payroll schemes. Paid Leave is not
  converted into absence; `unpaid_leave` remains deductible through the immutable
  `request_kind` snapshot. The Overtime workspace now owns policy authoring, evidence
  review, permission-aware lifecycle actions, source/formula/history reconstruction,
  and tenant-safe CSV export; Duty Coverage only deep-links eligible evidence.
  Phase 6 local gates prove CSRF/IDOR scope, concurrent idempotency, planned and
  reviewed-emergency browser paths, bounded 250-row evidence listing, migration
  rerun, and disposable SQLite backup/restore. A concurrent read-before-create race
  was fixed with a serialized candidate decision while retaining the unique evidence
  constraint. The user-authorized focused closure UAT rerun is green at 8 PASS,
  0 FAIL, and 0 SKIP on disposable SQLite. The final local evidence and operator
  checklist are recorded in the
  [closure/UAT pack](07-EVIDENCE/regression-reports/20260831-duty-coverage-compensation-local-closure-uat.md).
  No production data or policy was mutated. Operator non-production UAT, named
  Product/HR/Operations/Payroll sign-off, and external rollout remain separate gates.
- The next recommended Work Time concern is recorded as the
  [Work Time Exception & Reconciliation Center roadmap](06-EXECUTION/active-roadmaps/work-time-exception-reconciliation.md).
  Phase 0–4 are complete locally. The frozen contract uses an on-read projection,
  stable PII-free exception key plus source revision, source-owned SLA, and computed
  resolution. `GET /api/work-time/exceptions` now projects tenant-scoped Duty
  Coverage, Attendance, Timesheet, Overtime, Payroll, and Approval Routing blockers
  without schema or domain mutation. Permission-specific source omission, cross-tenant
  denial, keyset pagination, zero-write behavior, and a bounded 1.000-Employee fixture
  are proven. Phase 2 now adds the read-only `Perlu Ditangani` Work Time tab with
  period/Client/Site/owner/severity filters, source revision and next-owner detail,
  safe canonical deep-links, hard-reload selection, mobile layout, keyboard focus,
  and retry states.
  Phase 3 now projects canonical due-at/overdue and escalation owner, captures
  immutable Approval Routing SLA events into a tenant-scoped in-app delivery outbox,
  and proves dedupe, bounded retry/backoff, lease recovery, exhausted observability,
  audited reassignment notification, and zero auto-approval. Duty Coverage retains
  its own SLA/outbox. Phase 4 adds the read-only Attendance → Timesheet → Overtime →
  Payroll chain, ready/draft/approved/stale authority states, bounded canonical owner
  history, SO origin 19/20 versus replacement 21/21 reconciliation, and tenant-safe
  CSV with source IDs/versions. `salary_transfer=false`; approved Payroll remains
  immutable and stale authority directs a correction cycle. The Center must not
  become a mutation path or duplicate domain owner. Phase 5 local gates now add a
  90-PASS cross-owner regression, concurrent/deduplicated SLA delivery, restored
  pending-outbox recovery, operational CLI proof, dan controlled synthetic operator
  checklist. Local engineering is complete, while external Product/HR/Operations/
  Payroll sign-off, named hosted scheduler owner, and target non-production pilot
  remain HOLD gates.
- Tenant 19 now has the package-independent Duty Coverage entitlement enabled, and
  the local Mac/Windows development launchers load its global kill switch from
  `.env`. Live checks through Flask and BrowserSync plus Chromium navigation prove
  the Roster child tab and workspace are visible for its HR Superadmin. The UI
  label is now the cross-function term `Penggantian`; `Create / Update` is the
  first Work Schedule child tab and includes the roster list at its bottom. Active
  runtime/config/docs now consistently use `Duty Coverage`, `duty_coverage`,
  `DUTY_COVERAGE_ENABLED`, and `independent_feature_duty_coverage`; the active
  roadmap is [duty-coverage.md](06-EXECUTION/active-roadmaps/duty-coverage.md).
  Phase 6.5 verification is 32 focused PASS, 50 dependency PASS, and 2 browser
  E2E PASS with zero active-source naming residue.
- Production/environment proof that cannot be inferred from local SQLite or automated tests.

## Known blockers and boundaries

- PostgreSQL rehearsal/cutover, hosted deployment, external scheduler registration, and physical-device evidence require external environments.
- Local tests prove only the checkout and environment in which they ran.
- Several modules are `PARTIAL` because runtime foundations exist while external rollout, manual/pilot, or full consumer convergence is not proven.

## Deprecated and forbidden paths

- `docs/90-ARCHIVE/` is historical only and cannot authorize implementation.
- Historical prompts, completion records, and roadmap checklists are not specifications.
- The legacy `attendance` table is not the official Payroll calculation source.
- Rotation/Crew must not become a parallel schedule authority; applied output belongs to canonical `employee_rosters`.
- Assignment/deployment history must not be collapsed into mutable Employee profile fields.
- Do not revive tenant-unsafe global resolution or undocumented compatibility fallbacks.

## Authoritative reading path

1. This document.
2. [03-MODULE_STATUS.md](03-MODULE_STATUS.md).
3. One relevant document under [05-MODULES/](05-MODULES/README.md).
4. Relevant accepted ADR under [04-DECISIONS/](04-DECISIONS/README.md).
5. One active execution document only when working on that concern.
6. Runtime code, schema, migration, and tests, which override documentation drift.
