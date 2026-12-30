#!/usr/bin/env python3
"""Makes the models and textures of the California region (needs numpy and Pillow). Nothing here is scanned or borrowed.

    python3 tools/generate_california_assets.py

What they follow: the Anza-Borrego Desert early on a March morning, in a year with rain. A dry lake as flat as a table, with the
last masts of the radio telescope that stood on it. Slopes of gravel with ocotillo, cholla, creosote and brittlebush, and sheets
of sand verbena, primrose and desert sunflower. Clay badlands without a plant, washes with smoke trees, an oasis of fan palms,
and bare brown granite mountains. Far in the east the Salton Sea.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from generate_placeholder_assets import TEXTURES, Mesh, coloured_box, fbm1, icosphere, leaf_blob, ramp
from generate_texas_assets import cylinder, spikes, tinted
from generate_wyoming_assets import GREY_WOOD, IRON, MATERIAL, build_flower, painted_beam

SUN = np.array((0.88, 0.33, 0.35))  # Towards the sun; keep in step with the Sun node in the stage.
SUN = SUN / np.linalg.norm(SUN)


def tube(m, a, b, r0, r1, low, high):
    """A three-sided stem from a to b."""
    a, b = np.array(a, float), np.array(b, float)
    way = (b - a) / np.linalg.norm(b - a)
    side = np.cross(way, (0.3, 0.2, 1.0))
    side /= np.linalg.norm(side)
    other = np.cross(way, side)
    ring = [side * math.cos(k * 2.094) + other * math.sin(k * 2.094) for k in range(3)]
    for k in range(3):
        j = (k + 1) % 3
        if r1 > 0:
            m.quad("tree", a + ring[j] * r0, a + ring[k] * r0, b + ring[k] * r1, b + ring[j] * r1, (low, low, high, high))
        else:
            m.tri("tree", a + ring[j] * r0, a + ring[k] * r0, b, (low, low, high))


# ------------------------------------------------------------------- plants
def build_ocotillo(name, stems, level):
    """A bundle of long wands from one root, green with small leaves after the rain, each with a red flame at its tip."""
    rng, m = np.random.default_rng(101), Mesh()
    bark, leafy, red = np.array((0.33, 0.29, 0.22)), np.array((0.34, 0.42, 0.17)), np.array((0.86, 0.17, 0.07))
    for i in range(stems):
        way, out = 2.399963 * i, 0.25 + 0.95 * math.sqrt((i + 0.4) / stems)
        long = rng.uniform(3.0, 4.3)
        d = np.array((math.cos(way), 0, math.sin(way)))
        foot, knee, top = d * 0.07 - (0, 0.2, 0), d * out * 0.42 + (0, long * 0.45, 0), d * out + (0, long * (1 - 0.05 * out), 0)
        tone = rng.uniform(0.85, 1.15)
        if level:
            tube(m, foot, knee, 0.042, 0.034, bark * tone, leafy * tone)
            tube(m, knee, top, 0.034, 0.018, leafy * tone, leafy * tone * 1.1)
        else:
            tube(m, foot, top, 0.050, 0.030, bark * tone, leafy * tone)
        tip = top + d * 0.10 + (0, 0.34, 0)
        c = tinted(rng, red, 0.12)
        tube(m, top - (0, 0.04, 0), top + (tip - top) * 0.45, 0.02, 0.055 if level else 0.075, c * 0.8, c)
        tube(m, top + (tip - top) * 0.45, tip, 0.055 if level else 0.075, 0, c, np.clip(c * 1.15, 0, 1))
    m.write(name, MATERIAL, colours=True)


def build_cholla():
    """Teddy-bear cholla: fuzzy straw-coloured arms on a dark trunk. It is not soft at all."""
    rng, m = np.random.default_rng(102), Mesh()
    dark, straw, pale = np.array((0.20, 0.15, 0.10)), np.array((0.50, 0.46, 0.24)), np.array((0.93, 0.88, 0.62))
    tube(m, (0, -0.2, 0), (0.02, 0.75, 0.0), 0.10, 0.075, dark, dark * 1.3)
    ball, faces = icosphere(0)
    for i in range(11):
        way, up = 2.399963 * i, 0.52 + 0.80 * (i / 10) ** 0.9
        lean = 1.0 - 0.75 * (i / 10)
        axis = np.array((math.cos(way) * lean, 0.62, math.sin(way) * lean))
        axis /= np.linalg.norm(axis)
        side = np.cross(axis, (0.2, 1.0, 0.3))
        side /= np.linalg.norm(side)
        other, long, thick = np.cross(axis, side), rng.uniform(0.17, 0.27), rng.uniform(0.085, 0.115)
        middle = np.array((0, up, 0)) + axis * (long * 0.9 + 0.03)
        pts = [middle + axis * q[1] * long + (side * q[0] + other * q[2]) * thick * rng.uniform(0.9, 1.15) for q in ball]
        for f in faces:
            m.tri("tree", *(pts[k] for k in f), [np.clip(straw + (pale - straw) * np.clip(0.55 + 0.55 * (pts[k][1] - middle[1]) / long + rng.uniform(-.12, .12), 0, 1), 0, 1) for k in f])
    m.write("cholla", MATERIAL, colours=True)


def build_barrel_cactus():
    """A leaning drum of red spines with a ring of yellow flowers on top."""
    rng, m = np.random.default_rng(103), Mesh()
    rings, k = [(-0.1, 0.17), (0.12, 0.235), (0.42, 0.25), (0.68, 0.20), (0.80, 0.09)], 9
    at = lambda q, i: np.array((math.cos(2 * math.pi * i / k) * q[1] * (1 + 0.10 * (i % 2)) + 0.16 * q[0], q[0], math.sin(2 * math.pi * i / k) * q[1] * (1 + 0.10 * (i % 2))))
    for a, b in zip(rings, rings[1:]):
        for i in range(k):
            c = np.array((0.52, 0.36, 0.26)) if i % 2 else np.array((0.44, 0.35, 0.23))
            m.quad("tree", at(a, i + 1), at(a, i), at(b, i), at(b, i + 1), tinted(rng, c, 0.12))
    for i in range(7):
        way = 0.9 * i
        c = np.array((0.13 + math.cos(way) * 0.10, 0.80, math.sin(way) * 0.10))
        for j in range(3):
            p = [c + np.array((math.cos(j * 2.094 + q) * 0.05, 0.035, math.sin(j * 2.094 + q) * 0.05)) for q in (0, 2.094)]
            m.tri("tree", c, p[1], p[0], ((0.55, 0.42, 0.05), (0.96, 0.82, 0.16), (0.96, 0.82, 0.16)))
    m.write("barrel_cactus", MATERIAL, colours=True)


def build_creosote():
    """An open shrub: bare grey stems, small olive leaves only towards their ends, and a few yellow flowers."""
    rng, m = np.random.default_rng(104), Mesh()
    stem, olive, light = np.array((0.28, 0.25, 0.21)), np.array((0.21, 0.235, 0.10)), np.array((0.47, 0.50, 0.22))
    for i in range(13):
        way, out = 2.399963 * i, 0.95 * math.sqrt((i + 0.5) / 13)
        top = np.array((math.cos(way) * out, 1.45 - 0.45 * out * out + rng.uniform(-.15, .15), math.sin(way) * out))
        tube(m, top * (0.12, 0, 0.12) - (0, 0.1, 0), top, 0.022, 0.0, stem, stem * 1.2)
        for _ in range(3):
            c = top * rng.uniform(0.72, 1.0) + rng.normal(0, 0.14, 3)
            c[1] = max(c[1], 0.45)
            leaf = tinted(rng, light, 0.14)
            tube(m, c - (0, 0.13, 0), c + (rng.uniform(-.1, .1), rng.uniform(0.14, 0.24), rng.uniform(-.1, .1)), rng.uniform(0.13, 0.20), 0, olive, leaf)
        if i % 2:
            tube(m, top, top + (0, 0.06, 0), 0.045, 0, (0.93, 0.80, 0.20), (0.98, 0.88, 0.30))
    m.write("creosote", MATERIAL, colours=True)


def build_brittlebush():
    """A silver-green dome under a cloud of yellow daisies on bare stalks."""
    rng, m = np.random.default_rng(105), Mesh()
    leaf_blob(m, rng, (0, 0.20, 0), (0.40, 0.22, 0.40), 0, (0.16, 0.17, 0.11), (0.34, 0.355, 0.24), 0.2)
    for i in range(34):
        way, out = 2.399963 * i, math.sqrt((i + 0.5) / 34)
        foot = np.array((math.cos(way) * out * 0.36, 0.12 + 0.20 * math.sqrt(1 - out * out), math.sin(way) * out * 0.36))
        lean = np.array((math.cos(way) * out, 1.05, math.sin(way) * out)) + rng.normal(0, 0.12, 3)
        pale = tinted(rng, (0.52, 0.545, 0.41), 0.10)
        tube(m, foot, foot + lean / np.linalg.norm(lean) * rng.uniform(0.20, 0.30), rng.uniform(0.055, 0.085), 0, pale * 0.55, pale)
    for i in range(22):
        way, out = 2.399963 * i, 0.55 * math.sqrt((i + 0.4) / 22)
        h = 0.78 - 0.55 * out * out + rng.uniform(-.05, .06)
        c, r = np.array((math.cos(way) * out * 1.15, h, math.sin(way) * out * 1.15)), rng.uniform(0.070, 0.100)
        tube(m, (c[0] * 0.6, 0.28, c[2] * 0.6), c, 0.008, 0, (0.40, 0.42, 0.26), (0.50, 0.52, 0.28))
        tilt = np.array((math.cos(way) * out, 0, math.sin(way) * out)) * 0.7
        ring = [c + np.array((math.cos(k * 1.257) * r, -(math.cos(k * 1.257) * tilt[0] + math.sin(k * 1.257) * tilt[2]) * r, math.sin(k * 1.257) * r)) for k in range(5)]
        gold = tinted(rng, (0.98, 0.80, 0.10), 0.06)
        for k in range(5):
            m.tri("tree", c + (0, 0.012, 0), ring[(k + 1) % 5], ring[k], (gold * 0.72, gold, gold))
    m.write("brittlebush", MATERIAL, colours=True)


def build_agave():
    """Desert agave: stiff blue-grey blades, and the dry stalk of a neighbour that has flowered."""
    rng, m = np.random.default_rng(106), Mesh()
    spikes(m, rng, 24, 0.50, 0.050, (0.26, 0.31, 0.25), (0.60, 0.65, 0.54), 0.04)
    wood = np.array((0.50, 0.40, 0.28))
    tube(m, (0.16, 0.1, 0.05), (0.26, 3.1, 0.10), 0.035, 0.016, wood * 0.8, wood)
    for k in range(9):
        f = 0.62 + 0.042 * k
        c = np.array((0.16 + 0.10 * f, 0.1 + 3.0 * f, 0.05 + 0.05 * f))
        way = 2.2 * k
        tube(m, c, c + (math.cos(way) * 0.26 * (1.25 - f), 0.12, math.sin(way) * 0.26 * (1.25 - f)), 0.05, 0, wood * 0.85, wood * 1.15)
    m.write("desert_agave", MATERIAL, colours=True)


def build_smoke_tree():
    """A puff of blue-grey twigs almost without leaves: from afar like the smoke of a camp fire."""
    rng, m = np.random.default_rng(107), Mesh()
    for way in (0.3, 2.2, 4.4):
        tube(m, (0, -0.3, 0), (math.cos(way) * 0.7, 1.5, math.sin(way) * 0.7), 0.10, 0.04, (0.30, 0.27, 0.24), (0.48, 0.48, 0.44))
    count = 74
    for i in range(count):
        f = (i + 0.5) / count
        way, out = 2.399963 * i, math.sqrt(max(1 - (2 * f - 0.7) ** 2 * 0.40, 0)) * (0.45 + 0.55 * math.sqrt(rng.random()))
        c = np.array((math.cos(way) * out * 1.05, 0.55 + 1.75 * f, math.sin(way) * out * 1.05))
        lean = np.array((math.cos(way) * 0.50 * out, 0.8, math.sin(way) * 0.50 * out)) + rng.normal(0, 0.22, 3)
        pale = tinted(rng, (0.56, 0.595, 0.545), 0.10)
        tube(m, c, c + lean / np.linalg.norm(lean) * rng.uniform(0.55, 0.90), rng.uniform(0.055, 0.095), 0, pale * 0.66, pale)
    m.write("smoke_tree", MATERIAL, colours=True)


def build_palo_verde(name, level):
    """Green trunks, a fine yellow-green crown, wider at the top."""
    rng, m = np.random.default_rng(108), Mesh()
    bark = np.array((0.33, 0.38, 0.17))
    for i in range(3 if level else 2):
        way = 2.1 * i + 0.5
        knee, top = (math.cos(way) * 0.45, 1.2, math.sin(way) * 0.45), (math.cos(way + .4) * 1.3, 2.9, math.sin(way + .4) * 1.3)
        tube(m, (0, -0.3, 0), knee, 0.13, 0.10, bark * 0.8, bark)
        tube(m, knee, top, 0.10, 0.03, bark, bark * 1.2)
    count = 11 if level else 4
    for i in range(count):
        f, way = (i + 0.5) / count, 2.399963 * i
        out, big = 1.85 * math.sqrt(f) * rng.uniform(0.85, 1.1), rng.uniform(0.55, 0.85) * (1.0 if level else 1.75)
        leaf_blob(m, rng, (math.cos(way) * out, 3.5 - 0.42 * out * out + rng.uniform(-.2, .2), math.sin(way) * out), (big, big * 0.70, big), 0, (0.22, 0.25, 0.08), (0.62, 0.62, 0.20), 0.36)
    m.write(name, MATERIAL, colours=True)


def build_fan_palm(name, seed, height, skirt):
    """California's own palm. Its dead leaves stay on and hang down the trunk like a skirt."""
    rng, m = np.random.default_rng(seed), Mesh()
    k, wood, straw = 8, np.array((0.42, 0.34, 0.26)), np.array((0.62, 0.50, 0.33))
    lean = np.array((rng.uniform(-.05, .05), 0, rng.uniform(-.05, .05))) * height
    ring = lambda y, r: [np.array((math.cos(2 * math.pi * i / k) * r, y, math.sin(2 * math.pi * i / k) * r)) + lean * (y / height) ** 2 for i in range(k)]

    def wall(lo, hi, low, high, jag=0.0):
        for i in range(k):
            j = (i + 1) % k
            a, b = tinted(rng, low, 0.10), tinted(rng, high, 0.10)
            drop = np.array((0, -jag * rng.uniform(0, 1), 0))
            m.quad("tree", lo[j] + drop, lo[i] + drop * 0.4, hi[i], hi[j], (a, a, b, b))
    wall(ring(-0.6, 0.46), ring(height * 0.4, 0.34), wood * 0.85, wood)
    wall(ring(height * 0.4, 0.34), ring(height, 0.28), wood, wood)
    top, foot = height - 0.10, height * (1 - skirt)
    layers = max(int(round((top - foot) / 0.95)), 3)
    for q in range(layers):  # Fringe over fringe of dead leaves, each hanging over the one below.
        y1 = foot + (top - foot) * (q + 1) / layers
        f, long = (q + 1) / layers, (top - foot) / layers * rng.uniform(1.35, 1.7)
        out, tone = 0.50 + 0.16 * math.sin(math.pi * min(f * 1.1, 1)), 0.62 + 0.42 * f
        n = 11
        for i in range(n):
            w0, w1 = 2 * math.pi * (i + 0.5 * (q % 2)) / n, 2 * math.pi * (i + 1.25 + 0.5 * (q % 2)) / n
            bend = lean * (y1 / height) ** 2
            p, r = np.array((math.cos(w0) * 0.33, y1, math.sin(w0) * 0.33)) + bend, np.array((math.cos(w1) * 0.33, y1, math.sin(w1) * 0.33)) + bend
            mid, drop = (w0 + w1) / 2 + rng.uniform(-.12, .12), long * rng.uniform(0.75, 1.15)
            tip = np.array((math.cos(mid) * out * rng.uniform(0.9, 1.15), y1 - drop, math.sin(mid) * out * rng.uniform(0.9, 1.15))) + bend
            c = tinted(rng, straw * tone, 0.12)
            m.tri("tree", r, p, tip, (c * 0.7, c * 0.7, c * 0.45))
            m.tri("tree", p, r, tip, (c * 1.05, c * 1.05, c * 0.66))
    crown = np.array((0, height, 0)) + lean
    for i in range(19):
        way, up = 2.399963 * i, math.sin(math.radians(78 - 108 * i / 18))
        d = np.array((math.cos(way) * math.sqrt(1 - up * up), up, math.sin(way) * math.sqrt(1 - up * up)))
        across = np.cross(d, (0, 1, 0))
        across /= np.linalg.norm(across)
        lift = np.cross(across, d)
        near, long, wide = crown + d * rng.uniform(0.95, 1.15), rng.uniform(1.15, 1.45), rng.uniform(0.70, 0.88)
        green = tinted(rng, (0.36, 0.44, 0.19) if i < 15 else (0.55, 0.50, 0.26), 0.10)
        fan = [near + across * wide * s + d * long * f - lift * 0.10 * abs(s) - np.array((0, 0.18 * f, 0)) for s, f in ((-0.62, 0.36), (-1.0, 0.72), (-0.45, 1.02), (0, 1.10), (0.45, 1.02), (1.0, 0.72), (0.62, 0.36))]
        tube(m, crown, near, 0.03, 0.02, green * 0.7, green)
        for a, b in zip(fan, fan[1:]):
            m.tri("tree", near, a, b, (green * 0.62, green, green * 1.1))
            m.tri("tree", near, b, a, (green * 0.45, green * 0.72, green * 0.8))
    m.write(name, MATERIAL, colours=True)


