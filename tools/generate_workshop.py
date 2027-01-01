#!/usr/bin/env python3
"""Makes the barn in which the trucks of the garage stand, as coarse props for refine_props.py (needs numpy).

    python3 tools/generate_workshop.py && python3 tools/refine_props.py workshop_barn workshop_bench workshop_stock

The camera of the garage stays in front, so only what it can see is worked out: the gable wall with the open door, the side
walls, the roof trusses, and what a rally team keeps along the walls. The truck stands in the middle, on a turntable. Colours
say what a thing is made of: see RULES in refine_props.py.
"""
import math
from pathlib import Path

import numpy as np

from generate_placeholder_assets import Mesh

OUT = Path(__file__).resolve().parent / "coarse_props"
BACK, FRONT, SIDE, EAVES, RIDGE = -7.2, 11.0, 9.4, 4.1, 6.5  # Of the barn, metres.
DOOR = (-7.3, -2.5, 3.55)  # From, to, height.

BOARDS, POST, ROOF, IRON = (.415, .345, .270), (.375, .290, .205), (.560, .565, .560), (.330, .335, .345)
BENCH, PEG, ORANGE, BLUE = (.520, .405, .270), (.200, .285, .300), (.800, .360, .080), (.130, .270, .420)
STEEL, RUST, BLACK, CARD = (.620, .625, .630), (.420, .235, .140), (.060, .060, .065), (.560, .440, .310)
RED, CREAM, GREEN, BOARD = (.620, .120, .085), (.800, .760, .640), (.220, .330, .230), (.105, .185, .175)


class Props(Mesh):
    def painted(self, colour, draw, *args, **kw):
        before = len(self.tris.get("prop", []))
        draw("prop", *args, **kw)
        self.tris["prop"][before:] = [(p, n, (colour,) * 3) for p, n, _ in self.tris["prop"][before:]]

    def block(self, colour, lo, hi, taper=0.0):
        self.painted(colour, self.box, lo, hi, taper)

    def bar(self, colour, a, b, half):
        self.painted(colour, self.beam, a, b, half)

    def tube(self, colour, a, b, r0, r1=None, sides=16, caps=True):
        """A round bar, a drum or a cone from a to b."""
        a, b, r1 = np.array(a, float), np.array(b, float), r0 if r1 is None else r1
        d = (b - a) / np.linalg.norm(b - a)
        u = np.cross(d, (0, 1, 0) if abs(d[1]) < .9 else (1, 0, 0))
        u /= np.linalg.norm(u)
        w = np.cross(d, u)
        ring = [math.cos(t) * u + math.sin(t) * w for t in np.arange(sides) * 2 * math.pi / sides]
        for i in range(sides):
            p, q = ring[i], ring[(i + 1) % sides]
            self.quad("prop", a + p * r0, a + q * r0, b + q * r1, b + p * r1, colour)
            if caps:
                self.tri("prop", a, a + q * r0, a + p * r0, colour)
                self.tri("prop", b, b + p * r1, b + q * r1, colour)

    def coil(self, colour, middle, r, thick, turns=3, facing=(0, 0, 1)):
        """Rope or hose, hung up in loops."""
        middle, facing = np.array(middle, float), np.array(facing, float)
        u = np.cross(facing, (0, 1, 0))
        u /= np.linalg.norm(u)
        w = np.cross(u, facing)
        for k in range(turns):
            c, rr, n = middle + facing * thick * (1 + 1.7 * k) - w * .012 * k, r * (1 - .05 * k), 18
            ring = [c + rr * (math.cos(t) * u + 1.12 * math.sin(t) * w) for t in np.arange(n) * 2 * math.pi / n]
            for i in range(n):
                self.tube(colour, ring[i], ring[(i + 1) % n], thick, sides=6, caps=False)

    def save(self, name):
        global MODELS
        import generate_placeholder_assets as g
        old, g.MODELS = g.MODELS, OUT
        self.write(name, {"prop": ((1, 1, 1), 0, 1.0)}, colours=True)
        g.MODELS = old
        print(f"  {name}: {sum(len(t) for t in self.tris.values())} triangles")


