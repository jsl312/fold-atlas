"""Fold Atlas - Kirigami entrance facade: 13 cut polycarbonate panels (and a short one over the door) between
full-height fins, covering the entrance wall of a two-storey building.

Geometry: foldatlas_core.build_kirigami (the same code as the web and the calc script).
Numbers and control rules: 05_models/calc/kirigami_louver.py (run it first; this script imports it).
Pose: core (x, y outward, z up) -> world (ox - x, -y, base + z). The outside is world -Y, the top edge of every slat
leans in (+Y). Each panel's BOTTOM bar is fixed at its base; the top bar rises with the fold.

Run:
  blender -b -P louver.py -- <output_dir> [samples] [shot,shot]
Shots:
  hero    the entrance by day in the "door" pattern: panels open toward the door, the top edges draw a V
  modes   three facades in elevation: winter 09:00 sun tracking (19°), summer (45° all day), wave pattern
  inside  the double-height lobby on a winter afternoon, heating mode (all 45°): sun comes in between the slats
  detail  a fin with two neighbouring panels at different heights, the fixed bottom bars and rising top bars
  night   the wave pattern in the evening, lit from the lobby behind
  pieces  one panel's parts on a cutting table: the cut sheet, two bars, seven cables
"""
import bpy, json, math, os, sys
from mathutils import Vector

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "05_models", "revit", "FoldAtlas.extension", "lib"))
sys.path.insert(0, os.path.join(ROOT, "05_models", "calc"))
import foldatlas_core as core
import kirigami_louver as KL

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.join(ROOT, "06_visuals", "louver")
SAMPLES = int(argv[1]) if len(argv) > 1 else 128
ONLY = argv[2].split(",") if len(argv) > 2 else None
os.makedirs(OUT, exist_ok=True)

P = KL.P
PITCH, COLS, STOREY, BASE = KL.PITCH, KL.COLS, KL.STOREY, KL.BASE
FLAT_H = P["m"] * P["w"]                        # 2.10: a closed panel covers its glass band
HALF = COLS * PITCH / 2.0                       # 4.41
FIN_T = 0.04
FIN_Y0, FIN_Y1 = -0.10, 0.20
SPAN_Y0 = 0.20                                  # spandrel face
GLASS_Y = 0.32
FIN_TOP = 6.50
PARAPET = KL.PARAPET
PC_T = 0.0015
CABLE_R = 0.0015
TIER_BASE = [BASE, STOREY + BASE]               # 0.10, 3.40
GLASS = [(0.0, BASE + FLAT_H), (TIER_BASE[1], TIER_BASE[1] + FLAT_H)]   # glass bands behind the closed panels
EDGE = HALF + FIN_T / 2                         # outer face of the end fins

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
    "pc": principled("Polycarbonate", (0.90, 0.90, 0.88), 0.32, 0.0, **{"Subsurface Weight": 0.25, "Coat Weight": 0.3}),
    "score": principled("Score", (0.55, 0.55, 0.53), 0.5),
    "cut": principled("Cut", (0.06, 0.06, 0.07), 0.6),
    "alu": principled("Aluminium", (0.80, 0.81, 0.82), 0.38, 1.0),
    "fin": principled("Fin", (0.70, 0.71, 0.72), 0.42, 1.0),
    "dark": principled("Anodised", (0.16, 0.16, 0.17), 0.4, 1.0),
    "steel": principled("Stainless", (0.66, 0.67, 0.68), 0.22, 1.0),
    "wall": principled("Facade", (0.07, 0.068, 0.066), 0.8),
    "glass": None,                                 # thin glass, made below: sun passes straight through
    "mull": principled("Mullion", (0.10, 0.10, 0.11), 0.45, 0.6),
    "inwall": principled("Inner wall", (0.80, 0.79, 0.76), 0.9),
    "floor": principled("Lobby floor", (0.46, 0.40, 0.33), 0.45),
    "ground": principled("Paving", (0.32, 0.32, 0.31), 0.8),
    "figure": principled("Figure", (0.42, 0.42, 0.43), 0.85),
    "wood": principled("Oak", (0.45, 0.30, 0.17), 0.5),
    "mat": principled("Cutting mat", (0.05, 0.055, 0.06), 0.7),
    "back": principled("Backing", (0.06, 0.06, 0.06), 0.9),
}


