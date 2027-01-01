#!/usr/bin/env python3
"""Turns the coarse props in tools/coarse_props into the ones the game shows, in assets/models.

    python3 tools/refine_props.py [name ...]      (needs numpy and Blender's Python module: pip install bpy)

The coarse ones are plain boxes and tubes with a colour for each face; the generate_..._assets.py scripts made them. Here every
edge gets a small bevel that catches the light, the faces learn what they are made of and which way the grain runs, and the
places that see little of the sky get darker. The outlines stay what they were, and so do the collision shapes in the scenes.

What a face is made of goes into its place on the picture: u = metres along the grain + 64 for each kind. See prop.gdshader.
"""
import math
import sys
from pathlib import Path

import bpy  # First: it brings the next ones along.
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parent.parent
COARSE, MODELS = ROOT / "tools" / "coarse_props", ROOT / "assets" / "models"

PAINT, WOOD, BOARDS, PAINTED_BOARDS, PAINTED_WOOD, STEEL, RUST, SHEET, CONCRETE, CLOTH, STRAW, BARK, RUBBER, GLASS, DARK, PLAIN = range(16)
# Metres of the picture, along and across the grain.
SIZE = {PAINT: 1.5, WOOD: 1.5, BOARDS: 2.0, PAINTED_BOARDS: 2.0, PAINTED_WOOD: 1.5, STEEL: 1.5, RUST: 1.5, SHEET: 1.824, CONCRETE: 2.5, CLOTH: 1.2, STRAW: 1.2, BARK: 1.2}


def like(*rgb, by=.06):
    """Colours of the same hue, however bright."""
    q = np.array(rgb) / max(rgb)
    return lambda c: np.abs(c / max(c.max(), 1e-6) - q).max() < by * 1.6


def bright(low, high):
    return lambda c: low <= c.max() <= high


def usual(c):
    """What something is made of, judging by its colour."""
    r, g_, b = c
    high, low = c.max(), c.min()
    grey = (high - low) / max(high, 1e-6)
    if high < .22 and grey < .4:
        return RUBBER
    if r > g_ * 1.5 and g_ > b * 1.2 and high < .62:
        return RUST
    if grey < .10:
        return STEEL
    if r > g_ > b and high < .66:
        return WOOD
    return PAINT


def exactly(*colours):
    """For props whose colours were chosen to say what they are made of."""
    return lambda c: min(np.abs(c - np.array(q)).max() for q in colours) < .012


# What tools/generate_workshop.py means by its colours. The rest is paint.
WORKSHOP = [(exactly((.375, .290, .205), (.520, .405, .270)), WOOD), (exactly((.560, .565, .560)), SHEET), (exactly((.330, .335, .345), (.620, .625, .630)), STEEL),
            (exactly((.420, .235, .140)), RUST), (exactly((.060, .060, .065)), RUBBER), (exactly((.560, .440, .310)), PLAIN), (lambda c: True, PAINT)]

