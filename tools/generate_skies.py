#!/usr/bin/env python3
"""Works out the sky of every stage: the light in the air, and clouds that the sun shines through.

    python3 tools/generate_skies.py [name ...]      (needs numpy, numba, scipy, opencv, pillow)

The air is computed the way it is in nature: sunlight scattered by molecules, haze and ozone, once and many times over (after
Hillaire, "A Scalable and Production Ready Sky and Atmosphere Rendering Technique", 2020). The clouds are clouds of droplets in
three dimensions, through which every ray of sight and the light of the sun are followed. Two files per sky, in assets/sky:
    <name>_air.hdr       the clear sky, all around, small because it is smooth
    <name>_clouds.webp   colour (as its square root, times 2) and opacity of the clouds, upper half only
All brightness counts from a sun of energy 1 above the air. The script prints the colour that is left of it at the ground: that is
the colour for the Sun of the stage. Heights are spread unevenly over the pictures, most finely at the horizon; sky.gdshader reads
them the same way.
"""
import sys
from pathlib import Path

import cv2
import numpy as np
from numba import njit, prange
from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "assets" / "sky"
W, H = 4096, 1024
EARTH, TOP = 6360e3, 6460e3
RAYLEIGH = np.array([5.802e-6, 13.558e-6, 33.1e-6])
OZONE = np.array([0.650e-6, 1.881e-6, 0.085e-6])

# name: way to the sun, haze, clouds: cover, scale of the pattern in m, base, thickness, density, veil of ice clouds, seed
SKIES = {
    "hollow": dict(sun=(-.568, .469, .676), haze=1.6, cover=.47, size=5200, base=1300, thick=1500, dense=.050, veil=.18, seed=4),
    "colorado": dict(sun=(-.50, .62, .605), haze=.7, cover=.50, size=6200, base=1700, thick=2300, dense=.055, veil=.10, seed=11),
    "wyoming": dict(sun=(-.597, .557, .577), haze=.8, cover=.43, size=4200, base=2100, thick=1050, dense=.045, veil=.42, seed=23),
    "texas": dict(sun=(-.71, .40, .58), haze=1.8, cover=.46, size=8200, base=1500, thick=3900, dense=.055, veil=.16, seed=31),
    "california": dict(sun=(.877, .329, .349), haze=2.6, cover=0.0, size=5000, base=2900, thick=420, dense=.018, veil=.74, seed=47),
    "florida": dict(sun=(-.80, .52, .30), haze=3.4, cover=.55, size=7200, base=900, thick=4300, dense=.050, veil=.38, seed=53),
    # For the intro: the sun has just come up over Colorado, and goes down in California. `grade` = what a film
    # would do to the colours: first near the horizon and of the clouds, then overhead.
    "dawn": dict(sun=(.88, .17, -.44), haze=1.5, cover=.34, size=5200, base=2300, thick=900, dense=.030, veil=.55, seed=61, grade=((1.18, .94, .78), (.92, .98, 1.10))),
    "sunset": dict(sun=(.88, .085, .47), haze=2.2, cover=.08, size=6500, base=3000, thick=600, dense=.020, veil=1.0, seed=79, grade=((1.55, .92, .62), (.80, .72, 1.05))),
}


# ------------------------------------------------------------------- the air
@njit(cache=True)
def exit_length(r, mu, radius):
    b = r * mu
    d = b * b - r * r + radius * radius
    return -b + np.sqrt(d) if d >= 0 else -1.0


@njit(cache=True)
def hits_ground(r, mu):
    return mu < 0 and r * r * (mu * mu - 1) + EARTH * EARTH >= 0


@njit(cache=True)
def matter(h, haze):
    """What light meets at a height: scattering by air and haze, and all that is taken out of the ray."""
    a, m, o = np.exp(-h / 8000), np.exp(-h / 1200) * haze, max(0.0, 1 - abs(h - 25000) / 15000)
    air = RAYLEIGH * a
    dust = 3.996e-6 * m
    return air, dust, air + 4.40e-6 * m + OZONE * o


@njit(cache=True)
def shadowless(r, mu, haze):
    """How much sunlight arrives at a height from an angle."""
    if hits_ground(r, mu):
        return np.zeros(3)
    length = exit_length(r, mu, TOP)
    depth = np.zeros(3)
    n = 40
    for i in range(n):
        t = length * (i + .5) / n
        h = np.sqrt(r * r + t * t + 2 * r * t * mu) - EARTH
        depth += matter(h, haze)[2] * length / n
    return np.exp(-depth)


