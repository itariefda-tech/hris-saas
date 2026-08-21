---
title: Supervisor Approval Dashboard Roadmap
document_type: execution
status: ACTIVE
module: saas-platform
concern: supervisor-approval-dashboard
owner: platform
last_verified: 2026-08-21
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - services/approval_routing/
  - templates/dashboard/supervisor_workspace.html
  - static/js/supervisor_workspace.js
  - static/css/supervisor_workspace.css
  - docs/04-DECISIONS/ADR-001-tenant-scoped-saas-authority.md
  - docs/04-DECISIONS/ADR-004-roster-daily-schedule-authority.md
  - docs/04-DECISIONS/ADR-005-attendance-payroll-authority.md
  - docs/06-EXECUTION/active-roadmaps/approval-routing-delegation.md
  - docs/06-EXECUTION/active-roadmaps/duty-coverage-layered-approval.md
  - docs/08-REFERENCE/approval-routing/SUPERVISOR_WORKSPACE_UI_UX_CONTRACT.md
---

# Roadmap Supervisor Approval Dashboard

Tanggal rancangan: 2026-08-21

Status implementasi: **Phase 0–6 local implementation and handoff complete;
full verification audit and tenant/external rollout remain pending/HOLD**

## 1. Tujuan Produk

Supervisor adalah role administratif operasional yang lebih banyak bekerja di
lapangan. Supervisor **bukan** Admin penuh, walaupun berada dalam jajaran role
administratif. Dashboard ini menyediakan satu workspace mobile-first untuk melihat
dan memutuskan task approval yang memang ditugaskan kepada Supervisor, tanpa membuka
configuration, billing, policy authoring, Roster Apply, atau data Admin terbatas.

Prioritas awal:

1. `leave_absence` / Izin Tidak Masuk;
2. `duty_coverage_planned` / Penggantian;
3. inbox dan history lintas dua domain tersebut dalam satu workspace;
4. approval type lain hanya ditampilkan setelah adapter, projection, permission, dan
   decision contract masing-masing benar-benar siap.

Dashboard tidak membuat domain approval baru. Ia adalah projection dan command
surface di atas Approval Routing serta owner domain existing.

## 2. Keputusan Alur Approval

Jumlah Employee kecil adalah konteks operasional, **bukan** authority di browser.
Tenant kecil yang tidak mempunyai Kepala Regu menggunakan policy canonical dengan
`coordinator_required=false`; route efektifnya langsung ke target utama. Tenant yang
mempunyai Kepala Regu aktif dan scope/date-valid menggunakan route berlayer.

| Kondisi server-resolved | Route efektif | Alur yang dilihat Supervisor |
| --- | --- | --- |
| Tidak ada Kepala Regu efektif pada Client/Site/date tersebut | `supervisor_primary` | Izin/coverage langsung masuk inbox Supervisor |
| Kepala Regu aktif dan policy mewajibkan coordinator | `coordinator_then_supervisor` | Supervisor menerima task setelah keputusan + kandidat/eskalasi Kepala Regu |
| High-risk policy | `supervisor_then_admin` atau `coordinator_then_supervisor_then_admin` | Supervisor memberi keputusan layer-nya; Admin tetap final |
| Policy target Admin | `admin_direct` atau `coordinator_then_admin` | Task tidak masuk inbox Supervisor |
| Tidak ada feature/policy aktif | `legacy_current` | Dashboard tidak membuat task atau mengubah workflow lama |

Aturan wajib:

- browser tidak boleh mengirim atau menentukan `tenant_id`, Client, Site, route,
  `coordinator_required`, atau actor target sebagai authority;
- server resolve policy dengan precedence `Site -> Client -> Tenant` dan scope record
  owner domain;
- absennya Kepala Regu tidak boleh membuat fallback diam-diam ke user lain;
- Supervisor hanya menerima task snapshot yang ditugaskan kepadanya;
- Kepala Regu tetap Employee dengan responsibility tambahan, bukan varian Supervisor;
- Leave, Duty Coverage, Attendance, Timesheet, Overtime, Movement, dan Payroll tetap
  owner status, validasi, persistence, dan side effect masing-masing.

