"""Explicit additive Payroll setup migrations, never application startup."""
import argparse
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from services.payroll_setup_configuration import install_employee_policy_schema, install_schema


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--database', required=True, type=Path)
    args = parser.parse_args()
    if not args.database.is_file(): parser.error('Database target harus sudah ada; periksa environment dan backup sebelum migrasi.')
    conn = sqlite3.connect(args.database.resolve().as_uri() + '?mode=rw', uri=True)
    try:
        install_schema(conn)
        install_employee_policy_schema(conn)
        print('Konfigurasi Payroll Project dan draft policy Employee: migrasi additive selesai; tidak ada tarif, persetujuan atau payroll yang dibuat.')
    finally: conn.close()


if __name__ == '__main__': main()
