---
title: Roster Publication Operational Runbook
document_type: runbook
status: ACTIVE
module: shift-work-mode
last_verified: 2026-08-27
verified_against_commit: worktree
---

# Roster Publication Operational Runbook

## Authority

`employee_rosters` tetap daily schedule authority. Publication adalah lifecycle,
snapshot, dan audit evidence. Attendance event menyimpan `roster_publication_key`
untuk traceability.

## Monitor Drift

Jalankan setiap 10 menit per tenant yang publication gate-nya aktif:

```bash
docker exec hris-saas flask roster-publication-monitor-process \
  --tenant-id 5 --work-date 2026-09-01 --json-output
```

Exit `0` berarti sehat. Exit non-zero berarti drift, publication missing saat gate
aktif, atau Attendance provenance mismatch ditemukan. Notifikasi in-app dibuat
secara idempotent untuk HR/Schedule operator; replay state yang sama tidak membuat
duplikasi.

## Verify Roster to Attendance

Setelah employee UAT melakukan check-in nyata:

```bash
docker exec hris-saas flask roster-attendance-chain-verify \
  --tenant-id 5 --site-id 7 --work-date 2026-09-01 --json-output
```

Status:

- `WAITING_ATTENDANCE`: belum ada event nyata; jangan membuat event sintetis.
- `EVIDENCE_RECORDED`: event nyata membawa publication key aktif.
- `PROVENANCE_MISMATCH`: hentikan UAT dan investigasi writer/snapshot.
- `PUBLICATION_MISSING`: Work Schedule belum dipublikasikan.

`evidenced_employee_count` menunjukkan Employee yang sudah memiliki event dengan
publication key aktif. `missing_employee_count` adalah cakupan yang belum memiliki
bukti event pada tanggal pemeriksaan, bukan otomatis kegagalan sebelum jam kerja.
Off-day tidak masuk denominator dan publication lintas-site tetap di-resolve melalui
item Roster milik site, bukan menjadi schedule authority baru.

## Dashboard Coverage per Site

Buka `Work Schedule → Finalisasi`. Tabel `Coverage Roster → Attendance per Site`
menampilkan hari kerja terjadwal, hari yang tercakup publication, employee-day yang
memiliki event dengan publication key aktif, gap bukti, dan provenance mismatch.

- `belum dipublikasikan` harus ditutup melalui Finalisasi/backfill terkontrol;
- `belum ada bukti` harus dibaca sesuai jam operasional dan tidak otomatis incident;
- `mismatch` adalah alert: hentikan UAT/check-in lanjutan dan investigasi writer;
- dashboard dan verifier tidak pernah membuat Attendance sintetis.

## Revision SOP

1. Buka detail publication dan periksa drift.
2. Lakukan koreksi melalui owner yang benar: Roster Harian, Penggantian, atau flow
   koreksi terkait; jangan edit database langsung.
3. Buka Finalisasi pada scope/periode yang sama.
4. Klik Finalisasi Ulang.
5. Pastikan publication lama menjadi `SUPERSEDED` dan publication baru `PUBLISHED`.
6. Jalankan drift monitor sampai `ok=true`.
7. Jalankan chain verifier untuk event Attendance setelah republication.

## Sign-off Evidence

- Export CSV dari detail publication.
- Simpan publication key, checksum, periode, scope, actor, jumlah Employee/Roster.
- Lampirkan output drift report `ok=true`.
- Lampirkan output chain verifier setelah check-in nyata.
- Sign-off minimal HR Operations dan PIC site.
