---
title: Assignment Employee Readiness Phase A Contract and Audit
document_type: reference
status: ACTIVE
module: assignment
concern: assignment-employee-readiness
owner: assignment
last_verified: 2026-08-24
verified_against_commit: worktree
supersedes: []
code_references:
  - services/assignment.py
  - services/employee/core_service.py
  - repositories/employee/core_repository.py
  - app.py
  - tests/fixtures/assignment/employee_readiness_phase_a.json
  - tests/test_assignment_employee_readiness_phase_a.py
  - tests/test_assignment_data_quality_report.py
---

# Assignment Employee Readiness — Phase A Contract dan Audit

Tanggal audit: 2026-08-24
Roadmap: [Assignment and Deployment](../../06-EXECUTION/active-roadmaps/assignment-deployment.md)
Baseline commit: `407a464` plus documentation worktree yang merekam rencana Phase A
Status: **COMPLETE — contract frozen, read-only data audit, synthetic characterization only**

Phase A tidak mengubah runtime service, route, template, schema, migration, permission,
Employee, User, Assignment, Attendance, atau Payroll data. Seluruh mutation test memakai
database SQLite sementara di bawah pytest.

## 1. Kesimpulan

Bug terkonfirmasi sebagai gabungan tiga contract yang terputus, bukan sekadar filter
status:

1. Employee Directory menampilkan `employee_employments.employment_status` sebagai
   status utama.
2. Aksi `Simpan Employment` hanya mengubah employment row; compatibility
   `employees.is_active` dan User tidak ikut disinkronkan.
3. Dropdown dan create Assignment tetap User-owned melalui `employee_user_id`.

Karena itu Employee dapat terlihat `active` tetapi tidak ditemukan oleh Assignment.
Quick fix hanya pada status root atau dropdown dilarang: UI, activation service,
Assignment identity, schema, dan downstream harus berkonvergensi melalui roadmap
Phase B–F.

## 2. Authority yang dibekukan

| Concern | Canonical owner/contract |
| --- | --- |
| Person identity | Employee melalui `employees.id` |
| Employment lifecycle | Employee Employment; status bukan account status |
| Compatibility active flag | `employees.is_active` adalah mirror lifecycle, bukan owner independen |
| Completeness | Satu kalkulator Employee canonical, read-only/derived |
| Assignment eligibility | Assignment memakai lifecycle dan readiness snapshot dari Employee |
| Deployment history | Assignment, bukan mutable Employee profile |
| Login/account | User/Auth; optional terhadap penemuan Employee candidate |
| PKWT legal contract | PKWT; relasi Employee/Assignment wajib melalui `employee_id` |
| Schedule | Employee Roster; Assignment tidak kembali menjadi owner Shift |

Import tetap `create-only`, `draft-only`, dan tidak boleh memanggil activation,
provisioning, atau Assignment secara otomatis.

## 3. Completeness contract v1

Phase A mempertahankan enam section existing agar tidak menciptakan weighting policy
baru tanpa evidence:

1. `personal`;
2. `employment`;
3. `education_experience`;
4. `payroll_finance`;
5. `legal_compliance`;
6. `additional_information`.

Formula canonical v1:

```text
percent = round(completed_sections * 100 / 6)
```

Nilai yang mungkin adalah `0, 17, 33, 50, 67, 83, 100`. Threshold policy tetap
`>= 40%`; konsekuensinya nilai diskret pertama yang lulus adalah `50%` atau tiga dari
enam section. Runtime/UI harus menjelaskan ini sebagai `minimal 3 dari 6 section`,
bukan menjanjikan nilai 40% yang tidak dapat dihasilkan kalkulator v1.

Filter `profile_completeness=incomplete` pada Employee Directory sekarang memakai
daftar field berbeda dan bukan kalkulator di atas. Phase B wajib membuat Header,
Directory, activation, dan Assignment memakai hasil kalkulator yang sama; tidak boleh
menyalin SQL/rumus baru pada masing-masing caller.

### 3.1 Critical-field hard gate

Threshold tidak cukup untuk activation atau Assignment. Seluruh field berikut wajib
lengkap walaupun persentase telah melewati threshold:

- `tenant_id`;
- `employee_number`/NIP;
- `full_name`;
- canonical email valid dan unik dalam contract identity yang berlaku;
- primary phone;
- primary registered address;
- `join_date`;
- `department_id`;
- `position_id`.

Email tetap hard gate meskipun belum dihitung pada enam section existing. Account User
tidak menjadi hard gate; email digunakan untuk contact/compatibility validation selama
identity convergence, bukan sebagai pengganti `employee_id`.

## 4. Lifecycle dan activation contract

| Employment status | Root compatibility `is_active` target | Assignment baru |
| --- | --- | --- |
| `draft` | `0` | Tidak eligible, termasuk completeness 100% |
| `active` | `1` | Eligible bila threshold dan critical gate lulus |
| `probation` | `1` | Eligible bila threshold dan critical gate lulus |
| `contract` | `1` | Eligible bila threshold dan critical gate lulus |
| `permanent` | `1` | Eligible bila threshold dan critical gate lulus |
| `suspended` | `1` sebagai employed compatibility state | Tidak eligible untuk Assignment baru |
| `inactive`, `resigned`, `terminated`, `retired`, `blacklisted` | `0` | Tidak eligible |

Aturan activation:

1. Create/import menghasilkan `draft`; record di bawah threshold pre-operational tetap
   atau otomatis `draft`.
2. HR dapat mempertahankan record sebagai `draft` walaupun readiness sudah lulus.
3. `READY_FOR_ACTIVATION` adalah hasil computed, bukan lifecycle status database.
4. Aktivasi selalu eksplisit, transaction-owned, revalidated, version-guarded, dan
   auditable.
5. Aktivasi tidak membuat User, password, invitation, Assignment, Attendance, atau
   Payroll side effect.
6. Active Employee tidak otomatis kembali menjadi draft. Penghapusan critical field
   ditolak; penurunan non-critical completeness menghasilkan `NEEDS_ATTENTION` tanpa
   silent deactivation.
7. Active/operational Employee tidak dapat diubah menjadi draft melalui editor biasa;
   lifecycle Movement/status flow yang sesuai wajib dipakai.

## 5. Assignment identity dan account readiness

Target identity:

```text
assignments.employee_id       = required canonical identity
assignments.employee_user_id  = optional auth compatibility relation
```

Employee eligible tanpa User tetap muncul satu kali dengan indicator
`Akun belum tersedia`. Tidak ada credential yang dibuat saat membuka dropdown,
mengaktifkan Employee, atau menyimpan Assignment. `pending_employee_assignments`
tetap compatibility bridge sampai migration convergence terbukti; email tidak boleh
menjadi owner identity baru.

UI dan API harus mengirim `employee_id`. Backend mengulang tenant, lifecycle,
completeness, critical-field, site, effective-date, overlap, dan concurrency check.

## 6. Effective-date dan overlap contract

- `start_date` wajib ISO date dan tidak boleh sebelum Employee `join_date`.
- `end_date`, bila ada, tidak boleh sebelum `start_date` atau melewati known employment
  end/last-working date.
- Satu Employee hanya boleh mempunyai satu Assignment yang efektif pada tanggal yang
  sama.
- Assignment kedua dengan start date identik wajib ditolak.
- Plain create tidak boleh diam-diam mengakhiri deployment existing. Penutupan pada
  sehari sebelum start Assignment baru hanya boleh melalui intent transfer/replace
  eksplisit, dengan before/after audit dan concurrency guard.
- Assignment masa depan boleh dicatat tanpa dianggap efektif sebelum `start_date`.
- End/archive mempertahankan history; tidak ada hard delete untuk normal lifecycle.

Runtime existing masih otomatis mengakhiri Assignment lebih lama ketika create Active
baru mempunyai start date berikutnya. Phase C–D wajib memisahkan plain create dari
explicit transfer/replace agar perubahan deployment tidak menjadi hidden side effect.

## 7. Data-quality audit development

Audit menggunakan query agregat `sqlite3 -readonly`; tidak ada nama, email, telepon,
alamat, legal, payroll, atau PII lain yang dicetak.

### 7.1 Employee lifecycle/account/assignment aggregate

