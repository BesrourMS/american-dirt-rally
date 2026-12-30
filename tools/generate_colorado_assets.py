#!/usr/bin/env python3
"""Makes the models and textures of the Colorado region (needs numpy and Pillow). Nothing here is scanned or borrowed.

    python3 tools/generate_colorado_assets.py

What they follow: narrow Engelmann spruce and subalpine fir up to the treeline, quaking aspens in late September, willows
along the creeks, stunted trees at the treeline, layered volcanic rock stained red by iron, scree, snow left in the
shade, and the grey timber buildings of the old silver mines in the San Juan Mountains.
"""
import math

import numpy as np
from PIL import Image

from generate_placeholder_assets import MODELS, SUN, TEXTURES, Mesh, build_pine, coloured_box, fbm1, leaf_blob, ramp, save, tile_noise, trunk

MATERIAL = {"tree": ((1, 1, 1), 0, 1.0), "prop": ((1, 1, 1), 0, 1.0), "ridge": ((1, 1, 1), 0, 1.0)}


# ------------------------------------------------------------------- plants
def build_spruce_far():
    m, k = Mesh(), 5
    for t in range(3):
        f = t / 3
        y0, y1, rad = 1.0 + 9.6 * f, min(1.0 + 9.6 * f + 5.4, 12.2), 1.35 * (1 - f) ** 0.8 + 0.2
        for i in range(k):
            a, b = 2 * math.pi * i / k + t, 2 * math.pi * (i + 1) / k + t
            dark, lite = np.array((0.05, 0.085, 0.045)) * (1 + 0.4 * f), np.array((0.13, 0.19, 0.078)) * (1 + 0.3 * f)
            m.tri("tree", (math.cos(b) * rad, y0, math.sin(b) * rad), (math.cos(a) * rad, y0, math.sin(a) * rad), (0, y1, 0), (lite, lite, dark))
    m.write("spruce_far", MATERIAL, colours=True)


def build_aspen(name, seed, height, shade=(0.30, 0.24, 0.07), light=(0.78, 0.65, 0.24)):
    """White trunk with dark scars and a loose crown. The leaves are pale, so the stage can tint them green or gold."""
    rng, m = np.random.default_rng(seed), Mesh()
    white, scar = np.array((0.74, 0.73, 0.66)), np.array((0.16, 0.15, 0.13))
    sides, rows = 6, 9
    for r in range(rows):
        y0, y1 = -0.4 + (height * 0.78 + 0.4) * r / rows, -0.4 + (height * 0.78 + 0.4) * (r + 1) / rows
        w0, w1 = 0.15 * (1 - 0.6 * r / rows), 0.15 * (1 - 0.6 * (r + 1) / rows)
        for i in range(sides):
            a, b = 2 * math.pi * i / sides, 2 * math.pi * (i + 1) / sides
            c = scar if rng.random() < 0.13 else white * rng.uniform(0.84, 1.08)
            m.quad("tree", (math.cos(b) * w0, y0, math.sin(b) * w0), (math.cos(a) * w0, y0, math.sin(a) * w0),
                   (math.cos(a) * w1, y1, math.sin(a) * w1), (math.cos(b) * w1, y1, math.sin(b) * w1), np.clip(c, 0, 1))
    leaf_blob(m, rng, (0.0, height * 0.70, 0.0), np.array((0.13, 0.27, 0.13)) * height, 1, shade, light, 0.30)
    turn = rng.random() * 6.28
    for i in range(4):  # lumps that break up the outline
        way, up, big = turn + 2.4 * i, height * (0.50 + 0.105 * i), height * (0.105 - 0.012 * i) * rng.uniform(0.85, 1.15)
        leaf_blob(m, rng, (math.cos(way) * big * 0.95, up, math.sin(way) * big * 0.95), np.array((1.0, 0.95, 1.0)) * big, 1, shade, light, 0.34)
    m.write(name, MATERIAL, colours=True)


def build_aspen_far(name="aspen_far", shade=(0.30, 0.24, 0.07), light=(0.78, 0.65, 0.24)):
    rng, m = np.random.default_rng(6), Mesh()
    trunk(m, 3, 0.13, 0.08, 5.0, (0.74, 0.73, 0.66))
    leaf_blob(m, rng, (0.0, 5.6, 0.0), (1.35, 2.35, 1.3), 0, shade, light, 0.14)
    m.write(name, MATERIAL, colours=True)


