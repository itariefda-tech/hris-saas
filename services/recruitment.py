from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Mapping


POSITION_CODE = "SECURITY_OFFICER"
DOCUMENT_TYPES = {
    "profile_photo": {"required": True, "image_only": True},
    "cv": {"required": True, "image_only": False},
    "ktp": {"required": True, "image_only": False},
    "family_card": {"required": False, "image_only": False},
    "diploma": {"required": False, "image_only": False},
    "skck": {"required": False, "image_only": False},
    "kta": {"required": False, "image_only": False},
    "security_certificate": {"required": False, "image_only": False},
    "driving_license": {"required": False, "image_only": False},
}
ALLOWED_MIMES = {
    "application/pdf": (".pdf", b"%PDF-"),
    "image/jpeg": (".jpg", b"\xff\xd8\xff"),
    "image/png": (".png", b"\x89PNG\r\n\x1a\n"),
    "image/webp": (".webp", b"RIFF"),
}
MAX_DOCUMENT_BYTES = 5 * 1024 * 1024
PAYLOAD_FIELDS = {
    "project_reference", "preferred_location", "full_name", "nickname", "nik", "email",
    "phone", "whatsapp", "birth_place", "birth_date", "gender", "religion", "nationality",
    "family_card_number", "marital_status", "address_id", "province", "city", "district",
    "village", "postal_code", "domicile_address", "last_education", "education_institution",
    "education_major", "education_city", "graduation_year", "final_score", "other_training",
    "experience_1_company", "experience_1_position", "experience_1_location",
    "experience_1_start", "experience_1_end", "experience_1_salary",
    "experience_1_responsibilities", "experience_1_exit_reason", "experience_2_company",
    "experience_2_position", "experience_2_period", "experience_2_summary",
    "security_certificate_level", "security_certificate_number", "security_training_provider",
    "security_experience_years", "kta_number", "kta_valid_until", "skck_number",
    "skck_valid_until", "martial_art", "driving_license_a", "driving_license_b",
    "driving_license_c", "foreign_languages", "computer_skills", "other_skills", "father_name",
    "father_occupation", "father_phone", "mother_name", "mother_occupation", "mother_phone",
    "spouse_name", "spouse_occupation", "children_count", "emergency_name",
    "emergency_relationship", "emergency_phone", "height_cm", "weight_kg", "blood_type",
    "vision_condition", "health_check_date", "vehicle_skills", "health_notes",
    "available_start_date", "salary_expectation", "employment_preference", "ready_for_shift",
    "ready_for_placement", "shirt_size", "pants_size", "shoe_size", "npwp_number",
    "bpjs_health_number", "bpjs_employment_number", "reference_name", "reference_relationship",
    "reference_phone", "facebook", "instagram", "tiktok", "youtube", "twitter",
    "other_social", "vacancy_source", "additional_notes", "data_accuracy", "privacy_consent",
}


@dataclass
class RecruitmentError(Exception):
    message: str
    field: str | None = None
    code: str = "recruitment_validation_error"
    status_code: int = 422

    def __str__(self) -> str:
        return self.message


