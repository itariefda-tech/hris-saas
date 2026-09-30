---
title: Employee Capability architecture and migration design
document_type: execution
status: ACTIVE
module: employee/work-rules
concern: employee-capability-architecture
last_verified: 2026-09-30
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - services/mobile_employee.py
  - templates/dashboard/admin_policies.html
  - templates/dashboard/admin_employee_capabilities.html
  - tests/test_employee_capability_phase4.py
  - tests/test_leave_policy_toggle.py
  - tests/test_employee_dashboard_v2.py
---

# Employee Capability — rancangan arsitektur

Status eksekusi saat ini: **Phase 0–5 sudah tersedia pada runtime production. Tenant
operasional 2 sudah menjalani checksum-gated full cutover dan operator UAT tanpa
regresi Dashboard Android yang dilaporkan. Tenant yang memiliki marker cutover memakai
Employee Capability sebagai authority availability; tenant lain tetap memakai
compatibility behavior lama.** Evidence awal berada di
[EMPLOYEE_CAPABILITY_PHASE0_CONTRACT_AUDIT.md](../../08-REFERENCE/employee/EMPLOYEE_CAPABILITY_PHASE0_CONTRACT_AUDIT.md).

Builder Superadmin menyediakan scope `Semua`, `Project`, `Jabatan`, dan `Employee`.
Scope backend `CLIENT` tetap tersedia untuk compatibility writer tetapi tidak lagi
ditawarkan di UI. Builder global sekarang menjadi parent binder Work Rules; adapter
Project Workspace memakai Project dari URL dan melepas panel selector Project.

## 1. Tujuan

Membangun satu authority untuk keputusan apakah fasilitas Employee tersedia pada
tenant, Site, Client, Employee, dan tanggal tertentu, tanpa menghapus atau langsung
memindahkan owner domain yang sedang digunakan.

Target utama:

- tier/add-on membatasi entitlement maksimum;
- tenant/operator mengatur fasilitas sesuai kebutuhan operasional;
- Attendance, Leave, dan Break tetap memiliki regulasi dan fakta domain masing-masing;
- web legacy, Employee V2, mobile, admin, dan endpoint transaksi memakai keputusan
  capability yang konsisten;
- perubahan dapat di-roll back tanpa kehilangan data atau memutus consumer lama.

## 2. Non-goals

Rancangan ini tidak:

- menghapus `attendance_policies`, `leave_policies`, atau `break_schedules`;
- mengganti owner `attendance_events`, `leave_requests`, atau break event/history;
- mengubah perhitungan Attendance-to-Payroll;
- mengubah role/permission model secara diam-diam;
- memberi Employee hak mengatur capability miliknya sendiri;
- membuat user bebas menciptakan capability atau endpoint baru;
- melakukan deployment, production migration, atau perubahan data live.

## 3. Dua dimensi capability

Capability catalog tidak boleh hanya memiliki boolean ON/OFF. Setiap capability harus
memiliki minimal dua dimensi:

```text
commercial_mode:
  CORE | TIER_GATED

tenant_control:
  FIXED | CONFIGURABLE
```

Contoh:

- `CORE + CONFIGURABLE`: Leave Request, Attendance GPS, Break Time;
- `TIER_GATED + CONFIGURABLE`: Guard Tour, Patroli Ops, AI Analysis;
- `CORE + FIXED`: capability keamanan atau lifecycle yang tidak boleh dimatikan
  tenant.

Capability `TIER_GATED` boleh memiliki setting tenant, tetapi tenant hanya dapat
mengubahnya jika entitlement Platform aktif.

## 4. Capability catalog

Capability harus terdaftar dalam catalog resmi. Builder hanya memilih capability
yang sudah dikenal sistem; builder tidak membuat key arbitrary.

Kontrak minimal catalog:

```json
{
  "key": "attendance.break_time",
  "label": "Break Time",
  "domain": "attendance",
  "commercial_mode": "CORE",
  "tenant_control": "CONFIGURABLE",
  "default_enabled": true,
  "regulation_owner": "break_time",
  "sensitive": false
}
```

