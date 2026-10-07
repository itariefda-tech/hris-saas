---
title: Project Workspace Implementation Roadmap
document_type: execution
status: ACTIVE
module: cross-domain
concern: project-workspace
owner: architecture-ui
last_verified: 2026-09-28
verified_against_commit: worktree
supersedes: []
execution_mode: BATCHED_CONTINUOUS_DELIVERY
start_authorization: START_PROJECT_WORKSPACE_REQUIRED
source_documents:
  - docs/07-EVIDENCE/project-workspace-existing-state-audit.md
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

## Checkpoint Work Time multi-entrypoint 2026-09-28

Instruksi pengguna berikutnya mengotorisasi keempat tab Work Time di dalam Project
terpilih tanpa selector Client/Site dan tanpa employee lintas penempatan. Halaman
Project menggunakan komponen dan lifecycle canonical yang sama, dengan adapter
Site-locked untuk query, detail, export, policy, approval, dan period lock/reopen.
Snapshot lintas Site tetap dikelola global; tidak dibuat writer atau Timesheet owner baru.
Status dan hasil pengujian tersimpan di
[log Work Time multi-entrypoint](../../07-EVIDENCE/regression-reports/20260928-project-work-time-multi-entrypoint.md).
Checkpoint ini tidak mengotorisasi deployment, migration live, atau Git publication.

## Checkpoint perbaikan audit 2026-09-28

Pengguna secara eksplisit mengotorisasi perbaikan F01/F02/F03 pada 2026-09-28.
Otorisasi ini khusus tiga temuan tersebut, bukan membuka seluruh backlog roadmap
atau memberi izin deployment. Gate awal START PROJECT WORKSPACE di bawah adalah
riwayat perencanaan dan tidak membatalkan instruksi perbaikan eksplisit ini.

Scope: permission projection Overview/Reports, adapter Break/Holiday dengan Site
terkunci, dan readiness Payroll berbasis kelengkapan employee periode.
Audit navigasi 2026-09-27 tidak membuktikan containment API; F02 menunjukkan gap
yang diperbaiki pada checkpoint ini.
Temuan dan seluruh log hasil ada di
[evidence perbaikan prioritas tinggi](../../07-EVIDENCE/regression-reports/20260928-project-workspace-priority-fixes.md).
Follow-up pengguna mengotorisasi P2 F04 live refresh secara terpisah:
[log implementasi dan pengujian F04](../../07-EVIDENCE/regression-reports/20260928-project-workspace-f04-live-refresh.md).
Follow-up berikutnya mengotorisasi implementasi F05–F09 sebagai satu batch:
makna Belum Hadir, Reports terpisah, pagination/ekspor lengkap, unavailable state,
dan tanggal aktual zona Site. Perubahan dan hasil verifikasi tercatat di
[log penyelesaian F05–F09](../../07-EVIDENCE/regression-reports/20260928-project-workspace-audit-completion.md).
Tidak ada izin deployment/production mutation yang disimpulkan dari otorisasi ini.
Acceptance browser tetap gate terpisah; lihat status faktual pada log tersebut.

## 1. Status dan tujuan

Roadmap ini menerjemahkan `Project Workspace Blueprint` menjadi urutan kerja cepat,
bertahap, dan tetap aman dengan model **Batched Continuous Delivery**. Dokumen ini
belum memberi otorisasi untuk memulai coding, migration, deployment, atau perubahan
production.

Target utamanya:

> Pengguna memilih Project sekali, lalu membuka aktivitas operasional di dalam konteks
> tersebut tanpa membentuk data, service, writer, atau business rule baru.

Status saat checkpoint 2026-09-17: **foundation Batch 1–4 tersedia; entrypoint operasional
Setup Shift dan Assignment diimplementasikan lokal; manual UAT belum selesai**.
Status 9/9 fase sebelumnya hanya mencakup foundation/read projection/deep-link, bukan
seluruh workflow mutation Project. Lihat bagian 19 untuk continuation state terbaru.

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
- [x] Perintah pengguna untuk mulai Batch 1 diterima sebagai authorization sebelum mulai.

## 2. Kontrak arsitektur yang tidak boleh berubah

