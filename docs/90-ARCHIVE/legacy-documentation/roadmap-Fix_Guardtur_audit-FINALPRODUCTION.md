---
title: "Roadmap Fix Guard Tour Audit Final Production"
document_type: archive
status: ARCHIVED
superseded_by: docs/05-MODULES/patrol-ops.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Roadmap Fix Guard Tour Audit Final Production

Scope audit: Guard Tour / Patrol Route / Checkpoint Patrol saja.

Tidak diaudit: payroll, leave, attendance umum, communication/chat, dan Patrol Ops Operational Log.

Flow yang ditelusuri:

```text
Guard login
-> start patrol
-> scan QR/NFC checkpoint
-> GPS/selfie validation
-> server save
-> employee timeline/status update
-> admin monitoring/report
-> client monitoring/report
-> analytics/export
```

## 🔴 CRITICAL

### 1. Guard Tour bootstrap belum isolated, tombol bisa mati tanpa pesan

- File: `static/js/dashboard_employee_mobile.js:2645-2675`
- File: `static/js/dashboard_employee_mobile.js:1597-1624`
- Root cause: `initPatrol()` dipanggil langsung di chain `DOMContentLoaded` setelah banyak initializer lain. Berbeda dengan Patroli Ops, Guard Tour belum memakai `safeInit()`. Jika initializer sebelumnya throw, listener Guard Tour tidak pernah terpasang.
- Impact operasional: tombol `Mulai Patrol`, `Buka Kamera Scan`, `Scan NFC`, dan `Validasi Checkpoint Berikutnya` terlihat normal tetapi klik tidak menghasilkan apa-apa.
- Exploit/failure scenario: error JS di modul lain pada dashboard pegawai membuat guard tidak bisa mulai/scan checkpoint, tanpa alert khusus Guard Tour.

### 2. Start Patrol dan Submit Checkpoint bisa stuck disabled

- File: `static/js/dashboard_employee_mobile.js:1394-1410`
- File: `static/js/dashboard_employee_mobile.js:1505-1573`
- Root cause: `btnPatrolStart.disabled = true` dan `btnPatrolSubmit.disabled = true` tidak dilindungi `try/catch/finally`. Jika `safeFetch`, `renderPatrolState`, atau `loadPatrolStatus` gagal di tengah, tombol tidak dijamin aktif kembali.
- Impact operasional: guard harus refresh halaman saat tombol stuck, dan scan checkpoint berikutnya bisa gagal pada kondisi sinyal jelek atau response backend tidak sesuai.
- Exploit/failure scenario: request sukses di server tetapi refresh status gagal, UI pegawai tetap disabled sehingga user mengira submit gagal.

### 3. Static QR/NFC token bisa direplay untuk fake patrol

- File: `app.py:22068-22080`
- File: `app.py:4807-5116`
- Root cause: `_patrol_checkpoint_match()` hanya mencocokkan payload QR/NFC statis dengan `qr_code` atau `nfc_tag`. Tidak ada signed challenge per tour, nonce, expiry window, device binding, atau anti-replay untuk checkpoint.
- Impact operasional: jika kode QR/NFC pernah difoto/disalin, checkpoint bisa dikirim ulang tanpa benar-benar berada di titik patroli, terutama pada route yang GPS-nya tidak wajib.
- Exploit scenario: guard menyimpan foto QR checkpoint, lalu melakukan POST `/api/patrol/scan` dari lokasi lain dengan `scan_data` yang sama.

### 4. GPS validation masih bisa diforged dari client

- File: `static/js/dashboard_employee_mobile.js:1544-1549`
- File: `app.py:4833-4834`
- File: `app.py:4914-4951`
- Root cause: backend menerima `lat` dan `lng` dari form client lalu menghitung jarak terhadap checkpoint. Field `accuracy` dan `device_time` dikirim frontend tetapi tidak dipakai untuk validasi hardening.
- Impact operasional: patrol compliance bisa terlihat valid walaupun lokasi dikirim manual melalui request palsu.
- Exploit scenario: user yang mengetahui koordinat checkpoint mengirim `lat/lng` tepat di radius checkpoint bersama QR yang bocor.

