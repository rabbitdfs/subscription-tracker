import random
from uuid import uuid4

from locust import HttpUser, constant_throughput, task

PASSWORD = "loadtest123"
USERS = 30000


class SiteUser(HttpUser):
    # Каждый пользователь делает 0,7 действия в секунду: 2 пользователя дают 1,4 действия в секунду, как в README
    wait_time = constant_throughput(0.7)

    def on_start(self):
        self.email = f"load{random.randint(1, USERS)}@test.ru"
        self.login()
        self.subscriptions = self.client.get("/api/subscriptions").json()

    # Веса как в оценке нагрузки из README: 30 000 главных, 4 500 историй, 3 000 входов,
    # 3 000 изменений подписки и 200 регистраций в сутки
    @task(300)
    def main_page(self):
        self.client.get("/")
        self.client.get("/api/payment-methods")
        self.client.get("/api/subscriptions")
        self.client.get("/api/summary")
        self.client.get("/api/charges/upcoming?days=7")
        self.client.get("/api/charges/history?months=12")

    @task(45)
    def history(self):
        self.client.get("/api/charges/history?months=12")

    @task(30)
    def login(self):
        self.client.post("/api/auth/login", json={"email": self.email, "password": PASSWORD})

    @task(30)
    def change_subscription(self):
        subscription = random.choice(self.subscriptions)
        self.client.patch(
            f"/api/subscriptions/{subscription['id']}", json={"is_active": True}, name="/api/subscriptions/{id}"
        )

    @task(2)
    def register(self):
        email = f"new{uuid4().hex[:12]}@test.ru"
        self.client.post("/api/auth/register", json={"email": email, "password": PASSWORD})
        self.login()