def build_krummholz():
    """Spruce at the treeline, pressed flat by wind and snow."""
    rng, m = np.random.default_rng(17), Mesh()
    for centre, size in (((0.0, 0.35, 0.0), (1.25, 0.62, 0.8)), ((0.95, 0.28, 0.25), (0.9, 0.45, 0.62)), ((-0.35, 0.75, -0.1), (0.45, 0.75, 0.4))):
        leaf_blob(m, rng, centre, size, 1, (0.045, 0.075, 0.038), (0.15, 0.20, 0.08), 0.24)
    m.write("krummholz", MATERIAL, colours=True)


def build_snag():
    """A dead spruce, grey and bare."""
    rng, m = np.random.default_rng(19), Mesh()
    grey = np.array((0.42, 0.38, 0.33))
    m.beam("tree", (0, -0.4, 0), (0.12, 4.2, 0.05), 0.13)
    m.beam("tree", (0.12, 4.2, 0.05), (0.22, 8.4, 0.10), 0.075)
    for i in range(15):
        y, way = 1.8 + 0.42 * i, rng.random() * 6.28
        reach = (1.35 - 0.075 * i) * rng.uniform(0.5, 1.0)
        m.beam("tree", (0.1, y, 0.04), (0.1 + math.cos(way) * reach, y - 0.16 * reach, 0.04 + math.sin(way) * reach), 0.022)
    m.tris["tree"] = [(p, n, (grey * rng.uniform(0.8, 1.15),) * 3) for p, n, _ in m.tris["tree"]]
    m.write("snag", MATERIAL, colours=True)


# --------------------------------------------------------------- old mines
TIMBER, RUST, STONE = np.array((0.40, 0.33, 0.27)), np.array((0.42, 0.23, 0.13)), np.array((0.33, 0.29, 0.25))


def planks(m, rng, a, b, y0, y1, colour, width=0.36, missing=0.0):
    """Upright boards from a to b (x, z); each has its own shade, and some have fallen off."""
    a, b = np.array(a, float), np.array(b, float)
    count = max(int(np.linalg.norm(b - a) / width), 1)
    for i in range(count):
        p, q = a + (b - a) * i / count, a + (b - a) * (i + 1) / count
        if rng.random() < missing:
            continue
        top0, top1 = (y1(p), y1(q)) if callable(y1) else (y1, y1)
        c = np.clip(colour * rng.uniform(0.72, 1.14), 0, 1)
        quad = [(p[0], y0, p[1]), (q[0], y0, q[1]), (q[0], top1, q[1]), (p[0], top0, p[1])]
        m.quad("prop", *quad, c)
        m.quad("prop", *quad[::-1], c * 0.45)


def shed(m, rng, x0, x1, z0, z1, floor, front, back, missing=0.05, windows=()):
    """A building with a single sloping roof: `back` high at z0, `front` low at z1."""
    def top(p):
        return back + (front - back) * (p[1] - z0) / (z1 - z0)
    coloured_box(m, (x0 - 0.1, floor - 6.0, z0 - 0.1), (x1 + 0.1, floor + 0.15, z1 + 0.1), STONE)
    for k in range(12):  # cribbing of squared logs in front of the foundation
        y = floor - 0.5 * (k + 1)
        coloured_box(m, (x0 - 0.2, y, z1), (x1 + 0.2, y + 0.42, z1 + 0.28), TIMBER * 0.72, rng.uniform(0.75, 1.15))
    planks(m, rng, (x0, z1), (x1, z1), floor, front, TIMBER, missing=missing)
    planks(m, rng, (x1, z0), (x0, z0), floor, back, TIMBER, missing=missing)
    planks(m, rng, (x1, z1), (x1, z0), floor, top, TIMBER, missing=missing)
    planks(m, rng, (x0, z0), (x0, z1), floor, top, TIMBER, missing=missing)
    sheets = max(int((x1 - x0) / 0.9), 1)
    for i in range(sheets):
        xa, xb = x0 - 0.35 + (x1 - x0 + 0.7) * i / sheets, x0 - 0.35 + (x1 - x0 + 0.7) * (i + 1) / sheets
        lift, over = rng.uniform(0.05, 0.13), 0.5
        slope = (back - front) / (z1 - z0)
        q = [(xa, back + slope * over + lift, z0 - over), (xa, front - slope * over + lift, z1 + over),
             (xb, front - slope * over + lift, z1 + over), (xb, back + slope * over + lift, z0 - over)]
        c = np.clip(RUST * rng.uniform(0.72, 1.3), 0, 1)
        m.quad("prop", *q, c)
        m.quad("prop", *q[::-1], c * 0.4)
    for x, y in windows:
        coloured_box(m, (x - 0.55, y, z1 - 0.02), (x + 0.55, y + 1.1, z1 + 0.05), (0.07, 0.06, 0.05))


