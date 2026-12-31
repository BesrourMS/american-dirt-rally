"""Tools that the trucks are built with: pressed panels with rolled edges, turned parts, bent tubes, rubber seals, rounded boxes.

A panel is a flat outline, laid over a curved surface. Its rim is rolled inwards like that of real sheet metal, which is what
catches the light along the gaps between doors, hood and fenders.
"""
import math
from pathlib import Path

import bpy  # First: it brings the next ones along.
import bmesh
import mapbox_earcut as earcut
import numpy as np
import shapely
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from shapely.geometry import Point, Polygon, box

MODELS = Path(__file__).resolve().parent.parent / "assets" / "models"
V = lambda *q: np.array(q, dtype=float)
X, Y, Z = np.eye(3)


def unit(v):
    return np.asarray(v, float) / max(np.linalg.norm(v), 1e-12)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ outlines
def rounded(w, h, r, k=6, at=(0, 0)):
    """A rectangle with round corners. `w` and `h` are half its size."""
    pts = []
    for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for a in np.linspace(0, math.pi / 2, k):
            t = a + i * math.pi / 2
            pts.append((at[0] + sx * (w - r) + math.cos(t) * r, at[1] + sy * (h - r) + math.sin(t) * r))
    return pts


def circle(r, k=32, at=(0, 0)):
    return [(at[0] + math.cos(t) * r, at[1] + math.sin(t) * r) for t in np.arange(k) / k * 2 * math.pi]


def fillet(points, r, k=6):
    """A polygon with its corners rounded off. `r` = one radius, or one for each corner."""
    pts = [np.asarray(p, float) for p in points]
    rs = r if np.ndim(r) else [r] * len(pts)
    out = []
    for i, p in enumerate(pts):
        a, b = pts[i - 1], pts[(i + 1) % len(pts)]
        u, v = unit(a - p), unit(b - p)
        angle = math.acos(np.clip(u @ v, -1, 1))
        if rs[i] <= 0 or angle > math.pi - .02:
            out.append(p)
            continue
        cut = min(rs[i] / math.tan(angle / 2), np.linalg.norm(a - p) * .49, np.linalg.norm(b - p) * .49)
        q0, q1 = p + u * cut, p + v * cut
        for t in np.linspace(0, 1, k):  # A parabola is close enough to an arc.
            out.append(q0 * (1 - t) ** 2 + p * 2 * t * (1 - t) + q1 * t * t)
    return [tuple(q) for q in out]


def bent(points, r, k=5):
    """An open line in space with its corners rounded off."""
    pts = [np.asarray(p, float) for p in points]
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, p, b = pts[i - 1], pts[i], pts[i + 1]
        cut = min(r, np.linalg.norm(a - p) * .49, np.linalg.norm(b - p) * .49)
        q0, q1 = p + unit(a - p) * cut, p + unit(b - p) * cut
        out += [q0 * (1 - t) ** 2 + p * 2 * t * (1 - t) + q1 * t * t for t in np.linspace(0, 1, k)]
    return out + [pts[-1]]


def lines(a, b, coarse, *busy):
    """Where a grid has its lines: `coarse` apart, but close together in the `busy` parts (from, to, how close)."""
    out = list(np.linspace(a, b, max(int((b - a) / coarse + .5), 1) + 1))
    for c, d, fine in busy:
        out = [q for q in out if not c - fine * .5 < q < d + fine * .5] + list(np.linspace(c, d, max(int((d - c) / fine + .5), 1) + 1))
    return np.array(sorted(out))


