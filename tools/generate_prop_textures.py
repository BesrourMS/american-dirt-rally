#!/usr/bin/env python3
"""Makes the surfaces of everything people have built: wood, paint, steel, rust, corrugated sheets, concrete, cloth and straw.

    python3 tools/generate_prop_textures.py      (needs numpy, scipy, numba, opencv)

Like the ground, all of it is made of height fields. The grain of wood, the waves of a sheet and the runs of rain go from left
to right in the picture. Two pictures of 4 x 3 tiles come out, which Godot reads as texture arrays:
    prop_colour.webp  alpha 1: the colour is a grey that the prop's own colour tints. alpha 0: the paint is gone, and this is
                      the colour of what was under it.
    prop_normal.webp  grey = normal towards the bottom of the picture, alpha = towards its right side
The order is that of LAYERS, and has to be that of the constants in assets/materials/prop.gdshader.
"""
import sys

import cv2
import numpy as np
from PIL import Image

import generate_ground_textures as g
from generate_ground_textures import S, T, fbm, mix, soft, step, tinted, warp

OUT = g.OUT.parent / "props"
WOOD, RUST = (.235, .205, .175), (.205, .080, .036)  # What shows where the paint is gone.


def uv(tile):
    v, u = np.mgrid[0:S, 0:S] / S
    return u * tile, v * tile


def finish(h, tile, grey, bare, paint, relief=1.0, dirt=.5):
    """`grey` = shades of the paint, `bare` = colour below it, `paint` = where it still is."""
    q = g.finish(h, tile, tinted(1, 1, 1), np.full((S, S), .5), relief)
    small = lambda y: cv2.resize(np.asarray(y, np.float32), (T, T), interpolation=cv2.INTER_AREA)
    dark = small(g.occlusion(h, tile)) ** dirt
    a = np.clip(small(paint), 0, 1)
    grey = grey if grey.ndim == 3 else grey[..., None] * np.ones(3)
    k = (paint > .5)
    grey = grey * .5 / max(grey[k].mean(), 1e-6) if k.any() else grey
    c = small(grey) * a[..., None] + small(bare) * (1 - a[..., None])
    return dict(colour=np.clip(c * dark[..., None], 0, 1), alpha=a, normal=q["normal"])


def grain(rng, rings=26, cracks=1.0):
    """Sawn wood: rings that run along it, fibres, and cracks. Heights in metres, and a tone around 1."""
    u, v = uv(1)
    slow = fbm(rng, 2.0, 1, 40, (9, 1))
    knots = np.zeros((S, S))
    for _ in range(5):
        x, y, r = rng.random(), rng.random(), rng.uniform(.012, .026)
        du, dv = (u - x + .5) % 1 - .5, (v - y + .5) % 1 - .5
        knots += np.exp(-((du / (r * 2.4)) ** 2 + (dv / r) ** 2))
    phase = v * rings + slow * .75 + knots * 2.2
    ring = .5 + .5 * np.sin(phase * 2 * np.pi)
    fibre = fbm(rng, .45, 30, stretch=(24, 1))
    line = np.abs(fbm(rng, 1.25, 5, 160, (16, 1)))
    crack = step(.10, .0, line) * step(.2, 1.1, fbm(rng, 1.7, 2, 20, (5, 1))) * cracks
    h = -.0009 * ring ** 2 + .00042 * fibre - .0042 * crack - .0012 * np.clip(knots, 0, 1)
    tone = 1 + .16 * (ring - .5) + .11 * fibre - .55 * crack - .42 * np.clip(knots, 0, 1) + .10 * fbm(rng, 1.6, 2, stretch=(5, 1))
    return h, tone


def boards(rng, count, gap=.0045, tile=2.0):
    """Boards side by side: their number, the heights they add, and how dark the gaps are."""
    _, v = uv(1)
    k = (v * count).astype(int) % count
    edge = np.minimum(v * count % 1, 1 - v * count % 1) * tile / count
    groove = step(gap, gap * .35, edge)
    lift = rng.uniform(-.0025, .0025, count)[k] - .010 * groove - .0012 * step(.03, 0, edge)
    return k, lift, groove, rng.normal(0, 1, count)[k]


def shifted(y, k, rng):
    """Every board gets another piece of the picture."""
    move = rng.integers(0, S, k.max() + 1)
    u = (np.arange(S)[None] + move[k]) % S
    return np.take_along_axis(y, u, 1)


