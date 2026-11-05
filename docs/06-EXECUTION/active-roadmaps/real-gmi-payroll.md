---
title: Real GMI Payroll Execution Roadmap
document_type: execution
status: ACTIVE
module: payroll
concern: real-gmi-payroll
owner: payroll
last_verified: 2026-11-06
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - payroll_engine.py
  - services/mobile_payroll.py
  - templates/dashboard/admin_payroll.html
  - tests/test_payroll_source_ds5.py
  - tests/test_attendance_payroll_integration.py
  - scripts/payroll/gmi_p0_reference.py
  - scripts/payroll/gmi_p0_contract.json
  - tests/test_payroll_gmi_p0_reference.py
  - services/payroll_design.py
  - tests/test_payroll_design.py
  - tests/test_payroll_design_browser.py
  - static/js/payroll_setup_scope.js
  - static/js/payroll_project_policy.js
  - services/payroll_scope.py
  - services/attendance_employee_summary.py
  - migrations/20261026_payroll_employee_policy_revisions.sql
  - static/js/payroll_workspace.js
  - static/js/payroll_employee_earning.js
  - templates/dashboard/_payroll_start.html
  - tests/test_payroll_workspace_browser.py
  - services/payroll_gmi_source_mapping.py
  - tests/test_payroll_gmi_source_mapping.py
  - services/payroll_gmi_policy.py
  - migrations/20261022_payroll_gmi_reference_snapshots.sql
  - tests/test_payroll_gmi_policy.py
  - services/payroll_setup.py
  - services/payroll_setup_configuration.py
  - static/js/payroll_project_policy.js
  - static/js/payroll_setup_configuration.js
  - templates/dashboard/_payroll_design.html
  - tests/test_payroll_setup_configuration.py
  - tests/test_payroll_design_browser.py
  - tests/test_payroll_setup_identity.py
  - tests/test_payroll_setup.py
  - templates/dashboard/admin_payroll.html
---

# REAL GMI PAYROLL — EXECUTION ROADMAP

## Keputusan aktif PPh21 — 3 November 2026

Owner meminta pemasangan mengikuti aturan resmi dan Kalkulator DJP; GMI hanya
rujukan pembanding, tidak menggantikan aturan pajak. PPh21 bulanan dan tahunan
terpisah dalam Setup Employee dan rincian hasil Generate. Service TER A/B/C,
klasifikasi pegawai tetap pajak (termasuk PKWT penuh/teratur), pegawai tidak tetap
bulanan/nonbulanan, Gross/Gross-up, bruto/pengurang, masa terakhir dan refund telah
dipasang. Identitas/PTKP tetap milik Employee Finance; earning tetap milik jalur
Payroll/Compensation existing. Default Project tidak menentukan status individu.

Saldo kumulatif tahunan/satu masa harus direkonsiliasi satu pemberi kerja lintas
Project, dengan rujukan dan jumlah bulan bekerja aktual. Snapshot Payroll resmi
final menjadi pemeriksaan minimum saldo, bukan pengganti rekap pemberi kerja.
Net lama, PPh26/treaty, pesangon final, dan fasilitas DTP yang belum diverifikasi
tidak dihitung otomatis. Tidak ada tarif khusus hanya karena Client alih daya.

**Status: INSTALLED & AUTOMATED SUITE VERIFIED (2026-11-06).** Seluruh 173 automated tests lulus (66 PPh21, 32 BPJS, 37 Setup Configuration, 38 Design). Pemasangan statutori resmi aktif pada engine kalkulasi Generate Payroll. [Evidence checkpoint](../../07-EVIDENCE/payroll-pph21-installation-2026-11-03.md).

## Keputusan aktif BPJS — 3 November 2026

Owner menetapkan aturan pemerintah PPU 2026 sebagai satu-satunya acuan BPJS.
Workbook v8 dan PAYROLL 16–15 tidak lagi menjadi sumber tarif, basis, plafon,
kepesertaan, acceptance atau gate BPJS. Analisis BPJS workbook pada bagian historis
di bawah hanya merekam kondisi sumber lama; tidak digunakan untuk pemasangan engine.

Panel bukti v8 per aturan dan matriks parameter BPJS bebas telah diganti.
Project menyimpan wilayah/UMP/UMK beserta keputusan resminya, NPP dan kelas risiko
JKK. Employee menyimpan snapshot default Project, upah bulanan yang dilaporkan,
kepesertaan lima program, alasan program tidak dihitung, serta keluarga tambahan
JKN dan rujukan surat kuasa. Nomor/status BPJS dibaca dari Employee Finance.

`services/payroll_bpjs.py` menentukan tarif pemerintah dan plafon menurut bulan iuran
2026. Generate canonical memakai setup Employee tersimpan dan memeriksa kembali
Finance; konfigurasi tidak lengkap memblokir penghitungan BPJS. Tarif app settings,
matriks lama dan nominal workbook tidak menggantikan aturan tersebut. Upah iuran
tidak diprorata mengikuti Attendance 16–15. BPJS tidak mengesahkan Compensation,
policy non-BPJS, PPh21 atau Payroll run. Data operasional dan keringanan khusus
tetap perlu verifikasi owner sebelum pemakaian nyata.

Metadata bukti non-BPJS yang sudah tersimpan tetap ada dalam revisi; UI bukti yang
dihapus tidak diperlukan untuk setup BPJS resmi. Tidak ada penghapusan data historis.

Evidence engineering dan batas UAT: [BPJS resmi 2026](../../07-EVIDENCE/payroll-bpjs-official-setup-2026-11-03.md).

## Arah kerja aktif — form Setup Payroll dipertahankan, 2 November 2026

**Mulai dari bagian ini.** Owner memilih mempertahankan bentuk form Setup Payroll
yang sekarang. Perubahan arah ini menyelaraskan pemasangan engine dengan UI yang
sudah ada; bukan persetujuan formula, tarif, atau hasil BPJS dan PPh21. Blueprint
v8 tetap kontrak target perhitungan, sedangkan form adalah jalur pengisian dan
review. Jangan merombak form agar menyerupai mockup awal atau membuat writer baru.

### Peta form yang dipakai

| Surface sekarang | Yang sudah dapat dipakai | Batas yang harus terlihat saat melanjutkan |
|---|---|---|
| Filter Project + periode 16–15, scope Project/Employee | Memilih canonical `sites.id`, periode, lalu Employee dari Assignment Site/periode. | Pilihan Project dan tanggal harus terbawa sampai read, save, reload, dan kalkulasi referensi; jangan memakai ID legacy Project sebagai lokasi. |
| Setup Payroll → Policy Payroll | Form Project dan Employee menyimpan revisi resmi berversi. Menyimpan policy Project langsung memperbarui sites.payroll_calculation_scheme di database dan aktif untuk kalkulasi Generate Payroll. Istilah draft pada setup dihilangkan untuk menegaskan kesiapan operasional. | Policy tersimpan resmi; BPJS & PPh21 mengikuti setup resmi 2026 dan langsung aktif untuk kalkulasi. |
| Setup Payroll → Review & Riwayat | Menampilkan Riwayat Setup & Versi Policy Payroll yang tersimpan resmi di database. | Riwayat versi tersimpan; konfigurasi terverifikasi langsung digunakan mesin kalkulasi. |
| Compensation di panel Existing | Draft `SITE_POSITION_RATE` dan sebagian `EMPLOYEE_RATE` tersedia dengan ownership Compensation. | BASE Employee dan seluruh komponen kontrak belum selesai sebagai alur form-first tanpa workbook; draft tidak menjadi tarif approved atau input Generate secara otomatis. |
| Sumber Data, profil Existing, dan Generate Existing | Readiness sumber serta alur Payroll existing tetap tersedia. | Generate Existing membaca Saved Profile dan snapshot BPJS resmi Employee; revisi policy non-BPJS belum menjadi tarif/run GMI v8. Authority waktu tetap ADR-005. |

**BPJS:** ikuti keputusan resmi 3 November di atas. Form BPJS baru dan snapshot
Employee sudah menjadi jalur konfigurasi perhitungan resmi; parameter v8/legacy
bukan acuan BPJS. Uji operasional dengan upah, NPP, wilayah, kelas risiko,
kepesertaan serta tagihan yang disahkan owner.

**PPh21:** service resmi dan binding setup Employee ke Generate telah dipasang.
Seluruh 173 automated tests (66 PPh21, 32 BPJS, 37 Setup Configuration, 38 Design) telah lulus. PTKP, saldo kumulatif,
klasifikasi komponen dan hasil operasional tetap memerlukan verifikasi.

### Model Kesiapan Operasional & Standar Antarmuka Setup Payroll (November 2026)

Setup Payroll telah ditingkatkan dari model simpan sementara/draft menjadi **Model Kesiapan Operasional Resmi**:
1. **Pemisahan Konsep Draft**: Istilah draft dihilangkan dari panel Setup Policy & Konfigurasi. Menyimpan Policy langsung memperbarui kolom canonical `sites.payroll_calculation_scheme` di database dan merekam revisi resmi berversi di `payroll_setup_configuration_revisions`. Status tombol simpan dan subtitle diperjelas: *"Perhitungan Gaji langsung mengkonfigurasi Project dan aktif untuk kalkulasi. Seluruh policy dan tarif tersimpan resmi di database."* Istilah draft hanya dipertahankan secara sah untuk dokumen PKWT dan hasil eksekusi Generate Payroll (slip gaji draft yang menunggu approval operator).
2. **Kalkulasi Dinamis Kelas Risiko JKK**: Dropdown Kelas Risiko JKK terhubung langsung ke tabel tarif resmi, sehingga pemilihan risiko (0,24% s/d 1,74%) seketika mengubah nilai porsi perusahaan pada sel JKK di tabel.
3. **Input Wilayah Upah Minimum Kondisional**: Input teks wilayah manual default disembunyikan dan hanya muncul otomatis saat opsi *"Ketik manual / wilayah khusus..."* dipilih.
4. **Form Pemberi Kerja Bersih**: Dropdown pemotong pajak langsung menampilkan identitas akun bisnis/tenant atau project terpilih tanpa prefiks label redundant, dan field teks custom di bawahnya disembunyikan.
5. **Dekorasi Header Panel Eksekutif**: Header BPJS (Hijau `#10b981`) dan PPh21 (Amber `#f59e0b`) didekorasi dengan squircle icon dan gradien tematik sesuai standar Project Workspace.
6. **Standardisasi Grid 3 Kolom**: Seluruh grid form 4 kolom pada scope Project maupun Employee distandarkan menjadi 3 kolom responsif.

### Urutan pemasangan dari form sekarang

1. **Batch A — tutup input kontrak dan policy non-statutory (V8-04/05; engineering lokal selesai, acceptance data menunggu).** Lengkapi
   form-first Employee BASE/FIX_OT/tunjangan melalui Compensation existing tanpa
   workbook wajib. Tetapkan mapping lima Site, Assignment bertanggal, periode,
   versi sumber, dan kelas bukti v8 untuk Project Schedule, Corp Rate, absen,
   Daily, dan lembur eksternal. Uji save/reload, beda BASE antar Employee satu
   jabatan, validasi scope, konflik versi, dan approval Compensation. Parameter
   BPJS dan PPh21 memakai jalur resmi 2026; verifikasi penuh PPh21 menunggu prompt berikutnya. **Exit:** input non-statutory dapat disimpan
   dan dibaca ulang tanpa membuatnya payable atau approved diam-diam.
2. **Batch B — reference engine dan snapshot lima Site (V8-06/07).** Bind versi
   policy yang terverifikasi ke snapshot read-only/review-required; hitung dengan
   Decimal Corp Rate, absen, regular OT, Daily dan gross-to-net non-statutory.
   Refresh fingerprint/mapping sumber v8, cocokkan 86 source rows, 84 aktif dan
   dua excluded dengan Employee/Assignment bertanggal. Jangan menimpa snapshot
   lama. **Exit:** hasil dan formula lineage per Employee dapat direproduksi,
   termasuk kasus nonzero dan Daily parsial sintetis; belum ada net payable.
3. **Batch C — item sumber dan rekonsiliasi (V8-08/09).** Sambungkan lembur
   eksternal, loan/kit dan Wagely dengan provenance, approval dan guard overlap;
   tampilkan source/engine/delta/reason per komponen serta employer cost terpisah.
   **Exit:** 84 sampel aktif memiliki status match/exception yang dapat ditelusuri;
   excluded tidak ikut angka UAT. Gap statutory ditandai, bukan diisi nol.
4. **Batch D — verifikasi operasional BPJS resmi dan PPh21.** BPJS memakai
   aturan pemerintah PPU 2026 melalui setup Project/Employee, bukan parameter atau
   nominal v8/PAYROLL 16–15. Lengkapi dan verifikasi data aktual per program,
   Employee, bulan iuran, upah dilaporkan, NPP, UMP/UMK, kelas risiko dan keluarga
   tambahan. Rekonsiliasi terhadap tagihan resmi BPJS. Uji batas cap/floor,
   pergantian Februari–Maret, kepesertaan dan snapshot Generate. PPh21 telah
   dipasang dan terikat ke Generate; lanjutkan pytest domain/batas TER, API/DB,
   integrasi BPJS/gross-up/refund, browser dan parity Kalkulator DJP pada prompt berikutnya.
   **Exit:** BPJS operasional diterima owner dan PPh21 diverifikasi sebelum net final.
5. **Batch E — run, review, lock, laporan dan UAT (V8-10; fase J–O).** Gunakan
   approved Compensation, policy dan authority Timesheet/Overtime; bangun run,
   exception, approval, immutable lock, adjustment, register dan slip dari
   snapshot yang sama. **Exit:** UAT manual lima Site diterima owner dan gate
   operasional/release dipenuhi. Tidak ada aktivasi atau deployment implisit.

Batch A–C dapat dikerjakan secara lokal dengan fixture disposable sambil keputusan
statutory Batch D dikumpulkan; hasilnya tetap `REVIEW_REQUIRED`. Batch D adalah
dependency untuk **net final, Formula Gate, dan run nyata**, bukan alasan
menunda pembangunan core reference engine. Peta ini mengatur urutan kerja di
roadmap yang sama; tidak mengganti enam tahap/fase A–O di bawah.

## Baseline v8 — posisi aktif 24 Oktober 2026

Referensi desain pada checkpoint 24 Oktober:
[Payroll v8 Engine Master Finalisasi](../../08-REFERENCE/attendance-payroll/sources/Payroll_5_Project_Audit_v8_Engine_Master_Finalisasi.xlsx),
khususnya `41_Engine_Master`, `35_Decision_Queue`, `28_Rate_Lookup_5P`,
`29_Rekonsiliasi_5P`, dan sheet detail yang dirujuk. [Blueprint terbaru](../blueprint_finalisasi_modul_payroll_engine_hris_saas.md)
menjelaskan kontrak target; [review v8](../../07-EVIDENCE/payroll-v8-baseline-review-2026-10-24.md)
mencatat evidence dan drift. Workbook Codex Reference lama menjadi checkpoint sejarah.

**Posisi sekarang: Setup/policy draft tersedia; implementasi aturan v8 belum selesai.**
Acuan UAT utama tetap **Mei 2026, 16 April–15 Mei**, 86 source rows dan 84 aktif
(25/9/7/35/8). Workbook memiliki histori sampai Juli; Mei bukan bulan terbaru seluruh
histori. Pemetaan Project ke canonical `sites.id` telah ditetapkan sebelumnya dan
tidak menjadi blocker. Record database/extract lama tidak diperiksa ulang atau
di-refresh pada pembaruan dokumen ini; jangan menganggap sudah berfingerprint v8.

Legenda: `[x]` checkpoint terbukti; `[~]` tersedia sebagian; `[ ]` belum selesai;
`[-]` gate aktivasi menunggu evidence. Catatan fase lama “1/15” adalah hitungan
full-exit saat checkpoint terdahulu, bukan persentase progress terkini v8.
Tidak ada angka kemajuan baru tanpa evaluasi ulang exit criteria seluruh fase.

### Checklist posisi terkini

Checkpoint engineering 2 November 2026: form Employee kini dapat membuat draft
Compensation `BASE`, FIX_OT, Daily, Shift, Transport, Other, THR, Less Salary dan
Overtime Rate per Duty tanpa extract workbook; BASE Jabatan hanya disalin lewat aksi
eksplisit dengan revisi sumber di manifest. Save/reload dan dua Employee dengan
BASE berbeda pada Jabatan yang sama diverifikasi di browser. Policy Project/Employee
menyimpan kelas bukti per aturan (`SOURCE_CONFIRMED`, `SOURCE_RECONCILED`,
`DESIGN_DEFAULT`, `COMPLIANCE_UNVERIFIED`, atau `UNRESOLVED`), rujukan dan versi sumber
dalam JSON revisi immutable; revisi lama dibaca dengan default `UNRESOLVED`.
Kelas bukti tidak mengubah `DRAFT`, approval, BPJS/PPh21 atau Generate Existing.
Lihat [evidence V8-04/05](../../07-EVIDENCE/payroll-v8-04-05-form-policy-2026-11-02.md).

- [x] **V8-01 — Sumber dan pemahaman:** workbook tersimpan, 41 sheet dibaca untuk inventory/rule/detail; master ENG-01–19 dan dependency DEP-01–04 dipetakan ke blueprint.
- [x] **V8-02 — Rekonsiliasi aritmetika referensi:** hitung ulang Decimal enam relasi source pada `29_Rekonsiliasi_5P`, masing-masing 86/86 cocok (toleransi analisis Rp0,000001). Ini belum engine-to-source UAT; 2 excluded tetap terpisah dari 84 aktif.
- [x] **V8-03 — Dokumen diselaraskan:** blueprint, roadmap dan pointer canonical diperbarui; Toro, default Corp Rate lima Project, Daily entitlement, payer/offset, hidden Loan, kit/Wagely dan batas rounding dicatat.
- [x] **Checkpoint UI existing:** satu panel periode/nav, range badge, KPI redundan dihapus dan status ringkas dipasang. Skrip tidak lagi merujuk KPI; browser fokus 1 PASS pada sesi UI sebelumnya. Perubahan dokumen ini tidak menjalankan ulang browser.
- [x] **V8-04 — Form-first Compensation Employee (engineering lokal):** input BASE dan komponen earning individual tersedia tanpa workbook; default BASE Jabatan hanya dipakai setelah aksi eksplisit dan direkam sebagai sumber. Draft berversi, scoped Site/Employee/periode, dapat disimpan/dibaca ulang dan diajukan melalui lifecycle Compensation. Dua Employee satu Jabatan dapat memiliki BASE berbeda. Rate nyata dan persetujuan approver belum diisi/dijalankan; Generate Existing tetap membaca Saved Profile, dan binding rate ke engine GMI adalah V8-06.
- [x] **V8-05 — Metadata policy v8 (checkpoint 2 November; UI bukti dihapus 3 November):** revisi DRAFT mempertahankan metadata historis kelas bukti, rujukan dan versi sumber; data lama memperoleh default UNRESOLVED pada read. DESIGN_DEFAULT tidak berubah menjadi USER_CONFIRMED/APPROVED. Isi dan keputusan lima Site Mei, kelengkapan BPJS/PPh21, serta penerimaan operator tetap terbuka; BPJS mengikuti setup resmi 2026; draft pajak tidak dipakai Generate Existing.
- [ ] **V8-06 — Reference engine lima Project:** versi aturan baru menggunakan policy revision dan divisor per Project; Corp Rate/absen/regular OT, Daily entitlement, gross/net normalized, payer offset dan hidden Loan. Runtime v1 masih PMR-only; jangan tandai lintas lima Project sudah implemented.
- [ ] **V8-07 — Extract/snapshot refresh dan binding:** review private 86 source rows/84 aktif, matching Employee/Assignment bertanggal, mapping role, source fingerprint v8 dan policy revision. Buat revision baru; jangan menimpa snapshot/rate/source historical.
- [ ] **V8-08 — Source item dan ledger:** approved external OT ber-source key/tanggal/overlap guard; Loan teridentifikasi, obligation kit/direct/payroll/hybrid, Wagely terpisah. Proposal entity workbook belum menjadi schema runtime.
- [ ] **V8-09 — Reconciliation engine/UI:** per komponen per Project hasil source/engine/delta/reason, employer-cost vs cash reconciliation, laporan exceptions dan excluded terpisah. Target engine-to-source 84 aktif belum MATCH.
- [ ] **V8-10 — UAT dan run:** verifikasi terarah disposable, manual UAT lima Project, approved compensation/time/policy dan kontrol run/approval/lock/adjustment/payslip sesuai exit gate fase J–O.
- [-] **Aktivasi payroll nyata:** applicable tax/BPJS/OT rules, enrollment, approvals, final rounding method, time authority dan operational sign-off masih gate. Tax dependency tidak menahan pembangunan core reference engine. Deploy/VPS memerlukan instruksi terpisah.

### Rekomendasi checkpoint 24 Oktober — dibaca melalui arah kerja 2 November

