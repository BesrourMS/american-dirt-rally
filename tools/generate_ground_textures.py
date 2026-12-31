#!/usr/bin/env python3
"""Makes the ground of the game: sixteen seamless surfaces with colour, height, normal, roughness and occlusion.

    python3 tools/generate_ground_textures.py [name ...]      (needs numpy, scipy, numba, opencv)

Nothing is photographed. Every surface is a real height field, in metres: stones are cut from planes and piled up one after the
other, grass is laid blade by blade, mud is pressed, clay cracks into plates. Normals, occlusion and dirt in the hollows follow
from the heights, which is why light falls on them the way it should.

The result are two pictures of 4 x 4 tiles, which Godot reads as texture arrays:
    ground_colour.webp  red, green, blue = colour, with an average of 50 % grey: the shader tints it.  alpha = height
    ground_normal.webp  grey = normal towards +Z (down in the picture), alpha = normal towards +X
Roughness and occlusion follow from the height in the shader; the numbers this script prints are what it goes by.
The order of the tiles is that of LAYERS below, and has to be that of the constants in assets/materials/ground.gdshaderinc.
"""
import sys
from pathlib import Path

import cv2
import numpy as np
from numba import njit
from PIL import Image
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

OUT = Path(__file__).resolve().parent.parent / "assets" / "textures" / "ground"
S = 2048  # Worked out at this size, saved at half of it.
T = 1024


# ------------------------------------------------------------------- noise
def fbm(rng, power, low=1.0, high=S / 2, stretch=(1.0, 1.0)):
    """Clouds of all sizes that fit at the edges: mean 0, spread 1. `low` = waves per tile of the largest ones."""
    fy, fx = np.fft.fftfreq(S, 1 / S)[:, None], np.fft.rfftfreq(S, 1 / S)[None]
    f = np.hypot(fx * stretch[0], fy * stretch[1])
    f[0, 0] = 1
    wave = np.fft.rfft2(rng.normal(size=(S, S))) * f ** -power * (f >= low) * np.exp(-(f / high) ** 4)
    wave[0, 0] = 0
    y = np.fft.irfft2(wave, s=(S, S))
    return (y / y.std()).astype(np.float32)


def soft(y, sigma):
    return gaussian_filter(y, sigma, mode="wrap")


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def warp(y, dx, dy):
    """Pushes a picture about by dx, dy pixels, round the edges."""
    v, u = np.mgrid[0:S, 0:S].astype(np.float32)
    return cv2.remap(np.pad(y, 64, mode="wrap").astype(np.float32), (u + dx) % S + 64, (v + dy) % S + 64, cv2.INTER_LINEAR)


def cells(rng, count, wobble=0.0, jitter=1.0):
    """Cracks a tile into cells: distance to the nearest and second nearest centre, in tiles, and which one is nearest."""
    side = int(np.sqrt(count))
    grid = (np.stack(np.meshgrid(np.arange(side), np.arange(side)), -1).reshape(-1, 2) + 0.5 + jitter * rng.uniform(-.5, .5, (side * side, 2))) / side
    v, u = np.mgrid[0:S, 0:S] / S
    if wobble:
        u = u + wobble * fbm(rng, 1.7, 2, 48)
        v = v + wobble * fbm(rng, 1.7, 2, 48)
    d, i = cKDTree(grid % 1, boxsize=1).query(np.stack([u % 1, v % 1], -1).reshape(-1, 2) % 1, k=2, workers=-1)
    return d[:, 0].reshape(S, S), d[:, 1].reshape(S, S), i[:, 0].reshape(S, S), grid % 1


# ------------------------------------------------------- things on the ground
@njit(cache=True)
def _stones(h, who, px, py, r, flat, rest, facets, slopes, tops, round_, bumps, sink):
    """Lays stones on the height field, one after the other. Sizes in pixels, heights in the same unit."""
    n = h.shape[0]
    for k in range(len(px)):
        reach = int(r[k] * 1.25) + 2
        cx, cy = int(px[k]), int(py[k])
        ground = 0.0
        w = 0
        q = max(int(r[k] * 0.45), 1)
        for a in range(-q, q + 1, max(q, 1)):
            for b in range(-q, q + 1, max(q, 1)):
                ground += h[(cy + a) % n, (cx + b) % n]
                w += 1
        ground = ground / w - r[k] * sink[k]
        c, s = np.cos(rest[k]), np.sin(rest[k])
        for y in range(cy - reach, cy + reach + 1):
            for x in range(cx - reach, cx + reach + 1):
                dx, dy = (x - px[k]) / r[k], (y - py[k]) / r[k]
                u, v = c * dx + s * dy, (-s * dx + c * dy) / flat[k]
                # Rounded: an egg. Broken: the lowest of several planes. Most stones are something in between.
                e = u * u + v * v
                egg = np.sqrt(max(1 - e, 0.0)) if e < 1 else -(e - 1) * 2.0
                cut = 1e9
                for j in range(facets.shape[1]):
                    z = tops[k, j] - (u * np.cos(facets[k, j]) + v * np.sin(facets[k, j])) * slopes[k, j]
                    if z < cut:
                        cut = z
                z = (round_[k] * egg + (1 - round_[k]) * cut) * 0.72
                if z <= -0.2:
                    continue
                z = ground + (z + bumps[y % n, x % n] * 0.045) * r[k]
                if z > h[y % n, x % n]:
                    h[y % n, x % n] = z
                    who[y % n, x % n] = k