@njit(cache=True, parallel=True)
def sunlight_table(haze):
    y = np.zeros((64, 256, 3))
    for i in prange(64):
        for j in range(256):
            y[i, j] = shadowless(EARTH + 1 + (TOP - EARTH - 2) * (i / 63) ** 2, -.2 + 1.2 * j / 255, haze)
    return y


@njit(cache=True)
def sunlight(table, h, mu):
    a, b = np.sqrt(min(max(h / (TOP - EARTH), 0), 1)) * 63, min(max((mu + .2) / 1.2, 0), 1) * 255
    i, j = min(int(a), 62), min(int(b), 254)
    f, g = a - i, b - j
    return (table[i, j] * (1 - g) + table[i, j + 1] * g) * (1 - f) + (table[i + 1, j] * (1 - g) + table[i + 1, j + 1] * g) * f


@njit(cache=True)
def phase_air(c):
    return 3 / (16 * np.pi) * (1 + c * c)


@njit(cache=True)
def phase_dust(c, g):
    return 3 / (8 * np.pi) * (1 - g * g) * (1 + c * c) / ((2 + g * g) * (1 + g * g - 2 * g * c) ** 1.5)


@njit(cache=True, parallel=True)
def many_table(table, haze):
    """Light that has been scattered more than once, by height and height of the sun."""
    y = np.zeros((32, 32, 3))
    for i in prange(32):
        for j in range(32):
            h, mu_s = 1 + (TOP - EARTH - 2) * i / 31, -1 + 2 * j / 31
            r = EARTH + h
            total, share = np.zeros(3), np.zeros(3)
            for a in range(8):
                for b in range(8):
                    th, ph = np.arccos(1 - 2 * (a + .5) / 8), 2 * np.pi * (b + .5) / 8
                    mu = np.cos(th)
                    ground = hits_ground(r, mu)
                    length = -r * mu - np.sqrt(max(r * r * (mu * mu - 1) + EARTH * EARTH, 0)) if ground else exit_length(r, mu, TOP)
                    left = np.ones(3)
                    n = 20
                    for k in range(n):
                        t = length * (k + .5) / n
                        rr = np.sqrt(r * r + t * t + 2 * r * t * mu)
                        cs = (r * mu_s + t * (mu * mu_s + np.sin(th) * np.cos(ph) * np.sqrt(max(1 - mu_s * mu_s, 0)))) / rr
                        air, dust, lost = matter(rr - EARTH, haze)
                        s = air + dust
                        step = np.exp(-lost * length / n)
                        took = (1 - step) / np.maximum(lost, 1e-12)
                        total += left * s * took * sunlight(table, rr - EARTH, cs) / (4 * np.pi) / 64
                        share += left * s * took / 64
                        left = left * step
                    if ground:
                        total += left * .3 / np.pi * sunlight(table, 0, mu_s) * max(mu_s, 0) / 64
            y[i, j] = total / (1 - share)
    return y


@njit(cache=True)
def look(way, sun, table, many, haze, reach):
    """The colour of the air in a direction, up to a distance, and what is left of things behind it."""
    r, mu = EARTH + 60.0, way[1]
    length = -r * mu - np.sqrt(max(r * r * (mu * mu - 1) + EARTH * EARTH, 0)) if hits_ground(r, mu) else exit_length(r, mu, TOP)
    length = min(length, reach)
    c = way[0] * sun[0] + way[1] * sun[1] + way[2] * sun[2]
    pa, pd = phase_air(c), phase_dust(c, .76)
    light, left = np.zeros(3), np.ones(3)
    n = 48
    was = 0.0
    for k in range(n):
        end = length * ((k + 1) / n) ** 2
        t, dt = (was + end) / 2, end - was
        was = end
        y = r + t * mu
        rr = np.sqrt(r * r + t * t + 2 * r * t * mu)
        cs = (y * sun[1] + t * (way[0] * sun[0] + way[2] * sun[2])) / rr
        h = rr - EARTH
        air, dust, lost = matter(h, haze)
        a, b = min(max(h / (TOP - EARTH), 0), 1) * 31, (cs + 1) / 2 * 31
        i, j = min(int(a), 30), min(int(b), 30)
        f, g = a - i, b - j
        ms = (many[i, j] * (1 - g) + many[i, j + 1] * g) * (1 - f) + (many[i + 1, j] * (1 - g) + many[i + 1, j + 1] * g) * f
        s = sunlight(table, h, cs) * (air * pa + dust * pd) + ms * (air + dust)
        step = np.exp(-lost * dt)
        light += left * s * (1 - step) / np.maximum(lost, 1e-12)
        left = left * step
    return light * np.pi, left


