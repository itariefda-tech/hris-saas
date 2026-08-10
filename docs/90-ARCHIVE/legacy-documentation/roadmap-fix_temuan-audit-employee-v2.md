---
title: "PHASE 0 — SAFETY & BASELINE"
document_type: archive
status: ARCHIVED
superseded_by: docs/05-MODULES/employee.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# PHASE 0 — SAFETY & BASELINE

## Tujuan
Membuat titik ukur sebelum refactor agar setiap perubahan bisa dibuktikan berdampak positif dan aman.

## Dampak Yang Ditargetkan
- Risiko regression turun.
- Penyebab loading/gap terukur, bukan asumsi.
- Scope Employee V2 jelas sebelum cleanup.

## Checklist
[x] Buat branch khusus `employee-v2-performance-refactor`.
[x] Catat baseline ukuran file: `employee_v2.css`, `employee_v2.js`, `employee_v2_pages.js`, `employee_v2_page.html`.
[x] Catat baseline request awal home dan semua subpage Employee V2.
[x] Catat TTFB route utama: home, attendance, guardtur, guardtur report, guardtur setup, personal.
[ ] Jalankan Lighthouse mobile baseline untuk home dan 3 subpage terberat.
[x] Buat inventory page key Employee V2 dan data yang benar-benar dipakai tiap page.
[x] Buat inventory API/fetch Employee V2: endpoint, kapan dipanggil, apakah duplicate dengan SSR.
[x] Buat inventory komponen: KPI, facility icon, bottom nav, route selector, table, form, status pill.
[x] Tandai critical path: HTML render, CSS parse, JS parse, first fetch, first interaction.
[x] Tambahkan test regression untuk halaman Employee V2 yang paling sering disentuh.

## Catatan Tahap 1
- Branch aktif: `employee-v2-performance-refactor`.
- Baseline setelah cleanup Tahap 1: `employee_v2.css` 251.3 KB raw / 33.7 KB gzip / 6894 lines; `employee_v2.js` 25.3 KB raw / 6.5 KB gzip / 577 lines; `employee_v2_pages.js` 52.2 KB raw / 11.4 KB gzip / 1202 lines; `employee_v2_page.html` 88.2 KB raw / 15 KB gzip / 1551 lines.
- Baseline request awal sebelum/awal tahap: home memuat CSS + `employee_v2.js`; subpage memuat CSS + `employee_v2.js` + `employee_v2_pages.js`; QR CDN sebelumnya global di subpage dan sekarang hanya `guardtur_setup`.
- Critical path utama: SSR `_employee_dashboard_v2_payload`, CSS monolitik parse, JS init, optional first fetch, then first interaction.
- Tahap 1.1 TTFB test-client lokal: home min 870.14ms / avg 915.89ms; attendance min 597.27ms / avg 707.05ms; guardtur min 658.01ms / avg 710.06ms; guardtur report min 707.36ms / avg 747.68ms; guardtur setup min 717.39ms / avg 749.46ms; personal min 733.75ms / avg 784.99ms.
- Lighthouse mobile belum dicentang karena tool `lighthouse`, Chrome/Edge CLI, dan local Playwright tidak tersedia di environment saat ini. Baseline browser audit perlu dijalankan saat browser tooling tersedia.

# PHASE 1 — QUICK WIN PERFORMANCE

## Tujuan
Mengurangi beban paling nyata tanpa rewrite arsitektur besar.

## Dampak Yang Ditargetkan
- Initial load lebih ringan.
- Gap setelah halaman tampil berkurang.
- Request duplicate berkurang.
- Risiko rendah karena perubahan kecil dan terukur.

## Checklist
[x] Matikan auto `refreshDashboard()` di home saat initial load; jalankan hanya saat klik refresh atau stale cache.
[x] Matikan auto `loadPatrolStatus()` di subpage yang sudah punya data cukup dari SSR.
[x] Batasi payload `_employee_dashboard_v2_payload()` untuk home: jangan ambil rows bulanan `limit=500` jika hanya butuh summary.
[x] Pisahkan payload ringan untuk home dan payload subpage.
[x] Load `qrcode.min.js` hanya di `guardtur_setup`, bukan semua subpage.
[x] Tambahkan `defer` pada script Employee V2.
[x] Bump asset version konsisten untuk `employee_v2_page.html`.
[x] Hapus atau pindahkan file mock Employee V2 dari production path.
[x] Hapus helper yang sudah jelas mati setelah orphan report dibersihkan.
[x] Kurangi efek CSS paling mahal di mobile: shadow bertumpuk, glow, pseudo visual yang tidak penting.