def stones(h, rng, count, smallest, largest, tile, rarity=2.6, roundness=(0.1, 0.5), sink=(0.2, 0.6), order="mixed", where=None):
    """Piles `count` stones, radii in metres, on `h`, metres. Returns the heights and the number of the stone on top, or -1."""
    unit = tile / S
    r = smallest * (largest / smallest) ** (rng.random(count) ** rarity) / unit
    if order == "big first":
        r = np.sort(r)[::-1]
    x, y = rng.uniform(0, S, count), rng.uniform(0, S, count)
    if where is not None:  # Keeps those that luck and the map allow.
        keep = rng.random(count) < where[y.astype(int) % S, x.astype(int) % S]
        r, x, y = r[keep], x[keep], y[keep]
        count = len(r)
    m = 9
    facets = (np.arange(m) / m + rng.uniform(-.045, .045, (count, m))) * 2 * np.pi
    slopes = rng.uniform(0.6, 2.8, (count, m))
    tops = slopes * rng.uniform(0.72, 1.0, (count, m))
    slopes[:, :2] = rng.uniform(0.0, 0.28, (count, 2))  # Two of them are the flat top.
    tops[:, :2] = rng.uniform(0.55, 0.85, (count, 2))
    y_ = np.array(h / unit, dtype=np.float64)
    who = np.full((S, S), -1, np.int32)
    _stones(y_, who, x, y, r, rng.uniform(0.6, 1.0, count), rng.uniform(0, 6.3, count), facets, slopes, tops, rng.uniform(*roundness, count), fbm(rng, 1.1, 8).astype(np.float64), rng.uniform(*sink, count))
    return (y_ * unit).astype(np.float32), who


@njit(cache=True)
def _blades(h, tone, along, who, px, py, way, length, width, bend, lift, droop, base):
    n = h.shape[0]
    for k in range(len(px)):
        x, y, a = px[k], py[k], way[k]
        steps = int(length[k]) + 1
        for i in range(steps):
            t = i / steps
            a += bend[k] / steps
            x += np.cos(a)
            y += np.sin(a)
            half = width[k] * (1 - t) ** 0.7 * 0.5 + 0.35
            z = base[int(y) % n, int(x) % n] + lift[k] * (np.sin(min(t * droop[k], 1.0) * np.pi * 0.5) - 0.55 * max(t - 0.6, 0.0))
            q = int(half + 1)
            for j in range(-q, q + 1):
                for i2 in range(-q, q + 1):
                    d = abs(-np.sin(a) * i2 + np.cos(a) * j)
                    if d > half + 0.4 or i2 * i2 + j * j > (half + 0.8) ** 2:
                        continue
                    yy, xx = (int(y) + j) % n, (int(x) + i2) % n
                    zz = z - lift[k] * 0.10 * (d / (half + 0.4)) ** 2
                    if zz > h[yy, xx]:
                        h[yy, xx] = zz
                        tone[yy, xx] = 1 - 0.35 * d / (half + 0.4)
                        along[yy, xx] = t
                        who[yy, xx] = k


def blades(h, rng, count, length, width, lift, tile, droop=(1.0, 1.8), where=None, bend=1.2):
    """Lays blades, needles or twigs over `h`. Lengths in metres. Returns heights, shade across, share along, and which blade."""
    unit = tile / S
    x, y = rng.uniform(0, S, count), rng.uniform(0, S, count)
    if where is not None:
        keep = rng.random(count) < where[y.astype(int) % S, x.astype(int) % S]
        x, y = x[keep], y[keep]
        count = len(x)
    out = np.array(h / unit, dtype=np.float64)
    tone, along, who = np.ones((S, S)), np.zeros((S, S)), np.full((S, S), -1, np.int32)
    _blades(out, tone, along, who, x, y, rng.uniform(0, 6.3, count), rng.uniform(*length, count) / unit, rng.uniform(*width, count) / unit, rng.normal(0, bend, count), rng.uniform(*lift, count) / unit, rng.uniform(*droop, count), soft(np.asarray(h, dtype=np.float64), 6) / unit)
    return (out * unit).astype(np.float32), tone, along, who


