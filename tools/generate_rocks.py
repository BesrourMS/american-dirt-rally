#!/usr/bin/env python3
"""Makes the rocks that are drawn: boulders, stones and hoodoos.

The boulders that lie on the trails are two things. `boulder_a/b/c.obj` are the coarse shapes that the wheels feel; they are
not touched here. `boulder_a/b/c_look.obj` are what the player sees: the same shapes, worn round, cracked and finely divided.
Needs numpy, scipy, numba and Blender's Python module (pip install bpy).
"""
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from numba import njit, prange
from scipy.spatial import ConvexHull, cKDTree

MODELS = Path(__file__).resolve().parent.parent / "assets" / "models"


@njit(cache=True)
def _hash(x, y, z, seed):
    h = (x * 374761393 + y * 668265263 + z * 2147483647 + seed * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0 * 2 - 1


@njit(cache=True, parallel=True)
def noise(p, seed):
    """Smooth noise between -1 and 1 at the places `p`, one hill per metre."""
    out = np.empty(len(p))
    for q in prange(len(p)):
        x, y, z = p[q]
        i, j, k = int(np.floor(x)), int(np.floor(y)), int(np.floor(z))
        u, v, w = x - i, y - j, z - k
        u, v, w = u * u * (3 - 2 * u), v * v * (3 - 2 * v), w * w * (3 - 2 * w)
        s = 0.0
        for a in range(2):
            for b in range(2):
                for c in range(2):
                    s += _hash(i + a, j + b, k + c, seed) * (u if a else 1 - u) * (v if b else 1 - v) * (w if c else 1 - w)
        out[q] = s
    return out


def fbm(p, seed, octaves=5, gain=.5):
    s, k = np.zeros(len(p)), 1.0
    for o in range(octaves):
        s += noise(p * 2 ** o, seed + o) * k
        k *= gain
    return s


def ridged(p, seed, octaves=4):
    s, k = np.zeros(len(p)), 1.0
    for o in range(octaves):
        s += (1 - np.abs(noise(p * 2 ** o, seed + o)) * 2) * k
        k *= .5
    return s / 2


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def ball(levels):
    g = (1 + 5 ** .5) / 2
    v = [(-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g), (0, -1, -g), (0, 1, -g), (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1)]
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    v = [np.array(p) / np.linalg.norm(p) for p in v]
    for _ in range(levels):
        mid, new = {}, []

        def half(a, b):
            k = (min(a, b), max(a, b))
            if k not in mid:
                m = v[a] + v[b]
                v.append(m / np.linalg.norm(m))
                mid[k] = len(v) - 1
            return mid[k]
        for a, b, c in f:
            x, y, z = half(a, b), half(b, c), half(c, a)
            new += [(a, x, z), (b, y, x), (c, z, y), (x, y, z)]
        f = new
    return np.array(v), np.array(f)


def normals(v, f):
    n = np.zeros_like(v)
    face = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    for k in range(3):
        np.add.at(n, f[:, k], face)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def fewer(v, f, count):
    """The same shape with about `count` triangles."""
    if len(f) <= count:
        return v, f
    mesh = bpy.data.meshes.new("rock")
    mesh.from_pydata(v.tolist(), [], f.tolist())
    thing = bpy.data.objects.new("rock", mesh)
    bpy.context.scene.collection.objects.link(thing)
    mod = thing.modifiers.new("fewer", "DECIMATE")
    mod.ratio = count / len(f)
    mod.use_collapse_triangulate = True
    done = thing.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    done.calc_loop_triangles()
    v2 = np.empty(len(done.vertices) * 3)
    done.vertices.foreach_get("co", v2)
    f2 = np.empty(len(done.loop_triangles) * 3, dtype=np.int32)
    done.loop_triangles.foreach_get("vertices", f2)
    bpy.data.objects.remove(thing)
    return v2.reshape(-1, 3), f2.reshape(-1, 3)


def write(name, parts, count):
    """`parts` = list of (places, triangles, colours). The normals come from the fine shape, so the coarse one looks as rough."""
    total = sum(len(f) for _, f, _ in parts)
    lines, first = ["# American Dirt Rally, made by tools/generate_rocks.py"], 1
    made = 0
    for v, f, c in parts:
        n = normals(v, f)
        v2, f2 = fewer(v, f, int(count * len(f) / total))
        near = cKDTree(v).query(v2, k=4)
        weight = 1 / np.maximum(near[0], 1e-6)
        weight /= weight.sum(1, keepdims=True)
        n2, c2 = (n[near[1]] * weight[..., None]).sum(1), np.clip((c[near[1]] * weight[..., None]).sum(1), 0, 1)
        n2 /= np.linalg.norm(n2, axis=1, keepdims=True)
        lines += ["v %.4f %.4f %.4f %.3f %.3f %.3f" % (*p, *q) for p, q in zip(v2, c2)]
        lines += ["vn %.3f %.3f %.3f" % tuple(p) for p in n2]
        lines += ["f %d//%d %d//%d %d//%d" % tuple(np.repeat(t + first, 2)) for t in f2]
        first += len(v2)
        made += len(f2)
    (MODELS / f"{name}.obj").write_text("\n".join(lines) + "\n")
    (MODELS / f"{name}.mtl").unlink(missing_ok=True)
    low, high = np.min([p[0].min(0) for p in parts], 0), np.max([p[0].max(0) for p in parts], 0)
    print(f"  {name}: {made} triangles, {low.round(2)} to {high.round(2)}")


def tone(v, f, relief, low, high):
    """Grey: dark in the cracks, and where the rock meets the ground."""
    around = relief.copy()
    for _ in range(14):
        s, k = np.zeros(len(v)), np.zeros(len(v))
        for a, b in ((0, 1), (1, 2), (2, 0)):
            np.add.at(s, f[:, a], around[f[:, b]])
            np.add.at(s, f[:, b], around[f[:, a]])
            np.add.at(k, f[:, a], 1)
            np.add.at(k, f[:, b], 1)
        around = s / k
    size = np.linalg.norm(high - low) / 3
    cavity = np.clip((relief - around) / size * 16, -.5, .22)
    return np.clip((.90 + cavity) * (.70 + .30 * smooth(low[1], low[1] + (high[1] - low[1]) * .55, v[:, 1])), .25, 1)[:, None].repeat(3, 1)


def boulder(name, source, seed, count, rough=1.0, layered=0.0):
    """What a coarse boulder looks like. It keeps to the shape that the wheels touch, to within a few centimetres."""
    corners = np.array([[float(x) for x in s.split()[1:4]] for s in (MODELS / f"{source}.obj").read_text().split("\n") if s.startswith("v ")])
    hull = ConvexHull(corners)
    d, f = ball(5)
    planes = hull.equations  # n * x + c <= 0
    # Pieces have broken off here and there, which leaves flat faces a little inside the coarse shape.
    rng = np.random.default_rng(seed)
    cut = rng.normal(0, 1, (46, 3))
    cut /= np.linalg.norm(cut, axis=1, keepdims=True)
    planes = np.concatenate((planes, np.c_[cut, -(corners @ cut.T).max(0) * rng.uniform(.86, .99, 46)]))
    reach = np.maximum(d @ planes[:, :3].T, 0) / -planes[:, 3]
    r = (reach ** 44).sum(1) ** (-1 / 44) * 1.02
    p = d * r[:, None]
    warp = np.stack([fbm(p * 1.3 + 7 * k, seed + 20 + k, 3) for k in range(3)], -1)
    q = p + warp * .10
    crack = smooth(.80, .97, 1 - np.abs(noise(q * (1.5, 2.2, 1.5), seed + 3)) * 1.2)  # A few deep lines ...
    chips = np.abs(noise(q * 3.1, seed + 5))  # ... and flat places where pieces broke off.
    relief = .020 * fbm(p * 2.6, seed + 9, 5) - .055 * crack - .035 * smooth(.35, .0, chips) + .010 * fbm(p * 14, seed + 14, 3)
    if layered:
        y = (q @ np.array((.12, 1, .07))) * 9
        relief += layered * (.045 * (smooth(.0, .35, y % 1) - smooth(.75, 1, y % 1)) - .02)
    v = p + d * (relief * rough)[:, None]
    write(name, [(v, f, tone(v, f, relief, v.min(0), v.max(0)))], count)


def stone(name, seed, count):
    """The round fieldstone of the practice valley, about a metre in radius."""
    d, f = ball(5)
    rng = np.random.default_rng(seed)
    cut = rng.normal(0, 1, (30, 3))
    cut /= np.linalg.norm(cut, axis=1, keepdims=True)
    r = ((np.maximum(d @ cut.T / rng.uniform(.78, .98, 30), 0) ** 26).sum(1) + .98 ** 26) ** (-1 / 26) * .92 + .07 * fbm(d * 1.1, seed, 3)
    p = d * r[:, None] * (1.0, .74, .92)
    crack = smooth(.86, .98, 1 - np.abs(noise(p * 1.6, seed + 3)) * 1.2)
    relief = .022 * fbm(p * 2.4, seed + 9, 5) - .04 * crack + .010 * fbm(p * 13, seed + 14, 3)
    v = p + d * relief[:, None]
    write(name, [(v, f, tone(v, f, relief, v.min(0), v.max(0)))], count)


def hoodoo(name, seed, height, foot, neck, cap, count, waist=.55):
    """A column of soft red shale that is only still there because a block of sandstone keeps the rain off it."""
    rng = np.random.default_rng(seed)
    turns, rows = 160, 240
    a = np.arange(turns) / turns * 2 * math.pi
    t = np.linspace(0, 1, rows)
    A, T = np.meshgrid(a, t)
    A, T = A.ravel(), T.ravel()
    y = -.8 + (height + .84) * T
    around = np.stack((np.cos(A), np.zeros_like(A), np.sin(A)), -1)
    # Layers: hard ones stick out as ledges with sharp lower edges, soft ones are washed out.
    edges = np.sort(rng.uniform(.02, .98, int(height * 3.2)))
    hard = rng.uniform(-1, 1, len(edges) + 1)
    wobble = T + .012 * fbm(around * 1.4 + (0, seed, 0), seed + 1, 3) + .006 * np.sin(A + seed)
    k = np.searchsorted(edges, wobble)
    inside = np.minimum(wobble - np.r_[0, edges][k], np.r_[edges, 1][k] - wobble) * height
    ledge = hard[k] * smooth(0, .06, inside)
    slim = 1 - .30 * np.exp(-((T - waist) / .20) ** 2)
    r = (neck + (foot - neck) * (1 - T) ** 1.7) * slim * (1 + .10 * ledge)
    p = around * r[:, None] + np.stack((0 * y, y, 0 * y), -1)
    r = r * (1 + .17 * fbm(p * (1.0, .7, 1.0), seed + 2, 3))
    rill = ridged(np.stack((np.cos(A) * 3.2, y * .35, np.sin(A) * 3.2), -1), seed + 6, 3)  # Where the rain runs down.
    r = r * (1 - .13 * smooth(.35, .9, rill) * (1 - .5 * np.clip(hard[k], 0, 1))) + .02 * fbm(p * 5, seed + 8, 4)
    lean = .05 * height * T * T
    v = around * r[:, None] + np.stack((lean, y, 0 * y), -1)
    i, j = np.meshgrid(np.arange(rows - 1), np.arange(turns), indexing="ij")
    i, j = i.ravel(), j.ravel()
    c0, c1, c2, c3 = i * turns + j, i * turns + (j + 1) % turns, (i + 1) * turns + (j + 1) % turns, (i + 1) * turns + j
    f = np.concatenate((np.stack((c0, c2, c1), -1), np.stack((c0, c3, c2), -1)))
    red, top = np.array((.52, .345, .275)), np.array((.60, .45, .355))
    colour = red * (1 - T[:, None]) + top * T[:, None]
    thin = np.diff(np.r_[0, edges, 1])[k] * height < .30
    colour = np.where((thin & (hard[k] > .1))[:, None], (.74, .67, .60), colour)  # Gypsum.
    colour = np.where((hard[k] < -.45)[:, None], colour * (.86, .94, 1.08), colour)
    colour = colour * (1 + .07 * fbm(p * (.8, 5, .8), seed + 12, 3))[:, None]
    colour = colour * tone(v, f, r, v.min(0), v.max(0)) * 1.08
    # The cap.
    d, g = ball(5)
    cut = rng.normal(0, 1, (26, 3)) * (1, .5, 1)
    cut /= np.linalg.norm(cut, axis=1, keepdims=True)
    size = np.linalg.norm(cut * (1.0, .42, .9), axis=1) * rng.uniform(.88, 1.12, 26)
    box = ((np.abs(d / (1.04, .40, .92)) ** 12).sum(1) + (np.maximum(d @ cut.T / size, 0) ** 12).sum(1)) ** (-1 / 12) * cap
    s = d * box[:, None]
    warp = np.stack([fbm(s * .9 + 9 * m, seed + 40 + m, 3) for m in range(3)], -1)
    s = s + warp * .08 * cap
    bed = (s[:, 1] / cap * 4.5 + .3 * fbm(s, seed + 50, 2)) % 1
    relief = .035 * fbm(s * 2.2, seed + 52, 5) - .05 * cap * smooth(.88, .99, 1 - np.abs(noise(s * 1.4 / cap, seed + 55))) - .035 * smooth(.16, .0, np.abs(bed - .5))
    s = s + d * relief[:, None]
    s += np.array((.05 * height, height + .34 * cap, 0))
    sand = np.array((.66, .505, .385)) * tone(s, g, relief, s.min(0), s.max(0)) * 1.1
    write(name, [(v, f, colour), (s, g, sand)], count)


def clods(name, seed):
    """What a tyre throws: a lump of earth with a few crumbs flying around it, as one small mesh."""
    rng = np.random.default_rng(seed)
    d, f = ball(1)
    lines, first = ["# American Dirt Rally, made by tools/generate_rocks.py"], 1
    for k in range(9):
        size = .034 if k == 0 else rng.uniform(.004, .013)
        at = np.zeros(3) if k == 0 else rng.normal(0, .075, 3)
        e, g = (d, f) if k == 0 else ball(0)
        v = e * (1 + .35 * rng.normal(0, .5, (len(e), 1))) * rng.uniform(.7, 1.2, 3) * size + at
        n, tone_ = normals(v, g), rng.uniform(.75, 1.0)
        lines += ["v %.4f %.4f %.4f %.3f %.3f %.3f" % (*p, tone_, tone_, tone_) for p in v]
        lines += ["vn %.3f %.3f %.3f" % tuple(p) for p in n]
        lines += ["f %d//%d %d//%d %d//%d" % tuple(np.repeat(t + first, 2)) for t in g]
        first += len(v)
    (MODELS / f"{name}.obj").write_text("\n".join(lines) + "\n")
    print(f"  {name}: {first} corners")


bpy.ops.wm.read_factory_settings(use_empty=True)
WORK = {
    "boulder_a_look": lambda n: boulder(n, "boulder_a", 1, 700),
    "boulder_b_look": lambda n: boulder(n, "boulder_b", 2, 420),
    "boulder_c_look": lambda n: boulder(n, "boulder_c", 3, 620),
    "rock": lambda n: stone(n, 4, 620),
    "clod": lambda n: clods(n, 5),
    "hoodoo_a": lambda n: hoodoo(n, 11, 8.2, 2.75, 1.2, 1.95, 6500),
    "hoodoo_b": lambda n: hoodoo(n, 12, 4.6, 2.1, .85, 1.4, 4500, .72),
    "hoodoo_c": lambda n: hoodoo(n, 13, 1.7, 1.1, .55, .82, 1300, .8),
}
for name in sys.argv[1:] or WORK:
    WORK[name](name)
