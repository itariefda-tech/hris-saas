---
title: Duty Coverage Compensation Roadmap
document_type: execution
status: ACTIVE
module: timesheet-overtime
concern: duty-coverage-compensation
owner: time-review
last_verified: 2026-08-31
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - payroll_engine.py
  - services/duty_coverage.py
  - tests/test_duty_coverage_phase7_recovery.py
  - tests/test_canonical_timesheet_ds3.py
  - tests/test_overtime_engine_ds4.py
  - tests/test_payroll_source_ds5.py
  - docs/04-DECISIONS/ADR-004-roster-daily-schedule-authority.md
  - docs/04-DECISIONS/ADR-005-attendance-payroll-authority.md
  - docs/05-MODULES/shift-work-mode.md
  - docs/05-MODULES/attendance.md
  - docs/05-MODULES/timesheet-overtime.md
  - docs/05-MODULES/payroll.md
  - docs/06-EXECUTION/active-roadmaps/duty-coverage.md
---

# Roadmap Kompensasi Penggantian Insidental

Tanggal rancangan dicatat: 2026-08-30

Status: **PHASE 6 LOCAL GATES COMPLETE — EXTERNAL SIGN-OFF AND ROLLOUT PENDING**

Domain source: **Duty Coverage / Penggantian**
Domain kalkulasi: **Timesheet dan Overtime**
Final consumer: **Payroll**

## 1. Tujuan dan Contoh Bisnis

Roadmap ini mencatat extension untuk Client/Site yang melarang pertukaran jadwal
simetris. Ketika SO A tidak masuk dan SO B mengambil duty A, roster bulanan B tidak
dikurangi atau dipindahkan. Duty tersebut menjadi hari kerja tambahan B.

Contoh target:

```text
Baseline SO A: 20 hari dijadwalkan
SO A no-show pada 1 duty: 19 hari hadir + 1 absent

Baseline SO B: 20 hari dijadwalkan
SO B menjalankan 1 Duty Coverage: 21 hari hadir
Hari ke-21: candidate kompensasi tambahan sesuai policy Client/Site
```

Rancangan tidak menganggap setiap Leave sebagai absent. Approved paid Leave,
unpaid Leave, no-show, dan Attendance Correction tetap diselesaikan oleh owner
masing-masing sebelum Payroll memakai hasil final.

## 2. Baseline Runtime dan Gap

Kemampuan yang sudah tersedia:

- Duty Coverage membuat atau mengubah roster pengganti pada canonical
  `employee_rosters` dengan `source=duty_coverage` dan case key sebagai provenance;
- roster employee asal tetap dipertahankan;
- Attendance membuktikan employee asal absent/on-leave dan employee pengganti hadir;
- Timesheet menyimpan serta mengunci hasil Attendance per employee dan periode;
- Payroll hanya dapat memakai approved/locked Timesheet serta approved Overtime dan
  locked Overtime period;
- payroll scheme existing dapat merepresentasikan 19/20 hari melalui prorata atau
  potongan daily rate sesuai konfigurasi.

Gap yang harus ditutup:

- Overtime saat ini terutama memakai menit setelah `scheduled_end`;
- satu shift Duty Coverage yang selesai tepat pada jam jadwal menghasilkan nol menit
  Overtime walaupun secara bisnis merupakan hari tambahan;
- roster hasil Duty Coverage terlihat sebagai work day normal pada Attendance;
- 21 hari hadir tidak otomatis menambah pembayaran karena basic salary tetap satu
  periode;
- classification/evidence immutable dan full-shift Overtime lifecycle sudah tersedia;
- reconciliation 19/20 SO asal terhadap 21 hari SO pengganti masih pekerjaan Phase 4.

## 3. Authority dan Invariant

Target chain tetap:

```text
Duty Coverage case
-> employee_rosters
-> attendance_events
-> attendance_calculations
-> approved/locked Timesheet
-> approved Overtime + locked period
-> Payroll official_calculation_source = approved_timesheet_and_overtime
```

Invariant wajib:

- [x] `employee_rosters` tetap satu-satunya daily schedule authority.
- [x] Duty Coverage tidak menulis Attendance, Timesheet, Overtime, atau Payroll
      secara langsung saat apply roster.
- [x] Attendance membuktikan actual work dan tidak mengesahkan nilai kompensasi.
- [x] Timesheet menyimpan actual day/minute evidence dan tidak menentukan rate.
- [x] Overtime memiliki klasifikasi, policy, candidate/request, kalkulasi, approval,
      history, dan period lock.
- [x] Payroll hanya mengonsumsi hasil approved/locked; tidak menginfer kompensasi
      langsung dari `source=duty_coverage`.
- [x] Leave/no-show disposition employee asal tidak diubah oleh kompensasi pengganti.
- [x] Policy selalu tenant-scoped, effective-dated, dan dapat dipersempit ke Client/Site.
- [x] Tidak ada auto-approval atau fake success ketika evidence belum lengkap.

## 4. Kontrak Produk yang Harus Diputuskan

Pilihan mode yang diusulkan:

| Mode | Evidence | Formula | Penggunaan |
| --- | --- | --- | --- |
| `STANDARD_EXTRA_MINUTES` | Menit setelah jam selesai | Jam x overtime rate x multiplier | Lembur normal pada hari kerja terjadwal |
| `FULL_SHIFT_OVERTIME` | Actual net work minutes pada duty tambahan | Jam eligible x overtime rate x multiplier | Seluruh shift Penggantian dianggap lembur |
| `EXTRA_DAY_RATE` | Satu completed extra duty | Daily rate atau fixed site rate | Client membayar tepat satu hari tambahan |

