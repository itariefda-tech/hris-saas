---
title: Audit form Setup Payroll Employee, 27 Oktober 2026
document_type: evidence
status: IN_REVIEW
module: payroll
concern: employee-setup-form-and-flow
owner: payroll
last_verified: 2026-10-27
---

# Audit Setup Payroll Employee

## Putusan

Form lokal berfungsi untuk menyimpan **draft Policy Employee** dan **profil Existing Payroll**, tetapi keduanya merupakan jalur berbeda. Generate menggunakan profil Existing serta Timesheet/Overtime canonical; draft Policy Employee, matriks BPJS per periode, treatment komponen, dan Compensation tidak menjadi input kalkulasi itu. Karena itu layar Employee belum dapat dinyatakan sebagai setup terpadu untuk payroll enterprise Indonesia atau sebagai dasar penerimaan hasil gaji nasional.

Audit ini membaca source/schema/test dan menjalankan tes pada fixture disposable. Tidak membaca atau mengubah data produksi. Status temuan di bawah adalah *confirmed by code* kecuali dinyatakan lain. Audit ini tidak mengubah business policy.

## Inventaris panel dan trace

| Panel/form | UI → API → owner/tabel | Hasil setelah reload / dampak |
| --- | --- | --- |
| Project + periode + Employee | `payroll_setup_scope.js` → `/api/payroll/setup/project-employees`, Attendance summary → dated Assignment dan Attendance | Selector dibatasi `sites.id`/periode; rekap Attendance hanya observasi, bukan otoritas Generate. |
| Policy → Save Setup / Load saved | `payroll_project_policy.js` → GET/POST `/api/payroll/setup/policy?scope=employee` → `PayrollSetupConfigurationService` → `payroll_setup_employee_policy_revisions` | Revisi `DRAFT` berversi per Site/Employee/periode. Matriks BPJS/komponen ikut draft. |
| Profil & Generate Existing → Saved Profile / Load Saved | `payroll_workspace.js` → GET/POST `/api/payroll/profile` → `payroll_employee_profiles` | Satu profil mutable per Employee, tanpa effective date/versi. |
| Generate | `payroll_workspace.js` → POST `/api/payroll/generate` → `_create_payroll_record` → `_canonical_payroll_authority` + `_calculate_payroll` → `payroll_engine.py` → `payroll` | Draft dapat dibuat bila Timesheet/Overtime dan periode memenuhi gate canonical. Policy Employee tidak dibaca. |
| Review & Riwayat | `payroll_setup_scope.js` → GET `/api/payroll/setup/review` → policy revisions | Menampilkan draft terbaru dan rincian; tidak ada aksi approval/activation. |

Referensi implementasi utama: `templates/dashboard/_payroll_design.html`, `_payroll_existing_profile.html`, `static/js/payroll_setup_scope.js`, `payroll_project_policy.js`, `payroll_workspace.js`, `services/payroll_setup_configuration.py`, `app.py`, dan `payroll_engine.py`. Otoritas Attendance mengikuti [ADR-005](../04-DECISIONS/ADR-005-attendance-payroll-authority.md). Dokumen [Payroll canonical](../05-MODULES/payroll.md) juga menyatakan Policy Employee masih DRAFT.

## Temuan prioritas

### PE-01 — P0 untuk cutover nasional — PPh21 Existing memakai estimasi tahunan sederhana

