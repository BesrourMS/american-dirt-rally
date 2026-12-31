#!/usr/bin/env python3
"""Makes the models and textures of the Texas region (needs numpy and Pillow). Nothing here is scanned or borrowed.

    python3 tools/generate_texas_assets.py

What they follow: the eastern edge of the Llano Estacado, in the Panhandle, on a late afternoon in September. On top a
plain without a hill or a tree: white caliche roads, cotton with open bolls, rust-red sorghum, grain elevators, oil pumps
and barbed wire. Below it red canyon walls with sandstone ledges, coloured shale, white gypsum and hoodoos, with mesquite,
juniper, yucca and prickly pear.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from generate_placeholder_assets import MODELS, TEXTURES, Mesh, coloured_box, fbm1, icosphere, leaf_blob, ramp, trunk
from generate_wyoming_assets import GREY_WOOD, IRON, MATERIAL, painted_beam

CONCRETE, STEEL, RUST = np.array((0.73, 0.71, 0.66)), np.array((0.60, 0.61, 0.61)), np.array((0.42, 0.20, 0.11))


def tinted(rng, colour, spread=0.1):
    return np.clip(np.array(colour) * rng.uniform(1 - spread, 1 + spread), 0, 1)


# ------------------------------------------------------------------- plants
def build_mesquite(name, level):
    """Several crooked trunks from one root and a ragged, feathery crown that hangs almost to the ground."""
    rng, m = np.random.default_rng(81), Mesh()
    bark = (0.25, 0.19, 0.15)
    for i in range(4 if level else 2):
        way = 1.57 * i + 0.4
        foot = np.array((math.cos(way) * 0.12, -0.3, math.sin(way) * 0.12))
        knee = np.array((math.cos(way) * 0.55, 0.95, math.sin(way) * 0.55))
        tip = np.array((math.cos(way + .5) * 1.0, 2.0, math.sin(way + .5) * 1.0))
        for a, b, half in ((foot, knee, 0.08), (knee, tip, 0.05)):
            before = len(m.tris.get("tree", []))
            m.beam("tree", a, b, half)
            m.tris["tree"][before:] = [(p, n, (bark,) * 3) for p, n, _ in m.tris["tree"][before:]]
    count = 11 if level else 4
    for i in range(count):
        f = (i + 0.5) / count
        way, out = 2.399963 * i, 1.55 * math.sqrt(1 - (1 - f) ** 2 * 0.95) * rng.uniform(0.8, 1.12)
        big = rng.uniform(0.50, 0.82) * (1.0 if level else 1.75)
        y = 3.05 - 1.75 * f ** 1.6 + rng.uniform(-.2, .2)
        leaf_blob(m, rng, (math.cos(way) * out, y, math.sin(way) * out), (big * 1.05, big * rng.uniform(0.62, 0.85), big * 1.05), 0, (0.15, 0.175, 0.07), (0.43, 0.48, 0.235), 0.38)
    m.write(name, MATERIAL, colours=True)


def spikes(m, rng, count, length, half, low, high, lift=0.0):
    """A ball of stiff, three-sided leaves from one root."""
    for i in range(count):
        way = 2.399963 * i
        up = 0.10 + 0.88 * (i + 0.5) / count
        lean = np.array((math.cos(way) * math.sqrt(1 - up * up), up, math.sin(way) * math.sqrt(1 - up * up)))
        side = np.cross(lean, (0.2, 1.0, 0.1))
        side /= np.linalg.norm(side)
        other = np.cross(lean, side)
        foot = np.array((0.0, lift, 0.0)) + lean * 0.05
        ring = [foot + (side * math.cos(k * 2.094) + other * math.sin(k * 2.094)) * half for k in range(3)]
        a, b = tinted(rng, low), tinted(rng, high)
        for k in range(3):
            m.tri("tree", ring[(k + 1) % 3], ring[k], foot + lean * length * rng.uniform(0.85, 1.1), (a, a, b))


def build_yucca():
    """Soapweed: a ball of grey-green daggers with the dry flower stalk of last June."""
    rng, m = np.random.default_rng(82), Mesh()
    spikes(m, rng, 34, 0.62, 0.022, (0.20, 0.25, 0.15), (0.52, 0.56, 0.38), 0.10)
    painted = len(m.tris["tree"])
    m.beam("tree", (0, 0.2, 0), (0.07, 1.35, 0.03), 0.014)
    for k in range(6):
        way = 2.1 * k
        c = np.array((0.07 * (0.6 + 0.08 * k), 0.80 + 0.10 * k, 0.02)) + np.array((math.cos(way), 0, math.sin(way))) * 0.05
        m.beam("tree", c - (0, 0.05, 0), c + (0, 0.05, 0), 0.022)
    m.tris["tree"][painted:] = [(p, n, ((0.42, 0.34, 0.23),) * 3) for p, n, _ in m.tris["tree"][painted:]]
    m.write("yucca", MATERIAL, colours=True)


def build_prickly_pear():
    """A clump of flat pads with ripe red fruit along their upper edges."""
    rng, m = np.random.default_rng(83), Mesh()
    ball, faces = icosphere(0)
    feet = [((0, 0, 0), 0, 0.0), ((0.42, 0, 0.16), 1.2, 0.5), ((-0.36, 0, 0.26), 2.3, -0.5), ((0.05, 0, -0.42), 0.6, 0.3)]
    pads = []
    for (x, y, z), turn, lean in feet:
        pads.append((np.array((x, 0.13, z)), turn, lean, 0.20))
        pads.append((np.array((x + math.sin(lean) * 0.2 * math.cos(turn), 0.38, z - math.sin(lean) * 0.2 * math.sin(turn))), turn + 0.7, lean + rng.uniform(-.4, .4), 0.17))
    for at, turn, lean, r in pads:
        c, s, cl, sl = math.cos(turn), math.sin(turn), math.cos(lean), math.sin(lean)

        def place(q):
            x, y, z = q[0] * r * 0.86, q[1] * r, q[2] * r * 0.24
            x, y = x * cl + y * sl, -x * sl + y * cl
            return at + np.array((x * c + z * s, y, -x * s + z * c))
        tone = rng.uniform(0.88, 1.12)
        for f in faces:
            pts = [place(ball[k]) for k in f]
            m.tri("tree", *pts, np.clip([np.array((0.20, 0.29, 0.13)) * tone * (0.75 + 0.55 * (ball[k][1] * 0.5 + 0.5)) for k in f], 0, 1))
        for k in (-0.75, 0.0, 0.75):
            p = place((math.sin(k), math.cos(k), 0.0))
            top = p + (p - at) / np.linalg.norm(p - at) * 0.075
            ring = [p + np.array((math.cos(j * 2.094) * 0.026, 0, math.sin(j * 2.094) * 0.026)) for j in range(3)]
            for j in range(3):
                m.tri("tree", ring[(j + 1) % 3], ring[j], top, tinted(rng, (0.55, 0.09, 0.16)))
    m.write("prickly_pear", MATERIAL, colours=True)


def boll(m, at, r, colour):
    """A tuft of cotton: a tiny pyramid with a base."""
    p = [at + np.array((math.cos(k * 2.094) * r, -r * 0.5, math.sin(k * 2.094) * r)) for k in range(3)]
    top = at + (0, r * 1.1, 0)
    for k in range(3):
        m.tri("tree", p[(k + 1) % 3], p[k], top, (colour * 0.80, colour * 0.80, colour))
    m.tri("tree", p[0], p[1], p[2], colour * 0.6)


def build_cotton_row():
    """Two metres of a row, along X, in autumn: brown leaves, white tufts."""
    rng, m = np.random.default_rng(84), Mesh()
    for i in range(4):
        x = -0.75 + 0.5 * i
        leaf_blob(m, rng, (x, 0.36, rng.uniform(-.05, .05)), (0.31, 0.32, 0.30), 0, (0.13, 0.11, 0.06), (0.30, 0.285, 0.14), 0.24)
        for k in range(9):
            way, up = 2.4 * k + i, rng.uniform(0.25, 1.0)
            out = 0.30 * math.sqrt(max(1 - (up - 0.35) ** 2 * 1.5, 0.1))
            boll(m, np.array((x + math.cos(way) * out, 0.10 + 0.60 * up, math.sin(way) * out)), rng.uniform(0.055, 0.085), tinted(rng, (0.93, 0.915, 0.86), 0.06))
    m.write("cotton_row", MATERIAL, colours=True)


def build_sorghum_row():
    """Two metres of a row of grain sorghum: a green hedge under rust-red heads."""
    rng, m = np.random.default_rng(85), Mesh()
    green, pale = np.array((0.20, 0.24, 0.10)), np.array((0.47, 0.46, 0.20))
    for i in range(10):
        x, z = -0.9 + 0.2 * i, rng.uniform(-.07, .07)
        for k in range(3):
            way, h = rng.uniform(0, 6.28), rng.uniform(0.45, 0.85)
            across = np.array((-math.sin(way), 0, math.cos(way))) * 0.06
            foot, tip = np.array((x, 0.05, z)), np.array((x + math.cos(way) * 0.34, h, z + math.sin(way) * 0.34))
            m.tri("tree", foot - across, foot + across, tip, (green, green, pale))
            m.tri("tree", foot + across, foot - across, tip, (green, green, pale))
        c, h = tinted(rng, (0.50, 0.205, 0.10), 0.14), rng.uniform(0.92, 1.12)
        ring = [np.array((x + math.cos(j * 2.094 + i) * 0.055, h, z + math.sin(j * 2.094 + i) * 0.055)) for j in range(3)]
        for j in range(3):
            m.tri("tree", ring[(j + 1) % 3], ring[j], (x, h + 0.17, z), (c, c, c * 1.15))
            m.tri("tree", ring[j], ring[(j + 1) % 3], (x, h - 0.15, z), (c * .8, c * .8, c * 0.55))
    m.write("sorghum_row", MATERIAL, colours=True)


def build_sunflower():
    """The wild kind: a branching weed with many small heads, all along the roadside."""
    rng, m = np.random.default_rng(86), Mesh()
    up = (np.array((0.0, 1.0, 0.0)),) * 3
    stem, leaf, gold = np.array((0.27, 0.32, 0.14)), np.array((0.36, 0.42, 0.18)), np.array((0.96, 0.72, 0.06))
    for i in range(9):
        way, h = 2.399963 * i, rng.uniform(0.85, 1.5)
        out = 0.14 + 0.30 * rng.random()
        top = np.array((math.cos(way) * out, h, math.sin(way) * out))
        across = np.array((-math.sin(way), 0, math.cos(way)))
        m.tri("grass", -across * 0.02, across * 0.02, top, stem, up)
        for k in range(2):
            at = top * (0.35 + 0.28 * k)
            tip = at + np.array((math.cos(way + 1.9 * k) * 0.20, 0.02, math.sin(way + 1.9 * k) * 0.20))
            m.tri("grass", at - across * 0.05, at + across * 0.05, tip, (leaf * 0.7, leaf * 0.7, leaf), up)
        # The heads look east, away from the afternoon sun, and a little up.
        face = np.array((0.80, 0.55, rng.uniform(-.35, .35)))
        face /= np.linalg.norm(face)
        u = np.cross(face, (0, 1, 0))
        u /= np.linalg.norm(u)
        v, r = np.cross(u, face), rng.uniform(0.075, 0.105)
        ring = [top + (u * math.cos(k * 0.898) + v * math.sin(k * 0.898)) * r for k in range(7)]
        mid = [top + face * 0.012 + (u * math.cos(k * 2.094) + v * math.sin(k * 2.094)) * r * 0.46 for k in range(3)]
        for k in range(7):
            m.tri("grass", top, ring[k], ring[(k + 1) % 7], (gold * 0.7, gold, gold), up)
        m.tri("grass", *mid, (0.17, 0.10, 0.05), up)
    m.write("sunflower", {"grass": ((1, 1, 1), 0, 1.0)}, colours=True)


# -------------------------------------------------------------------- rocks
def build_hoodoo(name, seed, height, foot, neck, cap, sides=11, rings=13, waist=0.55):
    """A column of soft red shale that is only still there because a block of sandstone keeps the rain off it."""
    rng, m = np.random.default_rng(seed), Mesh()
    lump = [fbm1(rng, sides, 3, 2) for _ in range(rings)]
    hard = rng.uniform(-1, 1, rings)  # Harder layers stand out as ledges.
    ups = np.concatenate([[0.0], np.sort(rng.uniform(0.04, 0.96, rings - 2)), [1.0]])
    pts = []
    for k, f in enumerate(ups):
        narrow = 1 - 0.30 * math.exp(-((f - waist) / 0.20) ** 2)
        r = (neck + (foot - neck) * (1 - f) ** 1.7) * narrow * (1 + 0.13 * hard[k])
        lean = 0.05 * height * f * f
        pts.append([np.array((math.cos(2 * math.pi * i / sides) * r * (1 + 0.20 * lump[k][i]) + lean, -0.8 + (height + 0.8) * f, math.sin(2 * math.pi * i / sides) * r * (1 + 0.20 * lump[k][i]))) for i in range(sides)])
    for k in range(rings - 1):
        f = 0.5 * (ups[k] + ups[k + 1])
        base = np.array((0.51, 0.245, 0.16)) * (1 - f) + np.array((0.60, 0.36, 0.245)) * f
        thin = ups[k + 1] - ups[k] < 0.055
        if thin and hard[k] > 0:
            base = np.array((0.78, 0.68, 0.585))  # gypsum
        elif hard[k] < -0.35:
            base = base * (0.84, 0.92, 1.05)
        for i in range(sides):
            j = (i + 1) % sides
            m.quad("prop", pts[k][j], pts[k][i], pts[k + 1][i], pts[k + 1][j], tinted(rng, base, 0.07))
    # The cap: a slab with a broken outline, wider than the neck.
    lean, sand, k = 0.05 * height, np.array((0.655, 0.475, 0.335)), 9
    out = [cap * rng.uniform(0.78, 1.15) for _ in range(k)]
    levels = [(height - 0.06, 0.80), (height + 0.16 * cap, 1.04), (height + 0.62 * cap, 1.0), (height + 0.80 * cap, 0.70)]
    slab = [[np.array((math.cos(2 * math.pi * i / k) * out[i] * s + lean, y + 0.05 * cap * math.sin(i * 1.7), math.sin(2 * math.pi * i / k) * out[i] * s * 0.86)) for i in range(k)] for y, s in levels]
    for a, (lo, hi) in enumerate(zip(slab, slab[1:])):
        for i in range(k):
            j = (i + 1) % k
            m.quad("prop", lo[j], lo[i], hi[i], hi[j], tinted(rng, sand * (0.80 + 0.12 * a), 0.07))
    for ring, flip, tone in ((slab[0], True, 0.55), (slab[-1], False, 1.12)):
        mid = sum(ring) / k
        for i in range(k):
            tri = [mid, ring[(i + 1) % k], ring[i]]
            m.tri("prop", *(tri[::-1] if flip else tri), np.clip(sand * tone, 0, 1))
    m.smooth(38)
    m.write(name, MATERIAL, colours=True)


# ------------------------------------------------------ what people put there
def cylinder(m, x, z, r, y0, y1, sides, colour, tones=None, roof=0.0):
    for i in range(sides):
        a, b = 2 * math.pi * i / sides, 2 * math.pi * (i + 1) / sides
        p, q = (x + math.cos(a) * r, z + math.sin(a) * r), (x + math.cos(b) * r, z + math.sin(b) * r)
        c = np.clip(np.array(colour) * (tones[i % len(tones)] if tones else 1), 0, 1)
        m.quad("prop", (q[0], y0, q[1]), (p[0], y0, p[1]), (p[0], y1, p[1]), (q[0], y1, q[1]), c)
        m.tri("prop", (x, y1 + roof, z), (q[0], y1, q[1]), (p[0], y1, p[1]), np.clip(np.array(colour) * 1.06, 0, 1))


def build_grain_elevator():
    """The skyscraper of every Panhandle town: a double row of concrete tubes along Z, the head house on top, steel bins beside it."""
    m, tones = Mesh(), (1.0, 0.97, 1.02, 0.95, 0.99)
    for i in range(5):
        for x in (-4.1, 4.1):
            cylinder(m, x, -16.8 + 8.4 * i, 4.2, -1.5, 33.0, 16, CONCRETE, tones)
    coloured_box(m, (-3.4, 33.0, -20.5), (3.4, 36.6, 20.5), CONCRETE, 0.93)  # gallery
    coloured_box(m, (-5.2, 33.0, -11.5), (5.2, 47.0, -3.0), CONCRETE, 0.99)  # head house
    coloured_box(m, (-5.6, 47.0, -11.9), (5.6, 47.5, -2.6), CONCRETE, 0.85)
    for y in (37.5, 41.5):
        for z in (-9.6, -7.2, -4.8):
            for s in (-1, 1):
                coloured_box(m, (s * 5.2 - 0.05, y, z - 0.5), (s * 5.2 + 0.05, y + 1.5, z + 0.5), (0.16, 0.19, 0.22))
    coloured_box(m, (8.2, -1.0, -9.0), (15.5, 7.5, 1.5), STEEL, 0.86)  # the shed where trucks tip
    coloured_box(m, (7.9, 7.5, -9.4), (15.9, 7.9, 1.9), STEEL, 0.70)
    for x in (9.0, 12.3):
        coloured_box(m, (x, 0.0, 1.45), (x + 2.6, 4.6, 1.56), (0.13, 0.12, 0.12))
    for z in (9.5, 21.5):
        cylinder(m, 14.5, z, 5.4, -1.0, 9.0, 14, STEEL, (1.0, 0.93), 2.9)
        painted_beam(m, (14.5, 11.6, z), (4.0, 34.6, 2.0), 0.35, STEEL, 0.8)
    m.write("grain_elevator", MATERIAL, colours=True)


def build_pumpjack():
    """An oil pump in four parts: the frame, the walking beam (turns about Z in its bearing), the crank and one arm (a metre long, along Y)."""
    blue, black, yellow = (0.21, 0.31, 0.36), (0.12, 0.12, 0.13), (0.76, 0.56, 0.13)
    m = Mesh()
    coloured_box(m, (-4.4, -0.6, -0.8), (2.6, 0.32, 0.8), CONCRETE, 0.78)
    for s in (-1, 1):
        painted_beam(m, (-0.95, 0.3, s * 0.72), (0.0, 4.15, s * 0.16), 0.085, blue)
        painted_beam(m, (0.95, 0.3, s * 0.72), (0.0, 4.15, s * 0.16), 0.085, blue)
        painted_beam(m, (-0.55, 1.9, s * 0.46), (0.55, 1.9, s * 0.46), 0.05, blue, 0.9)
    coloured_box(m, (-3.2, 0.32, -0.32), (-2.2, 1.95, 0.32), blue, 0.85)  # gearbox
    coloured_box(m, (-4.3, 0.32, -0.4), (-3.5, 1.15, 0.4), black, 1.4)  # motor
    painted_beam(m, (2.95, -0.6, 0), (2.95, 1.05, 0), 0.10, RUST)  # wellhead
    painted_beam(m, (2.95, 0.75, 0), (3.6, 0.75, 0), 0.055, RUST)
    m.write("pumpjack", MATERIAL, colours=True)
    m = Mesh()
    coloured_box(m, (-2.75, -0.02, -0.13), (2.45, 0.36, 0.13), blue)
    coloured_box(m, (-2.8, -0.14, -0.62), (-2.5, 0.10, 0.62), black, 1.2)
    arc = [(2.95 * math.cos(a) , 2.95 * math.sin(a) + 0.16) for a in np.linspace(-0.42, 0.36, 6)]
    for (xa, ya), (xb, yb) in zip(arc, arc[1:]):  # the horsehead
        for z, flip in ((0.15, False), (-0.15, True)):
            q = [(2.25, 0.16, z), (xa, ya, z), (xb, yb, z)]
            m.tri("prop", *(q[::-1] if flip else q), yellow)
        m.quad("prop", (xa, ya, 0.15), (xa, ya, -0.15), (xb, yb, -0.15), (xb, yb, 0.15), np.array(yellow) * 0.85)
    painted_beam(m, (2.25, 0.16, 0), (arc[0][0], arc[0][1], 0), 0.12, yellow, 0.8)
    painted_beam(m, (2.25, 0.16, 0), (arc[-1][0], arc[-1][1], 0), 0.12, yellow, 0.9)
    m.write("pumpjack_beam", MATERIAL, colours=True)
    m = Mesh()
    for s in (-1, 1):
        coloured_box(m, (-0.16, -0.95, s * 0.52 - 0.07), (0.16, 1.55, s * 0.52 + 0.07), black, 1.3)
        coloured_box(m, (-0.62, 0.75, s * 0.52 - 0.12), (0.62, 1.55, s * 0.52 + 0.12), yellow, 0.9)  # counterweight, opposite the arms
    painted_beam(m, (0, 0, -0.6), (0, 0, 0.6), 0.10, black, 1.2)
    m.write("pumpjack_crank", MATERIAL, colours=True)
    m = Mesh()
    painted_beam(m, (0, 0, 0), (0, 1, 0), 0.05, black, 1.5)
    m.write("pumpjack_arm", MATERIAL, colours=True)


def build_power_pole():
    """A pole with a crossarm, and three wires that sag to the next one, 42 m along X."""
    m, wire = Mesh(), (0.17, 0.17, 0.18)
    painted_beam(m, (0, -1.5, 0), (0, 9.6, 0), 0.13, GREY_WOOD, 0.72)
    painted_beam(m, (0, 8.9, -1.15), (0, 8.9, 1.15), 0.06, GREY_WOOD, 0.8)
    for s in (-1, 1):
        painted_beam(m, (0, 8.1, 0), (0, 8.85, s * 0.75), 0.022, IRON, 0.7)
    for y, z in ((9.02, -1.05), (9.68, 0.0), (9.02, 1.05)):
        coloured_box(m, (-0.05, y - 0.08, z - 0.05), (0.05, y + 0.12, z + 0.05), (0.40, 0.26, 0.20))
        points = [(42.0 * f, y + 0.12 - 0.85 * (1 - (2 * f - 1) ** 2), z) for f in np.linspace(0, 1, 9)]
        for a, b in zip(points, points[1:]):
            painted_beam(m, a, b, 0.016, wire)
    m.write("power_pole", MATERIAL, colours=True)


def build_wire_fence():
    """One 3 m bay along +X: a crooked cedar post and four strands of barbed wire."""
    rng, m = np.random.default_rng(87), Mesh()
    painted_beam(m, (0, -0.6, 0), (0.03, 1.28, 0.03), 0.055, GREY_WOOD, 0.80)
    painted_beam(m, (1.5, 0.12, 0), (1.52, 1.18, 0), 0.016, RUST, 1.1)
    for y in (0.32, 0.58, 0.84, 1.10):  # Flat ribbons: at the speed one passes them, nobody sees the difference.
        q = [(0, y - 0.009, 0.05), (3.0, y - 0.009, 0.05), (3.0, y + 0.009, 0.05), (0, y + 0.009, 0.05)]
        m.quad("prop", *q, STEEL * 0.62)
        m.quad("prop", *q[::-1], STEEL * 0.62)
    m.write("wire_fence", MATERIAL, colours=True)


def build_pipe_gate():
    """A gate of welded pipe between two old drill stems, closed, with barbed wire on both sides. Along X."""
    m = Mesh()
    for s in (-1, 1):
        painted_beam(m, (s * 4.4, -1.0, 0), (s * 4.4, 2.1, 0), 0.11, RUST)
        painted_beam(m, (s * 7.4, -1.0, 0), (s * 7.4, 1.6, 0), 0.09, RUST, 0.9)
        painted_beam(m, (s * 4.4, 1.7, 0), (s * 7.4, 0.3, 0), 0.04, RUST, 0.9)
        painted_beam(m, (s * 4.4, 1.5, 0), (s * 7.4, 1.5, 0), 0.05, RUST, 0.95)
        for i in range(3):
            x0, x1 = s * (7.4 + 3 * i), s * (7.4 + 3 * (i + 1))
            painted_beam(m, (x1, -1.0, 0), (x1, 1.28, 0), 0.055, GREY_WOOD, 0.8)
            for y in (0.32, 0.58, 0.84, 1.10):
                painted_beam(m, (x0, y, 0), (x1, y, 0), 0.0085, STEEL, 0.62)
        for y in (0.30, 0.58, 0.86, 1.14, 1.42):
            painted_beam(m, (s * 0.08, y, 0), (s * 4.25, y, 0), 0.026, STEEL, 0.92)
        for x in (0.08, 2.1, 4.25):
            painted_beam(m, (s * x, 0.26, 0), (s * x, 1.46, 0), 0.030, STEEL, 0.85)
    m.write("pipe_gate", MATERIAL, colours=True)


def build_cotton_module():
    """Ten metres of pressed cotton under a tarpaulin, waiting at the edge of the field for the gin's truck. Along X."""
    rng, m = np.random.default_rng(88), Mesh()
    outline = [(-1.22, 0.0), (-1.18, 1.9), (-0.85, 2.55), (0.85, 2.55), (1.18, 1.9), (1.22, 0.0)]
    n = 8
    for i in range(n):
        x0, x1 = -5 + 10 * i / n, -5 + 10 * (i + 1) / n
        for k, ((za, ya), (zb, yb)) in enumerate(zip(outline, outline[1:])):
            c = tinted(rng, (0.13, 0.27, 0.47), 0.07) if 1 <= k <= 3 else tinted(rng, (0.80, 0.775, 0.715), 0.05)
            m.quad("prop", (x0, ya, za), (x1, ya, za), (x1, yb, zb), (x0, yb, zb), c)
    for x, flip in ((-5, True), (5, False)):
        for (za, ya), (zb, yb) in zip(outline, outline[1:]):
            tri = [(x, 0, 0), (x, yb, zb), (x, ya, za)]
            m.tri("prop", *(tri[::-1] if flip else tri), tinted(rng, (0.80, 0.775, 0.715), 0.05))
    m.write("cotton_module", MATERIAL, colours=True)


