---
title: "Roadmap Attendance Anti-Fraud"
document_type: archive
status: ARCHIVED
superseded_by: docs/05-MODULES/attendance.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Roadmap Attendance Anti-Fraud

Status: Phase 0-9 implemented.
Tanggal audit: 2026-05-08.
Scope sumber: `Attendance_Anti-Fraud_Audit_Scope.md`.
Area: attendance check-in/check-out, GPS, selfie, QR, device, forensic, risk scoring.

## Executive Summary

Sistem attendance sudah punya fondasi operasional yang cukup baik: user wajib login, wajib punya employee master, wajib punya assignment aktif, site harus aktif, policy attendance sudah mengatur GPS/QR/selfie, server timestamp sudah menjadi sumber waktu utama, dan QR attendance sudah memakai HMAC/windowed payload.

Gap terbesar ada pada trust boundary. Untuk GPS dan GPS+Selfie, server masih menerima payload client biasa: `lat`, `lng`, `accuracy`, `device_time`, `method`, dan file selfie. CSRF membantu melindungi form dari cross-site request, tetapi belum membuktikan bahwa payload attendance dibuat dari flow UI yang valid, belum mengikat request ke nonce/action/method/site/assignment, dan belum memberi proteksi kuat terhadap request forging atau coordinate injection.

Prioritas implementasi yang paling berdampak:

1. Signed attendance proof untuk GPS/GPS+Selfie.
2. Selfie hash dan duplicate detection.
3. Device binding/anomaly.
4. GPS accuracy, device time skew, impossible travel.
5. Forensic visibility dan risk scoring yang bisa dipakai admin/client.

## Evidence Map

Kode yang diaudit:

- `app.py`
  - `attendance_checkin`
  - `attendance_checkout`
  - `_create_attendance_record`
  - `_within_site_radius`
  - `_site_location_metrics`
  - `_build_qr_payload`
  - `_validate_qr_data`
  - `_advanced_geo_anomaly`
  - `_advanced_anomaly_report`
  - `_log_audit_event`
  - schema `attendance`
- `static/js/dashboard_employee_mobile.js`
  - `getLocation`
  - `ensureLocation`
  - `submitAttendance`
  - selfie file handling
  - QR camera scan
- `static/js/dashboard_employee.js`
  - legacy/desktop attendance submit path
- `templates/dashboard/employee.html`
  - input selfie `accept="image/*" capture="user"`
  - hidden GPS/QR/selfie fields

Kontrol yang sudah ada:

- Server-side role check untuk employee.
- Employee master dan active assignment wajib.
- Site aktif wajib.
- Policy `allow_gps`, `allow_qr`, `require_selfie` sudah di-resolve.
- Server timestamp dipakai untuk `date`, `time`, `created_at`.
- `device_time` dari client hanya disimpan sebagai metadata.
- GPS radius validation sudah ada.
- `lat`, `lng`, `gps_distance_m`, `inside_radius_flag`, `near_radius_flag`, `suspicious_location_flag`, `accuracy`, `policy_snapshot` sudah disimpan.
- Audit log menyimpan IP dan user agent untuk event check-in/check-out.
- QR attendance memakai HMAC, action, site, expiry window.
- Advanced anomaly report sudah mendeteksi `short_session`, `identical_location`, `repeated_qr`, dan `outside_radius`.

Gap utama:

- GPS/GPS+Selfie belum memakai signed proof/nonce.
- Attendance belum menyimpan `selfie_sha256`.
- Duplicate selfie detection belum ada.
- Accuracy GPS belum dipakai sebagai rule.
- Device time delta belum dihitung.
- Impossible travel/suspicious speed belum ada.
- Device binding/trusted device belum ada.
- Failed attempt forensic belum lengkap.
- Risk score anti-fraud belum melekat ke record attendance.
- Admin/client view belum mengekspos semua metadata forensic.

## Findings

### Critical - GPS/Selfie Attendance Request Bisa Diforge Dengan Payload Biasa

