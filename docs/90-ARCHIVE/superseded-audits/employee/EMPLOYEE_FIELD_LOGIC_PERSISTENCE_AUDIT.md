---
title: "Employee Data Tab 6 - Field Logic and Persistence Audit"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/employee.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Employee Data Tab 6 - Field Logic and Persistence Audit

Last updated: 2026-07-15
Source mapping: `docs/08-REFERENCE/employee/EMPLOYEE_DATA_MAPPING.md`
Scope: Prospective outsource client 69-field spreadsheet mapped into Employee Data Tab 6 UI

Implementation note 2026-07-14: the recommended post-create Employee Data Tab 6 sync layer has been implemented for fields that already have service/table support.

Implementation note 2026-07-15: Family Members refinement is implemented as repeatable `employee_family_members` service/table with detail API create/update/archive, legacy family contact backfill, post-create sync, and sensitive national ID masking. Work Experience detail UI now exposes the richer service fields (`industry`, description, reason for leaving, reference, document, sort order). Medical and Document child tabs now expose the supported medication, issued date, verification status, and notes metadata.

Implementation note 2026-07-15 follow-up: Employment display/project fallback persistence is implemented additively in `employee_employments` for `department_name`, `position_name`, `job_level_name`, `project_or_division_name`, and `exit_reason`. These fields are service-validated, writable from detail API, synced after create, and intentionally remain fallback display snapshots until master/reference or Assignment & Deployment is opened.

## Purpose

This audit checks whether each mapped field has a complete runtime path:

```text
UI create/detail -> form name -> route parser -> service validation -> DB/schema -> detail endpoint -> edit/display after refresh
```

The 2026-07-14 UI distribution pass made the fields visible in Employee Data Tab 6. This audit separates fields that already persist from fields that are currently UI/readiness shell only.

## Status Legend

| Status | Meaning |
|---|---|
| complete | Field has a usable UI and a persistence/detail path today. |
| partial_legacy | Field is persisted through legacy `employees` compatibility columns, but not fully through Employee Data Tab 6 service tables. |
| detail_service_ready | Detail route/service/table exists, but create binder does not persist the field yet. |
| ui_only | Field is visible in UI but route/parser/service/schema persistence is missing or intentionally deferred. |
| repeatable_needed | Field must be modeled as repeatable record, not as a fixed column. |
| document_ready | Document upload/detail service exists; create-time upload is intentionally not supported. |

## Executive Summary

- Personal basic, identity, address, bank basics, BPJS numbers, emergency contact, family contact, employment, education/certification, legal compliance, and Add On physical/notes now have service-table sync after create where supported.
- Detail routes for Employment, Education & Experience, Payroll & Finance, Legal & Compliance, Add On, Medical, Documents, and Personal Family have services/endpoints.
- Family children/spouse, Work Experience, Certification, Compliance records, Skills/Languages, and Documents remain repeatable, not fixed legacy columns.
- Document upload is correctly detail-only because it requires an employee ID.

## 69 Field Runtime Audit