Keputusan Phase 0 wajib menjawab:

- [x] Gunakan `FULL_SHIFT_OVERTIME` sebagai mode pertama; `EXTRA_DAY_RATE` belum
      diaktifkan.
- [x] Gunakan rate Overtime dari payroll profile.
- [x] Multiplier/minimum/rounding memakai parent Overtime policy; maximum eligible
      minutes memakai coverage policy dengan fallback 480 menit.
- [x] Partial shift, missing checkout, early checkout, dan holiday diblokir untuk
      mode awal; completed overnight shift didukung.
- [x] Hanya replacement dengan exact prior state `off_day` yang eligible.
- [x] Candidate tanpa prior roster adalah blocker.
- [x] Candidate dibuat idempotent sebagai Overtime `draft` setelah Timesheet
      approved/locked; tidak auto-submit atau auto-approve.
- [x] Policy dan request tetap memakai owner, tenant scope, actor scope, serta
      approval routing Overtime canonical.
- [x] Rest/break adalah `manual_optional` secara default: tidak diperhitungkan
      sebagai blocker kecuali Site secara eksplisit memilih `enforced` dan mengisi
      minimum rest.
- [x] Fallback maksimum kerja per hari adalah 8 jam (480 menit). Fallback maksimum
      hari kerja berturut-turut adalah 24 hari; Client/Site dapat menyetel batas
      yang lebih ketat, termasuk 22 hari.
- [x] Absence disposition yang dapat menghasilkan 19/20 adalah `no_show`, unpaid
      Leave, atau hasil Attendance Correction; approved paid Leave tidak boleh
      diam-diam diubah menjadi absent.

### 4.1 Technical Decision Pack — Audit 2026-08-30

Audit menemukan bahwa `overtime_policies` sudah tenant/Client/Site-scoped dan
effective-dated dengan resolver specificity Site -> Client -> Tenant. Namun policy
belum memiliki coverage compensation mode atau overlap guard, Overtime evidence
normal hanya menghitung waktu sesudah `scheduled_end`, dan Payroll sudah mengabaikan
nilai Overtime yang disuplai langsung dari payload ketika canonical authority tersedia.

Rekomendasi teknis yang siap dibekukan setelah Product/HR/Operations memutuskan
formula bisnis:

| Concern | Rekomendasi teknis | Status keputusan |
| --- | --- | --- |
| Mode awal | `FULL_SHIFT_OVERTIME` memakai actual net work minutes untuk duty tambahan; `EXTRA_DAY_RATE` belum diaktifkan. | Dibekukan |
| Eligibility | Otomatis eligible hanya jika replacement berasal dari exact prior roster `off_day` dan case/roster provenance masih cocok. Prior state `absent`/no-roster menjadi blocker. | Dibekukan |
| Candidate | Buat paling awal sebagai Overtime `draft` idempotent setelah Timesheet approved/locked; tidak pernah auto-submit atau auto-approve. | Dibekukan |
| Policy persistence | Tambahkan child policy additive dalam owner Overtime untuk coverage-specific mode/rate/guard/version, bukan owner Payroll atau schedule baru. | Dibekukan |
| Evidence | Snapshot harus mengikat case key, prior roster state, source/reference roster, Attendance Calculation, Timesheet entry, policy version, dan actual net work minutes. | Siap dibekukan |
| Safety | Rest/break default `manual_optional`; bila `enforced`, minimum rest wajib diisi. Batas kerja fallback adalah 480 menit/hari dan 24 hari berturut-turut; Site/Client dapat memperketat, misalnya 22 hari. | Dibekukan |
| SO asal | Hanya no-show/unpaid absence atau Attendance Correction yang menghasilkan 19/20; approved paid Leave tidak diubah. | Siap dibekukan |
| Payroll | Base salary SO B tetap dihitung normal; hanya satu approved/locked Overtime amount ditambahkan. | Siap dibekukan |

Rekomendasi ini tidak menetapkan rate, multiplier, cap, atau kebijakan ketenagakerjaan.
Nilai tersebut harus diputuskan pemilik bisnis untuk Client/Site target dan direkam
sebagai policy effective-dated.

## 5. Target Data dan Provenance

Policy direkomendasikan tetap berada pada owner Overtime, sebagai extension
effective-dated dan tenant/Client/Site-scoped. Nama field final wajib mengikuti audit
schema saat Phase 1; bentuk contract yang dibutuhkan:

```text
compensation_mode
scope: tenant/client/site
effective_from/effective_to
rate_source
fixed_rate (nullable)
minimum_eligible_minutes
rounding_minutes
maximum_daily_minutes
weekday/rest-day/holiday multiplier
auto_candidate_behavior
rest/hour/consecutive-day guards
policy_version
```

Evidence per duty harus membekukan:

```text
duty_coverage_case_key
replacement_roster_id
roster source/source_reference
replacement prior state
work date, shift, Client, Site, Assignment
Attendance Calculation ID/version
Timesheet/entry ID/version
policy ID/version and effective scope
actual net work minutes
classification and calculation reason
```

`duty_coverage_cases` boleh menyimpan snapshot policy/classification untuk audit,
tetapi tidak menjadi calculation owner. Overtime Calculation tetap record final yang
menentukan eligible minutes/amount sebelum Payroll.

## 6. Roadmap Implementasi Bertahap

### 6.1 Aturan Checkbox

- `[ ]` belum dimulai atau belum memiliki evidence;
- `[-]` sedang dikerjakan; hanya satu phase aktif;
- `[x]` selesai setelah implementation, persistence, permission, test, dan evidence
  relevan terbukti;