@njit(cache=True, parallel=True)
def air_picture(sun, table, many, haze, w, h):
    y = np.zeros((h, w, 3))
    for j in prange(h):
        v = 1 - 2 * (j + .5) / h
        up = np.sign(v) * v * v * np.pi / 2
        for i in range(w):
            u = (i + .5) / w * 2 * np.pi
            way = np.array([np.sin(u) * np.cos(up), np.sin(up), -np.cos(u) * np.cos(up)])
            y[j, i] = look(way, sun, table, many, haze, 1e9)[0]
    return y


# ---------------------------------------------------------------- the clouds
@njit(cache=True)
def _hash(x, y, z, seed):
    n = (x * 73856093) ^ (y * 19349663) ^ (z * 83492791) ^ (seed * 2654435761)
    n = (n ^ (n >> 13)) * 1274126177 & 0x7fffffff
    return ((n ^ (n >> 16)) & 0xffff) / 65535.0


@njit(cache=True, parallel=True)
def bubbles(n, cells, seed):
    """Tiling noise that looks like a heap of balls: 1 in their middles, 0 between them."""
    y = np.zeros((n, n, n), np.float32)
    px = np.zeros((cells, cells, cells, 3))
    for a in range(cells):
        for b in range(cells):
            for c in range(cells):
                for k in range(3):
                    px[a, b, c, k] = _hash(a, b, c, seed + k * 101)
    for i in prange(n):
        for j in range(n):
            for k in range(n):
                p = np.array([i, j, k]) * cells / n
                q = np.array([int(p[0]), int(p[1]), int(p[2])])
                best = 9.0
                for a in range(-1, 2):
                    for b in range(-1, 2):
                        for c in range(-1, 2):
                            s = px[(q[0] + a) % cells, (q[1] + b) % cells, (q[2] + c) % cells]
                            d = (q[0] + a + s[0] - p[0]) ** 2 + (q[1] + b + s[1] - p[1]) ** 2 + (q[2] + c + s[2] - p[2]) ** 2
                            best = min(best, d)
                y[i, j, k] = max(1 - np.sqrt(best), 0)
    return y


def smooth_noise(rng, shape, power, low):
    f = np.sqrt(sum(np.meshgrid(*[np.fft.fftfreq(n, 1 / n) ** 2 for n in shape], indexing="ij")))
    f[(0,) * len(shape)] = 1
    y = np.fft.ifftn(np.fft.fftn(rng.normal(size=shape)) * f ** -power * (f >= low)).real
    return (y / y.std()).astype(np.float32)


@njit(cache=True)
def at3(t, x, y, z):
    n = t.shape[0]
    x, y, z = x * n, y * n, z * n
    i, j, k = int(np.floor(x)), int(np.floor(y)), int(np.floor(z))
    f, g, h = x - i, y - j, z - k
    a, b, c, d, e, q = i % n, (i + 1) % n, j % n, (j + 1) % n, k % n, (k + 1) % n
    return (((t[a, c, e] * (1 - f) + t[b, c, e] * f) * (1 - g) + (t[a, d, e] * (1 - f) + t[b, d, e] * f) * g) * (1 - h)
            + ((t[a, c, q] * (1 - f) + t[b, c, q] * f) * (1 - g) + (t[a, d, q] * (1 - f) + t[b, d, q] * f) * g) * h)


@njit(cache=True)
def at2(t, x, z):
    n = t.shape[0]
    x, z = x * n, z * n
    i, k = int(np.floor(x)), int(np.floor(z))
    f, h = x - i, z - k
    a, b, e, q = i % n, (i + 1) % n, k % n, (k + 1) % n
    return (t[a, e] * (1 - f) + t[b, e] * f) * (1 - h) + (t[a, q] * (1 - f) + t[b, q] * f) * h