## Catatan Tahap 1
- Auto refresh home initial load dihapus; refresh tetap tersedia lewat tombol refresh dan setelah SOS.
- Auto `loadPatrolStatus()` dibatasi ke `guardtur_scanner`; report/setup/map memakai SSR payload sampai ada aksi yang memang perlu refresh.
- Summary bulanan Patrol Ops memakai `_patrol_ops_summary_from_db`, bukan mengambil `limit=500` rows.
- QR CDN hanya dirender untuk `guardtur_setup`.
- Tahap 1.1: `_employee_dashboard_v2_payload()` sekarang menerima `page_key`; home/API tetap memakai payload lengkap, sementara attendance/personal/subpage tidak mengambil data berat yang tidak dipakai seperti guard setup rows, emergency rows, team online, patrol ops bulanan, atau patrol payload kecuali page tersebut membutuhkan.

# PHASE 2 — CLEANUP & HYGIENE

## Tujuan
Membersihkan dampak vibe coding yang sudah terlihat sebelum modularisasi besar.

## Dampak Yang Ditargetkan
- Codebase lebih mudah dibaca.
- Dead code tidak ikut terbawa ke fase modularisasi.
- Mengurangi bug orphan/duplicate.

## Checklist
[x] Hapus `employee_v2_mock.html`, `employee_v2_mock.js`, dan `employee_v2_mock.css` dari jalur production.
[x] Audit semua teks `placeholder`, `Phase`, `future`, dan hapus yang tampil di UI production.
[x] Hapus console/debug yang tersisa di scope Employee V2.
[x] Hapus render/helper yang tidak lagi punya container DOM.
[x] Gabungkan helper duplicate: upload photo, set status, safe fetch, escape HTML.
[x] Normalisasi naming `guardtur`, `guard_tour`, `guardtour` agar tidak ada variasi liar.
[x] Normalisasi status enum: `pending`, `queued`, `draft`, `wait`, `clear`, `done`.
[x] Audit semua `innerHTML`; ganti ke DOM builder atau escape HTML untuk data user.
[x] Hapus CSS selector yang sudah tidak punya markup.
[x] Buat daftar komponen yang duplicate: KPI, table, route selector, status pill, action button.

## Catatan Tahap 1
- File mock Employee V2 sudah dihapus dari `templates/dashboard`, `static/js`, dan `static/css`.
- Teks production-facing `Phase`, `Future`, dan `placeholder integrasi/export placeholder` pada Employee V2 sudah diganti ke wording operasional.
- Dynamic `innerHTML` yang memakai data API/user di `employee_v2_pages.js` sudah diberi escaping.
- Daftar komponen duplicate/refactor candidate: KPI big/small, table shell/mobile table, route selector/filter, status pill, primary/secondary/small action button, empty/muted state.
- Tahap 1.1: naming route guard tour dipisahkan antara canonical route map dan legacy alias; `guardtour` tetap didukung sebagai alias lama, sedangkan page key internal tetap `guardtur`.
- Tahap 1.1: status display runtime dinormalisasi lewat `STATUS_LABELS` + `statusLabel()` di `employee_v2_pages.js`, sehingga label `pending`, `queued`, `draft`, `wait`, `clear`, `done`, dan status umum lain tidak lagi tersebar bebas.
- Tahap 1.1: scan selector mati untuk scope Employee V2 tidak menemukan sisa `employee_v2_mock`, `v2-mock`, atau orphan hook `data-v2-patrol-checkpoints`; debug print attendance yang ikut jalur Employee V2 juga sudah dibersihkan.
- Tahap 1.1: helper umum `setStatus`, `escapeHtml`, `safeFetch`, `appendCsrf`, dan `uploadProfilePhoto` dipusatkan di `window.EmployeeV2Utils`; JS subpage memakai helper yang sama agar tidak ada logic duplicate baru sebelum modularisasi Phase 3.

