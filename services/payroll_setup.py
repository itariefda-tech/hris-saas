"""Payroll setup from explicitly bound, private per-tenant/Site workbook extracts.

Setup validates configuration only. It never authorizes a payroll calculation.
"""
import calendar
import hashlib
import json
import re
from datetime import date, timedelta
from pathlib import Path

from services.payroll_design import decimal_input

VERSION = 'gmi.project-setup.v1'
SOURCE_PROJECT = 'PT. PRIMA MAKMUR BITUNG'
WORKBOOK_PROJECT_ALIAS = 'PMR BITUNG'
COMPONENTS = (
    ('BASE', 'Gaji Pokok', 'F'), ('FIX_OT', 'Tunjangan FIX OT', 'G'),
    ('POSITION_ALLOWANCE', 'Tunjangan Jabatan', 'H'),
    ('DAILY_ALLOWANCE', 'Tunjangan Harian', 'I'),
    ('SHIFT_ALLOWANCE', 'Tunjangan Shift', 'J'),
    ('TRANSPORT', 'Tunjangan Transport', 'K'), ('OTHER', 'Lain Lain', 'L'),
)


def normalized_project_name(value):
    return ' '.join(str(value or '').upper().split())


def resolve_setup_site(conn, *, tenant_id, site_id=None):
    """Resolve the destination identity inside its tenant, never reuse local IDs."""
    rows = conn.execute('SELECT id, name FROM sites WHERE tenant_id = ?', (tenant_id,)).fetchall()
    matches = [row for row in rows if normalized_project_name(row[1]) == SOURCE_PROJECT
               and (site_id is None or row[0] == site_id)]
    if not matches:
        raise ValueError(f'Site {SOURCE_PROJECT} tidak ditemukan pada tenant tujuan; periksa tenant dan Site ID.')
    if len(matches) != 1:
        raise ValueError(f'Nama Site {SOURCE_PROJECT} ganda pada tenant tujuan; pilih --site-id secara eksplisit.')
    return int(matches[0][0])


def setup_decimal(value, *, maximum='1000000000000'):
    try:
        return decimal_input(value, maximum=maximum)
    except ValueError as exc:
        raise ValueError('Nilai setup harus berupa angka desimal non-negatif dalam batas yang diizinkan.') from exc


def extract_workbook(path, *, tenant_id, site_id):
    # Optional importer dependency; the HTTP runtime reads JSON, never the workbook.
    import openpyxl
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        sheet = workbook['Lookup']
        if [sheet.cell(5, col).value for col in (1, 2, 4, 6, 13)] != [
                'Project', 'Month', 'Title', 'Base Salary', 'Schedule']:
            raise ValueError('Struktur sumber tarif tidak sesuai.')
        rows, seen = [], set()
        for row in sheet.iter_rows(min_row=6, max_col=13):
            if normalized_project_name(row[0].value) not in {SOURCE_PROJECT, WORKBOOK_PROJECT_ALIAS}:
                continue
            month_name = str(row[1].value or '').strip()
            months = {name.lower(): i for i, name in enumerate(calendar.month_name) if i}
            month = months.get(month_name.lower())
            position = str(row[3].value or '').strip().upper()
            if not month or not position or (month, position) in seen:
                raise ValueError('Bulan/jabatan Lookup tidak valid atau ganda.')
            seen.add((month, position))
            components = []
            for offset, (code, name, column) in enumerate(COMPONENTS, start=5):
                value = row[offset].value
                if isinstance(value, bool):
                    raise ValueError('Tarif Lookup tidak valid.')
                value = None if value is None else format(setup_decimal(str(value)), 'f')
                components.append(dict(code=code, name=name, value=value,
                                       locator=f'Lookup!{column}{row[0].row}'))
            schedule = format(setup_decimal(str(row[12].value), maximum='366'), 'f')
            if setup_decimal(schedule) <= 0:
                raise ValueError('Schedule Lookup harus positif.')
            rows.append(dict(key=f'{month:02d}:{position}', month=month, position=position,
                             scheduled_days=schedule, components=components))
        if not rows:
            raise ValueError(f'{SOURCE_PROJECT} tidak ditemukan pada Lookup.')
        return dict(version=VERSION, tenant_id=int(tenant_id), site_id=int(site_id),
                    source_project=SOURCE_PROJECT, filename=Path(path).name,
                    fingerprint=hashlib.sha256(Path(path).read_bytes()).hexdigest(),
                    source_notes=[
                        f"REPORT!D3: {workbook['REPORT']['D3'].value}",
                        f"Timesheet!N6/AB6: {workbook['Timesheet']['N6'].value} / {workbook['Timesheet']['AB6'].value}.",
                        'Lookup menyediakan tarif per bulan dan jabatan tanpa tahun efektif. Pilih periode setup secara eksplisit.',
                    ], rates=rows)
    finally:
        workbook.close()