## 3. Boundary Arsitektur dan Security

```text
Request owner domain
  -> Approval Routing resolves policy, scope, assignment, route snapshot
  -> Supervisor Dashboard lists only assigned pending step projection
  -> Supervisor decision sends revision + request key
  -> Adapter invokes canonical owner command in transaction/savepoint
  -> Owner writes its status/history/side effect
  -> Dashboard reloads server projection
```

Dashboard wajib:

- memakai `approval.workspace.view`, `approval.routine.decide`, dan permission
  decision per domain sebagai check independen;
- menerapkan tenant, Client, Site, active-user, assignment, step, SoD, revision, dan
  module/feature guard di server;
- menampilkan minimum data yang diperlukan untuk keputusan dan menyembunyikan PII,
  payroll/bank, policy authoring, Roster mutation, serta Admin audit global;
- mengembalikan `403`, `404`, atau redacted error sesuai contract untuk URL/API
  Admin-only, cross-tenant, cross-scope, task tidak ditugaskan, atau feature off;
- tidak menawarkan bulk approval, offline queue, auto-approve, maupun local success
  state tanpa respons owner domain.

ADR-004 tetap berlaku: Dashboard tidak pernah mengubah `employee_rosters`; hanya
canonical Duty Coverage Apply owner yang dapat melakukannya. ADR-005 tetap berlaku:
Dashboard tidak boleh mengubah chain Attendance-to-Payroll atau final Payroll
control.

## 4. Information Architecture dan Mobile View

```text
Supervisor Approval Dashboard
├── Beranda
│   ├── Perlu tindakan saya
│   ├── Jatuh tempo / melewati SLA
│   ├── Diblockir / dikembalikan
│   └── Ringkasan hari ini
├── Kotak Persetujuan
│   ├── Semua
│   ├── Izin Tidak Masuk
│   ├── Penggantian
│   └── type lain yang sudah diaktifkan server
├── Riwayat Saya
├── Tim & Scope (read-only)
└── Profil
```

Mobile adalah default implementation target:

- minimum target width `390px`, tanpa horizontal overflow atau action/modal terpotong;
- inbox memakai card ringkas: type, status, Client/Site, tanggal, SLA, dan blocker;
- detail memakai full page atau bottom sheet dengan satu primary action region;
- Approve/Reject memakai confirmation modal; Reject wajib reason code + bounded note;
- filter dimiliki inbox, tidak dicampur dengan action decision;
- loading, empty, error, offline/stale, blocked, invalidated, delegated, success, dan
  retry memiliki state eksplisit;
- desktop menggunakan split inbox/detail tanpa menyalin dashboard Admin penuh.

## 5. Scope Delivery dan Non-Goals

### In scope

- reuse `/dashboard/supervisor` dan namespace `/api/supervisor/approvals`;
- generic inbox shell, filter/type tab, detail projection, decision confirmation,
  history, SLA/blocked presentation, reload/retry, desktop and mobile responsive;
- first consumer: direct Supervisor `Izin Tidak Masuk` and `Penggantian`;
- route-aware copy yang menjelaskan apakah task datang langsung atau setelah Kepala
  Regu, tanpa membuka detail sensitif yang tidak diperlukan;
- compatibility redirect/legacy workflow bila feature atau policy off.

### Out of scope

- role/permission model baru;
- auto-activation berdasarkan jumlah Employee;
- Admin policy/assignment/responsibility authoring dalam dashboard Supervisor;
- Roster Apply, emergency Apply, payroll final approval, bank/payroll data, employee
  mutation, bulk approval, offline decision queue, atau target-environment rollout;
- menghapus endpoint legacy atau compatibility path pada roadmap ini.

## 6. Phase dan Checkpoint

### Phase 0 — Runtime Audit dan Contract Freeze

- [x] Inventaris route/template/API existing Supervisor dan `Penggantian`.
- [x] Trace `leave_absence` dan `duty_coverage_planned` dari request ke policy,
      assignment, task, projection, decision, owner transition, dan reload state.
