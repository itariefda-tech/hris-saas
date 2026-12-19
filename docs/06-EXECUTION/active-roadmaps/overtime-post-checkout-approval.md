---
title: Overtime Approval Setelah Check-out
document_type: active-roadmap
status: IN_PROGRESS
module: timesheet-overtime
owner: time-review
last_updated: 2026-12-19
---

# Overtime Approval Setelah Check-out

## Tujuan

Menyediakan jalur pengajuan lembur aktual ketika Employee telah bekerja dan check-out sebelum Client dapat memberi persetujuan di dashboard. Approval sebelum check-out (`pre_checkout`) dan pengajuan `duty` tetap berjalan tanpa bergantung pada policy baru.

## Keputusan Arsitektur & Domain Owner (ADR-005)

- **Tidak membuat tabel atau engine kalkulasi baru.** Jalur post-checkout memperluas `overtime_authorizations` yang sudah ada dengan `authorization_type = 'hours'` dan pembeda `approval_timing = 'pre_checkout' | 'post_checkout'`.
- Unique index aktif `uq_overtime_authorization_active_roster` pada `(employee_id, work_date, roster_id) WHERE status IN ('submitted', 'approved')` secara otomatis mencegah double claim antara `pre_checkout` dan `post_checkout` pada shift yang sama.
- Existing `CHECK` constraint pada `status` (`submitted`, `approved`, `rejected`, `cancelled`) dan `lifecycle_stage` (`awaiting_approval`, `awaiting_checkout`, `checkout_recorded`, `over_cap`, `no_overtime`, `claim_created`, `claim_conflict`, `policy_blocked`) dipertahankan tanpa recreate tabel.
- Ownership tetap kanonikal: Attendance owner waktu aktual, Roster owner jadwal, Timesheet owner snapshot kerja, Overtime owner policy/eligibility/calculation/approval/lock, dan Payroll hanya mengonsumsi rantai kanonikal ADR-005.

## Policy Admin

Tambahkan kolom additive pada `overtime_policies`:

| Kolom | Tipe & Default | Keterangan |
| :--- | :--- | :--- |
| `allow_post_checkout_approval` | `INTEGER NOT NULL DEFAULT 0` | Toggle utama **Izinkan approval lembur setelah check-out** (default **OFF**). |
| `post_checkout_max_days` | `INTEGER NOT NULL DEFAULT 3` | Batas hari setelah `work_date` (rentang `1..31`) untuk mengajukan lembur belakang sebelum Timesheet disubmit. |
| `post_checkout_sla_hours` | `INTEGER NOT NULL DEFAULT 48` | Ambang indikator *overdue* read-only (rentang `1..720`) untuk monitoring review Client, tanpa auto-approve. |

Ketentuan:
- OFF menolak pengajuan belakang di backend.
- ON membuka pengajuan eksplisit setelah check-out.
- Policy efektif mengikuti resolver kanonikal tenant/Client/Site untuk `work_date`.
- Perubahan toggle atau parameter tidak menghapus atau mengubah snapshot pengajuan yang sudah tercatat (`policy_id` dan `policy_version` disimpan pada `overtime_authorizations`).
- Toggle berada pada form Overtime Policy, terpisah dari multiplier, rounding, dan mode perhitungan.

Helper text UI:
> "Checkout terlambat saja tidak membuat pengajuan lembur. Employee harus mengajukan pekerjaan tambahan secara eksplisit."

## Pemisahan dari Lupa Check-out

Check-out terlambat saja tidak pernah membuat klaim atau menyimpulkan adanya lembur. Employee harus secara eksplisit mengonfirmasi (`employee_instruction_confirmed: true`) bahwa pekerjaan tambahan diselesaikan atas instruksi Client, lalu melengkapi bukti instruksi terstruktur:

- `instructed_by_name`: nama pemberi instruksi
- `instructed_by_role`: peran pemberi instruksi (mis. PIC Site / Supervisor Client / Manager Client)
- `instruction_channel`: kanal instruksi (Lisan / WhatsApp / Telepon / Email)
- `reason`: uraian pekerjaan tambahan

Tanpa pengajuan eksplisit itu, check-out hanya menjadi bukti Attendance dan dapat ditangani sebagai pengecualian Attendance.

## Flow Employee (DSBEV1)

