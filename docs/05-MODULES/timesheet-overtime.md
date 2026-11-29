---
title: Timesheet and Overtime
document_type: canonical
status: ACTIVE
module: timesheet-overtime
owner: time-review
last_verified: 2026-09-28
verified_against_commit: worktree
supersedes:
  - docs/08-REFERENCE/attendance-payroll/PAYROLL_ATTENDANCE_CUTOFF_FLOW.md
code_references:
  - app.py
  - tests/test_canonical_timesheet_ds3.py
  - tests/test_overtime_engine_ds4.py
---

# Timesheet and Overtime

Timesheet owns reviewed/approved/locked attendance periods and entries. Overtime owns policies, requests, calculations, approval history, and period locks. These gates convert Attendance calculations into payroll-ready authority.

Payroll must not bypass required approvals or locks. Core software status is `FUNCTIONAL`: generation, review, approval, lock, Overtime calculation/period lock, and Payroll consumption passed focused certification. Target-environment operator acceptance remains separate.

HR Management exposes `Work Time` as a permission-aware sidebar child. Within that
workspace, Timesheet, Overtime, Perlu Ditangani, and Rekonsiliasi are parent binder tabs. Each retains its existing
route, authorization, lifecycle, and domain ownership.

Seluruh sub-halaman Work Time menggunakan standar desain eksekutif modern terpadu (`work_time_workspace.css`)
yang selaras dengan Work Rules (`admin_policies.html`) dan Work Schedule (`admin_rosters.html`), sesuai AGENTS.md Section 7:
- **Shared Project Scope Filter**: Menggunakan komponen kanonikal `_project_scope_filter.html` di header binder Work Time
  dengan retensi state otomatis lintas navigasi modul via `global_project_filter.js`.
- **Konsistensi Spacing & Padding**: Token gap panel seragam `--tso-panel-gap: 16px` dengan reset margin anak langsung,
  serta padding kartu terpadu `18px 20px` (`14px` pada mobile).
- **Executive Light Theme**: Surface kartu dengan gradien halus modern `linear-gradient(145deg, #ffffff 0%, #f8fafc 100%)`,
  border halus `rgba(226, 232, 240, 0.95)`, dan shadow elevasi modern `0 3px 12px rgba(148, 163, 184, 0.08)`.
- **4-Column KPI Decks**: Grid responsif 4-kolom dengan aksen pita atas 3.5px tematik (Biru, Hijau, Amber, Ungu, Merah)
  dan hirarki tipografi 3 tingkat (label 11px uppercase bold, metrik 26px tabular bold, dan keterangan 12px).
- **Controls & Tables**: Form control presisi tinggi 40px, tombol aksi utama bergradien `#2563eb` s.d. `#1d4ed8`, tabel
  operasional dengan radius 14px, header `#f8fafc` tebal, dan hover baris interaktif.
- **Split Layouts**: Layout master-detail interaktif pada Perlu Ditangani dan Rekonsiliasi dengan aside detail sticky.

## Project Work Time entrypoint

`/dashboard/admin/projects/<site_id>/work-time[/<workspace_mode>]` renders the same
canonical binder and action components. `workspace_mode` is `timesheet`, `overtime`,
`exceptions`, or `reconciliation`. This is an operational entrypoint, not an independent
Timesheet/Overtime engine or a copied persistence model.

- Project context resolves canonical `sites.id`; both `view_attendance` and existing
  Work Time `manage_policies` access are required. Rekonsiliasi additionally requires
  `view_payroll`. Canonical action/approval-routing guards still execute.
- There are no Client/Site scope form controls. Employee choices come from dated
  ACTIVE/ENDED Assignments overlapping the selected period, not all tenant Employees.
- `/api/projects/<site_id>/timesheets`, `/overtime/*`, and `/work-time/*` adapters
  call the existing canonical handlers. Tenant/Site predicates apply before limits;
  foreign IDs and query/body scope widening are denied, including exports and writes.
- Project policy creation forces the selected Client/Site. Coverage parent policies
  must belong to that Site. Inherited tenant/Client policies still resolve canonically;
  they are maintained through global Work Time, not edited from this Project.
- A canonical employee-period Timesheet may span Sites. Such snapshots are excluded
  from Project lists/projections and rejected for Project detail/export/action access.
  Generation/candidate creation also reject cross-Site sources. They remain managed
  through global Work Time: no partial duplicate employee-period snapshot is created.
- Period and selected Timesheet remain in Project URLs across tab navigation/reload.
  Native Back/Forward stays in the Project flow, without the global dashboard buffer.
  Exception links to Timesheet/Overtime retain the same Project; other domain owners
  remain canonical. Global entrypoints keep their existing behavior.
- Payroll outside the Project for the same employee-period is not exposed; it blocks
  scoped reconciliation rather than incorrectly reporting READY_FOR_PAYROLL.

Implementation and verification log:
[Project Work Time multi-entrypoint](../07-EVIDENCE/regression-reports/20260928-project-work-time-multi-entrypoint.md).

