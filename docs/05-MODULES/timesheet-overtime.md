---
title: Timesheet and Overtime
document_type: canonical
status: ACTIVE
module: timesheet-overtime
owner: time-review
last_verified: 2026-12-18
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
workspace, **Timesheet**, **Overtime**, and **Kontrol & Audit** (which consolidates
sub-views **Exception Radar** `exceptions` dan **Audit & Export** `reconciliation`) are the
3 parent binder tabs. Existing routes (`/dashboard/admin/work-time-review` dan
`/dashboard/admin/work-time-reconciliation`, beserta entrypoint project-nya) retain their
exact authorization, lifecycle, and domain ownership.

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
- **Split Layouts & 3-Tab Binder (`03 Kontrol & Audit`)**: Top binder Work Time dikonsolidasi menjadi 3 tab (`01 Timesheet`, `02 Overtime`, `03 Kontrol & Audit`). Di dalam `03 Kontrol & Audit`, sub-navigasi memisahkan **Exception Radar** (fokus pada konflik/pending `overtime_authorizations` Auto-First, `attendance` blocker, `duty_coverage`, dan `approval_routing` SLA — lengkap dengan nama pegawai & project) serta **Audit & Export** (audit authority chain pasca-cutoff, deteksi `PAYROLL_APPROVED_STALE_IMMUTABLE` untuk Correction Cycle, rekonsiliasi Penggantian SO tanpa transfer gaji, dan CSV chain PII-free).
- **Sinkronisasi Lintas-Modul Otomatis**:
  - Jika Client PIC menyetujui otorisasi `post_checkout`/`post_duty` atau event checkout tercatat ketika Timesheet periode terkait sudah `approved` dan `locked`, backend otomatis memanggil `_materialize_ready_overtime_authorizations_for_date_with_conn` agar klaim langsung masuk ke `02 Overtime` tanpa tertinggal di `checkout_recorded`.
  - `PayrollReadinessService` (`02 Analisa Data`) mendeteksi otorisasi `overtime_authorizations` yang masih `submitted` atau `claim_conflict`/`policy_blocked` dan menampilkan warning ke `work_time_review` / `overtime`.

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
- **`overtime_policies`** juga mendukung kebijakan approval lembur pasca check-out: `allow_post_checkout_approval` (`0`/`1`, default **OFF**), `post_checkout_max_days` (`1..31`, default `3`), dan `post_checkout_sla_hours` (`1..720`, default `48`).
- **`overtime_authorizations`** menambahkan kolom additive `approval_timing` (`pre_checkout` | `post_checkout`, default `pre_checkout`), `policy_id`, `policy_version`, `instructed_by_name`, `instructed_by_role`, `instruction_channel`, dan `instruction_confirmed_at` tanpa mengubah tabel atau owner kalkulasi ADR-005.
- **`overtime_requests`** mendukung `overtime_category`, `evidence_source` (`attendance` | `admin_work_time` | `duty_coverage`), serta unique key `(timesheet_id, work_date, overtime_type)` sehingga 1 tanggal yang sama dapat memiliki kombinasi `duty` dan `hours`.
- **Tukar Jaga (`shift_swap`)** tetap terpisah pada `employee_rosters` (`shift_swap`) dan tidak pernah menghasilkan candidate Overtime.

## Client, Employee, and Admin Dashboard Overtime flow

Hourly overtime requested during an active shift has a pre-checkout authorization
lifecycle. It addresses the outsourced-workforce case where a Client PIC gives a verbal
instruction to continue the shift, the Employee requests approval, and the agreed duration
must be auditable before the Employee checks out. The authorization is an Overtime-owned
approval record, not a payable claim or a second calculation owner. It is separate from
the existing `overtime_requests` lifecycle because an approved Timesheet does not exist yet.

1. **DSBEV1 Employee** submits from an active `employee_rosters` shift after a canonical
   Attendance check-in that has actually occurred and before checkout. Future-dated
   check-in events cannot authorize Overtime. The server derives the Site-local work date,
   Assignment, Client, Site, scheduled times, overnight flag, and timezone from canonical
   records. A request records the verbal instruction, is idempotent, and is limited to one
   active request per Employee/roster/date. Requested hours use 30-minute increments and
   cannot exceed that Site's effective daily Overtime policy.
