import pytest
from fastapi import HTTPException

from app.models import PaymentMethod, Subscription
from app.subscriptions import check_subscription

RUB_CARD = PaymentMethod(kind="rub_card")
FOREIGN_CARD = PaymentMethod(kind="foreign_card")


def make_subscription(amount_minor=2000, currency="USD"):
    return Subscription(name="Spotify", amount_minor=amount_minor, currency=currency)


def test_correct_subscription_passes():
    check_subscription(make_subscription(), FOREIGN_CARD)


def test_rub_card_pays_only_rub():
    with pytest.raises(HTTPException) as error:
        check_subscription(make_subscription(currency="USD"), RUB_CARD)
    assert error.value.status_code == 422


def test_foreign_card_does_not_pay_rub():
    with pytest.raises(HTTPException) as error:
        check_subscription(make_subscription(currency="RUB"), FOREIGN_CARD)
    assert error.value.status_code == 422


def test_price_must_be_above_zero():
    with pytest.raises(HTTPException) as error:
        check_subscription(make_subscription(amount_minor=0), FOREIGN_CARD)
    assert error.value.status_code == 422
