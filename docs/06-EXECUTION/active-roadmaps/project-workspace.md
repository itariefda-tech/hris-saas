---
title: Project Workspace Implementation Roadmap
document_type: execution
status: DRAFT_FOR_REVIEW
module: cross-domain
concern: project-workspace
owner: architecture-ui
last_verified: 2026-09-07
verified_against_commit: worktree
source_documents:
  - docs/05-MODULES/project-workspace-existing-state-audit.md
  - C:/Users/Administrator/Downloads/project-workspace-blueprint.md
code_references:
  - app.py
  - services/assignment.py
  - services/pkwt.py
  - payroll_engine.py
  - templates/dashboard/
  - static/js/
---

# Project Workspace Implementation Roadmap

## 1. Status dan tujuan

Roadmap ini menerjemahkan `Project Workspace Blueprint` menjadi urutan kerja cepat,
bertahap, dan tetap aman. Dokumen ini belum memberi otorisasi untuk memulai coding,
migration, deployment, atau perubahan production.

Target utamanya:

> Pengguna memilih Project sekali, lalu membuka aktivitas operasional di dalam konteks
> tersebut tanpa membentuk data, service, writer, atau business rule baru.

Status implementasi saat roadmap dibuat: **BELUM DIMULAI — 0/9 fase**.

Legenda progress:

- [x] selesai dan sudah mempunyai evidence;
- [ ] belum dimulai;
- `[~]` sedang dikerjakan;
- `[!]` tertahan/blocker.

Baseline perencanaan:

- [x] Existing-state audit dibaca dan dijadikan baseline fakta runtime.
- [x] Blueprint dibaca sebagai sumber desain, bukan sebagai otorisasi eksekusi.
- [x] Canonical Site, Assignment, Roster, Attendance, Work Time, dan Payroll authority
  dipetakan.
- [ ] Roadmap disetujui pengguna sebagai dasar mulai implementasi.

## 2. Kontrak arsitektur yang tidak boleh berubah

- [ ] Project Workspace hanya menjadi UI/application context dan orchestration layer.
- [ ] `sites.id`/`site_id` tetap menjadi identity Project operasional pada rollout ini.
- [ ] `clients.id` tetap owner customer/komersial yang terpisah dari Site.
- [ ] `employees.id` tetap identity Employee.
- [ ] Assignment tetap dated deployment owner melalui `assignments.employee_id` dan
  `assignments.site_id`.
- [ ] `positions.id` tetap identity Position canonical.
- [ ] `employee_rosters` tetap authority jadwal harian sesuai ADR-004.
- [ ] Attendance tetap memakai `attendance_events` dan `attendance_calculations`.
- [ ] Timesheet/Overtime approval dan lock tetap menjadi authority Work Time.
- [ ] Payroll tetap mengikuti ADR-005 dan tidak boleh melewati readiness upstream.
- [ ] Global module, URL existing, dan API existing tetap tersedia selama rollout.
- [ ] Legacy `projects.id`, `branches.id`, dan compatibility `branch_id` tidak dipakai
  sebagai identity workspace.
- [ ] Tidak membuat tabel `project_employees`, `project_rosters`, `project_attendance`,
  `project_timesheets`, `project_overtime`, atau `project_payroll`.
- [ ] Tidak membuat service bisnis kedua seperti `ProjectRosterService` atau
  `ProjectPayrollService`.

Jika satu fase ternyata membutuhkan perubahan canonical writer, schema bisnis, policy,
atau authority chain, fase tersebut harus dihentikan dan dipisahkan menjadi task baru
yang membutuhkan persetujuan pengguna. Perubahan semacam itu tidak lagi termasuk
“multi-entrypoint ringan”.

## 3. Strategi delivery cepat

Urutan delivery memakai prinsip berikut:

1. buat konteks Project yang aman dan terlihat;
2. dahulukan read-only dan domain yang service boundary-nya sudah siap;
3. gunakan deep-link atau adapter tipis sebelum mempertimbangkan ekstraksi besar;
4. jangan menyalin form, SQL, validation, atau transaction logic;
5. pertahankan filter waktu sebagai page-local state;
6. serahkan acceptance alur operasional lengkap kepada UAT manual pengguna;
7. deployment production tetap menjadi langkah terpisah setelah persetujuan eksplisit.

Target struktur konseptual, hanya dibuat bila benar-benar diperlukan:

```text
project_workspace/
├── context.py          validated URL/site context
├── permissions.py      bridge ke authorization existing
├── routes.py           page/orchestration routes
├── queries.py          read-only overview/readiness
├── adapters/           thin mapping ke owner canonical
└── viewmodels.py       Project-oriented presentation
```

Target template konseptual:

```text
templates/dashboard/projects/
├── index.html
├── _project_header.html
├── _project_sidebar.html
├── overview.html
├── workforce/
├── scheduling/
├── attendance/
├── work_time/
├── payroll/
├── reports/
└── setup/
```

Struktur final mengikuti pola repository saat implementasi; daftar ini bukan izin untuk
membuat seluruh folder di awal.

## 4. Profil verification yang disepakati

Roadmap ini sengaja tidak merencanakan full-suite pytest, browser E2E besar, atau
regression lintas seluruh aplikasi pada setiap fase. Pemeriksaan otomatis dibuat kecil
dan hanya mengikuti file/wiring yang berubah.

Pemeriksaan ringan default per fase:

- [ ] `git diff --check` untuk whitespace/patch integrity.
- [ ] syntax/import check hanya pada Python yang disentuh.
- [ ] route registration dan `url_for` smoke untuk route yang ditambah/diubah.
- [ ] template/static reference check untuk file yang disentuh.
- [ ] static guard scan agar tidak muncul legacy `projects.id`, Project-specific table,
  atau duplicate writer.
- [ ] satu happy-path local smoke dan satu fail-closed scope-mismatch smoke bila fase
  menambah route atau adapter yang membawa `site_id`.

Aturan pembatasan test:

- Tidak menjalankan seluruh suite repository secara default.
- Tidak mengulang test domain existing yang writer-nya tidak berubah.
- Tidak menjalankan banyak file pytest hanya untuk membuktikan navigation wrapper.
- Bila satu adapter membuka write existing, cukup satu focused parity smoke yang
  membuktikan delegasi ke owner canonical dan penolakan context mismatch.
- Jika pemeriksaan ringan menemukan perubahan behavior canonical, failure tidak boleh
  diabaikan; scope harus dihentikan atau verification dinaikkan secara terarah.
- UAT manual pengguna adalah acceptance gate utama untuk desktop/mobile, perpindahan
  Project, hard reload, form, dan alur operasional end-to-end.

## 5. Phase 0 — Contract freeze dan implementation boundary

Tujuan: membekukan keputusan minimum sebelum coding agar fase berikutnya tidak melebar.

- [ ] Konfirmasi label sidebar utama: `Projects`.
- [ ] Konfirmasi helper identity di header: Client dan Site tetap terlihat.
- [ ] Bekukan route namespace:
  `/dashboard/admin/projects/<site_id>/...`.
- [ ] Bekukan URL sebagai source context; session/localStorage hanya convenience.
- [ ] Bekukan rule payload mismatch: reject atau server-inject canonical `site_id`,
  tidak pernah silent cross-scope write.
- [ ] Bekukan role/resource matrix minimum: HR/Admin, Client Admin, Manager Operasional,
  Koordinator, dan Supervisor berdasarkan guard existing.
- [ ] Catat bahwa draft `site-operations-workspace-outsource.md` bukan authority baru;
  reuse hanya bagian yang konsisten dengan blueprint dan runtime terbaru.
- [ ] Tentukan feature/menu gate untuk menampilkan entry `Projects` tanpa menghapus
  navigation existing.
- [ ] Sepakati bahwa tidak ada migration data untuk Phase A–B.

