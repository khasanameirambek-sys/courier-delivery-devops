def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.get_json()
    assert body["status"] == "ok"
    assert body["database"] == "up"


def test_create_courier_validation(client):
    r = client.post("/api/couriers", json={"full_name": "Тест", "phone": "123"})
    assert r.status_code == 400


def test_duplicate_courier_phone(client, courier):
    r = client.post("/api/couriers", json={"full_name": "Басқа", "phone": courier["phone"]})
    assert r.status_code == 409


def test_create_order(client, order):
    assert order["status"] == "created"
    assert order["courier_id"] is None


def test_create_order_missing_fields(client):
    r = client.post("/api/orders", json={"customer_name": "X"})
    assert r.status_code == 400
    assert "Міндетті" in r.get_json()["error"]


def test_order_weight_limit(client):
    r = client.post("/api/orders", json={
        "customer_name": "A", "customer_phone": "+77011111111",
        "pickup_address": "a", "delivery_address": "b", "weight_kg": 80})
    assert r.status_code == 400


def test_full_delivery_flow(client, courier, order):
    oid = order["id"]
    r = client.post(f"/api/orders/{oid}/assign", json={"courier_id": courier["id"]})
    assert r.status_code == 200 and r.get_json()["status"] == "assigned"
    for st in ("picked_up", "in_transit", "delivered"):
        r = client.patch(f"/api/orders/{oid}/status", json={"status": st})
        assert r.status_code == 200, r.get_json()
        assert r.get_json()["status"] == st
    hist = client.get(f"/api/orders/{oid}/history").get_json()
    assert [h["new_status"] for h in hist] == [
        "created", "assigned", "picked_up", "in_transit", "delivered"]


def test_skip_status_is_rejected(client, courier, order):
    oid = order["id"]
    client.post(f"/api/orders/{oid}/assign", json={"courier_id": courier["id"]})
    r = client.patch(f"/api/orders/{oid}/status", json={"status": "delivered"})
    assert r.status_code == 409


def test_delivered_order_cannot_be_cancelled(client, courier, order):
    oid = order["id"]
    client.post(f"/api/orders/{oid}/assign", json={"courier_id": courier["id"]})
    for st in ("picked_up", "in_transit", "delivered"):
        client.patch(f"/api/orders/{oid}/status", json={"status": st})
    r = client.patch(f"/api/orders/{oid}/status", json={"status": "cancelled"})
    assert r.status_code == 409


def test_courier_limit_three_active_orders(client, courier):
    ids = []
    for i in range(4):
        r = client.post("/api/orders", json={
            "customer_name": f"C{i}", "customer_phone": "+77010000000",
            "pickup_address": "a", "delivery_address": "b"})
        ids.append(r.get_json()["id"])
    for oid in ids[:3]:
        assert client.post(f"/api/orders/{oid}/assign",
                           json={"courier_id": courier["id"]}).status_code == 200
    r = client.post(f"/api/orders/{ids[3]}/assign", json={"courier_id": courier["id"]})
    assert r.status_code == 409


def test_assign_unknown_courier(client, order):
    r = client.post(f"/api/orders/{order['id']}/assign", json={"courier_id": 999})
    assert r.status_code == 404


def test_filter_and_stats(client, order):
    assert len(client.get("/api/orders?status=created").get_json()) == 1
    assert client.get("/api/orders?status=delivered").get_json() == []
    stats = client.get("/api/stats").get_json()
    assert stats["total_orders"] == 1


def test_metrics_endpoint(client, order):
    r = client.get("/metrics")
    assert r.status_code == 200
    assert 'courier_orders_total{status="created"} 1' in r.get_data(as_text=True)
