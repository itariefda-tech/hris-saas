---
title: Payroll
document_type: canonical
status: ACTIVE
module: payroll
owner: payroll
last_verified: 2026-11-06
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/legacy-documentation/attendance-payroll/CANONICAL_ATTENDANCE_PAYROLL_CONTRACT.md
  - docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md
code_references:
  - app.py
  - payroll_engine.py
  - tests/test_payroll_source_ds5.py
  - tests/test_attendance_payroll_playwright_e2e.py
  - services/payroll_design.py
  - tests/test_payroll_design.py
  - tests/test_payroll_design_browser.py
  - static/js/payroll_workspace.js
  - templates/dashboard/_payroll_start.html
  - tests/test_payroll_workspace_browser.py
  - services/payroll_setup_configuration.py
  - services/payroll_scope.py
  - services/attendance_employee_summary.py
  - migrations/20261005_payroll_setup_configuration.sql
  - migrations/20261026_payroll_employee_policy_revisions.sql
  - static/js/payroll_setup_configuration.js
  - static/js/payroll_setup_scope.js
  - static/js/payroll_project_policy.js
  - static/js/payroll_employee_earning.js
  - tests/test_payroll_setup_configuration.py
  - services/payroll_gmi_source_mapping.py
  - tests/test_payroll_gmi_source_mapping.py
  - services/payroll_gmi_policy.py
  - migrations/20261022_payroll_gmi_reference_snapshots.sql
  - tests/test_payroll_gmi_policy.py
  - services/payroll_setup.py
  - tests/test_payroll_setup_identity.py
  - tests/test_payroll_setup.py
  - templates/dashboard/admin_payroll.html
---

# Payroll

## Setup Policy, Persistensi Resmi & Model Kesiapan Perhitungan (Readiness Model)

Setup Payroll mengadopsi model kesiapan operasional resmi (bukan draft percobaan/simpan sementara):

1. **Setup Policy & Metode Perhitungan Project Langsung Aktif**:
   Menyimpan konfigurasi pada scope Project langsung memperbarui kolom canonical `sites.payroll_calculation_scheme` di database dan mencatat revisi resmi berversi di `payroll_setup_configuration_revisions`. Nilai ini langsung dibaca oleh resolver kewenangan kalkulasi Payroll (`_calculate_payroll`) tanpa menunggu approval terpisah.
2. **Setup BPJS PPU 2026 & PPh21 Tersimpan Langsung Dipakai**:
   Konfigurasi BPJS dan PPh21 yang disimpan pada scope Project dan Employee dicatat sebagai revisi resmi. Jika parameter lengkap dan lolos validasi Finance (status ACTIVE), mesin Generate Payroll langsung menggunakan aturan resmi tersebut (`services/payroll_bpjs.py` dan `services/payroll_pph21.py`).
3. **Pembedaan Istilah "Draft"**:
   - **Bukan Draft**: Konfigurasi Policy, Skema Perhitungan Gaji, dan setup BPJS/PPh21 tidak lagi disebut sebagai "draft" di antarmuka operator, melainkan "Konfigurasi Tersimpan & Siap Dihitung".
   - **Kompensasi / Tarif Posisi**: Tarif kompensasi baru tetap mengikuti siklus pengajuan (`DRAFT` → `PENDING_APPROVAL` → `APPROVED`) sebelum menjadi tarif efektif.
   - **Payroll Run (Generate)**: Istilah *Draft* digunakan secara tepat dan kanonikal untuk hasil eksekusi *Generate Payroll* (slip gaji / payroll records berstatus `draft` untuk ditinjau oleh operator di panel Records Existing sebelum dilakukan aksi final `Approve`), serupa dengan status draft dokumen pada modul PKWT.
4. **Standardisasi Antarmuka & Ergonomi Operasional (November 2026)**:
   - **Penegasan Dampak Tombol Simpan**: *"Perhitungan Gaji langsung mengkonfigurasi Project dan aktif untuk kalkulasi. Seluruh policy dan tarif tersimpan resmi di database."*
   - **Sinkronisasi Dinamis JKK**: Pemilihan kelas risiko JKK langsung mengkalkulasi dan memperbarui persentase beban perusahaan pada tabel tarif BPJS secara real-time.
   - **Wilayah Upah Minimum Kondisional**: Input manual UMP default disembunyikan dan hanya muncul saat opsi manual/khusus dipilih.
   - **Pemberi Kerja Bersih**: Dropdown pemotong pajak menampilkan identitas akun bisnis/tenant atau project langsung tanpa prefiks label redundant, dan field teks custom disembunyikan.
   - **Dekorasi Panel Eksekutif**: Header BPJS (Hijau) dan PPh21 (Amber) diberi squircle icon dan gradien tematik sesuai standar Project Workspace.
   - **Standardisasi Grid 3 Kolom**: Form grid 4 kolom pada scope Project maupun Employee distandarkan menjadi 3 kolom responsif.
5. **Tool Kesiapan Generate Payroll (Generate Readiness Diagnostic) & Eksekusi Terpusat 1-Pintu**:
   - **Pemisahan Panel Analisa Data**: Tab 02 Analisa Data memisahkan dua concern operasional menjadi panel independen terpisah:
     1. *Panel Kesiapan Generate Payroll*: Berisi 4 kartu KPI kesiapan (Total Karyawan, Gaji Bruto Tier 1, Gaji Net Tier 2, Periode & Cutoff), filter pill status kesiapan, pencarian karyawan, tombol *Cek Ulang Kesiapan*, dan tabel evaluasi kesiapan personil beserta kendalanya.
     2. *Panel Audit Upstream Presensi & Snapshot Matrix (8 Parameter)*: Berisi toolbar filter 1-baris, input pencarian personil, pengaturan visibilitas kolom, tabel matriks 8 parameter cutoff upstream, dan paginasi (10 baris per halaman).
   - **Eksekusi Generate Payroll 1-Pintu**: Eksekusi kalkulasi dan pembuatan draft slip gaji kini terpusat 1 pintu melalui tombol **Generate Payroll** pada *Panel Kesiapan Generate Payroll*. Tombol hanya aktif apabila prasyarat kesiapan terpenuhi (`ready_count > 0` dan tidak diblokir).
   - **Transisi Otomatis ke Records Existing**: Saat generate batch berhasil, sistem secara otomatis mengarahkan ke tab 03 *Records Existing* dengan filter periode yang telah disinkronkan, namun panel Records Existing tetap sepenuhnya independen ketika operator ingin mengubah filter pencarian.
   - **Penghapusan Generate pada Scope Personal**: Tombol generate pada Scope Personal (Tab 01 Setup Payroll) dihilangkan untuk menegakkan arsitektur 1-pintu dan mencegah pembuatan slip parsial yang melangkahi verifikasi kesiapan upstream presensi (ADR-005).
   - **Penggabungan Scope Bulk Employee & Personal (2-Scope Architecture)**: Tab 01 Setup Payroll kini hanya memiliki **2 scope** (`Project` dan `Bulk Employee`). Scope `Personal` terpisah dihapus; `Bulk Employee` menjadi wadah tunggal:
     - Memilih **0 karyawan**: form Policy, Profile, Attendance Summary, dan Readiness callout disembunyikan.
     - Memilih **tepat 1 karyawan** (`N = 1`, atau lewat tombol *Pilih Personal* di baris checklist): otomatis mengaktifkan **Mode Personal** (memuat policy individual, Saved Profile, Earning Sources, Compensation Draft, Attendance Summary, dan Readiness callout, serta mengaktifkan seluruh field gap personal).
     - Memilih **lebih dari 1 karyawan** (`N > 1`): mengaktifkan **Mode Bulk Massal** (menampilkan field bersama untuk update massal Policy & Profile, menyembunyikan Attendance Summary & Readiness callout, serta menonaktifkan/membuat abu-abu seluruh field gap personal termasuk PTKP, saldo kumulatif PPh21, tanggungan BPJS, potongan personal, Less Salary, Logistics & Registrasi, Approved Overtime, dan field kompensasi individual agar nilai individual tiap karyawan tetap terjaga).
   - **Penandaan Mandatory Field (`*`)**: Seluruh form pada Scope Project maupun Scope Bulk Employee (Metode Perhitungan, Jadwal Project, BPJS UMP/NPP/JKK, PPh21 Pemotong/Metode/Masa Pajak/Klasifikasi/PTKP, Gaji Pokok, dan Potongan Telat/Absen) dilengkapi tanda bintang merah resmi (`<span class="required-mark">*</span>`) untuk memandu operator selama persiapan dan UAT operasional.

## PPh21 resmi 2026 — aturan, implementasi, dan verifikasi otomatis

`services/payroll_pph21.py` owns `ID_PPH21_PP58_PMK168_2026_V1`.
Canonical Generate resolves the saved Employee setup under tenant + canonical
Site + Employee + Payroll period. It uses PP58/2023 monthly TER A/B/C and
PMK168/2023 annual/final-period Pasal 17 reconciliation. Project supplies employer
reference and Gross/Gross-up defaults; Employee supplies tax classification,
Finance-aligned PTKP snapshot, validated NIK/NPWP status, subject-tax duration,
taxable noncash/exempt annotations, qualified deductions and documented cumulative
balances. No schema migration or second Finance/Compensation owner is introduced.
Cash earnings continue to come from existing Payroll/Compensation inputs.

A full-time PKWT employee with regular income is a regular employee for tax;
outsourcing placement or a client change does not create a contractor or a new
withholding employer. Nonpermanent monthly income uses TER even in December;
nonmonthly payments use actual payment groups and daily averages (0% through
Rp450,000; 0.5% through Rp2.5m; above that Pasal 17 on 50% daily average times days).
The Employee classification is explicit, never inferred just from PKWT/Project.

Monthly gross includes Payroll earnings/THR/OT plus employer JKK/JKM/Health
premiums and declared taxable noncash benefits, minus documented exemptions and
actual unpaid-absence salary reduction. Loans, fines and Employee Health premiums
are not TER deductions. Employer JHT/JP are excluded. Annual qualified Employee
JHT/JP/pension, religious contributions paid through the employer and job expense
(5%, capped at Rp500k per actual employment month/Rp6m per year) reduce annual net.
PKP is floored to thousands, then progressive 5/15/25/30/35% applies. Ordinary
joining/leaving does not annualize income; partial subjective-tax obligation does.