def thin_glass():
    """Refractive glass stops the direct sun in Cycles; a thin pane is a transparent BSDF with a faint reflection."""
    mat = bpy.data.materials.new("Glass")
    mat.use_nodes = True
    nt = mat.node_tree
    for nd in list(nt.nodes):
        if nd.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(nd)
    out = next(nd for nd in nt.nodes if nd.type == "OUTPUT_MATERIAL")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (0.88, 0.92, 0.93, 1)
    gl = nt.nodes.new("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.03
    fr = nt.nodes.new("ShaderNodeFresnel")
    fr.inputs["IOR"].default_value = 1.5
    weak = nt.nodes.new("ShaderNodeMath")                 # a quarter of the Fresnel: no white sheet at grazing views
    weak.operation = "MULTIPLY"
    weak.inputs[1].default_value = 0.25
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fr.outputs["Fac"], weak.inputs[0])
    nt.links.new(weak.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(gl.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


MATS["glass"] = thin_glass()


class Acc:
    """Collects quads and boxes per material and turns them into one object each."""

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

    def build(self, name, thick=None):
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
            objs.append(ob)
        return objs


def panel(acc, fold, ox, base, m=None):
    """One sheet with its fold lines, cables, fixed bottom bar, rising top bar and sliders, centred at x = ox."""
    pp = dict(P, m=m or P["m"])
    G = core.build_kirigami(pp, fold)
    H = G["height"]

    def W(q):
        return Vector((ox - q[0], -q[1], base + q[2]))

    for i in range(0, len(G["panels"]), 2):
        A, B, Cc, _ = G["panels"][i]
        D = G["panels"][i + 1][2]
        acc.quad("pc", [W(A), W(B), W(Cc), W(D)])
    for p, q, kind in G["creases"]:
        if kind in ("mountain", "valley"):
            a, b = W(p), W(q)
            off = (b - a).cross(Vector((1, 0, 0))).normalized() * 0.0008
            acc.rod("score", a + off, b + off, 0.0006, 5)
    half_bar = PITCH / 2 - FIN_T / 2
    for k in range(P["n"] + 1):
        x = ox - (-P["n"] * G["lx"] / 2.0 + k * G["lx"])
        acc.rod("steel", Vector((x, 0, base - 0.02)), Vector((x, 0, base + H + 0.02)), CABLE_R, 8)
        acc.box("dark", (x - 0.012, -0.016, base - 0.004), (x + 0.012, 0.016, base + 0.012))          # sliders
        acc.box("dark", (x - 0.012, -0.016, base + H - 0.012), (x + 0.012, 0.016, base + H + 0.004))
    acc.box("alu", (ox - half_bar, -0.012, base - 0.04), (ox + half_bar, 0.012, base))                  # fixed bottom bar
    acc.box("alu", (ox - half_bar, -0.012, base + H), (ox + half_bar, 0.012, base + H + 0.04))          # rising top bar
    return H


def theta_fold(theta_deg):
    return 100.0 * theta_deg / P["theta_max_deg"]


def facade(name, ox, fold_of):
    """The skin of one building: fins, 13 panels and the short door panel. fold_of(col, tier) -> fold %."""
    acc = Acc()
    for c in range(COLS + 1):                                                    # full-height fins
        x = ox + (c - COLS / 2.0) * PITCH
        acc.box("fin", (x - FIN_T / 2, FIN_Y0, 0.0), (x + FIN_T / 2, FIN_Y1, FIN_TOP))
        for z in (3.16, FIN_TOP - 0.16):                                         # motor covers at the fin heads
            acc.box("dark", (x - FIN_T / 2 - 0.002, FIN_Y0 - 0.002, z), (x + FIN_T / 2 + 0.002, FIN_Y0 + 0.05, z + 0.14))
    tops = {}
    for t in range(2):
        for c in range(COLS):
            cx = ox + (c - (COLS - 1) / 2.0) * PITCH
            f = fold_of(c, t)
            if t == 0 and c == KL.DOOR_COL:
                tops[(c, t)] = KL.DOOR_BASE + panel(acc, f, cx, KL.DOOR_BASE, KL.DOOR_PANEL_M)
            else:
                tops[(c, t)] = TIER_BASE[t] + panel(acc, f, cx, TIER_BASE[t])
    return acc.build(name, {"pc": PC_T}), tops


def building(name, ox, lobby=False):
    """Two-storey front: dark frame and spandrels, glass bands behind the skin, the entrance door."""
    acc = Acc()
    x0, x1 = ox - EDGE, ox + EDGE
    for s in (-1, 1):                                                             # side returns framing the skin
        xa = ox + s * EDGE
        acc.box("wall", (min(xa, xa + s * 0.45), FIN_Y0 - 0.08, 0.0), (max(xa, xa + s * 0.45), 10.0, PARAPET))
    acc.box("wall", (x0, FIN_Y0 - 0.08, FIN_TOP), (x1, 10.0, PARAPET))           # parapet cap over the fins
    for z0, z1 in ((GLASS[0][1], GLASS[1][0]), (GLASS[1][1], FIN_TOP)):          # spandrels
        acc.box("wall", (x0, SPAN_Y0, z0), (x1, GLASS_Y + 0.15, z1))
    for z0, z1 in GLASS:
        acc.quad("glass", [(x0, GLASS_Y, z0), (x1, GLASS_Y, z0), (x1, GLASS_Y, z1), (x0, GLASS_Y, z1)])
        for c in range(COLS + 1):
            x = ox + (c - COLS / 2.0) * PITCH
            acc.box("mull", (x - 0.03, GLASS_Y - 0.04, z0), (x + 0.03, GLASS_Y + 0.08, z1))
        acc.box("mull", (x0, GLASS_Y - 0.04, z0), (x1, GLASS_Y + 0.08, z0 + 0.05))
        acc.box("mull", (x0, GLASS_Y - 0.04, z1 - 0.05), (x1, GLASS_Y + 0.08, z1))
    dx = ox + (KL.DOOR_COL - (COLS - 1) / 2.0) * PITCH                           # the door: frame, pull bars
    acc.box("mull", (dx - 0.58, GLASS_Y - 0.06, 0.0), (dx - 0.52, GLASS_Y + 0.08, KL.DOOR_HEAD))
    acc.box("mull", (dx + 0.52, GLASS_Y - 0.06, 0.0), (dx + 0.58, GLASS_Y + 0.08, KL.DOOR_HEAD))
    acc.box("mull", (dx - 0.03, GLASS_Y - 0.06, 0.0), (dx + 0.03, GLASS_Y + 0.08, KL.DOOR_HEAD))
    acc.box("mull", (dx - 0.58, GLASS_Y - 0.06, KL.DOOR_HEAD - 0.06), (dx + 0.58, GLASS_Y + 0.08, KL.DOOR_HEAD))
    for s in (-1, 1):
        acc.box("alu", (dx + s * 0.09 - 0.012, GLASS_Y - 0.10, 0.85), (dx + s * 0.09 + 0.012, GLASS_Y - 0.07, 1.75))
    acc.box("wall", (dx - 0.62, FIN_Y0 - 0.30, KL.DOOR_HEAD), (dx + 0.62, SPAN_Y0, KL.DOOR_BASE - 0.04))   # door lintel
    if lobby:                                                                     # double-height lobby behind the glass
        y1 = 9.0
        acc.box("floor", (x0, GLASS_Y, -0.05), (x1, y1, 0.0))
        acc.box("inwall", (x0, y1, 0.0), (x1, y1 + 0.1, FIN_TOP))
        acc.box("inwall", (x0 - 0.1, GLASS_Y, 0.0), (x0, y1, FIN_TOP))
        acc.box("inwall", (x1, GLASS_Y, 0.0), (x1 + 0.1, y1, FIN_TOP))
        acc.box("inwall", (x0, GLASS_Y, FIN_TOP), (x1, y1, FIN_TOP + 0.1))
        acc.box("inwall", (x0, GLASS_Y + 0.15, GLASS[0][1]), (x1, GLASS_Y + 0.17, GLASS[1][0]))   # inner face of the band
        acc.box("inwall", (x0, GLASS_Y + 0.15, GLASS[1][1]), (x1, GLASS_Y + 0.17, FIN_TOP))
        acc.box("wood", (ox + 1.2, 6.2, 0.0), (ox + 3.6, 6.9, 1.05))             # reception desk
        acc.box("wood", (ox - 3.6, 3.0, 0.0), (ox - 1.6, 3.45, 0.45))            # benches
        acc.box("wood", (ox - 3.6, 5.0, 0.0), (ox - 1.6, 5.45, 0.45))
    else:
        acc.box("back", (x0, 3.0, 0.0), (x1, 3.05, FIN_TOP))
    return acc.build(name)


def figure(x, y, name="Person"):
    parts = [("cyl", 0.075, 0.86, (x - 0.09, y, 0.43)), ("cyl", 0.075, 0.86, (x + 0.09, y, 0.43)),
             ("cyl", 0.17, 0.58, (x, y, 1.15)), ("cyl", 0.05, 0.62, (x - 0.23, y, 1.10)),
             ("cyl", 0.05, 0.62, (x + 0.23, y, 1.10)), ("sph", 0.115, 0.0, (x, y, 1.585))]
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


def show(objs, flag):
    for ob in objs:
        ob.hide_render = not flag
        ob.hide_viewport = not flag


# ---------- the main building and its three skins ----------
door_mode = lambda c, t: KL.pattern_fold("door", c, t)
wave_mode = lambda c, t: KL.pattern_fold("wave", c, t)
heat_mode = lambda c, t: 100.0
BLD = building("Building", 0.0, lobby=True)
SKIN_DOOR, TOPS = facade("SkinDoor", 0.0, door_mode)
SKIN_WAVE, _ = facade("SkinWave", 0.0, wave_mode)
SKIN_HEAT, _ = facade("SkinHeat", 0.0, heat_mode)
print("door pattern top bars:", ", ".join("%d/%d %.2f" % (c, t, z) for (c, t), z in sorted(TOPS.items())))
GROUND_OB = Acc()
GROUND_OB.quad("ground", [(-60, -60, 0), (60, -60, 0), (60, 12, 0), (-60, 12, 0)])
GROUND_OB = GROUND_OB.build("Ground")
PEOPLE = figure(-0.55, -2.4, "P1") + figure(1.9, -3.4, "P2")
INSIDE_PEOPLE = figure(-1.0, 4.2, "P3")

# ---------- modes: three buildings in elevation ----------
winter_9 = next(r for r in KL.report()["day"]["남향"]["동지"] if r["hour"] == 9.0)["theta"]
MODES = []
for i, fn in enumerate((lambda c, t: theta_fold(winter_9), lambda c, t: 100.0, wave_mode)):
    ox = 40.0 + (i - 1) * 11.5
    MODES += building("ModeB%d" % i, ox)
    MODES += facade("ModeS%d" % i, ox, fn)[0]
print("modes: winter 09:00 slat %.1f deg" % winter_9)

# ---------- pieces: one panel's flat sheet with its cuts and folds, two bars, cables ----------
KIT = []


def flat_kit(ox, oy, zf):
    n, m, w, l = P["n"], P["m"], P["w"], P["l"]
    gap = KL.LIGAMENT / 2.0
    X = lambda k: ox + k * l
    Y = lambda r: oy + r * w
    acc = Acc()
    acc.quad("pc", [(X(0), Y(0), zf), (X(n), Y(0), zf), (X(n), Y(m), zf), (X(0), Y(m), zf)])
    z = zf + PC_T / 2 + 0.0003
    for r in range(1, m):
        stops = [0] + [k for k in range(1, n) if (r - 1 + k) % 2 == 0] + [n]
        for a, b in zip(stops[:-1], stops[1:]):
            acc.rod("cut", Vector((X(a) + (gap if a > 0 else 0), Y(r), z)), Vector((X(b) - (gap if b < n else 0), Y(r), z)), 0.0007, 5)
    for j in range(m):
        for k in range(1, n):
            acc.rod("score", Vector((X(k), Y(j) + 0.002, z)), Vector((X(k), Y(j + 1) - 0.002, z)), 0.0006, 5)
    for t in range(2):                                                                     # two bars
        acc.box("alu", (X(0) - 0.01, Y(m) + 0.12 + t * 0.08, zf), (X(n) + 0.01, Y(m) + 0.16 + t * 0.08, zf + 0.02))
    for t in range(P["n"] + 1):                                                            # cables laid straight
        acc.rod("steel", Vector((X(0) - 0.30 - t * 0.025, Y(0), zf + 0.002)), Vector((X(0) - 0.30 - t * 0.025, Y(m) + 0.6, zf + 0.002)), CABLE_R, 6)
    acc.box("mat", (X(0) - 0.45, Y(0) - 0.15, zf - 0.02), (X(n) + 0.25, Y(m) + 0.45, zf - 0.001))
    KIT.extend(acc.build("Kit", {"pc": PC_T}))
    centre = Vector(((X(0) - 0.45 + X(n) + 0.25) / 2, (Y(0) - 0.15 + Y(m) + 0.45) / 2, zf))
    pivot = bpy.data.objects.new("KitPivot", None)
    scene.collection.objects.link(pivot)
    pivot.location = centre
    bpy.context.view_layer.update()            # matrix_world is stale until the view layer updates
    for ob in KIT:
        ob.parent = pivot
        ob.matrix_parent_inverse = pivot.matrix_world.inverted()
    pivot.rotation_euler = (0.0, 0.0, math.pi / 2)
    return tuple(centre)


KIT_CENTRE = flat_kit(80.0, 0.0, 0.0)

# ---------- light ----------
world_ = bpy.data.worlds.new("World")
world_.use_nodes = True
bg = next(nd for nd in world_.node_tree.nodes if nd.type == "BACKGROUND")
scene.world = world_


def sun(name, elevation, azimuth, strength):
    """Sun shining onto the facade from outside (world -Y); azimuth measured from the facade normal, + toward +X (east)."""
    li = bpy.data.lights.new(name, "SUN")
    li.energy = strength
    li.angle = math.radians(0.6)
    ob = bpy.data.objects.new(name, li)
    scene.collection.objects.link(ob)
    e, a = math.radians(elevation), math.radians(azimuth)
    to_sun = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    ob.rotation_euler = (-to_sun).to_track_quat("-Z", "Y").to_euler()
    return ob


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


SUN_DAY = sun("SunDay", 40.0, -30.0, 4.5)
w14 = next(r for r in KL.report()["day"]["남향"]["동지"] if r["hour"] == 14.0)
SUN_WINTER = sun("SunWinter14", w14["alt"], -w14["az"], 5.0)        # west of south = -X seen from outside
WARM = (1.0, 0.78, 0.55)
LOBBY_LIGHTS = [area("Lobby%d" % i, (x, 4.5, 6.3), (x, 4.5, 0.0), 2.5, 900, WARM) for i, x in enumerate((-2.6, 0.0, 2.6))]
LOBBY_LIGHTS += [area("Upper%d" % i, (x, 2.0, 5.0), (x, 0.3, 4.4), 2.0, 500, WARM) for i, x in enumerate((-2.6, 0.0, 2.6))]
KIT_L = area("KitTop", (KIT_CENTRE[0] - 1.0, KIT_CENTRE[1] - 1.5, 3.5), KIT_CENTRE, 3.0, 220)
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
    "hero": (camera("hero", (-7.2, -11.5, 1.6), (0.3, 0.0, 3.1), 30), (1600, 1000)),
    "modes": (camera("modes", (40.0, -60.0, 3.5), (40.0, 0.0, 3.5), 50, ortho=35.5), (1600, 640)),
    "inside": (camera("inside", (3.6, 8.4, 1.6), (-0.6, 0.4, 2.9), 18), (1600, 1000)),
    "detail": (camera("detail", (-0.9, -1.9, 2.3), (-1.89, 0.0, 2.75), 32), (1600, 1000)),
    "night": (camera("night", (2.4, -13.0, 1.7), (0.0, 0.0, 3.3), 32), (1600, 1000)),
    "pieces": (camera("pieces", (KIT_CENTRE[0], KIT_CENTRE[1] - 1.1, 3.4), KIT_CENTRE, 32), (1600, 1000)),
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
    main = name in ("hero", "inside", "detail", "night")
    show(BLD, main)
    show(SKIN_DOOR, name in ("hero", "detail"))
    show(SKIN_WAVE, name == "night")
    show(SKIN_HEAT, name == "inside")
    show(PEOPLE, name in ("hero", "night"))
    show(INSIDE_PEOPLE, name == "inside")
    show(MODES, name == "modes")
    show(GROUND_OB, name != "pieces")
    show(KIT, name == "pieces")
    KIT_L.hide_render = name != "pieces"
    for li in LOBBY_LIGHTS:
        li.hide_render = name != "night"
    SUN_DAY.hide_render = name not in ("hero", "modes", "detail")
    SUN_WINTER.hide_render = name != "inside"
    night = name == "night"
    bg.inputs["Color"].default_value = (0.05, 0.07, 0.13, 1.0) if night else (0.62, 0.72, 0.88, 1.0)
    bg.inputs["Strength"].default_value = {"pieces": 0.25, "inside": 0.6, "night": 0.35}.get(name, 0.55)
    scene.view_settings.exposure = {"inside": 1.1, "night": 0.4}.get(name, 0.0)
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.camera = cam
    scene.render.filepath = os.path.join(OUT, "louver_" + name + ".jpg")
    bpy.ops.render.render(write_still=True)
    print("rendered", scene.render.filepath)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "louver.blend"))
