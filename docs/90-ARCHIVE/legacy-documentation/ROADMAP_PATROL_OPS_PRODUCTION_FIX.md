---
title: "ROADMAP PATROL OPS PRODUCTION FIX"
document_type: archive
status: ARCHIVED
superseded_by: docs/05-MODULES/patrol-ops.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# ROADMAP PATROL OPS PRODUCTION FIX

Dokumen ini adalah roadmap post-audit hardening khusus **Patroli Operasional / Patrol Ops**. Scope hanya alur operational submit dari dashboard pegawai: aktivitas patroli, gate log, incident, dan handover.

Tidak termasuk scope:

- Attendance.
- Payroll.
- Leave.
- Communication/chat.
- Guard tour di luar Patrol Ops operational flow.

---

# PHASE 1 — CRITICAL BOOTSTRAP ISOLATION

## 🎯 Objective

Pastikan `initPatrolOps()` tidak gagal dipasang hanya karena modul dashboard lain error. Tombol submit Patroli Ops harus punya bootstrap independent dan error init harus terlihat oleh user lapangan.

## 🔥 Root Problem

`initPatrolOps()` dipanggil di akhir satu blok `DOMContentLoaded` bersama banyak initializer lain. Jika initializer sebelum Patrol Ops throw exception, event listener Patrol Ops tidak pernah terpasang dan tombol `Kirim Aktivitas` terlihat normal tetapi klik diam.

## 📂 Target Files

- `static/js/dashboard_employee_mobile.js`

## 🛠 Actions

- [x] Buat helper `safeInit()`.
- [x] Panggil `initPatrolOps()` paling awal di `DOMContentLoaded`.
- [x] Tampilkan alert user jika Patrol Ops gagal init.
- [x] Jangan hanya `console.error`.
- [x] Pastikan init modul lain tidak menjadi blocker untuk Patrol Ops.

## 🧪 Validation

- [x] `node --check static/js/dashboard_employee_mobile.js`.
- [x] Audit urutan `DOMContentLoaded`: Patrol Ops dipanggil sebelum modul lain.
- [x] Audit failure path: jika `initPatrolOps()` gagal, `#patrolOpsAlert` berisi pesan error.

## ✅ Expected Outcome

Tombol submit Patroli Ops tetap bind walaupun modul lain bermasalah. Jika Patrol Ops sendiri gagal init, user melihat alert eksplisit.

---

# PHASE 2 — EVENT LISTENER HARDENING

## 🎯 Objective

Pastikan listener submit/click Patroli Ops stabil, tidak double bind, dan aman bila module re-init.

## 🔥 Root Problem

Listener form dan tombol sudah ada, tetapi belum ada guard eksplisit untuk mencegah double bind jika `initPatrolOps()` dipanggil ulang.

## 📂 Target Files

- `static/js/dashboard_employee_mobile.js`

## 🛠 Actions

- [x] Tambahkan `patrolOpsBound` guard.
- [x] Pastikan listener tidak dipasang dua kali.
- [x] Pastikan submit handler tetap satu jalur.
- [x] Audit click + submit fallback di mobile.

## 🧪 Validation

- [x] Re-run init dua kali tidak menambah submit ganda.
- [x] Klik tombol hanya memicu satu request.
- [x] Empty submit tetap memunculkan satu alert.

## ✅ Expected Outcome

Tidak ada duplicate listener, race click, atau submit ganda dari lifecycle/re-init.

---

# PHASE 3 — SUBMIT RELIABILITY

## 🎯 Objective

Hilangkan silent failure pada flow submit dan pastikan loading state selalu selesai.

## 🔥 Root Problem

Submit async dapat gagal di validasi, kompres foto, fetch, atau response handling. Semua jalur gagal harus punya alert dan tombol harus re-enable.

## 📂 Target Files

- `static/js/dashboard_employee_mobile.js`

## 🛠 Actions

- [x] Review seluruh return path submit.
- [x] Pastikan semua async path memakai `try/catch/finally`.
- [x] Pastikan tombol re-enable saat gagal.
- [x] Pastikan alert error jelas untuk user lapangan.

## 🧪 Validation

- [x] Submit kosong menampilkan alert.
- [x] Fetch gagal menampilkan alert.
- [x] Exception submit tidak membuat tombol stuck disabled.

## ✅ Expected Outcome

User selalu tahu status submit: validasi gagal, sedang kirim, sukses, atau gagal.

---

# PHASE 4 — IDEMPOTENCY & RETRY SAFETY

