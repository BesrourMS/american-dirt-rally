#!/usr/bin/env python3
"""Makes the pictures of dust and spray: 4 x 4 puffs and 4 x 4 splashes, every one different.

    python3 tools/generate_effect_textures.py      (needs numpy, scipy, pillow)

red, green = the way the surface of the cloud faces (128 = towards the camera), blue = how deep the light gets into it, alpha.
"""
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

OUT = Path(__file__).resolve().parent.parent / "assets" / "textures"
S = 256


def fbm(rng, power, low, n=S):
    fy, fx = np.fft.fftfreq(n, 1 / n)[:, None], np.fft.rfftfreq(n, 1 / n)[None]
    f = np.hypot(fx, fy)
    f[0, 0] = 1
    y = np.fft.irfft2(np.fft.rfft2(rng.normal(size=(n, n))) * f ** -power * (f >= low), s=(n, n))
    return y / y.std()


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def puff(rng):
    """A cloud of many small billows, thick in the middle, torn at its edge."""
    v, u = np.mgrid[0:S, 0:S] / (S - 1) * 2 - 1
    warp = fbm(rng, 1.9, 2), fbm(rng, 1.9, 2)
    r = np.hypot(u * rng.uniform(.95, 1.15) + .16 * warp[0], v * rng.uniform(.95, 1.15) + .16 * warp[1])
    height, density = np.zeros((S, S)), np.zeros((S, S))
    for _ in range(90):  # Billows, the later ones smaller.
        a, d = rng.uniform(0, 6.3), .62 * np.sqrt(rng.random())
        size = rng.uniform(.10, .34) * (1.15 - d)
        q = np.hypot(u - np.cos(a) * d, v - np.sin(a) * d) / size
        ball = np.sqrt(np.clip(1 - q * q, 0, 1)) * size
        height = np.maximum(height, ball + rng.uniform(0, .35) * (1 - d) * (q < 1))
        density += np.clip(1 - q * q, 0, 1) ** 2 * size
    height = gaussian_filter(height, 9) + .034 * gaussian_filter(fbm(rng, 2.0, 4), 2) * step(1.0, .3, r)
    y = density / density.max()
    alpha = .42 * step(.92, .05, r) + .58 * step(.0, .75, y + .075 * fbm(rng, 1.6, 3) * step(0, .2, y)) * step(1.0, .40, r)
    alpha = gaussian_filter(np.clip(alpha * (.84 + .15 * fbm(rng, 1.7, 4)), 0, 1), 2.6)
    edge = step(1.0, .80, np.maximum(np.abs(u), np.abs(v)))
    gy, gx = np.gradient(height, 2 / S)
    n = np.stack((-gx * .62, gy * .62), -1)
    n /= np.sqrt(1 + (n ** 2).sum(-1, keepdims=True))
    hollow = np.clip(.55 + (height - gaussian_filter(height, 20)) * 3.2, 0, 1)
    return np.dstack((n * .5 + .5, hollow, alpha * edge))


def splash(rng):
    """Drops and torn sheets of water, stretched by their flight."""
    v, u = np.mgrid[0:S, 0:S] / (S - 1) * 2 - 1
    height = np.zeros((S, S))
    for _ in range(rng.integers(50, 80)):
        a, d = rng.uniform(0, 6.3), .82 * rng.random() ** .7
        size = rng.uniform(.008, .040) * (1.2 - d)
        long_ = rng.uniform(1.2, 4.0)
        x, y = u - np.cos(a) * d, v - np.sin(a) * d
        along, across = x * np.cos(a) + y * np.sin(a), -x * np.sin(a) + y * np.cos(a)
        q = np.hypot(along / long_, across) / size
        height = np.maximum(height, np.sqrt(np.clip(1 - q * q, 0, 1)) * size)
    sheet = step(.55, 1.4, fbm(rng, 1.5, 3) + .9 - 2.2 * np.hypot(u, v)) * .035 * (1 + .5 * fbm(rng, 1.0, 8))
    height = np.maximum(height, sheet)
    mist = gaussian_filter((height > .002).astype(float), 9) * .30
    gy, gx = np.gradient(gaussian_filter(height, .7), 2 / S)
    n = np.stack((-gx * 1.4, gy * 1.4), -1)
    n /= np.sqrt(1 + (n ** 2).sum(-1, keepdims=True))
    solid = step(.0015, .006, height)
    return np.dstack((n * .5 + .5, solid, np.clip(solid * .85 + mist * (1 - solid), 0, 1) * step(1.0, .8, np.maximum(np.abs(u), np.abs(v)))))


for name, make, seed in (("dust", puff, 700), ("spray", splash, 800)):
    sheet = np.zeros((4 * S, 4 * S, 4))
    for i in range(16):
        sheet[i // 4 * S:(i // 4 + 1) * S, i % 4 * S:(i % 4 + 1) * S] = make(np.random.default_rng(seed + i))
    Image.fromarray((np.clip(sheet, 0, 1) * 255 + .5).astype(np.uint8), "RGBA").save(OUT / f"{name}.webp", quality=90, alpha_quality=92, method=6, exact=True)
    print(" ", name)
