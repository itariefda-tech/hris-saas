---
title: "Roadmap Fix Patroli Ops"
document_type: archive
status: ARCHIVED
superseded_by: docs/05-MODULES/patrol-ops.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Roadmap Fix Patroli Ops

Dokumen ini adalah roadmap perbaikan khusus fitur **Patroli Ops / Patroli Operasional** pada repo ini. Scope dokumen ini hanya mencakup operational log system: catatan patroli, gate log, insiden patroli ops, handover, dashboard admin patroli ops, dan dashboard client patroli ops.

Dokumen ini disesuaikan dengan keadaan kode saat ini:

- Input pegawai masuk lewat `POST /api/patrol/ops/create`.
- Timeline pegawai memakai `GET /api/patrol/ops/timeline`.
- Admin list/update memakai:
  - `GET /api/admin/patrol_ops/events`
  - `POST /api/admin/patrol_ops/events/update`
- Client list/update saat ini memakai:
  - `GET /api/client/patrol_ops/events`
  - `POST /api/client/patrol_ops/events/update`
- Storage utama saat ini:
  - `patrol_operational_events`
  - `patrol_reports`
- Role admin aktual:
  - `hr_superadmin`
  - `manager_operational`
  - `supervisor`
  - `admin_asistent`
- Role client aktual:
  - `client_admin`
  - `client_assistant`
  - `client_supervisor`
  - `client_operational`

## Status Saat Ini

Flow dasar sudah hidup:

1. Pegawai input aktivitas Patroli Ops dari dashboard mobile.
2. Server menyimpan event ke `patrol_operational_events`.
3. Server membuat turunan ke `patrol_reports`.
4. Admin bisa melihat event di halaman `admin_patroli_ops`.
5. Client bisa melihat event di dashboard client.

Namun status belum final production karena:

- Scope akses admin Patroli Ops belum aman.
- Client masih bisa mengubah status event.
- Report/KPI/export masih berpotensi terpotong `LIMIT 1000`.
- Duplicate logic untuk gate log terlalu kasar.
- Audit trail Patroli Ops belum lengkap.
- Insert event dan report belum menjadi transaksi tunggal.

---

# Prioritas 1 - Amankan Scope Patroli Ops

## Problem

Admin dapat membaca atau update event lintas site apabila mengetahui `site_id` atau `event_id`. Ini adalah bug access control khusus Patroli Ops.

Endpoint target:

- `GET /api/admin/patrol_ops/events`
- `POST /api/admin/patrol_ops/events/update`
- `GET /api/client/patrol_ops/events`
- `POST /api/client/patrol_ops/events/update`

## Fix

Buat helper khusus Patroli Ops, bukan helper umum dashboard.

Contoh arah implementasi:

```python
def patrol_ops_allowed_site_ids(user):
    if not user:
        return set()
    if user.role == "hr_superadmin":
        return None  # all sites
    if user.role == "manager_operational":
        if user.client_id:
            return set(_site_ids_for_client(user.client_id))
        return None  # jika memang role ini global
    if user.role in {"supervisor", "admin_asistent"}:
        return set(_get_supervisor_site_ids(user.id))
    if user.role in CLIENT_ROLES:
        return {int(user.site_id or 0)} if user.site_id else set()
    return set()


def user_can_access_patrol_ops_event(user, event):
    if not user or not event:
        return False
    allowed_sites = patrol_ops_allowed_site_ids(user)
    if allowed_sites is None:
        return True
    return int(_row_get(event, "site_id") or 0) in allowed_sites
```

Catatan:

- Jangan percaya `site_id` dari request.
- Untuk list admin, filter `site_id` request harus dipotong oleh allowed sites.
- Untuk update admin/client, ambil event dulu dari DB lalu cek `user_can_access_patrol_ops_event`.
- Untuk client, tetap validasi `client_id` dan `site_id` dari `_client_site_context`.

## Acceptance Criteria

- Supervisor site A tidak bisa read/update event site B.
- Client site A tidak bisa read/update event site B.
- HR superadmin tetap bisa melihat semua.
- Request dengan `site_id` di luar scope menghasilkan `403`.

---

# Prioritas 2 - Client Harus Read Only

## Problem

Client dashboard saat ini masih bisa melakukan:

- `Review`
- `Resolve`

Ini merusak integritas Patroli Ops jika client hanya berperan sebagai observer/report viewer.

## Fix Backend

Endpoint ini harus diblok untuk semua client role:

```text
POST /api/client/patrol_ops/events/update
```

Contoh:

```python
@app.route("/api/client/patrol_ops/events/update", methods=["POST"])
def client_patrol_ops_events_update():
    user = _current_user()
    _require_client_user(user)
    return jsonify(ok=False, message="Client hanya dapat melihat report Patroli Ops."), 403
```

## Fix Frontend

File target:

```text
static/js/client_dashboard.js
```

Hapus dari render client Patroli Ops:

- tombol `Review`
- tombol `Resolve`
- input `Supervisor note`
- click handler `data-client-patrol-ops-action`

Tambahkan label:

```text
Status: View Only (Official Report)
```

## Acceptance Criteria

- Client tidak melihat tombol update status.
- Client tidak bisa update status lewat API manual.
- Admin tetap bisa review/resolve sesuai scope.

---

# Prioritas 3 - Report Patroli Tidak Boleh Terpotong

## Problem

List admin/client memakai `limit=1000`, lalu summary dan CSV dihitung dari data yang sama. Jika data lebih dari 1000, dashboard, KPI, analytics, dan export menjadi salah tanpa warning.

## Fix

Pisahkan tiga kebutuhan:

1. **List UI**
   - gunakan pagination
   - contoh: `limit=100`, `offset=0`

2. **KPI / analytics**
   - gunakan query agregat tanpa limit list
   - contoh:

```sql
SELECT COUNT(*) AS total
FROM patrol_operational_events
WHERE ...

SELECT COUNT(*) AS open
FROM patrol_operational_events
WHERE status = 'open' AND ...

SELECT COUNT(*) AS critical
FROM patrol_operational_events
WHERE severity = 'critical' AND ...
```

3. **Export**
   - jangan memakai list limited
   - export batch per 1000 row atau streaming

## UI Indicator

Tambahkan indikator:

```text
Menampilkan 100 dari 5234 data
```

## Acceptance Criteria

- KPI tetap benar walaupun data >1000.
- CSV export tidak hilang diam-diam.
- UI menampilkan jumlah data total dan jumlah yang sedang ditampilkan.

---

# Prioritas 4 - Duplicate Gate Log

## Problem

Duplicate detection saat ini belum memasukkan field gate penting. Dua kendaraan berbeda yang masuk cepat dapat dianggap duplikat bila category/event/note sama.

## Fix

Duplicate key untuk Patroli Ops minimal memasukkan:

```python
duplicate_key = (
    assignment_id,
    employee_user_id,
    site_id,
    category,
    event_type,
    vehicle_plate,
    direction,
    note,
)
```

Untuk `handover`, pertimbangkan ikutkan `checklist_json`. Untuk foto, pertimbangkan hash file jika ingin akurat.

## Acceptance Criteria

- Mobil A dan mobil B dalam 60 detik tidak tertolak sebagai duplikat.
- Submit double click dengan payload sama tetap tertolak.

---

# Prioritas 5 - Audit Trail Patroli Ops

## Problem

Belum ada audit trail lengkap untuk:

- create event
- review event
- resolve event
- export report

Critical incident memang mencatat audit, tetapi aktivitas normal belum.

## Fix

Gunakan `_log_audit_event` yang sudah ada.

Pasang pada:

- setelah create event berhasil
- setelah status berubah `open -> reviewed`
- setelah status berubah `open/reviewed -> resolved`
- saat export CSV admin/client

Contoh:

```python
_log_audit_event(
    entity_type="patrol_operational_event",
    entity_id=event_id,
    action="CREATE",
    actor=user,
    summary="Patroli Ops event dibuat.",
    details={"category": category, "site_id": site_id},
)
```

## Acceptance Criteria

- Setiap event punya audit create.
- Review/resolve mencatat actor, role, waktu, dan status target.
- Export CSV tercatat sebagai audit action.

---

# Prioritas 6 - Konsistensi Event vs Report

## Problem

Saat ini create Patroli Ops melakukan:

1. insert `patrol_operational_events`
2. insert `patrol_reports`

Namun belum menjadi satu transaksi tunggal. Jika insert report gagal, event bisa tersimpan tanpa report.

## Keputusan Sumber Data

Rekomendasi:

```text
patrol_operational_events = source of truth
patrol_reports = turunan opsional untuk laporan legacy/rekap
```

## Fix

Bungkus create event dan create report dalam satu transaksi, atau buat helper tunggal:

```python
def create_patrol_ops_event_with_report(...):
    conn = _db_connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        event_id = insert_event_with_conn(conn, ...)
        report_id = insert_report_with_conn(conn, event_id, ...)
        conn.commit()
        return event_id, report_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
```

## Acceptance Criteria

- Tidak ada event baru tanpa report, kecuali memang report table dinonaktifkan secara sadar.
- Status event dan report selalu sinkron setelah review/resolve.

