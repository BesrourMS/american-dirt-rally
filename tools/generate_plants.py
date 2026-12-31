#!/usr/bin/env python3
"""Grows the plants of all stages: shapes in assets/models, pictures of bark, twigs and flowers in assets/textures/plants, and their
materials in assets/materials/plants.

    python3 tools/generate_plants.py [sheet ...]      (needs numpy, numba, opencv, pillow)

Each function below makes one sheet of pictures and all plants that use it. Sizes are in metres. Colours are linear and those of
real leaves: conifers reflect about 5 % of the light, dry grass 25 %. See plant_kit.py for how it works.
"""
import math
import sys

import numpy as np

from plant_kit import MODELS, ROOT, UP, Shape, Sheet, aside, bark_noise, distant, photograph, smoothstep, turned, unit

MATERIALS = ROOT / "assets" / "materials" / "plants"
C = lambda *q: np.array(q, float)


def material(name, sheet, **more):
    """Writes a material that uses a sheet."""
    MATERIALS.mkdir(parents=True, exist_ok=True)
    text = f"""[gd_resource type="ShaderMaterial" load_steps=4 format=3]

[ext_resource type="Shader" path="res://assets/materials/plant.gdshader" id="1"]
[ext_resource type="Texture2D" path="res://assets/textures/plants/{sheet}.webp" id="2"]
[ext_resource type="Texture2D" path="res://assets/textures/plants/{sheet}_detail.webp" id="3"]

[resource]
render_priority = 0
shader = ExtResource("1")
shader_parameter/colours = ExtResource("2")
shader_parameter/details = ExtResource("3")
"""
    for key, value in more.items():
        text += f"shader_parameter/{key} = {value}\n"
    (MATERIALS / f"{name}.tres").write_text(text)


def vary(rng, colour, spread=.12, hue=.05):
    return np.asarray(colour) * rng.normal(1, spread) * rng.normal(1, hue, 3)


# --------------------------------------------------------------------- bark
def rough_bark(rng, sheet, dark, light, plates=7, deep=.022, metres=1.6, length=3.2, tint=None):
    """Bark in long plates with furrows between them, as pines and cottonwoods have it."""
    w, h = int(sheet.w * sheet.bark_share), sheet.h
    v, u = np.mgrid[0:h, 0:w].astype(float)
    bend = bark_noise(rng, w, h, 1.8, (1, .5)) * .22
    across = np.abs((u / w * plates + bend + .5 * np.sin(v / h * 2 * np.pi * length + 2 * bend)) % 1 - .5) * 2
    along = np.abs((v / h * plates * length * .55 + bark_noise(rng, w, h, 1.7, (.6, 1)) * .30 + np.floor(u / w * plates + bend) * .37) % 1 - .5) * 2
    plate = smoothstep(.10, .55, across) * smoothstep(.02, .35, along)
    scales = bark_noise(rng, w, h, 1.0, (1, .35), 12)
    height = plate * deep + scales * .0011 + bark_noise(rng, w, h, .6, (1, .5), 60) * .0005
    tone = np.clip(plate * .75 + .12 * scales + .12, 0, 1.2)[..., None]
    colour = np.asarray(dark) * (1 - tone) + np.asarray(light) * tone
    if tint is not None:
        colour = colour * (1 + (np.asarray(tint) - 1) * np.clip(bark_noise(rng, w, h, 1.6, (1, .4)) * .4 + .4, 0, 1)[..., None])
    sheet.put_bark(colour * (1 + .10 * bark_noise(rng, w, h, .3, (1, .4), 40))[..., None], height, 1.0, metres)


def smooth_bark(rng, sheet, colour, deep=.003, metres=2.0, stripes=.10, marks=None):
    """Thin bark with fine lines and, on aspens, black eyes where branches used to be."""
    w, h = int(sheet.w * sheet.bark_share), sheet.h
    v, u = np.mgrid[0:h, 0:w].astype(float)
    lines = bark_noise(rng, w, h, 1.1, (.10, 1), 20)
    clouds = bark_noise(rng, w, h, 1.7, (.7, 1), 2)
    height = lines * deep * .20 + clouds * deep * .4
    tone = 1 + stripes * lines + .10 * clouds
    picture = np.asarray(colour) * tone[..., None]
    if marks:
        count, ink = marks
        for _ in range(count):
            x, y, a, b = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(.05, .17) * w, rng.uniform(.004, .013) * h
            du, dv = (u - x + w / 2) % w - w / 2, (v - y + h / 2) % h - h / 2
            dv = dv - np.abs(du) * .10 * rng.uniform(-.2, 1.0)
            eye = np.exp(-((du / a) ** 2 + (dv / b) ** 2) ** 1.5) * (1 + .35 * lines)
            picture = picture * (1 - np.clip(eye, 0, 1)[..., None]) + np.asarray(ink) * np.clip(eye, 0, 1)[..., None]
            height = height - eye * deep * 1.2
    sheet.put_bark(np.clip(picture, .005, 1), height, 1.0, metres)


# --------------------------------------------------------------- twigs, modelled
def needle_twig(s, rng, path, length, angle, colour, tip, gap=.004, width=.0018, rows=5, fall=0.0, share=(0, 1)):
    """Needles all round a twig."""
    path = np.asarray(path, float)
    run = np.concatenate(([0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))))
    for d in np.arange(run[-1] * share[0], run[-1] * share[1], gap):
        k = min(np.searchsorted(run, d, side="right") - 1, len(path) - 2)
        t = (d - run[k]) / max(run[k + 1] - run[k], 1e-9)
        here, way = path[k] * (1 - t) + path[k + 1] * t, unit(path[k + 1] - path[k])
        side = aside(way)
        for r in range(rows):
            a = 2 * math.pi * (r + rng.random()) / rows
            out = turned(side, way, a)
            go = unit(way * math.cos(angle) + out * math.sin(angle) + rng.normal(0, .12, 3) - UP * fall)
            c = vary(rng, colour * (1 - d / run[-1] * .6) + tip * d / run[-1] * .6, .16, .04)
            q = here + go * length * rng.uniform(.75, 1.1)
            across = unit(np.cross(go, (0, 0, 1))) * width / 2
            n = unit(np.cross(across, go))
            n = n if n[2] > 0 else -n
            s.add([here - across, here + across, q], [unit(n - across * 300), unit(n + across * 300), n], (0, 0), [c * .75, c * .75, c], [(0, 1, 2)])


def wander(rng, start, way, length, steps=6, bend=.15, pull=(0, 0, 0)):
    """A path that grows in a direction and strays a little."""
    path, way = [np.asarray(start, float)], unit(way)
    for _ in range(steps):
        way = unit(way + rng.normal(0, bend, 3) * (1, 1, .35) + np.asarray(pull, float) / steps)
        path.append(path[-1] + way * length / steps)
    return np.array(path)


def spruce_bough(rng, length=2.0, green=C(.036, .058, .034), tip=C(.078, .118, .058), needle=.026, lean=.95, hanging=False, full=1.0):
    """A flat branch with side twigs, seen from above. Or, `hanging`, from the side: a curtain of twigs below a branch."""
    s = Shape()
    stem = wander(rng, (0, 0, 0), (0, 1, 0), length, 10, .03)
    s.tube(stem, np.linspace(.013, .002, 11), 5, C(.10, .07, .05))
    needle_twig(s, rng, stem, needle, .8, green, tip, .004, .0036, 5, share=(.10, 1))
    n = int(length * (21 if hanging else 15) * full)
    for i in range(n):
        at = (i + rng.uniform(-.4, .4)) / n * .96 + .03
        k = at * 10
        root = stem[int(k)] * (1 - k % 1) + stem[min(int(k) + 1, 10)] * (k % 1)
        side = 1 if i % 2 or hanging else -1
        reach = length * (.24 if hanging else .30) * (math.sin(math.pi * min(at * .80 + .22, 1)) ** .6) * rng.uniform(.40, 1.35)
        go = (.95, rng.uniform(-.05, .45), rng.uniform(-.2, .2)) if hanging else (side * .82, .62, rng.uniform(-.25, .15))
        twig = wander(rng, root, go, reach, 5, .09, (.6, 0, 0) if hanging else (0, .25, -.15))
        s.tube(twig, np.linspace(.005, .0015, 6), 3, C(.11, .08, .05))
        needle_twig(s, rng, twig, needle, lean, green, tip, .0040, .0036, 5)
        for j in range(int(reach / .040)):
            t = (j + 1) / (reach / .040 + 1)
            root2 = twig[int(t * 5)] * (1 - t * 5 % 1) + twig[min(int(t * 5) + 1, 5)] * (t * 5 % 1)
            go = unit(twig[-1] - twig[0])
            sub = wander(rng, root2, turned(go, (0, 0, 1), (1 if j % 2 else -1) * rng.uniform(.5, .95)), reach * .42 * (1 - t * .6) * rng.uniform(.6, 1.2), 3, .08)
            needle_twig(s, rng, sub, needle, lean, green, tip, .0044, .0036, 4)
    return s


def pine_brush(rng, size=.80, needle=.13, green=C(.052, .078, .034), tip=C(.105, .135, .055), tufts=7, straight=.75):
    """The end of a pine branch: twigs with a brush of long needles each."""
    s = Shape()
    stem = wander(rng, (0, 0, 0), (0, 1, 0), size * .66, 6, .08)
    s.tube(stem, np.linspace(.012, .005, 7), 5, C(.13, .085, .055))
    ends = [stem[-3:]]
    for i in range(tufts):
        t = rng.uniform(.12, .85)
        root = stem[int(t * 6)]
        a = (1 if i % 2 else -1) * rng.uniform(.5, 1.2)
        twig = wander(rng, root, turned(UP, (0, 0, 1), a) + C(0, 0, rng.uniform(-.4, .5)), size * rng.uniform(.18, .34), 4, .10, (0, .3, 0))
        s.tube(twig, np.linspace(.006, .004, 5), 4, C(.14, .09, .06))
        ends.append(twig[-3:])
    for e in ends:
        needle_twig(s, rng, e, needle, straight, green, tip, .0021, .0024, 5, .10)
    return s


def leafy_twig(rng, length, count, leaf, colours, outline=None, hang=0.0, spread=1.1, stalk=.02, bark=C(.12, .09, .06), sides=4, fold=.2, twigs=3, aspect=.9):
    """A twig with broad leaves. `leaf` = their length, shortest and longest."""
    s = Shape()
    stem = wander(rng, (0, 0, 0), (0, 1, 0), length * .86, 7, .10)
    s.tube(stem, np.linspace(.006, .002, 8), 4, bark)
    paths = [stem]
    for i in range(twigs * 2):
        t = rng.uniform(.10, .80)
        a = (1 if i % 2 else -1) * rng.uniform(.45, .95)
        side = wander(rng, stem[int(t * 7)], turned(UP, (0, 0, 1), a) + C(0, 0, rng.uniform(-.5, .5)), length * (1 - t) * rng.uniform(.45, .75), 5, .12)
        s.tube(side, np.linspace(.004, .0015, 6), 3, bark)
        paths.append(side)
    weight = np.array([np.linalg.norm(np.diff(p, axis=0), axis=1).sum() for p in paths])
    for _ in range(count):
        p = paths[rng.choice(len(paths), p=weight / weight.sum())]
        k = rng.uniform(.08, .999) * (len(p) - 1)
        root = p[int(k)] * (1 - k % 1) + p[int(k) + 1] * (k % 1)
        way = unit(p[int(k) + 1] - p[int(k)])
        go = unit(turned(way, (0, 0, 1), rng.choice((-1, 1)) * rng.uniform(.3, spread)) + C(0, -hang, rng.uniform(-.5, .7)))
        big = rng.uniform(*leaf)
        stem_end = root + go * stalk
        colour = vary(rng, colours[rng.integers(len(colours))], .14, .05)
        s.leaf(stem_end, unit(go + C(0, -hang * .5, 0)), unit(rng.normal(0, .55, 3) + C(0, .25, 1)), big, big * aspect, colour * .92, colour * 1.08, rng.uniform(0, .6), fold, outline, sides)
    return s


ROUND = lambda q: math.sin(math.pi * min(max(q, 0) ** .62, 1)) ** .62
HEART = lambda q: (min(q * 7, 1) * (1 - q) ** .72) * 1.12
LANCE = lambda q: math.sin(math.pi * min(q ** .8, 1)) ** 1.1
OVAL = lambda q: math.sin(math.pi * q) ** .7


# ---------------------------------------------------------------------- trees
def outward(centre, up=.45, own=.25):
    """Normals as if the whole crown were one round thing: that is how a tree catches the light."""
    centre = np.asarray(centre, float)

    def n(place, face):
        out = unit((place - centre) * (1, .8, 1))
        face = face if np.dot(face, out) > 0 else -face
        return unit(out + UP * up + face * own)
    return n


