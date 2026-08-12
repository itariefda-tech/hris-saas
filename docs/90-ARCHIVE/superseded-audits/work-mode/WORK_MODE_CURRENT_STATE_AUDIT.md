---
title: "Work Mode Current-State Audit"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/shift-work-mode.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Work Mode Current-State Audit

Tanggal audit: 23 Juli 2026  
Mode audit: **read-only**  
Baseline: kondisi kode dan database setelah Shift-R1A sampai Shift-R1H  
Database yang diperiksa: `presensi.db`

## 1. Executive Summary

**Status: PARTIALLY READY**

Work Mode sudah mempunyai master, selector pada Employee Roster, resolver harian, tampilan Employee Dashboard, snapshot pada Attendance, dan agregasi sederhana untuk Payroll. Namun, ia belum siap disebut sebagai kontrak operasional enterprise yang deterministik.

Sepuluh temuan utama:

1. **Critical — snapshot Attendance tidak membekukan perilaku policy Work Mode.** Snapshot hanya menyimpan key dan ID; flag seperti geofence, selfie, task, client, dan approval tidak ikut dibekukan.
2. **Critical — checkout dari immutable attendance snapshot kehilangan policy.** `_work_plan_from_attendance_snapshot()` mengembalikan `work_mode_policy: {}`, lalu checkout memakai default `requires_site_geofence=True`; REMOTE/CLIENT_VISIT dapat berperilaku berbeda antara check-in dan check-out.
3. **High — empat flag policy belum menjadi kontrol backend.** `allows_mobile_gps`, `requires_selfie`, `requires_task_context`, `requires_client_context`, dan `requires_approval` belum seluruhnya divalidasi pada write path Attendance.
4. **High — resolver policy berdasarkan ID tidak membatasi tenant.** ID policy aktif dapat di-resolve tanpa syarat tenant; validator Roster lebih kuat, tetapi resolver umum tetap memiliki celah lintas tenant.
5. **High — nilai hilang/tidak dikenal diam-diam menjadi ONSITE.** Normalizer, missing plan, payload Roster, dan contract snapshot mempunyai fallback ONSITE sehingga konfigurasi salah tidak menjadi blocker.
6. **High — Assignment dan Site masih menjadi domain bayangan.** Kolom, service, query, backfill, serta data aktual masih menyimpan Work Mode meskipun UI Assignment disembunyikan dan Roster dimaksudkan sebagai owner.
7. **High — policy aktif dapat diedit in-place.** Roster terkunci tetap menunjuk record policy mutable; perubahan flag master dapat mengubah perilaku roster historis yang belum menghasilkan Attendance.
8. **Medium — master mendefinisikan lima key, UI operasional hanya tiga.** `MOBILE` dan `HYBRID` masih dapat hidup melalui kompatibilitas, resolver, data lama, dan test lama, tetapi tidak dapat dipilih dari UI operasional.
9. **Medium — Payroll mengelompokkan semua non-ONSITE sebagai “mobile”.** REMOTE, CLIENT_VISIT, MOBILE, dan HYBRID kehilangan semantik saat menjadi `mobile_work_days`.
10. **Medium — test lama mengabadikan fallback Assignment/Work Mode.** Coverage yang ada belum menguji kontrak tenant, snapshot policy, enforcement flag, dan konsistensi check-in/check-out.

Kesimpulan: Roster sudah menjadi sumber jadwal harian secara arah arsitektur, tetapi Work Mode masih memiliki dual/triple-domain residue dan enforcement yang belum lengkap. Implementasi baru sebaiknya diawali dengan kontrak serta observability, bukan penambahan fitur.

### Status perbaikan temuan

Arti status:

- `[ ]` belum dikerjakan;
- `[~]` sedang dikerjakan atau baru selesai sebagian;
- `[x]` selesai, sudah diuji, dan acceptance criteria terpenuhi;
- `[!]` blocker atau keputusan bisnis masih diperlukan.

> Status tidak boleh diubah menjadi `[x]` hanya karena kode sudah ditulis. Checklist baru selesai setelah data migration/probe yang relevan, regression test, dan acceptance criteria pada fase tersebut lulus.

- [ ] **WM-001 / Critical** — Bekukan seluruh perilaku Work Mode Policy di dalam snapshot Roster dan Attendance.
- [ ] **WM-002 / Critical** — Pastikan check-in dan checkout memakai policy snapshot Work Mode yang sama.
- [ ] **WM-003 / High** — Terapkan atau nonaktifkan behavioral flags yang belum mempunyai enforcement backend.
- [ ] **WM-004 / High** — Terapkan tenant scope pada seluruh resolver Work Mode Policy berdasarkan ID.
- [ ] **WM-005 / High** — Hilangkan silent fallback ONSITE dari operational write dan resolver.
- [ ] **WM-006 / High** — Hentikan Assignment dan Site sebagai domain bayangan Work Mode.
- [ ] **WM-007 / High** — Ganti policy mutable dengan policy version/effective dating.
- [ ] **WM-008 / High** — Gunakan resolved Roster context sebagai satu konteks Attendance.
- [ ] **WM-009 / Medium** — Putuskan lifecycle MOBILE dan HYBRID.
- [ ] **WM-010 / Medium** — Tambahkan database uniqueness untuk tenant scope + policy key.
- [ ] **WM-011 / Medium** — Implementasikan workflow approval atau retire `requires_approval`.
- [ ] **WM-012 / Medium** — Pisahkan semantik Payroll untuk ONSITE, REMOTE, dan CLIENT_VISIT.
- [ ] **WM-013 / Medium** — Tetapkan model global template dan tenant policy.
- [ ] **WM-014 / Medium** — Lengkapi lineage policy version pada Attendance dan audit trail.
- [ ] **WM-015 / Low** — Koreksi copy UI yang masih menyatakan Assignment sebagai pemilik default Work Mode.

## 2. Audit Scope and Baseline

### Di dalam scope

- master `work_mode_policies`;
- Employee Roster, bulk roster, import roster, lock, dan snapshot;
- Assignment dan pending assignment;
- Site;
- Attendance readiness, check-in, check-out, manual attendance, correction, dan canonical event bridge;
- Employee Dashboard V2;
- Timesheet, Payroll, Report/Export, Patrol, dan Communication sebagai downstream;
- tenant isolation, RBAC, audit trail, determinisme historis, legacy/orphan/mock, dan test.

### Di luar scope

- implementasi perbaikan;
- migrasi schema/data;
- perubahan UI/API/runtime;
- perubahan baseline Shift-R1A–R1H;
- menjalankan roadmap.

### Baseline final Shift-R1H yang digunakan

1. Shift harian wajib berasal dari Employee Roster.
2. Resolver work plan tidak boleh menggunakan Assignment sebagai fallback Shift.
3. Shift dan Work Mode tetap dimiliki Roster; Assignment hanya konteks penempatan.
4. Roster yang sudah dikonsumsi snapshot Attendance tidak boleh ditimpa.
5. Roster tetap mempertahankan work context Client/Site/Assignment; ia tidak mengambil alih ownership organization.

Dokumen lama yang menyebut Assignment fallback diperlakukan sebagai artefak historis, bukan kontrak final.

## 3. Existing Architecture

```text
Work Mode master (global/tenant, mutable)
          |
          +---- selector Roster ---- Employee Roster (policy_id + key)
          |                              |
          |                              v
          |                     Daily Work Plan Resolver
          |                              |
          |             +----------------+----------------+
          |             v                                 v
          |     Employee Dashboard                  Attendance write
          |                                               |
          |                          key + policy_id + partial work-plan snapshot
          |                                               |
          |                  Attendance Calculation -> Timesheet -> Payroll
          |
          +---- legacy: Assignment.default_work_mode / work_mode_policy_id
          |
          +---- legacy: Site.work_mode
```