@njit(cache=True)
def droplets(x, h, z, spread, shape, detail, base, thick, size, fine):
    """Density of a heap cloud: a flat foot, a bulging head, taller where there is more of it."""
    if h < base or h > base + thick:
        return 0.0
    cover = at2(spread, x / size, z / size)
    if cover <= 0.02:
        return 0.0
    share = (h - base) / thick
    tall = .16 + .84 * cover
    if share >= tall:
        return 0.0
    q = share / tall
    form = min(q * 7 + .25, 1.0) * (1 - q * q) ** .6
    d = at3(shape, x / 4300, h / 3300, z / 4300) - (1 - (.25 + .75 * cover) * form)
    if d <= 0:
        return 0.0
    if fine:
        e = at3(detail, x / 900, h / 900, z / 900) * .46 + at3(detail, x / 310 + .3, h / 310, z / 310 + .7) * .32 + at3(detail, x / 118 + .6, h / 118, z / 118 + .2) * .22
        d = d - (1 - e) * .31 * (1 - min(d * 1.5, 1.0)) * (.35 + .65 * min(q * 3, 1.0))
    return min(max(d, 0.0) * 3.4, 1.0)


@njit(cache=True, parallel=True)
def cloud_picture(sun, table, many, haze, spread, shape, detail, ice, base, thick, size, dense, veil, below, above, sunny, w, h, noise):
    y = np.zeros((h, w, 4), np.float32)
    for j in prange(h):
        up = (1 - (j + .5) / h) ** (1 / .6) * np.pi / 2
        for i in range(w):
            u = (i + .5) / w * 2 * np.pi
            way = np.array([np.sin(u) * np.cos(up), np.sin(up), -np.cos(u) * np.cos(up)])
            c = way[0] * sun[0] + way[1] * sun[1] + way[2] * sun[2]
            r = EARTH
            near, far = exit_length(r, way[1], EARTH + base), exit_length(r, way[1], EARTH + base + thick)
            light, left, mean = np.zeros(3), 1.0, 0.0
            weight = 0.0
            if near < 65000:
                far = min(far, near + 22000)
                t = near + noise[j % 64, i % 64] * 60
                empty = 0
                while t < far and left > .004:
                    dt = max(26.0, t * .0016)
                    px, pz = way[0] * t, way[2] * t
                    ph = np.sqrt(EARTH ** 2 + t * t + 2 * EARTH * t * way[1]) - EARTH
                    d = droplets(px, ph, pz, spread, shape, detail, base, thick, size, True)
                    if d <= 0:
                        empty += 1
                        t += dt * (4.0 if empty > 6 else 1.0)
                        continue
                    if empty > 6:
                        empty = 0
                        t -= dt * 3.0
                        continue
                    empty = 0
                    # The way of the sun through the cloud above.
                    ds = 22.0
                    depth, s = 0.0, (noise[(j + 17) % 64, (i * 7 + 5) % 64] - .5) * 14.0
                    for k in range(8):
                        s += ds * .5
                        depth += droplets(px + sun[0] * s, ph + sun[1] * s, pz + sun[2] * s, spread, shape, detail, base, thick, size, k < 4) * ds
                        s += ds * .5
                        ds *= 1.75
                    depth *= dense
                    direct = 0.0
                    a, b, g = 1.0, 1.0, 1.0
                    for k in range(5):  # Light that has bounced about gets deeper in, and comes from everywhere.
                        p = .72 * (1 - (.82 * g) ** 2) / (4 * np.pi * (1 + (.82 * g) ** 2 - 1.64 * g * c) ** 1.5) + .28 * (1 - (.32 * g) ** 2) / (4 * np.pi * (1 + (.32 * g) ** 2 + .64 * g * c) ** 1.5)
                        direct += a * np.exp(-depth * b) * p
                        a *= .62
                        b *= .42
                        g *= .60
                    share = (ph - base) / thick
                    sky = above * (.30 + .70 * min(share * 1.6, 1.0)) + below * (.42 * (1 - min(share * 2.0, 1.0)))
                    glow = sunny * direct * np.pi * np.pi * .92 + sky * (.55 + .45 * np.exp(-d * 2))
                    took = 1 - np.exp(-d * dense * dt)
                    light += left * took * glow
                    mean += left * took * t
                    weight += left * took
                    left *= 1 - took
                    t += dt
            alpha = 1 - left
            if weight > 0:
                mean /= weight
            # High veils of ice.
            t = exit_length(r, way[1], EARTH + 8600.0)
            v = 0.0
            if t < 160000 and veil > 0:
                px, pz = way[0] * t, way[2] * t
                a = at2(ice, px / 52000 + .15 * at2(ice, pz / 90000, px / 90000), pz / 21000)
                b = at2(ice, px / 11000, pz / 5200 + .1 * a)
                v = min(max((a * .72 + b * .28 - (1 - veil) * .82) * 1.5, 0.0), 1.0) ** 1.5 * .58
                v = 1 - (1 - v) ** min(1 / max(way[1], .2), 3.0)
                p = .30 + .55 * max(c, 0.0) ** 6 + 1.6 * max(c, 0.0) ** 60
                veil_light = sunny * p * 1.05 + above * .45
                fade, behind = look(way, sun, table, many, haze, t)
                lit = veil_light * behind.mean() + fade * .9
                light = light + left * v * lit if weight == 0 else light
                extra = left * v
            # The air in front of the clouds.
            if weight > 0:
                fade, behind = look(way, sun, table, many, haze, mean)
                light = light * behind + fade * alpha
                if v > 0:
                    light += extra * lit
            y[j, i, :3] = light
            y[j, i, 3] = 1 - left * (1 - v)
    return y