def build_ground_flowers(name, seed, count, spread, size, colour, middle, leaf, petals=5):
    """A mat of leaves close to the sand, with open flowers on it: sand verbena and dune primrose."""
    rng, m = np.random.default_rng(seed), Mesh()
    up = (np.array((0.0, 1.0, 0.0)),) * 3
    leaf, colour, middle = np.array(leaf), np.array(colour), np.array(middle)
    for i in range(count):
        way, out = 2.399963 * i, spread * math.sqrt((i + 0.5) / count)
        c = np.array((math.cos(way) * out, 0.02, math.sin(way) * out))
        tip = c + np.array((math.cos(way + 1) * 0.16, 0.07, math.sin(way + 1) * 0.16))
        across = np.array((-math.sin(way + 1), 0, math.cos(way + 1))) * 0.055
        m.tri("grass", c - across, c + across, tip, (leaf * 0.7, leaf * 0.7, leaf), up)
        if i % 3 == 2:
            continue
        f, r, tone = c + (0, rng.uniform(0.09, 0.17), 0), size * rng.uniform(0.8, 1.15), tinted(rng, colour, 0.08)
        ring = [f + np.array((math.cos(k * 2 * math.pi / petals + i) * r, 0.02, math.sin(k * 2 * math.pi / petals + i) * r)) for k in range(petals)]
        for k in range(petals):
            m.tri("grass", f, ring[(k + 1) % petals], ring[k], (middle, tone, tone), up)
    m.write(name, {"grass": ((1, 1, 1), 0, 1.0)}, colours=True)


