---
title: Field Supervisor Approval on Employee Android Roadmap
document_type: execution
status: DRAFT
module: saas-platform
concern: field-supervisor-employee-android
owner: approval-routing
last_verified: 2026-10-02
verified_against_commit: 08836c0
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

# Supervisor Lapangan pada Dashboard Employee Android

## 1. Status dan cara membaca progres

Roadmap ini merekam kebutuhan pengguna pada 2026-10-02: Employee yang ditunjuk sebagai
DANRU atau Chief menerima approval terpilih **di dashboard Employee aplikasi HRIS
Android yang sama**. Penunjukan dikaitkan dengan dropdown `Reports To` pada Position
di Struktur Organisasi, membership DANRU di Roster Group, dan identitas Chief pada
lingkup Site. DANRU mengantisipasi penggantian/penukaran jadwal, membuat laporan
kasus, memutuskan bagian yang didelegasikan, dan meneruskan sisanya sesuai policy.

Status saat pencatatan:

- **Kebutuhan yang sudah dinyatakan pengguna:** DANRU/Chief yang diangkat menerima
  approval terpilih dalam dashboard Employee Android; Reports To pada Position dan
  DANRU/Chief di area Roster Group terkait dengan routing; DANRU mengoordinasikan
  penggantian/tukar jadwal, membuat laporan lengkap, memutuskan sebagian kasus, dan
  meneruskan sisanya. Rincian wewenang final tetap ada di D1–D5.
- **Rancangan dan pemetaan baseline: selesai secara read-only (F0).** Referensi kode
  di bagian 2 diperiksa pada `08836c0`; ini bukan hasil test atau UAT baru.
- **Fase delivery F1–F7: 1/7 selesai secara lokal.** F1 menambah resolver dan
  diagnostik Admin baca saja; schema, Android, mandat, permission, dan policy
  production belum diubah untuk fitur supervisor lapangan.
- **UAT perangkat dan pilot: belum dimulai.** Foundation Approval Routing dan Duty
  Coverage yang sudah ada tidak dihitung sebagai penyelesaian fase baru.
- `DRAFT` berarti alur target belum tersedia. Checkbox hanya menjadi `[x]` sesudah
  output, pengujian, dan evidence fase terkait benar-benar tercatat.

Legenda fase: `COMPLETE` = gate dan evidence lulus; `IN PROGRESS` = ada perubahan
terukur tetapi gate belum lulus; `NOT STARTED` = belum ada implementasi concern ini;
`BLOCKED` = keputusan atau kondisi eksternal yang spesifik menghalangi gate.
Tidak ada persentase dari jumlah file atau baris kode. Hitung fase `COMPLETE` saja,
dan selalu pisahkan local verification, Android device UAT, serta tenant rollout.

Roadmap ini mengembangkan [Approval Routing](approval-routing-delegation.md),
[Supervisor Dashboard](supervisor-approval-dashboard.md), dan
[Duty Coverage berlapis](duty-coverage-layered-approval.md) untuk persona Employee
DANRU/Chief. Roster dan Payroll tetap mengikuti ADR-004/ADR-005. Penyebutan
"Supervisor Lapangan" adalah mandat operasional pada akun Employee, bukan otomatis
perubahan role login menjadi `supervisor` atau pemberian akses Admin.

## 2. Baseline yang benar-benar ada

1. `positions.reports_to_position_id` diset lewat dropdown `Reports To` pada
   Position; nilainya menunjuk **Position**, bukan Employee/user tertentu.
   `services/organization.py` memvalidasi tenant dan siklus hierarki. Employment
   mengaitkan Employee dengan Position, sementara dated Assignment tetap menjadi
   pemilik Site operasional.
2. Roster Group menyimpan `shift_crew_memberships` dengan `role=leader|member`,
   Crew, Assignment, tanggal efektif, dan Site. Setup memilih DANRU opsional dari
   anggota regu. Tidak ada `chief` sebagai role membership Crew.