@njit(cache=True)
def _leaves(h, tone, who, px, py, way, length, width, curl, tilt, lobes, base, thick):
    n = h.shape[0]
    for k in range(len(px)):
        reach = int(length[k] * 0.62) + 2
        c, s = np.cos(way[k]), np.sin(way[k])
        ground = base[int(py[k]) % n, int(px[k]) % n]
        for y in range(int(py[k]) - reach, int(py[k]) + reach + 1):
            for x in range(int(px[k]) - reach, int(px[k]) + reach + 1):
                dx, dy = x - px[k], y - py[k]
                u, v = (c * dx + s * dy) / length[k] * 2, (-s * dx + c * dy) / width[k] * 2
                if abs(u) >= 1:
                    continue
                edge = (1 - u * u) ** 0.75 * (1 + lobes[k] * np.sin(u * 14.0)) * (1.0 - 0.25 * u)
                if abs(v) > edge:
                    continue
                z = ground + thick + curl[k] * (v * v * 0.6 + u * u * 0.5) * length[k] * 0.22 + (tilt[k, 0] * dx + tilt[k, 1] * dy) + length[k] * 0.04
                yy, xx = y % n, x % n
                if z > h[yy, xx]:
                    h[yy, xx] = z
                    who[yy, xx] = k
                    rib = np.exp(-(v / 0.07) ** 2) * 0.35 + 0.16 * np.exp(-((abs(v) * 4.5 - (u * 9.0) % 1.0) / 0.12) ** 2)
                    tone[yy, xx] = 1 + rib - 0.25 * abs(v)


def leaves(h, rng, count, length, tile, slim=(0.4, 0.7), lobes=0.12, where=None):
    unit = tile / S
    x, y = rng.uniform(0, S, count), rng.uniform(0, S, count)
    if where is not None:
        keep = rng.random(count) < where[y.astype(int) % S, x.astype(int) % S]
        x, y = x[keep], y[keep]
        count = len(x)
    out = np.array(h / unit, dtype=np.float64)
    tone, who = np.ones((S, S)), np.full((S, S), -1, np.int32)
    size = rng.uniform(*length, count) / unit
    _leaves(out, tone, who, x, y, rng.uniform(0, 6.3, count), size, size * rng.uniform(*slim, count), rng.normal(0.2, 0.5, count), rng.normal(0, 0.10, (count, 2)), rng.uniform(0, lobes, count), soft(np.asarray(h, dtype=np.float64), 8) / unit, 0.5)
    return (out * unit).astype(np.float32), tone, who


# ------------------------------------------------------------------- colour
def pick(rng, who, palette, spread=0.10):
    """A colour for every stone or blade, from a palette of (share, red, green, blue)."""
    palette = np.array(palette, float)
    n = max(int(who.max()) + 1, 1)
    which = rng.choice(len(palette), n, p=palette[:, 0] / palette[:, 0].sum())
    colour = palette[which, 1:] * rng.normal(1, spread, (n, 1)) * rng.normal(1, spread * 0.25, (n, 3))
    return np.clip(colour, 0.02, 2.0)[np.maximum(who, 0)]


def occlusion(h, tile, sizes=(2, 5, 12, 30, 80), strength=1.0):
    """How much of the sky each spot sees: hollows see less."""
    unit = tile / S
    dark = np.zeros((S, S), np.float32)
    for s in sizes:
        dark += np.clip((soft(h, s) - h) / (s * unit), -0.08, 1.2) * 0.62
    return np.clip(np.exp(-np.maximum(dark, 0) * strength), 0.08, 1).astype(np.float32)


def mix(a, b, t):
    t = t if np.ndim(a) == 2 else t[..., None]
    return a * (1 - t) + b * t