Status: missing control.

Attack vector:

- Request dibuat manual via Postman/cURL/browser devtools.
- Payload `lat/lng`, `method`, `device_time`, dan selfie diubah tanpa proof tambahan.
- `method=gps` bisa dipilih untuk menghindari selfie bila policy/site memungkinkan.

Evidence:

- `attendance_checkin` dan `attendance_checkout` menerima `request.form` dan `request.files`.
- QR punya `_validate_qr_data`, tetapi GPS/GPS+Selfie belum punya proof setara.

Impact:

- Coordinate injection dan remote attendance lebih mudah.
- CSRF tidak cukup untuk membuktikan payload dibuat dari flow attendance yang valid.

Fix target:

- Signed attendance proof HMAC dengan nonce/expiry.

### High - Selfie Attendance Belum Punya Hash dan Duplicate Detection

Status: missing control.

Attack vector:

- Foto lama dipakai ulang.
- Foto yang sama dipakai lintas akun.
- Selfie dari galeri tetap lolos selama file image.

Evidence:

- Attendance menyimpan `selfie_path`, tetapi schema belum memiliki `selfie_sha256`.
- Patrol scan sudah memiliki `selfie_sha256`, sehingga pola lokal sudah ada dan bisa diadaptasi.

Impact:

- Replay selfie sulit dideteksi.
- Investigasi fraud hanya mengandalkan file path dan review manual.

Fix target:

- Tambahkan `attendance.selfie_sha256`.
- Hash selfie saat check-in/check-out.
- Duplicate detection same employee dan cross employee.

### High - Device Binding Belum Ada

Status: missing control.

Attack vector:

- Titip absen dengan device lain.
- Device sharing antar employee.
- Akun berpindah HP tanpa sinyal risiko.

Evidence:

- Tidak ditemukan `attendance_devices`, `trusted_devices`, `device_id`, atau fingerprint attendance.
- Audit log menyimpan user agent/IP untuk event, tetapi belum menjadi model trusted device.

Impact:

- Fraud titip absen tetap relatif mudah.
- Admin/client tidak punya visibility device history.

Fix target:

- Trusted device table.
- Device fingerprint konservatif.
- Flag `new_device`, `device_changed`, `device_shared`.

### High - GPS Accuracy dan Impossible Travel Belum Dinilai

Status: partial.

Attack vector:

- Fake GPS dengan akurasi buruk.
- Coordinate injection yang berpindah lokasi mustahil.
- GPS drifting dekat radius dipakai berulang.

Evidence:

- `accuracy` disimpan, tetapi belum dipakai sebagai threshold.
- `gps_distance_m` dan radius flags sudah ada.
- Belum ada speed/travel comparison antar attendance terakhir.

Impact:

- Lokasi palsu yang masih masuk radius bisa tampak normal.
- Loncat lokasi tidak realistis belum terdeteksi.

Fix target:

- Accuracy threshold.
- Device time/server time delta.
- Impossible travel/suspicious speed detector.

### Medium - Live Camera Enforcement Belum Ada

Status: partial.

Attack vector:

- Selfie dari galeri.
- Foto lama diedit/di-upload.

Evidence:

- UI memakai file input `accept="image/*" capture="user"`.
- `capture` adalah hint browser, bukan enforcement.
- Backend hanya validasi MIME image.

Impact:

- Selfie tidak selalu bukti live presence.

Fix target:

- Mode strict live capture via `getUserMedia` + canvas blob.
- Fallback file input tetap ada untuk device lama, tetapi diberi risk flag.

### Medium - Forensic Attendance Belum Lengkap di Record/View

Status: partial.

Evidence:

- Record attendance punya banyak metadata GPS.
- Audit log punya IP/user agent.
- Tetapi attendance record belum punya IP/user agent/device id/selfie hash/risk score.
- `_attendance_live` hanya menampilkan ringkasan basic.

Impact:

- Investigasi admin/client butuh gabung data manual.
- Export belum cukup untuk bukti fraud enterprise.

