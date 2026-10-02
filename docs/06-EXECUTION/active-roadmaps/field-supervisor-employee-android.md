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
- F2 keputusan inti sudah diberikan pengguna; implementasi mandat dan routing
  aktual belum selesai. F3–F7 belum dimulai. Tidak ada aktivasi policy produksi.

### Papan progres

| Fase | Hasil | Status | Evidence |
| --- | --- | --- | --- |
| F0 | Peta source dan kontrak desain | COMPLETE — revisi keputusan pengguna tercatat | Bagian 1, 3, 5 |
| F1 | Resolver Employee → DANRU dan usulan fallback pusat | COMPLETE — koreksi lokal | [14 PASS](../../07-EVIDENCE/regression-reports/2026-10-03-field-supervisor-danru-only.md) |
| F2 | Mandat DANRU, keputusan final, penerima fallback | IN PROGRESS — keputusan dan audit; belum runtime | Bagian 5; `services/approval_routing/foundation.py` |
| F3 | Mobile API dan inbox Employee Android | NOT STARTED | — |
| F4 | Tidak hadir dan penggantian satu arah | NOT STARTED | — |
| F5 | Fallback pusat, emergency, laporan kasus | NOT STARTED | — |
| F6 | Tukar tugas dua arah | NOT STARTED | — |
| F7 | Regression, device UAT, pilot | NOT STARTED | — |

COMPLETE memerlukan output, gate, dan evidence. Progres dihitung dari fase yang
lulus, bukan jumlah baris/file. Verifikasi lokal, UAT perangkat, Git publication,
dan rollout tenant dilaporkan terpisah. Dokumen tetap DRAFT karena alur lengkap
belum tersedia.

### 2.1 Paket eksekusi dan instruksi singkat

Pekerjaan setelah F1 dijalankan per batch. Satu batch mencakup pembacaan source
yang relevan, implementasi, test pada data disposable, pembaruan dokumentasi/evidence,
dan commit lokal yang hanya memuat scope batch tersebut. Batch berikutnya tidak
dianggap mulai hanya karena batch sebelumnya selesai.

Instruksi singkat yang dapat digunakan:

- `Jalankan batch F2-A` — kerjakan satu batch sampai gate lokalnya selesai.
- `Lanjutkan batch berikutnya` — ambil batch berstatus READY paling awal.
- `Status batch` — laporkan papan batch, test, commit, dan blocker tanpa coding baru.
- `Jalankan F2 sampai selesai` — jalankan F2-A sampai F2-D berurutan; berhenti hanya
  jika ada keputusan bisnis baru, risiko data, atau failure yang belum dapat dijelaskan.

Setiap laporan akhir batch wajib menyebutkan hasil, file utama, jumlah
PASS/FAIL/SKIP, batas yang belum terbukti, commit lokal, dan batch READY berikutnya.
Push, promote, deploy, migration live, dan aktivasi policy production tetap langkah
terpisah sesuai otorisasi pengguna.

