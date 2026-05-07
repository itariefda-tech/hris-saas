# Roadmap Audit Incident & Emergency Response dalam Patroli Ops

Scope audit: sub-fitur **Incident & Emergency Response** di dalam **Patroli Operasional / Patrol Ops**.

Tidak diaudit:

- Guard Tour checkpoint patrol.
- Attendance umum.
- Payroll.
- Leave.
- Communication/chat umum, kecuali titik yang beririsan dengan incident escalation.

Flow yang diaudit:

```text
Pegawai tap Insiden/Emergency
-> form Patrol Ops incident
-> submit /api/patrol_ops/create
-> patrol_operational_events + patrol_reports
-> critical notification
-> admin monitoring
-> review/resolve
-> client read-only report
-> export/audit trail
```

## 🔴 CRITICAL

### 1. Tombol Emergency belum menjadi panic action

- File: `templates/dashboard/employee.html:501-507`
- File: `static/js/dashboard_employee_mobile.js:1798-1807`
- File: `static/js/dashboard_employee_mobile.js:1029-1031`
- Root cause: tombol `Emergency` hanya mengubah kategori menjadi `incident`, severity menjadi `critical`, mengisi draft note `"Emergency: "`, lalu fokus ke textarea. Request belum terkirim sampai user menekan `Kirim Aktivitas`, dan validasi tetap mewajibkan note.
- Impact operasional: guard yang sedang panik bisa mengira emergency sudah terkirim padahal belum ada data masuk ke server.
- Skenario lapangan: guard tap `Emergency`, lalu harus mengetik/submit manual. Jika device jatuh, sinyal hilang, atau user menutup layar, admin tidak mendapat alert.

### 2. Critical incident tidak mewajibkan GPS atau foto

- File: `app.py:1267-1275`
- File: `app.py:1286-1287`
- File: `static/js/dashboard_employee_mobile.js:1049-1058`
- Root cause: untuk kategori `incident`, backend hanya mewajibkan `note`. `lat/lng` opsional dan foto opsional. Frontend hanya mengirim lokasi jika state GPS sudah tersedia.
- Impact operasional: critical incident bisa dibuat tanpa bukti lokasi dan tanpa bukti visual, sehingga nilai forensik rendah.
- Skenario exploit: pegawai mengirim critical incident dari lokasi lain atau dengan deskripsi minimal tanpa foto/lokasi, lalu sulit diverifikasi.

### 3. Emergency marker hilang karena `event_type="emergency"` bukan opsi select

- File: `templates/dashboard/employee.html:513-520`
- File: `static/js/dashboard_employee_mobile.js:1799-1801`
- File: `app.py:1292-1295`
- Root cause: JS mengisi `patrolOpsEventType.value = "emergency"`, tetapi select `event_type` tidak memiliki option `emergency`. Browser dapat tidak mempertahankan value tersebut, lalu backend fallback `event_type or category`.
- Impact operasional: emergency bisa tersimpan hanya sebagai critical incident biasa, bukan event type emergency yang eksplisit.
- Skenario lapangan: admin melihat `Insiden - CRITICAL`, tetapi tidak tahu itu berasal dari tombol Emergency.

### 4. Critical incident dapat langsung resolved tanpa mandatory review note

- File: `app.py:22457-22467`
- File: `app.py:1442-1454`
- File: `templates/dashboard/admin_patroli_ops.html:432-435`
- Root cause: transisi status mengizinkan `open -> resolved`, dan backend tidak mewajibkan `supervisor_note` untuk critical/resolved. UI selalu menampilkan tombol Review dan Resolve.
- Impact operasional: incident kritis bisa ditutup satu klik tanpa alasan penyelesaian, RCA, atau catatan tindakan.
- Skenario exploit: admin/supervisor keliru menekan `Resolve`; incident final dan tidak bisa dikembalikan karena `resolved` final.

### 5. Critical notification tidak punya SLA/acknowledgement dan bisa silent jika target kosong

- File: `app.py:1327-1328`
- File: `app.py:23230-23256`
- Root cause: critical incident hanya memanggil `_notify_patrol_ops_critical_incident()`, mengirim notifikasi ke user tertentu, lalu audit `CRITICAL_INCIDENT`. Tidak ada ack timer, escalation level, fallback channel, atau validasi target penerima.
- Impact operasional: incident critical bisa "terkirim" dari sisi pegawai tetapi tidak ada supervisor yang benar-benar acknowledge.
- Skenario lapangan: role/site penerima tidak lengkap atau user nonaktif; tidak ada alarm bahwa escalation gagal.