def load_source(directory, *, tenant_id, site_id, project_name=None):
    # The selected Site identity is sites.id scoped by tenant. Project labels in
    # source workbooks are provenance and may differ from the canonical Site name.
    path = Path(directory) / str(int(tenant_id)) / f'{int(site_id)}.json'
    try:
        source = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    if (not isinstance(source, dict) or source.get('version') != VERSION or source.get('tenant_id') != tenant_id
            or source.get('site_id') != site_id
            or not isinstance(source.get('source_project'), str)
            or not source['source_project'].strip()):
        return None
    if (not isinstance(source.get('rates'), list) or not source['rates']
            or not isinstance(source.get('filename'), str)
            or not isinstance(source.get('fingerprint'), str)
            or not isinstance(source.get('source_notes'), list)):
        return None
    try:
        keys = set()
        for rate in source['rates']:
            if (rate['key'] in keys or type(rate['month']) is not int or not 1 <= rate['month'] <= 12
                    or not isinstance(rate['position'], str) or not rate['position']
                    or rate['key'] != f"{rate['month']:02d}:{rate['position']}"):
                return None
            keys.add(rate['key'])
            if setup_decimal(rate['scheduled_days'], maximum='366') <= 0:
                return None
            if [row['code'] for row in rate['components']] != [code for code, _, _ in COMPONENTS]:
                return None
            for row in rate['components']:
                if not isinstance(row['name'], str) or not isinstance(row['locator'], str):
                    return None
                if row['value'] is not None:
                    setup_decimal(row['value'])
        if not all(isinstance(note, str) for note in source['source_notes']):
            return None
        defaults = source.get('configuration_defaults')
        if defaults is not None:
            required = {'period','inactive_blank_components','reason'}
            optional = {'tax_method','rounding','tax_rule_reference','recommendation_reference'}
            if (not isinstance(defaults, dict) or not required <= set(defaults) or set(defaults) - required - optional
                    or not isinstance(defaults['period'], str) or not re.fullmatch(r'\d{4}-\d{2}', defaults['period'])
                    or type(defaults['inactive_blank_components']) is not bool or not isinstance(defaults['reason'], str)):
                return None
            if defaults.get('tax_method','UNRESOLVED') not in ('UNRESOLVED','GROSS','NET','GROSS_UP') or defaults.get('rounding','UNRESOLVED') not in ('UNRESOLVED','HALF_UP_IDR'):
                return None
            if any(not isinstance(defaults.get(key,''),str) or len(defaults.get(key,''))>1000 for key in optional):
                return None
            year, month = map(int, defaults['period'].split('-'))
            if not 1900 <= year <= 9998 or not 1 <= month <= 12:
                return None
    except (KeyError, TypeError, ValueError):
        return None
    # Keep the original source label for provenance. The API separately returns
    # the canonical Site name from the tenant-scoped Site record.
    return source


def setup_contract(source, project):
    return dict(version=VERSION, mode='PROJECT_SETUP', production_authorized=False,
                can_calculate_real_gmi=False,
                project=dict(site_id=project['id'], name=project['name']),
                source={key: source[key] for key in ('filename', 'fingerprint', 'source_project', 'source_notes')},
                rates=source['rates'], scheme='CUTOFF_16_15',
                configuration_defaults=source.get('configuration_defaults'))


def validate_setup(payload, source):
    if not isinstance(payload, dict) or set(payload) != {'period', 'rate_key', 'components', 'source_fingerprint'}:
        raise ValueError('Konfigurasi setup tidak lengkap atau memiliki field tidak dikenal.')
    if payload['source_fingerprint'] != source['fingerprint']:
        raise ValueError('Sumber tarif berubah. Muat ulang Setup Payroll.')
    period = payload['period']
    if not isinstance(period, str) or not re.fullmatch(r'\d{4}-\d{2}', period):
        raise ValueError('Pilih bulan periode setup.')
    year, month = map(int, period.split('-'))
    if not 1900 <= year <= 9998 or not 1 <= month <= 12:
        raise ValueError('Bulan periode setup tidak valid.')
    rate = next((row for row in source['rates'] if row['key'] == payload['rate_key']), None)
    if not rate or rate['month'] != month:
        raise ValueError('Pilih jabatan dengan tarif sumber untuk bulan periode setup.')
    components = payload['components']
    if not isinstance(components, list) or len(components) != len(COMPONENTS):
        raise ValueError('Komponen setup tidak lengkap.')
    seen = set()
    for row in components:
        if not isinstance(row, dict) or set(row) != {'code', 'value'}:
            raise ValueError('Format komponen setup tidak valid.')
        if row['code'] not in {code for code, _, _ in COMPONENTS} or row['code'] in seen:
            raise ValueError('Komponen setup tidak valid atau ganda.')
        seen.add(row['code'])
        setup_decimal(row['value'])
    first = date(year, month, 1)
    previous = first - timedelta(days=1)
    return dict(mode='PROJECT_SETUP', production_authorized=False, can_calculate_real_gmi=False,
                period_start=previous.replace(day=16).isoformat(),
                period_end=first.replace(day=15).isoformat(), position=rate['position'],
                scheduled_days=rate['scheduled_days'], final_net_pay=None,
                pending=['Tanggal berlaku tarif dan persetujuan kompensasi',
                         'Sumber Timesheet/Overtime approved dan locked',
                         'Konfigurasi BPJS/PPh21 dan payroll run'])
