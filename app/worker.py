import calendar
import logging
import time
from datetime import date
from decimal import Decimal

from sqlalchemy import select

from app import rates
from app.db import SessionLocal
from app.models import Charge, PaymentMethod, Rate, Subscription
from app.pricing import Rates, get_rates, price_rub

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("worker")


def save_rate(source: str, currency: str, value):
    with SessionLocal() as db:
        db.add(Rate(source=source, currency=currency, rate_to_rub=value))
        db.commit()
    log.info("Сохранен курс %s %s: %s", source, currency, value)


def update_usdt():
    try:
        save_rate("coingecko", "USDT", rates.fetch_usdt_rub())
    except Exception as error:
        log.error("Не удалось обновить курс USDT: %s", error)


def update_cbr():
    try:
        for currency, value in rates.fetch_cbr_rates().items():
            save_rate("cbr", currency, value)
    except Exception as error:
        log.error("Не удалось обновить курсы ЦБ: %s", error)


def next_charge_date(day: date, period: str) -> date:
    if period == "year":
        year, month = day.year + 1, day.month
    elif day.month == 12:
        year, month = day.year + 1, 1
    else:
        year, month = day.year, day.month + 1
    # Если в месяце нет такого числа (например, 31 ноября), берем последний день месяца
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(day.day, last_day))


def make_charge(subscription: Subscription, card: PaymentMethod, rates: Rates) -> Charge | None:
    price = price_rub(subscription, card, rates)
    amount = Decimal(subscription.amount_minor) / 100
    if price is None or amount == 0:
        return None
    return Charge(
        subscription_id=subscription.id,
        charge_date=subscription.next_charge_date,
        amount_minor=subscription.amount_minor,
        currency=subscription.currency,
        # Курс, по которому вышла сумма в рублях, вместе с комиссией карты
        rate_to_rub=price / amount,
        rub_amount_minor=int(price * 100),
        is_approx=subscription.currency != "RUB" and (rates.is_approx or rates.is_stale),
    )


def record_charges():
    today = date.today()
    count = 0
    try:
        with SessionLocal() as db:
            current_rates = get_rates(db)
            rows = db.execute(
                select(Subscription, PaymentMethod)
                .join(PaymentMethod, Subscription.payment_method_id == PaymentMethod.id)
                .where(
                    Subscription.is_active.is_(True),
                    Subscription.deleted_at.is_(None),
                    Subscription.next_charge_date <= today,
                )
            ).all()
            for subscription, card in rows:
                # Если задача не работала несколько дней, записываем все пропущенные списания
                while subscription.next_charge_date <= today:
                    charge = make_charge(subscription, card, current_rates)
                    if charge is None:
                        log.error("Нет курса для подписки %s, спишем позже", subscription.id)
                        break
                    db.add(charge)
                    count += 1
                    subscription.next_charge_date = next_charge_date(
                        subscription.next_charge_date, subscription.period
                    )
            db.commit()
        log.info("Записано списаний: %d", count)
    except Exception as error:
        log.error("Не удалось записать списания: %s", error)


def main():
    log.info("Фоновая задача запущена")
    hour = 0
    while True:
        # Курс USDT каждый час, курсы ЦБ и списания раз в сутки
        update_usdt()
        if hour % 24 == 0:
            update_cbr()
            record_charges()
        hour += 1
        time.sleep(3600)


if __name__ == "__main__":
    main()
