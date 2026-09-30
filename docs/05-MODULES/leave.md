---
title: Leave
document_type: canonical
status: ACTIVE
module: leave
owner: leave
last_verified: 2026-09-30
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - tests/test_leave_policy_toggle.py
  - tests/test_attendance_bulk.py
  - tests/test_attendance_bulk_browser.py
---

# Leave

Leave owns tenant-scoped policies, employee requests, validation, approval/rejection state, and the approved-leave effect consumed by Attendance. Request creation does not itself block attendance; only the approved canonical state does.

Sebelum cutover, konfigurasi Leave Policy berada pada Work Rules → Policies →
Izin & cuti. Setelah cutover tenant, Employee Capability menjadi authority fasilitas
dan jenis izin yang tersedia; regulasi serta lifecycle tetap dimiliki Leave.
URL lama dengan `policy_child_tab=leave-policy` mengarah ke Employee Capability
untuk HR Superadmin setelah cutover, atau ke Shift selama pembekuan sebelum cutover.
Saklar `LEGACY_EMPLOYEE_POLICY_WRITES_ENABLED=0`
membekukan endpoint simpan Leave Policy dengan HTTP 409 tanpa menghapus data atau
mematikan pengajuan/approval Leave. Edit yang tidak dibekukan tetap memverifikasi
tenant dan scope record asal serta scope tujuan. Lihat
[kontrak pembekuan UAT](employee.md#reversible-policies--leave-policy-uat-freeze).

Setelah cutover, resolver Leave membaca jenis izin langsung dari Employee Capability,
termasuk scope dan tanggal efektif. Pilihan pada dashboard V2/legacy serta validasi
pengajuan memakai keputusan yang sama. Writer Leave Policy lama ditutup permanen
bagi tenant tersebut; mengaktifkan saklar UAT tidak membuka writer kembali.
Konfigurasi sebelum cutover/histori disimpan dalam `employee_capability_leave_rules`.
Migrasi penyimpanan menyalin seluruh `leave_policies`, termasuk tenant yang belum
cutover fasilitas. Semua pembaca/penulis aplikasi menggunakan tabel baru. Tabel lama
dibekukan sebagai salinan recovery sampai pemeriksaan `prepare-drop` lulus; penghapusan
fisiknya tidak dijalankan otomatis. Lihat
[runbook migrasi penyimpanan](../08-REFERENCE/employee-capability-storage-migration.md).

`leave.request` adalah parent availability untuk seluruh pengajuan Leave. Ketika
parent OFF, semua capability jenis Leave (`leave.annual`, `leave.sick`,
`leave.permission`, `leave.special`, dan `leave.unpaid`) diproyeksikan OFF walaupun
preferensi tiap jenis tetap disimpan untuk dipulihkan saat parent ON. Builder membuat
toggle jenis tersebut abu-abu dan tidak dapat diedit; bootstrap Android menyatakan
fasilitas Leave disabled sehingga shortcut, tab, dan form pengajuan juga abu-abu serta
tidak dapat diklik. Kontrak ini hanya menutup **pengajuan baru Employee**. Status dan
approval request Leave yang sudah ada tetap dimiliki domain Leave dan tidak diubah atau
ditinggalkan tanpa jalur approval.

Software status is `FUNCTIONAL`: request lifecycle, source-owned approval, Attendance effect, and paid/unpaid Payroll outcomes passed focused certification. Operational rollout remains separate from functional status.

Pengajuan sakit beberapa hari sudah memakai satu `leave_requests` dengan
`date_from`–`date_to`, termasuk tanggal lampau. Contoh rawat inap 10 hari yang baru
diajukan setelah keluar rumah sakit tidak memerlukan sepuluh request harian.
`POST /api/leave/request` menerima alasan dan lampiran gambar/PDF maksimal 2 MB,
memeriksa jenis izin pada Leave Policy, overlap, serta Assignment awal dan batas
akhir Assignment. Lampiran tetap mengikuti kontrak Leave existing (opsional).

Tab **Izin sakit** pada `/dashboard/employee/attendance-bulk` adalah entrypoint UI
tambahan ke endpoint Leave yang sama. Request, status approval, dan dampak
Attendance tetap dimiliki Leave. UI menampilkan tanggal sakit sebenarnya, alasan
keterlambatan, lampiran, serta status keputusan aktual setelah reload.
Perubahan ini tidak menambah batas backdate, mengubah kuota/paid-unpaid, atau
memperluas rentang izin lintas Assignment.

Untuk pegawai yang tetap hadir namun gagal check-in karena ponsel rusak, gunakan
[presensi susulan beberapa hari](attendance.md#pengajuan-presensi-susulan-beberapa-hari).
Jangan memakai izin sakit untuk menyatakan hari tersebut sebagai hadir.

Mobile Employee request/history uses dedicated bearer adapters in
`services/mobile_employee.py`. Submission shares `_submit_employee_leave` validation
with the web flow; `_create_leave_request` retains domain ownership and commits the
mobile idempotency receipt through its optional transaction callback. Mobile lists
are exact Employee/User scoped with tenant verification; approval remains unchanged.

Android dashboard labels use canonical `request_kind`: `annual_leave` (Cuti),
`permission` (Izin), `sick_leave` (Sakit), and `special_leave` (Izin Khusus).
`leave_type=izin` is shared storage classification, not a sufficient UI label.
The active form persists its attempted body and UUID in account-scoped encrypted
storage before sending. Uncertain outcomes retain the exact body for retry after
screen recreation; definitive rejection allows editing a new request. This is
online request recovery, not permission to accept leave offline. Partial history
failures are displayed and do not masquerade as empty history.
