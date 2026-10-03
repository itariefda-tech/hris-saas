---
title: Field Supervisor Approval on Employee Android Roadmap
document_type: execution
status: DRAFT
module: saas-platform
concern: field-supervisor-employee-android
owner: approval-routing
last_verified: 2026-10-03
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - services/field_supervisor_diagnostic.py
  - services/organization.py
  - services/roster_group_setup.py
  - services/roster_matrix_service.py
  - services/approval_routing/
  - services/mobile_supervisor.py
  - migrations/20260817_approval_routing_phase2.sql
  - migrations/20260817_approval_routing_phase3.sql
  - templates/organization/structure/index.html
  - templates/dashboard/admin_rosters.html
  - docs/04-DECISIONS/ADR-004-roster-daily-schedule-authority.md
  - docs/04-DECISIONS/ADR-005-attendance-payroll-authority.md
---


# Delegasi Approval Tidak Hadir kepada DANRU melalui Employee Android

## 1. Keputusan pengguna dan batas concern

Revisi pengguna 2026-10-03 menggantikan usulan D1–D5 sebelumnya. Concern ini hanya
pengajuan **tidak masuk/tidak hadir**, dengan alasan sakit, izin, atau cuti khusus
jika fasilitasnya tersedia. Alasan memakai jenis canonical Leave dan Employee
Capability yang berlaku. Konteks security yang umumnya mengandalkan tukar tugas
menjadi dasar alur operasional; roadmap ini tidak menghapus fasilitas/kuota cuti
seluruh tenant atau mengubah policy Leave yang sudah ada.

**DANRU adalah Employee yang menerima delegasi approval dan memilih pengganti.**
Ia bekerja di dashboard Employee aplikasi HRIS Android yang sama. Persetujuan
DANRU adalah keputusan pengajuan dalam scope mandatnya, bukan sekadar rekomendasi
yang selalu harus disetujui kembali HR. Hasil tetap disimpan oleh owner Leave;
Duty Coverage dan Roster menjalankan penggantian sesuai validasi masing-masing.

Tanggung jawab asal berada pada **Superadmin atau Manager Ops Area**. Delegasi ke
DANRU mengurangi beban pusat dan memanfaatkan pengetahuan kondisi lapangan.
Project/Site boleh tidak memiliki DANRU. Dalam keadaan tersebut approval dan
pencarian pengganti kembali ke pengelola pusat yang berwenang pada Site tersebut;
Superadmin adalah fallback default, Manager Ops Area dapat ditugaskan sesuai scope.

**Chief dikeluarkan dari concern approval ini**, termasuk sebagai tahap approval,
pemilih pengganti, sumber identitas, syarat kesiapan, atau fallback. Fungsi pengawasan
Chief berada di luar roadmap ini. Data jabatan dan pengesahan roster existing tidak
dihapus; diagnostik tidak membacanya untuk menentukan jalur approval.

Pengajuan harus dicatat sebelum ketidakhadiran agar DANRU dapat mengantisipasi.
Ketidakhadiran tanpa pengajuan sebelumnya dicatat sebagai insiden yang memerlukan
penanganan pengganti darurat dan dapat menjadi bahan peninjauan disiplin. Sanksi
bukan efek otomatis dari routing, absennya check-in, atau hasil preview.

## 2. Baseline dan progres faktual

- Organization owns `positions.reports_to_position_id`; dropdown Reports To
  menunjuk Position, bukan Employee tertentu. Employment menghubungkan orang
  dengan Position. Assignment bertanggal owns `sites.id` operasional.
- Roster Group owns Crew dan membership efektif dengan `role=leader|member`.
  Leader Crew adalah calon DANRU; mandat terverifikasi memberikan kewenangan.
- Approval Routing existing mempunyai policy version, primary/backup, task,
  revision/idempotency, SLA, takeover, dan adapter Leave/Duty Coverage default-off.
  Assignment step SUPERVISOR existing hanya menerima role login `supervisor`;
  persona DANRU tetap role `employee`, sehingga F2 harus memperluas kontrak mandat
  dan validator secara terbatas tanpa memberi akses Admin global.
