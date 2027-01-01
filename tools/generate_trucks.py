#!/usr/bin/env python3
"""Builds the trucks of the game as they are drawn: bodies, wheels and rear axles. The Classic and The Rancher are described here,
each later truck in a file of its own.

    python3 tools/generate_trucks.py [classic|rancher|homesteader|wheels ...]      (needs numpy, scipy, shapely, mapbox_earcut, bpy)

All are designs of our own; they show no maker's name, badge or shape. Their size, their wheelbase and the places of their
wheels are those of the collision shapes in scenes/vehicles, which are not touched here.

Model space: -Z is forward, y = 0 is the ground at rest, metres. The number of a surface is its place in SLOTS: the scenes give
each its material by that number. Append new slots; never change their order.
"""
import math
import sys

import numpy as np
from scipy.interpolate import PchipInterpolator
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from truck_kit import Model, V, X, Y, Z, bent, circle, fillet, lines, rounded, smooth, unit

SLOTS = ("paint", "stripe", "black", "chrome", "lamp", "amber", "plate", "glass", "seam", "bed", "tail", "reverse",
         "chassis", "interior", "seat", "reflector", "lens", "dial", "mirror")
WHEEL_SLOTS = ("tyre", "rim", "chrome", "hole", "tread")
GAP = .0065  # Between two panels.


def spline(xs, ys):
    f = PchipInterpolator(xs, ys, extrapolate=True)
    return lambda x: f(np.asarray(x, float))


def turn_x(a):
    c, s = math.cos(a), math.sin(a)
    return np.array(((1, 0, 0), (0, c, -s), (0, s, c)))


def turn_y(a):
    c, s = math.cos(a), math.sin(a)
    return np.array(((c, 0, s), (0, 1, 0), (-s, 0, c)))


def turn_z(a):
    c, s = math.cos(a), math.sin(a)
    return np.array(((c, -s, 0), (s, c, 0), (0, 0, 1)))


def round_ends(a, z0, r0, z1, r1):
    """Runs along the side of a body and round its corners. Returns z, and how far the skin has curved in."""
    a = np.asarray(a, float)
    z, inn = a.copy(), np.zeros_like(a)
    if r0:
        p = np.clip((z0 + r0 - a) / r0, 0, math.pi / 2)
        z = np.where(p > 0, z0 + r0 - r0 * np.sin(p), z)
        inn = np.where(p > 0, r0 * (1 - np.cos(p)), inn)
    if r1:
        p = np.clip((a - z1 + r1) / r1, 0, math.pi / 2)
        z = np.where(p > 0, z1 - r1 + r1 * np.sin(p), z)
        inn = np.where(p > 0, r1 * (1 - np.cos(p)), inn)
    return z, inn


def arch(hub_z, hub_y, r, extra=0.0, n=40, power=2 / 3, down=0.0):
    """The squared-off opening round a wheel, as (z, y), from back to front."""
    pts = []
    for t in np.linspace(-down, math.pi + down, n):
        c, s = math.cos(t), math.sin(t)
        pts.append((hub_z + math.copysign(abs(c) ** power, c) * (r + extra), hub_y + (max(s, 0) ** power if s >= 0 else s) * (r + extra)))
    return pts


def grown(outline, d):
    p = Polygon(outline).buffer(d, join_style="round", quad_segs=6)
    return list(p.exterior.coords[:-1])


def loop3(points, surface):
    """An outline laid on a surface, as places in space."""
    p = np.array(points, float)
    return np.stack(np.broadcast_arrays(*surface(p[:, 0], p[:, 1])), -1)


# --------------------------------------------------------------------------- parts that both trucks have
class Greenhouse:
    """The cab above the belt line: four slightly crowned faces with round posts between them."""

    def __init__(self, low, high, w, W, front, FRONT, back, BACK, post=.06, crown=.010):
        """Half the width, the front and the back edge, at the bottom (small letters) and at the top."""
        self.low, self.high = low, high
        q = post
        self.at = {
            "front": [(-w + q, low, front), (w - q, low, front), (W - q, high, FRONT), (-W + q, high, FRONT)],
            "back": [(w - q, low, back), (-w + q, low, back), (-W + q, high, BACK), (W - q, high, BACK)],
            "right": [(w, low, front + q), (w, low, back - q), (W, high, BACK - q), (W, high, FRONT + q)],
        }
        self.crown = crown
        self.faces = {}
        for name, c in self.at.items():
            c = [np.array(p, float) for p in c]
            u = unit(c[1] - c[0])
            n = unit(np.cross(u, c[3] - c[0]))
            v = np.cross(n, u)
            flat = [((p - c[0]) @ u, (p - c[0]) @ v) for p in c]
            out = V(0, 0, -1) if name == "front" else V(0, 0, 1) if name == "back" else V(1, 0, 0)
            n = n if n @ out > 0 else -n
            self.faces[name] = (c[0], u, v, n, flat)
        self.mid = V(0, (low + high) / 2, (front + back + FRONT + BACK) / 4)

    def outline(self, name):
        return self.faces[name][4]

    def inside(self, name, u0, u1, v0, v1):
        """Corners of a part of a face, as shares of its width and height."""
        a, b, c, d = (np.array(p) for p in self.faces[name][4])
        f = lambda u, v: tuple((a * (1 - u) + b * u) * (1 - v) + (d * (1 - u) + c * u) * v)
        return [f(u0, v0), f(u1, v0), f(u1, v1), f(u0, v1)]

    def surface(self, name, lift=0.0):
        o, u, v, n, flat = self.faces[name]
        wide, tall = flat[1][0], flat[2][1]

        def at(a, b):
            a, b = np.asarray(a, float), np.asarray(b, float)
            s, t = np.clip(a / wide * 2 - 1, -1, 1), np.clip(b / tall * 2 - 1, -1, 1)
            k = self.crown * (1 - s * s) * (1 - t * t * .6) + lift
            p = o + a[..., None] * u + b[..., None] * v + k[..., None] * n
            return p[..., 0], p[..., 1], p[..., 2]
        return at

    def way(self, name):
        return self.faces[name][3]

    def posts(self, m, mat="paint"):
        """Round corners between the faces, from the belt line to the roof."""
        a = self.at
        for (p0, p1), (q0, q1) in (((a["front"][1], a["front"][2]), (a["right"][0], a["right"][3])), ((a["right"][1], a["right"][2]), (a["back"][0], a["back"][3]))):
            rows = []
            for t in np.linspace(0, 1, 9):
                p, q = V(*p0) * (1 - t) + V(*p1) * t, V(*q0) * (1 - t) + V(*q1) * t
                corner = V(q[0], (p[1] + q[1]) / 2, p[2])  # Where the two faces would meet.
                s = np.linspace(0, 1, 8)[:, None]
                k = .9
                rows.append((p * (1 - s) ** 2 + 2 * k * corner * s * (1 - s) + q * s * s) / ((1 - s) ** 2 + 2 * k * s * (1 - s) + s * s))
            m.loft(mat, rows, lambda c: c - self.mid * (1, 0, 1) - (0, c[1], 0), mirror=True, crease=60)


def seal(m, path, normal, wide=.011, high=.007, mat="seam", mirror=False, closed=True):
    """A rubber strip round a window."""
    prof = [(math.cos(t) * wide, math.sin(t) * high) for t in np.linspace(-.35, math.pi + .35, 8)]
    m.sweep(mat, path, prof, normal, closed=closed, mirror=mirror, crease=60)


def window(m, g, face, hole, surface_lift=0.0, trim=None, mirror=False, wide=.012, glass_in=.007, split=None):
    """Seal and pane for a hole in a face of the greenhouse."""
    s = g.surface(face, surface_lift)
    n = g.way(face)
    seal(m, loop3(hole, s) - n * .001, n, wide, .0075, mirror=mirror)
    if trim:
        ring = loop3(grown(hole, .013), s) + n * .001
        m.sweep(trim, ring, circle(.0045, 8), n, closed=True, mirror=mirror, crease=60)
    pane = grown(hole, -.002)
    m.panel("glass", pane, g.surface(face, surface_lift - glass_in), n, r=0, depth=0, grid=.12, mirror=mirror)


def steering_wheel(m, at, tilt, r=.19):
    """Rim, three spokes, and the column down to the dashboard. `tilt` = how far the column lies back."""
    at = V(*at)
    axis = V(0, math.sin(tilt), math.cos(tilt))
    u, w = X, np.cross(axis, X)
    ring = [at + (u * math.cos(t) + w * math.sin(t)) * r for t in np.arange(40) / 40 * 2 * math.pi]
    m.sweep("interior", ring, circle(.0135, 8), axis, closed=True, crease=70)
    m.turned("interior", [(-.02, .030), (.0, .046), (.018, .048), (.026, .038), (.028, 0)], at - axis * .035, axis, 20)
    for a in (math.pi * 1.03, -math.pi * .03, -math.pi / 2):
        tip = at + (u * math.cos(a) + w * math.sin(a)) * r
        hub = at - axis * .02 + (u * math.cos(a) + w * math.sin(a)) * .03
        m.sweep("chrome", [hub, (hub + tip) / 2 - axis * .006, tip], rounded(.013, .0025, .002, 3), axis, crease=60)
    m.tube("interior", [at - axis * .03, at - axis * .30], .030, 12)
    for s in (-1, 1):
        m.tube("interior", [at - axis * .10, at - axis * .085 + X * s * .13 + w * .02], .006, 8)


def seat(m, x, y, z, wide=.25, back=.56, head=True, lean=.20):
    """A bucket seat: cushion, backrest with side pieces, headrest on two posts."""
    m.cushion("seat", (x - wide * .72, y, z - .27), (x + wide * .72, y + .13, z + .22), .022, .045, turn_x(.10))
    for s in (-1, 1):
        m.cushion("seat", (x + s * wide * .70, y + .01, z - .26), (x + s * wide, y + .165, z + .20), .010, .035, turn_x(.10))
    about = V(x, y + .10, z + .22)
    t = turn_x(lean)
    m.cushion("seat", (x - wide * .68, y + .10, z + .17), (x + wide * .68, y + .10 + back, z + .29), .024, .045, t, about)
    for s in (-1, 1):
        m.cushion("seat", (x + s * wide * .66, y + .12, z + .13), (x + s * wide * .96, y + .02 + back, z + .28), .012, .035, t, about)
    if head:
        m.cushion("seat", (x - .125, y + back + .16, z + .18), (x + .125, y + back + .33, z + .27), .012, .035, t, about)
        for s in (-.06, .06):
            m.block("chrome", (x + s - .006, y + back + .06, z + .222), (x + s + .006, y + back + .20, z + .234), .004, 2, t, about)
    m.block("interior", (x - wide * .8, y - .10, z - .22), (x + wide * .8, y + .01, z + .20), .01)


