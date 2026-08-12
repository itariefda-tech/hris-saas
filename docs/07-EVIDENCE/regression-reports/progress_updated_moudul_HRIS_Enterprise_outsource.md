---
title: "Progress Updated Modul HRIS Enterprise Outsource"
document_type: evidence
status: HISTORICAL
module: repository
last_verified: 2026-08-10
verified_against_commit: 92ddc03
authority: evidence-only
---

> Evidence only. Verify current behavior against canonical documentation, code, schema, migrations, and tests.

# Progress Updated Modul HRIS Enterprise Outsource

Tanggal audit: 2026-07-10

Scope audit:

- Pilihan organisasi: `outsourcing_workforce`
- Paket: `HRIS Enterprise` / enterprise full
- Urutan validasi target: dari modul core, Head Office internal, lalu Employee Outsource, kemudian modul optional.
- Fokus output: kesiapan modul dan roadmap pengujian bertahap untuk calon pengguna.

## Executive Summary

Status keseluruhan: **siap diuji bertahap, tetapi belum clean end-to-end penuh pada checkout saat ini**.

Fondasi modul enterprise outsource sudah besar dan banyak bagian sudah selesai: package enterprise, tenant/organization model, route guard, company profile, Internal HO Attendance, client/site outsource, Employee V2, payroll, reporting, audit logging, dan payroll V2 shift/work mode sampai Phase 12.

Namun audit test aktual pada 2026-07-10 menemukan bahwa suite operational penuh masih gagal:

```text
python -m py_compile app.py payroll_engine.py scripts\staff_ho_seed.py tests\test_operational_workflow_continuity.py tests\test_jinja_template_integrity.py tests\test_production_readiness_gates.py
Result: passed

python -m pytest tests/test_jinja_template_integrity.py tests/test_production_readiness_gates.py -q
Result: 7 passed in 20.62s

python -m pytest tests/test_operational_workflow_continuity.py -q
Result: 19 passed, 11 failed in 103.94s
```

Kesimpulan audit: **calon pengguna bisa mulai uji modul bertahap, tetapi clean test harus dimulai dari Company Profile completion sebelum masuk ke HO, client/site outsource, dan employee outsource.** Banyak failure operational berupa redirect `302` ke gate Company Profile mandatory, sehingga pengujian lama yang langsung membuka admin/settings/employees tidak lagi merepresentasikan alur produk terbaru.

## Kesiapan Modul Core

| Urutan | Modul | Kesiapan | Status audit | Catatan pengujian |
| --- | --- | --- | --- | --- |
| 1 | SaaS Tenant, Organization Type, Package Enterprise | 90% | Siap uji | Outsource direkomendasikan/diarahkan ke HRIS Enterprise. Perlu validasi ulang dari tenant registration sampai approval platform. |
| 2 | Route Guard, RBAC, Module Access | 90% | Siap uji | Jinja endpoint integrity dan duplicate route guard clean: `4 passed` di `test_jinja_template_integrity.py`. |
| 3 | Company Profile Mandatory | 85% | Siap uji dengan catatan blocker | Implementasi MD 78 selesai, tetapi gate wajib ini menjadi penyebab banyak regression operational lama redirect `302`. Uji harus selalu melengkapi Company Profile lebih dulu. |
| 4 | Operational Readiness Checklist | 85% | Siap uji | `test_production_readiness_gates.py` passed. Checklist sudah mencakup tenant onboarding, client scope, assignment, attendance proof, payroll/report export, audit logging. |
| 5 | Internal HO Baseline untuk Outsource | 80% | Siap uji bertahap | Roadmap 77 selesai sampai Phase 7.2: tenant outsource baru default `enable_internal_ho_attendance = 1`, HO scope menjadi baseline internal, customer client/site wajib dibuat eksplisit. Current operational suite masih gagal pada beberapa test HO karena gate/profile flow perlu disejajarkan. |
| 6 | Client dan Site Customer Outsource | 75% | Siap uji setelah Company Profile | Alur client/site outsource sudah ada, tetapi test `test_outsource_client_site_employee_workflow_reaches_report` gagal saat ini karena employee tidak tercipta setelah flow admin, kemungkinan terblokir gate/redirect. |
| 7 | Employee Master dan Assignment | 75% | Siap uji setelah HO/client/site siap | Employee HO dan employee outsource memakai `workforce_scope`. Perlu clean smoke baru: create HO employee, create employee penempatan client, pastikan assignment tenant/client/site benar. |
| 8 | Attendance Proof dan Check-in | 80% | Siap uji | Attendance readiness, proof, GPS/selfie/QR, audit log, dan snapshot work plan tersedia. Current operational test untuk admin attendance page terkena redirect jika Company Profile belum complete. |
| 9 | Employee Dashboard V2 Enterprise | 85% | Siap uji | Audit 73/74/75 mencatat employee v2 route/API dan group shell telah lolos regression. Browser Playwright masih optional dan skip jika dependency belum dipasang. |
| 10 | Payroll dan Report Basic | 80% | Siap uji dengan catatan | Payroll generate/list/detail/approve, report/export, dan scope workforce tersedia. Current failure `company display_name` pada billing summary menunjukkan integrasi identity billing masih perlu koreksi atau test alignment. |