Komponen utama berada dalam monolit `app.py`. Service Assignment masih memelihara field Work Mode. UI master ada di Policies → Shift → Work Mode Setup; UI operasional ada di Employee Roster.

## 4. Inventory

| Area | Artefak | Lokasi | Status | Catatan |
|---|---|---|---|---|
| Schema | `work_mode_policies` | `app.py:37246` | Aktif | Master global/tenant, policy flags mutable |
| Schema | `employee_rosters.work_mode_policy_id/work_mode` | `app.py:37328` | Aktif | Referensi + denormalized key |
| Schema | `assignments.work_mode_policy_id/default_work_mode` | `app.py:37454` | Legacy aktif | UI disembunyikan, backend/query tetap aktif |
| Schema | `pending_employee_assignments.*` | `app.py:37468` | Legacy aktif | Membawa default ke provisioning |
| Schema | `sites.work_mode` | `app.py:42560` | Legacy aktif | Data aktual memakai `office` |
| Schema | `attendance.work_mode/work_mode_policy_id` | `app.py:37494` | Aktif | Belum menyimpan policy-version/flags |
| Master | normalize key | `app.py:47575` | Aktif berisiko | Unknown/null menjadi ONSITE |
| Master | resolve policy | `app.py:47609` | Aktif berisiko | ID lookup tidak tenant-scoped; synthetic fallback |
| Master | CRUD | `app.py:30039–30195` | Aktif | Validasi app-level; tanpa unique DB constraint |
| Master UI | Work Mode Setup | `templates/dashboard/admin_policies.html:178` | Aktif | Hanya ONSITE/CLIENT_VISIT/REMOTE |
| Resolver | daily work plan | `app.py:47693` | Aktif | Roster-only untuk schedule |
| Contract | work-plan snapshot | `app.py:47903` | Aktif tidak lengkap | Policy Work Mode tidak masuk snapshot |
| Roster | form payload | `app.py:48206` | Aktif berisiko | Masih fallback Assignment lalu ONSITE |
| Roster | validator/upsert | `app.py:48306–48670` | Aktif | Tenant checks cukup baik; missing policy tidak blocker |
| Roster UI | manual/bulk/import | `templates/dashboard/admin_rosters.html` | Aktif | Work Mode dipilih melalui policy ID |
| Assignment | parser/service/list | `app.py:25232`, `services/assignment.py:243`, `app.py:26707` | Legacy aktif | Read path masih Site fallback |
| Dashboard | summary | `app.py:48017–48070` | Aktif | Menampilkan mode dan kebutuhan context |
| Dashboard JS | dynamic fields | `static/js/employee_v2.js` | Aktif parsial | Visibility bukan enforcement |
| Attendance | check-in | `app.py:4340–4560` | Aktif parsial | Hanya geofence Work Mode yang nyata |
| Attendance | check-out | `app.py:4600–4800` | Aktif cacat | Policy hilang saat reconstruct snapshot |
| Attendance | record writer | `app.py:57465–57820` | Aktif parsial | Snapshot key/ID, bukan rule flags |
| Attendance | manual/correction | `app.py:36761`, sekitar `56180` | Aktif parsial | Mengandalkan work-plan snapshot, tidak mengedit WM |
| Timesheet | tables | `app.py:32626–32720` | Tidak langsung | Source snapshot dapat membawa key secara transitif |
| Payroll | work-plan summary | `app.py:51221–51278` | Aktif parsial | ONSITE vs seluruh non-ONSITE |
| Report/Export | dedicated WM semantics | pencarian repo | Tidak ditemukan | Belum ada kontrak laporan Work Mode |
| Patrol | dedicated WM rule | pencarian repo | Tidak ditemukan | Tidak perlu dipaksakan tanpa requirement |
| Communication | dedicated WM rule | pencarian repo | Tidak ditemukan | Tidak perlu dipaksakan tanpa requirement |
| Tests | workforce baseline | `tests/test_workforce_saas_phase2_3_baseline.py` | Campuran | Coverage lama + final Shift, kontrak WM belum lengkap |

### Kondisi database aktual

| Pemeriksaan | Hasil |
|---|---|
| Work Mode policy | 5 global, 0 tenant-specific |
| Key | ONSITE, MOBILE, HYBRID, REMOTE, CLIENT_VISIT |
| Unique index tenant/key | Tidak ada |
| Foreign key master → tenant | Tidak ada |
| Employee Roster | 1 row, ONSITE, policy ID terisi |
| Assignment | 2 row, seluruhnya `default_work_mode=ONSITE`, policy ID kosong |
| Site | 3 row, seluruhnya `work_mode=office` |
| Attendance | 0 row |
| Timesheet | schema ada; tidak memiliki kolom Work Mode langsung |

Karena Attendance masih kosong, integritas snapshot historis belum dapat dibuktikan dari data aktual.

## 5. Source-of-Truth Matrix

| Keputusan | Source of truth seharusnya | Implementasi sekarang | Penilaian |
|---|---|---|---|
| Mode kerja employee pada tanggal tertentu | Roster published/locked untuk tanggal itu | Roster | Sesuai arah |
| Definisi perilaku mode | Policy version yang direferensikan/snapshot | Record master mutable | Belum deterministik |
| Pilihan mode saat membuat roster | Explicit policy tenant/global yang aktif | Explicit; bila kosong fallback Assignment/ONSITE | Tidak sesuai |
| Site/Client harian | Snapshot Roster | Roster resolver; check-in awal masih memakai active Assignment/Site | Bercabang |
| Attendance check-out | Immutable snapshot check-in | Snapshot key tanpa policy flags | Tidak lengkap |
| Default Work Mode Assignment | Tidak menjadi runtime authority | Masih schema/service/read/backfill | Domain bayangan |
| Default Work Mode Site | Tidak menjadi runtime authority | Masih schema/data/read fallback | Domain bayangan |
| Payroll category | Snapshot Attendance/Calculation yang versioned | Resolver harian dan kategori biner | Terlalu kasar |

Urutan authority yang direkomendasikan:

```text
Immutable Attendance snapshot
    > Published/locked Employee Roster snapshot
    > Active tenant/global Work Mode policy version
    > BLOCKER
```

Assignment dan Site tidak boleh berada dalam rantai fallback Work Mode.

## 6. Domain Collision Analysis

### Collision A — Roster vs Assignment

Roster dianggap owner oleh UI dan resolver, tetapi `_roster_payload_from_form()` masih mengambil `assignment.work_mode_policy_id/default_work_mode` saat pilihan kosong. Assignment service juga masih menerima dan menyimpan field tersebut. Ini membuat “hidden field” menjadi policy runtime tidak kasat mata.

### Collision B — Assignment vs Site

Bootstrap schema menjalankan backfill:

```sql
default_work_mode =
  COALESCE(default_work_mode, site.work_mode, 'ONSITE')
```

Query daftar Assignment juga menampilkan `COALESCE(a.default_work_mode, wmp.key, s.work_mode)`. Site dengan nilai `office` dinormalisasi menjadi ONSITE. Walaupun UI sudah menyembunyikan field, domain lama masih aktif.

### Collision C — master mutable vs roster locked

Lock Roster melindungi row Roster, bukan semantics policy. Mengubah flag policy setelah lock dapat mengubah validasi Attendance berikutnya karena resolver membaca master live.