Pemeriksaan ringan:

- [ ] review nama route, endpoint, permission helper, dan collision dengan route existing;
- [ ] static search memastikan belum ada workspace/tabel Project canonical yang terlewat.

Exit gate:

- [ ] kontrak singkat disetujui pengguna;
- [ ] tidak ada keputusan business/domain yang masih ambigu untuk Phase A.

## 6. Phase A — Foundation: directory, context, shell, overview

Tujuan: menghasilkan entrypoint Project yang usable dan read-only terlebih dahulu.

### Scope

- [ ] Tambah sidebar group `PROJECT OPERATIONS` dan item `Projects` dengan gate existing.
- [ ] Buat directory `/dashboard/admin/projects` dari authorized active Sites, bukan
  legacy Project rows.
- [ ] Sediakan search, Client filter, status filter, dan tombol `Open Project`.
- [ ] Buat `ProjectWorkspaceContextResolver` untuk tenant, Site, Client, permission,
  module, feature, dan resource scope.
- [ ] Buat shell Project dengan header persistent, breadcrumb, navigation section,
  `Switch Project`, `All Projects`, dan `Main HRIS`.
- [ ] Buat Overview read-only dari canonical owner queries.
- [ ] Readiness hanya computed projection; jangan membuat readiness table.
- [ ] Setiap readiness/blocker deep-link ke owner canonical.
- [ ] Tambah explicit not-found, unauthorized, empty, dan retry state.
- [ ] Pastikan URL bookmarkable dan hard reload mengembalikan Project yang sama.

### Pemeriksaan ringan

- [ ] syntax/import dan route-map smoke;
- [ ] `url_for`/template/static reference check;
- [ ] satu authorized Site GET smoke;
- [ ] satu cross-tenant/unauthorized Site denial smoke;
- [ ] static scan bahwa query directory bersumber dari `sites` dan tidak menulis data.

### UAT manual pengguna

- [ ] sidebar Projects terlihat sesuai akun;
- [ ] directory hanya menampilkan Project/Site yang boleh diakses;
- [ ] buka Project, reload, kembali ke directory, dan Switch Project;
- [ ] periksa desktop/mobile shell dan context header.

Exit gate:

- [ ] Phase A diterima manual sebelum workspace menerima action writable.

## 7. Phase B — Workforce dan Project Setup dasar

Tujuan: memberi manfaat operasional cepat melalui owner yang sudah siap dipakai ulang.

### Scope

- [ ] Workforce Overview menampilkan Employee dari Assignment efektif pada `site_id`.
- [ ] Employees menjadi project-filtered read view tanpa memindahkan Employee ownership.
- [ ] Assignment entry memakai `AssignmentService`; Client/Site berasal dari context.
- [ ] PKWT entry memakai `PkwtService` dan exact Employee/Assignment containment.
- [ ] Position menjadi filtered read/quick-link ke Organization master.
- [ ] Project Info membaca Client/Site existing tanpa tabel Project profile.
- [ ] Access & PIC membaca dan, jika action existing aman direuse, mengarah ke owner
  authorization/resource-scope existing.
- [ ] Tidak membuat `project_employee` atau `project_position` relation baru.

### Pemeriksaan ringan

- [ ] static trace Project action ke `AssignmentService`/`PkwtService`;
- [ ] one focused scope-mismatch rejection untuk Assignment context;
- [ ] check bahwa Employee lookup memakai `employees.id`, bukan User/email/name;
- [ ] route/template smoke untuk Employees, Assignment, PKWT, Position, dan Setup dasar.

### UAT manual pengguna

- [ ] Project A hanya menampilkan workforce Project A;
- [ ] Assignment form tidak meminta ulang Client/Site dan hasil muncul di global module;
- [ ] PKWT global dan Project view menunjukkan record canonical yang sama;
- [ ] Position tidak dapat dibuat sebagai master Project terpisah.

Exit gate:

- [ ] Workforce multi-entrypoint diterima tanpa duplicate record/writer.

## 8. Phase C — Scheduling dan Work Rules

Tujuan: membawa Shift, Work Mode, Roster, Rotation/Regu, dan Publication ke konteks
Project tanpa mengubah schedule authority.

### Scope

- [ ] Scheduling shell memakai Project context, sedangkan month/date tetap page-local.
- [ ] Shift Site scope memakai writer Shift existing dan canonical `SITE` owner.
- [ ] Setup → Work Rules/Shift/Work Mode/Holiday/Leave Policy/Break hanya pre-bind
  Site-scoped configuration existing.
- [ ] Roster adapter mengarah ke canonical roster command dan `employee_rosters`.
- [ ] Rotation/Regu/Bulk/Publication tetap memakai lifecycle existing.
- [ ] Jangan membuat binding, fallback, atau schedule source baru hanya untuk workspace.
- [ ] Jika roster write masih UI-coupled dan tidak dapat didelegasikan tipis, gunakan
  scoped deep-link dahulu dan tandai extraction sebagai task terpisah.

### Pemeriksaan ringan

- [ ] static trace bahwa tidak ada Project roster writer/table;
- [ ] route/form scope check memastikan `site_id` URL tidak dapat diganti payload;
- [ ] satu focused roster delegation smoke pada disposable local data bila write dibuka;
- [ ] check bahwa Roster tetap satu-satunya dated schedule authority.

### UAT manual pengguna

- [ ] Project A tidak meminta Site lagi pada flow Scheduling;
- [ ] Shift yang tersedia mengikuti owner scope existing;
- [ ] roster hasil Project entry terlihat sama di Work Schedule global;
- [ ] Rotation/Regu dan Publication mempertahankan state setelah reload.

Exit gate:

- [ ] tidak ada duplicate writer dan schedule authority tetap sesuai ADR-004.

## 9. Phase D — Attendance dan Leave

Tujuan: menyediakan Attendance operational view per Project dengan correction dan Leave
tetap dimiliki domain existing.

### Scope

- [ ] Attendance overview difilter server-side oleh exact tenant + Project Site.
- [ ] Date/business-date tetap filter lokal halaman.
- [ ] Correction/Regularization memakai writer dan audit history existing.
- [ ] Leave memakai request/approval lifecycle existing.
- [ ] Employee attendance capture tidak dipindahkan ke admin Project Workspace.
- [ ] Readiness menunjukkan blocker Assignment/Roster/Publication secara factual.

### Pemeriksaan ringan

- [ ] route/read projection smoke untuk satu Site;
- [ ] unauthorized/cross-Site request denial smoke;
- [ ] static trace correction/Leave action ke owner existing;
- [ ] check bahwa tidak ada Project attendance table/writer.

### UAT manual pengguna

- [ ] Attendance Project A tidak mencampur Project B;
- [ ] filter tanggal, reload, correction, dan Leave deep-link berfungsi;
- [ ] hasil tetap terlihat pada Attendance global.

Exit gate:

- [ ] Attendance admin entrypoint diterima tanpa mengubah capture/calculation authority.

## 10. Phase E — Work Time

Tujuan: menyediakan Timesheet, Overtime, Exceptions, dan Reconciliation per Project.

### Scope

- [ ] Period tetap page-local dan explicit pada URL/query.
- [ ] Timesheet memakai generate/review/submit/approve/reject/reopen/lock lifecycle existing.
- [ ] Overtime memakai request/calculation/approval/lock lifecycle existing.
- [ ] Exceptions dan Reconciliation tetap read projection/deep-link ke owner canonical.
- [ ] Adapter hanya menerapkan validated Project scope dan view model.
- [ ] Jika handler masih UI-coupled, gunakan scoped deep-link sampai boundary aman tersedia.

### Pemeriksaan ringan