Assignment Phase E membuktikan Timesheet key dan lookup memakai canonical
`employee_id`; `employee_user_id`/email yang tersimpan hanya snapshot/account
metadata dan bukan sumber Assignment identity atau Payroll authority.

Rancangan extension kompensasi untuk duty `source=duty_coverage` dicatat pada
[Duty Coverage Compensation Roadmap](../06-EXECUTION/active-roadmaps/duty-coverage-compensation.md).
Phase 0 contract freeze dan Phase 1 additive Overtime-owned policy foundation sudah
selesai lokal: `FULL_SHIFT_OVERTIME`, exact prior `off_day`, draft-only, dan payroll
profile Overtime rate telah dibekukan. Rest/break default adalah `manual_optional`;
fallback maximum work adalah 480 menit/hari dan 24 hari berturut-turut, dengan
Client/Site dapat memperketatnya. Phase 2 sekarang menyimpan evidence immutable
untuk planned Duty Coverage yang membuktikan exact prior `off_day`, roster provenance,
Attendance final/locked, dan batas 8 jam/24 hari. Evidence tersebut belum menjadi
request atau amount; workspace Penggantian menyediakan aksi UAT read-only untuk
melihat evidence ID dan blocker. Phase 2 classification/evidence selesai lokal.
Phase 3 selesai lokal. Satu draft idempotent dibuat dari evidence eligible dan
Timesheet approved/locked, memakai `net_work_minutes` full shift, cap coverage
policy, multiplier/minimum/rounding parent Overtime policy, serta snapshot rate
payroll profile. Evidence direvalidasi terhadap case/roster Duty Coverage,
Attendance Calculation aktif, dan policy efektif saat candidate dibuat maupun saat
approval. Lifecycle submit/approve/reject/cancel, calculation lock, Overtime period
lock/reopen, dan Payroll gate canonical sudah terverifikasi; hanya request approved
dalam period locked yang dapat masuk Payroll. `EXTRA_DAY_RATE` tetap belum aktif.
Phase 4 menambahkan payroll-safe Leave classification pada immutable Timesheet
snapshot dan membuktikan rekonsiliasi 19/20 versus 21 hari + satu kompensasi untuk
`PRORATED_ATTENDANCE` maupun `FULL_MONTHLY_DEDUCTION`, tanpa double counting.

Phase 5 selesai lokal. Workspace Overtime sekarang menampilkan dan membuat child
policy kompensasi sesuai scope parent tenant/Client/Site, mereview eligible/blocked
evidence, serta membuat satu draft idempotent. Badge `Hari tambahan dari
Penggantian` menjelaskan case/tanggal/shift/prior roster, SO asal versus pengganti,
formula eligible minutes × rate snapshot × multiplier, next owner, dan history.
Action submit/approve/reject mengikuti `allowed_actions` dari backend sehingga UI
tidak menawarkan keputusan di luar scope/routing. Dialog konfirmasi mendukung
keyboard/ARIA; period lock/reopen tetap memakai endpoint canonical. Evidence dapat
diekspor tenant-safe melalui `/api/overtime/coverage-evidence/export.csv`. Workspace
Duty Coverage hanya menyediakan deep-link dan tidak membuat candidate Overtime.

Phase 6 technical gates selesai lokal. CSRF/IDOR dan actor scope fail closed;
planned serta reviewed-emergency browser flows mencapai owner Overtime; correction,
reopen, retry, and recovery tetap menjaga immutable evidence. Concurrent candidate
creation ditemukan memiliki read-before-create race dan diperbaiki dengan serialized
SQLite write decision (`BEGIN IMMEDIATE`) ditambah unique evidence index sebagai
guard akhir. Dua retry bersamaan sekarang mengembalikan satu request dan satu
calculation. Listing 250 evidence tetap bounded (200-row response, kurang dari 1,5
detik, maksimal lima SELECT pada disposable fixture). Migration rerun dan SQLite
backup/restore lulus integrity dan foreign-key check. External sign-off/rollout belum
dilakukan. Focused closure UAT Phase 5–6 kemudian direrun atas izin pengguna pada
disposable SQLite dan menghasilkan 8 PASS, 0 FAIL, 0 SKIP; hasil dan checklist UAT
operator berada pada
[evidence penutupan lokal](../07-EVIDENCE/regression-reports/20260831-duty-coverage-compensation-local-closure-uat.md).

