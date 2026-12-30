#!/usr/bin/env python3
"""Makes the models and textures of the Wyoming region (needs numpy and Pillow). Nothing here is scanned or borrowed.

    python3 tools/generate_wyoming_assets.py

What they follow: the foot of the Wind River Range in June. Big sagebrush on the plains, limber pines on windy ridges, red
Triassic sandstone under a salmon-coloured rim, granite peaks with snow, flat-topped buttes on the far horizon, and what
ranchers put up: jackleg fences, tall slatted snow fences, windpumps, pole gates and sheep wagons.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from generate_colorado_assets import build_aspen, build_aspen_far
from generate_placeholder_assets import SUN, TEXTURES, Mesh, coloured_box, fbm1, leaf_blob, ramp, trunk

MATERIAL = {"tree": ((1, 1, 1), 0, 1.0), "prop": ((1, 1, 1), 0, 1.0), "ridge": ((1, 1, 1), 0, 1.0)}
WOOD, GREY_WOOD, IRON = np.array((0.47, 0.39, 0.30)), np.array((0.52, 0.49, 0.44)), np.array((0.50, 0.51, 0.52))


def painted_beam(m, a, b, half, colour, tone=1.0):
    before = len(m.tris.get("prop", []))
    m.beam("prop", a, b, half)
    c = tuple(np.clip(np.array(colour) * tone, 0, 1))
    m.tris["prop"][before:] = [(p, n, (c,) * 3) for p, n, _ in m.tris["prop"][before:]]


# ------------------------------------------------------------------- plants
def build_sagebrush(seed, spread, height, sprigs):
    """Ragged, grey-green, wider than it is tall. The core is drawn at any distance; the sprigs only add to it up close."""
    rng, dark, pale = np.random.default_rng(seed), np.array((0.25, 0.265, 0.20)), np.array((0.60, 0.64, 0.51))
    m = Mesh()
    leaf_blob(m, rng, (0.0, 0.46 * height, 0.0), (spread * 0.76, height * 0.42, spread * 0.76), 0, dark, pale * 0.86, 0.26)
    m.write("sagebrush", MATERIAL, colours=True)
    m = Mesh()
    for i in range(sprigs):
        way, out = 2.399963 * i, math.sqrt((i + 0.5) / sprigs)  # Evenly spread, like the seeds of a sunflower.
        lean = np.array((math.cos(way) * out * 0.62, 1.0, math.sin(way) * out * 0.62)) + rng.normal(0, 0.12, 3)  # Twigs grow upwards, also at the sides.
        lean /= np.linalg.norm(lean)
        foot = np.array((math.cos(way) * out * spread * 0.80, height * (0.40 + 0.40 * math.sqrt(1 - out * out) - 0.10 * out), math.sin(way) * out * spread * 0.80))
        long, wide = height * rng.uniform(0.26, 0.40), spread * rng.uniform(0.13, 0.19)
        side = np.cross(lean, (0.3, 1.0, 0.1))
        side /= np.linalg.norm(side)
        other = np.cross(lean, side)
        ring = [foot + (side * math.cos(k * 2.094) + other * math.sin(k * 2.094)) * wide for k in range(3)]
        tone = rng.uniform(0.84, 1.12)
        low = np.clip((dark * 0.9 + pale * 0.2) * tone, 0, 1)
        high = np.clip(pale * tone * (0.84 + 0.24 * lean[1]), 0, 1)
        for k in range(3):
            m.tri("tree", ring[(k + 1) % 3], ring[k], foot + lean * long, (low, low, high))
    m.write("sagebrush_sprigs", MATERIAL, colours=True)


def build_limber_pine(name, seed, height, level):
    """Short trunk, long bare limbs and separate tufts, leaning a little away from the wind."""
    rng, m = np.random.default_rng(seed), Mesh()
    trunk(m, 5 if level else 3, 0.21, 0.08, height * 0.74, (0.36, 0.31, 0.26))
    dark, pale = (0.075, 0.115, 0.055), (0.27, 0.34, 0.16)
    tufts = 9 if level else 3
    for i in range(tufts):
        f = i / (tufts - 1)
        way, up = rng.random() * 0.8 + 2.4 * i, height * (0.34 + 0.56 * f)
        out = height * (0.24 - 0.16 * f) * rng.uniform(0.75, 1.15)
        foot = (math.cos(way) * out + 0.10 * up, up, math.sin(way) * out)
        big = height * (0.155 - 0.05 * f) * rng.uniform(0.85, 1.2) * (1.0 if level else 1.75)
        leaf_blob(m, rng, foot, (big * 1.25, big * 0.72, big * 1.25), level if big > 0.75 else 0, dark, pale, 0.30)
    m.write(name, MATERIAL, colours=True)


def build_juniper():
    """Dark and dense, a broad cone from the ground up."""
    rng, m = np.random.default_rng(73), Mesh()
    for y, r, h in ((0.75, 1.05, 0.95), (1.75, 0.85, 1.0), (2.7, 0.50, 0.95)):
        leaf_blob(m, rng, (rng.uniform(-.1, .1), y, rng.uniform(-.1, .1)), (r, h, r), 1 if r > 0.9 else 0, (0.075, 0.105, 0.062), (0.235, 0.30, 0.16), 0.26)
    m.write("juniper", MATERIAL, colours=True)


def build_flower(name, seed, stems, height, spread, kind, colour):
    """A clump of leaves with discs (balsamroot), candles (lupine) or ragged tips (paintbrush) above them."""
    rng, m = np.random.default_rng(seed), Mesh()
    up, colour = (np.array((0.0, 1.0, 0.0)),) * 3, np.array(colour)
    root, tip = np.array((0.19, 0.24, 0.12)), np.array((0.43, 0.50, 0.28))
    for i in range(stems * 2):
        ang, rad = 2.4 * i, spread * math.sqrt(rng.random())
        base = np.array((math.cos(ang) * rad, -0.04, math.sin(ang) * rad))
        leaf = i % 2
        h = height * (rng.uniform(0.45, 0.65) if leaf else rng.uniform(0.85, 1.12))
        out = height * (0.42 if leaf else 0.12) * rng.uniform(0.7, 1.2)
        top = base + np.array((math.cos(ang) * out, h, math.sin(ang) * out))
        across = np.array((-math.sin(ang), 0, math.cos(ang)))
        half = across * (0.085 if leaf else 0.018)
        m.tri("grass", base - half, base + half, top, (root, root, tip), up)
        if leaf:
            continue
        c = np.clip(colour * rng.uniform(0.88, 1.12), 0, 1)
        if kind == "disc":
            r, tilt = 0.075 * rng.uniform(0.85, 1.2), np.array((math.cos(ang) * 0.5, 0, math.sin(ang) * 0.5))
            ring = [top + np.array((math.cos(k * 1.257) * r, -r * (math.cos(k * 1.257) * tilt[0] + math.sin(k * 1.257) * tilt[2]), math.sin(k * 1.257) * r)) for k in range(5)]
            for k in range(5):
                m.tri("grass", top, ring[(k + 1) % 5], ring[k], (c * 0.62, c, c), up)
        else:
            long, wide = (0.24, 0.042) if kind == "spike" else (0.12, 0.052)
            for k in range(3):
                a = 1.047 * k + ang
                s = np.array((math.cos(a), 0, math.sin(a))) * wide
                m.tri("grass", top - s - (0, long * 0.55, 0), top + s - (0, long * 0.55, 0), top + (0, long * 0.45, 0), (c * 0.75, c * 0.75, c), up)
    m.write(name, {"grass": ((1, 1, 1), 0, 1.0)}, colours=True)


# ----------------------------------------------------- what ranchers build
def build_jackleg_fence():
    """One 3 m bay along +X: a crossed pair of posts at the origin and four rails. Needs no holes in stony ground."""
    rng, m = np.random.default_rng(61), Mesh()
    for s in (-1, 1):
        painted_beam(m, (0.0, -0.35, s * 0.72), (0.0, 1.38, -s * 0.24), 0.062, WOOD, rng.uniform(0.8, 1.0))
    for y, z in ((0.34, 0.50), (0.66, 0.36), (0.98, 0.22)):
        painted_beam(m, (-0.12, y, z), (3.12, y + rng.uniform(-.03, .03), z), 0.052, WOOD, rng.uniform(0.9, 1.15))
    painted_beam(m, (-0.12, 1.24, -0.02), (3.12, 1.24, -0.02), 0.058, WOOD, 1.1)
    m.write("jackleg_fence", MATERIAL, colours=True)


def build_snow_fence():
    """Three bays, 14.6 m along X and 3.4 m tall: slats with gaps on frames that lean away from the wind."""
    rng, m = np.random.default_rng(62), Mesh()
    for i in range(7):
        x = -7.3 + 14.6 * i / 6
        painted_beam(m, (x, -1.2, 0.62), (x, 3.42, -0.42), 0.055, GREY_WOOD, 0.75)
        painted_beam(m, (x, -1.2, -1.75), (x, 2.55, -0.22), 0.050, GREY_WOOD, 0.68)
    for k in range(9):
        y = 0.52 + 0.345 * k
        z = 0.35 - 0.225 * (y - 0.0) + 0.08
        for i in range(3):
            a, b = -7.3 + 4.867 * i + 0.03, -7.3 + 4.867 * (i + 1) - 0.03
            c = np.clip(GREY_WOOD * rng.uniform(0.82, 1.16), 0, 1)
            q = [(a, y, z), (b, y, z), (b, y + 0.165, z - 0.037), (a, y + 0.165, z - 0.037)]
            m.quad("prop", *q, c)
            m.quad("prop", *q[::-1], c * 0.6)
    m.write("snow_fence", MATERIAL, colours=True)


def build_windpump():
    """A pump tower with its tank, and separately the wheel, which turns about Z."""
    m = Mesh()
    top = 9.2
    for x, z in ((-1.15, -1.15), (1.15, -1.15), (1.15, 1.15), (-1.15, 1.15)):
        painted_beam(m, (x, -1.0, z), (x * 0.13, top, z * 0.13), 0.045, IRON, 0.80)
    for k in range(5):
        y0, y1 = 0.3 + 1.7 * k, 0.3 + 1.7 * (k + 1)
        r0, r1 = (1.15 * (1 - 0.87 * (y + 1.0) / (top + 1.0)) for y in (y0, y1))
        for a, b in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
            painted_beam(m, (a[0] * r0, y0, a[1] * r0), (b[0] * r0, y0, b[1] * r0), 0.026, IRON, 0.9)
            painted_beam(m, (a[0] * r0, y0, a[1] * r0), (b[0] * r1, y1, b[1] * r1), 0.018, IRON, 0.7)
    painted_beam(m, (0, top, -1.9), (0, top, 0.42), 0.055, IRON, 0.75)
    for s in (1, -1):  # tail vane
        q = [(0, top - 0.42, -2.9), (0, top - 0.30, -1.75), (0, top + 0.30, -1.75), (0, top + 0.42, -2.9)]
        m.quad("prop", *(q if s > 0 else q[::-1]), (0.55, 0.20, 0.13))
    k, r = 14, 1.95  # stock tank with water
    ring = [(math.cos(2 * math.pi * i / k) * r + 3.6, math.sin(2 * math.pi * i / k) * r) for i in range(k)]
    for i in range(k):
        a, b = ring[i], ring[(i + 1) % k]
        m.quad("prop", (b[0], -0.8, b[1]), (a[0], -0.8, a[1]), (a[0], 0.62, a[1]), (b[0], 0.62, b[1]), IRON * (0.78 + 0.08 * (i % 3)))
        m.quad("prop", (a[0], 0.40, a[1]), (b[0], 0.40, b[1]), (b[0], 0.62, b[1]), (a[0], 0.62, a[1]), IRON * 0.55)
        m.tri("prop", (3.6, 0.44, 0), (b[0], 0.44, b[1]), (a[0], 0.44, a[1]), (0.13, 0.22, 0.24))
    painted_beam(m, (0, 0.8, 0), (2.0, 0.8, 0), 0.03, IRON, 0.7)
    m.write("windpump", MATERIAL, colours=True)
    m, blades = Mesh(), 18
    for i in range(blades):
        a = 2 * math.pi * i / blades
        def at(radius, turn, z):
            return (math.cos(a + turn) * radius, math.sin(a + turn) * radius, z)
        q = [at(0.55, -0.10, -0.07), at(1.52, -0.125, -0.10), at(1.52, 0.125, 0.10), at(0.55, 0.10, 0.07)]
        c = IRON * (0.95 if i % 2 else 1.12)
        m.quad("prop", *q, c)
        m.quad("prop", *q[::-1], c * 0.75)
        for radius in (0.62, 1.36):
            b = 2 * math.pi * (i + 1) / blades
            painted_beam(m, (math.cos(a) * radius, math.sin(a) * radius, 0), (math.cos(b) * radius, math.sin(b) * radius, 0), 0.018, IRON, 0.7)
        if i % 3 == 0:
            painted_beam(m, (0, 0, 0), at(0.62, 0, 0), 0.022, IRON, 0.7)
    m.write("windpump_wheel", MATERIAL, colours=True)


def build_ranch_gate():
    """Two tall log posts with a crossbeam, a closed pole gate between them, and a wing of fence on each side. Along X."""
    rng, m = np.random.default_rng(63), Mesh()
    for s in (-1, 1):
        painted_beam(m, (s * 4.6, -1.2, 0), (s * 4.6, 5.3, 0), 0.17, WOOD, 0.85)
        painted_beam(m, (s * 4.6, 3.9, 0), (s * 3.3, 5.05, 0), 0.08, WOOD, 0.8)
    painted_beam(m, (-5.6, 5.25, 0), (5.6, 5.25, 0), 0.19, WOOD, 0.95)
    coloured_box(m, (-1.5, 4.15, -0.04), (1.5, 4.85, 0.04), WOOD * 0.72)  # a board without a name
    for x in (-1.2, 1.2):
        painted_beam(m, (x, 4.8, 0), (x, 5.1, 0), 0.02, IRON, 0.6)
    for y in (0.35, 0.68, 1.01, 1.34):
        painted_beam(m, (-4.4, y, 0), (4.4, y, 0), 0.055, WOOD, rng.uniform(0.95, 1.2))
    for a, b in ((-4.35, -0.1), (0.1, 4.35)):
        painted_beam(m, (a, 0.35, 0.07), (b, 1.34, 0.07), 0.045, WOOD, 0.9)
        for x in (a, b):
            painted_beam(m, (x, 0.25, 0), (x, 1.45, 0), 0.05, WOOD, 0.85)
    for s in (-1, 1):
        for i in range(4):
            x0, x1 = s * (4.6 + 2.6 * i), s * (4.6 + 2.6 * (i + 1))
            painted_beam(m, (x1, -1.4, 0), (x1, 1.45, 0), 0.075, WOOD, rng.uniform(0.75, 0.95))
            for y in (0.42, 0.82, 1.22):
                painted_beam(m, (x0, y, 0), (x1, y, 0), 0.05, WOOD, rng.uniform(0.9, 1.2))
    m.write("ranch_gate", MATERIAL, colours=True)


def build_sheep_wagon():
    """The herder's house on wheels: a round canvas top over a green box, door to the front (-Z)."""
    m = Mesh()
    canvas, green = np.array((0.80, 0.77, 0.68)), np.array((0.20, 0.30, 0.22))
    coloured_box(m, (-0.95, 0.75, -1.9), (0.95, 1.35, 1.9), green)
    k = 9
    arch = [(math.cos(math.pi * i / k) * 1.16, 1.35 + math.sin(math.pi * i / k) * 1.25) for i in range(k + 1)]
    for i, ((xa, ya), (xb, yb)) in enumerate(zip(arch, arch[1:])):
        for j in range(4):
            za, zb = -1.95 + 3.9 * j / 4, -1.95 + 3.9 * (j + 1) / 4
            m.quad("prop", (xa, ya, zb), (xa, ya, za), (xb, yb, za), (xb, yb, zb), canvas * (0.94 + 0.06 * ((i + j) % 2)))
        for z, flip in ((-1.95, False), (1.95, True)):
            tri = [(0, 1.35, z), (xb, yb, z), (xa, ya, z)]
            m.tri("prop", *(tri[::-1] if flip else tri), canvas * 0.86)
    coloured_box(m, (-0.38, 0.95, -1.99), (0.38, 2.25, -1.93), green, 0.85)
    coloured_box(m, (0.55, 2.2, 0.6), (0.72, 3.15, 0.77), (0.16, 0.15, 0.15))  # stove pipe
    for x in (-1.12, 1.12):
        for z in (-1.25, 1.25):
            spokes, r = 10, 0.60 if z > 0 else 0.52
            rim = [(x, r + math.sin(2 * math.pi * i / spokes) * r, z + math.cos(2 * math.pi * i / spokes) * r) for i in range(spokes)]
            for i in range(spokes):
                painted_beam(m, rim[i], rim[(i + 1) % spokes], 0.045, WOOD, 0.55)
                painted_beam(m, (x, r, z), rim[i], 0.022, (0.55, 0.22, 0.13), 1.0)
    painted_beam(m, (0, 0.62, -1.9), (0, 0.20, -4.3), 0.05, WOOD, 0.7)
    m.write("sheep_wagon", MATERIAL, colours=True)