# ------------------------------------------------------ what people left there
def build_radio_mast():
    """One aerial of the old radio telescope: a wooden pole with eight wires that open like a tent and close again at the ground."""
    m = Mesh()
    painted_beam(m, (0, -0.8, 0), (0.05, 8.0, 0), 0.075, GREY_WOOD, 0.95)
    for i in range(8):
        a = 2 * math.pi * i / 8
        wide, foot = (math.cos(a) * 2.1, 1.7, math.sin(a) * 2.1), (math.cos(a) * 0.12, 0.35, math.sin(a) * 0.12)
        painted_beam(m, (0.05, 7.9, 0), wide, 0.013, IRON, 0.75)
        if i % 3:  # some have come down
            painted_beam(m, wide, foot, 0.013, IRON, 0.75)
    painted_beam(m, (-0.7, 0, 0.9), (0, 2.2, 0), 0.035, GREY_WOOD, 0.8)
    m.write("radio_mast", MATERIAL, colours=True)


def build_trailer():
    """A little round-backed travel trailer that will not travel any more. Its door is on the +X side."""
    m = Mesh()
    outline = [(-2.1, 0.55), (-2.25, 1.0), (-2.15, 1.75), (-1.6, 2.35), (-0.6, 2.55), (0.7, 2.55), (1.65, 2.25), (2.15, 1.55), (2.2, 0.95), (2.0, 0.55)]  # z, y
    cream, mint = np.array((0.80, 0.76, 0.66)), np.array((0.36, 0.55, 0.52))
    for (za, ya), (zb, yb) in zip(outline, outline[1:]):
        c = mint if max(ya, yb) < 1.2 else cream * (1.05 if min(ya, yb) > 2.2 else 0.95)
        m.quad("prop", (-1.0, ya, za), (1.0, ya, za), (1.0, yb, zb), (-1.0, yb, zb), c)
    for x, flip in ((1.0, True), (-1.0, False)):
        for low, high, c in ((0.55, 1.05, mint), (1.05, 2.6, cream)):
            pts = []
            for (za, ya), (zb, yb) in zip(outline, outline[1:] + outline[:1]):
                for t in np.linspace(0, 1, 7)[:-1]:
                    z, y = za + (zb - za) * t, ya + (yb - ya) * t
                    if low - 0.02 <= y <= high + 0.02:
                        pts.append((z, y))
            cz, cy = np.mean(pts, axis=0)
            pts.sort(key=lambda q: math.atan2(q[1] - cy, q[0] - cz))
            for a, b in zip(pts, pts[1:] + pts[:1]):
                tri = [(x, cy, cz), (x, a[1], a[0]), (x, b[1], b[0])]
                m.tri("prop", *(tri[::-1] if not flip else tri)[::-1], c * 0.98)
    for lo, hi, c in (((1.0, 0.6, -0.2), (1.03, 2.2, 0.55), cream * 0.8), ((1.0, 1.35, 0.95), (1.03, 1.95, 1.65), (0.13, 0.17, 0.19)), ((-1.03, 1.35, -1.0), (-1.0, 1.95, 0.9), (0.13, 0.17, 0.19)),
                     ((-0.7, 1.35, -2.24), (0.7, 1.80, -2.16), (0.13, 0.17, 0.19)), ((-1.0, 0.35, -1.9), (1.0, 0.56, 1.9), (0.20, 0.19, 0.18))):
        coloured_box(m, lo, hi, c)
    for x in (-0.95, 0.95):
        for i in range(9):
            a, b = 2 * math.pi * i / 9, 2 * math.pi * (i + 1) / 9
            painted_beam(m, (x, 0.32 + math.sin(a) * 0.24, 0.3 + math.cos(a) * 0.24), (x, 0.32 + math.sin(b) * 0.24, 0.3 + math.cos(b) * 0.24), 0.085, (0.11, 0.11, 0.11))
    painted_beam(m, (0, 0.45, -1.9), (0, 0.42, -3.3), 0.05, IRON, 0.6)
    painted_beam(m, (0, 0.42, -3.2), (0, -0.1, -3.2), 0.04, IRON, 0.6)
    for z in (-1.6, 1.6):  # an awning of faded canvas
        painted_beam(m, (3.1, -0.2, z), (3.1, 2.0, z), 0.03, GREY_WOOD, 0.8)
    m.quad("prop", (1.0, 2.35, -1.7), (1.0, 2.35, 1.7), (3.15, 2.02, 1.7), (3.15, 2.02, -1.7), (0.74, 0.47, 0.30))
    m.quad("prop", (3.15, 2.02, -1.7), (3.15, 2.02, 1.7), (1.0, 2.35, 1.7), (1.0, 2.35, -1.7), (0.50, 0.32, 0.21))
    m.write("trailer", MATERIAL, colours=True)


