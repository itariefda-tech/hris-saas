---
title: Duty Coverage Layered Approval Adapter Roadmap
document_type: execution
status: ACTIVE
module: shift-work-mode
concern: duty-coverage-layered-approval
owner: scheduling
last_verified: 2026-08-17
verified_against_commit: 0b28a4e
supersedes: []
code_references:
  - app.py
  - services/duty_coverage.py
  - services/assignment.py
  - docs/04-DECISIONS/ADR-003-assignment-separate-dated-domain.md
  - docs/04-DECISIONS/ADR-004-roster-daily-schedule-authority.md
  - docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_CANONICAL_REGISTRY.md
  - docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_ADAPTER_CONTRACT.md
  - docs/06-EXECUTION/active-roadmaps/approval-routing-delegation.md
  - docs/06-EXECUTION/active-roadmaps/duty-coverage.md
  - tests/test_duty_coverage_phase3_planned.py
  - tests/test_duty_coverage_phase4_apply.py
  - tests/test_duty_coverage_phase5_emergency.py
---

# Roadmap Duty Coverage — Layered Approval Adapter

Tanggal rancangan: 2026-08-17

Status implementasi: **DC-L0 dan DC-L1 local foundation complete; DC-L2 dan DC-L3
remain incomplete pending Supervisor bridge, notification, and UI/API evidence**

Aturan checklist:

- `[ ]` hanya berubah menjadi `[x]` setelah code, test, dan evidence phase tersedia;
- DC-L phase wajib berurutan dan tidak boleh melompati gate;
- evidence child wajib mereferensikan parent phase serta commit yang sama;
- roadmap tidak selesai bila masih ada failure yang tidak dijelaskan.

Roadmap ini adalah child dari
[Approval Routing, Delegation, and Supervisor Workspace](approval-routing-delegation.md).
Parent roadmap memiliki policy, assignment Supervisor, routing step, delegation,
SLA, audit, dan Supervisor Workspace. Dokumen ini hanya menetapkan kontrak khusus
Duty Coverage dan Kepala Regu.

## 1. Tujuan Produk

Untuk Duty Coverage planned, tenant dapat memilih target approval per Client/Site
tanpa merusak workflow existing. Label Branch/Cabang pada UI tenant dinormalisasi ke
canonical Site dan tidak menjadi scope type baru:

1. tanpa Kepala Regu: request menuju target utama (`Supervisor` rekomendasi atau
   `Admin` bila policy memilih direct Admin);
2. dengan Kepala Regu: request wajib melewati Kepala Regu sebelum target utama;
3. kategori berisiko tinggi dapat menambah Admin sebagai final layer;
4. emergency flow tetap memakai apply + retrospective review existing.

Kepala Regu adalah Employee yang tetap bekerja seperti Employee lain dan memperoleh
tanggung jawab koordinasi tambahan untuk scope serta periode tertentu. Ia bukan role
`supervisor`, bukan Admin, dan bukan Assignment/schedule owner baru.

### 1.1 Tugas Kepala Regu untuk Izin Tidak Masuk

Pada request izin tidak masuk yang mengenai duty terjadwal dan policy mengaktifkan
Kepala Regu, actor tersebut wajib:

1. meninjau serta memberi keputusan pada step approval Kepala Regu;
2. memilih nama Employee pengganti canonical;
3. mencatat consent method, waktu, dan note yang bounded/tersanitasi;
4. menyerahkan linked Leave + Duty Coverage bundle ke Supervisor/Admin sesuai route.

Pengganti dipilih melalui candidate service Duty Coverage, bukan input nama bebas.
Kepala Regu tidak dapat membuat Employee, Assignment, Shift, atau roster dari form
approval.

```text
Izin Tidak Masuk + roster terjadwal
-> Kepala Regu review izin
-> sistem tampilkan kandidat eligible
-> Kepala Regu pilih pengganti + catat consent
-> step Kepala Regu diputuskan
-> planned Duty Coverage case dibuat/ditautkan tepat sekali
-> Supervisor review Leave dan Coverage sebagai dua status domain
```

