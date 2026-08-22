---
title: "Employee Data Tab 6 - Field Dictionary"
document_type: reference
status: ACTIVE
module: employee
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references: []
---

> Reference only. Canonical module documentation and accepted ADRs take precedence.

# Employee Data Tab 6 - Field Dictionary

Last updated: 2026-07-14
Source roadmap: `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/82-EMPLOYEE_DATA_ROADMAP.md`
Phase: 1 - Finalize Data Contract

## Contract Rules

- Field names use `snake_case`.
- UI labels may remain Bahasa Indonesia.
- `employees` remains the root/compatibility record during migration.
- Repeatable data belongs in child tables.
- Sensitive data must be masked by default and audited when viewed/exported.
- Assignment & Deployment is outside Employee Data Tab 6 and must remain a separate module.

## Sensitivity Levels

| Level | Meaning | Examples |
|---|---|---|
| public_work | Safe for ordinary internal display | employee_number, full_name, position name |
| internal | Needs employee/admin context | phone, work email, employment status |
| sensitive | Mask by default | address, family, emergency contact |
| restricted | Strict permission and audit | KTP, NPWP, bank account, BPJS, medical notes |

## 1. Personal

### Basic

| Field | Type | Required at create | Required for active | Enum/reference | Unique | Sensitivity | Ownership | Target |
|---|---|---:|---:|---|---:|---|---|---|
| employee_number | string | yes | yes | none | tenant scoped | public_work | HR | employees |
| full_name | string | yes | yes | none | no | public_work | HR | employees |
| preferred_name | string | no | no | none | no | internal | HR/employee | employee_personal_profiles |
| profile_photo_document_id | integer | no | no | employee_documents.id | no | internal | HR/employee | employee_personal_profiles |
| gender | enum | yes | yes | male/female | no | internal | HR | employee_personal_profiles |
| birth_place | string | no | no | none | no | sensitive | HR/employee | employee_personal_profiles |
| birth_date | date | no | no | date | no | sensitive | HR/employee | employee_personal_profiles |
| religion | string/reference | no | no | master/reference | no | sensitive | HR/employee | employee_personal_profiles |
| blood_type | enum | no | no | A/A+/A-/B/B+/B-/AB/AB+/AB-/O/O+/O-/unknown | no | sensitive | HR/employee | employee_personal_profiles |
| marital_status | enum | no | no | single/married/divorced/widowed/unknown | no | sensitive | HR/employee | employee_personal_profiles |
| nationality | string/reference | no | no | country/reference | no | internal | HR/employee | employee_personal_profiles |
| personal_email | email | no | no | email | tenant scoped optional | sensitive | HR/employee | employee_personal_profiles |
| primary_phone | string | yes | yes | phone | tenant scoped optional | internal | HR/employee | employee_personal_profiles |
| secondary_phone | string | no | no | phone | no | internal | HR/employee | employee_personal_profiles |

### Identity

| Field | Type | Required at create | Required for active | Enum/reference | Unique | Sensitivity | Ownership | Target |
|---|---|---:|---:|---|---:|---|---|---|
| national_id_number | string | no | policy based | digits/string | tenant scoped if present | restricted | HR | employee_personal_profiles or employee_legal_compliances |
| national_id_expiry_date | date | no | no | date/null | no | restricted | HR | employee_legal_compliances |
| family_card_number | string | no | no | digits/string | no | restricted | HR | employee_legal_compliances |
| tax_number | string | no | payroll policy | digits/string | tenant scoped optional | restricted | HR/payroll | employee_legal_compliances |
| mother_maiden_name | string | no | no | none | no | restricted | HR | employee_personal_profiles |

### Address

