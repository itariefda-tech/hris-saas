---
title: Duty Coverage Compensation Local Closure and Operator UAT Pack
document_type: evidence
status: ACTIVE
module: timesheet-overtime
concern: duty-coverage-compensation
environment: disposable-local-sqlite
verified_at: 2026-08-31
verified_against_commit: worktree
canonical_references:
  - ../../05-MODULES/timesheet-overtime.md
  - ../../05-MODULES/payroll.md
  - ../../04-DECISIONS/ADR-004-roster-daily-schedule-authority.md
  - ../../04-DECISIONS/ADR-005-attendance-payroll-authority.md
code_references:
  - ../../../app.py
  - ../../../services/duty_coverage.py
  - ../../../tests/test_overtime_coverage_compensation_phase5.py
  - ../../../tests/test_overtime_coverage_compensation_phase6.py
  - ../../../migrations/20260830_overtime_coverage_compensation_phase1.sql
  - ../../../migrations/20260830_overtime_coverage_compensation_phase2.sql
  - ../../../migrations/20260830_overtime_coverage_compensation_phase3.sql
---

# Duty Coverage Compensation Local Closure and Operator UAT Pack

Dokumen ini adalah evidence penutupan engineering lokal dan paket UAT operator. Ia
bukan bukti staging/production acceptance, bukan izin deployment, dan tidak memberi
otorisasi untuk menggunakan data Employee/Attendance/Payroll nyata.

## 1. Hasil engineering

Scope Phase 0–6 terbukti secara lokal:

```text
Duty Coverage case dan canonical replacement roster
-> final/locked Attendance Calculation
-> approved/locked Timesheet
-> immutable extra-duty evidence
-> satu idempotent Overtime draft
-> explicit approval dan locked Overtime period
-> canonical Payroll authority
```

Reconciliation utama membuktikan SO asal 19/20 dan SO pengganti 21 hari dengan base
salary normal plus tepat satu kompensasi. Paid Leave tidak dikonversi menjadi absent;
`unpaid_leave` tetap deductible. Duty Coverage tidak menulis Overtime atau Payroll
secara langsung.

## 2. Focused UAT terotorisasi

Pengguna memberi izin pada 2026-08-31 untuk menjalankan UAT pytest dan verifikasi
lokal terkait. Command:

```text
.venv/bin/python -m pytest -q \
  tests/test_overtime_coverage_compensation_phase5.py \
  tests/test_overtime_coverage_compensation_phase6.py
```

Hasil: **8 PASS, 0 FAIL, 0 SKIP dalam 102,77 detik**.

Coverage UAT tersebut meliputi:

- policy/evidence/candidate API dengan tenant scope;
- planned replacement browser lifecycle;
- reviewed-emergency handoff ke owner Overtime;
- create, submit, approve, formula, source, dan audit history;
- deep-link, focus, keyboard Escape, ARIA dialog, hard reload, dan viewport mobile;
- cross-tenant UI serta CSV export denial/isolation;
- CSRF/IDOR/actor scope fail closed;
- concurrent retry menghasilkan satu request dan satu calculation;
- migration rerun, backup/restore, integrity/FK check;
- bounded 250-row evidence listing.

## 3. Regression evidence

| Gate | PASS | FAIL | SKIP | Durasi |
| --- | ---: | ---: | ---: | ---: |
| Phase 6 focused | 5 | 0 | 0 | 71,73 detik |
| Phase 1–6 compensation | 39 | 0 | 0 | 519,66 detik |
| Duty Coverage + DS-3/DS-4/DS-5 | 45 | 0 | 0 | 445,46 detik |
| Attendance/Payroll + hardening + disposable rollout | 28 | 0 | 0 | 171,83 detik |
| Focused closure UAT Phase 5–6 | 8 | 0 | 0 | 102,77 detik |

Jumlah di atas tidak dijumlahkan sebagai unique test count karena beberapa gate
sengaja overlap sebagai regression rerun.

## 4. Operator UAT checklist

Gunakan data sintetis pada non-production target. Operator dan owner menulis nama,
tanggal, environment, evidence ID, dan catatan pada hasil eksekusi terpisah.

- [ ] Planned case menunjukkan SO asal dan SO pengganti secara berbeda.
- [ ] Reviewed-emergency case hanya eligible setelah reviewer berbeda menyetujui.
- [ ] Evidence menampilkan case, tanggal, shift, prior exact `off_day`, dan policy.
- [ ] Formula eligible minutes × rate snapshot × multiplier dapat dijelaskan.
- [ ] Blocker missing punch, partial shift, stale source, dan safety limit dipahami.
- [ ] Actor di luar scope tidak melihat atau memutuskan request.
- [ ] Reject mewajibkan alasan; reopen/lock menampilkan konsekuensi dan next owner.
- [ ] CSV evidence cocok dengan record UI dan tidak bocor lintas tenant.
- [ ] Payroll owner merekonsiliasi SO asal 19/20 dan pengganti 21 + satu amount.
- [ ] Kill switch, backup, rollback criteria, dan incident contact dipahami.

## 5. Residual gap dan boundary

- Employee V2 end-to-end browser lama masih memiliki partial-loader/network-idle
  flake sebelum mencapai Overtime. Canonical integration dan kedua coverage browser
  path yang dimodifikasi tetap hijau.
- Concurrent serialization menggunakan SQLite `BEGIN IMMEDIATE`. Jika target runtime
  berubah database engine, locking rehearsal harus dilakukan untuk engine tersebut.
- `rest_enforcement_mode=manual_optional` tidak menghitung minimum rest otomatis.
- `rest_enforcement_mode=enforced` belum menjadi target policy operasional pertama.
- `EXTRA_DAY_RATE` sengaja ditunda dan memerlukan contract freeze baru.
- UAT Attendance boleh membuktikan baseline 22 scheduled day menjadi 23 actual work
  day, tetapi nominal final, klasifikasi potongan SO asal, pajak/tunjangan/rounding,
  dan correction cycle tetap PR audit Payroll setelah Attendance final.
- Tidak ada production policy, Employee, Attendance, Overtime, atau Payroll nyata
  yang dibuat atau diubah selama verifikasi.

## 6. Sign-off dan rollout

| Gate | Status | Evidence/owner yang dibutuhkan |
| --- | --- | --- |
| Engineering local verification | COMPLETE | Test evidence pada dokumen ini |
| User authorization untuk focused local UAT | RECORDED | Instruksi pengguna 2026-08-31 |
| Operator UAT non-production | PENDING | Checklist Section 4 dengan evidence ID |
| Product/HR/Operations/Payroll sign-off | PENDING | Nama, role, tanggal, keputusan |
| External rollout | HOLD | Target scope, change window, backup dan incident owner |

Engineering dapat dianggap closed locally. External acceptance dan rollout tetap
menjadi gate operasional terpisah dan tidak boleh diinfer dari PASS lokal.
