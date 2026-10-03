---
title: Payroll enterprise and GMI workbook foundation review 2026-09-26
document_type: evidence
status: HISTORICAL
module: payroll
owner: payroll
last_verified: 2026-09-26
verified_against_commit: 2d27af4
supersedes: []
code_references:
  - app.py
  - payroll_engine.py
  - templates/dashboard/admin_payroll.html
  - services/mobile_payroll.py
  - tests/test_payroll_source_ds5.py
  - tests/test_payroll_cycle_cutoff_settings.py
  - tests/test_attendance_payroll_integration.py
  - tests/test_attendance_payroll_playwright_e2e.py
---

# Payroll: audit flow, penempatan, data, dan kelengkapan enterprise

Pembaruan brainstorming berbasis workbook GMI tersedia pada [Payroll Foundation Audit — GMI](#payroll-foundation-audit--gmi). Bagian awal mempertahankan evidence audit aplikasi sebelumnya; addendum membedakan bukti workbook, interpretasi, dan keputusan yang masih terbuka.

## Kesimpulan dan batas bukti

Tindak lanjut aktif: [peta enam tahap pada Real GMI Payroll](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#mulai-di-sini--peta-pemasangan-payroll-gmi).
Untuk mengikuti pemasangan, mulai di sana. Status/line references dalam isi audit
ini menggambarkan checkpoint awal; status temuan terbaru mengikuti roadmap dan
evidence tindak lanjut yang dirujuk, bukan seluruh temuan dibuka ulang.
Roadmap memuat 15 fase / 5 batch dan gate policy/formula/Matrix/reconciliation;
hasil implementasi Batch 1 tersedia pada [Batch 1 local evidence](payroll-gmi-batch1-2026-09-26.md).
F01/F02/F03/F06 ditutup lokal di follow-up tersebut. Laporan ini tetap baseline evidence,
bukan checklist eksekusi atau bukti bahwa findings telah diperbaiki.

Payroll memiliki fondasi perhitungan berbasis sumber waktu resmi, tetapi belum lengkap sebagai operasi penggajian enterprise dari persiapan sampai pembayaran dan rekonsiliasi. Ditemukan defect kontrol akses dan integritas perhitungan yang perlu didahulukan sebelum penambahan fitur atau perapian tampilan.

Audit aplikasi awal memakai checkout `2d27af4`, berstatus detached HEAD dan bersih pada awal pemeriksaan. Tidak ada perubahan kode aplikasi, konfigurasi produksi, database operasional, branch, push, atau deployment. Penulisan terbatas pada artefak audit dan lingkungan uji lokal disposable. Audit awal tidak memeriksa data karyawan nyata. Addendum berikutnya membaca workbook payroll perusahaan yang secara eksplisit diberikan user, tanpa menyalin identitas, rekening, atau nominal individual ke laporan.

Istilah enterprise di sini adalah benchmark kapabilitas dan kontrol operasional, bukan sertifikasi tunggal. Oracle dipakai sebagai referensi pemisahan proses, bukan untuk menyalin aturan payroll AS. Ketentuan lokal dibaca dari DJP, BPJS Ketenagakerjaan, dan Kemnaker. Pemilihan kebijakan perusahaan dan validasi pajak target tetap memerlukan owner Payroll.

Status temuan:

- **Confirmed / runtime**: direproduksi dengan fixture sintetis, route terisolasi, engine, atau browser sebagaimana dinyatakan.
- **Confirmed / source**: terlihat langsung dalam caller, route, service, schema; bukan klaim seluruh interaksi browser telah diuji.
- **Gap enterprise**: kemampuan belum ditemukan pada jalur Payroll yang diperiksa; bukan otomatis bug bisnis.
- **Perlu keputusan**: pilihan kebijakan/produk belum dibekukan; tidak boleh diimplementasikan diam-diam.

Tidak ada temuan dalam laporan ini yang sudah diperbaiki.

## Fondasi yang perlu dipertahankan

1. Attendance events → calculations → Timesheet approved/locked → Overtime approved/locked → Payroll tetap canonical sesuai ADR-005.
2. Generate menolak periode sebelum cutoff, Timesheet yang belum memenuhi syarat, dan Overtime period yang belum locked. Approval memeriksa ulang versi sumber yang masih aktif.
3. Input manual Overtime pada Generate ditolak; amount final berasal dari authority upstream. Jangan memperbaiki UX dengan membuka override terhadap sumber ini.
4. Approved Payroll diblokir untuk regenerate melalui flow publik; source snapshot dan breakdown tersedia.
5. Paid Leave dan unpaid Leave sudah dibedakan pada authority; jangan membuat ulang perhitungan Attendance di Payroll.
6. Profil Payroll, rincian komponen, export, cutoff, audit events, dan payslip projection sudah ada. Temuannya menyangkut kelengkapan/kontraknya, bukan semua fitur belum dibuat.

## Temuan prioritas

### F01 — P0: tenant pemilik record tidak dijaga konsisten pada jalur Admin

**Confirmed / runtime route terisolasi.** `payroll_detail` hanya melakukan record-scope check untuk role Client. Admin memakai `_get_payroll_by_id` tanpa predicate tenant. Profile POST juga melakukan lookup email global dan tidak menguji tenant pemilik Employee untuk Admin.

Bukti: actor tenant sintetis 50999 membaca Payroll employee 50500 milik tenant 50100 dengan HTTP 200; Profile POST dari actor yang sama mengubah salary profile menjadi 1.234.567 dan nilai itu terbaca kembali dari DB. Session tenant disertakan; guard permission/scope route asli dipakai. Autentikasi actor dan entitlement aktif dimodelkan oleh fixture, bukan akses produksi.

Trace: request Admin → enterprise guard tanpa resource target → lookup global → payroll/profile → response/commit. Evidence: `app.py:9392`, `9733`, `30152`, `71682`, `71827`.

Rekomendasi: resolve Employee/record dengan tenant + canonical Employee ID, enforce resource scope pada setiap read/write/approve/export, negative test antar-tenant. Audit dampak produksi hanya dengan otorisasi terpisah; audit ini tidak membuktikan insiden.

### F02 — P0: izin lihat dapat mengubah dan menyetujui Payroll

**Confirmed / runtime route terisolasi.** `_require_permission` menerima salah satu permission dalam list (`any`). Generate, profile write, update memasukkan `view_payroll`; approve memasukkan `manage_payroll`, `approve_requests`, dan `view_payroll` sebagai alternatif.

Bukti: resolver izin fixture mengembalikan true hanya untuk `view_payroll`; route Approve mengembalikan HTTP 200 dan DB menjadi `approved`. Evidence: `app.py:13333`, `9122`, `9392`, `9785`, `9853`.

Rekomendasi: pisahkan view/manage/approve, dan tentukan pemisahan pembuat dengan pemeriksa. Mekanisme maker-checker/multilevel approval adalah keputusan produk; menutup write melalui view permission adalah defect langsung. Existing audit events tidak menggantikan authorization.

### F03 — P1: perubahan tunjangan tidak menghitung ulang pajak

**Confirmed / runtime engine.** Update adjustment hanya mengubah total allowance/deduction/net, memakai tax lama. Dengan skenario sintetis gaji 10 juta dan tambahan tunjangan 5 juta, tax tetap 325.000, sedangkan kalkulasi ulang engine yang sama menghasilkan 1.075.000. Ini pembuktian inkonsistensi internal, bukan angka pajak legal untuk pegawai nyata.

Trace: Detail → Save → POST update → `_update_payroll_adjustments` → `update_payroll_breakdown_adjustments` → snapshot/net tersimpan. Evidence: `app.py:71991`, `payroll_engine.py:302`.

Tambahan confirmed/source: adjustment periode juga memanggil upsert profil default, sementara Generate memakai component dictionaries, bukan semua scalar default adjustment. Rincian item lama dapat berbeda dari total hasil edit.

Rekomendasi: adjustment berkomponen, beralasan, mempunyai scope periode/recurring yang eksplisit, lalu recalculation lengkap dan validasi ulang sebelum approval; jangan otomatis menjadikan koreksi sekali bayar sebagai profil tetap.

### F04 — P1: form konfigurasi dan tombol Generate tidak memiliki kontrak yang jelas

**Confirmed / source; diperiksa dengan probe browser.** Save Profile membawa tax status, BPJS, allowance/deduction, scheme. Generate membawa salary/rate dan beberapa override periode; tidak membawa sebagian besar pengaturan tadi dan tidak otomatis menyimpan profil. Operator dapat mengedit field yang terlihat lalu Generate memakai profil lama.

Evidence: `templates/dashboard/admin_payroll.html:1254`, `1318`, `2127`; `app.py:70807`. Akibat: UI memperlihatkan satu konfigurasi, calculation membaca konfigurasi lain.

Rekomendasi: pisahkan master compensation/profile dari transaksi payroll run, tampilkan versi profil yang dipakai, dan beri alur jelas untuk perubahan yang belum disimpan.

### F05 — P1: pergantian Employee dapat membawa nilai Employee sebelumnya

**Confirmed / source; probe browser terhadap response profil kosong.** `applyPayrollProfile({})` langsung return tanpa reset. Salary/rate dengan nilai nol juga dilewati oleh truthiness checks; response asynchronous tidak diikat ke pilihan terakhir.

Evidence: `templates/dashboard/admin_payroll.html:1282`, `1305`, `2120`. Risiko: gaji/tax/allowance A masih terlihat ketika operator memilih B tanpa profil, atau response A terlambat menimpa B.

Rekomendasi: reset seluruh field pada change, disable submit selama loading, terapkan hasil hanya untuk Employee yang masih dipilih, dan perlakukan 0 sebagai nilai sah. Race asynchronous adalah risiko source yang belum direproduksi terpisah.

### F06 — P1: payroll web dapat membuka draft kepada Employee

**Confirmed / runtime API route; consumer personal web ditelusuri dari source.** `/api/payroll/my` mengembalikan record `draft`. Lookup berdasarkan email tanpa gate approved/source. Personal dashboard memakai helper lookup yang sama.

Android sudah memakai employee_id + tenant dan hanya approved canonical dengan approved_at. Evidence: `app.py:9577`, `58283`, `71661`; `services/mobile_payroll.py:51`.

Rekomendasi: samakan kontrak publikasi web/mobile lewat canonical Employee identity. Tentukan apakah approval otomatis berarti publikasi atau publikasi dijadwalkan terpisah; approval tidak berarti uang sudah dibayar.

### F07 — P1: PPh21 adalah estimasi, belum mesin kepatuhan lengkap

**Confirmed / source + gap enterprise.** Metode `annualized_simplified` mengannualisasi penghasilan dan membagi pajak tahunan dengan 12, atau menerima manual override. Belum ditemukan TER bulanan, rekonsiliasi masa pajak terakhir/YTD, penghasilan employer sebelumnya, gross/net/gross-up, dan output pelaporan pajak resmi pada jalur ini. Dropdown juga tidak memuat TK2/TK3.

Evidence: `payroll_engine.py:116`; `templates/dashboard/admin_payroll.html:128`. [DJP menjelaskan TER untuk masa selain masa pajak terakhir dan tarif Pasal 17 pada masa terakhir](https://pajak.go.id/en/node/104139).

Rekomendasi: tetapkan cakupan pegawai dan tax method, rule version/effective date, YTD dan correction cycle; validasi golden cases dengan owner pajak sebelum dipakai sebagai pemotongan resmi. Manual override wajib punya alasan dan approval, bukan pengganti tax engine.

### F08 — P1: dasar BPJS dan THR belum mencerminkan data upah yang lengkap

**Confirmed / source + gap kebijakan.** BPJS menerima `basic.gross_salary` yang bisa sudah diprorata; allowance tetap tidak masuk dasar ini. THR memakai salary_base, multiplier dan tenure input manual (default 12), bukan employment history plus klasifikasi komponen upah. Rate/cap configuration ada, tetapi effective-dated statutory rule belum ditemukan.

Evidence: `payroll_engine.py:82`, `182`, `227`; `app.py:55815`. Dasar JHT untuk penerima upah mencakup upah pokok dan tunjangan tetap, sesuai [PP 46/2015 pada situs BPJS](https://www.bpjsketenagakerjaan.go.id/assets/uploads/peraturan/15122015_104556_PP%2046%20Tahun%202015.pdf). [SE Kemnaker THR 2026](https://jdih.kemnaker.go.id/asset/data_puu/2026senaker003.pdf) menjadi referensi pemeriksaan kebijakan THR.

Rekomendasi: bedakan upah kontraktual, dasar iuran, penghasilan kena pajak dan take-home pay; derive tenure dari employment history dengan aturan masa kerja yang disetujui; versioning rate/cap, eligibility, fixed/nonfixed allowance. Jangan sekadar mengganti angka rate.

### F09 — P1: versioning compensation dan tanggal berlaku belum cukup

**Confirmed / source.** Payroll profile memiliki satu row unik per Employee, di-upsert tanpa effective interval/history sebagai pemilihan input. Config cutoff menyimpan effective_from tetapi `_resolve_pay_cycle` langsung mengambil schedule config sekarang dan `_payroll_cycle_with_cutoff` tidak mengevaluasi effective_from. Review days dikembalikan sebagai metadata, belum deadline workflow review tersendiri.

Evidence: `app.py:53484`, `71863`, `70918`, `70994`, `71013`. Risiko: mengulang draft historis menggunakan gaji/config terbaru, atau konfigurasi masa depan berlaku sebelum waktunya.

Rekomendasi: compensation version bertanggal berlaku, historical selection, perubahan tengah periode, serta pay calendar version yang eksplisit. Approved snapshot tetap dipertahankan.

### F10 — P1: belum ada payroll run/batch dan correction cycle yang lengkap

**Gap enterprise, confirmed dari schema/route yang diperiksa.** Unit transaksi adalah satu Employee/periode `YYYY-MM`, unik `(employee_id, period)`, state utama draft→approved. Belum ditemukan run header/type, submit/reject/return, approval batch, off-cycle THR/bonus/final pay, atau reversal/retro adjustment terhadap pembayaran yang sudah final.

Evidence: `app.py:53409`, `71165`, `72034`. Approved immutability sudah baik; kekurangan adalah jalur koreksi resmi setelahnya. Satu row per bulan menyulitkan THR terpisah dari salary pada bulan yang sama.

Rekomendasi: definisikan lifecycle run reguler/off-cycle dan koreksi terhubung ke run asal; idempotency, revision check, control totals, dan item-level exception. Jangan mengizinkan edit diam-diam pada approved record.

### F11 — P1/P2: proses berhenti sebelum pembayaran dan penutupan finansial

**Gap enterprise.** Belum ditemukan payment batch/status, validasi rekening untuk payout, bank upload/export contract, reference settlement, partial/failed payment/retry, reconciliation, payroll liability/GL posting, ataupun period close. Export yang ada adalah CSV hasil kalkulasi, bukan instruksi pembayaran bank.

Evidence: inventory `/api/payroll/*`, `templates/dashboard/admin_payroll.html:1878`, schema Payroll. Data rekening Employee sudah ada; jangan membuat bank master duplikat. [Oracle memisahkan validasi, kalkulasi, prepayment, archive, payment dan payslip](https://docs.oracle.com/en/cloud/saas/human-resources/fapus/us-simplified-payroll-cycle-flow.html); [rekonsiliasi menghubungkan pembayaran dengan bank statement](https://docs.oracle.com/en/cloud/saas/human-resources/faauk/reconcile-retroactive-payroll-payments.html).

Rekomendasi: bila bank/akuntansi tetap di luar HRIS, definisikan export/import acknowledgment dan rekonsiliasi yang dapat diaudit. Integrasi bank langsung tidak wajib untuk fase pertama; status paid harus punya bukti.

### F12 — P2: data Employee Finance dan input Payroll belum tersambung sebagai kontrak readiness

**Confirmed / source + gap integrasi.** `employee_payroll_finance_profiles` memiliki tax/PTKP, BPJS, payment method, currency, verification, serta referensi payroll_group/salary_structure. Calculation mengambil `payroll_employee_profiles` yang berbeda. Pada jalur ini belum terlihat bridge/validasi kesesuaian atau master operasional untuk group/structure refs.

Evidence: `app.py:49124`, `70807`; `services/employee/core_service.py:3610`; `static/js/employee_data_tab6_detail.js:127`.

Pemisahan data HR dengan compensation input boleh tetap ada. Masalahnya adalah tidak adanya kontrak konsumsi/rekonsiliasi yang jelas, bukan keharusan menggabungkan tabel. Identitas tetap `employees.id`; rekening dan legal identity dimiliki Employee; Payroll menyimpan reference/snapshot yang diperlukan.

### F13 — P2: komponen, pinjaman, dan aturan nominal masih terlalu sederhana

**Confirmed / source + gap enterprise.** Allowance/deduction memakai dictionary key terbatas dan angka aggregate. `loan` hanya nominal potongan, belum ledger saldo/cicilan. Absent Deduction Rate tampil tetapi formula memakai salary/working_days pada FULL_MONTHLY, dan nol deduction terpisah pada PRORATED. Net negatif diklip ke nol tanpa state exception/carry-forward. Nilai uang memakai float/REAL tanpa kontrak rounding monetary yang eksplisit.

Evidence: `app.py:9464`, `53409`; `payroll_engine.py:46`, `67`, `216`. Rekomendasi: component code/master, fixed/variable, taxable/BPJS/THR eligibility, recurring/one-time, period/proration, account mapping, reason/source, precision/rounding. Kebijakan potongan, tunggakan, dan pinjaman memerlukan keputusan owner.

### F14 — P2: workspace mencampur setup, transaksi, review teknis, dan list

**Confirmed / source.** Cutoff global, Save Profile/Generate, filter list, dan Work Plan Dry-Run/Review berada di satu halaman. Readiness card justru dikomentari. Tiga field Overtime manual tetap terlihat walau sebagian ditolak API dan multiplier tidak dikirim Generate. Label Export Excel menghasilkan CSV. Workforce filter dipakai Generate dan list, tetapi tidak diteruskan oleh export handler.

Evidence: `templates/dashboard/admin_payroll.html:7`, `38`, `82`, `158`, `314`, `417`, `1878`, `2127`. Rekomendasi: binder yang memisahkan responsibility, readiness dengan deep link ke owner blocker, label bahasa konsisten, filter hanya untuk list, source Overtime read-only, diagnostic legacy di area teknis terbatas. Jangan menghapus compatibility writer hanya berdasarkan label.

### F15 — P2: cakupan multi-Project dan perubahan employment perlu dirancang eksplisit

**Gap enterprise / perlu keputusan.** Payroll row menyimpan satu Client/Site; belum ditemukan cost allocation per Assignment/date ketika Employee pindah Project dalam periode, join/resign tengah periode, perubahan gaji, final settlement, atau pembagian biaya perusahaan/client. Perhitungan dasar memakai jumlah hari, belum compensation segmentation.

Evidence: `app.py:53409`, `71165`; `payroll_engine.py:27`. Ini tidak membuktikan semua skenario tersebut pasti salah, tetapi belum ada kontrak lengkap dan pembuktian yang cukup.

Rekomendasi: employee-level payslip dengan cost allocation dari dated Assignment. `sites.id` tetap lokasi canonical; Client tetap customer; Project Workspace adalah entry point/projection WIP, bukan pemilik Payroll atau master lokasi baru.

## Penempatan dan flow yang direkomendasikan

Payroll tetap menu domain tersendiri; Timesheet/Overtime tetap Work Time. Payroll boleh menampilkan kesiapan dan deep link ke sana. Employee mengelola identitas/rekening/ketenagakerjaan, Organization mengelola Client/Site, Assignment mengelola deployment bertanggal. Setup perhitungan Payroll tidak dipindahkan kembali ke Attendance Policy.

Susunan binder yang diusulkan:

1. **Overview & Readiness** — run aktif, Employee siap/belum siap, blocker, total estimasi dan anomali; drill-down ke sumber.
2. **Payroll Runs** — Create Run terpisah dari filter/list, periode, pay group, run type, pay date, snapshot peserta, Generate, revision dan status.
3. **Review & Approval** — register, perubahan terhadap periode lalu, negative/zero/extreme net, approval/reject/return, alasan dan audit.
4. **Payment & Payslips** — pembayaran/export, settlement/retry, publikasi slip dan riwayat akses; status approval/payment/publication dibedakan.
5. **Reports & Reconciliation** — gross-to-net, component/YTD, pajak/BPJS, biaya per Client/Site, jurnal/export dan settlement.
6. **Setup** — calendar/cutoff, compensation profiles/versions, salary components, statutory rules, permission/approval mapping. Bisa memiliki child tabs sesuai pola repository.

Flow target: data master valid → readiness → run draft → input variabel tervalidasi → hitung → review/variance → submit → approve → payment processing/reconciliation dan publikasi slip sesuai policy → close. Koreksi setelah final dibuat sebagai adjustment/reversal/off-cycle yang merujuk sumber, bukan edit record final.

## Kelengkapan form dan data yang perlu disepakati

- **Compensation profile:** canonical Employee ID/NIP, salary basis, currency, pay group, structure, effective dates, component eligibility, approval/version/reason perubahan; PTKP/BPJS/rekening mengambil data owner Employee dan diverifikasi.
- **Payroll run:** run number/type, legal employer/tenant, period start/end, pay date, cutoff/review deadline, peserta, source versions, creator, approval, totals dan idempotency.
- **Variable input:** component, quantity/rate/amount, taxable status berdasarkan master, one-time/recurring, source document, alasan, periode, approval; import dengan preview/error per baris.
- **Review:** compare previous period, joiner/leaver/movement, missing bank/tax/insurance, duplicate, zero/negative/extreme net, completeness Timesheet/Overtime, immutable calculation evidence.
- **Payment:** bank format/method, rekening snapshot tervalidasi, batch/reference, execution/settlement date, failed/partial/retry, reconciliation difference dan evidence.
- **Payslip/report:** earning/deduction itemized, employer contribution terpisah, currency/rounding, YTD, source revision, publication timing, download/access audit, koreksi yang merujuk slip asal.

Master yang sudah ada harus dipakai ulang. Tidak semua item harus dibangun sekaligus atau menjadi field bebas yang diketik operator.

## Route inventory dan traceability ringkas

- GET `/dashboard/admin/payroll` → `admin.payroll` → template; page/add-on guards. GET page bukan bukti record isolation.
- POST `/dashboard/admin/payroll/settings/pay-cycle-cutoff` → setting writer → tenant_settings.payroll_policy_json → redirect; manage permission eksplisit.
- GET `/api/payroll/list` → list/filter/scope → payroll + employee/projections → grid/export browser.
- GET/POST `/api/payroll/profile` → profile helper → payroll_employee_profiles → form/default; F01/F02/F04/F05/F09.
- GET `/api/payroll/latest-input` → compatibility/default lookup; tidak terlihat dipanggil template aktif yang memakai profile endpoint. Jangan hapus tanpa audit consumer lain.
- POST `/api/payroll/generate` → canonical authority → engine → payroll/snapshot + profile upsert/audit → reload list; F02/F04/F07–F10.
- GET `/api/payroll/<id>` → detail helper → payroll → modal; F01.
- POST `/api/payroll/<id>/update` → adjustment writer + profile upsert → payroll/profile → modal refresh; F02/F03.
- POST `/api/payroll/<id>/approve` → source/version validation → draft→approved + audit → response; F01/F02.
- POST `/api/payroll/<id>/work-plan-review/approve` dan `/api/payroll/work-plan-review/bulk-approve` → review evidence; bukan pembayaran atau payroll run approval massal.
- GET `/api/payroll/my` → email/period lookup → Employee response; F06. Personal web juga menggunakan lookup tersebut.
- Mobile payslip adapter → approved canonical Employee/tenant projection → audited sanitized read; publication contract lebih ketat daripada web.
- Export Excel button → GET list → JS CSV download; tidak ada bank settlement/GL write dari tombol ini.

## Validasi dan batas yang belum dibuktikan

Hasil akhir: **33 PASS, 0 FAIL, 0 SKIP pada run akhir**. Rinciannya: `test_payroll_source_ds5.py` + `test_payroll_cycle_cutoff_settings.py` 9 PASS; `test_attendance_payroll_integration.py` 23 PASS; canonical browser E2E 1 PASS (176,74 detik). Browser E2E membuktikan chain ke Payroll draft, buka modal, reload, dan persistence/snapshot; bukan approval Payroll di browser.

Percobaan awal browser 1 SKIP karena Playwright belum terpasang di interpreter yang digunakan. Dependency dipasang hanya di `.tmp/payroll-audit-deps` dan PYTHONPATH hanya pada proses command; rerun browser kemudian PASS. Tidak ada instalasi global. Prototype probe awal mengalami collision ID tenant sintetis dan cleanup SQLite yang masih terbuka; ID fixture dibedakan dan rerun lengkap sukses. Kegagalan ini milik harness audit, bukan defect aplikasi.

Probe khusus (tidak dihitung sebagai pytest PASS) membuktikan:

- View-only approval: HTTP 200, persisted approved.
- Cross-tenant detail: HTTP 200, Employee target tenant lain terbaca.
- Cross-tenant profile write: HTTP 200, salary 1.234.567 tersimpan.
- Employee self web: draft dikembalikan HTTP 200.
- Adjustment engine: tax sebelum/sesudah edit 325.000; fresh calculation 1.075.000.
- Browser Generate request: tax_status, allowances, payroll_scheme tidak dikirim meskipun diubah pada form. Generate pada probe ini HTTP 400 karena fixture belum menyiapkan Timesheet; pembuktian sukses generate ada pada E2E terpisah.
- Browser empty-profile response: salary 10.000.000, tax K1, allowance 1.000.000 sebelumnya tetap terlihat. Probe memasukkan opsi sintetis ke select untuk memicu GET profil kosong; bukan klaim telah menguji seluruh onboarding Employee B.
- Pemeriksaan ukuran DOM mobile: viewport 390 dan document width 390. Ini hanya tidak adanya overflow halaman pada keadaan tersebut, bukan sertifikasi seluruh layout/modal/mobile.

Existing regression menggunakan fixture disposable. Beberapa fixture integrasi/browser mengganti permission guard dengan stub; PASS pada flow tersebut **tidak** membuktikan RBAC atau tenant isolation. Probe akses terpisah menjalankan permission list dan scope route asli, dengan identity/entitlement sintetis, melalui request context dan view function; login/CSRF/network untuk serangan lintas-tenant tidak diuji end-to-end.

Audit ini bukan sertifikasi semua tombol, semua role, semua browser, seluruh schema lama, race concurrent, load massal, peraturan seluruh kategori pegawai, perangkat fisik, pembayaran bank, atau deployment. Masalah financial precision/concurrency, payroll exit/rehire, real policy, dan rollout masih memerlukan pengujian target setelah desain disepakati. Tidak ada klaim siap produksi.

Dokumentasi canonical menyebut FUNCTIONAL dengan operator/policy UAT pending. Hasil ini mempersempit interpretasinya: functional golden flows tidak membuktikan enterprise completeness atau seluruh security negative cases. Laporan evidence ini tidak mengubah ADR atau diam-diam mengubah status canonical.

## Urutan pelaksanaan yang disarankan

1. **P0 — kontrol akses:** tenant/resource isolation, view/write/approve separation, self-service publication. Dahulukan karena confidentiality dan integritas nominal; perbaikan memerlukan mandat implementasi dari user, audit saat ini belum mengubah aplikasi.
2. **P1 — integritas perhitungan dan input:** adjustment/recalculation, reset/load profile, konsistensi Generate, effective dates; regression dari temuan di atas.
3. **P1 — kontrak bisnis:** bekukan compensation, tax/BPJS/THR, potongan, off-cycle/correction dan payment boundaries dengan owner. Concern Duty Coverage yang ditunda dibuka sebagai keputusan Payroll, tanpa mengubah roster/Attendance ownership.
4. **P2 — workspace dan kapabilitas:** binder/run/readiness/import/reports/payment adapters sesuai kebutuhan operasional, lalu UAT golden cases dan parallel comparison terhadap kalkulasi yang disetujui owner.

Skenario UAT pertama setelah perbaikan: pegawai normal; paid/unpaid leave; Overtime/coverage; ganti Employee tanpa profil; tunjangan sekali bayar; future salary/cutoff; mutasi Site; join/resign; THR terpisah; tax final period; return/reject; koreksi approved; failed bank transfer; cross-tenant dan view-only denial; publikasi slip web/mobile konsisten.

---

## Payroll Foundation Audit — GMI

Pembaruan: 2026-09-26. Scope yang diminta adalah mempermatang brainstorming dan memperbarui MD. Prompt lampiran dibaca sebagai rancangan kerja dan daftar hipotesis bisnis, bukan otorisasi otomatis menjalankan seluruh fase, membuat engine, mengubah database, atau menjalankan pembayaran. Formula di bawah adalah **observasi workbook**, bukan specification formula Payroll yang sudah disetujui.

### 0. Source inventory dan scope lock

- Sumber bisnis: `PAYROLL 16 - 15.xlsx`, sheet utama `Masterdata`. SHA-256: `0842744818bd1e551335df84237816ba0f78882c4699b4cfab2271e326e76a26`.
- Workbook berisi 18 sheet, satu di antaranya `SUMMARY` hidden, serta 16 external-link parts. External workbook tidak dibuka, tidak diunduh, dan link tidak di-refresh.
- Area fisik Masterdata adalah `A1:BZ1828`. Baris 3–5 adalah header; baris 6 adalah baris penomoran/formula panduan, **bukan record Employee**. Data yang diperiksa adalah baris 7–1828: 1.822 baris dengan nomor urut numerik dan Employee key terisi. Jumlah ini bukan headcount.
- Nilai period label pada `BA7:BA1828` mencakup January–July, dengan variasi kapitalisasi. Tahun pajak dan arti label bulan terhadap periode kerja/pay date belum dikunci. Label `UMP 2020` bukan bukti tahun Payroll ini.
- Dependensi langsung: `Timesheet`, `Lookup`, `lookup BPJS dan Kasbon`, `Lampiran TER (2)`, serta external references. `REPORT`, `LIST TRANSFER`, `SUMMARY`, `list cash`, `KASBON`, dan `MEDICAL CLAIM` adalah sumber pendukung/output yang perlu dibedakan kepemilikannya.
- Arsitektur: current repository dan ADR-005. Data runtime produksi tidak diperiksa. Schema/writer/route yang disebut di bawah berasal dari source saat ini, bukan hasil asumsi atas nama kolom Excel.
- Sumber statutory: PMK 168/2023 pada DJP/JDIH; source BPJS/THR yang sudah ditautkan pada audit awal. Applicability menurut tax year, kategori pegawai dan perubahan regulasi tetap menjadi gate sebelum specification final.
- Input user: prompt “MISSION — REAL PAYROLL ENGINE PT GROUP MITRA INDONESIA”. Klaim seperti THR dibayar terpisah, definisi REG, dan taxable treatment tidak dianggap confirmed hanya karena tercantum dalam prompt.

### 1. Existing Payroll Architecture

Arsitektur saat ini tetap: canonical Employee/Employment/Assignment → roster → Attendance calculation → Timesheet approved/locked → Overtime approved/period locked → `_canonical_payroll_authority` → `_calculate_payroll` → `run_payroll_engine` → payroll snapshot → approval → payslip projection.

Untuk rancangan GMI, proses Overtime tetap dimiliki domain Overtime. Nama konseptual `OvertimeCalculator` dalam prompt **tidak** berarti Payroll boleh menghitung ulang amount approved dari formula Excel. Payroll mengonsumsi final amount dan trace-nya. API UI tidak perlu dipanggil melalui HTTP dari internal calculation service bila canonical service/repository sudah tersedia.

### 2. Existing Tables / Models

Tidak ada layer ORM baru yang perlu diasumsikan. Source saat ini menggunakan SQLite dan service/helper yang sudah ada:

- Employee: `employees`, `employee_employments`, `employee_employment_periods`, data history/movement dan bank/finance child tables.
- Organization/placement: `positions`, `clients`, `sites`, `assignments`. `sites.id` tetap satu identity Site/Project/Penempatan; bukan legacy `projects.id` atau nama Project Excel.
- Waktu: `employee_rosters`, `attendance_events`, `attendance_calculations`, `leave_requests`, `timesheets`, `timesheet_entries`, `overtime_requests`, `overtime_policies`, `overtime_calculations`, `overtime_period_locks`.
- Payroll: `payroll_employee_profiles`, `payroll`, `tenant_settings.payroll_policy_json`; tax/BPJS config helpers di `app.py` dan calculation di `payroll_engine.py`.
- Referensi `payroll_group_id` dan `salary_structure_id` ada pada Employee Finance. Pada pencarian source terkait belum ditemukan master/consumer operasional lengkap yang membuat keduanya siap dipakai engine.
- Loan/REG/Wagely/medical claim: belum ditemukan ledger/service Payroll khusus dalam scope source yang dicari. `deductions.loan` yang tersedia adalah angka komponen, bukan bukti saldo, kontrak cicilan, pencairan, atau integrasi vendor.

### 3. Mandatory Field Coverage

Register berikut memakai urutan: **field → table.column → authority/writer → effective date/source → readiness/problem → rekomendasi**. `EXISTS` tidak menyatakan data produksi sudah lengkap.

1. **Employee ID/NIP — EXISTS, adapter Payroll PARTIAL.** `employees.id`, `employee_employments.employee_number`; writer Employee service. Identity canonical tersedia. Entry Payroll masih banyak menggunakan email. Petakan workbook C ke Employee ID dengan review, tenant dan uniqueness; jangan pakai nama/rekening/email sebagai primary identity.
2. **Employment start/end/type — EXISTS.** `employee_employments.join_date`, `last_working_date`, `employment_type`; `employee_employment_periods.start_date/end_date/status`. Writer Employment/Movement/Exit/Rehire. History bertanggal tersedia; tenure THR dan final-pay calculator belum mengonsumsi kontrak ini secara lengkap.
3. **Position — EXISTS.** `positions.id`, employment/assignment `position_id`; Organization master dan Position coordinator. Jangan membuat master jabatan Payroll dari free-text E atau lookup concatenation. Snapshot jabatan mengikuti tanggal sumber.
4. **Project/placement — EXISTS.** `assignments.employee_id/site_id/start_date/end_date`, `sites.id`, `clients.id`; AssignmentService. Dated deployment tersedia; allocation Payroll multi-Site dalam periode masih PARTIAL. Workbook AX perlu crosswalk canonical.
5. **Base salary — EXISTS BUT NOT EFFECTIVE-DATED.** `payroll_employee_profiles.salary_base`, writer `_upsert_payroll_profile_for_employee`; snapshot di `payroll.salary_base`. Tidak ada resolver compensation version bertanggal yang terbukti. Workbook J berasal dari lookup dan manual/external sources; jangan langsung menambah employee.salary sebagai owner baru.
6. **Compensation components — PARTIAL.** Profile `default_allowance_json/default_deduction_json`, helper component payload; current allowance keys jabatan/transport/makan/tetap/custom. FIX OT, Daily, Shift, Medical Claim, Backpay dan jenis deduction GMI belum memiliki metadata eligibility/authority yang lengkap. Jangan memaksa seluruhnya menjadi custom tanpa trace.
7. **Attendance/payability — EXISTS/PARTIAL.** `timesheet_entries` dan summary approved/locked, berasal dari Attendance + Leave. Paid/unpaid classification tersedia; mapping GMI atas kode SK/I/C/A, unit absensi, dan rate potongan belum disepakati. Missing mapping harus blocker, bukan default unpaid.
8. **Overtime — EXISTS; kesesuaian policy GMI UNRESOLVED.** Requests menyimpan employee/date/status; calculations menyimpan evidence/eligible/rounded/capped minutes, day_type, hourly_rate_snapshot, multiplier, amount, policy/version dan lock. Rate profile juga ada. Unit AE workbook adalah header `hari`; jangan menafsirkannya otomatis sebagai jam atau langsung memasukkannya ke overtime_hours.
9. **BPJS participation/identity — EXISTS/PARTIAL.** Employee Finance menyimpan nomor/status kepesertaan; Payroll profile menyimpan enabled flags. Writer masing-masing ada tetapi kontrak sinkronisasi/readiness belum lengkap. Wage base per program, risk class JKK, rate/cap effective version dan employer/employee trace masih membutuhkan desain.
10. **Tax identity/PTKP — EXISTS BUT DUPLICATED/PARTIAL.** Employee Finance `tax_number/tax_status/ptkp_status`; Payroll profile `tax_status`. Writer Employee Finance dan profile Payroll terpisah. TER category/rule version/tax-year/YTD/final-period contract belum ada sebagai jalur lengkap. Tentukan canonical tax profile sebelum menambah field baru.
11. **Loan/REG/Wagely — PARTIAL/MISSING.** Angka `loan` pada component dictionary tersedia; ledger, authorization dan settlement source belum ditemukan. Arti REG, pemisahan kasbon vs loan, serta Wagely harus `BUSINESS DEFINITION REQUIRED`.
12. **Bank/payment — EXISTS/PARTIAL.** `employee_bank_accounts.bank_id/account_number/account_holder_name/is_primary/verification_status` dan finance payment_method/currency; writer Employee bank service. Belum lengkap untuk bank batch, payment acknowledgment dan reconciliation. Snapshot rekening saat instruksi pembayaran dibuat, bukan copy bank table baru.
13. **Payroll result/trace — EXISTS/PARTIAL.** `payroll.breakdown_json`, `payroll_authority_json`, tax/BPJS/THR/OT JSON dan engine_version; writer Payroll. Snapshot sumber waktu ada; compensation/tax/deduction provenance menyeluruh dan four totals belum lengkap.
14. **Run/off-cycle/YTD — MISSING sebagai kontrak lengkap.** Current uniqueness `(employee_id, period)` tidak cukup mewakili regular + THR + adjustment dalam bulan sama. Run type, tax aggregation dan payment allocation perlu dipisahkan.

Evidence source tambahan: `app.py:48692`, `49100`, `49124`, `49776`, `41599`, `41737`, `53409`, `53484`; `services/employee/core_service.py:3610`; `services/employee/validation.py:688`; `payroll_engine.py`.

### 4. Canonical Authority Matrix

- **CANONICAL:** Employee identity dan employment/history; Organization Position; dated Assignment; `sites.id`; canonical Attendance/Leave/Timesheet/Overtime; Payroll snapshot/result.
- **ADAPTER:** email-based Payroll entry, Employee detail finance UI, Project Workspace projection. Adapter tidak boleh memilih tenant/Employee melalui lookup global atau menjadi writer domain kedua.
- **DERIVED:** totals/slip, approved Overtime amount, summary/CSV, cost allocation yang kelak berasal dari dated Assignment. Derivation harus membawa source revision; agregat tidak menjadi fakta waktu baru.
- **DUPLICATED INPUT CONCERN:** PTKP/tax status pada Employee Finance dan Payroll Profile. Keduanya memiliki writer; belum ada single authority resolver yang terkonfirmasi untuk kebutuhan GMI.
- **LEGACY/COMPATIBILITY:** Work Plan dry-run/review dan legacy Attendance projections. Jangan dipakai sebagai sumber nominal final baru.
- **BUSINESS EVIDENCE:** workbook lookup/manual values dan output bank. Workbook tidak menggantikan canonical database atau menjadi live dependency production engine.
- **DEAD:** belum ada tabel/route yang dibuktikan dead pada pembaruan ini. Tidak ada penghapusan yang direkomendasikan hanya karena nama terlihat lama.

### 5. API / Endpoint Matrix

Inventory ini adalah pelengkapan source trace, **bukan rerun semua route/role**. Endpoint aktual yang diperiksa:

- Employee/Employment: GET dan POST `/dashboard/admin/employees/<employee_id>/employment` → Employee service → employee_employments/history. Contract/PKWT melalui `/api/employment-contracts` dan `/api/employees/<employee_id>/employment-contracts`; PKWT tidak otomatis menjadi compensation owner.
- Finance: GET `/dashboard/admin/employees/<employee_id>/payroll-finance`; POST child `/profile` dan `/bank-accounts` → Employee finance/bank service → canonical child tables. Readiness bridge Payroll masih PARTIAL.
- Position: PUT `/dashboard/admin/employees/<employee_id>/position` → existing Position coordinator. Site/Client select memakai GET `/api/sites`, `/api/clients`; list select bukan resolver dated Assignment.
- Timesheet: POST `/api/timesheets/generate`; GET `/api/timesheets`, `/api/timesheets/<id>`; POST submit/action/reopen → Timesheet owner. Engine mengonsumsi approved/locked service lookup, bukan raw list response.
- Overtime: GET/POST `/api/overtime/policies`; GET/POST `/api/overtime/requests`; GET detail; POST action dan period lock routes → Overtime owner/calculation/evidence. Payroll hanya mengonsumsi hasil approved dengan lock valid.
- Compensation/Payroll: GET/POST `/api/payroll/profile`, POST generate/update/approve, GET list/detail; lihat route inventory audit awal. Profile saat ini bukan effective-dated compensation service lengkap.
- Tax/BPJS/loan/REG/Wagely: belum ditemukan API contract payroll-source lengkap untuk versioned statutory policy dan authorized deduction ledger. Ini gap, bukan alasan langsung membuat endpoint per formula.

Endpoint konseptual `payroll-runs`, `calculate-preview`, `mark-paid` dari prompt tetap usulan. URL, method, state dan permission baru belum disetujui atau diimplementasikan.

### 6. Data Lineage aktual workbook dan target HRIS

Contoh baris 7 yang ditelusuri tanpa menyalin identitas/nominal:

```text
Timesheet row 9
  B/C/D/E/F/G → Masterdata B/C/D/E/F/G (bank, identity, title, tax profile)
  H/I        → Masterdata BA/AX (month, Project)
  AO/AV/AU/AP → Masterdata K/L/M/AE (schedule, working day, absence, OT)

Masterdata AZ7 = CONCATENATE(AX7, BA7, E7)
  → Lookup E:M → J, O:S, N
Masterdata C7
  → lookup BPJS dan Kasbon B:J → U:X, AP, AR
Masterdata G7 → H7 → TER category
Masterdata AS7 + Lampiran TER (2) → AT7 → AU7
Masterdata AH7 - AV7 → AW7
```

Tanggal efektif, tahun, versi salary, dan unique Employee-period-source harus dinormalisasi; string Project+Month+Title bukan canonical key. Setelah run dikunci, payslip harus membaca snapshot yang sama. Perubahan master berikutnya tidak boleh mengubah nominal lama. Snapshot harus membedakan input awal, adjustment, source amount, policy version dan output, tidak hanya menyimpan net.

### 7. Duplicate / Legacy Authorities dan kualitas workbook

- Key `Lookup!E6:E641` yang terisi berjumlah 636 dan unik pada pemeriksaan ini. Itu hanya uniqueness string lookup saat ini, bukan jaminan identity atau period mapping benar.
- Key BPJS pada kolom B mulai baris 6: 330 terisi, 328 unik, dua duplicate excess. VLOOKUP exact mengambil first match; perlu review source period/program sebelum menyatakan duplicate salah atau menghapusnya.
- Masterdata memiliki dua duplicate excess pada pasangan cached Employee key + raw Month label. Belum dinyatakan double payment: dapat berupa split/adjustment atau kesalahan data; perlu row classification.
- `J7:J1828` berisi 1.015 formula dan 807 constant cells. `AW7:AW1828` berisi 1.565 formula dan 257 constant cells. Static value bukan otomatis kesalahan; perlu provenance manual override atau historical snapshot.
- Di Masterdata tidak ditemukan stored formula error atau literal `#REF!` pada formula. Namun `Timesheet` mempunyai 8 cached `#REF!`, termasuk total header; `LIST TRANSFER` 1.698 cached `#REF!` dengan 1.395 formula yang langsung mengandung `#REF!`; `SUMMARY` 8.909 cached `#REF!` dengan 8.110 formula langsung rusak.
- Contoh locator: `Timesheet!AO3`, `LIST TRANSFER!A7`, `SUMMARY!A10`. Kerusakan output ini tidak berarti semua row Masterdata salah, tetapi output transfer/summary tidak layak dianggap bukti settlement yang valid.
- AREA `BE:BZ` memuat beberapa header pajak lama. `BS7:BZ1828` kosong pada pemeriksaan ini. Header annual tax yang masih ada bukan bukti annual reconciliation berjalan.

### 8. Missing Critical Fields / keputusan yang diperlukan

Register keputusan untuk sesi brainstorming berikutnya:

- **GMI-POL-01:** arti label bulan, tax year, period kerja 16–15, pay date, serta tanggal pengakuan tax. Month label Excel belum cukup.
- **GMI-POL-02:** owner dan precedence base salary: Employee exception vs Site/Position/rate card; tanggal efektif, perubahan tengah periode, serta siapa approver.
- **GMI-POL-03:** FIX OT itu fixed allowance, guaranteed overtime, atau komponen kontraktual lain; hubungan dengan OT aktual. Jangan menganggap dua konsep tersebut sama.
- **GMI-POL-04:** unit AE `hari`, pembagi N/K, sumber OT external/manual, dan kebijakan contractual vs statutory. Policy perusahaan tidak boleh diam-diam menggantikan entitlement statutory.
- **GMI-POL-05:** klasifikasi payability SK/I/C/A, attendance unit, day/hour rounding dan rate potongan. Label Timesheet saja belum membuktikan sakit/cuti/izin selalu unpaid.
- **GMI-POL-06:** THR pada AA/AL: sudah dibayar, dibayar pada run lain, atau reversal untuk maksud lain; bukti pembayaran, tax month dan offset reference wajib.
- **GMI-POL-07:** arti AB “Less Salary” dan T “Lain lain”, termasuk T yang dikurangkan dari taxable gross pada sebagian row; sumber, sign, recurring status, taxable treatment dan approval.
- **GMI-POL-08:** REG, Loan/Kasbon, Wagely: definisi, ledger owner, consent/authorization, saldo, jumlah periode, settlement reference, cancellation/reversal. `BUSINESS DEFINITION REQUIRED`.
- **GMI-POL-09:** wage base/rate/cap/program BPJS, risk class JKK, pemisahan JKK/JKM serta employee JHT/JP dalam potongan lookup. Nilai agregat tidak cukup untuk mengasumsikan breakdown.
- **GMI-POL-10:** tax identity/PTKP authority, category, TER version, final-period/YTD, taxable benefits/reimbursement, fractional-rupiah boundary dan rounding per komponen.
- **GMI-POL-11:** duplicate Employee-month/key BPJS dan external source owner/version. Konfirmasi mana split valid, mana historical, mana correction; jangan deduplicate otomatis.

### 9. Existing Formula / Calculation Code

Current engine sudah mempunyai fungsi basic salary, attendance deduction, allowance, BPJS, tax, THR, overtime dan net. Tetapi pola HRIS belum mewakili GMI: generic salary prorata, scalar adjustments, tax annualized_simplified, BPJS base dari basic gross, THR tenure manual, dan source default mutable. Bukti source ada di audit F03, F07–F13.

Penggunaan `float`/SQLite REAL dan UI format Rupiah tidak sama dengan aturan rounding. Spesifikasi harus menyebut precision intermediate, kapan pembulatan dilakukan, rounding mode, perlakuan signed adjustment, dan reconciliation tolerance. Tidak ada rate/default baru yang dibekukan pada tahap ini.

### 10. Conflict with Real GMI Payroll

- **Gross berbeda makna.** AH mencakup komponen yang ditambahkan lalu dibalik melalui deduction. HRIS generic gross/basic dan net tidak dapat dianggap identik dengan semua intermediate workbook.
- **Attendance vs full salary.** Workbook J dapat masuk penuh dan dipotong melalui AN dengan company rate, sedangkan HRIS menyediakan dua salary schemes. Pemilihan scheme harus melalui policy, bukan dipaksa agar total mendekati Excel.
- **Overtime berbeda unit/sumber.** Sebagian AG dihitung dari AF×AE, sebagian dari external lookup/manual. Existing approved Overtime owner harus dipertahankan, dengan normalization policy sebelum data tersebut menjadi canonical.
- **Tax engine tertinggal dari workbook TER**, tetapi workbook sendiri memiliki taxable-base exception dan perlu statutory review. Menyamakan hasil Excel secara mutlak bukan tujuan.
- **THR tax aggregation tidak sama dengan THR cash payment.** Offset AA/AL harus diterjemahkan ke obligation/payment allocation yang bisa dilacak, bukan earning baru dan potongan baru tanpa hubungan.
- **UI master salary berbasis Employee belum mewakili salary rate card GMI.** Perlu rancangan policy precedence berdasarkan bukti workbook, sambil mempertahankan Employee/Site/Position canonical.

Arah component model untuk dibahas: classification EARNING/DEDUCTION/EMPLOYER_CONTRIBUTION/TAX/INFORMATION_ONLY, dengan dimensi orthogonal cash-payable, taxable, BPJS-base membership, fixed/variable, regular/irregular, policy/effective version. Cash dan taxable adalah sifat suatu komponen, bukan dua row earning yang otomatis dijumlahkan dua kali.

Empat total minimum untuk rancangan: **cash gross**, **taxable gross**, **cash deductions**, **net pay**. Employer cost menjadi total terpisah. Gross dan payment allocation harus mempunyai grain yang eksplisit: earning period, tax period, dan payment run. THR yang sudah dibayar tidak boleh dibayar lagi, tetapi employer cost tidak boleh hilang hanya karena THR tidak masuk cash payout reguler. Belum ada nama tabel/column baru yang diputuskan.

### 11. Excel Masterdata Mapping

**Identity/source:** B rekening; C Employee key; D nama; E Title; F NPWP; G status pajak; H TER category; I label UMP lama; J base salary; K schedule; L working day; M absence; N Project Schedule; AX Project; AY location; BA month. AZ berlabel Title Allowance tetapi contoh formulanya adalah **lookup key** `CONCATENATE(AX,BA,E)`, bukan amount allowance. BB berlabel Lookup Base tetapi data row kosong; jangan menjadikannya sumber salary.

**Earning/benefit:** O FIX OT; P Title; Q Daily; R Shift Allowance; S Transport; T Lain lain; U JKK+JKM; V JHT; W JP; X BPJS Kes; Y Medical Claim; Z kosong pada data yang diperiksa; AA THR; AB Less Salary; AC subtotal. Pemisahan employer/employee untuk U:X sesuai pola add/reverse harus ditopang lookup/participation; split JKK vs JKM belum tersedia dalam U.

**Deduction:** AI Loan; AJ Reg; AK Wagely; AL THR offset; AM Deduction; AN Pot Absen; AO reversal U+V+W; AP deduction dari lookup H; AQ reversal X; AR deduction dari lookup J; AS Gross Tax; AT tax rate; AU PPh21; AV total deduction; AW salary net. AO/AQ bukan otomatis iuran pegawai: formula mereka membalik employer amounts yang ditambahkan sebelumnya. AP/AR adalah source deduction employee-side yang breakdown programnya perlu dipastikan.

Formula observasi, dengan `r` sebagai row data:

```text
ACr = SUM(Or:ABr)
ADr = ACr + Jr
AFr = (Jr + Or) / Nr       [1.528 formula rows]
AFr = (Jr + Or) / Kr       [3 formula rows, misalnya AF214]
AGr = AFr × AEr            [546 formula rows; bukan seluruh data]
AHr = ADr + AGr
ANr = Mr × AFr             [664 formula rows; lainnya constant/blank]
AOr = Ur + Vr + Wr
AQr = Xr
ASr = AHr - Vr - ANr       [1.523 formula rows]
ASr = AHr - Vr - ANr - Tr  [42 formula rows, misalnya AS112]
AUr = ASr × ATr
AVr = SUM(AIr:ARr) + AUr
AWr = AHr - AVr
```

Variasi penting: Q/R/S381 memakai lookup × L/K (prorata); T214 menjumlah base+allowance lalu mengurangi AN; J245 memakai external lookup berdasarkan nama; AG112 berasal dari external lookup, bukan AF×AE. Ini semua memerlukan policy/source classification, bukan “rapikan formula” otomatis.

THR: 258 row memiliki AA atau AL nonnol, dan seluruh 258 pasangan nilainya sama pada cache. Contoh `AA537` mengambil external source dan `AL537=AA537`. **Confirmed: offset amount sama. Hypothesis: dibayar pada run terpisah.** Payment evidence belum membuktikannya.

TER: `H7` memetakan G ke category; `AT7` memakai approximate VLOOKUP pada `Lampiran TER (2)!C11:D54`, `G11:H54`, atau `K11:L54`. Terdapat 44/40/41 pasangan numeric band, lower bounds berurutan meningkat. Ini belum merupakan verifikasi seluruh rate terhadap lampiran PP. Fallback category tidak dikenal pada AT berupa teks `"0"`, sehingga perlu fail-closed readiness, bukan pajak nol diam-diam.

Band workbook menggunakan lower boundary bilangan bulat seperti threshold+1, sementara upstream AF/AS dapat menghasilkan pecahan. Cara memperlakukan taxable gross pecahan pada batas TER wajib ditetapkan dan diuji; jangan mengubah interval dengan asumsi.

**Golden-case preparation:** kandidat anonim dapat memakai locator r7 (formula dasar), r37 (JP), r112 (taxable T exception/external OT), r214 (divisor K/other earning), r381 (allowance prorata), r537 (THR offset), ditambah row loan/REG/Wagely dan manual snapshot setelah source owner mengklasifikasikannya. Locator bukan persetujuan kebenaran row. Exact inputs/net individual tidak disimpan dalam repository; test permanen memakai data sintetis yang mempertahankan pola, atau sumber privat yang aksesnya terkontrol.

Reconciliation nanti membandingkan component trace, cash/tax gross, deduction dan net, bukan AW saja. Setiap selisih diberi label MATCH, ROUNDING DIFFERENCE, EXCEL TYPO, LEGACY BUSINESS RULE, REGULATION CORRECTION, atau UNKNOWN. Belum ada Corrected HRIS Calculation karena engine GMI belum dirancang/disetujui.

### 12. Regulation / Policy Items Requiring Verification

Pemeriksaan [PMK 168/2023 pada DJP](https://www.pajak.go.id/id/peraturan/petunjuk-pelaksanaan-pemotongan-pajak-atas-penghasilan-sehubungan-dengan-pekerjaan-jasa-1) menunjukkan Pasal 5(3)(d–e) memasukkan employer JKK/JKM dan health contributions ke penghasilan; Pasal 7(c) mengecualikan employer pension/old-age contributions sesuai persyaratan lembaga. Artinya, bila W memang employer JP seperti label/lineage-nya, pola AS yang tetap memasukkan W memerlukan koreksi statutory review. Mengeluarkan V saja belum cukup. **Belum menghitung ulang tax/payroll individual.**

JHT/JP pegawai berbeda dari employer contribution dan perlakuannya pada penghitungan masa terakhir perlu dipisahkan. Medical claim tidak otomatis taxable/non-taxable hanya dari label Y; bukti sifat reimbursement/benefit diperlukan. OT contractual tidak otomatis statutory. Ketentuan THR, sakit/cuti berbayar, BPJS wage base/caps/risk dan perubahan regulasi menurut tax year tetap open sampai source applicable dikunci. Tidak ada default policy yang diambil dari header Excel lama.

### 13. P0 / P1 / P2 Findings dan urutan fase

Prioritas security audit awal tetap berlaku; severity baru tidak menggantikannya. Untuk GMI, P0 adalah risiko nominal material/double payment; P1 adalah mandatory source/policy belum pasti; P2 adalah penamaan/UX/reporting.

- **P0:** F01/F02 tenant/permission; F03 inconsistent recalculation; risiko double cash THR bila AA/AL dinormalisasi tanpa payment allocation; risiko taxable-base salah bila employer JP dianggap taxable; mismatch unit OT/absence bila disalin sebagai jam. Sebagian ini risiko desain, bukan klaim insiden/nominal produksi terbukti salah.
- **P1:** GMI-POL-01 sampai GMI-POL-11, compensation dating, tax profile owner, external lookup/manual provenance, BPJS split, serta duplicate Employee-period/key source.
- **P2:** misleading labels AZ/AB, unused annual-tax headers, mixed setup/run UX. Broken transfer output menjadi blocker P1 bila hendak dipakai untuk payment reconciliation, bukan sekadar formatting.

Fase 0 source inventory sudah tersedia untuk sumber yang diberikan. Fase 1–5 kini mempunyai baseline field/authority/route/lineage register, tetapi **belum certified closed**: full route/RBAC coverage, seluruh source workbook eksternal, master data target dan business definitions belum tersedia/terverifikasi. Fase 6–10 adalah pekerjaan desain setelah ambiguity kritis ditutup. Fase 11+ pada prompt tidak dieksekusi.

### 14. Payroll Calculation Readiness

**PAYROLL CALCULATION READINESS: NOT READY.**

**NOT READY TO DESIGN FORMULA** berarti belum siap membekukan specification formula GMI yang implementable. Brainstorming component taxonomy, ownership dan pertanyaan kebijakan tetap dapat diteruskan; tidak perlu menghentikan pembahasan seluruh modul.

Exact blockers: year/period/payment grain; effective compensation owner/rate precedence; unit dan policy FIX OT/OT/absence; THR settlement; AB/T/REG/Wagely meaning; statutory treatment employer JP dan BPJS split; tax profile/rule version; external/manual provenance dan duplicate source classification. P0 aplikasi tetap perlu ditutup sebelum penggunaan operasional.

Rancangan state dari prompt DRAFT/CALCULATED/REVIEWED/APPROVED/LOCKED/PAID tetap proposal. Approval/lock, tax recognition, payslip publication dan payment settlement tidak harus satu enum linear. Reopen tidak boleh mengubah snapshot Payroll yang sudah paid; correction harus berjejak. `mark-paid` hanya boleh bermakna recorded settlement dengan evidence, bukan otomatis transfer bank.

**Validasi pembaruan MD:** workbook dibaca read-only untuk formula/labels/cache/dependencies; tidak ada edit/save/recalculate Excel, external-link refresh, test aplikasi ulang, atau perubahan source engine. Seluruh 1.822 pasangan cached numeric AH/AV/AW memenuhi `AW=AH-AV` dalam toleransi 0,01. Ini arithmetic consistency atas cache, **bukan native Excel recalculation, statutory correctness, atau bukti pembayaran**. Hasil 33 PASS pada audit awal tetap evidence sebelumnya, tidak dihitung sebagai test engine GMI. Workbook source tetap utuh; pemeriksaan MD memakai metadata/link governance dan reference validation terarah.

Checkpoint berikutnya: owner Payroll menjawab GMI-POL-01–11 dan menyediakan kebijakan/source penentu seperlunya, lalu kita membekukan component/authority mapping serta 5–10 golden cases. Belum ada perubahan business rule, formula production, table, migration, atau endpoint yang diotorisasi melalui pembaruan dokumen ini.

## Follow-up Batch 2, 2026-09-26

Pengguna mengizinkan Batch 2. Decision packets POL-01..11, proposed component
contract dan read-only readiness endpoint tersedia lokal. Temuan workbook pada
audit ini tetap evidence; tidak otomatis menjadi policy accepted. Lihat
[active roadmap](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#batch-2--evidence-led-decision-packets-d)
dan [verification evidence](payroll-gmi-batch2-2026-09-26.md). Final D/E/F masih
menunggu policy; formula freeze, import payroll nyata dan deployment belum dilakukan.

## Follow-up Penyelesaian teknis Batch 2

Foundation kompensasi, resolver, approval adapter dan guarded API/readiness kini
tersedia lokal. [Completion evidence](payroll-gmi-batch2-completion-2026-09-26.md)
mencatat migration rehearsal disposable, regression results dan batas default-off.
Temuan workbook tetap evidence; belum import atau pengesahan formula GMI nyata.

## Owner direction decisions, 2026-09-27

Owner menyetujui arah POL-01 sampai POL-11 berdasarkan evidence workbook dan standar
HRIS enterprise bila workbook tidak cukup menentukan makna. Keputusan terperinci dan
batas yang masih terbuka dicatat pada [active roadmap](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#owner-direction-decisions--pol-01pol-11-2026-09-27).
Status ini menutup ambiguity desain awal; belum merupakan formula freeze, statutory
validation, production activation, atau approval migration.

## Batch 2 closure, 2026-09-27

Atas persetujuan owner terhadap seluruh rekomendasi direction dan golden-case scope,
Batch 2 ditutup sebagai **policy-direction/design checkpoint**. Closure ini bukan
klaim bahwa formula production, tax/BPJS statutory validation, real calculation,
migration, atau production activation sudah selesai. Next delivery adalah Batch 3:
G1 Matrix/readiness blueprint, H formula specification, dan I golden reconciliation.

## Operator follow-up and Batch 3 checkpoint

Empat hal tetap belum selesai: **formula production**, **validasi statutory tax/BPJS**,
**real net-pay calculation**, serta **migration dan production activation**.
Pertanyaan, evidence yang diminta, dan status jawaban tersedia pada
[operator answer sheet](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#batch-3--operator-answer-sheet-and-implementation-boundary).
Standar HRIS tidak dapat memilih akun approver aktual atau mengesahkan hasil payroll
nyata. Sepuluh kasus referensi sintetis tidak menggantikan sign-off reconciliation.

[Batch 3 engineering checkpoint](payroll-gmi-batch3-2026-09-27.md) now records
Matrix/API, draft specification and synthetic references with local verification.
This is partial Batch 3 delivery, not full formula/reconciliation acceptance.


Follow-up G1 telah menyambungkan Employee/periode ke Work Time dan Assignment,
menambahkan binder Payroll dan projection snapshot tersimpan. G1 engineering lokal
tersedia; H/I acceptance dan empat gate operator di atas tetap belum selesai.
Lihat follow-up pada [evidence Batch 3](payroll-gmi-batch3-2026-09-27.md#follow-up-g1-contextual-navigation-and-stored-snapshot-checkpoint).