Annual and same-month opening balances are declared reconciliations, require source
references and must cover the same legal employer across all Projects. Known
finalized official Payroll snapshots provide a minimum consistency check; drafts
and legacy estimates do not prove withholding. This is not an automatic tax ledger
or a personal SPT aggregation of unrelated employers. Final negative tax is retained
as an Employee refund. Gross-up adds a derived taxable cash allowance to net pay.

Official Generate ignores manual tax overrides, mutable tax-rate application
settings and legacy profile tax estimation. Incomplete setup, Finance PTKP mismatch,
unsupported Net/foreign-subject/DTP cases block Generate. Finance is current-state;
historical PTKP changes require review. Existing nonpersistable legacy preview
helpers remain compatibility code, not canonical statutory calculation.

Pemasangan resmi PPh21 dan BPJS 2026 telah diverifikasi oleh 173 automated tests (66 PPh21, 32 BPJS, 37 Setup Configuration, 38 Design) dan terhubung langsung ke mesin Generate Payroll.
See [implementation checkpoint](../07-EVIDENCE/payroll-pph21-installation-2026-11-03.md).

## Setup BPJS resmi 2026 — Project dan Employee

`services/payroll_bpjs.py` owns the PPU statutory rule version
`ID_BPJS_PPU_2026_V1`. BPJS no longer uses v8 or PAYROLL 16–15 as a parameter,
formula, membership or acceptance authority. The previous v8 evidence panel and
editable BPJS rate matrix are removed from Setup. Existing stored evidence and
legacy program JSON remain historical/compatibility data, never official BPJS inputs.

Project defaults contain region, applicable 2026 minimum wage/decree reference,
BPJS Ketenagakerjaan NPP, JKK risk class, and per-program coverage toggles on/off
(allowing Project contracts to cover 2 programs [JKK + JKM], 3 programs [JKK + JKM + JHT],
or all 4 programs [JKK + JKM + JHT + JP] as well as BPJS Kesehatan).
Project scope serves as the automatic fallback/default for personal (Employee) scope:
1. **Auto-fill / Fallback**: Field setup Project (wilayah, upah minimum, rujukan SK, NPP, kelas risiko JKK, serta program aktif yang dicover) secara otomatis mengisikan form personal ketika dibuka atau belum memiliki nilai individual.
2. **Personal Priority**: Jika personal diinput atau disesuaikan secara khusus (misal upah dilaporkan, penyesuaian UMP khusus personal, atau pengecualian kepesertaan individual), maka nilai input personal menjadi prioritas dan setup Project hanya sebagai fallback.
3. **Project OFF Enforcement**: Jika suatu program BPJS berstatus OFF (INACTIVE) pada scope Project, maka seluruh Employee pada Project tersebut wajib mengikuti setup Project yang sudah OFF. Program tersebut tidak dapat diaktifkan pada scope personal dan otomatis berstatus tidak dicover tanpa menuntut alasan individual karyawan.
Sebaliknya, bila program dicover oleh Project, karyawan tetap dapat berstatus tidak dihitung hanya jika ada alasan pengecualian resmi (misal terdaftar mandiri/ganda). Employee Finance tetap menjadi pemilik tunggal nomor/status kepesertaan; Payroll membaca masked identity untuk tampilan dan memvalidasi status ACTIVE saat kalkulasi.

Official rates are read-only: JKN 4% employer/1% Employee (minimum applicable wage,
maximum Rp12m), JHT 3.7%/2%, JP 2%/1%, JKM employer 0.3%, JKK employer
0.24/0.54/0.89/1.27/1.74% according to the selected registration risk. JP caps are
Rp10,547,400 for Jan–Feb 2026 and Rp11,086,300 from March. Additional JKN family
is 1% per registered extra person with consent; JKP adds no extra Payroll charge.
The module supports regular PPU 2026 rates, not automatic sector-specific relief.

The existing immutable Project/Employee setup revisions own persistence through
`settings_json.bpjs_policy`; no migration or second configuration table is needed.
Project defaults initialize an Employee form; saving creates an independent Employee
snapshot. Changing Project defaults never silently changes saved Employee wages or
membership. Incomplete setup can be saved and reports the missing inputs.

Canonical Generate resolves the latest Employee setup for tenant + canonical Site +
Employee + Payroll period, validates Finance, calculates with Decimal from reported
monthly wages, and stores rule/configuration version, per-program base/rate/amounts
and policy/masked Finance membership snapshots in `bpjs_json`. It ignores Attendance proration and legacy
application-rate overrides for official BPJS. An enabled legacy BPJS profile or ACTIVE Employee Finance membership without
official setup fails closed. Saved complete official Employee setup is consumed even
if the legacy profile toggle is off. Payroll run status and all upstream time gates
remain separate from BPJS setup completeness. PPh21 now follows the official contract above.

