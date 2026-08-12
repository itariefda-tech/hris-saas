---
title: "Attendance Anti-Fraud Audit Scope"
document_type: archive
status: ARCHIVED
superseded_by: docs/05-MODULES/attendance.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Attendance Anti-Fraud Audit Scope

Status: scope audit, bukan hasil audit final.
Target: modul attendance check-in/check-out karyawan.
Mindset: bukan membuat fraud mustahil, tetapi membuat fraud lebih sulit, mahal, berisiko, dan mudah dideteksi.

## Tujuan Audit

Audit ini menilai seberapa kuat sistem attendance terhadap skenario fraud yang umum di dunia outsourcing/security:

- titip absen
- fake GPS atau mock location
- selfie dari galeri
- foto lama/replay selfie
- coordinate injection
- device sharing
- request forging via Postman/cURL
- manipulasi waktu HP
- remote attendance

Output audit harus memisahkan:

- prevention: fraud langsung ditolak
- detection: fraud tetap tercatat tetapi diberi flag/risk score
- forensic: bukti cukup untuk investigasi HR/operasional
- false positive control: tidak terlalu agresif untuk satpam lapangan dengan HP murah, sinyal buruk, atau GPS drifting

## Implementasi Saat Ini Yang Relevan

### Attendance API

Endpoint utama:

- `POST /api/attendance/checkin`
- `POST /api/attendance/checkout`

File utama:

- `app.py`
- `static/js/dashboard_employee_mobile.js`
- `static/js/dashboard_employee.js`
- `templates/dashboard/employee.html`

Kontrol yang sudah ada:

- User harus login dan role employee.
- User harus punya data master employee.
- User harus punya active assignment.
- Site assignment harus aktif.
- Attendance policy menentukan `allow_gps`, `allow_qr`, dan `require_selfie`.
- Method attendance dibatasi ke `gps_selfie`, `gps`, atau `qr`.
- GPS method wajib mengirim `lat/lng`.
- GPS divalidasi terhadap radius site via `_within_site_radius`.
- Server memakai timestamp sendiri untuk `date`, `time`, dan `created_at`.
- `device_time` dari HP disimpan sebagai metadata, bukan sumber waktu utama.
- `accuracy`, `lat`, `lng`, `gps_distance_m`, `inside_radius_flag`, `near_radius_flag`, dan `suspicious_location_flag` sudah disimpan.
- `policy_snapshot` disimpan pada record attendance.
- QR attendance sudah memakai payload HMAC/windowed via `_build_qr_payload` dan `_validate_qr_data`.
- Audit log tercatat untuk check-in/check-out.

Gap awal yang terlihat dari scope:

- Belum ada threshold accuracy untuk menolak/flag GPS buruk.
- Belum ada impossible travel/suspicious speed antar record attendance.
- Belum ada deteksi mock location/developer mode/device integrity.
- Belum ada `selfie_sha256` di tabel attendance.
- Belum ada duplicate selfie detection untuk attendance.
- Belum ada face match terhadap foto registrasi.
- Belum ada device binding/trusted device untuk attendance.
- Belum ada signed attendance proof khusus GPS/selfie.
- Belum ada risk score khusus anti-fraud attendance yang disimpan per record.
- Live attendance/admin view belum mengekspos semua metadata forensik yang sudah disimpan.

## Prioritas Audit

### P0 - Signed Attendance Proof

Tujuan:

- Mengurangi request forging via Postman/cURL.
- Mengurangi replay request sederhana.
- Mengikat request attendance ke session, action, method, timestamp window, dan nonce.

Yang diaudit:

- Apakah GPS/selfie endpoint dapat dipanggil manual hanya dengan session cookie dan payload form biasa.
- Apakah payload `lat/lng`, `method`, `device_time`, dan file selfie dapat dimanipulasi tanpa bukti tambahan.
- Apakah ada nonce/expiry window untuk request attendance.
- Apakah backend punya mekanisme one-time token untuk check-in/check-out.

Kondisi saat ini:

- QR attendance sudah signed/HMAC.
- GPS dan GPS+Selfie attendance belum terlihat memakai signed proof khusus.

Rekomendasi arah implementasi:

- Buat `/api/attendance/proof` atau render proof token di dashboard employee.
- Proof ditandatangani server dengan HMAC.
- Isi proof minimal: `user_id`, `assignment_id`, `site_id`, `action`, `method`, `window_ts`, `nonce`.
- Backend validasi proof pada check-in/check-out.
- Nonce dipakai sekali atau dibatasi window sangat pendek.

