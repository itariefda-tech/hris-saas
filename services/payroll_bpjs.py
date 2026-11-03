"""Official 2026 PPU BPJS rules. No workbook inputs or mutable statutory rates.

Project operational defaults and Employee reported wages are stored by the existing
Setup Configuration revision owner. Employee Finance owns membership identity.
"""
from copy import deepcopy
from decimal import Decimal, InvalidOperation
import re


RULE_VERSION = 'ID_BPJS_PPU_2026_V1'
PROGRAMS = ('HEALTH', 'JKK', 'JKM', 'JHT', 'JP')
RISKS = {'VERY_LOW': '0.24', 'LOW': '0.54', 'MEDIUM': '0.89', 'HIGH': '1.27', 'VERY_HIGH': '1.74'}
REFERENCES = [
    {'title': 'JKN: Perpres 82/2018 jo 64/2020 jo 59/2024',
     'url': 'https://peraturan.bpk.go.id/Download/127554/Perpres%20Nomor%2064%20Tahun%202020.pdf'},
    {'title': 'JKK/JKM: PP 44/2015 jo 49/2023; JHT: PP 46/2015; JP: PP 45/2015',
     'url': 'https://www.bpjsketenagakerjaan.go.id/penerima-upah.html'},
    {'title': 'Plafon JP Maret 2026: BPJSTK B/1226/022026 (salinan surat)',
     'url': 'https://494075.fs1.hubspotusercontent-na1.net/hubfs/494075/compliance-portal/notification-number-b1226022026.pdf'},
    {'title': 'JKP: PP 37/2021 jo PP 6/2025',
     'url': 'https://www.bpjsketenagakerjaan.go.id/assets/uploads/peraturan/PP_Nomor_6_Tahun_2025.pdf'},
    {'title': 'Panduan JKN: keluarga tambahan dan surat kuasa pemotongan',
     'url': 'https://web.bpjs-kesehatan.go.id/uploads/information/4bd28c6ea8f022040f6eb93cfcd6e723.pdf'},
]


class BpjsError(ValueError):
    pass


def defaults():
    return dict(rule_version=RULE_VERSION, minimum_wage='', minimum_wage_region='',
                minimum_wage_reference='', company_registration_number='', jkk_risk='UNRESOLVED', health_wage='', tk_wage='',
                participation={program: 'UNRESOLVED' for program in PROGRAMS},
                nonparticipation_reason='', health_extra_dependents='0', health_family_consent='')


def amount(value, *, optional=False):
    if optional and value == '':
        return None
    if not isinstance(value, str) or not re.fullmatch(r'\d{1,12}(?:\.\d{1,2})?', value):
        raise BpjsError('Nominal BPJS harus berupa angka positif dengan maksimal dua desimal.')
    try:
        result = Decimal(value)
    except InvalidOperation as exc:
        raise BpjsError('Nominal BPJS tidak valid.') from exc
    if result <= 0 or result > Decimal('100000000000'):
        raise BpjsError('Nominal upah BPJS harus lebih dari nol dan maksimal 100 miliar rupiah.')
    return result


def normalize(policy, *, employee=False):
    expected = defaults()
    if not isinstance(policy, dict) or set(policy) != set(expected):
        raise BpjsError('Konfigurasi BPJS resmi tidak lengkap.')
    if policy['rule_version'] != RULE_VERSION:
        raise BpjsError('Versi aturan BPJS tidak didukung.')
    for key in set(expected) - {'participation'}:
        if not isinstance(policy[key], str) or len(policy[key]) > 500:
            raise BpjsError('Field BPJS tidak valid.')
    result = deepcopy(policy)
    if result['health_extra_dependents'] == '':
        result['health_extra_dependents'] = '0'
    for key in ('minimum_wage', 'health_wage', 'tk_wage'):
        amount(result[key], optional=True)
    if result['minimum_wage'] and amount(result['minimum_wage']) > Decimal('12000000'):
        raise BpjsError('Upah minimum JKN tidak boleh melampaui plafon 12 juta rupiah.')
    if not re.fullmatch(r'\d{1,2}', result['health_extra_dependents']) or int(result['health_extra_dependents']) > 20:
        raise BpjsError('Jumlah keluarga tambahan BPJS harus 0–20 orang.')
    if result['jkk_risk'] not in {'UNRESOLVED', *RISKS}:
        raise BpjsError('Pilih salah satu kelas risiko JKK resmi.')
    states = result['participation']
    if not isinstance(states, dict) or set(states) != set(PROGRAMS) or any(
            value not in ('UNRESOLVED', 'ACTIVE', 'INACTIVE') for value in states.values()):
        raise BpjsError('Status kepesertaan BPJS per program tidak valid.')
    if int(result['health_extra_dependents']) and (not result['health_family_consent'].strip() or states['HEALTH'] != 'ACTIVE'):
        raise BpjsError('Keluarga tambahan memerlukan kepesertaan Kesehatan aktif dan rujukan surat kuasa pemotongan.')
    if not employee and (result['health_wage'] or result['tk_wage'] or
                         any(value != 'UNRESOLVED' for value in states.values()) or result['nonparticipation_reason'] or
                         result['health_extra_dependents'] != '0' or result['health_family_consent']):
        raise BpjsError('Upah dan kepesertaan BPJS hanya diisi pada scope Employee.')
    if 'INACTIVE' in states.values() and not result['nonparticipation_reason'].strip():
        raise BpjsError('Isi alasan untuk program BPJS yang tidak dihitung.')
    return result


