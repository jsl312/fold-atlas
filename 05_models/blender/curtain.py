"""Fold Atlas - Miura-ori acoustic curtain: PET felt tiles on one backing fabric, hung from a ceiling rail in front of
the front wall of a multi-purpose lecture / meeting room.

Geometry: foldatlas_core.build_miura (the same code as the web and the calc script).
Numbers: 05_models/calc/miura_acoustic.py (this script imports it).
Pose: core (x along the rail, y toward the room, z up) -> world (x + WALL_W / 2 - width / 2, y, z + FELT_TOP - height).
The rail runs along y = 0, the wall face is at y = -RAIL_OFF, the room is +Y. The stack end is +X, which is the
left seen from the room (as in the web viewer).

Thickness: the core is the fabric (zero thickness). Each facet carries a felt tile of 9 mm on its room side, inset
from the creases by half the tile gap: 1 mm at mountains (seen from the room: the tiles close back to back), 13.4 mm
at valleys (felt closes on felt; the gap is the fold rotation when stacked x the felt thickness).

Run:
  blender -b -P curtain.py -- <output_dir> [samples] [shot,shot]
Shots:
  hero     meeting mode: the curtain drawn across the front wall (54 %), a meeting table, people
  lecture  lecture mode: the curtain stacked at the left end (100 %), the bare wall behind the lectern, rows of chairs
  range    four states in elevation: covering (54 %), 70 %, half (85.5 %), stacked (100 %)
  detail   close: felt tiles, the fabric showing in the valley gaps, the carriers on the rail
"""
import bpy, math, os, sys
from mathutils import Vector

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "05_models", "revit", "FoldAtlas.extension", "lib"))
sys.path.insert(0, os.path.join(ROOT, "05_models", "calc"))
import foldatlas_core as core
import miura_acoustic as MA

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.join(ROOT, "06_visuals", "curtain")
SAMPLES = int(argv[1]) if len(argv) > 1 else 128
ONLY = argv[2].split(",") if len(argv) > 2 else None
os.makedirs(OUT, exist_ok=True)

P = MA.P
N_, M_ = P["n"], P["m"]
T = MA.T
WALL_W, CEIL, RAIL_OFF = MA.WALL_W, MA.CEILING, MA.RAIL_OFF
FELT_TOP = CEIL - MA.CARRIER_DROP
GAP_M = MA.MOUNTAIN_GAP
GAP_V = math.radians(max(MA.fold_rotations(math.radians(P["theta_max_deg"])))) * T
COVER = MA.fold_of(MA.theta_for_width(WALL_W))
HALF = MA.fold_of(MA.theta_for_width(WALL_W / 2))
ROOM_W, ROOM_D = 9.0, 10.0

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


