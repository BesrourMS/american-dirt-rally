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
    """Tiny polygon soup with named materials, written as OBJ. Flat-shaded unless smooth() is called."""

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

    def slab(self, mat, outline, y0, y1, bevel=0.0):
        """Extrudes a convex (x, z) outline upwards; `bevel` pulls the top edge inwards."""
        pts = [np.array(q, float) for q in outline]
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
        if area > 0:
            pts.reverse()
        c = sum(pts) / len(pts)
        up = [q + (c - q) / np.linalg.norm(c - q) * bevel for q in pts]
        lo, hi = [(q[0], y0, q[1]) for q in pts], [(q[0], y1, q[1]) for q in up]
        for i in range(len(pts)):
            j = (i + 1) % len(pts)
            self.quad(mat, lo[i], lo[j], hi[j], hi[i])
            self.tri(mat, (c[0], y1, c[1]), hi[i], hi[j])
            self.tri(mat, (c[0], y0, c[1]), lo[j], lo[i])

    def beam(self, mat, a, b, half):
        """Square bar from a to b."""
        a, b = np.array(a, float), np.array(b, float)
        d = (b - a) / np.linalg.norm(b - a)
        u = np.cross(d, (0, 1, 0) if abs(d[1]) < 0.9 else (1, 0, 0))
        u = u / np.linalg.norm(u) * half
        v = np.cross(d, u)
        ring = [u + v, -u + v, -u - v, u - v]
        for i in range(4):
            j = (i + 1) % 4
            self.quad(mat, a + ring[i], b + ring[i], b + ring[j], a + ring[j])
        self.quad(mat, *[a + q for q in ring])
        self.quad(mat, *[b + q for q in reversed(ring)])

    def sort_slots(self, order):
        self.tris = {name: self.tris[name] for name in order}

    def smooth(self, crease=40.0):
        """Rounds the shading across gentle edges; edges sharper than `crease` degrees stay crisp."""
        limit, shared = math.cos(math.radians(crease)), {}

        def key(p):
            return tuple(int(round(c * 1e4)) for c in p)
        faces = []
        for tris in self.tris.values():
            for i, (pts, _, _) in enumerate(tris):
                n = np.cross(pts[1] - pts[0], pts[2] - pts[0])  # length = twice the area, so big faces lead
                faces.append((tris, i, n, n / np.linalg.norm(n)))
                for p in pts:
                    shared.setdefault(key(p), []).append((n, n / np.linalg.norm(n)))
        for tris, i, _, unit in faces:
            pts, _, cols = tris[i]
            nrm = []
            for p in pts:
                total = sum((n for n, u in shared[key(p)] if float(np.dot(unit, u)) >= limit), np.zeros(3))
                nrm.append(total / np.linalg.norm(total))
            tris[i] = (pts, tuple(nrm), cols)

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

# Slot order of every truck body. PickupTruck.tscn assigns its materials by slot number, so
# bodies can be swapped without touching anything else. Append new slots; never reorder.
TRUCK_SLOTS = ("paint", "stripe", "black", "chrome", "lamp", "amber", "plate", "glass", "seam", "bed", "tail", "reverse")

TRUCK_MATERIALS = {  # albedo, metallic, roughness
    "paint": ((0.46, 0.06, 0.035), 0.1, 0.4),
    "stripe": ((0.70, 0.62, 0.45), 0.05, 0.5),
    "chrome": ((0.56, 0.56, 0.55), 0.7, 0.3),
    "glass": ((0.10, 0.135, 0.155), 1.0, 0.06),
    "black": ((0.062, 0.062, 0.066), 0.0, 0.7),
    "seam": ((0.12, 0.03, 0.02), 0.0, 0.9),
    "bed": ((0.16, 0.15, 0.145), 0.35, 0.7),
    "lamp": ((0.95, 0.93, 0.82), 0.1, 0.2),
    "reverse": ((0.80, 0.79, 0.74), 0.0, 0.3),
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
                    + [wz + arch_r * math.cos(a) for wz in (FRONT_Z, REAR_Z) for a in np.linspace(0, math.pi, 25)]))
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
        ang = np.linspace(0, math.pi, 25)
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
        m.disc("chrome", (s * 0.72, 0.875, z - 0.006), 0.132, "-z", 28)
        m.disc("lamp", (s * 0.72, 0.875, z - 0.014), 0.108, "-z", 28)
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
        m.box("reverse", (x0 + .018, 0.705, z), (x1 - .018, 0.785, z + 0.028))
    m.box("chrome", (-0.98, 0.53, tail), (0.98, 0.66, tail + 0.13), 0.02)
    m.quad("plate", (-0.16, 0.55, tail + 0.132), (0.16, 0.55, tail + 0.132), (0.16, 0.64, tail + 0.116), (-0.16, 0.64, tail + 0.116))
    for s in (1, -1):  # mud flaps
        for wz in (FRONT_Z, REAR_Z):
            x0, x1 = sorted((s * 0.66, s * 0.96))
            m.box("black", (x0, 0.27, wz + 0.56), (x1, 0.66, wz + 0.58))
    m.smooth()
    m.sort_slots(TRUCK_SLOTS)
    m.write("truck_classic", TRUCK_MATERIALS)


