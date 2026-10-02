---
title: Approval Routing, Delegation, and Supervisor Workspace Roadmap
document_type: execution
status: ACTIVE
module: saas-platform
concern: approval-routing-delegation
owner: platform
last_verified: 2026-08-20
verified_against_commit: 0b28a4e
supersedes: []
code_references:
  - app.py
  - templates/dashboard/base.html
  - templates/dashboard/admin_approvals.html
  - docs/04-DECISIONS/ADR-001-tenant-scoped-saas-authority.md
  - docs/04-DECISIONS/ADR-005-attendance-payroll-authority.md
  - docs/05-MODULES/leave.md
  - docs/05-MODULES/attendance.md
  - docs/05-MODULES/timesheet-overtime.md
  - docs/05-MODULES/shift-work-mode.md
  - docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_CANONICAL_REGISTRY.md
  - docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_ADAPTER_CONTRACT.md
  - docs/06-EXECUTION/active-roadmaps/duty-coverage-layered-approval.md
---

# Roadmap Approval Routing, Delegation, dan Supervisor Workspace

## Addendum 2026-10-02 — DANRU/Chief pada Employee Android

Kebutuhan terbaru menambahkan [roadmap Supervisor Lapangan pada dashboard Employee
Android](field-supervisor-employee-android.md). DANRU/Chief yang ditunjuk tetap
Employee dan menerima task terpilih dalam dashboard Employee Android; dropdown
`Reports To` Position dan leader Roster Group menjadi sumber validasi hubungan,
sementara mandat/policy Approval Routing menentukan hak keputusan. Chief pada
pengesahan roster tidak otomatis menjadi approver. Addendum ini belum
diimplementasikan dan tidak mengubah klaim Phase 0–7 di bawah.

Pernyataan di roadmap ini tentang role `supervisor` dengan workspace tersendiri
tetap berlaku bagi Supervisor administratif existing. Butir non-scope "membuat
Supervisor menjadi Employee portal variant" di bawah membatasi perubahan role itu;
ia tidak melarang capability Supervisor Lapangan yang khusus ditugaskan kepada
Employee DANRU/Chief melalui child roadmap. Source owner Leave, Duty Coverage,
Roster, Attendance, dan Payroll tetap terpisah.

Tanggal rancangan: 2026-08-17

Status implementasi: **Phase 0–7 local implementation complete and default-off;
no active tenant policy or external rollout**

Aturan checklist:

- `[ ]` berarti belum dikerjakan atau belum mempunyai evidence yang memadai;
- `[x]` hanya boleh diberikan setelah implementation, automated verification, dan
  evidence phase tersimpan;
- phase dikerjakan berurutan dan phase berikutnya tidak boleh dimulai sebelum gate
  phase sebelumnya lulus atau exception tertulis disetujui;
- dokumen ini tidak boleh dinyatakan selesai hanya karena source code tersedia.

## 1. Keputusan Produk Utama

Supervisor adalah role operasional existing `supervisor` yang berada dalam lapisan
administratif, tetapi bukan persona Admin penuh. Supervisor memperoleh workspace
sendiri untuk mengerjakan approval dan memantau scope tanggung jawabnya.

```text
Admin
├── konfigurasi tenant, role, policy, assignment approver
├── approval berisiko tinggi/final tertentu
├── takeover dan escalation
└── audit serta oversight

Supervisor
├── inbox approval rutin
├── antrean SLA dan prioritas
├── ringkasan tim/scope yang menjadi tanggung jawabnya
├── keputusan dan riwayatnya sendiri
└── tidak memperoleh dashboard Admin penuh

Employee
├── pekerjaan dan layanan mandiri
└── Kepala Regu opsional sebagai tanggung jawab tambahan
```

Konsekuensi penting:

- membership `ADMIN_ROLES` tidak boleh otomatis menentukan bentuk dashboard;
- permission approval tidak boleh otomatis membuka semua route/menu Admin;
- Supervisor tetap memakai user role existing, bukan role bebas buatan tenant;
- Kepala Regu tetap Employee, bukan varian Supervisor;
- setiap domain tetap memiliki status, validasi, persistence, dan side effect-nya.

## 2. Masalah Runtime yang Diselesaikan

Runtime saat ini sudah mengenal role `supervisor`, site scope, permission
`approve_requests`, dan tenant role policy. Namun login seluruh `ADMIN_ROLES`, termasuk
Supervisor, masih diarahkan ke `/dashboard/admin`. Implementasi approval juga belum
seragam: sebagian memakai role set, sebagian permission, dan sebagian guard khusus.

Artinya Supervisor sudah dapat melakukan beberapa approval, tetapi belum ada kontrak
lintas-modul yang menjamin:

1. task masuk kepada Supervisor yang tepat;
2. scope canonical Client/Site selalu konsisten dan legacy `branch_id` hanya
   dinormalisasi sebagai alias Site;
3. Admin hanya menangani escalation atau approval yang memang membutuhkan Admin;
4. UI Supervisor tidak membuka permukaan Admin yang tidak relevan;
5. audit dapat membuktikan route dan actor yang seharusnya;
6. semua domain tetap diputuskan oleh owner masing-masing.

Blueprint ini menutup gap tersebut secara additive.

## 3. Boundary Arsitektur

Approval Routing adalah **orchestrator**, bukan domain owner baru.

```text
Domain membuat/mengubah request
        |
        v
Routing resolve policy + scope + approver snapshot
        |
        v
Supervisor Workspace menampilkan task yang diizinkan
        |
        v
Actor mengirim decision + revision + idempotency key
        |
        v
Domain adapter memvalidasi dan meminta owner domain menerapkan keputusan
        |
        v
Domain owner menulis status dan side effect canonical
```

Contoh ownership yang tidak berubah:

