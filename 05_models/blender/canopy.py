"""Fold Atlas - Yoshimura ceiling canopy (9 mm felt, two pieces, six edge wires), bulging down like a sail.

Geometry: foldatlas_core.build_partition (the same code as the web, Revit and the calc script).
Numbers: 05_models/calc/yoshimura_canopy.json (run 05_models/calc/yoshimura_canopy.py first).
Pose: core.canopy_world. The two long edges are hung highest, the crown line hangs lowest.

Run:
  blender -b -P canopy.py -- <output_dir> [samples] [arch_deg]
Shots (00_brief/구조_규약.md §7): hero, top, detail, pieces, range
"""
import bpy, bmesh, json, math, os, sys
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "05_models", "revit", "FoldAtlas.extension", "lib"))
import foldatlas_core as core

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.join(ROOT, "06_visuals", "canopy")
SAMPLES = int(argv[1]) if len(argv) > 1 else 96
ARCH = float(argv[2]) if len(argv) > 2 else 120.0
os.makedirs(OUT, exist_ok=True)

C = json.load(open(os.path.join(ROOT, "05_models", "calc", "yoshimura_canopy.json"), encoding="utf-8"))
P = C["params"]
T = C["thickness_mm"] / 1000.0
CEIL = C["ceiling"]
EDGE = C["edge_height"]                          # the two hung edges; the grooves set the arch
WIRE_R = 0.0011                                  # drawn a little thicker than 1.5 mm so it reads in the image
lo, hi = 90.0, C["arch"]                         # range shot: grooves cut for 90 and for 120 degrees

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def material(name, color, rough, metallic=0.0, sheen=0.0, bump=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    for k, v in (("Base Color", (*color, 1.0)), ("Roughness", rough), ("Metallic", metallic),
                 ("Sheen Weight", sheen), ("Sheen Roughness", 0.6)):
        if k in bsdf.inputs:
            bsdf.inputs[k].default_value = v
    if bump > 0:
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 900.0
        bmp = nt.nodes.new("ShaderNodeBump")
        bmp.inputs["Strength"].default_value = bump
        bmp.inputs["Distance"].default_value = 0.002
        nt.links.new(noise.outputs["Fac"], bmp.inputs["Height"])
        nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


FELT = material("Felt", (0.07, 0.17, 0.24), 0.95, sheen=0.12, bump=0.3)       # same studio felt as the partition
ALU = material("Aluminium", (0.72, 0.73, 0.74), 0.32, metallic=1.0)
STEEL = material("Stainless", (0.62, 0.63, 0.64), 0.22, metallic=1.0)
MAGNET = material("Magnet", (0.80, 0.80, 0.82), 0.16, metallic=1.0)
FLOOR = material("Floor", (0.16, 0.155, 0.15), 0.32)
WALLM = material("Wall", (0.22, 0.22, 0.225), 0.9)
CEILM = material("Ceiling", (0.30, 0.30, 0.31), 0.9)
FIGURE = material("Figure", (0.42, 0.42, 0.43), 0.85)
SOFA = material("Sofa", (0.55, 0.42, 0.27), 0.7)


def add_mesh(name, verts, faces, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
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


def disc(verts, faces, centre, axis, radius, depth, sides=20, start=0.0):
    axis = axis.normalized()
    u = axis.orthogonal().normalized()
    v = axis.cross(u)
    ring = [centre + (u * math.cos(2 * math.pi * i / sides) + v * math.sin(2 * math.pi * i / sides)) * radius for i in range(sides)]
    prism(verts, faces, ring, axis, start, start + depth)


def canopy(arch, dx=0.0, name="Canopy", hardware=True):
    """Build one canopy hung by its two long edges at EDGE, bulging down. Returns dict of objects."""
    G = core.build_partition(P, arch, 2)
    w0 = core.canopy_world(G, EDGE)

    def world(q):        # core -> world (x across, y length, z up): edges on top, crown lowest
        x, y, z = w0(q)
        return Vector((x + dx, y, z))

    pv, pf = [[], []], [[], []]
    seam = {}
    for p0, p1, p2, pc in G["panels"]:
        p = [world(q) for q in (p0, p1, p2)]
        nrm = (p[1] - p[0]).cross(p[2] - p[0]).normalized()
        c = (p[0] + p[1] + p[2]) / 3
        prism(pv[pc], pf[pc], [c + (v - c) * 0.992 for v in p], nrm, -T / 2, T / 2)   # hairline at each crease
        for q in (p0, p1, p2):
            if abs(q[0]) < 1e-9:
                seam[round(q[2], 6)] = q
    pieces = [add_mesh("%s_piece%d" % (name, i + 1), pv[i], pf[i], FELT) for i in range(2)]
    out = {"G": G, "pieces": pieces, "world": world, "wires": [], "plates": [], "visible_hw": [], "magnets": []}
    if not hardware:
        return out

    wv, wf, hv, hf, tv, tf = [], [], [], [], [], []
    for j, top, up in core.canopy_hangers(G, P, T, EDGE):
        top = Vector((top[0] + dx, top[1], top[2]))
        up = Vector(up)
        base = top - up * (T / 2)
        anchor = Vector((top.x, top.y, CEIL))
        wdir = anchor - top
        disc(wv, wf, top, wdir, WIRE_R, wdir.length - 0.004, sides=10)                       # wire
        disc(hv, hf, top, up, 0.007, 0.002)                                                    # small washer where the wire leaves the felt
        g = top + wdir.normalized() * 0.12
        disc(hv, hf, g, wdir, 0.0045, 0.032, sides=14)                                         # gripper
        disc(hv, hf, anchor, Vector((0, 0, -1)), 0.022, 0.006)                                 # ceiling anchor
        # hidden T-plate in the middle of the felt: flange 60 x 40 mm, 2 mm, plus a stem up to the washer
        t1 = Vector((0, 1, 0))
        t2 = up.cross(t1).normalized()
        flange = [base + t2 * sx_ * 0.03 + t1 * sy_ * 0.02 for sx_, sy_ in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        prism(tv, tf, flange, up, -0.001, 0.001)
        stem = [base + t2 * sx_ * 0.004 + t1 * sy_ * 0.012 for sx_, sy_ in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        prism(tv, tf, stem, up, 0.001, T / 2 - 0.0005)
    out["wires"].append(add_mesh(name + "_wires", wv, wf, STEEL))
    out["visible_hw"].append(add_mesh(name + "_grippers", hv, hf, STEEL))
    out["plates"].append(add_mesh(name + "_tplates", tv, tf, ALU))

    # magnets along the seam on the lowest line (pairs, one in each piece's edge)
    mv, mf = [[], []], [[], []]
    zs = sorted(seam)
    for k in range(1, len(zs) - 1, 2):
        c = world(seam[zs[k]])
        for i, sgn in ((0, -1), (1, 1)):
            disc(mv[i], mf[i], c, Vector((sgn, 0, 0)), 0.004, 0.003, start=-0.003)
    out["magnets"] = [add_mesh("%s_magnets%d" % (name, i + 1), mv[i], mf[i], MAGNET) for i in range(2)]
    return out

MAIN = canopy(ARCH, 0.0, "Canopy")
G = MAIN["G"]
print("canopy: arch %.0f  span %.3f  depth %.3f  length %.3f  lowest %.3f" % (
    ARCH, G["span"], G["depth"], G["height"], EDGE - G["depth"]))

# ---------- room ----------
ROOM = []
ROOM.append(add_mesh("Floor", [(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [(0, 1, 2, 3)], FLOOR))
ROOM.append(add_mesh("BackWall", [(-30, 6, 0), (30, 6, 0), (30, 6, CEIL), (-30, 6, CEIL)], [(0, 1, 2, 3)], WALLM))
CEILING = add_mesh("Ceiling", [(-30, -30, CEIL), (30, -30, CEIL), (30, 30, CEIL), (-30, 30, CEIL)], [(0, 1, 2, 3)], CEILM)
props = []


def box(name, mat, cx, cy, cz, sx, sy, sz):
    bpy.ops.mesh.primitive_cube_add(location=(cx, cy, cz))
    ob = bpy.context.object
    ob.scale = (sx / 2, sy / 2, sz / 2)
    ob.data.materials.append(mat)
    props.append(ob)
    return ob


def figure(x, y):
    parts = [("cyl", 0.075, 0.86, (x - 0.09, y, 0.43)), ("cyl", 0.075, 0.86, (x + 0.09, y, 0.43)),
             ("cyl", 0.17, 0.58, (x, y, 1.15)), ("cyl", 0.05, 0.62, (x - 0.23, y, 1.10)),
             ("cyl", 0.05, 0.62, (x + 0.23, y, 1.10)), ("sph", 0.115, 0.0, (x, y, 1.585))]
    for kind, r, h, loc in parts:
        if kind == "cyl":
            bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=loc, vertices=24)
        else:
            bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc)
        bpy.context.object.data.materials.append(FIGURE)
        bpy.ops.object.shade_smooth()
        props.append(bpy.context.object)


# two low sofas facing each other under the canopy, one standing person for scale
box("SofaA", SOFA, -1.0, 0.0, 0.21, 0.85, 2.0, 0.42)
box("SofaB", SOFA, 1.0, 0.0, 0.21, 0.85, 2.0, 0.42)
box("Table", WALLM, 0.0, 0.0, 0.2, 0.7, 1.0, 0.4)
figure(2.2, -1.1)

# ---------- light ----------
world_ = bpy.data.worlds.new("World")
world_.use_nodes = True
bg = next(nd for nd in world_.node_tree.nodes if nd.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.75, 0.80, 0.88, 1.0)
bg.inputs["Strength"].default_value = 0.10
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


# raking key from low on one side so the underside facets read; a bounce from the floor; a soft top light
area("Key", (-7.5, -3.0, 1.6), (0.0, 0.3, 3.2), 2.4, 650, (1.0, 0.95, 0.88))
area("Floor bounce", (0.0, 0.0, 0.3), (0.0, 0.0, 3.0), 5.0, 70, (1.0, 0.93, 0.85))
area("Fill", (6.0, -6.5, 2.4), (0.0, 0.0, 3.0), 6.0, 140, (0.82, 0.9, 1.0))
area("Side", (5.5, 4.0, 1.2), (0.0, 0.0, 3.6), 3.0, 160, (1.0, 0.96, 0.9))
ABOVE = area("Above", (-3.0, -2.0, 7.5), (0.0, 0.0, 3.6), 5.0, 520, (1.0, 0.97, 0.92))   # only when the ceiling is off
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


d_row = G["height"] / P["m"]
edge_pt = MAIN["world"]((-G["span"] / 2, -G["depth"] / 2, core.canopy_rows(P["m"])[0] * d_row))
SHOTS = {
    "hero": camera("hero", (4.6, -5.6, 1.45), (0.0, 0.2, 3.35), 24),
    "top": camera("top", (5.2, -6.8, 8.6), (0.0, 0.0, 3.6), 38),
    "detail": camera("detail", (edge_pt.x + 0.35, edge_pt.y - 0.9, edge_pt.z - 0.32), (edge_pt.x, edge_pt.y, edge_pt.z + 0.05), 45),
    "pieces": camera("pieces", (2.8, -4.9, 7.4), (0.15, 0.0, 3.7), 34),
    "range": camera("range", (0.0, -13.0, 2.4), (0.0, 0.0, 3.4), 32),
}

scene.render.engine = "CYCLES"
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
scene.render.resolution_x = 1600
scene.render.resolution_y = 1000
img = scene.render.image_settings
if hasattr(img, "media_type"):
    img.media_type = "IMAGE"
img.file_format = "JPEG"
img.quality = 90

RANGE = []


def show(objs, flag):
    for ob in objs:
        ob.hide_render = not flag
        ob.hide_viewport = not flag


main_all = MAIN["pieces"] + MAIN["wires"] + MAIN["visible_hw"] + MAIN["plates"] + MAIN["magnets"]
for name, cam in SHOTS.items():
    show(main_all, True)
    show(MAIN["plates"] + MAIN["magnets"], False)          # inside the felt
    show(props, name in ("hero", "detail"))
    show([CEILING], name in ("hero", "detail", "range"))
    ABOVE.hide_render = name not in ("top", "pieces")
    for ob in MAIN["pieces"] + MAIN["plates"] + MAIN["magnets"]:
        ob.location = (0, 0, 0)
    if name == "pieces":
        # pull the two pieces apart at the seam on the lowest line: the T-plates stay with piece 1 and the magnets show in both edges
        show(MAIN["wires"] + MAIN["visible_hw"], False)
        show(MAIN["plates"] + MAIN["magnets"], True)
        MAIN["pieces"][1].location = (0.32, 0, 0.0)
        MAIN["magnets"][1].location = (0.32, 0, 0.0)
    if name == "range":
        show(main_all, False)
        if not RANGE:
            RANGE.extend([canopy(lo, -2.6, "Range90"), canopy(hi, 2.6, "Range120")])
        for r in RANGE:
            show(r["pieces"] + r["wires"] + r["visible_hw"], True)
            show(r["plates"] + r["magnets"], False)
    else:
        for r in RANGE:
            show(r["pieces"] + r["wires"] + r["visible_hw"] + r["plates"] + r["magnets"], False)
    scene.camera = cam
    scene.render.filepath = os.path.join(OUT, "canopy_" + name + ".jpg")
    bpy.ops.render.render(write_still=True)
    print("rendered", scene.render.filepath)

for ob in MAIN["pieces"] + MAIN["magnets"]:
    ob.location = (0, 0, 0)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "canopy.blend"))