3. Pengesahan roster per Site/bulan menyimpan `acknowledged_user_id` untuk
   Koordinator/Chief dan `submitted_user_id` untuk DANRU, tetapi UI juga menerima
   nama manual/eksternal. Pengesahan adalah evidence, bukan assignment approver.
4. Approval Routing mempunyai policy, assignment primary/backup, task, audit,
   revision/idempotency, serta adapter Leave dan Duty Coverage; rollout masih
   default-off. Coordinator Duty Coverage adalah Employee dengan responsibility
   efektif, tetapi Crew leader baru berupa saran, belum sumber otorisasi otomatis.
5. Mobile bootstrap mengaktifkan `supervisor_approvals` hanya bagi
   `user.role == "supervisor"`; `services/mobile_supervisor.py` juga menolak role
   Employee. Android `MainActivity.kt` memilih `SupervisorWorkspace` **atau**
   `EmployeeWorkspace`, sehingga DANRU/Chief Employee belum mendapat satu dashboard
   gabungan. Source Android saat pemetaan berada di repo `D:\Github\hris-android`.
6. Duty Coverage V1 adalah penggantian satu arah. Pertukaran shift simetris dua
   Employee belum ada sebagai request/consent/apply workflow; `swapped` sebagai label
   kalender tidak membuktikan workflow tersebut.

Drift desain yang harus dibaca eksplisit: parent roadmap lama menyatakan Supervisor
sebagai role dengan workspace tersendiri, sementara user sekarang meminta DANRU/Chief
sebagai Employee yang memiliki tugas approval dalam dashboard Employee Android.
Rancangan ini khusus persona lapangan tersebut. Role Supervisor administratif
existing tetap jalur berbeda sampai ada keputusan perubahan yang terpisah.

### Papan progres

| Fase | Hasil yang harus dibuktikan | Status 2026-10-03 | Evidence saat ini |
| --- | --- | --- | --- |
| F0 | Peta source dan kontrak desain | COMPLETE — perencanaan | Bagian 2–3, source `08836c0`; tanpa test baru |
| F1 | Resolver Reports To + Assignment + Crew + Chief | COMPLETE — lokal | `docs/07-EVIDENCE/regression-reports/2026-10-03-field-supervisor-f1-local.md` |
| F2 | Mandat dan policy per Site/jenis | NOT STARTED | — |
| F3 | Mobile API dan inbox dalam Employee Android | NOT STARTED | — |
| F4 | Izin tidak hadir + Penggantian satu arah | NOT STARTED | — |
| F5 | Chief escalation dan laporan kasus | NOT STARTED | — |
| F6 | Tukar shift simetris dua Employee | NOT STARTED | — |
| F7 | Regression, device UAT, pilot | NOT STARTED | — |

Tanda `—` berarti **belum ada evidence concern ini**, bukan bahwa foundation lama
tidak tersedia. Papan ini diperbarui hanya bersama log progres bagian 6 dan bukti
fase yang dapat ditinjau.

## 3. Kontrak target lintas domain

### 3.1 Menentukan orang yang menerima task

Pada submit, server memakai tenant, tanggal kejadian, active Assignment `site_id`,
canonical `employee_rosters`, Crew/membership efektif, Position pemohon, dan rantai
`Reports To`. DANRU kandidat berasal dari `leader` Crew pemohon pada tanggal itu.
Chief kandidat harus merupakan Employee/user aktif yang terikat Site dan dapat
dibuktikan melalui konfigurasi mandat; `acknowledged_user_id` pengesahan roster hanya
menjadi saran identitas. Admin mengonfirmasi primary/backup, jenis pengajuan,
periode, dan scope Site pada Approval Routing.

`Reports To` memvalidasi rantai jabatan Anggota → DANRU → Chief, termasuk jenjang
perantara yang sah, tetapi tidak memilih seorang pemegang Position bila ada lebih
dari satu. `Assignment` menentukan Site, bukan Unit Organization. Crew menentukan
regu/DANRU operasional, bukan hak memutuskan. Policy dan mandate snapshot yang
tervalidasi menentukan approver. Source ID, tanggal efektif, policy version,
Employee/user target, serta alasan pemilihan dicatat pada task agar rute dapat diaudit.

