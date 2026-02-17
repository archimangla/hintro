# Smart Airport Ride Pooling Backend

Backend system that groups passengers from an airport into shared cabs while optimizing route deviation and enforcing seat/luggage and detour constraints. Includes concurrency-safe matching logic, DB schema + migrations, and OpenAPI docs.

## Tech stack
- **API**: FastAPI (async)
- **DB**: Postgres (Docker)
- **ORM**: SQLAlchemy (async) + Alembic migrations
- **Docs**: OpenAPI/Swagger at `/docs`
- **Tests**: Pytest + asyncio

## Assumptions
- **Single origin**: all rides start at the configured airport (\(lat, lon\) in `.env`).
- **Capacity bounds**: cab capacity is configurable (`MAX_SEATS_PER_CAB`, `MAX_LUGGAGE_PER_CAB`).
- **Routing**: road distance is estimated from haversine distance using `ROAD_DISTANCE_FACTOR` to stay fully local.
- **Detour tolerance**: per request, expressed as max allowed ratio: \((shared\_to\_dropoff - direct) / direct\).

## Functional requirements mapping
- **Group passengers into shared cabs**: incremental insertion heuristic assigns a ride to an existing OPEN trip or creates a new trip.
- **Seat + luggage constraints**: enforced transactionally in the DB update logic.
- **Minimize total travel deviation**: objective uses total extra kilometers across passengers (to their drop-offs).
- **No passenger exceeds detour tolerance**: every candidate plan is validated against each passenger’s tolerance ratio.
- **Real-time cancellations**: cancel API removes ride from OPEN trips and recomputes route + reprices remaining riders.
- **Concurrency + performance**: row-level locks (`SELECT ... FOR UPDATE`) ensure no overbooking under parallel requests.

## APIs
- `POST /v1/rides` create ride request + assign to a trip
- `GET /v1/rides/{ride_request_id}` get ride status/details
- `POST /v1/rides/{ride_request_id}/cancel` cancel a ride (recompute if trip is OPEN)
- `GET /v1/trips/{trip_id}` get trip plan + all riders
- `GET /health`

OpenAPI: `http://localhost:8000/docs`

## Local run (Windows / PowerShell)
1) Start Postgres:

```powershell
docker compose up -d
```

2) Create a local env file:

```powershell
copy .env.example .env
```

3) Install deps:

```powershell
python -m pip install -r requirements.txt
```

4) Run migrations:

```powershell
$env:DATABASE_URL="postgresql+asyncpg://postgres:postgres@localhost:5432/airport_pooling"
alembic upgrade head
```

5) Start API:

```powershell
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Sample request

```bash
curl -X POST http://localhost:8000/v1/rides ^
  -H "Content-Type: application/json" ^
  -d "{\"passenger_id\":\"p1\",\"destination\":{\"lat\":28.7041,\"lon\":77.1025},\"seats_required\":1,\"luggage_units\":1,\"detour_tolerance_ratio\":0.25}"
```

## Concurrency handling strategy (in code)
- Trip assignment uses **transaction + row lock** on the target `trips` row.
- Capacity is checked **after locking**, then the new ride is inserted and the trip’s counters are updated atomically.
- This prevents race conditions like two concurrent requests consuming the last seat.

## DSA approach (pooling)
This is a constrained route insertion problem (variant of dial-a-ride / VRP). Exact optimization is NP-hard, so we use a fast heuristic suitable for high throughput:
- Maintain a planned drop-off order per trip.
- For a new request, test all \(k+1\) insertion positions into the existing order (where \(k\) is current passengers).
- For each candidate order:
  - compute route length (airport → drop-offs),
  - compute per-passenger shared distance-to-dropoff,
  - validate detour constraints,
  - score by **total deviation**.
- Choose the best feasible plan.

**Time complexity**: For a trip of size \(k\), insertion tries \(k+1\) plans; each plan computes \(O(k)\) segments → \(O(k^2)\). With cab capacity bounded (default \(k \le 4\)), this is effectively constant time per request.

## Database schema + indexing
- `ride_requests`: request details + status
  - index on `(status, created_at)` for demand and operational queries
  - index on `passenger_id`
- `trips`: pooling container + capacity counters + route plan JSON
  - index on `(status, created_at)`
- `trip_rides`: join table with dropoff sequence + quoted price
  - unique on `ride_request_id` (prevents double-assignment)
  - unique on `(trip_id, dropoff_sequence)` (stable ordering)

## Dynamic pricing (formula)
Quote uses:
- base + per-km * **direct** distance
- sharing discount based on party size
- demand multiplier based on recent request volume
- detour compensation proportional to detour ratio

See `app/services/pricing.py`.

## LLD (class diagram)

```mermaid
classDiagram
  class RideRequest {
    +id
    +passenger_id
    +dest_lat
    +dest_lon
    +seats_required
    +luggage_units
    +detour_tolerance_ratio
    +status
  }
  class Trip {
    +id
    +status
    +capacity_seats
    +capacity_luggage
    +used_seats
    +used_luggage
    +route_plan
    +version
  }
  class TripRide {
    +id
    +trip_id
    +ride_request_id
    +dropoff_sequence
    +quoted_price
    +currency
  }
  Trip "1" o-- "many" TripRide
  RideRequest "1" o-- "0..1" TripRide
```

## High-level architecture

```mermaid
flowchart LR
  Client -->|HTTP| API[FastAPI]
  API --> Match[Matching Service]
  Match --> Pool[Pooling Heuristic]
  Match --> Price[Pricing]
  API --> DB[(Postgres)]
  Match --> DB
```

## Run tests
Make sure Postgres is running and migrations are applied, then:

```powershell
pytest -q
```
