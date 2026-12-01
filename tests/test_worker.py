from datetime import date
from decimal import Decimal

from app.models import PaymentMethod, Subscription
from app.pricing import Rates
from app.worker import make_charge, next_charge_date

# Доллар по 100 рублей, комиссия карты 5%: 20 долларов стоят 2100 рублей
RATES = Rates(usd_rub=Decimal("100"), eur_usd=Decimal("1.1"), rate_date=None)
RUB_CARD = PaymentMethod(kind="rub_card", markup_percent=Decimal("0"))
FOREIGN_CARD = PaymentMethod(kind="foreign_card", markup_percent=Decimal("5"))


def make_subscription(amount_minor, currency, day):
    return Subscription(amount_minor=amount_minor, currency=currency, period="month", next_charge_date=day)


def test_month_subscription_moves_one_month():
    assert next_charge_date(date(2026, 11, 15), "month") == date(2026, 12, 15)


def test_december_moves_to_january():
    assert next_charge_date(date(2026, 12, 15), "month") == date(2027, 1, 15)


def test_31_moves_to_last_day_of_short_month():
    assert next_charge_date(date(2026, 10, 31), "month") == date(2026, 11, 30)
    assert next_charge_date(date(2027, 1, 31), "month") == date(2027, 2, 28)


def test_year_subscription_moves_one_year():
    assert next_charge_date(date(2026, 11, 15), "year") == date(2027, 11, 15)
    # 29 февраля бывает не каждый год
    assert next_charge_date(date(2028, 2, 29), "year") == date(2029, 2, 28)


def test_charge_saves_price_in_rub():
    charge = make_charge(make_subscription(2000, "USD", date(2026, 11, 15)), FOREIGN_CARD, RATES)
    assert charge.charge_date == date(2026, 11, 15)
    assert charge.rub_amount_minor == 210000  # 2100 рублей в копейках
    assert charge.rate_to_rub == Decimal("105")  # 100 рублей за доллар и 5% комиссии
    assert not charge.is_approx


def test_charge_by_old_rate_is_approx():
    old_rates = Rates(usd_rub=Decimal("100"), eur_usd=None, rate_date=None, is_stale=True)
    charge = make_charge(make_subscription(2000, "USD", date(2026, 11, 15)), FOREIGN_CARD, old_rates)
    assert charge.rub_amount_minor == 210000
    assert charge.is_approx


def test_rub_charge_without_rates():
    no_rates = Rates(usd_rub=None, eur_usd=None, rate_date=None, is_stale=True)
    charge = make_charge(make_subscription(29900, "RUB", date(2026, 11, 15)), RUB_CARD, no_rates)
    assert charge.rub_amount_minor == 29900
    assert charge.rate_to_rub == 1
    assert not charge.is_approx


def test_no_rate_means_no_charge():
    no_rates = Rates(usd_rub=None, eur_usd=None, rate_date=None)
    assert make_charge(make_subscription(2000, "USD", date(2026, 11, 15)), FOREIGN_CARD, no_rates) is None
