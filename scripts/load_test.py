#!/usr/bin/env python
"""
Load testing script using Locust.
Run: locust -f scripts/load_test.py --host=http://localhost:8000
"""
import random
from locust import HttpUser, task, between


class ChatUser(HttpUser):
    wait_time = between(1, 5)

    def on_start(self):
        self.user_id = random.randint(1, 1000)
        self.receiver_id = random.randint(1, 1000)
        while self.receiver_id == self.user_id:
            self.receiver_id = random.randint(1, 1000)

    @task(3)
    def send_message(self):
        self.client.post("/api/messages/", json={
            "sender_id": self.user_id,
            "receiver_id": self.receiver_id,
            "text": f"Test message {random.randint(1, 1000)}",
        })

    @task(2)
    def get_messages(self):
        self.client.get(f"/api/messages/{self.user_id}/{self.receiver_id}/")

    @task(1)
    def check_performance(self):
        self.client.get("/api/performance/")


class ProductionFireUser(ChatUser):
    """Simulates the traffic pattern described in Scenario 1 (5k -> 18k users)."""

    @task(5)
    def simulate_high_load(self):
        self.client.post("/api/simulate_production_issue/")

    @task(3)
    def check_db_performance(self):
        self.client.get("/api/performance/")
