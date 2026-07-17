from __future__ import annotations

from dataclasses import asdict
from datetime import date, datetime
from typing import Any, Callable
import json
import sqlite3

from repositories.employee import EmployeeCore7Repository

from .errors import EmployeeServiceNotFound
from .permissions import EmployeePermissionChecker
from .validation import (
    validate_address,
    validate_additional_profile,
    validate_bank_account,
    validate_certification,
    validate_compliance,
    validate_contract,
    validate_document_metadata,
    validate_education,
    validate_emergency_contact,
    validate_employment,
    validate_family_member,
    validate_language,
    validate_medical_notes,
    validate_personal_profile,
    validate_payroll_finance_profile,
    validate_skill,
    validate_work_experience,
)

AuditHook = Callable[[dict], None]


def _noop_audit(_: dict) -> None:
    return None


def mask_sensitive(value: object, *, visible: int = 4) -> str | None:
    text = str(value or "").strip()
    if not text:
        return None
    if len(text) <= visible:
        return "*" * len(text)
    return f"{'*' * max(4, len(text) - visible)}{text[-visible:]}"


def _completion_status(detail: dict) -> dict:
    checks = {
        "basic": bool(detail.get("summary", {}).get("employee_number") and detail.get("summary", {}).get("full_name")),
        "personal": bool(detail.get("personal", {}).get("gender") and detail.get("personal", {}).get("primary_phone")),
        "identity": bool(detail.get("identity", {}).get("national_id_number")),
        "address": bool(detail.get("addresses")),
        "emergency": bool(detail.get("emergency_contacts")),
    }
    total = len(checks)
    done = sum(1 for value in checks.values() if value)
    return {"checks": checks, "done": done, "total": total, "percent": int((done / total) * 100) if total else 0}


class _BaseEmployeeService:
    def __init__(
        self,
        conn: sqlite3.Connection,
        *,
        permission_checker: EmployeePermissionChecker | None = None,
        audit_hook: AuditHook | None = None,
    ):
        self.conn = conn
        self.permission_checker = permission_checker or EmployeePermissionChecker()
        self.audit_hook = audit_hook or _noop_audit

    def _employee_tenant_id(self, employee_id: int) -> int | None:
        row = self.conn.execute(
            "SELECT tenant_id FROM employees WHERE id = ? AND deleted_at IS NULL",
            (employee_id,),
        ).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Employee tidak ditemukan.", details={"employee_id": employee_id})
        tenant_id = row["tenant_id"]
        return int(tenant_id) if tenant_id is not None else None

    def _emit_audit(self, actor: Any, action: str, employee_id: int, before: dict | None, after: dict | None) -> None:
        actor_user = self.permission_checker.assert_can_view(actor, employee_tenant_id=None)
        self.audit_hook(
            {
                "entity_type": "employee",
                "entity_id": employee_id,
                "action": action,
                "actor_user_id": actor_user.user_id,
                "before": before,
                "after": after,
            }
        )

    def _row_dict(self, table: str, employee_id: int) -> dict | None:
        row = self.conn.execute(
            f"SELECT * FROM {table} WHERE employee_id = ? AND deleted_at IS NULL LIMIT 1",
            (employee_id,),
        ).fetchone()
        return dict(row) if row else None


class EmployeeService(_BaseEmployeeService):
    def list_employees(self, actor: Any, *, tenant_id: int | None = None) -> list[dict]:
        self.permission_checker.assert_can_view(actor, employee_tenant_id=tenant_id)
        return [asdict(item) for item in EmployeeCore7Repository(self.conn).list_summaries(tenant_id=tenant_id)]

    def get_employee(self, actor: Any, employee_id: int) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        self.permission_checker.assert_can_view(actor, employee_tenant_id=tenant_id)
        summary = EmployeeCore7Repository(self.conn).get_summary(employee_id)
        if not summary:
            raise EmployeeServiceNotFound("Employee tidak ditemukan.", details={"employee_id": employee_id})
        return asdict(summary)

    def get_personal_detail(self, actor: Any, employee_id: int, *, reveal_sensitive: bool = False) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        if reveal_sensitive:
            self.permission_checker.assert_can_view_restricted(actor, employee_tenant_id=tenant_id)
        else:
            self.permission_checker.assert_can_view(actor, employee_tenant_id=tenant_id)
        summary = self.get_employee(actor, employee_id)
        personal_row = self.conn.execute(
            """
            SELECT * FROM employee_personal_profiles
            WHERE employee_id = ? AND deleted_at IS NULL
            LIMIT 1
            """,
            (employee_id,),
        ).fetchone()
        addresses = [
            dict(row)
            for row in self.conn.execute(
                """
                SELECT * FROM employee_addresses
                WHERE employee_id = ? AND deleted_at IS NULL
                ORDER BY is_primary DESC, address_type, id
                """,
                (employee_id,),
            ).fetchall()
        ]
        emergency_contacts = [
            dict(row)
            for row in self.conn.execute(
                """
                SELECT * FROM employee_emergency_contacts
                WHERE employee_id = ? AND deleted_at IS NULL
                ORDER BY is_primary DESC, priority_order, id
                """,
                (employee_id,),
            ).fetchall()
        ]
        family_members = [
            dict(row)
            for row in self.conn.execute(
                """
                SELECT * FROM employee_family_members
                WHERE employee_id = ? AND deleted_at IS NULL
                ORDER BY sort_order ASC, id ASC
                """,
                (employee_id,),
            ).fetchall()
        ]
        if not reveal_sensitive:
            for member in family_members:
                member["national_id_number"] = mask_sensitive(member.get("national_id_number"))
        personal = dict(personal_row) if personal_row else {}
        identity = {
            "national_id_number": personal.get("national_id_number"),
            "tax_number": personal.get("tax_number"),
        }
        if not reveal_sensitive:
            identity = {key: mask_sensitive(value) for key, value in identity.items()}
        detail = {
            "summary": summary,
            "personal": {
                "gender": personal.get("gender"),
                "birth_place": personal.get("birth_place"),
                "birth_date": personal.get("birth_date"),
                "religion": personal.get("religion"),
                "blood_type": personal.get("blood_type"),
                "marital_status": personal.get("marital_status"),
                "nationality": personal.get("nationality"),
                "personal_email": personal.get("personal_email"),
                "primary_phone": personal.get("primary_phone"),
                "secondary_phone": personal.get("secondary_phone"),
            },
            "identity": identity,
            "addresses": addresses,
            "family_members": family_members,
            "emergency_contacts": emergency_contacts,
            "sensitive_masked": not reveal_sensitive,
        }
        detail["completion"] = _completion_status(detail)
        return detail