def roof_height(x):
    return RIDGE + (EAVES - RIDGE) * abs(x) / SIDE


def barn():
    m = Props()
    # The gable wall, in bays between the posts, so that its corners get darker.
    posts = [-SIDE, DOOR[0], DOOR[1], 0.6, 3.6, 6.6, SIDE]
    for a, b in zip(posts, posts[1:]):
        low = DOOR[2] + .28 if a == DOOR[0] else 0.0
        steps = np.linspace(a, b, 5)
        for c, d in zip(steps, steps[1:]):  # Its upper edge follows the roof.
            for z, n in ((BACK, 1),):
                m.quad("prop", (c, low, z), (d, low, z), (d, roof_height(d), z), (c, roof_height(c), z), BOARDS)
                m.quad("prop", (d, low, z - .05), (c, low, z - .05), (c, roof_height(c), z - .05), (d, roof_height(d), z - .05), BOARDS)
    for x in posts:
        m.block(POST, (x - .10, 0, BACK), (x + .10, roof_height(x), BACK + .20))
    for y in (1.35, 2.75, 4.1):
        for a, b in zip(posts, posts[1:]):
            if a == DOOR[0] and y < 3.6:
                continue
            m.block(POST, (a + .10, y - .07, BACK), (b - .10, y + .07, BACK + .10))
    m.block(POST, (DOOR[0] - .3, DOOR[2], BACK - .02), (DOOR[1] + .3, DOOR[2] + .28, BACK + .24))
    # The door: a leaf that runs on a rail, pushed to the left, and the edge of the other one.
    m.block(IRON, (DOOR[0] - 2.2, DOOR[2] + .30, BACK + .26), (DOOR[1] + 1.5, DOOR[2] + .36, BACK + .32))
    for x0, x1 in ((DOOR[0] - 1.9, DOOR[0] + .35),):
        for i in range(9):
            w = (x1 - x0) / 9
            m.block(RED, (x0 + i * w + .004, .06, BACK + .30), (x0 + (i + 1) * w - .004, DOOR[2] + .1, BACK + .335))
        for y in (.30, 1.75, 3.25):
            m.block(CREAM, (x0, y - .08, BACK + .335), (x1, y + .08, BACK + .365))
        for a, b in (((x0 + .06, .38), (x1 - .06, 1.67)), ((x0 + .06, 1.83), (x1 - .06, 3.17))):
            m.bar(CREAM, (*a, BACK + .35), (*b, BACK + .35), .035)
        for x in (x0 + .3, x1 - .3):
            m.block(IRON, (x - .04, DOOR[2] - .05, BACK + .34), (x + .04, DOOR[2] + .42, BACK + .36))
            m.tube(IRON, (x, DOOR[2] + .42, BACK + .25), (x, DOOR[2] + .42, BACK + .35), .07)
    # Side walls and roof, corrugated.
    bays = [BACK, -4.2, -1.2, 1.8, 4.8, 7.8, FRONT]
    for side in (-1, 1):
        for a, b in zip(bays, bays[1:]):
            lo, hi = (a, b) if side < 0 else (b, a)
            m.quad("prop", (side * SIDE, 0, hi), (side * SIDE, 0, lo), (side * SIDE, EAVES, lo), (side * SIDE, EAVES, hi), BOARDS)
            for y in (1.35, 2.75):
                m.block(POST, (min(side * SIDE, side * (SIDE - .1)), y - .07, a + .1), (max(side * SIDE, side * (SIDE - .1)), y + .07, b - .1))
            top, foot = (0, RIDGE), (side * (SIDE + .1), EAVES - .02)
            q = [(foot[0], foot[1], a), (foot[0], foot[1], b), (top[0], top[1], b), (top[0], top[1], a)]
            m.quad("prop", *(q[::-1] if side < 0 else q), ROOF)
        for z in bays:
            m.block(POST, (min(side * SIDE, side * (SIDE - .2)), 0, z - .1), (max(side * SIDE, side * (SIDE - .2)), EAVES, z + .1))
        for k in range(1, 5):  # Purlins.
            x = side * SIDE * k / 5
            m.block(POST, (x - .05, roof_height(x) - .16, BACK), (x + .05, roof_height(x) - .03, FRONT))
    for z in bays[1:-1]:  # Trusses.
        m.block(POST, (-SIDE + .1, EAVES - .12, z - .06), (SIDE - .1, EAVES + .10, z + .06))
        for side in (-1, 1):
            m.bar(POST, (side * (SIDE - .1), EAVES + .02, z), (0, RIDGE - .22, z), .075)
            m.bar(POST, (side * 3.1, EAVES + .1, z), (side * .1, RIDGE - .5, z), .05)
            m.bar(POST, (side * 3.1, EAVES + .1, z), (side * 4.9, roof_height(4.9) - .22, z), .05)
            m.bar(POST, (side * (SIDE - .15), EAVES - 1.1, z), (side * (SIDE - 1.2), EAVES - .08, z), .055)
        m.block(POST, (-.06, EAVES + .1, z - .05), (.06, RIDGE - .3, z + .05))
    # The wall behind the camera: only the paint of the trucks sees it.
    m.quad("prop", (SIDE, 0, FRONT), (-SIDE, 0, FRONT), (-SIDE, EAVES, FRONT), (SIDE, EAVES, FRONT), BOARDS)
    m.tri("prop", (SIDE, EAVES, FRONT), (-SIDE, EAVES, FRONT), (0, RIDGE, FRONT), BOARDS)
    # Lamps: enamelled shades on pipes.
    for x, z in LAMPS:
        m.tube(IRON, (x, 3.62, z), (x, EAVES + .1, z), .014, sides=8)
        m.tube(GREEN, (x, 3.40, z), (x, 3.58, z), .27, .07, sides=20, caps=False)
        m.tube(CREAM, (x, 3.575, z), (x, 3.395, z), .065, .262, sides=20, caps=False)
        m.tube(GREEN, (x, 3.58, z), (x, 3.68, z), .07, .045, sides=16)
    # The team's board over the bench.
    m.block(BOARD, (-1.45, 2.78, BACK + .20), (3.55, 3.70, BACK + .235))
    for lo, hi in (((-1.50, 2.73), (3.60, 2.79)), ((-1.50, 3.69), (3.60, 3.75)), ((-1.50, 2.79), (-1.44, 3.69)), ((3.54, 2.79), (3.60, 3.69))):
        m.block(CREAM, (*lo, BACK + .20), (*hi, BACK + .26))
    # Pennants from truss to truss.
    colours = [ORANGE, CREAM, BLUE, CREAM]
    for z, sag in ((-4.05, .22),):
        spots = [(x, EAVES - .02 - sag * (1 - (x / 8.6) ** 2), z) for x in np.linspace(-8.6, 8.6, 35)]
        for i, (a, b) in enumerate(zip(spots, spots[1:])):
            m.tube(CREAM, a, b, .006, sides=5, caps=False)
            c = ((a[0] + b[0]) / 2, min(a[1], b[1]) - .30, z + .02 * math.sin(i * 2.1))
            m.tri("prop", (a[0] + .05, a[1], z), c, (b[0] - .05, b[1], z), colours[i % 4])
            m.tri("prop", (b[0] - .05, b[1], z - .004), (c[0], c[1], c[2] - .004), (a[0] + .05, a[1], z - .004), colours[i % 4])
    m.save("workshop_barn")


