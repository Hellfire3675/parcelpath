from itertools import permutations
from math import fsum, pi
from random import Random

import pytest

from optimizer import EARTH_KM, haversine, optimize


@pytest.mark.parametrize(
    ("a", "b", "degrees"),
    [
        ((0, 0), (0, 90), 90),
        ((0, 0), (0, 180), 180),
        ((0, 179.9), (0, -179.9), 0.2),
        ((90, -120), (90, 36), 0),
        ((-90, 180), (0, 180), 90),
        ((33, 180), (33, -180), 0),
    ],
)
def test_great_circle_distance(a, b, degrees):
    expected = EARTH_KM * pi * degrees / 180
    assert haversine(a, b) == pytest.approx(expected, abs=1e-8)
    assert haversine(b, a) == pytest.approx(expected, abs=1e-8)


@pytest.mark.parametrize("n", range(3, 9))
def test_matches_exhaustive_search(n):
    rng = Random(n)
    points = [(rng.uniform(-80, 80), rng.uniform(-180, 180)) for _ in range(n)]

    def length(path):
        return fsum(haversine(points[i], points[j]) for i, j in zip(path, path[1:]))

    expected = min(length((0, *p, 0)) for p in permutations(range(1, n)))
    result = optimize(points)
    assert result.order[0] == result.order[-1] == 0
    assert sorted(result.order[1:-1]) == list(range(1, n))
    assert length(result.order) == pytest.approx(expected, abs=1e-8)
    assert result.distance_km == round(expected, 3)
    assert result.original_km == round(length([*range(n), 0]), 3)
    assert result.distance_km <= result.original_km


def test_all_coincident_stops_keep_order():
    tour = optimize([(23, 15)] * 5)
    assert tour.order == [0, 1, 2, 3, 4, 0]
    assert tour.legs_km == [0] * 5
    assert tour.original_km == tour.distance_km == tour.savings_pct == 0


def test_maximum_size_preserves_distinct_visits_to_one_location():
    points = [(0, i % 4) for i in range(12)]
    tour = optimize(points)
    assert tour == optimize(points)
    assert sorted(tour.order[:-1]) == list(range(12))
    assert tour.order[0] == tour.order[-1] == 0
    assert len(tour.legs_km) == 12
    assert tour.distance_km == round(2 * haversine((0, 0), (0, 3)), 3)


@pytest.mark.parametrize("n", [0, 2, 13])
def test_bounds_before_search(n):
    with pytest.raises(ValueError):
        optimize([(0, 0)] * n)
