---
title: SaaS Platform
document_type: canonical
status: ACTIVE
module: saas-platform
owner: platform
last_verified: 2026-09-16
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/completed-roadmaps/SAAS_TRANSFORMATION_ROADMAP.md
  - docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/00-product-positioning.md
code_references:
  - app.py
  - deploy.sh
  - services/approval_routing/
  - services/account_provisioning.py
  - services/mobile_api.py
  - contracts/mobile/openapi-v1.yaml
  - migrations/20260817_approval_routing_phase2.sql
  - migrations/20260831_mobile_api_foundation.sql
  - tests/test_approval_routing_phase2_foundation.py
  - tests/test_workforce_saas_phase2_3_baseline.py
  - tests/test_admin_employee_v2_connectivity.py
---

# SaaS Platform

Owns tenant registration/provisioning, package and subscription state, module availability, role/permission/scope governance, API keys, onboarding gates, platform-owner management, and tenant administration.

`Tenant` remains the canonical internal architecture term for schema, identifiers,
routes, services, audit fields, and API contracts. The product-facing Indonesian UI
uses **Akun Bisnis** because the customer relationship may be subscription-based or a
perpetual purchase. This is a presentation vocabulary boundary only: license/commercial
model does not change tenant isolation, and implementation must not rename `tenant_id`,
database tables, endpoints, permission scope, or integration contracts merely to match
the UI label. `Organisasi` remains reserved for the Organization Structure domain.

Active persistence includes tenants, clients, sites, package/subscription/module tables, roles/permissions/scopes, API keys/usage/integrations/webhooks, registration requests, company profiles, audit/security/operational tables, and platform background-job records.

During controlled UAT, the public-login **Daftar Akun Bisnis** panel is deliberately
opened only after three consecutive clicks within 700 ms. This is a client-side
access gate for the UAT surface; it does not change the tenant-registration routes,
API contract, persistence, or Platform Owner approval/provisioning workflow.

Company Profile completion can gate tenant admin workflows. Tests must establish it before interpreting a redirect as a module failure. Package/module enablement never replaces permission and tenant-resource checks.

## Platform Owner access decisions

`/platform/tenant-requests` is the Owner approval center for public registration
and access changes to an existing trial Akun Bisnis. Registration remains pending
until Owner approval provisions the trial. A failed provision before tenant creation
remains pending; a failure after partial tenant creation is recorded as
`provision_failed` with `failed_tenant_id` and cannot be retried blindly. The legacy
registration route claims a `provisioning` state with compare-and-set before work,
so simultaneous Owner actions cannot each start a new tenant.
The legacy
onboarding form cannot consume a registration request ID to bypass review. Manual
Owner-created tenants have a separate audit event. Reviewed registration history
cannot be deleted through the old request-delete route. Registration rejection
requires a stored and audited reason.

Initial tenant admin provisioning now hashes an independently generated random
password for each account. Owner approval and manual onboarding show the plaintext
once in a `no-store` response; it is never placed in flash/session, URL or audit.
Reopening an already converted registration does not reveal the password. Startup
does not silently backfill a missing admin with an undisclosed credential; Owner
can revisit the converted registration to initiate recovery.

Tenant admins with `manage_subscription` can request an extension or conversion
from `/tenant/onboarding/status`. A request does not grant access. The
`tenant_access_requests` record stores the base subscription, requester, decision,
reason, state, reviewer and applied subscription; one pending request per tenant is
enforced by a partial unique index. Owner approval compares the base subscription
with the current row and commits the request decision and entitlement change in one
transaction. A changed subscription makes the request stale. Owner actions from
`/platform/tenants/<id>` create and decide the same request record as a shortcut.
Subscription activation also marks pending requests against the old subscription
stale within the activation transaction, including verified payment activation.

The valid signed payment webhook continues to activate paid access automatically;
it is not queued for manual Owner approval. Provider signature checks and event
idempotency remain the authorization boundary for this path. An API key is an
integration credential, never proof of subscription approval.

`/platform/tenants/<id>` exposes Owner-only decisions for an existing trial Akun Bisnis:
extend the trial to a later date, activate a dated subscription, or activate a
perpetual entitlement. Each decision requires a reason and the current subscription
ID to reject stale forms. It creates a new current `subscriptions` row and keeps the
prior row as history; the audit log records the actor, reason, and before/after state.
Trial extension updates `subscriptions.current_period_end` and the tenant trial
expiry/status in one transaction. If trial expiry alone restricted onboarding, a
successful extension or conversion restores readiness. Converted subscriptions do not
recalculate onboarding restriction from the historical trial expiry. Owner and tenant
onboarding pages display the current entitlement after conversion.