Catalog dapat dimulai sebagai registry code yang versioned. Penyimpanan database
untuk catalog hanya diperlukan jika Platform benar-benar membutuhkan catalog yang
dapat dikelola tanpa release code.

## 5. Capability keys awal

```text
attendance
attendance.gps
attendance.qr
attendance.selfie
attendance.auto_checkout
attendance.break_time
patrol.guard_tour
patrol.ops
leave.request
leave.annual
leave.sick
leave.permission
leave.special
leave.unpaid
```

Makna key:

- `attendance` adalah parent availability untuk fasilitas Attendance;
- method GPS/QR/Selfie adalah capability turunan;
- `attendance.auto_checkout` hanya mengontrol feature availability; timing dan
  calculation tetap domain Attendance;
- `attendance.break_time` mengontrol Break In/Out dan akses flow baru;
- `leave.request` adalah parent request availability;
- jenis Leave adalah capability turunan;
- Guard Tour dan Patroli Ops tidak lagi dimiliki secara semantik oleh Attendance,
  walaupun kolom lama masih dipertahankan sebagai compatibility source.

## 6. Data ownership baru

Nama konseptual yang disiapkan:

```text
capability_catalog
employee_capability_settings
employee_capability_values
```

`employee_capability_settings` memiliki metadata versioned:

```text
id
tenant_id
scope_type       TENANT | CLIENT | SITE | POSITION | EMPLOYEE
client_id
site_id
position_id
employee_id
effective_from
effective_to
status           active | inactive | archived
revision
created_by_user_id
updated_by_user_id
created_at
updated_at
superseded_by_setting_id
superseded_at
```

`employee_capability_values` menyimpan satu nilai per capability key:

```text
setting_id
capability_key
enabled
updated_at
```

Entitlement SaaS tidak disalin ke tabel ini. Resolver tetap membaca source
subscription/package/add-on Platform sebagai batas komersial.

Regulasi domain tetap berada pada owner lama selama migration:

```text
attendance_policies  → regulasi Attendance dan konfigurasi operasional lama
leave_policies       → regulasi Leave/compatibility lama
break_schedules      → regulasi Break Time
```

Flag availability lama secara bertahap menjadi compatibility input, bukan writer
canonical baru.

## 7. Resolution contract

Proposed service:

```python
resolve_employee_capabilities(
    *,
    tenant_id,
    employee_id,
    client_id,
    site_id,
    as_of_date,
) -> dict
```

Capability availability tidak memiliki dimensi `shift_id`. Shift diteruskan kepada
resolver regulasi Attendance/Break setelah capability dinyatakan tersedia.

Precedence scope:

```text
EMPLOYEE > POSITION > SITE > CLIENT > TENANT > compatibility default
```

Keputusan setiap capability:

```text
platform_entitlement
AND tenant_capability_setting
AND role_permission
AND resource_scope
AND lifecycle/assignment_condition
```

Regulasi domain dievaluasi setelah capability tersedia. Capability resolver tidak
menentukan hasil Leave approval, Attendance calculation, atau Payroll.

Output minimal:

```json
{
  "capabilities": {
    "attendance.gps": {
      "enabled": true,
      "source": "site_setting",
      "reason": null
    },
    "attendance.break_time": {
      "enabled": false,
      "source": "site_setting",
      "reason": "disabled_by_tenant"
    }
  },
  "setting": {
    "id": 901,
    "scope_type": "SITE",
    "revision": 7,
    "effective_from": "2026-09-01",
    "effective_to": null
  },
  "domain_context": {
    "attendance_regulation_id": 301,
    "leave_regulation_id": 501,
    "break_regulation_id": 601
  }
}
```

`reason` wajib deterministic agar UI, audit, support, dan API error tidak membuat
interpretasi berbeda.

## 8. Endpoint contract dan compatibility

Endpoint baru yang disiapkan:

```text
GET  /api/admin/employee-capabilities/effective
POST /api/admin/employee-capabilities/settings
GET  /api/employee/capabilities
```

Nama final harus mengikuti blueprint route repository sebelum implementation.

Endpoint lama tidak langsung dihapus:

```text
GET  /dashboard/admin/policies
POST /dashboard/admin/policies/create
POST /dashboard/admin/policies/<id>/update
POST /dashboard/admin/policies/<id>/end
POST /dashboard/admin/policies/<id>/delete
POST /dashboard/admin/policies/leave-policy/save
```

Selama transition, endpoint lama menjadi compatibility adapter. Toggle availability
di dalamnya mendelegasikan ke `employee_capability_settings`; konfigurasi regulasi
tetap diteruskan ke domain owner lama.

Consumer runtime lama tetap dipertahankan:

```text
/api/employee/dashboard-v2
/api/employee/legacy-state
/api/attendance/readiness
/api/attendance/proof
/api/attendance/checkin
/api/attendance/checkout
/api/leave/request
/api/leave/my
/api/v1/mobile/attendance/today
/api/v1/mobile/attendance/checkin
/api/v1/mobile/attendance/checkout
/api/v1/mobile/leave/requests
```

Response lama tetap tersedia. Field baru boleh ditambahkan secara additive:

```json
{
  "policy": {
    "allow_gps": true,
    "allow_qr": true,
    "require_selfie": false
  },
  "capabilities": {
    "attendance.gps": true,
    "attendance.qr": true,
    "attendance.selfie": false,
    "attendance.break_time": true,
    "leave.request": true
  },
  "capability_revision": 7
}
```

## 9. Break Time contract

`attendance.break_time` adalah facility gate, bukan pengganti regulasi Break Time.

Jika ON:

- Break In/Out boleh ditawarkan sesuai Assignment, roster, dan break regulation;
- endpoint break tetap memakai validation dan event writer Attendance;
- history dan calculation memakai owner Attendance.

Jika OFF:

- UI tidak menampilkan flow baru atau menandainya unavailable;
- endpoint baru `break-start` menolak dengan error stabil seperti
  `CAPABILITY_DISABLED`;
- endpoint `break-end` tetap boleh menyelesaikan break aktif yang dimulai saat
  capability masih ON, dengan reason recovery/close-after-disabled;
- tidak ada break event/history yang dihapus;
- status close dicatat dalam audit.

Aturan close-after-disabled wajib diuji agar toggle OFF tidak membuat Employee
terjebak dalam break aktif atau merusak Attendance calculation.

## 10. Migration phases

### Phase 0 — Contract and inventory

Status: **COMPLETE-LOCAL — external evidence pending**.

- catalog, vocabulary, scope, precedence, dan compatibility default telah
  difinalisasi;
- resolver, route, template, mobile, test, dan raw SQL lokal telah diinventaris;
- replacement contract untuk consumer lama telah disiapkan;
- external consumer melalui access log belum diverifikasi dan tetap menjadi gate
  deprecation/removal;
- tidak ada runtime change.

Evidence: [Employee Capability Phase 0 contract and consumer audit](../../08-REFERENCE/employee/EMPLOYEE_CAPABILITY_PHASE0_CONTRACT_AUDIT.md).

### Phase 1 — New read model and shadow resolver

Status: **LOCAL FOUNDATION COMPLETE — runtime adoption pending**.

- schema/catalog/settings/value baru dibuat additive tanpa mengubah source lama;
- catalog awal di-seed secara idempotent;
- resolver baru hanya tersedia sebagai shadow helper dan tidak dipanggil oleh route
  transaksi;
- CLI `employee-capability-shadow-report` menyediakan observability read-only;
- regression test precedence dan schema lulus pada database disposable;
- backfill dari source lama dan divergence sampling per consumer belum diaktifkan;
- tidak ada response atau writer runtime yang berubah.

### Phase 2 — Runtime read adoption

Status: **COMPLETE-LOCAL — read adoption and guarded enforcement complete**.

Tahap yang sudah dilakukan:

- Dashboard Employee V2 menambahkan effective `employee_capabilities`, revision,
  dan shadow mismatch count tanpa menghapus payload `capabilities` lama;
- Mobile Attendance Today menambahkan field capability yang sama secara additive;
- legacy employee state menambahkan projection capability/revision tanpa mengubah
  readiness lama;
