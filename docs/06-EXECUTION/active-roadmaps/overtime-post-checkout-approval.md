---
title: Overtime Approval Setelah Check-out
document_type: active-roadmap
status: PROPOSED
module: timesheet-overtime
owner: time-review
---

# Overtime Approval Setelah Check-out

## Tujuan

Menyediakan jalur pengajuan lembur aktual ketika Employee telah bekerja dan check-out sebelum Client dapat memberi persetujuan di dashboard. Approval sebelum check-out tetap berjalan tanpa bergantung pada policy baru.

## Policy Admin

Tambahkan toggle per Overtime Policy: **Izinkan approval lembur setelah check-out**, default **OFF**. OFF menolak pengajuan belakang di backend. ON membuka pengajuan eksplisit setelah check-out. Policy efektif mengikuti resolver tenant/Client/Site untuk tanggal kerja. Toggle tidak mengubah pengajuan yang sudah tercatat.

## Pemisahan dari lupa check-out

Check-out terlambat saja tidak pernah membuat klaim atau menyimpulkan adanya lembur. Employee harus secara eksplisit memilih bahwa ia menyelesaikan pekerjaan atas instruksi Client, lalu memberi alasan dan identitas/peran pemberi instruksi. Tanpa pilihan itu, checkout hanya menjadi bukti Attendance dan dapat ditangani sebagai pengecualian Attendance.

## Flow Employee

Setelah check-out yang melewati akhir roster, UI menawarkan pengajuan belakang hanya bila policy efektif ON. Jadwal, check-in, check-out, Site, dan durasi aktual dihitung backend dari Roster dan Attendance; Employee hanya mengisi alasan/instruksi. Durasi bersifat read-only dan dihitung sejak akhir shift sampai check-out (dengan dukungan overnight/timezone). Pengajuan bersifat idempotent.

## Flow Client

Client melihat inbox terpisah untuk **Lembur aktual menunggu persetujuan**. Detail menunjukkan jadwal, check-in/out, durasi aktual, alasan, dan instruksi. Client menyetujui seluruh durasi aktual atau menolak dengan alasan wajib. Tidak ada approval sebagian pada versi awal.

## Flow Admin/Superadmin

Work Time → Overtime menampilkan record dan status yang sama secara read-only untuk monitoring/rekonsiliasi, termasuk aktor/waktu keputusan, alasan penolakan, policy, dan owner berikutnya. Keputusan tetap milik Client; takeover Admin memerlukan kebijakan delegasi tersendiri.

## Lifecycle dan authority

`checkout tercatat → (pengajuan eksplisit) menunggu Client → disetujui/ditolak → pemeriksaan Overtime → Timesheet approved/locked → Overtime approved/locked → Payroll`.

Approval Client tidak sama dengan approval Payroll. Attendance tetap owner waktu aktual, Roster owner jadwal, Timesheet owner snapshot kerja, Overtime owner eligibility/calculation/approval/lock, dan Payroll hanya mengonsumsi rantai canonical ADR-005. Checkout terlambat tanpa pengajuan tidak menjadi Overtime.

## Guards dan batas awal

- Policy OFF, sumber Attendance/Roster tidak valid, koreksi Attendance terbuka, atau scope Tenant/Client/Site tidak cocok: pengajuan ditolak atau ditahan untuk rekonsiliasi.
- Pengajuan dibuat sebelum Timesheet periode disubmit; bila Timesheet sudah disubmit/locked, arahkan ke koreksi/reopen canonical, tanpa bypass.
- Approval belakang menerima seluruh durasi aktual; approval parsial ditunda.
- Policy berubah setelah pengajuan tidak menghapus atau mengubah snapshot pengajuan.
- Batas waktu pengajuan dan eskalasi saat Client tidak merespons harus disepakati sebelum rollout.

## UI policy

Toggle berada pada Overtime Policy, terpisah dari multiplier dan perhitungan. Helper text: “Checkout terlambat saja tidak membuat pengajuan lembur. Employee harus mengajukan pekerjaan tambahan secara eksplisit.” Server adalah enforcement; menyembunyikan kontrol UI bukan pengganti authorization.

## Acceptance criteria

1. Default OFF dan backend menolak pengajuan belakang.
2. ON memungkinkan Employee mengajukan setelah checkout dengan durasi berasal dari Attendance/Roster.
3. Checkout terlambat tanpa pengajuan tidak muncul sebagai klaim Overtime.
4. Client memutuskan seluruh durasi atau menolak dengan alasan.
5. Client dan Admin/Superadmin melihat keputusan dan angka aktual yang sama.
6. Payroll tidak dapat mengonsumsi klaim sebelum seluruh gate Timesheet/Overtime canonical terpenuhi.