# ------------------------------------------------------------ the far horizon
def build_horizon():
    """Granite peaks in the west; elsewhere sagebrush benches, mesas and, in the south-east, two flat-topped buttes and a cone.

    The colours belong to the corners of the faces, not to the faces, so rock, snow and forest run into each other.
    """
    rng, m, n = np.random.default_rng(64), Mesh(), 420
    ang = 2 * math.pi * np.arange(n) / n
    degrees = np.degrees(ang)
    range_ = np.clip((92 - np.abs(degrees - 180)) / 40, 0, 1)
    range_ = range_ * range_ * (3 - 2 * range_)
    haze, mix = np.array((0.66, 0.75, 0.84)), lambda a, b, t: a * (1 - t[..., None]) + b * t[..., None]

    def ring(radius, ridge, count, paint, far, depth=0.18, wild=0.0):
        f = np.linspace(0, 1, count)[:, None]
        gully = np.stack([fbm1(rng, n, 4, 30) * (1 - g) ** 0.7 for g in f[:, 0]])
        r = radius * (1 - depth + depth * f ** 0.8) + wild * gully + 0.003 * radius * rng.uniform(-1, 1, (count, n)) * (f > 0) * (f < 1)
        p = np.stack([np.cos(ang) * r, -14 + (ridge + 14) * f, np.sin(ang) * r], -1)
        normal = np.cross(np.gradient(p, axis=0), np.roll(p, -1, 1) - np.roll(p, 1, 1))
        normal /= np.maximum(np.linalg.norm(normal, axis=-1, keepdims=True), 1e-9)
        normal *= -np.sign((normal[..., 0] * np.cos(ang) + normal[..., 2] * np.sin(ang)))[..., None]  # Towards the middle.
        normal[..., 1] = np.abs(normal[..., 1])
        lit = np.maximum(normal @ np.array(SUN), 0)
        sky = np.maximum(normal @ np.array((0.62, 0.45, -0.64)), 0)
        c = paint(p[..., 1], lit) * (0.58 + 0.62 * lit + 0.24 * sky)[..., None]
        hazy = np.minimum(far + 0.22 * (1 - f) ** 2, 1.0) * np.ones((1, n))  # Thicker in the valleys.
        c = np.clip(mix(c, haze, hazy), 0, 1)
        for k in range(count - 1):
            for i in range(n):
                j = (i + 1) % n
                m.quad("ridge", p[k, i], p[k, j], p[k + 1, j], p[k + 1, i], (c[k, i], c[k, j], c[k + 1, j], c[k + 1, i]))

    def flat_tops(noise, step):
        return step * (np.floor(noise) + np.clip((noise - np.floor(noise)) / 0.22, 0, 1))
    sage, tan = np.array((0.50, 0.51, 0.38)), np.array((0.66, 0.56, 0.43))
    forest, granite, snow = np.array((0.29, 0.355, 0.275)), np.array((0.545, 0.53, 0.52)), np.array((0.93, 0.95, 0.98))
    ring(1650, 118 + 62 * np.clip(fbm1(rng, n, 4, 7) + 0.4, 0, 1.2), 3, lambda y, lit: np.ones(y.shape + (3,)) * (0.44, 0.50, 0.58), 0.52)
    mesas = 74 + flat_tops(1.6 + 1.5 * fbm1(rng, n, 3, 9), 17.0)
    for middle, wide, high in ((38, 7.5, 62), (54, 5.0, 54)):  # the buttes ...
        mesas = np.maximum(mesas, 88 + high * np.clip((wide - np.abs(degrees - middle)) / 2.4, 0, 1))
    mesas = np.maximum(mesas, 88 + 46 * np.clip(1 - np.abs(degrees - 65.5) / 4.0, 0, 1))  # ... and the cone

    def bands(y, lit):
        return mix(np.ones(y.shape + (3,)) * sage, tan * (1.0 + 0.10 * np.sin(y * 0.9))[..., None], np.clip((y - 66) / 12, 0, 1))
    ring(1180, mesas * (1 - range_) + 60 * range_, 8, bands, 0.17, 0.12)
    ring(860, (66 + 13 * fbm1(rng, n, 3, 8)) * (1 - range_) + 100 * range_ + 24 * range_ * fbm1(rng, n, 4, 12), 4,
         lambda y, lit: mix(np.ones(y.shape + (3,)) * sage, forest * rng.uniform(0.86, 1.14, y.shape + (1,)), np.ones(y.shape) * np.clip(range_ * 2.2 - 0.5, 0, 1)), 0.10)
    for radius, height, base, far, line in ((1080, 300, 15, 0.07, 0.38), (1420, 470, 13, 0.16, 0.18)):
        sharp = np.clip(1 - np.abs(1.5 * fbm1(rng, n, 2, base)), 0, 1)
        ridge = height * np.clip(0.44 + 0.44 * sharp ** 1.15 + 0.17 * fbm1(rng, n, 4, base * 4), 0.36, 1.06)
        streak, blotch = fbm1(rng, n, 4, 46), fbm1(rng, n, 3, 20)

        def paint(y, lit):
            up = y / height
            c = granite * (0.92 + 0.20 * streak + 0.10 * rng.uniform(-1, 1, y.shape))[..., None]
            chutes = np.clip((up - line - 0.10 + 0.55 * streak + 0.18 * rng.uniform(-1, 1, y.shape)) * 3.2, 0, 1) * np.clip(1.25 - 0.7 * lit, 0.3, 1)
            c = mix(c, snow, chutes)
            return mix(c, forest * rng.uniform(0.88, 1.12, y.shape + (1,)), np.clip((line + 0.10 * blotch - up) * 14, 0, 1))
        ring(radius, 40 * (1 - range_) + ridge * range_, 14, paint, far, 0.20, radius * 0.035)
    m.write("horizon_wyoming", MATERIAL, colours=True)


