from decimal import Decimal

from app.models import PaymentMethod, Subscription
from app.pricing import Rates
from app.upcoming import upcoming_totals

# Доллар по 100 рублей, евро по 1,1 доллара
RATES = Rates(usd_rub=Decimal("100"), eur_usd=Decimal("1.1"), rate_date=None)
RUB_CARD = PaymentMethod(name="Мир", kind="rub_card", markup_percent=Decimal("0"))
FOREIGN_CARD = PaymentMethod(name="Казахстан", kind="foreign_card", markup_percent=Decimal("5"))


def make_subscription(amount_minor, currency):
    return Subscription(amount_minor=amount_minor, currency=currency, period="month")


ITEMS = [
    (make_subscription(2000, "USD"), FOREIGN_CARD),  # 20 долларов
    (make_subscription(1000, "EUR"), FOREIGN_CARD),  # 10 евро = 11 долларов
    (make_subscription(29900, "RUB"), RUB_CARD),  # 299 рублей
]


def test_total_in_rub():
    total_rub, usd_on_cards = upcoming_totals(ITEMS, RATES)
    # 2100 + 1155 + 299
    assert total_rub == Decimal("3554.00")


def test_dollars_needed_on_foreign_card():
    total_rub, usd_on_cards = upcoming_totals(ITEMS, RATES)
    # Комиссия пополнения тут не нужна: на карте должно лежать 20 + 11 долларов
    assert usd_on_cards == {"Казахстан": Decimal("31.00")}


def test_rub_card_needs_no_dollars():
    total_rub, usd_on_cards = upcoming_totals([(make_subscription(29900, "RUB"), RUB_CARD)], RATES)
    assert total_rub == Decimal("299.00")
    assert usd_on_cards == {}
