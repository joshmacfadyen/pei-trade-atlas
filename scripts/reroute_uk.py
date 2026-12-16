"""Send every United Kingdom route into the Gulf of St Lawrence by the Cabot Strait.

Ships from Britain to the Island's harbours came round Newfoundland's south coast and in
through the Cabot Strait, not through the Strait of Canso. This rewrites
routes['United Kingdom'][harbour] in Data/routes.json:

  sea anchor -> south of Saint-Pierre -> Cabot Strait -> off Cape Breton's west coast
  -> the Magdalen Islands route to the same harbour, joined where the course is shortest.

The Magdalen routes are already laid out on the water around the Island, so each UK route
joins them for the last leg. Every segment is checked against the land in docs/geo.json.

Usage: python scripts/reroute_uk.py Data/routes.json docs/geo.json
"""
import json, sys, math

WAYPOINTS = [(-56.3, 46.45), (-58.4, 46.85), (-59.85, 47.3), (-61.2, 46.95)]   # Saint-Pierre, approach, strait, Gulf entry

def inside(pt, ring):
    x, y = pt; c = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
    return c

def on_land(pt, polys):
    return any(inside(pt, p[0]) and not any(inside(pt, h) for h in p[1:]) for p in polys)

def land_hits(line, polys, step=0.01):
    hits = []
    for a, b in zip(line, line[1:]):
        n = max(1, int(math.dist(a, b) / step))
        for k in range(1, n):
            q = (a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
            if on_land(q, polys): hits.append(q)
    return hits

def main(routes_path, geo_path):
    R = json.load(open(routes_path)); G = json.load(open(geo_path))
    polys = []
    for f in G['region']['features'] + G['pei']['features']:
        g = f['geometry']
        polys += [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
    anchor = tuple(R['anchors']['United Kingdom'])
    def length(line): return sum(math.dist(a, b) for a, b in zip(line, line[1:]))
    for harbour, mag in R['routes']['Magdalen Islands'].items():
        # join the Magdalen route past its departure from the islands, at whichever point gives the
        # shortest course that stays on the water (north-shore harbours join beyond the islands)
        best = None
        for j in range(2, len(mag) - 1):
            new = [list(anchor)] + [list(w) for w in WAYPOINTS] + [list(p) for p in mag[j:]]
            # the last points sit at the harbour mouth, on the shoreline; ignore hits within 0.06 degrees of it
            bad = [q for q in land_hits([tuple(p) for p in new], polys) if math.dist(q, new[-1]) > 0.06]
            if not bad and (best is None or length(new) < length(best[1])): best = (j, new)
        if best is None: sys.exit(f'{harbour}: no course found that stays on the water')
        j, new = best
        R['routes']['United Kingdom'][harbour] = new
        print(f'{harbour:14s} {len(new)} points, joins the Magdalen route at {mag[j]}')
    json.dump(R, open(routes_path, 'w'), separators=(',', ':'))

if __name__ == '__main__':
    main(*sys.argv[1:3])