- [ ] static trace ke Timesheet/Overtime canonical lifecycle;
- [ ] satu context-mismatch denial smoke;
- [ ] satu focused happy-path delegation smoke hanya bila workspace membuka write;
- [ ] check bahwa lock, approval, version, dan effective-period field tidak di-bypass.

### UAT manual pengguna

- [ ] list dan status Project/global konsisten;
- [ ] submit/approve/reopen/lock mengikuti permission existing;
- [ ] Exceptions/Reconciliation membawa pengguna ke owner yang benar.

Exit gate:

- [ ] Work Time entrypoint diterima tanpa owner atau calculation baru.

## 11. Phase F — Payroll

Tujuan: membuka Payroll per Project tanpa mengurangi gate finansial existing.

### Scope

- [ ] Payroll readiness membaca Roster, Attendance, Timesheet, dan Overtime canonical.
- [ ] Exact blocker ditampilkan sebelum Generate Payroll tersedia.
- [ ] Generate/review/approve/export memanggil authority resolver dan engine existing.
- [ ] Payroll profile di Setup tetap memakai owner/configuration existing.
- [ ] Approved Payroll tetap immutable sesuai contract existing.
- [ ] Tidak ada shortcut dari raw Attendance atau legacy attendance table.

### Pemeriksaan ringan minimum yang tidak boleh dihapus

- [ ] static trace ke `official_calculation_source=approved_timesheet_and_overtime`;
- [ ] blocked-readiness smoke memastikan Generate tidak tersedia/diproses;
- [ ] one focused canonical delegation smoke bila Generate dibuka dari Project;
- [ ] check bahwa tidak ada Project Payroll calculation/writer baru.

### UAT manual pengguna

- [ ] Project dengan Timesheet belum locked/Overtime pending tampil BLOCKED;
- [ ] Project siap dapat menjalankan flow canonical sesuai permission;
- [ ] hasil Project/global menunjukkan record Payroll yang sama;
- [ ] period switch tidak berpindah Project secara tersembunyi.

Exit gate:

- [ ] user menandatangani UAT Payroll; tidak cukup hanya pemeriksaan struktur.

## 12. Phase G — Reports

Tujuan: menyatukan akses laporan Project setelah query/export parity dipastikan secara
sempit pada report yang benar-benar dibuka.

### Scope

- [ ] Inventaris report pertama yang dibutuhkan untuk production cepat.
- [ ] Prioritaskan Workforce, Assignment/PKWT, Attendance, Timesheet/Overtime, lalu Payroll.
- [ ] Reuse query/export owner existing; jangan copy SQL report secara massal.
- [ ] Terapkan tenant, Client, Site, role, dan period scope yang sama dengan global view.
- [ ] Report di luar prioritas ditampilkan sebagai canonical deep-link, bukan dipaksakan
  selesai dalam release pertama.

### Pemeriksaan ringan

- [ ] compare parameter/scope mapping Project vs global untuk report yang diaktifkan;
- [ ] one authorized export smoke dan one unauthorized denial smoke;
- [ ] static check bahwa report bersifat read-only.

### UAT manual pengguna

- [ ] filter dan jumlah baris sample Project/global konsisten;
- [ ] export tidak membawa record Project/Site lain;
- [ ] format file tetap sesuai kebutuhan operasional.

Exit gate:

- [ ] hanya report yang lulus UAT dimasukkan ke release pertama.

## 13. Phase H — UAT pengguna dan production release gate

Tujuan: menutup implementasi secara cepat melalui UAT manual terarah, lalu menyiapkan
release tanpa menganggap local check sebagai bukti production.

### Final light technical check

- [ ] seluruh file yang berubah lulus syntax/import/reference check;
- [ ] route map Project tidak collision;
- [ ] scan tidak menemukan legacy Project ID atau duplicate Project writer/table;
- [ ] no unexplained error pada focused local smoke yang benar-benar dijalankan;
- [ ] daftar perubahan dan known limitation disiapkan untuk UAT.

### UAT manual pengguna

