---
title: Android roadmap remaining work audit 2026-09-16
document_type: evidence
status: HISTORICAL
module: android-mobile
owner: mobile-program
last_verified: 2026-09-16
verified_against_commit: worktree
supersedes: []
code_references:
  - docs/06-EXECUTION/active-roadmaps/android-mobile-roadmap.md
  - docs/05-MODULES/android-mobile-blueprint.md
  - services/mobile_attendance_delivery.py
  - services/mobile_employee.py
  - services/mobile_supervisor.py
  - services/mobile_payroll.py
  - tests/test_mobile_a4_a6_a7_delivery.py
---

# Audit sisa pekerjaan Android Mobile

## Kesimpulan dan batas bukti

Roadmap A0–A14 **belum selesai**. Banyak implementasi sudah tersedia, tetapi masih
ada fungsi inti yang belum terhubung, verifikasi yang belum dilakukan, keputusan
scope/policy, serta gate distribusi dan produksi. Menyelesaikan tooling A14 tidak
berarti A14 production release selesai.

Audit ini mencocokkan [roadmap](../../06-EXECUTION/active-roadmaps/android-mobile-roadmap.md)
dengan source lokal backend dan `D:/Github/hris-android`, kontrak, tes, serta catatan
pilot/release. Backend HEAD `c50eb08`; Android HEAD `8e58167`; **keduanya memiliki
perubahan belum di-commit**. Temuan mencakup working tree, bukan hanya commit tersebut.
Remote, production, Play Console, signing material, dan data operasional tidak diperiksa.
Source-level finding dibedakan dari runtime/device acceptance yang belum dibuktikan.
Tidak ada perubahan kode aplikasi atau roadmap/blueprint dalam audit ini.

## 1. P1 / blocker Attendance GPS — A5

**Confirmed, missing integration.** `AttendanceView.kt:100–112` menyatakan GPS belum
terhubung; `captureReady` hanya menerima QR, dan callback submit mengirim latitude/
longitude `null`. `AttendanceDesign.kt:184–207` menampilkan GPS sebagai mock.
Akibat yang dapat disimpulkan dari kode: mode GPS tidak dapat menyalakan tombol
Masuk/Pulang; Site yang hanya mengizinkan GPS tidak memiliki jalur submit dari UI ini.

Trace: Ambil GPS → dialog mock → tidak ada koordinat perangkat → eligibility false
→ tidak mencapai presenter/outbox/API. Jalur QR masih memiliki callback submit;
keberhasilan runtime QR dan policy lokasi tetap harus diuji.

Sisa: foreground location, izin/penolakan, timeout, akurasi/freshness, retry, koordinat
nyata ke request, lalu focused GPS check-in/out dan receipt reconciliation. Geofence,
tanggal kerja, roster dan keputusan sah/tidak tetap milik backend.
Jangan memulihkan fallback koordinat Site sebagai bukti perangkat.

UAT A5 yang dahulu diterima tetap sah untuk build/flow saat itu. Checkpoint dashboard
terbaru di section 36 merupakan perubahan relevan sehingga membutuhkan pengujian ulang
terarah; status A5 lama tidak membuktikan GPS pada working tree sekarang.

## 2. P1 / gate integritas pengiriman — A3, A4, A5, A6

**Implemented but acceptance incomplete.** Outbox encrypted/account-scoped, stable ID,
WorkManager, retry, recovery lease dan receipt sudah tersedia. Yang belum tertutup:

- Process death, reboot, force-stop lalu reopen, response loss, pergantian jaringan,
  logout/login ulang dan pergantian akun dengan antrean pending.
- Bukti satu event canonical untuk retry; tidak hilang/duplikat; receipt sesudah reload;
  keterkaitan downstream Attendance → Calculation → Timesheet/Overtime → Payroll.