| Field | Type | Required at create | Required for active | Enum/reference | Unique | Sensitivity | Ownership | Target |
|---|---|---:|---:|---|---:|---|---|---|
| address_type | enum | no | yes | registered/domicile/other | no | sensitive | HR/employee | employee_addresses |
| address_line | text | legacy yes | yes | none | no | sensitive | HR/employee | employee_addresses |
| province | string/reference | no | no | location/reference | no | sensitive | HR/employee | employee_addresses |
| city | string/reference | no | no | location/reference | no | sensitive | HR/employee | employee_addresses |
| district | string/reference | no | no | location/reference | no | sensitive | HR/employee | employee_addresses |
| subdistrict | string/reference | no | no | location/reference | no | sensitive | HR/employee | employee_addresses |
| postal_code | string | no | no | postal code | no | sensitive | HR/employee | employee_addresses |
| is_primary | boolean | no | yes | boolean | one primary per employee | sensitive | HR/employee | employee_addresses |
| is_same_as_registered | boolean | no | no | boolean | no | sensitive | HR/employee | employee_addresses |

### Family Members

| Field | Type | Required at create | Required for active | Enum/reference | Unique | Sensitivity | Ownership | Target |
|---|---|---:|---:|---|---:|---|---|---|
| relationship | enum | no | no | spouse/child/father/mother/sibling/guardian/other | no | sensitive | HR/employee | employee_family_members |
| full_name | string | no | no | none | no | sensitive | HR/employee | employee_family_members |
| gender | enum | no | no | male/female | no | sensitive | HR/employee | employee_family_members |
| birth_place | string | no | no | none | no | sensitive | HR/employee | employee_family_members |
| birth_date | date | no | no | date | no | sensitive | HR/employee | employee_family_members |
| birth_notes | text | no | no | source text | no | sensitive | HR | employee_family_members |
| national_id_number | string | no | no | digits/string | no | restricted | HR | employee_family_members |
| phone_number | string | no | no | phone | no | sensitive | HR/employee | employee_family_members |
| is_dependent | boolean | no | no | boolean | no | sensitive | HR/payroll | employee_family_members |
| sort_order | integer | no | no | integer | employee scoped | internal | HR | employee_family_members |
| notes | text | no | no | none | no | sensitive | HR | employee_family_members |

### Emergency Contacts

| Field | Type | Required at create | Required for active | Enum/reference | Unique | Sensitivity | Ownership | Target |
|---|---|---:|---:|---|---:|---|---|---|
| full_name | string | no | recommended | none | no | sensitive | HR/employee | employee_emergency_contacts |
| relationship | enum/string | no | recommended | relationship/reference | no | sensitive | HR/employee | employee_emergency_contacts |
| phone_number | string | no | recommended | phone | no | sensitive | HR/employee | employee_emergency_contacts |
| alternate_phone | string | no | no | phone | no | sensitive | HR/employee | employee_emergency_contacts |
| address | text | no | no | none | no | sensitive | HR/employee | employee_emergency_contacts |
| priority_order | integer | no | no | integer | employee scoped | sensitive | HR/employee | employee_emergency_contacts |
| is_primary | boolean | no | recommended | boolean | one primary per employee | sensitive | HR/employee | employee_emergency_contacts |

## 2. Employment