def cabin(m, w, floor, belt, front, back, driver, wheel_at, tilt, seat_y, seat_z, top, dash=(-.62, -.98), glove=True):
    """Everything inside the cab that can be seen through the windows."""
    f, b = front, back
    m.block("interior", (-w, floor - .03, f + .02), (w, floor, b - .02), .01)
    m.block("interior", (-w + .03, floor, b - .06), (w - .03, belt + .035, b - .015), .012)
    m.block("interior", (-w, floor, f - .02), (w, belt - .02, f + .02), .01)
    for s in (1, -1):  # Door cards, with an armrest, a crank and a pull.
        m.block("interior", (s * (w - .004), floor + .05, f + .12), (s * (w + .022), belt - .005, b - .16), .008)
        m.block("seat", (s * (w - .055), belt - .25, f + .42), (s * (w + .0), belt - .20, b - .30), .018)
        m.turned("chrome", [(0, .018), (.008, .018), (.010, 0)], (s * (w - .006), belt - .17, f + .40), (-s, 0, 0), 14)
        m.tube("chrome", [(s * (w - .016), belt - .17, f + .40), (s * (w - .022), belt - .24, f + .45)], .006, 8)
        m.turned("interior", [(0, .014), (.02, .013), (.022, 0)], (s * (w - .020), belt - .24, f + .45), (-s, 0, 0), 12)
        m.tube("chrome", [(s * (w - .004), belt - .12, f + .52), (s * (w - .034), belt - .12, f + .55), (s * (w - .034), belt - .12, f + .68), (s * (w - .004), belt - .12, f + .71)], .007, 8, .02)
    z1, z0 = dash
    prof = fillet([(z0, belt - .30), (z1 + .05, belt - .30), (z1 - .005, belt - .16), (z1 + .012, belt + .0), (z1 - .045, belt + .052), (z0, belt + .035)], (.0, .02, .02, .035, .04, 0))
    rows = [[(x, y, z) for z, y in prof] for x in np.linspace(-w, w, 13)]
    m.loft("interior", rows, lambda c: V(0, c[1] - (belt - .12), c[2] - (z0 + z1) / 2 + .02), closed=False)
    # The driver's hood with two round dials and four small ones.
    x = driver
    m.block("interior", (x - .19, belt - .10, z1 - .06), (x + .19, belt + .078, z1 + .018), .022, 3)
    face = z1 + .0195
    for dx, dy, r in ((-.082, -.012, .056), (.052, -.012, .056), (.140, .028, .025), (.140, -.044, .025)):
        c = V(x + dx, belt + dy, face)
        m.turned("chrome", [(0, r + .004), (.005, r + .003), (.006, r), (.001, r - .002)], c, Z, 28)
        m.turned("dial", [(.0015, r - .001), (.0015, 0)], c, Z, 28)
        for a in np.linspace(-2.2, 2.2, 9 if r > .04 else 5):
            p = c + V(math.sin(a) * r * .80, math.cos(a) * r * .80, .0022)
            m.block("lamp", p - V(.0016, r * .09, .0004), p + V(.0016, r * .09, .0004), 0, turn=turn_z(-a))
        m.block("amber", c + V(-.0014, -r * .1, .003), c + V(.0014, r * .74, .0042), 0, turn=turn_z(1.1 if r > .04 else .3), about=c)
    steering_wheel(m, wheel_at, tilt)
    # Middle of the dashboard: radio, vents, knobs.
    m.block("seam", (-.10, belt - .115, z1 + .006), (.10, belt - .045, z1 + .016), .004)
    m.block("dial", (-.055, belt - .095, z1 + .0155), (.055, belt - .066, z1 + .0175), .001, 1)
    for x in (-.078, .078):
        m.turned("chrome", [(0, .011), (.014, .009), (.015, 0)], (x, belt - .080, z1 + .016), Z, 12)
    for x in (-.15, .15):
        m.block("seam", (x - .038, belt - .012, z1 + .004), (x + .038, belt + .030, z1 + .0145), .004)
        for k in range(4):
            m.block("interior", (x - .034, belt - .006 + k * .010, z1 + .012), (x + .034, belt - .003 + k * .010, z1 + .018), .001, 1)
    if glove:
        q = -driver
        m.block("interior", (q - .17, belt - .19, z1 - .01), (q + .17, belt - .07, z1 + .012), .012)
        m.turned("chrome", [(0, .012), (.006, .011), (.007, 0)], (q, belt - .095, z1 + .012), Z, 12)
    # Levers, hand brake, pedals.
    for p, tip, knob in (((.02, floor, z1 + .22), (.05, belt - .17, z1 + .33), .024), ((.10, floor, z1 + .34), (.13, belt - .27, z1 + .42), .018)):
        m.turned("interior", [(0, .055), (.035, .035), (.07, .016), (.075, 0)], p, Y, 14)
        m.tube("chrome", [p, tip], .0075, 8)
        m.turned("interior", [(-knob, 0), (-knob * .7, knob * .7), (0, knob), (knob * .7, knob * .7), (knob, 0)][::-1], tip, Y, 14)
    for k, dx in enumerate((-.10, 0, .11)):
        m.block("seam", (driver + dx - .032, floor + .08, z0 + .18), (driver + dx + .032, floor + .15, z0 + .195), .006, turn=turn_x(-.5))
    for x in (driver, -driver):
        seat(m, x, seat_y, seat_z)
        s = math.copysign(1, x)  # Belts hang from the posts behind the doors.
        m.sweep("seam", [(s * (w - .13), top - .20, b - .13), (s * (w - .09), seat_y + .32, b - .12), (s * (w - .06), seat_y + .02, seat_z + .16)], rounded(.022, .0015, .001, 2), (s, 0, 0), crease=60)
    # The mirror, the lining under the roof, two visors.
    m.block("interior", (-.13, top - .115, f + .42), (.13, top - .055, f + .445), .012, 3, turn_x(.18))
    m.block("mirror", (-.122, top - .108, f + .443), (.122, top - .062, f + .4475), .008, 2, turn_x(.18), V(0, top - .085, f + .4325))
    m.tube("interior", [(0, top - .03, f + .38), (0, top - .085, f + .43)], .007, 8)


def wiper(m, pivot, tip, blade_a, blade_b, normal):
    n = unit(normal)
    p, t, a, b = (V(*q) for q in (pivot, tip, blade_a, blade_b))
    m.turned("black", [(0, .016), (.016, .013), (.020, .006), (.020, 0)], p - n * .008, n, 14)
    m.sweep("black", [p + n * .008, (p * .7 + t * .3) + n * .022, t + n * .016], rounded(.0065, .003, .002, 3), n, crease=60)
    m.sweep("black", [a + n * .010, t + n * .017, b + n * .010], rounded(.004, .004, .002, 3), n, crease=60)
    m.sweep("seam", [a + n * .003, b + n * .003], rounded(.003, .007, .002, 3), n, crease=60)


def door_mirror(m, foot, arm, centre, w=.085, h=.115, deep=.09, mat="black"):
    """A mirror on a bent arm, on both sides."""
    c = V(*centre)
    m.block(mat, V(*foot) - (.012, .030, .040), V(*foot) + (.008, .030, .040), .008, 3, mirror=True)
    m.tube(mat, [foot, arm, c - V(0, h * .5, 0) + V(0, .01, 0)], .0115, 10, .05, mirror=True)
    rows = []
    for d, k, r in ((-deep, .58, .03), (-deep * .92, .74, .035), (-deep * .70, .90, .04), (-deep * .35, .985, .04), (0, 1.0, .036), (.006, .985, .034), (.007, .94, .032), (.0, .915, .03)):
        rows.append([c + V(x, y, d) for x, y in rounded(w * k, h * k, r * k, 5)])
    m.loft(mat, rows, lambda p: p - c - V(0, 0, -.03), closed=True, mirror=True, crease=45)
    m.panel(mat, rounded(w * .58, h * .58, .017), lambda u, v: (c[0] + u, c[1] + v, c[2] - deep + 0 * u), (0, 0, -1), r=0, depth=0, grid=.2, mirror=True)
    m.panel("mirror", rounded(w * .925, h * .925, .028), lambda u, v: (c[0] + u, c[1] + v, c[2] + .0015 - .003 * (u * u + v * v) / .01), (0, 0, 1), r=0, depth=0, grid=.05, mirror=True)


def round_lamp(m, c, r, way=(0, 0, -1), shell="black", ring="chrome", mirror=True, guard=False):
    """A driving lamp: shell, chrome ring, reflector, bulb and glass."""
    c, n = V(*c), unit(way)
    m.turned(shell, [(-r * 1.05, 0), (-r * 1.0, r * .35), (-r * .75, r * .72), (-r * .35, r * .95), (0, r)][::-1], c, n, 36, mirror)
    m.turned(ring, [(-.012, r * 1.02), (.002, r * 1.055), (.010, r * 1.03), (.013, r * .97), (.008, r * .93), (.0, r * .925)], c, n, 40, mirror)
    m.turned("reflector", [(.002, r * .93), (-r * .22, r * .74), (-r * .42, r * .46), (-r * .52, r * .16), (-r * .52, 0)], c, n, 36, mirror)
    m.turned("lamp", [(-r * .50, r * .13), (-r * .16, r * .13), (-r * .08, r * .08), (-r * .06, 0)], c, n, 14, mirror)
    m.turned("lens", [(.004, r * .93), (.012, r * .72), (.018, r * .40), (.020, 0)], c, n, 32, mirror)


def square_lamp(m, x, y, z, w, h, r=.018, deep=.075, mat="lamp", mirror=True, bezel="chrome"):
    """A rectangular headlamp let into the front, which looks towards -Z."""
    out = rounded(w, h, r, 6, (x, y))
    ring = [V(a, b, z) for a, b in out]
    m.sweep(bezel, ring, [(-.0075, -.004), (.008, -.004), (.006, .004), (.0, .0065), (-.0055, .004)], (0, 0, -1), closed=True, mirror=mirror, crease=50)

    def bowl(u, v):
        q = np.maximum(np.abs((u - x) / w), np.abs((v - y) / h)) ** 2 * .45 + (((u - x) / w) ** 2 + ((v - y) / h) ** 2) / 2 * .55
        return u, v, z + .004 + deep * (1 - np.clip(q, 0, 1)) ** .8
    m.panel("reflector", grown(out, -.002), bowl, (0, 0, -1), r=0, depth=0, grid=.022, mirror=mirror, crease=70)
    m.turned(mat, [(0, .017), (.030, .016), (.040, .010), (.042, 0)], (x, y, z + .004 + deep * .96), (0, 0, -1), 16, mirror)
    m.turned("chrome", [(0, .024), (.004, .022), (.006, .016)], (x, y, z + .004 + deep * .96), (0, 0, -1), 16, mirror)
    m.panel("lens", grown(out, -.003), lambda u, v: (u, v, z - .002 - .010 * (1 - ((u - x) / w) ** 2) * (1 - ((v - y) / h) ** 2)), (0, 0, -1), r=.004, depth=.006, grid=.03, mirror=mirror, crease=70)


def lens_block(m, mat, u0, u1, v0, v1, place, out, high=.016, ribs=0, r=.010, mirror=True):
    """A coloured lens with ribs, on a flat place. `place(u, v, w)` = a point, `w` metres in front of it."""
    outline = rounded((u1 - u0) / 2, (v1 - v0) / 2, r, 5, ((u0 + u1) / 2, (v0 + v1) / 2))

    def at(a, b):
        w = high - .0 * a
        if ribs:
            w = w + .0016 * np.cos((b - v0) / (v1 - v0) * ribs * 2 * math.pi)
        return place(a, b, w)
    m.panel(mat, outline, at, out, r=.005, depth=high, grid=((u1 - u0) / 2, (v1 - v0) / max(ribs * 5, 6)), mirror=mirror, crease=60)


def frame(m, x, y0, y1, z0, z1, crosses, w=.055, kick=()):
    """A ladder frame: two box rails, which may climb over the axles, and cross pieces."""
    ys = [(y0 + y1) / 2 + dict(kick).get(z, 0) for z in (z0, *[k[0] for k in kick], z1)]
    path = [(x, y, z) for y, z in zip(ys, (z0, *[k[0] for k in kick], z1))]
    m.sweep("chassis", bent(path, .16), rounded(w / 2, (y1 - y0) / 2, .008, 3), Y, mirror=True, crease=45)
    for z, y in crosses:
        m.block("chassis", (-x, y - .035, z - .04), (x, y + .035, z + .04), .008)


def leaf_spring(m, x, y, z, half, hub_y, leaves=5):
    """A pack of leaf springs along the frame, with its shackles."""
    for k in range(leaves):
        L = half * (1 - .15 * k)
        q = np.linspace(-1, 1, 13)
        m.sweep("chassis", [(x, y - (1 - (a * L / half) ** 2) * (y - hub_y) * .8 - .011 * k, z + a * L) for a in q], rounded(.030, .0048, .002, 2), Y, mirror=True, crease=45)
    for s in (-1, 1):
        m.turned("chassis", [(-.040, 0), (-.040, .022), (.040, .022), (.040, 0)][::-1], (x, y, z + s * half), X, 14, mirror=True)
    for dz in (-.05, .05):
        m.tube("chassis", [(x - .036, hub_y + .10, z + dz), (x - .036, hub_y - .02, z + dz), (x + .036, hub_y - .02, z + dz), (x + .036, hub_y + .10, z + dz)], .007, 8, .02, mirror=True)


def damper(m, a, b, r=.026, coil=False):
    a, b = V(*a), V(*b)
    n = unit(b - a)
    L = np.linalg.norm(b - a)
    m.tube("chassis", [a, a + n * L * .55], r, 14, mirror=True)
    m.tube("chrome", [a + n * L * .5, b], r * .42, 10, mirror=True)
    m.tube("chassis", [a + n * L * .62, a + n * L * .95], r * 1.15, 14, mirror=True)
    if coil:
        u = unit(np.cross(n, Z))
        w = np.cross(n, u)
        q = np.linspace(0, 1, 110)
        path = [a + n * L * (.12 + .74 * t) + (u * math.cos(t * 44) + w * math.sin(t * 44)) * r * 2.15 for t in q]
        m.sweep("chassis", path, circle(.0085, 6), n, mirror=True, crease=80)


def plate(m, at, out, w=.155, h=.052):
    """A number plate without a number."""
    c, s = V(*at), 1 if out[2] > 0 else -1
    m.panel("plate", rounded(w, h, .008), lambda u, v: (c[0] + u, c[1] + v, c[2] + s * (.006 + .0018 * smooth(.0, .006, np.minimum(w - .008 - np.abs(u), h - .008 - np.abs(v))) * -1 + 0 * u)), (0, 0, s), r=.002, depth=.006, grid=.006 if False else .02)
    for x in (-w * .72, w * .72):
        m.bolt((x, at[1] + h * .62, at[2] + s * .006), (0, 0, s), .005)


def flare(m, hub_z, hub_y, r, x_in, x_out, wide=.075, mat="black", down=.12, bolts=9, x_back=None):
    """A moulded flare round a wheel opening: a thick lip and a flange that lies on the body, held by screws."""
    prof = [(x_in, .0), (x_out - .012, -.004), (x_out, .008), (x_out - .003, .028), (x_out - .018, wide * .72), (x_in + .012, wide), (x_in - .02, wide * 1.02)]
    prof = [prof[0]] + bent([(a, b, 0) for a, b in prof[1:-1]], .012, 4) + [prof[-1]]
    prof = [(q[0], q[1]) for q in prof]
    rows = [[(x, y, z) for z, y in arch(hub_z, hub_y, r, e, 56, down=down)] for x, e in prof]
    mid = V(0, hub_y, hub_z)
    m.loft(mat, rows[:3], lambda c: (mid - c) * (0, 1, 1), mirror=True, crease=50)
    m.loft(mat, rows[2:], lambda c: V(1.6, 0, 0) + unit((c - mid) * (0, 1, 1)), mirror=True, crease=50)
    for i in (0, -1):
        loop = [q[i] for q in rows]
        m.add(mat, loop, [tuple(range(len(loop)))] if i else [tuple(range(len(loop)))[::-1]], mirror=True)
    for z, y in arch(hub_z, hub_y, r, wide * .80, bolts + 2, down=down)[1:-1]:
        m.turned("chrome", [(0, .0085), (.003, .0075), (.0045, 0)], (x_out - .0225, y, z), X, 12, mirror=True)