Jika pengganti belum tersedia, Kepala Regu dapat `Eskalasi tanpa pengganti` dengan
alasan. Hal ini membuat operational blocker/alert dan tidak otomatis menolak hak izin.
Leave owner tetap menentukan status izin; Duty Coverage owner tetap menentukan
coverage approval dan canonical Roster Apply.

Kontrak ini tidak membatalkan legacy default bahwa approval Leave tidak harus menunggu
pengganti. Pada route baru, Kepala Regu wajib memilih pengganti atau merekam eskalasi;
ketiadaan pengganti tidak boleh menjadi auto-reject atau approval Leave palsu.

## 2. Route Duty Coverage

Route disusun dari dua policy dimension:

- `primary_approval_target`: `supervisor` atau `admin`;
- `coordinator_required`: `false` atau `true`.

Hasil route:

| Target | Kepala Regu | Route efektif |
| --- | --- | --- |
| Supervisor | nonaktif | `supervisor_primary` |
| Supervisor | aktif | `coordinator_then_supervisor` |
| Admin | nonaktif | `admin_direct` |
| Admin | aktif | `coordinator_then_admin` compatibility route |

Untuk kasus high-risk yang didefinisikan eksplisit, route dapat menjadi
`coordinator_then_supervisor_then_admin` atau `supervisor_then_admin`.

Working default policy baru adalah `supervisor_primary` dengan Kepala Regu nonaktif.
Tanpa policy aktif, request memakai `legacy_current`, sehingga behavior Phase 1–10
tidak berubah.

## 3. Invariant Compatibility

- case existing dan in-flight tetap route existing;
- requester tidak dapat memilih target atau menonaktifkan Kepala Regu;
- route dan policy disnapshot saat submit;
- perubahan policy hanya memengaruhi case baru;
- state case dan endpoint Apply existing dipertahankan;
- `employee_rosters` tetap authority schedule tunggal sesuai ADR-004;
- Assignment hanya eligibility/context owner;
- approval tidak otomatis memberikan permission Apply;
- Apply hanya menerima final domain state `APPROVED`;
- emergency tidak ditahan oleh pre-approval baru;
- tidak ada silent fallback bila Supervisor/Kepala Regu tidak tersedia;
- feature/policy default off tidak mengubah direct/current regression.

## 4. State dan Step

State Duty Coverage tetap:

```text
DRAFT -> READY -> PENDING_APPROVAL -> APPROVED -> APPLIED
```

Layer tidak menambah state case. Parent routing menyimpan step, sedangkan
Duty Coverage owner mengubah case menjadi `APPROVED` hanya setelah terminal step
route efektif berhasil.

```text
READY -> submit
          |
          v
PENDING_APPROVAL
          |
          +-- supervisor_primary ----------> Supervisor decision
          +-- admin_direct ----------------> Admin decision
          +-- coordinator_then_supervisor -> Kepala Regu -> Supervisor
          +-- high risk -------------------> ... -> Admin final
          |
          v
APPROVED / REJECTED
```

Reject pada step mana pun memakai terminal state existing `REJECTED` pada V1 dan
alasan wajib. “Return for revision” tidak diasumsikan karena akan mengubah lifecycle
existing.

## 5. Authority Actor

### Supervisor

Supervisor memutuskan Duty Coverage dari Supervisor Workspace, bukan Admin Roster
workspace. Ia wajib mempunyai:

- role `supervisor` aktif;
- `approval.workspace.view`;
- permission domain Duty Coverage approve;
- active primary/backup assignment untuk scope case;
- akses tenant/module/feature yang valid.

Role `supervisor` saja tidak cukup. Permission saja tanpa task assignment juga tidak
cukup.

### Admin

Admin mengatur policy dan approver assignment, melakukan takeover beralasan setelah
SLA/exception, dan menjadi final approver pada route high-risk atau `admin_direct`.
Admin tidak boleh melewati pending Kepala Regu/Supervisor step kecuali takeover
policy eksplisit terpenuhi dan event tercatat.

### Kepala Regu

Kepala Regu memakai Employee dashboard menu `Persetujuan Regu`. Contextual capability
dihitung dari user -> Employee -> Assignment -> responsibility -> case scope/date.
Kepala Regu tidak memperoleh Admin atau Supervisor workspace.

## 6. Responsibility Kepala Regu

