from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def setup_shop_and_riders():
    shop = client.post("/restaurants", json={"name": "Deptford Cafe", "lat": 51.478, "lon": -0.026}).json()["id"]
    near = client.post("/riders", json={"name": "Asha", "lat": 51.479, "lon": -0.027}).json()["id"]
    far = client.post("/riders", json={"name": "Ben", "lat": 51.52, "lon": -0.10}).json()["id"]
    return shop, near, far


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_order_flow():
    shop, near, far = setup_shop_and_riders()

    order = client.post("/orders", json={"restaurant_id": shop, "customer_lat": 51.48, "customer_lon": -0.01}).json()
    assert order["rider_id"] == near
    assert order["status"] == "assigned"
    assert order["eta_minutes"] > 0

    # next order should go to the other rider, not double book
    second = client.post("/orders", json={"restaurant_id": shop, "customer_lat": 51.48, "customer_lon": -0.01}).json()
    assert second["rider_id"] == far

    assert client.post(f"/orders/{order['id']}/advance").json()["status"] == "picked_up"
    assert client.post(f"/orders/{order['id']}/advance").json()["status"] == "delivered"
    assert client.post(f"/orders/{order['id']}/advance").status_code == 409


def test_unknown_restaurant_404():
    r = client.post("/orders", json={"restaurant_id": 9999, "customer_lat": 51.5, "customer_lon": -0.1})
    assert r.status_code == 404


def test_bad_coordinates_rejected():
    r = client.post("/riders", json={"name": "X", "lat": 500, "lon": 0})
    assert r.status_code == 422


def test_metrics():
    m = client.get("/metrics").json()
    assert m["orders_placed"] >= 2
    assert "avg_assign_ms" in m
