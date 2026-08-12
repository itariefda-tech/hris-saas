---
title: "Shift Management Current State Audit"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/shift-work-mode.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Shift Management Current State Audit

## Current Decision — Shift Grace Single Authority

Status: implemented on 24 July 2026.

- `shifts.grace_minutes` adalah satu-satunya source of truth toleransi
  keterlambatan.
- Attendance Policy tidak lagi menerima atau menulis `grace_minutes` dan
  `late_threshold_minutes`, termasuk melalui dashboard Client.
- Work Plan contract selalu mengambil grace dari immutable Shift/Roster
  snapshot dan menetapkan `allowed_late_minutes = grace_minutes`.
- Calculation compatibility `_late_cutoff_minutes_for_assignment` hanya
  memakai `shift_grace_minutes`.
- Nilai Attendance Policy lama diarsipkan ke
  `attendance_policy_legacy_time_rules` dengan provenance
  `SHIFT_GRACE_SINGLE_AUTHORITY`, lalu kolom runtime dikosongkan.
- Kolom lama belum di-drop agar rollback/audit tetap tersedia, tetapi tidak
  lagi menjadi writer atau reader operasional.
- Planning toleransi per Site belum diimplementasikan. Jika kelak dibuat,
  desainnya harus menjadi override Shift yang eksplisit dan versioned, bukan
  mengaktifkan kembali Attendance Policy grace secara tersembunyi.

## 1. Executive Summary

Audit ini menyimpulkan bahwa Shift Management berstatus **PARTIALLY COMPLETE**.

Shift bukan sekadar CRUD. Master Shift sudah dipakai oleh Site Shift Availability, Assignment, Roster, Work Plan resolver, Attendance snapshot, Employee Portal, sebagian Attendance Calculation, dan kandidat Payroll V2. Akan tetapi, rantai end-to-end belum dapat dinyatakan selesai karena:

- resolver aktual hanya memiliki prioritas `Roster -> Assignment -> missing`; Site default belum menjadi fallback runtime;
- Shift malam belum mempunyai business-date handling yang aman pada writer Attendance;
- Manual Attendance tidak menyimpan snapshot Shift;
- Attendance Calculation masih menghitung ulang Work Plan dari master live, bukan selalu dari snapshot event;
- Attendance Policy dan Shift sama-sama menyimpan grace/minimum-duration-like rules sehingga terdapat duplicate source of truth;
- engine laporan/payroll legacy dan engine Work Plan masih hidup berdampingan;
- overtime belum dihitung dari batas akhir Shift;
- Timesheet canonical belum tersedia;
- create/update Shift belum memiliki uniqueness, reference-safe history, dan tenant-isolation yang lengkap;
- data produksi saat audit memiliki satu Shift tenant yang belum digunakan oleh Assignment, Site, Policy, Roster, maupun Attendance.

Kesimpulan klasifikasi:

| Area | Status |
|---|---|
| Shift Master CRUD | PARTIAL |
| Assignment connection | CONNECTED |
| Site connection | PARTIALLY CONNECTED |
| Roster/Scheduling | CONNECTED |
| Attendance Policy | PARTIALLY CONNECTED / DUPLICATE |
| Attendance self-service snapshot | CONNECTED |
| Shift malam / business date | BROKEN |
| Manual Attendance | PARTIALLY CONNECTED |
| Attendance Correction | PARTIALLY CONNECTED |
| Attendance Calculation | PARTIAL / DUPLICATE |
| Timesheet | MISSING |
| Overtime | NOT CONNECTED |
| Payroll | PARTIALLY CONNECTED |
| Reports | PARTIALLY CONNECTED |
| Billing | NOT CONNECTED |

**Keputusan SHIFT-0:** jangan membuat resolver baru. Hardening harus dilakukan pada resolver canonical existing `_resolve_employee_work_plan_with_conn`.

**Tepat satu fase yang direkomendasikan berikutnya:** **Phase SHIFT-1 — Shift Master Hardening**. SHIFT-2 belum digabung karena isolation, uniqueness, validation, dan historical-change rules pada master belum cukup matang.

### Update setelah SHIFT-1

Phase SHIFT-1 selesai pada 2026-07-19. Master Shift sekarang memiliki tenant ownership check pada update, unique code per tenant/global scope, validation terpusat, active-only operational selector, actor tracking, serta reference-safe delete. Status keseluruhan Shift tetap **PARTIALLY COMPLETE** karena resolver/policy/Attendance/Timesheet/Payroll berada pada fase berikutnya.

Phase SHIFT-2 selesai pada 2026-07-19. AssignmentService sekarang menjadi enforcement owner untuk kecocokan Shift, Site, tenant, status aktif, availability, tanggal, dan overlap Assignment. Default Shift Site disalin secara eksplisit ke `assignments.shift_id` saat Assignment aktif dibuat tanpa Shift; tidak ada fallback Site tersembunyi pada resolver.

---

## 2. Scope dan Metode Audit

Scope hanya `Shift Management`. Perubahan terminologi Tenant/Account tidak dilanjutkan.

Metode:

1. menelusuri UI create/list/edit/delete Shift;
2. menelusuri route, validation, helper, query, dan schema SQLite;
3. menelusuri seluruh referensi `shift_id`, snapshot jadwal, roster, attendance policy, calculation, payroll, report, portal, dan background sync;
4. menjalankan diagnostic query terhadap `presensi.db`;
5. menjalankan test terarah tanpa mengubah runtime;
6. membandingkan implementasi aktual dengan boundary domain pada brief.

File utama yang diaudit:

- `app.py`
- `services/assignment.py`
- `templates/dashboard/admin_policies.html`
- `templates/dashboard/admin_assignments.html`
- `templates/dashboard/admin_rosters.html`
- `templates/organization/locations/index.html`
- test Work Plan, Attendance Calculation, Attendance Writer, downstream, parity, dan baseline Shift.

Tidak ada perubahan schema, data, route, business rule, atau runtime pada SHIFT-0.

---

## 3. Current Shift Architecture

Arsitektur runtime aktual:

```text
Shift Master (shifts)
  ├─ Site availability (site_shift_availability)
  ├─ Assignment default (assignments.shift_id)
  ├─ Roster override (employee_rosters.shift_id)
  ├─ Attendance Policy selector (attendance_policies.shift_id)
  ├─ Communication/Patrol supporting scope
  └─ Work Plan resolver
       ├─ Roster pada tanggal
       └─ Assignment aktif pada tanggal
            ↓
       Attendance readiness/writer
            ↓
       attendance scheduled snapshot
            ↓
       legacy calculation OR Work Plan calculation/dry-run
            ↓
       Payroll baseline OR Payroll V2 flag
```

Canonical resolver existing:

- `app.py:41238` — `_resolve_employee_work_plan_with_conn`
- wrapper: `app.py:41503` — `_resolve_employee_work_plan`
- contract: `app.py:41434` — `_work_plan_contract`

Tidak ditemukan model ORM khusus. Repository utama masih berupa helper/query dalam monolith `app.py`, sedangkan Assignment memiliki service di `services/assignment.py`.

---

## 4. Tabel, Model, dan Schema Existing

### 4.1 `shifts`

Field aktual:

| Field | Ada | Catatan |
|---|---:|---|
| id | Ya | Primary key |
| tenant_id | Ya | Nullable untuk global |
| code | Ya | Auto-derived dari name |
| name | Ya | NOT NULL |
| description | Tidak | MISSING |
| start_time | Ya | TEXT HH:MM |
| end_time | Ya | TEXT HH:MM |
| break_start/end | Tidak | MISSING |
| break_duration_minutes | Tidak | MISSING |
| work_duration_minutes | Tidak | Dihitung/di-policy pada jalur lain |
| grace_in/out | Tidak | Hanya `grace_minutes` |
| grace_minutes | Ya | Duplicate dengan Attendance Policy |
| minimum_work_minutes | Ya | Default 0/off |
| maximum_work_minutes | Tidak | MISSING |
| cross_midnight | Ya | Bernama `is_overnight` |
| timezone | Tidak | Mengikuti Site/default Asia/Jakarta |
| effective_from/to | Tidak | MISSING |
| is_active | Ya | Ada, tetapi resolver tidak memfilter langsung |
| is_off_day | Ya | Ada |
| site_id/client_id/policy_id | Tidak | Scope melalui tabel relasi/policy |
| rules_json | Ya | Legacy, tidak menjadi contract canonical |
| created_at/updated_at | Ya | Ada |
| created_by/updated_by | Ya | Kolom ada, helper Shift tidak mengisinya |
| soft delete | Tidak | Delete fisik |

Index aktual hanya:

```text
idx_shifts_tenant_active(COALESCE(tenant_id, 0), is_active)
```

Tidak ada unique constraint `(tenant scope, code)`.

### 4.2 Tabel relasi utama

| Tabel | Peran | FK Shift |
|---|---|---|
| `assignments` | Default Shift employee deployment | RESTRICT |
| `pending_employee_assignments` | Pending assignment | SET NULL |
| `site_shift_availability` | Daftar/default Shift per Site | CASCADE |
| `employee_rosters` | Shift aktual per employee/date | SET NULL |
| `attendance_policies` | Policy scoped Site/Client/Shift | RESTRICT |
| `attendance` | Event legacy + scheduled snapshot | Kolom snapshot, bukan declared FK |
| `chat_rooms` | Communication room by Shift | Supporting |
| `patrol_routes`, `patrol_tours` | Patrol scope by Shift | Supporting |

Koneksi aplikasi menjalankan `PRAGMA foreign_keys = ON` di `app.py:14143`. Diagnostic CLI mentah menunjukkan default SQLite client `foreign_keys=0`, sehingga semua utility/script yang membuka DB tanpa `_db_connect()` berisiko tidak menegakkan FK.

---

## 5. Route, API, dan UI Existing

### Shift UI

- `templates/dashboard/admin_policies.html:71-174`
- create form, table, edit modal, delete action tersedia;
- hanya `hr_superadmin` yang melihat Shift Setup;
- code ditampilkan disabled dan dibuat otomatis dari nama;
- master global read-only;
- inactive/off-day/overnight tampil sebagai badge.

### Route

| Method | Route | Handler |
|---|---|---|
| POST | `/settings/shift-workmode/shifts/create` | `settings_shift_master_create` |
| POST | `/settings/shift-workmode/shifts/<id>/update` | `settings_shift_master_update` |
| POST | `/settings/shift-workmode/shifts/<id>/delete` | `settings_shift_master_delete` |

Semua route memakai `_require_hr_superadmin`.

Tidak ditemukan REST API Shift khusus untuk integrasi eksternal. Konsumen saat ini menggunakan server-rendered form/helper internal.

---

## 6. Create, Update, dan Delete Flow

### Create

```text
admin_policies.html
  -> settings_shift_master_create
  -> _shift_payload_from_form
  -> _create_shift
  -> INSERT shifts
  -> audit event CREATE
  -> redirect Shift Setup
```

### Update

```text
edit modal
  -> settings_shift_master_update
  -> _shift_payload_from_form
  -> _update_shift
  -> UPDATE shifts by id
  -> audit event UPDATE
```

### Delete

```text
table action
  -> settings_shift_master_delete
  -> tenant-owned precheck
  -> _delete_shift
  -> DELETE shifts
  -> FK IntegrityError => user diminta nonaktifkan
  -> audit event DELETE
```

### Validation findings

| Rule | Status | Finding |
|---|---|---|
| code wajib | PARTIAL | Code selalu dibuat dari name, bukan input |
| code unik per tenant | COMPLETE (SHIFT-1) | Precheck dan unique expression index |
| name wajib | COMPLETE | Divalidasi |
| start/end valid | COMPLETE (SHIFT-1) | Format wajib valid; start=end ditolak |
| invalid negative minutes | COMPLETE (SHIFT-1) | Nilai negatif ditolak |
| break valid | NOT APPLICABLE CURRENT SCHEMA | Break belum ada |
| timezone valid | MISSING | Shift tidak punya timezone |
| effective dates | MISSING | Field belum ada |
| inactive tidak dapat di-assign | COMPLETE (SHIFT-1) | Master tetap terlihat; selector operasional active-only |
| delete referenced | COMPLETE (SHIFT-1) | Semua tabel dengan `shift_id`/snapshot/default diperiksa sebelum delete |
| overnight duration | COMPLETE pada master | Flag diturunkan dari jam dan minimum/grace divalidasi terhadap durasi |
| historical update protection | MISSING | Master dapat diubah in-place tanpa version/effective date |
| tenant isolation update | COMPLETE (SHIFT-1) | Owner row wajib cocok dengan tenant aktif |
| tenant isolation delete | COMPLETE | `_delete_shift` membandingkan tenant |

Temuan S0 lintas tenant di atas ditutup pada SHIFT-1 dan dilindungi helper-level serta route-level regression test.

---

## 7. Shift Consumer Inventory

Status vocabulary mengikuti brief: CONNECTED, PARTIALLY CONNECTED, NOT CONNECTED, NOT APPLICABLE, DUPLICATE SOURCE, HARDCODED, BROKEN, UNKNOWN.

### Shift Consumer Matrix

| Consumer | Reads Shift? | How Resolved | Source Field/Table | Effective Date Aware | Snapshot Aware | Status | Gap |
|---|---:|---|---|---:|---:|---|---|
| Assignment | Ya | Explicit Shift atau default Site yang dimaterialisasi | `assignments.shift_id` | Ya, via assignment period | Tidak | CONNECTED / HARDENED | Nullable legacy tetap explicit unresolved |
| Site | Ya | Availability dan default materialization saat Assignment create/update | `site_shift_availability` | Tidak | Tidak | CONNECTED | Bukan runtime fallback; perubahan mapping tidak mengubah Assignment existing |
| Attendance Policy | Ya | Site lalu single-site Client, exact Shift menang | `attendance_policies.shift_id` | Ya | Policy snapshot pada Attendance | PARTIALLY CONNECTED / DUPLICATE | Grace ada pada Shift dan Policy; Work Plan calculation tidak memakai policy secara konsisten |
| Attendance Check-in | Ya | Work Plan roster lalu assignment | `attendance.scheduled_*`, `work_plan_snapshot` | Ya | Ya | CONNECTED | Menggunakan server date, bukan business date |
| Attendance Check-out | Ya | Resolver berdasarkan tanggal server saat event | Sama | Ya secara calendar date | Ya | BROKEN untuk overnight | Checkout hari berikutnya tidak otomatis dipasangkan ke business date sebelumnya |
| Manual Attendance | Tidak langsung | Insert row legacy tanpa Work Plan resolver | `manual_attendance_requests` -> `attendance` | Calendar date saja | Tidak | PARTIALLY CONNECTED | Tidak menyimpan scheduled Shift/policy snapshot |
| Attendance Correction | Tidak langsung | Dry-run menghitung ulang berdasarkan work date | correction JSON + calculation dry-run | Ya | Dry-run JSON saja | PARTIALLY CONNECTED | Tidak terbukti mematerialisasi canonical corrected event/snapshot |
| Roster | Ya | Assignment/date, Site availability | `employee_rosters.shift_id` | Ya | Tidak | CONNECTED | Status draft/published tidak ada; locked saja |
| Leave | Tidak membaca Shift langsung | Work Plan working dates lalu approved leave | `leave_requests` | Ya | Tidak | PARTIALLY CONNECTED | Holiday/rest-day precedence belum lengkap; legacy report berbeda |
| Overtime | Tidak | Input advanced payroll manual | `overtime_hours`, `overtime_amount` | Tidak | Payroll breakdown snapshot | NOT CONNECTED | Tidak berasal dari scheduled Shift end |
| Timesheet | Tidak ada owner canonical | Attendance exposes net minutes | dry-run only | Ya | Dry-run | MISSING | Boundary dinyatakan out-of-scope dalam Stage 8 |
| Payroll | Ya secara tidak langsung | Baseline atau Work Plan menurut feature flag | attendance summary/work plan | Ya | Payroll row menyimpan breakdown/dry-run | PARTIALLY CONNECTED / DUPLICATE | Dua calculation source; overtime manual; live Work Plan recalculation |
| Reports | Sebagian | Basic legacy; advanced schedule report punya label Shift | attendance + assignment/work plan | Sebagian | Sebagian | PARTIALLY CONNECTED / DUPLICATE | Basic report menghitung ulang dari assignment/master dan fallback |
| Billing | Tidak | Attendance/billing contract, bukan Shift | attendance/client/site | Ya | Billing snapshot lain | NOT CONNECTED | Tidak ada billing per Shift |
| Employee Portal | Ya | Today Work Plan | resolver canonical | Ya | Menampilkan resolved live plan | CONNECTED | Tidak ada history snapshot UI |
| Supervisor Portal | Ya sebagian | Assignment/Site/Shift rooms dan roster | assignments/rosters | Ya | Tidak | PARTIALLY CONNECTED | Coverage/report belum satu contract |
| Communication | Ya | Shift room berdasarkan assignment | `chat_rooms.shift_id` | Tidak | Tidak | PARTIALLY CONNECTED | Supporting use, bukan attendance authority |
| Patrol Ops | Ya | Route dapat scoped Site+Shift | patrol tables | Tidak | Sebagian pada tour/event | PARTIALLY CONNECTED | Mengikuti assignment Shift, bukan roster per tanggal |
| Notification | Tidak ditemukan | — | — | Tidak | Tidak | NOT CONNECTED | Tidak ada notification perubahan Shift |
| Audit log | Ya | CRUD/roster actions | audit events | Ya | Before/after JSON | CONNECTED | Actor columns pada `shifts` sendiri kosong |
| Import/export | Ya sebagian | Roster CSV import; report export | `shift_id` import, report labels | Ya | Sebagian | PARTIALLY CONNECTED | Shift master import/export tidak ada |
| API integration | Tidak ditemukan | — | — | Tidak | Tidak | NOT CONNECTED | Tidak ada external Shift API contract |
| Background job/sync | Ya sebagian | Legacy employee schedule disinkronkan ke roster | `employee_schedules` -> `employee_rosters` | Ya | Tidak | PARTIALLY CONNECTED | `employee_schedules` tetap duplicate supporting source |

---

## 8. Shift Resolution Chain

Prioritas runtime aktual:

```text
1. employee_rosters untuk employee_user_id + roster_date,
   kecuali status cancelled/deleted
2. assignments ACTIVE yang periodenya mencakup tanggal,
   ORDER BY start_date DESC, id DESC
3. missing/unresolved
```

