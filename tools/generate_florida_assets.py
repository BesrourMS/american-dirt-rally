#!/usr/bin/env python3
"""Makes the models and textures of the Florida region (needs numpy and Pillow). Nothing here is scanned or borrowed.

    python3 tools/generate_florida_assets.py

What they follow: Big Cypress country west of Miami on a summer afternoon in the wet season. Land so flat that a hand's breadth
of height decides what grows: bald cypress with swollen feet in the deepest water, dwarf cypress and sawgrass on the flooded marl,
slash pine and saw palmetto where the limestone stands higher, and islands of broad-leaved trees and cabbage palms. A canal with a
road on its spoil, the bed of an old logging railway, a hunting camp on stilts, and the thunderheads that build up every day.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from generate_california_assets import tube
from generate_colorado_assets import planks
from generate_placeholder_assets import TEXTURES, Mesh, coloured_box, icosphere, leaf_blob, ramp
from generate_texas_assets import RUST, STEEL, Clouds, cylinder, tinted
from generate_wyoming_assets import GREY_WOOD, IRON, MATERIAL, build_flower, painted_beam

SUN = np.array((-0.80, 0.52, 0.30))  # Towards the sun; keep in step with the Sun node in the stage.
SUN = SUN / np.linalg.norm(SUN)
TAU = 2 * math.pi
GOLDEN = 2.399963  # The angle by which plants turn from one leaf to the next.
UP = (np.array((0.0, 1.0, 0.0)),) * 3


def lathe(m, rings, sides, colour, flute=0.0, lean=(0.0, 0.0), rng=None):
    """A trunk from rings of (height, radius, tone). `flute` folds its foot into buttresses, which fade out upwards."""
    top = rings[-1][0]

    def ring(y, r):
        fold = flute * max(0.0, 1 - max(y, 0) / (top * 0.22)) ** 1.5
        off = np.array((lean[0], 0, lean[1])) * (max(y, 0) / top) ** 2
        return [np.array((math.cos(TAU * i / sides), 0, math.sin(TAU * i / sides))) * r * (1 + (fold if i % 2 else -fold)) + (0, y, 0) + off for i in range(sides)]
    for (y0, r0, t0), (y1, r1, t1) in zip(rings, rings[1:]):
        a, b = ring(y0, r0), ring(y1, r1)
        for i in range(sides):
            j, grain = (i + 1) % sides, (1.10 if i % 2 else 0.88) * (rng.uniform(0.94, 1.06) if rng else 1)
            low, high = (np.clip(np.array(colour) * t * grain, 0, 1) for t in (t0, t1))
            m.quad("tree", a[j], a[i], b[i], b[j], (low, low, high, high))


def air_plant(m, rng, at, size, leaves=5):
    """A tuft of stiff grey-green leaves that lives on a tree without harming it."""
    green = tinted(rng, (0.42, 0.47, 0.33) if rng.random() < 0.75 else (0.52, 0.30, 0.22), 0.12)
    for i in range(leaves):
        way = GOLDEN * i + at[1]
        d = np.array((math.cos(way), rng.uniform(0.7, 1.4), math.sin(way)))
        tube(m, at, np.array(at) + d / np.linalg.norm(d) * size * rng.uniform(0.8, 1.2), size * 0.10, 0, green * 0.6, green)


def moss(m, rng, at, long):
    """A beard of Spanish moss."""
    grey = tinted(rng, (0.50, 0.52, 0.44), 0.08)
    for way in rng.uniform(0, math.pi) + np.array((0.0, 1.57)):
        d = np.array((math.cos(way), 0, math.sin(way))) * long * 0.13
        tip = np.array(at) + (rng.uniform(-.08, .08), -long, rng.uniform(-.08, .08))
        m.tri("tree", at - d, at + d, tip, (grey, grey, grey * 0.72))
        m.tri("tree", at + d, at - d, tip, (grey * 0.9, grey * 0.9, grey * 0.66))


def spray(m, rng, at, radii, count, dark, lite, wide=1.0):
    """Loose foliage: pointed sprigs that stand out of one spot in all directions, dark inside and light at their tips."""
    dark, lite, radii = np.array(dark), np.array(lite), np.array(radii, float)
    for i in range(count):
        up = 1 - 1.7 * (i + 0.5) / count
        way = GOLDEN * i + rng.uniform(-0.35, 0.35)
        d = np.array((math.cos(way) * math.sqrt(1 - up * up), up, math.sin(way) * math.sqrt(1 - up * up)))
        side = np.cross(d, rng.normal(0, 1, 3) + (0, 1.5, 0))
        side = side / max(np.linalg.norm(side), 1e-6) * rng.uniform(0.13, 0.21) * wide
        root, tip = np.array(at) + d * radii * rng.uniform(0.10, 0.40), np.array(at) + d * radii * rng.uniform(0.75, 1.25)
        tone = rng.uniform(0.80, 1.18) * (0.88 + 0.16 * up)
        a, b = np.clip((dark * 0.55 + lite * 0.45) * tone, 0, 1), np.clip(lite * tone * 1.12, 0, 1)
        m.tri("tree", root - side * radii, root + side * radii, tip, (a, a, b))
        m.tri("tree", root + side * radii, root - side * radii, tip, (a * 0.85, a * 0.85, b * 0.85))


# ------------------------------------------------------------------- cypress
BARK = np.array((0.50, 0.46, 0.41))
FEATHER = ((0.105, 0.145, 0.055), (0.43, 0.52, 0.225))


def build_cypress(name, seed, height, level):
    """Bald cypress: a foot swollen into buttresses, a tall pale trunk and a flat, open crown of feathery leaves. The dark
    band shows how high the water stands in most summers."""
    rng, m = np.random.default_rng(seed), Mesh()
    f, lean = height / 15.0, rng.uniform(-0.5, 0.5, 2)
    rings = [(-1.0, 1.12 * f, 0.42), (0.35, 0.92 * f, 0.44), (0.75, 0.80 * f, 0.72), (1.7 * f, 0.50 * f, 0.90), (4.0 * f, 0.34 * f, 1.0), (height * 0.93, 0.13 * f, 1.08)]
    if level:
        lathe(m, rings, 10, BARK, 0.24, lean, rng)
    else:
        lathe(m, [rings[0], rings[2], rings[3], rings[5]], 5, BARK, 0.0, lean)
    axis = lambda y: np.array((lean[0] * (y / height) ** 2, y, lean[1] * (y / height) ** 2))
    count = 14 if level else 7
    for i in range(count):
        t = (i + 0.5) / count
        y = height * (0.52 + 0.46 * t)
        way, out = GOLDEN * i + seed, f * (2.9 - 1.2 * t + rng.uniform(-.5, .5)) * (0.75 if i % 3 == 2 else 1.0)
        tip = axis(y) + np.array((math.cos(way) * out, f * rng.uniform(0.2, 0.7), math.sin(way) * out))
        big = f * rng.uniform(0.95, 1.35) * (1.0 if level else 1.45)
        if not level:
            spray(m, rng, axis(y) + (tip - axis(y)) * 0.7, (big * 1.40, big * 0.80, big * 1.40), 9, *FEATHER, 2.9)
        else:
            tube(m, axis(y - 0.3 * f), tip, 0.07 * f, 0.025 * f, BARK * 0.80, BARK * 0.95)
            spray(m, rng, tip, (big * 1.15, big * 0.62, big * 1.15), 25, *FEATHER)
            spray(m, rng, axis(y) + (tip - axis(y)) * 0.5 + (0, 0.25 * f, 0), (big, big * 0.56, big), 17, *FEATHER)
            if i % 3 == 0:
                moss(m, rng, axis(y) + (tip - axis(y)) * 0.8, f * rng.uniform(0.9, 1.7))
    if level:
        for i in range(6):
            y, way = height * rng.uniform(0.16, 0.62), rng.uniform(0, TAU)
            r = 0.30 * f * (1 - 0.5 * y / height)
            air_plant(m, rng, axis(y) + np.array((math.cos(way) * r, 0, math.sin(way) * r)), rng.uniform(0.35, 0.6))
    m.write(name, MATERIAL, colours=True)


def build_dwarf_cypress(name, seed, level):
    """The stunted form on thin soil: often more than a century old, and still no higher than a man can reach with a stick."""
    rng, m = np.random.default_rng(seed), Mesh()
    pale, height, lean = np.array((0.63, 0.60, 0.55)), 4.2, rng.uniform(-0.35, 0.35, 2)
    rings = [(-0.4, 0.36, 0.50), (0.18, 0.27, 0.62), (0.7, 0.13, 0.92), (height, 0.03, 1.05)]
    lathe(m, rings if level else [rings[0], rings[2], rings[3]], 6 if level else 3, pale, 0.18 if level else 0.0, lean)
    count = 9 if level else 3
    for i in range(count):
        t = (i + 0.3) / count
        y, way = height * (0.42 + 0.56 * t), GOLDEN * i + seed
        out = (1.15 - 0.75 * t) * rng.uniform(0.7, 1.2)
        root = np.array((lean[0] * (y / height) ** 2, y, lean[1] * (y / height) ** 2))
        tip = root + (math.cos(way) * out, rng.uniform(0.1, 0.4), math.sin(way) * out)
        if level:
            tube(m, root, tip, 0.03, 0.01, pale * 0.8, pale)
        big = rng.uniform(0.26, 0.42) * (1.0 if level else 1.9)
        if level:
            spray(m, rng, tip, (big * 1.45, big * 1.0, big * 1.45), 14, (0.17, 0.21, 0.09), (0.50, 0.57, 0.28))
        else:
            leaf_blob(m, rng, tip, (big * 1.2, big * 0.72, big * 1.2), 0, (0.17, 0.21, 0.09), (0.50, 0.57, 0.28), 0.40)
        if level and i % 4 == 1:
            air_plant(m, rng, root + (tip - root) * 0.3, 0.26)
    m.write(name, MATERIAL, colours=True)


def build_cypress_knees():
    """What grows up from the roots around a cypress. Nobody knows for certain what they are good for."""
    rng, m = np.random.default_rng(203), Mesh()
    for i in range(9):
        way, out = GOLDEN * i, 0.25 + 0.95 * math.sqrt(i / 9)
        c, h, r = np.array((math.cos(way) * out, 0, math.sin(way) * out)), rng.uniform(0.35, 1.05), rng.uniform(0.10, 0.17)
        lean = np.array((rng.uniform(-.07, .07), 0, rng.uniform(-.07, .07)))
        tone, k = tinted(rng, BARK * (0.86, 0.79, 0.73), 0.10), 5
        ring = lambda y, q: [c + lean * y + np.array((math.cos(TAU * j / k) * q, y, math.sin(TAU * j / k) * q)) for j in range(k)]
        a, b, top = ring(-0.4, r * 1.5), ring(h * 0.82, r * 0.62), c + lean * h + (0, h, 0)
        for j in range(k):
            n = (j + 1) % k
            m.quad("tree", a[n], a[j], b[j], b[n], (tone * 0.42, tone * 0.42, tone, tone))
            m.tri("tree", b[n], b[j], top, (tone, tone, tone * 1.2))
    m.write("cypress_knees", MATERIAL, colours=True)


def build_stump():
    """What the loggers of the 1940s and 50s left of the big ones: cut above the swell, and hollow by now."""
    rng, m, k = np.random.default_rng(204), Mesh(), 12
    grey = np.array((0.44, 0.40, 0.35))
    fold = lambda i, r, deep: r * (1 + (deep if i % 2 else -deep))
    ring = lambda y, r, deep: [np.array((math.cos(TAU * i / k) * fold(i, r, deep), y + (0.10 * math.sin(i * 2.1) if y > 1 else 0), math.sin(TAU * i / k) * fold(i, r, deep))) for i in range(k)]
    a, b, c, d = ring(-1.0, 1.35, 0.20), ring(0.7, 0.98, 0.16), ring(1.75, 0.72, 0.07), ring(1.70, 0.42, 0.05)
    e = ring(0.6, 0.36, 0.0)
    for i in range(k):
        j, g = (i + 1) % k, rng.uniform(0.85, 1.1)
        m.quad("tree", a[j], a[i], b[i], b[j], (grey * 0.42 * g,) * 2 + (grey * 0.85 * g,) * 2)
        m.quad("tree", b[j], b[i], c[i], c[j], (grey * 0.85 * g,) * 2 + (grey * 1.1 * g,) * 2)
        m.quad("tree", c[j], c[i], d[i], d[j], (grey * 1.25,) * 4)
        m.quad("tree", d[j], d[i], e[i], e[j], (grey * 0.45,) * 2 + (grey * 0.15,) * 2)
    for i in range(3):
        way = 2.0 * i
        air_plant(m, rng, np.array((math.cos(way) * 0.62, 1.72, math.sin(way) * 0.62)), 0.45, 6)
    m.write("cypress_stump", MATERIAL, colours=True)


# -------------------------------------------------------- pines and palms
def build_slash_pine(name, seed, height, level):
    """South Florida slash pine: a long bare trunk in orange-brown plates and an open crown of long needles."""
    rng, m = np.random.default_rng(seed), Mesh()
    bark, lean = np.array((0.50, 0.365, 0.285)), rng.uniform(-0.7, 0.7, 2)
    rings = [(-0.5, 0.27, 0.42), (1.6, 0.21, 0.62), (4.5, 0.18, 1.0), (height * 0.95, 0.06, 1.12)]  # Blackened by the last fire.
    lathe(m, rings if level else [rings[0], rings[2], rings[3]], 6 if level else 3, bark, 0.0, lean, rng)
    axis = lambda y: np.array((lean[0] * (y / height) ** 2, y, lean[1] * (y / height) ** 2))
    count = 13 if level else 4
    for i in range(count):
        t = (i + 0.4) / count
        y, way = height * (0.60 + 0.38 * t), GOLDEN * i + seed
        out = (2.3 - 1.5 * t) * rng.uniform(0.75, 1.2)
        tip = axis(y) + np.array((math.cos(way) * out, rng.uniform(0.3, 0.9), math.sin(way) * out))
        big, k = rng.uniform(0.62, 0.90) * (1.0 if level else 1.9), 0.8 if level else 1.0
        if level:
            tube(m, axis(y - 0.4), tip, 0.06, 0.03, bark * 0.75, bark * 0.8)
        leaf_blob(m, rng, tip, (big * k, big * k * 0.72, big * k), 0, (0.13, 0.175, 0.08), (0.40, 0.49, 0.24), 0.36)
        if level:  # Needles that stand out of the clump, so that it is no ball.
            spray(m, rng, tip, (big * 1.25, big * 1.0, big * 1.25), 16, (0.13, 0.175, 0.08), (0.43, 0.52, 0.26))
    m.write(name, MATERIAL, colours=True)


def fan_leaf(m, crown, d, stalk, long, wide, green, droop, blades=6):
    """A fan on its stalk, folded along the middle, drawn on both sides."""
    across = np.cross(d, (0, 1, 0))
    across /= max(np.linalg.norm(across), 1e-6)
    lift = np.cross(across, d)
    near = crown + d * stalk
    tube(m, crown, near, 0.022, 0.012, green * 0.75, green * 0.9)
    spread = np.linspace(-1.95, 1.95, blades + 1)
    tips = [near + across * math.sin(a) * wide * (0.9 + 0.1 * math.cos(a)) + d * math.cos(a) * long - lift * 0.12 * abs(math.sin(a)) * long - np.array((0, droop * (0.35 + 0.65 * max(math.cos(a), 0)), 0)) for a in spread]
    for i, (a, b) in enumerate(zip(tips, tips[1:])):
        notch = near + ((a + b) / 2 - near) * 0.80
        tone = 1.0 if i % 2 else 0.86
        m.tri("tree", near, a, notch, (green * 0.62, green * 1.12 * tone, green * tone))
        m.tri("tree", near, notch, b, (green * 0.62, green * tone, green * 1.12 * tone))
        m.tri("tree", near, b, a, (green * 0.45, green * 0.74, green * 0.74))


def build_saw_palmetto(name, level):
    """A thicket of stiff fans at the height of a man's hip."""
    rng, m = np.random.default_rng(207), Mesh()
    count, big = (11, 1.0) if level else (6, 1.3)
    for i in range(count):
        way, up = GOLDEN * i, 0.55 + 0.85 * (1 - i / count)
        d = np.array((math.cos(way), up, math.sin(way)))
        d /= np.linalg.norm(d)
        foot = np.array((math.cos(way), 0, math.sin(way))) * 0.18
        fan_leaf(m, foot, d, rng.uniform(0.45, 0.72), rng.uniform(0.42, 0.56) * big, rng.uniform(0.40, 0.50) * big, tinted(rng, (0.36, 0.46, 0.22) if i % 4 else (0.44, 0.53, 0.40), 0.12), 0.05, 4 if level else 2)
    m.write(name, MATERIAL, colours=True)


