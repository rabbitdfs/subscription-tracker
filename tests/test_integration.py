import os
from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import worker
from app.db import Base, get_db
from app.main import app
from app.models import Rate

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")

# Без тестовой базы эти тесты пропускаются, остальные работают как раньше
pytestmark = pytest.mark.skipif(not TEST_DATABASE_URL, reason="нет TEST_DATABASE_URL")


@pytest.fixture
def client(monkeypatch):
    engine = create_engine(TEST_DATABASE_URL)
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine)

    with TestSession() as db:
        db.add_all([
            Rate(source="coingecko", currency="USDT", rate_to_rub=Decimal("100")),
            Rate(source="cbr", currency="USD", rate_to_rub=Decimal("95")),
            Rate(source="cbr", currency="EUR", rate_to_rub=Decimal("105")),
        ])
        db.commit()

    def get_test_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    # Сервер и фоновая задача работают с тестовой базой, а не с основной
    app.dependency_overrides[get_db] = get_test_db
    monkeypatch.setattr(worker, "SessionLocal", TestSession)
    yield TestClient(app)
    app.dependency_overrides.clear()
    engine.dispose()


def register(client):
    email = f"user{uuid4().hex[:8]}@test.ru"
    response = client.post("/api/auth/register", json={"email": email, "password": "password123"})
    assert response.status_code == 201


def add_spotify(client):
    response = client.post(
        "/api/payment-methods",
        json={"name": "Казахстан", "kind": "foreign_card", "markup_percent": 5},
    )
    assert response.status_code == 201
    response = client.post(
        "/api/subscriptions",
        json={
            "name": "Spotify",
            "amount": 20,
            "currency": "USD",
            "period": "month",
            "next_charge_date": date.today().isoformat(),
            "payment_method_id": response.json()["id"],
        },
    )
    assert response.status_code == 201
    return response.json()


def test_register_subscription_summary_and_charge(client):
    register(client)
    subscription = add_spotify(client)
    # 20 долларов * 100 рублей за USDT * 1,05 комиссия = 2100 рублей
    assert Decimal(str(subscription["price_rub"])) == Decimal("2100")

    summary = client.get("/api/summary").json()
    assert Decimal(str(summary["month_total_rub"])) == Decimal("2100")
    assert Decimal(str(summary["year_total_rub"])) == Decimal("25200")

    upcoming = client.get("/api/charges/upcoming?days=7").json()
    assert [item["name"] for item in upcoming["items"]] == ["Spotify"]

    worker.record_charges()

    history = client.get("/api/charges/history?months=12").json()
    assert len(history) == 1
    assert history[0]["month"] == date.today().strftime("%Y-%m")
    assert Decimal(str(history[0]["total_rub"])) == Decimal("2100")

    subscription = client.get("/api/subscriptions").json()[0]
    assert subscription["next_charge_date"] == worker.next_charge_date(date.today(), "month").isoformat()

    client.post("/api/auth/logout")
    assert client.get("/api/summary").status_code == 401


def test_other_user_does_not_see_subscription(client):
    register(client)
    subscription = add_spotify(client)
    client.post("/api/auth/logout")

    register(client)
    assert client.get("/api/subscriptions").json() == []
    response = client.patch(f"/api/subscriptions/{subscription['id']}", json={"is_active": False})
    assert response.status_code == 404
