---
title: "Roadmap Employee V2: 1 Group 1 DOM"
document_type: archive
status: ARCHIVED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Roadmap Employee V2: 1 Group 1 DOM

Target rombak Employee V2 adalah model hybrid: setiap group besar punya satu shell DOM sendiri, lalu child/sub page di dalam group berpindah instan tanpa fetch halaman baru. Pindah antar group tetap boleh memakai route normal agar initial load tidak terlalu berat.

## Prinsip Target

- Satu group = satu DOM shell:
  - Attendance: Masuk/Pulang, Selfie Validation, Data Record Selfie, Perizinan, Report.
  - Patrol Ops: Emergency, Gate Log, Handover, Incident, Evidence.
  - Guard Tour: Mission Control, Map, Scanner, Report, Setup.
  - Personal/HRD: Profile Archive, Documents, HR Service, Payroll, Settings.
- Transisi child di dalam group harus memakai show/hide panel, translate track, atau class active. Tidak fetch halaman baru.
- URL tetap ikut berubah dengan `history.pushState` agar back/forward dan refresh masih masuk ke child yang benar.
- Modul berat wajib lazy-init saat panel aktif: kamera, GPS, QR/NFC, map, route selector, upload, report loader.
- Fallback awal boleh tetap route full page jika panel belum dimigrasi.

## Phase 1 - Fondasi Shell Group

Tujuan phase ini adalah menyiapkan struktur tanpa membongkar semua fitur sekaligus.

Scope:
- Buat shell per group:
  - `employee_v2_attendance_group.html`
  - `employee_v2_patrol_group.html`
  - `employee_v2_guardtur_group.html`
  - `employee_v2_personal_group.html`
- Setiap shell berisi wrapper group, menu child, dan slot panel child.
- Tambahkan data attribute standar:
  - `data-v2-group-root`
  - `data-v2-group`
  - `data-v2-panel`
  - `data-v2-panel-key`
  - `data-v2-panel-link`
- Buat JS baru atau refactor `employee_v2_navigation.js` menjadi group navigator:
  - intercept click child dalam group.
  - aktifkan panel tanpa fetch.
  - update URL via `history.pushState`.
  - handle `popstate`.
- Backend route child tetap ada, tetapi render shell group yang sama dengan panel aktif sesuai route.
- Pertahankan partial swap lama sebagai fallback sementara untuk child yang belum dimigrasi.

Exit criteria:
- Attendance group sudah bisa pindah antar child tanpa fetch.
- Refresh langsung ke `/attendance/permission` membuka Attendance shell dengan panel Perizinan aktif.
- Bottom nav antar group tetap normal.
- Tidak ada fetch page saat klik child dalam group yang sudah dimigrasi.

Risiko:
- Selector yang sebelumnya unik per halaman bisa bentrok karena beberapa panel ada di DOM bersamaan.
- Init JS lama bisa jalan untuk panel yang belum aktif.
- CSS per child bisa saling mempengaruhi karena sekarang hidup bersama dalam satu shell.

Status implementasi awal:
- Selesai untuk group Attendance sebagai pilot 1 group = 1 DOM.
- Route Attendance berikut sekarang render shell group yang sama:
  - `/dashboard/pegawai-enterprise/attendance`
  - `/dashboard/pegawai-enterprise/attendance/check`
  - `/dashboard/pegawai-enterprise/attendance/selfie`
  - `/dashboard/pegawai-enterprise/attendance/selfie-data-record`
  - `/dashboard/pegawai-enterprise/attendance/permission`
  - `/dashboard/pegawai-enterprise/attendance/report`
  - `/dashboard/pegawai-enterprise/selfie`
- Shell baru: `templates/dashboard/employee_v2_attendance_group.html`.
- Navigator panel baru: `static/js/employee_v2_group_shell.js`.
- Backend helper baru menyusun panel Attendance dari template lama agar fitur existing tidak langsung dibongkar besar-besaran.
- Panel Attendance yang sudah berada dalam satu DOM:
  - `attendance_check`
  - `attendance_selfie`
  - `attendance_selfie_bank`
  - `attendance_permission`
  - `attendance_report`
- Klik child menu Attendance sekarang ditangani group shell dan tidak memakai fetch HTML page.
- Prefetch lama juga di-skip saat berada di group shell, supaya hover/touch target child Attendance tidak memanaskan partial HTML yang sudah tidak diperlukan.
- Swipe dari navigator lama diarahkan ke group shell jika target panel sudah ada di DOM.
- Partial swap lama masih dipertahankan untuk group lain dan fallback.

