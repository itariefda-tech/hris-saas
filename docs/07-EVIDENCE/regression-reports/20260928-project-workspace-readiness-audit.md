---
title: Project Workspace readiness and flow audit 2026-09-28
document_type: evidence
status: HISTORICAL
module: cross-domain
last_verified: 2026-09-28
verified_against_commit: 2448f94a0567a928f94b62e9e2e04cbcc3b0b925
supersedes: []
code_references:
  - app.py
  - project_workspace/context.py
  - project_workspace/queries.py
  - templates/dashboard/projects/workspace.html
  - templates/dashboard/projects/_operational_header.html
  - static/js/project_presence.js
  - tests/test_project_workspace.py
  - tests/test_project_presence.py
---

# Project Workspace — audit kesiapan, kelengkapan, dan flow

Audit ini menyimpan kondisi **sebelum perbaikan** pada baseline di atas.
Perubahan, hasil rerun, dan status penutupan F01–F03 dicatat terpisah di
[log perbaikan prioritas tinggi](20260928-project-workspace-priority-fixes.md).
Jangan membaca reproduksi awal di bawah sebagai status worktree setelah perbaikan.

Lanjutan implementasi: [F04 live refresh](20260928-project-workspace-f04-live-refresh.md)
dan [F05–F09 beserta register penutupan](20260928-project-workspace-audit-completion.md).
Kesimpulan di bawah tetap baseline audit; status implementasi dan acceptance terbaru
berada pada register penutupan, bukan mengubah bukti historis.

Follow-up terpisah yang diminta pengguna:
[Work Time empat tab dengan entrypoint Project terkunci](20260928-project-work-time-multi-entrypoint.md).

## Kesimpulan dan batas bukti

**Belum layak dinyatakan siap operasional penuh.** Foundation dan beberapa writer
canonical tersambung, tetapi ada sembilan temuan confirmed pada permission,
konsistensi scope, indikator kesiapan, live refresh, dan pelaporan. Status yang tepat:
**functional partial / perlu perbaikan sebelum acceptance**.

Audit dilakukan terhadap checkout lokal `dev` pada commit di atas. Tidak ada perubahan
kode aplikasi, deployment, atau akses database operasional. Semua write reproduksi
menggunakan fixture sintetis dalam `.tmp-project-audit-20260928`.

Pengujian yang terbukti:

- `tests/test_project_workspace.py` dan `tests/test_project_presence.py`:
  **32 PASS, 0 FAIL, 0 SKIP**, 100.62 detik.
- Smoke HTTP 16 variasi halaman Project: **16 response 200** menggunakan HR superadmin
  sintetis dengan subscription enterprise dan Payroll add-on aktif.
- Inventory aktual Flask: **20 URL rules Project**, seluruhnya GET; mutation
  menggunakan endpoint canonical di luar namespace Project.
- 64 target unik anchor/form pada halaman hasil render diperiksa terhadap URL map:
  **tidak ada target lokal eksplisit yang gagal resolve atau salah method**.
  Ini mencakup shared shell; bukan klaim seluruh fetch dinamis sudah E2E.
- Probe tambahan menguji permission projection, salah klasifikasi alpa, fault injection,
  readiness Payroll, batas ekspor, serta Break/Holiday dengan persist dan reload API.
- Eksekusi JavaScript live-presence asli dengan DOM minimal sintetis mereproduksi
  exception dan berhentinya penjadwalan refresh.
- Validator dokumentasi repository menemukan **14 pelanggaran pada dokumen existing
  di luar laporan ini** (metadata/status dan duplicate authority Android). Tidak ada
  pelanggaran yang menunjuk laporan baru ini; audit tidak memperbaiki dokumen lain.

Browser E2E, klik modal nyata, responsive desktop/mobile, console browser, hard refresh,
dan multi-actor UAT **UNVERIFIED**. Tool browser mengembalikan inventory kosong;
Chrome dan browser bawaan tidak tersedia. Interpreter test juga tidak memiliki Playwright.
Hasil HTTP/Node tidak dianggap pengganti bukti browser.