def build_water_tank():
    """A round steel tank on a timber stand."""
    m, zinc = Mesh(), np.array((0.62, 0.62, 0.60))
    for x in (-1.1, 1.1):
        for z in (-1.1, 1.1):
            painted_beam(m, (x * 1.12, -0.6, z * 1.12), (x, 2.8, z), 0.10, GREY_WOOD, 0.8)
        painted_beam(m, (x, 0.2, -1.2), (x, 2.6, 1.2), 0.05, GREY_WOOD, 0.75)
        painted_beam(m, (-1.2, 0.2, x), (1.2, 2.6, x), 0.05, GREY_WOOD, 0.75)
    coloured_box(m, (-1.5, 2.8, -1.5), (1.5, 2.95, 1.5), GREY_WOOD, 0.85)
    cylinder(m, 0, 0, 1.4, 2.95, 5.2, 14, zinc, (1.0, 0.90, 0.97, 0.84), 0.5)
    for y in (3.5, 4.3):
        cylinder(m, 0, 0, 1.43, y, y + 0.06, 14, np.array((0.50, 0.33, 0.22)))
    painted_beam(m, (1.3, 3.0, 0.4), (1.3, 0.0, 0.4), 0.04, IRON, 0.7)
    m.write("water_tank", MATERIAL, colours=True)


