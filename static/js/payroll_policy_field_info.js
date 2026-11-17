/**
 * payroll_policy_field_info.js
 * Modal Penjelasan Rinci Field Setup Policy Payroll
 * Menampilkan panduan komprehensif aturan perhitungan, formula, dan dampak operasional.
 */
(() => {
  'use strict';

  const FIELD_DETAILS = {
    calculation_scheme: {
      title: 'Skema Perhitungan (Payroll Calculation Scheme)',
      subtitle: 'Metode fundamental kalkulasi penghasilan kotor (Gross Salary) dan perlakuan presensi.',
      badge: 'Wajib (Mandatory) · Scope Project & Employee',
      badgeClass: 'exec-badge-pill--blue',
      overview: 'Skema Perhitungan adalah kebijakan penentu utama bagaimana penghasilan dasar karyawan dikalkulasi oleh payroll engine. Pilihan ini berdampak langsung pada struktur slip gaji, apakah penghasilan dihitung secara akumulatif berdasarkan kehadiran aktual karyawan (duty-based prorata) atau menggunakan upah bulanan utuh dengan pengurangan denda absen (full monthly with deduction).',
      optionsTitle: 'Perbandingan Opsi & Perhitungan Output',
      options: [
        {
          name: 'Prorated berdasarkan kehadiran (PRORATED_ATTENDANCE)',
          tag: 'Duty-based (Per Hari Hadir)',
          tagClass: 'exec-badge-pill--blue',
          formula: 'Gaji Bruto = Hari Hadir (Attendance Days) × Upah Harian (Daily Rate)\ndi mana: Daily Rate = Gaji Pokok ÷ Hari Terjadwal',
          output: 'Jika skema perhitungan dipilih Prorated berdasarkan kehadiran, maka outputnya akan menghitung upah karyawan hanya berdasarkan jumlah hari kerja aktual saat mereka bertugas/hadir. Hari tidak hadir (mangkir/alpa atau off di luar hak) secara otomatis tidak menghasilkan upah, sehingga tidak ada pemotongan denda absen terpisah di kolom potongan slip gaji.',
          example: 'Gaji Pokok Rp 4.200.000 dengan Hari Terjadwal 21 hari (Daily Rate = Rp 200.000/hari). Jika karyawan hadir 18 hari, maka output Gaji Bruto = 18 × Rp 200.000 = Rp 3.600.000. Kolom potongan absen tercatat Rp 0.',
          recommendation: 'Sangat direkomendasikan untuk pekerja shift lapangan, security guard, cleaning service, pekerja harian lepas (daily worker), perbantuan, atau penempatan outsourcing berbasis presensi fisik ketat.'
        },
        {
          name: 'Gaji bulanan penuh dikurangi potongan (FULL_MONTHLY_DEDUCTION)',
          tag: 'Full Monthly Baseline',
          tagClass: 'exec-badge-pill--green',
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
      badge: 'Wajib (Mandatory) · Parameter Pembagi (Divisor)',
      badgeClass: 'exec-badge-pill--blue',
      overview: 'Hari Terjadwal adalah <strong>value yang digunakan untuk menghitung nilai upah harian standar (Daily Rate) dan formula Corporate Daily Rate (Corp Rate)</strong>. Angka ini merepresentasikan jumlah hari kerja normal yang berlaku bagi project/site dalam satu bulan siklus penggajian (standar 21 atau 22 hari kerja untuk pola 5 hari/minggu, atau 25-26 hari kerja untuk pola 6 hari/minggu).',
      optionsTitle: 'Fungsi Perhitungan & Dampak Terhadap Output',
      options: [
        {
          name: '1. Sebagai Pembagi Upah Harian (Daily Rate Divisor)',
          tag: 'Formula Prorata',
          tagClass: 'exec-badge-pill--blue',
          formula: 'Daily Rate = Gaji Pokok ÷ Hari Terjadwal',
          output: 'Value ini digunakan secara langsung oleh payroll engine untuk membagi gaji pokok bulanan menjadi nilai satuan rupiah per satu hari kerja.',
          example: 'Jika Gaji Pokok Rp 4.200.000 dan Hari Terjadwal diisi 21 hari, maka Daily Rate = Rp 200.000/hari. Jika Hari Terjadwal diset 25 hari, maka Daily Rate menjadi Rp 168.000/hari.',
          recommendation: 'Pastikan angka hari terjadwal sesuai kesepakatan kontrak penempatan agar nilai upah harian karyawan akurat.'
        },
        {
          name: '2. Sebagai Pembagi Formula Corp Rate & Denda Absen',
          tag: 'Formula Corp Rate',
          tagClass: 'exec-badge-pill--purple',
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
      badge: 'Wajib (Mandatory) · Komponen Tunjangan Presensi',
      badgeClass: 'exec-badge-pill--blue',
      overview: 'Treatment Daily mengatur bagaimana tunjangan yang melekat pada kehadiran fisik harian (seperti uang makan harian, transport harian, atau insentif kehadiran) diperlakukan terhadap kehadiran aktual karyawan dalam periode berjalan.',
      optionsTitle: 'Perbandingan Opsi & Perhitungan Output',
      options: [
        {
          name: 'Prorata Hari Masuk / Duty-based (ATTENDANCE_DUTY_BASED)',
          tag: 'Duty-based (Hari Hadir)',
          tagClass: 'exec-badge-pill--blue',
          formula: 'Total Tunjangan Harian = Hari Hadir Aktual × Besaran Tunjangan Harian',
          output: 'Jika opsi ini dipilih, maka outputnya akan membayarkan tunjangan harian hanya untuk hari-hari saat karyawan benar-benar melakukan check-in dan bertugas di lokasi. Hari off, cuti, sakit, izin, atau absen tidak mendapatkan uang tunjangan harian ini.',
          example: 'Tunjangan makan harian Rp 25.000/hari. Jika karyawan hadir 19 hari dari 21 hari kerja, maka output tunjangan makan yang diterima = 19 × Rp 25.000 = Rp 475.000.',
          recommendation: 'Sangat cocok untuk uang transport dan uang makan operasional di mana biaya hanya timbul jika personil hadir di lapangan.'
        },
        {
          name: 'Didapat Penuh / Tanpa Hitung Absen (FIXED_FULL)',
          tag: 'Flat Bulanan',
          tagClass: 'exec-badge-pill--green',
          formula: 'Total Tunjangan Harian = Nominal Flat 1 Bulan Penuh',
          output: 'Jika opsi ini dipilih, maka outputnya akan membayarkan tunjangan harian secara utuh dan flat satu bulan penuh, tanpa dikurangi atau dipengaruhi oleh jumlah hari ketidakhadiran karyawan.',
          example: 'Tunjangan harian Rp 25.000/hari dengan estimasi 21 hari (Rp 525.000). Meskipun karyawan hanya masuk 15 hari, output tunjangan yang diterima tetap utuh Rp 525.000.',
          recommendation: 'Cocok untuk tunjangan posisi/jabatan atau tunjangan paket tetap yang telah disepakati dibayar penuh setiap bulan.'
        },
        {
          name: 'Belum ditetapkan (UNRESOLVED)',
          tag: 'Perlu Konfirmasi',
          tagClass: 'exec-badge-pill--amber',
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
      badge: 'Jadwal Finansial · Acuan Pajak & Bank',
      badgeClass: 'exec-badge-pill--blue',
      overview: 'Tanggal Bayar Terjadwal adalah tanggal resmi eksekusi pencairan gaji (payday/disbursement date) dari kas perusahaan kepada rekening karyawan untuk periode penggajian terkait.',
      optionsTitle: 'Fungsi Operasional & Dampak Terhadap Output',
      options: [
        {
          name: '1. Acuan Masa Pajak PPh 21 Efektif (TER)',
          tag: 'Kepatuhan Pajak DJP',
          tagClass: 'exec-badge-pill--blue',
          formula: 'Masa Pajak = Bulan & Tahun pada Tanggal Bayar',
          output: 'Berdasarkan regulasi perpajakan resmi (PP 58/2023 dan PMK 168/2023), saat terutangnya PPh 21 adalah pada tanggal pembayaran penghasilan. Tanggal bayar menentukan kategori tarif TER bulanan yang berlaku sah.',
          example: 'Gaji periode kerja Oktober yang dibayarkan pada 01 November 2026 akan terutang dan dilaporkan pada masa pajak November 2026.',
          recommendation: 'Pastikan tanggal bayar sesuai dengan kalender kas dan jadwal pelaporan SPT Masa PPh 21 perusahaan.'
        },
        {
          name: '2. Validasi Snapshot Kepesertaan BPJS & Batch Transfer Bank',
          tag: 'Integrasi Finansial',
          tagClass: 'exec-badge-pill--purple',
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
      badge: 'Standar Korporat · Formula Resmi',
      badgeClass: 'exec-badge-pill--blue',
      overview: 'Formula Corp Rate menetapkan rumus matematika yang digunakan untuk membentuk nilai upah harian standar korporat (Corporate Daily Rate) yang disepakati untuk penempatan Project ini.',
      optionsTitle: 'Perbandingan Opsi & Perhitungan Output',
      options: [
        {
          name: '(Gaji + FIX OT) ÷ Hari Terjadwal (BASE_PLUS_FIX_OT_OVER_PROJECT_SCHEDULE)',
          tag: 'Formula Standar Operasional',
          tagClass: 'exec-badge-pill--blue',
          formula: 'Corp Rate = (Gaji Pokok + Fixed Overtime) ÷ Hari Terjadwal',
          output: 'Jika opsi ini dipilih, maka outputnya akan menghitung upah harian dengan menggabungkan Gaji Pokok bersama tunjangan lembur tetap (Fixed OT), kemudian dibagi Hari Terjadwal Project. Nilai Corp Rate ini menjadi patokan resmi dalam menghitung potongan denda ketidakhadiran (alpa) dan kompensasi harian resmi.',
          example: 'Gaji Pokok Rp 4.000.000, Fix OT Rp 200.000, Hari Terjadwal 21 hari. Maka Corp Rate = (4.000.000 + 200.000) ÷ 21 = Rp 200.000/hari. Nilai Rp 200.000 inilah yang menjadi dasar pengali penalti 1 hari absen.',
          recommendation: 'Sangat disarankan untuk seluruh operasional outsourcing di mana kesepakatan komersial dengan klien memasukkan Fixed OT ke dalam baseline billing harian.'
        },
        {
          name: 'Belum ditetapkan (UNRESOLVED)',
          tag: 'Perlu Konfirmasi',
          tagClass: 'exec-badge-pill--amber',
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
      badge: 'Komponen Earning · Transparansi Lembur',
      badgeClass: 'exec-badge-pill--blue',
      overview: 'Lembur Eksternal mengatur bagaimana hak atas upah kerja lembur operasional yang telah diverifikasi dan dikunci (Approved Overtime locked dari modul Timesheet) dibukukan pada struktur slip gaji.',
      optionsTitle: 'Perbandingan Opsi & Perhitungan Output',
      options: [
        {
          name: 'Komponen Earning Terpisah (SEPARATE_EARNING)',
          tag: 'Komponen Mandiri',
          tagClass: 'exec-badge-pill--blue',
          formula: 'Pendapatan Lembur = Jam Lembur Disetujui × Tarif Upah Lembur Per Jam',
          output: 'Jika opsi ini dipilih, maka outputnya nilai uang lembur yang berasal dari jam kerja lembur disetujui akan disajikan sebagai baris pendapatan mandiri (earning) berlabel "Lembur Disetujui" pada slip gaji. Komponen ini terpisah tegas dari Gaji Pokok maupun Fixed OT.',
          example: 'Karyawan memiliki lembur yang disetujui 12 jam dengan nilai total Rp 350.000. Pada slip gaji, nilai Rp 350.000 akan tercantum di baris khusus "Lembur Disetujui", terpisah dari Gaji Pokok.',
          recommendation: 'Standar wajib untuk transparansi audit ketenagakerjaan, slip gaji informatif bagi personil, dan rekonsiliasi penagihan invoice ke klien pihak ketiga.'
        },
        {
          name: 'Belum ditetapkan (UNRESOLVED)',
          tag: 'Perlu Konfirmasi',
          tagClass: 'exec-badge-pill--amber',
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
      badge: 'Standar Perbankan · Kliring Transfer Rapi',
      badgeClass: 'exec-badge-pill--blue',
      overview: 'Pembulatan Non-Statutory mengatur konversi nilai pecahan sen/desimal pada nominal akhir gaji bersih (Take Home Pay) dan komponen gaji di luar pungutan pajak statutory resmi pemerintah.',
      optionsTitle: 'Perbandingan Opsi & Perhitungan Output',
      options: [
        {
          name: 'Half-Up ke Rupiah Penuh (HALF_UP_IDR)',
          tag: 'Standar Perbankan Indonesia',
          tagClass: 'exec-badge-pill--green',
          formula: 'Pecahan desimal ≥ 0,50 dibulatkan ke atas (+Rp 1)\nPecahan desimal < 0,50 dibulatkan ke bawah (Rp 0)',
          output: 'Jika opsi ini dipilih, maka outputnya akan membulatkan total penerimaan bersih (Take Home Pay / THP) menjadi angka bulat Rupiah penuh tanpa angka sen di belakang koma. Hal ini menghilangkan masalah kegagalan transfer pada sistem batch perbankan.',
          example: 'Hasil kalkulasi gaji bersih menghasilkan Rp 4.150.250,65. Dengan pembulatan Half-Up, output slip gaji dan transfer bank menjadi Rp 4.150.251 bulat. Jika hasilnya Rp 4.150.250,40, maka menjadi Rp 4.150.250.',
          recommendation: 'Sangat disarankan untuk seluruh penggajian transfer bank (payroll batch BCA, Mandiri, BRI, BNI, dll).'
        },
        {
          name: 'Tanpa Pembulatan (NONE)',
          tag: 'Desimal Murni',
          tagClass: 'exec-badge-pill--amber',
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
      badge: 'Deduction Engine · Penalti Absensi',
      badgeClass: 'exec-badge-pill--blue',
      overview: 'Perlakuan Absen menentukan dasar pengali pemotongan upah ketika karyawan tercatat alpa (mangkir tanpa keterangan) pada skema gaji bulanan penuh (FULL_MONTHLY_DEDUCTION).',
      optionsTitle: 'Perbandingan Opsi & Perhitungan Output',
      options: [
        {
          name: 'Hari Absen × Corp Rate (BASE_FIX_OT_DIVISOR)',
          tag: 'Standar Korporat Proporsional',
          tagClass: 'exec-badge-pill--blue',
          formula: 'Total Potongan Absen = Jumlah Hari Mangkir × Nilai Corp Rate\ndi mana: Corp Rate = (Gaji Pokok + Fix OT) ÷ Hari Terjadwal',
          output: 'Jika opsi ini dipilih, maka outputnya setiap 1 hari alpa akan langsung mengurangi penghasilan karyawan sebesar 1 hari nilai Corp Rate resmi. Potongan ini dicatat secara transparan pada slip gaji di kolom "Potongan Absen".',
          example: 'Karyawan mangkir 2 hari kerja. Corp Rate penempatan adalah Rp 200.000/hari. Maka output pada slip gaji: muncul komponen Potongan Absen sebesar Rp 400.000 (2 × Rp 200.000).',
          recommendation: 'Standar resmi dan proporsional untuk penempatan outsourcing maupun staf kantor guna menegakkan disiplin kerja.'
        },
        {
          name: 'Belum ditetapkan (UNRESOLVED)',
          tag: 'Perlu Konfirmasi',
          tagClass: 'exec-badge-pill--amber',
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
    }
  };

  let activeTrigger = null;

  function initFieldInfoModal() {
    const modal = document.getElementById('pdFieldInfoModal');
    if (!modal) return;

    const titleEl = document.getElementById('pdFieldInfoTitle');
    const subtitleEl = document.getElementById('pdFieldInfoSubtitle');
    const badgeEl = document.getElementById('pdFieldInfoBadge');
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
      if (badgeEl) {
        badgeEl.textContent = data.badge;
        badgeEl.className = `exec-badge-pill ${data.badgeClass || 'exec-badge-pill--blue'}`;
      }

      if (bodyEl) {
        let optionsHtml = '';
        if (data.options && data.options.length) {
          optionsHtml = `
            <div class="pd-field-info-section">
              <h4 class="pd-field-info-section__title" style="margin: 0 0 12px; font-size: 13.5px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.04em; color: var(--accent); display: flex; align-items: center; gap: 8px;">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/><polyline points="10 9 9 9 8 9"/></svg>
                <span>${data.optionsTitle || 'Pilihan Opsi & Dampak Perhitungan'}</span>
              </h4>
              <div class="pd-field-info-options-grid" style="display: grid; grid-template-columns: repeat(${data.options.length > 1 ? 2 : 1}, minmax(0, 1fr)); gap: 14px;">
                ${data.options.map(opt => `
                  <div class="pd-field-info-option-card" style="border-radius: 14px; border: 1px solid var(--border); background: color-mix(in srgb, var(--panel) 90%, var(--border)); padding: 16px; display: flex; flex-direction: column; gap: 10px;">
                    <div style="display: flex; align-items: flex-start; justify-content: space-between; gap: 10px;">
                      <strong style="font-size: 13.5px; font-weight: 800; color: var(--text); line-height: 1.3;">${opt.name}</strong>
                      ${opt.tag ? `<span class="exec-badge-pill ${opt.tagClass || 'exec-badge-pill--blue'}" style="font-size: 10.5px; flex-shrink: 0;">${opt.tag}</span>` : ''}
                    </div>
                    ${opt.formula ? `
                      <div style="border-radius: 8px; background: color-mix(in srgb, var(--accent) 8%, var(--panel)); border: 1px solid color-mix(in srgb, var(--accent) 25%, var(--border)); padding: 8px 12px; font-family: monospace; font-size: 12px; font-weight: 700; color: var(--accent); white-space: pre-wrap; line-height: 1.4;">
                        ${opt.formula}
                      </div>
                    ` : ''}
                    <div style="font-size: 12.5px; line-height: 1.5; color: var(--text);">
                      <strong style="color: var(--accent);">Dampak Output:</strong> ${opt.output}
                    </div>
                    ${opt.example ? `
                      <div style="font-size: 12px; line-height: 1.45; color: var(--muted); background: color-mix(in srgb, var(--panel) 95%, var(--border)); border-radius: 8px; padding: 8px 10px; border-left: 3px solid var(--accent);">
                        <strong>Contoh Kalkulasi:</strong> ${opt.example}
                      </div>
                    ` : ''}
                    ${opt.recommendation ? `
                      <div style="font-size: 11.5px; line-height: 1.4; color: var(--muted);">
                        <em>Rekomendasi:</em> ${opt.recommendation}
                      </div>
                    ` : ''}
                  </div>
                `).join('')}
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
          <div class="alert info" style="margin-bottom: 0; border-radius: 12px; font-size: 13.5px; line-height: 1.55; display: flex; align-items: flex-start; gap: 12px;">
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