Yang **tidak** dipakai sebagai fallback resolver:

- Employee Employment default Shift;
- Site default Shift dari `site_shift_availability.is_default` secara live; SHIFT-2 menyalinnya ke Assignment ketika Assignment dibuat;
- Client default Shift;
- Tenant default Shift;
- hardcoded Shift object.

Site availability hanya menjadi gate ketika Assignment/Roster dibuat.

Masalah:

- row roster dapat dianggap `ready=True` walaupun Shift telah menjadi null/dangling; contract kemudian menambah blocker;
- resolver tidak memfilter `sh.is_active=1`;
- assignment resolver tidak membatasi tenant secara eksplisit, melainkan bergantung pada employee identity;
- jika terdapat multiple active assignment, resolver mengambil row terbaru tanpa melaporkan konflik;
- timezone berasal dari Site atau fallback literal `Asia/Jakarta`;
- return contract belum memuat `resolution_reason` eksplisit.

### Decision Lock

- Resolver canonical tetap `_resolve_employee_work_plan_with_conn`.
- Tidak boleh dibuat resolver paralel.
- Target prioritas untuk fase lanjutan:

```text
Roster published/valid for business date
-> active primary Assignment
-> Site default only if product explicitly approves fallback
-> unresolved (no silent clock fallback)
```

- Employment default dan Tenant default belum boleh ditambahkan sampai source field benar-benar ada dan migration policy disetujui.

---

## 9. Assignment Connection

CONNECTED dan di-hardening pada SHIFT-2.

Assignment create/update menyimpan `shift_id`. Route memvalidasi bahwa Shift tersedia untuk Site melalui `_site_shift_available`.

Assignment service:

- mengakhiri active assignment lain ketika membuat/mengaktifkan Assignment;
- menyimpan period start/end;
- mempertahankan history dengan membuat Assignment baru ketika employee/site/start berubah dari UI.

Aturan setelah SHIFT-2:

- semua caller yang melewati `AssignmentService` mendapatkan validasi yang sama;
- Site, Client, User/Employee, dan Shift tidak boleh cross-tenant;
- Site inactive/archived ditolak untuk Assignment baru;
- explicit Shift wajib existing, active, tenant-compatible, dan berada dalam availability Site jika Site mendeklarasikannya;
- jika Shift kosong dan Site mempunyai tepat satu default aktif, default disalin ke `assignments.shift_id`;
- jika Site tidak mempunyai default, nullable legacy tetap disimpan sebagai explicit unresolved—tidak ada fallback jam tersembunyi;
- update metadata boleh mempertahankan Shift existing yang kemudian inactive agar histori tidak dipaksa berubah;
- start/end wajib ISO dan `end_date >= start_date`;
- Assignment lama ditutup sehari sebelum Assignment baru;
- Assignment backdated dicap sehari sebelum future Assignment;
- dua Assignment aktif pada tanggal mulai yang sama ditolak;
- data-quality report mendeteksi overlap yang masuk melalui SQL/import legacy.

Gap tersisa:

- resolver histori masih hanya membaca status `ACTIVE`; boundary status/effective-period diselesaikan pada SHIFT-3;
- perubahan Shift in-place masih belum versioned;
- database belum memiliki exclusion constraint untuk interval; enforcement berada di service dan data-quality report.

---

## 10. Site dan Client Connection

Site mempunyai relasi many-to-many availability dengan Shift dan satu flag default.

Valid:

- Shift global atau milik tenant dapat dipilih;
- Assignment/Roster memeriksa Site availability bila Site sudah memiliki daftar;
- nama Site tidak dipakai sebagai key.

Gap:

- Site default Shift tidak dipakai oleh resolver runtime;
- `_set_site_shift_availability` mengganti seluruh mapping dengan delete+insert tanpa effective dating;
- list Site availability tidak selalu menyaring `sh.is_active=1`;
- `site_shift_availability.tenant_id` dapat drift dari tenant Site/Shift karena tidak ada check constraint;
- tidak ada Client-scoped Shift canonical; ini benar selama pola waktu reusable tenant-wide;
- archived/inactive Site handling perlu test khusus saat assignment/roster baru.

---

## 11. Attendance Policy Connection

Attendance Policy dapat memiliki `shift_id`, Site/Client scope, dan effective date.

Resolution policy aktual:

```text
1. Site policy exact shift
2. Site policy shift_id NULL
3. Single-site Client policy exact shift
4. Single-site Client policy shift_id NULL
5. Owner/platform default
```

Duplicate source:

| Rule | Shift | Attendance Policy | Runtime consequence |
|---|---:|---:|---|
| Start/end | Ya | `cutoff_time` dapat bertindak sebagai start | Legacy late path dapat override Shift |
| Grace | `grace_minutes` | `grace_minutes` | Legacy memakai Policy lebih dahulu; dry-run Work Plan memakai Shift |
| Minimum duration | `minimum_work_minutes` | `work_duration_minutes` | Makna overlap tetapi tidak identik |
| Late threshold | Tidak | `late_threshold_minutes` | Legacy memakai Policy; dry-run memakai Shift grace saja |
| Auto checkout | Tidak | Ya | Policy-owned |

Ini menghasilkan dua jawaban berbeda untuk “terlambat berapa menit” tergantung engine.

### Decision Lock

- Shift canonical untuk start/end, overnight, off-day, dan pola break.
- Attendance Policy canonical untuk grace, late, early leave, rounding, minimum presence, missing punch, dan overtime eligibility.
- Field Shift existing `grace_minutes` dan `minimum_work_minutes` dipertahankan sementara untuk backward compatibility sampai migration/cutover dirancang; tidak boleh dihapus di SHIFT-1 tanpa impact analysis.

---

## 12. Attendance Connection

Self-service Attendance writer menyimpan:

- `scheduled_shift_id`;
- `scheduled_shift_name`;
- `scheduled_start`;
- `scheduled_end`;
- `scheduled_is_overnight`;
- `scheduled_is_off_day`;
- `work_plan_source`;
- `work_plan_snapshot`;
- `assignment_id`, `site_id`, `policy_snapshot`, timezone context.

Ini adalah fondasi historical snapshot yang benar.

Gap penting:

- `date_value = _today_key()` dan `time_value` memakai server time;
- snapshot Shift tidak menyimpan timezone secara eksplisit di kolom Attendance;
- check-in/check-out mendeteksi duplikat berdasarkan employee + calendar date;
- dry-run calculation mengelompokkan event berdasarkan `work_date`;
- calculation kemudian memanggil resolver live untuk tanggal tersebut, bukan menjadikan snapshot event sebagai authority;
- manual writer tidak melalui jalur snapshot ini.

Status normal day: CONNECTED.

Status overnight: BROKEN.

---

## 13. Roster dan Scheduling Connection

Roster existing cukup substansial:

- create/update per employee/date;
- bulk generate;
- rotating pattern sederhana;
- copy;
- CSV import;
- lock;
- Assignment/site scope validation;
- satu roster per `employee_user_id + roster_date`;
- overlap canonical employee lintas user compatibility dicegah oleh validation helper;
- resolver memberi roster prioritas tertinggi.

Gap:

- tidak ada draft/published state; `scheduled`, `cancelled`, dan lock belum setara publish governance;
- tidak ada effective version;
- tidak ada approval/publish workflow konsisten walau kolom approval tersedia;
- tidak ada replacement/temporary reason contract khusus;
- roster cancelled diabaikan lalu fallback ke Assignment, yang mungkin tidak selalu diinginkan;
- roster `shift_id=NULL` dapat menang dan kemudian unresolved;
- legacy `employee_schedules` tetap ada sebagai supporting/sync source;
- tiga baseline UI marker test gagal karena bulk tools/marker tidak lagi sesuai template.

Status: CONNECTED tetapi belum enterprise-complete.

---

## 14. Leave dan Holiday Connection

Work Plan payroll candidate:

1. membentuk working dates dari resolver;
2. mengecualikan off-day;
3. mengumpulkan approved leave;
4. menghitung absence setelah leave.

Basic absent report juga mendeteksi approved leave.

Gap:

- public holiday tidak terlihat dalam Work Plan contract (`calendar_policy` masih `documented_only`);
- calendar/holiday event UI mempunyai jam hardcoded tetapi bukan Shift authority;
- sick leave mengikuti request status umum, tanpa policy khusus pada audit ini;
- cancelled roster jatuh ke Assignment, bukan explicit rest-day;
- belum ada precedence test lengkap Employment -> Assignment -> Roster -> Holiday/Leave/Rest-day.

Status setelah SHIFT-2: CONNECTED untuk eligibility/default materialization.

Decision lock:

- `site_shift_availability` menentukan Shift yang boleh dipakai dan satu default opsional;
- Site default bukan live runtime fallback;
- default hanya dimaterialisasi saat Assignment aktif dibuat/update tanpa Shift;
- Assignment existing tidak berubah ketika default Site kemudian berubah.

---

## 15. Overtime Connection

NOT CONNECTED.

Payroll advanced menerima `overtime_hours`, `overtime_multiplier`, atau `overtime_amount` dari advanced configuration/profile. Tidak ditemukan engine yang menghasilkan overtime candidate dari:

```text
actual eligible checkout - scheduled Shift end
```

Stage 8 secara eksplisit menyebut overtime sebagai `candidate_only` dan membutuhkan owner approval terpisah.

Shift end belum menjadi sumber overtime resmi. Tidak ditemukan minimum, rounding, approval, holiday rate, maximum, atau lock contract yang bersumber dari Attendance Calculation.

---

## 16. Timesheet Connection

MISSING sebagai domain canonical.

Attendance dry-run menghasilkan:

- gross work minutes;
- break minutes;
- net work minutes;
- late minutes;
- early checkout minutes.

Namun hasil tersebut berada di `attendance_calculation_dry_runs`, bukan Timesheet final. Stage 8 menandai timesheet boundary `out_of_scope`.

Break selalu 0 karena `break_policy` masih `documented_only`.

Belum ada:

- Timesheet approval;
- paid/unpaid break;
- normal/overtime split;
- calculation lock;
- payroll-period lock;
- recalculation/version governance selain version pada dry-run.

---

## 17. Payroll Connection

Payroll memiliki dua jalur:

```text
Baseline: _calculate_attendance_summary_by_cycle
Candidate/optional official: _calculate_attendance_summary_by_work_plan_cycle
```

Feature flag `enable_shift_workmode_payroll_v2` menentukan sumber resmi.

Positif:

- payroll row menyimpan `official_calculation_source`;
- menyimpan Work Plan dry-run JSON dan breakdown;
- approved payroll tidak dapat digenerate ulang;
- menyimpan scheduled days, roster-source days, assignment-fallback days, off days;
- ada review/cutover monitoring.

Gap:

- source resmi bisa tetap baseline legacy;
- Work Plan summary menghitung ulang resolver live per tanggal;
- Attendance scheduled snapshot yang sudah tersimpan belum menjadi authority utama per hari;
- perubahan Shift/Assignment/Roster dapat mengubah hasil draft/recalculation histori;
- overtime berasal dari input manual advanced config;
- candidate Attendance downstream contract sendiri menyatakan official cutover `False`;
- dua calculation engine berpotensi drift.

Status: PARTIALLY CONNECTED / DUPLICATE SOURCE.

Payroll approved memiliki immutability guard, sehingga perubahan master tidak otomatis mengubah row approved. Namun histori Attendance/Timesheet candidate sebelum payroll lock belum immutable.

---

## 18. Reporting dan Billing Connection

### Reports

Advanced schedule-attendance report mempunyai kolom `shift_name`, scheduled start/end, dan late minutes. Employee portal juga menampilkan Shift.

Basic Attendance/Late/Absent report:

- membaca Attendance legacy;
- resolve Assignment lagi berdasarkan tanggal;
- menghitung late dengan helper legacy;
- tidak menjadikan `scheduled_shift_id`/snapshot sebagai source utama;
- tidak konsisten terhadap Roster dan Shift snapshot.

Status: PARTIALLY CONNECTED / DUPLICATE SOURCE.

### Billing

Tidak ditemukan billing per Shift, personnel strength per Shift, atau canonical cost-per-Shift. Billing memakai scope Client/Site dan data kontrak/attendance lain.

Status: NOT CONNECTED. Ini bisa tetap valid bila produk tidak membutuhkan billing berbasis Shift, tetapi harus diputuskan eksplisit pada SHIFT-8.

---

## 19. Permission dan Data Isolation

### Current permission

| Action | Role/runtime |
|---|---|
| View/create/update/delete master Shift | `hr_superadmin` |
| View/manage Assignment | HR atau Client Admin pada mutation; GET bergantung guard blueprint/app |
| Manage Roster | HR atau Client Admin |
| Client Admin roster | Dibatasi Site/Client scope pada route |
| Employee | Membaca Work Plan sendiri |
| Supervisor | Membaca Shift/Site supporting scope |

### Isolation findings

S0 yang sudah dimitigasi pada SHIFT-1:

- `_update_shift` sekarang memastikan `row.tenant_id == current tenant_id`;
- route-level test membuktikan tenant A tidak dapat mengubah Shift tenant B.

S1/S2:

- `_get_shift_by_id` membaca by id tanpa tenant scope dan dipakai banyak supporting path;
- Assignment service dapat dipanggil di luar route tanpa validasi Shift tenant/Site;
- Attendance Policy query scope menggunakan Site/Client tetapi tidak selalu menyertakan tenant predicate;
- Site availability memiliki tenant column redundan yang dapat drift;
- list Shift global+tenant benar untuk UI, tetapi inactive masih ikut option.

Delete Shift sudah memeriksa owner tenant.

---

## 20. Hardcoded Values

Temuan hardcoded/fallback:

| Value | Location/behavior | Risk |
|---|---|---|
| `9 * 60` | `_late_cutoff_minutes_for_assignment`, bila Policy/Shift tidak resolve | Silent 09:00 fallback |
| `"Asia/Jakarta"` | Work Plan/Attendance defaults | Salah untuk Site timezone lain jika Site kosong |
| break minutes `0` | `_work_plan_contract` | Break tidak dihitung |
| calendar policy `documented_only` | Work Plan contract | Holiday belum menjadi rule |
| UI calendar `08:00-17:00`, `09:00` | Calendar forms | Bukan runtime Shift tetapi berpotensi membingungkan |
| Assignment UI “fallback lama” | Shift kosong | Tidak sesuai resolver canonical yang unresolved |

Hardcoded 09:00 harus dihapus dari jalur evaluasi Shift pada fase resolver/policy, bukan sekadar diganti angka lain.

---

## 21. Duplicate Source of Truth

1. Shift grace vs Attendance Policy grace.
2. Shift minimum minutes vs Policy work duration.
3. Policy cutoff time vs Shift start time.
4. `employee_schedules` vs `employee_rosters`.
5. Attendance legacy rows vs `attendance_events`.
6. Baseline attendance summary vs Work Plan summary vs Stage 8 downstream contract.
7. Live Assignment/Shift resolution vs Attendance scheduled snapshot.
8. Site default Shift stored tetapi Assignment/Roster menjadi runtime authority.
9. Attendance report menghitung late ulang, sementara writer sudah menyimpan late flag/snapshot.

---

## 22. Orphan dan Dangling References

Diagnostic terhadap `presensi.db` pada 2026-07-19:

```text
shifts                       1
assignments                  1
employee_rosters             0
attendance                   0
attendance_policies          2
attendance_calculation_dry_runs 0
payroll                      0
```

Shift:

```text
id=3 tenant_id=15 code=OFFICE_NORMAL
09:00-17:30 grace=10 minimum=0 active=1
```

Reference counts:

```text
assignment_shift_refs        0
roster_shift_refs            0
policy_shift_refs            0
site_availability_refs       0
attendance_snapshot_refs     0
```

Kesimpulan data saat ini:

- satu Shift merupakan **orphan master**;
- tidak ditemukan duplicate tenant+code pada data saat ini;
- tidak ditemukan dangling/cross-tenant reference pada data saat ini;
- hasil “tidak ditemukan” tidak membuktikan constraint aman karena volume data sangat kecil.

---

## 23. Cross-Midnight Readiness

### Yang sudah siap

- `is_overnight` otomatis bila `start_time > end_time`;
- duration helper dapat menambah 24 jam;
- Attendance Calculation menyesuaikan checkout/end yang melewati midnight;
- snapshot menyimpan flag overnight;
- test calculation overnight lulus.

### Critical gap

Writer Attendance menetapkan `date` ke calendar date server saat event. Checkout tanggal berikutnya tidak mencari open Shift/check-in dari business date sebelumnya. Calculation mengelompokkan event per `work_date`, sehingga check-in 22:00 dan checkout 06:00 berpotensi masuk ke dua hari berbeda.

### Decision Lock: Business Date

Target business date:

```text
business_date = local date dari scheduled Shift start / roster date
```

Untuk Shift malam:

```text
Roster date 2026-07-19
Start       2026-07-19 22:00
End         2026-07-20 06:00
Business    2026-07-19
```

Checkout harus mencari open attendance instance yang mencakup timestamp event, bukan hanya `today`.

Ini memerlukan desain pada SHIFT-3/SHIFT-4; tidak diimplementasikan di SHIFT-0.

---

## 24. Historical Snapshot Readiness

Status: PARTIAL.

Target aman adalah reference + snapshot.

Self-service Attendance sudah menyimpan keduanya secara praktis:

- `scheduled_shift_id`;
- scheduled fields;
- Work Plan JSON;
- Policy JSON.

Namun:

- calculation dry-run resolve ulang master live;
- Payroll Work Plan summary resolve ulang per tanggal;
- manual attendance tidak punya snapshot;
- report basic memakai current Assignment/Shift logic;
- Shift tidak versioned/effective-dated.

### Decision Lock: Snapshot Authority

- Event baru menyimpan reference dan immutable scheduled snapshot.
- Calculation historis harus memakai snapshot event/attendance instance yang terkunci.
- Live resolver hanya dipakai bila snapshot belum ada dan hasilnya harus diberi provenance `legacy_backfill`.
- approved/final payroll tidak boleh membaca master Shift live.

---

## 25. Test Coverage

### Test dijalankan