Acceptance criteria:

- Request forged tanpa proof valid ditolak.
- Proof expired ditolak.
- Proof action `IN` tidak bisa dipakai untuk `OUT`.
- Proof site/assignment lain ditolak.

### P1 - Device Binding dan Device Anomaly

Tujuan:

- Mengurangi titip absen dan device sharing.
- Membuat pergantian HP terlihat sebagai event berisiko.

Yang diaudit:

- Apakah satu akun bisa check-in dari device baru tanpa notifikasi/approval.
- Apakah sistem menyimpan fingerprint device.
- Apakah multi login beda device/lokasi bisa terdeteksi.
- Apakah admin/client punya visibility ke device history.

Kondisi saat ini:

- Attendance belum terlihat menyimpan device id/fingerprint.
- Session login ada, tetapi belum dipetakan ke trusted device attendance.

Rekomendasi arah implementasi:

- Tambahkan `attendance_devices` atau `trusted_devices`.
- Simpan fingerprint konservatif: user agent hash, platform, timezone, screen class, optional device id dari app/mobile wrapper.
- Tandai `new_device`, `device_changed`, dan `device_shared`.
- Jangan auto reject di awal; gunakan risk scoring dan approval untuk high-risk.

Acceptance criteria:

- Check-in pertama dari device baru diberi flag.
- Pergantian device dalam periode pendek menaikkan risk score.
- Device yang sama dipakai beberapa employee dalam periode pendek diberi flag.

### P1 - Selfie Duplicate Detection

Tujuan:

- Mendeteksi foto lama yang dipakai berulang.
- Mendeteksi selfie identik antar hari atau antar akun.

Yang diaudit:

- Apakah file selfie attendance dihitung hash-nya.
- Apakah hash dibandingkan dengan histori user yang sama.
- Apakah hash dibandingkan lintas employee pada client/site yang sama.
- Apakah duplicate selfie masuk risk score, bukan selalu auto reject.

Kondisi saat ini:

- Register menyimpan `selfie_path`.
- Attendance menyimpan `selfie_path`.
- Patrol scan sudah punya `selfie_sha256`.
- Attendance belum punya `selfie_sha256`.

Rekomendasi arah implementasi:

- Tambahkan kolom `attendance.selfie_sha256`.
- Hitung hash sebelum `_save_upload`.
- Flag `duplicate_selfie_same_employee`.
- Flag `duplicate_selfie_cross_employee`.
- Simpan hasil ke risk/event table.

Acceptance criteria:

- Selfie identik pada dua attendance berbeda menghasilkan flag.
- Duplicate tidak otomatis menggagalkan presensi kecuali policy mengharuskan strict mode.
- Admin/client dapat melihat alasan flag.

## Phase 1 - Client Trust Validation

### 1. Mock GPS / Fake Location

Attack vector:

- User memakai fake GPS app.
- User inject coordinate dari browser/devtools.
- User mengirim `lat/lng` manual via API.

Kode yang perlu ditinjau:

- Validasi `lat/lng` di `attendance_checkin` dan `attendance_checkout`.
- `_within_site_radius`
- `_site_location_metrics`
- field `accuracy`, `gps_distance_m`, `inside_radius_flag`, `near_radius_flag`, `suspicious_location_flag`.

Yang harus diaudit:

- Apakah `accuracy` disimpan dan dipakai untuk decision.
- Apakah accuracy terlalu buruk tetap diterima.
- Apakah loncat lokasi antar check-in/check-out atau antar hari terdeteksi.
- Apakah lokasi di batas radius terlalu sering diberi flag.
- Apakah coordinate yang tidak masuk akal ditolak.

Minimal hardening:

- `gps_accuracy_threshold_m`, misalnya default 100m atau configurable per site.
- `poor_accuracy_flag`.
- impossible travel detection antar attendance terakhir.
- suspicious speed detection, misalnya >120 km/jam untuk konteks city/security.
- `near_radius_flag` tidak otomatis reject, tetapi risk medium.
- `outside_radius` tetap reject untuk GPS mode seperti sekarang, tetapi tetap dicatat sebagai failed attempt jika memungkinkan.

False positive risk:

- Area indoor/basement.
- HP low-end.
- Site besar dengan radius terlalu kecil.
- GPS drift saat hujan atau jaringan buruk.

### 2. Device Time Manipulation

Attack vector:

- User mengubah jam HP.
- User mencoba backdate attendance.

Kondisi saat ini:

- Server sudah memakai server time untuk `date`, `time`, dan `created_at`.
- `device_time` disimpan sebagai raw metadata.

Yang harus diaudit:

- Apakah delta `device_time` vs `created_at` dihitung.
- Apakah delta besar diberi flag.
- Apakah format timezone dari client konsisten.

Minimal hardening:

- Parse `device_time` ke UTC.
- Simpan `device_time_delta_seconds`.
- Flag `device_time_skew`.
- Risk low/medium jika delta >5 menit, high jika >30 menit.

### 3. Selfie Dari Galeri

Attack vector:

- User memilih foto lama dari galeri.
- User upload gambar hasil edit.

Kondisi saat ini:

- Input mobile memakai `accept="image/*"` dan `capture="user"` pada UI.
- Backend hanya menerima file image via `_validate_upload`.
- Browser tidak bisa sepenuhnya memaksa kamera; `capture` adalah hint.

Yang harus diaudit:

- Apakah selfie bisa dipilih dari galeri pada Android/iOS/browser tertentu.
- Apakah EXIF tersedia dan bisa memberi sinyal sumber foto.
- Apakah UI desktop bisa upload file bebas.

Minimal hardening:

- Gunakan live camera capture berbasis `getUserMedia` untuk mode strict.
- Ambil frame dari canvas dan submit blob yang dibuat saat itu.
- Simpan `capture_started_at`, `captured_at`, dan `upload_received_at`.
- Optional: EXIF policy sebagai sinyal, bukan sumber kebenaran tunggal.

False positive risk:

- Browser tidak mendukung camera API.
- Permission camera ditolak.
- Device enterprise lama.

### 4. Replay Selfie

Attack vector:

- User memakai foto yang sama berulang.

Yang harus diaudit:

- Apakah selfie identik terdeteksi.
- Apakah histori selfie per employee tersedia.
- Apakah duplicate lintas employee terdeteksi.

Minimal hardening:

- `selfie_sha256`.
- Duplicate hash detection.
- Risk score berdasarkan frekuensi dan konteks.

## Phase 2 - Presence Authenticity

### 5. Face Match Basic

Tujuan:

- Membandingkan selfie attendance dengan foto registrasi/profile.
- Tidak auto reject di fase awal.

Kondisi saat ini:

- User punya `selfie_path` dari register/profile.
- Attendance punya `selfie_path`.
- Belum ada face embedding/matching.

Yang harus diaudit:

- Kualitas foto registrasi.
- Ketersediaan foto referensi untuk semua employee.
- Risiko bias/false positive kamera buruk.

Minimal hardening:

- Face match sebagai risk signal.
- Simpan skor dan status: `not_checked`, `match`, `possible_mismatch`, `no_face`.
- Human review untuk mismatch.

### 6. Device Binding

Fokus audit:

- trusted device per employee.
- new device approval.
- device sharing detection.
- device change anomaly.

Acceptance criteria:

- Device baru tidak diam-diam dianggap normal.
- Admin/client bisa melihat histori device.
- Employee masih punya jalur operasional bila HP rusak/hilang.

### 7. Multi Login / Concurrent Session Anomaly

Fokus audit:

- Session aktif bersamaan dari lokasi/IP/device berbeda.
- Login lalu attendance dari kota berbeda dalam waktu pendek.
- Akun dipakai bergantian antar device.

Minimal hardening:

- Login event table.
- Attendance request stores `ip_address`, `user_agent`, `device_id`.
- Rule `concurrent_session_location_anomaly`.

## Phase 3 - Network & Request Fraud

### 8. API Request Forging

Attack vector:

- Endpoint dipanggil manual via Postman/cURL.
- Payload form dimodifikasi.
- `method=gps` dipilih untuk menghindari selfie jika policy memungkinkan.

Kondisi saat ini:

- CSRF melindungi request dari session web.
- GPS/selfie payload belum signed.
- QR payload sudah signed.

Yang harus diaudit:

- Apakah CSRF cukup untuk web flow, tetapi tidak cukup untuk payload integrity.
- Apakah role/session saja terlalu longgar untuk attendance.
- Apakah method switching bisa menurunkan requirement.

Minimal hardening:

- Signed attendance proof.
- Nonce dan expiry.
- Bind proof ke method/action/site/assignment.
- Method policy strict per client/site.

### 9. Offline Attendance Abuse

Status:

- Scope untuk masa depan bila offline mode ditambahkan.

Yang harus diaudit nanti:

- Queue offline bisa diedit atau tidak.
- Payload offline ditandatangani.
- Sync timestamp server vs device.
- Retry integrity dan duplicate prevention.

