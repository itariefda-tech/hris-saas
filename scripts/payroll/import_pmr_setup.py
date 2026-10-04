"""Extract only PMR Bitung Site/Position rates into ignored private local storage."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from services.payroll_setup import extract_workbook

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('workbook', type=Path)
    parser.add_argument('--tenant-id', type=int, required=True)
    parser.add_argument('--site-id', type=int, required=True)
    parser.add_argument('--output-dir', type=Path, default=Path(__file__).resolve().parents[2] / 'instance/private/payroll-setup')
    args = parser.parse_args()
    source = extract_workbook(args.workbook, tenant_id=args.tenant_id, site_id=args.site_id)
    target = args.output_dir / str(args.tenant_id) / f'{args.site_id}.json'
    if target.exists():
        raise SystemExit('Extract sudah ada; gunakan directory baru untuk meninjau perubahan sumber.')
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(source, ensure_ascii=False), encoding='utf-8')
    print(f'PMR Bitung: {len(source["rates"])} tarif bulan/jabatan disiapkan. Tidak ada identitas employee yang disalin.')