### 5. Satu scan gagal langsung menutup patrol menjadi invalid

- File: `app.py:4990-5029`
- File: `app.py:5057-5080`
- Root cause: semua `failure_reason` termasuk salah urutan, QR salah, GPS timeout/out of radius, selfie missing, atau mode salah langsung mengubah status tour menjadi `invalid`.
- Impact operasional: kesalahan lapangan kecil mematikan seluruh sesi patroli. Guard tidak punya opsi retry checkpoint yang sama.
- Exploit/failure scenario: kamera salah membaca QR di dekat checkpoint lain, lalu sesi hari itu tertutup dan tidak bisa dilanjutkan.

### 6. Report/export Guard Tour silent truncation

- File: `app.py:2734`
- File: `app.py:2767`
- File: `app.py:2826-2847`
- File: `app.py:24181-24184`
- Root cause: admin report membatasi scan `LIMIT 5000` dan session `LIMIT 500`; client dashboard membatasi recap `60` dan logs `800`. Export CSV memakai data `records` yang sudah dipotong.
- Impact operasional: laporan final dan export bisa tidak lengkap tanpa indikator "menampilkan X dari Y".
- Exploit/failure scenario: site besar dengan ribuan scan menghasilkan laporan yang tampak valid tetapi sebagian data hilang diam-diam.

## 🟠 MAJOR

### 1. Tidak ada idempotency/retry safety untuk submit checkpoint

- File: `static/js/dashboard_employee_mobile.js:1539-1558`
- File: `app.py:4807-5116`
- File: `app.py:15390-15394`
- Root cause: submit scan tidak mengirim `client_request_id`. Backend hanya mengandalkan unique index valid scan per `tour_id + checkpoint_sequence`.
- Impact operasional: jika response hilang setelah insert sukses, retry bisa menghasilkan 409 "Checkpoint sudah diproses" dan user tidak tahu apakah checkpoint valid atau gagal.
- Exploit/failure scenario: koneksi putus setelah server simpan scan, guard retry dan sistem menampilkan error padahal data sudah masuk.

### 2. Scan invalid bisa menumpuk data duplikat

- File: `app.py:15390-15394`
- File: `app.py:5031-5055`
- Root cause: unique index hanya berlaku untuk `validation_status = 'valid'`. Scan invalid dengan payload sama dapat tersimpan berulang.
- Impact operasional: laporan issue menjadi noisy, admin sulit membedakan error user, retry, atau fraud.

### 3. Offline queue Guard Tour belum ada

- File: `static/js/dashboard_employee_mobile.js:1505-1574`
- Root cause: tidak ada local queue/draft untuk scan checkpoint, selfie, GPS, atau `client_request_id`. Saat offline, data scan hanya gagal di fetch.
- Impact operasional: patrol lapangan di area sinyal buruk berisiko kehilangan bukti checkpoint.

### 4. Browser tanpa BarcodeDetector tidak punya fallback operasional

- File: `static/js/dashboard_employee_mobile.js:1418-1424`
- File: `templates/dashboard/employee.html:423-426`
- Root cause: jika `BarcodeDetector` tidak tersedia, UI hanya menampilkan teks "Browser tidak mendukung scan QR". Input hasil scan dibuat `readonly`, sehingga tidak ada mode manual terkontrol.
- Impact operasional: beberapa browser/device mobile tidak bisa scan checkpoint sama sekali.

### 5. NFC scan lifecycle belum dikontrol

- File: `static/js/dashboard_employee_mobile.js:1472-1503`
- Root cause: `NDEFReader` dibuat setiap klik tanpa abort controller, timeout, guard active-state, atau cleanup listener.
- Impact operasional: repeated tap bisa membuat status scan membingungkan dan event NFC lama masih hidup.

### 6. Admin Guard Tour bukan real-time walaupun label UI "Live Monitor"

- File: `templates/dashboard/admin_guard_tour.html:479-488`
- File: `templates/dashboard/admin_guard_tour.html:589-619`
- Root cause: dashboard admin hanya load saat site dipilih, tombol apply, atau refresh. Tidak ada polling/websocket.
- Impact operasional: supervisor mengira monitoring live, padahal perlu refresh manual.