Verifikasi implementasi awal:
- `python -m py_compile app.py`
- `node --check static/js/employee_v2_group_shell.js`
- `node --check static/js/employee_v2_navigation.js`
- `npm run check:employee-v2`
- `python -m pytest tests/test_employee_dashboard_v2.py::test_employee_v2_attendance_group_shell_renders_child_panels_in_one_dom tests/test_employee_dashboard_v2.py::test_employee_v2_partial_endpoint_returns_main_fragment -q`

Catatan risiko pasca implementasi awal:
- JS module lama masih berbasis `document.querySelector` global. Ini cukup untuk fondasi Phase 1, tetapi perlu dirapikan di Phase 2 agar init benar-benar scoped ke panel aktif.
- Hidden panel sudah ada di DOM, sehingga duplicate selector dan event binding harus diaudit saat migrasi modul.
- Guard Tour belum disentuh dalam Phase 1 pilot ini.
- Full test Employee V2 masih memiliki failure lama di skenario Guard Tour map selector saat add-on patrol tidak aktif; failure tersebut tidak berasal dari shell Attendance.

## Phase 2 - Migrasi Modul & Lazy Init

Tujuan phase ini adalah memastikan semua fitur penting tetap jalan ketika beberapa child berada dalam satu DOM.

Scope:
- Pecah init modul berdasarkan panel aktif:
  - Attendance action hanya init di panel `attendance_check`.
  - Camera/selfie hanya init di panel `attendance_selfie` atau `selfie`.
  - Leave/permission hanya init di panel `attendance_permission`.
  - Report loader hanya init di panel `attendance_report`.
  - Patrol Ops form/timeline hanya init di panel aktif masing-masing.
  - Guard Tour map/scanner/setup hanya init saat panel aktif.
  - Personal upload/HR/payroll/settings hanya init saat panel aktif.
- Tambahkan event lifecycle:
  - `employeev2:group-panel-before-hide`
  - `employeev2:group-panel-after-show`
  - `employeev2:group-panel-cleanup`
- Pastikan cleanup media berjalan saat panel ditinggalkan:
  - stop camera stream.
  - stop QR scan.
  - clear interval/timer.
  - abort fetch aktif bila perlu.
- Simpan state ringan per group:
  - active panel.
  - selected route Guard Tour.
  - last attendance readiness.
  - pending form draft bila sudah ada.
- Audit CSS:
  - panel hidden tidak boleh tetap mempengaruhi layout.
  - hidden panel memakai `hidden`, `display: none`, atau class yang benar.
  - active panel tidak menyebabkan scroll lompat.

Exit criteria:
- Semua group utama bisa transisi child tanpa reload/fetch page.
- Kamera, QR, map, dan form tidak aktif bersamaan di background.
- Back/forward browser berpindah panel dengan benar.
- Tidak ada duplicate event handler setelah pindah panel berkali-kali.

Risiko:
- Modul lama yang memakai `document.querySelector` global bisa mengambil element dari panel hidden.
- Event listener bisa dobel jika init tidak idempotent.
- Payload awal group bisa terlalu besar jika semua data child dimuat sekaligus.

Status implementasi awal:
- Selesai untuk fondasi scoped init pada Attendance group shell.
- `employee_v2_pages.js` sekarang memakai hook `window.EmployeeV2GroupShell?.qs/qsa` sebelum fallback ke selector global.
- `employee_v2_group_shell.js` menyediakan scoped selector:
  - cari element di panel aktif lebih dulu.
  - cari element shared di group root setelahnya.
  - abaikan element yang berada di panel hidden.
- Event lifecycle panel ditambahkan/dipakai:
  - `employeev2:group-panel-before-hide`
  - `employeev2:group-panel-cleanup`
  - `employeev2:group-panel-after-show`
- Saat panel aktif berubah:
  - media cleanup tetap dipicu via `employeev2:before-swap`.
  - payload aktif diganti dari `window.__EMPLOYEE_V2_GROUP_PAYLOADS__`.
  - `EmployeeV2Pages.init()` dijalankan ulang untuk panel aktif.
  - URL, title, body class, hero title, dan active child menu ikut diperbarui.

