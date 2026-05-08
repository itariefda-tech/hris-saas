# Roadmap Employee Dashboard V2 - Security First

Status: draft mock roadmap.
Tanggal: 2026-05-09.
Scope: redesign dashboard pegawai/satpam, mobile-first, scalable multi-page.
Tujuan utama: dashboard terasa sebagai aplikasi operasional security, bukan aplikasi absensi dengan fitur security tambahan.

## Executive Summary

Dashboard employee V1 sudah kaya fitur, tetapi keluhan utama adalah hirarki produk belum mencerminkan dunia kerja security. Attendance sangat penting, bahkan menjadi jantung sistem, tetapi bukan satu-satunya pekerjaan satpam di lapangan. Untuk perusahaan security, layar pertama harus terasa seperti command center guard: status shift, site, patrol, incident, emergency, handover, komunikasi, dan alert harus menjadi sinyal utama.

Dashboard V2 dirancang sebagai home operasional. Attendance dipindah ke halaman khusus agar prosesnya lebih fokus, aman, dan tidak membuat home terasa sesak. Modul besar seperti selfie, QR scan, patrol checkpoint, panic alert, incident report, handover, dan komunikasi dibuat sebagai halaman tersendiri supaya aplikasi scalable.

Prinsip desain:

- Security-first, attendance-critical.
- Mobile-first untuk satpam lapangan.
- Satu layar utama untuk ringkasan dan aksi cepat.
- Fitur kompleks pindah ke halaman khusus.
- Panic button selalu mudah dijangkau.
- KPI ringkas, jelas, dan tidak terasa seperti dashboard admin.
- Floating action selalu ada di semua halaman.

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
- Emergency/panic button terlihat sejak layar utama.

## Information Architecture V2

### Home

Nama layar: `Security Command`

Fungsi:

- Ringkasan status hari ini.
- KPI operasional.
- Panic button.
- Tombol fasilitas utama.
- Floating action untuk fungsi paling sering/darurat.

Home tidak dipakai untuk form panjang. Home hanya berisi status, ringkasan, dan navigasi cepat.

### Halaman Terpisah

Halaman yang perlu dipisah:

- Attendance
- Live Selfie Attendance
- GPS Attendance
- QR Attendance
- Patrol
- Checkpoint Scan
- Patrol Ops Activity
- Incident Report
- Emergency/Panic Detail
- Handover
- Communication
- Leave/Permit
- Schedule
- Payroll/Slip Ringkas
- Profile & Device
- Help/SOP

## Home Layout Mock

### Top App Bar

Konten:

- Nama guard.
- Site aktif.
- Shift/status tugas.
- Indikator online/offline.
- Mini alert jika ada incident/handover belum selesai.

Contoh struktur:

- Kiri: avatar kecil + nama.
- Tengah: site dan shift.
- Kanan: status koneksi dan notification icon.

### Panic Button

Panic button wajib ada di halaman utama.

Placement rekomendasi:

- Primary panic button besar di area atas home, tepat di bawah top app bar atau dalam hero status band.
- Warna danger yang konsisten.
- Label pendek: `Panic`.
- Sub-label kecil: `Emergency signal`.
- Tap membuka konfirmasi singkat, bukan form panjang.

Behavior:

- Tap pertama: tampil confirm bottom sheet.
- Confirm: auto-submit emergency dengan GPS bila tersedia.
- Jika GPS gagal: tetap kirim emergency dengan marker GPS unavailable.
- Setelah sukses: tampil status `Emergency terkirim`.
- Tawarkan follow-up: tambah foto/catatan jika kondisi aman.

Acceptance:

- Panic terlihat tanpa scroll.
- Bisa dikirim maksimal 2 interaksi.
- Tidak bergantung pada user mengisi note.
- Masuk sebagai Patrol Ops emergency/critical incident.

## KPI Layout

KPI dibagi menjadi 2 tipe:

- KPI card besar.
- KPI card kecil.