### Collision D — Work Mode policy vs Attendance policy

Keduanya mempunyai konsep selfie dan GPS:

- Attendance Policy mengontrol metode `allow_gps`, `allow_qr`, dan `require_selfie`;
- Work Mode Policy mempunyai `allows_mobile_gps` dan `requires_selfie`.

Backend check-in mengutamakan Attendance Policy untuk metode/selfie dan hanya memakai Work Mode untuk geofence. Tidak ada contract kombinasi jika kedua policy berbeda.

### Collision E — operational vocabulary

Master/normalizer/test mengenal lima mode; UI hanya mengenal tiga. `MOBILE`/`HYBRID` bukan benar-benar dihapus dan dapat muncul melalui data lama/API internal.

## 7. Findings

### WM-001 — Critical — Policy Work Mode tidak masuk immutable snapshot

- Evidence: `_work_plan_contract()` hanya mengembalikan `work_mode`, tidak mengembalikan policy ID, key version, atau flags (`app.py:47903–47967`).
- Actual: Attendance menyimpan `work_mode_policy_id`, tetapi behavioral decision tetap berasal dari master live.
- Expected: snapshot menyimpan policy version dan seluruh behavioral flags yang dipakai saat event.
- Impact: historical replay, correction, checkout, audit, dan payroll tidak deterministik.
- Consumers: Attendance, Calculation, Timesheet, Payroll, Export.
- Recommendation: versioned policy + immutable policy snapshot; jangan mengubah runtime sebelum contract disetujui.

### WM-002 — Critical — Checkout memulihkan policy kosong

- Evidence: `_work_plan_from_attendance_snapshot()` menetapkan `"work_mode_policy": {}` (`app.py:57125–57173`); checkout kemudian memakai `bool(policy.get("requires_site_geofence", True))` (`app.py:4650`).
- Actual: REMOTE/CLIENT_VISIT dapat bebas geofence saat check-in tetapi diwajibkan geofence saat checkout.
- Expected: checkout memakai policy snapshot yang sama dengan check-in.
- Impact: employee tidak dapat checkout atau memperoleh hasil lokasi berbeda pada satu work instance.
- Recommendation: blocker untuk release Work Mode enforcement; perbaiki setelah snapshot contract ditetapkan.

### WM-003 — High — Behavioral flags tidak enforced penuh di backend

- Evidence: check-in/check-out hanya membaca `requires_site_geofence`; pencarian write path tidak menemukan enforcement `allows_mobile_gps`, `requires_task_context`, `requires_client_context`, atau `requires_approval`.
- Actual: JS menampilkan field context, tetapi request kosong tetap dapat diterima; `requires_selfie` Work Mode tidak menjadi syarat.
- Expected: setiap flag mempunyai owner, validator, status code, dan audit reason.
- Impact: policy UI menyesatkan dan compliance dapat dilewati.
- Recommendation: definisikan decision table Work Mode × Attendance Policy sebelum wiring.

### WM-004 — High — Resolver policy ID tidak tenant-scoped

- Evidence: `_resolve_work_mode_policy_with_conn()` query by `id` + `is_active`, tanpa tenant (`app.py:47616–47627`).
- Actual: validator Roster mencegah input lintas tenant, tetapi data legacy/corrupt/internal caller dapat melewati boundary.
- Expected: policy ID harus global atau milik tenant context.
- Impact: tenant isolation dan disclosure perilaku policy.
- Recommendation: tenant predicate wajib pada semua read/write resolver.

### WM-005 — High — Silent ONSITE fallback

- Evidence: `_normalize_work_mode_key(default="ONSITE")`, missing plan, form Roster, work-plan contract, dan snapshot reconstruction.
- Actual: null, typo, inactive, atau unknown dapat menjadi ONSITE.
- Expected: konfigurasi operasional yang tidak resolvable menjadi blocker eksplisit.
- Impact: geofence dapat diterapkan atau dilepas tanpa diketahui operator.
- Recommendation: pisahkan strict normalization untuk writes/runtime dari compatibility normalization untuk migration/report.

### WM-006 — High — Domain lama masih menulis dan membaca Work Mode

- Evidence: Assignment fields ensured/backfilled (`app.py:37454–37464`), service fields (`services/assignment.py:243–281`), list fallback (`app.py:26725–26788`), Site field (`app.py:42560`).
- Actual: UI Assignment tersembunyi, tetapi backend dan data tetap mempunyai authority terselubung.
- Expected: Roster satu-satunya owner Work Mode harian.
- Impact: operator tidak dapat menjelaskan asal nilai; migrasi dan debugging ambigu.
- Recommendation: observability → freeze writes → backfill roster bila perlu → remove read fallback → archive/drop pada tahap akhir.

### WM-007 — High — Policy mutable mengubah roster locked

- Evidence: update policy melakukan `UPDATE` in-place (`app.py:30148–30195`); Roster hanya menyimpan ID/key.
- Actual: lock roster tidak membekukan flags.
- Expected: perubahan perilaku menghasilkan policy version baru atau effective dating.
- Impact: jadwal published dapat berubah tanpa perubahan roster.
- Recommendation: policy version/effective dates dan snapshot-at-publish.

### WM-008 — High — Check-in memilih Site dari Assignment sebelum Roster

- Evidence: check-in memuat active Assignment dan Site, lalu baru resolve Roster (`app.py:4365–4410`).
- Actual: bila Assignment berubah setelah roster dibuat, geofence/timezone/site validation dapat memakai site sekarang, bukan site roster.
- Expected: setelah resolver ready, context event berasal dari resolved work plan; current Assignment hanya eligibility guard jika memang diperlukan.
- Impact: salah geofence, tenant/client/site mismatch, dan snapshot tidak konsisten.
- Recommendation: satu resolved context untuk seluruh request.

### WM-009 — Medium — Lima master key vs tiga mode operasional

- Evidence: default seed lima key (`app.py:37271`); `WORK_MODE_OPERATIONAL_KEYS` hanya tiga (`app.py:47572`).
- Actual: MOBILE/HYBRID hidup sebagai compatibility modes.
- Expected: vocabulary resmi tunggal dan lifecycle deprecation jelas.
- Impact: import lama, API internal, payroll category, dan UI dapat berbeda.
- Recommendation: tetapkan status `operational`, `legacy_read_only`, atau `retired` per key.

### WM-010 — Medium — Database tidak menjamin uniqueness tenant/key

- Evidence: `idx_work_mode_policies_tenant_key` bukan unique; uniqueness hanya diperiksa aplikasi.
- Actual: race/manual data load dapat membuat duplikat.
- Expected: unique expression/index untuk `COALESCE(tenant_id,0), key`.
- Impact: resolver `LIMIT 1` menjadi nondeterministik.
- Recommendation: audit duplicate dan constraint setelah remediation data.

### WM-011 — Medium — `requires_approval` belum punya workflow

- Evidence: field tersedia di schema/UI, tidak ada approval entity/status/link pada Attendance.
- Actual: checkbox dapat diaktifkan tanpa akibat.
- Expected: definisi apakah approval sebelum roster, sebelum attendance, atau post-attendance review.
- Impact: false sense of control.
- Recommendation: tandai unsupported/disabled sampai workflow disepakati.

### WM-012 — Medium — Payroll menghilangkan semantik mode

- Evidence: `_calculate_attendance_summary_by_work_plan_cycle()` menambah ONSITE ke `onsite_work_days`, semua mode lain ke `mobile_work_days` (`app.py:51221–51278`).
- Actual: REMOTE dan CLIENT_VISIT dianggap mobile.
- Expected: kategori eksplisit atau mapping payroll versioned.
- Impact: laporan dan komponen payroll masa depan salah interpretasi.
- Recommendation: jangan jadikan key Work Mode sebagai formula payroll tanpa rule mapping terpisah.