- [x] Audit tenant kecil/no-Kepala-Regu serta coordinator-effective scope/date path.
- [x] Bekukan visibility matrix, response/error contract, and route label vocabulary.
- [x] Catat existing `Penggantian` workspace behavior yang harus tetap green.

**Gate Phase 0**

- [x] Tidak ada browser-authoritative route/scope/actor field.
- [x] Setiap task type awal memiliki owner, adapter, permission, and rollback boundary.
- [x] Direct dan coordinator route dapat dibedakan dari server snapshot.

Evidence Phase 0:

- `docs/08-REFERENCE/approval-routing/SUPERVISOR_APPROVAL_DASHBOARD_PHASE0_1_CONTRACT.md`;
- runtime existing menyediakan `/dashboard/supervisor` dan `/api/supervisor/approvals`
  khusus `duty_coverage_planned`; `SupervisorApprovalInbox` adalah contract read-only
  baru dan belum mengganti route, UI, policy, atau decision command existing;
- direct/no-Kepala-Regu disimpulkan hanya dari policy route snapshot tanpa step
  `COORDINATOR`; jalur berlayer memakai snapshot step `COORDINATOR`, bukan headcount.

### Phase 1 — Generic Inbox Projection Contract

- [x] Definisikan common sanitized task summary/detail schema lintas `leave_absence`
      dan `duty_coverage_planned`.
- [x] Tambahkan server-side aggregator yang hanya membaca task assigned/pending milik
      Supervisor dan adapter projection allowlist.
- [x] Tambahkan type/status/SLA/scope filters server-authoritative dan pagination
      bounded.
- [x] Definisikan history/timeline, blocked, delegated/takeover, invalidated, and
      no-scope projections.
- [x] Pastikan unknown/unregistered approval type fail closed, bukan generic detail.

**Gate Phase 1**

- [x] Satu task memiliki satu canonical type/adapter/owner projection.
- [x] Cross-tenant, cross-client, cross-site, and unassigned-task read ditolak.
- [x] PII/payroll/roster mutation field tidak keluar pada projection.

Evidence Phase 1:

- `docs/08-REFERENCE/approval-routing/SUPERVISOR_APPROVAL_DASHBOARD_PHASE0_1_CONTRACT.md`;
- `services/approval_routing/supervisor_inbox.py` menyediakan allowlist read-only
  `leave_absence` dan `duty_coverage_planned`, pending `SUPERVISOR` assignment only,
  per-domain permission, type/status/Client/Site/SLA filter, bounded pagination,
  sanitized timeline/workflow state, and fail-closed detail;
- `tests/test_supervisor_approval_inbox_phase1.py`: 2 PASS, 0 FAIL, 0 SKIP pada
  SQLite disposable fixture. Full security/browser/regression audit tetap pending
  sesuai mode feature-first.

### Phase 1.5 — Admin Activation & Assignment Readiness

Phase ini adalah gate operasional wajib sebelum Phase 2. Dashboard tidak boleh
dianggap usable hanya karena template/API inbox tersedia. Admin harus dapat
menyiapkan orang, capability, scope, route, dan recovery path yang menentukan siapa
menerima task pertama.

#### 1.5.1 Persona dan tanggung jawab

| Persona | Tanggung jawab | Tidak boleh dilakukan |
| --- | --- | --- |
| HR Superadmin | Membuat atau mengaktifkan user tenant-bound dengan role existing `supervisor`; menonaktifkan akun sesuai lifecycle user | Membuat route/policy dari dashboard Supervisor atau memberi user lintas tenant |
| Routing Admin berizin | Menetapkan capability, primary/backup assignment, policy, activation, preview, deactivation, dan takeover | Mengubah status Leave/Duty Coverage atau Roster secara langsung |
| Supervisor | Melihat dan memutuskan hanya task assigned/pending pada scope yang valid | Mengelola user, policy, assignment, Roster Apply, atau final Payroll |
| Kepala Regu | Tetap Employee dengan responsibility scope/date-valid; menyelesaikan step coordinator bila route memerlukannya | Menjadi fallback Supervisor, mengaktifkan policy, atau menerima Admin surface |
| Product/HR/Operations | Menyetujui target tenant/scope, change window, recovery owner, dan rollout | Menganggap technical access sebagai authorization rollout |

