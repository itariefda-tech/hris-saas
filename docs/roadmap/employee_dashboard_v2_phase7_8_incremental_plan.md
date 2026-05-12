# Employee Dashboard V2 Phase 7-8 Incremental Implementation

Tanggal: 2026-05-13
Status: first production-safe shell implemented; bottom-nav parent mapping synchronized.

## Prinsip

Melanjutkan pola Phase 3-6:

- V2 hanya presentation layer.
- Core action tetap memakai endpoint shared existing.
- AI employee V2 bersifat insight operasional, bukan keputusan otomatis.
- Personal Center hanya menampilkan dan mengubah data pegawai sendiri.
- Capability tetap menjadi gate untuk experience dan modul premium.

## Phase 7 - AI Smart Analysis

Route:

```text
/dashboard/pegawai-enterprise/ai
/dashboard/pegawai-enterprise/ai/investigation
```

Gate:

```text
employee_dashboard_enterprise + ai
```

Scope awal:

- AI KPI: security score, threat level, patrol coverage, incident today.
- AI Heatmap ringkas untuk site/checkpoint/incident desk.
- Smart Recommendation dari attendance, patrol, dan Patrol Ops summary.
- Suspicious Detection ringan dari long duty, low patrol coverage, dan incident pattern.
- AI Feed read-only.

Catatan:

- Tidak memakai endpoint admin AI yang role-nya admin-only.
- Tidak membuat model AI baru.
- Payload disusun dari dashboard V2 aggregator dan helper shared.
- AI Dashboard dan AI Investigation berada dalam group Smart Operations.
- Bottom nav parent untuk AI Dashboard dan AI Investigation adalah `Smart` / key `report`, bukan `Home`.

## Phase 8 - Employee Personal Center

Route:

```text
/dashboard/pegawai-enterprise/personal
```

Endpoint aggregator:

```text
GET /api/employee/dashboard-v2/personal
```

Shared endpoints yang dipakai action:

```text
POST /api/leave/request
GET  /api/leave/my
POST /api/user/profile_photo
GET  /api/payroll/my
GET  /api/chat/list
```

Scope awal:

- Leave & Permission form.
- Attendance Report pribadi.
- Profile & Archive summary.
- Profile photo upload.
- Payroll pribadi bila capability aktif.
- Communication Center summary bila aktif.
- Schedule summary bila aktif.
- Settings/device health summary.

## Risk Control

1. AI route redirect ke home jika capability AI belum aktif.
2. Personal Center tidak membuka report massal.
3. Leave action tetap memakai validation backend existing.
4. Profile photo upload tetap memakai endpoint user existing.
5. Payroll dan communication hanya tampil sebagai summary jika capability aktif.
6. Test memastikan AI gated dan Personal payload milik employee sendiri.
7. Test memastikan AI Investigation memakai parent bottom nav Smart/report.

## Next Stabilization

Urutan aman berikutnya:

1. Pecah Personal Center menjadi halaman detail jika konten mulai panjang.
2. Tambah archive document upload table khusus, bukan menumpang profile photo.
3. Tambah payroll slip detail view pribadi.
4. Tambah communication room detail yang tetap memakai `/api/chat/*`.
5. Tambah visual regression untuk AI tactical theme dan Personal mobile.