Run pytest pertama berhenti pada setup karena parent direktori sementara belum ada
(10 pass, 22 setup errors). Setelah direktori dibuat, rerun menghasilkan 32 pass.
Probe tambahan sempat perlu melengkapi field wajib fixture Employee/Assignment;
error penyusunan fixture tersebut bukan temuan aplikasi.

## Temuan confirmed

### F01 — HIGH / security-RBAC: Overview melewati permission pembacaan domain

- Bukti: effective permissions sintetis hanya `manage_assignments=True`;
  `/projects/901/attendance` menghasilkan **403**, tetapi `/projects/901` menghasilkan
  **200** dan HTML memuat event/nama Employee, KPI Attendance, serta
  `READY_FOR_PAYROLL` milik Work Time.
- Akar masalah: guard per-domain hanya memeriksa `view_name` tertentu.
  Cabang `overview` memanggil workforce, attendance, dan work-time projection tanpa
  memeriksa permission masing-masing. Template merender seluruh bagian tersebut.
- Trace: Overview GET → `_render_project_workspace` → projection SQL → HTML.
  Referensi: `app.py:84244`, `app.py:84327`,
  `templates/dashboard/projects/workspace.html:16`, `:268`, `:296`, `:318`.
- Dampak: data dalam Site/tenant yang sama dapat terlihat oleh aktor yang tidak
  memiliki permission domain terkait. **Tidak ada bukti kebocoran lintas tenant**.
  Probe mengontrol helper effective permissions, bukan audit matriks role production.
- Rekomendasi: gunakan permission domain yang sama pada query dan bagian Overview;
  sembunyikan action yang akan ditolak. Tambahkan negative regression permission matrix.

### F02 — HIGH / inconsistent scope: Break Time dan Holiday belum dikunci ke Project

- Break list membaca `site_id` hanya dari query string. Link Project berbentuk
  `/projects/901/scheduling/break-time`, sehingga `load()` memanggil
  `/api/break-schedules` tanpa filter Site.
- API sintetis mengembalikan Break milik sibling Site **904**. Update record tersebut
  melalui endpoint yang dipakai panel menghasilkan **200**; GET ulang menunjukkan
  nama baru tetap tersimpan pada Site **904**.
- Holiday di Project menyediakan pilihan scope **Semua/TENANT**. POST menggunakan
  kontrak UI tersebut menghasilkan **201** dengan `site_id=null`, `scope=tenant`.
- Akar masalah: adapter hanya melakukan prefill. Request tidak membawa
  `project_site_id`; API tetap bertindak sebagai editor global sesuai hak aktor.
- Trace: Project Break/Holiday → partial shared → fetch `/api/break-schedules` atau
  `/api/holidays` → canonical CRUD → `break_schedules` / `holidays` → reload.
  Referensi: `templates/dashboard/_break_management_panel.html:198`, `:258`,
  `templates/dashboard/_holiday_calendar_panel.html:8`, `:250`,
  `app.py:6849`, `:6868`, `:6896`, `:87816`.
- Dampak: operator di Project A dapat mengubah aturan Project lain/seluruh tenant
  tanpa berpindah konteks. Ini **pelanggaran kontrak konteks Project**, bukan bukti
  bahwa HR superadmin mendapat permission global yang sebelumnya tidak dimiliki.
- Rekomendasi: exact Project context pada list/detail/create/update/archive,
  validation backend, dan filter pilihan. Inherited tenant/client rules dapat tetap
  dibaca jika dibedakan jelas dari konfigurasi yang dapat diedit dalam Project.

### F03 — HIGH / broken readiness: Payroll READY hanya membandingkan jumlah

- Baseline fixture: satu Assignment, satu published Roster, satu final Calculation,
  satu Timesheet approved/locked dan OT lock → `ready=true`.