def finish(h, tile, colour, rough, relief=1.0, dirt=0.55, ao_strength=1.0, ao_sizes=(2, 5, 12, 30, 80)):
    """The four maps of a surface, at the size they are saved. `colour` is linear, and is brought to an average of one half."""
    unit = tile / S
    ao = occlusion(h, tile, ao_sizes, ao_strength)
    colour = colour * (ao[..., None] ** dirt)
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * unit) * relief
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * unit) * relief
    n = np.stack([-gx, -gy, np.ones_like(gx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    small = lambda y: cv2.resize(y.astype(np.float32), (T, T), interpolation=cv2.INTER_AREA)
    colour = small(colour)
    colour = colour * 0.5 / colour.mean()  # One factor for all three: the hue stays, the shader's tint adds to it.
    colour = np.where(colour > 0.8, 0.8 + (1 - np.exp(-(colour - 0.8) / 0.2)) * 0.2, colour)
    n = small(n)
    lost = np.linalg.norm(n, axis=-1)  # Where small bumps are averaged away, they go on as roughness.
    n /= lost[..., None]
    rough = np.sqrt(np.clip(small(rough) ** 2 + (1 - lost) * 0.8, 0, 1))
    low, high = np.percentile(h, 0.3), np.percentile(h, 99.7)
    return dict(colour=np.clip(colour, 0, 1), height=np.clip((small(h) - low) / (high - low), 0, 1), normal=n, rough=np.clip(rough, 0.03, 1), ao=np.clip(small(ao), 0, 1), depth=high - low, tile=tile)


GREY = np.ones((1, 1, 3))


def tinted(*rgb):
    return np.ones((S, S, 1)) * np.array(rgb)


# ------------------------------------------------------------------ surfaces
EARTH = [(4, .52, .46, .39), (3, .60, .54, .47), (2, .42, .37, .33), (2, .66, .55, .43), (1, .72, .69, .65), (1, .36, .33, .32)]


def packed_road(rng):
    """A dirt road, driven hard: fine earth with stones pressed in flush, and grit on top."""
    tile = 3.0
    base = fbm(rng, 1.9, 2) * 0.0035 + fbm(rng, 1.2, 24) * 0.0010 + fbm(rng, 0.55, 90) * 0.00042
    h, who = stones(base, rng, 9500, .0045, .050, tile, 2.9, (.25, .75), (.20, .52), "big first")
    press = base + 0.0032 + soft(fbm(rng, 1.5, 6), 2) * 0.0024
    h = np.where(h > press, press + (h - press) * 0.45, h)  # Wheels have ground the tops down.
    h, grit = stones(h, rng, 26000, .0011, .0042, tile, 2.2, (.1, .7), (.05, .4))
    dust = fbm(rng, 1.4, 3) * .5 + fbm(rng, .7, 60) * .5
    ground = tinted(.56, .47, .38) * (1 + .07 * dust + .10 * fbm(rng, .3, 200))[..., None]
    ground = mix(ground, tinted(.46, .375, .30), step(.1, 1.6, fbm(rng, 1.7, 2)) * .45)
    colour = np.where((who >= 0)[..., None], mix(pick(rng, who, EARTH, .12), ground, np.clip(.26 + .30 * dust, 0, .85)), ground)
    colour = np.where((grit >= 0)[..., None], pick(rng, grit, EARTH, .2), colour)
    rough = .90 - .10 * (who >= 0) + .03 * dust
    return finish(h, tile, colour, rough, 1.25, .6)


def gravel(rng):
    """Loose, broken stones, as thrown to the side by wheels."""
    tile = 2.2
    base = fbm(rng, 2.0, 2) * .010 + fbm(rng, 1.0, 40) * .0012
    h, who = stones(base, rng, 15000, .0035, .034, tile, 2.3, (.02, .35), (.0, .35))
    earth = step(-.004, -.012, h - soft(h, 40)) * .8
    colour = pick(rng, who, EARTH, .16) * (1 + .10 * fbm(rng, .5, 60))[..., None]
    colour = np.where((who >= 0)[..., None], colour, tinted(.44, .37, .30))
    colour = mix(colour, tinted(.50, .42, .34) * (1 + .1 * fbm(rng, .5, 80))[..., None], np.clip(earth + .16, 0, 1))
    return finish(h, tile, colour, .84 + .05 * fbm(rng, .6, 40), 1.0, .75)


def mud(rng):
    """Churned mud with the prints of tyre lugs. The hollows hold water."""
    tile = 3.0
    h = fbm(rng, 2.2, 1.5) * .016 + fbm(rng, 1.8, 10) * .0048
    v, u = np.mgrid[0:S, 0:S] / S * tile
    for _ in range(5):  # Tyres have rolled through, in all directions: rows of lugs, pressed in and pushed up beside.
        x, y, a = rng.uniform(0, tile), rng.uniform(0, tile), rng.uniform(0, 6.3)
        du, dv = (u - x + tile / 2) % tile - tile / 2, (v - y + tile / 2) % tile - tile / 2
        along, across = du * np.cos(a) + dv * np.sin(a), -du * np.sin(a) + dv * np.cos(a) + .06 * fbm(rng, 2.2, 1)
        inside = step(.155, .12, np.abs(across)) * step(1.15, .55, np.abs(along))
        lug = step(-.25, .35, np.sin((along + np.abs(across) * .8 * np.sign(across)) * 2 * np.pi / .085)) * step(.004, .02, np.abs(np.abs(across) - .06))
        h = h - inside * (.012 + .017 * lug) + step(.05, .0, np.abs(np.abs(across) - .175)) * step(1.15, .55, np.abs(along)) * .013
    h = soft(h, 1.6) + fbm(rng, 1.7, 24) * .0011
    h, who = stones(h, rng, 700, .003, .016, tile, 2.8, (.4, .9), (.4, .8))
    low = soft(h, 60) - h
    colour = tinted(.50, .43, .36) * (1 + .14 * fbm(rng, 1.6, 3) + .05 * fbm(rng, .6, 60))[..., None]
    colour = mix(colour, tinted(.34, .285, .24), step(-.004, .012, low))
    rough = np.clip(.50 - .32 * step(-.002, .013, low) + .06 * fbm(rng, 1.4, 6), .12, .9)
    return finish(h, tile, colour, rough, 1.0, .35)


def sand(rng):
    """Fine sand that the wind has combed, with a few small stones."""
    tile = 3.0
    v, u = np.mgrid[0:S, 0:S] / S
    bend = fbm(rng, 2.3, 1, 14) * .32
    phase = (v * 22 + bend * 3 + u * 2) % 1
    crest = np.where(phase < .68, phase / .68, (1 - phase) / .32)
    strength = step(-1.2, .9, fbm(rng, 2.2, 1, 10))
    h = soft(crest * strength * .0085, 5) + fbm(rng, 2.0, 1.5) * .0055 + fbm(rng, .25, 300) * .00030 + fbm(rng, 1.2, 30) * .0004
    h, who = stones(h, rng, 420, .002, .013, tile, 2.6, (.3, .9), (.2, .6))
    grain = fbm(rng, .1, 350)
    colour = tinted(.55, .485, .40) * (1 + .055 * grain + .05 * fbm(rng, 1.8, 2) - .05 * step(.3, 1.0, crest) * strength)[..., None]
    colour = np.where((who >= 0)[..., None], pick(rng, who, EARTH, .15), colour)
    return finish(h, tile, colour, .93 + .02 * grain, 1.1, .4)


def turf(rng, dry=False):
    """Grass seen from above. The dry one is thinner, and lies flat on the earth."""
    tile = 2.0
    base = fbm(rng, 1.9, 2) * .008 + fbm(rng, 1.0, 40) * .0015
    clumps = np.clip(.74 + .34 * fbm(rng, 1.3, 4, 60) - (.26 if dry else 0), .06, 1)
    earth, who = stones(base, rng, 2600, .002, .012, tile, 2.6, (.2, .7), (.3, .7))
    colour = np.where((who >= 0)[..., None], pick(rng, who, EARTH, .15), tinted(.42, .345, .27) * (1 + .12 * fbm(rng, .7, 20))[..., None])
    h = earth
    if dry:
        layers = [(26000, (.03, .09), (.0014, .0026), (.001, .006), [(3, .60, .51, .36), (2, .70, .61, .44), (1, .47, .39, .28)]),
                  (26000, (.03, .10), (.0013, .0026), (.006, .024), [(4, .74, .65, .45), (3, .82, .73, .53), (2, .62, .55, .34), (1, .50, .52, .30)])]
    else:
        layers = [(26000, (.03, .08), (.0014, .0026), (.002, .008), [(3, .52, .45, .30), (2, .40, .38, .22), (1, .62, .54, .38)]),
                  (44000, (.03, .085), (.0016, .0034), (.012, .034), [(5, .40, .47, .22), (3, .48, .53, .27), (2, .34, .41, .20), (1.3, .64, .58, .34)])]
    for count, length, width, lift, palette in layers:
        was = h
        h, tone, along, who = blades(h, rng, count, length, width, lift, tile, where=clumps)
        fresh = h > was
        blade = pick(rng, who, palette, .14) * (tone * (.68 + .52 * along))[..., None]
        colour = np.where(fresh[..., None], blade, colour)
    return finish(h, tile, colour, .88 + .04 * fbm(rng, .5, 40), .55, .62, .8)


def soil(rng):
    """Dry earth that nothing holds together: crumbs, clods, roots and a few stalks."""
    tile = 2.4
    base = fbm(rng, 2.0, 2) * .010 + fbm(rng, 1.3, 16) * .0030 + fbm(rng, .7, 80) * .0008
    h, clod = stones(base, rng, 14000, .0035, .034, tile, 2.6, (.45, 1.0), (.15, .6))
    h, grit = stones(h, rng, 24000, .0011, .0040, tile, 2.0, (.2, .9), (.1, .5))
    was = h
    h, tone, along, who = blades(h, rng, 900, (.02, .09), (.0010, .0022), (.002, .006), tile)
    colour = tinted(.52, .43, .345) * (1 + .10 * fbm(rng, 1.4, 4) + .07 * fbm(rng, .3, 200))[..., None]
    colour = np.where((clod >= 0)[..., None], colour * pick(rng, clod, [(1, 1, 1, 1)], .09), colour)
    colour = np.where((grit >= 0)[..., None], mix(pick(rng, grit, EARTH, .15), colour, np.full((S, S), .5)), colour)
    colour = np.where((h > was)[..., None], tinted(.64, .55, .41) * tone[..., None], colour)
    return finish(h, tile, colour, .93 + .02 * fbm(rng, .5, 60), 1.0, .7)


def pavement(rng):
    """Desert pavement: pebbles packed side by side on silt, darkened by the sun."""
    tile = 2.6
    base = fbm(rng, 1.8, 2) * .004 + fbm(rng, .8, 60) * .0006
    cover = np.clip(.80 + .45 * fbm(rng, 1.6, 2.5, 30), .12, 1)
    h, who = stones(base, rng, 34000, .0040, .030, tile, 2.2, (.10, .65), (.05, .42), where=cover)
    h, grit = stones(h, rng, 16000, .0011, .0035, tile, 2.0, (.2, .8), (.2, .5))
    silt = tinted(.60, .525, .43) * (1 + .05 * fbm(rng, .4, 120) + .05 * fbm(rng, 1.6, 3))[..., None]
    varnish = [(4, .44, .36, .30), (3, .55, .46, .38), (2, .34, .285, .255), (2, .66, .58, .49), (1, .76, .72, .66)]
    colour = np.where((who >= 0)[..., None], pick(rng, who, varnish, .13) * (1 + .09 * fbm(rng, .5, 70))[..., None], silt)
    colour = np.where((grit >= 0)[..., None], pick(rng, grit, varnish, .2), colour)
    return finish(h, tile, colour, .84 + .06 * (who < 0), 1.0, .7)


def broken(rng, count, tilt, wobble=.012):
    """Blocks that have cracked apart, each with a face of its own. Heights in tiles, distance to the next crack, which block."""
    near, next_, who, centre = cells(rng, count, wobble)
    v, u = np.mgrid[0:S, 0:S] / S
    n = len(centre)
    lean, step_ = rng.normal(0, tilt, (n, 2)), rng.normal(0, tilt * .30 / np.sqrt(n) * 3, n)
    du, dv = (u - centre[who, 0] + .5) % 1 - .5, (v - centre[who, 1] + .5) % 1 - .5
    return (lean[who, 0] * du + lean[who, 1] * dv + step_[who]).astype(np.float32), ((next_ - near) * np.sqrt(n)).astype(np.float32), who


def granite(rng):
    """Bare rock in blocks: large faces, broken edges, cracks, lichen."""
    tile = 5.0
    big, gap, who = broken(rng, 16, .30, .03)
    mid, gap2, who2 = broken(rng, 170, .34, .014)
    small, gap3, _ = broken(rng, 1700, .30, .006)
    h = (big + mid * .75 + small * .42) * tile + fbm(rng, 1.7, 3) * .020 + fbm(rng, 1.1, 40) * .0026 + fbm(rng, .6, 160) * .0006
    h -= step(.12, .0, gap) * .06 + step(.07, .0, gap2) * .020 * step(-1, 1, fbm(rng, 1.5, 3)) + step(.08, 0, gap3) * .003 * step(-.5, 1, fbm(rng, 1.3, 5))
    h = soft(h, 1.1)
    stain = step(-.2, 1.5, fbm(rng, 1.8, 2))
    colour = tinted(.52, .50, .475) * pick(rng, who2, [(1, 1, 1, 1)], .10) * (1 + .09 * fbm(rng, 1.0, 12) + .10 * fbm(rng, .1, 250))[..., None]
    colour = mix(colour, tinted(.60, .49, .39), stain * .45)
    lichen = step(1.0, 1.35, fbm(rng, 1.1, 8, 200) + .35 * fbm(rng, .6, 50))
    colour = mix(colour, tinted(.56, .57, .46), lichen * .75)
    colour = mix(colour, tinted(.30, .28, .27), step(.05, 0, gap2) * .30)
    return finish(h, tile, colour, .80 + .06 * fbm(rng, .8, 20), .9, .8, 1.0, (2, 5, 12, 30, 80, 160))


def layered(rng):
    """Sandstone and shale, seen from the side: beds of uneven thickness, hard ones that stand out, and joints across them."""
    tile = 6.0
    v = np.mgrid[0:S, 0:S][0] / S
    v = (v + .010 * fbm(rng, 2.0, 1, 40, (1.3, .5)) + .0016 * fbm(rng, 1.1, 20)) % 1
    edges = np.sort(rng.random(26))
    edges = edges[np.concatenate(([True], np.diff(edges) > .012))]
    bed = np.searchsorted(edges, v) % len(edges)
    hard = rng.random(len(edges))
    below, above = edges[bed - 1], edges[bed]
    thick = np.where(bed == 0, 1 - edges[-1] + edges[0], above - below)
    share = np.where(v < edges[0], v + 1 - edges[-1], v - below) / thick
    share = np.where(v > edges[-1], (v - edges[-1]) / thick, share)
    face = np.clip(share * (1 - share) * 4, 0, 1) ** .35
    h = (hard[bed] * .11 + .05) * face
    blocks, gap, who = broken(rng, 140, .13, .010)
    h += blocks * tile * .55 * (hard[bed] > .35) - step(.08, 0, gap) * .040 * (hard[bed] > .3)
    fine = fbm(rng, .9, 14, 500, (1.0, .10))  # Thin laminations.
    h += fine * .0050 + fbm(rng, 1.7, 3) * .014 + fbm(rng, 1.0, 40) * .0026 + fbm(rng, .5, 160) * .0009
    h = soft(h, 1.0)
    tones = rng.normal(1, .14, len(edges))
    colour = tinted(.55, .49, .43) * (tones[bed] * (1 + .10 * fine + .07 * fbm(rng, 1.2, 6) + .06 * fbm(rng, .1, 250)))[..., None]
    streaks = step(.3, 1.8, fbm(rng, 1.1, 3, 200, (.09, 1.0)))  # Rain has washed dark stains down the wall.
    colour = mix(colour, tinted(.36, .31, .275), streaks * .42)
    return finish(h, tile, colour, .86 + .04 * fbm(rng, .8, 20), .9, .8, 1.0, (2, 5, 12, 30, 80, 160))


def scree(rng):
    """Rubble below a cliff."""
    tile = 4.5
    base = fbm(rng, 2.0, 1.5) * .05
    h, who = stones(base, rng, 7000, .012, .22, tile, 2.7, (.0, .22), (.0, .35), "mixed")
    h, chips = stones(h, rng, 9000, .004, .014, tile, 2.0, (.0, .3), (.0, .4))
    h += fbm(rng, 1.0, 40) * .0016
    colour = pick(rng, who, [(3, .52, .49, .45), (3, .60, .56, .51), (2, .44, .41, .385), (1, .62, .51, .41)], .11) * (1 + .09 * fbm(rng, 1.0, 14) + .08 * fbm(rng, .1, 250))[..., None]
    colour = np.where((chips >= 0)[..., None], pick(rng, chips, EARTH, .15), colour)
    low = step(.0, .05, soft(h, 70) - h)
    colour = mix(colour, tinted(.40, .335, .27), low * .75)
    return finish(h, tile, colour, .86 + .05 * low, .9, .7, 1.0, (2, 5, 12, 30, 80, 160))


def forest_floor(rng):
    """Needles, twigs, cones and a few leaves on dark earth."""
    tile = 2.0
    base = fbm(rng, 1.9, 2) * .010 + fbm(rng, 1.0, 40) * .0018
    colour = tinted(.25, .195, .145) * (1 + .20 * fbm(rng, .8, 20))[..., None]
    h = base
    for count, length, width, lift, palette in (
            (30000, (.02, .055), (.0011, .0018), (.001, .005), [(3, .42, .30, .19), (2, .33, .235, .155), (1, .54, .40, .25)]),
            (26000, (.02, .060), (.0011, .0019), (.003, .009), [(3, .56, .39, .23), (2, .66, .48, .29), (1, .42, .30, .20)]),
            (260, (.08, .32), (.0035, .010), (.004, .010), [(2, .40, .33, .27), (1, .52, .47, .41)])):
        was = h
        h, tone, along, who = blades(h, rng, count, length, width, lift, tile, bend=.35)
        colour = np.where((h > was)[..., None], pick(rng, who, palette, .15) * tone[..., None], colour)
    was = h
    h, tone, who = leaves(h, rng, 210, (.025, .06), tile, (.45, .8))
    colour = np.where((h > was)[..., None], pick(rng, who, [(2, .60, .43, .22), (1, .70, .56, .30), (1, .42, .31, .20)], .12) * tone[..., None], colour)
    return finish(h, tile, colour, .90 + .03 * fbm(rng, .5, 40), .7, .75, .9)


def cracked_clay(rng):
    """The bed of a dry lake: plates that curl up at the rims, cracks within the plates."""
    tile = 3.2
    near, next_, who, _ = cells(rng, 200, .011, .85)
    gap = (next_ - near) * np.sqrt(196)
    near2, next2, who2, _ = cells(rng, 1500, .006, .9)
    gap2 = (next2 - near2) * np.sqrt(1444)
    level = rng.normal(0, .0014, who.max() + 1)[who]
    fine = step(.10, .02, gap2) * step(-.2, .9, fbm(rng, 1.6, 2)) * .0022
    h = level + .0050 * np.exp(-gap / .16) - .030 * step(.115, .035, gap) - fine + fbm(rng, 1.7, 4) * .0009 + fbm(rng, .6, 100) * .00022
    h = soft(h, 1.2)
    crack = step(.12, .045, gap)
    colour = tinted(.55, .50, .435) * pick(rng, who, [(1, 1, 1, 1)], .035) * (1 + .045 * fbm(rng, 1.6, 3) + .035 * fbm(rng, .3, 150))[..., None]
    colour = mix(colour, tinted(.60, .56, .50), step(.35, .10, gap) * .35)
    colour = mix(colour, tinted(.26, .215, .175), crack * .85)
    return finish(h, tile, colour, .90 - .05 * (1 - crack), 1.1, .5)


def snow(rng):
    """Old snow: soft waves, melted hollows, a crust of grains."""
    tile = 4.0
    h = fbm(rng, 2.3, 1.5) * .030 + fbm(rng, 1.6, 12, 200, (1, 1.8)) * .0040 + fbm(rng, .5, 200) * .0005
    colour = tinted(.80, .84, .90) * (1 + .02 * fbm(rng, 1.4, 4) + .03 * fbm(rng, .1, 300))[..., None]
    return finish(h, tile, colour, .62 + .08 * fbm(rng, .3, 150), .9, .25)


def asphalt(rng):
    """Old asphalt: worn stones in tar, cracks that have been left alone."""
    tile = 2.6
    base = fbm(rng, 1.8, 2) * .0014
    h, who = stones(base, rng, 42000, .0022, .0070, tile, 1.6, (.2, .7), (.35, .75))
    top = base + .0022
    h = np.where(h > top, top + (h - top) * .22, h)
    near, next_, _, _ = cells(rng, 24, .05)
    gap = (next_ - near) * np.sqrt(16)
    crack = step(.030, .010, gap) * step(-.6, .5, fbm(rng, 1.7, 1.5))
    h -= crack * .010
    colour = np.where((who >= 0)[..., None], pick(rng, who, [(4, .50, .49, .48), (2, .62, .60, .57), (2, .40, .39, .385)], .12), tinted(.33, .325, .32))
    colour = mix(colour, tinted(.48, .455, .42), step(.2, 1.8, fbm(rng, 1.7, 2)) * .35)
    colour = mix(colour, tinted(.17, .165, .16), crack * .9)
    return finish(h, tile, colour, .84 - .05 * (who >= 0), .9, .45)


def limerock(rng):
    """Crushed limestone, rolled flat: pale powder with chips and shells in it."""
    tile = 2.8
    base = fbm(rng, 1.9, 2) * .0036 + fbm(rng, .8, 50) * .0007
    h, who = stones(base, rng, 17000, .0035, .030, tile, 2.6, (.05, .45), (.15, .50), "big first")
    press = base + .0030
    h = np.where(h > press, press + (h - press) * .45, h)
    h, grit = stones(h, rng, 24000, .0011, .0040, tile, 2.0, (.1, .8), (.1, .5))
    powder = tinted(.555, .53, .475) * (1 + .045 * fbm(rng, .4, 120) + .06 * fbm(rng, 1.6, 2.5))[..., None]
    pale = [(4, .60, .58, .53), (2, .68, .665, .62), (2, .50, .475, .42), (1, .42, .40, .37)]
    colour = np.where((who >= 0)[..., None], mix(pick(rng, who, pale, .09), powder, np.full((S, S), .38)), powder)
    colour = np.where((grit >= 0)[..., None], pick(rng, grit, pale, .12), colour)
    return finish(h, tile, colour, .90 - .05 * (who >= 0), 1.15, .6)


LAYERS = [("road", packed_road), ("gravel", gravel), ("mud", mud), ("sand", sand), ("turf", turf), ("straw", lambda r: turf(r, True)), ("soil", soil), ("pavement", pavement),
          ("granite", granite), ("layered", layered), ("scree", scree), ("forest", forest_floor), ("clay", cracked_clay), ("snow", snow), ("asphalt", asphalt), ("limerock", limerock)]


def srgb(y):
    return np.where(y <= 0.0031308, y * 12.92, 1.055 * np.maximum(y, 1e-9) ** (1 / 2.4) - 0.055)


def macro():
    """Slow clouds that the shader mixes surfaces with. Red has the average and spread the shader counts on; green are ridges, blue
    is another cloud, alpha fine speckle."""
    global S
    was, S = S, 1024
    rng = np.random.default_rng(900)
    red = 0.38 + 0.060 * fbm(rng, 1.15, 2)
    ridges = 1 - np.abs(fbm(rng, 1.5, 2)) * 0.62
    out = np.stack([red, ridges, 0.5 + 0.17 * fbm(rng, 1.5, 2), 0.5 + 0.16 * fbm(rng, .45, 24)], -1)
    S = was
    cv2.imwrite(str(OUT / "macro.png"), cv2.cvtColor((np.clip(out, 0, 1) * 255 + .5).astype(np.uint8), cv2.COLOR_RGBA2BGRA))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    only = sys.argv[1:]
    store = Path("/tmp/ground")
    store.mkdir(exist_ok=True)
    for i, (name, make) in enumerate(LAYERS):
        if only and name not in only:
            continue
        maps = make(np.random.default_rng(1000 + i))
        np.savez(store / f"{name}.npz", **maps)
        print(f"{name}: {maps['tile']} m, {maps['depth'] * 100:.1f} cm deep, roughness {maps['rough'].mean():.2f}, occlusion {maps['ao'].mean():.2f}", flush=True)
    macro()
    colour, detail = np.zeros((4 * T, 4 * T, 4), np.uint8), np.zeros((4 * T, 4 * T, 4), np.uint8)
    for i, (name, _) in enumerate(LAYERS):
        if not (store / f"{name}.npz").exists():
            continue
        m = np.load(store / f"{name}.npz")
        spot = np.s_[i // 4 * T:(i // 4 + 1) * T, i % 4 * T:(i % 4 + 1) * T]
        byte = lambda y: (np.clip(y, 0, 1) * 255 + .5).astype(np.uint8)
        colour[spot] = byte(np.dstack([srgb(m["colour"]), m["height"]]))
        detail[spot] = byte(np.dstack([m["rough"], m["normal"][..., 1] * .5 + .5, m["ao"], m["normal"][..., 0] * .5 + .5]))
    # Grey pictures pack far better than coloured ones, and the compressed texture keeps green and alpha best.
    Image.fromarray(colour, "RGBA").save(OUT / "ground_colour.webp", quality=90, alpha_quality=80, method=6)
    detail[..., 0] = detail[..., 2] = detail[..., 1]
    Image.fromarray(detail, "RGBA").save(OUT / "ground_normal.webp", quality=90, alpha_quality=75, method=6)


if __name__ == "__main__":
    main()