Verifikasi implementasi awal:
- `node --check static/js/employee_v2_pages.js`
- `node --check static/js/employee_v2_group_shell.js`
- `npm run check:employee-v2`
- `python -m pytest tests/test_employee_dashboard_v2.py::test_employee_v2_group_shell_scopes_page_module_selectors tests/test_employee_dashboard_v2.py::test_employee_v2_attendance_group_shell_renders_child_panels_in_one_dom -q`

Catatan risiko pasca implementasi awal:
- Ini belum memecah semua handler per fitur menjadi modul lazy murni; Phase 2 saat ini baru mengunci selector agar panel hidden tidak diambil oleh init global.
- Beberapa handler internal masih memakai `form.querySelector`, tetapi itu aman selama form berasal dari scoped `qs/qsa`.
- Group Patrol Ops, Guard Tour, dan Personal belum dimigrasi ke shell 1 DOM, sehingga scoped selector terutama aktif untuk pilot Attendance.

## Phase 3 - Hardening, Performance, dan Cutover

Tujuan phase ini adalah menjadikan 1 group 1 DOM sebagai jalur utama Employee V2.

Scope:
- Optimasi payload:
  - data ringan dirender awal.
  - data berat tetap lazy fetch API, bukan fetch halaman HTML.
  - cache API per panel dengan TTL pendek.
- Hapus dependency swap HTML antar child group yang sudah selesai.
- Rapikan route:
  - semua child route mengarah ke shell group.
  - canonical active panel ditentukan dari path.
  - invalid path redirect ke default child group.
- Tambahkan guardrail:
  - test route child membuka shell group dan active panel benar.
  - test tidak ada `fetchPage` untuk child internal group.
  - test panel hidden tidak init modul berat.
  - test browser back/forward event.
- Uji performa:
  - initial load group.
  - waktu pindah child.
  - memory setelah pindah panel 20-30 kali.
  - kamera/QR/map cleanup.
- Setelah stabil, hapus fallback partial swap untuk child internal group.

Exit criteria:
- Semua group memakai 1 DOM per group sebagai default.
- Transisi child terasa instan tanpa gap.
- Refresh, direct URL, dan back/forward tetap benar.
- Tidak ada regresi utama pada attendance, permission, patrol ops, guard tour, dan personal.
- Partial HTML swap hanya tersisa untuk fallback antar group atau dihapus jika tidak lagi dipakai.

Risiko:
- Initial render tiap group naik dibanding halaman child tunggal.
- Test lama yang mengasumsikan satu route = satu template child perlu disesuaikan.
- Perlu beberapa siklus deploy untuk menemukan edge case perangkat mobile nyata.

Status implementasi awal:
- Selesai untuk hardening/cutover pilot Attendance.
- Semua route child Attendance membuka shell group yang sama dan menentukan active panel dari path.
- `employee_v2_navigation.js` memastikan child internal group shell tidak masuk jalur `fetchPage` partial HTML.
- Prefetch partial HTML juga di-skip saat berada dalam group shell dan target masih same-group.
- `employee_v2_group_shell.js` sekarang memasang initial `history.replaceState` untuk panel aktif.
- `popstate` dalam group shell mencoba aktivasi panel dari URL; jika URL bukan panel group, fallback reload normal.
- Payload panel Attendance di `window.__EMPLOYEE_V2_GROUP_PAYLOADS__` dibuat compact:
  - `profile`
  - `assignment`
  - `attendance`
  - `capabilities`
- Payload berat seperti `guard_setup_requests`, operasi month, dan data group lain tidak ikut diduplikasi ke setiap panel Attendance.

Verifikasi implementasi awal:
- `python -m py_compile app.py`
- `node --check static/js/employee_v2_group_shell.js`
- `npm run check:employee-v2`
- `python -m pytest tests/test_employee_dashboard_v2.py::test_employee_v2_phase3_attendance_cutover_avoids_partial_html_swap tests/test_employee_dashboard_v2.py::test_employee_v2_group_shell_scopes_page_module_selectors tests/test_employee_dashboard_v2.py::test_employee_v2_attendance_group_shell_renders_child_panels_in_one_dom -q`
- `python -m pytest tests/test_employee_dashboard_v2.py::test_employee_v2_partial_endpoint_returns_main_fragment tests/test_employee_dashboard_v2.py::test_employee_v2_final_hardening_assets_and_guardrails -q`