Engineering Duty Coverage Compensation dinyatakan selesai lokal, bukan selesai
rollout. Operator UAT non-production dan sign-off Product/HR/Operations/Payroll tetap
menjadi external acceptance gate. Concern engineering berikutnya yang direkomendasikan
adalah [Work Time Exception & Reconciliation Center](../06-EXECUTION/active-roadmaps/work-time-exception-reconciliation.md):
projection/inbox read-only yang menjelaskan blocker dan next owner, sementara seluruh
mutation tetap dilakukan oleh endpoint domain canonical. Phase 0–2 selesai lokal:
contract memakai on-read projection dan endpoint `GET /api/work-time/exceptions`
menormalisasi current blockers dengan stable exception key/source revision,
tenant/Client/Site scope, source-owned SLA, permission-specific omission, serta
keyset cursor. Tidak ada schema, resolution mutation, atau duplicate calculation
owner. Binder Work Time sekarang mempunyai tab `Perlu Ditangani`
yang memvisualisasikan projection tersebut dengan filter periode/scope/owner/severity,
detail source revision, SLA dan next owner, serta deep-link internal ke owner
canonical. Hard reload selection, mobile, keyboard/focus, loading/empty/error/retry,
dan no-mutation behavior terbukti di Chromium. Phase 3 juga menampilkan canonical
due-at/overdue, escalation owner, dan notification delivery state. Immutable event
Approval Routing dikirim melalui durable tenant-scoped in-app outbox dengan dedupe,
bounded retry/backoff, lease recovery, dan exhausted observability. Approval Routing
tetap memiliki status/assignment/takeover, Duty Coverage tetap memiliki SLA/outbox
sendiri, dan tidak ada auto-approval. Phase 4 sekarang menyediakan binder
`Rekonsiliasi`: filter Siap Payroll dan authority state, chain Attendance source →
Timesheet version → active Overtime lock/calculation → Payroll authority, bounded
canonical owner history, serta tenant-safe CSV. Rekonsiliasi SO membaca immutable
Duty Coverage evidence dan membuktikan 19/20 versus 21/21 dengan satu Overtime amount
dan `salary_transfer=false`. Approved Payroll tetap immutable; stale upstream hanya
menampilkan next action correction cycle. Tidak ada persisted resolution/history
atau calculation owner baru. Phase 5 local verification menutup unit/API/integration/
database/security/browser regression pada 90 PASS, membuktikan concurrent source-event
capture dan exactly-once CAS delivery intent, duplicate suppression, retry/recovery,
native SQLite backup/restore, operational SLA CLI, serta synthetic operator pilot.
External owner sign-off, hosted scheduler ownership, dan target non-production pilot
tetap diperlukan sebelum rollout.


## Payroll diagnostic navigation

Payroll Matrix links pass canonical `employee_id`, `period_start`, and `period_end`
to Work Time. The list API applies the optional Employee constraint in SQL before
its existing limit and in addition to actor/tenant/Client/Site restrictions. Invalid
Employee identifiers return 400; an out-of-scope Employee never broadens the list.
Timesheet/Overtime binder links retain this context. The parameter only filters the
list, never authorizes generate or source mutation.

## Mode Perhitungan Overtime, Admin-Entered Off/Holiday, dan Duty + Jam

Detail diskusi dan rancangan terdokumentasi pada [Work Time & Overtime Enhancement](../06-EXECUTION/active-roadmaps/work-time-overtime-enhancement.md):
- **`overtime_policies`** mendukung `calculation_mode` (`CUSTOM` | `GOVERNMENT_PP35`), `pp35_salary_basis` (`base_salary_only` | `base_plus_fixed_allowances`), dan `pp35_work_pattern` (`5_days` | `6_days`).
- **`overtime_requests`** mendukung `overtime_category`, `evidence_source` (`attendance` | `admin_work_time` | `duty_coverage`), serta unique key `(timesheet_id, work_date, overtime_type)` sehingga 1 tanggal yang sama dapat memiliki kombinasi `duty` dan `hours`.
- **Tukar Jaga (`shift_swap`)** tetap terpisah pada `employee_rosters` (`shift_swap`) dan tidak pernah menghasilkan candidate Overtime.

## Executive UI & Light Theme Harmonization

Work Time workspace (`templates/dashboard/admin_timesheet_overtime.html`) telah
diseragamkan dengan standar eksekutif modern Work Rules (`admin_policies.html`) dan
Work Schedule (`admin_rosters.html`):
- **Floating Cockpit Tabs**: Menggunakan `.work-time-parent-tabs.hr-binder-tabs` dengan
  pill rounded 16px, background gradien halus, nomor urut (`01`-`04`), icon SVG tematik,
  dan active state gradien biru (`#2563eb` s.d. `#1d4ed8`) dengan box-shadow elegan,
  menghilangkan styling legacy tab folder dari `dashboard.css`.
- **Shared Operational Scope Filter**: Menggunakan macro canonical
  `_project_scope_filter.html` dengan header kartu eksekutif bertema biru dan sinkronisasi
  global project selection via `global_project_filter.js`.
- **Executive Card Ribbons**: Seluruh kartu operasional (`.tso-card`, `.project-table-card`,
  `.project-form-card`) menggunakan header ribbon `.tso-card-head` dengan varian tematik
  (biru untuk Timesheet, hijau/biru untuk Overtime policies, amber untuk Exceptions,
  dan ungu untuk Rekonsiliasi).
- **Canonical 4-Column KPI Deck**: Container `.tso-summary` dan `.tso-kpi` mengikuti
  AGENTS.md Bagian 7 dengan strip aksen warna 3.5px, tipografi 3 tingkat, dan grid responsif.
- **Form Controls & Tables**: Seluruh input mengadopsi tinggi seragam 40px, border-radius
  10px, border 1.5px, glow focus 3px, dan tabel dengan wrap berkartu putih elegan.