- `[!]` blocked dan harus mencatat keputusan/owner yang dibutuhkan.

Menulis kode saja tidak cukup untuk mencentang phase. Setiap phase harus memiliki
execution-log entry serta jumlah PASS/FAIL/SKIP.

### 6.2 Master Phase Tracker

- [x] **Phase 0 — Product Decision dan Contract Freeze**
- [x] **Phase 1 — Schema/Policy dan Immutable Provenance Foundation**
- [x] **Phase 2 — Candidate Safety dan Extra-Duty Classification**
- [x] **Phase 3 — Overtime Candidate, Calculation, Approval, dan Lock**
- [x] **Phase 4 — Absence serta Payroll Reconciliation**
- [x] **Phase 5 — Admin UI, Review, Audit, dan Correction UX**
- [-] **Phase 6 — Full Regression, Migration Rehearsal, dan Controlled Rollout**

Phase 0–6 engineering selesai secara lokal. Seluruh technical gate lokal Phase 6
sudah hijau; operator UAT, owner sign-off, dan external rollout tetap pending dan
tidak dijalankan.

### Phase 0 — Product Decision dan Contract Freeze

Status: `[x] COMPLETE — USER-APPROVED CONTRACT FREEZE`

Tujuan: membekukan formula dan boundary bisnis sebelum schema berubah.

Checklist:

- [x] Re-audit schema, route, service, UI, permission, dan test Overtime/Payroll.
- [x] Re-audit policy resolution tenant -> Client -> Site dan effective date.
- [x] Rekam baseline behavior untuk full shift tepat waktu, overtime normal, off-day,
      holiday, overnight, missing checkout, dan partial shift.
- [x] Selesaikan seluruh keputusan Section 4 bersama Product/HR/Operations.
- [x] Bekukan enum mode, rate source, rounding/cap, dan correction behavior.
- [x] Bekukan permission matrix policy/create/submit/approve/reopen/lock.
- [x] Bekukan stable error code dan lifecycle candidate/request/calculation.
- [x] Tentukan apakah policy baru additive pada `overtime_policies` atau memakai
      versioned child table tanpa membuat owner kalkulasi kedua.
- [x] Catat baseline test, known failure, risk, actor, reviewer, dan approval.

Mandatory gate:

- [x] Tidak ada formula kompensasi material yang masih diasumsikan.
- [x] ADR-004 dan ADR-005 tetap dipertahankan.
- [x] Absence employee asal dan kompensasi pengganti tetap domain-separate.
- [x] Scope Phase 1 additive, deterministic, reversible, dan punya recovery plan.

### Phase 1 — Schema/Policy dan Immutable Provenance Foundation

Status: `[x] COMPLETE LOCALLY — POLICY/RESOLVER FOUNDATION ONLY`

Tujuan: menyediakan policy versioned dan evidence link tanpa mengubah hasil Payroll.

Checklist:

- [x] Buat migration additive policy/provenance sesuai hasil Phase 0.
- [x] Tambahkan constraint, index, effective-date overlap guard, dan tenant scope.
- [x] Implementasikan resolver specificity Site -> Client -> Tenant.
- [x] Simpan policy version contract pada policy foundation; snapshot per duty tetap
      Phase 2 saat evidence Attendance/Timesheet tersedia.
- [x] Pertahankan `employee_rosters` sebagai schedule authority tunggal.
- [x] Pertahankan Duty Coverage case/event sebagai workflow/audit evidence.
- [x] Tambahkan migration fresh/upgrade/re-run rehearsal pada database
      disposable.
- [x] Tambahkan tenant/client/site/period isolation tests.
- [x] Buktikan Phase 1 belum mengubah Attendance, Timesheet, Overtime amount, atau
      Payroll result.

Mandatory gate:

- [x] Schema additive dan existing row tetap valid.
- [x] Tidak ada parallel schedule atau payroll authority.
- [x] Resolver deterministic dan fail closed pada overlap/ambiguity/guard tidak valid;
      guard yang tidak diisi memakai fallback canonical.
- [x] Migration re-run dan integrity schema lulus pada disposable database;
      backup/restore penuh tetap Phase 6.

### Phase 2 — Candidate Safety dan Extra-Duty Classification

Status: `[x] COMPLETE LOCALLY — CLASSIFICATION/EVIDENCE ONLY`

Tujuan: membuktikan kapan satu Duty Coverage benar-benar merupakan extra duty.

Checklist:

- [x] Baca roster `source`, case key, dan prior roster state dari immutable Duty
      Coverage snapshot serta Attendance Work Plan/Calculation snapshot tanpa
      menjadikan Attendance calculation owner.
- [x] Implementasikan classification `extra_duty` server-side tanpa membuat request,
      approval, calculation amount, atau Payroll row.
- [x] Tolak prior roster bukan exact `off_day`, missing roster, missing/ambiguous
      Attendance Calculation, incomplete punch, dan stale/missing provenance.
- [x] Terapkan maximum-hours dan consecutive-day policy canonical dengan fallback
      480 menit/24 hari; rest `manual_optional` dilaporkan `not_enforced`.
- [x] Jadikan no-roster case blocker sesuai keputusan Phase 0.
- [x] Revalidate policy scope/effective version saat downstream
      candidate dibuat.
- [x] Tambahkan planned/emergency, locked off-day, overnight, holiday, partial, dan
      race tests.
- [x] Pastikan classification tidak membuat request atau approval palsu.

Mandatory gate:

- [x] Planned full-shift dan emergency yang sudah `REVIEWED` terklasifikasi
      deterministically dan menyimpan evidence immutable; emergency sebelum review
      tetap blocker.