def build_truck_boxy():
    """Tall, square-shouldered pickup: black front, square lamps, squared arches with flares."""
    m = Mesh()
    nose, tail, arch_r = -2.55, 2.55, 0.60
    turn = np.linspace(0, math.pi, 25)

    def top(z):  # hood, belt line and bed rail
        return float(np.interp(z, [nose, -2.38, -1.0, 0.62, tail], [1.19, 1.25, 1.31, 1.33, 1.33]))

    def rim(t, extra=0.0):  # squared-off arch (superellipse): offsets from the hub
        c, q = math.cos(t), math.sin(t)
        return math.copysign(abs(c) ** (2 / 3), c) * (arch_r + extra), max(q, 0.0) ** (2 / 3) * (arch_r + extra)

    def bottom(z):
        y = float(np.interp(z, [nose, -2.3, 2.3, tail], [0.62, 0.50, 0.50, 0.60]))
        for wz in (FRONT_Z, REAR_Z):
            d = abs(z - wz) / arch_r
            if d < 1:
                y = max(y, WHEEL_RADIUS + arch_r * (1 - d ** 3) ** (1 / 3))
        return y

    def half_width(y, z):  # flat doors under a crisp shoulder
        w = float(np.interp(y, [0.46, 0.78, 1.12, 1.165, 1.34], [0.945, 0.985, 0.985, 0.962, 0.952]))
        return w - max(0.0, -2.3 - z) * 0.16

    def ahead(mat, x0, x1, y0, y1, z):  # rectangle facing forwards
        m.quad(mat, (x1, y0, z), (x0, y0, z), (x0, y1, z), (x1, y1, z))

    def behind(mat, x0, x1, y0, y1, z):  # rectangle facing backwards
        m.quad(mat, (x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z))

    # body sides, cut out around the wheels
    zs = sorted(set([nose, -2.38, -2.3, -1.0, 0.62, 2.3, tail] + [wz + rim(t)[0] for wz in (FRONT_Z, REAR_Z) for t in turn]))
    levels = [(0.0, 0.78), (0.78, 1.12), (1.12, 1.165), (1.165, 9.0)]
    for z0, z1 in zip(zs, zs[1:]):
        for side in (1, -1):
            for y0, y1 in levels:
                a0, a1, b0, b1 = max(y0, bottom(z0)), max(y0, bottom(z1)), min(y1, top(z0)), min(y1, top(z1))
                if b0 <= a0 and b1 <= a1:
                    continue
                b0, b1 = max(a0, b0), max(a1, b1)
                q = [(side * half_width(a0, z0), a0, z0), (side * half_width(a1, z1), a1, z1),
                     (side * half_width(b1, z1), b1, z1), (side * half_width(b0, z0), b0, z0)]
                m.quad("paint", *(q[::-1] if side > 0 else q))

    # flares and wheel-well liners
    for wz in (FRONT_Z, REAR_Z):
        for side in (1, -1):
            for a, b in zip(turn, turn[1:]):
                def p(x, extra, t):
                    dz, dy = rim(t, extra)
                    return (side * x, WHEEL_RADIUS + dy, wz + dz)
                for x0, e0, x1, e1 in ((0.55, 0.0, 1.05, 0.0), (1.05, 0.0, 1.035, 0.075), (1.035, 0.075, 0.95, 0.09)):
                    q = [p(x0, e0, a), p(x0, e0, b), p(x1, e1, b), p(x1, e1, a)]
                    m.quad("black", *(q if side > 0 else q[::-1]))
                q = [(side * 0.55, WHEEL_RADIUS, wz), p(0.55, 0.0, a), p(0.55, 0.0, b)]
                m.tri("black", *(q[::-1] if side > 0 else q))
            x0, x1 = sorted((side * 0.66, side * 0.98))
            m.box("black", (x0, 0.27, wz + 0.60), (x1, 0.64, wz + 0.62))  # mud flap

    # underbody and side steps
    m.box("black", (-0.56, 0.42, -2.35), (0.56, 0.86, 2.40))
    m.box("black", (-0.94, 0.49, -1.05), (0.94, 0.58, 1.02))
    for s_ in (1, -1):
        x0, x1 = sorted((s_ * 0.93, s_ * 1.05))
        m.box("black", (x0, 0.43, -0.98), (x1, 0.50, 0.94), 0.012)

    # nose panel, hood with a raised centre and two vents
    rows = [0.62, 0.78, 1.12, 1.165, top(nose)]
    for y0, y1 in zip(rows, rows[1:]):
        w0, w1 = half_width(y0, nose), half_width(y1, nose)
        m.quad("paint", (w0, y0, nose), (-w0, y0, nose), (-w1, y1, nose), (w1, y1, nose))
    for z0, z1 in ((nose, -2.38), (-2.38, -1.0)):
        w0, w1, y0, y1 = half_width(top(z0), z0), half_width(top(z1), z1), top(z0), top(z1)
        m.quad("paint", (-w0, y0, z0), (-w1, y1, z1), (w1, y1, z1), (w0, y0, z0))
    lo_f, lo_r, hi_f, hi_r = top(-2.28), top(-1.06), top(-2.14) + 0.045, top(-1.14) + 0.045
    ring_lo = [(-0.52, lo_f, -2.28), (-0.56, lo_r, -1.06), (0.56, lo_r, -1.06), (0.52, lo_f, -2.28)]
    ring_hi = [(-0.42, hi_f, -2.14), (-0.46, hi_r, -1.14), (0.46, hi_r, -1.14), (0.42, hi_f, -2.14)]
    m.quad("paint", *ring_hi)
    for i in range(4):
        j = (i + 1) % 4
        m.quad("paint", ring_lo[i], ring_lo[j], ring_hi[j], ring_hi[i])
    for s_ in (1, -1):
        for z in (-1.92, -1.80, -1.68):
            y, x0, x1 = top(z) + 0.049, *sorted((s_ * 0.14, s_ * 0.34))
            m.quad("black", (x0, y, z), (x0, y + 0.002, z + 0.055), (x1, y + 0.002, z + 0.055), (x1, y, z))
    m.quad("black", (-0.62, 1.314, -1.10), (-0.62, 1.318, -0.99), (0.62, 1.318, -0.99), (0.62, 1.314, -1.10))

    # black front with a framed grille, square lamps and corner markers
    m.box("black", (-0.925, 0.80, nose - 0.05), (0.925, 1.165, nose + 0.02), 0.0)
    z = nose - 0.054
    ahead("chrome", -0.51, 0.51, 0.855, 1.125, z)
    ahead("black", -0.485, 0.485, 0.88, 1.10, z - 0.004)
    for i in range(9):
        x = -0.40 + 0.1 * i
        m.box("chrome", (x - 0.011, 0.88, z - 0.026), (x + 0.011, 1.10, z - 0.002))
    m.box("chrome", (-0.485, 0.978, z - 0.032), (0.485, 1.002, z - 0.004))
    for s_ in (1, -1):
        x0, x1 = sorted((s_ * 0.555, s_ * 0.835))
        ahead("chrome", x0, x1, 0.875, 1.115, z)
        ahead("black", x0 + 0.014, x1 - 0.014, 0.889, 1.101, z - 0.003)
        for k in range(3):  # three lens panes, so the lamp keeps its shape when lit
            w = (x1 - x0 - 0.052) / 3
            ahead("lamp", x0 + 0.022 + k * (w + 0.004), x0 + 0.022 + k * (w + 0.004) + w, 0.898, 1.092, z - 0.006)
        x0, x1 = sorted((s_ * 0.85, s_ * 0.915))
        ahead("amber", x0, x1, 0.89, 1.10, z)

    # bumpers, skid plate, round driving lamps
    for zf, d in ((nose, -1), (tail, 1)):
        y0, y1 = (0.47, 0.67) if d < 0 else (0.50, 0.665)
        m.slab("chrome", [(-1.03, zf - d * 0.10), (-1.03, zf + d * 0.06), (-0.78, zf + d * 0.20), (0.78, zf + d * 0.20),
                          (1.03, zf + d * 0.06), (1.03, zf - d * 0.10)], y0, y1, 0.02)
    m.slab("black", [(-0.60, nose - 0.16), (0.60, nose - 0.16), (0.52, nose + 0.45), (-0.52, nose + 0.45)], 0.36, 0.47)
    m.box("black", (-0.62, 0.664, tail + 0.02), (0.62, 0.674, tail + 0.17))
    for s_ in (1, -1):
        x = s_ * 0.44
        m.slab("black", [(x + math.cos(t) * 0.05, nose - 0.11 + math.sin(t) * 0.05) for t in np.linspace(0, 2 * math.pi, 7)[:-1]], 0.65, 0.70)
        m.box("black", (x - 0.055, 0.70, nose - 0.14), (x + 0.055, 0.83, nose - 0.06), 0.015)
        m.disc("chrome", (x, 0.765, nose - 0.155), 0.092, "-z", 24)
        m.disc("lamp", (x, 0.765, nose - 0.160), 0.080, "-z", 24, 0.034)  # ring lens
        m.disc("chrome", (x, 0.765, nose - 0.162), 0.030, "-z", 16)  # bulb shield
        for i in range(24):  # lamp shell
            t0, t1 = 2 * math.pi * i / 24, 2 * math.pi * (i + 1) / 24
            f0, f1 = ((x + math.cos(t) * 0.092, 0.765 + math.sin(t) * 0.092, nose - 0.155) for t in (t0, t1))
            m.quad("black", f0, f1, (x + math.cos(t1) * 0.055, 0.765 + math.sin(t1) * 0.055, nose - 0.09),
                   (x + math.cos(t0) * 0.055, 0.765 + math.sin(t0) * 0.055, nose - 0.09))
    ahead("plate", -0.16, 0.16, 0.515, 0.62, nose - 0.206)
    behind("plate", -0.16, 0.16, 0.53, 0.63, tail + 0.206)

    # cab: painted shell with pillars, dark glass set into black surrounds
    y0, y1 = 1.31, 1.97
    f0, r0, w0, f1, r1, w1 = -1.0, 0.60, 0.945, -0.56, 0.52, 0.845
    lo = [(-w0, y0, f0), (w0, y0, f0), (w0, y0, r0), (-w0, y0, r0)]
    hi = [(-w1, y1, f1), (w1, y1, f1), (w1, y1, r1), (-w1, y1, r1)]
    faces = {"front": (lo[1], lo[0], hi[0], hi[1]), "back": (lo[3], lo[2], hi[2], hi[3]),
             "right": (lo[2], lo[1], hi[1], hi[2]), "left": (lo[0], lo[3], hi[3], hi[0])}

    def inset(face, u0, u1, v0, v1, out):
        a, b, c, d = (np.array(q, float) for q in face)
        n = np.cross(b - a, d - a)
        n /= np.linalg.norm(n)

        def at(u, v):
            return (a * (1 - u) + b * u) * (1 - v) + (d * (1 - u) + c * u) * v + n * out
        return at(u0, v0), at(u1, v0), at(u1, v1), at(u0, v1)
    for face in faces.values():
        m.quad("paint", *face)
    for name, u0, u1, v0, v1 in (("front", .045, .955, .05, .92), ("back", .10, .90, .16, .88),
                                 ("right", .13, .87, .07, .90), ("left", .13, .87, .07, .90)):
        m.quad("black", *inset(faces[name], u0, u1, v0, v1, 0.005))
        m.quad("glass", *inset(faces[name], u0 + .018, u1 - .018, v0 + .035, v1 - .035, 0.010))
    m.quad("black", *inset(faces["right"], .66, .685, .07, .90, 0.014))  # quarter-window posts
    m.quad("black", *inset(faces["left"], .315, .34, .07, .90, 0.014))
    crown = [(x * 0.93, y1 + 0.055, z_ + dz) for (x, _, z_), dz in zip(hi, (0.07, 0.07, -0.06, -0.06))]
    m.quad("paint", *crown[::-1])
    for i in range(4):
        j = (i + 1) % 4
        m.quad("paint", hi[j], hi[i], crown[i], crown[j])
    for s_ in (1, -1):  # rain gutters
        m.beam("black", (s_ * (w1 + 0.008), y1 - 0.004, f1 - 0.01), (s_ * (w1 + 0.008), y1 - 0.004, r1 + 0.01), 0.014)
    for x in (-0.44, 0.0, 0.44):
        m.box("amber", (x - 0.055, y1 + 0.045, f1 + 0.06), (x + 0.055, y1 + 0.09, f1 + 0.15), 0.012)

    # doors, handles, mirrors, door stripe breaking into three slashes
    for s_ in (1, -1):
        def flat(mat, z0, z1, y0_, y1_, skew=0.0, lift=0.004):
            q = [(s_ * (half_width(y, z) + lift), y, z) for y, z in ((y0_, z0), (y0_, z1), (y1_, z1 + skew), (y1_, z0 + skew))]
            m.quad(mat, *(q[::-1] if s_ > 0 else q))
        for z in (-0.985, 0.42):
            for a, b in ((0.56, 0.78), (0.78, 1.12), (1.12, 1.165), (1.165, 1.31)):
                flat("seam", z, z + 0.02, a, b)
        flat("seam", -0.985, 0.44, 0.555, 0.572)
        flat("stripe", -0.96, 0.30, 0.93, 1.02, 0.05)
        for k in range(3):
            flat("stripe", 0.38 + k * 0.15, 0.47 + k * 0.15, 0.93, 1.02, 0.05)
        x0, x1 = sorted((s_ * 0.98, s_ * 1.012))
        m.box("black", (x0, 1.055, 0.18), (x1, 1.10, 0.36), 0.006)
        m.beam("black", (s_ * 0.93, 1.38, -0.76), (s_ * 1.10, 1.42, -0.76), 0.016)
        x0, x1 = sorted((s_ * 1.06, s_ * 1.27))
        m.box("black", (x0, 1.36, -0.81), (x1, 1.60, -0.71), 0.015)
        behind("glass", x0 + 0.025, x1 - 0.025, 1.385, 1.575, -0.706)

    # cargo bed: floor, walls, wheel tubs, rails, roll bar, spare wheel
    zf, zr, iw, floor = 0.66, 2.47, 0.86, 0.90
    m.quad("bed", (-iw, floor, zr), (iw, floor, zr), (iw, floor, zf), (-iw, floor, zf))
    for x in np.linspace(-0.7, 0.7, 8):
        m.box("black", (x - 0.02, floor, zf + 0.02), (x + 0.02, floor + 0.012, zr - 0.02))
    behind("bed", -iw, iw, floor, 1.33, zf)
    ahead("bed", -iw, iw, floor, 1.33, zr)
    m.quad("bed", (-iw, floor, zr), (-iw, floor, zf), (-iw, 1.33, zf), (-iw, 1.33, zr))
    m.quad("bed", (iw, floor, zf), (iw, floor, zr), (iw, 1.33, zr), (iw, 1.33, zf))
    m.quad("paint", (-iw, 1.33, tail), (iw, 1.33, tail), (iw, 1.33, zr), (-iw, 1.33, zr))
    m.quad("paint", (-iw, 1.33, zf), (iw, 1.33, zf), (iw, 1.33, 0.60), (-iw, 1.33, 0.60))
    for s_ in (1, -1):
        q = [(s_ * iw, 1.33, tail), (s_ * 0.9525, 1.33, tail), (s_ * 0.9525, 1.33, 0.60), (s_ * iw, 1.33, 0.60)]
        m.quad("paint", *(q if s_ > 0 else q[::-1]))
        x0, x1 = sorted((s_ * 0.56, s_ * iw))
        m.box("bed", (x0, floor, REAR_Z - 0.64), (x1, 1.08, REAR_Z + 0.64), 0.04)
        m.beam("chrome", (s_ * 0.905, 1.40, 1.02), (s_ * 0.905, 1.40, 2.42), 0.02)
        for z in (1.04, 1.72, 2.40):
            m.beam("chrome", (s_ * 0.905, 1.32, z), (s_ * 0.905, 1.40, z), 0.015)
        m.beam("black", (s_ * 0.74, floor, 0.80), (s_ * 0.70, 1.90, 0.80), 0.032)
        m.beam("black", (s_ * 0.70, 1.86, 0.80), (s_ * 0.74, 1.34, 1.62), 0.026)
    m.beam("black", (-0.73, 1.89, 0.80), (0.73, 1.89, 0.80), 0.032)
    k, ry, rz = 20, 0.38, 1.50
    ring = [(math.cos(2 * math.pi * i / k) * ry, math.sin(2 * math.pi * i / k) * ry + rz) for i in range(k + 1)]
    for (xa, za), (xb, zb) in zip(ring, ring[1:]):
        m.quad("black", (xa, floor + 0.02, za), (xa, floor + 0.24, za), (xb, floor + 0.24, zb), (xb, floor + 0.02, zb))
        m.tri("black", (0, floor + 0.24, rz), (xb, floor + 0.24, zb), (xa, floor + 0.24, za))
        m.tri("chrome", (0, floor + 0.246, rz), (xb * .5, floor + 0.246, rz + (zb - rz) * .5), (xa * .5, floor + 0.246, rz + (za - rz) * .5))

    # tailgate and lamps
    rows = [0.60, 0.78, 1.12, 1.165, 1.33]
    for a, b in zip(rows, rows[1:]):
        wa, wb = half_width(a, tail), half_width(b, tail)
        m.quad("paint", (-wa, a, tail), (wa, a, tail), (wb, b, tail), (-wb, b, tail))
    z = tail + 0.005
    behind("seam", -0.765, 0.765, 0.715, 1.295, z)
    behind("paint", -0.75, 0.75, 0.73, 1.28, z + 0.004)
    behind("seam", -0.62, 0.62, 0.83, 1.10, z + 0.007)
    behind("paint", -0.605, 0.605, 0.845, 1.085, z + 0.010)
    behind("stripe", -0.605, 0.605, 0.93, 1.02, z + 0.013)
    m.box("black", (-0.10, 1.17, z), (0.10, 1.225, z + 0.03))
    for s_ in (1, -1):
        x0, x1 = sorted((s_ * 0.785, s_ * 0.935))
        m.box("black", (x0, 0.80, z - 0.01), (x1, 1.27, z + 0.016))
        m.box("tail", (x0 + .016, 0.955, z), (x1 - .016, 1.255, z + 0.03))
        m.box("reverse", (x0 + .016, 0.815, z), (x1 - .016, 0.94, z + 0.03))
    m.smooth()
    m.sort_slots(TRUCK_SLOTS)
    m.write("truck_boxy", TRUCK_MATERIALS)


