#!/usr/bin/env python3
"""Builds the V6 that the intro looks at from close by: an old pushrod engine in its bay, and its fan and pulleys.

    python3 tools/generate_engine.py      (needs bpy, numpy, shapely, mapbox_earcut)

It is nobody's engine in particular, only one of its kind: two rows of three cylinders 60 degrees apart, a carburettor under a
round air cleaner, and a belt that drives the water pump and the alternator. Its front looks along +Z. Written are

    assets/models/engine.obj          block, heads, covers, manifolds, leads, and the alternator
    assets/models/engine_fan.obj      the fan with its pulley, around its own axis
    assets/models/engine_pulley.obj   the pulley of the crankshaft, around its own axis
    assets/models/engine_bay.obj      the bay around it
"""
import math

import numpy as np

from truck_kit import Model, V, X, Y, Z, rounded, unit

PAINT, IRON, ALU, CHROME, RUBBER, LEAD, STEEL, BAY = "paint", "iron", "alu", "chrome", "rubber", "lead", "steel", "bay"
SLOTS = [PAINT, IRON, ALU, CHROME, RUBBER, LEAD, STEEL, BAY]
CRANK = V(0, .10, 0)  # Height of the crankshaft above the sump's rail.
LEAN = math.radians(30)
CYLINDERS = (-.155, 0.0, .155)
FRONT = .265
PUMP = V(0, .335, FRONT + .085)
ALTERNATOR = V(-.215, .395, FRONT + .045)
CRANK_NOSE = V(0, .10, FRONT + .085)


def about_z(a):
    c, s = math.cos(a), math.sin(a)
    return np.array(((c, -s, 0), (s, c, 0), (0, 0, 1)))


def bank(side):
    """From a row of cylinders standing upright to where it leans. side = -1 left, 1 right."""
    m = about_z(-side * LEAN)
    return lambda *q: m @ V(*q) + CRANK, m