def rules(period, risk='UNRESOLVED'):
    if not isinstance(period, str) or not re.fullmatch(r'2026-(?:0[1-9]|1[0-2])', period):
        raise BpjsError('Aturan BPJS ini hanya berlaku untuk bulan iuran tahun 2026.')
    return [
        dict(program='HEALTH', label='BPJS Kesehatan', employee_rate='1', employer_rate='4', cap='12000000', floor='UPAH_MINIMUM'),
        dict(program='JKK', label='Jaminan Kecelakaan Kerja', employee_rate='0', employer_rate=RISKS.get(risk, ''), cap='', floor=''),
        dict(program='JKM', label='Jaminan Kematian', employee_rate='0', employer_rate='0.3', cap='', floor=''),
        dict(program='JHT', label='Jaminan Hari Tua', employee_rate='2', employer_rate='3.7', cap='', floor=''),
        dict(program='JP', label='Jaminan Pensiun', employee_rate='1', employer_rate='2',
             cap='10547400' if period < '2026-03' else '11086300', floor=''),
    ]


def finance_membership(conn, tenant_id, employee_id):
    """Read only canonical Employee Finance; never copy identity to Payroll masters."""
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='employee_payroll_finance_profiles'").fetchone():
        return {}
    row = conn.execute('''SELECT f.bpjs_health_number,f.bpjs_employment_number,
        f.bpjs_health_status,f.bpjs_employment_status
        FROM employee_payroll_finance_profiles f JOIN employees e ON e.id=f.employee_id
        WHERE f.employee_id=? AND e.tenant_id=? AND f.deleted_at IS NULL''',
        (employee_id, tenant_id)).fetchone()
    return dict(row) if row else {}


def contract(policy, period, *, employee=False, finance=None, saved=False):
    policy = normalize(policy, employee=employee)
    finance = finance or {}
    pending = []
    try:
        programs = rules(period, policy['jkk_risk'])
    except BpjsError as exc:
        programs = []
        pending.append(str(exc))
    if not saved:
        pending.append('Simpan setup BPJS pada scope ini terlebih dahulu.')
    if not employee:
        if not policy['minimum_wage'] or not policy['minimum_wage_region'].strip() or not policy['minimum_wage_reference'].strip():
            pending.append('Lengkapi wilayah, upah minimum 2026 dan rujukan keputusannya.')
        if policy['jkk_risk'] == 'UNRESOLVED':
            pending.append('Pilih kelas risiko JKK sesuai pendaftaran perusahaan.')
        if not policy['company_registration_number'].strip():
            pending.append('Isi NPP BPJS Ketenagakerjaan yang menaungi Project.')
    else:
        states = policy['participation']
        if 'UNRESOLVED' in states.values():
            pending.append('Verifikasi status kelima program BPJS Employee.')
        if states['HEALTH'] == 'ACTIVE':
            if not policy['health_wage']:
                pending.append('Isi upah bulanan yang dilaporkan untuk BPJS Kesehatan.')
            if not policy['minimum_wage'] or not policy['minimum_wage_region'].strip() or not policy['minimum_wage_reference'].strip():
                pending.append('Lengkapi upah minimum, wilayah dan rujukan keputusan Project.')
            if not finance.get('bpjs_health_number') or str(finance.get('bpjs_health_status', '')).upper() != 'ACTIVE':
                pending.append('Nomor dan status ACTIVE BPJS Kesehatan harus tersedia di Employee Finance.')
        if any(states[p] == 'ACTIVE' for p in ('JKK', 'JKM', 'JHT', 'JP')):
            if not policy['tk_wage']:
                pending.append('Isi upah bulanan yang dilaporkan untuk BPJS Ketenagakerjaan.')
            if not finance.get('bpjs_employment_number') or str(finance.get('bpjs_employment_status', '')).upper() != 'ACTIVE':
                pending.append('Nomor dan status ACTIVE BPJS Ketenagakerjaan harus tersedia di Employee Finance.')
        if states['JKK'] == 'ACTIVE' and policy['jkk_risk'] == 'UNRESOLVED':
            pending.append('Pilih kelas risiko JKK sesuai pendaftaran perusahaan.')
        if any(states[p] == 'ACTIVE' for p in ('JKK','JKM','JHT','JP')) and not policy['company_registration_number'].strip():
            pending.append('Isi NPP BPJS Ketenagakerjaan yang menaungi Employee.')
    result = dict(rule_version=RULE_VERSION, policy=policy, period=period, programs=programs,
                  references=REFERENCES, ready=not pending, pending=pending, calculation=None,
                  membership={key: ('••••' + str(value)[-4:] if key.endswith('_number') and value else value)
                              for key, value in finance.items()})
    if employee and not pending:
        result['calculation'] = calculate(policy, period)
    return result


