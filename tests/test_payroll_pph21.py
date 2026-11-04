"""Official PPh21 tests: PP58/2023, PMK168/2023 and Kalkulator DJP parity on disposable fixtures."""
from copy import deepcopy
from decimal import Decimal
import json
import pytest

import app as p
from payroll_engine import run_payroll_engine
from services.payroll_pph21 import (
    defaults, normalize, contract, calculate, ter_tax, progressive,
    resolve_for_payroll, finance_tax, Pph21Error, RULE_VERSION, PTKP, CATEGORY, TER, BRACKETS
)
from services.payroll_readiness import PayrollReadinessService
from tests.test_payroll_setup import payroll, pmr_setup  # noqa: F401
from tests.test_payroll_setup_configuration import configured_setup, policy_payload, policy_api, review_api


def tax_policy(employee=False, *, ptkp='K0', income_class='REGULAR_EMPLOYEE',
               employer='PT. GMI PRIMA MAKMUR', start_month='1', employment_months='12'):
    result = defaults()
    result.update(employer_reference=employer, facility='REGULAR')
    if employee:
        result.update(
            income_class=income_class,
            ptkp=ptkp,
            identity_status='VALIDATED',
            tax_subject='RESIDENT_FULL_YEAR',
            start_month=start_month,
            employment_months=employment_months,
            reviewed='YES',
            supporting_reference='Dokumen resmi fixture 2026',
        )
    return result


def seed_finance_tax(conn, employee_id=50500, ptkp='K0', npwp='1234567890123456'):
    p._ensure_employee_core7_phase7_schema(conn)
    conn.execute('''INSERT OR REPLACE INTO employee_payroll_finance_profiles
        (employee_id,ptkp_status,tax_number,tax_status,created_at)
        VALUES (?,?,?,?,?)''',
        (employee_id, ptkp, npwp, 'ACTIVE', p._now_ts()))
    conn.commit()


def save_official_tax(fixture, *, employee=False, value=None, expected=0, project_version=0, method='GROSS'):
    payload = policy_payload(expected)
    payload['settings']['tax_method'] = method
    payload['settings']['pph21_policy'] = value or tax_policy(employee)
    if employee:
        payload['expected_project_version'] = project_version
    return policy_api(fixture, 'POST', payload, f'official-tax-{employee}-{expected}-{project_version}',
                      employee_id=50500 if employee else None)


# ==============================================================================
# 1. PTKP & Category Mapping
# ==============================================================================

@pytest.mark.parametrize('status,expected_category,expected_ptkp', [
    ('TK0', 'A', 54_000_000),
    ('TK1', 'A', 58_500_000),
    ('K0', 'A', 58_500_000),
    ('TK2', 'B', 63_000_000),
    ('TK3', 'B', 67_500_000),
    ('K1', 'B', 63_000_000),
    ('K2', 'B', 67_500_000),
    ('K3', 'C', 72_000_000),
    ('KI0', 'C', 112_500_000),
    ('KI1', 'C', 117_000_000),
    ('KI2', 'C', 121_500_000),
    ('KI3', 'C', 126_000_000),
])
def test_ptkp_and_category_mapping(status, expected_category, expected_ptkp):
    assert CATEGORY[status] == expected_category
    assert PTKP[status] == expected_ptkp


def test_invalid_ptkp_rejected():
    pol = tax_policy(True)
    pol['ptkp'] = 'K4'
    with pytest.raises(Pph21Error, match='PTKP harus TK/0'):
        normalize(pol, employee=True)


# ==============================================================================
# 2. TER Rates & Boundaries (PP58/2023 Annex)
# ==============================================================================