def build_cabbage_palm(name, seed, height, level):
    """Florida's state tree: a round head of arching leaves on a trunk that keeps the stubs of the old ones."""
    rng, m = np.random.default_rng(seed), Mesh()
    grey, lean = np.array((0.47, 0.42, 0.36)), rng.uniform(-0.6, 0.6, 2)
    rings = [(-0.5, 0.24, 0.65), (0.5, 0.19, 0.85)] + [(height * t, 0.175, 0.95 + 0.1 * (q % 2)) for q, t in enumerate((0.45, 0.75))] + [(height, 0.21, 0.85)]
    lathe(m, rings if level else [rings[0], rings[-1]], 7 if level else 4, grey, 0.0, lean, rng)
    axis = lambda y: np.array((lean[0] * (y / height) ** 2, y, lean[1] * (y / height) ** 2))
    if level:
        for i in range(16):  # boots, crossed like the laces of a shoe
            y, way = height * (0.60 + 0.38 * i / 15), GOLDEN * i
            d = np.array((math.cos(way), 0, math.sin(way)))
            tube(m, axis(y) + d * 0.15, axis(y + 0.35) + d * 0.34, 0.07, 0.03, grey * 0.6, (0.60, 0.50, 0.36))
    crown = axis(height)
    count = 21 if level else 9
    for i in range(count):
        t = i / (count - 1)
        way, up = GOLDEN * i, math.sin(math.radians(82 - 122 * t))
        d = np.array((math.cos(way) * math.sqrt(1 - up * up), up, math.sin(way) * math.sqrt(1 - up * up)))
        green = tinted(rng, (0.33, 0.43, 0.18) if t < 0.86 else (0.56, 0.47, 0.27), 0.12)
        size = 1.0 if level else 1.35
        fan_leaf(m, crown + (0, 0.15, 0), d, rng.uniform(0.85, 1.15), rng.uniform(1.15, 1.45) * size, rng.uniform(0.85, 1.05) * size * (1.0 if t < 0.86 else 0.35), green, rng.uniform(0.40, 0.75), 5 if level else 2)
    m.write(name, MATERIAL, colours=True)


