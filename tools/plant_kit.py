"""What generate_plants.py builds its plants with: shapes made of triangles, a camera that takes pictures of them, and sheets of
such pictures.

A leaf that is modelled leaf by leaf would cost thousands of triangles, so twigs are modelled in full, photographed from the front
with their colour, their opacity and the way their surface faces, and the tree then carries flat cards with these pictures on them.
Seen from afar a whole tree is one card, photographed the same way.
"""
import math
from pathlib import Path

import cv2
import numpy as np
from numba import njit
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
MODELS = ROOT / "assets" / "models"
SHEETS = ROOT / "assets" / "textures" / "plants"
UP = np.array((0.0, 1.0, 0.0))


def unit(v):
    v = np.asarray(v, float)
    return v / max(np.linalg.norm(v), 1e-9)


def turned(v, axis, angle):
    """`v`, turned round `axis`."""
    axis = unit(axis)
    return v * math.cos(angle) + np.cross(axis, v) * math.sin(angle) + axis * np.dot(axis, v) * (1 - math.cos(angle))


def aside(v):
    """Any direction square to `v`."""
    return unit(np.cross(v, (0, 0, 1) if abs(v[1]) > 0.9 else UP))


class Shape:
    """Triangles, with a place, a normal, a spot on the picture and a colour for each corner."""

    def __init__(self):
        self.v, self.n, self.t, self.c, self.f = [], [], [], [], []
        self.count = 0

    def add(self, v, n, t, c, f):
        v = np.asarray(v, float)
        k = len(v)
        self.v.append(v)
        self.n.append(np.broadcast_to(np.asarray(n, float), (k, 3)).copy())
        self.t.append(np.broadcast_to(np.asarray(t, float), (k, 2)).copy())
        self.c.append(np.broadcast_to(np.asarray(c, float), (k, 3)).copy())
        self.f.append(np.asarray(f, int) + self.count)
        self.count += k

    def arrays(self):
        return tuple(np.concatenate(q) for q in (self.v, self.n, self.t, self.c, self.f))

    def place(self, move=(0, 0, 0), scale=1.0, turn=None):
        for i in range(len(self.v)):
            if turn is not None:
                self.v[i], self.n[i] = self.v[i] @ np.asarray(turn).T, self.n[i] @ np.asarray(turn).T
            self.v[i] = self.v[i] * scale + np.asarray(move)
        return self

    def join(self, other):
        for v, n, t, c in zip(other.v, other.n, other.t, other.c):
            self.v.append(v); self.n.append(n); self.t.append(t); self.c.append(c)
        self.f += [f + self.count for f in other.f]
        self.count += other.count
        return self

    # ------------------------------------------------------------- parts
    def tube(self, path, radii, sides=6, colour=(1, 1, 1), area=(0, 0, 1, 1), along=1.0, cap=False, ridges=None):
        """A branch along `path`. `area` = where its bark is on the sheet (left, top, right, bottom); it repeats `along` times a metre."""
        path, radii = np.asarray(path, float), np.asarray(radii, float)
        m = len(path)
        way = np.gradient(path, axis=0)
        way /= np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-9)
        side = aside(way[0])
        v, n, t = [], [], []
        run = np.concatenate(([0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))))
        for i in range(m):
            side = unit(side - way[i] * np.dot(side, way[i]))
            other = np.cross(way[i], side)
            for k in range(sides + 1):
                a = 2 * math.pi * k / sides
                out = side * math.cos(a) + other * math.sin(a)
                r = radii[i] * (ridges(a, run[i]) if ridges else 1.0)
                v.append(path[i] + out * r)
                n.append(out)
                t.append((area[0] + (area[2] - area[0]) * k / sides, area[1] + run[i] * along))
        f = []
        for i in range(m - 1):
            for k in range(sides):
                a, b = i * (sides + 1) + k, (i + 1) * (sides + 1) + k
                f += [(a, b, a + 1), (a + 1, b, b + 1)]
        if cap:
            base = (m - 1) * (sides + 1)
            v.append(path[-1] + way[-1] * radii[-1] * .3)
            n.append(way[-1])
            t.append(((area[0] + area[2]) / 2, area[1] + run[-1] * along))
            f += [(base + k, len(v) - 1, base + k + 1) for k in range(sides)]
        colour = np.asarray(colour, float)
        if colour.ndim == 2:  # One colour per ring.
            colour = np.repeat(colour, sides + 1, axis=0)
            if cap:
                colour = np.vstack((colour, colour[-1:]))
        self.add(v, n, t, colour, f)

    def leaf(self, root, way, face, length, width, colour, tip=None, bend=0.0, fold=0.25, outline=None, steps=4, twist=0.0):
        """One blade: folded along its middle, bent down along its length."""
        way, face = unit(way), unit(face)
        side = unit(np.cross(way, face))
        face = np.cross(side, way)
        outline = outline or (lambda s: math.sin(math.pi * min(s ** 0.75, 1)) ** 0.8)
        tip = colour if tip is None else tip
        v, n, c = [], [], []
        here = np.asarray(root, float).copy()
        for i in range(steps + 1):
            s = i / steps
            w = max(outline(s), 0.0) * width / 2
            tone = np.asarray(colour) * (1 - s) + np.asarray(tip) * s
            lift = face * w * fold
            v += [here - side * w + lift, here, here + side * w + lift]
            n += [unit(face + side * fold * 1.6), face, unit(face - side * fold * 1.6)]
            c += [tone, tone * 1.12, tone * 0.96]
            here = here + way * length / steps
            way = unit(way - face * bend / steps)
            face = np.cross(side, way)
            if twist:
                side = turned(side, way, twist / steps)
                face = np.cross(side, way)
        f = []
        for i in range(steps):
            a = i * 3
            f += [(a, a + 3, a + 1), (a + 1, a + 3, a + 4), (a + 1, a + 4, a + 2), (a + 2, a + 4, a + 5)]
        self.add(v, n, (0, 0), c, f)

    def card(self, root, way, face, height, width, area, colour=(1, 1, 1), steps=1, bend=0.0, normal=None, hold=0.5, cup=0.0):
        """A flat piece with a picture on it, which grows from `root` towards `way`. `normal(place)` replaces the way it faces;
        `hold` is where across its width the root is."""
        way, face = unit(way), unit(face)
        side = unit(np.cross(way, face))
        face = np.cross(side, way)
        here = np.asarray(root, float).copy()
        v, n, t = [], [], []
        across = (0.0, 1.0) if not cup else (0.0, 0.5, 1.0)
        for i in range(steps + 1):
            s = i / steps
            for k in across:
                p = here + side * (k - hold) * width + face * cup * width * (abs(k - 0.5) * 2) ** 2
                v.append(p)
                n.append(face)
                t.append((area[0] + (area[2] - area[0]) * k, area[3] + (area[1] - area[3]) * s))
            here = here + way * height / steps
            if bend:
                way = unit(way - face * bend / steps)
                face = np.cross(side, way)
        if normal is not None:
            n = [normal(p, q) for p, q in zip(np.array(v), n)]
        if callable(colour):
            colour = [colour(p) for p in np.array(v)]
        w = len(across)
        f = []
        for i in range(steps):
            for k in range(w - 1):
                a = i * w + k
                f += [(a, a + w, a + 1), (a + 1, a + w, a + w + 1)]
        self.add(v, n, t, colour, f)

    def write(self, name, note=""):
        v, n, t, c, f = self.arrays()
        n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        c = np.clip(c, 0, 1)
        lines = ["# American Dirt Rally, made by tools/generate_plants.py " + note]
        lines += ["v %.3f %.3f %.3f %.3f %.3f %.3f" % (*a, *b) for a, b in zip(v, c)]
        lines += ["vt %.4f %.4f" % (a[0], 1 - a[1]) for a in t]
        lines += ["vn %.2f %.2f %.2f" % tuple(a) for a in n]
        lines += ["f %d/%d/%d %d/%d/%d %d/%d/%d" % tuple(np.repeat(a + 1, 3)) for a in f[:, [0, 2, 1]] if True]
        (MODELS / f"{name}.obj").write_text("\n".join(lines) + "\n")
        for old in (MODELS / f"{name}.mtl",):
            if old.exists():
                old.unlink()
        settings = MODELS / f"{name}.obj.import"
        if settings.exists():
            settings.write_text(settings.read_text().replace("generate_lods=true", "generate_lods=false"))
        print(f"  {name}: {len(f)} triangles, {v.min(0).round(2)} to {v.max(0).round(2)}")