- Attendance readiness dan proof menambahkan projection capability/revision/reason;
- check-in dan check-out membaca resolver capability; enforcement dilindungi rollout
  switch `EMPLOYEE_CAPABILITY_ENFORCEMENT_ENABLED` yang default OFF;
- ketika switch ON, check-in menolak parent/method capability OFF dengan
  `CAPABILITY_DISABLED`; check-out tetap menjadi recovery path untuk menutup instance
  Attendance yang sudah aktif;
- Leave request web/mobile membaca parent `leave.request` dan capability jenis Leave
  melalui submission owner yang sama;
- draft Leave yang sudah ada diperiksa kembali ketika submit; cancel tetap tersedia;
- mobile mempertahankan `CAPABILITY_DISABLED` pada respons dan idempotent replay;
- Mobile Attendance check-in membaca capability parent/method dan mempertahankan
  `CAPABILITY_DISABLED` pada idempotent replay;
- Mobile Attendance checkout tetap menjadi recovery path ketika capability berubah
  OFF setelah check-in;
- Break start membaca `attendance.break_time`, readiness/UI tidak menawarkan start
  baru ketika OFF, dan Break end tetap tersedia untuk menutup break aktif;
- compatibility projection tetap bersumber dari resolver Attendance/Leave/vertical
  access lama ketika setting baru belum ada;
- tidak ada perubahan writer Attendance, Leave request, Break transition, permission,
  atau response sukses lama.

Tahap berikutnya tetap harus dilakukan bertahap pada:

1. Employee Dashboard V2 — selesai lokal;
2. legacy-state dan legacy dashboard — legacy-state selesai lokal;
3. Attendance readiness/proof/check-in/out — selesai lokal; rollout switch tetap
   default OFF;
4. Leave request web dan mobile — selesai lokal; rollout switch tetap default OFF;
5. mobile Attendance today/check-in/checkout — selesai lokal;
6. Break start/end — selesai lokal dengan recovery close-after-disabled.

Seluruh tahap Phase 2 mempertahankan response compatibility dan memiliki server-side
enforcement test. Rollout tetap default OFF sampai activation decision terpisah;
Phase 3 admin write adapter tidak otomatis dimulai oleh penyelesaian Phase 2.

### Phase 3 — Admin write adapter

Status: **RELEASED — backend, Admin UI, penyederhanaan scope, dan scope Jabatan sudah
dipromosikan serta dideploy; grouping Work Rules dan Project adapter berada pada
worktree saat ini**.

Implementation evidence in release `c7b3d70dd0c7`:

- `POST /api/admin/employee-capabilities/settings` is the canonical transactional writer;
- `GET /api/admin/employee-capabilities/effective` and `GET /api/employee/capabilities`
  expose the same resolved read contract;
- `GET /api/admin/employee-capabilities/history` exposes the scope-safe, PII-minimized
  save log used by the builder;
- legacy Attendance Policy, Leave Policy, and Break Schedule writers delegate
  availability values to the capability setting while retaining their own regulation
  tables and runtime owners;
- optimistic locking rejects stale `revision` with `CAPABILITY_STALE_REVISION`;
- capability writes record `employee_capability_setting` audit events and preserve
  tenant/resource scope guards.

Canonical save is append-only per logical scope: a new setting/revision is inserted,
and every overlapping open canonical set is closed on the day before the new effective
date (or archived when it begins on/after the new date, including a future set). The prior row records its
successor through `superseded_by_setting_id` and `superseded_at`, so an unexpired
`effective_to` never leaves two simultaneously applicable canonical sets. Partial
canonical changes inherit values absent from the payload; source-bound compatibility
writes remain mutable only through their own adapters.

Focused evidence: `tests/test_employee_capability_phase3.py` — 5 passed.

Additive Admin UI slice:

- `GET /dashboard/admin/employee-capabilities` menyediakan tool builder khusus
  `hr_superadmin` dengan scope Tenant, Client, Project/Site, dan Employee;
- field mengikuti susunan vertikal label di atas dan input di bawah, responsif untuk
  desktop/mobile, serta memakai kartu toggle per domain Attendance, Leave, dan Patrol;