def build_gumbo_limbo(name, level):
    """The hammock's most cheerful tree: bark as red and peeling as a tourist, thick limbs, a broad dark crown."""
    rng, m = np.random.default_rng(210), Mesh()
    copper = np.array((0.485, 0.325, 0.245))
    lathe(m, [(-0.5, 0.42, 0.55), (0.6, 0.30, 0.85), (2.6, 0.26, 1.0)], 7 if level else 4, copper, 0.10, (0.1, 0.0), rng)
    for i in range(4 if level else 2):
        way = 1.57 * i + 0.5
        knee = np.array((math.cos(way) * 1.1, 4.0, math.sin(way) * 1.1))
        tube(m, (0.1, 2.3, 0), knee, 0.17, 0.11, copper, copper * 1.1)
        tube(m, knee, (math.cos(way + .3) * 2.2, 5.6, math.sin(way + .3) * 2.2), 0.11, 0.04, copper * 1.05, copper * 0.8)
    count = 15 if level else 5
    for i in range(count):
        t, way = (i + 0.5) / count, GOLDEN * i
        out, big = 2.9 * math.sqrt(t) * rng.uniform(0.85, 1.1), rng.uniform(0.95, 1.35) * (1.0 if level else 1.75)
        leaf_blob(m, rng, (math.cos(way) * out, 7.0 - 0.26 * out * out + rng.uniform(-.3, .3), math.sin(way) * out), (big, big * 0.66, big), 0, (0.075, 0.105, 0.04), (0.29, 0.385, 0.15), 0.30)
        if level:
            spray(m, rng, (math.cos(way) * out, 7.1 - 0.26 * out * out, math.sin(way) * out), (big * 1.25, big * 0.95, big * 1.25), 13, (0.09, 0.125, 0.05), (0.33, 0.43, 0.17), 1.5)
    if level:
        for i in range(4):
            way = 1.4 * i
            air_plant(m, rng, np.array((math.cos(way) * 0.9, 3.7, math.sin(way) * 0.9)), 0.5)
            moss(m, rng, np.array((math.cos(way + .6) * 2.6, 5.0, math.sin(way + .6) * 2.6)), rng.uniform(0.9, 1.4))
    m.write(name, MATERIAL, colours=True)


# ------------------------------------------------------- what grows in the water
def build_sawgrass(name, seed, blades, height, spread, plumes):
    """Not a grass but a sedge, with edges like a saw: long blades that arch over, grey-green over straw, and rusty seed heads."""
    rng, m = np.random.default_rng(seed), Mesh()
    straw, green, light = np.array((0.38, 0.33, 0.21)), np.array((0.335, 0.375, 0.21)), np.array((0.54, 0.56, 0.35))
    for i in range(blades):
        ang, rad = GOLDEN * i, spread * math.sqrt((i + 0.5) / blades)
        base = np.array((math.cos(ang) * rad, -0.05, math.sin(ang) * rad))
        h, out = height * rng.uniform(0.68, 1.1), height * rng.uniform(0.18, 0.55)
        way = np.array((math.cos(ang + rng.uniform(-.7, .7)), 0, math.sin(ang + rng.uniform(-.7, .7))))
        knee, tip = base + way * out * 0.35 + (0, h * 0.72, 0), base + way * out + (0, h * rng.uniform(0.86, 1.0), 0)
        turn = rng.uniform(0, math.pi)
        half = np.array((math.cos(turn), 0, math.sin(turn))) * (0.016 + 0.014 * height)
        tone = rng.uniform(0.84, 1.14)
        a, b, c = straw * tone * 0.7, green * tone, np.clip(light * tone, 0, 1)
        m.quad("grass", base - half, base + half, knee + half * 0.8, knee - half * 0.8, (a, a, b, b))
        m.tris["grass"][-2:] = [(p, UP, k) for p, _, k in m.tris["grass"][-2:]]
        m.tri("grass", knee - half * 0.8, knee + half * 0.8, tip, (b, b, c), UP)
    for i in range(plumes):
        ang = 2.1 * i + 0.4
        base = np.array((math.cos(ang) * 0.12, 0, math.sin(ang) * 0.12))
        top = base + (math.cos(ang) * 0.18, height * rng.uniform(1.1, 1.3), math.sin(ang) * 0.18)
        s = np.array((math.sin(ang), 0, -math.cos(ang)))
        m.tri("grass", base - s * 0.012, base + s * 0.012, top, ((0.42, 0.40, 0.20),) * 3, UP)
        for f in (0.70, 0.82, 0.92):
            q, rust = base + (top - base) * f, tinted(rng, (0.43, 0.315, 0.20), 0.12)
            m.tri("grass", q - s * 0.055, q + s * 0.055, q + (0, height * 0.13, 0), (rust * 0.8, rust * 0.8, rust), UP)
    m.write(name, {"grass": ((1, 1, 1), 0, 1.0)}, colours=True)


