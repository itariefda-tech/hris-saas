---
title: "Tutorial Prompt Audit Menyeluruh"
document_type: reference
status: ACTIVE
module: repository
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references: []
---

> Reference only. Canonical module documentation and accepted ADRs take precedence.

# Tutorial Prompt Audit Menyeluruh

Gunakan prompt berikut untuk melakukan audit modul secara full-stack dan end-to-end. Ganti `[NAMA MODUL]` dengan modul yang akan diperiksa.

```text
Lakukan audit menyeluruh dan end-to-end pada modul [NAMA MODUL].

Audit tidak boleh hanya berdasarkan pembacaan source code, pencarian selector,
syntax check, unit test, atau response API. Semua flow utama wajib direproduksi
melalui browser pada aplikasi yang benar-benar berjalan.

Cakupan wajib:

1. UI dan DOM nyata
   - Klik seluruh tombol, tab, dropdown, modal, filter, pagination, dan menu aksi.
   - Pastikan setiap klik menghasilkan respons yang terlihat.
   - Periksa selector, event listener, event delegation, duplicate initialization,
     stale DOM, elemen hidden, z-index, overflow, pointer-events, dan stacking context.
   - Uji setelah tombol atau modal berada pada container/layout yang berbeda.
   - Pastikan modal independen dari card, tabel, filter, dan area overflow.
   - Periksa browser console untuk JavaScript error dan network panel untuk request gagal.

2. End-to-end workflow
   - Jalankan flow dari UI → JavaScript → route/API → service → database
     → response → perubahan UI.
   - Jangan menganggap flow berhasil hanya karena endpoint atau handler tersedia.
   - Setelah mutation, verifikasi database dan row/status UI benar-benar berubah.

3. Positive dan negative cases
   - Uji input valid, field wajib kosong, format salah, permission tidak cukup,
     data tidak ditemukan, duplicate click, double submit, dan server error.
   - Setiap kegagalan harus menampilkan pesan yang jelas; tidak boleh diam,
     blinking, modal tertutup, atau hanya menghasilkan console error.

4. Reload dan lifecycle browser
   - Uji normal reload, hard refresh, BrowserSync/hot reload, back-forward navigation,
     serta script yang mungkin diinisialisasi ulang.
   - Pastikan listener tidak hilang atau terpasang ganda.
   - Pastikan cache asset tidak membuat UI memakai JavaScript versi lama.

5. Layout dan responsive
   - Uji desktop dan mobile.
   - Uji row tabel pertama dan terakhir, halaman kosong, data panjang, scroll horizontal,
     modal panjang, dropdown dekat batas layar, serta container overflow.
   - Pastikan action tidak terpotong dan tetap bisa diklik.

6. RBAC dan tenant isolation
   - Uji menggunakan akun requester, approver, applier, admin tanpa permission,
     dan tenant berbeda.
   - Pastikan tombol, route, data, dan action konsisten dengan permission backend.

7. Data dan integrasi
   - Lacak setiap field input sampai column/database atau service pemiliknya.
   - Temukan mock, demo, orphan field, duplicate domain, raw text yang seharusnya
     master ID, route mati, serta data yang tampil tetapi tidak tersimpan.
   - Verifikasi ulang data setelah reload halaman.

8. Traceability dan integritas lintas layer
   - Buat matriks untuk setiap flow utama dengan rantai:
     UI action → JavaScript handler → HTTP method → endpoint URL → Flask route name
     → permission guard → service/domain owner → repository/query → tabel/column
     → response contract → perubahan UI → persistence setelah reload.
   - Beri status setiap mata rantai: connected, orphan, missing, duplicate, mock,
     inconsistent, atau unverified.
   - Temukan logic putus: tombol tanpa handler, handler tanpa request, request tanpa
     route, route tanpa service, service tanpa persistence, response yang tidak
     digunakan UI, dan data tersimpan yang tidak pernah ditampilkan.
   - Periksa endpoint GET, POST, PUT/PATCH, dan DELETE yang diperlukan. Identifikasi
     method yang hilang, tidak simetris, salah URL, salah status code, atau memiliki
     request/response contract berbeda dari pemanggilnya.
   - Inventarisasi seluruh pemanggilan `url_for()`, nama blueprint/route, hard-coded
     URL, API base pada dataset, dan pemanggilan `fetch`. Pastikan semuanya resolve
     ke route terdaftar dan tidak menghasilkan route name not found atau HTTP 404/405.
   - Temukan orphan route yang tersedia tetapi tidak pernah dipanggil, endpoint yang
     dipanggil tetapi tidak tersedia, template/partial yang tidak pernah dirender,
     JavaScript/CSS yang tidak pernah dimuat, serta tabel/column yang tidak mempunyai
     reader atau writer yang sah.
   - Temukan mock, demo, placeholder, hard-coded response, fallback sukses palsu,
     data sintetis, TODO/FIXME, dan default yang menyamarkan integrasi gagal.
   - Pastikan setiap label integrasi menunjukkan proses nyata. Label seperti synced,
     integrated, processed, sent, approved, atau active tidak boleh digunakan bila
     hanya marker lokal tanpa downstream action.
   - Identifikasi duplicate domain owner: dua route/service/query yang mengatur state
     bisnis sama dengan aturan berbeda. Tentukan satu canonical owner dan tandai jalur
     lain sebagai adapter yang konsisten atau duplikasi yang harus ditutup.
   - Periksa duplikasi nama field, status, enum, route, table, dan konsep bisnis yang
     mempunyai arti berbeda atau menghasilkan side effect berbeda.
   - Bandingkan validation, normalization, permission, transaction boundary, dan
     error handling pada Create, Read, Update, Submit, Approve, Apply, Cancel,
     Delete/Archive, Import, Export, serta background job.

9. Audit schema, kontrak, dan lifecycle data
   - Cocokkan field UI dengan payload API, validator, parameter service, column
     database, serializer response, dan renderer UI.
   - Temukan field yang dikirim tetapi diabaikan, field tersimpan tetapi tidak dibaca,
     field response yang tidak digunakan, column tanpa source, serta value yang
     berubah nama atau tipe pada layer berbeda.
   - Periksa foreign key atau master ID, tenant ownership, soft delete, active flag,
     effective date, status transition, audit actor/timestamp, dan transaction rollback.
   - Pastikan operasi multi-domain atomik atau mempunyai compensating action yang jelas.
   - Pastikan jalur gagal tidak meninggalkan partial state, status sukses palsu,
     duplicate row, assignment aktif ganda, atau data yang tidak dapat dipulihkan.

10. Route dan endpoint inventory
   - Daftar seluruh endpoint modul beserta HTTP method, route name, caller, permission,
     request schema, response schema, service owner, dan status implementasi.
   - Cocokkan frontend caller terhadap daftar route Flask aktual, bukan berdasarkan
     perkiraan nama atau dokumentasi lama.
   - Uji endpoint sukses, validation error, unauthorized, forbidden, not found,
     method not allowed, conflict/idempotency, dan internal error.
   - Pastikan endpoint list/detail/create/update/action/history/export/import yang
     dibutuhkan flow tersedia dan tidak ada kehilangan endpoint GET atau API detail.
   - Tandai endpoint tanpa consumer, consumer tanpa endpoint, method mismatch,
     duplicate endpoint, deprecated endpoint yang masih dipanggil, dan route shadowing.

11. Regression otomatis
   - Tambahkan browser/E2E test yang benar-benar melakukan klik dan submit.
   - Test minimal:
     buka halaman → klik Create → modal terlihat → isi form → Save
     → API berhasil → row tampil → reload → data tetap ada.
   - Static assertion boleh digunakan sebagai tambahan, bukan bukti utama.
   - Bug yang ditemukan wajib memiliki regression test sebelum dinyatakan selesai.

Ketentuan pembuktian:

- Dilarang menyatakan tombol atau modal berfungsi hanya karena selector dan event
  handler ditemukan di source.
- Keberhasilan wajib dibuktikan dengan klik browser nyata dan assertion bahwa modal
  menjadi visible.
- Dilarang menyatakan mutation berhasil hanya berdasarkan response API. Verifikasi
  perubahan UI, database, dan persistence setelah reload.

Output audit:

- Catat temuan pada file Markdown baru.
- Untuk setiap temuan tuliskan severity, bukti reproduksi, akar masalah,
  rantai traceability terdampak, komponen terdampak, dan rekomendasi.
- Bedakan status: confirmed, suspected, false positive, dan fixed.
- Bedakan kategori: orphan, missing, duplicate, mock/demo, inconsistent,
  broken logic, security/RBAC, data integrity, UX/runtime, dan performance.
- Sertakan route/endpoint inventory dan matriks traceability pada laporan.
- Untuk orphan atau duplikasi, jangan langsung menghapus. Buktikan consumer, writer,
  reader, dependency, compatibility, dan data production terlebih dahulu.
- Jangan menyatakan modul siap hanya karena unit test lulus.
- Status “siap uji/siap pakai” hanya boleh diberikan setelah browser E2E,
  API, database verification, RBAC, negative cases, dan responsive test lulus.

Setelah audit:

- Implementasikan hanya temuan confirmed secara bertahap.
- Jalankan regression pada setiap tahap.
- Berhenti pada checkpoint dan berikan daftar skenario yang perlu saya uji manual.
- Jangan memperluas feature di luar modul tanpa temuan blocker yang nyata.
```

