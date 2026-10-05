---
title: Register Pertanyaan dan Pengesahan Keputusan Payroll GMI
document_type: reference
status: ACTIVE
module: payroll
owner: payroll
last_verified: 2026-10-05
verified_against_commit: worktree
supersedes: []
code_references:
  - services/payroll_components.py
  - services/payroll_compensation.py
  - services/payroll_readiness.py
  - services/payroll_matrix.py
  - payroll_engine.py
---

# Register pertanyaan dan pengesahan keputusan Payroll GMI

Untuk mengikuti urutan pemasangan, mulai dari
[peta enam tahap pada roadmap utama](../../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#mulai-di-sini--peta-pemasangan-payroll-gmi).
Register ini dibuka ketika memerlukan keputusan/fakta suatu tahap; bukan roadmap
tambahan dan bukan syarat menjawab seluruh pertanyaan sekaligus.

Tanggal konsolidasi: **27 September 2026**. Dokumen ini mengumpulkan pertanyaan yang
menentukan rancangan Payroll, keputusan yang sudah diterima, dan pengesahan yang
masih diperlukan. Gunakan sebagai satu lembar kerja diskusi owner/operator.

**Keputusan arah POL-01 sampai POL-11 sudah diterima. Detail formula, fakta sumber,
statutory validation, hasil rekonsiliasi nyata, dan aktivasi belum otomatis disahkan.**
Jawaban yang sudah disetujui tidak perlu diminta ulang. Perubahan keputusan harus
menyebut ID, alasan, versi dan tanggal efektif; jangan menimpa history persetujuan.

**Update 4 Oktober 2026:** tersedia [rancangan modul dan usulan jawaban untuk seluruh
74 butir terbuka](gmi-payroll-design-and-proposed-answers.md), berdasarkan workbook
yang diberikan kembali dan referensi resmi/praktik umum. Gunakan proposal tersebut
untuk membaca jawaban desain konkret ketika operator belum tersedia. Penanda W/R/S/L/F
memisahkan bukti file, kontrak repo, usulan standar, regulasi, dan fakta aktual yang
belum dapat diisi. Status pengesahan di register ini tetap mengikuti acceptance
yang benar-benar tersedia; usulan jawaban tidak otomatis DISETUJUI.

**Kelanjutan P0, 4 Oktober 2026:** instruksi owner “lanjut bantu jalankan P0”
mengotorisasi persiapan lokal. [Spesifikasi H v0.1 dan reference pack I](gmi-payroll-p0-formula-specification.md)
memuat kamus 27 komponen, default formula yang diuji dan source manifest. Ini
checkpoint DRAFT_REFERENCE, bukan blanket sign-off P01-Q1 sampai REL-Q6. Status
butir di bawah tetap sesuai evidence/acceptance aktual; operator tidak diperlukan
untuk menyusun draft, tetapi fakta nyata dan statutory acceptance tidak boleh
diciptakan. Catalog runtime tetap PROPOSED dan Formula Gate BLOCKED.

## Sumber dan batas authority

- [Decision log owner 27 September](../../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#owner-direction-decisions--pol-01pol-11-2026-09-27), [closure Batch 2](../../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#batch-2-closure--2026-09-27), dan [finalisasi precedence/approver](../../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#finalisasi-pol-02--precedence-dan-approver).
- [Operator answer sheet](../../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#batch-3--operator-answer-sheet-and-implementation-boundary) dan [sepuluh golden cases](../../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#batch-3--i-reconciliation-case-register).
- [Foundation review/workbook evidence](../../07-EVIDENCE/payroll-enterprise-review-2026-09-26.md): sumber observasi, bukan pengesahan arti bisnis atau kebenaran formula Excel.
- [Payroll canonical](../../05-MODULES/payroll.md) dan [ADR-005](../../04-DECISIONS/ADR-005-attendance-payroll-authority.md): authority implementasi. Register ini tidak menggantikan keduanya dan tidak membuat roadmap/owner domain baru.
- [Deferred Payroll decisions untuk Duty Coverage](../../06-EXECUTION/active-roadmaps/duty-coverage-compensation.md#deferred-pr--audit-dan-keputusan-payroll): dependency yang tetap dimiliki roadmap tersebut.

Baseline konsolidasi 27 September memakai audit `PAYROLL 16 - 15 (1).xlsx` yang
sudah tercatat. Checkpoint 4 Oktober memakai `PAYROLL 16 - 15.xlsx` yang diberikan
kembali; fingerprint/locator dan batasnya ada pada
[evidence workbook 4 Oktober](../../07-EVIDENCE/gmi-payroll-workbook-review-2026-10-04.md).
Register tidak menyalin data personal. Dahulukan evidence workbook ketika memberi
rekomendasi; jika tidak cukup, nyatakan bahwa rekomendasi adalah usulan desain,
bukan fakta GMI. Standar umum tidak dapat menentukan tahun target, nominal rate,
akun approver, atau saldo aktual.

## Cara membaca status dan mengisi jawaban

| Status | Makna |
|---|---|
| DISETUJUI | Keputusan arah/kontrak yang dinyatakan di kolom jawaban sudah diterima owner; tidak membuktikan aktivasi runtime. |
| MENUNGGU OPERATOR | Fakta, definisi bisnis, parameter, atau contoh angka belum diberikan/disahkan. |
| MENUNGGU VALIDASI | Penerapan pajak/BPJS membutuhkan sumber resmi periode target dan review pihak berwenang; bukan pilihan bebas operator. |
| MENUNGGU HASIL | Cakupan kasus sudah diterima, tetapi hasil independen dan rekonsiliasi belum disahkan. |
| BELUM DIOTORISASI | Migration/production activation memerlukan izin target dan tindakan yang eksplisit. |
| DEFERRED | Pengesahan dependency ditunda sampai prerequisite operasional terpenuhi. |

Setiap baris memiliki ID stabil untuk jawaban. Penanggung jawab yang disebut adalah
**fungsi yang perlu menjawab/review**, bukan penunjukan akun aktual. Kolom jawaban
terbuka sengaja kosong secara substansi; penerimaan rekomendasi terdahulu tidak boleh
ditafsirkan sebagai penerimaan angka/akun yang belum tersedia.

## Scope rilis pertama untuk peta owner

Bagian ini merangkum paket pengembangan dan kebutuhan aktivasi pada register yang
sama. **Koreksi owner 4 Oktober 2026: bangun modul draft yang bisa disesuaikan;
dua skema bersama; Head Office konteks utama, SII referensi outsourcing. Data
kehadiran belum tersedia dan bukan prerequisite pembangunan.** Keputusan detail
tetap memakai ID existing; mandat drafting tidak mengesahkan nominal/statutory
aktual atau seluruh jawaban proposal.

| Isi scope | Ringkasan sekarang / yang perlu dicatat | Rujukan keputusan existing |
|---|---|---|
| Target periode | Draft bebas memilih bulan untuk contoh; default September 2026 bukan periode gaji aktual. Tahun/masa aktual dilengkapi sebelum validasi statutory/aktivasi. | P01-Q1 |
| Site dan kelompok pegawai | Head Office untuk mencoba modul; SII contoh pola outsource berdasarkan arahan owner dan workbook. Tidak membuat peserta atau mapping ID nyata. Site/Project/Branch adalah satu penempatan canonical; Client terpisah. | P01-Q1/Q2/Q5, P02-Q1/Q6 |
| Skema dan basis upah | Bangun cutoff16–15/payday30 dan kalender/payday10 bulan berikutnya sekaligus; MONTHLY/DAILY configurable. Mapping Site dan tanggal berlaku aktual menyusul. | P01-A1/A2/A3/A6, P01-Q1/Q2, P02-Q1/Q3 |
| Komponen/transaksi applicable | Representasikan 27 kode; defaults draft bisa diubah. Preview awal menyediakan 11 earning, kasbon/potongan dan alokasi THR/Wagely; statutory tetap belum dikonfigurasi. Applicability aktual diverifikasi sebelum net final. | P02-Q3, P03-Q1/Q2, P06/P07/P08/P09/P10 |
| Sumber approved | Pembangunan memakai input/fixture sintetis. Integrasi aktual tetap mengikuti approved Timesheet/locked Overtime, rate/Finance/statutory/YTD/ledger sah; data belum ada tidak menahan drafting. | P02-Q1/Q6, P04, P08/P09/P10, REC |
| Pembuat dan pemeriksa | Role/guard existing dipertahankan; workflow draft dirancang dengan akun fixture. Akun aktual dan pemisahan maker/approver diverifikasi sebelum pemakaian. | GOV-Q1/Q2/Q3 |
| Jalur operator | Mulai melalui **Global Payroll → Rancangan & Simulasi**. Project memakai entrypoint canonical existing ketika diperlukan; tidak membentuk owner/engine baru. | [Kontrak runtime Payroll](../../05-MODULES/payroll.md), [Project entrypoint Payroll](../../06-EXECUTION/active-roadmaps/project-workspace.md#11-phase-f--payroll); scope Phase O |
| Yang ditunda | Pemakaian data/pembayaran nyata, pengesahan applicable rules, UAT/aktivasi menunggu sumber dan otorisasi target. Bank langsung, GL/invoice, analytics dan perluasan workspace bukan paket draft sekarang. | REL-Q1/Q2, DEP; accepted release scope H/O |

Pengembangan berikut memakai defaults draft tanpa meminta 74 jawaban terlebih dulu.
Status MENUNGGU/UNKNOWN pada fakta nominal, saldo, kepesertaan dan pembayaran
merujuk **kesiapan operasional**, bukan larangan membangun modul. Tidak perlu
mengulang keputusan yang sudah DISETUJUI.

Penerimaan paket mencatat **scope/version, ID keputusan applicable, hal yang masih
BLOCKED/ditunda beserta alasan, reviewer dan tanggal penerimaan**. Gunakan form
pengesahan existing di akhir register. Batas rilis diterima belum berarti Formula
Gate PASS, UAT selesai atau deployment diotorisasi.

## GMI-POL-01 — Periode, payday, dan lifecycle

Penjawab/reviewer detail: operator Payroll, HR dan owner policy; masa pajak dirujuk ke POL-10.

| ID | Pertanyaan pengesahan | Jawaban/keputusan tercatat | Status |
|---|---|---|---|
| P01-A1 | Periode cutoff dan payday apa yang digunakan? | Tanggal 16 bulan sebelumnya–15 bulan payroll, dibayar tanggal 30 bulan payroll. | DISETUJUI |
| P01-A2 | Periode kalender dan payday apa yang digunakan? | Tanggal 1–akhir bulan payroll, dibayar tanggal 10 bulan berikutnya. | DISETUJUI |
| P01-A3 | Skema ditetapkan berdasarkan apa? | Default per canonical Site. Employee exception kompensasi tidak otomatis berarti boleh override pay-cycle per Employee. | DISETUJUI |
| P01-A4 | Bagaimana payday weekend/libur? | Hari kerja sebelumnya. | DISETUJUI |
| P01-A5 | Apakah earning period, scheduled payday, actual settlement dan masa pajak disamakan? | Dicatat terpisah. | DISETUJUI |
| P01-A6 | Bagaimana tahun dan perubahan skema dikelola? | Tahun/periode eksplisit; perubahan effective-dated untuk run berikutnya, bukan menebak tahun dari nama bulan Excel. | DISETUJUI |
| P01-A7 | Bagaimana joiner/leaver/rehire dan perubahan tengah periode? | Hari kalender eligible; final payroll saat berhenti; rehire episode kerja baru; Site/Position/rate mengikuti rentang efektif. | DISETUJUI |
| P01-Q1 | Tahun/bulan target pertama dan skema masing-masing Site mulai kapan? | Belum ditetapkan secara aktual. Label tahun workbook bercampur dan tidak cukup menjadi authority. | MENUNGGU OPERATOR |
| P01-Q2 | Bagaimana interval transisi antar-skema agar tidak ada hari terlewat/dibayar dua kali? | Perlu tanggal cutover dan contoh periode transisi. | MENUNGGU OPERATOR |
| P01-Q3 | Februari tanpa tanggal 30 memakai tanggal berapa; bulan 31 hari tetap tanggal 30 atau akhir bulan? | Belum disahkan. | MENUNGGU OPERATOR |
| P01-Q4 | Kalender hari kerja/libur bank mana yang menentukan pergeseran pembayaran? | Perlu sumber kalender dan scope berlakunya. | MENUNGGU OPERATOR |
| P01-Q5 | Tanggal masuk/keluar inklusif atau tidak; bagaimana jeda rehire dan status paid/unpaid memengaruhi hari eligible? | Perlu aturan batas tanggal dan contoh episode aktual yang disanitasi; formula terkait P02-Q2/Q3. | MENUNGGU OPERATOR |

## GMI-POL-02 — Kompensasi, prorata, override, dan pembulatan

Penjawab/reviewer detail: Payroll, HR dan owner kompensasi. Akun approver: GOV di bawah.

| ID | Pertanyaan pengesahan | Jawaban/keputusan tercatat | Status |
|---|---|---|---|
| P02-A1 | Sumber rate utama apa? | Approved Site + Position dengan tanggal berlaku; Site = lokasi operational canonical. | DISETUJUI |
| P02-A2 | Kapan Employee exception mengungguli baseline? | Hanya komponen yang disebut, scope/interval sesuai, mereferensikan baseline version dan approval. Tanpa exception applicable, gunakan baseline. | DISETUJUI |
| P02-A3 | Bagaimana movement, perubahan baseline dan kandidat tumpang tindih? | Effective-date slices; exception perlu review/reapproval saat baseline berubah; same-tier overlap diblokir walau nominal sama; supersession eksplisit. | DISETUJUI |
| P02-A4 | Bolehkah missing/conflict rate memakai override? | Manual override dengan reason, source, effective date, audit dan independent approval. Tidak ada fallback otomatis ke profil lama. Detail mekanisme Q4 masih terbuka. | DISETUJUI |
| P02-A5 | Dasar prorata dan representasi uang apa? | Hari kalender eligible; Decimal; pembulatan di batas komponen/statutory. | DISETUJUI |
| P02-A6 | Apakah perubahan master menghitung ulang payroll approved? | Tidak; hasil approved historis mempertahankan original snapshot. | DISETUJUI |
| P02-Q1 | Rate card approved mana, nominal/unit/currency apa, komponen apa, dan berlaku kapan untuk setiap Site + Position/exception? | Perlu sumber approved dan referensi versinya; data nyata disimpan di tempat berizin. | MENUNGGU OPERATOR |
| P02-Q2 | Apakah denominator seluruh hari kalender earning period? | Contoh sintetis untuk disahkan: Rp3.100.000 × 15/31 = Rp1.500.000. Persetujuan hari eligible belum mengesahkan formula ini. | MENUNGGU OPERATOR |
| P02-Q3 | Komponen mana diprorata, dibayar penuh, atau berbasis hari/shift; bagaimana mencegah double deduction unpaid? | Perlu aturan per komponen, termasuk batas slice dan pembulatan hasil slice. | MENUNGGU OPERATOR |
| P02-Q4 | Missing baseline diperbaiki dengan approved baseline baru atau standalone override? Bagaimana konflik diselesaikan, scope dan durasinya? | Runtime masih membutuhkan baseline. Arah override belum mengizinkan bypass guard baseline/conflict/tenant. | MENUNGGU OPERATOR |
| P02-Q5 | Berapa precision, rounding mode dan tahap pembulatan setiap komponen serta total? | Khusus draft PMR 2026-09: pengguna mengikuti rekomendasi half-up IDR pada hasil akhir earning non-statutory, presisi antara dipertahankan (5 Oktober). Excel menampilkan tanpa desimal tetapi tidak memakai ROUND. Pembulatan statutory, total serta formula production tetap perlu validasi; [evidence](../../07-EVIDENCE/payroll-pmr-configuration-2026-10-05.md). | PILIHAN DRAFT PERIODE; VALIDASI LANJUT |
| P02-Q6 | Jika sumber Position/Assignment/episode tidak lengkap atau ambigu, siapa memperbaiki dan bukti apa untuk membuka blocker? | Perlu SOP penyelesaian upstream; override rate tidak menggantikan identity/employment authority. | MENUNGGU OPERATOR |

## GMI-POL-03 — FIX OT dan tunjangan

Penjawab/reviewer: HR/Payroll; Tax/Finance untuk klasifikasi statutory.

| ID | Pertanyaan pengesahan | Jawaban/keputusan tercatat | Status |
|---|---|---|---|
| P03-A1 | Apakah FIX OT sama dengan actual Overtime? | FIX OT adalah fixed allowance terpisah dari actual approved Overtime. | DISETUJUI |
| P03-Q1 | Siapa eligible untuk FIX OT, position/daily/shift/transport allowance, dan apa dokumen dasarnya? | Perlu kamus komponen dan scope penerima. | MENUNGGU OPERATOR |
| P03-Q2 | Dibayar penuh, prorata, atau quantity × rate; bagaimana absence/joiner/leaver/movement memengaruhinya? | Perlu formula dan contoh per komponen, merujuk aturan P02. | MENUNGGU OPERATOR |
| P03-Q3 | Komponen mana masuk basis pajak, BPJS dan THR? | Perlu klasifikasi yang disahkan dan validasi aturan applicable. | MENUNGGU VALIDASI |

## GMI-POL-04 — Unit dan formula lembur

Penjawab/reviewer: Payroll, HR/Overtime dan pihak validasi statutory.

| ID | Pertanyaan pengesahan | Jawaban/keputusan tercatat | Status |
|---|---|---|---|
| P04-A1 | Apakah AE otomatis dikonversi menjadi jam? | Tidak; preserve unit sumber dan gunakan divisor/multiplier policy eksplisit. | DISETUJUI |
| P04-A2 | Sumber lembur payable apa? | Approved Overtime dalam locked period melalui authority ADR-005; Payroll tidak menghitung ulang dari raw Attendance. | DISETUJUI |
| P04-Q1 | AE berlabel hari berarti hari lembur, shift atau satuan lain; apa arti divisor N/K dan variasi formula AF/AG? | Label/formula Excel belum membuktikan makna bisnis. | MENUNGGU OPERATOR |
| P04-Q2 | Apa basis upah, divisor, multiplier, rounding dan dasar kontraktual/regulasi yang berlaku? | Perlu memisahkan company calculation dari statutory computation. | MENUNGGU VALIDASI |
| P04-Q3 | Formula manual/eksternal mana sah dan bagaimana selisih terhadap approved upstream dijelaskan? | Perlu source owner, versi dan reconciliation reason. | MENUNGGU OPERATOR |

## GMI-POL-05 — Ketidakhadiran

Penjawab/reviewer: HR/Leave dan operator Payroll.

| ID | Pertanyaan pengesahan | Jawaban/keputusan tercatat | Status |
|---|---|---|---|
| P05-A1 | Siapa menentukan paid/unpaid SK/I/C/A? | Canonical Leave/Timesheet policy; unknown status memblokir deduction. | DISETUJUI |
| P05-Q1 | Apa arti tepat setiap kode SK/I/C/A, paid/unpaid-nya, syarat dan dokumen pendukung? | Perlu mapping policy version; tidak boleh menganggap seluruh sakit/izin dipotong. | MENUNGGU OPERATOR |
| P05-Q2 | Potongan memakai hari/jam/partial day, basis pokok/tunjangan apa, formula dan rounding bagaimana? | Perlu aturan serta contoh tiap status; sinkron dengan P02-Q3 agar tidak dipotong dua kali. | MENUNGGU OPERATOR |
| P05-Q3 | Bagaimana absence pada periode joiner/leaver/rehire diperlakukan? | Perlu contoh pertemuan employment eligibility dan leave policy. | MENUNGGU OPERATOR |

## GMI-POL-06 — THR dan settlement

Penjawab/reviewer: Payroll, HR, Finance dan Tax.

| ID | Pertanyaan pengesahan | Jawaban/keputusan tercatat | Status |
|---|---|---|---|
| P06-A1 | Bagaimana earning THR dan pembayaran sebelumnya dicatat? | THR run/payment terpisah dengan linked settlement reference; tidak menghapus earning atau membayar cash dua kali. | DISETUJUI |
| P06-Q1 | Apa makna AA dan AL: pembayaran sebelumnya, offset run lain atau koreksi? | Nilai sama pada pasangan kolom bukan bukti pembayaran. | MENUNGGU OPERATOR |
| P06-Q2 | Apa referensi, tanggal, nominal settlement dan sisa kewajiban; bagaimana reversal ditelusuri? | Perlu bukti Finance dan hubungan transaksi asal. | MENUNGGU OPERATOR |
| P06-Q3 | Apa basis upah, tenure, eligibility dan perlakuan joiner/leaver/rehire untuk THR? | Perlu policy dan validasi statutory untuk target periode. | MENUNGGU VALIDASI |
| P06-Q4 | Bagaimana perlakuan dan masa pajak THR, termasuk pembayaran terpisah/terdahulu? | Perlu review Tax, merujuk P10. | MENUNGGU VALIDASI |

## GMI-POL-07 — Less Salary, Other, dan Medical

Penjawab/reviewer: Payroll/Finance; Tax untuk treatment.

| ID | Pertanyaan pengesahan | Jawaban/keputusan tercatat | Status |
|---|---|---|---|
| P07-A1 | Bagaimana label adjustment ambigu dimodelkan? | Typed one-time adjustment dengan sign, tax treatment, source dan approval eksplisit. | DISETUJUI |
| P07-Q1 | Apa arti Less Salary yang ditambahkan di AC: kekurangan bayar, koreksi atau lainnya? | BACKPAY_CANDIDATE masih kandidat, bukan pengesahan arti final. | MENUNGGU OPERATOR |
| P07-Q2 | Jenis transaksi apa yang tergabung pada Other/Lain Lain; Medical reimbursement berbukti atau allowance? | Perlu pemisahan jenis bisnis. | MENUNGGU OPERATOR |
| P07-Q3 | Untuk tiap jenis, apa sign, earning period, settlement period, sumber dan approval; ada transaksi berulang yang harus dipisah dari adjustment? | Perlu kamus transaksi dan contoh, bukan inferensi dari judul kolom. | MENUNGGU OPERATOR |
| P07-Q4 | Apa taxable treatment dan alasan Other memengaruhi basis pajak pada Excel? | Perlu validasi; formula Excel bukan pembenaran otomatis. | MENUNGGU VALIDASI |

## GMI-POL-08 — Kasbon, REG, Wagely, dan potongan lain

Penjawab/reviewer: Payroll/Finance dan owner kewajiban terkait.

| ID | Pertanyaan pengesahan | Jawaban/keputusan tercatat | Status |
|---|---|---|---|
| P08-A1 | Apakah scalar potongan Excel cukup menjadi authority? | Tidak; perlu ledger, consent, installment schedule, settlement dan reversal evidence. Missing ledger bukan saldo nol. | DISETUJUI |
| P08-Q1 | Apa definisi REG dan siapa owner/source-of-record tiap Loan/Kasbon/Wagely/Other? | Makna REG belum definitif; pisahkan kewajiban internal dan eksternal. | MENUNGGU OPERATOR |
| P08-Q2 | Apa saldo awal, cicilan terotorisasi, jadwal dan bukti consent masing-masing kewajiban? | Perlu referensi approved; deklarasi nihil eksplisit bila tidak ada kewajiban. | MENUNGGU OPERATOR |
| P08-Q3 | Bagaimana cicilan bersamaan, batas potongan dan net negatif ditangani? | Perlu treatment yang disahkan, termasuk urutan/penundaan bila relevan. | MENUNGGU OPERATOR |
| P08-Q4 | Bagaimana sisa utang saat berhenti, pembatalan, settlement dan reversal ditangani? | Perlu referensi transaksi asal, authority dan contoh hasil saldo. | MENUNGGU OPERATOR |

## GMI-POL-09 — BPJS

Penjawab/reviewer: HR/Payroll/Finance dan pihak yang berwenang memvalidasi program.

| ID | Pertanyaan pengesahan | Jawaban/keputusan tercatat | Status |
|---|---|---|---|
| P09-A1 | Bagaimana program dan kontribusi dimodelkan? | Pisahkan JKK/JKM/JHT/JP/Kesehatan serta employee/employer share; versioned base/rate/cap/risk/effective policy. | DISETUJUI |
| P09-Q1 | Program apa yang diikuti, kepesertaan/exemption mana yang berlaku dan mulai kapan? | Perlu fakta aktual, bukan inferensi dari aggregate U/AP. | MENUNGGU OPERATOR |
| P09-Q2 | Komponen mana menjadi wage base, berapa rate/share/cap/floor applicable untuk periode target? | Perlu sumber resmi, versi, effective dates dan review berwenang. | MENUNGGU VALIDASI |
| P09-Q3 | Apa kelas risiko JKK yang benar-benar ditetapkan untuk kegiatan/perusahaan target? | Perlu bukti penetapan; jangan menebak dari jabatan karyawan. | MENUNGGU VALIDASI |
| P09-Q4 | Bagaimana perubahan membership/upah di tengah periode dan rounding per program diterapkan? | Perlu treatment applicable dan contoh hitung. | MENUNGGU VALIDASI |

## GMI-POL-10 — Pajak, TER, YTD, dan masa terakhir

Penjawab/reviewer: operator Payroll, Tax dan Finance.

| ID | Pertanyaan pengesahan | Jawaban/keputusan tercatat | Status |
|---|---|---|---|
| P10-A1 | Sumber identity/PTKP dan history apa? | Employee Finance canonical; Payroll immutable version snapshot; konflik tidak dipilih diam-diam. | DISETUJUI |
| P10-A2 | Bagaimana tax-year/TER/YTD/final dikelola? | Tahun kalender eksplisit, versioned rules, YTD dengan provenance; TER bila applicable pada non-final dan rekonsiliasi masa terakhir Desember/berhenti sesuai fakta dan ketentuan. | DISETUJUI |
| P10-A3 | Apa arah tax recognition? | Pembayaran/settlement, dengan validasi Tax. Bukan pengesahan bahwa tanggal bank selalu satu-satunya penentu masa pajak. | DISETUJUI |
| P10-Q1 | Gross, net atau gross-up berlaku bagi kelompok mana dan mulai kapan? | Khusus draft PT. PRIMA MAKMUR BITUNG 16 Agustus–15 September 2026: pengguna mengikuti rekomendasi Gross (5 Oktober), inferensi PPh21 masuk potongan pada Masterdata!AU7/AV7/AW7. Contract/subject/PTKP/TER/YTD dan statutory per employee tetap perlu validasi; [evidence](../../07-EVIDENCE/payroll-pmr-configuration-2026-10-05.md). | PILIHAN DRAFT PERIODE; VALIDASI LANJUT |
| P10-Q2 | Apa identity, klasifikasi subjek, PTKP dan tanggal berlaku yang terverifikasi; bagaimana konflik profil diselesaikan? | Perlu source version dan reviewer data. | MENUNGGU OPERATOR |
| P10-Q3 | Tabel/aturan TER versi mana applicable untuk tahun/subjek target, termasuk kategori dan batasnya? | Perlu sumber resmi dan review Tax; tidak memakai fallback unknown menjadi pajak nol. | MENUNGGU VALIDASI |
| P10-Q4 | Apa taxable treatment per komponen, kontribusi perusahaan, THR, adjustment dan reimbursement? | Perlu kamus komponen yang divalidasi. | MENUNGGU VALIDASI |
| P10-Q5 | Apa sumber YTD penghasilan/potongan, termasuk riwayat sebelum bergabung/rehire bila relevan? | Perlu fakta dan provenance; treatment mengikuti review Tax, bukan asumsi penggabungan. | MENUNGGU OPERATOR |
| P10-Q6 | Kapan final period, bagaimana rekonsiliasi kurang/lebih potong, serta rounding dan penyelesaiannya? | Perlu fakta lifecycle, aturan applicable dan contoh hasil. | MENUNGGU VALIDASI |
| P10-Q7 | Masa pajak pembayaran terlambat, di muka atau sudah terutang ditentukan bagaimana? | Perlu validasi saat terutang/diterima/diperoleh; scheduled/actual settlement tidak otomatis cukup. | MENUNGGU VALIDASI |

## GMI-POL-11 — Integritas sumber dan identitas run

Penjawab/reviewer: operator Payroll dan Finance/source owner.

| ID | Pertanyaan pengesahan | Jawaban/keputusan tercatat | Status |
|---|---|---|---|
| P11-A1 | Bagaimana duplicate/error/external source ditangani? | Quarantine, source/run identity eksplisit; tidak ada latest-wins, auto-dedup atau overwrite manual tanpa authority. | DISETUJUI |
| P11-Q1 | Duplicate mana salah dan mana split/multi-run/koreksi sah; apa identitas serta lineage run-nya? | Perlu klasifikasi dan hubungan run awal/tambahan/koreksi. | MENUNGGU OPERATOR |
| P11-Q2 | Referensi eksternal/file versi mana sah dan siapa source owner-nya? | Perlu sumber yang dapat ditelusuri; external value tidak otomatis accepted. | MENUNGGU OPERATOR |
| P11-Q3 | Apa alasan dan bukti nilai manual termasuk AW/net-pay; bagaimana error reference diselesaikan? | Perlu source replacement/correction dan audit. | MENUNGGU OPERATOR |
| P11-Q4 | Bukti serta pengesah apa yang melepaskan data dari quarantine? | Perlu kriteria penerimaan dan hasil rekonsiliasi. | MENUNGGU OPERATOR |

## GOV — Penanggung jawab dan approval aktual

| ID | Pertanyaan pengesahan | Jawaban/keputusan tercatat | Status |
|---|---|---|---|
| GOV-A1 | Berapa tahap approval kompensasi dan siapa boleh approve? | Satu final approval oleh penanggung jawab HR/Payroll independen yang ditunjuk eksplisit tenant; maker/manage tidak otomatis approver. | DISETUJUI |
| GOV-A2 | Bolehkah creator, submitter, editor material atau beneficiary menyetujui revision sendiri? | Tidak; tidak ada automatic Admin/Owner fallback atau self-takeover. | DISETUJUI |
| GOV-A3 | Bolehkah approver mengubah nominal saat approve? | Tidak; perubahan material perlu revision/resubmit. Approval mengikat exact revision, scope, baseline dan tanggal efektif. | DISETUJUI |
| GOV-A4 | Apakah approval master sekaligus mengizinkan payroll run/pembayaran? | Tidak; domain approval dan payment authorization tetap terpisah. | DISETUJUI |
| GOV-Q1 | Akun internal maker/approver mana, scope tenant/Site/Employee apa dan masa penugasan kapan? | Belum ada penetapan akun aktual. Masukkan melalui setup berizin, tanpa credential di Markdown. | MENUNGGU OPERATOR |
| GOV-Q2 | Siapa pengganti independen saat approver tidak tersedia/konflik/revoked? | Penugasan eksplisit diperlukan; tanpa pengganti sah tetap blocked. | MENUNGGU OPERATOR |
| GOV-Q3 | Siapa berwenang mengesahkan kamus komponen, statutory review dan hasil UAT/reconciliation? | Perlu penanggung jawab aktual dan referensi sign-off; tidak otomatis sama dengan approver kompensasi. | MENUNGGU OPERATOR |

## REC — Sepuluh golden reconciliation cases

Cakupan sepuluh kasus berikut diterima. Synthetic arithmetic bukan expected result
independen dan tidak membuktikan rekonsiliasi workbook nyata.
Penjawab/reviewer: operator Payroll, Finance, Tax untuk statutory cases, dan owner penerima.

| ID | Kasus dan pertanyaan pengesahan hasil | Status |
|---|---|---|
| REC-A1 | Apakah cakupan sepuluh kategori golden cases diterima? Ya; hasil angka masih memerlukan pengesahan. | DISETUJUI |
| REC-01 | Normal 16–15: apakah tanggal, approved rate, komponen dan net sesuai expectation independen? | MENUNGGU HASIL |
| REC-02 | Kalender: apakah batas bulan, payday bulan berikutnya dan pergeseran libur sesuai? | MENUNGGU HASIL |
| REC-03 | Joiner: apakah tanggal inklusif, numerator/denominator dan unpaid tidak mengurangi dua kali? | MENUNGGU HASIL |
| REC-04 | Leaver/rehire: apakah episode, final payroll, YTD provenance dan final tax benar? | MENUNGGU HASIL |
| REC-05 | Perubahan Site/Position/rate: apakah semua slice tertutup tanpa overlap/gap/double-paid day? | MENUNGGU HASIL |
| REC-06 | THR: apakah earning, settlement terdahulu, cash tersisa dan tax treatment benar? | MENUNGGU HASIL |
| REC-07 | BPJS: apakah base/share/rate/cap/risk/effective boundary sesuai sumber resmi? | MENUNGGU HASIL |
| REC-08 | TER/YTD/final: apakah category boundaries dan year-end/termination reconciliation benar? | MENUNGGU HASIL |
| REC-09 | Kasbon/adjustment: apakah saldo, installment, reversal dan sign adjustment benar? | MENUNGGU HASIL |
| REC-10 | Duplicate/external source: apakah sumber quarantine/koreksi/run identity diterapkan benar? | MENUNGGU HASIL |

Untuk setiap REC, sediakan expected result **per komponen, cash gross, taxable gross,
employer cost, deductions, employee contributions, tax dan net**, lalu bandingkan:

| Case/komponen | Workbook | Normalized GMI | Corrected Statutory | Difference | Reason | Bukti dan pengesah |
|---|---|---|---|---|---|---|
| Belum diisi | UNKNOWN | UNKNOWN | UNKNOWN | Belum dihitung | Belum ditetapkan | Menunggu |

| ID | Pertanyaan pengesahan rekonsiliasi | Status |
|---|---|---|
| REC-Q1 | Apakah selisih disebabkan MATCH, ROUNDING, EXCEL TYPO, LEGACY RULE, REGULATION CORRECTION, POLICY DIFFERENCE, atau UNKNOWN? Siapa menerima alasannya? | MENUNGGU HASIL |
| REC-Q2 | Berapa toleransi pembulatan yang disahkan per komponen? | MENUNGGU HASIL |

Jangan memaksa MATCH atau menetapkan toleransi hanya agar mengikuti Excel.
UNKNOWN tidak dianggap lulus.

## DEP — Dependency kompensasi Penggantian

Bagian ini hanya mengumpulkan dependency Payroll dari roadmap Duty Coverage, bukan
membuka implementasi baru atau membatalkan keputusan Phase 0. Prerequisite: Attendance
operasional stabil/final. Penjawab: owner Payroll bersama HR/Operations/Finance.

| ID | Pertanyaan pengesahan | Keputusan/batas yang tercatat | Status |
|---|---|---|---|
| DEP-A1 | Apakah flow penggantian dapat menambah actual work day? | Owner menerima 22 scheduled day menjadi 23 actual day melalui satu completed coverage duty; tidak otomatis mengesahkan nominal Payroll. | DISETUJUI |
| DEP-Q1 | Formula nominal final FULL_SHIFT_OVERTIME atau EXTRA_DAY_RATE? | Phase 0 menerima FULL_SHIFT_OVERTIME sebagai arah implementasi; EXTRA_DAY_RATE nonaktif. Final Payroll policy freeze tetap deferred. | DEFERRED |
| DEP-Q2 | Bagaimana paid sick/paid leave/unpaid/no-show SO asal memengaruhi Payroll? | Duty Coverage tidak mengubah klasifikasi Leave. Treatment final perlu pengesahan HR/Payroll. | DEFERRED |
| DEP-Q3 | Rate, multiplier, rounding, tax, allowance dan deduction apa berlaku bagi SO pengganti? | Perlu target-policy audit; tidak otomatis mengambil contoh synthetic. | DEFERRED |
| DEP-Q4 | Apakah kasus 22/23 menghasilkan tepat satu kompensasi tanpa double counting base salary? | Perlu target reconciliation dan sign-off. | DEFERRED |
| DEP-Q5 | Bagaimana correction cycle saat Attendance/Timesheet/Overtime berubah setelah Payroll draft/approved? | Approved history tidak boleh ditulis ulang diam-diam; workflow koreksi final perlu dibekukan. | DEFERRED |
| DEP-Q6 | Apakah prerequisite Attendance sudah diterima dan siapa mengesahkan target Payroll UAT? | Perlu acceptance operasional dan Payroll owner sign-off. | DEFERRED |

## REL — Formula release, migration, dan production activation

Penanggung jawab: owner bisnis/Payroll untuk acceptance; engineering/operations untuk
rehearsal/recovery; pemilik deployment untuk izin target. Jawaban operator saja tidak
mengotorisasi migration, deployment atau pembayaran.

| ID | Pertanyaan pengesahan | Bukti yang diperlukan | Status |
|---|---|---|---|
| REL-Q1 | Komponen apa masuk release pertama dan apa yang dikecualikan secara eksplisit? | Approved component dictionary: source/unit/formula/sign/eligibility/rounding/tax/BPJS/effective version, contoh angka, dan perlakuan komponen belum siap. Tidak boleh partial net disajikan seolah lengkap. | MENUNGGU OPERATOR |
| REL-Q2 | Apakah formula version siap dibekukan untuk scope dan periode target? | POL/GOV applicable lengkap, review statutory, golden cases dan engineering verification lulus; sign-off owner. | MENUNGGU HASIL |
| REL-Q3 | Tenant/Site/periode mana untuk rollout dan kapan cutover? | Scope, jadwal dan mapping source approved yang eksplisit. | MENUNGGU OPERATOR |
| REL-Q4 | Saldo awal, YTD, utang, THR settlement dan source version mana dimigrasikan? | Reconciliation opening balances dan source authority, tanpa auto-backfill profil lama menjadi approved compensation. | MENUNGGU OPERATOR |
| REL-Q5 | Siapa owner backup/recovery/rollback dan apa kriteria stop/rollback? | Disposable rehearsal, backup/recovery plan, hasil UAT dan penanggung jawab target. | MENUNGGU HASIL |
| REL-Q6 | Apakah migration dan production activation untuk target/tindakan tersebut diizinkan? | Izin eksplisit setelah gate terpenuhi. Push dev/promote main bukan izin production activation. | BELUM DIOTORISASI |

## Empat gate yang belum boleh diklaim selesai

| Gate | ID prasyarat utama | Status konsolidasi |
|---|---|---|
| Formula production | P01–P08, P11, GOV, REL-Q1/Q2; DEP bila applicable | BELUM SELESAI |
| Validasi statutory tax/BPJS | P03-Q3, P04-Q2, P06-Q3/Q4, P07-Q4, P09, P10 | BELUM SELESAI |
| Real net-pay calculation/reconciliation | REC-01 sampai REC-10, REC-Q1/Q2 | BELUM SELESAI |
| Migration dan production activation | REL-Q3 sampai REL-Q6 serta seluruh acceptance applicable | BELUM DIOTORISASI |

Batch 2 closed sebagai **policy-direction/design checkpoint**. Batch 3 **G1 selesai
lokal**; H formula acceptance dan I real reconciliation belum complete. Status
register ini tidak menaikkan progress phase, membekukan formula, atau mengaktifkan
katalog PROPOSED/default-off.

## Form jawaban dan rekam pengesahan berikutnya

Salin blok ini untuk setiap ID atau kelompok ID yang benar-benar dijawab. Jawaban
operator adalah evidence; status baru berubah setelah reviewer yang berwenang menerima
jawaban, scope, bukti dan tanggal berlakunya.

| Field | Isian |
|---|---|
| ID pertanyaan | Belum diisi |
| Jawaban/keputusan tepat | Belum diisi |
| Scope tenant/Site/kelompok/komponen | Belum diisi |
| Tahun, earning period, tanggal berlaku dan policy version | Belum diisi |
| Sumber/bukti berizin dan contoh sintetis | Belum diisi |
| Dampak formula/data/UI/migration dan dependency | Belum diisi |
| Penjawab, reviewer dan pengesah (referensi internal berizin) | Belum diisi |
| Tanggal keputusan dan approval reference | Belum diisi |
| Mengubah keputusan ID/versi sebelumnya? Alasan? | Belum diisi |
| Status baru dan blocker yang masih tersisa | Belum diisi |

Jangan menaruh nama personal, rekening, NPWP, credential atau nominal payroll individu
di repository. Gunakan referensi bukti berizin dan contoh sintetis. Akun aktual
approver ditetapkan melalui setup berizin. Setelah pengesahan, sinkronkan decision log
pada roadmap; canonical documentation diubah hanya sesuai implementasi yang terbukti.

Urutan diskusi prioritas: P01-Q1 → P02-Q1/Q2/Q3/Q4 → REL-Q1 → GOV → P09/P10 → REC → REL.
Pengumpulan jawaban dapat dimulai sekarang; production activation menunggu izin eksplisit.

| Tanggal | Rekam perubahan | Authority |
|---|---|---|
| 2026-09-27 | Konsolidasi keputusan owner 26–27 September, pertanyaan operator, golden cases, deferred dependency dan activation gates; tidak ada keputusan bisnis baru. | Permintaan owner untuk satu Markdown register; sumber tertaut di atas. |
| 2026-10-04 | Tautkan proposal 12 submodul dan 74 usulan jawaban, dengan evidence pembacaan workbook terbaru. Accepted direction/status belum diubah menjadi formula freeze atau production authorization. | Permintaan owner merancang berdasarkan file dan memakai referensi umum saat operator belum menjawab. |
