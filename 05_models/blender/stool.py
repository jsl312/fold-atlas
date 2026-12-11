"""Fold Atlas - Kresling stool table (PP skin, 4 plywood rings, plywood top plate with felt, steel core, steel base disc).

Geometry: foldatlas_core.build_kresling (the same code as the web, Revit and the calc script).
Numbers: 05_models/calc/kresling_stool.json (run 05_models/calc/kresling_stool.py first).
Pose: the build is flipped so that the build bottom ring is the top ring of the stool: world z = BASE_T + H - build z.
Build layers close from the build top, which is the world bottom here, so the closed layers sit low and the
top layers are the ones that open first, as in the drawing on the page.

Run:
  blender -b -P stool.py -- <output_dir> [samples] [shots] [resolution %]
Shots (00_brief/구조_규약.md §7, adapted for furniture):
  hero    a gallery corner: stool, plinth with a vase, high table with a person standing at it
  range   the four resting heights side by side (stool, side table, plinth, high table)
  detail  the top plate edge, the top ring and the scored creases
  inside  the skin ghosted: the steel core, the rings and the base disc
  pieces  the kit laid flat: PP strip, four rings, top plate, base disc, three tubes
"""
import bpy, bmesh, json, math, os, sys
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "05_models", "revit", "FoldAtlas.extension", "lib"))
import foldatlas_core as core

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.join(ROOT, "06_visuals", "stool")
SAMPLES = int(argv[1]) if len(argv) > 1 else 128
ONLY = argv[2].split(",") if len(argv) > 2 and argv[2] != "all" else None
RES = int(argv[3]) if len(argv) > 3 else 100
os.makedirs(OUT, exist_ok=True)

C = json.load(open(os.path.join(ROOT, "05_models", "calc", "kresling_stool.json"), encoding="utf-8"))
P = C["params"]
BASE_T, TOP_T = C["plates"]["base"], C["plates"]["top"]
TOP_R = 0.22
BASE_R = 0.25
DISC_T = 0.012
RING_W, RING_T = 0.030, 0.012
FELT_T = 0.003
CREASE_R = 0.0008
CORE = C["core"]["tubes"]          # [(outer diameter, wall)], outer first
SEG = C["core"]["segment"]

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