# PHASE 3 — FRONTEND MODULARIZATION

## Tujuan
Memecah god file menjadi modul kecil tanpa mengubah UX besar-besaran.

## Dampak Yang Ditargetkan
- JS dan CSS lebih ringan per halaman.
- Perubahan fitur tidak menyentuh seluruh Employee V2.
- Maintenance lebih aman.

## Checklist
[x] Pecah CSS menjadi `employee_v2.base.css`.
[x] Pecah CSS home menjadi `employee_v2.home.css`.
[x] Pecah CSS attendance menjadi `employee_v2.attendance.css`.
[x] Pecah CSS patrol/guardtur menjadi `employee_v2.patrol.css`.
[x] Pecah CSS personal/AI menjadi file domain masing-masing.
[x] Pecah JS home dari subpage.
[x] Buat module init per page key: attendance, patrol ops, guardtur scanner, guardtur setup, personal.
[x] Load JS module hanya sesuai `data-v2-page`.
[ ] Pecah `employee_v2_page.html` menjadi partial per domain.
[ ] Extract partial reusable: topbar, page hero, subnav, KPI grid, table shell, empty state, status pill.
[x] Tetapkan state ownership: SSR initial state, runtime state, session state.
[x] Hindari global mutation baru selain satu namespace Employee V2 yang terkontrol.

## Catatan Tahap 2
- CSS mulai dipisah sebagai layer: `employee_v2.base.css` untuk token/design foundation, `employee_v2.home.css`, `employee_v2.attendance.css`, `employee_v2.patrol.css`, dan `employee_v2.personal.css`. Monolith lama masih dimuat sebagai compatibility layer sampai ekstraksi selector besar dilakukan bertahap.
- JS home tetap di `employee_v2.js`; subpage memakai `employee_v2_pages.js` yang sekarang bisa di-init ulang, plus `employee_v2_page_modules.js` untuk registry module per page key.
- State ownership tahap ini: SSR initial payload di `window.__EMPLOYEE_DASHBOARD_V2__`, runtime helper di `window.EmployeeV2Utils`, module registry di `window.EmployeeV2ModuleRegistry`, dan session state tetap di `sessionStorage` untuk live selfie/attendance.

# PHASE 4 — NAVIGATION & RENDER OPTIMIZATION

## Tujuan
Membuat perpindahan menu terasa instant dengan pendekatan bertahap, bukan langsung rewrite SPA.

## Dampak Yang Ditargetkan
- Navigasi lebih cepat.
- Bottom nav/topbar tidak render ulang.
- Perceived loading turun signifikan.

## Checklist
[x] Jadikan topbar + bottom nav sebagai persistent shell candidate.
[x] Tambahkan prefetch ringan saat `pointerenter` atau `touchstart` pada menu utama.
[x] Tambahkan cache HTML/JSON per page key dengan TTL pendek.
[x] Buat endpoint partial content Employee V2 untuk satu page.
[x] Implement content swap hanya untuk area main content, bukan seluruh document.
[x] Tambahkan fallback full reload jika partial fetch gagal.
[x] Abort request lama saat user pindah menu cepat.
[x] Tambahkan loading state ringan yang tidak menggeser layout.
[x] Kurangi reflow bottom nav: prioritaskan CSS active state daripada runtime measurement.
[x] Tambahkan `content-visibility: auto` untuk section non-critical bila aman.
[x] Pastikan camera/QR stream dimatikan saat page swap.

## Catatan Tahap 2
- `employee_v2_navigation.js` menambahkan prefetch, cache 45 detik, abort controller, content swap untuk `#v2-page-main`, update bottom nav, fallback full reload, dan cleanup camera/QR melalui event `employeev2:before-swap`.
- Endpoint partial tersedia di `/api/employee/dashboard-v2/partial/<page_key>` dan mengembalikan fragment `#v2-page-main`, bottom nav, dan payload page-specific. Runtime navigation masih memakai full HTML fetch + DOM extraction sebagai fallback aman sampai template partial domain selesai dipisah.