Fix target:

- Tambahkan metadata forensic ke attendance atau table pendamping.
- Tampilkan forensic fields di admin/client report.

### Medium - Risk Scoring Anti-Fraud Belum Melekat Ke Attendance

Status: partial.

Evidence:

- `_advanced_anomaly_report` sudah rule-based, tetapi hasilnya report-level.
- Belum ada `risk_score`, `risk_level`, atau `risk_flags_json` per attendance row.

Impact:

- Fraud signal tidak persist sebagai status record.
- Dashboard sulit memprioritaskan review.

Fix target:

- Risk engine kecil saat insert attendance.
- Simpan risk snapshot.
- Admin/client review workflow.

## Implementation Status

Implemented pada 2026-05-08:

- Phase 0 baseline/regression tests untuk attendance proof, selfie duplicate, GPS/time flags.
- Phase 1 signed attendance proof untuk GPS/GPS+Selfie.
- Phase 2 `attendance.selfie_sha256` dan duplicate selfie detection.
- Phase 3 GPS accuracy parsing, device time skew, coordinate range validation, impossible travel/suspicious speed flags.

Implemented pada 2026-05-09:

- Phase 4 device binding minimal:
  - table `attendance_devices`
  - `device_hash`, `user_agent_hash`, `new_device_flag`, `device_shared_flag`
  - frontend mengirim metadata non-sensitif: platform, timezone, language, screen bucket, app mode
- Phase 5 live selfie capture mode:
  - frontend mencoba `getUserMedia` facing user saat submit GPS+Selfie
  - hasil kamera dikirim sebagai blob dengan `selfie_capture_mode=live_capture`
  - fallback file input tetap tersedia dan diberi `gallery_selfie_fallback_flag`
  - backend menyimpan `selfie_capture_mode`, `selfie_captured_at`, dan `selfie_upload_delta_seconds`
- Phase 6 risk engine minimal:
  - `risk_score`, `risk_level`, `risk_flags_json`
  - risk flags awal untuk GPS buruk, device time skew, impossible travel, duplicate selfie, new/shared device, near/outside radius, fallback selfie file input
  - `_advanced_anomaly_report` membaca risk snapshot dari attendance record
- Phase 7 forensic dashboard/export:
  - `_attendance_live` membawa forensic fields untuk admin/client view
  - admin attendance menampilkan risk, GPS accuracy/distance, device flag, dan face/selfie status
  - CSV admin/client mengekspor evidence anti-fraud
  - endpoint `GET /api/attendance/forensic/<id>` menyediakan detail forensic record
  - advanced export menambah `report_type=attendance_forensic`
- Phase 8 face match basic:
  - kolom `face_match_score`, `face_match_status`, `face_match_reason`
  - exact reference selfie hash menghasilkan `match`
  - optional image average hash dipakai jika Pillow tersedia
  - jika engine gambar tidak tersedia, status aman menjadi `not_checked`
  - mismatch/low-quality menjadi risk signal, bukan auto reject
- Phase 9 operational policy dan human review:
  - policy anti-fraud per scope menambah threshold GPS, strict proof flag, selfie capture policy, new device policy, dan high risk behavior
  - `attendance.review_status`, `high_risk_action`, reviewer, note, dan timestamp review
  - high-risk bisa tetap allowed, masuk pending review, atau ditandai rejected sesuai policy
  - endpoint `POST /api/attendance/forensic/<id>/review` untuk mark valid/suspicious/rejected/pending/open
  - client policy UI menampilkan kontrol anti-fraud operasional
  - forensic detail/export menyertakan review status dan catatan

File yang berubah:

- `app.py`
- `static/js/dashboard_employee_mobile.js`
- `static/js/dashboard_employee.js`
- `static/js/client_dashboard.js`
- `templates/dashboard/admin_attendance.html`
- `templates/dashboard/client.html`
- `tests/test_attendance_payroll_integration.py`
- `docs/roadmap/roadmap_attendance_anti_fraud.md`