# ------------------------------------------------------------------ the camera
@njit(cache=True)
def _draw(v, n, t, c, f, w, h, sheet, sheet_n, depth, out_c, out_n, out_l):
    for q in range(len(f)):
        a, b, d = f[q]
        x0, y0, x1, y1, x2, y2 = v[a, 0], v[a, 1], v[b, 0], v[b, 1], v[d, 0], v[d, 1]
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(area) < 1e-9:
            continue
        flip = 1.0
        for y in range(max(int(np.floor(min(y0, y1, y2))), 0), min(int(np.ceil(max(y0, y1, y2))) + 1, h)):
            for x in range(max(int(np.floor(min(x0, x1, x2))), 0), min(int(np.ceil(max(x0, x1, x2))) + 1, w)):
                px, py = x + .5, y + .5
                i = ((x1 - px) * (y2 - py) - (x2 - px) * (y1 - py)) / area
                j = ((x2 - px) * (y0 - py) - (x0 - px) * (y2 - py)) / area
                k = 1 - i - j
                if i < -1e-4 or j < -1e-4 or k < -1e-4:
                    continue
                z = v[a, 2] * i + v[b, 2] * j + v[d, 2] * k
                if z <= depth[y, x]:
                    continue
                leaf = 1.0
                r0, r1, r2 = 1.0, 1.0, 1.0
                bx, by = 0.0, 0.0
                if sheet.shape[0] > 1:
                    u = t[a, 0] * i + t[b, 0] * j + t[d, 0] * k
                    s = t[a, 1] * i + t[b, 1] * j + t[d, 1] * k
                    sx, sy = int(u * sheet.shape[1]) % sheet.shape[1], int(s * sheet.shape[0]) % sheet.shape[0]
                    if sheet[sy, sx, 3] < .5:
                        continue
                    r0, r1, r2 = sheet[sy, sx, 0], sheet[sy, sx, 1], sheet[sy, sx, 2]
                    leaf = sheet_n[sy, sx, 2]
                depth[y, x] = z
                nx = n[a, 0] * i + n[b, 0] * j + n[d, 0] * k
                ny = n[a, 1] * i + n[b, 1] * j + n[d, 1] * k
                nz = n[a, 2] * i + n[b, 2] * j + n[d, 2] * k
                flip = 1.0 if (nz >= 0 or sheet.shape[0] > 1) else -1.0
                out_n[y, x, 0], out_n[y, x, 1], out_n[y, x, 2] = nx * flip, ny * flip, max(nz * flip, 0.05)
                out_c[y, x, 0] = (c[a, 0] * i + c[b, 0] * j + c[d, 0] * k) * r0
                out_c[y, x, 1] = (c[a, 1] * i + c[b, 1] * j + c[d, 1] * k) * r1
                out_c[y, x, 2] = (c[a, 2] * i + c[b, 2] * j + c[d, 2] * k) * r2
                out_l[y, x] = leaf


