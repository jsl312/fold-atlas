"""Fold Atlas - Kresling pendant (translucent PP tube, 4 aluminium rings, LED in the top ring, 3 wires).

Geometry: foldatlas_core.build_kresling (the same code as the web, Revit and the calc script).
Numbers: 05_models/calc/kresling_pendant.json (run 05_models/calc/kresling_pendant.py first).
Pose: the build bottom ring is the top ring of the lamp, hung at TOP; world z = TOP - build z.
The build closes from its bottom (first="bottom"), so the lamp closes from its top ring downward,
as in Revit (foldatlas_pendant.FIRST).

Run:
  blender -b -P pendant.py -- <output_dir> [samples]
Shots (00_brief/구조_규약.md §7, adapted for a hanging lamp):
  hero    over a cafe table, all layers open, person 1.7 m
  under   from below into the tube: LED, twisted hexagons
  detail  one ring line: scored creases and the aluminium ring
  pieces  the kit laid flat: one PP strip with its crease pattern and the four rings
  range   the four resting lengths side by side (0 / 1 / 2 / 3 layers closed)
"""
import bpy, bmesh, json, math, os, sys
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "05_models", "revit", "FoldAtlas.extension", "lib"))
import foldatlas_core as core

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.join(ROOT, "06_visuals", "pendant")
SAMPLES = int(argv[1]) if len(argv) > 1 else 128
ONLY = argv[2].split(",") if len(argv) > 2 else None
os.makedirs(OUT, exist_ok=True)

