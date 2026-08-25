---
title: Employee Bulk Actions Phase H Selection and Read-only Preview
document_type: evidence
status: ACTIVE
module: employee
concern: employee-bulk-assisted-account
owner: employee-platform
last_verified: 2026-08-25
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - services/employee/bulk_preview.py
  - static/js/employee_bulk_phase_h.js
  - templates/dashboard/admin_employees.html
  - tests/test_employee_bulk_phase_h.py
---

# Employee Bulk Actions — Phase H

Status: **COMPLETE — selection UI and read-only preview foundation**

Phase H mengimplementasikan mode pilih current-page dan eligibility preview untuk
Movement, Resign, archive, serta assisted account. Fase ini tidak mempunyai execute
endpoint dan tidak membuat atau mengubah Employee, User, credential, Assignment, PKWT,
Attendance, Payroll, Movement request, maupun resignation.

## Outcome

- Tombol utama memakai label `Pilih`; saat aktif menjadi `Batal pilih`.
- Menu `⋮` per baris disembunyikan dan diganti checkbox pada kolom yang sama.
- Header menyediakan `Pilih semua` untuk baris yang rendered pada halaman aktif.
- Selected count dan collective `⋮` selalu terlihat; collective menu disabled ketika
  tidak ada pilihan dan accessible name mengikuti jumlah Employee terpilih.
- Mobile memakai action bar fixed/sticky dengan target aksi minimal 44 px.
- Keluar mode pilih, filter, search, pagination, dan reload memperingatkan operator
  sebelum selection yang belum kosong dihapus.
- Preview modal membedakan `eligible`, `blocked`, dan `unchanged`, serta selalu
  menyatakan bahwa eksekusi belum tersedia.

## Read-only API contract

`POST /dashboard/admin/employees/bulk/preview` menerima JSON berikut dengan CSRF:

```json
{
  "action": "movement|resign|archive|account_provision",
  "employee_ids": [1, 2]
}
```

Response sukses membawa `phase=H`, `read_only=true`,
`execute_available=false`, batas action, aggregate count, dan hasil per Employee.
Tidak ada preview token atau idempotency command pada fase ini karena belum ada
mutation. Phase I wajib menambahkan persistence/version/digest yang diperlukan sebelum
execute pertama tersedia.

| Action | Limit | Permission | Eligibility preview |
| --- | ---: | --- | --- |
| Movement | 50 | `employee_movement.create` | lifecycle aktif, root aktif, warning untuk Movement terbuka |
| Resign | 20 | `employee.resign.bulk` **dan** `manage_employees_actions` | lifecycle aktif, open resignation blocker, Assignment impact warning |
| Nonaktifkan / Arsipkan | 20 | `employee.archive.bulk` | hanya Draft/inactive tanpa operational dependency |
| Daftarkan akun oleh Admin | 50 | `employee_account.provision` | login-eligible, work email valid, exact tenant/role account state |

Permission sensitif baru default-off untuk role selain `hr_superadmin`; UI hanya
menampilkan action yang diizinkan, sedangkan service mengulang permission dan tenant
scope. ID tenant lain menghasilkan not-found generik tanpa membocorkan nama atau email.

Archive preview memblokir open Movement/Resign, Assignment aktif,
Attendance/Payroll dependency, dan akun aktif. Account preview mempertahankan User
same-tenant existing sebagai `unchanged`; User role/tenant lain menjadi blocker dan
tidak pernah diambil alih atau di-reset.

## Traceability

```text
Pilih / checkbox
→ collective ⋮
→ POST preview + CSRF
→ EmployeeBulkPreviewService
→ exact actor tenant + action permission
→ Employee/User/dependency read-only queries
→ eligible / blocked / unchanged response
→ preview modal
```

Tidak ada service method yang melakukan `INSERT`, `UPDATE`, `DELETE`, schema ensure,
commit, audit mutation, atau credential generation. Automated snapshot membandingkan
Employee, Employment, User, dan Assignment sebelum/sesudah service serta API preview.

## Verification evidence

Command final:

```bash
.venv/bin/python -m pytest -q \
  tests/test_employee_bulk_phase_h.py \
  tests/test_employee_account_registration_filter_playwright_e2e.py \
  tests/test_employee_dashboard_v2.py \
  tests/test_employee_movement_rbac_ui_stage6.py
```

Result: **49 passed, 0 failed, 0 skipped** in 946.19 seconds.

Setelah archive identity-conflict hardening terakhir, service/API subset diulang dengan
hasil **4 passed, 2 browser deselected** in 52.81 seconds; documentation test tetap
**1 passed**.

Coverage yang terbukti:

- empat action preview dan batas 50/20;
- default-off permission, exact Resign dual-permission, dan API denial;
- tenant isolation tanpa foreign Employee PII disclosure;
- eligible/blocked/unchanged classification;
- no-mutation database snapshot;
- normal row `⋮` ke checkbox dan selected count;
- read-only account preview pada Chromium desktop;
- fixed action toolbar pada viewport mobile 390 × 844;
- compatibility List Employee, account filter, dashboard, dan Movement RBAC.

Static verification juga lulus melalui Python compile, Node syntax check, dan
`git diff --check` sebelum documentation gate final.

## Boundary and next recommendation

Phase H belum mengizinkan mutation atau deployment. Langkah berikutnya adalah
**Phase I — batch coordinator dan Movement Draft creation**, prioritas architecture/data
integrity. Phase I aman dikerjakan lokal pada disposable database setelah dimulai oleh
owner, tetapi external migration/deploy tetap membutuhkan persetujuan eksplisit.
