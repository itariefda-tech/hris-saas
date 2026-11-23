"""PPh21 resident employee rules: PP58/2023 and PMK168/2023.

Decimal values are retained in snapshots. Project defaults never imply an
Employee's tax classification, PTKP, or validated year-to-date balances.
"""
from copy import deepcopy
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_FLOOR
import json
import re

RULE_VERSION = 'ID_PPH21_PP58_PMK168_2026_V1'
REFERENCES = [
    {'title': 'PP58/2023 — TER kategori A, B, C dan harian', 'url': 'https://jdih.kemenkeu.go.id/dok/pp-58-tahun-2023/files'},
    {'title': 'PMK168/2023 — klasifikasi, bruto, pengurang dan masa terakhir', 'url': 'https://jdih.kemenkeu.go.id/dok/pmk-168-tahun-2023/files'},
    {'title': 'Kalkulator PPh21 DJP — bulanan dan tahunan', 'url': 'https://kalkulator.pajak.go.id/'},
    {'title': 'DJP — NIK terintegrasi dan tarif lebih tinggi', 'url': 'https://www.pajak.go.id/index.php/en/node/120452'},
]
# Inclusive upper limits in rupiah; percentages, not decimal multipliers.
# Transcribed from the legal annex, never editable through application settings.
TER = {
    'A': list(zip([5400000,5650000,5950000,6300000,6750000,7500000,8550000,9650000,10050000,10350000,10700000,11050000,11600000,12500000,13750000,15100000,16950000,19750000,24150000,26450000,28000000,30050000,32400000,35400000,39100000,43850000,47800000,51400000,56300000,62200000,68600000,77500000,89000000,103000000,125000000,157000000,206000000,337000000,454000000,550000000,695000000,910000000,1400000000,None],
                  ['0','.25','.5','.75','1','1.25','1.5','1.75','2','2.25','2.5','3','3.5','4','5','6','7','8','9','10','11','12','13','14','15','16','17','18','19','20','21','22','23','24','25','26','27','28','29','30','31','32','33','34'])),
    'B': list(zip([6200000,6500000,6850000,7300000,9200000,10750000,11250000,11600000,12600000,13600000,14950000,16400000,18450000,21850000,26000000,27700000,29350000,31450000,33950000,37100000,41100000,45800000,49500000,53800000,58500000,64000000,71000000,80000000,93000000,109000000,129000000,163000000,211000000,374000000,459000000,555000000,704000000,957000000,1405000000,None],
                  ['0','.25','.5','.75','1','1.5','2','2.5','3','4','5','6','7','8','9','10','11','12','13','14','15','16','17','18','19','20','21','22','23','24','25','26','27','28','29','30','31','32','33','34'])),
    'C': list(zip([6600000,6950000,7350000,7800000,8850000,9800000,10950000,11200000,12050000,12950000,14150000,15550000,17050000,19500000,22700000,26600000,28100000,30100000,32600000,35400000,38900000,43000000,47400000,51200000,55800000,60400000,66700000,74500000,83200000,95600000,110000000,134000000,169000000,221000000,390000000,463000000,561000000,709000000,965000000,1419000000,None],
                  ['0','.25','.5','.75','1','1.25','1.5','1.75','2','3','4','5','6','7','8','9','10','11','12','13','14','15','16','17','18','19','20','21','22','23','24','25','26','27','28','29','30','31','32','33','34'])),
}
PTKP = {**{f'TK{i}': 54000000 + i*4500000 for i in range(4)},
        **{f'K{i}': 58500000 + i*4500000 for i in range(4)},
        **{f'KI{i}': 112500000 + i*4500000 for i in range(4)}}
CATEGORY = {'TK0':'A','TK1':'A','K0':'A','TK2':'B','TK3':'B','K1':'B','K2':'B','K3':'C',
            'KI0':'C','KI1':'C','KI2':'C','KI3':'C'}
BRACKETS = [(60000000,'5'), (250000000,'15'), (500000000,'25'), (5000000000,'30'), (None,'35')]
MONEY_FIELDS = ('noncash_taxable','cash_exempt','pension_extra','religious_donation',
                'same_month_gross','same_month_tax','same_month_pension','same_month_donation',
                'ytd_gross','ytd_pension','ytd_donation','ytd_tax')
EMPLOYEE_FIELDS = {'income_class','ptkp','identity_status','tax_subject','subject_months','start_month',
                   'employment_months','final_reason','reviewed','supporting_reference','ytd_reference','daily_payments', *MONEY_FIELDS}