### WM-013 — Medium — Tenant master aktual belum terbentuk

- Evidence database: hanya lima global policies dan tidak ada tenant policy.
- Actual: tenant menerima global read-only; custom policy operasional belum dibuktikan.
- Expected: keputusan eksplisit apakah global template dapat langsung dipakai atau harus di-clone/version per tenant.
- Impact: perubahan global berisiko lintas tenant.
- Recommendation: global immutable templates; tenant policy version sebagai runtime reference.

### WM-014 — Medium — Audit policy ada, lineage penggunaan belum cukup

- Evidence: route CRUD mencatat audit event (`app.py:67555–67611`), tetapi Attendance snapshot tidak menyimpan policy version/flags.
- Actual: dapat diketahui siapa mengubah master, tetapi sulit membuktikan rule yang benar-benar digunakan event.
- Expected: decision log menyertakan policy/version dan resolution provenance.
- Impact: investigasi dispute lemah.

### WM-015 — Low — Copy UI masih menyebut default di Assignment

- Evidence: `templates/dashboard/admin_policies.html:182`.
- Actual: “Default work mode dipilih di assignment atau roster.”
- Expected: sesuai baseline R1H, Work Mode harian dipilih di Roster.
- Impact: operator dapat salah memahami ownership.

## 8. Legacy, Orphan, Mock, and Dead-Path Inventory

| Item | Klasifikasi | Bukti | Keputusan yang disarankan |
|---|---|---|---|
| `sites.work_mode` | Legacy active residue | schema, helper create/update, 3 data `office` | Freeze lalu remove dari read path |
| `assignments.default_work_mode` | Legacy active residue | schema/backfill/query/service, 2 data ONSITE | Jangan pakai untuk roster baru |
| `assignments.work_mode_policy_id` | Legacy active residue | schema/service/list | Deprecate setelah observability |
| Pending Assignment Work Mode | Legacy provisioning residue | schema/service | Hapus dari provisioning contract |
| MOBILE | Legacy compatibility | global seed, resolver, tests | Read-only selama migrasi |
| HYBRID | Legacy compatibility | global seed, resolver, tests | Read-only selama migrasi |
| `requires_approval` | Orphan capability | schema/UI tanpa workflow | Disable atau implement terpisah |
| `allows_mobile_gps` | Orphan/ambiguous rule | schema/UI tanpa enforcement | Definisikan terhadap Attendance Policy |
| `requires_task_context` | UI-only control | field tampil, backend tidak require | Backend validation diperlukan |
| `requires_client_context` | UI-only control | field tampil, backend tidak require | Backend validation diperlukan |
| `requires_selfie` Work Mode | Double-domain rule | kalah oleh Attendance Policy | Satukan decision table |
| `static/js/app.js attendanceModes` | Bukan Work Mode | display settings untuk metode presensi | Jangan dimigrasikan sebagai WM |
| `work_location_id` employment | Bukan Work Mode | organization/employment domain | Jangan disatukan |
| Assignment fallback tests | Legacy test contract | baseline test lama | Reclassify sebelum removal |
| Shift/WorkMode payroll v2 residue | Compatibility/dead path | schema/readiness lama, flag retired | Inventaris terpisah, jangan dihidupkan |

Tidak ditemukan mock API khusus Work Mode. Risiko utama bukan data demo, melainkan fallback compatibility yang masih executable.

## 9. Requirement Analysis

### Required now

- Satu source of truth harian: Roster.
- Work Mode wajib explicit untuk roster scheduled.
- Tenant-safe policy resolution.
- Immutable policy behavior untuk published/locked roster dan Attendance.
- Konsistensi check-in/check-out.
- Backend enforcement atau penghapusan/disable flag yang belum didukung.
- Reason code dan observability untuk setiap resolution/fallback/blocker.

### Possible setelah contract stabil

- Effective-dated policy versions.
- Per-tenant override dari immutable global template.
- Policy simulation sebelum publish roster.
- Operational report per Work Mode.
- Approval workflow khusus mode tertentu.

### Unsupported sekarang

- Approval Work Mode end-to-end.
- Task/client-context mandatory di backend.
- Mobile GPS permission sebagai kontrol independen.
- Historical replay policy yang identik.
- Dedicated Work Mode report/export.

### Future only

- Work Mode sebagai pemicu allowance/payroll.
- Integrasi task/project proof.
- Dynamic remote security controls.
- Patrol/Communication behavior berbasis Work Mode.

Fitur future tidak boleh dipaksakan hanya karena kolom/flag sudah ada.

## 10. Recommended Domain Contract

Ini rancangan, bukan implementasi.

### Entity

`WorkModePolicyVersion`

- `id`
- `tenant_id` nullable hanya untuk immutable global template
- `policy_key`
- `version`
- `display_name`
- behavioral flags
- `effective_from`, `effective_to`
- `status`: draft/active/retired
- `created_by`, `approved_by`, timestamps
- unique `(scope, policy_key, version)`

### Roster contract

Roster scheduled wajib menyimpan:

- `work_mode_policy_version_id`;
- `work_mode_key_snapshot`;
- `work_mode_policy_snapshot_json`;
- `resolution_provenance`;
- publish/lock metadata.

Tidak ada fallback Assignment/Site/ONSITE pada write path. Off-day perlu keputusan eksplisit apakah Work Mode tidak berlaku atau memakai sentinel non-working; jangan dipaksa ONSITE.

### Attendance contract

Attendance event mewarisi immutable snapshot Roster. Check-in dan check-out pada satu work instance memakai snapshot yang sama. Policy master yang berubah setelah publish tidak boleh mengubah event.

### Error contract

- `work_mode_missing`
- `work_mode_policy_not_found`
- `work_mode_policy_inactive`
- `work_mode_policy_tenant_mismatch`
- `work_mode_policy_not_effective`
- `work_mode_context_required`
- `work_mode_approval_required`
- `work_mode_snapshot_invalid`

Tidak ada silent ONSITE pada operational resolver.

## 11. Roster Integration

### Current

- manual, bulk, dan import menerima `work_mode_policy_id`;
- validator memeriksa policy aktif dan tenant jika ID ada;
- form tunggal masih fallback ke Assignment/ONSITE bila input kosong;
- Roster menyimpan ID + key;
- update diblokir jika locked atau sudah mempunyai Attendance snapshot;
- tidak ada policy snapshot/version pada Roster.

### Target contract

| State | Boleh ubah Work Mode? | Rule |
|---|---:|---|
| Draft roster | Ya | explicit active policy version |
| Published roster | Tidak langsung | revision/version baru |
| Locked roster | Tidak | unlock terotorisasi + audit, atau revision |
| Attendance sudah ada | Tidak | correction tidak mengubah source policy |
| Cancelled roster | Tidak untuk historical meaning | replacement roster baru |

Bulk/import harus gagal per-row dengan reason code; tidak boleh mengisi ONSITE otomatis. Import legacy MOBILE/HYBRID perlu mode migrasi eksplisit, bukan normal operational flow.

## 12. Attendance Integration Matrix