Jika tidak ada Crew/DANRU/Chief yang sah, Position multipemegang, mapping berbeda
Site, Reports To bertentangan, atau assignment berakhir, task tidak diarahkan diam-diam
ke nama yang mirip maupun otomatis ke Superadmin. Tampilkan konflik untuk perbaikan
Admin atau escalation/takeover eksplisit yang memang diizinkan policy. Emergency
tetap mempunyai jalur operasional tersendiri dengan audit.

### 3.2 Kasus dan keputusan

Satu layar kasus boleh menggabungkan ringkasan, namun status Leave, Duty Coverage,
Roster, Attendance, dan Approval Routing tetap dimiliki domain masing-masing.
Keputusan DANRU tentang kesiapan regu bukan persetujuan Leave resmi kecuali policy
untuk approval type tersebut benar-benar mendelegasikan final decision dan adapter
Leave menerapkannya. Memilih pengganti tidak langsung menulis roster. Duty Coverage
memvalidasi kandidat dan consent; Apply sah menulis `employee_rosters`. Roster yang
locked/published/Attendance-consumed tidak ditimpa diam-diam.

Matriks keputusan **usulan untuk ditetapkan pada F0/F2**, bukan policy aktif:

| Kasus | DANRU | Chief | HR/Admin/domain owner |
| --- | --- | --- | --- |
| Izin tidak hadir terjadwal | Tinjau regu, koordinasi pengganti, catat consent, keputusan tahap lapangan | Backup atau keputusan tahap kedua menurut policy | Final Leave/coverage jika kategori belum didelegasikan; Apply roster oleh actor berwenang |
| Sakit/darurat | Terima kabar dan antisipasi kekosongan | Pantau lintas regu dan eskalasi | Bukti/Leave final serta emergency review menurut policy |
| Tukar shift dua arah | Tinjau dua roster dan persetujuan kedua Employee | Eskalasi konflik lintas regu | Final/apply menurut policy roster baru; belum tersedia di V1 |
| Koreksi presensi | Keterangan lapangan jika ditugaskan | Review bila policy memilih | Attendance owner tetap final dan menghitung ulang |
| Lembur, timesheet, payroll-impacting | Keterangan operasional saja pada pilot | Keterangan/escalation | Domain owner dan gate Work Time/Payroll tetap final |

Policy harus menetapkan jenis yang **DANRU-final**, **Chief-final**, dan
**HR/Admin-final** beserta syaratnya. Tidak ada delegasi final berdasarkan title
`DANRU`/`Chief` saja. Pengajuan DANRU sendiri melewati dirinya ke Chief yang sah;
pengajuan Chief sendiri menuju approver berikutnya. Actor yang sama tidak memutuskan
dua layer untuk satu kasus.

### 3.3 Laporan kasus dan Android

Dashboard Employee Android menambah menu kontekstual `Persetujuan Tim` saat
capability, responsibility, Site, dan task valid. Menu pribadi Presensi/Jadwal/Izin
tetap tersedia. Inbox memisahkan `Perlu tindakan`, `Menunggu kandidat`,
`Diteruskan`, `Selesai`, dan `Riwayat`; detail menampilkan pemohon, roster, kandidat,
consent, blocker, due time, serta timeline. Cache hanya untuk baca. Keputusan harus
online, revision-checked, idempotent, dan divalidasi ulang pada server.

Laporan kasus dibentuk dari request, roster sebelum/sesudah, tindakan DANRU/Chief,
kandidat yang dihubungi, consent, alasan eskalasi, keputusan owner domain,
Apply/blocked result, dan waktu/actor setiap langkah. DANRU menambah catatan; laporan
menandai bagian yang selesai dan bagian yang masih menunggu. Laporan tidak boleh
mengklaim izin `APPROVED` atau roster berubah sebelum owner canonical menulisnya.
Laporan final dapat diunduh/dibaca ulang setelah reload dengan scope Site yang sama.