Catatan risiko pasca implementasi awal:
- Cutover penuh baru berlaku untuk group Attendance.
- Partial HTML swap masih tetap dipakai untuk group Patrol Ops, Guard Tour, dan Personal sampai group tersebut dimigrasi.
- Guardrail browser back/forward masih berupa static/code-level dan route render test; belum ada Playwright runtime test untuk klik/back nyata.
- Full suite Employee V2 sebelumnya masih memiliki failure lama pada Guard Tour map selector ketika add-on patrol tidak aktif; tidak berasal dari cutover Attendance.

## Urutan Eksekusi yang Disarankan

1. Mulai dari Attendance karena paling sering dipakai dan struktur child-nya jelas.
2. Lanjut Personal karena relatif lebih aman, banyak konten data/arsip dan sedikit media realtime.
3. Lanjut Patrol Ops.
4. Terakhir Guard Tour karena paling sensitif: route selector, scanner, map, setup, dan state patrol saling terkait.

## Urutan Sisa Pekerjaan yang Disiplin

Prinsip urutan:
- Selesaikan satu group sampai route, panel, init, payload, dan test dasarnya stabil sebelum pindah group berikutnya.
- Jangan migrasi Guard Tour sebelum Personal dan Patrol Ops stabil.
- Partial HTML swap boleh tetap ada untuk group yang belum dimigrasi.
- Setiap group harus punya catatan hasil dan risiko sebelum lanjut.

### Batch 0 - Stabilkan Pilot Attendance

Status: sebagian besar selesai.

Sisa kecil:
- Tambahkan runtime/browser test saat tooling siap:
  - klik antar child Attendance.
  - browser back/forward.
  - refresh direct URL child.
  - kamera/QR cleanup saat pindah panel.
- Audit manual di deploy/mobile:
  - Masuk/Pulang.
  - Selfie Validation.
  - Data Record Selfie.
  - Perizinan.
  - Report.

Checkpoint lanjut:
- Tidak ada gap fetch saat klik child Attendance.
- Tidak ada event handler dobel setelah pindah panel berkali-kali.
- Attendance bisa dipakai harian tanpa regresi utama.

### Batch 1 - Migrasi Personal/HRD

Alasan dikerjakan setelah Attendance:
- Risiko media realtime rendah.
- Cocok untuk membuktikan pola shell kedua tanpa kamera/map/scanner berat.

Target panel:
- `personal`
- `personal_documents`
- `personal_hr`
- `personal_payroll`
- `personal_settings`

Pekerjaan:
- Buat shell `employee_v2_personal_group.html`.
- Tambahkan helper render group Personal di backend.
- Arahkan semua route Personal ke shell yang sama.
- Tambahkan panel metadata:
  - title.
  - description.
  - body class.
  - document title.
  - href canonical.
- Compact payload Personal:
  - profile.
  - assignment.
  - personal payload hanya sesuai kebutuhan panel.
  - hindari duplikasi payload Attendance/Patrol berat.
- Pastikan scoped selector tidak mengambil elemen hidden.
- Tambahkan test:
  - semua route Personal membuka shell.
  - active panel sesuai path.
  - group shell JS dimuat.
  - payload group tidak membawa data berat yang tidak perlu.

Checkpoint lanjut:
- Personal child bisa berpindah tanpa fetch HTML.
- Profile/photo, documents, HR service, payroll, settings tetap render.
- Tidak ada konflik dengan Attendance group.

Status implementasi:
- Selesai untuk Personal/HRD sebagai group kedua 1 DOM.
- Route Personal berikut sekarang render shell group yang sama:
  - `/dashboard/pegawai-enterprise/personal`
  - `/dashboard/pegawai-enterprise/personal/documents`
  - `/dashboard/pegawai-enterprise/personal/hr`
  - `/dashboard/pegawai-enterprise/personal/payroll`
  - `/dashboard/pegawai-enterprise/personal/settings`
- Shell baru: `templates/dashboard/employee_v2_personal_group.html`.
- Panel Personal yang sudah berada dalam satu DOM:
  - `personal`
  - `personal_documents`
  - `personal_hr`
  - `personal_payroll`
  - `personal_settings`
- Personal memakai `employee_v2_group_shell.js` yang sama dengan Attendance.
- Payload group Personal dibuat compact dan tidak menduplikasi payload Patrol/Guard/Operations berat.
- Partial HTML swap masih dipertahankan untuk Patrol Ops dan Guard Tour yang belum dimigrasi.

