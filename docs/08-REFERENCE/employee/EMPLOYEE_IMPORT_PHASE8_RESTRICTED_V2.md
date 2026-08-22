---
title: Employee Import Phase 8 Restricted Template v2
document_type: security-evidence
status: HISTORICAL
module: employee
last_verified: 2026-08-15
---

# Employee Import Phase 8 — Restricted Template v2

## Security decision

Restricted sheets memerlukan baseline permission import ditambah matrix canonical
`EMPLOYEE_RESTRICTED_PERMISSIONS`. `owner` dan `hr_superadmin` mengikuti bypass
canonical; role tenant lain memerlukan grant eksplisit. Tidak ada permission atau
default role baru.

Template download resmi naik ke v2 dan menambah `Bank_Accounts`. Parser tetap menerima
signed v1 untuk file yang sudah diunduh. Karena runtime belum memiliki master bank,
v2 mewajibkan `bank_name_fallback`; `bank_code` menjadi blocker, tidak membuat master,
dan menyimpan `bank_id=NULL`. Perubahan menuju master bank memerlukan contract/policy
baru, bukan fallback diam-diam.

## Data contract

- Bank selalu `unverified`, maksimal satu primary, tanpa document ID.
- Payroll Finance hanya profil non-transaksional dan selalu `unverified`; template
  tidak memiliki salary/base pay, payroll transaction, atau activation fields.
- Legal selalu `pending_verification`, tanpa document ID.
- KTP, NPWP, BPJS Kesehatan, dan BPJS TK hanya diinput melalui Legal Compliance.
  Service melakukan compatibility mirror ke Personal/Payroll profile sesudah nilai
  canonical lolos validation.
- Preview hanya menampilkan Employee core yang sudah dimask; issue/error/result/audit
  tidak membawa account atau document number mentah.

## Verification

- Targeted Phase 8 + Payroll/Legal owner: 10 passed, 0 failed, 0 skipped, 54.11s.
- Import Phase 1–8: 107 passed, 0 failed, 0 skipped, 216.27s.
- Full combined Employee import/core/PKWT: 156 passed, 0 failed, 0 skipped,
  395.16s.
- Syntax compile dan diff checks lulus; tidak ada migration Phase 8.

## Batas

Tidak ada master bank, sehingga `bank_code` belum diterima. Phase ini tidak mencakup
Add On/Medical, browser UI penuh, Payroll calculation/run, verification workflow,
atau document upload.