# For each prop: (which colours, what it is made of), the first that fits counts. Then `usual` decides.
RULES = {
    "barn": [(like(.5, .15, .1, by=.12), PAINTED_BOARDS), (lambda c: c.max() > .8, PAINTED_WOOD), (lambda c: .3 < c.max() <= .8 and like(.68, .67, .639)(c), CONCRETE), (lambda c: like(.45, .43, .4, by=.02)(c) and c.max() > .4, CONCRETE), (lambda c: True, SHEET)],
    "cabin": [(like(.5, .25, .15, by=.1), SHEET), (bright(0, .13), DARK), (like(.33, .3, .27, by=.04), CONCRETE)],
    "mine_mill": [(bright(0, .08), DARK), (like(.5, .25, .15, by=.1), SHEET), (like(.33, .29, .25, by=.03), WOOD), (lambda c: True, BOARDS)],
    "mine_headframe": [],
    "grain_elevator": [(like(.16, .19, .22, by=.08), GLASS), (lambda c: like(.77, .75, .70, by=.05)(c) and c.max() > .5, CONCRETE), (lambda c: c.max() < .2, DARK), (lambda c: True, STEEL)],
    "stilt_camp": [(bright(0, .14), GLASS), (like(.36, .4, .32, by=.06), PAINTED_BOARDS), (lambda c: like(.8, .8, .74, by=.05)(c) and c.max() > .7, PAINTED_WOOD), (like(.5, .33, .28, by=.12), SHEET), (lambda c: c.max() > .52 and like(.6, .6, .6, by=.05)(c), SHEET)],
    "water_tank": [(like(.5, .33, .22), RUST)],
    "trailer": [(bright(0, .12), RUBBER), (like(.16, .19, .22, by=.09), GLASS), (like(.62, .4, .26, by=.1), RUST)],
    "sheep_wagon": [(like(.55, .22, .13, by=.1), PAINTED_WOOD), (lambda c: c.max() > .6 and like(.75, .72, .64, by=.06)(c), CLOTH), (like(.26, .36, .26, by=.12), PAINTED_BOARDS)],
    "swamp_buggy": [(like(.62, .36, .13, by=.1), PAINT), (lambda c: c.max() > .55, PAINT)],
    "skidder_boiler": [(lambda c: c[1] > c[0], PLAIN)],
    "cotton_module": [(lambda c: True, CLOTH)],
    "center_pivot": [(lambda c: c.max() > .4, STEEL)],
    "pumpjack": [(lambda c: c.max() > .5, CONCRETE)],
    "pumpjack_beam": [(like(.7, .5, .12, by=.1), PAINT)],
    "pumpjack_crank": [(like(.7, .5, .12, by=.1), PAINT)],
    "windpump": [(like(.6, .24, .15, by=.12), PAINT)],
    "radio_mast": [(like(.49, .465, .418, by=.03), CONCRETE)],
    "pipe_gate": [(like(.416, .392, .352, by=.03), WOOD), (lambda c: like(.37, .378, .378, by=.03)(c), RUST)],
    "power_pole": [(like(.17, .17, .18, by=.05), PLAIN)],
    "arch_leg": [(like(.29, .28, .27, by=.04), PAINT), (lambda c: True, CONCRETE)],
    "gate_post": [(lambda c: c.max() > .8, PAINTED_WOOD), (lambda c: True, WOOD)],
    "barrier": [(lambda c: c.max() > .6, PAINTED_WOOD), (lambda c: True, WOOD)],
    "stake": [(lambda c: c.max() > .8, PAINTED_WOOD), (lambda c: True, WOOD)],
    "bridge_wing": [(lambda c: like(.8, .65, .15, by=.12)(c), PAINTED_WOOD)],
    "hay_bale": [(lambda c: True, STRAW)],
    "fallen_tree": [(lambda c: c.max() > .55, WOOD), (lambda c: True, BARK)],
    "alligator": [(lambda c: True, PLAIN)],
    "blue_heron": [(lambda c: True, PLAIN)],
    "great_egret": [(lambda c: True, PLAIN)],
    "corner_sign": [(like(.36, .25, .16), WOOD), (lambda c: True, PAINT)],
    "corner_sign_arrows": [(lambda c: True, PLAIN)],
    "workshop_barn": [(exactly((.415, .345, .270)), BOARDS), (exactly((.620, .120, .085)), PAINTED_BOARDS), (exactly((.800, .760, .640)), PAINTED_WOOD)] + WORKSHOP,
    "workshop_bench": WORKSHOP,
    "workshop_stock": WORKSHOP,
}
EXACT = {"tram_tie"}
NO_BEVEL = {"alligator", "blue_heron", "great_egret", "fallen_tree", "center_pivot", "corner_sign_arrows", "cotton_module"}
ACROSS = {("cabin", WOOD), ("stilt_camp", BOARDS), ("grain_elevator", STEEL)}  # Walls whose grain lies level.
OWN_COLOUR = {STRAW: 1.0}  # These pictures have a colour of their own, so the tint only makes them lighter or darker.
KEEPS_SURFACES = {"corner_sign", "corner_sign_arrows"}  # Drawn with the material in the scene, but made of named parts.


def read(name):
    """Triangles with their colours, and their names of parts where they have no colour."""
    v, c, f, parts, kd, part = [], [], [], [], {}, None
    for line in (COARSE / f"{name}.mtl").read_text().split("\n"):
        q = line.split()
        if q[:1] == ["newmtl"]:
            part = q[1]
        elif q[:1] == ["Kd"]:
            kd[part] = np.array([float(x) for x in q[1:4]])
    for line in (COARSE / f"{name}.obj").read_text().split("\n"):
        q = line.split()
        if not q:
            continue
        if q[0] == "v":
            v.append([float(x) for x in q[1:4]])
            c.append([float(x) for x in q[4:7]] if len(q) > 6 else kd[part])
        elif q[0] == "usemtl":
            part = q[1]
        elif q[0] == "f":
            f.append([int(x.split("/")[0]) - 1 for x in q[1:4]])
            parts.append(part)
    v, c, f = np.array(v), np.array(c), np.array(f)
    return v, c[f].mean(1), f


def pieces(bm):
    """Which faces hang together."""
    seen, out = set(), []
    for face in bm.faces:
        if face in seen:
            continue
        group, todo = [], [face]
        seen.add(face)
        while todo:
            f = todo.pop()
            group.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g not in seen:
                        seen.add(g)
                        todo.append(g)
        out.append(group)
    return out


