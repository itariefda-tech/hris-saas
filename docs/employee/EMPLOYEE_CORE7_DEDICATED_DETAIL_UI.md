# Employee Core 7 - Dedicated Detail UI

Date: 2026-07-12
Status: Implemented; list modal removed

## Root Cause

Core 7 sebelumnya dirender sebagai modal besar di Employee List. Personal bahkan terpecah menjadi tab Personal, Identity, Address, dan Emergency sehingga navigasi tidak merepresentasikan tujuh klasifikasi utama dan state tidak dapat dipertahankan lewat URL.

## Architecture After

- `GET /dashboard/admin/employees/{employee_id}?tab={core7-tab}` menjadi shell detail.
- Employee Header dan tujuh binder tab dirender server-side.
- Hanya tab aktif yang dimuat melalui API existing; tab lain lazy-load saat dibuka.
- URL menggunakan History API sehingga refresh dan Back/Forward mempertahankan tab.
- Invalid tab kembali ke `personal`.
- Employee List tetap mandiri dan membuka detail melalui `View Employee`.
- Personal, Employment, Education & Experience, Payroll & Finance, Legal & Compliance, Additional Information, dan Documents memiliki action form langsung di panel detail dengan CSRF, validation response, refresh tab terkait, dan unsaved-change warning.
- Personal Information memiliki child tab shell enterprise untuk `Basic Information`, `Identity & Address`, `Family Information`, dan `Emergency Contact`, dengan URL state `section=...`.
- Repeatable records, archive actions, compliance filters, document upload, document verify, dan authenticated document download berjalan dari detail binder.
- Modal Core 7 lama di Employee List sudah dihapus; Employee List hanya mempertahankan create binder dan legacy edit/view modal non-Core7.

## Files

- `templates/dashboard/employees/detail.html`
- `templates/dashboard/employees/_header.html`
- `templates/dashboard/employees/_core7_tabs.html`
- `templates/dashboard/employees/tabs/*.html`
- `static/css/employee_core7_detail.css`
- `static/js/employee_core7_detail.js`

## APIs Reused

Personal, Employment, Education & Experience, Payroll & Finance, Legal & Compliance, Additional Information, dan Documents memakai endpoint Core 7 existing. Tidak ada perubahan schema, permission, masking, CSRF, audit, login, Employee V2, payroll engine, atau Assignment & Deployment.

## Compatibility

Modal Profile/Edit legacy non-Core7 dipertahankan untuk compatibility operasi lama. Markup modal Core 7 lama sudah dihapus dari `templates/dashboard/admin_employees.html`; sumber navigasi utama adalah `View Employee` menuju dedicated detail route.