## Kesiapan Modul Enterprise Lanjutan

| Urutan | Modul | Kesiapan | Status audit | Catatan |
| --- | --- | --- | --- | --- |
| 11 | Shift, Work Mode, Roster, Payroll V2 | 80% | Siap pilot, bukan default mass rollout | `docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md` mencatat Phase 12 complete. Banyak verifikasi masih manual smoke; pytest target beberapa fase tidak jalan saat itu karena environment lama tidak punya pytest. Saat ini pytest tersedia, perlu regression baru khusus Phase 12. |
| 12 | Work Plan Review dan Payroll V2 Cutover | 78% | Siap pilot terbatas | Sudah ada approval review, bulk approve, monitoring, readiness, rollback override, dan default policy. Tetap perlu pilot runbook nyata per tenant/periode payroll. |
| 13 | Company Identity untuk Report/Payroll/Billing | 75% | Hampir siap | Report/payroll identity sudah memakai Company Profile fallback, tetapi audit aktual menemukan billing summary masih menghasilkan `display_name = "-"` pada satu scenario. |
| 14 | Audit Logging Enterprise | 85% | Siap uji | Audit untuk onboarding, assignment, attendance proof/checkin, payroll approval, export, dan payroll review sudah ditambahkan di beberapa fase. |
| 15 | Owner/Platform/Tenant Admin Console | 85% | Siap uji | Modul owner/tenant/platform management sudah terdokumentasi dan ada route/UI. Perlu smoke khusus untuk tenant outsource enterprise full. |

## Kesiapan Modul Optional

| Urutan | Modul optional | Kesiapan | Status audit | Catatan |
| --- | --- | --- | --- | --- |
| 16 | Advanced Reporting | 70% | Siap uji terbatas | Roadmap HO mencatat advanced reports belum sepenuhnya disesuaikan pada Phase 6 karena memakai jalur filter/report factory tersendiri. |
| 17 | API Access / API Key Platform | 70% | Perlu regression ulang | Catatan Phase 7 HO lama menyebut residual failure API key provisioning/payment/lifecycle di full suite. |
| 18 | Billing dan Contract | 75% | Siap uji terbatas | Ada test Phase 15 billing contract, tetapi current operational identity billing masih perlu follow-up. |
| 19 | Patrol Ops | 75% | Optional add-on | Employee V2 route Patrol Ops tergantung add-on. Perlu diuji setelah core attendance stabil. |
| 20 | Guard Tour / Guardtur | 75% | Optional add-on | Route Guard Tour tergantung add-on. Playwright back/forward smoke tersedia tapi skip bila Playwright belum terinstall. |
| 21 | Operational Communication | 75% | Optional add-on | Ada test operational communication. Belum menjadi bagian clean sequence HO -> employee outsource. |
| 22 | AI Analysis | 65% | Optional / enterprise analytics | Ada test `test_ai_analysis.py`, tetapi predictive readiness ML disabled pada coverage dasar. |
| 23 | Theme, Branding, Owner Display Settings | 80% | Optional polish | Test client subscription portal dan theme owner sebelumnya hijau di audit 73/75. |
| 24 | PostgreSQL Migration/Rehearsal | 50% | Belum production-ready | Rehearsal SQLite ok, PostgreSQL skipped karena `POSTGRES_REHEARSAL_URL` belum tersedia dan repo masih SQLite-first. |
| 25 | Browser Automation Playwright | 55% | Harness ada, dependency belum wajib | `tests/test_outsource_enterprise_playwright_smoke.py` tersedia, tetapi lokal pernah skip karena Playwright belum terinstall. |

## Roadmap Pengujian Bertahap

### Tahap 0 - Clean Baseline

Tujuan: memastikan build dan guard dasar bersih sebelum uji bisnis.

Checklist:

- Jalankan `python -m py_compile app.py payroll_engine.py scripts\staff_ho_seed.py`.
- Jalankan `python -m pytest tests/test_jinja_template_integrity.py tests/test_production_readiness_gates.py -q`.
- Pastikan tidak ada missing Jinja endpoint, orphan template, atau duplicate route.
- Pastikan readiness checklist command dapat membaca tenant target.

Status saat audit: **passed**.

### Tahap 1 - Tenant Outsource Enterprise Full

Tujuan: calon pengguna membuat atau diprovision sebagai tenant outsource dengan paket enterprise full.

Checklist:

- Register tenant dengan organization type outsource.
- Platform owner approve/provision tenant.
- Package harus `HRIS Enterprise`.
- Module enterprise dan add-on enterprise bundle aktif.
- Initial admin/PIC HR bisa login.
- Tenant tidak memakai `Default Client` customer sebagai client eksternal.

Exit criteria:

- Tenant aktif.
- Company code tersedia.
- HR superadmin tenant bisa masuk dashboard.
- Owner/tenant console menampilkan package enterprise dan module aktif.

### Tahap 2 - Company Profile Mandatory

Tujuan: membuka gate mandatory sebelum menguji modul admin lain.

Checklist:

- Lengkapi Company Profile tenant.
- Isi legal name, business type, industry, email, phone, address, timezone, currency, primary contact.
- Untuk Indonesia, isi NPWP/NIB jika diwajibkan.
- Sync Company Profile ke Site HO.
- Untuk outsource, sync Company Profile ke Internal HO client/site.

Exit criteria:

- `_company_profile_readiness_status` ready.
- Admin tidak lagi redirect ke onboarding Company Profile saat membuka settings, employees, attendance, payroll, reports.
- Operational readiness item `company_profile` ready.

Catatan penting: Tahap ini harus dilakukan sebelum HO dan employee outsource. Tanpa ini, hasil uji akan tampak gagal karena redirect gate, bukan karena modul tujuan rusak.

### Tahap 3 - Internal HO Scope

Tujuan: memastikan baseline internal tenant outsource siap.

Checklist:

- Pastikan `enable_internal_ho_attendance = 1`.
- Pastikan Internal HO client ada dan bertipe internal.
- Pastikan Internal HO site ada dan bertipe internal.
- Pastikan policy attendance HO ada dan aktif.
- Pastikan HO client/site/policy tidak bisa dihapus sembarangan.

Exit criteria:

- Internal HO checklist ready.
- Settings Operational Readiness menampilkan status HO ready.
- Tidak ada customer client/site default palsu.

### Tahap 4 - Pegawai Internal HO

Tujuan: uji pegawai internal perusahaan outsource sebelum masuk ke pegawai penempatan client.

Checklist:

- Buat pegawai dengan `workforce_scope = internal_ho`.
- Sistem auto-assign ke HO client/site.
- Employee HO bisa login jika user dibuat.
- Attendance readiness untuk HO employee membaca HO site/policy.
- Report/payroll dapat difilter `internal_ho`.

Exit criteria:

- Employee row, user, dan assignment punya tenant yang sama.
- Assignment mengarah ke Internal HO client/site.
- Attendance/readiness tidak meminta client customer.
- Payroll/report filter HO tidak bercampur dengan employee outsource.

### Tahap 5 - Customer Client dan Customer Site

Tujuan: menyiapkan lokasi kerja pegawai outsource.

Checklist:

- Buat client customer eksplisit.
- Buat site customer eksplisit di bawah client tersebut.
- Set geofence, timezone, PIC site, dan attendance policy.
- Jika shift/work mode dipakai, set shift availability dan default work mode site.
- Buat client admin dan scope ke client/site yang benar.

Exit criteria:

- Client customer bukan Internal HO.
- Site customer bukan Internal HO.
- Client admin hanya melihat data client/site miliknya.
- Dashboard client route 200.

### Tahap 6 - Employee Outsource / Pegawai Penempatan Client

Tujuan: uji employee outsource yang ditempatkan di site client.

Checklist:

- Buat employee dengan `workforce_scope = customer`.
- Pilih customer site eksplisit.
- Buat/cek assignment aktif ke tenant/client/site customer.
- Employee login diarahkan ke Employee V2 Enterprise.
- `/dashboard/pegawai-enterprise` route 200.
- `/api/employee/dashboard-v2` mengembalikan client/site label runtime.

Exit criteria:

- Employee V2 payload `employee_dashboard_enterprise = true`.
- Client/site label bukan `Default Client`.
- Attendance group dapat dibuka.
- Attendance readiness sesuai policy site.

### Tahap 7 - Attendance Clean Flow

