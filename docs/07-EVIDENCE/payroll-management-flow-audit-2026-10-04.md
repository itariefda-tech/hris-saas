---
title: Payroll Management — Audit Keterhubungan dan Alur Penggunaan
document_type: evidence
status: HISTORICAL
module: payroll
owner: payroll
last_verified: 2026-10-04
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - static/js/payroll_workspace.js
  - static/js/payroll_matrix.js
  - templates/dashboard/admin_payroll.html
  - templates/dashboard/_payroll_start.html
  - tests/test_payroll_workspace_browser.py
  - tests/test_payroll_batch1_safety.py
  - tests/test_attendance_payroll_playwright_e2e.py
---

# Payroll Management — audit dan alur, 4 Oktober 2026

Owner meminta pengecekan keterhubungan Payroll Management, penghapusan bagian yang
sudah dihentikan, panduan penggunaan dan arah lanjutan setelah UAT. Dalam sesi ini
owner menjawab **“Sudah; sesuai tanpa kendala”** untuk UAT Rancangan & Simulasi.
Acceptance tersebut berlaku pada bentuk/alur draft yang dijelaskan, bukan hasil
gaji nyata, formula statutory, pembayaran atau aktivasi. Versi host/hasil formula
aktual tidak dilaporkan. Tidak ada penggunaan database atau data operasional.

## Temuan dan tindakan

| Temuan yang terbukti dari runtime/code | Tindakan pada halaman |
|---|---|
| Work Plan Review dan bulk approval masih tampil, tetapi handler backend mengembalikan `legacy_work_plan_review_retired`. | Hapus panel, tombol, renderer, handler dan CSS dari Payroll Management. Backend guard/compatibility tetap ditolak; tidak menghapus snapshot historis. |
| Comparator legacy/work-plan dan cutover ON/OFF seolah menjadi langkah operasional. | Hapus comparator dan badge cutover/review lama. Tampilkan sumber snapshot serta read-only history. Metadata CSV lama tetap untuk consumer/riwayat, bukan workflow aktif. |
| Manual Overtime Hours/Amount dikirim ke Generate dan ditolak; Multiplier tidak digunakan. | Hapus ketiga kontrol. Overtime Rate profil tetap ada karena digunakan sumber Overtime; Payroll mengambil amount approved pada periode terkunci. |
| Save/Generate alert berada dalam Records yang tersembunyi ketika operator bekerja pada Setup. | Feedback global di luar parent panels dan di modal Detail saat terbuka. Error tetap terlihat; perubahan pesan membatalkan timer pesan sebelumnya. Widget feedback tambahan bersifat optional agar template cache tidak mengubah API success menjadi error UI. |
| Ganti Employee yang belum memiliki profil mempertahankan nilai pegawai sebelumnya; angka nol diganti default saat serialization/load/update. | Reset input dan override periode, abort/ignore stale response, disable write selama gagal/belum selesai load; retry tersedia. Pertahankan nol eksplisit pada profile/latest-input/upsert dan canonical workflow consumer. |
| Allowance, BPJS/tax dan komponen profil baru belum dipakai Generate sebelum Save Profile terpisah. | **Simpan Profil & Generate** await POST profile sebelum POST Generate; Save gagal tidak mengirim Generate. Generate gagal setelah save menjelaskan profil sudah tersimpan. Dua transaksi tetap terpisah. |
| Label Export Excel sebenarnya membuat `.csv`; workforce filter tidak ikut ekspor. | Label **Export CSV**, shared Records query untuk Load/Export. Format kolom lama tetap; formula prefix string diekspor sebagai teks. |
| Nama/label Employee/Site dimasukkan ke table HTML tanpa escaping. | Escape text dinamis dan gunakan numeric record ID; synthetic hostile text tidak dapat membuat elemen/event handler. |
| Legacy draft Save/Approve enabled walaupun backend melarang. | UI mengikuti `read_only`, official canonical source dan status draft; historical/approved controls disabled. Permission API tidak dilemahkan. |
| KPI “Slip Lengkap” hanya menghitung record yang punya komponen tambahan. | Label **Slip dengan tambahan**; bukan readiness/verification metric. KPI dan filter mengikuti palette/responsive Project Workspace. |
| Filter periode Records turut mengubah input Create/Generate. | Filter dimiliki Records; initial explicit Project period tetap diteruskan. Input Generate independen dari perubahan filter. Filter baru membatalkan rows/KPI/request lama. |

Script Payroll dipindahkan dari inline template ke `static/js/payroll_workspace.js`
dan mempunyai initialization guard. Include `dashboard_admin.js` yang tidak memiliki
consumer Payroll pada halaman ini dihapus; consumer halaman lain tetap ada.