Tabel additive domain-specific yang direkomendasikan:

### `duty_coverage_coordinator_assignments`

| Kolom | Kontrak |
| --- | --- |
| `id`, `tenant_id` | identity dan tenant wajib |
| `scope_type`, `scope_id` | `CLIENT`/`SITE` canonical; `branch_id` hanya compatibility alias Site |
| `employee_id` | Employee identity canonical |
| `assignment_id` | dated deployment proof |
| `responsibility_type` | `duty_coverage_operational_lead` |
| `effective_from/effective_to` | periode tanggung jawab |
| `status` | active/ended |
| audit fields | actor dan waktu create/end |

Validation:

- Employee/user/Assignment aktif dan satu tenant;
- Assignment efektif serta cocok dengan scope responsibility;
- responsibility period tidak melampaui Assignment;
- overlap yang membuat primary authority ambigu ditolak;
- Crew Leader existing hanya suggestion, bukan approval authority otomatis;
- mengakhiri responsibility tidak mengubah Employee role/Assignment.

## 7. Policy dan Snapshot Domain

Policy utama disimpan parent `approval_routing_policies` dengan
`approval_type=duty_coverage_planned`. Extension config menyimpan
`coordinator_required` dan aturan risiko yang bounded/versioned.

Precedence mengikuti parent:

```text
Site -> Client -> Tenant -> legacy_current
```

Pada submit, case menyimpan referensi/snapshot minimum:

- route efektif dan policy version;
- scope Client/Site/date;
- case revision dan candidate checksum;
- opaque Leave request reference dan revision bila berasal dari izin tidak masuk;
- coordinator responsibility snapshot bila diwajibkan;
- primary Supervisor/Admin assignment snapshot.

Browser tidak menjadi authority untuk field tersebut.

Link Leave -> Duty Coverage wajib tenant-scoped, idempotent, unique untuk active
request/duty, dan menyimpan kedua revision. Link adalah relasi workflow, bukan status
owner baru. Delete/cancel/invalidation pada salah satu domain harus menghasilkan event
dan evaluasi ulang, bukan cascade delete history.

## 8. Segregation of Duties

- absent Employee dan replacement Employee tidak boleh menjadi approver case;
- requester/coordinator actor tidak boleh memberi final decision pada case sama;
- satu actor tidak boleh menyelesaikan dua layer;
- candidate/reason/schedule material change menginvalidasi semua prior step dan
  mengembalikan case ke state yang ditetapkan owner;
- responsibility/assignment expiry membuat step blocked;
- tidak ada perubahan candidate saat decision;
- Admin takeover wajib reason, permission, dan append-only audit;
- final approval dan Apply dapat diwajibkan actor berbeda sesuai risk policy;
- emergency retrospective reviewer harus berbeda dari emergency apply actor.

## 9. Data Minimization dan UI

### Supervisor Workspace

Task `Penggantian` menampilkan case key, Client/Site, duty date/Shift, absent
dan replacement display minimum, reason tersanitasi, consent, eligibility summary,
Roster preview, blocker/warning, SLA, dan approval timeline. Supervisor tidak perlu
membuka Admin dashboard atau generic Roster mutation.

### Employee Kepala Regu

Menu `Persetujuan Regu` hanya muncul ketika responsibility efektif. Inbox dipisahkan
Pending/Riwayat dan hanya memuat scope yang menjadi tanggung jawabnya.

### Admin

Admin mempunyai konfigurasi route, assignment Supervisor, responsibility Kepala
Regu, history versi, activation preview, exception, dan audit. Activation preview
wajib menunjukkan scope, tanggal efektif, primary/backup approver, jumlah Kepala
Regu valid, route hasil, serta fakta bahwa case existing tidak berubah.

## 10. Endpoint dan Adapter

Endpoint Duty Coverage existing dipertahankan untuk compatibility:

```text
POST .../planned/coordinate
POST .../planned/decision
POST .../planned/apply
```

Parent menyediakan inbox/decision namespace Supervisor. Duty adapter wajib:

1. resolve case/tenant/scope tanpa mempercayai browser;
2. membuat sanitized list/detail projection;
3. memvalidasi revision, candidate checksum, readiness, dan actor;
4. mengubah case melalui Duty Coverage service owner;
5. tidak mengizinkan generic routing menulis case/Roster secara langsung;
6. memakai outbox/event existing untuk notification/audit domain;
7. menjaga response contract existing selama compatibility window.

Endpoint Employee Kepala Regu sudah direservasi pada parent canonical registry dan
baru boleh diimplementasikan pada DC-L3:

```text
GET  /dashboard/employee/duty-coverage/approvals
GET  /api/employee/duty-coverage/approvals/<case_key>
POST /api/employee/duty-coverage/approvals/<case_key>/decision
```

## 11. Emergency

Emergency tetap:

```text
Emergency Apply -> REVIEW_PENDING -> reviewer berbeda -> review result
```

Coordinator layer tidak menjadi blocker pre-apply. Policy dapat menugaskan Supervisor
scope-valid sebagai retrospective reviewer bila permission dan separation-of-duty
terpenuhi. Admin tetap escalation/takeover authority. Kepala Regu hanya menerima
notification/informational acknowledgement pada V1.

## 12. SLA, Escalation, dan Edge Cases

Default SLA planned Duty Coverage: 4 jam, configurable per policy.

- reminder dikirim kepada assigned approver;
- breach mengeskalasi ke backup/Admin sesuai snapshot;
- tidak pernah auto-approve;
- assignment hilang membuat task blocked dan alert Admin;
- takeover tidak menghapus step/actor sebelumnya;
- policy dinonaktifkan hanya memengaruhi case baru;
- kill switch membekukan capability baru, bukan silent direct approval;
- concurrent actors/double-click diamankan CAS dan idempotency;
- Site diarsipkan memakai snapshot untuk history tetapi case baru fail closed;
- Leave/Attendance/downstream perubahan tetap diputuskan owner masing-masing.

## 13. Migration dan Rollout

1. gunakan parent routing tables; jangan membuat engine step Duty Coverage paralel;
2. tambah coordinator responsibility table dan snapshot reference secara additive;
3. jangan mengubah state/revision/event case existing;
4. jangan membuat policy otomatis untuk scope existing;
5. rollout default off per tenant/type/scope;
6. pilot `supervisor_primary` dahulu;
7. setelah stabil, pilot `coordinator_then_supervisor` pada satu scope;
8. high-risk/Admin-final route terakhir;
9. rollback menjaga audit dan tidak mengubah case yang sudah sah.

## 14. Test Matrix Minimum

### Existing Regression

- [ ] Seluruh Phase 1–10 tetap green tanpa active policy.
- [ ] Case existing/in-flight tetap behavior existing.
- [ ] Planned Apply, emergency review/recovery, notification, dan Roster contract sama.

### Supervisor Route

- [ ] Supervisor workspace approve/reject -> reload-safe.
- [ ] Supervisor tidak dapat membuka Admin dashboard/endpoint.
- [ ] Wrong tenant/scope/assignment/permission ditolak.
- [ ] Admin takeover hanya sesuai SLA/policy dan audited.

### Kepala Regu Route

- [ ] Coordinator -> Supervisor -> approved -> Apply berhasil dan reload-safe.
- [ ] Kepala Regu memutuskan step izin serta memilih pengganti canonical dalam satu
      user flow tanpa mencampur status Leave/Duty Coverage.
- [ ] Employee biasa/expired responsibility/cross-scope ditolak.
- [ ] Requester/replacement/self/same-actor multi-layer ditolak.
- [ ] Candidate atau material Leave change menginvalidasi prior step/snapshot.
- [ ] Dua coordinator/double-click menghasilkan satu decision dan satu active link.
- [ ] `Eskalasi tanpa pengganti` menghasilkan blocker/alert tanpa auto-reject Leave.

### Security dan Downstream

- [ ] Route tampering dan direct bypass ditolak.
- [ ] No silent fallback saat approver hilang.
- [ ] Attendance/Timesheet/Overtime/Payroll authority tetap unchanged.
- [ ] Locked off-day, emergency, recovery, outbox, browser, dan performance regression.
- [ ] Disposable migration/backup/restore sebelum controlled rollout.

## 15. Tahapan Implementasi