def build_alligator_flag():
    """Fire flag: big leaves on long stalks. Where it grows the water is deepest, and an alligator often owns the place."""
    rng, m = np.random.default_rng(213), Mesh()
    for i in range(9):
        way, out = GOLDEN * i, 0.42 * math.sqrt((i + 0.5) / 9)
        foot = np.array((math.cos(way) * out, -0.6, math.sin(way) * out))
        top = foot * (1.5, 0, 1.5) + (0, rng.uniform(1.3, 2.1), 0)
        d = np.array((math.cos(way + rng.uniform(-.8, .8)), rng.uniform(0.5, 1.6), math.sin(way + rng.uniform(-.8, .8))))
        d /= np.linalg.norm(d)
        s = np.cross(d, (0, 1, 0))
        s = s / np.linalg.norm(s) * rng.uniform(0.13, 0.19)
        long, green = rng.uniform(0.55, 0.8), tinted(rng, (0.33, 0.50, 0.17), 0.12)
        tube(m, foot, top, 0.016, 0.012, green * 0.5, green * 0.8)
        a, b = top + d * long * 0.38, top + d * long
        for q, tone in (((top, a - s, b), 1.0), ((top, b, a + s), 0.86), ((top, b, a - s), 0.72), ((top, a + s, b), 0.66)):
            m.tri("tree", *q, (green * tone * 0.75, green * tone, green * tone * 1.15))
    m.write("alligator_flag", MATERIAL, colours=True)


def build_water_lily():
    """Pads that lie on the water, some with a white flower."""
    rng, m = np.random.default_rng(214), Mesh()
    for i in range(10):
        way, out = GOLDEN * i, 1.15 * math.sqrt((i + 0.4) / 10)
        c, r, k = np.array((math.cos(way) * out, 0.012, math.sin(way) * out)), rng.uniform(0.17, 0.27), 8
        green = tinted(rng, (0.27, 0.40, 0.15) if rng.random() < 0.8 else (0.45, 0.33, 0.17), 0.12)
        for j in range(k - 1):  # One slice is missing, as in every lily pad.
            a, b = TAU * j / k + way, TAU * (j + 1) / k + way
            m.tri("grass", c, c + (math.cos(b) * r, 0.004, math.sin(b) * r), c + (math.cos(a) * r, 0.004, math.sin(a) * r), (green * 0.85, green * 1.1, green * 1.1), UP)
        if i % 4 == 1:
            f = c + (r * 0.9, 0.03, 0)
            for j in range(7):
                a = TAU * j / 7
                d, s = np.array((math.cos(a), 0, math.sin(a))), np.array((-math.sin(a), 0, math.cos(a))) * 0.032
                m.tri("grass", f - s, f + s, f + d * 0.12 + (0, 0.07, 0), ((0.93, 0.86, 0.45), (0.93, 0.86, 0.45), (0.98, 0.97, 0.94)), UP)
    m.write("water_lily", {"grass": ((1, 1, 1), 0, 1.0)}, colours=True)


# ------------------------------------------------------------------ animals
def build_alligator():
    """Three metres of alligator, asleep, or so it seems. Its nose points along +Z."""
    rng, m, k = np.random.default_rng(215), Mesh(), 8
    dark, belly = np.array((0.155, 0.150, 0.115)), np.array((0.52, 0.48, 0.34))
    line = [(-1.75, 0.02, 0.05, 0.45), (-1.45, 0.05, 0.10, 0.25), (-1.05, 0.08, 0.17, 0.06), (-0.60, 0.13, 0.20, -0.02), (-0.20, 0.23, 0.21, 0.0), (0.25, 0.27, 0.23, 0.0), (0.60, 0.21, 0.19, 0.0), (0.80, 0.16, 0.15, 0.0), (0.98, 0.19, 0.13, 0.0), (1.15, 0.13, 0.085, 0.0), (1.42, 0.105, 0.06, 0.0), (1.52, 0.05, 0.04, 0.0)]  # z, half width, height, sideways
    rings = []
    for z, w, h, x in line:
        rings.append([np.array((x + math.cos(TAU * i / k) * w, 0.03 + h * (0.5 + 0.5 * math.sin(TAU * i / k)) * (1.15 if i in (1, 3) else 1.0), z)) for i in range(k)])
    for a, b in zip(rings, rings[1:]):
        for i in range(k):
            j = (i + 1) % k
            c = tinted(rng, belly if i in (5, 6) else dark, 0.14)
            m.quad("prop", a[i], a[j], b[j], b[i], c)
    for (z0, w, h, x), (z1, _, h1, x1) in zip(line[:8], line[1:9]):  # the ridges on its back
        for s in (-0.35, 0.35):
            for f in (0.2, 0.6):
                p = np.array((x + (x1 - x) * f + s * w, h + (h1 - h) * f + 0.02, z0 + (z1 - z0) * f))
                tube(m, p, p + (0, 0.055, -0.03), 0.035, 0, dark * 0.8, dark * 1.6)
    for z in (-0.32, 0.55):
        for s in (-1, 1):
            painted_beam(m, (s * 0.20, 0.11, z), (s * 0.42, 0.07, z - 0.05), 0.055, dark)
            painted_beam(m, (s * 0.42, 0.06, z - 0.05), (s * 0.50, 0.02, z + 0.12), 0.045, dark * 0.9)
    for s in (-1, 1):  # eyes on top of the head
        painted_beam(m, (s * 0.085, 0.13, 1.03), (s * 0.085, 0.185, 1.03), 0.030, dark * 1.2)
        painted_beam(m, (s * 0.108, 0.168, 1.045), (s * 0.114, 0.172, 1.06), 0.012, (0.78, 0.62, 0.16))
    m.write("alligator", MATERIAL, colours=True)


def build_egret(name, seed, colour, height, bent):
    """A wading bird that stands as still as a stick: great egret in white, great blue heron in grey."""
    rng, m = np.random.default_rng(seed), Mesh()
    colour, leg, bill = np.array(colour), np.array((0.09, 0.09, 0.08)), np.array((0.93, 0.70, 0.16))
    hip = height * 0.44
    for s in (-1, 1):
        tube(m, (s * 0.03, -0.3, 0.02 + 0.05 * s), (s * 0.035, hip, 0), 0.010, 0.012, leg, leg)
    ball, faces = icosphere(0)
    pts = [np.array((q[0] * 0.10, hip + 0.10 + q[1] * 0.105 - q[2] * 0.055, q[2] * 0.25 - 0.03)) for q in ball]
    for f in faces:
        m.tri("tree", *(pts[i] for i in f), [np.clip(colour * (0.72 + 1.6 * (pts[i][1] - hip)), 0, 1) for i in f])
    neck = [np.array(q) * (1, height, 1) for q in ((0, 0.56, 0.17), (0, 0.68, 0.27), (0, 0.80, 0.18), (0, 0.93, 0.20))]
    if bent:
        neck = [np.array(q) * (1, height, 1) for q in ((0, 0.55, 0.17), (0, 0.63, 0.33), (0, 0.66, 0.46), (0, 0.60, 0.58))]
    for a, b, r in zip(neck, neck[1:], (0.040, 0.030, 0.026)):
        tube(m, a, b, r, r * 0.85, colour * 0.92, colour)
    head = neck[-1]
    d = np.array((0, -0.25 if bent else -0.06, 1.0))
    tube(m, head - d * 0.05, head + d * 0.09, 0.034, 0.018, colour, colour)
    tube(m, head + d * 0.08, head + d * 0.26, 0.016, 0, bill, bill * 0.9)
    tube(m, (0, hip + 0.12, -0.2), (0, hip - 0.02, -0.42), 0.06, 0, colour, colour * 0.8)
    m.write(name, MATERIAL, colours=True)