def engine():
    m = Model(SLOTS)
    # The block: a skirt that widens upwards, and the two rows.
    m.block(PAINT, (-.135, .02, -.27), (.135, .26, FRONT), .018, taper=lambda q: V(q[0] * (1.0 + .25 * (q[1] - .02)), q[1], q[2]))
    m.block(IRON, (-.15, -.005, -.275), (.15, .022, FRONT + .005), .004)
    m.block(PAINT, (-.115, -.15, -.25), (.115, .0, FRONT - .04), .03, taper=lambda q: V(q[0] * (.72 if q[1] < -.08 else 1), q[1], q[2]))
    for side in (-1, 1):
        at, turn = bank(side)
        origin = CRANK
        up = lambda mat, lo, hi, r=.006, **k: m.block(mat, V(*lo) + origin, V(*hi) + origin, r, turn=turn, about=origin, **k)
        up(PAINT, (-.085, .09, -.262), (.085, .285, .258), .012)
        up(PAINT, (-.098, .285, -.268), (.098, .375, .264), .010)  # The head.
        up(IRON, (-.100, .281, -.270), (.100, .2865, .266), .001)  # Its gasket.
        # The cover, with a lip, ribs along the top and the name of its kind.
        up(CHROME, (-.080, .375, -.258), (.080, .384, .254), .003)
        up(CHROME, (-.068, .380, -.246), (.068, .452, .242), .022, seg=4)
        for x in (-.040, -.027, .027, .040):
            up(CHROME, (x - .0035, .448, -.215), (x + .0035, .4575, .210), .002)
        for z in (-.18, 0.0, .18):
            for x in (-.073, .073):
                p = at(x, .388, z)
                m.bolt(p, turn @ Y, .0075, CHROME)
        # V6, in raised letters that read from the outside.
        out = side
        def letter(line, wide=.0062):
            path = [at(out * -q[1], .4535, -out * q[0]) for q in line]
            m.sweep(PAINT, path, [(-wide, -.002), (wide, -.002), (wide, .006), (-wide, .006)], turn @ Y)
        letter([(-.084, .026), (-.070, .0), (-.058, -.024)])
        letter([(-.032, .026), (-.046, .0), (-.058, -.024)])
        letter([(.050, .026), (.038, .025), (.028, .018), (.021, .007), (.018, -.006)] + [(.0345 + .0165 * math.cos(t), -.008 + .0160 * math.sin(t)) for t in np.linspace(math.pi, 3.1 * math.pi, 20)])
        # Plugs on the outside, and their leads in a comb.
        for i, z in enumerate(CYLINDERS):
            foot, tip = at(side * .095, .318, z + .035), at(side * .150, .345, z + .035)
            m.tube(CHROME, [foot, foot * .65 + tip * .35], .0085, 8)
            m.tube(LEAD, [foot * .7 + tip * .3, tip], .0115, 10)
            high = at(side * .150, .440, z + .035)
            top = at(side * .060, .490 + .008 * i, .02 * i - .225)
            m.tube(LEAD, [tip, high, at(side * .105, .487, z * .6 - .05), top, V(side * (.022 + .012 * i), .575, -.285)], .0048, 8, bend=.055)
        # The exhaust: three pipes into one.
        for z in CYLINDERS:
            m.block(IRON, at(side * .098, .305, z - .050) - V(.012, .022, .030), at(side * .098, .305, z - .050) + V(.012, .022, .030), .004, turn=turn)
            m.tube(IRON, [at(side * .100, .305, z - .050), at(side * .165, .300, z - .050), V(side * .300, .245, z - .070), V(side * .305, .10, min(z - .09, -.12))], .0185, 12, bend=.06)
        m.tube(IRON, [V(side * .305, .175, .060), V(side * .305, .150, -.20), V(side * .290, -.10, -.34)], .027, 14, bend=.08)
    # The valley, the intake and its six runners.
    m.block(ALU, (-.095, .335, -.245), (.095, .405, .235), .014)
    m.block(ALU, (-.058, .435, -.150), (.058, .490, .150), .020, seg=3)
    for side in (-1, 1):
        at, _ = bank(side)
        for z in CYLINDERS:
            m.tube(ALU, [V(side * .035, .462, z * .72), V(side * .100, .470, z * .9), at(-side * .060, .395, z), at(-side * .062, .340, z)], .0215, 12, bend=.045)
    m.block(ALU, (-.050, .488, -.055), (.050, .548, .055), .008)  # The carburettor.
    m.turned(CHROME, [(0, .016), (.022, .016), (.022, 0)], (.050, .520, .02), X, 12)
    m.tube(STEEL, [(.070, .520, .02), (.105, .505, .04), (.115, .47, .16), (.105, .44, .25)], .0042, 8, bend=.03)  # The fuel line.
    # The air cleaner: a pan, the paper between its edges, a lid with a pressed ring and a wing nut.
    c = V(0, .548, 0)
    m.turned(CHROME, [(.0, .060), (.006, .150), (.006, .168), (.014, .172), (.014, .158)], c, Y, 64)
    m.turned(RUBBER, [(.012, .152), (.066, .152)], c, Y, 72, wobble=lambda t, x: 1 + .018 * np.sign(np.sin(t * 36)))
    m.turned(CHROME, [(.064, .158), (.064, .172), (.071, .1735), (.076, .168), (.078, .150), (.073, .140), (.073, .120), (.079, .110), (.081, .040), (.080, .0)], c, Y, 72)
    m.turned(STEEL, [(.080, .014), (.084, .014), (.086, .007), (.106, .006), (.107, 0)], c, Y, 16)
    for side in (-1, 1):
        m.block(CHROME, c + V(side * .010 - .009, .090, -.002), c + V(side * .010 + .009, .106, .002), .0018)
    m.tube(ALU, [c + V(.120, .035, .07), c + V(.200, .045, .135), c + V(.245, .03, .22)], .034, 20, bend=.05)  # Its snout.
    # The distributor at the back, and the coil.
    m.turned(IRON, [(0, .026), (.05, .026), (.055, .042), (.085, .044)], (0, .455, -.285), Y, 24)
    m.turned(RUBBER, [(.085, .046), (.118, .043), (.128, .032), (.128, 0)], (0, .455, -.285), Y, 24)
    # The front: the timing cover, the pump's housing, the alternator on its bracket.
    m.block(ALU, (-.110, .03, FRONT - .005), (.110, .345, FRONT + .028), .012)
    m.turned(ALU, [(0, .062), (.030, .058), (.040, .030), (.062, .024), (.062, 0)], (0, PUMP[1], FRONT + .020), Z, 28)
    for a in range(7):
        t = a / 7 * 2 * math.pi + .3
        m.bolt(V(math.cos(t) * .092, .185 + math.sin(t) * .125, FRONT + .029), Z, .0065, STEEL)
    a = ALTERNATOR
    m.turned(ALU, [(-.125, 0), (-.125, .050), (-.115, .062), (-.020, .062), (-.006, .050), (-.006, .016)], a, Z, 30)
    for k in range(10):
        t = k / 10 * 2 * math.pi
        m.block(IRON, a + V(math.cos(t) * .040 - .005, math.sin(t) * .040 - .005, -.009), a + V(math.cos(t) * .040 + .005, math.sin(t) * .040 + .005, -.003), .002, seg=1)
    m.turned(STEEL, [(-.006, .030), (.014, .034), (.022, .026), (.026, .026), (.034, .034), (.037, .028), (.037, .010), (.046, .010), (.046, 0)], a, Z, 30)
    m.block(STEEL, a + V(.03, -.045, -.030), a + V(.165, -.020, -.022), .002, turn=about_z(-.35), about=a)
    # The belt: round the three pulleys, one flat face out.
    wheels = [(CRANK_NOSE, .079), (PUMP, .066), (ALTERNATOR + V(0, 0, .024), .030)]
    flat = [V(w[0][0], w[0][1]) for w in wheels]
    path = belt(flat, [w[1] for w in wheels])
    z = FRONT + .068
    m.sweep(RUBBER, [V(p[0], p[1], z) for p in path], [(-.0065, -.005), (.0065, -.005), (.0065, .005), (-.0065, .005)], [V(*n, 0) for n in normals(path)], closed=True)
    # Hoses: from the thermostat to the radiator, and a thin one.
    m.turned(ALU, [(0, .034), (.03, .032), (.045, .026), (.045, 0)], (.035, .400, .215), unit((0, .8, .6)), 20)
    m.tube(RUBBER, [(.035, .435, .243), (.060, .480, .320), (.120, .455, .430), (.170, .400, .570)], .0235, 18, bend=.07)
    for p, d in ((V(.040, .452, .257), unit((.1, .8, .55))), (V(.152, .420, .522), unit((.28, -.40, 1)))):
        m.turned(STEEL, [(-.006, .0245), (-.006, .0262), (.006, .0262), (.006, .0245)], p, d, 20)
    m.tube(RUBBER, [(-.075, .40, -.18), (-.14, .47, -.27), (-.20, .43, -.44)], .011, 10, bend=.06)
    # The dipstick, and the cap for the oil.
    m.tube(STEEL, [(.19, .09, .12), (.235, .24, .135), (.215, .43, .15)], .0045, 8, bend=.08)
    m.turned(CHROME, [(-.004, .012), (-.004, .0155), (.004, .0155), (.004, .012)], (.215, .442, .151), X, 16)
    at, turn = bank(1)
    m.turned(RUBBER, [(0, .024), (.016, .024), (.020, .018), (.020, 0)], at(0, .452, .185), turn @ Y, 20)
    m.write("engine", rays=60, reach=.45)