---

# Prioritas 7 - Cleanup Patroli Ops

Ini bukan blocker, tetapi perlu untuk kerapian production.

## Naming API

Saat ini campur:

- `/api/patrol/ops/...`
- `/api/admin/patrol_ops/...`
- `/api/client/patrol_ops/...`

Pilih satu gaya untuk endpoint baru:

```text
/api/patrol_ops/...
```

Atau:

```text
/api/patrol-ops/...
```

Jangan ubah endpoint lama secara breaking tanpa alias/deprecation.

## Field Consistency

Samakan istilah utama:

- event timestamp: `created_at`
- text utama: `note`

Jika `patrol_reports` tetap dipakai, mapping ke `report_time` dan `description` harus terdokumentasi.

## UX Pegawai

Minimal:

- kompres foto sebelum upload
- retry upload saat koneksi gagal
- draft lokal untuk form yang gagal submit
- pesan error yang membedakan validasi server vs koneksi

---

# Urutan Eksekusi

## Hari 1 - Critical

1. Scope access fix.
2. Client read-only.
3. Report limit fix.

## Hari 2 - Reliability

4. Duplicate gate logic.
5. Audit trail.
6. Transaction event + report.

## Hari 3 - Cleanup

7. Naming API.
8. Field consistency.
9. UX pegawai: compress, retry, draft.

---

# Final Judgment Khusus Patroli Ops

Kondisi setelah Prioritas 1 sampai 7:

- Flow pegawai -> server -> admin/client sudah hidup.
- Scope akses Patroli Ops sudah dibatasi per role/site/client.
- Client sudah read-only.
- KPI/report/export tidak memakai list UI yang terpotong.
- Duplicate gate log sudah memasukkan konteks kendaraan.
- Audit trail create/review/resolve/export sudah dicatat.
- Create event dan report sudah menjadi transaksi tunggal.
- Endpoint pegawai sudah punya alias non-breaking `/api/patrol_ops/...`.
- UX pegawai sudah punya kompres foto, retry koneksi, dan draft lokal untuk form.

Status:

```text
Production Ready (Controlled)
```

---

# Progress Implementasi

## Selesai

- Prioritas 1: scope access Patroli Ops diamankan dengan helper khusus dan validasi read/update.
- Prioritas 2: client Patroli Ops dibuat read-only dari backend dan frontend.
- Prioritas 3: list UI dibatasi 100 data, summary memakai agregasi penuh, export tidak lagi memakai list terpotong.
- Prioritas 4: duplicate gate log memasukkan `vehicle_plate` dan `direction`.
- Prioritas 5: audit trail lengkap untuk create, review, resolve, dan export CSV.
- Prioritas 6: create `patrol_operational_events` dan turunan `patrol_reports` memakai transaksi tunggal; `patrol_operational_events` menjadi source of truth.
- Prioritas 7: alias endpoint `/api/patrol_ops/...`, field utama tetap `created_at`/`note`, UX mobile ditambah kompres foto, retry koneksi, dan draft lokal.

## Pending

- Tidak ada item blocking pada roadmap Prioritas 1 sampai 7.

---

# Audit Lanjutan - Critical User Action Failure Patroli Ops

Tanggal audit: 2026-05-07

Scope audit ini hanya submit aktivitas Patroli Ops dari dashboard pegawai:

- Submit aktivitas patroli/catatan.
- Submit gate log.
- Submit incident.
- Submit handover.

Alur yang dicek:

1. Tombol UI.
2. Event listener.
3. Function handler.
4. Validation.
5. Fetch/API call.
6. Backend response.
7. Frontend response handling.
8. Success/error alert.
9. UI reset/state update.

## 🔴 CRITICAL SUBMIT FAILURE

- **Event listener Patroli Ops bisa tidak pernah terpasang jika initializer lain error lebih dulu**
  - File: `static/js/dashboard_employee_mobile.js:2520-2534`
  - Root cause: `initPatrolOps()` dipanggil paling akhir dalam satu blok `DOMContentLoaded` yang juga menjalankan banyak initializer lain: `checkLocationStatus()`, `restoreAttendanceState()`, `updatePresenceReadiness()`, `initLeaveActions()`, `initPatrol()`, dan lain-lain. Tidak ada isolasi `try/catch` per initializer. Jika salah satu fungsi sebelum `initPatrolOps()` throw exception, eksekusi berhenti sebelum event listener di `static/js/dashboard_employee_mobile.js:1546-1552` dipasang.
  - Impact ke user lapangan: tombol `Kirim Aktivitas` terlihat normal tetapi klik tidak menghasilkan apa-apa, request tidak terkirim, alert inline tidak berubah dari status loading, dan tidak ada feedback jelas.
  - Evidence:
    - Tombol UI ada di `templates/dashboard/employee.html:541`.
    - Listener submit/click baru dipasang di `static/js/dashboard_employee_mobile.js:1546-1552`.
    - Pemanggilan `initPatrolOps()` baru terjadi di `static/js/dashboard_employee_mobile.js:2534`.
  - Rekomendasi exact:
    - Panggil `initPatrolOps()` lebih awal dan terisolasi.
    - Bungkus setiap initializer dashboard dengan helper aman, contoh `safeInit("Patroli Ops", initPatrolOps)`.
    - Jika init gagal, tulis alert inline ke `#patrolOpsAlert`, bukan hanya `console.error`.