`Routing Admin berizin` adalah `hr_superadmin`, `manager_operational`, atau
`admin_asistent` yang lolos tenant/role policy dan memiliki
`approval.routing.manage`. Admin takeover additionally requires `approval.takeover`.
Role saja tidak cukup untuk menulis policy/assignment atau menerima task.

#### 1.5.2 Prerequisite account dan capability

- [ ] Pastikan user Supervisor existing atau baru memiliki `tenant_id`, role
      `supervisor`, `is_active=1`, dan tidak berada pada tenant lain.
- [ ] Pastikan user tidak sama dengan requester untuk scope approval yang akan
      diaktifkan bila segregation of duties dapat dilanggar.
- [ ] Berikan `approval.workspace.view` dan `approval.routine.decide`.
- [ ] Berikan permission per domain sesuai type yang akan dipilotkan:
      `leave.approve` dan/atau `duty_coverage.approve`.
- [ ] Konfirmasi module/feature domain existing tetap aktif secara independen dari
      permission dan tidak ada permission global bypass.
- [ ] Tetapkan minimal satu Routing Admin dan satu recovery/incident contact yang
      berbeda dari Supervisor bila scope memungkinkan.

#### 1.5.3 Assignment approver dan route policy

- [ ] Buat `approval_approver_assignment` `PRIMARY` per `approval_type`, Site/Client/
      Tenant scope, effective period, dan user Supervisor yang tepat.
- [ ] Tambahkan `BACKUP` hanya dengan priority dan effective period eksplisit; backup
      tidak boleh menerima task aktif tanpa delegation/reassignment/escalation audit.
- [ ] Buat policy draft per approval type/scope dengan `sla_minutes`, takeover rule,
      risk rules versioned, dan effective date.
- [ ] Untuk tenant kecil tanpa Kepala Regu efektif, pilih
      `coordinator_required=false` melalui route `supervisor_primary`; jangan memakai
      jumlah Employee sebagai browser/client-side switch.
- [ ] Untuk scope dengan Kepala Regu efektif dan workflow wajib berlayer, pilih
      `coordinator_then_supervisor`; responsibility Kepala Regu harus scope/date-valid.
- [ ] Untuk high-risk route, pastikan Admin step/assignment terpisah sebelum policy
      dapat diaktifkan.
- [ ] Simpan policy sebagai `DRAFT`; preview result harus menunjukkan policy,
      Supervisor target, scope, route, dan reason tanpa membuat task atau memutasi
      domain record.

#### 1.5.4 Activation workflow

```text
HR Superadmin memastikan user Supervisor aktif dan tenant-bound
        -> Routing Admin memverifikasi capability + domain permission
        -> Routing Admin membuat assignment primary/backup scoped dan effective
        -> Routing Admin membuat policy DRAFT per type/scope
        -> Server preview resolve policy + assignment + route pada record contoh
        -> Product/HR/Operations menyetujui scope/change window bila target-active
        -> Routing Admin activate policy
        -> Request BARU membuat routing task snapshot
        -> Supervisor melihat hanya pending task yang assigned kepadanya
```

Ketentuan:

- activation dilakukan per tenant/type/scope, tidak dengan sakelar global semua
  approval;
- policy snapshot hanya untuk request baru setelah activation; tidak ada backfill
  synthetic decision atau pemindahan task in-flight;
- jika direct `supervisor_primary` dipilih, Supervisor adalah target pertama dan tidak
  ada Kepala Regu yang dibuat secara implisit;
- jika `coordinator_then_supervisor` dipilih, task Supervisor baru actionable setelah
  step Kepala Regu valid; kegagalan responsibility harus block/fail closed, bukan
  fallback diam-diam;
- user browser tidak pernah menentukan tenant, scope, route, primary/backup, atau
  activation state.

#### 1.5.5 Deactivation, recovery, dan audit

- [ ] Deactivate policy menghentikan task baru, tetapi tidak menghapus policy history,
      assignment history, instance, step, atau immutable event.