def build_sky():
    """A wide June sky: rows of fair-weather cumulus with flat grey bases, smaller and closer together towards the horizon."""
    rng, h, w = np.random.default_rng(65), 1024, 2048
    v = np.linspace(1, -1, h)[:, None] * np.ones((1, w))
    sky = ramp(np.clip(v, 0, 1) ** 0.62, [(0, (0.86, 0.89, 0.90)), (0.12, (0.70, 0.82, 0.92)), (0.40, (0.36, 0.60, 0.88)), (1, (0.11, 0.31, 0.68))]).astype(np.float32)
    light = np.array((-0.45, 0.78))  # Towards the sun, in the picture: left and up.
    clouds = []
    for _ in range(74):
        far = rng.random() ** 0.75  # 0 = overhead, 1 = at the horizon
        clouds.append((math.radians(4.5 + 50 * (1 - far) ** 1.7), rng.random() * w, 0.35 + 1.0 * rng.random() ** 1.6, far))
    for elev, x0, big, far in sorted(clouds):
        base = h / 2 - elev / (math.pi / 2) * h / 2
        size = big * (15 + 108 * math.sin(elev))
        stretch = 1 / max(math.cos(elev), 0.3)
        hazy = 0.62 * far ** 3
        for _ in range(int(16 + 26 * big)):
            out = rng.normal(0, 0.62)
            r = size * rng.uniform(0.16, 0.38) * max(1 - 0.33 * abs(out), 0.35)
            cx, cy = x0 + out * size * 1.25 * stretch, base - max(r * 0.35, rng.random() ** 1.4 * size * 0.62 * max(1 - 0.5 * abs(out), 0.2))
            rx = r * stretch * 1.12
            ys = np.arange(max(int(cy - r - 1), 0), min(int(cy + r + 2), h))
            xs = np.arange(int(cx - rx - 1), int(cx + rx + 2))
            if not len(ys):
                continue
            dx, dy = (xs[None, :] - cx) / rx, (cy - ys[:, None]) / r
            d2 = dx * dx + dy * dy
            soft = max(1.3 / r, 0.055)
            a = np.clip((1 - np.sqrt(d2)) / soft, 0, 1) * np.clip((base - ys[:, None]) / (2.0 + size * 0.05) + 0.5, 0, 1)
            lit = 0.5 + 0.5 * (dx * light[0] + dy * light[1])
            lift = np.clip((base - ys[:, None]) / (size * 0.55), 0, 1)
            tone = np.clip(0.35 * lit + 0.75 * lift, 0, 1)[..., None]
            c = np.array((0.70, 0.745, 0.82)) * (1 - tone) + np.array((1.0, 0.99, 0.965)) * tone
            c = c * (1 - hazy) + np.array((0.80, 0.86, 0.91)) * hazy
            a = (a * (1 - 0.35 * far ** 4))[..., None]
            block = sky[ys[:, None], xs[None, :] % w]
            sky[ys[:, None], xs[None, :] % w] = block * (1 - a) + c * a
    sky[v[:, 0] < 0] = (0.50, 0.49, 0.40)
    Image.fromarray((np.clip(sky, 0, 1) * 255).astype(np.uint8)).save(TEXTURES / "sky_wyoming.png")