def build_stake():
    """A post with an orange band in a heap of stones: on a dry lake there is nothing else to show the way."""
    rng, m = np.random.default_rng(109), Mesh()
    painted_beam(m, (0, -0.3, 0), (0.03, 1.25, 0), 0.035, GREY_WOOD, 1.05)
    painted_beam(m, (0.025, 0.98, 0), (0.029, 1.16, 0), 0.042, (0.93, 0.42, 0.10))
    ball, faces = icosphere(0)
    for i in range(5):
        way, r = 1.257 * i, rng.uniform(0.10, 0.15)
        c = np.array((math.cos(way) * 0.17, r * 0.55, math.sin(way) * 0.17))
        pts = [c + q * r * (1.15, 0.8, 1.15) * rng.uniform(0.85, 1.1) for q in ball]
        tone = tinted(rng, (0.50, 0.42, 0.35), 0.15)
        for f in faces:
            if min(pts[k][1] for k in f) > -0.1:
                m.tri("prop", *(pts[k] for k in f), tone)
    m.write("stake", MATERIAL, colours=True)


# ------------------------------------------------------------ the far horizon
def build_horizon():
    """Bare mountains with fans of gravel at their feet: high in the north and west, low in the south, and in the east, past the last
    clay hills, the Salton Sea and the range beyond it. The colours belong to the corners of the faces."""
    rng, m, n = np.random.default_rng(110), Mesh(), 420
    ang = 2 * math.pi * np.arange(n) / n
    degrees = np.degrees(ang)  # 0 = east, 90 = south, 180 = west, 270 = north
    haze, mix = np.array((0.83, 0.76, 0.72)), lambda a, b, t: a * (1 - t[..., None]) + b * t[..., None]
    away = lambda middle: np.abs((degrees - middle + 180) % 360 - 180)
    hill = lambda middle, wide, soft: (lambda t: t * t * (3 - 2 * t))(np.clip((wide - away(middle)) / soft, 0, 1))
    north, west, south = hill(284, 74, 34), hill(196, 52, 28), hill(118, 46, 26)

    def ring(radius, ridge, count, paint, far, depth=0.18, wild=0.0, foot=-14):
        f = np.linspace(0, 1, count)[:, None]
        gully = np.stack([fbm1(rng, n, 5, 30) for _ in range(2)])
        cut = np.stack([(gully[0] * (1 - g) + gully[1] * g) * (1 - g) ** 0.6 for g in f[:, 0]])
        r = radius * (1 - depth + depth * f ** 0.75) + wild * cut + 0.003 * radius * rng.uniform(-1, 1, (count, n)) * (f > 0) * (f < 1)
        p = np.stack([np.cos(ang) * r, foot + (ridge - foot) * f, np.sin(ang) * r], -1)
        normal = np.cross(np.gradient(p, axis=0), np.roll(p, -1, 1) - np.roll(p, 1, 1))
        normal /= np.maximum(np.linalg.norm(normal, axis=-1, keepdims=True), 1e-9)
        normal *= -np.sign((normal[..., 0] * np.cos(ang) + normal[..., 2] * np.sin(ang)))[..., None]
        normal[..., 1] = np.abs(normal[..., 1])
        lit = np.maximum(normal @ SUN, 0)
        light = lit[..., None] * np.array((1.02, 0.80, 0.58)) * 1.15 + np.array((0.47, 0.47, 0.55)) * (0.75 + 0.35 * normal[..., 1:2])
        c = paint(f * np.ones((1, n)), cut) * light
        hazy = np.minimum(far + 0.20 * (1 - f) ** 2, 1.0) * np.ones((1, n))
        c = np.clip(mix(c, haze, hazy), 0, 1)
        for k in range(count - 1):
            for i in range(n):
                j = (i + 1) % n
                m.quad("ridge", p[k, i], p[k, j], p[k + 1, j], p[k + 1, i], (c[k, i], c[k, j], c[k + 1, j], c[k + 1, i]))

    def rock(shade, fan):
        def paint(up, cut):
            c = np.array(shade) * (0.95 + 0.42 * np.clip(cut * 1.8, -0.7, 0.7) + 0.10 * rng.uniform(-1, 1, up.shape))[..., None]
            return mix(c, np.array((0.92, 0.76, 0.58)) * np.ones(up.shape + (3,)), np.clip((fan + 0.10 * cut - up) * 9, 0, 1))
        return paint
    peaks = lambda base, sharp: np.clip(np.clip(1 - np.abs(1.5 * fbm1(rng, n, 2, base)), 0, 1) ** sharp * 0.80 + 0.12 + 0.24 * fbm1(rng, n, 4, base * 4), 0.05, 1.1)
    flat = np.ones(n)
    # the range beyond the sea, then the sea itself, just above the plain that lies below everything
    ring(1690, 20 + 74 * (0.5 + 0.5 * fbm1(rng, n, 3, 14)), 3, rock((0.52, 0.44, 0.47), 0.0), 0.62)
    before = len(m.tris["ridge"])
    for i in range(n):
        j = (i + 1) % n
        if away(4)[i] < 38 and away(4)[j] < 38:
            for r0, r1, t0, t1 in ((880, 1180, 0.0, 0.45), (1180, 1660, 0.45, 1.0)):
                q = [np.array((math.cos(ang[k]) * r, -5.0, math.sin(ang[k]) * r)) for k, r in ((j, r0), (i, r0), (i, r1), (j, r1))]
                tones = []
                for k, t in ((j, t0), (i, t0), (i, t1), (j, t1)):  # Blue-grey, and gold under the sun.
                    glint = math.exp(-(away(21.6)[k] / 6.0) ** 2)
                    water = np.array((0.50, 0.60, 0.68)) * (1 - t) + np.array((0.70, 0.73, 0.76)) * t
                    tones.append(np.clip(water * (1 - glint) + np.array((1.0, 0.90, 0.70)) * glint, 0, 1))
                m.quad("ridge", *q, tuple(tones))
    assert len(m.tris["ridge"]) > before
    ring(1500, 72 * np.maximum(north, np.maximum(west, south)) - 12 + (430 * north + 300 * west + 150 * south) * (0.50 + 0.50 * peaks(13, 1.15)), 14, rock((0.60, 0.47, 0.41), 0.14), 0.32, 0.18, 90)
    ring(1120, -12 * flat + 30 * np.maximum(north, np.maximum(west, south)) + (330 * north + 235 * west + 110 * south) * (0.42 + 0.58 * peaks(17, 1.15)), 15, rock((0.60, 0.45, 0.36), 0.20), 0.15, 0.24, 80)
    clay = (1 - np.maximum(north, west)) * (34 - 30 * hill(4, 50, 14) + (16 - 9 * hill(4, 50, 14)) * fbm1(rng, n, 4, 30))
    ring(760, np.maximum(clay, -13), 5, lambda up, cut: np.array((0.80, 0.63, 0.50)) * (0.95 + 0.25 * cut)[..., None], 0.08, 0.10, 20)
    m.write("horizon_california", MATERIAL, colours=True)