| Approval type | Owner keputusan/status | Side effect yang tidak boleh dipindah |
| --- | --- | --- |
| Leave | Leave | approved Leave memengaruhi eligibility Attendance |
| Attendance correction/manual | Attendance | events/calculations dan correction history |
| Duty Coverage planned | Shift & Work Mode | Apply tetap menulis canonical `employee_rosters` |
| Timesheet | Timesheet | approval/lock periode sebelum Payroll |
| Overtime | Overtime | calculation, approval history, dan period lock |
| Movement/Rehire | Employee/Assignment workflow | lifecycle Employee dan dated Assignment |
| Payroll-impacting final control | Payroll | official calculation source dan posting/lock |

ADR-005 tetap berlaku: Routing tidak boleh memintas approved/locked Timesheet,
approved Overtime, atau menjadikan data approval generik sebagai sumber Payroll.

## 4. Model Persona dan Akses

### 4.1 Admin

Admin tetap memakai dashboard Admin untuk:

- membuat/mengakhiri assignment Supervisor;
- mengatur route per approval type dan scope;
- melihat health, SLA, audit, dan exception lintas scope yang diizinkan;
- mengambil alih task sesuai aturan;
- memberi approval final untuk kategori berisiko tinggi;
- mengelola feature rollout dan kill switch.

Admin tidak harus menjadi approver rutin bila Supervisor valid tersedia.

### 4.2 Supervisor

Supervisor menggunakan route dan shell baru:

```text
/dashboard/supervisor
```

Login role `supervisor` kelak diarahkan ke route tersebut. Route `/dashboard/admin`
tidak menjadi fallback UI Supervisor. Authorization API tetap server-side sehingga
menyembunyikan menu saja tidak dianggap sebagai kontrol keamanan.

### 4.3 Kepala Regu/Koordinator

Kepala Regu adalah Employee aktif dengan responsibility efektif pada scope tertentu.
Ia tetap memakai Employee dashboard dengan menu kontekstual `Persetujuan Regu`.
Responsibility ini hanya menambahkan checkpoint operasional pada approval type yang
policy-nya mengaktifkan coordinator layer.

Untuk `Izin Tidak Masuk` yang mengenai roster terjadwal, tugas Kepala Regu mencakup
dua hal dalam satu pengalaman UI:

1. memberi keputusan pada **step Kepala Regu** untuk request izin;
2. memilih Employee pengganti canonical dan mencatat bukti kesediaannya.

Nama pengganti tidak boleh berupa free text. Server wajib memakai Employee,
Assignment, roster, tenant, Site, tanggal, Shift, eligibility, conflict, dan consent
yang tervalidasi. Pengisian pengganti membuat atau memperbarui link ke planned Duty
Coverage; tidak langsung menulis `employee_rosters`.

### 4.4 Kontrak Izin Tidak Masuk dan Pengganti

```text
Employee mengajukan izin tidak masuk
        |
        v
Leave owner validasi request + server resolve roster/scope
        |
        +-- coverage tidak diperlukan -> step approval Kepala Regu biasa
        |
        +-- coverage diperlukan
                |
                v
        Kepala Regu review izin + pilih pengganti + catat consent
                |
                v
        Leave routing step diputuskan + Duty Coverage case ditautkan
                |
                v
        Supervisor melihat bundle dengan dua status domain terpisah
                |
                +-- Leave owner menerapkan keputusan izin
                +-- Duty Coverage owner menerapkan keputusan coverage
```

Boundary wajib:

- keputusan tahap Kepala Regu tidak boleh menyetujui request miliknya sendiri;
- `coverage_required` di-resolve server dari roster/policy, bukan checkbox browser;
- satu UI boleh menampilkan bundle, tetapi Leave dan Duty Coverage memakai command,
  revision, status, event, dan owner berbeda;
- link wajib idempotent dan hanya satu active planned coverage per request/duty;
- bila belum ada pengganti valid, Kepala Regu memilih `Eskalasi tanpa pengganti`
  dengan alasan; izin tidak boleh ditolak otomatis hanya karena kandidat belum ada;
- perubahan tanggal, Shift, requester, atau kandidat menginvalidasi step/snapshot
  terdampak dan menjalankan validasi ulang;
- approved Leave tetap menjadi satu-satunya Leave evidence untuk Attendance;
- approved Duty Coverage belum mengubah roster sampai Apply canonical berhasil.

## 5. Supervisor Workspace UX

Workspace dirancang desktop dan mobile, dengan kepadatan informasi operasional yang
lebih rendah daripada Admin dashboard.

```text
Supervisor Workspace
├── Beranda
│   ├── Menunggu keputusan
│   ├── Jatuh tempo / melewati SLA
│   ├── Dikembalikan atau blocked
│   └── ringkasan hari ini
├── Kotak Persetujuan
│   ├── Semua
│   ├── Izin & Cuti
│   ├── Kehadiran
│   ├── Penggantian
│   ├── Timesheet & Lembur
│   └── Perubahan Karyawan
├── Tim & Scope
│   ├── Client/Site yang ditugaskan
│   └── Kepala Regu aktif yang relevan (read-only)
├── Riwayat
└── Notifikasi & Profil
```

Prinsip UI:

- default view adalah `Perlu tindakan saya`, bukan seluruh data tenant;
- kartu task menampilkan jenis, pemohon, scope, umur/SLA, risiko, dan prerequisite;
- detail memakai summary terstandardisasi ditambah panel khusus domain;
- approve/reject adalah modal konfirmasi pendek dengan alasan wajib saat reject;
- bulk approval tidak tersedia pada V1;
- data sensitif diminimalkan per approval type;
- task yang kehilangan scope/assignment menjadi blocked, bukan tetap actionable;
- empty, loading, error, retry, stale revision, dan offline/reload state eksplisit;
- tabel desktop berubah menjadi cards/action sheet yang usable pada mobile.

Supervisor tidak memperoleh menu tenant settings, billing, role management, full
Employee mutation, payroll bank data, policy authoring, atau Owner Console.