## Versi Perintah Ringkas

```text
Audit modul [NAMA MODUL] secara full-stack dan browser end-to-end.
Gunakan cakupan audit menyeluruh yang meliputi UI/DOM nyata, network, backend,
database, RBAC, hot reload, responsive, negative cases, persistence, route/endpoint
inventory, serta traceability UI → JavaScript → API → route → service → database → UI.
Cari secara eksplisit orphan, mock/demo, logic putus, endpoint GET/API yang hilang,
HTTP method mismatch, route name tidak ditemukan, kontrak inkonsisten, dan duplicate
domain owner.
Static source test tidak boleh dijadikan bukti utama.
Rekam temuan ke MD, implementasikan hanya confirmed findings, tambahkan E2E
regression untuk setiap bug, lalu berhenti agar saya dapat menguji manual.
```

## Checklist Sebelum Audit Dinyatakan Selesai

- Browser benar-benar membuka halaman aplikasi yang sedang berjalan.
- Semua tombol dan modal kritis diklik secara nyata.
- Browser console tidak memiliki error yang menghentikan flow.
- Request network mencapai endpoint yang benar.
- Seluruh `url_for`, route name, hard-coded URL, dan `fetch` resolve dengan benar.
- Route/endpoint inventory sudah dicocokkan dengan caller aktual.
- Tidak ada endpoint GET/action wajib yang hilang atau method mismatch.
- Matriks traceability setiap flow kritis lengkap sampai persistence setelah reload.
- Orphan route, field, template, asset, table, dan column sudah diidentifikasi.
- Mock/demo/fallback sukses palsu sudah diidentifikasi dan dibuktikan.
- Logic putus serta response yang tidak digunakan UI sudah diperiksa.
- Duplicate domain owner dan aturan status yang bertentangan sudah diperiksa.
- Response API sesuai dengan perubahan pada database.
- UI berubah setelah mutation tanpa menampilkan status palsu.
- Data tetap benar setelah halaman di-reload.
- Error validation, permission, dan server tampil jelas kepada pengguna.
- Akun dengan role berbeda telah diuji.
- Tenant lain tidak dapat membaca atau mengubah data.
- Desktop, mobile, overflow, dan batas layar telah diperiksa.
- Hot reload tidak menggandakan atau menghilangkan event listener.
- Setiap bug confirmed mempunyai regression test.
- Temuan, perbaikan, risiko tersisa, dan skenario uji manual sudah direkam.