def pp_material(name, fac, alpha=1.0):
    """1 mm PP sheet: milky and a little translucent. alpha < 1 ghosts it for the inside view."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    out = next(nd for nd in nt.nodes if nd.type == "OUTPUT_MATERIAL")
    b = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (0.90, 0.86, 0.78, 1.0)
    b.inputs["Roughness"].default_value = 0.38
    tr = nt.nodes.new("ShaderNodeBsdfTranslucent")
    tr.inputs["Color"].default_value = (0.95, 0.92, 0.85, 1.0)
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = fac
    nt.links.new(b.outputs["BSDF"], mix.inputs[1])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[2])
    last = mix
    if alpha < 1.0:
        tp = nt.nodes.new("ShaderNodeBsdfTransparent")
        m2 = nt.nodes.new("ShaderNodeMixShader")
        m2.inputs["Fac"].default_value = 1.0 - alpha
        nt.links.new(mix.outputs["Shader"], m2.inputs[1])
        nt.links.new(tp.outputs["BSDF"], m2.inputs[2])
        last = m2
    nt.links.new(last.outputs["Shader"], out.inputs["Surface"])
    return mat


def birch(name):
    """Birch plywood: pale face veneer with a soft stretched grain."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    b = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = 0.5
    coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.0, 14.0, 1.0)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 18.0
    if "Detail" in noise.inputs:
        noise.inputs["Detail"].default_value = 6.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.62, 0.48, 0.32, 1)
    ramp.color_ramp.elements[1].color = (0.80, 0.66, 0.47, 1)
    nt.links.new(coord.outputs["Object"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    return mat


PP = pp_material("PP", 0.30)
PP_GHOST = pp_material("PP ghost", 0.30, alpha=0.22)
SCORE = principled("Score", (0.62, 0.60, 0.56), 0.5)
PLY = birch("Birch plywood")
FELT = principled("Felt", (0.045, 0.045, 0.045), 0.97)
STEEL = principled("Steel powder coat", (0.03, 0.031, 0.033), 0.5, 0.2)
CORE_M = principled("Core steel", (0.55, 0.56, 0.57), 0.3, 1.0)
FLOOR = principled("Floor", (0.16, 0.155, 0.15), 0.32)      # the same dark studio as partition.py and pendant.py
WALLM = principled("Wall", (0.22, 0.22, 0.225), 0.9)
FIGURE = principled("Figure", (0.42, 0.42, 0.43), 0.85)
CERAMIC = principled("Ceramic", (0.70, 0.36, 0.24), 0.35)
CUP = principled("Cup", (0.92, 0.91, 0.88), 0.25)
BOOK = principled("Book", (0.20, 0.32, 0.45), 0.6)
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


def disc(verts, faces, centre, radius, z0, z1, sides=48):
    ring = [Vector((centre.x + radius * math.cos(2 * math.pi * i / sides), centre.y + radius * math.sin(2 * math.pi * i / sides), z0))
            for i in range(sides)]
    prism(verts, faces, ring, Vector((0, 0, 1)), 0.0, z1 - z0)


def pipe(verts, faces, centre, r_out, r_in, z0, z1, sides=32):
    """A tube with wall: outer and inner faces and the two end rings."""
    i0 = len(verts)
    for z in (z0, z1):
        for r in (r_out, r_in):
            for i in range(sides):
                a = 2 * math.pi * i / sides
                verts.append(Vector((centre.x + r * math.cos(a), centre.y + r * math.sin(a), z)))
    B = lambda blk, i: i0 + blk * sides + (i % sides)          # 0 low-out, 1 low-in, 2 high-out, 3 high-in
    for i in range(sides):
        faces.append((B(0, i), B(0, i + 1), B(2, i + 1), B(2, i)))
        faces.append((B(1, i), B(3, i), B(3, i + 1), B(1, i + 1)))
        faces.append((B(2, i), B(2, i + 1), B(3, i + 1), B(3, i)))
        faces.append((B(0, i), B(1, i), B(1, i + 1), B(0, i + 1)))


def flat_ring(verts, faces, pts, zc, h, w):
    """Plywood hexagon ring: the polygon pts (world, at height zc) as the outer edge, radial width w, thickness h."""
    n = len(pts)
    c = sum(pts, Vector()) / n
    cc = Vector((c.x, c.y, 0))
    outer = [Vector((p.x, p.y, 0)) for p in pts]
    s_out = 1.012                  # the plywood edge stands 2-3 mm proud of the skin glued to it
    s_in = 1.0 - w / ((outer[0] - cc).length)
    i0 = len(verts)
    for s in (s_out, s_in):
        for dz in (-h / 2, h / 2):
            for p in outer:
                q = cc + (p - cc) * s
                verts.append(Vector((q.x, q.y, zc + dz)))
    B = lambda blk, i: i0 + blk * n + (i % n)
    for i in range(n):
        faces.append((B(0, i), B(0, i + 1), B(1, i + 1), B(1, i)))
        faces.append((B(2, i), B(3, i), B(3, i + 1), B(2, i + 1)))
        faces.append((B(1, i), B(1, i + 1), B(3, i + 1), B(3, i)))
        faces.append((B(0, i), B(2, i), B(2, i + 1), B(0, i + 1)))


def unit(opened, ox=0.0, oy=0.0, name="Stool", skin_mat=None, turn=0.0):
    """One stool table with `opened` layers open (0 = stool .. 3 = high table)."""
    L = P["layers"]
    G = core.build_kresling(P, 100.0 * (L - opened) / L)
    d = G["design"]
    n, R = d["n"], d["R"]
    z, th = [0.0], [0.0]
    for l in range(L):
        h, ph = core.kresling_layer_state(d, G["layer_f"][l])
        z.append(z[-1] + h)
        th.append(th[-1] + ph)
    H = z[-1]
    ct, st = math.cos(turn), math.sin(turn)

    def W(q):
        x, y = q[0] * ct - q[1] * st, q[0] * st + q[1] * ct
        return Vector((x + ox, y + oy, BASE_T + H - q[2]))

    def V(k, i):
        a = 2 * math.pi * i / n + th[k]
        return W((R * math.cos(a), R * math.sin(a), z[k]))

    objs = []
    sv, sf = [], []
    for p0, p1, p2, _ in G["panels"]:
        i0 = len(sv)
        sv += [W(p0), W(p1), W(p2)]
        sf.append((i0, i0 + 1, i0 + 2))
    skin = add_mesh(name + "_skin", sv, sf, skin_mat or PP)
    objs.append(skin)
    cv, cf = [], []
    for p, q, kind in G["creases"]:
        if kind in ("side", "diag"):
            rod(cv, cf, W(p), W(q), CREASE_R, 6)
    objs.append(add_mesh(name + "_creases", cv, cf, SCORE))
    rv, rf = [], []
    for k in range(L + 1):
        pts = [V(k, i) for i in range(n)]
        flat_ring(rv, rf, pts, pts[0].z, RING_T, RING_W)
    objs.append(add_mesh(name + "_rings", rv, rf, PLY))
    centre = Vector((ox, oy, 0))
    # top plate: hexagon over the top ring, 25 mm plywood with a 3 mm felt face
    top_ring = [V(0, i) for i in range(n)]
    ztop = BASE_T + H
    hexp = [Vector((ox, oy, 0)) + (Vector((p.x, p.y, 0)) - Vector((ox, oy, 0))).normalized() * TOP_R for p in top_ring]
    tv, tf = [], []
    prism(tv, tf, [Vector((p.x, p.y, ztop)) for p in hexp], Vector((0, 0, 1)), 0.0, TOP_T - FELT_T)
    objs.append(add_mesh(name + "_top", tv, tf, PLY))
    fv, ff = [], []
    prism(fv, ff, [Vector((ox + (p.x - ox) * 0.985, oy + (p.y - oy) * 0.985, ztop + TOP_T - FELT_T)) for p in hexp],
          Vector((0, 0, 1)), 0.0, FELT_T)
    objs.append(add_mesh(name + "_felt", fv, ff, FELT))
    # base disc
    bv, bf = [], []
    disc(bv, bf, centre, BASE_R, 0.0, DISC_T, 64)
    objs.append(add_mesh(name + "_base", bv, bf, STEEL))
    # steel core: three nested tubes between the base disc and the top plate
    lo_, hi_ = DISC_T, ztop
    span = hi_ - lo_
    kv, kf = [], []
    (d0, t0), (d1, t1), (d2, t2) = CORE
    pipe(kv, kf, centre, d0 / 2, d0 / 2 - t0, lo_, lo_ + min(SEG, span))
    mid = (lo_ + hi_) / 2
    pipe(kv, kf, centre, d1 / 2, d1 / 2 - t1, max(lo_, mid - SEG / 2), min(hi_, mid + SEG / 2))
    pipe(kv, kf, centre, d2 / 2, d2 / 2 - t2, max(lo_, hi_ - SEG), hi_)
    objs.append(add_mesh(name + "_core", kv, kf, CORE_M))
    return {"objs": objs, "skin": skin, "height": ztop + TOP_T, "V": V}


def show(objs, flag):
    for ob in objs:
        ob.hide_render = not flag
        ob.hide_viewport = not flag


props = []


def add_prim(kind, mat, group, **kw):
    getattr(bpy.ops.mesh, kind)(**kw)
    ob = bpy.context.object
    ob.data.materials.append(mat)
    group.append(ob)
    return ob


def figure(x, y, group):
    parts = [("cyl", 0.075, 0.86, (x - 0.09, y, 0.43)), ("cyl", 0.075, 0.86, (x + 0.09, y, 0.43)),
             ("cyl", 0.17, 0.58, (x, y, 1.15)), ("cyl", 0.05, 0.62, (x - 0.23, y, 1.10)),
             ("cyl", 0.05, 0.62, (x + 0.23, y, 1.10)), ("sph", 0.115, 0.0, (x, y, 1.585))]
    for kind, r, h, loc in parts:
        if kind == "cyl":
            add_prim("primitive_cylinder_add", FIGURE, group, radius=r, depth=h, location=loc, vertices=24)
        else:
            add_prim("primitive_uv_sphere_add", FIGURE, group, radius=r, location=loc)
        bpy.ops.object.shade_smooth()


def vase(x, y, z, group):
    add_prim("primitive_cylinder_add", CERAMIC, group, radius=0.065, depth=0.26, location=(x, y, z + 0.13), vertices=48)
    add_prim("primitive_uv_sphere_add", CERAMIC, group, radius=0.085, location=(x, y, z + 0.10))
    bpy.ops.object.shade_smooth()


def cup(x, y, z, group):
    add_prim("primitive_cylinder_add", CUP, group, radius=0.04, depth=0.10, location=(x, y, z + 0.05), vertices=32)


def book(x, y, z, group):
    ob = add_prim("primitive_cube_add", BOOK, group, location=(x, y, z + 0.015))
    ob.scale = (0.11, 0.08, 0.015)
    ob.rotation_euler = (0, 0, 0.35)


# ---------- room ----------
ROOM = []
ROOM.append(add_mesh("Floor", [(-30, -30, 0), (100, -30, 0), (100, 30, 0), (-30, 30, 0)], [(0, 1, 2, 3)], FLOOR))


def room_corner(cx, cy, back=2.4, side=3.2):
    """A back wall and a side wall around one shot, so every shot sits in the corner of a dark room."""
    ROOM.append(add_mesh("Back%.0f" % cx, [(cx - 4.5, cy + back, 0), (cx + 4.5, cy + back, 0), (cx + 4.5, cy + back, 3.5), (cx - 4.5, cy + back, 3.5)],
                         [(0, 1, 2, 3)], WALLM))
    ROOM.append(add_mesh("Side%.0f" % cx, [(cx - side, cy - 6, 0), (cx - side, cy + back, 0), (cx - side, cy + back, 3.5), (cx - side, cy - 6, 3.5)],
                         [(0, 1, 2, 3)], WALLM))


for cx_ in (0.0, 20.0, 30.0, 40.0):
    room_corner(cx_, 0.0)

# ---------- hero: a gallery corner ----------
HERO = []
for opened, x, y, turn in ((0, -0.80, -0.15, 0.3), (2, 0.05, 0.35, 0.0), (3, 0.90, -0.05, 0.5)):
    u = unit(opened, x, y, "Hero%d" % opened, turn=turn)
    HERO += u["objs"]
    if opened == 2:
        vase(x, y, u["height"], HERO)
    if opened == 3:
        cup(x - 0.06, y - 0.05, u["height"], HERO)
        cup(x + 0.08, y + 0.04, u["height"], HERO)
figure(1.45, 1.15, HERO)
book(-0.80, -0.15, 0.45, HERO)

# ---------- detail and inside: one unit at the plinth height ----------
ONE = unit(1, 20.0, 0.0, "One")
GHOST = unit(2, 30.0, 0.0, "Ghost", skin_mat=PP_GHOST)

# ---------- range: the four heights ----------
RANGE = []
STEP_X = 0.85
for k in range(4):
    RANGE += unit(k, 40.0 + (k - 1.5) * STEP_X, 0.0, "Step%d" % k)["objs"]

# ---------- the kit laid flat ----------
KIT = []


def flat_kit(ox, oy, zf):
    d = ONE_D
    n, L, a, b, c = d["n"], d["layers"], d["a"], d["b"], d["c"]
    x = (c * c - b * b + a * a) / (2 * a)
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
        t0, t1 = node(k, n), node(k + 1, n)
        tab = Vector((0.025, 0, 0))
        i0 = len(sv)
        sv += [t0, t0 + tab, t1 + tab, t1]
        sf.append((i0, i0 + 1, i0 + 2, i0 + 3))
    for k in range(1, L):
        rod(cv, cf, node(k, 0) + Vector((0, 0, 0.0004)), node(k, n) + Vector((0, 0, 0.0004)), 0.002, 6)
    KIT.append(add_mesh("Kit_strip", sv, sf, PP))
    KIT.append(add_mesh("Kit_creases", cv, cf, SCORE_FLAT))
    w_ = n * a + L * s
    # rings, top plate, base disc, tubes in a row below the strip
    rv, rf = [], []
    for j in range(L + 1):
        cx, cy = ox + 0.22 + j * 0.46, oy - 0.36
        pts = [Vector((cx + d["R"] * math.cos(2 * math.pi * i / n), cy + d["R"] * math.sin(2 * math.pi * i / n), zf)) for i in range(n)]
        flat_ring(rv, rf, pts, zf + RING_T / 2, RING_T, RING_W)
    KIT.append(add_mesh("Kit_rings", rv, rf, PLY))
    cx, cy = ox + 0.22 + (L + 1) * 0.46 + 0.05, oy - 0.36
    tv, tf = [], []
    prism(tv, tf, [Vector((cx + TOP_R * math.cos(2 * math.pi * i / n), cy + TOP_R * math.sin(2 * math.pi * i / n), zf)) for i in range(n)],
          Vector((0, 0, 1)), 0.0, TOP_T - FELT_T)
    KIT.append(add_mesh("Kit_top", tv, tf, PLY))
    fv, ff = [], []
    prism(fv, ff, [Vector((cx + 0.985 * TOP_R * math.cos(2 * math.pi * i / n), cy + 0.985 * TOP_R * math.sin(2 * math.pi * i / n), zf + TOP_T - FELT_T)) for i in range(n)],
          Vector((0, 0, 1)), 0.0, FELT_T)
    KIT.append(add_mesh("Kit_felt", fv, ff, FELT))
    bv, bf = [], []
    disc(bv, bf, Vector((cx + 0.55, cy, 0)), BASE_R, zf, zf + DISC_T, 64)
    KIT.append(add_mesh("Kit_base", bv, bf, STEEL))
    kv, kf = [], []
    for j, (dd, t) in enumerate(CORE):
        yy = oy + L * y + 0.12 + j * 0.07
        rod(kv, kf, Vector((ox, yy, zf + dd / 2)), Vector((ox + SEG, yy, zf + dd / 2)), dd / 2, 24)
    KIT.append(add_mesh("Kit_core", kv, kf, CORE_M))
    mv, mf = [], []
    x_end = max(ox + w_ + 0.15, cx + 0.55 + BASE_R + 0.12)
    prism(mv, mf, [Vector((ox - 0.15, oy - 0.68, zf)), Vector((x_end, oy - 0.68, zf)),
                   Vector((x_end, oy + L * y + 0.40, zf)), Vector((ox - 0.15, oy + L * y + 0.40, zf))],
          Vector((0, 0, 1)), -0.004, -0.0003)
    KIT.append(add_mesh("Kit_mat", mv, mf, MAT))
    return Vector(((ox - 0.15 + x_end) / 2, oy + (L * y - 0.28) / 2, zf)), x_end - ox


ONE_D = core.kresling_design(P)
KIT_CENTRE, KIT_W = flat_kit(60.0, 0.0, 0.01)

# ---------- light ----------
world_ = bpy.data.worlds.new("World")
world_.use_nodes = True
bg = next(nd for nd in world_.node_tree.nodes if nd.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.75, 0.80, 0.88, 1.0)
bg.inputs["Strength"].default_value = 0.06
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


# as partition.py at furniture scale: a small raking key from the side so every twisted facet reads and casts a
# shadow, a soft cool fill from the camera side, a rim and a back light to lift the edges off the dark walls
LIGHTS = {}
for key, cx in (("hero", 0.0), ("one", 20.0), ("ghost", 30.0), ("range", 40.0)):
    LIGHTS[key] = [area(key + "_key", (cx - 2.6, -1.1, 1.5), (cx, 0.1, 0.55), 0.7, 260, (1.0, 0.94, 0.86)),
                   area(key + "_fill", (cx + 2.2, -3.2, 1.9), (cx, 0.0, 0.5), 2.5, 55, (0.82, 0.9, 1.0)),
                   area(key + "_rim", (cx + 1.6, 1.9, 2.0), (cx, 0.0, 0.7), 1.0, 110),
                   area(key + "_back", (cx - 1.8, 1.8, 1.3), (cx, 0.0, 0.6), 0.9, 70, (1.0, 0.95, 0.88))]
LIGHTS["kit"] = [area("kit_key", (KIT_CENTRE.x - 2.4, KIT_CENTRE.y - 1.2, 1.6), KIT_CENTRE, 1.2, 420, (1.0, 0.94, 0.86)),
                 area("kit_top", (KIT_CENTRE.x + 0.6, KIT_CENTRE.y - 0.8, 3.2), KIT_CENTRE, 3.0, 260, (0.85, 0.9, 1.0))]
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


top_one = BASE_T + C["stops"][1]["tube"]
SHOTS = {
    "hero": (camera("hero", (1.25, -2.55, 0.95), (0.05, 0.15, 0.55), 32), "hero"),
    "range": (camera("range", (40.6, -3.1, 0.85), (40.0, 0.0, 0.52), 40), "range"),
    "detail": (camera("detail", (20.75, -0.85, top_one + 0.15), (20.0, 0.0, top_one - 0.22), 50), "one"),
    "inside": (camera("inside", (30.9, -1.7, 1.15), (30.0, 0.0, 0.45), 40), "ghost"),
    "pieces": (camera("pieces", (KIT_CENTRE.x, KIT_CENTRE.y - 1.6, 4.3), KIT_CENTRE, 40), "kit"),
}
GROUPS = {"hero": HERO, "one": ONE["objs"], "ghost": GHOST["objs"], "range": RANGE, "kit": KIT}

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
scene.render.resolution_percentage = RES
img = scene.render.image_settings
if hasattr(img, "media_type"):
    img.media_type = "IMAGE"
img.file_format = "JPEG"
img.quality = 90

for name, (cam, group) in SHOTS.items():
    if ONLY and name not in ONLY:
        continue
    for g, objs in GROUPS.items():
        show(objs, g == group)
    for g, ls in LIGHTS.items():
        for li in ls:
            li.hide_render = g != group
    scene.camera = cam
    scene.render.filepath = os.path.join(OUT, "stool_" + name + ".jpg")
    bpy.ops.render.render(write_still=True)
    print("rendered", scene.render.filepath)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "stool.blend"))