def photograph(shape, box, size, sheet=None, turn=None, leafy=1.0, shade=0.55, reach=0.10, finer=3):
    """Takes a picture from the front (+Z). `box` = left, bottom, right, top in metres. Returns colour, opacity, normal, leafiness."""
    v, n, t, c, f = shape.arrays()
    if turn is not None:
        v, n = v @ np.asarray(turn).T, n @ np.asarray(turn).T
    w, h = size[0] * finer, size[1] * finer
    sx, sy = w / (box[2] - box[0]), h / (box[3] - box[1])
    p = np.stack(((v[:, 0] - box[0]) * sx, (box[3] - v[:, 1]) * sy, v[:, 2]), -1)
    depth = np.full((h, w), -1e9)
    colour, normal, leaf = np.zeros((h, w, 3)), np.zeros((h, w, 3)), np.zeros((h, w))
    none = np.zeros((1, 1, 4))
    _draw(p, n, t, c, f, w, h, sheet.colour if sheet else none, sheet.normal if sheet else none, depth, colour, normal, leaf)
    seen = depth > -1e8
    if shade and seen.any():  # What lies behind other leaves gets less light.
        z = np.where(seen, depth, depth[seen].min())
        s = max(reach * sx, 1.0)
        near = cv2.GaussianBlur(z * seen, (0, 0), s) / np.maximum(cv2.GaussianBlur(seen.astype(float), (0, 0), s), 1e-3)
        dark = np.clip((near - z) / reach + .25, 0, 1.6)
        colour *= np.exp(-dark * shade)[..., None]
    if not sheet:
        leaf = seen * leafy
    small = lambda y: cv2.resize(np.asarray(y, dtype=np.float64), tuple(size), interpolation=cv2.INTER_AREA)
    a = small(seen.astype(float))
    k = np.maximum(a, 1e-6)
    colour, normal, leaf = small(colour * seen[..., None]) / k[..., None], small(normal * seen[..., None]), small(leaf * seen) / k
    normal /= np.maximum(np.linalg.norm(normal, axis=-1, keepdims=True), 1e-6)
    return colour, a, normal, leaf