@pytest.mark.parametrize('category,gross,expected_rate', [
    # Category A boundaries
    ('A', Decimal('5400000'), '0'),
    ('A', Decimal('5400001'), '.25'),
    ('A', Decimal('5650000'), '.25'),
    ('A', Decimal('5650001'), '.5'),
    ('A', Decimal('10000000'), '2'),
    ('A', Decimal('15000000'), '6'),
    ('A', Decimal('1400000000'), '33'),
    ('A', Decimal('1400000001'), '34'),
    # Category B boundaries
    ('B', Decimal('6200000'), '0'),
    ('B', Decimal('6200001'), '.25'),
    ('B', Decimal('10000000'), '1.5'),
    ('B', Decimal('1405000000'), '33'),
    ('B', Decimal('1405000001'), '34'),
    # Category C boundaries
    ('C', Decimal('6600000'), '0'),
    ('C', Decimal('6600001'), '.25'),
    ('C', Decimal('10000000'), '1.5'),
    ('C', Decimal('1419000000'), '33'),
    ('C', Decimal('1419000001'), '34'),
])
def test_ter_rate_boundaries(category, gross, expected_rate):
    tax, rate = ter_tax(gross, category)
    assert rate == expected_rate
    assert tax == gross * Decimal(expected_rate) / 100


# ==============================================================================
# 3. Official PP58 / PMK168 Explanatory Examples
# ==============================================================================

def test_official_monthly_ter_example():
    """PP58 example: Pegawai K/0 (Category A) penghasilan bruto Rp10.000.000 -> TER 2% = Rp200.000."""
    ctx = {
        'period': '2026-07',
        'method': 'GROSS',
        'policy_snapshot': tax_policy(True, ptkp='K0'),
        'configuration_revision_id': 1,
        'configuration_version': 1,
        'finance_snapshot': {'tax_number': '••••1234'},
    }
    result = calculate(ctx, 10_000_000, {})
    assert result['ter_rate_percent'] == '2'
    assert result['monthly_tax'] == 200_000.0
    assert Decimal(result['tax_amount']) == Decimal('200000')
    assert result['refund'] == '0'


def test_official_december_annual_reconciliation_example():
    """PP58 example: Full year Rp120m, pension Rp1.2m, job expense Rp6m, PTKP Rp58.5m.

    Net = 120m - 6m - 1.2m = 112.8m.
    PKP = 112.8m - 58.5m = 54.3m.
    Tax = 54.3m * 5% = 2.715m.
    Prior withholding = 11 * 200k = 2.2m.
    December tax = 2.715m - 2.2m = Rp515,000.
    """
    pol = tax_policy(True, ptkp='K0', employment_months='12')
    pol['ytd_gross'] = '110000000'
    pol['ytd_tax'] = '2200000'
    pol['ytd_pension'] = '1100000'
    pol['ytd_reference'] = 'Rekap withholding Jan-Nov 2026'

    ctx = {
        'period': '2026-12',
        'method': 'GROSS',
        'policy_snapshot': pol,
        'configuration_revision_id': 1,
        'configuration_version': 1,
        'finance_snapshot': {'tax_number': '••••1234'},
    }
    # December monthly pay: 10m gross, 100k employee pension contribution
    bpjs = {'items': {'employee': {'jht': 100_000}}}
    result = calculate(ctx, 10_000_000, bpjs)
    assert result['method'] == 'PASAL17_FINAL'
    assert result['annual_gross'] == '120000000'
    assert result['occupational_expense'] == '6000000.00'
    assert result['annual_pension'] == '1200000'
    assert result['annual_net'] == '112800000.00'
    assert result['annual_taxable'] == '54300000'
    assert result['annual_tax'] == '2715000'
    assert result['monthly_tax'] == 515_000.0
    assert result['refund'] == '0'


# ==============================================================================
# 4. Pasal 17 Progressive Brackets
# ==============================================================================

@pytest.mark.parametrize('taxable_base,expected_tax', [
    (Decimal('0'), Decimal('0')),
    (Decimal('50000000'), Decimal('2500000')),               # 50m * 5%
    (Decimal('60000000'), Decimal('3000000')),               # 60m * 5%
    (Decimal('100000000'), Decimal('9000000')),              # 3m + 40m * 15% = 9m
    (Decimal('250000000'), Decimal('31500000')),             # 3m + 190m * 15% = 31.5m
    (Decimal('300000000'), Decimal('44000000')),             # 31.5m + 50m * 25% = 44m
    (Decimal('500000000'), Decimal('94000000')),             # 31.5m + 250m * 25% = 94m
    (Decimal('600000000'), Decimal('124000000')),            # 94m + 100m * 30% = 124m
    (Decimal('5000000000'), Decimal('1444000000')),          # 94m + 4.5b * 30% = 1.444b
    (Decimal('6000000000'), Decimal('1794000000')),          # 1.444b + 1b * 35% = 1.794b
])
def test_pasal_17_progressive_brackets(taxable_base, expected_tax):
    assert progressive(taxable_base) == expected_tax


