---
title: Payroll GMI P0 — Kamus Komponen, Spesifikasi H dan Reference Pack I
document_type: reference
status: DRAFT
module: payroll
owner: payroll
last_verified: 2026-10-04
verified_against_commit: worktree
supersedes: []
code_references:
  - scripts/payroll/gmi_p0_contract.json
  - scripts/payroll/gmi_p0_reference.py
  - tests/test_payroll_gmi_p0_reference.py
  - services/payroll_components.py
  - services/payroll_compensation.py
---

# Payroll GMI P0 — spesifikasi dan pembanding lokal

Posisi draft ini adalah persiapan tahap 2–3 pada
[peta pemasangan owner](../../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#mulai-di-sini--peta-pemasangan-payroll-gmi).
Gunakan peta tersebut untuk urutan/status; dokumen ini dibuka untuk meninjau rumus,
komponen, sumber dan contoh. Ini bukan roadmap P0 yang berjalan terpisah.

Instruksi owner **“lanjut bantu jalankan P0”**, 4 Oktober 2026, ditindaklanjuti dengan
kamus 27 komponen, spesifikasi H v0.1, manifest sumber dan reference pack I yang bisa
dijalankan lokal. Default dari [proposal rancangan](gmi-payroll-design-and-proposed-answers.md)
menjadi baseline untuk contoh dan pengujian. Statusnya **DRAFT_REFERENCE**:
instruksi melanjutkan pekerjaan bukan pengesahan seluruh 74 jawaban, nominal nyata,
treatment statutory, atau tanggal efektif kebijakan.

**Checkpoint lokal H/I tersedia; Formula Gate tetap BLOCKED.** Engine produksi J,
pay-cycle runtime, approval, compensation activation dan database operational tidak
diubah. P0 menyeluruh masih memerlukan acceptance formula applicable dan rekonsiliasi
nyata. [Roadmap existing](../../06-EXECUTION/active-roadmaps/real-gmi-payroll.md)
tetap pemilik eksekusi; [Payroll canonical](../../05-MODULES/payroll.md) tetap kontrak
runtime. Tidak ada owner domain baru.

## 1. Artifact dan cara menjalankan

| Artifact | Isi |
|---|---|
| [Contract JSON](../../../scripts/payroll/gmi_p0_contract.json) | Versi `gmi.p0.reference.v0.1`, 27 kode existing, proposed method/metadata, source requirements, 10 kasus dan expected result yang ditentukan terpisah dari output runner. |
| [Reference runner](../../../scripts/payroll/gmi_p0_reference.py) | Pure Python/Decimal; tidak mengimpor app/production service, tidak membaca DB/workbook, tidak mengeluarkan instruksi bank/payslip. |
| [Tests P0](../../../tests/test_payroll_gmi_p0_reference.py) | Arithmetic independen, boundary kalender, coverage rate, unknown sources, noncash, settlement dan deduction guards. |
| [Evidence P0](../../07-EVIDENCE/payroll-gmi-p0-reference-2026-10-04.md) | Hasil pengujian, regression scope, dokumentasi dan batas checkpoint ini. |

Jalankan dari root repository:

```bash
.venv/bin/python scripts/payroll/gmi_p0_reference.py
.venv/bin/python -m pytest -q tests/test_payroll_gmi_p0_reference.py tests/test_payroll_batch3_reference.py
```

Exit code runner 0 berarti hasil reference sesuai expected sintetis atau blocker
yang memang diharapkan terpasang. **Tidak berarti Formula Gate PASS.** Laporan JSON
menyebut `production_authorized=false`, `real_reconciliation_complete=false`,
`formula_gate=BLOCKED` dan `final_net_pay=null`. Delapan kasus menguji arithmetic atau
penolakan; dua kasus statutory melaporkan BLOCKED. Semua kolom rekonsiliasi nyata
masih UNKNOWN; cached workbook tidak dimasukkan sebagai accepted expected result.

## 2. Kontrak bersama seluruh formula H v0.1

| Elemen | Spesifikasi draft |
|---|---|
| Versi/policy | `gmi.p0.reference.v0.1`; state `DRAFT_REFERENCE`. Versi desain bukan accepted production policy. |
| Effective date | `effective_from=null`, `effective_to=null` sampai scope dan tanggal aktual diterima. Tanggal dokumentasi bukan tanggal mulai kebijakan. |
| Scope | Tenant + canonical Employee + earning interval + run type + revision. Scope kompensasi memakai canonical Site + Position; Employee exception linked baseline. Client tetap owner komersial terpisah. |
| Source authority | Employment/Assignment bertanggal, approved compensation versions, approved+locked Timesheet dan approved Overtime dalam locked period sesuai ADR-005. Reference sintetis hanya mencontohkan bentuk input, tidak memverifikasi approval aktual. |
| Rate | Decimal string, currency IDR dan unit eksplisit. Rate tidak diterka dari label kolom atau profile legacy. Tidak ada nominal nyata dalam fixtures. |
| Precision/rounding | Precision 28; jumlahkan unrounded slices dahulu, lalu IDR 1 `ROUND_HALF_UP` sekali per komponen nonstatutory. Statutory rounding tetap unresolved dan tidak mengikuti default ini otomatis. |
| Boundary | Start dan last entitled day inklusif. Effective new rate mulai pada tanggalnya; slice sebelumnya selesai sehari sebelum itu. Employment end date harus dinormalisasi dari semantics sumber, bukan langsung dianggap last entitled day. |
| Interval | Reference menerima interval maksimal 366 hari dan tanggal ISO eksplisit. Episode/rate overlap diblokir; seluruh hari employment eligible wajib mempunyai tepat satu rate. Gap rehire bukan employment eligible. |
| Trace tujuan | Formula ID/version, component, period, source IDs/revisions, dated rate slices, eligible/payable units, raw amount dan rounded amount. Runner hanya menghasilkan trace sintetis; persistence snapshot tetap concern K. |
| Zero/unknown | Zero memerlukan source/zero declaration yang sah; missing membership/rate/ledger/tax bukan zero. Missing statutory output menghasilkan null/blocker. |
| Negative/correction | Amount deduction nonnegatif; earning reversal bertipe dan linked original. Negative net memerlukan review, bukan otomatis dipotong menjadi zero. Tax refund perlu rule applicable; angka negatif preview bukan sertifikasi refund. |
| Immutability | Approved production snapshots tidak dihitung ulang oleh perubahan master. Recalculation draft memerlukan source revision baru; koreksi approved memakai linked adjustment/reversal. |

Rate resolver existing tetap canonical untuk memilih baseline/exception. Reference
tidak melakukan source resolution kedua: ia menerima slice sintetis yang sudah
ditentukan. Missing baseline diperbaiki melalui authoring/approval baseline existing,
bukan membuka standalone override atau bypass conflict/tenant guards.

## 3. Kamus komponen 27 kode

Semua rows pada JSON memiliki `runtime_category`, `runtime_source`, workbook locator,
Formula ID, source group, proposed method, proposed metadata dan activation flag
false. Kode/source/category existing dipertahankan untuk traceability. Nama usulan
berasal dari [workbook evidence](../../07-EVIDENCE/gmi-payroll-workbook-review-2026-10-04.md);
tidak mengganti nama/kategori runtime dengan diam-diam.

| Kode | Peran/method draft | Source group | Batas yang wajib dijaga |
|---|---|---|---|
| BASE | MONTHLY calendar prorata atau DAILY payable units | COMPENSATION | Unit, nominal dan versi approved harus eksplisit. |
| FIX_OT | Fixed allowance; monthly prorata | COMPENSATION | Terpisah dari actual OT; tidak menjadi bukti pelunasan hak lembur. |
| POSITION_ALLOWANCE | Fixed monthly allowance; calendar prorata | COMPENSATION | Mengikuti rate slice eligible, bukan jabatan hari ini saja. |
| DAILY_ALLOWANCE | MONTHLY atau DAY, eksplisit pada rate card | COMPENSATION_TIME | Nama “Daily” tidak menentukan unit. |
| SHIFT_ALLOWANCE | MONTHLY atau SHIFT, eksplisit pada rate card | COMPENSATION_TIME | Approved payable shifts untuk basis SHIFT. |
| TRANSPORT | MONTHLY atau DAY, eksplisit pada rate card | COMPENSATION_TIME | Bukan otomatis hari hadir. |
| OTHER | Typed approved earning/reversal | ADJUSTMENT | Nature/tax treatment per transaksi; tidak memodifikasi master rate. |
| JKK_EMPLOYER | Employer noncash contribution | BPJS | Risk/rate/base/period belum diisi. |
| JKM_EMPLOYER | Employer noncash contribution | BPJS | U merupakan aggregate workbook, harus dipecah dengan authority sah. |
| JHT_EMPLOYER | Employer noncash contribution | BPJS | Tidak ditambah ke cash lalu dipotong lagi. |
| JP_EMPLOYER | Employer noncash contribution | BPJS | Cap/tahun applicable belum diisi. |
| HEALTH_EMPLOYER | Employer noncash contribution | BPJS | Program, base/cap dan bulan iuran perlu authority. |
| MEDICAL | Approved claim; entitlement/balance terpisah | MEDICAL | Nature allowance/reimbursement dan year boundary belum disahkan. |
| THR | Earning obligation sebelum settlement | THR | Hak, basis, continuity dan tax belum dihitung oleh reference. |
| BACKPAY_CANDIDATE | Kekurangan gaji/linked earning correction | ADJUSTMENT | Workbook sign positif; alasan dan periode asal tetap diperlukan. |
| ACTUAL_OT | Consume approved upstream amount | OVERTIME | Tidak memakai AE/AF untuk membentuk statutory OT baru. |
| LOAN | Authorized installment dari ledger | LEDGER | Balance, consent, batas dan reversal history; bukan scalar Excel. |
| REG | Legacy Registrasi, blocked | REG | Makna aktual, legal basis dan consent belum tersedia. |
| WAGELY | Usulan previous-payment allocation/clearing | EWA | Runtime tetap DEDUCTION; reference menolak sebagai deduction kedua. Kontrak migrasi treatment belum diterima. |
| THR_OFFSET | Linked prior THR payment allocation | THR_PAYMENT | AA=AL bukan bukti payment; tidak mengurangi taxable earning otomatis. |
| OTHER_DEDUCTION | Authorized ledger deduction | LEDGER | Alasan, consent dan priority applicable perlu evidence. |
| UNPAID_ABSENCE | Separate monthly unpaid pricing, blocked | ABSENCE | Basis/divisor belum accepted; DAILY tidak dipotong base dua kali. |
| JHT_EMPLOYEE | Employee contribution | BPJS | AP aggregate harus dipecah dari source program. |
| JP_EMPLOYEE | Employee contribution | BPJS | Cap/base/tahun applicable belum diisi. |
| HEALTH_EMPLOYEE | Employee contribution | BPJS | Membership dan rule contribution month belum diisi. |
| PPH21 | Applicable TER/final tax rule, blocked | TAX | Tidak mengadopsi annualized_simplified atau taxable base Excel. |
| WORKBOOK_TOTALS | Comparison only | WORKBOOK | Subtotal bukan earning/deduction tambahan. |

`taxable_pph21`, `bpjs_tk_base` dan `bpjs_health_base` tetap null pada seluruh draft
rows. Cash-payable/classification usulan tidak cukup untuk activation. Untuk Q/R/S,
fixed/variable ditentukan unit/nature yang diterima; JSON tidak menebaknya. THR/OT
wage-base inclusion juga perlu accepted treatment tersendiri sebelum H freeze.
Catalog produksi `services/payroll_components.py` tetap 27 PROPOSED dengan treatment
unresolved; reference JSON bukan source produksi dan tidak di-load oleh API.

## 4. Spesifikasi per formula

Seluruh formula mewarisi authority, version/effective/rounding contract bagian 2.
Kolom “company rule” di bawah adalah proposal nonstatutory dari dokumen rancangan;
kolom “pending” berarti belum mempunyai applicable accepted rule/rate.

| Formula ID / Business name | Inputs dan rate | Formula/metode | Company rule / statutory boundary | Contoh sintetis / edge cases |
|---|---|---|---|---|
| GMI-PAY-CAL-001 — Earning period dan payday | Explicit year/month, scheme, versioned bank calendar | CUTOFF: previous 16–current 15, payday min(30,last day); CALENDAR: 1–last, payday next-month 10; mundur ke business day | Accepted direction P01-A1/A2/A4; February substitution masih default draft | Sep 2026 calendar payday 10 Okt → 9 Okt; Feb 2027 cutoff payday 28 Feb → 26 Feb; leap/cross-year/holiday. |
| GMI-PAY-BASE-001 — Gaji pokok | Approved monthly rate slices + employment episodes, atau DAILY rate + approved payable units | MONTHLY `round(Σ(rate_slice × eligible_days_slice / full_period_days))`; DAILY `round(rate × payable_units)` | Calendar employment prorata direction accepted; denominator, unit and rounding detail draft P02-Q2/Q3/Q5 | 3,1 juta ×15/31 =1,5 juta; rehire gap; leaver; leap; multiple rates; rate gaps/overlap rejected. |
| GMI-PAY-ALLOW-001 — Tunjangan | Per-component approved rate/unit/rule; employment or time units | Monthly fixed uses BASE monthly method; DAY/SHIFT uses quantity × unit rate | FIX_OT/Position monthly draft; Q/R/S explicit unit. FULL_AMOUNT or other rule requires separate acceptance | Monthly allowance 310 ribu ×15/31 =150 ribu; daily 10 ribu ×22 payable units =220 ribu; name alone insufficient. |
| GMI-PAY-OT-001 — Actual OT | Approved calculation amount/revision and locked Overtime period linked Timesheet | Sum applicable approved amounts; no rate reconstruction in Payroll | ADR-005 canonical authority; statutory rate/multiplier/rounding belong upstream accepted policy | Synthetic approved amount 250 ribu is consumed once; reopened/mismatched/duplicate source blocks. Source authorization remains existing service regression, not offline reference. |
| GMI-PAY-ABS-001 — Unpaid absence | Approved unpaid classification + explicit accepted monetary basis/divisor | MONTHLY separate deduction once after employment prorata; DAILY unpaid excluded from payable units, no second base deduction | Pricing P05 unresolved. `(BASE+FIX_OT)/Project Schedule` is workbook candidate only | Runner rejects UNPAID_ABSENCE input until policy integration; paid leave/off not automatically unpaid. |
| GMI-PAY-THR-001 — THR obligation | Applicable entitlement rule, dated wage bases, employment continuity, tax facts | Compute gross/net obligation separately from prior settlement; reference only tests supplied net and allocation | Applicable statutory eligibility/basis/rounding/effective period pending validation; no synthetic entitlement engine | Supplied obligation net3 juta + linked settled3 juta gives outstanding0. Actual obligation and payment need independent evidence. |
| GMI-PAY-ADJ-001 — Backpay/Other/Medical | Typed approved transaction, source/origin period, original ref for reversal; medical approved claim/entitlement | Signed earning line; never overwrite baseline/profile. Claim amount distinct from budget accrual | Nature-specific statutory treatment pending. Medical budget/12 in workbook is balance evidence, not accepted automatic cash earning | +150 ribu backpay or linked −150 ribu reversal; missing original ref rejected. Claim/cross-year balance owner not implemented here. |
| GMI-PAY-DED-001 — Ledger deduction | Approved balance/consent/installment, transaction/ref and original reversal history | Loan installment ≤ outstanding; reversal ≤ authorized original remaining amount; unique transaction; other ledger deduction consumes approved amount | REG blocked; priority/max deductions/negative net require applicable acceptance | 1 juta−250 ribu=750 ribu; reversal restores1 juta; duplicate/over-balance rejected. Reference not a persistent ledger. |
| GMI-PAY-BPJS-001 — Contributions | Membership/program, base inclusion, rate/cap/risk, contribution month/effective official rule | Separate employer and employee program outputs; aggregate/reconcile liabilities by applicable month | Rates/caps/program bases/rounding unresolved; component-family ID not frozen per-program formula yet | REC-07 BLOCKED. Synthetic employer100 ribu affects employer-cost preview, not employee cash; does not certify statutory amount. |
| GMI-PAY-TAX-TER-001 — PPh21 | Tax subject/PTKP/method, component tax treatment, explicit masa, YTD and prior withholding, applicable official version | Aggregate applicable income/runs by employer+Employee+tax masa; apply TER/final reconciliation under accepted rule | Actual target/profile/YTD and boundary examples pending. No annualized simplified fallback | REC-08 BLOCKED; `tax_preview` only supplied synthetic input. No actual withholding/TER/refund calculated. |
| GMI-PAY-NET-001 — Cash, cost and settlements | Rounded cash earnings, employer noncash, authorized deductions, independently computed tax, linked allocations | Cash gross=sum cash earnings; employer cost=cash gross+employer contributions; net entitlement=cash gross−employee deductions−tax; remaining=net−prior settled allocations | Taxable gross requires separate accepted statutory treatment. THR/Wagely allocations affect remaining payment, not earning recognition | Cash3 juta, employer100 ribu: cash remains3 juta, cost3,1 juta. EWA500 ribu gives remaining2,5 juta; duplicate/over-allocation/negative net blocked. |

Reference coverage is narrower than full H: OT/source locks tested through existing
runtime regressions; absence pricing, THR entitlement, medical balance, statutory
formula and complete persistent ledger are not implemented by this script. A ledger
reversal caller must supply remaining authorized reversal amount/history; offline
checks use supplied `reversed_amount` and do not certify ledger history across runs.
Original IDs, consent and
source references cannot be invented for production.

Signed cash-reference corrections saat ini terbatas pada OTHER/BACKPAY_CANDIDATE.
Medical correction dan nature-specific statutory treatment masih pending; approved
claim tidak otomatis menjadi full medical balance/reversal engine.

## 5. Reference pack I dan struktur rekonsiliasi

Expected nonstatutory amounts in JSON were calculated from explicit synthetic
rates/intervals, not read from this runner or copied from individual workbook rows.
Extra tests cover leap day, calendar boundaries, DAILY, component rounding, employer
noncash, Wagely/EWA allocation, negative net and reversal guards.

| Case | Reference result | Workbook / corrected statutory / real difference |
|---|---|---|
| REC-01 normal cutoff | BASE 3.100.000 for31 eligible days | UNKNOWN; approved real rate/time/profile missing. |
| REC-02 calendar | 1–30 Sep2026, payday10 Oct→9 Oct | UNKNOWN; actual pay-group/bank calendar missing. |
| REC-03 joiner | BASE1.500.000 for15/31 days | UNKNOWN; actual employment/rate/tax facts missing. |
| REC-04 leaver/rehire | BASE2.000.000 for two10-day episodes in30-day period | UNKNOWN; actual episodes/final tax missing. |
| REC-05 rate change | BASE4.500.000 for15 days at3 juta +15 days at6 juta | UNKNOWN; approved dated rates/Assignment missing. |
| REC-06 THR settlement | Preview outstanding0 for supplied net3 juta settled3 juta | UNKNOWN; entitlement/tax/payment facts missing. |
| REC-07 BPJS | BLOCKED; no amount invented | UNKNOWN; membership, rule/risk/base/cap/month missing. |
| REC-08 PPh21 | BLOCKED; no amount invented | UNKNOWN; year/masa/profile/treatment/YTD/examples missing. |
| REC-09 ledger | Balance750.000 after authorized installment250.000 | UNKNOWN; approved real opening balance/consent/history missing. |
| REC-10 duplicate source | `rate_slice_overlap`, rejected even equal nominal | UNKNOWN; actual import mapping/source lineage missing. |

Runner fields `workbook`, `normalized_synthetic`, `corrected_statutory`, `difference`,
`reason` deliberately distinguish arithmetic testing from real comparison. The
real columns remain null and reason UNKNOWN until controlled accepted data is
available. Existing reconciliation categories remain MATCH, ROUNDING, EXCEL TYPO,
LEGACY RULE, REGULATION CORRECTION, POLICY DIFFERENCE, UNKNOWN. Expected production
tolerance IDR0 after same quantization is a proposal, not accepted statutory rounding.

Full I pack must later include a component-level row for every applicable earning,
deduction, tax, employer contribution and settlement, with formula/source/rule
versions and independent reviewer. This pack establishes the structure and
nonstatutory examples; it does not close full component-level statutory reconciliation.

## 6. Source manifest dan tindakan saat data belum ada

JSON `source_requirements` identifies source groups per component. Every case has
`missing_sources`; no empty field is treated as zero. This is a requirements
manifest, not a claim that operational source IDs/rates have been populated.

| Paket sumber | Owner existing / bentuk input yang diperlukan | P0 treatment |
|---|---|---|
| Site/Position/Employee mapping + employment | Organization/Employee/Assignment canonical IDs and dated episodes | Label workbook cannot authorize mapping; stage/quarantine duplicates and mixed year. |
| Pay groups and bank calendar | Payroll draft policy with Site, explicit effective dates, scheme and calendar version | Draft calendar examples ready; actual cutover/date/calendars missing. |
| Compensation | Approved Site+Position baseline, applicable linked exception, exact values/units/currency/effective version | Resolve through existing service; missing/conflict remains blocker. |
| Time/OT | Approved+locked Timesheet and approved OT +matching locked period | Preserve ADR-005; no second Attendance writer or raw-event fallback. |
| BPJS | Finance membership +validated applicable rule version/risk/cap/contribution month | REC-07 and final amount blocked. |
| Tax | Finance tax profile +accepted treatment/rule/year/masa/YTD ledger and independent examples | REC-08 and final net blocked. |
| Special transactions | Approved reason/origin period, medical claim/entitlement, THR obligation and linked payment evidence | Earning, entitlement and settlement kept distinct. |
| Ledger/EWA | Approved opening balances or explicit zero declaration, consent, immutable installment/reversal/provider transactions | No scalar-to-balance conversion; REG disabled pending legal basis/consent. |
| Reviewer/activation | Actual maker/approver/Finance/Tax accounts, release scope and authorized target | No account assignment, migration or production approval inferred. |

## 7. Kelanjutan P0 pada roadmap existing

Owner mengoreksi arah pada 4 Oktober: **bangun modul draft yang bisa disesuaikan
tanpa menunggu jawaban operator/data attendance, dengan kedua skema bersama**.
Reference pack di dokumen ini tetap pembanding independen; bukan production engine.

1. Checkpoint UI tersedia pada **Payroll → Rancangan & Simulasi**: dua kalender,
   input/metode earning, potongan dan alokasi terdahulu memakai nilai sintetis.
   Statutory/final net tetap belum dikonfigurasi. Lihat
   [kontrak preview](../../05-MODULES/payroll.md#gmi-draft-design-and-simulation).
2. Lanjutkan kontrak konfigurasi versioned dan run/review draft memakai fixtures.
   Head Office konteks utama; SII referensi pola outsourcing, tanpa mapping/peserta
   nyata. Review dapat berlangsung bersamaan dengan drafting H/I/J/K/G2.
3. Saat sumber operasional tersedia, lengkapi target year/cohort, applicable
   statutory, rate/time/ledger dan approved source manifest; data nyata tetap di
   tempat berizin. Close material UNKNOWN sebelum H freeze/I acceptance.
4. Formula Gate PASS diperlukan sebelum kalkulasi/approval **aktual**, bukan untuk
   seluruh pembangunan modul. Rehearsal memakai resource disposable; pengesahan
   kebijakan, migration/activation operational mengikuti mandat target tersendiri.