- UI membaca effective decision dari endpoint canonical dan menyimpan melalui writer
  revision-safe yang sama; setting hasil compatibility writer tidak ditimpa langsung;
- requested state capability tier-gated ditampilkan terpisah dari effective state agar
  entitlement paket tetap menjadi batas akhir;
- grid capability memakai tiga kolom desktop, dua kolom pada lebar hingga 1080px, dan
  satu kolom pada lebar hingga 600px; log simpan perubahan menandai set yang sedang
  berlaku dan yang sudah digantikan;
- `leave.request` adalah parent availability: OFF memproyeksikan seluruh jenis Leave
  sebagai OFF serta mengunci kartu jenis di builder, tanpa menghapus preferensi jenis
  tersebut. Bootstrap Android memakai parent ini untuk menonaktifkan tab, shortcut,
  dan form pengajuan Leave. Leave approval existing tetap domain-owned oleh Leave;
- konteks builder dipisah menjadi panel Project yang dapat dilepas dan panel target
  Jabatan/Employee, sehingga komponen dapat dipakai ulang di Project Workspace tanpa
  membuat owner atau identity Project baru;
- builder Superadmin menampilkan hanya Semua, Project, Jabatan, dan Employee; scope
  Client tetap menjadi compatibility backend, sedangkan Position canonical memakai
  `positions.id` dan berada tepat di bawah override Employee pada precedence resolver;
- saat scope Jabatan dipilih, field Employee disembunyikan dan tombol pemuat keputusan
  effective menggunakan label `Apply`;
- entrypoint global menjadi parent binder Work Rules, sedangkan entrypoint Project
  Workspace menjadi tab Scheduling ketiga tanpa selector Project kedua dan memakai
  guard `project_site_id` pada API canonical;
- UI tidak menulis `attendance_policies`, `leave_policies`, atau `break_schedules`, tidak
  menjalankan migrasi data, dan tidak mengaktifkan
  `EMPLOYEE_CAPABILITY_ENFORCEMENT_ENABLED`; Attendance hari berjalan tetap memakai
  compatibility flow lama.

Focused UI evidence: `tests/test_employee_capability_admin_ui.py` — render, layout
contract, navigation visibility, canonical API wiring, dan tier requested/effective
separation.

- endpoint capability baru menjadi canonical writer;
- endpoint lama mendelegasikan toggle dan memberi audit compatibility;
- regulasi Attendance/Leave/Break tetap disimpan pada domain owner;
- optimistic locking memakai `revision`.

### Phase 4 — Deprecation evidence

Status: **RELEASED — evidence collection ready; external observation pending**.

- configuration route-hit dan canonical/legacy writer usage dicatat secara best-effort
  ke `audit_logs` dengan entity `employee_capability_telemetry`;
- endpoint Android dan Attendance operasional tidak diberi synchronous telemetry write,
  sehingga traffic presensi hari berjalan tidak berubah;
- CLI `employee-capability-phase4-report` merangkum usage, menghasilkan rollback
  fingerprint tanpa PII, dan selalu menolak legacy removal sampai external access-log
  evidence serta persetujuan cutover tersedia;
- CLI `employee-capability-phase4-rehearsal` hanya dapat berjalan ketika tiga guard
  disposable terpenuhi: `PRESENSI_DB_PATH` eksplisit, environment
  `EMPLOYEE_CAPABILITY_REHEARSAL_DISPOSABLE=1`, dan `--confirm-disposable`;
- rehearsal memproyeksikan legacy Attendance Policy, Leave Policy, dan Break Schedule
  ke capability di dalam savepoint lalu melakukan rollback serta membandingkan
  fingerprint sebelum/sesudah;
- local zero-use tanpa event hanya berstatus candidate; tidak pernah dianggap bukti
  production atau izin menghapus compatibility path.

Evidence: [Employee Capability Phase 4 deprecation evidence](../../07-EVIDENCE/regression-reports/20260925-employee-capability-phase4-deprecation-evidence.md).

Tidak ada penghapusan otomatis pada fase ini.