def conifer(rng, sheet, flat, curtains, height, spread, low, whorls, per_whorl, droop=(.75, -.40), trunk=.11, wide=.62, ragged=.18, lean=0.0, bark_along=.6, shape=.80, smallest=.30):
    """A tree of one straight trunk with whorls of boughs: flat ones, and twigs that hang from them like curtains."""
    s = Shape()
    top = C(rng.normal(0, lean) * height * .1, height, rng.normal(0, lean) * height * .1)
    path = np.array([C(0, -.4, 0), C(0, .15, 0), top * .3, top * .65, top * .985])
    s.tube(path, trunk * np.array([1.7, 1.2, .82, .45, .05]), 7, (.34, .32, .31), sheet.bark, bark_along)
    for i in range(whorls):
        q = i / (whorls - 1)
        y = low + (height * .975 - low) * q ** .76
        core = top * (y / height)
        core[1] = y
        reach = max(spread * ((1 - q) ** shape * (1 - ragged * .5) + .03) * min(q * 6 + .62, 1), smallest)
        turn = rng.random() * 6.3
        for k in range(per_whorl if q < .8 else max(per_whorl - 2, 3)):
            a = turn + 2 * math.pi * k / per_whorl + rng.normal(0, .18)
            big = max(reach * rng.uniform(1 - ragged * 1.7, 1 + ragged * .8), smallest * .8)
            core = core + UP * rng.normal(0, .06) * (1 - q)
            rise = droop[1] * (1 - q) + droop[0] * q ** 1.5 + 1.1 * smoothstep(.78, 1, q) + rng.normal(0, .08)
            if q > .97:  # The leader.
                rise, big = 7.0, height * .125
                core = core * (1, 0, 1) + UP * (height * .90)
            out = C(math.cos(a), 0, math.sin(a))
            way = unit(out + UP * rise)
            face = unit(np.cross(np.cross(way, UP), way))
            tone = lambda p, core=core, reach=reach: np.ones(3) * (.30 + .70 * smoothstep(.10, .95, math.hypot(p[0] - core[0], p[2] - core[2]) / max(reach, .3)))
            n_ = lambda p, f, core=core: unit(unit((p - core) * (1, 0, 1) + 1e-6) * .85 + UP * .50 + (f if f[1] > 0 else -f) * .25)
            slim = 1 - .45 * smoothstep(.82, 1, q)
            s.card(core, way, face, big, (big * wide + .12) * slim if q <= .97 else big * .30, flat[rng.integers(len(flat))], tone, 3 if big > .9 else 2, -.45 if big > .7 else -.2, n_)
            if q > .97:
                continue
            s.card(core, unit(way + UP * .04), unit(np.cross(-UP, way)), big * 1.02, (min(big * .62, .78) + .10) * slim * rng.uniform(.75, 1.15), curtains[rng.integers(len(curtains))], tone, 2, 0.0, n_, 0.04)
            # Twigs that hang outside, one above the other like shingles, and hide the trunk.
            for share in ((.34, .66) if big > .9 else (.45,) if big > .4 and q < .9 else ()):
                b = a + rng.uniform(-.55, .55)
                over = C(math.cos(b), 0, math.sin(b))
                down = unit(over * rng.uniform(.35, .85) - UP + aside(over) * rng.normal(0, .25))
                size = (.34 + big * .30) * rng.uniform(.75, 1.2)
                s.card(core + over * big * share * .8 + UP * (rise * big * share * .8 + .12), down, unit(over + UP * .5), size, size * .80, flat[rng.integers(len(flat))], tone, 1, 0, n_)
    return s


def grown(rng, sheet, height, spread, levels, trunk, cards, card_size, count, fork=.35, first=.3, limbs=6, rise=.8, bark_along=.6, stems=1, lean=.12, pull=.15, up=.45, per_end=3, centre=None, crown=None, sides=(8, 6, 4), twig_len=.55, flat=1.0, base=-.4, dark=.38, cross=True, kinks=.12):
    """A tree that forks: trunk, limbs, branches, and cards with twigs at all ends."""
    s, ends = Shape(), []

    def branch(start, way, length, radius, level):
        steps = 5 if level == 0 else 4 if level == 1 else 3
        path = wander(rng, start, way, length, steps, kinks * (1 + .5 * level), (0, pull * (1 if level else .3), 0))
        end = radius * (.50 if level == 0 else .30)
        r = np.linspace(radius, end, steps + 1)
        if level == 0:
            r[0] *= 1.45
        if radius > .008:
            s.tube(path, r, sides[min(level, len(sides) - 1)], (1, 1, 1), sheet.bark, bark_along)
        if level >= levels:
            for k in range(1, steps + 1):
                ends.append((path[k], unit(path[k] - path[k - 1])))
            return
        n = limbs if level == 0 else max(int(limbs * .62), 2)
        for i in range(n):
            t = first + (1 - first) * (i + rng.uniform(.1, .9)) / n if level == 0 else .30 + .70 * (i + rng.uniform(.2, .8)) / n
            k = min(t * steps, steps - .001)
            root = path[int(k)] * (1 - k % 1) + path[int(k) + 1] * (k % 1)
            along = unit(path[int(k) + 1] - path[int(k)])
            a = 2.4 * i + rng.uniform(-.5, .5)
            out = turned(aside(along), along, a)
            go = unit(along * rise * (.55 + .6 * t) + out * (1 if level == 0 else .85))
            go = unit(go * (1, flat, 1))
            size = length * (twig_len if level else spread / max(length, .1)) * rng.uniform(.75, 1.15) * ((1.15 - .55 * t) if level == 0 else 1)
            branch(root, go, size, max(np.interp(t, (0, 1), (radius, end)) * .62, .004), level + 1)
        ends.append((path[-1], unit(path[-1] - path[-2])))

    for i in range(stems):
        a = 2 * math.pi * i / max(stems, 1) + rng.random()
        out = C(math.cos(a), 0, math.sin(a)) if stems > 1 else C(rng.normal(0, 1), 0, rng.normal(0, 1)) * .4
        foot = C(0, base, 0) + (out * trunk * 1.2 if stems > 1 else 0)
        branch(foot, unit(UP + out * lean * (3 if stems > 1 else 1)), (height * (.72 if levels else 1)) * rng.uniform(.88, 1.05), trunk * (1 if stems == 1 else .75), 0)
    places = np.array([e[0] for e in ends])
    middle = np.asarray(centre if centre is not None else (0, places[:, 1].mean() * .92, 0), float)
    far = np.percentile(np.linalg.norm((places - middle), axis=1), 92)
    n_ = outward(middle, up)
    chosen = rng.permutation(len(ends))
    made = 0
    while made < count:
        for i in chosen:
            here, way = ends[i]
            for _ in range(per_end):
                go = unit(way + rng.normal(0, .75, 3) + unit(here - middle + 1e-6) * .55 + UP * .12)
                size = rng.uniform(*card_size)
                face = unit(np.cross(go, rng.normal(0, 1, 3)))
                tone = lambda p: np.ones(3) * (dark + (1 - dark) * smoothstep(.30, 1.0, np.linalg.norm((p - middle)) / far))
                area = cards[rng.integers(len(cards))]
                s.card(here - go * size * .12, go, face, size, size * (area[2] - area[0]) * sheet.w / ((area[3] - area[1]) * sheet.h), area, tone, 1, 0, n_)
                made += 1
                if made >= count:
                    return s
    return s


def fit(s, height):
    """Brings a plant to a height above the ground, without touching what is under it."""
    top = max(v[:, 1].max() for v in s.v)
    return s.place(scale=height / top)


def spruces():
    rng = np.random.default_rng(1)
    sheet = Sheet("spruce")
    rough_bark(rng, sheet, C(.055, .042, .034), C(.23, .185, .155), 9, .010, 1.4, 4.5, (1.15, .92, .80))
    flat = [sheet.put(276 + 352 * i, 12, photograph(spruce_bough(np.random.default_rng(10 + i)), (-.64, -.03, .64, 2.05), (344, 552), shade=.55, reach=.05)) for i in range(3)]
    hang = [sheet.put(276 + 262 * i, 580, photograph(spruce_bough(np.random.default_rng(60 + i), hanging=True), (-.04, -.03, .58, 2.05), (254, 852), shade=.45, reach=.05)) for i in range(4)]
    old = dict(green=C(.046, .062, .036), tip=C(.078, .098, .050))  # For the treeline.
    low = [sheet.put(276 + 352 * i, 1450, photograph(spruce_bough(np.random.default_rng(20 + i), **old), (-.64, -.03, .64, 2.05), (344, 552), shade=.6, reach=.05)) for i in range(2)]
    a = conifer(np.random.default_rng(31), sheet, flat, hang, 12.5, 2.0, .45, 34, 6, ragged=.24)
    a.write("spruce_a")
    conifer(np.random.default_rng(32), sheet, flat, hang, 9.0, 1.72, .25, 26, 6, ragged=.26, trunk=.09).write("spruce_b")
    k = Shape()
    for i in range(5):  # Krummholz: spruces that the wind keeps on the ground, all leaning one way.
        r = np.random.default_rng(40 + i)
        one = conifer(r, sheet, low, hang, r.uniform(.9, 1.55), r.uniform(.55, .8), .04, 8, 5, (.6, .0), .04, .8, .3, 0)
        lean = np.array(((1, .42, 0), (0, .94, 0), (0, 0, 1)))
        k.join(one.place((r.uniform(-.75, .95), 0, r.uniform(-.5, .5)), 1, lean))
    k.write("krummholz")
    snag = Shape()
    r = np.random.default_rng(50)
    path = np.array([(0, -.4, 0), (0, .2, 0), (.03, 2.8, .02), (-.05, 5.4, .06), (.04, 8.4, .02)])
    snag.tube(path, [.24, .17, .135, .09, .012], 8, C(.92, .98, 1.05), sheet.bark, .6)
    for i in range(26):
        y = r.uniform(1.4, 8.0)
        a_ = r.random() * 6.3
        limb = wander(r, (0, y, 0), (math.cos(a_), r.uniform(-.25, .35), math.sin(a_)), r.uniform(.25, 1.1) * (1.15 - y / 9), 3, .16)
        snag.tube(limb, [.028, .018, .010, .003], 4, C(.90, .96, 1.02), sheet.bark, .6)
    snag.write("snag")
    distant(sheet, "spruce_far", a, (1348, 12), (346, 1240))
    distant(sheet, "krummholz_far", k, (1348, 1300), (346, 330))
    sheet.save()
    material("spruce", "spruce", sway=.010, flutter=.010, translucency=.22, gloss=.12, view_width=round(346 / 2048, 5), through="Color(0.6, 0.72, 0.4, 1)")


