---
title: "Employee NIP Generator Implementation"
document_type: reference
status: ACTIVE
module: employee
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references: []
---

> Reference only. Canonical module documentation and accepted ADRs take precedence.

# Employee NIP Generator Implementation

Format NIP adalah `YYMMDD + KK + NNNNN`. Kode canonical saat ini adalah `02` Head Office dan `03` Site / Branch.

Sequence `EMPLOYEE_NIP` bersifat global, monotonik, tidak reset, dan disimpan pada `employee_nip_sequences`. Generate memakai transaksi SQLite `BEGIN IMMEDIATE`, menaikkan sequence, memeriksa collision, lalu membuat reservasi unik pada `employee_nip_reservations`.

Nomor dikonsumsi saat Generate. Gap diperbolehkan bila form dibatalkan; duplicate tidak diperbolehkan. Employee tidak disimpan oleh modal. Saat form employee disimpan, reservasi dicocokkan dengan NIP dan metadata `first_join_date`, `employee_group_code`, serta `employee_sequence` ditetapkan pada employee.

Field NIP tetap editable. Nilai manual pada field saat Save selalu menjadi sumber terkuat. Jika NIP hasil generator diubah manual, reservasi lama tidak ditetapkan ke employee dan tidak menimpa nilai manual tersebut.

Prioritas tanggal awal modal: `first_join_date`, lalu `hire_date`/`join_date`, lalu kosong. Regenerate hanya tersedia bagi user yang juga memiliki permission tindakan employee dan selalu meminta konfirmasi UI.