- Probe penggantian cohort: Assignment aktif Employee A tetap ada; Timesheet/OT lock
  dialihkan ke Employee B dengan Assignment ENDED pada Site yang sama dan masih
  beririsan periode. Proyeksi tetap menghasilkan **READY**, walaupun A tidak punya
  Timesheet approved/locked.
- Probe Assignment selesai di tengah bulan juga menunjukkan workforce menjadi **0**
  dan muncul `ACTIVE_WORKFORCE_REQUIRED`, karena query mengharuskan status saat ini
  `ACTIVE`, bukan seluruh Assignment relevan selama periode.
- Akar masalah: perbandingan aggregate counts, bukan himpunan Employee dan validitas
  source/version per record. Referensi `project_workspace/queries.py:674`, `:688`, `:763`.
- Trace: Payroll GET → `payroll_readiness_projection` → aggregate SQL → status READY
  → tampilkan `Open canonical Payroll`.
- Dampak yang terbukti adalah **indikator menyesatkan**; audit ini tidak membuktikan
  bypass pada writer Payroll canonical atau salah pembayaran aktual.
- Rekomendasi: pakai cohort periode dan readiness resolver canonical, cocokkan setiap
  Employee/Timesheet/OT lock serta source freshness. Hindari owner readiness paralel.

### F04 — MEDIUM / UX-runtime: Hadir Live gagal pada refresh pertama

Update perbaikan dan hasil uji setelah audit dicatat di
[log F04](20260928-project-workspace-f04-live-refresh.md). Temuan di bawah tetap
menjelaskan kondisi sebelum perbaikan.

- `_operational_header.html` tidak mempunyai `[data-project-presence-updated]`,
  tetapi `project_presence.js` mengambil elemen itu dan menulis `textContent` tanpa guard.
- Probe JavaScript dengan fetch sukses: nilai awal berubah menjadi `—`, muncul
  **TypeError: Cannot set properties of null (setting 'textContent')**. Hanya timer
  awal 60 detik terdaftar; tidak ada timer refresh berikutnya.
- Akar masalah: DOM contract tertinggal setelah pergantian header. Cabang catch kembali
  menulis ke elemen null sehingga error keluar sebelum reschedule.
- Referensi `static/js/project_presence.js:5`, `:27`, `:32`;
  `templates/dashboard/projects/_operational_header.html:3`.
- Test existing memeriksa `_header.html` lama, bukan header yang dipakai runtime:
  `tests/test_project_presence.py:46`.
- Rekomendasi: pulihkan DOM target atau jadikan optional secara aman; tes dengan
  header runtime pada respons sukses/gagal serta siklus refresh kedua.

### F05 — MEDIUM / inconsistent business meaning: belum check-in disebut Alpa

- `alpa_today = presence.not_arrived`; tidak ada pemeriksaan hasil keputusan
  Attendance final atau apakah jam masuk sudah lewat.
- Fixture dengan roster kerja, tanpa check-in dan tanpa Leave menghasilkan
  **alpa_today=1**. Query tidak mensyaratkan hasil absence final.
- UI menyebut **Mangkir / Alpa — Tanpa keterangan hari ini**.
- Referensi `project_workspace/queries.py:10`, `:195`;
  `templates/dashboard/projects/workspace.html:38`.
- Rekomendasi: label metrik ini `Belum hadir`, atau ambil Alpa dari hasil canonical
  Attendance yang memenuhi status/tanggal yang tepat. Jangan menambah kebijakan alpa.

### F06 — MEDIUM / broken navigation meaning: Advanced Reports kembali ke tampilan sama

- Tombol `Advanced Reports` menuju `admin.project_reports`.
  Endpoint memakai template dan cabang yang sama dengan Overview.
  Pada Reports, tombol tersebut kembali menunjuk halaman Reports yang sedang dibuka.
- Kedua halaman menghasilkan **200** dan konten report biasa; bukan 404 atau href kosong.
- Referensi `templates/dashboard/projects/workspace.html:16`, `:251`;
  `app.py:84496`–`:84502` dan mapping `canonical_urls`.
