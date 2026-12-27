"""Compare browser and backend tours with deterministic inputs across all sizes."""

import json
import subprocess
import sys
from pathlib import Path
from random import Random

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from optimizer import optimize


def main():
    rng = Random(42)
    cases = [
        [{"lat": rng.uniform(-90, 90), "lon": rng.uniform(-180, 180)} for _ in range(n)]
        for n in range(3, 13) for _ in range(4)
    ]
    cases.extend([
        [{"lat": 0, "lon": 0}] * 12,
        [{"lat": 0, "lon": lon} for lon in (179, -179, 170, -170)],
    ])
    js = """
      import { solve } from './app/static/solver.js';
      import fs from 'node:fs';
      console.log(JSON.stringify(JSON.parse(fs.readFileSync(0, 'utf8')).map(solve)));
    """
    output = subprocess.check_output(
        ["node", "--input-type=module", "-e", js], input=json.dumps(cases), text=True
    )
    for stops, result in zip(cases, json.loads(output), strict=True):
        tour = optimize([(s["lat"], s["lon"]) for s in stops])
        assert result["distance_km"] == tour.distance_km, (stops, result, tour)
        assert result["savings_pct"] == tour.savings_pct
        assert result["order"][0] == result["order"][-1] == 0
        assert sorted(result["order"][:-1]) == list(range(len(stops)))
    print(f"Compared {len(cases)} routes with 3 to 12 stops.")


if __name__ == "__main__":
    main()
