---
title: "Shift Rotation & Crew for Outsource — Implementation Design"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/shift-work-mode.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Shift Rotation & Crew for Outsource — Implementation Design

## Document Status

- Status: **RCR-5 COMPLETED / LOCAL DISPOSABLE REHEARSAL GREEN / EXTERNAL PILOT PENDING**
- Date opened: 2026-08-07
- Domain: Shift, Work Mode, Roster, Assignment, Attendance
- Primary use case: Employee outsourcing dengan pola kerja bergilir per client/site
- Product scope: Fitur reusable untuk seluruh tenant; outsourcing memakai scope Client, Site, dan Assignment
- Canonical schedule authority: `employee_rosters`
- Implementation status: **RCR-0 through RCR-5 completed and published; local disposable
  rehearsal green; external pilot evidence pending**

Dokumen ini adalah rancangan kerja aktif. Checklist hanya boleh ditandai selesai setelah
implementasi, automated regression, dan bukti persistence terkait benar-benar tersedia.

## 1. Outcome yang Dituju

Admin dapat membuat jadwal shift outsourcing tanpa memasukkan shift satu per satu untuk
setiap employee dan tanggal.

Flow utama yang dituju:

```text
Pilih Client/Site dan periode
-> pilih atau buat template rotasi
-> bentuk Regu dan tetapkan anggota
-> tentukan tanggal acuan
-> preview kalender
-> perbaiki konflik
-> publish
-> employee_rosters individual
-> lock setelah final
```

Target pengalaman admin:

- konfigurasi normal dilakukan melalui satu wizard;
- pola dapat digunakan ulang lintas periode;
- employee dipilih dari Assignment aktif pada site;
- hasil terlihat dalam matriks seperti spreadsheet operasional;
- overnight dan off-day tidak membutuhkan perlakuan manual khusus;
- roster existing dan locked tidak ditimpa tanpa keputusan eksplisit;
- semua publish dapat ditelusuri ke template, batch, dan actor.

## 2. Keputusan Arsitektur

### 2.1 Fitur, Bukan Schedule Authority Baru

Nama fitur: **Rotasi & Regu**.

Penempatan:

```text
HR Management
└── Work Mode + Roster
    ├── Kalender Roster
    ├── Rotasi & Regu
    ├── Penyesuaian Harian
    ├── Import / Copy
    └── Lock & History
```

Rotasi dan Regu hanya menyimpan konfigurasi serta menghasilkan roster. Runtime
Attendance tidak boleh membaca template rotasi atau keanggotaan regu secara langsung.

```text
Rotation Template + Crew Membership
                 |
                 v
         preview/publish batch
                 |
                 v
          employee_rosters
                 |
                 v
 Attendance -> Calculation -> Timesheet -> Overtime -> Payroll
```

Dengan batas tersebut:

- `employee_rosters` tetap authority Employee/tanggal;
- resolver Attendance tidak memiliki fallback baru;
- Regu tidak menjadi owner Attendance atau Payroll;
- template dapat diubah tanpa menulis ulang histori;
- hasil publish tetap kompatibel dengan flow Attendance canonical.

### 2.2 Outsourcing Adalah Scope Operasional

Tidak dibuat mesin Shift khusus yang terpisah untuk employee outsourcing.

```text
Tenant provider
-> Client pengguna jasa
-> Site/proyek penempatan
-> Assignment aktif
-> Regu efektif
-> Roster harian
```

Fitur dapat dipakai tenant non-outsourcing. Untuk outsourcing, pilihan employee dan
otorisasi dibatasi oleh `tenant_id`, `client_id`, `site_id`, Assignment aktif, dan periode
efektif.

### 2.3 Canonical Identity

Kontrak roster yang dituju:

```text
tenant_id + employee_id + roster_date -> shift_id + work_mode_policy
```

`employee_user_id` tetap diperlakukan sebagai compatibility identity selama masih ada
consumer lama. Implementasi baru menggunakan `employee_id` sebagai identity utama dan
tidak menghidupkan kembali Assignment Shift sebagai authority.

## 3. Contoh Template Pertama

Nama template bawaan:

```text
3 Shift - 4 Regu - 8 Jam - 2/2/2/2
```

Shift Master:

| Kode | Nama | Mulai | Selesai | Overnight | Off day |
| --- | --- | --- | --- | --- | --- |
| P | Shift Pagi | 07:00 | 15:00 | Tidak | Tidak |
| S | Shift Sore | 15:00 | 23:00 | Tidak | Tidak |
| M | Shift Malam | 23:00 | 07:00 | Ya | Tidak |
| O | Off Day | - | - | Tidak | Ya |

Pola dasar delapan hari:

```text
Day index : 0 1 2 3 4 5 6 7
Shift     : P P S S M M O O
```

Contoh posisi pada tanggal acuan berdasarkan jadwal sumber:

| Regu | Phase index | Hasil delapan hari dari tanggal acuan |
| --- | ---: | --- |
| Regu I | 5 | M O O P P S S M |
| Regu II | 3 | S M M O O P P S |
| Regu III | 1 | P S S M M O O P |
| Regu IV | 7 | O P P S S M M O |

Formula:

```text
cycle_index = (days_since_anchor + crew_phase_offset) mod cycle_length
shift_id = template_day[cycle_index].shift_id
```

Phase tidak boleh dihitung dari nama hari. Siklus delapan hari melintasi minggu dan bulan.

## 4. Information Architecture dan UX

UI mengikuti `Calm Enterprise Dashboard`, `dashboard/base.html`, class dashboard existing,
binder tabs, cards, forms, badges, dan table wrapper yang sudah tersedia. Tidak dibuat
sidebar, topbar, theme, atau design system baru.

### 4.1 Tab Rotasi & Regu

Tab ini menjadi entry point utama untuk roster berulang dan mempunyai empat view:

1. **Template Rotasi** — daftar template, versi, scope, dan status.
2. **Regu & Anggota** — pembentukan regu serta membership efektif.
3. **Generate Roster** — wizard preview dan publish.
4. **Batch History** — hasil dry-run, publish, actor, checksum, dan konflik.

Pada mobile, binder tabs menggunakan horizontal scrolling. Matriks jadwal berada dalam
`.table-wrap` dan tidak dipaksa mengecilkan teks.

### 4.2 Wizard Generate Roster

#### Step 1 — Scope

Input:

- Client;
- Site/proyek;
- zona waktu site;
- Work Mode Policy;
- tanggal mulai dan selesai;
- template rotasi aktif.

Behavior:

- tenant berasal dari actor/session, bukan input bebas;
- Client Admin hanya melihat client miliknya;
- Site difilter berdasarkan Client;
- batas periode awal mengikuti bulk roster existing, maksimal 31 hari per batch;
- periode lebih panjang dibuat sebagai beberapa batch deterministik.

#### Step 2 — Regu dan Employee

Setiap regu ditampilkan sebagai panel dengan:

- nama dan kode regu;
- phase offset;
- Danru;
- daftar anggota;
- jumlah employee aktif;
- indikator konflik;
- tanggal efektif.

Admin dapat mencari, memilih banyak employee, dan memindahkan anggota antarregu. Employee
yang belum memiliki regu ditampilkan terpisah. Drag-and-drop bersifat enhancement; kontrol
select/move standar wajib tersedia agar tetap accessible.

#### Step 3 — Anchor Date

Admin memilih:

- tanggal acuan;
- posisi masing-masing regu pada tanggal tersebut; atau
- preset phase dari template.

UI menampilkan delapan hari pertama sebelum admin melanjutkan. Dengan demikian kesalahan
phase dapat ditemukan sebelum satu bulan roster dibuat.

#### Step 4 — Preview

Preview berbentuk matriks:

| Employee | Regu | Site | 01 | 02 | 03 | 04 | ... | Result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Employee A | I | Site A | M | O | O | P | ... | Create |
| Employee B | II | Site A | S | M | M | O | ... | Existing preserved |

Summary minimum:

- employee terpilih;
- jumlah tanggal;
- candidate roster;
- would create;
- unchanged;
- existing preserved;
- locked preserved;
- warning;
- blocked/error.

Preview disimpan sebagai dry-run batch dengan checksum. Dry-run tidak boleh menulis
`employee_rosters`.

#### Step 5 — Publish

Publish hanya menerima:

- batch key dry-run;
- source checksum yang sama;
- actor yang masih memiliki permission;
- state scope/template/membership/roster yang tidak berubah.

Jika source drift, publish ditolak dan admin diminta membuat preview baru. Apply bersifat
idempotent; replay tidak membuat roster ganda.

## 5. Proposed Data Model

Schema bersifat additive. Nama final dikonfirmasi saat Phase 0 audit implementation.

### 5.1 `shift_rotation_templates`

| Field | Tujuan |
| --- | --- |
| `id` | Primary key |
| `tenant_id` | Tenant owner |
| `client_id` | Optional client scope |
| `site_id` | Optional site scope |
| `name` | Nama operator-friendly |
| `code` | Stable template code |
| `cycle_length_days` | Panjang siklus, contoh 8 |
| `default_work_mode_policy_id` | Work Mode default |
| `version` | Versi immutable setelah digunakan |
| `status` | `draft`, `active`, `archived` |
| `effective_from`, `effective_to` | Periode berlaku |
| `created_by_user_id`, timestamps | Audit ownership |

Scope precedence yang diusulkan:

```text
site template > client template > tenant template
```

Tidak ada global cross-tenant template pada MVP.

### 5.2 `shift_rotation_template_days`

| Field | Tujuan |
| --- | --- |
| `template_id` | Parent template |
| `day_index` | Posisi `0..cycle_length_days-1` |
| `shift_id` | Shift untuk posisi tersebut |

Constraint:

```text
UNIQUE(template_id, day_index)
```

`shift_id` boleh muncul berulang. Ini adalah kebutuhan inti pola `P-P-S-S-M-M-O-O`.

### 5.3 `shift_crews`

| Field | Tujuan |
| --- | --- |
| `id` | Primary key |
| `tenant_id`, `client_id`, `site_id` | Scope penempatan |
| `template_id` | Template aktif |
| `name`, `code` | Regu I/II/III/IV |
| `phase_offset_days` | Offset siklus |
| `effective_from`, `effective_to` | Periode penggunaan |
| `status` | `draft`, `active`, `archived` |
| actor/timestamps | Audit |

### 5.4 `shift_crew_memberships`

| Field | Tujuan |
| --- | --- |
| `crew_id` | Parent regu |
| `employee_id` | Canonical employee identity |
| `assignment_id` | Context/reference, bukan Shift authority |
| `role` | `leader` atau `member` |
| `effective_from`, `effective_to` | Effective dating |
| actor/timestamps | Audit |

Aturan:

- satu employee tidak boleh mempunyai dua membership aktif yang overlap pada site sama;
- membership harus berada dalam rentang Assignment aktif yang sesuai;
- Danru adalah role, bukan Shift khusus;
- pemindahan regu menutup membership lama dan membuka membership baru;
- histori membership tidak dihapus saat employee pindah.

### 5.5 Batch Generation

Prioritas rancangan adalah memperluas infrastruktur `shift_r1g_bulk_batches` yang sudah ada
agar menerima `operation_type = rotation_generate`, bukan membuat engine batch kedua.

Batch minimum menyimpan:

- normalized request;
- template version;
- crew/member snapshot;
- preview rows;
- summary;
- source checksum;
- actor;
- dry-run/publish timestamps;
- error/conflict result.

Roster hasil publish menggunakan:

```text
source = rotation_template
source_reference = rotation_batch:<batch_key>
```

## 6. Lifecycle

### 6.1 Template

```text
draft -> active -> archived
```

Template Active yang sudah pernah dipublish tidak diedit in-place. Perubahan membuat versi
baru agar roster historis dapat dijelaskan.

### 6.2 Regu dan Membership

```text
draft -> active -> ended/archived
```

Perubahan anggota memakai effective date. Tidak ada hard delete untuk membership yang sudah
menghasilkan roster.

### 6.3 Generation Batch

```text
draft
-> dry_run_completed
-> applied

dry_run_completed
-> source_drift
-> rejected; require new preview
```

### 6.4 Roster

Roster tetap memakai lifecycle existing. Formal approval baru tidak ditambahkan pada MVP
karena merupakan keputusan kebijakan bisnis. Lock existing tetap menjadi finalization gate.

## 7. Validation Contract

### 7.1 Blocking Error

- actor tidak memiliki tenant/client/site scope;
- template, Shift, atau Work Mode tidak aktif/di luar tenant;
- template tidak mempunyai semua `day_index`;
- employee tidak ditemukan, inactive, ambigu, atau di luar scope;
- Assignment tidak aktif pada roster date;
- membership overlap;
- periode tidak valid atau melewati batch limit;
- phase offset di luar panjang siklus;
- source checksum berubah;
- candidate mencoba mengubah roster locked;
- canonical Employee/tanggal menghasilkan lebih dari satu candidate.

### 7.2 Existing Data Precedence

| Kondisi | Hasil default |
| --- | --- |
| Tidak ada roster | `would_create` |
| Roster existing identik | `unchanged` |
| Roster existing berbeda | `existing_preserved` |
| Roster locked | `locked_preserved` |
| Scope/membership invalid | `error` |

Generator tidak melakukan overwrite. Jika bisnis membutuhkan penggantian, admin memakai
Penyesuaian Harian dengan audit trail atau membuat flow override terpisah yang disetujui.

### 7.3 Warning

- regu tidak memiliki Danru;
- headcount regu tidak seimbang;
- employee aktif pada site belum mempunyai regu;
- periode generation melewati akhir membership/Assignment;
- site belum mempunyai konfigurasi timezone yang eksplisit;
- template hampir memasuki `effective_to`.

Warning tidak otomatis menjadi blocker kecuali tenant kemudian mempunyai policy coverage
yang mewajibkannya.

### 7.4 Shift Malam

Shift M `23:00-07:00`:

- memiliki `is_overnight = true`;
- dimiliki oleh `roster_date` saat shift dimulai;
- scheduled end berada pada hari kalender berikutnya;
- Attendance snapshot mempertahankan tanggal kerja tersebut;
- tidak boleh menghasilkan dua roster hanya karena checkout melewati tengah malam.

### 7.5 Off Day

Off Day menggunakan Shift Master eksplisit `is_off_day = true`. Tidak adanya row roster tidak
boleh dipakai sebagai arti libur karena missing roster harus tetap dapat dibedakan dari hari
libur yang direncanakan.

## 8. Permission dan Tenant Isolation

MVP mengikuti guard dan permission roster existing.

| Actor | Kemampuan |
| --- | --- |
| HR Superadmin/HR admin berizin | Kelola template/regu dan publish dalam tenant |
| Client Admin berizin | Kelola site/employee dalam client scope sendiri |
| Site-level actor | Belum dibuka sampai permission contract disepakati |
| Employee | Read-only jadwal miliknya melalui surface existing |

Semua query dan mutation wajib dimulai dari tenant actor. `tenant_id`, `client_id`, dan
`site_id` dari browser tidak dipercaya tanpa re-resolution backend.

## 9. Service Boundary dan Candidate Routes

Logic rotasi tidak ditempatkan langsung di route/template. Service/helper minimum:

```text
create_rotation_template(...)
version_rotation_template(...)
create_or_update_crew(...)
move_crew_membership_effective(...)
preview_rotation_generation(...)
apply_rotation_generation(...)
list_rotation_batch_history(...)
```

Candidate server-rendered routes:

```text
GET  /dashboard/admin/rosters/rotations
POST /dashboard/admin/rosters/rotations/templates
POST /dashboard/admin/rosters/rotations/crews
POST /dashboard/admin/rosters/rotations/memberships
POST /dashboard/admin/rosters/rotations/preview
POST /dashboard/admin/rosters/rotations/apply
```

Nama endpoint final mengikuti blueprint dan naming canonical saat implementasi. Public API
tidak termasuk MVP.

## 10. Audit Events

Minimum audit taxonomy:

```text
shift_rotation_template.created
shift_rotation_template.versioned
shift_rotation_template.activated
shift_rotation_template.archived
shift_crew.created
shift_crew.updated
shift_crew_membership.started
shift_crew_membership.ended
shift_rotation_batch.dry_run
shift_rotation_batch.applied
shift_rotation_batch.rejected_source_drift
```

Audit payload tidak menyimpan data pribadi berlebihan. Payload minimum memuat IDs, scope,
periode, result counts, checksum, actor, dan timestamp.

## 11. Exception Handling

### Employee Pindah Site/Client

1. tutup membership lama pada effective date;
2. roster historis dipertahankan;
3. existing future roster tidak otomatis ditimpa;
4. preview site lama menandai tanggal di luar Assignment;
5. buat membership baru dan generate future roster di site baru.

### Employee Bertukar Shift

Planned roster dapat disesuaikan melalui Penyesuaian Harian. Workflow request/approval
pertukaran Shift tidak termasuk MVP dan memerlukan keputusan bisnis terpisah.

### Employee Leave

Leave tidak mengubah template atau membership. Roster tetap menunjukkan planned work;
approved Leave menjadi alasan kehadiran yang sah pada Attendance calculation.

### Template Berubah

Template lama diarsipkan atau diberi akhir effective period. Versi baru digunakan untuk
generation mendatang. Roster yang sudah dipublish tidak dihitung ulang otomatis.

## 12. Automated Verification Strategy

### Unit/Service

- pola `P-P-S-S-M-M-O-O` benar untuk minimal 16 hari;
- keempat phase menghasilkan satu P, S, M, dan O per tanggal;
- siklus melintasi akhir minggu, bulan, dan tahun;
- leap day tidak mengubah indeks;
- M menghasilkan scheduled end hari berikutnya;
- O tersimpan sebagai explicit off-day roster;
- effective membership dan Assignment boundary;
- template version immutability;
- source checksum dan idempotent apply.

### Integration/Database

- tenant/client/site isolation;
- satu canonical roster per Employee/tanggal;
- dry-run zero side effect;
- apply menghasilkan record individual;
- existing dan locked roster dipertahankan;
- source/source_reference dan audit event tersimpan;
- reload menghasilkan matriks yang sama;
- rollback additive schema diuji sebelum migration diterima.

### Browser E2E

Flow minimum:

```text
login admin
-> buka Work Mode + Roster
-> buka Rotasi & Regu
-> pilih Client/Site
-> buat/pilih template 3 Shift 4 Regu
-> masukkan Employee ke empat regu
-> set anchor
-> preview
-> verifikasi network/UI result
-> publish
-> reload
-> verifikasi Kalender Roster dan database
```

Assertions minimum:

- real clicks dan form submission;
- tidak ada page error/console error;
- request sukses dan response contract benar;
- preview tidak menulis roster;
- publish menulis hasil expected;
- reload persistence;
- locked/existing row tidak berubah;
- tenant lain tidak dapat membaca/mengubah data;
- Attendance resolver membaca roster hasil publish, bukan template langsung.

## 13. Implementation Roadmap

### Phase RCR-0 — Current-State Trace and Decisions

- [x] trace UI -> route -> helper -> database roster existing;
- [x] verifikasi schema Shift Off Day dan Overnight terbaru;
- [x] audit permission/route guard roster;
- [x] audit batch R1G untuk extension point;
- [x] tetapkan migration and rollback plan;
- [x] rekam baseline tests sebelum perubahan;
- [x] pulihkan baseline R1G yang drift terhadap kontrak Work Mode eksplisit;
- [x] rerun gate sampai baseline hijau sebelum menutup RCR-0.

Exit criteria: contract final, tidak ada duplicate domain owner, migration additive disetujui.

Current gate: **MET**. Contract dan migration boundary sudah dikunci, fixture R1G telah
diselaraskan tanpa melonggarkan backend, dan targeted baseline lulus 44 test. RCR-1 siap
dimulai sebagai checkpoint berikutnya.

### Phase RCR-1 — Schema and Rotation Domain

- [x] tambah schema template, day slots, crews, memberships;
- [x] tenant/client/site constraints;
- [x] effective-date validation;
- [x] template version lifecycle;
- [x] audit events;
- [x] migration rollback rehearsal;
- [x] unit dan tenant-isolation tests.

Exit criteria: domain service green tanpa UI dan tanpa mengubah resolver Attendance.

Current gate: **MET**. Domain service, migration CLI/ledger, checksum apply, zero-use
rollback, template lifecycle, effective membership, dan tenant isolation lulus targeted
regression. Tidak ada route, generator roster, UI, perubahan `employee_rosters`, atau
perubahan resolver Attendance pada RCR-1.

### Phase RCR-2 — Deterministic Preview and Batch Apply

- [x] generator cycle/phase;
- [x] extend batch request/result contract;
- [x] dry-run zero-write;
- [x] checksum/source drift;
- [x] existing/locked preservation;
- [x] idempotent apply;
- [x] source traceability;
- [x] integration tests.

Exit criteria: template dapat menghasilkan canonical roster secara aman melalui service.

Current gate: **MET**. Pure planner, complete source snapshot checksum, persisted dry-run,
Assignment-per-date validation, atomic apply, idempotent replay, existing/locked preservation,
and tenant isolation lulus focused dan combined regression. Tidak ada route atau UI RCR-3.

### Phase RCR-3 — Admin UI Rotation & Crew

- [x] binder tab Rotasi & Regu;
- [x] Template Rotasi view;
- [x] Regu & Anggota view;
- [x] wizard Scope/Anchor/Preview/Publish;
- [x] matrix preview responsive;
- [x] error, empty, loading, success, and retry state;
- [x] accessibility dan keyboard operation;
- [x] light/dark theme;
- [x] Jinja, route, JS, dan browser regression.

Exit criteria: admin dapat menyelesaikan flow tanpa CSV dan tanpa input roster harian.

### Phase RCR-4 — Outsource End-to-End Integration

- [x] Assignment aktif memfilter employee;
- [x] Client Admin scope;
- [x] transfer Client/Site effective-date scenario;
- [x] overnight Attendance scenario;
- [x] off-day Attendance scenario;
- [x] roster lock;
- [x] Attendance-to-Payroll downstream regression;
- [x] browser E2E dengan database persistence.

Exit criteria: flow outsourcing terbukti dari Assignment sampai roster dan downstream
Attendance canonical tanpa fallback/template runtime baru.

### Phase RCR-5 — Hardening and Handover

- [x] load test bounded batch hingga 3.100 candidate;
- [x] duplicate initialization/hard refresh regression;
- [x] audit/history operator view;
- [x] operator guide;
- [x] migration/rollback handover;
- [x] documentation status update;
- [x] production/manual boundary dicatat konservatif.

Exit criteria: feature siap pilot tenant, risiko tersisa eksplisit, dan rollback tersedia.

## 14. MVP Definition of Done

MVP selesai hanya jika:

- admin dapat membuat template yang mengandung Shift ID berulang;
- admin dapat membuat empat regu dan keanggotaan efektif;
- phase dan anchor menghasilkan pola expected;
- preview tidak mempunyai side effect;
- publish memakai checksum dan idempotent apply;
- hasil berupa roster individual canonical;
- existing dan locked roster tidak ditimpa;
- tenant/client/site isolation terbukti;
- overnight dan off-day terbukti end-to-end;
- roster bertahan setelah reload;
- Attendance membaca roster hasil publish;
- regression backend dan browser lulus;
- dokumentasi, migration, dan rollback diperbarui.

## 15. Explicit Non-Goals untuk MVP

- forecasting kebutuhan tenaga;
- auto-replacement employee absen;
- approval pergantian Shift;
- optimasi jumlah personel otomatis;
- payroll formula baru;
- resolver Attendance baru;
- public scheduling API;
- mobile drag-and-drop sebagai satu-satunya kontrol;
- penghapusan compatibility identity tanpa audit consumer terpisah.

## 16. Open Decisions

| Decision | Default recommendation | Approval needed |
| --- | --- | --- |
| Nama fitur | Rotasi & Regu | Tidak, dapat dipakai sebagai working name |
| Posisi menu | Work Mode + Roster | Tidak, mengikuti IA existing |
| O sebagai explicit Shift | Ya | Tidak, menjaga fail-closed roster contract |
| Periode batch | Maksimal 31 hari | Tidak untuk MVP, mengikuti batas existing |
| Template lintas tenant | Tidak | Ya jika diminta kemudian |
| Formal roster approval | Tidak pada MVP; gunakan lock existing | Ya, keputusan bisnis |
| Overwrite roster existing | Tidak | Ya jika ingin flow override baru |
| Shift swap request | Di luar MVP | Ya, workflow bisnis baru |
| Coverage/headcount blocker | Warning pada MVP | Ya, membutuhkan policy per site |

## 17. Risk Register

| Risk | Severity | Mitigation |
| --- | --- | --- |
| Template menjadi schedule authority kedua | Critical | Materialize ke `employee_rosters`; resolver tidak membaca template |
| Phase salah menghasilkan satu bulan roster salah | High | Anchor preview delapan hari + checksum + matrix review |
| Employee pindah site tetapi roster lama berlanjut | High | Assignment/effective membership validation per tanggal |
| Bulk menimpa perubahan operator | High | Existing/locked preserved; no overwrite default |
| Shift malam masuk tanggal yang salah | High | Work-date tests dan Attendance E2E |
| Cross-tenant/client exposure | Critical | Actor-derived scope dan isolation tests |
| Template aktif diedit dan histori tidak explainable | High | Version immutable setelah publish |
| UI kembali rumit seperti spreadsheet manual | Medium | Guided wizard, presets, preview, advanced tools dipisahkan |
| Batch tenant besar lambat | Medium | Bounded 3.100 candidate, indexed query, load test |

## 18. Expected Implementation Touchpoints

Daftar ini adalah perkiraan untuk Phase RCR-0, bukan izin melakukan refactor luas:

- `app.py` — schema/service/route integration sesuai pola existing;
- `templates/dashboard/admin_rosters.html` atau partial khusus Rotation & Crew;
- `static/css/dashboard.css` — hanya class reusable yang belum tersedia;
- JavaScript dashboard terkait wizard jika server-rendered controls tidak cukup;
- targeted migration/helper untuk schema additive;
- tests Shift/Roster/Attendance canonical;
- `docs/90-ARCHIVE/superseded-audits/shift/SHIFT_MANAGEMENT_CURRENT_STATE_AUDIT.md` setelah behavior berubah;
- dokumen ini sebagai implementation execution record.

## 19. Next Implementation Checkpoint

Rekomendasi pekerjaan berikutnya setelah RCR-3C selesai:

> Mulai **RCR-4A — Outsource Scope and Scenario Contract**. Kunci dahulu keputusan akses
> Client Admin, fixture transfer Client/Site efektif, serta expected behavior Overnight,
> Off Day, dan roster lock sebelum menjalankan integrasi downstream.

Prioritas: **CORE / data integrity**.

RCR-3 wajib memakai service preview/apply RCR-2 dan tidak boleh menulis roster langsung dari
route atau JavaScript. Resolver Attendance tetap tidak membaca template/regu.

## 20. Resume Prompt

```text
Lanjutkan Shift Rotation & Crew dari
docs/90-ARCHIVE/completed-roadmaps/shift/SHIFT_ROTATION_CREW_OUTSOURCE_IMPLEMENTATION_DESIGN.md.
RCR-0 sampai RCR-5 sudah selesai secara lokal; gate terakhir 77 passed termasuk exact-bound
3.100 candidate, local browser E2E, canonical downstream, dan migration/rollback rehearsal.
Langkah berikutnya adalah pilot environment rehearsal: backup, target preflight/checksum,
additive migration, smoke tenant pilot, operator walkthrough, dan rollback evidence. Gunakan
operator guide dan migration runbook. Pertahankan Client Admin fail-closed pada client scope,
employee_rosters sebagai canonical schedule authority, dan jangan menambahkan fallback
template/regu pada Attendance resolver.
```

