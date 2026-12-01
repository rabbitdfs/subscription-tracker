from datetime import date
from decimal import Decimal

from app.history import group_by_month, history_start
from app.models import Charge


def make_charge(day, rub_amount_minor):
    return Charge(charge_date=day, rub_amount_minor=rub_amount_minor)


def test_charges_are_summed_by_month():
    charges = [
        make_charge(date(2026, 10, 15), 210000),  # 2100 рублей
        make_charge(date(2026, 10, 20), 29900),  # 299 рублей
        make_charge(date(2026, 11, 15), 210000),
    ]
    assert group_by_month(charges) == [
        {"month": "2026-10", "total_rub": Decimal("2399")},
        {"month": "2026-11", "total_rub": Decimal("2100")},
    ]


def test_months_go_in_order():
    charges = [
        make_charge(date(2026, 11, 1), 100),
        make_charge(date(2025, 12, 31), 100),
        make_charge(date(2026, 2, 10), 100),
    ]
    months = [item["month"] for item in group_by_month(charges)]
    assert months == ["2025-12", "2026-02", "2026-11"]


def test_no_charges_gives_empty_history():
    assert group_by_month([]) == []


def test_year_starts_eleven_months_ago():
    assert history_start(date(2026, 11, 30), 12) == date(2025, 12, 1)
    assert history_start(date(2026, 3, 10), 3) == date(2026, 1, 1)
    assert history_start(date(2026, 3, 10), 1) == date(2026, 3, 1)