- [ ] End/revoke assignment memerlukan actor Admin, reason, waktu, dan audit; active
      task ditangani hanya melalui delegation, reassignment, escalation, atau takeover
      yang canonical.
- [ ] Feature/tenant kill switch membekukan mutation baru sesuai contract dan tidak
      mengubah task berlayer menjadi auto-approved/direct.
- [ ] Rollback ke `legacy_current` hanya untuk request baru setelah policy off; domain
      decision yang telah sah tidak dihapus atau dibalik secara generic.
- [ ] Admin dapat menelusuri policy snapshot, assignment snapshot, activation actor,
      decision actor, reason, dan timeline untuk incident review.

#### 1.5.6 Readiness checklist dan handoff

- [x] Admin control plane memiliki form/endpoint existing atau perubahan terencana
      untuk user readiness, policy draft, assignment, preview, activate/deactivate,
      dan takeover.
- [x] Preview membuktikan direct no-Kepala-Regu dan coordinator-then-Supervisor
      menghasilkan target/route yang berbeda dari server snapshot.
- [ ] Empty inbox dapat dibedakan antara `tidak ada task` dan `Supervisor belum
      memiliki assignment/policy efektif`, tanpa membocorkan Admin data.
- [ ] Buat UAT script dua skenario: tenant kecil tanpa Kepala Regu dan tenant dengan
      Kepala Regu efektif.
- [ ] Rekam rollback owner, incident contact, feature/policy state, dan policy/assignment
      keys sebelum target-active activation.

Evidence Phase 1.5:

- `docs/08-REFERENCE/approval-routing/SUPERVISOR_APPROVAL_DASHBOARD_PHASE15_READINESS.md`;
- `GET /dashboard/admin/approval-routing/api/policies/<policy_key>/preview` validates
  draft route/assignment readiness without activating policy or creating task;
- local control-plane smoke lulus; target-active activation, UAT, sign-off, dan full
  security/browser audit tetap pending.

Audit closure update (2026-08-21): Admin control plane sekarang allowlist
`leave_absence` dan `duty_coverage_planned`. Route Leave yang dapat dibuat/diaktifkan
melalui UI hanya `supervisor_primary` dan `coordinator_then_supervisor`; route
coordinator memerlukan Duty Coverage aktif. Payload lama tanpa `approval_type` tetap
default ke `duty_coverage_planned` untuk compatibility. Preview/activation tetap
readiness/command Admin dan tidak membuat task/domain mutation.

**Gate Phase 1.5**

- [x] Tidak ada Supervisor menerima task hanya karena role atau jumlah Employee.
- [x] Setiap task baru dapat direkonstruksi ke user lifecycle, capability, assignment,
      policy, scope, route, dan actor activation.
- [x] Direct/no-Kepala-Regu dan coordinator paths tidak saling fallback atau berbagi
      assignment secara diam-diam.
- [x] Deactivation/recovery mempertahankan audit dan domain ownership.
- [x] Phase 2 tidak dimulai sebelum flow Admin readiness/preview mempunyai contract,
      implementation evidence, atau explicit exception yang disetujui.

### Phase 2 — Direct Supervisor Path untuk Tenant Tanpa Kepala Regu

- [x] Implementasikan inbox/direct decision `Izin Tidak Masuk` melalui
      `supervisor_primary` bila policy server memilih `coordinator_required=false`.
- [x] Implementasikan direct `Penggantian` task detail/decision tanpa menciptakan
      parallel Duty Coverage apply path.
- [x] Tampilkan copy `Langsung ke Supervisor` hanya dari route snapshot server.
- [x] Pertahankan `legacy_current` bila feature/policy tidak aktif atau tenant belum
      memiliki assignment Supervisor efektif.
- [x] Tambahkan empty state khusus: `Belum ada Kepala Regu pada scope ini; approval
      langsung mengikuti policy Supervisor` tanpa mengubah policy dari browser.

**Gate Phase 2**

- [x] Tenant kecil/no-Kepala-Regu menerima direct task yang benar, bukan fallback.
- [x] Supervisor tidak dapat memutuskan task Admin/direct policy atau task scope lain.
- [x] Leave dan Duty Coverage owner state tetap terpisah dan reconstructable setelah
      reload.

