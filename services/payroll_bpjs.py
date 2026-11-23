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

INDONESIA_PROVINCES_UMP_2026 = [
    {"code": "ACEH", "name": "ACEH", "ump": "3932552", "reference": "Kepgub Aceh No. 560/2025 tentang UMP Aceh Tahun 2026"},
    {"code": "SUMATERA_UTARA", "name": "SUMATERA UTARA", "ump": "3228701", "reference": "Kepgub Sumatera Utara No. 188.44/2025 tentang UMP Sumut Tahun 2026"},
    {"code": "SUMATERA_BARAT", "name": "SUMATERA BARAT", "ump": "3214846", "reference": "Kepgub Sumatera Barat No. 560/2025 tentang UMP Sumbar Tahun 2026"},
    {"code": "RIAU", "name": "RIAU", "ump": "3780495", "reference": "Kepgub Riau No. Kpts.560/2025 tentang UMP Riau Tahun 2026"},
    {"code": "JAMBI", "name": "JAMBI", "ump": "3471497", "reference": "Kepgub Jambi No. 560/2025 tentang UMP Jambi Tahun 2026"},
    {"code": "SUMATERA_SELATAN", "name": "SUMATERA SELATAN", "ump": "3942963", "reference": "Kepgub Sumatera Selatan No. 560/2025 tentang UMP Sumsel Tahun 2026"},
    {"code": "BENGKULU", "name": "BENGKULU", "ump": "2827250", "reference": "Kepgub Bengkulu No. 560/2025 tentang UMP Bengkulu Tahun 2026"},
    {"code": "LAMPUNG", "name": "LAMPUNG", "ump": "3047734", "reference": "Kepgub Lampung No. G/560/2025 tentang UMP Lampung Tahun 2026"},
    {"code": "KEP_BANGKA_BELITUNG", "name": "KEPULAUAN BANGKA BELITUNG", "ump": "4035000", "reference": "Kepgub Bangka Belitung No. 188.44/2025 tentang UMP Babel Tahun 2026"},
    {"code": "KEP_RIAU", "name": "KEPULAUAN RIAU", "ump": "3879520", "reference": "Kepgub Kepulauan Riau No. 560/2025 tentang UMP Kepri Tahun 2026"},
    {"code": "DKI_JAKARTA", "name": "DKI JAKARTA", "ump": "5729876", "reference": "Kepgub DKI Jakarta No. 1024/2025 tentang UMP DKI Jakarta Tahun 2026"},
    {"code": "JAWA_BARAT", "name": "JAWA BARAT", "ump": "2317601", "reference": "Kepgub Jawa Barat No. 561/2025 tentang UMP Jawa Barat Tahun 2026"},
    {"code": "JAWA_TENGAH", "name": "JAWA TENGAH", "ump": "2327386", "reference": "Kepgub Jawa Tengah No. 561/2025 tentang UMP Jawa Tengah Tahun 2026"},
    {"code": "DI_YOGYAKARTA", "name": "DI YOGYAKARTA", "ump": "2417495", "reference": "Kepgub DI Yogyakarta No. 561/2025 tentang UMP DIY Tahun 2026"},
    {"code": "JAWA_TIMUR", "name": "JAWA TIMUR", "ump": "2446880", "reference": "Kepgub Jawa Timur No. 188/2025 tentang UMP Jawa Timur Tahun 2026"},
    {"code": "BANTEN", "name": "BANTEN", "ump": "3100881", "reference": "Kepgub Banten No. 561/2025 tentang UMP Banten Tahun 2026"},
    {"code": "BALI", "name": "BALI", "ump": "3207459", "reference": "Kepgub Bali No. 561/2025 tentang UMP Bali Tahun 2026"},
    {"code": "NUSA_TENGGARA_BARAT", "name": "NUSA TENGGARA BARAT", "ump": "2673861", "reference": "Kepgub NTB No. 560/2025 tentang UMP NTB Tahun 2026"},
    {"code": "NUSA_TENGGARA_TIMUR", "name": "NUSA TENGGARA TIMUR", "ump": "2455896", "reference": "Kepgub NTT No. 560/2025 tentang UMP NTT Tahun 2026"},
    {"code": "KALIMANTAN_BARAT", "name": "KALIMANTAN BARAT", "ump": "3054552", "reference": "Kepgub Kalimantan Barat No. 560/2025 tentang UMP Kalbar Tahun 2026"},
    {"code": "KALIMANTAN_TENGAH", "name": "KALIMANTAN TENGAH", "ump": "3686138", "reference": "Kepgub Kalimantan Tengah No. 560/2025 tentang UMP Kalteng Tahun 2026"},
    {"code": "KALIMANTAN_SELATAN", "name": "KALIMANTAN SELATAN", "ump": "3686138", "reference": "Kepgub Kalimantan Selatan No. 560/2025 tentang UMP Kalsel Tahun 2026"},
    {"code": "KALIMANTAN_TIMUR", "name": "KALIMANTAN TIMUR", "ump": "3759313", "reference": "Kepgub Kalimantan Timur No. 560/2025 tentang UMP Kaltim Tahun 2026"},
    {"code": "KALIMANTAN_UTARA", "name": "KALIMANTAN UTARA", "ump": "3770000", "reference": "Kepgub Kalimantan Utara No. 560/2025 tentang UMP Kaltara Tahun 2026"},
    {"code": "SULAWESI_UTARA", "name": "SULAWESI UTARA", "ump": "4002630", "reference": "Kepgub Sulawesi Utara No. 560/2025 tentang UMP Sulut / UMK Bitung Tahun 2026"},
    {"code": "SULAWESI_TENGAH", "name": "SULAWESI TENGAH", "ump": "3179565", "reference": "Kepgub Sulawesi Tengah No. 560/2025 tentang UMP Sulteng Tahun 2026"},
    {"code": "SULAWESI_SELATAN", "name": "SULAWESI SELATAN", "ump": "3921088", "reference": "Kepgub Sulawesi Selatan No. 560/2025 tentang UMP Sulsel Tahun 2026"},
    {"code": "SULAWESI_TENGGARA", "name": "SULAWESI TENGGARA", "ump": "3306496", "reference": "Kepgub Sulawesi Tenggara No. 560/2025 tentang UMP Sultra Tahun 2026"},
    {"code": "GORONTALO", "name": "GORONTALO", "ump": "3405144", "reference": "Kepgub Gorontalo No. 560/2025 tentang UMP Gorontalo Tahun 2026"},
    {"code": "SULAWESI_BARAT", "name": "SULAWESI BARAT", "ump": "3315935", "reference": "Kepgub Sulawesi Barat No. 560/2025 tentang UMP Sulbar Tahun 2026"},
    {"code": "MALUKU", "name": "MALUKU", "ump": "3334499", "reference": "Kepgub Maluku No. 560/2025 tentang UMP Maluku Tahun 2026"},
    {"code": "MALUKU_UTARA", "name": "MALUKU UTARA", "ump": "3552840", "reference": "Kepgub Maluku Utara No. 560/2025 tentang UMP Malut Tahun 2026"},
    {"code": "PAPUA_BARAT", "name": "PAPUA BARAT", "ump": "3840947", "reference": "Kepgub Papua Barat No. 560/2025 tentang UMP Papua Barat Tahun 2026"},
    {"code": "PAPUA_BARAT_DAYA", "name": "PAPUA BARAT DAYA", "ump": "3766000", "reference": "Kepgub Papua Barat Daya No. 560/2025 tentang UMP Papua Barat Daya Tahun 2026"},
    {"code": "PAPUA", "name": "PAPUA", "ump": "4436283", "reference": "Kepgub Papua No. 560/2025 tentang UMP Papua Tahun 2026"},
    {"code": "PAPUA_SELATAN", "name": "PAPUA SELATAN", "ump": "4508850", "reference": "Kepgub Papua Selatan No. 560/2025 tentang UMP Papua Selatan Tahun 2026"},
    {"code": "PAPUA_TENGAH", "name": "PAPUA TENGAH", "ump": "4295848", "reference": "Kepgub Papua Tengah No. 560/2025 tentang UMP Papua Tengah Tahun 2026"},
    {"code": "PAPUA_PEGUNUNGAN", "name": "PAPUA PEGUNUNGAN", "ump": "4508714", "reference": "Kepgub Papua Pegunungan No. 560/2025 tentang UMP Papua Pegunungan Tahun 2026"},
]