| Policy flag | UI sekarang | Backend check-in | Backend checkout | Snapshot | Status |
|---|---|---|---|---|---|
| `requires_site_geofence` | Badge/readiness | Ya, GPS only | Ya, tetapi default true jika snapshot | Tidak dibekukan | Cacat kritis |
| `allows_mobile_gps` | Badge | Tidak | Tidak | Tidak | Orphan |
| `requires_selfie` | Badge | Tidak; Attendance Policy yang dipakai | Tidak; Attendance Policy yang dipakai | Tidak | Collision |
| `requires_task_context` | Field ditampilkan | Tidak wajib | Tidak wajib | Value context disimpan | UI-only |
| `requires_client_context` | Field ditampilkan | Tidak wajib | Tidak wajib | Value context disimpan | UI-only |
| `requires_approval` | Badge | Tidak | Tidak | Tidak | Unsupported |
| Work Mode key | Ditampilkan | Disimpan | Disimpan | Ya | Parsial |
| Policy ID | Tidak utama | Disimpan pada Attendance | Tergantung reconstructed plan | Kolom, bukan contract JSON | Parsial |

QR tidak menjalankan geofence Work Mode. Ini boleh hanya bila decision table menyatakan QR sebagai trusted site proof; sekarang alasan tersebut belum menjadi kontrak Work Mode.

## 13. Downstream Consumer Matrix

| Consumer | Mengonsumsi apa | Risiko saat ini | Rekomendasi |
|---|---|---|---|
| Employee Dashboard | resolved key + live policy | UI dapat berbeda setelah policy edit | pakai published snapshot |
| Attendance readiness | live resolved plan | unknown menjadi ONSITE | strict blocker |
| Check-in | live policy + current Assignment/Site | context bercabang | satu work-instance context |
| Check-out | partial snapshot | policy kosong/default geofence | freeze/replay snapshot |
| Manual Attendance | roster/snapshot | policy ID/flags tidak lengkap | immutable source snapshot |
| Correction | event context | tidak boleh mengubah WM diam-diam | preserve original; exception workflow terpisah |
| Attendance Calculation | work-plan snapshot | menerima snapshot tidak lengkap | versioned input contract |
| Timesheet | calculation entry snapshot | Work Mode hanya transitif | expose hanya jika business need |
| Payroll | daily resolver; onsite/mobile counts | REMOTE/Visit dilabel mobile | explicit category mapping |
| Report/Export | belum ada contract khusus | inkonsistensi format/label | tambah setelah canonical contract |
| Patrol | tidak ada direct rule | coupling spekulatif | tidak perlu dihubungkan sekarang |
| Communication | tidak ada direct rule | coupling spekulatif | tidak perlu dihubungkan sekarang |

## 14. Security, Tenant Isolation, and Auditability

### Sudah baik

- route master dibatasi `_require_hr_superadmin`;
- tenant ID diambil dari user, bukan form;
- global policy tidak dapat diedit tenant;
- validator Roster memeriksa tenant Employee, Shift, Assignment, Site, Client, dan policy;
- CRUD master serta upsert Roster mempunyai audit event/before-after pada jalur utama.

### Gap

1. Resolver policy by ID tidak tenant-scoped.
2. Tidak ada FK `work_mode_policies.tenant_id` dan tidak ada unique DB constraint.
3. Tidak ada policy version/approver/effective-date.
4. Audit event perubahan master tidak mengikat event Attendance ke versi rule.
5. Synthetic fallback membuat missing/corrupt policy terlihat valid.
6. Global policy mutable oleh jalur owner/platform perlu diperiksa terpisah; tenant blast radius tinggi.
7. Read helpers yang memanggil ensure-schema melakukan commit; audit ini tidak memanggil helper tersebut, tetapi pola ini perlu dipisahkan pada desain selanjutnya.

## 15. Test Gap Matrix

Minimal 24 skenario berikut belum seluruhnya ditutup oleh test sekarang:

| # | Skenario | Expected |
|---:|---|---|
| 1 | Roster scheduled tanpa Work Mode | Reject `work_mode_missing` |
| 2 | Key tidak dikenal | Reject, bukan ONSITE |
| 3 | Policy ID tenant lain | Reject pada form, import, API, resolver |
| 4 | Policy global aktif | Dapat dipilih sesuai contract |
| 5 | Policy inactive | Roster baru reject |
| 6 | Policy dinonaktifkan setelah roster publish | Snapshot roster tetap deterministik |
| 7 | Flags policy diedit setelah roster lock | Roster lama tidak berubah |
| 8 | Duplicate tenant/key concurrent create | DB constraint reject |
| 9 | MOBILE legacy import | Hanya jalur migrasi eksplisit |
| 10 | HYBRID legacy import | Hanya jalur migrasi eksplisit |
| 11 | Assignment punya default, roster input kosong | Reject; tidak fallback |
| 12 | Site punya work_mode, roster input kosong | Reject; tidak fallback |
| 13 | Roster Site berbeda dari active Assignment Site | Satu aturan context yang eksplisit |
| 14 | REMOTE check-in GPS | Tidak geofence bila snapshot menyatakan demikian |
| 15 | REMOTE checkout hari sama | Perilaku identik dengan check-in |
| 16 | Overnight checkout hari berikutnya | Memakai snapshot work instance awal |
| 17 | CLIENT_VISIT tanpa client context | Backend reject |
| 18 | Mode task-required tanpa task context | Backend reject |
| 19 | Work Mode requires selfie, Attendance Policy optional | Decision table menghasilkan satu hasil pasti |
| 20 | Attendance Policy requires selfie, Work Mode tidak | Decision table menghasilkan satu hasil pasti |
| 21 | `allows_mobile_gps=false` dengan method GPS | Reject sesuai reason code |
| 22 | `requires_approval=true` tanpa approval | Reject/pending sesuai workflow |
| 23 | QR pada mode geofence-required | Hasil sesuai explicit QR proof rule |
| 24 | Manual Attendance tanpa roster/snapshot | Reject, tidak ONSITE |
| 25 | Correction pada event Work Mode lama | Preserve immutable Work Mode |
| 26 | Payroll REMOTE vs CLIENT_VISIT | Tidak otomatis keduanya “mobile” |
| 27 | Report tenant A | Tidak menampilkan master/roster tenant B |
| 28 | Bulk roster mixed valid/invalid modes | Atomicity/error per-row terdefinisi |
| 29 | Import policy ID valid tetapi key mismatch | Reject atau canonicalize secara audited |
| 30 | Attendance snapshot corrupt/missing flags | Blocker, bukan live-policy fallback |

Test lama yang mengharapkan Assignment fallback harus diberi label legacy dan tidak boleh menjadi acceptance contract baru.

## 16. Migration and Rollback Risk

### Risiko data

- Assignment dan Site aktual masih mempunyai nilai Work Mode.
- Roster hanya satu row; migrasi produksi lain mungkin jauh lebih besar.
- Attendance aktual kosong, sehingga tidak tersedia bukti real-world untuk format snapshot.
- MOBILE/HYBRID mungkin ada pada database tenant lain meskipun database lokal tidak menunjukkan itu.

### Prinsip migrasi

1. Tambah observability sebelum mengubah authority.
2. Inventory lintas seluruh tenant/database deployment.
3. Jangan menghapus kolom legacy sebelum read/write counter nol.
4. Snapshot policy sebelum enforcement.
5. Dual-read hanya untuk comparison, bukan silent fallback.
6. Rollback harus dapat mengembalikan resolver sebelumnya tanpa kehilangan snapshot baru.

### Rollback boundary

- schema additive lebih dahulu;
- feature flag per tenant untuk strict resolver/enforcement;
- shadow decision log membandingkan legacy dan canonical;
- no destructive migration sampai dua payroll/attendance cycles bersih;
- archive mapping legacy key dan source row.