Tujuan: uji absensi dari HO lalu outsource.

Checklist HO:

- Employee HO request readiness.
- Generate attendance proof.
- Check-in dengan GPS/selfie/QR sesuai policy.
- Check-out.
- Audit log attendance proof/checkin/checkout tercatat.

Checklist employee outsource:

- Employee outsource request readiness.
- Validasi geofence site client.
- Check-in.
- Check-out.
- Report attendance menampilkan scope customer.

Exit criteria:

- HO dan customer attendance tidak bercampur.
- Snapshot work plan tersimpan jika roster/shift aktif.
- Export attendance mencantumkan company identity.

### Tahap 8 - Payroll dan Report

Tujuan: validasi payroll/report setelah attendance tersedia.

Checklist:

- Generate payroll untuk employee HO.
- Generate payroll untuk employee outsource.
- Filter payroll `internal_ho`, `customer`, dan `all`.
- Buka payroll list/detail.
- Approve payroll.
- Export payroll/report.
- Pastikan audit event payroll approval/export tercatat.

Exit criteria:

- Payroll HO dan customer bisa dipisahkan.
- Work Plan Review muncul jika Payroll V2 aktif/pilot.
- Company identity di report/payroll benar.
- Billing summary company identity perlu retest karena audit aktual menemukan satu failure.

### Tahap 9 - Optional Enterprise Modules

Urutan uji optional setelah core clean:

1. Advanced Reporting.
2. API Access dan API key lifecycle.
3. Billing/Contract.
4. Patrol Ops.
5. Guard Tour.
6. Operational Communication.
7. AI Analysis.
8. Theme/Branding.
9. Playwright browser smoke.
10. PostgreSQL rehearsal.

Exit criteria:

- Setiap optional module diuji hanya setelah Tahap 0-8 clean.
- Add-on yang tidak aktif harus tersembunyi atau redirect/403 dengan pesan jelas.
- Add-on aktif harus tampil di menu dan route 200.

## Temuan Aktual 2026-07-10

Temuan utama dari `tests/test_operational_workflow_continuity.py`:

| Area | Gejala | Dampak |
| --- | --- | --- |
| Company Profile gate | Banyak route admin mengembalikan `302`, bukan `200` | Test operational lama perlu melengkapi Company Profile sebelum membuka admin modules. |
| Company identity billing | Billing summary mengembalikan `display_name = "-"` pada scenario Phase 6 | Integrasi billing identity belum clean terhadap Company Profile. |
| Internal HO Phase 3-7 | Beberapa test HO gagal setelah route admin redirect atau employee tidak tercipta | Kemungkinan besar flow test belum mengikuti gate Company Profile mandatory terbaru. |
| Employee outsource workflow | Employee outsource tidak tercipta pada test end-to-end lama | Perlu smoke baru yang menyelesaikan Company Profile dulu, lalu create client/site/employee. |
| Multi branch/site workflow | Site baru tidak ditemukan setelah create | Sama: kemungkinan request create terkena gate/redirect atau prasyarat profile. |
| Policy/admin pages | `settings`, `policies`, `attendance`, `payroll`, `reports` beberapa redirect | Validasi ulang setelah Company Profile complete wajib. |

## Prioritas Perbaikan Agar Clean

1. Update seluruh test operational yang membuka admin modules agar memanggil helper complete Company Profile setelah tenant provisioning.
2. Tambahkan satu smoke khusus: `outsource enterprise full -> complete company profile -> HO employee -> customer client/site -> employee outsource -> attendance -> payroll/report`.
3. Koreksi billing summary agar memakai `_tenant_document_identity` / Company Profile fallback seperti report/payroll.
4. Jalankan ulang `tests/test_operational_workflow_continuity.py -q` sampai clean.
5. Jalankan target Employee V2 enterprise setelah operational clean.
6. Jalankan Playwright smoke dengan dependency terpasang untuk back/forward Employee V2 group shell.
7. Siapkan PostgreSQL rehearsal URL sebelum klaim production cutover.

## Status Akhir

Modul HRIS Enterprise Outsource **sudah layak untuk pengujian calon pengguna secara bertahap**, dengan urutan wajib:

```text
Tenant outsource enterprise
-> Company Profile complete
-> Internal HO baseline
-> Pegawai Internal HO
-> Customer client/site
-> Employee outsource
-> Attendance
-> Payroll/report
-> Optional modules
```

Belum layak diklaim **clean end-to-end penuh** sampai operational workflow suite kembali hijau setelah penyesuaian Company Profile gate dan billing identity.