def felt(name, color):
    """Pressed PET felt: very rough, a fine fibre bump, a little sheen."""
    mat = principled(name, color, 0.95, 0.0, **{"Sheen Weight": 0.35})
    nt = mat.node_tree
    b = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    tex = nt.nodes.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = 900.0
    tex.inputs["Detail"].default_value = 8.0
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    bump.inputs["Distance"].default_value = 0.0006
    nt.links.new(tex.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return mat


MATS = {
    "felt": felt("PET felt", (0.13, 0.19, 0.21)),
    "fabric": principled("Backing fabric", (0.045, 0.045, 0.05), 0.9),
    "alu": principled("Aluminium", (0.85, 0.86, 0.87), 0.4, 1.0),
    "dark": principled("Carrier", (0.08, 0.08, 0.09), 0.5),
    "wall": principled("Plaster", (0.80, 0.79, 0.76), 0.85),
    "side": principled("Side wall", (0.70, 0.70, 0.68), 0.9),
    "ceiling": principled("Ceiling", (0.86, 0.86, 0.85), 0.9),
    "floor": principled("Oak floor", (0.50, 0.38, 0.26), 0.45),
    "table": principled("Table top", (0.86, 0.84, 0.80), 0.35),
    "steel": principled("Black steel", (0.05, 0.05, 0.055), 0.4, 1.0),
    "seat": principled("Seat", (0.62, 0.30, 0.20), 0.7),
    "figure": principled("Figure", (0.42, 0.42, 0.43), 0.85),
    "lamp": principled("Lamp", (1.0, 1.0, 1.0), 0.5, 0.0, **{"Emission Color": (1.0, 0.95, 0.88, 1.0), "Emission Strength": 2.5}),
}


class Acc:
    """Collects faces per material and turns them into one object each."""

    def __init__(self):
        self.d = {}

    def get(self, mat):
        return self.d.setdefault(mat, ([], []))

    def poly(self, mat, pts):
        v, f = self.get(mat)
        i = len(v)
        v += [tuple(p) for p in pts]
        f.append(tuple(range(i, i + len(pts))))

    def slab(self, mat, lo, hi):
        """Two quads (bottom, top) with the same winding joined by side faces."""
        v, f = self.get(mat)
        i = len(v)
        v += [tuple(p) for p in lo] + [tuple(p) for p in hi]
        f += [(i + 3, i + 2, i + 1, i), (i + 4, i + 5, i + 6, i + 7)]
        for k in range(4):
            k2 = (k + 1) % 4
            f.append((i + k, i + k2, i + 4 + k2, i + 4 + k))

    def box(self, mat, lo, hi):
        x0, y0, z0 = lo
        x1, y1, z1 = hi
        self.slab(mat, [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)],
                  [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)])

    def rod(self, mat, p, q, r, sides=10):
        v, f = self.get(mat)
        axis = q - p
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

    def build(self, name, smooth=()):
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
            if mat in smooth:
                for poly in me.polygons:
                    poly.use_smooth = True
            objs.append(ob)
        return objs


def row_kind(j):
    return "edge" if j in (0, M_) else ("mountain" if j % 2 == 1 else "valley")


def col_kind(i, j):
    return "edge" if i in (0, 2 * N_) else ("mountain" if (i + j) % 2 == 0 else "valley")


INSET = {"edge": 0.002, "mountain": GAP_M / 2, "valley": GAP_V / 2}


def inset(poly, ds, n):
    """Planar polygon moved in by ds[k] along edge k (poly[k] -> poly[k + 1]), in the plane with normal n."""
    c = sum(poly, Vector()) / len(poly)
    e1 = (poly[1] - poly[0]).normalized()
    e2 = n.cross(e1)
    to2 = lambda p: ((p - c).dot(e1), (p - c).dot(e2))
    q = [to2(p) for p in poly]
    lines = []
    for k in range(len(q)):
        (x0, y0), (x1, y1) = q[k], q[(k + 1) % len(q)]
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy)
        nx, ny = -dy / L, dx / L
        if nx * (0 - x0) + ny * (0 - y0) < 0:          # point the offset toward the centre
            nx, ny = -nx, -ny
        lines.append(((x0 + nx * ds[k], y0 + ny * ds[k]), (dx / L, dy / L)))
    out = []
    for k in range(len(q)):
        (p1, u1), (p2, u2) = lines[k - 1], lines[k]
        det = u1[0] * (-u2[1]) - u1[1] * (-u2[0])
        s = ((p2[0] - p1[0]) * (-u2[1]) - (p2[1] - p1[1]) * (-u2[0])) / det
        x, y = p1[0] + s * u1[0], p1[1] + s * u1[1]
        out.append(c + e1 * x + e2 * y)
    return out