- [x] Duty biasa tidak dapat menjadi `extra_duty` tanpa case, roster provenance, dan
      exact prior `off_day`.
- [x] Missing/ambiguous Attendance evidence fail closed.
- [x] Batas 480 menit dan 24 hari benar-benar dievaluasi sebelum candidate; rest
      manual-optional disimpan sebagai `not_enforced`, bukan `passed`.
- [x] Sediakan smoke/UAT read-only action pada workspace Penggantian untuk menjalankan
      classification dan menampilkan evidence ID/status/blocker tanpa membuat
      Overtime request, amount, atau Payroll mutation.
- [x] Uji otomatis dan fail-close untuk partial/early checkout serta holiday; keduanya
      tidak boleh menjadi full-shift extra-duty candidate.
- [x] Uji overnight completed duty dengan 480 menit; perhitungan lintas tengah malam
      tetap dapat diklasifikasikan bila provenance dan batas policy terpenuhi.
- [x] Uji emergency locked off-day yang telah direview; lock Roster tetap utuh dan
      evidence dapat dibaca tanpa menulis schedule baru.
- [x] Uji correction Attendance: calculation versi baru menghasilkan evidence baru
      dan evidence lama tetap immutable untuk audit.
- [x] Uji exact replay: unique key/idempotency tidak membuat evidence duplikat.

### Phase 3 — Overtime Candidate, Calculation, Approval, dan Lock

Status: `[x] COMPLETE LOCALLY — APPROVAL/PERIOD-LOCK/PAYROLL GATE VERIFIED`

Tujuan: mengubah extra-duty evidence menjadi kompensasi payroll-ready hanya setelah
approval canonical.

Checklist:

- [x] Implementasikan calculation candidate berdasarkan evidence immutable dan mode
      policy `FULL_SHIFT_OVERTIME`.
- [x] `FULL_SHIFT_OVERTIME` memakai actual net work minutes, bukan selisih setelah
      scheduled end.
- [-] `EXTRA_DAY_RATE` ditunda secara eksplisit; mode awal yang disetujui hanya
      `FULL_SHIFT_OVERTIME`.
- [x] Terapkan minimum, rounding, cap, multiplier, holiday, dan partial-shift rule.
- [x] Buat candidate/draft idempotent; jangan auto-submit atau auto-approve.
- [x] Pertahankan request/calculation version dan immutable source snapshot.
- [x] Gunakan lifecycle submit/approve/reject/cancel, approval routing, actor scope,
      serta period reopen Overtime canonical tanpa bypass baru.
- [x] Lock approved calculation dan Overtime period sebelum Payroll.
- [x] Tambahkan stale Attendance/evidence, correction, replay, migration re-run,
      tenant denial, dan period reopen tests.
- [x] Verifikasi approval/lock/reject/cancel/reopen coverage candidate dan Payroll
      consumer; pastikan overtime normal existing tidak berubah.

Mandatory gate:

- [x] Shift tepat waktu pada extra duty menghasilkan 480 menit eligible sesuai
      policy dan snapshot rate payroll profile.
- [x] Shift tepat waktu pada work day biasa tetap menghasilkan nol extra minutes.
- [x] Payroll belum dapat memakai draft/rejected/unlocked calculation.
- [x] Exact replay tidak menduplikasi request, calculation, atau amount.

### Phase 4 — Absence serta Payroll Reconciliation

Status: `[x] COMPLETE LOCALLY — 19/20 AND 21 + COMPENSATION VERIFIED`

Tujuan: membuktikan hasil 19 hari dan 21 hari + kompensasi tanpa double counting.

Checklist:

- [x] Uji SO asal 20 scheduled, 19 present, 1 no-show/unpaid absence.
- [x] Uji approved paid Leave tidak diam-diam menjadi absent; unpaid Leave tetap
      deductible berdasarkan immutable `request_kind` snapshot.
- [x] Uji correction/reopen sebelum dan sesudah Timesheet/Overtime lock serta
      immutable Payroll approval history.
- [x] Uji SO pengganti 20 baseline + 1 completed coverage duty.
- [x] Pastikan base salary SO pengganti tidak berubah menjadi 21/21 denominator yang
      menghilangkan kompensasi tambahan.
- [x] Tambahkan approved extra-duty amount tepat satu kali ke Payroll.
- [x] Uji `PRORATED_ATTENDANCE` dan `FULL_MONTHLY_DEDUCTION`.
- [x] Uji rate/multiplier/amount snapshot tidak dapat diganti dari Payroll payload.
- [x] Uji Payroll stale-authority, reopen, recalculation, dan correction flow.
- [x] Rekonsiliasi Timesheet days/minutes + Overtime amount + Payroll breakdown.

Mandatory gate:

- [x] SO asal menghasilkan 19/20 hanya pada absence disposition yang eligible.
- [x] SO pengganti menghasilkan base salary normal + satu approved compensation.
- [x] Tidak ada double pay atau double deduction.
- [x] `official_calculation_source` tetap `approved_timesheet_and_overtime`.

### Phase 5 — Admin UI, Review, Audit, dan Correction UX

Status: `[x] COMPLETE LOCALLY — OPERATOR UI, AUDIT, AND TENANT-SAFE EXPORT`

Tujuan: membuat policy, candidate, approval, blocker, dan correction dapat dipahami
operator tanpa direct database action.

Checklist:

- [x] Tempatkan konfigurasi kompensasi pada owner Overtime/Work Time yang sesuai.
- [x] Tampilkan effective tenant/Client/Site policy dan version.
- [x] Tampilkan badge `Hari tambahan dari Penggantian` pada Timesheet/Overtime.
- [x] Tampilkan source duty/case/date/shift serta prior roster state secara aman.
- [x] Sediakan action create/submit/approve/reject/reopen/lock sesuai permission.
- [x] Tampilkan blocker no checkout, insufficient evidence, stale policy, safety
      limit, locked period, dan Payroll existing dengan next action.
- [x] Bedakan status SO asal dan kompensasi SO pengganti; jangan tampilkan seolah
      satu transaksi memindahkan gaji antar-employee.
- [x] Verifikasi desktop/mobile, overflow, focus, keyboard, ARIA, reload, hard
      refresh, back/forward, dan duplicate initialization.
- [x] Tambahkan audit reconstruction dan export evidence yang tenant-safe.

Mandatory gate:

- [x] UI tidak menawarkan approval ketika backend akan menolak.
- [x] Operator dapat menjelaskan formula dan source setiap amount.
- [x] Correction diarahkan ke owner Attendance/Timesheet/Overtime/Payroll yang tepat.
- [x] Permission dan cross-tenant/site negative browser tests lulus.

### Phase 6 — Full Regression, Migration Rehearsal, dan Controlled Rollout

Status: `[-] LOCAL TECHNICAL GATES COMPLETE — EXTERNAL SIGN-OFF/ROLLOUT PENDING`

Tujuan: menutup regression dan membuktikan rollout/recovery proporsional terhadap
risiko Payroll.

Checklist:

- [x] Jalankan unit/domain/API/database/integration/regression bertahap.
- [x] Jalankan full Attendance -> Timesheet -> Overtime -> Payroll E2E.
- [x] Jalankan browser E2E planned dan emergency extra-duty flow.
- [x] Jalankan tenant/permission/IDOR/CSRF/security matrix.
- [x] Jalankan concurrency, retry, idempotency, correction, reopen, dan rollback.
- [x] Rehearsal migration/backup/restore pada database disposable.
- [x] Ukur query/performance pada jumlah Employee dan periode representatif.
- [x] Update canonical docs dan tulis evidence record dengan PASS/FAIL/SKIP.
- [x] Automated controlled local pilot dengan policy target dan data sintetis.
- [ ] Dapatkan Product/HR/Operations/Payroll owner sign-off.
- [ ] External rollout hanya setelah target, change window, backup owner, incident
      owner, dan recovery evidence disetujui.

Mandatory gate:

- [x] Seluruh relevant regression 0 unexplained failure.
- [x] Tidak ada mutation production atau data nyata tanpa otorisasi terpisah.
- [x] Kill switch/reopen/correction/recalculation dan recovery terbukti.
- [-] Known limitation terdokumentasi; operator sign-off non-production masih pending.

## 7. Test Scenario Utama

### 7.1 Happy Path Target

- [x] SO A memiliki 20 scheduled work days.
- [x] SO A no-show pada satu duty dan tidak memiliki approved paid Leave.
- [x] Attendance Calculation SO A menghasilkan 19 present dan 1 absent.
- [x] Duty Coverage memilih SO B yang memiliki exact prior off-day.
- [x] SO B check-in/out satu full shift sesuai jadwal.
- [x] Attendance dan Timesheet SO B menghasilkan 21 present work days.
- [x] Overtime menghasilkan satu eligible extra-duty candidate.
- [x] Approver menyetujui dan Overtime period dikunci.
- [x] Payroll SO A merekonsiliasi 19/20 sesuai scheme.
- [x] Payroll SO B merekonsiliasi base salary normal + satu kompensasi approved.

### 7.2 Negative dan Boundary

- [x] SO A memiliki approved paid Leave: tidak dipaksa menjadi absent.
- [x] SO B tidak check-in: tidak ada kompensasi meskipun roster sudah diterapkan.
- [x] SO B missing checkout: calculation fail closed atau correction sesuai policy.
- [x] SO B hanya bekerja partial shift: mode awal fail closed sesuai frozen policy.
- [x] Candidate tidak memiliki prior roster: manual review/blocker sesuai policy.
- [x] Candidate sudah scheduled: Duty Coverage tetap blocker.
- [x] Rest/max-hour/consecutive-day limit gagal: apply/candidate ditolak sesuai policy.
- [x] Overtime request draft/rejected/unlocked: Payroll tidak mengonsumsi amount.
- [x] Attendance/Timesheet source atau policy berubah setelah candidate: stale
      evidence ditolak.
- [x] Payroll sudah approved: correction tidak rewrite history secara diam-diam.
- [x] Cross-tenant/Client/Site actor tidak dapat melihat atau mengubah evidence.
- [x] Retry/double-submit tidak menggandakan hari, request, atau pembayaran.

## 8. Explicit Non-Scope

- transfer atau pengurangan gaji langsung dari SO A ke SO B;
- direct Payroll write dari Duty Coverage;
- auto-approval Overtime;
- symmetric roster swap;
- dua shift canonical pada employee/date yang sama;
- perubahan Assignment, Crew membership, PKWT, atau kontrak employee;
- perubahan status Leave oleh Duty Coverage;
- retrospective Attendance event sintetis;
- force unlock Timesheet, Overtime period, atau Payroll;
- deployment atau real-data migration tanpa otorisasi terpisah.

## 9. Risk Register