- Mobile supervisor existing mempunyai workspace tersendiri. F3 akan menambahkan
  capability `Persetujuan Tim` di dalam EmployeeWorkspace Android; Presensi,
  Jadwal, Izin pribadi, dan layanan Employee tetap tersedia.
- Duty Coverage existing adalah penggantian satu arah. Pertukaran dua roster
  membutuhkan consent dan Apply atomik tersendiri pada F6.
- F0 selesai untuk mapping. F1 baseline selesai lokal pada `f4fc15e`, dengan
  7 PASS sebelum revisi ini. Koreksi F1 untuk DANRU saja sudah lulus
  14 test termasuk browser lokal, 0 FAIL dan 0 SKIP (evidence terpisah).
- F2–F4 alur utama selesai lokal: mandat DANRU berasal dari bukti Reports To dan
  Roster Group, route final/fallback tersedia, Employee Android mempunyai inbox,
  dan keputusan dengan pengganti menulis Leave/Roster canonical secara atomik.
  F5 selesai lokal; F6–F7 belum dimulai. Tidak ada aktivasi policy produksi atau
  UAT perangkat.

### Papan progres

| Fase | Hasil | Status | Evidence |
| --- | --- | --- | --- |
| F0 | Peta source dan kontrak desain | COMPLETE — revisi keputusan pengguna tercatat | Bagian 1, 3, 5 |
| F1 | Resolver Employee → DANRU dan usulan fallback pusat | COMPLETE — koreksi lokal | [14 PASS](../../07-EVIDENCE/regression-reports/2026-10-03-field-supervisor-danru-only.md) |
| F2 | Mandat DANRU, keputusan final, penerima fallback | COMPLETE lokal — rollout belum aktif | [Batch 1](../../07-EVIDENCE/regression-reports/2026-10-03-field-supervisor-batch1.md) |
| F3 | Mobile API dan inbox Employee Android | COMPLETE lokal — device UAT di F7 | [Batch 1](../../07-EVIDENCE/regression-reports/2026-10-03-field-supervisor-batch1.md) |
| F4 | Tidak hadir dan penggantian satu arah | COMPLETE lokal — jalur DANRU | [Batch 1](../../07-EVIDENCE/regression-reports/2026-10-03-field-supervisor-batch1.md) |
| F5 | Fallback pusat, emergency, laporan kasus | COMPLETE lokal — rollout belum aktif | [Batch 2](../../07-EVIDENCE/regression-reports/2026-10-03-field-supervisor-batch2.md) |
| F6 | Tukar tugas dua arah | COMPLETE lokal | D6-01–D6-10, backend/mobile Android, fallback pusat, dan Apply atomik terverifikasi |
| F7 | Regression, device UAT, pilot | NOT STARTED | — |

COMPLETE memerlukan output, gate, dan evidence. Progres dihitung dari fase yang
lulus, bukan jumlah baris/file. Verifikasi lokal, UAT perangkat, Git publication,
dan rollout tenant dilaporkan terpisah. Dokumen tetap DRAFT karena alur lengkap
belum tersedia.

### 2.1 Batch percepatan lintas fase

Batch memakai **vertical delivery**: beberapa fase yang saling bergantung digabung
menjadi satu instruksi besar sehingga implementasi tidak berhenti pada setiap lapisan.
Subpekerjaan backend, Admin, API, Android, test, evidence, dan commit tetap dicatat,
tetapi tidak menjadi checkpoint yang memerlukan instruksi pengguna baru.

Instruksi singkat yang dapat digunakan:

- `Jalankan Batch 1` — selesaikan alur utama F2 + F3 + F4 secara end-to-end.
- `Lanjutkan batch berikutnya` — ambil batch makro READY paling awal.
- `Status batch` — laporkan capaian, test, commit, dan blocker tanpa coding baru.
- `Jalankan semua batch` — lanjut berurutan selama tidak muncul keputusan bisnis
  baru, risiko data, tindakan production, atau failure yang belum dijelaskan.

