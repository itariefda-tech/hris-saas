from __future__ import annotations

from dataclasses import asdict
from datetime import date, datetime, timedelta
from typing import Any, Callable
import json
import sqlite3

from repositories.employee import EmployeeCore7Repository

from .errors import EmployeeServiceForbidden, EmployeeServiceNotFound, EmployeeValidationError
from .permissions import EMPLOYEE_GLOBAL_ROLES, EmployeeActor, EmployeePermissionChecker
from .readiness import EMPLOYEE_ACTIVATION_STATUSES, EmployeeReadinessService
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

MOVEMENT_TYPES = {
    "PROMOTION",
    "MUTATION",
    "ROTATION",
    "DEMOTION",
    "EMPLOYMENT_STATUS_CHANGE",
    "CONTRACT_EXTENSION",
}
MOVEMENT_STATUSES = {
    "DRAFT",
    "PENDING_APPROVAL",
    "APPROVED",
    "REJECTED",
    "SCHEDULED",
    "APPLIED",
    "CANCELLED",
    "FAILED",
}
MOVEMENT_EMPLOYMENT_FIELDS = {
    "employment_status",
    "employment_type",
    "join_date",
    "probation_start_date",
    "probation_end_date",
    "permanent_date",
    "last_working_date",
    "exit_reason",
    "work_email",
    "work_phone",
    "department_name",
    "position_name",
    "job_level_name",
    "project_or_division_name",
    "supervisor_employee_id",
    "manager_employee_id",
    "work_location_id",
    "department_id",
    "organization_unit_id",
    "position_id",
    "job_level_id",
    "grade_id",
    "reports_to_position_id",
}
MOVEMENT_ORG_REF_FIELDS = {"department_id", "organization_unit_id", "position_id", "job_level_id", "grade_id"}
MOVEMENT_ORG_REF_MAP = {
    "department_id": ("departments", "name", "unit_code"),
    "organization_unit_id": ("departments", "name", "unit_code"),
    "position_id": ("positions", "name", "position_code"),
    "job_level_id": ("job_levels", "name", "level_code"),
    "grade_id": ("grades", "grade_name", "grade_code"),
}
MOVEMENT_CONTRACT_FIELDS = {"contract_number", "contract_type", "contract_status", "contract_start_date", "contract_end_date", "contract_notes"}
MOVEMENT_ASSIGNMENT_TYPES = {"MUTATION", "ROTATION", "PROMOTION", "DEMOTION"}
MOVEMENT_SEMANTIC_FIELDS = {
    "PROMOTION": {
        "position_name", "position_id", "job_level_name", "job_level_id", "grade_id",
        "reports_to_position_id", "supervisor_employee_id", "manager_employee_id",
    },
    "DEMOTION": {
        "position_name", "position_id", "job_level_name", "job_level_id", "grade_id",
        "reports_to_position_id", "supervisor_employee_id", "manager_employee_id",
    },
    "MUTATION": {
        "department_name", "department_id", "organization_unit_id", "position_name", "position_id",
        "project_or_division_name", "work_location_id", "supervisor_employee_id", "manager_employee_id",
        "reports_to_position_id",
    },
    "ROTATION": {
        "department_name", "department_id", "organization_unit_id", "position_name", "position_id",
        "project_or_division_name", "work_location_id", "supervisor_employee_id", "manager_employee_id",
        "reports_to_position_id",
    },
    "EMPLOYMENT_STATUS_CHANGE": {"employment_status", "last_working_date", "exit_reason"},
    "CONTRACT_EXTENSION": set(MOVEMENT_CONTRACT_FIELDS),
}
MOVEMENT_REQUIRED_FIELDS = {
    "EMPLOYMENT_STATUS_CHANGE": {"employment_status"},
    "CONTRACT_EXTENSION": {"contract_end_date"},
}
MOVEMENT_REQUEST_PERMISSIONS = {"employee_movement.create"}
MOVEMENT_APPROVE_PERMISSIONS = {"employee_movement.approve"}
MOVEMENT_APPLY_PERMISSIONS = {"employee_movement.apply"}
MOVEMENT_CANCEL_PERMISSIONS = {"employee_movement.cancel", "employee_movement.create"}
EMPLOYMENT_EXIT_STATUSES = {"inactive", "resigned", "terminated", "retired", "blacklisted"}
EMPLOYMENT_REHIRE_STATUSES = {"inactive", "resigned", "terminated", "retired"}
EMPLOYMENT_ACTIVE_STATUSES = {"active", "probation", "contract", "permanent", "suspended"}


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

    def _table_exists(self, table: str) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ? LIMIT 1",
            (table,),
        ).fetchone()
        return bool(row)

    def _table_columns(self, table: str) -> set[str]:
        if not self._table_exists(table):
            return set()
        return {str(row["name"]) for row in self.conn.execute(f"PRAGMA table_info({table})").fetchall()}

    def _workflow_notify(self, user_id: int | None, title: str, message: str, notification_type: str = "info") -> None:
        if not user_id or not self._table_exists("notifications"):
            return
        self.conn.execute(
            """
            INSERT INTO notifications (user_id, title, message, notification_type, type, is_read, created_at)
            VALUES (?, ?, ?, ?, ?, 0, CURRENT_TIMESTAMP)
            """,
            (int(user_id), title, message, notification_type, notification_type),
        )

    def _workflow_approver_ids(self, tenant_id: int | None) -> list[int]:
        if not self._table_exists("users"):
            return []
        params: list[object] = []
        scope = ""
        if tenant_id is not None:
            scope = "AND tenant_id = ?"
            params.append(int(tenant_id))
        rows = self.conn.execute(
            f"SELECT id, role FROM users WHERE is_active = 1 {scope} ORDER BY id",
            tuple(params),
        ).fetchall()
        role_permissions: dict[str, bool] = {}
        if self._table_exists("role_permissions"):
            for permission_row in self.conn.execute("SELECT role, permissions_json FROM role_permissions").fetchall():
                try:
                    permissions = json.loads(permission_row["permissions_json"] or "{}")
                except (TypeError, ValueError, json.JSONDecodeError):
                    permissions = {}
                role = str(permission_row["role"] or "")
                default_allowed = role not in {"employee", "client_admin", "client_pic"}
                role_permissions[role] = bool(permissions.get("employee_movement.approve", default_allowed))
        return [
            int(row["id"])
            for row in rows
            if str(row["role"] or "") in {"owner", "hr_superadmin"}
            or role_permissions.get(str(row["role"] or ""), str(row["role"] or "") not in {"employee", "client_admin", "client_pic"})
        ]

    def _notify_workflow_approvers(self, row: dict, label: str) -> None:
        request_number = str(row.get("movement_number") or row.get("id") or "-")
        due_at = row.get("approval_due_at") or "-"
        for user_id in self._workflow_approver_ids(row.get("tenant_id")):
            if row.get("requested_by_user_id") is not None and int(row["requested_by_user_id"]) == user_id:
                continue
            self._workflow_notify(
                user_id,
                f"Approval {label} menunggu",
                f"Request {request_number} menunggu approval. SLA: {due_at}.",
                "warning",
            )

    def _notify_workflow_requester(self, row: dict, event_label: str, notification_type: str = "info") -> None:
        recipient = row.get("requested_by_user_id") or row.get("created_by_user_id")
        self._workflow_notify(
            int(recipient) if recipient is not None else None,
            f"{event_label}: {row.get('movement_number') or row.get('id')}",
            f"Status workflow menjadi {row.get('request_status') or event_label}.",
            notification_type,
        )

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
                "before": self._audit_safe(before),
                "after": self._audit_safe(after),
            }
        )

    def _audit_safe(self, value: Any) -> Any:
        sensitive_keys = {
            "nik",
            "email",
            "personal_email",
            "work_email",
            "no_hp",
            "phone",
            "address",
            "address_line_1",
            "address_line_2",
            "password_hash",
            "internal_hr_notes",
            "allergy_notes",
            "medical_condition_notes",
            "medication_notes",
            "work_restriction_notes",
            "last_medical_check_date",
            "medical_clearance_status",
        }
        snapshot_keys = {"baseline_snapshot_json", "before_snapshot_json", "after_snapshot_json", "conflict_check_json"}
        if isinstance(value, dict):
            sanitized: dict[str, Any] = {}
            for key, item in value.items():
                key_text = str(key)
                if key_text in sensitive_keys:
                    sanitized[key_text] = "[REDACTED]"
                elif key_text in snapshot_keys:
                    sanitized[key_text] = "[SNAPSHOT_REDACTED]"
                else:
                    sanitized[key_text] = self._audit_safe(item)
            return sanitized
        if isinstance(value, list):
            return [self._audit_safe(item) for item in value[:50]]
        if isinstance(value, EmployeeActor):
            return {
                "user_id": value.user_id,
                "role": value.role,
                "tenant_id": value.tenant_id,
                "permissions": sorted(value.permissions),
            }
        if isinstance(value, (set, frozenset, tuple)):
            return [self._audit_safe(item) for item in list(value)[:50]]
        if isinstance(value, (date, datetime)):
            return value.isoformat()
        return value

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
        readiness = EmployeeReadinessService(
            self.conn,
            permission_checker=self.permission_checker,
        ).evaluate(actor, employee_id)
        checks = readiness["sections"]
        labels = {
            "personal": "Lengkapi identitas, telepon, alamat, dan kontak darurat.",
            "employment": "Lengkapi status, tanggal masuk, departemen, dan jabatan.",
            "education_experience": "Tambahkan minimal satu riwayat pendidikan.",
            "payroll_finance": "Tentukan rekening payroll utama.",
            "legal_compliance": "Tambahkan minimal satu data legal/compliance.",
            "additional_information": "Lengkapi Add On dan unggah minimal satu dokumen employee.",
        }
        return {
            "employee": {"employee_number": data["employee_number"], "full_name": data["full_name"], "employment_status": data["employment_status"]},
            "completeness": {
                key: readiness["completeness"][key]
                for key in ("percent", "done", "total")
            },
            "tabs": {key: {"complete": value, "label": "Complete" if value else "Incomplete"} for key, value in checks.items()},
            "missing_required": [{"section": key, "action": labels[key]} for key, value in checks.items() if not value],
            "activation_readiness": {
                "ready": readiness["ready_for_activation"],
                "critical_fields_complete": readiness["critical_fields_complete"],
                "blocker_count": len(readiness["blockers"]),
            },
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
            "activation_readiness": EmployeeReadinessService(
                self.conn,
                permission_checker=self.permission_checker,
            ).evaluate(actor, employee_id),
            "completion": {
                "has_employment": bool(employment),
                "has_contract": bool(contracts),
            },
        }

    def update_employment(
        self,
        actor: Any,
        employee_id: int,
        payload: dict,
        *,
        allow_lifecycle_transition: bool = False,
    ) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=tenant_id)
        clean = validate_employment(payload)
        before = self._employment_row(employee_id)
        before_status = str((before or {}).get("employment_status") or "").strip().lower()
        after_status = str(clean.employment_status or "").strip().lower()
        if not allow_lifecycle_transition and after_status in EMPLOYEE_ACTIVATION_STATUSES:
            if before_status in {"", "draft"}:
                raise EmployeeValidationError(
                    "Aktivasi Employee wajib melalui aksi Aktifkan Employee setelah readiness diperiksa.",
                    details={
                        "field": "employment_status",
                        "before_status": before_status or None,
                        "after_status": after_status,
                        "required_flow": "employee_activation",
                    },
                )
        if not allow_lifecycle_transition and before_status in EMPLOYEE_ACTIVATION_STATUSES and after_status == "draft":
            raise EmployeeValidationError(
                "Employee operasional tidak dapat dikembalikan menjadi Draft melalui editor Employment.",
                details={
                    "field": "employment_status",
                    "before_status": before_status,
                    "after_status": after_status,
                    "required_flow": "employee_movement",
                },
            )
        if not allow_lifecycle_transition and before_status != after_status:
            protected_transition = before_status in EMPLOYMENT_EXIT_STATUSES or after_status in EMPLOYMENT_EXIT_STATUSES
            if protected_transition:
                raise EmployeeValidationError(
                    "Perubahan status keluar kerja wajib melalui Movement & Status. Aktivasi kembali wajib melalui Rehire.",
                    details={
                        "field": "employment_status",
                        "before_status": before_status or None,
                        "after_status": after_status,
                        "required_flow": "employee_movement_or_rehire",
                    },
                )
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
                manager_employee_id, work_location_id,
                department_id, organization_unit_id, position_id, job_level_id,
                grade_id, reports_to_position_id,
                migration_source, created_at, created_by_user_id,
                updated_at, updated_by_user_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'service', CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?)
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
                department_id = excluded.department_id,
                organization_unit_id = excluded.organization_unit_id,
                position_id = excluded.position_id,
                job_level_id = excluded.job_level_id,
                grade_id = excluded.grade_id,
                reports_to_position_id = excluded.reports_to_position_id,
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
                clean.department_id,
                clean.organization_unit_id,
                clean.position_id,
                clean.job_level_id,
                clean.grade_id,
                clean.reports_to_position_id,
                actor_user.user_id,
                actor_user.user_id,
            ),
        )
        if clean.position_id is not None:
            from services.position_sync import sync_employee_position

            sync_employee_position(
                self.conn,
                employee_id=employee_id,
                position_id=int(clean.position_id),
                tenant_id=tenant_id,
                source="employee_employment",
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

    def validate_lifecycle_transition(self, before_status: object, after_status: object) -> None:
        before = str(before_status or "").strip().lower()
        after = str(after_status or "").strip().lower()
        if before == "blacklisted" and after != "inactive":
            raise EmployeeValidationError(
                "Blacklist hanya dapat dibuka menjadi inactive melalui Movement review; aktivasi wajib melalui Rehire terpisah.",
                details={
                    "field": "employment_status",
                    "before_status": before,
                    "after_status": after,
                    "required_flow": "blacklist_review_then_rehire",
                },
            )
        if before in EMPLOYMENT_REHIRE_STATUSES and after in EMPLOYMENT_ACTIVE_STATUSES:
            raise EmployeeValidationError(
                "Employee yang sudah keluar tidak dapat diaktifkan melalui Movement. Gunakan Rehire.",
                details={
                    "field": "employment_status",
                    "before_status": before,
                    "after_status": after,
                    "required_flow": "rehire",
                },
            )

    def apply_status_lifecycle(
        self,
        actor: Any,
        employee_id: int,
        *,
        before_status: object,
        after_status: object,
        effective_date: str,
        reason: str | None = None,
    ) -> dict | None:
        tenant_id = self._employee_tenant_id(employee_id)
        self.permission_checker.assert_can_manage(actor, employee_tenant_id=tenant_id)
        before = str(before_status or "").strip().lower()
        after = str(after_status or "").strip().lower()
        self.validate_lifecycle_transition(before, after)
        if before == after:
            return None

        employee = self.conn.execute(
            """
            SELECT COALESCE(NULLIF(ee.work_email,''),e.email) AS email,
                   COALESCE(ee.tenant_id,e.tenant_id) AS tenant_id
            FROM employees e
            LEFT JOIN employee_employments ee
              ON ee.employee_id=e.id AND ee.deleted_at IS NULL
            WHERE e.id=? AND e.deleted_at IS NULL
            LIMIT 1
            """,
            (employee_id,),
        ).fetchone()
        email = str(employee["email"] or "").strip() if employee else ""

        # Blacklist release is deliberately limited to restoring rehire
        # eligibility. Root employee, account, and assignment stay inactive;
        # only the separate Rehire workflow may activate them again.
        if before == "blacklisted" and after == "inactive":
            period_count = 0
            if self._table_exists("employee_employment_periods"):
                period_update = self.conn.execute(
                    """
                    UPDATE employee_employment_periods
                    SET eligible_for_rehire = 1,
                        rehire_notes = COALESCE(NULLIF(?, ''), rehire_notes),
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = (
                        SELECT id FROM employee_employment_periods
                        WHERE employee_id = ? AND deleted_at IS NULL
                        ORDER BY period_number DESC, id DESC LIMIT 1
                    )
                    """,
                    (reason, employee_id),
                )
                period_count = int(period_update.rowcount or 0)
            return {
                "status": "blacklist_released_to_inactive",
                "employee_active": False,
                "account_reactivated": False,
                "assignment_reactivated": False,
                "employment_periods_rehire_enabled": period_count,
                "next_required_flow": "REHIRE",
            }

        if after not in EMPLOYMENT_EXIT_STATUSES:
            return None

        employee_update = self.conn.execute(
            "UPDATE employees SET is_active = 0, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (employee_id,),
        )
        eligible_for_rehire = 0 if after == "blacklisted" else 1
        period_count = 0
        if self._table_exists("employee_employment_periods"):
            period_update = self.conn.execute(
                """
                UPDATE employee_employment_periods
                SET eligible_for_rehire = ?,
                    status = CASE WHEN status = 'ACTIVE' THEN 'ENDED' ELSE status END,
                    end_date = CASE WHEN status = 'ACTIVE' THEN COALESCE(end_date, ?) ELSE end_date END,
                    exit_type = CASE WHEN status = 'ACTIVE' THEN upper(?) ELSE exit_type END,
                    exit_reason = CASE
                        WHEN status = 'ACTIVE' THEN COALESCE(NULLIF(?, ''), NULLIF(exit_reason, ''), upper(?))
                        ELSE exit_reason
                    END,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = (
                    SELECT id FROM employee_employment_periods
                    WHERE employee_id = ? AND deleted_at IS NULL
                    ORDER BY period_number DESC, id DESC LIMIT 1
                )
                """,
                (eligible_for_rehire, effective_date, after, reason, after, employee_id),
            )
            period_count = int(period_update.rowcount or 0)

        assignment_count = 0
        if self._table_exists("assignments"):
            assignment_columns = self._table_columns("assignments")
            predicates: list[str] = []
            params: list[object] = [effective_date]
            if "employee_id" in assignment_columns:
                predicates.append("employee_id = ?")
                params.append(employee_id)
            if "employee_user_id" in assignment_columns and email:
                predicates.append("employee_user_id IN (SELECT id FROM users WHERE lower(email) = lower(?))")
                params.append(email)
            if predicates:
                assignment_update = self.conn.execute(
                    f"""
                    UPDATE assignments
                    SET status = 'ENDED', end_date = COALESCE(end_date, ?), updated_at = CURRENT_TIMESTAMP
                    WHERE ({' OR '.join(predicates)})
                      AND upper(COALESCE(status, 'ACTIVE')) = 'ACTIVE'
                    """,
                    tuple(params),
                )
                assignment_count = int(assignment_update.rowcount or 0)

        account_count = 0
        if email and self._table_exists("users"):
            if tenant_id is None:
                account_update = self.conn.execute(
                    "UPDATE users SET is_active = 0, updated_at = CURRENT_TIMESTAMP WHERE lower(email) = lower(?) AND role = 'employee'",
                    (email,),
                )
            else:
                account_update = self.conn.execute(
                    """
                    UPDATE users SET is_active = 0, updated_at = CURRENT_TIMESTAMP
                    WHERE lower(email) = lower(?) AND role = 'employee' AND tenant_id = ?
                    """,
                    (email, int(tenant_id)),
                )
            account_count = int(account_update.rowcount or 0)

        return {
            "status": after,
            "employee_deactivated": int(employee_update.rowcount or 0),
            "employment_periods_closed": period_count,
            "assignments_ended": assignment_count,
            "accounts_deactivated": account_count,
            "eligible_for_rehire": bool(eligible_for_rehire),
        }

    def apply_exit_status(
        self,
        actor: Any,
        employee_id: int,
        *,
        exit_status: str,
        effective_date: str,
        reason: str,
        change_type: str = "employment_exit",
    ) -> dict:
        """Apply one canonical exit transition inside the caller transaction."""
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_manage(
            actor,
            employee_tenant_id=tenant_id,
        )
        after_status = str(exit_status or "").strip().lower()
        if after_status not in EMPLOYMENT_EXIT_STATUSES:
            raise EmployeeValidationError(
                "Status keluar Employee tidak valid.",
                details={"field": "exit_status", "after_status": after_status},
            )
        try:
            date.fromisoformat(str(effective_date or "").strip())
        except ValueError as exc:
            raise EmployeeValidationError(
                "Tanggal efektif keluar tidak valid.",
                details={"field": "effective_date"},
            ) from exc
        reason_text = str(reason or "").strip()
        if not reason_text:
            raise EmployeeValidationError(
                "Alasan keluar Employee wajib diisi.",
                details={"field": "reason"},
            )
        before = self._employment_row(employee_id) or {}
        before_status = str(before.get("employment_status") or "").strip().lower()
        if before_status == after_status:
            raise EmployeeValidationError(
                f"Employee sudah berstatus {after_status}.",
                details={"employee_id": employee_id, "employment_status": after_status},
            )
        self.validate_lifecycle_transition(before_status, after_status)
        now = datetime.now().isoformat(timespec="seconds")
        if before:
            self.conn.execute(
                """
                UPDATE employee_employments
                SET employment_status=?, last_working_date=?, exit_reason=?,
                    updated_at=?, updated_by_user_id=?
                WHERE employee_id=? AND deleted_at IS NULL
                """,
                (
                    after_status,
                    str(effective_date).strip(),
                    reason_text,
                    now,
                    actor_user.user_id,
                    employee_id,
                ),
            )
        else:
            employee = self.conn.execute(
                "SELECT employee_number,nik,email FROM employees WHERE id=?",
                (employee_id,),
            ).fetchone()
            self.conn.execute(
                """
                INSERT INTO employee_employments (
                    employee_id,tenant_id,employee_number,employment_status,
                    last_working_date,exit_reason,work_email,migration_source,
                    created_at,created_by_user_id,updated_at,updated_by_user_id
                ) VALUES (?,?,?,?,?,?,?,'employee_lifecycle_service',?,?,?,?)
                """,
                (
                    employee_id,
                    tenant_id,
                    (employee["employee_number"] or employee["nik"] or f"EMP-{employee_id}") if employee else f"EMP-{employee_id}",
                    after_status,
                    str(effective_date).strip(),
                    reason_text,
                    employee["email"] if employee else None,
                    now,
                    actor_user.user_id,
                    now,
                    actor_user.user_id,
                ),
            )
        effects = self.apply_status_lifecycle(
            actor_user,
            employee_id,
            before_status=before_status,
            after_status=after_status,
            effective_date=str(effective_date).strip(),
            reason=reason_text,
        ) or {}
        after = self._employment_row(employee_id) or {}
        self._write_history(
            actor_user,
            employee_id,
            int(after["id"]) if after.get("id") is not None else None,
            change_type,
            before or None,
            after,
        )
        self._emit_audit(
            actor_user,
            "employee_employment_exit",
            employee_id,
            before or None,
            {"employment": after, "effects": effects},
        )
        return {"employment": after, "effects": effects}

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


class MovementService(_BaseEmployeeService):
    def _actor_for_movement(self, actor: Any, *, employee_tenant_id: int | None, permission_keys: set[str] | None = None) -> EmployeeActor:
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=employee_tenant_id)
        if permission_keys and not actor_user.has_any(permission_keys):
            raise EmployeeServiceForbidden("Role tidak memiliki permission untuk memproses employee movement.")
        return actor_user

    def _request_row(self, request_id: int) -> dict:
        row = self.conn.execute(
            """
            SELECT * FROM employee_movement_requests
            WHERE id = ? AND deleted_at IS NULL
            """,
            (request_id,),
        ).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Movement request tidak ditemukan.", details={"movement_request_id": request_id})
        return dict(row)

    def _request_items(self, request_id: int) -> list[dict]:
        return [
            dict(row)
            for row in self.conn.execute(
                """
                SELECT * FROM employee_movement_request_items
                WHERE movement_request_id = ? AND deleted_at IS NULL
                ORDER BY id ASC
                """,
                (request_id,),
            ).fetchall()
        ]

    def _employment_snapshot(self, employee_id: int) -> dict:
        row = self.conn.execute(
            """
            SELECT * FROM employee_employments
            WHERE employee_id = ? AND deleted_at IS NULL
            LIMIT 1
            """,
            (employee_id,),
        ).fetchone()
        return dict(row) if row else {}

    def _contract_snapshot(self, employee_id: int) -> dict:
        row = self.conn.execute(
            """
            SELECT * FROM employee_contracts
            WHERE employee_id = ? AND deleted_at IS NULL AND is_active = 1
            ORDER BY id DESC
            LIMIT 1
            """,
            (employee_id,),
        ).fetchone()
        if not row:
            return {}
        contract = dict(row)
        return {
            "contract_number": contract.get("contract_number"),
            "contract_type": contract.get("contract_type"),
            "contract_status": contract.get("contract_status"),
            "contract_start_date": contract.get("start_date"),
            "contract_end_date": contract.get("end_date"),
            "contract_notes": contract.get("notes"),
        }

    def _normalize_movement_type(self, value: object) -> str:
        movement_type = str(value or "").strip().upper()
        if movement_type not in MOVEMENT_TYPES:
            raise EmployeeValidationError("Movement type tidak valid.", details={"field": "movement_type", "allowed": sorted(MOVEMENT_TYPES)})
        return movement_type

    def _normalize_status(self, value: object) -> str:
        status = str(value or "").strip().upper()
        if status not in MOVEMENT_STATUSES:
            raise EmployeeValidationError("Movement status tidak valid.", details={"field": "request_status", "allowed": sorted(MOVEMENT_STATUSES)})
        return status

    def _normalize_effective_date(self, value: object) -> str:
        text = str(value or "").strip()
        try:
            date.fromisoformat(text)
        except ValueError as exc:
            raise EmployeeValidationError("Effective date tidak valid.", details={"field": "effective_date"}) from exc
        return text

    def _today(self) -> str:
        return date.today().isoformat()

    def _json_dump(self, value: dict | list | None) -> str | None:
        if value is None:
            return None
        return json.dumps(value, sort_keys=True)

    def _json_load(self, value: str | None) -> dict | list:
        if not value:
            return {}
        try:
            loaded = json.loads(value)
        except json.JSONDecodeError:
            return {}
        return loaded if isinstance(loaded, (dict, list)) else {}

    def _generate_movement_number(self, tenant_id: int | None, employee_id: int) -> str:
        prefix = datetime.now().strftime("MOV-%Y%m%d")
        scope = int(tenant_id or 0)
        total = int(
            self.conn.execute(
                """
                SELECT COUNT(*) FROM employee_movement_requests
                WHERE COALESCE(tenant_id, 0) = ?
                  AND movement_number LIKE ?
                """,
                (scope, f"{prefix}%"),
            ).fetchone()[0]
            or 0
        )
        return f"{prefix}-{employee_id}-{total + 1:04d}"

    def _coerce_item_value(self, value: object) -> str | None:
        if value is None:
            return None
        if isinstance(value, (dict, list)):
            return json.dumps(value, sort_keys=True)
        return str(value)

    def _movement_ref_lookup(self, field_name: str, raw_id: object, tenant_id: int | None) -> dict | None:
        if raw_id in (None, "") or field_name not in MOVEMENT_ORG_REF_MAP:
            return None
        try:
            ref_id = int(raw_id)
        except (TypeError, ValueError) as exc:
            raise EmployeeValidationError("Referensi organization structure tidak valid.", details={"field": field_name}) from exc
        table, name_column, code_column = MOVEMENT_ORG_REF_MAP[field_name]
        tenant_sql = ""
        params: list[object] = [ref_id]
        if tenant_id is not None:
            tenant_sql = " AND COALESCE(tenant_id, ?) = ?"
            params.extend([tenant_id, tenant_id])
        row = self.conn.execute(
            f"""
            SELECT id, tenant_id, {name_column} AS display_name, {code_column} AS display_code,
                   status, updated_at, deleted_at
            FROM {table}
            WHERE id = ? AND deleted_at IS NULL{tenant_sql}
            LIMIT 1
            """,
            tuple(params),
        ).fetchone()
        if not row:
            raise EmployeeValidationError("Referensi organization structure tidak ditemukan.", details={"field": field_name, "ref_id": ref_id})
        ref = dict(row)
        if str(ref.get("status") or "ACTIVE").upper() != "ACTIVE":
            raise EmployeeValidationError("Referensi organization structure tidak aktif.", details={"field": field_name, "ref_id": ref_id})
        return {
            "field_name": field_name,
            "ref_table": table,
            "ref_id": ref_id,
            "display": f"{ref.get('display_code') or '-'} - {ref.get('display_name') or '-'}",
            "updated_at": ref.get("updated_at"),
            "status": ref.get("status") or "ACTIVE",
        }

    def _normalize_movement_ref_item(self, item: dict, current: dict, tenant_id: int | None) -> dict:
        field_name = item["field_name"]
        if field_name not in MOVEMENT_ORG_REF_FIELDS:
            return item
        before_ref = self._movement_ref_lookup(field_name, item.get("before_value"), tenant_id) if item.get("before_value") not in (None, "") else None
        after_ref = self._movement_ref_lookup(field_name, item.get("after_value"), tenant_id)
        item["value_type"] = "integer"
        item["after_value"] = str(after_ref["ref_id"])
        item["after_display"] = after_ref["display"]
        item["after_ref_table"] = item.get("after_ref_table") or after_ref["ref_table"]
        item["after_ref_id"] = item.get("after_ref_id") or after_ref["ref_id"]
        if before_ref:
            item["before_display"] = before_ref["display"]
            item["before_ref_table"] = item.get("before_ref_table") or before_ref["ref_table"]
            item["before_ref_id"] = item.get("before_ref_id") or before_ref["ref_id"]
        return item

    def _movement_structure_guard(self, items: list[dict]) -> dict:
        refs = {}
        for item in items:
            if item["field_name"] not in MOVEMENT_ORG_REF_FIELDS or not item.get("after_ref_table") or not item.get("after_ref_id"):
                continue
            refs[item["field_name"]] = {
                "ref_table": item.get("after_ref_table"),
                "ref_id": int(item.get("after_ref_id")),
                "updated_at": self._current_ref_updated_at(str(item.get("after_ref_table")), int(item.get("after_ref_id"))),
                "after_display": item.get("after_display"),
            }
        return {"structure_refs": refs}

    def _current_ref_updated_at(self, table: str, ref_id: int) -> str | None:
        if table not in {"departments", "positions", "job_levels", "grades"}:
            return None
        row = self.conn.execute(f"SELECT updated_at FROM {table} WHERE id = ? AND deleted_at IS NULL LIMIT 1", (ref_id,)).fetchone()
        return row["updated_at"] if row else None

    def _current_ref_display_name(self, table: str, ref_id: object) -> str | None:
        if table not in {"departments", "positions", "job_levels", "grades"} or ref_id in (None, ""):
            return None
        name_column = "grade_name" if table == "grades" else "name"
        row = self.conn.execute(f"SELECT {name_column} AS display_name FROM {table} WHERE id = ? AND deleted_at IS NULL LIMIT 1", (int(ref_id),)).fetchone()
        return row["display_name"] if row else None

    def _normalize_items(self, payload_items: list[dict], current: dict, tenant_id: int | None = None) -> list[dict]:
        if not payload_items:
            raise EmployeeValidationError("Movement item wajib diisi.", details={"field": "items"})
        normalized: list[dict] = []
        seen: set[str] = set()
        for raw in payload_items:
            field_name = str(raw.get("field_name") or "").strip()
            if not field_name:
                raise EmployeeValidationError("Field movement wajib diisi.", details={"field": "field_name"})
            if field_name in seen:
                raise EmployeeValidationError("Field movement duplikat.", details={"field": field_name})
            seen.add(field_name)
            if field_name not in MOVEMENT_EMPLOYMENT_FIELDS | MOVEMENT_CONTRACT_FIELDS:
                raise EmployeeValidationError("Field movement belum didukung backend Phase 3.", details={"field": field_name})
            value_type = str(raw.get("value_type") or "text").strip().lower()
            if value_type not in {"text", "integer", "decimal", "date", "boolean", "json"}:
                raise EmployeeValidationError("Value type movement tidak valid.", details={"field": "value_type"})
            before_value = raw.get("before_value")
            if before_value is None and field_name in current:
                before_value = current.get(field_name)
            item = {
                "field_name": field_name,
                "before_value": self._coerce_item_value(before_value),
                "before_display": raw.get("before_display") or self._coerce_item_value(before_value),
                "before_ref_table": raw.get("before_ref_table"),
                "before_ref_id": raw.get("before_ref_id"),
                "after_value": self._coerce_item_value(raw.get("after_value")),
                "after_display": raw.get("after_display") or self._coerce_item_value(raw.get("after_value")),
                "after_ref_table": raw.get("after_ref_table"),
                "after_ref_id": raw.get("after_ref_id"),
                "value_type": value_type,
            }
            normalized.append(self._normalize_movement_ref_item(item, current, tenant_id))
        return normalized

    def _validate_semantic_contract(self, movement_type: str, items: list[dict], *, stage: str) -> None:
        allowed_fields = MOVEMENT_SEMANTIC_FIELDS.get(movement_type)
        if allowed_fields is None:
            raise EmployeeValidationError(
                "Movement type belum mempunyai semantic contract.",
                details={"movement_type": movement_type, "stage": stage},
            )
        item_fields = {str(item.get("field_name") or "").strip() for item in items}
        invalid_fields = sorted(item_fields - allowed_fields)
        if invalid_fields:
            raise EmployeeValidationError(
                f"Field {', '.join(invalid_fields)} tidak diperbolehkan untuk {movement_type}.",
                details={
                    "field": invalid_fields[0],
                    "invalid_fields": invalid_fields,
                    "allowed_fields": sorted(allowed_fields),
                    "movement_type": movement_type,
                    "stage": stage,
                },
            )
        required_fields = MOVEMENT_REQUIRED_FIELDS.get(movement_type, set())
        missing_fields = sorted(required_fields - item_fields)
        if missing_fields:
            raise EmployeeValidationError(
                f"Field wajib untuk {movement_type} belum lengkap: {', '.join(missing_fields)}.",
                details={
                    "field": missing_fields[0],
                    "missing_fields": missing_fields,
                    "movement_type": movement_type,
                    "stage": stage,
                },
            )
        empty_fields = sorted(
            str(item.get("field_name"))
            for item in items
            if item.get("after_value") in (None, "")
        )
        if empty_fields:
            raise EmployeeValidationError(
                f"After Value wajib diisi untuk: {', '.join(empty_fields)}.",
                details={"field": empty_fields[0], "empty_fields": empty_fields, "movement_type": movement_type, "stage": stage},
            )
        if movement_type == "EMPLOYMENT_STATUS_CHANGE":
            status_item = next(item for item in items if item.get("field_name") == "employment_status")
            validate_employment({"employment_status": status_item.get("after_value")})
        if movement_type == "CONTRACT_EXTENSION":
            values = {item["field_name"]: item.get("after_value") for item in items}
            validate_contract(
                {
                    "contract_number": values.get("contract_number"),
                    "contract_type": values.get("contract_type"),
                    "contract_status": values.get("contract_status") or "active",
                    "start_date": values.get("contract_start_date"),
                    "end_date": values.get("contract_end_date"),
                    "notes": values.get("contract_notes"),
                    "is_active": True,
                }
            )

    def _insert_items(self, actor_user: EmployeeActor, request_id: int, items: list[dict]) -> None:
        for item in items:
            self.conn.execute(
                """
                INSERT INTO employee_movement_request_items (
                    movement_request_id, field_name, before_value, before_display,
                    before_ref_table, before_ref_id, after_value, after_display,
                    after_ref_table, after_ref_id, value_type, created_at,
                    created_by_user_id, updated_at, updated_by_user_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?)
                """,
                (
                    request_id,
                    item["field_name"],
                    item["before_value"],
                    item["before_display"],
                    item["before_ref_table"],
                    item["before_ref_id"],
                    item["after_value"],
                    item["after_display"],
                    item["after_ref_table"],
                    item["after_ref_id"],
                    item["value_type"],
                    actor_user.user_id,
                    actor_user.user_id,
                ),
            )

    def _assert_no_open_field_conflict(self, employee_id: int, effective_date: str, items: list[dict], exclude_request_id: int | None = None) -> None:
        fields = sorted({item["field_name"] for item in items})
        if not fields:
            return
        params: list[object] = [employee_id, effective_date, *fields]
        exclude_sql = ""
        if exclude_request_id is not None:
            exclude_sql = "AND r.id != ?"
            params.append(exclude_request_id)
        row = self.conn.execute(
            f"""
            SELECT r.id, r.movement_number, i.field_name
            FROM employee_movement_requests r
            JOIN employee_movement_request_items i ON i.movement_request_id = r.id AND i.deleted_at IS NULL
            WHERE r.employee_id = ?
              AND r.effective_date = ?
              AND r.deleted_at IS NULL
              AND r.movement_type != 'REHIRE'
              AND r.request_status IN ('DRAFT', 'PENDING_APPROVAL', 'APPROVED', 'SCHEDULED', 'FAILED')
              AND i.field_name IN ({','.join('?' for _ in fields)})
              {exclude_sql}
            ORDER BY r.id ASC
            LIMIT 1
            """,
            tuple(params),
        ).fetchone()
        if row:
            raise EmployeeValidationError(
                "Movement conflict: sudah ada request terbuka untuk field dan effective date yang sama.",
                details={"movement_request_id": int(row["id"]), "movement_number": row["movement_number"], "field": row["field_name"]},
            )

    def _prepare_request(self, actor: Any, payload: dict) -> dict:
        employee_id = int(payload.get("employee_id") or 0)
        if employee_id <= 0:
            raise EmployeeValidationError("Employee wajib dipilih.", details={"field": "employee_id"})
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self._actor_for_movement(actor, employee_tenant_id=tenant_id, permission_keys=MOVEMENT_REQUEST_PERMISSIONS)
        movement_type = self._normalize_movement_type(payload.get("movement_type"))
        effective_date = self._normalize_effective_date(payload.get("effective_date"))
        reason = str(payload.get("reason") or "").strip()
        if not reason:
            raise EmployeeValidationError("Reason movement wajib diisi.", details={"field": "reason"})
        current = self._employment_snapshot(employee_id)
        current_for_items = {**current, **self._contract_snapshot(employee_id)}
        items = self._normalize_items(payload.get("items") or [], current_for_items, tenant_id)
        self._validate_semantic_contract(movement_type, items, stage="create")
        self._assert_no_open_field_conflict(employee_id, effective_date, items)
        after_snapshot = {item["field_name"]: item["after_value"] for item in items}
        before_snapshot = {item["field_name"]: item["before_value"] for item in items}
        assignment_payload = self._movement_assignment_payload(payload, employee_id, movement_type)
        if assignment_payload:
            after_snapshot["assignment_payload"] = assignment_payload
        conflict_check = {
            **before_snapshot,
            **self._movement_structure_guard(items),
            **self._assignment_conflict_payload(employee_id, assignment_payload),
        }
        return {
            "actor_user": actor_user,
            "tenant_id": tenant_id,
            "employee_id": employee_id,
            "movement_type": movement_type,
            "effective_date": effective_date,
            "reason": reason,
            "notes": payload.get("notes"),
            "supporting_document_id": payload.get("supporting_document_id"),
            "current_snapshot": current_for_items,
            "items": items,
            "before_snapshot": before_snapshot,
            "after_snapshot": after_snapshot,
            "conflict_check": conflict_check,
        }

    def preview_request(self, actor: Any, payload: dict) -> dict:
        """Validate and normalize a Movement Draft without writing any row."""
        prepared = self._prepare_request(actor, payload)
        return {
            "tenant_id": prepared["tenant_id"],
            "employee_id": prepared["employee_id"],
            "movement_type": prepared["movement_type"],
            "effective_date": prepared["effective_date"],
            "reason": prepared["reason"],
            "notes": prepared["notes"],
            "supporting_document_id": prepared["supporting_document_id"],
            "items": prepared["items"],
            "before_snapshot": prepared["before_snapshot"],
            "after_snapshot": prepared["after_snapshot"],
            "conflict_check": prepared["conflict_check"],
        }

    def create_request(
        self,
        actor: Any,
        payload: dict,
        *,
        source: str = "employee_movement_service",
    ) -> dict:
        prepared = self._prepare_request(actor, payload)
        actor_user = prepared["actor_user"]
        tenant_id = prepared["tenant_id"]
        employee_id = prepared["employee_id"]
        movement_type = prepared["movement_type"]
        effective_date = prepared["effective_date"]
        reason = prepared["reason"]
        items = prepared["items"]
        before_snapshot = prepared["before_snapshot"]
        after_snapshot = prepared["after_snapshot"]
        conflict_check = prepared["conflict_check"]
        current_for_items = prepared["current_snapshot"]
        movement_number = str(payload.get("movement_number") or "").strip() or self._generate_movement_number(tenant_id, employee_id)
        cur = self.conn.execute(
            """
            INSERT INTO employee_movement_requests (
                tenant_id, employee_id, movement_number, movement_type,
                request_status, requested_by_user_id, requested_at,
                effective_date, reason, notes, supporting_document_id,
                baseline_snapshot_json, before_snapshot_json, after_snapshot_json,
                conflict_check_json, source, created_at, created_by_user_id,
                updated_at, updated_by_user_id
            ) VALUES (?, ?, ?, ?, 'DRAFT', NULL, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?)
            """,
            (
                tenant_id,
                employee_id,
                movement_number,
                movement_type,
                effective_date,
                reason,
                prepared["notes"],
                prepared["supporting_document_id"],
                self._json_dump(current_for_items),
                self._json_dump(before_snapshot),
                self._json_dump(after_snapshot),
                self._json_dump(conflict_check),
                str(source or "employee_movement_service")[:100],
                actor_user.user_id,
                actor_user.user_id,
            ),
        )
        request_id = int(cur.lastrowid)
        self._insert_items(actor_user, request_id, items)
        row = self.get_request(actor, request_id)
        self._emit_audit(actor_user, "employee_movement_create", employee_id, None, row)
        return row

    def get_request(self, actor: Any, request_id: int) -> dict:
        row = self._request_row(request_id)
        self.permission_checker.assert_can_view(actor, employee_tenant_id=row.get("tenant_id"))
        row["items"] = self._request_items(request_id)
        return row

    def list_requests(self, actor: Any, filters: dict | None = None) -> dict:
        filters = filters or {}
        actor_user = self.permission_checker.assert_can_view(actor, employee_tenant_id=None)
        clauses = ["r.deleted_at IS NULL"]
        params: list[object] = []
        if actor_user.role not in EMPLOYEE_GLOBAL_ROLES and actor_user.tenant_id is not None:
            clauses.append("r.tenant_id = ?")
            params.append(actor_user.tenant_id)
        if filters.get("employee_id"):
            clauses.append("r.employee_id = ?")
            params.append(int(filters["employee_id"]))
        if filters.get("status"):
            clauses.append("r.request_status = ?")
            params.append(self._normalize_status(filters["status"]))
        if filters.get("movement_type"):
            clauses.append("r.movement_type = ?")
            params.append(self._normalize_movement_type(filters["movement_type"]))
        if filters.get("effective_from"):
            try:
                date.fromisoformat(str(filters["effective_from"]))
            except ValueError as exc:
                raise EmployeeValidationError("Effective date filter tidak valid.", details={"field": "effective_from"}) from exc
            clauses.append("r.effective_date >= ?")
            params.append(str(filters["effective_from"]))
        if filters.get("effective_to"):
            try:
                date.fromisoformat(str(filters["effective_to"]))
            except ValueError as exc:
                raise EmployeeValidationError("Effective date filter tidak valid.", details={"field": "effective_to"}) from exc
            clauses.append("r.effective_date <= ?")
            params.append(str(filters["effective_to"]))
        if filters.get("department"):
            clauses.append("LOWER(COALESCE(ee.department_name, '')) LIKE ?")
            params.append(f"%{str(filters['department']).strip().lower()}%")
        if filters.get("site_id"):
            clauses.append("e.site_id = ?")
            params.append(int(filters["site_id"]))

        limit = max(1, min(int(filters.get("limit") or 50), 200))
        page = max(1, int(filters.get("page") or 1))
        offset = (page - 1) * limit
        sort_key = str(filters.get("sort") or "created_desc").strip().lower()
        sort_sql = {
            "created_asc": "r.created_at ASC, r.id ASC",
            "created_desc": "r.created_at DESC, r.id DESC",
            "effective_asc": "r.effective_date ASC, r.id ASC",
            "effective_desc": "r.effective_date DESC, r.id DESC",
            "status": "r.request_status ASC, r.created_at DESC, r.id DESC",
        }.get(sort_key, "r.created_at DESC, r.id DESC")
        where_sql = " AND ".join(clauses)
        total = int(
            self.conn.execute(
                f"""
                SELECT COUNT(*)
                FROM employee_movement_requests r
                LEFT JOIN employee_employments ee ON ee.employee_id = r.employee_id AND ee.deleted_at IS NULL
                LEFT JOIN employees e ON e.id = r.employee_id
                WHERE {where_sql}
                """,
                tuple(params),
            ).fetchone()[0]
            or 0
        )
        rows = [
            dict(row)
            for row in self.conn.execute(
                f"""
                SELECT r.*,
                       e.name AS employee_name,
                       e.employee_number AS employee_number,
                       ee.department_name AS current_department_name,
                       ee.position_name AS current_position_name
                FROM employee_movement_requests r
                LEFT JOIN employee_employments ee ON ee.employee_id = r.employee_id AND ee.deleted_at IS NULL
                LEFT JOIN employees e ON e.id = r.employee_id
                WHERE {where_sql}
                ORDER BY {sort_sql}
                LIMIT ? OFFSET ?
                """,
                tuple(params + [limit, offset]),
            ).fetchall()
        ]
        for row in rows:
            row["items"] = self._request_items(int(row["id"]))
        return {"items": rows, "pagination": {"page": page, "limit": limit, "total": total}}

    def update_draft(self, actor: Any, request_id: int, payload: dict) -> dict:
        row = self._request_row(request_id)
        actor_user = self._actor_for_movement(actor, employee_tenant_id=row.get("tenant_id"), permission_keys=MOVEMENT_REQUEST_PERMISSIONS)
        if row["request_status"] != "DRAFT":
            raise EmployeeValidationError("Hanya draft movement yang dapat diubah.", details={"request_status": row["request_status"]})
        before = self.get_request(actor_user, request_id)
        current = self._employment_snapshot(int(row["employee_id"]))
        movement_type = self._normalize_movement_type(payload.get("movement_type") or row["movement_type"])
        effective_date = self._normalize_effective_date(payload.get("effective_date") or row["effective_date"])
        reason = str(payload.get("reason") if payload.get("reason") is not None else row["reason"]).strip()
        if not reason:
            raise EmployeeValidationError("Reason movement wajib diisi.", details={"field": "reason"})
        current_for_items = {**current, **self._contract_snapshot(int(row["employee_id"]))}
        items = self._normalize_items(payload.get("items") or self._request_items(request_id), current_for_items, row.get("tenant_id"))
        self._validate_semantic_contract(movement_type, items, stage="update")
        self._assert_no_open_field_conflict(int(row["employee_id"]), effective_date, items, exclude_request_id=request_id)
        after_snapshot = {item["field_name"]: item["after_value"] for item in items}
        before_snapshot = {item["field_name"]: item["before_value"] for item in items}
        assignment_payload = self._movement_assignment_payload(payload, int(row["employee_id"]), movement_type)
        if assignment_payload:
            after_snapshot["assignment_payload"] = assignment_payload
        conflict_check = {
            **before_snapshot,
            **self._movement_structure_guard(items),
            **self._assignment_conflict_payload(int(row["employee_id"]), assignment_payload),
        }
        self.conn.execute(
            """
            UPDATE employee_movement_requests
            SET movement_type = ?,
                effective_date = ?,
                reason = ?,
                notes = ?,
                supporting_document_id = ?,
                baseline_snapshot_json = ?,
                before_snapshot_json = ?,
                after_snapshot_json = ?,
                conflict_check_json = ?,
                updated_at = CURRENT_TIMESTAMP,
                updated_by_user_id = ?
            WHERE id = ?
            """,
            (
                movement_type,
                effective_date,
                reason,
                payload.get("notes") if payload.get("notes") is not None else row.get("notes"),
                payload.get("supporting_document_id") if payload.get("supporting_document_id") is not None else row.get("supporting_document_id"),
                self._json_dump(current_for_items),
                self._json_dump(before_snapshot),
                self._json_dump(after_snapshot),
                self._json_dump(conflict_check),
                actor_user.user_id,
                request_id,
            ),
        )
        self.conn.execute("DELETE FROM employee_movement_request_items WHERE movement_request_id = ?", (request_id,))
        self._insert_items(actor_user, request_id, items)
        after = self.get_request(actor_user, request_id)
        self._emit_audit(actor_user, "employee_movement_update_draft", int(row["employee_id"]), before, after)
        return after

    def submit_request(self, actor: Any, request_id: int) -> dict:
        row = self._request_row(request_id)
        actor_user = self._actor_for_movement(actor, employee_tenant_id=row.get("tenant_id"), permission_keys=MOVEMENT_REQUEST_PERMISSIONS)
        if row["request_status"] != "DRAFT":
            raise EmployeeValidationError("Hanya draft movement yang dapat diajukan.", details={"request_status": row["request_status"]})
        items = self._request_items(request_id)
        self._validate_semantic_contract(str(row["movement_type"]), items, stage="submit")
        self._assert_no_open_field_conflict(int(row["employee_id"]), str(row["effective_date"]), items, exclude_request_id=request_id)
        before = dict(row)
        self.conn.execute(
            """
            UPDATE employee_movement_requests
            SET request_status = 'PENDING_APPROVAL',
                approval_revision = approval_revision + 1,
                requested_by_user_id = COALESCE(requested_by_user_id, ?),
                requested_at = COALESCE(requested_at, CURRENT_TIMESTAMP),
                approval_due_at = COALESCE(approval_due_at, datetime('now', '+24 hours')),
                updated_at = CURRENT_TIMESTAMP,
                updated_by_user_id = ?
            WHERE id = ?
            """,
            (actor_user.user_id, actor_user.user_id, request_id),
        )
        after = self.get_request(actor_user, request_id)
        self._notify_workflow_approvers(after, "Movement")
        self._emit_audit(actor_user, "employee_movement_submit", int(row["employee_id"]), before, after)
        return after

    def approve_request(self, actor: Any, request_id: int) -> dict:
        row = self._request_row(request_id)
        actor_user = self._actor_for_movement(actor, employee_tenant_id=row.get("tenant_id"), permission_keys=MOVEMENT_APPROVE_PERMISSIONS)
        if row["request_status"] != "PENDING_APPROVAL":
            raise EmployeeValidationError("Hanya pending movement yang dapat disetujui.", details={"request_status": row["request_status"]})
        if row.get("requested_by_user_id") is not None and actor_user.user_id == int(row["requested_by_user_id"]) and actor_user.role not in {"owner", "hr_superadmin"}:
            raise EmployeeServiceForbidden("Requester tidak boleh menyetujui movement sendiri.")
        next_status = "SCHEDULED" if str(row["effective_date"]) > self._today() else "APPROVED"
        before = dict(row)
        self.conn.execute(
            """
            UPDATE employee_movement_requests
            SET request_status = ?,
                approval_revision = approval_revision + 1,
                approved_by_user_id = ?,
                approved_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP,
                updated_by_user_id = ?
            WHERE id = ?
            """,
            (next_status, actor_user.user_id, actor_user.user_id, request_id),
        )
        after = self.get_request(actor_user, request_id)
        self._notify_workflow_requester(after, "Movement disetujui", "success")
        self._emit_audit(actor_user, "employee_movement_approve", int(row["employee_id"]), before, after)
        return after

    def reject_request(self, actor: Any, request_id: int, reason: str) -> dict:
        row = self._request_row(request_id)
        actor_user = self._actor_for_movement(actor, employee_tenant_id=row.get("tenant_id"), permission_keys=MOVEMENT_APPROVE_PERMISSIONS)
        if row["request_status"] != "PENDING_APPROVAL":
            raise EmployeeValidationError("Hanya pending movement yang dapat ditolak.", details={"request_status": row["request_status"]})
        reason = str(reason or "").strip()
        if not reason:
            raise EmployeeValidationError("Alasan rejection wajib diisi.", details={"field": "rejection_reason"})
        before = dict(row)
        self.conn.execute(
            """
            UPDATE employee_movement_requests
            SET request_status = 'REJECTED',
                approval_revision = approval_revision + 1,
                rejected_by_user_id = ?,
                rejected_at = CURRENT_TIMESTAMP,
                rejection_reason = ?,
                updated_at = CURRENT_TIMESTAMP,
                updated_by_user_id = ?
            WHERE id = ?
            """,
            (actor_user.user_id, reason, actor_user.user_id, request_id),
        )
        after = self.get_request(actor_user, request_id)
        self._notify_workflow_requester(after, "Movement ditolak", "warning")
        self._emit_audit(actor_user, "employee_movement_reject", int(row["employee_id"]), before, after)
        return after

    def cancel_request(self, actor: Any, request_id: int, reason: str) -> dict:
        row = self._request_row(request_id)
        actor_user = self._actor_for_movement(actor, employee_tenant_id=row.get("tenant_id"), permission_keys=MOVEMENT_CANCEL_PERMISSIONS)
        if row["request_status"] in {"APPLIED", "REJECTED", "CANCELLED"}:
            raise EmployeeValidationError("Movement sudah final dan tidak dapat dibatalkan.", details={"request_status": row["request_status"]})
        reason = str(reason or "").strip()
        if not reason:
            raise EmployeeValidationError("Alasan cancellation wajib diisi.", details={"field": "cancellation_reason"})
        before = dict(row)
        self.conn.execute(
            """
            UPDATE employee_movement_requests
            SET request_status = 'CANCELLED',
                cancelled_by_user_id = ?,
                cancelled_at = CURRENT_TIMESTAMP,
                cancellation_reason = ?,
                updated_at = CURRENT_TIMESTAMP,
                updated_by_user_id = ?
            WHERE id = ?
            """,
            (actor_user.user_id, reason, actor_user.user_id, request_id),
        )
        after = self.get_request(actor_user, request_id)
        self._notify_workflow_requester(after, "Movement dibatalkan", "warning")
        self._emit_audit(actor_user, "employee_movement_cancel", int(row["employee_id"]), before, after)
        return after

    def _merged_employment_payload(self, employee_id: int, items: list[dict]) -> dict:
        current = self._employment_snapshot(employee_id)
        payload = {field: current.get(field) for field in MOVEMENT_EMPLOYMENT_FIELDS if field in current}
        for item in items:
            field_name = item["field_name"]
            if field_name in MOVEMENT_CONTRACT_FIELDS:
                continue
            if field_name not in MOVEMENT_EMPLOYMENT_FIELDS:
                raise EmployeeValidationError("Field movement belum memiliki apply adapter.", details={"field": field_name})
            payload[field_name] = item["after_value"]
            if field_name in {"department_id", "organization_unit_id"}:
                payload["department_id"] = item["after_value"]
                payload["organization_unit_id"] = item["after_value"]
                payload["department_name"] = self._current_ref_display_name("departments", item["after_value"]) or payload.get("department_name")
            elif field_name == "position_id":
                payload["position_name"] = self._current_ref_display_name("positions", item["after_value"]) or payload.get("position_name")
            elif field_name == "job_level_id":
                payload["job_level_name"] = self._current_ref_display_name("job_levels", item["after_value"]) or payload.get("job_level_name")
        return payload

    def _contract_payload(self, items: list[dict]) -> dict | None:
        values = {item["field_name"]: item["after_value"] for item in items if item["field_name"] in MOVEMENT_CONTRACT_FIELDS}
        if not values:
            return None
        return {
            "contract_number": values.get("contract_number"),
            "contract_type": values.get("contract_type"),
            "contract_status": values.get("contract_status") or "active",
            "start_date": values.get("contract_start_date"),
            "end_date": values.get("contract_end_date"),
            "notes": values.get("contract_notes"),
            "is_active": True,
        }

    def _movement_assignment_payload(self, payload: dict, employee_id: int, movement_type: str) -> dict | None:
        raw = payload.get("assignment_payload") or payload.get("assignment")
        if raw in (None, "", {}):
            return None
        if not isinstance(raw, dict):
            raise EmployeeValidationError("Assignment payload movement tidak valid.", details={"field": "assignment_payload"})
        if movement_type not in MOVEMENT_ASSIGNMENT_TYPES:
            raise EmployeeValidationError(
                "Assignment payload hanya didukung untuk movement operasional.",
                details={"movement_type": movement_type, "field": "assignment_payload"},
            )
        assignment_payload = dict(raw)
        unsupported_fields = sorted(set(assignment_payload) - {"site_id"})
        if unsupported_fields:
            schedule_fields = {"shift_id", "default_shift_id", "work_mode", "default_work_mode", "work_mode_policy_id"}
            if not (set(unsupported_fields) & schedule_fields):
                raise EmployeeValidationError(
                    "Movement placement hanya menerima site_id; field Assignment lain dikelola domain terkait.",
                    details={"field": unsupported_fields[0], "unsupported_fields": unsupported_fields},
                )
        roster_owned_fields = {
            key for key in ("shift_id", "default_shift_id", "work_mode", "default_work_mode", "work_mode_policy_id")
            if assignment_payload.get(key) not in (None, "")
        }
        if roster_owned_fields:
            raise EmployeeValidationError(
                "Shift dan work mode tidak boleh diubah melalui Movement; gunakan Employee Roster.",
                details={
                    "field": sorted(roster_owned_fields)[0],
                    "forbidden_fields": sorted(roster_owned_fields),
                    "required_flow": "employee_roster",
                },
            )
        assignment_payload["employee_id"] = employee_id
        for key in ("shift_id", "default_shift_id", "work_mode", "default_work_mode", "work_mode_policy_id", "assignment_id"):
            assignment_payload.pop(key, None)
        for key in ("site_id",):
            if assignment_payload.get(key) not in (None, ""):
                try:
                    assignment_payload[key] = int(assignment_payload[key])
                except (TypeError, ValueError) as exc:
                    raise EmployeeValidationError("Assignment payload berisi id tidak valid.", details={"field": key}) from exc
        if not assignment_payload.get("site_id"):
            raise EmployeeValidationError("Assignment payload wajib memiliki site_id.", details={"field": "assignment_payload.site_id"})
        if assignment_payload.get("expected_updated_at") is None:
            current = self._current_assignment_snapshot(employee_id)
            if current:
                assignment_payload["expected_updated_at"] = current.get("updated_at")
        return assignment_payload

    def _current_assignment_snapshot(self, employee_id: int) -> dict | None:
        row = self.conn.execute(
            """
            SELECT id, employee_id, employee_user_id, site_id, client_id, branch_id,
                   job_title, start_date, end_date, status, updated_at
            FROM assignments
            WHERE employee_id = ?
              AND upper(COALESCE(status, 'ACTIVE')) = 'ACTIVE'
            ORDER BY date(COALESCE(start_date, '1900-01-01')) DESC, id DESC
            LIMIT 1
            """,
            (employee_id,),
        ).fetchone()
        return dict(row) if row else None

    def _assignment_conflict_payload(self, employee_id: int, assignment_payload: dict | None) -> dict:
        if not assignment_payload:
            return {}
        current = self._current_assignment_snapshot(employee_id)
        return {
            "assignment_before": current,
            "assignment_payload": {
                key: assignment_payload.get(key)
                for key in (
                    "assignment_id",
                    "site_id",
                    "job_title",
                    "start_date",
                    "end_date",
                    "status",
                    "work_mode_policy_id",
                    "default_work_mode",
                    "expected_updated_at",
                )
                if assignment_payload.get(key) not in (None, "")
            },
        }

    def _apply_assignment_payload(self, actor_user: EmployeeActor, row: dict, assignment_payload: dict | None) -> dict | None:
        if not assignment_payload:
            return None
        payload = dict(assignment_payload)
        payload.setdefault("employee_id", int(row["employee_id"]))
        payload["start_date"] = row["effective_date"]
        payload["status"] = "ACTIVE"
        payload.pop("assignment_id", None)
        payload.pop("expected_updated_at", None)
        employment = self._employment_snapshot(int(row["employee_id"]))
        payload.setdefault("job_title", employment.get("position_name"))
        from services.assignment import AssignmentService

        service = AssignmentService(self.conn, audit_hook=self.audit_hook)
        assignment = service.create_assignment(payload, actor=actor_user)
        employee_columns = self._table_columns("employees")
        updates: list[str] = []
        params: list[object] = []
        for column, value in (
            ("client_id", assignment.get("client_id")),
            ("site_id", assignment.get("site_id")),
            ("branch_id", assignment.get("branch_id") or assignment.get("site_id")),
        ):
            if column in employee_columns:
                updates.append(f"{column} = ?")
                params.append(value)
        if updates:
            params.append(int(row["employee_id"]))
            self.conn.execute(f"UPDATE employees SET {', '.join(updates)}, updated_at = CURRENT_TIMESTAMP WHERE id = ?", tuple(params))
        return assignment

    def _assert_not_stale(self, employee_id: int, items: list[dict]) -> None:
        current = self._employment_snapshot(employee_id)
        contract = self._contract_snapshot(employee_id)
        for item in items:
            field_name = item["field_name"]
            if field_name in MOVEMENT_CONTRACT_FIELDS:
                current_value = self._coerce_item_value(contract.get(field_name))
            else:
                current_value = self._coerce_item_value(current.get(field_name))
            if current_value != item.get("before_value"):
                raise EmployeeValidationError(
                    "Movement conflict: current employee state berubah sejak request dibuat.",
                    details={"field": field_name, "expected": item.get("before_value"), "actual": current_value},
                )

    def _assert_structure_refs_not_stale(self, row: dict, items: list[dict]) -> None:
        conflict_check = self._json_load(row.get("conflict_check_json"))
        structure_refs = conflict_check.get("structure_refs") if isinstance(conflict_check, dict) else {}
        for item in items:
            field_name = item["field_name"]
            if field_name not in MOVEMENT_ORG_REF_FIELDS:
                continue
            expected = structure_refs.get(field_name) if isinstance(structure_refs, dict) else None
            table = (expected or {}).get("ref_table") or item.get("after_ref_table")
            ref_id = (expected or {}).get("ref_id") or item.get("after_ref_id")
            if not table or not ref_id:
                continue
            if table not in {"departments", "positions", "job_levels", "grades"}:
                raise EmployeeValidationError("Movement conflict: referensi organization structure tidak valid.", details={"field": field_name, "ref_table": table})
            ref = self.conn.execute(
                f"SELECT id, status, updated_at, deleted_at FROM {table} WHERE id = ? LIMIT 1",
                (int(ref_id),),
            ).fetchone()
            if not ref or ref["deleted_at"]:
                raise EmployeeValidationError(
                    "Movement conflict: referensi organization structure sudah dihapus.",
                    details={"field": field_name, "ref_table": table, "ref_id": int(ref_id)},
                )
            if str(ref["status"] or "ACTIVE").upper() != "ACTIVE":
                raise EmployeeValidationError(
                    "Movement conflict: referensi organization structure tidak aktif.",
                    details={"field": field_name, "ref_table": table, "ref_id": int(ref_id), "status": ref["status"]},
                )
            expected_updated_at = (expected or {}).get("updated_at")
            if expected_updated_at and ref["updated_at"] != expected_updated_at:
                raise EmployeeValidationError(
                    "Movement conflict: referensi organization structure berubah sejak request dibuat.",
                    details={"field": field_name, "ref_table": table, "ref_id": int(ref_id), "expected_updated_at": expected_updated_at, "actual_updated_at": ref["updated_at"]},
                )

    def _assert_assignment_not_stale(self, row: dict) -> None:
        conflict_check = self._json_load(row.get("conflict_check_json"))
        if not isinstance(conflict_check, dict) or "assignment_before" not in conflict_check:
            return
        expected = conflict_check.get("assignment_before")
        current = self._current_assignment_snapshot(int(row["employee_id"]))
        expected_id = (expected or {}).get("id") if isinstance(expected, dict) else None
        current_id = (current or {}).get("id") if isinstance(current, dict) else None
        expected_updated_at = (expected or {}).get("updated_at") if isinstance(expected, dict) else None
        current_updated_at = (current or {}).get("updated_at") if isinstance(current, dict) else None
        if expected_id != current_id or (
            expected_id is not None and str(expected_updated_at or "") != str(current_updated_at or "")
        ):
            raise EmployeeValidationError(
                "Assignment sudah berubah. Muat ulang data sebelum menerapkan movement.",
                details={
                    "field": "assignment.updated_at",
                    "expected_assignment_id": expected_id,
                    "actual_assignment_id": current_id,
                    "expected": expected_updated_at,
                    "actual": current_updated_at,
                },
            )

    def _assert_employee_applyable(self, row: dict) -> None:
        employee = self.conn.execute(
            """
            SELECT e.is_active, ee.employment_status
            FROM employees e
            LEFT JOIN employee_employments ee ON ee.employee_id = e.id AND ee.deleted_at IS NULL
            WHERE e.id = ? AND e.deleted_at IS NULL
            LIMIT 1
            """,
            (int(row["employee_id"]),),
        ).fetchone()
        if not employee:
            raise EmployeeServiceNotFound("Employee tidak ditemukan.", details={"employee_id": int(row["employee_id"])})
        movement_type = str(row.get("movement_type") or "")
        employment_status = str(employee["employment_status"] or "").strip().lower()
        if movement_type not in {"EMPLOYMENT_STATUS_CHANGE", "CONTRACT_EXTENSION"}:
            if not int(employee["is_active"] or 0) or employment_status in EMPLOYMENT_EXIT_STATUSES:
                raise EmployeeValidationError(
                    "Movement conflict: employee sudah tidak aktif untuk movement ini.",
                    details={"employee_id": int(row["employee_id"]), "employment_status": employment_status or "inactive"},
                )

    def apply_approved_request(self, actor: Any, request_id: int) -> dict:
        row = self._request_row(request_id)
        actor_user = self._actor_for_movement(actor, employee_tenant_id=row.get("tenant_id"), permission_keys=MOVEMENT_APPLY_PERMISSIONS)
        if row["request_status"] not in {"APPROVED", "SCHEDULED", "FAILED"}:
            raise EmployeeValidationError("Hanya approved/scheduled/failed movement yang dapat diterapkan.", details={"request_status": row["request_status"]})
        if row.get("applied_at"):
            raise EmployeeValidationError("Movement sudah pernah diterapkan.", details={"request_status": row["request_status"]})
        if str(row["effective_date"]) > self._today():
            raise EmployeeValidationError("Effective date movement belum tiba.", details={"effective_date": row["effective_date"]})
        items = self._request_items(request_id)
        before = self.get_request(actor_user, request_id)
        self.conn.execute("SAVEPOINT employee_movement_apply")
        try:
            self._validate_semantic_contract(str(row["movement_type"]), items, stage="apply")
            self._assert_employee_applyable(row)
            self._assert_not_stale(int(row["employee_id"]), items)
            self._assert_structure_refs_not_stale(row, items)
            self._assert_assignment_not_stale(row)
            employment_before = self._employment_snapshot(int(row["employee_id"]))
            employment_payload = self._merged_employment_payload(int(row["employee_id"]), items)
            lifecycle_service = EmploymentService(self.conn, permission_checker=self.permission_checker, audit_hook=self.audit_hook)
            before_status = employment_before.get("employment_status")
            after_status = employment_payload.get("employment_status")
            lifecycle_service.validate_lifecycle_transition(before_status, after_status)
            if str(after_status or "").strip().lower() in EMPLOYMENT_EXIT_STATUSES:
                employment_payload["last_working_date"] = employment_payload.get("last_working_date") or row["effective_date"]
                employment_payload["exit_reason"] = employment_payload.get("exit_reason") or row.get("reason")
            employment_after = lifecycle_service.update_employment(
                actor_user,
                int(row["employee_id"]),
                employment_payload,
                allow_lifecycle_transition=True,
            )
            lifecycle_controls = lifecycle_service.apply_status_lifecycle(
                actor_user,
                int(row["employee_id"]),
                before_status=before_status,
                after_status=employment_after.get("employment_status"),
                effective_date=str(row["effective_date"]),
                reason=row.get("reason"),
            )
            contract_payload = self._contract_payload(items)
            contract_after = None
            if contract_payload:
                contract_after = EmploymentService(self.conn, permission_checker=self.permission_checker, audit_hook=self.audit_hook).create_contract(
                    actor_user,
                    int(row["employee_id"]),
                    contract_payload,
                )
            after_snapshot = self._json_load(row.get("after_snapshot_json"))
            assignment_payload = after_snapshot.get("assignment_payload") if isinstance(after_snapshot, dict) else None
            assignment_after = None if lifecycle_controls else self._apply_assignment_payload(actor_user, row, assignment_payload if isinstance(assignment_payload, dict) else None)
            if isinstance(after_snapshot, dict) and lifecycle_controls:
                after_snapshot["employment_status_lifecycle"] = lifecycle_controls
            if isinstance(after_snapshot, dict) and assignment_after:
                after_snapshot["operational_assignment_snapshot"] = {
                    "assignment_id": assignment_after.get("id"),
                    "employee_id": assignment_after.get("employee_id"),
                    "employee_user_id": assignment_after.get("employee_user_id"),
                    "site_id": assignment_after.get("site_id"),
                    "client_id": assignment_after.get("client_id"),
                    "branch_id": assignment_after.get("branch_id"),
                    "job_title": assignment_after.get("job_title"),
                    "start_date": assignment_after.get("start_date"),
                    "end_date": assignment_after.get("end_date"),
                    "status": assignment_after.get("status"),
                }
            self.conn.execute(
                """
                UPDATE employee_movement_requests
                SET request_status = 'APPLIED',
                    applied_by_user_id = ?,
                    applied_at = CURRENT_TIMESTAMP,
                    apply_error = NULL,
                    after_snapshot_json = ?,
                    updated_at = CURRENT_TIMESTAMP,
                    updated_by_user_id = ?
                WHERE id = ?
                """,
                (
                    actor_user.user_id,
                    self._json_dump(after_snapshot) if isinstance(after_snapshot, dict) else row.get("after_snapshot_json"),
                    actor_user.user_id,
                    request_id,
                ),
            )
            self.conn.execute("RELEASE SAVEPOINT employee_movement_apply")
        except Exception as exc:
            self.conn.execute("ROLLBACK TO SAVEPOINT employee_movement_apply")
            self.conn.execute("RELEASE SAVEPOINT employee_movement_apply")
            self.conn.execute(
                """
                UPDATE employee_movement_requests
                SET request_status = 'FAILED',
                    apply_error = ?,
                    updated_at = CURRENT_TIMESTAMP,
                    updated_by_user_id = ?
                WHERE id = ?
                """,
                (str(exc)[:500], actor_user.user_id, request_id),
            )
            self._notify_workflow_requester({**row, "request_status": "FAILED"}, "Apply Movement gagal", "error")
            raise
        after = self.get_request(actor_user, request_id)
        after["employment_after"] = employment_after
        after["contract_after"] = contract_after
        after["assignment_after"] = assignment_after
        self._notify_workflow_requester(after, "Movement diterapkan", "success")
        self._emit_audit(actor_user, "employee_movement_apply", int(row["employee_id"]), before, after)
        return after

    def get_history(self, actor: Any, employee_id: int, *, limit: int = 50) -> list[dict]:
        tenant_id = self._employee_tenant_id(employee_id)
        self.permission_checker.assert_can_view(actor, employee_tenant_id=tenant_id)
        rows = [
            dict(row)
            for row in self.conn.execute(
                """
                SELECT * FROM employee_movement_requests
                WHERE employee_id = ? AND deleted_at IS NULL
                ORDER BY COALESCE(applied_at, approved_at, requested_at, created_at) DESC, id DESC
                LIMIT ?
                """,
                (employee_id, max(1, min(int(limit or 50), 200))),
            ).fetchall()
        ]
        for row in rows:
            row["items"] = self._request_items(int(row["id"]))
        return rows


