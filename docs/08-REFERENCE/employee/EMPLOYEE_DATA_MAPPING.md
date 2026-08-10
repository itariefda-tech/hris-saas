---
title: "Employee Data Tab 6 - Legacy Data Mapping"
document_type: reference
status: ACTIVE
module: employee
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references: []
---

> Reference only. Canonical module documentation and accepted ADRs take precedence.

# Employee Data Tab 6 - Legacy Data Mapping

Last updated: 2026-07-14
Source roadmap: `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/82-EMPLOYEE_DATA_ROADMAP.md`
Phase: 1 - Finalize Data Contract

## Mapping Principles

- Mapping is additive. Keep legacy columns until new tables are backfilled and runtime reads are proven.
- `nik` currently means employee number in UI, not national identity number.
- `site_id`, `client_id`, and `branch_id` are deployment scope fields and should not become Employee Data Tab 6 classifications.
- Sensitive values must be masked before any new Employee Data Tab 6 UI exposes them.

## Outsource Client Spreadsheet Mapping - 2026-07-14

This mapping locks the 69-field spreadsheet shape from the prospective outsource user into Employee Data Tab 6. Ambiguous fields are intentionally decided here so UI/UX can be tested manually before coding.

Decision summary:

- `NPWP` is stored as Legal & Compliance `npwp`, and may be displayed as a reference in Personal Identity or Payroll & Finance.
- `Divisi_Project` is placed in Employment > Work Information for this Employee Data Tab 6 pass. It remains a candidate for Assignment & Deployment after the employee UI is accepted.
- `Status_Bekerja` is the operational employment status in Employment Detail.
- `Gol_Darah` stays in Personal > Basic Information. Add On > Medical may show it as read-only reference.
- `No_BPJS_Kesahatan` is normalized to `No_BPJS_Kesehatan` and stored in Legal & Compliance. Add On > Medical may show it as read-only reference.
- `KET` is stored in Add On > Notes as general employee notes.
- `Tempat_Tanggal_Lahir` is interpreted as spouse birth place/date notes until source data is split into structured spouse birth fields.
- Children fields `Nama_anak(n)` and `TTL_anak(n)` must migrate to repeatable family member rows, not fixed child columns.

