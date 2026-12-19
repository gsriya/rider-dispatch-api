import logging
import time

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.db import get_conn
from app.dispatch import distance_km, eta_minutes, nearest_riders

logging.basicConfig(level=logging.INFO, format='{"level":"%(levelname)s","msg":"%(message)s"}')
log = logging.getLogger("dispatch")

app = FastAPI(title="Rider Dispatch API")
conn = get_conn()
metrics = {"orders_placed": 0, "orders_unassigned": 0, "total_assign_ms": 0.0}

# order can only move forward through these states
NEXT_STATUS = {"assigned": "picked_up", "picked_up": "delivered"}


class Place(BaseModel):
    name: str
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class OrderIn(BaseModel):
    restaurant_id: int
    customer_lat: float = Field(ge=-90, le=90)
    customer_lon: float = Field(ge=-180, le=180)


@app.get("/health")
def health():
    conn.execute("SELECT 1")
    return {"status": "ok"}


@app.post("/restaurants", status_code=201)
def add_restaurant(r: Place):
    cur = conn.execute("INSERT INTO restaurants (name, lat, lon) VALUES (?, ?, ?)", (r.name, r.lat, r.lon))
    conn.commit()
    return {"id": cur.lastrowid}


@app.post("/riders", status_code=201)
def add_rider(r: Place):
    cur = conn.execute("INSERT INTO riders (name, lat, lon) VALUES (?, ?, ?)", (r.name, r.lat, r.lon))
    conn.commit()
    return {"id": cur.lastrowid}


@app.post("/orders", status_code=201)
def place_order(o: OrderIn):
    start = time.perf_counter()
    shop = conn.execute("SELECT * FROM restaurants WHERE id = ?", (o.restaurant_id,)).fetchone()
    if not shop:
        raise HTTPException(404, "restaurant not found")

    riders = conn.execute("SELECT id, lat, lon FROM riders WHERE available = 1").fetchall()
    best = nearest_riders([tuple(r) for r in riders], shop["lat"], shop["lon"], k=1)
    trip_km = distance_km(shop["lat"], shop["lon"], o.customer_lat, o.customer_lon)

    if best:
        rider_km, rider_id = best[0]
        eta, status = eta_minutes(rider_km, trip_km), "assigned"
        # only claim the rider if still free (avoids double booking)
        if conn.execute("UPDATE riders SET available = 0 WHERE id = ? AND available = 1", (rider_id,)).rowcount == 0:
            rider_id, eta, status = None, None, "placed"
    else:
        rider_id, eta, status = None, None, "placed"

    cur = conn.execute(
        "INSERT INTO orders (restaurant_id, rider_id, customer_lat, customer_lon, status, eta_minutes) VALUES (?, ?, ?, ?, ?, ?)",
        (o.restaurant_id, rider_id, o.customer_lat, o.customer_lon, status, eta),
    )
    conn.commit()

    ms = (time.perf_counter() - start) * 1000
    metrics["orders_placed"] += 1
    metrics["total_assign_ms"] += ms
    if rider_id is None:
        metrics["orders_unassigned"] += 1
        log.warning(f"order {cur.lastrowid} has no rider available")
    log.info(f"order {cur.lastrowid} -> rider {rider_id} eta {eta} in {ms:.1f}ms")
    return {"id": cur.lastrowid, "rider_id": rider_id, "status": status, "eta_minutes": eta}


@app.get("/orders/{order_id}")
def get_order(order_id: int):
    row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if not row:
        raise HTTPException(404, "order not found")
    return dict(row)


@app.post("/orders/{order_id}/advance")
def advance_order(order_id: int):
    row = conn.execute("SELECT status, rider_id FROM orders WHERE id = ?", (order_id,)).fetchone()
    if not row:
        raise HTTPException(404, "order not found")
    new = NEXT_STATUS.get(row["status"])
    if not new:
        raise HTTPException(409, f"cannot advance from '{row['status']}'")
    conn.execute("UPDATE orders SET status = ? WHERE id = ?", (new, order_id))
    if new == "delivered":
        conn.execute("UPDATE riders SET available = 1 WHERE id = ?", (row["rider_id"],))
    conn.commit()
    return {"id": order_id, "status": new}


@app.get("/metrics")
def get_metrics():
    n = metrics["orders_placed"]
    return {
        "orders_placed": n,
        "orders_unassigned": metrics["orders_unassigned"],
        "avg_assign_ms": round(metrics["total_assign_ms"] / n, 2) if n else 0,
        "riders_available": conn.execute("SELECT COUNT(*) FROM riders WHERE available = 1").fetchone()[0],
    }
