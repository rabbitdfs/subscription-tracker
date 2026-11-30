from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.db import get_db
from app.models import Charge, Subscription, User

router = APIRouter(prefix="/api/charges", tags=["Списания"])


def history_start(today: date, months: int) -> date:
    # Первое число месяца, с которого начинается период: текущий месяц и months - 1 до него
    day = today.replace(day=1)
    for _ in range(months - 1):
        day = (day - timedelta(days=1)).replace(day=1)
    return day


def group_by_month(charges) -> list[dict]:
    totals = {}
    for charge in charges:
        month = charge.charge_date.strftime("%Y-%m")
        totals[month] = totals.get(month, 0) + charge.rub_amount_minor
    return [
        {"month": month, "total_rub": Decimal(total) / 100}
        for month, total in sorted(totals.items())
    ]


@router.get("/history")
def history(
    months: int = 12, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    # Удаленные подписки не убираем: деньги за них все равно были потрачены
    charges = db.scalars(
        select(Charge)
        .join(Subscription, Charge.subscription_id == Subscription.id)
        .where(
            Subscription.user_id == user.id,
            Charge.charge_date >= history_start(date.today(), months),
        )
    ).all()
    return group_by_month(charges)
