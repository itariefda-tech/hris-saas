# Employee Core 7 - Legacy Data Mapping

Last updated: 2026-07-10
Source roadmap: `docs/workforce-saas-core/82-EMPLOYEE_DATA_ROADMAP.md`
Phase: 1 - Finalize Data Contract

## Mapping Principles

- Mapping is additive. Keep legacy columns until new tables are backfilled and runtime reads are proven.
- `nik` currently means employee number in UI, not national identity number.
- `site_id`, `client_id`, and `branch_id` are deployment scope fields and should not become Core 7 classifications.
- Sensitive values must be masked before any new Core 7 UI exposes them.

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

When backfilling Core 7:

- Create one `employee_personal_profiles` row for each employee.
- Create one `employee_addresses` row if any address field exists.
- Create one `employee_finance_profiles` row if any bank/payroll tax field exists.
- Create one `employee_family_members` or legacy contact row if family contact fields exist.
- Create one `employee_emergency_contacts` row if emergency contact fields exist.
- Create one `employee_legal_compliances` row per legal number type.
- Create one `employee_documents` row for `ktp_photo_path` if present.

## Deprecated In Employee Core

These fields remain for compatibility but are not part of Core 7 master data:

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
- Runtime should read Core 7 first and fallback to legacy fields during transition.
- Export/reporting should continue to use stable display identity: employee number, full name, email.