- Global, Project Workspace, dan [Bulk Operations](bulk-operations-workspace.md)
  merupakan tiga metode kerja sejajar. Project Workspace dilarang memiliki menu, tab,
  embedded matrix, shortcut kontekstual, route, atau writer khusus Bulk Operations.
  Menu Bulk pada sidebar aplikasi bersama tetap menjadi navigasi ke workspace mandiri,
  bukan fitur di dalam Project. Filter Site pada Bulk hanya membatasi cohort melalui
  Assignment canonical. Command native Assignment/Scheduling tetap mengikuti owner
  domainnya; tidak dibuat ulang sebagai workspace Bulk di dalam Project.
- [x] Project Workspace hanya menjadi UI/application context dan orchestration layer.
- [x] `sites.id`/`site_id` tetap menjadi identity Project operasional pada rollout ini.
- [x] `clients.id` tetap owner customer/komersial yang terpisah dari Site.
- [x] `employees.id` tetap identity Employee.
- [x] Assignment tetap dated deployment owner melalui `assignments.employee_id` dan
  `assignments.site_id`.
- [x] `positions.id` tetap identity Position canonical.
- [x] `employee_rosters` tetap authority jadwal harian sesuai ADR-004.
- [x] Attendance tetap memakai `attendance_events` dan `attendance_calculations`.
- [x] Timesheet/Overtime approval dan lock tetap menjadi authority Work Time.
- [x] Payroll tetap mengikuti ADR-005 dan tidak boleh melewati readiness upstream.
- [x] Global module, URL existing, dan API existing tetap tersedia selama rollout.
- [x] Legacy `projects.id`, `branches.id`, dan compatibility `branch_id` tidak dipakai
  sebagai identity workspace.
- [x] Tidak membuat tabel `project_employees`, `project_rosters`, `project_attendance`,
  `project_timesheets`, `project_overtime`, atau `project_payroll`.
- [x] Tidak membuat service bisnis kedua seperti `ProjectRosterService` atau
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

- [x] `git diff --check` untuk whitespace/patch integrity.
- [x] syntax/import check hanya pada Python yang disentuh.
- [x] route registration dan `url_for` smoke untuk route yang ditambah/diubah.
- [x] template/static reference check untuk file yang disentuh.
- [x] static guard scan agar tidak muncul legacy `projects.id`, Project-specific table,
  atau duplicate writer.
- [x] satu happy-path local smoke dan satu fail-closed scope-mismatch smoke bila fase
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

- [x] Konfirmasi label sidebar utama: `Projects`.
- [x] Konfirmasi helper identity di header: Client dan Site tetap terlihat.
- [x] Bekukan route namespace:
  `/dashboard/admin/projects/<site_id>/...`.
- [x] Bekukan URL sebagai source context; session/localStorage hanya convenience.
- [x] Bekukan rule payload mismatch: reject atau server-inject canonical `site_id`,
  tidak pernah silent cross-scope write.
- [x] Bekukan role/resource matrix minimum: HR/Admin, Client Admin, Manager Operasional,
  Koordinator, dan Supervisor berdasarkan guard existing.
- [x] Catat bahwa draft `site-operations-workspace-outsource.md` bukan authority baru;
  reuse hanya bagian yang konsisten dengan blueprint dan runtime terbaru.
- [x] Tentukan feature/menu gate untuk menampilkan entry `Projects` tanpa menghapus
  navigation existing.
- [x] Sepakati bahwa tidak ada migration data untuk Phase A–B.

Pemeriksaan ringan:

- [x] review nama route, endpoint, permission helper, dan collision dengan route existing;
- [x] static search memastikan belum ada workspace/tabel Project canonical yang terlewat.

Exit gate:

- [x] kontrak singkat konsisten dengan authorization awal dan blueprint;
- [x] tidak ada keputusan business/domain yang masih ambigu untuk Phase A.

Jika gate ini lulus, lanjut otomatis ke Phase A dalam Batch 1. Gate ini bukan permintaan
approval phase baru.

## 6. Phase A — Foundation: directory, context, shell, overview

Tujuan: menghasilkan entrypoint Project yang usable dan read-only terlebih dahulu.

### Scope

