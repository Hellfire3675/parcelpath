# Project 3 · Prometheus and Grafana

[Dashboard snapshot from Kubernetes](https://hellfire3675.github.io/parcelpath/grafana.png) · [Dashboard JSON](grafana/dashboards/parcelpath.json) · [Alert rules](prometheus/alerts.yml)

## Watch real traffic

From the repository root start Docker Compose and send 30 sample requests with the verification script. The script uses the Python standard library and also sends one invalid request to check validation.

```sh
docker compose up --build -d --wait
python scripts/verify.py 1
```

Open [Grafana](http://127.0.0.1:3000/d/parcelpath), [Prometheus targets](http://127.0.0.1:9090/targets), [alerts](http://127.0.0.1:9090/alerts) or [raw API metrics](http://127.0.0.1:8000/metrics). Run more [routes](http://127.0.0.1:8000) to see the charts move. Allow a few 5-second scrapes for rates and quantiles. Quiet periods may have no latency samples.

The provisioned dashboard tracks responding replicas, completed plans, p95 latency, error ratio, requests by status, latency percentiles, mean stop count and per-replica memory. Counts are process counters and reset on restart. The latency panels use histograms, so their quantiles are estimates.

## What Prometheus collects

Compose scrapes `parcelpath:8000`. The [Kubernetes configuration](prometheus/prometheus-k8s.yml) discovers individual API pod IPs via a headless service. This prevents a load balancer from mixing counters from different processes. Update the DNS suffix for clusters that use a custom domain.

Try these expressions in [Prometheus](http://127.0.0.1:9090/query). The first counts responsive replicas. The second computes per-second optimizer traffic by response code.

```promql
sum(up{job="parcelpath"})
```

```promql
sum by (status) (rate(parcelpath_http_requests_total{route="/api/optimize",method="POST"}[5m]))
```

## Alert drill

| Rule | Trigger | First check |
| --- | --- | --- |
| ParcelPathUnavailable | No healthy targets for one minute | Check discovery, container status and readiness |
| ParcelPathOptimizerErrors | Over 5% HTTP 5xx for two minutes | Inspect API logs and deployment changes |
| ParcelPathOptimizerSlow | p95 above 500 ms for two minutes | Check CPU load, request volume and stop counts |

The last two rules require at least 20 requests in the five-minute window. To try an outage on a disposable local stack, run `docker compose stop parcelpath`. Watch the availability rule go pending and then firing over the next minute or two. Run `docker compose start parcelpath` and confirm recovery. Rules are visible in Prometheus. External notifications would require an Alertmanager receiver.

To validate the rules without stopping a service, run the following with promtool from Prometheus v3.13.7 in `monitoring/prometheus`.

```sh
promtool check config prometheus.yml prometheus-k8s.yml
promtool test rules alerts.test.yml
```

## Access and storage

Grafana provisions an anonymous Viewer and disables its login form and basic authentication. Keep all ports local to a trusted machine. The Compose ports bind to loopback. Kubernetes uses internal services and ephemeral storage. Compose preserves Prometheus data in the `metrics` volume across `docker compose down`. Use `docker compose down -v` only when you also want to discard those samples.