C = json.load(open(os.path.join(ROOT, "05_models", "calc", "kresling_pendant.json"), encoding="utf-8"))
P = C["params"]
TOP = C["top"]
CEIL = 4.5                     # canopy hall ceiling (04_patterns/canopy_hall_layout.json)
TABLE = 0.75
RING_H, RING_T = 0.015, 0.003  # aluminium flat bar 15 x 3 mm
WIRE_R = 0.0011
CREASE_R = 0.0007

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def principled(name, color, rough, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    b = next(nd for nd in mat.node_tree.nodes if nd.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    return mat


def pp_material():
    """Thin translucent sheet: a mix of a diffuse-ish principled surface and a translucent BSDF."""
    mat = bpy.data.materials.new("PP")
    mat.use_nodes = True
    nt = mat.node_tree
    out = next(nd for nd in nt.nodes if nd.type == "OUTPUT_MATERIAL")
    b = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (0.93, 0.91, 0.86, 1.0)
    b.inputs["Roughness"].default_value = 0.35
    tr = nt.nodes.new("ShaderNodeBsdfTranslucent")
    tr.inputs["Color"].default_value = (1.0, 0.93, 0.80, 1.0)
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = 0.42
    nt.links.new(b.outputs["BSDF"], mix.inputs[1])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def emission(name, color, strength):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    out = next(nd for nd in nt.nodes if nd.type == "OUTPUT_MATERIAL")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1.0)
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


PP = pp_material()
SCORE = principled("Score", (0.70, 0.67, 0.62), 0.5)
ALU = principled("Aluminium", (0.80, 0.81, 0.82), 0.42, 1.0)
STEEL = principled("Stainless", (0.62, 0.63, 0.64), 0.22, 1.0)
LEDM = emission("LED", (1.0, 0.86, 0.66), 18.0)
HOUSING = principled("Housing", (0.10, 0.10, 0.11), 0.45)
FLOOR = principled("Floor", (0.16, 0.155, 0.15), 0.32)
WALLM = principled("Wall", (0.22, 0.22, 0.225), 0.9)
CEILM = principled("Ceiling", (0.30, 0.30, 0.31), 0.9)
FIGURE = principled("Figure", (0.42, 0.42, 0.43), 0.85)
WOOD = principled("Wood", (0.42, 0.28, 0.16), 0.45)
BLACK = principled("Black steel", (0.05, 0.05, 0.05), 0.4, 0.6)
MAT = principled("Cutting mat", (0.10, 0.11, 0.12), 0.7)
SCORE_FLAT = principled("Score flat", (0.36, 0.34, 0.31), 0.6)


def add_mesh(name, verts, faces, mat, recalc=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    if recalc:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    ob.data.materials.append(mat)
    return ob


def prism(verts, faces, p, nrm, lo_, hi_):
    i0, k = len(verts), len(p)
    verts += [v + nrm * hi_ for v in p] + [v + nrm * lo_ for v in p]
    faces.append(tuple(range(i0, i0 + k)))
    faces.append(tuple(range(i0 + 2 * k - 1, i0 + k - 1, -1)))
    for a_ in range(k):
        b_ = (a_ + 1) % k
        faces.append((i0 + a_, i0 + k + a_, i0 + k + b_, i0 + b_))


def rod(verts, faces, p, q, r, sides=8):
    axis = q - p
    if axis.length < 1e-9:
        return
    ax = axis.normalized()
    u = ax.orthogonal().normalized()
    v = ax.cross(u)
    ring = [p + (u * math.cos(2 * math.pi * i / sides) + v * math.sin(2 * math.pi * i / sides)) * r for i in range(sides)]
    prism(verts, faces, ring, ax, 0.0, axis.length)


def disc(verts, faces, centre, axis, radius, depth, sides=24, start=0.0):
    axis = axis.normalized()
    u = axis.orthogonal().normalized()
    v = axis.cross(u)
    ring = [centre + (u * math.cos(2 * math.pi * i / sides) + v * math.sin(2 * math.pi * i / sides)) * radius for i in range(sides)]
    prism(verts, faces, ring, axis, start, start + depth)


def hex_band(verts, faces, pts, zc, h, t):
    """Flat bar bent into the ring polygon pts (world, all at height zc), inside the skin."""
    n = len(pts)
    c = sum(pts, Vector()) / n
    outer = [Vector((p.x, p.y, 0)) for p in pts]
    cc = Vector((c.x, c.y, 0))
    s_out = 0.997
    s_in = 1.0 - t / ((outer[0] - cc).length) - 0.003
    i0 = len(verts)
    for s in (s_out, s_in):
        for dz in (-h / 2, h / 2):
            for p in outer:
                q = cc + (p - cc) * s
                verts.append(Vector((q.x, q.y, zc + dz)))
    # blocks: 0 outer-low, 1 outer-high, 2 inner-low, 3 inner-high
    B = lambda blk, i: i0 + blk * n + (i % n)
    for i in range(n):
        faces.append((B(0, i), B(0, i + 1), B(1, i + 1), B(1, i)))      # outer face
        faces.append((B(2, i), B(3, i), B(3, i + 1), B(2, i + 1)))      # inner face
        faces.append((B(1, i), B(1, i + 1), B(3, i + 1), B(3, i)))      # top
        faces.append((B(0, i), B(2, i), B(2, i + 1), B(0, i + 1)))      # bottom


def lamp(fold, ox=0.0, oy=0.0, name="Pendant", top=TOP, light=True):
    """One pendant: skin, crease lines, rings, top plate with LED, wires. Returns dict of objects."""
    G = core.build_kresling(P, fold, "bottom")
    d = G["design"]
    n, L, R = d["n"], d["layers"], d["R"]
    z, th = [0.0], [0.0]
    for l in range(L):
        h, ph = core.kresling_layer_state(d, G["layer_f"][l])
        z.append(z[-1] + h)
        th.append(th[-1] + ph)

    def W(q):
        return Vector((q[0] + ox, q[1] + oy, top - q[2]))

    def V(k, i):
        a = 2 * math.pi * i / n + th[k]
        return W((R * math.cos(a), R * math.sin(a), z[k]))

    sv, sf = [], []
    for p0, p1, p2, _ in G["panels"]:
        i0 = len(sv)
        sv += [W(p0), W(p1), W(p2)]
        sf.append((i0, i0 + 1, i0 + 2))
    skin = add_mesh(name + "_skin", sv, sf, PP)
    cv, cf = [], []
    for p, q, kind in G["creases"]:
        if kind in ("side", "diag"):
            rod(cv, cf, W(p), W(q), CREASE_R, 6)
    creases = add_mesh(name + "_creases", cv, cf, SCORE)
    rv, rf = [], []
    for k in range(L + 1):
        pts = [V(k, i) for i in range(n)]
        hex_band(rv, rf, pts, pts[0].z, RING_H, RING_T)
    rings = add_mesh(name + "_rings", rv, rf, ALU)

    # top plate (hexagon, 3 mm, just above the top ring) and LED housing below it
    hv, hf = [], []
    plate = [V(0, i) for i in range(n)]
    pc = sum(plate, Vector()) / n
    prism(hv, hf, [pc + (p - pc) * 0.985 + Vector((0, 0, RING_H / 2)) for p in plate], Vector((0, 0, 1)), 0.0, 0.003)
    disc(hv, hf, pc + Vector((0, 0, RING_H / 2)), Vector((0, 0, -1)), 0.075, 0.045, 40)
    housing = add_mesh(name + "_housing", hv, hf, HOUSING)
    ev, ef = [], []
    disc(ev, ef, pc + Vector((0, 0, RING_H / 2 - 0.045)), Vector((0, 0, -1)), 0.068, 0.002, 40)
    led = add_mesh(name + "_led", ev, ef, LEDM)

    # three wires from alternate corners of the top ring to the ceiling, with a canopy cup on the ceiling
    wv, wf = [], []
    for i in range(0, n, 2):
        p = V(0, i) + Vector((0, 0, RING_H / 2))
        p = pc + (p - pc) * 0.96
        q = Vector((p.x, p.y, CEIL))
        rod(wv, wf, p, q, WIRE_R, 8)
        disc(wv, wf, p + Vector((0, 0, 0.09)), Vector((0, 0, 1)), 0.004, 0.028, 12)       # gripper
    disc(wv, wf, Vector((pc.x, pc.y, CEIL)), Vector((0, 0, -1)), 0.06, 0.025, 32)          # ceiling canopy cup
    wires = add_mesh(name + "_wires", wv, wf, STEEL)

    objs = [skin, creases, rings, housing, led, wires]
    if light:
        li = bpy.data.lights.new(name + "_bulb", "POINT")
        li.energy = 45.0
        li.shadow_soft_size = 0.06
        li.color = (1.0, 0.85, 0.65)
        ob = bpy.data.objects.new(name + "_bulb", li)
        ob.location = pc + Vector((0, 0, RING_H / 2 - 0.07))
        scene.collection.objects.link(ob)
        objs.append(ob)
    return {"objs": objs, "G": G, "V": V, "pc": pc, "length": z[-1], "rings": rings}


def show(objs, flag):
    for ob in objs:
        ob.hide_render = not flag
        ob.hide_viewport = not flag


MAIN = lamp(0.0, name="Pendant")
print("pendant: length %.3f  lowest %.3f" % (MAIN["length"], TOP - MAIN["length"]))

# ---------- room ----------
ROOM = []
ROOM.append(add_mesh("Floor", [(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [(0, 1, 2, 3)], FLOOR))
ROOM.append(add_mesh("BackWall", [(-30, 5, 0), (30, 5, 0), (30, 5, CEIL), (-30, 5, CEIL)], [(0, 1, 2, 3)], WALLM))
CEILING = add_mesh("Ceiling", [(-30, -30, CEIL), (30, -30, CEIL), (30, 30, CEIL), (-30, 30, CEIL)], [(0, 1, 2, 3)], CEILM)
props = []


def add_prim(kind, mat, **kw):
    getattr(bpy.ops.mesh, kind)(**kw)
    ob = bpy.context.object
    ob.data.materials.append(mat)
    props.append(ob)
    return ob


def cafe_table(x, y):
    add_prim("primitive_cylinder_add", WOOD, radius=0.40, depth=0.03, location=(x, y, TABLE - 0.015), vertices=64)
    add_prim("primitive_cylinder_add", BLACK, radius=0.025, depth=TABLE - 0.03, location=(x, y, (TABLE - 0.03) / 2), vertices=16)
    add_prim("primitive_cylinder_add", BLACK, radius=0.22, depth=0.02, location=(x, y, 0.01), vertices=48)


def chair(x, y, rot):
    ob = add_prim("primitive_cube_add", BLACK, location=(x, y, 0.45))
    ob.scale = (0.21, 0.21, 0.015)
    back = add_prim("primitive_cube_add", BLACK, location=(x + 0.2 * math.cos(rot), y + 0.2 * math.sin(rot), 0.68))
    back.scale = (0.02 if abs(math.cos(rot)) > 0.5 else 0.2, 0.2 if abs(math.cos(rot)) > 0.5 else 0.02, 0.22)
    for dx in (-0.18, 0.18):
        for dy in (-0.18, 0.18):
            add_prim("primitive_cylinder_add", BLACK, radius=0.012, depth=0.44, location=(x + dx, y + dy, 0.22), vertices=8)


def figure(x, y):
    parts = [("cyl", 0.075, 0.86, (x - 0.09, y, 0.43)), ("cyl", 0.075, 0.86, (x + 0.09, y, 0.43)),
             ("cyl", 0.17, 0.58, (x, y, 1.15)), ("cyl", 0.05, 0.62, (x - 0.23, y, 1.10)),
             ("cyl", 0.05, 0.62, (x + 0.23, y, 1.10)), ("sph", 0.115, 0.0, (x, y, 1.585))]
    for kind, r, h, loc in parts:
        if kind == "cyl":
            add_prim("primitive_cylinder_add", FIGURE, radius=r, depth=h, location=loc, vertices=24)
        else:
            add_prim("primitive_uv_sphere_add", FIGURE, radius=r, location=loc)
        bpy.ops.object.shade_smooth()


cafe_table(0.0, 0.0)
chair(-0.62, 0.0, math.pi)
chair(0.62, 0.0, 0.0)
figure(-1.2, 0.9)

# ---------- the kit laid flat (pieces) ----------
KIT = []


def flat_kit(ox, oy, zf):
    d = MAIN["G"]["design"]
    n, L, a, b, c = d["n"], d["layers"], d["a"], d["b"], d["c"]
    x = (c * c - b * b + a * a) / (2 * a)          # node (k+1, i+1) seen from (k, i), with (k, i+1) at (a, 0)
    y = math.sqrt(max(0.0, c * c - x * x))
    s = x - a
    node = lambda k, i: Vector((ox + i * a + k * s, oy + k * y, zf))
    sv, sf, cv, cf = [], [], [], []
    for k in range(L):
        for i in range(n):
            for tri in ((node(k, i), node(k, i + 1), node(k + 1, i + 1)), (node(k, i), node(k + 1, i + 1), node(k + 1, i))):
                i0 = len(sv)
                sv += list(tri)
                sf.append((i0, i0 + 1, i0 + 2))
            rod(cv, cf, node(k, i) + Vector((0, 0, 0.0004)), node(k + 1, i) + Vector((0, 0, 0.0004)), 0.002, 6)
            rod(cv, cf, node(k, i) + Vector((0, 0, 0.0004)), node(k + 1, i + 1) + Vector((0, 0, 0.0004)), 0.002, 6)
        rod(cv, cf, node(k, n) + Vector((0, 0, 0.0004)), node(k + 1, n) + Vector((0, 0, 0.0004)), 0.002, 6)
        # glue tab: a narrow strip beyond the last column
        t0, t1 = node(k, n), node(k + 1, n)
        tab = Vector((0.025, 0, 0))
        i0 = len(sv)
        sv += [t0, t0 + tab, t1 + tab, t1]
        sf.append((i0, i0 + 1, i0 + 2, i0 + 3))
    for k in range(1, L):
        rod(cv, cf, node(k, 0) + Vector((0, 0, 0.0004)), node(k, n) + Vector((0, 0, 0.0004)), 0.002, 6)
    KIT.append(add_mesh("Kit_strip", sv, sf, PP))
    KIT.append(add_mesh("Kit_creases", cv, cf, SCORE_FLAT))
    # four rings beside the strip
    rv, rf = [], []
    for j in range(L + 1):
        cx = ox + 0.36 + j * 0.62
        cy = oy - 0.42
        pts = [Vector((cx + d["R"] * math.cos(2 * math.pi * i / n), cy + d["R"] * math.sin(2 * math.pi * i / n), zf)) for i in range(n)]
        hex_band(rv, rf, pts, zf + RING_H / 2, RING_H, RING_T)
    KIT.append(add_mesh("Kit_rings", rv, rf, ALU))
    mv, mf = [], []
    w_ = n * a + L * s + 0.6
    prism(mv, mf, [Vector((ox - 0.25, oy - 0.85, zf)), Vector((ox + w_, oy - 0.85, zf)),
                   Vector((ox + w_, oy + L * y + 0.25, zf)), Vector((ox - 0.25, oy + L * y + 0.25, zf))],
          Vector((0, 0, 1)), -0.004, -0.0003)
    KIT.append(add_mesh("Kit_mat", mv, mf, MAT))
    return (ox + (n * a + L * s) / 2 + 0.1, oy + (L * y - 0.85) / 2, zf), n * a + L * s


KIT_CENTRE, KIT_W = flat_kit(20.0, 0.0, 0.0)
show(KIT, False)

# ---------- range: four lamps at the four resting lengths ----------
RANGE = []
STEP_X = 1.15


def build_range():
    L = P["layers"]
    for k in range(L + 1):
        r = lamp(100.0 * k / L, ox=(k - L / 2) * STEP_X, oy=0.0, name="Step%d" % k)
        RANGE.extend(r["objs"])
        n0 = len(props)
        cafe_table((k - L / 2) * STEP_X, 0.0)
        RANGE.extend(props[n0:])
        del props[n0:]


# ---------- light ----------
world_ = bpy.data.worlds.new("World")
world_.use_nodes = True
bg = next(nd for nd in world_.node_tree.nodes if nd.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.75, 0.80, 0.88, 1.0)
bg.inputs["Strength"].default_value = 0.05
scene.world = world_


def look_at(ob, loc, target):
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def area(name, loc, target, size, watts, color=(1, 1, 1)):
    li = bpy.data.lights.new(name, "AREA")
    li.shape = "SQUARE"
    li.size = size
    li.energy = watts
    li.color = color
    ob = bpy.data.objects.new(name, li)
    scene.collection.objects.link(ob)
    look_at(ob, loc, target)
    return ob


FILL = [area("Fill", (5.0, -6.0, 2.6), (0.0, 0.0, 2.0), 6.0, 120, (0.82, 0.9, 1.0)),
        area("Rim", (-4.5, 3.0, 3.6), (0.0, 0.0, 2.4), 3.0, 140, (1.0, 0.95, 0.88))]
KIT_LIGHT = area("KitTop", (KIT_CENTRE[0] - 1.0, KIT_CENTRE[1] - 1.5, 3.5), KIT_CENTRE, 3.0, 420, (1.0, 0.97, 0.92))
KIT_LIGHT.hide_render = True
try:
    scene.view_settings.look = "AgX - Medium High Contrast"
except Exception as err:
    print("look not set:", err)


def camera(name, loc, target, lens):
    cam = bpy.data.cameras.new(name)
    cam.lens = lens
    ob = bpy.data.objects.new(name, cam)
    scene.collection.objects.link(ob)
    look_at(ob, loc, target)
    return ob


low = TOP - MAIN["length"]
ring1 = MAIN["V"](1, 0)
SHOTS = {
    "hero": camera("hero", (3.0, -4.3, 1.45), (0.0, 0.0, 1.8), 30),
    "under": camera("under", (0.3, -0.4, 0.75), (0.0, 0.0, 2.35), 22),
    "detail": camera("detail", (0.95, -1.0, 2.45), (0.05, -0.05, 2.85), 50),
    "pieces": camera("pieces", (KIT_CENTRE[0], KIT_CENTRE[1] - 1.6, 3.6), KIT_CENTRE, 40),
    "range": camera("range", (0.0, -7.2, 1.9), (0.0, 0.0, 2.25), 35),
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
scene.render.resolution_x = 1600
scene.render.resolution_y = 1000
img = scene.render.image_settings
if hasattr(img, "media_type"):
    img.media_type = "IMAGE"
img.file_format = "JPEG"
img.quality = 90

for name, cam in SHOTS.items():
    if ONLY and name not in ONLY:
        continue
    show(MAIN["objs"], name in ("hero", "under", "detail"))
    show(props, name in ("hero", "under"))
    show(ROOM + [CEILING], name != "pieces")
    show(KIT, name == "pieces")
    KIT_LIGHT.hide_render = name != "pieces"
    for f in FILL:
        f.hide_render = name == "pieces"
    if name == "range":
        if not RANGE:
            build_range()
        show(RANGE, True)
    else:
        show(RANGE, False)
    scene.camera = cam
    scene.render.filepath = os.path.join(OUT, "pendant_" + name + ".jpg")
    bpy.ops.render.render(write_still=True)
    print("rendered", scene.render.filepath)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "pendant.blend"))