## 6. Route Catalogue

Policy memilih route, bukan requester.

| Route | Urutan | Penggunaan |
| --- | --- | --- |
| `legacy_current` | behavior existing | compatibility default sebelum rollout |
| `admin_direct` | Admin | exception atau keputusan yang tetap dimiliki Admin |
| `supervisor_primary` | Supervisor | default rekomendasi untuk approval rutin |
| `supervisor_then_admin` | Supervisor -> Admin | keputusan berisiko/berdampak tinggi |
| `coordinator_then_supervisor` | Kepala Regu -> Supervisor | approval rutin dengan kontrol lapangan |
| `coordinator_then_admin` | Kepala Regu -> Admin | compatibility saat scope memilih direct Admin tetapi mewajibkan kontrol lapangan |
| `coordinator_then_supervisor_then_admin` | Kepala Regu -> Supervisor -> Admin | layer lapangan plus final high-risk control |

Working default untuk policy baru adalah `supervisor_primary`. Seluruh data dan case
existing tetap `legacy_current` sampai tenant/type/scope diaktifkan eksplisit.

Tidak ada auto-approve. SLA breach hanya membuat reminder/escalation dan membuka
takeover Admin bila policy mengizinkan.

## 7. Scope dan Assignment Approver

Precedence policy:

```text
Site -> Client -> Tenant -> legacy_current
```

Scope selalu di-resolve server dari resource domain. Browser tidak menentukan tenant,
Client, Site, actor, atau route sebagai authority. Field `branch_id` lama hanya boleh
dinormalisasi adapter menjadi `site_id`; persistence baru tidak mengenal scope
`BRANCH`.

Setiap scope mempunyai:

- satu primary Supervisor yang deterministik per approval type;
- nol atau lebih backup Supervisor berurutan;
- periode efektif;
- status aktif/berakhir;
- optional maximum amount/risk boundary bila domain mendukung;
- actor Admin yang membuat/mengakhiri assignment.

Pemilihan approver bukan model “siapa cepat dia dapat”. Task menyimpan assignment dan
actor target snapshot agar ownership, SLA, dan audit dapat direkonstruksi. Backup baru
aktif melalui delegation, reassignment, atau escalation yang tercatat.

## 8. Policy per Approval Type

Rekomendasi rollout awal:

| Approval type | Route rekomendasi | SLA awal | Catatan |
| --- | --- | --- | --- |
| Leave | `supervisor_primary` | 1 hari kerja | Leave owner tetap memvalidasi saldo/policy |
| Attendance correction | `supervisor_primary` | 8 jam kerja | evidence Attendance tetap wajib |
| Duty Coverage planned | `supervisor_primary` | 4 jam | coordinator dapat diaktifkan per scope |
| Timesheet | `supervisor_primary` | 1 hari kerja | lock canonical tetap milik Timesheet |
| Overtime normal | `supervisor_primary` | 1 hari kerja | threshold risiko dari Overtime owner |
| Overtime high-risk | `supervisor_then_admin` | 1 hari kerja | Admin final berdasarkan policy risiko |
| Movement/Rehire | `supervisor_then_admin` | 2 hari kerja | lifecycle berdampak tinggi |
| Payroll-impacting final | `admin_direct` | policy domain | Admin final; jangan dipilotkan pertama |

Policy dapat memilih `admin_direct` bila tenant belum siap mendelegasikan suatu type.
Aktivasi dilakukan bertahap per tenant/type/scope, bukan sakelar “semua approval”.

## 9. Segregation of Duties

Guard minimum:

- requester tidak boleh menyetujui request sendiri;
- actor yang sama tidak boleh menyelesaikan dua layer pada instance yang sama;
- Supervisor/Kepala Regu tidak boleh mengubah payload request saat memutuskan;
- perubahan material request menginvalidasi seluruh step yang sudah diputuskan;
- approver harus tetap aktif dan scope-valid pada waktu keputusan;
- tidak ada silent fallback saat assignment hilang;
- Admin takeover memerlukan alasan, permission, dan immutable event;
- delegation mempunyai periode, delegator, delegatee, alasan, dan batas scope;
- reject memerlukan reason code dan note tersanitasi;
- domain owner mengulang validasi bisnis pada final decision;
- permission, tenant, module, policy, dan resource scope diperiksa independen.

## 10. Persistence Additive

Nama final ditentukan setelah Phase 0 schema audit. Struktur minimum:

### 10.1 `approval_routing_policies`

- `id`, `tenant_id`, `approval_type`;
- `scope_type`, `scope_id`;
- `route_key`, `sla_minutes`, `takeover_after_sla`;
- `risk_rules_json` yang versioned dan bounded;
- `version`, `effective_from/effective_to`, `status`;
- audit actor/time.

### 10.2 `approval_approver_assignments`

- tenant, approval type, scope;
- `user_id`, `assignment_role=primary|backup`;
- priority, effective period, status;
- audit actor/time.

Kepala Regu tidak disimpan sebagai generic Supervisor assignment. Tanggung jawabnya
tetap Employee-bound dan dapat direferensikan oleh domain adapter.

### 10.3 `approval_instances`

- tenant, approval type, opaque domain reference;
- domain revision dan policy snapshot;
- route key, current step, routing status;
- created/updated timestamps.

`routing status` hanya mengelola antrean (`active`, `blocked`, `completed`,
`cancelled`, `invalidated`) dan bukan pengganti status domain.

### 10.4 `approval_steps`

- instance, sequence, step type;
- assigned user/responsibility snapshot;
- pending/approved/rejected/invalidated status;
- decision actor, note, timestamp;
- expected revision, request key, payload checksum.

### 10.5 `approval_events` dan `approval_delegations`

Append-only events merekam resolved policy, assignment, decision, invalidation,
reassignment, delegation, SLA reminder/escalation, denial, dan takeover. Delegation
tidak mengubah role atau permission global delegatee.