- [ ] Projects directory dan authorization;
- [ ] pilih Project sekali dan berpindah section tanpa memilih Site ulang;
- [ ] Switch Project, back, hard reload, dan multi-tab;
- [ ] Workforce/Assignment/PKWT;
- [ ] Scheduling/Roster/Publication;
- [ ] Attendance/Correction/Leave;
- [ ] Timesheet/Overtime/Exceptions/Reconciliation;
- [ ] Payroll readiness dan canonical flow;
- [ ] report/export prioritas;
- [ ] desktop dan mobile;
- [ ] sign-off atau daftar defect yang harus diperbaiki.

### Release gate

- [ ] semua defect blocker UAT ditutup;
- [ ] canonical global modules tetap tersedia;
- [ ] backup/recovery dan target preflight ditentukan bila deployment disetujui;
- [ ] pengguna memberi persetujuan eksplisit untuk commit/push/promotion/deployment;
- [ ] post-deploy HTTP, route, log, dan data-integrity smoke dijalankan secara terarah.

Deployment tidak termasuk dalam persetujuan pembuatan roadmap ini.

## 14. Urutan release tercepat yang direkomendasikan

Untuk mengejar production tanpa big-bang, gunakan tiga checkpoint:

### Checkpoint 1 — Read-only Project mode

- [ ] Phase 0 + Phase A.
- [ ] Directory, shell, context, Overview, switching.
- [ ] Tidak ada write baru dan tidak ada migration bisnis.

### Checkpoint 2 — Operational daily use

- [ ] Phase B + Phase C + Phase D.
- [ ] Workforce, Assignment/PKWT, Scheduling, Attendance.
- [ ] Writer hanya melalui owner canonical.

### Checkpoint 3 — Financial closure

- [ ] Phase E + Phase F + report prioritas Phase G.
- [ ] Work Time, Payroll, dan laporan penting.
- [ ] Membutuhkan UAT manual paling ketat karena dampak finansial.

Setiap checkpoint dapat direlease terpisah hanya setelah persetujuan pengguna; checkpoint
berikutnya tidak perlu menahan nilai operasional checkpoint sebelumnya.

## 15. Non-scope release pertama

- Membuat canonical commercial Project domain baru.
- Migrasi `sites` menjadi `projects`.
- Menghapus legacy `projects`, `branches`, atau compatibility columns.
- Menghapus global module navigation.
- Mengubah formula, approval, permission, payroll policy, atau effective-date rule.
- Menambah global persistent Employee/date/month/payroll-period context.
- Refactor besar `app.py` yang tidak langsung dibutuhkan adapter.
- Menuntaskan semua report sebelum report prioritas dapat digunakan.
- Production deployment tanpa approval terpisah.

## 16. Definition of Done roadmap

Roadmap dianggap terlaksana hanya ketika:

- [ ] Project dipilih sekali dan selalu terlihat di seluruh workspace;
- [ ] setiap route memvalidasi tenant/Site/resource scope di server;
- [ ] seluruh entrypoint tetap menuju single canonical writer;
- [ ] global module masih berfungsi sebagai fallback/power-user path;
- [ ] context mismatch gagal secara eksplisit;
- [ ] date/month/period tetap mengikuti domain masing-masing;
- [ ] UAT manual pengguna selesai untuk scope yang akan direlease;
- [ ] gap yang belum selesai dicatat, bukan disamarkan sebagai PASS;
- [ ] production release dilakukan hanya setelah authorization terpisah.

## 17. Langkah berikutnya

Priority: **P0 — review dan setujui Phase 0/Phase A**.

Alasan: Phase A memberi nilai paling cepat dengan risiko terendah karena read-only,
tidak membuat migration bisnis, dan belum membuka writer kedua. Setelah disetujui,
implementasi sebaiknya dimulai hanya dari Phase 0 lalu Phase A; fase lain tetap belum
dimulai sampai checkpoint tersebut selesai dan diterima melalui UAT manual.