class EmployeeSummaryService(_BaseEmployeeService):
    """Build an actionable Employee Data Tab 6 summary without exposing raw sensitive fields."""

    def get_summary(self, actor: Any, employee_id: int) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        self.permission_checker.assert_can_view(actor, employee_tenant_id=tenant_id)
        row = self.conn.execute(
            """
            SELECT
                COALESCE(NULLIF(e.employee_number, ''), e.nik) AS employee_number,
                COALESCE(NULLIF(e.full_name, ''), e.name) AS full_name,
                COALESCE(NULLIF(pp.primary_phone, ''), e.no_hp) AS primary_phone,
                pp.gender,
                (SELECT COUNT(*) FROM employee_addresses x WHERE x.employee_id=e.id AND x.deleted_at IS NULL) AS address_count,
                (SELECT COUNT(*) FROM employee_emergency_contacts x WHERE x.employee_id=e.id AND x.deleted_at IS NULL) AS emergency_count,
                ee.employment_status, ee.join_date, ee.position_id, ee.department_id,
                (SELECT COUNT(*) FROM employee_educations x WHERE x.employee_id=e.id AND x.deleted_at IS NULL) AS education_count,
                (SELECT COUNT(*) FROM employee_certifications x WHERE x.employee_id=e.id AND x.deleted_at IS NULL) AS certification_count,
                (SELECT COUNT(*) FROM employee_bank_accounts x WHERE x.employee_id=e.id AND x.deleted_at IS NULL AND x.is_primary=1) AS primary_bank_count,
                (SELECT COUNT(*) FROM employee_compliance_records x WHERE x.employee_id=e.id AND x.deleted_at IS NULL) AS compliance_count,
                (SELECT COUNT(*) FROM employee_additional_profiles x WHERE x.employee_id=e.id AND x.deleted_at IS NULL) AS additional_count,
                (SELECT COUNT(*) FROM employee_documents x WHERE x.employee_id=e.id AND x.deleted_at IS NULL) AS document_count,
                (SELECT COUNT(*) FROM employee_documents x WHERE x.employee_id=e.id AND x.deleted_at IS NULL AND x.verification_status='verified') AS verified_document_count,
                (SELECT COUNT(*) FROM employee_documents x WHERE x.employee_id=e.id AND x.deleted_at IS NULL AND x.verification_status!='verified') AS pending_document_count,
                (SELECT contract_number FROM employee_contracts x WHERE x.employee_id=e.id AND x.deleted_at IS NULL AND x.is_active=1 ORDER BY x.start_date DESC, x.id DESC LIMIT 1) AS active_contract_number,
                (SELECT contract_type FROM employee_contracts x WHERE x.employee_id=e.id AND x.deleted_at IS NULL AND x.is_active=1 ORDER BY x.start_date DESC, x.id DESC LIMIT 1) AS active_contract_type,
                (SELECT start_date FROM employee_contracts x WHERE x.employee_id=e.id AND x.deleted_at IS NULL AND x.is_active=1 ORDER BY x.start_date DESC, x.id DESC LIMIT 1) AS active_contract_start_date,
                (SELECT end_date FROM employee_contracts x WHERE x.employee_id=e.id AND x.deleted_at IS NULL AND x.is_active=1 ORDER BY x.start_date DESC, x.id DESC LIMIT 1) AS active_contract_end_date,
                (SELECT institution_name FROM employee_educations x WHERE x.employee_id=e.id AND x.deleted_at IS NULL ORDER BY COALESCE(x.graduation_year,0) DESC, x.id DESC LIMIT 1) AS latest_education,
                (SELECT certification_name FROM employee_certifications x WHERE x.employee_id=e.id AND x.deleted_at IS NULL ORDER BY COALESCE(x.issue_date,'') DESC, x.id DESC LIMIT 1) AS latest_certification
            FROM employees e
            LEFT JOIN employee_personal_profiles pp ON pp.employee_id=e.id AND pp.deleted_at IS NULL
            LEFT JOIN employee_employments ee ON ee.employee_id=e.id AND ee.deleted_at IS NULL
            WHERE e.id=? AND e.deleted_at IS NULL
            LIMIT 1
            """,
            (employee_id,),
        ).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Employee tidak ditemukan.", details={"employee_id": employee_id})
        data = dict(row)
        expiring = [dict(item) for item in self.conn.execute(
            """
            SELECT compliance_type, expiry_date, status
            FROM employee_compliance_records
            WHERE employee_id=? AND deleted_at IS NULL AND expiry_date IS NOT NULL
              AND date(expiry_date) <= date('now', '+60 days')
            ORDER BY date(expiry_date), id LIMIT 5
            """, (employee_id,)
        ).fetchall()]
        checks = {
            "personal": bool(data["employee_number"] and data["full_name"] and data["gender"] and data["primary_phone"] and data["address_count"] and data["emergency_count"]),
            "employment": bool(data["employment_status"] and data["join_date"] and data["position_id"] and data["department_id"]),
            "education_experience": bool(data["education_count"]),
            "payroll_finance": bool(data["primary_bank_count"]),
            "legal_compliance": bool(data["compliance_count"]),
            "additional_information": bool(data["additional_count"] and data["document_count"]),
        }
        labels = {
            "personal": "Lengkapi identitas, telepon, alamat, dan kontak darurat.",
            "employment": "Lengkapi status, tanggal masuk, departemen, dan jabatan.",
            "education_experience": "Tambahkan minimal satu riwayat pendidikan.",
            "payroll_finance": "Tentukan rekening payroll utama.",
            "legal_compliance": "Tambahkan minimal satu data legal/compliance.",
            "additional_information": "Lengkapi Add On dan unggah minimal satu dokumen employee.",
        }
        done = sum(checks.values())
        return {
            "employee": {"employee_number": data["employee_number"], "full_name": data["full_name"], "employment_status": data["employment_status"]},
            "completeness": {"percent": round(done * 100 / len(checks)), "done": done, "total": len(checks)},
            "tabs": {key: {"complete": value, "label": "Complete" if value else "Incomplete"} for key, value in checks.items()},
            "missing_required": [{"section": key, "action": labels[key]} for key, value in checks.items() if not value],
            "active_contract": ({"contract_number": data["active_contract_number"], "contract_type": data["active_contract_type"], "start_date": data["active_contract_start_date"], "end_date": data["active_contract_end_date"]} if data["active_contract_number"] or data["active_contract_type"] else None),
            "expiring_compliance": expiring,
            "latest_education": data["latest_education"],
            "latest_certification": data["latest_certification"],
            "documents": {"total": data["document_count"], "verified": data["verified_document_count"], "pending": data["pending_document_count"]},
        }


class EmployeeDirectoryService(_BaseEmployeeService):
    def search(self, actor: Any, *, tenant_id: int | None, filters: dict, page: int = 1, per_page: int = 25, export_all: bool = False) -> dict:
        self.permission_checker.assert_can_view(actor, employee_tenant_id=tenant_id)
        page = max(1, int(page or 1))
        per_page = max(1, min(int(per_page or 25), 100))
        return EmployeeCore7Repository(self.conn).search_directory(
            tenant_id=tenant_id, filters=filters, page=page, per_page=per_page, export_all=export_all
        )


class PersonalProfileService(_BaseEmployeeService):
    def update_profile(self, actor: Any, employee_id: int, payload: dict) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=tenant_id)
        clean = validate_personal_profile(payload)
        before = self._row_dict("employee_personal_profiles", employee_id)
        self.conn.execute(
            """
            INSERT INTO employee_personal_profiles (
                employee_id, gender, birth_place, birth_date, religion, blood_type,
                marital_status, nationality, personal_email, primary_phone,
                secondary_phone, national_id_number, tax_number, migration_source, created_at, created_by_user_id,
                updated_at, updated_by_user_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'service', CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?)
            ON CONFLICT(employee_id) DO UPDATE SET
                gender = COALESCE(excluded.gender, employee_personal_profiles.gender),
                birth_place = COALESCE(excluded.birth_place, employee_personal_profiles.birth_place),
                birth_date = COALESCE(excluded.birth_date, employee_personal_profiles.birth_date),
                religion = COALESCE(excluded.religion, employee_personal_profiles.religion),
                blood_type = COALESCE(excluded.blood_type, employee_personal_profiles.blood_type),
                marital_status = COALESCE(excluded.marital_status, employee_personal_profiles.marital_status),
                nationality = COALESCE(excluded.nationality, employee_personal_profiles.nationality),
                personal_email = COALESCE(excluded.personal_email, employee_personal_profiles.personal_email),
                primary_phone = COALESCE(excluded.primary_phone, employee_personal_profiles.primary_phone),
                secondary_phone = COALESCE(excluded.secondary_phone, employee_personal_profiles.secondary_phone),
                national_id_number = COALESCE(excluded.national_id_number, employee_personal_profiles.national_id_number),
                tax_number = COALESCE(excluded.tax_number, employee_personal_profiles.tax_number),
                updated_at = CURRENT_TIMESTAMP,
                updated_by_user_id = excluded.updated_by_user_id
            """,
            (
                employee_id,
                clean.gender,
                clean.birth_place,
                clean.birth_date,
                clean.religion,
                clean.blood_type,
                clean.marital_status,
                clean.nationality,
                clean.personal_email,
                clean.primary_phone,
                clean.secondary_phone,
                clean.national_id_number,
                clean.tax_number,
                actor_user.user_id,
                actor_user.user_id,
            ),
        )
        after = self._row_dict("employee_personal_profiles", employee_id)
        self._emit_audit(actor_user, "employee_personal_profile_update", employee_id, before, after)
        return after or {}