# PHASE 5 — DESIGN SYSTEM NORMALIZATION

## Tujuan
Menormalkan visual Employee V2 agar enterprise-grade, konsisten, dan tidak melelahkan.

## Dampak Yang Ditargetkan
- UI lebih tenang dan ringan.
- Komponen lebih mudah dipakai ulang.
- CSS lebih pendek dan terkendali.

## Checklist
[x] Buat token spacing: `--space-1` sampai `--space-6`.
[x] Buat token radius: small, medium, large, pill.
[x] Buat token shadow: none, soft, raised, critical.
[x] Normalisasi button: primary, secondary, ghost, icon.
[x] Normalisasi KPI card besar dan kecil.
[x] Normalisasi status pill: success, warning, danger, neutral, info.
[x] Normalisasi typography: heading, label, body, meta, numeric.
[x] Standardisasi empty state.
[x] Standardisasi loading state/skeleton.
[x] Standardisasi table mobile behavior.
[x] Kurangi dekorasi gradient/glow yang tidak membantu task.
[x] Pastikan touch target minimal 44px untuk kontrol utama.

## Catatan Tahap 2
- Token spacing/radius/shadow/typography ditaruh di `employee_v2.base.css`.
- Button, status pill, empty/loading state, table mobile, touch target 44px, KPI card layer, dan panel radius/shadow sudah mendapat aturan standar awal tanpa menghapus compatibility CSS lama.

# PHASE 6 — ARCHITECTURE STABILIZATION

## Tujuan
Merapikan batas service, state, event lifecycle, dan payload agar Employee V2 scalable.

## Dampak Yang Ditargetkan
- Data flow jelas.
- Race condition turun.
- Memory leak lebih mudah dicegah.
- API lebih hemat.

## Checklist
[x] Pisahkan API service Employee V2: attendance, patrol, patrol ops, profile, personal.
[x] Gunakan AbortController untuk fetch yang bisa overlap.
[x] Buat event registry untuk cleanup listener saat partial navigation.
[x] Buat observer registry untuk ResizeObserver/visualViewport cleanup.
[x] Buat camera/QR lifecycle manager.
[x] Pisahkan payload home, attendance, patrol, guardtur, personal.
[x] Standardisasi response shape API Employee V2.
[x] Tambahkan cache in-memory untuk data yang tidak berubah cepat: facilities, capabilities, nav.
[x] Tambahkan stale-while-revalidate untuk KPI yang boleh async.
[x] Hindari update global `window.__EMPLOYEE_DASHBOARD_V2__` secara bebas.
[x] Dokumentasikan ownership state: server, client runtime, sessionStorage.

## Catatan Tahap Final
- `employee_v2_api.js` menjadi boundary API untuk dashboard, attendance, leave, patrol, patrol ops, profile, dan personal. GET request memiliki cache singkat dan `abortKey`.
- `employee_v2_lifecycle.js` menjadi registry cleanup untuk listener, observer, camera, dan QR saat partial navigation/swap.
- Payload backend sudah page-aware sejak Tahap 1.1 dan sekarang ditambah test khusus page-specific payload.
- Update global payload diarahkan lewat `EmployeeV2Api.state.setDashboardPayload()`.
- Ownership state didokumentasikan di `docs/architecture/employee_v2_frontend_boundary.md`.

# PHASE 7 — ENTERPRISE HARDENING

## Tujuan
Membuat guardrail agar masalah vibe coding dan performance debt tidak muncul lagi.

## Dampak Yang Ditargetkan
- Regressions lebih cepat ketahuan.
- Batas ukuran bundle terkendali.
- Kontribusi developer lebih konsisten.
- Employee V2 siap tumbuh jangka panjang.