### 7. Admin dan client memakai data source/limit berbeda

- File: `app.py:3055-3093`
- File: `app.py:2663-2855`
- File: `app.py:24170-24279`
- Root cause: admin dashboard memakai `_client_patrol_dashboard_payload`, tetapi admin report memakai query sendiri ke `patrol_scans`; client dashboard memakai payload dengan limit recap/logs berbeda.
- Impact operasional: angka monitoring, recap, report, dan export bisa tidak sinkron pada volume besar atau filter panjang.

### 8. Audit trail scan checkpoint belum lengkap

- File: `app.py:4789-4800`
- File: `app.py:5064-5075`
- File: `app.py:5093-5100`
- File: `app.py:5112-5116`
- Root cause: audit event ada untuk `PATROL_START`, `PATROL_INVALID`, dan `PATROL_COMPLETED`, tetapi scan valid intermediate tidak dicatat ke `audit_logs`.
- Impact operasional: forensik tidak bisa melihat event audit "siapa scan checkpoint #3" kecuali membaca `patrol_scans` mentah.

### 9. Insert scan dan update tour tidak dalam satu transaksi

- File: `app.py:23348-23430`
- File: `app.py:5057-5116`
- Root cause: `_insert_patrol_scan()` membuka koneksi dan commit sendiri, lalu update status tour dilakukan sesudahnya di koneksi/transaksi terpisah.
- Impact operasional: jika proses gagal setelah insert scan tetapi sebelum update tour, data scan dan progress tour bisa tidak sinkron.

### 10. Setup checkpoint menampilkan marker value ke client dashboard

- File: `app.py:24218-24227`
- File: `static/js/client_dashboard.js:1022-1030`
- Root cause: payload client dashboard membawa `marker_value`, `qr_code`, dan `nfc_tag`.
- Impact operasional: user client/admin yang tidak perlu mencetak ulang marker bisa melihat token static checkpoint. Ini memperbesar risiko QR/NFC bocor.

## 🟡 MINOR

### 1. Toast Guard Tour bisa kurang terlihat di mobile

- File: `templates/dashboard/employee.html:408`
- Root cause: feedback utama memakai `presence-toast patrol-toast` di dalam kartu Guard Tour. Pada kondisi scroll/mobile, alert bisa terlewat.
- Impact operasional: guard bisa tidak sadar submit gagal atau GPS wajib.

### 2. Label tombol submit kurang operasional

- File: `templates/dashboard/employee.html:456`
- Root cause: tombol bertuliskan "Validasi Checkpoint Berikutnya"; untuk user lapangan lebih jelas "Kirim Scan Checkpoint" plus nomor checkpoint.
- Impact operasional: user bisa bingung apakah tombol untuk scan atau submit.

### 3. Admin/client menyebut live tanpa SLA refresh

- File: `templates/dashboard/client.html:928-931`
- File: `templates/dashboard/client.html:1038-1045`
- File: `templates/dashboard/admin_guard_tour.html:488`
- Root cause: label "Live Monitor" / "Simple Live" tidak menjelaskan interval/polling aktual.
- Impact operasional: ekspektasi realtime tidak sama dengan perilaku sistem.

### 4. Selfie proof belum punya metadata forensik kuat

- File: `templates/dashboard/employee.html:451-452`
- File: `app.py:4956-4966`
- File: `app.py:7618-7634`
- Root cause: upload hanya validasi MIME image dan ukuran. Tidak ada capture timestamp server+device, hash file, liveness, atau EXIF policy.
- Impact operasional: bukti foto tetap berguna, tetapi belum cukup kuat untuk investigasi fraud.

## 💡 RECOMMENDATION

### Phase 1 — Critical User Action Hardening

- Target files:
  - `static/js/dashboard_employee_mobile.js`
  - `templates/dashboard/employee.html`