class RehireService(_BaseEmployeeService):
    def _actor_for_rehire(self, actor: Any, *, employee_tenant_id: int | None, permission_keys: set[str] | None = None) -> EmployeeActor:
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=employee_tenant_id)
        if permission_keys and not actor_user.has_any(permission_keys):
            raise EmployeeServiceForbidden("Role tidak memiliki permission untuk memproses rehire employee.")
        return actor_user

    def _employee_row(self, employee_id: int) -> dict:
        row = self.conn.execute(
            """
            SELECT * FROM employees
            WHERE id = ? AND deleted_at IS NULL
            """,
            (employee_id,),
        ).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Employee tidak ditemukan.", details={"employee_id": employee_id})
        return dict(row)

    def _request_row(self, request_id: int) -> dict:
        row = self.conn.execute(
            """
            SELECT * FROM employee_movement_requests
            WHERE id = ? AND movement_type = 'REHIRE' AND deleted_at IS NULL
            """,
            (request_id,),
        ).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Rehire request tidak ditemukan.", details={"rehire_request_id": request_id})
        return dict(row)

    def _request_items(self, request_id: int) -> list[dict]:
        return MovementService(self.conn, permission_checker=self.permission_checker, audit_hook=self.audit_hook)._request_items(request_id)

    def _json_dump(self, value: dict | list | None) -> str | None:
        if value is None:
            return None
        return json.dumps(value, sort_keys=True)

    def _json_load(self, value: str | None) -> dict | list:
        if not value:
            return {}
        try:
            loaded = json.loads(value)
        except json.JSONDecodeError:
            return {}
        return loaded if isinstance(loaded, (dict, list)) else {}

    def _normalize_rehire_date(self, value: object) -> str:
        text = str(value or "").strip()
        try:
            date.fromisoformat(text)
        except ValueError as exc:
            raise EmployeeValidationError("Rehire date tidak valid.", details={"field": "rehire_date"}) from exc
        return text

    def _generate_rehire_number(self, tenant_id: int | None, employee_id: int) -> str:
        prefix = datetime.now().strftime("REH-%Y%m%d")
        scope = int(tenant_id or 0)
        total = int(
            self.conn.execute(
                """
                SELECT COUNT(*) FROM employee_movement_requests
                WHERE COALESCE(tenant_id, 0) = ?
                  AND movement_number LIKE ?
                """,
                (scope, f"{prefix}%"),
            ).fetchone()[0]
            or 0
        )
        return f"{prefix}-{employee_id}-{total + 1:04d}"

    def _employment_snapshot(self, employee_id: int) -> dict:
        return MovementService(self.conn, permission_checker=self.permission_checker, audit_hook=self.audit_hook)._employment_snapshot(employee_id)

    def _periods(self, employee_id: int) -> list[dict]:
        return [
            dict(row)
            for row in self.conn.execute(
                """
                SELECT * FROM employee_employment_periods
                WHERE employee_id = ? AND deleted_at IS NULL
                ORDER BY period_number DESC, start_date DESC, id DESC
                """,
                (employee_id,),
            ).fetchall()
        ]

    def _latest_period(self, employee_id: int) -> dict | None:
        periods = self._periods(employee_id)
        return periods[0] if periods else None

    def _eligibility(self, employee_id: int) -> dict:
        employee = self._employee_row(employee_id)
        employment = self._employment_snapshot(employee_id)
        periods = self._periods(employee_id)
        active_period = next((period for period in periods if period.get("status") == "ACTIVE"), None)
        latest_period = periods[0] if periods else None
        employee_active = bool(int(employee.get("is_active") or 0))
        employment_status = str(employment.get("employment_status") or "").strip().lower()
        is_blacklisted = employment_status == "blacklisted"
        can_rehire = not is_blacklisted and not active_period and not employee_active and employment_status in ({""} | EMPLOYMENT_REHIRE_STATUSES)
        if latest_period and int(latest_period.get("eligible_for_rehire") or 0) != 1:
            can_rehire = False
        blockers: list[dict] = []
        if is_blacklisted:
            blockers.append({"code": "employee_blacklisted", "message": "Employee berstatus blacklist dan tidak dapat direhire."})
        if active_period:
            blockers.append({"code": "active_period_exists", "message": "Employee masih memiliki employment period aktif."})
        if employee_active:
            blockers.append({"code": "employee_active", "message": "Employee masih aktif."})
        if employment_status and employment_status not in (EMPLOYMENT_REHIRE_STATUSES | {"blacklisted"}):
            blockers.append({"code": "employment_status_active", "message": "Employment status belum former/terminated."})
        if latest_period and int(latest_period.get("eligible_for_rehire") or 0) != 1:
            blockers.append({"code": "not_eligible", "message": "Latest employment period tidak eligible untuk rehire."})
        return {
            "eligible": can_rehire,
            "blockers": blockers,
            "latest_period": latest_period,
            "periods": periods,
            "employment": employment,
            "employee": employee,
        }

    def lookup_former_employees(self, actor: Any, query: str, *, limit: int = 20) -> list[dict]:
        actor_user = self.permission_checker.assert_can_view(actor, employee_tenant_id=None)
        text = str(query or "").strip().lower()
        if len(text) < 2:
            raise EmployeeValidationError("Keyword former employee minimal 2 karakter.", details={"field": "query"})
        clauses = [
            "e.deleted_at IS NULL",
            "(e.is_active = 0 OR LOWER(COALESCE(ee.employment_status, '')) IN ('inactive', 'resigned', 'terminated', 'retired'))",
            "LOWER(COALESCE(ee.employment_status, '')) != 'blacklisted'",
            "COALESCE(ep.eligible_for_rehire, 1) = 1",
            """
            (
                LOWER(COALESCE(e.nik, '')) LIKE ?
                OR LOWER(COALESCE(e.employee_number, '')) LIKE ?
                OR LOWER(COALESCE(e.name, '')) LIKE ?
                OR LOWER(COALESCE(e.email, '')) LIKE ?
                OR LOWER(COALESCE(e.no_hp, '')) LIKE ?
            )
            """,
        ]
        params: list[object] = [f"%{text}%"] * 5
        if actor_user.role not in EMPLOYEE_GLOBAL_ROLES and actor_user.tenant_id is not None:
            clauses.append("e.tenant_id = ?")
            params.append(actor_user.tenant_id)
        rows = [
            dict(row)
            for row in self.conn.execute(
                f"""
                SELECT e.id, e.tenant_id, e.nik, e.employee_number, e.name, e.email, e.no_hp,
                       e.is_active, ee.employment_status, ee.employment_type,
                       ee.department_name, ee.position_name, ee.job_level_name,
                       ep.period_number AS latest_period_number,
                       ep.start_date AS latest_start_date,
                       ep.end_date AS latest_end_date,
                       ep.exit_reason AS latest_exit_reason,
                       ep.eligible_for_rehire AS eligible_for_rehire
                FROM employees e
                LEFT JOIN employee_employments ee ON ee.employee_id = e.id AND ee.deleted_at IS NULL
                LEFT JOIN employee_employment_periods ep ON ep.employee_id = e.id AND ep.deleted_at IS NULL
                   AND ep.period_number = (
                       SELECT MAX(ep2.period_number)
                       FROM employee_employment_periods ep2
                       WHERE ep2.employee_id = e.id AND ep2.deleted_at IS NULL
                   )
                WHERE {' AND '.join(clauses)}
                ORDER BY e.name ASC, e.id ASC
                LIMIT ?
                """,
                tuple(params + [max(1, min(int(limit or 20), 50))]),
            ).fetchall()
        ]
        for row in rows:
            row["eligibility"] = self._eligibility(int(row["id"]))
        return rows

    def _enrich_request_payload(self, row: dict) -> dict:
        after_snapshot = self._json_load(row.get("after_snapshot_json"))
        row["integration_hooks"] = after_snapshot.get("integration_hooks") or {} if isinstance(after_snapshot, dict) else {}
        row["integration_status"] = after_snapshot.get("integration_status") or {} if isinstance(after_snapshot, dict) else {}
        return row

    def list_requests(self, actor: Any, filters: dict | None = None) -> dict:
        filters = filters or {}
        actor_user = self.permission_checker.assert_can_view(actor, employee_tenant_id=None)
        clauses = ["r.deleted_at IS NULL", "r.movement_type = 'REHIRE'"]
        params: list[object] = []
        if actor_user.role not in EMPLOYEE_GLOBAL_ROLES and actor_user.tenant_id is not None:
            clauses.append("r.tenant_id = ?")
            params.append(actor_user.tenant_id)
        if filters.get("employee_id"):
            clauses.append("r.employee_id = ?")
            params.append(int(filters["employee_id"]))
        if filters.get("status"):
            clauses.append("r.request_status = ?")
            params.append(MovementService(self.conn, permission_checker=self.permission_checker, audit_hook=self.audit_hook)._normalize_status(filters["status"]))
        if filters.get("query"):
            query = f"%{str(filters['query']).strip().lower()}%"
            clauses.append(
                """
                (
                    LOWER(COALESCE(e.name, '')) LIKE ?
                    OR LOWER(COALESCE(e.nik, '')) LIKE ?
                    OR LOWER(COALESCE(e.employee_number, '')) LIKE ?
                    OR LOWER(COALESCE(e.email, '')) LIKE ?
                    OR LOWER(COALESCE(r.movement_number, '')) LIKE ?
                )
                """
            )
            params.extend([query] * 5)
        limit = max(1, min(int(filters.get("limit") or 25), 100))
        page = max(1, int(filters.get("page") or 1))
        offset = (page - 1) * limit
        where_sql = " AND ".join(clauses)
        total = int(
            self.conn.execute(
                f"""
                SELECT COUNT(*)
                FROM employee_movement_requests r
                LEFT JOIN employees e ON e.id = r.employee_id
                WHERE {where_sql}
                """,
                tuple(params),
            ).fetchone()[0]
            or 0
        )
        rows = [
            self._enrich_request_payload(dict(row))
            for row in self.conn.execute(
                f"""
                SELECT r.*,
                       e.name AS employee_name,
                       e.employee_number AS employee_number,
                       e.nik AS employee_nik,
                       ee.department_name AS current_department_name,
                       ee.position_name AS current_position_name
                FROM employee_movement_requests r
                LEFT JOIN employees e ON e.id = r.employee_id
                LEFT JOIN employee_employments ee ON ee.employee_id = r.employee_id AND ee.deleted_at IS NULL
                WHERE {where_sql}
                ORDER BY COALESCE(r.applied_at, r.approved_at, r.requested_at, r.created_at) DESC, r.id DESC
                LIMIT ? OFFSET ?
                """,
                tuple(params + [limit, offset]),
            ).fetchall()
        ]
        for row in rows:
            row["items"] = self._request_items(int(row["id"]))
        return {"items": rows, "pagination": {"page": page, "limit": limit, "total": total}}

    def _assert_no_identity_duplicate(self, employee_id: int, employee: dict) -> None:
        checks = {
            "nik": employee.get("nik"),
            "employee_number": employee.get("employee_number"),
            "email": employee.get("email"),
            "no_hp": employee.get("no_hp"),
        }
        for field, value in checks.items():
            text = str(value or "").strip().lower()
            if not text:
                continue
            row = self.conn.execute(
                f"""
                SELECT id FROM employees
                WHERE id != ? AND deleted_at IS NULL AND LOWER(COALESCE({field}, '')) = ?
                LIMIT 1
                """,
                (employee_id, text),
            ).fetchone()
            if row:
                raise EmployeeValidationError(
                    "Duplicate identity ditemukan; rehire harus memakai employee profile lama.",
                    details={"field": field, "duplicate_employee_id": int(row["id"])},
                )

    def _assert_no_open_rehire(self, employee_id: int, exclude_request_id: int | None = None) -> None:
        params: list[object] = [employee_id]
        extra = ""
        if exclude_request_id:
            extra = "AND id != ?"
            params.append(exclude_request_id)
        row = self.conn.execute(
            f"""
            SELECT id FROM employee_movement_requests
            WHERE employee_id = ?
              AND movement_type = 'REHIRE'
              AND request_status IN ('DRAFT', 'PENDING_APPROVAL', 'APPROVED', 'SCHEDULED')
              AND deleted_at IS NULL
              {extra}
            LIMIT 1
            """,
            tuple(params),
        ).fetchone()
        if row:
            raise EmployeeValidationError("Employee sudah memiliki rehire request aktif.", details={"rehire_request_id": int(row["id"])})

    def _payload_keys(self, value: Any) -> list[str]:
        if isinstance(value, dict):
            return sorted(str(key) for key, item in value.items() if item not in (None, "", [], {}))
        if value not in (None, "", [], {}):
            return ["requested"]
        return []

    def _rehire_integration_request(self, payload: dict) -> dict:
        assignment_payload = payload.get("assignment_payload") or payload.get("assignment") or {}
        if not isinstance(assignment_payload, dict):
            assignment_payload = {"value": assignment_payload}
        for key in ("site_id",):
            if payload.get(key) not in (None, "", [], {}):
                assignment_payload[key] = payload.get(key)
        unsupported_hooks = sorted(
            key for key in ("payroll", "benefit", "leave", "bpjs", "tax")
            if payload.get(f"{key}_payload", payload.get(key)) not in (None, "", [], {})
        )
        if unsupported_hooks:
            raise EmployeeValidationError(
                "Payroll/Benefit/Leave/BPJS/Tax bukan hook Rehire. Lakukan onboarding pada modul canonical setelah Rehire applied.",
                details={"field": unsupported_hooks[0], "unsupported_hooks": unsupported_hooks, "required_flow": "post_rehire_onboarding"},
            )
        account_policy = str(payload.get("account_policy") or "").strip().upper()
        if not account_policy:
            account_policy = "REACTIVATE_ON_APPLY" if bool(payload.get("reactivate_account") or payload.get("account_reactivation")) else "KEEP_DISABLED"
        if account_policy not in {"KEEP_DISABLED", "REACTIVATE_ON_APPLY"}:
            raise EmployeeValidationError(
                "Account policy Rehire tidak valid.",
                details={"field": "account_policy", "allowed": ["KEEP_DISABLED", "REACTIVATE_ON_APPLY"]},
            )

        return {
            "assignment": {
                "requested": bool(self._payload_keys(assignment_payload)),
                "payload_keys": self._payload_keys(assignment_payload),
            },
            "account": {
                "policy": account_policy,
                "reactivate_requested": account_policy == "REACTIVATE_ON_APPLY",
            },
        }

    def _rehire_assignment_payload(self, payload: dict, employee_id: int, rehire_date: str) -> dict | None:
        raw = payload.get("assignment_payload") or payload.get("assignment") or {}
        if raw in (None, "", {}):
            raw = {}
        if not isinstance(raw, dict):
            raise EmployeeValidationError("Assignment payload rehire tidak valid.", details={"field": "assignment_payload"})
        assignment_payload = dict(raw)
        for key in ("site_id",):
            if payload.get(key) not in (None, "", [], {}):
                assignment_payload[key] = payload.get(key)
        if not self._payload_keys(assignment_payload):
            return None
        unsupported_fields = sorted(set(assignment_payload) - {"site_id"})
        if unsupported_fields:
            roster_fields = {"shift_id", "default_shift_id", "work_mode", "default_work_mode", "work_mode_policy_id"}
            if set(unsupported_fields) & roster_fields:
                raise EmployeeValidationError(
                    "Shift dan work mode Rehire dikelola melalui Employee Roster, bukan Assignment Rehire.",
                    details={"field": unsupported_fields[0], "forbidden_fields": unsupported_fields, "required_flow": "employee_roster"},
                )
            raise EmployeeValidationError(
                "Placement Rehire hanya menerima site_id.",
                details={"field": unsupported_fields[0], "unsupported_fields": unsupported_fields},
            )
        assignment_payload["employee_id"] = employee_id
        assignment_payload["start_date"] = rehire_date
        assignment_payload["status"] = "ACTIVE"
        for key in ("site_id",):
            if assignment_payload.get(key) not in (None, ""):
                try:
                    assignment_payload[key] = int(assignment_payload[key])
                except (TypeError, ValueError) as exc:
                    raise EmployeeValidationError("Assignment payload rehire berisi id tidak valid.", details={"field": key}) from exc
        if not assignment_payload.get("site_id"):
            raise EmployeeValidationError("Placement Rehire wajib memilih Site.", details={"field": "assignment_payload.site_id"})
        return assignment_payload

    def _apply_rehire_assignment_payload(self, actor_user: EmployeeActor, employee_id: int, after_snapshot: dict) -> dict | None:
        assignment_payload = after_snapshot.get("assignment_payload")
        if not isinstance(assignment_payload, dict):
            return None
        payload = dict(assignment_payload)
        payload.setdefault("employee_id", employee_id)
        payload.setdefault("status", "ACTIVE")
        from services.assignment import AssignmentService

        service = AssignmentService(self.conn, audit_hook=self.audit_hook)
        return service.create_assignment(payload, actor=actor_user)

    def _apply_rehire_account_policy(self, actor_user: EmployeeActor, employee_id: int, after_snapshot: dict) -> dict:
        account_hook = (after_snapshot.get("integration_hooks") or {}).get("account") or {}
        policy = str(account_hook.get("policy") or "KEEP_DISABLED").strip().upper()
        employee = self._employee_row(employee_id)
        email = str(employee.get("email") or "").strip()
        user = None
        if email:
            user_row = self.conn.execute(
                """
                SELECT id, role, is_active, tenant_id FROM users
                WHERE lower(email) = lower(?) AND role = 'employee' AND COALESCE(tenant_id, ?) = ?
                ORDER BY id DESC LIMIT 1
                """,
                (email, actor_user.tenant_id, actor_user.tenant_id),
            ).fetchone()
            user = dict(user_row) if user_row else None
        if policy == "REACTIVATE_ON_APPLY":
            if not user:
                raise EmployeeValidationError(
                    "Account Employee tidak ditemukan untuk reaktivasi Rehire.",
                    details={"field": "account_policy", "employee_id": employee_id},
                )
            self.conn.execute("UPDATE users SET is_active = 1, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (int(user["id"]),))
            user["is_active"] = 1
            return {
                "status": "applied",
                "policy": policy,
                "message": "Account Employee direaktivasi saat Rehire di-Apply.",
                "user": user,
            }
        return {
            "status": "kept_disabled",
            "policy": "KEEP_DISABLED",
            "message": "Account Employee tetap nonaktif sesuai kebijakan Rehire.",
            "user": user,
        }

    def _rehire_integration_status(self, actor_user: EmployeeActor, employee_id: int, after_snapshot: dict) -> dict:
        hooks = after_snapshot.get("integration_hooks") or {}
        assignment_hook = hooks.get("assignment") or {}
        account_status = after_snapshot.get("operational_account_snapshot") or {"status": "kept_disabled", "policy": "KEEP_DISABLED"}

        return {
            "assignment": {
                "status": (
                    "applied"
                    if after_snapshot.get("operational_assignment_snapshot")
                    else "pending_manual_setup" if assignment_hook.get("requested") else "not_requested"
                ),
                "payload_keys": assignment_hook.get("payload_keys") or [],
                "message": (
                    "Assignment operational placement berhasil dibuat melalui AssignmentService."
                    if after_snapshot.get("operational_assignment_snapshot")
                    else "Placement Site diminta tetapi Assignment belum terbentuk."
                    if assignment_hook.get("requested")
                    else "Tidak ada assignment payload pada request rehire."
                ),
                "assignment": after_snapshot.get("operational_assignment_snapshot"),
            },
            "account": account_status,
        }

    def create_draft(self, actor: Any, payload: dict) -> dict:
        employee_id = int(payload.get("employee_id") or 0)
        if employee_id <= 0:
            raise EmployeeValidationError("Former employee wajib dipilih.", details={"field": "employee_id"})
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self._actor_for_rehire(actor, employee_tenant_id=tenant_id, permission_keys=MOVEMENT_REQUEST_PERMISSIONS)
        employee = self._employee_row(employee_id)
        self._assert_no_identity_duplicate(employee_id, employee)
        self._assert_no_open_rehire(employee_id)
        eligibility = self._eligibility(employee_id)
        if not eligibility["eligible"]:
            raise EmployeeValidationError("Employee tidak eligible untuk rehire.", details={"blockers": eligibility["blockers"]})
        rehire_date = self._normalize_rehire_date(payload.get("rehire_date"))
        reason = str(payload.get("reason") or "").strip()
        if not reason:
            raise EmployeeValidationError("Reason rehire wajib diisi.", details={"field": "reason"})
        legacy_org_fields = sorted(
            field for field in ("department_name", "position_name", "job_level_name")
            if payload.get(field) not in (None, "")
        )
        if legacy_org_fields:
            raise EmployeeValidationError(
                "Organization Rehire wajib memakai master ID, bukan nama teks bebas.",
                details={"field": legacy_org_fields[0], "unsupported_fields": legacy_org_fields},
            )
        employment_before = eligibility["employment"]
        organization_snapshot = {
            "department_id": payload.get("department_id") or employment_before.get("department_id"),
            "organization_unit_id": payload.get("department_id") or employment_before.get("organization_unit_id") or employment_before.get("department_id"),
            "position_id": payload.get("position_id") or employment_before.get("position_id"),
            "job_level_id": payload.get("job_level_id") or employment_before.get("job_level_id"),
            "department_name": employment_before.get("department_name"),
            "position_name": employment_before.get("position_name"),
            "job_level_name": employment_before.get("job_level_name"),
        }
        movement_refs = MovementService(self.conn, permission_checker=self.permission_checker)
        for field_name, name_key in (
            ("department_id", "department_name"),
            ("position_id", "position_name"),
            ("job_level_id", "job_level_name"),
        ):
            ref_id = organization_snapshot.get(field_name)
            if ref_id in (None, ""):
                continue
            ref = movement_refs._movement_ref_lookup(field_name, ref_id, tenant_id)
            organization_snapshot[field_name] = int(ref["ref_id"])
            if field_name == "department_id":
                organization_snapshot["organization_unit_id"] = int(ref["ref_id"])
            organization_snapshot[name_key] = str(ref["display"]).split(" - ", 1)[-1]
        after_snapshot = {
            "employee_number": payload.get("employee_number") or employee.get("employee_number"),
            "employment_status": payload.get("employment_status") or "active",
            "employment_type": payload.get("employment_type") or eligibility["employment"].get("employment_type") or "contract",
            "join_date": rehire_date,
            **organization_snapshot,
        }
        integration_hooks = self._rehire_integration_request(payload)
        if any(
            [
                integration_hooks["assignment"]["requested"],
                integration_hooks["account"]["reactivate_requested"],
            ]
        ):
            after_snapshot["integration_hooks"] = integration_hooks
        assignment_apply_payload = self._rehire_assignment_payload(payload, employee_id, rehire_date)
        if assignment_apply_payload:
            after_snapshot["assignment_payload"] = assignment_apply_payload
        contract_snapshot = {
            "contract_number": payload.get("contract_number"),
            "contract_type": payload.get("contract_type") or payload.get("employment_type") or "contract",
            "contract_status": payload.get("contract_status") or "active",
            "contract_start_date": payload.get("contract_start_date") or rehire_date,
            "contract_end_date": payload.get("contract_end_date"),
            "contract_notes": payload.get("contract_notes"),
        }
        if any(contract_snapshot.get(key) for key in ("contract_number", "contract_end_date")):
            after_snapshot.update(contract_snapshot)
        baseline = {"employee": employee, "employment": eligibility["employment"], "periods": eligibility["periods"]}
        request_number = str(payload.get("rehire_number") or "").strip() or self._generate_rehire_number(tenant_id, employee_id)
        cur = self.conn.execute(
            """
            INSERT INTO employee_movement_requests (
                tenant_id, employee_id, movement_number, movement_type,
                request_status, requested_by_user_id, requested_at,
                effective_date, reason, notes, supporting_document_id,
                baseline_snapshot_json, before_snapshot_json, after_snapshot_json,
                conflict_check_json, source, created_at, created_by_user_id,
                updated_at, updated_by_user_id
            ) VALUES (?, ?, ?, 'REHIRE', 'DRAFT', NULL, NULL, ?, ?, ?, ?, ?, ?, ?, ?, 'rehire_service', CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?)
            """,
            (
                tenant_id,
                employee_id,
                request_number,
                rehire_date,
                reason,
                payload.get("notes"),
                payload.get("supporting_document_id"),
                self._json_dump(baseline),
                self._json_dump(eligibility["employment"]),
                self._json_dump(after_snapshot),
                self._json_dump({"latest_period_id": eligibility["latest_period"].get("id") if eligibility["latest_period"] else None}),
                actor_user.user_id,
                actor_user.user_id,
            ),
        )
        request_id = int(cur.lastrowid)
        for field_name, after_value in after_snapshot.items():
            before_value = eligibility["employment"].get(field_name)
            after_display = self._json_dump(after_value) if isinstance(after_value, (dict, list)) else after_value
            self.conn.execute(
                """
                INSERT INTO employee_movement_request_items (
                    movement_request_id, field_name, before_value, before_display,
                    after_value, after_display, value_type, created_at,
                    created_by_user_id, updated_at, updated_by_user_id
                ) VALUES (?, ?, ?, ?, ?, ?, 'text', CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?)
                """,
                (request_id, field_name, before_value, before_value, after_display, after_display, actor_user.user_id, actor_user.user_id),
            )
        row = self.get_request(actor_user, request_id)
        self._emit_audit(actor_user, "employee_rehire_create", employee_id, None, row)
        return row

    def get_request(self, actor: Any, request_id: int) -> dict:
        row = self._request_row(request_id)
        self.permission_checker.assert_can_view(actor, employee_tenant_id=row.get("tenant_id"))
        after_snapshot = self._json_load(row.get("after_snapshot_json"))
        row["integration_hooks"] = after_snapshot.get("integration_hooks") or {}
        row["integration_status"] = after_snapshot.get("integration_status") or {}
        row["items"] = self._request_items(request_id)
        row["eligibility"] = self._eligibility(int(row["employee_id"]))
        return row

    def submit_request(self, actor: Any, request_id: int) -> dict:
        row = self._request_row(request_id)
        actor_user = self._actor_for_rehire(actor, employee_tenant_id=row.get("tenant_id"), permission_keys=MOVEMENT_REQUEST_PERMISSIONS)
        if row["request_status"] != "DRAFT":
            raise EmployeeValidationError("Hanya draft rehire yang dapat diajukan.", details={"request_status": row["request_status"]})
        self._assert_no_open_rehire(int(row["employee_id"]), exclude_request_id=request_id)
        eligibility = self._eligibility(int(row["employee_id"]))
        if not eligibility["eligible"]:
            raise EmployeeValidationError("Employee tidak eligible untuk rehire.", details={"blockers": eligibility["blockers"]})
        before = dict(row)
        self.conn.execute(
            """
            UPDATE employee_movement_requests
            SET request_status = 'PENDING_APPROVAL',
                approval_revision = approval_revision + 1,
                requested_by_user_id = COALESCE(requested_by_user_id, ?),
                requested_at = COALESCE(requested_at, CURRENT_TIMESTAMP),
                approval_due_at = COALESCE(approval_due_at, datetime('now', '+24 hours')),
                updated_at = CURRENT_TIMESTAMP,
                updated_by_user_id = ?
            WHERE id = ?
            """,
            (actor_user.user_id, actor_user.user_id, request_id),
        )
        after = self.get_request(actor_user, request_id)
        self._notify_workflow_approvers(after, "Rehire")
        self._emit_audit(actor_user, "employee_rehire_submit", int(row["employee_id"]), before, after)
        return after

    def approve_request(self, actor: Any, request_id: int) -> dict:
        row = self._request_row(request_id)
        actor_user = self._actor_for_rehire(actor, employee_tenant_id=row.get("tenant_id"), permission_keys=MOVEMENT_APPROVE_PERMISSIONS)
        if row["request_status"] != "PENDING_APPROVAL":
            raise EmployeeValidationError("Hanya pending rehire yang dapat disetujui.", details={"request_status": row["request_status"]})
        if row.get("requested_by_user_id") is not None and actor_user.user_id == int(row["requested_by_user_id"]) and actor_user.role not in {"owner", "hr_superadmin"}:
            raise EmployeeServiceForbidden("Requester tidak boleh menyetujui rehire sendiri.")
        next_status = "SCHEDULED" if str(row["effective_date"]) > date.today().isoformat() else "APPROVED"
        before = dict(row)
        self.conn.execute(
            """
            UPDATE employee_movement_requests
            SET request_status = ?,
                approval_revision = approval_revision + 1,
                approved_by_user_id = ?,
                approved_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP,
                updated_by_user_id = ?
            WHERE id = ?
            """,
            (next_status, actor_user.user_id, actor_user.user_id, request_id),
        )
        after = self.get_request(actor_user, request_id)
        self._notify_workflow_requester(after, "Rehire disetujui", "success")
        self._emit_audit(actor_user, "employee_rehire_approve", int(row["employee_id"]), before, after)
        return after

    def reject_request(self, actor: Any, request_id: int, reason: str) -> dict:
        row = self._request_row(request_id)
        actor_user = self._actor_for_rehire(actor, employee_tenant_id=row.get("tenant_id"), permission_keys=MOVEMENT_APPROVE_PERMISSIONS)
        if row["request_status"] != "PENDING_APPROVAL":
            raise EmployeeValidationError("Hanya pending rehire yang dapat ditolak.", details={"request_status": row["request_status"]})
        reason = str(reason or "").strip()
        if not reason:
            raise EmployeeValidationError("Alasan rejection wajib diisi.", details={"field": "rejection_reason"})
        before = dict(row)
        self.conn.execute(
            """
            UPDATE employee_movement_requests
            SET request_status = 'REJECTED',
                approval_revision = approval_revision + 1,
                rejected_by_user_id = ?,
                rejected_at = CURRENT_TIMESTAMP,
                rejection_reason = ?,
                updated_at = CURRENT_TIMESTAMP,
                updated_by_user_id = ?
            WHERE id = ?
            """,
            (actor_user.user_id, reason, actor_user.user_id, request_id),
        )
        after = self.get_request(actor_user, request_id)
        self._notify_workflow_requester(after, "Rehire ditolak", "warning")
        self._emit_audit(actor_user, "employee_rehire_reject", int(row["employee_id"]), before, after)
        return after

    def cancel_request(self, actor: Any, request_id: int, reason: str) -> dict:
        row = self._request_row(request_id)
        actor_user = self._actor_for_rehire(actor, employee_tenant_id=row.get("tenant_id"), permission_keys=MOVEMENT_CANCEL_PERMISSIONS)
        if row["request_status"] in {"APPLIED", "REJECTED", "CANCELLED"}:
            raise EmployeeValidationError("Rehire sudah final dan tidak dapat dibatalkan.", details={"request_status": row["request_status"]})
        reason = str(reason or "").strip()
        if not reason:
            raise EmployeeValidationError("Alasan cancellation wajib diisi.", details={"field": "cancellation_reason"})
        before = dict(row)
        self.conn.execute(
            """
            UPDATE employee_movement_requests
            SET request_status = 'CANCELLED',
                cancelled_by_user_id = ?,
                cancelled_at = CURRENT_TIMESTAMP,
                cancellation_reason = ?,
                updated_at = CURRENT_TIMESTAMP,
                updated_by_user_id = ?
            WHERE id = ?
            """,
            (actor_user.user_id, reason, actor_user.user_id, request_id),
        )
        after = self.get_request(actor_user, request_id)
        self._notify_workflow_requester(after, "Rehire dibatalkan", "warning")
        self._emit_audit(actor_user, "employee_rehire_cancel", int(row["employee_id"]), before, after)
        return after

    def apply_request(self, actor: Any, request_id: int) -> dict:
        row = self._request_row(request_id)
        actor_user = self._actor_for_rehire(actor, employee_tenant_id=row.get("tenant_id"), permission_keys=MOVEMENT_APPLY_PERMISSIONS)
        if row["request_status"] not in {"APPROVED", "SCHEDULED", "FAILED"}:
            raise EmployeeValidationError("Hanya approved/scheduled/failed rehire yang dapat diterapkan.", details={"request_status": row["request_status"]})
        if row.get("applied_at"):
            raise EmployeeValidationError("Rehire sudah pernah diterapkan.", details={"request_status": row["request_status"]})
        if str(row["effective_date"]) > date.today().isoformat():
            raise EmployeeValidationError("Rehire date belum tiba.", details={"effective_date": row["effective_date"]})
        employee_id = int(row["employee_id"])
        before = self.get_request(actor_user, request_id)
        after_snapshot = self._json_load(row.get("after_snapshot_json"))
        assignment_after = None
        latest_period = self._latest_period(employee_id)
        self.conn.execute("SAVEPOINT employee_rehire_apply")
        try:
            eligibility = self._eligibility(employee_id)
            if not eligibility["eligible"]:
                raise EmployeeValidationError("Employee tidak eligible untuk rehire.", details={"blockers": eligibility["blockers"]})
            previous_period_id = int(latest_period["id"]) if latest_period else None
            next_period_number = int(latest_period["period_number"] or 0) + 1 if latest_period else 1
            employment_payload = {
                "employee_number": after_snapshot.get("employee_number"),
                "employment_status": after_snapshot.get("employment_status") or "active",
                "employment_type": after_snapshot.get("employment_type") or "contract",
                "join_date": after_snapshot.get("join_date") or row["effective_date"],
                "department_name": after_snapshot.get("department_name"),
                "position_name": after_snapshot.get("position_name"),
                "job_level_name": after_snapshot.get("job_level_name"),
                "department_id": after_snapshot.get("department_id"),
                "organization_unit_id": after_snapshot.get("organization_unit_id"),
                "position_id": after_snapshot.get("position_id"),
                "job_level_id": after_snapshot.get("job_level_id"),
            }
            employment_after = EmploymentService(self.conn, permission_checker=self.permission_checker, audit_hook=self.audit_hook).update_employment(
                actor_user,
                employee_id,
                employment_payload,
                allow_lifecycle_transition=True,
            )
            contract_after = None
            if after_snapshot.get("contract_number") or after_snapshot.get("contract_end_date"):
                contract_after = EmploymentService(self.conn, permission_checker=self.permission_checker, audit_hook=self.audit_hook).create_contract(
                    actor_user,
                    employee_id,
                    {
                        "contract_number": after_snapshot.get("contract_number"),
                        "contract_type": after_snapshot.get("contract_type") or "contract",
                        "contract_status": after_snapshot.get("contract_status") or "active",
                        "start_date": after_snapshot.get("contract_start_date") or row["effective_date"],
                        "end_date": after_snapshot.get("contract_end_date"),
                        "notes": after_snapshot.get("contract_notes"),
                        "is_active": True,
                    },
                )
            self.conn.execute(
                """
                INSERT INTO employee_employment_periods (
                    tenant_id, employee_id, period_number, employee_number,
                    start_date, entry_type, eligible_for_rehire,
                    previous_period_id, status, source, created_at,
                    created_by_user_id, updated_at, updated_by_user_id
                ) VALUES (?, ?, ?, ?, ?, 'REHIRE', 1, ?, 'ACTIVE', 'rehire_service', CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?)
                """,
                (
                    row.get("tenant_id"),
                    employee_id,
                    next_period_number,
                    employment_payload.get("employee_number"),
                    row["effective_date"],
                    previous_period_id,
                    actor_user.user_id,
                    actor_user.user_id,
                ),
            )
            self.conn.execute("UPDATE employees SET is_active = 1, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (employee_id,))
            assignment_after = self._apply_rehire_assignment_payload(actor_user, employee_id, after_snapshot)
            if assignment_after:
                after_snapshot["operational_assignment_snapshot"] = {
                    "assignment_id": assignment_after.get("id"),
                    "employee_id": assignment_after.get("employee_id"),
                    "employee_user_id": assignment_after.get("employee_user_id"),
                    "site_id": assignment_after.get("site_id"),
                    "client_id": assignment_after.get("client_id"),
                    "branch_id": assignment_after.get("branch_id"),
                    "job_title": assignment_after.get("job_title"),
                    "start_date": assignment_after.get("start_date"),
                    "end_date": assignment_after.get("end_date"),
                    "status": assignment_after.get("status"),
                }
                employee_columns = self._table_columns("employees")
                placement_updates: list[str] = []
                placement_params: list[object] = []
                for column, value in (
                    ("client_id", assignment_after.get("client_id")),
                    ("site_id", assignment_after.get("site_id")),
                    ("branch_id", assignment_after.get("branch_id") or assignment_after.get("site_id")),
                ):
                    if column in employee_columns:
                        placement_updates.append(f"{column} = ?")
                        placement_params.append(value)
                if placement_updates:
                    placement_params.append(employee_id)
                    self.conn.execute(f"UPDATE employees SET {', '.join(placement_updates)}, updated_at = CURRENT_TIMESTAMP WHERE id = ?", tuple(placement_params))
            after_snapshot["operational_account_snapshot"] = self._apply_rehire_account_policy(actor_user, employee_id, after_snapshot)
            integration_status = self._rehire_integration_status(actor_user, employee_id, after_snapshot)
            after_snapshot["integration_status"] = integration_status
            self.conn.execute(
                """
                UPDATE employee_movement_requests
                SET request_status = 'APPLIED',
                    applied_by_user_id = ?,
                    applied_at = CURRENT_TIMESTAMP,
                    apply_error = NULL,
                    after_snapshot_json = ?,
                    updated_at = CURRENT_TIMESTAMP,
                    updated_by_user_id = ?
                WHERE id = ?
                """,
                (actor_user.user_id, self._json_dump(after_snapshot), actor_user.user_id, request_id),
            )
            self.conn.execute("RELEASE SAVEPOINT employee_rehire_apply")
        except Exception as exc:
            self.conn.execute("ROLLBACK TO SAVEPOINT employee_rehire_apply")
            self.conn.execute("RELEASE SAVEPOINT employee_rehire_apply")
            self.conn.execute(
                """
                UPDATE employee_movement_requests
                SET request_status = 'FAILED',
                    apply_error = ?,
                    updated_at = CURRENT_TIMESTAMP,
                    updated_by_user_id = ?
                WHERE id = ?
                """,
                (str(exc)[:500], actor_user.user_id, request_id),
            )
            self._notify_workflow_requester({**row, "request_status": "FAILED"}, "Apply Rehire gagal", "error")
            raise
        after = self.get_request(actor_user, request_id)
        after["employment_after"] = employment_after
        after["contract_after"] = contract_after
        after["assignment_after"] = assignment_after
        after["integration_status"] = integration_status
        self._notify_workflow_requester(after, "Rehire diterapkan", "success")
        self._emit_audit(actor_user, "employee_rehire_apply", employee_id, before, after)
        return after

    def get_history(self, actor: Any, employee_id: int, *, limit: int = 50) -> list[dict]:
        tenant_id = self._employee_tenant_id(employee_id)
        self.permission_checker.assert_can_view(actor, employee_tenant_id=tenant_id)
        rows = [
            dict(row)
            for row in self.conn.execute(
                """
                SELECT * FROM employee_movement_requests
                WHERE employee_id = ? AND movement_type = 'REHIRE' AND deleted_at IS NULL
                ORDER BY COALESCE(applied_at, approved_at, requested_at, created_at) DESC, id DESC
                LIMIT ?
                """,
                (employee_id, max(1, min(int(limit or 50), 200))),
            ).fetchall()
        ]
        for row in rows:
            self._enrich_request_payload(row)
            row["items"] = self._request_items(int(row["id"]))
        return rows


class EffectiveDateProcessingService(_BaseEmployeeService):
    def _normalize_as_of_date(self, value: object | None) -> str:
        text = str(value or date.today().isoformat()).strip()
        try:
            date.fromisoformat(text)
        except ValueError as exc:
            raise EmployeeValidationError("As-of date tidak valid.", details={"field": "as_of_date"}) from exc
        return text

    def _processor_actor(self, actor: Any) -> EmployeeActor:
        actor_user = self.permission_checker.assert_can_manage(actor, employee_tenant_id=None)
        if not actor_user.has_any(MOVEMENT_APPLY_PERMISSIONS):
            raise EmployeeServiceForbidden("Role tidak memiliki permission untuk menjalankan scheduled apply.")
        return actor_user

    def _due_requests(self, actor_user: EmployeeActor, *, as_of_date: str, limit: int, retry_failed: bool, include_movements: bool, include_rehires: bool) -> list[dict]:
        movement_types: list[str] = []
        if include_movements:
            movement_types.extend(sorted(MOVEMENT_TYPES))
        if include_rehires:
            movement_types.append("REHIRE")
        if not movement_types:
            return []
        statuses = ["APPROVED", "SCHEDULED"]
        if retry_failed:
            statuses.append("FAILED")
        clauses = [
            "deleted_at IS NULL",
            "applied_at IS NULL",
            f"movement_type IN ({','.join('?' for _ in movement_types)})",
            f"request_status IN ({','.join('?' for _ in statuses)})",
            "effective_date <= ?",
        ]
        params: list[object] = [*movement_types, *statuses, as_of_date]
        if actor_user.role not in EMPLOYEE_GLOBAL_ROLES and actor_user.tenant_id is not None:
            clauses.append("tenant_id = ?")
            params.append(actor_user.tenant_id)
        rows = self.conn.execute(
            f"""
            SELECT id, tenant_id, employee_id, movement_number, movement_type,
                   request_status, effective_date, apply_error
            FROM employee_movement_requests
            WHERE {' AND '.join(clauses)}
            ORDER BY effective_date ASC, id ASC
            LIMIT ?
            """,
            tuple(params + [max(1, min(int(limit or 100), 500))]),
        ).fetchall()
        return [dict(row) for row in rows]

    def process_due_requests(
        self,
        actor: Any,
        *,
        as_of_date: object | None = None,
        limit: int = 100,
        retry_failed: bool = False,
        include_movements: bool = True,
        include_rehires: bool = True,
    ) -> dict:
        actor_user = self._processor_actor(actor)
        effective_as_of = self._normalize_as_of_date(as_of_date)
        rows = self._due_requests(
            actor_user,
            as_of_date=effective_as_of,
            limit=limit,
            retry_failed=retry_failed,
            include_movements=include_movements,
            include_rehires=include_rehires,
        )
        summary = {
            "as_of_date": effective_as_of,
            "retry_failed": bool(retry_failed),
            "selected": len(rows),
            "applied": 0,
            "failed": 0,
            "results": [],
        }
        movement_service = MovementService(self.conn, permission_checker=self.permission_checker, audit_hook=self.audit_hook)
        rehire_service = RehireService(self.conn, permission_checker=self.permission_checker, audit_hook=self.audit_hook)
        for row in rows:
            result = {
                "id": int(row["id"]),
                "employee_id": int(row["employee_id"]),
                "movement_number": row.get("movement_number"),
                "movement_type": row.get("movement_type"),
                "before_status": row.get("request_status"),
                "effective_date": row.get("effective_date"),
            }
            try:
                if row.get("movement_type") == "REHIRE":
                    applied = rehire_service.apply_request(actor_user, int(row["id"]))
                else:
                    applied = movement_service.apply_approved_request(actor_user, int(row["id"]))
                result.update({"status": "applied", "after_status": applied.get("request_status"), "apply_error": None})
                summary["applied"] += 1
            except Exception as exc:
                result.update({"status": "failed", "after_status": "FAILED", "apply_error": str(exc)[:500]})
                summary["failed"] += 1
                self._emit_audit(actor_user, "employee_effective_date_apply_failed", int(row["employee_id"]), row, result)
            summary["results"].append(result)
        return summary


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
                "certificate_type_id",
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
        if record_type == "certification" and values.get("certificate_type_id"):
            certificate_type = self.conn.execute(
                """
                SELECT certificate_name, issuing_organization, execution_date,
                       validity_type, validity_months
                FROM certificate_types
                WHERE id = ? AND tenant_id = ? AND status = 'ACTIVE' AND deleted_at IS NULL
                """,
                (values["certificate_type_id"], tenant_id),
            ).fetchone()
            if not certificate_type:
                raise EmployeeValidationError(
                    "Master sertifikat tidak tersedia untuk tenant Employee.",
                    details={"field": "certificate_type_id"},
                )
            values["certification_name"] = certificate_type["certificate_name"]
            values["issuing_organization"] = certificate_type["issuing_organization"]
            values["issue_date"] = values.get("issue_date") or certificate_type["execution_date"]
            if (
                not values.get("expiry_date")
                and values.get("issue_date")
                and certificate_type["validity_type"] == "PERIOD"
                and certificate_type["validity_months"]
            ):
                values["expiry_date"] = self.conn.execute(
                    "SELECT date(?, ?)",
                    (values["issue_date"], f"+{int(certificate_type['validity_months'])} months"),
                ).fetchone()[0]
            if (
                values.get("issue_date")
                and values.get("expiry_date")
                and values["expiry_date"] < values["issue_date"]
            ):
                raise EmployeeValidationError(
                    "Tanggal kedaluwarsa sertifikat tidak boleh sebelum tanggal pelaksanaan.",
                    details={"field": "expiry_date"},
                )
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
        "spouse_has_income",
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
        return self._create_document_for_actor(actor_user, employee_id, payload)

    def create_self_document(self, actor: Any, employee_id: int, payload: dict) -> dict:
        """Create a document after the caller has been resolved to this Employee by the app."""
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_upload_own_document(actor, employee_tenant_id=tenant_id)
        return self._create_document_for_actor(actor_user, employee_id, payload)

    def _create_document_for_actor(self, actor_user: Any, employee_id: int, payload: dict) -> dict:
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
