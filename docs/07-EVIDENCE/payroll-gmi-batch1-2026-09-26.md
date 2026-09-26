---
title: Real GMI Payroll Batch 1 Local Evidence
document_type: evidence
status: HISTORICAL
module: payroll
owner: payroll
last_verified: 2026-09-26
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - payroll_engine.py
  - templates/dashboard/admin_payroll.html
  - tests/test_payroll_batch1_safety.py
  - tests/test_payroll_batch1_browser.py
---

# Real GMI Payroll — Batch 1

Baseline `eb11c6c`; pengguna mengizinkan Batch 1 setelah Git synchronization/promotion.
Scope A safety implementation + B source matrix + C compensation design checkpoint.
[Roadmap aktif](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md) menyimpan checklist;
[foundation audit](payroll-enterprise-review-2026-09-26.md) tetap historical baseline.

## Implementation dan trace

- **F01:** `_require_payroll_route_guard` menutup legacy Admin bypass tanpa tenant
  pada API Payroll. Generate/profile/latest input memeriksa tenant Employee yang
  ter-resolve sebelum read/write. Detail/update/approval memeriksa Employee ID
  record terhadap tenant aktor; Client/Site scope tetap diperiksa. Snapshot Site
  yang berbeda tidak memperoleh akses dari current Employee movement.
  Daftar memakai `employees.tenant_id` secara exact dan Client/Site record Payroll,
  termasuk Site label; OR terhadap current placement/assignment bukan tenant authority.
  Historical row tanpa snapshot lokasi tidak ditampilkan pada Client/Site filter;
  tenant Admin masih dapat memeriksanya melalui tenant-scoped list/detail.
  Platform Owner mengikuti existing explicit owner authorization, bukan role bypass baru.
- **F02:** GET memakai `view_payroll`; Generate/Save Profile/Adjustment memakai
  `manage_payroll`; approval memakai existing `approve_requests`. Tidak ada permission
  OR dengan view untuk write. Tombol dan input UI mengikuti action permission;
  approved record tidak dapat diedit. Role grants tidak diubah otomatis: akun approver
  harus memiliki permission Approvals yang sesuai melalui owner role-management existing.
- **F03:** `run_payroll_engine` menyimpan minimum Employee identity/display,
  authoritative attendance summary dan engine configuration ke server-owned
  `breakdown.calculation_inputs`. Adjustment total menjalankan seluruh engine atas
  snapshot itu, termasuk tax/BPJS/THR/OT/net; payload tidak dapat mengganti snapshot.
  `BEGIN IMMEDIATE`, status draft dan source-lock/version validation menjaga transaksi.
  `total_gaji`, allowance/deduction JSON, tax/BPJS/THR/OT JSON dan breakdown diperbarui
  bersama. Tidak ada upsert recurring profile dari period adjustment.
- **F06:** API `/api/payroll/my` dan personal web payload memakai
  `_get_published_payroll_for_user`: persisted Employee/account relation melalui
  `_employee_for_user`, exact tenant dan Employee ID; approved + approved_at +
  official canonical source. Tidak ada email fallback untuk self payslip. Ini sama
  dengan publication facts mobile; mobile implementation tidak diubah.
- **Retired compatibility:** Work Plan Review writer memang telah retired. Endpoint
  tetap menolak, sekarang dengan HTTP 409 untuk actor authorized, bukan unhandled
  ValueError/500; tombol legacy dinonaktifkan. Writer tidak dihidupkan kembali.

## Perilaku yang perlu diketahui operator

1. Draft lama tanpa calculation input snapshot masih dapat dibaca. Adjustment
   ditolak dengan `payroll_input_snapshot_required_regenerate_draft`; regenerate
   draft menggunakan flow canonical setelah operator memeriksa konfigurasi. Tidak
   ada bulk backfill atau asumsi bahwa master kini sama dengan master historical.
2. Approved Payroll tetap immutable. Correction enterprise tetap fase K, bukan
   membuka approved record atau mengubah angka historical.
3. Input adjustment adalah replacement total periode sesuai field existing,
   bukan edit masing-masing komponen recurring. Snapshot trace menandainya sebagai
   `period_total_override`; permanent profile changes tetap pada Save Profile.
4. Formula engine existing dipertahankan. Perbaikan ini mengatasi consistency,
   bukan implementasi TER/statutory GMI atau sertifikasi nominal produksi.
5. Pemisahan role berarti `manage_payroll` sendiri tidak memberikan approve.
   Provisioning/role policy produksi tidak dimutasi pada batch ini.

## B dan C — hasil serta batas

Source Authority Matrix mencakup 16 sumber/surface beserta current owner/writer,
identity, provenance, consumer dan unresolved gate. Salary/Compensation mutable,
tax Finance versus Payroll, membership versus BPJS calculation config, dan deduction
ledger tidak dianggap sudah resolved hanya karena kolom tersedia.

Compensation contract mencakup salary/component version, effective interval,
future/mid-period change, reason/approver, history, ambiguous/gap resolution,
immutable source snapshot serta scenario validation. Employee exception vs Position
vs Site vs Rate Card **belum ditentukan**. POL-02/E masih prerequisite. Run grain
dan earning/tax/pay-date separation merupakan proposal untuk POL-01/11, bukan schema.

Status B/C: design/inventory checkpoint tersedia; full phase exit belum terpenuhi.
Tidak ada compensation table, migration, source writer baru, atau default business
rule GMI. Formula Gate tetap BLOCKED.

## Verification

Initial focused safety run: **9 PASS, 0 FAIL, 0 SKIP** (121.24 detik), sebelum
final UI/retired-endpoint refinements. Disposable canonical time fixtures, bukan
real Employee/payroll/database atau workbook mutation.

Targeted regression: **23 PASS, 2 FAIL, 0 SKIP, 17 deselected** (482.97 detik).
Kedua failures adalah positive-path fixture Admin tanpa tenant pada profile/save dan
client-filter tests. Guard baru secara benar memberi 403. Fixture diperbaiki dengan
`tenant_id=TEST_TENANT_ID`, tanpa mengubah assertion atau melemahkan guard.

Rerun affected profile/filter plus permission/browser: **4 PASS, 0 FAIL, 0 SKIP**
(190.03 detik). Rerun ini juga memverifikasi unscoped Admin 403 dan retired bulk
Work Plan Review 409 dengan permission yang sah.

Final historical-scope/list/browser regression: **5 PASS, 0 FAIL, 0 SKIP**
(110.16 detik). Guard daftar diperketat setelah ditemukan OR terhadap current
Employee/Assignment location; test memindahkan current Site secara sintetis dan
memastikan Payroll historical tidak bocor lintas tenant/Site. Browser Save → reload
→ Approve → reload serta client/site filters dan persisted snapshot/list parity PASS.

Gabungan cakupan **26 kasus unik**, bukan penjumlahan rerun sebagai kasus baru.
Tidak ada unresolved failure atau skipped mandatory case pada scope ini. Phase A
COMPLETE LOCALLY; B/C checkpoint parsial, full policy/authority exit tetap terbuka.

Python syntax/AST dan scoped roadmap documentation validator PASS pada checkpoint.
Tidak ada migration untuk diuji; tests menginisialisasi schema existing di disposable
SQLite. Live production, real payroll reconciliation dan manual owner UAT belum
dijalankan. Tidak ada push/promote/deploy dalam scope batch implementasi ini.
