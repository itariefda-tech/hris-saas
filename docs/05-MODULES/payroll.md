---
title: Payroll
document_type: canonical
status: ACTIVE
module: payroll
owner: payroll
last_verified: 2026-09-09
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/legacy-documentation/attendance-payroll/CANONICAL_ATTENDANCE_PAYROLL_CONTRACT.md
  - docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md
code_references:
  - app.py
  - payroll_engine.py
  - tests/test_payroll_source_ds5.py
  - tests/test_attendance_payroll_playwright_e2e.py
---

# Payroll

Payroll owns payroll records, employee payroll profiles as calculation inputs, generation/review/cutoff behavior, and exports. Its official time authority is approved/locked Timesheet plus approved Overtime/locked period derived from canonical Attendance calculations.

`official_calculation_source` is `approved_timesheet_and_overtime`. Legacy attendance rows, raw events alone, or employee payroll-profile placeholders cannot authorize final calculation.

Software status is `FUNCTIONAL — MANUAL OPERATOR/POLICY UAT PENDING`: representative normal, Leave, and Overtime cycles use only approved/locked canonical upstream authority. Production cutover, target-policy approval, and operational rollback evidence remain separate.

## Active GMI execution concern

Active execution untuk enterprise GMI berada pada
[Real GMI Payroll Roadmap](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md),
berdasarkan [foundation audit 2026-09-26](../07-EVIDENCE/payroll-enterprise-review-2026-09-26.md).
Roadmap belum diimplementasikan (0/15 fase); authority/policy resolution diperlukan
sebelum formula freeze. Temuan safety/integrity audit tetap terbuka. Roadmap tidak
mengubah kontrak runtime atau menyatakan Payroll GMI siap produksi.

## Mobile payslip publication contract

For the accelerated Android A9 scope, a Payroll record is published to its owning
Employee only when all of these existing facts are true: `status = approved`,
`approved_at` is present, and `official_calculation_source =
approved_timesheet_and_overtime`. This definition adds no Payroll calculation or state
transition. Drafts, legacy-source records, and records belonging to another Employee or
tenant are unavailable. The Mobile API returns a sanitized in-app projection through an
opaque reference, audits detail access, and does not provide a public-storage download.

Assignment Phase E meneruskan exact Employee ID yang sudah dipilih ke resolver
authority Payroll. Final authority lookup tetap menggunakan approved/locked
Timesheet milik `employee_id` tersebut dan locked Overtime period; email hanya input
profil/pay-cycle compatibility, bukan penghubung Assignment atau sumber perhitungan.

Duty Coverage Compensation Phase 4 selesai lokal. Timesheet snapshot sekarang
membedakan paid Leave dan `unpaid_leave` melalui `request_kind`: paid Leave tidak
menjadi absence deduction dan dihitung sebagai paid attendance day, sedangkan unpaid
Leave tetap deductible. Rekonsiliasi dua skema membuktikan SO asal 19/20 dan SO
pengganti tetap memperoleh base salary normal plus satu approved coverage Overtime.
Payload Payroll tidak dapat mengganti rate atau amount canonical; reopen membuat
authority draft stale, relock menghasilkan authority version baru, dan Payroll yang
sudah approved tidak ditulis ulang.

Phase 5 tidak mengubah authority atau formula Payroll. Overtime workspace kini
menampilkan source dan formula amount coverage dari calculation snapshot, membedakan
SO asal dengan SO pengganti, serta menyediakan history dan export evidence
tenant-safe. Payroll tetap hanya mengonsumsi approved Overtime dalam period locked;
operator tidak dapat mengubah rate atau amount melalui UI coverage.

Phase 6 local regression kembali membuktikan chain Attendance → Timesheet →
Overtime → Payroll, dua skema reconciliation, approved-record immutability, stale
reopen, locked period, retry tanpa duplicate amount, backup/restore, dan recovery.
Seluruh data uji disposable/sintetis; belum ada policy target atau Payroll nyata yang
diubah. Production cutover tetap memerlukan owner dan sign-off terpisah.

Audit bisnis Payroll untuk Duty Coverage secara eksplisit ditunda sampai Attendance
berjalan, stabil, dan final. Penundaan ini tidak memblokir UAT roster/Attendance yang
membuktikan employee dengan baseline 22 scheduled day dapat memiliki 23 actual work
day setelah satu completed coverage duty. Sebelum Payroll cutover, owner Payroll
masih harus membekukan pilihan `FULL_SHIFT_OVERTIME` versus exact daily salary,
klasifikasi sakit/izin/no-show dan potongannya, rate/multiplier/rounding/pajak/
tunjangan, pencegahan double counting, serta correction cycle setelah Payroll draft
atau approved. Daftar PR authoritative berada pada
[Duty Coverage Compensation Roadmap](../06-EXECUTION/active-roadmaps/duty-coverage-compensation.md#deferred-pr--audit-dan-keputusan-payroll).
