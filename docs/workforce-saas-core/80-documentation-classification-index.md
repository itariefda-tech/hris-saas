# 80 - Documentation Classification Index

Tanggal audit: 2026-07-10

## Scope

Audit ini merapikan cara membaca dokumentasi Markdown repo tanpa memindahkan file fisik secara massal.

Tujuan:

- Membuat jalur baca awal untuk manusia dan agent sebelum coding.
- Mengklasifikasi dokumen root, `docs/`, `docs/workforce-saas-core/`, dan `docs_lama/`.
- Menentukan mana source of truth aktif dan mana arsip historis.
- Mengurangi risiko agent memulai dari dokumen lama atau membuat keputusan tanpa membaca guardrail.

## Output

Dokumen baru:

- `DOCS_START_HERE.md`
- `docs/README_DOCS_MAP.md`
- `docs/workforce-saas-core/80-documentation-classification-index.md`

## Classification Decision

### Root Repo

Root repo hanya untuk entry point utama:

- `README.md`
- `DOCS_START_HERE.md`
- `architecture.md`
- `SAAS_TRANSFORMATION_ROADMAP.md`
- `progress_updated_moudul_HRIS_Enterprise_outsource.md`

Dokumen root harus bisa menjawab pertanyaan:

- Produk ini apa?
- Saya mulai baca dari mana?
- Arsitektur besarnya apa?
- Roadmap/progress paling penting apa?

### Docs

`docs/` adalah area dokumentasi aktif lintas modul:

- UI/UX guardrail.
- TODO aktif.
- Documentation map.
- Architecture boundary spesifik.

### Workforce SaaS Core

`docs/workforce-saas-core/` tetap menjadi source of truth untuk:

- SaaS model.
- Tenant dan organization.
- Package dan module access.
- Role dan permission.
- Provisioning.
- Operational readiness.
- Enterprise outsource.
- Internal HO.
- Company Profile.
- Shift/work mode/payroll.

### Docs Lama

`docs_lama/` adalah archive/reference only. Dokumen lama boleh dibaca untuk konteks historis, tetapi tidak boleh mengalahkan keputusan aktif yang lebih baru.

## Agent Start Rule

Sebelum coding, agent harus membaca:

1. `DOCS_START_HERE.md`
2. `docs/README_DOCS_MAP.md`
3. Dokumen source of truth modul yang relevan.
4. File kode/template terkait.

Jika task menyentuh UI Admin Dashboard, agent wajib membaca:

- `docs/UI_UX_DEFAULT_ADMIN_DASHBOARD_RULES.md`
- `templates/dashboard/base.html`
- `static/css/dashboard.css`
- template admin existing yang paling mirip

## Why No Mass Move Yet

Mass move belum dilakukan karena:

- Banyak dokumen saling mereferensikan path lama.
- Roadmap fase sudah memakai urutan angka sebagai konteks historis.
- Moving tanpa link audit bisa membuat agent/test/catatan lama kehilangan rujukan.
- Index dan classification lebih aman sebagai langkah pertama.

Folderisasi fisik boleh dilakukan setelah ada audit link dan redirect/index yang memadai.

## Next Recommendation

Tahap berikutnya, jika ingin lanjut merapikan fisik:

1. Scan semua link Markdown antar dokumen.
2. Tentukan mapping file lama ke folder baru.
3. Move per kategori kecil, bukan semua sekaligus.
4. Update link.
5. Jalankan grep/link audit.
6. Simpan redirect/index di lokasi lama bila perlu.

## Status

Status: completed as documentation classification foundation.

Belum dilakukan:

- Move file fisik.
- Rename dokumen lama.
- Refactor isi roadmap lama.
