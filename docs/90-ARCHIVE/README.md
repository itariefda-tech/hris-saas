---
title: Documentation Archive
document_type: archive
status: ARCHIVED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

# Documentation Archive

Everything under `docs/90-ARCHIVE/` is historical only.

- It must not be used as implementation authority.
- It may contain obsolete schema, routes, ownership, status, assumptions, prompts, or rejected designs.
- Read it only when tracing history or investigating why a decision changed.
- Current authority starts at `docs/00-CURRENT_STATE.md`, then `docs/03-MODULE_STATUS.md`, the relevant canonical module document, and accepted ADR.

Historical implementation prompts are tools of past execution, not specifications. Completion records outside this archive remain evidence only.

## Payroll documentation cleanup 2026-09-27

Owner meminta penghapusan Markdown Payroll yang terbukti usang berdasarkan isi dan
implementasi, bukan tanggal update. Baseline Git:
`de1952b2eaf748a9232efe11cb9e30bf0bef5e1f`. Inventaris tracked Markdown pada baseline:
**15 nama file mengandung payroll**, sedangkan **268 file menyebut payroll** di isi;
angka kedua mencakup modul/dependency lain dan bukan daftar target penghapusan.
Lima file berikut dihapus; tersisa **10 file bernama payroll** (1 canonical, 1 ADR,
1 roadmap aktif, 5 evidence, 2 reference). Evidence audit/Batch 1–3 dipertahankan.

| Path yang dihapus, relatif terhadap direktori arsip ini | Klasifikasi dan dasar isi | Acuan pengganti |
|---|---|---|
| `legacy-documentation/upgrade_payroll.md` | LEGACY: rencana extract engine/profile yang sudah tersedia; manual overtime/estimasi pajak bukan kontrak GMI production. | [Payroll](../05-MODULES/payroll.md), [GMI roadmap](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md) |
| `legacy-documentation/roadmap_audit_attendance_payroll.md` | STALE: attendance summary/assignment working days dan scope client lama bukan official authority saat ini. | [ADR-005](../04-DECISIONS/ADR-005-attendance-payroll-authority.md), [Attendance](../05-MODULES/attendance.md) |
| `legacy-documentation/attendance-payroll/CANONICAL_ATTENDANCE_PAYROLL_CONTRACT.md` | DUPLICATE/SUPERSEDED: kontrak DS-9 sudah dimiliki ADR-005 serta canonical Attendance/Payroll; bukan authority kedua. | [ADR-005](../04-DECISIONS/ADR-005-attendance-payroll-authority.md), [Payroll](../05-MODULES/payroll.md) |
| `completed-roadmaps/shift/TODO-shift-workmode-payroll.md` | SUPERSEDED: checklist Payroll V2, Work Plan Review dan Assignment fallback telah digantikan chain canonical. | [Payroll](../05-MODULES/payroll.md), [Shift/Work Mode](../05-MODULES/shift-work-mode.md) |
| `completed-roadmaps/workforce-saas-core/79-shift-workmode-payroll-roadmap.md` | SUPERSEDED: roadmap dengan Assignment fallback dan cutover V2 tidak berlaku sebagai instruksi baru. | [Shift/Work Mode](../05-MODULES/shift-work-mode.md), [ADR-005](../04-DECISIONS/ADR-005-attendance-payroll-authority.md) |

Cross-check read-only: `app.py::_canonical_payroll_authority` mewajibkan cutoff,
Timesheet approved/locked dan Overtime period lock; `PayrollFinanceService` serta
cutoff tenant existing masih ada. `services/payroll_readiness.py` dan
`services/payroll_matrix.py` menyatakan DIAGNOSTIC_ONLY/can_calculate_real_gmi=false;
component catalogue tetap PROPOSED dan compensation default-off. Test source DS5
mendukung kontrak authority tersebut; tidak ada klaim test aplikasi dijalankan ulang
untuk perubahan dokumentasi ini.

Referensi nama/path lama di inventaris audit, arsip dan metadata `supersedes`
dipertahankan sebagai provenance historis, bukan tautan navigasi aktif. Isi file yang
dihapus tetap dapat dibaca dari baseline Git dengan `git show <baseline>:<path>`.
Gunakan [panduan dokumen Payroll](../05-MODULES/payroll.md#panduan-membaca-dokumen-payroll)
untuk navigasi current; jangan meneruskan resume prompt dalam arsip.

Verification dokumentasi: validator scoped pada file yang berubah **0 violation**;
**56 tautan lokal** beserta anchor target diperiksa tanpa kegagalan;
`git diff --check` lulus. Validator global tetap melaporkan **14 violation existing**
metadata/duplicate authority di luar Payroll, sama dengan baseline sebelum edit.
Tidak ada code, schema, data operasional, atau deployment yang diubah.
