"""Fold Atlas - Kirigami fold-out display shelf: one cut polypropylene sheet, folded into a honeycomb of 18 cells.

Geometry: foldatlas_core.honeycomb_profile (the same code as the web and the calc script).
Numbers: 05_models/calc/kirigami_shelf.py (this script imports it).
Pose: core (x across, y depth, z up) -> world (ox + x, oy + y, base + z). The back of the shelf (+Y) stands at the
wall, cells open to the front (-Y). The base board lies on the floor; the sheet stands on it.

Thickness: the core has none. Here every flat is moved half a sheet toward the inside of its ribbon (a high flat
down, a low flat up) and given the full 6 mm, so the two layers of a double wall lie on each other instead of
in each other. The walls get shorter by one sheet; nothing else changes. The 180° fold joining two ribbons is drawn
as a half-round edge at the front or back of the double wall.

Run:
  blender -b -P shelf.py -- <output_dir> [samples] [shot,shot]
Shots:
  hero    the open shelf in a shop, cells filled with ceramics and books, a person for scale
  range   four shelves in elevation: stored (walls at 4.6°, a 72 mm stack), 30°, 60° (hexagons), 90° (locked)
  lift    two people lifting the top ribbon: the cells pass through hexagons on the way up
  detail  the front corner: double walls with rivets, the 180° fold edges, the top board and its pins
"""
import bpy, math, os, random, sys
from mathutils import Vector

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "05_models", "revit", "FoldAtlas.extension", "lib"))
sys.path.insert(0, os.path.join(ROOT, "05_models", "calc"))
import foldatlas_core as core
import kirigami_shelf as KS

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.join(ROOT, "06_visuals", "shelf")
SAMPLES = int(argv[1]) if len(argv) > 1 else 128
ONLY = argv[2].split(",") if len(argv) > 2 else None
os.makedirs(OUT, exist_ok=True)