`subscriptions.access_term` explicitly marks new Owner decisions as `trial`, `fixed`,
or `perpetual`. `legacy` preserves existing subscriptions during the additive schema
upgrade. Fixed and trial entitlements require an end date; perpetual requires active
status and no end date. An Owner conversion may select an allowed package; active
add-ons carry over only when the package stays the same. API keys remain separate
integration credentials and are not created by an Owner access decision. Payment
webhook processing remains a separate activation path. Once an Owner grants a
perpetual entitlement, later payment events may update invoice evidence but do not
replace that entitlement or generate an API key.

Status is `PARTIAL`: local runtime foundations are broad, while production billing/provider orchestration, hosted workers/schedulers, PostgreSQL equivalence, and deployment observability require external evidence.

Android Mobile Phase A1 adds a Platform/Auth-owned, default-off adapter at
`/api/v1/mobile`. It uses opaque 15-minute access tokens, rotating refresh tokens with
30-day idle/90-day absolute limits, family revocation on ancestor reuse, and an
explicit maximum of three active device sessions. Database storage contains hashes,
session/audit metadata, and a security-state fingerprint only; a changed password,
disabled User, tenant drift, or invalid/inactive Employee relation fails closed on the
next request and revokes stale sibling sessions on the next successful login. Refresh
and logout are bound to their device-session identifier; all routes require bounded
version/platform/build metadata; and login throttling uses the direct request peer,
not a caller-supplied forwarding header. The API supplies standardized correlation envelopes, current-user
session inventory/revocation, shallow bootstrap/me projections, semantic-version
compatibility, and generic same-user/tenant idempotency receipts. It does not reuse
browser cookies, weaken CSRF, expose a raw permission dump, or own Employee,
Assignment, Roster, Attendance, Approval, or Payroll rules. The feature remains
disabled unless `MOBILE_API_ENABLED=1`; no external environment was enabled or
deployed. The backend contract authority is
[`contracts/mobile/openapi-v1.yaml`](../../contracts/mobile/openapi-v1.yaml), SHA-256
`a5ed569efb486d8597e286266656575881fe5ead0845f2f2045b7527107693ce`.

The Platform Owner tenant-wipe operation is currently unsafe and must be treated as
fail-closed operationally. Both `/wipe` and `/clean-records` call
`_wipe_tenant_completely`, which disables SQLite foreign keys, deletes Employee parents,
and relies on physical `tenant_id` columns for remaining cleanup. Employee child tables
scoped only through `employee_id` survive, and the function commits without an FK
postflight. Three historical wipe events explain the current 878 Employee-child FK
violations across 811 rows. The danger-zone UI's complete-cleanup claim therefore does
not match runtime behavior. See the
[read-only integrity audit](../07-EVIDENCE/migration-verification/20260829-employee-child-fk-data-integrity-audit.md).
No production cleanup has been performed. P0 containment is deployed at
`df4637a8616f`:
the shared function returns `TENANT_WIPE_CONTAINED` without a write transaction, both
POST routes remain permission-guarded but non-mutating, and the detail UI exposes no
destructive form. Fourteen disposable Employee-child/FK and Platform access tests are
green plus three deployment-contract tests. Target backup and live integrity are `ok`,
the exact 878-FK fingerprint and three historical wipe events are unchanged, HTTP
local/public is 200, and recent error markers are zero.
See the
[containment evidence](../07-EVIDENCE/migration-verification/20260829-tenant-wipe-p0-containment.md).

Platform Setup now has a separate local-only `Back to Factory` operation for resetting
the complete SQLite database. It is not a replacement implementation for `/wipe` or
`/clean-records`; those tenant-scoped paths remain fail-closed. The global operation is
available only to the configured bootstrap Platform Owner and only while seed/demo
bootstrap is disabled. Its POST boundary requires CSRF, a single-use ten-minute nonce,
the current owner password, an acknowledgement checkbox, the exact WIB-dated phrase,
and a final browser confirmation. Before mutation it creates a mode-`0600` backup named
`factory-reset-before-YYYYMMDD-HHMMSS-WIB.sqlite3`, verifies source/backup integrity and
the FK/table/tenant fingerprint, and records SHA-256. It then builds the factory database
on a separate temporary SQLite file, verifies zero FK violations, zero customer tenants,
zero operational Client/Site/Employee/Assignment/Attendance rows, the canonical
`default-operator` tenant, and exactly one global bootstrap owner before replacing the
active database. A failed live postflight restores the verified backup automatically;
the maintenance lock returns HTTP 503 to concurrent requests. Successful completion
records the reset mark and backup fingerprint in the new audit database, clears cached
report state, invalidates database-backed sessions, and logs out the initiating browser.
Uploads are intentionally outside this database-only operation. Local implementation
does not constitute deployment or authorization to exercise the reset on a non-disposable
target.