Verifikasi:

- `python -m pytest tests\test_attendance_payroll_integration.py -q` -> 22 passed.
- `python -m pytest tests\test_hris_flow_integrity.py -q` -> 22 passed.
- `python -m py_compile app.py`
- `node --check static\js\dashboard_employee_mobile.js`
- `node --check static\js\dashboard_employee.js`
- `node --check static\js\dashboard_admin.js`
- `node --check static\js\client_dashboard.js`
- `python -m pytest -q` -> 73 passed, 13 failed di area subscription/API access/client portal/communication yang berada di luar scope attendance anti-fraud saat ini.

## Roadmap Implementasi

### Phase 0 - Safety Net dan Baseline Audit Tests

Status: implemented.

Tujuan:

- Mengunci behavior saat ini sebelum hardening.
- Membuat test yang membuktikan gap dan mencegah regresi.

Tasks:

- Tambahkan test untuk successful GPS check-in/check-out existing behavior.
- Tambahkan test bahwa QR signed valid diterima dan QR invalid ditolak.
- Tambahkan test bahwa GPS/GPS+Selfie saat ini belum butuh proof, sebagai baseline yang nanti diubah.
- Tambahkan fixture attendance dengan lat/lng/accuracy/device_time.
- Tambahkan test `_advanced_anomaly_report` untuk outside radius dan identical location.

Acceptance criteria:

- Test baseline hijau sebelum perubahan hardening.
- Semua perubahan fase berikutnya punya test regresi.

Files likely touched:

- `tests/test_attendance_payroll_integration.py`
- `tests/test_hris_flow_integrity.py`
- `app.py`

### Phase 1 - Signed Attendance Proof

Status: implemented.

Tujuan:

- Menutup request forging sederhana untuk GPS/GPS+Selfie.
- Menyamakan prinsip security GPS attendance dengan QR HMAC.

Backend tasks:

- Tambahkan secret resolver `_attendance_proof_secret`.
- Tambahkan builder `_build_attendance_proof(user, assignment, site, action, method)`.
- Tambahkan validator `_validate_attendance_proof`.
- Proof payload minimal:
  - prefix, window_ts, nonce, user_id, assignment_id, site_id, action, method, signature
- Bind proof ke:
  - user login
  - assignment aktif
  - site aktif
  - action `checkin`/`checkout`
  - method `gps`/`gps_selfie`
  - short expiry window
- Tambahkan endpoint `GET /api/attendance/proof?action=checkin&method=gps_selfie` atau embed proof pada status payload employee.
- Tambahkan failed attempt audit untuk proof invalid/expired.

Frontend tasks:

- `dashboard_employee_mobile.js` meminta proof sebelum submit.
- FormData menambahkan `attendance_proof`.
- Refresh proof saat method/action berubah.
- Jika proof gagal, tampilkan pesan operasional.

Acceptance criteria:

- GPS/GPS+Selfie tanpa proof ditolak.
- Proof expired ditolak.
- Proof check-in tidak bisa dipakai checkout.
- Proof method `gps` tidak bisa dipakai untuk `gps_selfie`.
- Proof site/assignment lain ditolak.
- QR flow tetap berjalan.

Implementation notes:

- Proof menggunakan prefix `ATTPRF`, HMAC, nonce, action, method, user, assignment, site, dan window 5 menit.
- Nonce disimpan di `attendance_proof_nonces` dan ditandai `used_at` saat dipakai.
- Endpoint `GET /api/attendance/proof?action=...&method=...` mengeluarkan proof untuk GPS/GPS+Selfie.
- Frontend mobile dan legacy mengambil proof sebelum submit attendance.

Priority: Critical.

### Phase 2 - Selfie Hash dan Duplicate Detection

Status: implemented.

Tujuan:

- Mendeteksi foto lama/replay selfie.
- Menambah bukti forensic murah dengan impact besar.

Schema tasks:

- Tambahkan kolom:
  - `attendance.selfie_sha256 TEXT`
  - `attendance.selfie_duplicate_flag INTEGER DEFAULT 0`
  - `attendance.selfie_duplicate_scope TEXT`

Backend tasks:

- Hitung `_upload_sha256(selfie_file)` sebelum `_save_upload`.
- Simpan hash ke attendance.
- Tambahkan helper duplicate lookup:
  - same employee, previous dates/actions
  - cross employee pada client/site yang sama
- Jangan auto reject pada fase awal.
- Tambahkan risk flag:
  - `duplicate_selfie_same_employee`
  - `duplicate_selfie_cross_employee`

Frontend tasks:

- Tidak perlu perubahan besar.
- Tambahkan copy notifikasi jika server mengembalikan warning/risk.

Reporting tasks:

- Tampilkan duplicate selfie di anomaly report.
- Tambahkan filter/export duplicate selfie.

Acceptance criteria:

- Selfie identik berulang menghasilkan flag.
- Duplicate lintas employee menghasilkan flag lebih tinggi.
- Hash tidak rusak oleh proses save file.
- Existing attendance tanpa selfie tetap valid sesuai policy.

Implementation notes:

- Kolom `attendance.selfie_sha256`, `selfie_duplicate_flag`, dan `selfie_duplicate_scope` ditambahkan.
- Hash dihitung sebelum `_save_upload`.
- Scope duplicate awal: `same_employee` dan `cross_employee`.

Priority: High.

### Phase 3 - GPS Integrity dan Device Time Skew

Status: implemented.

Tujuan:

- Mengurangi fake GPS dan backdate manipulation.
- Memisahkan hard reject vs risk flag untuk kondisi lapangan.

Schema tasks:

- Tambahkan kolom:
  - `gps_accuracy_m REAL`
  - `poor_accuracy_flag INTEGER DEFAULT 0`
  - `device_time_delta_seconds INTEGER`
  - `device_time_skew_flag INTEGER DEFAULT 0`
  - `impossible_travel_flag INTEGER DEFAULT 0`
  - `suspicious_speed_kmh REAL`

Backend tasks:

- Parse `accuracy` ke angka.
- Config default threshold, misalnya:
  - warning: >100m
  - high risk: >250m
- Parse `device_time` ke UTC.
- Hitung delta `device_time` vs `created_at`.
- Flag delta besar:
  - >5 menit: medium
  - >30 menit: high
- Ambil attendance lokasi terakhir employee.
- Hitung speed antar record.
- Flag impossible travel, bukan auto reject pada fase awal.
- Validasi coordinate range:
  - latitude -90..90
  - longitude -180..180

Frontend tasks:

- Kirim accuracy sebagai angka konsisten.
- Jangan reuse lat/lng stale terlalu lama tanpa refresh.
- Tambahkan timestamp location capture.

Acceptance criteria:

- Accuracy buruk tersimpan dan diberi risk.
- Device time maju/mundur ekstrem diberi flag.
- Loncat lokasi mustahil menghasilkan flag.
- False positive tetap bisa direview manual.

Implementation notes:

- Kolom `gps_accuracy_m`, `poor_accuracy_flag`, `device_time_delta_seconds`, `device_time_skew_flag`, `impossible_travel_flag`, dan `suspicious_speed_kmh` ditambahkan.
- Latitude/longitude di luar range valid ditolak.
- Accuracy >100m diberi `poor_accuracy_flag`.
- Device time skew >5 menit diberi `device_time_skew_flag`.
- Kecepatan antar attendance >120 km/jam diberi `impossible_travel_flag`.

Priority: High.

### Phase 4 - Device Binding dan Session Anomaly

Status: implemented minimal.

Tujuan:

- Mengurangi titip absen dan device sharing.
- Memberi visibility device kepada admin/client.

Schema tasks:

- Tambahkan table `attendance_devices`:
  - id
  - user_id
  - employee_email
  - device_hash
  - user_agent_hash
  - platform
  - timezone
  - first_seen_at
  - last_seen_at
  - trusted_status
  - approved_by_user_id
