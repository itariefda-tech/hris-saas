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

[ ] Gabungkan helper duplicate: upload photo, set status, safe fetch, escape HTML.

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

# PHASE 3 — FRONTEND MODULARIZATION

## Tujuan
Memecah god file menjadi modul kecil tanpa mengubah UX besar-besaran.

## Dampak Yang Ditargetkan
- JS dan CSS lebih ringan per halaman.
- Perubahan fitur tidak menyentuh seluruh Employee V2.
- Maintenance lebih aman.

## Checklist
[ ] Pecah CSS menjadi `employee_v2.base.css`.

[ ] Pecah CSS home menjadi `employee_v2.home.css`.

[ ] Pecah CSS attendance menjadi `employee_v2.attendance.css`.

[ ] Pecah CSS patrol/guardtur menjadi `employee_v2.patrol.css`.

[ ] Pecah CSS personal/AI menjadi file domain masing-masing.

[ ] Pecah JS home dari subpage.

[ ] Buat module init per page key: attendance, patrol ops, guardtur scanner, guardtur setup, personal.

[ ] Load JS module hanya sesuai `data-v2-page`.

[ ] Pecah `employee_v2_page.html` menjadi partial per domain.

[ ] Extract partial reusable: topbar, page hero, subnav, KPI grid, table shell, empty state, status pill.

[ ] Tetapkan state ownership: SSR initial state, runtime state, session state.

[ ] Hindari global mutation baru selain satu namespace Employee V2 yang terkontrol.

# PHASE 4 — NAVIGATION & RENDER OPTIMIZATION

## Tujuan
Membuat perpindahan menu terasa instant dengan pendekatan bertahap, bukan langsung rewrite SPA.

## Dampak Yang Ditargetkan
- Navigasi lebih cepat.
- Bottom nav/topbar tidak render ulang.
- Perceived loading turun signifikan.

## Checklist
[ ] Jadikan topbar + bottom nav sebagai persistent shell candidate.

[ ] Tambahkan prefetch ringan saat `pointerenter` atau `touchstart` pada menu utama.

[ ] Tambahkan cache HTML/JSON per page key dengan TTL pendek.

[ ] Buat endpoint partial content Employee V2 untuk satu page.

[ ] Implement content swap hanya untuk area main content, bukan seluruh document.

[ ] Tambahkan fallback full reload jika partial fetch gagal.

[ ] Abort request lama saat user pindah menu cepat.

[ ] Tambahkan loading state ringan yang tidak menggeser layout.

[ ] Kurangi reflow bottom nav: prioritaskan CSS active state daripada runtime measurement.

[ ] Tambahkan `content-visibility: auto` untuk section non-critical bila aman.

[ ] Pastikan camera/QR stream dimatikan saat page swap.

# PHASE 5 — DESIGN SYSTEM NORMALIZATION

## Tujuan
Menormalkan visual Employee V2 agar enterprise-grade, konsisten, dan tidak melelahkan.

## Dampak Yang Ditargetkan
- UI lebih tenang dan ringan.
- Komponen lebih mudah dipakai ulang.
- CSS lebih pendek dan terkendali.

## Checklist
[ ] Buat token spacing: `--space-1` sampai `--space-6`.

[ ] Buat token radius: small, medium, large, pill.

[ ] Buat token shadow: none, soft, raised, critical.

[ ] Normalisasi button: primary, secondary, ghost, icon.

[ ] Normalisasi KPI card besar dan kecil.

[ ] Normalisasi status pill: success, warning, danger, neutral, info.

[ ] Normalisasi typography: heading, label, body, meta, numeric.

[ ] Standardisasi empty state.

[ ] Standardisasi loading state/skeleton.

[ ] Standardisasi table mobile behavior.

[ ] Kurangi dekorasi gradient/glow yang tidak membantu task.

[ ] Pastikan touch target minimal 44px untuk kontrol utama.

# PHASE 6 — ARCHITECTURE STABILIZATION

## Tujuan
Merapikan batas service, state, event lifecycle, dan payload agar Employee V2 scalable.

## Dampak Yang Ditargetkan
- Data flow jelas.
- Race condition turun.
- Memory leak lebih mudah dicegah.
- API lebih hemat.

## Checklist
[ ] Pisahkan API service Employee V2: attendance, patrol, patrol ops, profile, personal.

[ ] Gunakan AbortController untuk fetch yang bisa overlap.

[ ] Buat event registry untuk cleanup listener saat partial navigation.

[ ] Buat observer registry untuk ResizeObserver/visualViewport cleanup.

[ ] Buat camera/QR lifecycle manager.