| Field | Type | Required at create | Required for active | Enum/reference | Unique | Sensitivity | Ownership | Target |
|---|---|---:|---:|---|---:|---|---|---|
| tenant_id | integer | yes | yes | tenants.id | no | internal | system | employees |
| employment_status | enum | yes | yes | draft/active/probation/contract/permanent/suspended/resigned/terminated/retired/inactive | no | internal | HR | employee_employments |
| employment_type | enum | no | yes | permanent/contract/probation/intern/daily/freelance/outsourced | no | internal | HR | employee_employments |
| join_date | date | no | yes | date | no | internal | HR | employee_employments |
| probation_start_date | date | no | no | date | no | internal | HR | employee_employments |
| probation_end_date | date | no | no | date | no | internal | HR | employee_employments |
| permanent_date | date | no | no | date | no | internal | HR | employee_employments |
| last_working_date | date | no | conditional | date | no | internal | HR | employee_employments |
| work_email | email | legacy yes | yes | email | tenant scoped | internal | HR/IT | employee_employments |
| work_phone | string | no | no | phone | no | internal | HR | employee_employments |
| department_id | integer | no | no | future reference | no | internal | HR | employee_employments |
| department_name | string | no | no | fallback display | no | internal | HR | employee_employments |
| division_id | integer | no | no | future reference | no | internal | HR | employee_employments |
| project_or_division_name | string | no | no | fallback display | no | internal | HR | employee_employments |
| position_id | integer | no | no | future reference | no | internal | HR | employee_employments |
| position_name | string | no | no | fallback display | no | public_work | HR | employee_employments |
| job_level_id | integer | no | no | future reference | no | internal | HR | employee_employments |
| job_level_name | string | no | no | fallback display | no | internal | HR | employee_employments |
| grade_id | integer | no | no | future reference | no | internal | HR/payroll | employee_employments |
| supervisor_employee_id | integer | no | no | employees.id | no | internal | HR | employee_employments |
| manager_employee_id | integer | no | no | employees.id | no | internal | HR | employee_employments |
| cost_center_id | integer | no | no | future reference | no | internal | HR/payroll | employee_employments |
| exit_reason | text | no | conditional | none | no | internal | HR | employee_employments |

## 3. Education and Experience

Repeatable records:

| Target | Required fields | Optional fields | Sensitivity | Ownership |
|---|---|---|---|---|
| employee_educations | education_level, institution_name, major | start_year, end_year, gpa, certificate_document_id, notes | internal | HR/employee |
| employee_work_experiences | company_name, position_title | start_date, end_date, employment_type, reason_for_leaving, reference_contact, notes | internal | HR/employee |
| employee_certifications | certification_name | issuer_name, issued_date, issued_year, expiry_date, credential_number, document_id, verification_status | internal | HR/employee |

## 4. Payroll and Finance

| Field | Type | Required at create | Required for active | Enum/reference | Unique | Sensitivity | Ownership | Target |
|---|---|---:|---:|---|---:|---|---|---|
| bank_name | string/reference | no | payroll policy | bank/reference | no | restricted | payroll/HR | employee_finance_profiles |
| bank_branch_name | string | no | no | none | no | restricted | payroll/HR | employee_finance_profiles |
| bank_account_number | string | no | payroll policy | digits/string | employee scoped | restricted | payroll/HR | employee_finance_profiles |
| bank_account_name | string | no | payroll policy | none | no | restricted | payroll/HR | employee_finance_profiles |
| is_primary_payroll_account | boolean | no | payroll policy | boolean | one primary per employee | restricted | payroll/HR | employee_finance_profiles |
| tax_status | string/reference | no | payroll policy | payroll reference | no | restricted | payroll | employee_finance_profiles |
| number_of_dependents | integer | no | payroll policy | integer >= 0 | no | sensitive | payroll/HR | employee_finance_profiles |
| salary_base | decimal | no | payroll policy | amount >= 0 | no | restricted | payroll | payroll_employee_profiles |

## 5. Legal and Compliance

Repeatable compliance records:

| Field | Type | Required at create | Required for active | Enum/reference | Unique | Sensitivity | Ownership | Target |
|---|---|---:|---:|---|---:|---|---|---|
| compliance_type | enum | no | policy based | ktp/npwp/bpjs_kesehatan/bpjs_tk/kta/skck/sim_a/sim_c/work_permit/other | employee scoped | restricted | HR/legal | employee_legal_compliances |
| compliance_number | string | no | policy based | digits/string | type scoped optional | restricted | HR/legal/payroll | employee_legal_compliances |
| ownership_status | enum/string | no | policy based | owned/not_owned/valid/invalid/pending/raw source | no | restricted | HR/legal | employee_legal_compliances |
| issued_date | date | no | no | date | no | restricted | HR/legal | employee_legal_compliances |
| expiry_date | date | no | conditional | date/null | no | restricted | HR/legal | employee_legal_compliances |
| verification_status | enum | no | yes if present | pending/verified/rejected/expired | no | restricted | HR/legal | employee_legal_compliances |
| document_id | integer | no | no | employee_documents.id | no | restricted | HR/legal | employee_legal_compliances |