def build_sky():
    """An hour after sunrise: gold low in the east, rose opposite, clear above, with rows of small high clouds."""
    rng, h, w = np.random.default_rng(111), 1024, 2048
    elev = np.linspace(math.pi / 2, -math.pi / 2, h)[:, None] * np.ones((1, w))
    azim = np.ones((h, 1)) * (np.arange(w) + 0.5)[None, :] / w * 2 * math.pi  # north, east, south, west
    sun_az, sun_el = math.atan2(SUN[0], -SUN[2]), math.asin(SUN[1])
    v = np.clip(np.sin(elev), 0, 1)
    warm = ramp(v ** 0.60, [(0, (1.0, 0.80, 0.56)), (0.18, (0.99, 0.86, 0.68)), (0.45, (0.72, 0.79, 0.85)), (1, (0.26, 0.45, 0.72))])
    rose = ramp(v ** 0.60, [(0, (0.74, 0.70, 0.75)), (0.14, (0.90, 0.75, 0.74)), (0.30, (0.80, 0.79, 0.84)), (0.55, (0.50, 0.66, 0.84)), (1, (0.24, 0.43, 0.71))])
    towards = np.cos(elev) * math.cos(sun_el) * np.cos(azim - sun_az) + np.sin(elev) * math.sin(sun_el)
    t = (np.clip(0.5 + 0.5 * np.cos(azim - sun_az), 0, 1) ** 1.3)[..., None]
    sky = rose * (1 - t) + warm * t
    glow = np.clip(0.80 * np.exp((towards - 1) * 11) + 1.3 * np.exp((towards - 1) * 1100), 0, 1)[..., None]
    sky = sky * (1 - glow) + glow * np.array((1.0, 0.93, 0.76))
    # A sheet of small clouds, 1 unit above the eye, in rows like ripples in sand. It thins out towards the north.
    x, z = np.sin(azim) / np.maximum(np.tan(elev), 0.02), -np.cos(azim) / np.maximum(np.tan(elev), 0.02)

    def field(size, seed):
        g, s = np.random.default_rng(seed).random((256, 256)), 256
        a, b = x * size, z * size
        i, j = np.floor(a).astype(int), np.floor(b).astype(int)
        fa, fb = a - i, b - j
        fa, fb = fa * fa * (3 - 2 * fa), fb * fb * (3 - 2 * fb)
        return (g[i % s, j % s] * (1 - fa) + g[(i + 1) % s, j % s] * fa) * (1 - fb) + (g[i % s, (j + 1) % s] * (1 - fa) + g[(i + 1) % s, (j + 1) % s] * fa) * fb
    where = 0.6 * field(0.45, 1) + 0.4 * field(1.1, 2) + 0.10 * np.clip(z, -2, 2)
    rows = 0.5 + 0.5 * np.sin((x * 0.75 + z * 0.66) * 15 + 5 * field(1.3, 3))
    puffs = 0.45 * rows + 0.35 * field(13, 4) + 0.20 * field(29, 5)
    cloud = np.clip((where - 0.56) * 4.2, 0, 1) * np.clip((puffs - 0.40) * 4.0, 0, 1) * np.clip((elev - 0.10) * 5, 0, 1)
    lit = np.clip(0.5 + 0.5 * np.cos(azim - sun_az), 0, 1)[..., None]
    colour = np.array((0.99, 0.84, 0.78)) * (1 - lit) + np.array((1.0, 0.93, 0.80)) * lit
    a = (0.72 * cloud)[..., None]
    sky = sky * (1 - a) + colour * a
    wisps = np.clip((0.5 * field(0.30, 6) + 0.5 * field(2.2, 7) - 0.56) * 3, 0, 1) * np.clip((elev - 0.12) * 4, 0, 1)
    sky = sky * (1 - 0.35 * wisps[..., None]) + colour * 0.35 * wisps[..., None]
    sky[elev[:, 0] < 0] = (0.80, 0.68, 0.55)
    Image.fromarray((np.clip(sky, 0, 1) * 255).astype(np.uint8)).save(TEXTURES / "sky_california.png")