## 21. Phase RCR-0 Execution Record — 2026-08-07

### 21.1 Execution Status

- Phase: **RCR-0 — Current-State Trace and Decisions**
- Result: **COMPLETED after RCR-0A reconciliation**
- Application implementation: belum dimulai
- Documentation implementation: completed for current audit checkpoint
- Initial gate: baseline R1G mempunyai 6 test fixture failures setelah Work Mode Policy
  menjadi input eksplisit wajib
- Final gate: fixture diselaraskan dan targeted baseline lulus 44 test
- Sequencing decision: schema RCR-1 boleh dimulai; generator/UI RCR-2/RCR-3 tetap ditahan

### 21.2 Canonical Trace Result

| Layer | Current implementation | RCR contract |
| --- | --- | --- |
| Navigation/UI | `templates/dashboard/admin_rosters.html`; list, daily, bulk, copy, import, lock | Tambah binder surface Rotasi & Regu dalam Work Mode + Roster, bukan sidebar/module authority baru |
| GET route | `admin.rosters` | Reuse tenant/client/site filters dan template context |
| Daily write | `admin.rosters_save` -> `_roster_payload_from_form` -> `_upsert_employee_roster` | Tetap menjadi manual exception path |
| Bulk preview | `admin.rosters_bulk_generate` -> `_shift_r1g_create_dry_run` -> `_shift_r1g_preview` | Reuse batch storage pattern; gunakan request contract rotation terpisah |
| Bulk apply | `admin.rosters_bulk_apply` -> `_shift_r1g_apply_batch` -> `_upsert_employee_roster` | Extract shared with-connection writer agar rotation apply atomic |
| Validation | `_validate_employee_roster_payload_with_conn` | Reuse canonical Employee, Shift, Work Mode snapshot, tenant/client/site validation |
| Persistence | `employee_rosters` | Tetap satu-satunya runtime schedule authority |
| Runtime resolver | `_resolve_employee_work_plan_with_conn` | Tidak diubah untuk membaca template/regu; hanya membaca roster published |
| Downstream | Attendance snapshot -> calculation -> Timesheet/Overtime -> Payroll | Tidak ada authority atau formula baru |

Trace conclusion:

```text
Rotation configuration
-> deterministic preview
-> checked apply
-> employee_rosters
-> existing work-plan resolver
```

Tidak ditemukan alasan arsitektural untuk membuat resolver atau tabel schedule harian
kedua.

### 21.3 Shift Master Contract Verification

Current normalization sudah memenuhi kebutuhan dasar:

- Shift kerja wajib memiliki start/end valid;
- start sama dengan end ditolak untuk Shift kerja;
- overnight dihitung otomatis ketika `start_time > end_time`;
- Off Day menormalisasi waktu ke `00:00`, grace/minimum ke `0`, dan overnight ke `0`;
- `is_overnight` dan `is_off_day` tersedia pada schema;
- Shift inactive ditolak untuk roster baru;
- Shift tenant lain ditolak;
- kode Shift unik per tenant/global scope.

Decision:

- P, S, M, dan O menggunakan Shift Master existing;
- rotation day slot menyimpan `shift_id` dan boleh mengulang Shift yang sama;
- M tetap dimiliki work date saat Shift dimulai;
- O wajib explicit off-day roster, bukan missing roster.

### 21.4 R1G Extension-Point Audit

Komponen yang aman direuse:

- persisted dry-run batch;
- tenant-bound batch lookup;
- request/preview/result JSON;
- source checksum handshake;
- bounded request: 100 Employee, 31 hari, maksimum 3.100 candidate;
- existing roster preservation;
- idempotent replay setelah status applied;
- batch dan per-row audit pattern;
- canonical Employee/date writes.

Komponen yang tidak boleh direuse tanpa hardening:

1. Pattern ID saat ini dideduplikasi dengan `dict.fromkeys`, sehingga tidak dapat
   merepresentasikan `P-P-S-S-M-M-O-O`.
2. Pattern existing memakai satu phase untuk seluruh Employee; tidak memiliki crew phase.
3. Employee/site selector existing tidak membuktikan Assignment efektif untuk setiap
   `roster_date`. Employee master site dapat menjadi context tanpa date-bound Assignment.
4. Source checksum existing berfokus pada request dan roster state. Rotation checksum harus
   menambahkan template version, day slots, crew, membership, Assignment per tanggal, Shift,
   dan Work Mode Policy version.
5. Apply R1G memanggil writer yang membuka transaksi per row sehingga memungkinkan
   `applied_with_errors`. Rotation publish harus atomic per bounded batch.
6. Preview summary belum membedakan `locked_preserved` dari `existing_preserved`.

Decision:

- tambah `operation_type` additive pada `shift_r1g_bulk_batches`, default
  `bulk_employee_shift` untuk row existing;
- buat request/preview service rotation terpisah, tetapi share batch primitives;
- extract validation/write primitive `with_conn` agar R1G dan Rotation dapat menuju writer
  canonical yang sama;
- Rotation apply menggunakan satu immediate transaction per batch;
- kegagalan satu candidate sebelum commit menggagalkan seluruh publish;
- existing/locked tetap bukan error dan tidak ikut ditulis;
- tidak mengganti nama atau memigrasikan tabel R1G pada fase pertama.

### 21.5 Assignment Effective-Date Contract

Temuan:

- `_validate_employee_roster_payload_with_conn` memvalidasi Assignment bila
  `assignment_id` diberikan, tetapi belum memvalidasi `start_date/end_date` terhadap
  `roster_date`;
- bulk R1G sengaja menulis `assignment_id = NULL` dan memakai Employee client/site context;
- `_list_roster_employee_options` hanya mencari Assignment ACTIVE terbaru jika Employee
  belum mempunyai `site_id`, bukan satu Assignment valid per candidate date.

Rotation contract dikunci sebagai berikut:

```text
untuk setiap employee_id + roster_date
-> resolve tepat satu Assignment ACTIVE/effective
-> tenant/client/site harus sama dengan generation scope
-> zero match = blocked
-> multiple/overlap match = blocked
-> assignment_id disimpan sebagai context/reference pada roster hasil publish
```

Resolver khusus generation harus date-bound dan tidak boleh memakai Employee master site
sebagai pengganti Assignment efektif.

### 21.6 Permission and Route-Guard Audit

Current findings:

- `_require_hr_or_client_admin` saat ini memeriksa `ADMIN_ROLES` saja;
- `ADMIN_ROLES` tidak berisi `client_admin`;
- cabang scope `client_admin` pada route roster karena itu tidak terjangkau melalui guard
  current;
- view roster dipetakan ke permission `manage_assignments` dan module `rosters`;
- mutation roster dipetakan ke `manage_project` dan module `rosters`;
- endpoint `admin.rosters_bulk_apply` belum tercantum pada kedua mapping seperti endpoint
  roster lain.

Security decision untuk implementasi berurutan:

- RCR-1 sampai RCR-3 hanya dibuka untuk `ADMIN_ROLES` existing;
- semua route Rotation baru wajib didaftarkan pada permission mapping dan module mapping;
- preview dan apply memakai mutation permission yang sama;
- Client Admin enablement ditahan sebagai pekerjaan security terpisah sampai role,
  permission, client/site scope, dan tests disetujui;
- nama helper yang misleading tidak diubah dalam RCR-1 kecuali diperlukan oleh task
  permission terpisah;
- endpoint bulk apply existing dicatat sebagai permission-map debt yang harus ditutup
  sebelum UI Rotation dipublish.

Keputusan ini menghindari perluasan security model secara diam-diam.

### 21.7 Additive Migration Contract

Schema RCR-1 yang disetujui untuk dirancang:

1. `shift_rotation_templates`;
2. `shift_rotation_template_days`;
3. `shift_crews`;
4. `shift_crew_memberships`;
5. `shift_rotation_schema_migrations` sebagai apply/rollback evidence;
6. additive `shift_r1g_bulk_batches.operation_type TEXT NOT NULL DEFAULT
   'bulk_employee_shift'`.

Minimum indexes/constraints:

- unique tenant/template code/version;
- unique template/day index;
- index tenant/client/site/status/effective dates untuk crew;
- index crew/employee/effective dates untuk membership;
- application-level overlap gate plus database-supporting indexes;
- foreign keys memakai `RESTRICT` untuk template/day/crew ownership yang sudah digunakan;
- tidak ada migration/backfill `employee_rosters`;
- tidak ada perubahan resolver Attendance.

Migration workflow:

```text
schema snapshot + preflight
-> dry-run/rehearsal on isolated database
-> checksum
-> apply additive schema
-> PRAGMA foreign_key_check
-> bootstrap replay/idempotency check
```

Rollback levels:

1. **Operational rollback:** sembunyikan/nonaktifkan Rotation routes dan UI; hentikan
   generation baru; pertahankan seluruh roster yang sudah dipublish.
2. **Schema rollback before use:** drop tabel baru dalam reverse dependency order hanya
   jika zero-use gate dan expected checksum cocok.
3. **Schema rollback after use:** jangan drop data. Arsipkan/nonaktifkan template dan
   tinggalkan additive tables sampai ada export/retention decision tersendiri.
4. Kolom `operation_type` tidak perlu dihapus saat rollback karena additive dan mempunyai
   backward-compatible default.
5. Rollback tidak pernah menghapus atau menulis ulang `employee_rosters`.

### 21.8 Baseline Verification

Commands:

```text
python -m py_compile app.py
python -m pytest -q \
  tests/test_shift_master_hardening_shift1.py \
  tests/test_shift_employee_canonical_r1b.py \
  tests/test_shift_bulk_employee_management_r1g.py \
  tests/test_shift_resolver_cutover_r1d.py \
  tests/test_shift_schema_contract_cleanup_r1h.py \
  tests/test_shift_attendance_snapshot_shift4.py
```

Results:

| Gate | Result |
| --- | --- |
| Python compile | PASS |
| Combined targeted baseline | **38 passed, 6 failed** in 87.72s |
| Failure concentration | `tests/test_shift_bulk_employee_management_r1g.py` |
| Application code modified | No |

Root cause of six failures:

- R1G fixture `_form()` tidak mengirim `work_mode_policy_id`;
- beberapa direct roster payload tidak mengirim explicit Work Mode Policy/version context;
- CSV fixture mengirim `work_mode_policy_id` kosong;
- HTTP fixture tidak mengirim Work Mode;
- current production form sudah mewajibkan Work Mode, dan current backend benar-benar
  fail-closed bila Work Mode tidak ada.

Classification: **test contract drift**, bukan bukti bahwa Work Mode validation harus
dilonggarkan. Jangan menambahkan fallback Work Mode hanya untuk membuat test lama hijau.

### 21.9 Initial RCR-0 Gate Decision

Pada initial run, RCR-0 belum boleh ditutup karena baseline belum hijau. Tidak ada schema,
route, service, UI, atau runtime application change yang dikerjakan pada checkpoint tersebut.
Keputusan ini kemudian diselesaikan oleh RCR-0A pada Section 21.11.

Blocking sequence:

```text
RCR-0A reconcile R1G fixtures with explicit Work Mode
-> rerun 44-test targeted baseline
-> if green: close RCR-0
-> only then start RCR-1 schema/domain
```

### 21.10 Next Recommended Step

> Kerjakan **RCR-0A — Baseline Contract Reconciliation** secara scoped pada
> `tests/test_shift_bulk_employee_management_r1g.py`: gunakan Work Mode Policy fixture
> canonical yang sudah tersedia, pertahankan backend fail-closed, lalu rerun seluruh
> 44-test targeted baseline.

Priority: **BLOCKER / regression integrity**.

RCR-0A aman dikerjakan sebagai perbaikan test fixture dan tidak memerlukan perubahan
kebijakan bisnis. Jangan memulai migration RCR-1 sebelum gate tersebut hijau dan hasilnya
direkam di bagian ini.

### 21.11 RCR-0A Baseline Contract Reconciliation — Completed 2026-08-07

Scope perubahan dibatasi pada:

```text
tests/test_shift_bulk_employee_management_r1g.py
```

Perubahan fixture:

- menambahkan constant `WORK_MODE_POLICY_ID = 1` dari canonical global policy fixture;
- menambahkan `WORK_MODE_KEY = ONSITE` untuk direct roster payload;
- `_form()` selalu mengirim `work_mode_policy_id`;
- direct `_upsert_employee_roster` payload mengirim policy dan key eksplisit;
- CSV fixture mengirim policy ID valid, bukan kolom kosong;
- HTTP dry-run fixture mengirim policy ID eksplisit;
- tidak menambah backend fallback dan tidak mengubah validation production.

Verification:

```text
python -m pytest -q tests/test_shift_bulk_employee_management_r1g.py
-> 8 passed in 13.68s

python -m pytest -q \
  tests/test_shift_master_hardening_shift1.py \
  tests/test_shift_employee_canonical_r1b.py \
  tests/test_shift_bulk_employee_management_r1g.py \
  tests/test_shift_resolver_cutover_r1d.py \
  tests/test_shift_schema_contract_cleanup_r1h.py \
  tests/test_shift_attendance_snapshot_shift4.py
-> 44 passed in 80.93s
```

Final RCR-0 exit criteria:

- [x] UI-route-helper-database trace complete;
- [x] Off Day/Overnight contract verified;
- [x] permission and route-map debt recorded;
- [x] R1G safe/unsafe extension points recorded;
- [x] date-effective Assignment contract locked;
- [x] additive migration and rollback plan approved;
- [x] no duplicate schedule authority introduced;
- [x] targeted baseline green.

RCR-0 final status: **COMPLETED**.

### 21.12 Next Recommended Step

> Mulai **RCR-1 — Schema and Rotation Domain**, tetapi batasi checkpoint pertama pada
> additive migration foundation dan domain validation. Implementasikan schema template,
> ordered day slots yang menerima duplicate Shift ID, crew, effective membership, migration
> ledger, preflight/checksum, dan rollback rehearsal. Jangan membuat generator roster atau
> UI sebelum seluruh gate RCR-1 hijau.

