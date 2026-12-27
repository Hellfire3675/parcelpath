"""Check both user interfaces in Chrome and record the running cluster."""

import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from playwright.sync_api import sync_playwright

from verify import API, GRAFANA, request


def check_planner(page, url, label):
    page.goto(url)
    ready = page.locator('#planner[data-state="ready"]')
    ready.wait_for()
    assert page.inner_text("#mode") == label
    assert page.locator("#map .pin").count() == 7
    assert page.locator("#stops .stop").count() == 7
    distance = page.inner_text("#route-distance")
    assert distance.endswith(" km")
    if label == "API connected":
        page.screenshot(path="dist/planner.png", full_page=True)
    page.select_option("#cities", "paris")
    ready.wait_for()
    assert page.locator("#stops .stop").count() == 6
    page.click("#add-stop")
    page.fill("#stop-name", "Test delivery")
    page.fill("#stop-lat", "48.85")
    page.fill("#stop-lon", "2.37")
    page.click("#save-stop")
    ready.wait_for()
    assert page.locator("#stops .stop").count() == 7
    with page.expect_download() as result:
        page.click("#export")
    assert "Test delivery" in result.value.path().read_text(encoding="utf8")
    return distance


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    page = browser.new_page(viewport={"width": 1440, "height": 1000})
    backend = check_planner(page, API, "API connected")
    handler = partial(SimpleHTTPRequestHandler, directory="dist")
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        preview = check_planner(page, f"http://127.0.0.1:{server.server_port}", "Browser preview")
        assert preview == backend
        server.shutdown()

    dashboard = request(GRAFANA + "/api/dashboards/uid/parcelpath")["meta"]["url"]
    page.goto(GRAFANA + dashboard + "?kiosk&from=now-2m&to=now&theme=dark")
    page.get_by_text("Responding replicas", exact=True).first.wait_for()
    page.get_by_text("Completed plans", exact=True).first.wait_for()
    page.wait_for_function("document.querySelectorAll('canvas').length >= 2")
    page.screenshot(path="dist/grafana.png", full_page=True)
    browser.close()