P = KS.P
F, N, A, B, D = P["F"], P["N"], P["a"], P["b"], P["d"]
T = KS.T
PLY = KS.PLY_T
WALL_Y = D / 2 + 0.03                 # the shop wall, 30 mm behind the shelf
STORED = 100.0 * math.degrees(math.asin(2 * T / B)) / P["phi_max_deg"]   # walls as low as the sheets allow

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def principled(name, color, rough, metallic=0.0, **extra):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    b = next(nd for nd in mat.node_tree.nodes if nd.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    for k, v in extra.items():
        if k in b.inputs:
            b.inputs[k].default_value = v
    return mat


MATS = {
    "pp": principled("Polypropylene", (0.86, 0.85, 0.81), 0.42, 0.0, **{"Subsurface Weight": 0.12}),
    "hinge": principled("Hinge groove", (0.62, 0.61, 0.58), 0.5),
    "ply": principled("Birch plywood", (0.74, 0.60, 0.42), 0.55),
    "plyedge": principled("Plywood edge", (0.62, 0.49, 0.33), 0.6),
    "alu": principled("Aluminium", (0.85, 0.86, 0.87), 0.45, 1.0),
    "pin": principled("Pin", (0.12, 0.12, 0.13), 0.35, 1.0),
    "wall": principled("Plaster", (0.20, 0.23, 0.22), 0.9),
    "floor": principled("Concrete floor", (0.46, 0.45, 0.43), 0.55),
    "figure": principled("Figure", (0.42, 0.42, 0.43), 0.85),
    "c_white": principled("Ceramic white", (0.88, 0.87, 0.84), 0.25, 0.0, **{"Coat Weight": 0.5}),
    "c_terra": principled("Terracotta", (0.55, 0.26, 0.15), 0.7),
    "c_sage": principled("Sage glaze", (0.40, 0.48, 0.40), 0.2, 0.0, **{"Coat Weight": 0.6}),
    "c_black": principled("Black glaze", (0.04, 0.04, 0.045), 0.18, 0.0, **{"Coat Weight": 0.7}),
    "b_blue": principled("Book blue", (0.08, 0.13, 0.26), 0.6),
    "b_ochre": principled("Book ochre", (0.62, 0.42, 0.12), 0.6),
    "b_grey": principled("Book grey", (0.52, 0.52, 0.50), 0.6),
    "b_red": principled("Book red", (0.45, 0.08, 0.07), 0.6),
    "wood": principled("Turned wood", (0.36, 0.22, 0.12), 0.45),
}


class Acc:
    """Collects quads, boxes and rods per material and turns them into one object each."""

    def __init__(self):
        self.d = {}

    def get(self, mat):
        return self.d.setdefault(mat, ([], []))

    def box(self, mat, lo, hi):
        v, f = self.get(mat)
        x0, y0, z0 = lo
        x1, y1, z1 = hi
        i = len(v)
        v += [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        f += [(i, i + 3, i + 2, i + 1), (i + 4, i + 5, i + 6, i + 7), (i, i + 1, i + 5, i + 4),
              (i + 1, i + 2, i + 6, i + 5), (i + 2, i + 3, i + 7, i + 6), (i + 3, i, i + 4, i + 7)]

    def quad(self, mat, pts):
        v, f = self.get(mat)
        i = len(v)
        v += [tuple(p) for p in pts]
        f.append(tuple(range(i, i + len(pts))))

    def rod(self, mat, p, q, r, sides=8):
        v, f = self.get(mat)
        axis = q - p
        if axis.length < 1e-9:
            return
        ax = axis.normalized()
        u = ax.orthogonal().normalized()
        w = ax.cross(u)
        i0 = len(v)
        for end in (p, q):
            for k in range(sides):
                a = 2 * math.pi * k / sides
                v.append(tuple(end + (u * math.cos(a) + w * math.sin(a)) * r))
        for k in range(sides):
            k2 = (k + 1) % sides
            f.append((i0 + k, i0 + k2, i0 + sides + k2, i0 + sides + k))
        f.append(tuple(range(i0 + sides - 1, i0 - 1, -1)))
        f.append(tuple(range(i0 + sides, i0 + 2 * sides)))

    def build(self, name, thick=None, smooth=()):
        objs = []
        for mat, (v, f) in self.d.items():
            if not f:
                continue
            me = bpy.data.meshes.new(name + "_" + mat)
            me.from_pydata(v, [], f)
            me.update()
            ob = bpy.data.objects.new(name + "_" + mat, me)
            scene.collection.objects.link(ob)
            ob.data.materials.append(MATS[mat])
            if thick and mat in thick:
                mod = ob.modifiers.new("t", "SOLIDIFY")
                mod.thickness = thick[mat]
                mod.offset = 0.0
            if mat in smooth:
                for poly in me.polygons:
                    poly.use_smooth = True
            objs.append(ob)
        return objs


def profile(fold):
    """Ribbon sections at fold %, with each flat moved half a sheet toward the inside of its ribbon."""
    phi = math.radians(P["phi_max_deg"]) * fold / 100.0
    rows, h, width = core.honeycomb_profile(P, phi)
    out = []
    for i, pts in enumerate(rows):
        lo, hi = min(z for _, z in pts), max(z for _, z in pts)
        out.append([(x, z + (T / 2 if abs(z - lo) < 1e-9 else -T / 2) if hi - lo > 1e-9 else z + (T / 2 if i % 2 == 0 else -T / 2))
                    for x, z in pts])
    return out, h, width, phi


def shelf(name, fold, ox, oy=0.0, base=0.0, boards=True, rivets=True):
    """The sheet (and the two boards) at fold %, centred at x = ox, its depth centred at y = oy, on z = base.
    Returns the parts and a dict of where the cells are."""
    rows, h, width, phi = profile(fold)
    y0, y1 = oy - D / 2, oy + D / 2
    z0 = base + (PLY if boards else 0.0)
    acc = Acc()
    for i, pts in enumerate(rows):
        for s in range(len(pts) - 1):
            (xa, za), (xb, zb) = pts[s], pts[s + 1]
            acc.quad("pp", [(ox + xa, y0, z0 + za), (ox + xb, y0, z0 + zb), (ox + xb, y1, z0 + zb), (ox + xa, y1, z0 + za)])
        for s in range(1, len(pts) - 1):                                      # living hinges: a line on the bend
            x, z = pts[s]
            acc.rod("hinge", Vector((ox + x, y0 + 0.004, z0 + z)), Vector((ox + x, y1 - 0.004, z0 + z)), T * 0.62, 6)
        if i + 1 < N:                                                         # the 180° folds to the next ribbon
            yj = y1 if i % 2 == 0 else y0
            nxt = rows[i + 1]
            for k in range(F):
                if (k % 2 == 1) != (i % 2 == 0):
                    continue
                xa, za = pts[2 * k + 1]
                xb = pts[2 * k + 2][0]
                zc = z0 + (za + nxt[2 * k + 1][1]) / 2
                acc.rod("pp", Vector((ox + xa, yj, zc)), Vector((ox + xb, yj, zc)), T, 12)
                if rivets:                                                    # rivet heads on the double wall
                    zt = z0 + max(za, nxt[2 * k + 1][1]) + T / 2
                    for xr in (xa + 0.06, xb - 0.06):
                        for yr in (-0.10, 0.0, 0.10):
                            acc.rod("alu", Vector((ox + xr, oy + yr, zt - 0.001)), Vector((ox + xr, oy + yr, zt + 0.0018)), 0.0055, 12)
    top = z0 + max(z for _, z in rows[-1]) + T / 2
    if boards:
        bw = width                                                            # the boards are cut for the locked width
        acc.box("ply", (ox - bw / 2, y0, base), (ox + bw / 2, y1, base + PLY))
        acc.box("ply", (ox - bw / 2, y0, top), (ox + bw / 2, y1, top + PLY))
        hi_flats = [k for k in range(F) if (k % 2 == 1) != ((N - 1) % 2 == 1)]
        for k in (hi_flats[0], hi_flats[-1]):                                 # 4 quick-release pins in the top board
            xa, xb = rows[-1][2 * k + 1][0], rows[-1][2 * k + 2][0]
            xm = (xa + xb) / 2
            for yp in (-0.09, 0.09):
                acc.rod("pin", Vector((ox + xm, oy + yp, top + PLY)), Vector((ox + xm, oy + yp, top + PLY + 0.006)), 0.011, 16)
                acc.rod("alu", Vector((ox + xm, oy + yp, top + PLY + 0.006)), Vector((ox + xm, oy + yp, top + PLY + 0.016)), 0.004, 10)
    objs = acc.build(name, {"pp": T}, smooth=("hinge",))
    cells = []
    for i in range(N - 1):                                                    # cell row i: between ribbon i and i + 1
        for k in range(F):
            if (k % 2 == 0) != (i % 2 == 0):
                continue
            xa, xb = rows[i][2 * k + 1][0], rows[i][2 * k + 2][0]
            floor = z0 + rows[i][2 * k + 1][1] + T / 2
            ceil = z0 + rows[i + 1][2 * k + 1][1] - T / 2
            cells.append((ox + xa + T, ox + xb - T, floor, ceil))
    trays = []
    for k in range(F):
        if (k % 2 == 1) != ((N - 1) % 2 == 1):
            continue
        xa, xb = rows[-1][2 * k + 1][0], rows[-1][2 * k + 2][0]
        trays.append((ox + xa + T, ox + xb - T, z0 + rows[-1][2 * k + 1][1] + T / 2))
    return objs, {"cells": cells, "trays": trays, "top": top + (PLY if boards else 0.0), "width": width, "phi": phi}


# ---------- display objects ----------
def vase(acc_list, x, y, z, r, hgt, mat, kind):
    """Turned shapes from a profile (radius by height), revolved."""
    if kind == "bottle":
        prof = [(0.0, 0), (0.85, 0), (1.0, 0.08), (1.0, 0.55), (0.55, 0.72), (0.28, 0.82), (0.28, 1.0), (0.0, 1.0)]
    elif kind == "bowl":
        prof = [(0.0, 0), (0.45, 0), (0.8, 0.25), (1.0, 0.8), (0.97, 1.0), (0.9, 0.97), (0.88, 0.75), (0.6, 0.3), (0.0, 0.22)]
    elif kind == "jar":
        prof = [(0.0, 0), (0.7, 0), (0.95, 0.2), (1.0, 0.55), (0.8, 0.88), (0.62, 0.92), (0.62, 1.0), (0.0, 1.0)]
    else:                                                                     # cylinder vase
        prof = [(0.0, 0), (0.9, 0), (1.0, 0.05), (1.0, 1.0), (0.0, 1.0)]
    sides = 32
    verts, faces = [], []
    for j, (pr, pz) in enumerate(prof):
        for s in range(sides):
            a = 2 * math.pi * s / sides
            verts.append((x + pr * r * math.cos(a), y + pr * r * math.sin(a), z + pz * hgt))
    for j in range(len(prof) - 1):
        for s in range(sides):
            s2 = (s + 1) % sides
            faces.append((j * sides + s, j * sides + s2, (j + 1) * sides + s2, (j + 1) * sides + s))
    me = bpy.data.meshes.new("Obj")
    me.from_pydata(verts, [], faces)
    me.update()
    for poly in me.polygons:
        poly.use_smooth = True
    ob = bpy.data.objects.new("Obj", me)
    scene.collection.objects.link(ob)
    ob.data.materials.append(MATS[mat])
    acc_list.append(ob)


def books(acc, x0, x1, y, z, hmax, rng):
    x = x0
    while True:
        t = rng.uniform(0.018, 0.04)
        if x + t > x1:
            break
        hb = min(hmax, rng.uniform(0.17, 0.25))
        dp = rng.uniform(0.15, 0.20)
        acc.box(rng.choice(["b_blue", "b_ochre", "b_grey", "b_red", "c_white"]), (x, y - dp / 2, z), (x + t, y + dp / 2, z + hb))
        x += t + 0.001


def fill(info, name, seed=4):
    """Ceramics and books in the cells and trays."""
    rng = random.Random(seed)
    objs = []
    acc = Acc()
    for n_, (xa, xb, fl, ce) in enumerate(info["cells"]):
        choice = rng.random()
        cx, w, hh = (xa + xb) / 2, xb - xa, ce - fl
        if choice < 0.30:
            books(acc, xa + 0.01, xa + rng.uniform(0.12, w - 0.02), -0.01, fl, hh - 0.03, rng)
        elif choice < 0.55:
            vase(objs, cx + rng.uniform(-0.03, 0.03), -0.02, fl, rng.uniform(0.045, 0.065), rng.uniform(0.16, min(0.25, hh - 0.03)),
                 rng.choice(["c_white", "c_sage", "c_black"]), rng.choice(["bottle", "cyl", "jar"]))
        elif choice < 0.75:
            vase(objs, xa + 0.07, -0.03, fl, 0.05, 0.08, rng.choice(["c_terra", "c_white", "wood"]), "bowl")
            vase(objs, xb - 0.06, 0.02, fl, 0.04, rng.uniform(0.12, 0.2), rng.choice(["c_sage", "c_black", "c_white"]), "jar")
        elif choice < 0.88:
            vase(objs, cx, -0.02, fl, 0.085, 0.10, rng.choice(["c_terra", "wood", "c_white"]), "bowl")
        # else: empty
    for xa, xb, fl in info["trays"]:
        vase(objs, (xa + xb) / 2, 0.0, fl, 0.075, 0.09, rng.choice(["c_white", "wood", "c_terra"]), "bowl")
    top = info["top"]
    vase(objs, -0.55, -0.02, top, 0.06, 0.32, "c_black", "bottle")
    vase(objs, -0.42, 0.04, top, 0.05, 0.20, "c_white", "cyl")
    books(acc, 0.45, 0.62, 0.0, top, 0.25, rng)
    objs += acc.build(name)
    return objs


def figure(x, y, name="Person"):
    parts = [("cyl", 0.075, 0.86, (x - 0.09, y, 0.43)), ("cyl", 0.075, 0.86, (x + 0.09, y, 0.43)),
             ("cyl", 0.17, 0.58, (x, y, 1.15)), ("sph", 0.115, 0.0, (x, y, 1.585)),
             ("cyl", 0.05, 0.62, (x - 0.23, y, 1.10)), ("cyl", 0.05, 0.62, (x + 0.23, y, 1.10))]
    obs = []
    for kind, r, h, loc in parts:
        if kind == "cyl":
            bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=loc, vertices=24)
        else:
            bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc)
        ob = bpy.context.object
        ob.name = name
        ob.data.materials.append(MATS["figure"])
        bpy.ops.object.shade_smooth()
        obs.append(ob)
    return obs