Admin Overview connectivity hardening on 2026-08-29 removes implicit global reads for
tenant admins. Client, Site, Employee, Attendance check-in count, operational
summary/alerts, audit log, and Calendar schedule/task/event/alert projections now
carry the resolved tenant scope. Calendar helpers can additionally enforce Client
scope. Platform-global Overview behavior remains available only when the authenticated
role is Platform Owner. Regression includes cross-tenant HTTP assertions and Chromium
mobile proof with no foreign labels, JavaScript error, or horizontal overflow.
The connectivity code and guarded Assignment Phase C cutover are online at immutable
runtime `820a6ae0d8c6`; local/public HTTP returned 200, unauthenticated Admin/Employee
boundaries returned 302/403, and recent runtime error markers were zero.

Employee assisted-account Phase K kini mempunyai Platform/Auth credential owner secara
lokal. Service membuat exact-tenant User Employee melalui atomic batch dengan password
acak unik 8 karakter yang berlaku 72 jam, mengembalikan plaintext sekali dengan
response `no-store`, dan hanya menyimpan hash/expiry/revision/audit metadata. Audited
reissue menghasilkan kode baru, merevoke kode dan session lama, dan tidak membaca
password existing. Shared Employee password, reversible password storage, dan password
retrieval API dilarang. Employee-owned selection/eligibility tetap memasok identity
snapshot; provisioning tidak mengambil alih Employee lifecycle atau Assignment.
Reset oleh superadmin juga menerima akun `READY` dan registered legacy yang aktif.
Legacy identity harus cocok secara unik berdasarkan work email canonical, role
Employee, dan tenant sebelum ditambahkan ke `employee_account_provisionings` dalam
transaksi reset yang sama. Relasi assisted existing tetap authoritative dan tidak
di-resolve ulang lewat email bila invalid. Reset mengembalikan `SETUP_PENDING`,
mempertahankan foto, mencabut sesi/password lama, dan mengeluarkan password sementara
sekali tanpa email; onboarding existing mewajibkan password baru sebelum akses operasi.
Platform/Auth Phase L kini menyediakan onboarding-only allowlist untuk assisted User
`SETUP_PENDING`. First landing meminta reference photo via camera/upload sebelum forced
password change; completion mengonsumsi credential, menandai provisioning `READY`,
mencabut sesi aktif, dan membuat session record serta CSRF baru. Direct operational
URL/API, expired credential, invalid tenant/identity, disabled User, stale concurrent
session, serta password reset tanpa completion ditolak server-side. Reference photo
tidak dicatat sebagai biometric verification atau Attendance proof. Non-disposable
migration, deployment, dan external account mutation tetap HOLD sampai Phase M evidence
dan explicit approval. Phase M technical evidence kini lengkap lokal: 83 test unik
Phase H–M plus Assignment/PKWT/Attendance/Payroll lulus, pre-migration backup dan restore
disposable terbukti, dan password sementara/final tidak tertahan pada database dump,
audit/event payload, atau captured log. Controlled target UAT, non-disposable migration,
deployment, dan external account mutation tetap memerlukan target-native recovery proof,
named owner/sign-off, serta explicit approval.

Code release `main@e521c4d` dideploy online pada 2026-08-26 melalui `deploy.sh`.
Script membuat backup SQLite konsisten, menjalankan health lokal/publik, dan memastikan
integrity `ok` serta FK violation tidak melebihi baseline 878. Tidak ada migration/cutover
domain atau User/Employee mutation dalam deployment; assisted-account table tetap
additive/lazy sampai alur UAT pertama yang berwenang dijalankan.