| No | Source field | Target UI | Create UI | Create parser/persist | Detail service/schema | Status | Next action |
|---:|---|---|---|---|---|---|---|
| 1 | NIK | Personal > Basic | yes | yes: `nik` -> `employees` | yes: employee summary/service | complete | Keep as employee number. |
| 2 | Nama | Personal > Basic | yes | yes: `name` -> `employees` | yes: employee summary/service | complete | Keep as root identity. |
| 3 | NPWP | Legal & Compliance / Identity reference | yes | yes: `npwp_number` legacy compatibility | yes: personal identity + legal/payroll services can store tax/compliance | partial_legacy | Add post-create legal compliance upsert for `npwp`. |
| 4 | Tempat Lahir | Personal > Basic | yes | yes: `place_of_birth` | yes: personal profile | partial_legacy | Backfill/write to `employee_personal_profiles.birth_place`. |
| 5 | Tanggal Lahir | Personal > Basic | yes | yes: `date_of_birth` | yes: personal profile | partial_legacy | Backfill/write to `employee_personal_profiles.birth_date`. |
| 6 | Alamat KTP | Personal > Identity & Address | yes, via primary address field | yes: `address` legacy compatibility | yes: address service/table | partial_legacy | Split into registered address row. |
| 7 | Kelurahan | Personal > Identity & Address | yes | yes: `village` | yes: address `subdistrict` | partial_legacy | Backfill/write to address row. |
| 8 | Kecamatan | Personal > Identity & Address | yes | yes: `district` | yes: address | partial_legacy | Backfill/write to address row. |
| 9 | Kota KTP | Personal > Identity & Address | yes | yes: `city` | yes: address | partial_legacy | Backfill/write to registered address row. |
| 10 | Kode Pos | Personal > Identity & Address | yes | yes: `postal_code` | yes: address | partial_legacy | Backfill/write to address row. |
| 11 | Alamat_(2) | Personal > Identity & Address | no explicit create field | no | yes: repeatable address table supports domicile | ui_only | Add domicile address fields or keep detail-only. |
| 12 | Kota_(2) | Personal > Identity & Address | no explicit create field | no | yes: repeatable address table supports domicile | ui_only | Add domicile city field if needed after UX review. |
| 13 | HP_(1) | Personal > Basic | yes | yes: `no_hp` | yes: personal/contact fallback | complete | Keep as primary phone. |
| 14 | HP_(2) | Personal > Basic | yes in detail form, not create | no create parser | yes: personal profile `secondary_phone` | detail_service_ready | Add `secondary_phone` to create parser if required. |
| 15 | NO_KTP | Personal > Identity & Address | yes | yes: `ktp_number` | yes: personal identity/legal compliance | partial_legacy | Add post-create KTP compliance upsert with expiry. |
| 16 | MasaBerlaku_KTP | Personal > Identity & Address | no explicit create field | no | legal compliance expiry supports it | ui_only | Add `ktp_expiry_date` or keep detail compliance-only. |
| 17 | Gender | Personal > Basic | yes | yes: `gender` | yes: personal profile | partial_legacy | Normalize enum in service-table write. |
| 18 | Agama | Personal > Basic | yes | yes: `religion` | yes: personal profile | partial_legacy | Backfill/write to personal profile. |
| 19 | Gol_Darah | Personal > Basic | yes | yes: `blood_type` | yes: personal profile | partial_legacy | Backfill/write to personal profile; show read-only in Medical if needed. |
| 20 | Pendidikan_Terakhir | Education & Experience > Education | yes | no | yes: `employee_educations` service | detail_service_ready | Post-create education upsert. |
| 21 | Institusi | Education & Experience > Education | yes | no | yes: `employee_educations` service | detail_service_ready | Post-create education upsert. |
| 22 | Jurusan | Education & Experience > Education | yes | no | yes: `employee_educations` service | detail_service_ready | Post-create education upsert. |
| 23 | Tahun_Lulus | Education & Experience > Education | yes | no | yes: `graduation_year` service field | detail_service_ready | Post-create education upsert. |
| 24 | Rekening_Bank | Payroll & Finance | yes | yes: `bank_name` legacy compatibility | yes: bank account service | partial_legacy | Post-create bank account upsert. |
| 25 | Kantor_Cabang_Bank | Payroll & Finance | yes | no | yes: bank account `bank_branch` | detail_service_ready | Add parser + post-create bank account upsert. |
| 26 | No_Rekening | Payroll & Finance | yes | yes: `bank_account_number` legacy compatibility | yes: bank account service | partial_legacy | Post-create bank account upsert. |
| 27 | Nama Pemilik Rekening | Payroll & Finance | yes | yes: `bank_account_name` legacy compatibility | yes: bank account service | partial_legacy | Post-create bank account upsert. |
| 28 | Tanggal_Masuk | Employment > Employment Detail | yes | no | yes: employment service `join_date` | detail_service_ready | Add parser + post-create employment update. |
| 29 | Status_Bekerja | Employment > Employment Detail | yes | no | yes: employment service `employment_status` | detail_service_ready | Add parser + post-create employment update. |
| 30 | Departement | Employment > Reporting Structure | yes | yes: `department_name` | yes: fallback display column | complete | Keep as display snapshot until department master exists. |
| 31 | Divisi_Project | Employment > Work Information | yes | yes: `project_or_division_name` | yes: fallback display column | complete | Keep employee-only snapshot; Assignment & Deployment can reference later. |
| 32 | Jabatan | Employment > Reporting Structure | yes | yes: `position_name` | yes: fallback display column | complete | Keep as display snapshot until position master exists. |
| 33 | Level_Jabatan | Employment > Reporting Structure | yes | yes: `job_level_name` | yes: fallback display column | complete | Keep as display snapshot until job level master exists. |
| 34 | Status_Karyawan | Employment > Employment Detail | yes | no | yes: employment service `employment_type` | detail_service_ready | Add parser + post-create employment update. |
| 35 | Tanggal_NonAktif | Employment > Employment Detail | yes | no | yes: employment service `last_working_date` | detail_service_ready | Add parser + post-create employment update. |
| 36 | Ket_NonAktif | Employment > Employment Detail | yes | yes: `exit_reason` | yes: fallback display column | complete | Keep as employee employment exit/inactive reason. |
| 37 | Nama_Jenis_Sertifikasi | Education & Experience > Certification | yes | no | yes: certification service | detail_service_ready | Post-create certification upsert. |
| 38 | Tahun_Sertifikasi | Education & Experience > Certification | yes | no | service uses `issue_date`; dictionary has `issued_year` but DB/service missing | ui_only | Map year to `issue_date=YYYY-01-01` or add `issued_year`. |
| 39 | Kepemilikan_KTA | Legal & Compliance | yes | no | compliance service supports `status`/`notes`, no ownership field | ui_only | Create compliance record using `status`/notes or add `ownership_status`. |
| 40 | MasaBerlaku_KTA | Legal & Compliance | yes | no | yes: compliance `expiry_date` | detail_service_ready | Post-create `compliance_type=kta` upsert. |
| 41 | Status_SKCK | Legal & Compliance | yes | no | compliance service supports `status`/`notes` | detail_service_ready | Post-create `compliance_type=skck` upsert. |
| 42 | MasaBerlaku_SKCK | Legal & Compliance | yes | no | yes: compliance `expiry_date` | detail_service_ready | Post-create SKCK upsert. |
| 43 | Status_PTKP | Payroll & Finance | yes | no | yes: payroll finance profile `ptkp_status` | detail_service_ready | Add parser + post-create payroll profile update. |
| 44 | NO_KartuKeluarga | Add On > Document / Personal > Family reference | document detail-only | no create upload | document service supports `kk`; family table exists for member records | document_ready | Upload KK after employee exists; no create-time file upload. |
| 45 | Nama_Ibu_Kandung | Personal > Family Information | detail-only via family member | no fixed create column | yes: `employee_family_members` | detail_service_ready | Add as family member `relationship=mother` when needed. |
| 46 | Nama_suami_istri | Personal > Family Information | detail-only via family member | legacy family contact can sync | yes: `employee_family_members.full_name` | detail_service_ready | Use repeatable family form; no fixed spouse column. |
| 47 | Tempat_Tanggal_Lahir | Personal > Family Information | detail-only via family member | no fixed create column | yes: `birth_place`, `birth_date`, `birth_notes` | detail_service_ready | Use repeatable family form for spouse/child TTL. |
| 48 | No_KTP_suami_istri | Personal > Family Information | detail-only via family member | no fixed create column | yes: `national_id_number`, masked by default | detail_service_ready | Use repeatable family form; restricted display by permission. |
| 49 | Nama_anak(1) | Personal > Family Information | detail-only via family member | no fixed create column | yes: repeatable family member | detail_service_ready | Add child rows through Family child tab. |
| 50 | TTL_anak(1) | Personal > Family Information | detail-only via family member | no fixed create column | yes: `birth_date`/`birth_notes` | detail_service_ready | Add child rows through Family child tab. |
| 51 | Nama_anak(2) | Personal > Family Information | detail-only via family member | no fixed create column | yes: repeatable family member | detail_service_ready | Add child rows through Family child tab. |
| 52 | TTL_anak(2) | Personal > Family Information | detail-only via family member | no fixed create column | yes: `birth_date`/`birth_notes` | detail_service_ready | Add child rows through Family child tab. |
| 53 | Nama_anak(3) | Personal > Family Information | detail-only via family member | no fixed create column | yes: repeatable family member | detail_service_ready | Add child rows through Family child tab. |
| 54 | TTL_anak(3) | Personal > Family Information | detail-only via family member | no fixed create column | yes: `birth_date`/`birth_notes` | detail_service_ready | Add child rows through Family child tab. |
| 55 | Kepemilikan_SIM_A | Legal & Compliance | yes | no | compliance service supports `sim_a`; ownership field missing | detail_service_ready | Post-create SIM A compliance using status/notes. |
| 56 | MasaBerlaku_SIM_A | Legal & Compliance | yes | no | yes: compliance `expiry_date` | detail_service_ready | Post-create SIM A upsert. |
| 57 | Kepemilikan_SIM_C | Legal & Compliance | yes | no | compliance service supports `sim_c`; ownership field missing | detail_service_ready | Post-create SIM C compliance using status/notes. |
| 58 | MasaBerlaku_SIM_C | Legal & Compliance | yes | no | yes: compliance `expiry_date` | detail_service_ready | Post-create SIM C upsert. |
| 59 | Nama_KontakDarurat | Personal > Emergency Contact | yes | yes: `emergency_contact_name` | yes: emergency contact service/table | partial_legacy | Backfill/write to emergency contact table. |
| 60 | Hubungan | Personal > Emergency Contact | yes | yes: `emergency_contact_relation` | yes: emergency contact service/table | partial_legacy | Backfill/write to emergency contact table. |
| 61 | No_telp_KontakDarurat | Personal > Emergency Contact | yes | yes: `emergency_contact_phone` | yes: emergency contact service/table | partial_legacy | Backfill/write to emergency contact table. |
| 62 | Size_Baju | Add On > Physical | yes | no | yes: additional profile `shirt_size` | detail_service_ready | Add parser + post-create additional profile update. |
| 63 | Size_Sepatu | Add On > Physical | yes | no | yes: additional profile `shoe_size` | detail_service_ready | Add parser + post-create additional profile update. |
| 64 | TinggiBadan | Add On > Physical | yes | no | yes: additional profile `height_cm` | detail_service_ready | Add parser + post-create additional profile update. |
| 65 | BeratBadan | Add On > Physical | yes | no | yes: additional profile `weight_kg` | detail_service_ready | Add parser + post-create additional profile update. |
| 66 | Email | Personal > Basic | yes | yes: `email` root/login compatibility | personal profile supports `personal_email`; employment supports `work_email` | partial_legacy | Decide sync rule: root email -> personal/work/login. |
| 67 | No_BPJS_Kesahatan | Legal & Compliance | yes | yes: `bpjs_kesehatan_number` legacy compatibility | payroll/legal service can store BPJS health | partial_legacy | Post-create compliance/profile upsert; keep typo-normalized label. |
| 68 | No_BPJSTK | Legal & Compliance | yes | yes: `bpjs_tk_number` legacy compatibility | payroll/legal service can store BPJS TK | partial_legacy | Post-create compliance/profile upsert. |
| 69 | KET | Add On > Notes | yes | yes: `notes` legacy compatibility | additional profile `general_notes` exists | partial_legacy | Mirror notes into additional profile `general_notes`. |

## Recommended Implementation Order

1. Create a post-create Employee Data Tab 6 sync layer that runs after `_create_employee()` obtains the new employee ID.
2. In that sync layer, write existing parsed fields into service tables: personal profile, registered address, emergency contact, payroll finance, bank account, and additional profile.
3. Extend `_parse_employee_form()` for UI-only fields that already have service/table support: employment dates/status/type, bank branch, PTKP, education, certification name, compliance expiry/status, and physical fields.
4. Add service/schema only for fields that truly have no current target: optional `ownership_status` remains deferred; family members and employment display/project fallback fields are already implemented.
5. Keep document upload detail-only; refine document types and metadata in Add On rather than adding file upload to create binder.

## Next Backend Pass Candidate

Recommended next implementation pass:

```text
Employee Data Tab 6 manual UX validation and closeout
```

Minimum scope:

- Manually validate create + detail edit flows for Personal Family, Employment fallback display fields, Work Experience, Medical, and Document metadata.
- If manual UX is acceptable, run final Employee Data Tab 6 regression and mark the employee-specific roadmap closed.
- Keep Assignment & Deployment separate unless placement/site/project workflow is explicitly opened.