## 🟠 MAJOR

### 1. Admin monitoring Patroli Ops tidak realtime

- File: `templates/dashboard/admin_patroli_ops.html:476-506`
- Root cause: admin load event hanya melalui Apply/action update. Tidak ada polling/websocket khusus critical incident.
- Impact operasional: critical incident bisa telat terlihat jika admin tidak refresh.

### 2. Jalur Patrol Ops incident dan Communication incident belum disatukan

- File: `templates/dashboard/employee.html:638-653`
- File: `templates/dashboard/employee.html:1327-1363`
- File: `app.py:23230-23256`
- Root cause: ada form incident komunikasi yang membuat room follow-up, sementara Patrol Ops critical incident hanya membuat event/report + notification. Tidak ada auto incident room dari Patrol Ops emergency.
- Impact operasional: tim bisa follow-up di channel berbeda; incident emergency tidak otomatis punya ruang koordinasi.

### 3. Tidak ada field SLA response dan resolved timestamp terpisah

- File: `app.py:23176-23218`
- Root cause: update status memakai `reviewed_at` untuk review maupun resolve; tidak ada `acknowledged_at`, `resolved_at`, `response_due_at`, atau `escalation_level`.
- Impact operasional: KPI emergency response tidak dapat dihitung akurat.

### 4. Evidence foto critical incident tidak punya hash/metadata

- File: `app.py:1270-1275`
- Root cause: foto disimpan sebagai path upload, tetapi Patrol Ops incident belum menyimpan hash, device time, GPS accuracy, atau upload metadata.
- Impact operasional: bukti foto lebih sulit dipakai sebagai forensik formal.

### 5. Critical incident tidak dibedakan kuat di export/report

- File: `app.py:1383-1387`
- File: `app.py:1494-1498`
- Root cause: CSV export hanya berisi kolom umum. Tidak ada kolom `is_emergency`, `acknowledged_at`, `resolved_at`, `sla_status`, atau notification delivery.
- Impact operasional: laporan client/admin tidak bisa menunjukkan response quality emergency.

### 6. Admin action tidak men-disable tombol saat update

- File: `templates/dashboard/admin_patroli_ops.html:495-506`
- Root cause: click handler update status tidak mengunci tombol yang sedang diproses.
- Impact operasional: double click review/resolve menghasilkan request paralel; backend CAS menahan sebagian, tetapi UX tetap membingungkan.

## 🟡 MINOR

### 1. Urutan severity kurang operasional

- File: `templates/dashboard/employee.html:528-532`
- Root cause: opsi severity urut `Warning`, `Critical`, `Low`. Untuk insiden lapangan, default dan urutan perlu lebih jelas.
- Impact operasional: user bisa tidak sadar severity yang sedang aktif.

### 2. Label `Kirim Aktivitas` terlalu umum untuk emergency

- File: `templates/dashboard/employee.html:541`
- Root cause: tombol submit tidak berubah menjadi `Kirim Emergency` saat mode emergency aktif.
- Impact operasional: guard tidak mendapat sinyal visual bahwa form sedang dalam mode darurat.

### 3. Client report view-only sudah benar tetapi belum menjelaskan SLA

- File: `static/js/client_dashboard.js:1347-1350`
- Root cause: client melihat `Status: View Only (Official Report)`, tetapi belum ada informasi response/resolve time.
- Impact bisnis: client melihat data, tetapi belum melihat kualitas respons.

## 💡 ROADMAP FIX BERPHASE

### PHASE 1 — Emergency Button Must Submit Safely

Objective:

- Ubah tombol Emergency dari prefill form menjadi panic action yang jelas dan aman.

Root problem:

- Emergency sekarang belum mengirim request.

Target files:

- `templates/dashboard/employee.html`
- `static/js/dashboard_employee_mobile.js`
- `app.py`

Actions:

- [ ] Tambahkan mode `is_emergency` atau `event_type=emergency` yang benar-benar disimpan.
- [ ] Saat tombol Emergency ditekan, tampilkan confirm singkat/non-blocking yang cocok mobile.
- [ ] Kirim minimal payload emergency otomatis jika user konfirmasi.
- [ ] Jika note kosong, backend tetap menerima emergency dengan default note seperti `Emergency signal from field`.
- [ ] Pastikan success/error alert sangat jelas.

Expected outcome:

- Tap Emergency benar-benar membuat event critical di server.

### PHASE 2 — Critical Evidence Requirement

Objective:

- Perkuat bukti critical incident.

Root problem:

- Critical incident bisa tanpa GPS/foto.

