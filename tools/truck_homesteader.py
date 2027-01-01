"""The Homesteader: a small farm truck from the middle of the last century. Round fenders that stand away from a narrow hood,
running boards, a sun visor, and a narrow bed with a plank floor and wooden racks."""
import math

import numpy as np
from shapely.geometry import Polygon

from generate_trucks import (GAP, SLOTS, Greenhouse, cabin, damper, door_mirror, frame, grown, leaf_spring, lens_block, loop3, plate,
                             round_ends, round_lamp, spline, turn_x, turn_z, well, wheels_around, window, wiper)
from truck_kit import Model, V, X, Y, Z, bent, circle, fillet, lines, rounded, smooth, unit

NOSE, TAIL, HUB, ZF, ZR = -2.32, 2.26, .39, -1.50, 1.42
OPEN = .475  # Radius of the wheel openings.
BELT = 1.27


def cut(shape, *others):
    q = Polygon(shape).buffer(0)
    for o in others:
        q = q.difference(o)
    return list(max(q.geoms, key=lambda g: g.area).exterior.coords[:-1]) if q.geom_type != "Polygon" else list(q.exterior.coords[:-1])


class Fender:
    """A round fender. Its skin runs from the lower edge up the side, over the crown and down to the body beside it."""

    def __init__(self, z0, r0, z1, r1, wide, high, inner, ry, drop=.05, tuck=.05):
        self.ends = (z0, r0, z1, r1)
        self.wide, self.high, self.inner, self.ry, self.drop, self.tuck = wide, high, inner, ry, drop, tuck

    def shape(self, a):
        z, inn = round_ends(a, *self.ends)
        W, H, I = self.wide(z) - inn * .72, self.high(z) - inn * .62, self.inner(z)
        crown = I + (W - I) * .52
        rx, y0 = W - crown, H - self.ry
        arc = math.pi / 2 * np.sqrt((rx * rx + self.ry ** 2) / 2)
        return z, W, H, I, crown, rx, y0, arc

    def top(self, a):
        """How far the skin reaches: where it meets the body."""
        _, _, _, I, crown, _, y0, arc = self.shape(np.asarray(a, float))
        return y0 + arc + crown - I

    def at_height(self, a, y):
        """The place on the skin that lies at height y."""
        *_, y0, arc = self.shape(np.asarray(a, float))
        t = np.arcsin(np.clip((y - y0) / self.ry, 0, 1))
        return np.where(y > y0, y0 + t / (math.pi / 2) * arc, y)

    def skin(self, lift=0.0):
        def at(a, v):
            a, v = np.broadcast_arrays(np.asarray(a, float), np.asarray(v, float))
            z, W, H, I, crown, rx, y0, arc = self.shape(a)
            t = np.clip((v - y0) / arc, 0, 1) * math.pi / 2
            over = np.maximum(v - y0 - arc, 0)
            x = W - rx * (1 - np.cos(t)) - over - self.tuck * (np.maximum(y0 - v, 0) / .4) ** 2
            y = np.minimum(v, y0) + self.ry * np.sin(t) - self.drop * (over / np.maximum(crown - I, .02)) ** 2
            return x + lift * np.cos(t), y + lift * np.sin(t), z
        return at


def wheel_opening(f, hz, r=OPEN, n=46, down=.0):
    pts = [(hz + math.cos(t) * r, HUB + math.sin(t) * r) for t in np.linspace(-down, math.pi + down, n)]
    return [(z, float(f.at_height(z, y))) for z, y in pts]


