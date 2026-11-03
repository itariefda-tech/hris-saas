---
title: Official PPU BPJS 2026 setup local checkpoint
document_type: evidence
status: ACTIVE
module: payroll
owner: payroll
last_verified: 2026-11-03
verified_against_commit: worktree
supersedes: []
code_references:
  - services/payroll_bpjs.py
  - services/payroll_setup_configuration.py
  - app.py
  - payroll_engine.py
  - templates/dashboard/_payroll_bpjs_setup.html
  - static/js/payroll_bpjs_setup.js
  - tests/test_payroll_bpjs.py
  - tests/test_payroll_design_browser.py
---

# Official PPU BPJS 2026 setup

Owner decision: BPJS uses government PPU rules applicable to 2026. Workbook v8
and PAYROLL 16–15 are retired as BPJS parameter, calculation and acceptance
references. Earlier workbook observations remain historical evidence only.

The v8 evidence panel and editable BPJS parameter matrix are removed. Project
setup captures contribution month, region/minimum wage/decree reference, employer
NPP and registered JKK risk class. Employee setup captures a separate saved
snapshot, reported monthly Health/TK wages, five program participation states,
nonparticipation reason and additional JKN family count/consent reference.

Rates and statutory ceilings are server-owned. The JP cap is Rp10,547,400 for
January–February and Rp11,086,300 from March 2026. JKN applies the regional
minimum and Rp12m maximum. JKK/JKM/JHT/JP use reported monthly wages; Attendance
proration does not change the contribution base. Decimal calculations retain
per-program bases/rates/amounts. Employer cost is separate from Employee deductions.
Additional JKN family is 1% per registered extra person with consent. JKP produces
no additional Employee or employer charge in Payroll.

The existing immutable Setup revision JSON owns persistence; no new schema is
required. Employee Finance remains the owner of membership identity and status.
Payroll displays masked identifiers and validates current Finance ACTIVE status
when active programs are calculated. Saved complete official Employee setup feeds
canonical Generate, including when the old profile toggle is off. An enabled old
toggle or ACTIVE Finance membership without complete official setup fails closed.
Advanced request overrides cannot replace the official result. The Payroll record
retains rule/configuration version, policy and masked Finance snapshots in BPJS JSON.

Save Profile preserves BPJS flags and compensation values absent from the visible
form. This prevents unrelated profile edits from disabling BPJS or clearing saved
allowances after the earlier Compensation form separation. Changing Employee resets
the loaded profile cache and BPJS form state.

## Verification

- Final cross-module regression: **152 PASS, 0 FAIL, 0 ERROR, 0 SKIP**
  in 799.680 seconds, recorded in
  `.tmp-tests/payroll-bpjs-2026-regression.xml`. Scope: official BPJS,
  Setup configuration, Design browser, Compensation batch 2, batch 1 safety,
  source DS5, Project scope and Workspace browser.
- Focused final statutory/domain/API/persistence/Generate checks:
  `python -m pytest -q --tb=short --show-capture=no --junitxml=.tmp-tests/payroll-bpjs-2026-final-unit.xml tests/test_payroll_bpjs.py`:
  **31 PASS, 0 FAIL, 0 SKIP** in 34.13 seconds, including the final snapshot
  and fractional-wage precision checks.
- Fractional-wage precision regression is included in those 31 checks;
  a reported wage of Rp5,010,377.25 retains JHT exact amounts Rp100,207.545
  Employee and Rp185,383.95825 employer before presentation formatting.
- Targeted browser rerun of official BPJS save/reload/mobile, Saved Profile to
  Generate, and Employee reset/error/retry: **3 PASS, 0 FAIL, 0 SKIP**.
- Earlier broad regression exposed three browser failures (147 PASS, 3 FAIL):
  mobile grid min-content overflow; a fixture inheriting the developer Compensation
  feature flag; and assertions using allowance controls retired by V8-04. The grid
  now uses a bounded track, the fixture owns its feature flag, and the tests verify
  current Compensation/Saved Profile ownership and retention of hidden values.
- Syntax checks for changed Python and JS: PASS. `git diff --check`: PASS.
- Repository documentation validation retains **37 existing violations** in other
  documents; no changed document in this checkpoint is listed by that gate.
- Disposable SQLite fixtures and browser sessions only. No operational import,
  real membership mutation, production migration, publication or deployment.

Covered cases include all five JKK risks, JKN floor/cap and boundaries, JP
February/March change, separate Employee/employer shares, family consent, invalid
or injected rates, unresolved participation, absent/changed Finance membership,
tenant/Site/Employee isolation, source-independent setup, Project inheritance,
Employee snapshot persistence, profile retention, and canonical Generate snapshot.
Browser checks include a 390px viewport with horizontally scrollable tables and
desktop light/mobile dark visual inspection. Screenshots are local ignored artifacts
under `.tmp-tests/payroll-bpjs-2026-{desktop,mobile}.png`.

## Operational acceptance

This checkpoint implements regular PPU 2026 rules. Actual regional minimum wage,
decree, NPP, risk class, reported wages, program eligibility and family consent must
be verified by the operator/owner before real Payroll use. Special contribution
relief is not automatically inferred. Future years require a new statutory rule
version. PPh21, approval of non-BPJS Compensation/policy, GMI reconciliation,
Payroll run acceptance and payment remain separate concerns.
Finance currently supplies current membership status rather than an effective-dated
membership history. Historical recalculation after a membership status change is
therefore blocked for review; this checkpoint does not infer past enrollment.

## Sources

- [JKN Perpres 64/2020](https://peraturan.bpk.go.id/Download/127554/Perpres%20Nomor%2064%20Tahun%202020.pdf), amending Perpres 82/2018; later amendment Perpres 59/2024.
- [Official BPJSTK PPU program/rate information](https://www.bpjsketenagakerjaan.go.id/penerima-upah.html).
- [JHT PP46/2015, Article 17](https://www.bpjsketenagakerjaan.go.id/assets/uploads/peraturan/15122015_104556_PP%2046%20Tahun%202015.pdf).
- [JP PP45/2015, Articles 28–29](https://peraturan.bpk.go.id/Download/28931/PP%20Nomor%2045%20Tahun%202015.pdf).
- [BPJSTK B/1226/022026 JP cap announcement, third-party mirror of the agency letter](https://494075.fs1.hubspotusercontent-na1.net/hubfs/494075/compliance-portal/notification-number-b1226022026.pdf).
- [JKP PP6/2025](https://www.bpjsketenagakerjaan.go.id/assets/uploads/peraturan/PP_Nomor_6_Tahun_2025.pdf).
- [JKN family and consent guidance](https://web.bpjs-kesehatan.go.id/uploads/information/4bd28c6ea8f022040f6eb93cfcd6e723.pdf).
- UI references only: [Talenta Employee Payroll Info](https://help-center.talenta.co/hc/id/articles/11159908928793-Bagaimana-Cara-Mengelola-Informasi-Payroll-Karyawan-Employee-Payroll-Info) and [BPJS benefit settings](https://help-center.talenta.co/hc/id/articles/11577189674009-Bagaimana-Cara-Mengelola-Pengaturan-Komponen-Gaji-dan-Tarifnya-Payroll-Component).