| Command | Result | Notes |
|---|---|---|
| `PYTHONPATH=. .venv/bin/pytest -q tests/test_work_plan_stage3.py tests/test_attendance_calculation_stage5.py tests/test_attendance_downstream_stage8.py tests/test_attendance_writer_stage7.py tests/test_attendance_stage9_parity.py` | PASS | 16 passed |
| `PYTHONPATH=. .venv/bin/pytest -q tests/test_workforce_saas_phase2_3_baseline.py -k 'shift or roster or work_plan or attendance_snapshot or assignment_defaults'` | FAIL | 27 passed, 3 failed, 100 deselected |

Tiga failure:

1. Attendance Policy template marker lama tidak ditemukan.
2. Employee list marker `data-employee-default-work-plan` tidak ditemukan.
3. Roster bulk UI marker `data-roster-bulk-tools` tidak ditemukan.

Failure tersebut adalah regression/contract drift pada UI marker, bukan failure resolver runtime. Tetap harus diselesaikan atau test diperbarui secara sadar—bukan diabaikan.

### Coverage yang ada

- roster-over-assignment priority;
- roster canonical employee validation;
- roster/site mismatch data quality;
- overnight duration calculation;
- writer snapshot;
- downstream contract;
- payroll parity/dry-run;
- helper CRUD Shift;
- Site availability;
- Assignment defaults;
- roster bulk/copy/import/lock helper.

### Coverage yang belum memadai

- route-level create/update/delete Shift;
- duplicate code;
- cross-tenant update Shift;
- start=end;
- invalid/cross-midnight UI path;
- inactive Shift assignment via all callers;
- delete referenced across every FK;
- master update after Attendance snapshot;
- overnight real check-in then next-day checkout;
- manual attendance snapshot;
- holiday precedence;
- overtime from Shift end;
- report consistency by Shift ID;
- supervisor/site permission matrix.

---

## 26. Risk Register

| ID | Severity | Risk | Evidence | Mitigation phase |
|---|---|---|---|---|
| SHIFT-R01 | S0 | Cross-tenant Shift update | Update helper tidak cocokkan owner tenant | SHIFT-1 |
| SHIFT-R02 | S0 | Overnight checkout masuk business date salah | Writer memakai `_today_key()` | SHIFT-3 design, SHIFT-4 runtime |
| SHIFT-R03 | S0 | Historical calculation berubah setelah master update | Calculation/payroll candidate resolve live | SHIFT-3/4/7 |
| SHIFT-R04 | S1 | Grace/late berbeda antar engine | Shift dan Policy duplicate | SHIFT-3 |
| SHIFT-R05 | S1 | Manual Attendance tidak punya Shift snapshot | Direct legacy INSERT | SHIFT-4 |
| SHIFT-R06 | S1 | Payroll mempunyai duplicate calculation source | Baseline vs Work Plan flag | SHIFT-7 |
| SHIFT-R07 | S1 | Timesheet canonical tidak ada | Dry-run only | SHIFT-6 |
| SHIFT-R08 | S1 | Overtime tidak berasal dari Shift end | Input manual advanced config | SHIFT-6 |
| SHIFT-R09 | S2 | Duplicate Shift code | Tidak ada unique constraint | SHIFT-1 |
| SHIFT-R10 | S2 | Inactive Shift tampil pada selector | List tidak filter active | SHIFT-1/2 |
| SHIFT-R11 | S2 | Site default disimpan tetapi tidak dipakai | Mitigated: dimaterialisasi ke Assignment, bukan live fallback | SHIFT-2 complete |
| SHIFT-R12 | S2 | Roster belum publish/versioned | Hanya status/lock | SHIFT-5 |
| SHIFT-R13 | S2 | Report basic memakai current assignment | Legacy report helpers | SHIFT-8 |
| SHIFT-R14 | S2 | Break selalu 0 | Contract documented_only | SHIFT-1 design, SHIFT-6 calculation |
| SHIFT-R15 | S2 | UI regression tests gagal | 3 marker failures | SHIFT-1 compatibility cleanup |
| SHIFT-R16 | S3 | Assignment help text menyesatkan | “fallback lama” | SHIFT-1/2 UX |

Status setelah SHIFT-1:

- `SHIFT-R01` mitigated dan teruji;
- `SHIFT-R09` mitigated melalui precheck + unique index;
- `SHIFT-R10` mitigated untuk selector operasional;
- `SHIFT-R11` dimitigasi melalui explicit Site-default materialization;
- reference deletion yang sebelumnya hanya bergantung pada FK sudah dimitigasi;
- risiko SHIFT-R02 sampai SHIFT-R08 tetap terbuka dan tidak diperluas ke fase ini.

---

## 27. Gap Classification

### S0 — Critical

- BROKEN: cross-tenant update Shift.
- BROKEN: overnight business-date/check-out pairing.
- PARTIAL: historical calculation still depends on live master despite snapshots.

### S1 — High

- DUPLICATE: Shift/Policy grace and cutoff rules.
- PARTIAL: Manual Attendance is outside snapshot pipeline.
- DUPLICATE: Payroll baseline vs Work Plan calculation.
- MISSING: canonical Timesheet.
- MISSING: Shift-aware overtime.

### S2 — Medium

- missing unique code/effective dates/versioning;
- incomplete inactive filtering;
- Site default disconnected from resolver;
- no break structure;
- incomplete report snapshot use;
- incomplete route/security test matrix;
- roster publish/version gap;
- three baseline UI contract failures.

### S3 — Low

- misleading fallback copy;
- actor fields unused on `shifts`;
- documentation claims ahead of current integration.

---

## 28. Recommended Architecture

```text
shifts
  canonical time pattern
  (start/end/overnight/off-day/break structure)
          │
          ├── site_shift_availability (eligibility, optional default)
          ├── assignments.shift_id (default)
          └── employee_rosters.shift_id (date override)
                              │
                              ▼
              canonical Work Plan resolver
              roster > assignment > explicit unresolved
                              │
                              ├── effective Attendance Policy
                              │    (grace/late/early/minimum/rounding)
                              ▼
                    Attendance Instance/Event
                    reference + immutable snapshot
                              │
                              ▼
                  one calculation contract/version
                              │
                    ┌─────────┴─────────┐
                    ▼                   ▼
                Timesheet          Reports
                    │
                    ▼
              Payroll snapshot/lock
```

Principles locked:

1. no resolver duplication;
2. no silent 09:00 fallback;
3. Shift is time pattern, not attendance evaluation policy;
4. roster selects actual Shift per business date;
5. Attendance captures reference + immutable snapshot;
6. calculation consumes snapshot first;
7. Payroll consumes final calculation snapshot, not master Shift live;
8. global Shift read-only; tenant Shift strictly isolated;
9. delete referenced Shift becomes retire/inactivate behavior;
10. supporting modules may display Shift but may not become competing source of truth.

---

## 29. Implementation Roadmap

| Phase | Scope adapted to findings | Entry condition |
|---|---|---|
| SHIFT-0 | Audit and Decision Lock | Completed |
| SHIFT-1 | Tenant isolation, unique code, validation, reference protection, active filtering, audit actor, compatibility tests | SHIFT-0 approved |
| SHIFT-2 | Assignment service validation, Site eligibility/default decision, overlap/orphan prevention | SHIFT-1 stable |
| SHIFT-3 | Harden existing canonical resolver, Policy boundary, provenance, snapshot-first design, business-date contract | SHIFT-2 stable |
| SHIFT-4 | Self/manual/correction Attendance runtime, snapshot, overnight pairing | SHIFT-3 tests pass |
| SHIFT-5 | Roster publish/version/lock/conflict only as needed | SHIFT-4 stable |
| SHIFT-6 | One calculation contract, break, Timesheet, overtime candidate | SHIFT-4/5 stable |
| SHIFT-7 | Payroll snapshot and cutover, final immutability | SHIFT-6 stable |
| SHIFT-8 | Reports, billing decision, portal consistency/export | SHIFT-7 stable |
| SHIFT-9 | Broad security/performance/migration regression | All prior complete |

SHIFT-1 dan SHIFT-2 **tidak digabung** pada rekomendasi pertama karena Shift master belum aman dari cross-tenant update dan duplicate code.

---

## 30. Progress Tracker

# Shift Implementation Progress Tracker

> Historical tracker for the architecture completed through SHIFT-4. The pending
> SHIFT-5–SHIFT-9 sequence is superseded by the SHIFT-R1 correction tracker below;
> completed SHIFT-0–SHIFT-4 evidence remains unchanged.

## Overall Status

- Current phase: SHIFT-4 completed
- Last completed phase: SHIFT-4
- Overall progress: 50%
- Runtime status: Canonical Attendance writer, business date overnight, immutable snapshot, manual approval, dan correction materialization aktif
- Last updated: 2026-07-19
- Updated by: Codex

## Phase Summary

| Phase | Scope | Status | Progress | Test Result | Notes |
|---|---|---|---:|---|---|
| SHIFT-0 | Audit and Decision Lock | Completed | 100% | 16 PASS; baseline 27 PASS/3 FAIL | Read-only audit complete |
| SHIFT-1 | Shift Master Hardening | Completed | 100% | 32 PASS | Isolation, uniqueness, validation, filtering, safe delete |
| SHIFT-2 | Assignment and Site Connection | Completed | 100% | 60 PASS | Service authority, default materialization, overlap checks |
| SHIFT-3 | Policy and Shift Resolution | Completed | 100% | 53 PASS | Canonical resolver, provenance, policy precedence, no silent fallback |
| SHIFT-4 | Attendance Runtime Connection | Completed | 100% | 61 PASS | Overnight business date, snapshot-first writer/calculation, manual/correction parity |
| SHIFT-5 | Roster and Scheduling | Superseded | 0% | Not Run | Replaced by SHIFT-R1B–R1H sequencing |
| SHIFT-6 | Timesheet and Overtime | Deferred | 0% | Not Run | Resume only after SHIFT-R1 correction |
| SHIFT-7 | Payroll and Historical Integrity | Deferred | 0% | Not Run | Resume only after SHIFT-R1 correction |
| SHIFT-8 | Reporting, Billing, and Portal | Deferred | 0% | Not Run | Resume only after SHIFT-R1 correction |
| SHIFT-9 | Regression and Production Hardening | Deferred | 0% | Not Run | Resume only after SHIFT-R1 correction |

## Status Legend

- `[ ]` Not started
- `[~]` In progress
- `[x]` Completed and verified
- `[!]` Blocked
- `[-]` Not applicable or out of scope

## Phase Detail Checklist

### SHIFT-0

- [x] Audit schema/master Shift.
- [x] Audit create/update/delete.
- [x] Audit Assignment dan Site.
- [x] Audit resolver priority.
- [x] Audit Attendance Policy boundary.
- [x] Audit Attendance writer/snapshot.
- [x] Audit Roster/Scheduling.
- [x] Audit Leave/Holiday.
- [x] Audit Overtime dan Timesheet.
- [x] Audit Payroll.
- [x] Audit Reports/Billing/Portal.
- [x] Audit permission/isolation.
- [x] Query data orphan/dangling/duplicate.
- [x] Jalankan test terarah.
- [x] Catat regression dan residual risk.
- [x] Lock recommended architecture.

### SHIFT-1

- [x] Perbaiki tenant ownership update.
- [x] Tambahkan unique code per tenant/global scope.
- [x] Validasi start/end dan start=end.
- [x] Definisikan behavior input angka negatif.
- [x] Filter inactive pada selector baru.
- [x] Reference-safe retire/delete.
- [x] Actor/audit consistency.
- [x] Route/security test.
- [x] Compatibility test.

### SHIFT-2

- [x] Centralize Assignment Shift validation di service.
- [x] Putuskan Site default: eligibility + explicit materialization, bukan live fallback.
- [x] Cegah overlap active primary Assignment.
- [x] Validasi tenant User/Employee/Site/Client/Shift.
- [x] Tolak Site dan Shift inactive untuk Assignment baru.
- [x] Pertahankan existing historical Shift reference saat master inactive.
- [x] Tambahkan Assignment/Shift data-quality checks.
- [x] Verifikasi pending/onboarding helper, movement, dan rehire compatibility.

### SHIFT-3

- [x] Harden resolver canonical existing.
- [x] Policy precedence.
- [x] Business-date authority contract dikunci; implementasi event runtime tetap SHIFT-4.
- [x] Snapshot-first authority contract dikunci; materialisasi immutable snapshot tetap SHIFT-4.
- [x] Hapus silent time fallback.

### SHIFT-4

- [x] Self-service check-in/out business date.
- [x] Manual Attendance snapshot.
- [x] Correction materialization/snapshot.
- [x] Overnight runtime tests.

### SHIFT-5

- [ ] Publish/draft decision.
- [ ] Version/lock/conflict.
- [ ] Leave/holiday/rest-day override.

### SHIFT-6

- [ ] Break calculation.
- [ ] Timesheet final contract.
- [ ] Overtime candidate from Shift end.
- [ ] Approval/rounding/limit.

### SHIFT-7

- [ ] Payroll consumes final snapshot.
- [ ] Cutover duplicate engine.
- [ ] Approved history mutation tests.

### SHIFT-8

- [ ] Report canonical Shift ID/snapshot.
- [ ] Billing applicability decision.
- [ ] Portal/supervisor/export consistency.

### SHIFT-9

- [ ] Full regression.
- [ ] Permission matrix.
- [ ] Performance/concurrency.
- [ ] Migration rehearsal/rollback.
- [ ] Handover docs.

---

## 31. Decision Log

| Date | Decision | Reason |
|---|---|---|
| 2026-07-19 | Shift status is PARTIALLY COMPLETE | End-to-end chain has real connections but Timesheet/Overtime/history/overnight gaps remain |
| 2026-07-19 | Keep `shifts` as canonical master | Existing references already converge on it |
| 2026-07-19 | Keep `_resolve_employee_work_plan_with_conn` as canonical resolver | Existing tested priority is roster then assignment |
| 2026-07-19 | Do not add a second resolver | Prevent duplicate runtime answers |
| 2026-07-19 | Roster is date-specific authority | Existing runtime and schema already support it |
| 2026-07-19 | Assignment is default fallback | Existing behavior; must become explicit and audited |
| 2026-07-19 | Site default remains eligibility metadata pending SHIFT-2 decision | It is stored but not currently runtime authority |
| 2026-07-19 | Shift owns time pattern | Align domain boundary |
| 2026-07-19 | SHIFT-R1 supersedes the pending SHIFT-5 sequence | Product decision changes Shift ownership from Assignment/Site-assisted to Employee-centric |
| 2026-07-19 | `employee_rosters` is the canonical Employee Shift model | Existing employee/date schema is sufficient; a parallel table would duplicate authority |
| 2026-07-19 | Resolver target is Roster then unresolved | Assignment, Site, Client, Tenant, and hardcoded defaults must not be Shift fallback |
| 2026-07-19 | Attendance Policy owns evaluation rules | Removes grace/late duplication over time |
| 2026-07-19 | Business date equals roster/scheduled Shift start local date | Required for overnight correctness |
| 2026-07-19 | Attendance history uses reference + immutable snapshot | Prevent master edits mutating history |
| 2026-07-19 | Next phase only SHIFT-1 | Security/master integrity precedes downstream work |
| 2026-07-19 | Unique Shift code is tenant/global scoped and case-insensitive | Prevent ambiguous operational identifiers |
| 2026-07-19 | Inactive Shift remains in master/history but is excluded from new operational selectors | Preserve history without allowing new assignment |
| 2026-07-19 | Referenced Shift cannot be physically deleted | Preserve Assignment/Roster/Policy/Attendance history |
| 2026-07-19 | SHIFT-1 completed; next phase only SHIFT-2 | Master is stable enough to harden Assignment/Site connection |
| 2026-07-19 | Site default is materialized, not resolved live | Prevent later Site-default edits from silently changing existing Assignment history |
| 2026-07-19 | Nullable Assignment Shift remains explicit unresolved when Site has no default | Preserve legacy compatibility without hidden working-hour fallback |
| 2026-07-19 | AssignmentService owns Shift/Site/tenant validation for every caller | Route-only validation can be bypassed by onboarding, movement, rehire, or helper calls |
| 2026-07-19 | Adjacent Assignment periods cannot share the boundary date | Previous Assignment ends one day before the next starts |
| 2026-07-19 | SHIFT-2 completed; next phase only SHIFT-3 | Resolver and Policy precedence can now rely on hardened Assignment inputs |

---

## 32. Phase SHIFT-0 Completion Record

### Status

- Status: Completed with identified critical/high gaps
- Started: 2026-07-19
- Completed: 2026-07-19
- Progress: 100%
- Branch: current working tree
- Commit: not committed
- Executor: Codex

### Completed Checklist

- [x] Full read-only Shift audit.
- [x] Consumer matrix.
- [x] Gap severity classification.
- [x] Runtime resolution priority.
- [x] Snapshot and business-date decision.
- [x] Current DB diagnostic.
- [x] Test evidence.
- [x] Roadmap and progress tracker.

### Files Changed

- `docs/90-ARCHIVE/superseded-audits/shift/SHIFT_MANAGEMENT_CURRENT_STATE_AUDIT.md`

### Database Changes

- None.

### Tests Executed

| Test / Command | Result | Notes |
|---|---|---|
| Five focused Work Plan/Attendance suites | PASS | 16 passed |
| Baseline Shift-selected suite | FAIL | 27 passed, 3 UI contract failures |

### Workflow Verified

- [x] Create Shift — code/helper/UI inspection and existing helper test.
- [x] Assign Shift — helper and tests.
- [x] Resolve effective Shift — roster over assignment tests.
- [x] Check-in — snapshot test.
- [ ] Check-out — normal path exists; overnight business-date not verified safe.
- [ ] Shift malam — duration passes, full runtime pairing fails design audit.
- [ ] Policy calculation — duplicate precedence remains.
- [ ] Timesheet — missing.
- [ ] Payroll snapshot — partial/feature-flagged.
- [ ] Reporting — duplicate source remains.

### Regression Findings

- Three selected baseline UI marker tests fail.
- No runtime files were changed in SHIFT-0.

### Deferred Items

- all runtime fixes, per instruction;
- Shift Master hardening -> SHIFT-1;
- Assignment/Site hardening -> SHIFT-2;
- resolver/policy/business date -> SHIFT-3;
- Attendance runtime -> SHIFT-4;
- downstream phases per roadmap.

### Risks Remaining