Priority: **CORE / data integrity**.

RCR-1 membutuhkan perubahan schema dan test. Pekerjaan aman dilanjutkan berdasarkan kontrak
RCR-0, tetapi harus dikerjakan sebagai phase tersendiri dan hasilnya direkam sebelum menuju
RCR-2.

## 22. Phase RCR-1 Execution Record — 2026-08-07

### 22.1 Status

- Phase: **RCR-1 — Schema and Rotation Domain**
- Result: **COMPLETED**
- Generator roster: **NOT STARTED**
- Admin UI/routes: **NOT STARTED**
- Runtime migration on active database: **NOT APPLIED automatically**
- Canonical roster/resolver changes: **NONE**

RCR-1 menyediakan domain foundation dan jalur migration eksplisit. Schema hanya diterapkan
ketika operator menjalankan apply dengan checksum preflight; bootstrap aplikasi tidak
diam-diam mengaktifkan fitur.

### 22.2 Additive Schema Delivered

| Table/column | Purpose |
| --- | --- |
| `shift_rotation_templates` | Versioned tenant/client/site template definition |
| `shift_rotation_template_days` | Ordered day slots; duplicate `shift_id` diperbolehkan |
| `shift_crews` | Regu, template binding, phase offset, dan effective period |
| `shift_crew_memberships` | Effective Employee/Assignment membership dan leader/member role |
| `shift_rotation_schema_migrations` | Migration key, checksum, before/after snapshot, apply/rollback status |
| `shift_r1g_bulk_batches.operation_type` | Additive discriminator dengan default `bulk_employee_shift` |

Tidak ada column/table baru pada `employee_rosters`, Attendance, Timesheet, Overtime, atau
Payroll.

Indexes dan constraints yang diterapkan:

- unique tenant/template code/version;
- unique template/day index, bukan unique Shift ID;
- tenant/client/site/status/effective indexes untuk crew;
- tenant/employee/status/effective dan crew/effective indexes untuk membership;
- foreign keys `RESTRICT` pada domain ownership dan `SET NULL` hanya untuk actor identity;
- status/check constraints untuk template, crew, membership, role, cycle length, dan phase.

### 22.3 Migration and Rollback Contract Delivered

Migration key:

```text
shift-rotation-crew-rcr1-v1
```

CLI:

```text
flask shift-rotation-schema-migrate --json-output
flask shift-rotation-schema-migrate --apply --expected-checksum <checksum>
flask shift-rotation-schema-migrate --rollback
```

Behavior:

- default command adalah rehearsal/preflight tanpa side effect;
- apply wajib menggunakan checksum dari schema snapshot yang sama;
- partial schema ditolak;
- apply memakai `BEGIN IMMEDIATE` dan `PRAGMA foreign_key_check`;
- apply replay bersifat idempotent;
- rollback schema hanya diizinkan bila seluruh empat domain tables zero-use;
- rollback setelah domain data ada ditolak dan diarahkan ke operational rollback;
- `operation_type` dipertahankan saat rollback karena additive/backward-compatible;
- rollback tidak pernah menghapus atau mengubah `employee_rosters`.

### 22.4 Template Domain Delivered

Service foundation:

```text
_create_shift_rotation_template
_set_shift_rotation_template_days
_activate_shift_rotation_template
_version_shift_rotation_template
_archive_shift_rotation_template
```

Contract:

- actor tenant harus sama dengan requested tenant;
- optional Client/Site harus berada pada tenant dan hierarchy yang sama;
- Work Mode Policy harus global atau berada pada tenant serta active;
- day slot count harus tepat sama dengan cycle length;
- Shift day slot harus active dan global/same-tenant;
- duplicate Shift ID valid, sehingga `P-P-S-S-M-M-O-O` dapat dimodelkan;
- aktivasi memerlukan day index lengkap `0..cycle_length-1`;
- template active/archived immutable;
- version baru menyalin ordered slots ke draft version berikutnya;
- archive ditolak bila template masih mempunyai crew aktif;
- create/activate/version/archive menghasilkan audit events.

### 22.5 Crew and Effective Membership Delivered

Service foundation:

```text
_create_shift_crew
_add_shift_crew_membership
_end_shift_crew_membership
```

Contract:

- crew wajib memiliki Tenant, Client, dan Site eksplisit;
- template crew harus active dan compatible dengan Client/Site scope;
- phase offset harus berada pada `0..cycle_length-1`;
- crew period harus berada dalam template period;
- Employee harus active dan berada pada tenant yang sama;
- Assignment wajib ditemukan, ACTIVE, cocok dengan Employee/Client/Site/Tenant;
- membership period wajib berada dalam Assignment dan crew effective period;
- overlap Employee pada site sama ditolak, termasuk terhadap membership historis ended;
- membership dapat diakhiri secara effective dan audited;
- membership baru setelah akhir membership lama dapat dibuat tanpa menghapus histori;
- rollback schema ditolak setelah template/crew/membership data digunakan.

### 22.6 Tenant Isolation Evidence

Tests membuktikan fail-closed untuk:

- actor tenant B mencoba membuat template tenant A;
- template tenant A menggunakan Client tenant B;
- day slot tenant A menggunakan Shift tenant B;
- Employee/Assignment mismatch;
- membership overlap pada Site yang sama.

Tenant identity berasal dari actor/service validation, bukan input browser bebas. Route dan UI
belum tersedia pada phase ini.

### 22.7 Files Changed

```text
app.py
tests/test_shift_rotation_crew_rcr1.py
docs/90-ARCHIVE/completed-roadmaps/shift/SHIFT_ROTATION_CREW_OUTSOURCE_IMPLEMENTATION_DESIGN.md
```

Perubahan RCR-0A pada `tests/test_shift_bulk_employee_management_r1g.py` tetap menjadi bagian
working tree checkpoint sebelumnya dan tidak diubah lagi oleh implementasi RCR-1.

### 22.8 Verification

```text
python -m py_compile app.py tests/test_shift_rotation_crew_rcr1.py
-> PASS

python -m pytest -q tests/test_shift_rotation_crew_rcr1.py
-> 5 passed in 9.92s

python -m pytest -q \
  tests/test_shift_rotation_crew_rcr1.py \
  tests/test_shift_master_hardening_shift1.py \
  tests/test_shift_employee_canonical_r1b.py \
  tests/test_shift_bulk_employee_management_r1g.py \
  tests/test_shift_resolver_cutover_r1d.py \
  tests/test_shift_schema_contract_cleanup_r1h.py \
  tests/test_shift_attendance_snapshot_shift4.py
-> 49 passed in 79.40s
```

`git diff --check`: PASS.

### 22.9 RCR-1 Gate Decision

Exit criteria terpenuhi:

- [x] schema hanya additive;
- [x] migration ledger dan checksum tersedia;
- [x] rehearsal zero side effect;
- [x] apply and rollback foreign-key checks;
- [x] zero-use destructive rollback guard;
- [x] template ordered slot/version lifecycle;
- [x] crew phase dan scope validation;
- [x] effective Assignment-bound membership;
- [x] membership end/history/overlap contract;
- [x] audit events;
- [x] tenant isolation;
- [x] no UI, generator, or Attendance resolver change;
- [x] targeted and combined regression green.

RCR-1 final status: **COMPLETED**.

### 22.10 Remaining Boundaries

- schema belum diaplikasikan otomatis pada database aktif; gunakan CLI dengan preflight
  checksum pada environment yang dituju;
- application-level domain service adalah satu-satunya supported write path; direct SQL dapat
  melewati overlap validation dan tidak dianggap supported integration;
- route permission debt `admin.rosters_bulk_apply` dari RCR-0 belum diubah karena tidak ada
  route/UI work pada RCR-1;
- belum ada preview, generation checksum, roster write, batch atomic apply, atau UI;
- belum ada production/staging migration evidence.

### 22.11 Next Recommended Step

> Mulai **RCR-2 — Deterministic Preview and Batch Apply**. Implementasikan pure rotation
> planner berdasarkan template version + crew phase + date-effective membership + Assignment
> per tanggal; persist dry-run pada batch R1G dengan `operation_type=rotation_generate`;
> perluas checksum untuk seluruh source state; lalu implement atomic/idempotent apply yang
> hanya membuat roster yang belum ada. Jangan membuat route atau UI RCR-3.

Priority: **CORE / canonical write integrity**.

RCR-2 aman dimulai karena RCR-1 hijau, tetapi harus ditutup sebagai phase service/backend
tersendiri sebelum Admin UI dibuka.

## 23. Phase RCR-2 Execution Record — 2026-08-07

### 23.1 Status

- Phase: **RCR-2 — Deterministic Preview and Batch Apply**
- Result: **COMPLETED**
- Admin routes/UI: **NOT STARTED**
- Runtime Attendance resolver change: **NONE**
- New schedule authority: **NONE**

RCR-2 menambahkan service/backend planner dan batch apply. Semua roster hasil Rotation tetap
dimaterialisasi ke `employee_rosters`; template dan crew tidak dibaca oleh Attendance.

### 23.2 Pure Planner Contract

Planner:

```text
_shift_rotation_plan(request_payload, source_state)
```

Properties:

- tidak membuka database;
- tidak membaca session/request;
- tidak menghasilkan timestamp atau random value;
- input sama menghasilkan output rows/summary yang sama;
- cycle index dihitung dari template `effective_from` sebagai anchor;
- formula memakai `(days_since_anchor + phase_offset) mod cycle_length`;
- day slots mempertahankan duplicate Shift ID;
- satu candidate hanya boleh mempunyai satu membership dan satu Assignment efektif;
- output diurutkan berdasarkan Employee dan roster date.

Four-crew phase test membuktikan satu tanggal menghasilkan phase Shift yang berbeda dan
deterministik untuk offset `5, 3, 1, 7`.

### 23.3 Source Snapshot and Checksum

Collector:

```text
_shift_rotation_collect_source_with_conn
_shift_rotation_source_checksum
_shift_rotation_preview_with_conn
```

Checksum mencakup normalized request dan source state terurut:

- template ID/version/status/effective range/updated state;
- ordered day slots;
- Shift tenant/active/time/off-day/overnight state;
- Crew scope, phase, status, dan effective range;
- membership Employee/Assignment/role/status/effective range;
- Employee identity mapping dan active state;
- seluruh Assignment candidates yang overlap dengan periode;
- Work Mode Policy active version dan snapshot;
- existing roster state termasuk lock/source/update state.

Apply mengumpulkan ulang source snapshot di dalam write transaction. Perubahan Assignment,
template, crew, membership, Shift, Work Mode, identity, atau existing roster mengubah checksum
dan memaksa preview baru.

### 23.4 Assignment-per-Date Validation

Untuk setiap `employee_id + roster_date`, planner:

1. memilih membership efektif pada tanggal tersebut;
2. resolve Employee identity secara canonical;
3. mencari Assignment `ACTIVE` yang mencakup tanggal;
4. memastikan tepat satu Assignment cocok dengan Tenant/Client/Site;
5. memastikan Assignment tersebut sama dengan `membership.assignment_id`;
6. menghasilkan error bila zero match, overlap/ambigu, atau mismatch.

Assignment master/site fallback tidak digunakan sebagai pengganti Assignment efektif.

### 23.5 Persisted Dry-run

Dry-run service:

```text
_shift_rotation_create_dry_run
_shift_rotation_get_batch
```

Batch contract:

- table existing `shift_r1g_bulk_batches` direuse;
- `operation_type = rotation_generate`;
- batch key prefix `rcr2-`;
- request, preview, full source state, summary, dan checksum disimpan;
- tenant actor membatasi batch lookup;
- status `blocked` bila planner mempunyai error;
- dry-run menyimpan batch/audit evidence tetapi menulis **zero** `employee_rosters`;
- request dibatasi 31 hari dan maksimum 3.100 Employee/tanggal.

### 23.6 Existing and Locked Precedence

| Current roster state | Preview action | Apply behavior |
| --- | --- | --- |
| Tidak ada | `would_create` | Dibuat |
| Identik | `unchanged` | Tidak ditulis |
| Berbeda dan unlocked | `existing_preserved` | Tidak ditulis |
| Berbeda dan locked | `locked_preserved` | Tidak ditulis |

Rotation apply tidak mempunyai overwrite path.

### 23.7 Atomic and Idempotent Apply

Apply service:

```text
_insert_shift_rotation_roster_with_conn
_shift_rotation_apply_batch
```

Transaction contract:

```text
BEGIN IMMEDIATE
-> lock/read batch
-> rebuild source snapshot
-> compare checksum
-> validate preview not blocked
-> validate and insert every would_create row
-> mark batch applied + result_json
-> COMMIT
```

Jika satu insert gagal, seluruh roster insert dan batch status di-rollback. Test menyuntikkan
failure pada insert kedua dan membuktikan jumlah roster tetap zero serta batch tetap
`dry_run_completed`.

Replay batch applied mengembalikan result tersimpan dengan `idempotent_replay = true` dan
tidak membuat row baru.

Roster yang dibuat menyimpan:

```text
source = rotation_template
source_reference = <rcr2 batch key>
assignment_id = Assignment efektif
work_mode_policy version/snapshot = canonical validation result
```

### 23.8 Audit and Tenant Isolation

Audit events:

- `shift_rotation_batch / DRY_RUN`;
- `shift_rotation_batch / APPLY`;
- `employee_roster / CREATE` untuk roster hasil committed batch.

Tenant B tidak dapat lookup atau apply batch Tenant A. Service tetap internal; role/module
route guard baru dikerjakan pada RCR-3.

### 23.9 Files Changed

```text
app.py
tests/test_shift_rotation_preview_rcr2.py
docs/90-ARCHIVE/completed-roadmaps/shift/SHIFT_ROTATION_CREW_OUTSOURCE_IMPLEMENTATION_DESIGN.md
```

Tidak ada template, CSS, JavaScript, sidebar, route, atau Attendance resolver yang diubah.

### 23.10 Verification