| Batch makro | Fase yang digabung | Hasil utuh yang harus tersedia | Status |
| --- | --- | --- | --- |
| Baseline | F0 + F1 | Kontrak DANRU-only dan diagnostik sumber/fallback read-only | COMPLETE lokal |
| **Batch 1 — Alur utama approval dan pengganti** | **F2 + F3 + F4** | Admin menetapkan mandat DANRU dan penerima fallback; Employee mengajukan tidak hadir; DANRU menerima tugas di Employee Android, memutuskan izin, memilih pengganti, memperoleh consent, dan Apply menulis Leave/Roster canonical dengan audit, reload, security, serta regression | **COMPLETE lokal — 44 backend PASS; Android build/test/lint PASS** |
| **Batch 2 — Pengecualian dan laporan** | **F5** | Site tanpa DANRU, DANRU tidak tersedia/self-request, takeover pusat, tidak hadir tanpa ajuan, emergency, dan laporan kasus lengkap | **COMPLETE lokal — 40 backend checks PASS; 1 browser PASS** |
| Batch 3 — Tukar tugas | F6 | Dua Employee mengajukan/menyetujui pertukaran, DANRU menangani, dan dua roster diterapkan atomik | COMPLETE LOKAL — deploy terotorisasi, device UAT tetap F7 |
| Batch 4 — Pembuktian dan pilot | F7 | Combined regression, Android device UAT, acceptance satu Site, recovery, dan keputusan rollout | QUEUED — menunggu Batch 3 |

Batch 1 sengaja besar karena F2 tanpa F3/F4 hanya menghasilkan konfigurasi yang
belum dapat dipakai DANRU. Gate Batch 1 adalah satu alur nyata pada data disposable:
submit Employee → task DANRU di Android → keputusan Leave → kandidat/consent →
Roster Apply → state yang sama sesudah reload. Fallback pusat dikonfigurasi pada
Batch 1; skenario exception, emergency, dan pelaporan lengkap dituntaskan Batch 2.

Setiap batch makro tetap wajib melaporkan PASS/FAIL/SKIP, failure dan rerun, file
utama, migration/recovery, batas yang belum terbukti, commit lokal, serta batch
berikutnya. `COMPLETE` hanya setelah seluruh gate batch lulus. Push, promote,
deploy, migration live, dan aktivasi policy production tetap langkah terpisah.

## 3. Kontrak target dan skenario

### 3.1 Pemilihan approver

1. Employee mengajukan tidak hadir dengan alasan, tanggal/shift, dan bukti sesuai
   fasilitas Leave. Server menyimpan waktu pengajuan sebenarnya dan roster target.
2. Assignment bertanggal menentukan Site. Crew/membership menentukan calon DANRU.
   Reports To memvalidasi arah Employee → Position DANRU; Position perantara boleh
   ditelusuri sesuai resolver existing. Validasi berhenti pada DANRU; jabatan di
   atasnya tidak menjadi tahap atau syarat approval tambahan.
3. Admin menetapkan mandat Employee/user DANRU dengan scope Crew/Site, jenis
   ketidakhadiran yang tersedia, dan periode efektif. Mandat tidak cukup hanya
   berdasarkan nama jabatan atau flag role global.
4. Bila mandat DANRU valid dan ia tersedia, request menjadi tugas DANRU. Ia
   approve/reject sesuai kewenangan, memilih pengganti, mengoordinasikan consent,
   dan melengkapi laporan. Approval sukses bukan sekadar toast: owner Leave harus
   menyimpan keputusan dan adapter mengembalikan hasil aktual.
5. Bila tidak ada DANRU, mandat tidak tersedia/berakhir, DANRU tidak hadir/tidak
   dapat bertugas, atau pengajuan milik DANRU sendiri, tanggung jawab kembali ke
   Superadmin atau Manager Ops Area yang ditugaskan. Self-approval dilarang.
6. Fallback adalah jalur resmi dengan satu penerima/antrean accountable yang
   terkonfigurasi, alasan, timestamp, dan audit. Bila penerima belum dikonfigurasi,
   tunjukkan blocker yang dapat ditangani Admin; jangan memilih user pertama atau
   user dari tenant/Site lain. Konflik identitas/membership harus tampil untuk
   perbaikan, tanpa memberi kewenangan kepada kandidat yang ambigu.