## Trace yang diverifikasi

| UI → handler | API/route dan guard | Owner / persistence / hasil |
|---|---|---|
| Mulai di sini → pilih langkah | `payroll_matrix.js` parent binder, existing `payroll_tab` IDs | Buka panel yang sudah tersedia; deep link/reload/keyboard tetap bekerja. |
| Rancangan & Simulasi → Hitung / Simpan browser | GET/POST `/api/payroll/design-preview`; `view_payroll`, tenant, role/module/addon/CSRF | `services/payroll_design.py`, synthetic-only dan localStorage akun/tenant; tidak menulis profile/Payroll. |
| Sumber Data → Periksa / Lihat sumber | `/api/payroll/readiness/matrix`; tenant/Employee/Site/permission | Readiness/Matrix owner dalam Payroll; canonical upstream checks dan scoped deep links, bukan authorization kalkulasi GMI. |
| Skema Gaji & Cutoff existing → simpan | `admin.payroll_pay_cycle_cutoff_save`; manage/tenant/CSRF | Tenant cutoff settings existing; persist lalu kembali ke tab Pengaturan Existing, reload terbukti. Satu kalender default, bukan dua kalender GMI aktif bersamaan. |
| Pilih Employee → muat/retry profil | GET `/api/payroll/profile`; view/Employee/tenant/Client scope | Current `payroll_employee_profiles` atau latest-input compatibility; missing profile kosong. |
| Simpan Profil → Simpan Profil & Generate | POST profile `manage_payroll` → POST Generate dengan source guard | `_upsert_payroll_profile_for_employee` → `_create_payroll_record(require_canonical=True)` → `payroll` input/result snapshots. Fixture membuktikan allowance/potongan terbaru dan approved OT tetap dipakai. |
| Records → Load / Export CSV | GET `/api/payroll/list`; view/tenant/Client/Site/workforce/status/period | Read-only `payroll` snapshot projection; same filter query, historical CSV columns preserved. |
| Detail → Save draft → Approve | GET detail → POST update `manage_payroll` → POST approve `approve_requests` | Recalculate stored inputs, revalidate authority, persist draft/all projections; approved immutable. Employee published-slip contract tetap menjadi downstream. |

Domain ownership mengikuti ADR-004/005. Penempatan beridentity `sites.id`; Client
terpisah. Compensation effective-dated foundation tetap default-off. Tidak ada
migration schema/data, backfill, deployment, perubahan permission atau writer
Payroll/Assignment/Roster kedua dalam checkpoint ini.

## Alur owner dan batch berikutnya

Entry: **Payroll Management → Mulai di sini**.

1. Rancangan GMI: **Rancangan & Simulasi** (owner draft UAT diterima).
2. Sumber aktual: **Sumber Data → pilih tanggal / cari Employee / Site → Periksa
   sumber → Lihat sumber → buka workspace blocker**. Kehadiran belum tersedia tidak
   diubah menjadi angka nol atau attendance buatan.
3. Flow existing: **Pengaturan Existing → profil → Timesheet approved/locked +
   Overtime approved / periode terkunci → Simpan Profil & Generate → Records /
   Detail → review/penyesuaian draft → Approve**. CSV tidak membuktikan paid.

Checkpoint cleanup berada pada **G1 / Batch 3**, dengan safety/source regression.
Lanjutkan **P0 konfigurasi server ber-version (C/E), kemudian Batch 4 K/J/G2/L**
untuk run, snapshot, trace dan review. Foundation rate/exception existing harus
dipakai, tanpa master salary/penempatan kedua. Draft kontrak/flow menggunakan
fixture dapat berjalan sebelum data attendance tersedia. **H/I / Batch 3** menutup
formula/golden comparison aktual sebelum Formula Gate PASS dan aktivasi engine J.
**M/N/O / Batch 5** menyusul untuk payment/payslip/report dan UAT aktual.

Ada documentation drift pada paragraf checkpoint Batch 1 yang menyatakan history
compensation belum tersedia, walaupun foundation Batch 2 sudah ada/default-off.
Roadmap kini memberi penjelasan status historis dan merujuk canonical terbaru.
Full phase percentage tidak dinaikkan hanya karena UAT simulasi diterima.

Satu [roadmap utama](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md)
menyimpan posisi/arah/checklist; [Payroll canonical](../05-MODULES/payroll.md)
menyimpan kontrak runtime. Evidence ini tidak menjadi instruksi architecture baru.

## Verification dan batas