def lifter(x, y, grip_z, side, name):
    """A person bending to lift: legs, a leaning torso, arms reaching to the grip at (x + side*0.3, y, grip_z)."""
    obs = []
    hip = Vector((x, y, 0.86))
    shoulder = Vector((x + side * 0.22, y, 1.36))
    head = shoulder + Vector((side * 0.12, 0, 0.22))
    grip = Vector((x + side * 0.42, y, grip_z))

    def limb(p, q, r):
        acc = Acc()
        acc.rod("figure", p, q, r, 20)
        ob = acc.build(name)[0]
        for poly in ob.data.polygons:
            poly.use_smooth = True
        obs.append(ob)

    for dx in (-0.09, 0.09):
        limb(Vector((x, y + dx, 0.0)), Vector((x, y + dx, 0.86)), 0.075)
    limb(hip, shoulder, 0.17)
    for dy in (-0.2, 0.2):
        limb(shoulder + Vector((0, dy, 0)), grip + Vector((0, dy * 0.6, 0)), 0.05)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.115, location=head)
    ob = bpy.context.object
    ob.data.materials.append(MATS["figure"])
    bpy.ops.object.shade_smooth()
    obs.append(ob)
    return obs


def show(objs, flag):
    for ob in objs:
        ob.hide_render = not flag
        ob.hide_viewport = not flag


