---
title: "WORKMODE-R0 — Contract Freeze and Observability"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/shift-work-mode.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# WORKMODE-R0 — Contract Freeze and Observability

Status: implemented  
Tanggal: 23 Juli 2026  
Sifat fase: additive, read-only observability, tidak mengubah keputusan runtime

## Frozen Vocabulary

| Key | Status | Label operasional | Aturan R0 |
|---|---|---|---|
| `ONSITE` | Operational | Office | Dapat dipilih pada Roster |
| `CLIENT_VISIT` | Operational | Visit | Dapat dipilih pada Roster |
| `REMOTE` | Operational | Remote | Dapat dipilih pada Roster |
| `MOBILE` | Legacy read-only | Mobile/Lapangan | Boleh dibaca untuk migrasi, tidak untuk write operasional baru |
| `HYBRID` | Legacy read-only | Hybrid | Boleh dibaca untuk migrasi, tidak untuk write operasional baru |

Key lain tidak termasuk vocabulary resmi. Pada fase strict resolver, key lain harus menghasilkan blocker dan tidak boleh menjadi ONSITE secara diam-diam.

## Domain Authority

```text
Daily Work Mode authority = Employee Roster

Assignment = konteks employment/placement, bukan pemilik Work Mode harian
Site       = konteks lokasi, bukan pemilik Work Mode harian
Policy     = definisi perilaku yang dipilih Roster
Attendance = immutable consumer dari snapshot Roster
```

R0 hanya membekukan keputusan ini. Penghapusan fallback runtime dilakukan bertahap setelah observability menunjukkan data aman.

## Work Mode × Attendance Policy Decision Table

| Concern | Work Mode Policy | Attendance Policy | Keputusan canonical |
|---|---|---|---|
| Site geofence | Menentukan apakah mode membutuhkan radius site | Menyediakan radius/metode lokasi | Work Mode menentukan kebutuhan; Attendance Policy menyediakan parameter validasi |
| GPS method allowed | Menyatakan kapabilitas mobile GPS | Mengizinkan/melarang metode GPS | Metode hanya boleh bila keduanya mengizinkan |
| QR method | Tidak menjadi bypass implisit | Mengizinkan/melarang QR | QR perlu trusted-site-proof rule tersendiri sebelum dapat menggantikan geofence |
| Selfie | Dapat mewajibkan selfie karena mode kerja | Dapat mewajibkan selfie karena attendance security | Hasil gabungan memakai aturan paling ketat (`OR`) |
| Task context | Menentukan kewajiban konteks pekerjaan | Tidak memiliki authority | Wajib divalidasi backend jika flag aktif |
| Client context | Menentukan kewajiban konteks kunjungan | Tidak memiliki authority | Wajib divalidasi backend jika flag aktif |
| Approval | Menyatakan kebutuhan workflow | Tidak memiliki workflow Work Mode | Unsupported sampai WORKMODE-R6; UI tidak boleh menjanjikan enforcement |

Decision table ini adalah target kontrak. R0 tidak mengaktifkan enforcement baru.

## Canonical Reason Codes

- `work_mode_missing`
- `work_mode_policy_not_found`
- `work_mode_policy_inactive`
- `work_mode_policy_tenant_mismatch`
- `work_mode_policy_not_effective`
- `work_mode_context_required`
- `work_mode_approval_required`
- `work_mode_snapshot_invalid`

## Required Immutable Snapshot Fields

- `work_mode`
- `work_mode_policy_version_id`
- `work_mode_policy_snapshot`
- `resolution_provenance`

`work_mode_policy_snapshot` harus memuat seluruh behavioral flags yang benar-benar digunakan. Implementasinya dilakukan pada WORKMODE-R2 sampai R4.

## Observability Command

```bash
.venv/bin/flask --app app:create_app work-mode-readiness-report --json-output
```

Scope tenant:

```bash
.venv/bin/flask --app app:create_app work-mode-readiness-report \
  --tenant-id <TENANT_ID> \
  --json-output
```

Report bersifat read-only dan memeriksa:

- duplicate policy dalam scope yang sama;
- policy key di luar vocabulary;
- scheduled Roster tanpa Work Mode explicit;
- policy Roster missing, inactive, cross-tenant, atau key mismatch;
- residu Work Mode pada Assignment;
- residu Work Mode pada Site;
- Attendance snapshot yang belum membekukan policy contract;
- gap static pada runtime snapshot contract saat ini.

Exit code `1` berarti blocker data ditemukan. Warning dan info tetap ditampilkan tetapi tidak menghalangi persiapan WORKMODE-R1.

## Acceptance and Stop Gate

WORKMODE-R0 selesai jika:

- vocabulary dan authority terdokumentasi;
- decision table disepakati sebagai kontrak target;
- reason code serta required snapshot fields tersedia;
- readiness report dapat dijalankan secara global dan per tenant;
- report terbukti tidak membuat/mengubah schema atau data;
- characterization tests lulus;
- temuan blocker data dapat dilihat sebelum strict resolver dikerjakan.

R0 tidak mengubah normalizer, resolver, Roster write, Attendance, Payroll, atau UI.