- **Alert submit masih bergantung pada JS berhasil load dan init sukses**
  - File: `templates/dashboard/employee.html:508-510`, `static/js/dashboard_employee_mobile.js:629-650`
  - Root cause: fallback HTML hanya menampilkan pesan "Modul Patroli Ops sedang memuat". Alert validasi nyata baru aktif setelah file JS load dan `initPatrolOps()` sukses. Jika JS gagal sebelum bind, user tetap melihat form dan tombol, tetapi tidak mendapat alasan teknis kenapa tombol tidak bekerja.
  - Impact ke user lapangan: submit bisa diam total pada perangkat/browser tertentu, terutama jika ada error JS dari modul lain sebelum init Patroli Ops.
  - Rekomendasi exact:
    - Tambahkan listener minimal inline/deferred khusus tombol Patroli Ops atau jalankan bootstrap Patroli Ops sebelum modul lain.
    - Tambahkan health marker, misalnya `document.body.dataset.patrolOpsReady = "true"` setelah binding sukses.
    - Ubah pesan default alert menjadi instruksi operasional: "Modul belum siap. Refresh atau hubungi admin jika tombol tidak merespon."

## 🟠 MAJOR UX FAILURE

- **Retry memakai FormData yang sama dan bisa membuat state user tidak sinkron**
  - File: `static/js/dashboard_employee_mobile.js:779-789`
  - Root cause: retry dilakukan otomatis setelah `safeFetch()` gagal koneksi, tetapi memakai objek `FormData` yang sama dan tidak memakai idempotency key. Jika request pertama sebenarnya sudah sampai server namun response putus, retry kedua bisa menghasilkan `409 DuplicateSubmissionError`.
  - Impact ke user lapangan: user melihat error/duplicate padahal aktivitas mungkin sudah tersimpan. Ini membuat user mengira submit gagal lalu mencoba berulang.
  - Rekomendasi exact:
    - Tambahkan `client_request_id`/idempotency key pada payload.
    - Simpan `client_request_id` di draft sampai backend mengembalikan sukses.
    - Backend harus return existing event untuk idempotency key yang sama, bukan `409`.

- **Upload foto bisa membuat tombol terlihat loading lama tanpa timeout**
  - File: `static/js/dashboard_employee_mobile.js:732-772`, `static/js/dashboard_employee_mobile.js:951-956`
  - Root cause: kompres foto memakai `FileReader`, `Image`, canvas, dan `toBlob()` tanpa batas waktu. Jika browser mobile gagal decode image besar/format tertentu atau `toBlob()` lambat, proses submit menunggu Promise selesai.
  - Impact ke user lapangan: tombol disabled, status berhenti di "Foto sedang dikompres...", request belum terkirim.
  - Rekomendasi exact:
    - Tambahkan timeout kompres, misalnya 8-10 detik, lalu fallback upload file asli.
    - Tampilkan progress/status "foto gagal dikompres, mengirim file asli".

- **Backend upload error belum ditangkap sebagai response JSON yang jelas**
  - File: `app.py:1262-1263`
  - Root cause: `_save_upload()` bisa raise `ValueError` dari validasi file. Endpoint `patrol_ops_create()` belum membungkus upload dengan `try/except ValueError`.
  - Impact ke user lapangan: file terlalu besar/invalid bisa berubah menjadi response error umum. Frontend hanya menampilkan "Permintaan gagal" atau pesan generik, bukan alasan operasional.
  - Rekomendasi exact:
    - Bungkus `_save_upload()`:
      ```python
      try:
          photo_path = _save_upload(...)
      except ValueError as err:
          return jsonify(ok=False, message=str(err)), 400
      ```