def build_mill():
    """Ore mill in steps down a slope, high side towards -Z."""
    rng, m = np.random.default_rng(31), Mesh()
    shed(m, rng, -4.0, 4.0, -9.0, -3.5, 7.6, 11.2, 13.6, 0.05, ((-2.2, 9.0), (2.0, 9.0)))
    shed(m, rng, -5.5, 5.0, -3.5, 2.5, 3.8, 6.9, 9.6, 0.07, ((-3.6, 5.1), (0.0, 5.1), (3.2, 5.1)))
    shed(m, rng, -7.0, 6.0, 2.5, 9.0, 0.0, 3.0, 5.9, 0.04, ((-5.0, 1.1), (-1.6, 1.1), (4.2, 1.1)))
    coloured_box(m, (1.0, 0.0, 8.99), (2.7, 2.4, 9.06), (0.05, 0.045, 0.04))  # the way in
    for x in (6.6, 8.2):  # ore chute on trestles
        for z, y in ((-6.0, 9.4), (-1.0, 6.4), (4.0, 3.4)):
            m.beam("prop", (x, -5.0, z), (x, y, z), 0.11)
    before = len(m.tris["prop"])
    m.beam("prop", (7.4, 10.6, -8.0), (7.4, 2.0, 6.4), 0.55)
    m.tris["prop"] = [(p, n, c if i < 0 or not np.allclose(c[0], 1) else (TIMBER * 0.9,) * 3) for i, (p, n, c) in enumerate(m.tris["prop"])]
    assert before
    m.write("mine_mill", MATERIAL, colours=True)


