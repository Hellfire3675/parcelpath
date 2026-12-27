"""Exercise the complete local stack. Requires Python 3.10+ and forwarded ports."""

import json
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

API = "http://127.0.0.1:8000"
PROM = "http://127.0.0.1:9090"
GRAFANA = "http://127.0.0.1:3000"
STOPS = [{"name": str(i), "lat": lat, "lon": lon}
         for i, (lat, lon) in enumerate([(0, 0), (1, 1), (0, 1), (1, 0)])]


def request(url, data=None):
    from urllib.request import Request

    body = None if data is None else json.dumps(data).encode()
    req = Request(url, data=body, headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=5) as response:
        return json.load(response)


def eventually(check, seconds=90):
    deadline = time.monotonic() + seconds
    while True:
        try:
            return check()
        except (URLError, OSError, AssertionError, ValueError, IndexError) as exc:
            if time.monotonic() > deadline:
                raise
            print(f"Waiting for {check.__name__} ({exc})", flush=True)
            time.sleep(2)


def query(base, expr):
    data = request(base + "/api/v1/query?" + urlencode({"query": expr}))
    return float(data["data"]["result"][0]["value"][1])


def verify(expected):
    for url in [API + "/readyz", API + "/healthz", GRAFANA + "/api/health"]:
        eventually(lambda: request(url))

    def targets():
        up = query(PROM, 'sum(up{job="parcelpath"})')
        assert up == expected, f"{up} live targets, expected {expected}"

    eventually(targets)
    rules = request(PROM + "/api/v1/rules")["data"]["groups"]
    assert sum(len(g["rules"]) for g in rules if g["name"] == "parcelpath") == 3
    initial = query(PROM, 'sum(parcelpath_optimizations_total{job="parcelpath"})')
    try:
        request(API + "/api/optimize", {"stops": []})
    except HTTPError as exc:
        assert exc.code == 422
    else:
        raise AssertionError("Invalid stops accepted")

    for i in range(30):
        route = request(API + "/api/optimize", {"stops": STOPS})
        assert route["order"] in ([0, 2, 1, 3, 0], [0, 3, 1, 2, 0])
        assert 444 < route["distance_km"] < 445
        time.sleep(0.4)

    def dashboard():
        info = request(GRAFANA + "/api/dashboards/uid/parcelpath")
        assert len(info["dashboard"]["panels"]) == 8
        via_grafana = GRAFANA + "/api/datasources/proxy/uid/prometheus"
        total = query(via_grafana, 'sum(parcelpath_optimizations_total{job="parcelpath"})')
        assert total >= initial + 30, f"Only {total - initial} new optimizations"
        return info["meta"]["url"], total

    url, total = eventually(dashboard)
    print(json.dumps({"targets": expected, "optimizations": total, "dashboard": url,
                      "alerts": 3, "panels": 8, "sample": route}, indent=2))


if __name__ == "__main__":
    verify(int(sys.argv[1]))