2. **Client Dashboard PIC** reads the tenant/Client/canonical `sites.id` scoped inbox at
   `GET /api/overtime/authorizations`. The PIC approves the requested minutes as the
   maximum authorization or rejects with a required reason through
   `POST /api/overtime/authorizations/<id>/approve|reject`. When Approval Routing is
   active, the decision must use that routing instance. Approval after the canonical
   checkout event is rejected: this authorization is prospective, not a retroactive
   substitute for the existing Work Time reconciliation flow.
3. **DSBEV1 Employee** sees the approved badge and cap as soon as approval is recorded.
   The approved authorization is associated with that shift; the Employee continues past
   scheduled end when the work requires it and uses normal Attendance checkout when done.
   Live overtime starts at the later of scheduled end or actual check-in, and ends at the
   canonical checkout event. Overnight and timezone handling use the roster/policy
   snapshot. Early check-in does not become overtime.
4. **Admin/Superadmin Work Time** receives a read-only view of the same authorization,
   Client decision, checkout, actual minutes, over-cap minutes, claim state, and next owner.
   The Client Dashboard also keeps an authorization/history table; neither dashboard
   creates a second request or amount.
5. After final Attendance calculation and Timesheet approval/lock, the canonical
   `overtime_requests`/`overtime_calculations` lifecycle materializes a claim from the
   approved authorization. Payable minutes are capped at the lesser of checked-out
   overtime and approved minutes, then the existing Overtime policy applies eligibility,
   rounding, rate snapshot, and calculation rules. If Attendance checkout is corrected
   before Timesheet approval, the final Timesheet snapshot reconciles the captured actual
   and records that reconciliation in authorization history. Time beyond the approved cap is
   recorded and shown separately, never silently added to the approved claim. No eligible
   actual time, policy blocker, Site mismatch, or same-day claim conflict stays visible
   for Admin reconciliation; it does not become a successful Payroll amount.
6. Payroll consumes the claim only through the existing approved Timesheet, approved and
   locked Overtime, and locked Overtime-period gates. The employee-side monetary result
   follows the effective Overtime policy and Payroll profile. It is not capped to monthly
   salary, and it is not a Client invoice tariff.

### Post-checkout actual overtime approval

When enabled per effective policy (`allow_post_checkout_approval = 1`, default **OFF**),
Employee self-service can explicitly submit actual overtime **after** canonical checkout
without creating a second table or calculation owner. It reuses `overtime_authorizations`
with `authorization_type = 'hours'` and `approval_timing = 'post_checkout'`; the existing
active unique index `uq_overtime_authorization_active_roster` prevents double claims
between `pre_checkout` and `post_checkout` for the same roster/date.

1. **Candidate discovery (`GET /api/overtime/authorizations/post-checkout-candidates`)**
   scans recent checked-out dates within `post_checkout_max_days` (default `3`), computes
   `observed_minutes` strictly from canonical `attendance_events` and `employee_rosters`
   (including D+1 overnight shifts and non-30-minute actual durations), and returns
   `eligible`, `exceeds_policy_max`, and any blockers (`below_minimum_eligible_minutes`,
   `open_attendance_correction`, `timesheet_locked`, `overtime_request_exists`). Late
   checkout alone never creates a request or payable claim.
2. **Explicit Employee submission (`POST /api/overtime/authorizations` with
   `approval_timing = 'post_checkout'`)** ignores client-supplied `requested_minutes` and
   requires `employee_instruction_confirmed = true`, `instructed_by_name`,
   `instructed_by_role`, `instruction_channel` (`verbal | whatsapp | email | memo |
   lainnya`), and `reason`. Below `minimum_eligible_minutes` is rejected; durations above
   `maximum_daily_minutes` remain submittable with warning flag `exceeds_policy_max` and
   are capped later by canonical `overtime_calculations`.
3. **Client-only all-or-nothing approval** restricts approve/reject to
   `{"client_admin", "client_supervisor"}`. On approve, the server runs an evidence drift
   check against the current canonical check-in/check-out event and recomputed
   `observed_minutes` (returning `409 overtime_evidence_changed` if altered), re-checks
   open corrections and Timesheet locks, and locks `approved_minutes = actual_minutes =
   observed_minutes`, `over_cap_minutes = 0`, `lifecycle_stage = 'checkout_recorded'`.
   Toggling `allow_post_checkout_approval` OFF after submission does not block pending
   decisions. Non-response is surfaced through the read-only `is_overdue` indicator based
   on `post_checkout_sla_hours` (no auto-approve).
