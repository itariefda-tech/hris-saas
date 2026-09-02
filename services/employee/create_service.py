from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import re
import sqlite3
from typing import Any, Callable, Mapping

from .core_service import AddressService, EmploymentService, PersonalProfileService
from .errors import (
    EmployeeCreateConflict,
    EmployeeCreateInvariantError,
    EmployeeServiceForbidden,
    EmployeeServiceNotFound,
    EmployeeValidationError,
)
from .permissions import EmployeeActor, EmployeePermissionChecker
from .validation import (
    AddressPayload,
    EmploymentPayload,
    PersonalProfilePayload,
    clean_text,
    normalize_email,
    validate_address,
    validate_employment,
    validate_personal_profile,
)


EMPLOYEE_CREATE_PERMISSIONS = {"manage_employees", "manage_employees_add", "employee.manage"}
EMPLOYEE_CREATE_GLOBAL_ROLES = {"owner", "hr_superadmin"}

_ROOT_FIELDS = {
    "employee_number",
    "full_name",
    "work_email",
    "primary_phone",
    "gender",
    "marital_status",
    "birth_place",
    "birth_date",
    "religion",
    "blood_type",
    "nationality",
    "personal_email",
    "secondary_phone",
    "employment_type",
    "join_date",
    "probation_start_date",
    "probation_end_date",
    "permanent_date",
    "work_phone",
    "project_or_division_name",
    "department_name",
    "department_id",
    "organization_unit_id",
    "position_name",
    "position_id",
    "job_level_name",
    "job_level_id",
    "registered_address",
}
_ADDRESS_FIELDS = {
    "address_type",
    "address_line",
    "province",
    "city",
    "district",
    "subdistrict",
    "postal_code",
    "is_primary",
    "is_same_as_registered",
}
_REQUIRED_EMPLOYEE_COLUMNS = {
    "nik",
    "name",
    "email",
    "no_hp",
    "address",
    "gender",
    "status_nikah",
    "is_active",
    "tenant_id",
    "employee_number",
    "full_name",
}
_REQUIRED_TABLES = {
    "tenants",
    "employees",
    "employee_personal_profiles",
    "employee_addresses",
    "employee_employments",
    "employee_employment_histories",
    "audit_logs",
}


@dataclass(frozen=True)
class DraftEmployeeCreateCommand:
    employee_number: str
    full_name: str
    work_email: str
    primary_phone: str
    personal: PersonalProfilePayload
    registered_address: AddressPayload
    employment: EmploymentPayload