| Risiko | Dampak | Mitigasi/Gate |
| --- | --- | --- |
| Semua Duty Coverage otomatis dibayar | Overpayment | Exact source/prior-state/policy evidence dan approval |
| No-roster dianggap off-day | Data roster tidak lengkap menjadi pembayaran | Manual review/fail closed sampai publication evidence cukup |
| Hari tambahan masuk denominator basic salary | Kompensasi hilang atau salah | Reconciliation test base salary + separate approved amount |
| Attendance menentukan uang | Duplicate calculation owner | Attendance hanya memberi actual evidence |
| Duty Coverage menulis Payroll | ADR-005 rusak | Payroll hanya approved Timesheet/Overtime |
| Approved Leave berubah absent | Salah potong gaji | Leave/Attendance disposition tetap owner terpisah |
| Batas kerja/hari berturut-turut tidak diperiksa | Risiko operasional dan policy | Phase 2 canonical safety guard (fallback 8 jam/24 hari) sebelum rollout |
| Rest/break dianggap lolos padahal hanya toleransi manual | Audit operasional keliru | Status eksplisit `not_enforced`; hanya diuji bila Site memilih `enforced` |
| Policy berubah retrospektif | Amount historis berubah | Effective version dan immutable snapshot |
| Request/retry ganda | Double payment | Deterministic key, idempotency, unique constraint, lock |
| Cross-tenant/site policy leak | Salah rate dan data exposure | Actor-derived scope dan negative tests |
| Correction setelah Payroll | History tidak dapat direkonsiliasi | Reopen/correction owner dan append-only evidence |

## 10. Definition of Done

Extension belum selesai sampai:

- [x] seluruh keputusan Phase 0 disetujui;
- [x] policy dan provenance versioned serta tenant-safe;
- [x] extra-duty classification deterministic;
- [x] rest/hour/consecutive-day guard eksplisit untuk target policy; rest
      `manual_optional` tercatat sebagai tidak dipaksakan, bukan diam-diam lolos;
- [x] full-shift exact-schedule menghasilkan candidate sesuai mode;
- [x] Overtime approval dan period lock tetap wajib;
- [x] hasil 19/20 dan 21 + compensation terbukti end-to-end secara lokal;
- [x] approved Leave/no-show/correction boundary benar secara lokal;
- [x] tidak ada duplicate authority atau double counting pada automated reconciliation;
- [x] permission, tenant isolation, audit, idempotency, dan recovery lulus;
- [x] desktop/mobile/browser persistence lulus;
- [x] migration/backup/restore disposable lulus;
- [x] canonical documentation dan evidence diperbarui;
- [ ] Product/HR/Operations/Payroll owner sign-off tersedia;
- [x] PASS/FAIL/SKIP dan residual gap dilaporkan pada
      [final local closure/UAT evidence](../../07-EVIDENCE/regression-reports/20260831-duty-coverage-compensation-local-closure-uat.md).

### Deferred PR — Audit dan Keputusan Payroll

Engineering Duty Coverage Compensation ditutup sampai batas immutable evidence dan
candidate Overtime. Audit Payroll sengaja dijadwalkan setelah Attendance berjalan,
stabil, dan final. PR berikut tidak menghalangi UAT operasional roster/Attendance:

- [ ] Bekukan pilihan formula nominal: `FULL_SHIFT_OVERTIME` atau tarif gaji satu
      hari (`EXTRA_DAY_RATE`); mode kedua masih nonaktif.
- [ ] Bekukan perlakuan Payroll untuk sakit berbayar, izin berbayar, `unpaid_leave`,
      dan no-show SO asal; Duty Coverage tidak boleh mengubah klasifikasi Leave.
- [ ] Audit rate, multiplier, rounding, pajak, tunjangan, dan potongan yang berlaku
      pada kompensasi SO pengganti.
- [ ] Buktikan pada UAT Payroll bahwa baseline 22 hari + satu completed coverage duty
      direkonsiliasi sebagai 23 hari aktual dan tepat satu kompensasi, tanpa double
      counting terhadap base salary.
- [ ] Bekukan correction cycle ketika Attendance/Timesheet/Overtime berubah setelah
      Payroll draft atau setelah Payroll approved; approved history tidak boleh
      ditulis ulang diam-diam.
- [ ] Jalankan audit Payroll, target non-production reconciliation, dan Payroll owner
      sign-off setelah Attendance memperoleh acceptance operasional.

## 11. Execution Log

Tambahkan baris ketika phase dimulai, blocked, dilanjutkan, atau selesai. History
tidak boleh dihapus atau ditimpa.