| No | Source field | Employee tab | Child tab / section | Target entity | Target field | Type | Sensitivity | Migration / UI decision |
|---:|---|---|---|---|---|---|---|---|
| 1 | NIK | Personal | Basic Information | employees | employee_number | string | public_work | Trim; keep as employee number, not KTP number. |
| 2 | Nama | Personal | Basic Information | employees | full_name | string | public_work | Trim as legal/display full name. |
| 3 | NPWP | Legal & Compliance | Tax compliance | employee_legal_compliances | compliance_number | string | restricted | Create `compliance_type=npwp`; show reference in payroll/tax views when needed. |
| 4 | Tempat Lahir | Personal | Basic Information | employee_personal_profiles | birth_place | string | sensitive | Trim. |
| 5 | Tanggal Lahir | Personal | Basic Information | employee_personal_profiles | birth_date | date | sensitive | Parse to ISO date. |
| 6 | Alamat KTP | Personal | Identity & Address | employee_addresses | address_line | text | sensitive | Create registered/KTP address. |
| 7 | Kelurahan | Personal | Identity & Address | employee_addresses | subdistrict | string/reference | sensitive | Registered address component. |
| 8 | Kecamatan | Personal | Identity & Address | employee_addresses | district | string/reference | sensitive | Registered address component. |
| 9 | Kota KTP | Personal | Identity & Address | employee_addresses | city | string/reference | sensitive | Registered address city/regency. |
| 10 | Kode Pos | Personal | Identity & Address | employee_addresses | postal_code | string | sensitive | Trim as string to preserve leading zeros. |
| 11 | Alamat_(2) | Personal | Identity & Address | employee_addresses | address_line | text | sensitive | Create domicile/secondary address. |
| 12 | Kota_(2) | Personal | Identity & Address | employee_addresses | city | string/reference | sensitive | Domicile/secondary city. |
| 13 | HP_(1) | Personal | Basic Information | employee_personal_profiles | primary_phone | string | internal | Normalize phone display. |
| 14 | HP_(2) | Personal | Basic Information | employee_personal_profiles | secondary_phone | string | internal | Normalize phone display. |
| 15 | NO_KTP | Personal | Identity & Address | employee_personal_profiles or employee_legal_compliances | national_id_number / compliance_number | string | restricted | Store as national identity; create `compliance_type=ktp` when legal compliance workflow is enabled. |
| 16 | MasaBerlaku_KTP | Personal | Identity & Address | employee_legal_compliances | expiry_date | date/null | restricted | Attach to KTP compliance; allow null/lifetime values. |
| 17 | Gender | Personal | Basic Information | employee_personal_profiles | gender | enum | internal | Normalize to `male`/`female`. |
| 18 | Agama | Personal | Basic Information | employee_personal_profiles | religion | string/reference | sensitive | Trim; later map to reference. |
| 19 | Gol_Darah | Personal | Basic Information | employee_personal_profiles | blood_type | enum | sensitive | Normalize A/B/AB/O/unknown; Medical may display reference. |
| 20 | Pendidikan_Terakhir | Education & Experience | Education | employee_educations | education_level | string/reference | internal | Create latest education row. |
| 21 | Institusi | Education & Experience | Education | employee_educations | institution_name | string | internal | Latest education row. |
| 22 | Jurusan | Education & Experience | Education | employee_educations | major | string | internal | Latest education row. |
| 23 | Tahun_Lulus | Education & Experience | Education | employee_educations | end_year | integer/string | internal | Parse year when possible. |
| 24 | Rekening_Bank | Payroll & Finance | Bank account | employee_finance_profiles | bank_name | string/reference | restricted | Bank name/reference. |
| 25 | Kantor_Cabang_Bank | Payroll & Finance | Bank account | employee_finance_profiles | bank_branch_name | string | restricted | Keep as branch display name. |
| 26 | No_Rekening | Payroll & Finance | Bank account | employee_finance_profiles | bank_account_number | string | restricted | Remove spaces for storage; mask in UI/export. |
| 27 | Nama Pemilik Rekening | Payroll & Finance | Bank account | employee_finance_profiles | bank_account_name | string | restricted | Trim. |
| 28 | Tanggal_Masuk | Employment | Employment Detail | employee_employments | join_date | date | internal | Parse to ISO date. |
| 29 | Status_Bekerja | Employment | Employment Detail | employee_employments | employment_status | enum/string | internal | Operational work status; normalize to active/inactive/etc. when values are known. |
| 30 | Departement | Employment | Reporting Structure | employee_employments | department_name / department_id | string/reference | internal | Store display name until department master exists. |
| 31 | Divisi_Project | Employment | Work Information | employee_employments | project_or_division_name | string/reference | internal | Kept in Employment for current UI; candidate for Assignment & Deployment later. |
| 32 | Jabatan | Employment | Reporting Structure | employee_employments | position_name / position_id | string/reference | public_work | Store display name until position master exists. |
| 33 | Level_Jabatan | Employment | Reporting Structure | employee_employments | job_level_name / job_level_id | string/reference | internal | Store display name until job level master exists. |
| 34 | Status_Karyawan | Employment | Employment Detail | employee_employments | employment_type | enum/string | internal | Permanent/contract/outsourced/etc. |
| 35 | Tanggal_NonAktif | Employment | Employment Detail | employee_employments | last_working_date | date | internal | Required when inactive/resigned/terminated. |
| 36 | Ket_NonAktif | Employment | Employment Detail | employee_employments | exit_reason | text | internal | Inactive/exit reason. |
| 37 | Nama_Jenis_Sertifikasi | Education & Experience | Certification | employee_certifications | certification_name | string | internal | Create certification row. |
| 38 | Tahun_Sertifikasi | Education & Experience | Certification | employee_certifications | issued_year | integer/string | internal | Parse year when possible. |
| 39 | Kepemilikan_KTA | Legal & Compliance | KTA | employee_legal_compliances | verification_status / ownership_status | enum/string | restricted | Create `compliance_type=kta`; map ownership/status. |
| 40 | MasaBerlaku_KTA | Legal & Compliance | KTA | employee_legal_compliances | expiry_date | date | restricted | KTA expiry. |
| 41 | Status_SKCK | Legal & Compliance | SKCK | employee_legal_compliances | verification_status / ownership_status | enum/string | restricted | Create `compliance_type=skck`. |
| 42 | MasaBerlaku_SKCK | Legal & Compliance | SKCK | employee_legal_compliances | expiry_date | date | restricted | SKCK expiry. |
| 43 | Status_PTKP | Payroll & Finance | Tax profile | employee_finance_profiles | tax_status | string/reference | restricted | Payroll tax status. |
| 44 | NO_KartuKeluarga | Personal | Family Information | employee_personal_profiles or employee_legal_compliances | family_card_number | string | restricted | Store family card number; mask by default. |
| 45 | Nama_Ibu_Kandung | Personal | Family Information | employee_personal_profiles | mother_maiden_name | string | restricted | Sensitive identity recovery field; mask by default. |
| 46 | Nama_suami_istri | Personal | Family Information | employee_family_members | full_name | string | sensitive | Create spouse family member row. |
| 47 | Tempat_Tanggal_Lahir | Personal | Family Information | employee_family_members | birth_notes | text | sensitive | Interpreted as spouse TTL text until split into structured birth place/date. |
| 48 | No_KTP_suami_istri | Personal | Family Information | employee_family_members | national_id_number | string | restricted | Spouse identity number. |
| 49 | Nama_anak(1) | Personal | Family Information | employee_family_members | full_name | string | sensitive | Create child row priority 1. |
| 50 | TTL_anak(1) | Personal | Family Information | employee_family_members | birth_notes | text | sensitive | Child row priority 1 TTL text. |
| 51 | Nama_anak(2) | Personal | Family Information | employee_family_members | full_name | string | sensitive | Create child row priority 2. |
| 52 | TTL_anak(2) | Personal | Family Information | employee_family_members | birth_notes | text | sensitive | Child row priority 2 TTL text. |
| 53 | Nama_anak(3) | Personal | Family Information | employee_family_members | full_name | string | sensitive | Create child row priority 3. |
| 54 | TTL_anak(3) | Personal | Family Information | employee_family_members | birth_notes | text | sensitive | Child row priority 3 TTL text. |
| 55 | Kepemilikan_SIM_A | Legal & Compliance | Driver license | employee_legal_compliances | verification_status / ownership_status | enum/string | restricted | Create `compliance_type=sim_a`. |
| 56 | MasaBerlaku_SIM_A | Legal & Compliance | Driver license | employee_legal_compliances | expiry_date | date | restricted | SIM A expiry. |
| 57 | Kepemilikan_SIM_C | Legal & Compliance | Driver license | employee_legal_compliances | verification_status / ownership_status | enum/string | restricted | Create `compliance_type=sim_c`. |
| 58 | MasaBerlaku_SIM_C | Legal & Compliance | Driver license | employee_legal_compliances | expiry_date | date | restricted | SIM C expiry. |
| 59 | Nama_KontakDarurat | Personal | Emergency Contact | employee_emergency_contacts | full_name | string | sensitive | Create primary emergency contact. |
| 60 | Hubungan | Personal | Emergency Contact | employee_emergency_contacts | relationship | enum/string | sensitive | Emergency relation. |
| 61 | No_telp_KontakDarurat | Personal | Emergency Contact | employee_emergency_contacts | phone_number | string | sensitive | Normalize phone display. |
| 62 | Size_Baju | Add On | Physical | employee_additional_profiles | uniform_size | string/reference | internal | Uniform/shirt size. |
| 63 | Size_Sepatu | Add On | Physical | employee_additional_profiles | shoe_size | string/reference | internal | Shoe size. |
| 64 | TinggiBadan | Add On | Physical | employee_additional_profiles | height_cm | decimal/integer | sensitive | Store in centimeters when possible. |
| 65 | BeratBadan | Add On | Physical | employee_additional_profiles | weight_kg | decimal/integer | sensitive | Store in kilograms when possible. |
| 66 | Email | Personal | Basic Information | employee_personal_profiles | personal_email | email | sensitive | Use as contact email; sync to work/login email only if policy requires. |
| 67 | No_BPJS_Kesahatan | Legal & Compliance | BPJS Kesehatan | employee_legal_compliances | compliance_number | string | restricted | Normalize label to `No_BPJS_Kesehatan`; create `compliance_type=bpjs_kesehatan`. |
| 68 | No_BPJSTK | Legal & Compliance | BPJS TK | employee_legal_compliances | compliance_number | string | restricted | Create `compliance_type=bpjs_tk`. |
| 69 | KET | Add On | Notes | employee_additional_profiles | notes | text | internal | General notes. If later proven employment-only, show filtered copy in Employment. |

