---
title: Attendance
document_type: canonical
status: ACTIVE
module: attendance
owner: attendance
last_verified: 2026-09-14
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/legacy-documentation/attendance-payroll/ATTENDANCE_ARCHITECTURE.md
  - docs/90-ARCHIVE/superseded-audits/attendance-payroll/ATTENDANCE_CORE_ENTERPRISE_ALIGNMENT_AUDIT_2026-08-02.md
code_references:
  - app.py
  - tests/test_attendance_payroll_playwright_e2e.py
  - tests/test_attendance_auto_checkout.py
---

# Attendance

Attendance owns proof/readiness, check-in/out and breaks, immutable `attendance_events`, derived `attendance_calculations`, policies/devices, correction/manual-request history, auto-checkout processing, and audit evidence.

Daily schedule/work-mode context is consumed from the Shift & Work Mode owner. Approved leave/corrections affect eligibility or calculation through their own workflow. The legacy `attendance` table may remain for compatibility but is not Payroll authority.

Employee legacy self-service consumes the shared break readiness and event-based
Break Management contract through `/api/employee/legacy-state`. Break In/Out posts
to `/api/attendance/break-start` and `/api/attendance/break-end`, using the existing
proof, validation, canonical event writer and server-owned business date. Its
Remote/Client Visit context inputs follow readiness requirements and submit the
same task/client/work context fields accepted by the existing check-in/out and
break writers. UI visibility does not replace policy, tenant or lifecycle guards.
The shared break readiness guard rejects a second pair after a completed daily
Break In/Out, matching the existing compatibility table's unique daily action
constraint. Supporting multiple pairs requires a separate persistence decision;
this UI alignment does not change that constraint or the canonical event schema.

Untuk aksi Attendance live tanpa `date` eksplisit, business date dihitung dari timezone Site pada Assignment aktif. Fallback `Asia/Jakarta` hanya dipakai untuk mencari Assignment awal, sehingga host UTC tidak memilih roster hari sebelumnya. Request historical/read-only dengan tanggal eksplisit tetap memakai tanggal tersebut.

Attendance Live Report memakai satu filter ringkas berlabel Project, mengikuti pola
Roster Harian. Nilai filter tetap `site_id`/`sites.id`; Project hanya label UI untuk
lokasi operasional canonical yang sama. Daftar kartu Site lama tidak lagi menjadi
entrypoint filter agar ruang vertikal tetap tersedia untuk report.

Saat Project dipilih tanpa rentang tanggal eksplisit, Attendance Report default ke
`Live Presensi`: hanya Employee yang sudah check-in dan belum check-out pada business
date Site yang tampil. Pilihan `Laporan rentang` atau URL yang sudah membawa rentang
tanggal mempertahankan laporan historis tanpa filter live.

Software status is `FUNCTIONAL — MANUAL DEVICE UAT PENDING`: Roster readiness, immutable events, calculations, Leave effects, and downstream Timesheet/Payroll integration are certified. Physical GPS/camera/QR behavior, deployment scheduler registration, and target-environment operations require separate evidence.

Assignment Phase E membuat resolver context Employee-first. Login User hanya dapat
masuk melalui exact dated Assignment account link; email tidak dapat membentuk
Employee identity. Work Plan kemudian membaca `employee_rosters` melalui
`employee_id`. Account tetap prerequisite aksi Attendance, sedangkan Employee legal
dan PKWT tidak bergantung pada User. Schedule authority tetap roster-only sesuai
ADR-004 dan output canonical tetap `attendance_events -> attendance_calculations`.

Local two-session browser evidence on 2026-08-30 proves a GPS check-in from Employee
V2 persists the exact tenant, Employee, and Assignment IDs, then raises the
tenant-scoped Admin Overview `Pegawai hadir` count after hard refresh. This is local
disposable proof; physical-device and target operator evidence remain required.

Untuk tenant yang telah menyelesaikan publication cutover, Work Plan hanya ready
jika Roster locked tercakup `roster_publications` berstatus `PUBLISHED` dan checksum
item masih cocok. Roster tanpa bukti publication menghasilkan
`roster_not_published`; perubahan setelah publication menghasilkan
`roster_publication_drift`. Gate default compatibility/off agar tenant lama tidak
mendadak kehilangan akses Attendance sebelum backfill terkontrol selesai.

Work Plan resolution provenance membawa `publication_id`, `publication_key`, waktu
publication, dan checksum Roster. Canonical Attendance writer menyalin key tersebut
ke `attendance_events.roster_publication_key` serta tetap menyimpan full Work Plan
snapshot. Dengan demikian setiap event dapat ditelusuri ke Work Schedule resmi
tanpa menjadikan publication table sebagai schedule authority baru.

P2 menambahkan verifier read-only untuk membandingkan event nyata pada tenant/site/
tanggal dengan publication aktif. Verifier tidak membuat Attendance sintetis dan
membedakan `WAITING_ATTENDANCE`, `EVIDENCE_RECORDED`, `PROVENANCE_MISMATCH`, serta
`PUBLICATION_MISSING`. Drift monitor terjadwal membuat notifikasi in-app idempotent
untuk operator jadwal; prosedur revisi dan sign-off tetap menggunakan owner Roster
dan Attendance masing-masing.

Dashboard Finalisasi mengagregasi expected/evidenced/gap sebagai employee-day kerja
per site. Off-day dikecualikan. `WAITING_ATTENDANCE` tetap informasi operasional yang
harus dibaca sesuai waktu shift, sedangkan provenance mismatch menjadi alert dan
tidak diperbaiki dengan event sintetis.

Target online memiliki satu publication aktif dengan 960 item Roster, sementara
`attendance_events` masih kosong. Verifier untuk hari kerja publication menghasilkan
`WAITING_ATTENDANCE` dengan nol mismatch; kondisi ini adalah bukti pre-check-in,
bukan bukti physical-device Attendance.