- A3 session matrix: refresh/revocation/reinstall/upgrade/compatibility pada kandidat.
- A6 kamera nyata: valid, expired, wrong Site/action, invalid signature, replay,
  permission denial, cahaya buruk dan QR kedaluwarsa saat offline.

**Batas implementasi, bukan sekadar kurang tes:**
`services/mobile_attendance_delivery.py:70–81` memakai `max(60, max_age)` dengan
`MOBILE_ATTENDANCE_OFFLINE_MAX_AGE_SECONDS` default nol dan menolak perubahan tanggal
bisnis. Default berarti toleransi transport 60 detik, bukan absensi offline seharian.
Waktu absensi tetap server-authoritative. Full offline seperti wording deliverable
A5 membutuhkan keputusan policy/scope; jangan diam-diam memperlebar jendela ini.

Tes backend terarah saat audit: **3 PASS / 0 FAIL / 0 SKIP**, 24.19 detik,
`tests/test_mobile_a4_a6_a7_delivery.py`. Mencakup QR validation/recovery receipt,
processing/capture bounds, serta ESS receipt/feed. Catatan lama bahwa helper QR sudah
diperbaiki tetapi belum diuji ulang kini terjawab untuk ketiga tes tersebut. Ini tidak
menggantikan Android/device matrix atau keseluruhan downstream regression.

## 3. P2 / lifecycle retensi record outbox — A4/A10

**Confirmed, unwired cleanup.** `OutboxDatabase.kt:64–65` menyediakan
`deleteExpiredTerminal`, tetapi pencarian seluruh Android source tidak menemukan
pemanggilnya. Jadwal cleanup/retensi record terminal belum terhubung.

Batas temuan: `OutboxRepository.kt:20–27` sudah mengganti payload terminal dengan
receipt/error dalam transaksi. GPS, QR dan selfie dibuang saat finish; audit ini
**tidak** menyimpulkan selfie terminal tetap disimpan. Sisa pekerjaan adalah menentukan
retensi receipt/error, menghubungkan cleanup yang hanya menyentuh state terminal,
dan menguji bahwa pending/unsynced tetap terlindungi. Lama retensi memerlukan keputusan
owner; jangan memilih kebijakan penghapusan data secara implisit.

## 4. P2 / fitur presentasi belum terhubung — A5 dan auth follow-up

**Confirmed.** `AttendanceDesign.kt:119,166,184–207` masih mempunyai mock untuk
pilihan bahasa, Data record/riwayat presensi lengkap, GPS dan indikator Internet.
Recent today/receipt dan Antrean bukan pengganti riwayat presensi lintas hari.
Sisa A5: kontrak/paging riwayat self-scope dan UI history, dengan loading/error/reload.
Bahasa tambahan dan indikator konektivitas adalah follow-up presentasi; jangan
memperlakukan semuanya sebagai blocker bisnis setara GPS.

`AuthView.kt:7–8` hanya meneruskan callback email login. Di `HrisLoginScreen.kt:71–73`
callback telepon, registrasi Employee dan recovery default `null`; kontrolnya disabled.
Ketiganya **belum diintegrasikan**, bukan error autentikasi email yang sudah terbukti.
Integrasi memerlukan task dan kontrak terpisah sesuai checkpoint 34–35. Business signup
memang sengaja tidak disediakan; jangan mencatatnya sebagai pekerjaan yang terlupakan.

## 5. P1 / kontrak dan acceptance fitur sensitif — A7, A8, A9

Source implementasi tersedia:

- A7: `EmployeeWorkspace.kt` → Mobile client → `services/mobile_employee.py` → owner
  Leave/correction, schedule dan notification. Route GET/POST `/leave/requests` dan
  `/regularizations`, GET `/schedule`, GET `/notifications` dan POST ack tersedia.
  Sisa: draft restart, attachment, retry/response loss, status approved/rejected setelah
  refresh, negative tenant/self-scope dan device workflow. Submit online-first; draft
  lokal bukan antrean mutasi offline untuk semua ESS.