def build_center_pivot():
    """An irrigation machine that walks in circles: a pipe 3.8 m up on towers with two wheels each, 38 m apart. Along X from its pivot."""
    m, zinc, spans, long = Mesh(), (0.70, 0.71, 0.71), 4, 38.0
    for x, z in ((-1.3, -1.3), (1.3, -1.3), (1.3, 1.3), (-1.3, 1.3)):
        painted_beam(m, (x, -0.4, z), (x * 0.2, 4.1, z * 0.2), 0.05, zinc)
    painted_beam(m, (0, -0.4, 0), (0, 4.3, 0), 0.10, zinc, 0.9)
    for s in range(spans):
        x0, x1, n = s * long, (s + 1) * long, 7
        bow = [4.0 + 0.75 * math.sin(math.pi * i / n) for i in range(n + 1)]
        at = [x0 + (x1 - x0) * i / n for i in range(n + 1)]
        for i in range(n):
            painted_beam(m, (at[i], bow[i], 0), (at[i + 1], bow[i + 1], 0), 0.085, zinc)
            low0, low1 = 4.0 - 0.75 * math.sin(math.pi * i / n), 4.0 - 0.75 * math.sin(math.pi * (i + 1) / n)
            painted_beam(m, (at[i], low0, 0), (at[i + 1], low1, 0), 0.022, zinc, 0.8)
            if i:
                for z in (-0.55, 0.55):
                    painted_beam(m, (at[i], bow[i], 0), (at[i], low0, z * 0.6), 0.02, zinc, 0.8)
                painted_beam(m, (at[i], bow[i], 0.25), (at[i], 1.35, 0.25), 0.014, (0.16, 0.16, 0.17))  # drop hose
        for z in (-2.1, 2.1):
            painted_beam(m, (x1, 4.0, 0), (x1, 0.65, z), 0.05, zinc)
            for i in range(10):
                a, b = 2 * math.pi * i / 10, 2 * math.pi * (i + 1) / 10
                painted_beam(m, (x1, 0.62 + math.sin(a) * 0.55, z + math.cos(a) * 0.55), (x1, 0.62 + math.sin(b) * 0.55, z + math.cos(b) * 0.55), 0.11, (0.13, 0.13, 0.13))
        painted_beam(m, (x1, 0.65, -2.1), (x1, 0.65, 2.1), 0.05, zinc, 0.9)
    m.write("center_pivot", MATERIAL, colours=True)


