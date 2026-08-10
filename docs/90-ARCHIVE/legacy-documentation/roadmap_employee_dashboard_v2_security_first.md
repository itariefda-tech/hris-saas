---
title: "Roadmap Employee Dashboard V2 - Security First"
document_type: archive
status: ARCHIVED
superseded_by: docs/05-MODULES/employee.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Roadmap Employee Dashboard V2 - Security First

Status: implemented increment v2 - Phase 0 sampai Phase 9 foundation complete, dengan pembaruan Attendance Action security-first, navigation group, dan fasilitas 20 button.
Tanggal: 2026-05-13.
Scope: redesign dashboard pegawai/satpam enterprise, mobile-first, scalable multi-page, dengan backend core tetap shared.
Tujuan utama: dashboard terasa sebagai aplikasi operasional security, bukan aplikasi absensi dengan fitur security tambahan.

Update implementasi terkini:

- Home Employee V2 memakai kumpulan fasilitas 20 button dengan marker `employee-v2-facilities-20`.
- Bottom nav liquid mengikuti parent route mapping: child page dalam satu group tetap menyalakan tombol induknya.
- Attendance group memiliki 5 halaman aktif di bawah parent bottom nav `Attendance`: Masuk/Pulang, Selfie Validation, Selfie Bank, Perizinan, dan Report.
- Route `/dashboard/pegawai-enterprise/attendance` sekarang langsung menjadi halaman Attendance Action utama untuk MASUK/PULANG; `/dashboard/pegawai-enterprise/attendance/check` tetap aktif sebagai alias kompatibilitas.
- Attendance Action memakai duty indicator ringkas, readiness GPS/Internet/Waktu/Battery, tombol besar `MASUK` dan `PULANG`, serta status duty yang ikut berubah setelah submit sukses.
- Metode attendance tidak lagi dipilih bebas dari dropdown pegawai. UI memakai `method_config` dari policy site/client/shift atau owner override `attendance_method_policy`.
- Jika metode efektif `gps_selfie`, halaman Attendance akan mengarahkan user ke Selfie Validation bila live selfie belum tersedia.
- Jika metode efektif `qr`, halaman Attendance menampilkan scanner QR berbasis kamera, mengunci tombol MASUK/PULANG sampai payload QR terbaca, dan tetap memakai endpoint attendance shared.
- Patrol Operational dan Guard Tur dipisah sebagai group berbeda; Patrol Operational berada di parent bottom nav `Operasi`, sedangkan Guard Tur berada di parent bottom nav `Guard Tur`.
- Patrol Operational sudah dipisah menjadi 5 halaman: Emergency Command Center, Gate Log & Visitor, Handover & Laporan Dinas, Insiden dan Penanganan, dan Evidence Gallery.
- Guard Tour sudah dipisah menjadi 5 halaman: Mission Control, Live Patrol Map, Checkpoint Scanner, Patrol Report & Resume, dan Guard Tour Setup.
- Guard Tour setup disinkronkan sebagai master site-level dari dashboard admin: satu site dapat memiliki banyak route, satu route dapat memiliki banyak checkpoint, dan route baru wajib dibuat bersama checkpoint awal.
- Dashboard client dan Employee V2 adalah perpanjangan dari setup Guard Tour admin; pilihan route/checkpoint pada keduanya harus membaca data site yang sama agar flow admin-client-employee tetap tektokan dan sinkron.
- Button fasilitas ke-1 mengarah ke Attendance Action `/dashboard/pegawai-enterprise/attendance`.
- Button fasilitas ke-2 mengarah ke page 9 `Attendance Selfie Validation`.
- Button fasilitas ke-3 sampai ke-5 diisi Attendance Selfie Bank, Attendance Permission, dan Attendance Report.
- Button fasilitas ke-6 sampai ke-10 diisi group Patrol Operational: Emergency Command Center, Gate Log & Visitor, Handover & Laporan Dinas, Insiden dan Penanganan, dan Evidence Gallery.
- Button fasilitas ke-11 sampai ke-15 diisi group Guard Tour: Mission Control, Live Patrol Map, Checkpoint Scanner, Patrol Report & Resume, dan Guard Tour Setup.
- Button fasilitas ke-16 sampai ke-20 sekarang menjadi group `HRD Archive & System Center`: Profile Archive, Document Vault, HR Service, Payroll & Employment, dan System Settings.
- Dua halaman AI Analysis Employee V2 diparkir dari UI pegawai; route lama `/dashboard/pegawai-enterprise/ai` dan `/dashboard/pegawai-enterprise/ai/investigation` tetap redirect ke Profile Archive agar link lama tidak pecah.

## Executive Summary

Dashboard employee V1 sudah kaya fitur, tetapi keluhan utama adalah hirarki produk belum mencerminkan dunia kerja security. Attendance sangat penting, bahkan menjadi jantung sistem, tetapi bukan satu-satunya pekerjaan satpam di lapangan. Untuk perusahaan security, layar pertama harus terasa seperti command center guard: status shift, site, patrol, incident, emergency, handover, komunikasi, dan alert harus menjadi sinyal utama.

Dashboard V2 dirancang sebagai home operasional. Attendance dipindah ke halaman khusus agar prosesnya lebih fokus, aman, dan tidak membuat home terasa sesak. Modul besar seperti selfie, QR scan, patrol checkpoint, panic alert, incident report, handover, dan komunikasi dibuat sebagai halaman tersendiri supaya aplikasi scalable.

Secara arsitektur, target produk bukan mengganti dashboard employee existing secara langsung. Targetnya adalah menambah experience baru:

```text
Login
  |-- Dashboard Employee Standard (V1)
  `-- Dashboard Employee Enterprise (V2)
```

API attendance, leave, patrol, auth, dan payroll tetap menjadi core shared. Perbedaan utama ada di frontend experience, routing setelah login, dan capability yang aktif untuk client/tenant tertentu.

Prinsip desain:

- Security-first, attendance-critical.
- Mobile-first untuk satpam lapangan.
- Satu layar utama untuk ringkasan dan aksi cepat.
- Fitur kompleks pindah ke halaman khusus.
- Emergency/SOS entry selalu mudah dijangkau, tetapi submit SOS asli berada di halaman command khusus.
- KPI ringkas, jelas, dan tidak terasa seperti dashboard admin.
- Floating action selalu ada di semua halaman.
- Multi-experience: V1 Standard tidak diganggu, V2 Enterprise dibangun paralel.
- Single backend: core API tetap shared kecuali ada logic yang benar-benar berbeda.

## Foundation Architecture

Konsep arsitektur yang dipakai: **Multi-Experience Architecture**, atau lebih sederhana **Multi-Frontend Single Backend**.

Artinya:

- Satu backend core.
- Banyak tampilan/experience.
- Capability berbeda berdasarkan plan/addon client.
- Dashboard V1 tetap menjadi standard experience.
- Dashboard V2 menjadi enterprise experience.

Contoh analogi produk:

- WhatsApp biasa vs WhatsApp Business.
- Notion Free vs Enterprise.
- Trello biasa vs Enterprise workspace.

Core engine sama, UI dan capability berbeda.

### Layer 1 - Core System

Core system tidak boleh diduplikasi untuk V2.

Contoh area shared:

```text
/core
  attendance.py
  leave.py
  patrol.py
  auth.py
  payroll.py
```

Berisi:

- Business logic.
- Validation.
- Database access.
- Approval flow.
- Rules dan policy.
- Anti-fraud attendance.
- Patrol ops/emergency logic.

Rule:

- Jangan membuat engine attendance baru hanya karena UI V2 berbeda.
- Jangan membuat engine leave/patrol baru jika behavior bisnis masih sama.
- Jika V2 butuh data tambahan, tambahkan payload/view-model di atas core, bukan menduplikasi core.

### Layer 2 - API Layer

Endpoint utama tetap shared.

Contoh endpoint yang tetap dipakai:

```text
/api/attendance/checkin
/api/leave/request
/api/patrol/start
```

Tidak perlu membuat endpoint seperti `/api/v2/checkin` jika yang berubah hanya UI atau komposisi halaman.

Endpoint baru hanya dibuat untuk kebutuhan agregasi/presentation V2, misalnya:

```text
GET /api/employee/dashboard-v2
```

Endpoint agregasi ini bertugas menyusun data home V2 dari core attendance, patrol, incident, communication, dan device/risk status. Endpoint ini tidak boleh menjadi tempat business logic baru yang menggantikan core.

### Layer 3 - License / Capability Engine

Ini menjadi pusat scale enterprise.

Contoh konsep data client/tenant:

```python
client.plan = "enterprise"
client.addons = [
    "employee_dashboard_enterprise",
    "patrol_ai",
    "advanced_analytics",
]
```

Helper capability:

```python
def has_feature(client, feature):
    ...
```

Rule:

- Capability menentukan experience yang aktif.
- Capability menentukan tombol/modul enterprise yang muncul.
- Capability tidak boleh mengubah core rule secara diam-diam tanpa policy eksplisit.
- Feature flag preview boleh dipakai untuk development, tetapi production route harus berbasis plan/addon/capability.

### Layer 4 - Experience Router

Login menentukan user masuk ke dashboard mana.

Flow:

```text
LOGIN
  |
  v
Cek tenant/client
  |
  v
Cek plan
  |
  v
Cek addon/capability
  |
  v
Route dashboard
```

Pseudo:

```python
if has_feature(client, "employee_dashboard_enterprise"):
    return redirect("/dashboard/pegawai-enterprise")