```text
python -m py_compile app.py tests/test_shift_rotation_preview_rcr2.py
-> PASS

python -m pytest -q tests/test_shift_rotation_preview_rcr2.py
-> 7 passed in 12.05s

python -m pytest -q \
  tests/test_shift_rotation_preview_rcr2.py \
  tests/test_shift_rotation_crew_rcr1.py \
  tests/test_shift_master_hardening_shift1.py \
  tests/test_shift_employee_canonical_r1b.py \
  tests/test_shift_bulk_employee_management_r1g.py \
  tests/test_shift_resolver_cutover_r1d.py \
  tests/test_shift_schema_contract_cleanup_r1h.py \
  tests/test_shift_attendance_snapshot_shift4.py
-> 56 passed in 85.54s
```

`git diff --check`: PASS.

### 23.11 RCR-2 Gate Decision

- [x] pure deterministic cycle/phase planner;
- [x] ordered full source snapshot;
- [x] checksum detects source drift;
- [x] date-effective Assignment resolution;
- [x] dry-run zero roster write;
- [x] persisted tenant-bound batch;
- [x] existing and locked preservation;
- [x] atomic all-or-nothing roster insert;
- [x] idempotent replay;
- [x] source/audit traceability;
- [x] focused and combined regression green;
- [x] no UI/route or Attendance resolver change.

RCR-2 final status: **COMPLETED**.

### 23.12 Remaining Boundaries

- belum ada admin route, form, binder tab, matrix preview, atau browser E2E;
- backend service memvalidasi tenant, sedangkan role/permission/module enforcement wajib
  ditambahkan pada route RCR-3;
- permission-map debt `admin.rosters_bulk_apply` masih terbuka dan harus ditutup sebelum UI;
- schema migration masih explicit melalui CLI; belum ada staging/production apply evidence;
- belum ada load test 3.100 candidate atau operational batch monitoring;
- audit write dilakukan setelah roster transaction commit sehingga kegagalan audit storage
  tidak membatalkan roster yang sudah committed; batch result tetap menjadi durable evidence.

### 23.13 Next Recommended Step

> Mulai **RCR-3 — Admin UI Rotation & Crew** dari subphase **RCR-3A Permission and Route
> Contract**. Daftarkan seluruh view/mutation endpoints pada permission dan module maps,
> tutup debt `admin.rosters_bulk_apply`, buat server-rendered routes yang hanya memanggil
> service RCR-1/RCR-2, lalu jalankan route/security tests. Binder tab dan wizard visual baru
> dibuat setelah RCR-3A hijau.

Priority: **SECURITY / canonical service boundary**.

RCR-3A aman dimulai sebagai route/security checkpoint. Jangan membuat UI penuh sebelum
permission, CSRF, tenant/client/site scope, dan persisted preview route terbukti.

## 24. Phase RCR-3A Execution Record — 2026-08-07

### 24.1 Status

- Phase: **RCR-3A — Permission and Route Contract**
- Result: **COMPLETED**
- Permission/module gate: **GREEN**
- Security/CSRF/tenant-scope gate: **GREEN**
- New visual UI: **NONE**
- Canonical roster authority: tetap `employee_rosters`

RCR-3A menambahkan kontrak HTTP server-rendered untuk service RCR-1/RCR-2. Route hanya
melakukan session actor resolution, form adaptation, service call, flash, dan redirect.
Tidak ada query SQL, roster insert, atau business decision di route.

### 24.2 Permission and Module Map

Debt `admin.rosters_bulk_apply` sudah ditutup:

```text
permission = manage_project
module/menu = rosters
```

Seluruh endpoint mutasi Rotation & Crew berikut didaftarkan dengan kontrak yang sama:

```text
admin.roster_rotation_template_create
admin.roster_rotation_template_days
admin.roster_rotation_template_activate
admin.roster_rotation_template_version
admin.roster_rotation_template_archive
admin.roster_rotation_crew_create
admin.roster_rotation_membership_create
admin.roster_rotation_membership_end
admin.roster_rotation_preview
admin.roster_rotation_apply
```

Semua endpoint hanya menerima `POST`. RCR-0 decision tetap berlaku: akses dibatasi oleh
`ADMIN_ROLES` existing; akses `client_admin` tidak dibuka diam-diam pada phase ini.

### 24.3 Server-rendered Route Contract

Route baru tersedia di namespace existing `/dashboard/admin/rosters/rotations` untuk:

- membuat draft Template dan ordered day slots;
- activate, version, dan archive Template melalui service RCR-1;
- membuat Crew dan effective Membership, serta mengakhiri Membership;
- membuat persisted dry-run melalui planner RCR-2;
- menerapkan batch memakai batch key dan source checksum RCR-2.

Form adapter tidak menerima `tenant_id` sebagai authority. Tenant selalu dihitung dari
authenticated actor. Ordered `shift_ids` tidak di-deduplicate sehingga pola seperti
`P,P,S,S,M,M,O,O` tetap utuh. Preview redirect membawa `batch_key` ke halaman Roster
existing; Apply tetap membutuhkan checksum dari persisted dry-run.

### 24.4 Security and Isolation Evidence

Automated route tests membuktikan:

- request mutasi tanpa CSRF menghasilkan HTTP 403 sebelum service dipanggil;
- role Employee diarahkan keluar dari admin route dan service tidak dipanggil;
- semua endpoint baru terdaftar sebagai POST-only dengan `manage_project` dan `rosters`;
- source route tidak memiliki `_db_connect`, `.execute`, atau SQL statement;
- `tenant_id` palsu dari form diabaikan dan Template memakai tenant session actor;
- actor Tenant B tidak dapat mengarsipkan Template Tenant A;
- ordered duplicate Shift IDs tersimpan tanpa perubahan urutan;
- route Preview dan Apply benar-benar memakai persisted batch/checksum RCR-2 dan menghasilkan
  roster canonical.

Client/Site/Assignment scope tetap divalidasi oleh service RCR-1/RCR-2. Route tidak
menggandakan aturan scope sehingga tidak ada dua domain owner.

### 24.5 Files Changed for RCR-3A

```text
app.py
tests/test_shift_rotation_routes_rcr3a.py
docs/90-ARCHIVE/completed-roadmaps/shift/SHIFT_ROTATION_CREW_OUTSOURCE_IMPLEMENTATION_DESIGN.md
```

Tidak ada template HTML, CSS, JavaScript, sidebar, Attendance resolver, atau schema baru pada
RCR-3A.

### 24.6 Verification

```text
python -m pytest tests/test_shift_rotation_routes_rcr3a.py -q
-> 7 passed in 22.79s

python -m pytest -q \
  tests/test_shift_rotation_routes_rcr3a.py \
  tests/test_shift_rotation_preview_rcr2.py \
  tests/test_shift_rotation_crew_rcr1.py \
  tests/test_shift_master_hardening_shift1.py \
  tests/test_shift_employee_canonical_r1b.py \
  tests/test_shift_bulk_employee_management_r1g.py \
  tests/test_shift_resolver_cutover_r1d.py \
  tests/test_shift_schema_contract_cleanup_r1h.py \
  tests/test_shift_attendance_snapshot_shift4.py
-> 63 passed in 103.95s
```

### 24.7 RCR-3A Gate Decision

- [x] permission-map debt `rosters_bulk_apply` ditutup;
- [x] semua endpoint baru terdaftar pada permission dan module maps;
- [x] seluruh endpoint mutasi POST-only;
- [x] global CSRF terbukti memblokir sebelum service;
- [x] non-admin tidak mencapai service;
- [x] tenant form tidak dipercaya;
- [x] cross-tenant mutation diblokir service;
- [x] route tidak mengandung SQL atau roster writer;
- [x] preview/apply memakai service dan checksum RCR-2;
- [x] focused dan combined regression hijau;
- [x] tidak ada UI visual sebelum gate hijau.

RCR-3A final status: **COMPLETED**.

### 24.8 Remaining Boundaries

- belum ada binder tab, form/wizard, matrix preview khusus Rotation, loading/empty/error state,
  responsive layout, accessibility verification, atau browser E2E;
- endpoint sudah executable tetapi belum diekspos melalui control visual baru;
- akses `client_admin` tetap bukan bagian RCR-3A dan memerlukan keputusan security terpisah;
- migration apply pada staging/production dan observability operasional tetap belum dibuktikan.

### 24.9 Next Recommended Step

> Mulai **RCR-3B — Server-rendered Binder and Rotation Wizard**. Tambahkan struktur UI
> `Template Rotasi`, `Crew & Membership`, dan `Generate Roster`; gunakan endpoint RCR-3A,
> tampilkan persisted preview sebelum tombol Apply, dan buktikan browser flow termasuk CSRF,
> error state, reload, persistence, serta tidak ada duplicate submit.

Priority: **CORE / UX operasional**, karena permission, tenant isolation, dan service boundary
sudah hijau. RCR-3B aman langsung dikerjakan tanpa keputusan bisnis baru selama role scope
tetap `ADMIN_ROLES` dan overwrite roster tetap dilarang.

## 25. Phase RCR-3B Execution Record — 2026-08-07

### 25.1 Status

- Phase: **RCR-3B — Server-rendered Binder and Rotation Wizard**
- Result: **COMPLETED**
- Focused browser/UI gate: **GREEN**
- Combined RCR-0A through RCR-3B gate: **GREEN**
- Access scope: tetap `ADMIN_ROLES`
- Overwrite roster: **NOT AVAILABLE**
- Canonical schedule authority: tetap `employee_rosters`

RCR-3B mengekspos service RCR-1/RCR-2 melalui UI server-rendered pada halaman Roster
existing. Tidak dibuat sidebar, page shell, API, domain owner, atau roster writer baru.

### 25.2 Information Architecture

Child tab baru `Rotasi & Regu` ditempatkan di binder existing:

```text
HR Management
-> Work Mode + Roster
-> Rotasi & Regu
   -> Template Rotasi
   -> Crew & Membership
   -> Generate Roster
   -> Batch History
```

Semua tab memakai anchor server-rendered, active state `aria-current="page"`, dan horizontal
scroll pada viewport kecil. Template baru extend halaman `dashboard/base.html` melalui
`admin_rosters.html`; tidak ada global layout atau theme system baru.

### 25.3 Tenant-scoped Read Model

Read model `_shift_rotation_ui_context` menyajikan:

- Template beserta ordered day slots dan status version;
- Crew, phase offset, scope Client/Site, dan jumlah anggota aktif;
- Membership efektif beserta Employee dan Assignment;
- Assignment aktif tenant sebagai candidate Membership;
- 50 batch Rotation terbaru dan persisted preview yang dipilih.

Read model hanya aktif ketika `roster_tab=rotation`. Tenant berasal dari authenticated actor.
Client dan Site option juga memakai tenant-scoped list; UI tidak membaca tenant ID dari form.
Jika migration ledger RCR-1 belum diterapkan, halaman menampilkan explicit schema-not-ready
state dan tidak membuat schema secara implisit.

### 25.4 Template Rotation UI

Admin dapat:

- membuat Template draft dengan scope opsional Client/Site dan Work Mode default;
- menyusun satu select per day slot sehingga duplicate Shift ID tetap dapat dipilih;
- melihat jumlah slot, periode efektif, scope, status, dan pola Shift;
- mengaktifkan draft hanya setelah seluruh slot lengkap;
- membuat version draft baru dari Template aktif;
- mengarsipkan Template melalui service RCR-1.

UI tidak mengizinkan edit day slot setelah Template aktif. Backend immutable contract tetap
menjadi enforcement authority.

### 25.5 Crew and Membership UI

Admin dapat:

- membuat Crew dari Template aktif dengan Client, Site, phase offset, dan periode efektif;
- memilih Assignment aktif tenant untuk Membership;
- menetapkan role `Danru/Leader` atau `Anggota`;
- melihat daftar Crew dan jumlah anggota aktif;
- melihat histori Membership dan mengakhirinya dengan effective date.

Nilai form `assignment_ref` hanya adapter server-rendered untuk membawa pasangan
`assignment_id:employee_id`. Service RCR-1 tetap memvalidasi kecocokan Employee,
Assignment, Tenant, Client, Site, status aktif, overlap, dan effective range.

### 25.6 Generate, Persisted Preview, and Apply

Generate form meminta Template aktif, satu atau lebih Crew, periode maksimal 31 hari, Work
Mode, dan catatan. Submit selalu menuju endpoint Preview RCR-3A.

Apply control hanya dirender bila:

```text
batch exists
AND operation_type = rotation_generate
AND tenant matches actor
AND status = dry_run_completed
```

Persisted preview menampilkan candidate, would-create, existing/locked preserved, error,
checksum, serta matrix Employee/Crew/tanggal/Shift/action. Status `blocked` tidak memiliki
tombol Apply. Status `applied` menampilkan success state dan reload tidak menampilkan tombol
Apply lagi.

JavaScript hanya menangani confirmation dan duplicate form submission guard. JavaScript
tidak menghitung rotasi, memvalidasi tenant, atau menulis roster.

### 25.7 UI and Responsive Contract

Komponen existing yang direuse:

- `.hr-settings-shell`, `.hr-binder`, `.tabs`, dan `.tab-btn`;
- `.card`, `.form-row`, `.label`, `.input`, dan `.btn`;
- `.table-wrap`, `.table`, `.badge`, `.alert`, dan `.muted`;
- CSS variables serta dark/light theme inheritance existing.

Class `rotation-*` baru hanya mengatur grid wizard, day slots, summary, crew selector, pattern,
dan responsive stacking. Tidak ada inline style baru pada partial RCR-3B. Desktop memakai
dua kolom ketika ruang cukup; tablet/mobile menjadi satu kolom; tabel tetap berada dalam
`.table-wrap`; binder tabs dapat horizontal scroll tanpa membuat body overflow.

### 25.8 Browser E2E Evidence

Browser memakai installed Chrome/Edge fallback dan melakukan real click sequence:

```text
login HR terpisah dari akun Employee
-> buka Rotasi & Regu
-> buat Template 4 hari
-> isi duplicate day slots P,P,S,S
-> activate Template
-> buat Crew
-> tambah Alice sebagai Danru melalui Assignment aktif
-> buka Generate Roster
-> persisted dry-run dua hari
-> assert employee_rosters = 0
-> Apply preview
-> assert dua roster source=rotation_template
-> reload
-> assert result persisten dan tombol Apply hilang
-> ubah viewport mobile 390x844
-> assert binder visible dan body tidak overflow
```

Browser juga merekam page error, console error, dan HTTP 5xx; hasil akhir kosong. CSRF ikut
teruji karena seluruh POST dilakukan dari form halaman sebenarnya.

### 25.9 Files Changed for RCR-3B

```text
app.py
templates/dashboard/admin_rosters.html
templates/dashboard/_roster_rotation.html
static/css/dashboard.css
static/js/roster_rotation.js
tests/test_shift_rotation_ui_rcr3b.py
docs/90-ARCHIVE/completed-roadmaps/shift/SHIFT_ROTATION_CREW_OUTSOURCE_IMPLEMENTATION_DESIGN.md
```

### 25.10 Verification

```text
python -m pytest tests/test_shift_rotation_ui_rcr3b.py -q
-> 3 passed in 38.72s

python -m pytest -q \
  tests/test_shift_rotation_ui_rcr3b.py \
  tests/test_shift_rotation_routes_rcr3a.py \
  tests/test_shift_rotation_preview_rcr2.py \
  tests/test_shift_rotation_crew_rcr1.py \
  tests/test_shift_master_hardening_shift1.py \
  tests/test_shift_employee_canonical_r1b.py \
  tests/test_shift_bulk_employee_management_r1g.py \
  tests/test_shift_resolver_cutover_r1d.py \
  tests/test_shift_schema_contract_cleanup_r1h.py \
  tests/test_shift_attendance_snapshot_shift4.py
-> 66 passed in 146.66s
```

### 25.11 RCR-3B Gate Decision

- [x] binder Template/Crew/Generate/History tersedia;
- [x] seluruh mutation form memakai endpoint RCR-3A;
- [x] read model tenant-scoped;
- [x] duplicate ordered Shift IDs dapat diinput;
- [x] effective Assignment dipakai untuk Membership;
- [x] persisted preview wajib sebelum Apply;
- [x] blocked/applied batch tidak menampilkan Apply;
- [x] dry-run terbukti zero roster write;
- [x] Apply dan reload persistence terbukti;
- [x] duplicate submit guard tersedia;
- [x] desktop/mobile responsive gate hijau;
- [x] page/console/HTTP 5xx browser gate hijau;
- [x] combined canonical Shift/Roster/Attendance regression hijau.

RCR-3B final status: **COMPLETED**.

### 25.12 Remaining Boundaries

- keyboard-only flow belum dijalankan end-to-end;
- light dan dark theme belum dibandingkan melalui browser assertion/screenshot;
- blocked preview dan retry recovery sudah dirender tetapi belum diuji browser end-to-end;
- duplicate-submit guard tersedia tetapi double-click/slow-response regression belum eksplisit;
- Client Admin tetap tidak dibuka karena merupakan keputusan security RCR-4 terpisah;
- overnight, Off Day, transfer Client/Site, roster lock, dan downstream Attendance-to-Payroll
  adalah scope RCR-4 dan belum boleh diklaim selesai;
- migration staging/production dan physical operational usage belum dibuktikan.

### 25.13 Next Recommended Step

> Mulai **RCR-3C — UI State, Theme, and Accessibility Hardening**. Uji blocked preview lalu
> retry, keyboard-only wizard, light/dark theme, double-submit pada response lambat, hard
> refresh, dan Batch History navigation. Jangan masuk RCR-4 sampai RCR-3C hijau dan direkam.

Priority: **CORE / completion integrity**. RCR-3C aman langsung dikerjakan tanpa keputusan
bisnis baru. Akses `client_admin` tetap ditahan sampai RCR-4 dan membutuhkan persetujuan
scope security tersendiri.

## 26. Phase RCR-3C Execution Record — 2026-08-09

### 26.1 Status

- Phase: **RCR-3C — UI State, Theme, and Accessibility Hardening**
- Result: **COMPLETED**
- Focused UI/browser gate: **GREEN**
- Combined RCR-0A through RCR-3C gate: **GREEN**
- RCR-4 implementation: **NOT STARTED**
- Access scope: tetap `ADMIN_ROLES`
- Canonical schedule authority: tetap `employee_rosters`

RCR-3C menutup hardening UI yang tersisa tanpa mengubah planner, route permission, schema,
Attendance resolver, atau overwrite policy.

### 26.2 Blocked and Retry State

Persisted batch `blocked` sekarang menampilkan:

- alert `role="alert"` dengan jumlah error;
- penjelasan source yang perlu diperbaiki;
- action `Buat Preview Baru` yang tidak membawa batch lama;
- zero Apply control.

Browser test membuat Assignment membership inactive sehingga preview benar-benar tersimpan
dengan status `blocked`. Setelah Assignment diaktifkan kembali, retry action membuka form
bersih, preview kedua menjadi `dry_run_completed`, dan Apply control baru muncul pada batch
baru. Batch blocked tetap tersedia di History sebagai evidence dan tidak dimutasi menjadi
success palsu.

### 26.3 Keyboard and Accessibility

Hardening accessibility:

- heading utama mempunyai focus target;
- blocked state memakai live alert semantics;
- success/info summary memakai status/live-region semantics;
- seluruh action tetap anchor, button, input, select, fieldset, dan legend native;
- focus-visible Rotation control memakai outline yang jelas;
- retry, Generate Roster, form submit, Batch History, dan Buka Preview diaktifkan melalui
  keyboard `Enter`/`Space` dalam browser test.

Tidak dibuat custom div-button atau keyboard handler paralel.

### 26.4 Light and Dark Theme

Rotation UI tetap memakai dashboard theme system existing. Browser test:

1. mengaktifkan theme toggle melalui keyboard;
2. memastikan `data-theme` berpindah antara light/dark;
3. memastikan token `--panel` dan `--text` ter-resolve;
4. menunggu persistence API HTTP 200;
5. melakukan cache-disabled reload;
6. memastikan theme pilihan tetap aktif setelah reload.

Light-theme override hanya memperjelas background/border meta card, summary, Crew option,
dan Shift pattern melalui CSS variables existing. Tidak ada theme switcher atau warna global
baru.

### 26.5 Slow-response Double-submit and Reload

Submit guard sekarang:

- menandai form `data-submitting=true` pada submit pertama;
- menolak submit berikutnya;
- disable button dan memasang `aria-busy`;
- menyimpan label idle Apply;
- mereset state secara aman pada event `pageshow` untuk back-forward cache;
- mempertahankan single binding melalui `data-rotation-bound`.

Browser test menyuntikkan response Preview lambat 0,8 detik lalu mengeksekusi dua click
sinkron. Evidence akhir: service dipanggil satu kali dan hanya satu persisted batch dibuat.

Hard refresh diuji dengan browser cache disabled. Setelah reload:

- hanya satu script `roster_rotation.js` terpasang;
- binding marker tetap satu;
- selected persisted preview tetap terbuka;
- Apply control tetap sesuai status batch;
- theme tetap persisten.

### 26.6 Batch History Navigation

Browser membuktikan Batch History menampilkan dua durable records terpisah:

- batch blocked;
- batch dry-run completed hasil retry.

Navigation keyboard pada `Buka Preview` kembali ke batch terbaru, memuat checksum/rows dari
persistence, dan menampilkan Apply hanya untuk batch eligible.

### 26.7 Browser Evidence Boundary

Browser interaktif bawaan Codex tidak tersedia pada sesi ini. Sesuai browser-skill boundary,
tidak digunakan surface kontrol browser lain sebagai pengganti. Evidence executable memakai
harness Playwright lokal repository dengan installed Chrome/Edge fallback, real HTTP server,
real login/session, real keyboard events, network response assertions, persistence database,
page/console error capture, dan reload.

Evidence ini membuktikan local automated browser behavior, bukan physical device, staging,
production deployment, atau screenshot-based visual approval.

### 26.8 Files Changed for RCR-3C

```text
templates/dashboard/_roster_rotation.html
static/css/dashboard.css
static/js/roster_rotation.js
tests/test_shift_rotation_ui_rcr3c.py
docs/90-ARCHIVE/completed-roadmaps/shift/SHIFT_ROTATION_CREW_OUTSOURCE_IMPLEMENTATION_DESIGN.md
```

### 26.9 Verification

```text
python -m py_compile tests/test_shift_rotation_ui_rcr3c.py
-> PASS

node --check static/js/roster_rotation.js
-> PASS

python -m pytest tests/test_shift_rotation_ui_rcr3c.py -q
-> 3 passed in 33.42s

python -m pytest -q \
  tests/test_shift_rotation_ui_rcr3c.py \
  tests/test_shift_rotation_ui_rcr3b.py \
  tests/test_shift_rotation_routes_rcr3a.py \
  tests/test_shift_rotation_preview_rcr2.py \
  tests/test_shift_rotation_crew_rcr1.py \
  tests/test_shift_master_hardening_shift1.py \
  tests/test_shift_employee_canonical_r1b.py \
  tests/test_shift_bulk_employee_management_r1g.py \
  tests/test_shift_resolver_cutover_r1d.py \
  tests/test_shift_schema_contract_cleanup_r1h.py \
  tests/test_shift_attendance_snapshot_shift4.py
-> 69 passed in 178.53s
```

### 26.10 RCR-3C Gate Decision

- [x] real blocked persisted preview;
- [x] blocked state tidak mempunyai Apply;
- [x] retry menghasilkan batch baru tanpa mengubah evidence blocked;
- [x] keyboard navigation dan form submission;
- [x] semantic alert/status dan focus-visible;
- [x] light/dark theme switch dan persistence;
- [x] cache-disabled hard reload;
- [x] duplicate script initialization guard;
- [x] slow-response double-submit menghasilkan satu request/batch;
- [x] Batch History membuka persisted preview;
- [x] page/console/HTTP 5xx browser gate hijau;
- [x] combined canonical Shift/Roster/Attendance regression hijau;
- [x] RCR-4 belum dimulai.

RCR-3C final status: **COMPLETED**. Phase RCR-3 Admin UI gate: **MET**.

### 26.11 Remaining Boundaries

- Client Admin belum mempunyai access contract Rotation & Crew;
- transfer Client/Site effective-date belum diuji end-to-end;
- Overnight dan Off Day belum diuji dari generated roster ke Attendance;
- roster lock setelah Rotation apply belum diuji;
- Attendance-to-Payroll downstream regression untuk roster Rotation belum dijalankan;
- load test 3.100 candidate, operator guide, staging migration, production deployment, dan
  physical operational validation tetap belum dibuktikan;
- tidak ada screenshot-based human visual approval pada RCR-3C.

### 26.12 Next Recommended Step

> Mulai **RCR-4A — Outsource Scope and Scenario Contract**. Audit dan kunci keputusan akses
> Client Admin terlebih dahulu, lalu susun fixture transfer Client/Site effective-date,
> Overnight, Off Day, dan roster lock beserta expected canonical outcome. Jangan membuka
> permission Client Admin atau mengubah Attendance resolver sebelum keputusan RCR-4A
> disetujui dan direkam.

Priority: **BLOCKER / security and integration contract**. Audit/read-only trace RCR-4A aman
langsung dikerjakan. Perubahan permission Client Admin adalah keputusan security material dan
memerlukan persetujuan owner sebelum implementasi.

## 27. Phase RCR-4A Execution Record — 2026-08-09

### 27.1 Status

- Phase: **RCR-4A — Outsource Scope and Scenario Contract**
- Result: **COMPLETED**
- Focused contract gate: **GREEN**
- Combined RCR-0A through RCR-4A gate: **GREEN**
- RCR-4B downstream integration: **NOT STARTED**
- Canonical schedule authority: tetap `employee_rosters`
- Attendance resolver change: **NONE**

RCR-4A mengunci keputusan security dan expected outcome scenario. Phase ini belum mengklaim
Overnight/Off Day sampai Payroll atau transfer melalui browser end-to-end; pembuktian tersebut
tetap menjadi RCR-4B.

### 27.2 Owner Decision — Client Admin Access

Owner menyetujui Client Admin masuk area admin untuk **Rotasi & Regu**. Kontrak final:

- Client Admin bukan anggota `ADMIN_ROLES` global;
- allowlist hanya mencakup GET `admin.rosters?roster_tab=rotation` dan mutation endpoint
  Rotation RCR-3A;
- halaman admin lain serta tab roster daily, bulk, copy, import, dan lock tetap ditolak;
- permission canonical untuk view dan mutation Rotation adalah `manage_schedule`, bukan
  `manage_project`;
- Client Admin tanpa `client_id` valid ditolak fail-closed;
- navigation Client Admin hanya merender tab Rotasi & Regu agar tidak menawarkan action yang
  kemudian ditolak guard.

Keputusan ini tidak memberi Client Admin akses tenant-wide, Assignment admin, Project action,
atau roster tools lain.

### 27.3 Client, Site, Assignment, and Batch Scope

Enforcement tidak mempercayai pilihan browser:

- create template milik Client Admin dipatok pada `actor.client_id`;
- template, version, activation, archive, crew, membership, dan membership end memverifikasi
  object client terhadap actor;
- UI context memfilter template, crew, membership, Assignment aktif, dan history batch pada
  client actor;
- pilihan Client dan Site hanya berasal dari client actor;
- rotation request menyimpan `client_scope_id` sebagai bagian checksum;
- persisted batch HR/tenant-wide atau batch client lain tidak dapat dibaca maupun di-apply
  Client Admin;
- tenant isolation RCR-1/RCR-2 tetap berlaku sebelum client isolation.

Template tenant-wide dengan `client_id = NULL` tetap HR-owned dan tidak dapat dimutasi Client
Admin.