## 6. Add On

| Field | Type | Required at create | Required for active | Enum/reference | Unique | Sensitivity | Ownership | Target |
|---|---|---:|---:|---|---:|---|---|---|
| notes | text | no | no | none | no | internal | HR | employee_additional_profiles |
| skills | json/text | no | no | future reference | no | internal | HR/employee | employee_additional_profiles |
| languages | json/text | no | no | future reference | no | internal | HR/employee | employee_additional_profiles |
| uniform_size | string | no | no | reference | no | internal | HR/operations | employee_additional_profiles |
| shoe_size | string | no | no | reference | no | internal | HR/operations | employee_additional_profiles |
| height_cm | decimal/integer | no | no | centimeters | no | sensitive | HR/medical authorized | employee_additional_profiles |
| weight_kg | decimal/integer | no | no | kilograms | no | sensitive | HR/medical authorized | employee_additional_profiles |
| allergy_notes | text | no | no | none | no | restricted | HR/medical authorized | employee_medical_notes |
| medical_condition_notes | text | no | no | none | no | restricted | HR/medical authorized | employee_medical_notes |
| medication_notes | text | no | no | none | no | restricted | HR/medical authorized | employee_medical_notes |
| work_restriction_notes | text | no | no | none | no | restricted | HR/medical authorized | employee_medical_notes |
| last_medical_check_date | date | no | no | date | no | restricted | HR/medical authorized | employee_medical_notes |
| medical_clearance_status | enum | no | no | unknown/fit/fit_with_restriction/unfit/pending | no | restricted | HR/medical authorized | employee_medical_notes |

### Documents

Documents adalah bagian dari tab Add On, bukan tab binder terpisah.

| Field | Type | Required at create | Required for active | Enum/reference | Unique | Sensitivity | Ownership | Target |
|---|---|---:|---:|---|---:|---|---|---|
| document_type | enum | no | policy based | profile_photo/ktp/kk/npwp/bpjs_health/bpjs_employment/bank_book/diploma/transcript/certificate/skck/kta/sim/contract/cv/medical_document/other | no | restricted | HR/legal/employee | employee_documents |
| document_name | string | no | policy based | none | no | restricted | HR/legal/employee | employee_documents |
| document_number | string | no | no | source document number | no | restricted | HR/legal/employee | employee_documents |
| storage_key | string | no | policy based | private storage key | yes | restricted | system | employee_documents |
| original_filename | string | no | no | none | no | restricted | system | employee_documents |
| mime_type | string | no | no | MIME | no | restricted | system | employee_documents |
| file_size | integer | no | no | bytes | no | restricted | system | employee_documents |
| issued_date | date | no | no | date | no | restricted | HR/legal | employee_documents |
| expiry_date | date | no | policy based | date | no | restricted | HR/legal | employee_documents |
| verification_status | enum | no | yes if required | unverified/pending/verified/rejected | no | restricted | HR/legal | employee_documents |
| uploaded_by | integer | no | no | users.id | no | restricted | system | employee_documents |
| verified_by | integer | no | no | users.id | no | restricted | HR/legal | employee_documents |
| verified_at | datetime | no | no | datetime | no | restricted | HR/legal | employee_documents |
| is_confidential | boolean | no | no | boolean | no | restricted | HR/legal | employee_documents |
| notes | text | no | no | none | no | restricted | HR/legal | employee_documents |
| antivirus_status | enum/string | no | policy based | pending/scan result | no | restricted | system | employee_documents |

## Minimal Create Contract

For future Employee Data Tab 6 UI, minimal create should be:

- `employee_number`
- `full_name`
- `primary_phone`
- `gender`
- `tenant_id`
- `employment_status`
- `work_email` or login email when employee login is created immediately

Compatibility note: current legacy create still requires `email`, `address`, and `status_nikah` until Phase 2/3 changes are implemented and tested.