def well(m, hub_z, hub_y, r, x0, x1, down=.1):
    """The dark space above a wheel."""
    a = arch(hub_z, hub_y, r, .004, 40, down=down)
    mid = V(0, hub_y, hub_z)
    m.loft("chassis", [[(x, y, z) for z, y in a] for x in np.linspace(x0, x1, 4)], lambda c: (mid - c) * (0, 1, 1), mirror=True, crease=50)
    pts = [(x0, y, z) for z, y in a]
    m.add("chassis", pts, [tuple(range(len(pts)))], mirror=True) if np.cross(V(*pts[1]) - pts[0], V(*pts[2]) - pts[0])[0] > 0 else m.add("chassis", pts, [tuple(range(len(pts)))[::-1]], mirror=True)


def tyre_lying(m, c, r, w, rim, tread=22):
    """A spare wheel on its side."""
    c = V(*c)
    m.turned("seam", [(-w * .8, rim), (-w, rim * 1.2), (-w * .98, r * .86), (-w * .8, r * .965), (-w * .6, r), (w * .6, r), (w * .8, r * .965), (w * .98, r * .86), (w, rim * 1.2), (w * .8, rim)][::-1], c, Y, 48)
    for i in range(tread):
        for lane, off in ((-.55, 0), (0, .5), (.55, 0)):
            a = (i + off) / tread * 2 * math.pi
            q = c + V(math.cos(a) * (r + .003), w * lane, math.sin(a) * (r + .003))
            m.block("seam", q - (.008, w * .22, r * .085), q + (.008, w * .22, r * .085), .003, 1, turn_y(-a))
    m.turned("chrome", [(-w * .5, 0), (-w * .5, rim * .35), (w * .15, rim * .42), (w * .25, rim * .62), (-w * .2, rim * .84), (w * .55, rim * .93), (w * .82, rim), (w * .82, rim * 1.04)][::-1], c, Y, 40)
    m.turned("chrome", [(w * .15, rim * .24), (w * .75, rim * .20), (w * .80, 0)], c, Y, 8, crease=25)


def wheels_around(hubs, r, w=.13):
    """Rough wheels, only there to throw shade on the body."""
    out = []
    for x, y, z in hubs:
        k = 14
        t = np.arange(k) / k * 2 * math.pi
        v = np.concatenate([np.stack((np.full(k, x + d), y + np.sin(t) * r * .97, z + np.cos(t) * r * .97), -1) for d in (-w, w)])
        out.append((v, [(i, (i + 1) % k, (i + 1) % k + k, i + k) for i in range(k)] + [tuple(range(k)), tuple(range(k, 2 * k))]))
    return out