## 17. Recommended Roadmap

### WORKMODE-R0 — Contract Freeze and Observability

- [x] **Fase WORKMODE-R0 selesai**
- [x] Vocabulary operasional resmi ditetapkan.
- [x] Status MOBILE dan HYBRID ditetapkan sebagai legacy read-only.
- [x] Authority harian Roster disahkan.
- [x] Decision table Work Mode × Attendance Policy disahkan.
- [x] Counter fallback Assignment, Site, synthetic policy, dan ONSITE tersedia.
- [x] Inventory global dan per tenant tersedia.
- [x] Reason code dan snapshot field wajib terdokumentasi.
- [x] Characterization tests tersedia.
- [x] Readiness report dapat dijalankan.

- Objective: menyepakati vocabulary, authority, dan reason code.
- Scope: logging resolver, inventory legacy, decision matrix.
- Dependencies: baseline Shift-R1H.
- Data: read-only counters dan discrepancy report.
- Runtime: tidak mengubah keputusan.
- Tests: characterization current behavior.
- Acceptance: seluruh asal Work Mode dapat diukur per tenant.
- Rollback: hapus/disable logging.
- Out of scope: enforcement dan schema destructive.

Completion evidence:

- contract: `docs/90-ARCHIVE/legacy-documentation/work-mode/WORK_MODE_R0_CONTRACT.md`;
- command: `flask --app app:create_app work-mode-readiness-report --json-output`;
- characterization: `tests/test_work_mode_r0_observability.py`;
- validation R0: 5 test lulus;
- hasil database aktual: `ready_for_r1=true`, `blocker_count=0`, `warning_count=1`;
- inventory aktual: 2 Assignment dan 3 Site masih membawa legacy Work Mode;
- warning yang tersisa memang target roadmap berikutnya: runtime snapshot belum menyimpan policy version/flags.
- regression lama bertema Shift/Work Mode masih memiliki 11 kegagalan karena mengharapkan schema/behavior yang sudah dipensiunkan oleh Shift-R1H (antara lain `assignments.shift_id`, `site_shift_availability`, dan Payroll V2 lama); test tersebut harus direklasifikasi, bukan menghidupkan kembali domain lama.

### WORKMODE-R1 — Tenant-Safe Strict Resolution

- [x] **Fase WORKMODE-R1 selesai**
- [x] Strict resolver tersedia di balik feature flag global dan allowlist tenant.
- [x] Policy ID hanya menerima global policy atau policy tenant yang sesuai.
- [x] Missing, unknown, inactive, dan tenant mismatch menghasilkan reason code.
- [x] Shadow comparison legacy vs strict tersedia.
- [x] Test tenant isolation dan strict resolution lulus.

- Objective: menutup cross-tenant dan silent unknown.
- Scope: strict resolver baru di balik flag.
- Dependencies: R0.
- Data: tidak destructive.
- Runtime: shadow compare sebelum cutover.
- Tests: tenant, inactive, missing, unknown.
- Acceptance: tidak ada silent ONSITE pada flagged tenant.
- Rollback: flag ke legacy resolver.
- Out of scope: policy versioning.

Completion evidence:

- contract/runbook: `docs/90-ARCHIVE/legacy-documentation/work-mode/WORK_MODE_R1_STRICT_RESOLUTION.md`;
- strict resolver: `_resolve_work_mode_policy_strict_with_conn`;
- global flag: `WORK_MODE_STRICT_RESOLUTION_ENABLED`;
- tenant rollout flag: `WORK_MODE_STRICT_RESOLUTION_TENANT_IDS`;
- readiness command: `flask --app app:create_app work-mode-strict-readiness-report --json-output`;
- database aktual: 1 comparison, 1 match, 0 mismatch, `ready_for_cutover=true`;
- default flag tetap OFF sehingga tidak ada perubahan keputusan runtime sebelum tenant cutover;
- regression R0–R1: 10 test lulus.
- regression Shift-R1D/R1E: 15 test lulus; Assignment tetap bukan fallback runtime dan kompatibilitas Attendance tetap terjaga.

### WORKMODE-R2 — Versioned Policy Contract

- [x] **Fase WORKMODE-R2 selesai**
- [x] Entity/version contract tersedia.
- [x] Unique constraint scope + key + version tersedia.
- [x] Global policies dimigrasikan menjadi immutable version 1.
- [x] Perubahan behavioral policy membuat versi baru.
- [x] Effective-date dan lifecycle policy diuji.

- Objective: membuat policy behavior immutable/effective-dated.
- Scope: entity version dan global template rules.
- Dependencies: R0–R1.
- Data: clone five global policies ke version 1.
- Runtime: legacy read adapter.
- Tests: version/effective date/uniqueness.
- Acceptance: update behavior membuat versi baru.
- Rollback: adapter membaca record lama.
- Out of scope: Attendance enforcement.

Completion evidence:

- contract: `docs/90-ARCHIVE/legacy-documentation/work-mode/WORK_MODE_R2_VERSIONED_POLICY.md`;
- schema additive: `work_mode_policy_versions` dan `work_mode_policies.current_version_id`;
- current projection dipertahankan untuk kompatibilitas;
- strict resolver membaca active/effective policy version;
- readiness command: `flask --app app:create_app work-mode-version-readiness-report --json-output`;
- database aktual: 5 policy, 5 version, 0 blocker, `ready_for_r3=true`;
- regression R0–R2: 15 test lulus;
- regression Shift-R1D/R1E: 15 test lulus.

### WORKMODE-R3 — Roster Snapshot Ownership

- [x] **Fase WORKMODE-R3 selesai**
- [x] Roster menyimpan policy-version ID.
- [x] Roster menyimpan immutable Work Mode Policy snapshot.
- [x] Manual roster mewajibkan Work Mode explicit.
- [x] Bulk roster mewajibkan Work Mode explicit.
- [x] Import roster tidak menjalankan silent fallback.
- [x] Publish dan lock mempertahankan snapshot yang sama.
- [x] Assignment/Site tidak lagi mengisi Work Mode roster baru.

- Objective: Roster explicit dan deterministic.
- Scope: policy-version ID + snapshot; manual/bulk/import.
- Dependencies: R2.
- Data: backfill roster yang valid dengan provenance.
- Runtime: strict write di balik flag.
- Tests: draft/publish/lock/import.
- Acceptance: scheduled roster tidak bisa tanpa Work Mode.
- Rollback: read old ID/key, pertahankan kolom baru.
- Out of scope: menghapus Assignment/Site columns.

Completion evidence:

- contract: `docs/90-ARCHIVE/legacy-documentation/work-mode/WORK_MODE_R3_ROSTER_SNAPSHOT.md`;
- schema additive pada `employee_rosters`;
- resolver Daily Work Plan membaca immutable Roster snapshot;
- manual/bulk/import menolak Work Mode kosong;
- copy mempertahankan policy version source;
- lock memvalidasi dan mempertahankan snapshot;
- readiness command: `flask --app app:create_app work-mode-roster-readiness-report --json-output`;
- database aktual: 1 Roster, 0 blocker, `ready_for_r4=true`;
- regression R0–R3: 20 test lulus;
- regression Shift-R1D/R1E: 15 test lulus;
- regression fixture canonical R1B/Attendance Stage 5 diselaraskan dengan explicit Work Mode contract.

### WORKMODE-R4 — Attendance Work-Instance Snapshot