- **Timeline loading flag tidak memakai `finally`**
  - File: `static/js/dashboard_employee_mobile.js:888-894`
  - Root cause: `patrolOpsLoading = false` dilakukan setelah `safeFetch()`, tetapi bukan dalam `finally`. Saat ini `safeFetch()` menangkap error network, namun jika ada exception tak terduga sebelum reset, timeline bisa tidak load lagi.
  - Impact ke user lapangan: setelah submit sukses, timeline bisa tidak refresh dan user mengira aktivitas tidak masuk.
  - Rekomendasi exact:
    - Ubah `loadPatrolOpsTimeline()` memakai `try/finally`.
    - Tampilkan alert jika timeline gagal refresh setelah submit sukses.

## 🟡 MINOR

- **Ada dua jalur listener untuk submit**
  - File: `static/js/dashboard_employee_mobile.js:1546-1550`
  - Root cause: form memakai listener `submit`, tombol juga memakai listener `click` dengan `preventDefault()` lalu memanggil handler yang sama. Ini memperkuat mobile tap, tetapi jika `initPatrolOps()` dipanggil ulang, listener bisa dobel karena belum ada guard `patrolOpsBound`.
  - Impact ke user lapangan: risiko submit dobel/race jika halaman melakukan re-init di masa depan.
  - Rekomendasi exact:
    - Tambahkan guard module-level `let patrolOpsBound = false`.
    - Jika sudah bound, jangan pasang listener lagi.

- **Severity tersembunyi tetap terkirim untuk kategori non-incident**
  - File: `templates/dashboard/employee.html:528-531`, `static/js/dashboard_employee_mobile.js:935`
  - Root cause: select severity default `warning` selalu dikirim walau kategori `activity`, `gate`, atau `handover`.
  - Impact ke user lapangan/admin: aktivitas biasa bisa terlihat sebagai warning di dashboard, membuat monitoring noisy.
  - Rekomendasi exact:
    - Kirim severity hanya saat kategori `incident`, atau set `low` untuk kategori selain incident.

- **Handover bisa membawa `event_type` lama dari kategori sebelumnya**
  - File: `static/js/dashboard_employee_mobile.js:830`, `static/js/dashboard_employee_mobile.js:930-931`
  - Root cause: field `event_type` hanya disembunyikan saat handover, nilainya tidak dikosongkan sebelum submit.
  - Impact ke user lapangan/admin: payload handover bisa tercatat dengan event type lama seperti `area_check`.
  - Rekomendasi exact:
    - Saat `setPatrolOpsCategory("handover")`, kosongkan `patrolOpsEventType.value`.
    - Saat submit, pakai `event_type = category === "handover" ? "" : eventTypeValue`.

## 💡 RECOMMENDATION

- **Fix pertama yang paling penting**
  - Buat bootstrap khusus Patroli Ops yang tidak tergantung modul lain:
    ```js
    function safeInit(name, fn){
      try {
        fn();
      } catch (err) {
        console.error(`${name} init gagal`, err);
        if (name === "Patroli Ops") {
          showPatrolOpsAlert("error", "Modul Patroli Ops gagal siap. Refresh halaman atau hubungi admin.");
        }
      }
    }

    document.addEventListener("DOMContentLoaded", () => {
      safeInit("Patroli Ops", initPatrolOps);
      safeInit("Theme", initTheme);
      safeInit("Profile", initProfile);
      // modul lain...
    });
    ```

- **Tambahkan guard listener**
  - File target: `static/js/dashboard_employee_mobile.js`
  - Tambahkan:
    ```js
    let patrolOpsBound = false;

    function initPatrolOps(){
      if (!patrolOpsForm || patrolOpsBound) return;
      patrolOpsBound = true;
      ...
    }
    ```

- **Tambahkan idempotency submit**
  - File target frontend: `static/js/dashboard_employee_mobile.js`
  - File target backend: `app.py`
  - Payload: `client_request_id`.
  - Backend simpan field atau audit/dedupe key agar retry tidak membuat user melihat error palsu.

- **Tangkap error upload sebagai JSON**
  - File target: `app.py:1262-1263`
  - Return `400` dengan `message` yang bisa langsung ditampilkan alert frontend.

- **Timeout kompres foto**
  - File target: `static/js/dashboard_employee_mobile.js:732-772`
  - Jika kompres lewat batas waktu, upload file asli dan tampilkan alert info.

## Kesimpulan Audit Submit

Masih ada potensi **Critical User Action Failure** walaupun handler submit dan alert sudah ada, karena akar risiko terbesar ada pada **urutan bootstrap JavaScript**: listener Patroli Ops dipasang terlalu akhir dan tidak diisolasi dari error modul lain. Ini bisa menjelaskan gejala lapangan: tombol terlihat, browser sudah refresh, tetapi klik tetap tidak menghasilkan request ataupun alert.
