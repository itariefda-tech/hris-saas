---
title: "Rotation & Crew Migration and Rollback Runbook"
document_type: reference
status: ACTIVE
module: shift-work-mode
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references: []
---

> Reference only. Canonical module documentation and accepted ADRs take precedence.

# Rotation & Crew Migration and Rollback Runbook

## Scope

Runbook ini mengatur migration additive RCR-1 untuk:

- `shift_rotation_templates`;
- `shift_rotation_template_days`;
- `shift_crews`;
- `shift_crew_memberships`;
- ledger `shift_rotation_schema_migrations`;
- additive `shift_r1g_bulk_batches.operation_type`.

Migration tidak melakukan backfill atau mengubah `employee_rosters`, Assignment, Attendance,
Timesheet, Overtime, atau Payroll.

## Preconditions

Sebelum staging/production apply:

1. ambil backup database dengan mekanisme platform yang sudah disetujui;
2. pastikan target environment dan database benar;
3. hentikan sementara operator yang dapat membuat Rotation batch;
4. pastikan versi aplikasi mendukung schema RCR-1;
5. jalankan focused regression pada build yang sama;
6. simpan output JSON preflight dan checksum sebagai change evidence;
7. siapkan operational rollback sebelum apply.

Jangan menggunakan checksum dari environment lain.

## Preflight/Rehearsal

Perintah tanpa `--apply` bersifat rehearsal dan tidak membuat domain tables:

```powershell
python -m flask --app app shift-rotation-schema-migrate --json-output
```

Expected:

- `migration_key = shift-rotation-crew-rcr1-v1`;
- `rehearsed = true`;
- `applied = false`;
- `ready = true`;
- `source_checksum` tersedia;
- tidak ada foreign-key violation.

Simpan output dan gunakan `source_checksum` persis dari target environment.

## Apply

```powershell
python -m flask --app app shift-rotation-schema-migrate --apply --expected-checksum "<TARGET_PREFLIGHT_CHECKSUM>" --json-output
```

Apply harus ditolak bila checksum salah atau source schema berubah setelah preflight. Jangan
melewati checksum gate; ulangi preflight dan review perubahannya.

Expected setelah apply:

- `applied = true`;
- seluruh domain table tersedia;
- ledger status `applied`;
- before/after schema snapshot tersimpan;
- `PRAGMA foreign_key_check` kosong;
- replay command dengan checksum yang sama idempotent.

## Post-Apply Smoke

Verifikasi minimum:

1. halaman Rotasi & Regu terbuka untuk HR admin berizin;
2. Client Admin hanya melihat Client miliknya;
3. buat template draft kecil;
4. isi day slots dan aktifkan;
5. buat satu Crew dan Membership pada data smoke yang diizinkan;
6. buat preview satu Employee/satu tanggal;
7. pastikan preview zero-write;
8. Apply dan pastikan satu roster canonical serta audit trail tersedia;
9. reload Batch History;
10. jalankan Attendance resolver regression tanpa fallback template/Crew.

Gunakan data smoke terisolasi atau tenant pilot yang disetujui. Jangan memakai Employee
production acak.

## Rollback Decision

```text
Apakah empat domain table masih zero-use?
├── Ya  -> schema rollback dapat dipertimbangkan
└── Tidak -> schema rollback DILARANG; gunakan operational rollback
```

Zero-use berarti seluruh domain table mempunyai count nol. Keberadaan satu template draft
sudah membuat destructive schema rollback tidak aman.

## Zero-Use Schema Rollback

Hanya jalankan sebelum data Rotation dibuat:

```powershell
python -m flask --app app shift-rotation-schema-migrate --rollback --json-output
```

Expected:

- `rolled_back = true`;
- `zero_use_counts` seluruhnya nol;
- `operation_type_preserved = true`;
- foreign-key check kosong;
- ledger status `rolled_back`.

Rollback menghapus domain tables dalam reverse dependency order. Kolom batch
`operation_type` dipertahankan karena additive dan backward-compatible. Rollback tidak boleh
menghapus atau menulis ulang roster.

## Operational Rollback After Use

Jika domain sudah mempunyai data, command schema rollback harus gagal dengan arahan
`Gunakan operational rollback`.

Operational rollback:

1. cabut visibility/access Rotation melalui mekanisme deployment/feature control yang
   disetujui;
2. hentikan preview dan Apply baru;
3. pertahankan domain tables, batch history, audit, dan seluruh roster published;
4. Attendance tetap membaca `employee_rosters` yang sudah materialized;
5. jangan menghapus template, Crew, Membership, atau batch sebagai tindakan darurat;
6. kumpulkan batch key dan audit evidence terdampak;
7. lakukan perbaikan aplikasi forward atau restore aplikasi sesuai proses platform;
8. buka kembali fitur hanya setelah smoke dan regression hijau.

Tidak ada automatic unpublish roster. Koreksi roster setelah operational rollback mengikuti
workflow roster existing dan keputusan bisnis yang berwenang.

## Verification Queries

Gunakan client database read-only yang disetujui platform. Evidence minimum:

```sql
SELECT migration_key, status, source_checksum, applied_at, rolled_back_at
FROM shift_rotation_schema_migrations
WHERE migration_key = 'shift-rotation-crew-rcr1-v1';

SELECT operation_type, status, COUNT(*) AS total
FROM shift_r1g_bulk_batches
WHERE operation_type = 'rotation_generate'
GROUP BY operation_type, status;

SELECT source, COUNT(*) AS total
FROM employee_rosters
WHERE source = 'rotation_template'
GROUP BY source;

PRAGMA foreign_key_check;
```

Jangan menjalankan query mutation manual sebagai bagian verifikasi.

## Evidence to Retain

- backup/change ticket reference;
- preflight JSON dan checksum;
- apply/rollback JSON;
- migration ledger snapshot;
- foreign-key check;
- focused regression result;
- smoke batch key dan audit evidence;
- actor, environment, waktu, dan build identifier;
- alasan operational rollback bila digunakan.

## Local Rehearsal Evidence

RCR-5A automated rehearsal membuktikan preflight, checksum apply, zero-use rollback, re-apply,
foreign-key integrity, dan penolakan schema rollback setelah template dibuat. Bukti lokal ini
tidak menggantikan backup, staging rehearsal, deployment approval, atau production evidence.