- Rekomendasi: beri label sesuai fungsi yang ada atau hubungkan ke fitur reports
  yang benar dengan konteks Project. Jangan menganggap penggantian URL sebagai
  bukti kelengkapan fitur Advanced Reports.

### F07 — MEDIUM / reporting completeness: export terpotong tanpa pemberitahuan

- `attendance_projection` membatasi hasil menjadi maksimal **5.000** row.
  Probe 5.002 event menghasilkan `event_count=5002`, `rows=5000`, tanpa flag truncated.
- Export route mengubah `projection['rows']` langsung menjadi CSV sukses.
  UI tidak memberi peringatan limit. Daftar layar juga dibatasi 100 event tanpa pagination.
- Referensi `project_workspace/queries.py:528`, `:588`;
  `app.py:84505`; `templates/dashboard/projects/workspace.html:419`.
- Limit 5.000 itu sendiri dapat merupakan batas resmi; defect-nya adalah tidak ada
  komunikasi bahwa file tidak lengkap atau mekanisme mengambil sisanya.
- Rekomendasi: count-versus-limit check, pesan eksplisit, dan strategi export lengkap
  atau split/pagination sesuai kebijakan yang sudah ada.

### F08 — MEDIUM / false-normal fallback: error query disamarkan menjadi nol

- Banyak blok Overview menggunakan `except Exception: pass` dengan default nol.
- Fault injection hanya pada pembacaan Attendance Calculation menghasilkan
  `late_today=0` dan tidak ada penanda error/unavailable. UI akan menampilkan nol biasa.
- Referensi `project_workspace/queries.py:196`, `:212`, `:228`, `:244`, `:262`, `:310`, `:330`, `:394`.
- Dampak: kegagalan pengambilan data dapat terlihat sebagai operasi sehat/tidak ada
  kejadian, sehingga operator tidak tahu perlu retry/investigasi.
- Rekomendasi: logging yang aman serta status unavailable per metrik; jangan menyamakan
  kegagalan query dengan hasil hitung nol.

### F09 — MEDIUM / date semantics: filter laporan mengubah KPI berlabel Hari Ini

- Request Overview dengan `from=2026-09-07&to=2026-09-07` menghitung KPI terhadap
  **7 September**, tetapi label tetap `Hadir Hari Ini`, `Keterlambatan hari ini`, dan
  `Bulan berjalan`. Header live tetap memakai tanggal aktual zona waktu Site.
- Referensi `app.py:84338`–`:84353`, `app.py:32673`,
  `templates/dashboard/projects/workspace.html:26`, `:32`, `:60`.
- Akar masalah: `attendance_to` dipakai sebagai `on_date` pada Overview tanpa
  menyelaraskan label dan rentang KPI.
- Rekomendasi: tampilkan tanggal snapshot yang sebenarnya atau pisahkan filter
  laporan dari KPI operasional live.
- Risiko tambahan yang masih **SUSPECTED**: default `_today_key()` dan header yang
  memakai zona Site dapat berbeda di pergantian hari. Boundary timezone belum direproduksi.

## Kelengkapan fitur dan traceability

`Connected` di bawah berarti wiring/source dan bukti HTTP yang disebutkan, bukan
sertifikasi interaksi browser.

