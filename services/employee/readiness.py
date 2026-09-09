from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from datetime import date
from typing import Any, Callable

from .errors import (
    EmployeeReadinessConflict,
    EmployeeServiceNotFound,
    EmployeeValidationError,
)
from .permissions import EmployeePermissionChecker


AuditHook = Callable[[dict], None]

EMPLOYEE_COMPLETENESS_THRESHOLD = 40
EMPLOYEE_COMPLETENESS_SECTIONS = (
    "personal",
    "employment",
    "education_experience",
    "payroll_finance",
    "legal_compliance",
    "additional_information",
)
EMPLOYEE_ACTIVATION_STATUSES = {"active", "probation", "contract", "permanent"}
EMPLOYEE_CRITICAL_FIELDS = (
    "tenant_id",
    "employee_number",
    "full_name",
    "canonical_email",
    "primary_phone",
    "primary_registered_address",
    "join_date",
    "department_id",
    "position_id",
)


def _noop_audit(_: dict) -> None:
    return None


def _present(value: object) -> bool:
    return bool(str(value or "").strip())


def _valid_employee_email(value: object) -> bool:
    email = str(value or "").strip().lower()
    if not email or email.endswith("@example.invalid"):
        return False
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email))


class EmployeeReadinessService:
    """Canonical, side-effect-free Employee readiness plus explicit activation."""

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

    def evaluate(self, actor: Any, employee_id: int) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        self.permission_checker.assert_can_view(actor, employee_tenant_id=tenant_id)
        return self._snapshot(employee_id)

    def list_assignment_candidates(
        self,
        actor: Any,
        *,
        tenant_id: int | None,
    ) -> list[dict]:
        self.permission_checker.assert_can_view(actor, employee_tenant_id=tenant_id)
        active_employee_ids, active_legacy_accounts = self._active_assignment_identities(
            tenant_id=tenant_id,
        )
        query = """
            SELECT
                e.id AS employee_id,
                e.tenant_id,
                COALESCE(NULLIF(e.full_name, ''), NULLIF(e.name, '')) AS full_name,
                COALESCE(
                    (SELECT NULLIF(ee.employee_number, '')
                     FROM employee_employments ee
                     WHERE ee.employee_id=e.id AND ee.deleted_at IS NULL
                     ORDER BY ee.id DESC LIMIT 1),
                    NULLIF(e.employee_number, ''),
                    NULLIF(e.nik, '')
                ) AS employee_number,
                (SELECT NULLIF(trim(ee.project_or_division_name), '')
                 FROM employee_employments ee
                 WHERE ee.employee_id=e.id AND ee.deleted_at IS NULL
                 ORDER BY ee.id DESC LIMIT 1) AS project_or_division_name,
                (SELECT NULLIF(trim(ee.join_date), '')
                 FROM employee_employments ee
                 WHERE ee.employee_id=e.id AND ee.deleted_at IS NULL
                 ORDER BY ee.id DESC LIMIT 1) AS join_date,
                lower(trim(COALESCE(
                    (SELECT NULLIF(ee.work_email, '')
                     FROM employee_employments ee
                     WHERE ee.employee_id=e.id AND ee.deleted_at IS NULL
                     ORDER BY ee.id DESC LIMIT 1),
                    NULLIF(e.email, '')
                ))) AS canonical_email,
                t.name AS tenant_name
            FROM employees e
            LEFT JOIN tenants t ON t.id=e.tenant_id
            WHERE e.deleted_at IS NULL
        """
        params: list[object] = []
        if tenant_id is not None:
            query += " AND e.tenant_id = ?"
            params.append(int(tenant_id))
        query += " ORDER BY lower(COALESCE(NULLIF(e.full_name, ''), NULLIF(e.name, ''))), e.id"
        rows = self.conn.execute(query, tuple(params)).fetchall()
        candidates: list[dict] = []
        for row in rows:
            identity = dict(row)
            canonical_email = str(identity.pop("canonical_email", "") or "").strip().lower()
            employee_id = int(identity["employee_id"])
            employee_tenant_id = identity.get("tenant_id")
            has_active_assignment = employee_id in active_employee_ids or (
                employee_tenant_id is not None
                and canonical_email
                and (int(employee_tenant_id), canonical_email) in active_legacy_accounts
            )
            readiness = self._snapshot(employee_id)
            exclusion_reasons = list(readiness["assignment_blockers"])
            if not readiness["assignment_eligible"]:
                status = str(readiness["employment_status"] or "draft")
                if status == "draft":
                    exclusion_reasons.append(
                        {
                            "code": "employee_not_activated",
                            "field": "employment_status",
                            "message": "Employee masih Draft dan harus diaktifkan secara eksplisit.",
                        }
                    )
                elif not readiness["root_is_active"]:
                    exclusion_reasons.append(
                        {
                            "code": "employee_root_inactive",
                            "field": "root_is_active",
                            "message": "Employee belum aktif pada Employee Master.",
                        }
                    )
            if has_active_assignment:
                exclusion_reasons.append(
                    {
                        "code": "employee_already_has_active_assignment",
                        "field": "employee_id",
                        "message": "Employee sudah memiliki Assignment aktif atau terjadwal.",
                    }
                )
            candidates.append(
                {
                    **identity,
                    "employment_status": readiness["employment_status"],
                    "root_is_active": readiness["root_is_active"],
                    "completeness": readiness["completeness"],
                    "account": readiness["account"],
                    "assignment_eligible": readiness["assignment_eligible"],
                    "assignment_available": bool(
                        readiness["assignment_eligible"] and not has_active_assignment
                    ),
                    "has_active_assignment": has_active_assignment,
                    "needs_attention": readiness["needs_attention"],
                    "exclusion_reasons": exclusion_reasons,
                    "readiness_version": readiness["readiness_version"],
                }
            )
        return candidates

    def assert_assignment_available(self, actor: Any, employee_id: int) -> dict:
        readiness = self.assert_assignment_eligible(actor, employee_id)
        identity = self.conn.execute(
            """
            SELECT
                e.tenant_id,
                lower(trim(COALESCE(
                    (SELECT NULLIF(ee.work_email, '')
                     FROM employee_employments ee
                     WHERE ee.employee_id=e.id AND ee.deleted_at IS NULL
                     ORDER BY ee.id DESC LIMIT 1),
                    NULLIF(e.email, '')
                ))) AS canonical_email
            FROM employees e
            WHERE e.id=?
            """,
            (employee_id,),
        ).fetchone()
        tenant_id = identity["tenant_id"] if identity else None
        canonical_email = str(identity["canonical_email"] or "").strip().lower() if identity else ""
        active_employee_ids, active_legacy_accounts = self._active_assignment_identities(
            tenant_id=int(tenant_id) if tenant_id is not None else None,
        )
        has_active_assignment = employee_id in active_employee_ids or (
            tenant_id is not None
            and canonical_email
            and (int(tenant_id), canonical_email) in active_legacy_accounts
        )
        if has_active_assignment:
            raise EmployeeValidationError(
                "Employee sudah memiliki Assignment aktif atau terjadwal.",
                details={
                    "field": "employee_id",
                    "employee_id": employee_id,
                    "code": "employee_already_has_active_assignment",
                    "required_action": "end_or_update_existing_assignment",
                },
            )
        return readiness

    def _active_assignment_identities(
        self,
        *,
        tenant_id: int | None,
    ) -> tuple[set[int], set[tuple[int, str]]]:
        if not self.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='assignments'"
        ).fetchone():
            return set(), set()
        query = """
            SELECT
                a.employee_id,
                a.tenant_id,
                u.tenant_id AS user_tenant_id,
                u.role AS user_role,
                lower(trim(u.email)) AS user_email
            FROM assignments a
            LEFT JOIN users u ON u.id=a.employee_user_id
            WHERE upper(COALESCE(a.status, 'ACTIVE'))='ACTIVE'
              AND (a.end_date IS NULL OR trim(a.end_date)='' OR a.end_date>=?)
        """
        params: list[object] = [date.today().isoformat()]
        if tenant_id is not None:
            query += " AND a.tenant_id=?"
            params.append(int(tenant_id))
        rows = self.conn.execute(query, tuple(params)).fetchall()
        employee_ids: set[int] = set()
        legacy_accounts: set[tuple[int, str]] = set()
        for row in rows:
            if row["employee_id"] is not None:
                employee_ids.add(int(row["employee_id"]))
                continue
            assignment_tenant_id = row["tenant_id"]
            user_tenant_id = row["user_tenant_id"]
            user_email = str(row["user_email"] or "").strip().lower()
            if (
                assignment_tenant_id is not None
                and user_tenant_id is not None
                and int(assignment_tenant_id) == int(user_tenant_id)
                and str(row["user_role"] or "").lower() == "employee"
                and user_email
            ):
                legacy_accounts.add((int(assignment_tenant_id), user_email))
        return employee_ids, legacy_accounts

    def assert_assignment_eligible(self, actor: Any, employee_id: int) -> dict:
        readiness = self.evaluate(actor, employee_id)
        if not readiness["assignment_eligible"]:
            raise EmployeeValidationError(
                "Employee belum eligible untuk Assignment baru.",
                details={
                    "field": "employee_id",
                    "employee_id": employee_id,
                    "employment_status": readiness["employment_status"],
                    "completeness": readiness["completeness"],
                    "blockers": readiness["assignment_blockers"],
                    "required_action": "review_employee_readiness",
                },
            )
        return readiness

    def activate(
        self,
        actor: Any,
        employee_id: int,
        *,
        target_status: object,
        expected_readiness_version: object,
        reason: object = None,
    ) -> dict:
        tenant_id = self._employee_tenant_id(employee_id)
        actor_user = self.permission_checker.assert_can_manage(
            actor,
            employee_tenant_id=tenant_id,
        )
        before = self._snapshot(employee_id)
        expected_version = str(expected_readiness_version or "").strip()
        if not expected_version:
            raise EmployeeReadinessConflict(
                "Versi readiness wajib dikirim. Muat ulang data Employee sebelum aktivasi.",
                details={"field": "expected_readiness_version", "required_action": "reload"},
            )
        if expected_version != before["readiness_version"]:
            raise EmployeeReadinessConflict(
                "Data Employee berubah sejak readiness diperiksa. Muat ulang lalu ulangi aktivasi.",
                details={
                    "field": "expected_readiness_version",
                    "required_action": "reload",
                    "current_readiness_version": before["readiness_version"],
                },
            )

        normalized_target = str(target_status or "active").strip().lower()
        if normalized_target not in EMPLOYEE_ACTIVATION_STATUSES:
            raise EmployeeValidationError(
                "Target status aktivasi tidak valid.",
                details={
                    "field": "target_status",
                    "allowed": sorted(EMPLOYEE_ACTIVATION_STATUSES),
                },
            )
        if before["root_is_active"] and before["employment_status"] in EMPLOYEE_ACTIVATION_STATUSES:
            if before["employment_status"] != normalized_target:
                raise EmployeeValidationError(
                    "Employee sudah aktif. Perubahan status operasional wajib melalui flow lifecycle yang sesuai.",
                    details={
                        "field": "target_status",
                        "employment_status": before["employment_status"],
                        "required_flow": "employee_movement",
                    },
                )
            return {
                "changed": False,
                "status": "already_active",
                "employee_id": employee_id,
                "readiness": before,
                "side_effects": self._side_effect_counts(employee_id),
            }
        if not before["ready_for_activation"]:
            raise EmployeeValidationError(
                "Employee belum memenuhi syarat aktivasi.",
                details={
                    "field": "activation_readiness",
                    "completeness": before["completeness"],
                    "blockers": before["blockers"],
                },
            )

        current_status = before["employment_status"]
        employment_update = self.conn.execute(
            """
            UPDATE employee_employments
            SET employment_status = ?,
                updated_at = CURRENT_TIMESTAMP,
                updated_by_user_id = ?
            WHERE employee_id = ?
              AND deleted_at IS NULL
              AND lower(COALESCE(employment_status, '')) = ?
            """,
            (normalized_target, actor_user.user_id, employee_id, current_status),
        )
        if int(employment_update.rowcount or 0) != 1:
            raise EmployeeReadinessConflict(
                "Status Employment berubah selama aktivasi. Muat ulang dan coba kembali.",
                details={"required_action": "reload"},
            )
        employee_update = self.conn.execute(
            """
            UPDATE employees
            SET is_active = 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND deleted_at IS NULL AND COALESCE(is_active, 0) = ?
            """,
            (employee_id, int(before["root_is_active"])),
        )
        if int(employee_update.rowcount or 0) != 1:
            raise EmployeeReadinessConflict(
                "Root Employee berubah selama aktivasi. Muat ulang dan coba kembali.",
                details={"required_action": "reload"},
            )

        after = self._snapshot(employee_id)
        history_before = self._history_snapshot(before)
        history_after = self._history_snapshot(after)
        reason_text = str(reason or "").strip()[:500] or None
        if reason_text:
            history_after["activation_reason"] = reason_text
        self.conn.execute(
            """
            INSERT INTO employee_employment_histories (
                employee_id, employment_id, change_type, before_json,
                after_json, changed_by_user_id, changed_at
            ) VALUES (?, ?, 'employee_activation', ?, ?, ?, CURRENT_TIMESTAMP)
            """,
            (
                employee_id,
                after["employment_id"],
                json.dumps(history_before, sort_keys=True),
                json.dumps(history_after, sort_keys=True),
                actor_user.user_id,
            ),
        )
        self.audit_hook(
            {
                "entity_type": "employee",
                "entity_id": employee_id,
                "action": "employee_activation",
                "actor_user_id": actor_user.user_id,
                "before": history_before,
                "after": history_after,
            }
        )
        return {
            "changed": True,
            "status": "activated",
            "employee_id": employee_id,
            "readiness": after,
            "side_effects": self._side_effect_counts(employee_id),
        }

    def _employee_tenant_id(self, employee_id: int) -> int | None:
        row = self.conn.execute(
            "SELECT tenant_id FROM employees WHERE id = ? AND deleted_at IS NULL",
            (employee_id,),
        ).fetchone()
        if not row:
            raise EmployeeServiceNotFound(
                "Employee tidak ditemukan.",
                details={"employee_id": employee_id},
            )
        value = row["tenant_id"]
        return int(value) if value is not None else None

    def _snapshot(self, employee_id: int) -> dict:
        row = self.conn.execute(
            """
            SELECT
                e.id AS employee_id,
                e.tenant_id AS root_tenant_id,
                e.is_active AS root_is_active,
                e.updated_at AS employee_updated_at,
                COALESCE(NULLIF(ee.employee_number, ''), NULLIF(e.employee_number, ''), NULLIF(e.nik, '')) AS employee_number,
                COALESCE(NULLIF(e.full_name, ''), NULLIF(e.name, '')) AS full_name,
                COALESCE(NULLIF(ee.work_email, ''), NULLIF(e.email, '')) AS canonical_email,
                COALESCE(NULLIF(pp.primary_phone, ''), NULLIF(e.no_hp, '')) AS primary_phone,
                pp.gender AS gender,
                ee.id AS employment_id,
                ee.tenant_id AS employment_tenant_id,
                lower(COALESCE(NULLIF(ee.employment_status, ''), 'draft')) AS employment_status,
                ee.join_date,
                ee.department_id,
                ee.position_id,
                ee.updated_at AS employment_updated_at,
                (SELECT COUNT(*) FROM employee_addresses x
                  WHERE x.employee_id=e.id AND x.deleted_at IS NULL) AS address_count,
                (SELECT COUNT(*) FROM employee_addresses x
                  WHERE x.employee_id=e.id AND x.deleted_at IS NULL
                    AND x.address_type='registered' AND x.is_primary=1
                    AND NULLIF(trim(x.address_line), '') IS NOT NULL) AS primary_registered_address_count,
                (SELECT x.address_line FROM employee_addresses x
                  WHERE x.employee_id=e.id AND x.deleted_at IS NULL
                    AND x.address_type='registered' AND x.is_primary=1
                    AND NULLIF(trim(x.address_line), '') IS NOT NULL
                  ORDER BY x.id LIMIT 1) AS primary_registered_address_value,
                (SELECT COUNT(*) FROM employee_emergency_contacts x
                  WHERE x.employee_id=e.id AND x.deleted_at IS NULL) AS emergency_count,
                (SELECT COUNT(*) FROM employee_educations x
                  WHERE x.employee_id=e.id AND x.deleted_at IS NULL) AS education_count,
                (SELECT COUNT(*) FROM employee_bank_accounts x
                  WHERE x.employee_id=e.id AND x.deleted_at IS NULL AND x.is_primary=1) AS primary_bank_count,
                (SELECT COUNT(*) FROM employee_compliance_records x
                  WHERE x.employee_id=e.id AND x.deleted_at IS NULL) AS compliance_count,
                (SELECT COUNT(*) FROM employee_additional_profiles x
                  WHERE x.employee_id=e.id AND x.deleted_at IS NULL) AS additional_count,
                (SELECT COUNT(*) FROM employee_documents x
                  WHERE x.employee_id=e.id AND x.deleted_at IS NULL) AS document_count
            FROM employees e
            LEFT JOIN employee_personal_profiles pp
              ON pp.employee_id=e.id AND pp.deleted_at IS NULL
            LEFT JOIN employee_employments ee
              ON ee.employee_id=e.id AND ee.deleted_at IS NULL
            WHERE e.id=? AND e.deleted_at IS NULL
            LIMIT 1
            """,
            (employee_id,),
        ).fetchone()
        if not row:
            raise EmployeeServiceNotFound(
                "Employee tidak ditemukan.",
                details={"employee_id": employee_id},
            )
        data = dict(row)
        canonical_email = str(data.get("canonical_email") or "").strip().lower()
        tenant_id = data.get("root_tenant_id")
        tenant_matches = bool(
            tenant_id is not None
            and (
                data.get("employment_tenant_id") is None
                or int(data["employment_tenant_id"]) == int(tenant_id)
            )
        )
        duplicate_email_count = 0
        if canonical_email and tenant_id is not None:
            duplicate_email_count = int(
                self.conn.execute(
                    """
                    SELECT COUNT(*)
                    FROM employees other
                    LEFT JOIN employee_employments other_ee
                      ON other_ee.employee_id=other.id AND other_ee.deleted_at IS NULL
                    WHERE other.deleted_at IS NULL
                      AND other.id <> ?
                      AND COALESCE(other_ee.tenant_id, other.tenant_id) = ?
                      AND lower(COALESCE(NULLIF(other_ee.work_email, ''), NULLIF(other.email, ''), '')) = ?
                    """,
                    (employee_id, int(tenant_id), canonical_email),
                ).fetchone()[0]
            )

        sections = {
            "personal": bool(
                _present(data.get("employee_number"))
                and _present(data.get("full_name"))
                and _present(data.get("gender"))
                and _present(data.get("primary_phone"))
                and int(data.get("address_count") or 0) > 0
                and int(data.get("emergency_count") or 0) > 0
            ),
            "employment": bool(
                _present(data.get("employment_status"))
                and _present(data.get("join_date"))
                and data.get("position_id") is not None
                and data.get("department_id") is not None
            ),
            "education_experience": int(data.get("education_count") or 0) > 0,
            "payroll_finance": int(data.get("primary_bank_count") or 0) > 0,
            "legal_compliance": int(data.get("compliance_count") or 0) > 0,
            "additional_information": bool(
                int(data.get("additional_count") or 0) > 0
                and int(data.get("document_count") or 0) > 0
            ),
        }
        done = sum(1 for complete in sections.values() if complete)
        completeness = {
            "percent": round(done * 100 / len(EMPLOYEE_COMPLETENESS_SECTIONS)),
            "done": done,
            "total": len(EMPLOYEE_COMPLETENESS_SECTIONS),
            "threshold": EMPLOYEE_COMPLETENESS_THRESHOLD,
        }
        critical = {
            "tenant_id": tenant_matches,
            "employee_number": _present(data.get("employee_number")),
            "full_name": _present(data.get("full_name")),
            "canonical_email": _valid_employee_email(canonical_email) and duplicate_email_count == 0,
            "primary_phone": _present(data.get("primary_phone")),
            "primary_registered_address": int(data.get("primary_registered_address_count") or 0) > 0,
            "join_date": _present(data.get("join_date")),
            "department_id": data.get("department_id") is not None,
            "position_id": data.get("position_id") is not None,
        }
        blockers: list[dict] = []
        if completeness["percent"] < EMPLOYEE_COMPLETENESS_THRESHOLD:
            blockers.append(
                {
                    "code": "profile_completeness_below_threshold",
                    "message": "Profile minimal harus melengkapi 3 dari 6 section.",
                }
            )
        for field in EMPLOYEE_CRITICAL_FIELDS:
            if not critical[field]:
                blockers.append(
                    {
                        "code": f"critical_{field}_incomplete",
                        "field": field,
                        "message": f"Field kritis {field.replace('_', ' ')} belum valid.",
                    }
                )
        status = str(data.get("employment_status") or "draft").lower()
        root_is_active = bool(int(data.get("root_is_active") or 0))
        if status not in ({"draft"} | EMPLOYEE_ACTIVATION_STATUSES):
            blockers.append(
                {
                    "code": "employment_status_not_activatable",
                    "field": "employment_status",
                    "message": "Status Employee tidak dapat diaktifkan melalui activation flow.",
                }
            )
        # Profile completeness remains an activation/readiness concern, but it is no
        # longer a blocker for an already active Employee to receive an Assignment.
        assignment_blockers = [
            blocker
            for blocker in blockers
            if blocker.get("code") != "profile_completeness_below_threshold"
        ]
        gates_ready = not blockers
        account = self._account_state(employee_id, tenant_id, canonical_email)
        version_payload = {
            "employee_id": employee_id,
            "tenant_id": tenant_id,
            "root_is_active": root_is_active,
            "employee_updated_at": data.get("employee_updated_at"),
            "employment_id": data.get("employment_id"),
            "employment_status": status,
            "employment_updated_at": data.get("employment_updated_at"),
            "sections": sections,
            "critical": critical,
            "duplicate_email_count": duplicate_email_count,
            "source_counts": {
                key: int(data.get(key) or 0)
                for key in (
                    "address_count",
                    "primary_registered_address_count",
                    "emergency_count",
                    "education_count",
                    "primary_bank_count",
                    "compliance_count",
                    "additional_count",
                    "document_count",
                )
            },
            "critical_value_fingerprints": {
                key: hashlib.sha256(str(value or "").strip().encode("utf-8")).hexdigest()
                for key, value in {
                    "tenant_id": tenant_id,
                    "employee_number": data.get("employee_number"),
                    "full_name": data.get("full_name"),
                    "canonical_email": canonical_email,
                    "primary_phone": data.get("primary_phone"),
                    "primary_registered_address": data.get("primary_registered_address_value"),
                    "join_date": data.get("join_date"),
                    "department_id": data.get("department_id"),
                    "position_id": data.get("position_id"),
                }.items()
            },
        }
        readiness_version = hashlib.sha256(
            json.dumps(version_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        return {
            "employee_id": employee_id,
            "employment_id": int(data["employment_id"]) if data.get("employment_id") is not None else None,
            "employment_status": status,
            "root_is_active": root_is_active,
            "sections": sections,
            "completeness": completeness,
            "critical_fields": critical,
            "critical_fields_complete": all(critical.values()),
            "blockers": blockers,
            "assignment_blockers": assignment_blockers,
            "ready_for_activation": bool(gates_ready and (status == "draft" or not root_is_active)),
            "assignment_eligible": bool(
                not assignment_blockers
                and root_is_active
                and status in EMPLOYEE_ACTIVATION_STATUSES
            ),
            "needs_attention": bool(root_is_active and not gates_ready),
            "account": account,
            "readiness_version": readiness_version,
        }

    def _account_state(self, employee_id: int, tenant_id: object, canonical_email: str) -> dict:
        del employee_id
        if not canonical_email or tenant_id is None:
            return {"status": "not_available", "linked_count": 0, "active": False}
        rows = self.conn.execute(
            """
            SELECT is_active
            FROM users
            WHERE tenant_id=? AND role='employee' AND lower(email)=?
            ORDER BY id
            """,
            (int(tenant_id), canonical_email),
        ).fetchall()
        active_count = sum(1 for row in rows if int(row["is_active"] or 0) == 1)
        if len(rows) > 1:
            status = "ambiguous"
        elif active_count == 1:
            status = "active"
        elif rows:
            status = "inactive"
        else:
            status = "not_available"
        return {"status": status, "linked_count": len(rows), "active": active_count == 1}

    def _side_effect_counts(self, employee_id: int) -> dict:
        snapshot = self._snapshot(employee_id)
        tenant_row = self.conn.execute(
            "SELECT tenant_id, email FROM employees WHERE id=?",
            (employee_id,),
        ).fetchone()
        tenant_id = tenant_row["tenant_id"] if tenant_row else None
        email = str(tenant_row["email"] or "").strip().lower() if tenant_row else ""
        user_count = 0
        assignment_count = 0
        if tenant_id is not None and email:
            user_rows = self.conn.execute(
                "SELECT id FROM users WHERE tenant_id=? AND role='employee' AND lower(email)=?",
                (int(tenant_id), email),
            ).fetchall()
            user_count = len(user_rows)
            if user_rows:
                placeholders = ",".join("?" for _ in user_rows)
                assignment_count = int(
                    self.conn.execute(
                        f"SELECT COUNT(*) FROM assignments WHERE employee_user_id IN ({placeholders})",
                        tuple(int(row["id"]) for row in user_rows),
                    ).fetchone()[0]
                )
        return {
            "user_accounts": user_count,
            "assignments": assignment_count,
            "account_status": snapshot["account"]["status"],
        }

    @staticmethod
    def _history_snapshot(readiness: dict) -> dict:
        return {
            "employment_status": readiness["employment_status"],
            "root_is_active": readiness["root_is_active"],
            "completeness": readiness["completeness"],
            "critical_fields_complete": readiness["critical_fields_complete"],
            "ready_for_activation": readiness["ready_for_activation"],
            "assignment_eligible": readiness["assignment_eligible"],
            "account_status": readiness["account"]["status"],
            "readiness_version": readiness["readiness_version"],
        }