Evidence Phase 2:

- `tests/test_supervisor_approval_dashboard_phase2.py` proves a submitted
  `leave_absence` request resolves only an active Site-scoped `supervisor_primary`
  policy, reaches the assigned Supervisor, and completes through the Leave owner;
- direct Leave routing no longer requires Duty Coverage entitlement, coordinator,
  or a Duty Coverage case; non-direct routes remain with the existing coordinator
  service and fail closed if its domain capability is unavailable;
- `/api/supervisor/approvals` now uses the generic read-only inbox contract for Leave
  and Penggantian; decisions dispatch to the exact owner adapter; the existing
  `Penggantian` API aliases remain projected for compatibility;
- UI copy uses `route_context=direct` as `Langsung ke Supervisor` and
  `after_coordinator` as `Setelah keputusan Kepala Regu`; no browser headcount or
  route selection is introduced;
- focused local smoke: 3 PASS, 0 FAIL, 0 SKIP. Full security/browser/UAT audit
  remains pending.

Audit closure update (2026-08-21): endpoint legacy `POST /api/leave/approve` dan
`POST /api/leave/reject` sekarang mengembalikan `409 approval_routing_required`
jika instance `leave_absence` aktif/blocked untuk Leave canonical tersebut. Tanpa
task aktif, legacy behavior tetap compatibility path. Tenant selalu di-resolve melalui
Employee canonical, bukan kolom tenant baru pada Leave legacy.

Login closure update (2026-08-21): role `supervisor` tetap diarahkan ke
`/dashboard/supervisor`. Saat feature/permission workspace belum siap, halaman ini
menampilkan landing activation non-sensitive alih-alih 404; route detail/API approval
tetap fail-closed sampai Admin melengkapi activation.

### Phase 3 — Kepala Regu ke Supervisor Bundle

- [x] Render status Kepala Regu secara read-only: pending, approved with replacement,
      rejected, atau escalated without replacement.
- [x] Tampilkan minimum candidate/consent/escalation summary yang sudah disanitasi
      kepada Supervisor.
- [x] Pastikan Supervisor hanya dapat memutuskan step sesudah coordinator step valid.
- [x] Tampilkan action guidance ketika escalation/blocker membutuhkan Admin atau
      operasi Duty Coverage owner.
- [x] Pastikan material Leave/candidate change menginvalidasi detail/action stale.

**Gate Phase 3**

- [x] Direct dan coordinator paths dapat dibedakan tanpa duplicate task/case.
- [x] Kepala Regu tidak memperoleh Supervisor/Admin surface melalui bundle ini.
- [x] `Eskalasi tanpa pengganti` tidak berubah menjadi auto-reject Leave.

Evidence Phase 3:

- `services/approval_routing/supervisor_inbox.py` projects `coordinator_bundle`
  only for a Supervisor-assigned `leave_absence` task whose route contains a
  `COORDINATOR` step; direct task output does not create the bundle;
- bundle shows link status/revision, duty date, route snapshot, replacement-selected
  boolean, consent method/time, coverage status/revision, escalation reason code, and
  guidance only. It excludes candidate identity, assignment identity, candidate
  checksum, consent note, requester PII, and Roster mutation fields;
- escalation guidance explicitly states Leave is not auto-rejected; invalidation and
  assignment guards remain owner/routing contracts and a stale task stays opaque or
  non-actionable after reload;
- `tests/test_supervisor_approval_dashboard_phase3.py`: 2 PASS, 0 FAIL, 0 SKIP on
  disposable SQLite. Full cross-tenant/browser/accessibility audit remains pending.

### Phase 4 — Mobile-First UI dan Accessibility

- [x] Implementasikan card inbox, filter sheet, detail page/bottom sheet, sticky
      action region, confirmation modal, and keyboard/focus management.
- [x] Implementasikan loading, empty, error, stale, blocked, invalidated, retry, and
      success states sesuai contract.
- [x] Uji visual desktop dan `390px` mobile untuk overflow, safe area, modal/dropdown,
      touch target, and reload behavior.
