"""Independent synthetic reference only. Never imported by production Payroll.

Decimal examples do NOT certify GMI formula, rates or Indonesian statutory rules.
"""
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP


def prorata(rate, period_start, period_end, eligible_start, eligible_end):
    dates = [date.fromisoformat(v) for v in (period_start, period_end, eligible_start, eligible_end)]
    start, end, first, last = dates
    if end < start or last < first:
        raise ValueError('invalid_interval')
    amount = Decimal(rate)
    if not amount.is_finite() or amount < 0:
        raise ValueError('invalid_rate')
    days = max(0, (min(end,last)-max(start,first)).days+1)
    return amount * days / ((end-start).days+1)


def previous_business_day(value, holidays):
    day=date.fromisoformat(value)
    while day.weekday()>=5 or day.isoformat() in holidays:
        day-=timedelta(days=1)
    return day.isoformat()


def installment(balance, authorized):
    balance, authorized = Decimal(balance), Decimal(authorized)
    if not balance.is_finite() or not authorized.is_finite() or balance<0 or authorized<0 or authorized>balance:
        raise ValueError('installment_requires_review')
    return balance-authorized


def synthetic_cases():
    """Expected values are hand-derived, not fetched from the reference output."""
    return [
        ('REF01 full cutoff', prorata('3100000','2026-08-16','2026-09-15','2026-08-16','2026-09-15'), Decimal('3100000')),
        ('REF02 calendar joiner', prorata('3100000','2026-01-01','2026-01-31','2026-01-17','2026-01-31'), Decimal('1500000')),
        ('REF03 leaver', prorata('3000000','2026-04-01','2026-04-30','2026-04-01','2026-04-10'), Decimal('1000000')),
        ('REF04 separate rehire episodes', prorata('3000000','2026-04-01','2026-04-30','2026-04-01','2026-04-10')+prorata('3000000','2026-04-01','2026-04-30','2026-04-21','2026-04-30'), Decimal('2000000')),
        ('REF05 mid-period rate', prorata('3000000','2026-04-01','2026-04-30','2026-04-01','2026-04-15')+prorata('6000000','2026-04-01','2026-04-30','2026-04-16','2026-04-30'), Decimal('4500000')),
        ('REF06 leap February', prorata('2900000','2028-02-01','2028-02-29','2028-02-29','2028-02-29'), Decimal('100000')),
        ('REF07 outside episode', prorata('3100000','2026-01-01','2026-01-31','2026-02-01','2026-02-10'), Decimal('0')),
        ('REF08 weekend plus explicit holiday', previous_business_day('2026-09-27',{'2026-09-25'}), '2026-09-24'),
        ('REF09 authorized installment balance', installment('1000000','250000'), Decimal('750000')),
        ('REF10 illustrative rounding boundary', (Decimal('100')/Decimal('3')*Decimal('3')).quantize(Decimal('1'),rounding=ROUND_HALF_UP), Decimal('100')),
    ]


if __name__=='__main__':
    cases=synthetic_cases()
    for name, actual, expected in cases:
        print(f'{name}: {"PASS" if actual==expected else "FAIL"}')
    print('SYNTHETIC ONLY; workbook/statutory reconciliation UNKNOWN; production authorization FALSE')
    raise SystemExit(0 if all(actual==expected for _,actual,expected in cases) else 1)
