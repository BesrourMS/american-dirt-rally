"""The Roustabout: a one-ton truck from the oil fields. Four doors, a long bed, twin rear wheels under wide hips, a steel bumper with
a guard, a rack with lamps behind the cab, two exhaust stacks and a tool box."""
import math

import numpy as np
from shapely.geometry import Polygon, box

from generate_trucks import (GAP, SLOTS, Greenhouse, arch, cabin, damper, door_mirror, flare, frame, grown, leaf_spring, lens_block, loop3,
                             plate, round_ends, round_lamp, seat, spline, square_lamp, turn_x, well, wheels_around, window, wiper)
from truck_kit import Model, V, X, Y, Z, bent, circle, fillet, lines, rounded, smooth, unit

NOSE, TAIL, HUB, R, ZF, ZR = -2.70, 2.76, .45, .60, -1.88, 1.78
BELT, ROLL, ROUND = 1.44, 1.395, .045
OVER = ROLL + ROUND * math.pi / 2 + .040
BAND = (.862, 1.128)  # The second colour runs along the middle of the sides.


def cut(shape, *others):
    q = Polygon(shape).buffer(0)
    for o in others:
        q = q.difference(o)
    return list(max(q.geoms, key=lambda g: g.area).exterior.coords[:-1]) if q.geom_type != "Polygon" else list(q.exterior.coords[:-1])


