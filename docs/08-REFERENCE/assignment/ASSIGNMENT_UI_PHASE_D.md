---
title: Assignment Phase D Employee-Owned UI and API Integration
document_type: reference
status: ACTIVE
module: assignment
concern: assignment-employee-selector-api-integration
owner: assignment
last_verified: 2026-08-24
verified_against_commit: worktree
supersedes: []
code_references:
  - services/employee/readiness.py
  - services/assignment.py
  - app.py
  - templates/dashboard/admin_assignments.html
  - tests/test_assignment_ui_phase_d.py
  - tests/test_employee_core7_phase13.py
---

# Assignment Phase D — Employee-Owned UI/API Integration

Tanggal implementasi: 2026-08-24
Roadmap: [Assignment and Deployment](../../06-EXECUTION/active-roadmaps/assignment-deployment.md)
Baseline: Phase A–C worktree
Status: **COMPLETE — local UI/API/database integration evidence**

Tidak ada database development/production, credential, external service, deployment,
atau real employee data yang dimutasi. Mutation verification memakai SQLite sementara
pytest yang sudah menjalankan migration Phase C.

## 1. Hasil utama

Assignment workspace sekarang memakai satu Employee identity contract:

```text
Employee Master
-> shared readiness
-> eligible selector / excluded corrective list
-> form employee_id
-> backend revalidation
-> AssignmentService employee_id-first
-> assignments.employee_id
-> list/edit/reload dari Employee identity
```

Perubahan runtime:

- dropdown Create membaca Employee Master eligible, bukan `users`;
- form Create dan Edit mengirim `employee_id`;
- endpoint Create selalu menghitung ulang readiness dan tidak mempercayai option UI;
- endpoint Update menghitung ulang readiness ketika identity Employee diganti;
- update non-identity untuk Assignment existing tetap diizinkan ketika Employee
  kemudian `NEEDS_ATTENTION`, sehingga history tidak dinonaktifkan diam-diam;
- list memakai Employee name/number/employment status sebagai identity display dan
  `LEFT JOIN users`, sehingga Employee tanpa akun tidak hilang setelah reload;
- Employee dengan dan tanpa User muncul tepat satu kali dari Employee Master;
- create/update helper mengirim Employee ID canonical dan tidak membuat User,
  password, invitation, Attendance, atau Payroll state.

## 2. Candidate dan exclusion contract

`EmployeeReadinessService.list_assignment_candidates()` menghasilkan data tenant-safe:

- `employee_id`, employee number, display name, dan tenant context;
- employment status dan root-active state;
- completeness `done/total/percent/threshold`;
- account readiness `active`, `inactive`, `not_available`, atau `ambiguous`;
- `assignment_eligible`, `needs_attention`, dan readiness version;
- exclusion reason berupa code/field/message tanpa nilai email, telepon, alamat,
  rekening, atau PII field value.

Create selector hanya memuat eligible row. Employee excluded tersedia dalam panel
koreksi dengan alasan seperti Draft belum diaktifkan, completeness kurang, atau field
kritis belum valid. Account tidak menjadi eligibility prerequisite: Employee eligible
dengan status `Akun belum tersedia` tetap dapat dipilih.

Edit selector mempertahankan Employee existing walaupun readiness menurun. Employee
ineligible lain dibuat disabled dan manipulasi request untuk mengganti identity tetap
ditolak backend.

## 3. Endpoint contract

| Endpoint | Input/output identity | Guard |
| --- | --- | --- |
| `GET /dashboard/admin/assignments` | Employee-owned SSR rows | HR/client admin + tenant scope |
| `GET /dashboard/admin/assignments/employee-candidates` | Eligible/excluded Employee JSON | HR/client admin + Employee permission + tenant scope |
| `POST /dashboard/admin/assignments/create` | `employee_id` | Employee scope + Site scope + backend readiness |
| `POST /dashboard/admin/assignments/<id>/update` | `employee_id` | Assignment scope + Employee/Site scope + readiness on identity change |

Candidate JSON tidak mengirim canonical email atau raw critical-field values. Names dan
employee numbers tetap ditampilkan karena merupakan informasi minimum yang dibutuhkan
operator terotorisasi untuk memilih Employee dengan benar.

## 4. Persistence dan compatibility

Pada schema Phase C:

- Employee tanpa User menghasilkan `employee_id=<id>, employee_user_id=NULL`;
- Employee dengan satu User yang cocok tetap menyimpan User ID sebagai compatibility
  relation, bukan selector identity;
- list/reload mengambil nama dan nomor dari Employee/Employment;
- scope Assignment menerima canonical Employee tanpa mewajibkan User;
- existing legacy Assignment tetap dapat ditampilkan melalui compatibility fallback.

Schema non-disposable belum dimigrasikan. Jika schema lama masih mewajibkan User,
Employee tanpa akun akan menerima error migration-required yang actionable; tidak ada
auto-provision fallback.

## 5. Verification evidence

Final Phase A–D, tenant isolation, schema/data quality, SHIFT-R1H, PKWT,
Organization/Movement, dropdown, dan Shift deprecation regression:

```text
61 passed, 0 failed, 0 skipped
```

Phase D targeted coverage membuktikan:

- eligible Employee dengan/tanpa User dan no duplicate;
- Draft lengkap dan Active incomplete masuk exclusion list;
- API exclusion tidak memuat email value;
- tampered ineligible `employee_id` ditolak backend tanpa row Assignment;
- Userless create tidak menambah akun dan tetap terlihat setelah reload;
- linked User tersimpan hanya sebagai compatibility relation;
- Edit mengirim Employee ID dan menolak switch ke Employee ineligible;
- tenant asing tidak tampil dan create/update/end/archive lintas tenant ditolak;
- template tidak lagi mempunyai `name="employee_user_id"`.

Browser automation lintas viewport tetap menjadi final Phase F gate. Phase D telah
membuktikan rendered HTML, form submission, JSON API, persistence, redirect, reload,
permission, dan database state melalui Flask integration test.

Static/documentation gate: Python compile dan `git diff --check` lulus; documentation
validation lulus untuk 329 Markdown dengan broken link/duplicate authority/duplicate
active roadmap/metadata/stale active reference semuanya 0; documentation test 1 passed.

## 6. Exit dan rekomendasi

Phase D selesai lokal. Bug Employee aktif tetapi tidak muncul karena belum memiliki
User sudah tertutup pada UI/service/schema contract yang direhearse.

Rekomendasi berikutnya: **Phase E — PKWT dan downstream convergence**, priority
**data integrity**. PKWT, Movement, Roster, Work Plan, Attendance, Timesheet, Payroll,
approval, dan reporting masih mempunyai consumer yang membaca User/email compatibility.
Phase E aman dimulai dengan audit/read-only inventory dan disposable regression;
perubahan schema non-disposable atau deployment tetap membutuhkan persetujuan terpisah.
