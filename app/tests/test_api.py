import asyncio

import httpx
import pytest
from prometheus_client.parser import text_string_to_metric_families

import main

STOPS = [
    {"name": "Depot", "lat": 0, "lon": 0},
    {"name": "A", "lat": 1, "lon": 1},
    {"name": "B", "lat": 0, "lon": 1},
    {"name": "C", "lat": 1, "lon": 0},
]


def request(method, url, **kwargs):
    async def send():
        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.request(method, url, **kwargs)

    return asyncio.run(send())


def test_static_files_and_probes():
    for path in ("/healthz", "/readyz"):
        response = request("GET", path)
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}
    homepage = request("GET", "/")
    assert homepage.status_code == 200
    assert "ParcelPath" in homepage.text
    assert request("GET", "/static/mark.svg").status_code == 200


def test_missing_index_fails_readiness_only(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "STATIC", tmp_path)
    assert request("GET", "/readyz").status_code == 503
    assert request("GET", "/healthz").status_code == 200


def test_crossed_square():
    response = request("POST", "/api/optimize", json={"stops": STOPS})
    assert response.status_code == 200
    assert response.json() == {
        "order": [0, 2, 1, 3, 0],
        "distance_km": 444.763,
        "original_km": 536.889,
        "savings_pct": 17.16,
        "legs_km": [111.195, 111.195, 111.178, 111.195],
    }


@pytest.mark.parametrize(
    "bad_fields",
    [
        {"lat": -90.01}, {"lat": 91}, {"lon": 181}, {"lon": -180.01},
        {"lat": True}, {"lat": "0"}, {"lon": None}, {"lng": 0},
        {"name": "   "}, {"name": "x" * 81}, {"name": 12},
    ],
)
def test_rejects_invalid_stop(bad_fields):
    payload = {"stops": [STOPS[0] | bad_fields, *STOPS[1:]]}
    result = request("POST", "/api/optimize", json=payload)
    assert result.status_code == 422
    assert result.json()["detail"][0]["loc"][:3] == ["body", "stops", 0]


@pytest.mark.parametrize("payload", [{}, {"stops": STOPS[:2]}, {"stops": STOPS * 3 + STOPS[:1]}])
def test_requires_three_to_twelve_stops(payload):
    assert request("POST", "/api/optimize", json=payload).status_code == 422


def test_rejects_nonfinite_numbers_without_echoing_data():
    stop = '{"name":"Private location","lat":NaN,"lon":0}'
    response = request(
        "POST",
        "/api/optimize",
        content='{"stops":[' + ",".join([stop] * 3) + "]}",
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422
    assert "Private location" not in response.text


def scrape():
    response = request("GET", "/metrics")
    assert response.status_code == 200
    assert response.headers["Content-Type"].startswith("text/plain")
    return {
        (s.name, frozenset(s.labels.items())): s.value
        for family in text_string_to_metric_families(response.text)
        for s in family.samples
        if s.name.startswith("parcelpath_")
    }


def test_metrics_count_successes_and_errors_separately():
    before = scrape()
    request("POST", "/api/optimize", json={"stops": STOPS})
    request("POST", "/api/optimize", json={"stops": []})
    after = scrape()

    def delta(metric, **labels):
        key = ("parcelpath_" + metric, frozenset(labels.items()))
        return after[key] - before.get(key, 0)

    endpoint = {"method": "POST", "route": "/api/optimize"}
    assert delta("http_requests_total", status="200", **endpoint) == 1
    assert delta("http_requests_total", status="422", **endpoint) == 1
    assert delta("http_request_duration_seconds_count", **endpoint) == 2
    assert delta("optimizations_total") == 1
    assert delta("stops_count") == 1
    assert delta("stops_sum") == 4


def test_dynamic_paths_and_methods_do_not_create_metric_labels():
    request("CUSTOM", "/my-private-address")
    request("GET", "/static/my-private-address")
    samples = scrape()
    for key in samples:
        assert "my-private-address" not in str(key)
        assert "CUSTOM" not in str(key)
        assert "/metrics" not in str(key)