def pines():
    rng = np.random.default_rng(2)
    sheet = Sheet("pine")
    rough_bark(rng, sheet, C(.050, .034, .026), C(.30, .185, .125), 6, .020, 1.8, 2.6, (1.2, .88, .72))
    brush = [sheet.put(268 + 350 * (i % 3), 12 + 350 * (i // 3), photograph(pine_brush(np.random.default_rng(10 + i)), (-.45, -.05, .45, .85), (342, 342), shade=.6, reach=.05)) for i in range(4)]
    # The limber pine of the high country: shorter needles, bluer.
    blue = [sheet.put(268 + 350 * i, 712, photograph(pine_brush(np.random.default_rng(20 + i), needle=.075, green=C(.050, .075, .046), tip=C(.092, .125, .070), tufts=10, straight=.6), (-.42, -.05, .42, .79), (342, 342), shade=.6, reach=.05)) for i in range(3)]
    # The slash pine of the south: needles as long as a hand and a half.
    long_ = [sheet.put(268 + 350 * i, 1062, photograph(pine_brush(np.random.default_rng(30 + i), needle=.20, green=C(.060, .088, .032), tip=C(.120, .155, .055), tufts=6, straight=.85), (-.50, -.05, .50, .95), (342, 342), shade=.6, reach=.06)) for i in range(3)]

    def pine(seed, height, spread, low, limbs, cards, size, trunk, count, flat=.75, top=.5, bend=.02, rise=.28):
        r, s = np.random.default_rng(seed), Shape()
        path = wander(r, (0, -.4, 0), UP, height + .1, 8, bend, (0, .4, 0))
        path[:, 0] -= path[1, 0]
        path[:, 2] -= path[1, 2]
        radii = trunk * np.linspace(1, .12, 9) ** .8
        radii[0] *= 1.35
        s.tube(path, radii, 9, (1, 1, 1), sheet.bark, .55)
        ends = []
        for i in range(limbs):
            q = (i + r.uniform(-.3, .3)) / (limbs - 1)
            y = low + (height * .97 - low) * np.clip(q, 0, 1)
            k = np.clip((y + .4) / (height + .1) * 8, 0, 7.99)
            root = path[int(k)] * (1 - k % 1) + path[int(k) + 1] * (k % 1)
            reach = spread * (max(math.sin(math.pi * min(q * (1 - top) + top, 1)), 0) ** .8 * .92 + .10) * r.uniform(.6, 1.12)
            a = 2.4 * i + r.uniform(-.4, .4)
            limb = wander(r, root, (math.cos(a), rise + .5 * q, math.sin(a)), reach, 5, .13, (0, .25, 0))
            s.tube(limb, np.linspace(.045 * trunk / .17 * (1.1 - .6 * q), .010, 6), 5, C(.85, .85, .85), sheet.bark, .55)
            for j in range(2, 6):
                ends.append((limb[j], unit(limb[j] - limb[j - 1]), root))
                if j < 5:
                    for side in (-1, 1):
                        way = unit(turned(unit(limb[j] - limb[j - 1]), UP, side * r.uniform(.6, 1.1)) + UP * .18)
                        twig = limb[j] + way * reach * .24 * r.uniform(.7, 1.2)
                        s.tube([limb[j], twig], [.012, .006], 3, C(.8, .8, .8), sheet.bark, .55)
                        ends.append((twig, way, root))
        for n in range(count):
            here, way, root = ends[n % len(ends)]
            core = C(root[0], root[1] - .25, root[2])
            go = unit(way * .75 + r.normal(0, .38, 3) + UP * .30)
            big = r.uniform(*size)
            tone = lambda p, core=core: np.ones(3) * (.42 + .58 * smoothstep(.2, 1.1, np.linalg.norm((p - core)) / spread * 1.5))
            n_ = lambda p, f, here=here, core=core: unit(unit(p - (here - UP * .25)) * .55 + unit(p - core) * .35 + UP * .45)
            s.card(here - go * big * .22, go, unit(np.cross(go, r.normal(0, 1, 3))), big, big, cards[r.integers(len(cards))], tone, 1, 0, n_)
        return s

    a = pine(41, 9.5, 2.45, 2.3, 30, brush, (.85, 1.25), .20, 560, top=.36)
    a.write("pine_a")
    b = pine(42, 7.0, 2.10, 1.3, 26, brush, (.80, 1.15), .16, 480, top=.36)
    b.write("pine_b")
    l = pine(43, 6.15, 2.25, .9, 22, blue, (.75, 1.10), .20, 470, bend=.06, top=.34, rise=.55)
    l.write("limber_pine")
    p = pine(44, 15.8, 2.75, 9.4, 24, long_, (1.0, 1.45), .21, 400, top=.38, rise=.45)
    p.write("slash_pine")
    distant(sheet, "pine_far", a, (1330, 12), (352, 600))
    distant(sheet, "limber_pine_far", l, (1330, 620), (352, 440))
    distant(sheet, "slash_pine_far", p, (1330, 1070), (352, 960))
    sheet.save()
    material("pine", "pine", sway=.009, flutter=.012, translucency=.25, gloss=.18, view_width=round(352 / 2048, 5), through="Color(0.62, 0.72, 0.32, 1)")


def junipers():
    rng = np.random.default_rng(3)
    sheet = Sheet("juniper", (1024, 2048), .1875)
    rough_bark(rng, sheet, C(.075, .056, .044), C(.33, .27, .225), 11, .009, 1.4, 1.0)

    def spray(seed):
        r, s = np.random.default_rng(seed), Shape()
        stem = wander(r, (0, 0, 0), (0, 1, 0), .52, 6, .10)
        s.tube(stem, np.linspace(.009, .003, 7), 4, C(.16, .11, .075))
        for i in range(24):  # Thin cords of scales, in dense bunches.
            t = r.uniform(.06, 1.0) * 5.99
            root = stem[int(t)] * (1 - t % 1) + stem[int(t) + 1] * (t % 1)
            twig = wander(r, root, turned(UP, (0, 0, 1), r.uniform(-1.15, 1.15)) + C(0, 0, r.uniform(-.7, .7)), r.uniform(.10, .24), 4, .16, (0, .3, 0))
            for j in range(9):
                k = r.uniform(.1, 1.0) * 3.99
                q = twig[int(k)] * (1 - k % 1) + twig[int(k) + 1] * (k % 1)
                cord = wander(r, q, unit(twig[-1] - twig[0]) + r.normal(0, .55, 3), r.uniform(.03, .075), 3, .15)
                c = vary(r, C(.075, .098, .046) if r.random() < .72 else C(.115, .130, .058), .18, .04)
                s.tube(cord, [.0042, .0040, .0034, .0015], 3, c)
            if r.random() < .5:
                s.tube([twig[2], twig[2] + C(.004, .006, .006)], [.0052, .0045], 5, C(.10, .13, .20), cap=True)
        return s

    cards = [sheet.put(200 + 270 * (i % 2), 12 + 420 * (i // 2), photograph(spray(10 + i), (-.21, -.02, .21, .64), (262, 412), shade=.6, reach=.04)) for i in range(6)]

    def bush(seed, height, spread, count):
        r = np.random.default_rng(seed)
        s = Shape()
        for i in range(5):
            a = i * 1.26 + r.random()
            limb = wander(r, (.06 * math.cos(a), -.3, .06 * math.sin(a)), (.40 * math.cos(a), 1, .40 * math.sin(a)), height * r.uniform(.6, .92), 6, .16)
            s.tube(limb, np.linspace(.085, .015, 7), 6, (1, 1, 1), sheet.bark, .7)
        lumps = [(C(r.uniform(-.35, .35) * spread * (1 - q), .35 + q * (height - .75), r.uniform(-.35, .35) * spread * (1 - q)), spread * (.72 - .42 * q) * r.uniform(.8, 1.15)) for q in np.linspace(0, 1, 9)]
        for n in range(count):
            c, big = lumps[r.integers(len(lumps))]
            out = unit(r.normal(0, 1, 3) * (1, .85, 1) + UP * .15)
            here = c + out * big * r.uniform(.72, 1.0)
            if here[1] < .10:
                here[1] = r.uniform(.05, .3)
            size = r.uniform(.42, .72)
            go = unit(out * .75 + UP * .55 + r.normal(0, .35, 3))
            depth = np.linalg.norm(here * (1, 0, 1)) / spread
            tone = lambda p, here=here, go=go: np.ones(3) * (.40 + .60 * smoothstep(-.25, .75, np.dot(p - here, go) / size)) * (.66 + .34 * smoothstep(0, .6, p[1] / height + .25))
            n_ = lambda p, f, c=c, out=out: unit(unit(p - c) * .8 + UP * .3 + out * .2)
            s.card(here - go * size * .55, go, unit(np.cross(go, r.normal(0, 1, 3))), size, size * .64, cards[r.integers(len(cards))], tone, 1, 0, n_)
        return s

    a = bush(41, 3.7, 1.18, 620)
    a.write("juniper")
    distant(sheet, "juniper_far", a, (200, 1290), (380, 620))
    sheet.save()
    material("juniper", "juniper", sway=.006, flutter=.004, translucency=.16, gloss=.12, view_width=round(380 / 1024, 5), through="Color(0.6, 0.7, 0.35, 1)")


def aspens():
    rng = np.random.default_rng(4)
    sheet = Sheet("aspen")
    smooth_bark(rng, sheet, C(.56, .55, .47), .004, 2.2, .05, (46, C(.045, .040, .036)))
    gold = [C(.62, .36, .035), C(.70, .43, .050), C(.55, .29, .025), C(.42, .36, .055)]
    june = [C(.105, .150, .038), C(.135, .185, .050), C(.085, .125, .034)]
    kinds = {}
    for name, colours, y in (("gold", gold, 12), ("june", june, 720)):
        kinds[name] = [sheet.put(268 + 345 * i, y, photograph(leafy_twig(np.random.default_rng(10 + i), .72, 95, (.042, .066), colours, ROUND, .55, 1.35, .035, C(.16, .14, .11), 5, .15, 4, .98), (-.34, -.04, .34, .88), (338, 460), shade=.40, reach=.07)) for i in range(3)]
        kinds[name] += [sheet.put(268 + 345 * i, y + 470, photograph(leafy_twig(np.random.default_rng(20 + i), .36, 34, (.042, .066), colours, ROUND, .55, 1.35, .035, C(.16, .14, .11), 5, .15, 2, .98), (-.24, -.03, .24, .30 + .03), (338, 232), shade=.40, reach=.07)) for i in range(3)]

    def aspen(seed, height, spread, cards, count):
        r = np.random.default_rng(seed)
        return fit(grown(r, sheet, height, spread * .62, 2, .105, cards, (.62, .95), count, first=.42, limbs=11, rise=.75, bark_along=.45, lean=.05, pull=.35, per_end=2, sides=(9, 5, 4), twig_len=.24, dark=.45, kinks=.06), height)

    for tail, cards in (("", kinds["gold"][:3]), ("_june", kinds["june"][:3])):
        a = aspen(41, 7.8, 1.45, cards, 330)
        a.write("aspen_a" if not tail else "aspen_june")
        if not tail:
            aspen(42, 6.1, 1.2, cards, 260).write("aspen_b")
        distant(sheet, "aspen_far" if not tail else "aspen_june_far", a, (1320, 12 if not tail else 1030), (360, 1000))
    sheet.save()
    material("aspen", "aspen", sway=.013, flutter=.030, translucency=.75, gloss=.42, view_width=round(360 / 2048, 5), through="Color(0.95, 0.85, 0.35, 1)")


def broadleaves():
    rng = np.random.default_rng(5)
    sheet = Sheet("broadleaf")
    rough_bark(rng, sheet, C(.065, .054, .043), C(.27, .235, .19), 5, .028, 2.0, 1.8)
    green = [C(.085, .125, .030), C(.110, .155, .040), C(.070, .105, .026), C(.150, .170, .045)]
    twigs = [sheet.put(268 + 345 * i, 12, photograph(leafy_twig(np.random.default_rng(10 + i), .85, 105, (.060, .095), green, HEART, .35, 1.25, .035, C(.17, .14, .10), 5, .18, 4, .95), (-.42, -.04, .42, 1.02), (338, 428), shade=.45, reach=.09)) for i in range(3)]
    willow = [C(.085, .112, .042), C(.115, .145, .058), C(.150, .160, .060)]
    low = [sheet.put(268 + 345 * i, 450, photograph(leafy_twig(np.random.default_rng(20 + i), .62, 130, (.045, .078), willow, LANCE, -.1, .75, .008, C(.20, .12, .07), 4, .25, 5, .30), (-.30, -.03, .30, .72), (338, 422), shade=.45, reach=.05)) for i in range(3)]
    tree = fit(grown(np.random.default_rng(41), sheet, 6.6, 1.35, 3, .21, twigs, (.80, 1.25), 620, first=.34, limbs=6, rise=.70, bark_along=.40, lean=.10, pull=.20, per_end=1, twig_len=.50, dark=.36, kinks=.10), 6.95)
    tree.write("broadleaf")
    bush = fit(grown(np.random.default_rng(44), sheet, 1.25, .34, 1, .020, low, (.42, .66), 130, first=.25, limbs=4, rise=.9, stems=9, lean=.24, pull=.25, per_end=2, sides=(4, 3), twig_len=.45, dark=.38, base=-.2), 1.18)
    bush.write("bush")
    distant(sheet, "broadleaf_far", tree, (1000, 1130), (520, 700))
    distant(sheet, "bush_far", bush, (268, 890), (260, 200))
    sheet.save()
    material("broadleaf", "broadleaf", sway=.012, flutter=.028, translucency=.60, gloss=.45, view_width=round(520 / 2048, 5), through="Color(0.72, 0.82, 0.25, 1)")
    material("bush", "broadleaf", sway=.03, flutter=.018, translucency=.55, gloss=.35, view_width=round(260 / 2048, 5), through="Color(0.72, 0.82, 0.25, 1)")


def feathery(rng, length, leaves, pairs, leaflet, colours, bark, angle=.95, fork=4, curl=.4, rachis=.09):
    """A twig with leaves that are feathers themselves: mesquite, palo verde, cypress."""
    s = Shape()
    stem = wander(rng, (0, 0, 0), (0, 1, 0), length * .82, 7, .12)
    s.tube(stem, np.linspace(.006, .002, 8), 4, bark)
    paths = [stem]
    for i in range(fork):
        t = rng.uniform(.1, .7)
        side = wander(rng, stem[int(t * 7)], turned(UP, (0, 0, 1), (1 if i % 2 else -1) * rng.uniform(.4, .9)) + C(0, 0, rng.uniform(-.4, .4)), length * (1 - t) * rng.uniform(.5, .8), 5, .14)
        s.tube(side, np.linspace(.004, .0015, 6), 3, bark)
        paths.append(side)
    for i in range(leaves):
        p = paths[rng.integers(len(paths))]
        k = rng.uniform(.08, .999) * (len(p) - 1)
        root = p[int(k)] * (1 - k % 1) + p[int(k) + 1] * (k % 1)
        go = unit(turned(unit(p[int(k) + 1] - p[int(k)]), (0, 0, 1), rng.choice((-1, 1)) * rng.uniform(.4, 1.3)) + C(0, 0, rng.uniform(-.6, .6)))
        rib = wander(rng, root, go, rachis * rng.uniform(.7, 1.3), 5, .10, (0, -curl, 0))
        s.tube(rib, [.0014] * 5 + [.0006], 3, bark)
        c = vary(rng, colours[rng.integers(len(colours))], .14, .04)
        face = unit(rng.normal(0, .5, 3) + C(0, .2, 1))
        for j in range(pairs):
            t = (j + .7) / pairs * 4.99
            q = rib[int(t)] * (1 - t % 1) + rib[int(t) + 1] * (t % 1)
            along = unit(rib[int(t) + 1] - rib[int(t)])
            side = unit(np.cross(along, face))
            for w in (-1, 1):
                s.leaf(q, unit(side * w * math.sin(angle) + along * math.cos(angle)), face, leaflet * rng.uniform(.8, 1.1) * (1 - .35 * abs(j / pairs - .4)), leaflet * .30, c * rng.uniform(.9, 1.1), None, 0, .1, OVAL, 2)
    return s


def desert_trees():
    rng = np.random.default_rng(6)
    sheet = Sheet("desert_tree")
    rough_bark(rng, sheet, C(.16, .135, .11), C(.50, .44, .37), 8, .008, 1.2, 1.6)
    olive = [C(.085, .115, .035), C(.105, .138, .045), C(.130, .150, .055)]
    mesq = [sheet.put(268 + 345 * i, 12, photograph(feathery(np.random.default_rng(10 + i), .60, 62, 13, .021, olive, C(.16, .11, .07)), (-.33, -.03, .33, .62), (338, 333), shade=.45, reach=.06)) for i in range(3)]

    def bloom(seed):  # Palo verde in spring: green twigs, hardly a leaf, all flowers.
        r = np.random.default_rng(seed)
        s = feathery(r, .60, 16, 6, .008, [C(.17, .22, .06)], C(.23, .27, .10), fork=9, rachis=.04)
        stem = [v for v in s.v[1:10]]
        for _ in range(230):
            q = stem[r.integers(len(stem))]
            here = q[r.integers(len(q))] + r.normal(0, .010, 3) + C(0, .01, .01)
            c = vary(r, C(.72, .52, .035), .10, .03)
            for k in range(5):
                a = k * 1.257 + r.random()
                s.leaf(here, (math.cos(a), math.sin(a), .35), (0, 0, 1), .011, .008, c, None, 0, 0, OVAL, 2)
        return s

    palo = [sheet.put(268 + 345 * i, 352, photograph(bloom(20 + i), (-.33, -.03, .33, .62), (338, 333), shade=.4, reach=.05)) for i in range(3)]

    def smoke(seed):  # Smoke tree: thorny twigs, grey as ash.
        r, s = np.random.default_rng(seed), Shape()

        def fork(root, way, length, radius, level):
            p = wander(r, root, way, length, 4, .10)
            s.tube(p, np.linspace(radius, radius * .4, 5), 3, vary(r, C(.40, .42, .36), .10, .03))
            if level < 4:
                for i in range(4 if level < 3 else 3):
                    fork(p[r.integers(1, 5)], turned(unit(way), (0, 0, 1), r.uniform(-.85, .85)) + C(0, 0, r.uniform(-.4, .4)), length * r.uniform(.42, .68), radius * .55, level + 1)
        fork(C(0, 0, 0), UP, .30, .006, 0)
        return s

    ash = [sheet.put(268 + 345 * i, 692, photograph(smoke(30 + i), (-.33, -.02, .33, .63), (338, 333), shade=.35, reach=.05)) for i in range(3)]
    waxy = [C(.075, .095, .026), C(.105, .120, .034), C(.140, .140, .040)]
    creo = [sheet.put(268 + 345 * i, 1032, photograph(leafy_twig(np.random.default_rng(40 + i), .52, 260, (.012, .020), waxy, OVAL, -.1, 1.0, .002, C(.10, .08, .065), 2, .2, 6, .5), (-.28, -.02, .28, .55), (338, 344), shade=.45, reach=.04)) for i in range(3)]
    wand = [sheet.put(268 + 200 * i, 1390, photograph(leafy_twig(np.random.default_rng(50 + i), .80, 170, (.016, .026), [C(.13, .19, .045), C(.16, .22, .06)], OVAL, -.3, .9, .004, C(.24, .23, .17), 2, .2, 0, .5), (-.055, 0, .055, .70), (80, 510), shade=.35, reach=.03)) for i in range(2)]

    def flame(seed):
        r, s = np.random.default_rng(seed), Shape()
        s.tube(wander(r, (0, 0, 0), UP, .22, 4, .05), [.004, .003, .003, .002, .001], 3, C(.35, .10, .05))
        for i in range(130):
            t = r.random() ** .8
            a = r.random() * 6.3
            s.leaf((0, .02 + t * .19, 0), (math.cos(a), .75, math.sin(a)), (math.sin(a), .3, 1), .028 * (1.15 - .6 * t), .008, vary(r, C(.62, .055, .020), .15, .04), None, .3, 0, OVAL, 2)
        return s

    fire = sheet.put(680, 1390, photograph(flame(60), (-.05, 0, .05, .24), (110, 264), shade=.35, reach=.02))
    distances = {}

    def low_tree(seed, height, spread, cards, size, count, stems, colour, trunk=.075, limbs=5, flat=.55, lean=.30, levels=2):
        s = grown(np.random.default_rng(seed), sheet, height, spread, levels, trunk, cards, size, count, first=.35, limbs=limbs, rise=.55, bark_along=.6, stems=stems, lean=lean, pull=.10, per_end=1, twig_len=.80, flat=flat, dark=.42, sides=(7, 5, 4), base=-.25, kinks=.16)
        for i, t in enumerate(s.t):
            if t[:, 0].max() <= .125:
                s.c[i] = s.c[i] * np.asarray(colour)
        return fit(s, height)

    m = low_tree(41, 3.5, .60, mesq, (.60, .95), 430, 3, C(.48, .44, .42))
    m.write("mesquite")
    p = low_tree(42, 3.95, .62, palo, (.60, .95), 380, 4, C(.62, .80, .34))
    p.write("palo_verde")
    t = low_tree(43, 3.0, .42, ash, (.55, .85), 330, 4, C(.70, .72, .66), .055)
    t.write("smoke_tree")
    c = fit(grown(np.random.default_rng(44), sheet, 1.9, .30, 1, .017, creo, (.42, .68), 150, first=.38, limbs=4, rise=.9, stems=9, lean=.26, pull=.15, per_end=2, sides=(4, 3), twig_len=.42, dark=.42, base=-.12), 1.85)
    for i, q in enumerate(c.t):
        if q[:, 0].max() <= .125:
            c.c[i] = c.c[i] * C(.45, .42, .40)
    c.write("creosote")
    o, r = Shape(), np.random.default_rng(45)
    for i in range(15):
        a = 2.4 * i
        path = wander(r, (.05 * math.cos(a), -.2, .05 * math.sin(a)), (.36 * math.cos(a), 1, .36 * math.sin(a)), r.uniform(3.2, 4.5), 7, .05, (.05 * math.cos(a), .15, .05 * math.sin(a)))
        o.tube(path, np.linspace(.026, .009, 8), 5, C(.66, .70, .52), sheet.bark, 1.4)
        for k in range(1, 7):
            way = unit(path[k + 1] - path[k])
            for f in (0, 1):
                face = turned(aside(way), way, f * 1.57 + r.random())
                o.card(path[k], way, face, np.linalg.norm(path[k + 1] - path[k]) * 1.02, .13, wand[(i + k) % 2], C(1, 1, 1) * r.uniform(.8, 1.05), 1, 0, lambda q, g: unit(q * (1, 0, 1) * .5 + g * .4 + UP * .3))
        way = unit(path[-1] - path[-2])
        for f in (0, 1):
            o.card(path[-1] - way * .03, way, turned(aside(way), way, f * 1.57), .26, .11, fire, (1, 1, 1), 1)
    o.write("ocotillo")
    distant(sheet, "mesquite_far", m, (1330, 12), (356, 300))
    distant(sheet, "palo_verde_far", p, (1330, 320), (356, 330))
    distant(sheet, "smoke_tree_far", t, (1330, 660), (356, 330))
    distant(sheet, "creosote_far", c, (1330, 1000), (356, 300))
    distant(sheet, "ocotillo_far", o, (1330, 1310), (356, 560))
    sheet.save()
    more = dict(view_width=round(356 / 2048, 5))
    material("desert_tree", "desert_tree", sway=.012, flutter=.012, translucency=.55, gloss=.30, through="Color(0.8, 0.82, 0.3, 1)", **more)


def fan(rng, blades, reach, width, colour, tip, split=.55, droop=.35, stalk=.5, sweep=2.6, dry=False):
    """The leaf of a fan palm. The stalk comes from below; the blades start at (0, stalk)."""
    s = Shape()
    s.tube([(0, 0, 0), (0, stalk * .5, .01), (0, stalk, 0)], [.014, .011, .009], 5, C(.20, .21, .07) if not dry else C(.30, .22, .13))
    for i in range(blades):
        a = (i / (blades - 1) - .5) * 2 * sweep + rng.normal(0, .02)
        long_ = reach * (1 - .30 * (abs(a) / sweep) ** 2) * rng.uniform(.90, 1.06)
        way = C(math.sin(a), math.cos(a), .10 if i % 2 else -.02)
        c = vary(rng, colour, .10, .03)
        s.leaf((0, stalk, 0), way, (0, 0, 1), long_, width, c * .85, vary(rng, tip, .12, .04), droop * rng.uniform(.4, 1.6), .45 if i % 2 else -.35, lambda q: min(q * 2.4 + .06, 1) * (1 - max(q - split, 0) / (1 - split)) ** .8, 6)
        if rng.random() < .5:  # Threads between the blades.
            q = C(math.sin(a), math.cos(a), .1) * long_ * .75 + C(0, stalk, .02)
            s.tube(wander(rng, q, way + rng.normal(0, .5, 3) - UP * .6, reach * .22, 3, .3), [.0012] * 4, 3, C(.45, .38, .24))
    return s


def palms():
    rng = np.random.default_rng(7)
    sheet = Sheet("palm")
    w, h = int(sheet.w * sheet.bark_share), sheet.h  # Rings where leaves used to be.
    v, u = np.mgrid[0:h, 0:w].astype(float)
    ring = (v / h * 46 + bark_noise(rng, w, h, 1.8, (1, .6)) * .10) % 1
    grain = bark_noise(rng, w, h, .9, (1, .12), 14)
    height = smoothstep(0, .25, ring) * smoothstep(1, .80, ring) * .006 + grain * .0008
    sheet.put_bark((C(.27, .235, .195) * (1 + .16 * grain[..., None])) * (.55 + .45 * smoothstep(0, .16, ring))[..., None], height, 1.0, 2.6)
    green, tip = C(.075, .105, .035), C(.13, .155, .055)
    cab = [sheet.put(268 + 460 * i, 12, photograph(fan(np.random.default_rng(10 + i), 46, .95, .052, green, tip, .50, .75, .55, 2.75), (-.98, -.10, .98, 1.62), (452, 397), shade=.35, reach=.10)) for i in range(2)]
    desert = [sheet.put(268 + 460 * i, 420, photograph(fan(np.random.default_rng(20 + i), 44, 1.0, .058, C(.095, .130, .055), C(.17, .19, .09), .55, .45, .65, 2.3), (-1.02, -.02, 1.02, 1.75), (452, 392), shade=.35, reach=.10)) for i in range(2)]
    dead = [sheet.put(268 + 460 * i, 822, photograph(fan(np.random.default_rng(30 + i), 40, 1.0, .050, C(.30, .225, .14), C(.38, .30, .20), .45, 1.2, .6, 1.7, True), (-1.0, -.02, 1.0, 1.68), (452, 384), shade=.5, reach=.10)) for i in range(2)]
    saw = [sheet.put(268 + 380 * i, 1216, photograph(fan(np.random.default_rng(40 + i), 26, .52, .036, C(.095, .135, .055), C(.16, .195, .085), .30, .12, .36, 1.75), (-.54, -.02, .54, .92), (372, 324), shade=.35, reach=.06)) for i in range(3)]

    def palm(seed, height, trunk, count, fronds, size, skirt=0, bend=.05, boots=False, dead_size=(1.0, 1.4)):
        r, s = np.random.default_rng(seed), Shape()
        path = wander(r, (0, -.6, 0), UP, height * .86 + .6, 9, bend, (0, .5, 0))
        path[:, 0] -= path[1, 0]
        path[:, 2] -= path[1, 2]
        s.tube(path, trunk * np.array([1.35, 1.1, 1, .98, .97, .96, .95, .94, .95, .9]), 10, (1, 1, 1), sheet.bark, .385)
        top = path[-1]
        for i in range(count):
            q = i / count
            a = 2.4 * i + r.uniform(-.2, .2)
            rise = 1.45 - 2.35 * q + r.normal(0, .10)
            way = unit(C(math.cos(a), math.tan(np.clip(rise, -1.3, 1.45)), math.sin(a)))
            face = unit(np.cross(np.cross(way, UP + C(1e-3, 0, 0)), way))
            big = r.uniform(*size)
            area = fronds[r.integers(len(fronds))]
            tone = C(1, 1, 1) * (.62 + .38 * (1 - q)) * r.uniform(.88, 1.08)
            n_ = lambda p, f: unit((f if f[1] > 0 else -f) * .5 + unit(p - top + 1e-6) * .5 + UP * .35)
            s.card(top - UP * .12 + unit(way * (1, 0, 1)) * trunk * .7, way, face, big, big * (area[2] - area[0]) * sheet.w / ((area[3] - area[1]) * sheet.h), area, tone, 5, .75 + .5 * q, n_, .5, -.16)
        for i in range(skirt):  # Dead leaves that never fall.
            q = i / max(skirt, 1)
            a = 2.4 * i
            y = top[1] - .25 - q * height * .34
            big = r.uniform(*dead_size)
            way = unit(C(math.cos(a) * .42, -1, math.sin(a) * .42))
            face = unit(np.cross(np.cross(way, C(math.cos(a), 0, math.sin(a))), way))
            k = np.interp(y, path[:, 1], np.arange(len(path)))
            core = path[int(k)] * (1 - k % 1) + path[min(int(k) + 1, 9)] * (k % 1)
            s.card(core + C(math.cos(a), 0, math.sin(a)) * trunk * .8, way, face, big, big * .92, dead[i % 2], C(1, 1, 1) * r.uniform(.7, 1.05) * (.75 + .25 * q), 2, -.25, lambda p, f, a=a: unit(C(math.cos(a), .25, math.sin(a)) + f * .2), .5, -.12)
        return s

    c = palm(41, 8.2, .17, 38, cab, (1.55, 2.05), 5, .05, dead_size=(1.0, 1.3))
    c.write("cabbage_palm")
    f = palm(42, 7.8, .27, 36, desert, (1.7, 2.2), 70, .02, dead_size=(1.2, 1.7))
    f.write("fan_palm")
    t = palm(43, 12.9, .29, 36, desert, (1.7, 2.2), 95, .02, dead_size=(1.2, 1.7))
    t.write("fan_palm_tall")
    s, r = Shape(), np.random.default_rng(44)
    for i in range(24):
        a = 2.4 * i
        way = unit(C(math.cos(a), r.uniform(.5, 1.9), math.sin(a)))
        big = r.uniform(.62, .98)
        foot = C(math.cos(a), 0, math.sin(a)) * r.uniform(.02, .38) + C(r.normal(0, .12), 0, r.normal(0, .12))
        s.card(foot, way, unit(np.cross(np.cross(way, UP), way)), big, big * 1.12, saw[i % 3], C(1, 1, 1) * r.uniform(.75, 1.08), 3, .45, lambda p, g: unit((g if g[1] > 0 else -g) * .6 + UP * .6), .5, -.15)
    s.write("saw_palmetto")
    distant(sheet, "cabbage_palm_far", c, (1200, 12), (400, 660))
    distant(sheet, "fan_palm_far", f, (1200, 690), (400, 620))
    distant(sheet, "fan_palm_tall_far", t, (1200, 1320), (400, 716))
    distant(sheet, "saw_palmetto_far", s, (268, 1560), (400, 200))
    sheet.save()
    material("palm", "palm", sway=.010, flutter=.012, translucency=.42, gloss=.55, view_width=round(400 / 2048, 5), through="Color(0.75, 0.85, 0.3, 1)")


def swamp_trees():
    rng = np.random.default_rng(8)
    sheet = Sheet("swamp_tree")
    rough_bark(rng, sheet, C(.13, .115, .10), C(.44, .41, .37), 10, .007, 1.6, 3.0)
    lace = [C(.105, .150, .045), C(.130, .175, .055), C(.090, .130, .040)]
    cyp = [sheet.put(268 + 345 * i, 12, photograph(feathery(np.random.default_rng(10 + i), .72, 80, 20, .013, lace, C(.20, .13, .08), 1.15, 5, .5, .12), (-.36, -.03, .36, .74), (338, 361), shade=.42, reach=.07)) for i in range(3)]
    gloss = [C(.075, .115, .028), C(.095, .140, .036), C(.120, .160, .045)]
    gum = [sheet.put(268 + 345 * i, 380, photograph(leafy_twig(np.random.default_rng(20 + i), .75, 95, (.065, .100), gloss, LANCE, .25, 1.1, .02, C(.28, .15, .09), 5, .18, 4, .52), (-.38, -.03, .38, .92), (338, 422), shade=.45, reach=.09)) for i in range(3)]

    def moss(seed):  # Spanish moss.
        r, s = np.random.default_rng(seed), Shape()
        for i in range(210):
            p = wander(r, (r.normal(0, .055), -r.uniform(0, .25), r.normal(0, .03)), (r.normal(0, .12), -1, 0), r.uniform(.25, .75), 7, .22, (0, -.8, 0))
            s.tube(p, [.0022] * 7 + [.0008], 3, vary(r, C(.27, .30, .235), .14, .03))
        return s

    beard = [sheet.put(268 + 170 * i, 812, photograph(moss(30 + i), (-.17, -.96, .17, .02), (162, 460), shade=.4, reach=.04)) for i in range(3)]

    def cypress(seed, height, trunk, spread, low, limbs, count, size, foot=2.4, mosses=26, thin=.55):
        r, s = np.random.default_rng(seed), Shape()
        path = wander(r, (0, -1.0, 0), UP, height * .97 + 1, 9, .02, (0, .4, 0))
        path[:, 0] -= path[1, 0]
        path[:, 2] -= path[1, 2]
        path = np.insert(path, 1, [C(path[0, 0], -.1, path[0, 2]), C(path[0, 0] * .4, .7, path[0, 2] * .4)], axis=0)
        path = path[np.argsort(path[:, 1])]
        y = np.maximum(path[:, 1], 0)
        radii = trunk * (1 - .86 * y / height) * (1 + (foot - 1) * np.exp(-y / (height * .075)))
        s.tube(path, radii, 14, C(1, 1, 1), sheet.bark, .4, False, lambda a, d: 1 + .13 * math.exp(-max(d - 1, 0) / (height * .11)) * math.cos(a * 7))
        ends = []
        for i in range(limbs):
            q = (i + r.uniform(-.3, .3)) / (limbs - 1)
            q = min(max(q, 0), 1)
            yy = low + (height * .95 - low) * q
            root = C(np.interp(yy, path[:, 1], path[:, 0]), yy, np.interp(yy, path[:, 1], path[:, 2]))
            reach = spread * (.55 + .45 * math.sin(math.pi * min(q * .8 + .2, 1))) * r.uniform(.6, 1.1) * (1 - .35 * q)
            a = 2.4 * i + r.uniform(-.4, .4)
            limb = wander(r, root, (math.cos(a), .32, math.sin(a)), reach, 5, .15, (0, .15, 0))
            s.tube(limb, np.linspace(trunk * .24, .012, 6), 5, C(.9, .9, .9), sheet.bark, .5)
            for j in range(1, 6):
                ends.append((limb[j], unit(limb[j] - limb[j - 1])))
                for side in (-1, 1):
                    way = unit(turned(unit(limb[j] - limb[j - 1]), UP, side * r.uniform(.6, 1.2)) + UP * .15)
                    twig = limb[j] + way * reach * .28 * r.uniform(.6, 1.2)
                    s.tube([limb[j], twig], [.014, .006], 3, C(.8, .8, .8), sheet.bark, .5)
                    ends.append((twig, way))
        mid = C(0, low + (height - low) * .45, 0)
        n_ = outward(mid, .5, .25)
        for n in range(count):
            here, way = ends[n % len(ends)]
            go = unit(way * .7 + r.normal(0, .55, 3) * (1, .45, 1) + UP * .10)
            big = r.uniform(*size)
            tone = lambda p: np.ones(3) * (.50 + .50 * smoothstep(.15, 1.0, np.linalg.norm((p - mid) * (1, .6, 1)) / spread))
            s.card(here - go * big * .2, go, unit(np.cross(go, r.normal(0, 1, 3) * (1, .4, 1))), big, big * .935, cyp[r.integers(3)], tone, 1, 0, n_)
        for n in range(mosses):
            here, _ = ends[r.integers(len(ends))]
            a = r.random() * 6.3
            big = r.uniform(.8, 1.7) * (height / 16) ** .5
            for turn in (0, 1.57):
                s.card(here - UP * big, UP, (math.cos(a + turn), 0, math.sin(a + turn)), big, big * .35, beard[n % 3], C(1, 1, 1) * r.uniform(.8, 1.1), 1, 0, lambda p, f: unit(f * .4 + UP * .6 + (p - mid) * (1, 0, 1) * .15))
        return s

    a = cypress(41, 16.6, .33, 3.7, 6.2, 26, 470, (.95, 1.45))
    a.write("cypress_a")
    cypress(42, 12.0, .23, 2.6, 4.2, 22, 380, (.80, 1.2), mosses=16).write("cypress_b")
    d = cypress(43, 4.6, .075, 1.15, 1.9, 13, 70, (.40, .62), 2.8, 3)
    d.write("dwarf_cypress")
    g = grown(np.random.default_rng(44), sheet, 7.8, 1.5, 3, .20, gum, (.85, 1.25), 620, first=.30, limbs=6, rise=.60, bark_along=.45, lean=.12, pull=.16, per_end=1, twig_len=.58, dark=.36, kinks=.17)
    for i, t in enumerate(g.t):
        if t[:, 0].max() <= .125:
            g.c[i] = g.c[i] * C(.82, .56, .43)
    g = fit(g, 8.1)
    g.write("gumbo_limbo")
    k, r = Shape(), np.random.default_rng(45)
    for i in range(11):
        x, z, y = r.normal(0, .55), r.normal(0, .55), r.uniform(.22, 1.0)
        k.tube([(x, -.4, z), (x, 0, z), (x + r.normal(0, .03), y * .55, z), (x + r.normal(0, .05), y * .9, z), (x, y, z)], C(.16, .125, .078, .055, .02) * (.7 + .5 * y), 8, C(.85, .72, .62), sheet.bark, .7, True)
    k.write("cypress_knees")
    u, r = Shape(), np.random.default_rng(46)
    u.tube([(0, -1, 0), (0, -.1, 0), (0, .45, 0), (.02, 1.1, 0), (.03, 1.95, .02), (.02, 1.60, .02), (0, 1.35, 0)], [1.15, 1.02, .72, .56, .52, .40, .02], 16, C(.66, .62, .58), sheet.bark, .4, False, lambda a, d: 1 + .16 * math.exp(-max(d - .9, 0) * .8) * math.cos(a * 8) + .05 * math.sin(a * 3 + 1))
    u.write("cypress_stump")
    distant(sheet, "cypress_far", a, (1310, 12), (366, 830))
    distant(sheet, "dwarf_cypress_far", d, (1310, 850), (366, 560))
    distant(sheet, "gumbo_limbo_far", g, (1310, 1420), (366, 400))
    sheet.save()
    material("swamp_tree", "swamp_tree", sway=.009, flutter=.014, translucency=.55, gloss=.35, view_width=round(366 / 2048, 5), through="Color(0.75, 0.85, 0.3, 1)")


def scrub():
    """Sagebrush, brittlebush, and everything in the desert that stings."""
    rng = np.random.default_rng(9)
    sheet = Sheet("scrub")
    rough_bark(rng, sheet, C(.13, .105, .085), C(.42, .37, .31), 10, .008, 1.0, .8)
    silver = [C(.19, .215, .150), C(.23, .255, .180), C(.165, .190, .125)]
    sage = [sheet.put(268 + 290 * i, 12, photograph(leafy_twig(np.random.default_rng(10 + i), .34, 230, (.020, .034), silver, LANCE, -.35, .8, .002, C(.19, .16, .125), 2, .3, 6, .30), (-.17, -.02, .17, .39), (282, 340), shade=.55, reach=.035)) for i in range(4)]

    def plume(seed, colour, height=.42, count=260, size=.011, width=.03):
        r, s = np.random.default_rng(seed), Shape()
        for k in range(3):
            p = wander(r, (r.normal(0, .02), 0, 0), (r.normal(0, .12), 1, 0), height * r.uniform(.75, 1), 6, .05)
            s.tube(p, np.linspace(.0024, .001, 7), 3, C(.26, .24, .17))
            for i in range(count // 3):
                t = r.uniform(.42, 1) * 5.99
                q = p[int(t)] * (1 - t % 1) + p[int(t) + 1] * (t % 1) + r.normal(0, width * .33, 3)
                s.leaf(q, r.normal(0, .5, 3) + UP * .6, r.normal(0, .5, 3) + C(0, 0, 1), size, size * .6, vary(r, colour, .16, .04), None, 0, .1, OVAL, 2)
        return s

    tops = [sheet.put(268 + 150 * i, 362, photograph(plume(20 + i, C(.33, .32, .18)), (-.09, 0, .09, .44), (142, 346), shade=.3, reach=.02)) for i in range(2)]
    grey = [C(.27, .30, .215), C(.33, .36, .260), C(.22, .25, .175)]
    brittle = [sheet.put(580 + 290 * i, 362, photograph(leafy_twig(np.random.default_rng(30 + i), .34, 85, (.036, .062), grey, HEART, -.2, .95, .012, C(.27, .28, .20), 4, .2, 5, .55), (-.18, -.02, .18, .40), (282, 330), shade=.5, reach=.04)) for i in range(2)]

    def daisy(s, r, here, face, petals, size, colour, eye, eye_size=.30):
        face = unit(face)
        side = aside(face)
        for k in range(petals):
            a = 2 * math.pi * k / petals + r.uniform(-.1, .1)
            s.leaf(here, turned(side, face, a) + face * .10, face, size * r.uniform(.9, 1.08), size * 3.4 / petals, vary(r, colour, .07, .02), None, .15, .1, OVAL, 3)
        for k in range(34):
            a, d = r.random() * 6.3, size * eye_size * math.sqrt(r.random())
            q = here + turned(side, face, a) * d + face * (.002 + .15 * (size * eye_size - d))
            s.leaf(q, face + r.normal(0, .3, 3), side, size * .10, size * .07, vary(r, eye, .2, .05), None, 0, 0, OVAL, 1)

    def suns(seed, stalks=7, tall=.40, size=.028, colour=C(.74, .46, .022), eye=C(.50, .26, .02)):
        r, s = np.random.default_rng(seed), Shape()
        for i in range(stalks):
            p = wander(r, (r.normal(0, .03), 0, r.normal(0, .02)), (r.normal(0, .30), 1, r.normal(0, .2)), tall * r.uniform(.65, 1), 5, .06)
            s.tube(p, np.linspace(.0022, .0014, 6), 3, C(.21, .25, .12))
            daisy(s, r, p[-1], r.normal(0, .4, 3) + C(0, .5, 1), 13, size, colour, eye)
        return s

    gold = [sheet.put(1170 + 215 * i, 362, photograph(suns(40 + i), (-.22, 0, .22, .44), (207, 207), shade=.2, reach=.03)) for i in range(3)]

    def mound(seed, height, spread, cards, count, size, stems=7, inner=.42, squash=.75, shell=.62, colour=C(1, 1, 1), up=.45):
        r, s = np.random.default_rng(seed), Shape()
        for i in range(stems):
            a = 2.4 * i
            p = wander(r, (0, -.12, 0), (math.cos(a) * spread / height * 1.1, 1, math.sin(a) * spread / height * 1.1), height * .82, 4, .18)
            s.tube(p, np.linspace(.022 * height, .006, 5), 4, C(.8, .78, .75), sheet.bark, .9)
        mid = C(0, height * .28, 0)
        for i in range(count):
            out = unit(r.normal(0, 1, 3) * (1, .8, 1) + UP * .35)
            here = mid + out * C(spread, height * squash, spread) * r.uniform(shell, 1.0)
            here[1] = max(here[1], .04)
            big = r.uniform(*size)
            go = unit(out * .7 + UP * .75 + r.normal(0, .30, 3))
            area = cards[r.integers(len(cards))]
            tone = lambda p, here=here, go=go, big=big: np.asarray(colour) * (inner + (1 - inner) * smoothstep(-.4, .5, np.dot(p - here, go) / big))
            s.card(here - go * big * .60, go, unit(np.cross(go, r.normal(0, 1, 3))), big, big * (area[2] - area[0]) * sheet.w / ((area[3] - area[1]) * sheet.h), area, tone, 1, 0, outward(mid - UP * .2, up, .15))
        return s

    base = mound(51, .92, .66, sage, 105, (.32, .50))
    r_ = np.random.default_rng(52)
    for i in range(40):
        a, d = 2.4 * i, .60 * math.sqrt((i + .5) / 40)
        here = C(math.cos(a) * d, .62 + .22 * (1 - d) + r_.normal(0, .04), math.sin(a) * d)
        area, big = (tops[i % 2], r_.uniform(.28, .42)) if i % 2 else (sage[i % 4], r_.uniform(.26, .38))
        go = unit(UP + C(math.cos(a), 0, math.sin(a)) * d * .7 + r_.normal(0, .12, 3))
        base.card(here - go * big * .25, go, turned(aside(go), go, r_.random() * 6.3), big, big * (area[2] - area[0]) * sheet.w / ((area[3] - area[1]) * sheet.h), area, C(1, 1, 1) * r_.uniform(.8, 1.1), 1, 0, outward((0, .2, 0), .5, .15))
    base.write("sagebrush")
    b = mound(53, .52, .46, brittle, 62, (.26, .40), 5)
    for i in range(20):
        a, d = 2.4 * i, .48 * math.sqrt((i + .5) / 20)
        go = unit(UP + C(math.cos(a), 0, math.sin(a)) * d * 1.3)
        b.card(C(math.cos(a) * d, .30, math.sin(a) * d), go, turned(aside(go), go, 2.4 * i), .46, .44, gold[i % 3], C(1, 1, 1), 1, 0, outward((0, 0, 0), .6, .15))
    b.write("brittlebush")

    # ------------------------------------------------- things with thorns
    def blade_skin(seed, colour, rim, tip):
        r, s = np.random.default_rng(seed), Shape()
        s.leaf((0, 0, 0), UP, (0, 0, 1), 1.0, .098, colour * .8, tip, 0, .5, lambda q: min(q * 7 + .55, 1) * (1 - q) ** .55, 14)
        for i in range(26):
            y = r.uniform(.05, .95)
            half = .049 * min(y * 7 + .55, 1) * (1 - y) ** .55
            for side in (-1, 1):
                s.tube([(side * half * .97, y, .03), (side * half * .99, y + .03, .03)], [.0022, .0022], 3, rim)
        return s

    yuc = sheet.put(268, 716, photograph(blade_skin(60, C(.115, .155, .070), C(.55, .52, .40), C(.17, .19, .09)), (-.05, 0, .05, 1.0), (60, 420), shade=0))
    aga = sheet.put(336, 716, photograph(blade_skin(61, C(.185, .225, .165), C(.30, .22, .15), C(.22, .20, .13)), (-.05, 0, .05, 1.0), (60, 420), shade=0))
    straw = sheet.put(404, 716, photograph(blade_skin(62, C(.33, .26, .16), C(.42, .36, .26), C(.38, .31, .20)), (-.05, 0, .05, 1.0), (60, 420), shade=0))

    def rosette(seed, count, length, width, area, low, base=0.0, stiff=.12, old=None):
        r, s = np.random.default_rng(seed), Shape()
        for i in range(count):
            q = i / count
            a = 2.4 * i
            rise = low + (1.45 - low) * q ** .8
            way = C(math.cos(a) * math.cos(rise), math.sin(rise), math.sin(a) * math.cos(rise))
            face = unit(np.cross(np.cross(way, UP + C(1e-3, 0, 0)), way))
            big = length * r.uniform(.8, 1.08) * (1 - .25 * q)
            s.card(C(math.cos(a) * .03, base, math.sin(a) * .03), way, face, big, width, old if old and q < .22 else area, lambda p: np.ones(3) * (.42 + .58 * smoothstep(0, length * .7, np.linalg.norm(p - C(0, base, 0)))), 2, stiff, lambda p, f: unit((f if f[1] > 0 else -f) + UP * .2), .5, .20)
        return s

    def bells(seed, height, count, colour, size=.034, width=.07, fall=1.0):
        r, s = np.random.default_rng(seed), Shape()
        s.tube([(0, 0, 0), (0, height, 0)], [.012, .004], 5, C(.24, .27, .13))
        for i in range(count):
            t = r.uniform(.12, 1)
            a = r.random() * 6.3
            out = C(math.cos(a), -.55 * fall, math.sin(a))
            here = C(0, t * height, 0) + C(math.cos(a), 0, math.sin(a)) * width * (1.1 - .7 * t) * r.uniform(.4, 1)
            for k in range(3):
                s.leaf(here, unit(out + r.normal(0, .30, 3)), unit(r.normal(0, 1, 3) + C(0, 0, 1)), size, size * .55, vary(r, colour, .08, .03), None, .3, .4, OVAL, 3)
        return s

    white = sheet.put(476, 716, photograph(bells(63, .75, 90, C(.62, .60, .46)), (-.13, 0, .13, .78), (140, 420), shade=.4, reach=.03))
    yellow = sheet.put(624, 716, photograph(bells(64, .62, 150, C(.62, .44, .05), .036, .11, -.6), (-.16, 0, .16, .66), (190, 400), shade=.45, reach=.04))
    y = rosette(71, 82, .72, .050, yuc, -.35, .22, .10, straw)
    y.tube([(0, -.1, 0), (0, .30, 0)], [.085, .06], 6, C(.6, .5, .4), sheet.bark, .8)
    for t in (0, 1.57):
        y.card((0, .62, 0), UP, (math.cos(t), 0, math.sin(t)), .74, .25, white, (1, 1, 1), 1, 0, lambda p, f: unit(f * .5 + UP * .5))
    y.write("yucca")
    yucca = y
    g = rosette(72, 46, .52, .080, aga, .05, .04, -.22)
    g.tube([(0, .1, 0), (.02, 1.4, 0), (0, 2.7, .02)], [.032, .024, .014], 6, C(.62, .68, .42), sheet.bark, .8)
    for i in range(16):
        q = i / 16
        a = 2.4 * i
        go = unit(C(math.cos(a), .35, math.sin(a)))
        for t in (0, 1.57):
            g.card((0, 1.75 + 1.25 * q, 0), go, turned(aside(go), go, t), .46 * (1.05 - .55 * q), .26, yellow, (1, 1, 1), 1, 0, outward((0, 1.9, 0), .4, .2))
    g.write("desert_agave")

    def fur(seed, colour, tip, count=1500, length=.030):
        r, s = np.random.default_rng(seed), Shape()
        for i in range(count):
            y, x = r.uniform(0, .30), r.uniform(-1, 1)
            here = C(x * .026, y, math.sqrt(max(1 - x * x, 0)) * .026)
            go = unit(C(x * 1.1, r.uniform(-.5, .8), .5) + r.normal(0, .3, 3))
            q = here + go * length * r.uniform(.6, 1.1)
            c = vary(r, colour, .12, .04)
            s.add([here + C(-.0006, 0, 0), here + C(.0006, 0, 0), q], go, (0, 0), [c * .55, c * .55, tip * r.uniform(.8, 1.1)], [(0, 1, 2)])
        s.tube([(0, 0, -.01), (0, .3, -.01)], [.025, .025], 8, C(.27, .27, .13))
        return s

    fuzz = [sheet.put(822 + 130 * i, 716, photograph(fur(80 + i, C(.56, .48, .27), C(.78, .70, .45), 2600), (-.062, 0, .062, .30), (122, 295), shade=.35, reach=.015)) for i in range(2)]
    c_, r2 = Shape(), np.random.default_rng(73)

    def joint(root, way, length, radius):
        tip = root + unit(way) * length
        c_.tube([root, root + unit(way) * length * .5, tip], [radius * .8, radius, radius * .7], 7, C(.95, .92, .55), sheet.bark, 1.2, True)
        for t in range(3):
            c_.card(root - unit(way) * .01, unit(way), turned(aside(unit(way)), unit(way), t * 1.047 + r2.random()), length * 1.07, radius * 4.3, fuzz[t % 2], C(1, 1, 1) * r2.uniform(.85, 1.1), 1, 0, lambda p, f: unit(f * .4 + UP * .4 + unit((p - root) * (1, .2, 1) + 1e-6) * .5))
        return tip

    trunk = C(0, -.2, 0)
    for k in range(3):
        trunk = joint(trunk, (r2.normal(0, .06), 1, r2.normal(0, .06)), .33, .034)
        if k:
            for i in range(4):
                a = 1.57 * i + k * .8 + r2.random()
                arm = joint(trunk - UP * .07, (math.cos(a), .75, math.sin(a)), .24, .028)
                for j in range(3):
                    b_ = a + r2.uniform(-1.1, 1.1)
                    arm2 = joint(arm, (math.cos(b_), r2.uniform(.6, 1.6), math.sin(b_)), .19, .025)
                    if r2.random() < .55:
                        joint(arm2, (math.cos(b_), 1.5, math.sin(b_)), .15, .022)
    joint(trunk, UP, .26, .028)
    c_.write("cholla")

    def ribbed(seed):  # Barrel cactus: ribs, with thorns along them.
        r, s = np.random.default_rng(seed), Shape()
        for i in range(150):
            y = i / 150
            here = C(r.normal(0, .003), y * .30, .03)
            for k in range(7):
                a = r.uniform(-1.5, 1.5)
                q = here + C(math.sin(a), r.uniform(-.5, .6), .4) * .030
                c = vary(r, C(.40, .13, .075) if r.random() < .65 else C(.52, .38, .22), .16, .03)
                s.add([here + C(-.0007, 0, 0), here + C(.0007, 0, 0), q], (0, .2, 1), (0, 0), [c, c, c * 1.1], [(0, 1, 2)])
        return s

    thorns = sheet.put(1090, 716, photograph(ribbed(82), (-.036, 0, .036, .30), (76, 316), shade=.15, reach=.02))
    k_ = Shape()
    prof = [(-.10, .20), (0, .235), (.18, .262), (.40, .265), (.58, .235), (.70, .165), (.765, .07)]
    k_.tube([(0, y, 0) for y, _ in prof], [x for _, x in prof], 44, C(.50, .66, .30), sheet.bark, .6, True, lambda a, d: 1 + .075 * math.cos(a * 22))
    for i in range(22):
        a = 2 * math.pi * i / 22
        out = C(math.cos(a), 0, math.sin(a))
        for j in range(1, 6):
            p0, p1 = out * prof[j][1] * 1.075 + UP * prof[j][0], out * prof[j + 1 if j < 5 else 6][1] * 1.075 + UP * prof[min(j + 1, 6)][0]
            k_.card(p0, unit(p1 - p0), out, np.linalg.norm(p1 - p0) * 1.02, .050, thorns, (1, 1, 1), 1, 0, lambda p, f, out=out: unit(out + UP * .3))
    k_.write("barrel_cactus")

    def pad_skin(seed):
        r, s = np.random.default_rng(seed), Shape()
        s.leaf((0, 0, 0), UP, (0, 0, 1), .24, .19, C(.105, .155, .060), C(.130, .185, .075), 0, -.35, lambda q: math.sin(math.pi * min(q ** .80, 1)) ** .55, 16)
        for j in range(8):
            for i in range(7):
                x, y = (i - 3 + .5 * (j % 2)) * .028, .024 + j * .027
                if (x / .092) ** 2 + ((y - .125) / .112) ** 2 > .95:
                    continue
                for k in range(8):
                    q = C(x, y, .05) + C(*r.normal(0, 1, 2), 1.2) * .011
                    s.add([C(x - .0007, y, .05), C(x + .0007, y, .05), q], (0, 0, 1), (0, 0), C(.62, .55, .38) * r.uniform(.8, 1.1), [(0, 1, 2)])
        return s

    pads = [sheet.put(268 + 200 * i, 1150, photograph(pad_skin(90 + i), (-.10, -.002, .10, .242), (192, 234), shade=.1, reach=.03)) for i in range(2)]

    def pear(seed):
        r, s = np.random.default_rng(seed), Shape()
        for i in range(12):
            a = r.random() * 6.3
            q = C(math.cos(a), 0, 0) * .012 + C(0, r.uniform(0, .05), 0)
        s.leaf((0, 0, 0), UP, (0, 0, 1), .062, .034, C(.30, .030, .045), C(.42, .06, .06), 0, -.5, lambda q: math.sin(math.pi * min(q * .92 + .04, 1)) ** .5, 8)
        return s

    fruit = sheet.put(680, 1150, photograph(pear(92), (-.018, 0, .018, .063), (60, 105), shade=0))
    n, r3 = Shape(), np.random.default_rng(74)

    def pad(root, way, face, big, level):
        way, face = unit(way), unit(face)
        side = unit(np.cross(way, face))
        for f in (-1, 1):  # Two faces, a finger apart.
            n.card(root + face * f * .010 * big / .24, way, face * f, big, big * .82, pads[r3.integers(2)], C(1, 1, 1) * r3.uniform(.82, 1.08), 3, 0, None, .5, -.05)
        tip = root + way * big * .93
        for i in range(3 if level < 2 else 0):
            if r3.random() < .72:
                a = (i - 1) * .75 + r3.normal(0, .2)
                go = turned(way, face, a)
                pad(root + way * big * (.50 + .42 * math.cos(a)) + side * -math.sin(a) * big * .36, go + UP * .25, turned(face, go, r3.uniform(-.9, .9)), big * r3.uniform(.75, .98), level + 1)
        if level >= 1:
            for i in range(r3.integers(1, 5)):
                a = (i - 1.5) * .42
                q = root + way * big * (.52 + .46 * math.cos(a)) - side * math.sin(a) * big * .42
                n.card(q, turned(way, face, a), turned(face, way, r3.random() * 3), .055, .031, fruit, (1, 1, 1), 1)

    for i in range(7):
        a = 2.4 * i
        d = .30 * math.sqrt(i / 7)
        pad(C(math.cos(a) * d, -.03, math.sin(a) * d), C(math.cos(a) * .35, 1, math.sin(a) * .35), C(math.cos(a + r3.uniform(-.8, .8)), .05, math.sin(a)), r3.uniform(.21, .27), 0)
    n.write("prickly_pear")
    small = (320, 230)
    distant(sheet, "prickly_pear_far", n, (1180, 716), small)
    distant(sheet, "sagebrush_far", base, (268, 1400), small)
    distant(sheet, "brittlebush_far", b, (268 + 640, 1400), small)
    distant(sheet, "yucca_far", yucca, (268, 1636), (320, 400))
    distant(sheet, "cholla_far", c_, (268 + 640, 1636), (320, 400))
    distant(sheet, "desert_agave_far", g, (268 + 1280, 1240), (240, 796))
    sheet.save()
    far = dict(view_width=round(320 / 2048, 5))
    material("sagebrush", "scrub", sway=.03, flutter=.010, translucency=.30, gloss=.22, through="Color(0.8, 0.82, 0.55, 1)", **far)
    material("cactus", "scrub", sway=.004, flutter=.0, translucency=.18, gloss=.42, through="Color(0.75, 0.82, 0.35, 1)", **far)


def meadows():
    """Grass, flowers, reeds and crops."""
    rng = np.random.default_rng(12)
    sheet = Sheet("meadow", (2048, 2048), .03125)
    smooth_bark(rng, sheet, C(.18, .20, .09), .001, 1.0)
    where = [80, 12, 0]

    def put(picture_of, box, scale):
        """The next free place on the sheet. `scale` = pixels per metre."""
        w, h = int((box[2] - box[0]) * scale), int((box[3] - box[1]) * scale)
        if where[0] + w + 8 > sheet.w:
            where[0], where[1], where[2] = 80, where[1] + where[2] + 8, 0
        area = sheet.put(where[0], where[1], photograph(picture_of, box, (w, h), shade=.42, reach=.05))
        where[0] += w + 8
        where[2] = max(where[2], h)
        if where[1] + where[2] > sheet.h:
            raise SystemExit("the meadow sheet is full")
        return area, box[2] - box[0], box[3] - box[1]

    def grass(seed, blades, height, spread, colours, width=.0050, lean=.45, bend=1.1, seeds=0, seed_colour=C(.42, .34, .19), seed_size=.075, flat=.35):
        r, s = np.random.default_rng(seed), Shape()
        for i in range(blades):
            x = r.normal(0, spread * .36)
            c = vary(r, colours[r.integers(len(colours))], .16, .05)
            way = unit((x * lean / max(spread, .01) * 1.6 + r.normal(0, .20), 1, r.normal(0, .3)))
            s.leaf((x, 0, r.normal(0, .02)), way, unit((r.normal(0, 1), .1, 1)), height * r.uniform(.45, 1.04), width * r.uniform(.7, 1.2), c * .62, c * 1.12, bend * r.uniform(.2, 1.4) * r.choice((-1, 1)), .3, lambda q: (1 - q) ** .55 * min(q * 6 + .7, 1), 6)
        for i in range(seeds):
            x = r.normal(0, spread * .34)
            p = wander(r, (x, 0, 0), (x * .5 / spread + r.normal(0, .12), 1, 0), height * r.uniform(.95, 1.35), 6, .05)
            s.tube(p, np.linspace(.0016, .0009, 7), 3, seed_colour * .8)
            for k in range(22):
                t = 1 - k / 22 * seed_size / height
                q = p[int(t * 5.99)] * (1 - t * 5.99 % 1) + p[int(t * 5.99) + 1] * (t * 5.99 % 1)
                s.leaf(q, (r.normal(0, .6), 1, r.normal(0, .4)), (0, 0, 1), .011, .0035, vary(r, seed_colour, .14, .03), None, 0, .1, OVAL, 2)
        return s

    green, dry = [C(.095, .125, .035), C(.125, .150, .045), C(.080, .105, .030)], [C(.36, .29, .14), C(.42, .35, .18), C(.30, .24, .12)]
    short = [put(grass(10 + i, 150, .34, .34, green + dry[:2], .0052, seeds=5), (-.26, -.01, .26, .42), 560) for i in range(4)]
    tall = [put(grass(20 + i, 130, .74, .40, dry + dry + green[:2], .0056, .5, .9, 13, seed_size=.13), (-.34, -.01, .34, .98), 330) for i in range(4)]
    marsh = [put(grass(30 + i, 130, .52, .36, green + green + dry[:1], .0070, .5, .9), (-.28, -.01, .28, .58), 420) for i in range(3)]
    saw = [put(grass(40 + i, 95, 1.42, .55, [C(.125, .150, .050), C(.165, .180, .070), C(.27, .24, .12)], .0125, .5, .75, 6, C(.30, .19, .09), .30), (-.55, -.01, .55, 1.78), 215) for i in range(3)]

    def tuft(name, seed, cards, count, spread, size=(.85, 1.15), up=.75, dark=.50, extra=()):
        """Cards that stand about a spot, facing all ways."""
        r, s = np.random.default_rng(seed), Shape()
        for i in range(count):
            a, d = 2.4 * i + r.uniform(-.3, .3), spread * math.sqrt(i / count)
            (area, w, h), k = cards[i % len(cards)], r.uniform(*size)
            lean = C(math.cos(a), 0, math.sin(a)) * d / max(spread, .01) * .22
            s.card((math.cos(a) * d, -.03, math.sin(a) * d), unit(UP + lean), C(math.cos(a * 1.7), 0, math.sin(a * 1.7)), h * k, w * k, area, lambda p, h=h: np.ones(3) * (dark + (1 - dark) * smoothstep(0, h * .5, p[1])) * 1.0, 1, 0, lambda p, f: unit(UP * up + f * .25 + (p * (1, 0, 1)) * .4))
        for e in extra:
            e(s, r)
        s.write(name)
        return s

    tuft("grass_tuft", 61, short, 14, .72, (.65, 1.15))
    tuft("tall_grass", 62, tall, 9, .55, (.75, 1.15))
    tuft("marsh_grass", 63, marsh, 7, .40)
    tuft("sawgrass", 64, saw, 7, .48)

    def daisy(s, r, here, face, petals, size, colour, eye, eye_size=.30, wide=3.4):
        face = unit(face)
        side = aside(face)
        for k in range(petals):
            a = 2 * math.pi * k / petals + r.uniform(-.1, .1)
            s.leaf(here, turned(side, face, a) + face * .10, face, size * r.uniform(.9, 1.08), size * wide / petals, vary(r, colour, .07, .02), None, .15, .1, OVAL, 3)
        for k in range(40):
            a, d = r.random() * 6.3, size * eye_size * math.sqrt(r.random())
            s.leaf(here + turned(side, face, a) * d + face * .004, face + r.normal(0, .3, 3), side, size * .10, size * .07, vary(r, eye, .2, .05), None, 0, 0, OVAL, 1)

    def flowers(seed, stalks, tall_, build, leaves=26, leaf=(.05, .12), leaf_colour=C(.10, .14, .045), shape=LANCE, aspect=.16, spread=.10, lean=.22, leaf_up=1.0, stem=.0030, leafy=.35):
        r, s = np.random.default_rng(seed), Shape()
        for i in range(leaves):
            x = r.normal(0, spread)
            s.leaf((x, r.uniform(0, tall_ * leafy), r.normal(0, .02)), (x * 4 + r.normal(0, .5), leaf_up, r.normal(0, .3)), (r.normal(0, .5), .5, 1), r.uniform(*leaf), r.uniform(*leaf) * aspect, vary(r, leaf_colour, .15, .05), None, .5, .2, shape, 4)
        for i in range(stalks):
            p = wander(r, (r.normal(0, spread), 0, 0), (r.normal(0, lean), 1, r.normal(0, .1)), tall_ * r.uniform(.72, 1), 6, .05)
            s.tube(p, np.linspace(stem, stem * .55, 7), 3, leaf_colour * 1.1)
            build(s, r, p)
        return s

    def spike(colour, tip, size=.014, share=.45, width=.018, count=46, hang=.3):
        def go(s, r, p):
            for k in range(count):
                t = (1 - share) + share * k / count
                q = p[int(t * 5.99)] * (1 - t * 5.99 % 1) + p[int(t * 5.99) + 1] * (t * 5.99 % 1)
                a = 2.4 * k
                out = C(math.cos(a), -hang, math.sin(a))
                wide = width * (1.05 - .75 * k / count)
                s.leaf(q, out, (0, 1, .4), size + wide * .5, size * .75, vary(r, colour * (1 - k / count) + tip * (k / count), .10, .03), None, .2, .4, OVAL, 3)
        return go

    head = lambda petals, size, colour, eye, e=.3, w=3.4: (lambda s, r, p: daisy(s, r, p[-1], r.normal(0, .35, 3) + C(0, .55, 1), petals, size, colour, eye, e, w))
    yellow, orange = C(.75, .50, .025), C(.42, .20, .02)
    lup = [put(flowers(70 + i, 5, .54, spike(C(.13, .12, .42), C(.26, .22, .52)), 34, (.05, .09), C(.11, .16, .07)), (-.22, 0, .22, .58), 430) for i in range(2)]
    pai = [put(flowers(72 + i, 6, .38, spike(C(.60, .075, .030), C(.70, .14, .045), .024, .38, .010, 30, -1.4), 24), (-.18, 0, .18, .42), 480) for i in range(2)]
    bal = [put(flowers(74 + i, 5, .40, head(12, .045, yellow, orange), 20, (.13, .24), C(.17, .21, .12), HEART, .34, .10, .30), (-.24, 0, .24, .46), 430) for i in range(2)]
    dsu = [put(flowers(76 + i, 6, .38, head(14, .030, yellow, orange), 30, (.03, .06), C(.13, .17, .06), LANCE, .4, .10, .30), (-.22, 0, .22, .44), 440) for i in range(2)]
    wild = [put(flowers(78 + i, 9, .34, lambda s, r, p: daisy(s, r, p[-1], r.normal(0, .35, 3) + C(0, .55, 1), 9, .019, (C(.62, .60, .56), C(.52, .36, .56), C(.62, .56, .60))[r.integers(3)], C(.60, .42, .04), .3), 34, (.05, .12)), (-.22, 0, .22, .40), 440) for i in range(2)]
    sun = [put(flowers(80 + i, 4, 1.40, head(17, .070, yellow, C(.075, .045, .022), .45), 22, (.10, .20), C(.11, .15, .05), HEART, .62, .10, .12, .4, .011, .80), (-.36, 0, .36, 1.52), 240) for i in range(2)]
    pic = [put(flowers(82 + i, 4, .70, spike(C(.22, .18, .50), C(.34, .28, .60), .012, .22, .014, 60), 9, (.30, .55), C(.095, .150, .045), HEART, .30, .09, .10, 2.4), (-.30, 0, .30, .76), 330) for i in range(2)]

    def carpet(seed, colour, eye, petals, size, count, leaf_colour, spread=.24):  # Flowers that creep: seen from above.
        r, s = np.random.default_rng(seed), Shape()
        for i in range(10):
            s.tube(wander(r, (0, 0, 0), (math.cos(i * .63), math.sin(i * .63), 0), spread * 1.1, 6, .15), [.002] * 7, 3, C(.22, .13, .09))
        for i in range(120):
            a, d = r.random() * 6.3, spread * math.sqrt(r.random())
            s.leaf((math.cos(a) * d, math.sin(a) * d, 0), r.normal(0, 1, 3) * (1, 1, .3), (0, 0, 1), .034, .020, vary(r, leaf_colour, .14, .05), None, 0, .1, OVAL, 3)
        for i in range(count):
            a, d = r.random() * 6.3, spread * .95 * math.sqrt(r.random())
            daisy(s, r, C(math.cos(a) * d, math.sin(a) * d, .02), r.normal(0, .25, 3) + C(0, 0, 1), petals, size, colour, eye, .22, 5.5 if petals < 6 else 3.6)
        return s

    ver = [put(carpet(84 + i, C(.55, .16, .42), C(.66, .55, .60), 5, .011, 190, C(.12, .165, .065)), (-.27, -.27, .27, .27), 400) for i in range(2)]
    pri = [put(carpet(86 + i, C(.72, .70, .64), C(.62, .56, .16), 4, .034, 17, C(.17, .21, .13)), (-.27, -.27, .27, .27), 360) for i in range(2)]
    tuft("lupine", 65, lup, 5, .20)
    tuft("paintbrush", 66, pai, 5, .18)
    tuft("balsamroot", 67, bal, 6, .24)
    tuft("desert_sunflower", 68, dsu, 6, .24)
    tuft("wildflowers", 69, wild, 6, .30)
    tuft("sunflower", 70, sun, 4, .16)
    tuft("pickerelweed", 71, pic, 5, .20)

    def lying(name, seed, cards, count, spread, y=.05, tilt=.25):
        r, s = np.random.default_rng(seed), Shape()
        for i in range(count):
            a, d = 2.4 * i, spread * math.sqrt(i / count)
            (area, w, h) = cards[i % len(cards)]
            face = unit(UP + r.normal(0, tilt, 3) * (1, 0, 1))
            way = unit(np.cross(face, (math.cos(a), 0, math.sin(a))))
            s.card(C(math.cos(a) * d, y + r.uniform(0, .05), math.sin(a) * d) - way * h * .5, way, face, h, w, area, C(1, 1, 1) * r.uniform(.88, 1.05), 1, 0, lambda p, f: UP)
        s.write(name)

    lying("sand_verbena", 72, ver, 6, .42)
    lying("dune_primrose", 73, pri, 4, .30, .09)

    # Water lilies: pads with a cut, lying on the water, and a flower here and there.
    def pad(seed):
        r, s = np.random.default_rng(seed), Shape()
        rim = 40
        v, c = [C(0, 0, 0)], [C(.13, .17, .06)]
        for i in range(rim + 1):
            a = .12 + (2 * math.pi - .24) * i / rim
            v.append(C(math.sin(a), math.cos(a), 0) * .15 * (1 + r.normal(0, .012)))
            c.append(vary(r, C(.075, .120, .035) if i % 3 else C(.12, .16, .055), .08, .03))
        s.add(v, (0, 0, 1), (0, 0), c, [(0, i + 1, i) for i in range(1, rim + 1)])
        return s

    leaf = [put(pad(88 + i), (-.155, -.155, .155, .155), 640) for i in range(2)]

    def lily(seed):
        r, s = np.random.default_rng(seed), Shape()
        for ring, (n, rise, size) in enumerate(((9, .35, .060), (8, .9, .052), (6, 1.8, .042))):
            for k in range(n):
                a = 6.283 * k / n + ring * .3
                s.leaf((0, 0, 0), (math.cos(a), rise, math.sin(a)), (-math.cos(a) * rise, 1, -math.sin(a) * rise), size, .022, C(.74, .72, .68) * r.uniform(.92, 1.05), C(.80, .78, .75), -.2, .3, OVAL, 4)
        for k in range(30):
            a = r.random() * 6.3
            s.leaf((0, .008, 0), (math.cos(a) * .5, 1, math.sin(a) * .5), (0, 0, 1), .020, .003, C(.70, .46, .04), None, 0, 0, OVAL, 2)
        return s

    flower = put(lily(90), (-.066, -.004, .066, .062), 900)
    s, r = Shape(), np.random.default_rng(74)
    for i in range(30):
        a, d = 2.4 * i, 1.05 * math.sqrt((i + .3) / 30)
        k = r.uniform(.55, 1.15)
        way = C(math.cos(i * 1.9), 0, math.sin(i * 1.9))
        s.card(C(math.cos(a) * d, .018 + .002 * (i % 5), math.sin(a) * d) - way * .155 * k, way, unit(UP + r.normal(0, .03, 3)), .31 * k, .31 * k, leaf[i % 2][0], C(1, 1, 1) * r.uniform(.8, 1.12), 1, 0, lambda p, f: UP)
        if i % 9 == 2:
            for t in (0, 1.05, 2.1):
                s.card((math.cos(a) * d, .03, math.sin(a) * d), UP, (math.cos(t), 0, math.sin(t)), .078, .155, flower[0], (1, 1, 1), 1, 0, lambda p, f: UP)
    s.write("water_lily")

    def flag(seed):
        r, s = np.random.default_rng(seed), Shape()
        c = C(.105, .160, .045)
        s.leaf((0, 0, 0), UP, (0, 0, 1), .88, .30, c, c * 1.15, .15, .10, lambda q: math.sin(math.pi * min(q ** .75, 1)) ** .75, 14)
        for i in range(44):  # Veins that leave the middle in a curve.
            y = .02 + .80 * i / 44
            for side in (-1, 1):
                s.tube([(0, y, .02), (side * .07, y + .05, .02), (side * .14, y + .13, .02)], [.0011, .0009, .0005], 3, c * 1.35)
        return s

    big = put(flag(92), (-.155, 0, .155, .885), 330)
    s, r = Shape(), np.random.default_rng(75)
    for i in range(17):
        a, d = 2.4 * i, .42 * math.sqrt(i / 17)
        foot = C(math.cos(a) * d, -.6, math.sin(a) * d)
        out = C(math.cos(a), 0, math.sin(a))
        top = foot + UP * r.uniform(1.7, 2.35) + out * r.uniform(.05, .28)
        s.tube([foot, (foot + top) / 2 + out * .02, top], [.016, .012, .007], 5, C(.65, .85, .45), sheet.bark, 1)
        way = unit(UP * r.uniform(.6, 1.3) + out)
        s.card(top, way, unit(np.cross(np.cross(way, UP), way)), .82, .29, big[0], C(1, 1, 1) * r.uniform(.8, 1.1), 3, .7, lambda p, f: unit((f if f[1] > 0 else -f) + UP * .3))
    s.write("alligator_flag")

    def cotton(seed):  # Ready for the harvest: brown and leafless, white with bolls.
        r, s = np.random.default_rng(seed), Shape()
        for x in (-.24, 0, .24):
            p = wander(r, (x, 0, 0), UP, .70, 6, .05)
            s.tube(p, np.linspace(.006, .002, 7), 4, C(.17, .10, .06))
            for i in range(11):
                t = r.uniform(.15, 1) * 5.99
                q = p[int(t)] * (1 - t % 1) + p[int(t) + 1] * (t % 1)
                twig = wander(r, q, (r.choice((-1, 1)) * r.uniform(.6, 1.1), .55, r.uniform(-.4, .5)), r.uniform(.07, .19), 4, .15)
                s.tube(twig, np.linspace(.003, .0012, 5), 3, C(.17, .10, .06))
                for k in range(5):
                    s.leaf(twig[-1], unit(r.normal(0, .8, 3) + C(0, -.3, .1)), r.normal(0, 1, 3), .026, .012, C(.19, .11, .06), None, .3, .3, LANCE, 2)
                for k in range(26):
                    s.leaf(twig[-1] + r.normal(0, .011, 3), r.normal(0, 1, 3), (0, .2, 1), .019, .017, C(.74, .72, .67) * r.uniform(.86, 1.05), None, .4, .4, OVAL, 2)
            for i in range(7):
                q = p[r.integers(1, 6)]
                s.leaf(q, (r.choice((-1, 1)), -.2, .2), (0, .5, 1), .07, .06, vary(r, C(.24, .14, .07), .2, .06), None, .8, .3, HEART, 4)
        return s

    def sorghum(seed):
        r, s = np.random.default_rng(seed), Shape()
        for x in (-.24, -.08, .08, .24):
            p = wander(r, (x, 0, 0), UP, r.uniform(1.0, 1.12), 6, .03)
            s.tube(p, np.linspace(.010, .005, 7), 5, C(.23, .22, .09))
            for i in range(9):
                t = .12 + .075 * i
                side = 1 if i % 2 else -1
                s.leaf((x, t * 1.1, 0), (side * .8, .95, r.uniform(-.5, .5)), (-side * .7, .7, .5), r.uniform(.38, .55), .050, vary(r, C(.20, .20, .065) if r.random() < .6 else C(.36, .27, .12), .12, .05), None, 1.8, .25, lambda q: (1 - q) ** .6 * min(q * 5 + .6, 1), 7)
            for k in range(150):  # The head: rust-red grain.
                y, a = r.random(), r.random() * 6.3
                wide = .030 * math.sin(math.pi * min(y * .85 + .12, 1)) ** .7
                q = p[-1] + C(math.cos(a) * wide, y * .20 - .03, math.sin(a) * wide)
                s.leaf(q, (math.cos(a), .9, math.sin(a)), (0, 0, 1), .012, .010, vary(r, C(.27, .085, .035), .15, .04), None, 0, .3, OVAL, 2)
        return s

    cot = [put(cotton(94 + i), (-.42, 0, .42, .80), 300) for i in range(2)]
    sor = [put(sorghum(96 + i), (-.46, 0, .46, 1.30), 230) for i in range(2)]
    for name, cards, depth in (("cotton_row", cot, .22), ("sorghum_row", sor, .20)):
        s, r = Shape(), np.random.default_rng(76)
        for i in range(8):
            (area, w, h) = cards[i % 2]
            x = -1 + (i + .5) * .25
            a = (.35, -.5, 1.25, -1.1)[i % 4] + r.uniform(-.2, .2)
            s.card((x, -.02, r.normal(0, .05)), UP, (math.sin(a), 0, math.cos(a)), h * r.uniform(.9, 1.05), w, area, lambda p, h=h: np.ones(3) * (.5 + .5 * smoothstep(0, h * .5, p[1])), 1, 0, lambda p, f: unit(UP * .7 + f * .3))
        s.write(name)
    sheet.save()
    common = dict(flutter=.004, translucency=.60, gloss=.28, through="Color(0.85, 0.88, 0.35, 1)", ducks="false")
    material("grass", "meadow", sway=.12, shrink_from=46.0, shrink_to=66.0, ground_light=.55, **common)
    material("tall_grass", "meadow", sway=.10, shrink_from=54.0, shrink_to=76.0, ground_light=.45, **common)
    material("crop", "meadow", sway=.03, shrink_from=68.0, shrink_to=88.0, ground_light=.35, **common)
    material("reed", "meadow", sway=.05, ground_light=.25, **common)


if __name__ == "__main__":
    ALL = dict(spruce=spruces, pine=pines, juniper=junipers, aspen=aspens, broadleaf=broadleaves, desert_tree=desert_trees, palm=palms, swamp_tree=swamp_trees, scrub=scrub, meadow=meadows)
    for name in sys.argv[1:] or ALL:
        ALL[name]()