class Sheet:
    """A picture that holds all parts of one kind of plant: bark on the left, which repeats from top to bottom, and cards."""

    def __init__(self, name, size=(2048, 2048), bark=0.125):
        self.name, self.w, self.h, self.bark_share = name, size[0], size[1], bark
        self.colour = np.zeros((self.h, self.w, 4))  # Linear, plus opacity.
        self.normal = np.zeros((self.h, self.w, 4))  # x, y, leafiness, -
        self.normal[..., 3] = 1
        self.bark = (0.004, 0, bark - 0.004, 1)

    def area(self, x, y, w, h, rim=0.0):
        return (x / self.w + rim, y / self.h + rim, (x + w) / self.w - rim, (y + h) / self.h - rim)

    def put(self, x, y, picture):
        colour, a, normal, leaf = picture
        h, w = a.shape
        spot = np.s_[y:y + h, x:x + w]
        self.colour[spot] = np.dstack((colour, a))
        self.normal[spot] = np.dstack((normal[..., 0], normal[..., 1], leaf, np.ones_like(a)))
        return self.area(x, y, w, h)

    def put_bark(self, colour, height, relief=1.0, metres=1.0):
        """Fills the strip on the left. `height` in metres, over `metres` from top to bottom."""
        w = int(self.w * self.bark_share)
        size = metres / self.h
        gx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2 * size) * relief
        gy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / (2 * size) * relief
        k = 1 / np.sqrt(1 + gx * gx + gy * gy)
        dark = np.exp(-np.clip((cv2.GaussianBlur(np.pad(height, 24, mode="wrap"), (0, 0), 9)[24:-24, 24:-24] - height) / (9 * size), 0, 2) * .9)
        self.colour[:, :w] = np.dstack((colour * dark[..., None], np.ones_like(height)))
        self.normal[:, :w] = np.dstack((-gx * k, gy * k, np.zeros_like(height), np.ones_like(height)))

    def save(self):
        SHEETS.mkdir(parents=True, exist_ok=True)
        colour, a = self.colour[..., :3].copy(), self.colour[..., 3]
        # Colour runs on under the clear parts, or their rims would look dark from afar.
        known = (a > 0.35).astype(np.float64)
        fill, weight = colour * known[..., None], known.copy()
        for s in (2, 6, 18, 60):
            b, k = cv2.GaussianBlur(fill, (0, 0), s), cv2.GaussianBlur(weight, (0, 0), s)
            new = (weight < 0.01) & (k > 0.002)
            fill[new], weight[new] = b[new] / k[new][..., None], 1
        colour = np.where(known[..., None] > 0, colour, fill)
        srgb = np.where(colour <= 0.0031308, colour * 12.92, 1.055 * np.maximum(colour, 1e-9) ** (1 / 2.4) - 0.055)
        byte = lambda y: (np.clip(y, 0, 1) * 255 + .5).astype(np.uint8)
        Image.fromarray(byte(np.dstack((srgb, a))), "RGBA").save(SHEETS / f"{self.name}.webp", quality=90, alpha_quality=88, method=6, exact=True)
        n = np.where(self.colour[..., 3:] > 0.02, self.normal, (0, 0, 1, 1))
        Image.fromarray(byte(np.dstack((n[..., 2], n[..., 1] * .5 + .5, n[..., 1] * .5 + .5, n[..., 0] * .5 + .5))), "RGBA").save(SHEETS / f"{self.name}_detail.webp", quality=88, alpha_quality=80, method=6, exact=True)
        for part, is_colour in ((f"{self.name}.webp", True), (f"{self.name}_detail.webp", False)):
            settings = SHEETS / f"{part}.import"
            if not settings.exists():
                settings.write_text(f"""[remap]

importer="texture"
type="CompressedTexture2D"

[deps]

source_file="res://assets/textures/plants/{part}"

[params]

compress/mode=2
compress/high_quality=false
mipmaps/generate=true
process/fix_alpha_border=false
detect_3d/compress_to=0
""")
        print(f"{self.name}: {self.w} x {self.h}")