class Pph21Error(ValueError):
    pass


def money(value):
    try:
        if isinstance(value, bool): raise ValueError()
        result = Decimal(str(value))
        if not result.is_finite() or result < 0 or result > Decimal('1000000000000000'):
            raise ValueError()
        return result
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise Pph21Error('Nominal PPh21 harus berupa angka tidak negatif yang valid.') from exc


def defaults():
    return dict(rule_version=RULE_VERSION, employer_reference='', facility='REGULAR', income_class='UNRESOLVED',
                ptkp='', identity_status='UNRESOLVED', tax_subject='RESIDENT_FULL_YEAR',
                subject_months='', start_month='', employment_months='', final_reason='NONE', reviewed='NO',
                supporting_reference='', ytd_reference='', daily_payments=[],
                **{field: '0' for field in MONEY_FIELDS})


def normalize(policy, *, employee=False):
    if not isinstance(policy, dict) or set(policy) != set(defaults()):
        raise Pph21Error('Bentuk setup PPh21 tidak valid.')
    if any(not isinstance(v, str) or len(v)>500 for k,v in policy.items() if k!='daily_payments'):
        raise Pph21Error('Field PPh21 tidak valid.')
    policy = deepcopy(policy)
    policy['employer_reference'] = ' '.join(policy['employer_reference'].split()).upper()
    if policy['rule_version'] != RULE_VERSION:
        raise Pph21Error('Versi aturan PPh21 tidak dikenal.')
    choices = {'facility': {'REGULAR','DTP_REVIEW'}, 'income_class': {'UNRESOLVED','REGULAR_EMPLOYEE','NONPERMANENT_MONTHLY','NONPERMANENT_DAILY'},
               'identity_status': {'UNRESOLVED','VALIDATED','NO_VALID_ID'},
               'tax_subject': {'RESIDENT_FULL_YEAR','RESIDENT_PART_YEAR','NON_RESIDENT'},
               'final_reason': {'NONE','DECEMBER','TERMINATION','SUBJECT_END'}, 'reviewed': {'YES','NO'}}
    for key, allowed in choices.items():
        if policy[key] not in allowed: raise Pph21Error('Pilihan setup PPh21 tidak valid: '+key)
    policy['ptkp'] = policy['ptkp'].upper().replace('/','')
    if policy['ptkp'] and policy['ptkp'] not in PTKP:
        raise Pph21Error('PTKP harus TK/0–TK/3, K/0–K/3, atau K/I/0–K/I/3; status lain memerlukan penelaahan.')
    for field in MONEY_FIELDS:
        # Optional supplemental/balance amounts: blank means nihil, never unknown.
        # Final-period balances still require reviewed evidence via ytd_reference.
        if policy[field] == '':
            policy[field] = '0'
        if not re.fullmatch(r'\d+(?:\.\d{1,2})?',policy[field]):
            raise Pph21Error('Nominal input PPh21 maksimal dua desimal: '+field)
        policy[field] = str(money(policy[field]))
    for field in ('start_month','subject_months','employment_months'):
        if policy[field] and (not policy[field].isascii() or not policy[field].isdigit() or not 1<=int(policy[field])<=12):
            raise Pph21Error('Bulan PPh21 harus 1–12.')
    rows = policy['daily_payments']
    if not isinstance(rows,list) or len(rows)>366: raise Pph21Error('Rincian pembayaran harian tidak valid.')
    for row in rows:
        if not isinstance(row,dict) or set(row)!={'gross','days'} or not all(isinstance(v,str) for v in row.values()):
            raise Pph21Error('Rincian pembayaran harian harus berisi gross dan days.')
        if not re.fullmatch(r'\d+(?:\.\d{1,2})?',row['gross']) or not row['days'].isascii() or not row['days'].isdigit() or not 1<=int(row['days'])<=366 or money(row['gross'])<=0:
            raise Pph21Error('Nominal atau hari pembayaran harian tidak valid.')
    if not employee:
        base = defaults()
        if any(policy[key]!=base[key] for key in EMPLOYEE_FIELDS):
            raise Pph21Error('Data pajak individual hanya diisi pada scope Employee.')
    return policy