- Tambahkan attendance fields:
  - `device_hash`
  - `new_device_flag`
  - `device_shared_flag`

Backend tasks:

- Build fingerprint konservatif dari request headers + client hints yang dikirim frontend.
- Jangan simpan fingerprint mentah yang terlalu invasif; pakai hash.
- Mark device pertama sebagai pending/trusted sesuai policy.
- Flag device baru.
- Flag device sama dipakai banyak employee.
- Tambahkan login/session anomaly dari `login_attempts` + attendance metadata.

Frontend tasks:

- Kirim device metadata non-sensitif:
  - timezone
  - platform
  - language
  - screen bucket
  - app mode/capacitor marker bila ada

Acceptance criteria:

- Attendance dari device baru diberi flag.
- Device sama untuk dua employee diberi flag.
- Admin/client bisa melihat device history.
- Ada workflow approval/mark trusted.

Implementation notes:

- Table `attendance_devices` ditambahkan dengan unique key per `employee_email + device_hash`.
- Fingerprint dibuat dari user-agent dan metadata frontend non-sensitif, lalu disimpan sebagai hash.
- Record attendance menyimpan `device_hash`, `user_agent_hash`, `new_device_flag`, dan `device_shared_flag`.
- Device pertama/baru masuk sebagai `trusted_status='pending'`.
- Workflow approval/mark trusted masih perlu UI lanjutan di Phase 7/9.

Priority: High.

### Phase 5 - Live Selfie Capture Mode

Status: implemented minimal.

Tujuan:

- Mengurangi selfie dari galeri.
- Tetap ramah device lapangan.

Frontend tasks:

- Tambahkan mode `live_capture` untuk selfie attendance.
- Gunakan `navigator.mediaDevices.getUserMedia({ video: { facingMode: "user" } })`.
- Capture frame ke canvas/blob.
- Simpan metadata:
  - capture_started_at
  - captured_at
  - camera_permission_status
- Fallback file input untuk device tidak mendukung, tetapi beri flag `gallery_or_file_input`.

Backend tasks:

- Terima `selfie_capture_mode`.
- Simpan `selfie_capture_mode`, `selfie_captured_at`, `selfie_upload_delta_seconds`.
- Risk flag jika fallback file upload dipakai pada policy strict.

Policy tasks:

- Tambahkan setting policy:
  - `selfie_capture_mode = optional|live_required|file_allowed_with_risk`

Acceptance criteria:

- Browser yang mendukung kamera mengirim blob hasil live capture.
- Fallback tetap tersedia untuk operasional.
- Strict policy bisa menolak file input biasa.

Implementation notes:

- `dashboard_employee_mobile.js` dan `dashboard_employee.js` mencoba capture selfie langsung via `navigator.mediaDevices.getUserMedia`.
- Jika live capture berhasil, FormData mengirim blob kamera dengan `selfie_capture_mode=live_capture`.
- Jika live capture gagal/tidak didukung, sistem fallback ke file input dan backend memberi `gallery_selfie_fallback_flag`.
- Setting policy strict `live_required` belum ditambahkan agar tidak mengganggu device lapangan; ini masuk Phase 9.

Priority: Medium.

### Phase 6 - Attendance Fraud Risk Engine

Status: implemented minimal.

Tujuan:

- Mengubah sinyal fraud menjadi risk score konsisten.
- Membuat review admin/client lebih mudah.

Schema tasks:

- Tambahkan kolom:
  - `attendance.risk_score INTEGER DEFAULT 0`
  - `attendance.risk_level TEXT`
  - `attendance.risk_flags_json TEXT`
- Opsional table:
  - `attendance_risk_events`

Risk flags awal:

- `proof_invalid_attempt`
- `poor_gps_accuracy`
- `device_time_skew`
- `duplicate_selfie_same_employee`
- `duplicate_selfie_cross_employee`
- `new_device`
- `device_shared`
- `impossible_travel`
- `near_radius_repeated`
- `outside_radius_attempt`
- `gallery_selfie_fallback`
- `method_downgrade`