- Actions:
  - Tambahkan `safeInit("Guard Tour", initPatrol, ...)`.
  - Panggil Guard Tour init secara isolated agar tidak bergantung pada modul lain.
  - Tambahkan `patrolBound` guard untuk mencegah double listener.
  - Bungkus `loadPatrolStatus`, `startPatrolTour`, dan `submitPatrolCheckpoint` dengan `try/catch/finally`.
  - Pastikan tombol start/submit selalu re-enable di `finally`.
  - Tambahkan inline alert khusus Guard Tour untuk init gagal, fetch gagal, dan render gagal.
- Expected outcome:
  - Tidak ada tombol utama Guard Tour yang mati diam-diam.

### Phase 2 — Anti-Fake Patrol Validation

- Target files:
  - `app.py`
  - `static/js/dashboard_employee_mobile.js`
  - `static/js/client_dashboard.js`
- Actions:
  - Ganti static QR/NFC matching menjadi signed checkpoint challenge per tour.
  - Tambahkan nonce, expiry window, route_id, checkpoint_id, tour_id, dan server signature.
  - Tambahkan `client_scan_id` dan device metadata.
  - Gunakan GPS accuracy threshold, device timestamp tolerance, dan simpan `accuracy/device_time`.
  - Jangan tampilkan raw marker token di dashboard client kecuali mode cetak/rotasi resmi.
- Expected outcome:
  - QR/NFC replay dan forged GPS jauh lebih sulit.

### Phase 3 — Retry, Offline Queue, Idempotency

- Target files:
  - `static/js/dashboard_employee_mobile.js`
  - `app.py`
- Actions:
  - Tambahkan `client_request_id` untuk `/api/patrol/start` dan `/api/patrol/scan`.
  - Tambahkan unique index idempotency per `tour_id + client_request_id`.
  - Jika retry request yang sama sudah sukses, backend return data sukses, bukan 409 generik.
  - Tambahkan offline queue lokal untuk scan tanpa selfie besar, lalu sync saat online.
  - Untuk selfie, simpan draft upload secara eksplisit atau minta user retry dengan status jelas.
- Expected outcome:
  - Koneksi buruk tidak membuat scan hilang atau duplikat.

### Phase 4 — Operational Retry Policy

- Target files:
  - `app.py`
  - `static/js/dashboard_employee_mobile.js`
- Actions:
  - Jangan langsung invalid tour untuk error recoverable seperti GPS timeout, salah scan, atau selfie missing.
  - Bedakan `rejected_scan` vs `invalid_tour`.
  - Invalid tour hanya untuk fraud/high-confidence violation: impossible jump ekstrem, replay terbukti, route tampering, atau bypass serius.
  - Berikan opsi retry checkpoint berikutnya tanpa menutup tour.
- Expected outcome:
  - Sistem lebih realistis untuk kondisi lapangan.

### Phase 5 — Cross-Dashboard Data Consistency

- Target files:
  - `app.py`
  - `templates/dashboard/admin_guard_tour.html`
  - `static/js/client_dashboard.js`
- Actions:
  - Buat satu source-of-truth service untuk monitoring, recap, analytics, dan export.
  - Pisahkan list UI paginated dari analytics full aggregation.
  - Export harus streaming/batch tanpa silent limit.
  - Tambahkan indikator "Menampilkan X dari Y".
  - Tambahkan polling admin atau label "manual refresh" jika tidak realtime.
- Expected outcome:
  - Pegawai, admin, client, analytics, dan export membaca status yang sama.

### Phase 6 — Forensic Audit Trail

- Target files:
  - `app.py`
- Actions:
  - Log audit untuk setiap scan valid, scan rejected, retry, completion, invalidation, export, dan route/checkpoint config change.
  - Simpan device metadata, IP, user agent, GPS accuracy, device_time, server_time, file hash selfie.
  - Buat correlation ID antara `patrol_tours`, `patrol_scans`, `patrol_logs`, dan `audit_logs`.
- Expected outcome:
  - Investigasi insiden patroli bisa dilakukan tanpa membaca tabel mentah secara manual.

### Phase 7 — Mobile Field UX

- Target files:
  - `templates/dashboard/employee.html`
  - `static/js/dashboard_employee_mobile.js`
  - `static/css/employee_mobile.css`