def make(name, o, w=W, h=H):
    sun = np.array(o["sun"], float)
    sun /= np.linalg.norm(sun)
    table = sunlight_table(o["haze"])
    many = many_table(table, o["haze"])
    air = air_picture(sun, table, many, o["haze"], 256, 128)
    v = 1 - 2 * (np.arange(128) + .5) / 128
    up = np.sign(v) * v * v * np.pi / 2
    low = up < 0
    horizon = air[63].mean(0)
    # Under the horizon there is land, which the reflections of the truck see: earth, lit by sun and sky.
    ground = np.array([.20, .165, .13]) * (sunlight(table, 0, sun[1]) * sun[1] + air[~low].mean((0, 1)))
    k = np.clip(-up[low] / .30, 0, 1)[:, None, None]
    air[low] = air[63:64] * (1 - k) + ground * k
    grade = np.array(o.get("grade", ((1.0, 1.0, 1.0),) * 2))
    low_down = np.exp(-np.maximum(up, 0) / .30)[:, None, None]
    graded = air * (grade[0] * low_down + grade[1] * (1 - low_down))
    cv2.imwrite(str(OUT / f"{name}_air.hdr"), graded[..., ::-1].astype(np.float32))
    rng = np.random.default_rng(o["seed"])
    field = smooth_noise(rng, (640, 640), 2.7, 6)  # Clouds some kilometres apart, over a stretch of six times their size.
    cut = np.quantile(field, 1 - max(o["cover"], .01))
    spread = np.clip((field - cut) / (np.quantile(field, .995) - cut) * 1.05, 0, 1).astype(np.float32) * (o["cover"] > 0)
    n = 96
    heap = sum(bubbles(n, c, o["seed"] + c) * a for c, a in ((4, .55), (8, .28), (16, .17)))
    mist = smooth_noise(rng, (n, n, n), 2.6, 2)
    shape = np.clip((heap - heap.mean()) / heap.std() * .17 + .56 + mist * .05, 0, 1).astype(np.float32)
    detail = np.clip(sum(bubbles(64, c, o["seed"] + 7 + c) * a for c, a in ((4, .5), (8, .3), (16, .2))) * 1.3, 0, 1).astype(np.float32)
    ice = np.clip(smooth_noise(rng, (1024, 1024), 1.55, 1) * .17 + .5, 0, 1).astype(np.float32)
    above = air[:40].mean((0, 1))
    sunny = sunlight(table, o["base"], sun[1])
    below = ground * 1.0 + horizon * .15
    clouds = cloud_picture(sun, table, many, o["haze"], spread, shape, detail, ice, float(o["base"]), float(o["thick"]), float(o["size"]) * 6, o["dense"], o["veil"], below, above, sunny, w, h, rng.random((64, 64)))
    clouds[..., :3] *= grade[0]
    left = sunlight(table, 0, sun[1])
    print(f"{name}: sun {np.round(left / left.max(), 3)} x {left.max():.3f}, sky {np.round(air[~low].mean((0, 1)), 3)}, horizon {np.round(horizon, 3)}, clouds cover {clouds[..., 3].mean():.2f}, brightest {np.percentile(clouds[..., :3], 99.9):.2f}", flush=True)
    return air, clouds


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:] or SKIES:
        _, clouds = make(name, SKIES[name])
        rgb = np.sqrt(np.clip(clouds[..., :3], 0, 4) / 4)
        picture = (np.dstack([rgb, np.clip(clouds[..., 3], 0, 1)]) * 255 + .5).astype(np.uint8)
        Image.fromarray(picture, "RGBA").save(OUT / f"{name}_clouds.webp", quality=92, alpha_quality=95, method=6, exact=True)


if __name__ == "__main__":
    main()
