# ParcelPath

[![ParcelPath delivery](https://github.com/Hellfire3675/parcelpath/actions/workflows/delivery.yml/badge.svg)](https://github.com/Hellfire3675/parcelpath/actions/workflows/delivery.yml)

**[Try the route planner](https://hellfire3675.github.io/parcelpath/)** · [See the Grafana snapshot](https://hellfire3675.github.io/parcelpath/grafana.png) · [Inspect the pipeline](.github/workflows/delivery.yml)

ParcelPath finds the shortest round trip through 3–12 stops. Pick a city, switch between original and optimized routes, edit stops on the diagram, and export the itinerary. The app uses great-circle distances. It does not model roads or traffic.

[![Route planner running on Kubernetes](https://hellfire3675.github.io/parcelpath/planner.png)](https://hellfire3675.github.io/parcelpath/)

## Three projects, one application

| Project | What you can run | What gets checked |
| --- | --- | --- |
| [1 · Python and Docker](app/README.md) | FastAPI, Held–Karp optimizer, interactive planner and non-root container | Exact tours against exhaustive search, input validation and metrics |
| [2 · GitHub Actions and Kubernetes](deploy/README.md) | Reuse one tested Docker image across Compose and a two-replica kind deployment | Rollout readiness, live requests and browser interactions |
| [3 · Prometheus and Grafana](monitoring/README.md) | Per-pod scraping, eight dashboard panels and three alerts | Rule simulations, target counts and real queries through Grafana |

## Run all three services locally

Install Docker with Compose v2. From a terminal, run

```sh
git clone https://github.com/Hellfire3675/parcelpath.git
cd parcelpath
docker compose up --build -d --wait
```

Open the [planner](http://127.0.0.1:8000/), [API docs](http://127.0.0.1:8000/docs), [Prometheus](http://127.0.0.1:9090/targets) and [Grafana dashboard](http://127.0.0.1:3000/d/parcelpath). Run `python scripts/verify.py 1` with Python 3.10+ to generate traffic and verify the full stack. Run `docker compose down` when finished.

For the [Kubernetes walkthrough](deploy/README.md), stop Compose first so the ports are available. The [monitoring guide](monitoring/README.md) includes a controlled outage and recovery exercise.

## Follow a request

```mermaid
flowchart LR
  User[Planner] -->|POST /api/optimize| API[FastAPI service]
  API --> A[Replica A]
  API --> B[Replica B]
  P[Prometheus] -->|GET /metrics| A
  P -->|GET /metrics| B
  G[Grafana] -->|PromQL| P
  P --> R[Alert rules]
```

The [example request](app/README.md#example-request) starts with a crossed route around a square. The optimal order `[0, 2, 1, 3, 0]` reduces the distance from 536.889 km to 444.763 km, saving 17.16%.

## Where it runs

The public GitHub Pages preview computes routes inside the browser. Preview traffic stays out of the server metrics. Each Actions run deploys the Python API and monitoring stack in isolated environments and removes them after verification. The images below and above come from the Kubernetes browser checks on the latest successful main deployment. A persistent backend needs a separate host or cluster.

[![Grafana dashboard captured during a Kubernetes run](https://hellfire3675.github.io/parcelpath/grafana.png)](monitoring/README.md)