- Actions:
  - Jadikan status next checkpoint, mode scan, GPS, selfie, dan submit result selalu visible.
  - Tambahkan fallback manual supervised mode bila scanner tidak tersedia.
  - Tambahkan progress upload selfie dan timeout/fallback.
  - Perjelas tombol: "Mulai Patroli", "Scan QR", "Kirim Checkpoint #N".
- Expected outcome:
  - Guard bisa menjalankan patrol di outdoor/night/bad-signal dengan feedback jelas.

## 🚨 FINAL VERDICT

**NOT PRODUCTION READY untuk final enterprise production.**

Alasan:

- Aksi utama Guard Tour masih bisa gagal diam-diam karena bootstrap belum isolated.
- Submit start/scan belum punya `try/finally`, sehingga tombol bisa stuck.
- QR/NFC checkpoint masih static dan bisa direplay.
- GPS validation masih bergantung pada input client yang bisa diforged.
- Satu scan salah langsung menutup tour menjadi invalid, terlalu rapuh untuk kondisi lapangan.
- Admin/client/report/export belum memakai strategi data consistency yang aman dari silent truncation.
- Audit trail belum cukup kuat untuk forensik checkpoint-by-checkpoint.

Status yang realistis saat ini: **LIMITED PILOT ONLY**, dipakai hanya untuk uji coba internal dengan pengawasan manual, bukan sebagai bukti compliance patrol final.

## Progress Implementasi

### Selesai — Phase 1, Phase 2, Phase 3

- Phase 1: Guard Tour pegawai sudah memakai bootstrap isolated via `safeInit("Guard Tour", initPatrol, ...)`.
- Phase 1: listener Guard Tour sudah diberi `patrolBound` guard untuk mencegah double bind.
- Phase 1: `loadPatrolStatus`, `startPatrolTour`, dan `submitPatrolCheckpoint` sudah punya handling error dan reset tombol melalui jalur `finally`.
- Phase 2: backend `/api/patrol/scan` sekarang mewajibkan `scan_proof` HMAC short-window yang terikat ke tour, route, checkpoint sequence, dan employee email.
- Phase 2: payload `/api/patrol/status` sekarang mengirim proof hanya untuk checkpoint berikutnya.
- Phase 3: submit scan checkpoint sekarang mengirim `client_request_id`.
- Phase 3: tabel `patrol_scans` ditambah `client_request_id` dan unique index idempotency per `tour_id + client_request_id`.
- Phase 3: retry request scan yang sama akan mengembalikan hasil scan yang sudah tersimpan, bukan membuat duplikat.
- Phase 3: frontend menyimpan draft retry lokal untuk scan yang gagal karena koneksi sebelum response diterima.

### Validasi

- `python -m py_compile app.py` PASS.
- `node --check static/js/dashboard_employee_mobile.js` PASS.
- `python -m pytest tests\test_hris_flow_integrity.py` PASS, 20 passed setelah penambahan test Guard Tour Phase 5.

### Catatan Risiko Tersisa

- Anti-fake patrol sudah lebih kuat terhadap replay request lama, tetapi QR/NFC fisik masih statis. Phase berikutnya tetap perlu rotating/signed checkpoint marker atau challenge yang benar-benar terikat proses scan fisik.
- Offline retry sudah berupa draft lokal ringan, belum full background sync queue untuk selfie besar.
- Report/export truncation dan cross-dashboard analytics consistency belum disentuh pada batch Phase 1-3 ini.

### Selesai — Phase 4 dan Phase 5

- Phase 4: scan checkpoint yang recoverable seperti salah urutan, mode salah, checkpoint tidak dikenal, terlalu cepat, GPS invalid, atau selfie missing sekarang menjadi `PATROL_SCAN_REJECTED`, bukan langsung menutup tour.
- Phase 4: tour hanya menjadi `invalid` untuk failure fatal berisiko fraud tinggi, saat ini `impossible_jump`.
- Phase 4: rejected scan tetap disimpan di `patrol_scans` dan dicatat ke audit trail, sehingga supervisor masih bisa melihat pola masalah tanpa mematikan sesi patrol.
- Phase 5: endpoint admin report sekarang mengembalikan metadata `records_displayed`, `records_total`, `sessions_displayed`, `sessions_total`, dan `truncated`.
- Phase 5: JSON report mendukung limit UI yang eksplisit, sedangkan export CSV mengambil data penuh tanpa silent `LIMIT`.
- Phase 5: UI admin Guard Tour sekarang menampilkan format `Menampilkan X dari Y scan checkpoint` dan memberi arahan Export CSV ketika data dashboard terpotong.