# ------------------------------------------------------ what people built there
PLANK = np.array((0.50, 0.43, 0.34))


def build_bridge_bay():
    """4 m of plank bridge along -Z, its deck at height 0: stringers on a bent of piles, planks across, a kerb of squared timber on
    blocks, and a rail that has stopped more than one truck."""
    rng, m = np.random.default_rng(220), Mesh()
    for i in range(16):
        z = -0.25 * i
        coloured_box(m, (-3.95, -0.09, z - 0.235), (3.95, rng.uniform(-0.010, 0.0), z - 0.01), tinted(rng, PLANK, 0.16))
    for x in (-1.15, 1.15):  # Two runs of boards for the wheels, worn pale.
        for s in (-0.25, 0.25):
            coloured_box(m, (x + s - 0.24, -0.02, -4.0), (x + s + 0.24, rng.uniform(0.008, 0.016), 0.0), tinted(rng, PLANK * 1.22, 0.06))
    for x in (-3.1, -1.05, 1.05, 3.1):
        coloured_box(m, (x - 0.13, -0.42, -4.0), (x + 0.13, -0.09, 0.0), PLANK, 0.55)
    coloured_box(m, (-4.0, -0.74, -0.18), (4.0, -0.42, 0.18), PLANK, 0.50)
    for x in (-3.4, 0.0, 3.4):
        cylinder(m, x, 0.0, 0.17, -4.6, -0.55, 7, PLANK * 0.55)
    painted_beam(m, (-3.4, -2.4, 0.20), (3.4, -0.8, 0.20), 0.055, PLANK, 0.55)
    for s in (-1, 1):
        coloured_box(m, (s * 3.75 - 0.14, 0.07, -4.0), (s * 3.75 + 0.14, 0.28, 0.0), tinted(rng, PLANK, 0.08))
        for z in (-0.5, -2.0, -3.5):
            coloured_box(m, (s * 3.75 - 0.12, 0.0, z - 0.22), (s * 3.75 + 0.12, 0.07, z + 0.22), PLANK, 0.7)
        for z in (-0.1, -2.0):
            painted_beam(m, (s * 3.86, -0.5, z), (s * 3.86, 0.98, z), 0.075, PLANK, 0.75)
        painted_beam(m, (s * 3.76, 0.84, 0.0), (s * 3.76, 0.84, -4.0), 0.095, tinted(rng, PLANK * 1.05, 0.08))
    m.write("bridge_bay", MATERIAL, colours=True)


def build_bridge_wing():
    """4 m of rail along -Z, from the end of a bridge back beside the road, so that nobody misses the bridge."""
    rng, m = np.random.default_rng(225), Mesh()
    for z, top in ((-0.15, 0.98), (-2.0, 0.92), (-3.85, 0.80)):
        painted_beam(m, (0.08, -1.6, z), (0.08, top, z), 0.085, PLANK, 0.72)
    painted_beam(m, (-0.03, 0.84, 0.0), (-0.03, 0.66, -4.0), 0.095, PLANK * 1.05)
    painted_beam(m, (-0.03, 0.42, 0.0), (-0.03, 0.32, -4.0), 0.075, tinted(rng, PLANK * 0.9, 0.08))
    painted_beam(m, (-0.14, 0.72, -3.85), (-0.14, 0.60, -3.85), 0.07, (0.78, 0.62, 0.12))  # a yellow marker
    m.write("bridge_wing", MATERIAL, colours=True)


def build_tram_tie():
    """A squared cypress tie from the logging railway, along X, its top at height 0."""
    rng, m = np.random.default_rng(221), Mesh()
    grey = np.array((0.42, 0.36, 0.29))
    ends = [(-1.65, 0.92), (-0.6, 1.0), (0.5, 0.96), (1.65, 0.90)]
    for (x0, a), (x1, b) in zip(ends, ends[1:]):
        r = lambda x, f: [(x, 0, -0.13 * f), (x, 0, 0.13 * f), (x, -0.24, 0.13), (x, -0.24, -0.13)]
        p, q = r(x0, a), r(x1, b)
        for i in range(4):
            j = (i + 1) % 4
            m.quad("prop", p[i], p[j], q[j], q[i], tinted(rng, grey * (1.15 if i == 0 else 0.72), 0.08))
    for x, flip in ((-1.65, False), (1.65, True)):
        q = [(x, 0, -0.12), (x, 0, 0.12), (x, -0.24, 0.13), (x, -0.24, -0.13)]
        m.quad("prop", *(q if flip else q[::-1]), grey * 0.6)
    for x in (-0.72, 0.72):  # Rust stains where the rails were spiked down.
        m.quad("prop", (x - 0.09, 0.004, -0.11), (x - 0.09, 0.004, 0.11), (x + 0.09, 0.004, 0.11), (x + 0.09, 0.004, -0.11), RUST * 0.8)
    m.write("tram_tie", MATERIAL, colours=True)


def build_stilt_camp():
    """A hunters' camp: a board cabin on piles above the highest water, with a tin roof, a porch towards +Z and a rain barrel."""
    rng, m = np.random.default_rng(222), Mesh()
    green, floor = np.array((0.40, 0.45, 0.36)), 1.55
    for x in (-3.4, 0, 3.4):
        for z in (-2.4, 0.4, 2.2, 4.4):
            cylinder(m, x, z, 0.13, -1.4, floor, 6, GREY_WOOD * 0.72)
    for x in (-3.4, 3.4):
        painted_beam(m, (x, 0.2, -2.4), (x, floor - 0.1, 0.4), 0.05, GREY_WOOD, 0.7)
    coloured_box(m, (-3.8, floor, -2.7), (3.8, floor + 0.16, 4.6), GREY_WOOD, 0.85)
    for i in range(12):
        coloured_box(m, (-3.8, floor + 0.16, 2.3 + 0.19 * i), (3.8, floor + 0.18, 2.3 + 0.19 * i + 0.17), GREY_WOOD, rng.uniform(0.85, 1.1))
    f, eave, ridge = floor + 0.16, floor + 2.5, floor + 3.9
    for a, b in (((-3.5, 2.2), (3.5, 2.2)), ((3.5, -2.5), (-3.5, -2.5))):
        planks(m, rng, a, b, f, eave, green)
    gable = lambda p: eave + (ridge - eave) * max(0.0, 1 - abs(p[1] + 0.15) / 2.35)
    for a, b in (((3.5, 2.2), (3.5, -2.5)), ((-3.5, -2.5), (-3.5, 2.2))):
        planks(m, rng, a, b, f, gable, green, 0.30)
    for s in (-1, 1):
        for i in range(10):
            xa, xb = -4.0 + 0.8 * i, -4.0 + 0.8 * (i + 1)
            far, low = (4.9, eave - 0.62) if s > 0 else (-3.1, eave - 0.30)
            q = [(xa, ridge + 0.05, -0.15), (xa, low, far), (xb, low, far), (xb, ridge + 0.05, -0.15)]
            c = tinted(rng, (0.52, 0.50, 0.47) if rng.random() < 0.6 else (0.43, 0.32, 0.25), 0.10)
            m.quad("prop", *(q if s > 0 else q[::-1]), c)
            m.quad("prop", *(q[::-1] if s > 0 else q), c * 0.4)
    for x in (-3.5, -1.2, 1.2, 3.5):
        painted_beam(m, (x, f, 4.45), (x, eave - 0.5, 4.45), 0.06, GREY_WOOD)
        if x != 1.2:
            painted_beam(m, (x, f + 0.9, 4.45), (x + 2.3 if x < 2 else x, f + 0.9, 4.45 if x < 2 else 2.3), 0.035, GREY_WOOD, 0.95)
    coloured_box(m, (-0.5, f, 2.21), (0.45, f + 2.0, 2.26), (0.24, 0.20, 0.15))
    for x in (-2.3, 2.1):
        coloured_box(m, (x - 0.5, f + 0.95, 2.21), (x + 0.5, f + 1.75, 2.26), (0.075, 0.085, 0.09))
        coloured_box(m, (x - 0.58, f + 0.88, 2.21), (x + 0.58, f + 0.95, 2.29), (0.78, 0.76, 0.70))
    for i in range(6):  # steps down from the porch
        y = floor - 0.26 * i
        coloured_box(m, (1.45, y - 0.04, 4.6 + 0.27 * i), (2.55, y, 4.6 + 0.27 * (i + 1)), GREY_WOOD, 0.95)
    for x in (1.45, 2.55):
        painted_beam(m, (x, floor, 4.6), (x, -0.1, 6.3), 0.05, GREY_WOOD, 0.8)
    cylinder(m, 4.4, 1.2, 0.62, -0.2, 2.9, 10, np.array((0.60, 0.61, 0.60)), (1.0, 0.9), 0.0)
    cylinder(m, -3.0, 3.6, 0.28, f, f + 0.85, 8, RUST * 1.2)
    coloured_box(m, (-1.9, f, 2.4), (-0.8, f + 0.45, 2.9), GREY_WOOD, 0.8)
    m.write("stilt_camp", MATERIAL, colours=True)