# ==============================================================================
# 5. Annual Job Expense Cap & Prorating
# ==============================================================================

def test_annual_job_expense_cap_by_months():
    pol = tax_policy(True, ptkp='TK0', start_month='7', employment_months='6')
    pol['final_reason'] = 'TERMINATION'
    pol['ytd_reference'] = 'Selesai masa kontrak'
    ctx = {
        'period': '2026-12',
        'method': 'GROSS',
        'policy_snapshot': pol,
        'configuration_revision_id': 1,
        'configuration_version': 1,
        'finance_snapshot': {'tax_number': '••••1234'},
    }
    # 6 months: max job expense is 500k * 6 = 3m. Gross 100m * 5% = 5m -> capped at 3m.
    result = calculate(ctx, 100_000_000, {})
    assert result['occupational_expense'] == '3000000'


# ==============================================================================
# 6. Negative Tax produces Refund
# ==============================================================================

def test_negative_final_tax_produces_refund():
    pol = tax_policy(True, ptkp='K0', employment_months='12')
    pol['ytd_gross'] = '110000000'
    pol['ytd_tax'] = '3000000'  # Withheld 3m previously
    pol['ytd_reference'] = 'Rekap withholding Jan-Nov 2026'
    ctx = {
        'period': '2026-12',
        'method': 'GROSS',
        'policy_snapshot': pol,
        'configuration_revision_id': 1,
        'configuration_version': 1,
        'finance_snapshot': {'tax_number': '••••1234'},
    }
    # Total tax is 2,715,000, but already paid 3,000,000 -> refund of 285,000
    bpjs = {'items': {'employee': {'jht': 100_000}}}
    pol['ytd_pension'] = '1100000'
    result = calculate(ctx, 10_000_000, bpjs)
    assert result['monthly_tax'] == -285_000.0
    assert result['refund'] == '285000'


# ==============================================================================
# 7. Gross-Up Method
# ==============================================================================

def test_gross_up_convergence():
    pol = tax_policy(True, ptkp='K0')
    ctx = {
        'period': '2026-07',
        'method': 'GROSS_UP',
        'policy_snapshot': pol,
        'configuration_revision_id': 1,
        'configuration_version': 1,
        'finance_snapshot': {'tax_number': '••••1234'},
    }
    # 10m base gross-up: allowance increases gross, tax on new gross is bounded by allowance
    result = calculate(ctx, 10_000_000, {})
    assert result['funding_method'] == 'GROSS_UP'
    assert result['tax_allowance'] > 0
    allowance = Decimal(result['tax_allowance_exact'])
    gross_with_allowance = Decimal('10000000') + allowance
    tax, _ = ter_tax(gross_with_allowance, 'A')
    assert allowance >= tax
    assert abs(allowance - tax) < Decimal('0.01')


def test_daily_gross_up_rejected():
    pol = tax_policy(True, income_class='NONPERMANENT_DAILY')
    pol['daily_payments'] = [{'gross': '500000', 'days': '1'}]
    ctx = {
        'period': '2026-07',
        'method': 'GROSS_UP',
        'policy_snapshot': pol,
        'configuration_revision_id': 1,
        'configuration_version': 1,
        'finance_snapshot': {'tax_number': '••••1234'},
    }
    with pytest.raises(Pph21Error, match='Total rincian pembayaran harian|Gross-up'):
        calculate(ctx, 500_000, {})


# ==============================================================================
# 8. Daily Payment Group Calculations
# ==============================================================================

