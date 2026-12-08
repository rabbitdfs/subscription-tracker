import bcrypt
from sqlalchemy import text

from app.db import engine

USERS = 30000
PASSWORD = "loadtest123"

CARDS = """
INSERT INTO payment_methods (user_id, name, kind, markup_percent)
SELECT id, 'Мир', 'rub_card', 0 FROM users WHERE email LIKE 'load%'
UNION ALL
SELECT id, 'Казахстан', 'foreign_card', 5 FROM users WHERE email LIKE 'load%'
"""

# 7 подписок на человека: 3 в рублях, 2 в долларах, 2 в евро.
# Даты списаний разбросаны по 30 дням, поэтому каждый день наступает примерно 7 000 списаний
SUBSCRIPTIONS = """
INSERT INTO subscriptions (user_id, payment_method_id, name, amount_minor, currency, period, next_charge_date, is_active)
SELECT u.id, p.id, 'Подписка ' || n,
       CASE WHEN n <= 3 THEN 29900 ELSE 1000 END,
       CASE WHEN n <= 3 THEN 'RUB' WHEN n <= 5 THEN 'USD' ELSE 'EUR' END,
       'month', CURRENT_DATE + ((u.id * 7 + n) % 30)::int, TRUE
FROM users u
CROSS JOIN generate_series(1, 7) n
JOIN payment_methods p ON p.user_id = u.id
 AND p.kind = CASE WHEN n <= 3 THEN 'rub_card' ELSE 'foreign_card' END
WHERE u.email LIKE 'load%'
"""

# История за год: по одному списанию в месяц на каждую подписку
CHARGES = """
INSERT INTO charges (subscription_id, charge_date, amount_minor, currency, rate_to_rub, rub_amount_minor, is_approx)
SELECT s.id, (s.next_charge_date - m * INTERVAL '1 month')::date, s.amount_minor, s.currency, r.rate,
       s.amount_minor * r.rate, FALSE
FROM subscriptions s
CROSS JOIN generate_series(1, 12) m
JOIN (VALUES ('RUB', 1), ('USD', 105), ('EUR', 115)) AS r(currency, rate) ON r.currency = s.currency
JOIN users u ON u.id = s.user_id
WHERE u.email LIKE 'load%'
"""

RATES = """
INSERT INTO rates (source, currency, rate_to_rub)
VALUES ('coingecko', 'USDT', 100), ('cbr', 'USD', 95), ('cbr', 'EUR', 105)
"""


def main():
    with engine.begin() as db:
        if db.scalar(text("SELECT count(*) FROM users WHERE email LIKE 'load%'")):
            print("База уже заполнена")
            return
        # Один хеш на всех: считать bcrypt 30 000 раз заняло бы больше часа
        password_hash = bcrypt.hashpw(PASSWORD.encode(), bcrypt.gensalt()).decode()
        db.execute(
            text(
                "INSERT INTO users (email, password_hash) "
                "SELECT 'load' || n || '@test.ru', :hash FROM generate_series(1, :users) n"
            ),
            {"hash": password_hash, "users": USERS},
        )
        print("Пользователей:", USERS)
        for name, sql in [("Карт", CARDS), ("Подписок", SUBSCRIPTIONS), ("Списаний", CHARGES)]:
            print(f"{name}:", db.execute(text(sql)).rowcount)
        db.execute(text(RATES))
        print("Курсы добавлены")


if __name__ == "__main__":
    main()
