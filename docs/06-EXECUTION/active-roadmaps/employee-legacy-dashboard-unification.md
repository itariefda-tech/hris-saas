---
title: Employee Legacy Dashboard Unification Checklist
document_type: active
status: DRAFT
module: employee
owner: employee
created_at: 2026-09-13
---

# Employee Legacy Dashboard Unification Checklist

## Scope Lock (Wajib)

- [ ] Perubahan hanya untuk dashboard employee lama (`/dashboard/pegawai`)
- [ ] Tidak mengubah behavior, route, payload, template, atau JS dashboard employee v2 (`/dashboard/pegawai-enterprise`)
- [ ] Tidak melakukan refactor lintas modul di luar kebutuhan koneksi legacy ke logic canonical yang sudah ada
- [ ] Tidak mengubah business rule Attendance -> Timesheet/Overtime -> Payroll

## Objective

- [ ] Dua entry point employee tetap aktif (legacy + v2)
- [ ] Legacy memakai jalur logic/backend yang sama dengan jalur canonical saat ini
- [ ] Perbedaan legacy vs v2 hanya pada UI/UX dan struktur tampilan
- [ ] Value domain (status, angka, capability, hasil aksi) konsisten antar dashboard untuk user yang sama

## Guardrail Teknis

- [ ] Dilarang edit file v2 berikut kecuali ada persetujuan eksplisit:
- [ ] `templates/dashboard/employee_v2.html`
- [ ] `templates/dashboard/employee_v2_page.html`
- [ ] `templates/dashboard/employee_v2_attendance_group.html`
- [ ] `templates/dashboard/employee_v2_personal_group.html`
- [ ] `templates/dashboard/employee_v2_patrol_group.html`
- [ ] `templates/dashboard/employee_v2_guardtur_group.html`
- [ ] `static/js/employee_v2.js`
- [ ] `static/js/employee_v2_pages.js`

## Phase 0 - Baseline & Freeze

- [ ] Capture baseline endpoint yang dipakai legacy:
- [ ] `static/js/dashboard_employee_mobile.js`
- [ ] Capture baseline route legacy:
- [ ] `app.py` route `/dashboard/pegawai`
- [ ] Catat endpoint/action yang dipakai legacy untuk Attendance, Leave, Patrol, Chat, Incident, Announcement
- [ ] Definisikan daftar area yang dikecualikan (v2 surfaces)

## Phase 1 - Read Model Unification (Legacy Only)

- [ ] Tambahkan satu endpoint state agregat khusus consumer legacy (tanpa ubah kontrak v2)
- [ ] Endpoint state legacy menarik data dari service/canonical source yang sama dengan domain saat ini
- [ ] Legacy UI bootstrap read state dari endpoint agregat ini
- [ ] Hindari duplikasi kalkulasi business state di JS legacy

## Phase 2 - Action Path Alignment (Legacy Only)

- [ ] Attendance action legacy tetap endpoint existing tetapi logic writer dipastikan satu jalur canonical
- [ ] Leave action legacy tetap endpoint existing tetapi logic writer dipastikan satu jalur canonical
- [ ] Patrol action legacy tetap endpoint existing tetapi logic writer dipastikan satu jalur canonical
- [ ] Chat/Incident/Announcement action legacy tetap endpoint existing dengan service path yang sama
- [ ] Tambahkan adapter tipis bila diperlukan, tanpa ubah API v2

## Phase 3 - Capability & Policy Parity (Legacy Only)

- [ ] Capability di legacy mengikuti sumber policy/addon yang sama (guard_tour, patrol_ops, payroll, communication)
- [ ] Legacy hide/disable surface mengikuti state capability canonical
- [ ] Validasi tenant isolation dan scope site/client tetap fail-closed

## Phase 4 - Verification

- [ ] Tambahkan test parity read: legacy vs v2 value domain harus sama untuk user yang sama
- [ ] Tambahkan test parity action: aksi dari legacy harus tercermin identik saat dibaca dari v2
- [ ] Pastikan test existing v2 tetap hijau tanpa modifikasi test expectation v2
- [ ] Jalankan regression test terarah untuk area employee, attendance, leave, patrol, communication

## Deliverables

- [ ] Dokumen mapping endpoint legacy -> canonical logic owner
- [ ] Endpoint state agregat untuk legacy (read path)
- [ ] Adapter/action alignment pada legacy path
- [ ] Test parity minimal untuk read dan action
- [ ] Catatan risiko/residual gap

## Done Criteria

- [ ] Dashboard employee lama tetap tampil dengan UI lama
- [ ] Dashboard employee v2 tidak berubah
- [ ] Nilai domain utama konsisten antar legacy dan v2
- [ ] Tidak ada regression pada chain canonical Employee -> Assignment -> Roster -> Attendance -> Timesheet/Overtime -> Payroll
- [ ] Dokumentasi canonical/module diperbarui bila implementasi selesai