def belt(centres, radii):
    """The line of a belt round some wheels, anticlockwise."""
    points = []
    for c, r in zip(centres, radii):
        points += [(c[0] + math.cos(t) * r, c[1] + math.sin(t) * r) for t in np.linspace(0, 2 * math.pi, 40, endpoint=False)]
    import shapely
    hull = shapely.geometry.polygon.orient(shapely.MultiPoint(points).convex_hull)
    return np.array(hull.exterior.coords)[:-1]


def normals(path):
    way = np.roll(path, -1, 0) - np.roll(path, 1, 0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    return np.stack((way[:, 1], -way[:, 0]), -1)


def pulley(m, r):
    m.turned(STEEL, [(-.014, r * .35), (-.014, r + .004), (-.007, r + .004), (-.004, r - .008), (.004, r - .008), (.007, r + .004), (.014, r + .004), (.014, r * .82), (.006, r * .74), (.006, r * .30)], (0, 0, 0), Z, 40)


def fan():
    """Six blades on a hub, bent so that they pull the air in."""
    m = Model(SLOTS)
    pulley(m, .066)
    m.turned(STEEL, [(.006, .030), (.040, .030), (.044, .020), (.052, .018), (.052, 0)], (0, 0, 0), Z, 24)
    for k in range(6):
        a = k / 6 * 2 * math.pi
        c, s = math.cos(a), math.sin(a)
        m.block(STEEL, (.02, -.016, .030), (.075, .016, .034), .0015, turn=about_z(a), about=V(0, 0, 0))
        rows = []
        for r in np.linspace(.060, .205, 7):
            wide, pitch = .034 + .10 * (r - .06), math.radians(38 - 70 * (r - .06))
            row = []
            for u in np.linspace(-1, 1, 7):
                y, z = u * wide * math.cos(pitch), .032 + u * wide * math.sin(pitch) + .006 * (1 - u * u)
                row.append(V(r * c - y * s, r * s + y * c, z))
            rows.append(row)
        m.loft(ALU, rows, V(0, 0, 1))
        m.loft(ALU, [[q - V(0, 0, .0018) for q in row] for row in rows], V(0, 0, -1))
    m.write("engine_fan", rays=30, reach=.2)


def crank():
    m = Model(SLOTS)
    pulley(m, .079)
    m.turned(IRON, [(-.030, .070), (-.030, .083), (-.016, .083)], (0, 0, 0), Z, 40)
    m.turned(STEEL, [(.006, .030), (.016, .028), (.018, .014), (.028, .013), (.028, 0)], (0, 0, 0), Z, 20)
    for k in range(4):  # Spokes, so that one sees it turn.
        m.block(PAINT, (.026, -.007, .004), (.060, .007, .010), .002, turn=about_z(k * math.pi / 2), about=V(0, 0, 0))
    m.write("engine_pulley", rays=30, reach=.2)


def bay():
    """What one sees round it: the inner fenders, the wall to the cab, the radiator."""
    m = Model(SLOTS)
    for side in (-1, 1):
        rows = [[V(side * (.42 + .05 * math.sin(u * 2.2)), -.25 + u * .95, z) for u in np.linspace(0, 1, 9)] for z in np.linspace(-.62, .72, 9)]
        m.loft(BAY, rows, V(-side, 0, 0))
        m.block(BAY, (side * .44, .66, -.62), (side * .66, .70, .72), .012)
        for z in (-.35, .05, .42):
            m.block(BAY, (side * .445, -.1, z - .02), (side * .470, .66, z + .02), .008)
    m.block(BAY, (-.70, -.25, -.66), (.70, .80, -.62), .01)
    for x in (-.36, -.12, .12, .36):
        m.block(BAY, (x - .02, -.2, -.625), (x + .02, .76, -.610), .006)
    m.block(RUBBER, (-.60, .745, -.64), (.60, .80, -.57), .02, seg=3)
    m.tube(RUBBER, [(-.34, .58, -.61), (-.30, .60, -.50), (-.10, .60, -.46), (.28, .58, -.50), (.36, .52, -.61)], .014, 10, bend=.08)
    m.tube(STEEL, [(.34, .44, -.61), (.36, .46, -.40), (.385, .44, .10), (.37, .40, .60)], .0055, 8, bend=.06)
    m.block(CHROME, (.24, .52, -.61), (.36, .62, -.52), .02, seg=3)  # The master cylinder, more or less.
    m.turned(STEEL, [(0, .030), (.018, .030), (.022, .022), (.022, 0)], (.30, .62, -.565), Y, 20)
    m.block(RUBBER, (-.42, .36, .26), (-.27, .56, .50), .008)  # The battery.
    for k in range(6):
        m.turned(BAY, [(0, .011), (.006, .011), (.008, .008), (.008, 0)], (-.345 + .035 * (-1) ** k, .56, .30 + .032 * k), Y, 12)
    for z, mat in ((.28, LEAD), (.48, STEEL)):
        m.turned(mat, [(0, .012), (.018, .011), (.018, 0)], (-.345, .56, z), Y, 14)
    m.tube(RUBBER, [(-.345, .578, .48), (-.33, .62, .40), (-.40, .60, .10), (-.44, .30, .0)], .0085, 8, bend=.05)
    m.tube(LEAD, [(-.345, .578, .28), (-.30, .62, .28), (-.26, .50, .20), (-.24, .42, .22)], .0075, 8, bend=.05)
    # The radiator: a tank above, and fins that are only ridges.
    m.block(BAY, (-.33, .345, .56), (.33, .425, .64), .022, seg=3)
    m.turned(CHROME, [(0, .030), (.012, .032), (.018, .026), (.018, 0)], (-.18, .425, .60), Y, 24)
    m.block(IRON, (-.33, -.10, .575), (.33, .35, .625), .002)
    for k in range(44):
        x = -.32 + .64 * (k + .5) / 44
        m.block(STEEL, (x - .0018, -.08, .5705), (x + .0018, .34, .576), 0)
    m.write("engine_bay", rays=40, reach=.8)


if __name__ == "__main__":
    engine()
    fan()
    crank()
    bay()