# ---------- scene: the shop wall, the floor ----------
room = Acc()
room.box("floor", (-40, -20, -0.05), (40, 20, 0.0))
room.box("wall", (-40, WALL_Y, 0.0), (40, WALL_Y + 0.1, 4.0))
ROOM = room.build("Room")

HERO, HINFO = shelf("Hero", 100.0, 0.0)
ITEMS = fill(HINFO, "Items")
print("hero: %d cells, %d trays, top %.3f m, width %.3f m" % (len(HINFO["cells"]), len(HINFO["trays"]), HINFO["top"], HINFO["width"]))
PEOPLE = figure(1.45, -0.25, "P1")

# range: four states side by side at x = 20 ...
RANGE = []
xs = 20.0
widths = []
for f in (STORED, 100.0 / 3.0, 200.0 / 3.0, 100.0):
    g = core.honeycomb_profile(P, math.radians(P["phi_max_deg"]) * f / 100.0)
    widths.append(g[2])
GAP = 0.45
total = sum(widths) + GAP * 3
x = xs - total / 2
RANGE_CENTRE = xs
for f, w in zip((STORED, 100.0 / 3.0, 200.0 / 3.0, 100.0), widths):
    objs, info = shelf("Range%.0f" % f, f, x + w / 2, boards=(f == 100.0))
    RANGE += objs
    print("range fold %.1f%%: phi %.1f°, width %.3f, top %.3f" % (f, math.degrees(info["phi"]), w, info["top"]))
    x += w + GAP