## Legacy Employees Table Mapping

| Legacy field | Target entity | Target field | Type | Required | Unique | Sensitivity | Migration transformation | Status |
|---|---|---|---|---:|---:|---|---|---|
| id | employees | id | integer | yes | yes | internal | keep as legacy root id | keep |
| nik | employees | employee_number | string | yes | tenant scoped | public_work | trim; keep exact value | keep/rename later |
| name | employees | full_name | string | yes | no | public_work | trim | keep/rename later |
| email | employee_employments | work_email | email | yes legacy | tenant scoped | internal | lowercase and trim | keep compatibility |
| email | users | email | email | login policy | tenant scoped | internal | keep synchronized where login exists | keep compatibility |
| no_hp | employee_personal_profiles | primary_phone | string | yes legacy | optional tenant scoped | internal | trim and normalize phone display | move later |
| address | employee_addresses | address_line | text | yes legacy | no | sensitive | create primary address with type `registered` or `domicile` pending user confirmation | move later |
| gender | employee_personal_profiles | gender | enum | yes | no | internal | map `Laki-laki` to `male`, `Perempuan` to `female` | normalize |
| status_nikah | employee_personal_profiles | marital_status | enum | yes legacy | no | sensitive | map `Belum menikah` to `single`, `Menikah` to `married`, `Cerai` to `divorced` | normalize |
| notes | employee_additional_profiles | notes | text | no | no | internal | trim | move later |
| is_active | employees | is_active | boolean | no | no | internal | keep 0/1 compatibility | keep |
| created_at | employees | created_at | datetime | no | no | internal | keep | keep |
| site_id | assignments/module | site_id | integer | no | no | internal | use as fallback only when active assignment missing | deprecated in employee core |
| client_id | assignments/module | client_id | integer | no | no | internal | use as fallback only when active assignment missing | deprecated in employee core |
| branch_id | assignments/module | branch_id | integer | no | no | internal | use as fallback only when active assignment missing | deprecated in employee core |
| deleted_at | employees | deleted_at | datetime | no | no | internal | keep | keep |
| deleted_by | employees | deleted_by | integer | no | no | internal | keep | keep |
| delete_reason | employees | delete_reason | text | no | no | internal | keep | keep |
| created_by_user_id | employees | created_by_user_id | integer | no | no | internal | keep | keep |
| updated_by_user_id | employees | updated_by_user_id | integer | no | no | internal | keep | keep |
| updated_at | employees | updated_at | datetime | no | no | internal | keep | keep |
| tenant_id | employees | tenant_id | integer | yes | no | internal | keep | keep |
| place_of_birth | employee_personal_profiles | birth_place | string | no | no | sensitive | trim | move |
| date_of_birth | employee_personal_profiles | birth_date | date | no | no | sensitive | validate ISO date when present | move |
| religion | employee_personal_profiles | religion | string/reference | no | no | sensitive | trim; later map to reference | move |
| blood_type | employee_personal_profiles | blood_type | enum | no | no | sensitive | normalize to A/B/AB/O/unknown | move |
| nationality | employee_personal_profiles | nationality | string/reference | no | no | internal | default `Indonesia` when blank | move |
| province | employee_addresses | province | string/reference | no | no | sensitive | trim | move |
| city | employee_addresses | city | string/reference | no | no | sensitive | trim | move |
| district | employee_addresses | district | string/reference | no | no | sensitive | trim | move |
| village | employee_addresses | subdistrict | string/reference | no | no | sensitive | trim | move |
| postal_code | employee_addresses | postal_code | string | no | no | sensitive | digits/string trim | move |
| bank_name | employee_finance_profiles | bank_name | string/reference | no | no | restricted | trim; later map to bank reference | move |
| bank_account_number | employee_finance_profiles | bank_account_number | string | no | employee scoped | restricted | remove spaces; store encrypted/masked display later | move |
| bank_account_name | employee_finance_profiles | bank_account_name | string | no | no | restricted | trim | move |
| ktp_number | employee_legal_compliances | compliance_number | string | no | type scoped | restricted | create `compliance_type=ktp`; digits trim | move |
| ktp_photo_path | employee_documents | file_path | string | no | no | restricted | create `document_type=ktp` when path exists | move |
| npwp_number | employee_legal_compliances | compliance_number | string | no | type scoped | restricted | create `compliance_type=npwp`; digits trim | move |
| bpjs_kesehatan_number | employee_legal_compliances | compliance_number | string | no | type scoped | restricted | create `compliance_type=bpjs_kesehatan`; digits trim | move |
| bpjs_tk_number | employee_legal_compliances | compliance_number | string | no | type scoped | restricted | create `compliance_type=bpjs_tk`; digits trim | move |
| number_of_dependents | employee_finance_profiles | number_of_dependents | integer | no | no | sensitive | parse integer >= 0 | move |
| family_contact_name | employee_family_members | full_name | string | no | no | sensitive | create legacy family contact row if any family fields exist | move |
| family_contact_phone | employee_family_members | phone_number | string | no | no | sensitive | trim and normalize display | move |
| family_contact_relation | employee_family_members | relationship | enum/string | no | no | sensitive | normalize relationship when possible | move |
| emergency_contact_name | employee_emergency_contacts | full_name | string | no | no | sensitive | create primary emergency contact if any emergency fields exist | move |
| emergency_contact_phone | employee_emergency_contacts | phone_number | string | no | no | sensitive | trim and normalize display | move |
| emergency_contact_relation | employee_emergency_contacts | relationship | enum/string | no | no | sensitive | normalize relationship when possible | move |