Verifikasi:
- `python -m py_compile app.py`
- `node --check static/js/employee_v2_group_shell.js`
- `npm run check:employee-v2`
- `python -m pytest tests/test_employee_dashboard_v2.py::test_employee_v2_batch1_personal_group_shell_renders_child_panels_in_one_dom -q`
- `python -m pytest tests/test_employee_dashboard_v2.py::test_employee_v2_attendance_group_shell_renders_child_panels_in_one_dom tests/test_employee_dashboard_v2.py::test_employee_v2_phase3_attendance_cutover_avoids_partial_html_swap tests/test_employee_dashboard_v2.py::test_employee_v2_batch1_personal_group_shell_renders_child_panels_in_one_dom tests/test_employee_dashboard_v2.py::test_employee_v2_group_shell_scopes_page_module_selectors -q`

Catatan risiko:
- Runtime/mobile test Personal belum dilakukan.
- Form HR service dan profile photo memakai scoped selector dari group shell, tetapi belum diuji submit nyata setelah deploy.
- Personal lebih ringan dari Attendance/Patrol, namun tetap perlu dicek manual agar panel hidden tidak mempengaruhi tampilan.

### Batch 2 - Migrasi Patrol Ops

Alasan setelah Personal:
- Mulai masuk form operasional dan timeline, tetapi belum sekompleks Guard Tour.

Target panel:
- `emergency`
- `patrol`
- `patrol_gate`
- `patrol_incident`
- `patrol_evidence`

Pekerjaan:
- Buat shell `employee_v2_patrol_group.html`.
- Tambahkan helper render group Patrol Ops di backend.
- Arahkan semua route Patrol Ops ke shell yang sama.
- Lazy-init Patrol Ops:
  - emergency/SOS.
  - gate log form.
  - handover form.
  - incident form.
  - evidence timeline/gallery.
- Pastikan timeline/API refresh hanya berjalan untuk panel aktif.
- Cleanup upload/form state saat pindah panel jika diperlukan.
- Tambahkan test:
  - route Patrol Ops membuka shell.
  - active panel sesuai path.
  - form/timeline selector scoped ke panel aktif.
  - partial fetch tidak dipakai untuk child internal Patrol Ops.

Checkpoint lanjut:
- Emergency, gate, handover, incident, evidence bisa berpindah tanpa gap.
- Submit form tidak salah masuk ke form panel hidden.
- Timeline tidak auto-load dari panel hidden.

Status implementasi:
- Selesai untuk Patrol Ops sebagai group ketiga 1 DOM.
- Route Patrol Ops berikut sekarang render shell group yang sama:
  - `/dashboard/pegawai-enterprise/emergency`
  - `/dashboard/pegawai-enterprise/patrol`
  - `/dashboard/pegawai-enterprise/patrol/gate`
  - `/dashboard/pegawai-enterprise/patrol/incident`
  - `/dashboard/pegawai-enterprise/patrol/evidence`
- Shell baru: `templates/dashboard/employee_v2_patrol_group.html`.
- Panel Patrol Ops yang sudah berada dalam satu DOM:
  - `emergency`
  - `patrol_gate`
  - `patrol`
  - `patrol_incident`
  - `patrol_evidence`
- Patrol Ops memakai `employee_v2_group_shell.js` yang sama dengan Attendance dan Personal.
- Payload group Patrol Ops dibuat compact:
  - profile.
  - assignment.
  - attendance.
  - capabilities.
  - operations.
- Payload Personal dan Guard setup tidak ikut diduplikasi ke setiap panel Patrol Ops.
- Partial HTML swap masih dipertahankan untuk Guard Tour yang belum dimigrasi.

Verifikasi:
- `python -m py_compile app.py`
- `node --check static/js/employee_v2_group_shell.js`
- `npm run check:employee-v2`
- `python -m pytest tests/test_employee_dashboard_v2.py::test_employee_v2_batch2_patrol_group_shell_renders_child_panels_in_one_dom -q`
- `python -m pytest tests/test_employee_dashboard_v2.py::test_employee_v2_attendance_group_shell_renders_child_panels_in_one_dom tests/test_employee_dashboard_v2.py::test_employee_v2_batch1_personal_group_shell_renders_child_panels_in_one_dom tests/test_employee_dashboard_v2.py::test_employee_v2_batch2_patrol_group_shell_renders_child_panels_in_one_dom tests/test_employee_dashboard_v2.py::test_employee_v2_group_shell_scopes_page_module_selectors -q`