- A8: `SupervisorWorkspace.kt` → lima route `/supervisor/approvals*` di
  `services/mobile_supervisor.py` → `SupervisorApprovalInbox`. Sisa: tes Mobile bearer,
  exact assigned step, role/tenant isolation, stale/delegated/taken-over, duplicate
  decision/response loss, offline read-only dan UAT. Allowlist saat ini hanya
  `leave_absence` dan `duty_coverage_planned`; Team Today/missing/late bersifat conditional,
  bukan fitur wajib yang boleh otomatis ditambahkan.
- A9: tab Gaji → GET `/payroll/payslips` dan `/<reference>` →
  `services/mobile_payroll.py` → Payroll milik Employee, approved + `approved_at` +
  canonical calculation source. Sisa: tes Mobile self-scope/IDOR/draft denial/audit,
  cache/logout/revocation dan UAT; owner Payroll harus menerima semantics publication.
  Dokumen sekarang `format=in_app`, `downloadable=false`: PDF/download/expiry bukan
  implementasi yang boleh diasumsikan selesai. Putuskan penerimaan scope in-app atau
  perluasan kontrak terlebih dahulu.

Pencarian suite backend tidak menemukan tes langsung route Mobile Supervisor/Payslip
atau modul `mobile_supervisor`/`mobile_payroll`. Tes domain/web Supervisor memang ada,
tetapi bukan bukti lengkap adapter Mobile baru. Ini **coverage gap**, bukan klaim
bahwa endpoint tersebut pasti rusak. Broad suites dan device UAT di checkpoint A8/A9
memang dicatat SKIP.

## 6. P1 gate security; P2 UX/performance — A10/A11

Hardening baseline tersedia menurut source/checkpoint: secure window, backup exclusion,
encrypted caches, cleartext denial, no-store dan role gating. Sisa A10: abuse/negative
tests, revoked token, Keystore invalidation, logout/account isolation, sensitive logs,
dependency/security/license scan serta SBOM release dan penerimaan residual risks.

`D:/Github/hris-android/SECURITY.md` secara eksplisit menyatakan biometric dan Play
Integrity belum aktif; pinning tidak dipakai tanpa proses backup-pin/rotation.
Ini **keputusan policy yang belum ditutup**, bukan tiga fitur yang otomatis wajib
diimplementasikan. Owner harus memilih implementasi atau menerima penundaan beralasan.

Sisa A11: visual acceptance desain login/dashboard terbaru, TalkBack, font scaling,
keyboard, contrast, light/dark, low-memory dan weak-network; profiling startup/upload
dengan target terukur. Build/install/launch yang tercatat tidak membuktikan semua itu.

## 7. Blocker distribusi — A0/A12

Local release preparation tersedia; kandidat signed yang diterima belum terbukti.
Sisa sesuai `docs/play/PLAY_RELEASE_CHECKLIST.md` dan `DATA_SAFETY_DRAFT.md` di Android:

- Named publisher/package/legal/privacy owners dan release scope; approved HTTPS target.
- Protected signing, key recovery owner/Play App Signing; signed AAB, checksum,
  signature verification serta lint/build pada kandidat sesungguhnya.
- Privacy policy, Data Safety, retention/account deletion/revocation path, support,
  permissions/disclosures, listing, screenshots dan form approval.
- Pemeriksaan ulang official policy pada waktu rilis, SBOM/license review,
  crash/ANR monitoring, version-support policy, internal-track/pre-launch evidence.

Gate `verifyReleaseReadiness` sudah menjadi dependency assemble/bundleRelease.
Keberadaan gate atau AAB lama unsigned dengan placeholder URL tidak menutup daftar ini.
Audit tidak memeriksa aturan Play terkini; policy recheck tetap pekerjaan rilis terpisah.
Penggunaan signing material, publikasi dan enablement produksi memerlukan otorisasi.

## 8. Blocker exit pilot/produksi — A13/A14