| Area | Flow dan owner/persistence | Bukti | Status kelengkapan |
|---|---|---|---|
| Directory, switch, Overview | GET Project → resolver tenant/Site → `sites`, `assignments` → Jinja | HTTP; cross-tenant denial pada suite | Connected; Overview punya F01/F05/F08/F09 |
| Employees | GET workforce → Assignment efektif → Employee/Employment → table | HTTP + fixture | Read projection; tidak ada detail/edit Employee langsung pada row ini |
| Assignment | form POST canonical → context guard → Assignment owner → `assignments` → redirect Project | suite scope denial/end persistence/reload | Operasional; browser Create/Edit belum terbukti |
| PKWT | shared panel/JS → `/api/pkwt/*` → scope/containment → PkwtService → `employee_contracts` | suite scoped API/write/containment | Operasional secara API; lifecycle/browser lengkap belum tersertifikasi |
| Position | GET → `position_projection` → agregasi nama dari workforce | render + source | Hanya hitungan penggunaan; tidak ada create/edit/master detail pada tab |
| Employee Capability | Project page → JS effective/settings → canonical capability service/settings | halaman 200, trace `project_site_id` | Form nyata; mutation/cutover khusus Project tidak diuji audit ini |
| Shift | form create/update/delete → `_project_action_context` → shared Shift writer → `shifts` → redirect/reload | suite persist/reload, subscription gate, scope denial, FK | Connected; browser modal belum terbukti |
| Roster | shared roster template → preview/apply/finalization endpoint → canonical `employee_rosters`/publication evidence | suite Project render/context | Canonical adapter; seluruh varian apply/rotation bukan E2E audit ini |
| Break Time | shared JS CRUD → `/api/break-schedules` → `break_schedules` | create/update/reload API | Writer nyata, tetapi Project containment F02 gagal |
| Holiday | shared JS CRUD → `/api/holidays` → `holidays` | tenant-scope create API | Writer nyata, tetapi scope bisa melebar dari Project |
| Attendance | GET date filter → events/calculations/Leave count → table/export | exact Site test | Read-only; tidak ada correction/regularization atau Leave approval action |
| Work Time | GET projection → Timesheet/OT lock; action menuju global owner | render + URL mapping | Projection + deep-link; belum operasi mandiri di Project |
| Payroll | aggregate readiness → global Payroll link | positive/negative readiness probe | Projection; F03; tidak ada Project Payroll writer |
| Reports | Overview content + exact-Site CSV | HTTP + export test | Partial; F06/F07 |
| Project Setup | Site/PIC/role/access-source → display | HTTP + source | Read-only; tidak ada edit PIC/profile dari halaman ini |

Gap di atas adalah **fitur belum lengkap**, bukan berarti domain global tidak memiliki
fitur tersebut. Attendance Correction/Leave hanya terdapat pada mapping URL internal
yang sekarang menunjuk kembali ke Attendance; template tidak menyediakan action
yang mencapai workflow correction/request/approval.

Timesheet, Overtime, Exceptions, Reconciliation, dan Payroll masih menggunakan
URL global dengan parameter Site/Client/periode. Domain ownership tetap benar,
tetapi ini belum memenuhi pengalaman operasional yang seluruhnya tinggal di Project.

## Inventory URL dan endpoint

Prefix `P` = `/dashboard/admin/projects`; `S` = `P/<int:site_id>`.
Seluruh route berikut GET, selain HEAD/OPTIONS otomatis. `Context` berarti
`_resolve_project_workspace_context`: role/menu availability, tenant, Site,
Client/supervisor scope, dan effective permissions.