### Validasi Phase 4-5

- `python -m py_compile app.py` PASS.
- `node --check static/js/dashboard_employee_mobile.js` PASS.
- `node --check static/js/client_dashboard.js` PASS.
- `python -m pytest tests\test_hris_flow_integrity.py -k "guard_tour"` PASS, 4 passed.
- `python -m pytest tests\test_hris_flow_integrity.py` PASS, 20 passed.

### Catatan Risiko Tersisa Phase 4-5

- `impossible_jump` sudah menjadi fatal, tetapi daftar fatal/recoverable sebaiknya dibuat configurable per client/site jika SOP berbeda.
- Admin report sudah tidak silent truncation, tetapi pagination UI tabel belum dibangun penuh.
- Client dashboard masih memakai limit recap/log internal; perlu Phase lanjutan untuk metadata total dan export full di sisi client.

### Selesai — Phase 6 dan Phase 7

- Phase 6: `patrol_scans` sekarang menyimpan metadata forensik tambahan: `gps_accuracy`, `device_time`, dan `selfie_sha256`.
- Phase 6: setiap scan valid dicatat ke audit trail sebagai `PATROL_SCAN_VALID` dengan tour, route, site, checkpoint, GPS, selfie, dan `client_request_id`.
- Phase 6: retry scan idempotent dicatat sebagai `PATROL_SCAN_RETRY`.
- Phase 6: rejected scan tetap dicatat sebagai `PATROL_SCAN_REJECTED`; fatal invalid tetap `PATROL_INVALID`.
- Phase 6: export CSV Guard Tour dicatat sebagai `PATROL_REPORT_EXPORT`.
- Phase 6: CSV report Guard Tour menambahkan kolom forensik `gps_accuracy`, `device_time`, dan `selfie_sha256`.
- Phase 7: tombol submit pegawai dibuat lebih operasional, berubah menjadi `Kirim Checkpoint #N` sesuai checkpoint berikutnya.
- Phase 7: saat submit berlangsung tombol menampilkan `Mengirim checkpoint...` dan kembali normal setelah response/failure.
- Phase 7: status scan memberi instruksi checkpoint berikutnya.
- Phase 7: browser tanpa `BarcodeDetector` sekarang diberi fallback supervised manual entry dengan pesan eksplisit.

### Validasi Phase 6-7

- `python -m py_compile app.py` PASS.
- `node --check static/js/dashboard_employee_mobile.js` PASS.
- `node --check static/js/client_dashboard.js` PASS.
- `python -m pytest tests\test_hris_flow_integrity.py -k "guard_tour"` PASS, 4 passed.
- `python -m pytest tests\test_hris_flow_integrity.py` PASS, 20 passed.

### Final Status Guard Tour Audit Fix

Semua phase utama dari roadmap audit Guard Tour sudah dikerjakan dari Phase 1 sampai Phase 7.

Status setelah fix: **CONTROLLED PRODUCTION**.

Alasan:

- Aksi utama pegawai sudah tidak silent failure.
- Submit scan sudah idempotent dan punya retry draft ringan.
- Scan recoverable tidak lagi mematikan sesi patrol.
- Report admin tidak silent truncation dan export CSV mengambil data penuh.
- Audit trail sudah cukup untuk investigasi checkpoint-by-checkpoint.
- UX lapangan sudah lebih jelas untuk checkpoint berikutnya dan state submit.

Sisa penguatan untuk naik ke **ENTERPRISE READY**:

- Rotating/signed physical marker QR/NFC di sisi checkpoint fisik, bukan hanya scan proof per status.
- Full offline background queue untuk selfie besar.
- Metadata total/report parity di dashboard client.
- Pagination UI report admin/client yang lengkap.