`docs/pilot/A13_ACCEPTANCE_MATRIX.md` masih menyatakan closed distribution NO-GO;
`A13_ISSUE_LOG.md` mencatat enam gate: signed AAB/endpoint, pilot scope, device matrix,
workflow reconciliation, observability owner dan rollback drill.

Sisa A13: kandidat signed; named tenant/group/Site/shift/consent; API 26, field/current
API dan low-memory coverage; Employee/Supervisor/lifecycle reconciliation; monitoring;
version compatibility; kill-switch/prior-build drill; named sign-offs. Bukti install
Redmi API 33 tidak mencakup device matrix atau acceptance semua workflow.

Sisa A14: isi release record dengan identitas artifact/API/backend/contract nyata,
otorisasi dan bukti immutable, owner-approved thresholds, observasi bertahap,
support/on-call, reconciliation metrics dan post-release acceptance.
`docs/release/a14-release-record.example.json` masih template PENDING; validator dan
runbook adalah alat lokal. Tidak ada kesimpulan produksi sudah berjalan dari audit ini.

## 9. P2 / documentation drift dan kandidat source

**Confirmed.** Summary roadmap section 1 belum menonjolkan blocker GPS section 36;
section 11 masih memakai checkpoint A7 capability-only yang sudah disupersede.
Blueprint section 1/6 masih menyebut shell tanpa login dan Mobile API/native source
tidak ditemukan, padahal source sekarang tersedia. Application map masih menyebut
Android adapter backend-only. Android AGENTS boundary A2 juga perlu direkonsiliasi.

Sisa: satu current-status ringkas yang membedakan IMPLEMENTED, PARTIAL, UAT PENDING,
POLICY HOLD dan RELEASE HOLD; tandai checkpoint lama historical tanpa menghapus bukti.
Jangan menghitung persentase selesai dari jumlah fase dengan label implemented.

Validator dokumentasi yang dijalankan pada audit tetap menemukan **6 violations**:
metadata/concern/authority di `hris-android-native-phase5.md`, metadata pilot checklist,
frontmatter evidence A5, dan duplicate canonical authority Android. Ini gagal governance,
bukan failure runtime yang baru ditemukan. Cleanup terarah diperlukan, bukan rewrite
seluruh dokumentasi.

Working tree Android mengandung perubahan UI/build dan file A14 yang belum di-commit.
Sebelum membekukan kandidat, review perubahan, scoped commit sesuai otorisasi dan
ikat bukti ke source/build baru; checksum/build lama tidak otomatis berlaku.

## Verifikasi audit dan urutan tindak lanjut

- Backend focused suite: **3 PASS / 0 FAIL / 0 SKIP**, database SQLite temporary via
  `tmp_path`; seed/demo dinonaktifkan. Tidak memakai database operasional.
- Documentation validator: **FAIL, 6 violations existing**; dicatat sebelum laporan
  dibuat dan dikonfirmasi kembali sesudahnya. Tidak ada pelanggaran baru dari laporan.
- Pemeriksaan diff whitespace dua repository: PASS. Source/reference dan metadata
  laporan diperiksa; tidak ada perubahan pada dirty files yang sudah ada.
- Android build/lint/unit/device UAT, full backend/downstream suite, production/Play
  checks: **NOT RUN pada audit ini**. Angka build/test historis bukan hasil run ini.

Rekomendasi pertama **P1: implementasi foreground GPS dan focused A5 regression**, karena
ini memblokir fungsi absensi utama sekarang. Aman dikerjakan sebagai task lokal dengan
data sintetis; belum dilaksanakan karena permintaan saat ini adalah audit. Berikutnya
tutup A4/A6 lifecycle acceptance dan A7–A9 Mobile regression, lalu A10/A11 dan signed
A12 → A13 → A14. Kebijakan offline/retensi, scope tambahan, data nyata, signing,
distribusi dan produksi membutuhkan keputusan/otorisasi owner yang sesuai.
