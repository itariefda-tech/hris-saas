---
title: "PKWT Import Specification"
document_type: reference
status: ACTIVE
module: pkwt
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references: []
---

> Reference only. Canonical module documentation and accepted ADRs take precedence.

# PKWT Import Specification

Preview menerima `.xlsx`, membaca sheet pertama, mengabaikan kolom terbilang, mencocokkan Employee berdasarkan NIK dan Assignment aktif berdasarkan Employee + Project + Penempatan. Hasil setiap baris adalah `READY` atau `ERROR`; duplicate nomor surat ditolak. Preview tidak melakukan commit dan tidak membuat master data baru.

Commit import massal sengaja belum dibuka sampai token preview/idempotency dan konfirmasi pengguna diterapkan.