LAMPS = ((-4.4, -2.7), (.6, -2.7), (5.6, -2.7))


def wrench(m, x, y, z, long, tone=STEEL):
    m.block(tone, (x - .011, y - long, z), (x + .011, y, z + .012))
    m.tube(tone, (x, y, z), (x, y, z + .014), .030, sides=10)
    m.tube(tone, (x, y - long, z), (x, y - long, z + .014), .026, sides=10)


def bench():
    m = Props()
    z0, z1 = BACK + .22, BACK + 1.0
    # Bench: thick planks on a frame, with a shelf below.
    for i in range(5):
        d = (z1 - z0) / 5
        m.block(BENCH, (-1.75, .86, z0 + i * d + .003), (2.75, .93, z0 + (i + 1) * d - .003))
    for x in (-1.65, .45, 2.6):
        for z in (z0 + .08, z1 - .10):
            m.block(POST, (x - .05, 0, z - .05), (x + .05, .86, z + .05))
        m.block(POST, (x - .035, .70, z0 + .05), (x + .035, .84, z1 - .07))
    m.block(BENCH, (-1.6, .24, z0 + .05), (2.55, .29, z1 - .12))
    m.block(POST, (-1.6, .74, z1 - .12), (2.55, .86, z1 - .08))
    # Pegboard with tools, each on its hook.
    w = BACK + .12
    m.block(PEG, (-1.62, 1.16, w - .02), (2.62, 2.58, w))
    m.block(POST, (-1.68, 1.10, w - .02), (2.68, 1.16, w + .03))
    m.block(POST, (-1.68, 2.58, w - .02), (2.68, 2.64, w + .03))
    for i, long in enumerate((.40, .36, .32, .28, .25, .22, .19, .16)):
        wrench(m, -1.44 + i * .115, 2.38, w, long)
    for i, long in enumerate((.30, .26, .24, .21, .18)):  # Screwdrivers.
        x = -.36 + i * .085
        m.tube(ORANGE if i % 2 else BLACK, (x, 2.38, w + .02), (x, 2.27, w + .02), .015, sides=10)
        m.tube(STEEL, (x, 2.27, w + .02), (x, 2.27 - long, w + .02), .004, sides=6)
    for x, head in ((.28, .055), (.46, .045)):  # Hammers.
        m.block(BENCH, (x - .014, 1.98, w + .005), (x + .014, 2.34, w + .03))
        m.block(IRON, (x - head * 1.3, 2.32, w), (x + head * 1.3, 2.32 + head * .8, w + .045))
    m.tube(STEEL, (.92, 2.22, w), (.92, 2.22, w + .006), .19, sides=28)  # A saw blade.
    m.tube(PEG, (.92, 2.22, w + .006), (.92, 2.22, w + .010), .045, sides=16)
    m.coil(BLACK, (1.42, 2.12, w), .17, .013, 4)
    m.coil(ORANGE, (1.94, 2.12, w), .16, .010, 5)
    for i in range(5):  # Clamps.
        m.block(RUST, (2.24 + i * .065, 1.80 + i * .03, w), (2.255 + i * .065, 2.38, w + .012))
        m.block(IRON, (2.215 + i * .065, 2.34, w), (2.28 + i * .065, 2.38, w + .05))
    for i in range(9):  # Small tins on the rail.
        m.tube((RED, CREAM, BLUE, STEEL)[i % 4], (-1.5 + i * .13, 1.165, w + .055), (-1.5 + i * .13, 1.27 + .02 * (i % 3), w + .055), .042, sides=14)
    m.block(CARD, (.0, 1.165, w), (.34, 1.42, w + .10))
    m.block(CREAM, (.42, 1.165, w), (.70, 1.36, w + .09))
    # On the bench: a vice, a toolbox, a carburettor in pieces, a radio.
    v = z1 - .10
    m.block(IRON, (-1.42, .93, v - .20), (-1.18, .98, v))
    m.block(BLUE, (-1.38, .98, v - .17), (-1.22, 1.10, v - .02))
    m.block(BLUE, (-1.41, 1.06, v - .02), (-1.19, 1.15, v + .03))
    m.block(BLUE, (-1.41, 1.06, v + .09), (-1.19, 1.15, v + .14))
    m.tube(STEEL, (-1.30, 1.04, v), (-1.30, 1.04, v + .24), .017, sides=10)
    m.tube(STEEL, (-1.40, 1.04, v + .23), (-1.20, 1.04, v + .23), .008, sides=8)
    m.block(RED, (-.70, .93, z0 + .20), (-.16, 1.13, z0 + .44))
    m.block(RED, (-.70, 1.135, z0 + .20), (-.16, 1.18, z0 + .44), .05)
    m.block(BLACK, (-.56, 1.18, z0 + .30), (-.30, 1.215, z0 + .34))
    m.block(STEEL, (.52, .93, z0 + .30), (.74, 1.02, z0 + .48))
    m.tube(STEEL, (.63, 1.02, z0 + .39), (.63, 1.10, z0 + .39), .07, sides=16)
    m.tube(ORANGE, (.98, .93, z0 + .40), (.98, .98, z0 + .40), .14, sides=20)
    m.tube(CREAM, (.98, .98, z0 + .40), (.98, .995, z0 + .40), .11, sides=20)
    m.block(CREAM, (1.62, .93, z0 + .10), (2.02, 1.16, z0 + .26))
    m.block(BLACK, (1.66, .96, z0 + .26), (1.84, 1.12, z0 + .268))
    m.tube(STEEL, (1.93, 1.07, z0 + .26), (1.93, 1.07, z0 + .28), .025, sides=12)
    m.bar(STEEL, (2.0, 1.16, z0 + .12), (2.16, 1.52, z0 + .10), .003)
    for i, c in enumerate((GREEN, CREAM, RED)):
        m.tube(c, (2.26 + i * .13, .93, z0 + .16 + .05 * (i % 2)), (2.26 + i * .13, 1.12, z0 + .16 + .05 * (i % 2)), .052, sides=14)
    # Below it: crates and tins.
    m.block(CARD, (-1.45, .29, z0 + .10), (-.85, .62, z0 + .50))
    m.block(BENCH, (-.70, .29, z0 + .10), (-.10, .55, z0 + .52))
    m.block(BLUE, (.62, .29, z0 + .12), (1.10, .56, z0 + .48))
    m.tube(ORANGE, (1.42, .29, z0 + .30), (1.42, .62, z0 + .30), .13, sides=18)
    m.tube(CREAM, (1.75, .29, z0 + .30), (1.75, .60, z0 + .30), .13, sides=18)
    # The tool chest, on wheels.
    x0, x1, c0, c1 = 3.02, 3.92, BACK + .25, BACK + .80
    m.block(ORANGE, (x0, .14, c0), (x1, .98, c1))
    m.block(ORANGE, (x0 + .05, 1.0, c0 + .03), (x1 - .05, 1.44, c1 - .08))
    m.block(BLACK, (x0 - .01, .98, c0 - .01), (x1 + .01, 1.0, c1 + .01))
    for lo, hi, n, a, b, z in ((.17, .95, 5, x0 + .03, x1 - .03, c1), (1.03, 1.41, 4, x0 + .08, x1 - .08, c1 - .08)):
        for i in range(n):
            y0, y1 = lo + (hi - lo) * i / n + .008, lo + (hi - lo) * (i + 1) / n - .008
            m.block(ORANGE, (a, y0, z), (b, y1, z + .012))
            m.block(STEEL, (a + .10, y1 - .035, z + .012), (b - .10, y1 - .018, z + .034))
    for x in (x0 + .1, x1 - .1):
        m.tube(BLACK, (x - .02, .07, c1 - .10), (x + .02, .07, c1 - .10), .07, sides=16)
    m.save("workshop_bench")