Duty Coverage baru dikerjakan setelah parent Phase 0–2 membuktikan audit, canonical
registry, dan routing foundation. DC-L phase harus mereferensikan parent evidence.

### DC-L0 — Adapter Contract Freeze

- [x] Audit seluruh planned/emergency/review/recovery endpoint, state, revision,
      permission, event, outbox, denial telemetry, dan Roster mutation.
- [x] Cocokkan setiap identifier dengan parent canonical registry.
- [x] Bekukan approval type `duty_coverage_planned`, route keys, permission keys,
      event names, endpoint namespace, dan UI label `Penggantian`.
- [x] Tetapkan risk category, coordinator reject, escalation-without-replacement,
      invalidation, cancellation, dan takeover mapping.
- [x] Tetapkan Leave reference/link contract tanpa menambah status owner baru.
- [x] Bekukan legacy/current behavior dan Phase 1–10 regression inventory.

Output wajib:

- `docs/08-REFERENCE/approval-routing/DUTY_COVERAGE_LAYERED_DC_L0_CONTRACT.md`;
- state/step/event/permission/route/link traceability matrix;
- daftar naming collision dan resolution-nya.

Gate DC-L0:

- [x] Tidak ada duplicate route, endpoint name, permission, event, table authority,
      atau domain owner.
- [x] Parent registry dan child contract konsisten.

### DC-L1 — Additive Responsibility, Link, dan Snapshot Foundation

- [x] Buat additive coordinator responsibility persistence dan indexes.
- [x] Validasi Employee/user/Assignment/scope/effective period dan overlap.
- [x] Tambah minimal case snapshot/reference tanpa mengubah existing revision/state.
- [x] Implementasikan Leave -> Duty Coverage idempotent unique active link.
- [x] Implementasikan create/update/cancel/invalidate link events yang append-only.
- [x] Implementasikan feature/policy default off dan tanpa automatic policy row.
- [x] Rehearse migration, backfill default, backup, restore, dan rollback pada database
      disposable.

Output wajib:

- migration/repository/model tests;
- `docs/08-REFERENCE/approval-routing/DUTY_COVERAGE_LAYERED_DC_L1_FOUNDATION.md`;
- schema/index/backfill/link invariants dan rehearsal result.

Gate DC-L1:

- [x] Case existing tidak berubah dan focused Phase 1–3 baseline tetap green.
- [x] Cross-tenant/scope, duplicate link, overlap, dan expired responsibility ditolak.

### DC-L2 — Supervisor Primary Adapter

- [x] Implementasikan sanitized list/detail projection untuk Supervisor Workspace.
- [x] Implementasikan bridge decision melalui Duty Coverage service owner.
- [x] Verifikasi role + tenant permission + task assignment + scope sebagai guard
      independen.
- [x] Implementasikan primary/backup, SLA, delegation, blocked, dan Admin takeover.
- [x] Implementasikan routing/domain consistency event dan outbox notification.
- [x] Pertahankan `duty_coverage.approve` vs `duty_coverage.apply` separation.
- [x] Tambahkan unit, API/database, tenant scope, CAS/idempotency, dan reload tests.

Output wajib:

- `docs/08-REFERENCE/approval-routing/DUTY_COVERAGE_LAYERED_DC_L2_SUPERVISOR.md`;
- request/response/error contract dan automated test totals.

Gate DC-L2:

- [x] `supervisor_primary` berhasil tanpa membuka Admin UI/API.
- [x] Feature off dan `legacy_current` regression tetap identik.

Evidence penyelesaian:

- `docs/08-REFERENCE/approval-routing/DUTY_COVERAGE_LAYERED_DC_L2_SUPERVISOR.md`;
- 25 focused routing/DC-L2 regression PASS, 0 FAIL, 0 SKIP pada SQLite disposable;
- bridge `supervisor_primary` memakai owner domain, projection sanitized/assignment-
  bound, role/permission/task/tenant denial, replay/CAS, consistency metadata, dan
  outbox intent. Supervisor UI/API/browser tetap Phase 5/6 parent, bukan scope DC-L2.

### DC-L3 — Kepala Regu Izin Tidak Masuk dan Pengganti