## 11. Domain Adapter Contract

Setiap approval type wajib menyediakan adapter dengan kontrak setara:

1. resolve tenant dan organization scope dari record canonical;
2. memberi sanitized list/detail projection untuk workspace;
3. menyatakan domain revision dan material-change checksum;
4. memvalidasi apakah action masih tersedia;
5. menerapkan approve/reject melalui service owner domain;
6. mengembalikan hasil domain untuk routing completion/event;
7. menginvalidasi instance bila request berubah/dibatalkan;
8. tidak memberi generic engine akses menulis tabel domain secara langsung.

Failure owner domain tidak boleh menghasilkan routing step sukses. Transaksi atau
outbox boundary harus mencegah status domain dan routing saling berbeda tanpa alert.

## 12. Authorization dan Endpoint Boundary

Namespace UI/API canonical:

```text
GET  /dashboard/supervisor
GET  /dashboard/supervisor/approvals
GET  /dashboard/supervisor/approvals/<task_key>
GET  /api/supervisor/approvals
GET  /api/supervisor/approvals/<task_key>
POST /api/supervisor/approvals/<task_key>/decision
POST /api/supervisor/approvals/<task_key>/delegate  # reserved; not implemented
```

Admin configuration tetap terpisah:

```text
GET  /dashboard/admin/approval-routing/policies
GET  /dashboard/admin/approval-routing/assignments
GET/POST /api/admin/approval-routing/policies
POST /api/admin/approval-routing/policies/<policy_key>/activate
POST /api/admin/approval-routing/policies/<policy_key>/deactivate
GET/POST /api/admin/approval-routing/assignments
POST /api/admin/approval-routing/assignments/<assignment_key>/end
POST /api/admin/approval-routing/<task_key>/takeover
GET  /api/admin/approval-routing/audit
```

Permission canonical bersifat capability-based:

- `approval.workspace.view`;
- `approval.routine.decide`;
- permission decision per domain, misalnya `leave.approve`;
- `approval.delegation.manage_own`;
- `approval.routing.manage` untuk Admin;
- `approval.takeover` untuk Admin tertentu;
- permission high-risk/final per domain.

Generic `approve_requests` dapat menjadi compatibility input sementara, tetapi tidak
boleh menjadi satu-satunya authority final setelah adapter dimigrasikan.

Delegation persistence/event vocabulary sudah tersedia, tetapi endpoint Supervisor
delegation tetap **reserved** sampai command server membuktikan delegatee, period,
scope, reason, expiry, reassignment, dan immutable audit secara lengkap. UI tidak
boleh menawarkan delegation partial sebelum contract tersebut tersedia.

Delegation persistence/event vocabulary sudah tersedia, tetapi endpoint Supervisor
delegation tetap **reserved** sampai command server membuktikan delegatee, period,
scope, reason, expiry, reassignment, dan immutable audit secara lengkap. UI tidak
boleh menawarkan delegation partial sebelum contract tersebut tersedia.

## 13. Compatibility dan Rollout

- feature flag default off;
- semua request existing tetap memakai behavior existing;
- tidak ada backfill synthetic decision;
- policy snapshot hanya dibuat untuk request baru setelah activation;
- modul dipindahkan satu per satu;
- mematikan feature membekukan route baru dan tidak mengubah task berlayer menjadi
  approved/direct secara diam-diam;
- rollback tidak menghapus audit atau domain decision yang sudah sah;
- Admin UI dan endpoint existing dipertahankan selama compatibility window;
- redirect Supervisor ke workspace baru hanya dilakukan setelah parity task dan
  emergency escape path terbukti.

## 14. Tahapan Implementasi

### Phase 0 — Runtime Audit dan Contract Freeze

Status: `[x] COMPLETE — READ-ONLY RUNTIME AUDIT, NO TENANT MUTATION`

- [x] Inventaris seluruh approval route, HTTP method, endpoint name, handler, guard,
      permission, scope helper, table, state, event, notification, dan side effect.
- [x] Petakan setiap approval ke canonical domain owner dan downstream consumer.
- [x] Klasifikasikan routine, high-risk, final, emergency, dan non-delegable.
- [x] Audit login redirect, `ADMIN_ROLES`, `APPROVER_ROLES`, `approve_requests`,
      tenant role overlay, `supervisor_sites`, dan seluruh hard-coded role guard.
- [x] Verifikasi tenant/Client/Branch/Site resolution untuk setiap approval type.
- [x] Catat documentation drift sebelum menetapkan contract.
- [x] Bekukan daftar legacy behavior yang wajib tetap green saat feature off.

Output wajib:

- `docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_PHASE0_RUNTIME_AUDIT.md`;
- tabel traceability UI -> endpoint -> guard -> owner -> table -> downstream;
- daftar risk/non-delegable approval dan daftar compatibility regression.

Gate Phase 0:

- [x] Tidak ada approval yang belum memiliki owner, state, scope, dan side effect.
- [x] Seluruh drift dan keputusan bisnis terbuka tercatat.
- [x] Evidence memuat commit, tanggal, command, serta PASS/FAIL/SKIP.

Evidence penyelesaian:

- `docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_PHASE0_RUNTIME_AUDIT.md`;
- baseline lintas-domain: 35 PASS, 0 FAIL, 0 SKIP dalam 101.17 detik;
- audit menemukan blocker Attendance regularization decision route, tenant-record
  scope Payroll dan Movement/Rehire, serta retired Payroll Work Plan Review endpoint;
- tidak ada runtime, database, permission, redirect, atau Tenant 19 yang diubah.

### Phase 1 — Canonical Naming, Route, dan Adapter Contract

Status: `[x] COMPLETE — CONTRACT ONLY, NO RUNTIME OR TENANT MUTATION`

- [x] Tetapkan satu registry untuk `approval_type`, route key, endpoint, permission,
      table, event, UI label, dan owner.