Sources: [JKN Perpres 64/2020](https://peraturan.bpk.go.id/Download/127554/Perpres%20Nomor%2064%20Tahun%202020.pdf),
[BPJSTK PPU rates](https://www.bpjsketenagakerjaan.go.id/penerima-upah.html),
[JHT PP46/2015](https://www.bpjsketenagakerjaan.go.id/assets/uploads/peraturan/15122015_104556_PP%2046%20Tahun%202015.pdf),
[JP PP45/2015](https://peraturan.bpk.go.id/Download/28931/PP%20Nomor%2045%20Tahun%202015.pdf),
[JP 2026 letter mirror](https://494075.fs1.hubspotusercontent-na1.net/hubfs/494075/compliance-portal/notification-number-b1226022026.pdf),
[JKN family guidance](https://web.bpjs-kesehatan.go.id/uploads/information/4bd28c6ea8f022040f6eb93cfcd6e723.pdf).
UI reference: [Talenta Employee Payroll Info](https://help-center.talenta.co/hc/id/articles/11159908928793-Bagaimana-Cara-Mengelola-Informasi-Payroll-Karyawan-Employee-Payroll-Info),
[Talenta BPJS component settings](https://help-center.talenta.co/hc/id/articles/11577189674009-Bagaimana-Cara-Mengelola-Pengaturan-Komponen-Gaji-dan-Tarifnya-Payroll-Component).

Earlier BPJS setup descriptions below record previous checkpoints; the official
2026 contract above supersedes their BPJS parameter and Generate boundaries.

Payroll owns payroll records, employee payroll profiles as calculation inputs, generation/review/cutoff behavior, and exports. Its official time authority is approved/locked Timesheet plus approved Overtime/locked period derived from canonical Attendance calculations.

`official_calculation_source` is `approved_timesheet_and_overtime`. Legacy attendance rows, raw events alone, or employee payroll-profile placeholders cannot authorize final calculation.

Software status is `FUNCTIONAL — OPERATOR/POLICY ACCEPTANCE PENDING`: representative normal, Leave, and Overtime cycles use only approved/locked canonical upstream authority. Production cutover, target-policy approval, and operational rollback evidence remain separate.

Payroll Management menampilkan satu tampilan Policy tanpa sakelar UAT/pratinjau.
Locator spreadsheet legacy tidak ditampilkan sebagai tarif otomatis; setup BPJS kini memakai aturan resmi PPU 2026. Panel bukti v8 dihapus dari tampilan. Ekspor Records tetap CSV. Field `project_schedule_status` dipertahankan tersembunyi untuk
kontrak draft policy yang tersimpan, termasuk revisi lama. Perubahan tampilan
ini tidak mengaktifkan engine GMI atau mengubah status persetujuan kebijakan.

Endpoint Setup Employee legacy masih memerlukan extract sumber private. Form
Compensation Employee pada panel Existing kini dapat menyimpan draft `EMPLOYEE_RATE`
untuk BASE dan komponen earning tanpa workbook. Default BASE Jabatan hanya disalin
setelah pilihan eksplisit; revisi asal dicatat pada manifest. Field Saved Profile
tetap terpisah dan Generate Existing tidak membaca draft ini. Submit memakai
lifecycle Compensation dan tetap memerlukan approver berwenang; tidak ada
persetujuan otomatis.

Revisi Policy Project/Employee mempertahankan metadata bukti historis, sedangkan
panel bukti v8 telah dihapus. BPJS mengikuti setup resmi 2026; PPh21 di Policy
masih draft review. Checkpoint V8-04/05 tetap tercatat pada
[evidence V8-04/05](../07-EVIDENCE/payroll-v8-04-05-form-policy-2026-11-02.md).



## Project operational source projection

Project readiness adalah read model, bukan engine/otorisasi Payroll baru.
Cohort memakai canonical employee dari Assignment ACTIVE/ENDED yang efektif
pada periode terpilih, termasuk leaver historis, bukan hanya headcount hari ini.
READY tidak boleh disimpulkan dari kesamaan jumlah row: setiap employee cohort
memerlukan roster dan calculation final sesuai tanggal roster, tepat satu Timesheet
aktif approved+locked, serta satu Overtime period lock yang sesuai tenant, employee,
Timesheet, dan tanggal periode. Missing/duplicate/unexpected employee memblokir
readiness. Field count tetap display-only; employee coverage menentukan kelengkapan.

Projection tersebut tidak menyatakan policy GMI disahkan, sumber kompensasi lengkap,
atau payment siap. Guard dan snapshot authority Payroll canonical serta diagnostic
GMI readiness tetap terpisah dan wajib dipenuhi.

## Panduan membaca dokumen Payroll

Untuk mengikuti pemasangan sebagai owner, mulai dari
**[peta enam tahap pada satu roadmap GMI](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#mulai-di-sini--peta-pemasangan-payroll-gmi)**.
Buka **register keputusan** ketika perlu pengesahan dan **spesifikasi P0** ketika
meninjau rumus. Dokumen ini menjelaskan kontrak runtime untuk implementer; evidence
Batch 3/P0 mencatat hasil checkpoint bertanggal, bukan roadmap/instruksi baru.

| Dokumen | Fungsi dan prioritas baca |
|---|---|
| [Real GMI Payroll — peta owner](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#mulai-di-sini--peta-pemasangan-payroll-gmi) | Mulai di sini: enam tahap, posisi sekarang, kriteria selesai, batas rilis dan hubungan dokumen. Detail teknis tetap pada roadmap yang sama. |
| [Register pengesahan Payroll](../08-REFERENCE/attendance-payroll/payroll-decision-signoff-register.md) | Utama untuk owner/operator: semua pertanyaan, keputusan yang sudah diterima, jawaban terbuka, bukti dan form pengesahan. |
| [Rancangan GMI dan usulan jawaban 4 Oktober 2026](../08-REFERENCE/attendance-payroll/gmi-payroll-design-and-proposed-answers.md) | Proposal: 12 submodul, dua kalender dengan basis upah terpisah, dan jawaban untuk 74 butir terbuka berbasis workbook/standar. Bukan kontrak runtime atau pengesahan formula. |
| [P0: spesifikasi H dan reference pack I](../08-REFERENCE/attendance-payroll/gmi-payroll-p0-formula-specification.md) | Kamus 27 komponen dan pembanding sintetis executable lokal. Bukan source kalkulasi/activation runtime; Formula Gate tetap BLOCKED. |
| Payroll (dokumen ini) | Utama: batas domain dan implementasi yang benar-benar tersedia. |
| [Batch 3](../07-EVIDENCE/payroll-gmi-batch3-2026-09-27.md) | Utama: verifikasi G1 terbaru, termasuk follow-up contextual navigation dan stored snapshots. |
| [P0 evidence](../07-EVIDENCE/payroll-gmi-p0-reference-2026-10-04.md) | Checkpoint pembanding/verification terbaru 4 Oktober; bukan Formula Gate PASS atau production acceptance. |
| [Batch 2 completion](../07-EVIDENCE/payroll-gmi-batch2-completion-2026-09-26.md) | Pendukung: foundation compensation, approval, migration rehearsal dan batasnya. |
| [ADR-005](../04-DECISIONS/ADR-005-attendance-payroll-authority.md) | Wajib saat mengubah authority Attendance → Timesheet/Overtime → Payroll. |
| [Cutoff flow](../08-REFERENCE/attendance-payroll/PAYROLL_ATTENDANCE_CUTOFF_FLOW.md) | Referensi cutoff runtime existing; bukan pengesahan pay-cycle GMI per Site. |
| [Employee Finance](../08-REFERENCE/employee/EMPLOYEE_PHASE7_PAYROLL_FINANCE_PROFILE.md) | Referensi sumber bank, identitas pajak dan BPJS; bukan sumber formula gaji. |
| [Foundation review](../07-EVIDENCE/payroll-enterprise-review-2026-09-26.md) | Historical: temuan aplikasi dan evidence workbook yang mendasari keputusan. |
| [Batch 1](../07-EVIDENCE/payroll-gmi-batch1-2026-09-26.md) | Historical: perbaikan safety dan regression evidence. |
| [Batch 2 initial checkpoint](../07-EVIDENCE/payroll-gmi-batch2-2026-09-26.md) | Historical: readiness awal sebelum completion; jangan gunakan sebagai status terbaru. |

Dependency khusus kompensasi Penggantian tetap mengikuti
[deferred Payroll decisions pada Duty Coverage](../06-EXECUTION/active-roadmaps/duty-coverage-compensation.md#deferred-pr--audit-dan-keputusan-payroll).
Lima roadmap/kontrak legacy telah dihapus atas permintaan owner; daftar, pengganti,
dan recovery Git berada pada [catatan pembersihan arsip](../90-ARCHIVE/README.md#payroll-documentation-cleanup-2026-09-27).

## GMI reference baseline v8 — documentation checkpoint, 24 October 2026

The current source/design reference is
[Payroll v8 Engine Master Finalisasi](../08-REFERENCE/attendance-payroll/sources/Payroll_5_Project_Audit_v8_Engine_Master_Finalisasi.xlsx).
Read `41_Engine_Master` before its historical audit sheets. The
[updated blueprint](../06-EXECUTION/blueprint_finalisasi_modul_payroll_engine_hris_saas.md)
and [active v8 checklist](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#baseline-v8--posisi-aktif-24-oktober-2026)
record the target contract and remaining implementation. The sample period is May
2026 (16 April–15 May); historical rows extend through July. Source reconstruction
matches six arithmetic relationships on all 86 source rows; 84 remain active UAT
samples. See [review evidence](../07-EVIDENCE/payroll-v8-baseline-review-2026-10-24.md).

This is a source/design update, not a runtime change. `gmi.source-policy.v1` still
restricts Corp Rate reference calculation to PMR Bitung and classifies the other
Projects using the older audit. Policy evidence statuses currently omit a distinct
design-default class. Employee Setup still requires its private source; the
form-first authoring path without a workbook remains the next implementation slice.
Existing Compensation record types and resolver remain authoritative; rate amounts
must not acquire a second owner in project policy. A baseline default can be an
explicit template; EMPLOYEE mode does not silently fall back to Position rate.

The v8 proposal's entity/field names are conceptual. In particular, operational
`project_id` must map to canonical `site_id`; proposed kit/external-item tables are
not evidence of implemented schema. Source regular/backup OT formulas do not bypass
ADR-005: production integration must preserve approved/locked upstream authority.
Workbook FIX/DECIDED labels do not approve application policy, rates, payment, or
statutory rules. No runtime, schema, operational data or deployment changed here.

## Active GMI execution concern

Active execution untuk enterprise GMI berada pada
[Real GMI Payroll Roadmap](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md),
berdasarkan [foundation audit 2026-09-26](../07-EVIDENCE/payroll-enterprise-review-2026-09-26.md).
Batch 1 menutup safety findings F01/F02/F03/F06 pada code lokal; hasil verification
dan batasnya berada pada [Batch 1 evidence](../07-EVIDENCE/payroll-gmi-batch1-2026-09-26.md).
Batch 2 sudah ditutup sebagai policy-direction/design checkpoint dan foundation
compensation diimplementasikan lokal, default-off. Precedence dan governance
approval sudah ditetapkan. Batch 3 G1 diagnostik selesai lokal; H formula acceptance
dan I rekonsiliasi nyata masih memerlukan approved actual sources, applicable
statutory validation dan scoped acceptance. P0 4 Oktober menyediakan draft H v0.1,
dictionary/reference pack offline pada `scripts/payroll/` dan pengujian sintetis;
production service tidak mengimpor pack tersebut dan component catalog tetap
PROPOSED. Formula GMI belum dibekukan dan belum siap produksi.

### GMI source-column mapping for May UAT

`services/payroll_gmi_source_mapping.py` provides versioned, read-only source
semantics for the supplied GMI workbook: duplicate REPORT headers are resolved by
sheet and Excel column position, Papertech `Less Salary` maps to the confirmed
external-overtime earning code, and Papertech health columns distinguish employer
contribution from employee deduction. These source labels are provenance only;
they do not select a canonical Site or enable a Payroll calculation. The helper is
not connected to the live Payroll writer. The remaining implementation and UAT
gaps are recorded in the [22 October execution evidence](../07-EVIDENCE/payroll-gmi-prompt-execution-2026-10-22.md).

That checkpoint also adds `services/payroll_gmi_policy.py` for an isolated,
reference-only PMR Corp Rate calculation, exact-decimal source reconciliation and
review-required rule catalogue. Its additive snapshot table stores immutable,
tenant/Site/period-scoped source lineage and policy/input/result snapshots. It is
not wired to Global Payroll, employee cohort extraction, approval, or the official
Payroll writer; its results cannot authorize final net or a Payroll run. The owner
clarified that five sample projects are canonical Sites (`sites.id`) in the Group
Mitra Indonesia (GMI) tenant. Workbook project labels remain provenance and do not
identify or create another operational location.

The older reference audit (still represented by runtime v1) classifies PMR Bitung as USER CONFIRMED, PMR Cengkareng and
Royalindo as OBSERVED PATTERN, Papertech as MIXED / OPEN, and Toro as OPEN / VERIFY.
Those labels describe audit evidence, not approved policy. The versioned reference
policy permits the confirmed Corp Rate only for PMR Bitung; the same formula is not
extrapolated to another Site. Per-Site schedules and rates remain effective-dated
inputs and must not be inferred from sample context values.

## Setup Payroll GMI per canonical Site

Panduan Alur Kerja Payroll memuat referensi 27 komponen usulan dalam tiga kelompok
tampilan: Earning, Benefit, dan Potongan. Benefit memetakan
`EMPLOYER_CONTRIBUTION`; `MEDICAL` ditempatkan sebagai kandidat benefit dari label
dan tetap memerlukan konfirmasi owner. Potongan mencakup `DEDUCTION` dan `TAX`.
`INFORMATION_ONLY` tetap ditampilkan terpisah sebagai referensi workbook. Ini hanya
klasifikasi presentasi; seluruh komponen tetap `PROPOSED`, tidak mengubah taxonomy
kontrak, tarif, policy, approval, maupun kalkulasi. Editor Compensation Employee
tetap mengikuti lifecycle Compensation dan tidak dipulihkan oleh katalog read-only.

Global Payroll menyediakan tab **Setup Payroll**, menggantikan label Rancangan &
Simulasi. Sumber yang pertama disiapkan memakai sheet Lookup dari workbook
`PAYROLL 16 - 15.xlsx` untuk **PMR BITUNG**: tarif per bulan dan jabatan CHIEF/DANRU/SECWAN/SO,
7 komponen BASE/FIX_OT/POSITION_ALLOWANCE/DAILY_ALLOWANCE/SHIFT_ALLOWANCE/
TRANSPORT/OTHER, dan Schedule sumber. Nominal bukan preset buatan. Baris personal,
rekening, NPWP, Attendance, transaksi THR/Kasbon dan net employee tidak diimpor.
Jabatan Lookup adalah label source; checkpoint ini tidak membuat Position master
atau baseline approved baru. Mapping ke canonical positions.id mengikuti tahap
approved compensation berikutnya.

`scripts/payroll/import_pmr_setup.py` mengambil hanya Project source yang tepat,
menolak duplicate bulan/jabatan, dan mempertahankan null pada tarif kosong.
Hasil private extract ditempatkan pada
`instance/private/payroll-setup/<tenant_id>/<site_id>.json` yang diabaikan Git,
atau directory server `PAYROLL_SETUP_SOURCE_DIR`. Runtime memuat extract berdasarkan
tenant dan canonical `sites.id`; label proyek workbook dipertahankan sebagai
provenance dan tidak dibandingkan dengan nama Site. Setiap extract harus dibinding
eksplisit ke tenant/Site yang benar. `PMR BITUNG` adalah alias pada workbook sumber
pertama, bukan identitas lokasi kedua. Runtime tidak bergantung pada file Downloads
atau openpyxl.
Importer memakai openpyxl hanya untuk ekstraksi lokal.

Saat menyiapkan source pada database tujuan, gunakan importer dengan `--database`
dan `--tenant-id` tujuan. Database SQLite dibuka read-only; nama
**PT. PRIMA MAKMUR BITUNG** dicari hanya pada tenant tersebut untuk mengambil
`sites.id` tujuan. Jangan menyalin ID lokal ke VPS. Nama yang tidak ditemukan
ditolak; nama ganda membutuhkan `--site-id` eksplisit yang tetap diperiksa.
Mode lama `--tenant-id` + `--site-id` dipertahankan untuk caller dengan ID yang
telah diverifikasi, tetapi tidak melakukan resolusi database.

```sh
python scripts/payroll/import_pmr_setup.py "PAYROLL 16 - 15.xlsx" \
  --database /path/ke/database-tujuan.db --tenant-id <tenant_id_tujuan> \
  --output-dir /path/private/payroll-setup
```

File private wajib tersedia pada runtime tujuan (`PAYROLL_SETUP_SOURCE_DIR`
atau default `instance/private/payroll-setup`). Perubahan nama pada code tidak
membuat file private tersedia di VPS; provisioning dan deployment tetap terpisah.

`GET /api/payroll/setup?site_id=...` memakai guard Payroll, tenant, Client dan
canonical Site sebelum memuat source. File tenant/Site yang tidak cocok tidak
dipakai; label workbook tidak dapat memilih Site. Project tanpa extract mendapat
409 `PAYROLL_SETUP_NOT_READY`, form
disembunyikan dan alert belum siap disetup tampil pada halaman server-rendered
untuk seluruh parent tab. Informasi kesiapan Project tampil sebagai teks tanpa panel
di bawah navigasi utama Payroll, di luar komponen filter Project bersama. Panel filter
hanya memuat header, pilihan Project, dan badge Project aktif; aturan ini berlaku
untuk seluruh subhalaman Payroll global. Semua Project meminta pemilihan satu Project.

Filter Payroll dan Attendance memakai markup shared serta aturan compact bersama
di `static/css/dashboard.css`, dengan Attendance sebagai acuan: padding header
11px 18px, body 13px 18px, dropdown 40px dan badge Project aktif yang sama.
CSS panel/form Payroll tidak boleh menimpa geometri atau background/arrow dropdown
filter tersebut. Pada mobile, wrapper dropdown mengikuti tinggi kontrol, bukan
flex-basis desktop. Label/keterangan modul tetap kontekstual.

Operator memilih bulan/tahun setup secara eksplisit, lalu jabatan dengan tarif
Lookup bulan yang sama. REPORT!D3 dan Timesheet!N6/AB6 memuat periode berbeda;
Lookup tidak membuktikan tahun efektif. UI menampilkan catatan sumber dan tidak
menentukan tahun/tanggal berlaku otomatis. Skema awal PMR adalah 16 bulan sebelumnya
sampai 15 bulan setup; Schedule Excel adalah divisor sumber, bukan attendance count.

`POST /api/payroll/setup` memeriksa kontrak configuration, fingerprint source,
periode/jabatan dan 7 nilai decimal non-negatif tanpa menghitung gaji employee.
Tarif kosong harus dilengkapi eksplisit, tidak dinormalisasi menjadi zero.
Hasil `PROJECT_SETUP` selalu `production_authorized=false`,
`can_calculate_real_gmi=false` dan `final_net_pay=null`. Review tetap menjelaskan
tanggal berlaku/approved compensation, approved/locked Timesheet/Overtime, statutory
dan payroll run yang belum tersedia. API tidak menulis payroll atau profile.

### Presensi employee dari database Attendance — 7 Oktober 2026

Setup membaca `GET /api/attendance/employee-summary` dengan canonical `site_id`,
`employee_id`, `start_date` dan `end_date`. Adapter membutuhkan akses view Payroll
serta view Attendance; employee harus mempunyai Assignment efektif pada Site dan
periode. Endpoint tidak membaca workbook, tidak menginstal schema dan tidak menulis
Attendance atau Payroll. Semua query terikat tenant/Site/employee/tanggal.

UI memisahkan hari kerja dari `employee_rosters`/Shift, hari unik dengan check-in
valid dari `attendance_events`, dan hadir dari `attendance_calculations` final/locked.
Ringkasan final menggunakan aggregator Attendance existing. Event void/rejected/
superseded diabaikan; check-in ganda tidak menambah jumlah hari. Data mentah tetap
berlabel belum final. Duplikasi roster/calculation tidak dianggap coverage final.
Database tanpa record ditampilkan nol dengan status belum final; schema/HTTP error
menampilkan unavailable/retry, bukan angka Excel atau nol palsu. Penggantian employee
atau periode membatalkan request lama, membersihkan angka sebelumnya dan memuat ulang.

`Schedule` Lookup tetap metadata sumber Excel dan tidak menjadi divisor presensi.
Endpoint GET Attendance mengembalikan `attendance.formula_divisor` dari jumlah hari
hadir pada `attendance_calculations` final/locked hanya ketika coverage roster periode
lengkap. Selama hasil belum lengkap, nilainya `null` dan UI menampilkan `—`; nilai
Schedule maupun check-in mentah tidak menjadi fallback. Field ini adalah proyeksi
referensi rumus, bukan otorisasi kalkulasi Payroll. Penghasilan tersimpan tetap dimuat
dari Compensation/database; acuan Excel untuk tarif hanya dipakai lewat tindakan
eksplisit untuk employee terpilih. Authority gaji final tetap approved/locked
Timesheet dan Overtime (ADR-005).

### Konfigurasi periode dan penghasilan per Employee — 5 Oktober 2026 (lokal)

Versi awal form konfigurasi periode mempunyai Pengaturan, Komponen,
BPJS/Pajak/Transaksi, dan Review.
`GET/POST /api/payroll/setup/configuration?site_id=...` membaca/menyimpan draft
server per tenant + canonical Site + periode. GET memerlukan `view_payroll`, berjalan
query-only dan tidak memasang schema. POST terbatas Admin dengan `manage_payroll`,
Compensation enabled, source private yang cocok, serta migration eksplisit.
Client dapat membaca dalam scope-nya dan tidak dapat menyimpan. Setiap Site tetap
fail closed sampai mempunyai extract private yang tepat tenant/Site-nya; sumber
PMR saat ini tidak otomatis menjadi preset untuk empat Site sampel lainnya.

Per 31 Oktober 2026, form Compensation Employee tersedia pada panel Profil & Generate Payroll Existing setelah Employee dipilih. Service Compensation, endpoint configuration, dan
riwayat link Employee tetap ada; tidak ada penghapusan schema atau data. Scope
Employee memakai form Policy yang sama untuk menyimpan revisi policy Employee;
panel Attendance tetap baca saja. Form tersebut mengikuti lifecycle Compensation dan feature gate akun.
Panel **Profil & Generate Payroll Existing** tetap memiliki dua kontrak earning.
Scope Project membaca dan menyimpan revisi `SITE_POSITION_RATE` melalui
`GET /api/payroll/compensation/project-rates` dan `POST /api/payroll/compensation`;
Project juga menyimpan Overtime Rate per Jam (`HOUR`) dan per Duty (`DUTY`) per
Jabatan sebagai Compensation DRAFT. Pada Scope Employee, Less Salary hanya milik
Employee dan berarti koreksi kekurangan bayar gaji bulan lalu atau pengembalian
akibat kelebihan bayar pajak. Field FIX OT, THR, Less Salary, dan Overtime Rate per
Duty menyimpan/memuat revisi `EMPLOYEE_RATE` melalui
`GET /api/payroll/compensation/employee-rate` dan endpoint create/revise Compensation,
terikat ke tenant, canonical Site, Employee cohort Assignment, dan periode efektif.Rate per Jam dan per Duty ditampilkan berdampingan pada scope Employee. Jika fiturCompensation belum aktif, field per Duty tetap terlihat tetapi disabled; tarifnyatidak diperlakukan sebagai Saved Profile atau input kalkulasi Overtime.Dropdown Jabatan rate Project memakai `GET /api/payroll/project-position-options`,yang berbagi proyeksi Workforce dengan halaman Position Project dan mengembalikanPosition master aktif yang dipakai Assignment aktif pada Site terpilih per tanggallokal Site. Master tenant lain yang tidak dipakai Project tidak masuk pilihan baru;rate tersimpan untuk Position yang masih valid namun tidak lagi dipakai tetapditampilkan sebagai pilihan terkunci pada baris rate lama.Semua revisi tetap `DRAFT` sampai lifecycle Compensation yang terpisah; perubahan ini
tidak mengubah Saved Profile Employee atau rate snapshot Overtime.
Component policy dan perlakuan formula tetap belum disahkan.

Field non-earning pada panel juga mengikuti owner masing-masing: rate telat/absen
Project adalah draft Compensation per Jabatan; rate telat/absen, cicilan/komponen
potongan serta rate Overtime per jam Employee disimpan lewat `/api/payroll/profile`
(atau `/api/payroll/profile/bulk` ketika memilih >1 karyawan di scope `Bulk Employee`,
yang hanya memperbarui field bersama `salary_base`, `potongan_telat_rate`,
`potongan_absen_rate`, `overtime_rate`, `thr_base_multiplier`, serta `allowances`
bersama tanpa menimpa `deductions`, `tax_status`, atau tunjangan personal lain).
Rate Overtime Project per Jam/per Duty dan rate Employee per Duty hanya menyimpan
referensi Compensation DRAFT, belum mengubah rate snapshot atau kalkulasi Overtime.
Rate deduction Project yang belum tersimpan ditampilkan kosong; form tidak mengisi
angka default buatan. Nilai Loan/Potongan Lain Employee adalah recurring profile
defaults dan bukan saldo ledger.
Metode perhitungan `PRORATED_ATTENDANCE` atau `FULL_MONTHLY_DEDUCTION` adalah policyProject pada `sites.payroll_calculation_scheme`; UI-nya digabung dalam grid fieldPolicy Payroll yang dipakai oleh scope Project dan Employee. Nilainya tetap satupolicy Site yang berlaku untuk kedua scope. Generate Existing mengabaikan nilai`payroll_scheme` lama dari Employee Payroll Profile. Earning `Lembur Disetujui` hanya
membaca Overtime approved dari Timesheet approved/locked dan period lock; nilainya
sudah masuk kalkulasi Generate. Potongan `Logistics & Registrasi` membaca angsuran
registrasi `SYNCED_PAYROLL` pada checklist `VERIFIED` sesuai Site, Employee, dan
periode cicilan. Nilai periode ini masuk ke snapshot kalkulasi Payroll.

Generate-only THR period/tenure/override dan PPh21 override dikirim pada request
`/api/payroll/generate`, bukan Saved Profile. Actual Overtime tetap dimiliki modul
Overtime dan hanya dipakai setelah approved serta period lock.


`payroll_setup_configuration_revisions` menyimpan periode, rentang berlaku, tanggal
bayar terjadwal, masa pajak/bulan iuran, usulan rounding/absence/tax method, parameter
per-program BPJS dan penggunaan/reference komponen. Tabel link menyimpan mapping
Employee (`employees.id`) → versi Compensation `EMPLOYEE_RATE`. Position adalah
konteks Assignment dan tunjangan bila applicable, bukan pemilik gaji pokok.
Link Position lama tetap immutable sebagai riwayat; tidak diubah otomatis menjadi
penghasilan individual. **Nominal tarif hanya ada
di `payroll_compensation_lines`**, tidak disalin menjadi rate owner baru. Metadata
konfigurasi dan link immutable, bertanggal/beralasan/ber-actor, dan mempunyai previous
revision, optimistic version serta durable request-key receipt. Source fingerprint
yang berubah ditampilkan sebagai stale, termasuk pada setiap rate link lama.

Employee dipilih dari Assignment efektif (termasuk riwayat ENDED) pada Site/periode.
Assignment yang ambigu atau merujuk Position invalid ditandai belum eligible; tidak
ditebak. Employee tanpa Position tetap dapat menyimpan penghasilan individual;
tunjangan jabatan aktif memerlukan Position valid. Nominal baru kosong sampai diisi individual atau operator secara eksplisit
menggunakan acuan Excel untuk employee terpilih. Dua employee dengan jabatan sama
dapat mempunyai gaji berbeda. Save UI pertama membuat/merevisi draft `EMPLOYEE_RATE` melalui lifecycle Compensation existing,
kemudian menyimpan versi konfigurasi; keduanya **dua transaksi**. Bila konfigurasi
gagal, UI menyebut revision tarif yang sudah tersimpan; retry tanpa mengubah input
memakai receipt yang sama dan tidak membuat tarif ganda. Approved tarif tidak
ditimpa melalui Setup. Configuration tetap `DRAFT`; tidak ada submit/approve,
policy acceptance, final net, Timesheet approval atau Payroll writer dari endpoint
ini. Catalogue treatment masih PROPOSED; metadata acceptance dan approval routing
tetap prerequisite lifecycle Compensation.

`create_unresolved_review_draft` prepares an explicit Site/period review shell when
owner policy values are still open. It writes an immutable `DRAFT` configuration
revision with no Compensation rates or Employee links; unresolved formula, tariff,
tax, BPJS and rounding values remain blank or `UNRESOLVED`. Setup Payroll exposes the
read-only tenant-scoped `GET /api/payroll/setup/review-drafts?period=YYYY-MM` register
for review in its Site & Periode panel. The endpoint is Admin-only, requires
`view_payroll`, and returns the latest revision per Site for the selected period.
The projection omits source fingerprints, rate values and employee identity; draft
creation remains a service operation. Neither path can calculate Payroll.

Tujuh tarif mempunyai pilihan aktif/nonaktif dan unit. BASE/FIX_OT/tunjangan jabatan
tetap MONTHLY; allowance lain dapat menyatakan unit ketika aktif. Nonaktif tidak
membuat compensation line, sementara null pada source tetap null. Duplikasi employee dalam satu versi, link employee/tenant/Site/interval/source salah, nominal negatif, configuration
stale dan pencabutan sumber mandatory ditolak. Sumber actual Overtime/unpaid
classification mengikuti owner approved time; total workbook hanya reference.
Statutory tidak dapat dinonaktifkan secara global sebagai jalan pintas.

BPJS JKK/JKM/JHT/JP/Kesehatan memisahkan share perusahaan/employee, wage basis,
floor/cap, risk dan source rule. Missing, explicit zero, no-cap dan nominal cap
berbeda. Parameter ini masih draft, bukan validasi applicability/member program atau
perhitungan iuran. PPh21 menyimpan metode/ref/masa; Employee Finance/PTKP/YTD dan
treatment tiap komponen tetap wajib diverifikasi oleh integration berikutnya.

Untuk policy draft PMR Bitung Mei 2026, divisor Project Schedule 21 hanya dipakai
sesuai workbook sebagai divisor Corp Rate/absence/regular OT. Jangan menurunkannya
menjadi jadwal kerja atau dasar upah harian Employee. PP 36/2021 Pasal 17 (dengan
perubahan yang berlaku) menetapkan konversi upah bulanan ke upah sehari sebesar
1/25 untuk sistem kerja enam hari atau 1/21 untuk lima hari, hanya bila upah memang
ditetapkan harian. Daily benefit PMR tetap belum berstatus disahkan karena basis
hak/kategori pekerja dan kalender kerjanya belum dibuktikan; pola allowance Daily
Papertech dalam workbook tidak berlaku otomatis untuk PMR.

Metadata pembulatan `HALF_UP_IDR` pada draft ini adalah rekomendasi kebijakan
perusahaan untuk hasil non-statutory: simpan presisi selama langkah antara dan
bulatkan sekali pada nilai akhir yang ditampilkan/dibayar. Ini bukan aturan
pembulatan umum yang ditetapkan sumber hukum untuk seluruh payroll. Komponen
statutory seperti PPh21 tetap mengikuti aturan hitung dan pemotongan pajak yang
berlaku.

Untuk pegawai tetap, PMK 168/2023 mengatur pemotongan PPh21 bulanan dengan TER dan
penghitungan masa pajak terakhir secara tahunan sesuai ketentuannya. Metode ekonomi
`GROSS`/`NET`/`GROSS_UP` menentukan siapa menanggung beban pajak dan tidak dapat
disimpulkan dari TER; perlu kontrak/kebijakan yang berlaku. Maka draft Mei menyimpan
referensi hukum namun mempertahankan `tax_method=UNRESOLVED`. Tarif BPJS draft hanya
diisi untuk parameter yang memiliki dasar program umum; JKK mengikuti kelas risiko,
JKM perlu memastikan status kepesertaan/JKP yang mengubah besaran terkait, dan
semua dasar upah tetap perlu dicocokkan dengan kepesertaan serta komponen upah
setiap pekerja. Lihat evidence bertanggal untuk tarif dan daftar rujukan yang
digunakan.

User menetapkan target **2026-09 = 16 Agustus–15 September 2026**, dan pada 5 Oktober
menetapkan tarif Lookup kosong nonaktif untuk periode itu. Private extractor dapat
menyimpan keputusan scoped memakai `--setup-period 2026-09 --inactive-blank-components`;
keputusan tidak digeneralisasi ke periode lain. Lookup!F38:G41/H39/M38:M41 menjadi
source tarif September dan divisor 21. Tanggal bayar terjadwal 30 September mengikuti
POL-01; actual settlement dan tax recognition terpisah. Februari tanpa tanggal 30
tetap unresolved. Register dan roadmap berbeda tentang weekend/holiday adjustment;
checkpoint ini tidak memutuskan policy itu atau menggeser tanggal otomatis.

Pengguna mendelegasikan pilihan metode pajak dan pembulatan kepada rekomendasi
berbasis sumber pada 5 Oktober. Untuk draft **2026-09** dipilih `GROSS`: pada
Masterdata!AU7/AV7/AW7, PPh21 masuk potongan sebelum salary net. Ini inferensi metode
dari formula, bukan pembuktian kontrak semua employee atau penggunaan nominal pajak
historis. Pengertian Gross diperiksa pada [panduan resmi Talenta](https://help-center.talenta.co/hc/en-us/articles/11159908928793-How-to-Manage-Employee-Payroll-Information-Employee-Payroll-Info);
referensi aturan review [PMK 168/2023](https://jdih.kemenkeu.go.id/dok/pmk-168-tahun-2023)
tetap memerlukan validasi subject/PTKP/TER/YTD dan applicability periode ini.

Untuk hasil akhir setiap earning non-statutory direkomendasikan `HALF_UP_IDR`;
presisi perhitungan antara dipertahankan, pembulatan statutory terpisah. Lookup,
Masterdata dan REPORT tidak memakai fungsi ROUND/TRUNC/INT; format finansial
Masterdata menampilkan nol desimal. Format tampilan bukan bukti kebijakan pembulatan
perhitungan. Half-up adalah rekomendasi eksplisit, selaras dengan perilaku pembulatan
nearest integer [Excel ROUND](https://support.microsoft.com/en-us/excel/functions/round-function),
bukan klaim formula Excel telah membulatkan nilai tersimpan. Ini metadata konfigurasi,
belum implementasi formula production. Extractor menyimpan pilihan dan jejaknya
melalui `--tax-method GROSS --rounding HALF_UP_IDR --tax-rule-reference ...
--recommendation-reference ...`; berlaku hanya pada period yang ditentukan. Saved
settings selalu mengalahkan rekomendasi default. Other periods tetap unresolved.

Approval foundation tetap prerequisite. Installer explicit
`scripts/payroll/install_employee_setup.py --database <target> --backup <path-baru>`
melakukan backup/rehearsal tanpa mutation target secara default; `--apply` hanya
untuk target yang telah diotorisasi. Upgrade Compensation memperluas CHECK record
type melalui rebuild transactional yang mempertahankan seluruh ID/data/material
approved; trigger dan FK diverifikasi. Setup menambah tabel link employee, tanpa
backfill atau penghapusan link Position lama. SQL versi lama tetap disimpan.
`resolve(..., rate_scope="EMPLOYEE")` menolak fallback gaji pokok ke tarif Position;
mode legacy tetap tersedia bagi consumer terdahulu, bukan dipakai Setup individual. Tidak ada migration atau feature activation pada startup/GET.
Direktori sumber dibaca dari environment `PAYROLL_SETUP_SOURCE_DIR`; default lokal
adalah `instance/private/payroll-setup`. Pada VPS gunakan direktori privat di volume
persistent, terpisah dari Git dan image, dengan file terikat tenant/Site. Schema dan
`PAYROLL_COMPENSATION_ENABLED` dipasang/diaktifkan eksplisit setelah backup dan
rehearsal; upgrade employee baru ini belum diterapkan ke VPS; deployment aplikasi sendiri tidak memasang schema. Browser draft terdahulu tidak dimigrasikan
otomatis sebagai master; reload sekarang membaca konfigurasi server.
Endpoint `/api/payroll/design-preview` dan service draft terdahulu tetap tersedia
untuk compatibility/tests, tetapi halaman Setup tidak memanggilnya.

Labels/hints rata kiri mengikuti panel, input, theme dan responsive Project Workspace.
Verification: [PT. PRIMA MAKMUR BITUNG setup evidence](../07-EVIDENCE/payroll-pmr-bitung-setup-2026-10-04.md).

## Payroll Management entry and existing flow

Global Payroll defaults to **Mulai di sini**. Its parent tabs are **Setup Payroll → Sumber Data → Records Existing → Pengaturan Existing** after the guide;
existing `payroll_tab` IDs/deep links remain supported. Guide actions open the
corresponding tab. Sumber Data reads the canonical readiness diagnostic and source
links; it is not a GMI calculation/activation action.

Di dalam tab Setup Payroll hanya ada dua subtab: **Policy** dan **Review & Riwayat**.
Kontrol radio **SCOPE — Project / Employee** berada satu baris dengan navigasi
subtab, di atas kartu Policy Payroll. Scope Project menampilkan dua panel pada
subtab Policy: **Policy Payroll** dan **Komponen Gaji Project**. Panel komponen
menambah baris per Jabatan aktif dengan `BASE` bulanan wajib, serta FIX OT,
Tunjangan Jabatan, Tunjangan Harian, Tunjangan Shift, Transport, dan Lain-lain
sebagai input opsional. Tanggal berlaku mengikuti periode dan skema cutoff Site
terpilih. Setiap baris disimpan atau direvisi sebagai Compensation
`SITE_POSITION_RATE` berstatus `DRAFT`, dengan alasan, request key idempotent,
dan pemeriksaan revisi stale. Tarif approved dibaca tanpa ditimpa oleh form ini.
`GET /api/payroll/compensation/project-rates` adalah read model tenant/Site/periode
yang memakai guard Payroll; writer tetap endpoint Compensation existing.
Feature gate `PAYROLL_COMPENSATION_ENABLED` dan migrasi Compensation harus tersedia
untuk menyimpan draft. Form Policy yang sama tetap terlihat pada kedua scope.
Opsi Employee menambahkan pemilih Employee dari
Assignment bertanggal dan menampilkan panel rekap Attendance setelah satu Employee
dipilih. Scope Project menyimpan revisi untuk Site + periode; scope Employee
menyimpan revisi DRAFT terpisah untuk Site + Employee + periode. Tabel
`payroll_setup_employee_policy_revisions` menjaga versi Employee
secara immutable dan hanya menerima Assignment yang mencakup periode efektif pada
Site terpilih. Kedua scope memakai validasi field yang sama; Employee scope tidak
membuat atau mengubah rate Compensation. Jika Project belum dipilih, opsi Employee
dinonaktifkan. Rekap Attendance tetap baca saja dan draft policy belum mengotorisasi
perhitungan Payroll. Tarif Project adalah default per Jabatan dalam kontrak
Compensation; resolver standar mendahulukan rate Employee approved dan menggunakan
rate Site/Position approved saat rate Employee tidak tersedia. Mode resolver
`rate_scope='EMPLOYEE'` tetap meminta rate individual secara eksplisit. Draft
Project dan metadata komponen `PROPOSED` belum memenuhi gate approval/engine GMI.

Panel **Profil & Generate Payroll Existing (form komponen gaji)** berada di Setup Payroll pada subtab
Policy dan aktif untuk kedua scope:
1. **Scope Project (Fallback Default)**: Panel ini berfungsi sebagai fallback default Project. Gaji pokok
   ditetapkan per Jabatan aktif (dynamic rows mirip setup shift pada roster) dengan dropdown pemilihan Jabatan
   dan input base salary wajib, serta komponen penghasilan opsional. Komponen skema, potongan keterlambatan/absen,
   BPJS, overtime rate, dan allowance/deduction bertindak sebagai acuan default personil Project. Input generate
   individual dinonaktifkan pada scope ini dan diarahkan ke scope Employee atau Records Existing.
2. **Scope Employee (Override Individual)**: Panel tampil setelah satu Employee dipilih. Gaji pokok
   menggunakan input individual `salaryBase` untuk karyawan tersebut. Status PTKP dan input khusus Generate
   periode ini (THR, tenure, tax override) aktif untuk eksekusi slip perorangan.

Panel ini memakai Employee dan periode dari pemilih Policy Payroll, tanpa pemilih
Employee kedua. Endpoint profile dan Generate existing tetap memakai canonical
Site, Employee, dan periode; penyimpanan profil tetap terpisah dari revisi
policy DRAFT. Penjelasan panel dibuka lewat tombol `!` di header. `Saved Profile`
menyimpan profil, `Load Saved` memuat ulang profil tersimpan, dan `Generate`
memakai profil yang sudah disimpan; perubahan profil yang belum disimpan tidak
dapat dipakai untuk Generate. Indikator `Log Saved` mengikuti record profil
yang benar-benar tersimpan (`updated_at`); tabel profil Existing belum memiliki
nomor versi. Tab Pengaturan Existing hanya memuat Skema Gaji & Cutoff default
tenant.

Untuk Employee tanpa revisi sendiri, API dan form memakai nilai revisi Project
terakhir pada Site + periode sebagai default, termasuk parameter BPJS dan treatment
komponen. Simpan pertama membuat snapshot override Employee; nilai Project tetap
utuh. Setelah override ada, revisi Project berikutnya tidak menimpa snapshot
Employee tersebut. Simpan pertama memeriksa versi Project yang sedang dilihat
operator dan menolak versi default yang sudah berubah (HTTP 409). Respons API
tetap membedakan `saved` (hanya revisi scope terpilih), `effective_scope`, dan
`project_default_version`; nomor versi Employee tidak dicampur dengan Project.
Baris status Save pada scope Employee hanya menampilkan draft Employee terakhir
(versi dan waktu simpan), atau **Belum ada draft Employee** bila belum pernah
disimpan. Versi draft Project tidak ditampilkan sebagai riwayat simpan Employee.
Jika pembacaan Employee sementara gagal karena storage Employee tidak tersedia,
panel Attendance tetap tampil dan form bersama menampilkan nilai Project sebagai
referensi. Save dinonaktifkan sampai pembacaan Employee berhasil; tombol
**Load saved** pada form mengulangi pembacaan tanpa perlu mengganti scope.

Daftar Employee memakai read model `GET /api/payroll/project-employees`, yang
memeriksa tenant, canonical `site_id`, Assignment ACTIVE/ENDED, dan rentang Payroll
hasil cutoff Site. Attendance memakai `GET /api/attendance/employee-summary` dengan
Employee, Site, dan tanggal efektif yang sama. Endpoint itu read-only dan memerlukan
hak lihat Payroll serta Attendance. Ringkasan roster, check-in, dan Attendance
final tetap dibedakan; angka observasi tidak menjadi input atau otorisasi Payroll.
Perubahan periode membatalkan/mengganti pembacaan sebelumnya, dan respons lambat
atau gagal tidak boleh mempertahankan ringkasan Employee lama. Tahap pengisian rate
Pada checkpoint ini form manual rate Employee masih target V8-04; implementasi lokal 2 November dijelaskan di bagian awal dokumen.

The shared Project filter remains visible above every parent tab. `site_id` survives
tab changes, reload and contextual Project Workspace entry links. Changing Project
reloads the page with that scope and clears earlier profile/detail/result state.
Sumber Data has no independent Site dropdown; its hidden `site_id` comes from the
server-selected Project and overrides obsolete `gmi_site_id` URL values. Records
Load/CSV and detail/update/approve use the same selected snapshot `payroll.site_id`;
a legacy `branch_id` number alone cannot qualify a record for that Project.
The five parent tabs retain this selected Site. The guide uses Site-neutral steps;
Setup shows the selected Site name and only its bound private source. A missing
source is reported inside Setup and cannot borrow another Site's rates. The
read-only **Riwayat draft policy per Project & Periode** register filters by canonical `site_id`
when a Site is selected, while **Semua Project** can review the tenant register.
Its initial period follows an explicit `review_period` URL value or the latest
saved draft for that Site/tenant; manual period changes survive Project switching.
Sumber Data, Records, and existing Employee/Profile actions keep their validated
Site scope. The tenant cutoff panel is explicitly labelled as a shared default.
Policy in Setup is the editor for an immutable `DRAFT` configuration revision for
the selected `MID_MONTH` Site and explicit 16–15 period. The selected Site and
period are already shown in the shared filter/context, so the editor does not repeat
the Site name or effective date range. Its policy fields use a four-column desktop
grid, then two columns at tablet width and one on mobile.
`GET/POST /api/payroll/setup/policy?site_id=...` use the existing Setup
configuration revision owner, optimistic version, idempotency key and
tenant/Project permission guard. The form is available even when the private
employee-rate source is absent. It records Project Schedule separately
from Employee Schedule, Corp Rate/Daily/external-overtime treatment and evidence
status, scheduled pay date, tax/BPJS period, rounding, absence, statutory
references, BPJS program parameters and per-component treatment/source.
Values start `UNRESOLVED`; status controls are not exposed in the current form.
Existing `USER_CONFIRMED` revisions still require a stored source reference.
The operator enters a distinct reason for each draft revision and may enter
an evidence reference. The policy form loads the latest saved revision when opened and
offers **Load saved** to reload it on demand; unsaved edits require
confirmation before they are discarded. Saving does not write Compensation rates
or approve a Payroll run.
The Corp Rate, Daily, external overtime, rounding, absence and tax-method
controls render as fallback notes. Their **Open ON/OFF** controls open or close the project-specific
override editor; OFF restores the supported fallback value. The controls reuse
the existing enumerated policy values and Save/Load payload. A free-form Corp
Rate or absence formula is not accepted by the current policy API. This display
does not activate production policy or approve a Payroll run.
Existing employee rate links and component/BPJS review state are carried to the
next revision; employee-rate Setup edits in turn retain the Project policy.
Formula/tariff confirmation and engine cutover remain separate decisions.

`GET /api/payroll/project-employees?site_id=...&period=YYYY-MM` projects the canonical
Employee cohort from tenant-matched ACTIVE/ENDED Assignment overlapping the existing
earning period. Current Employee Site/status does not replace historical membership.
Profile GET/POST validates that cohort; profiles retain Employee ownership. The
Existing profile is one mutable row per Employee rather than a Site/period version.
The UI now states that scope explicitly and separates Generate-only THR/PPh21
overrides from saved profile fields. Profile Save rejects zero salary, nonfinite
amounts, invalid/negative component values, and unsupported PTKP codes; the
UI offers the already supported TK2/TK3 codes. Policy Save exposes a required
operator reason and optional evidence reference, both stored on draft revisions.
Scoped
fallback to the latest Payroll input only reads snapshots with that same canonical
Site; current Employee placement and legacy Branch numbers cannot widen it. Scoped
Generate rechecks dated Assignment against the canonical source period, rejects
mixed-Site scope or a conflicting existing snapshot, and stores the validated Site
with the existing approved/locked Timesheet/Overtime result. It does not create a
second per-Site run grain. Project/tenant/permission validation runs on the server.

With **Semua Project**, diagnostics and existing Records/Profile retain the global
entry behavior; Setup Payroll asks the operator to select one Project. Existing calendar
and cutoff settings remain tenant-wide and are explicitly labelled **Default Tenant**.
For project-scoped employee cohorts, Payroll resolves earning-period boundaries from
the selected canonical Site's `payroll_cutoff_scheme`; an unscoped resolver uses the
tenant default. Tenant cutoff time, review window, and calendar settings remain
tenant-wide. Saving cutoff returns to the same Project and Setup tab. Per-Project GMI server
configuration is now an explicitly installed draft above. Project Workspace can later reuse this
contract through the same `site_id` entry point; it does not own a second location.
Unscoped browser drafts from the earlier UI remain in their original storage keys;
they are not automatically assigned to an arbitrary Project.

Work Plan Review/bulk approval, legacy work-plan comparator and manual overtime
hours/multiplier/override controls were removed from this page. Their backend
retirement guards, historical snapshots, export audit columns and compatibility
contracts remain. Existing profile Overtime Rate remains an upstream Overtime
input; Payroll consumes approved locked amounts and cannot override them here.

Pengaturan Existing retains the current tenant calendar/cutoff. Setup Payroll's
Employee-only existing profile remains an active input to the existing engine, separate from the
proposed simultaneous GMI calendars and effective-dated Compensation foundation.
`Saved Profile` menulis profil melalui endpoint profile. Tombol `Generate`
mengirim request Generate tersendiri setelah profil tersimpan dan input profil
tidak berubah. Kegagalan simpan tidak mengirim Generate; kegagalan Generate
tidak menghapus profil tersimpan. Endpoint Generate tetap mempertahankan sinkronisasi
profil compatibility miliknya untuk consumer API lama. Permission/tenant/source
guards tetap server-side. Optional THR/tax period overrides tetap pada form
Generate; filter Records tidak menentukan Employee atau periodenya.

Changing Employee clears prior values/period overrides; stale profile responses
cannot overwrite the latest selection. Missing profiles start empty; failed loads
disable writes until retry succeeds. Explicit zero late/absence rates survive
profile serialization, partial updates, Generate and latest-input projection.

Records filters are shared by Load and **Export CSV**, including workforce scope.
Changing a filter invalidates displayed rows/KPIs and obsolete requests. CSV keeps
existing columns for historical consumers; string formula prefixes are escaped.
Employee/Site text is escaped in the rendered table. Historical and approved rows
disable adjustment/approval in the UI as required by their API contracts. Feedback
is visible outside the parent panels and inside the open Detail modal; optional
feedback nodes cannot turn successful persistence into a fake failure. The KPI counts slips with extra components,
not verified/completed slips. Guide, filters and KPI surfaces follow Project
Workspace theme and responsive layout.

Owner accepted the draft simulation shape/flow on 4 October 2026; operational
operator/policy acceptance remains separate. Server GMI template versions, run/review and
actual formula activation remain pending in the
[single roadmap](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md).
See [workspace audit evidence](../07-EVIDENCE/payroll-management-flow-audit-2026-10-04.md)
for verification and limits.

## Payroll access dan adjustment contract

API Payroll menggunakan tenant context untuk aktor non-Owner, Employee resource
scope dan Client/Site scope. Platform Owner mengikuti existing owner permissions.
Read memakai `view_payroll`; generate/profile write/adjustment memakai
`manage_payroll`; approval memakai `approve_requests`. Manage tidak mengimplikasikan
approve; role grant harus explicit. UI mengikuti permission yang sama, dan approved
record read-only. Retired Work Plan Review tetap ditolak, tidak menjadi writer kedua.

Engine result baru menyimpan server-owned calculation inputs dalam breakdown JSON.
Adjustment mengganti total allowance/deduction periode lalu menjalankan full engine
dari stored inputs, memvalidasi official source locks/revisions, dan menyimpan semua
component projections/net secara atomik pada draft. Adjustment tidak mengubah
recurring Employee Payroll Profile. Approved snapshot tidak dapat diubah. Draft
historical tanpa input snapshot harus diregenerate melalui canonical flow sebelum
adjustment; current mutable profile tidak dipakai sebagai silent reconstruction.

Ini consistency fix pada formula existing, bukan implementasi formula statutory/GMI
baru atau effective-dated compensation master. Final tax/BPJS policy tetap gate roadmap.

## Mobile payslip publication contract

Employee web (`/api/payroll/my` dan personal dashboard payload) kini menggunakan
publication facts yang sama melalui persisted Employee/account identity dan tenant.
Contact email tidak memberi authority membaca payroll; draft tidak ditampilkan.

For the accelerated Android A9 scope, a Payroll record is published to its owning
Employee only when all of these existing facts are true: `status = approved`,
`approved_at` is present, and `official_calculation_source =
approved_timesheet_and_overtime`. This definition adds no Payroll calculation or state
transition. Drafts, legacy-source records, and records belonging to another Employee or
tenant are unavailable. The Mobile API returns a sanitized in-app projection through an
opaque reference, audits detail access, and does not provide a public-storage download.

Assignment Phase E meneruskan exact Employee ID yang sudah dipilih ke resolver
authority Payroll. Final authority lookup tetap menggunakan approved/locked
Timesheet milik `employee_id` tersebut dan locked Overtime period; email hanya input
profil/pay-cycle compatibility, bukan penghubung Assignment atau sumber perhitungan.

Duty Coverage Compensation Phase 4 selesai lokal. Timesheet snapshot sekarang
membedakan paid Leave dan `unpaid_leave` melalui `request_kind`: paid Leave tidak
menjadi absence deduction dan dihitung sebagai paid attendance day, sedangkan unpaid
Leave tetap deductible. Rekonsiliasi dua skema membuktikan SO asal 19/20 dan SO
pengganti tetap memperoleh base salary normal plus satu approved coverage Overtime.
Payload Payroll tidak dapat mengganti rate atau amount canonical; reopen membuat
authority draft stale, relock menghasilkan authority version baru, dan Payroll yang
sudah approved tidak ditulis ulang.

Phase 5 tidak mengubah authority atau formula Payroll. Overtime workspace kini
menampilkan source dan formula amount coverage dari calculation snapshot, membedakan
SO asal dengan SO pengganti, serta menyediakan history dan export evidence
tenant-safe. Payroll tetap hanya mengonsumsi approved Overtime dalam period locked;
operator tidak dapat mengubah rate atau amount melalui UI coverage.

Phase 6 local regression kembali membuktikan chain Attendance → Timesheet →
Overtime → Payroll, dua skema reconciliation, approved-record immutability, stale
reopen, locked period, retry tanpa duplicate amount, backup/restore, dan recovery.
Seluruh data uji disposable/sintetis; belum ada policy target atau Payroll nyata yang
diubah. Production cutover tetap memerlukan owner dan sign-off terpisah.

Audit bisnis Payroll untuk Duty Coverage secara eksplisit ditunda sampai Attendance
berjalan, stabil, dan final. Penundaan ini tidak memblokir UAT roster/Attendance yang
membuktikan employee dengan baseline 22 scheduled day dapat memiliki 23 actual work
day setelah satu completed coverage duty. Sebelum Payroll cutover, owner Payroll
masih harus membekukan pilihan `FULL_SHIFT_OVERTIME` versus exact daily salary,
klasifikasi sakit/izin/no-show dan potongannya, rate/multiplier/rounding/pajak/
tunjangan, pencegahan double counting, serta correction cycle setelah Payroll draft
atau approved. Daftar PR authoritative berada pada
[Duty Coverage Compensation Roadmap](../06-EXECUTION/active-roadmaps/duty-coverage-compensation.md#deferred-pr--audit-dan-keputusan-payroll).

## GMI readiness diagnostic contract (Batch 2 local)

`GET /api/payroll/readiness` memerlukan exact Employee ID, explicit period_start /
period_end dan run_type. `services/payroll_readiness.py` membaca canonical sources
pada query-only read transaction; tidak menjalankan ensure schema, calculation,
profile write atau migration. Existing Payroll role/module/tier/view_payroll guards,
exact Employee tenant dan seluruh dated Assignment Client/Site slices berlaku.

Response berisi READY/WARNING/BLOCKED per source dan per CALCULATION/PAYMENT,
reason_code, owner/workspace link sesuai permission, source record references,
source_revision serta evaluated_at. Bank hanya gate PAYMENT. Attendance harus
sesuai seluruh hari/versi Timesheet approved locked; Overtime memerlukan explicit
period lock sekalipun nihil. Historical employment menggunakan dated episode,
bukan current active flag. Nominal dan identitas sensitif tidak dikembalikan.

`services/payroll_components.py` menyimpan 27 proposed component mappings berlokator
Masterdata dan policy references. Treatment unknown tetap None; validation tidak
memberikan business approval. Tidak ada formula/rate GMI yang diaktifkan.

Readiness saat ini **DIAGNOSTIC_ONLY**, can_calculate_real_gmi=false dan tidak
menjadi approval token atau gate baru pada existing payroll generation. Policy
freeze/critical deduction authority masih BLOCKED. Source hash bukan persistent
snapshot; runtime revalidation dalam GMI calculation/approval transaction,
accepted effective compensation dan statutory run-specific eligibility masih
menunggu gate roadmap. UI readiness G1 sudah tersedia lokal. Tidak ada owner/writer domain kedua.

Decision packets, unresolved owner decisions dan final exit criteria ada pada
[decision log terbaru](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#owner-direction-decisions--pol-01pol-11-2026-09-27).
Owner telah menerima skema cutoff 16–15 (contoh September dibayar 30 September),
skema kalender (September dibayar 10 Oktober), pemisahan earning/payment/tax period,
serta arah rate effective-dated Site + Position dengan approved Employee exception.
**Koreksi owner 5 Oktober 2026:** arah Position baseline tersebut dipertahankan sebagai
kontrak compatibility lama; Setup baru memakai penghasilan per employee. Individual
rate tidak memerlukan baseline gaji jabatan. Position hanya konteks penempatan dan
tunjangan bila applicable; resolver scope `EMPLOYEE` menolak fallback ke baseline
Position untuk gaji pokok. Riwayat approved lama tidak diubah.
Detail yang masih memerlukan pengesahan berada pada
[operator answer sheet](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#batch-3--operator-answer-sheet-and-implementation-boundary).
Arah policy telah diterima; ini belum formula freeze atau aktivasi production.
Precedence dan approver selanjutnya ditetapkan melalui
[finalisasi POL-02](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#finalisasi-pol-02--precedence-dan-approver):
approved Employee exception per komponen mengungguli approved Site + Position
baseline yang sesuai; konflik satu tingkat diblokir. Pembuat memakai manage_payroll;
approver HR/Payroll yang ditunjuk tenant memakai approve_requests dengan scope
dan pemisahan aktor, tanpa self-approval. Kontrol compensation telah diimplementasikan
lokal pada foundation Batch 2; ini tidak mengubah existing Payroll run approval.
Hari kalender eligible dan manual override dengan approval telah diterima sebagai
arah. Detail denominator/rounding dan kontrak override saat baseline hilang masih
terbuka; nama akun approver belum ditetapkan.
Target input/output, source manifest, adapter commands, atomic domain/routing
transition, idempotency dan acceptance plan dijelaskan pada
[kontrak resolver dan adapter P1](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#kontrak-resolver-dan-adapter-approval-pol-02--p1).
Integration harus mempertahankan prerequisite `approval.routine.decide` existing
dan menolak `routed=false/legacy_current` untuk compensation, tanpa grant otomatis.
Kontrak ini menjadi dasar implementation checkpoint Batch 2 di bawah.
Rancangan persistence berada pada
[schema/versioning/idempotency P1](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#desain-schema-versioning-dan-idempotency-pol-02--p1):
7 tabel domain compensation, immutable material version terpisah dari workflow
revision, explicit supersession dan transaction-scoped durable command receipts.
Schema tersebut kini memiliki additive migration dan disposable rehearsal; belum
diterapkan pada operational DB dan tidak melakukan backfill approved salary.
Verification foundation ada pada [Batch 2 completion](../07-EVIDENCE/payroll-gmi-batch2-completion-2026-09-26.md).


## Compensation foundation — Batch 2 implemented locally

Current implementation: `services/payroll_compensation.py`,
`services/approval_routing/compensation.py` dan additive migration
`migrations/20260926_payroll_compensation_batch2.sql`. Kontrak desain di atas kini
mempunyai implementasi backend default-off; belum aktivasi kebijakan/data nyata.
Compensation tetap Payroll-owned; 7 tabel menyimpan records, material revisions,
lines, contributors, supersession, commands dan audit events. Routing tetap owner
task/step/assignment; adapter tidak membuat approval engine kedua.

`PAYROLL_COMPENSATION_ENABLED` default 0. API `/api/payroll/compensation` GET/POST,
`/<revision_id>` GET dan `/<revision_id>/<action>` POST mendukung revise, cancel,
submit, approve, reject. Mutation memerlukan Idempotency-Key; expected_domain_revision
untuk existing record dan expected_routing_revision untuk decision. Tenant/module/
tier, view_payroll/manage_payroll/approve_requests dan routine routing gate berlaku.
Detail authorized memakai no-store; GET tidak memasang schema. Missing schema 503.

Explicit `install_schema` hanya untuk migration target yang diotorisasi, bukan
request handler/startup auto-migration. Existing current payroll profile tidak
menjadi approved compensation backfill. Commands memakai BEGIN IMMEDIATE, immutable
material hash, CAS state revision, replay receipt serta atomic domain/routing audit.
Approver tidak boleh creator/editor/submitter/beneficiary; assignment dan policy
harus tetap valid. Legacy routing fallback dan implicit takeover tidak dipakai.

Resolver memvalidasi dated Employee/Assignment/Position dan employment episode,
baseline/exception/supersession per komponen serta approval provenance; hasil berupa
source rates dan diagnostic issues, bukan net pay. Readiness mengambil sanitized
source fingerprint atau schema-required blocker. `positions.is_active` adalah
status Position canonical. API catalogue tetap PROPOSED: request tidak dapat
menyetujui policy atau menyuntikkan metadata approval. IDR MONTHLY positive-rate
synthetic cases membuktikan foundation; unsupported treatment tetap diblokir.

Evidence dan batas verification: [Batch 2 completion](../07-EVIDENCE/payroll-gmi-batch2-completion-2026-09-26.md).
UI Matrix diagnostik G1 sudah tersedia pada Batch 3; compensation authoring dan
G2 calculation/run projections belum tercakup. API tests bukan browser UAT.
Cutover existing generation, prorata/fallback, statutory metadata dan real component
selection tetap menunggu gate. Tidak ada live DB mutation atau deployment.

## GMI readiness Matrix projection

Payroll workspace includes a read-only Matrix backed by
`GET /api/payroll/readiness/matrix`. It reuses `PayrollReadinessService` under the
existing Payroll permission/module/tier and tenant guards, with query-only reads.
It accepts explicit earning dates/run type, name/ID search, canonical Site/Position from dated Assignment and a
bounded cursor. Site is resolved through dated Assignment; cross-scope slices are
not exposed as a partial Employee result. At most 25 candidates are evaluated per
page; the status selector filters that page, not the entire tenant.

Simple view shows source statuses; Detailed exposes reasons, policy/source revision
and permission-filtered workspace links. Work Time links preserve period dates; Employee/Finance links select the canonical
Employee detail and owning tab. Work Time consumes Employee and period filters server-side before its list limit.
Assignment consumes Employee plus an explicit date range, preserving them through
pagination/reload. G2 calculation/run/variance projections remain pending.
Input changes clear prior results, reload restores URL filters, and errors offer
retry without showing stale readiness. Diagnostic results never authorize GMI
calculation or rate approval. No new persistence owner or schema is introduced.

Independent synthetic formula examples live under `scripts/payroll/` and are never
imported by the production calculation engine. They are reference arithmetic, not
workbook reconciliation or accepted statutory policy. Operator questions and formula
freeze gates remain in the existing active GMI roadmap.


### G1 contextual navigation and stored results

Payroll parent tabs separate Readiness, Records and Setup; URL preserves the selected
tab, and keyboard arrows/Home/End navigate tabs. Create/profile/cutoff controls belong
to Setup; record filters stay with Records. No backend action or permission is added.

Matrix responses include a separate `snapshots` projection for REGULAR queries only:
up to ten existing Payroll rows with exact Employee and earning interval, respecting
Employee tenant and stored Client/Site scope. Gross/net are persisted values, never
recalculated from current profile. Snapshot identity/status/source/engine are shown
read-only. Empty or non-REGULAR queries do not synthesize a result. This is not a new
GMI run, component engine or statutory certification; the original per-Employee
readiness response remains free of monetary amounts.


Setup Payroll Policy supports Site cutoff `MONTH_END` (first through last day) and `MID_MONTH` (16th of the prior month through 15th). Policy draft dates and Employee Assignment eligibility follow the selected Site period. Drafts remain separate from Payroll Generate authorization.
