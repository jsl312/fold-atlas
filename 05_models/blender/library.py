"""Walkthrough space draft (02_research/워크스루_공간_초안.md): a two-storey neighbourhood design library,
14.4 x 21.6 m, storey 3.45 m, a double-height atrium at the south entrance.

The seven Fold Atlas elements are appended from their own .blend files (05_models/blender/*.blend), so their
geometry and materials are the ones already checked. Everything around them is ordinary: the shell is built
here, and the furniture is Poly Haven models (CC0, 05_models/downloads/polyhaven/<asset>/).

Plan coordinates: x east, y north, metres. The building occupies x 0..14.4, y 0..21.6; walls stand outside it.

Run:
  blender -b -P library.py -- [out_dir] [shot,shot,...] [samples]
Shots: street, atrium, cafe, lounge, seminar, shop, evening. Saves library.blend next to this script.
"""
import bpy, bmesh, math, os, sys, glob
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
PH = os.path.join(ROOT, "05_models", "downloads", "polyhaven")
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if len(argv) > 0 and argv[0] else os.path.join(ROOT, "06_visuals", "library")
SHOTS = argv[1].split(",") if len(argv) > 1 and argv[1] else ["street", "atrium", "cafe", "lounge", "seminar", "shop"]
SAMPLES = int(argv[2]) if len(argv) > 2 else 384
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

W, D = 14.4, 21.6          # footprint
H1 = 3.45                  # storey
H2 = 6.9                   # roof (top of the second storey)
SLAB = 0.25
CEIL1 = H1 - SLAB          # first-floor ceiling (underside of the slab)
T = 0.3                    # outer wall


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


