"""Gallery lounge, plan 2 (02_research/갤러리_라운지_공간안.md): one storey, 30 x 20 m.

A tall entrance hall (6.9 m, the louver's height) on the south-west, a large hall with a 4.5 m ceiling (the height
the canopy and pendants were designed for), a listening room with a 3.0 m ceiling (the curtain wall's height).
The seven Fold Atlas elements are appended unchanged from their own .blend files and set apart as objects, each with
open floor round it; the ordinary furniture (Poly Haven CC0, 05_models/downloads/polyhaven/) is kept to a few pieces.
No people.

Plan coordinates: x east, y north, metres. The building occupies x 0..30, y 0..20; walls stand outside it.

Run:
  blender -b -P gallery.py -- out_dir [shot,shot,...] [samples]
Saves gallery.blend next to this script.
"""
import bpy, bmesh, math, os, sys, glob
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
PH = os.path.join(ROOT, "05_models", "downloads", "polyhaven")
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if len(argv) > 0 and argv[0] != "-" else os.path.join(ROOT, "06_visuals", "gallery")
ALL = ["street", "entrance", "hall", "canopy", "lounge", "bar", "reading", "shelf", "listening", "evening"]
SHOTS = argv[1].split(",") if len(argv) > 1 and argv[1] not in ("", "all") else ALL
SAMPLES = int(argv[2]) if len(argv) > 2 else 384
RES = float(argv[3]) if len(argv) > 3 else 1.0
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

W, D = 30.0, 20.0          # footprint
HH = 4.5                   # hall ceiling (canopy and pendant design height)
HE = 6.9                   # entrance hall (louver height)
HL = 3.0                   # listening room (curtain wall height)
EX, EY = 8.8, 8.0          # entrance hall extent
LX0, LY0 = 23.4, 13.4      # listening room south-west corner
T = 0.3                    # outer wall
ROOF = 0.35


def col(name):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c


C_SHELL, C_FURN, C_EL, C_LIGHT = col("Shell"), col("Furniture"), col("Elements"), col("Lights")