def ensure_recruitment_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS recruitment_applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            application_number TEXT NOT NULL UNIQUE,
            tenant_id INTEGER,
            position_code TEXT NOT NULL,
            position_name TEXT NOT NULL,
            project_reference TEXT,
            preferred_location TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'SUBMITTED'
                CHECK (status IN ('SUBMITTED', 'IN_REVIEW', 'SHORTLISTED', 'REJECTED', 'HIRED', 'WITHDRAWN')),
            full_name TEXT NOT NULL,
            nickname TEXT,
            nik TEXT NOT NULL,
            email TEXT NOT NULL,
            phone TEXT NOT NULL,
            whatsapp TEXT,
            birth_place TEXT NOT NULL,
            birth_date TEXT NOT NULL,
            gender TEXT NOT NULL,
            last_education TEXT NOT NULL,
            security_certificate_level TEXT NOT NULL,
            security_experience_years REAL NOT NULL DEFAULT 0,
            available_start_date TEXT,
            accepted_employee_id INTEGER,
            accepted_by_user_id INTEGER,
            accepted_at TEXT,
            handoff_snapshot_json TEXT,
            revision INTEGER NOT NULL DEFAULT 1,
            submission_fingerprint TEXT NOT NULL,
            idempotency_key TEXT NOT NULL UNIQUE,
            payload_json TEXT NOT NULL,
            consent_version TEXT NOT NULL DEFAULT '2026-09-11',
            submitted_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE SET NULL,
            FOREIGN KEY (accepted_employee_id) REFERENCES employees(id) ON DELETE RESTRICT,
            FOREIGN KEY (accepted_by_user_id) REFERENCES users(id) ON DELETE SET NULL
        );

        CREATE INDEX IF NOT EXISTS idx_recruitment_status_submitted
            ON recruitment_applications(status, submitted_at DESC);
        CREATE INDEX IF NOT EXISTS idx_recruitment_tenant_status
            ON recruitment_applications(tenant_id, status, submitted_at DESC);
        CREATE INDEX IF NOT EXISTS idx_recruitment_nik
            ON recruitment_applications(nik);
        CREATE INDEX IF NOT EXISTS idx_recruitment_fingerprint_time
            ON recruitment_applications(submission_fingerprint, submitted_at DESC);

        CREATE TABLE IF NOT EXISTS recruitment_documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            application_id INTEGER NOT NULL,
            document_type TEXT NOT NULL,
            original_filename TEXT NOT NULL,
            storage_key TEXT NOT NULL UNIQUE,
            mime_type TEXT NOT NULL,
            file_size INTEGER NOT NULL,
            file_sha256 TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(application_id, document_type),
            FOREIGN KEY (application_id) REFERENCES recruitment_applications(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_recruitment_documents_application
            ON recruitment_documents(application_id, document_type);
        """
    )
    columns = {str(row[1]) for row in conn.execute("PRAGMA table_info(recruitment_applications)").fetchall()}
    for column, definition in {
        "accepted_employee_id": "accepted_employee_id INTEGER",
        "accepted_by_user_id": "accepted_by_user_id INTEGER",
        "accepted_at": "accepted_at TEXT",
        "handoff_snapshot_json": "handoff_snapshot_json TEXT",
        "revision": "revision INTEGER NOT NULL DEFAULT 1",
    }.items():
        if column not in columns:
            conn.execute(f"ALTER TABLE recruitment_applications ADD COLUMN {definition}")


class RecruitmentApplicationService:
    def __init__(self, conn: sqlite3.Connection, *, storage_root: str | os.PathLike[str], clock=None):
        self.conn = conn
        self.storage_root = Path(storage_root).resolve()
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    @staticmethod
    def _text(data: Mapping[str, object], key: str, maximum: int = 500) -> str:
        value = str(data.get(key) or "").strip()
        if len(value) > maximum:
            raise RecruitmentError(f"Isian terlalu panjang (maksimal {maximum} karakter).", key)
        return value

    @staticmethod
    def _required(data: Mapping[str, object], key: str, label: str, maximum: int = 500) -> str:
        value = RecruitmentApplicationService._text(data, key, maximum)
        if not value:
            raise RecruitmentError(f"{label} wajib diisi.", key)
        return value

    @staticmethod
    def _iso_date(data: Mapping[str, object], key: str, label: str, *, required: bool = False) -> str:
        raw = RecruitmentApplicationService._text(data, key, 10)
        if not raw and not required:
            return ""
        if not raw:
            raise RecruitmentError(f"{label} wajib diisi.", key)
        try:
            return date.fromisoformat(raw).isoformat()
        except ValueError as exc:
            raise RecruitmentError(f"{label} tidak valid.", key) from exc

    def _normalize(self, data: Mapping[str, object]) -> dict:
        normalized = {key: self._text(data, key, 2000) for key in PAYLOAD_FIELDS}
        normalized["position_code"] = POSITION_CODE
        normalized["position_name"] = "Security Officer"

        required = {
            "preferred_location": "Lokasi penempatan pilihan",
            "full_name": "Nama lengkap",
            "nik": "Nomor KTP",
            "email": "Email",
            "phone": "Nomor telepon",
            "birth_place": "Tempat lahir",
            "gender": "Jenis kelamin",
            "address_id": "Alamat sesuai KTP",
            "province": "Provinsi",
            "city": "Kabupaten/Kota",
            "marital_status": "Status pernikahan",
            "last_education": "Pendidikan terakhir",
            "security_certificate_level": "Status sertifikat security",
            "emergency_name": "Nama kontak darurat",
            "emergency_relationship": "Hubungan kontak darurat",
            "emergency_phone": "Nomor kontak darurat",
            "shirt_size": "Ukuran baju",
            "pants_size": "Ukuran celana",
            "shoe_size": "Ukuran sepatu",
        }
        for key, label in required.items():
            normalized[key] = self._required(data, key, label, 500)

        nik = re.sub(r"\D", "", normalized["nik"])
        if len(nik) != 16:
            raise RecruitmentError("Nomor KTP harus terdiri dari 16 digit.", "nik")
        normalized["nik"] = nik

        email = normalized["email"].lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            raise RecruitmentError("Format email tidak valid.", "email")
        normalized["email"] = email

        for key in ("phone", "whatsapp", "emergency_phone", "father_phone", "mother_phone", "reference_phone"):
            value = normalized.get(key, "")
            if value and not re.fullmatch(r"[+0-9][0-9 ()-]{7,24}", value):
                raise RecruitmentError("Format nomor telepon tidak valid.", key)

        if normalized["family_card_number"] and not re.fullmatch(r"\d{16}", normalized["family_card_number"]):
            raise RecruitmentError("Nomor Kartu Keluarga harus terdiri dari 16 digit.", "family_card_number")

        allowed_values = {
            "gender": {"Laki-laki", "Perempuan"},
            "marital_status": {"Belum Menikah", "Menikah", "Cerai Hidup", "Cerai Mati"},
            "last_education": {"SD / sederajat", "SMP / sederajat", "SMA / SMK / sederajat", "Diploma 1", "Diploma 2", "Diploma 3", "Diploma 4 / S1", "S2"},
            "security_certificate_level": {"BELUM_ADA", "GADA_PRATAMA", "GADA_MADYA", "GADA_UTAMA"},
            "shirt_size": {"S", "M", "L", "XL", "XXL", "3L", "4L", "5L", "6L"},
            "pants_size": {"S", "M", "L", "XL", "XXL", "3L", "4L", "5L", "6L"},
            "shoe_size": {str(size) for size in range(36, 47)},
        }
        for key, allowed in allowed_values.items():
            if normalized[key] not in allowed:
                raise RecruitmentError("Pilihan tidak valid.", key)

        normalized["birth_date"] = self._iso_date(data, "birth_date", "Tanggal lahir", required=True)
        if date.fromisoformat(normalized["birth_date"]) >= date.today():
            raise RecruitmentError("Tanggal lahir harus sebelum hari ini.", "birth_date")
        normalized["available_start_date"] = self._iso_date(data, "available_start_date", "Tanggal siap bekerja")
        for key, label in (("skck_valid_until", "Masa berlaku SKCK"), ("kta_valid_until", "Masa berlaku KTA"), ("health_check_date", "Tanggal pemeriksaan kesehatan")):
            normalized[key] = self._iso_date(data, key, label)

        for key in ("experience_1_start", "experience_1_end"):
            if normalized[key] and not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", normalized[key]):
                raise RecruitmentError("Periode kerja tidak valid.", key)
        graduation_year = normalized["graduation_year"]
        if graduation_year and (not graduation_year.isdigit() or not 1950 <= int(graduation_year) <= date.today().year + 1):
            raise RecruitmentError("Tahun lulus tidak valid.", "graduation_year")

        for key, minimum, maximum, label in (
            ("height_cm", 100, 230, "Tinggi badan"),
            ("weight_kg", 30, 250, "Berat badan"),
            ("security_experience_years", 0, 50, "Pengalaman security"),
        ):
            raw = normalized.get(key, "")
            if not raw and key != "security_experience_years":
                continue
            try:
                number = float(raw or 0)
            except ValueError as exc:
                raise RecruitmentError(f"{label} harus berupa angka.", key) from exc
            if number < minimum or number > maximum:
                raise RecruitmentError(f"{label} berada di luar rentang yang valid.", key)
            normalized[key] = number

        for key in ("ready_for_shift", "ready_for_placement", "data_accuracy", "privacy_consent"):
            normalized[key] = str(data.get(key) or "").lower() in {"1", "true", "yes", "on"}
        if not normalized["ready_for_shift"]:
            raise RecruitmentError("Kesiapan bekerja shift wajib dikonfirmasi.", "ready_for_shift")
        if not normalized["ready_for_placement"]:
            raise RecruitmentError("Kesiapan penempatan wajib dikonfirmasi.", "ready_for_placement")
        if not normalized["data_accuracy"]:
            raise RecruitmentError("Pernyataan kebenaran data wajib disetujui.", "data_accuracy")
        if not normalized["privacy_consent"]:
            raise RecruitmentError("Persetujuan pemrosesan data wajib disetujui.", "privacy_consent")
        return normalized

    @staticmethod
    def _file_metadata(file_obj, document_type: str) -> dict:
        if not file_obj or not getattr(file_obj, "filename", ""):
            raise RecruitmentError("Dokumen wajib diunggah.", document_type)
        original = os.path.basename(str(file_obj.filename)).strip()[:180] or "document"
        mime = str(getattr(file_obj, "mimetype", "") or "").lower()
        if mime not in ALLOWED_MIMES:
            raise RecruitmentError("Dokumen harus berupa PDF, JPG, PNG, atau WebP.", document_type)
        if DOCUMENT_TYPES[document_type]["image_only"] and not mime.startswith("image/"):
            raise RecruitmentError("Pas foto harus berupa JPG, PNG, atau WebP.", document_type)
        stream = file_obj.stream
        stream.seek(0)
        content = stream.read(MAX_DOCUMENT_BYTES + 1)
        stream.seek(0)
        if not content or len(content) > MAX_DOCUMENT_BYTES:
            raise RecruitmentError("Ukuran setiap dokumen harus 1 byte–5 MB.", document_type)
        extension, signature = ALLOWED_MIMES[mime]
        valid_signature = content.startswith(signature)
        if mime == "image/webp":
            valid_signature = len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP"
        if not valid_signature:
            raise RecruitmentError("Isi file tidak sesuai dengan tipe dokumen.", document_type)
        return {
            "original_filename": original,
            "mime_type": mime,
            "file_size": len(content),
            "file_sha256": hashlib.sha256(content).hexdigest(),
            "extension": extension,
            "content": content,
        }

    def submit(
        self,
        data: Mapping[str, object],
        files: Mapping[str, object],
        *,
        tenant_id: int | None,
        submission_fingerprint: str,
        idempotency_key: str,
    ) -> dict:
        ensure_recruitment_schema(self.conn)
        existing = self.conn.execute(
            "SELECT application_number, submitted_at FROM recruitment_applications WHERE idempotency_key = ?",
            (idempotency_key,),
        ).fetchone()
        if existing:
            return {"application_number": existing["application_number"], "submitted_at": existing["submitted_at"], "replayed": True}

        now = self.clock()
        cutoff = (now - timedelta(hours=1)).isoformat()
        recent = self.conn.execute(
            "SELECT COUNT(*) FROM recruitment_applications WHERE submission_fingerprint = ? AND submitted_at >= ?",
            (submission_fingerprint, cutoff),
        ).fetchone()[0]
        if int(recent) >= 5:
            raise RecruitmentError("Batas pengiriman tercapai. Coba kembali dalam satu jam.", code="recruitment_rate_limited", status_code=429)

        payload = self._normalize(data)
        prepared_files: dict[str, dict] = {}
        for document_type, policy in DOCUMENT_TYPES.items():
            file_obj = files.get(document_type)
            if not file_obj or not getattr(file_obj, "filename", ""):
                if policy["required"]:
                    raise RecruitmentError("Dokumen wajib diunggah.", document_type)
                continue
            prepared_files[document_type] = self._file_metadata(file_obj, document_type)

        submitted_at = now.isoformat()
        application_number = f"REC-{now.strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"
        stored_paths: list[Path] = []
        try:
            cursor = self.conn.execute(
                """
                INSERT INTO recruitment_applications (
                    application_number, tenant_id, position_code, position_name,
                    project_reference, preferred_location, status, full_name, nickname,
                    nik, email, phone, whatsapp, birth_place, birth_date, gender,
                    last_education, security_certificate_level, security_experience_years,
                    available_start_date, submission_fingerprint, idempotency_key,
                    payload_json, submitted_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, 'SUBMITTED', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    application_number, tenant_id, POSITION_CODE, "Security Officer",
                    payload.get("project_reference"), payload["preferred_location"],
                    payload["full_name"], payload.get("nickname"), payload["nik"],
                    payload["email"], payload["phone"], payload.get("whatsapp"),
                    payload["birth_place"], payload["birth_date"], payload["gender"],
                    payload["last_education"], payload["security_certificate_level"],
                    payload["security_experience_years"], payload.get("available_start_date"),
                    submission_fingerprint, idempotency_key,
                    json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
                    submitted_at, submitted_at,
                ),
            )
            application_id = int(cursor.lastrowid)
            self.storage_root.mkdir(parents=True, exist_ok=True)
            for document_type, metadata in prepared_files.items():
                storage_key = f"{application_id}/{secrets.token_hex(16)}{metadata['extension']}"
                target = (self.storage_root / storage_key).resolve()
                if self.storage_root not in target.parents:
                    raise RecruitmentError("Lokasi penyimpanan dokumen tidak valid.", document_type)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(metadata["content"])
                stored_paths.append(target)
                self.conn.execute(
                    """
                    INSERT INTO recruitment_documents (
                        application_id, document_type, original_filename, storage_key,
                        mime_type, file_size, file_sha256, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (application_id, document_type, metadata["original_filename"], storage_key,
                     metadata["mime_type"], metadata["file_size"], metadata["file_sha256"], submitted_at),
                )
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            for path in stored_paths:
                try:
                    path.unlink()
                except OSError:
                    pass
            raise
        return {"application_number": application_number, "submitted_at": submitted_at, "replayed": False}

    def list_applications(
        self,
        *,
        tenant_id: int,
        status: str = "",
        query: str = "",
        page: int = 1,
        per_page: int = 25,
    ) -> dict:
        ensure_recruitment_schema(self.conn)
        page = max(1, int(page or 1))
        per_page = min(100, max(10, int(per_page or 25)))
        conditions = ["tenant_id = ?"]
        params: list[object] = [int(tenant_id)]
        normalized_status = str(status or "").strip().upper()
        if normalized_status:
            conditions.append("status = ?")
            params.append(normalized_status)
        normalized_query = str(query or "").strip()
        if normalized_query:
            conditions.append("(application_number LIKE ? OR full_name LIKE ? OR email LIKE ? OR phone LIKE ?)")
            like = f"%{normalized_query}%"
            params.extend([like, like, like, like])
        where = " AND ".join(conditions)
        total = int(self.conn.execute(f"SELECT COUNT(*) FROM recruitment_applications WHERE {where}", params).fetchone()[0])
        rows = self.conn.execute(
            f"""
            SELECT id, application_number, position_name, preferred_location, status,
                   full_name, email, phone, last_education, security_certificate_level,
                   security_experience_years, submitted_at, accepted_employee_id, accepted_at, revision
            FROM recruitment_applications
            WHERE {where}
            ORDER BY submitted_at DESC, id DESC
            LIMIT ? OFFSET ?
            """,
            (*params, per_page, (page - 1) * per_page),
        ).fetchall()
        return {
            "items": [dict(row) for row in rows],
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": max(1, (total + per_page - 1) // per_page),
        }

    def get_application(self, *, tenant_id: int, application_id: int) -> dict:
        ensure_recruitment_schema(self.conn)
        return self._get_application(tenant_id=tenant_id, application_id=application_id)

    def get_document(self, *, tenant_id: int, application_id: int, document_id: int) -> dict:
        ensure_recruitment_schema(self.conn)
        row = self.conn.execute(
            """
            SELECT d.id, d.application_id, d.document_type, d.original_filename,
                   d.storage_key, d.mime_type, d.file_size, d.file_sha256, d.created_at
            FROM recruitment_documents AS d
            JOIN recruitment_applications AS a ON a.id = d.application_id
            WHERE d.id = ? AND d.application_id = ? AND a.tenant_id = ?
            LIMIT 1
            """,
            (int(document_id), int(application_id), int(tenant_id)),
        ).fetchone()
        if not row:
            raise RecruitmentError(
                "Dokumen pelamar tidak ditemukan.",
                code="recruitment_document_not_found",
                status_code=404,
            )
        return dict(row)

    def _get_application(self, *, tenant_id: int, application_id: int) -> dict:
        row = self.conn.execute(
            "SELECT * FROM recruitment_applications WHERE id = ? AND tenant_id = ? LIMIT 1",
            (int(application_id), int(tenant_id)),
        ).fetchone()
        if not row:
            raise RecruitmentError("Pelamar tidak ditemukan.", code="recruitment_not_found", status_code=404)
        application = dict(row)
        application["payload"] = json.loads(application.pop("payload_json") or "{}")
        application["documents"] = [
            dict(item)
            for item in self.conn.execute(
                """
                SELECT id, document_type, original_filename, mime_type, file_size, created_at
                FROM recruitment_documents WHERE application_id = ? ORDER BY document_type
                """,
                (int(application_id),),
            ).fetchall()
        ]
        return application

    @staticmethod
    def _employee_payload(application: dict) -> dict:
        payload = application["payload"]
        gender = {"Laki-laki": "male", "Perempuan": "female"}.get(str(payload.get("gender") or ""))
        marital = {
            "Belum Menikah": "single",
            "Menikah": "married",
            "Cerai Hidup": "divorced",
            "Cerai Mati": "widowed",
        }.get(str(payload.get("marital_status") or ""))
        if not gender or not marital:
            raise RecruitmentError(
                "Data gender atau status pernikahan pelamar belum lengkap untuk membuat Employee Draft.",
                code="recruitment_handoff_incomplete",
                status_code=409,
            )
        employment_type = {
            "Kontrak": "contract",
            "Tetap": "permanent",
            "Harian / pengganti": "daily",
        }.get(str(payload.get("employment_preference") or ""))
        return {
            "employee_number": application["application_number"],
            "full_name": application["full_name"],
            "work_email": application["email"],
            "primary_phone": application["phone"],
            "gender": gender,
            "marital_status": marital,
            "birth_place": application["birth_place"],
            "birth_date": application["birth_date"],
            "religion": payload.get("religion"),
            "blood_type": payload.get("blood_type") or None,
            "nationality": payload.get("nationality") or "Indonesia",
            "personal_email": application["email"],
            "secondary_phone": payload.get("whatsapp") or None,
            "employment_type": employment_type,
            "join_date": application.get("available_start_date") or None,
            "work_phone": application["phone"],
            "position_name": "Security Officer",
            "registered_address": {
                "address_type": "registered",
                "address_line": payload.get("address_id"),
                "province": payload.get("province"),
                "city": payload.get("city"),
                "district": payload.get("district"),
                "subdistrict": payload.get("village"),
                "postal_code": payload.get("postal_code") or None,
                "is_primary": True,
                "is_same_as_registered": False,
            },
        }

    def accept(self, *, tenant_id: int, application_id: int, actor: Mapping[str, object], expected_revision: int) -> dict:
        from services.employee import (
            EducationExperienceService,
            EmergencyContactService,
            EmployeeCreateCoordinator,
            FamilyMemberService,
        )

        ensure_recruitment_schema(self.conn)
        if not self.conn.in_transaction:
            self.conn.execute("BEGIN IMMEDIATE")
        application = self._get_application(tenant_id=tenant_id, application_id=application_id)
        if application.get("accepted_employee_id"):
            self.conn.commit()
            return {
                "application_id": int(application_id),
                "employee_id": int(application["accepted_employee_id"]),
                "status": "HIRED",
                "replayed": True,
            }
        if application["status"] in {"REJECTED", "WITHDRAWN"}:
            raise RecruitmentError("Pelamar yang ditolak atau mengundurkan diri tidak dapat diterima.", code="recruitment_status_conflict", status_code=409)
        if int(application.get("revision") or 1) != int(expected_revision):
            raise RecruitmentError("Data pelamar sudah berubah. Muat ulang sebelum menerima.", code="recruitment_stale_revision", status_code=409)

        employee = EmployeeCreateCoordinator(self.conn).create_draft(
            actor,
            tenant_id=int(tenant_id),
            payload=self._employee_payload(application),
        )
        employee_id = int(employee.employee_id)
        payload = application["payload"]
        available_columns = {str(row[1]) for row in self.conn.execute("PRAGMA table_info(employees)").fetchall()}
        root_values = {
            "ktp_number": application["nik"],
            "npwp_number": payload.get("npwp_number"),
            "bpjs_kesehatan_number": payload.get("bpjs_health_number"),
            "bpjs_tk_number": payload.get("bpjs_employment_number"),
            "family_contact_name": payload.get("emergency_name"),
            "family_contact_phone": payload.get("emergency_phone"),
            "family_contact_relation": payload.get("emergency_relationship"),
            "emergency_contact_name": payload.get("emergency_name"),
            "emergency_contact_phone": payload.get("emergency_phone"),
            "emergency_contact_relation": payload.get("emergency_relationship"),
            "updated_by_user_id": actor.get("id") or actor.get("user_id"),
        }
        root_values = {key: value for key, value in root_values.items() if key in available_columns and value not in (None, "")}
        if root_values:
            self.conn.execute(
                f"UPDATE employees SET {', '.join(f'{key} = ?' for key in root_values)}, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (*root_values.values(), employee_id),
            )

        EmergencyContactService(self.conn).upsert_contact(actor, employee_id, {
            "full_name": payload.get("emergency_name"),
            "relationship": payload.get("emergency_relationship"),
            "phone_number": payload.get("emergency_phone"),
            "priority_order": 1,
            "is_primary": True,
        })
        family = FamilyMemberService(self.conn)
        for relationship, name_key, occupation_key, phone_key in (
            ("father", "father_name", "father_occupation", "father_phone"),
            ("mother", "mother_name", "mother_occupation", "mother_phone"),
            ("spouse", "spouse_name", "spouse_occupation", None),
        ):
            if payload.get(name_key):
                family.upsert_member(actor, employee_id, {
                    "relationship": relationship,
                    "full_name": payload.get(name_key),
                    "phone_number": payload.get(phone_key) if phone_key else None,
                    "notes": payload.get(occupation_key),
                })

        history = EducationExperienceService(self.conn)
        if payload.get("education_institution"):
            graduation = str(payload.get("graduation_year") or "").strip()
            history.upsert_record(actor, employee_id, "education", {
                "education_level": payload.get("last_education"),
                "institution_name": payload.get("education_institution"),
                "major": payload.get("education_major"),
                "graduation_year": int(graduation) if graduation.isdigit() else None,
                "notes": payload.get("other_training"),
            })
        if payload.get("experience_1_company"):
            start = str(payload.get("experience_1_start") or "").strip()
            end = str(payload.get("experience_1_end") or "").strip()
            history.upsert_record(actor, employee_id, "experience", {
                "company_name": payload.get("experience_1_company"),
                "position_name": payload.get("experience_1_position"),
                "start_date": f"{start}-01" if re.fullmatch(r"\d{4}-\d{2}", start) else None,
                "end_date": f"{end}-01" if re.fullmatch(r"\d{4}-\d{2}", end) else None,
                "job_description": payload.get("experience_1_responsibilities"),
                "reason_for_leaving": payload.get("experience_1_exit_reason"),
            })
        if application.get("security_certificate_level") not in {"", "BELUM_ADA"}:
            history.upsert_record(actor, employee_id, "certification", {
                "certification_name": str(application["security_certificate_level"]).replace("_", " ").title(),
                "issuing_organization": payload.get("security_training_provider"),
                "certificate_number": payload.get("security_certificate_number"),
                "notes": "Handoff dari Recruitment; dokumen tetap berada di storage Recruitment sampai diverifikasi HR.",
            })

        accepted_at = self.clock().isoformat()
        cursor = self.conn.execute(
            """
            UPDATE recruitment_applications
            SET status = 'HIRED', accepted_employee_id = ?, accepted_by_user_id = ?,
                accepted_at = ?, handoff_snapshot_json = ?, revision = revision + 1,
                updated_at = ?
            WHERE id = ? AND tenant_id = ? AND accepted_employee_id IS NULL AND revision = ?
            """,
            (
                employee_id, actor.get("id") or actor.get("user_id"), accepted_at,
                json.dumps({"employee_id": employee_id, "employee_number": application["application_number"], "source": "recruitment_acceptance"}, separators=(",", ":")),
                accepted_at, int(application_id), int(tenant_id), int(expected_revision),
            ),
        )
        if cursor.rowcount != 1:
            self.conn.rollback()
            raise RecruitmentError("Penerimaan pelamar gagal karena data berubah.", code="recruitment_stale_revision", status_code=409)
        self.conn.commit()
        return {"application_id": int(application_id), "employee_id": employee_id, "status": "HIRED", "replayed": False}