def indonesian_provincial_minimum_wages():
    return deepcopy(INDONESIA_PROVINCES_UMP_2026)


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
                         result['nonparticipation_reason'] or
                         result['health_extra_dependents'] != '0' or result['health_family_consent']):
        raise BpjsError('Upah dan kepesertaan BPJS hanya diisi pada scope Employee.')
    if employee and 'INACTIVE' in states.values() and not result['nonparticipation_reason'].strip():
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


def contract(policy, period, *, employee=False, finance=None, saved=False, project_policy=None):
    policy = deepcopy(policy)
    finance = finance or {}
    project_policy = project_policy or {}
    project_states = project_policy.get('participation') or {}

    if employee and project_policy:
        # Fallback fields from Project when personal has no input (empty / unresolved)
        for field in ('minimum_wage', 'minimum_wage_region', 'minimum_wage_reference', 'company_registration_number', 'jkk_risk'):
            if (not policy.get(field) or policy.get(field) == 'UNRESOLVED') and project_policy.get(field) and project_policy.get(field) != 'UNRESOLVED':
                policy[field] = project_policy[field]

        # BPJS Coverage enforcement:
        # If project is OFF (INACTIVE) -> personal MUST follow project (INACTIVE)
        # If project is ON -> personal defaults to ACTIVE (auto-fill from project) if unresolved
        part = policy.setdefault('participation', {})
        for prog in PROGRAMS:
            if project_states.get(prog) == 'INACTIVE':
                part[prog] = 'INACTIVE'
            elif part.get(prog) in (None, 'UNRESOLVED'):
                part[prog] = 'ACTIVE'

        if any(v == 'INACTIVE' for v in part.values()) and not policy.get('nonparticipation_reason', '').strip():
            policy['nonparticipation_reason'] = 'Tidak dicover oleh kebijakan Project'

    policy = normalize(policy, employee=employee)
    pending = []
    try:
        programs = rules(period, policy['jkk_risk'])
    except BpjsError as exc:
        programs = []
        pending.append(str(exc))
    if not saved:
        pending.append('Simpan setup BPJS pada scope ini terlebih dahulu.')

    for rule in programs:
        p_name = rule['program']
        if not employee:
            rule['covered'] = policy['participation'].get(p_name) != 'INACTIVE'
            rule['status'] = policy['participation'].get(p_name, 'ACTIVE')
        else:
            is_proj_covered = project_states.get(p_name) != 'INACTIVE' if project_states else True
            rule['project_covered'] = is_proj_covered
            rule['covered'] = policy['participation'].get(p_name) == 'ACTIVE' and is_proj_covered
            rule['status'] = 'INACTIVE' if not is_proj_covered else policy['participation'].get(p_name, 'ACTIVE')

    if not employee:
        health_active = policy['participation'].get('HEALTH') != 'INACTIVE'
        tk_active = any(policy['participation'].get(p) != 'INACTIVE' for p in ('JKK', 'JKM', 'JHT', 'JP'))
        jkk_active = policy['participation'].get('JKK') != 'INACTIVE'
        if health_active and (not policy['minimum_wage'] or not policy['minimum_wage_region'].strip() or not policy['minimum_wage_reference'].strip()):
            pending.append('Lengkapi wilayah, upah minimum 2026 dan rujukan keputusannya.')
        if jkk_active and policy['jkk_risk'] == 'UNRESOLVED':
            pending.append('Pilih kelas risiko JKK sesuai pendaftaran perusahaan.')
        if tk_active and not policy['company_registration_number'].strip():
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

    if not employee:
        project_coverage = {p: policy['participation'].get(p) != 'INACTIVE' for p in PROGRAMS}
    else:
        project_coverage = {p: project_states.get(p) != 'INACTIVE' for p in PROGRAMS} if project_states else None
    result = dict(rule_version=RULE_VERSION, policy=policy, period=period, programs=programs,
                  references=REFERENCES, ready=not pending, pending=pending, calculation=None,
                  provincial_minimum_wages=indonesian_provincial_minimum_wages(),
                  project_coverage=project_coverage,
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
    project_rev = service.latest(period)
    project_policy = project_rev['settings'].get('bpjs_policy') if project_rev else None

    if policy is None:
        if project_policy:
            revision = project_rev
            policy = deepcopy(project_policy)
            emp_prof = conn.execute(
                'SELECT salary_base FROM payroll_employee_profiles WHERE employee_id=? ORDER BY id DESC LIMIT 1',
                (employee_id,)
            ).fetchone()
            emp_wage = str(int(emp_prof['salary_base'])) if emp_prof and emp_prof['salary_base'] else str(policy.get('minimum_wage') or 0)
            if not policy.get('health_wage') or policy.get('health_wage') == '0':
                policy['health_wage'] = emp_wage
            if not policy.get('tk_wage') or policy.get('tk_wage') == '0':
                policy['tk_wage'] = emp_wage
        elif required:
            raise BpjsError('Simpan setup BPJS resmi Employee untuk periode Payroll ini sebelum Generate.')
        else:
            return None

    if project_policy and project_policy.get('participation'):
        proj_part = project_policy['participation']
        adjusted_policy = deepcopy(policy)
        has_adj = False
        for prog in PROGRAMS:
            if proj_part.get(prog) == 'INACTIVE' and adjusted_policy['participation'].get(prog) != 'INACTIVE':
                adjusted_policy['participation'][prog] = 'INACTIVE'
                has_adj = True
        if has_adj:
            if not adjusted_policy.get('nonparticipation_reason', '').strip():
                adjusted_policy['nonparticipation_reason'] = 'Tidak dicover oleh kebijakan Project'
            policy = adjusted_policy

    preview = contract(policy, period, employee=True,
        finance=finance, saved=True, project_policy=project_policy)
    if not preview['ready']:
        if not any(str(finance.get(key, '')).upper() == 'ACTIVE' for key in ('bpjs_health_status', 'bpjs_employment_status')):
            return None
        raise BpjsError('Setup BPJS belum lengkap: ' + ' '.join(preview['pending']))
    return {**preview['calculation'], 'configuration_revision_id': revision['id'],
            'configuration_version': revision['version_no'], 'site_id': site_id,
            'employee_id': employee_id, 'payroll_period': period, 'policy_snapshot': preview['policy'],
            'membership_snapshot': preview['membership']}