Semua mutation menggunakan database SQLite `tmp_path` disposable dan browser
server lokal. Import guard DB terpisah dengan `ENABLE_SEED_DATA=0`; database default
tidak dipakai. Guard tidak dibuat pada final reruns. Tidak ada data karyawan/gaji
aktual atau identitas workbook di fixture/screenshot.

| Pemeriksaan | PASS | FAIL final | SKIP | Bukti / cakupan |
|---|---:|---:|---:|---|
| Domain/API/integration/regression: design, P0 reference, Batch3 reference, Batch1 safety, Batch2, Compensation Batch2, Batch3, Source DS5, cutoff, Attendance Payroll integration dan dua targeted workforce legacy checks | 163 | 0 | 0 | Tenant/role/permission negatives, profile/zero rates/API/latest-input/workflow, immutable/stale sources, dated compensation, baseline formula/golden, cutoff, downstream/published-slip compatibility. |
| Browser: empat workspace checks baru, Batch1, Batch3, design dan Attendance→Payroll E2E | 8 | 0 | 0 | Actual local HTTP/CSRF, guide/deep links, profile→Generate ordering/persistence/approved OT, clear/reset/retry/failure, cutoff POST/reload, same CSV filters/download/escaping, historical read-only, keyboard, desktop/mobile/theme, adjustment/approval dan full upstream chain. |
| Python compilation + Node syntax | 9 | 0 | 0 | Tujuh Python files berubah dan dua JavaScript files berubah. |
| Dokumentasi berubah | 5 | 0 | 0 | Metadata, code references, internal file links, fences dan table rows; wrapped row historical sama dengan HEAD. |
| `git diff --check` | 1 | 0 | 0 | Whitespace. |
| Global docs validator: 445 Markdown | 0 | 23 pre-existing violations | 0 | Exact set sama dengan HEAD baseline; 0 introduced. Tidak memperluas task menjadi cleanup repository. |

Total pytest **171 distinct PASS, 0 FAIL final, 0 SKIP**. Rerun tidak dihitung sebagai
test tambahan. Domain suite awal 162 PASS / 1 FAIL; Batch1 safety rerun 10 PASS
melengkapi 163 distinct domain checks. Browser suite awal 6 PASS / 1 FAIL, kemudian
focused reruns melengkapi delapan browser checks (termasuk cutoff baru).

Failure, root cause, correction dan rerun:

- Unit baru semula ditempatkan di tengah function permission test, menyebabkan
  `NameError` dan memindahkan assertion ke function yang salah. Pisahkan function
  kembali; seluruh assertion permission original dipertahankan. File rerun
  **10 PASS**, termasuk explicit zero rates dan canonical workflow consumer.
- Upstream E2E mengalami timeout `networkidle` sebelum Payroll, sementara Employee
  page melakukan polling/prefetch dan HTTP page sudah 200. Tunggu DOM dan kontrol /
  attendance state yang benar; seluruh HTTP/persistence/source assertions tetap.
  Drain request threads sebelum fixture DB path dipulihkan. Saat timeout awal,
  request yang tertinggal sempat memakai import guard **disposable**, bukan DB default;
  guard final tetap tidak dibuat. Rerun E2E **PASS**, bersama safety dan mobile
  dalam focused run **12 PASS**.
- Generate pernah memberi API 200 tetapi modal tidak muncul ketika template/script
  sedang diperbarui saat browser run. Detail feedback node baru belum tersedia pada
  template yang sudah dimuat. Optional-node guards mencegah error/fake failed
  Generate. Fresh test sengaja menghapus node tambahan untuk meniru cache tersebut;
  profile dan Payroll tetap persisted serta modal terbuka. Final focused browser
  rerun **3 PASS**: Generate compatibility, adjustment/approval feedback dan Matrix.
- Dua assertion static workforce lama mengharapkan kontrol Work Plan Review aktif
  walaupun backend sudah retired. Update assertion menjadi **absence of retired
  UI + retention of archival CSV/backend compatibility** sesuai perubahan yang
  diminta. Helper/backend retirement assertions tidak dihapus atau dilemahkan.

Payroll Management cleanup siap untuk pemeriksaan UI owner. Acceptance draft
simulasi yang dilaporkan sebelumnya tidak dianggap UAT baru atas UI cleanup atau
formula aktual.

Scope tidak meliputi seluruh Client Portal/Settings legacy surfaces. Engine generic
existing bukan engine GMI/statutory lengkap. Konfigurasi template GMI di server,
run/review GMI baru, Formula Gate aktual dan pembayaran/publikasi operasional masih
pending. UI perapian belum menjadi UAT owner atas keseluruhan flow gaji nyata.
