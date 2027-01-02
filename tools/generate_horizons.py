#!/usr/bin/env python3
"""Makes the land beyond the borders of the stages: mountains, foothills, mesas and a desert sea.

    python3 tools/generate_horizons.py [hollow|colorado|wyoming|california|florida|dawn|sunset ...]      (needs numpy, scipy, numba, pillow)

Each is a real height field of 6.4 x 6.4 km around the stage. It starts at the heights the stage has along its border
(tools/borders, written by the game), rises into the shapes this kind of country has, and is then worn down by rain: half a
million drops run over it and carry soil from the slopes into the valleys. Out of it come

    assets/models/horizon_<name>.obj         the land, fine near the border and coarse far away
    assets/models/horizon_<name>_trees.obj   the forest on it: cards with pictures of whole trees, which face the stage
    assets/sky/<name>_land.webp              red, green = the way the land faces; blue = sunlight that reaches it, with the
                                             shadows of the mountains; alpha = forest
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from numba import njit, prange
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates, zoom

ROOT = Path(__file__).resolve().parent.parent
MODELS, SKY = ROOT / "assets" / "models", ROOT / "assets" / "sky"
L = 6400.0  # Metres from side to side.
N, FINE = 1024, 2048  # Points across, for the rain and for the pictures.


def fbm(rng, power, low, high=N / 2, n=N):
    """Clouds: `low` and `high` = waves over the whole map. Mean 0, spread 1."""
    fy, fx = np.fft.fftfreq(n, 1 / n)[:, None], np.fft.rfftfreq(n, 1 / n)[None]
    f = np.hypot(fx, fy)
    f[0, 0] = 1
    wave = np.fft.rfft2(rng.normal(size=(n, n))) * f ** -power * (f >= low) * np.exp(-(f / high) ** 4)
    y = np.fft.irfft2(wave, s=(n, n))
    return y / y.std()


def ridges(rng, low, octaves=6, gain=.52, sharp=1.0):
    """Mountains: ridges that branch, 0 to about 1."""
    total, k, weight = np.zeros((N, N)), 1.0, np.ones((N, N))
    for o in range(octaves):
        n = fbm(rng, .4, low * 2 ** o, low * 2 ** o * 1.6)
        y = 1.06 - np.sqrt(n * n + (.10 if o < 2 else .02)) * .62  # Crests are worn round, not as sharp as knives.
        y = np.clip(y, 0, 1) ** (1.6 * sharp)
        total += y * k * weight
        weight = np.clip(y * 1.4, .1, 1)
        k *= gain
    return total / 1.75


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


@njit(cache=True)
def rain(h, drops, seed, cell, hold=.05, cap=5.0, erode=.32, settle=.28, dry=.018, reach=2):
    """Drops run downhill, pick up soil where they are fast and drop it where they slow down."""
    np.random.seed(seed)
    n = h.shape[0]
    for _ in range(drops):
        x, y = np.random.uniform(3, n - 5), np.random.uniform(3, n - 5)
        dx = dy = 0.0
        speed, water, load = 1.0, 1.0, 0.0
        for _ in range(90):
            i, j = int(y), int(x)
            u, v = x - j, y - i
            a, b, c, d = h[i, j], h[i, j + 1], h[i + 1, j], h[i + 1, j + 1]
            gx = (b - a) * (1 - v) + (d - c) * v
            gy = (c - a) * (1 - u) + (d - b) * u
            here = a * (1 - u) * (1 - v) + b * u * (1 - v) + c * (1 - u) * v + d * u * v
            dx, dy = dx * hold - gx * (1 - hold), dy * hold - gy * (1 - hold)
            m = np.hypot(dx, dy)
            if m < 1e-7:
                break
            dx, dy = dx / m, dy / m
            nx, ny = x + dx, y + dy
            if nx < 3 or ny < 3 or nx > n - 5 or ny > n - 5:
                break
            p, q = int(ny), int(nx)
            s, t = nx - q, ny - p
            there = h[p, q] * (1 - s) * (1 - t) + h[p, q + 1] * s * (1 - t) + h[p + 1, q] * (1 - s) * t + h[p + 1, q + 1] * s * t
            fall = there - here
            full = max(-fall / cell, .008) * speed * water * cap
            if load > full or fall > 0:
                put = min(fall, load) if fall > 0 else (load - full) * settle
                load -= put
                h[i, j] += put * (1 - u) * (1 - v)
                h[i, j + 1] += put * u * (1 - v)
                h[i + 1, j] += put * (1 - u) * v
                h[i + 1, j + 1] += put * u * v
            else:
                take = min((full - load) * erode, -fall)
                total = 0.0
                for e in range(-reach, reach + 1):
                    for f in range(-reach, reach + 1):
                        total += max(reach - np.hypot(e, f), 0)
                for e in range(-reach, reach + 1):
                    for f in range(-reach, reach + 1):
                        w = max(reach - np.hypot(e, f), 0) / total
                        h[min(max(i + e, 0), n - 1), min(max(j + f, 0), n - 1)] -= take * w
                load += take
            speed = np.sqrt(max(speed * speed - fall * .4, .01))
            water *= 1 - dry
            x, y = nx, ny


@njit(cache=True, parallel=True)
def sunlight(h, cell, sx, sy, sz):
    """How much of the sun each place sees: 0 in the shadow of a mountain, with a soft edge. (sx, sy, sz) = towards the sun."""
    n = h.shape[0]
    out = np.ones((n, n))
    flat = np.hypot(sx, sz)
    dx, dz, rise = sx / flat, sz / flat, sy / flat * cell
    top = h.max()
    for i in prange(n):
        for j in range(n):
            y, best, k = h[i, j], 1.0, 2.0
            while True:
                a, b = i + dz * k, j + dx * k
                ray = y + rise * k
                if a < 0 or b < 0 or a > n - 2 or b > n - 2 or ray > top:
                    break
                p, q = int(a), int(b)
                s, t = b - q, a - p
                there = h[p, q] * (1 - s) * (1 - t) + h[p, q + 1] * s * (1 - t) + h[p + 1, q] * (1 - s) * t + h[p + 1, q + 1] * s * t
                clear = (ray - there) / (k * cell) * 26 + .5
                if clear < best:
                    best = clear
                    if best <= 0:
                        best = 0.0
                        break
                k += 1.0 + k * .012
            out[i, j] = best
    return out


class Land:
    def __init__(self, stage, seed):
        self.rng = np.random.default_rng(seed)
        edge = json.loads((ROOT / "tools" / "borders" / f"{stage}.json").read_text())
        self.hx, self.hz = edge["size"][0] / 2, edge["size"][1] / 2
        axis = (np.arange(N) + .5) / N * L - L / 2
        self.x, self.z = np.meshgrid(axis, axis)
        self.d, self.border = self.from_border(edge, self.x, self.z)
        self.edge = edge
        self.angle = np.degrees(np.arctan2(self.z, self.x))  # 0 = east, 90 = south, 180 = west, -90 = north
        self.cell = L / N

    def from_border(self, edge, x, z):
        """How far outside the stage a place is, and the height of the border next to it."""
        cx, cz = np.clip(x, -self.hx, self.hx), np.clip(z, -self.hz, self.hz)
        d = np.hypot(x - cx, z - cz)
        inside = np.minimum(self.hx - np.abs(x), self.hz - np.abs(z))
        d = np.where(inside > 0, -inside, d)
        along = lambda values, p, half: np.interp(p, np.linspace(-half, half, len(values)), values)
        hx = along(edge["n"], cx, self.hx), along(edge["s"], cx, self.hx)
        hz = along(edge["w"], cz, self.hz), along(edge["e"], cz, self.hz)
        by_z = np.where(z < 0, hx[0], hx[1])
        by_x = np.where(x < 0, hz[0], hz[1])
        px, pz = np.maximum(np.abs(x) - self.hx, 0), np.maximum(np.abs(z) - self.hz, 0)
        t = px / np.maximum(px + pz, 1e-6)
        t = np.where(inside > 0, (self.hx - np.abs(x) < self.hz - np.abs(z)) * 1.0, t)
        return d, by_z * (1 - t) + by_x * t

    def sector(self, middle, half, soft):
        away = np.abs((self.angle - middle + 180) % 360 - 180)
        return step(0, 1, (half - away) / soft)


# ------------------------------------------------------------------ the four countries
def hollow(s):
    """Old, round, wooded hills with a few meadows."""
    big = np.clip(.55 + .28 * fbm(s.rng, 1.9, 5, 40), 0, 1.4)
    far = step(60, 950, s.d)
    h = s.border + 0 * s.d
    land = 14 + far * 175 * big + 10 * fbm(s.rng, 1.8, 14) * step(30, 200, s.d) + 85 * step(1300, 2400, s.d) * big
    h = h * (1 - step(0, 170, s.d)) + land * step(0, 170, s.d)
    meadow = fbm(s.rng, 1.7, 9, 200)
    return h, 130000, lambda y, slope: (step(.55, .20, slope * .2) * step(-1.55, -1.25, -meadow + .9 * step(130, 40, s.d)) * step(2, 24, s.d))


def colorado(s):
    """High, young mountains round a valley: forest up to the treeline, then scree and rock, then snow."""
    peaks = ridges(s.rng, 4.6, gain=.44)
    far = step(30, 1050, s.d)
    land = 6 + 430 * far * (.12 + 1.0 * peaks) + 120 * step(1300, 2600, s.d) * peaks
    h = s.border * (1 - step(0, 150, s.d)) + land * step(0, 150, s.d)
    patch, line = fbm(s.rng, 1.5, 12, 300), 118 + 17 * fbm(s.rng, 1.6, 10, 200)
    return h, 520000, lambda y, slope: step(line + 9, line - 9, y) * step(1.05, .72, slope) * step(-1.5, -1.0, patch) * step(2, 18, s.d)


def wyoming(s):
    """Granite in the west. Everywhere else sagebrush benches, mesas, buttes, and blue ranges at the edge of the sky."""
    west = s.sector(180, 92, 44)
    peaks = ridges(s.rng, 5, gain=.45, sharp=1.1)
    rolling = 34 + 15 * fbm(s.rng, 1.9, 9, 60) + 5 * fbm(s.rng, 1.6, 30)
    steps = 1.7 + 1.25 * fbm(s.rng, 2.0, 5, 40) + .10 * fbm(s.rng, 1.4, 40)
    mesa = 26 * (np.floor(steps) + step(0, .20, steps - np.floor(steps)) - .1 * (steps - np.floor(steps)))
    mesa = np.clip(mesa, 0, 80) * step(330, 620, s.d)
    for a, r, wide, high in ((38, 1180, 95, 74), (54, 1330, 70, 66), (65, 1500, 90, 80)):
        x, z = math.cos(math.radians(a)) * r, math.sin(math.radians(a)) * r
        q = np.hypot(s.x - x, s.z - z) * (1 + .10 * fbm(s.rng, 1.6, 20))
        butte = high * step(wide, wide * .80, q) + 40 * step(wide * 2.6, wide * .85, q) if a != 65 else 105 * np.clip(1 - q / (wide * 2.2), 0, 1) ** 1.3
        mesa = np.maximum(mesa, butte)
    plain = rolling + mesa + 210 * step(1900, 2700, s.d) * np.clip(.3 + .9 * ridges(s.rng, 9, 4), 0, 1.2)
    range_ = 60 + 500 * step(180, 1150, s.d) * (.10 + .95 * peaks)
    land = plain * (1 - west) + range_ * west
    h = s.border * (1 - step(0, 190, s.d)) + land * step(0, 190, s.d)
    patch, line = fbm(s.rng, 1.5, 12, 300), 175 + 20 * fbm(s.rng, 1.6, 10, 200)
    return h, 330000, lambda y, slope: west * step(line + 10, line - 10, y) * step(62, 84, y + 9 * patch) * step(1.0, .70, slope) * step(-.9, -.5, patch) * step(4, 40, s.d)


def california(s):
    """Bare mountains with fans of gravel at their feet: high in the north and west, low in the south. In the east, clay hills and
    the Salton Sea, and a range beyond it."""
    north, west, south = s.sector(-76, 74, 36), s.sector(196, 52, 30), s.sector(118, 46, 28)
    any_ = np.maximum(north, np.maximum(west, south))
    peaks = ridges(s.rng, 5.5, gain=.46, sharp=1.05)
    tall = 430 * north + 320 * west * (1 - north) + 170 * south * (1 - np.maximum(north, west))
    rise = step(330, 1300, s.d)
    fan = 74 * any_ * step(30, 700, s.d) ** 1.4
    land = fan - 5 + tall * rise * (.06 + 1.0 * peaks)
    clay = 34 * (1 - any_) * step(20, 120, s.d) * step(520, 260, s.d) * (.55 + .30 * fbm(s.rng, 1.4, 40))
    land = land + clay - 9 * (1 - any_) * step(850, 1150, s.x + 140 * fbm(s.rng, 1.8, 6, 60)) + 4 * step(1150, 850, s.x)
    land = np.where(any_ < .5, land + 190 * step(2050, 2700, s.d) * np.clip(.2 + ridges(s.rng, 10, 4), 0, 1.2), land)
    h = s.border * (1 - step(0, 150, s.d)) + land * step(0, 150, s.d)
    return h, 480000, lambda y, slope: 0 * y


WORK = {  # stage, seed, towards the sun, trees: (material, [(model, height, share)], spacing)
    "hollow": (hollow, "RallyStage01", 11, "RallyStage01", ("pine", ["pine_far"], 1.15, 11.5)),
    "colorado": (colorado, "LostLodePass", 12, "LostLodePass", ("spruce", ["spruce_far"], 1.05, 9.0)),
    "wyoming": (wyoming, "SagehenRim", 13, "SagehenRim", ("spruce", ["spruce_far"], .95, 9.5)),
    "california": (california, "BorrascaWash", 14, "BorrascaWash", None),
}


RELIT = {  # For the intro: the same land in the light of another sun. Name of the picture: the land, and towards the sun as in generate_skies.py.
    "dawn": ("colorado", (.88, .17, -.44)),
    "sunset": ("california", (.88, .085, .47)),
}


def sun_of(scene):
    text = (ROOT / "scenes" / "tracks" / f"{scene}.tscn").read_text()
    row = text[text.index('[node name="Sun"'):].split("Transform3D(")[1].split(")")[0]
    m = [float(q) for q in row.split(",")]
    return np.array((m[2], m[5], m[8]))  # The sun shines along -Z of its node.


def make(name):
    """Makes one of the lands, or for the names in RELIT only its picture."""
    picture, sun = name, None
    if name in RELIT:
        name, sun = RELIT[name]
    shape, border, seed, scene, trees = WORK[name]
    sun = sun_of(scene) if sun is None else np.array(sun) / np.linalg.norm(sun)
    s = Land(border, seed)
    h, drops, forest_at = shape(s)
    keep = step(20, 140, s.d)
    worn = h.copy()
    rain(worn, drops, seed, s.cell)
    h = h * (1 - keep) + gaussian_filter(worn, 1.1) * keep
    slope = np.hypot(*np.gradient(h, s.cell))
    forest = np.clip(forest_at(h, slope), 0, 1)
    fine = zoom(h, FINE / N, order=3, mode="nearest", grid_mode=True)
    axis = (np.arange(FINE) + .5) / FINE * L - L / 2
    x, z = np.meshgrid(axis, axis)
    d, _ = s.from_border(s.edge, x, z)
    rough = np.random.default_rng(seed + 50)
    steep = step(.30, .85, zoom(slope, FINE / N, order=1, mode="nearest", grid_mode=True))
    fine += step(20, 160, d) * (fbm(rough, 1.35, 60, FINE / 2, FINE) * (.8 + 5.5 * steep))
    canopy = zoom(forest, FINE / N, order=1, mode="nearest", grid_mode=True)
    look = fine + canopy * step(250, 600, d) * 3.2 * fbm(rough, .35, 230, FINE / 2, FINE)  # Far away the crowns are only a rough surface.
    gz, gx = np.gradient(look, L / FINE)
    n = np.stack((-gx, np.ones_like(gx), -gz), -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    lit = np.clip(sunlight(fine, L / FINE, *sun), 0, 1)
    byte = lambda y: (np.clip(y, 0, 1) * 255 + .5).astype(np.uint8)
    Image.fromarray(np.dstack((byte(n[..., 0] * .5 + .5), byte(n[..., 2] * .5 + .5), byte(lit), byte(canopy))), "RGBA").save(SKY / f"{picture}_land.webp", quality=93, alpha_quality=85, method=6, exact=True)
    if picture != name:
        return
    write_land(name, s, fine)
    if trees:
        write_trees(name, s, fine, forest, trees, seed)


def height_at(h, x, z):
    k = len(h) / L
    return map_coordinates(h, ((np.asarray(z) + L / 2) * k - .5, (np.asarray(x) + L / 2) * k - .5), order=1, mode="nearest")


def write_land(name, s, h):
    """Rings around the stage: close together at its border, then wider and wider."""
    around = 2 * (int(4 * s.hx / 11) + int(4 * s.hz / 11))
    t = np.arange(around) / around * (4 * s.hx + 4 * s.hz)
    cx = np.select([t < 2 * s.hx, t < 2 * s.hx + 2 * s.hz, t < 4 * s.hx + 2 * s.hz], [-s.hx + t, s.hx, s.hx - (t - 2 * s.hx - 2 * s.hz)], -s.hx)
    cz = np.select([t < 2 * s.hx, t < 2 * s.hx + 2 * s.hz, t < 4 * s.hx + 2 * s.hz], [-s.hz, -s.hz + (t - 2 * s.hx), s.hz], s.hz - (t - 4 * s.hx - 2 * s.hz))
    far = np.hypot(cx, cz)
    out, reach, wide = [-7.0, 0.5], .5, 6.0
    while reach < 2500:
        reach += wide
        wide = min(wide * 1.055, 60)
        out.append(reach)
    out = np.array(out)[:, None]
    x, z = cx * (1 + out / far), cz * (1 + out / far)
    x, z = np.clip(x, -L / 2 + 8, L / 2 - 8), np.clip(z, -L / 2 + 8, L / 2 - 8)
    y = height_at(h, x, z)
    _, edge = s.from_border(s.edge, x, z)
    y[0], y[1] = edge[0] - 2.2, edge[1] - .25  # Tucked in below the stage's own land.
    rows, k = out.shape[0], around
    lines = ["# American Dirt Rally, made by tools/generate_horizons.py"]
    lines += ["v %.2f %.2f %.2f" % p for p in zip(x.ravel(), y.ravel(), z.ravel())]
    i, j = np.meshgrid(np.arange(rows - 1), np.arange(k), indexing="ij")
    a, b = i * k + j + 1, i * k + (j + 1) % k + 1
    c, d = a + k, b + k
    faces = np.stack((np.stack((a, b, d), -1), np.stack((a, d, c), -1)), 2).reshape(-1, 3)
    lines += ["f %d %d %d" % tuple(q) for q in faces]
    (MODELS / f"horizon_{name}.obj").write_text("\n".join(lines) + "\n")
    print(f"  {name}: {len(faces)} triangles, {y.min():.0f} to {y.max():.0f} m")


def write_trees(name, s, h, forest, trees, seed):
    material, models, scale, spacing = trees
    rng = np.random.default_rng(seed + 9)
    cards = []
    for model in models:
        rows = [q.split() for q in (MODELS / f"{model}.obj").read_text().split("\n")]
        cards.append((np.array([[float(x) for x in q[1:4]] for q in rows if q[:1] == ["v"]]), np.array([[float(x) for x in q[1:3]] for q in rows if q[:1] == ["vt"]])))
    text = (ROOT / "assets" / "materials" / "plants" / f"{material}.tres").read_text()
    view = float(text.split("shader_parameter/view_width = ")[1].split("\n")[0])
    spots = []
    for low, high, gap in ((10, 210, spacing), (210, 480, spacing * 1.35), (480, 800, spacing * 1.8)):
        reach = int((s.hx + high) / gap) + 1, int((s.hz + high) / gap) + 1
        gx, gz = np.meshgrid(np.arange(-reach[0], reach[0] + 1), np.arange(-reach[1], reach[1] + 1))
        x = (gx.ravel() + rng.uniform(-.48, .48, gx.size)) * gap
        z = (gz.ravel() + rng.uniform(-.48, .48, gz.size)) * gap
        d, _ = s.from_border(s.edge, x, z)
        f = map_coordinates(forest, ((z + L / 2) / L * N - .5, (x + L / 2) / L * N - .5), order=1)
        keep = (d > low) & (d <= high) & (rng.random(x.size) < f * .93)
        spots.append(np.stack((x[keep], z[keep], d[keep]), -1))
    spots = np.concatenate(spots)
    y = height_at(h, spots[:, 0], spots[:, 1])
    v, t, c, f = [], [], [], []
    for (x, z, d), ground in zip(spots, y):
        corners, uv = cards[rng.integers(len(cards))]
        size = scale * rng.uniform(.62, 1.30) * (1 + .20 * step(300, 700, d))
        a = math.atan2(-x, -z) + rng.normal(0, .25)
        shift = view if rng.random() < .5 else 0
        mirror = rng.choice((-1, 1))
        tone = rng.uniform(.78, 1.12) * np.array((1 + rng.normal(0, .05), 1, 1 + rng.normal(0, .05)))
        for turn in ((0, 1.57) if d < 230 else (0,)):
            first = len(v)
            for p, q in zip(corners, uv):
                v.append((x + math.cos(a + turn) * p[0] * size * mirror, ground + p[1] * size, z - math.sin(a + turn) * p[0] * size * mirror))
                t.append((q[0] + shift, q[1]))
                c.append(tone)
            f += [(first + 1, first + 3, first + 2), (first + 1, first + 4, first + 3)]
    write_cards(f"horizon_{name}_trees", v, t, c, f)


def florida():
    """No hill anywhere: cypress heads, pine islands and hammocks stand on the flat prairie, one behind the other."""
    rng = np.random.default_rng(230)
    hx, hz, ground = 512, 352, 1.9
    kinds = {"cypress": ("cypress_far", "swamp_tree", 7.0, 1.0), "pines": ("slash_pine_far", "pine", 9.0, .92), "palms": ("cabbage_palm_far", "palm", 6.0, 1.0)}
    spots = {k: [] for k in kinds}
    for _ in range(330):
        r, a = 560 + 1700 * rng.random() ** .8, rng.uniform(0, 2 * math.pi)
        cx, cz = math.cos(a) * r, math.sin(a) * r
        wide = rng.uniform(26, 95) * (1 + r / 2600)
        if max(abs(cx) - hx, abs(cz) - hz) < wide * .75 + 12:
            continue
        kind = rng.choice(list(kinds), p=(.52, .30, .18))
        gap = kinds[kind][2] * (1 + max(r - 900, 0) / 1400)
        for _ in range(int(math.pi * wide ** 2 / gap ** 2 * .75)):
            q, b = wide * math.sqrt(rng.random()), rng.uniform(0, 2 * math.pi)
            # A cypress head is a dome: the oldest trees stand in its middle, in the deepest water.
            size = (1.12 - .62 * (q / wide) ** 1.7) if kind == "cypress" else rng.uniform(.85, 1.05)
            spots[kind].append((cx + math.cos(b) * q, cz + math.sin(b) * q * .8, size * rng.uniform(.85, 1.12)))
    for kind, (model, material, _, scale) in kinds.items():
        rows = [q.split() for q in (MODELS / f"{model}.obj").read_text().split("\n")]
        card = np.array([[float(x) for x in q[1:4]] for q in rows if q[:1] == ["v"]]), np.array([[float(x) for x in q[1:3]] for q in rows if q[:1] == ["vt"]])
        view = float((ROOT / "assets/materials/plants" / f"{material}.tres").read_text().split("shader_parameter/view_width = ")[1].split("\n")[0])
        v, t, c, f = [], [], [], []
        for x, z, size in spots[kind]:
            a = math.atan2(-x, -z) + rng.normal(0, .2)
            mirror, shift, first = rng.choice((-1, 1)), view if rng.random() < .5 else 0, len(v)
            tone = rng.uniform(.80, 1.12) * np.ones(3)
            for p, q in zip(*card):
                v.append((x + math.cos(a) * p[0] * size * scale * mirror, ground + p[1] * size * scale, z - math.sin(a) * p[0] * size * scale * mirror))
                t.append((q[0] + shift, q[1]))
                c.append(tone)
            f += [(first + 1, first + 3, first + 2), (first + 1, first + 4, first + 3)]
        write_cards(f"horizon_florida_{kind}", v, t, c, f)


def write_cards(name, v, t, c, f):
    lines = ["# American Dirt Rally, made by tools/generate_horizons.py"]
    lines += ["v %.1f %.1f %.1f %.2f %.2f %.2f" % (*p, *np.clip(q, 0, 1.3) / 1.3) for p, q in zip(v, c)]
    lines += ["vt %.4f %.4f" % p for p in t]
    lines += ["f %d/%d %d/%d %d/%d" % tuple(np.repeat(p, 2)) for p in f]
    (MODELS / f"{name}.obj").write_text("\n".join(lines) + "\n")
    print(f"  {name}: {len(f)} triangles")


for name in sys.argv[1:] or [*WORK, "florida", *RELIT]:
    florida() if name == "florida" else make(name)