## Checklist
[x] Tambahkan performance budget untuk CSS dan JS Employee V2.
[x] Tambahkan CI check ukuran file raw/gzip.
[x] Tambahkan lint rule untuk `console.log`, dead mock imports, dan script CDN tidak conditional.
[x] Tambahkan test untuk duplicate initial fetch.
[x] Tambahkan test untuk page-specific payload.
[x] Tambahkan visual regression smoke test mobile untuk home, attendance, guardtur, personal.
[x] Tambahkan architecture note untuk Employee V2 module boundary.
[x] Tambahkan checklist PR anti-vibe-coding: no orphan, no duplicate helper, no placeholder production, no global state bebas.
[x] Tambahkan audit berkala unused CSS/JS.
[x] Dokumentasikan design tokens dan komponen standar.
[x] Tetapkan rule: fitur baru harus masuk partial/module sesuai domain, bukan menambah god file.

## Catatan Tahap Final
- Performance budget dan hygiene guardrail tersedia di `scripts/check_employee_v2_guardrails.py` dan bisa dipanggil lewat `npm run check:employee-v2`.
- Test hardening baru memverifikasi asset boundary, budget raw, tidak ada `console.log` Employee V2, QR CDN tetap conditional, mock tidak kembali, dan dokumen architecture tersedia.
- Visual regression smoke test yang bisa dilakukan tanpa browser tooling saat ini adalah structural route/template/CSS smoke melalui pytest. Pixel-level visual regression tetap perlu Playwright/Chrome saat tooling tersedia.
- Checklist PR anti-vibe-coding, design token, module boundary, dan rule fitur baru sudah didokumentasikan di `docs/architecture/employee_v2_frontend_boundary.md`.

# QUICK WIN PRIORITAS TERTINGGI

[x] Matikan auto `refreshDashboard()` saat initial home load.
[x] Conditional load `qrcode.min.js` hanya untuk `guardtur_setup`.
[x] Kurangi `_employee_dashboard_v2_payload()` agar home tidak mengambil data rows besar yang tidak dipakai.
[x] Hentikan auto-fetch subpage yang duplicate dengan SSR, terutama `loadPatrolStatus()` untuk page report/setup bila data SSR cukup.
[x] Pindahkan/hapus mock Employee V2 dari production static/templates.

# RED FLAG YANG TIDAK BOLEH DILAKUKAN

[x] Jangan rewrite total menjadi SPA besar tanpa baseline dan fallback.
[x] Jangan menambah library UI/state baru sebelum file existing dimodularisasi.
[x] Jangan membuat komponen baru yang menduplikasi KPI/button/table lama.
[x] Jangan menambah fetch otomatis baru saat page load tanpa bukti perlu.
[x] Jangan menambah global state baru di `window` tanpa ownership jelas.
[x] Jangan menyembunyikan masalah dengan skeleton panjang sementara backend masih overfetch.
[x] Jangan menambah CSS override di bawah file monolitik tanpa cleanup selector lama.
[x] Jangan menghapus endpoint/route lama tanpa test compatibility.
[x] Jangan menggabungkan semua refactor dalam satu PR besar.
[x] Jangan mempertahankan placeholder/mock di UI production.

# TARGET HASIL AKHIR

Employee V2 idealnya menjadi dashboard yang terasa ringan dan instan: home tampil cepat, menu berpindah tanpa full reload yang terasa berat, data critical muncul dulu, dan update sekunder berjalan halus tanpa mengunci UI.

Secara performa, CSS dan JS dimuat sesuai kebutuhan halaman, payload backend kecil dan spesifik, fetch duplicate hilang, dan QR/camera logic hanya aktif saat benar-benar dipakai.

Secara maintainability, Employee V2 tidak lagi bergantung pada god template/god JS/god CSS. Setiap domain punya partial, module, dan style sendiri. Komponen seperti KPI, table, button, badge, empty state, dan bottom nav punya standar yang jelas.

Secara architecture, state ownership rapi: SSR untuk initial state, runtime store kecil untuk interaksi aktif, sessionStorage hanya untuk flow yang memang harus bertahan antar halaman, dan semua listener/observer/camera stream punya cleanup.

Secara developer experience, fitur baru bisa ditambahkan tanpa menyentuh seluruh Employee V2. CI menjaga budget, lint mencegah mock/debug/dead code, dan checklist PR mencegah technical debt vibe coding masuk lagi.