def build_swamp_buggy():
    """Home-made, like all of them: a bare frame high over four tractor tyres, a bench, and a platform to look out from. It faces -Z."""
    m = Mesh()
    rubber, paint = np.array((0.105, 0.10, 0.095)), np.array((0.62, 0.36, 0.13))
    for x in (-1.05, 1.05):
        for z in (-1.35, 1.35):
            c, r, k = np.array((x, 0.80, z)), 0.80, 14
            for i in range(k):
                a, b = TAU * i / k, TAU * (i + 1) / k
                p, q = (np.array((0, math.sin(t), math.cos(t))) for t in (a, b))
                for s in (-1, 1):
                    side = np.array((s * 0.24, 0, 0))
                    f = [c + side + p * 0.42, c + side + q * 0.42, c + side + q * r, c + side + p * r]
                    m.quad("prop", *(f if s < 0 else f[::-1]), rubber * 1.15)
                m.quad("prop", c + (-0.24, 0, 0) + p * r, c + (-0.24, 0, 0) + q * r, c + (0.24, 0, 0) + q * r, c + (0.24, 0, 0) + p * r, rubber * (1.5 if i % 2 else 0.8))
                g = [c + (math.copysign(0.18, x), 0, 0) + v for v in (p * 0.42, q * 0.42, p * 0)]
                m.tri("prop", *(g if x < 0 else g[::-1]), (0.68, 0.64, 0.54))
    for x in (-0.62, 0.62):
        painted_beam(m, (x, 1.32, -2.0), (x, 1.32, 2.1), 0.065, IRON, 0.7)
        for z in (-1.35, 1.35):
            painted_beam(m, (x, 1.32, z), (x * 1.5, 0.80, z), 0.05, IRON, 0.7)
    coloured_box(m, (-0.95, 1.38, -1.1), (0.95, 1.45, 2.1), PLANK, 0.9)
    coloured_box(m, (-0.52, 1.38, -2.05), (0.52, 2.0, -1.15), paint)
    coloured_box(m, (-0.45, 1.46, -2.08), (0.45, 1.9, -2.05), (0.12, 0.12, 0.11))
    coloured_box(m, (-0.85, 1.45, -0.25), (0.85, 1.85, 0.25), (0.20, 0.17, 0.14))
    coloured_box(m, (-0.85, 1.85, 0.15), (0.85, 2.35, 0.27), (0.20, 0.17, 0.14))
    coloured_box(m, (-0.85, 1.45, 1.1), (0.85, 1.85, 1.6), (0.20, 0.17, 0.14))
    painted_beam(m, (-0.35, 1.95, -0.98), (-0.35, 2.15, -0.62), 0.02, IRON)
    for x in (-0.95, 0.95):
        for z in (-1.05, 0.5, 2.05):
            painted_beam(m, (x, 1.42, z), (x * 0.92, 3.15, z), 0.035, paint)
        painted_beam(m, (x * 0.92, 3.15, -1.05), (x * 0.92, 3.15, 2.05), 0.035, paint)
        painted_beam(m, (x * 0.92, 3.85, 0.5), (x * 0.92, 3.85, 2.05), 0.025, paint)
        for z in (0.5, 2.05):
            painted_beam(m, (x * 0.92, 3.15, z), (x * 0.92, 3.85, z), 0.025, paint)
    for z in (-1.05, 0.5, 2.05):
        painted_beam(m, (-0.88, 3.15, z), (0.88, 3.15, z), 0.035, paint)
    coloured_box(m, (-0.95, 3.17, 0.4), (0.95, 3.22, 2.15), PLANK, 1.0)
    painted_beam(m, (0.4, 2.0, -1.6), (0.4, 2.5, -1.6), 0.03, IRON, 0.8)
    for x in (-0.36, 0.36):
        cylinder(m, x, -2.1, 0.10, 1.98, 2.10, 7, np.array((0.88, 0.86, 0.75)))
    m.write("swamp_buggy", MATERIAL, colours=True)


def build_boiler():
    """The boiler of a steam skidder that dragged logs to the railway. It stands where it stopped working."""
    rng, m, k = np.random.default_rng(224), Mesh(), 12
    ring = lambda x, r: [np.array((x, 1.25 + math.sin(TAU * i / k) * r, math.cos(TAU * i / k) * r)) for i in range(k)]
    stations = [(-1.9, 0.62), (-1.88, 0.70), (-0.6, 0.70), (-0.58, 0.74), (0.5, 0.74), (0.52, 0.70), (1.7, 0.70), (1.72, 0.52)]
    for (x0, r0), (x1, r1) in zip(stations, stations[1:]):
        a, b = ring(x0, r0), ring(x1, r1)
        for i in range(k):
            j = (i + 1) % k
            m.quad("prop", a[i], b[i], b[j], a[j], tinted(rng, RUST * rng.choice((0.8, 1.0, 1.25)), 0.10))
    for x, flip in ((-1.9, False), (1.72, True)):
        q = ring(x, 0.62 if x < 0 else 0.52)
        for i in range(k):
            t = [np.array((x, 1.25, 0)), q[i], q[(i + 1) % k]]
            m.tri("prop", *(t if flip else t[::-1])[::-1], RUST * 0.55)
    cylinder(m, -1.45, 0, 0.22, 1.85, 3.9, 9, RUST * 0.9, (1.0, 0.85, 1.1), 0.0)
    cylinder(m, 0.6, 0, 0.26, 1.85, 2.35, 9, RUST * 1.1, None, 0.15)
    for z in (-0.75, 0.75):
        painted_beam(m, (-2.6, 0.18, z), (2.9, 0.18, z), 0.19, GREY_WOOD, 0.62)
    for x in (-1.3, 1.1):
        coloured_box(m, (x - 0.15, 0.3, -0.7), (x + 0.15, 0.75, 0.7), RUST, 0.65)
    for z in (-0.6, 0.6):  # winding drum and its gear
        for i in range(14):
            a, b = TAU * i / 14, TAU * (i + 1) / 14
            painted_beam(m, (2.35 + math.cos(a) * 0.55, 0.9 + math.sin(a) * 0.55, z), (2.35 + math.cos(b) * 0.55, 0.9 + math.sin(b) * 0.55, z), 0.05, RUST, 0.8)
        for i in range(4):
            a = TAU * i / 4 + 0.4
            painted_beam(m, (2.35, 0.9, z), (2.35 + math.cos(a) * 0.55, 0.9 + math.sin(a) * 0.55, z), 0.03, RUST, 0.8)
    painted_beam(m, (2.35, 0.9, -0.75), (2.35, 0.9, 0.75), 0.20, RUST, 0.7)
    for i in range(3):
        air_plant(m, rng, np.array((-0.9 + 0.9 * i, 1.95, 0.05 * i)), 0.35, 6)
    m.write("skidder_boiler", MATERIAL, colours=True)