def bark_noise(rng, w, h, power=1.4, stretch=(1.0, 1.0), low=1.0):
    fy, fx = np.fft.fftfreq(h, 1 / h)[:, None], np.fft.rfftfreq(w, 1 / w)[None]
    f = np.hypot(fx * stretch[0], fy * stretch[1])
    f[0, 0] = 1
    y = np.fft.irfft2(np.fft.rfft2(rng.normal(size=(h, w))) * f ** -power * (f >= low), s=(h, w))
    return y / y.std()


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def distant(sheet, name, shape, spot, size, views=2):
    """The far version of a plant: one card, which the shader turns towards the camera. Its pictures go to `spot` on the sheet,
    next to each other."""
    v = shape.arrays()[0]
    reach = max(abs(v[:, 0]).max(), abs(v[:, 2]).max()) * 1.02
    low, high = v[:, 1].min(), v[:, 1].max() * 1.01
    areas = []
    for k in range(views):
        a = k * math.pi / 2
        turn = np.array(((math.cos(a), 0, math.sin(a)), (0, 1, 0), (-math.sin(a), 0, math.cos(a))))
        picture = photograph(shape, (-reach, low, reach, high), size, sheet=sheet, turn=turn, shade=.62, reach=reach * .22, finer=2)
        # Thin parts would vanish when the picture shrinks: they are drawn a little stronger.
        colour, a_, normal, leaf = picture
        a_ = np.clip(cv2.GaussianBlur(a_, (0, 0), .6) * 1.35, 0, 1)
        areas.append((spot[0] + k * size[0], spot[1], (colour, a_, normal, leaf)))
    far = Shape()
    placed = [sheet.put(*q) for q in areas]
    # The card is as wide as all views together count; the shader picks one of them by the place of the plant.
    a = placed[0]
    far.add([(-reach, low, 0), (reach, low, 0), (reach, high, 0), (-reach, high, 0)], (0, 0, 1), [(a[0], a[3]), (a[2], a[3]), (a[2], a[1]), (a[0], a[1])], (1, 1, 1), [(0, 2, 1), (0, 3, 2)])
    far.write(name, "(far)")
    return far