F1 hanya memberi `candidate_route=DANRU|ADMIN_FALLBACK|ADMIN_REVIEW`, alasan,
sumber hubungan, dan `authorization_verified=false`. READY berarti data sumber
untuk usulan jalur konsisten. Mandat, penerima pusat, ketidakhadiran DANRU aktual,
dan penugasan task tetap pekerjaan F2/F5. Ketiadaan DANRU adalah keadaan operasional
normal; ketiadaan tabel/schema atau Assignment pemohon adalah masalah data berbeda.

### 3.2 Skenario pengajuan dan penggantian

- **Pengajuan sebelum tidak hadir:** Employee → DANRU → keputusan izin dan
  koordinasi pengganti → consent/validasi → Apply canonical → laporan pusat.
  Tidak diperlukan approval rutin kedua dari pengelola pusat untuk keputusan
  yang sudah masuk mandat DANRU.
- **Project tanpa DANRU:** Employee → fallback pusat → pusat menangani approval
  sekaligus mencari pengganti dengan workflow domain yang sama.
- **DANRU tidak tersedia / mengajukan izin sendiri:** fallback pusat mengambil
  tanggung jawab secara teraudit. Status tidak tersedia harus berasal dari data
  efektif atau tindakan berwenang; tidak disimpulkan hanya karena belum membuka app.
- **Ada pengajuan tetapi masih pending:** tetap tercatat sebagai pengajuan sebelum
  kejadian; jangan salah melabelinya sebagai tidak hadir tanpa ajuan. Waktu submit,
  keputusan, dan kejadian harus dipisahkan.
- **Tidak hadir tanpa pengajuan:** catat fakta roster/kehadiran dan laporan lapangan,
  buka penanganan pengganti darurat oleh DANRU atau fallback pusat. Laporan memuat
  dampak dan peninjauan disiplin. Pengajuan terlambat tidak boleh memalsukan waktu
  submit atau menghapus kronologi. Koreksi sakit/backdate yang sah tetap melalui
  Leave existing; hasil review bisa memperbarui klasifikasi, tanpa menghapus audit.
- **Belum ada pengganti:** tampilkan kekurangan coverage dan eskalasikan bila perlu.
  Tidak ada auto-reject izin semata-mata karena kandidat belum ditemukan.
- **Tukar tugas:** ajuan dicatat terlebih dahulu; DANRU mengoordinasikan kedua
  Employee dan jadwal. Persetujuan dua pihak dan perubahan atomik diverifikasi F6.

### 3.3 Owner data dan laporan

Leave owns keputusan izin; Duty Coverage owns kandidat, consent, dan penggantian;
`employee_rosters` owns jadwal harian (ADR-004). Keputusan business DANRU diproses
melalui owner domain yang sudah ada, bukan status approval paralel. Apply tidak
menimpa roster locked/published/Attendance-consumed. Exception harus melalui
lifecycle yang sah. Attendance → Timesheet/Overtime → Payroll tetap ADR-005.

Laporan memuat request/alasan, waktu pengajuan terhadap awal shift, Site/Crew,
mandat dan actor, keputusan izin, roster sebelum/sesudah, kandidat/consent, alasan
fallback/emergency, hasil Apply, serta timeline. Pisahkan bagian selesai dari
pending/blocked. Laporan ke pusat adalah pengawasan dan akuntabilitas, bukan
persetujuan kedua otomatis. Sanksi dan pemotongan payroll tidak dibuat oleh concern
ini; laporan insiden menjadi bahan keputusan proses disiplin yang berwenang.

## 4. Fase dan gate

### F0 — Baseline dan kontrak desain · COMPLETE

- [x] Mapping Position, Assignment, Crew/DANRU, Approval Routing, domain owner,
  dan Android role split.
- [x] Koreksi kebutuhan pengguna 2026-10-03 direkam; usulan terdahulu digantikan.

### F1 — Resolver hubungan dan diagnostik · COMPLETE (koreksi lokal)

- [x] Read-only resolver/API/panel Admin tersedia dari baseline.
- [x] Hapus ketergantungan approver selain DANRU; rantai berhenti pada DANRU.
- [x] Tidak ada Crew/DANRU menghasilkan usulan fallback pusat; self-request dan
  akun/Assignment DANRU tidak tersedia dijelaskan; konflik tetap ADMIN_REVIEW.