| URL | Endpoint | Caller / guard utama | Owner / response |
|---|---|---|---|
| `P` | `admin.projects` | Sidebar, directory; availability | authorized Sites; HTML/redirect default Project |
| `S` | `admin.project_overview` | navigation; Context | read projections; HTML |
| `S/workforce` | `admin.project_workforce` | navigation; Context + workforce | workforce; HTML |
| `S/workforce/<view_name>` | `admin.project_workforce_view` | subnav; view allowlist + delegated guard | HTML/redirect; Assignment/PKWT aliases |
| `S/scheduling` | `admin.project_scheduling` | navigation; Context + scheduling + canonical guard | Roster renderer; HTML |
| `S/attendance` | `admin.project_attendance` | navigation/detail; Context + attendance | event/calculation read; HTML |
| `S/work-time` | `admin.project_work_time` | navigation; Context + work_time | Timesheet/OT read; HTML |
| `S/payroll` | `admin.project_payroll` | navigation; Context + payroll + pro/add-on | readiness; HTML |
| `S/reports` | `admin.project_reports` | Advanced Reports; Context + reports | overview/report branch; HTML |
| `S/reports/attendance.csv` | `admin.project_reports_attendance_export` | export button; Context + reports | canonical events; CSV + audit event |
| `S/setup` | `admin.project_setup` | navigation; Context | Site/PIC/access; HTML |
| `S/presence` | `admin.project_presence` | `project_presence.js`; Context + view_attendance | live projection; JSON, no-store |
| `S/pkwt` | `admin.project_pkwt` | Workforce PKWT tab; delegated Assignment/PKWT guard | canonical panel; HTML |
| `S/assignments` | `admin.project_assignments` | Workforce Assignment; Context + canonical guard | Assignment renderer; HTML |
| `S/workforce/employee-capabilities` | `admin.project_employee_capabilities` | Workforce tab; Context + HR superadmin | capability builder; HTML |
| `S/scheduling/employee-capabilities` | `admin.project_employee_capabilities` | compatibility alias, same guard | same builder |
| `S/scheduling/holiday` | `admin.project_holiday` | Scheduling tab; Context + HR superadmin | shared Policies/Holiday; HTML |
| `S/scheduling/break-time` | `admin.project_break_time` | Scheduling tab; Context + HR superadmin | shared Policies/Break; HTML |
| `S/scheduling/shift-setup` | `admin.project_shift_setup` | Scheduling tab; Context + HR superadmin | SITE Shift; HTML |
| `S/scheduling/shift` | `admin.project_shift` | compatibility alias, same guard | SITE Shift; HTML |

Mutation/detail consumers traced:

- Assignment: POST `/dashboard/admin/assignments/create`, `/<id>/update`, `/<id>/end`,
  `/<id>/delete`, membawa `project_site_id` pada query. CSRF/resource/domain guards,
  canonical persistence, flash dan redirect kembali ke Project.
- Shift: POST `/dashboard/admin/settings/shift-workmode/shifts/create`,
  `/<id>/update`, `/<id>/delete`, membawa `project_site_id`. Exact SITE owner validated.
- Roster: POST `/dashboard/admin/rosters/daily/preview` dan `/daily/apply`, serta
  shared group/publication routes. `project_site_id` dibawa form/payload;
  `_guard_project_roster_mutation_scope` memeriksa Site mismatch. Preview tidak
  boleh menjadi writer; apply menulis canonical roster.
- PKWT: shared `/api/pkwt/*` list/detail/lifecycle, dengan Project context dan
  exact Assignment containment. Detailed lifecycle inventory tetap milik PKWT.
- Capability: GET `/api/admin/employee-capabilities/effective`,
  POST `/api/admin/employee-capabilities/settings`, membawa `project_site_id`.
  Revision/effective state dimiliki capability owner, bukan Project.
- Break/Holiday: GET/POST collection, GET/PUT/PATCH detail, POST/DELETE archive
  pada `/api/break-schedules` dan `/api/holidays`. Response `ok/data` dipakai JS
  untuk reload list/status; konteks Project tidak dibawa (F02).

## Mock, placeholder, orphan, dan dokumentasi

- Tidak ditemukan mock dataset/random KPI atau fake-success hardcoded pada source
  `project_workspace`, Project templates, dan `project_presence.js` yang diperiksa.
  KPI memakai query nyata, tetapi kebenaran label dan fallback mempunyai F05/F08/F09.
- `.mock-badge` tersisa sebagai CSS pada `_style.html:1182`; tidak ditemukan pemakai
  runtime. Ini residu styling, bukan bukti bahwa dashboard masih menggunakan mock.
- `overview_projection` masih mengembalikan constant `work_time=BLOCKED`,
  `payroll=BLOCKED`, serta readiness kasar untuk scheduling/attendance. Tidak ditemukan
  consumer UI aktif yang memakai constant itu sebagai badge Payroll saat ini;
  jangan menghitungnya sebagai bug tampilan tambahan. Rapikan kontrak pada task terpisah.