def drum(m, x, z, colour, y=0.0):
    m.tube(colour, (x, y, z), (x, y + .88, z), .286, sides=26)
    for h in (.01, .30, .58, .87):
        m.tube(colour, (x, y + h - .012, z), (x, y + h + .012, z), .300, sides=26)
    m.tube(IRON, (x + .16, y + .88, z), (x + .16, y + .90, z), .035, sides=10)


def can(m, x, z, colour, turn=0.0):
    """A fuel can with its pressed cross."""
    before = len(m.tris.get("prop", []))
    m.block(colour, (-.17, 0, -.082), (.17, .40, .082), .008)
    for side in (-1, 1):
        for a, b in (((-.12, .08), (.12, .34)), ((-.12, .34), (.12, .08))):
            m.bar(colour, (a[0], a[1], side * .084), (b[0], b[1], side * .084), .010)
    for k in (-.05, 0, .05):
        m.bar(colour, (-.10, .44, k), (.06, .44, k), .008)
        m.bar(colour, (-.10, .40, k), (-.10, .445, k), .008)
        m.bar(colour, (.06, .40, k), (.06, .445, k), .008)
    m.tube(IRON, (.12, .39, 0), (.145, .45, 0), .030, sides=10)
    c, s = math.cos(turn), math.sin(turn)
    move = lambda p: np.array((p[0] * c + p[2] * s + x, p[1], -p[0] * s + p[2] * c + z))
    m.tris["prop"][before:] = [(tuple(move(p) for p in q), n, k) for q, n, k in m.tris["prop"][before:]]


