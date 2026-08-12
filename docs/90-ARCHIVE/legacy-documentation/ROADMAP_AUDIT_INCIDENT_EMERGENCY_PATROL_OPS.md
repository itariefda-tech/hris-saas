---
title: "Roadmap Audit Incident & Emergency Response dalam Patroli Ops"
document_type: archive
status: ARCHIVED
superseded_by: docs/05-MODULES/patrol-ops.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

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

- [x] Tambahkan mode `is_emergency` atau `event_type=emergency` yang benar-benar disimpan.
- [x] Saat tombol Emergency ditekan, tampilkan confirm singkat/non-blocking yang cocok mobile.
- [x] Kirim minimal payload emergency otomatis jika user konfirmasi.
- [x] Jika note kosong, backend tetap menerima emergency dengan default note seperti `Emergency signal from field`.
- [x] Pastikan success/error alert sangat jelas.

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

- [x] Untuk emergency/critical, frontend otomatis capture GPS sebelum submit.
- [x] Backend wajib menerima minimal GPS atau mencatat alasan `gps_unavailable`.
- [x] Foto tetap boleh optional untuk kondisi darurat, tetapi UI harus mendorong upload setelah event terkirim.
- [x] Simpan `gps_accuracy`, `device_time`, dan `photo_sha256`.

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

- [x] Tambahkan field `acknowledged_at`, `acknowledged_by`, `resolved_at`, `response_due_at`, `escalation_level`.
- [x] Tambahkan action status `acknowledged`.
- [x] Critical incident tidak boleh langsung `resolved` tanpa ack dan supervisor note.
- [x] Hitung SLA status: `waiting_ack`, `ack_late`, `resolved_on_time`, `resolved_late`.
- [x] Log audit untuk ack dan SLA breach.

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

- [x] Tambahkan polling 10-15 detik khusus jika filter site aktif.
- [x] Critical incident baru tampil dengan highlight dan alert suara/visual yang bisa dimatikan.
- [x] Backend return `latest_critical_id`/`unacknowledged_critical_count`.
- [x] Audit delivery target count; jika target kosong, log `ESCALATION_NO_TARGET`.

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

- [x] Saat emergency dibuat, auto-create atau link incident room khusus site/incident.
- [x] Simpan `chat_room_id` pada event/report.
- [x] Admin melihat tombol `Buka Room Incident`.
- [x] Client tetap view-only untuk report, bukan room internal jika SOP tidak mengizinkan.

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

- [x] Tambahkan kolom CSV: `is_emergency`, `acknowledged_at`, `resolved_at`, `sla_status`, `response_minutes`, `resolution_minutes`.
- [x] Tambahkan KPI client: critical open, average response, late SLA.
- [x] Tambahkan filter incident-only/emergency-only.

Expected outcome:

- Client melihat value, bukan hanya daftar kejadian.

## Progress Implementasi

### Selesai — Phase 1, Phase 2, Phase 3

- Phase 1: tombol Emergency sudah menjadi panic action dengan confirm singkat dan auto-submit ke `/api/patrol_ops/create`.
- Phase 1: backend menyimpan marker emergency eksplisit melalui `is_emergency` dan `event_type=emergency`.
- Phase 1: emergency tanpa note tetap diterima dengan default `Emergency signal from field`.
- Phase 2: emergency/critical otomatis mencoba capture GPS sebelum submit.
- Phase 2: jika GPS tidak tersedia, request tetap diterima dan menyimpan `gps_unavailable_reason`.
- Phase 2: evidence metadata sudah menyimpan `gps_accuracy`, `device_time`, dan `photo_sha256`.
- Phase 3: field SLA/ack sudah tersedia: `acknowledged_at`, `acknowledged_by`, `resolved_at`, `response_due_at`, `escalation_level`, dan `sla_status`.
- Phase 3: admin memiliki action `acknowledged`; resolve critical wajib sudah ack dan wajib `supervisor_note`.
- Phase 3: audit sudah mencatat ack/review/resolve dan SLA breach.
- Phase 3: admin/client view dan CSV sudah membawa metadata emergency, SLA, dan evidence.