- S0 cross-tenant update;
- S0 overnight business date;
- S0 historical recalculation from live master;
- S1 duplicate policy/calculation sources;
- S1 missing Timesheet/Overtime integration.

### Next Recommended Step

> Phase SHIFT-0 telah selesai. Shift terbukti partially connected, bukan CRUD-only, tetapi belum end-to-end complete. Rekomendasi tepat satu fase berikutnya: **Phase SHIFT-1 — Shift Master Hardening**, dimulai dari tenant isolation update, uniqueness code, validation, active filtering, reference-safe retirement, dan route/security regression test. Jangan masuk SHIFT-2 sebelum SHIFT-1 lulus.

---

## 33. Phase SHIFT-1 Completion Record

### Status

- Status: Completed and verified
- Started: 2026-07-19
- Completed: 2026-07-19
- Progress: 100%
- Branch: current working tree
- Commit: not committed
- Executor: Codex

### Completed Checklist

- [x] Update Shift menolak row tenant lain.
- [x] Security test helper dan route lintas tenant.
- [x] Code dinormalisasi dan unik case-insensitive per tenant/global scope.
- [x] Unique database index bersifat additive dan idempotent.
- [x] Start/end wajib valid dan tidak sama untuk working Shift.
- [x] Grace/minimum negatif ditolak.
- [x] Grace/minimum tidak boleh melebihi durasi Shift.
- [x] Overnight diturunkan dari start/end, bukan mempercayai input flag.
- [x] Off Day menormalkan jam, grace, dan minimum.
- [x] Inactive Shift tetap tersedia pada master tetapi hilang dari selector operasional.
- [x] Delete memeriksa seluruh reference field sebelum physical delete.
- [x] Actor create/update dicatat pada row Shift.
- [x] Regression Assignment/Roster/Attendance/downstream lulus.

### Files Changed

- `app.py`
- `tests/test_shift_master_hardening_shift1.py`
- `docs/90-ARCHIVE/superseded-audits/shift/SHIFT_MANAGEMENT_CURRENT_STATE_AUDIT.md`

### Database Changes

- migration: additive runtime schema ensure
- table: `shifts`
- column: ensure `created_by_user_id`, `updated_by_user_id`
- index: `idx_shifts_tenant_code_unique`
- uniqueness: `COALESCE(tenant_id, 0) + upper(code)` untuk code non-empty
- backfill: none
- rollback: drop unique index; actor columns additive dan aman dibiarkan

Catatan deployment: migration unique index akan menolak startup bila database target sudah memiliki duplicate Shift code pada scope tenant yang sama. Diagnostic production saat SHIFT-0 tidak menemukan duplicate, tetapi pre-deployment duplicate query tetap wajib dijalankan pada environment lain.

### Tests Executed

| Test / Command | Result | Notes |
|---|---|---|
| `PYTHONPATH=. .venv/bin/pytest -q tests/test_shift_master_hardening_shift1.py` | PASS | 9 passed |
| Regression schema/Shift/Site/Assignment/Roster + five Work Plan/Attendance suites | PASS | 23 passed |
| `python -m py_compile app.py tests/test_shift_master_hardening_shift1.py` | PASS | Syntax valid |

### Workflow Verified

- [x] Create Shift.
- [x] Update Shift.
- [x] Delete unreferenced Shift.
- [x] Block delete referenced Shift.
- [x] Active-only operational selection.
- [x] Cross-tenant denial.
- [ ] Resolve effective Shift — tidak diubah; regression existing lulus.
- [ ] Check-in/check-out — tidak diubah; regression existing lulus.
- [x] Shift malam runtime — diselesaikan pada SHIFT-4.
- [ ] Timesheet/Overtime/Payroll cutover — deferred.

### Regression Findings

- Tidak ada regression baru pada 32 test yang dijalankan.
- Tiga baseline UI marker failures dari SHIFT-0 tetap merupakan pre-existing test/template contract debt dan tidak disebabkan perubahan SHIFT-1.

### Deferred Items

- Assignment service-level Shift validation dan Site default decision -> SHIFT-2.
- Resolver/Policy/business date/snapshot precedence -> SHIFT-3.
- Attendance overnight/manual/correction runtime -> SHIFT-4.

### Risks Remaining

- database environment lain yang sudah memiliki duplicate code memerlukan cleanup terkontrol sebelum migration index;
- Shift master masih belum effective-dated/versioned;
- perubahan master masih dapat memengaruhi live resolver untuk histori yang belum memakai immutable snapshot;
- Site/Assignment overlap dan default behavior belum di-hardening.

### Next Recommended Step

> Phase SHIFT-1 selesai dan seluruh test fase lulus. Rekomendasi tepat satu fase berikutnya: **Phase SHIFT-2 — Assignment and Site Connection**, dengan fokus memindahkan validasi Shift ke `AssignmentService`, mengunci tenant/Site availability pada semua caller, memutuskan apakah Site default hanya eligibility metadata atau fallback resmi, serta mencegah overlap Assignment efektif.

---

## 34. Phase SHIFT-2 Completion Record

### Status

- Status: Completed and verified
- Started: 2026-07-19
- Completed: 2026-07-19
- Progress: 100%
- Branch: current working tree
- Commit: not committed
- Executor: Codex

### Completed Checklist

- [x] AssignmentService menjadi enforcement owner.
- [x] Explicit Shift divalidasi existing/active/tenant/Site availability.
- [x] User dan Employee tenant wajib cocok dengan Site tenant.
- [x] Site dan Client tenant mismatch ditolak.
- [x] Site inactive/archived ditolak.
- [x] Site default aktif dimaterialisasi ke Assignment.
- [x] Multiple Site default ditolak sebagai data ambiguity.
- [x] Site tanpa default tetap explicit unresolved.
- [x] Existing inactive Shift reference dapat dipertahankan pada metadata update.
- [x] Tanggal Assignment divalidasi.
- [x] Previous period ditutup tanpa overlap.
- [x] Backdated period dicap sebelum future Assignment.
- [x] Same-start active Assignment ditolak.
- [x] Low-level helper tidak dapat melewati service validation.
- [x] Data-quality report mencakup missing/inactive/cross-tenant/unavailable/overlap.
- [x] Movement dan rehire regression lulus.

### Files Changed

- `services/assignment.py`
- `app.py`
- `templates/dashboard/admin_assignments.html`
- `tests/test_shift_assignment_site_hardening_shift2.py`
- `tests/test_assignment_data_quality_report.py`
- `docs/90-ARCHIVE/superseded-audits/shift/SHIFT_MANAGEMENT_CURRENT_STATE_AUDIT.md`

### Database Changes

- None.

Site default disalin ke row Assignment hanya ketika create/update service dijalankan. Tidak ada bulk backfill otomatis.

### Current Data Observation

Diagnostic `presensi.db`:

```text
Assignment id=6 tenant=15 site=16 shift_id=NULL status=ACTIVE
Site 16 active, tetapi belum mempunyai site_shift_availability/default
Master Shift tenant 15 tersedia, tetapi belum ditetapkan sebagai availability/default Site
```

Assignment tersebut sengaja tidak diubah otomatis. Admin perlu memilih Shift availability/default Site terlebih dahulu agar sumber pemilihan sah dan auditable.

### Tests Executed

| Test / Command | Result | Notes |
|---|---|---|
| SHIFT-2 + Assignment service + Work Plan quality | PASS | 23 passed |
| Movement/Rehire Phase 2–9 | PASS | 19 passed |
| Production gate + Site/Assignment/Roster/Attendance/downstream | PASS | 18 passed |
| `py_compile services/assignment.py` | PASS | Syntax valid |

Total test pada completion run: 60 passed.

### Workflow Verified

- [x] Create Assignment dengan explicit Shift.
- [x] Create Assignment dengan Site default.
- [x] Reject unavailable/inactive/cross-tenant Shift.
- [x] Reject inactive Site/cross-tenant employee.
- [x] Update Assignment menjaga historical Shift reference.
- [x] Movement/Rehire compatibility.
- [x] Roster dan Work Plan regression.
- [x] Resolver status/history precedence — SHIFT-3.
- [x] Attendance business date/snapshot authority — kontrak SHIFT-3 dan runtime SHIFT-4 selesai.

### Regression Findings

- Satu existing test expectation diubah dari end date yang overlap (`2026-08-01`) menjadi hari sebelumnya (`2026-07-31`).
- Tidak ada regression failure pada 60 test completion run.
- Tiga pre-existing UI marker debt dari SHIFT-0 tetap terpisah.

### Deferred Items

- business date dan materialisasi immutable snapshot pada Attendance event;
- idempotency writer serta parity manual Attendance/correction;
- seluruh runtime tersebut diarahkan ke SHIFT-4.

### Risks Remaining

- service enforcement dapat dilewati oleh SQL/import eksternal; data-quality report mendeteksi tetapi DB belum memiliki interval exclusion constraint;
- existing Assignment tanpa Shift/default tetap unresolved;
- changes to Assignment Shift are not versioned yet;
- historical resolver still depends on current status semantics.

### Next Recommended Step

> Phase SHIFT-2 selesai dan seluruh completion test lulus. Rekomendasi tepat satu fase berikutnya: **Phase SHIFT-3 — Policy and Shift Resolution**, dengan hardening resolver canonical existing, effective Assignment history, explicit resolution provenance, Policy-over-Shift evaluation precedence, serta penghapusan fallback jam `09:00` tanpa membuat resolver kedua.

---

## 35. Phase SHIFT-3 Completion Record

### Status

- Status: Completed and verified
- Started: 2026-07-19
- Completed: 2026-07-19
- Progress: 100%
- Branch: current working tree
- Commit: not committed
- Executor: Codex

### Completed Checklist

- [x] Existing employee Work Plan resolver tetap menjadi satu-satunya resolver canonical.
- [x] Roster harian tetap memiliki precedence di atas Assignment.
- [x] Assignment `ACTIVE` diselesaikan berdasarkan periode efektif.
- [x] Assignment `ENDED` dapat dipakai untuk histori bila memiliki `end_date` eksplisit.
- [x] Assignment `ENDED` tanpa `end_date` tidak dianggap efektif selamanya.
- [x] Multiple effective Assignment menjadi blocker `assignment_overlap`; tidak lagi dipilih diam-diam.
- [x] Resolution reason dan provenance tersedia untuk Roster, Assignment, overlap, dan missing.
- [x] Missing, inactive, dan cross-tenant Shift tidak dianggap Work Plan siap.
- [x] Missing/inactive/cross-tenant Site/Assignment scope menjadi blocker.
- [x] Site default tidak dipakai sebagai fallback live resolver.
- [x] Attendance Policy tenant lain tidak dapat terpilih.
- [x] Shift-specific policy memiliki precedence di atas scope-default policy.
- [x] Shift tetap menjadi owner jam mulai, jam selesai, overnight, dan off-day.
- [x] Attendance Policy menjadi owner evaluasi grace, late threshold, dan minimum work.
- [x] Contract menampilkan policy id/source/match dan `allowed_late_minutes`.
- [x] Kalkulasi keterlambatan memakai nilai maksimum grace dan late threshold.
- [x] Fallback tersembunyi pukul `09:00` dihapus.
- [x] Explicit `cutoff_time` Policy hanya menjadi compatibility fallback jika jadwal Shift tidak tersedia.

### Files Changed

- `app.py`
- `tests/test_shift_policy_resolution_shift3.py`
- `docs/90-ARCHIVE/superseded-audits/shift/SHIFT_MANAGEMENT_CURRENT_STATE_AUDIT.md`

### Database Changes

- None.

SHIFT-3 mengeraskan resolver dan contract tanpa migration, backfill, atau perubahan sumber data.

### Resolution Precedence

```text
Roster pada tanggal
  -> validasi Site / tenant / Shift
  -> effective Assignment (ACTIVE, atau ENDED dengan end_date)
  -> blocker eksplisit bila overlap atau unresolved
```

Site default hanya digunakan saat create/update Assignment oleh `AssignmentService` (materialized reference), bukan dibaca sebagai fallback dinamis ketika attendance dihitung.

### Policy and Shift Ownership

| Concern | Canonical owner |
|---|---|
| Start/end schedule | Shift |
| Overnight/off-day | Shift |
| Grace | Attendance Policy, Shift sebagai compatibility default |
| Late threshold | Attendance Policy |
| Minimum work | Attendance Policy, Shift sebagai compatibility default |
| Policy scope precedence | Shift-specific Site, Site default, lalu eligible Client |

### Tests Executed

| Test / Command | Result | Notes |
|---|---|---|
| SHIFT-1 + SHIFT-2 + SHIFT-3 + Assignment quality | PASS | 37 passed |
| Attendance calculation + Work Plan/Roster regression | PASS | 16 passed, 121 deselected |
| `py_compile app.py tests/test_shift_policy_resolution_shift3.py` | PASS | Syntax valid |
| `git diff --check` untuk file implementasi/test | PASS | Tidak ada whitespace error |

Total completion assertions pada dua test run: 53 passed.

### Out-of-Scope Existing Test Debt Observed

- `tests/test_attendance_payroll_integration.py` berhenti pada fixture legacy yang mengasumsikan `users.id = 1` masih kosong setelah `_init_db`; setup gagal dengan unique constraint sebelum assertion SHIFT-3 dijalankan.
- `tests/test_employee_dashboard_v2.py` memiliki expectation urutan facility lama (`page_9`), sedangkan working tree saat ini menghasilkan `personal_documents`.
- satu test policy UI lama mengharapkan route dashboard policies mengembalikan `200`, tetapi refactor navigation pada working tree menghasilkan redirect `302`.

Ketiga temuan tidak diedit dalam SHIFT-3 karena berada di luar Policy/Shift resolver dan telah dipisahkan dari completion gate di atas.

### Security and Data-Quality Coverage

- [x] Cross-tenant Shift reference diblokir.
- [x] Cross-tenant Attendance Policy diabaikan.
- [x] Inactive Shift reference diblokir.
- [x] Assignment overlap tidak menghasilkan pilihan nondeterministic.
- [x] Legacy `ENDED` tanpa batas akhir tidak mencemari resolver histori.
- [x] Missing Shift tidak diam-diam memakai Site default atau pukul `09:00`.

### Deferred Items

- business-date resolution untuk overnight event;
- immutable schedule/policy snapshot pada attendance event;
- idempotent attendance writer;
- manual attendance/correction parity terhadap resolver canonical;
- snapshot-first payroll recalculation;
- seluruhnya tetap menjadi scope SHIFT-4 dan downstream.

### Risks Remaining

- historical calculation masih membaca master Shift/Policy live karena immutable snapshot belum menjadi authority;
- explicit Policy `cutoff_time` masih dipertahankan sebagai compatibility fallback ketika Shift schedule tidak tersedia;
- database belum memiliki exclusion constraint untuk interval Assignment overlap; resolver dan data-quality report saat ini menjadi guard.

### Next Recommended Step

> Phase SHIFT-3 selesai. Rekomendasi tepat satu fase berikutnya: **Phase SHIFT-4 — Attendance Event and Snapshot Authority**, dengan fokus business date overnight, snapshot Shift/Policy immutable saat event ditulis, idempotency writer, serta parity manual attendance dan correction—tanpa mengubah kembali precedence resolver SHIFT-3.

---

## 36. Phase SHIFT-4 Completion Record

### Status

- Status: Completed and verified
- Started: 2026-07-19
- Completed: 2026-07-19
- Progress: 100%
- Branch: current working tree
- Commit: not committed
- Executor: Codex

### Completed Checklist

- [x] Canonical Attendance writer aktif secara default.
- [x] Explicit environment value `0` tetap tersedia sebagai emergency rollback.
- [x] Legacy Attendance row tetap ditulis selama masa compatibility bridge.
- [x] Client `Idempotency-Key` dipetakan ke source request yang scoped per employee/action.
- [x] Retry dengan idempotency key yang sama mengembalikan record yang sama.
- [x] Attendance event dan legacy row tidak dihitung ganda.
- [x] Site timezone menjadi basis local calendar date dan waktu self-service.
- [x] Checkout mencari open overnight Attendance instance.
- [x] Checkout overnight memakai business date milik check-in/roster date sebelumnya.
- [x] Open overnight instance memiliki batas aman sampai delapan jam setelah scheduled end.
- [x] Checkout menggunakan immutable check-in snapshot, bukan master live yang mungkin berubah.
- [x] Event baru menyimpan Work Plan contract dan Attendance Policy snapshot.
- [x] Calculation memakai immutable event snapshot sebagai authority pertama.
- [x] Live resolver hanya dipakai untuk event legacy tanpa snapshot dengan provenance `legacy_backfill_live_resolver`.
- [x] Snapshot mismatch antarpunch menghasilkan warning eksplisit.
- [x] Manual Attendance approval menulis snapshot dan canonical event dalam transaksi yang sama.
- [x] Approved correction mematerialisasi canonical correction event.
- [x] Update/add/missing/remove correction diproses sebagai event overlay tanpa mengubah raw event lama.
- [x] Correction materialization menggunakan source request idempotent.

### Files Changed

- `app.py`
- `tests/test_attendance_writer_stage7.py`
- `tests/test_shift_attendance_snapshot_shift4.py`
- `docs/90-ARCHIVE/superseded-audits/shift/SHIFT_MANAGEMENT_CURRENT_STATE_AUDIT.md`

### Database Changes

- Tidak ada tabel baru.
- Tidak ada perubahan model, foreign key, atau business rule Assignment/Shift.
- Implementasi memakai schema existing `attendance`, `attendance_events`, dan `attendance_correction_requests`.
- Nilai `correction` ditambahkan sebagai event source application-level yang valid.

### Runtime Flow

```text
Self-service / Manual approval / Approved correction
  -> canonical Work Plan SHIFT-3
  -> business date + Site timezone
  -> legacy compatibility row (bila applicable)
  -> idempotent attendance_events row
  -> immutable Work Plan + Policy snapshot
  -> snapshot-first Attendance calculation
```

Overnight checkout:

```text
Calendar date 2026-07-20 04:00
  -> open check-in business date 2026-07-19
  -> immutable overnight snapshot 20:00–04:00
  -> checkout disimpan dengan work_date 2026-07-19
```

### Tests Executed