# --------------------------------------------------------------------------- The Classic
def classic():
    """Tall, square-shouldered pickup: black front, square lamps, squared arches with flares, roll bar and a chrome grille."""
    m = Model(SLOTS)
    nose, tail, hub, r, zf, zr = -2.55, 2.55, .42, .60, -1.66, 1.62
    top = spline([nose, -2.38, -1.7, -1.0, .62, tail], [1.215, 1.255, 1.292, 1.312, 1.33, 1.33])
    wide = spline([.40, .52, .66, .80, .95, 1.10, 1.122, 1.142, 1.160, 1.20, 1.30], [.930, .957, .975, .984, .987, .986, .983, .968, .962, .960, .952])
    ROLL, R = 1.298, .032

    def profile(v):
        """Across the skin: up the side, over the shoulder, and on towards the middle."""
        v = np.asarray(v, float)
        p = np.clip((v - ROLL) / R, 0, math.pi / 2)
        flat = np.maximum(v - ROLL - R * math.pi / 2, 0)
        return wide(np.minimum(v, ROLL)) - R * (1 - np.cos(p)) - flat, np.minimum(v, ROLL) + R * np.sin(p) + flat * .04

    def side(z0, r0, z1, r1, lift=0.0):
        def at(a, v):
            z, inn = round_ends(a, z0, r0, z1, r1)
            x, y = profile(v)
            k = (top(z) - 1.165) / (1.33 - 1.165)
            y = np.where(y > 1.165, 1.165 + (y - 1.165) * k, y)
            return x - inn - np.maximum(0, -2.25 - z) * .13 + lift, y, z
        return at
    front_side, bed_side, cab_side = side(nose, .06, 9, 0), side(-9, 0, tail, .045), side(-9, 0, .605, .05)
    af, ar = Polygon(arch(zf, hub, r, 0, 60) + [(zf - r, -.2), (zf + r, -.2)]), Polygon(arch(zr, hub, r, 0, 60) + [(zr - r, -.2), (zr + r, -.2)])
    OVER = ROLL + R * math.pi / 2 + .046  # Where the skin ends on top.

    def cut(shape, *others):
        q = Polygon(shape) if not isinstance(shape, Polygon) else shape
        for o in others:
            q = q.difference(o)
        return list(max(q.geoms, key=lambda g: g.area).exterior.coords[:-1]) if q.geom_type != "Polygon" else list(q.exterior.coords[:-1])
    a0 = nose - .06 * (math.pi / 2 - 1)
    door0, door1 = -.982, .432
    # Fender, door, sill, corner of the cab, side of the bed.
    m.panel("paint", cut([(a0 + .004, .62), (-2.32, .50), (door0 - GAP, .50), (door0 - GAP, OVER), (a0 + .004, OVER)], af), front_side, X, mirror=True, grid=.065)
    door = fillet([(door0, .560), (door1, .560), (door1, 1.3155), (door0, 1.3155)], (.03, .045, .004, .004))
    handle = rounded(.095, .030, .014, 5, (.27, 1.075))
    m.panel("paint", door, front_side, X, holes=[handle], mirror=True, grid=.065)
    m.panel("paint", [(door0, .470), (door1 + .03, .470), (door1 + .03, .553), (door0, .553)], front_side, X, mirror=True, grid=.08)
    m.panel("paint", [(door1 + GAP, .50), (.62, .50), (.62, 1.345), (door1 + GAP, 1.345)], cab_side, X, mirror=True, grid=.05)
    bed0 = .640
    filler = circle(.075, 28, (.86, 1.215))
    a1 = tail + .045 * (math.pi / 2 - 1)
    m.panel("paint", cut([(bed0, .50), (2.32, .50), (a1 - .004, .60), (a1 - .004, OVER), (bed0, OVER)], ar), bed_side, X, holes=[], mirror=True, grid=.065)
    m.sweep("seam", loop3(filler, side(-9, 0, 9, 0, .0004)), [(-.0016, 0), (.0016, 0), (0, .0008)], X, closed=True)
    m.turned("paint", [(0, .020), (.004, .019), (.006, 0)], (float(wide(1.215)) + .0002, 1.215, .925), X, 16)
    # A dark skin behind it all, so that the gaps are dark and nothing shows through.
    m.panel("seam", cut([(nose + .10, .52), (.60, .52), (.60, 1.29), (nose + .10, 1.20)], af.buffer(.02)), side(nose, .06, 9, 0, -.020), X, r=0, depth=0, mirror=True, grid=.15)
    m.panel("seam", cut([(.66, .52), (tail - .06, .62), (tail - .06, 1.29), (.66, 1.29)], ar.buffer(.02)), side(-9, 0, 9, 0, -.020), X, r=0, depth=0, mirror=True, grid=.15)
    m.block("seam", (-.915, .50, .585), (.915, 1.285, .66), .01)
    # Door handles: a chrome paddle in a black cup, and the lock below it.
    x = float(wide(1.075))
    m.panel("black", grown(handle, -.002), lambda u, v: (x - .003 - .018 * smooth(0, .018, .030 - np.abs(v - 1.075)) * smooth(0, .02, .095 - np.abs(u - .27)), v, u), X, r=0, depth=0, grid=.012, mirror=True, crease=60)
    m.sweep("black", loop3(handle, side(-9, 0, 9, 0, .0005)), circle(.0035, 6), X, closed=True, mirror=True, crease=70)
    m.block("chrome", (x - .010, 1.064, .195), (x + .006, 1.090, .345), .007, 3, mirror=True)
    m.turned("chrome", [(0, .011), (.003, .010), (.004, 0)], (x, 1.020, .33), X, 16, mirror=True)
    # Stripes: a long one on the door that breaks up into three slashes.
    sticker = side(-9, 0, 9, 0, .0006)
    for q in ([(-.955, .928), (.300, .928), (.345, 1.022), (-.955, 1.022)],):
        m.panel("stripe", cut(q, Polygon(handle).buffer(.004)), sticker, X, r=0, depth=0, mirror=True, grid=.10)
    m.panel("stripe", [(-.955, .902), (.288, .902), (.294, .915), (-.955, .915)], sticker, X, r=0, depth=0, mirror=True, grid=.15)
    for k in range(3):
        z = .455 + k * .15 if k == 0 else .68 + (k - 1) * .15
        m.panel("stripe", [(z, .928), (z + .085, .928), (z + .130, 1.022), (z + .045, 1.022)], sticker, X, r=0, depth=0, mirror=True, grid=.10)

    # ---- hood
    lift = lambda x, z: .044 * smooth(.545, .425, np.abs(x)) * smooth(-2.34, -2.16, z) * smooth(-1.04, -1.14, z)
    hood_y = lambda x, z: top(z) + .014 * (1 - (x / .92) ** 2) + lift(x, z) + .0012
    edge = lambda z: float(profile(OVER)[0] - np.maximum(0, -2.25 - z) * .13) - GAP
    zs = np.linspace(nose + .012, -1.075, 14)
    hood = [(edge(z), z) for z in zs] + [(-edge(z), z) for z in zs[::-1]]
    slots = [rounded(.10, .016, .012, 4, (s * .24, z)) for s in (1, -1) for z in (-1.93, -1.81, -1.69)]
    m.panel("paint", hood, lambda u, v: (u, hood_y(u, v), v), Y, holes=slots, r=.007, depth=.03, grid=.055)
    for s in (1, -1):
        for z in (-1.93, -1.81, -1.69):
            y = float(hood_y(s * .24, z))
            m.block("seam", (s * .24 - .105, y - .035, z - .02), (s * .24 + .105, y - .028, z + .02), .002, 1)
            for dz in (-.008, .006):
                m.block("black", (s * .24 - .098, y - .020, z + dz - .002), (s * .24 + .098, y - .001, z + dz + .002), .001, 1, turn_x(-.6))
    m.panel("seam", [(.93, nose + .05), (.93, -1.02), (-.93, -1.02), (-.93, nose + .05)], lambda u, v: (u, top(v) - .022, v), Y, r=0, depth=0, grid=.2)
    # Cowl with its air intake, washer nozzles, aerial.
    m.panel("paint", [(-.90, -1.066), (.90, -1.066), (.90, -.985), (-.90, -.985)], lambda u, v: (u, top(v) + .014 * (1 - (u / .92) ** 2) + .001, v), Y, holes=[rounded(.30, .018, .012, 4, (s * .42, -1.028)) for s in (1, -1)], r=.005, depth=.02, grid=.06)
    for s in (1, -1):
        m.block("seam", (s * .42 - .30, 1.290, -1.048), (s * .42 + .30, 1.296, -1.008), .001, 1)
        for x in np.arange(-.27, .28, .03):
            m.block("black", (s * .42 + x - .003, 1.296, -1.046), (s * .42 + x + .003, 1.3215, -1.010), .001, 1)
        m.turned("black", [(0, .009), (.006, .008), (.010, .004), (.010, 0)], (s * .32, float(hood_y(.32, -1.13)), -1.13), Y, 12)
    m.turned("chrome", [(0, .016), (.012, .013), (.020, .006), (.020, 0)], (.868, float(top(-1.2)) + .002, -1.2), Y, 14)
    m.tube("chrome", [(.868, 1.31, -1.2), (.885, 2.05, -1.10)], .0028, 6)

    # ---- the black front
    front = lambda d=0.0: (lambda u, v: (u, v, nose - .050 + .030 * (np.asarray(u) / .92) ** 2 + .012 * smooth(1.10, 1.175, v) - d))
    grille = rounded(.505, .130, .022, 6, (0, .990))
    lamps = [rounded(.142, .118, .022, 6, (s * .700, .990)) for s in (1, -1)]
    marks = [rounded(.026, .112, .010, 5, (s * .888, .990)) for s in (1, -1)]
    m.panel("black", rounded(.930, .180, .030, 6, (0, .985)), front(), -Z, holes=[grille, *lamps, *marks], r=.009, depth=.075, grid=.05)
    m.panel("paint", [(-.905, 1.168), (.905, 1.168), (.905, 1.212), (-.905, 1.212)], lambda u, v: (u, v, nose + .004 + .022 * (u / .92) ** 2 + .015 * smooth(1.19, 1.212, v)), -Z, r=.004, depth=.02, grid=.08)
    m.panel("paint", fillet([(-.80, .620), (.80, .620), (.925, .672), (.925, .806), (-.925, .806), (-.925, .672)], .02), lambda u, v: (u, v, nose + .002 + .035 * (u / .92) ** 2 - .018 * np.sin((v - .62) / .19 * math.pi)), -Z,
            holes=[rounded(.15, .016, .012, 4, (s * .36, .700)) for s in (1, -1)], r=.006, depth=.03, grid=.05)
    m.block("seam", (-.86, .64, nose + .055), (.86, 1.16, nose + .065), .002, 1)
    zg = nose - .055
    m.sweep("chrome", [V(a, b, zg) for a, b in grown(grille, -.006)], [(-.010, -.006), (.012, -.006), (.010, .008), (.003, .013), (-.007, .009)], -Z, closed=True, crease=50)
    for i in range(13):
        x = -.432 + .072 * i
        m.block("chrome", (x - .0075, .868, zg - .010), (x + .0075, 1.112, zg + .012), .0045, 3)
    for y in (.930, .990, 1.050):
        m.block("chrome", (-.497, y - .0055, zg - .003), (.497, y + .0055, zg + .010), .003, 2)
    m.block("seam", (-.50, .862, zg + .045), (.50, 1.118, zg + .05), .001, 1)
    for y in np.arange(.872, 1.112, .0145):  # The radiator behind it.
        m.block("chassis", (-.49, y, zg + .034), (.49, y + .003, zg + .046), 0)
    for s in (.700,):
        zl = nose - .050 + .030 * (s / .92) ** 2
        square_lamp(m, s, .990, zl + .004, .134, .110, .020)
        zl = nose - .050 + .030 * (.888 / .92) ** 2
        lens_block(m, "amber", .888 - .022, .888 + .022, .882, 1.098, lambda a, b, w, z=zl: (a, b, z - w + .012), -Z, .016, 9, .008)

    # ---- bumpers
    for z, s, y0, y1 in ((nose - .085, -1, .475, .672), (tail + .075, 1, .500, .668)):
        path = bent([(-1.012, 0, z - s * .255), (-1.020, 0, z - s * .09), (-.80, 0, z + s * .115), (0, 0, z + s * .130), (.80, 0, z + s * .115), (1.020, 0, z - s * .09), (1.012, 0, z - s * .255)], .15, 8)
        path = [V(p[0], (y0 + y1) / 2, p[2]) for p in path]
        h = (y1 - y0) / 2
        prof = [(q[0], q[1]) for q in bent([(-.045, -h, 0), (-.012, -h, 0), (0, -h * .72, 0), (.004, 0, 0), (0, h * .72, 0), (-.012, h, 0), (-.045, h, 0)], .014, 5)]
        prof += [(-.045, h - .004), (-.018, h - .004), (-.008, 0), (-.018, -h + .004), (-.045, -h + .004)]
        m.sweep("chrome", path, [(-s * a, b) for a, b in prof], Y, crease=40)
        rub = [p + V(0, .012 if s > 0 else -.010, 0) for p in path[7:-7]]
        m.sweep("seam", rub, [(-s * a, b) for a, b in rounded(.009, .020, .007, 4)], Y, crease=50)
        for x in (-.62, .62):
            m.bolt((x, (y0 + y1) / 2 + .062, z + s * .124), (0, 0, s), .011)
        for x in (.42,):
            m.block("chassis", (x - .03, y0 + .03, z - s * .05), (x + .03, y1 - .03, z + s * .10), .006, mirror=True)
    plate(m, (0, .568, nose - .226), (0, 0, -1))
    plate(m, (0, .600, tail + .215), (0, 0, 1))
    m.panel("black", rounded(.62, .062, .02, 5, (0, tail + .105)), lambda u, v: (u, .6705, v), Y, r=.003, depth=.006, grid=.10)
    for s in (1,):  # Lamps on the plate lights, tow hook.
        m.turned("lamp", [(0, .008), (.010, .006), (.012, 0)], (.19, .652, tail + .206), (0, -.4, 1), 10, mirror=True)
    skid = bent([(0, .47, nose - .15), (0, .385, nose - .02), (0, .365, nose + .42)], .06)
    m.sweep("chrome", skid, rounded(.56, .004, .002, 2), Y, crease=40)
    for x in (-.40, -.20, 0, .20, .40):
        m.sweep("chrome", [p + V(x, -.008, 0) for p in skid], rounded(.012, .007, .005, 3), Y, crease=50)
    round_lamp(m, (.44, .780, nose - .165), .098)
    m.block("chassis", (.44 - .012, .665, nose - .135), (.44 + .012, .70, nose - .095), .004, mirror=True)
    for s in (1, -1):
        m.tube("chassis", bent([(s * .30, .50, nose - .06), (s * .30, .47, nose - .20), (s * .30, .435, nose - .235), (s * .30, .40, nose - .20), (s * .30, .43, nose - .12)], .04), .011, 10, 0)

    # ---- the cab
    g = Greenhouse(1.312, 1.972, .945, .845, -.998, -.560, .602, .522, .055, .010)
    door_top = g.inside("right", .055, .905, -.02, .925)
    door_top = fillet(door_top, (.0, .0, .035, .045))
    hole = fillet(g.inside("right", .145, .825, .045, .845), (.03, .03, .045, .05))
    m.panel("paint", cut(g.outline("right"), Polygon(grown(door_top, GAP))), g.surface("right"), X, r=.004, depth=.016, grid=.07, mirror=True)
    m.panel("paint", [p for p in door_top], g.surface("right", .002), X, holes=[hole], r=.005, depth=.03, grid=.06, mirror=True)
    window(m, g, "right", hole, .002, mirror=True)
    a, b = g.inside("right", .315, .330, .03, .86)[0], g.inside("right", .335, .345, .03, .86)[3]
    m.sweep("black", loop3([a, b], g.surface("right", .000)), rounded(.0095, .008, .004, 3), g.way("right"), mirror=True)
    m.panel("seam", g.inside("right", .02, .97, .02, .96), g.surface("right", -.020), X, holes=[grown(hole, .004)], r=0, depth=0, grid=.3, mirror=True)
    # Rubber along the belt line, where the window goes down into the door.
    s_ = g.surface("right", .004)
    for name, u0, u1 in (("right", .06, .90),):
        m.sweep("seam", loop3(g.inside(name, u0, u1, .012, .5)[:2], s_), rounded(.010, .010, .005, 3), g.way(name), mirror=True, crease=60)
    shield = fillet(g.inside("front", .030, .970, .055, .930), .055)
    m.panel("paint", g.outline("front"), g.surface("front"), -Z, holes=[shield], r=.004, depth=.012, grid=.07)
    window(m, g, "front", shield, 0, "chrome", wide=.017)
    rear = fillet(g.inside("back", .085, .915, .150, .885), .055)
    m.panel("paint", g.outline("back"), g.surface("back"), Z, holes=[rear], r=.004, depth=.012, grid=.07)
    window(m, g, "back", rear, 0, "chrome", wide=.017)
    g.posts(m)
    m.panel("paint", [(-.90, .78), (.90, .78), (.93, 1.312), (-.93, 1.312)], lambda u, v: (u, v, .6035 + 0 * u), Z, r=.004, depth=.01, grid=.12)
    # Roof, gutters, marker lamps.
    roof = rounded(.858, .553, .075, 8, (0, -.020))
    m.panel("paint", roof, lambda u, v: (u, 2.028 - .030 * (u / .86) ** 2 - .016 * ((v + .02) / .55) ** 2 + .0045 * smooth(.030, .018, np.abs(np.abs(u) - .33)) * smooth(-.48, -.40, v) * smooth(.44, .36, v), v), Y, r=.036, depth=.062, grid=.045, steps=6)
    rail = bent([(.852, 1.962, -.560), (.865, 1.976, -.50), (.865, 1.978, .44), (.850, 1.962, .500)], .06)
    m.sweep("black", rail, [(-.012, -.004), (.010, -.004), (.014, .002), (.013, .012), (.009, .012), (.008, .002), (-.012, .002)], Y, mirror=True, crease=45)
    for x in (-.44, 0, .44):
        z = -.505
        y = 2.028 - .030 * (x / .86) ** 2 - .012
        m.panel("chrome", rounded(.058, .040, .018, 5, (x, z)), lambda u, v: (u, y + .008 + 0 * u, v), Y, r=.004, depth=.012, grid=.05)
        m.panel("amber", rounded(.050, .032, .015, 5, (x, z)), lambda u, v: (u, y + .034 - .010 * ((u - x) / .05) ** 2 - .016 * smooth(0, -.035, v - z) + .0010 * np.cos(u * 520), v), Y, r=.010, depth=.026, grid=(.006, .02), crease=60)
    m.block("interior", (-.83, 1.945, -.55), (.83, 1.965, .50), .01)
    cabin(m, .865, .800, 1.295, -.93, .575, -.40, (-.40, 1.385, -.435), .50, .93, .02, 1.95)
    for (p, b0, b1) in ((.30, .10, .47), (.66, .50, .90)):
        s_ = g.surface("front", .004)
        P = lambda u, v: loop3([g.inside("front", u, u, v, v)[0]], s_)[0]
        wiper(m, P(p, -.012), P((b0 + b1) / 2 - .01, .16), P(b0, .115), P(b1, .205), g.way("front"))
    door_mirror(m, (.965, 1.345, -.79), (1.075, 1.36, -.80), (1.135, 1.482, -.775), .088, .118, .10)

    # ---- the bed
    y0, inn, z0, z1 = .90, .865, .668, 2.478
    ribs = lambda u, v: (u, y0 + .009 * smooth(.35, .75, np.cos(np.asarray(u) / .1725 * 2 * math.pi)), v)
    m.panel("bed", [(-inn, z0), (inn, z0), (inn, z1), (-inn, z1)], ribs, Y, r=0, depth=0, grid=(.0144, .3), crease=50)
    groove = lambda q: .007 * smooth(.25, .8, np.cos(np.asarray(q) / .30 * 2 * math.pi))
    m.panel("bed", [(z0, y0), (z1, y0), (z1, 1.318), (z0, 1.318)], lambda u, v: (inn + .012 - groove(u) * smooth(1.27, 1.24, v) * smooth(.92, .95, v), v, u), -X, r=0, depth=0, grid=(.025, lines(y0, 1.318, .1, (.92, .95, .015), (1.24, 1.27, .015))), mirror=True, crease=50)
    for z, out in ((z0, Z), (z1, -Z)):
        m.panel("bed", [(-inn, y0), (inn, y0), (inn, 1.318), (-inn, 1.318)], lambda u, v: (u, v, z + out[2] * groove(u) * smooth(1.27, 1.24, v) * smooth(.92, .95, v)), out, r=0, depth=0, grid=(.025, lines(y0, 1.318, .1, (.92, .95, .015), (1.24, 1.27, .015))), crease=50)
    m.block("bed", (.575, y0 - .02, zr - .60), (inn + .03, 1.135, zr + .60), .035, 4, mirror=True)
    m.panel("paint", [(bed0 + .002, .845), (2.50, .845), (2.50, .921), (bed0 + .002, .921)], lambda u, v: (v, 1.331 + 0 * u, u), Y, r=.006, depth=.03, grid=.12, mirror=True)
    m.panel("paint", [(-.86, bed0 + .002), (.86, bed0 + .002), (.86, z0 + .008), (-.86, z0 + .008)], lambda u, v: (u, 1.331 + 0 * u, v), Y, r=.006, depth=.03, grid=.12)
    m.panel("paint", [(-.905, .72), (.905, .72), (.905, 1.330), (-.905, 1.330)], lambda u, v: (u, v, bed0 + .003 + 0 * u), -Z, r=.004, depth=.02, grid=.15)
    # Chrome rails, roll bar with two lamps, spare wheel.
    rail = bent([(.905, 1.335, .98), (.905, 1.405, 1.02), (.905, 1.405, 2.38), (.905, 1.335, 2.42)], .05, 7)
    m.tube("chrome", rail, .0165, 14, 0, mirror=True)
    for z in (.98, 1.70, 2.42):
        m.turned("chrome", [(0, .036), (.006, .035), (.010, .022), (.022, .018)], (.905, 1.331, z), Y, 18, mirror=True)
    m.tube("chrome", [(.905, 1.335, 1.70), (.905, 1.405, 1.70)], .013, 12, mirror=True)
    bar = bent([(-.745, y0, .80), (-.715, 1.88, .80), (.715, 1.88, .80), (.745, y0, .80)], .16, 10)
    m.tube("black", bar, .034, 18, 0)
    m.tube("black", bent([(.718, 1.80, .80), (.735, 1.42, 1.44), (.745, y0, 1.62)], .10, 6), .028, 16, 0, mirror=True)
    m.tube("black", [(-.728, 1.36, .80), (.728, 1.36, .80)], .024, 14)
    for z in (.80, 1.62):
        m.block("black", (.745 - .06, y0, z - .06), (.745 + .06, y0 + .014, z + .06), .006, mirror=True)
        for dx, dz in ((-.04, -.04), (.04, .04), (.04, -.04), (-.04, .04)):
            m.bolt((.745 + dx, y0 + .014, z + dz), Y, .008, mirror=True)
    for x in (-.26, .26):
        round_lamp(m, (x, 1.975, .765), .072, mirror=False)
        m.block("chassis", (x - .012, 1.90, .775), (x + .012, 1.94, .815), .004)
    tyre_lying(m, (0, y0 + .135, 1.52), .385, .115, .20)

    # ---- tailgate, lamps, gap to the bumper
    z = tail + .002
    pressed = lambda u, v: -.012 * smooth(0, .020, .610 - np.abs(u)) * smooth(0, .020, .122 - np.abs(v - .965))
    m.panel("paint", fillet([(-.752, .722), (.752, .722), (.752, 1.320), (-.752, 1.320)], .018), lambda u, v: (u, v, z + .004 + pressed(u, v)), Z, holes=[rounded(.105, .030, .012, 5, (0, 1.205))], r=.007, depth=.03, grid=(lines(-.75, .75, .15, (-.612, -.588, .006), (.588, .612, .006)), lines(.72, 1.32, .09, (.842, .866, .006), (1.064, 1.088, .006))))
    m.panel("stripe", [(-.580, .925), (.580, .925), (.580, 1.012), (-.580, 1.012)], lambda u, v: (u, v, z + .0046 + pressed(u, v)), Z, r=0, depth=0, grid=.15)
    m.panel("black", rounded(.103, .028, .010, 5, (0, 1.205)), lambda u, v: (u, v, z - .010 + 0 * u), Z, r=0, depth=0, grid=.1)
    m.block("chrome", (-.085, 1.196, z - .004), (.085, 1.222, z + .012), .008, 3)
    m.block("paint", (-.752, 1.300, tail - .060), (.752, 1.331, tail + .001), .008, 3)
    for s in (1, -1):
        m.panel("paint", [(s * .7585, .60), (s * .915, .60), (s * .915, 1.322), (s * .7585, 1.322)] if s > 0 else [(-.915, .60), (-.7585, .60), (-.7585, 1.322), (-.915, 1.322)], lambda u, v: (u, v, z + .001 - .014 * smooth(.86, .92, np.abs(u))), Z, r=.005, depth=.03, grid=.05)
    m.panel("paint", [(-.7585, .60), (.7585, .60), (.7585, .7155), (-.7585, .7155)], lambda u, v: (u, v, z + 0 * u), Z, r=.005, depth=.03, grid=.12)
    lamp = rounded(.070, .236, .014, 5, (.845, 1.035))
    m.panel("black", lamp, lambda u, v: (u, v, z + .013 + 0 * u), Z, r=.006, depth=.03, grid=.06, mirror=True)
    lens_block(m, "tail", .787, .903, .962, 1.258, lambda a, b, w: (a, b, z + .010 + w), Z, .022, 14, .010)
    lens_block(m, "reverse", .787, .903, .812, .948, lambda a, b, w: (a, b, z + .010 + w), Z, .020, 7, .010)
    for y in (.806, 1.264):
        m.turned("chrome", [(0, .006), (.002, .005), (.003, 0)], (.845, y, z + .013), Z, 10, mirror=True)

    # ---- flares, wheel wells, flaps, steps
    for hz in (zf, zr):
        flare(m, hz, hub, r - .004, .965, 1.050, .080)
        well(m, hz, hub, r, .52, .975)
        m.sweep("black", bent([(.815, .70, hz + .585), (.815, .52, hz + .620), (.815, .275, hz + .628)], .06), rounded(.155, .004, .002, 2), Z, mirror=True)
        m.block("chrome", (.665, .286, hz + .6245), (.965, .312, hz + .6365), .003, mirror=True)
    m.tube("black", bent([(.86, .520, -.98), (.985, .455, -.93), (.995, .452, .86), (.86, .520, .92)], .10, 7), .036, 16, 0, mirror=True)
    for z_ in (-.66, .42):
        m.block("chrome", (.955, .486, z_ - .20), (1.018, .4935, z_ + .20), .003, mirror=True)
        for k in range(6):
            m.block("seam", (.962, .4925, z_ - .17 + k * .066), (1.012, .4965, z_ - .15 + k * .066), .002, 1, mirror=True)

    # ---- under it all
    frame(m, .40, .52, .66, -2.42, 2.45, [(-2.2, .60), (-.95, .56), (.2, .56), (1.1, .60), (2.2, .60)], .07)
    m.block("chassis", (-.92, .60, -.96), (.92, .80, .58), .02)
    m.block("chassis", (-.36, .43, -2.05), (.36, .72, -1.20), .05, 3)  # Engine and gearbox.
    m.block("chassis", (-.18, .42, -1.20), (.20, .62, -.35), .05, 3)
    m.turned("chassis", [(-.75, 0), (-.75, .035), (.75, .035), (.75, 0)][::-1], (0, .50, .45), (0, -.02, 1), 16)
    m.block("chassis", (.46, .46, .72), (.88, .70, .985), .05, 4)
    m.tube("chassis", bent([(.30, .48, -1.1), (.30, .43, -.2), (.34, .43, .7), (.42, .55, 1.3), (.46, .56, 2.05), (.78, .47, 2.38)], .12, 6), .028, 12, 0)
    m.turned("chassis", [(-.26, 0), (-.26, .075), (-.24, .088), (.24, .088), (.26, .075), (.26, 0)][::-1], (.32, .455, .22), Z, 20)
    m.turned("chrome", [(-.06, .030), (.05, .036), (.055, .034), (.055, .030), (-.05, .026)][::-1], (.80, .465, 2.40), unit((.55, -.1, .8)), 18)
    for hz in (zf,):
        leaf_spring(m, .50, .545, hz, .56, hub)
        damper(m, (.46, .42, hz + .12), (.44, .86, hz + .02))
        m.turned("chassis", [(-.62, 0), (-.62, .040), (-.18, .046), (-.12, .13), (.10, .14), (.16, .05), (.62, .040), (.62, 0)][::-1], (0, hub, hz), X, 20)
    damper(m, (.46, .42, zr - .14), (.44, .86, zr - .04))
    m.heaviest()
    m.write("truck_boxy", others=wheels_around([(s * .85, hub, z) for s in (1, -1) for z in (zf, zr)], hub))