- [x] Tambah sidebar group `PROJECT OPERATIONS` dan item `Projects` dengan gate existing.
- [x] Buat directory `/dashboard/admin/projects` dari authorized active Sites, bukan
  legacy Project rows.
- [x] Sediakan search, Client filter, status filter, dan tombol `Open Project`.
- [x] Buat `ProjectWorkspaceContextResolver` untuk tenant, Site, Client, permission,
  module, feature, dan resource scope.
- [x] Buat shell Project dengan header persistent, breadcrumb, navigation section,
  `Switch Project`, `All Projects`, dan `Main HRIS`.
- [x] Buat Overview read-only dari canonical owner queries.
- [x] Readiness hanya computed projection; jangan membuat readiness table.
- [x] Setiap readiness/blocker deep-link ke owner canonical.
- [x] Tambah explicit not-found, unauthorized, empty, dan retry state.
- [x] Pastikan URL bookmarkable dan hard reload mengembalikan Project yang sama.

### Pemeriksaan ringan

- [x] syntax/import dan route-map smoke;
- [x] `url_for`/template/static reference check;
- [x] satu authorized Site GET smoke;
- [x] satu cross-tenant/unauthorized Site denial smoke;
- [x] static scan bahwa query directory bersumber dari `sites` dan tidak menulis data.

### UAT manual pengguna

- [ ] sidebar Projects terlihat sesuai akun;
- [ ] directory hanya menampilkan Project/Site yang boleh diakses;
- [ ] buka Project, reload, kembali ke directory, dan Switch Project;
- [ ] periksa desktop/mobile shell dan context header.

Status UAT Phase A: **PENDING MANUAL**.

Exit gate:

- [x] Phase A lulus focused local verification tanpa scope/security failure.
- [x] Item UAT Phase A tersedia untuk dijalankan dan gap manual dicatat sebagai
  `PENDING MANUAL`, bukan dianggap PASS.

Jika gate ini lulus dan Assignment/PKWT tetap memakai writer serta guard canonical,
lanjut otomatis ke Phase B dalam Batch 1. Manual UAT tetap dicatat untuk Phase H dan
tidak menjadi hard stop internal antar-phase.

## 7. Phase B — Workforce dan Project Setup dasar

Tujuan: memberi manfaat operasional cepat melalui owner yang sudah siap dipakai ulang.

### Scope

- [x] Workforce Overview menampilkan Employee dari Assignment efektif pada `site_id`.
- [x] Employees menjadi project-filtered read view tanpa memindahkan Employee ownership.
- [x] Assignment entry memakai writer `AssignmentService` existing melalui scoped deep-link;
  Client/Site berasal dari context dan dipilih otomatis pada form canonical.
- [x] PKWT Project view membaca kontrak canonical dan action diarahkan ke writer
  `PkwtService` existing yang menegakkan exact Employee/Assignment containment.
- [x] Position menjadi filtered read/quick-link ke Organization master.
- [x] Project Info membaca Client/Site existing tanpa tabel Project profile.
- [x] Access & PIC membaca dan, jika action existing aman direuse, mengarah ke owner
  authorization/resource-scope existing.
- [x] Tidak membuat `project_employee` atau `project_position` relation baru.

### Pemeriksaan ringan

- [x] static trace Project action ke `AssignmentService`/`PkwtService`;
- [x] one focused scope-mismatch rejection untuk Assignment context;
- [x] check bahwa Employee lookup memakai `employees.id`, bukan User/email/name;
- [x] route/template smoke untuk Employees, Assignment, PKWT, Position, dan Setup dasar.

### UAT manual pengguna

- [ ] Project A hanya menampilkan workforce Project A;
- [ ] Assignment form tidak meminta ulang Client/Site dan hasil muncul di global module;
- [ ] PKWT global dan Project view menunjukkan record canonical yang sama;
- [ ] Position tidak dapat dibuat sebagai master Project terpisah.

Status UAT Phase B: **PENDING MANUAL**.

Exit gate:

- [x] Workforce multi-entrypoint terbukti tidak membuat duplicate record/writer pada
  focused verification.