| Test / Command | Result | Notes |
|---|---|---|
| SHIFT-4 focused tests | PASS | 5 passed |
| Attendance Stage 5–9 + SHIFT-1–3 completion gate | PASS | 48 passed |
| Work Plan/Roster resolver regression | PASS | 13 passed, 121 deselected |
| Policy snapshot compatibility check | PASS | Included in focused rerun |
| `py_compile app.py tests/test_shift_attendance_snapshot_shift4.py` | PASS | Syntax valid |

Total non-overlapping completion assertions: 61 passed.

### SHIFT-4 Focused Coverage

- [x] Canonical writer default-on dan explicit opt-out.
- [x] Idempotent retry tidak membuat duplicate legacy/event row.
- [x] Overnight checkout menggunakan business date sebelumnya.
- [x] Overnight calculation memasangkan 20:00–04:00 menjadi 480 menit.
- [x] Master Shift berubah setelah event tetapi historical calculation tetap memakai jadwal snapshot lama.
- [x] Manual approval memiliki Shift/Policy snapshot dan canonical event.
- [x] Approved correction memengaruhi punch hasil calculation.

### Existing Out-of-Scope Test Debt

- Policy/navigation UI test lama masih menerima redirect `302` akibat refactor route/navigation pada working tree; tidak terkait Attendance writer.
- Payroll/report official cutover belum dilakukan dan tetap mengikuti phase boundary SHIFT-7.

### Risks Remaining

- legacy events tanpa snapshot masih memerlukan live resolver fallback yang diberi warning;
- canonical writer masih mempertahankan dual-write legacy sampai report/payroll cutover selesai;
- explicit concurrent request tanpa `Idempotency-Key` tetap mengandalkan unique daily Attendance constraint;
- Roster publish/version/lock dan broader scheduling conflict tetap menjadi scope SHIFT-5;
- Timesheet, overtime, dan payroll final snapshot authority tetap berada pada fase downstream.

### Next Recommended Step

> Historical recommendation at SHIFT-4 completion: **Phase SHIFT-5 — Roster and
> Scheduling Hardening**. This recommendation was superseded on 2026-07-19 by
> SHIFT-R1A; the current next phase is recorded in the Employee-Centric correction
> tracker below.

---

# Architectural Decision Change — Employee-Centric Shift

## Decision Date

- Decision locked: 2026-07-19
- Previous completed phase: SHIFT-4
- Status of previous work: **SHIFT-4 = Completed under previous architecture**
- Correction status: **SHIFT-R1 = Required architectural correction**
- Scope of this execution: **SHIFT-R1A — read-only impact audit and decision lock**
- Runtime, schema, UI, migration, and production data changes in SHIFT-R1A: **none**

Completion records and checklists for SHIFT-0 through SHIFT-4 remain valid. They describe
work that was completed and verified under the architecture that existed at that time;
this correction does not rewrite that history.

## Previous Architecture

The previous runtime authority chain was:

```text
Employee + calendar/business date
  -> employee_rosters.shift_id
  -> effective assignments.shift_id
  -> unresolved
```

Shift selection was also constrained and materialized through Site:

```text
site_shift_availability
  -> optional Site default
  -> copied to assignments.shift_id during Assignment create/update
  -> optionally copied to employee_rosters.shift_id
```

Consequently, Assignment and Site were not only operational context; together they
acted as Shift authority. Movement, rehire, Assignment forms, Site forms, roster
validation, attendance fallback, reports, patrol, communication, and readiness checks
all inherited parts of that ownership.

## New Architecture

The locked domain decision is:

```text
Shift Master
  -> reusable tenant/global work-pattern definition

Employee + business_date
  -> date-specific employee_rosters.shift_id
  -> explicit unresolved
```

`employee_rosters` is selected as the canonical Employee Shift model. A new
`employee_shift_assignments` table is **not justified** by the current schema.

Reasons the existing table is sufficient:

- it is already employee-specific and business-date-specific;
- it already has `tenant_id`, `employee_id`, `employee_user_id`, `shift_id`,
  `roster_date`, `status`, `source`, notes, lock, approval, actor, and timestamps;
- it already has a unique constraint on `employee_user_id + roster_date`;
- the canonical SHIFT-4 resolver already gives it first precedence;
- Assignment, Client, and Site references are nullable in the schema and can remain
  non-authoritative display context;
- a date-effective range can be represented as individual daily roster records, so a
  second overlapping source is not needed.

R1B must close these roster contract gaps before cutover:

- make canonical `employee_id` identity mandatory at service level and backfill it
  safely through the existing employee/user identity bridge;
- enforce one canonical Employee Shift per employee and business date, not merely per
  compatibility `employee_user_id`;
- reject inactive Employee, inactive Shift for a new date, missing Shift, cross-tenant
  references, and date conflicts;
- allow historical rows to retain and display an inactive Shift;
- make `assignment_id`, `client_id`, and `site_id` optional captured context, never
  Shift ownership or validation authority;
- stop deriving employee, Shift, or effective dates from Assignment;
- preserve changes as dated rows instead of changing historical dates in-place;
- add explicit reason/source/audit-batch metadata only where the existing audit and
  source fields are insufficient.

`employee_employments.default_shift_id` is not selected as a fallback because it is a
single mutable value, is not date-effective, and would create a second source of truth.
It is a migration/deprecation candidate. If a future product decision proves that a
date-effective default is required, it must be designed as a separate later decision;
it is not part of the locked R1 resolver.

The target canonical resolver remains `_resolve_employee_work_plan_with_conn`:

```text
date-specific Employee Roster for business_date
  -> explicit unresolved
```

The resolver must not use Assignment, Site, Client, Tenant, or hardcoded clock
fallback. No parallel resolver may be introduced.

## Reason for Change

- A Shift is an Employee schedule, while Site and Assignment describe operational
  placement and scope.
- Employees at one Site may work different Shifts.
- Moving Site or replacing an Assignment must not silently change an Employee's
  schedule.
- Site availability does not prove that every Employee at the Site uses that Shift.
- An Assignment-level default can hide a missing Employee schedule and can mutate
  historical calculation when Assignment data changes.
- Employee/date ownership gives a deterministic business-date key for normal,
  off-day, and overnight Attendance.
- SHIFT-4 immutable Attendance snapshots remain valid and become easier to protect
  when the live resolver has one employee-centric source.

## Components Affected

### Audit Evidence

The repository-wide search covered tables, columns, foreign keys, indexes, routes,
services, resolver paths, templates, JavaScript, payloads, fixtures, tests, reports,
documentation, import/export, and schedule synchronization. Excluding this audit file,
the search found 591 matching references, concentrated in `app.py` (347),
`services/assignment.py` (33), tests, Employee services, templates, JavaScript, and
roadmap documents.

Read-only observation of `presensi.db` at decision time:

| Metric | Count |
|---|---:|
| Shift Master | 1 |
| Assignment | 1 |
| Assignment with `shift_id` | 0 |
| Pending Assignment with `shift_id` | 0 |
| Site Shift availability rows | 0 |
| Employee Roster rows | 0 |
| Employee Roster with `shift_id` | 0 |
| Attendance Shift snapshots | 0 |
| Attendance events | 0 |
| Assignment Shift orphan/cross-tenant issue | 0 |
| Roster Shift orphan/duplicate employee-date issue | 0 |

The current local database therefore needs no Assignment Shift row migration, but the
migration must still support non-local environments containing legacy references.

Schema facts:

| Object | Finding | Classification |
|---|---|---|
| `shifts` | Reusable global/tenant Shift Master | KEEP AS DISPLAY CONTEXT |
| `employee_rosters.shift_id` | Existing Employee/date Shift reference | MIGRATE to canonical authority |
| `employee_rosters.employee_id` | Present but nullable; non-unique index only | MIGRATE/harden in R1B |
| `employee_rosters.employee_user_id` | Required compatibility identity; unique with date | KEEP AS HISTORICAL during identity bridge |
| `employee_rosters.assignment_id` | Nullable FK with `ON DELETE SET NULL` | KEEP AS DISPLAY CONTEXT |
| `employee_rosters.site_id`, `client_id` | Nullable captured context | KEEP AS DISPLAY CONTEXT / KEEP AS FILTER ONLY |
| `assignments.shift_id` | Nullable legacy Shift authority | MIGRATE, then DEPRECATE, then REMOVE in R1H |
| `pending_employee_assignments.shift_id` | Email-bridge Shift authority | MIGRATE/DEPRECATE; must not create Assignment Shift |
| `employee_employments.default_shift_id` | Mutable, not date-effective | MIGRATE if populated, then DEPRECATE |
| `site_shift_availability` | Site ownership/default relation | DEPRECATE; KEEP AS DISPLAY CONTEXT only for migration review; REMOVE in R1H |
| `sites.shift_mode`, `sites.shift_data` | Legacy metadata, not canonical Shift FK | DEPRECATE/REMOVE after consumer verification |
| `sites.shift_id`, `sites.default_shift_id` | Columns do not exist | NOT APPLICABLE |
| `branches.shift_id`, Branch default Shift | Columns/relations do not exist | NOT APPLICABLE |
| `attendance.scheduled_shift_id` and scheduled fields | Immutable historical schedule snapshot | KEEP AS HISTORICAL |
| `attendance_events` Work Plan/Policy snapshots | Immutable event evidence | KEEP AS HISTORICAL |
| `attendance_policies.shift_id` | Policy applicability selector, not Shift ownership | KEEP AS FILTER ONLY |
| Patrol/chat/report Shift references | Operational/report context | KEEP AS DISPLAY CONTEXT after source migrates to Work Plan |

### Complete Dependency Classification

The classifications below group every matching use by its owning contract; individual
line references within the same contract inherit the stated classification.

| Surface | Current use | Classification and target |
|---|---|---|
| Assignment repository/service | Loads Site availability/default, validates Shift, materializes default, persists `assignments.shift_id` | MIGRATE in R1C; DEPRECATE writers in R1F; REMOVE column contract in R1H |
| Assignment create/edit routes and payload | Accepts and audits `shift_id` | DEPRECATE/REMOVE in R1F |
| Assignment UI and JavaScript | Shift selector filtered by Site availability | DEPRECATE/REMOVE in R1F |
| Pending Assignment bridge | Stores Shift, then copies it to Assignment when user is attached | MIGRATE existing data; DEPRECATE input/copy behavior |
| Employee movement/rehire | Copies `shift_id`/`default_shift_id` into new Assignment | DEPRECATE; movement must not change Employee Shift |
| Employee Employment detail | Stores/displays `default_shift_id` | MIGRATE if populated, then DEPRECATE; replace display with effective Employee Roster |
| Site create/edit routes | Parses and replaces Site Shift availability/default | DEPRECATE in R1F; REMOVE contract in R1H |
| Site UI | Available/default Shift checkboxes, radio, and badge count | DEPRECATE/REMOVE in R1F |
| Branch | No Shift owner field or relation | NOT APPLICABLE |
| Roster list/create/update | Employee/date storage exists but requires Assignment and derives scope/Shift | MIGRATE/harden as canonical R1B model |
| Roster bulk/copy/import | Operates on `assignment_id`; CSV requires Assignment; Site gates Shift | MIGRATE to Employee selection in R1B/R1G |
| Roster lock/approval/audit | Existing schedule governance metadata | KEEP AS HISTORICAL and extend without destructive rewrite |
| Employee schedule sync background job | `employee_schedules` requires an effective Assignment and may fall back to `assignment.shift_id`; overwrites unlocked roster | MIGRATE: resolve Employee directly, require explicit mapped Shift, never fallback or overwrite an existing roster silently |
| Work Plan resolver | Roster first, then effective Assignment fallback | MIGRATE in R1D by removing Assignment branch; KEEP same resolver function |
| Attendance self-service/manual/correction | Uses Work Plan and writes immutable Shift/Policy snapshot | KEEP AS HISTORICAL; compatibility verification in R1E |
| Legacy attendance late/early helpers | Re-read `assignment.shift_id` | MIGRATE to Work Plan/event snapshot; no fallback |
| Attendance Policy resolver | Uses Work Plan Shift as policy match dimension | KEEP AS FILTER ONLY |
| Payroll V2 readiness | Requires Assignment default Shift and measures Assignment fallback days | MIGRATE to Employee roster coverage/unresolved metrics |
| Payroll calculation | Some paths still resolve live Assignment fallback | MIGRATE to event snapshot/employee roster source while preserving approved payroll history |
| Reports/dashboard/data quality | Joins Assignment Shift or checks Site availability | MIGRATE current views/checks; KEEP immutable Shift labels as historical display |
| Employee/Supervisor portal | Displays live Work Plan/Assignment Shift | MIGRATE live source to canonical roster; KEEP Shift label as display context |
| Patrol Ops | Selects routes/tours using Assignment Shift | MIGRATE source to Employee Work Plan for date; Site remains filter/context |
| Communication | Builds Shift rooms/scope from Assignment Shift | MIGRATE active context to Employee Work Plan; room Shift key remains display/filter context if product still needs it |
| Notification | No canonical Shift-change notification found | NOT APPLICABLE in R1A; candidate requirement for later phase |
| External Shift API | No dedicated external Shift API found | NOT APPLICABLE; do not invent one during correction |
| Roster CSV import | Imports `assignment_id`, date, and optional `shift_id` | MIGRATE contract to canonical Employee identity/date/Shift with dry-run |
| Report/export Shift columns | Labels generated from Assignment/live resolver or snapshots | MIGRATE current source; KEEP historical snapshot labels |
| Schema ensure/migrations | Creates/ensures Assignment, pending, Site availability, and roster fields/indexes | KEEP compatibility through R1H; add only minimal R1B hardening |
| Shift reference counter/delete guard | Counts Assignment/Site/Roster/snapshot references | KEEP AS HISTORICAL through migration; reduce only after R1H cleanup |
| Seeds/fixtures | Tests seed Site availability and Assignment Shift | MIGRATE fixtures phase-by-phase; preserve explicit legacy migration fixtures |
| Documentation | Several roadmaps describe Site/Assignment authority | DEPRECATE as previous architecture; update authoritative docs without erasing history |

### Test Impact

| Test area | Decision |
|---|---|
| SHIFT-1 Shift Master hardening | KEEP; owner/isolation/reference-safety remains valid |
| SHIFT-2 Assignment/Site Shift hardening | KEEP AS HISTORICAL compatibility evidence, then rewrite active expectations for independence |
| SHIFT-3 resolver tests | MIGRATE expected chain from Roster/Assignment to Roster/unresolved |
| SHIFT-4 Attendance snapshots/overnight/idempotency | KEEP; rerun in R1E with Employee-centric fixture |
| Roster/Work Plan tests | MIGRATE from Assignment-driven to Employee-driven setup |
| Movement/Rehire tests | MIGRATE to assert that movement does not change Employee Shift |
| Site UI marker tests | MIGRATE in R1F to assert absence of Shift controls |
| Assignment data-quality tests | KEEP legacy migration checks until R1H; add Employee roster quality checks |
| Patrol/communication/report tests | MIGRATE source fixtures to Employee Roster/Work Plan |
| Security tests | EXTEND with cross-tenant Employee/Shift and scoped bulk authorization |

No tests or fixtures were changed in R1A.

## Data Migration Impact

### Canonical Identity and Model Preparation — R1B

1. Inventory `employee_rosters.employee_id` against `employee_user_id` using the
   existing canonical email/identity bridge.
2. Report missing, ambiguous, cross-tenant, inactive, and duplicate employee/date
   mappings; do not guess ambiguous identities.
3. Backfill only deterministic `employee_id` mappings.
4. Add service-level conflict and tenant guards, then a canonical employee/date unique
   constraint after duplicate remediation.
5. Preserve nullable Assignment/Site/Client context and all historical/audit fields.

### Assignment Shift Migration — R1C

Migration input is every legacy Assignment or pending Assignment with `shift_id`.
The migration must run as an explicit dry-run first and produce one candidate per
Employee and business date in a bounded, operator-approved effective window.

```text
Assignment.employee + [start_date, effective end/horizon] + shift_id
  -> individual employee_rosters rows
```

Rules:

- an existing Employee roster for the date always wins;
- never overwrite an existing roster, including unlocked rows;
- Assignment Shift fills only an otherwise missing Employee/date;
- overlapping effective Assignments produce a conflict, not a nondeterministic winner;
- an inactive Shift produces a warning for historical readability and cannot be used
  for a new future schedule without operator correction;
- missing or ambiguous Employee produces an orphan result;
- missing Shift produces an orphan result;
- any Employee/Assignment/Shift tenant mismatch stops that tenant migration batch;
- pending Assignment Shift is reported and migrated only after its Employee identity
  is deterministic;
- open-ended Assignment ranges must use an explicit cutover/future horizon; the
  migration must not generate an unbounded number of daily rows;
- daily expansion intentionally preserves the old effective-period fallback behavior,
  including dates previously treated as working dates, unless an existing roster
  already provides an off-day/override;
- migration rows carry a stable batch id, source reference, reason, actor, and
  idempotency key so the same batch cannot duplicate records.

### Site Shift Handling — R1C/R1F

`site_shift_availability` and Site default Shift are never automatically assigned to
Employees. They become a read-only migration review:

- Site and mapped Shift;
- active Employee count at the Site;
- current assigned/unassigned Employee roster count;
- candidate bulk action for operator review.

Site data may be used only to filter Employees for a later bulk operation. Execution
must still create individual Employee roster records.

### Reconciliation, Checksum, and Rollback

Each migration batch must record:

- source Assignment count and stable source checksum;
- expanded candidate Employee/date count;
- created, existing-roster-wins, conflict, warning, orphan, skipped, and failed counts;
- per-row source Assignment id, Employee id, date, Shift id, and result;
- tenant-level checksum proving:

```text
candidate = created + existing + conflict + warning/orphan/skipped/failed
```

Cutover is blocked until there are no unexplained rows and all cross-tenant findings
are zero.

Rollback must delete only untouched roster rows created by the exact migration batch.
Rows that have been locked, manually changed, or referenced by a new Attendance
snapshot after cutover are not deleted automatically; they are reported for explicit
operator handling. Restoring old runtime requires deploying the previous resolver
release/configuration and never mutating SHIFT-4 historical event snapshots.

## Compatibility Strategy

Compatibility is phase-bound:

1. **R1A:** documentation only; existing runtime remains unchanged.
2. **R1B:** harden Employee Roster writes while legacy Assignment/Site columns remain.
3. **R1C:** dry-run, migrate, checksum, and rehearse rollback; existing roster wins.
4. **R1D:** cut over the one canonical resolver to Roster then unresolved. Assignment
   and Site are not retained as silent fallbacks.
5. **R1E:** verify self-service, overnight, manual Attendance, correction,
   idempotency, snapshot authority, historical read, payroll/report compatibility.
6. **R1F:** remove Shift controls from Site and Assignment UI/API and emit explicit
   compatibility warnings for deprecated payload fields.
7. **R1G:** introduce Employee-filtered bulk preview/dry-run/execution with one result
   per Employee/date and batch audit.
8. **R1H:** remove legacy columns/table/contracts only after reference counts are zero,
   migration rehearsal passes, full regression passes, and rollback evidence exists.

During transition:

- old fields remain readable for migration/report diagnostics but are not copied into
  new Employee schedules;
- new Employee roster writes do not dual-write Assignment or Site Shift;
- historical Attendance and approved Payroll snapshots are never recalculated from
  the live master merely because the architecture changed;
- current report/portal displays must identify whether a Shift came from an immutable
  snapshot, Employee roster, or unresolved state;
- Site and Assignment remain valid scope/filter/display context.

## Risk Register

| ID | Severity | Risk | Phase/Owner | Required mitigation |
|---|---|---|---|---|
| R1-S0-01 | S0 | Resolver cutover silently changes missing schedules into a guessed Shift | R1D | Roster then explicit unresolved; no Assignment/Site/default/hardcoded fallback |
| R1-S0-02 | S0 | Cross-tenant Employee/Shift migration | R1B/R1C | Tenant guard per row; stop entire tenant batch on mismatch; security tests |
| R1-S0-03 | S0 | Historical Attendance changes after migration/master edit | R1E | Preserve SHIFT-4 immutable event/legacy snapshots; snapshot-first calculation |
| R1-S1-01 | S1 | Current roster service still requires Assignment and Site availability | R1B | Employee-centric payload/validation; optional captured context only |
| R1-S1-02 | S1 | `employee_id`/`employee_user_id` ambiguity creates duplicate schedules | R1B | Deterministic identity report, remediation, canonical employee/date uniqueness |
| R1-S1-03 | S1 | Overlapping Assignments create competing migration rows | R1C | Conflict result; never select by ordering; operator resolution |
| R1-S1-04 | S1 | Open-ended Assignment causes unbounded daily expansion | R1C | Explicit history/cutover/future horizon and capacity preview |
| R1-S1-05 | S1 | Existing roster is overwritten by backfill/sync | R1B/R1C | Existing roster always wins; idempotent insert-only migration |
| R1-S1-06 | S1 | Inactive/orphan Shift loses historical meaning | R1B/R1C | Allow historical display; reject new assignment; warning/orphan report |
| R1-S1-07 | S1 | Dual sources drift before cleanup | R1C–R1H | Define read/write authority per phase; no new Assignment/Site dual-write |
| R1-S1-08 | S1 | Patrol, communication, reports, or payroll keep reading Assignment Shift | R1D–R1F | Consumer inventory gate and source-provenance regression tests |
| R1-S1-09 | S1 | Schedule sync overwrites employee decisions or falls back to Assignment | R1B/R1D | Explicit Employee/Shift mapping, conflict result, no overwrite/fallback |
| R1-S1-10 | S1 | Daily roster volume degrades query/bulk performance | R1B/R1G | Employee/date unique index, tenant/date indexes, bounded batches, load test |
| R1-S1-11 | S1 | Rollback deletes rows already used by Attendance | R1C/R1E | Batch-scoped conditional rollback; preserve locked/modified/referenced rows |
| R1-S2-01 | S2 | Policy `shift_id` is incorrectly removed as if it owns schedule | R1F/R1H | Keep it as policy applicability filter; document ownership boundary |
| R1-S2-02 | S2 | Site filter is mistaken for Site Shift ownership in bulk UI | R1G | Preview individual Employee/date records; never persist `site_id + shift_id` |
| R1-S2-03 | S2 | Previous architecture docs/tests mislead future work | All | Mark historical decisions; make this ADR section authoritative |

## SHIFT-R1 Progress Tracker

# SHIFT-R1 — Employee-Centric Architecture Correction

## Overall Status

- Previous completed phase: SHIFT-4
- Previous architecture status: Completed and retained as historical record
- Correction status: Completed
- Current correction phase: SHIFT-R1H completed
- Architecture: Employee-centric, canonical `employee_rosters`
- Resolver target: Employee Roster by business date -> unresolved
- Last updated: 2026-07-19
- Updated by: Codex

## Phase Summary

| Phase | Scope | Status | Progress | Test Result | Notes |
|---|---|---|---:|---|---|
| SHIFT-R1A | Impact Audit and Decision Lock | Completed | 100% | Read-only audit; no runtime test required | Repository/schema/data audit completed; decisions, migration, compatibility, and risks locked |
| SHIFT-R1B | Employee Shift Canonical Model | Completed | 100% | 54 PASS completion gate; 24 PASS/6 documented baseline debt | Canonical identity, unique Employee/date, independent write, sync/import/history guards |
| SHIFT-R1C | Data Migration | Completed | 100% | 61 PASS | Dry-run-first Assignment backfill, checksum, batch audit, Site review-only, guarded rollback |
| SHIFT-R1D | Resolver Cutover | Completed | 100% | 68 PASS | Same resolver cut over to Roster then explicit unresolved; no legacy Shift fallback |
| SHIFT-R1E | Attendance Compatibility | Completed | 100% | 76 PASS | Roster/snapshot-only Attendance, overnight/manual/correction parity, historical immutability |
| SHIFT-R1F | Site/Assignment Deprecation | Completed | 100% | 89 PASS; 3 known unrelated tests deselected | Shift ownership removed from active Site/Assignment UI and write contracts; legacy fields remain read-only |
| SHIFT-R1G | Bulk Employee Shift | Completed | 100% | 97 PASS; 3 known unrelated tests deselected | Employee-filtered dry-run/checksum/apply, individual roster writes, canonical copy/import, batch audit |
| SHIFT-R1H | Schema Contract Cleanup | Completed | 100% | 108 PASS across R1H/full Shift/Attendance/data-quality gates | Zero-use gate, checksum rehearsal, physical cleanup, rollback, FK verification |

### SHIFT-R1A Completion Evidence

- [x] Site, Branch, Assignment, Employee, Roster, Attendance, Attendance Policy,
  Payroll, reports, portal, API, import/export, background jobs, tests, and migrations
  were audited.
- [x] Site/Assignment dependency inventory and classifications were recorded.
- [x] Existing `employee_rosters` was selected and justified as canonical model.
- [x] Resolver target was locked without creating a parallel resolver.
- [x] Assignment Shift migration, Site review-only handling, checksums, conflicts,
  idempotency, and rollback strategy were documented.
- [x] Compatibility phases and risk register were documented.
- [x] Runtime, schema, UI, migration, tests, fixtures, and data were not changed.

### Next Recommended Step

> SHIFT-R1A recommendation fulfilled by SHIFT-R1B. See the SHIFT-R1B completion
> record below for the current single next recommendation.

### SHIFT-R1B Completion Checklist

- [x] Existing `employee_rosters` remains the only Employee Shift model.
- [x] `tenant_id + employee_id + roster_date` is the canonical ownership key.
- [x] `employee_user_id` remains a backward-compatible, deterministic identity bridge.
- [x] Missing, ambiguous, inactive, and cross-tenant Employee mappings are rejected.
- [x] Deterministic backfill does not use Assignment and does not guess ambiguous rows.
- [x] Canonical Employee/date uniqueness is enforced by service and database.
- [x] Roster can be created without Assignment, Site, or Client.
- [x] Shift must be explicit, existing, active, and tenant-compatible.
- [x] Global active Shift remains eligible under the existing global policy.
- [x] Site Shift availability is no longer roster validation authority.
- [x] Optional Assignment/Site/Client context is validated for identity, tenant, and
  relationship consistency.
- [x] Locked and Attendance-referenced roster rows cannot be overwritten.
- [x] Import, sync, bulk, migration, copy, and system sources cannot overwrite an
  existing roster.
- [x] Schedule sync no longer uses Assignment Shift fallback and is idempotent.
- [x] Roster writes preserve source, note/reason, create/update actor, timestamps, and
  Shift before/after audit evidence.
- [x] Roster lock produces row-level audit evidence.
- [x] Data-quality diagnostics cover all SHIFT-R1B categories.
- [x] SHIFT-1–SHIFT-4 and Attendance regression completion gate passed.

---

## SHIFT-R1B Completion Record

### Status

- Status: Completed and verified
- Started: 2026-07-19
- Completed: 2026-07-19
- Progress: 100%
- Branch: current working tree
- Commit: not committed
- Executor: Codex
- Next phase was not started.

### Canonical Model

The canonical write key is now:

```text
tenant_id + employee_id + roster_date -> shift_id
```

`employee_rosters` remains the only Employee Shift model. No
`employee_shift_assignments`, `employee_shifts`, or other parallel table/resolver was
created.

Canonical writes require:

- a valid active tenant;
- a deterministic canonical Employee and compatibility user mapping;
- an active Employee for a new/changed schedule;
- an explicit existing active Shift that is global or owned by the same tenant;
- a valid business/roster date;
- no conflicting canonical Employee/date row.

Assignment, Site, and Client are optional captured context. They neither supply the
Shift nor decide whether an Employee may use it. Site availability is informational
compatibility data only.

### Identity Backfill

The bridge is deterministic in both directions:

```text
employee_user_id
  -> users.email
  -> employees.email and/or employee_employments.work_email
  -> exactly one employees.id
```

The reverse Employee-to-user mapping must also resolve exactly once. Missing or
multiple matches remain unresolved and are reported; query ordering is never used to
select a candidate.

Local database result:

| Identity operation | Count |
|---|---:|
| Existing roster rows scanned for missing `employee_id` | 0 |
| Deterministically backfilled | 0 |
| Missing mapping | 0 |
| Ambiguous mapping | 0 |
| Cross-tenant mapping | 0 |

Assignment is no longer used by the roster identity backfill.

### Database Changes

All changes are additive and idempotent:

- added nullable `employee_rosters.updated_by_user_id`;
- added lookup index
  `idx_employee_rosters_tenant_employee_date(tenant_id, employee_id, roster_date)`;
- added partial unique index
  `uq_employee_rosters_tenant_employee_date` for rows with non-null tenant/Employee;
- retained the existing `employee_user_id + roster_date` compatibility unique
  constraint and all Assignment/Site/Client columns;
- created the unique index only after deterministic backfill and a duplicate
  diagnostic returned clean.

No table or column was dropped. No Assignment Shift or Site Shift data was migrated.

Rollback:

- deploy the pre-R1B application code;
- drop only `uq_employee_rosters_tenant_employee_date` and
  `idx_employee_rosters_tenant_employee_date` if a schema rollback is explicitly
  required;
- the additive nullable `updated_by_user_id` column may safely remain because old code
  ignores it;
- deterministic `employee_id` backfills are non-destructive; local execution changed
  zero rows.

### Service Contract Changes

- `_roster_payload_from_form` and `_roster_payload_from_values` accept canonical
  `employee_id`, explicit Shift/date/status/source/note, and optional operational
  context.
- The legacy Assignment-based form is retained as a compatibility adapter, but it may
  only supply Employee/context; it cannot supply a fallback Shift.
- `_validate_employee_roster_payload_with_conn` validates tenant, Employee, user
  bridge, Shift, work-mode policy, and optional context without Site availability.
- `_upsert_employee_roster` resolves existing rows by the canonical key, checks the
  compatibility key, relies on database uniqueness for race protection, supports an
  optional optimistic `expected_updated_at`, and prevents non-manual or
  Attendance-referenced overwrite.
- `_list_employee_rosters` supports canonical `employee_id` filtering and uses strict
  roster tenant scope.
- `_sync_employee_schedules_to_rosters` maps Employee directly, requires explicit
  Shift name/time resolution, never reads `assignments.shift_id`, never overwrites an
  existing roster, and records per-row audit evidence.
- The CSV compatibility adapter still accepts `assignment_id` until the R1G redesign,
  but every row passes the same canonical service validation and existing-row guard.

### Files Changed

- `app.py`
- `tests/test_shift_employee_canonical_r1b.py`
- `docs/90-ARCHIVE/superseded-audits/shift/SHIFT_MANAGEMENT_CURRENT_STATE_AUDIT.md`
- `presensi.db` received the additive idempotent schema changes described above.

### Data-Quality Findings

Local `presensi.db` after the additive schema ensure:

| Check | Severity | Count |
|---|---|---:|
| Roster without deterministic user mapping | Blocker | 0 |
| Ambiguous user-to-Employee mapping | Blocker | 0 |
| Roster without canonical `employee_id` | Blocker | 0 |
| Duplicate tenant/Employee/date | Blocker | 0 |
| Employee/roster tenant mismatch | Blocker | 0 |
| Missing Shift | Blocker | 0 |
| Inactive Shift on future roster | Blocker | 0 |
| Inactive Shift on historical roster | Info | 0 |
| Cross-tenant Shift | Blocker | 0 |
| Assignment identity/context mismatch | Blocker | 0 |
| Site/Client operational context mismatch | Blocker | 0 |
| Roster referenced by Attendance snapshot | Info | 0 |
| Unlocked roster overwrite exposure | Warning | 0 |
| Legacy Site availability difference | Info only | 0 |

Overall Work Plan report: 0 blockers and 1 warning. The one warning is an existing
active Assignment without `shift_id` (`assignment_id=6`); it is not a roster-model
blocker and is intentionally deferred to the R1C migration/readiness flow. The legacy
`employee_schedules` table currently contains zero rows.

No ambiguous data was auto-fixed.

### Tests Executed

| Test / Command | Result | Notes |
|---|---|---|
| `tests/test_shift_employee_canonical_r1b.py` | PASS | 10 passed |
| R1B + SHIFT-1–SHIFT-4 + Attendance/Work Plan completion gate | PASS | 54 passed |
| SHIFT-1–SHIFT-4 focused historical compatibility set | PASS | 37 passed |
| Legacy baseline filtered roster/work-plan suite | PARTIAL | 24 passed, 6 failed |
| `python3 -m py_compile app.py` | PASS | Syntax valid |

R1B coverage includes deterministic identity, ambiguity, inactive Employee, tenant
isolation, global/tenant Shift behavior, canonical uniqueness and raw insert race,
context independence, historical inactive Shift reads, lock/snapshot overwrite
protection, sync idempotency/no fallback, import adapter protection, audit metadata,
and data-quality keys.

### Regression Results

The authoritative completion gate passed all 54 tests, including:

- Shift Master tenant/security/reference behavior;
- SHIFT-2 historical Assignment/Site compatibility tests;
- SHIFT-3 resolver behavior, which intentionally remains unchanged until R1D;
- SHIFT-4 canonical Attendance writer, overnight business date, immutable snapshot,
  manual Attendance, correction, and idempotency;
- Attendance calculation and Work Plan/Roster behavior.

The filtered legacy baseline produced six failures:

- three pre-existing UI marker debts for Policies, Employee List, and removed roster
  bulk marker layout, unrelated to R1B runtime;
- two old roster fixtures contain a User/Assignment but no canonical Employee, now
  correctly rejected as `missing mapping`;
- one old fixture inserts an Employee with null `tenant_id`, now correctly rejected by
  canonical tenant isolation.

Those tests were not weakened or edited merely to pass. Their invalid legacy fixture
assumptions are recorded as contract migration debt.

### Compatibility Preserved

- `employee_user_id`, Assignment/Site/Client context columns, Assignment Shift, and
  Site availability schema remain present.
- Existing Assignment-first UI can submit through the compatibility adapter when its
  Employee identity is valid and Shift is explicit.
- The canonical Work Plan resolver still has its previous Roster-then-Assignment
  runtime chain until R1D; no resolver cutover occurred.
- Attendance runtime, immutable snapshots, overnight behavior, manual Attendance,
  corrections, Payroll, and Reports were not changed.
- Historical roster rows remain readable even if Employee or Shift later becomes
  inactive.
- Existing Roster always wins against import, sync, backfill, or other non-manual
  sources.

### Deferred Items

- migrate `assignments.shift_id` into individual Employee/date roster rows — R1C;
- produce Site Shift review-only migration candidates — R1C;
- remove Assignment fallback from the canonical resolver — R1D;
- rerun full Attendance compatibility after resolver cutover — R1E;
- remove Site/Assignment Shift UI/API inputs — R1F;
- redesign bulk and CSV UI around Employee selection, preview, dry-run, batch id, and
  per-row results — R1G;
- drop legacy columns/table contracts — R1H.

No deferred item above was started in R1B.

### Risks Remaining

- `employee_user_id` remains physically NOT NULL, so an Employee without one
  deterministic account cannot receive a roster until the compatibility contract is
  redesigned or the identity is repaired.
- Manual updates without `expected_updated_at` still use conflict checks and database
  uniqueness but do not receive full optimistic concurrency protection from the
  legacy UI; the service accepts the token when supplied.
- Daily Employee roster volume needs bounded bulk operations and load testing in R1G.
- Legacy invalid fixtures and external SQL writers can bypass service validation;
  database uniqueness and the expanded data-quality report remain the safety net.
- Assignment fallback remains live only because resolver cutover is explicitly outside
  R1B.

### Next Recommended Step

> Proceed only when separately authorized with **SHIFT-R1C — Data Migration**:
> implement dry-run and batch-audited migration of legacy Assignment Shift references
> into missing Employee/date roster rows, preserve every existing roster, report
> conflict/orphan/inactive cases, stop on cross-tenant mismatch, treat Site Shift as
> review-only, verify checksums, and rehearse rollback. Do not cut over the resolver in
> R1C.

---

## SHIFT-R1C Completion Record

### Status

- Status: Completed and verified
- Started: 2026-07-19
- Completed: 2026-07-19
- Progress: 100%
- Branch: current working tree
- Commit: not committed
- Executor: Codex
- Resolver cutover: not started
- Attendance/UI cleanup: not started

### Completed Checklist

- [x] Migration is dry-run-first and requires an explicit bounded date horizon.
- [x] Apply requires the exact dry-run batch key and source checksum.
- [x] Apply rechecks both source and result checksum under an immediate transaction.
- [x] Every Assignment Shift is expanded into individual Employee/business-date
  candidates.
