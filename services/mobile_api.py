from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable


MOBILE_ACCESS_TTL = timedelta(minutes=15)
MOBILE_REFRESH_IDLE_TTL = timedelta(days=30)
MOBILE_REFRESH_ABSOLUTE_TTL = timedelta(days=90)
MOBILE_MAX_ACTIVE_SESSIONS = 3
MOBILE_RECEIPT_MAX_BYTES = 64 * 1024
MOBILE_OPERATION_TYPE_PATTERN = re.compile(r"^[a-z][a-z0-9_.-]{2,79}$")
MOBILE_SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")


class MobileAuthError(ValueError):
    code = "mobile_auth_error"


class MobileInvalidToken(MobileAuthError):
    code = "invalid_token"


class MobileRefreshReuse(MobileAuthError):
    code = "refresh_token_reuse"


class MobileSessionLimitError(MobileAuthError):
    code = "session_limit_reached"

    def __init__(self, sessions: list[dict]):
        super().__init__("Batas tiga sesi perangkat aktif telah tercapai.")
        self.sessions = sessions


class MobileIdempotencyConflict(ValueError):
    pass


@dataclass(frozen=True)
class MobileTokenPair:
    access_token: str
    refresh_token: str
    access_expires_at: str
    refresh_idle_expires_at: str
    refresh_absolute_expires_at: str
    session_id: str