return redirect("/dashboard/pegawai")
```

Target route:

- `/dashboard/pegawai` untuk Employee Standard V1.
- `/dashboard/pegawai-enterprise` untuk Employee Enterprise V2.

Rule:

- V1 tetap menjadi fallback default.
- V2 hanya aktif untuk client yang eligible.
- Query flag seperti `?v=2` hanya untuk preview/internal testing, bukan mekanisme production utama.

### Layer 5 - Frontend Experience

V1 Standard:

```text
/dashboard/pegawai
```

Status:

- Existing.
- Sudah berjalan.
- Jangan diganggu saat V2 dibangun.
- Tetap memakai API shared existing.

V2 Enterprise:

```text
/dashboard/pegawai-enterprise
```

Status:

- Experience baru.
- Security-first.
- Multi-page.
- Menggunakan backend core dan API yang sama.
- Boleh punya komponen, template, CSS, dan JS sendiri.
- Boleh memanggil komponen existing jika reusable dan tidak membuat V1 regress.

Prinsip implementasi:

- Frontend boleh berbeda total.
- Backend core tetap shared.
- Presentation payload boleh khusus V2.
- Business logic tetap berada di core/shared service.

## Product Positioning

V1 terasa:

- Attendance berada sangat dominan.
- Patrol/security operational terasa seperti tambahan.
- Banyak panel dalam satu halaman membuat layar padat.
- Selfie, QR, patrol, leave, communication, dan report bersaing di ruang yang sama.

V2 harus terasa:

- Ini aplikasi kerja satpam.
- Home menjawab "apa yang harus saya lakukan sekarang?"
- Attendance tetap mudah, tapi masuk halaman presensi khusus.
- Patrol, incident, emergency, dan handover muncul sebagai alur utama.
- Emergency/SOS entry terlihat sejak layar utama sebagai navigasi mencolok ke halaman command, bukan tombol submit asli.

## Information Architecture V2

Isi dashboard pegawai V2 mengikuti arah produk dari:

```text
ARCHITECTURE-Security_Guard System-HRIS_Enterprise.md
```

Roadmap ini boleh mengambil konten penuh dari file architecture tersebut saat implementasi detail. Jika terjadi perbedaan, file architecture menjadi referensi konten dan roadmap ini menjadi urutan eksekusi teknis.

### Product Scope V2

Dashboard Employee Enterprise V2 adalah bagian dari `Security Workforce Enterprise Platform` yang menggabungkan:

- HRIS pegawai.
- Absensi security.
- Patroli operasional.
- Guard Tour pengganti device guard tour fisik.
- Incident Management.
- Evidence Gallery.
- AI Smart Analysis.
- Arsip pegawai.
- Payroll dan administrasi.
- Employee Self Service.

Prinsip halaman:

- Mobile first.
- Security-first UI.
- Scalable per halaman.
- Tidak sesak.
- Satu halaman fokus satu tujuan utama.
- Operasional lapangan sebagai identitas utama sistem.
- Absensi menjadi gerbang status `ON DUTY`.
- Guard Tour menjadi fitur premium pengganti device fisik.

### Module Map

Halaman utama dan modul V2:

- Main Employee Dashboard.
- Attendance Page.
- Selfie Validation Page.
- Leave & Permission.
- Attendance Report.
- Emergency Command Center.
- Gate Log & Visitor.
- Handover & Duty Report.
- Incident & Handling.
- Evidence Gallery.
- Guard Tour Mission Control.
- Live Patrol Map.
- Checkpoint Scanner.
- Patrol Investigative Timeline.
- Guard Tour Setup, default disabled untuk employee kecuali di-enable admin.
- HRD Archive & System Center: Profile Archive, Document Vault, HR Service, Payroll & Employment, dan System Settings.

## Design Language

### Light Premium Security Theme

Tema utama untuk dashboard pegawai dan employee self service.

Digunakan pada:

- Dashboard Pegawai.
- Absensi.
- Foto Selfie.
- Perizinan.
- Attendance Report.
- Arsip Pegawai.
- HR & Administrasi.
- Settings.

Karakter visual:

- Cream / warm white.
- Gold / coklat emas.
- Navy line.
- Card glossy.
- Rounded card besar.
- Shadow lembut.
- Layout bersih.
- Premium enterprise feel.

Catatan implementasi:

- Tetap jaga agar UI tidak menjadi dominan cream/gold satu nada.
- Gunakan warna status fungsional: green, amber, red, blue.
- Card besar boleh dipakai untuk ringkasan utama, tetapi halaman operasional tetap dense dan mudah discan.

### Tactical Dark Theme

Tema khusus untuk fitur operasional berat.

Digunakan pada:

- Guard Tour.
- Live Patrol Map.
- Checkpoint Scanner.
- Patrol Investigative Timeline.
- AI Security Intelligence.
- AI Investigation Center.

Karakter visual:

- Dark navy.
- Neon indicator.
- Tactical HUD.
- Tactical map.
- Glow effect secukupnya.
- Realtime monitoring feel.

## Global Navigation Architecture

### Bottom Navigation Mobile

Menu utama mobile:

1. Dashboard
2. Patrol
3. Attendance
4. SOS
5. More / Settings

Karakter:

- Bottom fixed navigation.
- Navy background.
- Gold active indicator.
- Center floating shield button.
- Large touch target.
- Tidak menutup tombol submit halaman.

### Sidebar Dashboard / Tablet

Dashboard Pegawai V2 tidak memakai menu vertikal kiri. Navigasi utama tetap lewat bottom/floating navigation dan tile fasilitas agar experience desktop dan mobile terasa konsisten sebagai command center personal.

## Main Employee Dashboard Content

Tujuan dashboard utama:

```text
Security Guard System
```

Dashboard V2 tidak boleh terasa seperti aplikasi presensi biasa. Home hanya berisi status, ringkasan, navigasi cepat, dan aksi darurat. Form panjang tetap dipisah ke halaman khusus.

### Header

Komponen:

- Logo shield.
- Nama aplikasi.
- Notification.
- Foto profil.
- Hamburger menu.

### Profile Summary

Komponen:

- Foto pegawai.
- Nama pegawai.
- Jabatan.
- Site / Pos.
- Status `ON DUTY` / `OFF DUTY`.

### KPI Card Besar

Grid:

```text
2 x 2
```

Komponen:

1. Patroli Hari Ini
2. Jam Dinas
3. Laporan Kejadian
4. Kehadiran

Rules:

- Card `Patroli Hari Ini` menjadi sinyal security utama.
- Card `Kehadiran` tetap penting karena attendance adalah gerbang duty, tetapi bukan satu-satunya pusat home.
- Jika ada emergency/incident aktif, `Laporan Kejadian` harus naik prioritas visual.

### KPI Card Kecil

Grid:

```text
3 kolom x 3 baris
```

Komponen:

1. Shift Hari Ini
2. Checkpoint
3. Alert Aktif
4. Teman Dinas Online
5. SOS Digunakan
6. Performa Patroli
7. Insiden Bulan Ini
8. Dokumentasi
9. Pelanggaran

Rules:

- Icon wajib.
- Angka/status sangat pendek.
- Label maksimal 2 kata jika memungkinkan.
- Tidak ada paragraf panjang.

### Fasilitas Utama

Grid:

```text
4 kolom x 3 baris
```

Menu:

1. Patrol
2. Attendance
3. Incident Report
4. Handover
5. Duty Notes
6. Documentation
7. Announcement
8. Schedule
9. Team
10. Map
11. History
12. Settings

Rules:

- Icon lebih dominan daripada teks.
- Teks tombol pendek.
- Jangan isi form di card button.
- Button hanya navigasi ke halaman khusus.
- Jangan buat card button SOS/emergency di grid fasilitas; SOS cukup tampil sebagai band dan floating entry.

### SOS / Panic Behavior

Dashboard utama wajib punya emergency/SOS entry yang sangat mencolok di SOS band dan floating navigation, tetapi entry ini bukan panic button asli. Tombol di home hanya membuka halaman Emergency Command Center / Patrol Ops.

Behavior home:

- SOS terlihat tanpa scroll.
- Tap dari home membuka halaman command khusus.
- Home tidak boleh auto-submit emergency.
- Home tidak boleh membuka confirm submit SOS asli.

Behavior halaman command:

- Panic button asli berada di halaman Emergency Command Center / Patrol Ops.
- Tap pertama menampilkan confirm bottom sheet.
- Confirm auto-submit emergency dengan GPS bila tersedia.
- Jika GPS gagal, emergency tetap terkirim dengan marker `GPS unavailable`.
- Setelah sukses tampil status `Emergency terkirim`.
- Tawarkan follow-up foto, voice note, atau catatan jika kondisi aman.

Acceptance:

- SOS entry home mencolok, tetapi bersifat navigasi.
- Panic submit asli hanya tersedia di halaman command.
- Submit asli bisa dikirim maksimal 2 interaksi dari halaman command.
- Tidak bergantung pada user mengisi note.
- Masuk sebagai Patrol Ops emergency/critical incident.

## Page Design Strategy

### Attendance Module

Absensi menjadi gerbang utama status dinas.

Flow:

```text
Belum absen
  -> OFF DUTY
  -> Attendance In
  -> Selfie Validation
  -> GPS Validation
  -> ON DUTY