- [x] Existing roster always wins and is never overwritten.
- [x] Assignment overlap is reported as conflict and never resolved by query ordering.
- [x] Missing/ambiguous Employee mapping is reported as orphan/conflict.
- [x] Missing Site or Shift is reported as orphan.
- [x] Any cross-tenant Employee/User/Site/Client/Shift finding blocks the entire batch.
- [x] Historical inactive Employee/Shift references can be preserved with warning.
- [x] Inactive Employee/Shift is not scheduled for a new/future date.
- [x] Open-ended Assignment is bounded by the operator-provided horizon.
- [x] Site Shift and pending Assignment Shift are review-only and never auto-assigned.
- [x] Migration batch and per-row result are persisted with stable checksums.
- [x] Replaying a completed batch is idempotent and creates no duplicate roster.
- [x] Rollback deletes only untouched rows created by the exact batch.
- [x] Locked, modified, or Attendance-referenced rows are protected during rollback.
- [x] Assignment and Site Shift source data remains unchanged.
- [x] Canonical resolver remains unchanged until R1D.
- [x] R1B–SHIFT-4/Attendance regression gate passed.

### Migration Contract

The migration source is:

```text
assignments.shift_id
  + deterministic canonical Employee identity
  + intersection of Assignment effective period and explicit migration horizon
  -> one employee_rosters row per Employee/business date
```

The primary outcomes are:

| Outcome | Behavior |
|---|---|
| `candidate_create` | Eligible missing Employee/date row |
| `existing_roster_wins` | Existing row retained without mutation |
| `conflict_assignment_overlap` | No row created until operator resolves overlap |
| `orphan_identity` / `conflict_identity` | No identity guess; no row created |
| `orphan_site` / `orphan_shift` | Missing reference reported |
| `skipped_inactive_*_future` | New/future schedule rejected |
| `candidate_create_inactive_*_historical` | Historical reference may be preserved with warning |
| `cross_tenant_stop` | Entire batch blocked before any roster write |

Apply is allowed only when:

```text
dry-run batch exists
+ expected checksum matches
+ Assignment source checksum is unchanged
+ preflight result checksum is unchanged
+ cross-tenant count is zero
```

Conflict, orphan, and inactive warnings are retained as per-row results. Valid rows may
be applied as a partial migration, but no row is silently overwritten.

### Site and Pending Shift Review

`site_shift_availability` is not a migration source. The report contains:

- Site and mapped Shift;
- default/active flags;
- active Employee count at the Site;
- rostered Employee count in the selected period;
- unconsumed pending Assignment Shift references.

Its policy is explicitly:

```text
review_only_no_auto_assignment
```

No Site relation creates an Employee roster. Pending Assignment Shift is also reported
for later identity/operator handling and is not auto-expanded.

### Database Changes

Additive, idempotent changes:

- `employee_rosters.migration_batch_id`;
- `employee_rosters.source_reference`;
- index `idx_employee_rosters_migration_batch`;
- supporting audit table `shift_r1c_migration_batches`;
- supporting per-row result table `shift_r1c_migration_rows`;
- batch/status and batch/outcome indexes.

The supporting tables are migration evidence, not a second Employee Shift model.
`employee_rosters` remains the sole canonical schedule table.

No legacy column/table was dropped. `assignments.shift_id`,
`pending_employee_assignments.shift_id`, and `site_shift_availability` remain present
for compatibility and later phases.

### Checksum and Idempotency

- Source checksum uses a stable sorted projection of every eligible Assignment.
- Result checksum uses the deterministic Employee/date/Shift/outcome plan.
- Apply recomputes both inside `BEGIN IMMEDIATE`.
- Source or result drift forces a new dry-run batch.
- `batch_key` is unique and scoped to one tenant/date range.
- Repeated dry-run or repeated apply returns the existing batch result.
- Canonical database uniqueness remains the final race guard.

### Rollback

Rollback is batch-scoped and checks every created roster:

- exact `migration_batch_id`;
- exact `source='migration'`;
- exact `source_reference`;
- row has not been locked;
- `updated_at` still equals `created_at`;
- no immutable Attendance snapshot contains its `roster_id`.

Untouched rows are deleted. Protected rows remain and receive a per-row reason such as
`protected:locked`, `protected:modified`, or `protected:attendance_snapshot`.
Rollback status becomes `complete` or `partial`; it is safe to retry.

### Local Execution

Local tenant 15 was executed with explicit horizon:

```text
2026-01-01 through 2026-12-31
batch_key = shift-r1c-local-tenant15-2026
```

Dry-run:

| Metric | Result |
|---|---:|
| Batch ID | 1 |
| Status | `dry_run_completed` |
| Source Assignment with Shift | 0 |
| Candidate Employee/date | 0 |
| Existing roster wins | 0 |
| Conflict/orphan/warning/cross-tenant | 0 |
| Source checksum | `4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945` |

Apply:

| Metric | Result |
|---|---:|
| Status | `applied` |
| Created roster | 0 |
| Failed | 0 |
| Site Shift mappings auto-assigned | 0 |
| Pending Assignment Shift auto-assigned | 0 |

The zero-row result is correct: the local database has one Assignment, and it has no
`shift_id`. R1C does not infer a Shift from Site, Assignment defaults, or hardcoded
time. The existing warning for Assignment 6 therefore remains explicit and is not
silently converted.

### CLI

Two operator commands are available:

```text
flask --app app shift-r1c-migrate \
  --tenant-id ... --date-from ... --date-to ... --batch-key ...

flask --app app shift-r1c-migrate \
  --tenant-id ... --date-from ... --date-to ... --batch-key ... \
  --apply --expected-checksum ...

flask --app app shift-r1c-rollback \
  --tenant-id ... --batch-key ...
```

JSON output is supported for machine-readable migration evidence.

### Files Changed

- `app.py`
- `tests/test_shift_assignment_migration_r1c.py`
- `docs/90-ARCHIVE/superseded-audits/shift/SHIFT_MANAGEMENT_CURRENT_STATE_AUDIT.md`
- `presensi.db` received additive migration metadata schema and the zero-row local
  dry-run/apply batch.

### Tests Executed

| Test / Command | Result | Notes |
|---|---|---|
| `tests/test_shift_assignment_migration_r1c.py` | PASS | 7 passed |
| R1C + R1B + SHIFT-1–SHIFT-4 + Attendance/Work Plan gate | PASS | 61 passed |
| Local dry-run/apply with explicit checksum | PASS | Batch 1 applied, zero writes |
| `python3 -m py_compile app.py` | PASS | Syntax valid |

Focused R1C tests cover:

- existing roster wins;
- dry-run has no roster side effects;
- apply requires checksum and is idempotent;
- database/source references and Assignment source stay intact;
- overlapping Assignment conflict;
- cross-tenant whole-batch stop;
- orphan identity;
- historical versus future inactive behavior;
- source drift after dry-run;
- Site and pending Shift review-only behavior;
- rollback deletion and locked/Attendance snapshot protection.

### Compatibility Preserved

- The R1B canonical write and unique key remain active.
- Assignment Shift remains stored and readable during the compatibility window.
- Site Shift relations remain stored only for review.
- `_resolve_employee_work_plan_with_conn` still uses the SHIFT-3 chain until R1D.
- Attendance writer, immutable snapshots, overnight, manual Attendance, corrections,
  Payroll, Reports, portals, and UI were not changed.
- No R1C operation changes existing roster rows.

### Deferred Items

- remove Assignment fallback from the existing resolver — R1D;
- change live resolution to Roster then explicit unresolved — R1D;
- verify all Attendance writers/snapshots after resolver cutover — R1E;
- remove Site/Assignment Shift UI/API writes — R1F;
- Employee-centric bulk management — R1G;
- drop legacy Shift columns/relations after zero-use verification — R1H.

No deferred item above was started.

### Risks Remaining

- Local data had no Assignment Shift rows, so non-zero production migration must still
  use tenant-by-tenant dry-run review before apply.
- A 730-day hard limit prevents unbounded expansion, but large tenants still require
  capacity monitoring and smaller operational batches.
- Conflict/orphan rows require operator remediation and a new batch; they are never
  guessed.
- Partial rollback intentionally leaves locked, modified, or Attendance-referenced
  rows in place.
- Assignment fallback remains live until the separately authorized resolver cutover.

### Next Recommended Step

> Proceed only when separately authorized with **SHIFT-R1D — Resolver Cutover**:
> harden the existing `_resolve_employee_work_plan_with_conn` so live resolution is
> Employee Roster by business date followed by explicit unresolved, remove
> Assignment/Site/default/hardcoded Shift fallback, preserve resolution provenance,
> and run compatibility tests. Do not change Attendance snapshot behavior in R1D.

## SHIFT-R1D Completion Record

### Status

- Status: Completed and verified
- Started: 2026-07-19
- Completed: 2026-07-19
- Progress: 100%
- Resolver: existing `_resolve_employee_work_plan_with_conn`
- Attendance snapshot contract: unchanged
- R1E compatibility phase: not started

### Completed Checklist

- [x] Kept the existing canonical resolver; no parallel resolver was created.
- [x] Live Shift resolution now reads only `employee_rosters` for the requested
  Employee compatibility user and business date.
- [x] Removed the effective Assignment query branch from the resolver.
- [x] Assignment, Site availability/default, Client, Tenant, and hardcoded clock are
  not consulted as Shift fallback.
- [x] A missing or cancelled roster returns explicit `employee_roster_missing`.
- [x] An invalid roster remains authoritative but blocked; it never falls through to
  an Assignment Shift.
- [x] Canonical Employee presence and tenant ownership are validated on roster reads.
- [x] Existing roster operational context remains captured context only.
- [x] Resolution provenance records authority, business date, roster/source identity,
  candidate count, and `fallback_used=false`.
- [x] Historical Attendance snapshots remain readable using
  `immutable_attendance_snapshot`, including snapshots whose historical source was
  `assignment`.
- [x] Payroll compatibility columns such as `assignment_fallback_days` remain present,
  but live resolver output can no longer increment the metric.
- [x] R1D through R1B and SHIFT-1–SHIFT-4/Attendance/Work Plan regression gate passed.

### Final Resolver Contract

```text
employee_rosters(employee_user_id, business_date)
  -> valid roster and Shift: resolved from roster
  -> invalid roster: roster result with explicit blockers
  -> no active roster: employee_roster_missing
```

The missing result includes:

```json
{
  "source": "missing",
  "resolution_reason": "employee_roster_missing",
  "resolution_provenance": {
    "strategy": "employee_roster_business_date",
    "authoritative_source": "employee_rosters",
    "candidate_count": 0,
    "fallback_used": false,
    "legacy_sources_consulted": []
  }
}
```

The resolved result keeps the compatibility `resolution_reason` value
`roster_date_override`, while provenance now states the final Employee-centric
authority. This avoids an unnecessary payload break while removing the old fallback.

### Removed Runtime Branch

The canonical resolver no longer contains:

- `FROM assignments`;
- Assignment effective-period selection;
- Assignment overlap resolution;
- Assignment Shift validation;
- Site Work Mode/default Shift derivation;
- an `assignment` resolver source result.

Assignment overlap and unsafe reference checks remain in migration/data-quality
services where they are still required for R1C evidence. They are not live schedule
resolution branches.

### Attendance and Consumer Compatibility

- Attendance canonical writers continue calling the same work-plan resolver.
- Writers now require a valid Employee Roster to receive a ready schedule.
- Immutable event/attendance snapshots are not re-resolved and are not rewritten.
- Overnight, off-day, late, minimum-work, and policy calculation still consume the
  resolved roster or immutable snapshot contract.
- Attendance test fixtures were migrated from Assignment-only schedules to explicit
  business-date rosters.
- Payroll retains legacy result fields for API/database compatibility; dates without
  a roster are no longer counted as Assignment fallback working days.

Deep end-to-end Attendance, correction, Payroll, Report, and portal verification is
intentionally the separately authorized R1E scope.

### Local Cutover Audit

Read-only local result on 2026-07-19:

| Metric | Result |
|---|---:|
| Tenant | 3 |
| Employee user | 1 |
| Employee roster | 0 |
| Roster for current business date | 0 |
| Assignment Shift reference | 0 |
| Attendance snapshot | 0 |

The tenant 15 Employee user resolves as:

```text
source = missing
resolution_reason = employee_roster_missing
shift_id = null
ready = false
fallback_used = false
```

This is the intended fail-closed result. There is no Shift source that R1C could
migrate and R1D does not guess one. Operational Attendance for this Employee requires
an explicit Employee Roster before use.

### Files Changed

- `app.py`
- `tests/test_shift_resolver_cutover_r1d.py`
- `tests/test_shift_policy_resolution_shift3.py`
- `tests/test_attendance_calculation_stage5.py`
- `tests/test_workforce_saas_phase2_3_baseline.py`
- `docs/90-ARCHIVE/superseded-audits/shift/SHIFT_MANAGEMENT_CURRENT_STATE_AUDIT.md`

### Tests Executed

| Test / Command | Result | Notes |
|---|---|---|
| `tests/test_shift_resolver_cutover_r1d.py` | PASS | 7 passed |
| R1D + R1C + R1B + SHIFT-1–SHIFT-4 + Attendance/Work Plan gate | PASS | 68 passed |
| Resolver + SHIFT-3/SHIFT-4/Attendance/Work Plan fixture gate | PASS | 32 passed |
| Targeted SaaS resolver/Payroll compatibility tests | PASS | Assignment-free day counts verified |
| `python3 -m py_compile app.py` | PASS | Syntax valid |

Focused R1D tests prove:

- Assignment Shift does not resolve a missing roster;
- Site default does not resolve a missing roster;
- roster Shift remains authoritative after Assignment Shift changes;
- invalid/cancelled roster never falls through;
- cross-tenant canonical Employee on a roster is blocked;
- canonical resolver source contains no Assignment/Site availability query branch;
- immutable historical Assignment-sourced Attendance snapshots remain readable.

### Compatibility Preserved

- No database table, model, foreign key, or legacy Shift field was dropped.
- R1C migration and rollback remain available.
- Roster API/write/lock/history contracts remain unchanged.
- Resolver function name and public plan shape remain compatible.
- Existing Attendance snapshots preserve their original source and schedule values.
- Assignment/Site data remains available for operational context and later
  deprecation phases, but not as live Shift authority.

### Deferred Items

- exhaustive Attendance/self-service/manual/correction/snapshot compatibility — R1E;
- removal of Site/Assignment Shift UI/API write controls — R1F;
- Employee-centric bulk UX and command audit — R1G;
- removal of legacy Shift columns/relations after zero-use proof — R1H.

No deferred item above was started.

### Risks Remaining

- The local Employee has no current roster and is intentionally unresolved.
- Tenants must populate Employee Rosters for every required business date; gaps now
  surface instead of being hidden by Assignment.
- Older tests and UI contracts outside the R1D gate still contain documented
  pre-existing baseline debt and deprecated Assignment/Site terminology.
- Legacy report/database fields named `assignment_fallback_days` remain until a later
  compatibility cleanup, although new resolver execution leaves them at zero.

### Next Recommended Step

> Proceed only when separately authorized with **SHIFT-R1E — Attendance
> Compatibility**: verify self-service, canonical writer, manual approval,
> corrections, overnight business date, immutable snapshots, Payroll, Reports, and
> portal behavior against the roster-only resolver. Do not remove legacy UI/schema
> contracts in R1E.

## SHIFT-R1E Completion Record

### Status

- Status: Completed and verified
- Started: 2026-07-19
- Completed: 2026-07-19
- Progress: 100%
- Resolver authority: Employee Roster by business date
- Historical authority: immutable Attendance snapshot
- R1F deprecation phase: not started

### Completed Checklist

- [x] Attendance readiness blocks unresolved Employee Roster instead of warning that
  Assignment will be used as fallback.
- [x] Self-service check-in rejects an unresolved schedule before any Attendance row
  or canonical event is written.
- [x] Self-service checkout reuses the open immutable overnight snapshot when present.
- [x] Canonical writer accepts only a ready roster plan or an immutable Attendance
  snapshot.
- [x] Late/early helpers no longer load Shift Master or policy cutoff as a substitute
  for a missing scheduled start.
- [x] Manual approval requires a roster or immutable snapshot and remains pending
  without either authority.
- [x] Manual checkout can reuse the immutable check-in snapshot after roster/master
  changes.
- [x] Approved correction reuses the original immutable snapshot and does not
  re-resolve changed roster/master data.
- [x] Attendance calculation remains snapshot-first; legacy events without a snapshot
  may use the current roster but never Assignment Shift.
- [x] Work Plan Payroll summary excludes Attendance on unresolved dates and leaves
  `assignment_fallback_days` at zero.
- [x] Basic Attendance/late/absence reports use immutable snapshot or Employee Roster
  for schedule evaluation.
- [x] Current report rows expose Shift source and resolution provenance.
- [x] Employee portal Work Plan summary exposes `Roster` or `Missing`, without an
  Assignment Shift label fallback.
- [x] Existing tenant, scope, proof, anti-fraud, idempotency, correction, and snapshot
  contracts remain covered by regression tests.

### Runtime Authority

```text
Self-service / canonical writer
  -> ready Employee Roster
  -> immutable open Attendance snapshot for checkout
  -> otherwise reject before write

Manual approval / correction
  -> existing immutable Attendance snapshot
  -> ready Employee Roster when no snapshot exists
  -> otherwise remain pending / reject materialization

Calculation / report
  -> immutable event or legacy Attendance snapshot
  -> current Employee Roster only for legacy rows without snapshot
  -> explicit unresolved
```

Assignment remains valid operational context for Site, Client, placement, and scope
filtering. Its `shift_id` is not read as a schedule authority in these R1E paths.

### Hidden Fallbacks Removed

- `_work_plan_assignment_context` no longer merges Shift fields from Assignment.
- `_late_cutoff_minutes_for_assignment` requires an explicit scheduled start and no
  longer loads Shift Master or policy cutoff when it is missing.
- `_calculate_attendance_summary_by_work_plan_cycle` intersects Attendance dates with
  ready roster working dates even when coverage is empty.
- Attendance check-in policy resolution uses Work Plan Shift, not Assignment Shift.
- Basic report lateness uses Attendance snapshot/roster schedule context.
- Absence report iterates ready roster working dates instead of active Assignment
  dates.