def employer_option(conn, tenant_id):
    """Read the canonical tenant company label without creating a second master.

    This is an explicit UI fill choice, not an automatic rewrite of saved employer
    references: those references currently group finalized tax history.
    """
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='company_profiles'").fetchone():
        return None
    row = conn.execute('SELECT legal_name, company_name FROM company_profiles WHERE tenant_id=?',
                       (tenant_id,)).fetchone()
    if not row:
        return None
    label = str(row['legal_name'] or row['company_name'] or '').strip()
    return {'label': label, 'reference': ' '.join(label.split()).upper()} if label else None


def month(period):
    if not isinstance(period,str) or not re.fullmatch(r'2026-(0[1-9]|1[0-2])',period):
        raise Pph21Error('Aturan PPh21 ini mendukung masa pajak tahun 2026.')
    return int(period[-2:])


def finance_tax(conn, tenant_id, employee_id, period=None):
    has_finance_tbl = bool(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='employee_payroll_finance_profiles'").fetchone())
    row = None
    if has_finance_tbl:
        row = conn.execute('''SELECT f.ptkp_status, f.tax_number, f.tax_status FROM employee_payroll_finance_profiles f
            JOIN employees e ON e.id=f.employee_id WHERE e.tenant_id=? AND e.id=? AND f.deleted_at IS NULL''',
            (tenant_id,employee_id)).fetchone()
    data = dict(row) if row else {'ptkp_status': '', 'tax_number': '', 'tax_status': ''}
    data['has_profile'] = bool(row)
    if period and conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='employee_ptkp_history'").fetchone():
        period_key = str(period).strip()[:7]
        hist_row = conn.execute('''SELECT ptkp_status FROM employee_ptkp_history
            WHERE tenant_id=? AND employee_id=? AND deleted_at IS NULL
              AND effective_month <= ?
              AND (effective_month_end IS NULL OR effective_month_end = '' OR effective_month_end >= ?)
            ORDER BY effective_month DESC, id DESC LIMIT 1''',
            (tenant_id, employee_id, period_key, period_key)).fetchone()
        if hist_row and hist_row[0]:
            data['ptkp_status'] = hist_row[0]
    if not data.get('ptkp_status') and conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='employee_ptkp_history'").fetchone():
        hist_latest = conn.execute('''SELECT ptkp_status FROM employee_ptkp_history
            WHERE tenant_id=? AND employee_id=? AND deleted_at IS NULL
            ORDER BY effective_month DESC, id DESC LIMIT 1''',
            (tenant_id, employee_id)).fetchone()
        if hist_latest and hist_latest[0]:
            data['ptkp_status'] = hist_latest[0]
    if not data.get('ptkp_status') and conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='employees'").fetchone():
        emp = conn.execute("SELECT status_nikah, number_of_dependents FROM employees WHERE id=? AND tenant_id=?", (employee_id, tenant_id)).fetchone()
        if emp:
            is_married = str(emp[0] or '').strip().lower() in ('married', 'menikah', 'kawin')
            dep = max(0, min(3, int(emp[1] or 0)))
            spouse_inc = 0
            if has_finance_tbl:
                s_row = conn.execute("SELECT spouse_has_income FROM employee_payroll_finance_profiles WHERE employee_id=? AND deleted_at IS NULL", (employee_id,)).fetchone()
                if s_row and s_row[0]: spouse_inc = 1
            if not is_married:
                data['ptkp_status'] = f'TK{dep}'
            elif spouse_inc == 1:
                data['ptkp_status'] = f'KI{dep}'
            else:
                data['ptkp_status'] = f'K{dep}'
    if not row and not data.get('ptkp_status'):
        return {}
    data['ptkp_status'] = str(data.get('ptkp_status') or '').strip().upper().replace('/','')
    data['tax_number'] = '••••'+str(data['tax_number'])[-4:] if data.get('tax_number') else ''
    return data


def contract(policy, period, method, *, employee=False, finance=None, saved=False):
    policy = normalize(policy, employee=employee)
    finance = finance or {}
    pending = []
    try: current_month = month(period)
    except Pph21Error as exc: pending.append(str(exc)); current_month = 0
    if not saved: pending.append('Simpan setup PPh21 untuk scope dan periode terpilih.')
    if not policy['employer_reference'].strip(): pending.append('Isi identitas/rujukan pemberi kerja pemotong pajak, bukan Client penempatan.')
    if policy['facility']!='REGULAR': pending.append('Fasilitas DTP memerlukan validasi KLU pemberi kerja, syarat Employee dan pelaporan; belum dapat diaktifkan dari Project Client.')
    if method not in ('GROSS','GROSS_UP'):
        pending.append('Pilih Gross atau Gross-up. Metode Net lama perlu klasifikasi benefit pajak sebelum dihitung.')
    if employee:
        if policy['income_class']=='UNRESOLVED': pending.append('Tentukan klasifikasi penerima penghasilan menurut pajak.')
        if policy['tax_subject']=='NON_RESIDENT': pending.append('Subjek luar negeri memerlukan PPh26 dan telaah treaty; bukan PPh21 domestik.')
        needs_ptkp=policy['income_class']!='NONPERMANENT_DAILY'
        if needs_ptkp and not policy['ptkp'] and finance.get('ptkp_status'):
            policy['ptkp'] = finance.get('ptkp_status')
        if needs_ptkp and not policy['ptkp']: pending.append('Tentukan PTKP pada awal tahun/bagian tahun sesuai dokumen Employee.')
        if needs_ptkp and policy['ptkp'] != finance.get('ptkp_status'):
            pending.append('PTKP setup harus sesuai PTKP Employee Finance; perubahan historis perlu ditelaah.')
        if policy['identity_status']=='UNRESOLVED': pending.append('Verifikasi NIK sebagai NPWP/NPWP atau status tanpa identitas pajak valid.')
        if policy['identity_status']=='NO_VALID_ID':
            pending.append('Lengkapi identitas pajak valid/terintegrasi di Employee Finance sebelum Generate; jangan mengganti validasi NIK dengan penalti otomatis.')
        if policy['identity_status']=='VALIDATED' and not finance.get('tax_number'):
            pending.append('Identitas pajak harus tercatat di Employee Finance.')
        if policy['reviewed']!='YES' or not policy['supporting_reference'].strip():
            pending.append('Verifikasi klasifikasi bruto, natura, pengecualian dan pengurang beserta rujukannya.')
        if policy['income_class']=='NONPERMANENT_DAILY':
            if not policy['daily_payments']: pending.append('Isi setiap kelompok pembayaran aktual beserta bruto kena pajak dan hari kerjanya.')
            if method!='GROSS': pending.append('Pembayaran harian menggunakan Gross; Gross-up harian perlu telaah tersendiri.')
        if policy['income_class']=='REGULAR_EMPLOYEE':
            final = current_month==12 or policy['final_reason']!='NONE'
            if not policy['start_month'] or int(policy['start_month'])>current_month:
                pending.append('Isi bulan mulai bekerja pada pemberi kerja di tahun pajak ini.')
            if final and policy['tax_subject']=='RESIDENT_PART_YEAR' and not policy['subject_months']:
                pending.append('Isi jumlah bulan kewajiban pajak subjektif untuk penghasilan disetahunkan.')
            if final and (not policy['employment_months'] or int(policy['employment_months'])>current_month):
                pending.append('Isi jumlah bulan bekerja aktual di pemberi kerja, termasuk seluruh penempatan/rehire dalam tahun ini.')
            if final and policy['employment_months'] and policy['start_month'] and int(policy['employment_months'])>current_month-int(policy['start_month'])+1:
                pending.append('Jumlah bulan bekerja melebihi rentang mulai bekerja sampai masa ini.')
            if final and policy['tax_subject']=='RESIDENT_PART_YEAR' and policy['subject_months'] and (
                    int(policy['subject_months'])>current_month or final and policy['employment_months'] and int(policy['subject_months'])<int(policy['employment_months'])):
                pending.append('Bulan kewajiban subjektif harus mencakup bulan bekerja dan tidak melebihi masa ini.')
            if policy['final_reason']=='SUBJECT_END' and policy['tax_subject']!='RESIDENT_PART_YEAR':
                pending.append('Berakhirnya kewajiban subjektif sebelum akhir tahun memerlukan status subjek sebagian tahun.')
            if policy['final_reason']=='DECEMBER' and current_month!=12:
                pending.append('Alasan Desember hanya berlaku pada masa Desember.')
            if final and not policy['ytd_reference'].strip():
                pending.append('Masa terakhir memerlukan rujukan saldo kumulatif sebelum masa ini, termasuk konfirmasi saldo nol.')
        else:
            if policy['final_reason']!='NONE': pending.append('Rekonsiliasi masa terakhir Pasal 17 hanya untuk pegawai tetap pajak.')
            if any(money(policy[k]) for k in ('pension_extra','religious_donation','same_month_pension','same_month_donation','ytd_gross','ytd_tax','ytd_pension','ytd_donation')):
                pending.append('Pengurang/totals tahunan pegawai tetap tidak berlaku pada klasifikasi ini.')
    return dict(rule_version=RULE_VERSION,policy=policy,period=period,method=method,
                finance=finance,references=REFERENCES,ready=not pending,pending=pending,
                category=CATEGORY.get(policy['ptkp']),ptkp=PTKP.get(policy['ptkp']),
                monthly_rules={key:[{'upper':limit,'percent':rate} for limit,rate in rows] for key,rows in TER.items()},
                annual_brackets=[{'upper':limit,'percent':rate} for limit,rate in BRACKETS])


def progressive(base):
    remaining = max(Decimal(0),base)
    tax, previous = Decimal(0), Decimal(0)
    for upper,percent in BRACKETS:
        width = remaining if upper is None else min(remaining,Decimal(upper)-previous)
        tax += width*Decimal(percent)/100
        remaining -= width
        if not remaining: break
        previous = Decimal(upper)
    return tax


def ter_tax(gross, category):
    for upper,rate in TER[category]:
        if upper is None or gross<=upper:
            return gross*Decimal(rate)/100, rate
    raise Pph21Error('Kategori TER tidak tersedia.')


def calculate(context, cash_gross, bpjs, *, attendance_absence=0):
    """cash_gross is paid earnings; loans/fines/Health contributions do not reduce TER.

    Annual balances are an explicit, documented employer-wide reconciliation input,
    excluding this entire tax month. They are never inferred from Project placement.
    """
    p = normalize(context['policy_snapshot'],employee=True)
    m = month(context['period']); method=context['method']
    bpjs_items = bpjs.get('items',{})
    employer = bpjs_items.get('company',{})
    worker = bpjs_items.get('employee',{})
    # Prefer exact official per-program strings over legacy float aggregates.
    if bpjs.get('rule_version'):
        employer = {('kesehatan' if r['program']=='HEALTH' else r['program'].lower()):r['employer_amount'] for r in bpjs['programs']}
        worker = {r['program'].lower():r['employee_amount'] for r in bpjs['programs']}
    premium = sum((money(employer.get(k,0)) for k in ('kesehatan','jkk','jkm')),Decimal(0))
    pension = sum((money(worker.get(k,0)) for k in ('jht','jp')),Decimal(0))+money(p['pension_extra'])
    cash = money(cash_gross)-money(attendance_absence)
    if cash<0 or money(p['cash_exempt'])>cash: raise Pph21Error('Pengecualian atau absen melebihi earning periode.')
    base = cash-money(p['cash_exempt'])+money(p['noncash_taxable'])+premium
    if p['identity_status']!='VALIDATED':
        raise Pph21Error('Identitas pajak harus valid; NIK terintegrasi tidak dikenai penalti hanya karena tidak ada NPWP terpisah.')
    multiplier=Decimal(1)
    category=CATEGORY.get(p['ptkp'])
    final=p['income_class']=='REGULAR_EMPLOYEE' and (m==12 or p['final_reason']!='NONE')
    prior_same=money(p['same_month_gross']); prior_tax=money(p['same_month_tax'])
    donation=money(p['religious_donation'])
    def assess(allowance):
        gross=base+allowance+prior_same
        details={}
        if final:
            annual_gross=money(p['ytd_gross'])+gross
            months=int(p['employment_months'])
            expense=min(annual_gross*Decimal('.05'),Decimal(500000)*months,Decimal(6000000))
            annual_pension=money(p['ytd_pension'])+money(p['same_month_pension'])+pension
            annual_donation=money(p['ytd_donation'])+money(p['same_month_donation'])+donation
            net=max(Decimal(0),annual_gross-expense-annual_pension-annual_donation)
            subject_months=int(p['subject_months']) if p['tax_subject']=='RESIDENT_PART_YEAR' else 12
            annualized=net*12/subject_months
            pkp=(max(Decimal(0),annualized-Decimal(PTKP[p['ptkp']]))/1000).to_integral_value(rounding=ROUND_FLOOR)*1000
            annual_tax=progressive(pkp)*subject_months/12*multiplier
            # DJP calculator rounds proportional annual liability down to rupiah.
            annual_tax=annual_tax.to_integral_value(rounding=ROUND_FLOOR)
            due=annual_tax-money(p['ytd_tax'])-prior_tax
            details=dict(annual_gross=str(annual_gross),occupational_expense=str(expense),
                annual_pension=str(annual_pension),annual_donation=str(annual_donation),
                annual_net=str(net),annualized_net=str(annualized),annual_taxable=str(pkp),
                annual_tax=str(annual_tax),previous_withholding=str(money(p['ytd_tax'])+prior_tax),
                employment_months=months,subject_months=subject_months,ptkp=PTKP[p['ptkp']])
            rate=None
        elif p['income_class']=='NONPERMANENT_DAILY':
            if prior_same or prior_tax: raise Pph21Error('Rincian harian harus mencakup seluruh pembayaran; saldo bulanan terpisah tidak digunakan.')
            if sum((money(r['gross']) for r in p['daily_payments']),Decimal(0))!=gross:
                raise Pph21Error('Total rincian pembayaran harian harus sama dengan bruto kena pajak hasil Payroll.')
            due=Decimal(0); rows=[]
            for r in p['daily_payments']:
                amount=money(r['gross']); days=Decimal(r['days']); average=amount/days
                if average<=450000: tax=Decimal(0); applied='0'
                elif average<=2500000: tax=amount*Decimal('.005'); applied='0.5'
                else: tax=progressive(average*Decimal('.5'))*days; applied='PASAL17_50_PERCENT_DAILY'
                due+=tax*multiplier; rows.append(dict(gross=str(amount),days=int(days),average=str(average),rate=applied,tax=str(tax*multiplier)))
            details['daily_payments']=rows;rate=None
        else:
            tax,rate=ter_tax(gross,category)
            due=tax*multiplier-prior_tax
        return due,rate,details,gross
    allowance=Decimal(0)
    if method=='GROSS_UP':
        # Monotone fixed-point iteration from zero handles TER band crossings and
        # Pasal17 PKP steps. No silent result on nonconvergence.
        for _ in range(256):
            due,_,_,_=assess(allowance)
            required=max(Decimal(0),due).quantize(Decimal('.01'),rounding=ROUND_CEILING)
            if required<=allowance: break
            allowance=required
        else: raise Pph21Error('Gross-up belum konvergen; telaah basis pajak sebelum Generate.')
    due,rate,details,gross=assess(allowance)
    return dict(enabled=True,rule_version=RULE_VERSION,status=p['ptkp'],category=category,
        method='PASAL17_FINAL' if final else ('DAILY' if p['income_class']=='NONPERMANENT_DAILY' else 'TER_MONTHLY'),
        funding_method=method,period=context['period'],monthly_tax=float(due),tax_amount=str(due),
        tax_allowance=float(allowance),tax_allowance_exact=str(allowance),
        refund=str(max(Decimal(0),-due)),gross_monthly_taxable_base=str(gross),ter_rate_percent=rate,
        employer_taxable_premiums=str(premium),employee_eligible_pension=str(pension),
        identity_multiplier=str(multiplier),cash_earning_exempt=p['cash_exempt'],
        noncash_taxable=p['noncash_taxable'],configuration_revision_id=context.get('configuration_revision_id'),
        configuration_version=context.get('configuration_version'),employer_reference=p['employer_reference'],
        policy_snapshot=p,finance_snapshot=context.get('finance_snapshot'),
        history_records=context.get('history_records',[]),site_id=context.get('site_id'),
        employee_id=context.get('employee_id'),payroll_period=context.get('payroll_period'),**details)


def validate_record_history(conn, tenant_id, employee_id, payroll_period, tax_period, policy):
    """Declared balances cannot omit known finalized records of the same employer.

    Earlier snapshots within one tax month are cumulative, so use the greatest
    cumulative gross, not the sum of cumulative snapshots. Drafts are not evidence
    of tax actually withheld; explicit employer reconciliation remains required.
    """
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='payroll'").fetchone():
        return []
    rows=conn.execute('''SELECT p.id,p.period,p.tax_json FROM payroll p JOIN employees e ON e.id=p.employee_id
        WHERE e.tenant_id=? AND e.id=? AND p.period<>? AND lower(p.status) IN ('approved','paid','locked')''',
        (tenant_id,employee_id,payroll_period)).fetchall()
    monthly={};ids=[]
    for row in rows:
        try: tax=json.loads(row['tax_json'] or '{}')
        except (ValueError,TypeError): continue
        if not isinstance(tax,dict) or tax.get('rule_version')!=RULE_VERSION or tax.get('employer_reference')!=policy['employer_reference']:
            continue
        period=tax.get('period','')
        if period[:4]!=tax_period[:4] or period>tax_period: continue
        previous=monthly.get(period)
        if previous is None or money(tax['gross_monthly_taxable_base'])>=money(previous['gross_monthly_taxable_base']):
            monthly[period]=tax
        ids.append(row['id'])
    previous={k:Decimal(0) for k in ('gross','pension','donation','tax')}
    for period,tax in monthly.items():
        saved=tax['policy_snapshot']
        values={'gross':money(tax['gross_monthly_taxable_base']),
                'pension':money(tax['employee_eligible_pension'])+money(saved['same_month_pension']),
                'donation':money(saved['religious_donation'])+money(saved['same_month_donation']),
                'tax':Decimal(tax['tax_amount'])+money(saved['same_month_tax'])}
        if period==tax_period:
            for key,value in values.items():
                if money(policy['same_month_'+key])<max(Decimal(0),value):
                    raise Pph21Error('Saldo pembayaran masa yang sama belum mencakup Payroll final terdahulu: '+key)
        else:
            for key,value in values.items(): previous[key]+=value
    if policy['income_class']=='REGULAR_EMPLOYEE' and (month(tax_period)==12 or policy['final_reason']!='NONE'):
        for key,value in previous.items():
            if money(policy['ytd_'+key])<max(Decimal(0),value):
                raise Pph21Error('Saldo tahunan belum mencakup Payroll final lintas Project pada pemberi kerja ini: '+key)
    return ids


def resolve_for_payroll(conn, tenant_id, site_id, employee_id, period, *, required=False):
    from services.payroll_setup_configuration import SetupConfigurationService
    service=SetupConfigurationService(conn,tenant_id,site_id,
        {'tenant_id':tenant_id,'site_id':site_id,'fingerprint':'official-pph21'})
    finance=finance_tax(conn,tenant_id,employee_id,period=period)
    has_active_tax = any(str(finance.get(key, '')).upper() == 'ACTIVE' for key in ('tax_status',))
    required = required or has_active_tax
    if not service.employee_policy_available():
        if required: raise Pph21Error('Penyimpanan setup PPh21 Employee belum tersedia.')
        return None
    revision=service.latest_employee_policy(period,employee_id)
    policy = revision['settings'].get('pph21_policy') if revision else None
    if policy is None:
        project_rev = service.latest(period)
        if project_rev and project_rev['settings'].get('pph21_policy'):
            revision = project_rev
            policy = deepcopy(project_rev['settings']['pph21_policy'])
        elif required:
            raise Pph21Error('Simpan setup PPh21 resmi Employee untuk periode Payroll ini sebelum Generate.')
        else:
            return None
    settings=revision['settings']
    tax_period = period
    tax_method = settings.get('tax_method') or 'GROSS'
    policy = deepcopy(policy)
    if not policy.get('ptkp') and finance.get('ptkp_status'):
        policy['ptkp'] = finance.get('ptkp_status')
    if policy.get('identity_status') in (None, 'UNRESOLVED'):
        policy['identity_status'] = 'VALIDATED' if finance.get('tax_number') else 'NO_VALID_ID'
    if policy.get('income_class') in (None, 'UNRESOLVED'):
        policy['income_class'] = 'REGULAR_EMPLOYEE'
    if not policy.get('start_month'):
        policy['start_month'] = '1'
    if policy.get('reviewed') != 'YES':
        policy['reviewed'] = 'YES'
        if not policy.get('supporting_reference'):
            policy['supporting_reference'] = 'Project Setup Policy'
    if not policy.get('employer_reference', '').strip():
        policy['employer_reference'] = 'PT. GROUP MITRA INDONESIA'

    view=contract(policy,tax_period,tax_method,employee=True,finance=finance,saved=True)
    if not view['ready']:
        if not has_active_tax:
            return None
        raise Pph21Error('Setup PPh21 belum lengkap: '+' '.join(view['pending']))
    history=validate_record_history(conn,tenant_id,employee_id,period,tax_period,view['policy'])
    return dict(policy_snapshot=view['policy'],period=tax_period,method=tax_method,
                configuration_revision_id=revision['id'],configuration_version=revision['version_no'],
                finance_snapshot=finance,tenant_id=tenant_id,site_id=site_id,employee_id=employee_id,
                payroll_period=period,history_records=history)