class AddressService(_BaseEmployeeService):
    def upsert_address(self, actor: Any, employee_id: int, payload: dict) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=tenant_id)
        clean = validate_address(payload)
        before = self.conn.execute(
            """
            SELECT * FROM employee_addresses
            WHERE employee_id = ? AND address_type = ? AND is_primary = ? AND deleted_at IS NULL
            LIMIT 1
            """,
            (employee_id, clean.address_type, 1 if clean.is_primary else 0),
        ).fetchone()
        before_dict = dict(before) if before else None
        if before:
            self.conn.execute(
                """
                UPDATE employee_addresses
                SET address_line = ?, province = ?, city = ?, district = ?,
                    subdistrict = ?, postal_code = ?, is_same_as_registered = ?,
                    updated_at = CURRENT_TIMESTAMP, updated_by_user_id = ?
                WHERE id = ?
                """,
                (
                    clean.address_line,
                    clean.province,
                    clean.city,
                    clean.district,
                    clean.subdistrict,
                    clean.postal_code,
                    1 if clean.is_same_as_registered else 0,
                    actor_user.user_id,
                    before["id"],
                ),
            )
            address_id = int(before["id"])
        else:
            cur = self.conn.execute(
                """
                INSERT INTO employee_addresses (
                    employee_id, address_type, address_line, province, city,
                    district, subdistrict, postal_code, is_primary,
                    is_same_as_registered, migration_source, created_at,
                    created_by_user_id, updated_at, updated_by_user_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'service', CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?)
                """,
                (
                    employee_id,
                    clean.address_type,
                    clean.address_line,
                    clean.province,
                    clean.city,
                    clean.district,
                    clean.subdistrict,
                    clean.postal_code,
                    1 if clean.is_primary else 0,
                    1 if clean.is_same_as_registered else 0,
                    actor_user.user_id,
                    actor_user.user_id,
                ),
            )
            address_id = int(cur.lastrowid)
        after = self.conn.execute("SELECT * FROM employee_addresses WHERE id = ?", (address_id,)).fetchone()
        after_dict = dict(after) if after else None
        self._emit_audit(actor_user, "employee_address_upsert", employee_id, before_dict, after_dict)
        return after_dict or {}


class EmergencyContactService(_BaseEmployeeService):
    def upsert_contact(self, actor: Any, employee_id: int, payload: dict) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=tenant_id)
        clean = validate_emergency_contact(payload)
        before = self.conn.execute(
            """
            SELECT * FROM employee_emergency_contacts
            WHERE employee_id = ? AND priority_order = ? AND deleted_at IS NULL
            LIMIT 1
            """,
            (employee_id, clean.priority_order),
        ).fetchone()
        before_dict = dict(before) if before else None
        if before:
            self.conn.execute(
                """
                UPDATE employee_emergency_contacts
                SET full_name = ?, relationship = ?, phone_number = ?,
                    alternate_phone = ?, address = ?, is_primary = ?,
                    updated_at = CURRENT_TIMESTAMP, updated_by_user_id = ?
                WHERE id = ?
                """,
                (
                    clean.full_name,
                    clean.relationship,
                    clean.phone_number,
                    clean.alternate_phone,
                    clean.address,
                    1 if clean.is_primary else 0,
                    actor_user.user_id,
                    before["id"],
                ),
            )
            contact_id = int(before["id"])
        else:
            cur = self.conn.execute(
                """
                INSERT INTO employee_emergency_contacts (
                    employee_id, full_name, relationship, phone_number,
                    alternate_phone, address, priority_order, is_primary,
                    migration_source, created_at, created_by_user_id,
                    updated_at, updated_by_user_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'service', CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?)
                """,
                (
                    employee_id,
                    clean.full_name,
                    clean.relationship,
                    clean.phone_number,
                    clean.alternate_phone,
                    clean.address,
                    clean.priority_order,
                    1 if clean.is_primary else 0,
                    actor_user.user_id,
                    actor_user.user_id,
                ),
            )
            contact_id = int(cur.lastrowid)
        after = self.conn.execute("SELECT * FROM employee_emergency_contacts WHERE id = ?", (contact_id,)).fetchone()
        after_dict = dict(after) if after else None
        self._emit_audit(actor_user, "employee_emergency_contact_upsert", employee_id, before_dict, after_dict)
        return after_dict or {}


class FamilyMemberService(_BaseEmployeeService):
    _FIELDS = [
        "relationship",
        "full_name",
        "gender",
        "birth_place",
        "birth_date",
        "birth_notes",
        "national_id_number",
        "phone_number",
        "is_dependent",
        "sort_order",
        "notes",
    ]

    def upsert_member(self, actor: Any, employee_id: int, payload: dict, member_id: int | None = None) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=tenant_id)
        clean = validate_family_member(payload)
        values = asdict(clean)
        before = None
        if member_id:
            before = self._member_row(employee_id, member_id)
            assignments = ", ".join([f"{field} = ?" for field in self._FIELDS])
            self.conn.execute(
                f"""
                UPDATE employee_family_members
                SET {assignments},
                    updated_at = CURRENT_TIMESTAMP,
                    updated_by_user_id = ?
                WHERE id = ? AND employee_id = ? AND deleted_at IS NULL
                """,
                tuple(1 if values[field] is True else 0 if values[field] is False else values[field] for field in self._FIELDS)
                + (actor_user.user_id, member_id, employee_id),
            )
            after = self._member_row(employee_id, member_id)
            action = "employee_family_member_update"
        else:
            columns = ", ".join(["employee_id", *self._FIELDS, "migration_source", "created_at", "created_by_user_id", "updated_at", "updated_by_user_id"])
            cur = self.conn.execute(
                f"""
                INSERT INTO employee_family_members ({columns})
                VALUES (?, {", ".join(["?"] * len(self._FIELDS))}, 'service', CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?)
                """,
                (employee_id,)
                + tuple(1 if values[field] is True else 0 if values[field] is False else values[field] for field in self._FIELDS)
                + (actor_user.user_id, actor_user.user_id),
            )
            after = self._member_row(employee_id, int(cur.lastrowid))
            action = "employee_family_member_create"
        self._emit_audit(actor_user, action, employee_id, before, after)
        return after or {}

    def archive_member(self, actor: Any, employee_id: int, member_id: int, reason: str | None = None) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=tenant_id)
        before = self._member_row(employee_id, member_id)
        self.conn.execute(
            """
            UPDATE employee_family_members
            SET deleted_at = CURRENT_TIMESTAMP,
                deleted_by = ?,
                delete_reason = ?,
                updated_at = CURRENT_TIMESTAMP,
                updated_by_user_id = ?
            WHERE id = ? AND employee_id = ? AND deleted_at IS NULL
            """,
            (actor_user.user_id, reason, actor_user.user_id, member_id, employee_id),
        )
        row = self.conn.execute("SELECT * FROM employee_family_members WHERE id = ? AND employee_id = ?", (member_id, employee_id)).fetchone()
        after = dict(row) if row else None
        self._emit_audit(actor_user, "employee_family_member_archive", employee_id, before, after)
        return after or {}

    def _member_row(self, employee_id: int, member_id: int) -> dict | None:
        row = self.conn.execute(
            """
            SELECT * FROM employee_family_members
            WHERE id = ? AND employee_id = ? AND deleted_at IS NULL
            """,
            (member_id, employee_id),
        ).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Anggota keluarga employee tidak ditemukan.", details={"member_id": member_id})
        return dict(row)