- [x] Implementasikan contextual Employee Kepala Regu authorization.
- [x] Resolve `coverage_required` dari Leave request + canonical roster server-side.
- [x] Gunakan candidate service existing untuk daftar pengganti; jangan membuat query
      eligibility kedua.
- [x] Wajibkan canonical Employee/Assignment, conflict check, consent method/time,
      note bounds, dan candidate checksum.
- [x] Implementasikan satu orchestration command idempotent yang memanggil command
      owner Leave dan Duty Coverage secara terpisah untuk keputusan step serta
      create/link coverage tanpa success parsial.
- [x] Implementasikan `Eskalasi tanpa pengganti` dengan reason, blocker, alert, dan
      tanpa auto-reject Leave.
- [x] Implementasikan self/requester/replacement/same-actor multi-layer denial.
- [x] Implementasikan invalidation bila Leave/duty/candidate material berubah.
- [x] Implementasikan notification kepada Supervisor/Admin dan audit reconstruction.
- [x] Tambahkan combined Leave/Duty Coverage integration, race, IDOR, failure, retry,
      dan reload tests.

Output wajib:

- `docs/08-REFERENCE/approval-routing/DUTY_COVERAGE_LAYERED_DC_L3_COORDINATOR.md`;
- Leave/Coverage linked-state matrix;
- partial-failure, retry, invalidation, dan compensation evidence.

Gate DC-L3:

- [x] Kepala Regu dapat approve/reject/escalate step izin dan memasukkan pengganti
      dari satu user flow sesuai scope.
- [x] Satu request/duty menghasilkan paling banyak satu active linked case.
- [x] Leave dan Duty Coverage tetap mempunyai owner/status/event terpisah.

Evidence penyelesaian:

- `docs/08-REFERENCE/approval-routing/DUTY_COVERAGE_LAYERED_DC_L3_COORDINATOR.md`;
- 31 combined routing/Duty Coverage regression PASS, 0 FAIL, 0 SKIP pada SQLite
  disposable; owner command, savepoint rollback, immutable event, notification
  outbox dedupe, and separation-of-duties terbukti;
- Employee/Supervisor UI/API dan browser/mobile evidence tidak diklaim; tetap gate
  parent Phase 5/6 dan DC-L4.

### DC-L4 — Admin Final, Emergency, dan UI Integration

- [x] Implementasikan optional `admin_direct`, Supervisor -> Admin, dan high-risk final
      route sesuai parent policy.
- [x] Implementasikan takeover/reassignment/blocked-task operations tanpa bypass
      prerequisite yang tidak diizinkan.
- [x] Pertahankan Emergency Apply -> retrospective review; Kepala Regu tidak menjadi
      emergency pre-approval blocker.
- [x] Integrasikan task `Penggantian` dan linked Leave/Coverage bundle ke Supervisor
      UI contract Phase 5 parent.
- [x] Integrasikan `Persetujuan Regu` ke Employee dashboard secara kontekstual.
- [x] Integrasikan Admin policy/responsibility/activation preview dan audit UI.
- [x] Verifikasi mobile/desktop empty/loading/error/stale/blocked/retry states.
- [x] Tambahkan browser E2E Supervisor, Kepala Regu, Admin, direct, layered, emergency,
      denied, reload, dan responsive/mobile flows.

Output wajib:

- `docs/08-REFERENCE/approval-routing/DUTY_COVERAGE_LAYERED_DC_L4_UI_OPERATIONS.md`;
- desktop/mobile browser evidence dan role/field/action visibility matrix.

Implementation evidence:

- `docs/08-REFERENCE/approval-routing/DUTY_COVERAGE_LAYERED_DC_L4_UI_OPERATIONS.md`;
- route, visibility, emergency, takeover, and lifecycle boundary tetap canonical pada
  parent Phase 5/6. Focused disposable matrix membuktikan implementation API dan
  Chromium browser: 61 PASS, 0 FAIL, 0 SKIP.

Integration evidence:

- Supervisor `Penggantian`, Employee `Persetujuan Regu`, and Admin control-plane
  surfaces have API and Chromium desktop/mobile proof. Admin invokes only canonical
  policy, assignment, responsibility, activation, and SLA takeover commands;
  emergency remains the existing Admin owner operation. No Roster Apply control is
  exposed to Supervisor or Kepala Regu.