def curtain(name, fold, ox=0.0, rail=True):
    """The curtain at fold %, its wall span centred at x = ox. Returns the objects and the core result."""
    G = core.build_miura(P, fold)
    H, L, S, V = core.miura_cell(P, G["theta"])
    top = G["height"]
    dx, dz = ox + WALL_W / 2 - G["width"] / 2, FELT_TOP - top
    W = lambda i, j: Vector(((i - N_) * S + dx, (j % 2) * H, top - j * L - (i % 2) * V + dz))
    acc = Acc()
    for j in range(M_):
        for i in range(2 * N_):
            A, B, C, D = W(i, j), W(i + 1, j), W(i + 1, j + 1), W(i, j + 1)
            n = (B - A).cross(D - A).normalized()
            if n.y < 0:
                n = -n
            acc.poly("fabric", [A, B, C, D])
            ds = [INSET[row_kind(j)], INSET[col_kind(i + 1, j)], INSET[row_kind(j + 1)], INSET[col_kind(i, j)]]
            lo = [p + n * 0.0004 for p in inset([A, B, C, D], ds, n)]
            hi = [p + n * T for p in lo]
            if (lo[1] - lo[0]).cross(lo[3] - lo[0]).dot(n) < 0:
                lo, hi = lo[::-1], hi[::-1]
            acc.slab("felt", lo, hi)
    if rail:
        zr = CEIL - 0.03
        acc.box("alu", (ox - WALL_W / 2 - 0.05, -0.025, zr), (ox + WALL_W / 2 + 0.05, 0.025, CEIL))
        for i in range(0, 2 * N_ + 1, 2):                         # carriers at the high top vertices
            p = W(i, 0)
            acc.box("dark", (p.x - 0.012, -0.012, zr - 0.012), (p.x + 0.012, 0.012, zr + 0.004))
            acc.rod("alu", Vector((p.x, 0.0, p.z - 0.01)), Vector((p.x, 0.0, zr - 0.012)), 0.0035, 8)
            acc.box("dark", (p.x - 0.015, -0.006, p.z - 0.03), (p.x + 0.015, 0.016, p.z + 0.004))     # the clip on the felt
    return acc.build(name), G


def figure(x, y, name="Person", h=1.0):
    parts = [("cyl", 0.075, 0.86, (x - 0.09, y, 0.43)), ("cyl", 0.075, 0.86, (x + 0.09, y, 0.43)),
             ("cyl", 0.17, 0.58, (x, y, 1.15)), ("sph", 0.115, 0.0, (x, y, 1.585)),
             ("cyl", 0.05, 0.62, (x - 0.23, y, 1.10)), ("cyl", 0.05, 0.62, (x + 0.23, y, 1.10))]
    obs = []
    for kind, r, hh, loc in parts:
        if kind == "cyl":
            bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=hh, location=loc, vertices=24)
        else:
            bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc)
        ob = bpy.context.object
        ob.name = name
        ob.data.materials.append(MATS["figure"])
        bpy.ops.object.shade_smooth()
        obs.append(ob)
    return obs


def seated(x, y, face, name):
    """A seated person facing direction face (+1: -Y, toward the wall; -1: +Y)."""
    acc = Acc()
    s = face
    acc.rod("figure", Vector((x - 0.09, y, 0.46)), Vector((x - 0.09, y - s * 0.42, 0.46)), 0.075, 16)
    acc.rod("figure", Vector((x + 0.09, y, 0.46)), Vector((x + 0.09, y - s * 0.42, 0.46)), 0.075, 16)
    acc.rod("figure", Vector((x - 0.09, y - s * 0.42, 0.46)), Vector((x - 0.09, y - s * 0.45, 0.0)), 0.06, 16)
    acc.rod("figure", Vector((x + 0.09, y - s * 0.42, 0.46)), Vector((x + 0.09, y - s * 0.45, 0.0)), 0.06, 16)
    acc.rod("figure", Vector((x, y + s * 0.02, 0.48)), Vector((x, y - s * 0.02, 1.05)), 0.17, 20)
    obs = acc.build(name, smooth=("figure",))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.115, location=(x, y - s * 0.03, 1.27))
    ob = bpy.context.object
    ob.data.materials.append(MATS["figure"])
    bpy.ops.object.shade_smooth()
    return obs + [ob]