class EmploymentService(_BaseEmployeeService):
    def _write_history(
        self,
        actor_user: Any,
        employee_id: int,
        employment_id: int | None,
        change_type: str,
        before: dict | None,
        after: dict | None,
    ) -> None:
        self.conn.execute(
            """
            INSERT INTO employee_employment_histories (
                employee_id, employment_id, change_type, before_json,
                after_json, changed_by_user_id, changed_at
            ) VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            """,
            (
                employee_id,
                employment_id,
                change_type,
                json.dumps(before, sort_keys=True) if before else None,
                json.dumps(after, sort_keys=True) if after else None,
                actor_user.user_id,
            ),
        )

    def _employment_row(self, employee_id: int) -> dict | None:
        return self._row_dict("employee_employments", employee_id)

    def get_employment_detail(self, actor: Any, employee_id: int) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        self.permission_checker.assert_can_view(actor, employee_tenant_id=tenant_id)
        employment = self._employment_row(employee_id) or {}
        contracts = [
            dict(row)
            for row in self.conn.execute(
                """
                SELECT * FROM employee_contracts
                WHERE employee_id = ? AND deleted_at IS NULL
                ORDER BY is_active DESC, COALESCE(start_date, '') DESC, id DESC
                """,
                (employee_id,),
            ).fetchall()
        ]
        histories = [
            dict(row)
            for row in self.conn.execute(
                """
                SELECT id, employee_id, employment_id, change_type, changed_by_user_id, changed_at
                FROM employee_employment_histories
                WHERE employee_id = ?
                ORDER BY changed_at DESC, id DESC
                LIMIT 20
                """,
                (employee_id,),
            ).fetchall()
        ]
        return {
            "employment": employment,
            "contracts": contracts,
            "histories": histories,
            "completion": {
                "has_employment": bool(employment),
                "has_contract": bool(contracts),
            },
        }

    def update_employment(self, actor: Any, employee_id: int, payload: dict) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=tenant_id)
        clean = validate_employment(payload)
        before = self._employment_row(employee_id)
        employee = self.conn.execute("SELECT employee_number, nik, tenant_id FROM employees WHERE id = ?", (employee_id,)).fetchone()
        employee_number = (employee["employee_number"] or employee["nik"]) if employee else None
        self.conn.execute(
            """
            INSERT INTO employee_employments (
                employee_id, tenant_id, employee_number, employment_status,
                employment_type, join_date, probation_start_date, probation_end_date,
                permanent_date, last_working_date, work_email, work_phone,
                exit_reason, department_name, position_name, job_level_name,
                project_or_division_name, supervisor_employee_id,
                manager_employee_id, work_location_id, default_shift_id,
                department_id, position_id, job_level_id,
                migration_source, created_at, created_by_user_id,
                updated_at, updated_by_user_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'service', CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?)
            ON CONFLICT(employee_id) DO UPDATE SET
                employment_status = excluded.employment_status,
                employment_type = excluded.employment_type,
                join_date = excluded.join_date,
                probation_start_date = excluded.probation_start_date,
                probation_end_date = excluded.probation_end_date,
                permanent_date = excluded.permanent_date,
                last_working_date = excluded.last_working_date,
                work_email = excluded.work_email,
                work_phone = excluded.work_phone,
                exit_reason = excluded.exit_reason,
                department_name = excluded.department_name,
                position_name = excluded.position_name,
                job_level_name = excluded.job_level_name,
                project_or_division_name = excluded.project_or_division_name,
                supervisor_employee_id = excluded.supervisor_employee_id,
                manager_employee_id = excluded.manager_employee_id,
                work_location_id = excluded.work_location_id,
                default_shift_id = excluded.default_shift_id,
                department_id = excluded.department_id,
                position_id = excluded.position_id,
                job_level_id = excluded.job_level_id,
                updated_at = CURRENT_TIMESTAMP,
                updated_by_user_id = excluded.updated_by_user_id
            """,
            (
                employee_id,
                tenant_id,
                employee_number,
                clean.employment_status,
                clean.employment_type,
                clean.join_date,
                clean.probation_start_date,
                clean.probation_end_date,
                clean.permanent_date,
                clean.last_working_date,
                clean.work_email,
                clean.work_phone,
                clean.exit_reason,
                clean.department_name,
                clean.position_name,
                clean.job_level_name,
                clean.project_or_division_name,
                clean.supervisor_employee_id,
                clean.manager_employee_id,
                clean.work_location_id,
                clean.default_shift_id,
                clean.department_id,
                clean.position_id,
                clean.job_level_id,
                actor_user.user_id,
                actor_user.user_id,
            ),
        )
        after = self._employment_row(employee_id)
        self._write_history(
            actor_user,
            employee_id,
            int(after["id"]) if after and after.get("id") is not None else None,
            "employment_update",
            before,
            after,
        )
        self._emit_audit(actor_user, "employee_employment_update", employee_id, before, after)
        return after or {}

    def create_contract(self, actor: Any, employee_id: int, payload: dict) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=tenant_id)
        clean = validate_contract(payload)
        employment = self._employment_row(employee_id)
        if not employment:
            employment = self.update_employment(
                actor_user,
                employee_id,
                {"employment_status": "draft", "employment_type": clean.contract_type},
            )
        if clean.is_active:
            self.conn.execute(
                """
                UPDATE employee_contracts
                SET is_active = 0, updated_at = CURRENT_TIMESTAMP, updated_by_user_id = ?
                WHERE employee_id = ? AND deleted_at IS NULL AND is_active = 1
                """,
                (actor_user.user_id, employee_id),
            )
        cur = self.conn.execute(
            """
            INSERT INTO employee_contracts (
                employee_id, employment_id, contract_number, contract_type,
                contract_status, start_date, end_date, notes, is_active,
                migration_source, created_at, created_by_user_id,
                updated_at, updated_by_user_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'service', CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?)
            """,
            (
                employee_id,
                employment.get("id"),
                clean.contract_number,
                clean.contract_type,
                clean.contract_status,
                clean.start_date,
                clean.end_date,
                clean.notes,
                1 if clean.is_active else 0,
                actor_user.user_id,
                actor_user.user_id,
            ),
        )
        row = self.conn.execute("SELECT * FROM employee_contracts WHERE id = ?", (cur.lastrowid,)).fetchone()
        after = dict(row) if row else {}
        self._write_history(actor_user, employee_id, employment.get("id"), "contract_create", None, after)
        self._emit_audit(actor_user, "employee_contract_create", employee_id, None, after)
        return after