- [x] Reservasi namespace `/dashboard/supervisor` dan `/api/supervisor/approvals`.
- [x] Tetapkan vocabulary route dari Section 6 tanpa alias kedua.
- [x] Tetapkan adapter interface, domain revision, checksum, decision, invalidation,
      cancellation, dan failure contract.
- [x] Tetapkan naming `leave_absence` dan `duty_coverage_planned`; jangan membuat
      domain paralel bernama `permission`, `izin`, atau `replacement`.
- [x] Jalankan collision scan terhadap Flask route, permission key, schema/table,
      function/service owner, JS selector, event, dan existing active docs.
- [x] Bekukan response/error code dan redaction vocabulary lintas adapter.

Output wajib:

- `docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_CANONICAL_REGISTRY.md`;
- `docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_ADAPTER_CONTRACT.md`;
- machine-readable registry/constant tunggal pada phase coding berikutnya.

Gate Phase 1:

- [x] Tidak ada duplicate route name, domain owner, table authority, permission key,
      atau event semantic.
- [x] Parent dan Duty Coverage child roadmap memakai vocabulary yang sama.

Evidence penyelesaian:

- `docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_CANONICAL_REGISTRY.md`;
- `docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_ADAPTER_CONTRACT.md`;
- namespace, six-table set, permission/event/selector prefix tidak mempunyai
  collision runtime; benturan istilah domain existing diselesaikan sebagai adapter
  reference, compatibility block, atau tombstone;
- machine-readable `APPROVAL_TYPE_REGISTRY` dibekukan untuk dibuat tepat sekali pada
  `services/approval_routing/registry.py` di Phase 2, bukan sebagai dead constant
  Phase 1;
- baseline lintas-domain: 35 PASS, 0 FAIL, 0 SKIP dalam 140.18 detik; scoped docs
  validation 0 error; repository validator tetap mempunyai tepat lima metadata
  Employee Import lama yang di luar scope;
- tidak ada runtime, schema, permission, redirect, database, atau Tenant 19 yang
  diubah.

### Phase 2 — Routing Foundation Default-Off

Status: `[x] COMPLETE — ADDITIVE FOUNDATION DEFAULT-OFF, NO DOMAIN ADAPTER OR TENANT MUTATION`

- [x] Buat migration additive untuk policy, approver assignment, instance, step,
      event, delegation, dan index tenant/scope/status/SLA.
- [x] Implementasikan policy versioning dan precedence Site -> Client -> Tenant ->
      `legacy_current`; normalize legacy `branch_id` ke canonical Site.
- [x] Implementasikan deterministic primary/backup assignment dan effective period.
- [x] Implementasikan CAS, request-key idempotency, payload checksum, dan immutable
      event.
- [x] Implementasikan SLA reminder/escalation tanpa auto-approve.
- [x] Implementasikan Admin takeover berpermission, beralasan, dan audited.
- [x] Implementasikan consistency detector domain-vs-routing tanpa memperbaiki status
      domain secara diam-diam.
- [x] Pastikan feature flag dan seluruh policy default off.
- [x] Tambahkan unit, repository, migration, tenant-boundary, race, dan rollback tests.

Output wajib:

- migration dan service/repository foundation;
- `docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_PHASE2_FOUNDATION.md`;
- test report dengan jumlah PASS/FAIL/SKIP dan database disposable yang digunakan.

Gate Phase 2:

- [x] Runtime existing identik ketika feature/policy belum aktif.
- [x] Cross-tenant/scope, duplicate decision, stale revision, dan silent fallback
      terbukti ditolak.
- [x] Backup/restore migration rehearsal lulus pada database disposable.

Evidence penyelesaian:

- `migrations/20260817_approval_routing_phase2.sql` dan runtime registry/repository/
  service tunggal di `services/approval_routing/`;
- `docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_PHASE2_FOUNDATION.md`;
- 14 focused foundation PASS, 166 dependency/regression PASS, 3 FAIL yang telah
  dibuktikan identik pada clean `HEAD`, dan 0 SKIP; ketiga failure adalah baseline
  Shift/Work Mode/attendance-policy lama di luar diff Approval Routing;
- migration idempotence, native SQLite backup/restore, empty rollback, non-empty
  rollback denial, foreign-key/integrity check, immutable event, race/CAS, tenant
  boundary, default-off/no-write, dan no-silent-fallback terbukti pada database
  disposable;
- tidak ada adapter domain, endpoint, UI Supervisor, redirect, active policy,
  synthetic task, perubahan database aktif, atau mutation Tenant 19 pada Phase 2.

### Phase 3 — Izin Tidak Masuk dan Linked Coverage Foundation

Detail implementasi domain berada pada child DC-L0, DC-L1, dan DC-L3. Checkbox
parent hanya boleh dicentang dari evidence child yang sama; jangan membuat
implementation path kedua.

- [x] Implementasikan Leave adapter tanpa memindahkan Leave state ownership.
- [x] Resolve `coverage_required` dari canonical roster dan policy server-side.
- [x] Implementasikan responsibility Kepala Regu yang scope/date-valid.
- [x] Buat link idempotent Leave request -> planned Duty Coverage case.
- [x] Implementasikan candidate search melalui Duty Coverage eligibility service.
- [x] Wajibkan canonical Employee ID, Assignment proof, dan consent; larang free text.
- [x] Implementasikan keputusan step Kepala Regu: approve, reject beralasan, atau
      escalate-without-replacement.
- [x] Pastikan perubahan material menginvalidasi link/step/snapshot yang tepat.
- [x] Pastikan kegagalan create/link coverage tidak menghasilkan success palsu pada
      coordinator decision.
- [x] Tambahkan integration/database/security tests untuk dua owner domain.

Output wajib:

- `docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_PHASE3_ABSENCE_COVERAGE.md`;
- state/link matrix Leave vs Duty Coverage;
- failure/compensation matrix dan proof exactly-once link.