### Phase 5 — Full migration and legacy availability retirement

Status: **PRODUCTION APPLIED FOR TENANT 2 — tenant lain tetap marker-scoped**.

- preflight menghasilkan checksum source per tenant, memblokir ownership yang tidak
  dapat dipetakan, dan memblokir perbedaan availability antar-Shift karena capability
  tidak memiliki dimensi `shift_id`;
- apply mewajibkan checksum preflight, backup SQLite terpisah, dan konfirmasi cutover;
- baseline tenant serta seluruh Attendance Policy, Leave Policy, dan Break Schedule
  diproyeksikan ke setting capability tanpa mengubah tabel regulasi;
- fingerprint penuh `attendance`, `attendance_events`, dan
  `attendance_calculations` dibandingkan di dalam transaksi; perbedaan sekecil apa pun
  menyebabkan rollback;
- marker `employee_capability_cutovers` mengaktifkan enforcement dan menghentikan
  legacy availability writer hanya untuk tenant yang sudah selesai dimigrasikan;
- setelah marker aktif, tab dan halaman authoring Policies/Leave Policy disembunyikan;
  URL lamanya diarahkan ke workspace Shift, sedangkan Break Time, Shift, dan Holiday
  tetap tersedia;
- endpoint dan bentuk response Android tetap dipertahankan. Field policy lama menjadi
  projection dari capability agar APK lama tidak perlu diubah;
- kolom/tabel Attendance, Leave, dan Break tidak dihapus karena tetap merupakan owner
  regulasi dan fakta. Yang dipensiunkan adalah authority flag availability-nya;
- rehearsal penuh pada snapshot database lokal: 3 tenant migrated, 9 settings,
  86 values, SQLite integrity `ok`, foreign-key check kosong, dan seluruh fingerprint
  fakta Attendance identik.

CLI operasional:

```text
employee-capability-migration-preflight --tenant-id <id> --json-output
employee-capability-migration-apply --tenant-id <id> \
  --expected-checksum <checksum> --backup-path <sqlite-backup> \
  --confirm-cutover --json-output
```

Setiap apply tenant berikutnya tetap merupakan data-operation terpisah dan harus
menggunakan backup serta checksum yang dihasilkan langsung pada target production.

## 11. Validation and acceptance gates

Minimum acceptance:

- tier OFF selalu mengalahkan tenant ON;
- tenant OFF selalu mengalahkan default ON;
- scope Employee mengalahkan Site, Client, dan Tenant;
- effective date dan end date konsisten pada semua consumer;
- capability response web dan mobile memiliki keputusan sama;
- endpoint transaksi menolak capability OFF di server, bukan hanya di UI;
- Leave approval/status tetap dimiliki Leave;
- Attendance event/calculation tetap dimiliki Attendance;
- Break Time OFF tidak menghapus history dan tidak meninggalkan break aktif tanpa
  recovery;
- old endpoint dan response tetap berjalan selama migration;
- tenant isolation dan permission tetap fail closed;
- rollback ke resolver lama dapat dilakukan tanpa kehilangan data.

## 12. Keputusan Phase 0 dan risiko tersisa

- `attendance.break_time` ditetapkan sebagai `CORE + CONFIGURABLE`.
- method Attendance boleh memakai scope Employee; permission, Assignment, resource
  scope, dan regulasi domain tetap menjadi gate terpisah.
- Guard Tour dan Patroli Ops memakai add-on/flag lama sebagai fallback migration;
  entitlement Platform tetap menjadi ceiling.
- ketika setting baru tidak ada, compatibility projection harus meniru hasil lama,
  bukan mengubahnya menjadi fail-closed secara diam-diam;
- capability setting tidak memakai `shift_id`; shift tetap milik regulasi domain;
- audit external consumer belum tersedia. Phase 1 additive/shadow boleh berjalan,
  tetapi endpoint lama tidak boleh diberi removal date atau dihapus sebelum access-log
  evidence tersedia.

Phase 1 wajib menyediakan fixture representative, divergence report, dan rollback
plan sebelum runtime read adoption dipertimbangkan.
