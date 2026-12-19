# Rider Dispatch API

A small backend for a food delivery marketplace. It links the three sides (**restaurants, riders, customers**): when an order comes in, it finds the nearest free rider, works out an ETA and tracks the order until delivery.

I built it to practise the problems a delivery platform deals with every minute: matching riders to orders by location, stopping two orders from booking the same rider, and keeping an eye on how fast and how reliable the system is.

![CI](https://github.com/gsriya/rider-dispatch-api/actions/workflows/ci.yml/badge.svg)

## What it does

| Endpoint | What it's for |
|---|---|
| `POST /restaurants` | add a restaurant (name, lat, lon) |
| `POST /riders` | add a rider |
| `POST /orders` | place an order; assigns the nearest free rider and returns an ETA |
| `GET /orders/{id}` | order details |
| `POST /orders/{id}/advance` | move the order `assigned → picked_up → delivered` (the rider is freed on delivery) |
| `GET /health` | health check (used by Docker and load balancers) |
| `GET /metrics` | orders placed, orders with no rider, average assignment time, free riders |

## How it works

- **Matching:** haversine distance from each free rider to the restaurant, with `heapq.nsmallest` picking the closest. That's O(n log k) rather than sorting every rider.
- **ETA:** `max(rider travel to shop, food prep time) + shop-to-customer ride`, because the rider can't leave before the food is ready.
- **No double booking:** a rider is only claimed with `UPDATE ... WHERE available = 1`. If two requests race for the same rider, only one update changes a row and the other order is left waiting.
- **Order state machine:** orders can only move forward. An invalid move returns `409 Conflict`.
- **SQL:** SQLite with foreign keys and indexes on the columns that get queried (`riders.available`, `orders.status`).
- **Observability:** JSON-style logs for every assignment, plus a warning when no rider is free. `/metrics` exposes latency and unassigned-order counts.
- **Validation:** Pydantic rejects bad coordinates with `422`.

## Run it

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
# open http://localhost:8000/docs
```

With Docker:

```bash
docker build -t rider-dispatch-api .
docker run -p 8000:8000 rider-dispatch-api
```

## Tests

```bash
pytest -q
```

There are 10 tests: unit tests for distance, nearest-rider and ETA logic, and API tests for the full order flow, double booking, 404/409/422 errors and metrics. GitHub Actions runs them, and the Docker build, on every push.

## If this had to run at real scale

- **Postgres + PostGIS** (or a geohash/H3 grid) so nearest-rider becomes a spatial index lookup, not a scan of every rider
- **`SELECT ... FOR UPDATE SKIP LOCKED`** to claim riders safely across many API instances
- **Queue (SQS/Kafka)** for unassigned orders, so a worker retries when a rider becomes free
- **Batch matching:** look at orders and riders together every few seconds, not one at a time, to cut total delivery time across the city
- **Real ETAs:** swap the fixed speed for a model trained on historic trips (time of day, weather, restaurant prep history)
- **Prometheus/Grafana** on the metrics, with alerts when the unassigned-order rate spikes

## Use of AI tools

I used an AI assistant to speed up boilerplate and to review edge cases. Every piece of logic is covered by tests I checked myself: the AI output was treated as a draft, not as the answer.

## Tech

Python · FastAPI · SQLite/SQL · Pydantic · pytest · Docker · GitHub Actions
