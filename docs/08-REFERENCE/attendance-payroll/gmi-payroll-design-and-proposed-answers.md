---
title: Rancangan Payroll GMI dan Usulan Jawaban Berbasis Workbook
document_type: reference
status: DRAFT
module: payroll
owner: payroll
last_verified: 2026-10-04
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - payroll_engine.py
  - services/payroll_components.py
  - services/payroll_compensation.py
  - services/payroll_readiness.py
  - services/payroll_matrix.py
  - services/mobile_payroll.py
  - scripts/payroll/batch3_reference.py
---

# Rancangan Payroll GMI dan usulan jawaban berbasis workbook

Urutan pemasangan dan batas rilis pertama berada pada
[peta owner di roadmap utama](../../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#mulai-di-sini--peta-pemasangan-payroll-gmi).
Dokumen ini adalah pendukung pilihan desain; 12 submodul bukan 12 proyek atau seluruh
fitur wajib dibangun sebelum pilot.

Disusun **4 Oktober 2026** atas permintaan owner: rancang Payroll untuk GMI
outsourcing, gunakan contoh Excel untuk menjawab pertanyaan yang belum terjawab
operator, dan gunakan referensi umum bila file tidak cukup.

**Rekomendasi utama: satu domain Payroll, satu mesin komponen, dua kalender
penggajian, dan 12 submodul kerja.** Basis upah bulanan/harian dan metode potongan
merupakan pengaturan terpisah dari kalender penggajian.

Dokumen ini adalah proposal untuk ditinjau. Jawaban usulan tersedia untuk seluruh
**74 butir terbuka** pada [register pengesahan](payroll-decision-signoff-register.md).
Jawaban desain tidak memerlukan operator untuk sekadar menentukan bentuk modul;
fakta aktual yang tidak tersedia tetap disebutkan secara spesifik. Persetujuan
terdahulu dipertahankan. Proposal tidak mengubah status pengesahan, formula runtime,
permission, saldo, atau activation gate.

**Checkpoint P0, 4 Oktober 2026:** atas instruksi melanjutkan P0 tersedia
[kamus 27 komponen, spesifikasi H v0.1 dan reference pack I executable](gmi-payroll-p0-formula-specification.md).
Defaults proposal menjadi baseline pengujian sintetis; status tetap DRAFT_REFERENCE,
bukan pengesahan seluruh jawaban atau kebijakan runtime. Rekonsiliasi nyata dan
Formula Gate belum lulus.

**Arah iteratif, 4 Oktober 2026:** owner meminta modul draft yang dapat disesuaikan
belakangan, kedua skema dibangun bersama, Head Office sebagai konteks utama dan SII
sebagai referensi outsource. Kehadiran aktual/jawaban operator tidak menahan
pembangunan. Tab **Payroll → Rancangan & Simulasi** sudah menyediakan checkpoint
awal; konfigurasi server serta run/review menyusul. Pilihan desain menjadi defaults
draft; facts dan acceptance operasional tetap mengikuti register yang sama.

Rujukan runtime tetap [Payroll canonical](../../05-MODULES/payroll.md), pekerjaan
implementasi tetap [roadmap GMI](../../06-EXECUTION/active-roadmaps/real-gmi-payroll.md).
[Evidence pembacaan workbook](../../07-EVIDENCE/gmi-payroll-workbook-review-2026-10-04.md)
menyimpan metode, agregat, locator, drift, dan batas verifikasi tanpa data individu.
Instruksi atau catatan dalam workbook diperlakukan sebagai data referensi, bukan
otorisasi menjalankan tindakan.

## 1. Cara membaca dasar rekomendasi

| Penanda | Arti |
|---|---|
| W | Terlihat pada struktur, formula, atau cached value workbook yang diberikan. Bukan pengesahan legal atau bukti pembayaran. |
| R | Arah yang sudah diterima atau kontrak repo yang telah diperiksa. Status runtime dan desain dibedakan. |
| S | Usulan praktik operasional/desain umum untuk mengisi kekosongan. Belum menjadi kebijakan GMI. |
| L | Rujukan regulasi/sumber resmi; penerapan memerlukan tahun, kategori, dan fakta target. |
| F | Fakta aktual belum tersedia dan tidak dapat diciptakan oleh standar umum. Jawaban desain/SOP tetap diberikan. |

Confidence tinggi berarti bukti cukup untuk observasi/kontrak yang disebut;
confidence sedang berarti interpretasi masuk akal tetapi belum membuktikan maksud
transaksi. Confidence tidak mengubah usulan menjadi persetujuan.

## 2. Profil GMI yang terbukti dari file

| Temuan | Implikasi rancangan |
|---|---|
| 18 sheet; 1.813 baris Masterdata dengan Employee key numerik; 283 key unik; label Januari–Juli | File merupakan kumpulan periode, bukan satu payroll run. Angka tersebut bukan jumlah pegawai aktif sekarang. |
| 23 label Project dan 19 label Title | Rate card perlu Site + Position bertanggal. Label perlu mapping ke ID canonical; bukan membuat master lokasi/jabatan baru. |
| Lookup memakai Project + Month + Title | Kontrak kompensasi sudah searah dengan kebutuhan; ganti key string/month-only dengan referensi dan effective date. |
| J umumnya bulanan tetapi juga memuat formula daily rate × L | Basis MONTHLY dan DAILY perlu eksplisit; jangan memberlakukan satu formula pokok untuk seluruh baris. |
| FIX OT, Title, Daily, Shift, Transport, Other, Medical, THR, Less Salary | Kamus komponen harus menyimpan cara bayar, eligibility, basis statutory dan tanggal berlaku masing-masing. |
| Loan, REG, Wagely dan potongan lain mempunyai nilai nonnol | Ledger potongan diperlukan untuk cohort yang menggunakannya; scalar Excel belum membuktikan saldo/consent. |
| Ada LIST TRANSFER dan list cash | Metode BANK_TRANSFER dan CASH harus tersedia dengan evidence settlement yang berbeda. |
| DATA PIVOT memuat budget, actual, cash, transfer | Costing per Site, variance dan reconciliation penting bagi outsourcing. Budget payroll bukan harga invoice Client. |
| Medical memakai akrual bulanan dan saldo tersisa | Diperlukan catatan entitlement, klaim approved dan saldo; bukan hanya satu kolom medical allowance. |
| External links, duplicate key dan output #REF! | Impor harus melalui staging, mapping dan quarantine. Cached output tidak langsung menjadi payment instruction. |

Observasi khusus yang mengisi sebagian pertanyaan operator:

- **Less Salary** ditambahkan dalam subtotal allowance; seluruh 391 nilai nonnol
  yang diperiksa positif. Usulan label bisnis: **Kekurangan Gaji / Backpay**.
  Sign earning terbukti; alasan transaksi dan periode asal belum terbukti.
- **REG** mempunyai 19 nilai nonnol. `DATA PIVOT!P5` menyebut **Registrasi**.
  Usulan nama sementara **Potongan Registrasi (legacy)**, dengan confidence sedang
  untuk makna. Jenis biaya, dasar pemotongan dan consent tetap belum diketahui.
- **FIX OT** terpisah dari actual OT dan telah diterima sebagai fixed allowance.
  Ketersediaannya tidak menjadi bukti seluruh hak lembur telah diselesaikan.
- **AA/AL THR** mempunyai 258 pasangan nonnol sama besar. Interpretasi yang
  disarankan: earning THR ditampilkan dan pembayaran sebelumnya dialokasikan.
  Kesamaan nilai tidak membuktikan THR telah dibayar.
- **Medical**: `F8=E8/12`, `G8=F8-F9`, `H8=$E$8/12+G8` menunjukkan pola akrual
  dan carry saldo bulanan; nominal entitlement dan aturan reset bukan fakta approved.
- **Wagely** diusulkan menjadi EWA settlement/clearing, mengikuti layanan akses
  upah yang sudah diperoleh pada [FAQ resmi Wagely][wagely]. Amount workbook belum
  membuktikan provider transaction atau fee; jangan otomatis memodelkannya sebagai
  pinjaman kasbon berbunga.
- **AF** memakai `(J+O)/N` pada 1.520 baris formula dan `(J+O)/K` pada 3 baris.
  Itu kandidat rate harian kontraktual. `AE` berlabel hari dan bukan otomatis jam
  lembur statutory. Payroll baru tetap mengonsumsi approved amount dari Overtime.
- **Q/R/S** sebagian besar mengambil amount langsung dari Lookup; masing-masing
  mempunyai satu formula prorata `L/K`. Nama Daily/Shift/Transport tidak cukup
  untuk menyimpulkan semuanya `rate per hari × kehadiran`.

## 3. Dua kalender dalam satu sistem

Istilah pengguna “15–16” ditafsirkan sebagai **16 bulan sebelumnya–15 bulan
berjalan**, sesuai nama/struktur workbook dan keputusan P01-A1. Tidak dibuat skema
tanggal 15 sampai 16 yang akan overlap.

| Pengaturan | CUTOFF_16_15 | CALENDAR_MONTH |
|---|---|---|
| Earning period | 16 bulan sebelumnya–15 bulan payroll, inklusif | 1–akhir bulan payroll, termasuk 29 Februari pada tahun kabisat |
| Cutoff sumber waktu | Akhir earning period; jam dan review window disimpan tersendiri | Sama |
| Scheduled payday yang sudah diterima | 30 bulan payroll | 10 bulan berikutnya |
| Payday tanpa tanggal 30, usulan S | `min(30, hari terakhir bulan)`; Februari 28/29; bulan 31 tetap 30 | Tidak memerlukan substitusi tanggal 10 |
| Weekend/libur, arah R | Hari kerja pembayaran sebelumnya | Sama |
| Scope konfigurasi tujuan | Default effective-dated per Site | Sama |
| Mesin, komponen, approval, laporan | Dipakai bersama | Dipakai bersama |

Contoh kalender sintetis, tanpa tambahan hari libur bank:

| Label run | Earning period | Scheduled payday | Adjusted planned payday |
|---|---|---|---|
| September 2026, 16–15 | 16 Agustus–15 September | 30 September 2026 | 30 September 2026 |
| September 2026, kalender | 1–30 September | 10 Oktober 2026 | 9 Oktober 2026, karena tanggal 10 Sabtu |
| Februari 2027, 16–15 | 16 Januari–15 Februari | 28 Februari 2027, usulan pengganti tanggal 30 | 26 Februari 2027, karena tanggal 28 Minggu |

Simpan earning interval, cutoff/review, scheduled payday, adjusted planned payday,
actual settlement, tax recognition event/period dan BPJS contribution month secara
terpisah. Periode sumber yang melewati dua bulan tidak otomatis membagi kewajiban
BPJS menjadi dua atau memotong iuran dua kali.

**Movement lintas Site dengan kalender berbeda:** usulan satu Employee tetap berada
dalam satu pay group untuk siklus berjalan; perpindahan kalender dilakukan melalui
transition run setelah interval lama ditutup. Costing dan rate tetap mengikuti
Assignment/rate slice aktual. Validasi cakupan tanggal mencegah hari terlewat atau
dibayar dua kali. Effective date dan interval transisi aktual adalah F.

## 4. Dua kalender berbeda dari dua basis upah

| Dimensi | Pilihan desain |
|---|---|
| Kalender | CUTOFF_16_15 atau CALENDAR_MONTH |
| Basis upah | MONTHLY, DAILY; perluasan HOURLY hanya jika ada cohort yang memerlukannya |
| Metode pengaruh waktu | Gaji bulanan dengan potongan unpaid; daily wage dengan payable units; prorata employment untuk joiner/leaver/movement |
| Komponen | Fixed, variable, adjustment, statutory, settlement allocation |

Usulan default untuk **MONTHLY**: pokok dan tunjangan tetap mengikuti hari kalender
employment eligible, dengan denominator seluruh hari earning period. Numerator
employment tidak sekaligus mengeluarkan unpaid leave apabila unpaid telah menjadi
deduction tersendiri. Off/paid leave tidak otomatis menjadi absen potong.

```text
Pokok bulanan = Σ(rate bulanan tiap slice × hari employment eligible slice / hari earning period)
Pokok harian  = approved daily rate × approved payable units
```

Untuk DAILY, unpaid unit sudah tidak masuk payable units sehingga tidak dipotong
sekali lagi dari pokok. Harga potongan unpaid MONTHLY adalah rule tersendiri; kandidat
workbook `(BASE + FIX_OT) / Project Schedule` dicatat untuk reconciliation, tidak
diperlakukan sebagai ketentuan statutory universal.

Contoh sintetis: rate Rp3.100.000, periode 31 hari, employment eligible 15 hari
menghasilkan Rp1.500.000 sebelum komponen lain. Pada rate change, tanggal berlaku
baru masuk slice baru tepat sekali; jumlah denominator tidak diulang per slice.

## 5. Dua belas submodul yang disarankan

P0 = fondasi sebelum real calculation; P1 = kebutuhan operasional sebelum cohort
yang bersangkutan dibayar; P2 = penyempurnaan setelah baseline stabil. Ini prioritas
rancangan, bukan izin implementasi seluruh roadmap.

| ID | Submodul dan fasilitas | Bukti kebutuhan GMI | Kondisi repo / tindakan desain | Prioritas |
|---|---|---|---|---|
| M01 | **Skema & Kalender Payroll**: pay group Site, dua interval, payday, bank calendar, cutoff/review, effective date, transition | Workbook 16–15; owner juga memakai kalender | Resolver/cutoff existing ada, masih tenant-wide; perlu kontrak per-Site dan payday GMI | P0 |
| M02 | **Kompensasi & Rate Card**: Site + Position, history, Employee exception, bulk proposal/preview, independent approval | Lookup Project/Month/Title; rate manual/eksternal juga ada | Foundation compensation API/resolver/7 tabel tersedia default-off; lengkapi authoring dan accepted component metadata | P0 |
| M03 | **Komponen & Kebijakan**: earning/deduction/noncash/tax, fixed/variable, quantity/unit, prorata, taxable/BPJS/THR/OT base, rounding | Banyak komponen dan treatment berbeda | 27 mapping PROPOSED tersedia; perlu kamus yang dapat diterima dan versioned rules | P0 |
| M04 | **Input & Readiness**: roster/time/compensation/identity checks, periode eksplisit, source links, import staging, quarantine | Timesheet, source eksternal, duplicate/errors | Readiness + Matrix diagnostik sudah ada; importer menjadi adapter ke owner, bukan Attendance writer baru | P0 |
| M05 | **Transaksi Khusus**: backpay, koreksi, Other, medical entitlement/claim approval, THR obligation dan settlement references | AB, T, Y, AA/AL; MEDICAL CLAIM | Adjustment existing terbatas; typed transaction dan medical balance/THR obligations perlu dilengkapi | P1; mandatory bila ada transaksi |
| M06 | **Potongan & Piutang**: kasbon, Wagely, REG legacy, consent, installment, saldo, deduction priority, reversal, zero declaration | KASBON + AI/AJ/AK/AM nonnol | Ledger authority lengkap belum tersedia; jangan mengubah scalar menjadi saldo approved | P1; mandatory untuk cohort terkait |
| M07 | **BPJS**: membership, contribution month, program/base/rate/cap/risk, employer/employee split, accrual dan remittance reconciliation | Lookup BPJS; U:X dan AO:AR | Finance membership/generic calculator ada; belum policy GMI statutory lengkap | P0 untuk calculation yang applicable |
| M08 | **PPh 21 & YTD**: tax subject/profile, gross/net/gross-up policy, TER/rule versions, aggregate per employer+Employee+masa, final reconciliation, tax documents/export | Lampiran TER; AS:AU; dormant annual headers | Engine memakai annualized_simplified; perlu engine/rule applicable, tax ledger dan final reconciliation | P0 |
| M09 | **Payroll Runs & Calculation Matrix**: REGULAR/THR/FINAL/ADJUSTMENT/TRANSITION, revision, batch run, trace per komponen, variance, allocation | Masterdata multi-month dan multi-pattern; recap | Record generator dan G1 ada; real GMI engine/run/G2 masih pending | P0 engine/run, P1 operasi batch |
| M10 | **Review, Approval & Audit**: exceptions, maker-checker, exact revision/source approval, lock, source revalidation, correction link | Risiko manual/error; GMI governance accepted | Record approval/immutability dan compensation governance ada; lengkapkan batch review, run controls dan finance handoff | P0/P1 |
| M11 | **Pembayaran & Slip Gaji**: bank/cash batches, file export, bank receipt/reject/retry, cash receipt, settlement allocation, secure payslip | LIST TRANSFER dan list cash | Approved canonical payslip sudah ada; payment lifecycle/reconciliation penuh belum terbukti | P1 sebelum pembayaran |
| M12 | **Laporan, Costing & Rekonsiliasi**: register, Client/Site/Position cost, employer cost, budget vs actual, bank/cash, statutory liabilities, GL export | REPORT, SUMMARY, DATA PIVOT | Laporan/export existing perlu diperiksa parity; budget dan approved results terpisah | P1 register/reconciliation; P2 advanced analytics |

Payroll tidak membuat Employee, Assignment, Site, Position, roster, Attendance atau
approval-routing engine kedua. Client merupakan customer komersial, Site merupakan
satu lokasi operational; Project/Branch/Penempatan di file hanya label yang dimapping.
Billing/invoice Client tetap concern Finance/komersial terpisah dari usulan payroll.

## 6. Workspace dan alur operator

Gunakan satu menu Payroll dengan parent binder sesuai arah G1 existing:

```text
Payroll
├── Overview                    ringkasan periode, blocker, biaya, pembayaran
├── Readiness                   M04; link perbaikan ke owner sumber
├── Payroll Runs                M09; create/run detail dan daftar terpisah
├── Payroll Matrix              komponen, gross-to-net, source trace, variance
├── Review & Approval           M10
├── Payment & Payslip           M11
├── Reports                     M12
└── Setup
    ├── Skema & Kalender        M01
    ├── Kompensasi & Rate Card  M02
    ├── Komponen & Kebijakan    M03
    ├── BPJS                    M07
    └── Pajak                   M08
```

M05/M06 mempunyai panel daftar, transaksi, dan detail dalam Payroll Runs/Setup sesuai
responsibility; form kompleks tidak dipaksa masuk modal. UI saat ini baru Readiness,
Records, Setup; binder tujuan bukan klaim implementasi. KPI/filter/panel mengikuti
Project Workspace style standard sebagai referensi visual, tanpa menjadikan WIP
Project Workspace pemilik Payroll.

Alur kerja tujuan:

```text
Pilih pay group + periode + run type
→ tarik cohort dari dated Employment/Assignment
→ periksa sumber + approve/lock Timesheet & Overtime
→ selesaikan rate, transaksi khusus, potongan dan statutory metadata
→ calculate draft + simpan source/policy snapshots
→ review komponen, variance dan exceptions
→ independent approve exact revision
→ siapkan bank/cash batch + finance authorization
→ catat settlement/reject + rekonsiliasi
→ employee payslip dan laporan memakai approved snapshots
```

Approval kalkulasi, status pembayaran, tax posting, dan publikasi slip adalah fakta
terpisah. Payment export bukan bukti PAID; approval bukan bukti transfer. Publication
tetap mempertahankan syarat approved/source canonical existing. Perubahan jadwal
publikasi merupakan product decision tersendiri.

## 7. Kontrak hasil dan ownership

| Kontrak | Rancangan yang disarankan |
|---|---|
| Calculation identity | Tenant + legal employer + Employee + pay group + earning interval + run type + revision; month label hanya display |
| Regular uniqueness | Satu accepted regular obligation per Employee/pay group/interval; split costing tidak menciptakan salary kedua |
| Source manifest | Exact version Employment/Assignment/compensation/component policy/time locks/tax/BPJS/transaction/deduction; revalidate dalam transaksi calculate/approve |
| Cash earnings | Pokok, tunjangan cash, actual OT, adjustment, THR obligation sesuai run; setiap transaksi dikonsumsi sekali |
| Taxable gross | Proyeksi aturan pajak dari komponen, dapat mencakup noncash employer contribution; bukan sama dengan cash gross |
| Employer cost | Penghasilan sebagai biaya + kontribusi/beban employer, tanpa menghitung noncash atau THR obligation dua kali |
| Employee deductions | Potongan approved, employee contributions, withholding; employer contribution bukan potongan gaji pegawai |
| Net entitlement | Cash gross − cash deductions − employee contributions − employee-borne withholding |
| Remaining payable | Net obligation − settled payment allocations; offset pembayaran terdahulu tidak menghapus earning |
| Tax aggregation | Employee + legal employer/pemotong + tax year/masa; dua run/pay groups dalam satu masa tidak menghitung TER terisolasi tanpa aggregation |
| BPJS aggregation | Contribution month + employer/program/participant; salary slice tidak menggandakan iuran |
| Correction | Draft berubah → recalculation/review; approved → linked correction/reversal run, original immutable |

Schema tambahan, jika nanti diimplementasikan, tetap Payroll-owned: kalender versi,
run/items/component snapshots, typed transaction/medical balance, deduction ledger,
tax/YTD ledger, program liability, payment allocations. Ini logical groups, bukan
instruksi membuat nama/tabel baru sebelum meninjau persistence existing.

EWA Wagely diusulkan memakai prior-wage settlement allocation + provider clearing
ledger. Legacy AK dapat ditampilkan sebagai baris pengurang cash remaining pada
slip, tetapi tidak mengurangi taxable earning atau dibebankan sekaligus sebagai
cash deduction dan payment allocation. Kasbon tetap loan deduction. Mapping WAGELY
DEDUCTION pada katalog PROPOSED existing perlu diterjemahkan ke kontrak tersebut
saat acceptance; dokumen ini tidak mengubah katalog runtime.

## 8. Usulan jawaban seluruh butir terbuka

Jawaban tabel berikut melengkapi register dengan pilihan konkret. **Rancangan
disarankan** tidak sama dengan **DISETUJUI**. Angka individual/saldo/rate approved
tidak dicatat di repository. W/R/S/L/F memakai legenda bagian 1.

### P01 — periode dan lifecycle

| ID | Usulan jawaban | Dasar / batas |
|---|---|---|
| P01-Q1 | Tahun/month label wajib dipilih eksplisit saat onboarding. Gunakan workbook sebagai kandidat historis per cohort; jangan memilih tahun dari judul. Skema per Site mengikuti daftar approved. | W+R+F; tanggal mulai dan mapping Site aktual belum ada. |
| P01-Q2 | Tutup interval lama, buat TRANSITION untuk hari yang belum tercakup, lalu mulai interval baru. Coverage check per Employee/day menolak gap/overlap; movement lintas kalender efektif pada siklus berikutnya. | S; cutover dates aktual F. |
| P01-Q3 | Gunakan tanggal `min(30, akhir bulan)`: Februari 28/29, bulan 31 tetap 30; lalu geser ke business day sebelumnya. | S+R; jawaban konkret untuk kalender GMI, belum policy accepted. |
| P01-Q4 | Gunakan kalender pembayaran Indonesia yang disetujui Finance, weekend + holiday bank/channel + batas jam bank. Simpan versi; bukan kalender shift Site. | S+F; bank/channel target belum ditetapkan. |
| P01-Q5 | Employment start dan last entitled day inklusif; effective termination date dinormalisasi ke last entitled day sesuai arti field sumber. Rehire gap tidak eligible. Paid leave tetap payable; unpaid memakai satu treatment saja. | R+S; arti tanggal sumber aktual F. |

### P02 — kompensasi dan rounding

| ID | Usulan jawaban | Dasar / batas |
|---|---|---|
| P02-Q1 | Lookup F:L menjadi kandidat baseline Site + Position; Month diganti effective interval. J manual/external masuk employee exception atau legacy source candidate setelah mapping dan review, bukan auto-approved. Unit MONTHLY/DAILY eksplisit, IDR untuk cohort file. | W+R; nominal/versi approved tetap F. |
| P02-Q2 | Denominator seluruh hari kalender earning interval. Full-period monthly employee memperoleh full rate, baik interval 28/29/30/31 hari. Formula mengikuti bagian 4. | R+S; melengkapi draft H, bukan runtime existing. |
| P02-Q3 | Pokok/FIX OT/jabatan MONTHLY diprorata employment; komponen DAILY/PER_SHIFT memakai payable units; reimbursement/backpay approved amount. Q/R/S berlabel harian belum otomatis daily basis. Unpaid tidak dikurangi dari numerator dan deduction sekaligus. | W+S; treatment per rate card eksplisit. |
| P02-Q4 | Missing baseline diselesaikan dengan baseline baru bertanggal dan independent approval. Exception tetap merujuk baseline. Konflik diselesaikan supersession/correction; standalone bypass tidak dipilih sebagai default. | R+S; sesuai guard resolver sekarang, memperjelas alternatif yang sebelumnya terbuka. |
| P02-Q5 | Usulan non-statutory: Decimal precision 28, intermediate tidak dibulatkan per hari, agregasi slice per komponen lalu IDR 1 rupiah ROUND_HALF_UP. Total menjumlahkan rounded lines. Statutory rule dapat mempunyai quantization sendiri. | S; precision/rounding production perlu diterima; jangan menyalin float Excel. |
| P02-Q6 | HR memperbaiki episode/Position, Assignment owner memperbaiki interval/Site. Readiness dievaluasi ulang dengan revision sumber; bukti perubahan dan approval membuka blocker. Rate override tidak menggantikan identity/Assignment. | R+S; akun operasional F. |

### P03 — tunjangan

| ID | Usulan jawaban | Dasar / batas |
|---|---|---|
| P03-Q1 | Eligibility mengikuti approved Site + Position card dan employee exception per komponen. FIX OT hanya untuk card yang menyebutnya; jangan diberikan ke semua jabatan karena tersedia kolom. | W+R; daftar penerima aktual F. |
| P03-Q2 | FIX OT dan jabatan: MONTHLY_FIXED prorata employment sebagai default usulan. Daily/shift/transport: pertahankan MONTHLY amount bila rate card memang bulanan; quantity-based hanya dengan unit/treatment approved. Attendance adjustment terpisah dan tidak double count. | W+S; Lookup langsung dan satu pola L/K membuktikan variasi. |
| P03-Q3 | Buat flag basis tax/BPJS/THR/OT per komponen dan effective policy; payroll rule tidak diturunkan dari nama allowance. Fixed versus attendance-dependent harus diklasifikasi berdasarkan kontrak pembayaran. | S+L; [THR][thr] dan [statutory tax][tax] applicable; treatment aktual F. |

### P04 — Overtime

| ID | Usulan jawaban | Dasar / batas |
|---|---|---|
| P04-Q1 | AE adalah legacy quantity berlabel hari. AF mayoritas daily contract rate `(pokok+FIX OT)/Project Schedule`; K menjadi exception employee schedule. Simpan unit DAY/SHIFT_LEGACY saat staging, tanpa konversi otomatis ke HOURS. | W; label hari tinggi, makna day vs shift sedang. |
| P04-Q2 | Upstream Overtime menyimpan statutory hourly basis, day type dan multiplier; rujukan umum upah sejam 1/173 upah bulanan, dengan aturan applicable. Contractual day payment direkonsiliasi terhadap hak applicable, bukan langsung menggantikan statutory amount. | R+L; [PP 35/2021 Pasal 31–34][ot]. |
| P04-Q3 | Legacy manual/external OT masuk staging dengan source version dan kategori contractual/correction. Amount payable resmi harus diterima melalui owner Overtime dan period lock; Payroll tidak membuka manual OT bypass. | R+S; source owner dan bukti aktual F. |

### P05 — ketidakhadiran

| ID | Usulan jawaban | Dasar / batas |
|---|---|---|
| P05-Q1 | Kandidat label: SK=sakit, I=izin, C=cuti, A=alpa. Label bukan payability. Sakit/cuti yang sah mengikuti paid entitlement; izin diklasifikasi paid/unpaid per jenis; alpa adalah candidate unpaid setelah validasi. Unknown memblokir deduction. | W+R+S; bukan blanket deduction sakit/izin; rujuk [pengupahan][wage]. |
| P05-Q2 | Unit mengikuti approved Timesheet. Kandidat formula legacy MONTHLY: unpaid units × `(BASE+FIX_OT)/approved Project Schedule`, atau exception K eksplisit. Simpan basis/divisor sebagai policy; jangan pakai jumlah hadir sebagai denominator. Partial day hanya bila rule dan unit tersedia. | W+S; contractual deduction harus ditinjau terhadap hak applicable. |
| P05-Q3 | Absence hanya dalam employment episode dan scheduled payable day. MONTHLY: prorata episode terlebih dahulu, lalu satu unpaid deduction. DAILY: unpaid tidak masuk payable units, tanpa potongan pokok kedua. Paid leave mengikuti entitlement, tidak bergantung ada punch. | R+S; no double reduction. |

### P06 — THR dan settlement

| ID | Usulan jawaban | Dasar / batas |
|---|---|---|
| P06-Q1 | AA sebagai earning THR, AL sebagai kandidat allocation pembayaran THR terdahulu. Usulan ini menjelaskan pasangan sama tanpa menghapus earning; AL baru mengurangi remaining payable setelah settlement reference sah. | W+R; maksud payment offset sedang, bukti telah bayar F. |
| P06-Q2 | Buat obligation ID, original THR run, settlement reference/date/amount dan allocation. Remaining payable dihitung dari settled allocations; reversal mengacu allocation asal. Tanpa bukti jangan menandai settled atau membayar ulang otomatis. | R+S+F; Finance harus menyediakan transaksi asal. |
| P06-Q3 | Gunakan ketentuan THR applicable: masa kerja berkelanjutan ≥12 bulan satu bulan upah; 1–<12 bulan prorata; basis dan leaver/PKWT/daily worker mengikuti kategori yang tepat. Jangan reset tenure hanya karena mutasi Site. | L+S; [Permenaker 6/2016][thr], tenure/kontrak aktual F. |
| P06-Q4 | THR mempunyai recognition event dan tax aggregation sendiri, digabung dengan penghasilan pada masa yang applicable; earning period reguler tidak menentukan masa pajak THR. Allocation pembayaran terdahulu tidak menciptakan taxable THR kedua. | R+S+L; [PMK 168/2023][tax]. |

### P07 — adjustment dan medical

| ID | Usulan jawaban | Dasar / batas |
|---|---|---|
| P07-Q1 | Less Salary diusulkan menjadi BACKPAY, earning positif, dengan referensi payroll/earning period asal. Bukti penambahan subtotal tinggi; arti kekurangan bayar sedang. Bila transaksi asal ternyata berbeda, gunakan typed adjustment lain. | W+S; alasan dan original run F. |
| P07-Q2 | Pecah Other menjadi approved bonus/allowance/correction menurut bukti. Medical diusulkan CLAIM_REIMBURSEMENT dengan entitlement dan kuitansi; jika ternyata flat cash benefit gunakan MEDICAL_ALLOWANCE terpisah. | W+S; worksheet saldo mendukung claim, nature/tax belum terbukti. |
| P07-Q3 | Transaksi menyimpan amount/sign, source reference, original earning interval, recognition event, planned payment dan approval. Recurring allowance pindah ke rate card. Usulan medical: approved annual budget, accrual budget/12 per bulan, carry dalam tahun, tanpa automatic cash-out; reset/carry lintas tahun memerlukan policy eksplisit. | W+S; kandidat annual budget satu monthly base menurut worksheet perlu approval, bukan otomatis salary sekarang. |
| P07-Q4 | Jangan meniru pengurangan seluruh Other dari taxable gross. Taxability bergantung jenis transaksi dan bukti; reimbursement cash tidak otomatis tax-free. Pisahkan legitimate business expense, employee benefit, dan salary correction untuk review Tax. | W+S+L; [PMK 168/2023][tax]; classification aktual F. |

### P08 — potongan dan piutang

| ID | Usulan jawaban | Dasar / batas |
|---|---|---|
| P08-Q1 | Kasbon=internal loan ledger Finance; Wagely=EWA settlement/provider clearing, import dari provider berizin tanpa double cash reduction; REG=legacy Registrasi berdasarkan Pivot P5. REG tidak aktif tanpa jenis biaya, legal basis dan consent. | W+S; [Wagely][wagely] menjelaskan jenis layanan, actual transaction/owner F; label REG sedang. |
| P08-Q2 | Impor opening balance per obligation dengan as-of date dan approval. Cicilan mempunyai jadwal serta authorization; KASBON F/4 menunjukkan kandidat empat cicilan, bukan aturan semua pinjaman. Missing balance bukan zero; zero harus declaration eksplisit. | W+R+S+F. |
| P08-Q3 | Hitung statutory deductions dahulu, lalu voluntary obligations sesuai priority yang disetujui. Terapkan applicable deduction limits; voluntary installment yang tidak muat ditunda melalui approval, bukan membuat negative bank file. Negative net masuk exception review. | S+L; legal limit mengikuti [pengupahan][wage], tidak otomatis satu cap untuk semua jenis deduction. |
| P08-Q4 | Final run memakai bounded authorized deduction; sisa menjadi receivable/settlement Finance, bukan potong seluruh gaji otomatis. Reversal mengacu original posted installment; saldo berubah hanya saat event ledger sah, dengan reserve agar tidak dialokasikan dua run. | S+F; kontrak dan saldo actual diperlukan. |

### P09 — BPJS

| ID | Usulan jawaban | Dasar / batas |
|---|---|---|
| P09-Q1 | Siapkan JKK/JKM/JHT/JP/JKN dan perlakuan JKP applicable; membership/exemption effective-dated per participant. Nol workbook belum membuktikan exemption. Tidak ada automatic enrollment/unenrollment dari deduction kosong. | W+R+L; [BPJS Penerima Upah][bpjs]; participation aktual F. |
| P09-Q2 | Pisahkan wage base, employer/employee shares, floor/cap/risk dan rules per program/contribution month. Gunakan policy version tahun target; jangan membawa label UMP 2020 atau ceiling artikel lama sebagai default 2026. | R+L; [BPJS][bpjs], [PPU JKN][jkn], nominal/base/cap applicable perlu validasi. |
| P09-Q3 | Isi kelas JKK dari penetapan/dokumen kepesertaan perusahaan yang sah. Jangan memilih risiko tertinggi hanya karena pekerja satpam atau karena header workbook. | L+F; dokumen penetapan tidak ada dalam file. |
| P09-Q4 | Satu contribution month liability per program/participant, dengan eligible membership/upah versi sah. Jangan prorata BPJS mengikuti gaji kalender tanpa aturan program; movement/correction membuat linked liability adjustment. | S+L; tanggal membership dan treatment program actual F. |

### P10 — pajak

| ID | Usulan jawaban | Dasar / batas |
|---|---|---|
| P10-Q1 | Kandidat default GROSS: tax dibebankan ke pegawai, karena AU mengurangi AV/AW dan tidak tampak tax allowance terpisah. Tetap dukung NET/GROSS_UP melalui policy scope; jangan menganggap seluruh GMI gross tanpa penerimaan owner. | W+S; confidence sedang. |
| P10-Q2 | Identity/PTKP memakai Employee Finance yang terverifikasi, dengan history dan payroll snapshot. Marital status label saja tidak menentukan seluruh PTKP; resolve conflict oleh HR/Tax sebelum kalkulasi. PKWT tidak otomatis berarti subjek pajak pegawai tidak tetap. | R+S+L; [PMK 168/2023][tax], fakta individual F. |
| P10-Q3 | Band TER bersumber lampiran PP 58/2023 dengan category, effective date, subject eligibility dan boundary tests. Tabel workbook hanya pembanding; kategori unknown menjadi blocker. Non-final/final memakai metode applicable. | W+R+L; [PP 58/2023][ter], [materi resmi DJP][taxguide]. |
| P10-Q4 | Gunakan matrix taxable component: cash earning, noncash taxable benefit dan exclusions terpisah. Employer JKK/JKM/JKN dan employer JHT/JP tidak digabung sebagai satu treatment. Kamus nature medical/Other tetap perlu classification. | S+L; [PMK 168/2023 Pasal 5 dan 7][tax]. |
| P10-Q5 | YTD memakai accepted historical tax ledger dan bukti potong/opening records berizin; jangan menjumlah bulan dari workbook yang tahunnya campur. Rehire dan riwayat employer lain diperlakukan menurut fakta/rule, tanpa penggabungan otomatis. | S+F; opening data actual tidak dapat ditebak. |
| P10-Q6 | Final period mengikuti fakta Desember/berhenti applicable; final reconciliation, less/over-withholding dan refund/settlement tercatat. Threshold/PKP/statutory rounding mengikuti rules, bukan generic ROUND_HALF_UP semuanya. | R+L; [materi DJP][taxguide]; hasil/YTD actual F. |
| P10-Q7 | Catat payment event dan income-due event. Untuk cash income, saat terutang mengacu peristiwa pembayaran atau terutangnya penghasilan yang lebih dahulu; bank settlement bukan satu-satunya penentu masa. Tambahkan tax recognition reason/source. | L; [PMK 168/2023 Pasal 19][tax]. Ini melengkapi arah settlement yang sebelumnya conditional. |

### P11 — integritas sumber

| ID | Usulan jawaban | Dasar / batas |
|---|---|---|
| P11-Q1 | Dua duplicate Employee+Month groups masuk quarantine sampai dipisah menjadi legitimate costing slice/correction atau source error. Regular duplicate tidak dipilih latest-wins; split allocation harus menaut satu obligation yang sama. | W+R+S; klasifikasi dua group actual F. |
| P11-Q2 | Buat manifest workbook hash + sheet/cell + external source owner/version/as-of. External cached values tidak diterima sebagai rate/payment authority tanpa source approval. Source absent menjadi blocker komponen terkait. | W+R+S+F. |
| P11-Q3 | AW manual adalah historical candidate, bukan input engine baru. Recompute dari komponen approved; semua perbedaan manual/formula mempunyai reason. Output transfer #REF! dibangun dari approved results dan verified bank data. | W+S; 256 identified rows AW manual; alasan actual F. |
| P11-Q4 | Release quarantine melalui mapping exact identity/year/run, penyelesaian duplicate/error, source manifest lengkap, component reconciliation dan independent reviewer. Evidence tersimpan di tempat berizin; approval mengikat exact import revision. | R+S; tidak memerlukan bypass owner domain. |

### GOV — fungsi dan approval

| ID | Usulan jawaban | Dasar / batas |
|---|---|---|
| GOV-Q1 | Maker operator HR/Payroll; compensation approver HR/Payroll independen sesuai governance accepted; finance payment authorization terpisah. Scope tenant/Site dan periode berlaku eksplisit. Tidak membuat grant otomatis. | R+S+F; akun aktual tidak dapat dipilih dari workbook. |
| GOV-Q2 | Tenant menunjuk backup independent approver/delegation berjangka; creator/editor/beneficiary tetap tidak boleh approve. Bila tidak ada aktor sah, workflow tetap blocked. | R+S+F; nama akun melalui setup berizin. |
| GOV-Q3 | Owner bisnis menerima kamus/formula; HR menerima eligibility; Tax/Finance menerima statutory dan reconciliation; operator menerima UAT; engineering membuktikan technical checks. Satu akun tidak otomatis memenuhi semua authority. | S+F; pengesah actual belum ditetapkan. |

### REC — sepuluh kasus dan acceptance

Semua expected amount pada REC merupakan deliverable independent calculation,
bukan angka yang dapat dikarang dari standar. Contoh sintetis berikut menjawab
**perilaku yang harus diuji**, sementara nilai payroll nyata tetap F.

| ID | Usulan expected behavior / contoh sintetis | Dasar / batas |
|---|---|---|
| REC-01 | Full 16–15 memperoleh full MONTHLY rate; approved allowance/OT dan statutory layers terpisah; compare komponen dan net. | R+S; actual expected component amounts F. |
| REC-02 | Kalender mencakup akhir bulan/leap day; payday 10 bulan berikutnya plus bank calendar adjustment, seperti bagian 3. | R+S; actual calendar F. |
| REC-03 | Rp3.100.000 × 15/31 = Rp1.500.000 untuk employment joiner; paid/unpaid tidak double reduce. | S; arithmetic, bukan real net pay. |
| REC-04 | Dua employment episodes terpisah oleh gap; contoh rate Rp3.000.000, masing-masing 10 hari pada periode 30 hari menghasilkan Rp2.000.000. Final/YTD mengikuti fakta. | R+S; actual episodes/tax facts F. |
| REC-05 | Periode 30 hari, 15 hari rate Rp3 juta dan 15 hari Rp6 juta menghasilkan Rp4,5 juta; allocation per Site menjumlah tepat sekali. | R+S; real rate cards F. |
| REC-06 | THR net obligation Rp3 juta dan settled allocation Rp3 juta menghasilkan outstanding Rp0; tidak menambah pembayaran reguler lagi atau mengulang tax recognition. | R+S; contoh hanya jika settlement sah. |
| REC-07 | Program membership/rule boundaries, wage base, cap/risk, shares serta contribution month diuji terpisah dari net. | L+S; actual rules/program source diperlukan. |
| REC-08 | TER category/lower-upper boundaries, aggregate beberapa run satu masa, YTD/final refund/reconciliation diuji terhadap applicable official examples. | L+S; [DJP][taxguide], actual YTD F. |
| REC-09 | Balance Rp1 juta dan authorized installment Rp250 ribu meninggalkan Rp750 ribu; reversal memulihkan saldo sekali dan tidak menduplikasi earning adjustment. | S; actual consent/ledger F. |
| REC-10 | Duplicate/error/source stale ditolak; accepted source replacement mempunyai lineage. Net cache matching tidak membuktikan source atau statutory correctness. | W+R+S. |
| REC-Q1 | Pertahankan kategori MATCH, ROUNDING, EXCEL TYPO, LEGACY RULE, REGULATION CORRECTION, POLICY DIFFERENCE, UNKNOWN. Reviewer menerima reason per komponen; UNKNOWN tidak lulus. | R+S; jangan memaksa parity Excel. |
| REC-Q2 | Usulan accepted-rule result tolerance Rp0 setelah quantization yang sama. Saat diagnosis raw-cache vs rounded line, laporkan rounding difference, bukan menutupi dengan blanket net tolerance. | S; angka acceptance policy belum disahkan. |

### DEP — Duty Coverage

| ID | Usulan jawaban | Dasar / batas |
|---|---|---|
| DEP-Q1 | Pertahankan FULL_SHIFT_OVERTIME sebagai arah existing; EXTRA_DAY_RATE tidak diaktifkan. Payroll menerima amount dari approved locked Overtime setelah target-rule acceptance. | R; final coverage policy tetap deferred. |
| DEP-Q2 | Payability SO asal tetap milik Leave/Timesheet; coverage tidak membuat paid sick menjadi unpaid. Unknown classification memblokir deduction. | R+S; accepted real policy F. |
| DEP-Q3 | Rate/day type/multiplier/rounding ditentukan Overtime policy applicable; allowance memakai compensation rule; Tax mengikuti component treatment. Tidak menerima rate manual dari coverage payroll UI. | R+L+S; [PP 35/2021][ot], actual source F. |
| DEP-Q4 | Baseline 22 dan actual 23: MONTHLY base tidak ditambah satu daily base sekaligus OT untuk duty yang sama; tepat satu approved coverage OT. DAILY cohort perlu rule yang memastikan same duty tidak dikompensasi ganda. | R+S; real-case reconciliation tetap F. |
| DEP-Q5 | Reopen upstream membuat draft stale; relock/recalculate dengan revision baru. Approved tetap immutable; delta melalui linked adjustment/reversal dengan tax/payment impact review. | R+S. |
| DEP-Q6 | Engineering local tests tidak menggantikan operational Attendance acceptance. Simpan referensi operator UAT Attendance sebelum coverage payroll freeze; fungsi HR/Operations dan Payroll menerima hasil terkait. | R+F; acceptance actual belum ada. |

### REL — scope, migration dan activation

| ID | Usulan jawaban | Dasar / batas |
|---|---|---|
| REL-Q1 | Core pertama: dua kalender, MONTHLY/DAILY sesuai pilot, accepted rates/components, canonical time, BPJS/tax, complete deductions/transactions applicable, run review, bank/cash dan payslip/register. Komponen unfinished harus explicit non-applicable; jika nilainya ada, block Employee/cohort terkait, jangan tampilkan partial net sebagai final. | W+S; scope pilot actual F. |
| REL-Q2 | Freeze hanya setelah owner menerima kamus/defaults applicable, statutory facts lengkap, REC independent results dan engineering gates lulus. Proposal ini menyediakan jawaban desain, bukan tanda freeze. | R+S; acceptance/sign-off actual F. |
| REL-Q3 | Pilih satu cohort kecil dengan approved sources, jalankan parallel run dua kalender pada scope representatif; cutover bertahap per Site/pay group. Pemilihan Site/year/date actual melalui owner. | S+F; jangan mengambil tanggal hari ini sebagai production target. |
| REL-Q4 | Migrasikan opening compensation versions, tax/YTD, loan/Wagely/REG balances, medical entitlement, THR/payment allocations dan liabilities dengan as-of date, manifest dan reconciliation. Payroll historis sebagai immutable imported history, bukan regenerate dengan rate sekarang. | W+S+F; source opening actual diperlukan. |
| REL-Q5 | Assign Finance reconciliation owner, engineering migration/recovery owner dan operations backup owner. Disposable rehearsal + restore proof; stop untuk source ambiguity, statutory mismatch, unexplained difference, duplicate payment atau scope leak. | S+F; person/target/acceptance actual belum ada. |
| REL-Q6 | Proposal tidak memberi izin migration operational DB, production activation atau pembayaran. Siapkan reviewable migration/recovery/UAT evidence; minta otorisasi target setelah gate terpenuhi. | R+F; task ini hanya rancangan/dokumentasi. |

## 9. Referensi resmi dan koreksi terhadap workbook

Referensi diperiksa pada 4 Oktober 2026. Desain harus mengikat rule version kepada
periode target; tidak menganggap contoh artikel tahun lain berlaku otomatis.

| Sumber | Implikasi yang digunakan |
|---|---|
| [PMK 168/2023][tax] | Cash-income tax recognition memperhatikan pembayaran atau income due, yang lebih dahulu. Employer JKK/JKM/health dan employer pension/old-age contribution mempunyai treatment berbeda. |
| [PP 58/2023][ter] dan [materi DJP tentang TER][taxguide] | Applicable non-final calculation dan final reconciliation dipisahkan; tabel TER workbook diverifikasi terhadap sumber resmi. |
| [PP 35/2021][ot] | Hourly statutory OT mempunyai basis/divisor dan multiplier; pembayaran dengan nama lain memerlukan dasar dan pembandingan applicable. Settlement PKWT memerlukan contract source. |
| [Permenaker 6/2016][thr] | THR mempunyai tenure/basis/category/deadline sendiri, termasuk perbedaan PKWT/PKWTT leaver; tidak menunggu payroll reguler jika deadline lebih awal. |
| [PP 49/2025 pada JDIH Kemnaker][wage] | Pengupahan telah memiliki perubahan kedua terhadap PP 36/2021; validasi salary floor/deduction/paid absence memakai aturan applicable beserta perubahan, bukan header UMP 2020. |
| [BPJS Penerima Upah][bpjs] dan [informasi PPU JKN][jkn] | Program, participation, base, employer/employee share, risk, cap dan effective period perlu dipisahkan. Tidak menetapkan ceiling 2026 dari artikel 2025. |
| [Oracle reconciliation payments][reconcile] | Bank/cash payment transactions dan hasil calculation perlu direkonsiliasi; status failed/rejected/settled tersendiri. Dipakai sebagai pembanding fitur, bukan kewajiban hukum. |
| [FAQ resmi Wagely][wagely] | Jenis layanan EWA; provider transaction, fee dan agreement GMI tetap fakta aktual terpisah. |

Workbook menambahkan employer BPJS dalam gross lalu membaliknya di deduction.
Model tujuan memisahkan cash, noncash taxable benefit dan employer cost sejak awal;
AO/AQ reversal tidak menjadi employee deduction kedua. Formula `AS=AH−V−AN`
dan variasi `−T` adalah legacy evidence yang perlu statutory comparison, bukan
taxable-gross specification baru.

## 10. Gap runtime yang harus masuk roadmap existing

| Gap yang diperiksa | Arah penyelesaian desain |
|---|---|
| `_payroll_cycle_cutoff_config` membaca tenant-wide `pay_cycle_cutoff` | Effective-dated per-Site pay group; policy lama dipertahankan selama migration/cutover berizin. |
| `_payroll_period_info`: MID_MONTH payday 16, MONTH_END payday min(30,last day) pada bulan yang sama | Pisahkan interval earning dari payday rule GMI 30 / 10 bulan berikutnya. Accepted direction belum runtime. |
| `payroll_engine.py` memakai float, generic attendance prorata dan annualized_simplified tax | Versioned Decimal component engine dan tax applicable; tidak sekadar mengganti label. |
| `PayrollCompensationService.resolve` memerlukan baseline dan mengenali exception linked | Usulan missing-baseline diselesaikan approved baseline; standalone override tidak dibuka diam-diam. |
| `payroll_components.py` mempunyai 27 PROPOSED mappings | Usulan classification tidak diaktifkan hanya karena dokumen ini memberi nama. |
| `/api/payroll/generate` menerima email/salary input dan menyimpan existing profile; record grain existing berbeda dari run tujuan | Evolusi melalui canonical adapter dan explicit run identity; compatibility consumer diaudit sebelum perubahan/removal. |
| G1 Matrix adalah diagnostic projection; source hash bukan persistent GMI authorization snapshot | G2 mengikuti real calculation/run snapshots, bukan menjadikan readiness token approval. |
| Publikasi payslip existing berbasis approved + approved_at + official source | Pertahankan security/publication contract; payment status disimpan tersendiri. |

Perbedaan tersebut adalah **design-to-runtime gaps**, bukan klaim bahwa keputusan
owner sebelumnya dibatalkan atau semua functionality existing rusak. Proposal ini
tidak mengubah canonical architecture/status sertifikasi.

## 11. Urutan implementasi yang disarankan

Gunakan fase/batch [roadmap GMI existing](../../06-EXECUTION/active-roadmaps/real-gmi-payroll.md),
dengan paket berikut sebagai pengelompokan praktis; tidak membuat roadmap tandingan.

1. **P0: modul dan konfigurasi draft.** Dua kalender, MONTHLY/DAILY, kamus komponen,
   metode/nilai editable dan source requirements; parameter unknown ditandai.
   Checkpoint preview sintetis tersedia, tanpa aktivasi policy nyata.
2. **P0: H/I dan simulasi.** Independent expected results/boundary tests memakai
   fixtures; review formula dapat berjalan tanpa actual opening facts.
3. **P0/P1: J/K/G2/L draft.** Rancang konfigurasi versioned, peserta, snapshots,
   runs/review dan official adapters dengan guard existing serta verification.
4. **P1: M/N draft.** Struktur settlement, slips/register/liabilities; pakai fixture
   dan snapshot yang sama sebelum integrasi/payment aktual.
5. **Formula Gate/O: validasi dan cutover.** Saat sumber tersedia, lengkapi actual
   scope/rates/time/ledger, applicable statutory dan reconciliation; Formula Gate
   PASS, Finance/Tax/UAT acceptance dan otorisasi target mendahului pemakaian aktual.

Approval desain dapat menutup pilihan modul dan defaults sekaligus. Operator tidak
perlu ditanya ulang untuk setiap pilihan yang owner sudah terima; hanya fakta
actual, bukti, dan acceptance yang belum tersedia perlu dilengkapi.

## 12. Fakta aktual yang masih diperlukan

| Paket fakta | Mengapa standar umum tidak dapat menjawab |
|---|---|
| Tahun target, Site/pay group, cutover date dan bank calendar | Workbook mempunyai header tahun yang bertentangan. |
| Rate card/employee exception approved, basis upah dan tanggal berlaku | Excel menampilkan amount tetapi tidak membuktikan approval/kontrak. |
| Verified Employee employment, tax profile, membership, JKK risk dan annual cap applicable | Merupakan fakta kepesertaan/identitas/penetapan, bukan pilihan UI. |
| Opening YTD, kasbon/Wagely/REG balances dan consent | Cached deduction bukan saldo atau otorisasi. |
| THR settlement/payment references dan outstanding obligations | AA=AL belum membuktikan pembayaran. |
| Medical entitlement/receipt serta alasan Other/Backpay aktual | Label dan saldo tidak membuktikan nature setiap transaksi. |
| Akun maker/independent approver/backup dan authority Finance/Tax/UAT | Tidak ada source account assignment pada workbook. |
| Independent reconciliation hasil pilot dan otorisasi target | Tidak dapat diganti dengan synthetic arithmetic atau dokumentasi desain. |

**P0 dilanjutkan lokal:** kamus komponen, formula draft dan reference pack sintetis
tersedia pada [spesifikasi P0](gmi-payroll-p0-formula-specification.md). Kelanjutan
P0 adalah modul draft, konfigurasi dan run/review sintetis secara iteratif. Approved
source manifest/statutory dan rekonsiliasi nyata diperlukan sebelum freeze H/I dan
pemakaian aktual, bukan prerequisite seluruh pembangunan. Formula/policy acceptance
baru, data nyata, migration operational dan production activation mengikuti mandat
yang sesuai; checkpoint lokal tidak mengotorisasi semuanya.

[tax]: https://jdih.kemenkeu.go.id/download/e60a82e0-b218-40f5-9d18-b924aa1e11ce/2023pmkeuangan168.pdf
[ter]: https://jdih.kemenkeu.go.id/dok/pp-58-tahun-2023
[taxguide]: https://stats.pajak.go.id/sites/default/files/2024-02/PMK%20168%20Tahun%202023%20Tentang%20PPh%20Pasal%2021%20TER.pdf
[ot]: https://jdih.kemnaker.go.id/asset/data_puu/PP352021.pdf
[thr]: https://peraturan.bpk.go.id/Download/252116/Kemnaker%20No.%206%20Tahun%202016.pdf
[wage]: https://jdih.kemnaker.go.id/peraturan/detail/2802/peraturan-pemerintah-nomor-49-tahun-2025
[bpjs]: https://www.bpjsketenagakerjaan.go.id/penerima-upah.html
[jkn]: https://web.bpjs-kesehatan.go.id/uploads/information/4bd28c6ea8f022040f6eb93cfcd6e723.pdf
[reconcile]: https://docs.oracle.com/en/cloud/saas/human-resources/faagp/reconcile-payroll-payments.html
[wagely]: https://www.wagely.app/faqs/