Production deployment dari `main` memakai `deploy.sh` executable yang versioned.
Script menolak checkout kotor/deploy paralel, memakai SQLite native backup yang
divalidasi, membuat target snapshot baru secara atomik dengan mode `0600` tanpa pernah
menimpa snapshot yang sudah ada, memberi immutable image per commit, melakukan health/database gate, dan
memulihkan image aplikasi sebelumnya bila release baru gagal. Restore database dan
migration/cutover domain tetap tindakan terpisah yang membutuhkan keputusan eksplisit.
Preflight dan backup SQLite berjalan dari host sebelum pergantian container; validasi
integrity/FK setelah startup berjalan di container aktif melalui mount `/data/presensi.db`
agar memakai konteks akses yang sama dengan aplikasi saat beroperasi.
Build context Docker dibatasi oleh `.dockerignore`; `.env`, database, upload, backup,
test, dan dokumentasi tidak disalin ke image. Data produksi tetap berada di mount
`/opt/hris-saas-data`, bukan di checkout Git.

Local production contract per 2026-09-09 memakai `/healthz` untuk mengecek koneksi
database dan kesiapan storage tanpa membuka path/count operasional. Alias `/health`
memberikan payload minimal yang sama. Deploy memaksa `FLASK_SECRET` minimum 32 karakter,
secure session cookie, seed/demo/debug nonaktif, serta memasang database, upload,
generated PKWT, dan Employee Import staging di bawah `/opt/hris-saas-data`. Gunicorn
mengirim access/error log ke stdout/stderr. Backup deploy tetap database-only dan berada
pada failure domain host yang sama; off-host backup untuk database dan file, restore
owner, reverse-proxy proof, serta hosted scheduler masih merupakan gate operator, bukan
claim local implementation.

Operational release tooling is implementation-ready but not target-activated.
`deploy.sh --preflight [ENV_FILE] [DATA_DIR]` validates the production environment,
persistent roots (including probe create/remove pada direktori backup), and SQLite
integrity without printing secrets. The tracked
`.env.production.example` is deliberately rejected until its secret placeholder is
replaced. `scripts/production_backup.py` creates a SQLite-safe snapshot plus
upload/generated/import file archive, checksum, configurable `file:` or `rclone:`
transfer, remote verification, bounded local retention, archive verification, and a
fully disposable restore rehearsal. Linux host templates under `ops/systemd/` provide
non-overlapping core job timers and a daily off-host backup timer; copying/enabling
them, configuring the remote and encrypted transport/storage, and checking their
journal remain explicit operator actions.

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
Pada checkpoint Phase 3 belum ada Supervisor endpoint/UI/redirect. Current Phase 6
menyediakan workspace Supervisor terbatas dan Phase 7 menambahkan callback-owner
adapter Attendance regularization, Timesheet, normal/high-risk Overtime, Movement, dan
Rehire dengan legacy-bypass guard. Policy tenant belum aktif, sehingga workflow existing
tetap `legacy_current` sampai opt-in; external rollout dan final Payroll control juga
tetap belum diaktifkan.

Field Supervisor Batch 1 menambahkan route `coordinator_primary` untuk keputusan
final DANRU yang tetap berpersona Employee dan route `admin_direct` untuk fallback
pusat. Mandat Site hanya dapat dibuat dari diagnostik READY yang membuktikan rantai
Position Reports To dan leader Roster Group pada tanggal efektif. Employee mobile
menerima capability `team_approvals`; keputusan dengan pengganti mengesahkan Leave,
Duty Coverage, dan Apply ke `employee_rosters` dalam satu transaksi. Seluruh jalur
tetap default-off dan memerlukan opt-in tenant/policy.

Field Supervisor Batch 2 menambahkan route `coordinator_or_admin`. Route ini memakai
mandat DANRU aktif pada Site/Client, tetapi membentuk step `ADMIN` dari assignment
pusat yang sudah dikonfigurasi bila mandat tidak tersedia, kedaluwarsa/direvoke,
user DANRU nonaktif, atau DANRU adalah requester. Mandat dapat direvoke dengan alasan
teraudit. Takeover sesudah SLA memindahkan pending step kepada actor pusat yang juga
memiliki permission keputusan Leave, lalu actor tersebut dapat melanjutkan linked
Leave/Duty Coverage sampai keputusan owner domain. Approval pusat mengembalikan
handoff ke workspace Duty Coverage untuk pencarian pengganti.

Control plane menyediakan read model laporan tenant-scoped dan unduhan CSV. Read
model menggabungkan Approval Routing, Leave, linked Duty Coverage, dan emergency
case tanpa menjadi writer baru; klasifikasinya membedakan prior request, pending
prior request, late request, pending late request, serta no prior request. Timeline
direkonstruksi dari event append-only. Emergency Apply tetap memakai guard Duty
Coverage existing, explicit confirmation, dan review retrospektif 24 jam. Jalur ini
tidak membuat sanksi atau mutasi Payroll otomatis.
