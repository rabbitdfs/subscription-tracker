
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_main_page_without_login_goes_to_login():
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "/login"


def test_subscriptions_without_login_answer_401():
    response = client.get("/api/subscriptions")
    assert response.status_code == 401


def test_cards_without_login_answer_401():
    response = client.get("/api/payment-methods")
    assert response.status_code == 401