- [x] **Fase WORKMODE-R4 selesai**
- [x] Attendance menyimpan policy version dan behavioral flags.
- [x] Check-in memakai resolved Roster snapshot.
- [x] Checkout memakai snapshot work instance yang sama.
- [x] Overnight checkout memakai snapshot tanggal kerja awal.
- [x] Manual Attendance memakai immutable snapshot.
- [x] Correction mempertahankan Work Mode historis.
- [x] Perubahan master setelah check-in tidak memengaruhi checkout.

- Objective: check-in/check-out memakai snapshot identik.
- Scope: snapshot flags/version, overnight replay.
- Dependencies: R3.
- Data: additive JSON/version columns bila diperlukan.
- Runtime: new snapshot reader/writer behind flag.
- Tests: onsite/remote/visit, overnight, correction/manual.
- Acceptance: policy edit tidak mengubah open work instance.
- Rollback: legacy event reader.
- Out of scope: approval.

Completion evidence:

- contract: `docs/90-ARCHIVE/legacy-documentation/work-mode/WORK_MODE_R4_ATTENDANCE_SNAPSHOT.md`;
- schema additive pada `attendance`;
- writer canonical, Manual Attendance, dan Correction membawa immutable
  Work Mode policy version snapshot;
- checkout dan overnight memakai snapshot work instance awal;
- invalid legacy snapshot tidak melakukan silent ONSITE fallback;
- readiness command:
  `flask --app app:create_app work-mode-attendance-readiness-report --json-output`;
- regression R0–R4 serta Shift/Attendance: 63 test lulus.

### WORKMODE-R5 — Enforcement Decision Table

- [x] **Fase WORKMODE-R5 selesai**
- [x] `requires_site_geofence` enforced sesuai decision table.
- [x] `allows_mobile_gps` enforced atau resmi dihapus.
- [x] `requires_selfie` konsisten dengan Attendance Policy.
- [x] `requires_task_context` divalidasi backend.
- [x] `requires_client_context` divalidasi backend.
- [x] QR pada mode geofence mempunyai rule eksplisit.
- [x] UI readiness dan backend validator konsisten.
- [x] Semua rejection menghasilkan reason code dan audit event.

- Objective: mengaktifkan rule backend yang tidak ambigu.
- Scope: geofence, mobile GPS, selfie, task, client; kombinasi Attendance Policy.
- Dependencies: R4.
- Data: decision/audit reason.
- Runtime: staged per flag/per tenant.
- Tests: matrix positif/negatif lengkap.
- Acceptance: UI dan backend menghasilkan requirement sama.
- Rollback: observe-only mode.
- Out of scope: payroll allowance.

Completion evidence:

- contract:
  `docs/90-ARCHIVE/legacy-documentation/work-mode/WORK_MODE_R5_ENFORCEMENT_DECISION_TABLE.md`;
- readiness UI, check-in, dan checkout memakai
  `_work_mode_attendance_decision`;
- QR site-scoped menjadi pengganti GPS untuk mode geofence;
- effective selfie requirement adalah Work Mode OR Attendance Policy;
- rejection membawa reason code dan audit event `WORK_MODE_REJECTED`;
- readiness command:
  `flask --app app:create_app work-mode-enforcement-readiness-report --json-output`;
- database aktual: 5 policy, 0 blocker, 0 warning, `ready_for_r6=true`;
- regresi gabungan R0–R5 dan Shift/Attendance: 73 test lulus.

### WORKMODE-R6 — Approval Capability Decision

- [x] **Fase WORKMODE-R6 selesai**
- [x] Keputusan retire `requires_approval` disahkan.
- [x] Checkbox/field tidak ditampilkan karena capability belum didukung.
- [x] Jalur implement requester/approver/RBAC/SLA dinyatakan tidak berlaku
  untuk keputusan retire.
- [x] Roster/Attendance tidak membuat status approval semu.
- [x] Regression retirement dan readiness approval lulus.

- Objective: implement workflow nyata atau retire flag.
- Scope: approval entity/state/SLA, atau hide+disable.
- Dependencies: R5 dan workflow architecture.
- Data: approval linkage jika dipilih.
- Runtime: explicit pending/block.
- Tests: requester/approver/RBAC/SLA.
- Acceptance: tidak ada checkbox tanpa akibat.
- Rollback: disable capability.
- Out of scope: generic movement approval reuse tanpa analisis.

Completion evidence:

- decision record:
  `docs/90-ARCHIVE/legacy-documentation/work-mode/WORK_MODE_R6_APPROVAL_CAPABILITY_DECISION.md`;
- capability constant disabled dan backend menolak write
  `requires_approval=1`;
- checkbox serta status approval dihapus dari Work Mode Setup;
- migration retirement membuat versi baru tanpa mengubah snapshot historis;
- generic Movement approval tidak digunakan lintas-domain;
- readiness command:
  `flask --app app:create_app work-mode-approval-readiness-report --json-output`;
- database aktual: 0 policy perlu dimigrasikan, 0 blocker,
  `ready_for_r7=true`;
- regresi gabungan R0–R6 dan Shift/Attendance: 77 test lulus.

### WORKMODE-R7 — Legacy Assignment/Site Retirement

- [x] **Fase WORKMODE-R7 selesai**
- [x] Counter legacy read/write mencapai nol.
- [x] Assignment berhenti menulis Work Mode.
- [x] Pending Assignment berhenti membawa Work Mode.
- [x] Site berhenti menulis Work Mode.
- [x] Semua read fallback Assignment/Site dihapus.
- [x] Data legacy diarsipkan dengan provenance.
- [x] Compatibility adapter dan rollback sudah diuji.

- Objective: menghapus dual authority.
- Scope: stop writes, stop reads, archive columns.
- Dependencies: R0 counters nol; R3 stable.
- Data: provenance report dan backup mapping.
- Runtime: no Assignment/Site fallback.
- Tests: assignment/site changes tidak mengubah Work Mode.
- Acceptance: zero runtime references kecuali migration adapter.
- Rollback: compatibility view/adapter.
- Out of scope: organization ownership changes.

Completion evidence:

- contract:
  `docs/90-ARCHIVE/legacy-documentation/work-mode/WORK_MODE_R7_LEGACY_AUTHORITY_RETIREMENT.md`;
- Assignment service dan Site writer tidak menyimpan Work Mode;
- runtime listing/context tidak membaca Work Mode Assignment/Site;
- Payroll readiness membaca immutable Roster snapshot;
- archive table `work_mode_legacy_archives` dengan provenance `WORKMODE-R7`;
- readiness command:
  `flask --app app:create_app work-mode-legacy-readiness-report --json-output`;
- database aktual: 5 archive, 0 legacy row, 0 blocker,
  `ready_for_r8=true`;
- scoped regression Work Mode/Shift/Attendance/Movement/Rehire: 92 test lulus.

### WORKMODE-R8 — Downstream Semantics

- [x] **Fase WORKMODE-R8 selesai**
- [x] Attendance Calculation memakai canonical snapshot.
- [x] Timesheet mempertahankan canonical source snapshot.
- [x] Payroll tidak menyatukan seluruh non-ONSITE sebagai mobile.
- [x] Report menampilkan vocabulary Work Mode yang konsisten.
- [x] Export memakai key/label/version yang konsisten.
- [x] Shadow totals lama vs baru direkonsiliasi.
- [x] Regression downstream lulus.

- Objective: konsumsi konsisten di Calculation, Timesheet, Payroll, Report/Export.
- Scope: versioned category mapping dan output contract.
- Dependencies: R4–R5.
- Data: derived fields, bukan rewrite sejarah.
- Runtime: shadow totals.
- Tests: remote/visit/onsite reporting and payroll.
- Acceptance: tidak ada label “mobile” ambigu.
- Rollback: previous report mapping.
- Out of scope: formula benefit baru.