def test_daily_payments_rates():
    pol = tax_policy(True, income_class='NONPERMANENT_DAILY')
    pol['daily_payments'] = [
        {'gross': '400000', 'days': '1'},    # <= 450k -> 0%
        {'gross': '2000000', 'days': '2'},   # avg 1m <= 2.5m -> 0.5% = 10,000
        {'gross': '6000000', 'days': '2'},   # avg 3m > 2.5m -> Pasal 17 on (50% * 3m) = 1.5m * 5% = 75k * 2 = 150,000
    ]
    ctx = {
        'period': '2026-07',
        'method': 'GROSS',
        'policy_snapshot': pol,
        'configuration_revision_id': 1,
        'configuration_version': 1,
        'finance_snapshot': {'tax_number': '••••1234'},
    }
    # Total gross = 400k + 2m + 6m = 8.4m
    result = calculate(ctx, 8_400_000, {})
    assert result['method'] == 'DAILY'
    assert result['monthly_tax'] == 160_000.0  # 0 + 10,000 + 150,000
    assert len(result['daily_payments']) == 3


def test_daily_payment_mismatch_with_payroll_gross_rejected():
    pol = tax_policy(True, income_class='NONPERMANENT_DAILY')
    pol['daily_payments'] = [{'gross': '500000', 'days': '1'}]
    ctx = {
        'period': '2026-07',
        'method': 'GROSS',
        'policy_snapshot': pol,
        'configuration_revision_id': 1,
        'configuration_version': 1,
        'finance_snapshot': {'tax_number': '••••1234'},
    }
    with pytest.raises(Pph21Error, match='Total rincian pembayaran harian harus sama'):
        calculate(ctx, 600_000, {})


# ==============================================================================
# 9. BPJS Premium & Deduction Interactions
# ==============================================================================

def test_bpjs_premium_included_in_tax_gross():
    ctx = {
        'period': '2026-07',
        'method': 'GROSS',
        'policy_snapshot': tax_policy(True, ptkp='K0'),
        'configuration_revision_id': 1,
        'configuration_version': 1,
        'finance_snapshot': {'tax_number': '••••1234'},
    }
    # JKK (40k), JKM (15k), Health (200k) employer premiums enter tax gross.
    # JHT (185k) employer premium does NOT enter tax gross.
    bpjs = {
        'rule_version': 'ID_BPJS_PPU_2026_V1',
        'programs': [
            {'program': 'JKK', 'employer_amount': '40000', 'employee_amount': '0'},
            {'program': 'JKM', 'employer_amount': '15000', 'employee_amount': '0'},
            {'program': 'HEALTH', 'employer_amount': '200000', 'employee_amount': '50000'},
            {'program': 'JHT', 'employer_amount': '185000', 'employee_amount': '100000'},
            {'program': 'JP', 'employer_amount': '100000', 'employee_amount': '50000'},
        ]
    }
    # Cash gross 10m + 255k employer taxable premiums = 10,255,000 gross base -> TER 2.25%
    result = calculate(ctx, 10_000_000, bpjs)
    assert result['employer_taxable_premiums'] == '255000'
    assert result['gross_monthly_taxable_base'] == '10255000'
    assert result['ter_rate_percent'] == '2.25'


def test_absence_deduction_applied_once():
    ctx = {
        'period': '2026-07',
        'method': 'GROSS',
        'policy_snapshot': tax_policy(True, ptkp='K0'),
        'configuration_revision_id': 1,
        'configuration_version': 1,
        'finance_snapshot': {'tax_number': '••••1234'},
    }
    # Gross 10m - absence 500k = 9.5m taxable base -> TER 1.75%
    result = calculate(ctx, 10_000_000, {}, attendance_absence=500_000)
    assert result['gross_monthly_taxable_base'] == '9500000'
    assert result['ter_rate_percent'] == '1.75'
    assert result['monthly_tax'] == 166_250.0


# ==============================================================================
# 10. Tampered Setup & Validation Fail-Closed
# ==============================================================================