[ ] Pisahkan payload home, attendance, patrol, guardtur, personal.

[ ] Standardisasi response shape API Employee V2.

[ ] Tambahkan cache in-memory untuk data yang tidak berubah cepat: facilities, capabilities, nav.

[ ] Tambahkan stale-while-revalidate untuk KPI yang boleh async.

[ ] Hindari update global `window.__EMPLOYEE_DASHBOARD_V2__` secara bebas.

[ ] Dokumentasikan ownership state: server, client runtime, sessionStorage.

# PHASE 7 — ENTERPRISE HARDENING

## Tujuan
Membuat guardrail agar masalah vibe coding dan performance debt tidak muncul lagi.

## Dampak Yang Ditargetkan
- Regressions lebih cepat ketahuan.
- Batas ukuran bundle terkendali.
- Kontribusi developer lebih konsisten.
- Employee V2 siap tumbuh jangka panjang.

## Checklist
[ ] Tambahkan performance budget untuk CSS dan JS Employee V2.

[ ] Tambahkan CI check ukuran file raw/gzip.

[ ] Tambahkan lint rule untuk `console.log`, dead mock imports, dan script CDN tidak conditional.

[ ] Tambahkan test untuk duplicate initial fetch.

[ ] Tambahkan test untuk page-specific payload.

[ ] Tambahkan visual regression smoke test mobile untuk home, attendance, guardtur, personal.

[ ] Tambahkan architecture note untuk Employee V2 module boundary.

[ ] Tambahkan checklist PR anti-vibe-coding: no orphan, no duplicate helper, no placeholder production, no global state bebas.

[ ] Tambahkan audit berkala unused CSS/JS.

[ ] Dokumentasikan design tokens dan komponen standar.

[ ] Tetapkan rule: fitur baru harus masuk partial/module sesuai domain, bukan menambah god file.

# QUICK WIN PRIORITAS TERTINGGI

[x] Matikan auto `refreshDashboard()` saat initial home load.

[x] Conditional load `qrcode.min.js` hanya untuk `guardtur_setup`.

[x] Kurangi `_employee_dashboard_v2_payload()` agar home tidak mengambil data rows besar yang tidak dipakai.

[x] Hentikan auto-fetch subpage yang duplicate dengan SSR, terutama `loadPatrolStatus()` untuk page report/setup bila data SSR cukup.

[x] Pindahkan/hapus mock Employee V2 dari production static/templates.

# RED FLAG YANG TIDAK BOLEH DILAKUKAN

[ ] Jangan rewrite total menjadi SPA besar tanpa baseline dan fallback.

[ ] Jangan menambah library UI/state baru sebelum file existing dimodularisasi.

[ ] Jangan membuat komponen baru yang menduplikasi KPI/button/table lama.

[ ] Jangan menambah fetch otomatis baru saat page load tanpa bukti perlu.

[ ] Jangan menambah global state baru di `window` tanpa ownership jelas.

[ ] Jangan menyembunyikan masalah dengan skeleton panjang sementara backend masih overfetch.

[ ] Jangan menambah CSS override di bawah file monolitik tanpa cleanup selector lama.

[ ] Jangan menghapus endpoint/route lama tanpa test compatibility.

[ ] Jangan menggabungkan semua refactor dalam satu PR besar.

[ ] Jangan mempertahankan placeholder/mock di UI production.

# TARGET HASIL AKHIR

Employee V2 idealnya menjadi dashboard yang terasa ringan dan instan: home tampil cepat, menu berpindah tanpa full reload yang terasa berat, data critical muncul dulu, dan update sekunder berjalan halus tanpa mengunci UI.

Secara performa, CSS dan JS dimuat sesuai kebutuhan halaman, payload backend kecil dan spesifik, fetch duplicate hilang, dan QR/camera logic hanya aktif saat benar-benar dipakai.

Secara maintainability, Employee V2 tidak lagi bergantung pada god template/god JS/god CSS. Setiap domain punya partial, module, dan style sendiri. Komponen seperti KPI, table, button, badge, empty state, dan bottom nav punya standar yang jelas.

Secara architecture, state ownership rapi: SSR untuk initial state, runtime store kecil untuk interaksi aktif, sessionStorage hanya untuk flow yang memang harus bertahan antar halaman, dan semua listener/observer/camera stream punya cleanup.

Secara developer experience, fitur baru bisa ditambahkan tanpa menyentuh seluruh Employee V2. CI menjaga budget, lint mencegah mock/debug/dead code, dan checklist PR mencegah technical debt vibe coding masuk lagi.