def build_headframe():
    """Timber tower over a mine shaft, with its winding wheel."""
    m = Mesh()
    for x, z in ((-1.5, -1.5), (1.5, -1.5), (1.5, 1.5), (-1.5, 1.5)):
        m.beam("prop", (x, -2.0, z), (x * 0.55, 9.2, z * 0.55), 0.16)
    for x in (-0.9, 0.9):
        m.beam("prop", (x, -2.0, 6.6), (x, 8.6, 0.7), 0.15)
    for y in (0.6, 3.4, 6.2, 8.9):
        r = 1.5 * (1 - 0.045 * (y + 2))
        for a, b in (((-r, -r), (r, -r)), ((r, -r), (r, r)), ((r, r), (-r, r)), ((-r, r), (-r, -r))):
            m.beam("prop", (a[0], y, a[1]), (b[0], y, b[1]), 0.10)
    for y0, y1 in ((0.6, 3.4), (3.4, 6.2), (6.2, 8.9)):
        r0, r1 = 1.5 * (1 - 0.045 * (y0 + 2)), 1.5 * (1 - 0.045 * (y1 + 2))
        for s in (-1, 1):
            m.beam("prop", (-r0, y0, s * r0), (r1, y1, s * r1), 0.06)
            m.beam("prop", (s * r0, y0, r0), (s * r1, y1, -r1), 0.06)
    m.tris["prop"] = [(p, n, (TIMBER * (0.85 + 0.25 * ((i // 12) % 3) / 2),) * 3) for i, (p, n, _) in enumerate(m.tris["prop"])]
    k, r = 14, 1.05
    before = len(m.tris["prop"])
    rim = [np.array((0.0, 9.9 + math.sin(2 * math.pi * i / k) * r, 0.2 + math.cos(2 * math.pi * i / k) * r)) for i in range(k)]
    for i in range(k):
        m.beam("prop", rim[i], rim[(i + 1) % k], 0.07)
        if i % 2 == 0:
            m.beam("prop", (0.0, 9.9, 0.2), rim[i], 0.035)
    m.tris["prop"][before:] = [(p, n, (RUST,) * 3) for p, n, _ in m.tris["prop"][before:]]
    m.write("mine_headframe", MATERIAL, colours=True)


def build_cabin():
    """Log cabin with a sheet-metal roof, door towards +Z."""
    rng, m = np.random.default_rng(33), Mesh()
    log = np.array((0.36, 0.27, 0.19))
    coloured_box(m, (-2.7, -3.0, -2.1), (2.7, 0.12, 2.1), STONE)
    for i in range(9):
        y = 0.12 + 0.26 * i
        for z in (-1.95, 1.95):
            coloured_box(m, (-2.75, y, z - 0.12), (2.75, y + 0.235, z + 0.12), log, rng.uniform(0.82, 1.15))
        for x in (-2.45, 2.45):
            coloured_box(m, (x - 0.12, y + 0.12, -2.2), (x + 0.12, y + 0.355, 2.2), log, rng.uniform(0.82, 1.15))
    eave, ridge = 2.45, 4.0
    for s in (-1, 1):
        for i in range(7):
            xa, xb = -3.1 + 6.2 * i / 7, -3.1 + 6.2 * (i + 1) / 7
            q = [(xa, ridge, 0.0), (xa, eave - 0.25, s * 2.6), (xb, eave - 0.25, s * 2.6), (xb, ridge, 0.0)]
            c = np.clip(RUST * rng.uniform(0.8, 1.25), 0, 1)
            m.quad("prop", *(q if s > 0 else q[::-1]), c)
            m.quad("prop", *(q[::-1] if s > 0 else q), c * 0.4)
    for x, flip in ((-2.5, True), (2.5, False)):  # gables
        q = [(x, eave, 2.05), (x, eave, -2.05), (x, ridge - 0.05, 0.0)]
        m.tri("prop", *(q[::-1] if flip else q), log * 0.9)
    coloured_box(m, (-0.5, 0.12, 2.06), (0.5, 2.1, 2.10), (0.22, 0.17, 0.12))
    for x in (-1.6, 1.6):
        coloured_box(m, (x - 0.38, 1.0, 2.06), (x + 0.38, 1.7, 2.10), (0.07, 0.07, 0.075))
    coloured_box(m, (1.4, 2.9, -1.1), (1.9, 4.7, -0.6), STONE, 0.9)
    m.write("cabin", MATERIAL, colours=True)


# ------------------------------------------------------------- backdrop, sky
def build_mountains():
    """Three rings of peaks around the stage: forested foothills, then rock and scree, then high snowy summits."""
    rng, m, n = np.random.default_rng(41), Mesh(), 260
    ang = 2 * math.pi * np.arange(n) / n
    forest, scree, rock = np.array((0.215, 0.27, 0.185)), np.array((0.47, 0.41, 0.35)), np.array((0.42, 0.385, 0.365))
    red, snow, haze = np.array((0.56, 0.33, 0.23)), np.array((0.90, 0.92, 0.95)), np.array((0.60, 0.70, 0.82))
    for radius, height, base, far, treeline in ((720, 205, 9, 0.10, 0.62), (980, 335, 8, 0.20, 0.36), (1330, 440, 7, 0.34, 0.18)):
        # Ridged: pointed summits, long shoulders, and round saddles between them.
        sharp = np.clip(1 - np.abs(1.35 * fbm1(rng, n, 2, base)), 0, 1)
        ridge = height * np.clip(0.42 + 0.50 * sharp ** 1.3 + 0.13 * fbm1(rng, n, 4, base * 4), 0.35, 1.05)
        stain, spur = fbm1(rng, n, 3, 6), fbm1(rng, n, 4, base * 4)
        levels = (0.0, 0.16, 0.34, 0.52, 0.70, 0.86, 1.0)
        rows = []
        for f in levels:
            wave = spur * (1 - f) * radius * 0.045
            r = radius * (0.80 + 0.20 * f ** 0.8) + wave + rng.uniform(-6, 6, n) * (f < 1)
            h = -14 + (ridge + 14) * f + rng.uniform(-0.03, 0.03, n) * height * (0 < f < 1)
            rows.append(np.stack([np.cos(ang) * r, h, np.sin(ang) * r], -1))
        for k in range(len(rows) - 1):
            for i in range(n):
                j = (i + 1) % n
                quad = (rows[k][i], rows[k][j], rows[k + 1][j], rows[k + 1][i])
                for tri in ((0, 1, 2), (0, 2, 3)):
                    p = [quad[t] for t in tri]
                    normal = np.cross(p[1] - p[0], p[2] - p[0])
                    normal = normal / np.linalg.norm(normal)
                    lit = float(np.dot(normal, SUN))
                    up = sum(q[1] for q in p) / 3 / height
                    c = rock * (0.93 + 0.14 * math.sin(up * 34 + 2.5 * stain[i]))  # beds of lava and ash
                    c = c * 0.45 + red * 0.55 if stain[i] > 0.42 and up > treeline * 0.8 else c
                    c = scree if treeline < up < treeline + 0.16 and rng.random() < 0.6 else c
                    c = forest if up < treeline + rng.uniform(-0.08, 0.05) else c
                    if up > 0.46 and lit < 0.50 + 0.9 * (up - 0.5) and rng.random() < 0.78 and far > 0.2:
                        c = snow
                    c = c * (0.60 + 0.62 * max(lit, 0.0))
                    c = c * (1 - far) + haze * far
                    m.tri("ridge", *p, np.clip(c, 0, 1))
    m.write("mountains_colorado", MATERIAL, colours=True)


def build_sky():
    """Thin, clear mountain air: deep blue overhead, white cumulus, little haze."""
    rng, h, w = np.random.default_rng(43), 1024, 2048
    v = np.linspace(1, -1, h)[:, None] * np.ones((1, w))
    sky = ramp(np.clip(v, 0, 1) ** 0.62, [(0, (0.80, 0.86, 0.91)), (0.14, (0.62, 0.77, 0.90)), (0.42, (0.29, 0.53, 0.83)), (1, (0.07, 0.24, 0.58))])
    elev = np.maximum(v, 0.02) * math.pi / 2
    az = np.linspace(0, 2 * math.pi, w, endpoint=False)[None, :]
    dist = 1 / np.tan(elev) + 0.6
    px, py = np.cos(az) * dist, np.sin(az) * dist
    big, fine = tile_noise(rng, 1024, 1.9, 4), tile_noise(rng, 1024, 1.25, 7)

    def look(tex, scale):
        x, y = px * scale, py * scale
        i, j = np.floor(x).astype(int), np.floor(y).astype(int)
        u, w_ = x - i, y - j
        return ((tex[j % 1024, i % 1024] * (1 - u) + tex[j % 1024, (i + 1) % 1024] * u) * (1 - w_)
                + (tex[(j + 1) % 1024, i % 1024] * (1 - u) + tex[(j + 1) % 1024, (i + 1) % 1024] * u) * w_)
    density = 0.74 * look(big, 120) + 0.26 * look(fine, 260)
    cover = np.clip((density - 0.585) / 0.13, 0, 1) * np.clip((v - 0.06) / 0.10, 0, 1) * 0.96
    shade = np.clip((density - 0.62) / 0.28, 0, 1)[..., None]
    cloud = np.array((1.0, 0.99, 0.97)) * (1 - shade) + np.array((0.78, 0.81, 0.87)) * shade
    sky = sky * (1 - cover[..., None]) + cloud * cover[..., None]
    sky[v[:, 0] < 0] = (0.42, 0.46, 0.40)
    im = Image.fromarray((np.clip(sky, 0, 1) * 255).astype(np.uint8)).resize((2048, 1024), Image.BICUBIC)
    im.save(TEXTURES / "sky_colorado.png")
    print("sky_colorado", im.size)


if __name__ == "__main__":
    build_pine("spruce_a", 51, 12.5, 9, 1.25)
    build_pine("spruce_b", 52, 9.0, 7, 1.10)
    build_spruce_far()
    build_aspen("aspen_a", 53, 8.0)
    build_aspen("aspen_b", 54, 6.4)
    build_aspen_far()
    build_krummholz()
    build_snag()
    build_mill()
    build_headframe()
    build_cabin()
    build_mountains()
    build_sky()