@dataclass(frozen=True)
class DraftEmployeeCreateResult:
    employee_id: int
    tenant_id: int
    employment_status: str = "draft"
    is_active: int = 0
    created_sections: tuple[str, ...] = ("root", "personal", "registered_address", "employment")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _mapping(value: object, field: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise EmployeeValidationError(
            f"{field} wajib berupa object.",
            details={"field": field},
        )
    return value


def _reject_unknown_fields(payload: Mapping[str, Any], allowed: set[str], field: str) -> None:
    unknown = sorted(str(key) for key in payload.keys() if str(key) not in allowed)
    if unknown:
        raise EmployeeValidationError(
            "Field create employee tidak didukung.",
            details={"field": field, "unknown_fields": unknown},
        )


def _required_text(value: object, field: str, *, minimum: int = 1, maximum: int) -> str:
    text = clean_text(value)
    if text is None:
        raise EmployeeValidationError(f"{field} wajib diisi.", details={"field": field})
    if len(text) < minimum or len(text) > maximum:
        raise EmployeeValidationError(
            f"{field} di luar panjang yang diizinkan.",
            details={"field": field, "minimum": minimum, "maximum": maximum},
        )
    return text


def _optional_text(value: object, field: str, *, maximum: int) -> str | None:
    text = clean_text(value)
    if text is not None and len(text) > maximum:
        raise EmployeeValidationError(
            f"{field} melebihi panjang maksimum.",
            details={"field": field, "maximum": maximum},
        )
    return text


def normalize_employee_phone(value: object, field: str = "primary_phone", *, required: bool = True) -> str | None:
    text = clean_text(value)
    if text is None:
        if required:
            raise EmployeeValidationError(f"{field} wajib diisi.", details={"field": field})
        return None
    if re.search(r"[A-Za-z]", text) or not re.fullmatch(r"[+0-9().\-\s]+", text):
        raise EmployeeValidationError(f"{field} tidak valid.", details={"field": field})
    normalized = re.sub(r"\D", "", text)
    if len(normalized) < 8 or len(normalized) > 20:
        raise EmployeeValidationError(
            f"{field} tidak valid.",
            details={"field": field, "minimum_digits": 8, "maximum_digits": 20},
        )
    return normalized


def validate_draft_employee_create_command(payload: Mapping[str, Any]) -> DraftEmployeeCreateCommand:
    source = _mapping(payload, "employee")
    _reject_unknown_fields(source, _ROOT_FIELDS, "employee")

    employee_number = _required_text(source.get("employee_number"), "employee_number", maximum=64)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", employee_number):
        raise EmployeeValidationError(
            "employee_number mengandung karakter yang tidak diizinkan.",
            details={"field": "employee_number"},
        )
    full_name = _required_text(source.get("full_name"), "full_name", minimum=2, maximum=200)
    work_email = normalize_email(source.get("work_email"))
    if work_email is None:
        raise EmployeeValidationError("work_email wajib diisi.", details={"field": "work_email"})
    if len(work_email) > 320:
        raise EmployeeValidationError(
            "work_email melebihi panjang maksimum.",
            details={"field": "work_email", "maximum": 320},
        )
    primary_phone = normalize_employee_phone(source.get("primary_phone"), "primary_phone")
    if primary_phone is None:  # Defensive typing guard; required=True already raises.
        raise EmployeeValidationError("primary_phone wajib diisi.", details={"field": "primary_phone"})

    personal_payload = {
        "gender": source.get("gender"),
        "marital_status": source.get("marital_status"),
        "birth_place": _optional_text(source.get("birth_place"), "birth_place", maximum=200),
        "birth_date": source.get("birth_date"),
        "religion": _optional_text(source.get("religion"), "religion", maximum=100),
        "blood_type": source.get("blood_type"),
        "nationality": _optional_text(source.get("nationality"), "nationality", maximum=100),
        "personal_email": source.get("personal_email"),
        "primary_phone": primary_phone,
        "secondary_phone": normalize_employee_phone(
            source.get("secondary_phone"), "secondary_phone", required=False
        ),
    }
    personal = validate_personal_profile(personal_payload)
    if not personal.gender:
        raise EmployeeValidationError("gender wajib diisi.", details={"field": "gender"})
    if not personal.marital_status:
        raise EmployeeValidationError("marital_status wajib diisi.", details={"field": "marital_status"})
    if personal.personal_email and len(personal.personal_email) > 320:
        raise EmployeeValidationError(
            "personal_email melebihi panjang maksimum.",
            details={"field": "personal_email", "maximum": 320},
        )

    address_source = _mapping(source.get("registered_address"), "registered_address")
    _reject_unknown_fields(address_source, _ADDRESS_FIELDS, "registered_address")
    if address_source.get("address_type", "registered") != "registered":
        raise EmployeeValidationError(
            "Alamat Phase 1 wajib bertipe registered.",
            details={"field": "registered_address.address_type"},
        )
    if address_source.get("is_primary", True) is not True:
        raise EmployeeValidationError(
            "Alamat registered Phase 1 wajib primary.",
            details={"field": "registered_address.is_primary"},
        )
    if address_source.get("is_same_as_registered", False) is not False:
        raise EmployeeValidationError(
            "Alamat registered tidak boleh menandai dirinya sebagai salinan.",
            details={"field": "registered_address.is_same_as_registered"},
        )
    address_line = _required_text(
        address_source.get("address_line"),
        "registered_address.address_line",
        maximum=1000,
    )
    address_payload = {
        "address_type": "registered",
        "address_line": address_line,
        "province": _optional_text(address_source.get("province"), "registered_address.province", maximum=150),
        "city": _optional_text(address_source.get("city"), "registered_address.city", maximum=150),
        "district": _optional_text(address_source.get("district"), "registered_address.district", maximum=150),
        "subdistrict": _optional_text(address_source.get("subdistrict"), "registered_address.subdistrict", maximum=150),
        "postal_code": address_source.get("postal_code"),
        "is_primary": True,
        "is_same_as_registered": False,
    }
    registered_address = validate_address(address_payload)

    employment_payload = {
        "employment_status": "draft",
        "employment_type": source.get("employment_type"),
        "join_date": source.get("join_date"),
        "probation_start_date": source.get("probation_start_date"),
        "probation_end_date": source.get("probation_end_date"),
        "permanent_date": source.get("permanent_date"),
        "work_email": work_email,
        "work_phone": normalize_employee_phone(source.get("work_phone"), "work_phone", required=False),
        "project_or_division_name": _optional_text(
            source.get("project_or_division_name"),
            "project_or_division_name",
            maximum=255,
        ),
        "department_name": _optional_text(source.get("department_name"), "department_name", maximum=255),
        "department_id": source.get("department_id"),
        "organization_unit_id": source.get("organization_unit_id"),
        "position_name": _optional_text(source.get("position_name"), "position_name", maximum=255),
        "position_id": source.get("position_id"),
        "job_level_name": _optional_text(source.get("job_level_name"), "job_level_name", maximum=255),
        "job_level_id": source.get("job_level_id"),
    }
    employment = validate_employment(employment_payload)
    return DraftEmployeeCreateCommand(
        employee_number=employee_number,
        full_name=full_name,
        work_email=work_email,
        primary_phone=primary_phone,
        personal=personal,
        registered_address=registered_address,
        employment=employment,
    )


def _revalidate_draft_command(command: DraftEmployeeCreateCommand) -> DraftEmployeeCreateCommand:
    personal = asdict(command.personal)
    address = asdict(command.registered_address)
    employment = asdict(command.employment)
    return validate_draft_employee_create_command(
        {
            "employee_number": command.employee_number,
            "full_name": command.full_name,
            "work_email": command.work_email,
            "primary_phone": command.primary_phone,
            "gender": personal.get("gender"),
            "marital_status": personal.get("marital_status"),
            "birth_place": personal.get("birth_place"),
            "birth_date": personal.get("birth_date"),
            "religion": personal.get("religion"),
            "blood_type": personal.get("blood_type"),
            "nationality": personal.get("nationality"),
            "personal_email": personal.get("personal_email"),
            "secondary_phone": personal.get("secondary_phone"),
            "employment_type": employment.get("employment_type"),
            "join_date": employment.get("join_date"),
            "probation_start_date": employment.get("probation_start_date"),
            "probation_end_date": employment.get("probation_end_date"),
            "permanent_date": employment.get("permanent_date"),
            "work_phone": employment.get("work_phone"),
            "project_or_division_name": employment.get("project_or_division_name"),
            "department_name": employment.get("department_name"),
            "department_id": employment.get("department_id"),
            "organization_unit_id": employment.get("organization_unit_id"),
            "position_name": employment.get("position_name"),
            "position_id": employment.get("position_id"),
            "job_level_name": employment.get("job_level_name"),
            "job_level_id": employment.get("job_level_id"),
            "registered_address": address,
        }
    )


class _DraftCreatePermissionChecker(EmployeePermissionChecker):
    """Limits add permission elevation to this already-authorized create operation."""

    def __init__(self, authorized_actor: EmployeeActor, tenant_id: int):
        self.authorized_actor = authorized_actor
        self.tenant_id = tenant_id

    def _assert_authorized(self, actor: Any, employee_tenant_id: int | None) -> EmployeeActor:
        normalized = EmployeeActor.from_obj(actor)
        if normalized.user_id != self.authorized_actor.user_id:
            raise EmployeeServiceForbidden("Actor create employee tidak konsisten.")
        if employee_tenant_id is not None and int(employee_tenant_id) != self.tenant_id:
            raise EmployeeServiceForbidden("Employee berada di tenant berbeda.")
        return self.authorized_actor

    def assert_can_view(self, actor: Any, *, employee_tenant_id: int | None = None) -> EmployeeActor:
        return self._assert_authorized(actor, employee_tenant_id)

    def assert_can_manage(self, actor: Any, *, employee_tenant_id: int | None = None) -> EmployeeActor:
        return self._assert_authorized(actor, employee_tenant_id)


class EmployeeCreateCoordinator:
    """Creates one draft Employee aggregate inside a caller-owned transaction."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        *,
        failure_hook: Callable[[str, int | None], None] | None = None,
    ):
        self.conn = conn
        self.failure_hook = failure_hook

    def create_draft(
        self,
        actor: Any,
        *,
        tenant_id: int,
        payload: Mapping[str, Any] | DraftEmployeeCreateCommand,
    ) -> DraftEmployeeCreateResult:
        if not self.conn.in_transaction:
            raise EmployeeCreateInvariantError(
                "Create draft employee membutuhkan transaksi aktif milik caller.",
                details={"requirement": "caller_owned_transaction"},
            )
        self._assert_schema_ready()
        actor_user = self._authorize_actor(actor, tenant_id)
        self._assert_tenant_ready(tenant_id)
        command = (
            _revalidate_draft_command(payload)
            if isinstance(payload, DraftEmployeeCreateCommand)
            else validate_draft_employee_create_command(payload)
        )
        self._assert_no_conflict(command, tenant_id)

        checker = _DraftCreatePermissionChecker(actor_user, tenant_id)
        service_actions: list[str] = []

        def record_action(event: dict) -> None:
            action = str(event.get("action") or "").strip()
            if action:
                service_actions.append(action)

        current_step = "root"
        try:
            employee_id = self._insert_root(actor_user, tenant_id, command)
            self._after_step("root", employee_id)

            current_step = "personal"
            PersonalProfileService(
                self.conn,
                permission_checker=checker,
                audit_hook=record_action,
            ).update_profile(actor_user, employee_id, asdict(command.personal))
            self._after_step("personal", employee_id)

            current_step = "address"
            AddressService(
                self.conn,
                permission_checker=checker,
                audit_hook=record_action,
            ).upsert_address(actor_user, employee_id, asdict(command.registered_address))
            self._after_step("address", employee_id)

            current_step = "employment"
            EmploymentService(
                self.conn,
                permission_checker=checker,
                audit_hook=record_action,
            ).update_employment(actor_user, employee_id, asdict(command.employment))
            self._after_step("employment", employee_id)

            current_step = "audit"
            self._insert_atomic_audit(actor, actor_user, tenant_id, employee_id, service_actions)
            self._after_step("audit", employee_id)
        except sqlite3.IntegrityError as exc:
            conflict_field = self._integrity_conflict_field(exc)
            if conflict_field != "employee_identity":
                raise EmployeeCreateConflict(
                    "Identitas employee sudah digunakan.",
                    details={"field": conflict_field, "scope": "create_only"},
                ) from exc
            raise EmployeeCreateInvariantError(
                "Penyimpanan aggregate Employee draft gagal.",
                details={"stage": current_step},
            ) from exc
        except sqlite3.DatabaseError as exc:
            raise EmployeeCreateInvariantError(
                "Penyimpanan aggregate Employee draft gagal.",
                details={"stage": current_step},
            ) from exc

        return DraftEmployeeCreateResult(employee_id=employee_id, tenant_id=tenant_id)

    def _authorize_actor(self, actor: Any, tenant_id: int) -> EmployeeActor:
        try:
            target_tenant_id = int(tenant_id)
        except (TypeError, ValueError) as exc:
            raise EmployeeValidationError("Tenant target tidak valid.", details={"field": "tenant_id"}) from exc
        if target_tenant_id <= 0:
            raise EmployeeValidationError("Tenant target tidak valid.", details={"field": "tenant_id"})
        normalized = EmployeeActor.from_obj(actor)
        role = normalized.role.strip().lower()
        if normalized.user_id is None:
            raise EmployeeServiceForbidden("Actor create employee tidak valid.")
        if role not in EMPLOYEE_CREATE_GLOBAL_ROLES and not normalized.has_any(EMPLOYEE_CREATE_PERMISSIONS):
            raise EmployeeServiceForbidden("Role tidak memiliki permission untuk membuat employee.")
        if role not in EMPLOYEE_CREATE_GLOBAL_ROLES:
            if normalized.tenant_id is None or int(normalized.tenant_id) != target_tenant_id:
                raise EmployeeServiceForbidden("Akses create employee di luar tenant tidak diizinkan.")
        elif normalized.tenant_id is not None and int(normalized.tenant_id) != target_tenant_id:
            raise EmployeeServiceForbidden("Target tenant tidak konsisten dengan session actor.")
        return EmployeeActor(
            user_id=normalized.user_id,
            role=role,
            tenant_id=target_tenant_id,
            permissions=normalized.permissions,
        )

    def _assert_tenant_ready(self, tenant_id: int) -> None:
        row = self.conn.execute("SELECT id, status FROM tenants WHERE id = ? LIMIT 1", (int(tenant_id),)).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Tenant tidak ditemukan.", details={"resource": "tenant"})
        status = str(row["status"] or "active").strip().lower()
        if status != "active":
            raise EmployeeServiceForbidden("Tenant tidak aktif untuk create employee.")

    def _assert_schema_ready(self) -> None:
        tables = {
            str(row[0])
            for row in self.conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
        }
        missing_tables = sorted(_REQUIRED_TABLES - tables)
        if missing_tables:
            raise EmployeeCreateInvariantError(
                "Schema Employee draft create belum siap.",
                details={"missing_tables": missing_tables},
            )
        employee_columns = {
            str(row[1]) for row in self.conn.execute("PRAGMA table_info(employees)").fetchall()
        }
        missing_columns = sorted(_REQUIRED_EMPLOYEE_COLUMNS - employee_columns)
        if missing_columns:
            raise EmployeeCreateInvariantError(
                "Schema root Employee draft create belum siap.",
                details={"missing_columns": missing_columns},
            )

    def _assert_no_conflict(self, command: DraftEmployeeCreateCommand, tenant_id: int) -> None:
        email_row = self.conn.execute(
            "SELECT 1 FROM employees WHERE tenant_id = ? AND lower(email) = lower(?) LIMIT 1",
            (int(tenant_id), command.work_email),
        ).fetchone()
        if email_row:
            self._raise_conflict("work_email", "tenant_employee")
        if self._table_exists("users"):
            user_row = self.conn.execute(
                "SELECT 1 FROM users WHERE tenant_id = ? AND lower(email) = lower(?) LIMIT 1",
                (int(tenant_id), command.work_email),
            ).fetchone()
            if user_row:
                self._raise_conflict("work_email", "tenant_auth")

        number_row = self.conn.execute(
            """
            SELECT 1 FROM employees
            WHERE tenant_id = ?
              AND (nik = ? OR employee_number = ?)
            LIMIT 1
            """,
            (int(tenant_id), command.employee_number, command.employee_number),
        ).fetchone()
        if number_row:
            self._raise_conflict("employee_number", "tenant_employee")
        employment_row = self.conn.execute(
            """
            SELECT 1 FROM employee_employments
            WHERE tenant_id = ? AND employee_number = ?
            LIMIT 1
            """,
            (int(tenant_id), command.employee_number),
        ).fetchone()
        if employment_row:
            self._raise_conflict("employee_number", "tenant_employment")
        if self._table_exists("employee_nip_reservations"):
            reservation = self.conn.execute(
                """
                SELECT 1
                FROM employee_nip_reservations r
                LEFT JOIN employees e ON e.id = r.employee_id
                WHERE r.nip = ?
                  AND (r.employee_id IS NULL OR e.tenant_id = ?)
                LIMIT 1
                """,
                (command.employee_number, int(tenant_id)),
            ).fetchone()
            if reservation:
                self._raise_conflict("employee_number", "nip_reservation")

        rows = self.conn.execute(
            """
            SELECT no_hp FROM employees
            WHERE tenant_id = ? AND no_hp IS NOT NULL AND trim(no_hp) != ''
            """,
            (int(tenant_id),),
        ).fetchall()
        for row in rows:
            existing = re.sub(r"\D", "", str(row["no_hp"] or ""))
            if existing and existing == command.primary_phone:
                self._raise_conflict("primary_phone", "tenant_employee")

    def _insert_root(
        self,
        actor: EmployeeActor,
        tenant_id: int,
        command: DraftEmployeeCreateCommand,
    ) -> int:
        address = command.registered_address
        personal = command.personal
        employment = command.employment
        values_by_column: dict[str, Any] = {
            "nik": command.employee_number,
            "name": command.full_name,
            "email": command.work_email,
            "no_hp": command.primary_phone,
            "address": address.address_line,
            "gender": personal.gender,
            "status_nikah": personal.marital_status,
            "notes": None,
            "is_active": 0,
            "site_id": None,
            "client_id": None,
            "branch_id": None,
            "tenant_id": int(tenant_id),
            "place_of_birth": personal.birth_place,
            "date_of_birth": personal.birth_date,
            "religion": personal.religion,
            "blood_type": personal.blood_type,
            "nationality": personal.nationality,
            "province": address.province,
            "city": address.city,
            "district": address.district,
            "village": address.subdistrict,
            "postal_code": address.postal_code,
            "employee_number": command.employee_number,
            "full_name": command.full_name,
            "first_join_date": employment.join_date,
            "created_by_user_id": actor.user_id,
            "updated_by_user_id": actor.user_id,
        }
        available = {
            str(row[1]) for row in self.conn.execute("PRAGMA table_info(employees)").fetchall()
        }
        columns = [column for column in values_by_column if column in available]
        placeholders = ", ".join("?" for _ in columns)
        cursor = self.conn.execute(
            f"""
            INSERT INTO employees ({', '.join(columns)}, created_at, updated_at)
            VALUES ({placeholders}, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            tuple(values_by_column[column] for column in columns),
        )
        return int(cursor.lastrowid)

    def _insert_atomic_audit(
        self,
        raw_actor: Any,
        actor: EmployeeActor,
        tenant_id: int,
        employee_id: int,
        service_actions: list[str],
    ) -> None:
        getter = raw_actor.get if isinstance(raw_actor, Mapping) else lambda key, default=None: getattr(raw_actor, key, default)
        actor_email = clean_text(getter("email", None)) or f"user:{actor.user_id}"
        details = {
            "source": "employee_create_coordinator",
            "tenant_id": int(tenant_id),
            "employment_status": "draft",
            "is_active": 0,
            "created_sections": ["root", "personal", "registered_address", "employment"],
            "service_actions": sorted(set(service_actions)),
        }
        after = {
            "employee_id": employee_id,
            "tenant_id": int(tenant_id),
            "employment_status": "draft",
            "is_active": 0,
        }
        details_json = json.dumps(details, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
        after_json = json.dumps(after, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
        self.conn.execute(
            """
            INSERT INTO audit_logs (
                entity_type, entity_id, action, actor_email, actor_user_id,
                tenant_id, actor_role, summary, details_json, before_json,
                after_json, created_at
            ) VALUES (
                'employee', ?, 'EMPLOYEE_DRAFT_CREATE', ?, ?, ?, ?,
                'Employee draft dibuat melalui canonical coordinator.', ?, NULL, ?,
                CURRENT_TIMESTAMP
            )
            """,
            (
                employee_id,
                actor_email,
                actor.user_id,
                int(tenant_id),
                actor.role,
                details_json,
                after_json,
            ),
        )
        if self._table_exists("logs"):
            self.conn.execute(
                """
                INSERT INTO logs (
                    user_id, user_email, action, timestamp, entity_type,
                    entity_id, details_json
                ) VALUES (?, ?, 'EMPLOYEE_DRAFT_CREATE', CURRENT_TIMESTAMP,
                          'employee', ?, ?)
                """,
                (actor.user_id, actor_email, employee_id, details_json),
            )

    def _table_exists(self, table: str) -> bool:
        return bool(
            self.conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ? LIMIT 1",
                (table,),
            ).fetchone()
        )

    def _after_step(self, step: str, employee_id: int | None) -> None:
        if self.failure_hook:
            self.failure_hook(step, employee_id)

    @staticmethod
    def _raise_conflict(field: str, scope: str) -> None:
        raise EmployeeCreateConflict(
            "Identitas employee sudah digunakan.",
            details={"field": field, "scope": scope, "soft_deleted_included": True},
        )

    @staticmethod
    def _integrity_conflict_field(exc: sqlite3.IntegrityError) -> str:
        message = str(exc).lower()
        if "email" in message:
            return "work_email"
        if "phone" in message or "no_hp" in message:
            return "primary_phone"
        if "employee_number" in message or "nik" in message:
            return "employee_number"
        return "employee_identity"