# --------------------------------------------------------- what the land is made of
SIZE = (1024, 704)  # Of the stage, in metres.
RIM = [(230, -372), (196, -300), (168, -236), (182, -176), (170, -116), (142, -60), (152, -6), (136, 46), (148, 92), (170, 128), (158, 176), (130, 214), (148, 262), (132, 310), (140, 372)]
CREEK = [(70, -350), (56, -290), (66, -226), (44, -160), (18, -96), (4, -54), (0, -26), (-6, 8), (-14, 60), (4, 116), (20, 176), (40, 236), (60, 296), (66, 350)]


def build_land_map():
    """Red: red beds. Green: hay meadow. Blue: granite and its rubble. The rest is sagebrush."""
    s = 0.5
    at = lambda line, dx=0: [((x + dx + SIZE[0] / 2) * s, (z + SIZE[1] / 2) * s) for x, z in line]
    layers = []
    for shapes, blur in (([at(RIM, 14) + at(RIM[::-1], -118)], 7), ([at(CREEK, 30) + at(CREEK[::-1], -44)], 5), ([[(0, 0), (92, 0), (70, 90), (54, 170), (78, 250), (64, 352), (0, 352)]], 16)):
        im = Image.new("L", (int(SIZE[0] * s), int(SIZE[1] * s)))
        for shape in shapes:
            ImageDraw.Draw(im).polygon(shape, fill=255)
        layers.append(im.filter(ImageFilter.GaussianBlur(blur)))
    Image.merge("RGB", layers).save(TEXTURES / "land_wyoming.png")


if __name__ == "__main__":
    build_sagebrush(57, 0.95, 1.00, 40)
    build_limber_pine("limber_pine", 60, 6.2, 1)
    build_limber_pine("limber_pine_far", 60, 6.2, 0)
    build_juniper()
    build_aspen("aspen_june", 53, 8.0, (0.16, 0.22, 0.05), (0.46, 0.58, 0.20))
    build_aspen_far("aspen_june_far", (0.16, 0.22, 0.05), (0.46, 0.58, 0.20))
    build_flower("balsamroot", 66, 7, 0.40, 0.34, "disc", (0.96, 0.74, 0.07))
    build_flower("lupine", 67, 6, 0.48, 0.24, "spike", (0.36, 0.31, 0.74))
    build_flower("paintbrush", 68, 6, 0.36, 0.18, "brush", (0.88, 0.22, 0.09))
    build_jackleg_fence()
    build_snow_fence()
    build_windpump()
    build_ranch_gate()
    build_sheep_wagon()
    build_horizon()
    build_sky()
    build_land_map()
    print("Wyoming's models and textures are done.")