# --------------------------------------------------------------------------- The Rancher
def rancher():
    """Silver work truck: raked cab, wide flares, a black grille panel, and a steel flatbed with drop sides."""
    m = Model(SLOTS)
    nose, cowl, back, hub, r, zf, zr, belt = -2.20, -1.0, .42, .47, .62, -1.425, 1.425, 1.545
    shoulder = spline([nose - .1, nose, -1.6, cowl, 1], [1.372, 1.385, 1.466, belt, belt])
    wide = spline([.60, .70, .80, .895, .925, .955, 1.10, 1.30, 1.42, 1.50], [.905, .925, .941, .951, .956, .962, .963, .961, .957, .950])
    ROLL, R = belt - .05, .05

    def profile(v):
        v = np.asarray(v, float)
        p = np.clip((v - ROLL) / R, 0, math.pi / 2)
        flat = np.maximum(v - ROLL - R * math.pi / 2, 0)
        return wide(np.minimum(v, ROLL)) - R * (1 - np.cos(p)) - flat, np.minimum(v, ROLL) + R * np.sin(p) + flat * .03

    def side(z0, r0, z1, r1, lift=0.0):
        def at(a, v):
            z, inn = round_ends(a, z0, r0, z1, r1)
            x, y = profile(v)
            k = (shoulder(z) - 1.02) / (belt - 1.02)
            return x - inn + lift, np.where(y > 1.02, 1.02 + (y - 1.02) * k, y), z
        return at
    skin, cab_side, flat_side = side(nose, .09, 9, 0), side(-9, 0, back, .045), side(-9, 0, 9, 0)
    af = Polygon(arch(zf, hub, r, 0, 60) + [(zf - r, -.2), (zf + r, -.2)])
    OVER = ROLL + R * math.pi / 2 + .018

    def cut(shape, *others):
        q = Polygon(shape)
        for o in others:
            q = q.difference(o)
        return list(max(q.geoms, key=lambda g: g.area).exterior.coords[:-1]) if q.geom_type != "Polygon" else list(q.exterior.coords[:-1])
    a0 = nose - .09 * (math.pi / 2 - 1)
    door0, door1 = -.882, .268
    m.panel("paint", cut([(a0 + .002, .70), (door0 - GAP, .66), (door0 - GAP, OVER), (a0 + .002, OVER)], af), skin, X, mirror=True, grid=.06, r=.007)
    door = fillet([(door0, .742), (door1, .742), (door1, OVER - .012), (door0, OVER - .012)], (.03, .05, .004, .004))
    handle = rounded(.100, .034, .014, 5, (.115, 1.412))
    m.panel("paint", door, flat_side, X, holes=[handle], mirror=True, grid=.06, r=.007)
    m.panel("paint", [(door0, .662), (door1 + .02, .662), (door1 + .02, .735), (door0, .735)], flat_side, X, mirror=True, grid=.08)
    a1 = back + .045 * (math.pi / 2 - 1)
    m.panel("paint", [(door1 + GAP, .735 + GAP), (door1 + .02 + GAP, .662), (a1 - .002, .662), (a1 - .002, OVER), (door1 + GAP, OVER)], cab_side, X, mirror=True, grid=.03)
    m.panel("seam", cut([(nose + .12, .70), (back - .05, .70), (back - .05, 1.50), (nose + .12, 1.46)], af.buffer(.02)), side(-9, 0, 9, 0, -.022), X, r=0, depth=0, mirror=True, grid=.15)
    m.panel("paint", [(-.905, .70), (.905, .70), (.905, belt - .002), (-.905, belt - .002)], lambda u, v: (u, v, back + .0015 + 0 * u), Z, r=.004, depth=.01, grid=.12)
    for y in (.92, 1.06, 1.20):  # Pressed beads in the back wall.
        m.block("paint", (-.72, y - .016, back - .004), (.72, y + .016, back + .007), .008, 3)
    x = float(wide(1.412))
    m.panel("black", grown(handle, -.002), lambda u, v: (x - .003 - .020 * smooth(0, .018, .034 - np.abs(v - 1.412)) * smooth(0, .02, .10 - np.abs(u - .115)), v, u), X, r=0, depth=0, grid=.012, mirror=True, crease=60)
    m.sweep("black", loop3(handle, side(-9, 0, 9, 0, .0005)), circle(.0035, 6), X, closed=True, mirror=True, crease=70)
    m.block("black", (x - .010, 1.398, .035), (x + .007, 1.428, .195), .008, 3, mirror=True)
    m.turned("chrome", [(0, .011), (.003, .010), (.004, 0)], (x, 1.345, .20), X, 16, mirror=True)
    m.turned("paint", [(0, .022), (.004, .021), (.006, 0)], (float(wide(1.25)), 1.25, .355), X, 18)
    for z, y in ((door0 - .012, 1.36), (door0 - .012, .92)):  # Hinges on the outside.
        X0 = float(wide(y))
        m.tube("black", [(X0 + .008, y - .040, z), (X0 + .008, y + .040, z)], .009, 12, mirror=True)
        m.block("black", (X0 - .002, y - .030, z - .055), (X0 + .006, y + .030, z - .006), .003, mirror=True)
        m.block("black", (X0 - .002, y - .030, z + .006), (X0 + .006, y + .030, z + .075), .003, mirror=True)
        for dz in (-.038, .030, .058):
            m.turned("chrome", [(0, .006), (.002, .005), (.003, 0)], (X0 + .006, y, z + dz), X, 8, mirror=True)

    # ---- hood
    plateau = lambda x, z: .024 * smooth(.665, .600, np.abs(x)) * smooth(nose + .02, nose + .16, z)
    hood_y = lambda x, z: shoulder(z) + .0008 + plateau(x, z) + .016 * (1 - np.clip(np.abs(x) / .62, 0, 1) ** 2) - .012 * smooth(nose + .035, nose, z)
    edge = lambda z: float(profile(OVER)[0]) - GAP - .09 * (1 - math.sqrt(max(1 - max((nose + .09 - z) / .09, 0) ** 2, 0)))
    zs = [*np.linspace(nose + .012, nose + .09, 7), *np.linspace(nose + .2, -1.098, 10)]
    m.panel("paint", [(edge(z), z) for z in zs] + [(-edge(z), z) for z in zs[::-1]], lambda u, v: (u, hood_y(u, v), v), Y, r=.008, depth=.03, grid=.05)
    m.panel("seam", [(.90, nose + .10), (.90, -1.02), (-.90, -1.02), (-.90, nose + .10)], lambda u, v: (u, shoulder(v) - .024, v), Y, r=0, depth=0, grid=.2)
    cow = lambda u, v: (u, belt - .010 + .024 * smooth(.665, .600, np.abs(u)) + .014 * (1 - np.clip(np.abs(u) / .62, 0, 1) ** 2) + .010 * smooth(-1.09, -1.0, v), v)
    m.panel("paint", [(-.872, -1.089), (.872, -1.089), (.872, -.975), (-.872, -.975)], cow, Y, holes=[rounded(.24, .022, .012, 4, (s * .34, -1.047)) for s in (1, -1)], r=.005, depth=.02, grid=.05)
    for s in (1, -1):
        m.block("seam", (s * .34 - .24, belt - .022, -1.069), (s * .34 + .24, belt - .015, -1.025), .001, 1)
        for x_ in np.arange(-.215, .22, .027):
            m.block("black", (s * .34 + x_ - .003, belt - .018, -1.068), (s * .34 + x_ + .003, float(cow(s * .34 + x_, -1.047)[1]) - .001, -1.026), .001, 1)
        m.turned("black", [(0, .009), (.006, .008), (.010, .004), (.010, 0)], (s * .36, float(hood_y(.36, -1.16)), -1.16), Y, 12)
        for z in (-1.92,):  # Rubber catches at the front of the hood.
            m.block("seam", (s * .70 - .014, float(hood_y(.70, z)) - .004, z - .05), (s * .70 + .014, float(hood_y(.70, z)) + .010, z + .05), .006, 3)
    m.turned("black", [(0, .018), (.012, .015), (.022, .006), (.022, 0)], (-.862, belt + .012, -1.03), Y, 14)
    m.tube("black", [(-.862, belt + .02, -1.03), (-.90, 2.42, -.80)], .003, 6)

    # ---- the front: a one-piece panel with the grille and the lamps let into it
    hi = float(shoulder(nose))
    bow = lambda d=0.0: (lambda u, v: (u, v, nose + .030 * (np.asarray(u) / .83) ** 2 - .004 - d + .010 * smooth(hi - .03, hi, v)))
    mid_y = 1.152
    opening = rounded(.808, .164, .048, 7, (0, mid_y))
    cool = [rounded(.120, .013, .010, 4, (s * q, .933)) for s in (1, -1) for q in (.22, .52)]
    rim_ = [(float(wide(y)) - .09 - GAP - .001, y) for y in np.linspace(.70, hi - .045, 12)]
    rim_ += [(rim_[-1][0] - .004 - .030 * (1 - math.cos(t)), hi - .045 + .040 * math.sin(t)) for t in np.linspace(.3, math.pi / 2, 6)]
    m.panel("paint", rim_ + [(-a, b) for a, b in rim_[::-1]], bow(), -Z, holes=[opening, *cool], r=.009, depth=.05, grid=.045)
    m.sweep("black", loop3(grown(opening, -.004), bow(-.004)), [(-.014, -.006), (.010, -.006), (.008, .005), (-.004, .009), (-.013, .003)], -Z, closed=True, crease=50)
    m.block("seam", (-.80, .90, nose + .105), (.80, 1.32, nose + .112), .002, 1)
    m.block("seam", (.800, .71, nose + .045), (.885, hi - .035, nose + .13), .004, 1, mirror=True)
    for y in np.arange(1.010, 1.300, .0135):  # The radiator behind it.
        m.block("chassis", (-.50, y, nose + .092), (.50, y + .003, nose + .106), 0)
    for y in np.linspace(1.050, 1.254, 4):
        q = [V(x_, y, nose + .030 * (x_ / .83) ** 2 + .006) for x_ in np.linspace(-.545, .545, 13)]
        m.sweep("chrome", q, [(-.020, -.010), (.006, -.013), (.014, -.006), (.014, .006), (.006, .013), (-.020, .010)], Y, crease=45)
    for x_ in np.linspace(-.40, .40, 9):
        m.block("black", (x_ - .0045, 1.008, nose + .036), (x_ + .0045, 1.296, nose + .060), .002, 1)
    for s in (1,):
        z = nose + .030 * (.674 / .83) ** 2
        m.panel("black", [(.552, .996), (.795, .996), (.795, 1.308), (.552, 1.308)], lambda u, v: (u, v, nose + .030 * (u / .83) ** 2 + .020), -Z, holes=[rounded(.088, .087, .018, 5, (.674, 1.192)), rounded(.086, .017, .008, 4, (.674, 1.050))], r=.005, depth=.05, grid=.05, mirror=True)
        square_lamp(m, .674, 1.192, z + .014, .082, .081, .018, .060, bezel="chrome")
        lens_block(m, "amber", .674 - .083, .674 + .083, 1.036, 1.064, lambda a, b, w: (a, b, z + .040 - w), -Z, .024, 3, .008)

    # ---- front bumper: folded steel, with brackets, eyes and a skid plate
    path = bent([(-1.040, .7615, -1.965), (-1.036, .7615, -2.10), (-.840, .7615, -2.372), (.840, .7615, -2.372), (1.036, .7615, -2.10), (1.040, .7615, -1.965)], .10, 8)
    h = .122
    prof = [(q[0], q[1]) for q in bent([(-.13, -h, 0), (-.018, -h, 0), (.0, -h + .030, 0), (0, h - .030, 0), (-.018, h, 0), (-.13, h, 0)], .012, 5)]
    prof += [(-.13, h - .006), (-.022, h - .006), (-.008, h - .034), (-.008, -h + .034), (-.022, -h + .006), (-.13, -h + .006)]
    m.sweep("black", path, [(-a, b) for a, b in prof], Y, crease=40)
    for s in (1, -1):
        for y in (.700, .825):
            m.bolt((s * .70, y, -2.371), (0, 0, -1), .010, "chrome")
        m.block("black", (s * .62 - .032, .715, -2.436), (s * .62 - .018, .812, -2.368), .006, 3)
        m.block("black", (s * .62 + .018, .715, -2.436), (s * .62 + .032, .812, -2.368), .006, 3)
        m.tube("chrome", [(s * .62 - .044, .766, -2.412), (s * .62 + .044, .766, -2.412)], .011, 14)
        ring = [(s * .42, .598 + math.sin(t) * .044, -2.300 + math.cos(t) * .044) for t in np.arange(20) / 20 * 2 * math.pi]
        m.sweep("chrome", ring, circle(.012, 8), X, closed=True, crease=70)
        m.block("black", (s * .42 - .022, .62, -2.335), (s * .42 + .022, .665, -2.24), .006)
        m.block("chassis", (s * .42 - .04, .67, -2.36), (s * .42 + .04, .85, -2.10), .008)
    guard = bent([(0, .665, -2.275), (0, .600, -2.255), (0, .478, -2.02), (0, .466, -1.70)], .10, 7)
    m.sweep("stripe", guard, rounded(.455, .004, .003, 2), Y, crease=40)
    for x_ in (-.36, -.18, 0, .18, .36):
        m.sweep("stripe", [p + V(x_, -.006, -.003) for p in guard], rounded(.016, .006, .005, 3), Y, crease=50)
    plate_y = .7615

    # ---- the cab
    g = Greenhouse(belt, 2.185, .902, .787, cowl + .006, -.645, back - .002, .374, .055, .010)
    door_top = fillet(g.inside("right", .050, .845, -.03, .955), (0, 0, .035, .040))
    hole = fillet(g.inside("right", .105, .795, .045, .895), (.035, .035, .045, .045))
    m.panel("paint", cut(g.outline("right"), Polygon(grown(door_top, GAP))), g.surface("right"), X, r=.004, depth=.016, grid=.06, mirror=True)
    m.panel("paint", door_top, g.surface("right", .002), X, holes=[hole], r=.006, depth=.03, grid=.05, mirror=True)
    window(m, g, "right", hole, .002, mirror=True)
    a, b = g.inside("right", .245, .260, .045, .9)[0], g.inside("right", .262, .280, .045, .895)[3]
    m.sweep("black", loop3([a, b], g.surface("right", .000)), rounded(.0095, .008, .004, 3), g.way("right"), mirror=True)
    m.panel("seam", g.inside("right", .02, .97, .02, .97), g.surface("right", -.020), X, holes=[grown(hole, .004)], r=0, depth=0, grid=.3, mirror=True)
    m.sweep("seam", loop3(g.inside("right", .055, .840, .010, .5)[:2], g.surface("right", .004)), rounded(.010, .010, .005, 3), g.way("right"), mirror=True, crease=60)
    m.panel("paint", [(OVER - .013, door0), (OVER + .016, door0), (OVER + .016, back - .05), (OVER - .013, back - .05)], lambda u, v: (profile(u)[0], profile(u)[1] - .0015, v), Y, r=0, depth=0, grid=.1, mirror=True)
    shield = fillet(g.inside("front", .030, .970, .055, .950), .060)
    m.panel("paint", g.outline("front"), g.surface("front"), -Z, holes=[shield], r=.004, depth=.012, grid=.06)
    window(m, g, "front", shield, 0, wide=.018)
    rear = fillet(g.inside("back", .120, .880, .145, .865), .075)
    m.panel("paint", g.outline("back"), g.surface("back"), Z, holes=[rear], r=.004, depth=.012, grid=.06)
    window(m, g, "back", rear, 0, wide=.018)
    g.posts(m)
    bead = lambda u, v: .010 * smooth(.050, .030, np.min([np.abs(u - q) for q in (-.44, 0, .44)], axis=0)) * smooth(-.53, -.47, v) * smooth(.29, .23, v)
    m.panel("paint", rounded(.802, .522, .070, 8, (0, -.134)), lambda u, v: (u, 2.268 - .030 * (u / .80) ** 2 - .020 * ((v + .134) / .52) ** 2 + bead(u, v), v), Y, r=.045, depth=.075, grid=.036, steps=6)
    rail = bent([(.792, 2.174, -.630), (.808, 2.188, -.58), (.808, 2.190, .30), (.792, 2.174, .355)], .06)
    m.sweep("paint", rail, [(-.012, -.004), (.010, -.004), (.014, .002), (.013, .011), (.009, .011), (.008, .002), (-.012, .002)], Y, mirror=True, crease=45)
    m.block("interior", (-.77, 2.155, -.62), (.77, 2.178, .345), .01)
    cabin(m, .845, 1.02, belt - .01, -.93, back - .025, -.42, (-.42, 1.615, -.475), .55, 1.115, -.10, 2.165, (-.66, -.985))
    P = lambda u, v: loop3([g.inside("front", u, u, v, v)[0]], g.surface("front", .004))[0]
    for p, b0, b1 in ((.41, .09, .47), (.86, .51, .90)):
        wiper(m, P(p, -.030), P((b0 + b1) / 2 - .01, .165), P(b0, .115), P(b1, .210), g.way("front"))
    door_mirror(m, (.935, 1.500, -.80), (1.045, 1.560, -.84), (1.105, 1.790, -.835), .080, .118, .09)

    # ---- flares, wells, steps
    flare(m, zf, hub, r - .004, .935, 1.042, .080, down=-.10)
    well(m, zf, hub, r, .46, .95)
    m.sweep("black", bent([(.80, .74, zf + .600), (.80, .56, zf + .635), (.80, .40, zf + .640)], .06), rounded(.14, .004, .002, 2), Z, mirror=True)
    m.block("black", (.70, .600, -.80), (.915, .660, back - .01), .012, 3, mirror=True)
    m.block("chrome", (.800, .6595, -.62), (.905, .6655, .24), .002, 1, mirror=True)
    for k in range(13):
        m.block("seam", (.806, .6650, -.595 + k * .064), (.899, .6685, -.570 + k * .064), .001, 1, mirror=True)

    # ---- frame, tank, springs, exhaust: much of it can be seen behind the cab
    frame(m, .385, .665, .815, -2.18, 2.30, [(-1.98, .74), (-.75, .72), (.10, .72), (.62, .75), (1.75, .75), (2.26, .75)], .10)
    m.block("chassis", (-.90, .70, -.80), (.90, .80, back - .01), .015)
    m.block("chassis", (-.33, .56, -1.95), (.33, .98, -1.05), .05, 3)
    m.block("chassis", (-.19, .54, -1.05), (.21, .78, -.20), .05, 3)
    m.turned("chassis", [(-.78, 0), (-.78, .036), (.78, .036), (.78, 0)][::-1], (0, .585, .60), unit((0, -.13, 1)), 16)
    m.block("chassis", (.505, .640, .470), (.885, .975, .775), .045, 5)  # Fuel tank, right ...
    for z in (.535, .710):
        m.sweep("stripe", bent([(.500, .985, z), (.500, .634, z), (.891, .634, z), (.891, .985, z)], .05, 6), rounded(.014, .0018, .001, 2), Z, crease=45)
    m.turned("chrome", [(0, .038), (.012, .036), (.020, .030), (.021, 0)], (.888, .885, .62), X, 22)
    m.block("chassis", (-.885, .660, .480), (-.505, .945, .770), .012, 3)  # ... and battery box, left.
    m.block("black", (-.895, .935, .470), (-.495, .968, .780), .010, 3)
    m.block("chrome", (-.899, .885, .600), (-.886, .955, .650), .004)
    m.block("chassis", (.300, .52, -1.08), (.36, .58, zf - .02), .01, mirror=True)
    damper(m, (.555, .47, zf + .02), (.500, .965, zf + .02), .028, True)
    m.turned("chassis", [(-.66, 0), (-.66, .044), (-.20, .050), (-.13, .13), (.11, .145), (.18, .055), (.66, .044), (.66, 0)][::-1], (0, hub, zf), X, 20)
    damper(m, (.46, hub + .02, zr - .16), (.43, .94, zr - .30))
    m.tube("chassis", bent([(.28, .60, -1.0), (.28, .55, -.1), (-.24, .56, .50), (-.24, .62, 1.0), (-.56, .82, 1.45), (-.58, .66, 2.02), (-.88, .585, 2.10)], .12, 6), .030, 12, 0)
    m.turned("chassis", [(-.24, 0), (-.24, .070), (-.22, .082), (.22, .082), (.24, .070), (.24, 0)][::-1], (-.24, .575, .72), unit((0, .05, 1)), 20)
    m.turned("chrome", [(-.05, .032), (.06, .037), (.065, .035), (.065, .031), (-.04, .028)][::-1], (-.90, .580, 2.105), unit((-1, -.06, .12)), 18)

    # ---- the flatbed
    b0, b1, floor, rail_y, out = .500, 2.300, 1.130, 1.545, .982
    for z in (.62, 1.03, 1.44, 1.85, 2.22):
        m.block("black", (-.93, .985, z - .030), (.93, 1.092, z + .030), .010)
        m.block("black", (.40, .82, z - .045), (.46, 1.08, z + .045), .008, mirror=True)
    m.block("black", (.385, .815, b0 + .04), (.455, .99, b1 - .06), .010, mirror=True)
    m.block("black", (-.955, 1.085, b0), (.955, 1.122, b1), .008)
    ribs = lambda u, v: (u, floor + .009 * smooth(.55, .85, np.cos(np.asarray(u) / .195 * 2 * math.pi)) * smooth(b0 + .07, b0 + .11, v) * smooth(b1 - .07, b1 - .11, v), v)
    m.panel("bed", [(-.938, b0 + .01), (.938, b0 + .01), (.938, b1 - .01), (-.938, b1 - .01)], ribs, Y, r=0, depth=0, grid=(.0163, lines(b0, b1, .3, (b0 + .07, b0 + .11, .013), (b1 - .11, b1 - .07, .013))), crease=50)
    y0, tall = 1.090, rail_y - 1.090
    bands = ((.052, .208), (.242, .398))

    band_lines = lines(y0, rail_y, .05, *[(y0 + q, y0 + q + .024, .007) for a, b in bands for q in (a, b - .024)])

    def pressed(u, v, u0, u1):
        d = np.zeros(np.broadcast(u, v).shape)
        for a, b in bands:
            d = np.maximum(d, smooth(0, .022, np.minimum(v - y0 - a, y0 + b - v)) * smooth(0, .024, np.minimum(u - u0 - .055, u1 - .055 - u)))
        return .015 * d
    m.panel("stripe", [(b0 + .004, y0), (b1 - .004, y0), (b1 - .004, rail_y), (b0 + .004, rail_y)], lambda u, v: (out - pressed(u, v, b0, b1), v, u), X, r=.006, depth=.02, grid=(lines(b0, b1, .12, (b0 + .05, b0 + .085, .009), (b1 - .085, b1 - .05, .009)), band_lines), mirror=True)
    m.panel("stripe", [(b0 + .03, floor), (b1 - .03, floor), (b1 - .03, rail_y), (b0 + .03, rail_y)], lambda u, v: (.938 + .012 * smooth(0, .02, np.minimum(v - floor - .04, rail_y - .04 - v)) * smooth(0, .02, np.minimum(u - b0 - .08, b1 - .08 - u)), v, u), -X, r=0, depth=0, grid=(lines(b0, b1, .15, (b0 + .08, b0 + .10, .007), (b1 - .10, b1 - .08, .007)), lines(floor, rail_y, .06, (floor + .04, floor + .06, .007), (rail_y - .06, rail_y - .04, .007))), mirror=True)
    for z, d, zi in ((b0, -1, b0 + .045), (b1, 1, b1 - .045)):
        m.panel("stripe", [(-.935, y0), (.935, y0), (.935, rail_y), (-.935, rail_y)], lambda u, v: (u, v, z - d * pressed(u, v, -.94, .94)), (0, 0, d), r=.006, depth=.02, grid=(lines(-.94, .94, .12, (-.89, -.855, .009), (.855, .89, .009)), band_lines))
        m.panel("stripe", [(-.94, floor), (.94, floor), (.94, rail_y), (-.94, rail_y)], lambda u, v: (u, v, zi + d * .012 * smooth(0, .02, np.minimum(v - floor - .04, rail_y - .04 - v)) * smooth(0, .02, .86 - np.abs(u))), (0, 0, -d), r=0, depth=0, grid=(lines(-.94, .94, .15, (-.86, -.84, .007), (.84, .86, .007)), lines(floor, rail_y, .06, (floor + .04, floor + .06, .007), (rail_y - .06, rail_y - .04, .007))))
        m.block("black", (-.925, rail_y - .006, min(z, zi) - .010), (.925, rail_y + .030, max(z, zi) + .010), .010, 3)
    m.block("black", (.924, rail_y - .006, b0 - .012), (.994, rail_y + .030, b1 + .012), .010, 3, mirror=True)
    for z in (b0 - .008, b1 - .036):
        m.block("stripe", (.922, 1.068, z), (.996, rail_y + .004, z + .044), .008, 3, mirror=True)
    for z in (b0 + .105, b1 - .105):  # Catches: a base, a lever, a pin.
        m.block("black", (.983, 1.445, z - .062), (.993, 1.500, z + .062), .004, mirror=True)
        m.block("chrome", (.992, 1.458, z - .050), (1.008, 1.486, z + .040), .007, 3, mirror=True)
        m.turned("chrome", [(0, .012), (.012, .012), (.016, .008), (.016, 0)], (.992, 1.472, z - .046), X, 12, mirror=True)
    for z in (.78, 1.40, 2.02):
        m.block("chrome", (.984, 1.100, z - .022), (.992, 1.285, z + .022), .003, mirror=True)
        m.tube("chrome", [(.998, 1.098, z - .036), (.998, 1.098, z + .036)], .0135, 14, mirror=True)
        for y in (1.160, 1.205, 1.262):
            m.turned("chrome", [(0, .009), (.004, .008), (.007, 0)], (.992, y, z), X, 10, mirror=True)
    for x_ in (-.55, 0, .55):
        m.block("chrome", (x_ - .022, 1.100, b1 + .002), (x_ + .022, 1.285, b1 + .010), .003)
        m.tube("chrome", [(x_ - .036, 1.098, b1 + .016), (x_ + .036, 1.098, b1 + .016)], .0135, 14)
    for z in (.80, 1.42, 2.04):  # Lashing rings along the floor.
        ring = [(.905 + math.cos(t) * .020, floor + .024 + math.sin(t) * .020, z) for t in np.arange(16) / 16 * 2 * math.pi]
        m.sweep("chrome", ring, circle(.005, 6), Z, closed=True, mirror=True, crease=70)

    # ---- lamps, bumper beam, mudguards
    q = rounded(.074, .208, .012, 5, (.815, 1.3125))
    m.panel("black", q, lambda u, v: (u, v, b1 + .020 + 0 * u), Z, r=.006, depth=.03, grid=.06, mirror=True)
    lens_block(m, "tail", .753, .877, 1.238, 1.508, lambda a, b, w: (a, b, b1 + .016 + w), Z, .024, 13, .010)
    lens_block(m, "reverse", .753, .877, 1.118, 1.224, lambda a, b, w: (a, b, b1 + .016 + w), Z, .022, 5, .010)
    beam = [(q_[0], q_[1]) for q_ in rounded(.082, .092, .016, 5)]
    m.sweep("black", [(-.985, .750, 2.380), (.985, .750, 2.380)], [(-a, b) for a, b in beam], Y)
    for s in (1, -1):
        m.block("chassis", (s * .42 - .05, .68, 2.24), (s * .42 + .05, .82, 2.32), .01)
        for y in (.715, .785):
            m.bolt((s * .42, y, 2.462), Z, .010)
        m.panel("tail", rounded(.045, .020, .008, 4, (s * .72, .750)), lambda u, v: (u, v, 2.468 + .001 * np.cos(u * 700)), Z, r=.003, depth=.008, grid=.006, crease=60)
    plate(m, (0, .752, 2.461), (0, 0, 1))
    m.block("chrome", (-.05, .640, 2.36), (.05, .665, 2.52), .008, 3)
    m.turned("chrome", [(0, .014), (.03, .014), (.034, .022), (.052, .025), (.070, .020), (.078, 0)], (0, .665, 2.495), Y, 20)
    sheet = bent([(0, 1.078, 1.62), (0, 1.080, 1.20), (0, .985, .945), (0, .815, .820), (0, .690, .790)], .16, 9)
    m.sweep("stripe", [p + V(.822, 0, 0) for p in sheet], [(-.155, .0), (.150, .0), (.156, -.006), (.156, -.022), (.150, -.022), (.150, -.006), (-.155, -.005)], (0, 1, -1), mirror=True, crease=40)
    for dx in (-.09, 0, .09):
        m.sweep("stripe", [p + V(.822 + dx, 0, 0) + unit((0, 1, -1)) * .003 for p in sheet[3:-3]], rounded(.012, .005, .004, 3), (0, 1, -1), mirror=True, crease=50)
    m.sweep("black", bent([(.822, 1.07, 2.030), (.822, .74, 2.045), (.822, .37, 2.062)], .05), rounded(.150, .004, .002, 2), Z, mirror=True)
    m.block("chrome", (.675, .382, 2.0585), (.969, .412, 2.070), .003, mirror=True)
    m.heaviest()
    m.write("truck_rancher", others=wheels_around([(s * .86, hub, z) for s in (1, -1) for z in (zf, zr)], hub))