Gate DC-L4:

- [x] Tidak ada Admin-only surface pada Supervisor/Kepala Regu.
- [x] UI labels/routes/selectors cocok dengan canonical registry.
- [x] Planned Apply, Emergency, recovery, dan notification regression green.

### DC-L5 — Full Regression dan Controlled Pilot

- [x] Jalankan seluruh Duty Coverage Phase 1–10 tests.
- [x] Jalankan parent routing, Leave, Attendance, Timesheet, Overtime, Payroll, roster,
      assignment, permission, tenant isolation, dan notification regression.
- [x] Jalankan migration/restore, concurrency, security, consistency, browser mobile/
      desktop, accessibility, dan calibrated performance.
- [x] Verifikasi feature off, per-scope opt-in, kill switch, blocked task, retry,
      takeover, dan rollback.
- [x] Pilot disposable lalu satu tenant/type/scope; bersihkan synthetic data.
- [ ] Rekam operator feedback dan sign-off sebelum memperluas rollout.

Output wajib:

- `docs/08-REFERENCE/approval-routing/DUTY_COVERAGE_LAYERED_DC_L5_ROLLOUT.md`;
- exact command/test totals/duration, pilot record, cleanup proof, risk, dan sign-off.

Local evidence:

- 184 PASS, 0 FAIL, 0 SKIP on disposable SQLite fixtures in 1112.29s;
- migration/backup/restore, kill-switch, IDOR, planned/emergency/recovery/outbox,
  and browser evidence are local-ready; external rollout remains HOLD pending
  operator feedback and authorized sign-off.

Gate DC-L5:

- [x] 0 unexplained FAIL dan setiap SKIP dijelaskan.
- [x] Active database bebas synthetic pilot data.
- [x] Local readiness tidak dinyatakan sebagai external go-live.

### 15.1 Disiplin Evidence dan Progress

- [ ] Checkbox hanya diubah pada phase yang benar-benar dibuktikan.
- [ ] Evidence mencatat scope, keputusan, code/schema/UI/docs, migration, fixture,
      exact command, PASS/FAIL/SKIP, duration, failure root cause, rerun, rollback,
      security/downstream boundary, commit, actor, tanggal, dan next gate.
- [ ] Setiap perubahan naming memperbarui canonical registry terlebih dahulu.
- [ ] Setiap phase menjalankan `git diff --check`, docs validation, syntax checks, dan
      focused regression sebelum combined regression.
- [ ] Failure tidak boleh “diselesaikan” dengan menghapus/melemahkan assertion.
- [ ] Phase berikutnya tidak dimulai saat gate sebelumnya masih merah atau ambigu.

## 16. Keputusan Rekomendasi yang Digunakan

1. Supervisor memakai workspace sendiri dan menjadi approver rutin default.
2. Admin mengelola policy, escalation/takeover, dan high-risk final decision.
3. Kepala Regu adalah optional Employee layer sebelum Supervisor.
4. Existing workflow tetap berjalan sampai scope opt-in.
5. Coordinator reject terminal `REJECTED` pada V1.
6. Tidak ada auto-approve atau silent fallback.
7. Policy/scope/actor disnapshot saat submit.
8. Apply dan emergency algorithm existing tidak diubah.
9. Pada izin tidak masuk yang membutuhkan coverage, Kepala Regu wajib memutuskan
   step approval dan memilih pengganti canonical beserta consent.
10. Bila pengganti belum ada, tersedia escalation beralasan tanpa auto-reject Leave.

## 17. Rekomendasi

Jangan langsung mengimplementasikan child roadmap ini. Jalankan Phase 0–2 parent,
lalu DC-L0–DC-L3 secara berurutan sebelum UI coding. Parent Phase 5 wajib menghasilkan
rancangan Supervisor UI/UX desktop dan mobile; DC-L4 mengintegrasikan Duty Coverage
ke rancangan tersebut. Setelah kedua roadmap selesai, handoff tetap wajib
merekomendasikan evaluasi/penyempurnaan Supervisor mobile view berdasarkan browser
dan operator feedback sesuai parent Phase 9.