# ---------- materials ----------
def lin(hexs):
    h = hexs.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def material(name, color, rough=0.8, metallic=0.0, emit=0.0, transmission=0.0, ior=1.45, noise=0.0,
             noise_scale=40.0, bump=0.05):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    b = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    c = lin(color)
    b.inputs["Base Color"].default_value = (*c, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    b.inputs["IOR"].default_value = ior
    if transmission:
        b.inputs["Transmission Weight"].default_value = transmission
    if emit:
        b.inputs["Emission Color"].default_value = (*c, 1)
        b.inputs["Emission Strength"].default_value = emit
    if noise:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = noise_scale
        nz.inputs["Detail"].default_value = 8
        mix = nt.nodes.new("ShaderNodeMixRGB")
        mix.blend_type = "MULTIPLY"
        mix.inputs["Fac"].default_value = noise
        mix.inputs["Color1"].default_value = (*c, 1)
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        nt.links.new(nz.outputs["Fac"], mix.inputs["Color2"])
        nt.links.new(mix.outputs["Color"], b.inputs["Base Color"])
        if bump:
            bp = nt.nodes.new("ShaderNodeBump")
            bp.inputs["Strength"].default_value = bump
            nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
            nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return mat


def concrete_floor():
    """Light polished concrete in 3 m pours: soft mottling, faint saw cuts, a little gloss variation."""
    mat = material("Polished concrete", "#C4C0B8", 0.3)
    nt = mat.node_tree
    b = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.6
    nz.inputs["Detail"].default_value = 10
    nz.inputs["Roughness"].default_value = 0.6
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*[v * 0.82 for v in lin("#C4C0B8")], 1)
    ramp.color_ramp.elements[1].color = (*lin("#CFCBC3"), 1)
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Brick Width"].default_value = 3.0
    br.inputs["Row Height"].default_value = 3.0
    br.inputs["Mortar Size"].default_value = 0.004
    br.offset = 0.0
    br.inputs["Color1"].default_value = (1, 1, 1, 1)
    br.inputs["Color2"].default_value = (1, 1, 1, 1)
    br.inputs["Mortar"].default_value = (0.55, 0.55, 0.55, 1)
    mix = nt.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs["Fac"].default_value = 1.0
    rr = nt.nodes.new("ShaderNodeMapRange")
    rr.inputs["To Min"].default_value = 0.22
    rr.inputs["To Max"].default_value = 0.42
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], br.inputs["Vector"])
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mix.inputs["Color1"])
    nt.links.new(br.outputs["Color"], mix.inputs["Color2"])
    nt.links.new(mix.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(nz.outputs["Fac"], rr.inputs["Value"])
    nt.links.new(rr.outputs["Result"], b.inputs["Roughness"])
    return mat


M = {
    "concrete": concrete_floor(),
    "wall": material("Plaster", "#EEECE7", 0.92, noise=0.04, noise_scale=6, bump=0.02),
    "ceiling": material("Ceiling", "#F3F2EF", 0.95),
    "facade": material("Facade", "#4A4946", 0.7, noise=0.12, noise_scale=2),
    "frame": material("Window frame", "#232425", 0.35, metallic=0.8),
    "glass": material("Glass", "#EEF3F4", 0.0, transmission=1.0, ior=1.5),
    "steel": material("Black steel", "#1C1D1E", 0.4, metallic=1.0),
    "oak": material("Oak", "#B48A5E", 0.42, noise=0.15, noise_scale=25, bump=0.02),
    "stone": material("Stone top", "#E2DED6", 0.22, noise=0.15, noise_scale=60, bump=0.0),
    "paving": material("Paving", "#A29D95", 0.85, noise=0.3, noise_scale=2),
    "asphalt": material("Asphalt", "#3A3B3D", 0.9, noise=0.3, noise_scale=12),
    "rug": material("Wool rug", "#BDB3A3", 1.0, noise=0.2, noise_scale=180),
    "white": material("White lacquer", "#ECEAE5", 0.35),
    "planter": material("Planter", "#5A5853", 0.6),
}


# ---------- mesh helpers ----------
def box(name, mat, lo, hi, coll=None, rot=0.0, pivot=(0, 0, 0)):
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.materials.append(M[mat] if isinstance(mat, str) else mat)
    if rot:
        p = Vector(pivot)
        me.transform(Matrix.Translation(p) @ Matrix.Rotation(math.radians(rot), 4, "Z") @ Matrix.Translation(-p))
    ob = bpy.data.objects.new(name, me)
    (coll or C_SHELL).objects.link(ob)
    return ob


def cyl(name, mat, p, q, r, coll=None, n=16):
    p, q = Vector(p), Vector(q)
    d = q - p
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=r, radius2=r, depth=d.length)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M[mat] if isinstance(mat, str) else mat)
    ob = bpy.data.objects.new(name, me)
    (coll or C_SHELL).objects.link(ob)
    ob.matrix_world = Matrix.Translation((p + q) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
    return ob


def wall(name, axis, c0, c1, u0, u1, z0, z1, openings=(), mat="wall", out_mat=None, out_side=0, mull=1.5):
    """Wall c0..c1 thick, running u0..u1, z0..z1, with framed glass openings (ua, ub, za, zb).
    axis 'x': runs along x, thickness in y. out_side +1/-1: the c1/c0 face is outside and gets out_mat cladding."""
    def bx(n, m, ua, ub, za, zb, ca, cb):
        if ub - ua < 1e-4 or zb - za < 1e-4:
            return
        if axis == "x":
            box(n, m, (ua, ca, za), (ub, cb, zb))
        else:
            box(n, m, (ca, ua, za), (cb, ub, zb))
    ops = sorted(openings)
    cuts = sorted({u0, u1} | {a for o in ops for a in o[:2]})

    def solid(n, m, ca, cb):
        for ua, ub in zip(cuts, cuts[1:]):
            mid = (ua + ub) / 2
            holes = sorted((za, zb) for (oa, ob, za, zb) in ops if oa < mid < ob)
            z = z0
            for za, zb in holes:
                bx(n, m, ua, ub, z, za, ca, cb)
                z = max(z, zb)
            bx(n, m, ua, ub, z, z1, ca, cb)
    solid(name, mat, c0, c1)
    if out_mat:
        solid(name + "_clad", out_mat, *((c1, c1 + 0.03) if out_side > 0 else (c0 - 0.03, c0)))
    cm = (c0 + c1) / 2 + (0.08 * out_side)
    for (ua, ub, za, zb) in ops:
        f = 0.05
        bx(name + "_frame", "frame", ua, ub, za, za + f, cm - 0.03, cm + 0.03)
        bx(name + "_frame", "frame", ua, ub, zb - f, zb, cm - 0.03, cm + 0.03)
        bx(name + "_frame", "frame", ua, ua + f, za, zb, cm - 0.03, cm + 0.03)
        bx(name + "_frame", "frame", ub - f, ub, za, zb, cm - 0.03, cm + 0.03)
        n = max(1, round((ub - ua) / mull))
        for k in range(1, n):
            uk = ua + (ub - ua) * k / n
            bx(name + "_frame", "frame", uk - 0.025, uk + 0.025, za, zb, cm - 0.03, cm + 0.03)
        bx(name + "_glass", "glass", ua + f, ub - f, za + f, zb - f, cm - 0.004, cm + 0.004)


# ---------- shell ----------
box("Street", "asphalt", (-60, -60, -0.06), (80, -10.0, -0.04))
box("Pavement", "paving", (-60, -10.0, -0.06), (80, 60, -0.02))
box("Kerb", "paving", (-60, -10.1, -0.06), (80, -9.9, 0.03))
box("Floor", "concrete", (0, 0, -0.06), (W, D, 0.0))

# roofs: the hall with two skylight slots, the taller entrance hall, the listening room's lower ceiling
SKY = [(11.0, 23.0, 9.9, 10.7), (11.0, 23.0, 15.3, 16.1)]
def roof_hall(z0, z1, mat, name):
    # rectangle x 0..W, y 0..D minus the entrance hall and the skylight slots
    xs = sorted({0.0, EX, W} | {s[0] for s in SKY} | {s[1] for s in SKY})
    ys = sorted({0.0, EY, D} | {s[2] for s in SKY} | {s[3] for s in SKY})
    for xa, xb in zip(xs, xs[1:]):
        for ya, yb in zip(ys, ys[1:]):
            cx, cy = (xa + xb) / 2, (ya + yb) / 2
            if cx < EX and cy < EY:
                continue
            if any(s[0] < cx < s[1] and s[2] < cy < s[3] for s in SKY):
                continue
            box(name, mat, (xa, ya, z0), (xb, yb, z1))
roof_hall(HH, HH + 0.02, "ceiling", "Ceiling")
roof_hall(HH + 0.02, HH + ROOF, "facade", "Roof")
for (x0, x1, y0, y1) in SKY:                     # skylight wells and glass
    box("SkyWell", "wall", (x0, y0 - 0.02, HH), (x1, y0, HH + ROOF))
    box("SkyWell", "wall", (x0, y1, HH), (x1, y1 + 0.02, HH + ROOF))
    box("SkyGlass", "glass", (x0, y0, HH + ROOF - 0.01), (x1, y1, HH + ROOF))
box("EntryCeiling", "ceiling", (0, 0, HE), (EX, EY, HE + 0.02))
box("EntryRoof", "facade", (-T, -0.1, HE + 0.02), (EX + T, EY + T, HE + ROOF))
box("Parapet", "facade", (-T, -0.1, HH + ROOF), (W + T, 0.0, HH + ROOF + 0.25))

# outer walls (glass at y 0.32 under the louver)
GY = 0.32
WIN = (0.0, 3.9)
wall("WallS", "x", 0.0, T, EX, W + T, 0.0, HH + ROOF + 0.25,
     [(10.2, 21.8, 0.0, 3.8), (23.6, 29.2, 0.6, 3.4)], out_mat="facade", out_side=-1, mull=1.95)
box("WallS_west", "facade", (-T, -0.1, 0.0), (0.0, GY, HE + ROOF))
box("WallS_pier", "facade", (EX, -0.1, 0.0), (EX + 0.25, GY, HE + ROOF))
wall("WallW_entry", "y", -T, 0.0, 0.0, EY, 0.0, HE + ROOF, out_mat="facade", out_side=-1)
wall("WallW", "y", -T, 0.0, EY, D, 0.0, HH + ROOF, [(14.0, 19.0, 0.9, 2.6)], out_mat="facade", out_side=-1)
wall("WallE", "y", W, W + T, 0.0, D, 0.0, HH + ROOF, [(1.4, 8.2, 0.6, 3.4)], out_mat="facade", out_side=1)
wall("WallN", "x", D, D + T, -T, W + T, 0.0, HH + ROOF, out_mat="facade", out_side=1)
box("BackDoor", "white", (11.5, D - 0.03, 0.0), (12.5, D, 2.4))
# entrance hall walls above the hall roof
box("EntryUpperE", "facade", (EX, 0.0, HH + ROOF), (EX + T, EY + T, HE + ROOF))
box("EntryUpperN", "facade", (0.0, EY, HH + ROOF), (EX + T, EY + T, HE + ROOF))
box("EntryUpperE_in", "wall", (EX - 0.02, 0.0, HH), (EX, EY, HE))
box("EntryUpperN_in", "wall", (0.0, EY - 0.02, HH), (EX, EY, HE))
# atrium curtain wall behind the louver
for k in range(9):
    x = EX * k / 8
    box("CW_mullion", "frame", (x - 0.03, GY - 0.05, 0.0), (x + 0.03, GY + 0.10, HE))
for z in (0.0, 3.45, HE - 0.05):
    box("CW_transom", "frame", (0.0, GY - 0.05, z), (EX, GY + 0.10, z + 0.06))
box("CW_glass", "glass", (0.0, GY - 0.004, 0.06), (EX, GY + 0.004, HE - 0.05))
box("Entry_canopy", "frame", (5.6, -1.3, 2.95), (8.4, GY, 3.03))

# listening room: solid west wall, glass front, 3.0 m ceiling with a bulkhead above the glass
box("Listen_W", "wall", (LX0 - 0.15, LY0, 0.0), (LX0, D, HH))
box("Listen_ceiling", "ceiling", (LX0, LY0, HL), (W, D, HL + 0.04))
box("Listen_bulkhead", "wall", (LX0 - 0.15, LY0 - 0.15, HL), (W, LY0, HH))
for k in range(7):
    x = LX0 + (W - LX0) * k / 6
    box("Listen_mullion", "frame", (x - 0.02, LY0 - 0.08, 0.0), (x + 0.02, LY0 - 0.04, HL))
box("Listen_head", "frame", (LX0, LY0 - 0.08, HL - 0.05), (W, LY0 - 0.04, HL))
box("Listen_glass", "glass", (LX0, LY0 - 0.064, 0.0), (W, LY0 - 0.056, HL - 0.05))
box("Listen_floor", "rug", (LX0, LY0, 0.0), (W, D, 0.012))


# ---------- light ----------
def area(name, loc, size, energy, sy=None, color="#FFF2E2"):
    li = bpy.data.lights.new(name, "AREA")
    li.shape = "RECTANGLE"
    li.size, li.size_y = size, sy or size
    li.energy = energy
    li.color = lin(color)
    ob = bpy.data.objects.new(name, li)
    C_LIGHT.objects.link(ob)
    ob.location = loc
    return ob


def spot(name, loc, target, energy, angle=28, color="#FFE9CF"):
    li = bpy.data.lights.new(name, "SPOT")
    li.energy = energy
    li.spot_size = math.radians(angle)
    li.spot_blend = 0.6
    li.shadow_soft_size = 0.05
    li.color = lin(color)
    ob = bpy.data.objects.new(name, li)
    C_LIGHT.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cyl("SpotBody", "steel", loc, Vector(loc) + (Vector(target) - Vector(loc)).normalized() * 0.16, 0.04, coll=C_LIGHT)
    return ob


# soft general light in the hall (fixtures hidden: lights are invisible to the camera)
for x in (11.5, 16.5, 21.5, 26.5):
    for y in (3.0, 8.0, 12.8, 18.0):
        if x > LX0 and y > LY0:
            continue
        area("HallFill", (x, y, HH - 0.05), 1.2, 55)
for x, y in ((3.0, 11.5), (3.0, 16.5), (6.5, 14.0)):
    area("ReadFill", (x, y, HH - 0.05), 1.2, 50)
area("EntryFill", (4.4, 4.0, HE - 0.05), 3.0, 180)
area("ListenFill", (26.7, 16.7, HL - 0.03), 2.4, 130, sy=2.4)
# track rails with spots on the elements
for y in (6.0, 9.0, 17.8):
    box("Track", "steel", (9.5, y - 0.02, HH - 0.05), (25.5, y + 0.02, HH - 0.01), coll=C_LIGHT)
SPOTS = [((15.5, 9.0, HH - 0.1), (15.5, 12.5, 3.2), 140),      # canopy
         ((19.2, 6.0, HH - 0.1), (21.0, 6.0, 0.5), 220),        # stool tables
         ((13.4, 9.0, HH - 0.1), (10.9, 14.0, 1.1), 220),      # partition, convex face
         ((17.9, 17.8, HH - 0.1), (17.9, 19.8, 0.6), 220),      # fold shelf
         ((26.7, 17.8, HH - 0.1), (27.0, 4.75, 1.1), 0)]        # placeholder (bar uses its pendants)
for i, (p, q, e) in enumerate(SPOTS):
    if e:
        spot("Spot%d" % i, p, q, e)
spot("ListenSpotA", (25.0, 17.0, HL - 0.05), (25.0, 19.9, 1.5), 90, 40)
spot("ListenSpotB", (28.4, 17.0, HL - 0.05), (28.4, 19.9, 1.5), 90, 40)

sun = bpy.data.lights.new("Sun", "SUN")
sun.energy, sun.angle, sun.color = 4.0, math.radians(1.0), lin("#FFEFD8")
SUN = bpy.data.objects.new("Sun", sun)
C_LIGHT.objects.link(SUN)
SUN.rotation_euler = (math.radians(57), 0, math.radians(-20))

world = bpy.data.worlds.new("World")
world.use_nodes = True
wn = world.node_tree
bg = next(nd for nd in wn.nodes if nd.type == "BACKGROUND")
env = wn.nodes.new("ShaderNodeTexEnvironment")
env.image = bpy.data.images.load(os.path.join(ROOT, "05_models", "assets", "hdri", "symmetrical_garden_02_2k.hdr"))
mp = wn.nodes.new("ShaderNodeMapping")
tc = wn.nodes.new("ShaderNodeTexCoord")
mp.inputs["Rotation"].default_value = (0, 0, math.radians(120))
wn.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
wn.links.new(mp.outputs["Vector"], env.inputs["Vector"])
wn.links.new(env.outputs["Color"], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 1.0
scene.world = world


# ---------- Poly Haven furniture (collection instances; front faces local -y) ----------
ASSET = {}


def asset(aid):
    if aid in ASSET:
        return ASSET[aid]
    d = os.path.join(PH, aid)
    path = glob.glob(os.path.join(d, "*.blend"))[0]
    before = set(bpy.data.images)
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.collections = [c for c in src.collections if c == aid]
    c = dst.collections[0]
    for ob in list(c.all_objects):
        if "stash" in ob.name or ob.name.startswith("wdg_"):
            for cc in [c] + list(c.children_recursive):
                if ob.name in cc.objects:
                    cc.objects.unlink(ob)
    for img in set(bpy.data.images) - before:
        if img.filepath and not os.path.isfile(bpy.path.abspath(img.filepath)):
            cand = glob.glob(os.path.join(d, "**", os.path.basename(img.filepath)), recursive=True)
            if cand:
                img.filepath = cand[0]
    ASSET[aid] = c
    return c


def put(aid, x, y, face=0.0, z=0.0, s=1.0):
    """face: degrees the front turns from south (-y): 0 south, 90 east, 180 north, -90 west."""
    ob = bpy.data.objects.new(aid, None)
    ob.instance_type = "COLLECTION"
    ob.instance_collection = asset(aid)
    ob.location = (x, y, z)
    ob.rotation_euler = (0, 0, math.radians(face))
    ob.scale = (s, s, s)
    C_FURN.objects.link(ob)
    return ob


def table(name, x, y, sx, sy, h, top="oak"):
    t = 0.04
    box(name, top, (x - sx / 2, y - sy / 2, h - t), (x + sx / 2, y + sy / 2, h), coll=C_FURN)
    for dx in (-1, 1):                              # two slab legs, set in from the ends
        px = x + dx * (sx / 2 - 0.35)
        box(name + "_leg", top, (px - 0.02, y - sy / 2 + 0.12, 0), (px + 0.02, y + sy / 2 - 0.12, h - t), coll=C_FURN)


# entrance hall: one long bench, one tree
table("EntryBench", 4.4, 5.6, 3.2, 0.45, 0.44)
box("Planter", "planter", (0.9, 6.2, 0), (2.1, 7.4, 0.5), coll=C_FURN)
put("pachira_aquatica_01", 1.5, 6.8, 30, z=0.45, s=1.5)

# canopy island: a 3.6 m oak table and eight chairs
table("CanopyTable", 15.5, 12.5, 3.6, 1.1, 0.75)
for k in range(4):
    x = 14.1 + k * 0.93
    put("dining_chair_02", x, 11.72, 180)
    put("dining_chair_02", x, 13.28, 0)
put("ceramic_vase_03", 15.1, 12.55, 0, z=0.75)

# lounge island: rug, two sofas facing each other, a lounge chair, an ordinary side table beside a stool table
box("Rug", "rug", (18.0, 3.75, 0), (24.0, 8.25, 0.012), coll=C_FURN)
put("sofa_02", 21.0, 8.05, 0, s=1.15)
put("sofa_02", 21.0, 3.95, 180, s=1.15)
put("mid_century_lounge_chair", 23.7, 6.0, -90)
put("side_table_01", 22.6, 8.1, 0)
put("pachira_aquatica_01", 18.3, 8.9, 200, s=1.15)

# reading corner: wall shelves on the west wall, one reading table
for k in range(6):
    put("Shelf_01", 0.0, 9.6 + k * 1.0, 90)
for k in (0, 2, 4):
    put("book_encyclopedia_set_01", 0.25, 9.6 + k * 1.0, 90, z=1.05, s=0.95)
table("ReadTable", 4.6, 14.0, 1.0, 2.6, 0.74)
for k in range(3):
    y = 13.2 + k * 0.8
    put("dining_chair_02", 3.95, y, 90)
    put("dining_chair_02", 5.25, y, -90)
put("desk_lamp_arm_01", 4.6, 13.0, 0, z=0.74)
put("pachira_aquatica_01", 1.2, 18.8, 0, s=1.3)

# café bar on the east wall
box("Bar", "oak", (26.6, 2.0, 0), (27.4, 7.5, 1.0), coll=C_FURN)
box("Bar_top", "stone", (26.5, 1.95, 1.0), (27.45, 7.55, 1.04), coll=C_FURN)
box("BackBar", "white", (29.35, 1.5, 0), (30.0, 8.0, 0.9), coll=C_FURN)
box("BackBar_top", "stone", (29.3, 1.5, 0.9), (30.0, 8.0, 0.93), coll=C_FURN)
for y in (3.0, 4.75, 6.5):
    put("bar_chair_round_01", 26.0, y, 90)
put("ceramic_vase_03", 29.65, 2.0, 0, z=0.93)
put("potted_plant_04", 29.65, 7.5, 0, z=0.93, s=1.3)

# listening room: two short rows of chairs facing the curtain
for r in range(2):
    for c in range(4):
        put("dining_chair_02", 25.2 + c * 1.0, 15.8 + r * 1.1, 180)


# ---------- the seven elements, appended from their own .blend files ----------
def append_element(blend, pred, xform, coll):
    with bpy.data.libraries.load(os.path.join(HERE, blend + ".blend"), link=False) as (src, dst):
        dst.objects = [n for n in src.objects if pred(n)]
    out = []
    for ob in dst.objects:
        if ob is None or ob.type not in ("MESH", "LIGHT"):
            continue
        coll.objects.link(ob)
        mw = ob.matrix_world.copy()
        ob.parent = None
        if ob.type == "MESH":
            if ob.data.users > 1:
                ob.data = ob.data.copy()
            ob.data.transform(mw)
            ob.data.transform(xform)
            ob.matrix_world = Matrix.Identity(4)
        else:
            ob.matrix_world = xform @ mw
            if "bulb" in ob.name:
                ob.data.energy = max(ob.data.energy, 40.0)
        ob.hide_render = ob.hide_viewport = False
        out.append(ob)
    print("element", blend, len(out))
    return out


def place(t, rot=0.0, pivot=(0, 0, 0)):
    return Matrix.Translation(t) @ Matrix.Rotation(math.radians(rot), 4, "Z") @ Matrix.Translation(-Vector(pivot))


C_DAY, C_EVE = col("Louver_day"), col("Louver_evening")
append_element("louver", lambda n: n.startswith("ModeS0_"), place((EX / 2, 0, 0), 0, (28.5, 0, 0)), C_DAY)
append_element("louver", lambda n: n.startswith("ModeS2_"), place((EX / 2, 0, 0), 0, (51.5, 0, 0)), C_EVE)
# canopy and pendants at their design heights under the 4.5 m ceiling
append_element("canopy", lambda n: n.startswith("Canopy_"), place((15.5, 12.5, 0)), C_EL)
for step, y in ((0, 3.3), (1, 4.75), (2, 6.2)):
    sx = (-1.72, -0.58, 0.58, 1.72)[step]
    append_element("pendant", lambda n, s=step: n.startswith("Step%d_" % s), place((27.0, y, 0), 0, (sx, 0, 0)), C_EL)
# stool tables: a stool (0.45), a coffee table (0.65) between the sofas, a side table (0.85)
for pref, c, at in (("Hero0_", (-0.80, -0.15), (19.3, 6.4)), ("One_", (20.0, 0.0), (21.0, 6.0)),
                    ("Hero2_", (0.05, 0.35), (22.7, 5.0))):
    append_element("stool", lambda n, p=pref: n.startswith(p), place((*at, 0), 0, (*c, 0)), C_EL)
# curved partition: chord on x = 9.4 from y 11 to 17, bulging east, its hollow side holding the reading corner
PARTS = ("Piece", "Shoe", "Cap", "Tongues", "Magnets")
append_element("partition", lambda n: n.startswith(PARTS) and n != "pieces", place((10.5, 14.0, 0), -90), C_EL)
# fold shelf alone on the north wall, with its own objects
append_element("shelf", lambda n: n.startswith(("Hero_", "Items_", "Obj")), place((17.9, D - 0.19, 0)), C_EL)
# acoustic curtain on the listening room's north wall
append_element("curtain", lambda n: n.startswith("Covered_") or n == "Pelmet_wall", place((26.7, D, 0), 180), C_EL)


# ---------- cameras ----------
def camera(name, loc, target, lens):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.05
    ob = bpy.data.objects.new(name, cd)
    scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


CAMS = {
    "street": camera("street", (2.0, -17.0, 1.6), (11.0, 2.0, 3.0), 26),
    "entrance": camera("entrance", (7.7, 7.4, 1.7), (3.0, 1.6, 1.3), 18),
    "hall": camera("hall", (9.6, 1.4, 1.65), (19.0, 13.5, 1.9), 17),
    "canopy": camera("canopy", (11.8, 8.2, 1.5), (15.6, 12.8, 2.7), 22),
    "lounge": camera("lounge", (16.9, 1.9, 1.35), (21.4, 6.6, 0.6), 24),
    "bar": camera("bar", (23.6, 1.3, 1.55), (27.0, 5.2, 2.1), 22),
    "reading": camera("reading", (13.8, 9.2, 1.6), (9.2, 15.0, 1.1), 20),
    "shelf": camera("shelf", (16.3, 16.2, 1.3), (17.9, D, 0.6), 30),
    "listening": camera("listening", (24.0, 13.9, 1.5), (27.4, D, 1.5), 18),
    "evening": camera("evening", (2.0, -17.0, 1.6), (11.0, 2.0, 3.0), 26),
}


# ---------- render ----------
def gpu():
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
    return "CPU"


scene.render.engine = "CYCLES"
print("device", gpu())
cy = scene.cycles
cy.samples = SAMPLES
cy.use_adaptive_sampling = True
cy.adaptive_threshold = 0.01
cy.use_denoising = True
cy.max_bounces = 10
cy.diffuse_bounces = 5
cy.glossy_bounces = 4
cy.transmission_bounces = 8
cy.caustics_reflective = False
cy.caustics_refractive = False
cy.sample_clamp_indirect = 6.0
scene.render.resolution_x, scene.render.resolution_y = int(1920 * RES), int(1080 * RES)
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.quality = 92
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "gallery.blend"))


def set_evening(on):
    C_DAY.hide_render = on
    C_EVE.hide_render = not on
    SUN.hide_render = on
    bg.inputs["Strength"].default_value = 0.035 if on else 1.0


EXPO = {"street": -0.2, "entrance": 0.2, "hall": 0.3, "canopy": 0.3, "lounge": 0.3, "bar": 0.3, "reading": 0.3,
        "shelf": 0.3, "listening": 0.4, "evening": 0.7}
for name in SHOTS:
    set_evening(name == "evening")
    scene.view_settings.exposure = EXPO.get(name, 0.0)
    scene.camera = CAMS[name]
    scene.render.filepath = os.path.join(OUT, "gallery_" + name + ".jpg")
    bpy.ops.render.render(write_still=True)
    print("rendered", scene.render.filepath)