Catatan risiko:
- Runtime/mobile test Patrol Ops belum dilakukan.
- Submit form Emergency/Gate/Handover/Incident perlu diuji nyata setelah deploy.
- Timeline Ops memakai scoped selector, tetapi perlu dipastikan tidak refresh dari panel hidden di perangkat mobile nyata.

### Batch 3 - Migrasi Guard Tour

Alasan terakhir:
- Paling sensitif karena route selector, map, scanner, report, setup, QR/NFC, GPS, dan state patrol saling terkait.

Target panel:
- `guardtur`
- `guardtur_map`
- `guardtur_scanner`
- `guardtur_report`
- `guardtur_setup`

Pekerjaan:
- Buat shell `employee_v2_guardtur_group.html`.
- Tambahkan helper render group Guard Tour di backend.
- Arahkan semua route Guard Tour ke shell yang sama.
- Normalisasi shared state route:
  - selected route id.
  - parent route id.
  - query `route_id`.
  - route selector di map/scanner/report.
- Lazy-init fitur berat:
  - map hanya aktif di `guardtur_map`.
  - QR/NFC scanner hanya aktif di `guardtur_scanner`.
  - setup QR generator hanya aktif di `guardtur_setup`.
  - report loader hanya aktif di `guardtur_report`.
- Cleanup wajib:
  - stop scanner stream saat keluar panel scanner.
  - stop interval/timer map jika ada.
  - abort fetch status/report yang sudah tidak relevan.
- Perbaiki failure lama Guard Tour map selector saat add-on patrol tidak aktif.
- Tambahkan test:
  - semua route Guard Tour membuka shell.
  - active panel sesuai path.
  - `route_id` bertahan saat pindah map -> scanner -> report.
  - setup script QR tetap conditional.
  - map/scanner/setup tidak init saat panel hidden.

Checkpoint lanjut:
- Guard Tour bisa pindah panel tanpa gap.
- Map, scanner, report, setup tidak saling mengganggu state.
- Failure lama Guard Tour sudah bersih.

Status implementasi:
- Selesai untuk Guard Tour sebagai group keempat 1 DOM.
- Route Guard Tour berikut sekarang render shell group yang sama:
  - `/dashboard/pegawai-enterprise/guardtur`
  - `/dashboard/pegawai-enterprise/guardtur/map`
  - `/dashboard/pegawai-enterprise/guardtur/scanner`
  - `/dashboard/pegawai-enterprise/guardtur/report`
  - `/dashboard/pegawai-enterprise/guardtur/setup`
- Shell baru: `templates/dashboard/employee_v2_guardtur_group.html`.
- Panel Guard Tour yang sudah berada dalam satu DOM:
  - `guardtur`
  - `guardtur_map`
  - `guardtur_scanner`
  - `guardtur_report`
  - `guardtur_setup`
- Guard Tour memakai `employee_v2_group_shell.js` yang sama dengan group lain.
- Query `route_id` dipertahankan saat navigasi panel via group shell.
- QR library tetap conditional:
  - route awal `guardtur_setup` memuat `qrcode@1.5.3`.
  - panel setup yang dibuka dari panel lain memicu lazy-load QR library dari group shell.
  - route selain setup tidak memuat CDN QR langsung.
- Selector route Map dan Scanner ditambahkan ke panel sumber agar route choice tetap scoped dan kompatibel dengan test lama.
- Failure lama Guard Tour map selector saat add-on patrol aktif sudah hijau.

Verifikasi:
- `python -m py_compile app.py`
- `node --check static/js/employee_v2_group_shell.js`
- `npm run check:employee-v2`
- `python -m pytest tests/test_employee_dashboard_v2.py::test_employee_v2_batch3_guardtur_group_shell_renders_child_panels_in_one_dom -q`
- `python -m pytest tests/test_employee_dashboard_v2.py::test_employee_v2_guardtur_route_selector_is_route_input_toggle tests/test_employee_dashboard_v2.py::test_employee_v2_phase3_to_phase6_pages_are_capability_gated -q`
- `python -m pytest tests/test_employee_dashboard_v2.py::test_employee_v2_attendance_group_shell_renders_child_panels_in_one_dom tests/test_employee_dashboard_v2.py::test_employee_v2_batch1_personal_group_shell_renders_child_panels_in_one_dom tests/test_employee_dashboard_v2.py::test_employee_v2_batch2_patrol_group_shell_renders_child_panels_in_one_dom tests/test_employee_dashboard_v2.py::test_employee_v2_batch3_guardtur_group_shell_renders_child_panels_in_one_dom tests/test_employee_dashboard_v2.py::test_employee_v2_group_shell_scopes_page_module_selectors -q`

