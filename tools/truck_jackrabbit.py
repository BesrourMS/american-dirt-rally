"""The Jackrabbit: a truck for open desert. A low nose, wide fenders blown up over long springs, a tube bumper with a steel plate under
it, lamps on the roof, and in the bed a cage, tall dampers and two spare wheels."""
import math

import numpy as np
from shapely.geometry import Polygon

from generate_trucks import (GAP, SLOTS, Greenhouse, arch, cabin, damper, door_mirror, frame, grown, lens_block, loop3, plate, round_ends,
                             round_lamp, spline, square_lamp, turn_x, tyre_lying, wheels_around, window, wiper)
from truck_kit import Model, V, X, Y, Z, bent, circle, fillet, lines, rounded, smooth, unit

NOSE, TAIL, HUB, R, ZF, ZR = -2.14, 2.10, .49, .645, -1.52, 1.50
BELT, ROLL, ROUND = 1.500, 1.450, .050
OVER = ROLL + ROUND * math.pi / 2 + .025


def cut(shape, *others):
    q = Polygon(shape).buffer(0)
    for o in others:
        q = q.difference(o)
    return list(max(q.geoms, key=lambda g: g.area).exterior.coords[:-1]) if q.geom_type != "Polygon" else list(q.exterior.coords[:-1])


def tilted(m, make, pivot, angle):
    """Builds something with `make(model)` and tips it back round a line across the truck."""
    one = Model(m.slots)
    make(one)
    t, p = turn_x(angle), V(*pivot)
    m.parts += [(mat, (v - p) @ t.T + p, f, crease, dark) for mat, v, f, crease, dark in one.parts]


