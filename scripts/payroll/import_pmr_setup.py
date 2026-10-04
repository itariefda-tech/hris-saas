"""Extract only PT. PRIMA MAKMUR BITUNG Site/Position rates into ignored private local storage."""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from services.payroll_setup import SOURCE_PROJECT, extract_workbook, resolve_setup_site

def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('workbook', type=Path)
    parser.add_argument('--tenant-id', type=int, required=True)
    parser.add_argument('--site-id', type=int, help='ID Site tujuan; tanpa --database mempertahankan binding eksplisit legacy.')
    parser.add_argument('--database', type=Path, help='SQLite tujuan, dibuka read-only untuk mencari nama Site canonical dalam tenant.')
    parser.add_argument('--output-dir', type=Path, default=Path(__file__).resolve().parents[2] / 'instance/private/payroll-setup')
    args = parser.parse_args(argv)
    if args.tenant_id <= 0 or (args.site_id is not None and args.site_id <= 0):
        parser.error('Tenant dan Site ID harus positif.')
    site_id = args.site_id
    if args.database:
        try:
            conn = sqlite3.connect(args.database.resolve().as_uri() + '?mode=ro', uri=True)
            try:
                site_id = resolve_setup_site(conn, tenant_id=args.tenant_id, site_id=site_id)
            finally:
                conn.close()
        except (sqlite3.Error, ValueError) as exc:
            parser.error(str(exc))
    elif site_id is None:
        parser.error('Gunakan --database untuk memetakan nama Site tujuan, atau --site-id yang telah diverifikasi.')
    target = args.output_dir / str(args.tenant_id) / f'{site_id}.json'
    if target.exists():
        raise SystemExit('Extract sudah ada; gunakan directory baru untuk meninjau perubahan sumber.')
    source = extract_workbook(args.workbook, tenant_id=args.tenant_id, site_id=site_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(source, ensure_ascii=False), encoding='utf-8')
    print(f'{SOURCE_PROJECT}: Site ID {site_id}, {len(source["rates"])} tarif bulan/jabatan disiapkan. Tidak ada identitas employee yang disalin.')


if __name__ == '__main__':
    main()