class EducationExperienceService(_BaseEmployeeService):
    _CONFIG = {
        "education": {
            "table": "employee_educations",
            "validator": validate_education,
            "fields": [
                "education_level",
                "institution_name",
                "major",
                "start_year",
                "graduation_year",
                "gpa",
                "certificate_number",
                "document_id",
                "notes",
                "sort_order",
            ],
            "order": "sort_order ASC, COALESCE(graduation_year, 0) DESC, id DESC",
            "audit": "employee_education",
        },
        "experience": {
            "table": "employee_work_experiences",
            "validator": validate_work_experience,
            "fields": [
                "company_name",
                "position_name",
                "industry",
                "start_date",
                "end_date",
                "is_current",
                "job_description",
                "reason_for_leaving",
                "reference_contact",
                "document_id",
                "sort_order",
            ],
            "order": "sort_order ASC, is_current DESC, COALESCE(start_date, '') DESC, id DESC",
            "audit": "employee_work_experience",
        },
        "certification": {
            "table": "employee_certifications",
            "validator": validate_certification,
            "fields": [
                "certification_name",
                "issuing_organization",
                "certificate_number",
                "issue_date",
                "expiry_date",
                "document_id",
                "notes",
                "sort_order",
            ],
            "order": "sort_order ASC, COALESCE(expiry_date, '') ASC, certification_name ASC, id DESC",
            "audit": "employee_certification",
        },
    }

    def get_detail(self, actor: Any, employee_id: int) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        self.permission_checker.assert_can_view(actor, employee_tenant_id=tenant_id)
        data: dict[str, list[dict]] = {}
        for key, config in self._CONFIG.items():
            rows = self.conn.execute(
                f"""
                SELECT * FROM {config["table"]}
                WHERE employee_id = ? AND deleted_at IS NULL
                ORDER BY {config["order"]}
                """,
                (employee_id,),
            ).fetchall()
            data[f"{key}s" if key != "experience" else "experiences"] = [dict(row) for row in rows]
        data["completion"] = {
            "has_education": bool(data["educations"]),
            "has_experience": bool(data["experiences"]),
            "has_certification": bool(data["certifications"]),
        }
        return data

    def upsert_record(self, actor: Any, employee_id: int, record_type: str, payload: dict, record_id: int | None = None) -> dict:
        config = self._config(record_type)
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=tenant_id)
        clean = config["validator"](payload)
        values = asdict(clean)
        fields = config["fields"]
        table = config["table"]
        before = None
        if record_id:
            before = self._record_row(table, employee_id, record_id)
            assignments = ", ".join([f"{field} = ?" for field in fields])
            self.conn.execute(
                f"""
                UPDATE {table}
                SET {assignments},
                    updated_at = CURRENT_TIMESTAMP,
                    updated_by_user_id = ?
                WHERE id = ? AND employee_id = ? AND deleted_at IS NULL
                """,
                tuple(1 if values[field] is True else 0 if values[field] is False else values[field] for field in fields)
                + (actor_user.user_id, record_id, employee_id),
            )
            after = self._record_row(table, employee_id, record_id)
            action = f"{config['audit']}_update"
        else:
            columns = ", ".join(["employee_id", *fields, "migration_source", "created_at", "created_by_user_id", "updated_at", "updated_by_user_id"])
            value_placeholders = ", ".join(["?"] * len(fields))
            cur = self.conn.execute(
                f"""
                INSERT INTO {table} ({columns})
                VALUES (?, {value_placeholders}, 'service', CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?)
                """,
                (employee_id,)
                + tuple(1 if values[field] is True else 0 if values[field] is False else values[field] for field in fields)
                + (actor_user.user_id, actor_user.user_id),
            )
            after = self._record_row(table, employee_id, int(cur.lastrowid))
            action = f"{config['audit']}_create"
        self._emit_audit(actor_user, action, employee_id, before, after)
        return after or {}

    def archive_record(self, actor: Any, employee_id: int, record_type: str, record_id: int, reason: str | None = None) -> dict:
        config = self._config(record_type)
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=tenant_id)
        table = config["table"]
        before = self._record_row(table, employee_id, record_id)
        self.conn.execute(
            f"""
            UPDATE {table}
            SET deleted_at = CURRENT_TIMESTAMP,
                deleted_by = ?,
                delete_reason = ?,
                updated_at = CURRENT_TIMESTAMP,
                updated_by_user_id = ?
            WHERE id = ? AND employee_id = ? AND deleted_at IS NULL
            """,
            (actor_user.user_id, reason, actor_user.user_id, record_id, employee_id),
        )
        after = self.conn.execute(f"SELECT * FROM {table} WHERE id = ? AND employee_id = ?", (record_id, employee_id)).fetchone()
        after_dict = dict(after) if after else None
        self._emit_audit(actor_user, f"{config['audit']}_archive", employee_id, before, after_dict)
        return after_dict or {}

    def _config(self, record_type: str) -> dict:
        if record_type not in self._CONFIG:
            from .errors import EmployeeValidationError

            raise EmployeeValidationError("Tipe record education/experience tidak valid.", details={"field": "record_type"})
        return self._CONFIG[record_type]

    def _record_row(self, table: str, employee_id: int, record_id: int) -> dict | None:
        row = self.conn.execute(
            f"SELECT * FROM {table} WHERE id = ? AND employee_id = ? AND deleted_at IS NULL",
            (record_id, employee_id),
        ).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Record employee tidak ditemukan.", details={"record_id": record_id})
        return dict(row)


class PayrollFinanceService(_BaseEmployeeService):
    _PROFILE_FIELDS = [
        "tax_number",
        "tax_status",
        "ptkp_status",
        "bpjs_health_number",
        "bpjs_employment_number",
        "bpjs_health_status",
        "bpjs_employment_status",
        "payroll_group_id",
        "salary_structure_id",
        "payment_method",
        "payroll_effective_date",
        "currency",
        "verification_status",
    ]

    _BANK_FIELDS = [
        "bank_id",
        "bank_name",
        "bank_branch",
        "account_number",
        "account_holder_name",
        "is_primary",
        "verification_status",
        "document_id",
    ]

    def get_detail(self, actor: Any, employee_id: int, *, reveal_sensitive: bool = False) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        if reveal_sensitive:
            self.permission_checker.assert_can_view_restricted(actor, employee_tenant_id=tenant_id)
        else:
            self.permission_checker.assert_can_view(actor, employee_tenant_id=tenant_id)
        profile_row = self.conn.execute(
            """
            SELECT * FROM employee_payroll_finance_profiles
            WHERE employee_id = ? AND deleted_at IS NULL
            LIMIT 1
            """,
            (employee_id,),
        ).fetchone()
        bank_rows = self.conn.execute(
            """
            SELECT * FROM employee_bank_accounts
            WHERE employee_id = ? AND deleted_at IS NULL
            ORDER BY is_primary DESC, id DESC
            """,
            (employee_id,),
        ).fetchall()
        profile = dict(profile_row) if profile_row else {}
        accounts = [dict(row) for row in bank_rows]
        if not reveal_sensitive:
            for field in ("tax_number", "bpjs_health_number", "bpjs_employment_number"):
                profile[field] = mask_sensitive(profile.get(field))
            for account in accounts:
                account["account_number"] = mask_sensitive(account.get("account_number"))
        return {
            "profile": profile,
            "bank_accounts": accounts,
            "sensitive_masked": not reveal_sensitive,
            "completion": {
                "has_profile": bool(profile),
                "has_primary_bank": any(account.get("is_primary") for account in accounts),
            },
        }

    def update_profile(self, actor: Any, employee_id: int, payload: dict) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=tenant_id)
        clean = validate_payroll_finance_profile(payload)
        values = asdict(clean)
        before = self._profile_row(employee_id)
        fields = self._PROFILE_FIELDS
        assignments = ", ".join([f"{field} = excluded.{field}" for field in fields])
        self.conn.execute(
            f"""
            INSERT INTO employee_payroll_finance_profiles (
                employee_id, {", ".join(fields)}, migration_source,
                created_at, created_by_user_id, updated_at, updated_by_user_id
            ) VALUES (
                ?, {", ".join(["?"] * len(fields))}, 'service',
                CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?
            )
            ON CONFLICT(employee_id) DO UPDATE SET
                {assignments},
                updated_at = CURRENT_TIMESTAMP,
                updated_by_user_id = excluded.updated_by_user_id
            """,
            (employee_id,)
            + tuple(values[field] for field in fields)
            + (actor_user.user_id, actor_user.user_id),
        )
        after = self._profile_row(employee_id)
        self._emit_audit(actor_user, "employee_payroll_finance_profile_update", employee_id, before, after)
        return after or {}

    def upsert_bank_account(self, actor: Any, employee_id: int, payload: dict, account_id: int | None = None) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=tenant_id)
        clean = validate_bank_account(payload)
        values = asdict(clean)
        if clean.is_primary:
            self.conn.execute(
                """
                UPDATE employee_bank_accounts
                SET is_primary = 0, updated_at = CURRENT_TIMESTAMP, updated_by_user_id = ?
                WHERE employee_id = ? AND deleted_at IS NULL AND is_primary = 1
                """,
                (actor_user.user_id, employee_id),
            )
        before = None
        if account_id:
            before = self._bank_row(employee_id, account_id)
            assignments = ", ".join([f"{field} = ?" for field in self._BANK_FIELDS])
            self.conn.execute(
                f"""
                UPDATE employee_bank_accounts
                SET {assignments},
                    updated_at = CURRENT_TIMESTAMP,
                    updated_by_user_id = ?
                WHERE id = ? AND employee_id = ? AND deleted_at IS NULL
                """,
                tuple(1 if values[field] is True else 0 if values[field] is False else values[field] for field in self._BANK_FIELDS)
                + (actor_user.user_id, account_id, employee_id),
            )
            after = self._bank_row(employee_id, account_id)
            action = "employee_bank_account_update"
        else:
            columns = ", ".join(["employee_id", *self._BANK_FIELDS, "migration_source", "created_at", "created_by_user_id", "updated_at", "updated_by_user_id"])
            cur = self.conn.execute(
                f"""
                INSERT INTO employee_bank_accounts ({columns})
                VALUES (?, {", ".join(["?"] * len(self._BANK_FIELDS))}, 'service', CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?)
                """,
                (employee_id,)
                + tuple(1 if values[field] is True else 0 if values[field] is False else values[field] for field in self._BANK_FIELDS)
                + (actor_user.user_id, actor_user.user_id),
            )
            after = self._bank_row(employee_id, int(cur.lastrowid))
            action = "employee_bank_account_create"
        self._emit_audit(actor_user, action, employee_id, before, after)
        return after or {}

    def archive_bank_account(self, actor: Any, employee_id: int, account_id: int, reason: str | None = None) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=tenant_id)
        before = self._bank_row(employee_id, account_id)
        self.conn.execute(
            """
            UPDATE employee_bank_accounts
            SET deleted_at = CURRENT_TIMESTAMP,
                deleted_by = ?,
                delete_reason = ?,
                is_primary = 0,
                updated_at = CURRENT_TIMESTAMP,
                updated_by_user_id = ?
            WHERE id = ? AND employee_id = ? AND deleted_at IS NULL
            """,
            (actor_user.user_id, reason, actor_user.user_id, account_id, employee_id),
        )
        row = self.conn.execute("SELECT * FROM employee_bank_accounts WHERE id = ? AND employee_id = ?", (account_id, employee_id)).fetchone()
        after = dict(row) if row else None
        self._emit_audit(actor_user, "employee_bank_account_archive", employee_id, before, after)
        return after or {}

    def _profile_row(self, employee_id: int) -> dict | None:
        row = self.conn.execute(
            "SELECT * FROM employee_payroll_finance_profiles WHERE employee_id = ? AND deleted_at IS NULL LIMIT 1",
            (employee_id,),
        ).fetchone()
        return dict(row) if row else None

    def _bank_row(self, employee_id: int, account_id: int) -> dict | None:
        row = self.conn.execute(
            "SELECT * FROM employee_bank_accounts WHERE id = ? AND employee_id = ? AND deleted_at IS NULL",
            (account_id, employee_id),
        ).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Rekening employee tidak ditemukan.", details={"account_id": account_id})
        return dict(row)