def calculate(policy, period):
    """Exact decimal amounts; no Attendance proration, spreadsheet nominal or tax logic."""
    policy = normalize(policy, employee=True)
    employee_items, company_items, rows = {}, {}, []
    for rule in rules(period, policy['jkk_risk']):
        program = rule['program']
        state = policy['participation'][program]
        if state == 'UNRESOLVED':
            raise BpjsError('Kepesertaan BPJS belum diverifikasi.')
        base = Decimal(0)
        if state == 'ACTIVE':
            base = amount(policy['health_wage' if program == 'HEALTH' else 'tk_wage'])
            if program == 'HEALTH':
                base = max(base, amount(policy['minimum_wage']))
            if rule['cap']:
                base = min(base, Decimal(rule['cap']))
            if not rule['employer_rate']:
                raise BpjsError('Kelas risiko JKK belum dipilih.')
        employee_value = base * Decimal(rule['employee_rate']) / 100
        employer_value = base * Decimal(rule['employer_rate'] or '0') / 100
        key = 'kesehatan' if program == 'HEALTH' else program.lower()
        employee_items[key] = employee_value
        company_items[key] = employer_value
        rows.append({**rule, 'status': state, 'base': str(base),
                     'employee_amount': str(employee_value), 'employer_amount': str(employer_value)})
        if program == 'HEALTH' and int(policy['health_extra_dependents']):
            extra = base * Decimal(policy['health_extra_dependents']) / 100
            employee_items['kesehatan_keluarga'] = extra
            rows.append(dict(program='HEALTH_FAMILY', label='Keluarga tambahan BPJS Kesehatan',
                employee_rate=str(int(policy['health_extra_dependents'])), employer_rate='0',
                base=str(base), employee_amount=str(extra), employer_amount='0', status='ACTIVE',
                consent_reference=policy['health_family_consent']))
    return dict(enabled=any(value == 'ACTIVE' for value in policy['participation'].values()),
                rule_version=RULE_VERSION, period=period,
                kesehatan_enabled=policy['participation']['HEALTH'] == 'ACTIVE',
                tk_enabled=any(policy['participation'][p] == 'ACTIVE' for p in ('JKK','JKM','JHT','JP')),
                employee_total=float(sum(employee_items.values(), Decimal(0))),
                company_total=float(sum(company_items.values(), Decimal(0))),
                items={'employee': {key: float(value) for key,value in employee_items.items()},
                       'company': {key: float(value) for key,value in company_items.items()}},
                programs=rows, wage_source='REPORTED_MONTHLY_WAGE',
                jkp_additional_employee_amount='0', jkp_additional_employer_amount='0')


def resolve_for_payroll(conn, tenant_id, site_id, employee_id, period, *, required=False):
    """Use an explicit saved Employee snapshot, never a Project-wide enrollment guess."""
    from services.payroll_setup_configuration import SetupConfigurationService
    service = SetupConfigurationService(conn, tenant_id, site_id,
        {'tenant_id': tenant_id, 'site_id': site_id, 'fingerprint': 'official-bpjs'})
    finance = finance_membership(conn, tenant_id, employee_id)
    required = required or any(str(finance.get(key, '')).upper() == 'ACTIVE'
                              for key in ('bpjs_health_status','bpjs_employment_status'))
    if not service.employee_policy_available():
        if required:
            raise BpjsError('Lengkapi Setup Payroll → Employee → BPJS resmi sebelum Generate.')
        return None
    revision = service.latest_employee_policy(period, employee_id)
    policy = revision['settings'].get('bpjs_policy') if revision else None
    if policy is None:
        if required:
            raise BpjsError('Simpan setup BPJS resmi Employee untuk periode Payroll ini sebelum Generate.')
        return None
    preview = contract(policy, revision['settings']['bpjs_period'], employee=True,
        finance=finance, saved=True)
    if not preview['ready']:
        raise BpjsError('Setup BPJS belum lengkap: ' + ' '.join(preview['pending']))
    return {**preview['calculation'], 'configuration_revision_id': revision['id'],
            'configuration_version': revision['version_no'], 'site_id': site_id,
            'employee_id': employee_id, 'payroll_period': period, 'policy_snapshot': policy,
            'membership_snapshot': preview['membership']}
