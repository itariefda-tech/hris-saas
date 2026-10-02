---
title: Organization
document_type: canonical
status: ACTIVE
module: organization
owner: organization
last_verified: 2026-09-03
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/legacy-documentation/organization/ORGANIZATION_DOMAIN.md
  - docs/90-ARCHIVE/completed-roadmaps/organization/ORGANIZATION_STRUCTURE_MANAGEMENT_ROADMAP.md
code_references:
  - services/organization.py
  - organization/
  - migrations/20260909_client_pic_site_access.sql
  - migrations/20260909_certificate_master.sql
  - templates/organization/clients/profile.html
  - templates/organization/locations/index.html
  - tests/test_organization_domain_routing.py
---

# Organization

Organization owns tenant-scoped units, job levels, grades, positions, certificate types, and chart relationships. `services/organization.py` is the extracted service boundary; admin routes/templates are consumers.

`positions.id` is the single canonical Jabatan/Position identity. Employee Employment
and active Assignment reference the same ID; their name fields are display and
compatibility projections only. Position changes use last-write-wins across authorized
entry points while preserving ended Assignment history.

Tenant Organization masters are strictly private. Tenant-facing reads require an exact
physical `tenant_id` match; legacy rows with `tenant_id IS NULL` are not shared defaults
and must never appear in a newly provisioned tenant. Create commands derive tenant scope
from the authenticated actor, while update, status, delete, parent, level, grade, and
reporting references fail closed when the target belongs to another tenant. A newly
provisioned tenant starts with empty Units, Job Levels, Grades, Positions, and Chart.

Employee employment may reference organization masters. Assignment/deployment owns client/site/project placement and must not be folded into organization hierarchy. All lookups and mutations require tenant scope and backend validation.

The Admin Approval Routing field-supervisor diagnostic reads Position `Reports To`
as a Position hierarchy and joins it with dated Assignment Site and Roster Group
membership to explain the Employee-to-DANRU relationship, stopping at the DANRU
Position. Without an effective Crew/DANRU, or for the DANRU's own request, it
recommends a scoped Superadmin/Manager Ops fallback. Its `READY` result only
describes source consistency; mandate and fallback recipient authorization are
not yet verified. Roster signatures do not participate in this diagnostic. See
`docs/06-EXECUTION/active-roadmaps/field-supervisor-employee-android.md` for the
phased mandate and Employee Android plan.

## Operational location terminology contract

For operational placement, `Site = Branch = Project`: they name the same physical or
operational location and resolve to one canonical `sites.id`. `Site`/`site_id` is the
only canonical term for new runtime fields, APIs, policy scope, roster, Attendance,
Assignment, and PKWT documents. `Branch`, `Project`, and `Penempatan` are accepted
only as display or compatibility aliases of that Site; they must never select a
different operational location.

`Client` remains a separate commercial/customer owner. The legacy `branches` and
`projects` tables and their distinct IDs remain compatibility metadata until a
separately approved data migration: they are not a second or third placement owner.
This contract does not redefine the Organization Structure unit type `BRANCH`, tenant
package labels such as `multi_branch`, bank branches, or a Work Information
project/division field; those have separate meanings outside operational placement.

Pada Site/Branch outsourcing, `client_id` adalah field parent komersial yang dapat
dikoreksi melalui Edit Site, bukan sekadar filter UI. Backend memvalidasi Client exact
tenant, menyimpan `sites.client_id` beserta label kompatibilitas `client_name`, dan
memindahkan binding Client akun koordinator bila akun tersebut tetap mengelola Site
yang sama. Client tenant lain atau koordinator milik Site lain tetap ditolak.

Employee Directory resolves a referenced `organization_unit_id` (or legacy-compatible
`department_id`) to the current tenant-scoped Organization Unit name at read time. A
rename of a Unit therefore appears on the next List Employee read without rewriting
Employment history; the stored `department_name` remains only as a fallback for legacy
Employment rows that have no valid Unit reference.

Client master hanya mewajibkan `Nama Client` pada Create dan Edit karena nama tersebut
adalah identity operasional untuk membentuk Site/Project. Nama legal, alamat, email dan
telepon kantor, PIC, jabatan/telepon PIC, serta catatan bersifat opsional dan dapat
dilengkapi atau dikosongkan kemudian. Client minimal tetap tenant-scoped, aktif secara
default, dan langsung tersedia sebagai parent pada sumber pilihan Site; duplicate name
guard tetap berlaku di tenant yang sama.

PIC Dashboard Client dimiliki oleh Client melalui `client_contacts`, bukan oleh form
atau record Site. Relasi `client_user_sites` memberi akses many-to-many: satu PIC dapat
mengelola satu atau beberapa Site milik Client yang sama, dan tiap Site dapat memiliki
PIC berbeda. HR Superadmin mengatur pilihan Site pada tab Contacts (PIC) di profil
Client; Client Admin tidak dapat memperluas scope Site miliknya sendiri. Dashboard
Client menyediakan pemilih Site hanya dari mapping aktif tersebut, dan seluruh guard
Site fail closed terhadap mapping. `users.site_id` serta `sites.pic_name`/`pic_email`
dipertahankan sebagai compatibility metadata, bukan authority akses baru. Migrasi
additive mengonsolidasikan email PIC Site legacy menjadi satu kontak Client dan seluruh
mapping Site yang cocok tanpa menghapus data legacy. Akun PIC baru memakai password
sementara acak yang ditampilkan sekali dan wajib diganti saat login pertama; fixed
default credential tidak digunakan oleh flow canonical ini.

Position is soft-deletable only when no active Employee employment and no child
Position reporting/parent relationship refers to it. Inactive or archived Position
records remain available for audit and reactivation in the master list, but are
excluded from Organization Chart totals and rendering.

Bulk Operations exposes Position as a contextual command, never as a free-text grid
cell. The server resolves an active exact-tenant `positions.id` and, when Department is
provided, verifies that Position belongs to that Department. Operational Employee
changes create canonical Movement Drafts through `EmployeeBulkMovementCoordinator`;
they do not update `position_name`, `job_title`, or `employee_employments` directly.
Draft-only readiness correction remains the existing List Employee inline editor.
Assignment replacement continues to synchronize the new active Assignment and current
Employment through the Position coordinator while ended Assignment labels remain
historical.

Master Sertifikat berada sebagai child section terakhir pada Organization Structure.
`certificate_types.id` adalah referensi tenant-scoped untuk kepemilikan sertifikat
Employee. Master menyimpan kode, nama, kategori, penyelenggara, tanggal pelaksanaan
default, model masa berlaku (`LIFETIME` atau `PERIOD` dalam bulan), catatan, status,
dan urutan. Nilai Employee tetap menyimpan snapshot nama/penyelenggara serta nomor,
tanggal aktual, tanggal kedaluwarsa aktual, dokumen, dan catatan, sehingga perubahan
nama master tidak menulis ulang bukti historis Employee. Master tenant lain dan master
nonaktif ditolak saat penambahan kepemilikan baru.

Status is `PARTIAL` because the service foundation and tests exist, while complete browser persistence/permission coverage is only asserted when the relevant flows are exercised.