class LegalComplianceService(_BaseEmployeeService):
    _FIELDS = [
        "compliance_type_id",
        "compliance_type",
        "document_number",
        "issued_date",
        "expiry_date",
        "issuing_authority",
        "status",
        "document_id",
        "notes",
        "notification_hook_key",
    ]

    def list_types(self, actor: Any, *, tenant_id: int | None = None) -> list[dict]:
        self.permission_checker.assert_can_view(actor, employee_tenant_id=tenant_id)
        return [
            dict(row)
            for row in self.conn.execute(
                """
                SELECT * FROM employee_compliance_types
                WHERE is_active = 1
                ORDER BY code
                """
            ).fetchall()
        ]

    def get_detail(
        self,
        actor: Any,
        employee_id: int,
        *,
        expiry_filter: str | None = None,
        expiring_days: int = 30,
    ) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        self.permission_checker.assert_can_view(actor, employee_tenant_id=tenant_id)
        rows = [
            self._with_expiry_status(dict(row), expiring_days=expiring_days)
            for row in self.conn.execute(
                """
                SELECT r.*, t.label AS compliance_type_label
                FROM employee_compliance_records r
                LEFT JOIN employee_compliance_types t ON t.id = r.compliance_type_id
                WHERE r.employee_id = ? AND r.deleted_at IS NULL
                ORDER BY COALESCE(r.expiry_date, '9999-12-31') ASC, r.compliance_type ASC, r.id DESC
                """,
                (employee_id,),
            ).fetchall()
        ]
        if expiry_filter:
            rows = [row for row in rows if row.get("expiry_status") == expiry_filter]
        return {
            "compliance_records": rows,
            "types": self.list_types(actor, tenant_id=tenant_id),
            "filters": {"expiry_filter": expiry_filter, "expiring_days": expiring_days},
            "completion": {
                "has_compliance": bool(rows),
                "has_expiring_soon": any(row.get("expiry_status") == "expiring_soon" for row in rows),
                "has_expired": any(row.get("expiry_status") == "expired" for row in rows),
            },
        }

    def upsert_record(self, actor: Any, employee_id: int, payload: dict, record_id: int | None = None) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=tenant_id)
        clean = validate_compliance(payload)
        type_id = self._compliance_type_id(clean.compliance_type)
        values = asdict(clean)
        values["compliance_type_id"] = type_id
        before = None
        if record_id:
            before = self._record_row(employee_id, record_id)
            assignments = ", ".join([f"{field} = ?" for field in self._FIELDS])
            self.conn.execute(
                f"""
                UPDATE employee_compliance_records
                SET {assignments},
                    updated_at = CURRENT_TIMESTAMP,
                    updated_by_user_id = ?
                WHERE id = ? AND employee_id = ? AND deleted_at IS NULL
                """,
                tuple(values[field] for field in self._FIELDS) + (actor_user.user_id, record_id, employee_id),
            )
            after = self._record_row(employee_id, record_id)
            action = "employee_compliance_record_update"
        else:
            columns = ", ".join(["employee_id", *self._FIELDS, "migration_source", "created_at", "created_by_user_id", "updated_at", "updated_by_user_id"])
            cur = self.conn.execute(
                f"""
                INSERT INTO employee_compliance_records ({columns})
                VALUES (?, {", ".join(["?"] * len(self._FIELDS))}, 'service', CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?)
                """,
                (employee_id,) + tuple(values[field] for field in self._FIELDS) + (actor_user.user_id, actor_user.user_id),
            )
            after = self._record_row(employee_id, int(cur.lastrowid))
            action = "employee_compliance_record_create"
        self._emit_audit(actor_user, action, employee_id, before, after)
        self._emit_notification_placeholder(actor_user, employee_id, after)
        return self._with_expiry_status(after or {})

    def archive_record(self, actor: Any, employee_id: int, record_id: int, reason: str | None = None) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=tenant_id)
        before = self._record_row(employee_id, record_id)
        self.conn.execute(
            """
            UPDATE employee_compliance_records
            SET deleted_at = CURRENT_TIMESTAMP,
                deleted_by = ?,
                delete_reason = ?,
                updated_at = CURRENT_TIMESTAMP,
                updated_by_user_id = ?
            WHERE id = ? AND employee_id = ? AND deleted_at IS NULL
            """,
            (actor_user.user_id, reason, actor_user.user_id, record_id, employee_id),
        )
        row = self.conn.execute(
            "SELECT * FROM employee_compliance_records WHERE id = ? AND employee_id = ?",
            (record_id, employee_id),
        ).fetchone()
        after = dict(row) if row else None
        self._emit_audit(actor_user, "employee_compliance_record_archive", employee_id, before, after)
        return after or {}

    def _compliance_type_id(self, code: str | None) -> int | None:
        row = self.conn.execute(
            "SELECT id FROM employee_compliance_types WHERE code = ? AND is_active = 1",
            (code,),
        ).fetchone()
        return int(row["id"]) if row else None

    def _record_row(self, employee_id: int, record_id: int) -> dict | None:
        row = self.conn.execute(
            """
            SELECT * FROM employee_compliance_records
            WHERE id = ? AND employee_id = ? AND deleted_at IS NULL
            """,
            (record_id, employee_id),
        ).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Compliance record tidak ditemukan.", details={"record_id": record_id})
        return dict(row)

    def _with_expiry_status(self, row: dict, *, expiring_days: int = 30) -> dict:
        status = row.get("status") or "pending_verification"
        expiry_date = row.get("expiry_date")
        if status in {"not_required", "pending_verification"}:
            expiry_status = status
        elif not expiry_date:
            expiry_status = "valid"
        else:
            try:
                days_left = (date.fromisoformat(str(expiry_date)) - date.today()).days
            except ValueError:
                days_left = None
            if days_left is None:
                expiry_status = status
            elif days_left < 0:
                expiry_status = "expired"
            elif days_left <= max(0, int(expiring_days or 30)):
                expiry_status = "expiring_soon"
            else:
                expiry_status = "valid"
            row["days_until_expiry"] = days_left
        row["expiry_status"] = expiry_status
        return row

    def _emit_notification_placeholder(self, actor_user: Any, employee_id: int, record: dict | None) -> None:
        if not record or not record.get("expiry_date"):
            return
        self.audit_hook(
            {
                "entity_type": "employee",
                "entity_id": employee_id,
                "action": "employee_compliance_notification_hook_prepared",
                "actor_user_id": actor_user.user_id,
                "before": None,
                "after": {
                    "record_id": record.get("id"),
                    "compliance_type": record.get("compliance_type"),
                    "expiry_date": record.get("expiry_date"),
                    "hook_key": record.get("notification_hook_key") or "compliance_expiry",
                },
            }
        )


