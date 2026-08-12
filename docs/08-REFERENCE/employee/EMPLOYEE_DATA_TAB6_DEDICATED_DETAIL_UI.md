---
title: "Employee Data Tab 6 - Dedicated Detail UI"
document_type: reference
status: ACTIVE
module: employee
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references: []
---

> Reference only. Canonical module documentation and accepted ADRs take precedence.

# Employee Data Tab 6 - Dedicated Detail UI

Date: 2026-07-12
Status: Implemented; list modal removed

## Root Cause

Employee Data Tab 6 sebelumnya dirender sebagai modal besar di Employee List. Personal bahkan terpecah menjadi tab Personal, Identity, Address, dan Emergency sehingga navigasi tidak merepresentasikan enam klasifikasi utama dan state tidak dapat dipertahankan lewat URL.

## Architecture After

- `GET /dashboard/admin/employees/{employee_id}?tab={employee-data-tab}` menjadi shell detail.
- Employee Header dan enam binder tab dirender server-side.
- Hanya tab aktif yang dimuat melalui API existing; tab lain lazy-load saat dibuka.
- URL menggunakan History API sehingga refresh dan Back/Forward mempertahankan tab.
- Invalid tab kembali ke `personal`.
- Employee List tetap mandiri dan membuka detail melalui `View Employee`.
- Personal, Employment, Education & Experience, Payroll & Finance, Legal & Compliance, dan Add On memiliki action form langsung di panel detail dengan CSRF, validation response, refresh tab terkait, dan unsaved-change warning.
- Documents digabung ke Add On; route `?tab=documents` dinormalisasi ke `additional-information` untuk kompatibilitas link lama.
- Personal memiliki child tab shell enterprise untuk `Basic`, `Identity & Address`, `Family`, dan `Emergency Contact`, dengan URL state `section=...`.
- Personal child tab design pass 2026-07-13 memakai label `Basic Information`, `Identity & Address`, `Family Information`, dan `Emergency Contact`. Basic, Identity & Address, dan Emergency membaca endpoint personal existing pada detail route; Family tetap tampil sebagai panel siap isi bila endpoint family belum tersedia. Employee List/Create binder juga merender child tab Personal agar form tambah employee mengikuti struktur yang sama.
- Child tab UI/UX style 2026-07-18 dikunci sebagai default Employee Data Tab 6 untuk tab anak berikutnya: child tab hanya menampilkan label utama dengan font 16px bold tanpa teks penjelasan tambahan. Kartu child tab memakai tinggi minimum 56px, radius 8px, border tenang, siluet panel/binder halus di sisi kanan bawah, dan active state memakai border primary. Pada `html[data-theme="light"]`, child tab aktif mendapat gradasi calm biru-hijau-kuning lembut dan shadow ringan; dark theme tetap memakai active state existing tanpa gradasi light-specific. Heading parent yang menduplikasi nama tab utama, seperti `Personal`, tidak ditampilkan di dalam child tab area. Ruang atas konten child tab pada dedicated Employee Profile ditetapkan 20px: padding atas parent 4px, padding atas panel aktif 10px, dan margin atas child shell 6px. Area pesan kosong tidak mengambil ruang dan kembali tampil saat berisi status atau error. Aturan spacing wajib di-scope melalui `.employee-detail-shell` agar binder Employee lain tidak terpengaruh.
- UI distribution pass 2026-07-14 menerapkan mapping outsource 69 field ke Employee Data Tab 6 UI. Employment memakai child tab `Employment Detail`, `Reporting Structure`, dan `Work Information`; Education & Experience memakai `Education`, `Work Experience`, dan `Certification`; Add On memakai `Physical`, `Medical`, `Notes`, dan `Document`. Create binder memakai child tab yang sama agar field terlihat sebelum employee tersimpan, sedangkan detail binder membaca endpoint existing dan menampilkan readiness shell untuk field yang belum punya persistence khusus.
- Repeatable records, archive actions, compliance filters, document upload, document verify, dan authenticated document download berjalan dari detail binder.
- Modal Employee Data Tab 6 lama di Employee List sudah dihapus; Employee List hanya mempertahankan create binder dan legacy edit/view modal non-Employee Data Tab 6.

## Files

- `templates/dashboard/employees/detail.html`
- `templates/dashboard/employees/_header.html`
- `templates/dashboard/employees/_employee_data_tabs.html`
- `templates/dashboard/employees/tabs/*.html`
- `static/css/employee_data_tab6_detail.css`
- `static/js/employee_data_tab6_detail.js`

## APIs Reused

Personal, Employment, Education & Experience, Payroll & Finance, Legal & Compliance, dan Add On memakai endpoint Employee Data Tab 6 existing. Endpoint document management tetap dipakai sebagai action backend di dalam Add On. Tidak ada perubahan schema, permission, masking, CSRF, audit, login, Employee V2, payroll engine, atau Assignment & Deployment.

## Compatibility

Modal Profile/Edit legacy dipertahankan untuk compatibility operasi lama. Markup modal Employee Data Tab 6 lama sudah dihapus dari `templates/dashboard/admin_employees.html`; sumber navigasi utama adalah `View Employee` menuju dedicated detail route.