## 4. Fase dan gate

### F0 — Baseline dan kontrak desain · COMPLETE (perencanaan saja)

- [x] Peta Reports To Position, Assignment Site, Crew leader, pengesahan Chief,
  Approval Routing, Duty Coverage, dan Android role split dari source saat ini.
- [x] Pisahkan owner Leave, Duty Coverage, Roster, Attendance, dan Approval Routing.
- [x] Catat skenario normal, self-approval, mapping kosong/konflik, perubahan Crew,
  dan kebutuhan laporan dalam roadmap ini.

Evidence F0 adalah referensi kode di bagian 2, permintaan pengguna 2026-10-02, dan
roadmap ini. Tidak ada test baru pada F0. `COMPLETE` hanya untuk mapping rancangan;
keputusan D1–D5 yang terbuka bukan klaim sign-off atau implementasi.

### F1 — Resolver hubungan efektif · COMPLETE (lokal)

Output: read-only server resolver dan diagnostic Admin yang menampilkan rantai
Position Reports To, Employee holder, active Assignment Site, Crew/membership/DANRU
efektif, Chief kandidat, serta mismatch per tanggal. Pakai `sites.id` canonical;
Position/Organization dan Site tidak digabung sebagai owner baru.

- [x] Resolver deterministik dengan alasan `READY`, `MISSING`, `AMBIGUOUS`,
  `OUT_OF_SCOPE`, atau `CONFLICT` tanpa membuat approval task.
- [x] Preview Admin menunjukkan source ID, periode, dan masalah yang harus dikoreksi;
  tidak memberi permission saat hanya membuka halaman.
- [x] Test tenant isolation, overlapping membership, banyak holder Position,
  inactive/ended Assignment, Chief manual, dan tanggal perubahan Crew.

Gate: satu calon DANRU/Chief per scope/date dapat dijelaskan dari source canonical,
atau preview memblokir dengan alasan tepat. Bukti: service/API tests pada SQLite
disposable, UI read-only test, dan contoh hasil preview tersanitasi.

F1 memakai pengesahan roster `acknowledged_user_id` hanya sebagai kandidat Chief,
bukan mandat. Tanpa user terikat atau Assignment efektif di Site itu, status
memblokir. Bukti lokal dan batas UI ada pada
`docs/07-EVIDENCE/regression-reports/2026-10-03-field-supervisor-f1-local.md`.

### F2 — Mandat, policy, dan penugasan task · NOT STARTED

Output: Admin mengonfirmasi DANRU per Crew dan Chief per Site sebagai Employee/user
primary/backup dengan periode efektif dan approval type allowlist. Gunakan atau
perluas responsibility/Approval Routing existing setelah audit consumer/schema;
jangan menambah role global atau approval engine kedua.

- [ ] Matriks D1–D5 disahkan dan direkam dengan owner/tanggal.
- [ ] Mandat tidak lebih panjang dari Assignment dan tidak ambigu pada tanggal sama;
  perubahan Reports To/Crew/Assignment memicu revalidasi task terdampak.
- [ ] Policy opt-in per tenant, Site, dan approval type; jalur lama tetap ada untuk
  scope yang belum diaktifkan.
- [ ] Self-approval, same-actor multi-step, expired mandate, cross-Site, dan
  duplicate primary ditolak server-side; takeover beralasan dan diaudit.

Gate: task snapshot menunjuk actor dan sumber yang sah, policy version terikat,
serta tidak membuka Admin permission pada Employee. Bukti: migration rehearsal jika
schema berubah, domain/API/security tests, recovery path, dan audit event.

### F3 — API mobile dan Persetujuan Tim Android · NOT STARTED