- [x] Test tenant isolation, overlap, banyak holder, tanggal efektif, sumber
  di atas DANRU tidak wajib, dan browser menampilkan jalur tanpa menulis task.

Gate: calon DANRU atau usulan fallback dapat dijelaskan dengan source dan alasan;
READY tidak mengklaim mandat/penerima fallback terverifikasi. Bukti koreksi:
`docs/07-EVIDENCE/regression-reports/2026-10-03-field-supervisor-danru-only.md`.
Fase delivery F1–F7: **5/7 COMPLETE lokal**. UAT perangkat, rollout tenant,
publication, migration live, dan pertukaran tugas dua arah tetap belum dilakukan.

### F2 — Mandat DANRU dan fallback pusat · COMPLETE lokal

- [x] D1–D2 ditetapkan pengguna; D3–D5 dipersempit sesuai bagian 5.
- [x] Admin menetapkan mandat akun Employee DANRU dan penerima pusat dengan
  Crew/Site, jenis izin tidak hadir, primary, periode, Assignment, migration
  rehearsal, serta recovery.
- [x] Resolver otorisasi memilih satu actor sah; self-approval, lintas tenant/Site,
  mandate expired, primary ganda, dan sumber berubah ditolak atau diarahkan ke
  fallback pusat secara deterministik.
- [x] Policy opt-in dan snapshot policy/mandat menghubungkan keputusan final ke
  adapter Leave existing dengan CAS/idempotency; pemilihan pengganti tetap melalui
  Duty Coverage dan tidak memberi permission Admin kepada DANRU.
- [x] UI Admin membuat mandat dari preview READY; fallback pusat dikonfigurasi
  melalui assignment/policy. Pengakhiran/revoke operasional dilanjutkan pada F5.

Gate: satu task ditangani actor sah pada tanggal/scope, keputusan final tersimpan
oleh owner, tidak berputar kembali ke DANRU sendiri dan tidak kehilangan owner
ketika delegasi tidak tersedia. Audit awal: create_assignment existing mensyaratkan
role supervisor untuk step SUPERVISOR; kontrak Employee harus diperluas terkontrol.

### F3 — Persetujuan Tim dalam Employee Android · COMPLETE lokal

- [x] Capability, inbox/detail/decision di EmployeeWorkspace; layanan pribadi
  tetap ada. Task hanya milik scope actor, data minimum, endpoint online.
- [x] CAS/idempotency, scoped authorization, stale task, empty/error/loading,
  offline read-only, retry dan duplicate request diuji di API; build/unit/lint lulus.
  History khusus dan instrumentation perangkat menjadi bagian F7.

Gate: DANRU tetap Employee, dapat menangani task tanpa akses Admin/global dan tanpa
melihat request Site lain. Device UAT tetap gate F7.

### F4 — Tidak hadir dan penggantian satu arah · COMPLETE lokal (jalur DANRU)

- [x] Semua alasan ketidakhadiran yang tersedia melalui Leave/Capability canonical.
- [x] DANRU approve/reject dan memilih pengganti; fallback pusat memakai Leave owner.
- [x] Candidate eligibility, consent, coverage requirement server-side, revalidation,
  linked case, Apply, reload, audit; tidak ada keputusan/Apply palsu.
- [x] Race, missing candidate, roster locked/published/consumed, dan rollback mengikuti
  guard Duty Coverage canonical. Penggantian oleh fallback pusat dilanjutkan F5.

Gate: UI → API → routing → Leave/Duty Coverage → roster → Attendance/read UI terbukti.

### F5 — Fallback, emergency, dan laporan · COMPLETE LOKAL

- [x] Pusat menangani Site tanpa DANRU, DANRU tidak tersedia, pengajuan sendiri,
  mandate expired, unresolved coverage, dan takeover beralasan.
- [x] Bedakan no prior request, pending prior request, late request dan keputusan;
  simpan waktu sebenarnya, fakta lapangan, dan hasil review.
- [x] Emergency pengganti dan laporan lengkap; domain guard tetap berlaku. Batas
  SLA dan Emergency Apply ditetapkan sebelum mengaktifkan jalur tersebut.
- [x] Timeline append-only, pending/completed, read/download ulang, privacy, scope,
  notification, failover dan audit reconstruction tests.

