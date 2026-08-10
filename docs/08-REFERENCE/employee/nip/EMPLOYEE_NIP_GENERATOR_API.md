---
title: "Employee NIP Generator API"
document_type: reference
status: ACTIVE
module: employee
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references: []
---

> Reference only. Canonical module documentation and accepted ADRs take precedence.

# Employee NIP Generator API

## `POST /api/employees/nip/generate`

Memerlukan sesi Admin dan permission pengelolaan/tambah employee. Untuk regenerate employee existing juga diperlukan `manage_employees_actions`.

Payload:

```json
{
  "first_join_date": "2026-07-21",
  "employee_group_code": "03",
  "employee_id": null
}
```

Response sukses memuat `date_component`, kode dan nama kelompok, sequence numerik, `sequence_component`, dan NIP 13 digit. Error validasi menggunakan kode `FIRST_JOIN_DATE_*`, `EMPLOYEE_GROUP_*`, `NIP_SEQUENCE_UNAVAILABLE`, `NIP_ALREADY_EXISTS`, atau `NIP_GENERATION_FAILED`.

Endpoint hanya mereservasi NIP. Penyimpanan employee tetap melalui create/update employee existing.
