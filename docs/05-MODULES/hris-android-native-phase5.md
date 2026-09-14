---
title: HRIS Android Native Phase 5 Handoff
document_type: execution
status: ACTIVE
module: android-mobile
owner: mobile-program
last_updated: 2026-09-14
verified_against: docs/05-MODULES/android-mobile-blueprint.md
docs/06-EXECUTION/active-roadmaps/android-mobile-roadmap.md
---

# HRIS Android Native — Phase 5 Handoff

## 1. Status summary

Saat ini, native Android project `hris-android` belum ada di workspace ini. Yang benar-benar tersedia di repository HRIS adalah dokumentasi arsitektur dan roadmap mobile yang menjelaskan boundary, dependency, dan fase implementasi yang sudah map. Dengan kata lain, APK masih dalam proses pembuatan di repo terpisah, sementara backend HRIS lokal sudah terbukti dapat login dan masuk dashboard.

Status paling relevan yang dapat dipakai sebagai referensi saat ini:

- Backend HRIS lokal: berfungsi, login valid, dashboard dapat diakses
- Android native source: belum diworkspace ini, masih dalam proses build di repo terpisah
- Mobile API contract: backend foundation tersedia secara default-off
- A0 contract freeze: technically complete locally, external sign-off hold
- A1 backend mobile foundation: complete locally, default-off
- A2 repository foundation: separate Android repository created, outside current workspace
- A3 authentication + bootstrap: target implementation stage before app release
- A4 local data + sync engine: required before production attendance behavior
- A5 employee attendance: current stage of the native app roadmap that is the highest relevant target

## 2. Canonical source in this repo

Referensi authoritative yang digunakan untuk status Android native ini adalah:

- [docs/05-MODULES/android-mobile-blueprint.md](../05-MODULES/android-mobile-blueprint.md)
- [docs/06-EXECUTION/active-roadmaps/android-mobile-roadmap.md](../06-EXECUTION/active-roadmaps/android-mobile-roadmap.md)

Dokumen tersebut menjelaskan bahwa Android tidak boleh menjadi source of truth business rule. HRIS backend tetap satu-satunya otoritas domain. Android hanya bertanggung jawab atas presentasi, state lokal, credential management, durable sync, evidence capture, dan device-specific workflow.

## 3. Phase-by-phase status

### A0 — Discovery and Contract Freeze
Status: COMPLETE LOCALLY / EXTERNAL SIGN-OFF HOLD

Yang sudah jelas:

- batas mobile contract sudah dibahas
- auth/session lifecycle sudah dirumuskan
- scope V1 mobile dibatasi
- backend mobile API diperbolehkan sebagai adaptor, bukan sistem terpisah
- keputusan produk/legal/security untuk external release masih hold

### A1 — Backend Mobile Foundation
Status: COMPLETE LOCALLY / DEFAULT-OFF

Yang sudah ada:

- versioned mobile API foundation
- bootstrap endpoint
- capability projection
- device-session and token decision framework
- idempotency/receipt posture
- compatibility and default-off rule

Yang tidak diizinkan:

- production enablement
- deployment
- mobile auth yang mengubah web auth lifecycle

### A2 — Android Repository Foundation
Status: SEPARATE REPOSITORY EXISTS / NOT IN THIS WORKSPACE

Mother structure:

- private repository `itariefda-tech/hris-android`
- non-sensitive Compose shell foundation
- app metadata and build infrastructure
- no production configuration committed

### A3 — Authentication and App Bootstrap
Status: REQUIRED BEFORE FULL APP FUNCTIONALITY

Tujuan utama:

- login
- refresh token flow
- logout
- session revocation handling
- cached startup state
- role-aware navigation

Aturan penting:

- tidak menggunakan session cookie web sebagai emulasi mobile auth
- token harus disimpan aman dan tidak dicetak ke log
- user identity tidak boleh diturunkan dari email saja

### A4 — Local Data and Sync Engine
Status: REQUIRED BEFORE A5 ATTENDANCE

Tujuan utama:

- Room/local cache
- outbox state machine
- retry and replay logic
- process kill/reboot tolerance
- connection recovery

A4 adalah pengaman penting sebelum attendance atau mutasi nyata di Android aktif.

### A5 — Employee Attendance
Status: TARGET/PHASE 5 COMPLETED IN ROADMAP LOGIC; PRODUCTION CANDIDATE ONLY AFTER GATES PASS