# lift: half open, no boards (the base board lies in front, the top board leans on the wall)
LIFT_X = 8.0
LIFT, LINFO = shelf("Lift", 55.0, LIFT_X, boards=False, rivets=True)
lw = LINFO["width"]
lb = Acc()
lb.box("ply", (LIFT_X - 0.4, -1.05, 0.0), (LIFT_X + 1.35, -0.75, PLY))
lb.box("ply", (LIFT_X + lw / 2 + 0.9, WALL_Y - 0.30, 0.0), (LIFT_X + lw / 2 + 0.9 + PLY, WALL_Y - 0.01, 1.75))
LIFT += lb.build("LiftBoards")
LIFT += lifter(LIFT_X - lw / 2 - 0.42, 0.0, LINFO["top"], 1, "L1")
LIFT += lifter(LIFT_X + lw / 2 + 0.42, 0.0, LINFO["top"], -1, "L2")
print("lift: phi %.1f°, width %.3f, top %.3f" % (math.degrees(LINFO["phi"]), lw, LINFO["top"]))

# ---------- light ----------
world_ = bpy.data.worlds.new("World")
world_.use_nodes = True
bg = next(nd for nd in world_.node_tree.nodes if nd.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.75, 0.76, 0.78, 1.0)
scene.world = world_