def build_truck_rancher():
    """Silver work truck: raked cab with a real interior, wide flares, pressed-steel flatbed."""
    m = Mesh()
    hub, front, rear, arch_r = 0.47, -1.425, 1.425, 0.62
    nose, cowl, cab_rear, sill, belt = -2.20, -1.0, 0.42, 0.66, 1.545
    x_axis, y_axis, z_axis = np.eye(3)

    # ---- helpers: every face is turned to look towards `out`, a direction or a function of its centre
    def face(mat, pts, out):
        p = [np.asarray(q, float) for q in pts]
        n = np.cross(p[2] - p[0], p[-1] - p[1])
        d = out(sum(p) / len(p)) if callable(out) else np.asarray(out, float)
        if np.dot(n, d) < 0:
            p.reverse()
        (m.quad if len(p) == 4 else m.tri)(mat, *p)

    def strip(mat, a, b, out, closed=True):
        n = len(a)
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            face(mat, (a[i], a[j], b[j], b[i]), out)

    def fan(mat, loop, out, centre=None):
        c = sum(np.asarray(p, float) for p in loop) / len(loop) if centre is None else centre
        for a, b in zip(loop, loop[1:] + loop[:1]):
            face(mat, (c, a, b), out)

    def away(centre):
        return lambda c: c - np.asarray(centre, float)

    def rounded(w, h, r, k=4):  # rounded rectangle around (0, 0), as (u, v); w and h are half sizes
        pts = []
        for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            for a in np.linspace(0, math.pi / 2, k):
                t = a + i * math.pi / 2
                pts.append((sx * (w - r) + math.cos(t) * r, sy * (h - r) + math.sin(t) * r))
        return pts

    def corners(w, h, k=4):  # a plain rectangle with as many points as rounded()
        return [q for q in ((w, h), (-w, h), (-w, -h), (w, -h)) for _ in range(k)]

    def flat_z(loop, x, y, z):  # a (u, v) loop standing across the truck
        return [(x + u, y + v, z) for u, v in loop]

    def bar(mat, lo, hi, b=0.012):  # box with chamfered edges
        lo, hi = np.array(lo, float), np.array(hi, float)
        c = (lo + hi) / 2
        for ax in range(3):
            u, v = (ax + 1) % 3, (ax + 2) % 3
            for s in (0, 1):
                q = []
                for a_, b_ in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    p = np.zeros(3)
                    p[ax] = (lo, hi)[s][ax]
                    p[u] = lo[u] + b if a_ == 0 else hi[u] - b
                    p[v] = lo[v] + b if b_ == 0 else hi[v] - b
                    q.append(p)
                face(mat, q, away(c))
            for s in (0, 1):
                for t in (0, 1):  # the chamfer that runs along `ax`
                    q = []
                    for end, k in ((0, 0), (0, 1), (1, 1), (1, 0)):
                        p = np.zeros(3)
                        p[ax] = lo[ax] + b if end == 0 else hi[ax] - b
                        p[u] = (lo[u] + (b if k else 0)) if s == 0 else (hi[u] - (b if k else 0))
                        p[v] = (lo[v] + (0 if k else b)) if t == 0 else (hi[v] - (0 if k else b))
                        q.append(p)
                    face(mat, q, away(c))

    def tube(mat, a, b, r0, r1=None, sides=10, caps=True):
        a, b, r1 = np.array(a, float), np.array(b, float), r0 if r1 is None else r1
        d = (b - a) / np.linalg.norm(b - a)
        u = np.cross(d, y_axis if abs(d[1]) < 0.9 else x_axis)
        u /= np.linalg.norm(u)
        v = np.cross(d, u)
        t = [2 * math.pi * i / sides for i in range(sides)]
        la, lb = ([c + (u * math.cos(q) + v * math.sin(q)) * r for q in t] for c, r in ((a, r0), (b, r1)))
        strip(mat, la, lb, lambda c: c - a - d * np.dot(c - a, d))
        if caps:
            fan(mat, la, -d)
            fan(mat, lb, d)

    def torus(mat, c, normal, big, small, n=14, k=5):
        c, w = np.array(c, float), np.array(normal, float) / np.linalg.norm(normal)
        u = np.cross(w, x_axis if abs(w[0]) < 0.9 else y_axis)
        u /= np.linalg.norm(u)
        v = np.cross(w, u)

        def ring(i):
            o = u * math.cos(2 * math.pi * i / n) + v * math.sin(2 * math.pi * i / n)
            return c + o * big, [c + o * (big + small * math.cos(2 * math.pi * j / k)) + w * small * math.sin(2 * math.pi * j / k) for j in range(k)]
        for i in range(n):
            (ca, a), (cb, b) = ring(i), ring(i + 1)
            strip(mat, a, b, away((ca + cb) / 2))

    # ---- lower body: fenders, doors and hood as one skin, stretched over cross-sections along z
    def corner(z):  # how far the sides curve in at the nose and at the back of the cab
        for r, d in ((0.09, nose + 0.09 - z), (0.04, z - cab_rear + 0.04)):
            if d > 0:
                return r - math.sqrt(max(r * r - d * d, 0.0))
        return 0.0

    def shoulder(z):
        d = nose + 0.04 - z
        return float(np.interp(z, [nose, cowl], [1.385, belt])) - (0.04 - math.sqrt(max(0.0016 - d * d, 0.0)) if d > 0 else 0.0)

    def half_width(y, z):
        return float(np.interp(y, [0.66, 0.90, 0.95, 1.38, 1.50], [0.918, 0.952, 0.962, 0.958, 0.950])) - corner(z)

    def rim(t, extra=0.0):  # squared-off arch, as offsets from the hub
        c, q, r = math.cos(t), max(math.sin(t), 0.0), arch_r + extra
        return math.copysign(abs(c) ** (2 / 3), c) * r, q ** (2 / 3) * r

    def bottom(z):
        d = abs(z - front) / arch_r
        return max(sill, hub + arch_r * (1 - d ** 3) ** (1 / 3)) if d < 1 else sill

    turn = np.linspace(0, math.pi, 25)
    ends = [nose + 0.09 * (1 - math.cos(a)) for a in np.linspace(0, math.pi / 2, 6)]
    ends += [cab_rear - 0.04 * (1 - math.sin(a)) for a in np.linspace(0, math.pi / 2, 4)]
    zs = sorted(set(round(z, 5) for z in ends + [nose + 0.04, cowl] + [front + rim(t)[0] for t in turn]))
    rows = (0.90, 0.95, 1.38)

    def side_loop(z):  # from the shoulder's foot over to the hood, in 4 steps
        h, w = shoulder(z), half_width(1.50, z)
        return [(w - 0.05 + 0.05 * math.cos(a), h - 0.05 + 0.05 * math.sin(a)) for a in np.linspace(0, math.pi / 2, 5)]

    def hood(z):
        w, h = side_loop(z)[-1]
        lift = min((z - nose) / 0.12, 1.0)
        return [(w, h), (0.66, h + 0.003 * lift), (0.61, h + 0.024 * lift), (0.30, h + 0.036 * lift), (0.0, h + 0.040 * lift)]
    for z0, z1 in zip(zs, zs[1:]):
        for s in (1, -1):
            foot0, foot1 = side_loop(z0)[0][1], side_loop(z1)[0][1]
            for y0, y1 in zip((0.0,) + rows, rows + (9.0,)):
                a0, a1, b0, b1 = max(y0, bottom(z0)), max(y0, bottom(z1)), min(y1, foot0), min(y1, foot1)
                if b0 > a0 or b1 > a1:
                    b0, b1 = max(a0, b0), max(a1, b1)
                    face("paint", [(s * half_width(y, z), y, z) for y, z in ((a0, z0), (a1, z1), (b1, z1), (b0, z0))], (s, 0, 0))
            la, lb = ([(s * x, y, z) for x, y in side_loop(z) + (hood(z)[1:] if z1 <= cowl else [])] for z in (z0, z1))
            strip("paint", la, lb, (s * 0.3, 1, 0), closed=False)
    behind_wall = [0.66, 0.90, 0.95, 1.38, 1.495]
    for y0, y1 in zip(behind_wall, behind_wall[1:]):
        w0, w1 = half_width(y0, cab_rear), half_width(y1, cab_rear)
        face("paint", ((-w0, y0, cab_rear), (w0, y0, cab_rear), (w1, y1, cab_rear), (-w1, y1, cab_rear)), z_axis)
    loop = [(x, y, cab_rear) for x, y in side_loop(cab_rear)]
    strip("paint", loop, [(-x, y, z) for x, y, z in loop], z_axis, closed=False)

    for s in (1, -1):  # wheel wells, then the flares around them
        well = np.linspace(0.17, math.pi - 0.17, 25)
        w0, w1 = ([(s * x, hub + rim(t)[1], front + rim(t)[0]) for t in well] for x in (0.44, 0.955))
        strip("seam", w0, w1, lambda c: np.array((0, hub, front)) - c * (0, 1, 1), closed=False)
        fan("seam", w0, (s, 0, 0), centre=(s * 0.44, 0.70, front))
        lip = [(0.90, 0.0), (1.030, -0.004), (1.042, 0.010), (1.036, 0.066), (1.018, 0.082), (0.93, 0.092)]
        arc = np.linspace(0.13, math.pi - 0.13, 29)
        loops = [[(s * x, hub + rim(t, e)[1], front + rim(t, e)[0]) for t in arc] for x, e in lip]
        for (a, b), out in zip(zip(loops, loops[1:]), ("in", "side", "side", "side", "up")):
            strip("black", a, b, (lambda c: np.array((0, hub, front)) - c * (0, 1, 1)) if out == "in" else (lambda c: (s, 0, 0)) if out == "side"
                  else (lambda c: (c - (0, hub, front)) * (0, 1, 1) + (s * 0.1, 0, 0)), closed=False)
        for i in (0, -1):
            fan("black", [q[i] for q in loops], (0, -1, 0))

    # ---- nose: a dark one-piece panel let into the body, with the grille and two lamp pods
    for s in (1, -1):
        ys = [0.70, 0.90, 0.95, 1.295]
        strip("paint", [(s * half_width(y, nose), y, nose) for y in ys], [(s * 0.83, y, nose) for y in ys], -z_axis, closed=False)
        q = [(x, y, nose) for x, y in side_loop(nose)]
        strip("paint", [(s * x, y, z) for x, y, z in q], [(s * 0.83, min(y, shoulder(nose)), z) for x, y, z in q], -z_axis, closed=False)
    lo_y, hi_y = 0.70, shoulder(nose)
    mid_y = 1.152
    face("paint", ((-0.83, lo_y, nose), (0.83, lo_y, nose), (0.83, 0.97, nose), (-0.83, 0.97, nose)), -z_axis)
    ring_o = [(u, 0.97 if v < 0 else hi_y, nose) for u, v in corners(0.83, 1)]
    opening = flat_z(rounded(0.812, 0.166, 0.045), 0, mid_y, nose)
    strip("paint", ring_o, opening, -z_axis)
    strip("paint", opening, [(x, y, nose + 0.012) for x, y, _ in opening], lambda c: (0, mid_y - c[1], 0) if abs(c[1] - mid_y) > .15 else (-c[0], 0, 0))
    inner = flat_z(rounded(0.782, 0.138, 0.028), 0, mid_y, nose + 0.004)
    strip("black", [(x, y, nose + 0.012) for x, y, _ in opening], inner, -z_axis)
    strip("black", inner, [(x, y, nose + 0.08) for x, y, _ in inner], lambda c: (0, mid_y - c[1], 0) if abs(c[1] - mid_y) > .12 else (-c[0], 0, 0))
    face("seam", ((-0.79, 1.0, nose + 0.08), (0.79, 1.0, nose + 0.08), (0.79, 1.3, nose + 0.08), (-0.79, 1.3, nose + 0.08)), -z_axis)
    for y in np.linspace(1.050, 1.254, 4):
        bar("chrome", (-0.52, y - 0.012, nose - 0.002), (0.52, y + 0.012, nose + 0.030), 0.006)
    for x in np.linspace(-0.40, 0.40, 9):
        m.box("black", (x - 0.004, 1.015, nose + 0.045), (x + 0.004, 1.289, nose + 0.06))
    for s in (1, -1):
        x0, x1 = sorted((s * 0.515, s * 0.565))
        bar("black", (x0, 1.010, nose + 0.002), (x1, 1.294, nose + 0.078), 0.008)
        cx, back = s * 0.674, nose + 0.05
        face("black", ((cx - .115, 1.01, back), (cx + .115, 1.01, back), (cx + .115, 1.294, back), (cx - .115, 1.294, back)), -z_axis)
        for mat, cy, hh, lens in (("lamp", 1.187, 0.096, 0.020), ("amber", 1.047, 0.026, 0.010)):
            shell = [flat_z(rounded(0.097 - i, hh - i, max(0.022 - i, 0.006)), cx, cy, back + d) for i, d in ((0.0, 0.0), (0.0, -0.022), (0.010, -0.024), (0.012, -0.010))]
            strip("chrome" if mat == "lamp" else "black", shell[0], shell[1], away((cx, cy, back)))
            strip("chrome" if mat == "lamp" else "black", shell[1], shell[2], -z_axis)
            rings = [flat_z(rounded(0.087 * f, (hh - 0.010) * f, 0.014 * f), cx, cy, back - 0.012 - lens * (1 - f * f)) for f in (1.0, 0.62)]
            strip(mat, rings[0], rings[1], -z_axis)
            fan(mat, rings[1], -z_axis, centre=(cx, cy, back - 0.012 - lens))
        for i, x in enumerate((0.12, 0.40)):  # two cooling slots in the valance
            x0, x1 = sorted((s * x, s * (x + 0.24)))
            face("seam", ((x0, 0.922, nose - 0.002), (x1, 0.922, nose - 0.002), (x1 - 0.01, 0.945, nose - 0.002), (x0 + 0.01, 0.945, nose - 0.002)), -z_axis)

    # ---- front bumper, tow eyes, skid plate
    path = [(-1.045, -1.99), (-1.035, -2.10), (-0.86, -2.36), (-0.80, -2.385), (0.80, -2.385), (0.86, -2.36), (1.035, -2.10), (1.045, -1.99)]
    section = [(0.16, 0.640), (0.022, 0.640), (0.0, 0.668), (0.0, 0.855), (0.022, 0.883), (0.16, 0.883)]
    loops = []
    for x, z in path:
        k = 0.45 if abs(x) > 1.0 else 0.0  # the ends point sideways
        loops.append([(x - math.copysign(d * k * 2, x), y, z + d * (1 - k)) for d, y in section])
    for a, b in zip(loops, loops[1:]):
        c = (sum(np.array(p) for p in a + b) / 12)
        strip("black", a, b, lambda q, c=c: q - c, closed=False)
    for a, s in ((loops[0], -1), (loops[-1], 1)):
        fan("black", a, (s * 0.3, 0, 1))
    for s in (1, -1):
        x = s * 0.62
        bar("black", (x - 0.028, 0.715, -2.435), (x + 0.028, 0.815, -2.38), 0.012)
        tube("chrome", (x - 0.036, 0.765, -2.41), (x + 0.036, 0.765, -2.41), 0.011, sides=6)
        torus("black", (s * 0.42, 0.605, -2.30), (1, 0, 0), 0.045, 0.013, 12, 5)
        m.box("black", (s * 0.42 - 0.02, 0.62, -2.33), (s * 0.42 + 0.02, 0.66, -2.24))
    plate = [(0.655, -2.27), (0.60, -2.26), (0.475, -2.02), (0.465, -1.72)]
    for (y0, z0), (y1, z1) in zip(plate, plate[1:]):
        face("stripe", ((-0.46, y0, z0), (0.46, y0, z0), (0.43, y1, z1), (-0.43, y1, z1)), (0, -0.6, -1))
        for x in (-0.24, 0.0, 0.24):
            face("black", ((x - .02, y0 - .004, z0 - .006), (x + .02, y0 - .004, z0 - .006), (x + .02, y1 - .006, z1 - .004), (x - .02, y1 - .006, z1 - .004)), (0, -0.6, -1))

    # ---- cab above the belt line: four flat faces with rounded corners and real openings
    top_y = 2.185
    lo = {"fl": (-0.865, cowl), "fr": (0.865, cowl), "rf": (0.900, cowl + 0.05), "rb": (0.900, cab_rear - 0.04), "br": (0.860, cab_rear), "bl": (-0.860, cab_rear), "lb": (-0.900, cab_rear - 0.04), "lf": (-0.900, cowl + 0.05)}
    hi = {"fl": (-0.745, -0.645), "fr": (0.745, -0.645), "rf": (0.785, -0.595), "rb": (0.785, 0.335), "br": (0.750, 0.375), "bl": (-0.750, 0.375), "lb": (-0.785, 0.335), "lf": (-0.785, -0.595)}
    at_lo, at_hi = ({k: np.array((x, y, z)) for k, (x, z) in d.items()} for d, y in ((lo, belt), (hi, top_y)))
    mid = np.array((0, 1.8, -0.2))

    def on(a, b, u, v, depth=0.0):  # a point on the face between edges a and b; depth goes into the cab
        p = (at_lo[a] * (1 - u) + at_lo[b] * u) * (1 - v) + (at_hi[a] * (1 - u) + at_hi[b] * u) * v
        n = np.cross(at_lo[b] - at_lo[a], at_hi[a] - at_lo[a])
        n /= np.linalg.norm(n)
        return p - n * (depth if np.dot(n, p - mid) > 0 else -depth)
    outward = away(mid)

    def inward(c):
        return mid - c
    for a, b in (("fr", "rf"), ("rb", "br"), ("bl", "lb"), ("lf", "fl")):
        face("paint", (at_lo[a], at_lo[b], at_hi[b], at_hi[a]), outward)
    for a, b, u0, u1, v0, v1, r in (("fl", "fr", .045, .955, .05, .955, .06), ("rf", "rb", .075, .80, .045, .925, .05),
                                    ("lf", "lb", .075, .80, .045, .925, .05), ("bl", "br", .13, .87, .14, .86, .07)):
        wide = np.linalg.norm(at_lo[a] - at_lo[b])
        hole = [((u0 + u1) / 2 + u / wide, (v0 + v1) / 2 + v / 0.64) for u, v in rounded((u1 - u0) / 2 * wide, (v1 - v0) / 2 * 0.64, r)]
        cu, cv = (u0 + u1) / 2, (v0 + v1) / 2
        small = [(cu + (u - cu) * (1 - 0.034 / (u1 - u0) / wide * 1.3), cv + (v - cv) * (1 - 0.05 / (v1 - v0) * 1.1)) for u, v in hole]
        outer = [on(a, b, (u + 1) / 2, (v + 1) / 2) for u, v in corners(1, 1)]
        edge = [on(a, b, u, v) for u, v in hole]
        strip("paint", outer, edge, outward)
        strip("seam", edge, [on(a, b, u, v, 0.006) for u, v in small], outward)  # rubber seal
        pane = [on(a, b, u, v, 0.010) for u, v in small]
        fan("glass", pane, outward)
        strip("black", [on(a, b, (u + 1) / 2, (v + 1) / 2, 0.035) for u, v in corners(1, 1)], [on(a, b, u, v, 0.03) for u, v in small], inward)
        if a in ("rf", "lf"):  # quarter-light bar and the door's outline around the window
            bar_ = [(u0 + 0.125, v0 + .02), (u0 + 0.145, v0 + .02), (u0 + 0.145, v1 - .02), (u0 + 0.125, v1 - .02)]
            face("seam", [on(a, b, u, v, 0.004) for u, v in bar_], outward)
            for q in (((.045, 0), (.052, 0), (.052, .96), (.045, .96)), ((.828, 0), (.835, 0), (.835, .96), (.828, .96)), ((.045, .955), (.835, .955), (.835, .967), (.045, .967))):
                face("seam", [on(a, b, u, v, -0.002) for u, v in q], outward)

    # roof: loops that round over from the pillars to a lightly crowned top with pressed ribs
    def roof_loop(grow, y, r):
        z0, z1, w = -0.642 - grow, 0.374 + grow, 0.785 + grow
        return [(u, y, (z0 + z1) / 2 + v) for u, v in rounded(w, (z1 - z0) / 2, r, 6)]
    loops = [roof_loop(-0.012, top_y - 0.010, 0.05), roof_loop(0.004, top_y - 0.010, 0.05), roof_loop(0.006, top_y + 0.008, 0.055),
             roof_loop(-0.008, top_y + 0.040, 0.06), roof_loop(-0.036, top_y + 0.063, 0.07), roof_loop(-0.10, top_y + 0.078, 0.06)]
    strip("paint", loops[0], loops[1], -y_axis)
    for a, b in zip(loops[1:], loops[2:]):
        strip("paint", a, b, lambda c: (c - (0, top_y - 0.25, -0.13)) * (0.6, 1, 0.8))
    fan("paint", loops[-1], y_axis, centre=(0, top_y + 0.088, -0.134))
    for x in (-0.44, 0.0, 0.44):
        y = top_y + 0.0835
        m.slab("paint", [(x - .045, -.50), (x + .045, -.50), (x + .045, .24), (x - .045, .24)], y - 0.004, y + 0.008, 0.016)
    face("black", ((-0.76, top_y - 0.02, -0.62), (0.76, top_y - 0.02, -0.62), (0.76, top_y - 0.02, 0.35), (-0.76, top_y - 0.02, 0.35)), -y_axis)

    # ---- inside the cab: tub, dashboard, wheel, two bucket seats
    for s in (1, -1):
        face("black", ((s * 0.86, 1.0, cowl), (s * 0.86, 1.0, cab_rear), (s * 0.86, belt + .02, cab_rear), (s * 0.86, belt + .02, cowl)), (-s, 0, 0))
    face("black", ((-0.86, 1.0, cab_rear - .05), (0.86, 1.0, cab_rear - .05), (0.86, belt + .06, cab_rear - .05), (-0.86, belt + .06, cab_rear - .05)), -z_axis)
    face("black", ((-0.86, 1.02, cowl), (0.86, 1.02, cowl), (0.86, 1.02, cab_rear), (-0.86, 1.02, cab_rear)), y_axis)
    dash = [(1.30, -0.62), (1.50, -0.66), (1.575, -0.72), (1.585, -0.98)]
    for (y0, z0), (y1, z1) in zip(dash, dash[1:]):
        face("black", ((-0.84, y0, z0), (0.84, y0, z0), (0.84, y1, z1), (-0.84, y1, z1)), (0, 1, 1))
    bar("black", (-0.62, 1.55, -0.80), (-0.22, 1.63, -0.68), 0.02)
    torus("black", (-0.42, 1.60, -0.50), (0, 0.55, 0.83), 0.185, 0.014, 18, 5)
    tube("black", (-0.42, 1.60, -0.50), (-0.42, 1.48, -0.68), 0.028, sides=6)
    for a in (math.pi, 0.0, -math.pi / 2):
        o = np.array((math.cos(a), math.sin(a) * 0.83, -math.sin(a) * 0.55)) * 0.18
        m.beam("black", (-0.42, 1.60, -0.50), np.array((-0.42, 1.60, -0.50)) + o, 0.012)
    for x in (-0.42, 0.42):
        bar("bed", (x - 0.24, 1.08, -0.38), (x + 0.24, 1.25, 0.14), 0.04)
        bar("bed", (x - 0.23, 1.20, 0.06), (x + 0.23, 1.78, 0.20), 0.045)
        bar("bed", (x - 0.13, 1.79, 0.09), (x + 0.13, 1.95, 0.18), 0.035)

    # ---- cowl vent, wipers, seams, handles, mirrors
    def hood_y(x, z):
        q = hood(z)[::-1]
        return float(np.interp(abs(x), [a for a, _ in q], [b for _, b in q]))
    for s in (1, -1):
        for x in np.arange(0.12, 0.56, 0.055):
            face("seam", [(s * x_, hood_y(x_, z) + .0025, z) for x_, z in ((x, -1.10), (x + .034, -1.10), (x + .034, -1.035), (x, -1.035))], y_axis)
    face("paint", (on("fl", "fr", 0, 0), on("fl", "fr", 1, 0), (0.80, belt, cowl), (-0.80, belt, cowl)), y_axis)
    q = [(x, y, cowl) for x, y in ((-0.80, belt), (-0.61, belt + .024), (0.0, belt + .040), (0.61, belt + .024), (0.80, belt))]
    strip("seam", q, [(x, y + 0.004, cowl + 0.03) for x, y, _ in q], (0, 1, -0.2), closed=False)
    for pivot, reach in ((0.40, 0.09), (0.86, 0.55)):  # arm from the cowl, blade lying along the glass
        a, b = on("fl", "fr", pivot, 0.0, -0.030), on("fl", "fr", pivot - 0.17, .095, -0.034)
        m.beam("seam", a, b, 0.010)
        m.beam("seam", on("fl", "fr", pivot - 0.01, .075, -0.018), on("fl", "fr", reach, .120, -0.018), 0.009)
    for s in (1, -1):
        def on_side(z0, z1, a, b, mat="seam", lift=0.0025):
            for y0, y1 in zip((0.0,) + rows, rows + (9.0,)):
                q0, q1 = max(a, y0), min(b, y1)
                if q1 > q0:
                    face(mat, [(s * (half_width(y, z) + lift), y, z) for y, z in ((q0, z0), (q0, z1), (q1, z1), (q1, z0))], (s, 0, 0))
        for z in (-0.885, 0.262):  # door gaps, over the shoulder up to the belt line
            on_side(z, z + 0.012, 0.745, 1.495)
            a, b = ([(s * (x + .002), y + .002, z_) for x, y in side_loop(z_)] for z_ in (z, z + 0.012))
            strip("seam", a, b, (s, 1, 0), closed=False)
        on_side(-0.885, 0.274, 0.733, 0.745)
        a, b = ([(s * (half_width(1.5, z) - d), shoulder(z) + 0.0045, z) for z in np.linspace(nose + 0.05, -1.10, 6)] for d in (0.060, 0.070))
        strip("seam", a, b, y_axis, closed=False)  # hood gap
        x0, x1 = sorted((s * 0.955, s * 0.985))
        face("seam", [(s * 0.9635, y, z) for y, z in ((1.375, 0.03), (1.375, 0.215), (1.445, 0.215), (1.445, 0.03))], (s, 0, 0))
        bar("black", (x0, 1.405, 0.04), (x1, 1.435, 0.205), 0.008)
        # mirror on a bent arm
        m.beam("black", (s * 0.93, 1.50, -0.80), (s * 1.03, 1.55, -0.84), 0.016)
        m.beam("black", (s * 1.03, 1.55, -0.84), (s * 1.075, 1.70, -0.84), 0.013)
        cx = s * 1.105
        shell = [[(cx + u, 1.79 + v, z) for u, v in rounded(w, h, r)] for w, h, r, z in ((.055, .085, .03, -.925), (.078, .115, .035, -.895), (.082, .120, .035, -.835), (.072, .110, .03, -.825))]
        fan("black", shell[0], -z_axis)
        for a, b in zip(shell, shell[1:]):
            strip("black", a, b, away((cx, 1.79, -.865)))
        fan("glass", shell[3], z_axis)
        # rocker below the door
        x0, x1 = sorted((s * 0.70, s * 0.905))
        bar("black", (x0, 0.60, -0.80), (x1, 0.665, cab_rear - 0.01), 0.012)

    # ---- chassis
    for s in (1, -1):
        x0, x1 = sorted((s * 0.33, s * 0.44))
        m.box("black", (x0, 0.66, -2.20), (x1, 0.82, 2.30))
        x0, x1 = sorted((s * 0.52, s * 0.88))
        bar("black", (x0, 0.66, 0.46), (x1, 0.98, 0.74), 0.03)  # fuel tank and battery box
        m.beam("black", (s * 0.30, 0.54, -1.10), (s * 0.55, 0.48, front - 0.02), 0.03)
        tube("black", (s * 0.56, 0.52, front), (s * 0.50, 0.98, front), 0.055, sides=8)  # spring and damper
    m.box("black", (-0.33, 0.56, -1.95), (0.33, 1.02, 0.9))
    m.box("black", (-0.90, 0.70, -0.80), (0.90, 0.80, cab_rear - 0.01))
    for z, x in ((0.62, 0.90), (1.10, 0.62), (1.75, 0.62), (2.15, 0.90)):
        m.box("black", (-x, 0.98, z), (x, 1.092, z + 0.07))
    tube("stripe", (0.60, 0.60, 1.98), (0.93, 0.585, 2.06), 0.034, sides=8, caps=False)
    fan("seam", [(0.932, 0.585 + math.sin(t) * .030, 2.06 + math.cos(t) * .030) for t in np.linspace(0, 2 * math.pi, 9)[:-1]], x_axis)

    # ---- flatbed: pressed-steel sides on a flat floor
    b0, b1, floor, rail = 0.50, 2.30, 1.13, 1.545
    m.box("black", (-0.42, 0.80, b0 + 0.04), (0.42, 1.0, b1 - 0.06))
    m.box("black", (-0.955, 1.092, b0), (0.955, floor, b1))
    face("bed", ((-0.93, floor + .002, b0), (0.93, floor + .002, b0), (0.93, floor + .002, b1), (-0.93, floor + .002, b1)), y_axis)
    for x in np.linspace(-0.78, 0.78, 9):
        m.box("bed", (x - 0.014, floor, b0 + 0.04), (x + 0.014, floor + 0.010, b1 - 0.04))

    def pressed(p, u, v, n, w, h, bands):  # steel sheet with sunken bands; p = lower corner, u across, v up
        p, u, v, n = (np.array(q, float) for q in (p, u, v, n))

        def at(a, b, d=0.0):
            return p + u * a + v * b + n * d
        edges = [0.0] + [e for b in bands for e in b] + [h]
        for a, b in zip(edges[::2], edges[1::2]):
            face("stripe", (at(0, a), at(w, a), at(w, b), at(0, b)), n)
        for a, b in bands:
            i, j, d = 0.05, 0.026, -0.016
            face("stripe", (at(0, a), at(i, a), at(i, b), at(0, b)), n)
            face("stripe", (at(w - i, a), at(w, a), at(w, b), at(w - i, b)), n)
            o = [(i, a), (w - i, a), (w - i, b), (i, b)]
            q = [(i + j, a + j), (w - i - j, a + j), (w - i - j, b - j), (i + j, b - j)]
            for k in range(4):
                l = (k + 1) % 4
                face("stripe", (at(*o[k]), at(*o[l]), at(*q[l], d), at(*q[k], d)), n)
            face("stripe", [at(*e, d) for e in q], n)
    height = rail - 1.088
    bands = ((0.055, 0.205), (0.245, 0.395))
    for s in (1, -1):
        x = s * 0.982
        pressed((x, 1.088, b0), z_axis, y_axis, (s, 0, 0), b1 - b0, height, bands)
        face("stripe", ((s * .935, floor, b0), (s * .935, floor, b1), (s * .935, rail, b1), (s * .935, rail, b0)), (-s, 0, 0))
        face("stripe", ((s * .935, 1.088, b0), (s * .935, 1.088, b1), (x, 1.088, b1), (x, 1.088, b0)), -y_axis)
        x0, x1 = sorted((s * 0.922, s * 0.994))
        bar("black", (x0, rail - 0.004, b0 - 0.012), (x1, rail + 0.030, b1 + 0.012), 0.009)
        for z in (b0 - 0.008, b1 - 0.034):  # corner posts with a drop catch
            bar("stripe", (x0, 1.07, z), (sorted((x0, x1))[1], rail + 0.002, z + 0.042), 0.008)
        c0, c1 = sorted((s * 0.985, s * 1.012))
        bar("black", (c0, 1.455, b0 + 0.045), (c1, 1.49, b0 + 0.165), 0.008)
        bar("black", (c0, 1.455, b1 - 0.165), (c1, 1.49, b1 - 0.045), 0.008)
        for z in (0.78, 1.40, 2.02):  # hinge straps
            bar("chrome", (c0, 1.095, z - 0.018), (sorted((c0, s * 1.002))[1] if s > 0 else c1, 1.275, z + 0.018), 0.005)
            tube("chrome", (s * 0.996, 1.102, z - 0.03), (s * 0.996, 1.102, z + 0.03), 0.014, sides=8)
    for z, n, inner_z in ((b0, -1, b0 + 0.045), (b1, 1, b1 - 0.045)):
        pressed((-0.94, 1.088, z), x_axis, y_axis, (0, 0, n), 1.88, height, bands)
        face("stripe", ((-.935, floor, inner_z), (.935, floor, inner_z), (.935, rail, inner_z), (-.935, rail, inner_z)), (0, 0, -n))
        bar("black", (-0.93, rail - 0.004, min(z, inner_z) - 0.012), (0.93, rail + 0.030, max(z, inner_z) + 0.012), 0.009)
    for x in (-0.55, 0.0, 0.55):
        bar("chrome", (x - 0.018, 1.095, b1 + 0.002), (x + 0.018, 1.275, b1 + 0.020), 0.005)

    # ---- tail: upright lamps on the tailgate, bumper beam, plate, guards around the rear wheels
    for s in (1, -1):
        x0, x1 = sorted((s * 0.74, s * 0.89))
        bar("black", (x0, 1.105, b1 - 0.002), (x1, 1.52, b1 + 0.022), 0.008)
        bar("tail", (x0 + .014, 1.235, b1 + 0.01), (x1 - .014, 1.505, b1 + 0.040), 0.010)
        bar("reverse", (x0 + .014, 1.12, b1 + 0.01), (x1 - .014, 1.222, b1 + 0.036), 0.008)
        x0, x1 = s * 0.67, s * 0.975
        guard = [(1.075, 1.03), (0.98, 0.93), (0.82, 0.845), (0.70, 0.80)]
        for (y0, z0), (y1, z1) in zip(guard, guard[1:]):
            q = ((x0, y0, z0), (x1, y0, z0), (x1, y1, z1), (x0, y1, z1))
            face("stripe", q, (0, 0.5, -1))
            face("black", [(x, y - .004, z + .006) for x, y, z in q], (0, -0.5, 1))
            for x in (0.74, 0.82, 0.90):
                face("stripe", [(s * (x + d), y + .004, z - .007) for d, y, z in ((-.012, y0, z0), (.012, y0, z0), (.012, y1, z1), (-.012, y1, z1))], (0, 0.5, -1))
            face("stripe", ((x1, y0, z0), (x1, y1, z1), (x1, y1 - .02, z1 + .035), (x1, y0 - .02, z0 + .035)), (s, 0, 0))
        a, b = sorted((x0, x1))
        m.box("black", (a, 0.36, 2.02), (b, 1.07, 2.045))
    bar("black", (-0.98, 0.66, 2.30), (0.98, 0.84, 2.46), 0.018)
    face("plate", ((-0.16, 0.70, 2.463), (0.16, 0.70, 2.463), (0.16, 0.80, 2.463), (-0.16, 0.80, 2.463)), z_axis)
    torus("black", (0.0, 0.62, 2.44), (1, 0, 0), 0.04, 0.012, 10, 5)
    m.smooth(32.0)
    m.sort_slots(TRUCK_SLOTS)
    m.write("truck_rancher", TRUCK_MATERIALS)