def flakes(rng, share, stretch=(5, 1), fine=26):
    """Where paint is left. `share` = how much of it."""
    y = fbm(rng, 1.5, 3, 200, stretch) * .75 + fbm(rng, .9, fine, stretch=stretch) * .5
    return step(-.10, .10, y - np.quantile(y, 1 - share))


def painted_metal(rng):
    tile = 1.5
    h = fbm(rng, 2.2, 1.5) * .0009 + fbm(rng, .3, 200) * .000025
    chips = fbm(rng, 1.3, 9, 300) + .5 * fbm(rng, .8, 60)
    gone = step(2.25, 2.45, chips)
    around = soft(gone, 7)
    runs = soft(np.maximum(warp(gone, np.full((S, S), 22, np.float32), np.zeros((S, S), np.float32)), gone), 5) * step(-.5, 1, fbm(rng, 1.2, 8, stretch=(6, 1)))
    grey = 1 + .045 * fbm(rng, 1.8, 2) - .10 * step(0, 2, fbm(rng, 1.4, 5, stretch=(7, 1))) + .015 * fbm(rng, .2, 250)
    grey = grey[..., None] * (1 - np.clip(around * 1.3 + runs * .8, 0, .7)[..., None] * np.array((.25, .55, .75)))
    return finish(h - gone * .0005, tile, grey, tinted(*RUST) * (1 + .3 * fbm(rng, .8, 20))[..., None], 1 - gone, 1.2)


def wood(rng):
    h, tone = grain(rng, 22, 1.0)
    grey = tone[..., None] * (1 + .10 * step(-.5, 1.5, fbm(rng, 1.7, 2, stretch=(4, 1)))[..., None] * np.array((-.22, -.05, .16)))  # Sun bleaches it unevenly.
    return finish(h, 1.5, grey, tinted(*WOOD), np.ones((S, S)), 1.5, .7)


def raw_boards(rng):
    h, tone = grain(rng, 30, 1.0)
    k, lift, groove, luck = boards(rng, 10)
    h, tone = shifted(h, k, rng) + lift, shifted(tone, k, rng) * (1 + .13 * luck)
    nails = nail_heads(rng, 10)
    grey = (tone * (1 - .75 * groove))[..., None] * (1 + .035 * luck[..., None] * np.array((1, .1, -1)))
    return finish(h - nails * .001, 2.0, grey * (1 - .6 * nails[..., None]), tinted(*WOOD), np.ones((S, S)), 1.3, .7)


def nail_heads(rng, count, rows=2):
    u, v = uv(1)
    spots = np.zeros((S, S))
    for r in range(rows):
        for k in range(count):
            for side in (.24, .76):
                x, y = (r + .5) / rows + rng.normal(0, .003), (k + side) / count + rng.normal(0, .002)
                spots = np.maximum(spots, step(.0030, .0018, np.hypot((u - x + .5) % 1 - .5, (v - y + .5) % 1 - .5)))
    return spots


def painted_boards(rng):
    h, tone = grain(rng, 30, .8)
    k, lift, groove, luck = boards(rng, 10)
    h, tone = shifted(h, k, rng), shifted(tone, k, rng)
    paint = shifted(flakes(rng, .90), k, rng) * (1 - .8 * groove)
    paint = np.where(luck > 1.1, paint * step(-.6, .4, fbm(rng, 1.3, 4, stretch=(5, 1))), paint)
    nails = nail_heads(rng, 10)
    runs = soft(warp(nails, np.full((S, S), 34, np.float32), np.zeros((S, S), np.float32)) + nails, 5)
    grey = (1 + .07 * luck + .20 * (tone - 1) + .05 * fbm(rng, 1.6, 2, stretch=(4, 1))) * (1 - .7 * groove)
    grey = grey[..., None] * (1 - np.clip(runs * 1.6, 0, .6)[..., None] * np.array((.35, .65, .8)))
    return finish(h * .7 + lift + paint * .00045, 2.0, grey, tinted(*WOOD) * tone[..., None], paint, 1.3)


def painted_wood(rng):
    h, tone = grain(rng, 22, .8)
    paint = flakes(rng, .90)
    grey = 1 + .22 * (tone - 1) + .05 * fbm(rng, 1.6, 2, stretch=(4, 1))
    return finish(h * .7 + paint * .0005, 1.5, grey, tinted(*WOOD) * tone[..., None], paint, 1.4)