Completion evidence:

- kontrak downstream versioned `work_mode_downstream.v1` mempertahankan
  `key`, `label`, `category`, policy ID, dan policy version ID;
- Calculation menanam kontrak tersebut pada result dan immutable Work Plan
  snapshot serta memasukkannya ke pemeriksaan fingerprint;
- Timesheet entry memiliki kolom additive Work Mode dan CSV mengekspor
  key/label/category/policy/version secara eksplisit;
- kategori Payroll resmi memisahkan `onsite`, `remote`, `client_visit`,
  `legacy_mobile`, `legacy_hybrid`, dan `unknown`;
- counter `mobile_work_days` lama tidak lagi menjadi vocabulary resmi dan
  hanya dipertahankan di `legacy_shadow`, dengan `totals_match` untuk
  rekonsiliasi;
- Attendance Forensic report/export memakai vocabulary yang sama;
- missing snapshot menghasilkan `unknown`, bukan silent fallback ONSITE;
- readiness command:
  `flask --app app:create_app work-mode-downstream-readiness-report --json-output`;
- database aktual: 0 blocker, 0 warning, `ready_for_r9=true`;
- regression Work Mode R0–R8: 48 test lulus.

### WORKMODE-R9 — Operational UI and Readiness

- [x] **Fase WORKMODE-R9 selesai**
- [x] UI menampilkan source dan policy version.
- [x] UI tidak menyebut Assignment sebagai pemilik Work Mode.
- [x] Publish readiness menampilkan blocker Work Mode.
- [x] Error UI memakai reason code yang dapat ditindaklanjuti.
- [x] RBAC, accessibility, mobile, dan empty/error state diuji.

- Objective: operator memahami source, snapshot, dan blockers.
- Scope: UI provenance, publish readiness, error reason.
- Dependencies: R1–R8.
- Data: none.
- Runtime: UI/API response only.
- Tests: role/accessibility/mobile/error state.
- Acceptance: tidak ada hidden fallback/copy Assignment.
- Rollback: old UI.
- Out of scope: redesign seluruh HR Management.

Completion evidence:

- Work Mode Setup menjelaskan Roster Employee sebagai daily authority dan
  menampilkan source master, version number, serta version ID;
- daftar Roster menampilkan provenance `Roster · source · version · ID`;
- copy lama yang menyebut Assignment/Site sebagai pemilik Work Mode telah
  dihapus dari Work Mode Setup dan Attendance site selector;
- tab Lock mempunyai scoped Publish Readiness, empty state, reason code,
  pesan masalah, tindakan operator, dan tombol disabled saat blocked;
- backend Lock menjalankan readiness yang sama sehingga request bypass UI
  tetap ditolak;
- Employee Attendance menampilkan reason code, source Roster, dan policy
  version dalam readiness chips;
- akses Roster tetap memakai guard admin/client-admin dan scope site client;
- tabel blocker memakai table wrapper responsive, status memakai
  `aria-live`, tombol disabled memakai `aria-disabled`, serta empty/success
  state eksplisit;
- readiness command:
  `flask --app app:create_app work-mode-operational-ui-readiness-report --json-output`;
- database aktual: 0 blocker, 0 warning, `ready_for_r10=true`;
- regression Work Mode R0–R9: 51 test lulus;
- regression terkait Shift/UI: 6 test lulus; 1 test R1G lama tetap gagal
  karena fixture membuat Roster tanpa Work Mode eksplisit, perilaku yang
  memang sudah dilarang sejak WORKMODE-R3.

### WORKMODE-R10 — Cutover and Decommission

- [ ] **Fase WORKMODE-R10 selesai**
- [ ] Readiness checker tidak mempunyai blocker.
- [ ] Minimal dua siklus Attendance/Payroll bersih.
- [x] Restore dan rollback drill lulus.
- [ ] Tenant rollout selesai dan termonitor.
- [x] Constraint final diterapkan.
- [x] Legacy feature flags dan adapter dinonaktifkan.
- [x] Kolom legacy hanya dihapus setelah backup dan approval.

- Objective: menjadikan contract baru default.
- Scope: tenant rollout, monitoring, cleanup akhir.
- Dependencies: dua siklus operasional bersih.
- Data: constraint final; drop hanya dengan backup/approval.
- Runtime: remove legacy flags setelah stabilization.
- Tests: regression end-to-end dan restore drill.
- Acceptance: readiness checker zero blocker; rollback drill lulus.
- Rollback: release/version rollback dan restored compatibility adapter.
- Out of scope: fitur Work Mode baru.

Implementation checkpoint:

- strict resolver sekarang menjadi satu-satunya runtime path; flag
  `WORK_MODE_STRICT_RESOLUTION_ENABLED` dan tenant allowlist tidak lagi dapat
  mengaktifkan jalur legacy;
- resolver legacy tidak dipanggil runtime dan shadow comparison dihentikan;
- tabel evidence additive `work_mode_cutover_cycles` dan
  `work_mode_cutover_drills` tersedia;
- cycle hanya berstatus `clean` jika mempunyai Attendance Calculation dan
  Payroll canonical nyata, tanpa snapshot invalid atau source payroll legacy;
- trigger final mencegah Roster published/locked tanpa policy ID, version ID,
  snapshot, atau key operasional;
- rollback drill in-memory lulus terhadap 5 archive dan tidak menulis kembali
  kolom legacy runtime;
- arsip legacy tetap read-only untuk disaster recovery;
- readiness command:
  `flask --app app:create_app work-mode-cutover-readiness-report --json-output`;
- rekam cycle:
  `flask --app app:create_app work-mode-cutover-readiness-report --tenant-id ID --record-cycle YYYY-MM --json-output`;
- ulang rollback drill:
  `flask --app app:create_app work-mode-cutover-readiness-report --run-rollback-drill --json-output`;
- status aktual: 4 blocker `two_clean_cycles_required`, masing-masing pada
  tenant 1, 15, 16, dan 17; seluruhnya masih 0/2 cycle;
- destructive drop tidak dilakukan karena belum ada backup terverifikasi,
  approval eksplisit, dan dua cycle bersih;
- implementasi kode R10 selesai, tetapi fase operasional sengaja belum ditandai
  selesai sampai evidence nyata memenuhi acceptance gate.

## 18. First Phase Recommendation

Mulai hanya dari **WORKMODE-R0 — Contract Freeze and Observability**.

Urutan pekerjaan yang direkomendasikan untuk fase pertama:

- [x] Tetapkan tiga mode operasional resmi dan status MOBILE/HYBRID.
- [x] Tetapkan bahwa Roster adalah satu-satunya authority harian.
- [x] Tulis decision table Work Mode × Attendance Policy.
- [x] Ukur seluruh fallback dari Assignment, Site, synthetic policy, dan ONSITE.
- [x] Inventaris data lintas tenant untuk key, duplicate policy, missing policy, dan mismatch.
- [x] Dokumentasikan reason code serta snapshot fields yang wajib.
- [x] Tambah characterization tests tanpa mengubah keputusan runtime.
- [x] Hasilkan readiness report sebelum R1.

**Jangan langsung menghapus kolom Assignment/Site dan jangan langsung mengaktifkan enforcement.** Temuan WM-002 perlu diperlakukan sebagai blocker desain untuk fase snapshot Attendance, tetapi perbaikannya harus masuk R4 setelah contract R0–R3 stabil.

Audit berhenti di sini. Tidak ada schema, data, API, UI, runtime, atau test yang diubah.