## Phase 4 - Operational Forensic

### 10. Audit Trail

Pertanyaan yang harus bisa dijawab:

- Siapa employee-nya?
- Kapan server menerima attendance?
- Jam device mengklaim attendance kapan?
- Di mana koordinatnya?
- Berapa accuracy GPS?
- Jarak ke site berapa meter?
- Foto/selfie file apa?
- Hash selfie apa?
- Device apa?
- IP dan user agent apa?
- Policy apa yang aktif saat itu?
- Flag/risk apa yang muncul?

Kondisi saat ini:

- Sebagian sudah ada: employee, date/time, method, source, selfie_path, device_time, accuracy, lat/lng, gps_distance_m, policy_snapshot, audit event.
- Belum lengkap: IP, user agent, device fingerprint, selfie hash, risk score per record, failed attempt trail.

Minimal hardening:

- Tambahkan metadata request ke attendance atau table pendamping.
- Failed attempt log untuk GPS luar radius, selfie missing, proof invalid, QR invalid.
- Export/report menampilkan forensic fields untuk admin/client.

### 11. Risk Scoring

Tujuan:

- Jangan hanya valid/invalid.
- Attendance bisa valid tetapi high risk.

Kondisi saat ini:

- Ada anomaly report advanced untuk `short_session`, `identical_location`, `repeated_qr`, dan `outside_radius`.
- Belum ada risk score anti-fraud yang terikat langsung ke attendance record.

Risk signal awal:

- `poor_gps_accuracy`
- `outside_radius_attempt`
- `near_radius_repeated`
- `device_time_skew`
- `duplicate_selfie`
- `new_device`
- `device_shared`
- `impossible_travel`
- `suspicious_speed`
- `face_mismatch`
- `proof_invalid_attempt`
- `method_downgrade`

Risk level:

- low: satu sinyal ringan
- medium: satu sinyal kuat atau beberapa sinyal ringan
- high: kombinasi kuat seperti duplicate selfie + new device + location anomaly

## Phase 5 - Human Reality

Audit wajib memperhitungkan kondisi lapangan:

- satpam bekerja outdoor/indoor bergantian
- sinyal buruk
- HP murah
- kamera buruk
- GPS drifting
- permission camera/location kadang ditolak
- site luas atau bertingkat

Prinsip:

- Reject hanya untuk pelanggaran yang sangat jelas atau policy strict.
- Flag dan review untuk sinyal yang masih bisa false positive.
- Beri pesan user yang operasional, bukan teknis.
- Beri dashboard admin/client untuk follow-up.

## Test Matrix Awal

### GPS

- Check-in dalam radius, accuracy baik.
- Check-in dalam radius, accuracy buruk.
- Check-in di luar radius.
- Check-in dekat batas radius berulang.
- Koordinat invalid: teks, null, latitude >90, longitude >180.
- Dua attendance berurutan dengan jarak mustahil.

### Time

- `device_time` sama dengan server time.
- `device_time` maju 10 menit.
- `device_time` mundur 1 jam.
- `device_time` tanpa timezone.
- `device_time` format invalid.

### Selfie

- GPS+Selfie tanpa file.
- File bukan image.
- Foto sama dipakai dua kali.
- Foto sama dipakai dua employee.
- Foto dari galeri jika browser mengizinkan.
- Live camera capture permission denied.

### Device

- Device pertama.
- Device baru untuk akun yang sama.
- Device sama untuk beberapa akun.
- Login simultan dari device berbeda.

### Request Forging

- Submit attendance tanpa CSRF.
- Submit attendance dengan CSRF tapi tanpa signed proof.
- Replay proof expired.
- Pakai proof check-in untuk checkout.
- Ubah method dari `gps_selfie` ke `gps`.
- Ubah site/assignment pada payload.

## Deliverable Audit

Audit berikutnya harus menghasilkan:

- daftar temuan per attack vector
- severity: critical/high/medium/low
- status implementasi: exists/partial/missing
- file/function terdampak
- risiko bisnis
- false positive risk
- rekomendasi fix
- acceptance criteria
- prioritas implementasi

## Urutan Eksekusi Yang Disarankan

1. Audit request forging dan signed attendance proof.
2. Audit selfie duplicate detection dan schema `selfie_sha256`.
3. Audit GPS accuracy, impossible travel, dan device time skew.
4. Audit device binding dan multi-login anomaly.
5. Audit forensic visibility di admin/client reports.
6. Audit risk scoring dan human review workflow.