def stock():
    m = Props()
    rng = np.random.default_rng(4)
    # Shelves on the right.
    x0, x1, z0, z1 = 4.35, 6.35, BACK + .25, BACK + .78
    for x in (x0, x1):
        for z in (z0, z1):
            m.block(BLUE, (x - .025, 0, z - .025), (x + .025, 2.42, z + .025))
        m.bar(BLUE, (x, .2, z0), (x, 1.0, z1), .010)
        m.bar(BLUE, (x, 1.2, z1), (x, 2.0, z0), .010)
    for y in (.16, .86, 1.56, 2.28):
        m.block(ORANGE, (x0, y - .05, z1 - .02), (x1, y + .02, z1 + .02))
        m.block(ORANGE, (x0, y - .05, z0 - .02), (x1, y + .02, z0 + .02))
        m.block(BENCH, (x0 - .02, y + .02, z0 - .03), (x1 + .02, y + .045, z1 + .03))
        x = x0 + .10
        while x < x1 - .32:
            wide, high, deep = rng.uniform(.20, .46), rng.uniform(.18, .46), rng.uniform(.28, .44)
            wide = min(wide, x1 - .08 - x)
            tone = (CARD, CARD, GREEN, RED, STEEL, CREAM, BLUE)[rng.integers(7)]
            if rng.random() < .3 and y < 2:
                r = min(wide / 2, .13)
                for k in range(2):
                    m.tube(tone, (x + r, y + .045, z0 + .14 + k * .26), (x + r, y + .045 + high * .9, z0 + .14 + k * .26), r, sides=18)
                wide = r * 2
            else:
                m.block(tone, (x, y + .045, z0 + .04), (x + wide, y + .045 + high, z0 + .04 + deep))
                if tone == CARD:
                    m.block(CREAM, (x + wide * .42, y + .045, z0 + .04 + deep), (x + wide * .58, y + .045 + high, z0 + .042 + deep))
            x += wide + rng.uniform(.03, .10)
    # Drums and cans by the door.
    drum(m, -8.55, -5.75, BLUE)
    drum(m, -7.90, -6.05, ORANGE)
    drum(m, -8.45, -5.02, RUST)
    for i, (x, z, c, t) in enumerate(((-7.62, -5.30, RED, .3), (-7.30, -5.62, GREEN, -.2), (-2.15, -6.52, RED, 0), (-2.15, -6.30, GREEN, .05))):
        can(m, x, z, c, t)
    # A ladder leaning on the wall.
    for x in (-2.32, -1.92):
        m.bar(BENCH, (x, 0, BACK + .95), (x, 3.3, BACK + .22), .028)
    for i in range(10):
        y = .28 + i * .30
        m.tube(BENCH, (-2.32, y, BACK + .95 - .73 * y / 3.3), (-1.92, y, BACK + .95 - .73 * y / 3.3), .016, sides=8)
    # An engine on a stand, waiting for its truck.
    e = np.array((7.55, 0, -4.7))
    at = lambda *p: tuple(e + np.array(p))
    for x in (-.32, .32):
        m.bar(IRON, at(x, .08, -.45), at(x * .6, .08, .55), .030)
        m.tube(BLACK, at(x - .025, .05, -.42), at(x + .025, .05, -.42), .05, sides=12)
        m.tube(BLACK, at(x * .6 - .025, .05, .52), at(x * .6 + .025, .05, .52), .05, sides=12)
    m.bar(IRON, at(0, .08, -.42), at(0, .92, -.42), .038)
    m.block(IRON, at(-.16, .74, -.41), at(.16, 1.02, -.37))
    m.block(ORANGE, at(-.17, .62, -.32), at(.17, .92, .30))
    m.block(BLACK, at(-.14, .50, -.28), at(.14, .62, .26), .03)
    for side in (-1, 1):  # Two banks of a V.
        for k in range(4):
            a = at(side * .13, .86, -.24 + k * .15)
            m.tube(STEEL, a, tuple(np.array(a) + (side * .17, .17, 0)), .058, sides=12)
        m.bar(ORANGE, at(side * .31, 1.03, -.32), at(side * .31, 1.03, .30), .055)
        for k in range(4):
            m.tube(RUST, at(side * .30, .92, -.24 + k * .15), at(side * .42, .80, -.24 + k * .15), .024, sides=8)
        m.tube(RUST, at(side * .42, .80, -.28), at(side * .42, .78, .34), .034, sides=10)
    m.block(STEEL, at(-.12, .98, -.26), at(.12, 1.06, .24), .02)
    m.tube(BLACK, at(0, 1.06, -.02), at(0, 1.19, -.02), .15, sides=22)
    m.tube(STEEL, at(0, 1.19, -.02), at(0, 1.205, -.02), .155, sides=22)
    m.tube(IRON, at(0, .72, .30), at(0, .72, .36), .12, sides=20)
    # A trolley jack and two stands on the floor.
    j = np.array((5.35, 0, -4.15))
    at = lambda *p: tuple(j + np.array(p))
    for s in (-.11, .11):
        m.bar(RED, at(s, .10, -.34), at(s, .12, .34), .024)
        m.tube(BLACK, at(s - .02, .06, -.30), at(s + .02, .06, -.30), .06, sides=12)
        m.tube(IRON, at(s - .02, .045, .30), at(s + .02, .045, .30), .045, sides=12)
    m.bar(RED, at(0, .13, -.26), at(0, .20, .26), .035)
    m.tube(IRON, at(0, .20, .26), at(0, .25, .26), .055, sides=14)
    m.tube(BLACK, at(0, .16, -.32), at(.12, .98, -.72), .014, sides=8)
    for x, z in ((4.55, -4.75), (4.95, -4.95)):
        for a in range(4):
            t = math.pi / 4 + a * math.pi / 2
            m.bar(RED, (x + .13 * math.cos(t), 0, z + .13 * math.sin(t)), (x + .03 * math.cos(t), .30, z + .03 * math.sin(t)), .014)
        m.tube(IRON, (x, .26, z), (x, .42, z), .024, sides=10)
        m.block(IRON, (x - .05, .42, z - .025), (x + .05, .44, z + .025))
    m.save("workshop_stock")


if __name__ == "__main__":
    barn()
    bench()
    stock()