Phase B menutup Batch 1. Evaluasi capacity/risk pada clean checkpoint; lanjut ke Batch 2
tanpa approval baru jika seluruh continuation conditions tetap sehat.

## 8. Phase C — Scheduling dan Work Rules

Tujuan: membawa Shift, Work Mode, Roster, Rotation/Regu, dan Publication ke konteks
Project tanpa mengubah schedule authority.

### Scope

- [x] Scheduling shell memakai Project context, sedangkan month/date tetap page-local.
- [x] Shift Site scope memakai writer Shift existing dan canonical `SITE` owner.
- [x] Setup → Work Rules/Shift/Work Mode/Holiday/Leave Policy/Break hanya pre-bind
  Site-scoped configuration existing.
- [x] Roster adapter mengarah ke canonical route/writer dan `employee_rosters`.
- [x] Rotation/Regu/Bulk/Publication tetap memakai lifecycle existing.
- [x] Jangan membuat binding, fallback, atau schedule source baru hanya untuk workspace.
- [x] Karena roster write masih UI-coupled, workspace menggunakan scoped deep-link;
  extraction writer ditunda sebagai task terpisah bila kelak diperlukan.

### Pemeriksaan ringan

- [x] static trace bahwa tidak ada Project roster writer/table;
- [x] route/form scope check memastikan Project route memvalidasi `site_id`; workspace
  tidak membuka payload write baru.
- [x] focused roster read/deep-link smoke pada disposable local data; delegation write
  tidak dijalankan karena workspace tidak membuka writer.
- [x] check bahwa Roster tetap satu-satunya dated schedule authority.

### UAT manual pengguna

- [ ] Project A tidak meminta Site lagi pada flow Scheduling;
- [ ] Shift yang tersedia mengikuti owner scope existing;
- [ ] roster hasil Project entry terlihat sama di Work Schedule global;
- [ ] Rotation/Regu dan Publication mempertahankan state setelah reload.

Status UAT Phase C: **PENDING MANUAL**.

Exit gate:

- [x] tidak ada duplicate writer dan schedule authority tetap sesuai ADR-004.

Jika gate ini lulus, lanjut otomatis ke Phase D dalam Batch 2.

## 9. Phase D — Attendance dan Leave

Tujuan: menyediakan Attendance operational view per Project dengan correction dan Leave
tetap dimiliki domain existing.

### Scope

- [x] Attendance overview difilter server-side oleh exact tenant + Project Site.
- [x] Date/business-date tetap filter lokal halaman.
- [x] Correction/Regularization diarahkan ke writer dan audit history existing.
- [x] Leave diarahkan ke request/approval lifecycle existing.
- [x] Employee attendance capture tidak dipindahkan ke admin Project Workspace.
- [x] Readiness menunjukkan blocker Roster/Publication secara factual.

### Pemeriksaan ringan

- [x] route/read projection smoke untuk satu Site;
- [x] unauthorized/cross-Site request denial smoke;
- [x] static trace correction/Leave action ke owner existing;
- [x] check bahwa tidak ada Project attendance table/writer.

### UAT manual pengguna

- [ ] Attendance Project A tidak mencampur Project B;
- [ ] filter tanggal, reload, correction, dan Leave deep-link berfungsi;
- [ ] hasil tetap terlihat pada Attendance global.

Status UAT Phase D: **PENDING MANUAL**.

Exit gate:

- [x] Attendance admin entrypoint tersedia tanpa mengubah capture/calculation authority.

Phase D menutup Batch 2. Evaluasi capacity/risk pada clean checkpoint; lanjut ke Batch 3
tanpa approval baru jika seluruh continuation conditions tetap sehat.

## 10. Phase E — Work Time

Tujuan: menyediakan Timesheet, Overtime, Exceptions, dan Reconciliation per Project.

### Scope

- [x] Period tetap page-local dan explicit pada URL/query.
- [x] Timesheet memakai generate/review/submit/approve/reject/reopen/lock lifecycle existing.
- [x] Overtime memakai request/calculation/approval/lock lifecycle existing.
- [x] Exceptions dan Reconciliation tetap read projection/deep-link ke owner canonical.
- [x] Adapter hanya menerapkan validated Project scope dan view model.
- [x] Jika handler masih UI-coupled, gunakan scoped deep-link sampai boundary aman tersedia.