def steel(rng):
    """Zinc-coated steel: flakes of zinc, white rust, and a few red spots."""
    tile = 1.5
    _, _, who, _ = g.cells(rng, 8100, .003)
    spangle = rng.normal(0, 1, who.max() + 1)[who]
    dull = fbm(rng, 1.5, 3, stretch=(3, 1))
    gone = step(2.5, 2.8, fbm(rng, 1.4, 6, 300, (2.5, 1)) + .4 * fbm(rng, .6, 50))
    grey = 1 + .055 * spangle + .10 * dull + .02 * fbm(rng, .3, 200)
    grey = grey[..., None] * (1 - np.clip(soft(gone, 9) * 1.2, 0, .6)[..., None] * np.array((.25, .5, .65)))
    return finish(fbm(rng, 2.0, 2) * .0010 + fbm(rng, .5, 100) * .00004, tile, grey, tinted(*RUST), 1 - gone, 1.0)


def rust(rng):
    tile = 1.5
    big, small = fbm(rng, 1.5, 3), fbm(rng, .8, 30)
    scale = step(.6, .9, fbm(rng, 1.4, 8))  # Scale that comes off in plates.
    h = .0007 * scale + .00028 * small + .0010 * fbm(rng, 2.0, 2)
    light, dark = np.array((1.25, 1.12, .92)), np.array((.60, .47, .42))
    t = np.clip(.5 + .28 * big + .16 * small, 0, 1)[..., None]
    c = (dark * (1 - t) + light * t) * (1 - .22 * scale[..., None])
    runs = step(.3, 1.6, fbm(rng, 1.3, 5, stretch=(10, 1)))[..., None]
    return finish(h, tile, c * (1 - .22 * runs), tinted(*RUST), np.ones((S, S)), 1.6)


def corrugated(rng):
    """Roof sheets, 90 cm wide, that have been up there for a long time."""
    tile = 1.824
    u, v = uv(tile)
    wave = np.cos(v / .076 * 2 * np.pi)
    sheet = (v / (tile / 2)) % 1
    lap = step(.030, .022, np.minimum(sheet, 1 - sheet)) + 0
    luck = np.array((.06, -.07))[(v / (tile / 2)).astype(int) % 2]
    h = .0075 * wave + .0016 * lap * (sheet < .5) + .0007 * fbm(rng, 2, 2) + .00003 * fbm(rng, .4, 120)
    screws = np.zeros((S, S))
    for x in (.3, .912, 1.52):
        for y in np.arange(0, 24, 4) * .076:
            screws = np.maximum(screws, step(.0085, .0065, np.hypot((u - x + tile / 2) % tile - tile / 2, (v - y + tile / 2) % tile - tile / 2)))
    runs = np.zeros((S, S))
    for m in (40, 110, 220):
        runs = np.maximum(runs, warp(soft(screws, 4), np.full((S, S), m, np.float32), np.zeros((S, S), np.float32)) * (1.1 - m / 300))
    wet = fbm(rng, 1.3, 3, 200, (7, 1)) + .7 * fbm(rng, .8, 30, stretch=(5, 1)) * .6 - .35 * wave + 1.1 * runs + .5 * lap
    gone = step(1.55, 2.0, wet) * .95
    grey = (1 + luck + .06 * fbm(rng, 1.4, 4, stretch=(6, 1)) + .03 * fbm(rng, .4, 100)) * (1 - .10 * (wave < -.5)) * (1 - .35 * step(.036, .030, np.minimum(sheet, 1 - sheet)) * (sheet > .5))
    grey = grey[..., None] * (1 - np.clip(step(.6, 1.7, wet), 0, 1)[..., None] * np.array((.18, .42, .58)))
    return finish(h + .003 * screws, tile, grey, tinted(*RUST) * (1 + .28 * fbm(rng, .9, 12))[..., None], 1 - gone, 1.0, .35)


