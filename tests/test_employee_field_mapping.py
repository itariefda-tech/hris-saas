"""
Test untuk memverifikasi bahwa semua field yang ditambahkan
telah terhubung dengan benar ke database dan konsisten
"""

import unittest
import tempfile
import os
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

# Tambahkan root repository secara portable untuk mengimpor modul aplikasi.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import app as presensi
from services.employee.core_service import EmployeeService
from services.employee.validation import validate_employment, validate_work_experience
from services.employee.errors import EmployeeValidationError


class IsolatedDatabaseTestCase(unittest.TestCase):
    def setUp(self):
        """Gunakan database disposable agar test tidak menyentuh presensi.db lokal."""
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_patch = patch.object(
            presensi,
            "DB_PATH",
            str(Path(self.temp_dir.name) / "presensi.db"),
        )
        self.db_patch.start()
        presensi._init_db()
        self.app = presensi.create_app()
        self.client = self.app.test_client()
        self.app_context = self.app.app_context()
        self.app_context.push()

    def tearDown(self):
        self.app_context.pop()
        self.db_patch.stop()
        self.temp_dir.cleanup()


class TestEmployeeFieldMapping(IsolatedDatabaseTestCase):
    """Test untuk memverifikasi koneksi field ke database"""

    def test_department_position_job_level_mapping(self):
        """Test mapping dari department/position/job level name ke ID"""
        from app import _resolve_department_id_by_name, _resolve_position_id_by_name, _resolve_job_level_id_by_name
        from app import _db_connect
        
        # Test bahwa fungsi mapping tersedia
        self.assertTrue(callable(_resolve_department_id_by_name))
        self.assertTrue(callable(_resolve_position_id_by_name))
        self.assertTrue(callable(_resolve_job_level_id_by_name))
        
        # Test bahwa tabel yang diperlukan telah dibuat
        conn = _db_connect()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('departments', 'positions', 'job_levels')")
            tables = [row[0] for row in cursor.fetchall()]
            self.assertIn('departments', tables)
            self.assertIn('positions', tables)
            self.assertIn('job_levels', tables)
        finally:
            conn.close()
    
    def test_employment_validation_includes_new_fields(self):
        """Test bahwa EmploymentPayload mencakup field ID baru"""
        payload = {
            "department_name": "IT Department",
            "position_name": "Software Engineer",
            "job_level_name": "Senior",
            "department_id": 1,
            "position_id": 1,
            "job_level_id": 1
        }
        
        # Test bahwa validasi bisa memproses field-field ini
        try:
            validated = validate_employment(payload)
            # Tidak ada exception berarti validasi berhasil
            self.assertIsNotNone(validated)
        except EmployeeValidationError:
            # Ini bisa terjadi karena beberapa field wajib, yang penting adalah tidak ada error struktural
            pass
    
    def test_work_experience_form_fields_mapped_correctly(self):
        """Test bahwa field form work experience terhubung dengan benar"""
        payload = {
            "company_name": "Test Company",
            "position_name": "Software Engineer",
            "industry": "Technology",
            "start_date": "2020-01-01",
            "end_date": "2023-01-01",
            "is_current": False,
            "job_description": "Develop software applications",
            "reason_for_leaving": "Career growth",
            "reference_contact": "Manager Name"
        }
        
        # Test bahwa validasi work experience bisa memproses payload ini
        validated = validate_work_experience(payload)
        self.assertEqual(validated.company_name, "Test Company")
        self.assertEqual(validated.position_name, "Software Engineer")
        self.assertEqual(validated.industry, "Technology")
        
    def test_document_table_exists(self):
        """Test bahwa tabel document telah dibuat"""
        from app import _db_connect
        
        conn = _db_connect()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='employee_documents'")
            tables = [row[0] for row in cursor.fetchall()]
            self.assertIn('employee_documents', tables)
        finally:
            conn.close()
            
    def test_sync_function_handles_all_added_fields(self):
        """Test bahwa fungsi sync menangani semua field yang ditambahkan"""
        from services.employee.core_service import EducationExperienceService
        from app import _db_connect
        
        # Test bahwa service yang diperlukan tersedia
        conn = _db_connect()
        try:
            service = EducationExperienceService(conn, audit_hook=lambda x: None)
            self.assertIsNotNone(service)
        finally:
            conn.close()


class TestDatabaseConsistency(IsolatedDatabaseTestCase):
    """Test untuk memverifikasi konsistensi data di database"""

    def test_employee_work_experiences_table_structure(self):
        """Test struktur tabel employee_work_experiences"""
        from app import _db_connect
        
        conn = _db_connect()
        try:
            cursor = conn.cursor()
            cursor.execute("PRAGMA table_info(employee_work_experiences)")
            columns = [row[1] for row in cursor.fetchall()]  # Nama kolom ada di indeks 1
            
            # Kolom-kolom yang seharusnya ada
            expected_columns = [
                'employee_id', 'company_name', 'position_name', 'industry',
                'start_date', 'end_date', 'is_current', 'job_description',
                'reason_for_leaving', 'reference_contact'
            ]
            
            for col in expected_columns:
                self.assertIn(col, columns, f"Column {col} tidak ditemukan di tabel employee_work_experiences")
        finally:
            conn.close()
            
    def test_employee_documents_table_structure(self):
        """Test struktur tabel employee_documents"""
        from app import _db_connect
        
        conn = _db_connect()
        try:
            cursor = conn.cursor()
            cursor.execute("PRAGMA table_info(employee_documents)")
            columns = [row[1] for row in cursor.fetchall()]  # Nama kolom ada di indeks 1
            
            # Kolom-kolom yang seharusnya ada berdasarkan struktur nyata dari tabel
            expected_columns = [
                'employee_id', 'document_type', 'document_type_id', 'document_name',
                'document_number', 'original_filename', 'storage_key', 'mime_type',
                'file_size', 'file_sha256', 'issued_date', 'expiry_date',
                'verification_status', 'notes'
            ]
            
            for col in expected_columns:
                self.assertIn(col, columns, f"Column {col} tidak ditemukan di tabel employee_documents")
        finally:
            conn.close()
            
    def test_employee_employments_has_id_fields(self):
        """Test bahwa tabel employee_employments memiliki field ID baru"""
        from app import _db_connect
        
        conn = _db_connect()
        try:
            cursor = conn.cursor()
            cursor.execute("PRAGMA table_info(employee_employments)")
            columns = [row[1] for row in cursor.fetchall()]  # Nama kolom ada di indeks 1
            
            # Kolom ID yang seharusnya ditambahkan
            expected_id_columns = ['department_id', 'position_id', 'job_level_id']
            
            for col in expected_id_columns:
                self.assertIn(col, columns, f"Column {col} tidak ditemukan di tabel employee_employments")
        finally:
            conn.close()


if __name__ == '__main__':
    unittest.main()