### Pemeriksaan ringan

- [x] static trace ke Timesheet/Overtime canonical lifecycle;
- [x] satu context-mismatch denial smoke;
- [x] focused happy-path delegation smoke tidak berlaku: workspace tidak membuka write;
- [x] check bahwa lock, approval, version, dan effective-period field tidak di-bypass.

### UAT manual pengguna

- [ ] list dan status Project/global konsisten;
- [ ] submit/approve/reopen/lock mengikuti permission existing;
- [ ] Exceptions/Reconciliation membawa pengguna ke owner yang benar.

Exit gate:

- [x] Work Time entrypoint diterima secara teknis tanpa owner atau calculation baru;
  acceptance visual/operator tetap `PENDING MANUAL`.

Jika gate ini lulus, lanjut otomatis ke Phase F dalam Batch 3.

## 11. Phase F — Payroll

Tujuan: membuka Payroll per Project tanpa mengurangi gate finansial existing.

### Scope

- [x] Payroll readiness membaca Roster, Attendance, Timesheet, dan Overtime canonical.
- [x] Exact blocker ditampilkan sebelum Generate Payroll tersedia.
- [x] Generate/review/approve/export tetap melalui deep-link ke authority resolver dan engine existing.
- [x] Payroll profile di Setup tetap memakai owner/configuration existing.
- [x] Approved Payroll tetap immutable sesuai contract existing.
- [x] Tidak ada shortcut dari raw Attendance atau legacy attendance table.

### Pemeriksaan ringan minimum yang tidak boleh dihapus

- [x] static trace ke `official_calculation_source=approved_timesheet_and_overtime`;
- [x] blocked-readiness smoke memastikan Generate tidak tersedia/diproses;
- [x] canonical delegation smoke tidak berlaku: Generate tidak dibuka dari Project;
- [x] check bahwa tidak ada Project Payroll calculation/writer baru.

### UAT manual pengguna

- [ ] Project dengan Timesheet belum locked/Overtime pending tampil BLOCKED;
- [ ] Project siap dapat menjalankan flow canonical sesuai permission;
- [ ] hasil Project/global menunjukkan record Payroll yang sama;
- [ ] period switch tidak berpindah Project secara tersembunyi.

Exit gate:

- [x] Payroll lulus focused financial safety verification dan tidak melewati readiness,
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

- [x] Inventaris report pertama yang dibutuhkan untuk production cepat.
- [x] Prioritaskan Workforce, Assignment/PKWT, Attendance, Timesheet/Overtime, lalu Payroll.
- [x] Reuse query/export owner existing; jangan copy SQL report secara massal.
- [x] Terapkan tenant, Client, Site, role, dan period scope yang sama dengan global view.
- [x] Report di luar prioritas ditampilkan sebagai canonical deep-link, bukan dipaksakan
  selesai dalam release pertama.

### Pemeriksaan ringan

- [x] compare parameter/scope mapping Project vs global untuk report yang diaktifkan;
- [x] one authorized export smoke dan one unauthorized denial smoke;
- [x] static check bahwa report bersifat read-only.

### UAT manual pengguna

- [ ] filter dan jumlah baris sample Project/global konsisten;
- [ ] export tidak membawa record Project/Site lain;
- [ ] format file tetap sesuai kebutuhan operasional.

Exit gate:

- [x] hanya report yang lulus focused scope/export verification yang disiapkan sebagai
  kandidat release pertama;
- [ ] acceptance manual setiap report tetap dicatat pada Phase H.

Jika gate ini lulus, lanjut otomatis ke Phase H dalam Batch 4.

## 13. Phase H — UAT pengguna dan production release gate

Tujuan: menutup implementasi secara cepat melalui UAT manual terarah, lalu menyiapkan
release tanpa menganggap local check sebagai bukti production.

### Final light technical check

- [x] seluruh file Batch 4 lulus syntax/import/reference check; dua repository-wide debt
  lama dicatat terpisah dan bukan regresi Project Workspace;