def build_wheel():
    """Outer face towards +X; origin at the hub."""
    m, k, r, w = Mesh(), 40, WHEEL_RADIUS, 0.15
    prof = [(-w, r * 0.60), (-w, r * 0.93), (-w * 0.72, r), (w * 0.72, r), (w, r * 0.93), (w, r * 0.62)]

    def p(x, rad, i):
        t = 2 * math.pi * i / k
        return np.array((x, math.sin(t) * rad, math.cos(t) * rad))
    for i in range(k):
        for (xa, ra), (xb, rb) in zip(prof, prof[1:]):
            mat = "tread" if ra == rb == r and i % 4 > 1 else "tyre"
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
    m.smooth(50.0)
    m.write("wheel_classic", {
        "tyre": ((0.085, 0.072, 0.06), 0, 1.0), "tread": ((0.17, 0.13, 0.095), 0, 1.0),
        "rim": ((0.40, 0.37, 0.31), 0.35, 0.45), "hole": ((0.02, 0.02, 0.02), 0, 1), "chrome": ((0.56, 0.56, 0.55), 0.7, 0.3)})


def build_wheel_rancher():
    """All-terrain tyre on a drilled steel rim. Outer face towards +X; origin at the hub."""
    m, k, r, w, rr = Mesh(), 48, 0.47, 0.15, 0.255

    def p(x, rad, t):
        return np.array((x, math.sin(t) * rad, math.cos(t) * rad))

    def turn(mat, prof, n=k):  # spins an (x, radius) profile round the axle, outside face first
        for i in range(n):
            t0, t1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            for (xa, ra), (xb, rb) in zip(prof, prof[1:]):
                m.quad(mat, p(xa, ra, t1), p(xa, ra, t0), p(xb, rb, t0), p(xb, rb, t1))
    turn("tyre", [(-w * .86, rr), (-w * .97, r * .70), (-w, r * .82), (-w * .92, r * .93), (-w * .70, r * .955), (w * .70, r * .955),
                  (w * .92, r * .93), (w, r * .82), (w * .97, r * .70), (w * .86, rr + .012)])
    turn("tyre", [(-w * .3, 0.0), (-w * .86, rr)], 16)
    turn("rim", [(w * .86, rr + .012), (w * .93, rr + .006), (w * .92, rr - .010), (w * .80, rr - .022), (w * .30, rr - .036)])
    # drilled centre: flat ring, with the holes as dark discs set into it
    turn("rim", [(w * .30, rr - .036), (w * .42, rr - .060), (w * .52, .125), (w * .40, .098), (w * .40, .064)], 24)
    turn("chrome", [(w * .40, .064), (w * .72, .058), (w * .76, .046), (w * .98, .043), (w * 1.02, .034), (w * 1.02, .0)], 12)
    for i in range(10):
        t = 2 * math.pi * i / 10
        c, u, v = p(0, .160, t), np.array((0, math.cos(t), -math.sin(t))), np.array((0, math.sin(t), math.cos(t)))

        def at(rad, a, lift):
            q = c + u * math.cos(a) * rad + v * math.sin(a) * rad
            d = math.hypot(q[1], q[2])
            return q + np.array((w * float(np.interp(d, [.098, .125, rr - .060, rr - .036], [.40, .52, .42, .30])) + lift, 0, 0))
        ring = [2 * math.pi * j / 10 for j in range(10)]
        for a, b in zip(ring, ring[1:] + ring[:1]):
            q = [at(.027, a, .003), at(.027, b, .003), at(.032, b, .001), at(.032, a, .001)]
            m.quad("rim", *q)
            q = [at(0, 0, .003), at(.027, a, .003), at(.027, b, .003)]
            n = np.cross(q[1] - q[0], q[2] - q[0])
            m.tri("hole", *(q if n[0] > 0 else (q[0], q[2], q[1])))
    for i in range(6):
        c = p(w * .40, .081, 2 * math.pi * (i + .5) / 6)
        m.disc("chrome", c + (0.016, 0, 0), 0.011, "x", 6)
        for j in range(6):
            a, b = (2 * math.pi * (j + n) / 6 for n in (0, 1))
            q = [c + np.array((x, math.sin(t) * .011, math.cos(t) * .011)) for x, t in ((0, a), (0, b), (.016, b), (.016, a))]
            m.quad("chrome", *q[::-1])
    m.smooth(40.0)
    # tread: two staggered rows down the middle, and shoulder blocks that bite into the sidewall
    pitch = 26
    for i in range(pitch):
        for x0, x1, skew, shift, size in ((-.98, -.50, .10, 0.0, .33), (-.44, -.03, -.14, .5, .36), (.03, .44, .14, 0.0, .36), (.50, .98, -.10, .5, .33)):
            t = 2 * math.pi * (i + shift) / pitch
            half = 2 * math.pi / pitch * size
            outer = abs(x0) > .9 or abs(x1) > .9
            c = []
            for lo in (True, False):
                for x, d in ((x0, -1), (x1, -1), (x1, 1), (x0, 1)):
                    edge = abs(x) > .9
                    rad = (r * .925 if edge else r * .95) if lo else (r * .972 if edge else r)
                    c.append(p(x * w, rad, t + half * d * (1.0 if lo else .86) + skew * x * .35))
            for f in ((4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
                q = [c[n] for n in f]
                n = np.cross(q[2] - q[0], q[3] - q[1])
                mid = sum(q) / 4 - sum(c) / 8
                m.quad("tread", *(q if np.dot(n, mid) > 0 else q[::-1]))
            if outer and i % 2 == 0:  # sidewall bar
                sx = 1 if x1 > .9 else -1
                q = [p(sx * (w * 1.0 + .004), rad, t + half * d) for rad, d in ((r * .76, -.5), (r * .76, .5), (r * .925, .8), (r * .925, -.8))]
                n = np.cross(q[2] - q[0], q[3] - q[1])
                m.quad("tread", *(q if n[0] * sx > 0 else q[::-1]))
    m.write("wheel_rancher", {
        "tyre": ((0.255, 0.250, 0.245), 0, 0.95), "tread": ((0.315, 0.305, 0.290), 0, 1.0),
        "rim": ((0.27, 0.275, 0.28), 0.4, 0.5), "hole": ((0.01, 0.01, 0.01), 0, 1), "chrome": ((0.50, 0.49, 0.47), 0.7, 0.38)})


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
        dark = np.array((0.045, 0.08, 0.042)) * (1 + 0.45 * f)
        lite = np.array((0.15, 0.215, 0.085)) * (1 + 0.35 * f)
        for i in range(k * 2):
            a, b = ring[i], ring[(i + 1) % (k * 2)]
            tone = rng.uniform(0.86, 1.12)
            m.tri("tree", b, a, apex, (lite * tone, lite * tone, dark * tone))
            m.tri("tree", a, b, (0, y0 + 0.35, 0), (dark * .7,) * 3)
    m.write(name, {"tree": ((1, 1, 1), 0, 1.0)}, colours=True)


def icosphere(levels):
    """Unit sphere from a subdivided icosahedron: (points, triangles)."""
    t = (1 + 5 ** .5) / 2
    v = [np.array(p, float) for p in ((-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t),
                                      (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1))]
    v = [p / np.linalg.norm(p) for p in v]
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
         (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    for _ in range(levels):
        cache, out = {}, []

        def mid(a, b):
            key = (min(a, b), max(a, b))
            if key not in cache:
                q = v[a] + v[b]
                v.append(q / np.linalg.norm(q))
                cache[key] = len(v) - 1
            return cache[key]
        for a, b, c in f:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            out += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        f = out
    return v, f


def build_rock(name, seed):
    rng, m = np.random.default_rng(seed), Mesh()
    v, out = icosphere(1)
    pts = [p * rng.uniform(0.78, 1.08) * np.array((1.0, 0.72, 0.85)) for p in v]
    for a, b, c in out:
        n = np.cross(pts[b] - pts[a], pts[c] - pts[a])
        up = n[1] / np.linalg.norm(n)
        col = np.array((0.47, 0.43, 0.38)) * (0.72 + 0.28 * up) * rng.uniform(0.92, 1.08)
        # moss settles on the flatter tops
        col = col * 0.55 + np.array((0.33, 0.36, 0.17)) * 0.45 if up > 0.72 else col
        m.tri("rock", pts[a], pts[b], pts[c], np.clip(col, 0, 1))
    m.write(name, {"rock": ((1, 1, 1), 0, 1.0)}, colours=True)


def trunk(m, sides, r0, r1, height, colour):
    for i in range(sides):
        a, b = 2 * math.pi * i / sides, 2 * math.pi * (i + 1) / sides
        m.quad("tree", (math.cos(b) * r0, -0.5, math.sin(b) * r0), (math.cos(a) * r0, -0.5, math.sin(a) * r0),
               (math.cos(a) * r1, height, math.sin(a) * r1), (math.cos(b) * r1, height, math.sin(b) * r1),
               np.array(colour) * (0.8 + 0.1 * (i % 3)))


def leaf_blob(m, rng, centre, radii, levels, dark, lite, rough=0.16):
    """Lumpy ball of leaves, dark underneath and light on top."""
    v, f = icosphere(levels)
    pts = [np.array(centre) + p * np.array(radii) * rng.uniform(1 - rough, 1 + rough) for p in v]

    def shade(q):
        return np.array(dark) + (np.array(lite) - np.array(dark)) * np.clip((q[1] - centre[1]) / radii[1] * 0.5 + 0.5, 0, 1)
    for a, b, c in f:
        tone = rng.uniform(0.9, 1.1)
        m.tri("tree", pts[a], pts[b], pts[c], np.clip([shade(pts[k]) * tone for k in (a, b, c)], 0, 1))


def build_broadleaf():
    """Neutral light greens: the stage tints each tree between summer and early autumn."""
    rng, m = np.random.default_rng(8), Mesh()
    trunk(m, 6, 0.26, 0.17, 3.4, (0.34, 0.27, 0.20))
    dark, lite = (0.085, 0.105, 0.04), (0.29, 0.33, 0.12)
    for centre, radii in (((0.0, 5.3, 0.0), (2.0, 1.7, 1.9)), ((1.2, 4.2, 0.5), (1.4, 1.1, 1.3)), ((-1.1, 4.4, -0.6), (1.5, 1.2, 1.4))):
        leaf_blob(m, rng, centre, radii, 1, dark, lite)
    m.write("broadleaf", {"tree": ((1, 1, 1), 0, 1.0)}, colours=True)
    m = Mesh()
    trunk(m, 3, 0.24, 0.18, 3.6, (0.34, 0.27, 0.20))
    leaf_blob(m, rng, (0.0, 4.8, 0.0), (2.5, 2.1, 2.3), 0, dark, lite, 0.1)
    m.write("broadleaf_far", {"tree": ((1, 1, 1), 0, 1.0)}, colours=True)


def build_pine_far():
    """Stand-in for pines beyond the reach of detail."""
    m, k = Mesh(), 6
    for t in range(3):
        f = t / 3
        y0, y1, rad = 1.2 + 7.6 * f, min(1.2 + 7.6 * f + 4.4, 9.5), 2.1 * (1 - f) ** 0.8 + 0.25
        for i in range(k):
            a, b = 2 * math.pi * i / k + t, 2 * math.pi * (i + 1) / k + t
            dark, lite = np.array((0.05, 0.085, 0.045)) * (1 + 0.4 * f), np.array((0.13, 0.19, 0.078)) * (1 + 0.3 * f)
            m.tri("tree", (math.cos(b) * rad, y0, math.sin(b) * rad), (math.cos(a) * rad, y0, math.sin(a) * rad), (0, y1, 0),
                  (lite, lite, dark))
    m.write("pine_far", {"tree": ((1, 1, 1), 0, 1.0)}, colours=True)


def build_bush():
    rng, m = np.random.default_rng(12), Mesh()
    leaf_blob(m, rng, (0.0, 0.45, 0.0), (0.95, 0.75, 0.85), 1, (0.055, 0.08, 0.03), (0.21, 0.25, 0.085), 0.2)
    m.write("bush", {"tree": ((1, 1, 1), 0, 1.0)}, colours=True)


def build_grass(name, seed, blades, height, spread, root, tip, flower=None):
    """Loose blades with upward normals, so they take the same light as the ground."""
    rng, m = np.random.default_rng(seed), Mesh()
    up = (np.array((0.0, 1.0, 0.0)),) * 3
    for i in range(blades):
        ang, rad = 2 * math.pi * i / blades + rng.uniform(-0.4, 0.4), spread * math.sqrt(rng.random())
        base = np.array((math.cos(ang) * rad, -0.05, math.sin(ang) * rad))
        h, lean = height * rng.uniform(0.65, 1.15), rng.uniform(0.1, 0.4) * height
        top = base + np.array((math.cos(ang) * lean, h, math.sin(ang) * lean))
        turn = rng.uniform(0, math.pi)
        half = np.array((math.cos(turn), 0, math.sin(turn))) * (0.045 + 0.05 * height)
        tone = rng.uniform(0.85, 1.15)
        r_, t_ = np.array(root) * tone, np.clip(np.array(tip) * tone, 0, 1)
        m.tri("grass", base - half, base + half, top, (r_, r_, t_), up)
        if flower is not None and i % 2 == 0:
            q = 0.032
            m.quad("grass", top + (-q, 0, -q), top + (-q, 0, q), top + (q, 0, q), top + (q, 0, -q), flower)
    m.write(name, {"grass": ((1, 1, 1), 0, 1.0)}, colours=True)


# ------------------------------------------------------------------ roadside
def coloured_box(m, lo, hi, colour, tone=1.0):
    before = len(m.tris.get("prop", []))
    m.box("prop", lo, hi)
    m.tris["prop"][before:] = [(p, n, (np.clip(np.array(colour) * tone, 0, 1),) * 3) for p, n, _ in m.tris["prop"][before:]]


def build_fence():
    """One 3 m bay along +X: a post at the origin and three split rails."""
    rng, m = np.random.default_rng(4), Mesh()
    wood = (0.47, 0.40, 0.32)
    coloured_box(m, (-0.08, -0.7, -0.08), (0.08, 1.22, 0.08), wood, 0.85)
    for i, y in enumerate((0.32, 0.66, 1.0)):
        z = 0.07 if i % 2 else -0.07
        coloured_box(m, (-0.1, y + rng.uniform(-.03, .03), z - 0.035), (3.1, y + 0.11, z + 0.035), wood, rng.uniform(0.92, 1.12))
    m.write("fence", {"prop": ((1, 1, 1), 0, 1.0)}, colours=True)


def build_hay_bale():
    """Round bale lying on its side, axis along X, resting on y = 0."""
    m, k, r, w = Mesh(), 14, 0.78, 0.62
    gold, end = np.array((0.74, 0.60, 0.30)), np.array((0.62, 0.49, 0.24))
    ring = [(math.cos(2 * math.pi * i / k) * r + r, math.sin(2 * math.pi * i / k) * r) for i in range(k + 1)]
    for i, ((ya, za), (yb, zb)) in enumerate(zip(ring, ring[1:])):
        m.quad("prop", (w, ya, za), (-w, ya, za), (-w, yb, zb), (w, yb, zb), gold * (0.93 + 0.07 * (i % 3)))
        for x, inner in ((w, 0.0), (-w, 0.0)):
            for f0, f1, tone in ((0.0, 0.35, 0.78), (0.35, 0.7, 1.0), (0.7, 1.0, 0.86)):
                q = [(x, r + (ya - r) * f0, za * f0), (x, r + (ya - r) * f1, za * f1), (x, r + (yb - r) * f1, zb * f1), (x, r + (yb - r) * f0, zb * f0)]
                m.quad("prop", *(q if x > 0 else q[::-1]), end * tone)
    m.write("hay_bale", {"prop": ((1, 1, 1), 0, 1.0)}, colours=True)


def build_barn():
    """Gambrel barn with its big doors on -Z, and a silo beside it."""
    rng, m = np.random.default_rng(6), Mesh()
    red, white, roof, stone = np.array((0.50, 0.13, 0.09)), np.array((0.85, 0.82, 0.74)), np.array((0.36, 0.34, 0.34)), np.array((0.45, 0.43, 0.40))
    w, d, wall = 4.4, 6.5, 3.6
    profile = [(-w, wall), (-3.2, 5.7), (0.0, 7.1), (3.2, 5.7), (w, wall)]  # gambrel outline

    def top(x):
        return float(np.interp(x, [p[0] for p in profile], [p[1] for p in profile]))
    coloured_box(m, (-w - 0.08, -2.5, -d - 0.08), (w + 0.08, 0.35, d + 0.08), stone)
    for i in range(22):  # plank gable ends
        xa, xb = -w + 2 * w * i / 22, -w + 2 * w * (i + 1) / 22
        tone = rng.uniform(0.88, 1.1)
        m.quad("prop", (xb, 0.3, -d), (xa, 0.3, -d), (xa, top(xa), -d), (xb, top(xb), -d), red * tone)
        m.quad("prop", (xa, 0.3, d), (xb, 0.3, d), (xb, top(xb), d), (xa, top(xa), d), red * tone)
    for i in range(30):  # plank side walls
        za, zb = -d + 2 * d * i / 30, -d + 2 * d * (i + 1) / 30
        tone = rng.uniform(0.88, 1.1)
        m.quad("prop", (w, 0.3, zb), (w, 0.3, za), (w, wall, za), (w, wall, zb), red * tone)
        m.quad("prop", (-w, 0.3, za), (-w, 0.3, zb), (-w, wall, zb), (-w, wall, za), red * tone)
    o = 0.45  # roof sheets with an overhang, seen from both sides
    eave = [(-w - 0.4, wall - 0.6)] + profile[1:4] + [(w + 0.4, wall - 0.6)]
    for (xa, ya), (xb, yb) in zip(eave, eave[1:]):
        for i in range(10):
            za, zb = -d - o + (2 * d + 2 * o) * i / 10, -d - o + (2 * d + 2 * o) * (i + 1) / 10
            c = roof * rng.uniform(0.92, 1.08)
            m.quad("prop", (xa, ya + .12, za), (xa, ya + .12, zb), (xb, yb + .12, zb), (xb, yb + .12, za), c)
            m.quad("prop", (xa, ya, zb), (xa, ya, za), (xb, yb, za), (xb, yb, zb), c * 0.5)
        for z, flip in ((-d - o, False), (d + o, True)):  # white barge boards
            q = [(xb, yb - .18, z), (xa, ya - .18, z), (xa, ya + .12, z), (xb, yb + .12, z)]
            m.quad("prop", *(q[::-1] if flip else q), white)
    z = -d - 0.04  # doors with crossed braces, hay-loft hatch
    m.quad("prop", (1.75, 0.35, z), (-1.75, 0.35, z), (-1.75, 3.2, z), (1.75, 3.2, z), red * 0.72)

    def strip(x0, y0, x1, y1, half=0.09):
        n = np.array((y1 - y0, x0 - x1)) / math.hypot(x1 - x0, y1 - y0) * half
        q = [(x0 - n[0], y0 - n[1], z - .03), (x0 + n[0], y0 + n[1], z - .03), (x1 + n[0], y1 + n[1], z - .03), (x1 - n[0], y1 - n[1], z - .03)]
        if np.cross(np.subtract(q[1], q[0]), np.subtract(q[2], q[0]))[2] > 0:
            q.reverse()
        m.quad("prop", *q, white)
    for s_ in (-1, 1):
        for a in ((0.04, .4, 1.72, 3.15), (0.04, 3.15, 1.72, .4), (0.05, .35, .05, 3.2), (1.72, .35, 1.72, 3.2), (0.0, .42, 1.75, .42), (0.0, 3.15, 1.75, 3.15)):
            strip(s_ * a[0], a[1], s_ * a[2], a[3])
    m.quad("prop", (0.7, 4.2, z), (-0.7, 4.2, z), (-0.7, 5.5, z), (0.7, 5.5, z), red * 0.45)
    for a in ((-.75, 4.2, .75, 4.2), (-.75, 5.5, .75, 5.5), (-.72, 4.2, -.72, 5.5), (.72, 4.2, .72, 5.5)):
        strip(*a)
    for s_ in (-1, 1):  # white corner boards
        for zc in (-d, d):
            coloured_box(m, (s_ * w - 0.1, 0.3, zc - 0.1), (s_ * w + 0.1, wall, zc + 0.1), white)
    k, cx, cz, r, h = 14, 7.4, 2.5, 1.75, 10.5  # silo
    for i in range(k):
        a, b = 2 * math.pi * i / k, 2 * math.pi * (i + 1) / k
        pa, pb = (cx + math.cos(a) * r, cz + math.sin(a) * r), (cx + math.cos(b) * r, cz + math.sin(b) * r)
        for band in range(7):
            y0, y1 = -2.5 if band == 0 else h * band / 7, h * (band + 1) / 7
            m.quad("prop", (pb[0], y0, pb[1]), (pa[0], y0, pa[1]), (pa[0], y1, pa[1]), (pb[0], y1, pb[1]), np.array((0.66, 0.65, 0.62)) * (0.94 if band % 2 else 1.03))
        for r0, y0, r1, y1 in ((r * 1.05, h, r * 0.75, h + 1.0), (r * 0.75, h + 1.0, 0.0, h + 1.6)):
            q = [(cx + math.cos(t) * q_, y, cz + math.sin(t) * q_) for t, q_, y in ((b, r0, y0), (a, r0, y0), (a, r1, y1), (b, r1, y1))]
            m.quad("prop", *q, roof * 1.25)
            if r1 == 0.0:
                m.tri("prop", q[0], q[1], q[2], roof * 1.25)
    m.write("barn", {"prop": ((1, 1, 1), 0, 1.0)}, colours=True)


def build_rear_axle():
    """Live axle tube with a differential, centred between the rear hubs."""
    m = Mesh()
    k = 8
    prof = [(-0.70, .05), (-0.17, .06), (-0.12, .14), (0.12, .14), (0.17, .06), (0.70, .05)]
    for i in range(k):
        a, b = 2 * math.pi * i / k, 2 * math.pi * (i + 1) / k
        for (xa, ra), (xb, rb) in zip(prof, prof[1:]):
            m.quad("steel", (xa, math.sin(b) * ra, math.cos(b) * ra), (xa, math.sin(a) * ra, math.cos(a) * ra),
                   (xb, math.sin(a) * rb, math.cos(a) * rb), (xb, math.sin(b) * rb, math.cos(b) * rb))
    for s_ in (-1, 1):  # leaf-spring packs
        x0, x1 = sorted((s_ * 0.50, s_ * 0.56))
        m.box("steel", (x0, 0.05, -0.55), (x1, 0.11, 0.55))
    m.write("rear_axle", {"steel": ((0.075, 0.068, 0.06), 0.1, 0.9)})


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


def build_boulder(name, seed, shape):
    """Bare rock for trails, about 1 m in radius. Its flat faces are also its collision shape."""
    rng, m = np.random.default_rng(seed), Mesh()
    v, out = icosphere(1)
    cuts = [(d / np.linalg.norm(d), rng.uniform(0.72, 0.92)) for d in rng.normal(0, 1, (7, 3))]  # split along flat planes
    pts = []
    for p in v:
        p = p * rng.uniform(0.94, 1.04)
        for d, reach in cuts:
            over = float(np.dot(p, d)) - reach
            p = p - d * over if over > 0 else p
        pts.append(p * np.array(shape))
    for a, b, c in out:
        n = np.cross(pts[b] - pts[a], pts[c] - pts[a])
        size = np.linalg.norm(n)
        if size < 1e-6:
            continue
        up = n[1] / size
        col = np.array((0.50, 0.45, 0.385)) * (0.70 + 0.30 * up) * rng.uniform(0.90, 1.10)
        m.tri("rock", pts[a], pts[b], pts[c], np.clip(col, 0, 1))
    m.write(name, {"rock": ((1, 1, 1), 0, 1.0)}, colours=True)


def build_fallen_tree():
    """A trunk along +X from its roots at x = 0 to the snapped end at x = 7. Radius 1: the stage scales Y and Z."""
    rng, m = np.random.default_rng(12), Mesh()
    k, bark, wood = 10, np.array((0.30, 0.235, 0.175)), np.array((0.66, 0.52, 0.34))
    stations = np.linspace(0, 7, 12)
    wobble = np.cumsum(rng.normal(0, .05, (len(stations), 2)), 0)
    rings = []
    for i, x in enumerate(stations):
        r = (1.0 + 0.55 * math.exp(-x / .35)) * (1 - 0.012 * x)
        rings.append([np.array((x, wobble[i, 0] + math.sin(2 * math.pi * j / k) * r * rng.uniform(.94, 1.05),
                                wobble[i, 1] + math.cos(2 * math.pi * j / k) * r * rng.uniform(.94, 1.05))) for j in range(k)])
    for j in range(k):  # splinters at the snapped end
        rings[-1][j][0] += rng.uniform(-.25, .30)
    for a, b in zip(rings, rings[1:]):
        for j in range(k):
            n = (j + 1) % k
            m.quad("prop", a[j], a[n], b[n], b[j], np.clip(bark * rng.uniform(.82, 1.15), 0, 1))
    tip = sum(rings[-1]) / k - np.array((.18, 0, 0))
    for j in range(k):
        m.tri("prop", tip, rings[-1][j], rings[-1][(j + 1) % k], wood * rng.uniform(.85, 1.1))
    root = sum(rings[0]) / k
    for j in range(k):
        m.tri("prop", root, rings[0][(j + 1) % k], rings[0][j], bark * .7)
    for j in range(9):  # torn roots
        way = 2 * math.pi * (j + rng.random() * .6) / 9
        reach = rng.uniform(1.8, 3.6)
        start = root + np.array((0.12, math.sin(way) * .9, math.cos(way) * .9))
        m.tris.setdefault("prop", [])
        before = len(m.tris["prop"])
        m.beam("prop", start, root + np.array((-rng.uniform(.05, .3), math.sin(way) * reach, math.cos(way) * reach)), rng.uniform(.05, .09))
        m.tris["prop"][before:] = [(p, n, (np.clip(bark * .85, 0, 1),) * 3) for p, n, _ in m.tris["prop"][before:]]
    m.write("fallen_tree", {"prop": ((1, 1, 1), 0, 1.0)}, colours=True)


def build_trail_sign():
    """Plank board on two posts, facing +Z. The words are a Label3D in TrailSign.tscn."""
    m = Mesh()
    wood, plank = (0.36, 0.27, 0.19), (0.50, 0.37, 0.24)
    for x in (-0.72, 0.72):
        coloured_box(m, (x - 0.06, -0.6, -0.06), (x + 0.06, 1.72, 0.06), wood)
    for i in range(3):
        y = 0.86 + 0.28 * i
        coloured_box(m, (-1.05 - 0.03 * (i % 2), y, 0.06), (1.05 + 0.03 * ((i + 1) % 2), y + 0.265, 0.10), plank, (0.95, 1.06, 0.9)[i])
    m.write("trail_sign", {"prop": ((1, 1, 1), 0, 1.0)}, colours=True)


def build_gate_post():
    """A checkpoint flag: the pole here, the cloth in its own mesh so its colour can change."""
    m, cloth = Mesh(), Mesh()
    coloured_box(m, (-0.035, -0.5, -0.035), (0.035, 2.75, 0.035), (0.30, 0.27, 0.24))
    coloured_box(m, (-0.16, -0.02, -0.16), (0.16, 0.05, 0.16), (0.22, 0.20, 0.18))
    coloured_box(m, (-0.05, 2.75, -0.05), (0.05, 2.83, 0.05), (0.95, 0.65, 0.16))
    top = [(0.04, 2.72), (0.30, 2.70), (0.52, 2.58), (0.62, 2.38)]  # curved like a sail
    low = [(0.04, 1.02), (0.30, 1.00), (0.52, 1.02), (0.62, 1.10)]
    for z, flip in ((0.012, False), (-0.012, True)):
        for i in range(3):
            q = [(*low[i], z), (*low[i + 1], z), (*top[i + 1], z), (*top[i], z)]
            cloth.quad("cloth", *(reversed(q) if flip else q))
    m.write("gate_post", {"prop": ((1, 1, 1), 0, 1.0)}, colours=True)
    cloth.write("gate_flag", {"cloth": ((1, 1, 1), 0, 0.9)})


def build_arch_leg():
    """Lattice tower, 5.2 m high, for the start and finish arches."""
    m = Mesh()
    steel, foot = np.array((0.34, 0.33, 0.32)), (0.86, 0.56, 0.12)
    r, high = 0.21, 5.2

    def bar(a, b, half, tone):
        before = len(m.tris.get("prop", []))
        m.beam("prop", a, b, half)
        m.tris["prop"][before:] = [(p, n, (np.clip(steel * tone, 0, 1),) * 3) for p, n, _ in m.tris["prop"][before:]]
    corners = [(-r, -r), (r, -r), (r, r), (-r, r)]
    for x, z in corners:
        bar((x, -0.4, z), (x, high, z), 0.028, 1.0)
    bays = 7
    for i in range(bays):
        a, b = 0.25 + (high - 0.3) * i / bays, 0.25 + (high - 0.3) * (i + 1) / bays
        for k in range(4):
            (x0, z0), (x1, z1) = corners[k], corners[(k + 1) % 4]
            bar((x0, a, z0), (x1, a, z1), 0.014, 0.85)
            bar((x0, a, z0) if i % 2 else (x1, a, z1), (x1, b, z1) if i % 2 else (x0, b, z0), 0.012, 0.75)
    coloured_box(m, (-0.42, -0.35, -0.42), (0.42, 0.22, 0.42), foot)
    m.write("arch_leg", {"prop": ((1, 1, 1), 0, 1.0)}, colours=True)


def build_barrier():
    """Striped board on two trestles, 2.2 m wide."""
    m = Mesh()
    wood, red, white = (0.42, 0.33, 0.24), (0.74, 0.12, 0.08), (0.86, 0.83, 0.77)
    for x in (-0.85, 0.85):
        for z in (-0.30, 0.30):
            before = len(m.tris.get("prop", []))
            m.beam("prop", (x, -0.15, z), (x, 1.12, 0.0), 0.035)
            m.tris["prop"][before:] = [(p, n, (np.array(wood),) * 3) for p, n, _ in m.tris["prop"][before:]]
    for y in (0.42, 0.80):
        coloured_box(m, (-1.10, y, -0.030), (1.10, y + 0.24, 0.030), white)
        for z, flip in ((0.033, False), (-0.033, True)):
            for i in range(5):
                x = -1.02 + i * 0.42
                q = [(x, y, z), (x + 0.20, y, z), (x + 0.34, y + 0.24, z), (x + 0.14, y + 0.24, z)]
                m.quad("prop", *(reversed(q) if flip else q), np.array(red))
    m.write("barrier", {"prop": ((1, 1, 1), 0, 1.0)}, colours=True)


SUN = (-0.568, 0.469, 0.676)  # towards the sun; keep in step with the Sun node in RallyStage01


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
                lit = float(np.dot(nrm / np.linalg.norm(nrm), SUN))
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


def relief_map(rgb, strength):
    """Normal map from brightness. X and Y point along the image's own columns and rows,
    which terrain.gdshader lays on world X and Z."""
    h = rgb @ np.array([0.299, 0.587, 0.114])
    dx, dy = np.roll(h, -1, 1) - np.roll(h, 1, 1), np.roll(h, -1, 0) - np.roll(h, 1, 0)
    n = np.stack([-dx * strength, -dy * strength, np.ones_like(h)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True) * 0.5 + 0.5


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
    # 1024 px over the 4.8 m a tile covers is one texel per screen pixel at 1080p. Sizes of
    # stones and blades scale with `k`, so changing `s` changes sharpness, not proportions.
    rng, s = np.random.default_rng(5), 1024
    k = s / 512
    # dirt: warm packed earth with loose stones
    n = 0.55 * tile_noise(rng, s, 1.3) + 0.45 * tile_noise(rng, s, 0.75)
    dirt = ramp(n, [(0, (0.38, 0.25, 0.155)), (0.5, (0.56, 0.395, 0.255)), (1, (0.71, 0.54, 0.37))])
    stamp(dirt, rng, 1100, 0.7 * k, 3.0 * k, lambda g: np.array((0.60, 0.47, 0.35)) * g.uniform(0.7, 1.25))
    stamp(dirt, rng, 70, 3.2 * k, 6.5 * k, lambda g: np.array((0.58, 0.48, 0.38)) * g.uniform(0.8, 1.15))
    save("dirt", dirt)
    save("dirt_normal", relief_map(dirt, 3.2 * k))
    # grass: short directional strokes over a patchy base
    n = tile_noise(rng, s, 1.2)
    grass = ramp(n, [(0, (0.25, 0.29, 0.13)), (0.5, (0.36, 0.385, 0.18)), (1, (0.50, 0.475, 0.25))])
    for _ in range(26000):
        x, y = rng.uniform(0, s, 2)
        ln, dx = int(rng.integers(5, 14) * k), rng.uniform(-0.45, 0.45)
        t = np.arange(ln)
        c = ramp(np.array([rng.random()]), [(0, (0.22, 0.27, 0.11)), (0.6, (0.42, 0.45, 0.20)), (1, (0.64, 0.58, 0.32))])[0]
        a = np.linspace(0.25, 0.85, ln)[:, None]
        for wide in range(int(k)):
            keep = t < ln * (1 - 0.45 * wide)  # blades taper towards the tip
            yy, xx = (y - t[keep]).astype(int) % s, (x + wide + t[keep] * dx).astype(int) % s
            grass[yy, xx] = grass[yy, xx] * (1 - a[keep]) + c * a[keep]
    save("grass", grass)
    save("grass_normal", relief_map(grass, 1.6 * k))
    # dust puff: soft ball broken up by noise
    q = 128
    yy, xx = np.mgrid[0:q, 0:q] / (q - 1) * 2 - 1
    puff = np.clip(1 - np.hypot(xx, yy), 0, 1) ** 0.9 * (0.35 + 0.9 * tile_noise(np.random.default_rng(3), q, 1.5, 2))
    puff = np.clip(puff * 1.6 * np.clip((1 - np.hypot(xx, yy)) * 5, 0, 1), 0, 1)
    img = np.concatenate([np.ones((q, q, 3)), puff[..., None]], -1)
    Image.fromarray((img * 255).astype(np.uint8), "RGBA").save(TEXTURES / "dust_puff.png")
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
    # patterns for the trail's grounds, one per channel: red mud, green sand, blue rock, alpha asphalt
    rng = np.random.default_rng(21)
    mud = 0.62 * tile_noise(rng, s, 1.7, 3) + 0.38 * tile_noise(rng, s, 1.0, 12)
    yy, xx = np.mgrid[0:s, 0:s] / s
    sway = tile_noise(rng, s, 2.2, 1) * 1.6 + tile_noise(rng, s, 1.5, 6) * 0.35
    sand = 0.5 + 0.30 * np.sin(2 * math.pi * (26 * yy + 3 * xx + sway)) * (0.35 + 0.65 * tile_noise(rng, s, 1.8, 2)) + 0.26 * (tile_noise(rng, s, 0.35) - 0.5)
    seeds = rng.uniform(0, 1, (46, 2))  # cracks: borders between the nearest two of these points
    warp = np.stack([yy + 0.05 * (tile_noise(rng, s, 1.6, 3) - .5), xx + 0.05 * (tile_noise(rng, s, 1.6, 3) - .5)], -1)
    first, second = np.full((s, s), 9.0), np.full((s, s), 9.0)
    for q in seeds:
        away = np.abs(warp - q)
        d = np.hypot(*np.moveaxis(np.minimum(away, 1 - away), -1, 0))
        second = np.where(d < first, first, np.minimum(second, d))
        first = np.minimum(first, d)
    crack = np.clip((second - first) / 0.013, 0, 1)
    rock = (0.45 + 0.55 * tile_noise(rng, s, 1.25, 2)) * (0.35 + 0.65 * crack)
    tar = 0.56 + 0.34 * (tile_noise(rng, s, 0.15) - 0.5) + 0.30 * (tile_noise(rng, s, 1.7, 2) - 0.5)
    split = np.abs(tile_noise(rng, s, 1.75, 2) - 0.5)
    tar = tar * (0.30 + 0.70 * np.clip(split / 0.010, 0, 1))
    img = np.clip(np.stack([mud, sand, rock, np.maximum(tar, 0.05)], -1), 0, 1)
    Image.fromarray((img * 255).astype(np.uint8), "RGBA").save(TEXTURES / "ground_patterns.png")
    print("ground_patterns", img.shape)
    waves = 0.6 * tile_noise(rng, 512, 2.0, 5) + 0.4 * tile_noise(rng, 512, 1.6, 12)
    save("water_normal", relief_map(np.repeat(waves[..., None], 3, -1), 5.0))


def build_mud_spatter():
    """Mud that has been thrown at the title: a film that climbs up from below, drops and splashes. 0 = clean."""
    from scipy.ndimage import gaussian_filter
    rng = np.random.default_rng(77)
    width, height = 1024, 256
    mud = np.zeros((height, width))
    down = np.linspace(0, 1, height)[:, None]

    def drops(count, smallest, largest, rarity, depth):
        for _ in range(count):
            radius = smallest + (largest - smallest) * rng.random() ** rarity
            x, y = int(rng.random() * width), int((1 - rng.random() ** depth) * height)
            reach = int(radius * 2.2) + 2
            yy, xx = np.mgrid[-reach:reach + 1, -reach:reach + 1]
            stretch, turn = rng.uniform(1.0, 1.7), rng.uniform(0.9, 2.2)  # Drops that fly are longer than wide.
            along, across = xx * math.cos(turn) + yy * math.sin(turn), -xx * math.sin(turn) + yy * math.cos(turn)
            angle = np.arctan2(across, along)
            edge = 1 + sum(0.09 * np.sin(k * angle + rng.uniform(0, 6)) for k in (2, 5, 9, 13))
            drop = np.clip((radius * edge - np.hypot(along / stretch, across * stretch ** 0.4)) / 1.1 + 0.5, 0, 1)
            ys, xs = np.arange(-reach, reach + 1) + y, (np.arange(-reach, reach + 1) + x) % width
            inside = (ys >= 0) & (ys < height)
            mud[np.ix_(ys[inside], xs)] = np.maximum(mud[np.ix_(ys[inside], xs)], drop[inside])

    drops(2200, 0.5, 2.0, 3, 1.9)
    drops(130, 1.5, 7.0, 3, 2.6)
    clouds, grain = (gaussian_filter(rng.normal(size=(height, width)), blur, mode="wrap") for blur in ((9, 20), (1.1, 1.1)))
    film = np.clip((clouds / clouds.std() * 0.5 + grain / grain.std() * 0.5 + (down - 0.70) * 4.2) * 0.55, 0, 1)
    Image.fromarray((np.maximum(mud * 0.95, film * 0.8) * 255).astype(np.uint8)).save(TEXTURES / "mud_spatter.png")


if __name__ == "__main__":
    build_truck()
    build_truck_boxy()
    build_truck_rancher()
    build_wheel()
    build_wheel_rancher()
    build_pine("pine_a", 1, 9.5, 5, 2.3)
    build_pine("pine_b", 2, 7.0, 4, 2.0)
    build_pine_far()
    build_broadleaf()
    build_bush()
    build_grass("grass_tuft", 31, 7, 0.38, 0.38, (0.13, 0.17, 0.055), (0.36, 0.38, 0.14))
    build_grass("tall_grass", 32, 9, 0.85, 0.42, (0.20, 0.18, 0.07), (0.60, 0.47, 0.21))
    build_grass("wildflowers", 33, 8, 0.42, 0.45, (0.13, 0.18, 0.055), (0.26, 0.32, 0.10), (0.92, 0.88, 0.78))
    build_fence()
    build_hay_bale()
    build_barn()
    build_rear_axle()
    build_rock("rock", 3)
    build_corner_sign()
    build_boulder("boulder_a", 41, (1.0, 0.62, 0.86))
    build_boulder("boulder_b", 42, (0.92, 0.80, 1.0))
    build_boulder("boulder_c", 43, (1.1, 0.50, 0.9))
    build_fallen_tree()
    build_trail_sign()
    build_gate_post()
    build_arch_leg()
    build_barrier()
    build_mountains()
    build_textures()
    build_mud_spatter()