| Tenant | Root active | Employment status | Account link | Employee | Dengan Assignment |
| --- | ---: | --- | --- | ---: | ---: |
| 15 | 1 | `contract` | one User | 1 | 1 |
| 15 | 1 | `draft` | one User | 1 | 1 |
| 19 | 0 | `draft` | no User | 25 | 0 |
| 20 | 0 | `draft` | no User | 1 | 0 |

Temuan drift lokal: satu Employee `draft` mempunyai root active, User, dan Assignment.
Phase A tidak mengubah row tersebut. Phase B/C wajib menyediakan audit/remediation
preview; tidak boleh menormalisasi data existing secara diam-diam.

### 7.2 Identity dan Assignment aggregate

| Check | Result |
| --- | ---: |
| Duplicate Employee email groups/rows | 0 / 0 |
| Duplicate employee-User email groups/rows | 0 / 0 |
| Assignment total | 2 |
| Assignment missing `employee_id` | 0 |
| Missing User/Employee reference | 0 / 0 |
| Employee/User email mismatch | 0 |
| Assignment/Employee tenant mismatch | 0 |
| Assignment/User tenant mismatch | 0 |
| Pending Assignment total/unconsumed | 0 / 0 |
| Overlapping Active Assignment pairs | 0 |

### 7.3 Existing completeness aggregate

| Tenant/status | Existing score | Critical gate | Employee |
| --- | ---: | --- | ---: |
| 15 / `contract` | 83% | fail | 1 |
| 15 / `draft` | 17% | fail | 1 |
| 19 / `draft` | 0% | fail | 25 |
| 20 / `draft` | 0% | fail | 1 |

Seluruh 28 Employee lokal belum mempunyai `department_id` dan `position_id`; 25 juga
belum mempunyai `join_date`. Score tinggi tidak menjamin critical readiness, sehingga
hard gate terpisah wajib dipertahankan.

Database development: `PRAGMA integrity_check = ok`; `PRAGMA foreign_key_check`
tidak menghasilkan row.

## 8. Synthetic fixture dan characterization evidence

Fixture
`tests/fixtures/assignment/employee_readiness_phase_a.json` hanya berisi state dan
angka sintetis. Ia membuktikan:

- Draft 100% tetap tidak eligible;
- Active 33% tidak eligible;
- Active 83% dengan critical field kurang tidak eligible;
- Active/Probation eligible tidak bergantung pada account User;
- Suspended dan archived tidak eligible.

`tests/test_assignment_employee_readiness_phase_a.py` memakai database sementara dan
mereproduksi kondisi:

```text
Employee Directory status = active
employees.is_active        = 0
User tenant                = 0 row
Assignment selector        = kosong
Assignment                 = 0 row
```

Test ini adalah characterization baseline, bukan target behavior. Pada Phase B–D,
assertion bug existing wajib diganti dengan acceptance bahwa Employee eligible muncul
melalui readiness contract; test tidak boleh dipertahankan untuk mengunci bug.

## 9. Verification

```text
23 passed in 172.70s
```

Suite:

- `tests/test_assignment_employee_readiness_phase_a.py`;
- `tests/test_assignment_data_quality_report.py`;
- `tests/test_employee_core7_phase11.py`;
- `tests/test_employee_core7_phase13.py`.

Documentation gate final:

```text
documentation validation passed: 326 Markdown files
broken links=0 duplicate module authority=0 duplicate active roadmap=0
metadata violations=0 stale active references=0
tests/test_validate_docs.py: 1 passed in 0.46s
git diff --check: passed
```

## 10. Exit decision dan next phase

Phase A memenuhi contract-freeze, read-only audit, classification, effective-date/
overlap decision, synthetic non-PII fixture, dan deterministic reproduction gate.

Rekomendasi prioritas berikutnya: **Phase B — Employee activation readiness**.
Alasan: status visible/root active split harus diselesaikan sebelum schema Assignment
atau selector diubah. Phase B aman dimulai setelah user menginstruksikan implementasi,
tetapi melibatkan runtime mutation contract dan wajib tetap bebas dari provisioning
side effect. Phase C migration belum boleh dimulai bersamaan sebelum Phase B service
dan regression hijau.