@pytest.mark.parametrize('field,bad_value', [
    ('rule_version', 'WRONG_VERSION'),
    ('facility', 'INVALID_FACILITY'),
    ('income_class', 'INVALID_CLASS'),
    ('identity_status', 'INVALID_IDENTITY'),
    ('noncash_taxable', '-100'),
    ('noncash_taxable', '100.555'),
    ('start_month', '13'),
    ('employment_months', '0'),
])
def test_tampered_setup_rejected(field, bad_value):
    pol = tax_policy(True)
    pol[field] = bad_value
    with pytest.raises(Pph21Error):
        normalize(pol, employee=True)


def test_contract_pending_items_report_readiness():
    pol = defaults()
    view = contract(pol, '2026-07', 'GROSS', employee=True)
    assert view['ready'] is False
    assert len(view['pending']) > 0


# ==============================================================================
# 11. Partial-Year Resident vs Ordinary Midyear Exit
# ==============================================================================

def test_partial_year_subject_annualizes_and_prorates():
    """Partial-year tax subject: 6 months obligation -> net is annualized by 12/6, tax prorated by 6/12."""
    pol = tax_policy(True, ptkp='TK0', start_month='1', employment_months='6')
    pol['tax_subject'] = 'RESIDENT_PART_YEAR'
    pol['subject_months'] = '6'
    pol['final_reason'] = 'SUBJECT_END'
    pol['ytd_reference'] = 'Selesai kewajiban pajak subjektif'
    ctx = {
        'period': '2026-06',
        'method': 'GROSS',
        'policy_snapshot': pol,
        'configuration_revision_id': 1,
        'configuration_version': 1,
        'finance_snapshot': {'tax_number': '••••1234'},
    }
    # Gross 60m, job expense 500k * 6 = 3m -> net 57m.
    # Annualized net = 57m * 12/6 = 114m.
    # PTKP TK/0 = 54m -> PKP = 60m.
    # Annual tax = 60m * 5% = 3m.
    # Prorated tax = 3m * 6/12 = 1.5m.
    result = calculate(ctx, 60_000_000, {})
    assert result['annualized_net'] == '114000000.00'
    assert result['annual_taxable'] == '60000000'
    assert result['annual_tax'] == '1500000'


# ==============================================================================
# 12. Payroll Engine & Generate Integration
# ==============================================================================

def test_payroll_engine_applies_official_pph21_and_tax_allowance():
    official = {
        'enabled': True,
        'rule_version': RULE_VERSION,
        'period': '2026-07',
        'method': 'GROSS',
        'policy_snapshot': tax_policy(True, ptkp='K0'),
    }
    result = run_payroll_engine(
        {'email': 'tax_fixture@test.local'},
        {'working_days': 20, 'attendance_days': 20},
        {
            'salary_base': 10_000_000,
            'payroll_mode': 'advanced',
            'official_pph21': official,
            'official_bpjs': {'employee_total': 0, 'company_total': 0, 'items': {}},
        }
    )
    assert result['breakdown']['tax']['monthly_tax'] == 200_000.0
    assert result['breakdown']['total_deductions'] == 200_000.0
    assert result['total_gaji'] == 9_800_000.0


def test_payroll_engine_gross_up_adds_tax_allowance_to_earnings():
    official = {
        'enabled': True,
        'rule_version': RULE_VERSION,
        'period': '2026-07',
        'method': 'GROSS_UP',
        'policy_snapshot': tax_policy(True, ptkp='K0'),
    }
    result = run_payroll_engine(
        {'email': 'tax_fixture@test.local'},
        {'working_days': 20, 'attendance_days': 20},
        {
            'salary_base': 10_000_000,
            'payroll_mode': 'advanced',
            'official_pph21': official,
            'official_bpjs': {'employee_total': 0, 'company_total': 0, 'items': {}},
        }
    )
    allowance = result['breakdown']['tax_allowance']
    assert allowance > 0
    assert abs(allowance - result['breakdown']['tax']['monthly_tax']) < 0.01
    # Net is preserved at 10m because allowance offset the tax deduction
    assert round(result['total_gaji']) == 10_000_000


# ==============================================================================
# 13. Scoped Setup Persistence & Readiness Integration
# ==============================================================================

