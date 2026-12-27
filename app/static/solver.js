// The optional static preview mirrors the API for 3–12 validated stops.
// The deployed FastAPI app never selects this code path.
const radians = Math.PI / 180;

export function haversine(a, b) {
  const dLat = (a.lat - b.lat) * radians;
  const dLon = (a.lon - b.lon) * radians;
  const h = Math.sin(dLat / 2) ** 2 +
    Math.cos(a.lat * radians) * Math.cos(b.lat * radians) * Math.sin(dLon / 2) ** 2;
  return 2 * 6371.0088 * Math.asin(Math.sqrt(Math.min(1, h)));
}

export function solve(stops) {
  if (stops.length < 3 || stops.length > 12) throw new RangeError('Expected 3–12 stops.');
  const dist = stops.map(a => stops.map(b => haversine(a,b)));
  const original = [...stops.keys(), 0];
  const legs = route => route.slice(1).map((j,i) => dist[route[i]][j]);
  const sum = list => list.reduce((a,b) => a+b,0);
  const baseline = sum(legs(original));
  const full = (1 << (stops.length - 1)) - 1;
  const memo = new Map();
  function visit(mask, end) {
    if (!mask) return {cost: dist[0][end], last: 0};
    const key = mask * stops.length + end;
    if (memo.has(key)) return memo.get(key);
    let best = {cost: Infinity};
    for (let i=1; i<stops.length; i++) {
      const bit = 1 << (i-1);
      if (!(mask & bit)) continue;
      const cost = visit(mask ^ bit, i).cost + dist[i][end];
      if (cost < best.cost) best = {cost, last: i};
    }
    memo.set(key, best);
    return best;
  }
  let order = [0], mask = full;
  while (mask) {
    const i = visit(mask, order.at(-1)).last;
    order.push(i);
    mask ^= 1 << (i-1);
  }
  order.push(0);
  if (order[1] > order.at(-2)) order.reverse();
  if (baseline - visit(full, 0).cost <= 1e-9) order = original;
  const distances = legs(order), distance = sum(distances);
  return {
    order,
    distance_km: +distance.toFixed(3),
    original_km: +baseline.toFixed(3),
    legs_km: distances.map(d => +d.toFixed(3)),
    savings_pct: baseline ? +(100*(1-distance/baseline)).toFixed(2) : 0
  };
}
