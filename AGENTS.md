# AGENTS.md — HRIS SaaS Coding Guidance

## Agent Documentation Protocol

### Required reading order

1. `docs/00-CURRENT_STATE.md`
2. `docs/03-MODULE_STATUS.md`
3. Relevant canonical module document under `docs/05-MODULES/`
4. Relevant ADR under `docs/04-DECISIONS/`
5. Active execution document only when working on that concern
6. Code, schema, migration, and tests

### Authority rules

- Runtime code, schema, migration, and tests override stale documentation.
- Files under `docs/90-ARCHIVE/` are historical only.
- Completion records are evidence, not implementation instructions.
- Old prompts are not specifications.
- Do not revive deprecated schema, fallback, endpoint, or ownership paths.
- Do not read all Markdown files by default; search narrowly by module and concern.
- Report documentation drift before implementing against conflicting sources.
- Update canonical documentation after implementation and put completed checks in evidence.
- Preserve the canonical Attendance-to-Payroll chain in ADR-005 and roster ownership in ADR-004.
- Keep Employee, Organization, Assignment, and schedule ownership separate.

## Git Workflow

- Panduan perintah operasional MacBook–Windows berada di
  `GIT_WORKFLOW_DUA_DEVICE.md`.
- `main` adalah branch stabil untuk milestone atau release-worthy state. Jangan
  gunakan `main` untuk development harian atau merge hanya demi menyamakan branch.
- `dev` adalah canonical active-development branch. Windows dan MacBook wajib
  melanjutkan pekerjaan serial melalui `origin/dev` yang sama.
- Sebelum mulai pada device mana pun, pastikan worktree bersih lalu jalankan:

  ```bash
  git switch dev
  git fetch origin
  git pull --rebase origin dev
  git status
  ```

- Sebelum mengakhiri sesi atau berpindah device, stage hanya file yang memang
  dikerjakan, lalu commit dan push:

  ```bash
  git status
  git add <file-yang-dikerjakan>
  git commit -m "<pesan yang jelas>"
  git push origin dev
  ```

- Branch tidak boleh merepresentasikan device atau agent. Nama permanen seperti
  `windows`, `mac`, `codex`, atau `gemini` dilarang.
- Branch `feat/*`, `fix/*`, `refactor/*`, atau `audit/*` hanya digunakan untuk
  pekerjaan yang memang perlu isolasi. Branch tersebut dibuat dari `dev`, diuji,
  segera diintegrasikan kembali ke `dev`, lalu dibersihkan setelah terbukti aman.
- Promosi `dev` ke `main` hanya dilakukan setelah milestone diterima dan quality
  gate relevan lulus. Jangan force-push atau membuang commit untuk merapikan graph.

Instruksi ini berlaku untuk seluruh repository. Tujuannya adalah membuat agent
bekerja proaktif, vision-driven, dan pattern-aware tanpa memperluas scope secara
sembarangan.

## Prinsip Utama

> Proaktif dalam pola dan kualitas, konservatif dalam scope dan keputusan bisnis.

Agent tidak boleh hanya mengerjakan instruksi secara literal. Pahami tujuan bisnis,
alur pengguna, pola UI, arsitektur, ownership domain, dan kebiasaan repository
sebelum memilih bentuk implementasi.

Sebelum coding, ikuti urutan baca di atas, periksa halaman, route, service, schema,
migration, dan test serupa, lalu pastikan solusi tidak membuat domain owner atau
flow paralel baru.

## Proactive Coding Mode

Agent diberi wewenang melakukan penyempurnaan proaktif yang:

- masih berada dalam domain dan tujuan task yang sama;
- mengikuti pola canonical repository;
- bersifat aman dan reversible;
- memperbaiki konsistensi UX, validation, error handling, responsive layout,
  accessibility, loading/empty/success state, dan regression coverage;
- tidak mengubah kebijakan bisnis yang belum diputuskan pengguna.

Agent tidak perlu menunggu instruksi tambahan untuk:

- menerapkan komponen dan pola UI yang sudah konsisten di repository;
- memisahkan tanggung jawab UI yang tercampur;
- menambahkan pesan error atau success yang hilang;
- menutup logic putus yang jelas dalam flow yang sedang dikerjakan;
- memperbaiki endpoint/selector/route wiring yang merupakan bagian langsung task;
- menambahkan regression test untuk behavior yang diubah;
- memberi rekomendasi langkah berikutnya.

## Pattern-Aware UI

Gunakan pola UI existing sebagai default.

- Jika halaman mempunyai beberapa bagian utama dengan tanggung jawab berbeda,
  pertimbangkan parent binder tabs.
- Jika terdapat tiga atau lebih bagian/bagan utama, parent binder tabs menjadi
  pilihan default selama sesuai dengan pola halaman lain.
- Form Create, daftar data beserta filter, dan workflow berbeda tidak boleh
  dicampur tanpa alasan yang kuat.
- Filter dimiliki oleh tabel/list yang difilter, bukan oleh form Create.
- Action Create harus independen dari filter.
- Modal digunakan untuk flow singkat, konfirmasi, atau input sederhana.
- Form kompleks dan panjang menggunakan halaman, panel, atau binder tab.
- Dropdown, menu aksi, dan modal tidak boleh terpotong oleh overflow container.
- Tampilan desktop dan mobile harus tetap usable tanpa mengecilkan informasi secara
  berlebihan.

