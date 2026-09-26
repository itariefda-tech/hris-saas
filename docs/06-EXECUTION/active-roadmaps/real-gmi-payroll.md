---
title: Real GMI Payroll Execution Roadmap
document_type: execution
status: ACTIVE
module: payroll
concern: real-gmi-payroll
owner: payroll
last_verified: 2026-09-26
verified_against_commit: 2d27af4
supersedes: []
code_references:
  - app.py
  - payroll_engine.py
  - services/mobile_payroll.py
  - templates/dashboard/admin_payroll.html
  - tests/test_payroll_source_ds5.py
  - tests/test_attendance_payroll_integration.py
---

# REAL GMI PAYROLL — EXECUTION ROADMAP

## Status dan batas eksekusi

```text
FOUNDATION AUDIT COMPLETE
POLICY & AUTHORITY RESOLUTION REQUIRED
BEFORE FORMULA FREEZE
```

Roadmap aktif utama untuk concern Payroll GMI. Dokumen ini mengatur pekerjaan
mendatang; tidak mengganti [kontrak Payroll](../../05-MODULES/payroll.md) atau
[ADR-005](../../04-DECISIONS/ADR-005-attendance-payroll-authority.md).
Inventaris active-roadmaps belum memiliki roadmap khusus Payroll GMI; tidak ada
roadmap yang disupersede. [Duty Coverage Compensation](duty-coverage-compensation.md#deferred-pr--audit-dan-keputusan-payroll)
tetap memiliki deferred PR coverage. Keputusan yang menyentuh coverage harus
direferensikan bersama, tanpa writer atau backlog implementasi coverage kedua.

Baseline: [Payroll Enterprise Review dan Payroll Foundation Audit — GMI](../../07-EVIDENCE/payroll-enterprise-review-2026-09-26.md).
Workbook `PAYROLL 16 - 15.xlsx`, sheet utama **Masterdata**, adalah business reference;
formula, cached value, external link, dan label kolom bukan otomatis kebijakan sah.
Gunakan locator dan fingerprint pada evidence; jangan menyalin identitas, rekening,
atau nilai payroll individual ke dokumen repository. Audit tidak diulang pada task ini.

**Progress implementasi: 0/15 fase selesai = 0%. Total: 15 fase, 5 batch.**
Perhitungan menggunakan fase yang seluruh exit criteria-nya terpenuhi; checkpoint
desain parsial dan foundation audit tidak menaikkan angka penyelesaian implementasi.

- [x] Foundation audit tersedia sebagai baseline evidence.
- [x] Roadmap, dependency, gate, dan urutan Matrix didokumentasikan.
- [ ] Review roadmap oleh pengguna dan izin batch implementasi.
- [-] Formula Freeze: menunggu authority, policy, dan reconciliation gate.

Legenda: `[ ]` pending; `[x]` completed dengan evidence; `[-]` blocked/waiting policy.
Status ACTIVE berarti concern aktif, bukan izin menjalankan seluruh roadmap.
Task penyusunan roadmap ini hanya mengubah dokumentasi. Tidak menjalankan batch,
formula, migration, table, engine, endpoint, Matrix UI, database, deployment, atau push.

## Kontrak yang harus tetap dipertahankan

```text
Employee / Employment → Assignment → employee_rosters
→ attendance_events → attendance_calculations
→ approved/locked Timesheet → approved Overtime / locked period
→ Payroll authority → calculation → snapshot → approval → payslip

SOURCE → POLICY → COMPONENT → FORMULA → TRACE → NET PAY
```

Leave memengaruhi payability melalui owner dan snapshot upstream yang sah. Payroll
tidak menghitung ulang raw Attendance atau rate Overtime secara independen.
Roster tetap mengikuti [ADR-004](../../04-DECISIONS/ADR-004-roster-daily-schedule-authority.md).
`sites.id` adalah satu identity untuk Site/Project/Branch/Penempatan outsourcing;
Client tetap owner komersial. Tidak boleh ada selector lokasi atau writer kedua.
Employment, Position, Assignment, schedule, dan Compensation tetap punya batas jelas.

Existing software certification hanya membuktikan flow representatif. Audit terbaru
menemukan F01–F15 dan gap workbook yang belum tertutup; status functional lama tidak
berarti enterprise GMI siap produksi. Evidence 33 PASS pada audit adalah historical,
bukan hasil pengujian roadmap atau bukti defect tersebut telah diperbaiki.

## Batch, dependency, dan critical path

1. **Batch 1 — A + B + C:** safety, source authority, rancangan versioned compensation.
   C dapat merancang history/interval; final precedence menunggu D/GMI-POL-02.
   Jika keputusan belum tersedia, tutup checkpoint A/B yang terbukti dan catat C
   parsial; jangan memakai default precedence agar batch tampak selesai.
2. **Batch 2 — D + E + F:** evidence-led policy resolution, component model, readiness.
   Prioritaskan POL-01/02, lalu selesaikan gate C dan authority B yang terkait.
   D boleh menyiapkan decision packet dependency tersebut lebih awal setelah izin
   scope; tidak berarti seluruh Batch 2 otomatis dijalankan bersama Batch 1.
3. **Batch 3 — G + H + I:** G1 blueprint/readiness, formula specification, golden
   reconciliation. G penuh menunggu G2 di Batch 4; H hanya dibekukan setelah gate
   authority/policy. H dan I dapat beriterasi sebelum Formula Gate PASS.
4. **Batch 4 — J + K + L:** engine, run persistence/lifecycle, review/approval, G2
   wiring calculation/trace/summary/variance. Setujui desain grain K lebih awal
   pada B/E/H; lakukan schema dan integrasi K setelah persetujuan grain dan gate.
5. **Batch 5 — M + N + O:** payment/publication, snapshot reports, owner UAT dan
   controlled-production acceptance. Implementasi selesai bukan izin deployment.

**Critical path:** A → B + D (terutama POL-01/02) → C + E → F/G1 dan H ↔ I
→ Formula Gate PASS → kontrak K yang disepakati → J/K → G2/L → M/N → O.
Ini dependency graph, bukan kewajiban paralel atau urutan huruf yang mengabaikan gate.

## PHASE A — P0 Payroll Safety

**Objective:** baseline akses dan integritas aman sebelum formula real dibuat.

**Scope:** F01 tenant/resource isolation, F02 view/manage/approve separation,
F03 adjustment memicu full recalculation, F06 employee draft payslip gate.
F03/F06 tetap severity P1 pada audit; dimasukkan ke batch safety berprioritas P0.

**Deliverables:** scoped resource guards, matriks action-permission, adjustment
recalculation atas seluruh dependent component/tax/net, publikasi web/mobile konsisten
dengan kontrak sah. Adjustment tidak menimpa approved snapshot.

**Dependencies:** baseline audit; inspeksi targeted route/service sebelum edit;
permission policy existing sebagai dasar, perubahan policy material diputuskan owner.

**Exit Criteria:** foreign-tenant read/write ditolak, view-only tidak mutate/approve,
adjustment setara fresh full calculation, draft tidak terlihat oleh Employee.

**Evidence:** focused authorization negative tests, adjustment integration dan
publication tests pada disposable fixtures; catat PASS/FAIL/SKIP serta path/revision.

**Progress:**
- [ ] Tutup F01/F02 dan buktikan resource serta action isolation.
- [ ] Tutup F03/F06 dan buktikan recalculation serta publication gate.

## PHASE B — Canonical Payroll Source

**Objective:** menetapkan owner, adapter, dan consumer setiap input Payroll.

**Scope:** Employee identity, Employment, Position, Assignment, Site/Project,
Base Salary, Compensation, Attendance, Leave, Timesheet, Overtime, Tax Profile,
BPJS, Bank, Deduction. Trace UI → endpoint → service → persistence → snapshot.

**Deliverables:** Payroll Source Authority Matrix; tiap sumber mencatat kategori
`CANONICAL / ADAPTER / DERIVED / LEGACY / MISSING`, owner/writer, identity/tenant,
effective date, revision, precedence, missing-data response, consumer dan bukti.
Satu domain dapat punya beberapa surface tetapi hanya satu writer canonical untuk
fact yang sama. Catat drift Employee Finance vs Payroll profile, jangan pilih diam-diam.
Siapkan kontrak grain konseptual K: Employee + run + calculation revision; pisahkan
earning period, tax period, pay date dan allocation Site lintas periode.

**Dependencies:** source locators audit F09/F10/F12/F15; ADR-004/005;
D/POL-01/02/09/10/11 untuk authority yang belum dapat dibuktikan.

**Exit Criteria:** semua sumber memiliki klasifikasi berbukti; sumber MISSING punya
resolution owner dan blocking rule; seluruh authority yang diperlukan formula disepakati.

**Evidence:** source matrix versioned, code/schema locators dan decision references;
gunakan schema/disposable fixtures, akses database nyata memerlukan scope izin sendiri.

**Progress:**
- [ ] Susun source matrix dan kontrak grain konseptual tanpa duplicate writer.
- [-] Tutup ambiguity salary/tax/BPJS/deduction authority melalui decision packet D.

## PHASE C — Effective-Dated Compensation

**Objective:** perubahan salary tidak mengubah payroll historical.

**Scope:** salary version, component version, effective_from/effective_to, history,
mid-period change, future salary, reason, approver, overlap dan gap interval.

**Deliverables:** compensation lifecycle dan kontrak resolver versioned, preview
mid-period segment/proration, source version dalam immutable calculation snapshot.
Bandingkan Employee exception, Position, Site/Project dan Rate Card sebagai kandidat
precedence; bukan hierarki yang telah diputuskan.

**Dependencies:** B; D/GMI-POL-02 untuk final precedence dan approver, POL-01/05
untuk periode/proration; E untuk component version. Draft desain boleh lebih awal.

**Exit Criteria:** precedence approved, boundary/overlap/future/mid-period behavior
eksplisit, historical snapshot tetap sama setelah current compensation berubah.

**Evidence:** decision POL-02 dan focused effective-date/snapshot cases; migration
rehearsal disposable bila implementasi persistence kemudian diperlukan.

**Progress:**
- [ ] Rancang interval, version, history, reason dan approver contract.
- [-] Finalisasi dan implementasikan resolver setelah POL-02 serta component gate.

## PHASE D — GMI Policy Resolution

**Objective:** menyelesaikan makna bisnis berbasis evidence sebelum formula freeze.

**Scope:** register berikut mempertahankan ID audit, seluruhnya masih terbuka untuk
resolution; temuan formula Excel tidak dianggap CONFIRMED business policy.

- **GMI-POL-01:** tahun/bulan, cutoff 16–15, earning period, pay date, tax recognition.
- **GMI-POL-02:** salary authority/precedence, effective changes, exception dan approver.
- **GMI-POL-03:** FIX OT sebagai guaranteed pay/fixed allowance versus actual Overtime.
- **GMI-POL-04:** unit AE, divisor N/K, external/manual OT, contractual/statutory boundary.
- **GMI-POL-05:** SK/I/C/A, paid/unpaid eligibility, unit, absence rate dan rounding.
- **GMI-POL-06:** THR AA/AL offset, bukti settlement, run dan masa pajak.
- **GMI-POL-07:** AB Less Salary/T Other, sign, tax, recurring/backpay dan provenance.
- **GMI-POL-08:** REG/loan/kasbon/Wagely, consent, balance, settlement dan reversal.
- **GMI-POL-09:** BPJS program/base/rate/cap/risk class serta employee/employer split.
- **GMI-POL-10:** tax identity/PTKP/TER, version, YTD/final reconciliation dan rounding.
- **GMI-POL-11:** duplicate Employee-period keys, external/manual lookup provenance.

**Deliverables:** tiap decision packet berisi pertanyaan, workbook locator, source/
schema evidence, historical code behavior, statutory source bila relevan, proposed
interpretation, confidence beserta alasan, dampak, owner dan acceptance evidence.
Gunakan `CONFIRMED`, `PROPOSED`, `REGULATED`, `UNRESOLVED`,
`OWNER DECISION REQUIRED`; pisahkan fakta regulated dari pilihan company policy.
Verifikasi aturan resmi pada masa berlaku target sebelum freeze, termasuk tax/THR/BPJS;
jangan memilih tarif berdasar tanggal workbook yang tahunnya belum jelas.

**Dependencies:** baseline audit dan source matrix B. Mulai dari evidence yang sudah
ada; jangan meminta semua pertanyaan sekaligus. Eskalasi hanya keputusan unresolved
setelah proposal/confidence tersedia. Deferred coverage PR dirujuk untuk POL-03/04/05.

**Exit Criteria:** semua keputusan yang memengaruhi formula release scope telah
CONFIRMED/REGULATED dengan version/effective period dan penerimaan owner; unresolved
yang dikecualikan punya scope exclusion eksplisit serta blocker, bukan silent default.

**Evidence:** decision log bertanggal, official references, named owner/sign-off;
tanpa data individual dalam repository atau refresh external workbook otomatis.

**Progress:**
- [ ] Buat evidence-led interpretation untuk sebelas policy dan tandai confidence.
- [-] Resolusi owner untuk business decision yang tidak dapat ditentukan dari evidence.

## PHASE E — Payroll Component Model

**Objective:** satu model komponen HRIS yang bisa dijelaskan dan diberi version.

**Scope:** taxonomy `EARNING`, `DEDUCTION`, `EMPLOYER_CONTRIBUTION`, `TAX`,
`INFORMATION_ONLY`; cash gross berbeda dari taxable gross dan employer cost.

**Deliverables:** metadata `code`, `name`, `category`, `cash_payable`,
`taxable_pph21`, `bpjs_tk_base`, `bpjs_health_base`, `fixed_variable`,
`regular_irregular`, `employee_employer`, `calculation_method`, `effective_from`,
`effective_to`, `policy_version`. Tentukan unit, sign, rounding dan eligibility
yang terkait program; flag BPJS umum tidak menggantikan aturan per program.
Workbook mapping termasuk employer contribution/reversal, THR offset dan backpay
harus mencegah double counting. Jangan menyalin setiap kolom Excel menjadi kolom DB.

**Dependencies:** B authority cukup jelas; C version contract; D klasifikasi/treatment.

**Exit Criteria:** seluruh komponen release scope terpetakan, cash/tax/BPJS treatment
eksplisit dan traceable; unknown component memblokir calculation yang terkait.

**Evidence:** versioned component dictionary, policy references dan synthetic mapping cases.

**Progress:**
- [ ] Rancang taxonomy/metadata dan mapping workbook ke component dictionary.
- [-] Sahkan treatment yang masih bergantung pada keputusan D.

## PHASE F — Payroll Readiness Engine

**Objective:** menjelaskan kesiapan setiap Employee sebelum calculate, belum net pay.

**Scope:** Employment eligible pada earning period/run type, Assignment valid,
Salary ditemukan, Position valid jika required, Attendance processed, Timesheet
approved/locked, OT period locked, Tax/BPJS/Bank dan critical deductions tersedia.

**Deliverables:** response `READY / WARNING / BLOCKED` per Employee dan per check,
reason code, affected stage/component, source revision, resolution owner/deep link,
timestamp serta revalidation saat calculation/approval. Matrix memakai hasil ini.
Pisahkan calculation readiness dari payment readiness; bank wajib sesuai payment
method/stage yang disepakati. Jangan menolak final pay karena Employee kini inactive.
`NOT APPLICABLE` memerlukan eligibility rule; zero OT tidak otomatis bypass lock ADR-005.

**Dependencies:** B/C/E dan D eligibility; kontrak run konseptual K.

**Exit Criteria:** missing/ambiguous/stale source terdeteksi sebelum calculate;
warning tidak menyembunyikan mandatory blocker; tidak menghasilkan nilai net palsu.

**Evidence:** focused resolver/API cases per blocker, tenant isolation, revalidation
dan fixture final-pay/no-OT; schema persisten hanya bila disetujui dan diperlukan.

**Progress:**
- [ ] Definisikan readiness policy dan response contract per stage/run type.
- [ ] Implementasi resolver readiness serta focused checks tanpa net calculation.

## PHASE G — Payroll Matrix UI

**Objective:** operator memahami asal, kelengkapan dan alasan angka; Matrix adalah
kontrol operasional yang wajib, bukan dekorasi.

**Scope:** blueprint binder **Overview → Readiness Matrix → Payroll Runs → Payroll
Matrix → Review & Approval → Payment & Payslip → Reports → Setup**. Blueprint dibuat
sebelum implementation; binder diaktifkan bertahap sesuai backend yang tersedia.

**Deliverables:** tujuh UI deliverables: (1) Payroll Readiness Matrix, (2) Employee
Payroll Matrix, (3) Calculation Trace Drawer/Modal, (4) Blocker Deep Links,
(5) Payroll Run Summary Matrix, (6) Previous Period Variance Indicator,
(7) Gross-to-Net visual summary. Seluruh calculation rows component-driven,
per Employee dapat expand source/status/warning/amount/cash-tax classification.

Readiness grid: Employee | Salary | Assignment | Attendance | OT | BPJS | Tax | Bank
| Payroll. Filter READY/WARNING/BLOCKED, Employee search, **satu Project/Site filter**
beridentity `sites.id`, Position dan Pay Group bila authority-nya telah didefinisikan.
Tidak membuat master Pay Group hanya untuk memenuhi filter.

Column contract: Component, Category, Source, Source Status, Quantity, Rate, Base,
Amount, Cash?, Taxable?, BPJS Base?, Employer/Employee, Policy, Effective Date,
Formula/Calculation Trace, Status, Warning. Tidak tampil serentak:

- **Simple View:** Komponen, Sumber, Jumlah, Status.
- **Detailed View:** quantity/rate/base, cash/tax/BPJS classification, policy,
  effective date, warning, category dan employer/employee.
- **Technical Trace:** source authority/record/revision, formula ID, engine version,
  policy version dan calculation timestamp pada advanced drawer sesuai permission.

Gunakan label `READY`, `WARNING`, `BLOCKED`, `INFORMATION`, `NOT APPLICABLE` bersama
icon existing dan warna yang accessible; warna bukan satu-satunya pembeda. Source
dan alasan memakai bahasa bisnis; internals database tidak tampil mentah ke operator.
PTKP blocker menuju Employee Finance hanya setelah B/D menyahkan authority tersebut;
Assignment/Timesheet/Overtime blocker menuju owner masing-masing. Deep link menjaga
tenant, permission, Employee dan periode; tidak membuat field edit master duplikat.

**Dependencies:** G1 pada F + B/E contract; G2 pada J/K/L calculated snapshot.

**Exit Criteria:** tujuh deliverables terhubung ke sumber nyata, reload/persistence,
filter/deep link, permission, empty/loading/error/retry dan stale state terbukti.
Desktop primary, tablet usable, mobile readable/manage-light; tidak mengecilkan
matrix menjadi miniature desktop. Gunakan palette/panel existing
`templates/dashboard/projects/_style.html` sesuai AGENTS, tanpa menjadikan Project
Workspace WIP owner Payroll atau menambahkan library UI baru.

**Evidence:** blueprint lalu focused browser checks/screenshot sintetis untuk
Simple → Detailed → Trace, blocker correction/reload, viewport dan status akses.

**Progress:**
- [ ] **G1 / Batch 3:** blueprint lengkap, readiness/deep links dan read-only projection
  snapshot existing bila tersedia; tanpa fake amounts atau calculate action palsu.
- [ ] **G2 / Batch 4:** sambungkan Employee Matrix/Trace/Run Summary/Gross-to-Net ke
  J/K serta variance ke L; G baru selesai setelah seluruh tujuh deliverables verified.

## PHASE H — Formula Specification

**Objective:** membekukan spesifikasi yang dapat diaudit sebelum real engine.

**Scope:** formula release scope dengan tax/BPJS/THR/absence/OT/adjustment treatment
yang sudah resolved; tidak membuat production calculation engine pada fase ini.

**Deliverables:** setiap formula mempunyai Formula ID, Business Name, Inputs,
Authority, Formula, Rate, Rounding, Effective Date, Policy Version, Regulation /
Company Rule, Example, Edge Cases. Contoh ID rancangan: `GMI-PAY-BASE-001`,
`GMI-PAY-ABS-001`, `GMI-PAY-BPJS-JHT-001`, `GMI-PAY-TAX-TER-001`.
Spesifikasikan money precision, rounding per step/final, inclusive boundary, negative
net treatment, YTD/final tax, mid-period salary, joiner/leaver serta correction.

**Dependencies:** B/C/D/E gate, period/grain K disepakati secara konseptual.
Draft spesifikasi dapat dimulai lebih awal tetapi belum berstatus frozen.

**Exit Criteria:** tidak ada formula tanpa ID/source/version atau unresolved material
rule; owner menerima spesifikasi dan differences dari I. Formula Gate di bawah PASS.

**Evidence:** formula catalog versioned, official rule references dengan effective
period, synthetic examples dan reconciliation I; perubahan setelah freeze membuat
version baru serta rerun affected golden cases.

**Progress:**
- [ ] Susun specification dan edge cases untuk seluruh release components.
- [-] Freeze setelah authority/policy dan golden reconciliation diterima.

## PHASE I — Golden Case Reconciliation

**Objective:** menjelaskan perbedaan workbook, policy GMI dan statutory calculation.

**Scope:** minimal normal salary, allowance, OT, absence, BPJS, PPh21, THR, loan,
REG, Wagely, backpay, special/external lookup. Sertakan zero/negative, boundary TER,
rounding, joiner/leaver, mid-period change serta duplicate/source revision cases.

**Deliverables:** case pack membandingkan **Workbook / Normalized GMI Logic /
Corrected Statutory Logic / Difference / Reason** per component, cash gross,
taxable gross, employer contribution, deductions, tax dan net. Classify `MATCH`,
`ROUNDING`, `EXCEL TYPO`, `LEGACY RULE`, `REGULATION CORRECTION`,
`POLICY DIFFERENCE`, `UNKNOWN`. Tolerance harus didasarkan precision policy, tidak
dinaikkan untuk menyamakan hasil. Cached net match bukan bukti formula correctness.

**Dependencies:** workbook evidence dan H draft specification; D menyelesaikan
policy difference. External link yang tidak tersedia diberi UNKNOWN, tidak ditebak.

**Exit Criteria:** seluruh required cases memiliki expected result dan explanation
diterima owner; tidak ada UNKNOWN material di release scope. Kasus yang belum dapat
dibuktikan memblokir cakupannya, bukan dipaksa MATCH.

**Evidence:** sanitized/synthetic fixtures preserving calculation structure, local
reference locators tanpa PII; controlled verification script/reference calculation
terpisah dari production engine J dan reviewer sign-off.

**Progress:**
- [ ] Siapkan golden pack dan independent reference comparison per komponen.
- [-] Tutup difference material bersama D/H sebelum Formula Gate PASS.

## Formula Gate — prasyarat J

**Current: BLOCKED / NOT PASSED.** Gate PASS hanya jika semua berikut selesai:

- [ ] A safety verified; B source authority serta K period/run grain accepted.
- [ ] C compensation precedence/versioning dan D applicable policy resolved;
  E component treatment versioned; F critical readiness blockers enforced.
- [ ] H specification lengkap, monetary/rounding/effective rules dan statutory
  references valid untuk period target; owner menyetujui release scope.
- [ ] I golden pack component-level accepted, tanpa UNKNOWN material atau
  unexplained differences; excluded cases memiliki blocker eksplisit.

G1 mendukung operator review; full G2 tidak menjadi circular dependency untuk J.
Keputusan baru yang memengaruhi frozen formula membuka kembali gate terkait.

## PHASE J — Real Calculation Engine

**Objective:** deterministik menghitung dari authority snapshot dan memberi trace.

**Scope:** responsibilities konseptual `PayrollContextBuilder`, `PayrollInputSnapshot`,
`ComponentResolver`, `AttendancePayabilityAdapter`, `ApprovedOvertimeAdapter`,
`BPJSCalculator`, `TaxCalculator`, `DeductionResolver`, `PayrollCalculator`,
`PayrollTraceBuilder`. Reuse service existing; tidak refactor demi nama class.

**Deliverables:** source/policy/engine-versioned immutable inputs dan results,
component trace, cash/tax/employer totals, full adjustment recalc, idempotent retry
dan stale-authority guard. Overtime adapter mengonsumsi approved locked amount;
Payroll tidak mengambil alih calculation owner Overtime.

**Dependencies:** **Formula Gate PASS**, accepted K contract; persistence K dan
integration J dikerjakan berurutan sesuai kebutuhan, tanpa schema tebakan.

**Exit Criteria:** same snapshot/version menghasilkan hasil sama; tidak ada mutation
approved history, silent zero/fallback, duplicate amount atau unexplained net gap.

**Evidence:** focused formula/golden/rounding, source-lock/stale, adjustment,
snapshot immutability, idempotency dan net reconciliation tests.

**Progress:**
- [-] Implementasi engine setelah Formula Gate dan K contract accepted.
- [ ] Buktikan calculation/trace dan sambungkan G2 menggunakan snapshot nyata.

## PHASE K — Payroll Run

**Objective:** lifecycle enterprise melampaui current unique Employee-period row.

**Scope:** Regular, THR, Bonus, Off-cycle, Final Pay, Adjustment, Correction.

**Deliverables:** run type, period, pay date, participants, source revision,
calculation version, control totals, status, approval; Employee calculation revisions,
correction linkage, exclusion reasons, concurrency/idempotency dan audit history.
Setujui earning/tax/payment grain dan Site cost allocation sebelum schema. Tinjau
existing `(employee_id, period)` uniqueness/consumers, jangan menghapus compatibility
tanpa bukti dan strategi migrasi/recovery.

**Dependencies:** B/D/E/H conceptual grain design mendahului J; implementasi
schema/lifecycle di Batch 4 setelah kontrak accepted, A dan Formula Gate PASS.

**Exit Criteria:** dua run yang sah pada bulan sama tidak bertabrakan, retry tidak
duplicate, approved correction tidak overwrite, control totals = participant snapshots.

**Evidence:** accepted grain spec; disposable migration rerun/recovery rehearsal,
integration run types, concurrency, tenant guards dan historical compatibility.

**Progress:**
- [-] Sahkan conceptual run/period/revision grain dari B/D/E/H sebelum migration.
- [ ] Implementasikan run lifecycle/persistence dan integrasikan J/G2.

## PHASE L — Review & Approval

**Objective:** keputusan approval berdasarkan angka, perubahan, dan exceptions jelas.

**Scope:** previous payroll variance, zero/negative net, extreme change, missing data,
joiner/leaver/movement, salary change, manual adjustment, tax/BPJS anomaly.

**Deliverables:** review queue, previous comparable period basis, exception reason/
resolution, threshold policy, creator/reviewer/approver separation sesuai permission
policy disepakati; approval history dan source revision revalidation.
Zero/negative net tidak boleh disembunyikan dengan clipping tanpa accepted rule.

**Dependencies:** A permissions, J/K immutable calculations, D thresholds and role
decisions; G2 review/variance projection. Existing approval adapters tidak jadi owner baru.

**Exit Criteria:** actor tak berwenang ditolak, stale/critical unresolved run tidak
bisa approved, variance dapat ditelusuri, approved result terkunci dan audit lengkap.

**Evidence:** focused role-negative, stale/race approval tests, review/reload browser
flow dan owner acceptance contoh variance/exception.

**Progress:**
- [ ] Susun review/variance dan agreed approval action matrix.
- [ ] Implementasi approval guards, immutable evidence serta G2 variance indicator.

## PHASE M — Payment & Payslip

**Objective:** memisahkan approval, penyelesaian pembayaran, dan publikasi slip.

**Scope:** `CALCULATED`, `APPROVED`, `PAYMENT READY`, `PAID`,
`PAYSLIP PUBLISHED` sebagai fakta/lifecycle yang berbeda; bukan otomatis satu enum
linear. Approval tidak membuktikan paid; paid tidak otomatis mempublikasikan slip.

**Deliverables:** payment preparation, settlement reference/evidence, reconciliation,
failed/partial/retry/reversal handling dan publication policy terpisah. Direct bank
integration optional; file export bukan settlement evidence. Payslip memakai approved
snapshot dan owner/tenant guard; current mobile publication contract tetap berlaku
sampai perubahan policy/state disetujui, lalu web/mobile diselaraskan.

**Dependencies:** K/L approved snapshot, Bank authority B, D/POL-06/08 untuk
THR offset/Wagely/loan reconciliation; owner publication/payment policy.

**Exit Criteria:** PAID hanya dengan settlement evidence yang direkonsiliasi,
retry tidak double payment, publication authorized dan draft tetap tersembunyi.

**Evidence:** synthetic settlement/retry/partial/reversal tests, publication access
negatives, owner UAT payment proof dan slip; live bank action memerlukan izin sendiri.

**Progress:**
- [ ] Rancang dan implementasikan payment evidence/reconciliation workflow.
- [-] Sahkan publication policy dan implementasikan gate terpisah dari payment.

## PHASE N — Reporting & Reconciliation

**Objective:** laporan dapat direkonstruksi dari frozen Payroll snapshots.

**Scope:** Gross-to-Net, Payroll Register, Component Report, PPh21, BPJS,
Employer Cost, Client/Site Cost, Payment Reconciliation, Payroll Variance, YTD.

**Deliverables:** read-only report contracts, version/correction/YTD treatment,
control totals dan export filters sesuai scope UI. Historical identity/cost allocation
dibaca dari snapshot yang relevan, bukan current mutable master atau Assignment kini.

**Dependencies:** J/K/L locked/approved snapshots, M payment evidence; D tax/YTD
period rules dan B canonical Client/Site allocation.

**Exit Criteria:** detail = summary = export; totals reconcile ke run/component/
settlement snapshots; historical report stabil setelah master berubah; tenant-safe.

**Evidence:** focused snapshot/report/export parity, YTD correction cases, filter
scope negative tests dan owner report reconciliation.

**Progress:**
- [ ] Bangun report projections dari locked snapshots dan settlement evidence.
- [ ] Verifikasi control totals, historical stability, export dan YTD parity.

## PHASE O — Manual UAT & Production Gate

**Objective:** owner menerima operasi Payroll GMI end-to-end untuk controlled production.

**Scope:** source correction → readiness → calculate → Matrix/trace → review → approve
→ payment evidence → publication → reports, termasuk reopen/stale/correction/recovery.

**Deliverables:** owner UAT case pack, acceptance/issues register, versioned release
scope, target environment/change window, backup/restore and rollback plan, operator
guide, named release/incident owners dan production checklist. Persetujuan akhir
tetap terpisah dari deployment; task roadmap ini tidak memberi authorization tersebut.

**Dependencies:** A–N selesai untuk accepted release scope, G1/G2 lengkap,
Formula Gate PASS, applicable statutory/company-policy acceptance tersedia.

**Exit Criteria:** **REAL GMI PAYROLL READY FOR CONTROLLED PRODUCTION** hanya setelah
owner menerima UAT, semua mandatory checks selesai dan tidak ada unexplained failure,
P0/open material discrepancy, atau critical unresolved policy pada release scope.
Pytest green sendiri bukan production acceptance.

**Evidence:** focused automatic schema/migration smoke, import/syntax, route smoke,
authorization negatives, formula units, golden cases, rounding, snapshot immutability,
net reconciliation; integration/downstream dan browser checks pada flow yang berubah.
Catat PASS/FAIL/SKIP, root cause/fix/rerun dan coverage limit. Gunakan disposable data;
hindari pengulangan suite besar tanpa perubahan/failure baru. Manual UAT owner adalah
acceptance utama, tidak menggantikan integrity/security checks yang wajib.

**Progress:**
- [ ] Selesaikan focused automatic verification dan recovery evidence.
- [-] Owner manual UAT, policy acceptance dan final controlled-production sign-off.

## Evidence dan aturan update progress

Baseline audit tetap evidence, bukan execution checklist. Setiap fase yang dijalankan
nanti menambahkan link evidence di bagian Evidence fase tersebut dan ringkasan tanggal,
commit, scope, decision/version, checks, result, limitation serta owner acceptance.
Simpan completion proof di `docs/07-EVIDENCE/`; jangan membuat canonical architecture
baru dari test report. Update canonical Payroll/ADR hanya sesuai perubahan yang
benar-benar implemented/accepted. Centang fase hanya setelah exit criteria terpenuhi.

## NEXT EXECUTABLE BATCH

**Batch 1 — A + B + C (checkpoint desain C). Prioritas P0.** Alasannya: F01/F02
menyangkut isolation/authorization dan F03/F06 integritas/publikasi; B/C menghindari
formula dibangun di atas sumber mutable atau owner yang salah. C final tetap blocked
oleh POL-02/E; tidak ada salary precedence yang diasumsikan.

**Belum dijalankan. Menunggu pengguna review roadmap dan memberi izin implementasi.**
Saat disetujui, mulai dari Git/worktree preflight non-destructive dan trace targeted
findings A; preserve pekerjaan existing, gunakan disposable fixtures. Tidak ada push,
deployment, atau real-data mutation yang tersirat dari persetujuan batch lokal.