Fase ini menargetkan:

- today/home readiness
- foreground location
- selfie/camera capture
- attendance check-in/check-out
- pending/verified receipt states
- recent history
- permission and retry/error states

Batas keamanan penting:

- Android tidak boleh menambah business rule sendiri
- Attendance tetap mewakili canonical server truth
- server receipt merupakan final fact
- tidak boleh ada local success yang menganggap sinkronisasi berhasil tanpa server acceptance

## 4. What is already proven in the local HRIS backend

Kita sudah membuktikan backend HRIS lokal berfungsi dengan login valid untuk user staging:

- username: `ariefda80@gmail.com`
- password: `coba1234`

Hasil verifikasi lokal yang sudah dijalankan:

- login API sukses
- response status 200
- message login berhasil
- redirect dashboard/admin valid
- user masuk ke dashboard onboarding tanpa error

Ini penting karena untuk Android UAT, target backend yang dipanggil oleh app harus menunjuk ke server lokal yang benar, bukan ke `localhost` atau `127.0.0.1` dari perangkat Android.

## 5. Mandatory IP and device rule for local testing

Untuk pengujian di Redmi, device Android tidak bisa memanggil `127.0.0.1` ke dirinya sendiri.

Wajib menggunakan IP LAN PC, misalnya:

- `http://192.168.1.111:5000`

Atau IP yang benar sesuai jaringan laptop Windows dan Android.

Aturan implementasi yang aman:

- backend server harus di-host di mesin Windows lokal
- Android app harus di-configure ke IP LAN PC, bukan `localhost`
- untuk staging local, HTTP biasanya dipakai sementara jika belum ada HTTPS local certificate
- jika app menegakkan `cleartextTraffic`/network security, pastikan setting lokal diizinkan untuk dev/staging

## 6. Handoff for the native app when APK is ready

Ketika APK sudah selesai dibuat, langkah penempatan dan validasi yang wajib adalah:

1. Pastikan backend lokal masih running.
2. Tentukan IP LAN PC yang dapat dijangkau Redmi.
3. Set base URL app ke `http://<PC_LAN_IP>:5000`.
4. Build/install APK ke Redmi via ADB.
5. Login dengan user staging yang telah terbukti valid.
6. Verifikasi masuk ke dashboard/admin tanpa error.
7. Pastikan semua request mobile API mengikuti `X-Mobile-API-Version` dan contract yang benar.
8. Jangan menganggap app “berhasil” hanya karena layar login tampil; yang valid adalah server acceptance, session, dan navigasi berikutnya.

## 7. Current risk and remaining gap

Gap yang masih hidup saat ini:

- native source tidak ada di repo saat ini
- APK belum siap/tersedia untuk instalasi
- mobile app belum terhubung ke backend yang benar sampai base URL di-set ke LAN IP yang valid
- A3–A5 masih membutuhkan real integration proof dan device-level validation

Kondisi ini berarti status yang benar adalah:

- backend HRIS siap untuk UAT lokal
- Android native build belum masuk stage verifikasi penuh
- phase 5 roadmap sudah ditetapkan secara arsitektur, tapi implementasi native belum selesai di project yang sedang dibuat

## 8. Recommended next actions

1. Selesaikan build APK `hris-android` di repo terpisah.
2. Instal APK ke Redmi dengan ADB.
3. Set base URL ke IP LAN PC.
4. Uji login dengan `ariefda80@gmail.com` / `coba1234`.
5. Pastikan login sukses dan masuk dashboard.
6. Setelah login valid, lanjutkan ke flow A3/A4 dan A5 sesuai roadmap.
7. Jangan memajukan beyond Phase 5 tanpa validasi server acceptance dan device-level evidence.

## 9. Conclusion

Dokumen ini adalah ringkasan read-friendly dari state Android native sampai Phase 5.

Yang sudah jelas:

- backend HRIS sudah mencapai readiness yang cukup untuk validasi local login
- Android roadmap sudah map jelas sampai A5
- project native masih belum hadir di workspace ini, jadi semua implementasi native harus mengikuti contract yang ada di blueprint dan roadmap
- prioritas segera saat APK ready adalah konfigurasi IP LAN dan install ke Redmi, bukan menambahkan feature baru

Semua keputusan di atas merujuk pada dokumentasi canonical di repository ini, bukan pada asumsi pribadi atau app build yang belum tersedia.