### KPI Card Besar

Grid:

- Desktop/tablet: 2 x 2.
- Mobile: 2 kolom x 2 row jika muat; jika sempit boleh 1 kolom stacked.

Jumlah awal: 4.

Rekomendasi KPI besar:

1. Status Tugas
   - `On Duty`, `Belum Check-in`, `Patrol Active`, `Off Duty`
   - Menjadi indikator kerja utama.

2. Patrol Hari Ini
   - Progress checkpoint.
   - Contoh: `6/12 checkpoint`.

3. Incident & Emergency
   - Open incident, emergency sent, unresolved critical.
   - Jika ada emergency aktif, card menjadi paling menonjol.

4. Attendance Status
   - Check-in/check-out status.
   - Tetap besar karena attendance adalah jantung sistem, tetapi bukan satu-satunya fokus home.

### KPI Card Kecil

Grid:

- 3 kolom x 3 row.
- Potensi tambah row jika dibutuhkan.
- Mobile kecil: tetap 3 kolom bila label pendek; fallback 2 kolom jika text tidak muat.

Jumlah awal: 9.

Rekomendasi KPI kecil:

1. Jam Shift
2. Lokasi/GPS
3. Device Trust
4. Handover
5. Task/SOP
6. Chat/Inbox
7. Leave Status
8. Risk Attendance
9. Last Activity

KPI kecil harus punya:

- Icon.
- Angka/status sangat pendek.
- Label maksimal 2 kata.
- Tidak ada paragraf panjang.

## Dashboard Buttons

Button halaman/fasilitas dibagi menjadi 2:

- Button grid di dashboard.
- Floating button yang tampil global.

### Dashboard Button Grid

Grid:

- 4 kolom x 3 row.
- Total awal: 12 tombol.
- Mobile kecil: 3 kolom x 4 row jika 4 kolom terlalu padat.

Tombol awal:

1. Attendance
2. Patrol
3. Scan Checkpoint
4. Incident
5. Activity Log
6. Handover
7. Communication
8. Schedule
9. Leave
10. Payroll
11. SOP
12. Profile

Rules:

- Icon lebih dominan daripada teks.
- Teks tombol pendek.
- Jangan isi form di card button.
- Button hanya navigasi ke halaman khusus.

### Floating Button Global

Jumlah: 5 tombol utama.

Muncul di semua halaman.

Rekomendasi:

1. Home
2. Panic
3. Attendance
4. Patrol/Scan
5. Chat/Communication

Behavior:

- Floating nav tetap ada di bawah layar.
- Panic berada di posisi tengah atau paling menonjol.
- Floating nav tidak menutup tombol submit halaman.
- Pada halaman emergency, Panic berubah menjadi status/active state.

## Page Design Strategy

### Attendance Page

Tujuan:

- Fokus pada presensi.
- Tidak mengganggu home security.

Isi:

- Status check-in/check-out.
- Mode GPS/GPS+Selfie/QR sesuai policy.
- Risk warning yang operasional.
- Tombol check-in/check-out.
- Link ke detail forensic hanya untuk role yang boleh.

Sub-halaman:

- Live Selfie full page.
- GPS confirmation full page.
- QR scan full page.

### Selfie Page

Tujuan:

- Selfie tidak lagi terasa sebagai widget kecil yang sempit.

Isi:

- Camera preview full width.
- Capture button.
- Retake.
- Submit.
- Status live capture/fallback.

### Patrol Page

Tujuan:

- Menjadi alur utama security.

Isi:

- Patrol status.
- Route/checkpoint progress.
- Start/end patrol.
- Next checkpoint.
- Scan action.

### Incident Page

Tujuan:

- Laporan kejadian operasional.

Isi:

- Category.
- Severity.
- Photo.
- GPS.
- Note.
- Submit.

### Handover Page

Tujuan:

- Serah terima shift lebih jelas.

Isi:

- Checklist.
- Notes.
- Open incident summary.
- Photo optional.