### 27.4 Effective Transfer Contract

Expected outcome transfer Client/Site dikunci per tanggal efektif:

```text
sebelum tanggal transfer
-> Assignment lama + membership crew lama + client/site lama

pada/sesudah tanggal transfer
-> Assignment baru + membership crew baru + client/site baru
```

Kontrak planner membuktikan satu Employee berpindah dari Assignment/Site lama ke
Assignment/Site baru tanpa overlap dan tanpa mengubah roster historis. Jika Assignment dan
membership tidak berpotongan tepat pada tanggal yang sama, preview harus `blocked`; generator
tidak boleh menebak Site baru atau membuat fallback dari profil Employee.

Dedicated movement/transfer workflow tetap owner perubahan Assignment. Rotation tidak membuat
domain transfer paralel.

### 27.5 Overnight and Off Day Contract

Expected outcome yang dikunci:

- Shift overnight tetap satu roster pada `roster_date` saat shift dimulai;
- pergantian tengah malam tidak membuat roster kedua;
- Off Day harus berupa Shift Master eksplisit `is_off_day = true`;
- missing roster tidak boleh ditafsirkan sebagai Off Day;
- planner hanya materialize Shift ID canonical; Attendance tetap membaca snapshot roster/shift,
  bukan template atau membership.

Contract test memverifikasi urutan Day -> Overnight -> Off Day menghasilkan tepat satu row per
Employee/tanggal dan transfer efektif tetap memilih Assignment/Site yang benar. Semantik clock
in/out overnight dan downstream Attendance belum diklaim sampai RCR-4B.

### 27.6 Roster Lock Contract

Roster existing yang mempunyai `locked_at`:

- muncul sebagai `locked_preserved` pada preview;
- tidak membawa payload write;
- tidak ditimpa saat atomic Apply;
- mempertahankan Shift, source, dan lock aslinya;
- roster tanggal lain yang belum ada tetap boleh dibuat.

Focused test membuktikan Apply hanya membuat row eligible dan locked manual roster tidak
berubah.

### 27.7 Files Changed for RCR-4A

```text
app.py
templates/dashboard/admin_rosters.html
tests/test_shift_rotation_routes_rcr3a.py
tests/test_shift_rotation_outsource_contract_rcr4a.py
docs/90-ARCHIVE/completed-roadmaps/shift/SHIFT_ROTATION_CREW_OUTSOURCE_IMPLEMENTATION_DESIGN.md
```

Perubahan RCR-3C yang belum di-commit tetap dipertahankan dalam worktree dan ikut combined
regression; tidak ada file pengguna yang dibuang atau di-reset.

### 27.8 Verification

```text
python -m py_compile app.py \
  tests/test_shift_rotation_outsource_contract_rcr4a.py \
  tests/test_shift_rotation_routes_rcr3a.py
-> PASS

python -m pytest tests/test_shift_rotation_outsource_contract_rcr4a.py -q
-> 4 passed in 6.84s

python -m pytest -q \
  tests/test_shift_rotation_outsource_contract_rcr4a.py \
  tests/test_shift_rotation_ui_rcr3c.py \
  tests/test_shift_rotation_ui_rcr3b.py \
  tests/test_shift_rotation_routes_rcr3a.py \
  tests/test_shift_rotation_preview_rcr2.py \
  tests/test_shift_rotation_crew_rcr1.py \
  tests/test_shift_master_hardening_shift1.py \
  tests/test_shift_employee_canonical_r1b.py \
  tests/test_shift_bulk_employee_management_r1g.py \
  tests/test_shift_resolver_cutover_r1d.py \
  tests/test_shift_schema_contract_cleanup_r1h.py \
  tests/test_shift_attendance_snapshot_shift4.py
-> 73 passed in 177.85s
```

### 27.9 RCR-4A Gate Decision

- [x] keputusan akses Client Admin disetujui owner;
- [x] akses admin sempit dan endpoint-specific;
- [x] permission `manage_schedule`;
- [x] tenant/client/site/object isolation;
- [x] Assignment aktif menjadi pilihan membership;
- [x] batch scope menjadi bagian persisted request/checksum;
- [x] transfer effective-date expected outcome dikunci;
- [x] Overnight work-date expected outcome dikunci;
- [x] Off Day eksplisit expected outcome dikunci;
- [x] locked roster non-overwrite dibuktikan saat Apply;
- [x] focused dan combined regression hijau;
- [x] Attendance resolver tidak diubah.

RCR-4A final status: **COMPLETED**. RCR-4B aman dimulai tanpa keputusan bisnis baru selama
expected outcome di atas tidak diubah.

### 27.10 Remaining Boundaries

- transfer Client/Site belum dibuktikan melalui service Apply dan browser E2E dengan dua Site;
- Shift overnight belum dibuktikan melalui check-in/out, calculation, dan Timesheet canonical;
- Off Day belum dibuktikan melalui Attendance snapshot/calculation canonical;
- Attendance-to-Payroll downstream regression dari roster hasil Rotation belum dijalankan;
- browser persistence untuk actor Client Admin belum menjalankan create-preview-apply penuh;
- load test 3.100 candidate, operator guide, staging migration, production deployment, dan
  physical operational validation tetap belum dibuktikan.

### 27.11 Next Recommended Step

> Mulai **RCR-4B — Canonical Attendance Integration and Browser Scenarios**. Jalankan fixture
> dua Site untuk transfer efektif melalui preview/apply, materialize Overnight dan Off Day ke
> `employee_rosters`, buktikan Attendance snapshot/calculation membaca roster tersebut, lanjutkan
> sampai Timesheet/Payroll authority, lalu tutup dengan browser E2E Client Admin dan database
> persistence. Jangan menambahkan fallback template/regu pada Attendance resolver.

Priority: **BLOCKER / downstream correctness**. RCR-4B aman langsung dikerjakan tanpa keputusan
bisnis baru; berhenti hanya jika canonical Attendance/Payroll contract membutuhkan perubahan
kebijakan, bukan sekadar fixture atau wiring yang sudah disepakati.

## 28. Phase RCR-4B Execution Record — 2026-08-09

### 28.1 Status

- Phase: **RCR-4B — Canonical Attendance Integration and Browser Scenarios**
- Result: **COMPLETED**
- Focused canonical downstream gate: **GREEN**
- Combined RCR-0A through RCR-4B gate: **GREEN**
- RCR-4 overall gate: **MET**
- RCR-5 hardening/handover: **NOT STARTED**
- Attendance resolver change: **NONE**
- Payroll authority: tetap `approved_timesheet_and_overtime`

RCR-4B membuktikan kontrak RCR-4A melalui service integration dan browser. Tidak dibuat query
runtime dari Attendance ke template Rotation atau Crew membership.

### 28.2 Two-Site Effective Transfer Through Apply

Fixture executable menggunakan satu Employee, satu Client, dan dua Site:

```text
2026-09-01..2026-09-02
-> Assignment 91600
-> Crew lama
-> Site 91200

2026-09-03
-> Assignment 91601
-> Crew baru
-> Site 91201
```

Template client-scoped dan site-neutral menghasilkan tiga roster individual. Preview dan atomic
Apply membuktikan outcome berikut:

```text
2026-09-01 -> Assignment 91600 / Site 91200 / Overnight
2026-09-02 -> Assignment 91600 / Site 91200 / Off Day
2026-09-03 -> Assignment 91601 / Site 91201 / Day Shift
```

Ketiga row mempunyai `source=rotation_template` dan `source_reference` batch yang sama.
Assignment lama dan baru tetap menjadi authority transfer; Rotation hanya materialize hasil per
tanggal dan tidak mengubah Employee profile atau histori Assignment.

### 28.3 Overnight Attendance Proof

Roster 2026-09-01 memakai Shift `23:00-07:00` dengan `is_overnight=1`.

- Attendance context memilih `source=roster`;
- check-in 2026-09-01 23:00 dan checkout kalender 2026-09-02 07:00 tetap mempunyai
  `work_date=2026-09-01`;
- canonical calculation final menghasilkan `gross_work_minutes=480`;
- tidak terbentuk roster atau calculation hari kedua akibat crossing midnight;
- event context snapshot mempertahankan roster/Assignment/Site yang digunakan saat event.

### 28.4 Explicit Off Day Proof

Roster 2026-09-02 memakai Shift Master eksplisit dengan `is_off_day=1`.

- Attendance context memilih row roster tersebut;
- calculation final menghasilkan `status=off_day` tanpa event presensi palsu;
- Timesheet summary mencatat tepat satu `off_days`;
- missing roster tidak dipakai sebagai substitusi Off Day.

### 28.5 Canonical Timesheet, Overtime, and Payroll Proof

Tiga final Attendance calculations dipakai untuk menghasilkan satu Timesheet periode
2026-09-01 sampai 2026-09-03. Evidence lifecycle:

```text
attendance_events
-> final attendance_calculations
-> Timesheet SUBMIT
-> Timesheet APPROVE + locked_at
-> Overtime period LOCK (tanpa request Overtime)
-> Payroll draft
```

Payroll akhir membuktikan:

- `official_calculation_source=approved_timesheet_and_overtime`;
- `canonical_source_locked=true`;
- `timesheet_id` sesuai Timesheet approved;
- `approved_overtime_minutes=0` berasal dari period locked, bukan input manual;
- transfer Site dan Off Day tidak membuat authority Payroll baru.

### 28.6 Client Admin Browser Scenario

Browser E2E menjalankan actor `client_admin` dengan real HTTP server dan database terisolasi:

1. login sebagai Client Admin;
2. membuka satu-satunya admin surface yang diizinkan, Rotasi & Regu;
3. memastikan tab Daftar Roster tidak dirender;
4. membuat template tiga hari;
5. mengisi pattern Overnight, Off Day, dan Day Shift;
6. mengaktifkan template;
7. membuat Crew lama di Site awal dan Crew baru di Site transfer;
8. membuat membership terhadap dua Assignment efektif;
9. membuat persisted preview untuk kedua Crew;
10. memastikan tiga candidate;
11. Apply batch;
12. hard reload dan memastikan status applied tetap tampil tanpa Apply control;
13. memverifikasi tiga roster dan `client_scope_id` batch langsung dari database.

Browser gate juga menangkap page error, console error, dan HTTP 5xx; hasil akhir kosong.

### 28.7 Browser Evidence Boundary

Skill browser digunakan untuk memeriksa browser in-app lebih dahulu. Browser in-app tidak
tersedia pada sesi ini (`browser list` kosong), sehingga tidak digunakan surface browser
interaktif lain sebagai substitusi.

Evidence executable memakai harness Playwright lokal repository dengan installed Chrome/Edge
fallback, real navigation/click/form submit, real HTTP responses, reload, dan database
persistence. Bukti ini tidak mengklaim physical phone, staging, production deployment, atau
human visual approval.

### 28.8 Files Changed for RCR-4B

```text
tests/test_shift_rotation_downstream_rcr4b.py
docs/90-ARCHIVE/completed-roadmaps/shift/SHIFT_ROTATION_CREW_OUTSOURCE_IMPLEMENTATION_DESIGN.md
```

Perubahan RCR-3C dan RCR-4A yang belum di-commit tetap dipertahankan dan ikut combined gate.

### 28.9 Verification

```text
python -m py_compile app.py tests/test_shift_rotation_downstream_rcr4b.py
-> PASS

python -m pytest -q \
  tests/test_shift_rotation_downstream_rcr4b.py \
  tests/test_shift_attendance_snapshot_shift4.py \
  tests/test_canonical_timesheet_ds3.py \
  tests/test_overtime_engine_ds4.py \
  tests/test_payroll_source_ds5.py \
  tests/test_attendance_payroll_integration.py
-> 45 passed in 130.86s

python -m pytest -q \
  tests/test_shift_rotation_downstream_rcr4b.py \
  tests/test_shift_rotation_outsource_contract_rcr4a.py \
  tests/test_shift_rotation_ui_rcr3c.py \
  tests/test_shift_rotation_ui_rcr3b.py \
  tests/test_shift_rotation_routes_rcr3a.py \
  tests/test_shift_rotation_preview_rcr2.py \
  tests/test_shift_rotation_crew_rcr1.py \
  tests/test_shift_master_hardening_shift1.py \
  tests/test_shift_employee_canonical_r1b.py \
  tests/test_shift_bulk_employee_management_r1g.py \
  tests/test_shift_resolver_cutover_r1d.py \
  tests/test_shift_schema_contract_cleanup_r1h.py \
  tests/test_shift_attendance_snapshot_shift4.py
-> 75 passed in 206.03s
```

### 28.10 RCR-4B Gate Decision

- [x] preview/apply transfer dua Site memakai Assignment efektif per tanggal;
- [x] source roster Rotation traceable ke persisted batch;
- [x] Overnight mempertahankan business/work date awal;
- [x] Overnight final calculation delapan jam;
- [x] Off Day eksplisit masuk final calculation dan Timesheet summary;
- [x] Timesheet approved dan locked;
- [x] Overtime period locked;
- [x] Payroll hanya memakai canonical authority;
- [x] Client Admin create-template/Crew/membership/preview/apply melalui browser;
- [x] reload dan database persistence;
- [x] page/console/HTTP 5xx browser gate hijau;
- [x] focused canonical dan combined RCR regression hijau;
- [x] Attendance resolver tidak membaca template atau Crew.

RCR-4B final status: **COMPLETED**. Phase RCR-4 final status: **COMPLETED**.

### 28.11 Remaining Boundaries

- bounded load test maksimal 3.100 candidate belum dijalankan;
- operator guide Rotation & Crew belum dibuat;
- audit/history operator evidence belum dirangkum sebagai handover;
- migration apply/rollback belum direhearsal bersama data volume pilot;
- staging migration, production deployment, physical phone, dan real operator validation belum
  dibuktikan;
- screenshot-based human visual approval tidak tersedia pada sesi ini.

### 28.12 Next Recommended Step