Catatan risiko:
- Runtime/mobile test Guard Tour belum dilakukan.
- Map, scanner, report, dan setup sudah scoped di DOM, tetapi alur nyata route selection -> scanner -> report tetap perlu diuji setelah deploy.
- QR lazy-load saat masuk setup dari panel lain perlu diuji di browser nyata.
- Guard Tour paling mungkin punya edge case state karena route id, checkpoint, QR/NFC, GPS, dan setup approval saling terkait.

### Batch 4 - Cutover Global dan Bersih-Bersih

Pekerjaan:
- Hapus partial HTML swap untuk group yang sudah 1 DOM.
- Pertahankan partial/fallback hanya jika masih ada route legacy yang memerlukannya.
- Rapikan `employee_v2_navigation.js`:
  - jadikan route antar group saja.
  - child internal group selalu via `EmployeeV2GroupShell`.
- Tambahkan Playwright/runtime test:
  - klik panel setiap group.
  - swipe panel.
  - browser back/forward.
  - refresh direct URL.
  - kamera/QR/map cleanup.
- Audit ukuran file dan guardrail.
- Update dokumentasi final bahwa Employee V2 memakai hybrid 1 group = 1 DOM.

Checkpoint final:
- Semua group utama berjalan 1 DOM per group.
- Transisi child internal terasa instan.
- Partial fetch tidak terjadi untuk child internal group.
- Semua test Employee V2 hijau, termasuk Guard Tour.

Status implementasi:
- Selesai untuk cutover global 1 group = 1 DOM.
- Semua group utama sekarang punya shell DOM sendiri:
  - Attendance: `templates/dashboard/employee_v2_attendance_group.html`
  - Personal/HRD: `templates/dashboard/employee_v2_personal_group.html`
  - Patrol Ops: `templates/dashboard/employee_v2_patrol_group.html`
  - Guard Tour: `templates/dashboard/employee_v2_guardtur_group.html`
- Semua route child utama sudah diarahkan ke shell group masing-masing.
- `employee_v2_group_shell.js` menjadi navigator internal group:
  - aktifkan panel tanpa fetch HTML.
  - update URL/title/body class/hero.
  - update payload aktif.
  - scoped selector ke panel aktif.
  - cleanup media/module via lifecycle event.
- `employee_v2_navigation.js` tetap ada untuk fallback/route lama, tetapi:
  - click internal group diambil alih oleh group shell.
  - prefetch partial HTML di-skip saat berada dalam group shell.
  - popstate tidak lagi memaksa reload jika URL masih bisa ditangani group shell.
- Partial endpoint `/api/employee/dashboard-v2/partial/<page_key>` tetap dipertahankan sebagai fallback/kompatibilitas, bukan jalur utama child internal group.
- Failure lama Guard Tour route selector sudah hijau.

Verifikasi final:
- `python -m py_compile app.py`
- `node --check static/js/employee_v2_group_shell.js`
- `node --check static/js/employee_v2_navigation.js`
- `node --check static/js/employee_v2_pages.js`
- `npm run check:employee-v2`
- `python -m pytest tests/test_employee_dashboard_v2.py -q`

Catatan final:
- Runtime/mobile test baru terbukti untuk Attendance. Personal, Patrol Ops, dan Guard Tour perlu diuji deploy/mobile berikutnya.
- Gesture swipe belum dikerjakan sesuai arahan; target batch ini adalah klik child internal group tanpa gap fetch.
- Partial HTML swap belum dihapus total karena masih berguna sebagai fallback aman selama periode deploy/uji lapangan.

### Uji Splash Putih Internal Group - 2026-05-26

Tujuan:
- Menguji dugaan splash putih mobile yang muncul saat pindah halaman di dalam group karena sisa dekor transisi swap.

Perubahan:
- Hapus dekor visual swap dari `employee_v2.base.css`:
  - `.employee-v2-is-swapping`
  - `.employee-v2-swap-enter`
  - `.is-swap-pending`
  - keyframe `employee-v2-page-swap-in`
- Hapus pengatur arah/animasi swap dari `employee_v2_navigation.js`:
  - `swapDirection`
  - `setSwapDirection`
  - `playSwapEnter`
  - pending anchor `is-swap-pending`