- [x] route map Project tidak collision;
- [x] scan tidak menemukan legacy Project ID atau duplicate Project writer/table;
- [x] no unexplained error pada focused local smoke yang benar-benar dijalankan;
- [x] daftar perubahan dan known limitation disiapkan untuk UAT.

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

- [x] Phase 0 + Phase A + Phase B selesai secara lokal.
- [x] Directory, shell, context, Overview, Workforce, Assignment, dan PKWT tersedia.
- [x] Tidak ada migration bisnis; writer hanya melalui owner canonical.

Evidence checkpoint Batch 1:

- `tests/test_project_workspace.py` Batch 1: **8 PASS, 0 FAIL, 0 SKIP**.
- Assignment UI regression `tests/test_assignment_ui_phase_d.py`: **20 PASS, 0 FAIL,
  0 SKIP** setelah scoped Site preselection ditambahkan.
- Python compile dan route-map smoke: PASS untuk lima route Project.
- Template Project load/reference smoke: PASS. Suite template repository masih memiliki
  satu failure pre-existing pada orphan `dashboard/employees/_list_binder.html`; file
  tersebut tidak disentuh karena di luar scope.
- Documentation validator tidak lagi melaporkan Project Workspace audit sebagai module
  authority invalid setelah snapshot dipindah ke evidence. Validator global masih FAIL
  pada tiga status metadata Roster evidence pre-existing yang tidak disentuh.
- `git diff --check`: PASS; hanya terdapat warning line-ending Windows.
- Browser/device UAT desktop-mobile: **PENDING MANUAL**.

### Batch 2 — Daily Operations

- [x] Phase C + Phase D selesai secara lokal.
- [x] Scheduling, Roster, Shift, Attendance, Correction, dan Leave tersedia melalui
  read projection dan scoped canonical deep-link.
- [x] Roster dan Attendance authority tidak berubah.

Evidence checkpoint Batch 2:

- `tests/test_project_workspace.py`: **12 PASS, 0 FAIL, 0 SKIP** kumulatif.
- Regression Shift/Roster/Leave Policy/Holiday/Break: **9 PASS, 0 FAIL, 1 SKIP**;
  skip adalah browser tooling yang tidak tersedia, bukan PASS.
- Scheduling membaca exact tenant + Site + bulan dari `employee_rosters`, Shift owner,
  dan `roster_publications`; Attendance membaca exact tenant + Site + tanggal dari
  canonical event/calculation serta Leave yang terikat Assignment.
- Tidak ada route POST, schema, migration, writer, atau fallback baru.
- Browser/device UAT desktop-mobile dan parity Project/global: **PENDING MANUAL**.

### Batch 3 — Work Time & Payroll

- [x] Phase E + Phase F selesai lokal; UAT manual tetap terbuka.
- [x] Timesheet, Overtime, Reconciliation, dan Payroll.
- [x] Targeted financial-safety verification selesai sebelum checkpoint ditutup.

Evidence checkpoint Batch 3:

- `tests/test_project_workspace.py`: **16 PASS, 0 FAIL, 0 SKIP** kumulatif.
- Canonical Timesheet, Overtime, Payroll source, dan Work Time UI regression:
  **19 PASS, 0 FAIL, 0 SKIP**.
- Work Time projection membaca exact tenant + Site + periode, menampilkan version,
  approval revision, lock, Overtime request, dan period-lock version tanpa mutation.
- Payroll readiness membaca Roster publication, active Attendance Calculation,
  approved/locked Timesheet, locked Overtime period, serta existing Payroll source;
  blocked period tidak menampilkan entrypoint ke Payroll canonical.
- Project Workspace tidak menambahkan route POST, Payroll calculation, schema, migration,
  writer, atau source dari raw/legacy Attendance.
- Browser UAT Project/global, desktop/mobile, hard reload, lifecycle operator, dan Payroll
  parity: **PENDING MANUAL**.

### Batch 4 — Reports & UAT Handoff

- [x] Phase G dan technical portion Phase H selesai lokal; manual UAT tetap pending.
- [x] Report prioritas, final UAT path, known limitations, dan release-readiness handoff.
- [x] Production deployment tetap menunggu approval terpisah.

Evidence checkpoint Batch 4:

