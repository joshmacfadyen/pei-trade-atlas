"""Build docs/colonies.json: the outline of each colony named in the returns, for tinting on Plate A.

The returns record a colony or country, not the port goods left from, so Plate A tints the whole colony
and sets its pie on its own land. This script makes those outlines from Natural Earth 1:50m admin-1
units (the `subunits` object of north-america_50m.json in the npm package sane-topojson):

  Nova Scotia       NS
  New Brunswick     NB
  Canada            QC + ON (the Province of Canada), less the Magdalen Islands
  Newfoundland      NL
  United States     ME, NH, VT, MA, RI, CT, NY, NJ, PA (the states on the map)
  Magdalen Islands  the QC polygons in the Gulf around Havre Aubert

Polygons wholly outside the mapped region (80-50 W, 38-55 N) are left out. Each ring is simplified (Douglas-Peucker, 0.02 degrees; 0.004 for the small Magdalen Islands) and
coordinates are rounded to 0.001 degrees. Ring winding is kept as Natural Earth gives it: reversing it
makes d3 fill the outside of the shape.

Note: this script was rewritten after the original was lost. It reproduces the committed colonies.json
polygon for polygon, but its simplification can differ from it by a point or two per ring.

Usage: python scripts/build_colonies.py <north-america_50m.json> docs/colonies.json
"""
import json, sys, math

COLONIES = [
    ('Nova Scotia', 'NS', ['NS']),
    ('New Brunswick', 'NB', ['NB']),
    ('Canada', 'QC+ON', ['QC', 'ON']),
    ('Newfoundland', 'NL', ['NL']),
    ('United States', 'ME+NH+VT+MA+RI+CT+NY+NJ+PA', ['ME', 'NH', 'VT', 'MA', 'RI', 'CT', 'NY', 'NJ', 'PA']),
]
MAGDALENS = (-62.3, 47.0, -61.2, 47.9)   # lon0, lat0, lon1, lat1
WINDOW = (-80.0, 38.0, -50.0, 55.0)      # polygons wholly outside the mapped region are left out


def decode_arcs(topo):
    sx, sy = topo['transform']['scale']; tx, ty = topo['transform']['translate']
    out = []
    for arc in topo['arcs']:
        x = y = 0; pts = []
        for dx, dy in arc:
            x += dx; y += dy; pts.append((x * sx + tx, y * sy + ty))
        out.append(pts)
    return out


def ring(arcs, idx):
    pts = []
    for i in idx:
        a = arcs[i] if i >= 0 else arcs[~i][::-1]
        pts.extend(a if not pts else a[1:])
    return pts


def polygons(arcs, geom):
    if geom['type'] == 'Polygon':
        return [[ring(arcs, r) for r in geom['arcs']]]
    if geom['type'] == 'MultiPolygon':
        return [[ring(arcs, r) for r in p] for p in geom['arcs']]
    return []


def dp(pts, tol):
    """Douglas-Peucker on an open polyline."""
    if len(pts) < 3: return pts
    a, b = pts[0], pts[-1]; dmax, k = -1, 0
    for i in range(1, len(pts) - 1):
        p = pts[i]
        if a == b: d = math.dist(p, a)
        else: d = abs((b[0] - a[0]) * (a[1] - p[1]) - (a[0] - p[0]) * (b[1] - a[1])) / math.dist(a, b)
        if d > dmax: dmax, k = d, i
    if dmax <= tol: return [a, b]
    return dp(pts[:k + 1], tol)[:-1] + dp(pts[k:], tol)


def simplify_ring(r, tol):
    # split the closed ring at its far point so both halves are open lines
    far = max(range(len(r)), key=lambda i: math.dist(r[0], r[i]))
    s = dp(r[:far + 1], tol)[:-1] + dp(r[far:], tol)
    s = [(round(x, 3), round(y, 3)) for x, y in s]
    s = [p for i, p in enumerate(s) if i == 0 or p != s[i - 1]]
    if s[0] != s[-1]: s.append(s[0])
    return s if len(s) >= 4 else None


def outside(poly, box):
    x0, y0, x1, y1 = box
    xs = [p[0] for p in poly[0]]; ys = [p[1] for p in poly[0]]
    return max(xs) < x0 or min(xs) > x1 or max(ys) < y0 or min(ys) > y1


def clean(polys, tol):
    out = []
    for p in polys:
        if outside(p, WINDOW): continue
        rings = [simplify_ring(r, tol) for r in p]
        if rings[0] is None: continue
        out.append([[list(q) for q in r] for r in rings if r])
    return out


def in_box(poly, box):
    x0, y0, x1, y1 = box
    xs = [p[0] for p in poly[0]]; ys = [p[1] for p in poly[0]]
    return min(xs) >= x0 and max(xs) <= x1 and min(ys) >= y0 and max(ys) <= y1


def main(src, dst):
    topo = json.load(open(src)); arcs = decode_arcs(topo)
    units = {g.get('id'): g for g in topo['objects']['subunits']['geometries']}
    feats = []; mag = []
    for name, source, ids in COLONIES:
        polys = []
        for u in ids:
            ps = polygons(arcs, units[u])
            if u == 'QC':
                mag += [p for p in ps if in_box(p, MAGDALENS)]
                ps = [p for p in ps if not in_box(p, MAGDALENS)]
            polys += ps
        feats.append((name, source, clean(polys, 0.02)))
    feats.append(('Magdalen Islands', 'QC (islands)', clean(mag, 0.004)))
    fc = {'type': 'FeatureCollection', 'features': [
        {'type': 'Feature', 'properties': {'name': n, 'source': s}, 'geometry': {'type': 'MultiPolygon', 'coordinates': c}}
        for n, s, c in feats]}
    json.dump(fc, open(dst, 'w'), separators=(',', ':'))
    for n, s, c in feats: print(f'{n:17s} {len(c):3d} polygons, {sum(len(p[0]) for p in c):5d} points')


if __name__ == '__main__':
    main(*sys.argv[1:3])