# --------------------------------------------------------------------------- wheels
def tyre(m, r, w, rim, pitch=30, n=72):
    """A cross-ply tyre with blocks of rubber. Its outer side looks towards +X."""
    base = r * .955
    side = [(w * .84, rim + .006), (w * .945, rim + .012), (w * .985, rim + .032), (w * 1.0, r * .765), (w * 1.02, r * .775), (w * 1.02, r * .790), (w * 1.003, r * .80), (w * .995, r * .855), (w * .965, r * .905), (w * .90, r * .94), (w * .74, base)]
    m.turned("tyre", [(-x, q) for x, q in side] + [(0, base + .002)] + side[::-1], (0, 0, 0), X, n, crease=32)
    m.turned("tyre", [(-w * .84, rim + .006), (-w * .30, rim - .02), (-w * .30, 0)][::-1], (0, 0, 0), X, 32)
    lanes = ((-.985, -.560, .16, .0, .315, True), (-.500, -.045, -.20, .5, .345, False), (.045, .500, .20, .0, .345, False), (.560, .985, -.16, .5, .315, True))
    P = lambda x, q, t: V(x, math.sin(t) * q, math.cos(t) * q)
    for i in range(pitch):
        for x0, x1, skew, shift, size, shoulder in lanes:
            t = 2 * math.pi * (i + shift) / pitch
            half = 2 * math.pi / pitch * size
            long_ = i % 2 == 0
            xs = [x0, x1]
            if shoulder:  # Every other block reaches down the side.
                far = 1.045 if long_ else 1.0
                xs = [math.copysign(far, x0), x1] if abs(x0) > .9 else [x0, math.copysign(far, x1)]
            outline = [(xs[0], -1), (xs[0], .55), (xs[0] * .75 + xs[1] * .25, 1), (xs[1], 1), (xs[1], -.55), (xs[1] * .75 + xs[0] * .25, -1)]
            rows = []
            for level, shrink in ((0, 1.0), (.72, .93), (1.0, .80)):
                loop = []
                for a, b in outline:
                    mid = (xs[0] + xs[1]) / 2
                    x = mid + (a - mid) * (1 - (1 - shrink) * .7)
                    edge = smooth(.80, 1.05, abs(a))
                    low = base * (1 - edge * .115)
                    high = r * (1 - edge * .070)
                    loop.append(P(x * w, low + (high - low) * level, t + half * b * shrink + skew * a * half * 1.6))
                rows.append(loop)
            centre = sum(rows[0]) / 6
            m.loft("tread", rows, lambda c: c - centre * .985, closed=True, crease=30)
            top = np.array(rows[-1])
            nn = np.cross(top[1] - top[0], top[2] - top[0])
            m.add("tread", top, [tuple(range(6))] if nn @ centre > 0 else [tuple(range(6))[::-1]], crease=30)
            if shoulder and long_:
                sx = math.copysign(1, x0)
                q = [P(sx * (w * 1.0 + d), rad, t + half * k * .62) for d, rad, k in ((.000, r * .835, -1), (.000, r * .835, 1), (.004, r * .900, 1.15), (.004, r * .900, -1.15))]
                q2 = [p + V(sx * .006, 0, 0) for p in q]
                m.loft("tyre", [q, q2], lambda c, q=q: c - sum(q) / 4, closed=True, crease=30)
                nn = np.cross(q2[1] - q2[0], q2[2] - q2[0])
                m.add("tyre", q2, [(0, 1, 2, 3)] if nn[0] * sx > 0 else [(3, 2, 1, 0)], crease=30)