- Project Reports menampilkan Workforce/Assignment/PKWT, Attendance, Work Time, dan
  Payroll authority summary langsung di dalam Project context.
- Attendance CSV mempunyai Project endpoint GET sendiri, exact tenant + Site + tanggal,
  serta memakai projection canonical yang sama; advanced report tetap scoped deep-link.
- `tests/test_project_workspace.py`: **20 PASS, 0 FAIL, 0 SKIP** kumulatif, termasuk
  authorized export, permission denial, cross-tenant opacity, unique route map, dan
  no-business-POST assertion.
- Reporting authority/export regression: **3 PASS, 0 FAIL, 0 SKIP**.
- UAT handoff dan batas implementasi direkam pada
  [Project Workspace Local Closure and UAT Handoff](../../07-EVIDENCE/regression-reports/20260907-project-workspace-local-closure-uat.md).
- UAT visual/operator dan release: **PENDING MANUAL**; production: **NOT AUTHORIZED**.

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

Technical implementation Batch 1–4 telah mencapai final local checkpoint. Definition
of Done keseluruhan tetap belum terpenuhi karena acceptance manual dan release belum
dilakukan.

## 17. Roadmap lanjutan setelah final batch

Concern berikutnya adalah **Project-owned operational Workforce experience**, bukan
penambahan table/writer `project_*`. Rancangan berikutnya harus mengubah scoped deep-link
yang tersisa menjadi multi-entrypoint nyata melalui reusable canonical form/action:

- create/edit/update Position dari Project Workforce, Organization module, dan row table;
- create/update/end Assignment serta PKWT dari Project tanpa kehilangan context;
- aksi Roster, Attendance correction, Work Time, dan Payroll yang relevan tampil di
  Project tetapi memanggil service/endpoint canonical yang sama;
- setiap Project mempunyai Workforce screen dan state operasional sendiri berdasarkan
  exact `site_id`, sementara Employee identity dan master Position tetap canonical;
- permission, tenant isolation, effective date, approval, lock, transaction, audit,
  idempotency, dan reload parity harus sama pada seluruh entrypoint.

Checkpoint lokal 2026-09-18: entrypoint operasional tersedia untuk Setup Shift
(SITE-owned create/edit/delete), Assignment (bulk create/edit/end/archive), dan PKWT
(create/list/detail/action melalui owner canonical). Ketiganya merender flow canonical
di URL Project, mengunci `sites.id`, memvalidasi scope pada server, dan mempertahankan
global entrypoint. Workforce dan Scheduling kini memakai reusable Project Navigation
serta parent tabs kontekstual; Position masih berupa projection/read entrypoint.
Roster, Correction, Work Time, dan Payroll belum menjadi multi-entrypoint mutation dari
Project. Browser/manual UAT masih diperlukan.

## 18. Langkah berikutnya

Priority: **P1 — UAT manual Navigation, Assignment, PKWT, dan Setup Shift pada Project terpilih**.

Alasan: entrypoint memakai form/action canonical dengan Project terkunci, sementara
hierarki Project Navigation dan parent tabs baru perlu diterima pada desktop/mobile.
Entry point operasional modul lain tetap backlog; jangan menyatakan semua Workspace selesai.

Status sekarang: **BATCH 4 TECHNICAL_COMPLETE_LOCAL — PENDING MANUAL UAT — RELEASE
BLOCKED — NOT COMMITTED/PUSHED**.


## 19. Checkpoint operasional lokal 2026-09-17

- Authorization: pengguna meminta clone database live VPS ke lokal, kemudian melanjutkan
  rekomendasi Setup Shift dan Assignment khusus Project.
- URL: `/dashboard/admin/projects/<site_id>/scheduling/shift-setup`,
  `/dashboard/admin/projects/<site_id>/assignments`, dan
  `/dashboard/admin/projects/<site_id>/pkwt`.
- Form dan handler mutation memakai implementation canonical yang sama dengan modul
  global. `project_site_id` pada action adalah konteks tervalidasi, bukan authorization.
  Resource update/end/archive/delete harus berada pada exact tenant dan Site tersebut;
  request pemindahan scope ke Site lain ditolak.
