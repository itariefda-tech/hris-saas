# Documentation Start Here

Dokumen ini adalah pintu masuk cepat untuk manusia dan agent sebelum mulai coding di repo HRIS SaaS.

## Urutan Baca Wajib

1. `AGENTS.md`
   - Aturan kerja agent: proaktif, pattern-aware, batas scope, traceability, dan definition of done.
2. `README.md`
   - Ringkasan produk, model SaaS, package, dan local dev server.
3. `docs/README_DOCS_MAP.md`
   - Peta klasifikasi semua dokumentasi aktif, arsip, roadmap, dan guardrail.
4. `docs/ui-ux/UI_UX_DEFAULT_ADMIN_DASHBOARD_RULES.md`
   - Wajib dibaca sebelum membuat atau mengubah UI Admin Dashboard.
5. `docs/workforce-saas-core/README_WORKFORCE.md`
   - Peta core SaaS, tenant, role, package, module access, provisioning, dan execution records.
6. Dokumen fase/modul yang relevan dengan task.
   - Contoh: outsource enterprise baca `73`, `77`, `78`, `79`, dan `progress_updated_moudul_HRIS_Enterprise_outsource.md`.

## Klasifikasi Cepat

| Lokasi | Fungsi | Kapan Dibaca |
| --- | --- | --- |
| Root repo | Entry point utama, overview, architecture snapshot, roadmap besar, progress audit terbaru. | Sebelum memahami repo. |
| `docs/` | Dokumentasi aktif yang diklasifikasikan per domain: employee, HR/PKWT, attendance-payroll, shift, audit, UI/UX, assignment, integration, dan organization. | Sebelum coding atau membuat modul baru. |
| `docs/workforce-saas-core/` | Sumber utama keputusan SaaS dan execution record fase 00-80. | Saat task menyentuh tenant, package, role, module, provisioning, outsource, payroll, readiness. |
| `docs_lama/` | Arsip historis dan referensi lama. | Hanya untuk audit konteks lama, bukan source of truth default. |

## Aturan Untuk Agent

- Jangan mulai coding dari `app.py` tanpa membaca peta dokumentasi yang relevan.
- Jangan memakai `docs_lama/` sebagai keputusan terbaru jika ada dokumen aktif di `docs/` atau `docs/workforce-saas-core/`.
- Jangan membuat dokumen baru di root kecuali dokumen tersebut benar-benar entry point utama.
- Untuk perubahan UI Admin Dashboard, baca `docs/ui-ux/UI_UX_DEFAULT_ADMIN_DASHBOARD_RULES.md` terlebih dahulu.
- Untuk perubahan enterprise outsource, baca `progress_updated_moudul_HRIS_Enterprise_outsource.md` dan dokumen workforce core terbaru.
- Setelah coding, update dokumen aktif yang relevan jika ada keputusan, status, atau behavior baru.

## Mulai Coding Berdasarkan Jenis Task

| Jenis task | Baca dulu |
| --- | --- |
| UI Admin Dashboard | `docs/ui-ux/UI_UX_DEFAULT_ADMIN_DASHBOARD_RULES.md`, `templates/dashboard/base.html`, `static/css/dashboard.css`, template admin paling mirip. |
| Employee V2 UI/frontend | `docs/workforce-saas-core/76-employee-v2-performance-ux-audit-plan.md`, `static/js/employee_v2_navigation.js`, `static/js/employee_v2_group_shell.js`, CSS Employee V2 terkait. |
| Employee Data Tab 6 data/API | `docs/workforce-saas-core/82-EMPLOYEE_DATA_ROADMAP.md`, `docs/employee/TODO-employee-data-tab6-live.md`, `docs/employee/EMPLOYEE_PHASE14_DOCUMENTATION_HANDOVER.md`. |
| Employee import XLSX create-only | `docs/employee/import_data_emplyee.md`, `docs/employee/EMPLOYEE_IMPORT_PHASE0_AUDIT.md`, `docs/employee/EMPLOYEE_IMPORT_PHASE1_DRAFT_CREATE.md`, lalu seluruh source of truth yang tercantum pada bagian urutan baca wajib roadmap tersebut. |
| Assignment & Deployment | `docs/assignment/TODO-assignment-deployment-live.md`, `docs/assignment/ASSIGNMENT_DEPLOYMENT_CURRENT_STATE_AUDIT.md`, `docs/assignment/ASSIGNMENT_DEPLOYMENT_ROADMAP.md`. |
| Tenant/package/module access | `docs/workforce-saas-core/01-saas-package-model.md`, `03-role-and-access-model.md`, `04-module-access-control.md`, `38-enterprise-permission-matrix.md`. |
| Outsource enterprise full | `progress_updated_moudul_HRIS_Enterprise_outsource.md`, `docs/workforce-saas-core/73-outsource-enterprise-jinja-workflow-audit.md`, `77-staff-ho-roadmap.md`, `78-tenant-company-profile-roadmap.md`. |
| Payroll/shift/work mode | `docs/shift/TODO-shift-workmode-payroll.md`, `docs/workforce-saas-core/79-shift-workmode-payroll-roadmap.md`. |
| Company Profile | `docs/workforce-saas-core/78-tenant-company-profile-roadmap.md`. |
| Internal HO | `docs/workforce-saas-core/77-staff-ho-roadmap.md`. |
| Production readiness | `docs/workforce-saas-core/74-production-readiness-hardening-followup.md`, `75-production-cutover-hardening-execution.md`, `53-regression-and-smoke-test-plan.md`. |
| Audit full-stack/E2E | `tutorial_prompt_audit.md`, lalu dokumen domain dan route/service yang terkait. |
| Legacy behavior | Mulai dari dokumen aktif dulu, baru cek `docs_lama/` jika perlu konteks historis. |

## Status Pembersihan Dokumentasi

Dokumen non-core telah dipindahkan dari root ke folder domain di `docs/`. Root dipertahankan hanya untuk entry point, tutorial audit, architecture, roadmap besar, dan progress utama. Referensi path aktif telah diperbarui setelah pemindahan.