Output: capability Employee lapangan, inbox/detail/history/decision bearer API, dan
menu `Persetujuan Tim` **di dalam EmployeeWorkspace**, bukan penggantian layar
Employee dengan `SupervisorWorkspace` administratif.

- [ ] Backend memproyeksikan hanya tugas actor yang masih valid dan data minimum
  yang diperlukan; action online memakai revision dan idempotency key.
- [ ] Android mempertahankan Presensi, Jadwal, Izin, dan layanan Employee setelah
  capability aktif; role Employee tetap dapat membuat pengajuan sendiri.
- [ ] Loading, empty, offline read-only, 403/revoked, stale revision, retry, dan
  duplicate tap mempunyai state yang jelas.
- [ ] API tests dan Android UI/instrumentation tests menutup role/scope/permission
  matrix; device UAT masih gate terpisah.

Gate: Employee DANRU/Chief dapat membuka task yang ditugaskan tanpa melihat task Site
lain atau Admin surface; Employee biasa tidak mendapat menu atau endpoint tindakan.

### F4 — Izin tidak hadir dan Penggantian satu arah · NOT STARTED

Output: satu kasus dari pengajuan Employee → DANRU Crew → kandidat/consent atau
eskalasi tanpa pengganti → keputusan Chief/HR/Admin sesuai policy → Apply roster
canonical oleh actor berwenang. Reuse Leave owner, linked Duty Coverage, dan
Approval Routing adapter existing.

- [ ] Coverage requirement dihitung server dari roster/policy, bukan checkbox app.
- [ ] Kandidat harus Employee/Assignment/Site/tanggal/Shift eligible dan setuju;
  perubahan material menginvalidasi snapshot serta keputusan yang harus diulang.
- [ ] Tidak ada auto-reject Leave karena pengganti belum ditemukan.
- [ ] Leave approved, Coverage approved, dan roster applied tampil sebagai status
  berbeda; Attendance/Timesheet/Payroll downstream tetap canonical.
- [ ] Tests normal, tanpa kandidat, darurat, race, locked roster, publication,
  Attendance-consumed roster, dan reload/retry lulus.

Gate: kasus dapat ditelusuri UI → mobile API → routing → Leave/Coverage service →
`employee_rosters` → Attendance/read UI tanpa status palsu.

### F5 — Chief, eskalasi, dan laporan kasus · NOT STARTED

Output: Chief dengan mandat Site menerima kasus lintas regu, backup/takeover
terkendali, dan laporan kasus terstruktur. Chief tidak ditentukan dari teks bebas
`Koord. Chief` pada pengesahan roster.

- [ ] Missing DANRU, DANRU sendiri mengajukan, absent/expired Chief, SLA breach,
  dan unresolved candidate mempunyai route serta alasan eksplisit.
- [ ] Report membedakan keputusan lapangan, keputusan domain final, dan Roster Apply;
  append-only timeline menyimpan actor, waktu, policy, dan revision.
- [ ] Android dan Admin menampilkan pending versus completed portion dengan jelas;
  download/read ulang terikat tenant/Site/permission.
- [ ] Security/privacy, failover, notification, dan audit reconstruction tests lulus.

Gate: Chief dapat menyelesaikan atau meneruskan hanya tahap yang didelegasikan,
laporan sesudah reload cocok dengan source records, dan tidak ada silent fallback.

### F6 — Tukar shift dua arah · NOT STARTED

Output: request tersendiri untuk dua Employee dan dua roster efektif dengan
persetujuan keduanya, preview atomik, keputusan berlapis, dan Apply melalui Roster
owner. Ini berbeda dari Duty Coverage satu arah maupun Perubahan Terjadwal Crew.

- [ ] Kontrak consent, revoke, cut-off, rest period/overtime/coverage constraints,
  cross-Crew/Site rules, dan final approver disahkan sebelum coding.
- [ ] Kedua roster, Assignment, lock/publication, Attendance consumption, dan
  policy diperiksa ulang pada Apply; satu konflik membatalkan seluruh Apply.