> Mulai **RCR-5A — Bounded Load and Operational Handover**. Jalankan preview/apply pada batas
> 3.100 Employee/tanggal dengan query/write count dan atomic/idempotent assertions, verifikasi
> Batch History/audit trail sebagai evidence operator, lalu susun operator guide dan
> migration/rollback runbook. Jangan menetapkan SLA waktu baru tanpa keputusan owner; catat
> durasi lokal sebagai baseline observasi.

Priority: **CORE / pilot readiness**. RCR-5A aman langsung dikerjakan tanpa keputusan bisnis
baru selama hasil performance diperlakukan sebagai baseline lokal, bukan SLA production.

## 29. Phase RCR-5A Execution Record — 2026-08-09

### 29.1 Status

- Phase: **RCR-5A — Bounded Load and Operational Handover**
- Result: **COMPLETED**
- Focused scale/handover gate: **GREEN**
- Combined RCR-0A through RCR-5A gate: **GREEN**
- RCR-5 local implementation gate: **MET**
- Pilot/staging/production evidence: **PENDING EXTERNAL REHEARSAL**
- Performance result: local baseline observation, **not production SLA**

### 29.2 Exact-Bound Load Fixture

Scale fixture membuat:

```text
100 Employee
x 31 tanggal
= 3.100 Employee/tanggal candidate
```

Setiap Employee mempunyai identity canonical, satu Assignment aktif, satu Crew membership,
Work Mode eksplisit, dan template satu hari. Crew kedua berisi Employee ke-101 untuk menguji
batas 3.101+ candidate.

Evidence:

- exact 3.100 menghasilkan `dry_run_completed`;
- summary mempunyai 3.100 candidate dan 3.100 `would_create`;
- request 101 Employee x 31 hari ditolak dengan pesan `melebihi 3.100`;
- request overflow tidak menyimpan batch baru;
- tidak ada kenaikan limit atau bypass safety bound.

### 29.3 Full-Volume Atomic and Idempotent Evidence

Failure injection dijalankan pada insert ke-1.550:

- Apply melempar error terkontrol;
- transaksi rollback menghasilkan zero roster untuk batch;
- batch tetap `dry_run_completed` dan dapat di-retry;
- tidak ada audit APPLY palsu.

Retry pada batch/checksum yang sama menghasilkan tepat 3.100 roster. Replay setelah applied:

- mengembalikan `idempotent_replay=true`;
- memproses result persisted yang sama;
- hanya dua SELECT;
- zero INSERT, UPDATE, dan DELETE;
- roster tetap tepat 3.100.

### 29.4 Local Performance Baseline and Audit Optimization

Baseline pertama menemukan jalur audit per-roster membuka dan commit koneksi terpisah:

```text
preview                0,3195 detik
failed atomic apply    1,4779 detik
successful apply      84,5028 detik
idempotent replay      0,0311 detik
```

RCR-5A mengganti loop audit tersebut dengan satu transaksi bulk khusus Rotation roster. Audit
contract tidak dikurangi: setiap roster tetap mempunyai satu `audit_logs/CREATE` dan satu row
compatibility `logs/CREATE`.

Repeat optimized baseline:

```text
preview                0,2441 detik
failed atomic apply    1,5263 detik
successful apply       5,0908 detik
idempotent replay      0,0301 detik
```

Successful Apply lokal turun sekitar **94%** dibanding baseline awal. Angka ini hanya
observasi pada isolated SQLite test database di mesin lokal, bukan SLA atau capacity claim
staging/production.

### 29.5 SQL and Write Evidence

Trace SQLite optimized run:

```text
Preview:
  SELECT  1.423
  INSERT      3
  UPDATE      0
  DELETE      0

Successful Apply:
  SELECT 66.528
  INSERT  9.302
  UPDATE      1
  DELETE      0

Idempotent Replay:
  SELECT      2
  INSERT      0
  UPDATE      0
  DELETE      0
```

9.302 INSERT pada successful Apply dapat dijelaskan seluruhnya:

```text
3.100 employee_rosters
3.100 canonical audit_logs
3.100 compatibility logs
1 shift_rotation_batch APPLY audit_logs
1 shift_rotation_batch APPLY compatibility logs
```

Batch status berubah melalui satu UPDATE. Tidak ada DELETE. Source recalculation dan payload
validation tetap dijalankan sebelum write; optimasi hanya menghilangkan connection/table-check
overhead audit berulang.

### 29.6 Batch History and Audit Operator Evidence

Read model Batch History pada volume 3.100 membuktikan:

- selected batch dapat dibuka kembali berdasarkan batch key;
- status persisted `applied`;
- preview summary tetap memuat 3.100 candidate;
- actor dan checksum tetap tersedia;
- result persisted dapat dipakai idempotent replay.

Audit database membuktikan:

```text
shift_rotation_batch / DRY_RUN = 1
employee_roster / CREATE       = 3.100
shift_rotation_batch / APPLY   = 1
```

Audit APPLY menyimpan actor user, actor role, batch key, checksum/result summary, dan tenant.

### 29.7 Migration and Rollback Rehearsal

Automated handover rehearsal membuktikan urutan:

```text
preflight snapshot
-> side-effect-free rehearsal
-> expected checksum apply
-> zero-use rollback
-> foreign-key check
-> re-apply
-> create template/domain use
-> destructive rollback rejected
-> domain data and tables preserved
```

Setelah template dibuat, rollback ditolak dengan arahan operational rollback. Tidak ada table,
template, atau roster yang dihapus.

### 29.8 Handover Documents

- [Operator Guide](docs/08-REFERENCE/shift/SHIFT_ROTATION_CREW_OPERATOR_GUIDE.md) — akses, template, Crew,
  Membership, preview, Apply, history/audit, blocker, dan escalation package.
- [Migration and Rollback Runbook](docs/08-REFERENCE/shift/SHIFT_ROTATION_CREW_MIGRATION_ROLLBACK_RUNBOOK.md) — target
  preflight, checksum apply, post-apply smoke, zero-use rollback, operational rollback, query
  verifikasi, dan evidence retention.

Keduanya terdaftar pada `docs/90-ARCHIVE/legacy-documentation/README_DOCS_MAP.md`.

### 29.9 Files Changed for RCR-5A

```text
app.py
tests/test_shift_rotation_scale_handover_rcr5a.py
docs/08-REFERENCE/shift/SHIFT_ROTATION_CREW_OPERATOR_GUIDE.md
docs/08-REFERENCE/shift/SHIFT_ROTATION_CREW_MIGRATION_ROLLBACK_RUNBOOK.md
docs/90-ARCHIVE/legacy-documentation/README_DOCS_MAP.md
docs/90-ARCHIVE/completed-roadmaps/shift/SHIFT_ROTATION_CREW_OUTSOURCE_IMPLEMENTATION_DESIGN.md
```

Perubahan RCR-3C sampai RCR-4B yang belum di-commit tetap dipertahankan dan ikut combined gate.

### 29.10 Verification

```text
python -m py_compile app.py tests/test_shift_rotation_scale_handover_rcr5a.py
-> PASS

python -m pytest tests/test_shift_rotation_scale_handover_rcr5a.py -q -s
-> 2 passed in 15.55s

python -m pytest -q \
  tests/test_shift_rotation_scale_handover_rcr5a.py \
  tests/test_shift_rotation_downstream_rcr4b.py \
  tests/test_shift_rotation_outsource_contract_rcr4a.py \
  tests/test_shift_rotation_ui_rcr3c.py \
  tests/test_shift_rotation_ui_rcr3b.py \
  tests/test_shift_rotation_routes_rcr3a.py \
  tests/test_shift_rotation_preview_rcr2.py \
  tests/test_shift_rotation_crew_rcr1.py \
  tests/test_shift_master_hardening_shift1.py \
  tests/test_shift_employee_canonical_r1b.py \
  tests/test_shift_bulk_employee_management_r1g.py \
  tests/test_shift_resolver_cutover_r1d.py \
  tests/test_shift_schema_contract_cleanup_r1h.py \
  tests/test_shift_attendance_snapshot_shift4.py
-> 77 passed in 219.07s

git diff --check
-> PASS
```

### 29.11 RCR-5A Gate Decision

- [x] exact 3.100 candidate preview;
- [x] >3.100 ditolak tanpa persisted batch;
- [x] full-volume mid-transaction rollback;
- [x] full-volume Apply menghasilkan tepat 3.100 roster;
- [x] idempotent replay zero-write;
- [x] query/write counts direkam;
- [x] audit bulk optimization tanpa mengurangi evidence;
- [x] Batch History pada volume maksimum;
- [x] audit DRY_RUN/CREATE/APPLY lengkap;
- [x] operator guide;
- [x] migration/rollback runbook;
- [x] zero-use dan operational rollback guards;
- [x] focused dan combined regression hijau;
- [x] local/production boundary eksplisit.

RCR-5A final status: **COMPLETED**. Phase RCR-5 local implementation status: **COMPLETED**.

### 29.12 Remaining External Boundaries

- backup dan migration rehearsal pada staging belum dilakukan;
- production database preflight/checksum belum diambil;
- real tenant pilot dan real operator walkthrough belum dilakukan;
- production monitoring, concurrency antarbanyak operator, dan platform-specific timeout belum
  dibuktikan;
- physical phone dan deployment registration tetap di luar local automated evidence;
- perubahan RCR-3C sampai RCR-5A sudah di-commit dan dipublish pada commit `78dc79f` di branch
  `agent/attendance-payroll-canonical-ci`.

### 29.13 Next Recommended Step

> Lanjutkan ke **Pilot Environment Rehearsal** menggunakan runbook: buat scoped commit terlebih
> dahulu, ambil backup target, jalankan preflight/checksum pada staging, apply additive migration,
> lakukan smoke satu tenant pilot dan operator walkthrough, lalu simpan rollback/audit evidence.
> Jangan menjalankan production migration langsung dari local evidence.

Priority: **CORE / release integrity**. Scoped commit aman dilakukan setelah owner meninjau
scope perubahan. Staging/pilot rehearsal membutuhkan akses target environment dan persetujuan
deployment yang eksplisit.

## 30. Pilot Environment Rehearsal Record — 2026-08-09

### 30.1 Scope and Environment Decision

- Source build: commit `78dc79f` (`feat: complete outsource rotation pilot readiness`).
- Published branch: `origin/agent/attendance-payroll-canonical-ci`.
- Repository tidak menyediakan identifier, database credential, backup reference, atau deployment
  command untuk staging/pilot eksternal.
- Rehearsal dijalankan pada database SQLite disposable terisolasi. Database default
  `presensi.db`, tenant riil, staging, dan production tidak disentuh.
- Evidence ini adalah **LOCAL DISPOSABLE REHEARSAL**, bukan bukti staging/real tenant pilot.

### 30.2 Runbook Execution Evidence

Urutan `SHIFT_ROTATION_CREW_MIGRATION_ROLLBACK_RUNBOOK.md` yang berhasil dijalankan:

```text
fresh disposable target
-> preflight ready=true / rehearsed=true / applied=false
-> expected-checksum apply
-> foreign-key violations = 0
-> same-checksum replay idempotent_replay=true
-> zero-use schema rollback rolled_back=true
-> operation_type_preserved=true
-> second target preflight
-> second expected-checksum apply
-> ledger status=applied
```

Checksum target pertama:

```text
c6d38cfad9e00493593342965ffe70da2d0d7c35ea22ebe0d83ab06f4430b42d
```

Checksum target setelah zero-use rollback dan preflight ulang:

```text
c9a889abce2bb6265a4f83bc556898025303b0a78e5037507b3b0e6d29c0221a
```

Final read-only verification pada target disposable:

```text
migration_key            = shift-rotation-crew-rcr1-v1
ledger status            = applied
foreign-key violations   = 0
rotation template count  = 0
template day count       = 0
crew count               = 0
crew membership count    = 0
```

### 30.3 Focused Pilot Smoke

```text
python -m pytest -q \
  tests/test_shift_rotation_scale_handover_rcr5a.py::test_rcr5a_migration_handover_zero_use_and_operational_rollback_guards \
  tests/test_shift_rotation_downstream_rcr4b.py::test_rcr4b_client_admin_browser_transfer_preview_apply_reload_persists \
  tests/test_shift_rotation_ui_rcr3c.py::test_rcr3c_browser_blocked_retry_keyboard_theme_hard_refresh_and_history
-> 3 passed in 47.84s
```

Smoke membuktikan operational rollback guard setelah domain dipakai, Client Admin scope,
transfer-aware preview/Apply, reload persistence, Batch History, blocked/retry, keyboard-only,
theme, hard refresh, dan browser state. Fixture smoke terisolasi dari database rehearsal CLI.

### 30.4 Gate Decision

- [x] perubahan RCR dipublish tanpa force push;
- [x] disposable target preflight dan target-local checksum;
- [x] additive migration apply;
- [x] idempotent replay;
- [x] zero-use schema rollback;
- [x] re-apply dan ledger verification;
- [x] foreign-key integrity;
- [x] operational rollback guard setelah domain digunakan;
- [x] focused browser/persistence smoke;
- [ ] backup reference dari platform pilot;
- [ ] staging/pilot target preflight dan apply;
- [ ] real tenant smoke satu Client/Site yang disetujui;
- [ ] real operator walkthrough dan evidence retention.

Local disposable rehearsal status: **GREEN**. External Pilot Environment Rehearsal status:
**PENDING TARGET ACCESS / NOT EXECUTED**.

### 30.5 Next Recommended Step

> Jalankan **External Pilot Execution** pada target staging/pilot yang disetujui: berikan
> environment/deployment entry point dan backup/change-ticket reference, lalu ulangi preflight
> untuk memperoleh checksum target, apply migration, jalankan smoke satu tenant terisolasi,
> simpan batch/audit evidence, dan lakukan operator walkthrough. Jangan memakai checksum lokal di
> atas untuk target eksternal.

Priority: **BLOCKER / release integrity**. Langkah ini memerlukan akses target environment dan
persetujuan deployment; tidak aman dikerjakan hanya dengan asumsi repository lokal.