**V8-04 lalu V8-05 tetap Batch A pada [arah kerja aktif](#arah-kerja-aktif--form-setup-payroll-dipertahankan-2-november-2026).**
Owner harus dapat memilih Project dan periode, memilih Employee dari Assignment
efektif, mengisi BASE/FIX_OT/tunjangan dari kontrak atau mengambil default role secara
eksplisit, lalu menyimpan draft dan melihatnya lagi setelah reload tanpa workbook.
Dua Employee dengan jabatan sama boleh memiliki BASE berbeda. Tetap gunakan API,
permission, immutable revision, optimistic version dan approval Compensation existing.
Jangan memindahkan nominal ke policy setup atau membuat compensation writer kedua.

Selaraskan metadata policy dengan kelas bukti v8 (source-confirmed, source-reconciled,
design-default, compliance-unverified) dan reference/version; approval aplikasi adalah
status lifecycle terpisah. Tentukan perluasan kontrak dengan migration additive bila
memang diperlukan; jangan memalsukan label USER_CONFIRMED untuk meloloskan guard.

**Alasan prioritas:** data kontrak/form adalah input dasar engine; menulis kalkulator
lima Project lebih dahulu masih meninggalkan operator bergantung workbook.
Aman dikerjakan pada kode dan fixture disposable lokal. Pengisian data employee pada
DB operasional lokal dilakukan sebagai langkah terpisah setelah daftar field/revision
konkret siap direview; sesi dokumentasi ini tidak mengotorisasinya secara implisit.

Exit batch: form manual create/revise/save/reload, individual rate berbeda pada jabatan
sama, scope Project/periode benar, no workbook dependency, no silent baseline fallback,
dirty-state/retry terjaga dan status sumber tidak menyatakan approval. Setelah itu
V8-06/V8-07 membangun reference calculation dan refreshed reconciliation; V8-08/09
menyambungkan item/ledger dan laporan; V8-10 adalah handoff UAT.

## Mulai di sini — peta pemasangan Payroll GMI

**Ini satu roadmap utama pemasangan Payroll GMI.** Untuk pekerjaan berikutnya,
mulai dari [arah kerja aktif 2 November](#arah-kerja-aktif--form-setup-payroll-dipertahankan-2-november-2026).
Enam tahap berikut merangkum fase teknis yang sudah
ada; bukan enam proyek atau backlog tambahan. Bagian setelah peta ini adalah detail
teknis dan riwayat checkpoint untuk kebutuhan pemeriksaan.

Dokumen tidak digabung secara fisik: register menyimpan keputusan, spesifikasi
menyimpan rumus, dan evidence menyimpan bukti. Roadmap Duty Coverage memiliki
pekerjaan sumber lembur; Project Workspace memiliki tampilan operasional per Site.
Keduanya menjadi dependency yang dirujuk sesuai kebutuhan, bukan roadmap Payroll
kedua. Tidak perlu menyelesaikan seluruh pengembangan kedua modul untuk setiap
perubahan Payroll.

## GMI-first May UAT execution overlay — 22 October 2026

This is the 22 October execution checkpoint. The v8 section above is the current source/design baseline; completed engineering evidence below remains valid only within its recorded scope. It is
organized into three implementation batches and remains inside this canonical
roadmap; it does not replace the existing six-stage / 15-phase lifecycle, reset
completed work, or change accepted authority and policy gates. The source period is
16 April–15 May 2026 (labelled May). The audit reference describes five source
projects, 86 source rows and 84 active UAT rows; these are reference-workbook
claims, not a persisted or independently reconciled employee cohort.

| Batch | Work and exit evidence | Status | Planned change surface |
|---|---|---|---|
| **1 — Inspect, gap map, plan** | Compare current runtime, canonical docs and the supplied workbook/blueprint; classify MATCH / PARTIAL / GAP / CONFLICT / NOT APPLICABLE; identify evidence, adaptation, file list and gates. | **CHECKPOINT RECORDED** in [execution evidence](../../07-EVIDENCE/payroll-gmi-prompt-execution-2026-10-22.md). Source-column mapping has a read-only contract and four focused tests. | `services/payroll_gmi_source_mapping.py`, its tests, this roadmap, Payroll canonical doc, and the dated evidence record. |
| **2 — Configurable source policy and calculation snapshot** | Reuse Compensation, canonical `sites.id`, Setup and approved time. Add effective-dated, Project-scoped policy for confirmed/observed source meanings; preserve source row/column/header and policy version in immutable snapshots; reconcile engine/source values without changing the source workbook. Keep unknown rules in review status. | **PARTIAL DOMAIN CHECKPOINT — 22 OCT 2026.** The five samples are canonical Projects within GMI. Private May extracts and local `REVIEW_REQUIRED` reference snapshots were prepared. The effective Project/period policy **draft editor is implemented and browser-verified** in Setup Payroll; it does not require a private employee-rate source. Per-Project policy evidence/acceptance, binding to the calculation reference service, and source-to-engine reconciliation remain open. See [policy form checkpoint](../../07-EVIDENCE/payroll-gmi-project-policy-form-checkpoint-2026-10-22.md). | Existing Setup/Compensation remain canonical owners; every source file must bind explicitly to its tenant/Project (`sites.id`). |
| **3 — Exceptions, review, immutable lock, reports, UAT handoff** | Keep excluded rows and anomalies as auditable exceptions; prevent duplicate external overtime; provide scoped review, immutable lock and adjustment-run correction path; add minimal register, project totals, statutory separation and exception report. Run targeted syntax/import/route/template and regression checks; prepare manual UAT steps. | **NOT STARTED.** | Provisional: Payroll routes, service/UI/report surfaces and focused tests; reuse the canonical Payroll writer and permission guards. No Project Workspace WIP or separate payroll owner. |

### Progress checklist

**Audit lintas modul 23 Oktober 2026:** [temuan dan gerbang UAT](../../07-EVIDENCE/payroll-module-audit-2026-10-23.md), dan [remediasi temuan audit](../../07-EVIDENCE/payroll-audit-remediation-2026-10-23.md).
Status remediasi diperbarui setelah regresi: PAY-01 mengikat Timesheet ke Site terpilih dan menolak Assignment lintas Project pada periode Generate; UX-01–UX-07 telah dituntaskan di Setup Payroll. PAY-02 menyiapkan schema setup/compensation kosong pada database VPS melalui backup, rehearsal, dan postflight integrity check. PAY-05/06 telah diperbaiki dan diverifikasi pada worktree lokal, tetapi perubahan kode belum dipush/dideploy. Rincian serta batas verifikasi ada di [evidence remediasi](../../07-EVIDENCE/payroll-audit-remediation-2026-10-23.md). Checkpoint database 22–23 Oktober mencatat policy Mei DRAFT/OPEN. Sumber v8 kini menetapkan default rancangan inti; review/persistensi versi policy v8, tarif individual dan ketentuan statutori masih terpisah dari keputusan sumber.

- [x] **PAY-01 (P0) — Cutoff Generate mengikuti Project terpilih:** resolver memakai `sites.payroll_cutoff_scheme` untuk cutoff, Timesheet authority, perhitungan dan snapshot. Generate hanya menerima Timesheet/Overtime lock pada Site dan rentang tanggal yang cocok; Assignment aktif yang overlap lintas Project menolak Generate. Site hilang/beda tenant gagal tertutup, bukan fallback ke default tenant. Regresi dan hasil verifikasi terakhir dicatat di [evidence remediasi](../../07-EVIDENCE/payroll-audit-remediation-2026-10-23.md#pay-01--cutoff-generate-mengikuti-project-terpilih).
- [x] **PAY-02 (P0 VPS) — Policy storage tersedia:** API mengembalikan 503 yang dapat ditangani saat storage belum terpasang; schema disiapkan pada VPS dengan backup, rehearsal, dan integrity/FK postflight. Perubahan kode respons 503 belum dideploy.
- [x] **PAY-05 (P2) — Label canonical dan route pensiun:** salinan UI tidak lagi menyebut DRAFT sebagai approved dan dead code payroll-v2 dibersihkan. Perubahan lokal, belum dideploy.
- [x] **PAY-06 (P2) — Kegagalan sinkronisasi profil sekunder:** kegagalan pasca-Generate tidak menyamarkan draft sukses; retry tidak menggandakan record. Profile save dan Generate tetap tahap terpisah. Perubahan lokal, belum dideploy.

- [x] **Batch 1 / Phase 1:** inspect canonical Payroll/time ownership and current runtime.
- [x] **Batch 1 / Phase 2:** record the MATCH / PARTIAL / GAP / CONFLICT / NOT APPLICABLE map in the dated evidence.
- [x] **Batch 1 / Phase 3:** record the bounded adaptation, initial change surface, and policy/data gates.
- [~] **Batch 2 / Phase 1:** Setup source loading and Compensation configuration accept explicit tenant + canonical Site + effective period without requiring the Site name to equal a workbook label. Owner confirms the five samples are Sites in tenant GMI. Private source extracts for all five Sites are prepared under `instance/private/gmi-payroll-extracts-20261022/` (Git-ignored). Local tenant 2 now has five immutable Setup review shells for Site IDs 6–10, each `DRAFT` for 16 Apr–15 May 2026, linked to the matching private extract fingerprint, with no rates or Employee links. Formula/tariff/policy acceptance remains open. All five local Sites use `MID_MONTH`; project-scoped Payroll employee periods now resolve from the selected Site's `payroll_cutoff_scheme`, with tenant default retained for unscoped resolution.
- **Clarification — UAT workbook vs operational Employee input:** the legacy `payroll_project_setup` and `payroll_project_configuration` routes require a private workbook source. The separate Project Policy form remains available without it. Setup Payroll retains Policy and Review & Riwayat subtabs. The Panduan Alur Kerja Payroll includes a read-only reference of the 27 proposed components in three groups (Earning, Benefit, and deduction), plus separate workbook-only reference rows. Employer contributions are shown as Benefit; Medical is a label-based benefit candidate awaiting owner confirmation. This does not change the component contract or approve policy. The compact Project/Employee scope selector remains beside the tabs. The same Policy form is used in both modes: Project mode saves against the shared Project filter, while Employee mode saves an immutable draft for the selected Assignment Employee and includes the canonical read-only Attendance summary. An Employee without its own revision inherits the latest Project/period policy as the form default; its first save creates an independent Employee snapshot and rejects a stale Project default version. Later Project revisions do not overwrite saved Employee policy. The Employee earnings editor remains hidden, with Compensation services, rate APIs, and saved links preserved; policy drafts do not write or approve Compensation rates. V8-04 still covers entering Employee Compensation using canonical Payroll/Compensation components; workbook data remains optional and must not gate real setup. Employee policy storage requires the explicit additive migration `20261026_payroll_employee_policy_revisions.sql`.
- [~] **Batch 2 / Phase 2:** reference rules are versioned; PMR Bitung Corp Rate uses Project Schedule and keeps Employee Schedule separate. Audit statuses for PMR Cengkareng, Royalindo, Papertech and Toro remain observed/mixed/open; the confirmed PMR formula is guarded from extrapolation. Setup Payroll now provides a per-Project/16–15 period effective policy draft form for all five MID_MONTH samples, backed by immutable Setup revisions without needing an employee rate extract. Schedule/formula/Daily/external-overtime statuses and source evidence are explicit; the draft does not approve formulas, rates or a Payroll run. Binding verified policy revisions to the reference calculation service and reconciliation remains open.
- [~] **Batch 2 / Phase 3:** immutable reference snapshot schema preserves Site/period/policy version/source locator/inputs/results/reconciliation and blocks update/delete. Five local GMI snapshots now contain the May source rows and locators, each `REVIEW_REQUIRED`, with no calculation or final net. Employee-to-engine matching and end-to-end engine reconciliation remain open.
- Local draft setup verification: five `DRAFT` revisions exist for canonical Sites 6–10 and explicit period 2026-04-16–2026-05-15. Each has an empty rate setup; no employee or Compensation links were inserted. A local pre-write SQLite backup was created. Database integrity and foreign keys passed, and Payroll, Timesheet, Attendance, and Compensation row counts were unchanged. The read-only tenant-scoped review register is now visible in Payroll → Setup Payroll → Draft Policy per Site & Periode; formula and tariff decisions remain open.
- [x] **Five-tab Project context cleanup:** Global Payroll guide and Setup labels no longer assume PMR Bitung. A selected Project filters the draft review register, source availability and Setup context; source-unavailable status is shown only in Setup. Readiness, Records and existing Employee/Profile paths continue to use validated `sites.id`. The tenant cutoff panel remains clearly shared. The effective policy draft editor is now in Setup; observed/open formulas and rates remain unapproved.
- [x] **Project/periode policy editor — engineering checkpoint:** API and Setup UI append immutable `DRAFT` revisions per selected Project and explicit `MID_MONTH` period, independent of the private employee-rate source. The form covers Project Schedule, Corp Rate, Daily, external overtime, pay/tax/BPJS periods, BPJS program parameters, component treatment and source references. Existing employee-rate links survive a policy revision. Browser save/reload and scoped API checks passed; see [evidence](../../07-EVIDENCE/payroll-gmi-project-policy-form-checkpoint-2026-10-22.md).
- [x] **Setup Payroll UX audit remediation UX-01–UX-07:** the earlier binder navigated Policy Project, Employee Setup and Review; its one visible Project period synchronized policy/configuration/review, protected dirty edits on period/Project changes, and displayed the effective range. The Employee earnings editor is now temporarily hidden, and the current binder contains only Policy and Review & Riwayat. The compact Project/Employee scope shares one row with the binder tabs; Employee mode reuses the same Policy form, writes its own Employee-scoped DRAFT revision, and adds the selected-Project Attendance summary. Employee rate APIs and storage remain intact. The status panel explains that loaded configuration is setup data, not a Payroll result/approval; retry appears only after a load error. Earlier browser/API evidence is in [audit remediation](../../07-EVIDENCE/payroll-audit-remediation-2026-10-23.md); current behavior is described above.
- [ ] **Form-first operational Employee Compensation — required before live setup:** decouple Employee rate/component authoring from the private UAT workbook loader. Reuse the canonical Compensation API, authorization, component catalogue, effective dates and approval lifecycle; keep workbook values/source locators as optional reference metadata. Verify that all five Project forms can create/revise drafts without a workbook and that no draft becomes approved or payable implicitly.
- [ ] **Five-Project policy review — next operational checkpoint:** For each sampled Project and the May 2026 period, compare the private extract and audit workbook with the form, enter only supported values and source references, and keep unverified formula/tariff/statutory items `OBSERVED_PATTERN` or `UNRESOLVED`. Record which Project/field/effective period still needs owner verification. No policy value was entered into the operational local database by the form implementation checkpoint.
- [ ] **Policy-to-calculation binding and reconciliation:** After the five Project records are reviewed, bind verified policy revision IDs to reference snapshots, reconcile employee/source rows and differences, and retain `REVIEW_REQUIRED` for unresolved cases. Do not enable final net or Payroll run from draft policy.
- [ ] **Batch 3 / Phase 1:** implement exception handling, scoped review, immutable lock and adjustment-run correction.
- [ ] **Batch 3 / Phase 2:** add minimal scoped register, project summaries, statutory split, overtime split and exception report; run focused verification.
- [ ] **Batch 3 / Phase 3:** prepare manual UAT handoff for the stated May source period; owner acceptance remains an external checkpoint.

### Inputs saved in the repository

- [Supplied GMI implementation blueprint](../blueprint_finalisasi_modul_payroll_engine_hris_saas.md).
- [GMI v8 engine master — baseline terbaru](../../08-REFERENCE/attendance-payroll/sources/Payroll_5_Project_Audit_v8_Engine_Master_Finalisasi.xlsx).
- [GMI project audit reference workbook — checkpoint sebelumnya](../../08-REFERENCE/attendance-payroll/sources/Payroll_5_Project_Audit_Codex_Reference.xlsx).
- [Untouched legacy Payroll source workbook](../../08-REFERENCE/attendance-payroll/sources/sumber_legacy_payroll_16-15_original.xlsx).
- [Gap map and implementation checkpoint](../../07-EVIDENCE/payroll-gmi-prompt-execution-2026-10-22.md).
- [Project/period policy form checkpoint and resume steps](../../07-EVIDENCE/payroll-gmi-project-policy-form-checkpoint-2026-10-22.md).

### Source-policy distinctions and gates — diselaraskan dengan v8

- `41_Engine_Master!A5:H23` menetapkan ENG-01–19: default Corp Rate lintas lima
  Project, divisor Project 21/21/21/24/21, komponen terpisah, kontrak individual,
  Daily prorata sebagai design default, payer/eligibility, kit dan presisi.
- Status observed/open di workbook referensi lama tidak lagi menahan **rancangan**
  core lima Project. Kode v1 masih menyimpan status lama dan PMR-only guard; perubahan
  implementasi harus versioned dan diverifikasi, bukan mengubah approval database.
- PPh21/statutory, BPJS membership/rates dan final rounding method adalah dependency
  aktivasi terkait. File asal external OT dan saldo Loan historis bukan blocker untuk
  membangun core; approval/provenance transaksi tetap wajib sebelum dipakai final.
- Label Project adalah provenance. Scope operasional selalu tenant + `sites.id`;
  proposal `project_id` workbook harus dimapping, bukan menghidupkan legacy projects.
- Dua baris excluded tetap arsip. Private extract/data Employee tidak disalin ke
  dokumentasi; automated checks memakai data disposable. Sumber tidak diubah agar
  cocok, formula source bukan attendance authority, dan draft tidak menjadi payable.

Bagian berikut berisi checkpoint bertanggal; interpretasikan klaim “current”,
“belum dideploy”, “blocked” dan “1/15” terhadap tanggal masing-masing. Untuk tindakan
sekarang gunakan checklist v8 di awal dan NEXT EXECUTABLE BATCH di bawah.

### Ringkasan posisi sekarang untuk owner

**Koreksi sumber presensi dan divisor — 8 Oktober 2026 (lokal):** Setup memuat
jumlah presensi employee lewat GET Attendance dari tabel database canonical sesuai
employee/Site/tanggal. Roster, hari dengan check-in, dan Attendance final ditampilkan
terpisah. `attendance.formula_divisor` berasal dari jumlah hadir pada hasil Attendance
final hanya ketika coverage roster periode lengkap; selama belum final nilainya null,
UI menampilkan `—`, dan Schedule Lookup tidak menjadi fallback. Field ini adalah
proyeksi referensi rumus, bukan otorisasi kalkulasi Payroll. Request gagal mempunyai
unavailable/retry, dan pergantian employee/periode membersihkan angka sebelumnya.
Tidak ada perubahan approval, payroll writer, migrasi atau data VPS dari koreksi ini.


**Checkpoint UAT dan pemeriksaan VPS, 7 Oktober 2026:** owner melaporkan satu
employee telah disimpan. Pembacaan read-only kontrak Setup dari database VPS
mengonfirmasi versi 2, satu link individual valid ke Compensation `EMPLOYEE_RATE`,
status DRAFT dan source fingerprint current untuk periode 16 Agustus–15 September.
Ini membuktikan persistensi/read model server, bukan authenticated browser reload,
approval tarif atau kalkulasi. Cohort berisi 25 employee; 24 belum disetup.

Employee UAT belum memiliki Employment period efektif; Assignment periode valid.
Profil Finance aktif tunggal masih unverified, PTKP kosong, nomor/status BPJS kedua
program serta tanggal efektif Finance kosong. Identitas pajak sudah terisi namun
belum divalidasi. Tersedia 31 roster dan 21 pasang punch raw; tidak ada Attendance
Calculation final, Timesheet periode atau Overtime period lock. Tidak ada policy
routing maupun approver Compensation pada tenant. Integritas database OK, foreign
key nol. Tidak ada write, approval, migration atau calculation dalam pemeriksaan.

**Klarifikasi sumber owner / pemeriksaan lanjutan:** kalender gaji dimiliki
endpoint Project/Site. Nilai live Site masih `MONTH_END`, berbeda dari setup 16–15;
konfirmasi scope perubahan sebelum mengubahnya. HR Payroll adalah sumber PTKP/BPJS,
namun data employee terpilih kosong dan profil Payroll lama belum ada. Employment
summary memiliki join_date tetapi periode efektif belum terbentuk. Approver diminta
Superadmin; satu Superadmin aktif ternyata pembuat setup, sehingga tidak boleh
self-approve. Memerlukan approver berwenang yang berbeda, bukan bypass guard.

**Perubahan UAT di VPS diotorisasi owner dan diterapkan 7 Oktober:** Site kini
`MID_MONTH` (16–15 seterusnya). Satu employee yang sudah disimpan mendapat PTKP
`TK/0`, status BPJS Kesehatan dan Ketenagakerjaan `ACTIVE` sebagai nilai UAT;
Finance tetap unverified dengan marker UAT dan nomor peserta tidak dibuat.
Backup/rehearsal serta postflight lulus, integrity OK dan foreign key nol.
Setup tetap versi 2/DRAFT. Self-approval Superadmin tidak diaktifkan; pemeriksaan
non-approving dapat lanjut tanpa menunggu gaji final atau perubahan permission.
Temuan MONTH_END/kosong di atas merupakan kondisi sebelum injeksi ini.

**NEXT / P0:** lengkapi fakta Employment dan Finance berdasarkan sumber resmi,
tetapkan approver berwenang serta accepted component treatment, kemudian lakukan
Attendance final → Timesheet approved/locked → Overtime approved/period locked.
Pembangunan lifecycle run GMI dan rekonsiliasi satu employee mengikuti gate tersebut.
Tidak menyalin tarif individual ke profil legacy atau mengambil baseline Position
untuk menghilangkan warning diagnostik. Detail dan batas checkpoint di
[bukti pemeriksaan pasca-UAT](../../07-EVIDENCE/payroll-pmr-post-uat-2026-10-07.md).


**Koreksi terbaru: penghasilan Payroll dimiliki per employee, bukan per jabatan.**
Setup individual kini terpasang di VPS dengan peserta dari Assignment efektif,
Compensation `EMPLOYEE_RATE` dan link employee immutable. Position menjadi konteks
penempatan/tunjangan bila applicable, bukan sumber otomatis gaji pokok atau FIX OT.
Acuan Excel dipakai secara eksplisit untuk employee terpilih; dua employee dengan
jabatan sama dapat mempunyai nominal berbeda. Tarif Position lama tetap riwayat,
tidak dianggap sebagai konfigurasi individual yang lengkap. Upgrade schema dan
deployment VPS selesai pada code `c958aee`: backup/rehearsal menjaga isi 223 tabel
lama, integrity OK dan foreign key nol. Aplikasi healthy; 25 peserta tersedia.
Checkpoint VPS sebelumnya di bawah merupakan riwayat sebelum koreksi individual.
[Bukti koreksi individual](../../07-EVIDENCE/payroll-employee-setup-2026-10-05.md).

**Aktivasi UAT VPS 5 Oktober 2026 telah diizinkan pengguna.** Schema additive
Compensation/Setup sudah dipasang setelah backup dan rehearsal, tanpa perubahan
baris bisnis; sumber privat dan pilihan khusus periode 2026-09 sudah tersedia di
volume persistent. Perbaikan pembacaan `PAYROLL_SETUP_SOURCE_DIR` dipush ke `dev`
dan dipromosikan ke `main`, kemudian dideploy pada image `7cebe91d36c8` yang healthy.
Integritas database `ok`, foreign-key violations nol. Form tarif dan penyimpanan
DRAFT siap untuk UAT operator; authenticated live save/reload belum dilakukan.
Rincian deployment, backup, tes dan
batas UAT ada di [evidence aktivasi storage](../../07-EVIDENCE/payroll-pmr-uat-storage-2026-10-05.md).
Gaji final dan approval tarif tetap blocked.

**Preflight read-only VPS, 5 Oktober 2026:** Site canonical PT. PRIMA MAKMUR BITUNG
memiliki 25 Assignment efektif (21 Security Officer, 2 SECWAN, 2 DANRU).
Seluruh 518 hari kerja di roster memiliki sepasang punch import mentah; 257 hari
Libur Kerja tanpa punch. Namun tidak ada hasil Attendance final, Timesheet, atau
Overtime period lock. PTKP kosong pada seluruh cohort, profil Finance belum
verified, dan nomor/status BPJS belum lengkap. Tabel Compensation/Setup versi baru
belum terpasang pada saat preflight (sekarang sudah dipasang), routing approval tarif belum ada, serta katalog komponen
masih PROPOSED. **Gaji final dan approval tarif tetap BLOCKED.** Source angka,
jumlah dan urutan tindakan ada di [preflight periode](../../07-EVIDENCE/payroll-pmr-preflight-2026-10-05.md).

**Arahan terbaru 5 Oktober 2026: lengkapi konfigurasi periode 16 Agustus–15 September 2026 untuk
PT. PRIMA MAKMUR BITUNG.** Attendance sudah diimpor di VPS pada checkpoint terpisah;
normal-presence assumption bukan physical proof atau approval payroll.
Tarif kosong Lookup ditetapkan **nonaktif khusus periode ini**, dan null source
tetap dipertahankan. Tarif September dibaca dari Lookup!F38:G41/H39 melalui
extract private; divisor sumber M38:M41 adalah 21, bukan jumlah hadir employee.

**Checkpoint konfigurasi server (tersedia di VPS):** form mencakup rentang berlaku,
scheduled payday 30 September, employee dari Assignment canonical, active/inactive rate,
27 komponen, BPJS per-program, PPh21 dan source/reference transaksi. Save memakai
Compensation draft sebagai owner tarif, lalu konfigurasi immutable versioned
per Site/periode. Reload server, idempotent retry, stale-version dan scoped guards
diimplementasikan. Schema dipasang eksplisit; tidak ada auto-migration/activation.
Penyimpanan versi DRAFT sudah dipasang di VPS; owner melaporkan save satu employee
dan pemeriksaan read-only 7 Oktober mengonfirmasi versi 2. Actual statutory, catalogue
treatment acceptance, compensation approval dan approved/locked time tetap gate
berikutnya. Tanggal pembayaran aktual/tax recognition tidak disamakan dengan
scheduled payday. Pengguna mengikuti rekomendasi **Gross** berdasarkan jejak potongan
PPh21 di Masterdata!AU7/AV7/AW7, dan **half-up IDR pada hasil akhir earning non-statutory**.
Excel hanya menampilkan nol desimal, tidak memakai ROUND; presisi antara dipertahankan.
Keputusan draft ini khusus 2026-09, tidak mengesahkan perhitungan statutory atau
formula production. Bukti dan referensi: [konfigurasi periode](../../07-EVIDENCE/payroll-pmr-configuration-2026-10-05.md).

**Arahan 4 Oktober 2026: mulai Setup Payroll dengan data PT. PRIMA MAKMUR BITUNG pada
`PAYROLL 16 - 15.xlsx`.** Halaman lama menjadi **Setup Payroll**, label field
rata kiri, dan Project lain mendapat alert **belum siap disetup**. Satu filter
Project global dan canonical `sites.id` tetap digunakan.

**Koreksi identitas Project:** nama operasional adalah **PT. PRIMA MAKMUR BITUNG**.
`PMR BITUNG` hanya alias sumber Excel. Importer menerima `--database` read-only
dan `--tenant-id` tujuan untuk mencari Site canonical dan memakai ID tujuan;
ID worktree lokal tidak diasumsikan sama dengan ID VPS. Nama ganda/tenant salah
ditolak. File tarif private tetap perlu diprovision pada runtime tujuan dan tidak
terdistribusi melalui Git.

- **Tersedia di runtime VPS:** sheet Lookup PMR BITUNG, 48 tarif bulan/jabatan
  CHIEF/DANRU/SECWAN/SO, 7 komponen tarif dan Schedule. Source private terikat pada
  tenant/Site yang telah diverifikasi, di luar Git. Tidak ada baris personal yang diimpor.
- **Flow setup:** pilih PT. PRIMA MAKMUR BITUNG → pilih bulan/tahun → pilih employee →
  isi penghasilan individual atau gunakan acuan Excel secara eksplisit →
  aktif/nonaktif komponen → Periksa Setup →
  simpan versi server dengan status DRAFT.
  Default khusus periode 2026-09 berasal dari keputusan pengguna; periode lain
  tetap memerlukan pilihan eksplisit. REPORT/Timesheet memuat header
  periode berbeda; operator melihat catatan sumber.
- **Project lain:** form setup disembunyikan; alert muncul sejak HTML awal di seluruh
  parent tab. API menolak Project tanpa source binding. Flow existing tetap mengikuti
  scope Project yang sama.
- **Batas:** storage individual sudah terpasang di VPS; konfigurasi belum approved. Effective date,
  approved compensation, BPJS/PPh21, payroll run/review dan net final masih terbuka.
  Pemeriksaan setup tidak menghitung gaji atau mengotorisasi pembayaran.
- **Berikutnya:** UAT save/reload per employee untuk PT. PRIMA MAKMUR BITUNG,
  lalu validasi tanggal berlaku dan approval tarif; setelah itu peserta/run/review dari sumber canonical.
  Pengembangan dan semua automated test menggunakan data disposable. Target operasional,
  cutover dan deployment membutuhkan authorization terpisah.
- **UAT terdahulu:** owner menerima bentuk/alur draft sebelum arahan PT. PRIMA MAKMUR BITUNG.
  Acceptance tersebut tidak menggantikan UAT Setup Payroll baru.

Evidence checkpoint baru: [Setup PT. PRIMA MAKMUR BITUNG](../../07-EVIDENCE/payroll-pmr-bitung-setup-2026-10-04.md).
Bagian teknis dan checkpoint lama di bawah adalah riwayat; arahan PT. PRIMA MAKMUR BITUNG ini
menggantikan prioritas preset Head Office/SII dan pengembangan angka buatan pada UI.

Angka **1/15 atau 6,7%** di bagian teknis menghitung fase yang seluruh syarat
akhirnya terpenuhi, termasuk acceptance operasional. Angka itu tidak mengukur
persentase fitur/UI yang sudah tersedia. Untuk mengikuti development sekarang,
lihat **checkpoint tersedia → UAT owner → langkah berikut**, bukan angka tersebut
saja. Bukti checkpoint aplikasi berada pada
[evidence modul draft](../../07-EVIDENCE/payroll-gmi-draft-module-2026-10-04.md).

### Riwayat UAT draft sebelum Setup PT. PRIMA MAKMUR BITUNG

**Status: diterima owner, 4 Oktober 2026, tanpa kendala.** Checklist tetap disimpan
sebagai acuan; tidak perlu mengulang UAT yang sama untuk memulai konfigurasi/run draft.

Gunakan aplikasi development yang memuat `dev` terbaru dan akun HR/Admin dengan
akses Payroll. Buka **Payroll → Rancangan & Simulasi**; path langsung
`/dashboard/admin/payroll?payroll_tab=gmiDesign` pada host aplikasi Anda.
Jika tab belum terlihat, periksa versi aplikasi yang sedang berjalan. Commit sudah
dipush bukan berarti aplikasi/server yang sedang dibuka otomatis diperbarui.

| Cek | Tindakan owner | Hasil yang diharapkan |
|---|---|---|
| Buka UI | Buka tab Rancangan & Simulasi. | Konfigurasi contoh, Komponen dan Hasil simulasi tersedia; status hasil Simulasi. |
| Dua skema | Pilih **Project outsourcing** pada filter bersama di atas navigation, tekan **Kembali ke contoh awal**, lalu **Hitung contoh dua skema**. | Dua hasil muncul: 16 bulan sebelumnya–15 bulan berjalan dan 1–akhir bulan. Seluruh input/angka memakai contoh buatan. |
| Ubah contoh | Pada Konfigurasi: basis **Bulanan**, hari jadwal **20**, unpaid **1**, kasbon **250000**, alokasi EWA/Wagely **500000**. Biarkan potongan lain/alokasi THR nol dan rentang employment kosong. Pada Komponen, pokok **3500000**, FIX OT **500000**, keduanya bulanan; earning lainnya nol. Hitung ulang. | Pada kedua skema: earning **Rp4.000.000**, unpaid **Rp200.000**, seluruh potongan **Rp450.000**, alokasi **Rp500.000**, saldo contoh sebelum pajak/BPJS **Rp3.050.000**. Ini expected sintetis, bukan gaji/net final. |
| Asal angka | Periksa tabel hasil; geser bila perlu. Ubah satu nilai input. | Rincian nilai × faktor dan amount terlihat; hasil lama dibatalkan setelah input berubah, lalu dapat dihitung ulang. |
| Simpan/reload | Tekan **Simpan draf di browser**, lalu reload halaman. | Input tersimpan pada browser/akun/tenant/Project yang sama. Berpindah Project membuka draft Project tersebut. Hasil perlu dihitung ulang; belum tersimpan sebagai master atau payroll run server. |
| Bagian belum selesai | Baca status pajak/BPJS/net final; coba layar sempit bila tersedia. | Ketiganya tetap **belum dikonfigurasi**. Form, tombol dan ringkasan usable; tabel detail dapat digeser. |

Owner dapat menilai apakah nama komponen, pembagian tab, cara input dan rincian hasil
mudah dipahami serta cocok untuk rancangan kerja GMI. Kehadiran nyata dan operator
tidak diperlukan untuk UAT draft ini. UAT formula/kepesertaan/saldo aktual dan
acceptance operasional dilakukan nanti pada tahap 6/Phase O.

Catatan UAT cukup berisi **tanggal/versi aplikasi, langkah yang dicoba, sesuai atau
perlu revisi, dan kendala/usulan**. Gunakan angka contoh; jangan masukkan identitas
atau payroll individu ke repository. Hasil owner dicatat sebagai evidence, lalu
status UAT pada ringkasan ini diperbarui; tidak membuat roadmap kedua.

Setiap checkpoint berikut memperbarui ringkasan di atas: **posisi, UI yang tersedia,
apa yang sudah/belum bekerja, hasil UAT owner dan satu langkah berikutnya**. UAT
draft dapat berjalan bersamaan dengan drafting kontrak konfigurasi/run; belum ada
hasil UAT bukan alasan meminta attendance atau keputusan operator untuk development.

### Petunjuk Setup PMR terdahulu — riwayat, bukan urutan kerja aktif

Bagian ini mencatat desain PMR Bitung saat form masih bergantung Lookup private.
Form Policy Project/Employee sekarang tersedia untuk lima Site. Gunakan
[peta form dan urutan batch aktif](#arah-kerja-aktif--form-setup-payroll-dipertahankan-2-november-2026)
untuk melanjutkan pekerjaan; instruksi Project lain “belum siap disetup” di bawah
tidak lagi berlaku untuk draft Policy.

Buka **Payroll Management → Setup Payroll**. Pada filter Project pilih
**PT. PRIMA MAKMUR BITUNG**, lalu pilih periode dan employee. Isi penghasilan
individual; acuan Lookup Excel hanya diterapkan bila operator memilihnya secara
eksplisit untuk employee tersebut. Jabatan mengikuti Assignment sebagai konteks
tunjangan, bukan pemilik gaji. Tarif sumber kosong tetap null dan nonaktif untuk periode ini.
**Periksa Setup** memvalidasi configuration dan menampilkan tahap yang masih terbuka.
**Simpan versi setup ke server** menyimpan draft tarif melalui Compensation,
lalu konfigurasi Site/periode dengan mapping dan reference immutable. Kedua
transaksi dipisahkan; partial failure dan retry tarif ditampilkan eksplisit.
Project lain mendapat alert **belum siap disetup**.

Untuk memeriksa data HRIS upstream, buka **Sumber Data** pada Project yang sama.
Filter Employee/tanggal dan tautan sumber mengikuti domain owner dan akses actor.
Pemeriksaan readiness tidak menghasilkan gaji atau mengotorisasi kalkulasi GMI.

Flow operasional **existing** tetap:
**Pengaturan Existing → Employee/profil → simpan profil → Timesheet approved/locked
+ Overtime approved/period locked → Generate → Records/Detail → review → Approve**.
Profil tersimpan di server; kegagalan Generate sesudah Save tidak membatalkan profil.
Record historis/approved read-only. Flow existing belum menjadi lifecycle run GMI baru.

Urutan delivery berikutnya pada roadmap yang sama:
**konfigurasi server PMR versioned/effective-dated → approval compensation →
peserta/run/review dari sumber canonical → statutory/reconciliation → payment/slip**.
P0 C/E dan kontrak K menuju Batch 4 J/K/G2/L tetap dependency teknis. UAT terdahulu
dan source Lookup saja tidak menutup Formula Gate H/I atau mengaktifkan pembayaran.

### Enam tahap dan syarat selesai

```mermaid
flowchart LR
    T1["1. Source PT. PRIMA MAKMUR BITUNG"] --> T2["2. Setup konfigurasi"]
    T2 --> T3["3. Validasi tarif dan formula"]
    T3 --> T4["4. Run dan review"]
    T4 --> T5["5. Pembayaran dan laporan"]
    T5 --> T6["6. UAT aktual dan aktivasi"]
```

| Tahap | Hasil dan syarat selesai | Posisi sekarang |
|---|---|---|
| **1. Source PT. PRIMA MAKMUR BITUNG** | Source workbook dipetakan ke canonical tenant/Site; tidak mengimpor personal records sebagai master baru. | Lookup 48 tarif bulan/jabatan disiapkan private. Header periode berbeda tetap terlihat. |
| **2. Setup konfigurasi** | Tarif dan periode versioned/effective-dated dengan canonical mapping; persetujuan tetap melalui Compensation. | Draft individual + Save/Reload + parameter lengkap dan schema terpasang di VPS. Save satu employee dilaporkan owner dan persistensi versi 2 terverifikasi read-only; browser reload serta approval tarif belum diverifikasi. |
| **3. Validasi tarif dan formula** | Approved source, tahun berlaku, applicable BPJS/PPh21 dan rekonsiliasi memenuhi Formula Gate. | Source tarif aktual tersedia; tahun/effective date, statutory dan acceptance masih terbuka. Net final belum dihitung. |
| **4. Run dan review** | Peserta/snapshot/retry/exception/review terhubung ke approved compensation dan authority ADR-005. | Lifecycle run GMI baru belum dibangun; flow existing tetap canonical. |
| **5. Pembayaran dan laporan** | Bank/cash, register, slip dan settlement merujuk snapshot approved yang sama. | Slip/export existing tersedia; lifecycle GMI penuh belum tersedia. |
| **6. UAT aktual dan aktivasi** | Rehearsal, reconciliation, recovery, acceptance dan authorization target terpenuhi. | Migration/deployment Setup telah diotorisasi dan selesai; UAT operator serta payment aktual belum selesai/diotorisasi. |

Pemetaan ke fase existing: **1 = B/D + grain K**, **2 = A/B/C/D/E/F + G1**,
**3 = H/I + Formula Gate**, **4 = J/K/L + G2**, **5 = M/N**, **6 = O**.
Pengembangan boleh memakai fixtures disposable. Gate operasional tetap memerlukan
actual source/policy acceptance; fixture PASS tidak menciptakan fakta tersebut.

### Batas paket sekarang agar pekerjaan tidak melebar

- **Hanya PT. PRIMA MAKMUR BITUNG:** Project lain ditunda dan tidak menerima preset setup buatan.
  Lokasi tetap canonical `sites.id`; PMR BITUNG adalah alias workbook dari Site yang
  telah dipetakan eksplisit. Client tetap owner komersial.
- **Skema awal 16–15:** sesuai source PMR. Dua skema/basis upah dalam desain umum
  tetap riwayat/kapabilitas compatibility; prioritas setup sekarang mengikuti PMR.
- Tarif source tidak otomatis menjadi compensation approved. Tahun/effective date
  diverifikasi karena Lookup tidak menyatakan tahun dan header period berbeda.
- Unpaid, actual Overtime, THR, Kasbon/Wagely, medical dan statutory mengikuti
  source/transaction owner masing-masing; nominal per employee tidak diganti dengan
  angka generic atau diambil otomatis dari workbook sebagai payroll resmi.
- Master versioned server, approval, run/review, statutory dan payment dikerjakan
  bertahap. Server draft individual tersedia di VPS; belum memenuhi approved production configuration.
- Bank integration, GL/Client invoice, analytics, domain lain dan deployment tidak
  ditambahkan ke task setup ini. Approved history dan sumber ADR-005 dipertahankan.

### Dokumen mana yang perlu dibuka

**Bacaan utama untuk owner hanya tiga:** peta ini untuk urutan/status,
[register](../../08-REFERENCE/attendance-payroll/payroll-decision-signoff-register.md)
ketika menentukan keputusan, dan
[spesifikasi P0](../../08-REFERENCE/attendance-payroll/gmi-payroll-p0-formula-specification.md)
ketika meninjau rumus/contoh angka. Buka dokumen lain ketika memerlukan detail/bukti.

| Dokumen | Peran dalam proses | Kapan dibuka |
|---|---|---|
| Roadmap ini | Satu urutan kerja dan status pemasangan GMI. | Setiap melanjutkan pekerjaan. |
| [Register keputusan](../../08-REFERENCE/attendance-payroll/payroll-decision-signoff-register.md) | Keputusan diterima, usulan yang menunggu pengesahan dan fakta yang belum tersedia. | Tahap 1–3 atau ketika keputusan berubah. |
| [Spesifikasi P0](../../08-REFERENCE/attendance-payroll/gmi-payroll-p0-formula-specification.md) | Kamus komponen, rumus draft, kebutuhan sumber dan pembanding. | Tahap 2–3; implementer memakainya kembali pada tahap 4. |
| [Proposal modul/jawaban](../../08-REFERENCE/attendance-payroll/gmi-payroll-design-and-proposed-answers.md) | Pilihan desain berbasis Excel/standar; bukan daftar semua fitur wajib rilis pertama. | Ketika menilai pilihan di register. |
| [Payroll canonical](../../05-MODULES/payroll.md) | Kontrak aplikasi yang sudah berjalan. | Implementer mengecek perilaku/owner; bukan roadmap alternatif. |
| [Audit enterprise 26 September](../../07-EVIDENCE/payroll-enterprise-review-2026-09-26.md) | Baseline masalah dan alasan roadmap dibuat. Temuan awal tidak otomatis masih terbuka. | Menelusuri asal kebutuhan/temuan. |
| [Review workbook 4 Oktober](../../07-EVIDENCE/gmi-payroll-workbook-review-2026-10-04.md) | Bukti pola Excel dan keterbatasan sumber. | Membedakan fakta file dari asumsi/approval. |
| [Batch 3](../../07-EVIDENCE/payroll-gmi-batch3-2026-09-27.md) dan [evidence P0](../../07-EVIDENCE/payroll-gmi-p0-reference-2026-10-04.md) | Catatan apa yang sudah diuji pada checkpoint bertanggal. | Memeriksa bukti tahap 2–3; bukan pekerjaan baru. |
| [Duty Coverage Compensation](duty-coverage-compensation.md#deferred-pr--audit-dan-keputusan-payroll) | Sumber/treatment kompensasi Penggantian; owner Timesheet/Overtime. | Bila pilot memakai Penggantian; acceptance Attendance terkait tetap prerequisite. |
| [Project Workspace](project-workspace.md#11-phase-f--payroll), [audit existing](../../07-EVIDENCE/project-workspace-existing-state-audit.md), [entrypoints](../../07-EVIDENCE/project-workspace-operational-entrypoints-20260917.md) | Workspace WIP/dependency navigasi; dua audit tersebut evidence. Tidak menentukan formula Payroll. | Jika jalur operator pilot memakai Project; periksa entrypoint/permission/parity yang dipakai. |

### Arti status dan checkpoint

`Draft` = rancangan dapat ditinjau; `tersedia lokal` = code/checkpoint sudah ada;
`disetujui` = keputusan yang disebut sudah diterima; `BLOCKED` = ada prerequisite
untuk tindakan/cakupan tertentu yang belum terpenuhi; `siap produksi` memerlukan
gate Phase O. Formula Gate BLOCKED tidak berarti pembangunan draft ikut berhenti.

**12 submodul** adalah kelompok fitur pada proposal; **15 fase/5 batch** adalah
rincian pekerjaan implementasi; **P0/P1/P2** adalah prioritas. Peta enam tahap adalah
cara membaca pekerjaan yang sama. Tidak ada jumlah/progress baru yang ditambahkan.
Angka 1/15 atau 6,7% di bawah hanya menghitung full exit fase roadmap GMI, bukan
persentase kematangan seluruh HRIS atau berarti foundation harus dibuat ulang.

Setiap update berikut cukup menyatakan: **tahap sekarang → hasil yang terbukti →
blocker yang tersisa → satu langkah berikutnya**. Jangan membuat roadmap baru atau
membuka ulang keputusan yang sudah diterima tanpa alasan perubahan yang tercatat.

## Status dan batas eksekusi

```text
FOUNDATION AUDIT COMPLETE
DRAFT MODULE DEVELOPMENT ACTIVE — BOTH CALENDARS
ACTUAL POLICY & AUTHORITY REQUIRED BEFORE OPERATIONAL ACTIVATION
```

Roadmap aktif utama untuk concern Payroll GMI. Dokumen ini mengatur pekerjaan
mendatang; tidak mengganti [kontrak Payroll](../../05-MODULES/payroll.md) atau
[ADR-005](../../04-DECISIONS/ADR-005-attendance-payroll-authority.md).
Pada saat dokumen ini dibuat, belum ada roadmap khusus Payroll GMI; tidak ada
roadmap yang disupersede. [Duty Coverage Compensation](duty-coverage-compensation.md#deferred-pr--audit-dan-keputusan-payroll)
tetap memiliki deferred PR coverage. Keputusan yang menyentuh coverage harus
direferensikan bersama, tanpa writer atau backlog implementasi coverage kedua.

Baseline: [Payroll Enterprise Review dan Payroll Foundation Audit — GMI](../../07-EVIDENCE/payroll-enterprise-review-2026-09-26.md).
Workbook `PAYROLL 16 - 15.xlsx`, sheet utama **Masterdata**, adalah business reference;
formula, cached value, external link, dan label kolom bukan otomatis kebijakan sah.
Gunakan locator dan fingerprint pada evidence; jangan menyalin identitas, rekening,
atau nilai payroll individual ke dokumen repository. Audit tidak diulang pada task ini.

**Progress full exit fase roadmap GMI: 1/15 fase selesai = 6,7%. Total: 15 fase, 5 batch.**

Checkpoint terbaru: Batch 2 ditutup sebagai arah policy/desain. Batch 3 memiliki
G1 Matrix diagnostik yang selesai lokal, draft formula dan reference cases sintetis.
H formula acceptance dan I rekonsiliasi nyata masih terbuka; G2 mengikuti Batch 4.
Formula Gate tetap BLOCKED. Bagian checkpoint sebelumnya adalah history.

**Modul draft — 4 Oktober 2026:** koreksi owner mengotorisasi pembangunan iteratif
dua skema tanpa menunggu data attendance/keputusan operator. Tab Rancangan & Simulasi
menyediakan input sintetis, preview/trace dan simpan draft di browser. Statutory dan
net final belum dihitung; run/persistensi server/approval GMI belum tersedia.
Lihat [evidence modul draft](../../07-EVIDENCE/payroll-gmi-draft-module-2026-10-04.md).

**P0 lokal — 4 Oktober 2026:** tersedia kamus 27 komponen, spesifikasi H v0.1,
requirements source manifest dan reference pack I executable sintetis. Instruksi
melanjutkan P0 mengotorisasi draft/tests lokal, bukan blanket policy acceptance.
Delapan kasus reference dapat diverifikasi; REC-07/08 statutory tetap BLOCKED dan
seluruh real reconciliation masih UNKNOWN. H/I belum frozen/accepted sehingga
progress penuh tetap 1/15; runtime calculation/activation tidak berubah.

Navigasi utama:

- **[Register seluruh pertanyaan dan pengesahan Payroll](../../08-REFERENCE/attendance-payroll/payroll-decision-signoff-register.md)** — satu lembar diskusi: keputusan diterima, detail operator, bukti dan pengesahan tersisa.
- [Proposal 12 submodul dan 74 usulan jawaban — 4 Oktober 2026](../../08-REFERENCE/attendance-payroll/gmi-payroll-design-and-proposed-answers.md) — workbook terbaru dan standar umum mengisi pilihan desain; [evidence](../../07-EVIDENCE/gmi-payroll-workbook-review-2026-10-04.md) membedakan fakta file dan gap runtime. Ini tidak menaikkan progress, mengganti accepted decision, atau membuka Formula Gate.
- [P0: spesifikasi H v0.1 dan reference pack I](../../08-REFERENCE/attendance-payroll/gmi-payroll-p0-formula-specification.md) — kamus komponen dan draft formula executable; [evidence P0](../../07-EVIDENCE/payroll-gmi-p0-reference-2026-10-04.md) mencatat regression/batas checkpoint.
- [Keputusan owner yang sudah diterima](#owner-direction-decisions--pol-01pol-11-2026-09-27).
- [Jawaban operator dan empat gate yang belum selesai](#batch-3--operator-answer-sheet-and-implementation-boundary).
- [Sepuluh kasus rekonsiliasi](#batch-3--i-reconciliation-case-register).
- [Checkpoint G1 terbaru](#g1-local-engineering-checkpoint--contextual-sources-and-snapshots).
- [Panduan seluruh dokumen Payroll](../../05-MODULES/payroll.md#panduan-membaca-dokumen-payroll).

Phase A COMPLETE LOCALLY. B source inventory dan C design checkpoint tersedia;
full exit B/C masih menunggu policy/authority. [Batch 1 evidence](../../07-EVIDENCE/payroll-gmi-batch1-2026-09-26.md).
Batch 2 diizinkan pengguna; paket penyelesaian teknis mencakup decision packets,
component contract, additive compensation schema, resolver, approval adapters,
command API dan read-only readiness. Lihat implementation checkpoint di akhir.
Migration hanya direhearsal pada disposable database; deployment belum dilakukan.
Final policy acceptance dan runtime enforcement belum selesai; checkpoint tidak
dihitung sebagai fase selesai. [Batch 2 evidence](../../07-EVIDENCE/payroll-gmi-batch2-2026-09-26.md).
Perhitungan menggunakan fase yang seluruh exit criteria-nya terpenuhi; checkpoint
desain parsial dan foundation audit tidak menaikkan angka penyelesaian implementasi.

- [x] Foundation audit tersedia sebagai baseline evidence.
- [x] Roadmap, dependency, gate, dan urutan Matrix didokumentasikan.
- [x] Review roadmap dan izin implementasi Batch 1 oleh pengguna pada 2026-09-26.
- [-] Formula Freeze: menunggu authority, policy, dan reconciliation gate.

Legenda: `[ ]` pending; `[~]` partial/in progress; `[x]` completed dengan evidence; `[-]` blocked/waiting policy.
Status ACTIVE berarti concern aktif, bukan izin menjalankan seluruh roadmap.
Task awal penyusunan roadmap hanya mengubah dokumentasi. Pada 2026-09-26 pengguna
mengizinkan Batch 1: safety implementation A, source checkpoint B dan design checkpoint
C. Batch 2–5, formula GMI, migration compensation, deployment dan push belum dijalankan
dalam scope implementasi Batch 1.

## Kontrak yang harus tetap dipertahankan

```text
Employee / Employment → Assignment → employee_rosters
→ attendance_events → attendance_calculations
→ approved/locked Timesheet → approved Overtime / locked period
→ Payroll authority → calculation → snapshot → approval → payslip

SOURCE → POLICY → COMPONENT → FORMULA → TRACE → NET PAY
```

Leave memengaruhi payability melalui owner dan snapshot upstream yang sah. Payroll
tidak menghitung ulang raw Attendance atau rate Overtime secara independen.
Roster tetap mengikuti [ADR-004](../../04-DECISIONS/ADR-004-roster-daily-schedule-authority.md).
`sites.id` adalah satu identity untuk Site/Project/Branch/Penempatan outsourcing;
Client tetap owner komersial. Tidak boleh ada selector lokasi atau writer kedua.
Employment, Position, Assignment, schedule, dan Compensation tetap punya batas jelas.

Matriks Roster dan Matriks Presensi berbagi Project, periode, cohort Assignment,
serta interaksi/urutan browser sesuai [kontrak matriks](../../05-MODULES/attendance.md#keterikatan-matriks-roster-dan-matriks-presensi).
Keterikatan tampilan ini bukan gate finalisasi Attendance atau persetujuan Payroll;
sumber punch matriks masih compatibility projection dan ADR-005 tetap berlaku.

Existing software certification hanya membuktikan flow representatif. Audit terbaru
menemukan F01–F15 dan gap workbook; F01/F02/F03/F06 ditutup lokal pada Batch 1,
sedangkan temuan lain tetap terbuka; status functional lama tidak
berarti enterprise GMI siap produksi. Evidence 33 PASS pada audit adalah historical,
bukan hasil pengujian roadmap atau bukti defect tersebut telah diperbaiki.

## Batch, dependency, dan critical path

1. **Batch 1 — A + B + C:** safety, source authority, rancangan versioned compensation.
   C dapat merancang history/interval; final precedence menunggu D/GMI-POL-02.
   Jika keputusan belum tersedia, tutup checkpoint A/B yang terbukti dan catat C
   parsial; jangan memakai default precedence agar batch tampak selesai.
2. **Batch 2 — D + E + F:** evidence-led policy resolution, component model, readiness.
   Prioritaskan POL-01/02, lalu selesaikan gate C dan authority B yang terkait.
   D boleh menyiapkan decision packet dependency tersebut lebih awal setelah izin
   scope; tidak berarti seluruh Batch 2 otomatis dijalankan bersama Batch 1.
3. **Batch 3 — G + H + I:** G1 blueprint/readiness, formula specification, golden
   reconciliation. G penuh menunggu G2 di Batch 4; H hanya dibekukan setelah gate
   authority/policy. H dan I dapat beriterasi sebelum Formula Gate PASS.
4. **Batch 4 — J + K + L:** engine, run persistence/lifecycle, review/approval, G2
   wiring calculation/trace/summary/variance. Setujui desain grain K lebih awal
   pada B/E/H. Draft kontrak/layar dan rehearsal fixture boleh dimulai sekarang;
   integrasi/migration operasional memerlukan accepted grain dan gate aktual.
5. **Batch 5 — M + N + O:** payment/publication, snapshot reports, owner UAT dan
   controlled-production acceptance. Implementasi selesai bukan izin deployment.

**Critical path pemakaian operasional:** A → B + D (terutama POL-01/02) → C + E → F/G1 dan H ↔ I
→ Formula Gate PASS → kontrak K yang disepakati → J/K → G2/L → M/N → O.
Draft H/I/J/K/G2/L dan struktur M/N dapat beriterasi dengan data sintetis sebelum
gate PASS. Graph ini tidak menjadi alasan meminta data nyata sebelum pembangunan.

## PHASE A — P0 Payroll Safety

**Objective:** baseline akses dan integritas aman sebelum formula real dibuat.

**Scope:** F01 tenant/resource isolation, F02 view/manage/approve separation,
F03 adjustment memicu full recalculation, F06 employee draft payslip gate.
F03/F06 tetap severity P1 pada audit; dimasukkan ke batch safety berprioritas P0.

**Deliverables:** scoped resource guards, matriks action-permission, adjustment
recalculation atas seluruh dependent component/tax/net, publikasi web/mobile konsisten
dengan kontrak sah. Adjustment tidak menimpa approved snapshot.

**Dependencies:** baseline audit; inspeksi targeted route/service sebelum edit;
permission policy existing sebagai dasar, perubahan policy material diputuskan owner.

**Exit Criteria:** foreign-tenant read/write ditolak, view-only tidak mutate/approve,
adjustment setara fresh full calculation, draft tidak terlihat oleh Employee.

**Evidence:** [Batch 1 local verification](../../07-EVIDENCE/payroll-gmi-batch1-2026-09-26.md):
26 unique cases covered across targeted regression/reruns, termasuk browser. Initial
2 fixture failures resolved; final affected-scope rerun 5 PASS / 0 FAIL / 0 SKIP.

**Progress:**
- [x] Tutup F01/F02; tenant/resource/list scope, permission dan browser actions verified.
- [x] Tutup F03/F06; full recalculation/projection parity, profile unchanged, immutable approved dan publication identity verified.

## PHASE B — Canonical Payroll Source

**Objective:** menetapkan owner, adapter, dan consumer setiap input Payroll.

**Scope:** Employee identity, Employment, Position, Assignment, Site/Project,
Base Salary, Compensation, Attendance, Leave, Timesheet, Overtime, Tax Profile,
BPJS, Bank, Deduction. Trace UI → endpoint → service → persistence → snapshot.

**Deliverables:** Payroll Source Authority Matrix; tiap sumber mencatat kategori
`CANONICAL / ADAPTER / DERIVED / LEGACY / MISSING`, owner/writer, identity/tenant,
effective date, revision, precedence, missing-data response, consumer dan bukti.
Satu domain dapat punya beberapa surface tetapi hanya satu writer canonical untuk
fact yang sama. Catat drift Employee Finance vs Payroll profile, jangan pilih diam-diam.
Siapkan kontrak grain konseptual K: Employee + run + calculation revision; pisahkan
earning period, tax period, pay date dan allocation Site lintas periode.

**Dependencies:** source locators audit F09/F10/F12/F15; ADR-004/005;
D/POL-01/02/09/10/11 untuk authority yang belum dapat dibuktikan.

**Exit Criteria:** semua sumber memiliki klasifikasi berbukti; sumber MISSING punya
resolution owner dan blocking rule; seluruh authority yang diperlukan formula disepakati.

**Evidence:** source matrix versioned, code/schema locators dan decision references;
gunakan schema/disposable fixtures, akses database nyata memerlukan scope izin sendiri.

**Progress:**
- [x] Susun source matrix dan kontrak grain konseptual tanpa duplicate writer; lihat checkpoint B di bawah.
- [-] Tutup ambiguity salary/tax/BPJS/deduction authority melalui decision packet D.

## PHASE C — Effective-Dated Compensation

**Objective:** perubahan salary tidak mengubah payroll historical.

**Scope:** salary version, component version, effective_from/effective_to, history,
mid-period change, future salary, reason, approver, overlap dan gap interval.

**Deliverables:** compensation lifecycle dan kontrak resolver versioned, preview
mid-period segment/proration, source version dalam immutable calculation snapshot.
Bandingkan Employee exception, Position, Site/Project dan Rate Card sebagai kandidat
precedence; bukan hierarki yang telah diputuskan.

**Dependencies:** B; D/GMI-POL-02 untuk final precedence dan approver, POL-01/05
untuk periode/proration; E untuk component version. Draft desain boleh lebih awal.

**Exit Criteria:** precedence approved, boundary/overlap/future/mid-period behavior
eksplisit, historical snapshot tetap sama setelah current compensation berubah.

**Evidence:** decision POL-02 dan focused effective-date/snapshot cases; migration
rehearsal disposable bila implementasi persistence kemudian diperlukan.

**Progress:**
- [x] Rancang interval, version, history, reason dan approver contract; lihat checkpoint C di bawah (DESIGN PROPOSAL).
- [-] Finalisasi dan implementasikan resolver setelah POL-02 serta component gate.

## PHASE D — GMI Policy Resolution

**Objective:** menyelesaikan makna bisnis berbasis evidence sebelum formula freeze.

**Scope:** register berikut mempertahankan ID audit, seluruhnya masih terbuka untuk
resolution; temuan formula Excel tidak dianggap CONFIRMED business policy.

- **GMI-POL-01:** tahun/bulan, cutoff 16–15, earning period, pay date, tax recognition.
- **GMI-POL-02:** salary authority/precedence, effective changes, exception dan approver.
- **GMI-POL-03:** FIX OT sebagai guaranteed pay/fixed allowance versus actual Overtime.
- **GMI-POL-04:** unit AE, divisor N/K, external/manual OT, contractual/statutory boundary.
- **GMI-POL-05:** SK/I/C/A, paid/unpaid eligibility, unit, absence rate dan rounding.
- **GMI-POL-06:** THR AA/AL offset, bukti settlement, run dan masa pajak.
- **GMI-POL-07:** AB Less Salary/T Other, sign, tax, recurring/backpay dan provenance.
- **GMI-POL-08:** REG/loan/kasbon/Wagely, consent, balance, settlement dan reversal.
- **GMI-POL-09:** BPJS program/base/rate/cap/risk class serta employee/employer split.
- **GMI-POL-10:** tax identity/PTKP/TER, version, YTD/final reconciliation dan rounding.
- **GMI-POL-11:** duplicate Employee-period keys, external/manual lookup provenance.

**Deliverables:** tiap decision packet berisi pertanyaan, workbook locator, source/
schema evidence, historical code behavior, statutory source bila relevan, proposed
interpretation, confidence beserta alasan, dampak, owner dan acceptance evidence.
Gunakan `CONFIRMED`, `PROPOSED`, `REGULATED`, `UNRESOLVED`,
`OWNER DECISION REQUIRED`; pisahkan fakta regulated dari pilihan company policy.
Verifikasi aturan resmi pada masa berlaku target sebelum freeze, termasuk tax/THR/BPJS;
jangan memilih tarif berdasar tanggal workbook yang tahunnya belum jelas.

**Dependencies:** baseline audit dan source matrix B. Mulai dari evidence yang sudah
ada; jangan meminta semua pertanyaan sekaligus. Eskalasi hanya keputusan unresolved
setelah proposal/confidence tersedia. Deferred coverage PR dirujuk untuk POL-03/04/05.

**Exit Criteria:** semua keputusan yang memengaruhi formula release scope telah
CONFIRMED/REGULATED dengan version/effective period dan penerimaan owner; unresolved
yang dikecualikan punya scope exclusion eksplisit serta blocker, bukan silent default.

**Evidence:** decision log bertanggal, official references, named owner/sign-off;
tanpa data individual dalam repository atau refresh external workbook otomatis.

**Progress:**
- [x] Evidence-led interpretation untuk sebelas policy dan confidence tersedia.
- [-] Resolusi owner untuk business decision yang tidak dapat ditentukan dari evidence.

## PHASE E — Payroll Component Model

**Objective:** satu model komponen HRIS yang bisa dijelaskan dan diberi version.

**Scope:** taxonomy `EARNING`, `DEDUCTION`, `EMPLOYER_CONTRIBUTION`, `TAX`,
`INFORMATION_ONLY`; cash gross berbeda dari taxable gross dan employer cost.

**Deliverables:** metadata `code`, `name`, `category`, `cash_payable`,
`taxable_pph21`, `bpjs_tk_base`, `bpjs_health_base`, `fixed_variable`,
`regular_irregular`, `employee_employer`, `calculation_method`, `effective_from`,
`effective_to`, `policy_version`. Tentukan unit, sign, rounding dan eligibility
yang terkait program; flag BPJS umum tidak menggantikan aturan per program.
Workbook mapping termasuk employer contribution/reversal, THR offset dan backpay
harus mencegah double counting. Jangan menyalin setiap kolom Excel menjadi kolom DB.

**Dependencies:** B authority cukup jelas; C version contract; D klasifikasi/treatment.

**Exit Criteria:** seluruh komponen release scope terpetakan, cash/tax/BPJS treatment
eksplisit dan traceable; unknown component memblokir calculation yang terkait.

**Evidence:** versioned component dictionary, policy references dan synthetic mapping cases.

**Progress:**
- [x] Taxonomy/metadata dan mapping 27 proposed components tersedia dan diuji.
- [-] Sahkan treatment yang masih bergantung pada keputusan D.

## PHASE F — Payroll Readiness Engine

**Objective:** menjelaskan kesiapan setiap Employee sebelum calculate, belum net pay.

**Scope:** Employment eligible pada earning period/run type, Assignment valid,
Salary ditemukan, Position valid jika required, Attendance processed, Timesheet
approved/locked, OT period locked, Tax/BPJS/Bank dan critical deductions tersedia.

**Deliverables:** response `READY / WARNING / BLOCKED` per Employee dan per check,
reason code, affected stage/component, source revision, resolution owner/deep link,
timestamp serta revalidation saat calculation/approval. Matrix memakai hasil ini.
Pisahkan calculation readiness dari payment readiness; bank wajib sesuai payment
method/stage yang disepakati. Jangan menolak final pay karena Employee kini inactive.
`NOT APPLICABLE` memerlukan eligibility rule; zero OT tidak otomatis bypass lock ADR-005.

**Dependencies:** B/C/E dan D eligibility; kontrak run konseptual K.

**Exit Criteria:** missing/ambiguous/stale source terdeteksi sebelum calculate;
warning tidak menyembunyikan mandatory blocker; tidak menghasilkan nilai net palsu.

**Evidence:** focused resolver/API cases per blocker, tenant isolation, revalidation
dan fixture final-pay/no-OT; schema persisten hanya bila disetujui dan diperlukan.

**Progress:**
- [x] Response contract diagnostic per stage/run type dan unresolved policy blockers tersedia.
- [x] Implementasi readiness + compensation source resolver/API dan focused checks tanpa net calculation.
- [-] Activation metadata/eligibility dan transactional run gate J/K menunggu policy terkait.

## PHASE G — Payroll Matrix UI

**Objective:** operator memahami asal, kelengkapan dan alasan angka; Matrix adalah
kontrol operasional yang wajib, bukan dekorasi.

**Scope:** blueprint binder **Overview → Readiness Matrix → Payroll Runs → Payroll
Matrix → Review & Approval → Payment & Payslip → Reports → Setup**. Blueprint dibuat
sebelum implementation; binder diaktifkan bertahap sesuai backend yang tersedia.

**Deliverables:** tujuh UI deliverables: (1) Payroll Readiness Matrix, (2) Employee
Payroll Matrix, (3) Calculation Trace Drawer/Modal, (4) Blocker Deep Links,
(5) Payroll Run Summary Matrix, (6) Previous Period Variance Indicator,
(7) Gross-to-Net visual summary. Seluruh calculation rows component-driven,
per Employee dapat expand source/status/warning/amount/cash-tax classification.

Readiness grid: Employee | Salary | Assignment | Attendance | OT | BPJS | Tax | Bank
| Payroll. Filter READY/WARNING/BLOCKED, Employee search, **satu Project/Site filter**
beridentity `sites.id`, Position dan Pay Group bila authority-nya telah didefinisikan.
Tidak membuat master Pay Group hanya untuk memenuhi filter.

Column contract: Component, Category, Source, Source Status, Quantity, Rate, Base,
Amount, Cash?, Taxable?, BPJS Base?, Employer/Employee, Policy, Effective Date,
Formula/Calculation Trace, Status, Warning. Tidak tampil serentak:

- **Simple View:** Komponen, Sumber, Jumlah, Status.
- **Detailed View:** quantity/rate/base, cash/tax/BPJS classification, policy,
  effective date, warning, category dan employer/employee.
- **Technical Trace:** source authority/record/revision, formula ID, engine version,
  policy version dan calculation timestamp pada advanced drawer sesuai permission.

Gunakan label `READY`, `WARNING`, `BLOCKED`, `INFORMATION`, `NOT APPLICABLE` bersama
icon existing dan warna yang accessible; warna bukan satu-satunya pembeda. Source
dan alasan memakai bahasa bisnis; internals database tidak tampil mentah ke operator.
PTKP blocker menuju Employee Finance hanya setelah B/D menyahkan authority tersebut;
Assignment/Timesheet/Overtime blocker menuju owner masing-masing. Deep link menjaga
tenant, permission, Employee dan periode; tidak membuat field edit master duplikat.

**Dependencies:** G1 pada F + B/E contract; G2 pada J/K/L calculated snapshot.

**Exit Criteria:** tujuh deliverables terhubung ke sumber nyata, reload/persistence,
filter/deep link, permission, empty/loading/error/retry dan stale state terbukti.
Desktop primary, tablet usable, mobile readable/manage-light; tidak mengecilkan
matrix menjadi miniature desktop. Gunakan palette/panel existing
`templates/dashboard/projects/_style.html` sesuai AGENTS, tanpa menjadikan Project
Workspace WIP owner Payroll atau menambahkan library UI baru.

**Evidence:** blueprint lalu focused browser checks/screenshot sintetis untuk
Simple → Detailed → Trace, blocker correction/reload, viewport dan status akses.

**Progress:**
- [x] **G1 / Batch 3 — local engineering:** blueprint, readiness/deep links dan
  read-only snapshot existing tersedia; lihat follow-up G1 pada evidence Batch 3.
  Ini bukan acceptance penuh H/I atau G2; tanpa fake amounts atau calculate action palsu.
- [ ] **G2 / Batch 4:** sambungkan Employee Matrix/Trace/Run Summary/Gross-to-Net ke
  J/K serta variance ke L; G baru selesai setelah seluruh tujuh deliverables verified.

## PHASE H — Formula Specification

**Objective:** membekukan spesifikasi yang dapat diaudit sebelum real engine.

**Scope:** formula release scope dengan tax/BPJS/THR/absence/OT/adjustment treatment
yang sudah resolved; tidak membuat production calculation engine pada fase ini.

**Deliverables:** setiap formula mempunyai Formula ID, Business Name, Inputs,
Authority, Formula, Rate, Rounding, Effective Date, Policy Version, Regulation /
Company Rule, Example, Edge Cases. Contoh ID rancangan: `GMI-PAY-BASE-001`,
`GMI-PAY-ABS-001`, `GMI-PAY-BPJS-JHT-001`, `GMI-PAY-TAX-TER-001`.
Spesifikasikan money precision, rounding per step/final, inclusive boundary, negative
net treatment, YTD/final tax, mid-period salary, joiner/leaver serta correction.

**Dependencies:** B/C/D/E gate, period/grain K disepakati secara konseptual.
Draft spesifikasi dapat dimulai lebih awal tetapi belum berstatus frozen.

**Exit Criteria:** tidak ada formula tanpa ID/source/version atau unresolved material
rule; owner menerima spesifikasi dan differences dari I. Formula Gate di bawah PASS.

**Evidence:** formula catalog versioned, official rule references dengan effective
period, synthetic examples dan reconciliation I; perubahan setelah freeze membuat
version baru serta rerun affected golden cases.

**Progress:**
- [-] Draft H v0.1 P0 tersedia dengan kamus seluruh 27 kode, formula/authority/
  version/rounding/edge cases dan source manifest. Applicable statutory, absence
  pricing, medical/ledger detail dan effective dates belum resolved; seluruh release
  specification belum selesai. Lihat [spesifikasi P0](../../08-REFERENCE/attendance-payroll/gmi-payroll-p0-formula-specification.md).
- [-] Freeze setelah authority/policy dan golden reconciliation diterima.

## PHASE I — Golden Case Reconciliation

**Objective:** menjelaskan perbedaan workbook, policy GMI dan statutory calculation.

**Scope:** minimal normal salary, allowance, OT, absence, BPJS, PPh21, THR, loan,
REG, Wagely, backpay, special/external lookup. Sertakan zero/negative, boundary TER,
rounding, joiner/leaver, mid-period change serta duplicate/source revision cases.

**Deliverables:** case pack membandingkan **Workbook / Normalized GMI Logic /
Corrected Statutory Logic / Difference / Reason** per component, cash gross,
taxable gross, employer contribution, deductions, tax dan net. Classify `MATCH`,
`ROUNDING`, `EXCEL TYPO`, `LEGACY RULE`, `REGULATION CORRECTION`,
`POLICY DIFFERENCE`, `UNKNOWN`. Tolerance harus didasarkan precision policy, tidak
dinaikkan untuk menyamakan hasil. Cached net match bukan bukti formula correctness.

**Dependencies:** workbook evidence dan H draft specification; D menyelesaikan
policy difference. External link yang tidak tersedia diberi UNKNOWN, tidak ditebak.

**Exit Criteria:** seluruh required cases memiliki expected result dan explanation
diterima owner; tidak ada UNKNOWN material di release scope. Kasus yang belum dapat
dibuktikan memblokir cakupannya, bukan dipaksa MATCH.

**Evidence:** sanitized/synthetic fixtures preserving calculation structure, local
reference locators tanpa PII; controlled verification script/reference calculation
terpisah dari production engine J dan reviewer sign-off.

**Progress:**
- [-] P0 menyediakan 10 reference cases dengan independent synthetic expectations,
  trace dan real-reconciliation columns UNKNOWN; 8 reference checks dan 2 statutory
  BLOCKED. Full component-level accepted workbook/statutory comparison belum selesai.
- [-] Tutup difference material bersama D/H sebelum Formula Gate PASS.

## Formula Gate — prasyarat J

Gate ini prasyarat **pemakaian engine J untuk payroll aktual**, bukan prerequisite
untuk seluruh pengembangan J/K/G2. Layar, konfigurasi, kontrak snapshot/run dan
simulasi boleh dibangun sekarang dengan sumber sintetis yang eksplisit. Synthetic
preview tidak dapat disubmit ke approval/payment/publikasi payslip operasional.

**Current: BLOCKED / NOT PASSED.** Gate PASS hanya jika semua berikut selesai:

- [ ] A safety verified; B source authority serta K period/run grain accepted.
- [ ] C compensation precedence/versioning dan D applicable policy resolved;
  E component treatment versioned; F critical readiness blockers enforced.
- [ ] H specification lengkap, monetary/rounding/effective rules dan statutory
  references valid untuk period target; owner menyetujui release scope.
- [ ] I golden pack component-level accepted, tanpa UNKNOWN material atau
  unexplained differences; excluded cases memiliki blocker eksplisit.

G1 mendukung operator review; full G2 tidak menjadi circular dependency untuk J.
Keputusan baru yang memengaruhi frozen formula membuka kembali gate terkait.

## PHASE J — Real Calculation Engine

**Objective:** deterministik menghitung dari authority snapshot dan memberi trace.

**Scope:** responsibilities konseptual `PayrollContextBuilder`, `PayrollInputSnapshot`,
`ComponentResolver`, `AttendancePayabilityAdapter`, `ApprovedOvertimeAdapter`,
`BPJSCalculator`, `TaxCalculator`, `DeductionResolver`, `PayrollCalculator`,
`PayrollTraceBuilder`. Reuse service existing; tidak refactor demi nama class.

**Deliverables:** source/policy/engine-versioned immutable inputs dan results,
component trace, cash/tax/employer totals, full adjustment recalc, idempotent retry
dan stale-authority guard. Overtime adapter mengonsumsi approved locked amount;
Payroll tidak mengambil alih calculation owner Overtime.

**Dependencies:** prototype/kontrak J/K dapat berkembang dari baseline draft dengan
fixture lokal. Kalkulasi aktual memerlukan **Formula Gate PASS** dan accepted K
contract; persistence/integration mengikuti kontrak yang direview.

**Exit Criteria:** same snapshot/version menghasilkan hasil sama; tidak ada mutation
approved history, silent zero/fallback, duplicate amount atau unexplained net gap.

**Evidence:** focused formula/golden/rounding, source-lock/stale, adjustment,
snapshot immutability, idempotency dan net reconciliation tests.

**Progress:**
- [-] Preview draft dua kalender tersedia pada `services/payroll_design.py`; tidak
  membaca sumber payroll dan tidak menyimpan hasil engine aktual. Adapter official,
  statutory, multi-slice dan snapshot engine J masih belum tersedia.
- [-] Kembangkan kontrak/adapter secara iteratif; aktifkan kalkulasi aktual setelah
  Formula Gate dan K contract accepted.
- [ ] Buktikan calculation/trace dan sambungkan G2 menggunakan snapshot nyata.

## PHASE K — Payroll Run

**Objective:** lifecycle enterprise melampaui current unique Employee-period row.

**Scope:** Regular, THR, Bonus, Off-cycle, Final Pay, Adjustment, Correction.

**Deliverables:** run type, period, pay date, participants, source revision,
calculation version, control totals, status, approval; Employee calculation revisions,
correction linkage, exclusion reasons, concurrency/idempotency dan audit history.
Setujui earning/tax/payment grain dan Site cost allocation sebelum schema. Tinjau
existing `(employee_id, period)` uniqueness/consumers, jangan menghapus compatibility
tanpa bukti dan strategi migrasi/recovery.

**Dependencies:** B/D/E/H conceptual grain design mendahului integrasi J. Desain
dan rehearsal lifecycle boleh memakai fixture development sebelum Formula Gate;
operational schema/activation mengikuti accepted contract, A dan gate aktual.

**Exit Criteria:** dua run yang sah pada bulan sama tidak bertabrakan, retry tidak
duplicate, approved correction tidak overwrite, control totals = participant snapshots.

**Evidence:** accepted grain spec; disposable migration rerun/recovery rehearsal,
integration run types, concurrency, tenant guards dan historical compatibility.

**Progress:**
- [-] Sahkan conceptual run/period/revision grain dari B/D/E/H sebelum migration.
- [ ] Implementasikan run lifecycle/persistence dan integrasikan J/G2.

## PHASE L — Review & Approval

**Objective:** keputusan approval berdasarkan angka, perubahan, dan exceptions jelas.

**Scope:** previous payroll variance, zero/negative net, extreme change, missing data,
joiner/leaver/movement, salary change, manual adjustment, tax/BPJS anomaly.

**Deliverables:** review queue, previous comparable period basis, exception reason/
resolution, threshold policy, creator/reviewer/approver separation sesuai permission
policy disepakati; approval history dan source revision revalidation.
Zero/negative net tidak boleh disembunyikan dengan clipping tanpa accepted rule.

**Dependencies:** A permissions, J/K immutable calculations, D thresholds and role
decisions; G2 review/variance projection. Existing approval adapters tidak jadi owner baru.

**Exit Criteria:** actor tak berwenang ditolak, stale/critical unresolved run tidak
bisa approved, variance dapat ditelusuri, approved result terkunci dan audit lengkap.

**Evidence:** focused role-negative, stale/race approval tests, review/reload browser
flow dan owner acceptance contoh variance/exception.

**Progress:**
- [ ] Susun review/variance dan agreed approval action matrix.
- [ ] Implementasi approval guards, immutable evidence serta G2 variance indicator.

## PHASE M — Payment & Payslip

**Objective:** memisahkan approval, penyelesaian pembayaran, dan publikasi slip.

**Scope:** `CALCULATED`, `APPROVED`, `PAYMENT READY`, `PAID`,
`PAYSLIP PUBLISHED` sebagai fakta/lifecycle yang berbeda; bukan otomatis satu enum
linear. Approval tidak membuktikan paid; paid tidak otomatis mempublikasikan slip.

**Deliverables:** payment preparation, settlement reference/evidence, reconciliation,
failed/partial/retry/reversal handling dan publication policy terpisah. Direct bank
integration optional; file export bukan settlement evidence. Payslip memakai approved
snapshot dan owner/tenant guard; current mobile publication contract tetap berlaku
sampai perubahan policy/state disetujui, lalu web/mobile diselaraskan.

**Dependencies:** K/L approved snapshot, Bank authority B, D/POL-06/08 untuk
THR offset/Wagely/loan reconciliation; owner publication/payment policy.

**Exit Criteria:** PAID hanya dengan settlement evidence yang direkonsiliasi,
retry tidak double payment, publication authorized dan draft tetap tersembunyi.

**Evidence:** synthetic settlement/retry/partial/reversal tests, publication access
negatives, owner UAT payment proof dan slip; live bank action memerlukan izin sendiri.

**Progress:**
- [ ] Rancang dan implementasikan payment evidence/reconciliation workflow.
- [-] Sahkan publication policy dan implementasikan gate terpisah dari payment.

## PHASE N — Reporting & Reconciliation

**Objective:** laporan dapat direkonstruksi dari frozen Payroll snapshots.

**Scope:** Gross-to-Net, Payroll Register, Component Report, PPh21, BPJS,
Employer Cost, Client/Site Cost, Payment Reconciliation, Payroll Variance, YTD.

**Deliverables:** read-only report contracts, version/correction/YTD treatment,
control totals dan export filters sesuai scope UI. Historical identity/cost allocation
dibaca dari snapshot yang relevan, bukan current mutable master atau Assignment kini.

**Dependencies:** J/K/L locked/approved snapshots, M payment evidence; D tax/YTD
period rules dan B canonical Client/Site allocation.

**Exit Criteria:** detail = summary = export; totals reconcile ke run/component/
settlement snapshots; historical report stabil setelah master berubah; tenant-safe.

**Evidence:** focused snapshot/report/export parity, YTD correction cases, filter
scope negative tests dan owner report reconciliation.

**Progress:**
- [ ] Bangun report projections dari locked snapshots dan settlement evidence.
- [ ] Verifikasi control totals, historical stability, export dan YTD parity.

## PHASE O — Manual UAT & Production Gate

**Objective:** owner menerima operasi Payroll GMI end-to-end untuk controlled production.

**Scope:** source correction → readiness → calculate → Matrix/trace → review → approve
→ payment evidence → publication → reports, termasuk reopen/stale/correction/recovery.

**Deliverables:** owner UAT case pack, acceptance/issues register, versioned release
scope, target environment/change window, backup/restore and rollback plan, operator
guide, named release/incident owners dan production checklist. Persetujuan akhir
tetap terpisah dari deployment; task roadmap ini tidak memberi authorization tersebut.

**Dependencies:** A–N selesai untuk accepted release scope, G1/G2 lengkap,
Formula Gate PASS, applicable statutory/company-policy acceptance tersedia.

**Exit Criteria:** **REAL GMI PAYROLL READY FOR CONTROLLED PRODUCTION** hanya setelah
owner menerima UAT, semua mandatory checks selesai dan tidak ada unexplained failure,
P0/open material discrepancy, atau critical unresolved policy pada release scope.
Pytest green sendiri bukan production acceptance.

**Evidence:** focused automatic schema/migration smoke, import/syntax, route smoke,
authorization negatives, formula units, golden cases, rounding, snapshot immutability,
net reconciliation; integration/downstream dan browser checks pada flow yang berubah.
Catat PASS/FAIL/SKIP, root cause/fix/rerun dan coverage limit. Gunakan disposable data;
hindari pengulangan suite besar tanpa perubahan/failure baru. Manual UAT owner adalah
acceptance utama, tidak menggantikan integrity/security checks yang wajib.

**Progress:**
- [ ] Selesaikan focused automatic verification dan recovery evidence.
- [-] Owner manual UAT, policy acceptance dan final controlled-production sign-off.

## Evidence dan aturan update progress

Baseline audit tetap evidence, bukan execution checklist. Setiap fase yang dijalankan
nanti menambahkan link evidence di bagian Evidence fase tersebut dan ringkasan tanggal,
commit, scope, decision/version, checks, result, limitation serta owner acceptance.
Simpan completion proof di `docs/07-EVIDENCE/`; jangan membuat canonical architecture
baru dari test report. Update canonical Payroll/ADR hanya sesuai perubahan yang
benar-benar implemented/accepted. Centang fase hanya setelah exit criteria terpenuhi.

## NEXT EXECUTABLE BATCH

**P1 lokal: Batch B, V8-06 → V8-07**, setelah checkpoint engineering
[V8-04/05](../../07-EVIDENCE/payroll-v8-04-05-form-policy-2026-11-02.md).
Pertahankan form Setup Payroll sekarang. Isi/approval rate Employee dan keputusan
policy lima Site adalah checkpoint operasional terpisah; jangan menganggap fixture
PASS sebagai penerimaan data nyata. BPJS mengikuti setup resmi 2026; field pajak tetap draft review.

Kerjakan versi policy/snapshot baru,
reference rules lima Site, refreshed source lineage dan engine-to-source reconciliation
84 aktif untuk komponen yang sudah terverifikasi. Uji Daily parsial secara sintetis; jangan menuntut contoh absen Danru baru
dari sumber untuk mulai development. External OT source audit dan saldo individual
historis berjalan terpisah; data tanpa approval tidak masuk final payroll.

Lanjut Batch C untuk item/ledger dan exception reconciliation, lalu Batch D untuk
verifikasi dan binding BPJS/PPh21 yang terpisah sebelum Formula Gate serta net
final. Batch E baru menutup run, review, lock, laporan dan UAT. Urutan serta exit
per batch berada di peta aktif; checklist v8 tetap mengukur status implementasi.

Gunakan database fixture disposable untuk verification. Default target tetap repo
lokal `hris-saas-1`; jangan menjalankan VPS/deployment, operational import, approval,
payment atau policy activation hanya karena workbook memakai label FIX/FINAL.
Checkpoint PMR September/VPS terdahulu tetap evidence historis, bukan handoff lima
Project Mei. Belum ada Formula Gate PASS atau engine-to-source UAT dari update dokumen ini.

## Batch 1 — Source Authority Matrix (checkpoint B)

Snapshot code setelah baseline `eb11c6c`, diperiksa 2026-09-26. Kategori berlaku
per sumber/surface, bukan klaim seluruh domain sudah selesai. `MISSING` berarti
kontrak enterprise yang disebut belum tersedia pada jalur yang diperiksa. Semua
tenant-scoped source harus resolve melalui `employees.id` dan tenant yang sama;
email adalah compatibility input API Admin, bukan identity snapshot/payslip.

1. **Employee identity — CANONICAL.** Owner Employee; `employees.id`, `tenant_id`,
   business key `employee_number`. Writer Employee service; account bridge
   `employee_account_provisionings` atau explicit Assignment user bridge melalui
   `app.py:_employee_for_user`. Payroll API Admin masih ADAPTER email melalui
   `_employee_by_email`; resource guard memeriksa Employee tenant sebelum akses.
   Consumer: run participant dan employee-self payslip. Missing/ambiguous identity
   harus BLOCKED; email yang sama tidak memberi akses ke payroll orang lain.
2. **Employment — CANONICAL.** Owner Employee; `employee_employments` untuk current
   work information, `employee_employment_periods` untuk episode start/end/rehire,
   history/movement untuk perubahan. Writer `EmploymentService` dan `MovementService`
   di `services/employee/core_service.py`.
   Consumer mendatang: eligibility, joiner/leaver/final-pay. Tidak memakai current
   `is_active` saja untuk historis; period eligibility Payroll masih MISSING/POL-01/05.
3. **Position — CANONICAL / ADAPTER.** `positions.id` dimiliki Organization;
   Employment dan active Assignment memakai coordinator existing, labels hanya
   projection. Bukti `docs/05-MODULES/organization.md` dan
   `services/organization.py`; `core_service.py:update_employment` adalah consumer.
   Payroll tidak menulis Position atau mengasumsikan Position mempunyai salary.
   Dated salary mapping Position masih MISSING/POL-02.
4. **Assignment — CANONICAL.** `assignments`, exact Employee/user bridge dan effective
   start/end, `site_id`, Client serta Position; owner Assignment, writer
   `app.py:_create_assignment` dan canonical update/movement adapter. Payroll
   memperoleh operational scope melalui owner; bukan membuat placement master.
   Consumer: period eligibility/cost allocation. Missing/overlap period harus
   diselesaikan pada Assignment; historical multi-Site allocation masih POL-01/11.
5. **Site/Project — CANONICAL; legacy location metadata — LEGACY.** `sites.id`
   satu operational identity; `clients.id` commercial owner. Alias branch/project
   bukan numeric mapping otomatis. Consumer: scope/cost/filter. Snapshot Payroll
   Site tidak boleh berganti akses karena Employee pindah Site saat ini.
6. **Base Salary — ADAPTER / MISSING enterprise authority.** Current generation
   `POST /api/payroll/generate` menerima salary_base, `_calculate_payroll` memakai
   argumen itu dan `_upsert_payroll_profile_for_employee` menyimpan default. Profile
   `payroll_employee_profiles.salary_base` mutable satu row/Employee; bukan dated
   contractual authority. Consumer engine/snapshot. Final salary owner/precedence
   harus POL-02; tidak otomatis diambil dari workbook J, Position, atau Site.
7. **Compensation — CANONICAL current calculation-input profile; MISSING dated
   compensation contract.** `GET/POST /api/payroll/profile` → profile helpers →
   `payroll_employee_profiles` default allowance/deduction JSON, scheme, OT/THR/BPJS
   switches. `updated_at` adalah audit timestamp, bukan effective interval/version.
   Consumer `_calculate_payroll`. Batas C merancang versioning; belum ada writer baru.
8. **Attendance — CANONICAL / DERIVED.** `attendance_events` factual owner;
   `attendance_calculations` processed/final results. Payroll hanya consumer melalui
   Timesheet, tidak membaca raw attendance sebagai official authority. Legacy
   `attendance`/dry-run summary adalah LEGACY preview, tidak dapat authorize payment.
9. **Leave — CANONICAL / ADAPTER.** Leave request, approval dan leave policy milik
   Leave; processed Attendance/Timesheet membawa paid/unpaid classification melalui
   `request_kind`. Consumer Payroll payability; jangan menulis classification baru
   dari singkatan workbook. Ambiguity SK/I/C/A → POL-05; preserve coverage deferred PR.
10. **Timesheet — CANONICAL / DERIVED locked source.** `timesheets`, entries dan
    `timesheet_version`, active approved state + locked_at; writer Timesheet service
    di `app.py`, adapter `_canonical_payroll_authority`. Reopen membatalkan draft
    authority. Missing/unapproved/unlocked/stale → BLOCKED, tidak ada raw fallback.
11. **Overtime — CANONICAL / DERIVED locked source.** Approved `overtime_calculations`
    dan `overtime_period_locks` dengan lock_version; Overtime owner menghitung amount.
    Payroll source snapshot mencatat IDs, versions, approved minutes/amount. Manual
    Payroll rate/amount tidak boleh menggantikan authority. Lock wajib termasuk zero
    approved OT menurut current contract; FIX OT AE/divisor masih POL-03/04.
12. **Tax Profile — CANONICAL Employee Finance facts / ADAPTER Payroll config /
    MISSING convergence.** `PayrollFinanceService.update_profile` menulis
    `employee_payroll_finance_profiles.tax_number/tax_status/ptkp_status`; Payroll
    saat ini membaca `payroll_employee_profiles.tax_status` dan tenant tax settings
    melalui `_payroll_tax_config`. Tidak ada bridge yang membuktikan kedua nilai sama.
    Final source, effective tax status, YTD/final tax → POL-10; freeze BLOCKED.
13. **BPJS — CANONICAL Employee Finance membership / ADAPTER calculation config /
    MISSING program policy agreement.** Finance menyimpan nomor/status membership;
    Payroll profile menyimpan flags, `_payroll_bpjs_rates/_payroll_bpjs_caps` settings.
    Snapshot menyimpan calculated program amounts. Base, cap, risk class dan split
    employee/employer harus POL-09; status membership bukan rate authority.
14. **Bank — CANONICAL.** `PayrollFinanceService.upsert_bank_account/archive_bank_account`
    → `employee_bank_accounts`, Employee FK, primary unique active index,
    verification_status, audit timestamps/soft deletion. Consumer payment M masih
    MISSING; payroll CSV bukan settlement. Missing primary/verification merupakan
    payment-stage check sesuai accepted payment method, bukan semua calculation gagal.
15. **Deduction — ADAPTER / MISSING ledger authority.** Profile default_deduction_json
    dan scalar potongan_lain adalah current calculation inputs; period adjustment
    kini hanya menulis draft Payroll, tidak mengubah default recurring profile.
    Loan/REG/Wagely ledger, consent, balances, settlement/reversal belum authoritative
    pada jalur ini; POL-08 harus resolve sebelum komponen tersebut difinalkan.
16. **Payroll result — CANONICAL / DERIVED.** `_create_payroll_record` → `payroll`
    menyimpan Employee ID, period, source authority/revisions, breakdown dan JSON
    projections. Batch 1 menambah server-owned `breakdown.calculation_inputs` tanpa
    table baru. Adjustment full engine dari snapshot; approved history read-only.
    Current uniqueness Employee+period belum menggantikan kebutuhan Run/revision K.

Keputusan B: physical owner existing di atas teridentifikasi; final business authority
salary/tax/BPJS/deductions masih unresolved. **Checkpoint source inventory selesai,
Phase B belum full exit.** Source inventory ini berasal dari checkpoint awal.
Penyelesaian teknis Batch 2 kini menambah compensation resolver dan approval
foundation; aktivasi metadata/policy real tetap belum tersedia.

## Batch 1 — Effective-Dated Compensation Contract (checkpoint C)

**DESIGN PROPOSAL; belum schema atau kebijakan aktif.** Owner yang diusulkan adalah
Compensation dalam domain Payroll, memanfaatkan profile/input boundary existing;
Employee, Organization, Assignment dan Overtime tetap owner masing-masing. POL-02
menentukan apakah proposal ownership dan precedence diterima.

Record konseptual: tenant_id, employee_id atau typed scope reference yang disetujui,
salary_version, component_version, effective_from/effective_to, currency, component
code/amount/unit, source_document_reference, reason, created_by/at, reviewed_by/at,
approved_by/at, supersedes_version, policy_version. Jangan memakai satu opaque
scope_id untuk mencampur Position, Employee dan Site. Component contract final di E.

Lifecycle rancangan: draft → review → approved version → effective/superseded;
rejected/cancelled punya audit reason. Effective adalah applicability by business
date, bukan cron yang menimpa current row tanpa history. Approval sebelum future
effective date tidak membuat salary berlaku lebih awal. Approved input versions
immutable; koreksi membuat version/supersession eksplisit. Approver dan larangan
self-approval difinalisasi pada kontrak POL-02 di akhir dokumen; belum ada
permission key, assignment approver atau runtime approval kompensasi baru.

Resolver contract rancangan:

- Input: tenant, exact Employee, employment episode, earning period, component,
  applicable policy version dan authorized exception references.
- Gather candidate Employee exception / Position / Site / Rate Card beserta source
  version dan interval. Precedence mengikuti finalisasi POL-02 di akhir dokumen:
  approved Employee exception per komponen mendahului approved Site + Position
  rate. Konflik satu tingkat tidak dipilih otomatis; fallback tetap TERBUKA.
- Output: RESOLVED dengan source/version/effective slice/reason, MISSING, AMBIGUOUS,
  atau POLICY_REQUIRED. Missing/gap/overlap yang belum punya approved rule memblokir
  komponen terkait; tidak memilih latest updated_at atau zero salary secara diam-diam.
- Interval boundary diusulkan inclusive tanggal bisnis pada UI dan normalized
  half-open internal interval saat desain schema; pilihan final harus konsisten
  dengan earning period POL-01 dan tidak menimbulkan satu hari double-paid.
- Mid-period changes membagi earning period pada setiap perubahan salary/component/
  employment/assignment yang relevan. Denominator kalender/working day/scheduled day,
  paid/unpaid eligibility, rounding per slice/final harus POL-01/02/05, bukan diputuskan
  oleh algoritma split. Overtime tetap mengambil approved amount upstream.
- Future salary tidak mengubah earlier slices. Historical payroll menyimpan resolved
  versions, original source values dan policy, bukan melakukan current-master join.
- Validation scenarios: tepat effective_from/to, overlap, gap, future approval,
  joiner/leaver/rehire, dua perubahan dalam cutoff, Site movement, correction setelah
  draft/approval, same-day version collision dan actor tenant mismatch.

**Yang sudah diimplementasikan pada A:** snapshot input untuk deterministic adjustment
serta immutable approved result. **Yang belum:** compensation history table, effective
resolver, source precedence, mid-period prorata dan migration. C design checkpoint
selesai; final C tetap menunggu POL-02 dan E.

**Catatan authority untuk paragraf historis di atas:** deskripsi tersebut adalah
checkpoint Batch 1, bukan status runtime terbaru. Foundation history/resolver dan
migration Compensation telah tersedia pada Batch 2 di
`services/payroll_compensation.py` dan
`migrations/20260926_payroll_compensation_batch2.sql`, default-off dan tanpa backfill.
Kontrak terbaru ada di [Payroll canonical](../../05-MODULES/payroll.md).
UI konfigurasi GMI berikutnya harus memakai ownership/versi tersebut; foundation
tersedia tidak berarti migration/approval rate atau activation operasional selesai.

## Batch 1 — Conceptual Run Grain untuk gate B/H/K

Proposal untuk review: satu Run mempunyai tenant, type, earning interval, payment date,
tax period, participant set; satu participant beridentity Employee + employment episode
yang relevan, dengan calculation revisions eksplisit. Correction merujuk approved
revision lama, tidak overwrite. Site allocations menjadi child breakdown dalam satu
result yang direkonsiliasi, bukan duplicate Employee payroll tanpa run identity.

POL-01/11 harus menyelesaikan workbook month/year dan duplicate keys; suatu duplicate
bisa salah input atau legitimate run berbeda dan tidak dapat dibuktikan hanya dari
Employee+bulan. Tax period tidak otomatis identik dengan cutoff 16–15 atau label month.
No schema/migration sampai grain, tax recognition, multi-run uniqueness dan correction
semantics diterima. Kontrak ini adalah prerequisite design, bukan K implementation.

## Batch 2 — Evidence-led decision packets D

Status 2026-09-26: **PARTIALLY CONFIRMED / OWNER DECISION REQUIRED**. Pengguna telah
mengonfirmasi sebagian POL-01/02; keputusan terperinci dicatat di bawah. Fallback
tetap TERBUKA atas instruksi pengguna; sebelas policy belum seluruhnya accepted.
Seluruh locator di bawah merujuk
hasil audit Masterdata pada evidence baseline, bukan pembacaan ulang data personal.
`CONFIRMED` berlaku pada observasi evidence/runtime yang disebut eksplisit;
`REGULATED` adalah batas regulasi, bukan pengesahan penerapannya ke tahun workbook.
Tidak ada rate, tahun, salary precedence atau zero fallback baru yang diaktifkan.

- **GMI-POL-01 — periode.** Evidence CONFIRMED: label bulan BA dan nama workbook
  16–15 belum menetapkan tahun, earning interval, payday atau masa pajak.
  Runtime `_resolve_pay_cycle` adalah resolver existing, bukan bukti periode GMI.
  OWNER CONFIRMED: September = 16 Agustus–15 September, dibayar 30 September;
  skema kedua 1–30 September dibayar 10 Oktober. Earning period, payment date dan
  tax period dicatat terpisah. Tahun workbook, eligibility/prorata, aturan tax
  recognition dan fallback tetap TERBUKA. F masih meminta tanggal eksplisit;
  keputusan dokumentasi ini belum mengaktifkan resolver periode baru.
- **GMI-POL-02 — compensation.** Evidence CONFIRMED: AZ menggabungkan Project AX,
  bulan BA, Position E; lookup mengisi J/O:S/N, bercampur formula dan manual.
  Runtime profil Payroll memiliki salary_base current tanpa effective history;
  Employee Employment/Assignment tetap owner jabatan/penempatan, bukan rate card.
  OWNER CONFIRMED (arah desain): rate per canonical Site + Position dengan periode
  efektif dan exception Employee yang disetujui. Precedence dan approver kini
  FINALIZED FOR DESIGN sesuai finalisasi POL-02 di akhir dokumen. Mid-period
  denominator dan fallback tetap TERBUKA. C belum menjadi resolver runtime.
- **GMI-POL-03 — FIX OT.** Evidence CONFIRMED: O terpisah dari lembur aktual AE:AG
  dan ikut basis AF. Runtime approved Overtime adalah satu-satunya sumber lembur
  aktual Payroll menurut ADR-005. PROPOSED (medium): komponen FIX_OT terpisah,
  tanpa menganggapnya actual overtime atau pengganti kewajiban lembur. Definisi
  guaranteed pay/allowance, eligibility dan tax treatment memerlukan dokumen kerja
  serta keputusan HR/Payroll. Dependency POL-02/04 dan deferred coverage PR.
- **GMI-POL-04 — unit/divisor.** Evidence CONFIRMED: AE berlabel hari; AF umumnya
  (J+O)/N, sebagian berbeda/eksternal; AG mengalikan AF dan AE. Runtime Overtime
  menyimpan approved minutes/amount. PROPOSED (low untuk makna unit): preserve
  reference unit, pisahkan company calculation dari statutory computation dan
  rekonsiliasi terhadap approved upstream. Owner perlu mengesahkan unit, divisor,
  multiplier, rounding dan dasar kontraktual; jangan mengubah hari menjadi jam
  secara otomatis. REGULATED: formula upah sejam PP 35/2021 menggunakan 1/173
  upah sebulan; bukan pembenaran divisor harian workbook.
- **GMI-POL-05 — absence.** Evidence CONFIRMED: M/AN menyimpan ketidakhadiran dan
  potongannya, label SK/I/C/A tidak cukup membuktikan payability. Runtime Leave
  policy dan approved Timesheet tetap sumber status, bukan interpretasi Payroll
  terhadap label Excel. PROPOSED (medium): paid/unpaid eligibility eksplisit per
  sumber/policy version, dengan unit dan rounding yang disahkan. Owner HR/Payroll
  perlu menetapkan mapping serta joiner/leaver/partial-period treatment. Tidak
  mengasumsikan semua izin/sakit dipotong atau semua nilai kosong berarti nihil.
- **GMI-POL-06 — THR.** Evidence CONFIRMED: AA/AL mempunyai 258 pasangan nonzero
  sama besar; kesamaan tidak membuktikan pembayaran. Runtime belum menyediakan
  settlement allocation GMI untuk menjelaskan offset tersebut. PROPOSED (medium):
  THR obligation terpisah dari linked payment allocation; cegah double cash dan
  jangan menghapus taxable earning hanya karena sudah dibayar. Owner Finance/Payroll
  perlu bukti settlement, run/payment date dan masa pajak. AL kategori information
  hanya proposal sampai makna diterima, bukan instruksi menghapus potongan existing.
- **GMI-POL-07 — adjustment.** Evidence CONFIRMED: AB berlabel Less Salary tetapi
  ditambahkan pada AC; T Other juga memengaruhi beberapa formula basis pajak.
  Runtime allowance/deduction dictionaries belum membuktikan adjustment provenance.
  PROPOSED (medium): AB menjadi BACKPAY_CANDIDATE, bukan keputusan backpay final;
  setiap jenis memiliki sign, earning period, recurring flag, taxable treatment,
  reason dan approval reference. Owner Payroll perlu dokumen sumber dan klasifikasi.
- **GMI-POL-08 — deductions.** Evidence CONFIRMED: AI/ AJ/ AK/ AM adalah scalar
  Loan/REG/Wagely/Other, bukan bukti ledger atau consent. Runtime profile deductions
  bukan installment ledger. PROPOSED (high untuk kebutuhan kontrol, low untuk makna
  REG): obligation, outstanding balance, authorized installment, settlement,
  reversal dan explicit nil declaration. Owner Finance/Payroll perlu mendefinisikan
  REG serta sumber saldo/otorisasi. Readiness BLOCKED tanpa authority; tidak
  menginterpretasikan absennya ledger sebagai saldo nol.
- **GMI-POL-09 — BPJS.** Evidence CONFIRMED: U menggabungkan JKK/JKM dan AP
  aggregate Employee tidak menjelaskan split program; tahun dan rate/cap applicability
  belum diketahui. Runtime Payroll config dan Employee finance membership merupakan
  sumber berbeda yang belum menjadi program policy GMI. PROPOSED (medium): split
  JKK/JKM/JHT/JP/Kesehatan, employee/employer, effective base/rate/cap dan exemption.
  REGULATED: PP 46/2015 Pasal 17 mendefinisikan basis JHT dari upah pokok dan
  tunjangan tetap. Owner perlu tahun, kelas risiko, program, kepesertaan dan basis
  aktual; referensi ini tidak membekukan seluruh rate/cap program untuk workbook.
- **GMI-POL-10 — tax.** Evidence CONFIRMED: G→H/TER dan AS:AU memuat taxable-base
  logic serta fallback; perlakuan employer JP/JHT perlu rekonsiliasi. Runtime
  payroll_employee_profiles.tax_status dan Employee finance PTKP dapat berbeda.
  PROPOSED (medium): pilih satu tax authority dengan effective PTKP/identity,
  program/component treatment, tax method dan final-period reconciliation. F
  mendeteksi conflict PTKP antar sumber tanpa memilih salah satu secara diam-diam.
  REGULATED: PMK 168/2023 membedakan TER masa selain terakhir dan rekonsiliasi masa
  terakhir; employer JKK/JKM/kesehatan termasuk penghasilan, sedangkan perlakuan
  iuran pensiun/hari tua mengikuti ketentuan tersendiri. Owner Payroll/Tax perlu
  menetapkan data, metode, tahun, YTD dan last-period facts sebelum acceptance.
- **GMI-POL-11 — source integrity/run grain.** Evidence CONFIRMED: duplicate
  Employee-month/lookup keys, 16 external links, manual AW dan error reference pada
  summary/transfer ditemukan audit. Runtime current payroll grain belum membuktikan
  distinct GMI runs. PROPOSED (high): quarantine reference errors/external values,
  classify duplicate versus legitimate multi-run, lalu reconcile totals. Owner
  Payroll/Finance perlu source-of-record dan alasan duplicate. Tidak deduplicate,
  overwrite manual values, atau import workbook ke operational tables pada Batch 2.

Referensi resmi untuk regulatory constraints (ditelusuri 2026-09-26):
[PMK 168/2023, DJP](https://www.pajak.go.id/id/peraturan/petunjuk-pelaksanaan-pemotongan-pajak-atas-penghasilan-sehubungan-dengan-pekerjaan-jasa-1),
[PP 46/2015, BPJS Ketenagakerjaan](https://www.bpjsketenagakerjaan.go.id/assets/uploads/peraturan/15122015_104556_PP%2046%20Tahun%202015.pdf),
[PP 35/2021, JDIH Kemenko Infrastruktur](https://jdih.kemenkoinfra.go.id/cfind/source/files/pp/2021/salinan-pp-nomor-35-tahun-2021.pdf).
Applicability, amendments dan rate/cap pada tahun run harus diverifikasi kembali
ketika policy difinalisasi. Regulasi tidak membuktikan semantik internal workbook.

## Batch 2 — Component contract E

`services/payroll_components.py` menyediakan 27 **proposed** component definitions,
version `payroll.components.v1`, dengan category EARNING / DEDUCTION /
EMPLOYER_CONTRIBUTION / TAX / INFORMATION_ONLY. Setiap definition memuat code,
name, owner/source, workbook locator, policy references, cash payable, PPh21,
BPJS TK/Health base, fixed/variable, regular/irregular, employee/employer,
calculation method, effective interval, policy version dan state.

Unknown memakai `None`, tidak diubah menjadi False atau zero. Contract menolak
invalid classification/boolean/date/policy reference dan noncash category yang
berusaha menjadi Employee cash. `activation_errors()` hanya structural validation;
**bukan approval workflow, policy signature, database activation atau tax engine**.
Semua 27 definitions tetap PROPOSED dan gagal activation validation. Category
proposal dapat berubah setelah keputusan; tidak dipakai menghitung existing payroll.

Subtotal workbook adalah INFORMATION_ONLY; program BPJS dipecah secara konseptual
meski locator aggregate sama. Pemecahan bukan bukti nominal masing-masing. AA/AL,
FIX OT dan AB diberi nama yang mempertahankan ambiguity. Tidak ada tabel per kolom,
rate hardcoded, formula execution, real data import atau compensation migration.
E final exit menunggu metadata policy accepted dan integration G/J/K.

## Batch 2 — Read-only readiness F checkpoint

`GET /api/payroll/readiness?employee_id=<id>&period_start=YYYY-MM-DD&period_end=YYYY-MM-DD&run_type=REGULAR`
memerlukan explicit dates (maksimum 366 hari inklusif) dan run type REGULAR, THR,
BONUS, OFF_CYCLE, FINAL_PAY, ADJUSTMENT atau CORRECTION. Ini diagnostic source API,
bukan endpoint calculate, payroll preview nominal atau authority token.

Guard memakai existing Payroll module/tier dan view_payroll. Tenant berasal actor;
Employee harus exact ID dalam tenant. Client/Site dari session actor memeriksa
seluruh dated Assignment slices; foreign slice memblokir seluruh response.
Client tidak dapat mengirim tenant/site override untuk memperluas scope.
Connection menggunakan query_only + read transaction, tanpa schema ensure,
commit, auto-seed, recalculation atau operational mutation. Missing table/source
menghasilkan blocker; schema/query unavailable menghasilkan HTTP 503 tanpa SQL/PII.

Checks: Employee, employment episode, dated Assignment, Position, salary, approved
locked Timesheet, final/locked Attendance beserta linked versions dan kelengkapan
setiap hari, Overtime period lock termasuk nihil, Tax source conflict, BPJS, Bank,
deduction authority dan policy/component freeze. Employment memakai tanggal
ACTIVE/ENDED, bukan current is_active sebagai pengganti historical eligibility.
Salary current masih WARNING walau positif karena effective authority belum final.

Response menyimpan reason_code, status READY/WARNING/BLOCKED, owner, policy IDs,
source record references, evaluated_at dan deterministic source_revision hash.
CALCULATION/PAYMENT terpisah; Bank hanya PAYMENT. Hash source berubah ketika fakta
berubah, bukan proof approval. Nominal gaji, rekening, NPWP, nama/email Employee
serta raw source snapshots tidak dikirim. Response Cache-Control no-store.
Link menuju owning workspace existing jika permission tersedia; link bukan grant
akses atau klaim filter Employee otomatis diterapkan. Client resolution_url dapat
null; owner/reason tetap tersedia untuk tindak lanjut sesuai scope.

**DIAGNOSTIC_ONLY**, can_calculate_real_gmi=false, approval_token=false dan
requires_revalidation=true selalu eksplisit. POL-01..11 dan deduction authority
memblokir real GMI. Readiness belum menjadi gate generation/approval existing:
full F/J/K harus revalidate source revisions dalam transaksi eksekusi saat policy
accepted, dengan per-run eligibility dan exception handling yang sudah disahkan.
Tidak ada UI baru pada checkpoint ini; browser UAT readiness belum merupakan
coverage yang diklaim. F final exit serta full B/C/D/E tetap belum complete.

## Keputusan owner POL-01/02 — 2026-09-26

Authority: jawaban langsung pengguna setelah checkpoint Batch 2. Jawaban terbaru
mengoreksi rentang pembayaran skema kalender sebelumnya menjadi **tanggal 10**,
bukan rentang 10–15. Ini acceptance keputusan bisnis yang disebut eksplisit,
bukan bukti bahwa runtime, schema atau formula sudah mengimplementasikannya.

### POL-01 — CONFIRMED untuk skema dasar; fallback TERBUKA

- Skema cutoff: tanggal 16 bulan sebelumnya sampai tanggal 15 bulan payroll.
  Contoh payroll September: **16 Agustus–15 September, gajian 30 September**.
- Skema kalender: tanggal 1 sampai akhir bulan payroll.
  Contoh payroll September: **1–30 September, gajian 10 Oktober**; tanggal bayar
  skema ini adalah tanggal 10 bulan berikutnya, bukan pilihan dalam rentang 10–15.
- Earning period, tanggal pembayaran dan masa pajak dicatat terpisah.
  Persetujuan pemisahan field tidak menetapkan aturan tax recognition otomatis.

**TERBUKA:** tahun workbook; pemetaan skema ke Employee/Site dan perubahan skema;
perlakuan tanggal 30 pada Februari serta apakah bulan 31 hari tetap tanggal 30;
pergeseran payday saat libur/weekend; tanggal pembayaran terjadwal versus aktual;
joiner/leaver, rehire, prorata dan rounding; tax recognition; fallback bila
konfigurasi/periode/sumber belum tersedia. Jangan mengasumsikan akhir bulan,
hari kerja sebelumnya/berikutnya atau skema default untuk kasus belum diputuskan.

### POL-02 — CONFIRMED untuk arah sumber gaji; fallback TERBUKA

Owner menerima rekomendasi **rate berdasarkan canonical Site + Position dengan
tanggal berlaku, serta pengecualian per Employee yang disetujui**. `sites.id`
tetap identity lokasi; Position/Assignment/Employee tidak menjadi rate writer baru.
Acceptance ini tidak mengaktifkan rate numerik dari workbook atau current profile.

Precedence, penanganan konflik satu tingkat, approver dan larangan self-approval
sudah difinalisasi melalui instruksi lanjutan pengguna; lihat kontrak di bawah.
**TERBUKA:** perubahan mid-period dan denominator/rounding; fallback saat rate,
Position, Assignment atau approval tidak tersedia, gap/overlap yang memerlukan
perbaikan sumber, serta penggunaan legacy profile. Tidak ada fallback otomatis.

Dampak gate: POL-01/02 **partially confirmed**, bukan selesai seluruhnya. B/C/D/E/F
final exit dan Formula Gate tetap terbuka/blocked sesuai dependency. Readiness
masih DIAGNOSTIC_ONLY; tidak ada perubahan code, migration atau perhitungan payroll
pada pencatatan keputusan ini. Progress full phase tetap 1/15 (6,7%).


## Finalisasi POL-02 — precedence dan approver

**Status: FINALIZED FOR DESIGN, 2026-09-26.** Dasar otorisasi: pengguna menerima
arah Site + Position/Employee exception, lalu meminta “finalisasi precedence dan
approver POL-02”. Aturan berikut ditetapkan dalam mandat tersebut; bukan klaim
bahwa pengguna menyebut nama approver atau bahwa implementasi sudah tersedia.
Bagian ini menggantikan usulan precedence/approver sebelumnya. POL-02 keseluruhan
masih parsial karena fallback dan prorata tetap TERBUKA.

### Precedence yang ditetapkan

1. Resolve exact tenant, Employee, canonical Site (`sites.id`), Position dan tanggal
   earning berdasarkan sumber Assignment/Employment canonical. Jangan memakai
   email, label Site, tanggal pembayaran atau current placement sebagai pengganti
   identity/tanggal historis. Ambiguitas sumber harus diselesaikan upstream.
2. Untuk setiap komponen dan effective-date slice, ambil **satu approved rate
   Site + Position** sebagai baseline yang berlaku. Draft, rejected, cancelled,
   superseded pada tanggal tersebut, atau future-effective tidak menjadi sumber.
3. **Approved Employee exception mengungguli baseline hanya untuk komponen yang
   disebut eksplisit**, selama tenant, Employee, Site + Position, currency/unit
   dan effective interval cocok. Exception mereferensikan baseline version dan
   reason/approval. Komponen lain tetap berasal dari baseline; jangan mengganti
   seluruh paket gaji hanya karena satu allowance mempunyai exception.
4. Tidak adanya exception yang applicable berarti baseline tetap digunakan;
   ini urutan sumber normal, bukan fallback karena data rusak. Exception scope
   tidak otomatis dibawa setelah perpindahan Site/Position. Perubahan baseline
   memerlukan peninjauan/reapproval exception yang terikat versi sebelumnya;
   jangan menggabungkan exception lama dengan baseline baru secara diam-diam.
5. Ada lebih dari satu approved candidate pada tingkat yang sama untuk komponen
   dan tanggal yang sama: **AMBIGUOUS / BLOCKED**, sekalipun nominal identik.
   Supersession harus eksplisit dan bebas overlap setelah tanggal applicability
   diterapkan. Tidak ada tie-break berdasarkan latest updated_at, ID terbesar,
   nominal tertinggi atau urutan import. Pending/draft bukan approved candidate.
6. Baseline tidak ada/invalid, exception mengacu baseline yang tidak cocok, atau
   sumber canonical tidak dapat diresolve: laporkan **MISSING / AMBIGUOUS /
   POLICY_REQUIRED** dan blokir komponen/run terkait sampai diperbaiki. Jangan
   menghitung partial net seolah payroll lengkap. Pengganti bisnis untuk kasus
   ini tetap TERBUKA; exception tidak menjadi jalan untuk melewati baseline hilang.

Effective slicing mempertahankan source version per potongan tanggal. Kontrak ini
menetapkan **sumber rate**, bukan formula prorata, denominator, rounding, jumlah
hari berbayar, tax/BPJS treatment atau rate nominal. Semua itu tetap mengikuti
gate policy terkait. Payroll approved historis tetap memakai original snapshot;
perubahan master/exception tidak menghitung ulang hasil approved secara otomatis.

### Approver yang ditetapkan

- **Pembuat/pengaju:** operator HR/Payroll tenant terkait dengan akses modul,
  `view_payroll` dan `manage_payroll`, dalam scope Site/Employee yang diizinkan.
  Bisa membuat draft/revisi dan submit; akses manage tidak memberi hak approve.
- **Approver final:** penanggung jawab HR/Payroll yang ditunjuk tenant secara
  eksplisit untuk approval compensation (baik rate Site + Position maupun Employee
  exception), memiliki akses modul, `view_payroll` dan `approve_requests`, serta
  scope yang mencakup seluruh objek pengajuan. Ini tanggung jawab bisnis, bukan
  nama role/permission baru. Nama/account ID harus ditetapkan tenant saat setup;
  tidak memilih user hanya karena nama jabatannya “Manager” atau role Admin.
- **Satu tahap approval final wajib** oleh aktor independen. Review Finance/HR
  dapat menjadi supporting evidence; approval tambahan/threshold nominal tidak
  diwajibkan oleh kontrak ini dan tidak diasumsikan ada. Approval master kompensasi
  tidak sekaligus mengapprove payroll run atau mengizinkan pembayaran.
- **Self-approval dilarang:** creator, submitter dan setiap editor material dalam
  revision yang diajukan tidak boleh menjadi approver revision tersebut. Aktor
  juga tidak boleh menyetujui perubahan yang memengaruhi kompensasi dirinya
  sendiri, termasuk rate Site + Position yang berlaku untuk dirinya. Memiliki
  kedua permission tidak menghapus pemisahan ini; Owner/Admin tidak mendapat
  pengecualian otomatis pada workflow compensation baru.
- Approver tidak boleh mengedit nominal/effective date/komponen saat approve.
  Perubahan material memerlukan revision baru dan resubmit. Approval mengikat
  exact revision/hash, scope, baseline/exception references dan effective dates;
  recheck permission, penugasan dan konflik pada transaksi keputusan.
- Approver tidak tersedia, benturan kepentingan, assignment kedaluwarsa/revoked,
  atau scope tidak mencukupi: status **BLOCKED / APPROVER_REQUIRED**. Penggantian
  harus penugasan eksplisit yang memenuhi syarat yang sama, tercatat dalam audit.
  Tidak ada auto-approve, self-takeover atau fallback ke Platform Owner/client PIC.

### Lifecycle, audit dan batas implementasi

Flow desain: draft → submitted/pending approval → approved atau rejected;
perubahan material saat pending menginvalidasi pengajuan lama dan perlu resubmit.
Approved version immutable; effective date menentukan kapan berlaku. Koreksi
menggunakan version/supersession eksplisit dengan alasan, bukan overwrite history.
Audit minimal menyimpan tenant/scope, creator/editor/submitter/approver actor IDs,
revision/hash, before/after reference, reason, source document, effective interval,
decision timestamp dan approval assignment reference. Bukti exception harus dapat
ditelusuri dari resolved component hingga approval dan baseline version.

Runtime yang diperiksa: Payroll route memisahkan `manage_payroll` dan
`approve_requests`; `services/approval_routing/foundation.py` mempunyai tenant-scoped
approver assignments dan penolakan requester self-approval. Itu supporting pattern,
**belum implementasi compensation approval** atau seluruh conflict-of-interest
rules di atas. Implementasi berikutnya harus memakai approval routing existing
melalui adapter domain yang sesuai, bukan approval engine paralel. Tidak mengubah
permission model global atau existing Payroll run approval pada task dokumentasi ini.

Acceptance cases untuk implementasi nanti: baseline saja; exception satu komponen;
exception kedaluwarsa/future; Site/Position movement; baseline revision berubah;
dua candidates approved overlap; gap; foreign tenant/scope; creator/editor/beneficiary
self-approval; approver revoked setelah submit; approval stale revision; re-submit;
retry keputusan tanpa duplicate activation; approved historical snapshot tetap utuh.
Ini test plan, bukan hasil test yang telah dijalankan.

**Follow-up:** kontrak resolver dan approval adapter sudah disusun pada bagian P1
berikut. Prorata/mid-period, fallback, metadata komponen E dan penugasan akun approver
aktual tetap perlu penyelesaian sebelum activation/cutover. Tidak ada migration,
perubahan runtime, user-role grant, real data mutation atau deployment pada finalisasi
ini. Progress implementasi fase tetap 1/15 (6,7%).

## Kontrak resolver dan adapter approval POL-02 — P1

**Status: DESIGN CONTRACT v1, 2026-09-26; belum runtime/migration.** Disusun atas
instruksi pengguna “P1: susun kontrak resolver dan adapter approval”. Kontrak ini
mengoperasionalkan precedence/approver yang sudah ditetapkan, tanpa menutup
fallback, prorata, metadata E atau penugasan akun nyata. Identifiers/interface di
bagian ini adalah target implementasi, bukan endpoint/class/table yang sudah ada.

### Ownership dan persistence boundary

Payroll Compensation adalah owner rate/exception/revision dan satu-satunya writer
status kompensasi. Employee/Employment memiliki identitas dan episode kerja;
Assignment memiliki dated Site/Position; registry komponen memiliki metadata E.
Resolver adalah pembaca sumber-sumber tersebut, bukan pemilih jabatan baru.
Approval Routing memiliki policy, approver assignment, task/step, keputusan routing
serta audit routing. Adapter menghubungkan keduanya; tidak menyimpan saldo, rate,
atau status approval kompensasi alternatif dalam modul Employee/Assignment.

Logical entities yang diperlukan: compensation revision bertipe SITE_POSITION_RATE
atau EMPLOYEE_EXCEPTION; component lines; material revision contributors; approval
reference; explicit supersession references. Tenant, scope, interval, component
metadata version, baseline version, nominal/unit/currency, reason/source references
harus queryable/terikat revision. Physical table names, constraints dan migration
belum dibuat; tidak memakai payroll_employee_profiles current sebagai history
palsu atau tabel payroll hasil kalkulasi sebagai rate master.

### Resolver interface dan input

Target interface `resolve_compensation(conn, *, actor_scope, employee_id,
earning_start, earning_end, component_codes, policy_version,
expected_source_revision=None) -> CompensationResolutionV1`.

- `actor_scope` dibuat server dari authenticated actor, module/permission dan
  tenant/Client/Site scope; jangan menerima tenant/role/approved flag dari payload
  sebagai authority. Semua Employee dan source records harus exact tenant.
- `employee_id` canonical, interval earning eksplisit ISO business dates inklusif,
  component_codes unik dari registry E, policy_version yang diterima. Jangan memakai
  payday/tax period untuk memilih salary version. Batas rentang perlu konsisten
  dengan readiness v1 (maksimum 366 hari inklusif).
- Resolver membuka pembacaan melalui connection/transaction milik caller, tanpa
  commit, ensure schema, approval side effect atau perubahan master. Boundary hari
  menggunakan canonical business date; tidak menggeser berdasarkan timezone mesin.
- `expected_source_revision` opsional untuk stale detection; nilainya bukan token
  approval. Client tidak boleh menyuplai resolved amount, source snapshots atau
  Assignment slices sebagai fakta pengganti database.

### Resolver algorithm dan output

1. Validasi scope terlebih dahulu. Ambil employment episodes dan dated Assignment
   canonical dalam interval; validasi Site/Position tenant dan source versions.
   Foreign atau slice di luar scope menolak seluruh response, tanpa partial leak.
2. Split interval pada perubahan episode, Site/Position, applicable rate/exception,
   supersession dan component-policy version. Simpan date_from/date_to inklusif
   pada hasil; setiap applicable hari tercakup tepat satu slice, tanpa overlap.
   Slicing tidak menghasilkan prorata atau asumsi eligibility joiner/leaver.
3. Ambil approved baseline tunggal per Site/Position/component/slice. Terapkan
   approved Employee exception yang compatible dan terikat baseline version sesuai
   precedence POL-02. Tidak ada exception applicable berarti baseline normal.
   Data approved yang ambigu/invalid tidak disamarkan sebagai “tidak ada exception”.
4. Validasi interval, approval reference, source status dan metadata required.
   Decimal exact (serialized string), currency dan unit harus konsisten; tidak
   melakukan implicit float rounding/currency conversion. Nilai nol yang eksplisit
   bukan missing; izin nilai nol/negatif mengikuti metadata accepted, tidak diasumsikan.
5. Hasil semua komponen/slices wajib tersedia untuk menyebut resolution complete.
   Konflik/missing boleh ditampilkan sebagai diagnostik tersanitasi, tetapi tidak
   menghasilkan net/subtotal payable atau result payroll parsial yang tampak sah.

Output `CompensationResolutionV1` memuat contract_version, tenant_id, employee_id,
earning_start/end, policy_version, `resolution_status`, issues, slices,
source_revision dan evaluated_at. `resolution_status`:

- RESOLVED: sumber rate seluruh komponen/slice terbukti tunggal dan applicable.
- MISSING: source wajib tidak tersedia.
- AMBIGUOUS: konflik source yang tidak boleh dipilih otomatis.
- POLICY_REQUIRED: diperlukan keputusan eligibility/treatment/fallback.
- STALE: expected revision berbeda dari fakta terbaru.

Setiap slice memuat employment/Assignment references, canonical Site/Position,
component_code, baseline reference, optional exception reference, resolved source
kind/version, rate_value decimal string, currency/unit, component/policy version,
approval reference dan selection_reason. `issues` memuat reason_code, component,
interval, owner dan scoped resolution link; hindari nominal/identitas sensitif pada
log umum. Output detail rate hanya untuk pembaca kompensasi yang berwenang, bukan
payload readiness yang sebelumnya tidak mengirim nominal.

Fingerprint dihitung dari manifest source IDs, revisions/checksums, scope, interval,
policy/component versions dan selection result yang diurutkan deterministik;
exclude evaluated_at. Missing/ambiguous candidate set ikut manifest agar sumber
baru/koreksi mengubah fingerprint. Hash tidak dipakai menggantikan approval record.
Reason codes minimum: COMPENSATION_BASELINE_MISSING, COMPENSATION_SOURCE_AMBIGUOUS,
COMPENSATION_EXCEPTION_BASELINE_MISMATCH, COMPENSATION_METADATA_REQUIRED,
COMPENSATION_ELIGIBILITY_POLICY_REQUIRED, COMPENSATION_SOURCE_STALE.
Foreign-resource request memakai scope-denied response tanpa daftar candidates.

`RESOLVED` hanya berarti rate authority resolved. Output tetap
`calculation_authorized=false` untuk kontrak ini: Timesheet/OT, prorata, tax/BPJS,
deductions, component freeze dan run gates dinilai terpisah sebelum money engine.
Periode di luar episode atau sebagian employment tetap POLICY_REQUIRED sampai
aturan eligibility disahkan; jangan otomatis membayar satu periode penuh.

### Target adapter dan registry integration

Target adapter `CompensationApprovalAdapter(conn, tenant_id, feature_enabled=...)`
mengikuti pola load/material/start/decide pada
`services/approval_routing/employee_movement.py`. Gunakan dua proposed approval types:
`payroll_compensation_rate` dan `payroll_compensation_exception`, owner Payroll,
module payroll, actionable status PENDING_APPROVAL, restricted redaction dan route
`admin_direct` (satu tahap). Domain table/reference menunjuk compensation revision
setelah schema disetujui. Tidak memakai `payroll_final`: registry existing tersebut
mereferensikan hasil payroll, bukan kompensasi master.

Permission contract: maker memerlukan view_payroll + manage_payroll; final approver
memerlukan view_payroll + approve_requests serta explicit valid assignment.
`ApprovalRoutingService.decide` existing juga memerlukan approval.routine.decide.
Target type memakai decision_permission=approve_requests dan tetap menghormati gate
approval.routine.decide; ini prerequisite teknis routing, bukan otomatis memberi
akses atau mengubah role grants. Mapping actor permissions harus berasal server.
Assignment dipasang oleh administrator routing yang memang berwenang. Tidak ada
bypass generic routine gate atau penambahan permission kompensasi secara diam-diam.

Penugasan harus mencakup Site/Position/Employee request dalam tenant. Type restricted
ini tidak dibuka ke supervisor/client PIC hanya karena dapat mengapprove modul lain.
Daftar editor material dan beneficiary conflict belum dijamin generic routing;
adapter/domain guard harus menambah pemeriksaan scoped ini untuk compensation.
Penilaian beneficiary menggunakan identity Employee-account persisted dan seluruh
slice efektif, bukan email atau current Site saja. Jika konflik tidak dapat dinilai
karena sumber belum jelas, blokir approval sampai sumbernya diselesaikan.

### Commands, revisions dan transaksi

Target domain commands memakai `expected_domain_revision` dan `request_key`; adapter
meneruskan `expected_routing_revision` ketika berinteraksi dengan routing.

- **load(reference):** exact tenant/domain type/revision, tidak email lookup.
- **material(revision):** canonical immutable payload berisi type/scope, component
  values/units, effective dates, policy/component versions, baseline/supersession,
  source-document/reason references dan contributor IDs. Gunakan material_checksum
  existing dengan ordering/decimal normalization; exclude volatile UI fields.
- **submit/start(reference):** validasi maker, source/effective references, required
  metadata dan exact domain revision. Caller membuka transaksi write lokal; simpan
  PENDING_APPROVAL dan panggil create_instance dengan domain_reference opaque,
  domain_revision, material_payload, requester_user_id, Site/Client scope dari DB.
  Routing on_date mengikuti tanggal efektif awal, lalu validitas penugasan tetap
  diperiksa ulang pada waktu keputusan; assignment harus berlaku pada keduanya.
- **routing unavailable:** create_instance existing bisa mengembalikan routed=false /
  legacy_current saat feature nonaktif atau policy unavailable. Untuk compensation,
  hasil ini **tidak** melanjutkan approval legacy. Batalkan transisi submit/task
  parsial dan kembalikan APPROVER_REQUIRED/ROUTING_REQUIRED dengan aksi perbaikan.
  Request tetap draft; UI dapat menampilkan blocked readiness. Jangan fake success.
- **decide(task_key):** load current revision dan task, validasi actor, assignment,
  scope, contributors/beneficiary, current policy, material checksum serta kedua
  expected revisions. APPROVE/REJECT diteruskan ke routing.decide dengan
  domain_command yang wajib memakai connection yang sama. REJECT wajib reason.
- **terminal domain_command(conn, decision):** re-read authority dalam transaksi,
  CAS PENDING_APPROVAL pada expected revision; APPROVE memvalidasi overlap/baseline
  dan menulis approved version/approval reference; REJECT menulis rejected dengan
  reason. Return domain_status, incremented domain_revision dan material_checksum
  yang sesuai state terbaru untuk routing. Approval tanggal depan tidak menjadikan
  rate applicable sebelum effective_from.
- **edit/resubmit/cancel:** material edit membuat revision baru. Pending instance
  lama diinvalidasi melalui routing.invalidate dengan expected routing revision dan
  reason dalam transaksi yang sama; resubmit membuat task terikat revision baru.
  Compensation cancellation bukan APPROVE/REJECT palsu. Adapter memeriksa permission
  sebelum invalidate; generic helper tidak dianggap endpoint authorization lengkap.

Transaction owner adalah application/domain command boundary. SQLite implementation
nanti memakai satu write transaction (BEGIN IMMEDIATE sebelum load/preflight writes),
routing internal savepoint tetap digunakan. Domain command tidak commit sendiri.
Commit sekali setelah domain status, routing state, audit dan idempotency record
konsisten. Exception/failure rollback seluruh perubahan; tidak ada domain approved
sementara task pending atau sebaliknya. Revalidation tidak boleh hanya terjadi
sebelum transaksi lalu dilewati ketika source berubah.

Retry request_key yang sama dengan actor/resource/payload/revisions yang sama
mengembalikan original result tanpa version/task/activation tambahan; key yang sama
untuk payload berbeda menghasilkan 409. Exact replay harus dikenali sebelum menolak
terminal status lama, setelah autentikasi/scope/permission saat ini diverifikasi.
Generic routing menyediakan decision replay; submit/edit/cancel memerlukan domain
idempotency persistence yang dirancang bersama schema, bukan cache proses.
Konflik revision/material/overlap menghasilkan 409; invalid input 422; missing scope
404 tanpa bocor resource; permission 403; source/routing infrastructure unavailable
503. Reason code business tetap stabil untuk response 409 ketika konfigurasi wajib
belum siap. Tidak retry otomatis dengan expected revision terbaru.

### Read model, snapshot dan enforcement boundary

UI command → authenticated scope/module/permission → domain command → adapter →
existing routing → atomic domain transition → response revision/status → reload GET
persisted state. Target transport mengikuti endpoint conventions repository saat
implementasi; belum ada endpoint baru yang diregistrasikan dalam task ini.

GET read model menampilkan persisted domain status, routing status/task reference,
source revision, allowed_actions dan blocking reasons sesuai actor; tidak fake
success dari state browser. Detail compensation restricted; generic inbox hanya
metadata minimum dan authorized deep link, bukan salary amount dalam event umum.
Audit menyimpan references/checksums; dokumen/nominal sensitif tetap di domain owner.

Readiness F mengonsumsi sanitized resolver projection setelah adapter/resolver
tersedia: status/reasons/owner/revision, tanpa rate nominal. Calculation J/K wajib
resolve ulang dan membandingkan manifest dalam transaksi pembuatan snapshot; approval
run wajib memvalidasi authority sesuai kontrak run. Snapshot berisi exact resolved
source versions/values dan policy versions, bukan join current master pada payslip.
Perubahan master setelah draft menandai stale dan memerlukan explicit regenerate;
approved payroll tetap immutable, correction membuat revision/run sesuai gate K.
Tidak mencampur approval rate dengan approval Timesheet/OT/payroll run/payment.

### Gate implementasi dan acceptance plan

Checkpoint desain ini mendahului implementasi; status terbaru ada pada bagian
Penyelesaian teknis Batch 2. Urutan yang digunakan: schema/version/idempotency contract + migration review; domain
resolver/adapter dengan disposable fixtures; integration ke registry/actor mapping;
readiness/UI; kemudian GMI calculation setelah seluruh policy gate berlaku.
Synthetic fixtures dapat dibuat untuk kontrak yang sudah disahkan. Fallback,
prorata, metadata E dan akun approver nyata tetap TERBUKA; jangan aktifkan real run.

Acceptance plan (belum dijalankan sebagai tests):

- Baseline/exception per komponen, boundary effective dates dan deterministic hash;
  unrelated timestamp tidak mengubah fingerprint, relevant source change mengubahnya.
- Gap/overlap, stale exception baseline, future/expired/superseded candidate, mid-period
  Site/Position/episode changes dan unresolved eligibility; tanpa silent default.
- Tenant/Client/Site denial tanpa data leak; invalid component/decimal/unit/metadata.
- Assignment revoked, routing nonaktif/missing, permission routine/domain missing,
  requester/editor/beneficiary self-approval; tidak ada legacy/self takeover fallback.
- Two simultaneous approval/edit, stale material/revision, double submit/decision,
  same-key different-payload conflict dan crash rollback setelah domain write.
- Reject/resubmit/cancel, future approved applicability, reload persisted state,
  salary redaction, readiness projection, stale payroll draft dan historical snapshot.
- Migration rehearsal pada DB disposable: version constraints, interval overlap
  checks, tenant FKs, backfill provenance serta recovery tanpa data loss. No auto
  conversion current salary/workbook menjadi approved historical version.

Pemeriksaan task ini hanya source inspection, consistency dan documentation
validation. Tidak mengklaim contract plan sebagai automated runtime certification,
phase completion, perubahan database atau deployment.

## Desain schema, versioning dan idempotency POL-02 — P1

**Status: IMPLEMENTATION DESIGN v1, 2026-09-26.** Scope adalah rancangan persistence
untuk kontrak resolver/adapter di atas. Nama tabel/kolom berikut ditetapkan sebagai
target implementasi; belum ada migration atau tabel yang dibuat. Model ini tidak
menutup fallback/prorata, mengesahkan metadata E, atau memasukkan data nyata.

### Schema ownership dan grain

Semua tabel baru berikut dimiliki Payroll Compensation; memakai integer primary key,
tenant_id NOT NULL, foreign keys RESTRICT dan opaque public reference. Internal IDs
tidak menjadi authorization. Semua timestamps audit UTC; effective dates adalah
business-date ISO YYYY-MM-DD. JSON hanya untuk manifest/evidence terstruktur, bukan
pengganti scope, relationship, amount atau kolom yang harus divalidasi/query.

1. **payroll_compensation_records** — identitas stabil satu paket kompensasi.
   Kolom: id, record_key, tenant_id, record_type (SITE_POSITION_RATE atau
   EMPLOYEE_EXCEPTION), site_id, position_id, employee_id nullable, created_by_user_id,
   created_at. record_key UNIQUE global; UNIQUE(tenant_id,id) untuk child composite FK.
   CHECK mewajibkan employee_id NULL pada rate dan NOT NULL pada exception. Site dan
   Position wajib pada kedua tipe. Scope/type immutable setelah create. Tidak ada
   unique natural key yang melarang sejarah beberapa paket pada scope yang sama;
   collision berlaku pada approved applicability per komponen, bukan nama paket.
2. **payroll_compensation_revisions** — satu immutable material version dalam record.
   Kolom: id, revision_key UNIQUE, tenant_id, record_id, version_no >= 1,
   state_revision >= 1, status (DRAFT/PENDING_APPROVAL/APPROVED/REJECTED/CANCELLED),
   effective_from, effective_to nullable, policy_version, material_hash, sealed_at,
   material_schema_version, reason, source_manifest_json, previous_revision_id nullable,
   created_by_user_id/at, submitted_by_user_id/at, decided_by_user_id/at,
   decision_reason, approval_instance_id nullable. UNIQUE(record_id,version_no),
   UNIQUE(tenant_id,id); composite FK ke record. CHECK effective_to >= effective_from.
   Version approval/reference tidak disimpan di payroll result sebagai owner kedua.
3. **payroll_compensation_lines** — satu komponen per material revision.
   Kolom: id, tenant_id, revision_id, component_code, component_version,
   component_snapshot_json, value_decimal, currency, unit, baseline_line_id nullable.
   UNIQUE(revision_id,component_code), UNIQUE(tenant_id,id), composite FK ke revision
   dan baseline line. Rate line: baseline_line_id NULL; exception line: NOT NULL.
   Snapshot metadata + hash/revision mengikat definisi komponen yang disahkan;
   registry E saat ini masih proposed, sehingga approval nyata belum boleh lolos.
   Baseline harus approved, bertipe rate, sama tenant/Site/Position/component,
   currency/unit, serta mencakup interval exception. Tidak ada exception-of-exception.
4. **payroll_compensation_revision_actors** — audit contributor per material version.
   Kolom: id, tenant_id, revision_id, user_id, contribution (CREATE/EDIT),
   contributed_at. UNIQUE(revision_id,user_id,contribution). Append-only. Material
   revision baru mewarisi contributor yang isinya tetap dipakai pada lineage draft;
   creator/editor tidak dapat dihapus untuk melewati self-approval. Submitter dicatat
   pada submitted_by_user_id revision dan submit event, bukan menambah material
   contributor setelah sealing. Anti-self-approval memakai kedua sumber tersebut.
   Beneficiary conflict dihitung dari canonical Employee-account/dated scope,
   bukan disimpulkan dari tabel contributors saja.
5. **payroll_compensation_supersessions** — rencana penggantian per component line.
   Kolom: id, tenant_id, new_line_id, old_line_id, cutover_date, reason.
   UNIQUE(new_line_id,old_line_id), CHECK new_line_id != old_line_id; composite FKs
   ke lines. Edge adalah bagian material_hash versi pengganti, disusun sebelum submit
   dan immutable. Edge berpengaruh hanya ketika revision baru APPROVED. Validasi
   memastikan type/scope/component/units sama, predecessor sudah APPROVED dan
   cutover sesuai effective_from versi pengganti. Directed chain harus acyclic.
6. **payroll_compensation_events** — append-only domain audit, bukan routing steps.
   Kolom: id, event_key UNIQUE, tenant_id, record_id, revision_id, event_type,
   actor_user_id, state_revision_before/after, command_id nullable, routing_instance_id
   nullable, reason_code, evidence_json, created_at. Evidence berisi references/
   checksums, bukan rekening/NPWP atau dump nominal. UNIQUE(revision_id,
   state_revision_after,event_type) untuk transition event yang applicable;
   notification eksternal tidak dilakukan di dalam transaksi domain.
7. **payroll_compensation_commands** — durable idempotency receipt domain.
   Kolom: id, tenant_id, actor_user_id, request_key_hash, operation, resource_key,
   payload_hash, command_schema_version, outcome_code, response_status,
   result_reference_json, created_at. UNIQUE(tenant_id,request_key_hash),
   UNIQUE(tenant_id,id). Receipt immutable setelah commit. Actor/op/resource merupakan
   bagian identity payload; key yang dipakai ulang untuk aktor/operasi lain ditolak,
   bukan dianggap request baru. Scope response tetap diverifikasi saat replay.

Kolom reference antar tabel domain baru memakai composite FK (tenant_id,id) yang
parent-nya mempunyai UNIQUE(tenant_id,id). Untuk existing employees/sites/positions/
users/approval_instances, **jangan mengasumsikan composite unique tersedia**. Gunakan
existing id FK + tenant/scope validation dalam service serta scoped INSERT/UPDATE
trigger pada child bila parent tidak memiliki composite unique. Jangan menambah
unique constraint ke tabel operasional hanya agar migration baru mudah ditulis.
Actor harus user tenant yang valid; administrative capability global bukan substitusi
penugasan approver compensation. Parent tenant/scope mutation perlu consumer audit
sebelum integration; resolver/decision tetap revalidate agar tidak percaya FK ID saja.

### Representation, validation dan indexes

- value_decimal disimpan canonical decimal string (bukan SQLite REAL): finite,
  tanpa exponent, separator ribuan, NaN/Infinity atau negative zero; parsing memakai
  Decimal. Normalisasi equivalent input seperti 1000.00 menjadi 1000 untuk hashing.
  Precision/scale sesuai component metadata accepted; input berlebih ditolak, tidak
  dibulatkan diam-diam. Approval memvalidasi sign/zero/currency/unit; schema tidak
  mengasumsikan seluruh komponen positif atau selalu IDR.
- Timestamp/hash tidak mengubah rate applicability. Date validation di service
  memakai round-trip kalender; CHECK format dan interval di DB menjadi defense
  tambahan, bukan validasi kalender satu-satunya. NULL effective_to berarti open end.
- Material fields/lines/contributors/supersession edges disegel sebelum revision
  terlihat committed. Builder hanya boleh menulis di transaksi creation revision;
  material_hash/sealed_at nullable hanya selama assembly dalam transaksi yang sama;
  service wajib menutup assembly dengan hash/sealed_at sebelum commit. Tidak ada
  klaim SQLite menyediakan commit trigger: consumer menolak unsealed revision,
  consistency check melaporkannya sebagai integrity defect, dan integration test
  membuktikan command tidak mengcommit unsealed row. Trigger menolak material update
  dan child insert/update/delete pada sealed revision. Perubahan state metadata
  hanya melalui CAS transition dengan state_revision naik tepat satu.
- Partial index: maksimal satu revision DRAFT atau PENDING_APPROVAL per record.
  Index lookup records pada (tenant_id,record_type,site_id,position_id,employee_id);
  revisions pada (tenant_id,record_id,status,effective_from,effective_to); lines pada
  (tenant_id,component_code,revision_id), baseline_line_id; supersessions old_line_id;
  events pada (tenant_id,revision_id,created_at). Index bukan pengganti overlap check.
- Approved status memerlukan valid approval_instance_id, decision actor/time dan
  material hash yang cocok dengan terminal routing. Same-transaction validation
  memeriksa type/domain_reference/tenant/revision, bukan sekadar task ada.
  Jangan memakai trigger yang menuntut routing sudah COMPLETED sebelum callback
  selesai: generic routing memperbarui terminal state setelah domain callback.
  Integrity keduanya dibuktikan sebelum outer commit dan melalui consistency check.

### Versioning, applicability dan supersession

`version_no` adalah nomor material version immutable per record; `state_revision`
adalah optimistic concurrency counter pada version itu. Keduanya tidak boleh
tertukar. `approval_instances.revision` tetap routing revision independen.

Draft awal version_no=1/state_revision=1. Submit menaikkan state_revision, material
version tetap. APPROVE/REJECT menaikkan state_revision lagi. Material edit membuat
version_no berikutnya, previous_revision_id menunjuk versi asal dan hash baru;
versi draft/pending lama menjadi CANCELLED dengan event REVISION_REPLACED. Pending
routing lama diinvalidasi di transaksi yang sama. Approved versi asal tidak dibatalkan
atau ditulis ulang hanya karena successor disusun. `previous_revision_id` adalah
lineage authoring; **supersession edges**, bukan nomor versi, menentukan penggantian
approved rate pada tanggal earning.

Resolver menghitung applicability awal dari interval revision. Untuk setiap approved
supersession edge, applicability predecessor line dipotong mulai cutover_date sampai
akhir interval asli predecessor. Successor harus mencakup sisa interval itu pada
approval v1; open-ended predecessor memerlukan open-ended successor. Jika tidak,
blokir dengan COMPENSATION_SUPERSESSION_GAP_REQUIRED sampai lifecycle/gap policy
tersedia. Tidak menghidupkan rate lama otomatis ketika successor kedaluwarsa.
Penggantian sebagian interval sementara harus dimodelkan lewat revision/continuation
explicit dengan desain lanjutan; tidak menjadi fallback tersembunyi.

Sebelum APPROVE, dalam write transaction: validasi seluruh effective applicability
set setelah candidate + edges diterapkan. Untuk type/scope/component yang sama,
dua approved candidates pada hari yang sama dilarang; berlaku antar record maupun
antar version. Layer exception dan baseline boleh overlap sesuai precedence, tetapi
exception wajib terikat baseline version yang masih applicable. Baseline baru yang
membuat exception lama mismatch menghasilkan blocker resolver; jangan rebase exception
automatis. Approval master tidak mengubah snapshot payroll approved historis.

SQLite tidak mempunyai exclusion constraint interval; gunakan query overlap scoped
+ BEGIN IMMEDIATE untuk serialize competing approvals. Guard approval-state trigger
menolak overlap yang tidak diselesaikan explicit edges. Migration test harus
membuktikan raw SQL tidak dapat melewati constraint utama. Tidak memakai uniqueness
Employee+bulan sebagai pengganti interval/component/source grain.

### Idempotency dan concurrency protocol

Domain operations v1: CREATE_DRAFT, REVISE_DRAFT, SUBMIT, CANCEL, APPROVE, REJECT.
Request key opaque dibatasi format/length oleh service; simpan SHA-256, jangan key
mentah. Payload canonical memasukkan operation, tenant/actor identity, resource,
expected state/routing revisions, material/reason/document references; exclude
transport timestamp. Decimal/string/date ordering dinormalisasi sebelum checksum.

1. Authenticate dan authorize actor scope saat ini; BEGIN IMMEDIATE pada connection
   yang sama untuk command, domain dan routing. Lookup receipt berdasarkan
   tenant_id + request_key_hash sebelum menilai stale/terminal state.
2. Receipt ditemukan: actor/op/resource/payload hash harus sama; jika berbeda 409
   IDEMPOTENCY_KEY_REUSED. Jika sama, return persisted response/reference tanpa
   mengulangi state transition. Current permission denial tetap menolak replay;
   receipt tidak memberi grant akses. Result reference tidak diisi raw salary JSON.
3. Receipt belum ada: load expected revisions, validate invariants, mutate domain
   dan routing atomik, append domain events; insert completed receipt beserta
   response reference dan commit sekali. Tidak meninggalkan IN_PROGRESS row lintas
   commit yang dapat macet ketika proses crash.
4. Routing decision_request_key diturunkan deterministik dari namespace compensation,
   tenant dan request_key_hash (format/length mengikuti routing). Jangan meneruskan
   raw key yang dapat bertabrakan dengan payroll_final atau domain lain; generic
   approval_steps uniqueness berlaku pada seluruh tenant. Domain receipt menyimpan
   domain command result; routing tetap owner decision receipt/step, bukan writer
   kedua compensation. Keduanya commit/rollback bersama.
5. Crash sebelum commit berarti tidak ada receipt/transition yang bertahan dan retry
   boleh menjalankan ulang. Crash sesudah commit sebelum HTTP response berarti
   retry membaca receipt. Database busy/locked diberi retryable response; jangan
   mengganti key atau refresh expected revision otomatis. Validation/stale/permission
   failure rollback, tidak mengonsumsi key; client boleh memperbaiki lalu submit
   request baru. Tidak ada penyimpanan partial failed command yang mengubah domain.

Receipt dipertahankan selama revision/audit terkait dibutuhkan; tidak ada TTL/cleanup
otomatis. Kebijakan retensi belum disahkan dan tidak mengizinkan delete. DELETE domain
approved/referenced/receipt/event diblokir; pembatalan adalah status/event, bukan
hard delete. Result replay adalah original command outcome, sementara GET terpisah
menampilkan status terbaru jika ada perubahan setelah command tersebut.

### Migration/recovery plan dan readiness implementasi

Pola yang diperiksa: `migrations/20260817_approval_routing_phase2.sql` memakai additive
schema, CHECK/FK, partial unique indexes dan default-off routing;
`migrations/20260825_employee_account_provisioning_phase_k.sql` memakai hashed
idempotency key dan UNIQUE scoped. Desain ini mengikuti pola tersebut; tidak menyalin
destructive helper/recreation untuk database operasional.

Rencana migration additive berikutnya: buat 7 tabel + indexes/guards, registrasikan
schema version melalui jalur repository yang diverifikasi saat implementasi, dan
sediakan bootstrap parity yang identik untuk disposable tests. Jangan memakai
CREATE TABLE IF NOT EXISTS sebagai satu-satunya proof schema cocok: periksa columns,
FKs, indexes dan triggers ketika re-run. Tidak ada auto-backfill dari workbook,
legacy profile atau payroll result menjadi approved compensation. Tabel awal kosong,
activation default-off; existing Payroll tetap memakai flow existing sampai cutover
terpisah. Registry types/adapter baru baru diaktifkan setelah readiness configuration.

Rehearsal wajib: disposable empty database dan synthetic pre-existing schema/data;
apply + reapply; metadata/index/FK checks, foreign_key_check/integrity_check; immutable
material/approved values; scoped FK/trigger denial; malformed amount/date; collisions
antar-record dan concurrent approval; atomic routing/domain rollback; receipt retry
sebelum/sesudah crash; supersession history dan mismatched exception; existing DS5
Payroll regression. Angka PASS hanya dicatat setelah tests benar-benar dijalankan.

Recovery: sebelum deployment berizin, backup/integrity preflight target terverifikasi.
Rollback aplikasi menonaktifkan consumer baru dan mempertahankan additive tables serta
data/audit. Tidak ada DROP/downgrade destructive otomatis atau restore backup yang
menghapus transaksi baru. Perbaikan schema lewat forward migration setelah review;
restore hanya lewat keputusan recovery eksplisit dengan rekonsiliasi data.

**Checkpoint desain historical:** migration additive, domain services dan disposable
database tests kini tersedia pada Penyelesaian teknis Batch 2 di bawah. UI/cutover
tetap mengikuti batch/gate berikutnya. Component metadata/pro-rata/fallback/akun
approver tetap TERBUKA; test synthetic boleh membuktikan struktur dan fail-closed
behavior, tidak membuktikan kebijakan GMI nyata sudah lengkap. Progress tetap 1/15.


## Penyelesaian teknis Batch 2 — implementation checkpoint 2026-09-26

**IMPLEMENTED LOCALLY, default-off; bukan production/policy acceptance.** Bagian
ini mengupdate status “belum implementasi” pada kontrak/desain sebelumnya; desain
tersebut tetap requirement reference. Paket backend Batch 2 mencakup:

- `migrations/20260926_payroll_compensation_batch2.sql`: 7 tabel additive, tenant
  relations, immutable/sealed material, state guards, supersession dan overlap guard.
  `services/payroll_compensation.py::install_schema` explicit transaction/reapply
  verifier (columns/FKs/indexes/triggers); tidak dipanggil otomatis oleh GET/_init_db.
- CompensationService: create/revise/cancel/submit/approve/reject, material/state
  revisions terpisah, command receipts, audit events dan rollback atomik routing/domain.
  Tidak ada import atau backfill salary current menjadi approved version.
- Rate/exception adapters di `services/approval_routing/compensation.py`, dua registry
  types restricted/admin_direct; memakai approval routing existing, permission
  approve_requests + approval.routine.decide tanpa global role grant baru.
  Requester/contributor/beneficiary, assignment revoked dan stale revision ditolak.
- Dated read-only resolver: exact Employee tenant/dated Assignment/episode, approved
  baseline dan exception per komponen, explicit supersession, source fingerprint,
  metadata/missing/stale/conflict issues. Tidak menghasilkan net atau prorata.
- API `/api/payroll/compensation` GET/POST; `/<revision_id>` GET;
  `/<revision_id>/revise|cancel|submit|approve|reject` POST dengan Idempotency-Key,
  expected_domain_revision dan expected_routing_revision untuk decision. Admin
  tenant-scoped/module/tier guarded, restricted detail, no-store response.
  `PAYROLL_COMPENSATION_ENABLED=1` diperlukan; default 0. Schema belum terpasang
  menghasilkan 503, tanpa migration dari request. Resource read tidak menulis DB.
  Submit/decision juga menghormati APPROVAL_ROUTING_ENABLED existing; compensation
  flag tidak mengaktifkan routing secara implisit.
- `/api/payroll/readiness` mengonsumsi source revision kompensasi ketika schema
  terpasang dan melaporkan COMPENSATION_SCHEMA_REQUIRED bila belum. Projection
  tidak mengekspos rate. Position check diperbaiki mengikuti `positions.is_active`.

Batas implementasi yang eksplisit: katalog default seluruhnya PROPOSED sehingga
real submit/approval belum dapat lewat metadata gate. Dependency injection catalogue
untuk synthetic tests adalah server dependency, tidak dapat dikirim melalui API.
Validasi v1 menerima positive IDR MONTHLY rate yang metadata-nya accepted; nilai
nol/negatif/currency/unit lain tetap TREATMENT_POLICY_REQUIRED. Ini scope teknis
tertutup, bukan keputusan bisnis baru tentang zero salary atau statutory treatment.
Prorata/eligibility/fallback tetap blocked; component resolution tidak pernah menjadi
calculation authorization. Readiness memakai BASE sebagai checkpoint source, belum
full-run component selection K. Slice resolver berupa daily slices; belum aggregation
matrix atau prorata. Full schema-policy validation dan data nyata tetap gate cutover.

Matrix/forms/browser UI baru mengikuti Phase G/Batch 3. API/domain verification tidak
dinyatakan sebagai UI UAT. Existing Payroll generation/approval/approved snapshots
mempertahankan authority ADR-005; tidak ada auto cutover atau live migration.

Verification, failure/fix dan rerun terdapat pada
[completion evidence Batch 2](../../07-EVIDENCE/payroll-gmi-batch2-completion-2026-09-26.md).
Full-phase progress tidak dinaikkan dari 1/15 hanya karena engineering checkpoint
tersedia: metadata policy/business acceptance yang belum lengkap tetap dicatat.
Next delivery memakai label **Batch 3**, bukan P1 desain tambahan.

## Owner direction decisions — POL-01..POL-11, 2026-09-27

Pengguna menyetujui arah berikut berdasarkan evidence workbook `PAYROLL 16 - 15
(1).xlsx` dan standar HRIS enterprise ketika workbook tidak cukup menentukan makna.
Ini adalah **direction decision** untuk menutup ambiguity desain; bukan formula
freeze, statutory validation, production activation, atau persetujuan migration.

- **POL-01 — Period/pay cycle:** default skema payroll per canonical Site. Prorata
  memakai hari kalender eligible dalam earning interval. Bila payday jatuh pada
  weekend/libur, pembayaran dijadwalkan pada hari kerja sebelumnya. Tax recognition
  mengikuti tanggal pembayaran/settlement, dengan validasi Tax terhadap aturan yang
  berlaku. Scheduled date dan actual settlement date disimpan terpisah.
- **POL-02 — Compensation authority:** baseline approved Site + Position dan
  approved Employee exception tetap mengikuti precedence yang sudah difinalkan.
  Rate change/mid-period memakai effective-date slices. Missing/conflict rate dapat
  memakai manual override terpisah yang wajib memiliki reason, source, effective
  date, audit dan independent approval; profile payroll lama tidak menjadi fallback
  otomatis. Nilai disimpan decimal dan dibulatkan pada boundary komponen/statutory.
- **POL-03 — FIX OT:** fixed allowance terpisah dari actual approved Overtime.
- **POL-04 — Unit/divisor:** unit AE dipertahankan; divisor/multiplier harus berasal
  dari policy eksplisit dan tidak dikonversi otomatis.
- **POL-05 — Absence:** SK/I/C/A mengikuti Leave/Timesheet policy; status tidak
  dikenal memblokir deduction.
- **POL-06 — THR:** THR dipisahkan sebagai run/payment dengan settlement reference;
  offset tidak menghapus earning atau membayar dua kali.
- **POL-07 — Adjustment:** `Less Salary`/`Lain Lain` menjadi typed one-time
  adjustment dengan sign, tax treatment, source dan approval eksplisit.
- **POL-08 — Deduction:** Loan/Kasbon/Wagely/REG membutuhkan ledger, consent,
  installment schedule, settlement dan reversal evidence.
- **POL-09 — BPJS:** program dan employer/employee share dipisahkan dengan base,
  rate, cap, risk class dan effective policy yang dapat ditelusuri.
- **POL-10 — Tax authority:** Employee Finance menjadi authority identity/PTKP;
  Payroll menyimpan snapshot versi. Conflict tidak dipilih diam-diam.
- **POL-11 — Source integrity:** duplicate Employee-period/source masuk quarantine
  dan memerlukan run identity eksplisit; tidak ada latest-wins atau dedup otomatis.

Remaining gates sebelum policy acceptance/formula freeze: tahun dan perubahan skema,
aturan joiner/leaver/rehire, denominator detail per treatment, tax-year/TER/YTD/final
validation, BPJS rates/caps yang berlaku, owner/account approver aktual, serta 5–10
golden reconciliation cases. Implementasi harus tetap default-off sampai gate tersebut
dan evidence acceptance tersedia.

## Batch 2 closure — 2026-09-27

Batch 2 **CLOSED AS POLICY-DIRECTION / DESIGN CHECKPOINT** setelah owner menyetujui
rekomendasi POL-01..POL-11, lifecycle joiner/leaver/rehire, tax-year/TER/YTD/final
direction, BPJS policy-table direction, approver governance, dan golden-case scope.
Closure ini tidak menaikkan full-phase progress menjadi complete: statutory source
validation, policy-table versioning, golden-case execution, formula freeze, real
calculation, migration, dan production activation tetap menjadi gate berikutnya.

## Next delivery — Batch 3

**Riwayat rencana 27 September 2026.** G1 dan draft/reference P0 kemudian tersedia
lokal; urutan tindakan sekarang berada pada [NEXT EXECUTABLE BATCH](#next-executable-batch)
dan peta owner di awal dokumen. Paragraf berikut menjelaskan rencana checkpoint ini.

Batch 3 mengerjakan G1 + H/I sesuai dependency: read-only Payroll Matrix/readiness
blueprint dan deep links, formula specification versioned, policy-table validation,
serta golden reconciliation cases. Tidak ada real net-pay activation sebelum Formula
Gate dan source/policy acceptance lulus.

## Batch 3 — operator answer sheet and implementation boundary

Daftar lengkap dengan ID pertanyaan, keputusan terdahulu dan form jawaban ada pada
[register pengesahan Payroll](../../08-REFERENCE/attendance-payroll/payroll-decision-signoff-register.md).
Tabel di bawah tetap ringkasan empat gate, bukan daftar pertanyaan lengkap.

**Berlaku untuk pemakaian operasional.** Setelah koreksi owner 4 Oktober, pertanyaan
ini tidak menahan pembangunan modul. Defaults proposal/reference P0 dipakai untuk
draft; jawaban/source actual dilengkapi saat validasi aktual. Tidak perlu meminta
seluruh jawaban operator setiap melanjutkan checkpoint development.

Empat gate berikut **BELUM SELESAI**. Jawaban operator merupakan evidence bisnis;
validation engineering dan otorisasi deployment tetap harus dipenuhi masing-masing.
Jangan menyertakan nama, rekening, NPWP atau nominal payroll individu dalam repository.
Gunakan contoh sintetis dan simpan sumber nyata di penyimpanan berizin.

| Gate | Pertanyaan yang perlu dijawab operator | Evidence penerimaan | Status |
|---|---|---|---|
| Formula production | Komponen apa masuk release pertama? Untuk setiap komponen: sumber, unit, formula, sign, eligibility, rounding dan tanggal berlaku? Apa arti REG, Less Salary dan Other? | Kamus komponen dan contoh hasil per komponen, disetujui owner | MENUNGGU |
| Statutory tax/BPJS | Tahun/masa mana yang menjadi target? Metode gross/net/gross-up? Riwayat YTD dan masa terakhir? Program, wage base, kelas risiko, cap dan pengecualian BPJS aktual? | Referensi resmi berlaku untuk periode target, bukti konfigurasi program, review Tax/Finance | MENUNGGU |
| Real net-pay calculation | Apakah hasil per komponen, gross cash, taxable gross, employer cost, deductions, tax dan net pada golden cases sudah sesuai? Bagaimana selisih Excel dijelaskan? | Tabel Workbook / Normalized / Statutory / Difference / Reason dengan sign-off | MENUNGGU |
| Migration dan production activation | Tenant/Site/periode rollout mana, saldo awal apa, siapa approver independen dan pemilik rollback? | Mapping approved source, rehearsal disposable, backup/recovery, UAT dan izin deployment eksplisit | BELUM DIOTORISASI |

### Pertanyaan terarah yang belum dapat digantikan oleh standar umum

1. **Prorata:** untuk periode 31 hari dan eligible 15 hari, apakah base bulanan
   sintetis Rp3.100.000 menghasilkan Rp1.500.000 (`rate × 15 / 31`)? Hari eligible
   adalah numerator; denominator yang diusulkan seluruh hari kalender earning period.
   Keputusan "hari kalender eligible" sebelumnya belum membekukan detail formula ini.
   Pastikan potongan unpaid tidak dikenakan dua kali setelah eligibility exclusion.
2. **Override:** apakah rate yang hilang diperbaiki dengan approved baseline baru,
   atau standalone override pengganti baseline? Runtime Batch 2 masih mensyaratkan
   baseline. Sampai kontrak alternatif disahkan dan diuji, manual override yang
   disetujui sebagai arah bisnis tidak melewati guard baseline/conflict/tenant.
3. **Payday:** Februari tanpa tanggal 30 memakai tanggal berapa? Kalender libur
   pembayaran mengikuti kalender bank mana? Tanggal 31 tetap tanggal 30 sesuai
   skema awal atau akhir bulan? Jangan mengasumsikan jawaban dari nama workbook.
4. **Tax recognition:** tanggal settlement disetujui sebagai arah; validasi saat
   terutang/diterima/diperoleh wajib dilakukan untuk kasus accrued/late payment.
   Jadwal bank tidak otomatis menjadi satu-satunya penentu masa pajak.
5. **Approver:** berikan account internal dan scope untuk maker dan approver independen
   melalui setup berizin. Standar HRIS tidak dapat memilih akun aktual.

## Batch 3 — G1 workspace blueprint

Binder tujuan: Overview → Readiness Matrix → Payroll Runs → Payroll Matrix →
Review & Approval → Payment & Payslip → Reports → Setup. Binder masa depan tidak
menampilkan tombol aktif sebelum backend tersedia. G1 membaca readiness canonical;
G2 baru menyambungkan component amounts, trace kalkulasi, run summary, variance dan
Gross-to-Net dari approved calculation snapshots setelah J/K/L.

Readiness menggunakan employee identity canonical dan tanggal eksplisit. Filter Site
menggunakan Assignment historis `sites.id`, bukan current Employee placement. Query
maksimum 25 kandidat per halaman; next cursor bukan total Employee tenant. Status
filter pada UI berlaku untuk halaman yang telah diperiksa. Semua check menampilkan
status dan alasan; Detailed membuka source revision/policy/reason untuk pembaca
Payroll yang diizinkan. Link sumber hanya workspace yang actor boleh akses; jangan
mengklaim employee/period prefill jika destination belum mengonsumsi kontraknya.
Tidak ada net sintetis atau calculate action pada readiness.

## Batch 3 — H draft formula specification v0.1

Semua formula berikut **DRAFT / NOT FROZEN**. Decimal exact untuk nilai masukan;
precision, quantization dan rounding mode wajib metadata versioned per komponen.
Jangan memakai rounding contoh sebagai aturan production. Effective date dan tahun
harus explicit, tidak memakai tanggal sistem atau label Excel untuk menebaknya.

| Formula ID | Business name / inputs / authority | Draft formula / edge case | Gate |
|---|---|---|---|
| GMI-PAY-BASE-001 | Base, approved Site/Position + exception; Employment/Assignment dated | Sum(rate slice × eligible calendar days / full earning-period calendar days); boundaries inclusive; no double-paid day | Operator denominator/eligibility acceptance |
| GMI-PAY-ALLOW-001 | FIX OT/title/daily/shift/transport; approved component contract | Fixed amount or approved quantity × rate per component; FIX OT separate from actual OT | Fixed/variable, prorata, tax/BPJS treatment per component |
| GMI-PAY-OT-001 | Actual OT, approved/locked upstream Overtime | Consume locked amount and revision, never recalculate minutes/rate from raw Attendance | POL-04 unit/divisor reconciliation |
| GMI-PAY-ABS-001 | Unpaid eligibility, approved Leave/Timesheet | Approved unpaid units × accepted component rate; unknown status blocks; no duplicate reduction | Mapping SK/I/C/A and rate/rounding |
| GMI-PAY-THR-001 | THR obligation, Employment episode, approved run | Separate earning and linked settlement allocation; never erase tax earning solely due to prior payment | Tenure/base/statutory validation |
| GMI-PAY-ADJ-001 | Typed backpay/Other, reason/source/approval | Signed explicit amount; earning period and settlement period distinct; recurring treatment explicit | Label meaning and tax treatment |
| GMI-PAY-DED-001 | Kasbon/REG/Wagely obligation and consent | Authorized installment within outstanding balance; reversals refer original entry; missing ledger is not zero | Opening balances, REG meaning, consent |
| GMI-PAY-BPJS-001 | Program membership, wage base, rate/cap, risk class | Per-program base × applicable rate, cap/floor only where rule requires; split employer/employee | Official effective policy + actual participation |
| GMI-PAY-TAX-TER-001 | Finance PTKP + tax identity, taxable gross, applicable tax rules | TER applicable to subject/period; final-period reconciliation uses YTD and applicable statutory method | Year, subject, method, rule table, rounding |
| GMI-PAY-NET-001 | Cash earnings, deductions, employee contributions, withholding | Cash gross − deductions − employee contributions − tax; employer cost separate | No partial result; negative net requires operator treatment |

Each implementation/reference case must bind Formula ID, input authority/version,
policy version, effective interval, money rounding, example and expected result.
YTD, final tax, THR and BPJS must not be calculated using invented sample regulations.
Manual override is not a substitute for statutory validation. Corrections reference
prior immutable snapshots; later master changes cannot rewrite paid results.

### Batch 3 — I reconciliation case register

| Case | Structure to verify | Workbook evidence / limitation | Required independent expectation |
|---|---|---|---|
| I01 | Cutoff 16–15, normal salary | REPORT header and Masterdata; mixed year labels | Earning dates, approved rate, component gross/net |
| I02 | Calendar period | Owner direction; workbook does not establish this scheme | Month boundary, next-month payday, holiday shift |
| I03 | Joiner | No authoritative employment episode in workbook | Inclusive join date, numerator/denominator, no duplicate absence |
| I04 | Leaver / rehire | Lifecycle not established by workbook | Final-period tax, separate episodes, retain YTD provenance |
| I05 | Mid-period rate/Site change | Lookup keys are not dated approvals | Slice coverage, approved source revisions, boundary sum |
| I06 | THR earning and prior settlement | AA/AL paired values do not prove payment | Separate obligation/payment, no double cash, tax treatment |
| I07 | BPJS | Aggregate columns and lookup program labels | Program shares, cap/risk/date boundary against official table |
| I08 | TER / YTD / final | TER lookup not full final reconciliation | Category boundaries and year-end/termination reconciliation |
| I09 | Kasbon / adjustments | KASBON installments; unclear REG/Other semantics | Opening balance, authorized installment, reversal, typed adjustment |
| I10 | Duplicate / external source | Duplicate keys and external links from audit | Quarantine unknown origin; explicit run/correction identity |

Comparison columns are Workbook / Normalized GMI / Corrected Statutory / Difference /
Reason. Unavailable sources remain UNKNOWN. Synthetic arithmetic tests demonstrate
reference behavior only; they cannot mark these business reconciliation cases MATCH.
No statutory values from workbook are automatically promoted to accepted policy.

### Component coverage of H draft

| Registry component codes | Draft formula family | Unresolved release treatment |
|---|---|---|
| BASE | GMI-PAY-BASE-001 | Eligibility denominator, overrides, rounding |
| FIX_OT, POSITION_ALLOWANCE, DAILY_ALLOWANCE, SHIFT_ALLOWANCE, TRANSPORT | GMI-PAY-ALLOW-001 | Per-component fixed/variable, eligibility, tax and BPJS base |
| OTHER, MEDICAL, BACKPAY_CANDIDATE | GMI-PAY-ADJ-001 | Business classification, sign, reimbursement evidence, tax treatment |
| JKK_EMPLOYER, JKM_EMPLOYER, JHT_EMPLOYER, JP_EMPLOYER, HEALTH_EMPLOYER | GMI-PAY-BPJS-001 | Program base/rate/cap/risk/date; employer cost distinct from cash |
| JHT_EMPLOYEE, JP_EMPLOYEE, HEALTH_EMPLOYEE | GMI-PAY-BPJS-001 | Employee share and program exemptions |
| THR | GMI-PAY-THR-001 | Tenure, wage base, tax and settlement evidence |
| THR_OFFSET | GMI-PAY-THR-001 | Linked allocation only; never assume proof of payment |
| ACTUAL_OT | GMI-PAY-OT-001 | Approved locked source, workbook unit reconciliation |
| LOAN, REG, WAGELY, OTHER_DEDUCTION | GMI-PAY-DED-001 | Authorized obligation/balance, installment/reversal provenance |
| UNPAID_ABSENCE | GMI-PAY-ABS-001 | Paid/unpaid policy and no duplicate prorata reduction |
| PPH21 | GMI-PAY-TAX-TER-001 | Applicable statutory method/YTD/final and recognition |
| WORKBOOK_TOTALS | Reference to GMI-PAY-NET-001 | INFORMATION_ONLY; no extra earnings or deductions |

The 27 proposed registry entries remain unactivated. This mapping is specification
coverage, not proof that all formulas or policy fields have accepted values.

## Batch 3 verification checkpoint — 2026-09-27

Diagnostic Matrix/API and independent reference examples delivered locally; combined
regression **46 PASS**, final changed-scope rerun **4 PASS**, no FAIL/SKIP.
[Verification evidence](../../07-EVIDENCE/payroll-gmi-batch3-2026-09-27.md)
records collection failure, correction, reruns and actual coverage. Full G1/H/I
remain open: contextual destination coverage, formula acceptance and real
Workbook/Normalized/Statutory reconciliation have not passed the Formula Gate.
The operator answer sheet above records the four requested outstanding gates.


## G1 local engineering checkpoint — contextual sources and snapshots

G1 delivered: parent tabs, canonical Site/Position/search filters, source checks,
Simple/Detailed/Technical Trace, explicit Employee/period navigation to Work Time
and Assignment, and stored Payroll snapshot projection. Local evidence and failure/
rerun history are in the [Batch 3 follow-up](../../07-EVIDENCE/payroll-gmi-batch3-2026-09-27.md#follow-up-g1-contextual-navigation-and-stored-snapshot-checkpoint).

This supersedes the earlier G1 contextual-gap note. Phase G still requires G2 at
Batch 4; H formula acceptance and I real reconciliation remain blocked by the recorded
operator gates. Full-phase progress remains 1/15; no production activation or formula
freeze is implied by local UI completion.