## 🎯 Objective

Retry aman dari duplicate palsu dan reconnect tidak membingungkan user.

## 🔥 Root Problem

Retry otomatis memakai payload yang sama tanpa `client_request_id`. Jika request pertama tersimpan tetapi response putus, retry dapat terlihat sebagai duplicate.

## 📂 Target Files

- `static/js/dashboard_employee_mobile.js`
- `app.py`

## 🛠 Actions

- [x] Tambahkan `client_request_id` di payload submit.
- [x] Simpan idempotency key di draft sampai sukses.
- [x] Backend mengenali request yang sama.
- [x] Backend mengembalikan event existing untuk request id yang sama.

## 🧪 Validation

- [x] Retry request yang sama tidak membuat duplicate event.
- [x] Response putus lalu retry tetap menghasilkan status sukses/known.
- [x] Double tap tetap aman.

## ✅ Expected Outcome

Retry tidak menyebabkan false duplicate dan user tidak diminta mengirim ulang berkali-kali untuk event yang sebenarnya sudah tersimpan.

---

# PHASE 5 — PHOTO PIPELINE HARDENING

## 🎯 Objective

Kompres/upload foto tidak boleh membekukan submit.

## 🔥 Root Problem

Kompres foto memakai FileReader/Image/canvas tanpa timeout. Di mobile, file besar/format tertentu bisa membuat proses terasa berhenti.

## 📂 Target Files

- `static/js/dashboard_employee_mobile.js`
- `app.py`

## 🛠 Actions

- [x] Tambahkan timeout kompres foto.
- [x] Fallback upload original jika kompres gagal/lambat.
- [x] Tambahkan progress feedback.
- [x] Backend return JSON jelas untuk upload invalid/terlalu besar.

## 🧪 Validation

- [x] Foto besar tetap lanjut submit.
- [x] Format image gagal decode tetap fallback.
- [x] Upload invalid menampilkan alert user.

## ✅ Expected Outcome

Foto tidak lagi menjadi blocker diam-diam untuk submit lapangan.

---

# PHASE 6 — TIMELINE STATE RELIABILITY

## 🎯 Objective

Timeline tidak stuck dan refresh failure tidak membuat user mengira submit gagal.

## 🔥 Root Problem

Loading timeline belum sepenuhnya memakai `finally` dan gagal refresh setelah submit sukses dapat membuat state UI tidak sinkron.

## 📂 Target Files

- `static/js/dashboard_employee_mobile.js`

## 🛠 Actions

- [x] Bungkus timeline loading dengan `try/finally`.
- [x] Tampilkan alert jika refresh timeline gagal setelah submit sukses.
- [x] Pastikan `patrolOpsLoading` selalu reset.

## 🧪 Validation

- [x] Timeline gagal fetch tidak stuck.
- [x] Submit sukses tapi refresh gagal tetap memberi info yang benar.

## ✅ Expected Outcome

User mendapat konfirmasi submit, dan kegagalan refresh timeline tidak disalahartikan sebagai gagal submit.

---

# PHASE 7 — FINAL UX HARDENING

## 🎯 Objective

Perjelas feedback operasional untuk user lapangan.

## 🔥 Root Problem

User lapangan butuh pesan singkat yang operasional, bukan pesan teknis/generik.

## 📂 Target Files

- `templates/dashboard/employee.html`
- `static/js/dashboard_employee_mobile.js`
- `static/css/employee_mobile.css`

## 🛠 Actions

- [x] Review wording alert.
- [x] Bedakan validasi kosong, koneksi, upload, dan sukses.
- [x] Pastikan loading clarity terlihat.
- [x] Pastikan success clarity menyebut data tersimpan.

## 🧪 Validation

- [x] User tahu harus isi apa saat kosong.
- [x] User tahu kapan sedang mengirim.
- [x] User tahu kapan data berhasil tersimpan.

## ✅ Expected Outcome

Submit Patroli Ops terasa jelas, dapat dipercaya, dan siap dipakai dalam kondisi lapangan.

---

# Progress

## Active Phase

- Semua phase production hardening selesai.

## Completed

- Phase 1 — Critical Bootstrap Isolation.
- Phase 2 — Event Listener Hardening.
- Phase 3 — Submit Reliability.
- Phase 4 — Idempotency & Retry Safety.
- Phase 5 — Photo Pipeline Hardening.
- Phase 6 — Timeline State Reliability.
- Phase 7 — Final UX Hardening.

## Pending

- Tidak ada phase pending.