def fender(m, f, hz, a0, a1, low):
    """The skin with the opening for the wheel cut out of it, a rolled lip round it, and the dark well inside."""
    a = np.linspace(a0, a1, 40)
    outline = [(q, float(low(q))) for q in a] + [(q, float(f.top(q))) for q in a[::-1]]
    hole = wheel_opening(f, hz)
    opening = Polygon(hole + [(hz - OPEN, -.5), (hz + OPEN, -.5)])
    m.panel("paint", cut(outline, opening), f.skin(), X, r=.006, depth=.022, grid=.038, mirror=True, crease=45, back=False)
    lip = loop3([q for q in hole if low(q[0]) - .004 < q[1]], f.skin(-.004))
    m.sweep("paint", lip, circle(.0105, 8), X, mirror=True, crease=70)
    m.sweep("seam", loop3([(q, float(f.top(q))) for q in np.linspace(a0 + .03, a1 - .01, 40)], f.skin(.002)), circle(.006, 6), Y, mirror=True, crease=70)
    inner = float(f.inner(hz))
    pts = [(hz + math.cos(t) * (OPEN + .01), HUB + math.sin(t) * (OPEN + .01)) for t in np.linspace(0, math.pi, 30)]
    mid = V(0, HUB, hz)
    wide = lambda y, z: float(f.wide(z)) - .05 - .28 * smooth(.70, .95, y)
    m.loft("chassis", [[(inner - .12 + (wide(y, z) - inner + .12) * s, y - .035 * s, z) for z, y in pts] for s in np.linspace(0, 1, 5)], lambda c: (mid - c) * (0, 1, 1), mirror=True, crease=50)