```

Attendance Page berisi:

- Header dengan back button, logo shield, judul Absensi, notification.
- Employee Card: foto pegawai, nama, jabatan, site, ID Guard.
- Duty Status Card: `ON DUTY` / `OFF DUTY`, shift aktif, jam kerja.
- Readiness Indicator 4 kolom: GPS, Internet, Waktu, Battery.
- Shift Information: lokasi absensi, radius absensi, jam kerja.
- Attendance Action 2 kolom: Attendance In, Attendance Out.

Selfie Validation Page berisi:

- Camera preview full width.
- Face frame.
- Face guide.
- Lighting indicator.
- Readiness status: GPS ready, internet ready, time synced, device status.
- Capture selfie.
- Switch camera.

### Leave & Permission Module

Tujuan:

- Pengajuan izin.
- Pengajuan cuti.
- Pengajuan izin khusus.

Halaman berisi:

- Permission Type: Leave, Permission.
- Permission Form: start date, end date, reason, attachment.
- Submit Action: `Submit Permission`.
- Permission History: tanggal, jenis, status, durasi.

### Attendance Report Module

Tujuan:

- Resume attendance pribadi pegawai.
- Hanya data attendance milik user sendiri.
- Bukan report seluruh pegawai.

Halaman berisi:

- Filter: periode, ringkasan/detail.
- KPI Summary: hadir, telat, tidak hadir, jam kerja, lembur, izin.
- Attendance Chart: grafik kehadiran, distribusi attendance.
- Attendance Detail: check in, check out, durasi, status.

### Patrol Operational Module

Emergency Command Center berisi:

- Panic Button: SOS, Fire, Medical, Criminal, Backup.
- Readiness Status: GPS, Internet, Radio, Battery.
- Quick Notes: catatan, foto, voice note.
- Quick Communication: supervisor, team, radio, chat.
- Active Incident: incident, lokasi, status, PIC.
- Activity Timeline: attendance, patrol, incident, notes.

Gate Log & Visitor berisi:

- Vehicle Form: plat nomor, jenis kendaraan, tujuan, driver.
- Vehicle Documentation: foto kendaraan, waktu, gate position.
- Visitor Activity: masuk, keluar, pending.
- Summary: kendaraan masuk, kendaraan keluar, visitor.

Handover & Duty Report berisi:

- Shift Information: shift sebelumnya, shift berikutnya.
- Area Summary: kondisi area, visitor, incident pending.
- Handover Notes: catatan shift, kendala, pending issue.
- Equipment Checklist: HT, senter, APAR, kunci.
- Documentation: foto, video, lampiran.

Incident & Handling berisi:

- Incident KPI: open, progress, solved.
- Quick Incident Report: security, damage, lost item, accident.
- Active Incident List: judul, lokasi, status, PIC.
- Handling Guide: secure area, documentation, escalation, follow up.

Evidence Gallery berisi:

- Evidence Category: photo, video, audio, document.
- Quick Action: camera, video, audio, upload.
- Evidence Gallery grid thumbnail.
- Storage & Sync: storage usage, cloud sync, upload status.

### Guard Tour Module

Guard Tour adalah digital patrol tracking system dan fitur premium enterprise.

Mission Control berisi:

- Patrol Status: `ON PATROL`, timer, shift.
- Patrol Progress: checkpoint selesai, pending, missed.
- Quick Actions: start patrol, pause, emergency, notes.
- Team Activity: patrol member, last checkpoint, status.

Live Patrol Map berisi:

- Interactive Map: route line, guard marker, checkpoint, incident marker.
- Checkpoint Status: green, yellow, red, blue.
- Floating Action: scan, camera, voice, SOS.

Checkpoint Scanner berisi:

- Scanner Area: QR scanner, NFC, GPS validation.
- Checkpoint Information: area, route, priority, distance.
- Validation Result: GPS accuracy, scan valid, timestamp.
- Evidence Upload: photo, video, notes.
- Checklist: area aman, lampu aktif, CCTV normal.

Patrol Investigative Timeline berisi:

- Patrol Header: route, guard, date, status.
- Investigative Timeline: start patrol, checkpoint, evidence, incident, SOS, finish.
- Route Replay mini tactical map.
- Evidence Stream: photo, video, audio.
- Patrol Analytics: completion, idle time, response.

Guard Tour Setup berisi:

- Route List: route aktif, route nonaktif.
- Route Map: drag checkpoint, route line, route preview.
- Checkpoint Form: nama titik, GPS coordinate, radius validasi, priority, photo.
- Patrol Schedule: shift, hari, random patrol, fixed patrol.
- Validation Rules: GPS validation, fake GPS detection, photo required, checklist required.
- Setup Permission Status: setup enabled / disabled, permission information.

Rule:

- Default employee: setup disabled.
- Jika di-enable admin: employee dapat setup route/checkpoint sendiri.

### Guard Tour Setup Contract - Admin Master

Guard Tour mengikat pada site, bukan pada dashboard tertentu. Struktur data wajib dibaca sama oleh tiga dashboard:

- Admin dashboard adalah master setup Guard Tour.
- Client dashboard adalah kepanjangan tangan admin untuk monitoring dan checkpoint management pada site miliknya.
- Employee V2 adalah kepanjangan tangan operasional untuk memilih route, scan checkpoint, melihat map, dan report personal.
- Client dashboard boleh mengubah setup site secara langsung tanpa approval; perubahan tersimpan di master route/checkpoint yang sama sehingga dashboard admin dan Employee V2 ikut membaca update tersebut.
- Employee V2 tidak boleh langsung mengubah master setup. Pengajuan setup dari Employee V2 masuk sebagai permission `Guard Tour Setup` dan baru diterapkan ke master setelah admin/client approver menyetujui.
- Satu site boleh memiliki beberapa route.
- Satu route wajib memiliki minimal satu checkpoint.
- Setiap tambah route dari admin wajib sekaligus membuat checkpoint awal.
- Tambah checkpoint dari admin wajib memilih salah satu route yang sudah ada pada site tersebut.
- Radius checkpoint admin bersifat otomatis: default 35m, lalu dapat dihitung dari akurasi GPS real perangkat dan dibatasi maksimal 150m.
- Route selector di client dan Employee V2 harus menampilkan route site yang sama dari payload `setup.routes` / patrol status, bukan membuat daftar lokal sendiri.
- Perubahan route/checkpoint dari admin harus langsung menjadi sumber kebenaran untuk Mission Control, Scanner, Map, Report, dan dashboard client.

### AI Smart Analysis Module

Status 2026-05-21: modul ini diparkir dari UI Employee V2. Konsep di bawah tetap sebagai backlog enterprise AI/admin analytics, tetapi tidak muncul di group HRD Archive & System Center.

AI Security Intelligence berisi:

- AI KPI: security score, threat level, patrol coverage, incident today.
- AI Heatmap: high risk area, medium risk, safe area.
- Smart Recommendation: additional patrol, new checkpoint, route adjustment.
- Suspicious Detection: idle too long, missed checkpoint, route anomaly.
- AI Feed realtime log.
- Tactical AI Map: incident, guard, patrol density, hotspot.

AI Investigation & Analytics berisi:

- AI Investigation KPI: compliance, AI score, correlation score.
- AI Patrol Replay: patrol replay, route anomaly, idle analysis.
- Incident Correlation: incident, evidence, time correlation.
- AI Evidence Analysis: photo analysis, video analysis, audio analysis.
- AI Summary generated investigation summary.

### HRD Archive & System Center

Semua halaman pada HRD Archive & System Center berfokus pada:

```text
Data pribadi employee sendiri
```

Fokus utama:

- Input.
- Upload.
- Update pribadi.
- Self service.
- Personal archive.

Bukan:

- Report massal.
- Monitoring employee lain.

Profile Archive berisi:

- Profile Identity: foto profil, nama, jabatan, site, email, nomor HP.
- Employee Snapshot: shift, duty status, archive readiness, dan status employee.

Document Vault berisi:

- Archive Upload: KTP, KK, NPWP, BPJS, sertifikat, kontrak, foto formal.
- Document Status: verified, pending, rejected, expired.
- Archive Timeline: upload history, validation history.
- Storage Summary: storage usage, sync status.

HR Service berisi:

- Administrative Request: request ubah data, request izin, request update rekening.
- Communication Center: pesan HR, pesan supervisor, notifikasi administrasi.

Payroll & Employment berisi:

- Attendance Report pribadi.
- Payroll: slip gaji pribadi, histori gaji pribadi, BPJS pribadi, pajak pribadi.
- Personal Employment Information: status kerja, site, histori penempatan pribadi.
- Personal Equipment: HT, seragam, kartu akses, rompi, senter.

System Settings berisi:

- Account Security: change password, fingerprint, face unlock.
- Device Management: device aktif, last login, logout all device.
- Appearance: theme, font size, density, language.
- Notification: patrol notification, incident alert, SOS alert, payroll alert.
- Device Health: GPS, camera, storage, battery, sync.
- Patrol Preference: battery saving, fake GPS detection, auto capture evidence.
- Help & Support: SOP, FAQ, tutorial, support.
- App Information: version, build, update.
- Logout.

## Data Needed For Home V2

Backend/home payload ideal:

- user summary
- active site
- profile photo
- job title
- guard ID
- shift status
- attendance status today
- duty status `ON DUTY` / `OFF DUTY`
- duty hours
- patrol status today
- checkpoint progress
- active alert count
- open incident count
- emergency status
- SOS usage status
- patrol performance
- incident count this month
- evidence/documentation summary
- violation summary
- team online count
- handover pending
- unread communication count
- leave status
- device/risk status
- last activity
- available facilities/modules based on capability
- guard tour availability
- AI analysis availability
- personal archive status

Endpoint opsi:

- `GET /api/employee/dashboard-v2`
- Atau extend existing dashboard payload server-side.

Recommendation:

- Buat endpoint JSON agar dashboard V2 bisa refresh ringan tanpa reload full page.
- Endpoint dashboard V2 bersifat aggregator/presentation payload.
- Semua action tetap memanggil API shared existing, misalnya attendance check-in/out, leave request, patrol start/submit, dan emergency submit.
- Jangan membuat endpoint action baru hanya karena tombolnya pindah halaman.
- Jika response existing kurang data untuk V2, tambahkan serializer/view-model yang membaca core shared.
- Payload dashboard harus cukup untuk render KPI besar: Patroli Hari Ini, Jam Dinas, Laporan Kejadian, Kehadiran.
- Payload dashboard harus cukup untuk render KPI kecil: Shift Hari Ini, Checkpoint, Alert Aktif, Teman Dinas Online, SOS Digunakan, Performa Patroli, Insiden Bulan Ini, Dokumentasi, Pelanggaran.
- Capability menentukan apakah menu premium seperti Guard Tour, AI Analysis, Evidence, dan Archive muncul.

## Implementation Summary - 2026-05-09

Status teknis: Employee Dashboard V2 Enterprise sudah diimplementasikan sebagai increment paralel tanpa mengganti Dashboard Pegawai V1.

Yang sudah implemented:

- Capability baru: `employee_dashboard_enterprise`.
- Experience route production: `/dashboard/pegawai-enterprise`.
- Preview route internal: `/dashboard/pegawai?v=2` dan `/dashboard/pegawai-v2`.
- Aggregator payload: `GET /api/employee/dashboard-v2`.
- Personal payload: `GET /api/employee/dashboard-v2/personal`.
- Phase 3-6 pages: emergency command center, attendance action, selfie validation, patrol/guard tour.
- Phase 7 page: AI Employee V2 diparkir dari UI; route lama redirect ke Profile Archive.
- Phase 8 page: HRD Archive & System Center untuk profile, document vault, permission, attendance report, payroll summary, communication, schedule, dan settings.
- Phase 9 polish: skip link, focus-visible state, offline banner, safe-area bottom navigation, reduced-motion support, form aria labels, SOS dialog keyboard close, dan regression coverage.
- Add-on control: toggle owner berlabel `Dashboard_v2` di Owner Console mengaktifkan Employee Dashboard V2 secara global. V2 juga aktif jika owner memilih HRIS Enterprise. Client package Pro/Enterprise tidak menjadi gate untuk masuk V2.
- Owner-only tier policy: logic tier/package/subscription/API key yang mengikat client dinonaktifkan. Satu-satunya sumber tier/add-on aplikasi adalah Owner Console.

Core shared yang tetap direuse:

- Attendance: `/api/attendance/checkin`, `/api/attendance/checkout`, `/api/attendance/proof`, `/api/attendance/today`.
- Leave: `/api/leave/request`, `/api/leave/my`.
- Patrol Ops/Emergency: `/api/patrol_ops/create`, `/api/patrol_ops/timeline`.
- Guard Tour: `/api/patrol/start`, `/api/patrol/scan`, `/api/patrol/status`.
- Profile photo: `/api/user/profile_photo`.

File utama yang ditambahkan:

- `templates/dashboard/employee_v2.html`
- `templates/dashboard/employee_v2_page.html`
- `static/css/employee_v2.css`
- `static/js/employee_v2.js`
- `static/js/employee_v2_pages.js`
- `tests/test_employee_dashboard_v2.py`

Batasan increment saat ini:

- Live Patrol Map masih berupa route snapshot ringan, belum realtime map engine.
- AI employee page diparkir dari UI Employee V2; kebutuhan saat ini difokuskan ke arsip, HRD, payroll/employment, dan pengaturan sistem.
- Guard Tour Setup untuk employee tetap default disabled/presentation-only sampai admin memberi permission eksplisit.
- Archive center sudah menampilkan status dan profile photo flow; upload dokumen detail bisa diperluas pada increment berikutnya.

Phase completion:

- Phase 0: Implemented. Audit dan capability foundation sudah ditulis dan route V1 tetap fallback.
- Phase 1: Implemented. Shell dashboard enterprise, login router, preview route, sidebar, topbar, KPI, fasilitas, dan bottom navigation tersedia.
- Phase 2: Implemented. Home memakai payload agregasi dari data profile, attendance, patrol, incident, capability, dan action shared.
- Phase 3: Implemented. SOS memakai bottom sheet, GPS capture, dan Patrol Ops emergency endpoint.
- Phase 4: Implemented. Attendance dipisah ke page khusus dan route `/dashboard/pegawai-enterprise/attendance` menjadi Attendance Action MASUK/PULANG berbasis method config policy/owner override, tetap memakai endpoint attendance shared.
- Phase 5: Implemented. Selfie validation page, camera readiness, capture, switch camera, dan permission state tersedia.
- Phase 6: Implemented. Guard Tour terpisah dari Patrol Operational dan memiliki 5 halaman: Mission Control, Live Patrol Map, Checkpoint Scanner, Patrol Report & Resume, dan Guard Tour Setup.
- Phase 7: Parked for Employee V2 UI. Dua route AI lama tetap tersedia sebagai redirect kompatibilitas ke Profile Archive.
- Phase 8: Implemented. HRD Archive & System Center terdiri dari 5 halaman: Profile Archive, Document Vault, HR Service, Payroll & Employment, dan System Settings.
- Phase 9: Implemented. Field polish, accessibility, offline state, safe-area navigation, dan regression test ditambahkan.
- Add-on gating: Implemented. `Dashboard_v2` masuk Owner Console Tool Builder dan otomatis ikut HRIS Enterprise. Jika owner memilih HRIS Pro tanpa `Dashboard_v2`, pegawai fallback ke dashboard lama.
- Client-bound subscription cleanup: Implemented. Client package/add-on setter dibuat inert, client API key login dinonaktifkan, dan tab subscription diarahkan kembali ke Owner Console.

## Implementation Summary - 2026-05-13

Status teknis: increment Attendance Action security-first sudah dilanjutkan dan diverifikasi.

Yang sudah implemented pada increment ini:

- `/dashboard/pegawai-enterprise/attendance` sekarang merender page key `attendance_check`, sehingga halaman Attendance utama langsung menjadi layar MASUK/PULANG.
- `/dashboard/pegawai-enterprise/attendance/check` tetap tersedia sebagai route kompatibilitas.
- Urutan fasilitas Attendance diperbarui menjadi: `attendance_check`, `page_9` Selfie Validation, `attendance_selfie` Selfie Bank, `attendance_permission`, dan `attendance_report`.
- Menu Attendance internal diperbarui menjadi: Masuk/Pulang, Selfie Validation, Perizinan, Report, dan Selfie Bank.
- Panel placeholder `Attendance Flow / Implementasi bertahap` dihapus dari halaman Attendance.
- Form attendance tidak lagi memakai dropdown metode dan upload file selfie langsung. Metode efektif dikirim sebagai hidden input dari konfigurasi server.
- Payload attendance menambahkan `method_config` berisi `effective_method`, `policy_method`, `owner_method`, source, label, dan detail policy.
- Owner override `attendance_method_policy` dapat memaksa metode `gps`, `gps_selfie`, atau `qr` selama nilainya valid.
- Endpoint proof/check-in/check-out tetap memakai policy attendance shared, tetapi menghormati owner override yang eksplisit.
- GPS+Selfie tanpa live selfie akan mengarahkan user ke Selfie Validation sebelum submit.
- QR attendance menampilkan scanner kamera, menyimpan payload hasil scan, dan mengunci tombol MASUK/PULANG sampai QR terbaca.
- Duty indicator di hero Attendance menampilkan `ON Duty` / `OFF Duty` dan ikut diperbarui setelah submit sukses.
- Bottom nav group arsip disederhanakan menjadi label `HRD` / key `report`, dengan icon archive berwarna putih saat aktif.
- Regression test Employee V2 diperbarui untuk flow Attendance baru, urutan fasilitas baru, owner override method, dan nav parent terbaru.

Verifikasi:

- `pytest tests/test_employee_dashboard_v2.py -q` -> 13 passed.
- `pytest tests/test_attendance_payroll_integration.py -q` -> 22 passed.

## Phase Plan

### Phase 0 - Foundation & Audit Existing Employee Dashboard (Implemented)

Tujuan:

- Menetapkan pondasi multi-experience sebelum membangun UI V2.
- Memetakan semua fitur existing agar tidak hilang.
- Menentukan mana yang masuk home, mana yang pindah halaman.

Tasks:

- Inventaris route login setelah employee berhasil auth.
- Inventaris struktur tenant/client/plan/addon yang tersedia.
- Tentukan capability key: `employee_dashboard_enterprise`.
- Tentukan route production V2: `/dashboard/pegawai-enterprise`.
- Pastikan `/dashboard/pegawai` tetap menjadi Standard V1 dan fallback default.
- Audit `templates/dashboard/employee.html`.
- Audit `static/js/dashboard_employee_mobile.js`.
- Audit route `dashboard_employee`.
- Audit API action shared untuk attendance, leave, patrol, panic/emergency.
- Daftar semua element ID yang dipakai JS.
- Tandai fitur yang dipertahankan, dipindah, atau digabung.

Acceptance:

- Ada keputusan capability untuk mengaktifkan Enterprise V2.
- Ada flow redirect login: Standard V1 vs Enterprise V2.
- V1 tetap fallback jika capability tidak aktif.
- Tidak ada fitur existing yang hilang tanpa keputusan.
- Ada mapping V1 to V2.
- Ada daftar API shared yang wajib direuse.

### Phase 1 - Capability Router & Dashboard V2 Shell (Implemented)

Tujuan:

- Membuat layout home baru tanpa mematahkan V1.
- Membuat routing V2 berdasarkan capability, bukan mengganti route V1.

Tasks:

- Tambah template baru, misalnya `templates/dashboard/employee_v2.html`.
- Tambah CSS/JS scoped baru.
- Tambah route baru `/dashboard/pegawai-enterprise`.
- Tambah route flag atau query `?v=2` hanya untuk preview/internal testing bila dibutuhkan.
- Tambah helper/check capability untuk `employee_dashboard_enterprise`.
- Tambah redirect setelah login berdasarkan capability.
- Buat top app bar.
- Buat header dengan logo shield, nama aplikasi, notification, foto profil, hamburger menu.
- Buat profile summary: foto pegawai, nama, jabatan, site/pos, status duty.
- Buat SOS/panic action.
- Buat KPI besar 2x2 sesuai architecture.
- Buat KPI kecil 3x3 sesuai architecture.
- Buat fasilitas utama 4x3 sesuai architecture.
- Buat bottom navigation 5 tombol: Dashboard, Patrol, Attendance, SOS, More/Settings.
- Buat sidebar tablet/web sesuai architecture.

Acceptance:

- V1 tetap bisa dipakai.
- V2 bisa dibuka untuk preview dan untuk client yang memiliki capability.
- Client tanpa capability tetap masuk `/dashboard/pegawai`.
- Client dengan capability masuk `/dashboard/pegawai-enterprise`.
- Layout mobile tidak overlap.

### Phase 2 - Home Data Integration (Implemented)

Tujuan:

- Home V2 memakai data nyata.
- Home V2 membaca core shared tanpa menduplikasi business logic.

Tasks:

- Buat payload dashboard V2 sebagai aggregator/presentation data.
- Isi profile summary.
- Isi KPI besar: Patroli Hari Ini, Jam Dinas, Laporan Kejadian, Kehadiran.
- Isi KPI kecil: Shift Hari Ini, Checkpoint, Alert Aktif, Teman Dinas Online, SOS Digunakan, Performa Patroli, Insiden Bulan Ini, Dokumentasi, Pelanggaran.
- Isi menu fasilitas utama berdasarkan capability.
- Isi availability untuk Guard Tour, AI Analysis, Evidence, Archive, Payroll, dan Settings.
- Pastikan action button tetap memakai API shared existing.
- Pastikan payload V2 hanya membaca/meringkas data, bukan mengganti rule core.

Acceptance:

- KPI tidak hardcoded.
- Empty state rapi jika data belum ada.
- Attendance, leave, patrol, dan emergency action tetap melewati endpoint shared.
- Tidak ada duplikasi engine attendance/patrol/leave.

### Phase 3 - Panic Button Command Flow (Implemented)

Tujuan:

- Emergency entry jadi fitur visual utama home.
- Panic action asli dipusatkan di halaman command khusus.

Tasks:

- Buat SOS entry mencolok di home dan floating nav sebagai navigasi.
- Reuse backend Patrol Ops emergency.
- Buat confirm bottom sheet di halaman command.
- Auto capture GPS dari halaman command.
- Submit emergency minimal payload dari halaman command.
- Tampilkan status sukses/gagal di halaman command.
- Link ke follow-up incident detail.

Acceptance:

- SOS entry visible tanpa scroll.
- Home tidak mengirim panic asli.
- Panic submit maksimal 2 interaksi dari halaman command.
- Emergency tersimpan dengan marker eksplisit.

### Phase 4 - Split Attendance Into Dedicated Page (Implemented)

Tujuan:

- Attendance tetap penting, tapi tidak membuat home sesak.
- Attendance menjadi gerbang status `ON DUTY`.

Tasks:

- Buat page `Attendance`.
- Pindahkan check-in/check-out controls.
- Buat Employee Card: foto, nama, jabatan, site, ID Guard.
- Buat Duty Status Card: `ON DUTY` / `OFF DUTY`, shift aktif, jam kerja.
- Buat readiness indicator 4 kolom: GPS, Internet, Waktu, Battery.
- Buat shift information: lokasi absensi, radius absensi, jam kerja.
- Buat attendance action 2 kolom: Attendance In, Attendance Out.
- Link dari bottom navigation dan fasilitas utama.

Acceptance:

- Check-in/out existing tetap jalan.
- Signed proof anti-fraud tetap dipakai.
- Setelah attendance valid, status duty berubah menjadi `ON DUTY`.
- Live selfie tetap bekerja.

Update implementasi 2026-05-13:

- Route `/dashboard/pegawai-enterprise/attendance` langsung membuka Attendance Check In / Check Out.
- Route `/dashboard/pegawai-enterprise/attendance/check` tetap aktif sebagai alias kompatibilitas.
- Tombol utama disederhanakan menjadi `MASUK` dan `PULANG`.
- Duty indicator `ON Duty` / `OFF Duty` tampil di hero halaman Attendance dan berubah setelah submit sukses.
- Metode attendance berasal dari `dashboard_v2_payload.attendance.method_config`, bukan pilihan manual pegawai.
- `method_config` mengambil metode efektif dari policy site/client/shift, lalu dapat dioverride oleh owner setting `attendance_method_policy`.
- Untuk `gps_selfie`, user diarahkan ke Selfie Validation jika belum ada live selfie di session storage.
- Untuk `qr`, panel scanner kamera tampil, QR payload readonly, dan tombol MASUK/PULANG terkunci sampai scan berhasil.
- Upload file selfie langsung dari form Attendance dihapus; selfie attendance diarahkan ke flow live Selfie Validation.

Detail prompt :

Tugas: Modifikasi halaman Attendance pada employee v2

Context:
Aplikasi ini adalah Security Operation System. Attendance jangan dibuat seperti absensi HR biasa, tetapi tetap terasa sebagai modul operasional satpam/security: dinas, lokasi, shift, validasi selfie, izin, dan laporan pribadi. Sesuaikan dengan arah desain project yang menonjolkan patroli, alert, checkpoint, dan status dinas sebagai fokus utama. :contentReference[oaicite:0]{index=0}

Instruksi utama:
Refactor halaman Attendance menjadi 4 halaman/sub-page terpisah:
PENTING: harus seritme dengan halaman home.
- biarkan nav top bar dan bottom nav yang sudah 1 shared.

1. Attendance Check In / Check Out
- Fokus untuk absensi masuk dan pulang.
- Tampilkan status dinas hari ini.
- Tampilkan shift aktif, lokasi/site, jam masuk, jam pulang, durasi kerja.
- Button utama:
  - Check In / Masuk
  - Check Out / Pulang
- Tambahkan validasi UI:
  - GPS/location status
  - selfie required indicator
  - shift window status
  - late/ontime badge
- Desain harus premium mobile-first, bukan form kaku. 
- Gunakan card glassmorphism, status pill, gradient, micro interaction, dan animasi ringan.

2. Attendance Selfie Bank
- Halaman khusus bank image selfie absensi.
- Menampilkan arsip selfie selama 1 bulan berjalan.
- Konsep: setelah payroll/gajian selesai, bank image selfie otomatis reset/kosong kembali.
- UI harus menjelaskan:
  - periode selfie aktif
  - total selfie tersimpan
  - selfie check-in/check-out
  - status payroll/reset
- Buat state kosong yang elegan jika data sudah reset.
- Jangan jadikan halaman ini seperti galeri biasa; buat terasa sebagai evidence log/security attendance proof.
- Implementasi lanjutan:
  - route `/dashboard/pegawai-enterprise/attendance/selfie` untuk live capture selfie attendance
  - live selfie disimpan sementara di browser dan dipakai otomatis saat submit GPS+Selfie
  - route `/dashboard/pegawai-enterprise/attendance/selfie-bank` membaca data selfie attendance bulan berjalan
  - bank selfie menampilkan periode aktif, total evidence, check-in/check-out, hash singkat, duplicate/face status, dan empty state reset payroll

3. Attendance Permission / Perizinan
- Halaman pengajuan izin pribadi.
- Jenis izin:
  - izin terlambat
  - izin pulang cepat
  - izin tidak masuk
  - sakit
  - cuti/izin khusus jika sudah ada struktur datanya
- Form harus ringkas dan mobile-friendly.
- Tampilkan riwayat izin pribadi.
- Status izin:
  - pending
  - approved
  - rejected
- Beri badge status yang jelas.
- Jangan tampilkan data employee lain karena ini halaman employee/self-service.
- Implementasi lanjutan:
  - route `/dashboard/pegawai-enterprise/attendance/permission` memakai API leave shared
  - form ringkas dengan pilihan izin terlambat, pulang cepat, tidak masuk, sakit, dan cuti/izin khusus
  - payload halaman menampilkan status izin hari ini, site/shift aktif, total pending/approved/rejected, dan breakdown jenis izin
  - riwayat izin pribadi menampilkan badge status, alasan bersih, waktu request, approver/note, dan link lampiran jika ada
  - submit AJAX refresh riwayat dan counter tanpa reload halaman

4. Attendance Report / Resume
- Halaman laporan dan resume attendance pribadi.
- Tampilkan ringkasan:
  - total hadir
  - total telat
  - total izin
  - total alfa/absen
  - total jam kerja
  - rata-rata jam masuk
- Tampilkan filter periode:
  - minggu ini
  - bulan ini
  - custom range jika sudah tersedia
- Tampilkan list attendance log pribadi.
- Desain report tetap visual, jangan seperti tabel admin yang berat.
- Implementasi lanjutan:
  - route `/dashboard/pegawai-enterprise/attendance/report` menjadi sub-page Attendance khusus resume
  - filter periode tersedia untuk minggu ini, bulan ini, dan custom range
  - payload menghitung hadir, telat, izin/sakit, alfa, working days, total jam kerja dari pasangan check-in/check-out, dan rata-rata jam masuk
  - log pribadi ditampilkan sebagai card duty log dengan IN, OUT, durasi, metode, status lengkap/belum checkout, dan risk label
  - menu Report di Attendance utama sudah aktif dan bottom nav tetap memakai satu icon Attendance

Navigation rule:
- Bottom navigation tetap hanya memiliki 1 icon untuk Attendance.
- Jangan tambahkan 4 icon Attendance di bottom nav.
- Keempat sub-page Attendance harus dimasukkan ke dalam menu/fasilitas utama di halaman home
- Buat 4 menu card/button utama di dalam Attendance:
  1. Masuk / Pulang
  2. Selfie Bank
  3. Perizinan
  4. Report
- Saat user klik salah satu menu, arahkan ke sub-page masing-masing.
- Jika routing belum tersedia, buat struktur route/component yang bersih dan mudah disambungkan.

UI/UX requirement:
- Desain harus premium, modern, eye-catching, mobile-first.
- Hindari layout kaku, terlalu corporate, atau seperti dashboard admin.
- Gunakan pendekatan:
  - glass card
  - soft gradient
  - rounded besar / squircle
  - floating action feel
  - animated hover/press state
  - icon premium
  - badge status yang informatif
- Pastikan konsisten dengan style dashboard security yang sudah ada.
- Jangan merusak floating top bar  dan floating bottom nav existing (yang dipanggil oleh 1 shared)
- Jangan ubah flow halaman lain di luar Attendance kecuali diperlukan untuk routing.

Technical requirement:
- Refactor dengan rapi.
- Pisahkan component jika perlu:
  - AttendanceHome
  - AttendanceCheckInOut
  - AttendanceSelfieBank
  - AttendancePermission
  - AttendanceReport
- Pastikan responsive mobile view.
- Gunakan dummy data hanya jika backend belum tersedia.
- Beri komentar singkat pada bagian yang perlu integrasi API.
- Jangan hardcode berantakan.
- Pastikan build/lint tidak error.

Output yang diharapkan:
- Halaman Attendance utama berisi 4 menu fasilitas.
- Masing-masing menu membuka halaman/sub-page terpisah.
- Bottom nav tetap hanya 1 icon Attendance.
- Tampilan lebih elegan, dinamis, dan sesuai karakter aplikasi Security Satpam.

### Phase 5 - Patrol Operational 

part patrol di bagi 2 yaitu :
Patroli Operational dan Patroli Guard Tur, keduanya posisi concern terpisah,

sekarang Bagian Patroli Operational :
Tugas: Refactor / split halaman Patroli Operational pada halaman employee v2 (Enterprise)

Catatan penting:
JANGAN buat komponen Guard Tour.
Guard Tour terpisah dari skala Patroli Operational.
Jangan gunakan istilah checkpoint, rute patroli, start patrol, finish patrol, atau scan checkpoint di modul ini.

Context:
Aplikasi ini adalah Security Operation System. Modul Patroli Operational harus terasa sebagai pusat aktivitas operasional satpam harian: emergency, gate log, visitor, handover dinas, laporan, insiden, penanganan, dan dokumentasi evidence.

Split halaman Patroli Operational menjadi 5 halaman:

1. Emergency Command Center
- Halaman pusat komando darurat.
- Tampilkan status emergency aktif / normal.
- Tampilkan quick action:
  - Panic Alert
  - Call Supervisor
  - Call Police / Damkar / Ambulance jika tersedia
  - Broadcast Emergency
- Tampilkan emergency log terbaru.
- Gunakan desain tactical command center: alert card, red/orange status, pulse animation, priority badge.

2. Gate Log & Visitor
- Halaman log keluar-masuk gerbang dan tamu.
- Fitur utama:
  - input visitor
  - input kendaraan
  - check-in visitor
  - check-out visitor
  - catatan barang masuk/keluar jika tersedia
- Data yang ditampilkan:
  - nama visitor
  - tujuan
  - jam masuk
  - jam keluar
  - status masih di area / sudah keluar
  - nomor kendaraan / identitas jika tersedia
- UI harus seperti operational gate control, bukan tabel admin berat.

3. Handover & Laporan Dinas
- Halaman serah terima shift dan laporan dinas.
- Fitur:
  - catatan shift berjalan
  - laporan akhir dinas
  - kondisi area
  - pending issue
  - arahan untuk shift berikutnya
- Tampilkan timeline handover.
- Tampilkan status:
  - draft
  - submitted
  - received
  - approved jika tersedia
- Fokus employee/self-service, bukan laporan seluruh pegawai.

4. Insiden dan Penanganan
- Halaman pencatatan insiden operasional dan tindak lanjut.
- Field:
  - kategori insiden
  - lokasi
  - waktu kejadian
  - deskripsi
  - level prioritas
  - tindakan awal
  - status penanganan
  - petugas terkait jika tersedia
- Status:
  - open
  - in progress
  - resolved
  - escalated
- Priority:
  - low
  - medium
  - high
  - critical
- Desain harus terasa sebagai incident response page.

5. Evidence Gallery - Documentation Center
- Halaman pusat dokumentasi evidence.
- Berisi foto/video/dokumen pendukung dari:
  - emergency
  - gate log
  - visitor
  - handover
  - laporan dinas
  - insiden
- Tampilkan berdasarkan:
  - tanggal
  - kategori
  - shift
  - status validasi jika tersedia
- Jangan dibuat seperti galeri biasa.
- Buat seperti documentation center / evidence archive.
- Tambahkan empty state premium jika belum ada evidence.

Navigation rule:
- Bottom navigation tetap hanya 1 icon untuk Patroli Operational.
- Jangan tambahkan 5 icon baru di bottom nav.
- Kelima halaman dimasukkan ke dalam menu/fasilitas utama Patroli Operational.
- Buat 5 menu card/button:
  1. Emergency Command Center
  2. Gate Log & Visitor
  3. Handover & Laporan Dinas
  4. Insiden dan Penanganan
  5. Evidence Gallery
- Klik tiap menu membuka halaman masing-masing.
- Jika routing belum tersedia, buat struktur route/component yang rapi.

UI/UX requirement:
- Premium, tactical, command-center feel.
- Mobile-first.
- Gunakan:
  - glass card
  - gradient accent
  - rounded besar / squircle
  - glowing status badge
  - animated hover/press state
  - timeline log
  - priority badge
  - evidence card
  - operational status indicator
- Hindari layout kaku, flat biasa, atau seperti dashboard admin.
- Sesuaikan dengan desain dashboard utama yang sudah ada di project.

Technical requirement:
- Buat/pisahkan component:
  - PatrolOperationalHome
  - EmergencyCommandCenterPage
  - GateLogVisitorPage
  - HandoverDutyReportPage
  - IncidentHandlingPage
  - EvidenceDocumentationCenterPage
- Gunakan dummy data hanya jika backend/API belum tersedia.
- Beri komentar singkat di area integrasi API.
- Jangan merusak bottom nav existing.
- Jangan ubah halaman lain kecuali perlu routing.
- Pastikan responsive mobile view.
- Pastikan build/lint tidak error.

Output:
- Patroli Operational utama menjadi halaman menu fasilitas.
- 5 sub-page berjalan terpisah.
- Tidak ada Guard Tour.
- Tidak ada checkpoint/scan/rute patroli di modul ini.
- UI harus terlihat modern, premium, tactical, dan cocok untuk aplikasi Security Operation System.


### Phase 6 - Guard Tour Pages (Implemented)

Tugas: Refactor / split halaman Guard Tour Enterprise menjadi beberapa sub-page khusus.

Context:
Guard Tour adalah modul terpisah dari Patroli Operational.
Guard Tour fokus pada:
- checkpoint patroli
- realtime monitoring
- map hidup
- validasi patroli
- route tracking
- patrol analytics
- evidence patroli

Modul ini harus terasa seperti enterprise security patrol system sungguhan, bukan sekadar fitur absensi atau checklist biasa. Desain harus tactical, realtime, premium, mobile-first, dan scalable untuk enterprise security operation. :contentReference[oaicite:0]{index=0}

Split Guard Tour menjadi 5 halaman utama:

1. Mission Control / Patrol Dashboard
2. Live Patrol Map
3. Checkpoint Scanner & Validation
4. Patrol Report & Resume
5. Guard Tour Setup & Configuration

==================================================
PAGE 1 — Mission Control / Patrol Dashboard
==================================================

Fungsi:
Halaman utama monitoring patroli aktif.

Saat user membuka:
Guard Tour → langsung masuk halaman ini.

Tujuan:
- pusat monitoring patroli
- quick overview patroli aktif
- progress checkpoint
- quick action tactical

Komponen:
A. Patrol Status Card
Status:
- ON PATROL
- OFF PATROL
- PAUSED
- EMERGENCY

B. Shift Patrol Info
- nama route
- area patroli
- jam mulai
- estimasi selesai

C. Progress Patrol
- total checkpoint selesai
- progress realtime
- progress bar / ring

D. Patrol Timer
- elapsed time
- countdown

E. Quick Actions
Button:
- mulai patroli
- pause
- emergency
- report cepat

F. Live Activity Timeline
- checkpoint terakhir
- incident
- catatan patroli

G. Active Team
- anggota patroli aktif
- posisi realtime

UI requirement:
Harus terasa:
- mission tracking
- realtime tactical dashboard
- command center operation

==================================================
PAGE 2 — Live Patrol Map
==================================================

Fungsi:
Monitoring realtime:
- posisi guard
- checkpoint
- route patroli
- hotspot area
- incident sekitar

Ini halaman visual utama / selling point aplikasi.

Komponen:
A. Live Interactive Map
Support:
- Google Maps API
- Mapbox
- OpenStreetMap

B. Glowing Checkpoints
Warna status:
- hijau = selesai
- merah = belum
- kuning = pending
- biru = active checkpoint

Tambahkan:
- realtime pulse animation
- glow effect

C. Guard Position Marker
- posisi realtime
- arah gerak

D. Patrol Route Line
- garis route
- estimasi jalur

E. Danger Zone
- hotspot
- restricted area

F. Nearby Incident
- marker insiden realtime

G. Floating Quick Actions
Button floating:
- scan checkpoint
- camera
- SOS
- voice note

UI requirement:
Harus terasa:
- realtime operation map
- futuristic
- live monitoring system

==================================================
PAGE 3 — Checkpoint Scanner & Validation
==================================================

Fungsi:
Halaman validasi checkpoint patroli.

Komponen:
A. QR / NFC Scanner
- scanner fullscreen
- dark mode friendly
- usable malam hari

B. Current Checkpoint Info
- nama titik
- area
- prioritas

C. Validation Status
Status:
- valid
- duplicate
- fake GPS warning
- out of radius

D. Evidence Upload
Upload:
- foto
- video
- voice note

E. Notes
Catatan checkpoint.

F. Environment Checklist
Checklist:
- aman
- lampu hidup
- pintu terkunci
- area bersih

G. Scan History
Riwayat scan terakhir.

UI requirement:
Harus terasa:
- cepat
- minim klik
- usable saat patroli malam
- high visibility

==================================================
PAGE 4 — Patrol Report & Resume
==================================================

Fungsi:
Resume patroli harian / periodik.

Komponen:
A. Patrol Summary KPI
- total checkpoint
- missed checkpoint
- durasi patroli
- route completion

B. Patrol Timeline
- jam
- checkpoint
- status

C. Missed Checkpoint
Checkpoint terlewat.

D. Incident During Patrol
Insiden selama patroli.

E. Patrol Notes
Catatan petugas.

F. AI Recommendation (future placeholder)
Contoh:
- area rawan
- checkpoint abnormal
- jalur tidak optimal

G. Export Report
- PDF
- Excel

UI requirement:
Harus terasa:
- analytic
- audit ready
- enterprise reporting

==================================================
PAGE 5 — Guard Tour Setup & Configuration
==================================================

Catatan:
nantinya Halaman ini khusus digunakan Supervisor/Admin tapi untuk kebutuhan demo buat pegawai bisa setup dulu.
atau system toggle nantinya, Employee biasa default disable, jika ini bisa set-up maka izin di-enable admin.

Fungsi:
Mengatur:
- checkpoint
- route patroli
- geofence
- jadwal patroli

Komponen:
A. Create Patrol Route
- membuat route
- urutan checkpoint

B. Add Checkpoint
Tambah:
- QR
- NFC
- GPS coordinate

C. Map Placement
- drag & drop checkpoint

D. Patrol Schedule
- jam patroli
- shift
- random patrol

E. Geofence Radius
Radius validasi checkpoint.

F. Route Simulation
Preview jalur patroli.

G. Device Binding
Mengikat device patrol tertentu.

UI requirement:
Harus terasa:
- enterprise control center
- map configuration system

==================================================
NAVIGATION RULE
==================================================

- Bottom navigation tetap hanya 1 icon Guard Tour.
- Tambahkan 5 icon baru di facilites 15 dari button ke 11 - ke 15 secara berurutan
- Kelima halaman harus 1 group parent dalam Guard Tour. tapi induk/parentnya page Missin COntrol 

==================================================
UI / UX GLOBAL REQUIREMENT
==================================================

Desain wajib:
- premium
- tactical
- futuristic
- realtime operation feel
- mobile-first
- Sesuaikan dengan desain yang sudah ada

Gunakan:
- glassmorphism
- semi dark tactical gradient
- glow effect
- animated pulse
- floating action button
- rounded besar / squircle
- live indicator
- radar/ring/progress visual
- timeline operational

Hindari:
- layout admin biasa
- tabel berat
- form kaku
- tampilan flat generic

==================================================
TECHNICAL REQUIREMENT
==================================================

Pisahkan component:
- GuardTourHome
- MissionControlDashboardPage
- LivePatrolMapPage
- CheckpointScannerValidationPage
- PatrolReportResumePage
- GuardTourSetupConfigurationPage

Gunakan dummy data jika backend belum tersedia.

Berikan komentar singkat:
- integrasi API
- realtime websocket
- maps integration
- geofence integration

Jangan merusak:
- bottom nav existing
- layout global existing

Pastikan:
- responsive mobile
- smooth animation
- clean routing
- lint/build aman

==================================================
OUTPUT YANG DIHARAPKAN
==================================================

- Guard Tour menjadi modul enterprise terpisah dari patroli operations
- 5 sub-page berjalan sendiri, ada di sekumpulan button facilities 20 pada slot 11-15
- UI terasa seperti aplikasi security patrol enterprise sungguhan.
- Live map menjadi visual utama/selling point aplikasi.
- Tactical realtime operation feel harus dominan.



### Phase 7 - AI Smart Analysis Pages (Parked From Employee V2 UI)

Status 2026-05-21: halaman Employee V2 untuk AI Dashboard dan AI Investigation sudah diparkir dari UI pegawai. Route lama tetap redirect ke `/dashboard/pegawai-enterprise/personal`; kebutuhan Employee V2 saat ini difokuskan ke HRD, arsip, payroll/employment, dan pengaturan sistem.

Tugas: Buat modul AI Smart Analysis sebagai fitur enterprise premium pada aplikasi Security Satpam.

Context:
AI Smart Analysis adalah modul lintas sistem yang membaca:
- patroli operational
- incident
- gate log
- handover
- evidence
- guard tour
- checkpoint
- movement patroli

Lalu seluruh data dirangkum menjadi:
Security Intelligence Center.

Tujuan:
Membuat aplikasi terasa:
- enterprise
- AI-powered
- next generation security platform
- modern security intelligence system

Catatan penting:
JANGAN gunakan style dark tactical seperti Guard Tour.
Gunakan style yang sama dengan dashboard existing:
- clean
- elegant
- modern
- soft premium
- glass ringan
- bright futuristic
- semi corporate modern
- smooth gradient
- jangan horror cyberpunk
- jangan military dark UI

Referensi konsep AI analysis sesuai rancangan sebelumnya. :contentReference[oaicite:0]{index=0}

==================================================
STRUCTURE
==================================================

AI Smart Analysis terdiri dari 2 halaman:

1. Security Intelligence Dashboard
2. AI Investigation & Analytics Center

Bottom nav tetap hanya 1 icon:
AI Analysis / Intelligence.

==================================================
PAGE 1 — Security Intelligence Dashboard
==================================================

Fungsi:
Realtime AI monitoring center.

Fokus:
- AI membaca kondisi realtime
- anomaly detection
- risk monitoring
- recommendation engine
- tactical intelligence

Kesan UI:
- futuristic clean
- premium enterprise
- elegant intelligence center
- modern AI dashboard
- bukan dark hacker style

==================================================
KOMPONEN
==================================================

1. AI Security Score
Menampilkan:
- site security score
- patrol discipline
- response rate
- risk level

Contoh:
Security Score: 87/100

Gunakan:
- circular progress
- soft glow
- premium KPI card

--------------------------------------------------

2. Live Threat Level
AI mendeteksi:
- LOW
- MEDIUM
- HIGH
- CRITICAL

Berdasarkan:
- incident
- missed checkpoint
- abnormal movement
- panic activity

Gunakan:
- animated status indicator
- smooth pulse effect

--------------------------------------------------

3. AI Heatmap
Heatmap area:
- merah = rawan
- kuning = idle
- biru = aman

Bisa berupa:
- mini map
- gradient heat overlay

--------------------------------------------------

4. Smart Patrol Recommendation
AI memberikan rekomendasi:
- route prioritas
- area tambahan patroli
- checkpoint tambahan

Contoh:
"Area parkir timur mengalami peningkatan aktivitas malam."

Gunakan:
- AI recommendation card
- floating suggestion style

--------------------------------------------------

5. Suspicious Activity Detection
AI mendeteksi:
- guard terlalu lama idle
- route abnormal
- checkpoint miss
- patroli terlalu cepat

Gunakan:
- alert card
- warning badge
- expandable insight

--------------------------------------------------

6. Live Guard Behavior Analysis
AI membaca:
- pola gerak
- waktu respon
- kedisiplinan patroli

--------------------------------------------------

7. Emergency Prediction
AI memprediksi:
- area rawan
- kemungkinan incident
- jam rawan

Gunakan:
- predictive graph
- future risk indicator

--------------------------------------------------

8. AI Quick Recommendations
Quick recommendation cards:
- tambah patroli
- cek area tertentu
- kirim backup

--------------------------------------------------

9. Realtime AI Feed
Feed realtime seperti:
08:42 - AI mendeteksi area gudang tidak dipatroli 22 menit

Gunakan:
- realtime timeline
- modern activity feed

--------------------------------------------------

10. Integrated Tactical Map
Map integrasi:
- incident
- route
- hotspot
- patrol density

Map harus:
- clean
- modern
- elegant
- soft glowing marker

==================================================
PAGE 2 — AI Investigation & Analytics Center
==================================================

Fungsi:
Pusat investigasi AI dan audit analytics.

Fokus:
- histori
- forensic analysis
- incident investigation
- audit patroli
- AI generated insights

Target user:
- supervisor
- auditor
- security manager

==================================================
KOMPONEN
==================================================

1. AI Patrol Replay Analysis
AI merangkum:
- pola patroli
- idle time
- missed checkpoint

Gunakan:
- timeline replay
- movement visualization

--------------------------------------------------

2. Incident Correlation
AI menghubungkan:
- incident
- lokasi
- waktu
- guard
- CCTV

Gunakan:
- connection graph
- linked investigation card

--------------------------------------------------

3. AI Evidence Analysis
AI membaca:
- foto
- video
- audio

Future placeholder:
- object detection
- face detection
- crowd detection

--------------------------------------------------

4. Guard Performance Intelligence
AI menilai:
- disiplin
- response
- efektivitas patroli

Gunakan:
- analytics KPI
- ranking insight
- performance radar

--------------------------------------------------

5. Predictive Risk Analysis
AI memprediksi:
- area future incident
- shift rawan
- pola kriminal

Gunakan:
- risk chart
- future trend graph

--------------------------------------------------

6. AI Generated Investigation Summary
Contoh:
"Guard terlambat menuju CP-07 karena adanya keramaian kendaraan di area parkir."

Gunakan:
- AI generated summary card
- expandable detail

--------------------------------------------------

7. Timeline Correlation
AI membuat:
- kronologi otomatis
- urutan kejadian

Gunakan:
- smart investigation timeline

--------------------------------------------------

8. Smart Evidence Timeline
Korelasi AI terhadap:
- foto
- video
- checkpoint
- SOS
- incident

--------------------------------------------------

9. AI Audit Score
Score:
- disiplin patroli
- keamanan site
- kepatuhan SOP

--------------------------------------------------

10. Export AI Report
Generate:
- PDF AI analysis
- executive summary
- incident summary

==================================================
NAVIGATION RULE
==================================================

Bottom navigation:
- tetap hanya 1 icon AI Analysis / Intelligence
- jangan tambah banyak icon

Halaman utama AI:
- menu/card menuju 2 sub-page:
  1. Security Intelligence Dashboard
  2. AI Investigation & Analytics Center

==================================================
GLOBAL UI / UX REQUIREMENT
==================================================

Gunakan style existing dashboard:
- clean premium
- elegant
- soft futuristic
- semi corporate
- modern enterprise

Gunakan:
- glass ringan
- smooth gradient
- floating card
- rounded besar / squircle
- clean typography
- premium icon
- subtle animation
- soft shadow
- modern chart
- elegant AI widgets

Hindari:
- dark military UI
- hacker UI
- cyberpunk merah neon
- tactical dark
- layout terlalu padat
- tabel admin berat

==================================================
TECHNICAL REQUIREMENT
==================================================

Pisahkan component:
- AIAnalysisHome
- SecurityIntelligenceDashboardPage
- AIInvestigationAnalyticsCenterPage

Gunakan dummy data jika backend belum tersedia.

Tambahkan komentar untuk:
- AI API integration
- realtime stream
- analytics engine
- websocket integration

Pastikan:
- responsive mobile
- clean routing
- smooth animation
- lint/build aman

==================================================
OUTPUT YANG DIHARAPKAN
==================================================

- AI Analysis menjadi fitur enterprise premium.
- Terdiri dari 2 halaman besar.
- Style mengikuti dashboard existing (bright premium modern).
- Terasa seperti next generation AI security platform.
- Menjadi salah satu selling point utama aplikasi.

### Phase 8 - HRD Archive & System Center (Implemented) / Arsip, HRD, Payroll, dan Setting

Tugas: Refactor halaman Arsip & Setting menjadi HRD Archive & System Center pada aplikasi Security Satpam.

Status 2026-05-21: group ini menjadi 5 halaman Employee V2: Profile Archive, Document Vault, HR Service, Payroll & Employment, dan System Settings. Dua halaman AI Analysis tidak lagi masuk slot fasilitas Employee V2.

Context:
Setelah evaluasi struktur HRIS + Security Enterprise, halaman:
- Arsip
- Setting
- Administrasi Pegawai
- Payroll
- Request HR
- Dokumen Legalitas
- Asset Personal

ternyata masih satu keluarga/family module.

Karena modul ini bukan sekadar:
- ganti password
- dark mode
- logout

tetapi merupakan:

# Employee Self Service & Personal Archive Center

yang terhubung langsung ke HRIS Central Database.

Pegawai/security wajib dapat:
- upload KTP
- upload KK
- upload sertifikat
- upload dokumen legalitas
- histori administrasi
- request perubahan data
- payroll access
- management akun & device

Referensi struktur dan konsep sesuai rancangan sebelumnya. :contentReference[oaicite:0]{index=0}

==================================================
STRUCTURE FINAL
==================================================

Nama group/module:
# HRD Archive & System Center

Split menjadi 5 halaman utama:

1. Profile Archive
2. Document Vault
3. HR Service
4. Payroll & Employment
5. System Settings

Bottom navigation:
- tetap gunakan 1 icon existing dengan label `HRD`
- jangan menambah banyak icon bottom nav baru

==================================================
PAGE 1 — Profile Archive & Document Vault
==================================================

Fokus:
- identitas pegawai
- arsip digital
- legal document management

Kesan UI:
- clean
- trusted
- aman
- formal
- enterprise
- elegant modern

Konsep:
“Digital Employee Vault”

==================================================
SECTION A — Personal Identity
==================================================

Komponen:

1. Profile Card
Menampilkan:
- foto pegawai
- nama
- ID guard
- jabatan
- site aktif

Gunakan:
- premium profile card
- glass ringan
- elegant identity layout

--------------------------------------------------

2. Change Photo
Fitur:
- upload foto
- selfie verification

--------------------------------------------------

3. Verification Status
Status:
- face verified
- active employee
- BPJS active
- sertifikasi aktif

Gunakan:
- verification badge
- trusted identity indicator

==================================================
SECTION B — Employee Archive Center
==================================================

Komponen besar arsip pegawai.

Kategori dokumen:

1. KTP
- upload
- preview
- expiry monitoring

2. KK
- upload
- update request

3. NPWP

4. BPJS

5. Sertifikat
- Gada Pratama
- Gada Madya
- pelatihan
- safety training

6. Kontrak Kerja
- kontrak aktif
- histori kontrak

7. Foto Diri Formal
- foto ID
- foto seragam

Gunakan:
- document vault layout
- elegant archive card
- modern upload section

==================================================
SECTION C — Document Validation Status
==================================================

Status:
- approved
- pending
- rejected
- expired

Gunakan:
- clean validation badge
- modern verification card

==================================================
SECTION D — Archive Timeline
==================================================

Timeline aktivitas:
- upload sertifikat
- approval HR
- update dokumen

Contoh:
22 Mei - Upload Sertifikat
24 Mei - Approval HR
26 Mei - Update KK

Gunakan:
- elegant activity timeline

==================================================
SECTION E — Storage Usage
==================================================

Menampilkan:
- total arsip
- cloud sync
- pending upload

Gunakan:
- storage progress card
- clean cloud indicator

==================================================
PAGE 2 — HR Service & Payroll Employment
==================================================

Fokus:
Self-service HR modern.

Tujuan:
Pegawai dapat:
- request administrasi
- payroll access
- komunikasi HR
- melihat informasi kerja

Kesan UI:
- service portal
- modern HRIS
- enterprise self-service

==================================================
SECTION A — Payroll & Salary
==================================================

Komponen:

1. Slip Gaji
Status:
- tersedia
- menunggu approval
- pending payroll

2. Cetak Slip Gaji

3. Payroll History
- histori gaji
- periode payroll

4. BPJS & Pajak
- BPJS
- NPWP
- potongan

Gunakan:
- payroll card premium
- salary summary widget

==================================================
SECTION B — Administrative Request
==================================================

Jenis request:
- ubah rekening
- ubah alamat
- ubah nomor HP
- update keluarga
- resign request
- cuti khusus

Form:
- alasan
- upload bukti

Status:
- pending
- approved
- rejected

Gunakan:
- service request card
- clean form experience

==================================================
SECTION C — Communication Center
==================================================

Mini inbox:
- pesan HR
- pesan supervisor
- notifikasi administrasi

Gunakan:
- modern communication feed
- compact inbox card

==================================================
SECTION D — Employment Information
==================================================

Informasi:
- tanggal bergabung
- status kerja
- project aktif
- histori site

==================================================
SECTION E — Asset & Logistic
==================================================

Karena terdapat personal logistic/asset.

Komponen:
- HT/radio
- seragam
- kartu akses
- APD
- inventaris

Gunakan:
- assigned asset card
- logistic item status

==================================================
PAGE 3 — System Settings
==================================================

Fokus:
Pengaturan aplikasi & aksesibilitas.

Kesan UI:
- ringan
- modern
- personal
- elegant

==================================================
SECTION A — Security & Account
==================================================

Komponen:

1. Change Password

2. Biometric Login
- fingerprint
- face unlock

3. Device Management
- device aktif
- logout device lain

4. Session History

Gunakan:
- secure account layout
- trusted security UI

==================================================
SECTION B — Theme & Display
==================================================

Theme:
- light
- dark
- tactical dark

Font Size:
- small
- large

Interface Density:
- compact
- comfortable

Gunakan:
- preview theme card
- modern display selector

==================================================
SECTION C — Notification Settings
==================================================

Toggle:
- patrol
- incident
- payroll
- SOS
- attendance

Gunakan:
- clean toggle list
- grouped notification card

==================================================
SECTION D — Language & Region
==================================================

Pilihan:
- Bahasa Indonesia
- English

==================================================
SECTION E — Device & Patrol Health
==================================================

Komponen:
- GPS Status
- Camera Status
- Fake GPS Detection
- Storage Status
- Offline Sync

Gunakan:
- device health indicator
- operational status card

==================================================
SECTION F — Help & Support
==================================================

Komponen:
- SOP Security
- FAQ
- Hubungi Support
- App Version
- Logout

SOP support:
- PDF
- video

==================================================
NAVIGATION RULE
==================================================

Bottom nav:
- tetap hanya 1 icon group `HRD` existing
- jangan tambah banyak icon

Halaman utama:
HRD Archive & System Center

Sub-menu:
1. Profile Archive
2. Document Vault
3. HR Service
4. Payroll & Employment
5. System Settings

==================================================
GLOBAL UI / UX REQUIREMENT
==================================================

Gunakan style existing dashboard:
- bright premium
- clean
- elegant
- soft futuristic
- enterprise modern

Gunakan:
- glass ringan
- smooth gradient
- floating card
- rounded besar / squircle
- clean typography
- subtle animation
- premium icon
- modern section grouping

Hindari:
- dark tactical
- cyberpunk
- layout Android setting jadul
- admin dashboard berat
- tabel kaku

==================================================
TECHNICAL REQUIREMENT
==================================================

Pisahkan component:
- HRDArchiveSystemCenterHome
- ProfileArchivePage
- DocumentVaultPage
- HRServicePage
- PayrollEmploymentPage
- SystemSettingsPage

Gunakan dummy data jika backend belum tersedia.

Tambahkan komentar:
- HRIS integration
- payroll API
- cloud archive
- document verification
- biometric integration

Pastikan:
- responsive mobile
- smooth animation
- clean routing
- lint/build aman

==================================================
OUTPUT YANG DIHARAPKAN
==================================================

- Arsip & Setting berubah menjadi HRD Archive & System Center.
- Terdiri dari 5 halaman besar.
- Terasa seperti enterprise workforce ecosystem.
- Bukan sekadar halaman setting biasa.
- Menjadi pusat identitas, administrasi, payroll, arsip, dan konfigurasi employee/security.


### Phase 9 - Polish, Accessibility, Regression (Implemented)

Tujuan:

- Siap dipakai field.

Tasks:

- Mobile viewport test.
- Touch target audit.
- Offline/poor network states.
- Camera/GPS permission states.
- Panic flow regression.
- Attendance regression.
- Patrol regression.

Acceptance:

- Tidak ada overlap text.
- Bottom navigation tidak menutup submit button.
- KPI dan button tetap terbaca di mobile kecil.
- Existing tests tetap hijau.

## Mock Content Draft

### Home First Fold

1. Header:
   - Logo shield
   - `Security Guard System`
   - Notification
   - Foto profil
   - Hamburger menu

2. Profile Summary:
   - Foto pegawai
   - Nama pegawai
   - Jabatan
   - Site / Pos
   - Status `ON DUTY` / `OFF DUTY`

3. SOS band:
   - `SOS`
   - Status last emergency jika ada
   - Navigasi mencolok ke Emergency Command Center
   - Tidak mengirim panic/SOS asli dari home

4. KPI besar 2x2:
   - Patroli Hari Ini
   - Jam Dinas
   - Laporan Kejadian
   - Kehadiran

5. KPI kecil 3x3:
   - Shift Hari Ini
   - Checkpoint
   - Alert Aktif
   - Teman Dinas Online
   - SOS Digunakan
   - Performa Patroli
   - Insiden Bulan Ini
   - Dokumentasi
   - Pelanggaran

6. Fasilitas utama 4x3:
   - Patrol
   - Attendance
   - Incident Report
   - Handover
   - Duty Notes
   - Documentation
   - Announcement
   - Schedule
   - Team
   - Map
   - History
   - Settings

7. Bottom navigation:
   - Dashboard
   - Patrol
   - Attendance
   - SOS
   - More / Settings

### Architecture Content Reference

Untuk isi halaman detail, baca file:

```text
ARCHITECTURE-Security_Guard System-HRIS_Enterprise.md
```

Gunakan mapping berikut saat implementasi:

- Attendance Page dan Selfie Validation Page mengambil isi dari section `5. Attendance Module`.
- Leave & Permission mengambil isi dari section `6. Leave & Permission Module`.
- Attendance Report mengambil isi dari section `7. Attendance Report Module`.
- Patrol Operational mengambil isi dari section `8. Patrol Operational Module`.
- Guard Tour mengambil isi dari section `9. Guard Tour Module`.
- AI Smart Analysis mengambil isi dari section `10. AI Smart Analysis Module`.
- HRD Archive & System Center mengambil isi dari section `11. HRD Archive & System Center`.
- Backend service dan data flow tetap mengikuti section `12. Backend Domain Architecture` dan `13. Main Data Flow`, dengan catatan core backend tetap shared sesuai roadmap ini.

## Risks

- Terlalu banyak KPI bisa tetap terasa sesak.
- Bottom navigation bisa menutup submit button.
- Panic button terlalu dekat dengan action biasa bisa rawan mis-tap.
- Memecah halaman terlalu banyak bisa membuat navigasi lambat jika transisi tidak rapi.
- Migrasi V1 to V2 bisa mematahkan ID JS existing.
- Capability routing salah bisa membuat client standard masuk ke experience enterprise.
- Membuat endpoint/action V2 baru terlalu cepat bisa menduplikasi core backend.
- UI V2 bisa tanpa sadar mengubah behavior attendance/patrol jika tidak memakai API shared.
- Scope enterprise terlalu besar jika semua modul architecture dikerjakan sekaligus.
- Tema light premium dan tactical dark bisa terasa tidak konsisten jika token desain tidak disiapkan.

Mitigation:

- Build V2 parallel dulu, jangan langsung replace V1.
- Gunakan scoped JS/CSS baru.
- Gunakan capability key eksplisit untuk mengaktifkan Enterprise V2.
- Jadikan `/dashboard/pegawai` sebagai fallback aman.
- Panic wajib confirm singkat.
- Audit mobile viewport.
- Reuse API existing, hindari rewrite backend besar di awal.
- Tambahkan regression check untuk redirect login Standard vs Enterprise.
- Review setiap endpoint baru: aggregator boleh, duplicate action/core tidak.
- Kerjakan modul enterprise bertahap: dashboard shell, attendance, patrol ops, guard tour, lalu AI/personal center.
- Buat design token untuk light premium security theme dan tactical dark theme.

## Definition Of Done

- Login bisa mengarahkan employee ke Standard V1 atau Enterprise V2 berdasarkan capability.
- `/dashboard/pegawai` tetap aktif sebagai Employee Standard V1.
- `/dashboard/pegawai-enterprise` tersedia sebagai Employee Enterprise V2.
- Dashboard home V2 terasa sebagai aplikasi satpam/security.
- SOS/Panic button ada di halaman utama dan bottom navigation.
- Attendance pindah ke halaman khusus tapi tetap mudah diakses.
- KPI besar 2x2 dan KPI kecil 3x3 berjalan responsive.
- Fasilitas utama 4x3 tersedia sesuai architecture.
- Bottom navigation 5 tombol tersedia di semua halaman V2 mobile.
- Sidebar tablet/web tersedia sesuai architecture.
- Selfie validation, patrol operational, guard tour, incident, evidence, handover, AI, dan personal center bisa dipisah ke halaman sendiri.
- Guard Tour Setup default disabled untuk employee kecuali di-enable admin.
- HRD Archive & System Center hanya menampilkan data pribadi user sendiri.
- Existing attendance anti-fraud tetap aktif.
- Existing patrol ops emergency tetap aktif.
- API attendance, leave, patrol, auth, dan payroll tetap shared.
- Endpoint V2 baru, jika ada, hanya untuk aggregator/presentation payload.
- Tidak ada duplikasi core engine untuk V2.
- Tidak ada regresi flow employee utama.

Di implementasi sekarang, halaman Employee V2 yang terdaftar sebagai route mengikuti urutan fasilitas 20 button.

Pencapaian page berdasarkan fasilitas 20 button:

1.  Check In / Check Out
    Route utama: `/dashboard/pegawai-enterprise/attendance`
    Route kompatibilitas: `/dashboard/pegawai-enterprise/attendance/check`
    Parent bottom nav liquid: `Attendance`
    Catatan: halaman ini sekarang berisi tombol besar `MASUK` dan `PULANG`, readiness, method badge, QR scanner jika metode efektif `qr`, dan redirect ke Selfie Validation jika metode efektif `gps_selfie` belum memiliki live selfie.

2.  Selfie Validation / Page 9
    Route fasilitas: `/dashboard/pegawai-enterprise/selfie`
    Route dalam menu Attendance: `/dashboard/pegawai-enterprise/attendance/selfie`
    Parent bottom nav liquid: `Attendance`
    Catatan: ini sengaja menjadi button ke-2 agar validasi selfie berada tepat setelah Attendance Action.

3.  Attendance Selfie Bank
    Route: `/dashboard/pegawai-enterprise/attendance/selfie-bank`
    Parent bottom nav liquid: `Attendance`

4.  Attendance Permission
    Route: `/dashboard/pegawai-enterprise/attendance/permission`
    Parent bottom nav liquid: `Attendance`

5.  Attendance Report
    Route: `/dashboard/pegawai-enterprise/attendance/report`
    Parent bottom nav liquid: `Attendance`

6.  Emergency Command Center
    Route: `/dashboard/pegawai-enterprise/emergency`
    Parent bottom nav liquid: `Operasi`
    Catatan: ini adalah induk group Patrol Operational/Panic button.

7.  Gate Log & Visitor
    Route: `/dashboard/pegawai-enterprise/patrol/gate`
    Parent bottom nav liquid: `Operasi`

8.  Handover & Laporan Dinas
    Route: `/dashboard/pegawai-enterprise/patrol`
    Parent bottom nav liquid: `Operasi`

9.  Insiden dan Penanganan
    Route: `/dashboard/pegawai-enterprise/patrol/incident`
    Parent bottom nav liquid: `Operasi`

10. Evidence Gallery
    Route: `/dashboard/pegawai-enterprise/patrol/evidence`
    Parent bottom nav liquid: `Operasi`
    Catatan: button 6-10 adalah group Patrol Operational. Group ini terpisah dari Guard Tur dan tidak memakai checkpoint/rute/scan Guard Tour.

11. Mission Control / Patrol Dashboard
    Route: `/dashboard/pegawai-enterprise/guardtur`
    Parent bottom nav liquid: `Guard Tur`
    Catatan: ini adalah induk group Guard Tour.

12. Live Patrol Map
    Route: `/dashboard/pegawai-enterprise/guardtur/map`
    Parent bottom nav liquid: `Guard Tur`

13. Checkpoint Scanner & Validation
    Route: `/dashboard/pegawai-enterprise/guardtur/scanner`
    Parent bottom nav liquid: `Guard Tur`

14. Patrol Report & Resume
    Route: `/dashboard/pegawai-enterprise/guardtur/report`
    Parent bottom nav liquid: `Guard Tur`

15. Guard Tour Setup & Configuration
    Route: `/dashboard/pegawai-enterprise/guardtur/setup`
    Parent bottom nav liquid: `Guard Tur`
    Catatan: button 11-15 adalah group Guard Tour. Group ini terpisah dari Patrol Operational dan memakai parent Mission Control.

16. Profile Archive
    Route: `/dashboard/pegawai-enterprise/personal`
    Parent bottom nav liquid: `HRD`
    Catatan: mulai 2026-05-21, button 16-20 adalah group `HRD Archive & System Center`.

17. Document Vault
    Route: `/dashboard/pegawai-enterprise/personal/documents`
    Parent bottom nav liquid: `HRD`
    Catatan: arsip dokumen, validation status, archive queue, dan storage usage.

18. HR Service
    Route: `/dashboard/pegawai-enterprise/personal/hr`
    Parent bottom nav liquid: `HRD`
    Catatan: administrative request, permission history, dan communication center.

19. Payroll & Employment
    Route: `/dashboard/pegawai-enterprise/personal/payroll`
    Parent bottom nav liquid: `HRD`
    Catatan: attendance report, payroll, employment schedule, asset logistic, BPJS, dan pajak.

20. System Settings
    Route: `/dashboard/pegawai-enterprise/personal/settings`
    Parent bottom nav liquid: `HRD`
    Catatan: account security, display, notification, language, device health, dan support.

Route pendukung yang tetap aktif:

- Home / Dashboard V2: `/dashboard/pegawai-enterprise`
- Preview: `/dashboard/pegawai-v2`
- Preview query flag: `/dashboard/pegawai?v=2`
- Attendance Action / Masuk-Pulang: `/dashboard/pegawai-enterprise/attendance`
- Attendance Action alias lama: `/dashboard/pegawai-enterprise/attendance/check`
- Attendance live selfie capture: `/dashboard/pegawai-enterprise/attendance/selfie`
- Guard Tur Mission Control: `/dashboard/pegawai-enterprise/guardtur`
- Guard Tur Live Patrol Map: `/dashboard/pegawai-enterprise/guardtur/map`
- Guard Tur Checkpoint Scanner: `/dashboard/pegawai-enterprise/guardtur/scanner`
- Guard Tur Patrol Report: `/dashboard/pegawai-enterprise/guardtur/report`
- Guard Tur Setup: `/dashboard/pegawai-enterprise/guardtur/setup`
- AI Security Intelligence Dashboard lama: `/dashboard/pegawai-enterprise/ai` -> redirect ke `/dashboard/pegawai-enterprise/personal`
- AI Investigation & Analytics lama: `/dashboard/pegawai-enterprise/ai/investigation` -> redirect ke `/dashboard/pegawai-enterprise/personal`
- Employee Profile Archive: `/dashboard/pegawai-enterprise/personal`
- Employee Document Vault: `/dashboard/pegawai-enterprise/personal/documents`
- Employee HR Service Center: `/dashboard/pegawai-enterprise/personal/hr`
- Employee Payroll & Employment: `/dashboard/pegawai-enterprise/personal/payroll`
- Employee System Settings: `/dashboard/pegawai-enterprise/personal/settings`