def refine(name):
    v, colour, f = read(name)
    palette, index = np.unique(np.round(colour, 3), axis=0, return_inverse=True)
    index = index.ravel()
    rules = RULES.get(name, [])
    kind = [next((k for fits, k in rules if fits(c)), None) for c in palette]
    kind = [usual(c) if k is None else k for c, k in zip(palette, kind)]
    bm = bmesh.new()
    spots = {}
    for t, m in zip(f, index):
        corners = []
        for i in t:
            key = tuple(np.round(v[i], 3))
            if key not in spots:
                spots[key] = bm.verts.new(v[i])
            corners.append(spots[key])
        if len(set(corners)) < 3:
            continue
        try:
            face = bm.faces.new(corners)
        except ValueError:  # Two pieces share this very face: the second one gets corners of its own.
            face = bm.faces.new([bm.verts.new(v[i]) for i in t])
        face.material_index = int(m)
    bm.normal_update()
    bmesh.ops.join_triangles(bm, faces=bm.faces[:], cmp_seam=False, cmp_sharp=False, cmp_uvs=False, cmp_vcols=False, cmp_materials=True, angle_face_threshold=math.radians(1.5), angle_shape_threshold=math.radians(60))
    if name not in NO_BEVEL:
        for width in (.030, .014, .006):  # Large pieces get broad bevels, thin ones fine ones.
            edges = []
            for group in pieces(bm):
                if len(group) > 40 and name not in ("barn", "mine_mill", "stilt_camp", "cabin"):
                    continue
                verts = np.array([p.co for p in {p for g in group for p in g.verts}])
                q = verts - verts.mean(0)
                ways = np.linalg.svd(q, full_matrices=False)[2]
                size = np.sort(np.ptp(q @ ways.T, axis=0))
                thin = max(size[0], 1e-6)
                best = .030 if thin > .5 else .014 if thin > .09 else .006 if thin > .035 else 0
                if best != width:
                    continue
                for e in {e for g in group for e in g.edges}:
                    if len(e.link_faces) == 2 and e.calc_length() > width * 3 and e.is_convex and e.calc_face_angle(0) > math.radians(48):
                        edges.append(e)
            if edges:
                bmesh.ops.bevel(bm, geom=edges, offset=width, offset_type="OFFSET", segments=1, profile=.5, affect="EDGES", clamp_overlap=True, material=-1)
    bm.normal_update()
    bm.verts.index_update()
    tree = BVHTree.FromBMesh(bm)
    top = max(p.co.y for p in bm.verts)
    rng = np.random.default_rng(len(name) * 7 + 1)
    rays = rng.normal(0, 1, (40, 3))
    rays /= np.linalg.norm(rays, axis=1, keepdims=True)
    lines = ["# American Dirt Rally, made by tools/refine_props.py"]
    out_v, out_n, out_t, out_c, out_f = [], [], [], [], []

    def openness(p, n):
        """How much of the sky a place sees, with the ground at height zero."""
        hits = 0.0
        for r in rays:
            d = Vector(r)
            if d.dot(n) < 0:
                d.negate()
            if d.y < 0 and p.y + d.y * 1.2 < 0 and top > 1.0:
                hits += .6
                continue
            if tree.ray_cast(p + n * .012, d, 1.4)[0] is not None:
                hits += 1
        return 1 - hits / len(rays)

    for group in pieces(bm):
        verts = np.array([p.co for p in {p for g in group for p in g.verts}])
        middle = verts.mean(0)
        ways = np.linalg.svd(verts - middle, full_matrices=False)[2]
        size = np.ptp((verts - middle) @ ways.T, axis=0)
        long_ = size[0] > 2.6 * max(size[1], 1e-6)
        turns = {tuple(np.round(np.array(g.normal) - ways[0] * np.dot(g.normal, ways[0]), 1)) for g in group if abs(np.dot(g.normal, ways[0])) < .4}
        level = {tuple(np.round((g.normal.x, g.normal.z), 1)) for g in group if abs(g.normal.y) < .35}
        axis, round_ = None, False
        if long_ and len(turns) >= 7:
            axis, round_ = ways[0], True
        elif not long_ and len(level) >= 9 and len(group) < 260:
            axis, round_ = np.array((0., 1, 0)), True
        shift = rng.uniform(0, 1, 2)
        if round_:
            side = np.cross(axis, (1, 0, 0) if abs(axis[0]) < .8 else (0, 0, 1))
            side /= np.linalg.norm(side)
            other = np.cross(axis, side)
            radius = np.median(np.linalg.norm((verts - middle) - np.outer((verts - middle) @ axis, axis), axis=1))
        for g in group:
            c, k = palette[g.material_index], kind[g.material_index]
            n = np.array(g.normal)
            spots = np.array([p.co for p in g.verts])
            if np.linalg.norm(n) < .5:
                continue
            face_size = np.ptp(spots, axis=0).max()
            if round_ and abs(n @ axis) < .75:
                q = spots - middle
                a = np.arctan2(q @ other, q @ side)
                if np.ptp(a) > math.pi:
                    a = np.where(a < 0, a + 2 * math.pi, a)
                along, across = q @ axis, a * radius
                grain = axis
            else:
                if long_:
                    grain = ways[0]
                elif abs(n[1]) > .97:
                    grain = ways[0] - n * (ways[0] @ n)
                else:
                    grain = np.array((0., 1, 0)) - n * n[1]  # Up the wall, or down the roof: the way rain runs.
                    if (name, k) in ACROSS:
                        grain = np.cross(grain, n)
                grain = grain - n * (grain @ n)
                if np.linalg.norm(grain) < .1:  # The end of a beam.
                    grain = np.cross(n, (0, 1, 0) if abs(n[1]) < .8 else (1, 0, 0))
                grain = grain / np.linalg.norm(grain)
                along, across = spots @ grain, spots @ np.cross(n, grain)
            s = SIZE.get(k, 1.5)
            u, w = along / s, across / s
            u, w = u - math.floor(u.mean()) + shift[0], w - math.floor(w.mean()) + shift[1]
            if k in (SHEET, BOARDS, PAINTED_BOARDS):  # Neighbouring faces of one wall belong together.
                u, w = along / s, across / s
            u = np.clip(u, -30, 30) + 64 * k
            c = np.clip(c * OWN_COLOUR.get(k, 1), 0, 1) if k not in OWN_COLOUR else np.ones(3) * min(c.max() * OWN_COLOUR[k], 1)
            first = len(out_v)
            for p, x, y in zip(g.verts, u, w):
                normal = np.zeros(3)  # Large faces count more, so the bevels melt into them.
                for h in p.link_faces:
                    m = np.array(h.normal)
                    if m @ n > (.62 if round_ or name in NO_BEVEL else .66):
                        normal += m * h.calc_area()
                normal = normal / max(np.linalg.norm(normal), 1e-9) if np.linalg.norm(normal) > 1e-9 else n
                sky = openness(p.co, g.normal) if face_size < 14 else 1
                sky = sky + (1 - sky) * np.clip((face_size - .8) / 3.5, 0, .75)
                shade = .52 + .48 * min(sky * 1.25, 1)
                out_v.append(np.array(p.co))
                out_n.append(normal)
                out_t.append((x, y))
                out_c.append(c * shade)
            order = [(first, first + i, first + i + 1) for i in range(1, len(g.verts) - 1)]
            if len(g.verts) == 4:  # The shorter diagonal.
                if np.linalg.norm(spots[0] - spots[2]) > np.linalg.norm(spots[1] - spots[3]):
                    order = [(first + 1, first + 2, first + 3), (first + 1, first + 3, first)]
            elif len(g.verts) > 4:
                order = [[first + i for i in t] for t in _fan(spots, n)]
            out_f += order
    if name in EXACT:  # The game reads its size for the collision shapes.
        old = np.array([l.split()[1:4] for l in (COARSE / f"{name}.obj").read_text().splitlines() if l.startswith("v ")], float)
        out_v = list(np.clip(out_v, old.min(0), old.max(0)))
    table, keep = {}, []
    ids = []
    for i in range(len(out_v)):
        key = (*np.round(out_v[i], 4), *np.round(out_n[i], 2), *np.round(out_t[i], 4), *np.round(out_c[i], 3))
        if key not in table:
            table[key] = len(keep)
            keep.append(i)
        ids.append(table[key] + 1)
    lines += ["v %.4f %.4f %.4f %.3f %.3f %.3f" % (*out_v[i], *np.clip(out_c[i], 0, 1)) for i in keep]
    lines += ["vt %.5f %.5f" % (out_t[i][0], 1 - out_t[i][1]) for i in keep]
    lines += ["vn %.3f %.3f %.3f" % tuple(out_n[i]) for i in keep]
    lines += ["f %d/%d/%d %d/%d/%d %d/%d/%d" % tuple(np.repeat([ids[a] for a in t], 3)) for t in out_f]
    (MODELS / f"{name}.obj").write_text("\n".join(lines) + "\n")
    (MODELS / f"{name}.mtl").unlink(missing_ok=True)
    used = sorted({kind[g.material_index] for g in bm.faces})
    print(f"  {name}: {len(f)} -> {len(out_f)} triangles, kinds {used}")
    bm.free()


def _fan(spots, n):
    from mathutils.geometry import tessellate_polygon
    return [t if np.cross(spots[t[1]] - spots[t[0]], spots[t[2]] - spots[t[0]]) @ n > 0 else t[::-1] for t in tessellate_polygon([[Vector(p) for p in spots]])]


if __name__ == "__main__":
    for name in sys.argv[1:] or sorted(p.stem for p in COARSE.glob("*.obj")):
        refine(name)
