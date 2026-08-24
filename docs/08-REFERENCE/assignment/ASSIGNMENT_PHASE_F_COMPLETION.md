---
title: Assignment Phase F Regression and Local UAT Completion
document_type: evidence
status: ACTIVE
module: assignment
owner: assignment
last_verified: 2026-08-24
verified_against_commit: worktree
code_references:
  - tests/test_assignment_phase_f_regression.py
  - tests/test_assignment_phase_f_browser_e2e.py
  - tests/test_assignment_ui_phase_d.py
  - services/employee/readiness.py
  - services/assignment.py
  - services/assignment_identity_migration.py
  - app.py
---

# Assignment Phase F — Regression and Local UAT Completion

## Outcome

Phase F selesai untuk checkout lokal. Final gate membuktikan kontrak Employee Draft,
explicit activation, Assignment Employee-first, optional User relation, migration,
PKWT, dan downstream authority bekerja bersama pada SQLite disposable. Tidak ada
database development/production, employee nyata, credential eksternal, commit, push,
migration non-disposable, atau deployment yang dijalankan.

## Browser UAT evidence

Chromium menjalankan flow nyata melalui login, rendered form, API, persistence, dan
hard reload:

1. Employee Draft dengan enam dari enam section atau 100% completeness tidak muncul
   pada dropdown Assignment dan tetap mendapat corrective state `DRAFT`.
2. API readiness menegaskan 100% tidak sama dengan activation; Employee masih tidak
   eligible sebelum aksi eksplisit.
3. Explicit activation menulis satu history dan tidak membuat User atau Assignment.
4. Setelah hard reload, Employee aktif muncul tepat satu kali pada selector.
5. Employee aktif tanpa User berhasil dibuatkan Assignment dengan
   `employee_user_id=NULL`, tetap terbaca setelah hard reload, dan tidak memicu
   provisioning.
6. Employee aktif dengan User juga muncul tepat satu kali dan menyimpan User hanya
   sebagai compatibility relation.
7. Browser menghasilkan nol JavaScript page error.

Targeted browser result:

```text
1 passed, 0 failed, 0 skipped
```

## Failure, concurrency, and handoff evidence

- Dua activation request paralel memakai readiness version yang sama. Tepat satu
  menghasilkan HTTP 200 dan satu menghasilkan conflict HTTP 409; state akhir hanya
  mempunyai satu root/employment transition dan satu activation history.
- Synthetic history-write failure dari Phase B tetap membuktikan rollback dua
  lifecycle mirror tanpa partial activation.
- Phase C migration rehearsal tetap membuktikan atomic ambiguity rollback,
  preservation existing Assignment/history, FK, tenant, dan overlap guard.
- Alur Employee Import Review Buffer dibuktikan end-to-end: upload/stage -> reviewer
  approve -> Employee Draft -> completion review -> explicit activation -> Assignment
  candidate -> Assignment create.
- Import, activation, dan Assignment flow tidak menambah User, credential/invitation,
  notification, Attendance, Attendance Event, Payroll, atau Payroll profile. Row
  Assignment hanya dibuat oleh action Assignment yang eksplisit.

## Combined verification

Final Phase A–F/dependency/downstream gate:

```text
122 passed in 646.75s
0 failed
0 skipped
```

Coverage mencakup unit/service, Employee readiness and lifecycle, API, database,
tenant isolation, Assignment schema migration, existing history/readback, UI/form,
Chromium E2E, Employee Import Review Buffer, Movement/Rehire, PKWT, Organization
placement, Attendance context, Roster/Shift resolution, Timesheet, Overtime, Payroll,
dan coordinator Approval Routing. Semua mutating test menggunakan resource sementara.

Satu failure hanya terjadi saat pengembangan test browser: assertion memakai
`inner_text()` pada isi `<details>` yang masih tertutup, sehingga browser mengembalikan
string kosong walaupun DOM benar. Assertion diubah menjadi `text_content()` agar
menguji contract DOM yang dimaksud; rerun targeted browser dan combined gate kemudian
hijau. Tidak ada runtime assertion atau production logic yang dilemahkan.

Static gate final juga mencakup Python compile, JavaScript syntax, repository diff
whitespace check, documentation validator untuk 331 Markdown dengan seluruh kategori
error bernilai nol, dan documentation governance test dengan hasil 1 passed.

## Release boundary and recommendation

Phase F menutup implementation/local-regression roadmap, tetapi bukan otorisasi
cutover. Status modul tetap `PARTIAL` sampai target database dan environment terbukti.

Rekomendasi berikutnya berprioritas **data integrity / release safety**: siapkan
controlled cutover sebagai operasi terpisah dengan target environment yang eksplisit,
backup terverifikasi, migration inventory preview tanpa blocker, change window,
recovery owner, smoke test, dan operator sign-off. Langkah tersebut **memerlukan
persetujuan eksplisit** karena memutasikan database non-disposable dan melakukan
deployment.