def material(name, color, rough=0.8, metallic=0.0, emit=0.0, transmission=0.0, ior=1.45, alpha=1.0, noise=0.0,
             noise_scale=40.0):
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
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
    if emit:
        b.inputs["Emission Color"].default_value = (*c, 1)
        b.inputs["Emission Strength"].default_value = emit
    if noise:                                   # soft mottling so big plain surfaces do not look like CG planes
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = noise_scale
        nz.inputs["Detail"].default_value = 6
        ramp = nt.nodes.new("ShaderNodeMixRGB")
        ramp.blend_type = "MULTIPLY"
        ramp.inputs["Fac"].default_value = noise
        ramp.inputs["Color1"].default_value = (*c, 1)
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        nt.links.new(nz.outputs["Fac"], ramp.inputs["Color2"])
        nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.05
        nt.links.new(nz.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return mat


def oak_floor(name, color, board=0.18, length=1.6):
    mat = material(name, color, 0.42)
    nt = mat.node_tree
    b = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.offset = 0.37
    base = lin(color)
    br.inputs["Color1"].default_value = (*base, 1)
    br.inputs["Color2"].default_value = (base[0] * 0.84, base[1] * 0.8, base[2] * 0.76, 1)
    br.inputs["Mortar"].default_value = (base[0] * 0.5, base[1] * 0.46, base[2] * 0.42, 1)
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Mortar Size"].default_value = 0.0015
    br.inputs["Brick Width"].default_value = length
    br.inputs["Row Height"].default_value = board
    nz = nt.nodes.new("ShaderNodeTexWave")
    nz.inputs["Scale"].default_value = 3.0
    nz.inputs["Distortion"].default_value = 6.0
    mix = nt.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs["Fac"].default_value = 0.12
    nt.links.new(tc.outputs["Object"], br.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nt.links.new(br.outputs["Color"], mix.inputs["Color1"])
    nt.links.new(nz.outputs["Color"], mix.inputs["Color2"])
    nt.links.new(mix.outputs["Color"], b.inputs["Base Color"])
    return mat


M = {
    "concrete": material("Polished concrete", "#B8B4AC", 0.32, noise=0.35, noise_scale=6),
    "oak": oak_floor("Oak floor", "#B88A5C"),
    "wall": material("Plaster", "#ECEAE4", 0.92, noise=0.06, noise_scale=8),
    "ceiling": material("Ceiling", "#F2F1EE", 0.95),
    "facade": material("Facade panel", "#8E8A84", 0.75, noise=0.15, noise_scale=3),
    "slabedge": material("Slab edge", "#6E6C68", 0.7),
    "frame": material("Window frame", "#2B2C2E", 0.35, metallic=0.8),
    "glass": material("Glass", "#E8F0F2", 0.02, transmission=1.0, ior=1.5),
    "steel": material("Black steel", "#202122", 0.4, metallic=1.0),
    "wood": material("Oak", "#A97E53", 0.45, noise=0.12, noise_scale=30),
    "walnut": material("Walnut", "#5B3F2C", 0.4, noise=0.12, noise_scale=30),
    "stone": material("Terrazzo top", "#D8D3CA", 0.25, noise=0.25, noise_scale=90),
    "paving": material("Paving", "#9C978F", 0.85, noise=0.3, noise_scale=2),
    "asphalt": material("Asphalt", "#3D3E40", 0.9, noise=0.3, noise_scale=12),
    "rug": material("Wool rug", "#7C8A86", 1.0, noise=0.25, noise_scale=150),
    "panel": material("Light panel", "#FFF3E0", 0.5, emit=8.0),
    "white": material("White lacquer", "#E9E7E2", 0.35),
    "board": material("Whiteboard", "#F4F4F2", 0.12),
    "sign": material("Sign", "#2E3A36", 0.5),
    "books": material("Book spines", "#8A6B4E", 0.7, noise=0.9, noise_scale=12),
}


# ---------- mesh helpers ----------
def box(name, mat, lo, hi, coll=None, rot=0.0, pivot=None):
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.materials.append(M[mat] if isinstance(mat, str) else mat)
    ob = bpy.data.objects.new(name, me)
    (coll or C_SHELL).objects.link(ob)
    if rot:
        p = Vector(pivot)
        me.transform(Matrix.Translation(p) @ Matrix.Rotation(math.radians(rot), 4, "Z") @ Matrix.Translation(-p))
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


def wall(name, axis, c0, c1, u0, u1, z0, z1, openings=(), mat="wall", out_mat=None, out_side=0, mull=None):
    """A wall between c0..c1 across it, running u0..u1, from z0 to z1, with window openings (ua, ub, za, zb).
    axis 'x': the wall runs along x and its thickness is in y (c = y). Openings get a frame and glass.
    out_side +1/-1: the face at c1/c0 is the outside and gets out_mat as a thin cladding."""
    def bx(n, m, ua, ub, za, zb, ca=c0, cb=c1):
        if ub - ua < 1e-4 or zb - za < 1e-4:
            return
        if axis == "x":
            box(n, m, (ua, ca, za), (ub, cb, zb))
        else:
            box(n, m, (ca, ua, za), (cb, ub, zb))
    ops = sorted(openings)
    cuts = sorted({u0, u1} | {a for o in ops for a in o[:2]})

    def solid(n, m, ca, cb):                      # split along the wall at every opening edge, fill the gaps in z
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
    cm = (c0 + c1) / 2
    for (ua, ub, za, zb) in ops:                  # frame, glass, mullions
        f = 0.05
        bx(name + "_frame", "frame", ua, ub, za, za + f, cm - 0.04, cm + 0.04)
        bx(name + "_frame", "frame", ua, ub, zb - f, zb, cm - 0.04, cm + 0.04)
        bx(name + "_frame", "frame", ua, ua + f, za, zb, cm - 0.04, cm + 0.04)
        bx(name + "_frame", "frame", ub - f, ub, za, zb, cm - 0.04, cm + 0.04)
        n = max(1, round((ub - ua) / (mull or 1.5)))
        for k in range(1, n):
            uk = ua + (ub - ua) * k / n
            bx(name + "_frame", "frame", uk - 0.025, uk + 0.025, za, zb, cm - 0.04, cm + 0.04)
        bx(name + "_glass", "glass", ua + f, ub - f, za + f, zb - f, cm - 0.004, cm + 0.004)
    # window sills on the inside
    for (ua, ub, za, zb) in ops:
        if za > 0.2:
            ci = (c1, c1 + 0.04) if out_side < 0 else (c0 - 0.04, c0)
            bx(name + "_sill", "white", ua, ub, za - 0.03, za, *ci)


# ---------- shell ----------
# ground: street to the south, paving round the building
box("Street", "asphalt", (-40, -40, -0.06), (60, -8.0, -0.04))
box("Pavement", "paving", (-40, -8.0, -0.06), (60, 40, -0.02))
box("Kerb", "paving", (-40, -8.1, -0.06), (60, -7.9, 0.02))
# first floor
box("Floor1", "concrete", (0, 0, -0.06), (W, D, 0.0))
# second-floor slab (the atrium and the north stair are open)
SL = [((0, 7.2), (W, 14.4)), ((8.8, 0), (W, 7.2)), ((0, 14.4), (7.2, D)), ((7.2, 19.6), (8.8, D)), ((8.8, 14.4), (W, D))]
for i, ((x0, y0), (x1, y1)) in enumerate(SL):
    box("Slab2", "ceiling", (x0, y0, CEIL1), (x1, y1, H1 - 0.012))
    box("Floor2", "oak", (x0, y0, H1 - 0.012), (x1, y1, H1))
box("SlabEdge", "slabedge", (1.4, 7.17, CEIL1), (8.8, 7.2, H1))
box("SlabEdge", "slabedge", (8.77, 0.32, CEIL1), (8.8, 7.2, H1))
box("Roof", "ceiling", (-T, -0.0, H2), (W + T, D + T, H2 + 0.3))
box("Parapet", "facade", (-T, -0.05, H2 + 0.3), (W + T, 0.32, H2 + 0.6))
# second-floor ceiling lining except the atrium (the atrium keeps the roof)
# outer walls
WIN1, WIN2 = (0.55, 2.85), (H1 + 0.75, H2 - 0.55)
wall("WallW", "y", -T, 0.0, 0.0, D, 0.0, H2 + 0.6,
     [(11.4, 14.0, *WIN1), (8.4, 13.6, *WIN2), (15.2, 17.0, *WIN2), (18.4, 20.4, *WIN2)], out_mat="facade", out_side=-1)
wall("WallE", "y", W, W + T, 0.0, D, 0.0, H2 + 0.6,
     [(0.9, 6.3, *WIN1), (8.0, 10.4, *WIN1), (11.2, 13.8, *WIN1), (0.9, 6.3, *WIN2), (8.0, 13.8, *WIN2)],
     out_mat="facade", out_side=1)
wall("WallN", "x", D, D + T, -T, W + T, 0.0, H2 + 0.6, [(2.0, 5.6, 0.9, 2.85), (9.6, 13.0, *WIN2)],
     out_mat="facade", out_side=1)
# south: the café bay is an ordinary wall with a shopfront and windows; the atrium bay is glass behind the louver
wall("WallS", "x", 0.02, 0.32, 8.8, W + T, 0.0, H2 + 0.3,
     [(9.3, 13.9, 0.45, 2.95), (9.3, 11.5, *WIN2), (11.7, 13.9, *WIN2)], out_mat="facade", out_side=-1, mull=1.2)
box("WallS_corner", "facade", (-T, -0.05, 0.0), (0.0, 0.32, H2 + 0.3))
box("WallS_pier", "facade", (8.8, -0.05, 0.0), (9.0, 0.02, H2 + 0.3))
# atrium curtain wall at y = 0.32 (louver in front of it)
GY = 0.32
for k in range(9):
    x = 0.0 + 8.8 * k / 8
    box("CW_mullion", "frame", (x - 0.03, GY - 0.06, 0.0), (x + 0.03, GY + 0.10, H2))
for z in (0.0, H1, H2 - 0.05):
    box("CW_transom", "frame", (0.0, GY - 0.06, z), (8.8, GY + 0.10, z + 0.06))
box("CW_glass", "glass", (0.0, GY - 0.004, 0.06), (8.8, GY + 0.004, H2 - 0.05))
box("Canopy_entry", "frame", (5.4, -1.2, 2.9), (8.6, GY, 3.0))          # small steel canopy over the door
box("Sign", "sign", (9.5, -0.04, 3.05), (13.7, 0.0, 3.35))

# interior walls
wall("Sem_S", "x", 14.4, 14.55, 0.0, 7.2, H1, H2, [(5.6, 6.6, H1, H1 + 2.2)])
wall("Sem_E", "y", 7.2, 7.35, 14.4, D, H1, H2)
for z0, z1 in ((0.0, CEIL1), (H1, H2)):
    wall("Core_W", "y", 8.8, 8.95, 14.4, D, z0, z1, [(15.6, 16.6, z0, z0 + 2.2)])
    wall("Core_S", "x", 14.4, 14.55, 8.8, W, z0, z1, [(12.2, 13.2, z0, z0 + 2.2)])
box("Seminar_ceiling", "ceiling", (0, 14.55, H1 + 3.0), (7.2, D, H1 + 3.03))
# first-floor lounge/reading divider wall at the shop: a low book wall
box("ShopWall", "wall", (0, 14.35, 0), (3.0, 14.5, CEIL1))

# atrium stair along the west wall, rising north from y 0.8 to the gallery
N_R = 20
for k in range(N_R):
    y = 0.8 + 5.6 * k / N_R
    z = H1 * (k + 1) / N_R
    box("Stair_tread", "wood", (0.0, y, z - 0.05), (1.3, y + 0.30, z))
cyl("Stair_stringer", "steel", (1.32, 0.8, 0.0), (1.32, 6.4, H1), 0.03)
box("Stair_landing", "wood", (0.0, 6.4, H1 - 0.05), (1.4, 7.2, H1))
# north stair
for k in range(18):
    y = 14.6 + 5.0 * k / 18
    z = H1 * (k + 1) / 18
    box("NStair_tread", "concrete", (7.25, y, 0.0), (8.75, y + 5.0 / 18 + 0.01, z))
# glass balustrades
def balustrade(name, p, q, z):
    p, q = Vector(p), Vector(q)
    d = (q - p).normalized()
    n = Vector((-d.y, d.x, 0)) * 0.006
    lo = Vector((min(p.x, q.x), min(p.y, q.y), 0))
    box(name, "glass", (min(p.x, q.x) - abs(n.x), min(p.y, q.y) - abs(n.y), z + 0.05),
        (max(p.x, q.x) + abs(n.x), max(p.y, q.y) + abs(n.y), z + 1.05))
    box(name + "_rail", "wood", (min(p.x, q.x) - abs(n.x) * 4, min(p.y, q.y) - abs(n.y) * 4, z + 1.05),
        (max(p.x, q.x) + abs(n.x) * 4, max(p.y, q.y) + abs(n.y) * 4, z + 1.10))
balustrade("Bal", (1.4, 7.2), (8.8, 7.2), H1)
balustrade("Bal", (8.8, 0.35), (8.8, 7.2), H1)
balustrade("Bal", (1.4, 0.8), (1.4, 6.4), 0.0)
# study-room glass on the second floor behind the gallery balustrade
box("Study_glass", "glass", (8.95, 0.35, H1), (8.96, 7.2, H2))
for y in (0.35, 2.6, 4.9, 7.2):
    box("Study_frame", "frame", (8.93, y - 0.03, H1), (8.98, y + 0.03, H2))

# ---------- light ----------
def area(name, loc, size, energy, color="#FFF1DE", sy=None):
    li = bpy.data.lights.new(name, "AREA")
    li.shape = "RECTANGLE"
    li.size = size
    li.size_y = sy or size
    li.energy = energy
    li.color = lin(color)
    ob = bpy.data.objects.new(name, li)
    C_LIGHT.objects.link(ob)
    ob.location = loc
    return ob


def ceiling_grid(x0, y0, x1, y1, z, nx, ny, energy, panel=0.6, sy=None):
    for i in range(nx):
        for j in range(ny):
            x = x0 + (x1 - x0) * (i + 0.5) / nx
            y = y0 + (y1 - y0) * (j + 0.5) / ny
            area("Downlight", (x, y, z - 0.02), panel, energy, sy=sy)
            box("Fixture", "panel", (x - panel / 2, y - (sy or panel) / 2, z - 0.012),
                (x + panel / 2, y + (sy or panel) / 2, z - 0.002), coll=C_LIGHT)


ceiling_grid(8.8, 0.8, W, 3.8, CEIL1, 2, 1, 70)              # café (the bar is lit by the pendants)
ceiling_grid(4.6, 7.4, W, 14.2, CEIL1, 3, 2, 80)              # lounge
ceiling_grid(0.2, 7.4, 4.2, 14.2, CEIL1, 1, 3, 60, 0.3, 1.4)  # reading nook, linear
ceiling_grid(0.4, 14.6, 7.0, D, CEIL1, 2, 2, 80)              # shop
ceiling_grid(0.6, 15.0, 6.6, 20.8, H1 + 3.0, 2, 2, 70)        # seminar
ceiling_grid(1.6, 0.8, 8.6, 6.8, H2, 2, 2, 260, 0.25, 3.0)    # atrium, long slots

# sun and sky
sun = bpy.data.lights.new("Sun", "SUN")
sun.energy, sun.angle, sun.color = 3.6, math.radians(1.0), lin("#FFEFD8")
SUN = bpy.data.objects.new("Sun", sun)
C_LIGHT.objects.link(SUN)
SUN.rotation_euler = (math.radians(52), 0, math.radians(-28))   # from the south-south-east, mid morning

world = bpy.data.worlds.new("World")
world.use_nodes = True
wn = world.node_tree
bg = next(nd for nd in wn.nodes if nd.type == "BACKGROUND")
HDRI = os.path.join(ROOT, "05_models", "assets", "hdri", "symmetrical_garden_02_2k.hdr")
env = wn.nodes.new("ShaderNodeTexEnvironment")
env.image = bpy.data.images.load(HDRI, check_existing=True)
mapping = wn.nodes.new("ShaderNodeMapping")
tc = wn.nodes.new("ShaderNodeTexCoord")
mapping.inputs["Rotation"].default_value = (0, 0, math.radians(120))
wn.links.new(tc.outputs["Generated"], mapping.inputs["Vector"])
wn.links.new(mapping.outputs["Vector"], env.inputs["Vector"])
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
    for ob in list(c.all_objects):                # sculpt stashes and rig widgets are not part of the model
        if "stash" in ob.name or ob.name.startswith("wdg_"):
            for cc in [c] + list(c.children_recursive):
                if ob.name in cc.objects:
                    cc.objects.unlink(ob)
    for img in set(bpy.data.images) - before:     # textures sit next to the library file
        if img.filepath and not os.path.isfile(bpy.path.abspath(img.filepath)):
            cand = glob.glob(os.path.join(d, "**", os.path.basename(img.filepath)), recursive=True)
            if cand:
                img.filepath = cand[0]
    ASSET[aid] = c
    return c


def put(aid, x, y, face=0.0, z=0.0, s=1.0, name=None):
    """face: degrees the front turns from south (-y). 0 south, 90 east, 180 north, -90 west."""
    ob = bpy.data.objects.new(name or aid, None)
    ob.instance_type = "COLLECTION"
    ob.instance_collection = asset(aid)
    ob.location = (x, y, z)
    ob.rotation_euler = (0, 0, math.radians(face))
    ob.scale = (s, s, s)
    C_FURN.objects.link(ob)
    return ob


def table(name, x, y, sx, sy, h, top="wood", legs="steel", rot=0.0):
    t = 0.035
    box(name, top, (x - sx / 2, y - sy / 2, h - t), (x + sx / 2, y + sy / 2, h), coll=C_FURN, rot=rot, pivot=(x, y, 0))
    for dx in (-1, 1):
        for dy in (-1, 1):
            px, py = x + dx * (sx / 2 - 0.08), y + dy * (sy / 2 - 0.08)
            box(name + "_leg", legs, (px - 0.02, py - 0.02, 0), (px + 0.02, py + 0.02, h - t), coll=C_FURN,
                rot=rot, pivot=(x, y, 0))


# atrium: info desk, a long bench table under the canopy, a returns box, a big plant
box("InfoDesk", "walnut", (6.3, 5.6, 0), (8.4, 6.3, 1.05), coll=C_FURN)
box("InfoDesk_top", "stone", (6.25, 5.55, 1.05), (8.45, 6.35, 1.08), coll=C_FURN)
put("dining_chair_02", 7.3, 6.75, 0)
table("BenchTable", 5.0, 3.8, 3.4, 1.0, 0.75)
for k in range(4):
    x = 3.75 + k * 0.85
    put("dining_chair_02", x, 3.1, 180)
    put("dining_chair_02", x, 4.5, 0)
put("pachira_aquatica_01", 8.1, 1.1, 0)
put("pachira_aquatica_01", 2.2, 6.6, 140, s=0.9)
put("book_encyclopedia_set_01", 4.2, 3.8, 90, z=0.75, s=0.9)
put("ceramic_vase_03", 5.9, 3.85, 0, z=0.75)
box("ReturnsBox", "steel", (7.8, 0.6, 0), (8.5, 1.2, 1.0), coll=C_FURN)

# café: bar counter, stools, back bar, window tables
box("Bar", "walnut", (9.6, 5.3, 0), (13.6, 5.9, 1.0), coll=C_FURN)
box("Bar_top", "stone", (9.55, 5.22, 1.0), (13.65, 5.95, 1.04), coll=C_FURN)
for k in range(5):
    put("bar_chair_round_01", 10.0 + k * 0.8, 4.85, 180)
box("BackBar", "white", (9.4, 6.65, 0), (13.8, 7.15, 0.92), coll=C_FURN)
box("BackBar_top", "stone", (9.4, 6.6, 0.92), (13.8, 7.15, 0.95), coll=C_FURN)
box("BackBar_shelf", "wood", (9.6, 6.95, 1.6), (13.6, 7.15, 1.64), coll=C_FURN)
box("BackBar_shelf", "wood", (9.6, 6.95, 2.1), (13.6, 7.15, 2.14), coll=C_FURN)
box("MenuBoard", "sign", (10.4, 7.12, 2.3), (12.8, 7.15, 2.95), coll=C_FURN)
for k in range(5):
    put("ceramic_vase_03", 9.9 + k * 0.8, 7.05, 0, z=1.64, s=0.7)
for (x, y) in ((10.0, 1.5), (12.6, 1.5)):
    table("CafeTable", x, y, 0.75, 0.75, 0.74, top="stone")
    put("dining_chair_02", x - 0.6, y, -90)
    put("dining_chair_02", x + 0.6, y, 90)
put("potted_plant_04", 10.0, 1.5, 0, z=0.74)
put("calathea_orbifolia_01", 14.0, 0.7, 0)

# lounge: sofas round the stool tables, an ordinary side table and lounge chair beside them, a rug
box("Rug", "rug", (8.9, 8.6, 0), (14.0, 13.2, 0.012), coll=C_FURN)
put("sofa_02", 11.4, 13.6, 0, s=1.15)
put("sofa_02", 13.9, 10.8, -90)
put("mid_century_lounge_chair", 8.9, 10.4, 60)
put("mid_century_lounge_chair", 10.4, 8.4, 160)
put("Ottoman_01", 9.6, 12.4, 20)
put("side_table_01", 13.85, 12.85, 0)
put("side_table_01", 8.6, 11.5, 0)
put("potted_plant_04", 13.85, 12.85, 0, z=0.55)
put("calathea_orbifolia_01", 14.0, 8.0, 0, s=1.4)
put("pachira_aquatica_01", 9.1, 13.9, 0)

# reading nook west of the partition: wall shelves, reading table, lamps
for k in range(4):
    put("Shelf_01", 0.0, 7.9 + k * 1.0, -90, name="WallShelf")
for k in range(3):
    put("book_encyclopedia_set_01", 0.22, 7.9 + k * 1.0, -90, z=1.05, s=0.95)
table("ReadTable", 2.6, 10.4, 0.9, 2.4, 0.74, top="wood")
for k in range(3):
    y = 9.6 + k * 0.8
    put("SchoolChair_01", 2.0, y, -90)
    put("SchoolChair_01", 3.2, y, 90)
put("desk_lamp_arm_01", 2.6, 9.6, 0, z=0.74)
put("desk_lamp_arm_01", 2.6, 11.2, 180, z=0.74)
put("book_encyclopedia_set_01", 2.6, 10.4, 0, z=0.74, s=0.8)
put("potted_plant_04", 0.4, 13.8, 0, s=2.2)

# shop: ordinary display shelves on the west wall around the fold shelf, a display table, a counter
put("wooden_display_shelves_01", 0.19, 15.3, -90)
for k, y in enumerate((15.0, 15.45, 18.4, 19.0, 19.6, 20.0)):        # a few objects on the ordinary shelves
    put("ceramic_vase_03" if k % 2 else "potted_plant_04", 0.2, y, 0, z=1.56, s=0.8)
put("wooden_display_shelves_01", 0.19, 18.6, -90)
put("wooden_display_shelves_01", 0.19, 19.8, -90)
table("DisplayTable", 3.6, 18.0, 1.8, 0.9, 0.82, top="white", legs="wood")
put("ceramic_vase_03", 3.1, 18.0, 0, z=0.82)
put("ceramic_vase_03", 3.4, 18.15, 0, z=0.82, s=0.8)
put("potted_plant_04", 4.1, 17.9, 0, z=0.82)
put("book_encyclopedia_set_01", 3.7, 17.85, 0, z=0.82, s=0.6)
box("ShopCounter", "walnut", (5.4, 20.1, 0), (6.9, 20.8, 0.95), coll=C_FURN)
box("ShopCounter_top", "stone", (5.35, 20.05, 0.95), (6.95, 20.85, 0.98), coll=C_FURN)
put("calathea_orbifolia_01", 6.6, 15.0, 0, s=1.3)

# seminar room (second floor): rows of chairs facing the curtain wall, a lectern desk, a whiteboard
Z2 = H1
for r in range(4):
    for c in range(5):
        put("SchoolChair_01", 1.6 + c * 1.0, 15.3 + r * 1.0, 180, z=Z2)
put("metal_office_desk", 5.2, 19.9, 0, z=Z2)
put("desk_lamp_arm_01", 5.8, 19.9, 0, z=Z2 + 0.79, s=0.9)
box("Whiteboard", "board", (7.17, 16.0, Z2 + 0.9), (7.2, 18.4, Z2 + 2.1), coll=C_FURN)
put("potted_plant_04", 0.5, 15.0, 0, z=Z2, s=2.0)

# gallery (second floor over the void): reading seats along the balustrade
for k in range(3):
    table("GalleryDesk", 2.6 + k * 2.2, 7.75, 1.6, 0.6, 0.74, top="wood")
    put("SchoolChair_01", 2.6 + k * 2.2, 8.3, 0, z=Z2)

# street: a bench, a bike stand and trees in planters
put("pachira_aquatica_01", -2.0, -2.5, 30, s=1.6)
put("pachira_aquatica_01", 16.0, -2.5, 200, s=1.6)
box("StreetBench", "wood", (10.0, -3.0, 0.42), (12.4, -2.55, 0.46))
for x in (10.2, 12.2):
    box("StreetBench_leg", "steel", (x - 0.03, -3.0, 0), (x + 0.03, -2.55, 0.42))
for k in range(4):
    x = 1.2 + k * 0.7
    cyl("BikeStand", "steel", (x, -3.0, 0), (x, -3.0, 0.8), 0.022)
    cyl("BikeStand", "steel", (x, -3.6, 0), (x, -3.6, 0.8), 0.022)
    cyl("BikeStand", "steel", (x, -3.0, 0.8), (x, -3.6, 0.8), 0.022)


# ---------- people (Rocketbox avatars, MIT; posed by lounge_assets.real_person) ----------
sys.path.insert(0, HERE)
import lounge_assets as A
A.setup(scene)
PEOPLE = [  # x, y, floor z, face, pose, seat height
    (3.2, -2.2, 0, 160, "stand", 0), (7.4, -1.0, 0, 185, "stand", 0),          # street, walking in
    (7.1, 5.15, 0, 180, "stand", 0), (4.6, 3.15, 0, 180, "sit", 0.46),        # atrium: info desk, bench table
    (10.8, 4.85, 0, 180, "sit", 0.75), (12.4, 4.85, 0, 180, "sit", 0.75),     # café bar
    (10.6, 13.45, 0, 0, "sit", 0.42), (13.7, 11.3, 0, -90, "sit", 0.42),      # lounge sofas
    (2.3, 19.4, 0, -60, "stand", 0),                                           # shop
    (2.6, 16.3, Z2, 180, "sit", 0.45), (4.6, 17.3, Z2, 180, "sit", 0.45),     # seminar
    (4.3, 20.5, Z2, 10, "stand", 0),
]
C_PEOPLE = col("People")
for i, (x, y, z, face, pose, seat) in enumerate(PEOPLE):
    a = bpy.data.objects.new("Person", None)
    C_PEOPLE.objects.link(a)
    a.location = (x, y, z)
    a.rotation_euler = (0, 0, math.radians(face))
    before = set(scene.objects)
    A.real_person(a, pose, seat, i)
    for o in set(scene.objects) - before:
        for c in o.users_collection:
            c.objects.unlink(o)
        C_PEOPLE.objects.link(o)


# ---------- the seven elements, appended from their own .blend files ----------
def append_element(blend, pred, xform, coll):
    path = os.path.join(HERE, blend + ".blend")
    with bpy.data.libraries.load(path, link=False) as (src, dst):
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
            if "bulb" in ob.name:                 # the pendant lamps: brighter than in their dark test room
                ob.data.energy = max(ob.data.energy, 30.0)
        ob.hide_render = ob.hide_viewport = False
        out.append(ob)
    print("element", blend, len(out))
    return out


def place(t, rot=0.0, pivot=(0, 0, 0)):
    return (Matrix.Translation(t) @ Matrix.Rotation(math.radians(rot), 4, "Z") @
            Matrix.Translation(-Vector(pivot)))


C_DAY, C_EVE = col("Louver_day"), col("Louver_evening")
# entrance louver: the 8.8 m bay of the south facade (built at x = 0 in louver.blend, modes at x 28.5 / 51.5)
LOUVER_DAY = append_element("louver", lambda n: n.startswith("ModeS0_"), place((4.4, 0, 0), 0, (28.5, 0, 0)), C_DAY)
LOUVER_EVE = append_element("louver", lambda n: n.startswith("ModeS2_"), place((4.4, 0, 0), 0, (51.5, 0, 0)), C_EVE)
# ceiling canopy over the bench table; it keeps its design height and hangs from the atrium roof on longer cables
CANOPY = append_element("canopy", lambda n: n.startswith("Canopy_"), place((5.0, 3.8, 0)), C_EL)
wires = next(o for o in CANOPY if o.name.startswith("Canopy_wires"))
tops = {}
for v in wires.data.vertices:
    if v.co.z > 4.45:
        tops[(round(v.co.x, 1), round(v.co.y, 1))] = v.co
for (x, y), co in tops.items():
    cyl("Canopy_cable", "steel", (co.x, co.y, 4.5), (co.x, co.y, H2), 0.0015, coll=C_EL, n=6)
    box("Canopy_plate", "white", (co.x - 0.04, co.y - 0.04, H2 - 0.01), (co.x + 0.04, co.y + 0.04, H2), coll=C_EL)
# pendants over the bar: three lengths (steps 1, 2, 3 of pendant.blend), housings at the same height,
# cables shortened from the 4.5 m test ceiling to the café ceiling
HOUSING = 2.95
for step, x in ((1, 10.3), (2, 11.6), (3, 12.9)):
    sx = (-1.72, -0.58, 0.58, 1.72)[step]
    obs = append_element("pendant", lambda n, s=step: n.startswith("Step%d_" % s),
                         place((x, 5.6, HOUSING - 3.01), 0, (sx, 0, 0)), C_EL)
    for o in obs:
        if o.name.startswith("Step%d_wires" % step):
            for v in o.data.vertices:
                if v.co.z > HOUSING + 0.005:
                    v.co.z = HOUSING + (v.co.z - HOUSING) * (CEIL1 - HOUSING) / (4.50 - 3.01)
# stool tables among the sofas: a stool (0.45), a coffee table (0.65), a side table (0.85)
for pref, c, at in (("Hero0_", (-0.80, -0.15), (9.9, 10.2)), ("One_", (20.0, 0.0), (11.5, 11.9)),
                    ("Hero2_", (0.05, 0.35), (13.0, 9.6))):
    append_element("stool", lambda n, p=pref: n.startswith(p), place((*at, 0), 0, (*c, 0)), C_EL)
# curved partition: chord on x = 4.4 from y 8 to 14, bulging east, its hollow side holds the reading nook
PARTS = ("Piece", "Shoe", "Cap", "Tongues", "Magnets")
append_element("partition", lambda n: n.startswith(PARTS) and n != "pieces", place((5.5, 11.0, 0), -90), C_EL)
# fold shelf on the shop wall between ordinary display shelves
append_element("shelf", lambda n: n.startswith(("Hero_", "Items_", "Obj")), place((0.19, 16.9, 0), 90), C_EL)
# acoustic curtain on the seminar room's front (north) wall
append_element("curtain", lambda n: n.startswith("Covered_") or n == "Pelmet_wall", place((3.6, D, H1), 180), C_EL)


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
    "street": camera("street", (-4.2, -10.5, 1.65), (6.0, 2.0, 3.4), 24),
    "atrium": camera("atrium", (7.9, 0.9, 1.6), (3.6, 5.6, 3.7), 17),
    "cafe": camera("cafe", (8.3, 1.4, 1.55), (12.2, 5.8, 1.8), 22),
    "lounge": camera("lounge", (13.4, 7.5, 1.45), (8.4, 12.4, 0.8), 20),
    "seminar": camera("seminar", (6.6, 15.0, H1 + 1.55), (2.8, D, H1 + 1.4), 18),
    "shop": camera("shop", (4.4, 15.0, 1.45), (0.4, 17.3, 0.75), 22),
    "evening": camera("evening", (-4.2, -10.5, 1.65), (6.0, 2.0, 3.4), 24),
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
cy.max_bounces = 8
cy.diffuse_bounces = 4
cy.glossy_bounces = 4
cy.transmission_bounces = 8
cy.caustics_reflective = False
cy.caustics_refractive = False
cy.sample_clamp_indirect = 8.0
scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.quality = 92
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "library.blend"))


def set_evening(on):
    C_DAY.hide_render = on
    C_EVE.hide_render = not on
    SUN.hide_render = on
    bg.inputs["Strength"].default_value = 0.04 if on else 1.0
    scene.view_settings.exposure = 0.6 if on else 0.0


EXPO = {"street": -0.3, "atrium": 0.3, "cafe": 0.4, "lounge": 0.4, "seminar": 0.5, "shop": 0.5}
for name in SHOTS:
    set_evening(name == "evening")
    if name != "evening":
        scene.view_settings.exposure = EXPO.get(name, 0.0)
    scene.camera = CAMS[name]
    scene.render.filepath = os.path.join(OUT, "library_" + name + ".jpg")
    bpy.ops.render.render(write_still=True)
    print("rendered", scene.render.filepath)