Gate Phase 3:

- [x] Kepala Regu dapat memutuskan step izin dan memasukkan pengganti dari satu flow.
- [x] Leave dan Duty Coverage mempunyai status/event/owner terpisah yang dapat
      direkonstruksi setelah reload.
- [x] Approved Leave dan canonical Roster authority tidak berubah.

Evidence penyelesaian:

- `docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_PHASE3_ABSENCE_COVERAGE.md`;
- 9 focused Phase 3 PASS, 0 FAIL, 0 SKIP pada SQLite disposable;
- 19 Duty Coverage Phase 1 dan Routing Phase 2 foundation regression PASS, 0 FAIL,
  0 SKIP; syntax compilation `app.py` dan service terkait lulus;
- adapter tetap default-off dan tidak membuat policy, responsibility, opt-in tenant,
  endpoint, UI Supervisor, atau mutation roster; child DC-L0–DC-L3 belum selesai
  sehingga Phase 4 belum boleh dimulai.

### Phase 4 — Duty Coverage Layered Domain Adapter

- [x] Selesaikan seluruh checklist DC-L0 sampai DC-L3 pada child roadmap secara
      berurutan.
- [x] Integrasikan route `supervisor_primary`, coordinator layer, optional Admin
      final, dan emergency retrospective review.
- [x] Pertahankan Apply/recovery/outbox/observability contract Phase 1–10.
- [x] Jalankan Duty Coverage, Leave, Attendance, Timesheet, Overtime, dan Payroll
      downstream regression.

Output wajib:

- evidence per phase DC-L0–DC-L3 pada folder `docs/08-REFERENCE/approval-routing/`;
- combined parent-child test matrix dan unresolved-risk register.

Gate Phase 4:

- [x] Seluruh gate DC-L0–DC-L3 lulus tanpa unexplained failure.
- [x] Tidak ada generic routing writer ke `employee_rosters` atau Leave tables.

Evidence penyelesaian:

- `docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_PHASE4_DUTY_COVERAGE_INTEGRATION.md`;
- core Routing/Duty Coverage: 77 PASS, 0 FAIL, 0 SKIP; downstream Leave/Attendance/
  Timesheet/Overtime/Payroll: 44 PASS, 0 FAIL, 0 SKIP, seluruhnya SQLite disposable;
- `supervisor_primary`, `supervisor_then_admin`, coordinator linked Leave/Coverage,
  emergency retrospective boundary, Apply/recovery/outbox/observability, and ADR-005
  downstream authority terbukti. UI/API/browser, policy activation, and rollout remain
  explicitly outside Phase 4.

### Phase 5 — Supervisor UI/UX Contract, Wajib Mobile View

Phase ini baru dapat dinyatakan complete setelah parent Phase 0–4 serta child DC-L0–DC-L3 lulus.
Dengan demikian rancangan UI dimulai setelah contract dan domain flow kedua roadmap
stabil, bukan dari asumsi data yang belum dibuktikan.

- [x] Audit pola UI canonical Admin, Employee V2, Client, responsive navigation,
      modal, cards, table, empty/error/loading, dan accessibility.
- [x] Rancang information architecture Beranda, Kotak Persetujuan, Tim & Scope,
      Riwayat, Notifikasi, dan Profil.
- [x] Rancang mobile-first navigation, cards, detail, sticky/action sheet, filter,
      keyboard/focus, dan safe-area behavior.
- [x] Rancang desktop workspace tanpa menyalin kepadatan dashboard Admin.
- [x] Rancang bundle `Izin Tidak Masuk + Pengganti` untuk Kepala Regu dan review dua
      status domain pada Supervisor.
- [x] Definisikan visibility matrix field sensitif per approval type/persona.
- [x] Definisikan state pending, overdue, blocked, delegated, stale, invalidated,
      rejected, success, retry, offline, dan no-scope.
- [x] Buat wireframe semua critical path untuk mobile dan desktop.
- [x] Review route/menu/label terhadap canonical registry sebelum UI coding.

Output wajib:

- `docs/08-REFERENCE/approval-routing/SUPERVISOR_WORKSPACE_UI_UX_CONTRACT.md`;
- mobile dan desktop wireframe/reference assets;
- page/route/component/state/accessibility matrix;
- Product/Operations/UI review record.

Gate Phase 5:

- [x] Mobile width minimum yang disepakati usable tanpa horizontal overflow.
- [x] Tidak ada Admin-only menu/data/action pada Supervisor design.
- [x] Seluruh UI label memetakan tepat satu canonical approval type/route.

Evidence penyelesaian:

- `docs/08-REFERENCE/approval-routing/SUPERVISOR_WORKSPACE_UI_UX_CONTRACT.md`;
- IA, desktop/mobile wireframe tekstual, allowlist visibility, state/retry/reload,
  accessibility, and DC-L4 lifecycle boundary dibekukan; ini bukan implementasi
  route/template/API/browser dan tidak mengaktifkan tenant atau policy.

### Phase 6 — Supervisor Workspace Implementation

- [x] Implementasikan dedicated shell dan redirect role `supervisor` ke
      `/dashboard/supervisor`.
- [x] Implementasikan scoped inbox aggregator, task detail, history, SLA, Team &
      Scope, notification, dan profile.
- [x] Implementasikan responsive/mobile behavior sesuai Phase 5 contract.
- [x] Implementasikan limited projection dan server-side Admin-route denial.
- [x] Implementasikan decision confirmation, reject reason, delegation, blocked,
      stale revision, reload, dan retry behavior.
- [x] Pertahankan compatibility Admin UI selama migration window.
- [x] Tambahkan template/JS syntax, API/integration, accessibility, desktop, mobile,
      dan browser E2E tests.
- [x] Selesaikan checklist DC-L4 untuk integrasi Duty Coverage/Kepala Regu/Admin ke
      workspace dan UI contract.