def jackrabbit():
    m = Model(SLOTS)
    wide = spline([.70, .85, 1.10, 1.30, 1.45, 1.55], [.832, .858, .868, .862, .846, .838])
    blown = spline([-2.4, -2.14, -1.95, -1.52, -1.15, -.96, -.80, -.62, .50, .72, 1.0, 1.5, 1.88, 2.10, 2.4], [.10, .125, .195, .240, .205, .115, .030, 0, 0, .040, .175, .240, .200, .150, .12])
    share = spline([.60, .88, 1.16, 1.25, 1.34, 1.42, 1.48, 1.6], [.86, 1.0, 1.0, .88, .50, .16, .0, .0])
    top = spline([NOSE - .1, NOSE, -1.75, -1.30, -.95, 9], [1.225, 1.250, 1.352, 1.440, BELT, BELT])

    def profile(v):
        v = np.asarray(v, float)
        p = np.clip((v - ROLL) / ROUND, 0, math.pi / 2)
        flat = np.maximum(v - ROLL - ROUND * math.pi / 2, 0)
        return wide(np.minimum(v, ROLL)) - ROUND * (1 - np.cos(p)) - flat, np.minimum(v, ROLL) + ROUND * np.sin(p) + flat * .03

    def side(z0, r0, z1, r1, lift=0.0):
        def at(a, v):
            z, inn = round_ends(a, z0, r0, z1, r1)
            x, y = profile(v)
            k = (top(z) - 1.02) / (BELT - 1.02)
            return x + blown(z) * share(v) - .10 * smooth(-1.65, NOSE, z) * smooth(1.1, 1.45, np.asarray(v, float)) - inn + lift, np.where(y > 1.02, 1.02 + (y - 1.02) * k, y), z
        return at
    af = Polygon(arch(ZF, HUB, R, 0, 60, .88) + [(ZF - R, -.2), (ZF + R, -.2)])
    ar = Polygon(arch(ZR, HUB, R, 0, 60, .88) + [(ZR - R, -.2), (ZR + R, -.2)])
    skin, cab_side, bed_side = side(NOSE, .10, 9, 0), side(-9, 0, .515, .05), side(-9, 0, TAIL, .04)
    a0, a1, a2 = NOSE - .10 * (math.pi / 2 - 1), .515 + .05 * (math.pi / 2 - 1), TAIL + .04 * (math.pi / 2 - 1)
    d0, d1, bed0 = -.800, .285, .575
    handle = rounded(.082, .026, .012, 5, (.165, 1.352))
    vent = fillet([(-.905, 1.04), (-.845, 1.04), (-.845, 1.24), (-.885, 1.24)], .012)
    # The front clip opens above the wheel all the way to the nose; what hangs below the lamps is only a lip.
    m.panel("paint", cut([(a0 + .003, 1.00), (NOSE + .10, .90), (-2.0, .84), (d0 - GAP, .74), (d0 - GAP, OVER), (a0 + .003, OVER)], af), skin, X, holes=[vent], mirror=True, grid=.05, r=.007)
    m.panel("paint", fillet([(d0, .815), (d1, .815), (d1, OVER - .014), (d0, OVER - .014)], (.03, .05, .004, .004)), skin, X, holes=[handle], mirror=True, grid=.055, r=.007)
    m.panel("paint", [(d0, .738), (d1 + .01, .738), (d1 + .01, .808), (d0, .808)], skin, X, mirror=True, grid=.08, r=.007)
    m.panel("paint", [(d1 + GAP, .738), (a1 - .002, .738), (a1 - .002, OVER), (d1 + GAP, OVER)], cab_side, X, mirror=True, grid=.03)
    m.panel("paint", cut([(bed0, .80), (2.02, .86), (a2 - .002, .95), (a2 - .002, OVER), (bed0, OVER)], ar), bed_side, X, mirror=True, grid=.05, r=.007)
    # The inside of the fenders: thin as they are, they are seen from behind.
    m.panel("chassis", cut([(NOSE + .04, 1.01), (NOSE + .12, .915), (-2.0, .855), (d0 - .02, .755), (d0 - .02, 1.40), (NOSE + .04, 1.33)], af.buffer(.004)), side(NOSE, .10, 9, 0, -.012), -X, r=0, depth=0, mirror=True, grid=.07)
    m.panel("chassis", cut([(bed0 + .02, .815), (2.01, .875), (TAIL - .02, .955), (TAIL - .02, 1.42), (bed0 + .02, 1.42)], ar.buffer(.004)), side(-9, 0, TAIL, .04, -.012), -X, r=0, depth=0, mirror=True, grid=.07)
    m.panel("seam", [(-.86, .78), (.48, .78), (.48, 1.45), (-.86, 1.45)], side(-9, 0, 9, 0, -.022), X, r=0, depth=0, mirror=True, grid=.2)
    m.panel("seam", [(-.915, 1.03), (-.835, 1.03), (-.835, 1.25), (-.915, 1.25)], side(-9, 0, 9, 0, -.030), X, r=0, depth=0, mirror=True, grid=.2)
    for k in range(5):
        p = loop3([(-.905, 1.065 + k * .038), (-.840, 1.065 + k * .038)], side(-9, 0, 9, 0, -.006))
        m.sweep("black", p, rounded(.002, .013, .001, 2), unit((1, .7, 0)), mirror=True)
    for hz, sk, ahead, behind in ((ZF, skin, .98, .75), (ZR, bed_side, .81, .94)):  # A rubber edge round the openings, and the dark above the wheels.
        pts = [q for q in arch(hz, HUB, R, .001, 70, .88) if q[1] > (ahead if q[0] < hz else behind)]
        m.sweep("black", loop3(pts, sk), [(-.013, -.010), (.010, -.010), (.013, .004), (.004, .012), (-.010, .009)], X, mirror=True, crease=60)
        pts = [q for q in arch(hz, HUB, R, .004, 60, .88) if q[1] > .86]
        centre = V(0, HUB, hz)
        m.loft("chassis", [[(x_, y, z) for z, y in pts] for x_ in np.linspace(.50, .86, 4)], lambda c: (centre - c) * (0, 1, 1), mirror=True, crease=50)
        wall = [(.50, y, z) for z, y in pts]
        turn = np.cross(V(*wall[1]) - wall[0], V(*wall[2]) - wall[0])[0]
        m.add("chassis", wall, [tuple(range(len(wall)))[::1 if turn > 0 else -1]], mirror=True)
    x = float(wide(1.352))
    m.panel("black", grown(handle, -.002), lambda u, v: (x - .003 - .018 * smooth(0, .018, .026 - np.abs(v - 1.352)) * smooth(0, .02, .082 - np.abs(u - .165)), v, u), X, r=0, depth=0, grid=.012, mirror=True, crease=60)
    m.block("chrome", (x - .010, 1.341, .100), (x + .007, 1.365, .230), .007, 3, mirror=True)
    m.panel("paint", [(-.83, .82), (.83, .82), (.84, BELT), (-.84, BELT)], lambda u, v: (u, v, .5155 + 0 * u), Z, r=.004, depth=.01, grid=.15)
    # Colours: two slashes that rise towards the tail, and a plate for the start number.
    lift_f, lift_b = side(NOSE, .10, 9, 0, .0012), side(-9, 0, TAIL, .04, .0025)
    for q in ([(-.780, 1.010), (.262, 1.170), (.262, 1.262), (-.780, 1.050)], [(-.780, .905), (.262, 1.080), (.262, 1.130), (-.780, .925)]):
        m.panel("stripe", cut(q, Polygon(circle(.170, 40, (-.22, 1.125))).buffer(.018), Polygon(handle).buffer(.01)), lift_f, X, r=0, depth=0, mirror=True, grid=.06)
        rest = Polygon(q).difference(Polygon(circle(.170, 40, (-.22, 1.125))).buffer(.018))
        for g in sorted(rest.geoms, key=lambda g: g.area)[:-1] if hasattr(rest, "geoms") else []:
            m.panel("stripe", list(g.exterior.coords[:-1]), lift_f, X, r=0, depth=0, mirror=True, grid=.06)
    for q in ([(.600, 1.250), (1.10, 1.330), (1.62, 1.375), (2.06, 1.395), (2.06, 1.440), (.600, 1.330)], [(.600, 1.160), (.78, 1.190), (.80, 1.235), (.600, 1.205)]):
        m.panel("stripe", cut(q, ar.buffer(.02)), lift_b, X, r=0, depth=0, mirror=True, grid=.05)
    m.panel("plate", circle(.170, 48, (-.22, 1.125)), side(-9, 0, 9, 0, .0012), X, r=0, depth=0, mirror=True, grid=.06)
    m.sweep("black", loop3(circle(.166, 48, (-.22, 1.125)), side(-9, 0, 9, 0, .0010)), [(-.004, 0), (.004, 0), (0, .0012)], X, closed=True, mirror=True)
    for sx in (1, -1):  # A seven, the right way round on both sides.
        s_ = side(-9, 0, 9, 0, .0020)
        f = lambda pts: [(-.22 + sx * a * -1, 1.125 + b) for a, b in pts]
        for q in ([(-.070, .062), (.072, .062), (.072, .098), (-.070, .098)], [(.028, .062), (.072, .062), (-.006, -.100), (-.052, -.100)]):
            q = f(q)
            q = q if Polygon(q).exterior.is_ccw else q[::-1]
            face = (lambda u, v: s_(u, v)) if sx > 0 else (lambda u, v: (-s_(u, v)[0], s_(u, v)[1], s_(u, v)[2]))
            m.panel("black", q, face, X * sx, r=0, depth=0, grid=.05)

    # ---- hood: a dark strip against the glare, two ducts, four pins
    hood_y = lambda u, v: top(v) + .0015 + .020 * (1 - (u / .82) ** 2) + .020 * smooth(.50, .40, np.abs(u)) * smooth(NOSE + .1, NOSE + .5, v) - .030 * smooth(NOSE + .11, NOSE, v)
    edge = lambda z: float(side(-9, 0, 9, 0)(z, OVER)[0]) - GAP - .10 * (1 - math.sqrt(max(1 - max((NOSE + .10 - z) / .10, 0) ** 2, 0)))
    zs = [*np.linspace(NOSE + .010, NOSE + .10, 7), *np.linspace(NOSE + .2, -1.008, 11)]
    ducts = [fillet([(s * .255 - .020, -1.62), (s * .255 + .020, -1.62), (s * .255 + .075, -1.30), (s * .255 - .075, -1.30)], .012) for s in (1, -1)]
    m.panel("paint", [(edge(z), z) for z in zs] + [(-edge(z), z) for z in zs[::-1]], lambda u, v: (u, hood_y(u, v), v), Y, holes=ducts, r=.007, depth=.03, grid=.05)
    for d in ducts:
        m.panel("black", grown(d, -.001), lambda u, v: (u, hood_y(u, v) - .004 - .050 * smooth(-1.64, -1.32, v), v), Y, r=0, depth=0, grid=.04)
    glare = [(-.165, -1.94), (.165, -1.94), (.395, -1.02), (-.395, -1.02)]
    m.panel("stripe", cut(glare, *[Polygon(grown(d, .012)) for d in ducts]), lambda u, v: (u, hood_y(u, v) + .0009, v), Y, r=0, depth=0, grid=.06)
    m.panel("seam", [(.82, NOSE + .12), (.82, -.94), (-.82, -.94), (-.82, NOSE + .12)], lambda u, v: (u, top(v) - .030, v), Y, r=0, depth=0, grid=.25)
    for z in (-1.98, -1.10):
        y = float(hood_y(.60, z))
        m.turned("chrome", [(0, .022), (.003, .021), (.004, .010), (.026, .008), (.028, 0)], (.60, y, z), Y, 18, mirror=True)
        m.tube("chrome", [(.60, y + .016, z), (.632, y + .012, z + .012), (.660, y + .004, z + .030)], .003, 6, mirror=True)
    cow = lambda u, v: (u, BELT - .004 + .018 * (1 - (u / .82) ** 2) + .008 * smooth(-1.0, -.92, v), v)
    m.panel("black", [(-.80, -.995), (.80, -.995), (.80, -.900), (-.80, -.900)], cow, Y, r=.004, depth=.02, grid=.06)
    for x_ in np.arange(-.60, .61, .03):
        m.block("seam", (x_ - .008, float(cow(x_, -.95)[1]) - .003, -.985), (x_ + .008, float(cow(x_, -.95)[1]) + .003, -.925), .001, 1)

    # ---- the nose leans back; one dark band holds the lamps and the air intake
    hi = float(top(NOSE))
    lean = lambda u, v, d=0.0: (u, v, NOSE + .002 + .16 * (np.asarray(u) / .95) ** 4 + .20 * (hi - np.asarray(v)) * smooth(1.02, 1.25, v) * .5 - .040 * smooth(1.10, .98, v) - d + .018 * smooth(hi - .04, hi, v))
    rim = [(.905, .985), (.900, 1.10), (.850, 1.195), (.800, hi - .010), (.755, hi + .004)]
    band = rounded(.770, .060, .030, 6, (0, 1.142))
    m.panel("paint", fillet(rim + [(-a, b) for a, b in rim[::-1]], (.02, 0, .02, .02, 0, 0, .02, .02, 0, .02)), lambda u, v: lean(u, v), -Z, holes=[band], r=.008, depth=.045, grid=.04)
    m.panel("black", grown(band, -.002), lambda u, v: lean(u, v, -.030), -Z, holes=[rounded(.400, .040, .012, 4, (0, 1.142))], r=.004, depth=.03, grid=.05)
    m.block("seam", (-.42, 1.09, NOSE + .10), (.42, 1.20, NOSE + .105), .001, 1)
    for x_ in np.linspace(-.36, .36, 10):
        m.block("black", (x_ - .004, 1.100, NOSE + .046), (x_ + .004, 1.184, NOSE + .075), .002, 1)
    zl = float(lean(.565, 1.142)[2])
    square_lamp(m, .565, 1.142, zl + .010, .122, .046, .016, .050, bezel="black")
    lens_block(m, "amber", .705, .750, 1.098, 1.186, lambda a, b, w: (a, b, zl + .070 - w), -Z, .030, 4, .008)
    # Open below: the radiator and the frame are there to be cooled and hit.
    m.block("chassis", (-.46, .80, NOSE + .10), (.46, 1.08, NOSE + .16), .006)
    for y in np.arange(.815, 1.07, .014):
        m.block("seam", (-.44, y, NOSE + .092), (.44, y + .004, NOSE + .102), 0)
    m.panel("seam", [(-.86, .84), (.86, .84), (.86, 1.20), (-.86, 1.20)], lambda u, v: (u, v, NOSE + .19 + 0 * u), -Z, r=0, depth=0, grid=.3)

    # ---- tube bumper, plate, two big lamps
    t = .024
    low = bent([(-.46, .700, -1.98), (-.44, .690, -2.26), (-.36, .800, -2.415), (.36, .800, -2.415), (.44, .690, -2.26), (.46, .700, -1.98)], .10, 7)
    high = bent([(-.60, 1.000, -1.96), (-.58, 1.010, -2.26), (-.44, 1.035, -2.385), (.44, 1.035, -2.385), (.58, 1.010, -2.26), (.60, 1.000, -1.96)], .10, 7)
    m.tube("black", low, t, 16, 0)
    m.tube("black", high, t, 16, 0)
    for x_ in (.13, .40):
        m.tube("black", [(x_, .800, -2.410), (x_, 1.035, -2.385)], .017, 12, mirror=True)
    m.tube("black", bent([(.575, 1.012, -2.24), (.78, .985, -2.16), (.90, .965, -1.98)], .10, 6), .019, 12, 0, mirror=True)
    m.tube("black", [(.42, .695, -2.27), (.575, 1.010, -2.25)], .015, 10, mirror=True)
    round_lamp(m, (.268, .918, -2.405), .100, shell="black", ring="black")
    m.block("black", (.256, .805, -2.40), (.280, .84, -2.36), .003, mirror=True)
    sheet = bent([(0, .775, -2.425), (0, .660, -2.330), (0, .545, -1.98), (0, .535, -1.40)], .12, 7)
    m.sweep("chrome", sheet, rounded(.360, .0035, .002, 2), Y, crease=40)
    for x_ in (-.24, 0, .24):
        for k in (3, 8):
            p, q = sheet[k], sheet[k + 1]
            n = unit(np.cross(q - p, X))
            n = n if n[1] < 0 else -n
            m.turned("chrome", [(.002, .046), (.007, .040), (.003, .030)], (p + q) / 2 + V(x_, 0, 0), n, 24)
            m.turned("seam", [(.0045, .030), (.0046, 0)], (p + q) / 2 + V(x_, 0, 0), n, 24)
    for s in (1, -1):  # Tow straps.
        m.sweep("tail", bent([(s * .30, .800, -2.43), (s * .30, .775, -2.49), (s * .30, .70, -2.475), (s * .30, .72, -2.42)], .03, 5), rounded(.016, .003, .002, 2), X, crease=60)

    # ---- the cab
    g = Greenhouse(BELT, 2.055, .836, .712, -.925, -.420, .513, .425, .060, .014)
    door_top = fillet(g.inside("right", .055, .835, -.02, .940), (0, 0, .035, .045))
    hole = fillet(g.inside("right", .165, .775, .050, .870), (.035, .035, .05, .05))
    m.panel("paint", cut(g.outline("right"), Polygon(grown(door_top, GAP))), g.surface("right"), X, r=.004, depth=.016, grid=.06, mirror=True)
    m.panel("paint", door_top, g.surface("right", .002), X, holes=[hole], r=.006, depth=.03, grid=.05, mirror=True)
    window(m, g, "right", hole, .002, mirror=True)
    m.panel("seam", g.inside("right", .02, .97, .02, .96), g.surface("right", -.020), X, holes=[grown(hole, .004)], r=0, depth=0, grid=.3, mirror=True)
    m.sweep("seam", loop3(g.inside("right", .06, .83, .012, .5)[:2], g.surface("right", .004)), rounded(.010, .010, .005, 3), g.way("right"), mirror=True, crease=60)
    shield = fillet(g.inside("front", .030, .970, .050, .945), .055)
    m.panel("paint", g.outline("front"), g.surface("front"), -Z, holes=[shield], r=.004, depth=.012, grid=.06)
    window(m, g, "front", shield, 0, wide=.019)
    top_strip = g.inside("front", .035, .965, .80, .94)
    m.panel("stripe", fillet(top_strip, (.004, .004, .05, .05)), g.surface("front", .0005), -Z, r=0, depth=0, grid=.08)
    back = fillet(g.inside("back", .110, .890, .140, .875), .060)
    m.panel("paint", g.outline("back"), g.surface("back"), Z, holes=[back], r=.004, depth=.012, grid=.06)
    window(m, g, "back", back, 0, wide=.017)
    g.posts(m)
    mid = .002
    m.panel("paint", rounded(.722, .455, .080, 9, (0, mid)), lambda u, v: (u, 2.118 - .034 * (u / .72) ** 2 - .030 * np.abs((v - mid) / .455) ** 2, v), Y, r=.044, depth=.070, grid=.04, steps=6)
    m.block("interior", (-.70, 2.025, -.405), (.70, 2.046, .405), .01)
    m.block("black", (-.16, 2.105, -.10), (.16, 2.150, .16), .022, 3)  # An air scoop.
    m.block("seam", (-.135, 2.122, -.106), (.135, 2.142, -.09), .004, 1)
    cabin(m, .765, .900, BELT - .012, -.90, .490, -.36, (-.36, 1.565, -.440), .58, 1.02, -.02, 2.035, (-.600, -.940), glove=False)
    for a, b in (((.715, 1.50, -.80), (.625, 2.015, -.33)), ((.625, 2.015, -.33), (.625, 2.015, .36)), ((.625, 2.015, .36), (.735, 1.05, .43)), ((.735, 1.42, -.55), (.735, 1.10, .42))):
        m.tube("stripe", [a, b], .019, 12, mirror=True)  # The cage inside.
    m.tube("stripe", [(-.625, 2.012, .36), (.625, 2.012, .36)], .019, 12)
    P = lambda u, v: loop3([g.inside("front", u, u, v, v)[0]], g.surface("front", .004))[0]
    wiper(m, P(.36, -.030), P(.42, .27), P(.12, .16), P(.72, .30), g.way("front"))
    door_mirror(m, (.850, 1.520, -.700), (.945, 1.545, -.710), (1.000, 1.640, -.695), .090, .058, .075)
    s_ = g.surface("right", .010)  # A net in the driver's window.
    corners = g.inside("right", .185, .755, .10, .83)
    A, B, C, D = (np.array(q) for q in corners)
    for k in np.linspace(0, 1, 8):
        for a, b in ((A * (1 - k) + B * k, D * (1 - k) + C * k), (A * (1 - k) + D * k, B * (1 - k) + C * k)):
            q = loop3([tuple(a * (1 - w) + b * w) for w in np.linspace(0, 1, 7)], s_) * (-1, 1, 1)
            m.sweep("black", q, rounded(.0065, .0016, .001, 2), g.way("right") * (-1, 1, 1), crease=60)
    # Four lamps on the roof.
    bar = bent([(-.735, 2.060, -.300), (-.700, 2.165, -.330), (.700, 2.165, -.330), (.735, 2.060, -.300)], .06, 6)
    m.tube("black", bar, .017, 12, 0)
    for x_ in (.165, .490):
        round_lamp(m, (x_, 2.255, -.375), .082, ring="black")
        m.block("black", (x_ - .012, 2.170, -.355), (x_ + .012, 2.205, -.315), .003, mirror=True)
    m.panel("amber", circle(.070, 30, (.490, 2.255)), lambda u, v: (u, v, -.402 + 0 * u), -Z, r=.003, depth=.006, grid=.05, mirror=True)  # Yellow covers on the outer two.

    # ---- the bed: an open tub with the cage, the dampers and the spare wheels
    floor, inn, b0, b1 = 1.050, .800, .620, 2.075
    m.panel("bed", [(-inn, b0), (inn, b0), (inn, b1), (-inn, b1)], lambda u, v: (u, floor + 0 * u, v), Y, r=0, depth=0, grid=.1, holes=[rounded(.10, .17, .03, 5, (s * .50, 1.18)) for s in (1, -1)])
    m.panel("bed", [(b0, floor), (b1, floor), (b1, BELT - .01), (b0, BELT - .01)], lambda u, v: (inn + 0 * u, v, u), -X, r=0, depth=0, grid=.15, mirror=True)
    m.panel("bed", [(-inn, floor), (inn, floor), (inn, BELT - .01), (-inn, BELT - .01)], lambda u, v: (u, v, b0 + 0 * u), Z, r=0, depth=0, grid=.15)
    m.panel("paint", [(-.835, .82), (.835, .82), (.835, BELT - .002), (-.835, BELT - .002)], lambda u, v: (u, v, bed0 + .002 + 0 * u), -Z, r=.004, depth=.02, grid=.2)
    m.panel("paint", [(bed0 + .004, .790), (TAIL - .02, .790), (TAIL - .02, .842), (bed0 + .004, .842)], lambda u, v: (v, BELT + .002 + 0 * u, u), Y, r=.005, depth=.03, grid=.12, mirror=True)
    m.panel("paint", [(-.79, bed0 + .004), (.79, bed0 + .004), (.79, b0 + .010), (-.79, b0 + .010)], lambda u, v: (u, BELT + .002 + 0 * u, v), Y, r=.005, depth=.03, grid=.15)
    m.block("paint", (.795, .90, TAIL - .035), (.868, BELT - .005, TAIL + .004), .010, 3, mirror=True)
    m.block("bed", (-.80, .985, TAIL - .06), (.80, 1.060, TAIL - .015), .006)
    hoop = bent([(-.700, floor, .715), (-.665, 2.035, .715), (.665, 2.035, .715), (.700, floor, .715)], .16, 9)
    m.tube("black", hoop, .027, 16, 0)
    m.tube("black", bent([(.660, 1.975, .725), (.690, 1.640, 1.50), (.720, 1.360, 1.985), (.730, floor, 2.020)], .12, 6), .024, 14, 0, mirror=True)
    m.tube("black", [(-.700, 1.500, 1.735), (.700, 1.500, 1.735)], .020, 12)
    m.tube("black", [(-.684, 1.560, .715), (.684, 1.560, .715)], .020, 12)
    m.tube("black", [(-.660, 1.990, .725), (.672, 1.580, .725)], .018, 12)
    m.tube("black", [(-.655, 1.985, .735), (.700, 1.500, 1.735)], .018, 12)
    for a, b in (((.420, .560, 1.360), (.530, 1.640, .985)),):
        m.tube("black", [(-.690, 1.655, .985), (.690, 1.655, .985)], .018, 12)
        damper(m, a, b, .036, True)
        damper(m, (.560, .600, 1.42), (.640, 1.640, 1.02), .034)
        for k in range(4):  # The little pipes along the outer one.
            n = unit(V(.640, 1.640, 1.02) - V(.560, .600, 1.42))
            p = V(.560, .600, 1.42) + n * (.24 + k * .055)
            m.tube("chrome", bent([p + V(.030, 0, 0), p + V(.052, 0, 0) + n * .02, p + V(.052, 0, 0) + n * (.24 - k * .03), p + V(.030, 0, 0) + n * (.26 - k * .03)], .02, 4), .006, 8, 0, mirror=True)
        m.tube("stripe", [(.735, 1.12, .78), (.735, 1.42, .78)], .032, 16, mirror=True)
    for z_, y_ in ((1.415, 1.300), (1.735, 1.345)):  # Two spares, one behind the other, leaning forwards.
        tilted(m, lambda one, z_=z_, y_=y_: tyre_lying(one, (0, y_, z_), .440, .125, .225, 24), (0, y_, z_), .95)
    m.sweep("tail", bent([(-.13, 1.08, 1.16), (-.13, 1.62, 1.36), (-.13, 1.74, 1.72), (-.13, 1.42, 1.99), (-.13, 1.06, 2.03)], .10, 6), rounded(.018, .003, .001, 2), X, crease=60)
    m.sweep("tail", bent([(.13, 1.08, 1.16), (.13, 1.62, 1.36), (.13, 1.74, 1.72), (.13, 1.42, 1.99), (.13, 1.06, 2.03)], .10, 6), rounded(.018, .003, .001, 2), X, crease=60)
    m.block("stripe", (-.62, floor, .655), (-.10, 1.30, .92), .020, 3)  # Fuel cell and its cap.
    m.turned("chrome", [(0, .045), (.012, .044), (.022, .036), (.024, 0)], (-.36, 1.30, .79), Y, 22)
    m.tube("chrome", [(.02, floor + .05, .800), (.62, floor + .05, .800)], .016, 10)  # A long jack along the front.
    m.block("tail", (.24, floor + .015, .775), (.36, floor + .11, .830), .010)
    # Dust lamp on the cage, lamps on the tail.
    m.block("black", (-.105, 2.060, .700), (.105, 2.120, .745), .008, 3)
    m.panel("amber", rounded(.092, .022, .008, 4, (0, 2.090)), lambda u, v: (u, v, .752 + 0 * u), Z, r=.004, depth=.010, grid=.03)
    for y, mat, r_ in ((1.360, "tail", .052), (1.235, "tail", .052), (1.120, "reverse", .044)):
        c = V(.830, y, TAIL + .002)
        m.turned("black", [(-.02, r_ * 1.12), (.006, r_ * 1.12), (.012, r_ * 1.02), (.010, r_ * .92)], c, Z, 26, mirror=True)
        m.turned(mat, [(.007, r_ * .93), (.015, r_ * .72), (.020, r_ * .38), (.022, 0)], c, Z, 24, mirror=True)
    # Rear bumper of tubes.
    m.tube("black", bent([(-.80, .930, 1.96), (-.74, .860, 2.20), (.74, .860, 2.20), (.80, .930, 1.96)], .10, 7), t, 14, 0)
    m.tube("black", bent([(-.42, .70, 1.96), (-.40, .660, 2.16), (.40, .660, 2.16), (.42, .70, 1.96)], .08, 6), .020, 12, 0)
    for x_ in (.36,):
        m.tube("black", [(x_, .660, 2.155), (x_, .860, 2.198)], .016, 10, mirror=True)
    plate(m, (0, .770, 2.190), (0, 0, 1), .150, .050)

    # ---- frame, arms and dampers: they can be seen from every side
    frame(m, .36, .640, .780, -2.02, 2.02, [(-1.85, .71), (-.80, .69), (.30, .69), (1.95, .72)], .07, ((ZR, .10),))
    m.block("chassis", (-.76, .750, -.80), (.76, .900, .50), .02)
    m.block("chassis", (-.32, .58, -1.85), (.32, 1.18, -.98), .05, 3)
    m.block("chassis", (-.19, .58, -.98), (.21, .80, -.25), .05, 3)
    m.turned("chassis", [(-.82, 0), (-.82, .038), (.82, .038), (.82, 0)][::-1], (0, .620, .56), (0, -.10, 1), 16)
    for y0, y1, z_ in ((.62, .42, 0), (.88, .64, .02)):  # Front arms.
        m.tube("stripe", [(.36, y0, ZF - .22), (.82, y1, ZF + z_)], .021, 12, mirror=True)
        m.tube("stripe", [(.36, y0, ZF + .24), (.82, y1, ZF + z_)], .021, 12, mirror=True)
    damper(m, (.66, .52, ZF + .10), (.52, 1.12, ZF + .14), .034, True)
    damper(m, (.68, .52, ZF - .10), (.56, 1.10, ZF - .16), .030)
    m.turned("chassis", [(-.09, 0), (-.09, .10), (.09, .10), (.09, 0)][::-1], (.80, HUB, ZF), X, 20, mirror=True)
    m.tube("stripe", bent([(.40, .690, .42), (.52, .600, 1.0), (.58, .515, 1.46)], .20, 5), .036, 14, 0, mirror=True)  # Trailing arms.
    m.tube("chassis", bent([(.24, .60, -.95), (.24, .56, 0), (.30, .60, .6), (.62, .74, .95), (.90, .76, 1.02)], .12, 6), .030, 12, 0)
    m.turned("chrome", [(-.05, .032), (.06, .038), (.065, .036), (.065, .031), (-.04, .028)][::-1], (.905, .760, 1.022), unit((1, 0, .12)), 18)
    m.heaviest(6)
    m.write("truck_jackrabbit", others=wheels_around([(s * .96, HUB, z) for s in (1, -1) for z in (ZF, ZR)], HUB, .16))