def chair(acc, x, y, face):
    """A simple stacking chair; face +1 means the sitter looks toward -Y."""
    s = face
    acc.box("seat", (x - 0.23, y - 0.22, 0.43), (x + 0.23, y + 0.22, 0.46))
    acc.box("seat", (x - 0.23, y + s * 0.20, 0.46), (x + 0.23, y + s * 0.23, 0.86))
    for ex in (-0.2, 0.2):
        for ey in (-0.19, 0.19):
            acc.rod("steel", Vector((x + ex, y + ey, 0.0)), Vector((x + ex, y + ey, 0.43)), 0.011, 8)


def show(objs, flag):
    for ob in objs:
        ob.hide_render = not flag
        ob.hide_viewport = not flag


# ---------- the room: front wall at y = -RAIL_OFF, the room toward +Y ----------
room = Acc()
yw = -RAIL_OFF
room.box("floor", (-ROOM_W / 2, yw, -0.05), (ROOM_W / 2, ROOM_D, 0.0))
room.box("wall", (-ROOM_W / 2, yw - 0.1, 0.0), (ROOM_W / 2, yw, CEIL))
room.box("side", (ROOM_W / 2, yw, 0.0), (ROOM_W / 2 + 0.1, ROOM_D, CEIL))
room.box("side", (-ROOM_W / 2 - 0.1, yw, 0.0), (-ROOM_W / 2, ROOM_D, CEIL))
room.box("ceiling", (-ROOM_W / 2, yw, CEIL), (ROOM_W / 2, ROOM_D, CEIL + 0.1))
room.box("wall", (-ROOM_W / 2, ROOM_D, 0.0), (ROOM_W / 2, ROOM_D + 0.1, CEIL))
for lx in (-2.4, 0.0, 2.4):                                                                       # ceiling lights
    for ly in (1.8, 4.6, 7.4):
        room.box("lamp", (lx - 0.6, ly - 0.3, CEIL - 0.012), (lx + 0.6, ly + 0.3, CEIL - 0.002))
ROOM = room.build("Room")
pel = Acc()
pel.box("wall", (-WALL_W / 2 - 0.1, yw, CEIL - 0.28), (WALL_W / 2 + 0.1, 0.36, CEIL))             # pelmet over the rail
PELMET = pel.build("Pelmet")

COVERED, GC = curtain("Covered", COVER)
STACKED, GS = curtain("Stacked", 100.0)
print("cover fold %.2f%%: %.3f x %.3f, depth %.3f;  stacked %.3f x %.3f;  valley gap %.1f mm" % (
    COVER, GC["width"], GC["height"], GC["depth"], GS["width"], GS["height"], GAP_V * 1000))

# meeting: one long table, eight chairs, people
meet = Acc()
mt_y = 2.6
meet.box("table", (-1.4, mt_y - 0.55, 0.72), (1.4, mt_y + 0.55, 0.75))
for ex in (-1.25, 1.25):
    for ey in (-0.45, 0.45):
        meet.rod("steel", Vector((ex, mt_y + ey, 0.0)), Vector((ex, mt_y + ey, 0.72)), 0.02, 10)
for k, x in enumerate((-0.9, 0.0, 0.9)):
    chair(meet, x, mt_y - 0.95, -1)
    chair(meet, x, mt_y + 0.95, 1)
chair(meet, -1.85, mt_y, 1)
MEETING = meet.build("Meeting")
MEETING += seated(-0.9, mt_y + 0.95, 1, "S1") + seated(0.9, mt_y - 0.95, -1, "S2") + seated(0.0, mt_y + 0.95, 1, "S3")
MEETING += figure(1.9, 1.3, "P1")

# lecture: a lectern in front of the bare wall, rows of chairs facing it
lec = Acc()
lec.box("table", (-0.3, 0.75, 0.0), (0.3, 1.15, 1.08))
lec.box("steel", (-0.32, 0.73, 1.08), (0.32, 1.17, 1.11))
for r in range(4):
    for x in (-2.6, -1.95, -1.3, -0.65, 0.65, 1.3, 1.95, 2.6):
        chair(lec, x, 3.0 + r * 1.0, 1)