- Daftar Shift di entrypoint ini hanya master SITE milik Project; shared Client/Employee
  Shift tetap dikelola lewat entrypoint global. Ini tidak mengubah precedence jadwal.
- Assignment list/filter/pagination dibatasi Site dari URL, sedangkan kandidat Create
  tetap Employee eligible pada tenant sesuai aturan Assignment canonical.
- `Project Navigation` adalah nav utama lintas halaman Project. Workforce memiliki
  parent tabs Employees, Assignment, PKWT, dan Position; Scheduling memiliki parent tabs
  Roster dan Setup Shift. Semua memakai style parent tab reusable yang sama.
- Clone lokal diambil dari SQLite runtime container `/data/presensi.db` dengan SQLite
  backup API, bukan database checkout `/app`. Backup lokal sebelumnya dipertahankan.
  Database serta backup berada pada ignored paths; bukan fixture automated test.
- Tidak ada perubahan data live VPS, deployment, atau perluasan business policy.
- Status: implementasi lokal; lihat [verification evidence](../../07-EVIDENCE/project-workspace-operational-entrypoints-20260917.md) untuk hasil pemeriksaan.
- Header operasional memakai koordinat Site, PIC, zona waktu, serta `Hadir live` dan
  `Belum hadir` dengan refresh 60 detik. Ringkasan memakai canonical Attendance events
  dan roster dalam exact tenant/Site; detail definisi ada pada dokumen Attendance.
- Visual cleanup 2026-09-27: shell Workspace kini memakai ritme `16px` tunggal antar
  panel; margin tambahan pada filter, KPI, chart/report, dan operational report telah
  dihapus agar tidak menumpuk dengan grid gap. Panel detail PKWT tidak lagi dirender
  kosong saat awal; ia muncul setelah pengguna memilih detail kontrak. Kartu selector
  Project pada Roster juga tidak dirender dalam Project Workspace karena `sites.id`
  sudah dikunci oleh route; kartu tersebut tetap tersedia di entrypoint global.
- Navigasi & parent tabs standar Project Workspace 2026-09-27:
  Workforce memiliki parent tabs urutan 01 Employees, 02 Assignment, 03 PKWT, 04 Position,
  dan 05 Employee Capability (`/workforce/employee-capabilities`).
  Scheduling memiliki parent tabs urutan 01 Shift (`/scheduling/shift-setup`), 02 Roster
  (`/scheduling`), 03 Break Time (`/scheduling/break-time`), dan 04 Holiday (`/scheduling/holiday`).
  Work Rules ditiadakan dari anak binder di dalam Project Workspace karena Shift, Break Time,
  dan Holiday telah menjadi top-level parent binder tabs selevel dengan Roster. Standalone
  global module `/policies` tetap mempertahankan Work Rules parent tabs.
- Audit navigasi mandiri Project Workspace 2026-09-27:
  Seluruh button, header links, dan action link di dalam Project Workspace yang sebelumnya
  membocorkan navigasi ke modul admin global (seperti Detail Attendance ke `/dashboard/admin/attendance`,
  Detail Position, Exceptions, Advanced Reports, Export Attendance, Empty State actions, dan tautan
  Employee Capability pada sub-nav scheduling) telah diorientasikan ulang ke sub-route Project Workspace
  sendiri (`admin.project_attendance`, `admin.project_workforce_view`, `admin.project_work_time`,
  `admin.project_reports`, dan `admin.project_employee_capabilities`). Pengguna tetap berada di dalam
  konteks `site_id` workspace tanpa diarahkan keluar ke halaman HRIS global.

## Project Setup location editing checkpoint (2026-10-08)

Project Setup menyediakan form Titik Koordinat & Radius sebagai entry point tambahan
ke endpoint Organization Site existing. `update_scope=geofence` memperbarui hanya
koordinat/radius pada canonical `sites.id`, dengan permission `manage_site`, CSRF,
tenant scope, dan validasi konteks Project. Tidak ada selector, persistence lokasi,
atau writer domain baru. Kontrak current tercatat pada
`docs/05-MODULES/organization.md`; evidence verification dan batas Git/deployment
tercatat pada `docs/07-EVIDENCE/regression-reports/project-site-form-ui-2026-10-08.md`.