class AdditionalInfoService(_BaseEmployeeService):
    _PROFILE_FIELDS = [
        "shirt_size",
        "pants_size",
        "jacket_size",
        "shoe_size",
        "helmet_size",
        "height_cm",
        "weight_kg",
        "general_notes",
        "internal_hr_notes",
        "special_requirements",
        "hobbies",
    ]
    _MEDICAL_FIELDS = [
        "allergy_notes",
        "medical_condition_notes",
        "medication_notes",
        "work_restriction_notes",
        "last_medical_check_date",
        "medical_clearance_status",
    ]
    _REPEATABLE = {
        "skill": {
            "table": "employee_skills",
            "validator": validate_skill,
            "fields": ["skill_name", "skill_level", "notes", "sort_order"],
            "order": "sort_order ASC, skill_name ASC, id DESC",
            "audit": "employee_skill",
        },
        "language": {
            "table": "employee_languages",
            "validator": validate_language,
            "fields": ["language_name", "language_level", "notes", "sort_order"],
            "order": "sort_order ASC, language_name ASC, id DESC",
            "audit": "employee_language",
        },
    }

    def get_detail(self, actor: Any, employee_id: int, *, reveal_sensitive: bool = False) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        if reveal_sensitive:
            self.permission_checker.assert_can_view_restricted(actor, employee_tenant_id=tenant_id)
        else:
            self.permission_checker.assert_can_view(actor, employee_tenant_id=tenant_id)
        profile = self._profile_row(employee_id) or {}
        medical = self._medical_row(employee_id) or {}
        if not reveal_sensitive:
            profile["internal_hr_notes"] = None if not profile.get("internal_hr_notes") else "[restricted]"
            medical = {
                "medical_clearance_status": medical.get("medical_clearance_status"),
                "last_medical_check_date": medical.get("last_medical_check_date"),
                "restricted": bool(medical),
            }
        skills = self._list_repeatable(employee_id, "skill")
        languages = self._list_repeatable(employee_id, "language")
        return {
            "profile": profile,
            "medical": medical,
            "skills": skills,
            "languages": languages,
            "sensitive_masked": not reveal_sensitive,
            "completion": {
                "has_uniform": any(profile.get(field) for field in ("shirt_size", "pants_size", "jacket_size", "shoe_size", "helmet_size")),
                "has_physical": bool(profile.get("height_cm") or profile.get("weight_kg")),
                "has_skills": bool(skills),
                "has_languages": bool(languages),
                "has_medical": bool(medical),
            },
        }

    def update_profile(self, actor: Any, employee_id: int, payload: dict) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=tenant_id)
        clean = validate_additional_profile(payload)
        values = asdict(clean)
        before = self._profile_row(employee_id)
        fields = self._PROFILE_FIELDS
        assignments = ", ".join([f"{field} = excluded.{field}" for field in fields])
        self.conn.execute(
            f"""
            INSERT INTO employee_additional_profiles (
                employee_id, {", ".join(fields)}, migration_source,
                created_at, created_by_user_id, updated_at, updated_by_user_id
            ) VALUES (?, {", ".join(["?"] * len(fields))}, 'service', CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?)
            ON CONFLICT(employee_id) DO UPDATE SET
                {assignments},
                updated_at = CURRENT_TIMESTAMP,
                updated_by_user_id = excluded.updated_by_user_id
            """,
            (employee_id,) + tuple(values[field] for field in fields) + (actor_user.user_id, actor_user.user_id),
        )
        after = self._profile_row(employee_id)
        self._emit_audit(actor_user, "employee_additional_profile_update", employee_id, before, after)
        return after or {}

    def update_medical(self, actor: Any, employee_id: int, payload: dict) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_view_restricted(actor, employee_tenant_id=tenant_id)
        self.permission_checker.assert_can_manage(actor_user, employee_tenant_id=tenant_id)
        clean = validate_medical_notes(payload)
        values = asdict(clean)
        before = self._medical_row(employee_id)
        fields = self._MEDICAL_FIELDS
        assignments = ", ".join([f"{field} = excluded.{field}" for field in fields])
        self.conn.execute(
            f"""
            INSERT INTO employee_medical_notes (
                employee_id, {", ".join(fields)}, migration_source,
                created_at, created_by_user_id, updated_at, updated_by_user_id
            ) VALUES (?, {", ".join(["?"] * len(fields))}, 'service', CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?)
            ON CONFLICT(employee_id) DO UPDATE SET
                {assignments},
                updated_at = CURRENT_TIMESTAMP,
                updated_by_user_id = excluded.updated_by_user_id
            """,
            (employee_id,) + tuple(values[field] for field in fields) + (actor_user.user_id, actor_user.user_id),
        )
        after = self._medical_row(employee_id)
        self._emit_audit(actor_user, "employee_medical_notes_update", employee_id, before, after)
        return after or {}

    def upsert_repeatable(self, actor: Any, employee_id: int, record_type: str, payload: dict, record_id: int | None = None) -> dict:
        config = self._repeatable_config(record_type)
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=tenant_id)
        clean = config["validator"](payload)
        values = asdict(clean)
        fields = config["fields"]
        table = config["table"]
        before = None
        if record_id:
            before = self._repeatable_row(employee_id, record_type, record_id)
            assignments = ", ".join([f"{field} = ?" for field in fields])
            self.conn.execute(
                f"""
                UPDATE {table}
                SET {assignments},
                    updated_at = CURRENT_TIMESTAMP,
                    updated_by_user_id = ?
                WHERE id = ? AND employee_id = ? AND deleted_at IS NULL
                """,
                tuple(values[field] for field in fields) + (actor_user.user_id, record_id, employee_id),
            )
            after = self._repeatable_row(employee_id, record_type, record_id)
            action = f"{config['audit']}_update"
        else:
            columns = ", ".join(["employee_id", *fields, "migration_source", "created_at", "created_by_user_id", "updated_at", "updated_by_user_id"])
            cur = self.conn.execute(
                f"""
                INSERT INTO {table} ({columns})
                VALUES (?, {", ".join(["?"] * len(fields))}, 'service', CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?)
                """,
                (employee_id,) + tuple(values[field] for field in fields) + (actor_user.user_id, actor_user.user_id),
            )
            after = self._repeatable_row(employee_id, record_type, int(cur.lastrowid))
            action = f"{config['audit']}_create"
        self._emit_audit(actor_user, action, employee_id, before, after)
        return after or {}

    def archive_repeatable(self, actor: Any, employee_id: int, record_type: str, record_id: int, reason: str | None = None) -> dict:
        config = self._repeatable_config(record_type)
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=tenant_id)
        before = self._repeatable_row(employee_id, record_type, record_id)
        self.conn.execute(
            f"""
            UPDATE {config["table"]}
            SET deleted_at = CURRENT_TIMESTAMP,
                deleted_by = ?,
                delete_reason = ?,
                updated_at = CURRENT_TIMESTAMP,
                updated_by_user_id = ?
            WHERE id = ? AND employee_id = ? AND deleted_at IS NULL
            """,
            (actor_user.user_id, reason, actor_user.user_id, record_id, employee_id),
        )
        row = self.conn.execute(
            f"SELECT * FROM {config['table']} WHERE id = ? AND employee_id = ?",
            (record_id, employee_id),
        ).fetchone()
        after = dict(row) if row else None
        self._emit_audit(actor_user, f"{config['audit']}_archive", employee_id, before, after)
        return after or {}

    def _profile_row(self, employee_id: int) -> dict | None:
        row = self.conn.execute(
            "SELECT * FROM employee_additional_profiles WHERE employee_id = ? AND deleted_at IS NULL LIMIT 1",
            (employee_id,),
        ).fetchone()
        return dict(row) if row else None

    def _medical_row(self, employee_id: int) -> dict | None:
        row = self.conn.execute(
            "SELECT * FROM employee_medical_notes WHERE employee_id = ? AND deleted_at IS NULL LIMIT 1",
            (employee_id,),
        ).fetchone()
        return dict(row) if row else None

    def _list_repeatable(self, employee_id: int, record_type: str) -> list[dict]:
        config = self._repeatable_config(record_type)
        return [
            dict(row)
            for row in self.conn.execute(
                f"""
                SELECT * FROM {config["table"]}
                WHERE employee_id = ? AND deleted_at IS NULL
                ORDER BY {config["order"]}
                """,
                (employee_id,),
            ).fetchall()
        ]

    def _repeatable_row(self, employee_id: int, record_type: str, record_id: int) -> dict | None:
        config = self._repeatable_config(record_type)
        row = self.conn.execute(
            f"SELECT * FROM {config['table']} WHERE id = ? AND employee_id = ? AND deleted_at IS NULL",
            (record_id, employee_id),
        ).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Additional record tidak ditemukan.", details={"record_id": record_id})
        return dict(row)

    def _repeatable_config(self, record_type: str) -> dict:
        if record_type not in self._REPEATABLE:
            from .errors import EmployeeValidationError

            raise EmployeeValidationError("Tipe additional record tidak valid.", details={"field": "record_type"})
        return self._REPEATABLE[record_type]