- Navigasi internal group tetap 1 DOM via `EmployeeV2GroupShell`.
- Event lifecycle cleanup seperti `employeev2:before-swap` tetap dipertahankan karena masih dipakai untuk cleanup kamera/media/module, bukan dekor animasi.

Catatan uji:
- Target deploy berikutnya: cek apakah splash putih antar halaman internal group hilang setelah dekor swap dimatikan.
- Loading antar group yang masih 2-3 detik belum disentuh sesuai arahan.

### Audit Splash Putih Deploy - 2026-05-27

Temuan:
- Source lokal sudah bersih dari dekor swap visual:
  - `employee-v2-is-swapping`
  - `employee-v2-swap-enter`
  - `employee-v2-page-swap-in`
  - `is-swap-pending`
  - `swapDirection`, `setSwapDirection`, `playSwapEnter`
- Event `employeev2:before-swap` masih ada, tetapi fungsinya lifecycle cleanup kamera/media/module, bukan efek visual.
- Penyebab paling kuat untuk beda `npm run dev` vs deploy adalah cache asset lama:
  - template masih memakai query version lama untuk `employee_v2.base.css`.
  - template masih memakai query version lama untuk `employee_v2_navigation.js`.
  - jika browser/CDN/proxy menyimpan URL lama, deploy bisa tetap menjalankan CSS/JS lama walau source sudah dihapus.
- Kemungkinan tambahan: flash putih dari paint browser bisa terlihat saat device/deploy lambat jika root `html` masih default putih.

Perubahan debug:
- Bump cache-buster `employee_v2.base.css` dan `employee_v2_navigation.js` ke `phase49-no-swap-cache-debug-20260527`.
- Tambah `static/js/employee_v2_cache_debug.js`.
- Cara pakai setelah deploy:
  - buka `/dashboard/pegawai-enterprise/attendance?v2_clear_cache=1`
  - atau route Employee V2 group lain dengan query yang sama.
  - script akan clear CacheStorage/Service Worker terkait Employee V2, clear local/session key Employee V2, lalu reload dengan `v2_cache_bust`.
- Tambah script audit deploy:
  - `python scripts/audit_employee_v2_deploy_cache.py https://domain/dashboard/pegawai-enterprise/attendance`
  - script mengecek HTML deploy sudah memakai cache-buster baru dan asset deploy tidak memuat marker swap lama.
- Tambah background guard di `html` agar root paint tidak putih.

Catatan:
- Tool ini untuk membedakan cache lama vs problem runtime.
- Jika setelah cache-buster dan clear-cache splash hilang, penyebabnya cache asset lama.
- Jika masih ada, fokus berikutnya adalah timing panel switch/runtime render, bukan lagi dekor swap.

### Audit Perang CSS/JS Mobile Group - 2026-05-27

Temuan:
- Masih ada beberapa lapisan pengatur mobile yang aktif bersamaan:
  - `employee_v2.css` mengatur mobile umum, bottom-nav liquid, ripple, transform, dan viewport listener.
  - `employee_v2.groups.css` mengatur group shell dengan override `!important`.
  - `employee_v2.attendance.css`, `employee_v2.patrol.css`, dan `employee_v2.personal.css` masih membawa aturan mobile/page masing-masing.
- Sumber paling mencurigakan untuk flash tipis internal group:
  - `content-visibility: auto` di `employee_v2.base.css` untuk section/article dapat membuat panel tersembunyi baru dipaint saat dibuka.
  - bottom-nav liquid memakai blur, ripple, transform, pulse animation, dan JS pointer/viewport sync.
  - hero description marquee tetap animasi di group shell.

Patch uji:
- Khusus group shell, bottom nav dipaksa memakai varian `lite` agar tidak menjalankan liquid/ripple/pulse mobile.
- Khusus group shell, `content-visibility` dipaksa `visible` untuk section/article/panel group.
- Khusus group shell, marquee hero dimatikan.

Tujuan deploy berikutnya:
- Jika splash hilang atau jauh berkurang, penyebabnya perang mobile paint: bottom-nav liquid, content-visibility lazy paint, atau marquee.
- Jika masih sama, fokus lanjut ke runtime panel switch JS dan modul page init.

## Catatan Keputusan

Model ini tidak mengejar satu DOM untuk seluruh Employee V2. Batasnya tetap per group agar initial load tetap masuk akal, risiko modul bentrok lebih rendah, dan proses migrasi bisa dilakukan bertahap tanpa mematikan semua halaman sekaligus.
