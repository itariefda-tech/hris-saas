---
title: "Employee NIP Generator Audit"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/employee.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Employee NIP Generator Audit

## Current state

- Form create dan edit Admin memakai `templates/dashboard/partials/employee_create_form.html`.
- Dashboard Client memiliki form employee legacy terpisah di `templates/dashboard/client.html`; generator tahap ini dipasang pada Employee Data Tab 6 Admin sebagai flow canonical create/edit.
- Field NIP UI bernama `employee_number`; penyimpanan canonical adalah `employees.employee_number`.
- `employees.nik` adalah compatibility legacy untuk nomor pegawai. Nomor kependudukan terpisah pada `employees.ktp_number` dan tidak diubah.
- Tanggal masuk form bernama `hire_date` dan disinkronkan ke employment `join_date`.
- Create/update Admin berada pada `admin.employees_create` dan `admin.employees_update`.
- Keunikan existing berlaku per tenant melalui index employee number dan `_employee_conflict`.
- Permission create/action employee sudah tersedia: `manage_employees_add` dan `manage_employees_actions`.
- Modal existing memakai pola dialog/modal dashboard; generator menggunakan native `dialog` untuk fokus dan ESC.

## Keputusan

- Tidak melakukan rename massal `nik` karena banyak consumer legacy masih menggunakannya sebagai fallback NIP.
- Tidak menyentuh `ktp_number`.
- Generator menggunakan `employees.employee_number` dan metadata additive.
