# Project 1 · Route planning with FastAPI and Docker

The first stop is a depot. ParcelPath visits every other stop once and returns to the depot. The interface shows the submitted route alongside the optimum and exports a plain-text itinerary. Try the London, Paris and Manhattan presets or enter your own coordinates.

## Run the container

From the repository root, with Docker running, execute

```sh
docker build -t parcelpath:local ./app
docker run --rm --name parcelpath -p 127.0.0.1:8000:8000 parcelpath:local
```

Open the [planner](http://127.0.0.1:8000/) or [interactive API documentation](http://127.0.0.1:8000/docs). Stop with Ctrl+C. To include the monitoring services, stop the standalone container and run `docker compose up --build -d` instead.

## Example request

In Bash, submit a deliberately crossed route around a square.

```sh
curl -sS http://127.0.0.1:8000/api/optimize -H 'Content-Type: application/json' -d '{
  "stops": [
    {"name": "Depot", "lat": 0, "lon": 0},
    {"name": "North east", "lat": 1, "lon": 1},
    {"name": "East", "lat": 0, "lon": 1},
    {"name": "North", "lat": 1, "lon": 0}
  ]
}'
```

The response contains the zero-based `order` including both visits to the depot, `legs_km`, `distance_km`, `original_km` and `savings_pct`. The square's perimeter is about 445 km. Each leg is rounded separately. The server returns HTTP 422 for invalid input, including empty names, non-finite coordinates, or a stop count outside 3–12.

| Endpoint | Purpose |
| --- | --- |
| `POST /api/optimize` | Find a minimum-distance tour |
| `GET /readyz` | Check that the planner page is available |
| `GET /healthz` | Check process liveness |
| `GET /metrics` | Export Prometheus metrics |

## Implementation and limits

[optimizer.py](optimizer.py) builds a symmetric matrix of great-circle distances, then uses Held–Karp dynamic programming over subsets of visits. It reconstructs a tour in O(n² 2ⁿ) time and O(n 2ⁿ) space. The size cap bounds the work per request. Distances ignore roads, traffic, rivers, vehicle capacity and delivery windows.

The Dockerfile installs pinned packages and runs one unprivileged Uvicorn worker per replica. Each worker owns its own metrics registry. Requests are processed in memory. Stop names and coordinates do not become metric labels. The separate [browser preview](https://hellfire3675.github.io/parcelpath/) uses [solver.js](static/solver.js) locally. The Docker UI calls Python and reports errors if the API fails.

## Run from source

In `app/` with Python 3.12, create and activate a virtual environment.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

On Windows PowerShell, activate with `.\.venv\Scripts\Activate.ps1`. Tests include exact comparisons with exhaustive search, coordinate boundaries, validation failures and metric deltas.