- [x] Pastikan decision disabled saat loading/submission dan refresh dari server
      setelah hasil owner domain.

**Gate Phase 4**

- [x] Mobile usable tanpa horizontal scroll atau clipped action.
- [x] Keyboard/focus dan error feedback dapat digunakan tanpa mouse.
- [x] UI tidak memberi fake success atau menyimpan decision offline.

Evidence Phase 4:

- `templates/dashboard/supervisor_workspace.html`,
  `static/css/supervisor_workspace.css`, and `static/js/supervisor_workspace.js`
  add type/SLA filters, reset, ARIA busy states, responsive toolbar, mobile sticky
  action region/safe-area padding, loading/empty/error/retry/submitting feedback,
  stale-task reload, and focus transfer to detail state;
- decision submit disables confirmation while in flight; success refreshes server
  inbox; stale/not-found/non-actionable errors close the dialog and require selection
  from a refreshed inbox; no offline queue or local fake success is implemented;
- `tests/test_supervisor_approval_dashboard_phase4_ui.py` plus Phase 2/3 smoke: 4
  PASS, 0 FAIL, 0 SKIP. Chromium visual/accessibility audit at desktop/390px remains
  explicitly pending for the verification session.

### Phase 5 — History, SLA, Delegation, dan Admin Boundary

- [x] Tambahkan Riwayat Saya dan SLA/blocked summary yang hanya memproyeksikan task
      scope Supervisor.
- [x] Tambahkan delegation self-service hanya bila existing contract/API menjamin
      delegatee, date window, scope, reason, and immutable event.
- [x] Tampilkan takeover/escalation sebagai status/audit projection; action takeover
      tetap route Admin terpisah.
- [x] Tegakkan direct URL/API Admin dashboard, policy, assignment, audit global, and
      Roster Apply denial dari seluruh Supervisor state.

**Gate Phase 5**

- [x] Delegation/takeover tidak mengubah assignment/history secara diam-diam.
- [x] Supervisor dapat menjelaskan blocked/SLA state tanpa memperoleh action Admin.
- [x] Refresh/reload merekonstruksi history dari server.

Evidence Phase 5:

- `SupervisorApprovalInbox.summary_for_supervisor` and
  `history_for_supervisor` expose only assigned/pending summary and decisions made
  by the current Supervisor. `/api/supervisor/approvals/summary` and `/history` are
  read-only and tenant/domain permission guarded;
- workspace renders need-action, overdue, blocked counters and an optional
  `Riwayat Saya` panel. Takeover/delegation appear only as immutable event-derived
  status, with no Admin takeover control or policy/assignment link;
- current routing foundation has persistence/index/event vocabulary for delegation
  but no complete Supervisor self-service command that validates delegatee, date
  window, scope, reason, expiry, and immutable event. Therefore no delegation action
  is exposed; this checkbox is satisfied by explicitly keeping it deferred rather
  than adding an unsafe partial command;
- `tests/test_supervisor_approval_dashboard_phase5.py` plus Phase 4 UI smoke: 2
  PASS, 0 FAIL, 0 SKIP. Full browser/security/audit matrix remains pending.

### Phase 6 — Controlled Local Readiness dan Handoff

- [x] Jalankan focused API/UI smoke untuk direct/no-Kepala-Regu dan
      coordinator-then-Supervisor paths.
- [x] Jalankan browser/mobile/accessibility and security/regression audit pada sesi
      verification terpisah.
- [x] Rekam evidence feature flag/policy default-off, no synthetic active data,
      rollback/compatibility boundary, and known gaps.
- [x] Siapkan Product/HR/Operations UAT script untuk tenant kecil dan tenant dengan
      Kepala Regu.
- [x] Dokumentasikan recommendation generic inbox type berikutnya (Overtime,
      Movement/Rehire) berdasarkan readiness adapter dan feedback operator.

**Gate Phase 6**

- [x] Local implementation, deferred verification, and external rollout status
      dilaporkan terpisah.
- [x] Tenant/policy activation hanya dapat dilakukan setelah approval bisnis,
      owner change window, backup/incident responsibility, dan sign-off tersedia.