Target files:

- `static/js/dashboard_employee_mobile.js`
- `app.py`

Actions:

- [ ] Untuk emergency/critical, frontend otomatis capture GPS sebelum submit.
- [ ] Backend wajib menerima minimal GPS atau mencatat alasan `gps_unavailable`.
- [ ] Foto tetap boleh optional untuk kondisi darurat, tetapi UI harus mendorong upload setelah event terkirim.
- [ ] Simpan `gps_accuracy`, `device_time`, dan `photo_sha256`.

Expected outcome:

- Critical incident punya bukti lokasi/metadata yang lebih kuat.

### PHASE 3 — Escalation, Ack, and SLA

Objective:

- Buat critical incident benar-benar bisa dimonitor sebagai emergency response.

Root problem:

- Notification belum punya acknowledgement/SLA.

Target files:

- `app.py`
- `templates/dashboard/admin_patroli_ops.html`
- `static/js/client_dashboard.js`

Actions:

- [ ] Tambahkan field `acknowledged_at`, `acknowledged_by`, `resolved_at`, `response_due_at`, `escalation_level`.
- [ ] Tambahkan action status `acknowledged`.
- [ ] Critical incident tidak boleh langsung `resolved` tanpa ack dan supervisor note.
- [ ] Hitung SLA status: `waiting_ack`, `ack_late`, `resolved_on_time`, `resolved_late`.
- [ ] Log audit untuk ack dan SLA breach.

Expected outcome:

- Emergency response bisa diaudit dan dijual sebagai SLA operasional.

### PHASE 4 — Realtime Monitoring and Alert Delivery

Objective:

- Pastikan admin/supervisor melihat critical incident tanpa refresh manual.

Root problem:

- Admin Patroli Ops tidak realtime.

Target files:

- `templates/dashboard/admin_patroli_ops.html`
- `app.py`

Actions:

- [ ] Tambahkan polling 10-15 detik khusus jika filter site aktif.
- [ ] Critical incident baru tampil dengan highlight dan alert suara/visual yang bisa dimatikan.
- [ ] Backend return `latest_critical_id`/`unacknowledged_critical_count`.
- [ ] Audit delivery target count; jika target kosong, log `ESCALATION_NO_TARGET`.

Expected outcome:

- Critical incident tidak tenggelam di list biasa.

### PHASE 5 — Incident Coordination Channel

Objective:

- Satukan incident Patrol Ops dengan koordinasi follow-up.

Root problem:

- Patrol Ops critical incident tidak otomatis membuat room koordinasi seperti incident komunikasi.

Target files:

- `app.py`
- employee/admin/client communication UI terkait incident room

Actions:

- [ ] Saat emergency dibuat, auto-create atau link incident room khusus site/incident.
- [ ] Simpan `chat_room_id` pada event/report.
- [ ] Admin melihat tombol `Buka Room Incident`.
- [ ] Client tetap view-only untuk report, bukan room internal jika SOP tidak mengizinkan.

Expected outcome:

- Emergency punya jalur data resmi dan jalur koordinasi yang terhubung.

### PHASE 6 — Reporting and Client Value

Objective:

- Buat report incident berguna secara bisnis.

Root problem:

- Report belum menunjukkan kualitas response.

Target files:

- `app.py`
- `templates/dashboard/admin_patroli_ops.html`
- `static/js/client_dashboard.js`

Actions:

- [ ] Tambahkan kolom CSV: `is_emergency`, `acknowledged_at`, `resolved_at`, `sla_status`, `response_minutes`, `resolution_minutes`.
- [ ] Tambahkan KPI client: critical open, average response, late SLA.
- [ ] Tambahkan filter incident-only/emergency-only.

Expected outcome:

- Client melihat value, bukan hanya daftar kejadian.

## 🚨 FINAL VERDICT

Status sub-scope **Incident & Emergency Response dalam Patroli Ops** saat ini: **LIMITED PRODUCTION**.

Alasan:

- Incident biasa sudah bisa dibuat, masuk report, ditinjau admin, dan dibaca client.
- Critical incident sudah memicu notification dan audit event.
- Namun tombol Emergency belum menjadi panic submit yang benar-benar otomatis.
- Critical incident belum punya SLA acknowledgement, bukti wajib, dan realtime monitoring.
- Resolve critical masih terlalu mudah tanpa catatan wajib.

Prioritas fix pertama:

1. Phase 1 — Emergency Button Must Submit Safely.
2. Phase 3 — Escalation, Ack, and SLA.
3. Phase 4 — Realtime Monitoring and Alert Delivery.
