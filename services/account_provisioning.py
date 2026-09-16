from __future__ import annotations

import hashlib
import json
import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from services.employee.bulk_movement import ensure_employee_bulk_phase_i_schema
from services.employee.bulk_preview import EmployeeBulkPreviewService, LOGIN_ELIGIBLE_STATUSES
from services.employee.errors import (
    EmployeeBulkConflict,
    EmployeeServiceError,
    EmployeeServiceForbidden,
    EmployeeServiceNotFound,
    EmployeeValidationError,
)
from services.employee.permissions import EmployeeActor


ACCOUNT_BATCH_LIMIT = 50
ACCOUNT_PREVIEW_TTL_MINUTES = 30
TEMPORARY_CREDENTIAL_TTL_HOURS = 72
TEMPORARY_CREDENTIAL_LENGTH = 8
_EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
AuditHook = Callable[[dict], None]
PasswordHasher = Callable[[str], str]


def ensure_employee_account_phase_k_schema(conn: sqlite3.Connection) -> None:
    ensure_employee_bulk_phase_i_schema(conn)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS employee_account_provisionings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tenant_id INTEGER NOT NULL,
            employee_id INTEGER NOT NULL UNIQUE,
            user_id INTEGER NOT NULL UNIQUE,
            status TEXT NOT NULL CHECK (status IN ('SETUP_PENDING','READY','DISABLED')),
            credential_version INTEGER NOT NULL DEFAULT 1,
            credential_issued_at TEXT NOT NULL,
            credential_expires_at TEXT NOT NULL,
            created_by_user_id INTEGER NOT NULL,
            updated_by_user_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE RESTRICT,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY (created_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY (updated_by_user_id) REFERENCES users(id) ON DELETE RESTRICT
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS employee_account_credential_issues (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            provisioning_id INTEGER NOT NULL,
            tenant_id INTEGER NOT NULL,
            employee_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            credential_version INTEGER NOT NULL,
            issue_type TEXT NOT NULL CHECK (issue_type IN ('INITIAL','REISSUE')),
            status TEXT NOT NULL CHECK (status IN ('ACTIVE','REVOKED','EXPIRED','CONSUMED')),
            expires_at TEXT NOT NULL,
            issued_by_user_id INTEGER NOT NULL,
            issued_at TEXT NOT NULL,
            revoked_at TEXT,
            revocation_reason TEXT,
            idempotency_key_hash TEXT,
            UNIQUE(provisioning_id,credential_version),
            UNIQUE(tenant_id,issued_by_user_id,employee_id,idempotency_key_hash),
            FOREIGN KEY (provisioning_id) REFERENCES employee_account_provisionings(id) ON DELETE CASCADE,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE RESTRICT,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY (issued_by_user_id) REFERENCES users(id) ON DELETE RESTRICT
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS employee_bulk_account_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_item_id INTEGER NOT NULL UNIQUE,
            provisioning_id INTEGER,
            user_id INTEGER,
            credential_issue_id INTEGER,
            result_payload_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (batch_item_id) REFERENCES employee_bulk_batch_items(id) ON DELETE CASCADE,
            FOREIGN KEY (provisioning_id) REFERENCES employee_account_provisionings(id) ON DELETE RESTRICT,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY (credential_issue_id) REFERENCES employee_account_credential_issues(id) ON DELETE RESTRICT
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_employee_account_provisioning_tenant_status ON employee_account_provisionings(tenant_id,status,updated_at DESC)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_employee_account_issues_provisioning ON employee_account_credential_issues(provisioning_id,status,credential_version DESC)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_employee_account_issues_user ON employee_account_credential_issues(user_id,status,issued_at DESC)"
    )


class AccountProvisioningService:
    """Platform/Auth owner for assisted Employee login creation and credential reissue."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        *,
        password_hasher: PasswordHasher,
        audit_hook: AuditHook | None = None,
        now_factory: Callable[[], datetime] | None = None,
    ):
        self.conn = conn
        self.password_hasher = password_hasher
        self.audit_hook = audit_hook or (lambda _event: None)
        self.now_factory = now_factory or (lambda: datetime.now(timezone.utc))

    def _now(self) -> datetime:
        value = self.now_factory()
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def _now_text(self) -> str:
        return self._now().isoformat(timespec="seconds")

    @staticmethod
    def _hash(value: str) -> str:
        return hashlib.sha256(value.encode("utf-8")).hexdigest()

    @staticmethod
    def _assert_actor(actor: Any, tenant_id: int) -> EmployeeActor:
        normalized = EmployeeActor.from_obj(actor)
        if normalized.user_id is None:
            raise EmployeeServiceForbidden("Actor provisioning tidak valid.")
        if normalized.role != "owner":
            if normalized.tenant_id is None or int(normalized.tenant_id) != int(tenant_id):
                raise EmployeeServiceForbidden("Employee berada di tenant berbeda.")
            if "employee_account.provision" not in normalized.permissions:
                raise EmployeeServiceForbidden("Role tidak memiliki permission provisioning akun Employee.")
        return normalized

    @staticmethod
    def generate_temporary_credential() -> str:
        """Return the short UAT credential format used for create and reset/reissue."""
        letters = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
        digits = "23456789"
        alphabet = letters + digits
        chars = [
            secrets.choice(letters),
            secrets.choice(digits),
        ]
        chars.extend(secrets.choice(alphabet) for _ in range(4 - len(chars)))
        secrets.SystemRandom().shuffle(chars)
        return f"GMI-{''.join(chars)}"

    def prepare(self, actor: Any, *, tenant_id: int, employee_id: int) -> dict:
        self._assert_actor(actor, tenant_id)
        preview = EmployeeBulkPreviewService(self.conn).preview(
            actor,
            tenant_id=tenant_id,
            action="account_provision",
            employee_ids=[employee_id],
        )
        return preview["items"][0]

    def _insert_user(self, *, employee: dict, tenant_id: int, password_hash: str, now: str) -> int:
        cursor = self.conn.execute(
            """
            INSERT INTO users (
                email,name,role,password_hash,is_active,created_at,updated_at,
                must_change_password,selfie_path,tier,theme_preference,tenant_id
            ) VALUES (?,?, 'employee',?,1,?,?,1,NULL,'basic','dark',?)
            """,
            (
                str(employee["work_email"]).lower(),
                employee.get("full_name") or employee.get("employee_number") or "Employee",
                password_hash,
                now,
                now,
                tenant_id,
            ),
        )
        return int(cursor.lastrowid)

    def create(self, actor: Any, *, tenant_id: int, employee_id: int) -> dict:
        actor_user = self._assert_actor(actor, tenant_id)
        prepared = self.prepare(actor_user, tenant_id=tenant_id, employee_id=employee_id)
        if prepared["outcome"] != "eligible":
            raise EmployeeValidationError(
                "Employee tidak eligible untuk dibuatkan akun.",
                details={"employee_id": employee_id, "outcome": prepared["outcome"]},
            )
        password = self.generate_temporary_credential()
        password_hash = self.password_hasher(password)
        now_dt = self._now()
        now = now_dt.isoformat(timespec="seconds")
        expires_at = (now_dt + timedelta(hours=TEMPORARY_CREDENTIAL_TTL_HOURS)).isoformat(timespec="seconds")
        try:
            user_id = self._insert_user(
                employee=prepared,
                tenant_id=tenant_id,
                password_hash=password_hash,
                now=now,
            )
        except sqlite3.IntegrityError as exc:
            raise EmployeeBulkConflict(
                "Email Employee baru saja terdaftar. Buat preview baru.",
                details={"employee_id": employee_id},
            ) from exc
        provisioning_cursor = self.conn.execute(
            """
            INSERT INTO employee_account_provisionings (
                tenant_id,employee_id,user_id,status,credential_version,
                credential_issued_at,credential_expires_at,created_by_user_id,
                updated_by_user_id,created_at,updated_at
            ) VALUES (?,?,?,'SETUP_PENDING',1,?,?,?,?,?,?)
            """,
            (tenant_id, employee_id, user_id, now, expires_at, actor_user.user_id, actor_user.user_id, now, now),
        )
        provisioning_id = int(provisioning_cursor.lastrowid)
        issue_cursor = self.conn.execute(
            """
            INSERT INTO employee_account_credential_issues (
                provisioning_id,tenant_id,employee_id,user_id,credential_version,
                issue_type,status,expires_at,issued_by_user_id,issued_at
            ) VALUES (?,?,?,?,1,'INITIAL','ACTIVE',?,?,?)
            """,
            (provisioning_id, tenant_id, employee_id, user_id, expires_at, actor_user.user_id, now),
        )
        issue_id = int(issue_cursor.lastrowid)
        safe = {
            "employee_id": employee_id,
            "employee_number": prepared.get("employee_number"),
            "user_id": user_id,
            "provisioning_id": provisioning_id,
            "credential_issue_id": issue_id,
            "account_state": "registered_setup_pending",
            "credential_expires_at": expires_at,
            "access_locked_until_phase_l": True,
        }
        self.audit_hook(
            {
                "entity_type": "employee_account_provisioning",
                "entity_id": provisioning_id,
                "action": "employee_account_provisioned",
                "actor_user_id": actor_user.user_id,
                "before": {"employee_id": employee_id, "account_state": "unregistered"},
                "after": safe,
            }
        )
        return {
            **safe,
            "full_name": prepared.get("full_name"),
            "work_email": prepared.get("work_email"),
            "temporary_password": password,
            "credential_one_time": True,
        }

    def reissue(
        self,
        actor: Any,
        *,
        tenant_id: int,
        employee_id: int,
        idempotency_key: str,
    ) -> dict:
        actor_user = self._assert_actor(actor, tenant_id)
        key = str(idempotency_key or "").strip()
        if len(key) < 8 or len(key) > 200:
            raise EmployeeValidationError("Idempotency-Key wajib 8 sampai 200 karakter.")
        key_hash = self._hash(key)
        provisioning = self._reissue_target(actor_user, tenant_id, employee_id)
        replay = self.conn.execute(
            """
            SELECT id,credential_version,expires_at FROM employee_account_credential_issues
            WHERE provisioning_id=? AND issued_by_user_id=? AND idempotency_key_hash=?
            LIMIT 1
            """,
            (provisioning["id"], actor_user.user_id, key_hash),
        ).fetchone()
        if replay:
            return {
                "employee_id": employee_id,
                "employee_number": provisioning.get("employee_number"),
                "user_id": int(provisioning["user_id"]),
                "credential_issue_id": int(replay["id"]),
                "credential_version": int(replay["credential_version"]),
                "credential_expires_at": replay["expires_at"],
                "credential_one_time": False,
                "temporary_password": None,
                "idempotent_replay": True,
            }
        password = self.generate_temporary_credential()
        password_hash = self.password_hasher(password)
        now_dt = self._now()
        now = now_dt.isoformat(timespec="seconds")
        expires_at = (now_dt + timedelta(hours=TEMPORARY_CREDENTIAL_TTL_HOURS)).isoformat(timespec="seconds")
        version = int(provisioning["credential_version"] or 0) + 1
        if provisioning["id"] is None:
            cursor = self.conn.execute(
                """
                INSERT INTO employee_account_provisionings (
                    tenant_id,employee_id,user_id,status,credential_version,
                    credential_issued_at,credential_expires_at,created_by_user_id,
                    updated_by_user_id,created_at,updated_at
                ) VALUES (?,?,?,'SETUP_PENDING',0,?,?,?,?,?,?)
                """,
                (tenant_id,employee_id,provisioning["user_id"],now,expires_at,
                 actor_user.user_id,actor_user.user_id,now,now),
            )
            provisioning["id"] = int(cursor.lastrowid)
        self.conn.execute(
            """
            UPDATE employee_account_credential_issues
            SET status='REVOKED',revoked_at=?,revocation_reason='REISSUED'
            WHERE provisioning_id=? AND status='ACTIVE'
            """,
            (now, provisioning["id"]),
        )
        self.conn.execute(
            "UPDATE users SET password_hash=?,must_change_password=1,updated_at=? WHERE id=?",
            (password_hash, now, provisioning["user_id"]),
        )
        self.conn.execute(
            """
            UPDATE employee_account_provisionings
            SET status='SETUP_PENDING',credential_version=?,credential_issued_at=?,credential_expires_at=?,
                updated_by_user_id=?,updated_at=? WHERE id=?
            """,
            (version, now, expires_at, actor_user.user_id, now, provisioning["id"]),
        )
        issue_cursor = self.conn.execute(
            """
            INSERT INTO employee_account_credential_issues (
                provisioning_id,tenant_id,employee_id,user_id,credential_version,
                issue_type,status,expires_at,issued_by_user_id,issued_at,idempotency_key_hash
            ) VALUES (?,?,?,?,?,'REISSUE','ACTIVE',?,?,?,?)
            """,
            (
                provisioning["id"],tenant_id,employee_id,provisioning["user_id"],version,
                expires_at,actor_user.user_id,now,key_hash,
            ),
        )
        if self.conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='user_sessions'").fetchone():
            self.conn.execute(
                """
                UPDATE user_sessions SET status='revoked',revoked_at=?,last_seen_at=?
                WHERE user_id=? AND status='active'
                """,
                (now, now, provisioning["user_id"]),
            )
        result = {
            "employee_id": employee_id,
            "employee_number": provisioning.get("employee_number"),
            "full_name": provisioning.get("name"),
            "work_email": provisioning.get("email"),
            "user_id": int(provisioning["user_id"]),
            "credential_issue_id": int(issue_cursor.lastrowid),
            "credential_version": version,
            "credential_expires_at": expires_at,
            "credential_one_time": True,
            "temporary_password": password,
            "idempotent_replay": False,
        }
        self.audit_hook(
            {
                "entity_type": "employee_account_provisioning",
                "entity_id": int(provisioning["id"]),
                "action": "employee_temporary_credential_reissued",
                "actor_user_id": actor_user.user_id,
                "before": {"credential_version": int(provisioning["credential_version"]), "status": provisioning["status"]},
                "after": {
                    "status": "SETUP_PENDING",
                    "employee_id": employee_id,
                    "user_id": int(provisioning["user_id"]),
                    "credential_version": version,
                    "credential_expires_at": expires_at,
                    "sessions_revoked": True,
                },
            }
        )
        return result

    def prepare_reissue(self, actor: Any, *, tenant_id: int, employee_id: int) -> dict:
        """Validate a reset target without creating a credential or revoking sessions."""
        actor_user = self._assert_actor(actor, tenant_id)
        provisioning = self._reissue_target(actor_user, tenant_id, employee_id)
        return {
            "employee_id": employee_id,
            "employee_number": provisioning.get("employee_number"),
            "full_name": provisioning.get("name"),
            "work_email": provisioning.get("email"),
            "account_state": "registered_setup_pending" if provisioning["status"] == "SETUP_PENDING" else "registered_ready",
            "employment_status": provisioning.get("employment_status"),
            "outcome": "eligible",
            "blockers": [],
            "warnings": [],
        }

    def _reissue_target(self, actor_user: EmployeeActor, tenant_id: int, employee_id: int) -> dict:
        provisioning_row = self.conn.execute(
            """
            SELECT p.*,u.email,u.name,u.role,u.is_active,u.must_change_password,
                   e.is_active AS employee_is_active,
                   lower(COALESCE(NULLIF(ee.employment_status,''),'inactive')) AS employment_status,
                   COALESCE(NULLIF(ee.employee_number,''),NULLIF(e.employee_number,''),e.nik) AS employee_number
            FROM employee_account_provisionings p
            JOIN users u ON u.id=p.user_id AND u.tenant_id=p.tenant_id
            JOIN employees e ON e.id=p.employee_id AND e.tenant_id=p.tenant_id AND e.deleted_at IS NULL
            LEFT JOIN employee_employments ee ON ee.employee_id=e.id AND ee.deleted_at IS NULL
            WHERE p.employee_id=? AND p.tenant_id=?
            LIMIT 1
            """,
            (employee_id, tenant_id),
        ).fetchone()
        if provisioning_row:
            provisioning = dict(provisioning_row)
        else:
            provisioning = self._registered_reset_target(actor_user, tenant_id, employee_id)
        if provisioning["status"] == "READY" and actor_user.role not in {"hr_superadmin", "owner"}:
            raise EmployeeServiceForbidden("Reset akun Registered hanya tersedia untuk superadmin.")
        if provisioning["status"] not in {"SETUP_PENDING", "READY"}:
            raise EmployeeValidationError("Akun nonaktif tidak dapat direset.")
        if str(provisioning.get("role") or "").lower() != "employee" or int(provisioning.get("is_active") or 0) != 1:
            raise EmployeeValidationError("Akun Employee tidak aktif atau identity-nya tidak valid.")
        if int(provisioning.get("employee_is_active") or 0) != 1 or provisioning.get("employment_status") not in LOGIN_ELIGIBLE_STATUSES:
            raise EmployeeValidationError("Lifecycle Employee tidak lagi eligible untuk login.")
        return provisioning

    def _registered_reset_target(self, actor: EmployeeActor, tenant_id: int, employee_id: int) -> dict:
        """Bind a legacy registered account once, using the Directory contract."""
        if actor.role not in {"hr_superadmin", "owner"}:
            raise EmployeeServiceForbidden("Reset akun Registered hanya tersedia untuk superadmin.")
        # An existing assisted identity is authoritative; never replace a broken
        # or foreign-tenant relation by resolving its email again.
        if self.conn.execute(
            "SELECT 1 FROM employee_account_provisionings WHERE employee_id=?", (employee_id,),
        ).fetchone():
            raise EmployeeValidationError("Identity akun Employee tidak valid.")
        rows = self.conn.execute(
            """
            SELECT u.id AS user_id,u.email,u.name,u.role,u.is_active,
                   e.is_active AS employee_is_active,
                   lower(COALESCE(NULLIF(ee.employment_status,''),'inactive')) AS employment_status,
                   COALESCE(NULLIF(ee.employee_number,''),NULLIF(e.employee_number,''),e.nik) AS employee_number
            FROM employees e
            LEFT JOIN employee_employments ee ON ee.employee_id=e.id AND ee.deleted_at IS NULL
            JOIN users u ON u.tenant_id=e.tenant_id AND u.role='employee'
              AND lower(trim(u.email))=lower(trim(COALESCE(NULLIF(ee.work_email,''),NULLIF(e.email,''),'')))
            WHERE e.id=? AND e.tenant_id=? AND e.deleted_at IS NULL
              AND (ee.tenant_id IS NULL OR ee.tenant_id=e.tenant_id)
            """,
            (employee_id,tenant_id),
        ).fetchall()
        if len(rows) != 1:
            raise EmployeeValidationError("Akun Registered Employee tidak ditemukan atau mapping ambigu.")
        target = dict(rows[0])
        owners = self.conn.execute(
            """
            SELECT DISTINCT e.id FROM employees e
            LEFT JOIN employee_employments ee ON ee.employee_id=e.id AND ee.deleted_at IS NULL
            WHERE e.tenant_id=? AND e.deleted_at IS NULL
              AND lower(trim(COALESCE(NULLIF(ee.work_email,''),NULLIF(e.email,''),'')))=lower(trim(?))
            """, (tenant_id,target["email"]),
        ).fetchall()
        if len(owners) != 1 or self.conn.execute(
            "SELECT 1 FROM employee_account_provisionings WHERE user_id=?", (target["user_id"],),
        ).fetchone():
            raise EmployeeValidationError("Mapping akun Registered Employee ambigu.")
        return {**target, "id": None, "status": "READY", "credential_version": 0}


class EmployeeBulkAccountCoordinator:
    """Persisted Phase K preview/execute coordinator with one-time credential response."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        *,
        password_hasher: PasswordHasher,
        audit_hook: AuditHook | None = None,
        now_factory: Callable[[], datetime] | None = None,
    ):
        self.conn = conn
        self.password_hasher = password_hasher
        self.audit_hook = audit_hook or (lambda _event: None)
        self.now_factory = now_factory or (lambda: datetime.now(timezone.utc))

    @staticmethod
    def _json_dump(value: Any) -> str:
        return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), default=str)

    @staticmethod
    def _json_load(value: str | None, fallback: Any) -> Any:
        try:
            return json.loads(value) if value else fallback
        except (TypeError, ValueError, json.JSONDecodeError):
            return fallback

    @classmethod
    def _hash_payload(cls, value: Any) -> str:
        return hashlib.sha256(cls._json_dump(value).encode("utf-8")).hexdigest()

    @staticmethod
    def _hash_secret(value: str) -> str:
        return hashlib.sha256(value.encode("utf-8")).hexdigest()

    def _now(self) -> datetime:
        value = self.now_factory()
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def _now_text(self) -> str:
        return self._now().isoformat(timespec="seconds")

    @staticmethod
    def _normalize_ids(raw_ids: Any) -> list[int]:
        if not isinstance(raw_ids, list):
            raise EmployeeValidationError("employee_ids wajib berupa daftar.")
        result: list[int] = []
        seen: set[int] = set()
        for raw in raw_ids:
            if isinstance(raw, bool):
                raise EmployeeValidationError("Employee ID wajib angka positif.")
            try:
                employee_id = int(raw)
            except (TypeError, ValueError) as exc:
                raise EmployeeValidationError("Employee ID wajib angka positif.") from exc
            if employee_id <= 0:
                raise EmployeeValidationError("Employee ID wajib angka positif.")
            if employee_id not in seen:
                seen.add(employee_id)
                result.append(employee_id)
        if not result:
            raise EmployeeValidationError("Pilih minimal satu Employee.")
        if len(result) > ACCOUNT_BATCH_LIMIT:
            raise EmployeeValidationError(f"Maksimum {ACCOUNT_BATCH_LIMIT} Employee.")
        return result

    def _service(self, audit_hook: AuditHook | None = None) -> AccountProvisioningService:
        return AccountProvisioningService(
            self.conn,
            password_hasher=self.password_hasher,
            audit_hook=audit_hook,
            now_factory=self.now_factory,
        )

    def _snapshot(self, employee_id: int) -> str:
        row = self.conn.execute(
            """
            SELECT e.id,e.is_active,e.updated_at,e.deleted_at,
                   COALESCE(ee.tenant_id,e.tenant_id) AS tenant_id,
                   COALESCE(NULLIF(ee.work_email,''),e.email) AS work_email,
                   lower(COALESCE(NULLIF(ee.employment_status,''),'inactive')) AS employment_status,
                   ee.updated_at AS employment_updated_at
            FROM employees e
            LEFT JOIN employee_employments ee ON ee.employee_id=e.id AND ee.deleted_at IS NULL
            WHERE e.id=? LIMIT 1
            """,
            (employee_id,),
        ).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Employee tidak ditemukan.")
        users = self.conn.execute(
            "SELECT id,role,tenant_id,is_active,must_change_password,selfie_path,updated_at FROM users WHERE lower(email)=lower(?) ORDER BY id",
            (row["work_email"] or "",),
        ).fetchall()
        provisioning = self.conn.execute(
            "SELECT id,user_id,status,credential_version,credential_expires_at,updated_at FROM employee_account_provisionings WHERE employee_id=?",
            (employee_id,),
        ).fetchone()
        return self._hash_payload(
            {
                "employee": {key: row[key] for key in row.keys() if key != "work_email"},
                "email_fingerprint": self._hash_secret(str(row["work_email"] or "").lower()),
                "users": [dict(user) for user in users],
                "provisioning": dict(provisioning) if provisioning else None,
            }
        )

    def _event(self, batch: dict | int, actor: EmployeeActor, event_type: str, payload: dict, tenant_id: int | None = None) -> None:
        batch_id = int(batch["id"] if isinstance(batch, dict) else batch)
        scope = int(batch["tenant_id"] if isinstance(batch, dict) else tenant_id)
        self.conn.execute(
            """
            INSERT INTO employee_bulk_batch_events (
                batch_id,tenant_id,actor_user_id,event_type,event_payload_json,created_at
            ) VALUES (?,?,?,?,?,?)
            """,
            (batch_id, scope, actor.user_id, event_type, self._json_dump(payload), self._now_text()),
        )

    def preview(
        self,
        actor: Any,
        *,
        tenant_id: int,
        employee_ids: Any,
        private_delivery_acknowledged: Any,
    ) -> dict:
        actor_user = AccountProvisioningService._assert_actor(actor, tenant_id)
        if private_delivery_acknowledged is not True:
            raise EmployeeValidationError(
                "Konfirmasi penyampaian kredensial melalui jalur privat wajib dicentang.",
                details={"field": "private_delivery_acknowledged"},
            )
        ids = self._normalize_ids(employee_ids)
        placeholders = ",".join("?" for _ in ids)
        count = int(
            self.conn.execute(
                f"SELECT COUNT(*) FROM employees WHERE tenant_id=? AND deleted_at IS NULL AND id IN ({placeholders})",
                (tenant_id, *ids),
            ).fetchone()[0]
            or 0
        )
        if count != len(ids):
            raise EmployeeServiceNotFound("Satu atau lebih Employee tidak tersedia dalam tenant ini.")
        service = self._service()
        items: list[dict] = []
        for employee_id in ids:
            prepared = service.prepare(actor_user, tenant_id=tenant_id, employee_id=employee_id)
            expected_version = self._snapshot(employee_id)
            items.append({**prepared, "expected_version": expected_version})
        eligible = sum(item["outcome"] == "eligible" for item in items)
        blocked = sum(item["outcome"] == "blocked" for item in items)
        unchanged = sum(item["outcome"] == "unchanged" for item in items)
        now = self._now()
        expires_at = now + timedelta(minutes=ACCOUNT_PREVIEW_TTL_MINUTES)
        token = secrets.token_urlsafe(32)
        safe_items = [
            {
                "employee_id": item["employee_id"],
                "outcome": item["outcome"],
                "account_state": item["account_state"],
                "blockers": item["blockers"],
                "warnings": item["warnings"],
                "expected_version": item["expected_version"],
            }
            for item in items
        ]
        digest = self._hash_payload(
            {
                "tenant_id": tenant_id,
                "actor_user_id": actor_user.user_id,
                "employee_ids": ids,
                "private_delivery_acknowledged": True,
                "items": safe_items,
            }
        )
        cursor = self.conn.execute(
            """
            INSERT INTO employee_bulk_batches (
                tenant_id,action,status,actor_user_id,selected_count,eligible_count,
                blocked_count,request_payload_json,selected_employee_ids_json,
                preview_digest,preview_token_hash,preview_expires_at,created_at,updated_at
            ) VALUES (?,'ACCOUNT_PROVISION','PREVIEWED',?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                tenant_id,actor_user.user_id,len(ids),eligible,blocked,
                self._json_dump({"private_delivery_acknowledged": True}),self._json_dump(ids),
                digest,self._hash_secret(token),expires_at.isoformat(timespec="seconds"),
                now.isoformat(timespec="seconds"),now.isoformat(timespec="seconds"),
            ),
        )
        batch_id = int(cursor.lastrowid)
        for order, item in enumerate(items, 1):
            persisted = {
                "outcome": item["outcome"],
                "account_state": item["account_state"],
                "blockers": item["blockers"],
                "warnings": item["warnings"],
            }
            self.conn.execute(
                """
                INSERT INTO employee_bulk_batch_items (
                    batch_id,employee_id,row_order,preview_outcome,expected_version,
                    preview_payload_json,created_at,updated_at
                ) VALUES (?,?,?,?,?,?,?,?)
                """,
                (
                    batch_id,item["employee_id"],order,
                    "BLOCKED" if item["outcome"] == "blocked" else "ELIGIBLE",
                    item["expected_version"],self._json_dump(persisted),
                    now.isoformat(timespec="seconds"),now.isoformat(timespec="seconds"),
                ),
            )
        self._event(
            batch_id,
            actor_user,
            "PREVIEW_CREATED",
            {"action": "account_provision", "selected_count": len(ids), "eligible_count": eligible, "blocked_count": blocked, "unchanged_count": unchanged},
            tenant_id,
        )
        return {
            "phase": "K",
            "action": "account_provision",
            "action_label": "Daftarkan akun oleh Admin",
            "batch_id": batch_id,
            "preview_token": token,
            "preview_digest": digest,
            "preview_expires_at": expires_at.isoformat(timespec="seconds"),
            "selected_count": len(ids),
            "eligible_count": eligible,
            "blocked_count": blocked,
            "unchanged_count": unchanged,
            "execute_available": blocked == 0 and eligible > 0,
            "private_delivery_acknowledged": True,
            "items": items,
        }

    def _batch(self, tenant_id: int, token: str) -> dict:
        text = str(token or "").strip()
        if not text:
            raise EmployeeValidationError("Preview token wajib diisi.")
        row = self.conn.execute(
            """
            SELECT * FROM employee_bulk_batches
            WHERE tenant_id=? AND action='ACCOUNT_PROVISION' AND preview_token_hash=?
            LIMIT 1
            """,
            (tenant_id, self._hash_secret(text)),
        ).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Preview provisioning tidak ditemukan.")
        return dict(row)

    def _fail(self, batch: dict, actor: EmployeeActor, status: str, code: str, message: str, employee_id: int | None = None) -> None:
        now = self._now_text()
        self.conn.execute(
            "UPDATE employee_bulk_batches SET status=?,failure_code=?,failure_message=?,updated_at=? WHERE id=?",
            (status, code, message[:500], now, batch["id"]),
        )
        if employee_id:
            self.conn.execute(
                "UPDATE employee_bulk_batch_items SET result_status='FAILED',error_code=?,error_message=?,updated_at=? WHERE batch_id=? AND employee_id=?",
                (code, message[:500], now, batch["id"], employee_id),
            )
        self._event(batch, actor, f"EXECUTE_{status}", {"code": code, "message": message[:500], "employee_id": employee_id})

    def execute(
        self,
        actor: Any,
        *,
        tenant_id: int,
        preview_token: str,
        preview_digest: str,
        idempotency_key: str,
    ) -> dict:
        batch = self._batch(tenant_id, preview_token)
        actor_user = AccountProvisioningService._assert_actor(actor, tenant_id)
        if int(batch["actor_user_id"]) != int(actor_user.user_id or 0):
            raise EmployeeServiceForbidden("Preview hanya dapat dieksekusi oleh pembuatnya.")
        key = str(idempotency_key or "").strip()
        if len(key) < 8 or len(key) > 200:
            raise EmployeeValidationError("Idempotency-Key wajib 8 sampai 200 karakter.")
        key_hash = self._hash_secret(key)
        if str(preview_digest or "").strip() != batch["preview_digest"]:
            raise EmployeeBulkConflict("Preview digest tidak cocok.")
        if batch["status"] == "COMPLETED":
            if batch.get("idempotency_key_hash") == key_hash:
                safe = self._json_load(batch.get("result_json"), {})
                return {
                    **safe,
                    "credentials": [],
                    "credentials_one_time": False,
                    "idempotent_replay": True,
                    "reissue_required_for_new_code": True,
                }
            raise EmployeeBulkConflict("Batch sudah selesai dengan idempotency key berbeda.")
        if batch["status"] != "PREVIEWED":
            raise EmployeeBulkConflict("Batch tidak dapat dieksekusi pada status saat ini.")
        expires_at = datetime.fromisoformat(batch["preview_expires_at"])
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if self._now() >= expires_at.astimezone(timezone.utc):
            self._fail(batch, actor_user, "EXPIRED", "preview_expired", "Preview sudah kedaluwarsa.")
            raise EmployeeBulkConflict("Preview sudah kedaluwarsa.", details={"persist_failure": True, "batch_id": batch["id"]})
        if int(batch["blocked_count"] or 0) or int(batch["eligible_count"] or 0) == 0:
            raise EmployeeBulkConflict("Batch tidak mempunyai Employee eligible atau masih memiliki blocker.")
        collision = self.conn.execute(
            """
            SELECT id FROM employee_bulk_batches
            WHERE tenant_id=? AND actor_user_id=? AND action='ACCOUNT_PROVISION'
              AND idempotency_key_hash=? AND id!=? LIMIT 1
            """,
            (tenant_id, actor_user.user_id, key_hash, batch["id"]),
        ).fetchone()
        if collision:
            raise EmployeeBulkConflict("Idempotency-Key sudah digunakan batch lain.")
        rows = [dict(row) for row in self.conn.execute(
            "SELECT * FROM employee_bulk_batch_items WHERE batch_id=? ORDER BY row_order",
            (batch["id"],),
        ).fetchall()]
        service = self._service()
        for item in rows:
            prepared = service.prepare(actor_user, tenant_id=tenant_id, employee_id=int(item["employee_id"]))
            current_version = self._snapshot(int(item["employee_id"]))
            persisted = self._json_load(item["preview_payload_json"], {})
            if current_version != item["expected_version"] or prepared["outcome"] != persisted.get("outcome"):
                self._fail(batch, actor_user, "STALE", "preview_stale", "Data Employee/account berubah setelah preview.", int(item["employee_id"]))
                raise EmployeeBulkConflict("Preview stale. Buat preview baru.", details={"persist_failure": True, "batch_id": batch["id"]})
        now = self._now_text()
        claimed = self.conn.execute(
            """
            UPDATE employee_bulk_batches SET status='EXECUTING',idempotency_key_hash=?,updated_at=?
            WHERE id=? AND status='PREVIEWED' AND idempotency_key_hash IS NULL
            """,
            (key_hash, now, batch["id"]),
        )
        if int(claimed.rowcount or 0) != 1:
            raise EmployeeBulkConflict("Batch sedang atau sudah diproses.")
        audits: list[dict] = []
        writer = self._service(audits.append)
        credentials: list[dict] = []
        safe_results: list[dict] = []
        current_employee: int | None = None
        self.conn.execute("SAVEPOINT employee_account_phase_k_execute")
        try:
            for item in rows:
                current_employee = int(item["employee_id"])
                persisted = self._json_load(item["preview_payload_json"], {})
                if persisted.get("outcome") == "unchanged":
                    safe = {"employee_id": current_employee, "status": "UNCHANGED", "account_state": persisted.get("account_state")}
                    self.conn.execute(
                        "UPDATE employee_bulk_batch_items SET result_status='UNCHANGED',updated_at=? WHERE id=?",
                        (now, item["id"]),
                    )
                    provisioning_id = user_id = issue_id = None
                else:
                    created = writer.create(actor_user, tenant_id=tenant_id, employee_id=current_employee)
                    credential = {
                        key: created[key]
                        for key in (
                            "employee_id","employee_number","full_name","work_email","user_id",
                            "credential_issue_id","credential_expires_at","temporary_password","credential_one_time",
                        )
                    }
                    credentials.append(credential)
                    safe = {
                        key: created[key]
                        for key in (
                            "employee_id","employee_number","user_id","provisioning_id",
                            "credential_issue_id","account_state","credential_expires_at","access_locked_until_phase_l",
                        )
                    }
                    safe["status"] = "CREATED"
                    provisioning_id = created["provisioning_id"]
                    user_id = created["user_id"]
                    issue_id = created["credential_issue_id"]
                    self.conn.execute(
                        "UPDATE employee_bulk_batch_items SET result_status='COMPLETED',updated_at=? WHERE id=?",
                        (now, item["id"]),
                    )
                self.conn.execute(
                    """
                    INSERT INTO employee_bulk_account_results (
                        batch_item_id,provisioning_id,user_id,credential_issue_id,result_payload_json,created_at
                    ) VALUES (?,?,?,?,?,?)
                    """,
                    (item["id"], provisioning_id, user_id, issue_id, self._json_dump(safe), now),
                )
                safe_results.append(safe)
            safe_result = {
                "phase": "K",
                "action": "account_provision",
                "batch_id": int(batch["id"]),
                "batch_status": "COMPLETED",
                "created_count": len(credentials),
                "unchanged_count": sum(item["status"] == "UNCHANGED" for item in safe_results),
                "results": safe_results,
                "atomic": True,
                "assignments_created": 0,
                "employee_lifecycle_changed": False,
                "credentials_persisted": False,
            }
            self.conn.execute(
                """
                UPDATE employee_bulk_batches
                SET status='COMPLETED',result_json=?,failure_code=NULL,failure_message=NULL,
                    executed_at=?,updated_at=? WHERE id=? AND status='EXECUTING'
                """,
                (self._json_dump(safe_result), now, now, batch["id"]),
            )
            self._event(batch, actor_user, "EXECUTE_COMPLETED", {"created_count": len(credentials), "unchanged_count": safe_result["unchanged_count"]})
            self.conn.execute("RELEASE SAVEPOINT employee_account_phase_k_execute")
        except Exception as exc:
            self.conn.execute("ROLLBACK TO SAVEPOINT employee_account_phase_k_execute")
            self.conn.execute("RELEASE SAVEPOINT employee_account_phase_k_execute")
            audits.clear()
            code = exc.code if isinstance(exc, EmployeeServiceError) else "account_provision_execute_failed"
            message = exc.message if isinstance(exc, EmployeeServiceError) else "Provisioning akun gagal secara atomic."
            self._fail(batch, actor_user, "FAILED", code, message, current_employee)
            raise EmployeeBulkConflict(
                "Seluruh provisioning dibatalkan; tidak ada akun parsial.",
                details={"persist_failure": True, "batch_id": batch["id"], "employee_id": current_employee},
            ) from exc
        for audit in audits:
            self.audit_hook(audit)
        return {
            **safe_result,
            "credentials": credentials,
            "credentials_one_time": True,
            "idempotent_replay": False,
            "reissue_required_for_new_code": False,
        }

    def get_batch(self, actor: Any, *, tenant_id: int, batch_id: int) -> dict:
        actor_user = AccountProvisioningService._assert_actor(actor, tenant_id)
        row = self.conn.execute(
            "SELECT * FROM employee_bulk_batches WHERE id=? AND tenant_id=? AND action='ACCOUNT_PROVISION'",
            (batch_id, tenant_id),
        ).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Batch provisioning tidak ditemukan.")
        batch = dict(row)
        if int(batch["actor_user_id"]) != int(actor_user.user_id or 0):
            raise EmployeeServiceForbidden("Batch hanya dapat dilihat oleh pembuatnya.")
        items = []
        for item_row in self.conn.execute(
            """
            SELECT bi.employee_id,bi.row_order,bi.preview_outcome,bi.result_status,
                   bi.error_code,bi.error_message,ar.result_payload_json
            FROM employee_bulk_batch_items bi
            LEFT JOIN employee_bulk_account_results ar ON ar.batch_item_id=bi.id
            WHERE bi.batch_id=? ORDER BY bi.row_order
            """,
            (batch_id,),
        ).fetchall():
            item = dict(item_row)
            item["result"] = self._json_load(item.pop("result_payload_json"), {})
            items.append(item)
        events = []
        for event_row in self.conn.execute(
            "SELECT id,event_type,event_payload_json,created_at FROM employee_bulk_batch_events WHERE batch_id=? ORDER BY id",
            (batch_id,),
        ).fetchall():
            event = dict(event_row)
            event["payload"] = self._json_load(event.pop("event_payload_json"), {})
            events.append(event)
        return {
            "batch_id": int(batch["id"]),
            "batch_status": batch["status"],
            "selected_count": int(batch["selected_count"]),
            "eligible_count": int(batch["eligible_count"]),
            "blocked_count": int(batch["blocked_count"]),
            "failure_code": batch["failure_code"],
            "failure_message": batch["failure_message"],
            "result": self._json_load(batch.get("result_json"), {}),
            "credentials_available": False,
            "items": items,
            "events": events,
        }


class EmployeeBulkPasswordResetCoordinator:
    """Atomic server-side reset for a selected Employee cohort.

    Credentials remain response-only.  The caller must deliver each credential
    privately and cannot recover it by replaying the same idempotency key.
    """

    def __init__(
        self,
        conn: sqlite3.Connection,
        *,
        password_hasher: PasswordHasher,
        audit_hook: AuditHook | None = None,
        now_factory: Callable[[], datetime] | None = None,
    ):
        self.conn = conn
        self.password_hasher = password_hasher
        self.audit_hook = audit_hook or (lambda _event: None)
        self.now_factory = now_factory

    @staticmethod
    def _normalize_ids(raw_ids: Any) -> list[int]:
        return EmployeeBulkAccountCoordinator._normalize_ids(raw_ids)

    @staticmethod
    def _item_key(idempotency_key: str, employee_id: int) -> str:
        digest = hashlib.sha256(idempotency_key.encode("utf-8")).hexdigest()
        return f"bulk-reset:{digest}:{employee_id}"

    def reset(
        self,
        actor: Any,
        *,
        tenant_id: int,
        employee_ids: Any,
        private_delivery_acknowledged: Any,
        idempotency_key: str,
    ) -> dict:
        actor_user = AccountProvisioningService._assert_actor(actor, tenant_id)
        if private_delivery_acknowledged is not True:
            raise EmployeeValidationError(
                "Konfirmasi penyampaian kredensial melalui jalur privat wajib dicentang.",
                details={"field": "private_delivery_acknowledged"},
            )
        key = str(idempotency_key or "").strip()
        if len(key) < 8 or len(key) > 200:
            raise EmployeeValidationError("Idempotency-Key wajib 8 sampai 200 karakter.")
        ids = self._normalize_ids(employee_ids)
        placeholders = ",".join("?" for _ in ids)
        count = int(
            self.conn.execute(
                f"SELECT COUNT(*) FROM employees WHERE tenant_id=? AND deleted_at IS NULL AND id IN ({placeholders})",
                (tenant_id, *ids),
            ).fetchone()[0]
            or 0
        )
        if count != len(ids):
            raise EmployeeServiceNotFound("Satu atau lebih Employee tidak tersedia dalam tenant ini.")

        validator = AccountProvisioningService(
            self.conn,
            password_hasher=self.password_hasher,
            now_factory=self.now_factory,
        )
        # Validate every target before the first password/session mutation.
        prepared = [
            validator.prepare_reissue(actor_user, tenant_id=tenant_id, employee_id=employee_id)
            for employee_id in ids
        ]
        audits: list[dict] = []
        writer = AccountProvisioningService(
            self.conn,
            password_hasher=self.password_hasher,
            audit_hook=audits.append,
            now_factory=self.now_factory,
        )
        credentials: list[dict] = []
        results: list[dict] = []
        self.conn.execute("SAVEPOINT employee_bulk_password_reset")
        try:
            for item in prepared:
                employee_id = int(item["employee_id"])
                result = writer.reissue(
                    actor_user,
                    tenant_id=tenant_id,
                    employee_id=employee_id,
                    idempotency_key=self._item_key(key, employee_id),
                )
                results.append({
                    "employee_id": employee_id,
                    "employee_number": result.get("employee_number"),
                    "user_id": result.get("user_id"),
                    "credential_issue_id": result.get("credential_issue_id"),
                    "credential_version": result.get("credential_version"),
                    "credential_expires_at": result.get("credential_expires_at"),
                    "idempotent_replay": bool(result.get("idempotent_replay")),
                })
                if not result.get("idempotent_replay"):
                    credentials.append({
                        key: result[key]
                        for key in (
                            "employee_id", "employee_number", "full_name", "work_email", "user_id",
                            "credential_issue_id", "credential_expires_at", "temporary_password", "credential_one_time",
                        )
                    })
            self.conn.execute("RELEASE SAVEPOINT employee_bulk_password_reset")
        except Exception as exc:
            self.conn.execute("ROLLBACK TO SAVEPOINT employee_bulk_password_reset")
            self.conn.execute("RELEASE SAVEPOINT employee_bulk_password_reset")
            audits.clear()
            if isinstance(exc, EmployeeServiceError):
                raise
            raise EmployeeBulkConflict(
                "Seluruh reset password dibatalkan; tidak ada akun yang berubah parsial."
            ) from exc
        for audit in audits:
            self.audit_hook(audit)
        replay = bool(results) and all(item["idempotent_replay"] for item in results)
        return {
            "action": "account_reissue",
            "selected_count": len(ids),
            "reset_count": len(credentials),
            "credentials": credentials,
            "credentials_one_time": not replay,
            "results": results,
            "idempotent_replay": replay,
            "atomic": True,
            "private_delivery_acknowledged": True,
        }