def area(name, loc, target, size, energy, color=(1, 1, 1)):
    li = bpy.data.lights.new(name, "AREA")
    li.size = size
    li.energy = energy
    li.color = color
    ob = bpy.data.objects.new(name, li)
    scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


WARM = (1.0, 0.88, 0.74)
LIGHTS = {}
for key, cx in (("hero", 0.0), ("range", RANGE_CENTRE), ("lift", LIFT_X)):
    span = 1.0 if key != "range" else 4.0
    LIGHTS[key] = [area(key + "Key", (cx - 1.8 * span, -2.6, 2.8), (cx, 0.0, 0.5), 2.0 * span, 260 * span, WARM),
                   area(key + "Fill", (cx + 2.4 * span, -3.0, 1.6), (cx, 0.0, 0.5), 3.0 * span, 90 * span),
                   area(key + "Top", (cx, -0.6, 3.2), (cx, -0.2, 0.0), 1.5 * span, 120 * span, WARM)]
try:
    scene.view_settings.look = "AgX - Medium High Contrast"
except Exception as err:
    print("look not set:", err)


def camera(name, loc, target, lens, ortho=None):
    cam = bpy.data.cameras.new(name)
    cam.lens = lens
    if ortho:
        cam.type = "ORTHO"
        cam.ortho_scale = ortho
    ob = bpy.data.objects.new(name, cam)
    scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


top = HINFO["top"]
SHOTS = {
    "hero": (camera("hero", (-1.9, -3.3, 1.30), (0.15, 0.0, 0.55), 32), (1600, 1000)),
    "range": (camera("range", (RANGE_CENTRE, -30.0, 4.6), (RANGE_CENTRE, 0.0, 0.25), 50, ortho=total + 0.5), (1600, 400)),
    "lift": (camera("lift", (LIFT_X - 1.2, -4.2, 1.75), (LIFT_X + 0.2, 0.0, 0.55), 30), (1600, 1000)),
    "detail": (camera("detail", (-0.35, -1.05, 1.20), (-0.72, -0.05, 0.62), 35), (1600, 1000)),
}

scene.render.engine = "CYCLES"


def use_gpu():
    """read_factory_settings resets the preferences to CPU, so pick the GPU here: OptiX, else CUDA."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = kind
        except Exception:
            continue
        prefs.get_devices()
        if any(dv.type == kind for dv in prefs.devices):
            for dv in prefs.devices:
                dv.use = dv.type == kind
            scene.cycles.device = "GPU"
            return kind + ": " + ", ".join(dv.name for dv in prefs.devices if dv.use)
    return "CPU (no GPU found)"


print("render device:", use_gpu())
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
img = scene.render.image_settings
if hasattr(img, "media_type"):
    img.media_type = "IMAGE"
img.file_format = "JPEG"
img.quality = 90

for name, (cam, res) in SHOTS.items():
    if ONLY and name not in ONLY:
        continue
    main = name in ("hero", "detail")
    show(HERO, main)
    show(ITEMS, main)
    show(PEOPLE, name == "hero")
    show(RANGE, name == "range")
    show(LIFT, name == "lift")
    for key, lis in LIGHTS.items():
        for li in lis:
            li.hide_render = key != ("hero" if name == "detail" else name)
    bg.inputs["Strength"].default_value = {"range": 0.3}.get(name, 0.2)
    scene.view_settings.exposure = {"range": -0.3}.get(name, -0.6)
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.camera = cam
    scene.render.filepath = os.path.join(OUT, "shelf_" + name + ".jpg")
    bpy.ops.render.render(write_still=True)
    print("rendered", scene.render.filepath)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "shelf.blend"))