- [ ] No-show/reversal dan histori diselesaikan tanpa overwrite roster lama.
- [ ] Domain/API/database/Android E2E dan downstream Attendance tests lulus.

Gate: dua pihak melihat jadwal baru yang sama setelah reload, atau keduanya tetap
pada jadwal lama dengan alasan blocker yang konsisten.

### F7 — Regression, device UAT, dan pilot terkendali · NOT STARTED

Output: combined regression, Android device UAT dengan aktor Employee/DANRU/Chief/HR,
operator acceptance pada satu Site, support/rollback, dan keputusan rollout terpisah.

- [ ] Uji submit, inbox, consent, keputusan, Apply, report, escalation, revocation,
  offline/reconnect, dua device, dan reload pada disposable/staging yang aman.
- [ ] Reconcile Leave, Coverage, roster, Attendance, Timesheet, dan Payroll impact;
  semua fail/skip dijelaskan dengan rerun evidence.
- [ ] Manual UAT actor dan Site yang disetujui tercatat; policy activation,
  migration live, deployment, dan publish memerlukan otorisasi terpisah.
- [ ] Canonical module docs dan Android roadmap diperbarui sesuai runtime yang
  benar-benar lolos; bukti test dan sign-off disimpan di `docs/07-EVIDENCE/`.

Gate: tidak ada unexplained failure, person-in-role/device flow teruji, rollback
terbukti, dan owner menerima batas fitur pilot. Local green saja bukan production DONE.

## 5. Register keputusan produk yang masih terbuka

Keputusan ini tidak boleh dianggap sudah disetujui hanya karena tertulis sebagai
contoh dalam roadmap. Namun fase yang tidak bergantung padanya dapat dikerjakan.

- **D1 — Final authority per jenis:** jenis izin apa yang boleh DANRU-final,
  Chief-final, atau tetap HR/Admin-final; syarat durasi, bukti, dan risiko.
- **D2 — Chief identity:** cara Admin mengonfirmasi satu Chief Site dan backup
  efektif ketika Position dipegang banyak orang atau pengesahan roster manual.
- **D3 — Rantai Reports To:** apakah harus langsung ke DANRU/Chief atau boleh
  melalui Position perantara, dan bagaimana pengecualian beda Crew dicatat.
- **D4 — Emergency:** siapa boleh Emergency Apply dan kapan retrospective review
  wajib; kapan DANRU hanya mengusulkan tindakan.
- **D5 — Tukar shift:** jenis perubahan yang boleh lintas Crew/Site, batas waktu,
  consent dua pihak, dampak istirahat/lembur, dan final approver.

### Usulan keputusan untuk pilot F2 — MENUNGGU PERSETUJUAN

Usulan ini adalah nilai awal yang aman untuk implementasi bertahap, bukan policy
aktif. Owner keputusan adalah pemilik proses HR/operasional tenant; Admin teknis
baru mengonfigurasikan mandat sesudah keputusan tercatat.

1. **D1:** Pada pilot, DANRU memutuskan *kesiapan operasional pengganti dalam Crew*
   dan Chief memutuskan eskalasi *lintas Crew dalam Site*. Status izin tidak hadir
   tetap diputuskan HR/Admin melalui owner Leave. Jenis yang benar-benar
   DANRU-final atau Chief-final untuk **Leave** ditetapkan per jenis setelah UAT
   dan tidak diwariskan otomatis dari jabatan. Ini memberi keputusan nyata di
   tahap lapangan tanpa mengubah hasil Leave diam-diam.
2. **D2:** Admin memilih satu Employee/user Chief utama dan maksimal satu backup
   per Site dan masa efektif, dari Assignment aktif di Site itu. Nama atau
   `acknowledged_user_id` pada pengesahan roster hanya menjadi saran; tidak
   otomatis memberi mandat. Backup dipakai melalui takeover/escalation beraudit.