Output wajib:

- `docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_PHASE6_SUPERVISOR_UI.md`;
- screenshot/browser evidence desktop dan mobile;
- route/accessibility/overflow/reload regression report.

Implementation evidence:

- `docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_PHASE6_SUPERVISOR_UI.md`;
- redirect, shell, scoped `Penggantian` inbox/detail/decision API, responsive CSS,
  loading/empty/error/retry, server guard, and Chromium desktop/390px mobile reload
  proof terbukti dengan 17 PASS, 0 FAIL, 0 SKIP;
- DC-L4 Employee Coordinator inbox/detail/decision API memakai canonical
  `AbsenceCoverageRoutingService.decide` command. Chromium membuktikan escalation,
  terminal rejection via keyboard, stale-revision retry via keyboard, reload-safe
  inbox refresh, dan 390px overflow.
- Admin policy/assignment/responsibility/activation and SLA-takeover control plane
  is available at `/dashboard/admin/approval-routing`, with feature, tenant, role,
  and permission guards. Full focused DC-L4/Phase-6 matrix: 61 PASS, 0 FAIL, 0 SKIP.
  This closes the local implementation gate only; rollout remains default-off
  pending DC-L5 evidence.

Gate Phase 6:

- [x] Supervisor menyelesaikan critical path tanpa membuka dashboard Admin.
- [x] Direct URL dan API Admin-only tetap 403/404 sesuai redaction contract.
- [x] Desktop dan mobile E2E lulus dengan 0 unexplained failure.

### Phase 7 — Adapter Lanjutan

- [x] Migrasikan Attendance correction setelah Leave pilot stabil.
- [x] Migrasikan Timesheet tanpa mengubah lock authority.
- [x] Migrasikan normal/high-risk Overtime sesuai policy risk.
- [x] Migrasikan Movement/Rehire dengan Supervisor -> Admin route.
- [x] Tahan Payroll-impacting final control sampai threat/risk review disetujui.
- [x] Jalankan regression owner dan downstream setelah setiap adapter, bukan sekaligus
      di akhir.

Checkpoint runtime (2026-08-21): Attendance correction, Timesheet, normal/high-risk
Overtime, Movement, dan Rehire memiliki adapter source, owner callback, legacy-bypass
guard, focused test, dan evidence lokal. Semua tetap default-off; tidak ada policy
tenant, assignment, feature rollout, atau final Payroll control yang diaktifkan.

Output wajib:

- satu evidence record per adapter dan updated canonical registry;
- compatibility removal candidate list tanpa menghapus path pada phase ini.

Evidence Attendance correction:

- `docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_PHASE7_ATTENDANCE_REGULARIZATION.md`;
- adapter hanya membuka route `admin_direct`, tetap default-off sampai policy aktif,
  dan menjalankan terminal decision melalui callback owner Attendance yang atomik;
- compatibility review: `attendance_manual_legacy` tetap compatibility-only dan
  tidak dihapus pada phase ini.

Evidence Timesheet period:

- `docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_PHASE7_TIMESHEET_PERIOD.md`;
- ketika policy aktif menghasilkan task, endpoint approval legacy ditolak dengan
  `approval_routing_required`; hanya callback Routing yang dapat memanggil owner
  transition dan mengunci Attendance calculation;
- compatibility review: endpoint legacy tetap canonical ketika feature/policy off
  atau tidak ada task Routing aktif; tidak ada reopen/lock path yang dihapus.

Evidence Overtime request dan Movement/Rehire:

- `docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_PHASE7_OVERTIME_REQUEST.md`;
- `docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_PHASE7_EMPLOYEE_MOVEMENT_REHIRE.md`;
- normal Overtime memakai `supervisor_primary` di bawah threshold; high-risk memakai
  `supervisor_then_admin` dengan actor terpisah; Movement/Rehire memakai
  `supervisor_then_admin`; seluruh terminal callback tetap memanggil owner domain;
- legacy decision hanya diblokir ketika instance Routing aktif dan tidak dihapus.

Gate Phase 7:

- [x] Setiap adapter mempunyai owner, tests, rollback, dan target opt-in sendiri.
- [x] ADR-005 chain tetap green.

Verification 2026-08-21: 6 focused adapter PASS, 46 Attendance/routing/downstream
PASS, 38 Timesheet/Overtime/Attendance-to-Payroll PASS, dan 16 Movement/Rehire PASS;
0 FAIL, 0 SKIP pada seluruh command yang dijalankan.

### Phase 8 — Security, Operations, dan Controlled Rollout

- [ ] Jalankan unit, domain, API/integration/database, regression, smoke, security,
      browser/E2E, accessibility, performance, migration, backup, dan restore.
- [ ] Verifikasi IDOR lintas tenant/Client/Site, legacy branch alias, dan data
      minimization.
- [ ] Verifikasi scheduler SLA, outbox/retry, consistency alert, audit reconstruction,
      delegation expiry, reassignment, dan Admin takeover.
- [ ] Pilot disposable lalu tenant/type/scope tunggal dengan feature default off.
- [ ] Rekam operator feedback desktop dan physical/mobile target bila tersedia.
- [ ] Siapkan runbook kill switch, blocked task, incident, rollback, dan recovery.
- [ ] Perluas rollout hanya setelah gate sebelumnya green dan sign-off tersedia.
- [ ] Selesaikan checklist DC-L5 dan tautkan hasilnya ke combined rollout evidence.

Output wajib:

- `docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_PHASE8_ROLLOUT.md`;
- operator runbook, test totals, pilot record, rollback result, dan sign-off matrix.

Prepared handoff pack:

- `docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_PHASE8_OPERATIONAL_HANDOFF.md`;
- contains target-pilot preflight, named owner/sign-off matrix, kill-switch,
  incident, rollback, and recovery boundaries; it is non-mutating and does not
  authorize external rollout.