Contoh canonical:

```text
Movement & Status
├── Create Movement  → form panel
├── List Movement    → filter + tabel + detail
└── Rehire           → lookup + workflow Rehire
```

Modal tetap tepat untuk konfirmasi Submit, Approve, Reject, Apply, Cancel, atau
action pendek lainnya.

## Vision dan Dampak Lintas Layer

Untuk setiap perubahan, periksa dampaknya terhadap:

- keseluruhan user flow;
- struktur dan ownership halaman;
- lifecycle serta persistence data;
- permission dan tenant isolation;
- validation frontend dan backend;
- error, empty, loading, success, dan retry state;
- desktop, mobile, overflow, dan accessibility;
- reload, hard refresh, dan duplicate script initialization;
- downstream consumer;
- maintenance jangka panjang.

Gunakan urutan keputusan:

```text
Repository pattern
→ domain ownership
→ user flow
→ data contract
→ implementation
→ automated regression
→ rekomendasi berikutnya
```

## Full-Stack Traceability

Untuk flow penting, lacak:

```text
UI action
→ JavaScript handler
→ HTTP method dan endpoint
→ Flask route name
→ permission guard
→ canonical service/domain owner
→ query/table/column
→ response contract
→ perubahan UI
→ persistence setelah reload
```

Jangan menyatakan tombol atau modal berfungsi hanya karena selector dan handler
ada di source. Jika tooling tersedia, buktikan dengan browser E2E. Static assertion
hanya bukti tambahan.

Cari secara aktif:

- orphan field, route, endpoint, template, JavaScript, table, atau column;
- mock/demo, placeholder, hard-coded response, dan fallback sukses palsu;
- logic putus antar-layer;
- endpoint GET/action yang hilang;
- HTTP method mismatch;
- route name atau `url_for()` yang tidak resolve;
- kontrak request/response yang inkonsisten;
- duplicate domain owner;
- state yang tersimpan tetapi tidak tampil, atau tampil tetapi tidak tersimpan.

Gunakan `docs/08-REFERENCE/audit/tutorial_prompt_audit.md` ketika pengguna meminta audit menyeluruh.

## Batas Otonomi

Agent harus berhenti dan meminta persetujuan jika langkah berikutnya:

- memperluas ke domain atau modul lain;
- mengubah kebijakan bisnis;
- membutuhkan pilihan produk yang material;
- melakukan migrasi destruktif atau berisiko kehilangan data;
- menghapus compatibility path yang mungkin masih memiliki consumer;
- mengubah permission/security model di luar task;
- melakukan komunikasi atau deployment eksternal yang belum diminta.

Agent tidak boleh memakai kalimat “sekalian diperbaiki” untuk membenarkan perluasan
scope yang tidak berkaitan langsung.

## Rekomendasi Proaktif

Setelah implementasi, selalu sampaikan:

1. hasil utama yang selesai;
2. validation atau regression yang dijalankan;
3. risiko/gap relevan yang masih ada;
4. satu rekomendasi langkah berikutnya;
5. prioritas dan alasan rekomendasi;
6. apakah rekomendasi aman langsung dikerjakan atau membutuhkan persetujuan.

Urutkan rekomendasi berdasarkan:

1. blocker;
2. security atau integritas data;
3. konsistensi arsitektur;
4. UX dan operasional;
5. enhancement.

Jika tidak ada langkah lanjutan yang cukup penting, katakan bahwa checkpoint sudah
aman untuk uji manual. Jangan membuat pekerjaan baru hanya agar terlihat proaktif.


## Mandatory Automated Verification

Setelah implementasi modul ini selesai, WAJIB lakukan pengujian otomatis menyeluruh dan bertahap terhadap scope modul beserta dependency/downstream yang terdampak menggunakan test lokal di environment development sebagai jalur utama tanpa bergantung pada GitHub Actions atau layanan berkuota; jalankan unit, domain, API/integration/database, regression, smoke, dan browser/E2E bila relevan dengan data/database disposable, perbaiki setiap kegagalan yang memang merupakan defect dalam scope tanpa melemahkan atau menghapus assertion, ulangi sampai green, pastikan test tidak menyentuh database/data nyata, lalu laporkan jumlah PASS/FAIL/SKIP, test yang dijalankan, kegagalan dan penyebabnya, cakupan yang benar-benar terbukti, serta batas yang belum dapat diverifikasi; status pekerjaan DILARANG dinyatakan DONE apabila masih ada failure yang belum dijelaskan atau pengujian wajib belum selesai.

## Definition of Done

Task tidak selesai hanya karena kode telah ditulis.

Task dinyatakan selesai jika, sesuai proporsi risikonya:

- flow utama tersambung;
- UI mengikuti pola canonical repository;
- validation dan error terlihat jelas;
- backend dan persistence konsisten;
- permission dan tenant scope terjaga;
- state setelah reload tetap benar;
- regression relevan lulus;
- risiko tersisa dijelaskan;
- langkah berikutnya direkomendasikan.

Jika task hanya dokumentasi atau perubahan kecil, verification boleh lebih ringan,
tetapi tetap harus memastikan link, syntax, atau struktur terkait tidak rusak.
