import pytest
from scripts.payroll.batch3_reference import synthetic_cases, prorata, installment

@pytest.mark.parametrize('name,actual,expected',synthetic_cases())
def test_synthetic_reference(name,actual,expected):
    assert actual==expected,name

@pytest.mark.parametrize('rate',['NaN','Infinity','-1'])
def test_invalid_money_blocked(rate):
    with pytest.raises(ValueError): prorata(rate,'2026-01-01','2026-01-31','2026-01-01','2026-01-31')

def test_over_deduction_and_invalid_dates_blocked():
    with pytest.raises(ValueError): installment('100','101')
    with pytest.raises(ValueError): prorata('100','2026-01-31','2026-01-01','2026-01-01','2026-01-31')
