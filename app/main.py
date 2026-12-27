"""HTTP and metrics interface for ParcelPath."""

from pathlib import Path
from time import perf_counter
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from optimizer import MAX_STOPS, MIN_STOPS, Tour, optimize

STATIC = Path(__file__).resolve().parent / "static"
REQUESTS = Counter("parcelpath_http_requests_total", "HTTP responses", ("method", "route", "status"))
DURATION = Histogram(
    "parcelpath_http_request_duration_seconds",
    "Time taken to serve each response in seconds",
    ("method", "route"),
    buckets=(.001, .005, .01, .025, .05, .1, .25, .5, 1, 2.5, 5, 10),
)
OPTIMIZATIONS = Counter("parcelpath_optimizations_total", "Successful tour optimizations")
STOPS = Histogram(
    "parcelpath_stops",
    "Requested stops including the depot on successful optimizations",
    buckets=tuple(range(MIN_STOPS, MAX_STOPS + 1)),
)


class Stop(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class TourRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stops: list[Stop] = Field(min_length=MIN_STOPS, max_length=MAX_STOPS)


class ObserveHTTP:
    """Record bounded method/route labels without storing user-provided paths."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] == "/metrics":
            await self.app(scope, receive, send)
            return
        start, status = perf_counter(), 500
        method = scope["method"]
        if method not in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}:
            method = "OTHER"

        async def capture(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, capture)
        finally:
            route = getattr(scope.get("route"), "path", None) or "unmatched"
            if scope["path"].startswith("/static/"):
                route = "/static"
            REQUESTS.labels(method, route, str(status)).inc()
            DURATION.labels(method, route).observe(perf_counter() - start)


app = FastAPI(title="ParcelPath", version="1.0.0")
app.add_middleware(ObserveHTTP)
app.mount("/static", StaticFiles(directory=STATIC, check_dir=False), name="static")


@app.exception_handler(RequestValidationError)
async def invalid_input(_: Request, exc: RequestValidationError) -> JSONResponse:
    # Avoid echoing private stop data or non-JSON numeric values in error bodies.
    details = [
        {"loc": e["loc"], "msg": e["msg"], "type": e["type"]}
        for e in exc.errors()[:10]
    ]
    return JSONResponse({"detail": details}, status_code=422)


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/healthz", include_in_schema=False)
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz", include_in_schema=False)
async def ready() -> Response:
    if not (STATIC / "index.html").is_file():
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return JSONResponse({"status": "ok"})


@app.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    return Response(generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})


@app.post("/api/optimize", response_model=Tour)
def optimize_tour(request: TourRequest) -> Tour:
    """Return a round trip through all stops, starting and ending at the first."""
    tour = optimize([(s.lat, s.lon) for s in request.stops])
    STOPS.observe(len(request.stops))
    OPTIMIZATIONS.inc()
    return tour
