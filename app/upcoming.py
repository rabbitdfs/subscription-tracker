from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.db import get_db
from app.models import PaymentMethod, Subscription, User
from app.pricing import KOPECKS, Rates, get_rates, price_rub

router = APIRouter(prefix="/api/charges", tags=["Списания"])


def upcoming_totals(items, rates: Rates) -> tuple[Decimal, dict[str, Decimal]]:
    total_rub = Decimal("0")
    usd_on_cards = {}
    for subscription, card in items:
        price = price_rub(subscription, card, rates)
        if price is not None:
            total_rub += price
        if card.kind != "foreign_card":
            continue
        # Иностранная карта в долларах, поэтому евро переводим в доллары по курсу ЦБ
        usd = Decimal(subscription.amount_minor) / 100
        if subscription.currency == "EUR":
            if rates.eur_usd is None:
                continue
            usd = (usd * rates.eur_usd).quantize(KOPECKS, ROUND_HALF_UP)
        usd_on_cards[card.name] = usd_on_cards.get(card.name, Decimal("0")) + usd
    return total_rub, usd_on_cards


@router.get("/upcoming")
def upcoming(days: int = 7, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    today = date.today()
    rows = db.execute(
        select(Subscription, PaymentMethod)
        .join(PaymentMethod, Subscription.payment_method_id == PaymentMethod.id)
        .where(
            Subscription.user_id == user.id,
            Subscription.is_active.is_(True),
            Subscription.deleted_at.is_(None),
            Subscription.next_charge_date.between(today, today + timedelta(days=days)),
        )
        .order_by(Subscription.next_charge_date)
    ).all()
    rates = get_rates(db)
    total_rub, usd_on_cards = upcoming_totals(rows, rates)
    items = []
    for subscription, card in rows:
        items.append(
            {
                "id": subscription.id,
                "name": subscription.name,
                "date": subscription.next_charge_date,
                "amount": Decimal(subscription.amount_minor) / 100,
                "currency": subscription.currency,
                "price_rub": price_rub(subscription, card, rates),
                "card": card.name,
            }
        )
    return {
        "items": items,
        "total_rub": total_rub,
        "usd_on_cards": [{"card": name, "usd": usd} for name, usd in usd_on_cards.items()],
    }