- `scheduling_projection` tidak mempunyai caller runtime pada pencarian Python;
  `_header.html` lama hanya ditemukan sebagai consumer test. Keduanya kandidat
  orphan/legacy, **tidak dihapus**. Header test lama berkaitan langsung dengan F04.
- `placeholder="Nama Project atau Client"` adalah petunjuk input yang sah.
- Target form kosong yang ditemukan terdiri dari same-page forms, dialog, atau form
  dengan JS handler. Tidak otomatis diklasifikasikan sebagai link mati. Tidak ditemukan
  href `#`/`javascript:` sebagai pengganti action pada Project source yang diperiksa.
- Roadmap Phase D menandai Correction/Leave tersambung, tetapi action tidak tersedia
  pada Project Attendance saat ini. Bagian terbaru mengakui Position masih projection.
- Catatan 2026-09-27 mengklaim seluruh action tetap di Project; mapping Work Time dan
  Payroll masih global. Advanced Reports memang beralih ke URL Project, tetapi kontennya
  sama (F06). Klaim tersebut perlu diperbaiki bersama implementasi berikutnya.
- Baseline application map menyebut 11 Project rules berdasarkan snapshot sebelumnya;
  inventory saat audit berjumlah 20. Jangan menggunakan jumlah lama sebagai runtime truth.

## Reproduksi dan tindak lanjut

Probe tersimpan bersama evidence:

- [HTTP/database probe](project-workspace-audit-20260928/probe.py).
- [Live presence JavaScript probe](project-workspace-audit-20260928/presence-probe.cjs).

Rerun lengkap HTTP/database probe selesai dengan exit code 0 dan mereproduksi
hasil di atas. Database uji sementara masih tertinggal di `.tmp-project-audit-20260928`:
pembersihan direktori ditolak pemeriksaan izin otomatis dengan alasan
`blocked by policy`. Direktori ini hanya berisi resource sintetis audit saat dibuat;
tidak perlu dimasukkan ke commit.

Jalankan dari root repository; probe Python membuat database fixture baru pada direktori
sementara repo dan tidak memakai `presensi.db`. Output merupakan observasi yang
membuktikan temuan, bukan regression suite yang sudah memperbaiki defect.

```powershell
& C:\Users\Administrator\.venv-presensi\Scripts\python.exe docs/07-EVIDENCE/regression-reports/project-workspace-audit-20260928/probe.py
node docs/07-EVIDENCE/regression-reports/project-workspace-audit-20260928/presence-probe.cjs
```

**Prioritas berikutnya: P1 — tutup F01/F02/F03**, karena menyangkut pembacaan data,
perubahan aturan di luar Project yang sedang dipilih, dan indikator kesiapan finansial.
Implementasi adalah tahap berikut yang perlu diminta pengguna; task saat ini audit.
Sesudah itu perbaiki F04–F09 dan lakukan browser UAT sebelum menyatakan siap pakai.

Acceptance minimum setelah perbaikan:

1. Role terbatas tidak membaca domain melalui Overview yang ditolak pada halaman domain.
2. Break/Holiday Project A tidak menulis Project B/tenant-wide tanpa perpindahan konteks.
3. Payroll readiness mengidentifikasi Employee yang belum lengkap, termasuk perpindahan
   atau Assignment yang selesai di tengah periode.
4. Live presence melewati dua refresh sukses dan satu gagal lalu pulih.
5. Filter historis, metrik Alpa, dan ekspor besar mempunyai arti/kelengkapan yang jelas.
6. Klik Create/Edit/Save/Preview/Apply, invalid input, permission denial, reload,
   back-forward, desktop/mobile pada Assignment, PKWT, Shift, Roster, dan Capability.

Audit ini tidak mengesahkan deployment atau production readiness, dan tidak mengubah
canonical Site/Assignment/Roster/Attendance-to-Payroll ownership.