def roustabout():
    m = Model(SLOTS)
    wide = spline([.56, .70, .84, .855, 1.0, 1.135, 1.150, 1.30, BELT], [.940, .966, .980, .986, .990, .987, .979, .972, .960])
    top = spline([NOSE - .1, NOSE, -2.0, -1.28, 9], [1.350, 1.362, 1.415, BELT, BELT])

    def profile(v):
        v = np.asarray(v, float)
        p = np.clip((v - ROLL) / ROUND, 0, math.pi / 2)
        flat = np.maximum(v - ROLL - ROUND * math.pi / 2, 0)
        return wide(np.minimum(v, ROLL)) - ROUND * (1 - np.cos(p)) - flat, np.minimum(v, ROLL) + ROUND * np.sin(p) + flat * .03

    def side(z0, r0, z1, r1, lift=0.0):
        def at(a, v):
            z, inn = round_ends(a, z0, r0, z1, r1)
            x, y = profile(v)
            k = (top(z) - 1.16) / (BELT - 1.16)
            return x - inn + lift, np.where(y > 1.16, 1.16 + (y - 1.16) * k, y), z
        return at
    af = Polygon(arch(ZF, HUB, R, 0, 60, .74) + [(ZF - R, -.2), (ZF + R, -.2)])
    ar = Polygon(arch(ZR, HUB, R, 0, 60, .74) + [(ZR - R, -.2), (ZR + R, -.2)])
    skin, cab_side, bed_side = side(NOSE, .05, 9, 0), side(-9, 0, .850, .05), side(-9, 0, TAIL, .05)
    a0, a1, a2 = NOSE - .05 * (math.pi / 2 - 1), .850 + .05 * (math.pi / 2 - 1), TAIL + .05 * (math.pi / 2 - 1)
    d0, d1, d2 = -1.205, -.215, .610  # Where the doors begin and end.
    bed0 = .905
    handles = [rounded(.085, .026, .012, 5, (z, 1.268)) for z in (-.345, .480)]
    parts = [  # outline, surface, what is cut out of it
        (cut([(a0 + .003, .72), (-2.50, .60), (d0 - GAP, .60), (d0 - GAP, OVER), (a0 + .003, OVER)], af), skin, []),
        (fillet([(d0, .660), (d1, .660), (d1, OVER - .025), (d0, OVER - .025)], (.03, .04, .004, .004)), skin, [handles[0]]),
        (fillet([(d1 + GAP * 2, .660), (d2, .660), (d2, OVER - .025), (d1 + GAP * 2, OVER - .025)], (.04, .06, .004, .004)), skin, [handles[1]]),
        ([(d2 + GAP, .60), (a1 - .002, .60), (a1 - .002, OVER), (d2 + GAP, OVER)], cab_side, []),
        (cut([(bed0, .60), (2.50, .60), (a2 - .003, .68), (a2 - .003, OVER), (bed0, OVER)], ar), bed_side, []),
    ]
    for outline, surface, holes in parts:
        m.panel("paint", outline, surface, X, holes=holes, mirror=True, grid=.07, r=.007)
        u0, u1 = min(p[0] for p in outline), max(p[0] for p in outline)
        near = Polygon(outline).buffer(-.009)
        z0_, r0_ = (NOSE, .05) if surface is skin else (-9, 0)
        lifted = side(NOSE, .05, 9, 0, .0007) if surface is skin else side(-9, 0, .850, .05, .0007) if surface is cab_side else side(-9, 0, TAIL, .05, .0007)
        got = near.intersection(box(u0, BAND[0], u1, BAND[1]))
        for g in (got.geoms if hasattr(got, "geoms") else [got]):
            if g.area < .001:
                continue
            m.panel("stripe", list(g.exterior.coords[:-1]), lifted, X, r=0, depth=0, mirror=True, grid=.09)
            b = g.bounds
            for y in BAND:
                row = g.intersection(box(b[0] - 1, y - .004, b[2] + 1, y + .004)).bounds
                m.sweep("chrome", loop3([(q, y) for q in np.linspace(row[0], row[2], 16)], lifted), rounded(.0085, .0045, .003, 3), X, mirror=True, crease=60)
    m.panel("paint", [(d0, .585), (d2 + .02, .585), (d2 + .02, .653), (d0, .653)], skin, X, mirror=True, grid=.10, r=.007)
    behind = side(-9, 0, 9, 0, -.022)
    m.panel("seam", cut([(NOSE + .10, .62), (.80, .62), (.80, 1.38), (NOSE + .10, 1.32)], af.buffer(.02)), behind, X, r=0, depth=0, mirror=True, grid=.2)
    m.panel("seam", cut([(.94, .62), (TAIL - .08, .70), (TAIL - .08, 1.38), (.94, 1.38)], ar.buffer(.02)), behind, X, r=0, depth=0, mirror=True, grid=.2)
    x = float(wide(1.268))
    for h, z in zip(handles, (-.345, .480)):
        m.panel("black", grown(h, -.002), lambda u, v, z=z: (x - .003 - .018 * smooth(0, .018, .026 - np.abs(v - 1.268)) * smooth(0, .02, .085 - np.abs(u - z)), v, u), X, r=0, depth=0, grid=.012, mirror=True, crease=60)
        m.sweep("black", loop3(h, side(-9, 0, 9, 0, .0005)), circle(.0035, 6), X, closed=True, mirror=True, crease=70)
        m.block("chrome", (x - .010, 1.257, z - .068), (x + .007, 1.281, z + .068), .007, 3, mirror=True)
    m.turned("chrome", [(0, .011), (.003, .010), (.004, 0)], (x, 1.215, -.30), X, 16, mirror=True)
    m.panel("paint", rounded(.075, .070, .015, 5, (1.10, 1.27)), side(-9, 0, 9, 0, .004), X, r=.005, depth=.006, grid=.05)
    m.panel("paint", [(-.92, .72), (.92, .72), (.94, BELT), (-.94, BELT)], lambda u, v: (u, v, .8505 + 0 * u), Z, r=.004, depth=.01, grid=.15)
    m.block("seam", (-.90, .62, .862), (.90, 1.38, .895), .004, 1)

    # ---- hood with a raised middle that opens towards the windshield
    lift = lambda u, v: .046 * smooth(.470, .395, np.abs(u)) * smooth(NOSE + .22, NOSE + .62, v)
    hood_y = lambda u, v: top(v) + .012 * (1 - (u / .93) ** 2) + lift(u, v) + .0015 - .016 * smooth(NOSE + .06, NOSE, v)
    edge = lambda z: float(profile(OVER)[0]) - GAP - .05 * (1 - math.sqrt(max(1 - max((NOSE + .05 - z) / .05, 0) ** 2, 0)))
    zs = [*np.linspace(NOSE + .008, NOSE + .05, 5), *np.linspace(NOSE + .15, -1.335, 11)]
    m.panel("paint", [(edge(z), z) for z in zs] + [(-edge(z), z) for z in zs[::-1]], lambda u, v: (u, hood_y(u, v), v), Y, r=.008, depth=.03, grid=(.045, .07))
    m.panel("seam", [(.92, NOSE + .06), (.92, -1.25), (-.92, -1.25), (-.92, NOSE + .06)], lambda u, v: (u, top(v) - .024, v), Y, r=0, depth=0, grid=.25)
    m.block("seam", (-.375, BELT + .012, -1.3345), (.375, BELT + .050, -1.318), .003, 1)
    for x_ in np.arange(-.34, .35, .034):
        m.block("black", (x_ - .003, BELT + .010, -1.338), (x_ + .003, BELT + .052, -1.326), .001, 1)
    cow = lambda u, v: (u, BELT - .004 + .012 * (1 - (u / .93) ** 2) + .012 * smooth(-1.31, -1.25, v), v)
    m.panel("paint", [(-.915, -1.318), (.915, -1.318), (.915, -1.235), (-.915, -1.235)], cow, Y, holes=[rounded(.22, .018, .012, 4, (s * .62, -1.283)) for s in (1, -1)], r=.005, depth=.02, grid=.07)
    for s in (1, -1):
        m.block("seam", (s * .62 - .22, BELT - .018, -1.302), (s * .62 + .22, BELT - .010, -1.264), .001, 1)
        for x_ in np.arange(-.20, .21, .026):
            m.block("black", (s * .62 + x_ - .003, BELT - .012, -1.300), (s * .62 + x_ + .003, BELT + .004, -1.266), .001, 1)

    # ---- the front: a wide chrome frame with two rows of openings, and square lamps, one above the other
    hi = float(top(NOSE))
    bow = lambda d=0.0: (lambda u, v: (u, v, NOSE - .004 + .030 * (np.asarray(u) / .92) ** 4 - d + .012 * smooth(hi - .03, hi, v)))
    mouth = rounded(.860, .185, .030, 6, (0, 1.095))
    rim = [(float(wide(y)) - .05 - GAP, y) for y in np.linspace(.735, hi - .030, 10)]
    rim += [(rim[-1][0] - .004 - .024 * (1 - math.cos(t)), hi - .030 + .026 * math.sin(t)) for t in np.linspace(.3, math.pi / 2, 5)]
    m.panel("paint", rim + [(-a, b) for a, b in rim[::-1]], bow(), -Z, holes=[mouth, rounded(.30, .020, .014, 4, (0, .835))], r=.008, depth=.05, grid=.055)
    m.sweep("chrome", loop3(grown(mouth, -.004), bow(.002)), [(-.014, -.006), (.014, -.006), (.012, .007), (.004, .012), (-.009, .008)], -Z, closed=True, crease=50)
    zg = NOSE + .012
    m.panel("black", grown(mouth, -.004), lambda u, v: (u, v, zg + .060 + .030 * (np.asarray(u) / .92) ** 4), -Z, holes=[rounded(.535, .158, .012, 4, (0, 1.095))], r=.004, depth=.03, grid=.07)
    m.block("seam", (-.56, .93, zg + .115), (.56, 1.26, zg + .120), .001, 1)
    for y in np.arange(.950, 1.245, .015):
        m.block("chassis", (-.53, y, zg + .092), (.53, y + .003, zg + .114), 0)
    m.block("chrome", (-.545, 1.074, zg - .012), (.545, 1.116, zg + .050), .010, 3)  # The bar across the middle,
    for y in (1.010, 1.180):  # a thinner one in each row,
        m.block("chrome", (-.538, y - .006, zg + .010), (.538, y + .006, zg + .050), .003, 2)
    for i in range(-5, 6):  # and the uprights.
        for y0, y1 in ((.945, 1.076), (1.114, 1.246)):
            m.block("chrome", (i * .0975 - .007, y0, zg + .004), (i * .0975 + .007, y1, zg + .052), .003, 2)
    for y0 in (.938, 1.252):
        m.block("chrome", (-.545, y0 - .008, zg + .006), (.545, y0 + .008, zg + .055), .004, 2)
    m.block("chrome", (.534, .932, zg + .004), (.552, 1.258, zg + .055), .004, 2, mirror=True)
    for y in (1.180, 1.010):
        square_lamp(m, .690, y, zg + .040, .104, .066, .014, .060)
    lens_block(m, "amber", .815, .848, .945, 1.245, lambda a, b, w: (a, b, zg + .072 - w), -Z, .030, 12, .008)
    m.block("seam", (-.86, .72, NOSE + .13), (.86, 1.30, NOSE + .14), .002, 1)

    # ---- a steel bumper, folded and welded, with a winch, and the guard that stands on it
    path = bent([(-1.075, .690, -2.40), (-1.070, .690, -2.56), (-.86, .690, -2.865), (.86, .690, -2.865), (1.070, .690, -2.56), (1.075, .690, -2.40)], .06, 6)
    h = .128
    prof = [(q[0], q[1]) for q in bent([(-.12, -h, 0), (-.040, -h, 0), (.0, -h + .070, 0), (0, h - .030, 0), (-.022, h, 0), (-.16, h, 0)], .010, 4)]
    prof += [(-.16, h - .007), (-.026, h - .007), (-.008, h - .034), (-.008, -h + .074), (-.044, -h + .007), (-.12, -h + .007)]
    m.sweep("black", path, [(-a, b) for a, b in prof], Y, crease=35)
    m.block("seam", (-.255, .660, -2.8705), (.255, .765, -2.850), .010, 2)
    for a, b in (((-.265, .650), (.265, .663)), ((-.265, .762), (.265, .775)), ((-.268, .650), (-.252, .775)), ((.252, .650), (.268, .775))):
        m.block("chrome", (a[0], a[1], -2.884), (b[0], b[1], -2.862), .004, 2)
    for y in (.685, .741):  # Rollers, and the hook between them.
        m.turned("chrome", [(-.235, 0), (-.235, .012), (.235, .012), (.235, 0)][::-1], (0, y, -2.876), X, 14)
    m.tube("tail", bent([(.02, .713, -2.88), (.02, .713, -2.93), (.02, .655, -2.935), (.02, .640, -2.905)], .03, 6), .011, 10, 0)
    for s in (1, -1):
        for x_ in (.36, .80):
            m.bolt((s * x_, .790, -2.866), (0, 0, -1), .011)
        ring = [(s * .47, .640 + math.sin(t) * .046, -2.905 + math.cos(t) * .046) for t in np.arange(20) / 20 * 2 * math.pi]
        m.sweep("chrome", ring, circle(.0125, 8), X, closed=True, crease=70)
        m.block("black", (s * .47 - .034, .655, -2.905), (s * .47 - .018, .725, -2.855), .004)
        m.block("black", (s * .47 + .018, .655, -2.905), (s * .47 + .034, .725, -2.855), .004)
    round_lamp(m, (.655, .690, -2.868), .062, guard=True)
    zt = -2.845
    m.sweep("black", [(.40, .80, zt), (.40, 1.335, zt), (.40, 1.375, zt + .05)], rounded(.045, .008, .003, 2), X, mirror=True)  # Uprights cut from plate,
    m.tube("black", bent([(-.40, 1.350, zt - .004), (.40, 1.350, zt - .004)], .05), .026, 14)
    for y in (.920, 1.070, 1.215):
        m.tube("black", [(-.40, y, zt), (.40, y, zt)], .015, 12)
    wing = bent([(.40, 1.330, zt), (.88, 1.300, zt + .010), (.985, 1.235, zt + .09), (1.000, .90, zt + .13), (.93, .815, zt + .09)], .10, 8)  # and hoops round the lamps.
    m.tube("black", wing, .020, 14, 0, mirror=True)
    m.tube("black", bent([(.40, 1.095, zt), (.90, 1.095, zt + .02), (.99, 1.095, zt + .10)], .08, 6), .013, 12, 0, mirror=True)
    m.tube("black", [(.655, 1.320, zt + .004), (.655, .815, zt + .004)], .011, 10, mirror=True)
    skid = bent([(0, .575, -2.80), (0, .500, -2.72), (0, .480, -2.30)], .08)
    m.sweep("chassis", skid, rounded(.52, .004, .003, 2), Y, crease=40)

    # ---- the cab with four doors
    g = Greenhouse(BELT, 2.090, .930, .826, -1.262, -.830, .8485, .790, .055, .010)
    z0, z1 = -1.262 + .055, .8485 - .055
    slope = math.hypot(.930 - .826, 2.090 - BELT) / (2.090 - BELT)
    F = lambda z, y: (z - z0, (y - BELT) * slope)
    pillar = lambda y: z0 + (y - BELT) / (2.090 - BELT) * ((-.830 + .055) - z0)
    rear_line = lambda y: z1 + (y - BELT) / (2.090 - BELT) * ((.790 - .055) - z1)
    hy, ly = 2.050, BELT + .036
    one = [F(d0 + .020, BELT - .012), F(d1, BELT - .012), F(d1, hy), F(pillar(hy) + .035, hy)]
    two = [F(d1 + 2 * GAP, BELT - .012), F(d2, BELT - .012), F(d2 - .02, hy), F(d1 + 2 * GAP, hy)]
    glass = [[F(pillar(ly) + .070, ly), F(d1 - .055, ly), F(d1 - .055, 1.998), F(pillar(1.998) + .080, 1.998)],
             [F(d1 + .070, ly), F(d2 - .060, ly), F(d2 - .080, 1.998), F(d1 + .070, 1.998)]]
    one, two = fillet(one, (0, 0, .025, .03)), fillet(two, (0, 0, .035, .025))
    glass = [fillet(q, (.03, .03, .035, .045)) for q in glass]
    m.panel("paint", cut(g.outline("right"), Polygon(grown(one, GAP)), Polygon(grown(two, GAP))), g.surface("right"), X, r=.004, depth=.016, grid=.08, mirror=True)
    rest = Polygon(g.outline("right")).difference(Polygon(grown(one, GAP))).difference(Polygon(grown(two, GAP)))
    for q in (rest.geoms if hasattr(rest, "geoms") else []):
        if q.area < max(p.area for p in rest.geoms) and q.area > .0008:
            m.panel("paint", list(q.exterior.coords[:-1]), g.surface("right"), X, r=.004, depth=.016, grid=.08, mirror=True)
    for top_, hole in zip((one, two), glass):
        m.panel("paint", top_, g.surface("right", .002), X, holes=[hole], r=.005, depth=.03, grid=.06, mirror=True)
        window(m, g, "right", hole, .002, mirror=True)
    a, b = F(pillar(ly) + .235, ly), F(pillar(1.998) + .125, 1.998)
    m.sweep("black", loop3([a, b], g.surface("right", .000)), rounded(.0095, .008, .004, 3), g.way("right"), mirror=True)
    m.panel("seam", g.inside("right", .02, .985, .02, .97), g.surface("right", -.020), X, holes=[grown(q, .004) for q in glass], r=0, depth=0, grid=.3, mirror=True)
    for u0, u1 in ((d0 + .03, d1 - .01), (d1 + .03, d2 - .01)):
        m.sweep("seam", loop3([F(u0, BELT + .010), F(u1, BELT + .010)], g.surface("right", .004)), rounded(.010, .010, .005, 3), g.way("right"), mirror=True, crease=60)
    shield = fillet(g.inside("front", .030, .970, .055, .945), .050)
    m.panel("paint", g.outline("front"), g.surface("front"), -Z, holes=[shield], r=.004, depth=.012, grid=.07)
    window(m, g, "front", shield, 0, "chrome", wide=.017)
    back = fillet(g.inside("back", .090, .910, .130, .870), .045)
    m.panel("paint", g.outline("back"), g.surface("back"), Z, holes=[back], r=.004, depth=.012, grid=.07)
    window(m, g, "back", back, 0, wide=.017)
    for s in (-.26, .26):  # A window that slides open in the middle.
        q = loop3([(.5 * g.outline("back")[1][0] + s, .09), (.5 * g.outline("back")[1][0] + s, .56)], g.surface("back", .0))
        m.sweep("black", q, rounded(.010, .007, .004, 3), g.way("back"))
    g.posts(m)
    half, mid = .835, -.020
    ribs = lambda u, v: .009 * smooth(.050, .030, np.min([np.abs(u - q) for q in (-.60, -.30, 0, .30, .60)], axis=0)) * smooth(-.62, -.55, v) * smooth(.70, .63, v)
    m.panel("paint", rounded(half, .800, .080, 8, (0, mid)), lambda u, v: (u, 2.150 - .026 * (u / half) ** 2 - .018 * np.abs((v - mid) / .80) ** 2 + ribs(u, v), v), Y, r=.036, depth=.066, grid=.04, steps=6)
    rail = bent([(.832, 2.078, -.820), (.846, 2.092, -.76), (.846, 2.094, .70), (.830, 2.078, .770)], .06)
    m.sweep("chrome", rail, [(-.012, -.004), (.010, -.004), (.014, .002), (.013, .012), (.009, .012), (.008, .002), (-.012, .002)], Y, mirror=True, crease=45)
    m.block("interior", (-.81, 2.060, -.80), (.81, 2.082, .765), .01)
    for x_ in (-.62, -.17, 0, .17, .62):  # Clearance lamps, as on every truck this wide.
        z = -.755
        y = 2.150 - .026 * (x_ / half) ** 2 - .014
        m.turned("chrome", [(-.004, .042), (.004, .040), (.006, .034)], (x_, y + .004, z), Y, 20)
        m.turned("amber", [(.004, .034), (.022, .028), (.034, .016), (.037, 0)], (x_, y + .004, z), Y, 18)
    cabin(m, .850, .905, BELT - .014, -1.195, .825, -.40, (-.40, 1.505, -.690), .50, 1.02, -.235, 2.070, (-.880, -1.245))
    for x_ in (-.36, .36):
        seat(m, x_, 1.02, .560, .30, .50, True, .12)
    P = lambda u, v: loop3([g.inside("front", u, u, v, v)[0]], g.surface("front", .004))[0]
    for p_, q0, q1 in ((.30, .10, .47), (.66, .50, .90)):
        wiper(m, P(p_, -.012), P((q0 + q1) / 2 - .01, .16), P(q0, .115), P(q1, .205), g.way("front"))
    # Tall mirrors on two arms, to see past a trailer.
    c = V(1.205, 1.660, -1.010)
    door_mirror(m, (.950, 1.485, -1.03), (1.10, 1.485, -1.03), c, .098, .172, .085)
    m.tube("black", bent([(.905, 1.80, -.985), (1.08, 1.80, -1.03), c + V(0, .10, -.05)], .05), .0115, 10, 0, mirror=True)

    # ---- the bed, its rail caps, and the hips over the twin wheels
    floor, inn, b0, b1 = .985, .860, .930, 2.690
    corr = lambda u, v: (u, floor + .010 * smooth(.35, .75, np.cos(np.asarray(u) / .172 * 2 * math.pi)), v)
    m.panel("bed", [(-inn, b0), (inn, b0), (inn, b1), (-inn, b1)], corr, Y, r=0, depth=0, grid=(.0143, .4), crease=50)
    groove = lambda q: .007 * smooth(.25, .8, np.cos(np.asarray(q) / .30 * 2 * math.pi))
    m.panel("bed", [(b0, floor), (b1, floor), (b1, BELT - .01), (b0, BELT - .01)], lambda u, v: (inn + .012 - groove(u) * smooth(1.39, 1.36, v) * smooth(1.0, 1.03, v), v, u), -X, r=0, depth=0, grid=(.025, lines(floor, BELT - .01, .1, (1.0, 1.03, .015), (1.36, 1.39, .015))), mirror=True, crease=50)
    for z, out in ((b0, Z), (b1, -Z)):
        m.panel("bed", [(-inn, floor), (inn, floor), (inn, BELT - .01), (-inn, BELT - .01)], lambda u, v: (u, v, z + out[2] * groove(u)), out, r=0, depth=0, grid=(.025, .2), crease=50)
    m.block("bed", (.520, floor - .02, ZR - .62), (inn + .03, 1.235, ZR + .62), .035, 4, mirror=True)
    m.panel("paint", [(-.905, .74), (.905, .74), (.905, BELT - .002), (-.905, BELT - .002)], lambda u, v: (u, v, bed0 + .002 + 0 * u), -Z, r=.004, depth=.02, grid=.2)
    m.block("black", (.848, BELT - .012, bed0 + .004), (.948, BELT + .012, 2.700), .010, 3, mirror=True)
    m.block("black", (-.90, BELT - .012, bed0 + .004), (.90, BELT + .012, b0 + .030), .010, 3)
    for z in (1.62, 2.20, 2.60):
        m.block("seam", (.872, BELT + .011, z - .028), (.922, BELT + .0135, z + .028), .003, 1, mirror=True)
    # Hips: they grow out of the side and stand as wide as the outer tyres.
    rows = []
    for x_, e in ((.955, .185), (.978, .182), (1.075, .165), (1.128, .135), (1.158, .088), (1.166, .040), (1.166, .012), (1.158, .0), (1.120, -.004)):
        rows.append([(x_, y, z) for z, y in arch(ZR, HUB, R, e, 60, .74, down=.0)])
    centre = V(0, HUB, ZR)
    m.loft("paint", rows[:8], lambda c: V(1.3, 0, 0) + unit((c - centre) * (0, 1, 1)), mirror=True, crease=55)
    m.loft("paint", rows[7:], lambda c: (centre - c) * (0, 1, 1), mirror=True, crease=55)
    for i in (0, -1):
        end = [q[i] for q in rows]
        m.add("paint", end, [tuple(range(len(end)))] if i else [tuple(range(len(end)))[::-1]], mirror=True)
    for e, mat, dz in ((.10, "amber", -1), (.10, "tail", 1)):  # Side lamps on the hips.
        p = [q for q in arch(ZR, HUB, R, e, 60, .74)][40 if dz < 0 else 19]
        c = V(1.150, p[1], p[0])
        m.turned("chrome", [(-.01, .030), (.008, .029), (.010, .024)], c, unit((1, .25, 0)), 18, mirror=True)
        m.turned(mat, [(.006, .024), (.018, .018), (.023, 0)], c, unit((1, .25, 0)), 16, mirror=True)
    flare(m, ZF, HUB, R - .004, .955, 1.020, .055, "black", down=.0, bolts=0)
    well(m, ZF, HUB, R, .56, .97)
    well(m, ZR, HUB, R, .50, 1.13, .0)
    # Tailgate with a deep panel, tall lamps beside it.
    z = TAIL + .002
    pressed = lambda u, v: -.014 * smooth(0, .022, .640 - np.abs(u)) * smooth(0, .022, .115 - np.abs(v - 1.045))
    m.panel("paint", fillet([(-.788, .790), (.788, .790), (.788, BELT - .012), (-.788, BELT - .012)], .016), lambda u, v: (u, v, z + .004 + pressed(u, v)), Z, holes=[rounded(.105, .030, .012, 5, (0, 1.320))], r=.007, depth=.03, grid=(lines(-.79, .79, .16, (-.645, -.615, .007), (.615, .645, .007)), lines(.79, BELT, .09, (.925, .955, .007), (1.135, 1.165, .007))))
    m.panel("stripe", rounded(.612, .088, .008, 4, (0, 1.045)), lambda u, v: (u, v, z + .0048 + pressed(u, v)), Z, r=0, depth=0, grid=.2)
    m.panel("black", rounded(.103, .028, .010, 5, (0, 1.320)), lambda u, v: (u, v, z - .010 + 0 * u), Z, r=0, depth=0, grid=.1)
    m.block("chrome", (-.085, 1.311, z - .004), (.085, 1.337, z + .012), .008, 3)
    m.block("black", (-.780, BELT - .020, TAIL - .060), (.780, BELT + .012, TAIL + .002), .008, 3)
    m.panel("paint", [(-.7945, .68), (.7945, .68), (.7945, .783), (-.7945, .783)], lambda u, v: (u, v, z + 0 * u), Z, r=.005, depth=.03, grid=.15)
    for s in (1, -1):
        q = [(.7945, .68), (.935, .68), (.935, BELT - .010), (.7945, BELT - .010)]
        m.panel("paint", q if s > 0 else [(-a, b) for a, b in q[::-1]], lambda u, v: (u, v, z + .001 - .014 * smooth(.88, .94, np.abs(u))), Z, r=.005, depth=.03, grid=.06)
    m.panel("chrome", rounded(.063, .262, .014, 5, (.865, 1.115)), lambda u, v: (u, v, z + .013 + 0 * u), Z, r=.006, depth=.03, grid=.06, mirror=True)
    lens_block(m, "tail", .812, .918, 1.115, 1.362, lambda a, b, w: (a, b, z + .010 + w), Z, .022, 14, .010)
    lens_block(m, "amber", .812, .918, 1.000, 1.102, lambda a, b, w: (a, b, z + .010 + w), Z, .021, 6, .010)
    lens_block(m, "reverse", .812, .918, .868, .987, lambda a, b, w: (a, b, z + .010 + w), Z, .020, 6, .010)

    # ---- the rack behind the cab, with lamps, a beacon and two stacks
    zr_ = 1.010
    m.tube("black", bent([(-.898, BELT + .01, zr_), (-.880, 2.205, zr_), (.880, 2.205, zr_), (.898, BELT + .01, zr_)], .09, 8), .028, 16, 0)
    m.tube("black", [(-.892, 1.660, zr_), (.892, 1.660, zr_)], .020, 14)
    for x_ in np.linspace(-.66, .66, 9):
        m.tube("black", [(x_, 1.660, zr_), (x_, 2.205, zr_)], .0095, 8)
    m.tube("black", bent([(.884, 2.05, zr_ + .01), (.892, BELT + .13, 1.56), (.898, BELT + .035, 1.86), (.898, BELT + .035, 2.40), (.898, BELT + .005, 2.46)], .08, 6), .020, 14, 0, mirror=True)
    for z_ in (zr_, 1.86, 2.44):
        m.block("black", (.850, BELT + .010, z_ - .05), (.946, BELT + .022, z_ + .05), .004, mirror=True)
        for dz in (-.034, .034):
            m.bolt((.930, BELT + .022, z_ + dz), Y, .007, mirror=True)
    for x_ in (.52,):
        round_lamp(m, (x_, 2.300, zr_ + .030), .068, (0, -.12, 1), mirror=True)
        round_lamp(m, (x_ - .19, 2.300, zr_ - .020), .068, (0, -.03, -1), mirror=True)
        m.block("black", (x_ - .012, 2.215, zr_ - .02), (x_ + .012, 2.250, zr_ + .02), .004, mirror=True)
        m.block("black", (x_ - .202, 2.215, zr_ - .02), (x_ - .178, 2.250, zr_ + .02), .004, mirror=True)
    m.turned("black", [(0, .062), (.020, .060), (.026, .052)], (0, 2.228, zr_), Y, 28)
    m.turned("amber", [(.026, .050), (.090, .046), (.104, .036), (.108, 0)], (0, 2.228, zr_), Y, 26)
    pipe = [(1.0, .036), (1.34, .036), (1.36, .056), (1.92, .056), (1.94, .038), (2.30, .037)]
    m.turned("chrome", pipe, (.770, 0, 1.105), Y, 24, mirror=True, crease=40)
    m.tube("chrome", bent([(.770, 2.29, 1.105), (.770, 2.40, 1.115), (.770, 2.455, 1.190)], .06, 6), .037, 18, 0, mirror=True)
    for k in range(9):  # Rows of holes in the shields.
        for t in np.linspace(-1.9, 1.9, 7):
            n = V(math.sin(t), 0, math.cos(t))
            m.turned("seam", [(0, .0095), (.0006, 0)], V(.770, 1.42 + k * .058, 1.105) + n * .0562, n, 8, mirror=True)
    for y in (1.52, 1.80):
        m.block("black", (.735, y - .012, zr_), (.805, y + .012, 1.06), .004, mirror=True)

    # ---- in the bed: a tool box of chequer plate, coils of hose, a gooseneck ball
    m.block("chrome", (-.850, 1.18, 1.180), (.850, 1.500, 1.590), .012, 2)
    m.block("chrome", (-.905, 1.462, 1.170), (.905, 1.530, 1.600), .014, 3)
    for i in range(34):
        for k in range(9):
            a = .7 if (i + k) % 2 else -.7
            p = V(-.85 + i * .0515, 1.5305, 1.215 + k * .0425)
            d = V(math.cos(a), 0, math.sin(a)) * .015
            m.sweep("chrome", [p - d, p, p + d], [(-.0035, -.001), (.0035, -.001), (0, .0022)], Y, caps=False, crease=60, scale=[.3, 1, .3])
    for x_ in (-.56, .56):
        m.block("black", (x_ - .050, 1.395, 1.588), (x_ + .050, 1.475, 1.608), .008, 3)
        m.block("chrome", (x_ - .030, 1.415, 1.604), (x_ + .030, 1.440, 1.618), .005, 3)
    for k, (r_, y_) in enumerate(((.215, 0), (.205, .036), (.222, .070), (.208, .104))):
        q = [V(-.36 + math.cos(t) * r_, floor + .035 + y_, 2.22 + math.sin(t) * r_) for t in np.arange(40) / 40 * 2 * math.pi]
        m.sweep("seam", q, circle(.0185, 8), Y, closed=True, crease=70)
    m.turned("stripe", [(0, .165), (.012, .172), (.27, .172), (.29, .165), (.30, .150), (.42, .055), (.47, .050), (.47, 0)], (.40, floor + .01, 2.30), Y, 32)  # A gas bottle.
    m.turned("chrome", [(0, .030), (.03, .030), (.036, .040), (.075, .040), (.080, 0)], (.40, floor + .48, 2.30), Y, 18)
    m.turned("chrome", [(0, .060), (.008, .058), (.012, .022), (.040, .020), (.050, .032), (.075, .036), (.098, .024), (.102, 0)], (0, floor + .008, ZR), Y, 24)

    # ---- rear bumper: a step of chequer plate with a tow bar
    m.block("chrome", (-.985, .640, TAIL + .030), (.985, .790, TAIL + .215), .014, 3)
    m.block("black", (-.95, .7895, TAIL + .045), (.95, .7950, TAIL + .200), .002, 1)
    for i in range(38):
        for k in range(3):
            a = .7 if (i + k) % 2 else -.7
            p = V(-.92 + i * .0497, .795, TAIL + .075 + k * .045)
            d = V(math.cos(a), 0, math.sin(a)) * .015
            m.sweep("black", [p - d, p, p + d], [(-.0035, -.001), (.0035, -.001), (0, .0022)], Y, caps=False, crease=60, scale=[.3, 1, .3])
    plate(m, (0, .715, TAIL + .212), (0, 0, 1))
    for x_ in (.62,):
        m.bolt((x_, .755, TAIL + .215), Z, .011, mirror=True)
        m.bolt((x_, .675, TAIL + .215), Z, .011, mirror=True)
    m.block("chassis", (-.045, .520, 2.30), (.045, .605, TAIL + .150), .008)
    m.block("chrome", (-.030, .535, TAIL + .12), (.030, .590, 2.985 - .02), .006)
    m.turned("chrome", [(0, .016), (.030, .015), (.036, .024), (.056, .029), (.076, .022), (.084, 0)], (0, .590, 2.930), Y, 22)
    m.sweep("black", bent([(.93, .70, ZR + .640), (.93, .50, ZR + .668), (.93, .270, ZR + .676)], .05), rounded(.265, .004, .002, 2), Z, mirror=True)
    m.block("chrome", (.67, .282, ZR + .6725), (1.19, .312, ZR + .684), .003, mirror=True)
    m.sweep("black", bent([(.83, .74, ZF + .600), (.83, .56, ZF + .628), (.83, .34, ZF + .636)], .06), rounded(.155, .004, .002, 2), Z, mirror=True)
    # Steps along the cab.
    m.tube("black", bent([(.88, .585, -1.235), (1.010, .520, -1.17), (1.020, .516, .90), (.88, .585, .98)], .10, 7), .040, 16, 0, mirror=True)
    for z_ in (-.72, .22):
        m.block("chrome", (.975, .553, z_ - .20), (1.045, .5605, z_ + .20), .003, mirror=True)
        for k in range(6):
            m.block("seam", (.983, .5595, z_ - .17 + k * .066), (1.037, .5635, z_ - .15 + k * .066), .002, 1, mirror=True)

    # ---- under it all
    frame(m, .42, .570, .730, -2.60, 2.70, [(-2.35, .65), (-1.1, .62), (.1, .62), (1.0, .65), (2.45, .65)], .08, ((ZR, .06),))
    m.block("chassis", (-.92, .68, -1.20), (.92, .90, .83), .02)
    m.block("chassis", (-.36, .50, -2.25), (.36, 1.10, -1.35), .05, 3)
    m.block("chassis", (-.20, .47, -1.35), (.22, .72, -.45), .05, 3)
    m.turned("chassis", [(-1.0, 0), (-1.0, .042), (1.0, .042), (1.0, 0)][::-1], (0, .535, .62), (0, -.03, 1), 16)
    m.block("chassis", (.50, .56, .30), (.90, .84, 1.02), .05, 4)
    m.block("chassis", (-.90, .56, .30), (-.50, .84, 1.02), .05, 4)
    m.tube("chassis", bent([(.30, .55, -1.3), (.30, .50, -.3), (.40, .50, .9), (.770, .66, 1.105), (.770, 1.02, 1.105)], .12, 6), .034, 12, 0, mirror=True)
    leaf_spring(m, .52, .590, ZF, .60, HUB, 6)
    damper(m, (.48, .46, ZF + .14), (.46, .96, ZF + .04), .028)
    m.turned("chassis", [(-.66, 0), (-.66, .046), (-.20, .052), (-.13, .14), (.10, .15), (.16, .056), (.66, .046), (.66, 0)][::-1], (0, HUB, ZF), X, 20)
    damper(m, (.48, .46, ZR - .16), (.46, .92, ZR - .06), .028)
    for k in range(4):  # The helper springs of a truck that carries loads.
        L = .50 - k * .09
        q = np.linspace(-1, 1, 9)
        m.sweep("chassis", [(.53, .690 + .012 * k - .05 * (1 - a * a), ZR + a * L) for a in q], rounded(.032, .005, .002, 2), Y, mirror=True, crease=45)
    m.heaviest(6)
    m.write("truck_roustabout", others=wheels_around([(s * x_, HUB, z) for s in (1, -1) for x_, z in ((.90, ZF), (.88, ZR))], HUB, .14))