Gate: request/insiden tidak kehilangan penanggung jawab; laporan cocok dengan
source setelah reload. Tidak ada sanction/payroll mutation otomatis.

### F6 — Tukar tugas dua arah · COMPLETE LOKAL

- [x] Ajuan sebelum perubahan, consent/revoke dua pihak, deadline, scope lintas
  Crew/Site, aturan jam kerja/istirahat, dan fallback disahkan sebagai D6-01–D6-10.
- [x] DANRU menangani scope mandat, pusat menangani fallback/konflik scope.
- [x] Dua roster diperiksa dan diubah atomik melalui owner; satu konflik membatalkan
  seluruh Apply. No-show/reversal memakai histori tanpa overwrite.
- [x] Domain/API/database, endpoint Android, build/unit/lint dan downstream regression.
  Instrumentation dua perangkat dan physical-device UAT tetap gate F7.

Gate: kedua pihak melihat jadwal baru yang sama setelah reload, atau keduanya tetap
pada jadwal lama dengan alasan blocker yang konsisten.

### F7 — Regression, device UAT, dan pilot · NOT STARTED

- [ ] Combined regression dan Android UAT Employee, DANRU, Superadmin/Manager Ops
  dengan data disposable; submit sampai laporan, offline/retry, revocation,
  dua perangkat, fallback, emergency, dan replay keputusan.
- [ ] Reconcile Leave/Coverage/roster/Attendance/Timesheet/Payroll; fail/skip dijelaskan.
- [ ] Site/operator acceptance, support/recovery, canonical docs, evidence dan
  otorisasi terpisah untuk publish/deploy/migration live/policy activation.

Gate: runtime dan device terbukti; local green bukan production DONE.

## 5. Register D1–D5 sesudah klarifikasi pengguna

- **D1 — DISETUJUI pengguna 2026-10-03:** concern hanya tidak hadir dengan alasan
  apapun yang tersedia. DANRU menerima delegasi approval dan pemilihan pengganti.
  Tidak wajib final HR rutin. Jenis/fasilitas Leave tetap memakai konfigurasi
  yang ada; roadmap tidak meniadakan cuti seluruh tenant.
- **D2 — DIGANTI dan DISETUJUI:** kebutuhan identitas approver tingkat kedua
  dihapus. Tanpa DANRU, approval dan pengganti kembali ke Superadmin; Manager Ops
  Area boleh menjadi penanggung jawab pusat sesuai scope. F2 harus menyediakan
  pemilihan penerima yang deterministik, bukan semua orang ber-role tersebut.
- **D3 — ARAH DIKONFIRMASI, kontrak teknis dipertahankan:** Reports To dan Crew
  tetap sumber hubungan Employee → DANRU. Resolver boleh menelusuri Position
  perantara dan berhenti di DANRU. Tidak ada persyaratan jabatan di atasnya.
- **D4 — ARAH DIKONFIRMASI:** tanpa pengajuan sebelum tidak hadir menjadi insiden
  dan memerlukan pengganti darurat; DANRU menangani atau pusat mengambil alih.
  Jenis/besaran sanksi, actor Emergency Apply, dan tenggat review belum ditetapkan.
  F2 tidak menunggu angka sanksi; keputusan teknis emergency diperlukan menjelang F5.
- **D5 — ARAH DIKONFIRMASI:** tukar tugas wajar dengan ajuan terlebih dahulu dan
  dikoordinasikan DANRU. Cut-off numerik, lintas Crew/Site, konflik dua DANRU,
  dan aturan Apply dua arah belum dijawab; diputuskan sebelum F6.

Usulan lama 24 jam, approval bertingkat dan final HR wajib tidak berlaku sebagai
keputusan. Pertanyaan tersisa diajukan saat mengerjakan fase yang memerlukannya;
keputusan inti D1–D2 cukup untuk melanjutkan rancangan/implementasi mandat F2.

## 5.1 Register keputusan F6 (D6-01–D6-10)

- **D6-01:** cut-off pengajuan normal 12 jam sebelum awal Shift paling awal.
- **D6-02:** Employee pasangan wajib menyetujui di aplikasi sebelum task DANRU dibuat.
- **D6-03:** salah satu pihak boleh membatalkan sebelum keputusan DANRU. Sesudah Apply,
  perubahan kembali harus diajukan sebagai pertukaran baru dan histori lama tetap utuh.