`payroll_engine.calculate_tax_pph21()` menghitung penghasilan tahunan perkiraan dari satu bulan × 12, tarif progresif, lalu membagi 12; override manual dapat mengganti hasil. Tidak ada TER bulanan, akumulasi YTD, rekonsiliasi masa pajak terakhir, atau bukti potong dalam jalur ini. Form Policy menyebut aturan TER tetapi revisinya tidak dibaca oleh Generate. Untuk pegawai tetap, DJP menerangkan TER digunakan pada masa selain masa terakhir dan Pasal 17 untuk masa terakhir; kalkulasi Existing ini tidak ekuivalen. **Dampak:** nominal pajak dan net pay draft bisa berbeda dari kewajiban pemotongan. Jangan perlakukan hasilnya sebagai perhitungan PPh21 final. [DJP, PMK 168/2023](https://www.pajak.go.id/id/siaran-pers/perhitungan-pph-21-lebih-mudah-berikut-ketentuannya); [penjelasan masa terakhir DJP](https://www.pajak.go.id/en/node/113258).

### PE-02 — P1 integritas sumber — Dua setup tampak satu flow, tetapi policy tidak mengendalikan Generate

Save Setup menyimpan `payroll_setup_employee_policy_revisions`; Saved Profile menyimpan `payroll_employee_profiles`. `_calculate_payroll()` membaca profil, setting pajak/BPJS global, dan authority Timesheet/Overtime, tanpa membaca revisi Policy Employee, matriks BPJS, atau treatment komponen. `Review & Riwayat` hanya membaca draft. **Reproduksi konseptual:** simpan perubahan rate/aturan BPJS Employee di Save Setup, reload, lalu Generate; nilai draft tersimpan tetapi bukan sumber hitung. Ini adalah batas arsitektur yang terdokumentasi, namun penempatan kedua form pada satu scope Employee berisiko membuat operator mengira Save Setup telah mengubah hasil Generate. Perlu label dan gate yang eksplisit sampai binding serta approval policy benar-benar dibuat.

### PE-03 — P1 integritas historis — Profil Existing tidak berversi menurut Site/periode

Schema `payroll_employee_profiles` menetapkan `UNIQUE(employee_id)` tanpa periode/effective date. POST profile memakai Site/periode untuk **otorisasi Assignment**, tetapi `_upsert_payroll_profile_for_employee()` memperbarui satu baris Employee. GET pada periode lama mengambil baris terbaru. **Reproduksi:** simpan profil A untuk Mei, ubah menjadi B saat melihat Juni, kembali ke Mei dan Load Saved; B dimuat. Snapshot payroll lama tersimpan dalam `payroll`, tetapi rerun draft Mei akan memakai profil B. Risiko meningkat saat Employee berpindah Site atau tarif berubah. Tentukan owner dan effective dating sebelum mengklaim setup per periode.

### PE-04 — P1 THR — nilai Generate dapat menyimpang dari dasar dan masa kerja

Form menerima `is_thr_period`, `tenure_months`, serta `thr_amount` manual. `calculate_thr()` memakai `salary_base × thr_base_multiplier × min(tenure_months/12,1)` atau override nominal, tanpa mengambil tanggal masuk, komponen tunjangan tetap, kalender hari raya, atau mencegah tenor di bawah satu bulan. Nominal dan tenor ini juga tidak tersimpan oleh Saved Profile. Aturan THR 2026 menetapkan pekerja dengan masa kerja minimal satu bulan berhak dan upah satu bulan/proposional menurut masa kerja; rujukan regulasinya memakai upah pokok ditambah tunjangan tetap. **Dampak:** draft THR bergantung pada input manual dan dapat kurang/lebih bayar. [SE Kemnaker 3/2026](https://jdih.kemnaker.go.id/peraturan/detail/2983/surat-edaran-menteri-ketenagakerjaan-nomor-3-tahun-2026); [Permenaker 6/2016](https://jdih.kemnaker.go.id/peraturan/detail/1207/peraturan-menteri-ketenagakerjaan-nomor-6-tahun-2016).

### PE-05 — P1 cakupan pajak — status PTKP legal tidak lengkap di form

Backend default mengenali `TK2` dan `TK3`, namun select `#payrollTaxStatus` hanya menawarkan `TK0`, `TK1`, `K0`–`K3`; kategori `K/I` belum didukung oleh normalisasi/default backend. Operator tidak dapat mengisi semua status relevan. Nilai tidak dikenal dinormalisasi menjadi kosong, sehingga pajak justru nonaktif pada kalkulasi profil. **Dampak:** cakupan pegawai nasional tidak lengkap dan salah input dapat meniadakan potongan. [Buku PPh21 DJP, tabel PTKP](https://www.pajak.go.id/sites/default/files/2024-01/Buku%20Cermat%20Pemotongan%20PPh%20Pasal%2021_0.pdf).

### PE-06 — P1 kontrol Generate — syarat Saved Profile hanya di browser

Browser menonaktifkan Generate sampai signature profil cocok dengan versi tersimpan. Namun POST `/api/payroll/generate` menerima `salary_base`, rate telat/absen, dan override pajak/THR langsung; route tidak mensyaratkan profil tersimpan atau kesamaan nilai dengan profil. Generate lalu mencoba sinkronisasi profil setelah draft dibuat dan kegagalan sinkronisasi dinyatakan nonfatal. **Dampak:** klien API/skrip atau tab lama dapat menghasilkan draft dari nilai yang belum melewati langkah Saved Profile yang UI janjikan. Gate Timesheet/Overtime dan akses Project tetap ada; ini bukan bypass otorisasi tersebut.

### PE-07 — P1/P2 deduction lifecycle — cicilan dan penalty adalah angka profil berulang

Field `loan`, `penalty`, `custom` masuk `default_deduction_json`, lalu dibaca setiap Generate dari profil global. Pada jalur ini tidak ada jadwal cicilan, saldo tersisa, tanggal mulai/akhir, persetujuan penalty, maupun stop condition. **Dampak:** potongan dapat terus terbawa ke setiap periode dan tidak dapat direkonsiliasi sebagai kewajiban/angsuran per Employee. Perlu ledger/otorisasi atau pembatasan eksplisit sebelum dipakai operasional.

### PE-08 — P2 auditability form Policy — alasan dan referensi utama tersembunyi

`#pdPolicyReason` berisi kalimat tetap dan `#pdPolicySource` tersembunyi. Service mensyaratkan reason dan bukti untuk `USER_CONFIRMED`, tetapi UI tidak memberi operator field untuk menulis alasan spesifik/bukti konfirmasi. Status policy juga tersembunyi dan default `UNRESOLVED`; nilai Project Schedule dapat diisi tanpa menjadi confirmed. **Dampak:** riwayat versi ada, tetapi alasan perubahan kurang informatif; status formal tidak dapat diselesaikan dari UI ini. Jangan menyebut Save Setup sebagai persetujuan kebijakan.

### PE-09 — P2 keterbacaan profil — input sementara tampak seperti bagian Saved Profile

THR Period, Tenure Months, THR Override, dan PPh21 Override berada di form yang sama dengan Saved Profile, tetapi payload Save hanya menyertakan parameter profil lain. Load Saved mengosongkan keempatnya. **Dampak:** operator dapat mengira override sudah disimpan ketika melihat `Log Saved`. Beri pemisahan visual dan status “hanya untuk Generate ini”, serta tampilkan override pada preview/review draft.

### PE-10 — P2 dokumentasi/status — label historis tidak sama dengan kondisi form saat ini

Application map masih menyebut `MANUAL OPERATOR/POLICY UAT PENDING`, sementara mode UAT pada UI telah dihapus. Ini drift dokumentasi status, bukan bukti bahwa policy/engine sudah production approved. Perbarui istilah lifecycle setelah product/finance menerima cutover.

### PE-11 — P2 validasi kontrak profil — Save dapat sukses untuk nilai yang Generate tolak

Input HTML `salaryBase` mensyaratkan minimum 1 dan Generate menolak `salary_base <= 0`, tetapi POST `/api/payroll/profile` hanya menolak nominal negatif. Klien API dapat menyimpan profil bergaji dasar nol; setelah Load Saved, status dapat menunjukkan `Log Saved` sementara Generate gagal. `_payroll_component_payload()` juga mengubah komponen invalid/negatif menjadi nol tanpa error field yang dapat ditindaklanjuti. Samakan validasi backend Save dengan kontrak Generate dan tampilkan kegagalan per field.

## Hal yang sudah terjaga / tidak ditemukan

- Selector Employee memakai cohort Assignment bertanggal untuk `sites.id`, dan API scope menolak Employee/Site lain pada tes Project.
- Attendance panel membedakan check-in observasional dari hasil final; Generate memakai approved/locked Timesheet dan approved Overtime, bukan angka check-in panel.
- Policy Employee memiliki revision append, optimistic version, idempotency key, dan batas tenant/Site/Employee; Review menandai seluruh nilai sebagai draft.
- Inventaris terbatas route terkait form menunjukkan `/api/payroll/setup/policy`, `/api/payroll/profile`, dan `/api/payroll/generate` sebagai owner terpisah, bukan dekorator route ganda. Belum dilakukan inventory lengkap blueprint/runtime untuk membuktikan tidak ada path ganda di seluruh aplikasi.

## Verifikasi dan batas

`python -m pytest -q` pada empat tes terarah: **4 PASS, 0 FAIL, 0 SKIP** (`test_project_period_policy_form_saves_draft_and_reload`, `test_employee_policy_save_is_employee_scoped_and_reviewable`, `test_guide_profile_generate_persists_fields_and_canonical_overtime`, `test_scoped_generate_keeps_official_authority_and_historical_site`). Browser Playwright pada fixture disposable mencakup Save/Load Policy Employee dan Saved Profile→Generate. Audit belum menjalankan simulasi nominal statutory lintas kategori, perpindahan Site antarperiode, THR tahunan, akses client_admin, atau responsive lengkap. Tidak ada koneksi production.

## Rekomendasi tahap berikutnya

**Prioritas P0, membutuhkan keputusan dan persetujuan business policy:** tetapkan kontrak kalkulasi PPh21/THR/BPJS yang disetujui, sumber Compensation efektif, serta lifecycle Policy Employee (draft→review→approved→snapshot), lalu implementasikan binding versioned policy ke Generate dengan tes rekonsiliasi pada data sintetis. Sampai itu selesai, pakai Existing Payroll hanya sebagai alur terbatas yang hasil pajak/THR-nya ditinjau manual; jangan promosikan setup Employee sebagai kalkulasi payroll nasional final.

## Tindak lanjut lokal, 27 Oktober 2026

Atas permintaan berikutnya, perbaikan yang tidak membutuhkan keputusan formula atau perubahan owner telah diterapkan di worktree:

- **PE-02, PE-03, PE-04, PE-07, PE-09 — mitigasi UI:** Policy diberi keterangan bahwa revisinya draft dan tidak mengubah Generate Existing. Profil menyebut satu Employee lintas periode; input THR/PPh21 satu kali dipisah dari Saved Profile; potongan loan/penalty diberi peringatan berulang. Struktur data dan rumus tetap sesuai kontrak saat ini, sehingga risiko substantif temuan masih **OPEN**.
- **PE-05 — parsial:** pilihan `TK2`/`TK3` yang sudah dikenali backend ditambahkan; kode PTKP tak dikenal kini ditolak. Kategori `K/I` dan metode pajaknya masih **OPEN** hingga kontrak statutory diputuskan.
- **PE-08 — selesai untuk audit trail input:** alasan revisi wajib diisi operator dan dikosongkan setelah Save/Load; referensi bukti dapat diisi. Status konfirmasi/approval tetap **OPEN**.
- **PE-10 — selesai untuk status aktif:** dokumentasi current-state, module status, application map, dan Payroll canonical kini memakai istilah penerimaan operator/kebijakan; arsip bukti historis tidak diubah.
- **PE-11 — selesai:** API profil menolak gaji dasar nol, nilai tidak terbatas, komponen invalid/negatif, dan kode PTKP tak dikenal. Save browser memvalidasi hanya field profil, sehingga input Generate satu kali tidak memblokir penyimpanan profil.
- **PE-01 dan PE-06 tetap OPEN:** perubahan PPh21 adalah keputusan statutory/produk; pemaksaan Saved Profile di endpoint Generate mengubah consumer lain (`static/js/client_dashboard.js`) dan memerlukan keputusan kompatibilitas. Tidak ada bypass baru pada gate Timesheet/Overtime.

Verifikasi sesudah perubahan: `python -m pytest -q tests/test_payroll_design_browser.py tests/test_payroll_workspace_browser.py tests/test_payroll_project_scope.py` menghasilkan **54 PASS, 0 FAIL, 0 SKIP** pada fixture/database disposable. Percobaan awal memberi 1 kegagalan test selector karena form kini memiliki grid bukti kedua; selector tes diperjelas dan seluruh suite lulus pada rerun. `python -m py_compile app.py`, `node --check` untuk dua JS yang berubah, dan `git diff --check` terbatas pada file task juga lulus. `git diff --check` seluruh worktree masih menunjukkan blank line EOF di `static/css/dashboard.css`, yaitu perubahan lain yang sudah ada sebelum audit ini dan tidak disentuh. Angka empat PASS di bagian sebelumnya adalah baseline audit sebelum perbaikan.