class Model:
    """Pieces of one material each, collected and written as one OBJ with a surface for every slot."""

    def __init__(self, slots):
        self.slots, self.parts = slots, []

    def add(self, mat, v, f, crease=38.0, dark=1.0, mirror=False):
        """`f` = polygons that face outwards when their corners run anticlockwise."""
        assert mat in self.slots, mat
        v = np.asarray(v, float)
        self.parts.append((mat, v, [tuple(int(i) for i in q) for q in f], crease, dark))
        if mirror:
            self.parts.append((mat, v * (-1, 1, 1), [tuple(int(i) for i in q[::-1]) for q in f], crease, dark))

    # -------------------------------------------------------------- panels
    def panel(self, mat, outline, surface, out, holes=(), r=.006, depth=.018, grid=.09, bulge=None, mirror=False, back=False, crease=38, dark=1.0, steps=3):
        """`surface(u, v)` turns places on the outline's plane, in metres, into places in space. `out` = roughly outwards."""
        whole = Polygon(outline, [h for h in holes])
        if not whole.is_valid:
            whole = whole.buffer(0)
        flat = whole.buffer(-r, join_style="mitre") if r else whole
        spots, index, faces = [], {}, []

        def spot(p):
            key = (round(p[0], 5), round(p[1], 5))
            if key not in index:
                index[key] = len(spots)
                spots.append(key)
            return index[key]
        u0, v0, u1, v1 = flat.bounds
        gu, gv = grid if isinstance(grid, tuple) else (grid, grid)
        spread = lambda g, a, b: np.linspace(a - 1.07e-3, b + 1.07e-3, max(int((b - a) / g + .5), 1) + 1) if np.isscalar(g) else np.r_[a - 1e-3, [q for q in g if a + 2e-3 < q < b - 2e-3], b + 1e-3]
        us, vs = spread(gu, u0, u1), spread(gv, v0, v1)
        for a, b in zip(us, us[1:]):
            for c, d in zip(vs, vs[1:]):
                got = flat.intersection(box(a, c, b, d))
                for g in (got.geoms if hasattr(got, "geoms") else [got]):
                    if g.geom_type != "Polygon" or g.area < 1e-9:
                        continue
                    g = shapely.geometry.polygon.orient(g)
                    loop = [spot(p) for p in g.exterior.coords[:-1]]
                    loop = [q for i, q in enumerate(loop) if q != loop[i - 1]]
                    if len(loop) < 3:
                        continue
                    if len(loop) == 4 and abs(g.area - g.minimum_rotated_rectangle.area) < 1e-7 and not g.interiors:
                        faces.append(tuple(loop))
                        continue
                    pts = [spots[q] for q in loop]
                    ends, ids = [len(pts)], list(loop)
                    for h in g.interiors:
                        q = [spot(p) for p in h.coords[:-1]]
                        ids += q
                        pts += [spots[e] for e in q]
                        ends.append(len(pts))
                    t = earcut.triangulate_float64(np.array(pts, dtype=np.float64), np.array(ends, dtype=np.uint32)).reshape(-1, 3)
                    for q in t:
                        p = [np.array(spots[ids[e]]) for e in q]
                        turn = (p[1][0] - p[0][0]) * (p[2][1] - p[0][1]) - (p[1][1] - p[0][1]) * (p[2][0] - p[0][0])
                        if abs(turn) > 1e-10:
                            faces.append(tuple(ids[e] for e in (q if turn > 0 else q[::-1])))
        # The rim: every edge that belongs to one face only.
        edges = set()
        for f in faces:
            for a, b in zip(f, f[1:] + f[:1]):
                edges.discard((b, a)) if (b, a) in edges else edges.add((a, b))
        follow = {}
        for a, b in edges:
            follow.setdefault(a, []).append(b)
        loops = []
        while follow:
            start = next(iter(follow))
            loop, here = [], start
            while here in follow:
                loop.append(here)
                nexts = follow[here]
                here = nexts.pop()
                if not nexts:
                    del follow[loop[-1]]
                if here == start:
                    break
            if len(loop) > 2:
                loops.append(loop)
        uv = [np.array(s) for s in spots]
        deep = [0.0] * len(uv)
        if r or depth:
            for loop in loops:
                p = np.array([spots[i] for i in loop])
                e = np.roll(p, -1, 0) - p
                e /= np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-12)
                n1 = np.stack((e[:, 1], -e[:, 0]), -1)
                n0 = np.roll(n1, 1, 0)
                n = n0 + n1
                n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
                n = n / np.maximum((n * n1).sum(1, keepdims=True), .5)
                rows = [loop]
                rings = [(r * math.sin(t), r * (1 - math.cos(t))) for t in np.linspace(0, math.pi / 2, steps + 1)[1:]] if r else []
                if depth > r:
                    rings.append((r, depth))
                if back:
                    rings.append((r - .012, depth))
                for off, down in rings:
                    rows.append(list(range(len(uv), len(uv) + len(loop))))
                    uv += list(p + n * off)
                    deep += [down] * len(loop)
                for x, y in zip(rows, rows[1:]):
                    for i in range(len(loop)):
                        j = (i + 1) % len(loop)
                        faces.append((x[i], y[i], y[j], x[j]))
        uv, deep = np.array(uv), np.array(deep)
        at = lambda a, b: np.stack(np.broadcast_arrays(*surface(a, b)), -1) if isinstance(surface(a, b), tuple) else surface(a, b)
        h = 1e-4
        p = at(uv[:, 0], uv[:, 1])
        n = np.cross(at(uv[:, 0] + h, uv[:, 1]) - at(uv[:, 0] - h, uv[:, 1]), at(uv[:, 0], uv[:, 1] + h) - at(uv[:, 0], uv[:, 1] - h))
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-15)
        flip = (n.mean(0) @ np.asarray(out, float)) < 0
        if flip:
            n = -n
            faces = [q[::-1] for q in faces]
        if bulge:
            p = p + n * bulge(uv[:, 0], uv[:, 1])[:, None]
        self.add(mat, p - n * deep[:, None], faces, crease, dark, mirror)

    # ------------------------------------------------------- lines and tubes
    def sweep(self, mat, path, profile, up, closed=False, caps=True, crease=38, mirror=False, dark=1.0, scale=None):
        """Draws a profile (side, up) along a path. `up` = one direction, or one for every point of the path."""
        p = np.array([np.asarray(q, float) for q in path])
        m, k = len(p), len(profile)
        way = (np.roll(p, -1, 0) - np.roll(p, 1, 0)) if closed else np.gradient(p, axis=0)
        way /= np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-12)
        ups = np.broadcast_to(np.asarray(up, float), (m, 3))
        side = np.cross(way, ups)
        side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-12)
        top = np.cross(side, way)
        size = np.ones(m) if scale is None else np.asarray(scale, float)
        # In a bend the profile stretches, so that the tube keeps its width.
        a = p - np.roll(p, 1, 0)
        a /= np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-12)
        stretch = 1 / np.clip((a * way).sum(1), .5, 1)
        if not closed:
            stretch[0] = 1
        q = np.asarray(profile, float)
        v = np.concatenate([p[i] + (side[i] * q[:, :1] * stretch[i] + top[i] * q[:, 1:]) * size[i] for i in range(m)])
        f = []
        for i in range(m if closed else m - 1):
            j = (i + 1) % m
            for e in range(k):
                g = (e + 1) % k
                f.append((i * k + e, i * k + g, j * k + g, j * k + e))
        area = sum(q[i, 0] * q[(i + 1) % k, 1] - q[(i + 1) % k, 0] * q[i, 1] for i in range(k))
        if caps and not closed:
            f += [tuple(range(k))[::-1], tuple((m - 1) * k + e for e in range(k))]
        if area < 0:
            f = [t[::-1] for t in f]
        # side x top = -way: turn round what faces inwards.
        self.add(mat, v, [t[::-1] for t in f], crease, dark, mirror)

    def tube(self, mat, points, r, sides=10, bend=.05, caps=True, mirror=False, dark=1.0, scale=None):
        pts = bent(points, bend) if len(points) > 2 and bend else [np.asarray(q, float) for q in points]
        way = pts[-1] - pts[0]
        up = Y if abs(unit(way) @ Y) < .85 and all(abs(unit(b - a) @ Y) < .97 for a, b in zip(pts, pts[1:])) else (Z if abs(unit(way) @ Z) < .85 else X)
        self.sweep(mat, pts, circle(r, sides), up, caps=caps, mirror=mirror, crease=50, dark=dark, scale=scale)

    def turned(self, mat, profile, centre, axis, n=32, mirror=False, crease=38, dark=1.0, start=0.0, wobble=None):
        """Spins a profile of (along the axis, radius) round it. The profile runs so that outwards is on its left."""
        axis = unit(axis)
        u = unit(np.cross(axis, Y if abs(axis @ Y) < .9 else Z))
        w = np.cross(axis, u)
        c = np.asarray(centre, float)
        t = start + np.arange(n) / n * 2 * math.pi
        v, f = [], []
        for x, r in profile:
            rr = r if wobble is None else r * wobble(t, x)
            v.append(c + axis * x + (np.cos(t)[:, None] * u + np.sin(t)[:, None] * w) * np.broadcast_to(rr, t.shape)[:, None])
        v = np.concatenate(v)
        for i in range(len(profile) - 1):
            for j in range(n):
                k = (j + 1) % n
                a, b, d, e = i * n + j, i * n + k, (i + 1) * n + k, (i + 1) * n + j
                if profile[i][1] < 1e-6:
                    f.append((a, d, e))
                elif profile[i + 1][1] < 1e-6:
                    f.append((a, b, e))
                else:
                    f.append((a, b, d, e))
        self.add(mat, v, f, crease, dark, mirror)

    # ---------------------------------------------------------------- solids
    def block(self, mat, lo, hi, r=.006, seg=2, turn=None, about=None, mirror=False, taper=None, crease=38, dark=1.0):
        """A box with round edges. `taper(v)` may move its corners before they are rounded."""
        lo, hi = np.minimum(lo, hi).astype(float), np.maximum(lo, hi).astype(float)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for p in bm.verts:
            q = (np.array(p.co) + .5) * (hi - lo) + lo
            p.co = taper(q) if taper else q
        r = min(r, (hi - lo).min() * .49)
        if r > 0:
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=r, segments=seg, profile=.5, affect="EDGES", clamp_overlap=True)
        self._take(mat, bm, turn, about if about is not None else (lo + hi) / 2, mirror, crease, dark)

    def cushion(self, mat, lo, hi, puff=.02, r=.04, turn=None, about=None, mirror=False, dark=1.0):
        """An upholstered block: round, and fuller in the middle of its faces."""
        lo, hi = np.minimum(lo, hi).astype(float), np.maximum(lo, hi).astype(float)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=5, use_grid_fill=True)
        mid, half = (lo + hi) / 2, (hi - lo) / 2
        for p in bm.verts:
            q = np.array(p.co) * 2
            inner = np.maximum(half - r, .001)
            s = q * half
            core = np.clip(s, -inner, inner)
            away = s - core
            d = np.linalg.norm(away)
            s = core + away / d * r if d > 1e-9 else s
            fat = np.prod([1 - .9 * abs(q[i]) ** 3 if abs(q[i]) < .999 else 1 for i in range(3)])
            s = s + np.where(np.abs(q) > .999, np.sign(q), 0) * puff * fat
            p.co = mid + s
        self._take(mat, bm, turn, about if about is not None else mid, mirror, 60, dark)

    def _take(self, mat, bm, turn, about, mirror, crease, dark):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.verts.index_update()
        v = np.array([p.co for p in bm.verts])
        if turn is not None:
            m = np.asarray(turn, float)
            v = (v - about) @ m.T + about
        f = [tuple(p.index for p in g.verts) for g in bm.faces]
        bm.free()
        self.add(mat, v, f, crease, dark, mirror)

    def loft(self, mat, rows, out, crease=38, closed=False, mirror=False, dark=1.0):
        """A skin over rows of points, which all have the same number of them. `out(centre)` = outwards there."""
        rows = [np.asarray(q, float) for q in rows]
        k, v, f = len(rows[0]), np.concatenate(rows), []
        for i in range(len(rows) - 1):
            for j in range(k if closed else k - 1):
                g = (j + 1) % k
                q = (i * k + j, i * k + g, (i + 1) * k + g, (i + 1) * k + j)
                p = v[list(q)]
                n = np.cross(p[2] - p[0], p[3] - p[1])
                d = out(p.mean(0)) if callable(out) else np.asarray(out, float)
                f.append(q if n @ d > 0 else q[::-1])
        self.add(mat, v, f, crease, dark, mirror)

    def bolt(self, at, way, size=.010, mat="chrome", mirror=False):
        at, way = np.asarray(at, float), unit(way)
        self.turned(mat, [(0, size * 1.45), (size * .18, size * 1.45), (size * .26, size * 1.30), (size * .26, 0)], at, way, 14, mirror)
        self.turned(mat, [(size * .2, size), (size * .72, size), (size * .86, size * .86), (size * .86, 0)], at, way, 6, mirror, crease=25)

    # --------------------------------------------------------------- the end
    def heaviest(self, count=14):
        """Which pieces have the most triangles, for tuning."""
        sizes = sorted(((sum(len(q) - 2 for q in f), mat, v.mean(0).round(2)) for mat, v, f, _, _ in self.parts), key=lambda q: -q[0])
        for q in sizes[:count]:
            print("     ", *q)

    def write(self, name, ground=0.0, others=(), rays=44, reach=1.3):
        """Normals, shadows in the corners, and the file. `others` = things that keep light away but are not written."""
        order = {s: [] for s in self.slots}
        soup_v, soup_f, base = [], [], 0
        for mat, v, f, crease, dark in self.parts:
            order[mat].append((v, f, crease, dark))
            if mat not in ("glass", "lens"):
                soup_v.append(v)
                soup_f += [tuple(i + base for i in q) for q in f]
                base += len(v)
        for v, f in others:
            soup_v.append(v)
            soup_f += [tuple(i + base for i in q) for q in f]
            base += len(v)
        tree = BVHTree.FromPolygons(np.concatenate(soup_v).tolist(), soup_f)
        rng = np.random.default_rng(5)
        d = rng.normal(0, 1, (rays, 3))
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        lines, first, total = [f"# American Dirt Rally, made by tools/generate_trucks.py"], 1, 0
        for mat, parts in order.items():
            lines.append(f"usemtl {mat}")
            if not parts:  # Every slot keeps its number.
                parts = [(np.array(((0, .5, 0), (.0001, .5, 0), (0, .5001, 0))), [(0, 1, 2)], 30, 1.0)]
            for v, faces, crease, dark in parts:
                tris = []
                for q in faces:
                    tris += [(q[0], q[1], q[2])] if len(q) == 3 else _quads(v, q)
                t = np.array(tris)
                n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
                size = np.linalg.norm(n, axis=1)
                keep = size > 1e-12
                t, n, size = t[keep], n[keep], size[keep]
                un = n / size[:, None]
                # Points at the same place belong together, whoever made them.
                keys, same = np.unique(np.round(v, 5), axis=0, return_inverse=True)
                same = same.ravel()
                touching = [[] for _ in keys]
                for i, q in enumerate(t):
                    for c in q:
                        touching[same[c]].append(i)
                limit = math.cos(math.radians(crease))
                table, vs, ns, fs = {}, [], [], []
                for i, q in enumerate(t):
                    corner = []
                    for c in q:
                        near = touching[same[c]]
                        k = [j for j in near if un[j] @ un[i] > limit]
                        m = n[k].sum(0)
                        m = m / max(np.linalg.norm(m), 1e-12)
                        key = (same[c], *np.round(m, 2))
                        if key not in table:
                            table[key] = len(vs)
                            vs.append(v[c])
                            ns.append(m)
                        corner.append(table[key])
                    fs.append(corner)
                for p, m in zip(vs, ns):
                    o, w, hits = Vector(p + m * .004), Vector(m), 0.0
                    for r in d:
                        q = Vector(r)
                        a = q.dot(w)
                        if a < 0:
                            q.negate()
                            a = -a
                        got = tree.ray_cast(o, q, reach)
                        if got[0] is not None:
                            hits += a * (1 - .55 * got[3] / reach)
                        elif q.y < 0 and p[1] + q.y * reach < ground:
                            hits += a * .35
                    shade = dark * (1 - min(hits / (rays * .5), 1)) ** .85
                    lines.append("v %.4f %.4f %.4f %.3f %.3f %.3f" % (*p, shade, shade, shade))
                lines += ["vn %.3f %.3f %.3f" % tuple(m) for m in ns]
                lines += ["f %d//%d %d//%d %d//%d" % tuple(np.repeat(np.array(c) + first, 2)) for c in fs]
                first += len(vs)
                total += len(fs)
        (MODELS / f"{name}.obj").write_text("\n".join(lines) + "\n")
        (MODELS / f"{name}.mtl").unlink(missing_ok=True)
        allv = np.concatenate([p[1] for p in self.parts])
        print(f"  {name}: {total} triangles, {first} corners, {allv.min(0).round(3)} to {allv.max(0).round(3)}", flush=True)


def _quads(v, q):
    if len(q) == 4:
        a, b, c, d = q
        return [(a, b, c), (a, c, d)] if np.linalg.norm(v[a] - v[c]) <= np.linalg.norm(v[b] - v[d]) else [(b, c, d), (b, d, a)]
    p = v[list(q)]
    n = sum(np.cross(p[i] - p[0], p[(i + 1) % len(q)] - p[0]) for i in range(1, len(q) - 1))
    n = unit(n)
    u = unit(np.cross(n, X if abs(n[0]) < .8 else Y))
    w = np.cross(n, u)
    flat = np.stack((p @ u, p @ w), -1)
    t = earcut.triangulate_float64(flat.astype(np.float64), np.array([len(q)], dtype=np.uint32)).reshape(-1, 3)
    out = []
    for a, b, c in t:
        turn = (flat[b] - flat[a])[0] * (flat[c] - flat[a])[1] - (flat[b] - flat[a])[1] * (flat[c] - flat[a])[0]
        out.append((q[a], q[b], q[c]) if turn > 0 else (q[a], q[c], q[b]))
    return out