def ensure_mobile_api_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS mobile_device_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_key TEXT NOT NULL UNIQUE,
            user_id INTEGER NOT NULL,
            tenant_id INTEGER NOT NULL,
            credential_fingerprint TEXT NOT NULL,
            installation_hash TEXT,
            login_attempt_id TEXT,
            device_label TEXT NOT NULL,
            platform TEXT NOT NULL CHECK(platform = 'android'),
            os_version TEXT,
            app_version TEXT,
            app_build INTEGER,
            status TEXT NOT NULL DEFAULT 'active'
                CHECK(status IN ('active','revoked')),
            created_at TEXT NOT NULL,
            last_seen_at TEXT NOT NULL,
            revoked_at TEXT,
            revocation_reason TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            UNIQUE(user_id, login_attempt_id)
        );

        CREATE INDEX IF NOT EXISTS idx_mobile_device_sessions_user_status
            ON mobile_device_sessions(user_id,status,last_seen_at DESC,id DESC);
        CREATE INDEX IF NOT EXISTS idx_mobile_device_sessions_tenant
            ON mobile_device_sessions(tenant_id,user_id,status);

        CREATE TABLE IF NOT EXISTS mobile_refresh_token_families (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            family_key TEXT NOT NULL UNIQUE,
            session_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            tenant_id INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'active'
                CHECK(status IN ('active','revoked')),
            current_generation INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            idle_expires_at TEXT NOT NULL,
            absolute_expires_at TEXT NOT NULL,
            revoked_at TEXT,
            revocation_reason TEXT,
            FOREIGN KEY(session_id) REFERENCES mobile_device_sessions(id) ON DELETE CASCADE,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT
        );

        CREATE INDEX IF NOT EXISTS idx_mobile_refresh_families_session
            ON mobile_refresh_token_families(session_id,status);

        CREATE TABLE IF NOT EXISTS mobile_refresh_tokens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            family_id INTEGER NOT NULL,
            generation INTEGER NOT NULL,
            token_hash TEXT NOT NULL UNIQUE,
            status TEXT NOT NULL DEFAULT 'active'
                CHECK(status IN ('active','rotated','revoked','reused')),
            issued_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            used_at TEXT,
            replaced_by_id INTEGER,
            FOREIGN KEY(family_id) REFERENCES mobile_refresh_token_families(id) ON DELETE CASCADE,
            FOREIGN KEY(replaced_by_id) REFERENCES mobile_refresh_tokens(id) ON DELETE SET NULL,
            UNIQUE(family_id,generation)
        );

        CREATE INDEX IF NOT EXISTS idx_mobile_refresh_tokens_family_status
            ON mobile_refresh_tokens(family_id,status,generation DESC);

        CREATE TABLE IF NOT EXISTS mobile_access_tokens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            family_id INTEGER NOT NULL,
            token_hash TEXT NOT NULL UNIQUE,
            issued_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            revoked_at TEXT,
            FOREIGN KEY(session_id) REFERENCES mobile_device_sessions(id) ON DELETE CASCADE,
            FOREIGN KEY(family_id) REFERENCES mobile_refresh_token_families(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_mobile_access_tokens_session
            ON mobile_access_tokens(session_id,expires_at);

        CREATE TABLE IF NOT EXISTS mobile_idempotency_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tenant_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            operation_type TEXT NOT NULL,
            client_event_id TEXT NOT NULL,
            request_digest TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'processing'
                CHECK(status IN ('processing','accepted','rejected','failed')),
            response_status INTEGER,
            response_json TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE RESTRICT,
            UNIQUE(tenant_id,user_id,operation_type,client_event_id)
        );

        CREATE INDEX IF NOT EXISTS idx_mobile_idempotency_status
            ON mobile_idempotency_records(tenant_id,user_id,status,updated_at DESC);
        CREATE UNIQUE INDEX IF NOT EXISTS idx_mobile_idempotency_event_scope
            ON mobile_idempotency_records(tenant_id,user_id,client_event_id);
        """
    )


def token_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def credential_fingerprint(password_hash: str) -> str:
    return token_hash(f"mobile-credential-v1:{password_hash}")


def request_digest(payload: Any) -> str:
    # Exclude volatile fields that may change between delivery retries.
    # client_event_id already serves as the idempotency key; device_timestamp
    # and delivery_version are transport metadata, not business identity.
    _volatile = {"device_timestamp", "delivery_version"}
    stable = {k: v for k, v in payload.items() if k not in _volatile} if isinstance(payload, dict) else payload
    encoded = json.dumps(
        stable,
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class MobileTokenService:
    def __init__(
        self,
        conn: sqlite3.Connection,
        *,
        now_factory: Callable[[], datetime] | None = None,
    ):
        self.conn = conn
        self.now_factory = now_factory or (lambda: datetime.now(timezone.utc))

    def _now(self) -> datetime:
        value = self.now_factory()
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    @staticmethod
    def _text(value: datetime) -> str:
        return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")

    @staticmethod
    def _parse(value: Any) -> datetime:
        raw = str(value or "")
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        parsed = datetime.fromisoformat(raw)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)

    @classmethod
    def _valid_after(cls, value: Any, threshold: datetime) -> bool:
        try:
            return cls._parse(value) > threshold
        except (TypeError, ValueError):
            return False

    @staticmethod
    def _random(prefix: str) -> str:
        return f"{prefix}_{secrets.token_urlsafe(48)}"

    def list_sessions(self, user_id: int, *, active_only: bool = True) -> list[dict]:
        clause = "AND status='active'" if active_only else ""
        rows = self.conn.execute(
            f"""
            SELECT session_key,device_label,platform,os_version,app_version,app_build,
                   status,created_at,last_seen_at,revoked_at,revocation_reason
            FROM mobile_device_sessions
            WHERE user_id=? {clause}
            ORDER BY last_seen_at DESC,id DESC
            """,
            (int(user_id),),
        ).fetchall()
        return [dict(row) for row in rows]

    def _revoke_session_id(self, session_id: int, reason: str) -> None:
        now = self._text(self._now())
        self.conn.execute(
            """
            UPDATE mobile_device_sessions
            SET status='revoked',revoked_at=COALESCE(revoked_at,?),
                revocation_reason=COALESCE(revocation_reason,?),last_seen_at=?
            WHERE id=? AND status='active'
            """,
            (now, reason, now, int(session_id)),
        )
        self.conn.execute(
            """
            UPDATE mobile_refresh_token_families
            SET status='revoked',revoked_at=COALESCE(revoked_at,?),
                revocation_reason=COALESCE(revocation_reason,?)
            WHERE session_id=? AND status='active'
            """,
            (now, reason, int(session_id)),
        )
        self.conn.execute(
            """
            UPDATE mobile_refresh_tokens SET status='revoked'
            WHERE family_id IN (
                SELECT id FROM mobile_refresh_token_families WHERE session_id=?
            ) AND status='active'
            """,
            (int(session_id),),
        )
        self.conn.execute(
            "UPDATE mobile_access_tokens SET revoked_at=COALESCE(revoked_at,?) WHERE session_id=?",
            (now, int(session_id)),
        )

    def revoke_session(self, user_id: int, session_key: str, *, reason: str) -> bool:
        row = self.conn.execute(
            "SELECT id FROM mobile_device_sessions WHERE user_id=? AND session_key=?",
            (int(user_id), str(session_key)),
        ).fetchone()
        if not row:
            return False
        self._revoke_session_id(int(row["id"]), reason)
        return True

    def revoke_all_for_user(self, user_id: int, *, reason: str) -> int:
        rows = self.conn.execute(
            "SELECT id FROM mobile_device_sessions WHERE user_id=? AND status='active'",
            (int(user_id),),
        ).fetchall()
        for row in rows:
            self._revoke_session_id(int(row["id"]), reason)
        return len(rows)

    def logout(self, refresh_token: str, *, session_key: str) -> bool:
        row = self.conn.execute(
            """
            SELECT rf.session_id,ds.session_key
            FROM mobile_refresh_tokens rt
            JOIN mobile_refresh_token_families rf ON rf.id=rt.family_id
            JOIN mobile_device_sessions ds ON ds.id=rf.session_id
            WHERE rt.token_hash=? LIMIT 1
            """,
            (token_hash(refresh_token),),
        ).fetchone()
        if not row or not secrets.compare_digest(str(row["session_key"]), str(session_key)):
            return False
        self._revoke_session_id(int(row["session_id"]), "USER_LOGOUT")
        return True

    def issue_session(
        self,
        *,
        user_id: int,
        tenant_id: int,
        credential_state: str,
        device: dict,
        login_attempt_id: str | None = None,
        replace_session_key: str | None = None,
    ) -> MobileTokenPair:
        if not self.conn.in_transaction:
            self.conn.execute("BEGIN IMMEDIATE")
        current_fingerprint = credential_fingerprint(credential_state)
        stale_rows = self.conn.execute(
            """
            SELECT id FROM mobile_device_sessions
            WHERE user_id=? AND status='active' AND credential_fingerprint<>?
            """,
            (int(user_id), current_fingerprint),
        ).fetchall()
        for stale in stale_rows:
            self._revoke_session_id(int(stale["id"]), "AUTH_STATE_CHANGED")
        active = self.conn.execute(
            "SELECT id FROM mobile_device_sessions WHERE user_id=? AND status='active'",
            (int(user_id),),
        ).fetchall()
        if len(active) >= MOBILE_MAX_ACTIVE_SESSIONS:
            if not replace_session_key:
                raise MobileSessionLimitError(self.list_sessions(user_id))
            target = self.conn.execute(
                """
                SELECT id FROM mobile_device_sessions
                WHERE user_id=? AND session_key=? AND status='active'
                """,
                (int(user_id), str(replace_session_key)),
            ).fetchone()
            if not target:
                raise MobileSessionLimitError(self.list_sessions(user_id))
            self._revoke_session_id(int(target["id"]), "USER_CONFIRMED_REPLACEMENT")

        now = self._now()
        now_text = self._text(now)
        session_key = self._random("ms")
        self.conn.execute(
            """
            INSERT INTO mobile_device_sessions (
                session_key,user_id,tenant_id,credential_fingerprint,installation_hash,
                login_attempt_id,device_label,platform,os_version,app_version,app_build,
                status,created_at,last_seen_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,'active',?,?)
            """,
            (
                session_key,
                int(user_id),
                int(tenant_id),
                current_fingerprint,
                token_hash(str(device.get("installation_id"))) if device.get("installation_id") else None,
                login_attempt_id,
                str(device.get("label") or "Android device")[:120],
                "android",
                str(device.get("os_version") or "")[:40] or None,
                str(device.get("app_version") or "")[:40] or None,
                int(device.get("app_build") or 0) or None,
                now_text,
                now_text,
            ),
        )
        session_id = int(self.conn.execute("SELECT last_insert_rowid()").fetchone()[0])
        family_key = self._random("mf")
        idle_expiry = now + MOBILE_REFRESH_IDLE_TTL
        absolute_expiry = now + MOBILE_REFRESH_ABSOLUTE_TTL
        self.conn.execute(
            """
            INSERT INTO mobile_refresh_token_families (
                family_key,session_id,user_id,tenant_id,status,current_generation,
                created_at,idle_expires_at,absolute_expires_at
            ) VALUES (?,?,?,?,'active',0,?,?,?)
            """,
            (
                family_key,
                session_id,
                int(user_id),
                int(tenant_id),
                now_text,
                self._text(idle_expiry),
                self._text(absolute_expiry),
            ),
        )
        family_id = int(self.conn.execute("SELECT last_insert_rowid()").fetchone()[0])
        return self._issue_pair(
            session_id=session_id,
            session_key=session_key,
            family_id=family_id,
            generation=0,
            now=now,
            idle_expiry=idle_expiry,
            absolute_expiry=absolute_expiry,
        )

    def _issue_pair(
        self,
        *,
        session_id: int,
        session_key: str,
        family_id: int,
        generation: int,
        now: datetime,
        idle_expiry: datetime,
        absolute_expiry: datetime,
    ) -> MobileTokenPair:
        access = self._random("ma")
        refresh = self._random("mr")
        access_expiry = now + MOBILE_ACCESS_TTL
        refresh_expiry = min(idle_expiry, absolute_expiry)
        self.conn.execute(
            """
            INSERT INTO mobile_access_tokens (
                session_id,family_id,token_hash,issued_at,expires_at
            ) VALUES (?,?,?,?,?)
            """,
            (session_id, family_id, token_hash(access), self._text(now), self._text(access_expiry)),
        )
        self.conn.execute(
            """
            INSERT INTO mobile_refresh_tokens (
                family_id,generation,token_hash,status,issued_at,expires_at
            ) VALUES (?,?,?,'active',?,?)
            """,
            (family_id, generation, token_hash(refresh), self._text(now), self._text(refresh_expiry)),
        )
        return MobileTokenPair(
            access_token=access,
            refresh_token=refresh,
            access_expires_at=self._text(access_expiry),
            refresh_idle_expires_at=self._text(idle_expiry),
            refresh_absolute_expires_at=self._text(absolute_expiry),
            session_id=session_key,
        )

    def authenticate_access(self, access_token: str, *, session_key: str | None = None) -> dict:
        now = self._now()
        row = self.conn.execute(
            """
            SELECT at.id AS access_id,at.expires_at,at.revoked_at,
                   ds.id AS session_row_id,ds.session_key,ds.user_id,ds.tenant_id,
                   ds.status AS session_status,ds.credential_fingerprint,
                   rf.status AS family_status
            FROM mobile_access_tokens at
            JOIN mobile_device_sessions ds ON ds.id=at.session_id
            JOIN mobile_refresh_token_families rf ON rf.id=at.family_id
            WHERE at.token_hash=?
            LIMIT 1
            """,
            (token_hash(access_token),),
        ).fetchone()
        if (
            not row
            or row["revoked_at"]
            or row["session_status"] != "active"
            or row["family_status"] != "active"
            or not self._valid_after(row["expires_at"], now)
            or (session_key and not secrets.compare_digest(str(row["session_key"]), str(session_key)))
        ):
            raise MobileInvalidToken("Access token tidak valid atau sudah kedaluwarsa.")
        self.conn.execute(
            "UPDATE mobile_device_sessions SET last_seen_at=? WHERE id=?",
            (self._text(now), int(row["session_row_id"])),
        )
        return dict(row)

    def refresh(self, refresh_token: str, *, session_key: str) -> tuple[MobileTokenPair, dict]:
        if not self.conn.in_transaction:
            self.conn.execute("BEGIN IMMEDIATE")
        now = self._now()
        row = self.conn.execute(
            """
            SELECT rt.id AS refresh_id,rt.family_id,rt.generation,rt.status AS token_status,
                   rt.expires_at,rf.session_id,rf.user_id,rf.tenant_id,
                   rf.status AS family_status,rf.absolute_expires_at,
                   ds.session_key,ds.status AS session_status,ds.credential_fingerprint
            FROM mobile_refresh_tokens rt
            JOIN mobile_refresh_token_families rf ON rf.id=rt.family_id
            JOIN mobile_device_sessions ds ON ds.id=rf.session_id
            WHERE rt.token_hash=? LIMIT 1
            """,
            (token_hash(refresh_token),),
        ).fetchone()
        if not row:
            raise MobileInvalidToken("Refresh token tidak valid.")
        if not secrets.compare_digest(str(row["session_key"]), str(session_key)):
            raise MobileInvalidToken("Refresh token tidak sesuai dengan device session.")
        if row["token_status"] in {"rotated", "reused"}:
            self._revoke_session_id(int(row["session_id"]), "REFRESH_TOKEN_REUSE")
            self.conn.execute(
                "UPDATE mobile_refresh_tokens SET status='reused' WHERE id=?",
                (int(row["refresh_id"]),),
            )
            raise MobileRefreshReuse("Refresh token lama digunakan kembali; sesi telah dicabut.")
        if (
            row["token_status"] != "active"
            or row["family_status"] != "active"
            or row["session_status"] != "active"
            or not self._valid_after(row["expires_at"], now)
            or not self._valid_after(row["absolute_expires_at"], now)
        ):
            self._revoke_session_id(int(row["session_id"]), "REFRESH_EXPIRED_OR_REVOKED")
            raise MobileInvalidToken("Refresh token tidak valid atau sudah kedaluwarsa.")

        generation = int(row["generation"]) + 1
        idle_expiry = min(now + MOBILE_REFRESH_IDLE_TTL, self._parse(row["absolute_expires_at"]))
        pair = self._issue_pair(
            session_id=int(row["session_id"]),
            session_key=str(row["session_key"]),
            family_id=int(row["family_id"]),
            generation=generation,
            now=now,
            idle_expiry=idle_expiry,
            absolute_expiry=self._parse(row["absolute_expires_at"]),
        )
        replacement = self.conn.execute(
            "SELECT id FROM mobile_refresh_tokens WHERE family_id=? AND generation=?",
            (int(row["family_id"]), generation),
        ).fetchone()
        self.conn.execute(
            """
            UPDATE mobile_refresh_tokens
            SET status='rotated',used_at=?,replaced_by_id=? WHERE id=? AND status='active'
            """,
            (self._text(now), int(replacement["id"]), int(row["refresh_id"])),
        )
        self.conn.execute(
            """
            UPDATE mobile_refresh_token_families
            SET current_generation=?,idle_expires_at=? WHERE id=?
            """,
            (generation, self._text(idle_expiry), int(row["family_id"])),
        )
        self.conn.execute(
            "UPDATE mobile_access_tokens SET revoked_at=COALESCE(revoked_at,?) WHERE family_id=? AND token_hash<>?",
            (self._text(now), int(row["family_id"]), token_hash(pair.access_token)),
        )
        self.conn.execute(
            "UPDATE mobile_device_sessions SET last_seen_at=? WHERE id=?",
            (self._text(now), int(row["session_id"])),
        )
        return pair, dict(row)


class MobileIdempotencyService:
    def __init__(self, conn: sqlite3.Connection, *, now_factory: Callable[[], datetime] | None = None):
        self.conn = conn
        self.now_factory = now_factory or (lambda: datetime.now(timezone.utc))

    def _now_text(self) -> str:
        value = self.now_factory()
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")

    def reserve(
        self,
        *,
        tenant_id: int,
        user_id: int,
        operation_type: str,
        client_event_id: str,
        digest: str,
    ) -> dict:
        try:
            parsed_event_id = uuid.UUID(str(client_event_id))
            normalized_event_id = str(parsed_event_id)
        except (ValueError, AttributeError):
            parsed_event_id = None
            normalized_event_id = ""
        if (
            int(tenant_id) <= 0
            or int(user_id) <= 0
            or not MOBILE_OPERATION_TYPE_PATTERN.fullmatch(str(operation_type or ""))
            or not normalized_event_id
            or parsed_event_id is None
            or parsed_event_id.version != 4
            or not MOBILE_SHA256_PATTERN.fullmatch(str(digest or ""))
        ):
            raise ValueError("Kontrak idempotency tidak valid.")
        client_event_id = normalized_event_id
        now = self._now_text()
        try:
            self.conn.execute(
                """
                INSERT INTO mobile_idempotency_records (
                    tenant_id,user_id,operation_type,client_event_id,request_digest,
                    status,created_at,updated_at
                ) VALUES (?,?,?,?,?,'processing',?,?)
                """,
                (tenant_id, user_id, operation_type, client_event_id, digest, now, now),
            )
            row = self.conn.execute(
                "SELECT * FROM mobile_idempotency_records WHERE id=last_insert_rowid()"
            ).fetchone()
            return {**dict(row), "is_new": True, "is_replay": False}
        except sqlite3.IntegrityError:
            row = self.conn.execute(
                """
                SELECT * FROM mobile_idempotency_records
                WHERE tenant_id=? AND user_id=? AND operation_type=? AND client_event_id=?
                """,
                (tenant_id, user_id, operation_type, client_event_id),
            ).fetchone()
            if not row or not secrets.compare_digest(str(row["request_digest"]), str(digest)):
                raise MobileIdempotencyConflict("Idempotency key sudah dipakai untuk request berbeda.")
            return {**dict(row), "is_new": False, "is_replay": True}

    def complete(
        self,
        record_id: int,
        *,
        tenant_id: int,
        user_id: int,
        status: str,
        response_status: int,
        response: dict,
    ) -> dict:
        if status not in {"accepted", "rejected", "failed"}:
            raise ValueError("Status receipt tidak valid.")
        if not 100 <= int(response_status) <= 599:
            raise ValueError("HTTP status receipt tidak valid.")
        encoded_response = json.dumps(
            response, ensure_ascii=True, sort_keys=True, separators=(",", ":"), default=str
        )
        if len(encoded_response.encode("utf-8")) > MOBILE_RECEIPT_MAX_BYTES:
            raise ValueError("Receipt melebihi batas penyimpanan.")
        updated = self.conn.execute(
            """
            UPDATE mobile_idempotency_records
            SET status=?,response_status=?,response_json=?,updated_at=?
            WHERE id=? AND tenant_id=? AND user_id=? AND status='processing'
            """,
            (
                status,
                int(response_status),
                encoded_response,
                self._now_text(),
                int(record_id),
                int(tenant_id),
                int(user_id),
            ),
        )
        if int(updated.rowcount or 0) != 1:
            raise MobileIdempotencyConflict("Receipt tidak berada pada scope atau state yang dapat diselesaikan.")
        row = self.conn.execute(
            "SELECT * FROM mobile_idempotency_records WHERE id=? AND tenant_id=? AND user_id=?",
            (int(record_id), int(tenant_id), int(user_id)),
        ).fetchone()
        return dict(row) if row else {}

    def status(self, *, tenant_id: int, user_id: int, client_event_id: str) -> dict | None:
        row = self.conn.execute(
            """
            SELECT operation_type,client_event_id,status,response_status,response_json,
                   created_at,updated_at
            FROM mobile_idempotency_records
            WHERE tenant_id=? AND user_id=? AND client_event_id=?
            ORDER BY id DESC LIMIT 1
            """,
            (int(tenant_id), int(user_id), str(client_event_id)),
        ).fetchone()
        if not row:
            return None
        payload = dict(row)
        payload["response"] = json.loads(payload.pop("response_json")) if payload.get("response_json") else None
        return payload