# ----------------------------------------------------------------- the sky
def blur(image, radius):
    """Close to a Gaussian blur, for one channel: three running means each way. Outside the image is 0."""
    r = max(int(radius * 0.98 + 0.5), 1)
    for _ in range(3):
        for axis in (0, 1):
            pad = [(r + 1, r) if k == axis else (0, 0) for k in (0, 1)]
            total = np.cumsum(np.pad(image, pad), axis=axis, dtype=np.float64)
            size = image.shape[axis]
            image = (np.take(total, np.arange(2 * r + 1, 2 * r + 1 + size), axis) - np.take(total, np.arange(0, size), axis)) / (2 * r + 1)
    return image


class Clouds:
    """Paints clouds onto a picture of the whole sky that reads north, east, south, west from left to right."""

    def __init__(self, sky, rng, haze=(0.80, 0.79, 0.80), sun=(1.06, 0.92, 0.68), shade=(0.50, 0.52, 0.66), light=(-0.50, 0.42, 0.76)):
        self.sky, self.rng, self.haze = sky, rng, np.array(haze)
        self.sun, self.shade, self.light = np.array(sun), np.array(shade), np.array(light)
        self.down = sky.shape[0] / math.pi  # pixels per radian

    def puff(self, cx, cy, rx, ry, bright, dark, alpha=1.0, soft=0.10, floor=None, hazy=0.0, light=(-0.25, 0.80)):
        sky, (h, w) = self.sky, self.sky.shape[:2]
        ys, xs = np.arange(max(int(cy - ry - 1), 0), min(int(cy + ry + 2), h // 2 + 2)), np.arange(int(cx - rx - 1), int(cx + rx + 2))
        if not len(ys):
            return
        dx, dy = (xs[None, :] - cx) / rx, (cy - ys[:, None]) / ry
        d = np.sqrt(dx * dx + dy * dy)
        a = np.clip((1 - d) / max(1.4 / ry, soft), 0, 1) * alpha
        if floor is not None:
            a = a * np.clip((floor - ys[:, None]) / 5.0 + 0.5, 0, 1)
        tone = np.clip(0.5 + 0.62 * (dx * light[0] + dy * light[1]) + 0.10 * (1 - d), 0, 1)[..., None]
        c = (np.array(dark) * (1 - tone) + np.array(bright) * tone) * (1 - hazy) + self.haze * hazy
        a = a[..., None]
        block = sky[ys[:, None], xs[None, :] % w]
        sky[ys[:, None], xs[None, :] % w] = block * (1 - a) + c * a

    def heap(self, cx, foot, size, balls, hazy, tall):
        """A cloud made of balls with smaller balls growing on them, lit like a solid thing: that gives the cauliflower look."""
        sky, rng, (h, w) = self.sky, self.rng, self.sky.shape[:2]
        fine, wide, high_ = 3, 1.7, max(y + r for _, y, _, r in balls) + 0.25
        n, k = int(2 * wide * size * fine), int((high_ + 0.1) * size * fine)
        depth = np.full((k, n), -9.0)
        grown = list(balls)
        young = balls
        for ratio, sprouts in ((0.52, 7), (0.50, 7), (0.50, 5)):
            older, young = young, []
            for x, y, z, r in older:
                for _ in range(sprouts):  # Anywhere on the side that faces us, and mostly upwards.
                    way = rng.normal(0, 1, 3) + (0, 0.7, 0.5)
                    way = way / np.linalg.norm(way) * (1, 1, np.sign(way[2]))
                    young.append((x + way[0] * r * 0.80, y + way[1] * r * 0.80, z + way[2] * r * 0.80, r * ratio * rng.uniform(0.65, 1.2)))
            grown += young
        px = size * fine
        for x, y, z, r in grown:
            col, row, rad = (x + wide) * px, k - (y + 0.05) * px, r * px
            i0, i1, j0, j1 = max(int(row - rad), 0), min(int(row + rad + 2), k), max(int(col - rad), 0), min(int(col + rad + 2), n)
            if i0 >= i1 or j0 >= j1:
                continue
            d2 = ((np.arange(j0, j1)[None, :] - col) ** 2 + (np.arange(i0, i1)[:, None] - row) ** 2) / rad ** 2
            front = np.where(d2 < 1, z + np.sqrt(np.clip(1 - d2, 0, 1)) * r, -9.0)
            depth[i0:i1, j0:j1] = np.maximum(depth[i0:i1, j0:j1], front)
        there = (depth > -8).astype(np.float32)
        there[int(k - 0.05 * px):] = 0  # A flat foot.
        z = np.where(depth > -8, depth, 0.0).astype(np.float32)
        total = np.zeros((k, n, 3), np.float32)
        for scale, weight in ((0.030, 0.40), (0.075, 0.35), (0.18, 0.25)):  # Fine folds and large bulges both count.
            r = scale * px
            smooth = blur(z, r) / np.maximum(blur(there, r), 0.05)
            dy, dx = np.gradient(smooth)
            normal = np.stack([-dx * px, dy * px, np.ones_like(dx)], -1)
            total += weight * normal / np.linalg.norm(normal, axis=-1, keepdims=True)
        folds = np.clip((z - blur(z, 0.09 * px) / np.maximum(blur(there, 0.09 * px), 0.05)) * 3.2, -0.5, 0.35)
        lit = np.clip(total @ self.light, 0, 1)
        up = np.clip((k - np.arange(k)[:, None]) / (tall * fine), 0, 1)
        sun = self.sun * (0.50 + 0.50 * np.clip(up * 1.8, 0, 1))[..., None]
        shade = self.shade * (0.80 + 0.35 * up)[..., None]
        c = shade * 0.74 + sun * (0.60 * lit ** 1.4 + 0.42 * folds * lit)[..., None]
        alpha = np.clip(blur(there, 0.010 * px + 0.8) * 1.25 - 0.12, 0, 1)
        c = np.where(there[..., None] > 0, c, 0)
        spread_ = blur(there, 2.0)
        c = np.stack([blur(c[..., q], 2.0) / np.maximum(spread_, 0.02) for q in range(3)], -1)
        small = lambda im: np.asarray(Image.fromarray(im.astype(np.float32), "F").resize((n // fine, k // fine), Image.BOX))
        a_, c_ = small(alpha)[..., None], np.stack([small(c[..., q]) for q in range(3)], -1)
        c_ = np.clip(c_, 0, 1) * (1 - hazy) + self.haze * hazy
        ys, xs = int(foot + 0.05 * size) - k // fine + np.arange(k // fine), (int(cx - wide * size) + np.arange(n // fine)) % w
        keep = (ys >= 0) & (ys < h)
        block = sky[ys[keep][:, None], xs[None, :]]
        sky[ys[keep][:, None], xs[None, :]] = block * (1 - a_[keep]) + c_[keep] * a_[keep]


def build_sky():
    """Late sun in the south-west, and in the east, far away over the lower plains, the thunderheads of the afternoon.

    Read from left to right the picture goes north, east, south, west.
    """
    rng, h, w = np.random.default_rng(89), 1024, 2048
    elev = np.linspace(math.pi / 2, -math.pi / 2, h)[:, None] * np.ones((1, w))
    azim = np.ones((h, 1)) * (np.arange(w) + 0.5)[None, :] / w * 2 * math.pi
    sun_az, sun_el = math.radians(230), math.radians(24)
    v = np.clip(np.sin(elev), 0, 1)
    cool = ramp(v ** 0.60, [(0, (0.80, 0.79, 0.80)), (0.16, (0.70, 0.77, 0.86)), (0.46, (0.42, 0.60, 0.84)), (1, (0.17, 0.34, 0.65))])
    warm = ramp(v ** 0.60, [(0, (0.98, 0.84, 0.62)), (0.20, (0.95, 0.87, 0.74)), (0.50, (0.60, 0.71, 0.85)), (1, (0.18, 0.35, 0.65))])
    towards = np.cos(elev) * math.cos(sun_el) * np.cos(azim - sun_az) + np.sin(elev) * math.sin(sun_el)
    t = (np.clip(0.5 + 0.5 * np.cos(azim - sun_az), 0, 1) ** 1.6)[..., None]
    sky = (cool * (1 - t) + warm * t).astype(np.float32)
    glow = np.clip(0.72 * np.exp((towards - 1) * 16) + 1.2 * np.exp((towards - 1) * 900), 0, 1)[..., None]
    sky = sky * (1 - glow) + glow * np.array((1.0, 0.94, 0.80))
    clouds = Clouds(sky, rng)
    down, puff, heap = clouds.down, clouds.puff, clouds.heap

    def thunderhead(degrees, wide, base, top, spread, hazy, count):
        """A heap of puffs, small ones sprouting from the big ones, under an anvil that the wind draws out to the north."""
        cx, foot, head = degrees / 360 * w, h / 2 - math.radians(base) * down, h / 2 - math.radians(top) * down
        half, tall = math.radians(wide) * down * 0.5, foot - head
        cream = np.array((0.99, 0.925, 0.835))
        for k in range(60):  # rain
            x = cx + rng.normal(0.1, 0.30) * half
            for y in np.arange(foot - 6, h / 2 + 2, 3):
                puff(x + (y - foot) * 0.16, y, half * 0.16, 7, (0.60, 0.61, 0.68), (0.53, 0.55, 0.65), 0.045, 1.0, hazy=hazy)
        def veil(times, dense):  # the anvil: thick over the tower, thin at its ends
            for _ in times:
                u = rng.uniform(-1, 1)
                thick = (1 - abs(u)) ** 1.5
                x = cx + (u - 0.16 * (1 - abs(u))) * half * spread
                y = head + tall * (0.02 + 0.05 * abs(u) + (0.02 + 0.19 * thick) * rng.random())
                r = half * rng.uniform(0.10, 0.24) * (0.45 + 0.9 * thick)
                low_ = np.clip((y - head) / (tall * 0.22), 0, 1)
                bright = cream * (1 - low_) + np.array((0.78, 0.735, 0.78)) * low_
                puff(x, y, r * 2.8, max(r * 0.28, 1.5), bright, bright * (0.88, 0.87, 0.91), (0.05 + 0.30 * thick) * dense, 0.95, hazy=min(hazy + 0.12 * abs(u), 1))
        veil(range(620), 1.0)
        heaps = []
        for level, reach, many, r in ((0.10, 0.92, count, 0.27), (0.30, 0.66, count - 3, 0.27), (0.50, 0.40, max(count // 2, 2), 0.25), (0.70, 0.22, 2, 0.24), (0.84, 0.10, 2, 0.22)):
            for i in range(many):
                x = reach * (2 * (i + 0.5) / many - 1) + rng.normal(0, 0.05)
                heaps.append((x, (level + rng.uniform(-.05, .05)) * tall / half, rng.uniform(-.15, .15) - 0.2 * abs(x), r * rng.uniform(0.75, 1.15)))
        heap(cx, foot, half, heaps, hazy, tall)
        veil(range(140), 0.45)

    thunderhead(48, 10, 1.0, 11, 3.0, 0.45, 6)
    thunderhead(133, 9, 0.9, 8.5, 3.0, 0.52, 6)
    thunderhead(88, 30, 1.6, 26, 3.0, 0.10, 9)
    # a few thin streaks high up, and small flat clouds left over from noon
    for _ in range(26):
        x, y, long = rng.random() * w, h / 2 - math.radians(rng.uniform(34, 66)) * down, rng.uniform(60, 190)
        for k in range(26):
            f = rng.uniform(-1, 1)
            puff(x + f * long, y + f * long * 0.10 + rng.normal(0, 3), long * 0.30 * (1 - 0.6 * abs(f)), rng.uniform(1.5, 4.5), (0.95, 0.92, 0.89), (0.87, 0.87, 0.90), 0.10, 1.0)
    for _ in range(46):
        far = rng.random() ** 0.6
        el, x = 3.5 + 20 * (1 - far) ** 1.5, rng.random() * w
        if 40 < x / w * 360 < 140:
            continue
        size, y = (10 + 46 * (1 - far)) * rng.uniform(0.6, 1.2), h / 2 - math.radians(el) * down
        heap(x, y, size, [(rng.normal(0, 0.5), rng.uniform(0.02, 0.10), 0.0, rng.uniform(0.10, 0.24)) for _ in range(9)], 0.15 + 0.40 * far, size * 0.6)
    sky[elev[:, 0] < 0] = (0.70, 0.62, 0.51)
    Image.fromarray((np.clip(sky, 0, 1) * 255).astype(np.uint8)).save(TEXTURES / "sky_texas.png")


# --------------------------------------------------------- what the land is made of
SIZE = (1024, 704)  # Of the stage, in metres.
COTTON = [(-512, 188, -202, 298), (-512, 326, -196, 352), (-164, -286, 126, -224), (166, -352, 512, -208)]  # x and z of two corners
SORGHUM = [(-164, 180, 44, 298), (-512, -352, -196, -214)]
PLOUGHED = [(86, 182, 512, 352), (-164, -352, 124, -310)]


def build_land_map():
    """Red: ploughed. Green: cotton. Blue: sorghum. The rest is short grass; canyon walls colour themselves, by height."""
    layers = []
    for fields in (PLOUGHED, COTTON, SORGHUM):
        im = Image.new("L", SIZE)
        for x0, z0, x1, z1 in fields:
            ImageDraw.Draw(im).rectangle((x0 + SIZE[0] / 2, z0 + SIZE[1] / 2, x1 + SIZE[0] / 2 - 1, z1 + SIZE[1] / 2 - 1), fill=255)
        layers.append(im.filter(ImageFilter.GaussianBlur(0.8)))
    Image.merge("RGB", layers).save(TEXTURES / "land_texas.png")


if __name__ == "__main__":
    build_mesquite("mesquite", 1)
    build_mesquite("mesquite_far", 0)
    build_yucca()
    build_prickly_pear()
    build_cotton_row()
    build_sorghum_row()
    build_sunflower()
    build_hoodoo("hoodoo_a", 91, 8.2, 2.9, 1.25, 2.0)
    build_hoodoo("hoodoo_b", 94, 4.6, 2.3, 0.85, 1.45, 11, 12, 0.72)
    build_hoodoo("hoodoo_c", 95, 1.7, 1.15, 0.55, 0.85, 9, 8, 0.8)
    build_grain_elevator()
    build_pumpjack()
    build_power_pole()
    build_wire_fence()
    build_pipe_gate()
    build_cotton_module()
    build_center_pivot()
    build_sky()
    build_land_map()
    print("The models and textures of Texas are done.")
