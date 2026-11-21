/**
 * payroll_policy_field_info.js
 * Modal Penjelasan Rinci Field Setup Policy Payroll
 * Menampilkan panduan komprehensif aturan perhitungan, formula, dan dampak operasional.
 * Catatan: Badge khusus dihilangkan agar tampilan lapang dan bebas benturan teks.
 */
(() => {
  'use strict';

  const FIELD_DETAILS = {
    calculation_scheme: {
      title: 'Skema Perhitungan (Payroll Calculation Scheme)',
      subtitle: 'Metode fundamental kalkulasi penghasilan kotor (Gross Salary) dan perlakuan presensi.',
      overview: 'Skema Perhitungan adalah kebijakan penentu utama bagaimana penghasilan dasar karyawan dikalkulasi oleh payroll engine. Pilihan ini berdampak langsung pada struktur slip gaji, apakah penghasilan dihitung secara akumulatif berdasarkan kehadiran aktual karyawan (duty-based prorata) atau menggunakan upah bulanan utuh dengan pengurangan denda absen (full monthly with deduction).',
      optionsTitle: 'Perbandingan Opsi & Perhitungan Output',
      options: [
        {
          name: 'Prorated berdasarkan kehadiran (PRORATED_ATTENDANCE)',
          formula: 'Gaji Bruto = Hari Hadir (Attendance Days) × Upah Harian (Daily Rate)\ndi mana: Daily Rate = Gaji Pokok ÷ Hari Terjadwal',
          output: 'Jika skema perhitungan dipilih Prorated berdasarkan kehadiran, maka outputnya akan menghitung upah karyawan hanya berdasarkan jumlah hari kerja aktual saat mereka bertugas/hadir. Hari tidak hadir (mangkir/alpa atau off di luar hak) secara otomatis tidak menghasilkan upah, sehingga tidak ada pemotongan denda absen terpisah di kolom potongan slip gaji.',
          example: 'Gaji Pokok Rp 4.200.000 dengan Hari Terjadwal 21 hari (Daily Rate = Rp 200.000/hari). Jika karyawan hadir 18 hari, maka output Gaji Bruto = 18 × Rp 200.000 = Rp 3.600.000. Kolom potongan absen tercatat Rp 0.',
          recommendation: 'Sangat direkomendasikan untuk pekerja shift lapangan, security guard, cleaning service, pekerja harian lepas (daily worker), perbantuan, atau penempatan outsourcing berbasis presensi fisik ketat.'
        },
        {
          name: 'Gaji bulanan penuh dikurangi potongan (FULL_MONTHLY_DEDUCTION)',
          formula: 'Gaji Bruto = Gaji Pokok Utuh (Full Salary Base)\nPotongan Absen = Hari Mangkir/Alpa × Corp Rate',
          output: 'Jika skema perhitungan dipilih Gaji bulanan penuh dikurangi potongan, maka outputnya akan menetapkan gaji pokok utuh 1 bulan penuh sebagai baseline penghasilan kotor. Namun, apabila terdapat hari ketidakhadiran tanpa izin sah (mangkir/alpa), sistem akan memotong gaji secara eksplisit pada kolom komponen potongan (deduction).',
          example: 'Gaji Pokok Rp 4.200.000 dengan Hari Terjadwal 21 hari (Corp Rate = Rp 200.000/hari). Jika karyawan alpa 3 hari, output Gaji Bruto tetap tercatat Rp 4.200.000, namun muncul komponen Potongan Absen sebesar Rp 600.000 (3 × Rp 200.000). Gaji kotor setelah penalti presensi menjadi Rp 3.600.000 sebelum potongan PPh 21 dan BPJS.',
          recommendation: 'Standar untuk staf kantor pusat/cabang (back-office), manajemen, PKWTT (karyawan tetap), atau penempatan dengan kontrak kerja yang menjamin upah bulanan dengan klausul penalti disiplin kehadiran.'
        }
      ],
      downstream: [
        '<strong>Persistensi Database:</strong> Menyimpan konfigurasi ini langsung mengupdate kolom canonical <code>sites.payroll_calculation_scheme</code> di database dan berlaku untuk seluruh personil pada penempatan ini.',
        '<strong>Readiness Generate:</strong> Payroll engine membaca konfigurasi ini secara otomatis untuk mengunci kalkulator presensi saat pembuatan draf slip gaji.'
      ]
    },

    schedule_days: {
      title: 'Hari Terjadwal (Project Scheduled Days)',
      subtitle: 'Angka patokan total hari kerja operasional standar project dalam satu periode penggajian.',
      overview: 'Hari Terjadwal adalah <strong>value yang digunakan untuk menghitung nilai upah harian standar (Daily Rate) dan formula Corporate Daily Rate (Corp Rate)</strong>. Angka ini merepresentasikan jumlah hari kerja normal yang berlaku bagi project/site dalam satu bulan siklus penggajian (standar 21 atau 22 hari kerja untuk pola 5 hari/minggu, atau 25-26 hari kerja untuk pola 6 hari/minggu).',
      optionsTitle: 'Fungsi Perhitungan & Dampak Terhadap Output',
      options: [
        {
          name: '1. Sebagai Pembagi Upah Harian (Daily Rate Divisor)',
          formula: 'Daily Rate = Gaji Pokok ÷ Hari Terjadwal',
          output: 'Value ini digunakan secara langsung oleh payroll engine untuk membagi gaji pokok bulanan menjadi nilai satuan rupiah per satu hari kerja.',
          example: 'Jika Gaji Pokok Rp 4.200.000 dan Hari Terjadwal diisi 21 hari, maka Daily Rate = Rp 200.000/hari. Jika Hari Terjadwal diset 25 hari, maka Daily Rate menjadi Rp 168.000/hari.',
          recommendation: 'Pastikan angka hari terjadwal sesuai kesepakatan kontrak penempatan agar nilai upah harian karyawan akurat.'
        },
        {
          name: '2. Sebagai Pembagi Formula Corp Rate & Denda Absen',
          formula: 'Corp Rate = (Gaji Pokok + Fixed OT) ÷ Hari Terjadwal',
          output: 'Value ini menjadi penyebut resmi dalam menghitung Corp Rate yang digunakan sebagai tarif pengali potongan ketidakhadiran (mangkir/alpa) pada skema gaji bulanan penuh.',
          example: 'Gaji Pokok Rp 4.000.000 + Fixed OT Rp 200.000 = Rp 4.200.000. Dibagi Hari Terjadwal 21 = Rp 200.000/hari. Jika karyawan mangkir 2 hari, maka potongan absen = 2 × Rp 200.000 = Rp 400.000.',
          recommendation: 'Nilai ini seragam untuk seluruh personil dalam project yang sama guna menjamin kepastian tarif operasional.'
        }
      ],
      downstream: [
        '<strong>Pencegahan Disparitas:</strong> Menjadi patokan baseline yang stabil dan terstandarisasi, mencegah fluktuasi kalender acak yang dapat merugikan karyawan atau perusahaan.',
        '<strong>Audit Presensi:</strong> Terhubung dengan modul Roster & Shift untuk mengukur persentase pemenuhan komitmen jam kerja bulanan.'
      ]
    },

    daily_treatment: {
      title: 'Treatment Daily (Perlakuan Tunjangan Harian)',
      subtitle: 'Kebijakan perhitungan tunjangan harian (makan/transport/kehadiran) terhadap presensi riil.',
      overview: 'Treatment Daily mengatur bagaimana tunjangan yang melekat pada kehadiran fisik harian (seperti uang makan harian, transport harian, atau insentif kehadiran) diperlakukan terhadap kehadiran aktual karyawan dalam periode berjalan.',
      optionsTitle: 'Perbandingan Opsi & Perhitungan Output',
      options: [
        {
          name: 'Prorata Hari Masuk / Duty-based (ATTENDANCE_DUTY_BASED)',
          formula: 'Total Tunjangan Harian = Hari Hadir Aktual × Besaran Tunjangan Harian',
          output: 'Jika opsi ini dipilih, maka outputnya akan membayarkan tunjangan harian hanya untuk hari-hari saat karyawan benar-benar melakukan check-in dan bertugas di lokasi. Hari off, cuti, sakit, izin, atau absen tidak mendapatkan uang tunjangan harian ini.',
          example: 'Tunjangan makan harian Rp 25.000/hari. Jika karyawan hadir 19 hari dari 21 hari kerja, maka output tunjangan makan yang diterima = 19 × Rp 25.000 = Rp 475.000.',
          recommendation: 'Sangat cocok untuk uang transport dan uang makan operasional di mana biaya hanya timbul jika personil hadir di lapangan.'
        },
        {
          name: 'Didapat Penuh / Tanpa Hitung Absen (FIXED_FULL)',
          formula: 'Total Tunjangan Harian = Nominal Flat 1 Bulan Penuh',
          output: 'Jika opsi ini dipilih, maka outputnya akan membayarkan tunjangan harian secara utuh dan flat satu bulan penuh, tanpa dikurangi atau dipengaruhi oleh jumlah hari ketidakhadiran karyawan.',
          example: 'Tunjangan harian Rp 25.000/hari dengan estimasi 21 hari (Rp 525.000). Meskipun karyawan hanya masuk 15 hari, output tunjangan yang diterima tetap utuh Rp 525.000.',
          recommendation: 'Cocok untuk tunjangan posisi/jabatan atau tunjangan paket tetap yang telah disepakati dibayar penuh setiap bulan.'
        },
        {
          name: 'Belum ditetapkan (UNRESOLVED)',
          formula: 'Status Open / Pending Review',
          output: 'Jika opsi ini dipilih, maka outputnya sistem menandai bahwa kebijakan tunjangan harian belum final. Evaluasi kesiapan (Readiness) akan meminta operator menetapkan opsi definitif sebelum proses batch generate dapat dijalankan.',
          example: 'Draf slip gaji akan memunculkan tanda review pada komponen tunjangan harian.',
          recommendation: 'Segera tentukan antara Prorata Hari Masuk atau Didapat Penuh sebelum tanggal cutoff payroll.'
        }
      ],
      downstream: [
        '<strong>Sinkronisasi Presensi:</strong> Terhubung langsung dengan data check-in/out terverifikasi dari modul Attendance (ADR-005).',
        '<strong>Komponen Gaji Bersih:</strong> Akumulasi tunjangan harian otomatis masuk ke pos pendapatan penambah gaji kotor (Gross Earning).'
      ]
    },

    pay_date: {
      title: 'Tanggal Bayar Terjadwal (Scheduled Disbursement Date)',
      subtitle: 'Tanggal resmi pencairan atau distribusi transfer payroll kepada seluruh personil.',
      overview: 'Tanggal Bayar Terjadwal adalah tanggal resmi eksekusi pencairan gaji (payday/disbursement date) dari kas perusahaan kepada rekening karyawan untuk periode penggajian terkait.',
      optionsTitle: 'Fungsi Operasional & Dampak Terhadap Output',
      options: [
        {
          name: '1. Acuan Masa Pajak PPh 21 Efektif (TER)',
          formula: 'Masa Pajak = Bulan & Tahun pada Tanggal Bayar',
          output: 'Berdasarkan regulasi perpajakan resmi (PP 58/2023 dan PMK 168/2023), saat terutangnya PPh 21 adalah pada tanggal pembayaran penghasilan. Tanggal bayar menentukan kategori tarif TER bulanan yang berlaku sah.',
          example: 'Gaji periode kerja Oktober yang dibayarkan pada 01 November 2026 akan terutang dan dilaporkan pada masa pajak November 2026.',
          recommendation: 'Pastikan tanggal bayar sesuai dengan kalender kas dan jadwal pelaporan SPT Masa PPh 21 perusahaan.'
        },
        {
          name: '2. Validasi Snapshot Kepesertaan BPJS & Batch Transfer Bank',
          formula: 'Cutoff Validasi Status Aktif BPJS & Bilyet Giro Bank',
          output: 'Menjadi tanggal dasar verifikasi keaktifan nomor kepesertaan BPJS Ketenagakerjaan (NPP) & BPJS Kesehatan. Tanggal ini dicetak formal pada slip gaji dan header file transfer perbankan.',
          example: 'Format file batch payroll perbankan (BCA, Mandiri, BRI) menggunakan value tanggal bayar ini sebagai effective value date transfer.',
          recommendation: 'Hindari tanggal bayar jatuh pada hari libur nasional atau akhir pekan agar proses transfer bank tidak tertunda.'
        }
      ],
      downstream: [
        '<strong>Slip Gaji Karyawan:</strong> Tanggal bayar tertera sebagai bukti formal pengesahan penerimaan upah.',
        '<strong>Penguncian Transaksi:</strong> Menandai batas akhir siklus audit sebelum status record penggajian diarsip dan dikunci (locked).'
      ]
    },

    corp_rate: {
      title: 'Formula Corp Rate (Corporate Daily Rate Formula)',
      subtitle: 'Rumus baku perhitungan upah harian standar perusahaan untuk kompensasi dan penalti presensi.',
      overview: 'Formula Corp Rate menetapkan rumus matematika yang digunakan untuk membentuk nilai upah harian standar korporat (Corporate Daily Rate) yang disepakati untuk penempatan Project ini.',
      optionsTitle: 'Perbandingan Opsi & Perhitungan Output',
      options: [
        {
          name: '(Gaji + FIX OT) ÷ Hari Terjadwal (BASE_PLUS_FIX_OT_OVER_PROJECT_SCHEDULE)',
          formula: 'Corp Rate = (Gaji Pokok + Fixed Overtime) ÷ Hari Terjadwal',
          output: 'Jika opsi ini dipilih, maka outputnya akan menghitung upah harian dengan menggabungkan Gaji Pokok bersama tunjangan lembur tetap (Fixed OT), kemudian dibagi Hari Terjadwal Project. Nilai Corp Rate ini menjadi patokan resmi dalam menghitung potongan denda ketidakhadiran (alpa) dan kompensasi harian resmi.',
          example: 'Gaji Pokok Rp 4.000.000, Fix OT Rp 200.000, Hari Terjadwal 21 hari. Maka Corp Rate = (4.000.000 + 200.000) ÷ 21 = Rp 200.000/hari. Nilai Rp 200.000 inilah yang menjadi dasar pengali penalti 1 hari absen.',
          recommendation: 'Sangat disarankan untuk seluruh operasional outsourcing di mana kesepakatan komersial dengan klien memasukkan Fixed OT ke dalam baseline billing harian.'
        },
        {
          name: 'Belum ditetapkan (UNRESOLVED)',
          formula: 'Status Open / Pending Review',
          output: 'Jika opsi ini dipilih, maka outputnya formula Corp Rate belum disahkan. Sistem akan meminta konfirmasi konfigurasi agar perhitungan potongan denda absen tidak tertunda saat generate slip.',
          example: 'Evaluasi kesiapan generate akan menampilkan status peringatan kuning pada verifikasi policy.',
          recommendation: 'Pilih formula (Gaji + FIX OT) ÷ Hari Terjadwal untuk mengaktifkan perhitungan otomatis.'
        }
      ],
      downstream: [
        '<strong>Penalti Ketidakhadiran:</strong> Menjadi dasar pengali utama bagi modul Perlakuan Absen.',
        '<strong>Transparansi Kontrak:</strong> Menjamin sinkronisasi antara billing komersial ke klien dengan perhitungan kompensasi personil di lapangan.'
      ]
    },

    external_overtime: {
      title: 'Lembur Eksternal (External Overtime Treatment)',
      subtitle: 'Penyajian dan perlakuan komponen lembur tugas luar atau jam lembur operasional disetujui.',
      overview: 'Lembur Eksternal mengatur bagaimana hak atas upah kerja lembur operasional yang telah diverifikasi dan dikunci (Approved Overtime locked dari modul Timesheet) dibukukan pada struktur slip gaji.',
      optionsTitle: 'Perbandingan Opsi & Perhitungan Output',
      options: [
        {
          name: 'Komponen Earning Terpisah (SEPARATE_EARNING)',
          formula: 'Pendapatan Lembur = Jam Lembur Disetujui × Tarif Upah Lembur Per Jam',
          output: 'Jika opsi ini dipilih, maka outputnya nilai uang lembur yang berasal dari jam kerja lembur disetujui akan disajikan sebagai baris pendapatan mandiri (earning) berlabel "Lembur Disetujui" pada slip gaji. Komponen ini terpisah tegas dari Gaji Pokok maupun Fixed OT.',
          example: 'Karyawan memiliki lembur yang disetujui 12 jam dengan nilai total Rp 350.000. Pada slip gaji, nilai Rp 350.000 akan tercantum di baris khusus "Lembur Disetujui", terpisah dari Gaji Pokok.',
          recommendation: 'Standar wajib untuk transparansi audit ketenagakerjaan, slip gaji informatif bagi personil, dan rekonsiliasi penagihan invoice ke klien pihak ketiga.'
        },
        {
          name: 'Belum ditetapkan (UNRESOLVED)',
          formula: 'Status Open / Pending Review',
          output: 'Jika opsi ini dipilih, maka outputnya perlakuan lembur belum final; evaluator kesiapan payroll akan menandai perlunya konfirmasi sebelum slip gaji resmi diterbitkan.',
          example: 'Komponen lembur pada rincian payroll akan menunggu mapping kategori earning.',
          recommendation: 'Pilih Komponen Earning Terpisah agar lembur otomatis terpetakan rapi.'
        }
      ],
      downstream: [
        '<strong>Timesheet & Overtime Locked (ADR-005):</strong> Membaca data jam lembur yang telah melalui alur persetujuan resmi dan dikunci pada modul kehadiran.',
        '<strong>Objek PPh 21:</strong> Penghasilan lembur otomatis diakumulasikan ke dalam penghasilan bruto kena pajak.'
      ]
    },

    rounding: {
      title: 'Pembulatan Non-Statutory (Rounding Method)',
      subtitle: 'Aturan pembulatan desimal mata uang Rupiah pada komponen penghasilan non-wajib.',
      overview: 'Pembulatan Non-Statutory mengatur konversi nilai pecahan sen/desimal pada nominal akhir gaji bersih (Take Home Pay) dan komponen gaji di luar pungutan pajak statutory resmi pemerintah.',
      optionsTitle: 'Perbandingan Opsi & Perhitungan Output',
      options: [
        {
          name: 'Half-Up ke Rupiah Penuh (HALF_UP_IDR)',
          formula: 'Pecahan desimal ≥ 0,50 dibulatkan ke atas (+Rp 1)\nPecahan desimal < 0,50 dibulatkan ke bawah (Rp 0)',
          output: 'Jika opsi ini dipilih, maka outputnya akan membulatkan total penerimaan bersih (Take Home Pay / THP) menjadi angka bulat Rupiah penuh tanpa angka sen di belakang koma. Hal ini menghilangkan masalah kegagalan transfer pada sistem batch perbankan.',
          example: 'Hasil kalkulasi gaji bersih menghasilkan Rp 4.150.250,65. Dengan pembulatan Half-Up, output slip gaji dan transfer bank menjadi Rp 4.150.251 bulat. Jika hasilnya Rp 4.150.250,40, maka menjadi Rp 4.150.250.',
          recommendation: 'Sangat disarankan untuk seluruh penggajian transfer bank (payroll batch BCA, Mandiri, BRI, BNI, dll).'
        },
        {
          name: 'Tanpa Pembulatan (NONE)',
          formula: 'Nilai desimal dipertahankan tanpa pembulatan',
          output: 'Jika opsi ini dipilih, maka outputnya nilai akhir gaji mempertahankan angka desimal apa adanya sesuai hasil kalkulasi matematis murni (misal: Rp 4.150.250,654).',
          example: 'Nilai tetap tampil dengan koma di slip gaji.',
          recommendation: 'Hanya digunakan jika perusahaan memiliki ketentuan khusus pembukuan akuntansi desimal presisi tinggi.'
        }
      ],
      downstream: [
        '<strong>File Ekspor Batch Bank:</strong> Mencegah error validasi transfer antar bank akibat format nominal yang mengandung desimal/sen.',
        '<strong>Slip Gaji Fisik:</strong> Memberikan tampilan nominal bersih yang rapi dan mudah dipahami oleh personil.'
      ]
    },

    absence_method: {
      title: 'Perlakuan Absen (Absence Penalty Method)',
      subtitle: 'Metode dan formula pemotongan gaji akibat ketidakhadiran tanpa izin sah (alpa/mangkir).',
      overview: 'Perlakuan Absen menentukan dasar pengali pemotongan upah ketika karyawan tercatat alpa (mangkir tanpa keterangan) pada skema gaji bulanan penuh (FULL_MONTHLY_DEDUCTION).',
      optionsTitle: 'Perbandingan Opsi & Perhitungan Output',
      options: [
        {
          name: 'Hari Absen × Corp Rate (BASE_FIX_OT_DIVISOR)',
          formula: 'Total Potongan Absen = Jumlah Hari Mangkir × Nilai Corp Rate\ndi mana: Corp Rate = (Gaji Pokok + Fix OT) ÷ Hari Terjadwal',
          output: 'Jika opsi ini dipilih, maka outputnya setiap 1 hari alpa akan langsung mengurangi penghasilan karyawan sebesar 1 hari nilai Corp Rate resmi. Potongan ini dicatat secara transparan pada slip gaji di kolom "Potongan Absen".',
          example: 'Karyawan mangkir 2 hari kerja. Corp Rate penempatan adalah Rp 200.000/hari. Maka output pada slip gaji: muncul komponen Potongan Absen sebesar Rp 400.000 (2 × Rp 200.000).',
          recommendation: 'Standar resmi dan proporsional untuk penempatan outsourcing maupun staf kantor guna menegakkan disiplin kerja.'
        },
        {
          name: 'Belum ditetapkan (UNRESOLVED)',
          formula: 'Status Open / Pending Review',
          output: 'Jika opsi ini dipilih, maka outputnya nilai denda potongan absen belum ditentukan. Apabila ada data alpa pada presensi, sistem akan meminta penyesuaian manual oleh operator sebelum slip disahkan.',
          example: 'Draf slip gaji akan memunculkan tanda review pada komponen potongan absensi.',
          recommendation: 'Pilih Hari Absen × Corp Rate agar potongan presensi otomatis terhitung akurat dan konsisten.'
        }
      ],
      downstream: [
        '<strong>Rekonsiliasi Absensi Terkunci:</strong> Terhubung langsung dengan jumlah hari alpa/mangkir dari modul Timesheet Kehadiran yang telah disahkan.',
        '<strong>Kompensasi Bersih:</strong> Potongan absen langsung mengurangi penghasilan kotor sebelum perhitungan pemotongan pajak dan iuran jaminan sosial.'
      ]
    },

    scope_config: {
      title: 'Scope Konfigurasi Payroll (Hierarki & Fallback Policy)',
      subtitle: 'Tingkatan cakupan penetapan kebijakan upah, prioritas kalkulasi, dan urutan resolusi fallback.',
      overview: 'Scope Konfigurasi menentukan jangkauan penetapan kebijakan (policy) penggajian. Sistem HRIS menerapkan prinsip <strong>hierarki resolusi bertingkat (Cascading Fallback)</strong>: aturan individual yang paling spesifik (Personal) selalu memenangkan prioritas atas aturan kelompok (Bulk Employee) dan aturan dasar penempatan (Project).',
      optionsTitle: 'Urutan Hierarki & Resolusi Fallback Scope',
      options: [
        {
          name: '1. Personal (Prioritas Tertinggi · Override)',
          formula: 'Resolusi: Override Individual Karyawan Terpilih\nJika belum ada override → Otomatis Fallback ke Bulk / Project',
          output: 'Konfigurasi yang diset pada scope Personal disimpan khusus untuk 1 orang karyawan (misal: status PTKP awal tahun perorangan, upah BPJS individual, atau status pajak khusus). Engine payroll selalu memprioritaskan nilai Personal ini terlebih dahulu saat menghitung slip gaji.',
          example: 'Karyawan A memiliki PTKP K/2 dan upah BPJS perorangan Rp 6.000.000. Meskipun default project adalah TK/0 dan Rp 5.000.000, kalkulasi slip gaji Karyawan A tetap menggunakan nilai Personal.',
          recommendation: 'Gunakan hanya untuk personil dengan kesepakatan kontrak khusus, penugasan tertentu, atau penyesuaian porsi BPJS perorangan.'
        },
        {
          name: '2. Bulk Employee (Penetapan Kelompok)',
          formula: 'Resolusi: Penyesuaian Massal Multi-Employee\nMenimpa baseline Project untuk karyawan yang dipilih',
          output: 'Memungkinkan Anda memilih sejumlah karyawan dalam satu penempatan project untuk menerapkan kebijakan, program BPJS, atau pengaturan pajak yang seragam secara serentak tanpa perlu mengedit profil satu per satu.',
          example: 'Memilih 20 personil security di Project Bitung untuk mengaktifkan kepesertaan 4 Program BPJS secara serentak.',
          recommendation: 'Sangat efisien untuk onboarding batch karyawan baru atau pembaruan paket kepesertaan per divisi kerja.'
        },
        {
          name: '3. Project (Baseline Default Fallback)',
          formula: 'Resolusi: Fondasi Dasar Seluruh Personil di Project\nSemua karyawan otomatis mewarisi jika tidak ada override',
          output: 'Menjadi patokan kebijakan baku (skema perhitungan, hari terjadwal, formula Corp Rate, lembur eksternal, dan UMP/UMK) untuk seluruh personil penempatan. Karyawan yang tidak memiliki override personal otomatis menggunakan (fallback) ke konfigurasi Project ini.',
          example: 'Skema perhitungan diset PRORATED_ATTENDANCE dengan 21 Hari Terjadwal. Seluruh karyawan di Project Bitung otomatis dihitung dengan skema ini tanpa perlu setting perorangan.',
          recommendation: 'Selalu lengkapi dan sahkan konfigurasi Scope Project terlebih dahulu sebagai acuan baku operasional.'
        }
      ],
      downstream: [
        '<strong>Urutan Resolusi Kalkulasi:</strong> Saat Generate Slip dijalankan, engine mencari: <em>Personal Override &rarr; Bulk Update &rarr; Project Default Baseline</em>.',
        '<strong>Integritas Database (ADR-004 &amp; ADR-005):</strong> Setup tersimpan canonical pada tabel <code>sites</code> (Project) dan <code>payroll_employee_policy</code> (Personal/Bulk).',
        '<strong>Readiness Validation:</strong> Kesiapan generate memeriksa apakah seluruh personil telah ter-cover oleh setidaknya konfigurasi Scope Project yang sah.'
      ]
    },

    scope_employee: {
      title: 'Scope Pemilihan Employee (Personal Policy Override)',
      subtitle: 'Penetapan kebijakan individual karyawan di luar default policy project.',
      overview: 'Fitur Scope Employee memungkinkan Anda memilih karyawan tertentu pada project terpilih untuk mengonfigurasi pengaturan personal khusus seperti status PTKP awal tahun, kepesertaan/upah BPJS individual, atau memeriksa rekapitulasi audit kehadiran.',
      optionsTitle: 'Mode Konfigurasi Payroll',
      options: [
        {
          name: 'Project Default Scope',
          formula: 'Berlaku otomatis untuk seluruh karyawan dalam project/site yang tidak memiliki override khusus',
          output: 'Semua personil yang ditempatkan pada project menggunakan skema perhitungan, hari kerja terjadwal, formula upah harian, serta pengaturan BPJS/PPh21 standar yang telah ditetapkan.',
          recommendation: 'Gunakan mode Project Default untuk efisiensi dan keseragaman kebijakan penempatan.'
        },
        {
          name: 'Employee Personal Scope',
          formula: 'Kebijakan spesifik per individu karyawan',
          output: 'Menimpa (override) default policy project khusus untuk karyawan yang dipilih. Berguna untuk karyawan dengan perlakuan tunjangan khusus atau status pajak tersendiri.',
          recommendation: 'Gunakan bila ada kesepakatan kontrak kerja khusus atau penyesuaian porsi BPJS perorangan.'
        }
      ],
      downstream: [
        '<strong>Integritas Roster & Presensi:</strong> Terhubung langsung dengan modul Assignment dan Attendance (ADR-004 & ADR-005).',
        '<strong>Prioritas Kalkulasi:</strong> Nilai personal diprioritaskan saat kalkulasi Generate Payroll dijalankan.'
      ]
    },

    tax_employer_source: {
      title: 'Pemberi Kerja / Pemotong Pajak (Tax Withholder)',
      subtitle: 'Entitas hukum resmi yang berwenang memotong PPh 21 dan menerbitkan Bukti Potong (Bupot).',
      overview: 'Menentukan entitas hukum yang terdaftar secara resmi di DJP sebagai pemotong pajak penghasilan Pasal 21 atas upah yang dibayarkan kepada tenaga kerja pada project penempatan ini.',
      optionsTitle: 'Pilihan Pemotong Pajak',
      options: [
        {
          name: 'Perusahaan Pusat (COMPANY)',
          formula: 'Pemotongan & Pelaporan terpusat pada NPWP Kantor Pusat',
          output: 'Jika opsi ini dipilih, maka output pemotongan PPh 21 dan Bukti Potong 1721-A1 diterbitkan terpusat menggunakan identitas NPWP Badan Usaha Utama.',
          recommendation: 'Pilihan standar untuk mayoritas operasional outsourcing dan manajemen tenaga kerja.'
        },
        {
          name: 'Project / Site Cabang (MANUAL)',
          formula: 'Pemotongan didesentralisasi ke NPWP Cabang / Project Klien',
          output: 'Jika opsi ini dipilih, maka pemotongan PPh 21 dicatat terpisah per site/cabang sesuai nomor pendaftaran pajak unit lokal.',
          recommendation: 'Gunakan jika kontrak kerja atau perjanjian kerja sama mewajibkan pelaporan pajak di KPP Pratama wilayah penempatan.'
        }
      ],
      downstream: [
        '<strong>Kepatuhan Bupot:</strong> Menjadi rujukan otomatis pada header formulir Bukti Pemotongan 1721-A1 tahunan.',
        '<strong>Rekonsiliasi SPT Masa:</strong> Mempermudah pengelompokan laporan SPT Masa PPh 21 Unifikasi.'
      ]
    },

    tax_method: {
      title: 'Metode PPh21 (Tax Calculation Method)',
      subtitle: 'Kebijakan penanggung beban pajak PPh 21 antara karyawan dan perusahaan.',
      overview: 'Menentukan metode pemotongan pajak penghasilan Pasal 21: apakah pajak dipotong langsung dari upah bruto karyawan (Gross), atau ditanggung/diberikan tunjangan pajak oleh perusahaan (Gross-Up).',
      optionsTitle: 'Perbandingan Opsi & Perhitungan Output',
      options: [
        {
          name: 'Gross · Dipotong dari Karyawan (GROSS)',
          formula: 'Take Home Pay = Penghasilan Bruto - Potongan PPh 21 - Potongan BPJS',
          output: 'Jika metode Gross dipilih, maka outputnya pajak PPh 21 dihitung atas bruto karyawan dan langsung dipotong dari penghasilan kotor, sehingga mengurangi nilai take home pay yang ditransfer ke rekening karyawan.',
          example: 'Gaji kotor Rp 6.000.000. PPh 21 terutang Rp 75.000. Karyawan menerima Rp 5.925.000 (sebelum potongan BPJS).',
          recommendation: 'Standar umum untuk sebagian besar penempatan pekerja alih daya dan staf back-office.'
        },
        {
          name: 'Gross-up · Tunjangan Pajak Otomatis (GROSS_UP)',
          formula: 'Tunjangan Pajak = Nilai PPh 21 yang Dihitung Secara Iteratif\nPenghasilan Bruto Baru = Gaji Pokok + Tunjangan Pajak\nTake Home Pay Karyawan Tetap Utuh',
          output: 'Jika metode Gross-up dipilih, maka sistem menghitung tunjangan pajak secara otomatis sehingga take home pay karyawan tidak berkurang oleh potongan PPh 21.',
          example: 'Gaji yang disepakati Rp 6.000.000. Sistem memberikan tunjangan pajak sebesar nilai pajak terutang, sehingga take home pay tetap Rp 6.000.000 bulat.',
          recommendation: 'Cocok untuk level manajerial, tenaga ahli, atau penempatan dengan klausul gaji bersih.'
        }
      ],
      downstream: [
        '<strong>Slip Gaji:</strong> Komponen tunjangan pajak atau potongan pajak muncul secara transparan.',
        '<strong>Biaya Project (Costing):</strong> Metode Gross-Up menambah total biaya upah yang ditagihkan/ditanggung.'
      ]
    },

    tax_period: {
      title: 'Masa Pajak PPh21 (Tax Filing Period)',
      subtitle: 'Bulan kalender pelaporan dan pemotongan pajak terutang.',
      overview: 'Menentukan masa pajak kalender (bulan dan tahun) di mana penghasilan dianggap terutang dan dilaporkan ke Direktorat Jenderal Pajak (DJP). <strong>Bulan pembayaran/terutang: periode kerja cut-off 16–15 tidak membagi Tarif Efektif Rata-rata (TER)</strong>, melainkan diakumulasikan ke masa pajak saat pembayaran direalisasikan.',
      optionsTitle: 'Ketentuan Siklus & Perhitungan Output',
      options: [
        {
          name: 'Siklus Masa Pajak Bulanan (PP 58/2023)',
          formula: 'PPh 21 Masa = Bruto Kumulatif Masa Berjalan × Tarif Efektif (TER)',
          output: 'Seluruh penghasilan bruto (gaji pokok, tunjangan, uang lembur, insentif) yang dicairkan pada bulan masa pajak ini digabungkan sebagai dasar pengenaan TER sesuai kategori PTKP.',
          example: 'Jika gaji periode kerja 16 Januari–15 Februari dibayarkan pada 25 Februari, maka masa pajaknya adalah Februari 2026. TER dihitung penuh atas bruto pembayaran Februari.',
          recommendation: 'Pastikan masa pajak sesuai dengan bulan kalender pencairan kas upah.'
        }
      ],
      downstream: [
        '<strong>Integrasi TER:</strong> Menentukan tabel TER resmi (TER A, B, atau C) yang diterapkan.',
        '<strong>SPT Masa 1721:</strong> Menjamin tanggal masa pajak sinkron dengan bukti setor dan e-Bupot 21.'
      ]
    },

    tax_facility: {
      title: 'Perlakuan Fasilitas Perpajakan (Tax Facilities & DTP)',
      subtitle: 'Pengaturan fasilitas pajak seperti PPh 21 Ditanggung Pemerintah (DTP).',
      overview: 'Mengatur ada/tidaknya fasilitas insentif perpajakan yang diberikan oleh pemerintah bagi sektor atau penempatan tertentu (seperti IKN atau industri tertentu). <em>Catatan Kepatuhan: Penempatan di lokasi client yang menerima fasilitas tidak otomatis memberikan fasilitas pembebasan pajak kepada vendor alih daya.</em>',
      optionsTitle: 'Perbandingan Opsi & Dampak Operasional',
      options: [
        {
          name: 'Reguler · Tanpa Fasilitas DTP (REGULAR)',
          formula: 'Kalkulasi PPh 21 berjalan normal tanpa subsidi pemerintah',
          output: 'Jika opsi ini dipilih, maka output pemotongan PPh 21 dihitung penuh secara legal sesuai PP 58/2023 dan PMK 168/2023.',
          recommendation: 'Pilihan standar wajib untuk seluruh operasional reguler yang tidak memiliki SK insentif khusus.'
        },
        {
          name: 'DTP Belum Tersedia / Blokir (DTP_REVIEW)',
          formula: 'Engine memblokir proses Generate draf payroll',
          output: 'Jika opsi ini dipilih, maka sistem akan menghentikan (block) tombol Generate Payroll demi keamanan audit dan kepatuhan hukum perpajakan.',
          recommendation: 'Hanya digunakan jika sedang ada penelaahan legal khusus antara konsultan pajak dan client.'
        }
      ],
      downstream: [
        '<strong>Gate Kesiapan Generate:</strong> Opsi DTP_REVIEW akan memicu status BLOCKED pada readiness check.',
        '<strong>Audit Kepatuhan:</strong> Mencegah penerbitan slip dengan status pajak ambigu.'
      ]
    },

    tax_class: {
      title: 'Klasifikasi Penerima Penghasilan (Income Class)',
      subtitle: 'Kategori subjek pajak penghasilan karyawan menurut PMK 168/2023.',
      overview: 'Mengklasifikasikan status ketenagakerjaan karyawan untuk penentuan skema tarif pajak yang sah, apakah menggunakan metode Pegawai Tetap (TER bulanan masa 1–11 dan Pasal 17 masa terakhir) atau Pegawai Tidak Tetap.',
      optionsTitle: 'Klasifikasi Subjek Pajak',
      options: [
        {
          name: 'Pegawai Tetap Pajak (REGULAR_EMPLOYEE)',
          formula: 'Masa Jan-Nov: TER × Bruto\nMasa Des: Tarif Pasal 17 ayat (1) huruf a UU HPP atas Penghasilan Kena Pajak (PKP)',
          output: 'Mendapatkan pengurang Biaya Jabatan (5%, maks Rp 500rb/bulan) dan PTKP tahunan pada rekonsiliasi masa pajak terakhir (Desember/Resign). Termasuk PKWT dengan masa kerja teratur.',
          recommendation: 'Gunakan untuk seluruh karyawan PKWT dan PKWTT yang menerima upah bulanan teratur.'
        },
        {
          name: 'Pegawai Tidak Tetap Bulanan (NONPERMANENT_MONTHLY)',
          formula: 'PPh 21 = TER Bulanan × Bruto (tanpa biaya jabatan di akhir tahun)',
          output: 'Dikenakan TER bulanan tanpa rekonsiliasi biaya jabatan pada akhir tahun kalender.',
          recommendation: 'Untuk tenaga kerja kontrak temporer/musiman yang dibayar bulanan.'
        },
        {
          name: 'Pegawai Tidak Tetap Harian (NONPERMANENT_DAILY)',
          formula: 'Upah ≤ Rp 450.000/hari: 0%\nRp 450.001 - Rp 2.500.000/hari: 0,5%\n> Rp 2.500.000/hari: Pasal 17 atas 50% upah harian',
          output: 'Menerapkan tarif pemotongan harian berjenjang.',
          recommendation: 'Khusus pekerja harian lepas, borongan, atau casual worker.'
        }
      ],
      downstream: [
        '<strong>Formulir 1721-A1:</strong> Menentukan jenis formulir bukti potong yang diterbitkan pada akhir tahun.',
        '<strong>Plafon Pengurang:</strong> Menentukan hak potongan biaya jabatan.'
      ]
    },

    tax_ptkp: {
      title: 'PTKP Awal Tahun / Bagian Tahun (Tax Relief Base)',
      subtitle: 'Penghasilan Tidak Kena Pajak per 1 Januari tahun pajak berjalan.',
      overview: 'Status PTKP adalah nilai batas upah yang bebas dari pajak penghasilan. Nilai ini ditentukan berdasarkan status pernikahan dan jumlah tanggungan sah (maksimal 3 orang) per tanggal 1 Januari tahun kalender berjalan.',
      optionsTitle: 'Kategori PTKP & Kategori TER DJP',
      options: [
        {
          name: 'Kategori TER A',
          formula: 'TK/0 (Rp 54 jt), TK/1 (Rp 58,5 jt), K/0 (Rp 58,5 jt)',
          output: 'Menghubungkan karyawan dengan tabel Tarif Efektif Bulanan Kategori A (0% s.d. 34%).',
          recommendation: 'Sesuai untuk karyawan lajang tanpa tanggungan atau menikah tanpa tanggungan.'
        },
        {
          name: 'Kategori TER B',
          formula: 'TK/2 (Rp 63 jt), TK/3 (Rp 67,5 jt), K/1 (Rp 63 jt), K/2 (Rp 67,5 jt)',
          output: 'Menghubungkan karyawan dengan tabel Tarif Efektif Bulanan Kategori B (0% s.d. 34%).',
          recommendation: 'Sesuai untuk karyawan dengan 1 s.d. 2 tanggungan.'
        },
        {
          name: 'Kategori TER C',
          formula: 'K/3 (Rp 72 jt)',
          output: 'Menghubungkan karyawan dengan tabel Tarif Efektif Bulanan Kategori C (0% s.d. 34%).',
          recommendation: 'Untuk karyawan menikah dengan 3 orang tanggungan penuh.'
        }
      ],
      downstream: [
        '<strong>Employee Finance Sync:</strong> Dapat disinkronkan secara instan dari profil Employee Finance.',
        '<strong>Kalkulasi Bulanan:</strong> Menjadi indeks penentu persentase TER pada slip gaji.'
      ]
    },

    tax_identity: {
      title: 'Identitas Pajak (Taxpayer Identification Status)',
      subtitle: 'Status keabsahan nomor NIK/NPWP 16 digit pada basis data DJP.',
      overview: 'Menentukan apakah identitas perpajakan karyawan telah valid. Sesuai regulasi terbaru, NIK 16 digit berlaku sebagai NPWP Wajib Pajak Orang Pribadi Dalam Negeri.',
      optionsTitle: 'Status Validasi Identitas',
      options: [
        {
          name: 'NIK / NPWP Valid (VALIDATED)',
          formula: 'Identitas terdaftar resmi di sistem master data',
          output: 'Proses generate payroll dan pelaporan e-Bupot 21 berjalan lancar tanpa kendala identitas.',
          recommendation: 'Pastikan NIK/NPWP karyawan telah divalidasi dengan KTP/Kartu NPWP.'
        },
        {
          name: 'Identitas Belum Valid (NO_VALID_ID)',
          formula: 'Status peringatan / perlu pembaruan data',
          output: 'Sistem menandai profil karyawan dengan peringatan agar segera dilengkapi sebelum proses ekspor e-Bupot.',
          recommendation: 'Lengkapi nomor identitas pada menu Master Karyawan / Employee Finance.'
        }
      ],
      downstream: [
        '<strong>e-Bupot 21 Export:</strong> Memastikan file CSV atau API ekspor e-Bupot tidak ditolak sistem DJP.',
        '<strong>Audit Ketenagakerjaan:</strong> Memenuhi standar transparansi identitas pekerja.'
      ]
    },

    tax_subject: {
      title: 'Kewajiban Pajak Subjektif (Tax Residence Status)',
      subtitle: 'Status domisili perpajakan subjek pajak dalam negeri vs luar negeri.',
      overview: 'Menentukan apakah karyawan merupakan Wajib Pajak Dalam Negeri (WPDN) sepanjang tahun, WPDN bagian tahun, atau Wajib Pajak Luar Negeri (WPLN/PPh 26). <em>Catatan: Pemotongan luar negeri (PPh 26) saat ini belum didukung dan memblokir generate.</em>',
      optionsTitle: 'Status Subjek Pajak',
      options: [
        {
          name: 'Dalam Negeri Sepanjang Tahun (RESIDENT_FULL_YEAR)',
          formula: 'Kewajiban pajak berlaku 12 bulan penuh',
          output: 'Kalkulasi menggunakan skema standar TER bulanan dan batas biaya jabatan tahunan penuh (maks Rp 6.000.000/tahun).',
          recommendation: 'Pilihan standar untuk seluruh Warga Negara Indonesia dan ekspatriat residen > 183 hari.'
        },
        {
          name: 'Dalam Negeri Sebagian Tahun (RESIDENT_PART_YEAR)',
          formula: 'Kalkulasi Masa Terakhir Disetahunkan: Penghasilan Neto × 12/Bulan Kerja, Pajak × Bulan Kerja/12',
          output: 'Digunakan jika karyawan baru datang atau meninggalkan Indonesia secara permanen di tengah tahun kalender.',
          recommendation: 'Wajib menginput jumlah bulan kewajiban subjektif pada panel Tahunan.'
        },
        {
          name: 'Luar Negeri / PPh 26 (NON_RESIDENT)',
          formula: 'Memblokir proses Generate',
          output: 'Sistem menghentikan generate otomatis untuk mencegah kesalahan pemotongan PPh 26 tax treaty.',
          recommendation: 'Gunakan jalur administrasi perpajakan internasional terpisah.'
        }
      ],
      downstream: [
        '<strong>Formula Tahunan:</strong> Mengatur pengali disetahunkan pada rekonsiliasi masa pajak terakhir.',
        '<strong>Readiness Gate:</strong> Status Luar Negeri memicu penolakan validasi kesiapan draf.'
      ]
    },

    tax_reviewed: {
      title: 'Verifikasi Komponen Pajak (Tax Review Audit Gate)',
      subtitle: 'Pernyataan telaah atas komponen bruto, natura, dan pengurang PPh 21.',
      overview: 'Berfungsi sebagai checkpoint audit kepatuhan. Memastikan bahwa seluruh komponen penghasilan (gaji, lembur, insentif, fasilitas natura) telah ditelaah sesuai PMK 168/2023 sebelum payroll disahkan.',
      optionsTitle: 'Status Verifikasi',
      options: [
        {
          name: 'Sudah Ditelaah & Diverifikasi (YES)',
          formula: 'Komponen bruto dan pengurang terkonfirmasi',
          output: 'Memberikan tanda verifikasi hijau pada audit trail draf payroll.',
          recommendation: 'Pilih opsi ini setelah melakukan rekonsiliasi komponen upah.'
        },
        {
          name: 'Belum Diverifikasi (NO)',
          formula: 'Status audit pending',
          output: 'Draf slip gaji tetap dapat dihitung namun memunculkan tanda review pada ringkasan kesiapan.',
          recommendation: 'Segera lakukan telaah sebelum finalisasi penggajian periode berjalan.'
        }
      ],
      downstream: [
        '<strong>Audit Trail:</strong> Mencatat nama operator dan timestamp verifikasi pada riwayat setup.',
        '<strong>Kepatuhan Eksekutif:</strong> Memberikan kepastian legalitas bagi pimpinan perusahaan.'
      ]
    },

    tax_supporting: {
      title: 'Rujukan Verifikasi (Tax Supporting Reference)',
      subtitle: 'Nomor dokumen, berita acara, atau memo dasar penelaahan perpajakan.',
      overview: 'Kolom catatan dokumentasi resmi yang menjadi rujukan penelaahan pajak karyawan (misalnya: No. Formulir PTKP, Surat Tugas Luar Negeri, atau Memo HRD Penyesuaian Upah).',
      optionsTitle: 'Panduan Pengisian',
      options: [
        {
          name: 'Rujukan Bebas (Text/Memo)',
          formula: 'Maksimal 500 karakter teks alfanumerik',
          output: 'Tersimpan di database sebagai jejak audit (audit trail) permanen.',
          example: 'Contoh: "MEMO-TAX-2026/08/SITE-JKT - Koreksi PTKP K/2 berdasarkan Kartu Keluarga terbaru".',
          recommendation: 'Isi nomor dokumen resmi yang dapat ditelusuri di arsip perusahaan.'
        }
      ],
      downstream: [
        '<strong>Laporan Audit Internal:</strong> Mempermudah verifikasi saat audit eksternal atau pemeriksaan pajak DJP.'
      ]
    },

    tax_start: {
      title: 'Bulan Mulai Bekerja Tahun Ini (Start Month)',
      subtitle: 'Bulan awal karyawan aktif bekerja pada pemberi kerja di tahun kalender ini (1-12).',
      overview: 'Menentukan bulan kalender karyawan mulai memiliki hubungan kerja pada perusahaan di tahun pajak berjalan. Wajib diisi pada masa pajak terakhir (Desember atau saat berhenti bekerja).',
      optionsTitle: 'Fungsi Perhitungan',
      options: [
        {
          name: 'Bulan Mulai (Nilai 1 s.d. 12)',
          formula: 'Menentukan rentang masa kerja aktif tahun berjalan',
          output: 'Digunakan oleh engine PPh 21 tahunan untuk memastikan batas maksimal biaya jabatan dan rekonsiliasi masa kerja aktual.',
          example: 'Jika karyawan mulai bekerja pada bulan Maret, isi angka 3.',
          recommendation: 'Pastikan angka sesuai tanggal mulai berlaku pada kontrak kerja (PKWT/PKWTT).'
        }
      ],
      downstream: [
        '<strong>Perhitungan Biaya Jabatan:</strong> Membatasi batas biaya jabatan sesuai jumlah bulan bekerja aktual.'
      ]
    },

    tax_employment_months: {
      title: 'Jumlah Bulan Bekerja Aktual (Active Months)',
      subtitle: 'Total bulan aktif bekerja di tahun berjalan untuk batas biaya jabatan.',
      overview: 'Jumlah bulan bekerja aktual karyawan pada pemberi kerja dalam satu tahun kalender. <strong>Wajib diisi pada masa pajak terakhir. Gabungkan seluruh project jika terjadi mutasi/rehire internal. Bulan tanpa hubungan kerja tidak menambah batas biaya jabatan.</strong>',
      optionsTitle: 'Formula Pengurang Biaya Jabatan',
      options: [
        {
          name: 'Bulan Kerja Sah (1 s.d. 12 Bulan)',
          formula: 'Maksimal Biaya Jabatan Setahun = Jumlah Bulan Kerja × Rp 500.000 (Maksimal Rp 6.000.000)',
          output: 'Menghitung batas plafon pengurang penghasilan bruto sebelum dikenakan tarif Pasal 17 pada bukti potong 1721-A1.',
          example: 'Bekerja 8 bulan: batas maksimal biaya jabatan adalah 8 × Rp 500.000 = Rp 4.000.000 (bukan Rp 6.000.000).',
          recommendation: 'Gunakan angka riil bulan hubungan kerja aktif dalam tahun kalender berjalan.'
        }
      ],
      downstream: [
        '<strong>Bukti Potong 1721-A1:</strong> Tercantum pada baris pengurang biaya jabatan formulir 1721-A1.'
      ]
    },

    tax_final: {
      title: 'Alasan Masa Terakhir (Annual Tax Final Reason)',
      subtitle: 'Kondisi pemicu rekonsiliasi perhitungan PPh 21 tahunan Pasal 17.',
      overview: 'Menentukan peristiwa yang menyebabkan draf payroll ini dihitung sebagai masa pajak terakhir karyawan. <strong>Penting: Perpindahan client atau mutasi project dalam entitas pemberi kerja yang sama bukan berhenti bekerja.</strong>',
      optionsTitle: 'Perbandingan Opsi & Perhitungan Output',
      options: [
        {
          name: 'Belum Masa Terakhir (NONE)',
          formula: 'Kalkulasi menggunakan skema TER bulanan normal',
          output: 'Penghitungan pajak diproses dengan metode bulanan standar tanpa rekonsiliasi Pasal 17.',
          recommendation: 'Pilihan standar untuk bulan Januari sampai dengan November bagi karyawan aktif.'
        },
        {
          name: 'Masa Desember (DECEMBER)',
          formula: 'Rekonsiliasi Pajak Pasal 17 ayat (1) huruf a UU HPP atas PKP Setahun',
          output: 'Sistem menghitung total pajak terutang setahun penuh, dikurangi seluruh kredit pajak masa Jan–Nov. Selisihnya menjadi potongan PPh 21 masa Desember (atau pengembalian jika negatif).',
          recommendation: 'Dipilih otomatis atau manual saat memproses payroll masa Desember.'
        },
        {
          name: 'Berhenti Bekerja / Resign / Terminasi (TERMINATION)',
          formula: 'Pajak Tahunan dihitung atas total penghasilan sampai bulan pengunduran diri',
          output: 'Menerbitkan bukti potong final masa pengunduran diri. Bila kredit pajak bulanan lebih besar dari pajak terutang, selisih negatif dikembalikan ke karyawan (Tax Refund) pada slip gaji terakhir.',
          recommendation: 'Pilih saat memproses slip gaji terakhir karyawan yang putus kontrak atau resign.'
        },
        {
          name: 'Kewajiban Pajak Subjektif Berakhir (SUBJECT_END)',
          formula: 'Penghitungan disetahunkan khusus WNA/residen yang meninggalkan Indonesia permanen',
          output: 'Kalkulasi rekonsiliasi disetahunkan sesuai PMK 168/2023.',
          recommendation: 'Khusus ekspatriat yang masa tugasnya selesai di tengah tahun.'
        }
      ],
      downstream: [
        '<strong>Rekonsiliasi Slip:</strong> Mengaktifkan kolom pengembalian pajak (tax refund) atau penyesuaian pasal 17.',
        '<strong>Penerbitan 1721-A1:</strong> Memicu pembuatan draf Bupot 1721-A1 final.'
      ]
    },

    tax_subject_months: {
      title: 'Bulan Kewajiban Subjektif (Subject Tax Months)',
      subtitle: 'Jumlah bulan kewajiban subjektif bagi subjek pajak sebagian tahun.',
      overview: 'Digunakan secara khusus pada masa pajak terakhir bagi karyawan yang kewajiban pajak subjektifnya hanya berlangsung sebagian tahun (misal ekspatriat baru tiba atau pindah permanen).',
      optionsTitle: 'Formula Khusus',
      options: [
        {
          name: 'Formula Disetahunkan',
          formula: 'Penghasilan Neto Disetahunkan = Neto Bagian Tahun × (12 ÷ Bulan Subjektif)\nPajak Terutang Bagian Tahun = Pajak Disetahunkan × (Bulan Subjektif ÷ 12)',
          output: 'Menghasilkan nilai pajak proporsional yang adil tanpa merugikan Wajib Pajak.',
          recommendation: 'Wajib diisi bila Kewajiban Pajak Subjektif diset ke RESIDENT_PART_YEAR.'
        }
      ],
      downstream: [
        '<strong>Kepatuhan Formulir 1721-A1:</strong> Mengisi kolom khusus masa kewajiban subjektif bagian tahun.'
      ]
    },

    tax_ytd_ref: {
      title: 'Rujukan Rekonsiliasi Saldo Kumulatif (YTD Reference)',
      subtitle: 'Bukti audit saldo penghasilan bruto dan kredit pajak masa sebelumnya.',
      overview: 'Nomor dokumen atau file rekapitulasi data saldo penghasilan dan pajak yang telah dipotong dari bulan Januari sampai bulan sebelum masa pajak terakhir ini.',
      optionsTitle: 'Panduan Pengisian',
      options: [
        {
          name: 'Nomor Rekonsiliasi Audit YTD',
          formula: 'Maksimal 500 karakter teks alfanumerik',
          output: 'Tercatat dalam log audit legalitas perhitungan tahunan Pasal 17.',
          recommendation: 'Wajib diisi pada masa terakhir untuk memastikan seluruh saldo telah direkonsiliasi.'
        }
      ],
      downstream: [
        '<strong>Integritas Bupot:</strong> Memastikan angka kumulatif pada bukti potong dapat dipertanggungjawabkan.'
      ]
    },

    bpjs_period: {
      title: 'Bulan Iuran BPJS (BPJS Contribution Period)',
      subtitle: 'Periode bulan kalender berlakunya iuran BPJS Kesehatan dan Ketenagakerjaan.',
      overview: 'Menentukan bulan iuran resmi. Payroll engine menggunakan parameter bulan ini untuk secara otomatis memilih tabel batas upah maksimum (plafon) dan regulasi tarif resmi pemerintah tahun 2026.',
      optionsTitle: 'Fungsi Otomasi Sistem',
      options: [
        {
          name: 'Sinkronisasi Regulasi Otomatis',
          formula: 'Plafon BPJS Kesehatan 2026: Rp 12.000.000/bulan\nPlafon Jaminan Pensiun (JP) 2026: Mengikuti Kepmenaker RI terbaru',
          output: 'Sistem secara otomatis mengunci batas maksimal upah dan persentase iuran resmi tanpa perlu konfigurasi manual.',
          recommendation: 'Pastikan bulan iuran sama dengan periode pelaksanaan penggajian.'
        }
      ],
      downstream: [
        '<strong>Tabel Referensi BPJS:</strong> Mengupdate tampilan tabel tarif resmi pemerintah di bagian bawah panel.',
        '<strong>Komponen Gaji:</strong> Menjadi dasar potongan BPJS Employee dan iuran beban Perusahaan.'
      ]
    },

    bpjs_region: {
      title: 'Wilayah Upah Minimum (Minimum Wage Region)',
      subtitle: 'Provinsi/Kota penempatan untuk penentuan acuan batas bawah iuran BPJS.',
      overview: 'Menentukan wilayah hukum penempatan project untuk menetapkan nilai Upah Minimum Provinsi (UMP) atau Upah Minimum Kabupaten/Kota (UMK) yang sah. Wilayah ini dapat dipilih dari preset daftar provinsi 2026 atau diisi manual.',
      optionsTitle: 'Pilihan Pengisian',
      options: [
        {
          name: 'Pilih dari Preset Provinsi UMP 2026',
          formula: 'Mengambil data standar UMP resmi yang tersimpan di sistem',
          output: 'Secara instan mengisi nilai nominal upah minimum standar wilayah yang bersangkutan.',
          recommendation: 'Pilihan tercepat untuk penempatan di kota-kota acuan standar.'
        },
        {
          name: 'Input Manual / UMK Khusus',
          formula: 'Ketik bebas nama wilayah spesifik (misal: "Kabupaten Karawang")',
          output: 'Memungkinkan penerapan UMK sektoral atau kabupaten khusus yang lebih tinggi dari UMP provinsi.',
          recommendation: 'Gunakan jika project berada di wilayah dengan peraturan UMK bupati/walikota tersendiri.'
        }
      ],
      downstream: [
        '<strong>Batas Bawah Upah:</strong> Mengunci lantai minimal pelaporan upah BPJS Kesehatan.',
        '<strong>Kepatuhan Regulasi Ketenagakerjaan:</strong> Memastikan tidak ada upah yang berada di bawah standar hukum.'
      ]
    },

    bpjs_minimum: {
      title: 'UMP / UMK 2026 (Minimum Wage Amount)',
      subtitle: 'Nominal upah minimum regional yang berlaku sah di wilayah penempatan (Rp/bulan).',
      overview: 'Nilai nominal upah minimum per bulan yang menjadi batas bawah (floor limit) perhitungan iuran BPJS Kesehatan dan Jaminan Kecelakaan Kerja/Kematian bagi pekerja penerima upah.',
      optionsTitle: 'Perhitungan Dasar Iuran',
      options: [
        {
          name: 'Dasar Upah Minimal',
          formula: 'Jika Upah Pokok < UMP, maka Dasar Iuran BPJS = Nilai UMP Resmi',
          output: 'Menghindarkan perusahaan dari sanksi administrasi BPJS akibat melaporkan upah di bawah ketentuan minimum ketenagakerjaan.',
          example: 'Jika UMP ditetapkan Rp 5.067.381, maka dasar perhitungan iuran BPJS tidak boleh lebih rendah dari angka tersebut.',
          recommendation: 'Wajib diisi angka resmi sesuai SK Gubernur yang berlaku.'
        }
      ],
      downstream: [
        '<strong>Validasi Kesiapan Generate:</strong> Wajib diisi jika program BPJS Kesehatan aktif.',
        '<strong>Laporan SIPP Online:</strong> Memastikan data iuran selaras dengan validasi sistem BPJS.'
      ]
    },

    bpjs_minimum_ref: {
      title: 'Rujukan Keputusan Upah Minimum (Wage Decree Reference)',
      subtitle: 'Nomor Surat Keputusan (SK) Gubernur atau Bupati/Walikota tentang UMP/UMK.',
      overview: 'Dasar hukum tertulis yang menjadi acuan penetapan angka upah minimum pada project penempatan ini (misal: "Kepgub DKI Jakarta No. 1332 Tahun 2025 tentang UMP 2026").',
      optionsTitle: 'Panduan Pengisian',
      options: [
        {
          name: 'Nomor SK Resmi',
          formula: 'Maksimal 500 karakter teks alfanumerik',
          output: 'Tersimpan permanen di database penempatan sebagai bukti legalitas kepatuhan audit ketenagakerjaan.',
          recommendation: 'Wajib diisi saat mengaktifkan BPJS Kesehatan pada project.'
        }
      ],
      downstream: [
        '<strong>Audit Kepatuhan Disnaker:</strong> Menjadi dokumen rujukan saat verifikasi kepatuhan norma kerja.'
      ]
    },

    bpjs_npp: {
      title: 'NPP BPJS Ketenagakerjaan (Company Registration Number)',
      subtitle: 'Nomor Pendaftaran Perusahaan resmi pada BPJS Ketenagakerjaan.',
      overview: 'Nomor registrasi unik badan usaha atau unit cabang pada sistem BPJS Ketenagakerjaan yang digunakan untuk rekonsiliasi pembayaran iuran dan pelaporan tenaga kerja bulanan.',
      optionsTitle: 'Fungsi Administrasi',
      options: [
        {
          name: 'Nomor NPP Resmi',
          formula: 'Format nomor registrasi BPJS Ketenagakerjaan',
          output: 'Menghubungkan seluruh draf payroll project dengan akun kepesertaan SIPP Online perusahaan.',
          recommendation: 'Wajib diisi saat program Ketenagakerjaan (JKK, JKM, JHT, JP) aktif.'
        }
      ],
      downstream: [
        '<strong>Rekonsiliasi Billing:</strong> Menjamin tagihan Electronic Payment System (EPS) BPJS cocok dengan slip gaji.'
      ]
    },

    bpjs_risk: {
      title: 'Kelas Risiko JKK (Work Accident Risk Category)',
      subtitle: 'Tingkat risiko kecelakaan kerja lingkungan project sesuai sertifikat pendaftaran BPJS.',
      overview: 'Mengatur persentase iuran Jaminan Kecelakaan Kerja (JKK) yang <strong>seluruhnya ditanggung 100% oleh pemberi kerja (perusahaan)</strong> tanpa memotong gaji karyawan.',
      optionsTitle: 'Tingkat Risiko & Persentase Iuran',
      options: [
        {
          name: 'Tingkat I - Sangat Rendah (0,24%)',
          formula: 'Iuran JKK Perusahaan = 0,24% × Upah Dilaporkan',
          output: 'Untuk lingkungan kerja kantor, administrasi, perbankan, dan jasa non-fisik.',
          recommendation: 'Pilihan standar back-office dan staf manajemen.'
        },
        {
          name: 'Tingkat II - Rendah (0,54%)',
          formula: 'Iuran JKK Perusahaan = 0,54% × Upah Dilaporkan',
          output: 'Untuk industri ringan, retail, dan pergudangan tertutup.',
          recommendation: 'Sesuai untuk staf logistik ringan dan store crew.'
        },
        {
          name: 'Tingkat III - Sedang (0,89%)',
          formula: 'Iuran JKK Perusahaan = 0,89% × Upah Dilaporkan',
          output: 'Untuk manufaktur umum, transportasi darat, dan perhotelan.',
          recommendation: 'Sesuai untuk security guard, driver operasional, dan teknisi gedung.'
        },
        {
          name: 'Tingkat IV - Tinggi (1,27%)',
          formula: 'Iuran JKK Perusahaan = 1,27% × Upah Dilaporkan',
          output: 'Untuk konstruksi, industri kimia, pengelasan, dan mesin berat.',
          recommendation: 'Untuk pekerja lapangan konstruksi dan pabrikasi berat.'
        },
        {
          name: 'Tingkat V - Sangat Tinggi (1,74%)',
          formula: 'Iuran JKK Perusahaan = 1,74% × Upah Dilaporkan',
          output: 'Untuk pertambangan, minyak & gas, dan pekerjaan di ketinggian/kedalaman laut.',
          recommendation: 'Untuk operasi berisiko tinggi spesifik.'
        }
      ],
      downstream: [
        '<strong>Pajak PPh 21:</strong> Iuran JKK perusahaan merupakan penambah penghasilan bruto pada perhitungan PPh 21.',
        '<strong>Total Biaya Upah:</strong> Masuk ke pos beban asuransi tenaga kerja perusahaan.'
      ]
    },

    bpjs_health_wage: {
      title: 'Upah Dilaporkan · Kesehatan (Health BPJS Wage Base)',
      subtitle: 'Dasar perhitungan upah bulanan untuk program BPJS Kesehatan.',
      overview: 'Nilai upah (Gaji Pokok + Tunjangan Tetap) yang dilaporkan sebagai dasar pengenaan iuran BPJS Kesehatan. Memiliki plafon upah maksimal resmi pemerintah sebesar Rp 12.000.000 per bulan.',
      optionsTitle: 'Skema Pembagian Iuran',
      options: [
        {
          name: 'Standar Iuran BPJS Kesehatan (Total 5%)',
          formula: 'Porsi Perusahaan = 4% × Upah Dilaporkan (Maksimal Rp 480.000)\nPorsi Karyawan = 1% × Upah Dilaporkan (Maksimal Rp 120.000)',
          output: 'Potongan 1% dipotong dari gaji karyawan, sedangkan 4% dibayarkan perusahaan sebagai beban tunjangan jaminan sosial.',
          example: 'Upah dilaporkan Rp 5.000.000: Perusahaan membayar Rp 200.000, Karyawan dipotong Rp 50.000.',
          recommendation: 'Isi sesuai upah riil yang didaftarkan pada portal BPJS Kesehatan (Edabu).'
        }
      ],
      downstream: [
        '<strong>Slip Gaji:</strong> Komponen potongan 1% otomatis masuk ke kolom potongan BPJS Kesehatan.',
        '<strong>Penambah Bruto Pajak:</strong> Iuran 4% perusahaan menjadi penambah bruto PPh 21.'
      ]
    },

    bpjs_tk_wage: {
      title: 'Upah Dilaporkan · Ketenagakerjaan (Manpower BPJS Wage Base)',
      subtitle: 'Dasar perhitungan upah bulanan untuk program JHT, JP, JKK, dan JKM.',
      overview: 'Nilai upah resmi yang dilaporkan ke BPJS Ketenagakerjaan untuk menghitung iuran JHT (Jaminan Hari Tua), JP (Jaminan Pensiun), JKK, dan JKM.',
      optionsTitle: 'Skema Pembagian Iuran',
      options: [
        {
          name: 'Jaminan Hari Tua (JHT - Total 5,7%)',
          formula: 'Porsi Perusahaan = 3,7% × Upah | Porsi Karyawan = 2,0% × Upah (Tanpa Plafon)',
          output: 'Potongan 2% dipotong dari penghasilan karyawan; porsi perusahaan 3,7% bukan penambah bruto PPh 21.',
          example: 'Upah Rp 5.000.000: Potongan JHT karyawan = Rp 100.000/bulan.',
          recommendation: 'Wajib untuk seluruh peserta program JHT.'
        },
        {
          name: 'Jaminan Pensiun (JP - Total 3%)',
          formula: 'Porsi Perusahaan = 2,0% × Upah | Porsi Karyawan = 1,0% × Upah (Ada Plafon Maksimal)',
          output: 'Potongan 1% dipotong dari penghasilan karyawan hingga batas plafon maksimal pemerintah.',
          recommendation: 'Untuk karyawan dengan usia kerja di bawah batas usia pensiun regulasi.'
        }
      ],
      downstream: [
        '<strong>Pengurang Pajak PPh 21:</strong> Porsi JHT (2%) dan JP (1%) karyawan menjadi pengurang penghasilan bruto pada rekonsiliasi PPh 21 tahunan.',
        '<strong>Slip Gaji:</strong> Dicatat terpisah pada rincian potongan jaminan hari tua.'
      ]
    },

    bpjs_family: {
      title: 'Keluarga Tambahan Kesehatan (Extra Dependents)',
      subtitle: 'Jumlah anggota keluarga tambahan di luar 4 orang tanggungan standar.',
      overview: 'Mengatur pendaftaran anggota keluarga tambahan (anak ke-4 dan seterusnya, ayah, ibu, atau mertua) pada program BPJS Kesehatan. <em>Tanggungan standar mencakup pekerja, istri/suami sah, dan 3 orang anak.</em>',
      optionsTitle: 'Ketentuan Iuran Tambahan',
      options: [
        {
          name: 'Iuran Tambahan 1% Per Orang',
          formula: 'Tambahan Potongan Karyawan = Jumlah Orang Tambahan × 1% × Upah Dilaporkan',
          output: 'Dipungut seluruhnya dari gaji karyawan yang bersangkutan sebagai potongan mandiri.',
          example: 'Menambahkan 1 orang tua dengan dasar upah Rp 5.000.000: Potongan gaji bertambah 1% × Rp 5.000.000 = Rp 50.000/bulan.',
          recommendation: 'Kosongkan atau isi 0 jika tidak ada penambahan keluarga di luar tanggungan standar.'
        }
      ],
      downstream: [
        '<strong>Surat Kuasa:</strong> Memerlukan dokumen surat kuasa pemotongan upah (bpjs_family_consent).',
        '<strong>Slip Gaji:</strong> Diakumulasikan pada total potongan iuran kesehatan karyawan.'
      ]
    },

    bpjs_family_consent: {
      title: 'Rujukan Surat Kuasa Keluarga Tambahan (Family Consent)',
      subtitle: 'Dasar hukum tertulis persetujuan pemotongan upah untuk keluarga tambahan.',
      overview: 'Nomor atau tanggal surat kuasa resmi yang ditandatangani oleh karyawan, yang memberi izin kepada perusahaan untuk memotong upah tambahan sebesar 1% per orang bagi anggota keluarga tambahan.',
      optionsTitle: 'Panduan Pengisian',
      options: [
        {
          name: 'Nomor Dokumen Persetujuan',
          formula: 'Maksimal 500 karakter teks alfanumerik',
          output: 'Tersimpan sebagai dokumen pendukung kepatuhan audit internal dan BPJS.',
          recommendation: 'Wajib diisi jika field Jumlah Keluarga Tambahan lebih dari 0.'
        }
      ],
      downstream: [
        '<strong>Validasi Kesiapan:</strong> Diperiksa saat proses generate jika ada tambahan iuran keluarga.'
      ]
    },

    bpjs_inactive_reason: {
      title: 'Alasan Program Tidak Dihitung (Nonparticipation Reason)',
      subtitle: 'Dasar pengecualian jika ada program BPJS yang dinonaktifkan (INACTIVE).',
      overview: 'Keterangan resmi yang menjelaskan dasar hukum mengapa salah satu atau lebih program BPJS tidak diikutsertakan atau dinonaktifkan untuk karyawan/project ini (misal: "Karyawan telah mencapai usia pensiun 58 tahun - bebas program JP").',
      optionsTitle: 'Panduan Pengecualian',
      options: [
        {
          name: 'Dasar Pengecualian Sah',
          formula: 'Maksimal 500 karakter teks alfanumerik',
          output: 'Tersimpan dalam metadata kepesertaan untuk mencegah temuan audit ketenagakerjaan.',
          recommendation: 'Wajib diisi jika terdapat program dengan status INACTIVE pada tabel BPJS.'
        }
      ],
      downstream: [
        '<strong>Penonaktifan Program:</strong> Mencegah kesalahan pemotongan upah bagi personil yang dikecualikan secara sah.'
      ]
    }
  };

  let activeTrigger = null;

  function formatFormula(raw) {
    if (!raw) return '';
    return raw
      .split('\n')
      .map(line => line.trim())
      .filter(line => line.length > 0)
      .join('\n');
  }

  function initFieldInfoModal() {
    const modal = document.getElementById('pdFieldInfoModal');
    if (!modal) return;

    const titleEl = document.getElementById('pdFieldInfoTitle');
    const subtitleEl = document.getElementById('pdFieldInfoSubtitle');
    const bodyEl = document.getElementById('pdFieldInfoBody');
    const closeBtn = document.getElementById('btnClosePdFieldInfoModal');
    const closeFooterBtn = document.getElementById('btnClosePdFieldInfoModalFooter');

    function closeModal() {
      modal.classList.remove('show');
      modal.setAttribute('aria-hidden', 'true');
      document.body.classList.remove('modal-open');
      if (activeTrigger) {
        try { activeTrigger.focus(); } catch (_) {}
        activeTrigger = null;
      }
    }

    function openModal(fieldKey, trigger) {
      const data = FIELD_DETAILS[fieldKey];
      if (!data) return;

      activeTrigger = trigger;

      if (titleEl) titleEl.textContent = data.title;
      if (subtitleEl) subtitleEl.textContent = data.subtitle;

      if (bodyEl) {
        let optionsHtml = '';
        if (data.options && data.options.length) {
          optionsHtml = `
            <div class="pd-field-info-section">
              <h4 class="pd-field-info-section__title" style="margin: 0 0 12px; font-size: 13.5px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.04em; color: var(--accent); display: flex; align-items: center; gap: 8px;">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/><polyline points="10 9 9 9 8 9"/></svg>
                <span>${data.optionsTitle || 'Pilihan Opsi & Dampak Perhitungan'}</span>
              </h4>
              <div class="pd-field-info-options-grid ${data.options.length >= 3 ? 'pd-field-info-options-grid--3col' : (data.options.length === 2 ? 'pd-field-info-options-grid--2col' : 'pd-field-info-options-grid--1col')}">
                ${data.options.map(opt => {
                  const formulaText = opt.formula ? formatFormula(opt.formula) : '';
                  return `
                  <div class="pd-field-info-option-card">
                    <div class="pd-field-info-option-card__header">
                      <strong class="pd-field-info-option-card__title">${opt.name}</strong>
                    </div>
                    ${formulaText ? `<div class="pd-field-info-formula">${formulaText}</div>` : ''}
                    <div class="pd-field-info-output">
                      <strong>Dampak Output:</strong> ${opt.output}
                    </div>
                    ${opt.example ? `
                      <div class="pd-field-info-example">
                        <strong>Contoh Kalkulasi:</strong> ${opt.example}
                      </div>
                    ` : ''}
                    ${opt.recommendation ? `
                      <div class="pd-field-info-recommendation">
                        <em>Rekomendasi:</em> ${opt.recommendation}
                      </div>
                    ` : ''}
                  </div>
                `;}).join('')}
              </div>
            </div>
          `;
        }

        let downstreamHtml = '';
        if (data.downstream && data.downstream.length) {
          downstreamHtml = `
            <div class="pd-field-info-section" style="border-radius: 12px; background: color-mix(in srgb, var(--panel) 80%, var(--border)); padding: 14px 16px; border: 1px solid var(--border);">
              <h5 style="margin: 0 0 8px; font-size: 12px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); display: flex; align-items: center; gap: 6px;">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>
                <span>Keterkaitan Sistem &amp; Dampak Lintas Layer</span>
              </h5>
              <ul style="margin: 0; padding-left: 18px; font-size: 12.5px; line-height: 1.5; color: var(--text); display: flex; flex-direction: column; gap: 4px;">
                ${data.downstream.map(item => `<li>${item}</li>`).join('')}
              </ul>
            </div>
          `;
        }

        bodyEl.innerHTML = `
          <div class="alert info pd-field-info-summary" style="margin: 0 !important; border-radius: 12px; font-size: 13.5px; line-height: 1.55; display: flex; align-items: flex-start; gap: 12px;">
            <div style="width: 24px; height: 24px; border-radius: 50%; background: var(--accent); color: #fff; display: inline-flex; align-items: center; justify-content: center; font-weight: 850; font-size: 13px; flex-shrink: 0; margin-top: 1px;">!</div>
            <div>
              <div style="font-weight: 750; margin-bottom: 4px; color: var(--text);">Ringkasan Kebijakan &amp; Peran Field</div>
              <div style="color: var(--text);">${data.overview}</div>
            </div>
          </div>
          ${optionsHtml}
          ${downstreamHtml}
        `;
      }

      modal.classList.add('show');
      modal.setAttribute('aria-hidden', 'false');
      document.body.classList.add('modal-open');
      if (closeBtn) closeBtn.focus();
    }

    // Event delegation for opening modal
    document.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-pd-field-info]');
      if (!btn) return;
      e.preventDefault();
      const fieldKey = btn.dataset.pdFieldInfo;
      openModal(fieldKey, btn);
    });

    if (closeBtn) {
      closeBtn.addEventListener('click', closeModal);
    }
    if (closeFooterBtn) {
      closeFooterBtn.addEventListener('click', closeModal);
    }

    // Close on backdrop click
    modal.addEventListener('click', (e) => {
      if (e.target === modal) {
        closeModal();
      }
    });

    // Close on Escape key
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && modal.classList.contains('show')) {
        closeModal();
      }
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initFieldInfoModal);
  } else {
    initFieldInfoModal();
  }
})();
