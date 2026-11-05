---
title: PKWT
document_type: canonical
status: ACTIVE
module: pkwt
owner: hr-contracts
last_verified: 2026-09-22
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/superseded-audits/hr/pkwt/PKWT_CURRENT_STATE_AUDIT.md
  - docs/90-ARCHIVE/completed-roadmaps/hr/pkwt/PKWT_IMPLEMENTATION_ROADMAP.md
code_references:
  - services/pkwt.py
  - services/pkwt_pdf.py
  - templates/documents/pkwt_2026_template.json
  - migrations/20260721_pkwt_domain.sql
  - tests/test_pkwt_domain.py
  - tests/test_pkwt_pdf.py
---

# PKWT

PKWT owns fixed-term employment contract data, validation, audit trail, document-related contract fields, and its Employee relationship. The active service is `services/pkwt.py`; explicit persistence is defined by `migrations/20260721_pkwt_domain.sql`.

The PKWT create form and list are presented together in the `PKWT` parent binder inside
the HR Management sidebar child `Assignment`. This navigation placement does not merge
PKWT with Assignment at the domain or persistence layer.

Daftar PKWT provides a separate `Aksi` column for PDF export with a dedicated PDF badge icon. The PDF layout and
typography strictly follow the approved reference draft
`docs/08-REFERENCE/PKWT/DRAFT PKWT_2026.docx` and `DRAFT PKWT_2026-1.pdf` packaged via
`templates/documents/pkwt_2026_template.json`, featuring calibrated A4 margins (20 mm),
Calibri typography (with fail-safe fallback), clean tabular colon alignment for party
identities and assignment particulars, hanging-indented list clauses across all 18
articles, running single-line company footer matching the reference draft, and compact two-column signature block
matching the exact canonical 8-page document flow. Employee name, KTP, address, Assignment
Site and Position, and PKWT number/dates come from their canonical owners. The operator
enters the Rupiah wage for each export. It is validated as a positive whole amount,
included in the generated PDF and its document snapshot, and does not create a second
salary field on the PKWT record. The company representative is fixed as Alkahfi
Leonardi, HR Manager. Generated PDFs use private generated-document storage and the
export/download endpoints enforce PKWT permission plus tenant and selected Site scope.

Project Workspace also exposes the same PKWT owner through the contextual route
`/dashboard/admin/projects/<site_id>/pkwt` (with the existing workforce shortcut kept as
an alias). Its employee and Assignment selectors, list API, detail API, transitions, and
document endpoints carry the selected `project_site_id`; the server resolves that value
against the authorized tenant and canonical `assignments.site_id` before reading or
writing. The Project Workspace remains an orchestration/context layer and does not create
a second PKWT writer.

Pada Project Workspace, PKWT memakai shell visual Project yang sama: ringkasan KPI
kontrak, panel authoring, filter daftar, detail, dan tabel horizontal. Label konteks
memakai Project tanpa mengubah kontrak API, scope `project_site_id`, atau owner
persistensi PKWT.

Status is `PARTIAL`: service/migration/test foundations exist; import, notification, document, and UI claims must be verified against runtime consumers before expansion.

Assignment convergence Phase E membekukan `employees.id` sebagai identitas legal
PKWT. `employee_contracts.employee_id` harus sama persis dengan
`assignments.employee_id`; email dan `employee_user_id` tidak boleh menjadi fallback.
Assignment menyimpan relasi Employee ke Client dan Site, bukan batas tanggal PKWT.
Rentang `start_date`/`end_date` PKWT adalah acuan kontrak dan hanya divalidasi agar
tanggal akhir tidak mendahului tanggal mulai. Create, edit, dan aktivasi tidak
mensyaratkan `employee_employment_periods`, sehingga migrasi PKWT sumber dapat dilakukan
sebelum riwayat periode Employee dilengkapi. Employment Period dipakai untuk memisahkan
ringkasan riwayat bila tersedia, bukan sebagai prasyarat kontrak. User account tidak
diperlukan untuk identitas legal PKWT dan tetap menjadi concern login/Attendance terpisah.

Draft dapat diedit dan dihapus permanen sebelum aktivasi; penghapusan draft juga
menghapus audit draft dan PDF yang dihasilkan untuk draft tersebut. Setelah aktif,
kontrak masih dapat diedit pada nomor, tanggal, dan catatan, tetapi penempatan
Assignment-nya tetap. Kontrak aktif tidak dapat dihapus; transisi yang tersedia adalah
mengakhiri kontrak. Kontrak yang sudah berakhir tidak dapat diedit lagi.

Contract tersebut ikut lulus combined Phase F regression/local UAT tanpa mengubah
PKWT menjadi account-dependent atau melonggarkan identitas Employee yang exact.

## Terminology contract for operational placement

PKWT exposes `site-branch-project.v1`. For an Assignment-backed PKWT,
`Site = Branch = Project = Penempatan`: all four labels resolve to the same canonical
`assignments.site_id` and Site name. `Client` is displayed separately and is not a
Project alias. The API keeps `assignment.project` and `assignment.placement` as
compatibility output aliases, but both carry the canonical Site name; new consumers
must use `assignment.site_id` and `assignment.site`. The generated PKWT document and
workspace use the label `Site / Branch / Project`.

This contract is limited to operational placement. It does not merge legacy
`branches`/`projects` tables, Organization Structure `BRANCH`, or Work Information
project/division fields; changing those persistence meanings requires a separately
approved data migration.

Evidence: [Assignment downstream Phase E](../08-REFERENCE/assignment/ASSIGNMENT_DOWNSTREAM_PHASE_E.md)
dan [Assignment completion Phase F](../08-REFERENCE/assignment/ASSIGNMENT_PHASE_F_COMPLETION.md).

## Riwayat PKWT per Employee

Daftar PKWT menampilkan jumlah seluruh record PKWT yang belum dihapus, termasuk
`DRAFT` dan `CANCELLED`, serta akumulasi hari kalender unik dari tanggal kontrak
lengkap selain `DRAFT`. Ringkasan dikelompokkan per `employee_employment_periods`; PKWT pada periode
rehire baru tidak menambah hitungan atau durasi periode sebelumnya. Kontrak lengkap
dipetakan berdasarkan rentang tanggal yang berada dalam satu periode. Draft yang belum
memiliki tanggal kontrak lengkap dipetakan memakai tanggal mulai, tanggal perjanjian,
atau tanggal record dibuat, berurutan. Record tanpa periode yang dapat dipetakan tetap
terlihat dalam kelompok tanpa periode. Rentang bertumpuk dihitung sekali; jeda
antar-kontrak tidak dihitung sebagai masa PKWT. Ringkasan tetap mengikuti scope daftar
yang diizinkan (tenant pada daftar global, atau Site terpilih pada Project Workspace).
Label tahun/bulan adalah perkiraan; tooltip menyajikan hari akumulasi tepat. Ini
informasi riwayat, bukan keputusan PHK/rehire atau penetapan kepatuhan hukum otomatis.
Batas PKWT berbasis jangka waktu dan perpanjangannya merujuk pada PP 35/2021 Pasal 8
([sumber resmi JDIH BPK](https://peraturan.bpk.go.id/Home/Download/154582/PP%20Nomor%2035%20Tahun%202021.pdf)).