3. **D3:** Rantai `Reports To` boleh melalui Position perantara yang aktif, selama
   arah Anggota → DANRU → Chief jelas. DANRU tetap dipilih dari leader Crew
   efektif, bukan dari nama Position. Beda Crew tidak otomatis valid; perlu
   mandat pengganti atau eskalasi yang eksplisit.
4. **D4:** DANRU/Chief hanya mengusulkan dan mengoordinasikan keadaan darurat.
   Emergency Apply tetap memakai permission Duty Coverage yang sudah ada,
   dengan alasan dan retrospective review oleh actor berwenang paling lambat
   24 jam setelah Apply. Pemegang permission di tiap tenant harus disahkan
   sebelum pilot emergency.
5. **D5:** Pilot tukar shift dibatasi dua Employee pada Site yang sama, roster
   belum locked/published/Attendance-consumed, consent kedua pihak, dan validasi
   aturan istirahat/jam kerja. Lintas Site ditunda; lintas Crew perlu Chief.
   DANRU memberi keputusan operasional untuk Crew yang terlibat, sementara
   final Apply tetap mengikuti otoritas Roster Admin. Pengajuan terjadwal paling
   lambat 24 jam sebelum shift pertama; perubahan lebih mendesak memakai jalur
   emergency terpisah. Batas ini harus disahkan sebelum F6.

F2 boleh melanjutkan audit kontrak dan rancangan schema secara read-only. Penulisan
mandat/policy yang mengubah kewenangan menunggu keputusan D1–D5, khususnya
delegasi final Leave, emergency, dan tukar shift.

Audit awal F2: `ApprovalRoutingService.create_assignment()` saat ini menerima
`SUPERVISOR` hanya jika `users.role='supervisor'`, sedangkan persona sasaran tetap
`users.role='employee'`. Karena itu F2 perlu kontrak mandat Employee yang
terbatas Site/Crew/jenis/tanggal dan terhubung ke Approval Routing; mengisi
assignment Supervisor lama dengan ID user Employee sekarang akan ditolak. Policy
existing sudah punya draft/activate, periode, dan precedence Site, namun tidak
boleh diaktifkan untuk persona baru sebelum validasi mandat selesai.

## 6. Log progres wajib per fase

Setiap update fase wajib mencatat tanggal, branch/commit, actor, scope file,
schema/migration, feature gate, disposable DB/device target, exact test command,
jumlah PASS/FAIL/SKIP, root cause dan rerun, browser/device result, risiko,
recovery/rollback, serta tautan evidence. Jika satu gate gagal, fase tetap
`IN PROGRESS` atau `BLOCKED`; jangan mengubah checkbox menjadi `[x]`.

| Tanggal | Fase | Status faktual | Evidence | Gate berikutnya |
| --- | --- | --- | --- | --- |
| 2026-10-02 | F0 | COMPLETE hanya untuk baseline/desain read-only; 0 implementasi, 0 test baru, 0 device UAT | Bagian 2–5 roadmap ini; source pada `08836c0` | D1–D5 diputuskan saat fase terkait; mulai F1 hanya lewat task implementasi berikutnya |
| 2026-10-03 | F1 | COMPLETE lokal: resolver, GET API, panel diagnostik Admin; 7 focused regression PASS, 0 FAIL, 0 SKIP termasuk browser Admin lokal | `docs/07-EVIDENCE/regression-reports/2026-10-03-field-supervisor-f1-local.md` | F2 menunggu keputusan D1–D5; browser Android/perangkat dan pilot tetap F7 |
| 2026-10-03 | F2 | Usulan D1–D5 dicatat untuk review; belum disahkan dan belum ada perubahan mandat/policy | Bagian 5 roadmap ini; audit `services/approval_routing/foundation.py` | Pemilik proses menyetujui atau mengubah usulan sebelum implementasi kewenangan |

Dokumen ini mencatat rencana dan progres, bukan izin untuk migration, perubahan
policy produksi, deployment, Git publication, atau penggunaan data Employee nyata.