Risk scoring awal:

- Low: 1-24
- Medium: 25-59
- High: 60-100

Backend tasks:

- Buat helper `_attendance_fraud_risk`.
- Hitung risk saat record dibuat.
- Simpan snapshot risk.
- Update `_advanced_anomaly_report` agar membaca risk snapshot.

Acceptance criteria:

- Record valid bisa memiliki risk medium/high.
- Dashboard bisa urutkan attendance by risk.
- Risk flags bisa dijelaskan ke admin/client.

Implementation notes:

- `_attendance_fraud_risk` menghitung risk saat record dibuat dan menyimpan snapshot ke attendance.
- Risk level: low `<25`, medium `25-59`, high `>=60`.
- `_advanced_anomaly_report` kini membaca `risk_flags_json` agar risk snapshot masuk aktivitas anomaly.
- UI sorting/filter risk dan export forensic detail dilanjutkan di Phase 7.

Priority: Medium.

### Phase 7 - Forensic Dashboard dan Export

Status: implemented minimal.

Tujuan:

- Membuat hasil anti-fraud berguna untuk investigasi.

Backend tasks:

- Perluas `_attendance_live` agar bisa menyertakan forensic fields.
- Tambahkan endpoint detail attendance forensic.
- Tambahkan export CSV anti-fraud.

UI tasks:

- Admin attendance:
  - risk badge
  - GPS accuracy
  - distance to site
  - selfie hash duplicate flag
  - device flag
  - device time delta
- Client dashboard:
  - ringkasan high-risk attendance
  - filter risk level
  - export evidence

Acceptance criteria:

- Admin/client bisa menjawab:
  - siapa
  - kapan server menerima
  - jam HP klaim kapan
  - lokasi dan akurasi berapa
  - selfie mana/hash apa
  - device/IP/user agent apa
  - risk flags apa

Implementation notes:

- `_attendance_live` dan `_attendance_rows_for_emails` sekarang membawa risk, GPS, device, selfie, dan face-match metadata.
- Admin attendance report menampilkan risk score/level, risk flags, GPS accuracy/distance, device flag, dan face/selfie status.
- Client attendance live/range report menampilkan risk score/level.
- Admin/client CSV menambahkan kolom evidence: risk, GPS, device time, selfie hash/duplicate, device flag, capture mode, face match.
- Endpoint `GET /api/attendance/forensic/<id>` mengembalikan detail forensic per record dengan scope admin/client.
- Advanced export menambahkan `attendance_forensic`.

Priority: Medium.

### Phase 8 - Face Match Basic

Status: implemented minimal.

Tujuan:

- Menambah sinyal authenticity tanpa auto reject.

Tasks:

- Audit kualitas foto registrasi/profile.
- Pilih library/model face embedding yang cocok dengan environment.
- Generate reference embedding dari `users.selfie_path`.
- Generate attendance embedding dari `attendance.selfie_path`.
- Simpan:
  - `face_match_score`
  - `face_match_status`
- Status:
  - `not_checked`
  - `match`
  - `possible_mismatch`
  - `no_face`
  - `low_quality`

Acceptance criteria:

- Mismatch menjadi risk signal, bukan auto reject.
- Ada fallback human review.
- False positive dicatat.

Implementation notes:

- Face-match disimpan pada attendance sebagai `face_match_score`, `face_match_status`, dan `face_match_reason`.
- Implementasi minimal membandingkan selfie attendance dengan `users.selfie_path`.
- Exact hash sama dengan foto registrasi menghasilkan `match` score 100.
- Jika Pillow tersedia, sistem mencoba average-hash image similarity sebagai sinyal basic.
- Jika engine tidak tersedia atau hasil inconclusive, status tetap `not_checked` agar tidak mengganggu operasional.
- `possible_mismatch` dan `low_quality` masuk risk engine, tetapi tidak auto-reject.