- Setelah check-out yang melewati akhir roster, UI menawarkan pengajuan belakang hanya bila endpoint kandidat server-side (`GET /api/overtime/authorizations/post-checkout-candidates`) mengembalikan shift eligible (policy efektif `ON`).
- Jadwal, check-in, check-out, Site, dan durasi aktual (`observed_minutes`) dihitung backend dari Roster dan Attendance (`_overtime_elapsed_after_schedule`, mendukung overnight dan timezone). Nilai `requested_minutes` dari client diabaikan.
- Non-kelipatan 30 menit (mis. 47 atau 105 menit) **diizinkan** saat submit post-checkout; pembulatan dilakukan oleh engine kalkulasi Overtime, bukan dipaksa saat submit.
- Pengajuan bersifat idempotent (`Idempotency-Key`).

## Flow Client

- Client melihat inbox terpisah untuk **Lembur Aktual (Setelah Check-out)** di luar **Otorisasi Pre-checkout** dan **Duty**.
- Detail menampilkan jadwal, check-in/out, durasi aktual, badge peringatan bila melebihi `maximum_daily_minutes`, bukti instruksi terstruktur, dan alasan.
- Client menyetujui seluruh durasi aktual (`approved_minutes = actual_minutes = observed_minutes`) atau menolak dengan alasan wajib (preset cepat: *Lupa check-out*, *Tidak ada instruksi lembur*, *Durasi tidak sesuai*, atau manual). Tidak ada approval sebagian pada versi awal.
- Keputusan post-checkout hanya milik role Client (`client_admin`, `client_supervisor`) sesuai Approval Routing jika aktif.

## Flow Admin / Superadmin

- Work Time → Overtime menampilkan filter `Pre-checkout | Post-checkout | Duty` secara read-only untuk monitoring/rekonsiliasi, termasuk snapshot `policy_id`/`policy_version`, aktor/waktu keputusan, alasan penolakan, indikator SLA overdue, dan owner berikutnya.
- Takeover keputusan oleh Admin memerlukan kebijakan delegasi tersendiri.

## Lifecycle dan Authority

```text
Attendance checkout tercatat (melewati akhir roster)
  ├─ [tanpa pengajuan]                    → Bukti Attendance / Exception (bukan Overtime)
  └─ [policy ON + pengajuan eksplisit]    → overtime_authorizations (approval_timing='post_checkout', status='submitted', lifecycle_stage='awaiting_approval')
                                              ├─ [Client Reject + alasan] → status='rejected' (audit trail)
                                              └─ [Client Approve full]    → status='approved', lifecycle_stage='checkout_recorded'
                                                                              → Timesheet approved/locked
                                                                                → Materialize overtime_requests
                                                                                  → Overtime calc/approve/lock + period lock
                                                                                    → Payroll
```

## Schema Additive `overtime_authorizations`

Kolom additive via `_ensure_column` (idempotent, tanpa recreate tabel):

- `approval_timing TEXT NOT NULL DEFAULT 'pre_checkout'`
- `policy_id INTEGER`
- `policy_version TEXT`
- `instructed_by_name TEXT`
- `instructed_by_role TEXT`
- `instruction_channel TEXT`
- `instruction_confirmed_at TEXT`

## Guards Backend & Drift Protection

Saat **Submit** (`post_checkout`):
1. Policy efektif `allow_post_checkout_approval == 1` (jika OFF → tolak di backend).
2. Check-in dan check-out kanonikal valid (bukan `rejected`/`voided`/`deleted`) dan `observed_minutes > 0`.
3. `work_date` masih dalam `post_checkout_max_days` terhadap waktu lokal Site (mendukung D+1 / shift overnight).
4. Scope Tenant/Client/Site cocok antara Assignment, Roster, dan Site.
5. Tidak ada `attendance_correction_requests` berstatus terbuka/pending pada tanggal tersebut.
6. Tidak ada Timesheet periode overlapping berstatus `submitted`/`approved`/`locked` (`locked_at IS NOT NULL`); jika sudah, arahkan ke alur koreksi/reopen kanonikal.
7. Tidak ada authorization aktif (`submitted`/`approved`) pada `(employee_id, work_date, roster_id)` dan tidak ada `overtime_requests` bertipe `hours` pada tanggal tersebut.
8. `employee_instruction_confirmed` bernilai true, identitas pemberi instruksi dan alasan terisi.

