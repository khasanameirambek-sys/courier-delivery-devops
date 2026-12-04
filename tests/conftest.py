import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app  # noqa: E402


@pytest.fixture()
def client(tmp_path):
    db_file = tmp_path / "test.db"
    app = create_app({"TESTING": True, "DATABASE_URL": f"sqlite:///{db_file}"})
    with app.test_client() as c:
        yield c


@pytest.fixture()
def courier(client):
    r = client.post("/api/couriers", json={
        "full_name": "Ерлан Сапаров", "phone": "+77011234567", "transport": "bike"})
    return r.get_json()


@pytest.fixture()
def order(client):
    r = client.post("/api/orders", json={
        "customer_name": "Айгерім",
        "customer_phone": "+77029876543",
        "pickup_address": "Алматы, Сәтбаев к-сі 22",
        "delivery_address": "Алматы, Абай д-лы 10",
        "weight_kg": 2.5,
    })
    return r.get_json()