class DocumentService(_BaseEmployeeService):
    _FIELDS = [
        "document_type_id",
        "document_type",
        "document_name",
        "document_number",
        "original_filename",
        "storage_key",
        "mime_type",
        "file_size",
        "file_sha256",
        "issued_date",
        "expiry_date",
        "verification_status",
        "uploaded_by",
        "uploaded_at",
        "is_confidential",
        "notes",
        "antivirus_status",
    ]

    def list_types(self, actor: Any, *, tenant_id: int | None = None) -> list[dict]:
        self.permission_checker.assert_can_view(actor, employee_tenant_id=tenant_id)
        return [
            dict(row)
            for row in self.conn.execute(
                """
                SELECT * FROM employee_document_types
                WHERE is_active = 1
                ORDER BY code
                """
            ).fetchall()
        ]

    def get_detail(self, actor: Any, employee_id: int, *, include_confidential: bool = False) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        if include_confidential:
            self.permission_checker.assert_can_view_restricted(actor, employee_tenant_id=tenant_id)
        else:
            self.permission_checker.assert_can_view(actor, employee_tenant_id=tenant_id)
        where_confidential = "" if include_confidential else "AND COALESCE(d.is_confidential, 0) = 0"
        rows = [
            self._public_document_dict(dict(row))
            for row in self.conn.execute(
                f"""
                SELECT d.*, t.label AS document_type_label
                FROM employee_documents d
                LEFT JOIN employee_document_types t ON t.id = d.document_type_id
                WHERE d.employee_id = ? AND d.deleted_at IS NULL {where_confidential}
                ORDER BY COALESCE(d.expiry_date, '9999-12-31') ASC, d.document_type ASC, d.id DESC
                """,
                (employee_id,),
            ).fetchall()
        ]
        return {
            "documents": rows,
            "types": self.list_types(actor, tenant_id=tenant_id),
            "confidential_included": include_confidential,
            "completion": {
                "has_documents": bool(rows),
                "has_verified": any(row.get("verification_status") == "verified" for row in rows),
                "has_expiring": any(row.get("expiry_date") for row in rows),
            },
        }

    def create_document(self, actor: Any, employee_id: int, payload: dict) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=tenant_id)
        clean = validate_document_metadata(payload)
        values = asdict(clean)
        values["document_type_id"] = self._document_type_id(clean.document_type)
        values["uploaded_by"] = actor_user.user_id
        values["uploaded_at"] = payload.get("uploaded_at") or datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        fields = self._FIELDS
        cur = self.conn.execute(
            f"""
            INSERT INTO employee_documents (
                employee_id, {", ".join(fields)}, migration_source,
                created_at, created_by_user_id, updated_at, updated_by_user_id
            ) VALUES (
                ?, {", ".join(["?"] * len(fields))},
                'service', CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?
            )
            """,
            (employee_id,)
            + tuple(1 if values[field] is True else 0 if values[field] is False else values[field] for field in fields)
            + (actor_user.user_id, actor_user.user_id),
        )
        row = self._document_row(employee_id, int(cur.lastrowid), include_confidential=True)
        self._emit_audit(actor_user, "employee_document_upload", employee_id, None, self._public_document_dict(row or {}))
        self.audit_hook(
            {
                "entity_type": "employee",
                "entity_id": employee_id,
                "action": "employee_document_antivirus_placeholder",
                "actor_user_id": actor_user.user_id,
                "before": None,
                "after": {"document_id": row.get("id") if row else None, "antivirus_status": "pending"},
            }
        )
        return self._public_document_dict(row or {})

    def verify_document(self, actor: Any, employee_id: int, document_id: int, status: str, notes: str | None = None) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=tenant_id)
        if status not in {"unverified", "pending", "verified", "rejected"}:
            from .errors import EmployeeValidationError

            raise EmployeeValidationError("Status verifikasi dokumen tidak valid.", details={"field": "verification_status"})
        before = self._document_row(employee_id, document_id, include_confidential=True)
        self.conn.execute(
            """
            UPDATE employee_documents
            SET verification_status = ?,
                verified_by = ?,
                verified_at = CURRENT_TIMESTAMP,
                notes = COALESCE(?, notes),
                updated_at = CURRENT_TIMESTAMP,
                updated_by_user_id = ?
            WHERE id = ? AND employee_id = ? AND deleted_at IS NULL
            """,
            (status, actor_user.user_id, notes, actor_user.user_id, document_id, employee_id),
        )
        after = self._document_row(employee_id, document_id, include_confidential=True)
        self._emit_audit(actor_user, "employee_document_verify", employee_id, self._public_document_dict(before or {}), self._public_document_dict(after or {}))
        return self._public_document_dict(after or {})

    def document_for_download(self, actor: Any, employee_id: int, document_id: int) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        row = self._document_row(employee_id, document_id, include_confidential=True)
        if row and row.get("is_confidential"):
            actor_user = self.permission_checker.assert_can_view_restricted(actor, employee_tenant_id=tenant_id)
        else:
            actor_user = self.permission_checker.assert_can_view(actor, employee_tenant_id=tenant_id)
        self._emit_audit(actor_user, "employee_document_download", employee_id, None, self._public_document_dict(row or {}))
        return row or {}

    def archive_document(self, actor: Any, employee_id: int, document_id: int, reason: str | None = None) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=tenant_id)
        before = self._document_row(employee_id, document_id, include_confidential=True)
        self.conn.execute(
            """
            UPDATE employee_documents
            SET deleted_at = CURRENT_TIMESTAMP,
                deleted_by = ?,
                delete_reason = ?,
                updated_at = CURRENT_TIMESTAMP,
                updated_by_user_id = ?
            WHERE id = ? AND employee_id = ? AND deleted_at IS NULL
            """,
            (actor_user.user_id, reason, actor_user.user_id, document_id, employee_id),
        )
        row = self.conn.execute("SELECT * FROM employee_documents WHERE id = ? AND employee_id = ?", (document_id, employee_id)).fetchone()
        after = dict(row) if row else None
        self._emit_audit(actor_user, "employee_document_archive", employee_id, self._public_document_dict(before or {}), self._public_document_dict(after or {}))
        return self._public_document_dict(after or {})

    def _document_type_id(self, code: str | None) -> int | None:
        row = self.conn.execute(
            "SELECT id FROM employee_document_types WHERE code = ? AND is_active = 1",
            (code,),
        ).fetchone()
        return int(row["id"]) if row else None

    def _document_row(self, employee_id: int, document_id: int, *, include_confidential: bool = False) -> dict | None:
        row = self.conn.execute(
            """
            SELECT * FROM employee_documents
            WHERE id = ? AND employee_id = ? AND deleted_at IS NULL
            """,
            (document_id, employee_id),
        ).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Dokumen employee tidak ditemukan.", details={"document_id": document_id})
        document = dict(row)
        if document.get("is_confidential") and not include_confidential:
            document.pop("storage_key", None)
        return document

    def _public_document_dict(self, row: dict) -> dict:
        result = dict(row)
        result.pop("storage_key", None)
        return result