The legacy baseline payroll function remains available as a compatibility calculation
source behind its existing cutover setting. The canonical Work Plan result is now
roster-only, and approved historical Payroll rows are not rewritten.

### Historical Immutability

Tests modify or remove the live roster and change Shift Master after Attendance is
written. The resulting manual checkout, correction event, calculation, and report
continue using the original:

- Shift id;
- scheduled start/end;
- overnight/off-day flags;
- policy/grace/minimum-work values;
- resolution provenance.

Historical snapshots whose source value is `assignment` remain readable as historical
evidence. This does not reactivate Assignment as a live resolver source.

### Report and Portal Source Contract

Current Attendance and late report rows now expose:

```text
shift_id
shift_name
schedule_source = immutable_snapshot | roster | missing
resolution_provenance
```

Absence rows are emitted only for ready, non-off-day Employee Rosters. Employee portal
Work Plan summary continues to expose `source`, `source_label`, Shift, time, and
readiness from the canonical resolver.

### Files Changed

- `app.py`
- `tests/test_shift_attendance_compatibility_r1e.py`
- `tests/test_attendance_payroll_integration.py`
- `docs/90-ARCHIVE/superseded-audits/shift/SHIFT_MANAGEMENT_CURRENT_STATE_AUDIT.md`

### Tests Executed

| Test / Command | Result | Notes |
|---|---|---|
| `tests/test_shift_attendance_compatibility_r1e.py` | PASS | 8 passed |
| R1E + R1D + R1C + R1B + SHIFT-1–SHIFT-4 + Attendance/Work Plan gate | PASS | 76 passed |
| Extended Attendance context/event/correction/downstream/parity/integration/portal gate | PASS | 38 passed; 3 unrelated legacy endpoint tests deselected |
| `python3 -m py_compile app.py` | PASS | Syntax valid |

The three deselected legacy tests fail on existing route authorization/CSV document
header expectations, not on Shift resolution, snapshots, roster coverage, or R1E
runtime behavior. They remain baseline debt outside this phase.

Focused R1E tests prove:

- readiness and canonical writer fail closed without roster;
- rejected writer/manual operations leave no partial Attendance side effect;
- manual checkout and correction reuse immutable snapshots;
- report lateness survives Assignment/Shift Master mutation;
- absence and Payroll Work Plan counts use only roster dates;
- portal source is roster or unresolved.

### Local Audit

Read-only local audit:

| Metric | Result |
|---|---:|
| Employee roster | 0 |
| Attendance legacy row | 0 |
| Attendance canonical event | 0 |
| Manual request | 0 |
| Correction request | 0 |
| Canonical writer feature enabled | Yes |
| Canonical writer blocker/warning | 0 / 0 |
| Correction data-quality blocker/warning | 0 / 0 |

The local Employee remains explicitly unresolved because no roster exists. R1E does
not synthesize a Shift or write test Attendance into the local database.

### Compatibility Preserved

- Attendance and Attendance Event tables were not dropped or rewritten.
- Existing snapshot JSON and scheduled Shift columns remain readable.
- Overnight business-date lookup remains snapshot-first.
- Idempotency replay remains before writer validation.
- Assignment/Site context and legacy schema remain available through R1F/R1H.
- No Site/Assignment UI/API Shift control was removed in R1E.
- No historical Attendance or approved Payroll row was recalculated in place.

### Deferred Items

- remove/deprecate Site and Assignment Shift UI/API inputs — R1F;
- migrate Employee-centric bulk roster UX/contracts — R1G;
- drop legacy Shift schema/contracts after zero-use proof — R1H;
- resolve unrelated legacy route authorization and CSV header baseline debt outside
  the Shift correction scope.

No R1F, R1G, or R1H work was started.

### Risks Remaining

- Tenant 15 still requires an explicit current Employee Roster before Attendance can
  be used.
- Legacy Attendance rows without immutable snapshots use the current roster and emit
  `legacy_backfill_live_resolver`; they cannot reconstruct a schedule that was never
  captured.
- Legacy payroll/report compatibility fields retain old names until later cleanup.
- Patrol and Communication still have separate Assignment Shift dependencies recorded
  in the architecture audit; they are not Attendance runtime authority and remain for
  their designated migration/deprecation work.

### Next Recommended Step

> Proceed only when separately authorized with **SHIFT-R1F — Site and Assignment
> UI/API Deprecation**: remove Shift ownership controls and labels from Site and
> Assignment forms/routes/payloads, return explicit compatibility warnings for
> deprecated inputs, preserve read-only migration evidence, and do not drop schema.

## SHIFT-R1F Completion Record

Status: **Completed on 2026-07-19**

Scope completed:

- [x] remove Shift availability/default controls from create/edit Site forms;
- [x] remove Site Shift count label from the Site list;
- [x] stop active Site create/update routes from parsing or replacing
  `site_shift_availability`;
- [x] remove Shift controls, labels, legacy values, and filtering JavaScript from
  create/edit/list Assignment UI;
- [x] stop Assignment create from persisting submitted or Site-default Shift;
- [x] preserve an existing `assignments.shift_id` unchanged during ordinary edit as
  read-only migration evidence;
- [x] stop pending Assignment creation from writing or propagating Shift;
- [x] ignore legacy `shift_id`, `available_shift_ids`, and `default_shift_id`
  payloads with explicit compatibility warnings;
- [x] keep Work Mode, Site, job title, period, status, and Assignment history logic
  unchanged;
- [x] retain legacy database columns, foreign keys, tables, readers, and diagnostic
  helpers until SHIFT-R1H;
- [x] add deprecation and no-dual-write regression coverage.

### Contract After R1F

| Surface | Active behavior |
|---|---|
| Site UI | No Shift selector, default radio, count, label, or badge |
| Site create/update | Legacy Shift fields are ignored; existing availability rows are not replaced |
| Assignment UI | No Shift selector, label, value, badge, or Site-filtering JavaScript |
| Assignment create/service | `shift_id` and Site default are not materialized; new row stores `NULL` |
| Assignment update/service | Legacy Shift remains unchanged as migration evidence; submitted replacement is ignored |
| Pending Assignment | Legacy column remains, but new rows store `NULL` and consumption cannot propagate Shift |
| Compatibility warning | HTML endpoints flash a deprecation warning; service callers receive `compatibility_warnings` and the audit event includes them |
| Canonical schedule | Employee Roster remains the only current schedule owner |

No endpoint was duplicated. Existing Site and Assignment endpoint URLs remain active;
only their deprecated Shift input contract changed. Legacy database objects remain
available for migration/report diagnostics and are not used to create current
Employee schedules.

### Files Changed

- `app.py`
- `services/assignment.py`
- `templates/organization/locations/index.html`
- `templates/dashboard/admin_assignments.html`
- `tests/test_shift_site_assignment_deprecation_r1f.py`
- `tests/test_shift_assignment_site_hardening_shift2.py`
- `tests/test_workforce_saas_phase2_3_baseline.py`
- `docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md`
- `docs/90-ARCHIVE/superseded-audits/shift/SHIFT_MANAGEMENT_CURRENT_STATE_AUDIT.md`

### Verification

| Test / Command | Result | Notes |
|---|---|---|
| R1F focused deprecation/service/data-quality gate | PASS | 26 passed |
| R1F + R1E–R1B + SHIFT-1–SHIFT-4 + Attendance/Payroll gate | PASS | 89 passed; 3 known unrelated legacy tests deselected |
| Site and Assignment Jinja compilation | PASS | Both templates compiled against an isolated temporary database |
| `python3 -m py_compile app.py services/assignment.py` | PASS | Syntax valid |
| `git diff --check` | PASS | No whitespace errors |

The same three legacy tests documented in R1E remain deselected: two route
authorization expectations and one CSV first-header expectation. They are unrelated
to Site/Assignment Shift ownership and were not changed in R1F.

Focused regression proves:

- a Site default is no longer copied into a new Assignment;
- even valid, inactive, unavailable, invalid, or cross-tenant legacy Shift input is
  ignored as a deprecated field rather than becoming Assignment authority;
- cross-tenant Employee/Site validation remains enforced;
- legacy Assignment Shift evidence survives ordinary edits;
- pending Assignment writes cannot bypass deprecation;
- old payloads receive an explicit warning through both web and service/audit
  compatibility channels;
- Site and Assignment templates contain no Shift ownership controls or labels;
- active Site routes contain no availability parser or replacement call.

### Local Read-Only Audit

| Metric | Result |
|---|---:|
| `site_shift_availability` rows | 0 |
| Sites with legacy availability | 0 |
| Assignment rows with legacy `shift_id` | 0 |
| Pending Assignment rows with legacy `shift_id` | 0 |

No local operational data was updated or deleted by this audit.

### Compatibility Preserved

- Legacy schema and historical read paths remain intact until R1H.
- Existing Site availability evidence is preserved on Site edit.
- Existing Assignment Shift evidence is preserved on Assignment edit.
- Assignment history, tenant isolation, Site validation, Work Mode, and Attendance
  snapshot behavior remain intact.
- Employee Roster and Attendance contracts from R1B–R1E are unchanged.

### Deferred Items

- bulk Employee Shift management with preview/dry-run/individual records — R1G;
- verified zero-use schema and legacy contract cleanup — R1H;
- Patrol/Communication legacy Assignment Shift dependencies remain separately
  inventoried and are not current Attendance schedule authority;
- unrelated legacy route authorization and CSV header baseline debt remains outside
  the Shift correction scope.

No R1G or R1H work was started.

### Next Recommended Step

> Proceed only when separately authorized with **SHIFT-R1G — Bulk Employee Shift
> Management**: add filters, selection, preview, dry-run, individual canonical
> Employee Roster writes, and batch audit without restoring Site/Assignment Shift
> ownership.

## SHIFT-R1G Completion Record

Status: **Completed on 2026-07-19**

Scope completed:

- [x] add Site and Employee search filters without making Site a Shift owner;
- [x] replace bulk Assignment selection with canonical `employee_id` selection;
- [x] require deterministic Employee-to-user mapping and active tenant scope;
- [x] add persisted preview/dry-run with one result per Employee/date;
- [x] add source-state checksum and reject apply after roster/scope drift;
- [x] add separate apply action that creates individual `employee_rosters` rows;
- [x] preserve every existing roster, including locked rows, instead of bulk overwrite;
- [x] add idempotent replay behavior for an applied batch;
- [x] add bounded processing: maximum 100 Employee, 31 dates, and 3,100
  Employee/date candidates;
- [x] add `source_reference` batch linkage on created roster rows;
- [x] add batch-level `DRY_RUN` and `APPLY` audit events while retaining per-row
  roster audit;
- [x] migrate Copy Roster selection from Assignment to Employee;
- [x] migrate CSV import contract from `assignment_id` to `employee_id`;
- [x] return explicit deprecation errors for old bulk/copy/import Assignment payloads;
- [x] keep Site, Client, and Assignment only as optional operational context;
- [x] do not write Site availability or Assignment Shift;
- [x] initialize the additive `shift_r1g_bulk_batches` schema;
- [x] add UI/API, isolation, drift, idempotency, and compatibility regression tests.

### Contract After R1G

| Surface | Active behavior |
|---|---|
| Employee filter | Tenant-scoped active Employees with deterministic user mapping; optional Site/search filter |
| Selection | Canonical `employee_ids`; maximum 100 per batch |
| Date range | Maximum 31 dates; maximum 3,100 Employee/date candidates |
| Preview | Persisted dry-run with action/message for every Employee/date |
| Existing roster | `unchanged` or `existing_preserved`; bulk never overwrites |
| Apply | Requires the exact dry-run batch key and source checksum |
| Source drift | Any roster/scope change after preview requires a new dry-run |
| Write model | One `employee_rosters` row per tenant/Employee/date; `assignment_id = NULL` |
| Traceability | Row source `bulk_employee_shift`, batch `source_reference`, per-row audit, and batch audit |
| Replay | Applied batch returns its stored result and creates no duplicate |
| Copy | Uses `employee_ids`; source roster supplies Site/Client/Shift context |
| CSV import | Requires `employee_id, roster_date`; legacy `assignment_id` header is rejected with migration guidance |
| Site | Filter and operational context only; no Site Shift ownership |

### Batch State

R1G adds the additive `shift_r1g_bulk_batches` table:

```text
dry_run_completed -> applied
blocked           -> no apply
dry_run_completed -> source drift -> reject and create a new preview
```

Each batch stores the normalized request, preview rows, summary, checksum, actor,
status, and final apply result. This is command/audit state only; canonical schedules
remain the individual rows in `employee_rosters`.

### Files Changed

- `app.py`
- `templates/dashboard/admin_rosters.html`
- `tests/test_shift_bulk_employee_management_r1g.py`
- `tests/test_shift_employee_canonical_r1b.py`
- `tests/test_workforce_saas_phase2_3_baseline.py`
- `docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md`
- `docs/90-ARCHIVE/superseded-audits/shift/SHIFT_MANAGEMENT_CURRENT_STATE_AUDIT.md`

### Verification

| Test / Command | Result | Notes |
|---|---|---|
| `tests/test_shift_bulk_employee_management_r1g.py` | PASS | 8 passed |
| Assignment data-quality + Phase 7/7B compatibility gate | PASS | 13 passed |
| R1G + R1F–R1B + SHIFT-1–SHIFT-4 + Attendance/Payroll gate | PASS | 97 passed; 3 known unrelated legacy tests deselected |
| `python -m py_compile app.py services/assignment.py` | PASS | Syntax valid |
| `git diff --check` | PASS | No whitespace errors |

The same three legacy tests documented in R1E/R1F remain deselected: two route
authorization expectations and one CSV first-header expectation. They are unrelated
to Employee Shift bulk management.

Focused R1G regression proves:

- dry-run has no roster side effects;
- apply creates exactly one canonical row for every missing Employee/date;
- created rows do not carry Assignment ownership;
- pattern Shift order is deterministic across dates;
- existing and locked rosters win;
- checksum drift blocks stale apply;
- sequential replay is idempotent;
- tenant-crossing Employee selection and batch access fail closed;
- legacy Assignment bulk payloads and CSV headers receive explicit migration errors;
- copy and CSV import use Employee identity and leave `assignment_id` null;
- the HTTP dry-run endpoint redirects to a persisted preview;
- the UI exposes filter, checkbox selection, preview, and explicit apply.

### Local Audit

After additive schema initialization:

| Metric | Result |
|---|---:|
| Canonical Employee roster rows | 0 |
| R1G batch rows | 0 |
| Assignment rows with legacy `shift_id` | 0 |
| Site Shift availability rows | 0 |

No Employee schedule, Assignment, Site availability, Attendance, or Payroll data was
created or modified by the local audit.

### Compatibility Preserved

- Existing canonical roster records are never overwritten by a bulk process.
- Locked and Attendance-linked roster protections remain in the row writer.
- Employee/date uniqueness and tenant isolation remain enforced.
- Existing Site, Client, Work Mode, Shift Master, and Attendance snapshot contracts
  remain intact.
- Old endpoint URLs remain active; only deprecated Assignment-centric payload
  contracts return migration guidance.
- R1F deprecation remains in force: no Site or Assignment Shift write was restored.

### Deferred Items

- Assignment-centric naming in the daily roster UI may be cleaned separately; its
  backend authority and writes are already Employee/date canonical.
- unrelated legacy route authorization and CSV export-header debt remains outside
  Shift correction scope.

## SHIFT-R1H Completion Record

### Zero-Use and Cutover Evidence

The destructive migration is guarded by
`_shift_r1h_zero_use_gate_with_conn`. Apply is rejected while any of these still
contains a reference:

- `assignments.shift_id`;
- `pending_employee_assignments.shift_id`;
- `employee_employments.default_shift_id`;
- `site_shift_availability`.

Site `shift_mode`/`shift_data` metadata is not schedule authority; its values are
captured in the migration audit payload for rollback. Active runtime consumers in
Attendance policy resolution, payroll cycle resolution, communication Shift rooms,
supervisor scope, Patrol route/tour context, reports, readiness, and organization
context now resolve Shift from canonical Employee Roster by business date.

### Migration, Rehearsal, and Rollback

- Migration key: `shift-r1h-schema-contract-cleanup-v1`.
- Rehearsal executes the complete DDL inside a transaction and rolls it back before
  apply.
- Apply requires the exact preflight checksum; stale data stops execution.
- Migration state, gate evidence, schema before, schema after, and timestamps are
  stored in `shift_r1h_schema_migrations`.
- Rollback recreates Assignment/Pending foreign-key contracts, restores the removed
  Employee Employment/Site fields, recreates Site Shift availability, and restores
  archived Site metadata.
- Both apply and rollback execute `PRAGMA foreign_key_check`.

### Workspace Database Apply Evidence

| Check | Result |
|---|---|
| Zero-use blocker count | 0 |
| Source checksum | `54f25e3b8cd9da5ad479108677df53ab5f4aa55a0dceb6696417910854b0c88c` |
| Rehearsal | PASS; no persisted schema change |
| Physical cleanup | PASS |
| Post-bootstrap recreation check | PASS; removed contracts stay absent |
| Foreign-key violations | 0 |

Physically removed:

- `assignments.shift_id`;
- `pending_employee_assignments.shift_id`;
- `employee_employments.default_shift_id`;
- `sites.shift_mode`;
- `sites.shift_data`;
- table `site_shift_availability`.

Preserved:

- `employee_rosters.shift_id` as canonical Employee/date schedule;
- Attendance Shift snapshots and event evidence;
- `attendance_policies.shift_id` as policy applicability filter;
- operational/report Shift labels sourced from roster or immutable snapshot.

### Verification

| Gate | Result |
|---|---|
| Focused R1H gate | 5 passed |
| SHIFT-1–SHIFT-4 + SHIFT-R1B–R1H combined gate | 83 passed |
| Work Plan + Attendance Stage 3/5/7/8/9 | 16 passed |
| Assignment data-quality | 9 passed |
| Python compilation | PASS |
| `git diff --check` | PASS |

Total recorded R1H verification: **108 passed**, with no R1H regression failure.

### Final Contract

SHIFT-R1 is complete. Employee Roster by business date is the sole live Shift
authority. Site and Assignment remain operational context only and no longer expose,
write, or physically store a schedule-owned Shift contract.
