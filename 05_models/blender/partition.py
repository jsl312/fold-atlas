"""Fold Atlas - Yoshimura curved partition (felt, grooved, four pieces).

Reads a fold-atlas/1 parameter file, builds the folded partition with real panel
thickness as four equal rectangular pieces joined along vertical seams by a hidden
aluminium tongue and disc magnets inside the panel edge, adds a floor shoe and a top
cap, sets up a simple room and renders stills.

Run:
  blender -b -P partition.py -- <params.json> <output_dir> [samples]
"""
import bpy, bmesh, json, math, os, sys
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
PARAMS = argv[0]
OUT = argv[1]
SAMPLES = int(argv[2]) if len(argv) > 2 else 128
os.makedirs(OUT, exist_ok=True)

with open(PARAMS, encoding="utf-8") as f:
    P = json.load(f)
assert P["schema"] == "fold-atlas/1" and P["pattern"] == "yoshimura"
PIECES = P["build"]["pieces"]
T = P["build"]["thickness"]


# ---------- geometry core: same formulas as the web viewer ----------
def build(p, phi_deg):
    n, m, a = p["n"], p["m"], p["a"]
    b = (a / 2) * math.tan(math.radians(p["alpha_deg"]))
    W = n * a
    Phi = math.radians(phi_deg)
    th = Phi / n
    R = a / (2 * math.sin(th / 2))
    s = (a / 2) * math.tan(th / 4)
    d = math.sqrt(b * b - s * s)
    per = n // PIECES                 # modules per piece; seams are the vertical lines x = k * per * a
    faces, seams = [], []             # faces: (three 2D points, piece index)
    for j in range(m):
        y0, y1 = j * b, (j + 1) * b
        Z = [(i * a / 2, y0 if (i + j) % 2 == 0 else y1) for i in range(2 * n + 1)]
        for t in range(1, 2 * n):
            if t % (2 * per) == 0:    # this panel's apex sits on a seam: the seam cuts it into two halves
                k = t // (2 * per)
                mid = (Z[t][0], Z[t - 1][1])
                faces.append(((Z[t - 1], Z[t], mid), k - 1))
                faces.append(((mid, Z[t], Z[t + 1]), k))
                seams.append((k, Z[t], mid, Z[t + 1]))
            else:
                cx = (Z[t - 1][0] + Z[t][0] + Z[t + 1][0]) / 3
                faces.append(((Z[t - 1], Z[t], Z[t + 1]), min(PIECES - 1, int(cx // (per * a)))))
        faces.append(((Z[0], (0.0, Z[1][1]), Z[1]), 0))
        faces.append(((Z[2 * n], (W, Z[2 * n - 1][1]), Z[2 * n - 1]), PIECES - 1))
    y00 = R * math.cos(Phi / 2)

    def fmap(pt):
        x, j = pt[0], round(pt[1] / b)
        # on odd rows the true vertices sit at half-module x; a whole-module x is the middle of a panel edge
        on_module = abs(x / a - round(x / a)) < 1e-9
        r = R * math.cos(th / 2) if (j % 2 == 1 and on_module) else R
        ph = (x / a - n / 2) * th
        return (r * math.sin(ph), r * math.cos(ph) - y00, j * d)

    return dict(n=n, m=m, a=a, b=b, W=W, R=R, th=th, Phi=Phi, d=d, y00=y00, per=per, faces=faces, seams=seams,
                map=fmap, span=2 * R * math.sin(Phi / 2), rise=R * (1 - math.cos(Phi / 2)), length=m * d)


G = build(P["params"], P["state"]["arch_deg"])
for key in ("span", "rise", "length"):
    if abs(G[key] - P["derived"][key]) > 0.01:
        print("WARNING: %s differs from the web value: %.4f vs %.4f" % (key, G[key], P["derived"][key]))
print("partition: span %.3f  depth %.3f  height %.3f  pieces %d" % (G["span"], G["rise"], G["length"], PIECES))


def wall(q):
    """vault coordinates (x across, y rise, z length) -> standing wall, Blender Z up."""
    return Vector((q[0], q[1] - G["rise"] / 2, q[2]))


AXIS = Vector((0.0, -G["y00"] - G["rise"] / 2, 0.0))      # vertical axis of the arc, in wall coordinates


def outward(nrm, at):
    r = Vector((at.x - AXIS.x, at.y - AXIS.y, 0.0))
    return nrm if nrm.dot(r) > 0 else -nrm


# ---------- scene reset ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def material(name, color, rough, metallic=0.0, sheen=0.0, bump=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")

    def setin(key, val):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = val

    setin("Base Color", (*color, 1.0))
    setin("Roughness", rough)
    setin("Metallic", metallic)
    setin("Sheen Weight", sheen)
    setin("Sheen Roughness", 0.6)
    if bump > 0:
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 900.0
        if "Detail" in noise.inputs:
            noise.inputs["Detail"].default_value = 6.0
        bmp = nt.nodes.new("ShaderNodeBump")
        bmp.inputs["Strength"].default_value = bump
        bmp.inputs["Distance"].default_value = 0.002
        nt.links.new(noise.outputs["Fac"], bmp.inputs["Height"])
        nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


FELT = material("Felt", (0.07, 0.17, 0.24), 0.95, sheen=0.12, bump=0.3)
METAL_LIGHT = material("Tongue", (0.72, 0.73, 0.74), 0.32, metallic=1.0)
MAGNET = material("Magnet", (0.80, 0.80, 0.82), 0.16, metallic=1.0)
METAL = material("Shoe", (0.04, 0.042, 0.045), 0.35, metallic=1.0)
FLOOR = material("Floor", (0.16, 0.155, 0.15), 0.32)
WALLM = material("Wall", (0.22, 0.22, 0.225), 0.9)
FIGURE = material("Figure", (0.42, 0.42, 0.43), 0.85)
STOOL = material("Stool", (0.55, 0.42, 0.27), 0.6)


def add_mesh(name, verts, faces, mat, solid=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    if solid:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    ob.data.materials.append(mat)
    return ob


def prism(verts, faces, p, nrm, lo, hi):
    """append a prism over polygon p, between offsets lo and hi along nrm."""
    i0, k = len(verts), len(p)
    verts += [v + nrm * hi for v in p] + [v + nrm * lo for v in p]
    faces.append(tuple(range(i0, i0 + k)))
    faces.append(tuple(range(i0 + 2 * k - 1, i0 + k - 1, -1)))
    for a_ in range(k):
        b_ = (a_ + 1) % k
        faces.append((i0 + a_, i0 + k + a_, i0 + k + b_, i0 + b_))


# ---------- panels: one triangular prism per panel, grouped into pieces ----------
piece_v = [[] for _ in range(PIECES)]
piece_f = [[] for _ in range(PIECES)]
for f, pc in G["faces"]:
    p = [wall(G["map"](v)) for v in f]
    nrm = (p[1] - p[0]).cross(p[2] - p[0]).normalized()
    c = (p[0] + p[1] + p[2]) / 3
    q = [c + (v - c) * 0.994 for v in p]          # 1 mm hairline at every crease
    prism(piece_v[pc], piece_f[pc], q, nrm, -T / 2, T / 2)
piece_obs = [add_mesh("Piece%d" % (i + 1), piece_v[i], piece_f[i], FELT, solid=True) for i in range(PIECES)]

# ---------- joints: hidden inside the panel edge ----------
strap_v = [[] for _ in range(PIECES)]
strap_f = [[] for _ in range(PIECES)]
# A vertical seam runs through the middle of one panel per band, so the two halves stay coplanar:
# the joint is a flat butt joint, taped on both faces so it cannot fold.
# Nothing shows on either face. Inside the 12 mm edge: a thin aluminium tongue in a slot (keeps the joint
# from hinging) and pairs of disc magnets (pull the pieces together). They are only seen when pieces are apart.
TONGUE_HALF, TONGUE_T, MAG_R = 0.014, 0.002, 0.004
mag_v = [[] for _ in range(PIECES)]
mag_f = [[] for _ in range(PIECES)]


def disc(verts, faces, centre, axis, u, radius, depth, sides=16):
    v = axis.cross(u).normalized()
    ring = [centre + (u * math.cos(2 * math.pi * i / sides) + v * math.sin(2 * math.pi * i / sides)) * radius
            for i in range(sides)]
    prism(verts, faces, ring, axis, -depth, 0.0008)


for k, za, zm, zc in G["seams"]:
    A, Mid, Cc = wall(G["map"](za)), wall(G["map"](zm)), wall(G["map"](zc))
    e = (Mid - A).normalized()
    nrm = outward((Mid - A).cross(Cc - A).normalized(), (A + Mid + Cc) / 3)
    w = e.cross(nrm).normalized()
    if w.dot(Cc - A) < 0:                      # w points from the left piece into the right piece
        w = -w
    a2, b2 = A + (Mid - A) * 0.34, A + (Mid - A) * 0.86
    quad = [a2 - w * TONGUE_HALF, b2 - w * TONGUE_HALF, b2 + w * TONGUE_HALF, a2 + w * TONGUE_HALF]
    prism(strap_v[k - 1], strap_f[k - 1], quad, nrm, -TONGUE_T / 2, TONGUE_T / 2)   # tongue stays in the left piece
    for frac in (0.20, 0.95):
        c = A + (Mid - A) * frac
        disc(mag_v[k - 1], mag_f[k - 1], c, w, e, MAG_R, 0.003)                     # magnet in the left piece's edge
        disc(mag_v[k], mag_f[k], c, -w, e, MAG_R, 0.003)                            # its partner in the right piece
strap_obs = [add_mesh("Tongues%d" % (i + 1), strap_v[i], strap_f[i], METAL_LIGHT, solid=True) for i in range(PIECES - 1)]
mag_obs = [add_mesh("Magnets%d" % (i + 1), mag_v[i], mag_f[i], MAGNET, solid=True) if mag_v[i] else None for i in range(PIECES)]


# ---------- floor shoe and top cap: straight bars that bridge the seams ----------
def bar(name, pts, width, height, z0, mat):
    vs, fs = [], []
    for a_, b_ in zip(pts[:-1], pts[1:]):
        dirv = (b_ - a_).normalized()
        side = Vector((-dirv.y, dirv.x, 0)) * (width / 2)
        box = [Vector((q.x, q.y, z0)) + side * sg for q, sg in ((a_, -1), (b_, -1), (b_, 1), (a_, 1))]
        prism(vs, fs, box, Vector((0, 0, 1)), 0.0, height)
    return add_mesh(name, vs, fs, mat, solid=True)


a = G["a"]
bottom = [wall(G["map"]((k * a, 0.0))) for k in range(G["n"] + 1)]
top = [wall(G["map"]((k * a, G["m"] * G["b"]))) for k in range(G["n"] + 1)]
sw, sh = P["build"]["shoe"]
cw, ch = P["build"]["cap"]
step = G["per"]                                        # modules per piece
cuts = [0] + list(range(step // 2, G["n"], step)) + [G["n"]]   # rail joints sit mid-piece, away from the seams
rails = []
for i0, i1 in zip(cuts[:-1], cuts[1:]):
    inset = lambda pts: [pts[0] + (pts[1] - pts[0]).normalized() * 0.004] + pts[1:-1] + [pts[-1] + (pts[-2] - pts[-1]).normalized() * 0.004]
    rails.append(bar("Shoe", inset(bottom[i0:i1 + 1]), sw, sh, 0.0, METAL))
    rails.append(bar("Cap", inset(top[i0:i1 + 1]), cw, ch, G["length"] - ch * 0.4, METAL))

# ---------- room ----------
add_mesh("Floor", [(-40, -40, 0), (40, -40, 0), (40, 40, 0), (-40, 40, 0)], [(0, 1, 2, 3)], FLOOR)
add_mesh("BackWall", [(-40, 13, 0), (40, 13, 0), (40, 13, 9), (-40, 13, 9)], [(0, 1, 2, 3)], WALLM)
add_mesh("SideWall", [(-14, -40, 0), (-14, 13, 0), (-14, 13, 9), (-14, -40, 9)], [(0, 1, 2, 3)], WALLM)

props = []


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


figure(-0.9, -0.2)
for sx, sy in ((0.5, 0.25), (1.25, -0.25)):
    bpy.ops.mesh.primitive_cylinder_add(radius=0.19, depth=0.44, location=(sx, sy, 0.22), vertices=6)
    bpy.context.object.data.materials.append(STOOL)
    props.append(bpy.context.object)

# ---------- light ----------
world = bpy.data.worlds.new("World")
world.use_nodes = True
bg = next(nd for nd in world.node_tree.nodes if nd.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.75, 0.80, 0.88, 1.0)
bg.inputs["Strength"].default_value = 0.08
scene.world = world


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


# raking key from the side so every facet reads; soft cool fill; rim and back light for the convex side
area("Key", (-8.5, -2.6, 3.4), (0.5, 0.6, 1.0), 2.2, 1500, (1.0, 0.95, 0.88))
area("Fill", (6.0, -7.0, 4.0), (0, 0, 1.0), 7.0, 260, (0.82, 0.9, 1.0))
area("Rim", (3.0, 5.5, 5.0), (0, 0.5, 1.4), 3.0, 300)
area("Back", (-7.5, 5.0, 3.2), (0, 1.0, 1.0), 2.5, 380, (1.0, 0.95, 0.88))
try:
    scene.view_settings.look = "AgX - Medium High Contrast"
except Exception as err:
    print("look not set:", err)


# ---------- cameras ----------
def camera(name, loc, target, lens):
    cam = bpy.data.cameras.new(name)
    cam.lens = lens
    ob = bpy.data.objects.new(name, cam)
    scene.collection.objects.link(ob)
    look_at(ob, loc, target)
    return ob


half = G["span"] / 2
apex_y = G["rise"] / 2
SHOTS = [
    camera("hero", (4.4, -7.4, 1.55), (0.1, 0.15, 0.98), 32),
    camera("top", (6.5, -9.5, 9.0), (0.0, 0.0, 0.7), 42),
    camera("detail", (half + 0.9, -G["rise"] / 2 - 1.6, 0.75), (half - 0.55, -G["rise"] / 2 + 0.55, 0.42), 50),
    camera("joint", (1.15, apex_y + 1.35, 1.38), (0.04, apex_y - 0.02, 1.05), 50),
    camera("pieces", (-4.4, 8.2, 4.4), (0.0, 0.7, 0.9), 34),
]

# ---------- render ----------
scene.render.engine = "CYCLES"
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
scene.render.resolution_x = 1600
scene.render.resolution_y = 1000
scene.render.resolution_percentage = 100
img = scene.render.image_settings
if hasattr(img, "media_type"):
    img.media_type = "IMAGE"
img.file_format = "JPEG"
img.quality = 90


def explode(deg):
    """swing the pieces apart about the arc axis; straps travel with the piece on their left."""
    for i in range(PIECES):
        ang = -math.radians(deg) * (i - (PIECES - 1) / 2)
        mat = Matrix.Translation(AXIS) @ Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation(-AXIS)
        piece_obs[i].matrix_world = mat
        if i < PIECES - 1:
            strap_obs[i].matrix_world = mat
        if mag_obs[i] is not None:
            mag_obs[i].matrix_world = mat


APART = {"pieces": 9.0, "joint": 4.0}
for cam in SHOTS:
    apart = cam.name == "pieces"
    deg = APART.get(cam.name, 0.0)
    explode(deg)
    for ob in props:
        ob.hide_render = deg > 0
    for ob in rails:
        ob.hide_render = deg > 0
    for ob in strap_obs + [m_ for m_ in mag_obs if m_ is not None]:
        ob.hide_render = deg == 0          # inside the panel when the pieces are together
    scene.camera = cam
    scene.render.filepath = os.path.join(OUT, "partition_" + cam.name + ".jpg")
    bpy.ops.render.render(write_still=True)
    print("rendered", scene.render.filepath)

explode(0.0)
for ob in rails + props:
    ob.hide_render = False
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.path.dirname(os.path.abspath(__file__)), "partition.blend"))