def homesteader():
    m = Model(SLOTS)
    # ---- fenders: the front ones carry the lamps, the rear ones stand outside the bed
    hood_w = spline([NOSE, -2.15, -1.9, -1.4, -.86], [.33, .395, .455, .55, .655])
    front = Fender(NOSE, .30, 9, 0, spline([NOSE, -2.1, -1.8, -1.5, -1.2, -.95, -.80], [.905, .925, .945, .950, .935, .885, .840]),
                   spline([NOSE, -2.1, -1.8, -1.5, -1.2, -.95, -.80], [1.045, 1.070, 1.095, 1.100, 1.085, 1.060, 1.045]), lambda z: hood_w(z) - .012, .27)
    a0 = NOSE - .30 * (math.pi / 2 - 1)
    fender(m, front, ZF, a0 + .02, -.866, spline([a0, NOSE, -2.1, -1.0, -.86], [.62, .56, .52, .455, .455]))
    rear = Fender(.80, 0, 9, 0, spline([.80, .92, 1.10, 1.42, 1.74, 1.92, 2.04], [.79, .855, .915, .945, .915, .855, .79]),
                  spline([.80, .92, 1.10, 1.42, 1.74, 1.92, 2.04], [.60, .74, .875, .955, .875, .74, .60]), lambda z: .634 + 0 * np.asarray(z, float), .22, .015, .02)
    fender(m, rear, ZR, .815, 2.035, lambda z: .455 + 0 * np.asarray(z, float))

    # ---- the cab below the windows
    wide = spline([.44, .60, .80, 1.00, 1.15, BELT, 1.35], [.762, .794, .810, .812, .803, .787, .775])

    def side(z1, r1, lift=0.0):
        def at(a, v):
            z, inn = round_ends(a, -9, 0, z1, r1)
            return wide(v) - inn + lift, np.asarray(v, float) + 0 * z, z
        return at
    skin, corner = side(9, 0), side(.605, .15)
    door0, door1, a1 = -.855, .265, .605 + .15 * (math.pi / 2 - 1)
    m.panel("paint", fillet([(door0, .498), (door1, .498), (door1, BELT), (door0, BELT)], (.05, .07, .004, .004)), skin, X, mirror=True, grid=.05, r=.008)
    m.panel("paint", [(door1 + GAP, .47), (a1 - .002, .47), (a1 - .002, BELT), (door1 + GAP, BELT)], corner, X, mirror=True, grid=.028)
    m.panel("paint", [(-.62, .47), (.62, .47), (.62, BELT), (-.62, BELT)], lambda u, v: (u * 1.03, v, .6035 + 0 * u), Z, r=.004, depth=.01, grid=.12)
    for y in (.95, 1.08):
        m.block("paint", (-.50, y - .014, .598), (.50, y + .014, .613), .007, 3)
    m.panel("seam", [(-.86, .48), (.52, .48), (.52, BELT - .01), (-.86, BELT - .01)], side(9, 0, -.020), X, r=0, depth=0, mirror=True, grid=.2)
    m.sweep("stripe", loop3([(z, 1.232) for z in np.linspace(door0 + .012, door1 - .012, 14)], side(9, 0, .001)), rounded(.007, .006, .004, 3), X, mirror=True, crease=60)
    m.sweep("stripe", loop3([(z, 1.232) for z in np.linspace(door1 + .018, a1 - .01, 16)], side(.605, .15, .001)), rounded(.007, .006, .004, 3), X, mirror=True, crease=60)
    # Lever handles, hinges on the outside, the filler behind the door.
    x = float(wide(1.14))
    m.turned("chrome", [(0, .024), (.006, .023), (.012, .014), (.030, .012), (.036, .008), (.036, 0)], (x, 1.14, .185), X, 18, mirror=True)
    m.sweep("chrome", bent([(x + .028, 1.14, .190), (x + .034, 1.14, .12), (x + .030, 1.135, .055)], .03), rounded(.0065, .0095, .005, 3), X, mirror=True, crease=60)
    for y in (.70, 1.10):
        X0 = float(wide(y))
        m.tube("paint", [(X0 + .012, y - .042, door0 - .004), (X0 + .012, y + .042, door0 - .004)], .013, 12, mirror=True)
        m.block("paint", (X0 - .004, y - .030, door0 + .004), (X0 + .009, y + .030, door0 + .085), .005, 3, mirror=True)
    m.turned("chrome", [(0, .040), (.010, .039), (.020, .032), (.022, 0)], (float(wide(1.12)) + .001, 1.12, .40), X, 24)

    # ---- the hood: round, and rounder still at the front
    K = .66
    hi = spline([NOSE, -2.1, -1.8, -1.4, -.86], [1.165, 1.205, 1.245, 1.290, 1.328])
    valley = lambda z: .985 + .03 * smooth(-2.2, -1.2, z)

    def hood(lift=0.0):
        def at(u, a):
            u, a = np.broadcast_arrays(np.asarray(u, float), np.asarray(a, float))
            z, inn = round_ends(a, NOSE + .045, .24, 9, 0)
            t = np.clip(u / K, -math.pi / 2, math.pi / 2)
            w, h, low = hood_w(z) - inn * .30 + lift, hi(z) - inn * .74 + lift, valley(z) - inn * .28
            s, c = np.sin(t), np.cos(t)
            return w * np.sign(s) * np.abs(s) ** .72, low + (h - low) * np.abs(c) ** .92, z
        return at
    b0 = NOSE + .045 - .24 * (math.pi / 2 - 1)
    e = K * math.pi / 2 - .002
    m.panel("paint", [(-e, b0 + .03), (e, b0 + .03), (e, -.905), (-e, -.905)], hood(), Y, r=.006, depth=.025, grid=.032, crease=50)
    ridge = loop3([(0, q) for q in np.linspace(b0 + .06, -.92, 40)], hood(.0015))
    m.sweep("chrome", ridge, [(-.011, -.004), (.011, -.004), (.006, .006), (0, .009), (-.006, .006)], Y, crease=50)
    tip = loop3([(0, b0 + .14)], hood())[0]
    m.sweep("chrome", [tip + V(0, .004, -.055), tip + V(0, .018, -.02), tip + V(0, .034, .05), tip + V(0, .036, .15), tip + V(0, .030, .27)], circle(.017, 12), Y, crease=60, scale=[.25, .9, 1.0, .7, .15])
    for k in range(3):  # Three chrome bars on each flank, over the louvres.
        q = [(K * 1.18 - k * .070, z) for z in np.linspace(-1.62 + k * .05, -1.06, 14)]
        m.sweep("chrome", loop3(q, hood(.003)), rounded(.0075, .0055, .004, 3), unit((1, .5, 0)), mirror=True, crease=60)
        for z in np.linspace(-1.56 + k * .05, -1.12, 7):
            p = loop3([(K * 1.18 - k * .070 - .030, z)], hood(.001))[0]
            m.block("seam", p - V(.004, .016, .022), p + V(.003, .016, .022), .003, 1, turn_z(.35), mirror=True)
    # The cowl in front of the windshield.
    m.panel("paint", [(-e, -.897), (e, -.897), (e, -.80), (-e, -.80)], hood(), Y, holes=[rounded(.20, .020, .012, 4, (0, -.852))], r=.005, depth=.02, grid=.035, crease=50)
    p = loop3([(0, -.852)], hood())[0]
    m.block("seam", p - V(.20, .020, .022), p + V(.20, -.012, .022), .001, 1)
    for x_ in np.arange(-.18, .19, .024):
        m.block("chrome", (x_ - .0025, p[1] - .013, -.870), (x_ + .0025, p[1] - .0015 - .10 * x_ * x_, -.834), .001, 1)
    m.panel("paint", [(-.80, .90), (.80, .90), (.795, BELT + .002), (-.795, BELT + .002)], lambda u, v: (u, v, -.862 + .02 * smooth(.6, .8, np.abs(u))), -Z, r=.004, depth=.012, grid=.05)

    # ---- the face: an oval mouth full of upright chrome bars, with a rib in the middle that carries on up the hood
    zg = NOSE + .105
    bow = lambda x, d=0.0: zg + .16 * np.minimum((np.asarray(x, float) / .60) ** 2, 1.2) - d
    mouth = [(x, y) for x, y in rounded(.440, .175, .165, 10, (0, .765))]
    m.panel("paint", fillet([(-.86, .500), (.86, .500), (.86, .90), (.60, 1.045), (.40, 1.085), (-.40, 1.085), (-.60, 1.045), (-.86, .90)], .05), lambda u, v: (u, v, bow(u) - .030 * smooth(1.0, 1.085, v) * smooth(.45, .2, np.abs(u))), -Z, holes=[mouth], r=.012, depth=.05, grid=.04)
    m.sweep("chrome", [V(a, b, bow(a, .004)) for a, b in grown(mouth, -.006)], [(-.018, -.008), (.020, -.008), (.018, .008), (.007, .019), (-.008, .016)], -Z, closed=True, crease=50)
    for i in range(-7, 8):
        x_ = i * .056
        tall = .172 * math.sqrt(max(1 - max(abs(x_) - .275, 0) ** 2 / .172 ** 2, .01))
        q = [V(x_, .765 + t * tall, bow(x_, .030 - .034 * t * t)) for t in np.linspace(-1, 1, 11)]
        fat = 1.7 if i == 0 else 1.0
        m.sweep("chrome", q, [(-.011 * fat, -.012), (-.009 * fat, .004), (-.004 * fat, .011 * fat), (.004 * fat, .011 * fat), (.009 * fat, .004), (.011 * fat, -.012)], -Z, crease=50)
    m.block("seam", (-.46, .56, zg + .125), (.46, .97, zg + .130), .001, 1)
    for y in np.arange(.590, .945, .015):
        m.block("chassis", (-.42, y, zg + .100), (.42, y + .003, zg + .126), 0)
    for k in range(3):  # Short slots below it let more air in.
        m.block("seam", (-.17, .535 + k * .018, zg - .002), (.17, .544 + k * .018, zg + .02), .003, 1)

    # ---- lamps in the fenders
    c = V(.690, .888, NOSE - .010)
    m.turned("paint", [(-.20, .112), (-.02, .114), (.012, .110), (.016, .100)][::1], c, -Z, 36, mirror=True)
    round_lamp(m, c + V(0, 0, -.012), .096)
    c = V(.632, .640, float(bow(.632)) - .004)
    m.turned("chrome", [(-.07, .044), (.004, .046), (.010, .042), (.010, .036)], c, -Z, 26, mirror=True)
    m.turned("amber", [(.006, .037), (.018, .030), (.026, .014), (.027, 0)], c, -Z, 24, mirror=True)

    # ---- bumpers: a chrome blade with two horns each
    for z, s, yb in ((NOSE - .125, -1, .505), (TAIL + .135, 1, .525)):
        path = bent([(-.935, yb, z - s * .34), (-.93, yb, z - s * .16), (-.66, yb, z - s * .02), (0, yb, z + s * .030), (.66, yb, z - s * .02), (.93, yb, z - s * .16), (.935, yb, z - s * .34)], .18, 8)
        prof = [(q[0], q[1]) for q in bent([(-.030, -.062, 0), (-.006, -.058, 0), (.006, -.022, 0), (.0, 0, 0), (.006, .022, 0), (-.006, .058, 0), (-.030, .062, 0)], .012, 4)]
        prof += [(-.034, .058), (-.014, .050), (-.006, 0), (-.014, -.050), (-.034, -.058)]
        m.sweep("chrome", path, [(-s * a, b) for a, b in prof], Y, crease=45)
        for x_ in (.30,):
            zz = z + s * .020
            horn = [(x_, yb - .085, zz - s * .012), (x_, yb - .05, zz + s * .016), (x_, yb + .04, zz + s * .024), (x_, yb + .115, zz + s * .012), (x_, yb + .135, zz - s * .012)]
            m.sweep("chrome", bent(horn, .04), circle(.024, 12), X, mirror=True, crease=60)
            m.block("chassis", (.36, yb - .045, z - s * .015), (.42, yb + .045, z - s * .36), .006, mirror=True)
            m.bolt((.42, yb, z + s * .016), (0, 0, s), .010, mirror=True)
    plate(m, (0, .560, NOSE - .170), (0, 0, -1), .150, .050)
    plate(m, (-.42, .700, TAIL + .060), (0, 0, 1), .150, .050)
    m.block("black", (-.45, .625, TAIL + .01), (-.39, .72, TAIL + .056), .004)

    # ---- running boards with rubber ribs; they carry on as a step before the rear fender
    m.block("black", (.655, .418, -.862), (.930, .456, .862), .012, 3, mirror=True)
    m.block("chrome", (.924, .414, -.858), (.940, .460, .858), .005, 3, mirror=True)
    for k in range(8):
        m.block("seam", (.690 + k * .029, .455, -.835), (.703 + k * .029, .4615, .835), .002, 1, mirror=True)
    for z in (-.55, .10, .70):
        m.block("chassis", (.36, .40, z - .025), (.80, .425, z + .025), .004, mirror=True)
    m.panel("paint", [(-.86, .452), (.86, .452), (.86, .512), (-.86, .512)], lambda u, v: (.752 - .4 * (.512 - v), v, u), X, r=0, depth=0, grid=.3, mirror=True)

    # ---- windows, roof and visor, in the second colour
    g = Greenhouse(BELT, 1.835, .784, .672, -.812, -.520, .600, .500, .105, .024)
    door_top = fillet(g.inside("right", .025, .905, -.02, .915), (0, 0, .06, .07))
    hole = fillet(g.inside("right", .100, .835, .050, .835), (.035, .035, .08, .085))
    m.panel("stripe", cut(g.outline("right"), Polygon(grown(door_top, GAP))), g.surface("right"), X, r=.004, depth=.016, grid=.05, mirror=True)
    m.panel("stripe", door_top, g.surface("right", .003), X, holes=[hole], r=.007, depth=.03, grid=.045, mirror=True)
    window(m, g, "right", hole, .003, mirror=True)
    a, b = g.inside("right", .30, .31, .055, .85)[0], g.inside("right", .305, .32, .05, .835)[3]
    m.sweep("chrome", loop3([a, b], g.surface("right", .001)), rounded(.008, .007, .004, 3), g.way("right"), mirror=True)
    m.panel("seam", g.inside("right", .0, .97, .02, .96), g.surface("right", -.020), X, holes=[grown(hole, .004)], r=0, depth=0, grid=.3, mirror=True)
    m.sweep("seam", loop3(g.inside("right", .03, .90, .012, .5)[:2], g.surface("right", .005)), rounded(.009, .009, .005, 3), g.way("right"), mirror=True, crease=60)
    shield = fillet(g.inside("front", .025, .975, .075, .930), .085)
    m.panel("stripe", g.outline("front"), g.surface("front"), -Z, holes=[shield], r=.004, depth=.012, grid=.05)
    window(m, g, "front", shield, 0, "chrome", wide=.018)
    a, b = g.inside("front", .5, .5, .070, .94)[0], g.inside("front", .5, .5, .070, .935)[3]
    m.sweep("chrome", loop3([a, b], g.surface("front", .002)), rounded(.012, .008, .005, 3), g.way("front"), crease=60)
    back = fillet(g.inside("back", .16, .84, .22, .80), .085)
    m.panel("stripe", g.outline("back"), g.surface("back"), Z, holes=[back], r=.004, depth=.012, grid=.05)
    window(m, g, "back", back, 0, "chrome", wide=.016)
    g.posts(m, "stripe")
    roof = rounded(.690, .530, .150, 10, (0, -.010))
    m.panel("stripe", roof, lambda u, v: (u, 1.950 - .070 * np.abs(u / .69) ** 2.4 - .055 * np.abs((v + .01) / .53) ** 2.4, v), Y, r=.050, depth=.10, grid=.036, steps=7, crease=50)
    gutter = bent([(.690, 1.828, -.50), (.700, 1.838, -.42), (.700, 1.838, .36), (.688, 1.826, .45)], .06)
    m.sweep("stripe", gutter, [(-.012, -.004), (.010, -.004), (.014, .002), (.013, .011), (.009, .011), (.008, .002), (-.012, .002)], Y, mirror=True, crease=45)
    m.block("interior", (-.655, 1.805, -.51), (.655, 1.826, .475), .01)
    # The visor: two sheets with a strip where they meet.
    shade = lambda u, v, d=0.0: (u, 1.880 - .050 * (u / .66) ** 2 - .36 * (v + .50) * -1 * .55 - .10 * smooth(.45, .66, np.abs(u)) - d, v - .06 * (1 - (u / .66) ** 2))
    m.panel("stripe", fillet([(-.655, -.735), (.655, -.735), (.640, -.500), (-.640, -.500)], (.09, .09, .01, .01)), lambda u, v: shade(u, v), Y, r=.004, depth=.006, grid=.05)
    m.panel("black", fillet([(-.650, -.730), (.650, -.730), (.636, -.505), (-.636, -.505)], (.09, .09, .01, .01)), lambda u, v: shade(u, v, .008), -Y, r=0, depth=0, grid=.08)
    m.sweep("chrome", loop3([(0, v) for v in np.linspace(-.738, -.51, 8)], lambda u, v: shade(u, v, -.002)), rounded(.012, .004, .003, 3), Y, crease=60)
    for x_ in (.42,):
        m.tube("chrome", [np.array(shade(x_, -.70, .008)), g.surface("front", .01)(*g.inside("front", .86, .86, .95, .95)[0])], .005, 8, mirror=True)
    cabin(m, .715, .735, BELT - .012, -.80, .575, -.335, (-.335, 1.300, -.330), .62, .850, .115, 1.845, (-.49, -.80))
    m.cushion("seat", (-.16, .855, -.155), (.16, .985, .335), .016, .04, turn_x(.10))
    m.cushion("seat", (-.16, .96, .285), (.16, 1.50, .400), .018, .04, turn_x(.20), V(0, .95, .335))
    P = lambda u, v: loop3([g.inside("front", u, u, v, v)[0]], g.surface("front", .004))[0]
    for p_, b0_, b1_ in ((.26, .08, .44), (.74, .56, .92)):
        wiper(m, P(p_, -.02), P((b0_ + b1_) / 2, .20), P(b0_ + .03, .15), P(b1_ - .02, .235), g.way("front"))
    # Round mirrors on long arms.
    c = V(.985, 1.395, -.700)
    m.tube("chrome", bent([(.795, 1.235, -.775), (.90, 1.255, -.775), c + V(0, -.02, -.012)], .06), .0075, 10, 0, mirror=True)
    m.block("chrome", (.780, 1.205, -.800), (.798, 1.265, -.750), .005, mirror=True)
    m.turned("chrome", [(-.030, 0), (-.028, .030), (-.012, .066), (.002, .070), (.004, .066)][::-1], c, Z, 30, mirror=True)
    m.turned("mirror", [(.002, .066), (.0035, 0)], c, Z, 30, mirror=True)

    # ---- the bed: pressed sides, planks with steel strips between them, wooden racks
    b0, b1, half, floor, rim = .700, 2.225, .615, .800, 1.165
    dent = lambda u, v: .010 * smooth(0, .025, np.minimum(np.minimum(v - .86, 1.095 - v), np.minimum(u - b0 - .07, b1 - .07 - u)))
    m.panel("paint", [(b0, .700), (b1, .700), (b1, rim), (b0, rim)], lambda u, v: (half + .008 - dent(u, v), v, u), X, r=.005, depth=.02, grid=(lines(b0, b1, .1, (b0 + .06, b0 + .10, .008), (b1 - .10, b1 - .06, .008)), lines(.70, rim, .06, (.855, .89, .007), (1.065, 1.10, .007))), mirror=True)
    m.panel("paint", [(b0, floor), (b1, floor), (b1, rim), (b0, rim)], lambda u, v: (half - .012, v, u), -X, r=0, depth=0, grid=.2, mirror=True)
    m.tube("paint", [(half - .002, rim + .008, b0 - .010), (half - .002, rim + .008, b1 + .012)], .024, 14, mirror=True)
    m.panel("paint", [(-half, .700), (half, .700), (half, rim + .02), (-half, rim + .02)], lambda u, v: (u, v, b0 + .002 + 0 * u), -Z, r=.005, depth=.02, grid=.15)
    m.panel("paint", [(-half, floor), (half, floor), (half, rim + .02), (-half, rim + .02)], lambda u, v: (u, v, b0 + .024 + 0 * u), Z, r=0, depth=0, grid=.2)
    m.tube("paint", [(-half, rim + .020, b0 + .012), (half, rim + .020, b0 + .012)], .018, 12)
    n = 8
    for k in range(n):
        x0, x1 = -half + .014 + k * (2 * half - .028) / n, -half + .014 + (k + 1) * (2 * half - .028) / n
        m.block("bed", (x0 + .004, floor - .022, b0 + .03), (x1 - .004, floor, b1 - .035), .004, 2)
        if k:
            m.block("chrome", (x0 - .013, floor - .004, b0 + .03), (x0 + .013, floor + .0035, b1 - .035), .002, 1)
            for z in np.arange(b0 + .12, b1 - .05, .30):
                m.turned("chrome", [(0, .007), (.003, .006), (.004, 0)], (x0, floor + .0035, z), Y, 8)
    m.block("chassis", (-half, floor - .045, b0 + .02), (half, floor - .024, b1 - .03), .004)
    for z in (.95, 1.42, 1.90):
        m.block("chassis", (-half + .02, floor - .115, z - .03), (half - .02, floor - .04, z + .03), .006)
    for z in (b0 + .10, 1.46, b1 - .10):  # Stake pockets and stakes.
        m.block("paint", (half + .004, .90, z - .030), (half + .030, rim + .012, z + .030), .006, mirror=True)
        m.block("black", (half - .012, rim - .02, z - .020), (half + .012, 1.585, z + .020), .004, mirror=True)
        for y in (1.300, 1.372, 1.476, 1.548):
            m.bolt((half + .013, y, z), X, .007, "chrome", mirror=True)
    for y in (1.285, 1.460):
        m.block("bed", (half - .034, y, b0 + .02), (half - .012, y + .115, b1 - .01), .006, 2, mirror=True)
        m.block("bed", (-half + .035, y, b0 + .018), (half - .035, y + .115, b0 + .040), .006, 2)
    # Tailgate with its chains, and round lamps beside it.
    pressed = lambda u, v: .012 * smooth(0, .022, np.minimum(.50 - np.abs(u), np.minimum(v - .845, 1.105 - v)))
    m.panel("paint", fillet([(-.598, .775), (.598, .775), (.598, rim), (-.598, rim)], .015), lambda u, v: (u, v, TAIL - .012 - pressed(u, v)), Z, r=.006, depth=.024, grid=(lines(-.60, .60, .12, (-.505, -.47, .007), (.47, .505, .007)), lines(.77, rim, .06, (.84, .875, .007), (1.075, 1.11, .007))))
    m.panel("paint", [(-.598, .80), (.598, .80), (.598, rim), (-.598, rim)], lambda u, v: (u, v, TAIL - .036 + 0 * u), -Z, r=0, depth=0, grid=.2)
    m.tube("paint", [(-.598, rim + .008, TAIL - .024), (.598, rim + .008, TAIL - .024)], .020, 14)
    m.panel("paint", [(-half - .005, .66), (half + .005, .66), (half + .005, .768), (-half - .005, .768)], lambda u, v: (u, v, TAIL - .012 + 0 * u), Z, r=.005, depth=.03, grid=.15)
    m.block("paint", (half - .014, .70, b1 - .02), (half + .034, rim + .02, TAIL + .002), .007, 3, mirror=True)
    for s in (1,):  # The chains hang in a bow from the posts to the gate.
        q = [V(half + .036, 1.120, TAIL - .055), V(half + .045, 1.020, TAIL + .010), V(half + .02, .985, TAIL + .032), V(.575, 1.055, TAIL + .010)]
        chain = bent(q, .10, 8)
        for i in range(0, len(chain) - 1):
            for t in (0, .5):
                p = chain[i] * (1 - t) + chain[i + 1] * t
                m.turned("chrome", [(-.0045, .0065), (0, .0088), (.0045, .0065)], p, unit(chain[i + 1] - chain[i]) if i % 2 else X, 8, mirror=True, crease=70)
        m.block("chrome", (.555, 1.030, TAIL - .012), (.590, 1.075, TAIL + .006), .005, 3, mirror=True)
    for y, rad, lens in ((.985, .052, "tail"), (.865, .036, "reverse")):
        c = V(.735, y, TAIL - .01)
        m.turned("black", [(-.075, 0), (-.070, rad * .55), (-.035, rad * .95), (.0, rad * 1.02)][::-1], c, Z, 24, mirror=True)
        m.turned("chrome", [(-.006, rad * 1.02), (.006, rad * 1.07), (.012, rad * 1.02), (.010, rad * .92)], c, Z, 28, mirror=True)
        m.turned(lens, [(.007, rad * .93), (.017, rad * .72), (.023, rad * .38), (.025, 0)], c, Z, 24, mirror=True)
    m.tube("black", [(half + .02, .925, TAIL - .05), (.735, .925, TAIL - .055)], .012, 10, mirror=True)
    m.tube("black", [(.735, .845, TAIL - .055), (.735, .995, TAIL - .055)], .011, 10, mirror=True)
    # A spare wheel let into the right-hand rear fender.
    c = V(.735, 1.060, .985)
    rr, w, rim_ = .335, .085, .205
    m.turned("seam", [(-w * .8, rim_), (-w, rim_ * 1.15), (-w * .98, rr * .88), (-w * .72, rr * .985), (0, rr), (w * .72, rr * .985), (w * .98, rr * .88), (w, rim_ * 1.15), (w * .8, rim_)][::-1], c, X, 48)
    for i in range(34):
        a = i / 34 * 2 * math.pi
        for lane in (-.45, .45):
            q = c + V(w * lane, math.sin(a + lane * .1) * (rr + .001), math.cos(a + lane * .1) * (rr + .001))
            m.block("seam", q - (w * .34, .006, .018), q + (w * .34, .006, .018), .002, 1, np.array(((1, 0, 0), (0, math.sin(a), math.cos(a)), (0, -math.cos(a), math.sin(a)))).T)
    m.turned("stripe", [(-w * .3, 0), (-w * .3, .06), (w * .12, .085), (w * .22, rim_ * .66), (-w * .05, rim_ * .84), (w * .5, rim_ * .94), (w * .82, rim_), (w * .82, rim_ * 1.05)][::-1], c, X, 40)
    m.turned("chrome", [(w * .10, .085), (w * .55, .078), (w * .85, .055), (w * 1.0, .025), (w * 1.02, 0)], c, X, 30, crease=60)
    m.tube("black", [(half, .97, .80), (half + .06, 1.03, .82)], .014, 10)

    # ---- under it all
    frame(m, .34, .455, .575, -2.20, 2.24, [(-2.05, .52), (-.85, .50), (.30, .50), (1.0, .52), (2.18, .52)], .06, ((ZR, .10),))
    m.block("chassis", (-.66, .52, -.84), (.66, .735, .57), .02)
    m.block("chassis", (-.24, .40, -1.90), (.24, .96, -.95), .05, 3)
    m.block("chassis", (-.15, .38, -.95), (.17, .56, -.30), .05, 3)
    m.turned("chassis", [(-.80, 0), (-.80, .032), (.80, .032), (.80, 0)][::-1], (0, .445, .50), (0, -.04, 1), 16)
    m.tube("chassis", bent([(.26, .42, -1.0), (.26, .385, -.2), (.30, .385, .7), (.40, .52, 1.25), (.42, .52, 1.75), (.52, .45, 2.22)], .12, 6), .022, 12, 0)
    m.turned("chassis", [(-.22, 0), (-.22, .055), (-.20, .066), (.20, .066), (.22, .055), (.22, 0)][::-1], (.28, .395, .20), Z, 20)
    leaf_spring(m, .43, .475, ZF, .48, HUB, 6)
    damper(m, (.42, .40, ZF + .13), (.40, .74, ZF + .20), .022)
    m.turned("chassis", [(-.60, 0), (-.60, .036), (-.18, .042), (-.12, .11), (.08, .12), (.13, .046), (.60, .036), (.60, 0)][::-1], (0, HUB, ZF), X, 20)
    damper(m, (.42, .40, ZR - .13), (.40, .72, ZR - .24), .022)
    m.heaviest(6)
    m.write("truck_homesteader", others=wheels_around([(s * .77, HUB, z) for s in (1, -1) for z in (ZF, ZR)], HUB, .10))
