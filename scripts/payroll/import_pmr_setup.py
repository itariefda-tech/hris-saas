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
    parser.add_argument('--setup-period', help='Periode konfigurasi yang ditetapkan operator, YYYY-MM; tidak berasal dari tahun Lookup.')
    parser.add_argument('--inactive-blank-components', action='store_true', help='Keputusan eksplisit: komponen tarif kosong nonaktif hanya pada --setup-period.')
    parser.add_argument('--tax-method', choices=('GROSS','NET','GROSS_UP'), help='Metode yang dipilih untuk --setup-period; tidak disimpulkan otomatis dari workbook.')
    parser.add_argument('--rounding', choices=('HALF_UP_IDR',), help='Pembulatan hasil akhir earning non-statutory pada --setup-period; tidak membulatkan perhitungan antara atau statutory.')
    parser.add_argument('--tax-rule-reference', default='', help='Referensi aturan untuk review, bukan bukti statutory final.')
    parser.add_argument('--recommendation-reference', default='', help='Jejak rekomendasi periode, termasuk sumber workbook dan referensi publik.')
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
    if any((args.inactive_blank_components,args.tax_method,args.rounding,args.tax_rule_reference,args.recommendation_reference)) and not args.setup_period:
        parser.error('Keputusan konfigurasi membutuhkan --setup-period.')
    if len(args.tax_rule_reference)>500 or len(args.recommendation_reference)>1000:
        parser.error('Referensi konfigurasi terlalu panjang.')
    if args.setup_period:
        from services.payroll_setup_configuration import period_dates
        period_dates(args.setup_period)
        source['configuration_defaults'] = dict(period=args.setup_period,
            inactive_blank_components=args.inactive_blank_components,
            reason='Periode dan perlakuan tarif kosong ditetapkan eksplisit oleh operator saat ekstraksi.')
        for key in ('tax_method','rounding','tax_rule_reference','recommendation_reference'):
            value=getattr(args,key)
            if value:source['configuration_defaults'][key]=value
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(source, ensure_ascii=False), encoding='utf-8')
    print(f'{SOURCE_PROJECT}: Site ID {site_id}, {len(source["rates"])} tarif bulan/jabatan disiapkan. Tidak ada identitas employee yang disalin.')


if __name__ == '__main__':
    main()