# ------------------------------------------------------------ the far horizon
def build_horizon():
    """No hill anywhere: only the tops of far cypress heads and pine islands, one behind the other, each paler than the last."""
    rng, m = np.random.default_rng(230), Mesh()
    haze = np.array((0.735, 0.765, 0.775))
    for radius, tall, fill, far, count in ((1880, 25, 0.86, 0.80, 900), (1450, 23, 0.62, 0.66, 900), (1080, 21, 0.46, 0.48, 900), (790, 18, 0.34, 0.30, 900)):
        ang = TAU * np.arange(count) / count
        crown = np.zeros(count)
        covered = 0
        while covered < fill * count:
            middle, wide = rng.uniform(0, count), rng.uniform(14, 62) * 900 / radius
            top = tall * rng.uniform(0.62, 1.1) * min(1.0, 0.55 + wide / 70)
            d = np.abs((np.arange(count) - middle + count / 2) % count - count / 2) / wide
            flat = rng.random() < 0.35  # Pine islands and hammocks have level tops, cypress heads are domes.
            dome = np.clip(1 - d ** (6 if flat else 2.2), 0, 1) ** (0.5 if flat else 0.75) * top
            crown = np.maximum(crown, dome)
            covered = int((crown > 1).sum())
        crown *= 1 + 0.10 * rng.uniform(-1, 1, count) + 0.05 * np.sin(np.arange(count) * 0.9)
        for i in range(count):
            j = (i + 1) % count
            if crown[i] < 1.0 and crown[j] < 1.0:
                continue
            p, q = (np.array((math.cos(ang[k]) * radius, 0, math.sin(ang[k]) * radius)) for k in (i, j))
            lit = max(float(-np.array((math.cos(ang[i]), 0, math.sin(ang[i]))) @ SUN), 0)
            leaf = tinted(rng, (0.20, 0.27, 0.13), 0.18) * (0.80 + 0.70 * lit)
            foot, low, top = (np.clip(c * (1 - f) + haze * f, 0, 1) for c, f in ((leaf * 0.55, min(far + 0.12, 1)), (leaf * 0.85, far), (leaf * 1.35, far)))
            m.quad("ridge", p + (0, -4, 0), q + (0, -4, 0), q + (0, crown[j] * 0.45, 0), p + (0, crown[i] * 0.45, 0), (foot, foot, low, low))
            m.quad("ridge", p + (0, crown[i] * 0.45, 0), q + (0, crown[j] * 0.45, 0), q + (0, crown[j], 0), p + (0, crown[i], 0), (low, low, top, top))
    m.write("horizon_florida", MATERIAL, colours=True)


def build_sky():
    """Four in the afternoon: a thunderstorm over the whole north-east, white towers along its edge, haze and small clouds in the sun.

    Read from left to right the picture goes north, east, south, west.
    """
    rng, h, w = np.random.default_rng(231), 1024, 2048
    elev = np.linspace(math.pi / 2, -math.pi / 2, h)[:, None] * np.ones((1, w))
    azim = np.ones((h, 1)) * (np.arange(w) + 0.5)[None, :] / w * TAU
    sun_az, sun_el = math.atan2(SUN[0], -SUN[2]), math.asin(SUN[1])
    v = np.clip(np.sin(elev), 0, 1)
    haze = np.array((0.775, 0.80, 0.805))
    blue = ramp(v ** 0.60, [(0, haze), (0.22, (0.72, 0.79, 0.835)), (0.50, (0.53, 0.68, 0.82)), (1, (0.33, 0.50, 0.72))])
    hot = ramp(v ** 0.60, [(0, (0.93, 0.88, 0.78)), (0.25, (0.93, 0.91, 0.85)), (0.55, (0.73, 0.80, 0.86)), (1, (0.37, 0.54, 0.74))])
    towards = np.cos(elev) * math.cos(sun_el) * np.cos(azim - sun_az) + np.sin(elev) * math.sin(sun_el)
    t = (np.clip(0.5 + 0.5 * np.cos(azim - sun_az), 0, 1) ** 1.5)[..., None]
    sky = (blue * (1 - t) + hot * t).astype(np.float32)
    glow = np.clip(0.60 * np.exp((towards - 1) * 12) + 1.2 * np.exp((towards - 1) * 700), 0, 1)[..., None]
    sky = sky * (1 - glow) + glow * np.array((1.0, 0.97, 0.89))
    down, column, foot = h / math.pi, lambda degrees: degrees / 360 * w, lambda el: h / 2 - math.radians(el) * h / math.pi
    lit = Clouds(sky, rng, haze, (1.10, 1.05, 0.95), (0.62, 0.66, 0.73), (-0.60, 0.55, 0.58))  # Seen from the side the sun shines on.
    # White towers behind the storm and along its edge.
    for degrees, size, el in ((286, 10, 2.6), (303, 16, 2.2), (327, 24, 2.4), (352, 22, 2.6), (118, 20, 2.6), (143, 19, 2.4), (164, 11, 2.2)):
        half = math.radians(size) * down * 0.55
        balls = [(rng.normal(0, 0.48), rng.uniform(0.02, 0.28), rng.uniform(-.1, .1), rng.uniform(0.18, 0.30)) for _ in range(11)]
        balls += [(rng.normal(0, 0.27), rng.uniform(0.35, 0.95), rng.uniform(-.1, .1), rng.uniform(0.14, 0.24)) for _ in range(9)]
        lit.heap(column(degrees), foot(el), half, balls, 0.24, half * 1.1)

    # The storm seen from below: a sheet one unit above the eye, dark and lumpy, with a torn, sunlit edge.
    flat = 1 / np.maximum(np.tan(elev), 0.02)
    x, z = np.sin(azim) * flat, -np.cos(azim) * flat

    def field(size, seed):
        g, n = np.random.default_rng(seed).random((256, 256)), 256
        a, b = x * size + 300, z * size + 300
        i, j = np.floor(a).astype(int), np.floor(b).astype(int)
        fa, fb = a - i, b - j
        fa, fb = fa * fa * (3 - 2 * fa), fb * fb * (3 - 2 * fb)
        return (g[i % n, j % n] * (1 - fa) + g[(i + 1) % n, j % n] * fa) * (1 - fb) + (g[i % n, (j + 1) % n] * (1 - fa) + g[(i + 1) % n, (j + 1) % n] * fa) * fb
    rough = 0.50 * field(0.9, 1) + 0.28 * field(2.1, 2) + 0.14 * field(4.7, 3) + 0.08 * field(10, 4)
    deep = x * math.sin(math.radians(52)) - z * math.cos(math.radians(52))  # Metres, so to speak, into the storm.
    across = np.abs(x * math.cos(math.radians(52)) + z * math.sin(math.radians(52)))
    inside = np.minimum(deep - 1.0, (1.55 * deep + 0.3 - across) * 0.62) + (rough - 0.5) * 1.7
    cover = np.clip(inside * 1.5, 0, 1) * np.clip((np.degrees(elev) - 5.0 - 2.2 * field(0.35, 5)) / 1.6, 0, 1)
    thick = np.clip(inside * 0.62, 0, 1)
    lumps = 0.45 * field(1.5, 6) + 0.33 * field(3.3, 7) + 0.22 * field(7.5, 8)
    colour = ramp(thick, [(0, (0.93, 0.915, 0.88)), (0.22, (0.70, 0.72, 0.74)), (0.55, (0.45, 0.50, 0.56)), (1, (0.31, 0.365, 0.435))]) * (0.74 + 0.52 * lumps)[..., None]
    sky = sky * (1 - cover[..., None]) + np.clip(colour, 0, 1) * cover[..., None]
    # Under its far edge the light comes through, and rain hangs down in grey sheets.
    high, away = np.degrees(elev), np.degrees(np.abs((azim - math.radians(52) + math.pi) % TAU - math.pi))
    under = np.clip((62 - away) / 16, 0, 1) * np.clip((9.5 - high) / 3.0, 0, 1) * (1 - cover)
    curtain = sum(weight * np.interp(np.degrees(azim) + np.maximum(high, 0) * 0.35, np.linspace(-20, 400, count), np.random.default_rng(seed).random(count)) for count, seed, weight in ((44, 11, 0.55), (120, 12, 0.30), (330, 13, 0.15)))
    rain = np.clip((curtain - 0.36) * 2.6, 0, 1) * np.clip((54 - away) / 18, 0, 1)
    grey = np.array((0.735, 0.765, 0.775)) * (1 - 0.70 * rain[..., None]) + np.array((0.43, 0.485, 0.54)) * 0.70 * rain[..., None]
    sky = sky * (1 - under[..., None]) + grey * under[..., None]
    sky = sky.astype(np.float32)
    fair = Clouds(sky, rng, haze, (1.06, 1.03, 0.96), (0.70, 0.735, 0.785), (-0.45, 0.62, 0.64))
    for _ in range(46):  # fair-weather clouds in the rest of the sky
        far, degrees = rng.random() ** 0.55, rng.uniform(172, 300)
        el = 3.0 + 24 * (1 - far) ** 1.6
        if abs(degrees - math.degrees(sun_az % TAU)) < 16 and el > 14:
            continue
        size = (16 + 70 * (1 - far)) * rng.uniform(0.6, 1.2)
        balls = [(rng.normal(0, 0.55), rng.uniform(0.0, 0.10), rng.uniform(-.1, .1), rng.uniform(0.08, 0.20)) for _ in range(16)]
        fair.heap(column(degrees), foot(el), size, balls, 0.22 + 0.45 * far, size * 0.5)
    sky[elev[:, 0] < 0] = (0.52, 0.53, 0.42)
    Image.fromarray((np.clip(sky, 0, 1) * 255).astype(np.uint8)).save(TEXTURES / "sky_florida.png")


