#!/usr/bin/env python3
"""Makes the map of the United States (needs numpy and Pillow).

    python3 tools/build_us_map.py path/to/states-albers-10m.json

The input is part of the npm package "us-atlas" 3.0.1 (ISC licence, see assets/maps/LICENSE-us-atlas.txt), which holds
the state outlines published by the US Census Bureau, drawn in an equal-area projection. The outlines are thinned out
and stored in assets/maps/us_states.tres. The relief picture is painted here: its mountain ranges and landscapes lie at
their real longitudes and latitudes, but it is not made from survey data.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parent.parent / "assets" / "maps"
SIZE, SHARP = (975, 610), 2


# -------------------------------------------------------------- projection
def _raw(lon, lat):
    s0, s1 = math.sin(math.radians(29.5)), math.sin(math.radians(45.5))
    n = (s0 + s1) / 2
    c = 1 + s0 * (2 * n - s0)
    r = np.sqrt(c - 2 * n * np.sin(np.radians(lat))) / n
    a = np.radians(lon) * n
    return r * np.sin(a), math.sqrt(c) / n - r * np.cos(a)


def project(lon, lat):
    """Longitude and latitude to a place on the map. Keep it in step with StateShapes.project."""
    x, y = _raw(np.asarray(lon, float) + 96.0, np.asarray(lat, float))
    cx, cy = _raw(-0.6, 38.7)
    return 487.5 + 1300 * (x - cx), 305.0 - 1300 * (y - cy)


# ---------------------------------------------------------------- outlines
def thin(points, tolerance):
    """Douglas-Peucker."""
    if len(points) < 3:
        return points
    a, b = points[0], points[-1]
    d = b - a
    length = np.hypot(*d)
    away = np.abs(d[0] * (points[:, 1] - a[1]) - d[1] * (points[:, 0] - a[0])) / length if length else np.hypot(*(points - a).T)
    k = int(away.argmax())
    if away[k] <= tolerance:
        return np.array([a, b])
    return np.concatenate([thin(points[:k + 1], tolerance)[:-1], thin(points[k:], tolerance)])


def read_states(path, tolerance=0.35, smallest=2.0):
    data = json.load(open(path))
    scale, move = (np.array(data["transform"][k]) for k in ("scale", "translate")) if "transform" in data else (np.ones(2), np.zeros(2))
    # Neighbours share their border lines, so thin those out once: then the states still fit together.
    arcs = [thin(np.cumsum(np.array(a, float), 0) * scale + move if "transform" in data else np.array(a, float), tolerance) for a in data["arcs"]]
    states = []
    for shape in data["objects"]["states"]["geometries"]:
        parts = shape["arcs"] if shape["type"] == "MultiPolygon" else [shape["arcs"]]
        for part in parts:
            pieces = [arcs[i] if i >= 0 else arcs[~i][::-1] for i in part[0]]
            ring = np.concatenate([p[:-1] for p in pieces])
            x, y = ring.T
            area = abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1))) / 2
            if len(ring) >= 3 and area >= smallest:
                states.append((shape["properties"]["name"], ring))
    return states


# ------------------------------------------------------------------ relief
RANGES = [  # (height, half-width in map units, [(longitude, latitude), ...])
    (1.0, 11, [(-116.2, 48.9), (-114.6, 47.4), (-114.2, 45.8), (-113.2, 44.6)]), (0.9, 9, [(-113.4, 48.9), (-112.6, 47.3), (-111.2, 45.6), (-110.3, 44.6)]),
    (1.1, 7, [(-110.8, 44.1), (-110.7, 43.3)]), (1.1, 7, [(-109.9, 43.5), (-108.9, 42.5)]), (0.9, 7, [(-107.5, 45.0), (-107.0, 44.0)]),
    (1.1, 8, [(-106.2, 41.2), (-105.7, 40.2), (-105.3, 38.8)]), (1.2, 8, [(-106.6, 39.7), (-106.3, 38.4)]), (1.25, 10, [(-108.1, 37.9), (-107.4, 37.7), (-106.8, 37.3)]),
    (1.0, 6, [(-105.7, 38.3), (-105.4, 37.0), (-105.5, 35.8)]), (0.9, 8, [(-111.7, 42.2), (-111.6, 40.6), (-111.6, 39.2)]), (0.9, 6, [(-111.0, 40.7), (-109.4, 40.8)]),
    (0.8, 9, [(-115.2, 44.6), (-114.4, 43.7)]), (1.2, 9, [(-121.0, 40.0), (-119.6, 38.0), (-118.4, 36.6), (-118.3, 35.4)]),
    (1.1, 9, [(-121.2, 48.9), (-121.6, 46.6), (-121.8, 44.2), (-122.2, 42.2), (-121.8, 40.6)]), (0.8, 8, [(-123.9, 47.8), (-123.3, 47.7)]),
    (0.6, 6, [(-123.6, 46.0), (-123.8, 43.5), (-123.6, 41.6), (-122.9, 39.6)]), (0.5, 5, [(-121.9, 37.2), (-120.9, 35.8), (-119.8, 34.7)]),
    (0.8, 5, [(-118.6, 34.4), (-117.4, 34.3), (-116.5, 34.0)]), (0.7, 5, [(-116.8, 33.7), (-116.5, 32.8)]),
    (0.55, 4, [(-118.0, 38.6), (-117.6, 37.2)]), (0.55, 4, [(-117.2, 40.6), (-117.3, 38.8)]), (0.6, 4, [(-116.2, 40.2), (-116.6, 38.4)]), (0.6, 4, [(-115.4, 40.8), (-115.6, 38.6)]),
    (0.6, 4, [(-114.4, 40.6), (-114.3, 38.6)]), (0.5, 4, [(-113.3, 39.8), (-113.4, 38.2)]), (0.55, 4, [(-117.1, 36.6), (-116.2, 35.4)]),
    (0.7, 9, [(-112.6, 35.4), (-110.8, 34.2), (-108.8, 33.5)]), (0.5, 5, [(-110.4, 32.6), (-109.4, 31.6)]), (0.6, 5, [(-106.0, 33.6), (-105.6, 32.6), (-104.8, 31.8)]),
    (0.5, 6, [(-104.2, 30.8), (-103.4, 29.4)]), (0.6, 6, [(-103.9, 44.5), (-103.5, 43.6)]), (0.3, 12, [(-93.8, 36.0), (-91.2, 36.9)]), (0.35, 6, [(-95.2, 34.7), (-92.8, 34.7)]),
    (0.7, 10, [(-85.0, 34.6), (-83.4, 35.6), (-81.9, 36.4), (-80.2, 37.9)]), (0.6, 11, [(-80.2, 37.9), (-78.9, 39.4), (-77.6, 40.7), (-75.6, 41.8)]),
    (0.6, 8, [(-74.6, 44.3), (-73.8, 43.8)]), (0.5, 5, [(-72.9, 44.6), (-73.0, 42.9)]), (0.65, 6, [(-71.8, 44.0), (-70.9, 44.6), (-69.0, 45.8)]),
]
LANDS = [  # (longitude, latitude, colour): forest, prairie, desert ...
    (-123.3, 46.5, (92, 116, 78)), (-123.0, 41.5, (104, 124, 82)), (-119.5, 47.0, (176, 164, 116)), (-120.5, 37.0, (178, 162, 108)), (-117.5, 40.0, (190, 172, 130)),
    (-115.8, 34.0, (208, 172, 122)), (-112.0, 33.0, (208, 168, 118)), (-110.5, 36.8, (206, 150, 104)), (-113.5, 46.5, (122, 134, 96)), (-109.0, 46.5, (178, 168, 118)),
    (-110.3, 43.8, (130, 136, 98)), (-107.6, 42.5, (182, 168, 124)), (-106.5, 39.0, (126, 134, 98)), (-107.5, 37.7, (124, 130, 98)), (-106.0, 33.5, (200, 168, 122)),
    (-103.0, 31.0, (204, 172, 124)), (-101.5, 34.5, (202, 164, 112)), (-101.0, 39.0, (194, 180, 120)), (-100.5, 44.0, (184, 176, 120)), (-98.5, 47.5, (170, 172, 116)),
    (-98.0, 30.0, (172, 168, 112)), (-97.0, 35.5, (172, 168, 110)), (-94.0, 42.5, (156, 168, 104)), (-93.5, 47.0, (112, 136, 90)), (-92.5, 35.8, (120, 142, 92)),
    (-91.5, 31.5, (116, 140, 92)), (-88.0, 40.0, (152, 164, 102)), (-88.0, 45.5, (108, 134, 90)), (-86.0, 34.0, (122, 144, 94)), (-83.0, 38.5, (118, 142, 92)),
    (-82.0, 32.5, (122, 146, 96)), (-81.3, 28.0, (116, 146, 96)), (-80.9, 26.0, (98, 138, 102)), (-78.5, 36.5, (122, 144, 94)), (-76.5, 41.5, (112, 138, 90)), (-70.5, 44.5, (100, 128, 88)),
]


def noise(rng, h, w, cell):
    small = rng.random((h // cell + 3, w // cell + 3)).astype(np.float32)
    return np.asarray(Image.fromarray(small).resize(((w // cell + 3) * cell, (h // cell + 3) * cell), Image.BICUBIC))[:h, :w]


def paint(states):
    """The country as if seen from space, in dark and quiet colours, so that pins and borders stand out."""
    w, h = SIZE[0] * SHARP, SIZE[1] * SHARP
    rng = np.random.default_rng(76)
    y, x = np.mgrid[0:h, 0:w] / SHARP
    rough = sum(noise(rng, h, w, c) * g for c, g in ((44, .30), (22, .25), (11, .20), (6, .14), (3, .11)))
    ridges = 1 - np.abs(2 * sum(noise(rng, h, w, c) * g for c, g in ((22, .42), (11, .28), (6, .18), (3, .12))) - 1) * 1.7
    height, peaks = 4.2 * rough + 1.5 * np.clip(ridges, 0, 1), np.zeros((h, w))
    for up, wide, line in RANGES:
        px, py = project(*np.array(line).T)
        away = np.full((h, w), 1e9)
        for a in range(len(px) - 1):
            dx, dy = px[a + 1] - px[a], py[a + 1] - py[a]
            t = np.clip(((x - px[a]) * dx + (y - py[a]) * dy) / (dx * dx + dy * dy), 0, 1)
            away = np.minimum(away, np.hypot(x - px[a] - t * dx, y - py[a] - t * dy))
        away = away * (0.5 + 1.0 * rough) / (wide * 1.7)
        peaks = np.maximum(peaks, up * 17.0 * np.exp(-away ** 1.4) * np.clip(0.30 + ridges, 0, 1.4))
    height += peaks
    for axis in (0, 1):
        height = (np.roll(height, 1, axis) + 2 * height + np.roll(height, -1, axis)) / 4
    gy, gx = np.gradient(height)
    light = np.clip(1.0 - 0.17 * gx - 0.20 * gy, 0.35, 1.75)
    colour, total = np.zeros((h, w, 3)), np.zeros((h, w))
    shift = (rough - .5) * 60  # The landscapes run into each other along ragged lines.
    for lon, lat, c in LANDS:
        px, py = project(lon, lat)
        g = 1 / ((x + shift - px) ** 2 + (y - shift - py) ** 2 + 260) ** 2
        colour += g[..., None] * np.array(c)
        total += g
    colour /= total[..., None]
    colour[(y > 462) & (x < np.where(y > 535, 345, 280))] = (128, 142, 104)  # Alaska and Hawaii.
    grey = colour.mean(-1, keepdims=True)
    colour = (grey * .42 + colour * .58) * np.array((.56, .55, .53))
    colour *= 0.66 + 0.68 * rough[..., None]
    snow = np.clip((height - 15.0) / 7.0, 0, 1)[..., None]
    colour = (colour * (1 - 0.62 * snow) + np.array((190, 194, 198)) * 0.62 * snow) * light[..., None]
    land = Image.new("L", (w * 2, h * 2))
    draw = ImageDraw.Draw(land)
    for _, ring in states:
        draw.polygon([tuple(p) for p in ring * SHARP * 2], fill=255)
    land = land.resize((w, h), Image.LANCZOS)
    alpha = np.asarray(land, float) / 255
    # Light on the inner edge of the coast and a soft glow in the water around it.
    glow = np.asarray(land.filter(ImageFilter.GaussianBlur(16)), float) / 255
    colour *= 1 + .35 * np.clip(1 - glow, 0, 1)[..., None]
    out = np.concatenate([colour * alpha[..., None] + np.array((74, 92, 104)) * (1 - alpha[..., None]), (np.maximum(alpha, glow * 0.42) * 255)[..., None]], -1)
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA").save(OUT / "us_relief.png", optimize=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    states = read_states(sys.argv[1])
    names = sorted({n for n, _ in states})
    rings = ", ".join("PackedVector2Array(%s)" % ", ".join("%g" % round(v, 1) for p in ring for v in p) for _, ring in states)
    (OUT / "us_states.tres").write_text(
        '[gd_resource type="Resource" script_class="StateShapes" load_steps=2 format=3]\n\n'
        '[ext_resource type="Script" path="res://scripts/ui/state_shapes.gd" id="1"]\n\n[resource]\nscript = ExtResource("1")\n'
        "names = PackedStringArray(%s)\n" % ", ".join('"%s"' % n for n in names)
        + "ring_states = PackedInt32Array(%s)\n" % ", ".join(str(names.index(n)) for n, _ in states)
        + "rings = Array[PackedVector2Array]([%s])\n" % rings)
    paint(states)
    print(len(names), "states and districts,", len(states), "outlines,", sum(len(r) for _, r in states), "points")


if __name__ == "__main__":
    main()