def wheel(name, r, w, rim, holes, dark):
    """Outer face towards +X, origin at the hub. A tyre on a pressed steel rim."""
    m = Model(WHEEL_SLOTS)
    n = 72
    tyre(m, r, w, rim)
    # Rim: flange, well, and a dished disc with holes punched through it.
    m.turned("rim", [(-w * .84, rim + .008), (-w * .92, rim + .010), (-w * .93, rim), (-w * .80, rim - .012), (-w * .30, rim - .030), (w * .10, rim - .034), (w * .62, rim - .026), (w * .82, rim - .014), (w * .925, rim - .004), (w * .955, rim + .006), (w * .945, rim + .013), (w * .905, rim + .012)][::-1], (0, 0, 0), X, n, crease=45)
    face = spline([0, .045, .060, .095, .125, rim - .075, rim - .040, rim - .028], [w * .42, w * .42, w * .40, w * .40, w * .53, w * .47, w * .34, w * .20])
    disc = lambda a, b: (face(np.hypot(a, b)), a, b)
    if holes == "round":
        cuts = [circle(.0270, 20, (math.cos(t) * .162, math.sin(t) * .162)) for t in np.arange(10) / 10 * 2 * math.pi]
    else:  # Slots along the edge.
        cuts = []
        for t in np.arange(8) / 8 * 2 * math.pi:
            q = [(math.cos(t + d) * k, math.sin(t + d) * k) for k, d in ((rim * .60, -.20), (rim * .60, .20), (rim * .76, .235), (rim * .76, -.235))]
            cuts.append(fillet(q, .013, 5))
    m.panel("rim", circle(rim - .029, 72), disc, X, holes=cuts, r=.004, depth=.012, grid=.030, crease=45)
    m.turned("hole", [(-w * .25, rim - .035), (-w * .25, 0)][::-1], (0, 0, 0), X, 32)
    m.turned("chrome", [(-w * .10, rim * .66), (-w * .02, rim * .66), (-w * .02, .07)][::-1], (0, 0, 0), X, 48)  # Brake disc.
    if dark:  # A hub that can be locked by hand.
        m.turned("chrome", [(w * .38, .062), (w * .66, .058), (w * .70, .052), (w * .70, .046), (w * .98, .043), (w * 1.02, .038), (w * 1.02, .012), (w * 1.06, .010), (w * 1.06, 0)][::-1][::-1], (0, 0, 0), X, 28, crease=35)
        m.block("hole", (w * 1.03, -.004, -.030), (w * 1.05, .004, .030), .002, 1)
    else:
        m.turned("chrome", [(w * .40, .080), (w * .50, .078), (w * .66, .070), (w * .82, .054), (w * .90, .030), (w * .92, 0)], (0, 0, 0), X, 36, crease=60)
        m.turned("chrome", [(w * .945, rim + .016), (w * .985, rim + .010), (w * .990, rim - .004), (w * .950, rim - .018), (w * .82, rim - .024)], (0, 0, 0), X, n, crease=60)
    k = 6
    for i in range(k):
        t = 2 * math.pi * (i + .5) / k
        m.bolt((w * .40, math.sin(t) * .0915, math.cos(t) * .0915), X, .0115)
        m.turned("chrome", [(0, .0055), (.020, .0055), (.022, 0)], (w * .40, math.sin(t) * .0915, math.cos(t) * .0915), X, 8)
    t = .4
    m.tube("hole", [(w * .60, math.sin(t) * (rim - .036), math.cos(t) * (rim - .036)), (w * .82, math.sin(t) * (rim - .050), math.cos(t) * (rim - .050))], .0045, 8)
    m.write(name, ground=-9, reach=.25)