def test_project_and_employee_setup_configuration(configured_setup):
    fixture, _, conn, _, _, _ = configured_setup
    seed_finance_tax(conn)
    # Save project default
    project = save_official_tax(fixture)
    assert project.status_code == 200, project.get_json()
    inherited = policy_api(fixture, employee_id=50500).get_json()['data']
    assert inherited['pph21']['policy']['employer_reference'] == 'PT. GMI PRIMA MAKMUR'
    assert inherited['pph21']['ready'] is False

    # Save employee policy
    employee = save_official_tax(fixture, employee=True, project_version=1)
    assert employee.status_code == 200, employee.get_json()
    tax_data = employee.get_json()['data']['pph21']
    assert tax_data['ready'] is True, tax_data.get('pending')
    assert tax_data['category'] == 'A'
    assert tax_data['finance']['tax_number'] == '••••3456'

    # Resolve for payroll
    resolved = resolve_for_payroll(conn, 50100, 50300, 50500, '2026-07')
    assert resolved['configuration_revision_id'] == employee.get_json()['data']['saved']['id']
    assert resolved['policy_snapshot']['ptkp'] == 'K0'


def test_readiness_service_reports_pph21_status(configured_setup):
    fixture, _, conn, _, _, _ = configured_setup
    seed_finance_tax(conn, ptkp='K0')
    p._upsert_payroll_profile_for_employee('stage5@test.local', tax_status='K0')
    service = PayrollReadinessService(conn)

    # Before saving setup -> WARNING or BLOCKED (not READY)
    eval_before = service.evaluate(tenant_id=50100, employee_id=50500,
                                   period_start='2026-07-01', period_end='2026-07-31',
                                   site_id=50300, run_type='REGULAR')
    tax_check = next(c for c in eval_before['checks'] if c['key'] == 'tax')
    assert tax_check['status'] != 'READY'

    # Save employee setup
    save_official_tax(fixture)
    save_official_tax(fixture, employee=True, project_version=1)

    eval_after = service.evaluate(tenant_id=50100, employee_id=50500,
                                  period_start='2026-07-01', period_end='2026-07-31',
                                  site_id=50300, run_type='REGULAR')
    tax_check_after = next(c for c in eval_after['checks'] if c['key'] == 'tax')
    assert tax_check_after['status'] == 'READY'


def test_generate_persists_official_pph21_snapshot(configured_setup, monkeypatch):
    from tests.test_payroll_source_ds5 import _day_cycle
    monkeypatch.setattr(p, '_resolve_pay_cycle', lambda *a, **k: {**_day_cycle(), 'site_id': 50300})
    fixture, _, conn, _, _, _ = configured_setup
    actor = fixture[1]
    seed_finance_tax(conn)

    # Missing setup blocks generation
    with pytest.raises(Pph21Error, match='Simpan setup PPh21 resmi'):
        p._create_payroll_record('stage5@test.local', '2026-07', 10_000_000, actor=actor)

    # Save official setup
    save_official_tax(fixture)
    saved = save_official_tax(fixture, employee=True, project_version=1)
    assert saved.status_code == 200, saved.get_json()

    # Create payroll record
    payroll_id = p._create_payroll_record('stage5@test.local', '2026-07', 10_000_000, actor=actor,
        advanced_config={'monthly_tax_override': 999_999})  # Override must be ignored!
    record = p._get_payroll_by_id(payroll_id)

    # Verify official tax is calculated (10m base + 200k allowance + 225k approved OT = 10,425,000 * 2.5% TER A = 260,625)
    # and manual override (999,999) is ignored
    assert record['breakdown']['tax']['monthly_tax'] == 260_625.0
    assert record['breakdown']['tax']['rule_version'] == RULE_VERSION

    # Verify tax_json persistence
    tax_row = conn.execute('SELECT tax_json FROM payroll WHERE id=?', (payroll_id,)).fetchone()[0]
    assert tax_row is not None
    tax_snapshot = json.loads(tax_row)
    assert tax_snapshot['monthly_tax'] == 260_625.0
    assert tax_snapshot['rule_version'] == RULE_VERSION
    assert tax_snapshot['status'] == 'K0'