def build_spray():
    """A burst of water as a camera catches it: a thin veil and hundreds of drops, each drawn out a little."""
    rng, big, small = np.random.default_rng(233), 512, 128
    im = Image.new("L", (big, big))
    draw = ImageDraw.Draw(im)
    for _ in range(520):
        way, out = rng.uniform(0, TAU), abs(rng.normal(0, 0.36))
        if out > 0.92:
            continue
        x, y = big / 2 * (1 + math.cos(way) * out), big / 2 * (1 + math.sin(way) * out)
        r = rng.uniform(1.6, 5.5) * (1.25 - 0.6 * out)
        long = r * rng.uniform(1.0, 3.2)
        draw.line((x, y, x + math.cos(way) * long, y + math.sin(way) * long), fill=int(rng.uniform(130, 255)), width=max(int(r * 1.6), 2))
    drops = np.asarray(im.filter(ImageFilter.GaussianBlur(1.6)), float) / 255
    axis = (np.arange(big) + 0.5) / big * 2 - 1
    d = np.sqrt(axis[None, :] ** 2 + axis[:, None] ** 2)
    lumps = np.asarray(Image.fromarray((rng.random((9, 9)) * 255).astype(np.uint8)).resize((big, big), Image.BICUBIC), float) / 255
    veil = np.clip(0.62 - d * 0.75, 0, 1) * (0.35 + 0.75 * lumps) * 0.62
    alpha = np.clip(np.maximum(drops, veil) * np.clip((1 - d) * 5, 0, 1), 0, 1)
    out = np.dstack([np.full((big, big, 3), 255.0), alpha * 255]).astype(np.uint8)
    Image.fromarray(out, "RGBA").resize((small, small), Image.BOX).save(TEXTURES / "water_spray.png")


# --------------------------------------------------------- what the land is made of
SIZE = (1024, 704)  # Of the stage, in metres.
# Middle and half axes, in metres, as in the stage: change both together.
PINES = [(112, -226, 176, 56), (206, -12, 96, 28)]
HAMMOCKS = [(-54, 208, 72, 40), (-166, -4, 56, 30)]
CYPRESS = [(116, -96, 52, 44), (-24, -104, 44, 40), (206, 92, 46, 40), (-262, -188, 56, 44), (300, -250, 58, 46), (-436, 176, 50, 60), (92, 112, 42, 38), (470, -40, 34, 70), (-60, -20, 40, 26), (-244, 112, 126, 48)]


def build_land_map():
    """Red: pine islands. Green: hammocks. Blue: cypress. The rest is wet prairie."""
    s, layers = 0.5, []
    for ovals in (PINES, HAMMOCKS, CYPRESS):
        im = Image.new("L", (int(SIZE[0] * s), int(SIZE[1] * s)))
        for x, z, a, b in ovals:
            ImageDraw.Draw(im).ellipse([(x - a + SIZE[0] / 2) * s, (z - b + SIZE[1] / 2) * s, (x + a + SIZE[0] / 2) * s, (z + b + SIZE[1] / 2) * s], fill=255)
        layers.append(im.filter(ImageFilter.GaussianBlur(5)))
    Image.merge("RGB", layers).save(TEXTURES / "land_florida.png")


if __name__ == "__main__":
    build_cypress("cypress_a", 201, 16.0, 1)
    build_cypress("cypress_b", 202, 11.5, 1)
    build_cypress("cypress_far", 201, 15.0, 0)
    build_dwarf_cypress("dwarf_cypress", 205, 1)
    build_dwarf_cypress("dwarf_cypress_far", 205, 0)
    build_cypress_knees()
    build_stump()
    build_slash_pine("slash_pine", 206, 15.0, 1)
    build_slash_pine("slash_pine_far", 206, 15.0, 0)
    build_saw_palmetto("saw_palmetto", 1)
    build_saw_palmetto("saw_palmetto_far", 0)
    build_cabbage_palm("cabbage_palm", 208, 6.4, 1)
    build_cabbage_palm("cabbage_palm_far", 208, 6.4, 0)
    build_gumbo_limbo("gumbo_limbo", 1)
    build_gumbo_limbo("gumbo_limbo_far", 0)
    build_sawgrass("sawgrass", 211, 17, 1.45, 0.55, 1)
    build_sawgrass("marsh_grass", 212, 15, 0.62, 0.55, 0)
    build_alligator_flag()
    build_water_lily()
    build_flower("pickerelweed", 216, 6, 0.62, 0.22, "spike", (0.50, 0.42, 0.80))
    build_alligator()
    build_egret("great_egret", 217, (0.95, 0.95, 0.93), 1.0, False)
    build_egret("blue_heron", 218, (0.47, 0.53, 0.60), 1.15, True)
    build_bridge_bay()
    build_bridge_wing()
    build_tram_tie()
    build_stilt_camp()
    build_swamp_buggy()
    build_boiler()
    build_horizon()
    build_sky()
    build_spray()
    build_land_map()
    print("The models and textures of Florida are done.")
