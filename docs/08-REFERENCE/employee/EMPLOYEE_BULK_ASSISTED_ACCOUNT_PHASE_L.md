---
title: Employee Bulk Assisted Account Phase L Evidence
document_type: evidence
status: ACTIVE
module: employee
concern: employee-bulk-assisted-account
owner: employee-platform
last_verified: 2026-08-25
verified_against_commit: worktree
supersedes: []
code_references:
  - services/account_onboarding.py
  - migrations/20260825_employee_account_onboarding_phase_l.sql
  - app.py
  - templates/account_onboarding.html
  - static/js/account_onboarding.js
  - tests/test_employee_account_phase_l.py
  - tests/test_employee_account_phase_k.py
---

# Employee Bulk Assisted Account — Phase L

Status: **COMPLETE LOCAL — Phase M and deployment HOLD**

## Outcome

Phase L membuka credential assisted account hanya ke onboarding Platform/Auth yang
dibatasi server-side:

- login `SETUP_PENDING` dengan credential aktif menuju `/account/setup`;
- allowlist hanya mencakup page/status/photo/password onboarding, static/uploaded asset,
  dan logout; route HTML lain redirect dan API operasional mengembalikan HTTP 423;
- first landing mobile/desktop menawarkan camera selfie dan upload JPEG/PNG/WebP;
- backend memverifikasi isi gambar, MIME, ukuran maksimum 10MB, dan resolusi 64–8000 px;
- photo source `camera|upload` dan event referensi dicatat tanpa photo bytes, password,
  biometric template, atau klaim biometric verification;
- forced password change memerlukan current temporary credential, password baru minimal
  delapan karakter, konfirmasi sama, dan nilai berbeda;
- completion mengonsumsi credential aktif, mengubah provisioning `SETUP_PENDING` menjadi
  `READY` memakai compare-and-set, mencabut seluruh sesi aktif, membersihkan Flask
  session, menerbitkan CSRF baru, dan membuat session record baru;
- logout mencabut session record aktif sebelum cookie session dibersihkan.

Halaman onboarding standalone tidak memuat dashboard script atau polling operasional.
UI menyatakan eksplisit bahwa foto adalah reference profile, bukan biometric verification
dan bukan Attendance proof.

## Security and lifecycle boundary

Credential expired, corrupt/foreign tenant identity, inactive/deleted Employee, disabled
User, atau inconsistent `READY` state ditolak dan sesi dicabut. Login assisted terbaru
mencabut sesi onboarding sebelumnya sehingga stale concurrent browser gagal pada request
berikutnya. Password reset tidak melompati gate: provisioning tetap `SETUP_PENDING`, foto
tetap wajib, dan password onboarding endpoint masih memerlukan current password lalu
mengganti ke nilai berbeda. Reissue mencabut session/credential lama, menaikkan credential
version, mempertahankan foto referensi yang sudah valid, dan tetap mewajibkan completion.

Provisioning/onboarding tidak mengaktifkan Employee dan tidak membuat atau mengubah
Assignment, PKWT, Attendance, Timesheet, Overtime, atau Payroll. Employee identity/lifecycle
tetap dimiliki Employee; session/credential/onboarding gate dimiliki Platform/Auth.

## Persistence and recovery

Migration additive dan repeatable menambah `employee_account_onboarding_events` dengan
event `PHOTO_RECORDED`, `PASSWORD_CHANGED`, dan `ONBOARDING_COMPLETED`. Payload hanya
menyimpan metadata aman (`reference_photo`, `biometric_verified=false`, credential
consumption, source), bukan password/hash/photo bytes/template biometrik.

Migration direhearse dua kali pada SQLite disposable dengan foreign-key check bersih.
Upload test memakai private temporary root. Tidak ada migration non-disposable,
external account mutation, deployment, production data, atau infrastructure change.

## Verification

Final targeted unique test set:

```text
Phase K–L service/API/database/security/Chromium: 15 PASS
Auth/session/Employee dashboard downstream:       5 PASS
Total:                                            20 PASS, 0 FAIL, 0 SKIP
```

Coverage yang terbukti:

- migration repeatable/additive dan schema tanpa sensitive payload columns;
- login handoff, server allowlist, direct HTML redirect, operational API 423;
- missing/spoofed image, invalid source, current password, mismatch, dan ordering denial;
- upload persistence, safe source/event payload, reference-versus-biometric distinction;
- atomic credential consumption, `READY` transition, password hash, session/CSRF
  regeneration, old-session revocation, post-completion dashboard, dan logout revocation;
- concurrent login latest-session behavior, reset tetap pending, tenant mismatch,
  disabled User, expiry regression, cross-tenant service denial, dan reissue preservation;
- Chromium viewport 390px tanpa horizontal overflow, upload fallback, forced password,
  navigation ke dashboard, dan zero page error;
- Phase K one-time credential/atomicity/reissue/Directory regression serta existing
  Platform Owner login, Employee standard/enterprise dashboard, dan session security.

## Subsequent closeout

Phase M technical closeout kemudian selesai lokal pada 2026-08-26 dengan 83 PASS,
0 FAIL, dan 0 SKIP. Full dependency/downstream regression, disposable migration/
backup/restore, password-log scan, reload/race/rollback, dan non-side-effect proof
tercatat pada [Phase M evidence](EMPLOYEE_BULK_ASSISTED_ACCOUNT_PHASE_M.md). Controlled
target UAT, deployment, atau mutation eksternal tetap membutuhkan target-native recovery
evidence dan explicit approval.