## Enum Transformations

| Legacy value | Target field | Target value |
|---|---|---|
| Laki-laki | gender | male |
| Perempuan | gender | female |
| Belum menikah | marital_status | single |
| Menikah | marital_status | married |
| Cerai | marital_status | divorced |
| Duda | marital_status | widowed |
| Janda | marital_status | widowed |

Unknown legacy values should be stored as raw legacy value in migration notes and not silently discarded.

## Derived Records

When backfilling Employee Data Tab 6:

- Create one `employee_personal_profiles` row for each employee.
- Create one `employee_addresses` row if any address field exists.
- Create one `employee_finance_profiles` row if any bank/payroll tax field exists.
- Create one `employee_family_members` or legacy contact row if family contact fields exist.
- Create one `employee_emergency_contacts` row if emergency contact fields exist.
- Create one `employee_legal_compliances` row per legal number type.
- Create one `employee_documents` row for `ktp_photo_path` if present.

## Deprecated In Employee Core

These fields remain for compatibility but are not part of Employee Data Tab 6 master data:

- `site_id`
- `client_id`
- `branch_id`
- workforce scope selected in form
- assignment shift/work mode/roster references

They belong to Assignment & Deployment and operational scheduling modules.

## Migration Readiness Notes

- Backfill must be idempotent.
- Backfill should record source legacy column and timestamp.
- Migration should not delete legacy values.
- Runtime should read Employee Data Tab 6 first and fallback to legacy fields during transition.
- Export/reporting should continue to use stable display identity: employee number, full name, email.
