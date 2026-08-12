---
title: "80 - Documentation Classification Index"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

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
- `docs/90-ARCHIVE/legacy-documentation/README_DOCS_MAP.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/80-documentation-classification-index.md`

## Classification Decision

### Root Repo

Root repo hanya untuk entry point utama:

- `README.md`
- `DOCS_START_HERE.md`
- `docs/90-ARCHIVE/legacy-documentation/root-architecture.md`
- `docs/90-ARCHIVE/completed-roadmaps/SAAS_TRANSFORMATION_ROADMAP.md`
- `docs/07-EVIDENCE/regression-reports/progress_updated_moudul_HRIS_Enterprise_outsource.md`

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
2. `docs/90-ARCHIVE/legacy-documentation/README_DOCS_MAP.md`
3. Dokumen source of truth modul yang relevan.
4. File kode/template terkait.

Jika task menyentuh UI Admin Dashboard, agent wajib membaca:

- `docs/90-ARCHIVE/legacy-documentation/ui-ux/UI_UX_DEFAULT_ADMIN_DASHBOARD_RULES.md`
- `templates/dashboard/base.html`
- `static/css/dashboard.css`
- template admin existing yang paling mirip

## Physical Classification Follow-up

Pemindahan dokumen non-core dari root telah dilakukan secara bertahap setelah:

- mapping domain ditentukan;
- referensi path aktif diperiksa dan diperbarui;
- root dibatasi pada entry point utama;
- dokumen bernomor workforce core dipertahankan agar urutan historis tidak berubah.

Folder aktif yang ditambahkan mencakup `docs/attendance-payroll/`, `docs/audits/`,
`docs/employee/nip/`, `docs/hr/pkwt/`, `docs/shift/`, dan `docs/ui-ux/`.

## Status

Status: completed, termasuk klasifikasi fisik dokumen non-core dan pembaruan path aktif.

Dokumen workforce core bernomor tidak dipindahkan atau di-rename karena urutannya
merupakan bagian dari histori keputusan.