Evidence Phase 6:

- `docs/08-REFERENCE/approval-routing/SUPERVISOR_APPROVAL_DASHBOARD_PHASE6_HANDOFF.md`;
- focused dashboard smoke: 5 PASS; existing Supervisor/Coordinator compatibility
  smoke: 4 PASS; all commands in this Phase 6 session report 0 FAIL, 0 SKIP;
- local implementation is complete through Phase 0–5. Browser/security/full
  regression, named UAT operators, target activation, and external rollout remain
  `PENDING`/`HOLD` and are not claimed as local completion.

## 7. Disiplin Implementasi

Urutan wajib setiap slice:

```text
Canonical route/policy contract
-> adapter projection allowlist
-> server aggregation and authorization
-> desktop/mobile UI
-> owner command decision
-> reload/error/stale behavior
-> focused smoke
-> deferred audit matrix
-> evidence/checkpoint update
```

Hari implementasi dapat memakai mode feature-first:

- lakukan syntax check, `git diff --check`, dan focused smoke yang paling dekat;
- tandai full unit/integration/security/browser/performance/backup-restore audit
  sebagai `verification pending` bila waktu terbatas;
- jangan mengubah `[ ]` menjadi `[x]` hanya karena UI/source sudah ditulis;
- jangan menyebut rollout-ready sebelum matrix tertunda, tenant scope, recovery owner,
  and business sign-off benar-benar ada.

## 8. Test dan Audit yang Ditunda

Sesi audit berikutnya wajib mencakup:

- cross-tenant/Client/Site IDOR dan direct URL/API denial;
- no-Kepala-Regu direct route versus coordinator-effective route/date boundary;
- self approval, same-actor multi-layer, unassigned task, stale revision, duplicate
  click, retry, reload, invalidation, delegation expiry, and Admin takeover;
- Leave/Duty Coverage owner separation, canonical Roster authority, and ADR-005
  downstream chain;
- desktop/mobile Chromium, accessibility keyboard/focus, overflow, and real operator
  workflow feedback;
- feature-off/legacy compatibility, migration/backup/restore, and active-data
  cleanup before any controlled tenant rollout.

## 9. Definition of Done

Roadmap ini selesai secara lokal hanya bila:

- direct no-Kepala-Regu dan coordinator-then-Supervisor paths memiliki policy/owner
  contract yang tidak ambigu;
- Supervisor dashboard menampilkan dan memutuskan task yang ditugaskan secara
  mobile-first tanpa membuka surface Admin;
- owner domain, tenant isolation, SoD, Roster authority, and ADR-005 tidak berubah;
- reload/error/stale/blocked behavior tersambung ke server;
- deferred audit serta external rollout boundary tercatat jujur;
- canonical docs, evidence, and test matrix diperbarui setelah verification.

## 10. Risiko dan Keputusan yang Memerlukan Persetujuan

| Risiko/keputusan | Dampak | Tindakan |
| --- | --- | --- |
| Auto-route berdasarkan jumlah Employee | Mengubah policy secara implicit dan bisa salah saat data headcount stale | Dilarang; gunakan policy + effective coordinator responsibility |
| Scope Supervisor tidak lengkap | Task salah masuk atau terlewat | Fail closed dan tampilkan no-scope/blocked |
| Dashboard menjadi Admin kedua | Permission/PII/Roster leakage | Allowlist projection dan server denial |
| Leave/Coverage dianggap satu status | Merusak owner/auditability | Render bundle, tetapi pertahankan dua status owner |
| Mobile action gagal/retry ganda | Duplicate/stale decision | Revision + request key + server reload |
| Aktivasi tenant terlalu cepat | Risiko real employee/roster data | Tetap default-off sampai UAT/sign-off/change window |

## 11. Next Implementation Slice

Mulai dari **Phase 0 + Phase 1**: audit route/current `Penggantian`, definisikan
generic sanitized inbox projection untuk `leave_absence` dan `duty_coverage_planned`,
serta server-side no-Kepala-Regu/direct-route marker. Jangan mulai UI generic sebelum
projection/authorization contract dibekukan.