4. **Admin/Superadmin visibility & canonical downstream flow**: Work Time → Overtime
   displays the read-only filtered view (`GET /api/overtime/authorizations?approval_timing=...`)
   with timing, `policy_version` snapshot, `Over Policy Max`, `Overdue SLA`, instruction
   provenance, and decision metadata. Timesheet approval/lock materializes the claim into
   `overtime_requests` preserving `approval_timing`, `policy_id`, `policy_version`, and
   instruction provenance inside `source_snapshot`. Payroll consumes the claim strictly
   through the canonical ADR-005 gates.

### One-day duty authorization before shift

One-day duty is requested by the Employee before the duty date. The Employee selects only
the date, **Penggantian** or **Penambahan personel**, and the reason. The request is an
authorization in overtime_authorizations; it is not an Attendance record or payable
claim. The Employee must have exactly one active Assignment at the canonical Site on that
date, an active Overtime policy, no working roster for that date (or an editable Off
roster), and no Attendance event. A published, locked, finalized, or Attendance-used
roster is not changed.

The Client PIC approves before the selected Shift starts and makes the roster choice in
the approval. For **Penggantian**, the PIC selects an Employee who has a valid Site roster
for that date; the requesting Employee receives that roster's Shift. The selected
Employee's roster is not changed and their absence remains an Attendance concern. For
**Penambahan personel**, the PIC selects an active Shift scoped to that Site. Approval and
roster creation/update run in one transaction; employee_rosters remains the canonical
schedule owner and stores the authorization as provenance. The Admin/Superadmin view is
read-only and does not create a second roster.

The requester then uses normal Attendance check-in/out against the generated roster.
Only after final Attendance and an approved, locked Timesheet does Overtime materialize
the one-day duty claim. Timesheet net work minutes and the effective Overtime policy
establish eligible time and amount. The request is visible to the Admin for period-end
collection; Payroll still requires the canonical approved Timesheet, approved/locked
Overtime, and locked Overtime period. A duty date with no recorded work does not create
a payable claim.

The authorization is auditable through `overtime_authorizations` and
`overtime_authorization_histories`; checkout evidence remains in canonical
`attendance_events`, and the eventual payable claim remains in canonical
`overtime_requests`/`overtime_calculations`. Tenant, Client, employee, and Site scope is
checked at the API/domain boundary. `/api/overtime/authorizations` supports Employee
self-service, scoped Client review, tenant Admin/Superadmin monitoring, and Site-scoped
operational roles; query limits are bounded. Existing requests created against an
approved/locked Timesheet remain available for other Work Time cases.

This separation is important for financial accuracy: Client agreement defines a duration
ceiling; Attendance establishes actual presence; Timesheet establishes reviewed work;
and the existing Overtime policy establishes eligible minutes and employee-side amount.
These authorities are not interchangeable.

The pre-checkout authorization is distinct from the existing canonical request lifecycle.
That lifecycle reads `GET /api/overtime/requests`, reads approved history with the same
endpoint's status filter, and sends decisions to
`POST /api/overtime/requests/<id>/approve|reject`. Employee or authorized tenant-side
Work Time users create those requests against an approved/locked Timesheet. The request
reason records the PIC's verbal instruction and operational context.

`hours` represents additional work minutes. `duty` represents one Employee's additional
duty; `duty_replacement` and `duty_reinforcement` distinguish replacement coverage from
additional personnel. Client review actions are rendered from backend `allowed_actions`.
For the existing Timesheet-based Overtime request lifecycle, an active Approval Routing
instance owns the decision. One-day pre-duty authorization is the explicit exception:
the scoped Client PIC approves it directly so roster materialization is atomic with that
approval. The Admin/Superadmin monitors and collects the eventual claim for period-end
Payroll; the generated roster remains owned by employee_rosters.

The Client Dashboard's approved-history card is a read-only projection of these same
requests. Each row includes the active Overtime period state so the reviewer can distinguish
approved requests awaiting a period lock from Overtime ready for Payroll. It displays
approved minutes/duty and status, not an invoice amount. The current
Client Billing summary prices per-head, per-Site, or per-shift units and does not include
Overtime requests. `overtime_calculations.amount` is the employee-side Overtime
calculation from the Payroll profile rate; it is not a Client invoice tariff. Connecting
approved Overtime to customer billing requires an explicit contract/tariff rule and must
not reuse that employee-pay amount as a billable charge by implication.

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

## Tata Letak Auto-First Work Time → Overtime & Manual Fallback (v1)

Halaman **`Work Time → Overtime`** (`workspace_mode == "overtime"` pada
[admin_timesheet_overtime.html](../../templates/dashboard/admin_timesheet_overtime.html))
disusun mengikuti alur **Auto-First, Lock-Clear, Manual-Last-Resort** sesuai **ADR-005**:

1. **Blok 1 — Monitoring Otorisasi Otomatis & Coverage (Paling Atas)**:
   - **`Otorisasi overtime dari Client`** (`[data-tso-authorizations]`): Menampilkan
     seluruh otorisasi DSBEV1 (`pre_checkout`, `post_checkout`, `duty`, `post_duty` / darurat)
     serta status materialisasi ke `overtime_requests`.
   - **`Candidate Hari Tambahan dari Penggantian`** (`[data-tso-coverage-evidence]`):
     Evidence penggantian roster untuk dijadikan draft Overtime.
2. **Blok 2 — Kunci Periode Overtime / Gerbang Payroll**:
   - Menggantikan judul lama `"Timesheet sumber Overtime"` menjadi **`Kunci Periode Overtime (Gerbang Payroll)`**.
   - Fokus tabel adalah status **Overtime Period Lock (`overtime_period_locks`)** — terpisah
     dari `Timesheet Lock` (`timesheets.locked_at` di tab `01 Timesheet`) — beserta aksi
     bulk/individual `LOCK` & `REOPEN`.
   - Pada panel detail (`[data-tso-detail]`), status periode & daftar klaim Overtime periode
     berjalan ditampilkan terlebih dahulu; rincian kehadiran harian diringkas dalam toggle
     tertutup (`<details class="tso-daily-entries-details">`).
   - **Input Overtime Manual (`[data-tso-ot-form]`)** ditempatkan di dalam accordion tertutup
     **`Input Overtime Manual (Fallback Ketidakpatuhan Sistem)`** (`[data-tso-manual-fallback]`)
     sebagai pilihan terakhir ketika user atau PIC di project gagal memproses otorisasi
     otomatis sebelum cutoff, dan wajib menyertakan alasan pengecualian (`name="reason"`).
   - Tab **`03 Perlu Ditangani`** (`work_time_exception_phase2.js`) menyediakan tautan
     **`Buka Fallback Manual`** (`?timesheet_id=...&open_manual_fallback=1`) untuk
     membuka accordion fallback tersebut secara langsung saat diperlukan.
3. **Blok 3 — Konfigurasi Aturan (`Overtime Policy` & `Policy Kompensasi Penggantian`)**:
   - Diposisikan di bagian bawah workspace agar operator harian tidak perlu melewati form
     konfigurasi policy sebelum memonitor klaim dan mengunci periode.

## Post-Duty & Emergency Unscheduled Duty Approval (v1)

Jalur **1 Hari Duty Susulan (`post_duty`)** melengkapi overtime per jam untuk kasus
penebalan mendadak atau kehadiran di hari Off/tanpa roster tanpa mengubah roster
historis yang sudah final (**ADR-004**):
- **Kontrol Policy (`overtime_policies`)**: `allow_post_duty_approval` (default `0`),
  `allow_emergency_unscheduled_checkin` (default `0`), `duty_shortfall_tolerance_minutes`
  (default `90`, rentang `0..480`), `duty_maximum_minutes` (default `720`, rentang `60..1440`),
  dan `duty_below_minimum_behavior` (`'hourly_fallback'` | `'reject'`).
- **Endpoint & Aktor**:
  - `GET /api/overtime/authorizations/post-duty-candidates` mengembalikan riwayat
    check-in/check-out tanpa jadwal kerja normal atau mode `emergency_unscheduled`
    dalam rentang `post_checkout_max_days`.
  - `POST /api/overtime/authorizations` (`authorization_type='duty'`,
    `approval_timing='post_checkout'`) menerima konfirmasi perintah, pemberi perintah,
    kanal instruksi, `incident_reference` opsional, dan `duty_mode`.
  - Persetujuan **Client-only** (`client_admin` / `client_supervisor`) memilih shift
    acuan (`duty_reference_shift_id`) atau personel digantikan tanpa menulis ke
    `employee_rosters`, disertai **evidence drift check**.
- **Evaluasi (`_evaluate_overtime_request_with_conn`)**: Ambang kelayakan penuh 1 duty
  adalah `max(minimum_eligible_minutes, duty_target_minutes - duty_shortfall_tolerance_minutes)`.
  Bila di bawah ambang tersebut, sistem memproses `hourly_fallback` proporsional atau
  menandai `ineligible` (`duty_below_minimum_with_tolerance`).
- **Cakupan v2 (Ditunda)**: Batch dispatch insiden oleh Danru tidak termasuk dalam v1.