| Tanggal | Phase | Status | Scope/hasil | Verification | Risiko/gap | Actor/reviewer |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-08-30 | Roadmap | RECORDED | Baseline, authority, keputusan terbuka, target contract, Phase 0-6, test scenario, risk, dan Definition of Done dicatat. Tidak ada runtime/schema/data mutation. | Markdown structure, internal references, docs validator, dan diff check | Formula, rate source, safety limit, no-roster treatment, auto-draft behavior, serta owner approval menunggu Phase 0 | Codex / arahan pengguna |
| 2026-08-30 | Phase 0 | IN_PROGRESS_TECHNICAL_AUDIT_COMPLETE | Authority/schema/route/lifecycle audited. Existing Overtime policy resolves Site -> Client -> Tenant but has no coverage mode/overlap guard; regular evidence is post-scheduled-end only; Payroll remains authority-locked. Technical decision pack recommends full-shift candidate as draft only, exact off-day provenance, additive Overtime child policy, and no direct Payroll write. | `tests/test_canonical_timesheet_ds3.py`, `tests/test_overtime_engine_ds4.py`, `tests/test_payroll_source_ds5.py`, and `tests/test_duty_coverage_phase7_recovery.py`: 30 PASS, 0 FAIL, 0 SKIP in 176.17s | Rate source, multiplier, cap, rest/hour/consecutive-day thresholds, no-roster treatment, auto-draft opt-in, and absence classification require Product/HR/Operations decision; no runtime/schema/data mutation performed | Codex / Product-HR-Operations decision pending |
| 2026-08-30 | Phase 0 | COMPLETE | User approved: `FULL_SHIFT_OVERTIME`; rate source payroll profile Overtime rate; exact prior `off_day`; draft-only/no auto-approval; no-roster blocker; SO origin only no-show/unpaid absence/correction, never automatic paid-Leave absence. Rest/break is manual-optional. Fallbacks are 480 maximum work minutes/day and 24 maximum consecutive work days; Client/Site may set stricter values, including 22 days. | User approval recorded; Phase 0 audit baseline retained | Actual policy authoring UI remains later phase work | User / Codex |
| 2026-08-30 | Phase 1 | COMPLETE_LOCAL | Added Overtime-owned `overtime_coverage_compensation_policies` child policy, exact parent scope validation, active effective-date overlap trigger, Site -> Client -> Tenant resolver, full-shift-only/draft-only/profile-rate constraints, optional/manual rest mode, and fallback guards (480 minutes and 24 days). No attendance, roster, timesheet, Overtime request/calculation, or payroll row is created by the foundation. | `tests/test_overtime_coverage_compensation_phase1.py`: 4 PASS, 0 FAIL, 0 SKIP in 17.69s; `tests/test_overtime_engine_ds4.py`: 6 PASS, 0 FAIL, 0 SKIP in 24.49s; `tests/test_payroll_source_ds5.py`: 4 PASS, 0 FAIL, 0 SKIP in 15.79s; docs validator, Python compile, and diff check PASS | No production policy row is created; evidence snapshot/classification waits Phase 2 | Codex / user-approved contract |
| 2026-08-30 | Phase 2 | COMPLETE_LOCAL | Added immutable Overtime-owned `overtime_coverage_extra_duty_evidence` plus a workspace action `Periksa Evidence Kompensasi` for UAT. Classification reads applied planned or reviewed emergency Duty Coverage, exact prior off-day snapshot, canonical replacement roster provenance, final/locked immutable Attendance Calculation, and active Site/Client/Tenant policy. It evaluates fallback 480 net work minutes/day and 24 consecutive completed days, records `manual_optional` rest as not enforced, and creates no Overtime request/calculation or Payroll row. Partial/early checkout and holiday Attendance are explicitly blocked for `FULL_SHIFT_OVERTIME`; an 8-hour overnight duty is classified correctly. Locked off-day emergency, Attendance correction/reclassification, and exact replay preserve lock/history/idempotency. | Phase 2 focused suite: 12 PASS, 0 FAIL, 0 SKIP; locked-off-day/correction/replay extension: 3 PASS in 22.93s; reviewed-emergency: 1 PASS in 9.35s; UAT endpoint and cross-tenant denial: 1 PASS in 9.91s; partial/holiday blocker: 2 PASS in 17.21s; overnight: 1 PASS in 9.35s; Phase 1 regression: 4 PASS in 18.05s; existing planned off-day apply + exact recovery: 2 PASS in 18.16s; docs validator, Python compile, and diff check PASS | Manual UAT explicitly skipped by user; no Overtime request/calculation amount or Payroll row is created by Phase 2 | Codex / user-approved contract |
| 2026-08-30 | Phase 3 | IN_PROGRESS_LOCAL | Added `source_type=duty_coverage_full_shift` and `coverage_evidence_id` to the existing Overtime request owner. An eligible immutable evidence row and exactly one approved/locked Timesheet entry now create one idempotent Overtime `draft`; calculation uses full `net_work_minutes`, the coverage maximum-work cap, existing parent Overtime multiplier/minimum/rounding, and payroll-profile Overtime rate snapshot. | `tests/test_overtime_coverage_compensation_phase3.py`: 2 PASS, 0 FAIL, 0 SKIP in 16.30s; `tests/test_overtime_engine_ds4.py`: 6 PASS, 0 FAIL, 0 SKIP in 25.04s; docs validator, Python compile, and diff check PASS | Submit/approve/reject/cancel/reopen/period-lock and Payroll consumer remained open at this checkpoint | Codex / user-approved contract |
| 2026-08-30 | Phase 3 | COMPLETE_LOCAL | Coverage evidence is revalidated against the active Duty Coverage case/roster, Attendance Calculation, and effective coverage policy both when creating and approving a candidate. Draft submit/approve/reject/cancel, calculation lock, Overtime period lock/reopen, and canonical Payroll consumption are verified. Only approved coverage contributes 480 minutes and the snapshotted amount exactly once; draft/rejected/cancelled/unlocked or stale evidence contributes nothing. | Phase 3 focused suite: 8 PASS, 0 FAIL, 0 SKIP in 55.62s; existing DS-4 Overtime + DS-5 Payroll regression: 10 PASS, 0 FAIL, 0 SKIP in 44.42s; Phase 1–2 coverage regression: 16 PASS, 0 FAIL, 0 SKIP in 103.61s; Python compile, docs validator, and diff check PASS | `EXTRA_DAY_RATE` remains intentionally disabled. Manual UAT remains skipped by user. Full SO A 19/20 plus SO B 21-day reconciliation remains Phase 4. | Codex / user-approved contract |
| 2026-08-31 | Phase 4 | COMPLETE_LOCAL | Fixed the canonical Timesheet-to-Payroll leave boundary so paid Leave is excluded from absence deduction and counted as a paid attendance day, while `unpaid_leave` remains deductible from its immutable Attendance/Timesheet snapshot. Added two-sided reconciliation: SO origin has 20 scheduled days, 19 present, 1 absent; replacement has 20 baseline days plus one completed coverage duty. Both Payroll schemes preserve replacement base salary and add exactly one approved Rp800.000 coverage amount. Draft authority becomes stale on reopen, relock regenerates one authority without duplication, and approved Payroll is never rewritten. | Phase 4 focused suite: 7 PASS, 0 FAIL, 0 SKIP in 46.25s; combined Attendance→Timesheet→Overtime→Payroll plus coverage Phase 1–4 regression: 59 PASS, 0 FAIL, 0 SKIP in 262.21s; final Attendance/Payroll/Phase 4 rerun: 23 PASS, 0 FAIL, 0 SKIP in 99.91s; Python compile, docs validator, and diff check PASS | Manual UAT remains skipped by user. Legacy approved Timesheets without `request_kind` retain compatibility classification; target policy/operator sign-off and UI remain Phase 5/6. | Codex / user-approved contract |
| 2026-08-31 | Phase 5 | COMPLETE_LOCAL | Added Overtime-owned policy authoring/listing, eligible/blocked evidence review, deep-link from Duty Coverage without direct candidate mutation, idempotent candidate creation, permission-aware submit/approve/reject actions, accessible confirmation dialog, period lock/reopen UX, formula/source/history reconstruction, explicit SO origin versus replacement treatment, and tenant-safe evidence CSV export. | Phase 5 API/static/UI: 5 PASS; focused Chromium: 1 PASS in 74.50s and final Phase 5 suite 3 PASS in 80.74s; combined Phase 1–5 + DS-4/DS-5/UI regression: 47 PASS, 0 FAIL, 0 SKIP in 465.34s; Python/JavaScript compile and diff check PASS. Canonical Attendance→Payroll browser rerun did not reach Overtime because the pre-existing Employee V2 partial loader never reached `networkidle`/check-in dispatch; Phase 5 Chromium independently proves its modified dialog and lifecycle. | Manual UAT remains skipped by user. No production policy was activated. Controlled migration rehearsal, target tenant policy values, operational sign-off, and rollout remain Phase 6. | Codex / user-approved contract |
| 2026-08-31 | Phase 6 | LOCAL_GATES_COMPLETE | Added release-safety proofs for CSRF/IDOR/actor scope, concurrent candidate retry, migration rerun, SQLite backup/restore/integrity/FK validation, bounded 250-row evidence listing, and reviewed-emergency browser handoff. The concurrency gate found and fixed a real read-before-create race by serializing the canonical candidate decision with `BEGIN IMMEDIATE`; the unique evidence index remains the final guard. Planned and emergency browser paths use synthetic tenant/site policy data only. | Phase 6 focused: 5 PASS in 71.73s; Phase 1–6 compensation: 39 PASS in 519.66s; Duty Coverage apply/emergency/recovery/hardening + DS-3/DS-4/DS-5: 45 PASS in 445.46s; Attendance/Payroll integration + production hardening + disposable rollout: 28 PASS in 171.83s. Performance proof: 200 returned from 250 evidence rows in <1.5s with <=5 SELECT statements. Migration scripts rerun twice, backup/restore, `integrity_check=ok`, and zero FK violations. 0 FAIL/0 SKIP in final gates. | No production/real employee/payroll data mutation occurred. Employee V2 browser chain retains a pre-existing partial-loader/network-idle flake, but canonical integration and both modified coverage browser paths are green. Product/HR/Operations/Payroll sign-off, named target/change window/backup/incident owners, and external rollout remain pending. | Codex / external owners pending |
| 2026-08-31 | Closeout UAT | ENGINEERING_COMPLETE_LOCAL | User authorized focused pytest/UAT. Phase 5–6 API and browser suites were rerun on disposable SQLite; planned and reviewed-emergency paths, mobile/reload, security scope, concurrency, migration, and recovery remained green. Final evidence and operator checklist were moved to an evidence record so this active roadmap no longer acts as the completion report. | Focused Phase 5–6 closure UAT: 8 PASS, 0 FAIL, 0 SKIP in 102.77s; [evidence](../../07-EVIDENCE/regression-reports/20260831-duty-coverage-compensation-local-closure-uat.md) | Engineering is closed locally. Operator non-production execution, multi-owner sign-off, and external rollout remain HOLD; user authorization to run tests is not production authorization. | User / Codex |
| 2026-08-31 | Business closeout boundary | CLOSED_WITH_PAYROLL_PR | User accepts the Duty Coverage work-day flow for closing: a replacement may move from 22 scheduled days to 23 actual days through one completed coverage duty. Payroll business-policy audit is intentionally deferred until Attendance is operationally final. | Existing Phase 1–6 and closure UAT evidence; no new runtime behavior claimed | Nominal formula, absence deduction, tax/allowance/rounding, final 22/23 Payroll reconciliation, and post-approval correction remain the explicit deferred Payroll PR above | User / Codex |

## 12. Prioritas Berikutnya

Prioritas: **P1 Attendance Operator UAT, kemudian Audit Payroll**.

Seluruh technical gate lokal Phase 0–6 sudah hijau. Jalankan operator UAT pada target
non-production untuk membuktikan roster penggantian, Attendance final, Timesheet
locked, serta baseline 22 menjadi 23 hari aktual dengan satu candidate Overtime.
Setelah Attendance mendapat acceptance operasional, lanjutkan deferred Payroll PR,
target policy, dan Payroll owner sign-off. External rollout policy kompensasi tetap
HOLD sampai keputusan tersebut tersedia.