def rim(m, r, w, rim_, disc, cuts, deep=.012, start=0.0):
    """The rim of a wheel, with a disc in it: `disc` = how far out it lies at each distance from the hub."""
    m.turned("rim", [(-w * .84, rim_ + .008), (-w * .92, rim_ + .010), (-w * .93, rim_), (-w * .80, rim_ - .012), (-w * .30, rim_ - .030), (w * .10, rim_ - .034), (w * .62, rim_ - .026), (w * .82, rim_ - .014), (w * .925, rim_ - .004), (w * .955, rim_ + .006), (w * .945, rim_ + .013), (w * .905, rim_ + .012)][::-1], (0, 0, 0), X, 72, crease=45)
    m.panel("rim", circle(rim_ - .029, 72), lambda a, b: (disc(np.hypot(a, b)), a, b), X, holes=cuts, r=.004, depth=deep, grid=.026, crease=45)
    m.turned("hole", [(-w * .25, rim_ - .035), (-w * .25, 0)][::-1], (0, 0, 0), X, 32)
    m.turned("chrome", [(-w * .10, rim_ * .66), (-w * .02, rim_ * .66), (-w * .02, .07)][::-1], (0, 0, 0), X, 48)
    m.tube("hole", [(w * .60, math.sin(.4) * (rim_ - .036), math.cos(.4) * (rim_ - .036)), (w * .82, math.sin(.4) * (rim_ - .050), math.cos(.4) * (rim_ - .050))], .0045, 8)


def around(count, far, start=0.0):
    return [(math.cos(t) * far, math.sin(t) * far) for t in start + np.arange(count) / count * 2 * math.pi]


def wheel_homesteader():
    """Narrow, with a chrome cap and a ring round a painted steel rim."""
    m, r, w, q = Model(WHEEL_SLOTS), .39, .112, .205
    tyre(m, r, w, q, 34)
    face = spline([0, .06, .105, .130, q - .060, q - .036, q - .028], [w * .45, w * .45, w * .42, w * .56, w * .46, w * .30, w * .18])
    rim(m, r, w, q, face, [fillet([(math.cos(t + d) * k, math.sin(t + d) * k) for k, d in ((.143, -.17), (.143, .17), (.160, .16), (.160, -.16))], .007, 4) for t in np.arange(12) / 12 * 2 * math.pi])
    m.turned("chrome", [(w * .44, .122), (w * .56, .124), (w * .66, .119), (w * .78, .104), (w * .90, .078), (w * .96, .050), (w * .955, .046), (w * 1.02, .038), (w * 1.05, .020), (w * 1.055, 0)], (0, 0, 0), X, 48, crease=50)
    m.turned("chrome", [(w * .945, q + .015), (w * .990, q + .009), (w * .995, q - .006), (w * .95, q - .020), (w * .70, q - .034), (w * .66, q - .036)], (0, 0, 0), X, 72, crease=60)
    m.write("wheel_homesteader", ground=-9, reach=.25)


def wheel_roustabout(name, twin):
    """Steel wheels with eight round holes. The front ones bulge outwards; the rear ones are twins, and hollow."""
    m, r, w, q = Model(WHEEL_SLOTS), .45, .118, .220
    if twin:
        for far in (-.138, .138):
            one = Model(WHEEL_SLOTS)
            tyre(one, r, w, q, 32)
            m.parts += [(mat, v + (far, 0, 0), f, crease, dark) for mat, v, f, crease, dark in one.parts]
        face = spline([0, .075, .105, .165, q - .034, q - .028], [.012, .012, .018, .042, .105, .125])
        one = Model(WHEEL_SLOTS)
        rim(one, r, w, q, lambda d: face(d) - .138, [circle(.020, 18, c) for c in around(8, .150)])
        m.parts += [(mat, v + (.138, 0, 0), f, crease, dark) for mat, v, f, crease, dark in one.parts if mat != "hole" or v[:, 0].mean() > 0]
        m.turned("hole", [(-.02, q - .035), (-.02, 0)][::-1], (0, 0, 0), X, 32)
        base = .012
        hub = [(base, .078), (.050, .076), (.105, .070), (.125, .066), (.170, .062), (.180, .054), (.180, 0)]
    else:
        tyre(m, r, w, q, 32)
        face = spline([0, .080, .105, .165, q - .034, q - .028], [w * 1.02, w * 1.02, w * .96, w * .60, w * .22, w * .16])
        rim(m, r, w, q, face, [circle(.020, 18, c) for c in around(8, .150)])
        base = w * 1.02
        hub = [(base, .066), (base + .030, .064), (base + .038, .056), (base + .060, .050), (base + .066, .042), (base + .066, 0)]
    m.turned("chrome", hub, (0, 0, 0), X, 36, crease=40)
    for y, z in around(8, .0955, .2):
        m.bolt((base, y, z), X, .0125)
        m.turned("chrome", [(0, .006), (.026, .006), (.028, 0)], (base, y, z), X, 8)
    m.turned("chrome", [(0, .012), (.006, .010), (.007, 0)], (hub[-1][0], 0, 0), X, 6, crease=25)
    m.write(name, ground=-9, reach=.25)


def wheel_jackrabbit():
    """Wide desert tyres, clamped to a cast wheel by a ring with two dozen bolts."""
    m, r, w, q = Model(WHEEL_SLOTS), .49, .165, .225
    tyre(m, r, w, q, 26)
    face = spline([0, .070, .100, q - .070, q - .040, q - .028], [w * .50, w * .50, w * .44, w * .34, w * .26, w * .20])
    cuts = []
    for t in np.arange(8) / 8 * 2 * math.pi:  # Openings that become wider outwards leave eight tapered spokes.
        cuts.append(fillet([(math.cos(t + d) * k, math.sin(t + d) * k) for k, d in ((.100, -.16), (.100, .16), (.178, .285), (.184, 0), (.178, -.285))], (.012, .012, .016, .02, .016), 5))
    rim(m, r, w, q, face, cuts, .034)
    m.turned("chrome", [(w * .93, q - .030), (w * .99, q - .028), (w * 1.035, q - .020), (w * 1.05, q - .006), (w * 1.05, q + .022), (w * 1.02, q + .034), (w * .96, q + .036)][::-1], (0, 0, 0), X, 72, crease=40)
    for y, z in around(24, q + .008):
        m.bolt((w * 1.048, y, z), X, .0068)
    for y, z in around(12, q - .020, .13):
        m.turned("hole", [(0, .006), (.0008, 0)], (w * 1.036, y, z), X, 10)
    m.turned("chrome", [(w * .48, .058), (w * .72, .056), (w * .76, .050), (w * .76, .040), (w * .95, .037), (w * .98, .030), (w * .98, 0)], (0, 0, 0), X, 32, crease=35)
    for y, z in around(6, .076, .3):
        m.bolt((w * .49, y, z), X, .0115)
        m.turned("chrome", [(0, .006), (.022, .006), (.024, 0)], (w * .49, y, z), X, 8)
    m.write("wheel_jackrabbit", ground=-9, reach=.25)


def rear_axle():
    """A live axle with its springs, centred between the rear hubs. It moves with them."""
    m = Model(("steel",))
    m.slots = ("chassis",)
    m.turned("chassis", [(-.70, 0), (-.70, .050), (-.24, .054), (-.17, .080), (-.12, .135), (-.04, .158), (.06, .158), (.13, .130), (.17, .078), (.24, .054), (.70, .050), (.70, 0)][::-1], (0, 0, 0), X, 28, crease=45)
    m.turned("chassis", [(0, .150), (.020, .148), (.034, .125), (.060, .060), (.062, 0)], (0, 0, .125), Z, 28)
    for t in np.arange(10) / 10 * 2 * math.pi:
        m.bolt((math.cos(t) * .132, math.sin(t) * .132, .146), Z, .007, "chassis")
    m.turned("chassis", [(0, .062), (.10, .055), (.13, .046), (.20, .044), (.20, 0)], (0, .02, -.12), -Z, 20)
    leaf_spring(m, .53, .10, 0, .56, .062, 5)
    for x in (.63,):
        m.turned("chassis", [(-.02, .115), (.05, .115), (.06, .095), (.06, 0)], (x, 0, 0), X, 28, mirror=True)
    m.write("rear_axle", ground=-9, reach=.5)


def rear_axle_jackrabbit():
    """A wide axle without leaf springs: a housing with a truss over it, held by the arms and dampers of the truck."""
    m = Model(("chassis",))
    m.turned("chassis", [(-.80, 0), (-.80, .046), (-.26, .050), (-.18, .085), (-.12, .150), (-.04, .172), (.06, .172), (.13, .145), (.18, .084), (.26, .050), (.80, .046), (.80, 0)][::-1], (0, 0, 0), X, 28, crease=45)
    m.turned("chassis", [(0, .162), (.022, .160), (.040, .130), (.070, .060), (.072, 0)], (0, 0, .13), Z, 28)
    for t in np.arange(12) / 12 * 2 * math.pi:
        m.bolt((math.cos(t) * .144, math.sin(t) * .144, .153), Z, .007, "chassis")
    m.turned("chassis", [(0, .066), (.10, .058), (.14, .048), (.22, .046), (.22, 0)], (0, .02, -.13), -Z, 20)
    m.tube("chassis", bent([(-.66, .05, 0), (-.36, .185, 0), (.36, .185, 0), (.66, .05, 0)], .08, 6), .018, 12, 0)
    for x in (.14, .30, .46):
        m.tube("chassis", [(x, .04, 0), (x - .06, .175, 0)], .012, 8, mirror=True)
    m.turned("chassis", [(-.03, .125), (.05, .125), (.06, .100), (.06, 0)], (.72, 0, 0), X, 28, mirror=True)
    m.write("rear_axle_jackrabbit", ground=-9, reach=.5)


def wheels():
    wheel("wheel_classic", .42, .150, .232, "slots", False)
    wheel("wheel_rancher", .47, .150, .258, "round", True)
    rear_axle()


if __name__ == "__main__":
    from truck_homesteader import homesteader
    from truck_jackrabbit import jackrabbit
    from truck_roustabout import roustabout

    WORK = {"classic": classic, "rancher": rancher, "wheels": wheels, "homesteader": homesteader, "roustabout": roustabout, "jackrabbit": jackrabbit,
            "wheel_homesteader": wheel_homesteader, "wheel_jackrabbit": lambda: (wheel_jackrabbit(), rear_axle_jackrabbit()),
            "wheels_roustabout": lambda: (wheel_roustabout("wheel_roustabout", False), wheel_roustabout("wheel_roustabout_twin", True))}
    for name in sys.argv[1:] or WORK:
        WORK[name]()