Saat **Approve** (`post_checkout`):
1. Hanya `client_admin`/`client_supervisor` pada scope yang valid (perbaiki juga penerusan argumen `record` pada `_approver_can_handle` di route `POST /api/overtime/authorizations/<id>/<action>`).
2. **Evidence drift check**: hitung ulang `checkout_event_id` dan `observed_minutes` dari Attendance aktif. Jika berubah sejak submit (mis. akibat koreksi Attendance), tolak dengan `409 overtime_evidence_changed` agar Client tidak menyetujui angka yang berbeda dari yang ditampilkan.
3. Re-validasi tidak ada koreksi Attendance terbuka dan Timesheet belum disubmit/locked.
4. Perubahan toggle `allow_post_checkout_approval` menjadi OFF setelah submit tidak membatalkan pengajuan yang sudah tercatat.

Guard `overtime_authorization_already_checked_out` dan `overtime_authorization_checkout_already_recorded` **tetap aktif ketat untuk `pre_checkout`**.

## Keputusan Default v1 (Siap Disepakati / Diubah Operator)

1. **Durasi di bawah `minimum_eligible_minutes`**: ditolak sejak submit agar inbox Client tidak terisi klaim yang pasti tidak eligible saat kalkulasi.
2. **Durasi melebihi `maximum_daily_minutes`**: tetap boleh diajukan dan disetujui penuh dengan badge peringatan; pembatasan akhir tetap ditegakkan secara kanonikal oleh `overtime_calculations`.
3. **Batas waktu pengajuan (`post_checkout_max_days`)**: default `3` hari (dan selalu tertutup lebih awal bila Timesheet periode sudah disubmit).
4. **Kasus `over_cap` pre-checkout**: tetap diblok pada v1 (1 authorization aktif per roster); *top-up* dicatat sebagai opsi v2.
5. **Client tidak merespons**: indikator *overdue SLA* read-only (`post_checkout_sla_hours`, default `48` jam) + notifikasi, tanpa auto-approve.

## Rencana Implementasi Bertahap

- **Phase 1 — Schema & Policy API/UI** *(status: verified locally — 2026-12-19)*
  - Kolom additive `overtime_policies` (`allow_post_checkout_approval`, `post_checkout_max_days`, `post_checkout_sla_hours`) dan `overtime_authorizations` (`approval_timing`, `policy_id`, `policy_version`, `instructed_by_name`, `instructed_by_role`, `instruction_channel`, `instruction_confirmed_at`).
  - Validasi dan persistensi pada `_create_overtime_policy` serta `PUT/PATCH /api/overtime/policies/<id>`.
  - Toggle terpisah, helper text, dan ringkasan status pada form serta daftar Overtime Policy di Work Time.
- **Phase 2 — Backend Core & Guards** *(status: verified locally — 2026-12-19)*
  - Endpoint `GET /api/overtime/authorizations/post-checkout-candidates`.
  - Cabang `approval_timing='post_checkout'` pada create/transition/materialize dengan seluruh guards, drift check, dan perbaikan argumen `record` pada `_approver_can_handle`.
- **Phase 3 — UI Employee (DSBEV1), Client Dashboard & Admin Read-only** *(status: verified locally — 2026-12-19)*
  - Form pengajuan eksplisit read-only durasi + prompt setelah checkout di DSBEV1.
  - Inbox terpisah **Lembur Aktual (Setelah Check-out)** + preset alasan tolak di Client Dashboard.
  - Filter `approval_timing` + indikator SLA/blocker read-only di Work Time → Overtime.
- **Phase 4 — Verification & Docs** *(status: verified locally — 2026-12-19)*
  - Regression test lengkap (policy OFF/ON, overnight/timezone, koreksi terbuka, timesheet locked, drift checkout, idempotency, Client vs Admin parity, Payroll gate ADR-005).
  - Pembaruan status pada `docs/05-MODULES/timesheet-overtime.md`.

## Acceptance Criteria

1. Default OFF dan backend menolak pengajuan belakang.
2. ON memungkinkan Employee mengajukan setelah check-out dengan durasi berasal dari Attendance/Roster (termasuk non-kelipatan 30 menit dan D+1/overnight).
3. Check-out terlambat tanpa pengajuan eksplisit tidak muncul sebagai klaim Overtime.
4. Client memutuskan seluruh durasi atau menolak dengan alasan; drift check menolak approve bila bukti checkout berubah.
5. Client dan Admin/Superadmin melihat keputusan, policy snapshot, dan angka aktual yang sama.
6. Payroll tidak dapat mengonsumsi klaim sebelum seluruh gate Timesheet/Overtime kanonikal terpenuhi.
