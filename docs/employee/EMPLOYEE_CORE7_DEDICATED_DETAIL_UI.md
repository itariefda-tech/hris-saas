# Employee Core 7 - Dedicated Detail UI

Date: 2026-07-11  
Status: Implemented; main profile editors migrated

## Root Cause

Core 7 sebelumnya dirender sebagai modal besar di Employee List. Personal bahkan terpecah menjadi tab Personal, Identity, Address, dan Emergency sehingga navigasi tidak merepresentasikan tujuh klasifikasi utama dan state tidak dapat dipertahankan lewat URL.

## Architecture After

- `GET /dashboard/admin/employees/{employee_id}?tab={core7-tab}` menjadi shell detail.
- Employee Header dan tujuh binder tab dirender server-side.
- Hanya tab aktif yang dimuat melalui API existing; tab lain lazy-load saat dibuka.
- URL menggunakan History API sehingga refresh dan Back/Forward mempertahankan tab.
- Invalid tab kembali ke `personal`.
- Employee List tetap mandiri dan membuka detail melalui `View Employee`.
- Personal, Employment, Payroll & Finance, dan Additional Information memiliki editor subsection utama langsung di panel dengan CSRF, validation response, refresh tab terkait, dan unsaved-change warning.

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

Modal Profile/Edit legacy dipertahankan. Markup modal Core 7 lama sementara masih berada di template list untuk rollback compatibility, tetapi tidak lagi menjadi aksi utama atau sumber navigasi pengguna. Repeatable child actions, compliance, dan document upload masih perlu dipindahkan sebelum markup lama dihapus secara fisik.