- **D6-04:** pertukaran hanya dalam satu Site. Lintas Crew boleh bila kedua Employee
  memenuhi syarat dan mandat DANRU mencakup scope tersebut.
- **D6-05:** bila tanggal/scope efektif menghasilkan DANRU berbeda, keduanya semestinya
  berwenang; model satu mandat efektif per Site saat ini mengarahkan konflik tersebut ke
  pusat agar tidak memilih salah satu secara diam-diam.
- **D6-06:** tolak bila ada overlap, dua tugas pada hari yang sama, waktu istirahat minimum
  tenant tidak terpenuhi, Assignment/Site tidak sah, atau roster sudah locked, published,
  maupun telah dikonsumsi Attendance.
- **D6-07:** seluruh baris roster yang terdampak diterapkan dalam satu transaksi. Satu
  kegagalan membatalkan semua perubahan.
- **D6-08:** sesudah cut-off, pertukaran normal ditutup. Kondisi mendesak memakai Duty
  Coverage Emergency dan review retrospektif.
- **D6-09:** no-show setelah Apply dinilai terhadap roster baru; histori roster lama dan
  kronologi pertukaran tidak ditimpa.
- **D6-10:** pertukaran tugas terpisah dari Leave. Ketidakmampuan menjalankan jadwal baru
  membutuhkan pengajuan ketidakhadiran baru.

## 6. Log progres dan evidence

Setiap fase menyimpan scope, branch/commit, schema/migration, target test disposable,
exact command, PASS/FAIL/SKIP, failure/root cause/rerun, browser/device result,
risiko, recovery, dan tautan evidence. Tidak klaim selesai sebelum gate lulus.

- 2026-10-02 F0: mapping/desain awal pada baseline `08836c0`; tidak ada test baru.
- 2026-10-03 F1: `f4fc15e`, resolver/API/Admin awal, 7 PASS termasuk browser lokal.
  Evidence tetap menyimpan perilaku versi awal; kebutuhan kemudian dikoreksi.
- 2026-10-03 F2: `4f3e330` dan `95ec564`, usulan keputusan; sekarang digantikan
  keputusan pengguna pada bagian 1 dan 5, bukan policy runtime.
- 2026-10-03 koreksi: scope DANRU saja, fallback pusat, pengajuan sebelum kejadian,
  emergency/no prior request dan laporan; source F1 disesuaikan, 14 PASS / 0 FAIL / 0 SKIP termasuk browser lokal.
  Bukti `docs/07-EVIDENCE/regression-reports/2026-10-03-field-supervisor-danru-only.md`.
- 2026-10-03 pengelompokan awal `74739e2` dianulir sesuai koreksi pengguna karena
  terlalu kecil. Bagian 2.1 sekarang memakai empat batch percepatan; Batch 1
  menggabungkan F2 + F3 + F4. Belum ada runtime/schema baru dari pencatatan ini.
- 2026-10-03 Batch 2/F5: route dinamis DANRU atau pusat, revoke mandat, takeover
  sampai keputusan, handoff penggantian pusat, emergency existing dengan review SLA
  24 jam, laporan klasifikasi/timeline/CSV; 40 backend checks PASS dan 1 browser PASS.
  Evidence `docs/07-EVIDENCE/regression-reports/2026-10-03-field-supervisor-batch2.md`.
- 2026-10-03 Batch 3/F6: consent pasangan, cut-off 12 jam, satu Site, lintas Crew
  eligible, DANRU/fallback pusat, empat roster untuk dua tanggal bila diperlukan,
  CAS dan Apply atomik, reversal sebagai ajuan baru, endpoint Mobile Employee serta
  halaman Android Tukar Tugas. Regression backend 29 PASS; test F6 6 PASS termasuk
  HTTP mobile dan forced rollback; Android compile/unit/assemble/lint PASS. Evidence
  `docs/07-EVIDENCE/regression-reports/2026-10-03-field-supervisor-batch3.md`.

Dokumen ini tidak memberi izin deployment, publication, live migration, perubahan
policy production atau penggunaan data Employee nyata.