| Batch | Scope tetap | Output/gate lokal | Dependensi | Status |
| --- | --- | --- | --- | --- |
| F0-A | Baseline owner dan keputusan produk | Kontrak DANRU-only serta fallback pusat tercatat | — | COMPLETE |
| F1-A | Resolver sumber Employee → Crew → DANRU | Jalur DANRU/fallback/review deterministik tanpa menulis task | F0-A | COMPLETE |
| F1-B | API dan diagnostik Admin baca saja | Tenant/security/browser regression dan evidence lulus | F1-A | COMPLETE |
| F2-A | Fondasi mandat DANRU dan penerima fallback | Schema/migration reversible, service CRUD tenant-scoped, periode dan Assignment tervalidasi; belum merutekan task | F1-B | READY — berikutnya |
| F2-B | Resolver otorisasi mandat | Mandat Employee DANRU dan penerima pusat dipilih deterministik; self, expired, overlap, lintas Site/tenant ditolak | F2-A | QUEUED |
| F2-C | Integrasi task dan keputusan Leave | Policy opt-in membuat snapshot actor/source; keputusan DANRU/fallback masuk owner Leave dengan CAS/idempotency | F2-B | QUEUED |
| F2-D | Admin UI dan penutupan F2 | Konfigurasi mandat/fallback, preview, revoke, audit, browser/security regression, recovery dan evidence F2 | F2-C | QUEUED |
| F3-A | Mobile bearer API dan capability | Inbox/detail/history/action hanya untuk Employee DANRU yang ditugaskan | F2-D | QUEUED |
| F3-B | EmployeeWorkspace Android | Menu Persetujuan Tim tanpa menghilangkan layanan Employee | F3-A | QUEUED |
| F3-C | State dan keamanan mobile | Loading/empty/offline/retry/revoked/stale/duplicate tap serta tests lulus | F3-B | QUEUED |
| F4-A | Link pengajuan tidak hadir | Request Leave terhubung ke case/routing sesuai alasan canonical | F3-C | QUEUED |
| F4-B | Pemilihan pengganti dan consent | Eligibility, coverage, consent/revoke dan perubahan snapshot tervalidasi | F4-A | QUEUED |
| F4-C | Apply dan downstream | Roster Apply canonical, reload, lock/publication/Attendance guard dan regression lulus | F4-B | QUEUED |
| F5-A | Fallback dan takeover pusat | Site tanpa DANRU, DANRU tidak tersedia/self-request, mandate expired dan unresolved coverage punya owner | F4-C | QUEUED |
| F5-B | Emergency tanpa ajuan | Kronologi no-prior/pending/late request, penanganan darurat dan review tercatat | F5-A | QUEUED — perlu keputusan emergency saat mulai |
| F5-C | Laporan kasus | Timeline append-only, bagian selesai/pending, read/download ulang dan audit reconstruction | F5-B | QUEUED |
| F6-A | Kontrak tukar tugas | Cut-off, scope Crew/Site, dua DANRU, consent/revoke, rest/overtime dan final Apply disahkan | F5-C | QUEUED — perlu keputusan saat mulai |
| F6-B | Backend pertukaran atomik | Dua roster divalidasi dan diterapkan bersama atau seluruhnya batal | F6-A | QUEUED |
| F6-C | Android dan E2E tukar tugas | Dua Employee dan DANRU melihat state konsisten setelah reload | F6-B | QUEUED |
| F7-A | Combined local regression | Seluruh domain/API/database/browser test dijelaskan dan green | F6-C | QUEUED |
| F7-B | Android device UAT | Employee, DANRU, pusat, dua perangkat dan offline/reconnect terbukti | F7-A | QUEUED |
| F7-C | Pilot readiness | Acceptance satu Site, support/recovery, docs, rollout decision terpisah | F7-B | QUEUED |

Aturan perubahan status: `READY` berarti dapat langsung dikerjakan; `QUEUED`
menunggu dependensi; `IN PROGRESS` hanya setelah source berubah; `COMPLETE` hanya
setelah gate dan evidence lulus; `BLOCKED` hanya untuk penghalang faktual yang
memerlukan keputusan atau perubahan eksternal. Batch tidak boleh ditandai COMPLETE
karena desain atau sebagian test saja.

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
Fase delivery F1–F7: **1/7 COMPLETE lokal**; keputusan F2 bukan penyelesaian runtime.

### F2 — Mandat DANRU dan fallback pusat · IN PROGRESS (keputusan/audit)

- [x] D1–D2 ditetapkan pengguna; D3–D5 dipersempit sesuai bagian 5.
- [ ] **F2-A:** fondasi mandat akun Employee DANRU dan penerima pusat dengan
  Crew/Site, jenis izin tidak hadir, primary, periode, Assignment, migration
  rehearsal, serta recovery; belum membuat atau mengalihkan task.
- [ ] **F2-B:** resolver otorisasi memilih satu actor sah; self-approval, lintas
  tenant/Site, mandate expired, primary ganda, dan sumber berubah ditolak atau
  diarahkan ke fallback pusat secara deterministik.