### Communication Page

Tujuan:

- Komunikasi field/admin/client.

Isi:

- Inbox.
- Site thread.
- Incident room.
- Announcement.

## Visual Direction

Tema:

- Security operations.
- Tenang, tajam, lapangan, profesional.
- Bukan landing page.
- Bukan admin dashboard padat.

Style:

- Dense but readable.
- High contrast untuk action penting.
- Panic button danger jelas.
- KPI besar punya hierarchy kuat.
- KPI kecil compact.
- Tidak banyak teks instruksi.

Palette:

- Hindari dominasi satu warna.
- Gunakan kombinasi netral gelap/terang, green status, amber warning, red emergency, blue info.
- Jangan dominasi purple/blue gradient.

Icon:

- Gunakan lucide icon jika tersedia.
- Semua action utama harus punya icon.

## Data Needed For Home V2

Backend/home payload ideal:

- user summary
- active site
- shift status
- attendance status today
- patrol status today
- checkpoint progress
- open incident count
- emergency status
- handover pending
- unread communication count
- leave status
- device/risk status
- last activity

Endpoint opsi:

- `GET /api/employee/dashboard-v2`
- Atau extend existing dashboard payload server-side.

Recommendation:

- Buat endpoint JSON agar dashboard V2 bisa refresh ringan tanpa reload full page.

## Phase Plan

### Phase 0 - Audit Existing Employee Dashboard

Tujuan:

- Memetakan semua fitur existing agar tidak hilang.
- Menentukan mana yang masuk home, mana yang pindah halaman.

Tasks:

- Audit `templates/dashboard/employee.html`.
- Audit `static/js/dashboard_employee_mobile.js`.
- Audit route `dashboard_employee`.
- Daftar semua element ID yang dipakai JS.
- Tandai fitur yang dipertahankan, dipindah, atau digabung.

Acceptance:

- Tidak ada fitur existing yang hilang tanpa keputusan.
- Ada mapping V1 to V2.

### Phase 1 - Create Dashboard V2 Shell

Tujuan:

- Membuat layout home baru tanpa mematahkan V1.

Tasks:

- Tambah template baru, misalnya `templates/dashboard/employee_v2.html`.
- Tambah CSS/JS scoped baru.
- Tambah route flag atau query `?v=2` untuk preview.
- Buat top app bar.
- Buat panic button.
- Buat KPI big grid 2x2.
- Buat KPI small grid 3x3.
- Buat dashboard button grid 4x3.
- Buat floating nav 5 tombol.

Acceptance:

- V1 tetap bisa dipakai.
- V2 bisa dibuka untuk preview.
- Layout mobile tidak overlap.

### Phase 2 - Home Data Integration

Tujuan:

- Home V2 memakai data nyata.

Tasks:

- Buat payload dashboard V2.
- Isi KPI attendance.
- Isi KPI patrol.
- Isi KPI incident/emergency.
- Isi KPI handover/communication.
- Isi last activity.

Acceptance:

- KPI tidak hardcoded.
- Empty state rapi jika data belum ada.

### Phase 3 - Panic Button Main Flow

Tujuan:

- Panic action jadi fitur utama home.

Tasks:

- Reuse backend Patrol Ops emergency.
- Buat confirm bottom sheet.
- Auto capture GPS.
- Submit emergency minimal payload.
- Tampilkan status sukses/gagal.
- Link ke follow-up incident detail.

Acceptance:

- Panic button visible tanpa scroll.
- Panic submit maksimal 2 interaksi.
- Emergency tersimpan dengan marker eksplisit.

### Phase 4 - Split Attendance Into Dedicated Page

Tujuan:

- Attendance tetap penting, tapi tidak membuat home sesak.

Tasks:

- Buat page `Attendance`.
- Pindahkan check-in/check-out controls.
- Buat mode selector GPS/GPS+Selfie/QR.
- Buat risk/status summary.
- Link dari floating nav dan dashboard grid.

Acceptance:

- Check-in/out existing tetap jalan.
- Signed proof anti-fraud tetap dipakai.
- Live selfie tetap bekerja.

### Phase 5 - Full Page Selfie, GPS, QR

Tujuan:

- Flow yang butuh fokus punya halaman sendiri.

Tasks:

- Selfie live capture full page.
- GPS confirmation full page.
- QR scanner full page.
- Shared submit state.

Acceptance:

- Tidak ada camera preview kecil yang sesak.
- Error/permission state jelas.

### Phase 6 - Patrol & Checkpoint Pages

Tujuan:

- Patrol menjadi pengalaman utama security.

Tasks:

- Buat Patrol page.
- Buat Checkpoint scan page.
- Tampilkan route progress.
- Integrasi patrol start/submit existing.

Acceptance:

- Guard bisa tahu checkpoint berikutnya.
- Scan tidak bercampur dengan attendance.

### Phase 7 - Incident, Activity, Handover Pages

Tujuan:

- Operasional lapangan terpisah rapi.

Tasks:

- Incident report page.
- Activity log page.
- Handover page.
- Emergency follow-up page.

Acceptance:

- Panic, incident, dan activity tidak saling membingungkan.

### Phase 8 - Communication & Supporting Pages

Tujuan:

- Modul pendukung tetap ada tanpa menyesaki home.

Tasks:

- Communication page.
- Leave page.
- Schedule page.
- Payroll summary page.
- SOP/help page.
- Profile/device page.

Acceptance:

- Semua button grid punya target halaman.
- Floating nav tetap konsisten.

### Phase 9 - Polish, Accessibility, Regression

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
- Floating nav tidak menutup submit button.
- KPI dan button tetap terbaca di mobile kecil.
- Existing tests tetap hijau.

## Mock Content Draft

### Home First Fold

1. Top app bar:
   - `Nama Guard`
   - `Site`
   - `Shift`
   - online/offline

2. Panic band:
   - Big red `Panic`
   - `Emergency signal`
   - status last emergency jika ada

3. KPI besar 2x2:
   - Status Tugas
   - Patrol Hari Ini
   - Incident
   - Attendance

4. KPI kecil 3x3:
   - Shift
   - GPS
   - Device
   - Handover
   - Task
   - Chat
   - Leave
   - Risk
   - Last

5. Button grid 4x3:
   - Attendance
   - Patrol
   - Scan
   - Incident
   - Activity
   - Handover
   - Chat
   - Schedule
   - Leave
   - Payroll
   - SOP
   - Profile

6. Floating nav:
   - Home
   - Panic
   - Attendance
   - Patrol
   - Chat

## Risks

- Terlalu banyak KPI bisa tetap terasa sesak.
- Floating nav bisa menutup submit button.
- Panic button terlalu dekat dengan action biasa bisa rawan mis-tap.
- Memecah halaman terlalu banyak bisa membuat navigasi lambat jika transisi tidak rapi.
- Migrasi V1 to V2 bisa mematahkan ID JS existing.

Mitigation:

- Build V2 parallel dulu, jangan langsung replace V1.
- Gunakan scoped JS/CSS baru.
- Panic wajib confirm singkat.
- Audit mobile viewport.
- Reuse API existing, hindari rewrite backend besar di awal.

## Definition Of Done

- Dashboard home V2 terasa sebagai aplikasi satpam/security.
- Panic button ada di halaman utama dan floating nav.
- Attendance pindah ke halaman khusus tapi tetap mudah diakses.
- KPI besar 2x2 dan KPI kecil 3x3 berjalan responsive.
- Dashboard button grid 4x3 tersedia.
- Floating nav 5 tombol tersedia di semua halaman V2.
- Selfie, GPS, QR, patrol, incident, handover bisa dipisah ke halaman sendiri.
- Existing attendance anti-fraud tetap aktif.
- Existing patrol ops emergency tetap aktif.
- Tidak ada regresi flow employee utama.