LECTURE = lec.build("Lecture")
LECTURE += figure(0.0, 1.45, "Speaker")
for x, r in ((-1.95, 0), (1.3, 0), (-0.65, 1), (1.95, 1), (-1.3, 2), (0.65, 3)):
    LECTURE += seated(x, 3.0 + r * 1.0, 1, "A")

# range: four walls side by side away from the room
RX = 40.0
RANGE_GAP = 1.0
rng = Acc()
RANGE = []
xs = [RX - k * (WALL_W + 0.4 + RANGE_GAP) for k in range(4)]     # seen from the room +X is on the left: covering on the left
for x, f in zip(xs, (COVER, 70.0, HALF, 100.0)):
    rng.box("wall", (x - WALL_W / 2 - 0.2, yw - 0.1, 0.0), (x + WALL_W / 2 + 0.2, yw, CEIL))
    rng.box("wall", (x - WALL_W / 2 - 0.2, yw - 0.1, CEIL), (x + WALL_W / 2 + 0.2, 0.3, CEIL + 0.08))
    objs, g = curtain("Range%.0f" % f, f, ox=x)
    RANGE += objs
    print("range %.1f%%: theta %.1f, %.2f x %.2f" % (f, math.degrees(g["theta"]), g["width"], g["height"]))
rng.box("floor", (min(xs) - 6, yw, -0.05), (max(xs) + 6, 3.0, 0.0))
RANGE += rng.build("RangeWalls")
RANGE_C = (xs[0] + xs[-1]) / 2
RANGE_SPAN = abs(xs[-1] - xs[0]) + WALL_W + 0.8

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


WARM = (1.0, 0.92, 0.82)
ROOM_LIGHTS = [area("Ceil%d%d" % (a, b), (x, y, CEIL - 0.03), (x, y, 0.0), 1.2, 40, WARM)
               for a, x in enumerate((-2.4, 0.0, 2.4)) for b, y in enumerate((1.8, 4.6, 7.4))]
ROOM_LIGHTS.append(area("Wash", (0.0, 1.6, CEIL - 0.1), (0.0, -0.1, 1.4), 4.0, 110, WARM))       # wall washer
RANGE_LIGHTS = [area("RKey", (RANGE_C - 8, 9.0, 6.0), (RANGE_C, 0.0, 1.5), 12.0, 9000, WARM),
                area("RFill", (RANGE_C + 10, 10.0, 3.0), (RANGE_C, 0.0, 1.5), 14.0, 4000)]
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


SHOTS = {
    "hero": (camera("hero", (-2.7, 6.9, 1.5), (0.5, 0.0, 1.3), 24), (1600, 1000)),
    "lecture": (camera("lecture", (-2.6, 9.4, 2.0), (0.6, 0.0, 1.15), 26), (1600, 1000)),
    "range": (camera("range", (RANGE_C, 60.0, 1.55), (RANGE_C, 0.0, 1.55), 50, ortho=RANGE_SPAN), (1600, 250)),
    "detail": (camera("detail", (1.75, 1.35, 2.05), (2.7, 0.0, 2.6), 30), (1600, 1000)),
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
    in_room = name != "range"
    show(ROOM, in_room)
    show(PELMET, name in ("hero", "lecture"))              # the detail looks at the carriers behind it
    show(COVERED, name in ("hero", "detail"))
    show(STACKED, name == "lecture")
    show(MEETING, name == "hero")
    show(LECTURE, name == "lecture")
    show(RANGE, name == "range")
    for li in ROOM_LIGHTS:
        li.hide_render = not in_room
    for li in RANGE_LIGHTS:
        li.hide_render = in_room
    bg.inputs["Strength"].default_value = 0.05 if in_room else 0.35
    scene.view_settings.exposure = {"range": -0.4}.get(name, -0.3)
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.camera = cam
    scene.render.filepath = os.path.join(OUT, "curtain_" + name + ".jpg")
    bpy.ops.render.render(write_still=True)
    print("rendered", scene.render.filepath)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "curtain.blend"))