Priority: Low/Medium, setelah proof/device/selfie hash stabil.

### Phase 9 - Operational Policy dan Human Review

Status: implemented.

Tujuan:

- Anti-fraud tidak membuat operasional lapangan tersendat.

Tasks:

- Tambahkan policy per client/site:
  - GPS accuracy threshold
  - strict proof required
  - live selfie required
  - new device behavior
  - high risk behavior: allow_with_flag | require_review | reject
- Tambahkan workflow review:
  - acknowledge risk
  - mark valid
  - mark suspicious
  - supervisor note
- Tambahkan audit log untuk keputusan review.

Acceptance criteria:

- High risk tidak selalu berarti reject.
- Client/site bisa punya toleransi berbeda.
- Keputusan reviewer tercatat.

Implementation notes:

- `attendance_policies` sekarang punya:
  - `gps_accuracy_warning_m`
  - `gps_accuracy_high_risk_m`
  - `strict_proof_required`
  - `selfie_capture_policy`
  - `new_device_policy`
  - `high_risk_behavior`
- `attendance` sekarang punya:
  - `review_status`
  - `high_risk_action`
  - `review_note`
  - `reviewed_by_user_id`
  - `reviewed_by_email`
  - `reviewed_at`
- Default tetap konservatif-operasional: `allow_with_flag`, sehingga policy lama tidak mendadak memblokir lapangan.
- `high_risk_behavior=require_review` memberi `review_status=pending_review`.
- `high_risk_behavior=reject` menandai record sebagai rejected dan API mengembalikan penolakan operasional dengan data forensic tetap tersimpan.
- `selfie_capture_policy=live_required` menolak GPS+Selfie yang bukan `live_capture`.
- Endpoint review: `POST /api/attendance/forensic/<id>/review`.
- Review tercatat di audit log sebagai `FRAUD_REVIEW`.

Priority: Medium.

## Suggested Implementation Order

1. Phase 0 - baseline tests.
2. Phase 1 - signed attendance proof.
3. Phase 2 - selfie hash duplicate detection.
4. Phase 3 - GPS/time integrity.
5. Phase 4 - device binding.
6. Phase 6 - risk engine minimal.
7. Phase 7 - forensic dashboard/export.
8. Phase 5 - live selfie capture mode.
9. Phase 8 - face match.
10. Phase 9 - review workflow/policy refinement.

## Test Matrix Per Phase

### Phase 1

- GPS check-in without proof: reject.
- GPS check-in with valid proof: accept.
- Expired proof: reject.
- Proof reused: reject or risk flag if one-time storage deferred.
- Check-in proof used for checkout: reject.
- GPS proof used for QR: reject.
- Proof for old assignment/site: reject.

### Phase 2

- Attendance selfie saved with sha256.
- Same file same employee: duplicate flag.
- Same file different employee: cross duplicate flag.
- Different files: no duplicate flag.
- No selfie for GPS method: no hash, no duplicate flag.

### Phase 3

- Accuracy 20m: no poor accuracy flag.
- Accuracy 300m: poor accuracy flag.
- Invalid coordinate range: reject.
- Device time skew 2 minutes: low/no flag.
- Device time skew 45 minutes: high flag.
- Impossible travel between two locations: flag.

### Phase 4

- First device: new device flag/pending trusted.
- Same trusted device: no new device flag.
- New device same account: device changed flag.
- Same device two accounts: device shared flag.

### Phase 6/7

- Multiple low signals produce medium risk.
- High signal combination produces high risk.
- Admin report shows flags.
- CSV export includes forensic fields.

## Definition of Done

- Semua hardening punya unit/integration test.
- Existing happy path employee check-in/check-out tetap jalan.
- QR attendance tidak regresi.
- Fraud signal disimpan, bukan hanya dihitung sementara.
- Admin/client bisa melihat dan mengekspor bukti.
- False positive punya jalur review.
- Pesan error untuk employee tetap operasional dan tidak terlalu teknis.
