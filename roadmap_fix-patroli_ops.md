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