def concrete(rng):
    tile = 2.5
    u, v = uv(1)
    holes = fbm(rng, .5, 60, 400)
    pores = step(2.6, 3.2, holes)
    joint = step(.0035, .001, np.minimum(u * 2 % 1, 1 - u * 2 % 1) / 2)
    h = fbm(rng, 1.9, 2) * .0016 + fbm(rng, .7, 60) * .00018 - pores * .0016 - joint * .002
    runs = step(.2, 1.8, fbm(rng, 1.4, 4, stretch=(9, 1)))
    line = step(.05, .0, np.abs(fbm(rng, 1.9, 1.5, 90))) * step(.6, 1.4, fbm(rng, 1.7, 1.5, 6))
    grey = (1 + .07 * fbm(rng, 1.6, 2) + .04 * fbm(rng, .4, 120)) * (1 - .30 * runs) * (1 - .5 * pores) * (1 - .35 * line) * (1 - .3 * joint)
    return finish(h - .002 * line, tile, grey[..., None] * np.array((1.02, 1.0, .96)), tinted(.3, .28, .25), np.ones((S, S)), 1.3)


def cloth(rng):
    tile = 1.2
    u, v = uv(1)
    weave = np.sin(u * 256 * 2 * np.pi) * np.sin(v * 256 * 2 * np.pi)
    folds = np.abs(fbm(rng, 2.1, 1.5, 30, (1, 2.2)))
    h = -.0075 * np.exp(-folds * 3) + .0040 * fbm(rng, 2.2, 1.5) + .00010 * weave
    grey = 1 + .05 * weave + .06 * fbm(rng, 1.7, 2) - .13 * step(.4, 2, fbm(rng, 1.6, 2)) - .10 * np.exp(-folds * 9)
    return finish(h, tile, grey, tinted(.3, .27, .22), np.ones((S, S)), 1.0)


def straw(rng):
    tile = 1.2
    h = fbm(rng, 2.0, 3) * .004
    c = tinted(.40, .32, .20)
    for count, lift, tones in ((20000, (.002, .008), [(3, .42, .33, .19), (2, .50, .41, .25)]), (22000, (.006, .018), [(3, .56, .46, .28), (2, .66, .56, .36), (1, .44, .36, .22)])):
        was = h
        h, tone, along, who = g.blades(h, rng, count, (.05, .16), (.0016, .0032), lift, tile, (.3, .9), bend=.5)
        c = np.where((h > was)[..., None], g.pick(rng, who, tones, .14) * (tone * (.72 + .4 * along))[..., None], c)
    return finish(h, tile, c, tinted(.3, .27, .22), np.ones((S, S)), .7, .7)


def bark(rng):
    """The furrowed bark of an old trunk, and its bare wood where it has come off."""
    tile = 1.2
    y = np.abs(fbm(rng, 1.45, 5, 120, (3.2, 1)))
    plates = step(.02, .55, y)
    h = .016 * plates + .0022 * fbm(rng, 1.0, 20, stretch=(2, 1)) + .0006 * fbm(rng, .5, 90)
    grey = (.45 + .75 * plates) * (1 + .12 * fbm(rng, 1.0, 12, stretch=(2, 1)))
    gone = step(1.15, 1.35, fbm(rng, 1.9, 1.5, 60, (2.5, 1)))
    wood_h, tone = grain(rng, 14, .8)
    h = h * (1 - gone) + (wood_h - .004) * gone
    return finish(h, tile, grey, tinted(.27, .225, .18) * tone[..., None], 1 - gone, 1.0, .7)


LAYERS = [painted_metal, wood, raw_boards, painted_boards, painted_wood, steel, rust, corrugated, concrete, cloth, straw, bark]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    colour, normal = np.zeros((3 * T, 4 * T, 4)), np.zeros((3 * T, 4 * T, 2))
    for i, make in enumerate(LAYERS):
        q = make(np.random.default_rng(500 + i))
        spot = np.s_[i // 4 * T:(i // 4 + 1) * T, i % 4 * T:(i % 4 + 1) * T]
        colour[spot] = np.dstack((g.srgb(q["colour"]), q["alpha"]))
        normal[spot] = np.dstack((q["normal"][..., 1], q["normal"][..., 0])) * .5 + .5
        print(f"  {i} {make.__name__}: paint left {q['alpha'].mean():.2f}, mean {q['colour'].mean((0, 1)).round(3)}")
    byte = lambda y: (np.clip(y, 0, 1) * 255 + .5).astype(np.uint8)
    Image.fromarray(byte(colour), "RGBA").save(OUT / "prop_colour.webp", quality=90, alpha_quality=90, method=6, exact=True)
    n = byte(normal)
    Image.fromarray(np.dstack((n[..., :1], n[..., :1], n[..., :1], n[..., 1:])), "RGBA").save(OUT / "prop_normal.webp", quality=86, alpha_quality=86, method=6, exact=True)


if __name__ == "__main__":
    main()
