from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from services.account_provisioning import ensure_employee_account_phase_k_schema
from services.employee.errors import (
    EmployeeServiceForbidden,
    EmployeeServiceNotFound,
    EmployeeValidationError,
)
from services.employee.permissions import EmployeeActor


PasswordHasher = Callable[[str], str]
PasswordChecker = Callable[[str, str], bool]
ONBOARDING_CAPTURE_SOURCES = {"camera", "upload"}


def ensure_employee_account_phase_l_schema(conn: sqlite3.Connection) -> None:
    ensure_employee_account_phase_k_schema(conn)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS employee_account_onboarding_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            provisioning_id INTEGER NOT NULL,
            tenant_id INTEGER NOT NULL,
            employee_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            event_type TEXT NOT NULL CHECK (
                event_type IN ('PHOTO_RECORDED','PASSWORD_CHANGED','ONBOARDING_COMPLETED')
            ),
            capture_source TEXT CHECK (capture_source IN ('camera','upload')),
            event_payload_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL,
            FOREIGN KEY (provisioning_id) REFERENCES employee_account_provisionings(id) ON DELETE CASCADE,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE RESTRICT,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT
        )
        """
    )
    conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_employee_account_onboarding_events_provisioning
        ON employee_account_onboarding_events(provisioning_id,event_type,created_at DESC)
        """
    )
    conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_employee_account_onboarding_events_user
        ON employee_account_onboarding_events(user_id,created_at DESC)
        """
    )


class AccountOnboardingService:
    """Platform/Auth owner for assisted-account first-login completion."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        *,
        password_hasher: PasswordHasher,
        password_checker: PasswordChecker,
        now_factory: Callable[[], datetime] | None = None,
    ):
        self.conn = conn
        self.password_hasher = password_hasher
        self.password_checker = password_checker
        self.now_factory = now_factory or (lambda: datetime.now(timezone.utc))

    def _now(self) -> datetime:
        value = self.now_factory()
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def _now_text(self) -> str:
        return self._now().isoformat(timespec="seconds")

    @staticmethod
    def _json(value: Any) -> str:
        return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), default=str)

    def _row(self, user_id: int) -> dict | None:
        row = self.conn.execute(
            """
            SELECT p.*,u.email,u.name,u.role,u.is_active AS user_is_active,
                   u.must_change_password,u.selfie_path,u.tenant_id AS user_tenant_id,
                   e.is_active AS employee_is_active,e.deleted_at AS employee_deleted_at,
                   e.tenant_id AS employee_tenant_id
            FROM employee_account_provisionings p
            JOIN users u ON u.id=p.user_id
            JOIN employees e ON e.id=p.employee_id
            WHERE p.user_id=?
            LIMIT 1
            """,
            (user_id,),
        ).fetchone()
        if row:
            return dict(row)

        user_row = self.conn.execute(
            """
            SELECT u.id AS user_id, u.email, u.name, u.role, u.is_active AS user_is_active,
                   u.must_change_password, u.selfie_path, u.tenant_id AS user_tenant_id
            FROM users u
            WHERE u.id=? AND u.role IN ('employee', 'supervisor') AND u.is_active=1
            """,
            (user_id,),
        ).fetchone()
        if not user_row or not user_row["user_tenant_id"]:
            return None

        emp_rows = self.conn.execute(
            """
            SELECT e.id AS employee_id, e.is_active AS employee_is_active,
                   e.deleted_at AS employee_deleted_at, e.tenant_id AS employee_tenant_id
            FROM employees e
            WHERE e.tenant_id=? AND e.deleted_at IS NULL
              AND (e.id=? OR lower(trim(e.email))=lower(trim(?)))
            ORDER BY (CASE WHEN e.id=? THEN 0 ELSE 1 END)
            LIMIT 2
            """,
            (user_row["user_tenant_id"], user_id, user_row["email"], user_id),
        ).fetchall()
        if len(emp_rows) != 1:
            return None

        emp = emp_rows[0]
        now = self._now_text()
        expires_at = (self._now() + timedelta(hours=72)).isoformat(timespec="seconds")
        initial_status = "SETUP_PENDING" if user_row["must_change_password"] else "READY"
        self.conn.execute(
            """
            INSERT INTO employee_account_provisionings (
                tenant_id, employee_id, user_id, status, credential_version,
                credential_issued_at, credential_expires_at, created_by_user_id, updated_by_user_id,
                created_at, updated_at
            ) VALUES (?,?,?,?,1,?,?,?,?,?,?)
            """,
            (
                user_row["user_tenant_id"], emp["employee_id"], user_id, initial_status,
                now, expires_at, user_id, user_id, now, now,
            ),
        )
        new_row = self.conn.execute(
            """
            SELECT p.*,u.email,u.name,u.role,u.is_active AS user_is_active,
                   u.must_change_password,u.selfie_path,u.tenant_id AS user_tenant_id,
                   e.is_active AS employee_is_active,e.deleted_at AS employee_deleted_at,
                   e.tenant_id AS employee_tenant_id
            FROM employee_account_provisionings p
            JOIN users u ON u.id=p.user_id
            JOIN employees e ON e.id=p.employee_id
            WHERE p.user_id=?
            LIMIT 1
            """,
            (user_id,),
        ).fetchone()
        return dict(new_row) if new_row else None

    @staticmethod
    def _parse_expiry(value: Any) -> datetime | None:
        try:
            parsed = datetime.fromisoformat(str(value or ""))
        except (TypeError, ValueError):
            return None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)

    def state(self, user_id: int) -> dict | None:
        row = self._row(int(user_id))
        if not row:
            return None
        raw_expires = row.get("credential_expires_at")
        if not raw_expires and row.get("must_change_password"):
            healed_expires = (self._now() + timedelta(hours=72)).isoformat(timespec="seconds")
            self.conn.execute(
                "UPDATE employee_account_provisionings SET credential_expires_at=?, updated_at=? WHERE id=?",
                (healed_expires, self._now_text(), row["id"]),
            )
            row["credential_expires_at"] = healed_expires
            raw_expires = healed_expires
        expiry = self._parse_expiry(raw_expires)
        expired = expiry is None or self._now() >= expiry
        identity_valid = (
            str(row.get("role") or "").strip().lower() in ("employee", "supervisor")
            and int(row.get("tenant_id") or 0) > 0
            and int(row.get("tenant_id") or 0) == int(row.get("user_tenant_id") or 0)
            and int(row.get("tenant_id") or 0) == int(row.get("employee_tenant_id") or 0)
            and int(row.get("user_is_active") or 0) == 1
            and int(row.get("employee_is_active") or 0) == 1
            and row.get("employee_deleted_at") is None
        )
        photo_complete = bool(str(row.get("selfie_path") or "").strip())
        password_complete = int(row.get("must_change_password") or 0) == 0
        status = str(row.get("status") or "").upper()
        consistent_ready = status == "READY" and photo_complete and password_complete and identity_valid
        if not identity_valid:
            access_state = "INVALID_IDENTITY"
        elif status == "SETUP_PENDING" and expired:
            access_state = "EXPIRED"
        elif status in {"SETUP_PENDING", "READY"} and not consistent_ready:
            access_state = "SETUP_PENDING"
        elif consistent_ready:
            access_state = "READY"
        else:
            access_state = status
        return {
            "provisioning_id": int(row["id"]),
            "tenant_id": int(row["tenant_id"]),
            "employee_id": int(row["employee_id"]),
            "user_id": int(row["user_id"]),
            "email": row.get("email"),
            "name": row.get("name"),
            "status": status,
            "access_state": access_state,
            "identity_valid": identity_valid,
            "credential_expires_at": row.get("credential_expires_at"),
            "credential_version": int(row.get("credential_version") or 0),
            "credential_expired": expired,
            "photo_complete": photo_complete,
            "password_complete": password_complete,
            "capture_source": self._latest_capture_source(int(row["id"])),
            "ready": consistent_ready,
        }

    def _latest_capture_source(self, provisioning_id: int) -> str | None:
        row = self.conn.execute(
            """
            SELECT capture_source
            FROM employee_account_onboarding_events
            WHERE provisioning_id=? AND event_type='PHOTO_RECORDED'
            ORDER BY id DESC LIMIT 1
            """,
            (provisioning_id,),
        ).fetchone()
        return str(row[0]) if row and row[0] else None

    @staticmethod
    def _actor(actor: Any) -> EmployeeActor:
        normalized = EmployeeActor.from_obj(actor)
        if normalized.user_id is None or normalized.role not in ("employee", "supervisor") or normalized.tenant_id is None:
            raise EmployeeServiceForbidden("Akun onboarding Employee tidak valid.")
        return normalized

    def _pending(self, actor: Any) -> tuple[EmployeeActor, dict]:
        normalized = self._actor(actor)
        state = self.state(int(normalized.user_id))
        if not state:
            raise EmployeeServiceNotFound("Assisted account onboarding tidak ditemukan.")
        if int(state["tenant_id"]) != int(normalized.tenant_id or 0):
            raise EmployeeServiceForbidden("Onboarding berada di tenant berbeda.")
        if state["access_state"] == "EXPIRED":
            raise EmployeeServiceForbidden("Password sementara sudah kedaluwarsa. Hubungi admin untuk membuat kode baru.")
        if state["access_state"] == "INVALID_IDENTITY":
            raise EmployeeServiceForbidden("Identity Employee tidak lagi valid untuk onboarding.")
        if state["status"] not in {"SETUP_PENDING", "READY"} or (state["status"] == "READY" and state.get("ready")):
            if state.get("ready"):
                raise EmployeeValidationError("Onboarding sudah selesai.")
            raise EmployeeValidationError("Onboarding tidak lagi berada pada status Setup pending.")
        return normalized, state

    def pending_state(self, actor: Any) -> dict:
        _normalized, state = self._pending(actor)
        return state

    def _event(
        self,
        state: dict,
        event_type: str,
        *,
        capture_source: str | None = None,
        payload: dict | None = None,
    ) -> None:
        self.conn.execute(
            """
            INSERT INTO employee_account_onboarding_events (
                provisioning_id,tenant_id,employee_id,user_id,event_type,
                capture_source,event_payload_json,created_at
            ) VALUES (?,?,?,?,?,?,?,?)
            """,
            (
                state["provisioning_id"],state["tenant_id"],state["employee_id"],
                state["user_id"],event_type,capture_source,self._json(payload or {}),self._now_text(),
            ),
        )

    def record_photo(self, actor: Any, *, selfie_path: str, capture_source: str) -> dict:
        normalized, state = self._pending(actor)
        source = str(capture_source or "").strip().lower()
        if source not in ONBOARDING_CAPTURE_SOURCES:
            raise EmployeeValidationError("Sumber foto wajib camera atau upload.")
        path = str(selfie_path or "").strip()
        if not path:
            raise EmployeeValidationError("Foto referensi wajib tersedia.")
        now = self._now_text()
        updated = self.conn.execute(
            """
            UPDATE users SET selfie_path=?,updated_at=?
            WHERE id=? AND tenant_id=? AND role IN ('employee', 'supervisor') AND is_active=1
            """,
            (path, now, normalized.user_id, normalized.tenant_id),
        )
        if int(updated.rowcount or 0) != 1:
            raise EmployeeServiceForbidden("Akun Employee tidak tersedia untuk menyimpan foto.")
        self._event(
            state,
            "PHOTO_RECORDED",
            capture_source=source,
            payload={"reference_photo": True, "biometric_verified": False},
        )
        result = self.state(int(normalized.user_id)) or {}
        return {**result, "completed": False}

    def change_password(
        self,
        actor: Any,
        *,
        current_password: str = "",
        new_password: str,
        new_password2: str,
    ) -> dict:
        normalized, state = self._pending(actor)
        if not state["photo_complete"]:
            raise EmployeeValidationError("Selesaikan foto referensi sebelum mengganti password.")
        if len(str(new_password or "")) < 8:
            raise EmployeeValidationError("Password baru minimal 8 karakter.")
        if new_password != new_password2:
            raise EmployeeValidationError("Password baru tidak sama.")
        row = self.conn.execute(
            "SELECT password_hash FROM users WHERE id=? AND tenant_id=? AND role IN ('employee', 'supervisor') AND is_active=1",
            (normalized.user_id, normalized.tenant_id),
        ).fetchone()
        if not row:
            raise EmployeeValidationError("Akun pengguna tidak ditemukan.")
        if self.password_checker(str(row["password_hash"] or ""), new_password):
            raise EmployeeValidationError("Password baru harus berbeda dari password sebelumnya.")
        now = self._now_text()
        self.conn.execute(
            "UPDATE users SET password_hash=?,must_change_password=0,updated_at=? WHERE id=?",
            (self.password_hasher(new_password), now, normalized.user_id),
        )
        self.conn.execute(
            """
            UPDATE employee_account_credential_issues
            SET status='CONSUMED',revoked_at=?,revocation_reason='ONBOARDING_PASSWORD_CHANGED'
            WHERE provisioning_id=? AND status='ACTIVE'
            """,
            (now, state["provisioning_id"]),
        )
        self.conn.execute(
            """
            UPDATE user_sessions
            SET status='revoked',revoked_at=?,last_seen_at=?
            WHERE user_id=? AND status='active'
            """,
            (now, now, normalized.user_id),
        )
        self._event(state, "PASSWORD_CHANGED", payload={"credential_consumed": True})
        completed = self.conn.execute(
            """
            UPDATE employee_account_provisionings
            SET status='READY',updated_by_user_id=?,updated_at=?
            WHERE id=? AND status IN ('SETUP_PENDING', 'READY')
            """,
            (normalized.user_id, now, state["provisioning_id"]),
        )
        if int(completed.rowcount or 0) != 1:
            raise EmployeeValidationError("Onboarding berubah secara concurrent. Muat ulang status.")
        self._event(
            state,
            "ONBOARDING_COMPLETED",
            payload={"reference_photo": True, "biometric_verified": False, "password_changed": True},
        )
        result = self.state(int(normalized.user_id)) or {}
        if not result.get("ready"):
            raise EmployeeValidationError("Onboarding belum memenuhi seluruh security gate.")
        return {**result, "completed": True}
