"""Exact shortest depot tours on a spherical Earth, with no network calls."""

from dataclasses import dataclass
from math import asin, cos, fsum, radians, sin, sqrt

EARTH_KM = 6371.0088
MIN_STOPS, MAX_STOPS = 3, 12
Point = tuple[float, float]


@dataclass(frozen=True)
class Tour:
    order: list[int]
    distance_km: float
    original_km: float
    savings_pct: float
    legs_km: list[float]


def haversine(a: Point, b: Point) -> float:
    """Great-circle distance between latitude/longitude pairs in degrees."""
    lat_a, lat_b = radians(a[0]), radians(b[0])
    d_lon = radians((b[1] - a[1] + 180) % 360 - 180)
    h = sin((lat_b - lat_a) / 2) ** 2 + cos(lat_a) * cos(lat_b) * sin(d_lon / 2) ** 2
    return 2 * EARTH_KM * asin(sqrt(min(1.0, max(0.0, h))))


def _best_order(distances: list[list[float]]) -> list[int]:
    # Bit i-1 represents non-depot stop i. Each state stores the best path
    # cost from depot 0 and the predecessor needed to reconstruct that path.
    n = len(distances)
    full = (1 << (n - 1)) - 1
    best: dict[tuple[int, int], tuple[float, int]] = {}
    for mask in range(1, full + 1):
        for end in range(1, n):
            bit = 1 << (end - 1)
            if not mask & bit:
                continue
            before = mask ^ bit
            if not before:
                best[mask, end] = (distances[0][end], 0)
            else:
                best[mask, end] = min(
                    (best[before, prev][0] + distances[prev][end], prev)
                    for prev in range(1, n)
                    if before & (1 << (prev - 1))
                )

    _, end = min((best[full, i][0] + distances[i][0], i) for i in range(1, n))
    reverse_path = []
    mask = full
    while mask:
        reverse_path.append(end)
        prev = best[mask, end][1]
        mask ^= 1 << (end - 1)
        end = prev
    # The distance matrix is symmetric. Canonicalize the direction.
    if reverse_path[0] > reverse_path[-1]:
        reverse_path.reverse()
    return [0, *reverse_path, 0]


def optimize(points: list[Point]) -> Tour:
    """Minimize travel distance and compare against the submitted stop order."""
    n = len(points)
    if not MIN_STOPS <= n <= MAX_STOPS:
        raise ValueError(f"Provide {MIN_STOPS} to {MAX_STOPS} stops including the depot")
    distances = [[0.0] * n for _ in points]
    for i, point in enumerate(points):
        for j in range(i):
            distances[i][j] = distances[j][i] = haversine(point, points[j])

    def legs(order: list[int]) -> list[float]:
        return [distances[i][j] for i, j in zip(order, order[1:])]

    baseline = [*range(n), 0]
    original = fsum(legs(baseline))
    order = _best_order(distances)
    total = fsum(legs(order))
    if original - total < 1e-9:
        order, total = baseline, original
    return Tour(
        order=order,
        distance_km=round(total, 3),
        original_km=round(original, 3),
        savings_pct=round((original - total) * 100 / original, 2) if original else 0.0,
        legs_km=[round(km, 3) for km in legs(order)],
    )