Gate Phase 8:

- [ ] 0 unexplained FAIL; seluruh SKIP memiliki batas evidence yang jelas.
- [ ] Tidak ada synthetic/pilot data tersisa pada active tenant database.
- [ ] External go-live dipisahkan dari local readiness.

### Phase 9 — Closure dan Mandatory UI Recommendation

- [ ] Pastikan seluruh checkbox parent dan child selesai atau gap eksternal dinyatakan
      eksplisit tanpa klaim DONE palsu.
- [ ] Update canonical module docs setelah implementation benar-benar berjalan.
- [ ] Rekam commit, migration, tests, rollout, known risk, dan operator ownership.
- [ ] Audit ulang duplicate route/domain/permission/event/schema naming.
- [ ] Pada handoff akhir, wajib merekomendasikan follow-up rancangan/penyempurnaan UI
      Supervisor dengan mobile view berdasarkan browser dan operator feedback.
- [ ] Rekomendasi UI lanjutan wajib menyebut prioritas, temuan usability, perubahan
      mobile/desktop yang diusulkan, dan apakah aman langsung dikerjakan.

Gate Phase 9:

- [ ] Roadmap tidak ditutup tanpa rekomendasi UI Supervisor mobile-view tersebut.
- [ ] Status lokal, external rollout, dan remaining risk dilaporkan terpisah.

## 15. Test Matrix Minimum

- [ ] Existing direct/current workflows tetap green tanpa policy.
- [ ] Supervisor login tidak membuka Admin dashboard/menu/endpoint.
- [ ] Role saja tanpa domain permission atau scope selalu ditolak.
- [ ] Permission saja tanpa assignment task juga ditolak.
- [ ] Cross-tenant, cross-client, cross-site, dan legacy branch-alias IDOR ditolak.
- [ ] Deterministic primary/backup, delegation, expiry, dan Admin takeover terbukti.
- [ ] Self-approval dan same-actor multi-layer ditolak.
- [ ] Request edit menginvalidasi prior decisions.
- [ ] Double click, stale revision, competing decision, retry, dan reload aman.
- [ ] Domain failure tidak meninggalkan routing completed.
- [ ] SLA tidak pernah auto-approve.
- [ ] Linked Leave/Coverage tidak menghasilkan duplicate case atau success parsial.
- [ ] Mobile/desktop inbox, detail, reject, blocked, dan history E2E lulus.
- [ ] ADR-005 chain dan Duty Coverage Roster authority tetap green.

### 15.1 Format Evidence Wajib Setiap Phase

Setiap evidence phase minimum merekam:

- scope dan checklist yang diselesaikan;
- keputusan contract/naming dan drift yang ditemukan;
- file code/schema/migration/UI/docs yang berubah;
- data fixture/disposable database yang digunakan;
- exact command dan test totals `PASS/FAIL/SKIP` beserta durasi;
- root cause setiap failure dan bukti rerun setelah perbaikan;
- security/tenant/downstream/browser boundary yang benar-benar terbukti;
- rollback/recovery result;
- gap eksternal yang belum dapat diverifikasi;
- commit/branch/tanggal/actor dan gate phase berikutnya.

Evidence tidak boleh hanya berisi kesimpulan “berhasil” tanpa command, hasil, dan
traceability ke checklist.

## 16. Keputusan yang Dianggap Disetujui untuk Perencanaan

Karena pengguna memilih mengikuti rekomendasi standar, roadmap memakai default:

1. Supervisor adalah existing fixed role dengan workspace khusus.
2. Approval rutin diarahkan ke primary Supervisor.
3. Admin menjadi configurator, escalation/takeover, dan high-risk/final approver.
4. Routing diaktifkan per approval type dan scope, tidak global sekaligus.
5. Scope precedence canonical adalah Site -> Client -> Tenant; legacy `branch_id`
   hanya compatibility alias menuju Site.
6. Tidak ada auto-approve; SLA breach hanya reminder/escalation.
7. Primary dan backup approver ditentukan eksplisit dan deterministik.
8. Self-approval, same-actor multi-layer, dan silent fallback dilarang.
9. Kepala Regu adalah optional Employee layer sebelum Supervisor.
10. Existing request dan workflow tetap legacy/current sampai opt-in.
11. Untuk izin tidak masuk yang membutuhkan coverage, Kepala Regu memutuskan step
    approval dan memasukkan Employee pengganti canonical beserta consent.
12. Izin tanpa pengganti valid dapat dieskalasi, tidak ditolak otomatis.

## 17. Non-Scope Roadmap

- membuat Supervisor menjadi Employee portal variant;
- memberikan semua Admin permission kepada Supervisor;
- generic engine yang menulis status/side effect domain langsung;
- satu tombol untuk mengaktifkan semua approval tenant;
- auto-approve, AI approval, bulk approval, atau approval melalui chat;
- mengganti Client Admin/Client Supervisor contract tanpa audit terpisah;
- rollout production sebelum phase gate dan sign-off relevan.

## 18. Rekomendasi

Checkpoint berikutnya adalah Phase 3 Izin Tidak Masuk dan linked Duty Coverage.
Phase 2 sudah menyediakan routing foundation default-off, six-table schema,
permission vocabulary, CAS/idempotency, immutable event, SLA, takeover, dan
consistency detector tanpa endpoint atau tenant opt-in. Phase 3 wajib memakai
adapter owner-domain dan checklist child DC-L0/DC-L1/DC-L3 yang sama; jangan membuat
generic writer atau status kedua pada Leave maupun Duty Coverage.

Setelah seluruh checklist parent dan child selesai, handoff wajib tetap memberikan
rekomendasi khusus untuk evaluasi dan penyempurnaan UI Supervisor dengan mobile view.
Kewajiban ini dikunci pada Phase 9 agar tidak hilang ketika backend dan rollout sudah
terlihat selesai.
