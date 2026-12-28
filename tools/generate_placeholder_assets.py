#!/usr/bin/env python3
"""Generates every placeholder model (OBJ) and texture (PNG) used by the game.

Not needed to run the game: the output is already in assets/. Re-run it only to
tweak a placeholder, e.g.  python3 tools/generate_placeholder_assets.py
Requires numpy and Pillow. All shapes are original.
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image

ASSETS = Path(__file__).resolve().parent.parent / "assets"
MODELS = ASSETS / "models"
TEXTURES = ASSETS / "textures"


# ---------------------------------------------------------------- mesh helper
class Mesh:
    """Tiny flat-shaded polygon soup with named materials, written as OBJ."""

    def __init__(self):
        self.tris = {}  # material -> list of (3 points, 3 normals, 3 colours)

    def tri(self, mat, a, b, c, col=(1, 1, 1), normals=None):
        a, b, c = (np.asarray(p, float) for p in (a, b, c))
        n = np.cross(b - a, c - a)
        ln = np.linalg.norm(n)
        if ln < 1e-9:
            return
        n = n / ln
        cols = col if np.ndim(col) == 2 else (col, col, col)
        self.tris.setdefault(mat, []).append(((a, b, c), normals or (n, n, n), cols))

    def quad(self, mat, a, b, c, d, col=(1, 1, 1)):
        cols = col if np.ndim(col) == 2 else (col,) * 4
        self.tri(mat, a, b, c, (cols[0], cols[1], cols[2]))
        self.tri(mat, a, c, d, (cols[0], cols[2], cols[3]))

    def box(self, mat, lo, hi, taper=0.0):
        """Axis-aligned box; `taper` shrinks the top in x and z."""
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        t = taper
        b = [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)]
        u = [(x0 + t, y1, z0 + t), (x1 - t, y1, z0 + t), (x1 - t, y1, z1 - t), (x0 + t, y1, z1 - t)]
        self.quad(mat, u[3], u[2], u[1], u[0])
        self.quad(mat, b[0], b[1], b[2], b[3])
        for i in range(4):
            j = (i + 1) % 4
            self.quad(mat, b[j], b[i], u[i], u[j])

    def disc(self, mat, centre, radius, axis, sides=12, inner=0.0):
        """Flat disc (or ring) facing +/- x ('x') or -z / +z ('z')."""
        sign, ax = (-1 if axis[0] == "-" else 1), axis[-1]
        c = np.asarray(centre, float)

        def p(r, i):
            t = 2 * math.pi * i / sides
            o = (0, math.sin(t) * r, math.cos(t) * r) if ax == "x" else (math.cos(t) * r, math.sin(t) * r, 0)
            return c + np.array(o)
        for i in range(sides):
            q = [p(inner, i), p(radius, i), p(radius, i + 1), p(inner, i + 1)]
            flip = (sign > 0) if ax == "x" else (sign < 0)
            if flip:
                q.reverse()
            self.quad(mat, *q)

    def write(self, name, materials, colours=False):
        MODELS.mkdir(parents=True, exist_ok=True)
        with open(MODELS / f"{name}.mtl", "w") as f:
            for mat in self.tris:
                kd, metal, rough = materials[mat]
                f.write(f"newmtl {mat}\nKd {kd[0]:.4f} {kd[1]:.4f} {kd[2]:.4f}\n"
                        f"Ks {metal:.3f} {metal:.3f} {metal:.3f}\nNs {(1 - rough) * 1000:.1f}\n\n")
        with open(MODELS / f"{name}.obj", "w") as f:
            f.write(f"# American Dirt Rally placeholder\nmtllib {name}.mtl\n")
            i = 1
            for mat, tris in self.tris.items():
                f.write(f"usemtl {mat}\n")
                for pts, nrm, cols in tris:
                    for p, c in zip(pts, cols):
                        extra = " %.3f %.3f %.3f" % tuple(c) if colours else ""
                        f.write("v %.4f %.4f %.4f%s\n" % (*p, extra))
                    for n in nrm:
                        f.write("vn %.4f %.4f %.4f\n" % tuple(n))
                    f.write(f"f {i}//{i} {i+1}//{i+1} {i+2}//{i+2}\n")
                    i += 3
        print(name, sum(len(t) for t in self.tris.values()), "tris")


# --------------------------------------------------------------------- truck
# Model space: -Z is forward, y = 0 is the ground at rest, metres.
WHEEL_RADIUS = 0.42
FRONT_Z, REAR_Z = -1.66, 1.62

TRUCK_MATERIALS = {  # albedo, metallic, roughness
    "paint": ((0.46, 0.06, 0.035), 0.1, 0.4),
    "stripe": ((0.70, 0.62, 0.45), 0.05, 0.5),
    "chrome": ((0.56, 0.56, 0.55), 0.7, 0.3),
    "glass": ((0.07, 0.10, 0.12), 0.4, 0.12),
    "black": ((0.035, 0.035, 0.038), 0.0, 0.9),
    "seam": ((0.12, 0.03, 0.02), 0.0, 0.9),
    "bed": ((0.16, 0.15, 0.145), 0.0, 0.85),
    "lamp": ((0.95, 0.93, 0.82), 0.1, 0.2),
    "amber": ((0.95, 0.42, 0.05), 0.0, 0.35),
    "tail": ((0.70, 0.03, 0.02), 0.0, 0.35),
    "plate": ((0.42, 0.40, 0.30), 0.0, 0.7),
}


def build_truck():
    m = Mesh()
    sill, arch_r = 0.47, 0.55
    nose, tail = -2.62, 2.62

    def top(z):  # belt line height along the truck
        return float(np.interp(z, [nose, -2.45, -1.0, 0.62, tail], [1.08, 1.12, 1.19, 1.19, 1.19]))

    def bottom(z):  # sill height, raised by the wheel arches
        y = sill if z > -2.3 else sill + 0.06
        for wz in (FRONT_Z, REAR_Z):
            d = abs(z - wz)
            if d < arch_r:
                y = max(y, WHEEL_RADIUS + math.sqrt(arch_r ** 2 - d ** 2))
        return y

    def half_width(y, z):  # slab side with a mid crease; nose tapers slightly
        w = float(np.interp(y, [0.4, 0.74, 0.98, 1.2], [0.955, 1.0, 1.0, 0.955]))
        return w - max(0.0, (-2.3 - z)) * 0.12

    zs = sorted(set([nose, -2.45, -2.3, -1.0, 0.62, 0.66, tail]
                    + [wz + arch_r * math.cos(a) for wz in (FRONT_Z, REAR_Z) for a in np.linspace(0, math.pi, 13)]))
    levels = [("paint", 0.0, 0.74), ("stripe", 0.74, 0.90), ("paint", 0.90, 0.98), ("paint", 0.98, 9.0)]
    for z0, z1 in zip(zs, zs[1:]):
        for side in (1, -1):
            for mat, y0, y1 in levels:
                a0, a1 = (max(y0, bottom(z0)), max(y0, bottom(z1)))
                b0, b1 = (min(y1, top(z0)), min(y1, top(z1)))
                if b0 <= a0 and b1 <= a1:
                    continue
                b0, b1 = max(a0, b0), max(a1, b1)
                q = [(side * half_width(a0, z0), a0, z0), (side * half_width(a1, z1), a1, z1),
                     (side * half_width(b1, z1), b1, z1), (side * half_width(b0, z0), b0, z0)]
                if side > 0:
                    q.reverse()
                m.quad(mat, *q)

    # wheel-arch lips and dark liners
    for wz in (FRONT_Z, REAR_Z):
        ang = np.linspace(0, math.pi, 13)
        for side in (1, -1):
            for a, b in zip(ang, ang[1:]):
                def p(x, r, t):
                    return (side * x, WHEEL_RADIUS + math.sin(t) * r, wz + math.cos(t) * r)
                q = [p(0.55, arch_r, a), p(0.55, arch_r, b), p(0.99, arch_r, b), p(0.99, arch_r, a)]
                m.quad("black", *(q if side > 0 else q[::-1]))
                q = [p(1.012, arch_r, a), p(1.012, arch_r, b), p(1.0, arch_r + 0.05, b), p(1.0, arch_r + 0.05, a)]
                m.quad("chrome", *(q if side > 0 else q[::-1]))
                q = [p(0.55, 0.0, a), p(0.55, arch_r, a), p(0.55, arch_r, b)]
                m.tri("black", *(q[::-1] if side > 0 else q))

    # underbody, chassis rails
    m.box("black", (-0.56, 0.42, -2.45), (0.56, 0.80, 2.5))
    m.box("black", (-0.94, sill - 0.01, -1.08), (0.94, 0.55, 1.04))

    # hood: long, with a raised centre panel
    hood_z = [nose, -2.45, -1.0]
    for z0, z1 in zip(hood_z, hood_z[1:]):
        w0, w1, y0, y1 = half_width(top(z0), z0), half_width(top(z1), z1), top(z0), top(z1)
        m.quad("paint", (-w0, y0, z0), (-w1, y1, z1), (w1, y1, z1), (w0, y0, z0))
    m.quad("paint", (-0.46, 1.155, -2.42), (-0.52, 1.225, -1.12), (0.52, 1.225, -1.12), (0.46, 1.155, -2.42))
    m.quad("paint", (-0.56, 1.115, -2.44), (-0.62, 1.185, -1.05), (-0.52, 1.225, -1.12), (-0.46, 1.155, -2.42))
    m.quad("paint", (0.46, 1.155, -2.42), (0.52, 1.225, -1.12), (0.62, 1.185, -1.05), (0.56, 1.115, -2.44))
    m.quad("paint", (-0.56, 1.115, -2.44), (-0.46, 1.155, -2.42), (0.46, 1.155, -2.42), (0.56, 1.115, -2.44))
    m.quad("black", (-0.60, 1.193, -1.13), (-0.60, 1.196, -1.02), (0.60, 1.196, -1.02), (0.60, 1.193, -1.13))

    # front fascia: recessed grille, round lamps in square bezels, bumper
    rows = [0.53, 0.74, 0.98, 1.08]
    for y0, y1 in zip(rows, rows[1:]):
        w0, w1 = half_width(y0, nose), half_width(y1, nose)
        m.quad("paint", (w0, y0, nose), (-w0, y0, nose), (-w1, y1, nose), (w1, y1, nose))
    z = nose - 0.012
    m.quad("chrome", (0.90, 0.64, z), (-0.90, 0.64, z), (-0.90, 1.035, z), (0.90, 1.035, z))
    z -= 0.008
    m.quad("black", (0.53, 0.675, z), (-0.53, 0.675, z), (-0.53, 1.0, z), (0.53, 1.0, z))
    for y in (0.73, 0.795, 0.86, 0.925):
        m.box("chrome", (-0.53, y, z - 0.02), (0.53, y + 0.018, z))
    m.box("chrome", (-0.012, 0.675, z - 0.025), (0.012, 1.0, z))
    for s in (1, -1):
        m.quad("black", (s * 0.72 + 0.15, 0.735, z), (s * 0.72 - 0.15, 0.735, z),
               (s * 0.72 - 0.15, 1.015, z), (s * 0.72 + 0.15, 1.015, z))
        m.disc("chrome", (s * 0.72, 0.875, z - 0.006), 0.132, "-z", 14)
        m.disc("lamp", (s * 0.72, 0.875, z - 0.014), 0.108, "-z", 14)
        m.quad("amber", (s * 0.72 + 0.15, 0.665, z), (s * 0.72 - 0.15, 0.665, z),
               (s * 0.72 - 0.15, 0.718, z), (s * 0.72 + 0.15, 0.718, z))
    m.box("chrome", (-1.0, 0.44, nose - 0.17), (1.0, 0.61, nose + 0.02), 0.02)
    m.box("chrome", (-1.0, 0.44, nose - 0.02), (-0.95, 0.61, nose + 0.28))
    m.box("chrome", (0.95, 0.44, nose - 0.02), (1.0, 0.61, nose + 0.28))
    m.quad("plate", (0.16, 0.475, nose - 0.175), (-0.16, 0.475, nose - 0.175), (-0.16, 0.58, nose - 0.158), (0.16, 0.58, nose - 0.158))

    # cab greenhouse: painted shell with inset dark glass
    y0, y1 = 1.19, 1.80
    base = dict(f=-1.0, r=0.60, w=0.945)
    roof = dict(f=-0.42, r=0.50, w=0.80)
    B = [(-base["w"], y0, base["f"]), (base["w"], y0, base["f"]), (base["w"], y0, base["r"]), (-base["w"], y0, base["r"])]
    R = [(-roof["w"], y1, roof["f"]), (roof["w"], y1, roof["f"]), (roof["w"], y1, roof["r"]), (-roof["w"], y1, roof["r"])]
    faces = {"front": (B[1], B[0], R[0], R[1]), "back": (B[3], B[2], R[2], R[3]),
             "right": (B[2], B[1], R[1], R[2]), "left": (B[0], B[3], R[3], R[0])}

    def inset(face, u0, u1, v0, v1, out):
        a, b, c, d = (np.array(p, float) for p in face)
        n = np.cross(b - a, d - a)
        n /= np.linalg.norm(n)
        f = lambda u, v: (a * (1 - u) + b * u) * (1 - v) + (d * (1 - u) + c * u) * v + n * out
        return f(u0, v0), f(u1, v0), f(u1, v1), f(u0, v1)

    for name, face in faces.items():
        m.quad("paint", *face)
    m.quad("chrome", *inset(faces["front"], 0.045, 0.955, 0.04, 0.93, 0.006))
    m.quad("glass", *inset(faces["front"], 0.06, 0.94, 0.07, 0.90, 0.012))
    m.quad("chrome", *inset(faces["back"], 0.09, 0.91, 0.18, 0.90, 0.006))
    m.quad("glass", *inset(faces["back"], 0.11, 0.89, 0.22, 0.86, 0.012))
    for name, u in (("right", (0.13, 0.86)), ("left", (0.14, 0.87))):
        m.quad("chrome", *inset(faces[name], u[0] - 0.015, u[1] + 0.015, 0.05, 0.92, 0.006))
        m.quad("glass", *inset(faces[name], u[0], u[1], 0.08, 0.88, 0.012))
    u = 0.70  # vent window post
    m.quad("chrome", *inset(faces["right"], u, u + 0.018, 0.08, 0.88, 0.016))
    m.quad("chrome", *inset(faces["left"], 1 - u - 0.018, 1 - u, 0.08, 0.88, 0.016))
    # slightly crowned roof
    c = 0.10
    top_r = [(x * 0.86, y1 + 0.05, z_) for (x, _, _), z_ in zip(R, (roof["f"] + c, roof["f"] + c, roof["r"] - c, roof["r"] - c))]
    m.quad("paint", top_r[3], top_r[2], top_r[1], top_r[0])
    for i in range(4):
        j = (i + 1) % 4
        m.quad("paint", R[j], R[i], top_r[i], top_r[j])
    for x in (-0.36, 0.0, 0.36):  # cab marker lamps
        m.box("amber", (x - 0.05, y1 + 0.045, roof["f"] + 0.08), (x + 0.05, y1 + 0.085, roof["f"] + 0.17), 0.01)

    # doors, handles, mirrors
    for s in (1, -1):
        for zz in (-1.0, 0.36):
            pts = []
            for y in (0.56, 0.74, 0.98, 1.18):
                pts.append((s * (half_width(y, zz) + 0.004), y))
            for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
                q = [(xa, ya, zz), (xa, ya, zz + 0.022), (xb, yb, zz + 0.022), (xb, yb, zz)]
                m.quad("seam", *(q[::-1] if s > 0 else q))
        m.box("chrome", tuple(sorted((s * 0.985, s * 1.02)))[0:1] + (1.01, 0.12),
              tuple(sorted((s * 0.985, s * 1.02)))[1:2] + (1.045, 0.29))
        x0, x1 = sorted((s * 0.95, s * 1.10))
        m.box("chrome", (x0, 1.22, -0.79), (x1, 1.245, -0.76))
        x0, x1 = sorted((s * 1.05, s * 1.22))
        m.box("chrome", (x0, 1.20, -0.82), (x1, 1.42, -0.74), 0.015)
        m.quad("glass", (x0 + 0.02, 1.225, -0.738), (x1 - 0.02, 1.225, -0.738), (x1 - 0.03, 1.40, -0.75), (x0 + 0.03, 1.40, -0.75))

    # cargo bed
    zf, zr, iw, floor = 0.66, 2.55, 0.86, 0.84
    m.quad("bed", (-iw, floor, zr), (iw, floor, zr), (iw, floor, zf), (-iw, floor, zf))
    for x in np.linspace(-0.7, 0.7, 8):
        m.box("black", (x - 0.02, floor, zf + 0.02), (x + 0.02, floor + 0.012, zr - 0.02))
    m.quad("bed", (-iw, floor, zf), (iw, floor, zf), (iw, 1.19, zf), (-iw, 1.19, zf))
    m.quad("bed", (iw, floor, zr), (-iw, floor, zr), (-iw, 1.19, zr), (iw, 1.19, zr))
    m.quad("bed", (-iw, floor, zr), (-iw, floor, zf), (-iw, 1.19, zf), (-iw, 1.19, zr))
    m.quad("bed", (iw, floor, zf), (iw, floor, zr), (iw, 1.19, zr), (iw, 1.19, zf))
    for s in (1, -1):
        q = [(s * iw, 1.19, tail), (s * 0.957, 1.19, tail), (s * 0.957, 1.19, 0.60), (s * iw, 1.19, 0.60)]
        m.quad("paint", *(q if s > 0 else q[::-1]))
        x0, x1 = sorted((s * 0.60, s * iw))
        m.box("bed", (x0, floor, REAR_Z - 0.45), (x1, 1.02, REAR_Z + 0.45), 0.04)
    m.quad("paint", (-iw, 1.19, tail), (iw, 1.19, tail), (iw, 1.19, zr), (-iw, 1.19, zr))
    m.quad("paint", (-iw, 1.19, zf), (iw, 1.19, zf), (iw, 1.19, 0.60), (-iw, 1.19, 0.60))
    # spare wheel lying in the bed
    k, ry, rz = 14, 0.36, 1.05
    ring = [(math.cos(2 * math.pi * i / k) * ry, math.sin(2 * math.pi * i / k) * ry + rz) for i in range(k + 1)]
    for (xa, za), (xb, zb) in zip(ring, ring[1:]):
        m.quad("black", (xa, floor + 0.02, za), (xa, floor + 0.23, za), (xb, floor + 0.23, zb), (xb, floor + 0.02, zb))
        m.tri("black", (0, floor + 0.23, rz), (xb, floor + 0.23, zb), (xa, floor + 0.23, za))
        s_ = 0.55
        m.tri("stripe", (0, floor + 0.236, rz), (xb * s_, floor + 0.236, rz + (zb - rz) * s_), (xa * s_, floor + 0.236, rz + (za - rz) * s_))

    # tailgate, lamps, rear bumper
    rows = [sill, 0.74, 0.98, 1.19]  # same break lines as the sides, so the corners close
    for y0, y1 in zip(rows, rows[1:]):
        w0, w1 = half_width(y0, tail), half_width(y1, tail)
        m.quad("paint", (-w0, y0, tail), (w0, y0, tail), (w1, y1, tail), (-w1, y1, tail))
    z = tail + 0.006
    m.quad("seam", (-0.76, 0.68, z), (0.76, 0.68, z), (0.76, 1.15, z), (-0.76, 1.15, z))
    m.quad("paint", (-0.745, 0.695, z + .004), (0.745, 0.695, z + .004), (0.745, 1.135, z + .004), (-0.745, 1.135, z + .004))
    m.quad("stripe", (-0.70, 0.76, z + .008), (0.70, 0.76, z + .008), (0.70, 0.98, z + .008), (-0.70, 0.98, z + .008))
    m.box("black", (-0.09, 1.03, z), (0.09, 1.08, z + 0.03))
    for s in (1, -1):
        x0, x1 = sorted((s * 0.79, s * 0.93))
        m.box("chrome", (x0, 0.69, z - 0.01), (x1, 1.09, z + 0.014))
        m.box("tail", (x0 + .018, 0.80, z), (x1 - .018, 1.07, z + 0.028))
        m.box("lamp", (x0 + .018, 0.705, z), (x1 - .018, 0.785, z + 0.028))
    m.box("chrome", (-0.98, 0.53, tail), (0.98, 0.66, tail + 0.13), 0.02)
    m.quad("plate", (-0.16, 0.55, tail + 0.132), (0.16, 0.55, tail + 0.132), (0.16, 0.64, tail + 0.116), (-0.16, 0.64, tail + 0.116))
    for s in (1, -1):  # mud flaps
        for wz in (FRONT_Z, REAR_Z):
            x0, x1 = sorted((s * 0.66, s * 0.96))
            m.box("black", (x0, 0.27, wz + 0.56), (x1, 0.66, wz + 0.58))
    m.write("truck_classic", TRUCK_MATERIALS)


def build_wheel():
    """Outer face towards +X; origin at the hub."""
    m, k, r, w = Mesh(), 18, WHEEL_RADIUS, 0.15
    prof = [(-w, r * 0.60), (-w, r * 0.93), (-w * 0.72, r), (w * 0.72, r), (w, r * 0.93), (w, r * 0.62)]

    def p(x, rad, i):
        t = 2 * math.pi * i / k
        return np.array((x, math.sin(t) * rad, math.cos(t) * rad))
    for i in range(k):
        for (xa, ra), (xb, rb) in zip(prof, prof[1:]):
            mat = "tread" if ra == rb == r and i % 2 else "tyre"
            m.quad(mat, p(xa, ra, i + 1), p(xa, ra, i), p(xb, rb, i), p(xb, rb, i + 1))
        # dished steel rim
        for mat, xa, ra, xb, rb in (("chrome", w, r * .62, w * .95, r * .57), ("rim", w * .95, r * .57, w * .45, r * .50),
                                    ("rim", w * .45, r * .50, w * .62, r * .22), ("chrome", w * .62, r * .22, w * .95, r * .13)):
            m.quad(mat, p(xa, ra, i + 1), p(xa, ra, i), p(xb, rb, i), p(xb, rb, i + 1))
        m.tri("chrome", (w * .95, 0, 0), p(w * .95, r * .13, i + 1), p(w * .95, r * .13, i))
        m.tri("tyre", (-w * .5, 0, 0), p(-w, r * .60, i), p(-w, r * .60, i + 1))
    for i in range(6):  # vent holes, so rotation is visible
        t = 2 * math.pi * i / 6
        c, s = math.cos(t), math.sin(t)
        q = []
        for du, dv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            rad, tan = r * (0.37 + 0.065 * du), r * 0.085 * dv
            x = w * float(np.interp(rad / r, [.22, .50], [.62, .45])) + 0.006
            q.append((x, s * rad + c * tan, c * rad - s * tan))
        m.quad("hole", *q[::-1])
    m.write("wheel_classic", {
        "tyre": ((0.045, 0.043, 0.042), 0, 0.95), "tread": ((0.10, 0.085, 0.07), 0, 1.0),
        "rim": ((0.66, 0.64, 0.58), 0.1, 0.5), "hole": ((0.02, 0.02, 0.02), 0, 1), "chrome": ((0.56, 0.56, 0.55), 0.7, 0.3)})


# ------------------------------------------------------------------- scenery
def build_pine(name, seed, height, tiers, spread):
    rng, m, k = np.random.default_rng(seed), Mesh(), 9
    trunk = np.array((0.30, 0.20, 0.13))
    for i in range(6):
        a, b = 2 * math.pi * i / 6, 2 * math.pi * (i + 1) / 6
        r0, r1, h = 0.20, 0.13, height * 0.3
        m.quad("tree", (math.cos(b) * r0, -0.4, math.sin(b) * r0), (math.cos(a) * r0, -0.4, math.sin(a) * r0),
               (math.cos(a) * r1, h, math.sin(a) * r1), (math.cos(b) * r1, h, math.sin(b) * r1), trunk * (0.8 + 0.1 * (i % 3)))
    base = height * 0.15
    for t in range(tiers):
        f = t / tiers
        y0 = base + (height - base) * f * 0.92
        y1 = y0 + (height - base) / tiers * 1.75
        y1 = min(y1, height) if t < tiers - 1 else height
        rad = spread * (1 - f) ** 0.85 + 0.25
        off = rng.random() * 6.28
        ring = []
        for i in range(k * 2):  # star-shaped skirt gives a ragged silhouette
            ang = off + math.pi * i / k
            rr = rad * (1.0 if i % 2 == 0 else 0.68) * rng.uniform(0.9, 1.1)
            ring.append(np.array((math.cos(ang) * rr, y0 + (0 if i % 2 == 0 else 0.22) - 0.12 * rad, math.sin(ang) * rr)))
        apex = np.array((rng.uniform(-.06, .06), y1, rng.uniform(-.06, .06)))
        dark = np.array((0.085, 0.135, 0.075)) * (1 + 0.45 * f)
        lite = np.array((0.235, 0.315, 0.145)) * (1 + 0.35 * f)
        for i in range(k * 2):
            a, b = ring[i], ring[(i + 1) % (k * 2)]
            tone = rng.uniform(0.86, 1.12)
            m.tri("tree", b, a, apex, (lite * tone, lite * tone, dark * tone))
            m.tri("tree", a, b, (0, y0 + 0.35, 0), (dark * .7,) * 3)
    m.write(name, {"tree": ((1, 1, 1), 0, 1.0)}, colours=True)


def build_rock(name, seed):
    rng, m = np.random.default_rng(seed), Mesh()
    t = (1 + 5 ** .5) / 2
    v = [np.array(p, float) for p in ((-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t),
                                      (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1))]
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
         (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    cache, out = {}, []

    def mid(a, b):
        key = (min(a, b), max(a, b))
        if key not in cache:
            v.append(v[a] + v[b])
            cache[key] = len(v) - 1
        return cache[key]
    for a, b, c in f:
        ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
        out += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
    pts = [p / np.linalg.norm(p) * rng.uniform(0.78, 1.08) * np.array((1.0, 0.72, 0.85)) for p in v]
    for a, b, c in out:
        n = np.cross(pts[b] - pts[a], pts[c] - pts[a])
        up = n[1] / np.linalg.norm(n)
        col = np.array((0.47, 0.43, 0.38)) * (0.72 + 0.28 * up) * rng.uniform(0.92, 1.08)
        m.tri("rock", pts[a], pts[b], pts[c], np.clip(col, 0, 1))
    m.write(name, {"rock": ((1, 1, 1), 0, 1.0)}, colours=True)


def build_corner_sign():
    """Chevron board facing +Z. The arrows are a separate mesh, centred on the board and
    pointing to -X, so turning them half way round makes a right-hand sign."""
    m, arrows = Mesh(), Mesh()
    for x in (-0.62, 0.62):
        m.box("wood", (x - 0.055, -0.5, -0.055), (x + 0.055, 1.55, 0.055))
    m.box("back", (-0.95, 0.62, 0.05), (0.95, 1.48, 0.09))
    m.quad("yellow", (-0.95, 0.62, 0.093), (0.95, 0.62, 0.093), (0.95, 1.48, 0.093), (-0.95, 1.48, 0.093))
    for cx in (-0.55, 0.0, 0.55):
        a, b, h = 0.17, 0.20, 0.33
        cx -= 0.1
        arrows.quad("dark", (cx - a, 0, 0), (cx - a + b, 0, 0), (cx + a + b, h, 0), (cx + a, h, 0))
        arrows.quad("dark", (cx + a, -h, 0), (cx + a + b, -h, 0), (cx - a + b, 0, 0), (cx - a, 0, 0))
    arrows.write("corner_sign_arrows", {"dark": ((0.05, 0.045, 0.04), 0, .8)})
    m.write("corner_sign", {"wood": ((0.36, 0.25, 0.16), 0, 1), "back": ((0.32, 0.30, 0.27), 0, .9),
                            "yellow": ((0.93, 0.66, 0.08), 0, .7)})


def fbm1(rng, n, octaves, base):
    x, out = np.arange(n) / n, np.zeros(n)
    for o in range(octaves):
        c = base * 2 ** o
        g = rng.uniform(-1, 1, c)
        i = np.floor(x * c).astype(int)
        t = x * c - i
        t = t * t * (3 - 2 * t)
        out += (g[i % c] * (1 - t) + g[(i + 1) % c] * t) * 0.55 ** o
    return out


def build_mountains():
    """Two hazy ridge rings that sit outside the playable terrain."""
    rng, m, n = np.random.default_rng(21), Mesh(), 144
    for radius, height, base, lo_c, hi_c in ((640, 62, 11, (0.34, 0.41, 0.29), (0.38, 0.46, 0.36)),
                                             (1000, 175, 7, (0.34, 0.43, 0.47), (0.36, 0.46, 0.58))):
        ridge = height * np.clip(0.62 + 0.42 * fbm1(rng, n, 5, base), 0.18, 1.3)
        foot = ridge * 0.45 + rng.uniform(-6, 6, n)
        rows = [(radius * 0.80, np.full(n, -12.0), lo_c), (radius * 0.92, foot, lo_c), (radius, ridge, hi_c)]
        ang = 2 * math.pi * (np.arange(n) + 0.0) / n
        for (r0, h0, c0), (r1, h1, c1) in zip(rows, rows[1:]):
            for i in range(n):
                j = (i + 1) % n
                p = lambda r, h, q: np.array((math.cos(ang[q]) * r, h[q], math.sin(ang[q]) * r))
                # Light is baked in: the backdrop is drawn unshaded so it never burns out.
                nrm = np.cross(p(r0, h0, j) - p(r0, h0, i), p(r1, h1, i) - p(r0, h0, i))
                lit = float(np.dot(nrm / np.linalg.norm(nrm), (-0.53, 0.57, 0.63)))
                tone = 0.86 + 0.26 * max(lit, 0.0) + rng.uniform(-0.02, 0.02)
                c0_, c1_ = np.array(c0) * tone, np.array(c1) * tone
                m.quad("ridge", p(r0, h0, i), p(r0, h0, j), p(r1, h1, j), p(r1, h1, i), (c0_, c0_, c1_, c1_))
    m.write("mountains", {"ridge": ((1, 1, 1), 0, 1.0)}, colours=True)


# ------------------------------------------------------------------ textures
def tile_noise(rng, size, power, low=1.0):
    """Seamless noise from a 1/f^power spectrum, normalised to 0..1."""
    f = np.hypot(np.fft.fftfreq(size)[:, None], np.fft.fftfreq(size)[None, :]) * size
    f[0, 0] = 1
    spec = np.fft.fft2(rng.standard_normal((size, size))) / np.maximum(f, low) ** power
    spec[0, 0] = 0
    n = np.real(np.fft.ifft2(spec))
    lo, hi = np.percentile(n, (1, 99))
    return np.clip((n - lo) / (hi - lo), 0, 1)


def ramp(t, stops):
    xs = [s[0] for s in stops]
    return np.stack([np.interp(t, xs, [s[1][c] for s in stops]) for c in range(3)], -1)


def save(name, rgb):
    TEXTURES.mkdir(parents=True, exist_ok=True)
    Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8)).save(TEXTURES / f"{name}.png")
    print(name, rgb.shape)


def stamp(img, rng, count, rmin, rmax, shade):
    """Scatter soft wrapped discs (pebbles, clods) with a lit upper-left edge."""
    size = img.shape[0]
    for _ in range(count):
        r = rng.uniform(rmin, rmax)
        cx, cy = rng.uniform(0, size, 2)
        k = int(r + 2)
        ys, xs = np.mgrid[-k:k + 1, -k:k + 1]
        asp = rng.uniform(0.6, 1.0)
        d = np.hypot(xs * asp, ys) / r
        a = np.clip((1 - d) * r, 0, 1)[..., None]
        light = (1 - (xs + ys) / (r * 3.2))[..., None]
        c = np.array(shade(rng)) * light
        yy, xx = (ys + int(cy)) % size, (xs + int(cx)) % size
        img[yy, xx] = img[yy, xx] * (1 - a) + c * a


def build_textures():
    rng, s = np.random.default_rng(5), 512
    # dirt: warm packed earth with loose stones
    n = 0.55 * tile_noise(rng, s, 1.3) + 0.45 * tile_noise(rng, s, 0.55)
    dirt = ramp(n, [(0, (0.38, 0.25, 0.155)), (0.5, (0.56, 0.395, 0.255)), (1, (0.71, 0.54, 0.37))])
    stamp(dirt, rng, 750, 1.2, 3.2, lambda g: np.array((0.60, 0.47, 0.35)) * g.uniform(0.7, 1.25))
    stamp(dirt, rng, 60, 3.5, 6.5, lambda g: np.array((0.58, 0.48, 0.38)) * g.uniform(0.8, 1.15))
    save("dirt", dirt)
    # grass: short directional strokes over a patchy base
    n = tile_noise(rng, s, 1.2)
    grass = ramp(n, [(0, (0.25, 0.29, 0.13)), (0.5, (0.36, 0.385, 0.18)), (1, (0.50, 0.475, 0.25))])
    for _ in range(15000):
        x, y = rng.uniform(0, s, 2)
        ln, dx = rng.integers(5, 14), rng.uniform(-0.45, 0.45)
        t = np.arange(ln)
        c = ramp(np.array([rng.random()]), [(0, (0.22, 0.27, 0.11)), (0.6, (0.42, 0.45, 0.20)), (1, (0.64, 0.58, 0.32))])[0]
        a = np.linspace(0.25, 0.85, ln)[:, None]
        yy, xx = (y - t).astype(int) % s, (x + t * dx).astype(int) % s
        grass[yy, xx] = grass[yy, xx] * (1 - a) + c * a
    save("grass", grass)
    # sky panorama: warm haze at the horizon, soft cumulus streaks
    h, w = 768, 1536
    v = np.linspace(1, -1, h)[:, None] * np.ones((1, w))  # +1 zenith
    sky = ramp(np.clip(v, 0, 1) ** 0.62, [(0, (0.93, 0.84, 0.70)), (0.16, (0.80, 0.82, 0.80)), (0.42, (0.50, 0.68, 0.84)), (1, (0.20, 0.40, 0.68))])
    elev = np.maximum(v, 0.02) * math.pi / 2
    az = np.linspace(0, 2 * math.pi, w, endpoint=False)[None, :]
    dist = 1 / np.tan(elev) + 0.6                         # project onto a flat cloud deck
    px, py = np.cos(az) * dist, np.sin(az) * dist
    big, fine = tile_noise(rng, 1024, 1.75, 3), tile_noise(rng, 1024, 1.3, 6)

    def look(tex, scale):
        return tex[(py * scale).astype(int) % 1024, (px * scale).astype(int) % 1024]
    density = 0.72 * look(big, 150) + 0.28 * look(fine, 230)
    cover = np.clip((density - 0.50) / 0.20, 0, 1) * np.clip((v - 0.05) / 0.12, 0, 1) * 0.9
    shade = np.clip((density - 0.55) / 0.4, 0, 1)[..., None]
    cloud = np.array((1.0, 0.97, 0.91)) * (1 - shade) + np.array((0.87, 0.86, 0.87)) * shade
    sky = sky * (1 - cover[..., None]) + cloud * cover[..., None]
    sky[v[:, 0] < 0] = (0.60, 0.57, 0.46)
    im = Image.fromarray((np.clip(sky, 0, 1) * 255).astype(np.uint8)).resize((2048, 1024), Image.BICUBIC)
    im.save(TEXTURES / "sky.png")
    print("sky", im.size)


if __name__ == "__main__":
    build_truck()
    build_wheel()
    build_pine("pine_a", 1, 9.5, 5, 2.3)
    build_pine("pine_b", 2, 7.0, 4, 2.0)
    build_rock("rock", 3)
    build_corner_sign()
    build_mountains()
    build_textures()