- [ ] **F2-C:** policy opt-in dan snapshot policy/mandat menghubungkan keputusan
  final ke adapter Leave existing dengan CAS/idempotency; pemilihan pengganti
  tetap melalui Duty Coverage dan tidak memberi permission Admin kepada DANRU.
- [ ] **F2-D:** UI Admin mengelola/preview/revoke mandat dan fallback; audit,
  domain/API/security/browser regression, evidence, serta dokumentasi F2 selesai.

Gate: satu task ditangani actor sah pada tanggal/scope, keputusan final tersimpan
oleh owner, tidak berputar kembali ke DANRU sendiri dan tidak kehilangan owner
ketika delegasi tidak tersedia. Audit awal: create_assignment existing mensyaratkan
role supervisor untuk step SUPERVISOR; kontrak Employee harus diperluas terkontrol.

### F3 — Persetujuan Tim dalam Employee Android · NOT STARTED

- [ ] Capability, inbox/detail/history/decision di EmployeeWorkspace; layanan pribadi
  tetap ada. Task hanya milik scope actor, data minimum, endpoint online.
- [ ] CAS/idempotency, revoked/403, stale task, empty/error/loading, offline read-only,
  retry dan duplicate tap; API dan instrumentation tests.

Gate: DANRU tetap Employee, dapat menangani task tanpa akses Admin/global dan tanpa
melihat request Site lain. Device UAT tetap gate F7.

### F4 — Tidak hadir dan penggantian satu arah · NOT STARTED

- [ ] Semua alasan ketidakhadiran yang tersedia melalui Leave/Capability canonical.
- [ ] DANRU approve/reject dan memilih pengganti; fallback pusat memakai owner sama.
- [ ] Candidate eligibility, consent, coverage requirement server-side, revalidation,
  linked case, Apply, reload, audit; tidak ada keputusan/Apply palsu.
- [ ] Race, missing candidate, roster locked/published/consumed, downstream regression.

Gate: UI → API → routing → Leave/Duty Coverage → roster → Attendance/read UI terbukti.

### F5 — Fallback, emergency, dan laporan · NOT STARTED

- [ ] Pusat menangani Site tanpa DANRU, DANRU tidak tersedia, pengajuan sendiri,
  mandate expired, unresolved coverage, dan takeover beralasan.
- [ ] Bedakan no prior request, pending prior request, late request dan keputusan;
  simpan waktu sebenarnya, fakta lapangan, dan hasil review.
- [ ] Emergency pengganti dan laporan lengkap; domain guard tetap berlaku. Batas
  SLA dan Emergency Apply ditetapkan sebelum mengaktifkan jalur tersebut.
- [ ] Timeline append-only, pending/completed, read/download ulang, privacy, scope,
  notification, failover dan audit reconstruction tests.

Gate: request/insiden tidak kehilangan penanggung jawab; laporan cocok dengan
source setelah reload. Tidak ada sanction/payroll mutation otomatis.

### F6 — Tukar tugas dua arah · NOT STARTED

- [ ] Ajuan sebelum perubahan, consent/revoke dua pihak, deadline, scope lintas
  Crew/Site, aturan jam kerja/istirahat, dan fallback disahkan sebelum coding F6.
- [ ] DANRU menangani scope mandat, pusat menangani fallback/konflik scope.
- [ ] Dua roster diperiksa dan diubah atomik melalui owner; satu konflik membatalkan
  seluruh Apply. No-show/reversal memakai histori tanpa overwrite.
- [ ] Domain/API/database/Android E2E dan downstream regression.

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
- 2026-10-03 pengelompokan: F2–F7 dibagi menjadi batch berdependensi pada bagian
  2.1. Batch berikutnya adalah F2-A; belum ada runtime/schema baru dari pencatatan ini.

Dokumen ini tidak memberi izin deployment, publication, live migration, perubahan
policy production atau penggunaan data Employee nyata.
