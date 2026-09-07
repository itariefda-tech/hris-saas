---
title: Project Workspace Implementation Roadmap
document_type: execution
status: IN_REVIEW
module: cross-domain
concern: project-workspace
owner: architecture-ui
last_verified: 2026-09-07
verified_against_commit: worktree
supersedes: []
execution_mode: BATCHED_CONTINUOUS_DELIVERY
start_authorization: START_PROJECT_WORKSPACE_REQUIRED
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
bertahap, dan tetap aman dengan model **Batched Continuous Delivery**. Dokumen ini
belum memberi otorisasi untuk memulai coding, migration, deployment, atau perubahan
production.

Target utamanya:

> Pengguna memilih Project sekali, lalu membuka aktivitas operasional di dalam konteks
> tersebut tanpa membentuk data, service, writer, atau business rule baru.

Status implementasi saat roadmap dibuat: **BELUM DIMULAI — 0/9 fase**.

Execution gate: implementasi hanya boleh dimulai setelah pengguna mengirim perintah
persis `START PROJECT WORKSPACE`. Persetujuan untuk mengedit roadmap ini bukan
persetujuan memulai implementasi.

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
- [x] Strategi Batched Continuous Delivery diterapkan pada roadmap.
- [ ] Perintah `START PROJECT WORKSPACE` diterima sebagai authorization sebelum mulai.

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

## 3. Strategi Batched Continuous Delivery

Urutan delivery memakai prinsip berikut:

1. buat konteks Project yang aman dan terlihat;
2. dahulukan read-only dan domain yang service boundary-nya sudah siap;
3. gunakan deep-link atau adapter tipis sebelum mempertimbangkan ekstraksi besar;
4. jangan menyalin form, SQL, validation, atau transaction logic;
5. pertahankan filter waktu sebagai page-local state;
6. serahkan acceptance alur operasional lengkap kepada UAT manual pengguna;
7. deployment production tetap menjadi langkah terpisah setelah persetujuan eksplisit.

Roadmap phase dipakai untuk control dan traceability, sedangkan eksekusi default
berjalan dalam logical batch berikut:

### Batch 1 — Foundation & Workforce

```text
Phase 0 → Phase A → Phase B
```

Target usable: Projects directory, Project Workspace, Overview, Workforce,
Assignment, dan PKWT.

### Batch 2 — Daily Operations

```text
Phase C → Phase D
```

Target usable: Scheduling, Roster, Shift, Attendance, Correction, dan Leave dalam
validated Project context.

### Batch 3 — Work Time & Payroll

```text
Phase E → Phase F
```

Target usable: Timesheet, Overtime, Reconciliation, dan Payroll tanpa mengubah
financial authority atau readiness gate canonical.

### Batch 4 — Reports & UAT Handoff

```text
Phase G → Phase H
```

Target usable: report prioritas, final UAT path, known limitations, dan
production-readiness handoff.

### Aturan kelanjutan otomatis

Setelah satu phase selesai, lanjut ke phase berikutnya dalam batch yang sama tanpa
meminta approval baru apabila:

- context dan kapasitas kerja masih sehat;
- perubahan tetap lokal dan berada dalam scope roadmap;
- tidak ada architecture conflict atau kebutuhan schema migration;
- tidak ada canonical writer, permission, security, atau tenant-isolation blocker;
- seluruh focused verification yang wajib untuk phase tersebut tidak mempunyai
  unexplained failure.

Batch boundary adalah clean checkpoint, bukan hard stop. Jika kapasitas masih sehat
dan batch berikutnya jelas, pekerjaan boleh langsung berlanjut. Berhenti di checkpoint
hanya jika context terlalu berat, domain berikutnya membutuhkan analisis baru yang
material, kualitas berisiko turun, atau salah satu stop condition arsitektur muncul.
Selesainya satu phase atau tulisan `Exit gate` saja bukan alasan meminta approval baru.

User approval hanya diperlukan sebelum mulai, atau kembali diperlukan bila architecture
boundary berubah, migration dibutuhkan, tindakan destructive dibutuhkan, atau deployment
akan dilakukan.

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

### Pola kerja di dalam setiap phase

```text
inspect directly relevant path
→ identify canonical reuse point
→ implement minimum adapter/UI
→ perform light verification
→ update roadmap checkbox/evidence
→ continue
```

Working UI melalui thin adapter atau safe scoped deep-link diprioritaskan dibanding
refactor internal yang panjang, selama canonical writer, security, tenant isolation,
dan single-source data tetap terjaga. Safe scoped deep-link dihitung sebagai delivery
intermediate yang sah bila UI existing belum aman untuk di-embed.

Checkbox dan evidence diperbarui segera setelah item terbukti selesai, tidak menunggu
seluruh batch, agar roadmap selalu dapat menjadi continuation state.

## 4. Profil verification yang disepakati

Roadmap ini sengaja tidak merencanakan full-suite pytest, browser E2E besar, atau
regression lintas seluruh aplikasi pada setiap fase atau batch. Pemeriksaan otomatis
dibuat kecil dan hanya mengikuti file/wiring yang berubah.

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

Batch 3 tetap lebih hati-hati karena dampak finansial Payroll, tetapi verification
tetap targeted. Memasuki Phase F saja bukan alasan menjalankan seluruh test repository.

### Continuation handoff wajib

Jika eksekusi berhenti pada clean checkpoint sebelum roadmap selesai, update checkbox
dan evidence roadmap, lalu isi blok berikut pada bagian progress aktif:

```text
LAST COMPLETED:
Batch:
Phase:
Checkbox progress:

CURRENT STATE:
- files changed
- routes added
- canonical services reused
- unresolved issue

NEXT EXACT ACTION:
...

DO NOT REDO:
...

UAT AVAILABLE NOW:
...
```

Session lanjutan membaca blueprint, active roadmap, latest Git diff, file yang berubah
pada batch sebelumnya, dan canonical domain file yang langsung relevan. Repository-wide
rediscovery tidak diulang kecuali ditemukan conflict atau baseline terbukti berubah.

### Stop conditions arsitektur

Eksekusi segera berhenti dan dilaporkan untuk keputusan pengguna jika ditemukan bahwa:

- Project harus menjadi canonical entity baru atau `sites.id` tidak lagi cukup;
- business schema migration wajib dilakukan;
- canonical writer atau Payroll authority harus diubah;
- permission existing tidak dapat menjamin tenant dan Project isolation;
- perubahan destructive atau deployment diperlukan.

Kondisi tersebut berada di luar multi-entrypoint ringan dan tidak boleh diselesaikan
dengan asumsi baru di tengah batch.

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

- [ ] kontrak singkat konsisten dengan authorization awal dan blueprint;
- [ ] tidak ada keputusan business/domain yang masih ambigu untuk Phase A.

Jika gate ini lulus, lanjut otomatis ke Phase A dalam Batch 1. Gate ini bukan permintaan
approval phase baru.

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

- [ ] Phase A lulus focused local verification tanpa scope/security failure.
- [ ] Item UAT Phase A tersedia untuk dijalankan dan gap manual dicatat sebagai
  `PENDING MANUAL`, bukan dianggap PASS.

Jika gate ini lulus dan Assignment/PKWT tetap memakai writer serta guard canonical,
lanjut otomatis ke Phase B dalam Batch 1. Manual UAT tetap dicatat untuk Phase H dan
tidak menjadi hard stop internal antar-phase.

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

- [ ] Workforce multi-entrypoint terbukti tidak membuat duplicate record/writer pada
  focused verification.

Phase B menutup Batch 1. Evaluasi capacity/risk pada clean checkpoint; lanjut ke Batch 2
tanpa approval baru jika seluruh continuation conditions tetap sehat.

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

Jika gate ini lulus, lanjut otomatis ke Phase D dalam Batch 2.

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

Phase D menutup Batch 2. Evaluasi capacity/risk pada clean checkpoint; lanjut ke Batch 3
tanpa approval baru jika seluruh continuation conditions tetap sehat.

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

Jika gate ini lulus, lanjut otomatis ke Phase F dalam Batch 3.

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

- [ ] Payroll lulus focused financial safety verification dan tidak melewati readiness,
  approval, lock, atau immutability gate canonical.
- [ ] UAT Payroll tetap berstatus `PENDING MANUAL` sampai ditandatangani pengguna pada
  Phase H; pemeriksaan struktur saja tidak boleh dilaporkan sebagai acceptance.

Phase F menutup Batch 3. Evaluasi capacity/risk pada clean checkpoint; lanjut ke Batch 4
tanpa approval baru jika seluruh continuation conditions tetap sehat. Production tetap
tidak boleh dimulai tanpa approval terpisah.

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

- [ ] hanya report yang lulus focused scope/export verification yang disiapkan sebagai
  kandidat release pertama;
- [ ] acceptance manual setiap report tetap dicatat pada Phase H.

Jika gate ini lulus, lanjut otomatis ke Phase H dalam Batch 4.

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

## 14. Batch dan clean checkpoint eksekusi

### Batch 1 — Foundation & Workforce

- [ ] Phase 0 + Phase A + Phase B.
- [ ] Directory, shell, context, Overview, Workforce, Assignment, dan PKWT.
- [ ] Tidak ada migration bisnis; writer hanya melalui owner canonical.

### Batch 2 — Daily Operations

- [ ] Phase C + Phase D.
- [ ] Scheduling, Roster, Shift, Attendance, Correction, dan Leave.
- [ ] Roster dan Attendance authority tidak berubah.

### Batch 3 — Work Time & Payroll

- [ ] Phase E + Phase F.
- [ ] Timesheet, Overtime, Reconciliation, dan Payroll.
- [ ] Targeted financial-safety verification wajib sebelum checkpoint ditutup.

### Batch 4 — Reports & UAT Handoff

- [ ] Phase G + Phase H.
- [ ] Report prioritas, final UAT path, known limitations, dan release-readiness handoff.
- [ ] Production deployment tetap menunggu approval terpisah.

Setiap akhir batch adalah clean checkpoint untuk evaluasi context, risk, evidence, dan
continuation state—bukan hard stop atau approval gate otomatis. Jika kondisi sehat,
lanjut ke batch berikutnya. Jika harus berhenti, roadmap wajib memuat continuation
handoff lengkap. Release parsial hanya dapat dilakukan setelah UAT scope terkait dan
persetujuan release/deployment terpisah; batch berikutnya tidak perlu menahan nilai
operasional batch sebelumnya.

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

Priority: **P0 — tunggu authorization `START PROJECT WORKSPACE`, lalu jalankan Batch 1**.

Alasan: Batch 1 memberi usable Project Workspace paling cepat—mulai dari context
read-only lalu Workforce/Assignment/PKWT—tanpa migration bisnis atau writer kedua.
Setelah authorization diterima, jalankan Phase 0 → Phase A → Phase B secara kontinu,
update checkbox/evidence setelah setiap item, dan berhenti hanya jika stop condition
atau clean-checkpoint capacity/risk evaluation benar-benar mengharuskannya.

Status sekarang: **ROADMAP UPDATED — IMPLEMENTATION NOT STARTED**.
