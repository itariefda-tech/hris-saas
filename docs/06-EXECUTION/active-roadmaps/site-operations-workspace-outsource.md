---
title: Outsource Site Operations Workspace
document_type: execution
status: DRAFT
module: organization-shift-work-mode
concern: outsource-site-operations-workspace
owner: organization-ui
last_verified: 2026-09-03
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - templates/organization/locations/index.html
  - services/assignment.py
  - tests/test_shift_site_assignment_deprecation_r1f.py
  - tests/test_shift_schema_contract_cleanup_r1h.py
---

# Outsource Site Operations Workspace

## Product decision

Untuk customer outsourcing, `Site = Branch = Project = Penempatan` dan Site menjadi
pintu masuk operasional. Shift dapat dibuat, dipilih, dan dikelola dari Site terpilih.
Nama Shift yang terlihat user tetap bersih, misalnya `Shift Malam`, tanpa suffix manual
seperti `Shift Malam - Papertech`; relasi Site disimpan sebagai data, bukan ditanamkan
ke nama.

HR Management, Work Rules, dan Work Schedule yang sudah ada tidak dipindahkan atau
dihapus. Workspace Site menjadi orchestration/read-model UI terhadap owner domain yang
sudah ada.

## One-page route contract

Gunakan satu page endpoint canonical:

```text
GET /admin/organization/locations?site_id=<sites.id>&section=<section>&period=<period>
```

Legacy `/dashboard/admin/sites` tetap compatibility redirect. `site_id` wajib
tenant-safe dan, untuk Client Admin, harus berada dalam Client scope actor.

`section` dibatasi ke:

```text
overview | shift | schedule | roster | attendance | timesheet | overtime
```

Hanya section aktif yang memuat query berat. Write action tetap memanggil service/domain
owner yang sesuai dan kembali ke page endpoint yang sama dengan `site_id` dan `section`
tetap tersimpan. Satu page endpoint tidak berarti satu service atau satu transaksi besar.

## UI structure

```text
Site Operations
├── Create Site + Daftar Site                  satu panel/halaman
├── [Site A] [Site B] [Site C]                 button filter, bukan navigation baru
└── Site terpilih
    ├── Overview
    ├── Shift
    ├── Schedule
    ├── Roster
    ├── Attendance
    ├── Timesheet
    └── Overtime
```

Create Site dan daftar Site digabung. Create dapat berupa collapsible panel di atas
daftar agar mobile tetap ringkas. Button Site menampilkan minimal nama Site, Client,
status, active Employee, dan roster hari ini. Klik button hanya mengganti `site_id`
filter pada endpoint yang sama. Selected state, empty state, permission denial, dan
hard reload harus deterministik.

## Shift-in-Site contract

Shift master tetap dimiliki Scheduling dan row canonical tetap berada pada `shifts`.
Site memiliki binding authoring baru yang additive:

```text
site_shift_bindings
  id
  tenant_id
  site_id          -> sites.id
  shift_id         -> shifts.id
  is_default       UI authoring default only
  is_active
  created_at / created_by_user_id
  updated_at / updated_by_user_id
  UNIQUE(site_id, shift_id)
```

Jangan menghidupkan kembali `site_shift_availability`, `sites.shift_mode`, atau
`sites.shift_data`; ketiganya adalah kontrak legacy yang telah dipensiunkan oleh
SHIFT-R1H. Binding baru hanya menentukan daftar Shift yang dapat dipilih saat membuat
schedule/roster untuk Site tersebut. Ia bukan schedule fallback dan tidak menulis
Assignment.

Create Shift dari section Site melakukan satu transaksi:

1. validasi actor, tenant, Site, jam, overnight/off-day, dan duplicate;
2. buat/reuse Shift master melalui Scheduling owner;
3. buat `site_shift_bindings` untuk Site terpilih;
4. simpan audit dan kembalikan user ke Site/section yang sama.

Display name tidak memuat nama Site. Internal `shifts.code` dibuat otomatis dan unik,
misalnya `SITE_<site_id>_SHIFT_MALAM`; code tidak perlu diedit atau dilihat operator.
Jika jam yang sama memang dipakai lintas Site, Shift dapat direuse dengan binding
terpisah. Jika jam berbeda, buat Shift master berbeda dengan display name yang sama dan
internal code berbeda.

`is_default` hanya mempermudah pilihan saat authoring. Ia tidak otomatis mengisi
jadwal Employee dan tidak boleh dibaca Attendance sebagai fallback.

## Domain ownership inside each section

| Section | UI pada Site workspace | Canonical owner/write target |
|---|---|---|
| Overview | KPI dan readiness Site | read model lintas domain |
| Shift | create/edit/bind/archive Shift Site | `shifts` + `site_shift_bindings` |
| Schedule | Rotation/Crew/template Site | Scheduling workflow existing |
| Roster | roster Employee per tanggal | `employee_rosters` sesuai ADR-004 |
| Attendance | live/report terfilter Site | Attendance owner, read-only di workspace |
| Timesheet | list/detail terfilter Site | approved/locked Timesheet owner |
| Overtime | request/evidence terfilter Site | Overtime owner |

Tidak ada copy tabel Shift, Roster, Attendance, Timesheet, atau Overtime khusus Site.
Semua query wajib memakai exact tenant + selected `site_id`; filter UI tidak boleh
menjadi satu-satunya security boundary.

## Fast delivery: two blocks only

### Block 1 — Site shell and Shift binding

- gabungkan Create + Daftar Site;
- tambah button filter Site dan section binder;
- migration additive `site_shift_bindings`;
- create/edit/bind Shift dari Site dengan nama bersih dan internal code otomatis;
- Roster selector hanya menawarkan Shift aktif yang terikat ke Site terpilih;
- pertahankan Work Rules/Work Schedule existing.

### Block 2 — Operational projections and release gate

- embed/reuse Schedule, Roster, Attendance, Timesheet, dan Overtime dengan exact
  `site_id` filter;
- permission, tenant/Client isolation, desktop/mobile, reload, empty/error state;
- regression Shift -> Roster -> Attendance -> Timesheet/Overtime -> Payroll;
- migration rehearsal, backup/recovery evidence, browser smoke, dan operator UAT.

## Acceptance gate

- Satu Site workspace URL tetap aktif saat berpindah section.
- Create Site dan list Site berada dalam satu halaman.
- Klik button Site memfilter seluruh section tanpa membuka page domain baru.
- Operator dapat membuat `Shift Malam` dari Site tanpa suffix nama Site.
- Shift Site lain tidak muncul pada Roster Site terpilih kecuali memang memiliki binding.
- Mengubah default/binding tidak mengubah roster historis atau Attendance/Payroll.
- Roster tetap satu-satunya authority schedule bertanggal.
- Existing HR Management pages dan permission tetap berfungsi.
- Tidak ada migration atau deployment production tanpa rehearsal dan authorization
  terpisah.

## Current blocker

Canonical Shift documentation dan regression saat ini secara eksplisit memensiunkan
Site Shift ownership. Implementasi requirement baru wajib mengubah kontrak tersebut
secara sadar, menambah migration baru, dan mengganti test R1F/R1H dengan regression
yang membedakan `binding authoring` dari `schedule authority`; sekadar menghapus test
lama tidak diterima.