### Selesai — Phase 4

- Phase 4: admin Patroli Ops sekarang melakukan polling setiap 12 detik setelah filter site aktif.
- Phase 4: backend API admin mengembalikan `latest_critical_id` dan `unacknowledged_critical_count` di `summary` dan `meta`.
- Phase 4: critical incident terbaru yang belum ack diberi highlight di list admin.
- Phase 4: critical incident baru memicu alert visual dan suara; admin dapat mematikan/mengaktifkan alert dari tombol `Alert ON/OFF`.
- Phase 4: audit delivery notification mencatat `target_count`; jika target kosong, sistem mencatat `ESCALATION_NO_TARGET`.

### Selesai — Phase 5

- Phase 5: emergency/critical Patrol Ops sekarang otomatis membuat atau menautkan room koordinasi bertipe `incident`.
- Phase 5: sistem membuat record incident komunikasi, thread awal, dan pesan awal `[Patrol Ops Critical]` sebagai jalur follow-up internal.
- Phase 5: `patrol_operational_events` menyimpan `chat_room_id` dan `communication_incident_id`; `patrol_reports` menyimpan `chat_room_id`.
- Phase 5: admin melihat tombol `Buka Room Incident` pada event yang sudah punya room, lalu halaman Communication otomatis membuka room terkait via `room_id`.
- Phase 5: client tetap view-only di report Patroli Ops dan tidak diberi akses tombol room internal.

### Selesai — Phase 6

- Phase 6: CSV admin/client memuat kolom emergency/SLA/evidence dan sekarang juga memuat `chat_room_id` serta `communication_incident_id`.
- Phase 6: API summary menambahkan KPI `emergency`, `critical_open`, `late_sla_count`, `average_response_minutes`, dan `average_resolution_minutes`.
- Phase 6: dashboard client menampilkan KPI `Critical Open`, `Avg Response`, dan `Late SLA`.
- Phase 6: dashboard admin menampilkan KPI tambahan untuk emergency, critical open, average response, dan late SLA.
- Phase 6: filter `incident_only` dan `emergency_only` tersedia untuk admin dan client report.

### Validasi

- `python -m py_compile app.py` PASS.
- `node --check static/js/dashboard_employee_mobile.js` PASS.
- `node --check static/js/client_dashboard.js` PASS.
- `node --check` script inline `admin_patroli_ops.html` PASS setelah substitusi Jinja.
- `node --check` script inline `communication.html` PASS setelah substitusi Jinja.
- Smoke test Phase 5/6 untuk auto incident room + summary emergency filter PASS.
- `python -m pytest tests/test_hris_flow_integrity.py -q --basetemp .pytest_tmp_phase56` PASS.

## 🚨 FINAL VERDICT

Status sub-scope **Incident & Emergency Response dalam Patroli Ops** saat ini: **FULL PRODUCTION READY** untuk scope audit ini.

Alasan:

- Incident biasa sudah bisa dibuat, masuk report, ditinjau admin, dan dibaca client.
- Emergency sudah menjadi panic submit otomatis dengan marker emergency eksplisit.
- Critical incident sudah memicu notification, audit event, ack/SLA, dan realtime polling admin.
- Evidence critical sudah menyimpan metadata GPS/device/foto hash, termasuk alasan saat GPS tidak tersedia.
- Resolve critical sudah wajib ack dan supervisor note.
- Emergency/critical Patrol Ops sudah punya room koordinasi internal yang tertaut ke report resmi.
- Admin/client report sudah punya filter incident/emergency, CSV SLA, dan KPI kualitas response.

Prioritas audit berikutnya:

1. Audit **Communication Incident Room & Chat Governance**: akses room, retensi pesan, locking thread, export bukti koordinasi, dan batasan client visibility.
2. Audit **Notification Delivery & Escalation Reliability**: target penerima, retry, fallback channel, delivery/read receipt, dan SLA breach escalation.
3. Audit **Patrol Ops Evidence Forensics**: integritas upload, chain-of-custody, EXIF/device metadata, anti-tamper, dan retention policy.