# --------------------------------------------------------- what the land is made of
SIZE = (1024, 704)  # Of the stage, in metres.


def build_land_map():
    """Red: the dry lake. Green: clay badlands. Blue: granite. The rest is gravel and sand."""
    s, layers = 0.5, []
    at = lambda pts: [((x + SIZE[0] / 2) * s, (z + SIZE[1] / 2) * s) for x, z in pts]
    oval = lambda x, z, a, b: [(x + math.cos(t) * a, z + math.sin(t) * b) for t in np.linspace(0, 2 * math.pi, 60)]
    mountain = [(-190, -360), (-178, -262), (-160, -218), (-96, -168), (-30, -158), (60, -178), (150, -172), (230, -190), (330, -200), (420, -176), (520, -160), (520, -360)]
    for shapes, blur in (([oval(-350, -180, 162, 142)], 3), ([oval(262, 128, 252, 226)], 9), ([mountain], 7)):
        im = Image.new("L", (int(SIZE[0] * s), int(SIZE[1] * s)))
        for shape in shapes:
            ImageDraw.Draw(im).polygon(at(shape), fill=255)
        layers.append(im.filter(ImageFilter.GaussianBlur(blur)))
    Image.merge("RGB", layers).save(TEXTURES / "land_california.png")


if __name__ == "__main__":
    build_ocotillo("ocotillo", 13, 1)
    build_ocotillo("ocotillo_far", 7, 0)
    build_cholla()
    build_barrel_cactus()
    build_creosote()
    build_brittlebush()
    build_agave()
    build_smoke_tree()
    build_palo_verde("palo_verde", 1)
    build_palo_verde("palo_verde_far", 0)
    build_fan_palm("fan_palm_tall", 112, 10.5, 0.46)
    build_fan_palm("fan_palm", 113, 5.6, 0.80)
    build_ground_flowers("sand_verbena", 114, 30, 0.62, 0.062, (0.80, 0.36, 0.70), (0.93, 0.70, 0.86), (0.30, 0.38, 0.18))
    build_ground_flowers("dune_primrose", 115, 16, 0.48, 0.105, (0.97, 0.95, 0.92), (0.95, 0.90, 0.55), (0.36, 0.42, 0.24), 4)
    build_flower("desert_sunflower", 116, 7, 0.42, 0.26, "disc", (1.0, 0.76, 0.06))
    build_radio_mast()
    build_trailer()
    build_water_tank()
    build_stake()
    build_horizon()
    build_sky()
    build_land_map()
    print("The models and textures of California are done.")
