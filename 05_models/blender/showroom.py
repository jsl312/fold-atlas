"""Showroom, plan 5 (02_research/쇼룸_공간안_5안.md): walk straight through one building and into the next, identical one.

A 14 x 38 m hall, about 6.5 m inside, with IKEA-like room sets (3.0 m walls, open on top) on either side of a gently
meandering path. The entrance (east) and the exit (west) are the same two-storey kirigami louver front, with no panel
over the door. A 12 m courtyard leads from the exit to the entrance of the next building, a copy of the first.
The sun moves with the walk: morning sun on the entrance louver, afternoon sun through the exit louver.

Plan coordinates: x east, y north, metres. Building A spans x 0..38, y -7..7; the walk runs east -> west (s = 38 - x),
so the walker's right is north (+y). Building B (the "next" one) is the same shell at x -50..-12.

Every copy of one element has the same fold (FOLD below): change a value there to compare fold states.

Run:
  blender -b -P showroom.py -- out_dir [shot,shot,...|all] [samples] [res_scale]
Saves showroom.blend next to this script.
"""
import bpy, bmesh, json, math, os, sys, glob
from mathutils import Vector, Matrix

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "05_models", "revit", "FoldAtlas.extension", "lib"))
sys.path.insert(0, os.path.join(ROOT, "05_models", "calc"))
import foldatlas_core as core
import kirigami_louver as KL

PH = os.path.join(ROOT, "05_models", "downloads", "polyhaven")
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if len(argv) > 0 and argv[0] != "-" else os.path.join(ROOT, "06_visuals", "showroom")
ALL = ["court", "entry", "cafe", "lounge", "canopy", "reading", "shop", "exit", "aerial"]
SHOTS = argv[1].split(",") if len(argv) > 1 and argv[1] not in ("", "all") else ALL
SAMPLES = int(argv[2]) if len(argv) > 2 else 256
RES = float(argv[3]) if len(argv) > 3 else 1.0
os.makedirs(OUT, exist_ok=True)

# ---------- one fold per element (the defaults to compare later) ----------
FOLD = {
    "louver": float(os.environ.get("FA_LOUVER_FOLD", "85")),      # % of the slat range, every panel on both fronts (55 -> 85 on 12-06: sun stripes read indoors)
    "pendant": int(os.environ.get("FA_PENDANT_STEP", "1")),        # length step 0..3 (body 1.36 / 0.98 / 0.60 / 0.22 m)
    # side tables by the sofa: Hero0_ 0.45, One_ 0.65, Hero2_ 0.85, Hero3_ 1.05
    # 12-07 lounge set (FA_LOUNGE): "stool" -> 0.45 seats by the low table, "plinth" -> 1.05 display plinths
    "stool": {"stool": "Hero0_", "plinth": "Hero3_"}.get(os.environ.get("FA_LOUNGE", ""), "One_"),
    "coffee_scale": 2.5,   # the big low Kresling table: stool pattern x2.5 (1.0 m across), one closed layer
    "sofa_gap": 1.35,      # side tables, either side of the sofa centre
    "partition_modules": 4,       # each partition: 4 modules = 2 felt pieces (the 8-module one split in two)
    "partition_arch": 140.4,      # arch angle at the partition's 78 % fold
}
READ_SEATS = (10.15, 13.65)     # the two reading seats (x), each in its own partition
SHOP = (3.2, 9.6)               # shop room x range
SHOP_SHELVES = (5.025, 7.775)   # fold shelves (x), 2.75 m apart: room for the 2.35 m hexagon width
STOOL_CENTRE = {"Hero0_": (-0.80, -0.15), "One_": (20.0, 0.0), "Hero2_": (0.05, 0.35), "Hero3_": (0.9, -0.05)}
PENDANT_X = (-1.72, -0.58, 0.58, 1.72)

# ---------- element colours, adjusted to their rooms (the original felt is a deep teal) ----------
FELT = {"canopy": "#A46A48", "partition": "#B7A68A"}

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

L, HW = 38.0, 7.0          # building length (x) and half width (y)
T = 0.3                    # long walls
HH = 6.5                   # hall ceiling (louver fin top)
TOP = KL.PARAPET           # 6.9 roof top
COURT = 12.0
BX = -(L + COURT)          # building B origin


def col(name):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c


C_SHELL, C_ROOM, C_FURN, C_EL, C_LIGHT, C_B = (col(n) for n in ("Shell", "Rooms", "Furniture", "Elements", "Lights",
                                                                "Building_B"))


# ---------- materials ----------
def lin(hexs):
    h = hexs.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def material(name, color, rough=0.8, metallic=0.0, emit=0.0, noise=0.0, noise_scale=40.0, bump=0.0, coat=0.0):
    mat = bpy.data.materials.new(name)
    mat["fa_hex"] = color if isinstance(color, str) else ""       # 12-07: FA_DUMP passes the felt colour to the web
    mat.use_nodes = True
    nt = mat.node_tree
    b = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    c = lin(color)
    b.inputs["Base Color"].default_value = (*c, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    if coat:
        b.inputs["Coat Weight"].default_value = coat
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


def thin_glass():
    """A transparent BSDF with a faint Fresnel reflection: the sun passes straight through."""
    mat = bpy.data.materials.new("Glass")
    mat.use_nodes = True
    nt = mat.node_tree
    for nd in list(nt.nodes):
        if nd.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(nd)
    out = next(nd for nd in nt.nodes if nd.type == "OUTPUT_MATERIAL")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (0.90, 0.93, 0.94, 1)
    gl = nt.nodes.new("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.03
    fr = nt.nodes.new("ShaderNodeFresnel")
    fr.inputs["IOR"].default_value = 1.5
    weak = nt.nodes.new("ShaderNodeMath")
    weak.operation = "MULTIPLY"
    weak.inputs[1].default_value = 0.3
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(fr.outputs["Fac"], weak.inputs[0])
    nt.links.new(weak.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(gl.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def concrete(name, color, scale=0.5, rough=(0.25, 0.45), joint=3.0):
    mat = material(name, color, 0.3)
    nt = mat.node_tree
    b = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 10
    nz.inputs["Roughness"].default_value = 0.6
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*[v * 0.8 for v in lin(color)], 1)
    ramp.color_ramp.elements[1].color = (*[min(1, v * 1.12) for v in lin(color)], 1)
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Brick Width"].default_value = joint
    br.inputs["Row Height"].default_value = joint
    br.inputs["Mortar Size"].default_value = 0.004
    br.offset = 0.0
    for k in ("Color1", "Color2"):
        br.inputs[k].default_value = (1, 1, 1, 1)
    br.inputs["Mortar"].default_value = (0.6, 0.6, 0.6, 1)
    mix = nt.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs["Fac"].default_value = 1.0
    rr = nt.nodes.new("ShaderNodeMapRange")
    rr.inputs["To Min"].default_value = rough[0]
    rr.inputs["To Max"].default_value = rough[1]
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], br.inputs["Vector"])
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mix.inputs["Color1"])
    nt.links.new(br.outputs["Color"], mix.inputs["Color2"])
    nt.links.new(mix.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(nz.outputs["Fac"], rr.inputs["Value"])
    nt.links.new(rr.outputs["Result"], b.inputs["Roughness"])
    return mat


def planks(name, color, width=0.18, length=1.8, rough=0.38):
    """Oak boards: staggered planks, each a little lighter or darker, with fine grain."""
    mat = material(name, color, rough)
    nt = mat.node_tree
    b = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Brick Width"].default_value = length
    br.inputs["Row Height"].default_value = width
    br.inputs["Mortar Size"].default_value = 0.002
    br.inputs["Color1"].default_value = (*lin(color), 1)
    br.inputs["Color2"].default_value = (*[v * 0.78 for v in lin(color)], 1)
    br.inputs["Mortar"].default_value = (*[v * 0.4 for v in lin(color)], 1)
    br.inputs["Bias"].default_value = 0.0
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.inputs["Scale"].default_value = 6.0
    wave.inputs["Distortion"].default_value = 6.0
    wave.inputs["Detail"].default_value = 4.0
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.15, 3.0, 1.0)
    mix = nt.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs["Fac"].default_value = 0.18
    nt.links.new(tc.outputs["Object"], br.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], wave.inputs["Vector"])
    nt.links.new(br.outputs["Color"], mix.inputs["Color1"])
    nt.links.new(wave.outputs["Color"], mix.inputs["Color2"])
    nt.links.new(mix.outputs["Color"], b.inputs["Base Color"])
    return mat


M = {
    "hall_floor": concrete("Hall concrete", "#9C9891", 0.45, (0.22, 0.4), 6.0),
    "path": concrete("Path resin", "#D9D5CC", 1.2, (0.18, 0.3), 100.0),
    "terrazzo": material("Terrazzo", "#E4DED3", 0.3, noise=0.25, noise_scale=220, coat=0.2),
    "oak_floor": planks("Oak floor", "#B78B5F"),
    "oak": material("Oak", "#B48A5E", 0.42, noise=0.15, noise_scale=25, bump=0.02),
    "walnut": material("Walnut", "#5E4030", 0.4, noise=0.15, noise_scale=25),
    "carpet": material("Carpet", "#4E4C49", 1.0, noise=0.25, noise_scale=260),
    "rug": material("Wool rug", "#CFC4B2", 1.0, noise=0.2, noise_scale=180),
    "rug_dark": material("Wool rug dark", "#7C6A57", 1.0, noise=0.2, noise_scale=180),
    "hall_wall": material("Hall wall", "#D6D4CF", 0.92, noise=0.04, noise_scale=6),
    "ceiling_dark": material("Dark ceiling", "#2C2D2F", 0.85),
    "white": material("White", "#F1EFEA", 0.6),
    "white_lacq": material("White lacquer", "#ECEAE5", 0.3),
    "facade": material("Facade", "#1E1D1C", 0.75, noise=0.12, noise_scale=2),
    "steel": material("Black steel", "#1C1D1E", 0.4, metallic=1.0),
    "galv": material("Galvanised", "#9A9C9E", 0.45, metallic=1.0, noise=0.1, noise_scale=8),
    "frame": material("Window frame", "#202122", 0.35, metallic=0.8),
    "glass": thin_glass(),
    "stone": material("Stone top", "#E2DED6", 0.22, noise=0.15, noise_scale=60),
    "paving": concrete("Paving", "#A9A59E", 0.8, (0.6, 0.85), 0.6),
    "ground": material("Grass", "#5E6B45", 0.95, noise=0.45, noise_scale=60, bump=0.1),
    "planter": material("Planter", "#4D4B47", 0.6),
    "soil": material("Soil", "#2E241C", 1.0),
    "fabric": material("Lamp shade", "#EFE7D8", 0.9),
    "sign": material("Sign", "#F6F4EF", 0.5),
    "ink": material("Ink", "#202020", 0.5),
    "glow": material("Glow", "#FFE8C4", 0.5, emit=6.0),
    "ceramic": material("Ceramic", "#ECE8E0", 0.25),
    "terracotta": material("Terracotta", "#A9573A", 0.6),
    "letters": material("Letters", "#EDEBE6", 0.4),
}
ROOM_WALL = {
    "cafe": material("Cafe wall", "#C99474", 0.9, noise=0.05, noise_scale=6),
    "lounge": material("Lounge wall", "#A3AE97", 0.9, noise=0.05, noise_scale=6),
    "canopy": material("Canopy room wall", "#ECE6DB", 0.9, noise=0.04, noise_scale=6),
    "reading": material("Reading wall", "#5B6670", 0.9, noise=0.05, noise_scale=6),
    "shop": material("Shop wall", "#E2D3C6", 0.9, noise=0.05, noise_scale=6),
}
ART = [material("Art %d" % i, c, 0.9) for i, c in enumerate(("#C9A66B", "#3E4A5A", "#B3593E", "#E9E2D4", "#7A8B6E"))]

# ---------- photo-scanned surfaces (Poly Haven CC0, 05_models/downloads/polyhaven/textures/) ----------
TEX = os.path.join(PH, "textures")
_IMG = {}


def _img(path, color):
    if path not in _IMG:
        im = bpy.data.images.load(path)
        im.colorspace_settings.name = "sRGB" if color else "Non-Color"
        _IMG[path] = im
    return _IMG[path]


def pbr(name, tex, size, tint=None, tint_range=(0.82, 1.08), bright=1.0, rough=(0.0, 1.0), normal=1.0, bevel=0.0,
        rot=0.0, coat=0.0):
    """Box-projected texture in world metres (one repeat = `size` m). With `tint`, the diffuse is turned to grey and
    only its light/dark variation is kept on top of the tint colour (painted walls, dyed fabric)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    b = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    if coat:
        b.inputs["Coat Weight"].default_value = coat
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / size, 1 / size, 1 / size)
    mp.inputs["Rotation"].default_value = (0, 0, math.radians(rot))
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    d = os.path.join(TEX, tex, tex + "_%s_2k.jpg")

    def tx(kind, color):
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = _img(d % kind, color)
        n.projection = "BOX"
        n.projection_blend = 0.25
        nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
        return n

    dif = tx("diff", True)
    if tint:
        bw = nt.nodes.new("ShaderNodeRGBToBW")
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = 0.0
        mr.inputs["From Max"].default_value = 1.0
        mr.inputs["To Min"].default_value = tint_range[0] - 0.35
        mr.inputs["To Max"].default_value = tint_range[1] + 0.35
        cl = nt.nodes.new("ShaderNodeClamp")
        cl.inputs["Min"].default_value, cl.inputs["Max"].default_value = tint_range
        mix = nt.nodes.new("ShaderNodeMixRGB")
        mix.blend_type = "MULTIPLY"
        mix.inputs["Fac"].default_value = 1.0
        mix.inputs["Color1"].default_value = (*lin(tint), 1)
        nt.links.new(dif.outputs["Color"], bw.inputs["Color"])
        nt.links.new(bw.outputs["Val"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], cl.inputs["Value"])
        nt.links.new(cl.outputs["Result"], mix.inputs["Color2"])
        col_out = mix.outputs["Color"]
    else:
        col_out = dif.outputs["Color"]
    if bright != 1.0:
        hs = nt.nodes.new("ShaderNodeHueSaturation")
        hs.inputs["Value"].default_value = bright
        nt.links.new(col_out, hs.inputs["Color"])
        col_out = hs.outputs["Color"]
    nt.links.new(col_out, b.inputs["Base Color"])
    ro = tx("rough", False)
    rr = nt.nodes.new("ShaderNodeMapRange")
    rr.inputs["To Min"].default_value, rr.inputs["To Max"].default_value = rough
    nt.links.new(ro.outputs["Color"], rr.inputs["Value"])
    nt.links.new(rr.outputs["Result"], b.inputs["Roughness"])
    no = tx("nor_gl", False)
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = normal
    nt.links.new(no.outputs["Color"], nm.inputs["Color"])
    nrm_out = nm.outputs["Normal"]
    if bevel:
        bv = nt.nodes.new("ShaderNodeBevel")
        bv.inputs["Radius"].default_value = bevel
        bv.samples = 6
        nt.links.new(nrm_out, bv.inputs["Normal"])
        nrm_out = bv.outputs["Normal"]
    nt.links.new(nrm_out, b.inputs["Normal"])
    return mat


def plaster(name, tint, bevel=0.004):
    return pbr(name, "painted_plaster_wall", 2.5, tint=tint, tint_range=(0.9, 1.04), rough=(0.75, 0.95), normal=0.35,
               bevel=bevel)


M.update({
    "hall_floor": pbr("Hall concrete", "smooth_concrete_floor", 2.4, tint="#8F8B84", tint_range=(0.8, 1.12), rough=(0.18, 0.5), normal=0.6),
    "path": pbr("Path resin", "smooth_concrete_floor", 2.4, tint="#D8D3C9", tint_range=(0.92, 1.03), rough=(0.15, 0.35),
                normal=0.3),
    "terrazzo": pbr("Terrazzo", "terrazzo_tiles", 1.2, tint="#E3DDD2", tint_range=(0.78, 1.08), rough=(0.15, 0.4), coat=0.15),
    "oak_floor": pbr("Oak floor", "wood_floor", 2.2, rough=(0.25, 0.55), normal=0.8, rot=90, coat=0.1),
    "oak": pbr("Oak", "oak_veneer_01", 1.2, rough=(0.3, 0.6), normal=0.5, bevel=0.003),
    "walnut": pbr("Walnut", "mocha_oak_veneer", 1.2, tint="#6A4733", tint_range=(0.75, 1.2), rough=(0.3, 0.6), normal=0.5, bevel=0.003),
    "carpet": pbr("Carpet", "poly_wool_herringbone", 0.9, tint="#4F4B46", tint_range=(0.75, 1.15), rough=(0.85, 1.0)),
    "rug": pbr("Wool rug", "wool_boucle", 0.7, tint="#D6CCBA", tint_range=(0.8, 1.1), rough=(0.85, 1.0)),
    "rug_dark": pbr("Wool rug dark", "wool_boucle", 0.7, tint="#7E6B56", tint_range=(0.8, 1.15), rough=(0.85, 1.0)),
    "hall_wall": plaster("Hall wall", "#B4B0A9", 0.0),
    "white": plaster("White", "#F2F0EB"),
    "paving": pbr("Paving", "concrete_floor_worn_001", 3.0, bright=1.1, rough=(0.6, 0.9)),
    "facade": pbr("Facade", "smooth_concrete_floor", 3.2, tint="#2B2927", tint_range=(0.8, 1.2), rough=(0.55, 0.8), normal=0.5),
})
ROOM_WALL = {k: plaster(k + " wall", c) for k, c in (("cafe", "#C99474"), ("lounge", "#A3AE97"), ("canopy", "#ECE6DB"),
                                                      ("reading", "#5B6670"), ("shop", "#E2D3C6"))}


# ---------- material realism pass (12-06): joints, rounded edges, wear ----------
def _bsdf(mat):
    return next(nd for nd in mat.node_tree.nodes if nd.type == "BSDF_PRINCIPLED")


def _chain_normal(mat, node, in_name="Normal", out_name="Normal"):
    """Put `node` in front of the BSDF's Normal input, keeping whatever already fed it."""
    nt, b = mat.node_tree, _bsdf(mat)
    old = b.inputs["Normal"].links[0].from_socket if b.inputs["Normal"].is_linked else None
    if old is not None:
        nt.links.new(old, node.inputs[in_name])
    nt.links.new(node.outputs[out_name], b.inputs["Normal"])


def add_bevel(mat, r):
    """Rounded edges at render time: real corners catch a thin line of light; ours were knife-sharp."""
    bv = mat.node_tree.nodes.new("ShaderNodeBevel")
    bv.inputs["Radius"].default_value = r
    bv.samples = 4
    _chain_normal(mat, bv)
    return mat


def add_joints(mat, w, h, plane="xy", mortar=0.35, vary=0.1, depth=0.4, offset=0.0, gap=0.008):
    """A grid of slabs / panels on top of an existing material: dark recessed joints and a slight tone change per
    unit. plane "xy" = floors (object x, y); "wall" = vertical faces (x + y along the wall, z up)."""
    nt, b = mat.node_tree, _bsdf(mat)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sp = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sp.inputs["Vector"])
    cb = nt.nodes.new("ShaderNodeCombineXYZ")
    if plane == "xy":
        nt.links.new(sp.outputs["X"], cb.inputs["X"])
        nt.links.new(sp.outputs["Y"], cb.inputs["Y"])
    else:
        ad = nt.nodes.new("ShaderNodeMath")
        nt.links.new(sp.outputs["X"], ad.inputs[0])
        nt.links.new(sp.outputs["Y"], ad.inputs[1])
        nt.links.new(ad.outputs["Value"], cb.inputs["X"])
        nt.links.new(sp.outputs["Z"], cb.inputs["Y"])
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.offset = offset
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Brick Width"].default_value = w
    br.inputs["Row Height"].default_value = h
    br.inputs["Mortar Size"].default_value = gap
    br.inputs["Mortar Smooth"].default_value = 0.3
    br.inputs["Bias"].default_value = 0.0
    br.inputs["Color1"].default_value = (1, 1, 1, 1)
    br.inputs["Color2"].default_value = (1 - vary, 1 - vary, 1 - vary, 1)
    br.inputs["Mortar"].default_value = (mortar, mortar, mortar, 1)
    nt.links.new(cb.outputs["Vector"], br.inputs["Vector"])
    base = b.inputs["Base Color"].links[0].from_socket if b.inputs["Base Color"].is_linked else None
    mix = nt.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs["Fac"].default_value = 1.0
    if base is not None:
        nt.links.new(base, mix.inputs["Color1"])
    else:
        mix.inputs["Color1"].default_value = b.inputs["Base Color"].default_value
    nt.links.new(br.outputs["Color"], mix.inputs["Color2"])
    nt.links.new(mix.outputs["Color"], b.inputs["Base Color"])
    bp = nt.nodes.new("ShaderNodeBump")                     # brick Fac = 1 in the joint: recess it
    bp.invert = True
    bp.inputs["Strength"].default_value = depth
    bp.inputs["Distance"].default_value = 0.01
    nt.links.new(br.outputs["Fac"], bp.inputs["Height"])
    _chain_normal(mat, bp)
    return mat


def add_wear(mat, scale=0.6, amount=0.12, rough_amount=0.15):
    """Large soft blotches of darker, glossier surface (traffic, damp, cleaning) so no floor or wall reads as new."""
    nt, b = mat.node_tree, _bsdf(mat)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 6.0
    nz.inputs["Roughness"].default_value = 0.6
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = 0.45, 0.7
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Value"])
    dk = nt.nodes.new("ShaderNodeMath")                     # colour multiplier 1 → 1 - amount
    dk.operation = "MULTIPLY_ADD"
    dk.inputs[1].default_value = -amount
    dk.inputs[2].default_value = 1.0
    nt.links.new(ramp.outputs["Result"], dk.inputs[0])
    base = b.inputs["Base Color"].links[0].from_socket if b.inputs["Base Color"].is_linked else None
    mix = nt.nodes.new("ShaderNodeVectorMath")
    mix.operation = "SCALE"
    if base is not None:
        nt.links.new(base, mix.inputs[0])
    else:
        mix.inputs[0].default_value = b.inputs["Base Color"].default_value[:3]
    nt.links.new(dk.outputs["Value"], mix.inputs["Scale"])
    nt.links.new(mix.outputs["Vector"], b.inputs["Base Color"])
    if rough_amount:
        rr = nt.nodes.new("ShaderNodeMath")
        rr.operation = "MULTIPLY_ADD"
        rr.inputs[1].default_value = -rough_amount
        src = b.inputs["Roughness"].links[0].from_socket if b.inputs["Roughness"].is_linked else None
        if src is not None:
            nt.links.new(ramp.outputs["Result"], rr.inputs[0])
            ad = nt.nodes.new("ShaderNodeMath")
            nt.links.new(src, ad.inputs[0])
            nt.links.new(rr.outputs["Value"], ad.inputs[1])
            rr.inputs[2].default_value = 0.0
            nt.links.new(ad.outputs["Value"], b.inputs["Roughness"])
        else:
            rr.inputs[2].default_value = b.inputs["Roughness"].default_value
            nt.links.new(ramp.outputs["Result"], rr.inputs[0])
            nt.links.new(rr.outputs["Value"], b.inputs["Roughness"])
    return mat


# 1. facade: charcoal fibre-cement panels (1.25 x 0.62 m, stack bond) with 8 mm shadow joints, a satin sheen and a
#    tone shift per panel; before it was one near-black concrete skin that read as a CG box
M["facade"] = pbr("Facade", "smooth_concrete_floor", 2.0, tint="#312F2C", tint_range=(0.85, 1.15), rough=(0.4, 0.65), normal=0.4)
add_joints(M["facade"], 1.25, 0.62, plane="wall", mortar=0.3, vary=0.08, depth=0.5)
add_bevel(M["facade"], 0.008)
# 2. court and walk: 60 x 60 cm precast slabs, running bond, worn scan texture underneath and traffic blotches
M["paving"] = pbr("Paving", "concrete_floor_worn_001", 2.4, tint="#ABA79F", tint_range=(0.8, 1.12), rough=(0.6, 0.9), normal=0.6)
add_joints(M["paving"], 0.6, 0.6, plane="xy", mortar=0.5, vary=0.1, depth=0.4, offset=0.5, gap=0.006)
add_wear(M["paving"], 0.35, 0.14, 0.12)
# 3. rounded edges on what the cameras see most: lacquered and stone tops, steel and frames, letters, louver metal
for k, r in (("white_lacq", 0.003), ("stone", 0.003), ("steel", 0.002), ("frame", 0.002), ("letters", 0.003),
             ("galv", 0.002), ("planter", 0.006), ("hall_wall", 0.006)):
    add_bevel(M[k], r)
# 4. interior wear: the hall floor gets slow traffic patches, the walls a faint unevenness
add_wear(M["hall_floor"], 0.35, 0.12, 0.15)
add_wear(M["path"], 0.3, 0.05, 0.08)
for m in ROOM_WALL.values():
    add_wear(m, 0.8, 0.04, 0.0)
add_wear(M["hall_wall"], 0.6, 0.05, 0.0)


# ---------- mesh helpers ----------
def mesh_ob(name, verts, faces, mat, coll):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.materials.append(M[mat] if isinstance(mat, str) else mat)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def box(name, mat, lo, hi, coll=None, rot=0.0, pivot=(0, 0, 0)):
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    ob = mesh_ob(name, v, f, mat, coll or C_SHELL)
    if rot:
        p = Vector(pivot)
        ob.data.transform(Matrix.Translation(p) @ Matrix.Rotation(math.radians(rot), 4, "Z") @ Matrix.Translation(-p))
    return ob


def cyl(name, mat, p, q, r, coll=None, n=20, r2=None, smooth=True):
    p, q = Vector(p), Vector(q)
    d = q - p
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=r, radius2=r if r2 is None else r2, depth=d.length)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M[mat] if isinstance(mat, str) else mat)
    if smooth:
        for poly in me.polygons:
            poly.use_smooth = len(poly.vertices) == 4
    ob = bpy.data.objects.new(name, me)
    (coll or C_SHELL).objects.link(ob)
    ob.matrix_world = Matrix.Translation((p + q) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
    return ob


def ribbon(name, mat, pts, width, z, coll):
    """A flat strip of the given width along a polyline, mitred at the corners."""
    pts = [Vector((x, y)) for x, y in pts]
    verts = []
    for i, p in enumerate(pts):
        if i == 0:
            d = (pts[1] - p).normalized()
            n = Vector((-d.y, d.x))
            s = 1.0
        elif i == len(pts) - 1:
            d = (p - pts[i - 1]).normalized()
            n = Vector((-d.y, d.x))
            s = 1.0
        else:
            d0 = (p - pts[i - 1]).normalized()
            d1 = (pts[i + 1] - p).normalized()
            n0, n1 = Vector((-d0.y, d0.x)), Vector((-d1.y, d1.x))
            n = (n0 + n1).normalized()
            s = 1.0 / max(0.3, n.dot(n0))
        a, b = p + n * width / 2 * s, p - n * width / 2 * s
        verts += [(a.x, a.y, z), (b.x, b.y, z)]
    faces = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(pts) - 1)]
    ob = mesh_ob(name, verts, faces, mat, coll)
    for poly in ob.data.polygons:
        if poly.normal.z < 0:
            poly.flip()
    return ob


# ---------- louver front (native: foldatlas_core, the same code as louver.py, without the door panel) ----------
P = KL.P
PITCH, COLS, STOREY, BASE = KL.PITCH, KL.COLS, KL.STOREY, KL.BASE
FLAT_H = P["m"] * P["w"]
HALF = COLS * PITCH / 2.0
FIN_T = 0.04
FIN_Y0, FIN_Y1 = -0.10, 0.20
SPAN_Y0, GLASS_Y = 0.20, 0.32
FIN_TOP = 6.50
TIER_BASE = [BASE, STOREY + BASE]
GLASS = [(0.0, BASE + FLAT_H), (TIER_BASE[1], TIER_BASE[1] + FLAT_H)]
EDGE = HALF + FIN_T / 2
LM = {
    "pc": material("Polycarbonate", "#F1F0EC", 0.32),
    "score": material("Score", "#C6C3BD", 0.5),
    "alu": material("Aluminium", "#D9DADB", 0.38, metallic=1.0),
    "fin": material("Fin", "#C9CACB", 0.42, metallic=1.0),
    "dark": material("Anodised", "#3A3A3C", 0.4, metallic=1.0),
    "steel": material("Stainless", "#D4D5D6", 0.22, metallic=1.0),
}
pcb = next(nd for nd in LM["pc"].node_tree.nodes if nd.type == "BSDF_PRINCIPLED")
pcb.inputs["Subsurface Weight"].default_value = 0.25
pcb.inputs["Coat Weight"].default_value = 0.3
for k_ in ("alu", "fin", "dark"):
    add_bevel(LM[k_], 0.002)                              # louver frames: rounded edges (12-06 realism pass)
# louver design study (12-06): FA_LOUVER = current | AD | ADE | BDE
#   A champagne anodised sheet, B charcoal (tone on tone), D no projecting fins, E upper storey only, one band
#   standing off the whole 14 m front (the ground floor glass left open). The fold value stays the same everywhere.
LOUVER = os.environ.get("FA_LOUVER", "ADE")          # chosen 12-06: entrance A+D+E, exit A+D (champagne, no fins)
if LOUVER in ("AD", "ADE"):
    LM["pc"] = material("Louver champagne", "#C8B28A", 0.32, metallic=1.0, noise=0.08, noise_scale=30)
    LM["score"] = material("Score champagne", "#9C8865", 0.4, metallic=1.0)
elif LOUVER == "BDE":
    LM["pc"] = material("Louver charcoal", "#3E3C39", 0.42, metallic=0.7, noise=0.08, noise_scale=30)
    LM["score"] = material("Score charcoal", "#2A2927", 0.5, metallic=0.7)
def perforate(mat, pitch=0.006, r=float(os.environ.get('FA_PERF_R', '0.0018'))):
    """Micro-perforated sheet (round holes on a 6 mm grid, ~28 % open): the folded metal lets a soft dappled light
    through, so the fold pattern shows on the floor as light and shade (solid metal let only the slits through)."""
    nt = mat.node_tree
    out = next(nd for nd in nt.nodes if nd.type == "OUTPUT_MATERIAL")
    b = _bsdf(mat)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vo = nt.nodes.new("ShaderNodeTexVoronoi")
    vo.inputs["Scale"].default_value = 1.0 / pitch
    vo.inputs["Randomness"].default_value = 0.0
    nt.links.new(tc.outputs["Object"], vo.inputs["Vector"])
    lt = nt.nodes.new("ShaderNodeMath")
    lt.operation = "LESS_THAN"
    lt.inputs[1].default_value = r / pitch
    nt.links.new(vo.outputs["Distance"], lt.inputs[0])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lt.outputs["Value"], mx.inputs["Fac"])
    nt.links.new(b.outputs["BSDF"], mx.inputs[1])
    nt.links.new(tr.outputs["BSDF"], mx.inputs[2])
    nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])
    return mat


if os.environ.get("FA_PERF"):     # tried 12-06: an even dimmed light washed the pattern out, so off by default
    perforate(LM["pc"])
LOUVER_FINS = LOUVER == "current"
LOUVER_BAND = LOUVER in ("ADE", "BDE")                # the band goes on the entrance front only; the exit keeps both tiers
BAND_OFF = 0.45                                          # the band stands this far in front of the facade line


class Acc:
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

    def build(self, name, xform, coll, thick=None):
        objs = []
        for mat, (v, f) in self.d.items():
            if not f:
                continue
            m = LM.get(mat) or M[mat]
            ob = mesh_ob(name + "_" + mat, v, f, m, coll)
            ob.data.transform(xform)
            if thick and mat in thick:
                mod = ob.modifiers.new("t", "SOLIDIFY")
                mod.thickness = thick[mat]
                mod.offset = 0.0
            objs.append(ob)
        return objs


LOUVER_UNITS = []      # 12-07 web dump: every louver panel, M = panel frame (build_kirigami: Z up, Y outward) -> world


def panel(acc, fold, ox, base, dy=0.0):
    G = core.build_kirigami(dict(P), fold)
    acc.panels = getattr(acc, "panels", []) + [(ox, dy, base)]
    H = G["height"]

    def W(q):
        return Vector((ox - q[0], dy - q[1], base + q[2]))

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
        acc.rod("steel", Vector((x, dy, base - 0.02)), Vector((x, dy, base + H + 0.02)), 0.0015, 8)
    acc.box("alu", (ox - half_bar, dy - 0.012, base - 0.04), (ox + half_bar, dy + 0.012, base))
    acc.box("alu", (ox - half_bar, dy - 0.012, base + H), (ox + half_bar, dy + 0.012, base + H + 0.04))
    return H


def front(name, xform, coll, band=False):
    """One louver front, 14 m wide: the 8.8 m louver bay centred between dark piers. Local: outside is -y.
    band: the upper storey louvers become one band across the whole front, the upper glass runs on behind the
    piers, and the ground floor glass is left open."""
    skin = Acc()
    for c in range(COLS + 1 if LOUVER_FINS else 0):
        x = (c - COLS / 2.0) * PITCH
        skin.box("fin", (x - FIN_T / 2, FIN_Y0, 0.0), (x + FIN_T / 2, FIN_Y1, FIN_TOP))
        for z in (3.16, FIN_TOP - 0.16):
            skin.box("dark", (x - FIN_T / 2 - 0.002, FIN_Y0 - 0.002, z), (x + FIN_T / 2 + 0.002, FIN_Y0 + 0.05, z + 0.14))
    if band:      # one band across the whole front at the upper storey, on slim brackets
        nb = int((2 * HW - 0.1) // PITCH)
        dy = FIN_Y0 - 0.08 - BAND_OFF
        base_ = TIER_BASE[1]          # the band stands on its bottom rail; a lower fold is a shorter sheet (12-07)
        for c in range(nb):
            H = panel(skin, FOLD["louver"], (c - (nb - 1) / 2.0) * PITCH, base_, dy)
        for c in range(nb + 1):
            x = (c - nb / 2.0) * PITCH
            for z in (base_ - 0.02, base_ + H + 0.02):
                skin.box("dark", (x - 0.015, dy, z - 0.015), (x + 0.015, FIN_Y0 - 0.08, z + 0.015))
    else:
        for t in range(2):
            for c in range(COLS):
                if t == 0 and c == KL.DOOR_COL:          # no panel over the door
                    continue
                panel(skin, FOLD["louver"], (c - (COLS - 1) / 2.0) * PITCH, TIER_BASE[t])
    out = skin.build(name + "_skin", xform, coll, {"pc": 0.0015})
    for k_, (ox_, dy_, b_) in enumerate(getattr(skin, "panels", [])):
        LOUVER_UNITS.append({"id": "%s_%d" % (name, k_), "obj": name + "_skin_pc",
                             "M": xform @ Matrix.Translation((ox_, dy_, b_)) @ Matrix.Diagonal((-1, -1, 1, 1))})
    fr = Acc()
    x0, x1 = -EDGE, EDGE
    XW = HW - 0.3                                                        # upper glass runs to here with the band
    for s in (-1, 1):                                                    # piers
        if band:     # the pier opens at the upper storey: glass behind the band, a 0.3 m corner post left
            a_, b_ = min(s * EDGE, s * HW), max(s * EDGE, s * HW)
            fr.box("facade", (a_, FIN_Y0 - 0.08, 0.0), (b_, 0.47, GLASS[1][0]))
            fr.box("facade", (a_, FIN_Y0 - 0.08, GLASS[1][1]), (b_, 0.47, TOP))
            fr.box("facade", (min(s * XW, s * HW), FIN_Y0 - 0.08, GLASS[1][0]), (max(s * XW, s * HW), 0.47, GLASS[1][1]))
            g0, g1 = min(s * EDGE, s * XW), max(s * EDGE, s * XW)
            z0, z1 = GLASS[1]
            fr.quad("glass", [(g0, GLASS_Y, z0), (g1, GLASS_Y, z0), (g1, GLASS_Y, z1), (g0, GLASS_Y, z1)])
            fr.box("facade", (g0, SPAN_Y0, z0 - 0.02), (g1, GLASS_Y - 0.04, z0))          # reveal sill
            x_ = EDGE + PITCH
            while x_ < XW - 0.2:
                fr.box("frame", (s * x_ - 0.03, GLASS_Y - 0.04, z0), (s * x_ + 0.03, GLASS_Y + 0.08, z1))
                x_ += PITCH
            fr.box("frame", (g0, GLASS_Y - 0.04, z0), (g1, GLASS_Y + 0.08, z0 + 0.05))
            fr.box("frame", (g0, GLASS_Y - 0.04, z1 - 0.05), (g1, GLASS_Y + 0.08, z1))
        else:
            fr.box("facade", (min(s * EDGE, s * HW), FIN_Y0 - 0.08, 0.0), (max(s * EDGE, s * HW), 0.47, TOP))
    fr.box("facade", (x0, FIN_Y0 - 0.08, FIN_TOP), (x1, 0.47, TOP))
    for z0, z1 in ((GLASS[0][1], GLASS[1][0]), (GLASS[1][1], FIN_TOP)):
        fr.box("facade", (x0, SPAN_Y0, z0), (x1, GLASS_Y + 0.15, z1))
    dx = (KL.DOOR_COL - (COLS - 1) / 2.0) * PITCH
    for t_, (z0, z1) in enumerate(GLASS):
        if t_ == 0:      # leave the door opening (and its transom) out of the ground-floor glass
            for a, b, za in ((x0, dx - 0.55, z0), (dx + 0.55, x1, z0), (dx - 0.55, dx + 0.55, KL.DOOR_HEAD)):
                fr.quad("glass", [(a, GLASS_Y, za), (b, GLASS_Y, za), (b, GLASS_Y, z1), (a, GLASS_Y, z1)])
        else:
            fr.quad("glass", [(x0, GLASS_Y, z0), (x1, GLASS_Y, z0), (x1, GLASS_Y, z1), (x0, GLASS_Y, z1)])
        for c in range(COLS + 1):
            x = (c - COLS / 2.0) * PITCH
            fr.box("frame", (x - 0.03, GLASS_Y - 0.04, z0), (x + 0.03, GLASS_Y + 0.08, z1))
        fr.box("frame", (x0, GLASS_Y - 0.04, z0), (x1, GLASS_Y + 0.08, z0 + 0.05))
        fr.box("frame", (x0, GLASS_Y - 0.04, z1 - 0.05), (x1, GLASS_Y + 0.08, z1))
    for a, b in ((-0.58, -0.52), (0.52, 0.58)):
        fr.box("frame", (dx + a, GLASS_Y - 0.06, 0.0), (dx + b, GLASS_Y + 0.08, KL.DOOR_HEAD))
    fr.box("frame", (dx - 0.58, GLASS_Y - 0.06, KL.DOOR_HEAD - 0.06), (dx + 0.58, GLASS_Y + 0.08, KL.DOOR_HEAD))
    fr.box("dark", (dx - 0.62, GLASS_Y + 0.08, KL.DOOR_HEAD - 0.16), (dx + 0.62, GLASS_Y + 0.16, KL.DOOR_HEAD))   # door operator
    fr.box("dark", (dx - 0.05, GLASS_Y - 0.07, KL.DOOR_HEAD - 0.05), (dx + 0.05, GLASS_Y - 0.05, KL.DOOR_HEAD - 0.02))  # sensor
    # automatic sliding door: two leaves on the inside of the frame, each slides 0.56 m to its side
    # (the walkthrough opens them as the camera comes near: objects <name>_DoorL / _DoorR, prop slide = local x)
    for side, tag in ((-1, "L"), (1, "R")):
        lf = Acc()
        a, b = (dx - 0.55, dx + 0.005) if side < 0 else (dx - 0.005, dx + 0.55)
        y0_, y1_ = GLASS_Y + 0.09, GLASS_Y + 0.13
        lf.quad("glass", [(a, (y0_ + y1_) / 2, 0.03), (b, (y0_ + y1_) / 2, 0.03), (b, (y0_ + y1_) / 2, KL.DOOR_HEAD - 0.17),
                          (a, (y0_ + y1_) / 2, KL.DOOR_HEAD - 0.17)])
        lf.box("frame", (a, y0_, 0.0), (b, y1_, 0.06))
        lf.box("frame", (a, y0_, KL.DOOR_HEAD - 0.2), (b, y1_, KL.DOOR_HEAD - 0.17))
        lf.box("frame", (a, y0_, 0.0), (a + 0.04, y1_, KL.DOOR_HEAD - 0.17))
        lf.box("frame", (b - 0.04, y0_, 0.0), (b, y1_, KL.DOOR_HEAD - 0.17))
        for ob_ in lf.build(name + "_Door" + tag, xform, coll):
            ob_["slide"] = tuple(xform.to_3x3() @ Vector((side * 0.56, 0.0, 0.0)))
            ob_["door_xy"] = tuple((xform @ Vector((dx, GLASS_Y, 0.0))).xy)
            out.append(ob_)
    fr.box("facade", (dx - 0.62, FIN_Y0 - 0.30, KL.DOOR_HEAD), (dx + 0.62, SPAN_Y0, KL.DOOR_BASE - 0.04))
    fr.box("frame", (dx - 1.1, -1.6, -0.01), (dx + 1.1, -0.2, 0.012))          # door mat outside
    for s in (-1, 1):                                                    # pale lining inside
        a_, b_ = min(s * EDGE, s * (HW - T)), max(s * EDGE, s * (HW - T))
        if band:
            fr.box("hall_wall", (a_, 0.47, 0.0), (b_, 0.49, GLASS[1][0]))
            fr.box("hall_wall", (a_, 0.47, GLASS[1][1]), (b_, 0.49, HH))
        else:
            fr.box("hall_wall", (a_, 0.47, 0.0), (b_, 0.49, HH))
    for z0, z1 in ((GLASS[0][1], GLASS[1][0]), (GLASS[1][1], HH)):
        fr.box("hall_wall", (x0, 0.47, z0), (x1, 0.49, z1))
    out += fr.build(name + "_frame", xform, coll)
    return out


def xf(t, rot):
    return Matrix.Translation(t) @ Matrix.Rotation(math.radians(rot), 4, "Z")


# ---------- the shell of one building (x ox..ox+L) ----------
CLER = []      # the side clerestory windows were removed at the user's request (sun enters through the louver fronts only)
CZ = (4.4, 6.0)


def long_wall(name, ox, side, coll):
    """A long wall y = side*(HW-T)..side*HW with high clerestory windows; dark outside, pale inside."""
    yi, yo = side * (HW - T), side * HW
    ya, yb = min(yi, yo), max(yi, yo)
    x0, x1 = ox + 0.47, ox + L - 0.47
    cuts = sorted({x0, x1} | {ox + a for a, b in CLER} | {ox + b for a, b in CLER})
    for a, b in zip(cuts, cuts[1:]):
        mid = (a + b) / 2
        win = any(ox + wa < mid < ox + wb for wa, wb in CLER)
        spans = [(0.0, CZ[0]), (CZ[1], TOP)] if win else [(0.0, TOP)]
        for za, zb in spans:
            box(name, "hall_wall", (a, ya + (0.03 if side < 0 else 0), za), (b, yb - (0.03 if side > 0 else 0), zb), coll)
            if side > 0:
                box(name + "_clad", "facade", (a, yb - 0.03, za), (b, yb, zb), coll)
            else:
                box(name + "_clad", "facade", (a, ya, za), (b, ya + 0.03, zb), coll)
    for wa, wb in CLER:
        a, b = ox + wa, ox + wb
        ym = side * (HW - 0.12)
        for z in CZ:
            box(name + "_frame", "frame", (a, ym - 0.04, z - 0.03), (b, ym + 0.04, z + 0.03), coll)
        for k in range(4):
            xk = a + (b - a) * k / 3
            box(name + "_frame", "frame", (xk - 0.03, ym - 0.04, CZ[0]), (xk + 0.03, ym + 0.04, CZ[1]), coll)
        box(name + "_glass", "glass", (a, ym - 0.004, CZ[0]), (b, ym + 0.004, CZ[1]), coll)
        box(name + "_sill", "hall_wall", (a, min(yi, ym), CZ[0] - 0.02), (b, max(yi, ym), CZ[0]), coll)


def shell(ox, coll):
    box("Floor", "hall_floor", (ox, -HW, -0.06), (ox + L, HW, 0.0), coll)
    box("Ceiling", "ceiling_dark", (ox + 0.4, -HW + T, HH), (ox + L - 0.4, HW - T, HH + 0.02), coll)
    box("Roof", "facade", (ox, -HW, HH + 0.02), (ox + L, HW, TOP), coll)
    long_wall("WallN", ox, 1, coll)
    long_wall("WallS", ox, -1, coll)
    front("FrontE", xf((ox + L, 0, 0), 90), coll, LOUVER_BAND)       # entrance, facing east
    front("FrontW", xf((ox, 0, 0), -90), coll)          # exit, facing west
    for k in range(7):                                  # steel beams across the hall, ducts along it
        x = ox + 2.0 + k * 5.65
        box("Beam", "ceiling_dark", (x - 0.1, -HW + T, HH - 0.55), (x + 0.1, HW - T, HH), coll)
        box("BeamFl", "ceiling_dark", (x - 0.13, -HW + T, HH - 0.57), (x + 0.13, HW - T, HH - 0.53), coll)
    for y, r in ((3.4, 0.32), (-3.6, 0.25)):
        cyl("Duct", "galv", (ox + 1.0, y, HH - 0.9), (ox + L - 1.0, y, HH - 0.9), r, coll, 28)
        for k in range(8):
            x = ox + 2.5 + k * 4.8
            cyl("DuctHang", "steel", (x, y, HH - 0.9 + r), (x, y, HH), 0.008, coll, 6)


shell(0.0, C_SHELL)
shell(BX, C_B)
shell(L + COURT, C_B)
DX = BX - (L + COURT)      # building D, west of B: seen through B's exit at the loop seam, as B is seen through A's exit
shell(DX, C_B)

# outside: gravel field, paved courtyards, planters with trees, benches
box("Ground", "ground", (-600, -600, -0.08), (600, 600, -0.05), C_SHELL)       # turned to asphalt in the city block below
for xa, xb in ((L, L + COURT), (-COURT, 0.0), (BX - COURT, BX), (DX - COURT, DX)):
    box("Court", "paving", (xa, -HW - 4.0, -0.06), (xb, HW + 4.0, -0.01), C_SHELL)
box("Walk", "paving", (DX - COURT, -HW - 4.0, -0.06), (L + COURT, -HW - 1.5, -0.01), C_SHELL)


# ---------- city block (12-06): the showroom row is one side of a street, not a pavilion on an open field ----------
# Only what the cameras see: the two 50 m stretches of street beside building A and the court in front of building B
# (one period of the walk, repeated once so the loop seam matches). Across a 6 m two-way road on both sides: a street
# wall of 3-6 storey neighbours with recessed windows, shopfronts, cornices and some balconies, a taller row behind;
# paver sidewalks with granite kerbs, a yellow centre line, a zebra crossing at each court and street lamps.
C_CITY = col("City")


def brick_mat(name, c1, c2, mortar="#B9B2A6"):
    """Procedural brick on the vertical faces (object x / z), stretcher bond, 0.24 x 0.075 m."""
    mat = material(name, c1, 0.85)
    nt = mat.node_tree
    b = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sp = nt.nodes.new("ShaderNodeSeparateXYZ")
    cb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(tc.outputs["Object"], sp.inputs["Vector"])
    ad = nt.nodes.new("ShaderNodeMath")
    ad.operation = "ADD"                                    # x + y: the gable ends get bricks too
    nt.links.new(sp.outputs["X"], ad.inputs[0])
    nt.links.new(sp.outputs["Y"], ad.inputs[1])
    nt.links.new(ad.outputs["Value"], cb.inputs["X"])
    nt.links.new(sp.outputs["Z"], cb.inputs["Y"])
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Brick Width"].default_value = 0.24
    br.inputs["Row Height"].default_value = 0.075
    br.inputs["Mortar Size"].default_value = 0.008
    br.inputs["Color1"].default_value = (*lin(c1), 1)
    br.inputs["Color2"].default_value = (*lin(c2), 1)
    br.inputs["Mortar"].default_value = (*lin(mortar), 1)
    nt.links.new(cb.outputs["Vector"], br.inputs["Vector"])
    nt.links.new(br.outputs["Color"], b.inputs["Base Color"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.25
    nt.links.new(br.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return mat


def window_glass(name, tint, emit_col=None, emit=0.0):
    mat = material(name, tint, 0.06)
    b = next(nd for nd in mat.node_tree.nodes if nd.type == "BSDF_PRINCIPLED")
    b.inputs["Specular IOR Level"].default_value = 0.8
    if emit:                                                 # shopfronts: a warm lit interior behind the glass
        b.inputs["Emission Color"].default_value = (*lin(emit_col), 1)
        b.inputs["Emission Strength"].default_value = emit
    return mat

def paver_mat(name, c1, c2, w=0.4, h=0.2, mortar="#5E5B56"):
    """Concrete pavers on horizontal faces (object x / y), running bond."""
    mat = material(name, c1, 0.8)
    nt = mat.node_tree
    b = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Brick Width"].default_value = w
    br.inputs["Row Height"].default_value = h
    br.inputs["Mortar Size"].default_value = 0.006
    br.inputs["Color1"].default_value = (*lin(c1), 1)
    br.inputs["Color2"].default_value = (*lin(c2), 1)
    br.inputs["Mortar"].default_value = (*lin(mortar), 1)
    nt.links.new(tc.outputs["Object"], br.inputs["Vector"])
    nz = nt.nodes.new("ShaderNodeTexNoise")                 # weathering
    nz.inputs["Scale"].default_value = 3.0
    mix = nt.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs["Fac"].default_value = 0.25
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nt.links.new(br.outputs["Color"], mix.inputs["Color1"])
    nt.links.new(nz.outputs["Fac"], mix.inputs["Color2"])
    nt.links.new(mix.outputs["Color"], b.inputs["Base Color"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.3
    nt.links.new(br.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return mat


M.update({
    "asphalt": material("Asphalt", "#38383A", 0.88, noise=0.3, noise_scale=140, bump=0.08),
    "nb_brick_red": brick_mat("Brick red", "#8A4B3A", "#76402F", "#A9A194"),
    "nb_brick_buff": brick_mat("Brick buff", "#B9A182", "#A88F72", "#C9C0B2"),
    "nb_brick_dark": brick_mat("Brick dark", "#4E4540", "#433B36", "#77716A"),
    "nb_concrete": pbr("NB concrete", "smooth_concrete_floor", 3.0, tint="#B3AFA7", tint_range=(0.85, 1.1), rough=(0.6, 0.85), normal=0.4),
    "nb_render": plaster("NB render", "#DCD5C8", 0.0),
    "nb_render_grey": plaster("NB render grey", "#9A9C99", 0.0),
    "nb_frame": material("NB frame", "#232426", 0.45, metallic=0.5),
    "nb_trim": material("NB trim", "#D3CEC4", 0.7),
    "nb_glass": window_glass("NB glass", "#20272D"),
    "nb_blind": material("NB blind", "#D9D0BF", 0.9),                 # a lowered blind behind some windows
    "nb_shop": window_glass("NB shop glass", "#1E1F21", "#FFD9A8", 0.12),
    "nb_awning": material("NB awning", "#3D4A45", 0.85),
    "nb_awning2": material("NB awning red", "#7A2E26", 0.85),
    "paver": paver_mat("Sidewalk pavers", "#A19D95", "#948F87"),
    "kerb": material("Granite kerb", "#B4B1AA", 0.6, noise=0.3, noise_scale=180),
    "line_yellow": material("Road line yellow", "#D9A62B", 0.6),
    "line_white": material("Road line white", "#E6E4DE", 0.6),
})
import random
for k_ in ("nb_brick_red", "nb_brick_buff", "nb_brick_dark", "nb_concrete", "nb_trim", "kerb"):
    add_bevel(M[k_], 0.01)
add_wear(M["asphalt"], 0.15, 0.12, 0.1)
CITY = random.Random(1206)
WALLS = ["nb_brick_red", "nb_concrete", "nb_brick_buff", "nb_render", "nb_brick_dark", "nb_render_grey"]
ROAD_IN, ROAD_OUT, WALK_W = HW + 4.0, HW + 10.0, 3.0     # plaza edge 11 m, road to 17 m, far sidewalk to 20 m
ROAD_Z = -0.15                                           # the road sits a kerb below the sidewalks
PERIOD_X = L + COURT                                     # the street repeats with the showroom row (50 m)
SKIN = 0.35                                              # facade depth: windows sit 0.2 m back from the wall face


def neighbour(acc, x0, x1, s, depth, floors, wall):
    """One street-wall building between x0 and x1 (s = +1 north row, -1 south row): a ground-floor shopfront with
    a sign band, upper floors of recessed windows between piers and spandrels, a cornice and a parapet."""
    def yb(a, b):                                        # a band at a and b metres in from the facade line
        return (min(s * (yf + a), s * (yf + b)), max(s * (yf + a), s * (yf + b)))
    yf = ROAD_OUT + WALK_W
    gf, fh = 4.4, CITY.uniform(3.1, 3.4)
    top = gf + (floors - 1) * fh
    y0, y1 = yb(SKIN, depth)
    acc.box(wall, (x0, y0, 0.0), (x1, y1, top))                                   # the body behind the facade
    pitch = CITY.choice((2.6, 3.0, 3.4))
    ww = pitch * CITY.uniform(0.5, 0.62)
    wh = CITY.uniform(1.6, 2.0)
    n = max(1, int((x1 - x0 - 1.6) // pitch))
    xs = [(x0 + x1) / 2 + (k - (n - 1) / 2) * pitch for k in range(n)]
    f0, f1 = yb(0.0, SKIN)
    # ground floor: end piers, a recessed shopfront, the sign band above
    acc.box(wall, (x0, f0, 0.0), (x0 + 0.5, f1, gf))
    acc.box(wall, (x1 - 0.5, f0, 0.0), (x1, f1, gf))
    acc.box(wall, (x0, f0, 3.5), (x1, f1, gf))
    g0, g1 = yb(SKIN - 0.05, SKIN)
    acc.box("nb_shop", (x0 + 0.5, g0, 0.0), (x1 - 0.5, g1, 3.5))
    m0, m1 = yb(SKIN - 0.1, SKIN - 0.05)
    m = x0 + 0.5
    while m < x1 - 0.5:
        acc.box("nb_frame", (m, m0, 0.0), (m + 0.08, m1, 3.5))
        m += CITY.choice((1.8, 2.2, 2.6))
    acc.box("nb_frame", (x0 + 0.5, m0, 2.7), (x1 - 0.5, m1, 2.78))                # transom
    if CITY.random() < 0.5:                                                       # a fabric awning over the shop
        a0, a1 = yb(-1.3, 0.0)
        acc.box(CITY.choice(("nb_awning", "nb_awning2")), (x0 + 0.6, a0, 3.05), (x1 - 0.6, a1, 3.12))
    # upper floors
    balcony = CITY.random() < 0.3
    for f in range(1, floors):
        zb = gf + (f - 1) * fh
        zw0 = zb + 0.85
        zw1 = min(zw0 + wh, zb + fh - 0.25)
        acc.box(wall, (x0, f0, zb), (x1, f1, zw0))                                # spandrel
        acc.box(wall, (x0, f0, zw1), (x1, f1, zb + fh))                           # head
        edges = [x0] + [v for cx in xs for v in (cx - ww / 2, cx + ww / 2)] + [x1]
        for k in range(0, len(edges), 2):                                         # piers between the windows
            acc.box(wall, (edges[k], f0, zw0), (edges[k + 1], f1, zw1))
        for cx in xs:
            gl0, gl1 = yb(0.2, 0.22)
            acc.box("nb_blind" if CITY.random() < 0.2 else "nb_glass", (cx - ww / 2, gl0, zw0), (cx + ww / 2, gl1, zw1))
            fr0, fr1 = yb(0.18, 0.2)
            acc.box("nb_frame", (cx - 0.02, fr0, zw0), (cx + 0.02, fr1, zw1))     # mullion
            s0, s1 = yb(-0.05, 0.2)
            acc.box("nb_trim", (cx - ww / 2 - 0.04, s0, zw0 - 0.06), (cx + ww / 2 + 0.04, s1, zw0))   # sill
            if balcony:
                b0, b1 = yb(-1.1, 0.0)
                acc.box("nb_trim", (cx - ww / 2 - 0.3, b0, zb + 0.1), (cx + ww / 2 + 0.3, b1, zb + 0.25))
                r0, r1 = yb(-1.1, -1.06)
                acc.box("nb_frame", (cx - ww / 2 - 0.3, r0, zb + 0.25), (cx + ww / 2 + 0.3, r1, zb + 1.25))
    # cornice and parapet
    c0, c1 = yb(-0.25, depth)
    acc.box("nb_trim", (x0, c0, top), (x1, c1, top + 0.3))
    p0, p1 = yb(0.0, depth)
    acc.box(wall, (x0, p0, top + 0.3), (x1, p0 + 0.25 if s > 0 else p1, top + 1.0))
    if CITY.random() < 0.6:                                                       # rooftop plant room
        r0, r1 = yb(depth * 0.4, depth * 0.8)
        cx = CITY.uniform(x0 + 2, x1 - 4)
        acc.box("nb_render_grey", (cx, r0, top + 0.3), (cx + 3.0, r1, top + 2.6))


def street_lamp(acc, x, y, s):
    """A slim steel pole, 6 m, with an arm reaching over the road."""
    acc.rod("nb_frame", Vector((x, y, 0.0)), Vector((x, y, 6.0)), 0.07, 12)
    acc.rod("nb_frame", Vector((x, y, 5.9)), Vector((x, y - s * 1.4, 6.1)), 0.04, 8)
    acc.box("nb_frame", (x - 0.25, min(y - s * 1.2, y - s * 1.7), 5.95), (x + 0.25, max(y - s * 1.2, y - s * 1.7), 6.12))
    LAMP_HEADS.append((x, y - s * 1.45, 5.93))


LAMP_HEADS = []


acc = Acc()
for s in (-1, 1):
    # one period of lots, widths summing to exactly 50 m
    widths, left = [], PERIOD_X
    while left > 0:
        w = CITY.choice((10.0, 12.0, 14.0, 16.0))
        if left - w < 9.0:
            w = left
        widths.append(w)
        left -= w
    x = 0.0
    for w in widths:
        floors = CITY.choice((4, 4, 5, 5, 6)) if s > 0 else CITY.choice((3, 4, 4, 5))
        neighbour(acc, x, x + w, s, CITY.uniform(12.0, 16.0), floors, CITY.choice(WALLS))
        x += w
    # the row behind: taller, plainer blocks that close the sky gaps over the low neighbours
    for x, w in ((0.0, 17.0), (17.0, 16.0), (33.0, 17.0)):
        h = CITY.uniform(18.0, 28.0)
        y0 = ROAD_OUT + WALK_W + 18.0
        acc.box(CITY.choice(("nb_concrete", "nb_render_grey", "nb_brick_dark")), (x, min(s * y0, s * (y0 + 16)), 0.0), (x + w, max(s * y0, s * (y0 + 16)), h))
    # sidewalks and kerbs: our side (between the showroom row and the road) and the far side
    a, b_ = sorted((s * HW, s * (ROAD_IN - 0.15)))
    acc.box("paver", (0.0, a, ROAD_Z), (PERIOD_X, b_, -0.012))
    a, b_ = sorted((s * (ROAD_IN - 0.15), s * ROAD_IN))
    acc.box("kerb", (0.0, a, ROAD_Z), (PERIOD_X, b_, 0.0))
    a, b_ = sorted((s * ROAD_OUT, s * (ROAD_OUT + 0.15)))
    acc.box("kerb", (0.0, a, ROAD_Z), (PERIOD_X, b_, 0.0))
    a, b_ = sorted((s * (ROAD_OUT + 0.15), s * (ROAD_OUT + WALK_W)))
    acc.box("paver", (0.0, a, ROAD_Z), (PERIOD_X, b_, 0.0))
    # road markings: a double yellow centre line (broken at the crossing), a zebra crossing at the court
    yc = s * (ROAD_IN + ROAD_OUT) / 2
    zx0, zx1 = L + COURT / 2 - 2.0, L + COURT / 2 + 2.0
    for x0_, x1_ in ((0.0, zx0 - 1.0), (zx1 + 1.0, PERIOD_X)):
        for dy in (-0.12, 0.12):
            acc.box("line_yellow", (x0_, yc + dy - 0.06, ROAD_Z), (x1_, yc + dy + 0.06, ROAD_Z + 0.004))
    y = ROAD_IN + 0.4
    while y < ROAD_OUT - 0.3:
        a, b_ = sorted((s * y, s * (y + 0.45)))
        acc.box("line_white", (zx0, a, ROAD_Z), (zx1, b_, ROAD_Z + 0.004))
        y += 0.9
    # street lamps on both kerbs, staggered
    for lx in (12.5, 37.5):
        street_lamp(acc, lx, s * (ROAD_IN - 0.5), s)
    street_lamp(acc, 25.0, s * (ROAD_OUT + 0.6), -s)
tile = acc.build("Street", Matrix.Identity(4), C_CITY)
for ob in tile:              # the period west of A as well (B's street, seen at the loop seam): shared meshes
    cp = ob.copy()
    cp.location = (-PERIOD_X, 0.0, 0.0)
    C_CITY.objects.link(cp)
gr = bpy.data.objects["Ground"]                          # the road: the ground plane, lowered a kerb's height
gr.data.materials[0] = M["asphalt"]
gr.location.z = ROAD_Z + 0.05
# ---------- assets ----------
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


def put(aid, x, y, face=0.0, z=0.0, s=1.0, coll=None):
    """face: degrees the front turns from south (-y): 0 south, 90 east, 180 north, -90 west."""
    ob = bpy.data.objects.new(aid, None)
    ob.instance_type = "COLLECTION"
    ob.instance_collection = asset(aid)
    ob.location = (x, y, z)
    ob.rotation_euler = (0, 0, math.radians(face))
    ob.scale = (s, s, s)
    (coll or C_FURN).objects.link(ob)
    return ob


def table(name, x, y, sx, sy, h, top="oak", leg="steel", rot=0.0):
    t = 0.035
    box(name, top, (x - sx / 2, y - sy / 2, h - t), (x + sx / 2, y + sy / 2, h), C_FURN, rot, (x, y, 0))
    for dx in (-1, 1):
        for dy in (-1, 1):
            px, py = x + dx * (sx / 2 - 0.08), y + dy * (sy / 2 - 0.08)
            box(name + "_leg", leg, (px - 0.02, py - 0.02, 0), (px + 0.02, py + 0.02, h - t), C_FURN, rot, (x, y, 0))


def floor_lamp(x, y, h=1.55):
    cyl("LampBase", "steel", (x, y, 0), (x, y, 0.02), 0.16, C_FURN)
    cyl("LampRod", "steel", (x, y, 0.02), (x, y, h - 0.15), 0.01, C_FURN, 8)
    sh = cyl("LampShade", "fabric", (x, y, h - 0.3), (x, y, h), 0.22, C_FURN, 32, r2=0.17)
    li = bpy.data.lights.new("LampBulb", "POINT")
    li.energy, li.shadow_soft_size, li.color = 30, 0.05, lin("#FFD9A8")
    ob = bpy.data.objects.new("LampBulb", li)
    C_LIGHT.objects.link(ob)
    ob.location = (x, y, h - 0.17)


def art(name, x, y, z, w, h, side, mats):
    """A framed print flat on a wall facing side (+1 north / -1 south / 'e' / 'w')."""
    d = 0.03
    if side in (1, -1):
        y0 = y if side > 0 else y - d
        box(name, "walnut", (x - w / 2, y0, z), (x + w / 2, y0 + d, z + h), C_FURN)
        yf = y0 + d + 0.001 if side > 0 else y0 - 0.001
        inner = (w - 0.12) / len(mats)
        for i, m in enumerate(mats):
            xa = x - w / 2 + 0.06 + i * inner
            box(name + "_p", m, (xa, yf - 0.001, z + 0.06), (xa + inner, yf + 0.001, z + h - 0.06), C_FURN)
    else:
        x0 = x if side == "e" else x - d
        box(name, "walnut", (x0, y - w / 2, z), (x0 + d, y + w / 2, z + h), C_FURN)
        xf_ = x0 + d + 0.001 if side == "e" else x0 - 0.001
        inner = (w - 0.12) / len(mats)
        for i, m in enumerate(mats):
            ya = y - w / 2 + 0.06 + i * inner
            box(name + "_p", m, (xf_ - 0.001, ya, z + 0.06), (xf_ + 0.001, ya + inner, z + h - 0.06), C_FURN)


import random
BOOKS = [material("Book %d" % i, c, 0.7) for i, c in enumerate(
    ("#2F3B4C", "#A04A32", "#D8CDB8", "#5D6B4E", "#C19A4B", "#3B3633", "#8C9AA3", "#E8E3D9"))]
for i, m in enumerate(BOOKS):
    M["book%d" % i] = m


def bookcase(name, x, y, face, w=0.9, h=2.0, d=0.34, frame="white_lacq", vases=0.25, seed=0, fill=0.75):
    """An open bookcase, front to local -y, filled with books and a few vases. face as in put()."""
    rnd = random.Random(seed)
    acc = Acc()
    t = 0.022
    acc.box(frame, (-w / 2, -d / 2, 0.0), (-w / 2 + t, d / 2, h))
    acc.box(frame, (w / 2 - t, -d / 2, 0.0), (w / 2, d / 2, h))
    acc.box(frame, (-w / 2, d / 2 - 0.008, 0.0), (w / 2, d / 2, h))
    n = max(3, round(h / 0.38))
    levels = [0.06 + k * (h - 0.06) / n for k in range(n + 1)]
    for z in levels:
        acc.box(frame, (-w / 2 + t, -d / 2, z - t), (w / 2 - t, d / 2, z))
    acc.box(frame, (-w / 2 + t, -d / 2, 0.0), (w / 2 - t, -d / 2 + t, 0.06))
    for z0, z1 in zip(levels, levels[1:]):
        xa = -w / 2 + t + 0.01
        xend = w / 2 - t - 0.01
        span = z1 - z0 - t
        while xa < xend - 0.03:
            r = rnd.random()
            if r > fill:                               # a gap
                xa += rnd.uniform(0.05, 0.2)
                continue
            if r < vases * fill and xend - xa > 0.16:  # a vase or a bowl
                rad = rnd.uniform(0.04, 0.07)
                vh = rnd.uniform(0.08, min(0.28, span - 0.04))
                cx = xa + rad + 0.01
                c = cyl(name + "_vase", rnd.choice(("ceramic", "terracotta", "ink")),
                        (cx, 0.0, z0), (cx, 0.0, z0 + vh), rad, C_FURN, 20, r2=rad * rnd.uniform(0.55, 1.0))
                c.matrix_world = xf((x, y, 0), face) @ c.matrix_world
                xa += 2 * rad + 0.03
                continue
            run = rnd.randint(4, 12)
            for _ in range(run):
                bw = rnd.uniform(0.018, 0.045)
                if xa + bw > xend:
                    break
                bh = rnd.uniform(0.6, 0.9) * min(0.32, span - 0.02)
                bd = rnd.uniform(0.17, 0.24)
                acc.box("book%d" % rnd.randrange(len(BOOKS)), (xa, -d / 2 + 0.03, z0), (xa + bw, -d / 2 + 0.03 + bd, z0 + bh))
                xa += bw + 0.002
            if rnd.random() < 0.3 and xend - xa > 0.25:        # a lying stack
                for k in range(rnd.randint(2, 4)):
                    acc.box("book%d" % rnd.randrange(len(BOOKS)), (xa + 0.01, -d / 2 + 0.04, z0 + k * 0.03),
                            (xa + 0.23, -d / 2 + 0.2, z0 + (k + 1) * 0.03 - 0.002))
                xa += 0.26
            xa += rnd.uniform(0.0, 0.05)
    return acc.build(name, xf((x, y, 0), face), C_FURN)


def front_letters(xform, coll, text="FOLD ATLAS", low=False):
    cu = bpy.data.curves.new("Letters", "FONT")
    cu.body = text
    cu.size = 0.36
    cu.extrude = 0.02
    cu.align_x = "CENTER"
    ob = bpy.data.objects.new("Letters", cu)
    ob.data.materials.append(M["letters"])
    coll.objects.link(ob)
    ob.matrix_world = xform @ Matrix.Translation((5.72, FIN_Y0 - 0.12, 2.5 if low else 5.7)) @ Matrix.Rotation(math.radians(90), 4, "X")


for ox in (DX, BX, 0.0, L + COURT):
    front_letters(xf((ox + L, 0, 0), 90), C_SHELL, low=LOUVER_BAND)
    front_letters(xf((ox, 0, 0), -90), C_SHELL)


def sign(num, label, x, y, z=3.7):
    """A hanging room sign facing the oncoming walker (east)."""
    box("Sign", "sign", (x - 0.02, y - 0.45, z), (x + 0.02, y + 0.45, z + 0.62), C_FURN)
    for dy in (-0.35, 0.35):
        cyl("SignWire", "steel", (x, y + dy, z + 0.62), (x, y + dy, HH - 0.55), 0.003, C_FURN, 6)
    for text, size, dz in ((num, 0.28, 0.24), (label, 0.09, 0.08)):
        cu = bpy.data.curves.new("SignText", "FONT")
        cu.body = text
        cu.size = size
        cu.align_x = "CENTER"
        ob = bpy.data.objects.new("SignText", cu)
        ob.data.materials.append(M["ink"])
        C_FURN.objects.link(ob)
        ob.location = (x + 0.022, y, z + dz)
        ob.rotation_euler = (math.radians(90), 0, math.radians(90))


# ---------- room sets: 3.0 m walls, open on top and to the path ----------
RH = 3.0
YF = 1.7          # front edge of the side rooms (|y|)
YB = HW - T       # 6.7: inner face of the long wall


def roomset(key, x0, x1, side, floor_mat, depth_to=2.5):
    s = side
    yb0, yb1 = s * (YB - 0.12), s * YB
    m = ROOM_WALL[key]
    box("Floor_" + key, floor_mat, (x0, min(s * YF, s * YB), 0.0), (x1, max(s * YF, s * YB), 0.014), C_ROOM)
    box("Back_" + key, m, (x0, min(yb0, yb1), 0.0), (x1, max(yb0, yb1), RH), C_ROOM)
    box("BackCap_" + key, "white", (x0, min(yb0, yb1), RH), (x1, max(yb0, yb1), RH + 0.02), C_ROOM)
    for xw in (x0, x1):
        a, b = s * depth_to, s * (YB - 0.12)
        box("Side_" + key, m, (xw - 0.06, min(a, b), 0.0), (xw + 0.06, max(a, b), RH), C_ROOM)
        box("SideCap_" + key, "white", (xw - 0.06, min(a, b), RH), (xw + 0.06, max(a, b), RH + 0.02), C_ROOM)
        box("SideEnd_" + key, "white", (xw - 0.06, s * depth_to - 0.01, 0.0), (xw + 0.06, s * depth_to + 0.01, RH + 0.02), C_ROOM)
    box("Skirt_" + key, "white", (x0, min(yb0, yb0 - s * 0.012), 0.0), (x1, max(yb0, yb0 - s * 0.012), 0.08), C_ROOM)


# the meandering path (oak-coloured resin band in the concrete)
PATH = [(L + 0.5, 0.0), (35.0, 0.0), (32.6, -0.75), (28.0, -0.75), (26.6, 0.75), (22.6, 0.75), (21.4, -1.7),
        (14.6, -1.7), (13.4, -0.75), (10.0, -0.75), (8.6, 0.75), (4.6, 0.75), (2.8, 0.0), (-0.5, 0.0)]


def smooth_path(pts, it=5):
    """Chaikin corner cutting: the meander keeps its course but turns in soft curves instead of hard kinks."""
    for _ in range(it):
        out = [pts[0]]
        for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
            out += [(0.75 * ax + 0.25 * bx, 0.75 * ay + 0.25 * by), (0.25 * ax + 0.75 * bx, 0.25 * ay + 0.75 * by)]
        out.append(pts[-1])
        pts = out
    return pts


# (12-06) the band now stops inside the building, a little in from each door, with rounded ends; it used to run
# 0.5 m out over the threshold. The course is the same meander, with soft curves.
PATH_END = 1.9                                   # the band ends this far inside the wall (the half-round end reaches 0.6 m)
PW = 2.6
_pp = [(L - PATH_END, 0.0)] + PATH[1:-1] + [(PATH_END, 0.0)]
_pp = smooth_path(_pp)
# the canopy room spans the hall (x 15.6-21.0) on its own oak floor: the band stops 0.3 m short of each of its
# doors with a rounded end, instead of running on under the floor and looking cut off at the door
CANOPY_X = (15.6, 21.0)
GAP = 0.3


def path_end(p, q):
    """Half-round end at p, bulging away from q."""
    t = Vector((p[0] - q[0], p[1] - q[1], 0.0)).normalized()
    nrm = Vector((-t.y, t.x, 0.0))
    c = Vector((p[0], p[1], 0.004))
    cap = [tuple(c)] + [tuple(c + (nrm * math.cos(math.radians(a)) + t * math.sin(math.radians(a))) * PW / 2)
                        for a in range(0, 181, 10)]
    ob_ = mesh_ob("PathEnd", cap, [tuple(range(1, len(cap)))], "path", C_ROOM)
    for poly in ob_.data.polygons:
        if poly.normal.z < 0:
            poly.flip()


pieces, cur = [], []
for p in _pp:
    if CANOPY_X[0] - GAP - PW / 2 < p[0] < CANOPY_X[1] + GAP + PW / 2:
        if cur:
            pieces.append(cur)
        cur = []
    else:
        cur.append(p)
if cur:
    pieces.append(cur)
for k, pc in enumerate(pieces):
    ribbon("Path", "path", pc, PW, 0.004, C_ROOM)
    path_end(pc[0], pc[1])
    path_end(pc[-1], pc[-2])
# ---------- elements: append once from their own .blend files, then copy ----------
def load_element(blend, pred):
    with bpy.data.libraries.load(os.path.join(HERE, blend + ".blend"), link=False) as (src, dst):
        dst.objects = [n for n in src.objects if pred(n)]
    base = []
    for ob in dst.objects:
        if ob is None or ob.type not in ("MESH", "LIGHT"):
            continue
        mw = ob.matrix_world.copy()
        ob.parent = None
        if ob.type == "MESH":
            ob.data = ob.data.copy()
            ob.data.transform(mw)
            ob.matrix_world = Matrix.Identity(4)
        else:
            ob.matrix_world = mw
        ob["fa_src"] = blend + ":" + ob.name.split("_")[0]      # 12-07: FA_DUMP reads which unit of which .blend
        base.append(ob)
    return base


COPY_SEQ = [0]          # 12-07: every copy_element call is one placed unit; FA_DUMP reads the tag back


def copy_element(base, xform, coll=C_EL, felt=None):
    out = []
    COPY_SEQ[0] += 1
    for ob in base:
        n = ob.copy()
        n["fa_copy"] = COPY_SEQ[0]
        n["fa_xf"] = [xform[i][j] for i in range(4) for j in range(4)]
        if ob.type == "MESH":
            n.data = ob.data.copy()
            n.data.transform(xform)
            n.matrix_world = Matrix.Identity(4)
            if felt:
                for i, m in enumerate(n.data.materials):
                    if m and m.name.startswith("Felt"):
                        n.data.materials[i] = felt
        else:
            n.matrix_world = xform @ ob.matrix_world
            if "bulb" in ob.name:
                n.data = ob.data.copy()
                n.data.energy = n.data.energy if ob.get("keep_energy") else max(n.data.energy, 40.0)
        n.hide_render = n.hide_viewport = False
        coll.objects.link(n)
        out.append(n)
    # 12-07 fix: the pendant's lamps came in with their parent-relative location (on the floor); put the bulb under
    # the top ring and the glow at mid height of this copy's shade
    skin_ = [o for o in out if o.type == "MESH" and o.name.split(".")[0].endswith("_skin")]
    if skin_ and any(o.type == "LIGHT" for o in out):
        vs_ = [v.co for v in skin_[0].data.vertices]
        lo_ = Vector((min(v.x for v in vs_), min(v.y for v in vs_), min(v.z for v in vs_)))
        hi_ = Vector((max(v.x for v in vs_), max(v.y for v in vs_), max(v.z for v in vs_)))
        c_ = (lo_ + hi_) / 2
        for o in out:
            if o.type == "LIGHT":
                o.matrix_world = Matrix.Translation((c_.x, c_.y, hi_.z - 0.07) if "bulb" in o.name else c_)
    return out


def bounds(objs):
    vs = [v.co for o in objs if o.type == "MESH" for v in o.data.vertices]
    lo = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    hi = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    return lo, hi


def place(t, rot=0.0, pivot=(0, 0, 0)):
    return Matrix.Translation(t) @ Matrix.Rotation(math.radians(rot), 4, "Z") @ Matrix.Translation(-Vector(pivot))


def felt(key, crease=0.0):
    m = material("Felt " + key, FELT[key], 0.95, noise=0.15, noise_scale=300)
    if crease:                              # valley folds darken and ridges catch light, as on real folded felt
        nt = m.node_tree
        b = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
        src = b.inputs["Base Color"].links[0].from_socket if b.inputs["Base Color"].is_linked else None
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.inputs["Distance"].default_value = 0.06
        ao.samples = 16
        ramp = nt.nodes.new("ShaderNodeMapRange")
        ramp.inputs["From Min"].default_value = 0.35
        ramp.inputs["To Min"].default_value = 1.0 - crease
        mul = nt.nodes.new("ShaderNodeMixRGB")
        mul.blend_type = "MULTIPLY"
        mul.inputs["Fac"].default_value = 1.0
        if src:
            nt.links.new(src, mul.inputs["Color1"])
        else:
            mul.inputs["Color1"].default_value = b.inputs["Base Color"].default_value
        nt.links.new(ao.outputs["AO"], ramp.inputs["Value"])
        nt.links.new(ramp.outputs["Result"], mul.inputs["Color2"])
        nt.links.new(mul.outputs["Color"], b.inputs["Base Color"])
        pt = nt.nodes.new("ShaderNodeNewGeometry")            # convex ridges a touch lighter
        rr = nt.nodes.new("ShaderNodeMapRange")
        rr.inputs["From Min"].default_value, rr.inputs["From Max"].default_value = 0.5, 0.56
        rr.inputs["To Min"].default_value, rr.inputs["To Max"].default_value = 1.0, 1.0 + crease * 0.6
        mul2 = nt.nodes.new("ShaderNodeMixRGB")
        mul2.blend_type = "MULTIPLY"
        mul2.inputs["Fac"].default_value = 1.0
        nt.links.new(mul.outputs["Color"], mul2.inputs["Color1"])
        nt.links.new(pt.outputs["Pointiness"], rr.inputs["Value"])
        nt.links.new(rr.outputs["Result"], mul2.inputs["Color2"])
        nt.links.new(mul2.outputs["Color"], b.inputs["Base Color"])
    return m


E_CANOPY = load_element("canopy", lambda n: n.startswith("Canopy_"))
E_PEND = load_element("pendant", lambda n: n.startswith("Step%d_" % FOLD["pendant"]))


def glowing_pp():
    """The pendant's PP tube lit from inside: milky, translucent, with a soft warm glow of its own."""
    mat = bpy.data.materials.new("PP lit")
    mat.use_nodes = True
    nt = mat.node_tree
    out = next(nd for nd in nt.nodes if nd.type == "OUTPUT_MATERIAL")
    b = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (0.93, 0.91, 0.86, 1)
    b.inputs["Roughness"].default_value = 0.4
    tr = nt.nodes.new("ShaderNodeBsdfTranslucent")
    tr.inputs["Color"].default_value = (1.0, 0.9, 0.75, 1)
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = 0.25
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (1.0, 0.8, 0.58, 1)
    # 12-07: strength = S * mix(1, ramp, G). The ramp runs from the bulb at the top ring (1.0) to the open bottom
    # (0.15) along the shade; G = 0 keeps the even glow of the default views, the dimmed cafe set turns it on
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    rmp = nt.nodes.new("ShaderNodeMapRange")
    rmp.inputs["To Min"].default_value, rmp.inputs["To Max"].default_value = 0.0, 1.0
    nt.links.new(sep.outputs["Z"], rmp.inputs["Value"])
    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = float(os.environ.get("FA_PP_POW", "1.3"))
    nt.links.new(rmp.outputs["Result"], pw.inputs[0])
    g = nt.nodes.new("ShaderNodeMix")
    g.data_type = "FLOAT"
    g.name = "grad"
    g.inputs["Factor"].default_value = 0.0
    g.inputs["A"].default_value = 1.0
    nt.links.new(pw.outputs["Value"], g.inputs["B"])
    sv = nt.nodes.new("ShaderNodeValue")
    sv.name = "strength"
    sv.outputs[0].default_value = 0.12
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    nt.links.new(sv.outputs[0], mul.inputs[0])
    nt.links.new(g.outputs["Result"], mul.inputs[1])
    nt.links.new(mul.outputs["Value"], em.inputs["Strength"])
    add = nt.nodes.new("ShaderNodeAddShader")
    nt.links.new(b.outputs["BSDF"], mix.inputs[1])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], add.inputs[0])
    nt.links.new(em.outputs["Emission"], add.inputs[1])
    nt.links.new(add.outputs["Shader"], out.inputs["Surface"])
    return mat


PP_LIT = glowing_pp()
for ob in E_PEND:
    if ob.type == "MESH" and ob.name.split(".")[0].endswith("_skin"):
        ob.data.materials[0] = PP_LIT
        lo_, hi_ = bounds([ob])
        li = bpy.data.lights.new("PendGlow", "POINT")          # a second source inside the tube
        li.energy, li.shadow_soft_size, li.color = 4.0, 0.08, (1.0, 0.84, 0.62)
        g = bpy.data.objects.new("PendGlow", li)
        g.location = (lo_ + hi_) / 2
        E_PEND.append(g)
        break
for ob in E_PEND:
    if ob.type == "LIGHT" and "bulb" in ob.name:
        ob.data.energy = 22.0
        ob["keep_energy"] = True
E_STOOL = load_element("stool", lambda n: n.startswith(FOLD["stool"]))
E_PART = load_element("partition", lambda n: n.startswith(("Piece", "Shoe", "Cap", "Tongues", "Magnets")) and n != "pieces")
E_SHELF = load_element("shelf", lambda n: n.startswith(("Hero_", "Items_", "Obj")))
for nm, e in (("canopy", E_CANOPY), ("pendant", E_PEND), ("stool", E_STOOL), ("partition", E_PART), ("shelf", E_SHELF)):
    lo, hi = bounds(e)
    print("BOUNDS", nm, tuple(round(v, 2) for v in lo), tuple(round(v, 2) for v in hi))
STOOL_MAT = {}
for ob in E_STOOL:
    if ob.type == "MESH":
        for m in ob.data.materials:
            STOOL_MAT.setdefault(m.name.split(".")[0], m)
for key, nm in (("st_pp", "PP"), ("st_score", "Score"), ("st_ply", "Birch plywood"), ("st_felt", "Felt"),
                ("st_steel", "Steel powder coat"), ("st_core", "Core steel")):
    M[key] = STOOL_MAT[nm]


# ---------- Kresling table at another size (foldatlas_core, the stool's pattern scaled) ----------
KTABLES = []            # 12-07: every table built, for FA_DUMP (the web simulator)


def kresling_table(name, cx, cy, k, layers, opened):
    """The stool's hexagonal Kresling scaled k times in plan and section, `opened` of `layers` layers open."""
    p = {"n": 6, "R": 0.2 * k, "layers": layers, "phi1_deg": 17, "h0": 0.1367 * k}
    G = core.build_kresling(p, 100.0 * (layers - opened) / layers)
    d = G["design"]
    n, R = d["n"], d["R"]
    z, th = [0.0], [0.0]
    for l in range(layers):
        h, ph = core.kresling_layer_state(d, G["layer_f"][l])
        z.append(z[-1] + h)
        th.append(th[-1] + ph)
    H = z[-1]
    BASE_T, TOP_T = 0.015, 0.025

    def W(q):
        return Vector((q[0] + cx, q[1] + cy, BASE_T + H - q[2]))

    def V(kk, i):
        a = 2 * math.pi * i / n + th[kk]
        return W((R * math.cos(a), R * math.sin(a), z[kk]))

    acc = Acc()
    for p0, p1, p2, _ in G["panels"]:
        acc.quad("st_pp", [W(p0), W(p1), W(p2)])
    for p_, q_, kind in G["creases"]:
        if kind in ("side", "diag"):
            acc.rod("st_score", W(p_), W(q_), 0.001, 6)
    c0 = Vector((cx, cy, 0))
    for kk in range(layers + 1):                       # plywood rings at every layer
        pts = [V(kk, i) for i in range(n)]
        zc = pts[0].z
        v_, f_ = acc.get("st_ply")
        i0 = len(v_)
        for s in (1.012, 1.0 - 0.045 / R):
            for dz in (-0.006, 0.006):
                for p_ in pts:
                    q_ = c0 + (Vector((p_.x, p_.y, 0)) - c0) * s
                    v_.append((q_.x, q_.y, zc + dz))
        Bi = lambda blk, i: i0 + blk * n + (i % n)
        for i in range(n):
            f_ += [(Bi(0, i), Bi(0, i + 1), Bi(1, i + 1), Bi(1, i)), (Bi(2, i), Bi(3, i), Bi(3, i + 1), Bi(2, i + 1)),
                   (Bi(1, i), Bi(1, i + 1), Bi(3, i + 1), Bi(3, i)), (Bi(0, i), Bi(2, i), Bi(2, i + 1), Bi(0, i + 1))]
    ztop = BASE_T + H
    hexp = [c0 + (Vector((p_.x, p_.y, 0)) - c0).normalized() * 0.22 * k for p_ in (V(0, i) for i in range(n))]

    def slab(mat, poly, z0, z1):
        v_, f_ = acc.get(mat)
        i0 = len(v_)
        v_ += [(q.x, q.y, z0) for q in poly] + [(q.x, q.y, z1) for q in poly]
        f_.append(tuple(range(i0 + n - 1, i0 - 1, -1)))
        f_.append(tuple(range(i0 + n, i0 + 2 * n)))
        for i in range(n):
            j = (i + 1) % n
            f_.append((i0 + i, i0 + j, i0 + n + j, i0 + n + i))

    slab("st_ply", hexp, ztop, ztop + TOP_T - 0.003)
    slab("st_felt", [c0 + (q - c0) * 0.985 for q in hexp], ztop + TOP_T - 0.003, ztop + TOP_T)
    base = [c0 + Vector((math.cos(2 * math.pi * i / 6 + th[-1]), math.sin(2 * math.pi * i / 6 + th[-1]), 0)) * R * 0.95
            for i in range(6)]
    slab("st_steel", base, 0.0, BASE_T - 0.003)
    acc.rod("st_core", Vector((cx, cy, BASE_T)), Vector((cx, cy, ztop)), 0.03, 24)
    out = acc.build(name, Matrix.Identity(4), C_EL)
    print("kresling table %s: R %.2f m, height %.3f m" % (name, R, ztop + TOP_T))
    KTABLES.append({"name": name, "c": [cx, cy, 0.0], "k": k, "layers": layers, "opened": opened, "objs": [o.name for o in (out if isinstance(out, (list, tuple)) else [out])]})
    return out


# ---------- Yoshimura partition at another piece count (the same formulas as partition.py) ----------
PART_UNITS = []
YP = {"m": 6, "a": 1.0, "alpha_deg": 35, "T": 0.012, "shoe": (0.06, 0.03), "cap": (0.024, 0.016)}


def part_rise(n, arch_deg):
    """Depth (rise) of an n-module partition at this arch."""
    Phi = math.radians(arch_deg)
    return YP["a"] / (2 * math.sin(Phi / n / 2)) * (1 - math.cos(Phi / 2))


def yoshimura_partition(name, cx, y_back, arch_deg, felt_mat, rot=0.0, n=None, m=None):
    """A standing Yoshimura partition of n (default FOLD['partition_modules']) modules and m rows, convex side toward
    +y with its crown at y_back, centred on x = cx, turned rot about its middle. Returns its rise (depth)."""
    n = n or FOLD["partition_modules"]
    m = m or YP["m"]
    a = YP["a"]
    pieces = n // 2
    b = (a / 2) * math.tan(math.radians(YP["alpha_deg"]))
    Phi = math.radians(arch_deg)
    th = Phi / n
    R = a / (2 * math.sin(th / 2))
    s = (a / 2) * math.tan(th / 4)
    d = math.sqrt(b * b - s * s)
    y00 = R * math.cos(Phi / 2)
    rise = R * (1 - math.cos(Phi / 2))

    def fmap(pt):
        x, j = pt[0], round(pt[1] / b)
        on_module = abs(x / a - round(x / a)) < 1e-9
        r = R * math.cos(th / 2) if (j % 2 == 1 and on_module) else R
        ph = (x / a - n / 2) * th
        return Vector((cx + r * math.sin(ph), y_back - rise + (r * math.cos(ph) - y00), j * d))

    acc = Acc()
    T_ = YP["T"]
    for j in range(m):
        y0, y1 = j * b, (j + 1) * b
        Z = [(i * a / 2, y0 if (i + j) % 2 == 0 else y1) for i in range(2 * n + 1)]
        tris = [(Z[t - 1], Z[t], Z[t + 1]) for t in range(1, 2 * n)]
        tris += [(Z[0], (0.0, Z[1][1]), Z[1]), (Z[2 * n], (n * a, Z[2 * n - 1][1]), Z[2 * n - 1])]
        for f in tris:
            p = [fmap(v) for v in f]
            nrm = (p[1] - p[0]).cross(p[2] - p[0]).normalized()
            c = (p[0] + p[1] + p[2]) / 3
            q = [c + (v - c) * 0.994 for v in p]
            v_, f_ = acc.get("felt_p")
            i0 = len(v_)
            v_ += [tuple(v + nrm * T_ / 2) for v in q] + [tuple(v - nrm * T_ / 2) for v in q]
            f_ += [(i0, i0 + 1, i0 + 2), (i0 + 5, i0 + 4, i0 + 3)]
            for k_ in range(3):
                k2 = (k_ + 1) % 3
                f_.append((i0 + k_, i0 + 3 + k_, i0 + 3 + k2, i0 + k2))
    M["felt_p"] = felt_mat

    def bar(pts, width, height, z0):
        for a_, b_ in zip(pts[:-1], pts[1:]):
            dirv = (b_ - a_).normalized()
            side = Vector((-dirv.y, dirv.x, 0)) * (width / 2)
            quad = [Vector((qq.x, qq.y, z0)) + side * sg for qq, sg in ((a_, -1), (b_, -1), (b_, 1), (a_, 1))]
            v_, f_ = acc.get("st_steel")
            i0 = len(v_)
            v_ += [tuple(qq) for qq in quad] + [tuple(qq + Vector((0, 0, height))) for qq in quad]
            f_ += [(i0 + 3, i0 + 2, i0 + 1, i0), (i0 + 4, i0 + 5, i0 + 6, i0 + 7)]
            for k_ in range(4):
                k2 = (k_ + 1) % 4
                f_.append((i0 + k_, i0 + k2, i0 + 4 + k2, i0 + 4 + k_))

    bottom = [fmap((k_ * a, 0.0)) for k_ in range(n + 1)]
    top = [fmap((k_ * a, m * b)) for k_ in range(n + 1)]
    bar(bottom, YP["shoe"][0], YP["shoe"][1], 0.0)
    bar(top, YP["cap"][0], YP["cap"][1], m * d - YP["cap"][1] * 0.4)
    piv = Vector((cx, y_back - rise / 2, 0))
    xf_ = Matrix.Translation(piv) @ Matrix.Rotation(math.radians(rot), 4, "Z") @ Matrix.Translation(-piv)
    acc.build(name, xf_, C_EL)
    # 12-07: FA_DUMP; local frame = this function with cx = y_back = 0 (crown at y 0, convex toward +y)
    PART_UNITS.append({"name": name, "n": n, "m": m, "arch": arch_deg,
                       "M": xf_ @ Matrix.Translation((cx, y_back, 0))})
    print("partition %s: %d modules, arch %.1f deg, span %.2f, depth %.2f, height %.2f"
          % (name, n, arch_deg, 2 * R * math.sin(Phi / 2), rise, m * d))
    return rise


# ===================== s 0-5: entry hall (x 33..37.5) =====================
box("Desk", "oak", (34.2, 3.6, 0), (36.4, 4.3, 1.02), C_FURN)
box("DeskTop", "stone", (34.15, 3.55, 1.02), (36.45, 4.35, 1.06), C_FURN)
put("ceramic_vase_03", 34.6, 3.95, 0, z=1.06)
box("MapBoard", "white", (33.4, 6.55, 0.9), (35.8, 6.6, 2.4), C_FURN)
art("Map", 34.6, 6.55, 1.0, 2.2, 1.3, -1, [ART[3], ART[0], ART[3]])

# ===================== s 5-11: 1 café, right (north), x 27..33 =====================
roomset("cafe", 27.0, 33.0, 1, M["terrazzo"])
CAFE_Y = 4.4
table("CafeTable", 30.0, CAFE_Y, 3.3, 0.95, 0.75, "oak", "steel")
for k in range(3):
    x = 28.9 + k * 1.1
    put("dining_chair_02", x, CAFE_Y - 0.72, 180)
    put("dining_chair_02", x, CAFE_Y + 0.72, 0)
put("ceramic_vase_03", 29.4, CAFE_Y, 0, z=0.75, s=0.9)
for k, x in enumerate((28.9, 30.0, 31.1)):           # three pendants, one length step
    copy_element(E_PEND, place((x, CAFE_Y, 0), 0, (PENDANT_X[FOLD["pendant"]], 0, 0)))
# the café is closed by an oak slat ceiling at 4.5 m (the pendants' design ceiling); see room_ceiling below
# back wall: open shelves with ceramics and books, a sideboard on the side wall
for k, x in enumerate((28.0, 28.92, 31.08, 32.0)):
    bookcase("CafeShelf%d" % k, x, YB - 0.12 - 0.17, 0, frame="oak", vases=0.6, seed=10 + k, fill=0.6)
art("CafeArt", 30.0, YB - 0.12, 1.25, 1.1, 1.4, -1, [ART[2], ART[3]])
box("Sideboard", "white_lacq", (32.4, 2.6, 0), (32.94, 5.6, 0.9), C_FURN)
box("SideboardTop", "oak", (32.38, 2.58, 0.9), (32.94, 5.62, 0.93), C_FURN)
put("potted_plant_04", 32.65, 3.0, 0, z=0.93, s=1.3)
put("ceramic_vase_03", 32.65, 5.1, 0, z=0.93)

# ===================== s 11-17: 2 lounge, left (south), x 21..27 =====================
roomset("lounge", 21.5, 27.0, -1, M["oak_floor"])     # west wall kept clear of the canopy room wall (x 21.0)
box("LoungeRug", "rug", (22.1, -6.0, 0.014), (26.1, -2.6, 0.026), C_FURN)
put("sofa_02", 24.0, -6.05, 180, s=1.1)
CUSHION = [pbr("Cushion mustard", "rough_linen", 0.35, tint="#BE9550", tint_range=(0.8, 1.12), rough=(0.8, 1.0)),
           pbr("Cushion oat", "rough_linen", 0.35, tint="#DCD3C2", tint_range=(0.8, 1.1), rough=(0.8, 1.0))]


def cushion(name, x, y, z, w, h, t, lean, mat):
    """A soft square cushion standing on a seat, leaning back (toward +y_back) by `lean` degrees."""
    ob = box(name, mat, (-w / 2, -t / 2, 0.0), (w / 2, t / 2, h), C_FURN)
    mod = ob.modifiers.new("soft", "BEVEL")
    mod.width, mod.segments = 0.06, 8
    for poly in ob.data.polygons:
        poly.use_smooth = True
    ob.matrix_world = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(180), 4, "Z") @ \
        Matrix.Rotation(math.radians(-lean), 4, "X")
    return ob


def small_books(name, x, y, z, rot, n=3, seed=0):
    rnd = random.Random(seed)
    for k in range(n):
        w, d = rnd.uniform(0.17, 0.24), rnd.uniform(0.22, 0.3)
        tk = rnd.uniform(0.02, 0.035)
        r = rot + rnd.uniform(-8, 8)
        box(name, BOOKS[rnd.randrange(len(BOOKS))], (x - w / 2, y - d / 2, z), (x + w / 2, y + d / 2, z + tk), C_FURN, r, (x, y, 0))
        z += tk + 0.001
    return z


def table_lamp(x, y, z):
    cyl("TLampBase", "ceramic", (x, y, z), (x, y, z + 0.22), 0.065, C_FURN, 32, r2=0.045)
    cyl("TLampNeck", "galv", (x, y, z + 0.22), (x, y, z + 0.3), 0.008, C_FURN, 8)
    cyl("TLampShade", "fabric", (x, y, z + 0.26), (x, y, z + 0.44), 0.16, C_FURN, 40, r2=0.12)
    li = bpy.data.lights.new("TLampBulb", "POINT")
    li.energy, li.shadow_soft_size, li.color = 18, 0.03, lin("#FFD6A0")
    ob = bpy.data.objects.new("TLampBulb", li)
    C_LIGHT.objects.link(ob)
    ob.location = (x, y, z + 0.33)


SOFA_SEAT_Z = 0.41 * 1.1                    # sofa_02 seat top, scaled 1.1
for k, (dx, mat, lean) in enumerate(((-0.52, CUSHION[0], 14), (0.5, CUSHION[1], 10))):
    cushion("Cushion%d" % k, 24.0 + dx, -6.16, SOFA_SEAT_Z - 0.03, 0.46, 0.44, 0.15, lean, mat)
for x, face in ((22.2, 64), (26.05, -64)):                      # two lounge chairs facing the sofa
    put("mid_century_lounge_chair", x, -3.5, face)
# a wide, low Kresling table in the middle (the stool's pattern at 2.25x radius, one closed layer)
kresling_table("CoffeeKresling", 24.0, -4.35, FOLD["coffee_scale"], 1, 0)
LOUNGE = os.environ.get("FA_LOUNGE", "")
STOP = {"Hero0_": 0.45, "One_": 0.65, "Hero2_": 0.85, "Hero3_": 1.05}[FOLD["stool"]]     # stool top
for x in (24.0 - FOLD["sofa_gap"], 24.0 + FOLD["sofa_gap"]):     # two side tables by the sofa, one height
    copy_element(E_STOOL, place((x, -5.95, 0), 0, (*STOOL_CENTRE[FOLD["stool"]], 0)))
# things on the tables: a lamp and a vase with a book on the side tables; books and a bowl on the low table
table_lamp(24.0 - FOLD["sofa_gap"], -5.98, STOP)
put("ceramic_vase_03", 24.0 + FOLD["sofa_gap"] + 0.06, -5.88, 0, z=STOP, s=0.75)
small_books("SideBook", 24.0 + FOLD["sofa_gap"] - 0.06, -6.02, STOP, 20, n=1, seed=5)
CTOP = 0.382                                                         # big low table top
small_books("CoffeeBooks", 23.82, -4.3, CTOP, 18, n=3, seed=7)
cyl("CoffeeBowl", "terracotta", (24.28, -4.48, CTOP), (24.28, -4.48, CTOP + 0.075), 0.06, C_FURN, 40, r2=0.12)
cyl("CoffeeBowlIn", "ceramic", (24.28, -4.48, CTOP + 0.074), (24.28, -4.48, CTOP + 0.076), 0.105, C_FURN, 40)
bookcase("LoungeLow", 21.79, -5.3, 90, w=1.6, h=0.8, frame="walnut", vases=0.3, seed=3)
put("potted_plant_04", 21.8, -5.9, 0, z=0.8, s=1.4)
floor_lamp(26.45, -6.3)
art("LoungeArtA", 23.4, -YB + 0.12, 1.25, 1.0, 0.75, 1, [ART[4], ART[3]])
art("LoungeArtB", 24.7, -YB + 0.12, 1.25, 1.0, 0.75, 1, [ART[3], ART[0]])

# ===================== s 17-23: 3 canopy room, centre, x 15..21 =====================
CR = (15.6, 21.0, -4.6, 4.6)
CH = 4.5
DOOR = (-3.3, -0.1)                   # openings in the east and west walls, on the path
cm = ROOM_WALL["canopy"]
for xw in (CR[0], CR[1]):
    for ya, yb in ((CR[2], DOOR[0]), (DOOR[1], CR[3])):
        box("CanopyWall", cm, (xw - 0.12, ya, 0.0), (xw + 0.12, yb, CH - 0.25), C_ROOM)
    box("CanopyWall", cm, (xw - 0.12, DOOR[0], 3.0), (xw + 0.12, DOOR[1], CH - 0.25), C_ROOM)
for yw in (CR[2], CR[3]):
    box("CanopyWall", cm, (CR[0] - 0.12, yw - 0.12, 0.0), (CR[1] + 0.12, yw + 0.12, CH - 0.25), C_ROOM)
box("CanopyWallCap", "white", (CR[0] - 0.12, CR[2] - 0.12, CH - 0.25), (CR[1] + 0.12, CR[2] + 0.12, CH - 0.23), C_ROOM)   # no ceiling: the hall lattice at 4.5 m is the canopy's design ceiling
box("CanopyWallCap", "white", (CR[0] - 0.12, CR[3] - 0.12, CH - 0.25), (CR[1] + 0.12, CR[3] + 0.12, CH - 0.23), C_ROOM)
box("CanopyFloor", "oak_floor", (CR[0], CR[2], 0.0), (CR[1], CR[3], 0.014), C_ROOM)
CAN = (18.3, 1.4)
copy_element(E_CANOPY, place((*CAN, 0)), felt=felt("canopy", crease=0.55))
table("CanopyTable", CAN[0], CAN[1], 3.0, 1.05, 0.75, "oak", "steel")
for k in range(4):
    x = CAN[0] - 1.1 + k * 0.73
    put("dining_chair_02", x, CAN[1] - 0.8, 180)
    put("dining_chair_02", x, CAN[1] + 0.8, 0)
put("ceramic_vase_03", CAN[0] + 0.4, CAN[1], 0, z=0.75)
box("CanopyBench", "oak", (16.0, 3.9, 0), (20.6, 4.4, 0.45), C_FURN)
art("CanopyArt", 18.3, CR[2] + 0.12, 1.2, 2.4, 1.2, 1, [ART[3], ART[0], ART[3]])
for x in (16.5, 20.1):
    for y in (-3.6, 3.6):
        pass

# ===================== s 23-29: 4 reading, right (north), x 9..15 =====================
roomset("reading", 8.4, 15.4, 1, M["carpet"])
# the curved partition stands against the back wall: chord parallel to it, convex side to the wall,
# the hollow side opens to the room and holds a reading chair
# two seats, each wrapped from behind by its own partition: the 4-piece partition split into two 2-piece ones
# (4 modules each), both at the same arch, convex side to the back wall
PFELT = felt("partition")
READ_LIGHTS = []
for k, cx in enumerate(READ_SEATS):
    turn = -9.0 if k == 0 else 9.0           # the two hollows turn a little away from each other
    rise = yoshimura_partition("Partition%d" % k, cx, YB - 0.32, FOLD["partition_arch"], PFELT, turn)
    put("mid_century_lounge_chair", cx + (-0.08 if k == 0 else 0.08), 5.5, turn)
    sx = cx - 0.95 if k == 0 else cx + 0.95
    put("side_table_01", sx, 4.75, 0)
    # the arm lamp's head points along its local -x: turn it to the chair and light the reader's lap
    seat = Vector((cx, 5.3, 0.62))
    aim = (seat.xy - Vector((sx, 4.75))).normalized()
    put("desk_lamp_arm_01", sx, 4.75, math.degrees(math.atan2(-aim.y, -aim.x)), z=0.55)
    head = Vector((sx + aim.x * 0.17, 4.75 + aim.y * 0.17, 0.55 + 0.6))
    READ_LIGHTS.append((head, seat))
    small_books("ReadBooks%d" % k, sx + aim.y * 0.12, 4.75 - aim.x * 0.12 - 0.08, 0.55, 30, n=2, seed=11 + k)
    box("ReadRug%d" % k, "rug_dark", (cx - 1.2, 3.9, 0.014), (cx + 1.2, 5.9, 0.026), C_FURN)
floor_lamp((READ_SEATS[0] + READ_SEATS[1]) / 2, 6.15, 1.6)
for k, (x, face) in enumerate(((8.63, 90), (15.17, -90))):      # bookcases on both side walls, clear of the partition
    bookcase("ReadShelf%d" % k, x, 3.3, face, w=1.2, h=2.2, frame="walnut", vases=0.15, seed=20 + k, fill=0.85)

# ===================== s 29-34: 5 shop, left (south), x 3.8..9 =====================
# 6.4 m wide: two fold shelves fit side by side in every state, also opened to hexagons (60°, 2.35 m each):
# 2 x 2.35 + 0.4 gap = 5.1 m, leaving 0.6 m at each end
roomset("shop", SHOP[0], SHOP[1], -1, M["hall_floor"], depth_to=2.3)
SC = (SHOP[0] + SHOP[1]) / 2
SHOP_SHELF_Z = 0.85       # 12-06: the fold shelves hang on the back wall above the low display table, so the front view
for x in SHOP_SHELVES:    # sees the whole shelf over the table (they stood on the floor behind a 0.82 m table)
    copy_element(E_SHELF, place((x, -YB + 0.31, SHOP_SHELF_Z), 180))
bookcase("ShopShelfW", SHOP[0] + 0.23, -4.0, 90, frame="white_lacq", vases=0.7, seed=30, fill=0.6)
bookcase("ShopShelfE", SHOP[1] - 0.23, -4.0, -90, frame="white_lacq", vases=0.7, seed=40, fill=0.6)
SHOP_TOP = 0.42           # low display table (podium height): the hung shelves read above it
table("ShopTable", SC, -3.4, 2.2, 1.0, SHOP_TOP, "white_lacq", "steel")
for k, (aid, dx, sc) in enumerate((("ceramic_vase_03", -0.7, 1.0), ("potted_plant_04", 0.0, 1.2),
                                   ("ceramic_vase_03", 0.6, 0.8))):
    put(aid, SC + dx, -3.4 + (0.15 if k % 2 else -0.15), 0, z=SHOP_TOP, s=sc)
box("Counter", "oak", (SHOP[0] + 0.1, -3.45, 0), (SHOP[0] + 0.7, -2.45, 1.0), C_FURN)      # inside the room, behind the wall end
box("CounterTop", "stone", (SHOP[0] + 0.07, -3.5, 1.0), (SHOP[0] + 0.75, -2.4, 1.04), C_FURN)

# ===================== lived-in styling (IKEA room sets: dense, a little untidy, colourful textiles) =====================
LIVE = random.Random(2026)


def soft_box(name, mat, lo, hi, rot=0.0, pivot=(0, 0, 0), bevel=0.025, seg=4):
    ob = box(name, mat, lo, hi, C_FURN, rot, pivot)
    m = ob.modifiers.new("soft", "BEVEL")
    m.width, m.segments = bevel, seg
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def folded_blanket(name, x, y, z, w, d, rot, mat, layers=3):
    """A folded throw: a few soft layers, slightly offset."""
    for k in range(layers):
        dx, dy = LIVE.uniform(-0.015, 0.015), LIVE.uniform(-0.015, 0.015)
        soft_box(name, mat, (x - w / 2 + dx, y - d / 2 + dy, z + k * 0.028), (x + w / 2 + dx, y + d / 2 + dy, z + (k + 1) * 0.028),
                 rot, (x, y, 0), 0.012, 3)
    return z + layers * 0.028


def stripe_mat(name, c1, c2, scale=6.0, rough=0.95, axis="X"):
    """Woven stripes: two colours banded along one axis, with a little noise."""
    mat = material(name, c1, rough, noise=0.12, noise_scale=220)
    nt = mat.node_tree
    b = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wv = nt.nodes.new("ShaderNodeTexWave")
    wv.wave_type, wv.bands_direction = "BANDS", axis
    wv.wave_profile = "SAW"
    wv.inputs["Scale"].default_value = scale
    wv.inputs["Distortion"].default_value = 0.6
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    ramp.color_ramp.elements[0].color = (*lin(c1), 1)
    ramp.color_ramp.elements[1].position = 0.62
    ramp.color_ramp.elements[1].color = (*lin(c2), 1)
    nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
    nt.links.new(wv.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    return mat


def diamond_rug_mat(name, base, line_a, line_b):
    """A flat-weave rug with a loose diamond lattice of coloured lines (as in the reference photo)."""
    mat = material(name, base, 1.0, noise=0.15, noise_scale=260)
    nt = mat.node_tree
    b = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    out = None
    for k, (ang, col) in enumerate(((0.785, line_a), (-0.785, line_b))):
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (0, 0, ang)
        wv = nt.nodes.new("ShaderNodeTexWave")
        wv.wave_type, wv.bands_direction, wv.wave_profile = "BANDS", "X", "SAW"
        wv.inputs["Scale"].default_value = 1.6
        wv.inputs["Distortion"].default_value = 0.0
        rr = nt.nodes.new("ShaderNodeMapRange")
        rr.inputs["From Min"].default_value, rr.inputs["From Max"].default_value = 0.0, 0.035
        rr.inputs["To Min"].default_value, rr.inputs["To Max"].default_value = 1.0, 0.0
        mx = nt.nodes.new("ShaderNodeMixRGB")
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], wv.inputs["Vector"])
        nt.links.new(wv.outputs["Fac"], rr.inputs["Value"])
        nt.links.new(rr.outputs["Result"], mx.inputs["Fac"])
        if out is None:
            src = b.inputs["Base Color"].links[0].from_socket
            nt.links.new(src, mx.inputs["Color1"])
        else:
            nt.links.new(out, mx.inputs["Color1"])
        mx.inputs["Color2"].default_value = (*lin(col), 1)
        out = mx.outputs["Color"]
    nt.links.new(out, b.inputs["Base Color"])
    return mat


def mug(name, x, y, z, mat):
    cyl(name, mat, (x, y, z), (x, y, z + 0.095), 0.04, C_FURN, 24)
    cyl(name + "In", "ink", (x, y, z + 0.094), (x, y, z + 0.0955), 0.034, C_FURN, 24)
    box(name + "H", mat, (x + 0.038, y - 0.006, z + 0.025), (x + 0.065, y + 0.006, z + 0.07), C_FURN)


def plate(name, x, y, z, r=0.13, mat="ceramic"):
    cyl(name, mat, (x, y, z), (x, y, z + 0.018), r * 0.6, C_FURN, 32, r2=r)


def basket(name, x, y, r=0.2, h=0.32, fill=None):
    cyl(name, RATTAN, (x, y, 0.0), (x, y, h), r * 0.85, C_FURN, 32, r2=r)
    if fill:
        for k in range(3):                       # rolled throws standing in it
            a = k * 2.1 + LIVE.uniform(-0.3, 0.3)
            px, py = x + math.cos(a) * r * 0.35, y + math.sin(a) * r * 0.35
            cyl(name + "Roll", fill[k % len(fill)], (px, py, 0.05), (px + LIVE.uniform(-0.04, 0.04), py, h + 0.12), 0.07, C_FURN, 20)


def wall_shelf(name, x0, x1, y, z, side, items, seed=0):
    """A floating oak shelf on a wall (side +1: wall to +y, room to -y; -1 the other way), with small things on it."""
    rnd = random.Random(seed)
    d = 0.22
    ya, yb = (y - d, y) if side > 0 else (y, y + d)
    box(name, "oak", (x0, ya, z - 0.03), (x1, yb, z), C_FURN)
    yc = (ya + yb) / 2
    x = x0 + 0.08
    for it in items:
        if x > x1 - 0.1:
            break
        if it == "books":
            for k in range(rnd.randint(4, 8)):
                bw = rnd.uniform(0.02, 0.04)
                bh = rnd.uniform(0.17, 0.25)
                box(name + "B", BOOKS[rnd.randrange(len(BOOKS))], (x, yc - 0.08, z), (x + bw, yc + 0.08, z + bh), C_FURN)
                x += bw + 0.003
            x += 0.05
        elif it == "frame":
            box(name + "F", "walnut", (x, yc + side * 0.06 - 0.01, z), (x + 0.22, yc + side * 0.06 + 0.01, z + 0.28), C_FURN, side * -8, (x + 0.11, yc, 0))
            box(name + "FP", ART[rnd.randrange(len(ART))], (x + 0.025, yc + side * 0.06 - side * 0.012 - 0.001, z + 0.03),
                (x + 0.195, yc + side * 0.06 - side * 0.012 + 0.001, z + 0.25), C_FURN, side * -8, (x + 0.11, yc, 0))
            x += 0.3
        elif it == "vase":
            r = rnd.uniform(0.04, 0.065)
            cyl(name + "V", rnd.choice(("ceramic", "terracotta", "ink")), (x + r, yc, z), (x + r, yc, z + rnd.uniform(0.12, 0.26)),
                r, C_FURN, 24, r2=r * rnd.uniform(0.5, 0.9))
            x += 2 * r + 0.06
        elif it == "plant":
            put("potted_plant_04", x + 0.1, yc, rnd.uniform(0, 360), z=z, s=0.8)
            x += 0.25
        elif it == "box":
            soft_box(name + "Bx", rnd.choice(TEXTILE), (x, yc - 0.09, z), (x + 0.24, yc + 0.09, z + 0.15), 0, (0, 0, 0), 0.01, 2)
            x += 0.3


def wall_clock(name, x, y, z, normal):
    # Poly Haven wall_clock (CC0, 32 cm): origin at the back centre, front faces south (-y) like the other assets
    face = math.degrees(math.atan2(normal[0], -normal[1]))     # put(): 0 south, 90 east, 180 north
    put("wall_clock", x, y, face, z=z, s=1.05)


def info_board(name, x, y, text, face):
    """A small room info stand at the room's opening (white board on a slim post), like a showroom room card."""
    cyl(name + "Post", "steel", (x, y, 0.0), (x, y, 1.15), 0.012, C_FURN, 8)
    cyl(name + "Foot", "steel", (x, y, 0.0), (x, y, 0.012), 0.14, C_FURN, 24)
    b = box(name, "sign", (-0.21, -0.008, 1.0), (0.21, 0.008, 1.32), C_FURN)
    b.matrix_world = xf((x, y, 0), face) @ b.matrix_world
    for t_, size, dz in ((text[0], 0.07, 1.2), (text[1], 0.035, 1.08)):
        cu = bpy.data.curves.new(name + "T", "FONT")
        cu.body, cu.size, cu.align_x = t_, size, "CENTER"
        ob = bpy.data.objects.new(name + "T", cu)
        ob.data.materials.append(M["ink"])
        C_FURN.objects.link(ob)
        ob.matrix_world = xf((x, y, 0), face) @ Matrix.Translation((0, -0.0095, dz)) @ Matrix.Rotation(math.radians(90), 4, "X")


RATTAN = material("Rattan", "#C8A06A", 0.85, noise=0.5, noise_scale=90, bump=0.3)
TEXTILE = [pbr("Throw %s" % n, "rough_linen", 0.3, tint=c, tint_range=(0.82, 1.1), rough=(0.85, 1.0)) for n, c in
           (("rust", "#B5643E"), ("indigo", "#3E4E73"), ("sage", "#8C9A7A"), ("oat", "#E2D8C6"), ("mustard", "#C9A04A"))]
STRIPE = stripe_mat("Throw stripe", "#ECE5D6", "#262626", 9.0)

# --- lounge: patterned rug, throws, a basket, shelf with things, a big plant, a clock, things on the tables
bpy.data.objects["LoungeRug"].data.materials[0] = diamond_rug_mat("Rug diamond", "#E6DECF", "#C4573A", "#3F5A86")
folded_blanket("LoungeThrow", 24.4, -5.95, SOFA_SEAT_Z + 0.004, 0.5, 0.36, 8, STRIPE)   # on the seat's east end (12-06: was half inside the sofa arm at x 25.0)
soft_box("ChairThrow", TEXTILE[1], (26.0 - 0.25, -3.62, 0.43), (26.0 + 0.2, -3.36, 0.47), -40, (26.0, -3.5, 0), 0.015, 3)
cushion("Cushion2", 23.55, -6.2, SOFA_SEAT_Z - 0.03, 0.42, 0.4, 0.14, 18, TEXTILE[1])
basket("LoungeBasket", 25.9, -6.38, 0.19, 0.34, [STRIPE, TEXTILE[0]])
put("potted_plant_04", 26.5, -5.55, 30, s=2.4)
box("LoungeShelfE", "oak", (26.72, -5.9, 1.62), (26.94, -4.1, 1.65), C_FURN)
for k, (dy, it) in enumerate(((-5.75, "v"), (-5.45, "b"), (-5.0, "f"), (-4.55, "v2"), (-4.3, "p"))):
    if it == "b":
        for j in range(6):
            box("LSBook", BOOKS[(j * 3) % len(BOOKS)], (26.74, dy + j * 0.032, 1.65), (26.92, dy + j * 0.032 + 0.028, 1.65 + 0.19 + (j % 3) * 0.025), C_FURN)
    elif it == "f":
        box("LSFrame", "walnut", (26.86, dy - 0.12, 1.65), (26.88, dy + 0.12, 1.95), C_FURN, 0, (0, 0, 0))
        box("LSFrameP", ART[1], (26.855, dy - 0.1, 1.68), (26.86, dy + 0.1, 1.92), C_FURN)
    elif it == "p":
        put("potted_plant_04", 26.83, dy, 0, z=1.65, s=0.8)
    else:
        cyl("LSVase", "terracotta" if it == "v" else "ink", (26.83, dy, 1.65), (26.83, dy, 1.65 + (0.22 if it == "v" else 0.14)), 0.055, C_FURN, 24, r2=0.035)
wall_clock("LoungeClock", 21.56, -5.3, 1.75, (1, 0, 0))
mug("CoffeeMug", 24.45, -4.2, CTOP, TEXTILE[4])
box("CoffeeTray", "walnut", (23.55, -4.62, CTOP), (23.95, -4.38, CTOP + 0.018), C_FURN, -12, (23.75, -4.5, 0))
put("potted_plant_04", 23.75, -4.5, 40, z=CTOP + 0.018, s=0.7)
small_books("LoungeFloorBooks", 22.3, -2.95, 0.026, -25, n=3, seed=31)

# --- café: chairs a little pulled out, place settings, a fruit bowl, a plant, a clock
for ob in [o for o in C_FURN.objects if o.name.startswith("dining_chair_02") and 27.0 < o.location.x < 33.0]:
    ob.rotation_euler.z += math.radians(LIVE.uniform(-9, 9))
    ob.location.y += (1 if ob.location.y > CAFE_Y else -1) * LIVE.uniform(0.0, 0.12)
for k in range(3):
    x = 28.9 + k * 1.1
    for side_ in (-1, 1):
        if (k + side_) % 3 == 0:
            continue
        plate("CafePlate", x + LIVE.uniform(-0.05, 0.05), CAFE_Y + side_ * 0.28, 0.75)
        mug("CafeCup", x + 0.2, CAFE_Y + side_ * 0.2, 0.75, "ceramic")
box("CafeRunner", TEXTILE[3], (28.3, CAFE_Y - 0.17, 0.75), (31.7, CAFE_Y + 0.17, 0.754), C_FURN)
cyl("FruitBowl", "walnut", (30.6, CAFE_Y + 0.02, 0.754), (30.6, CAFE_Y + 0.02, 0.83), 0.08, C_FURN, 32, r2=0.15)
FRUIT = material("Lemon", "#E2B53A", 0.45)
for k in range(5):
    a = k * 1.3
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.04, location=(30.6 + math.cos(a) * 0.06, CAFE_Y + 0.02 + math.sin(a) * 0.06, 0.82 + (k % 2) * 0.03))
    fo = bpy.context.active_object
    fo.data.materials.append(FRUIT)
    for c_ in fo.users_collection:
        c_.objects.unlink(fo)
    C_FURN.objects.link(fo)
put("potted_plant_04", 27.4, 5.7, 0, s=2.2)
wall_clock("CafeClock", 27.06, 3.6, 2.2, (1, 0, 0))
small_books("SideboardBooks", 32.6, 4.2, 0.93, 90, n=3, seed=41)
box("SideboardTray", "walnut", (32.48, 4.7, 0.93), (32.86, 4.98, 0.95), C_FURN)
for k in range(3):
    mug("SBCup%d" % k, 32.56 + k * 0.1, 4.84, 0.95, ("ceramic", "terracotta", TEXTILE[1])[k])

# --- canopy room: place settings, a runner, plants, chairs a little out of line
for ob in [o for o in C_FURN.objects if o.name.startswith("dining_chair_02") and CR[0] < o.location.x < CR[1]]:
    ob.rotation_euler.z += math.radians(LIVE.uniform(-7, 7))
    ob.location.y += (1 if ob.location.y > CAN[1] else -1) * LIVE.uniform(0.0, 0.1)
box("CanopyRunner", TEXTILE[0], (CAN[0] - 1.3, CAN[1] - 0.16, 0.75), (CAN[0] + 1.3, CAN[1] + 0.16, 0.754), C_FURN)
for k in range(4):
    x = CAN[0] - 1.1 + k * 0.73
    for side_ in (-1, 1):
        plate("CanPlate", x, CAN[1] + side_ * 0.3, 0.75, 0.12)
        cyl("CanGlass", "glass", (x + 0.16, CAN[1] + side_ * 0.18, 0.754), (x + 0.16, CAN[1] + side_ * 0.18, 0.86), 0.032, C_FURN, 20)
put("potted_plant_04", 16.15, -4.1, 120, s=2.6)
put("potted_plant_04", 20.45, -4.05, 0, s=2.2)
basket("CanopyBasket", 16.95, -4.15, 0.18, 0.3, [TEXTILE[2]])

# --- reading: footstools, throws, open book and mug on the side tables, a magazine basket, clock
for k, cx in enumerate(READ_SEATS):
    put("Ottoman_01", cx + (-0.1 if k == 0 else 0.1), 4.55, (-9.0 if k == 0 else 9.0), s=0.68)
    soft_box("ReadThrow%d" % k, (STRIPE, TEXTILE[0])[k], (cx - 0.3, 5.6, 0.47), (cx + 0.25, 5.85, 0.5), (-15, 15)[k], (cx, 5.7, 0), 0.015, 3)
    sx = cx - 0.95 if k == 0 else cx + 0.95
    mug("ReadMug%d" % k, sx + (0.12 if k == 0 else -0.12), 4.62, 0.55, TEXTILE[(2, 4)[k]])
basket("ReadBasket", 8.78, 4.45, 0.17, 0.3, [TEXTILE[3], TEXTILE[1]])
wall_clock("ReadClock", 8.46 + 0.06, 5.0, 2.25, (1, 0, 0))

# --- shop: stacked goods, textile piles, bins of rolled throws and cushions
for k, (dx, dy_, c_) in enumerate(((-0.85, -3.2, TEXTILE[0]), (-0.4, -3.65, TEXTILE[1]), (0.35, -3.2, TEXTILE[3]))):
    z = SHOP_TOP
    for j in range(4):
        z = folded_blanket("ShopPile%d" % k, SC + dx, dy_, z, 0.3, 0.24, LIVE.uniform(-4, 4), (c_, STRIPE, TEXTILE[2], TEXTILE[4])[(j + k) % 4], 1)
for k in range(5):
    plate("ShopPlates", SC + 0.95, -3.6, SHOP_TOP + k * 0.018, 0.12, "terracotta" if k % 2 else "ceramic")
BIN = material("Wire bin", "#2A2A2A", 0.4, metallic=0.8)
for k, (bx, fill) in enumerate(((8.75, [STRIPE, TEXTILE[0], TEXTILE[1]]), (8.75, None))):
    by = -2.95 if k == 0 else -3.75
    if fill is None:
        continue
    box("ShopBin", BIN, (bx - 0.35, by - 0.3, 0.0), (bx + 0.35, by + 0.3, 0.02), C_FURN)
    for sx_ in (-1, 1):
        box("ShopBinSide", BIN, (bx + sx_ * 0.35 - 0.01, by - 0.3, 0.0), (bx + sx_ * 0.35 + 0.01, by + 0.3, 0.55), C_FURN)
    for sy_ in (-1, 1):
        box("ShopBinSide", BIN, (bx - 0.35, by + sy_ * 0.3 - 0.01, 0.0), (bx + 0.35, by + sy_ * 0.3 + 0.01, 0.55), C_FURN)
    # rolls stand almost upright inside the bin (inner 0.68 x 0.58): radius + lean stay clear of the sides
    for j in range(8):
        px, py = bx - 0.24 + (j % 4) * 0.16, by + (-0.13 if j < 4 else 0.13)
        lean = Vector((LIVE.uniform(-0.015, 0.015), (0.05 if j < 4 else -0.05) + LIVE.uniform(-0.02, 0.02), 0.0))
        top = 0.6 + LIVE.uniform(0, 0.14)
        cyl("ShopRoll", fill[j % len(fill)], (px - lean.x, py - lean.y, 0.025), (px + lean.x, py + lean.y, top), 0.068, C_FURN, 20)

# --- more price tags (room signs and info cards removed 12-05: the rooms read without them)
MORE_TAGS = [(25.4, -6.2, STOP, 0), (14.72, 4.88, 0.55, 0)]     # placed once price_tag() exists


def recentre_plants(prefixes=("pachira", "calathea")):
    """Poly Haven plants carry parented parts whose geometry sits off the collection origin: shift each instance so
    the plant's real footprint is centred on the point it was placed at."""
    targets = {o.name: o.location.copy() for o in C_FURN.objects if o.type == "EMPTY" and o.name.startswith(prefixes)}
    deps = bpy.context.evaluated_depsgraph_get()
    box_ = {}
    for inst in deps.object_instances:
        if not inst.is_instance or inst.parent is None or inst.parent.original.name not in targets:
            continue
        ob = inst.object
        if ob.type != "MESH":
            continue
        lo, hi = box_.setdefault(inst.parent.original.name, ([1e9, 1e9], [-1e9, -1e9]))
        for c in ob.bound_box:
            w = inst.matrix_world @ Vector(c)
            lo[0], lo[1] = min(lo[0], w.x), min(lo[1], w.y)
            hi[0], hi[1] = max(hi[0], w.x), max(hi[1], w.y)
    for name, (lo, hi) in box_.items():
        ob = bpy.data.objects[name]
        cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
        ob.location.x += targets[name].x - cx
        ob.location.y += targets[name].y - cy
        print("RECENTRE", name, round(targets[name].x - cx, 2), round(targets[name].y - cy, 2))



# ===================== s 34-38: exit hall (x 0.5..3.8) =====================
table("ExitBench", 2.0, 4.8, 2.4, 0.45, 0.44, "oak", "oak")

# ---------- the open hall between the room sets: rest nooks and big plants (IKEA aisle seating) ----------
# the side of the path facing each room set was bare floor; each nook sits against the long wall, clear of the path
HALL_RUG = material("Hall rug", "#6E6A63", 0.95, noise=0.35, noise_scale=140, bump=0.15)


def rest_nook(name, cx, side, plants=(-1.95, 1.95)):
    """two armchairs against the long wall, a low table in front, plants either side, a lamp and a print."""
    s = side
    yw = s * YB
    box(name + "Rug", HALL_RUG, (cx - 1.5, yw - s * 2.75, 0.0), (cx + 1.5, yw - s * 0.25, 0.012), C_FURN)
    chair_face = 180 if s < 0 else 0                 # backs to the wall, looking at the path
    for dx in (-0.62, 0.62):
        put("modern_arm_chair_01", cx + dx, yw - s * 0.85, chair_face + (8 if dx < 0 else -8))
    put("modern_coffee_table_01", cx, yw - s * 1.95, 0)
    mug(name + "Mug", cx - 0.25, yw - s * 1.9, 0.39, TEXTILE[0])
    for dx in plants:
        put("potted_plant_01", cx + dx, yw - s * 0.5, LIVE.uniform(0, 360), s=1.2 if dx < 0 else 1.05)
    floor_lamp(cx + 1.35, yw - s * 0.45, 1.6)
    art(name + "Art", cx, yw, 1.35, 1.6, 0.9, -s, [ART[4], ART[3], ART[2]])
    ld = bpy.data.lights.new(name + "Sky", "AREA")              # a soft wash from the lattice, like the room sets
    ld.energy, ld.size, ld.shape, ld.size_y = 140, 3.0, "RECTANGLE", 2.2
    ld.color = lin("#FFE9D2")
    lo_ = bpy.data.objects.new(name + "Sky", ld)
    scene.collection.objects.link(lo_)
    lo_.location = (cx, yw - s * 1.5, 3.6)


rest_nook("NookA", 28.9, -1, plants=(1.95,))   # across from the café; no west plant (it hit the lounge wall at x 27)
rest_nook("NookC", 12.2, -1)       # across from the reading room
for x, y, sc in ((3.4, 6.1, 1.0), (24.3, 6.1, 1.2), (21.9, 6.2, 1.0)):   # by the exit bench, across from the lounge (none at the doors)
    put("potted_plant_01", x, y, LIVE.uniform(0, 360), s=sc)


# courtyards: benches either side of the axis (no trees)
for cx in (L + COURT / 2, -COURT / 2, BX - COURT / 2):     # B's west court too: seen at the loop seam
    for y in (-4.2, 4.2):
        table("CourtBench", cx, y, 2.4, 0.45, 0.44, "oak", "steel")

# ---------- small realistic details ----------
for side in (-1, 1):                                   # skirting along the hall walls, a sprinkler main overhead
    y0 = side * (HW - T)
    box("Skirting", "ink", (0.5, min(y0, y0 - side * 0.015), 0.0), (L - 0.5, max(y0, y0 - side * 0.015), 0.09), C_SHELL)
SPR = material("Sprinkler red", "#A3241C", 0.45)
cyl("SprinklerMain", SPR, (1.0, 0.6, HH - 0.35), (L - 1.0, 0.6, HH - 0.35), 0.04, C_SHELL, 16)
for k in range(12):
    x = 2.0 + k * 3.0
    cyl("SprinklerDrop", SPR, (x, 0.6, HH - 0.35), (x, 0.6, HH - 0.7), 0.015, C_SHELL, 8)
    cyl("SprinklerHead", "galv", (x, 0.6, HH - 0.7), (x, 0.6, HH - 0.76), 0.02, C_SHELL, 12, r2=0.035)
EXIT = material("Exit sign", "#2E9E5A", 0.4, emit=3.0)
for xs, face in ((0.55, 1), (L - 0.55, -1)):          # lit exit signs over both doors (inside)
    box("ExitSign", "white", (xs - 0.02 * face, -0.3, 2.55), (xs + 0.03 * face, 0.3, 2.8), C_SHELL)
    box("ExitSignFace", EXIT, (xs + 0.03 * face, -0.26, 2.58), (xs + 0.035 * face, 0.26, 2.77), C_SHELL)
for key, x0, x1, side in (("cafe", 27.0, 33.0, 1), ("lounge", 21.5, 27.0, -1), ("reading", 8.4, 15.4, 1),
                          ("shop", SHOP[0], SHOP[1], -1)):     # wall sockets
    yw = side * (YB - 0.12)
    for x in (x0 + 0.6, x1 - 0.6):
        box("Socket", "white_lacq", (x - 0.04, min(yw, yw - side * 0.012), 0.3), (x + 0.04, max(yw, yw - side * 0.012), 0.38), C_FURN)
TAG = material("Price tag", "#F4F1E8", 0.6)
TAGBAR = material("Price tag bar", "#E2B93B", 0.5)


def price_tag(x, y, z, rot):
    box("Tag", TAG, (x - 0.06, y - 0.002, z), (x + 0.06, y + 0.002, z + 0.08), C_FURN, rot, (x, y, 0))
    box("TagBar", TAGBAR, (x - 0.06, y - 0.003, z + 0.06), (x + 0.06, y + 0.003, z + 0.08), C_FURN, rot, (x, y, 0))
    box("TagFoot", TAG, (x - 0.06, y - 0.04, z), (x + 0.06, y + 0.002, z + 0.003), C_FURN, rot, (x, y, 0))


price_tag(24.35, -4.0, 0.382, 0)          # on the low Kresling table
price_tag(30.8, 4.05, 0.75, 0)            # café table
price_tag(SC + 0.9, -3.1, SHOP_TOP, 0)    # shop table
price_tag(18.9, 1.0, 0.75, 0)             # canopy room table
for t_ in MORE_TAGS:
    price_tag(*t_)




# ---------- light ----------
def area(name, loc, size, energy, sy=None, color="#FFF1DE", rot=None):
    li = bpy.data.lights.new(name, "AREA")
    li.shape = "RECTANGLE"
    li.size, li.size_y = size, sy or size
    li.energy = energy
    li.color = lin(color)
    ob = bpy.data.objects.new(name, li)
    C_LIGHT.objects.link(ob)
    ob.location = loc
    if rot:
        ob.rotation_euler = rot
    ob.visible_camera = False
    return ob


def spot(name, loc, target, energy, angle=30, color="#FFE6C8"):
    li = bpy.data.lights.new(name, "SPOT")
    li.energy = energy
    li.spot_size = math.radians(angle)
    li.spot_blend = 0.7
    li.shadow_soft_size = 0.04
    li.color = lin(color)
    ob = bpy.data.objects.new(name, li)
    C_LIGHT.objects.link(ob)
    ob.location = loc
    d = (Vector(target) - Vector(loc)).normalized()
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cyl("SpotBody", "steel", Vector(loc) - d * 0.02, Vector(loc) + d * 0.18, 0.045, C_LIGHT, 16)
    return ob


for ox, coll_ in ((0.0, C_LIGHT),):        # building B gets these through its interior instance
    for k in range(6):
        for y in (-3.6, 3.4):
            area("HallFill", (ox + 3.5 + k * 6.2, y, HH - 1.4), 1.6, 12)   # the aisle stays dim; the room sets carry the light
# track rails at 5.2 m along both sides; spots on each room set
TRACK_Z = 5.2
for y in (-2.4, 2.4):
    box("Track", "steel", (34.2, y - 0.02, TRACK_Z), (36.0, y + 0.02, TRACK_Z + 0.04), C_LIGHT)
    for xh in (34.4, 35.8):
        cyl("TrackHang", "steel", (xh, y, TRACK_Z + 0.04), (xh, y, HH - 0.55), 0.004, C_LIGHT, 6)
# the room sets now have their own ceilings and lights (room_ceiling); the track only lights the entry
SPOTS = [((35.0, 2.4, TRACK_Z), (34.6, 6.5, 1.6), 180), ((35.4, 2.4, TRACK_Z), (35.3, 3.9, 1.0), 120)]    # entry
for i, (p, q, e) in enumerate(SPOTS):
    spot("Spot%d" % i, p, q, e)
for i, (p, q) in enumerate(READ_LIGHTS):          # the reading lamps: a warm cone from each lamp head onto the lap
    li = bpy.data.lights.new("ReadLamp%d" % i, "SPOT")
    li.energy, li.spot_size, li.spot_blend, li.shadow_soft_size = 75, math.radians(70), 0.5, 0.03
    li.color = lin("#FFD6A0")
    ob = bpy.data.objects.new("ReadLamp%d" % i, li)
    C_LIGHT.objects.link(ob)
    ob.location = p
    ob.rotation_euler = (q - p).normalized().to_track_quat("-Z", "Y").to_euler()
spot("CanopySpotA", (16.5, -1.0, CH - 0.02), (17.7, 1.4, 3.6), 120, 40)
spot("CanopySpotB", (20.1, -1.0, CH - 0.02), (18.9, 1.4, 3.6), 120, 40)
area("CanopyFill", (18.3, -2.2, CH - 0.03), 2.0, 45, sy=1.0)
area("CanopyFill2", (16.5, 3.6, CH - 0.03), 1.0, 30)
area("CanopyFill3", (20.0, 3.6, CH - 0.03), 1.0, 30)
# with the room's ceiling gone it needs its own even light, like the other room sets (hidden panels)
area("CanopySky", (18.3, 1.4, 3.05), 3.6, 130, sy=1.8, color="#FFF4E6")                 # onto the table
area("CanopyUp", (18.3, 0.9, 2.5), 3.4, 35, sy=2.6, color="#FFF1E0", rot=(math.pi, 0, 0))  # onto the canopy's underside
for y in (-3.6, 3.6):
    area("CanopyWallWash", (18.3, y, 3.9), 4.6, 55, sy=0.8, color="#FFF4E6")
# raking light: low, narrow spots on the side walls graze the canopy's underside so every fold casts its facet light/dark
for i, (p, q) in enumerate((((15.85, 3.6, 3.3), (20.0, 0.6, 3.95)), ((20.75, 3.6, 3.3), (16.6, 0.6, 3.95)),
                            ((18.3, 4.35, 3.1), (18.3, -2.0, 4.1)))):
    li = bpy.data.lights.new("CanopyRake%d" % i, "SPOT")
    li.energy, li.spot_size, li.spot_blend, li.shadow_soft_size = (170, 120, 140)[i], math.radians(40), 0.35, 0.02
    li.color = lin("#FFE9CF")
    ob = bpy.data.objects.new("CanopyRake%d" % i, li)
    C_LIGHT.objects.link(ob)
    ob.location = p
    ob.rotation_euler = (Vector(q) - Vector(p)).normalized().to_track_quat("-Z", "Y").to_euler()
    cyl("RakeBody", "steel", Vector(p) - (Vector(q) - Vector(p)).normalized() * 0.15, Vector(p), 0.05, C_LIGHT, 16)



# ---------- no ceilings over the room sets (IKEA Gwangmyeong photos): one open white lattice frame spans the hall
# at 4.5 m (the pendants' and canopy's design ceiling); lights, tracks and pendants hang from it, the dark roof,
# ducts and beams stay visible above ----------
FRAME_Z = 4.5
FRAME_X = (3.9, 33.9)                       # between the double-height entry and exit halls
FRAME_W = material("Lattice frame", "#E7E6E2", 0.5)
TRACK_B = material("Track black", "#1B1B1C", 0.45, metallic=0.3)
FX = [FRAME_X[0] + 2.5 * k for k in range(13)]
FY = [-YB + (2 * YB) * k / 5 for k in range(6)]
for x in FX:                                # primary members, 0.1 x 0.3
    box("FrameP", FRAME_W, (x - 0.05, -YB, FRAME_Z), (x + 0.05, YB, FRAME_Z + 0.3), C_SHELL)
for y in FY:
    box("FrameP", FRAME_W, (FRAME_X[0], y - 0.05, FRAME_Z), (FRAME_X[1], y + 0.05, FRAME_Z + 0.3), C_SHELL)
for k in range(int((FRAME_X[1] - FRAME_X[0]) / 0.625) + 1):     # secondary slats, 0.03 x 0.12
    x = FRAME_X[0] + k * 0.625
    if all(abs(x - p) > 0.1 for p in FX):
        box("FrameS", FRAME_W, (x - 0.015, -YB, FRAME_Z + 0.18), (x + 0.015, YB, FRAME_Z + 0.3), C_SHELL)
for a, b in zip(FY, FY[1:]):
    for q in (1, 2, 3):
        y = a + (b - a) * q / 4
        box("FrameS", FRAME_W, (FRAME_X[0], y - 0.015, FRAME_Z + 0.18), (FRAME_X[1], y + 0.015, FRAME_Z + 0.3), C_SHELL)
for i, x in enumerate(FX):                  # hangers to the roof beams
    for j, y in enumerate(FY):
        if (i + j) % 2 == 0:
            cyl("FrameHang", "steel", (x, y, FRAME_Z + 0.3), (x, y, HH - 0.57), 0.008, C_SHELL, 6)
# a few white panels laid on the lattice, as in the photos
for x0_, y0_ in ((28.9, FY[3]), (21.4, FY[1]), (11.4, FY[3]), (6.4, FY[1]), (16.4, FY[2]), (31.4, FY[1])):
    box("FramePanel", "white", (x0_ + 0.06, y0_ + 0.06, FRAME_Z + 0.3), (x0_ + 2.44, FY[FY.index(y0_) + 1] - 0.06, FRAME_Z + 0.32), C_SHELL)


def track(name, x0, x1, y, heads, energy):
    """A black track under the lattice with spot heads aimed at targets (soft, wide)."""
    box(name, TRACK_B, (x0, y - 0.02, FRAME_Z - 0.04), (x1, y + 0.02, FRAME_Z), C_LIGHT)
    for k, tgt in enumerate(heads):
        x = x0 + (x1 - x0) * (k + 0.5) / len(heads)
        p = Vector((x, y, FRAME_Z - 0.12))
        d = (Vector(tgt) - p).normalized()
        cyl(name + "Head", TRACK_B, p - d * 0.06, p + d * 0.12, 0.04, C_LIGHT, 16)
        li = bpy.data.lights.new(name + "Spot", "SPOT")
        li.energy, li.spot_size, li.spot_blend, li.shadow_soft_size = energy, math.radians(55), 0.8, 0.12
        li.color = lin("#FFEBD2")
        ob = bpy.data.objects.new(name + "Spot", li)
        C_LIGHT.objects.link(ob)
        ob.location = p + d * 0.13
        ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


RATTAN = material("Rattan", "#C8A06A", 0.85, noise=0.5, noise_scale=90, bump=0.3)
DOME = material("Dome white", "#F1F0EC", 0.35)


def pendant_lamp(name, x, y, bottom, r, h, mat, watt=40):
    """A simple dome pendant on a cord from the lattice."""
    cyl(name + "Cord", "ink", (x, y, bottom + h), (x, y, FRAME_Z), 0.004, C_FURN, 6)
    cyl(name + "Shade", mat, (x, y, bottom + h), (x, y, bottom), 0.05, C_FURN, 40, r2=r)
    cyl(name + "Rim", mat, (x, y, bottom + 0.01), (x, y, bottom), r, C_FURN, 40)
    li = bpy.data.lights.new(name + "Bulb", "POINT")
    li.energy, li.shadow_soft_size, li.color = watt, 0.05, lin("#FFD9A8")
    ob = bpy.data.objects.new(name + "Bulb", li)
    C_LIGHT.objects.link(ob)
    ob.location = (x, y, bottom + 0.06)


# the room sets: even soft light from above (hidden panels), tracks with soft spots, a fill from the open front
ROOMS = (("cafe", 27.0, 33.0, 1, 2.5, 380), ("lounge", 21.5, 27.0, -1, 2.5, 380),
         ("reading", 8.4, 15.4, 1, 2.5, 440), ("shop", SHOP[0], SHOP[1], -1, 2.3, 320))
for key, x0, x1, s, dt, e in ROOMS:
    ya, yb = sorted((s * dt, s * (YB - 0.12)))
    yc = (ya + yb) / 2
    area("RoomSky_" + key, ((x0 + x1) / 2, yc, 4.1), (x1 - x0) - 0.6, e, sy=(yb - ya) - 0.5, color="#FFF4E6")
    area("RoomFront_" + key, ((x0 + x1) / 2, s * (dt - 0.6), 3.6), (x1 - x0) - 0.8, e * 0.12, sy=0.6,
         color="#FFF4E6", rot=(math.radians(s * 35), 0, 0))
    yt = s * 4.02 if abs(4.02 - dt) > 0.3 else s * (dt + 0.8)
    track("Track_" + key, x0 + 0.4, x1 - 0.4, yt,
          [((x0 + x1) / 2 + dx, s * (YB - 0.2), 1.3) for dx in (-1.8, -0.6, 0.6, 1.8)], 70)
# pendants as in the photos: a rattan dome over the lounge table, white domes over the shop table
pendant_lamp("LoungePend", 24.0, -4.35, 1.95, 0.32, 0.4, RATTAN, 45)
for dx in (-0.7, 0.0, 0.7):
    pendant_lamp("ShopPend%d" % round(dx * 10), SC + dx, -3.4, 2.05, 0.19, 0.24, DOME, 25)
# café: a short rail under the lattice carries the three fold pendants
box("PendRail", FRAME_W, (28.3, CAFE_Y - 0.03, FRAME_Z - 0.06), (31.7, CAFE_Y + 0.03, FRAME_Z), C_FURN)
box("CanopyRail", FRAME_W, (16.2, CAN[1] - 0.03, FRAME_Z - 0.06), (20.4, CAN[1] + 0.03, FRAME_Z), C_FURN)


# the aisle: linear pendants over the path (banners and cable trays removed at the user's request)
def in_canopy(x, pad=0.2):                 # keep aisle lights out of the canopy room
    return CR[0] - 0.12 - pad < x < CR[1] + 0.12 + pad


LINE = material("Linear light", "#FFF6EA", 0.3, emit=3.0)
for (xa, ya_), (xb, yb_) in zip(PATH[1:-2], PATH[2:-1]):        # linear lights following the meandering path
    seg = Vector((xb - xa, yb_ - ya_, 0))
    n = max(1, int(seg.length // 2.4))
    for k in range(n):
        p = Vector((xa, ya_, 3.75)) + seg * ((k + 0.5) / n)
        d = seg.normalized() * 0.7
        if in_canopy(p.x, 0.9):
            continue
        cyl("LinearBody", "ink", p - d, p + d, 0.03, C_SHELL, 12)
        cyl("LinearFace", LINE, p - d + Vector((0, 0, -0.025)), p + d + Vector((0, 0, -0.025)), 0.018, C_SHELL, 12)
        for e_ in (-1, 1):
            top = FRAME_Z if FRAME_X[0] < p.x < FRAME_X[1] else HH - 0.57
            cyl("LinearWire", "steel", p + d * 0.9 * e_, p + d * 0.9 * e_ + Vector((0, 0, top - 3.75)), 0.003, C_SHELL, 6)

SKY_STRENGTH = 0.15
sun = bpy.data.lights.new("Sun", "SUN")
sun.energy, sun.angle = 4.2, math.radians(3.0)     # a softer edge: no hard shadow bands indoors
SUN = bpy.data.objects.new("Sun", sun)
scene.collection.objects.link(SUN)       # not in Lights: that collection is instanced into building B

world = bpy.data.worlds.new("World")
world.use_nodes = True
wn = world.node_tree
bg = next(nd for nd in wn.nodes if nd.type == "BACKGROUND")
# 12-06: Blender's physical sky instead of the garden HDRI. It has no trees or clouds to turn with the sun (the walk's
# loop seam swings the sun back to the morning), and its colour follows the sun: blue at noon, warm near the horizon.
# The sun disc is off: the Sun lamp gives the direct light.
SKY = wn.nodes.new("ShaderNodeTexSky")
SKY.sky_type = "MULTIPLE_SCATTERING"
SKY.sun_disc = False
SKY.air_density, SKY.aerosol_density = 1.0, 1.4      # a little haze: a softer, paler horizon
wn.links.new(SKY.outputs["Color"], bg.inputs["Color"])
bg.inputs["Strength"].default_value = SKY_STRENGTH
scene.world = world


def set_sun(azimuth, elevation, warm):
    """azimuth: compass degrees the sun stands at (90 east, 180 south, 270 west)."""
    a, e = math.radians(azimuth), math.radians(elevation)
    to_sun = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
    SUN.rotation_euler = (-to_sun).to_track_quat("-Z", "Y").to_euler()
    sun.color = lin(warm)
    SKY.sun_rotation = math.radians(azimuth)          # the sky node's rotation is the compass azimuth (0 north, 90 east)
    SKY.sun_elevation = math.radians(elevation)


# ---------- visitors (Renderpeople free scanned people, 05_models/assets/people_rp) ----------
# each blend holds one textured mesh; posedplus/posed_00178 are modelled in cm.
# face: the compass-free angle (degrees from +x, anticlockwise) the person looks along.
PEOPLE_DIR = os.path.join(ROOT, "05_models", "assets", "people_rp")
PEOPLE = {   # key: (blend, scale, front of the scan as an angle from +x)
    "dennis": ("rp_dennis_posed_004/rp_dennis_posed_004_100k.blend", 1.0, -90),     # object scale 0.01 already set
    "family": ("rp_fabienne_percy_posed_001/rp_fabienne_percy_posed_001_60k.blend", 1.0, -90),
    "mei":    ("rp_mei_posed_001/rp_mei_posed_001_100k.blend", 1.0, -90),
    "lookup": ("rp_posedplus_00068_18/rp_posedplus_00068_18_100k/rp_posedplus_00068_18_100k.blend", 0.01, -90),
    "listen": ("rp_posed_00178_29/rp_posed_00178_29.blend", 0.01, -90),
}
C_PEOPLE = bpy.data.collections.new("People")
scene.collection.children.link(C_PEOPLE)
_PEOPLE_SRC = {}


def person(key, x, y, face):
    path, s, front = PEOPLE[key]
    if key not in _PEOPLE_SRC:
        with bpy.data.libraries.load(os.path.join(PEOPLE_DIR, path), link=False) as (src, dst):
            dst.objects = list(src.objects)
        src_ob = next(o for o in dst.objects if o is not None and o.type == "MESH")
        m0 = src_ob.matrix_basis.copy()          # scans are Y-up meshes with a 90° x rotation (world matrix not evaluated yet)
        pts = [m0 @ Vector(c) for c in src_ob.bound_box]
        foot = Vector(((min(p.x for p in pts) + max(p.x for p in pts)) / 2,
                       (min(p.y for p in pts) + max(p.y for p in pts)) / 2,
                       min(p.z for p in pts)))
        _PEOPLE_SRC[key] = (src_ob, m0, foot)
        ob = src_ob
    else:
        src_ob, m0, foot = _PEOPLE_SRC[key]
        ob = src_ob.copy()                       # shares the mesh and its textures
    src_ob, m0, foot = _PEOPLE_SRC[key]
    ob.parent = None
    ob.name = "Person_" + key
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    C_PEOPLE.objects.link(ob)
    ob.matrix_world = (Matrix.Translation((x, y, 0.0)) @ Matrix.Rotation(math.radians(face - front), 4, "Z")
                       @ Matrix.Scale(s, 4) @ Matrix.Translation(-foot) @ m0)
    return ob


# mostly mid-distance, on the aisle or at room openings, turned away or sideways; never in front of an element.
# one copy of each scan per frame.
VISITORS = [
    ("mei",    28.8, -0.75, 180),    # entry: walking down the aisle, away from the camera
    ("dennis", 34.2,  1.35, 200),    # entry: by the first room, hands in pocket
    ("listen", 31.2,  2.3,  115),    # café: at the café opening, looking in
    ("dennis", 24.4, -1.5, -120),    # lounge: looking into the room set
    ("lookup", 17.2, -0.6, 15),     # canopy: looking up at the folds
    ("mei",    12.6, -0.9,  175),    # reading: passing on the aisle
    ("dennis", 10.4,  2.9,   80),    # reading: at the bookcase side of the room
    ("listen",  4.35, -4.55, 160),   # shop: browsing the west bookcase, clear of the fold shelves
    ("family",  7.4, -1.2, -100),    # shop: on the aisle by the shop
    ("mei",     2.5,  0.25, 205),    # exit: heading out
]
for key, x, y, face in VISITORS:
    person(key, x, y, face)


# ---------- building B (and C): the same interior as A, as collection instances ----------
# Seen through the next building's entrance glass at the walk's loop seam: it must read as the same lit hall
# (12-06: the old stand-in, a back wall and two lights at the far end of B, showed a black interior).
for ox_ in (DX, BX, L + COURT):
    for c_ in (C_ROOM, C_FURN, C_EL, C_LIGHT, C_PEOPLE):
        ob = bpy.data.objects.new("Inst_%s_%d" % (c_.name, ox_), None)
        ob.instance_type = "COLLECTION"
        ob.instance_collection = c_
        ob.location = (ox_, 0.0, 0.0)
        C_B.objects.link(ob)


# ---------- cameras and the time of day along the walk ----------
def camera(name, loc, target, lens):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.05
    cd.sensor_width = 36.0
    cd.dof.use_dof = True
    cd.dof.focus_distance = (Vector(target) - Vector(loc)).length
    cd.dof.aperture_fstop = 11.0 if loc[2] > 10 else 4.0
    ob = bpy.data.objects.new(name, cd)
    scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


# name: (camera loc, target, lens, sun azimuth, sun elevation, sun colour, exposure)
VIEWS = {
    "court":   ((L + 10.5, -2.2, 1.6), (L, 0.3, 3.2), 24, 100, 18, "#FFE2BE", 0.2),
    "entry":   ((36.6, -1.2, 1.6), (20.0, -0.6, 1.9), 22, 98, 30, "#FFE8CC", 0.15),
    "cafe":    ((32.0, -1.6, 1.55), (29.6, 4.8, 1.7), 22, 135, 36, "#FFEED8", -0.1),
    "lounge":  ((27.8, 0.4, 1.45), (23.8, -4.8, 0.45), 22, 160, 45, "#FFF2E2", -0.1),
    "canopy":  ((20.5, -2.5, 1.5), (18.1, 1.4, 2.7), 17, 185, 48, "#FFF3E4", -0.1),
    "reading": ((14.8, 0.4, 1.5), (11.2, 5.6, 1.0), 20, 210, 44, "#FFF0DE", -0.1),
    "shop":    ((10.2, 0.7, 1.55), (6.0, -6.0, 1.0), 20, 232, 34, "#FFEACF", -0.1),
    "exit":    ((5.8, 4.8, 1.6), (0.3, -1.4, 2.0), 20, 262, 30, "#FFDDB4", 0.1),
    "aerial":  ((L + 30.0, -34.0, 58.0), (8.0, 0.0, 0.0), 28, 160, 38, "#FFF0DC", 0.2),     # above the street wall (12-06)
    # frontal shots (12-06): level camera square to each set, so verticals stay straight and the whole set shows
    "front_cafe":     ((30.0, -2.6, 1.5), (30.0, 6.7, 1.5), 22, 135, 36, "#FFEED8", -0.1),
    "front_lounge":   ((24.25, 2.6, 1.5), (24.25, -6.7, 1.5), 22, 160, 45, "#FFF2E2", -0.1),
    "front_canopy":   ((18.3, -4.3, 1.5), (18.3, 4.6, 1.5), 16, 185, 48, "#FFF3E4", -0.1),
    "front_reading":  ((11.9, -2.8, 1.5), (11.9, 6.7, 1.5), 20, 210, 44, "#FFF0DE", -0.1),
    "front_shop":     ((6.4, 2.6, 1.5), (6.4, -6.7, 1.5), 22, 232, 34, "#FFEACF", -0.1),
    "front_entrance": ((L + 11.5, 0.0, 1.6), (L, 0.0, 1.6), 20, 98, 40, "#FFE8CC", 0.2),
    "front_exit":     ((8.5, 2.2, 1.6), (0.0, 2.2, 1.6), 18, 262, 30, "#FFDDB4", 0.1),
    "inside_entrance": ((L - 14.0, 0.75, 1.6), (L, 0.75, 1.0), 18, 98, 24, "#FFE2BE", 0.1),   # the entrance wall from inside (12-06)
    # 12-07 entrance set: same frame, the louver fold paired with the time of day (render each with its FA_LOUVER_FOLD)
    "front_entrance_noon": ((L + 11.5, 0.0, 1.6), (L, 0.0, 1.6), 20, 150, 58, "#FFF4E6", 0.1),
    "front_entrance_dusk": ((L + 11.5, 0.0, 1.6), (L, 0.0, 1.6), 20, 285, 1.5, "#FF9A5C", 1.3),
    # 12-07 exit set: same frame as front_exit, the louver fold paired with the time of day (FA_LOUVER_FOLD 55 / 20)
    "front_exit_noon": ((8.5, 2.2, 1.6), (0.0, 2.2, 1.6), 18, 235, 45, "#FFF4E6", 0.45),
    "front_exit_dusk": ((8.5, 2.2, 1.6), (0.0, 2.2, 1.6), 18, 265, 8, "#FF9A5C", 0.9),
    # 12-07 cafe set: same frame and sun as front_cafe; the room light is dimmed and the fold pendants carry the
    # scene (render each with its FA_PENDANT_STEP, FA_CAFE_DIM and FA_PEND_BOOST)
    "front_cafe_lit":     ((30.0, -2.6, 1.5), (30.0, 6.7, 1.5), 22, 135, 36, "#FFEED8", -0.1),
}
# lens shift (fraction of the sensor width) for the frontal shots: lift the frame instead of tilting the camera;
# front_exit stands north of the shop wall and shifts left to centre the exit facade
SHIFT = {"front_canopy": (0.0, 0.1), "front_entrance": (0.0, 0.12), "front_exit": (-0.13, 0.06),
         "front_entrance_noon": (0.0, 0.12), "front_entrance_dusk": (0.0, 0.12),
         "front_exit_noon": (-0.13, 0.06), "front_exit_dusk": (-0.13, 0.06)}
# frontal shots: visitors standing right in front of the lens would hide the set, so they step out of that shot
FRONT_CLEAR = {"front_cafe": 3.0, "front_cafe_lit": 3.0, "front_lounge": 4.5, "front_reading": 3.0, "front_shop": 4.5, "front_exit": 3.0, "front_exit_noon": 3.0, "front_exit_dusk": 3.0, "inside_entrance": 3.0}
FRONT_EMPTY = {"front_reading": (8.45, 15.35, 1.0, 6.65),   # x0, x1, y0, y1: visitors in this box step out of the shot
               # 12-07: the exit hall is empty in the walkthrough's exit view, so its fold variants are too
               "front_exit_noon": (-1.0, 8.5, -2.1, 7.0), "front_exit_dusk": (-1.0, 8.5, -2.1, 7.0)}
CAMS = {k: camera(k, v[0], v[1], v[2]) for k, v in VIEWS.items()}
for k, (sx, sy) in SHIFT.items():
    CAMS[k].data.shift_x, CAMS[k].data.shift_y = sx, sy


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
cy.transparent_max_bounces = 16
cy.caustics_reflective = False
cy.caustics_refractive = False
cy.sample_clamp_indirect = 6.0
scene.render.resolution_x, scene.render.resolution_y = int(1920 * RES), int(1080 * RES)
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.quality = 92
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"

set_sun(180, 45, "#FFF2E2")
if not ({"FA_LOUVER_FOLD", "FA_PENDANT_STEP", "FA_LOUNGE", "FA_CANOPY", "FA_PARTITION", "FA_SHOP"} & set(os.environ)):          # fold studies must not overwrite the walkthrough scene
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "showroom.blend"))

# ---------- 12-07 lounge programs (FA_LOUNGE): the same room shell and frame, a new program built on the Kresling unit
if LOUNGE:
    LX0, LX1, LY0, LY1 = 21.4, 26.94, -6.69, -1.7           # inside the lounge set (21.4: the clock on the west wall)
    keep_ = ("RoomSky_", "RoomFront_", "Track_")
    gone_ = []
    for c_ in (C_FURN, C_EL, C_LIGHT):
        for ob in list(c_.objects):
            if ob.name.startswith(keep_):
                continue
            if ob.type == "MESH" and len(ob.data.vertices):
                vs_ = [ob.matrix_world @ v.co for v in ob.data.vertices]
                p_ = Vector((sum(v.x for v in vs_), sum(v.y for v in vs_), sum(v.z for v in vs_))) / len(vs_)
            else:
                p_ = ob.matrix_world.translation
            if LX0 < p_.x < LX1 and LY0 < p_.y < LY1 and p_.z < 4.3:
                gone_.append(ob)
    for ob in gone_:
        bpy.data.objects.remove(ob, do_unlink=True)
    print("lounge cleared:", len(gone_))

    def unit(x, y, rot=0.0):                                  # one Kresling unit at this fold, standing at (x, y)
        return copy_element(E_STOOL, place((x, y, 0), rot, (*STOOL_CENTRE[FOLD["stool"]], 0)))

    def track_head(x, tgt, energy, angle):                    # a head on the lounge track (y -4.02, under the lattice)
        p_ = Vector((x, -4.02, FRAME_Z - 0.12))
        d_ = (Vector(tgt) - p_).normalized()
        cyl("LHead", TRACK_B, p_ - d_ * 0.06, p_ + d_ * 0.12, 0.04, C_LIGHT, 16)
        li_ = bpy.data.lights.new("LHeadSpot", "SPOT")
        li_.energy, li_.spot_size, li_.spot_blend, li_.shadow_soft_size = energy, math.radians(angle), 0.45, 0.03
        li_.color = lin("#FFE4C4")
        ob_ = bpy.data.objects.new("LHeadSpot", li_)
        C_LIGHT.objects.link(ob_)
        ob_.location = p_ + d_ * 0.13
        ob_.rotation_euler = d_.to_track_quat("-Z", "Y").to_euler()

    PAPER = [material("Paper %d" % i, c, 0.9) for i, c in enumerate(
        ("#F3EFE6", "#E4B04A", "#C4573A", "#3F5A86", "#8C9A7A", "#E8D9C4", "#2F3B4C"))]
    BW = -(YB - 0.12)                                         # back wall face (y)

    if LOUNGE == "stool":
        # FOLD WORKSHOP: a long work table with eight 0.45 Kresling stools, crease patterns pinned on the back wall,
        # paper stock on the shelf, two spare stools by the wall
        CORK = material("Cork", "#B98C5E", 0.95, noise=0.35, noise_scale=160, bump=0.2)
        MAT_G = material("Cutting mat", "#3E6B57", 0.7)
        box("Pinboard", CORK, (22.2, BW, 1.05), (26.3, BW + 0.025, 2.25), C_FURN)
        rnd = random.Random(12)
        for k in range(14):                                   # pinned sheets: crease patterns and test folds
            x_ = 22.35 + (k % 7) * 0.56 + rnd.uniform(-0.05, 0.05)
            z_ = 1.15 + (k // 7) * 0.55 + rnd.uniform(-0.04, 0.04)
            w_, h_ = (0.3, 0.42) if k % 3 else (0.42, 0.3)
            box("PinSheet", PAPER[rnd.choice((0, 0, 0, 1, 2, 3, 4, 5))], (x_, BW + 0.026, z_), (x_ + w_, BW + 0.03, z_ + h_), C_FURN)
            for j in range(4):                                # a few drawn crease lines on each sheet
                zz = z_ + h_ * (j + 1) / 5
                box("PinLine", "ink", (x_ + 0.03, BW + 0.031, zz), (x_ + w_ - 0.03, BW + 0.033, zz + 0.003), C_FURN)
        TX, TY, TH = 24.25, -4.45, 0.74
        table("WorkTable", TX, TY, 2.9, 0.95, TH, top="oak", leg="steel")
        SX = (23.12, 23.87, 24.63, 25.38)
        for x_ in SX:
            for side_, y_ in ((-1, TY - 0.85), (1, TY + 0.85)):
                unit(x_, y_, 0 if side_ < 0 else 180)
                yp = TY + side_ * 0.22
                box("CutMat", MAT_G, (x_ - 0.24, yp - 0.16, TH), (x_ + 0.24, yp + 0.16, TH + 0.004), C_FURN)
                pm = PAPER[rnd.randrange(len(PAPER) - 1)]
                box("Sheet", pm, (x_ - 0.1, yp - 0.1, TH + 0.004), (x_ + 0.1, yp + 0.1, TH + 0.006), C_FURN,
                    rnd.uniform(-25, 25), (x_, yp, 0))
        for k, x_ in enumerate((22.95, 23.55, 24.25, 24.95, 25.6)):      # finished folds along the table's spine
            pm = PAPER[(k * 2 + 1) % (len(PAPER) - 1)]
            cyl("Fold", pm, (x_, TY, TH), (x_, TY, TH + 0.07 + 0.03 * (k % 2)), 0.06, C_FURN, 4 + 2 * (k % 2), r2=0.012, smooth=False)
        for x_ in (23.5, 25.0):
            cyl("PenCup", "ink", (x_, TY + 0.02, TH), (x_, TY + 0.02, TH + 0.1), 0.035, C_FURN, 20)
            for j in range(3):
                cyl("Pen", BOOKS[j * 2], (x_ - 0.01 + j * 0.01, TY + 0.02, TH + 0.05), (x_ - 0.02 + j * 0.02, TY + 0.03, TH + 0.17), 0.004, C_FURN, 6)
        box("Ruler", "steel", (23.9, TY - 0.05, TH), (24.5, TY - 0.02, TH + 0.003), C_FURN)
        mug("WMug", 25.75, TY + 0.25, TH, TEXTILE[4])
        mug("WMug2", 22.8, TY - 0.3, TH, TEXTILE[0])
        bookcase("PaperShelf", 21.79, -4.7, 90, w=2.2, h=1.9, frame="white_lacq", vases=0.15, seed=9, fill=0.8)
        for k in range(3):                                    # paper rolls standing in a basket by the shelf
            cyl("PaperRoll", PAPER[k + 1], (22.05 + k * 0.07, -3.35, 0.05), (22.05 + k * 0.07, -3.35, 0.95 - k * 0.08), 0.035, C_FURN, 20)
        basket("RollBasket", 22.12, -3.35, 0.16, 0.34, [STRIPE])
        unit(26.45, -6.0)                                     # two spare stools by the wall
        unit(26.45, -5.4)
        put("potted_plant_04", 26.5, -2.4, 30, s=2.0)
        for x_ in (23.55, 24.95):
            pendant_lamp("WorkPend", x_, TY, 1.7, 0.22, 0.26, DOME, 40)
        # three people at work on the stools (RenderPeople free rigged scans, posed seated by seated.py)
        sys.path.insert(0, HERE)
        import seated
        seated.seated("claudia", SX[1], TY - 0.8, 180, seat=STOP, lean=14, head_down=20, coll=C_FURN)
        seated.seated("eric", SX[3], TY - 0.8, 180, seat=STOP, lean=8, head_down=6, head_turn=28, coll=C_FURN)
        seated.seated("carla", SX[2], TY + 0.8, 0, seat=STOP, lean=12, head_down=16, head_turn=-15, coll=C_FURN)
    else:
        # KRESLING GALLERY: five 1.05 Kresling units as plinths in two rows, one object each under its own spot,
        # a white gallery wall with three crease drawings; the room light lowered so the spots carry
        GW = material("Gallery wall", "#EEEAE3", 0.92, noise=0.03, noise_scale=6)
        for ob in C_ROOM.objects:
            if ob.name.startswith(("Back_lounge", "Side_lounge")):
                ob.data.materials[0] = GW
        for ob in C_LIGHT.objects:
            if ob.type == "LIGHT" and ob.name.startswith(("RoomSky_lounge", "RoomFront_lounge")):
                ob.data.energy *= 0.3
        PL = [(22.75, -5.55), (24.25, -5.55), (25.75, -5.55), (23.5, -3.9), (25.0, -3.9)]
        # back row open (1.05), front row one step folded (0.85, the user's call on 12-07) so the rows step down
        E_LOW = load_element("stool", lambda n: n.startswith("Hero2_"))
        for k, (x_, y_) in enumerate(PL):
            if k < 3:
                unit(x_, y_)
            else:
                copy_element(E_LOW, place((x_, y_, 0), 0, (*STOOL_CENTRE["Hero2_"], 0)))
        T = STOP
        TF = 0.85                                             # front-row top
        (xa, ya), (xb, yb), (xc, yc), (xd, yd), (xe, ye) = PL
        put("ceramic_vase_03", xa, ya, 0, z=T, s=1.25)
        before_ = set(bpy.data.objects)
        kresling_table("MiniKresling", xb, yb, 0.75, 3, 1)     # a small folded model of the same pattern
        for ob in set(bpy.data.objects) - before_:
            if ob.type == "MESH":
                ob.data.transform(Matrix.Translation((0, 0, T)))
        cyl("GBowl", "terracotta", (xc, yc, T), (xc, yc, T + 0.1), 0.08, C_FURN, 48, r2=0.17)
        cyl("GBowlIn", "ceramic", (xc, yc, T + 0.099), (xc, yc, T + 0.101), 0.15, C_FURN, 48)
        bm_ = bmesh.new()
        bmesh.ops.create_uvsphere(bm_, u_segments=48, v_segments=24, radius=0.13)
        me_ = bpy.data.meshes.new("GSphere")
        bm_.to_mesh(me_)
        bm_.free()
        me_.transform(Matrix.Translation((xd, yd, TF + 0.13)))
        for poly in me_.polygons:
            poly.use_smooth = True
        me_.materials.append(M["ink"])
        C_FURN.objects.link(bpy.data.objects.new("GSphere", me_))
        for k, (h_, r_) in enumerate(((0.34, 0.05), (0.24, 0.045), (0.16, 0.05))):   # three stoneware bottles
            cyl("GBottle", "ceramic" if k != 1 else "terracotta", (xe - 0.1 + k * 0.1, ye, TF), (xe - 0.1 + k * 0.1, ye, TF + h_), r_, C_FURN, 32, r2=0.022)
        for k, x_ in enumerate((23.5, 25.0)):                 # crease drawings between the back-row plinths
            art("CreaseArt%d" % k, x_, BW, 1.45, 0.62, 0.82, 1, [PAPER[0]])
            for j in range(5):
                zz = 1.55 + j * 0.13
                box("CreaseLine", "ink", (x_ - 0.22, BW + 0.032, zz), (x_ + 0.22, BW + 0.034, zz + 0.003), C_FURN)
            for j in range(3):
                xx = x_ - 0.15 + j * 0.15
                box("CreaseLine", "ink", (xx, BW + 0.032, 1.53), (xx + 0.003, BW + 0.034, 2.19), C_FURN)
        for k, (x_, y_) in enumerate(PL):
            track_head(x_, (x_, y_, (T if k < 3 else TF) + 0.15), 420, 16)

# ---------- 12-07 canopy programs (FA_CANOPY): same room and frame, a new program under the Yoshimura canopy
CANOPY_PROG = os.environ.get("FA_CANOPY", "")
TEA_DIM = float(os.environ.get("FA_TEA_DIM", "0.2"))
if CANOPY_PROG:
    gone_ = []
    for c_ in (C_FURN, C_EL):
        for ob in list(c_.objects):
            if ob.type == "MESH" and len(ob.data.vertices):
                vs_ = [ob.matrix_world @ v.co for v in ob.data.vertices]
                p_ = Vector((sum(v.x for v in vs_), sum(v.y for v in vs_), sum(v.z for v in vs_))) / len(vs_)
            else:
                p_ = ob.matrix_world.translation
            if CR[0] + 0.1 < p_.x < CR[1] - 0.1 and CR[2] + 0.1 < p_.y < CR[3] - 0.1:
                gone_.append(ob)
    for ob in [o for o in C_PEOPLE.objects if CR[0] < o.matrix_world.translation.x < CR[1]
               and CR[2] < o.matrix_world.translation.y < CR[3]]:
        gone_.append(ob)                                  # the visitor looking up steps out of these sets
    for ob in gone_:
        bpy.data.objects.remove(ob, do_unlink=True)
    print("canopy room cleared:", len(gone_))
    BWc = CR[3] - 0.12                                    # back (north) wall face

    def hang(E, pivot, x, y, rot=0.0, s=1.0, drop=0.0):
        """A canopy copy scaled s about its hanging top (z FRAME_Z), turned rot, lowered by drop; when lowered,
        steel cables run from each wire top up to the lattice."""
        top = FRAME_Z
        xf = (Matrix.Translation((x, y, top - drop)) @ Matrix.Rotation(math.radians(rot), 4, "Z") @ Matrix.Scale(s, 4)
              @ Matrix.Translation((-pivot[0], -pivot[1], -top)))
        out = copy_element(E, xf, felt=felt("canopy", crease=0.55))
        if drop > 0.01:
            for o in out:
                if o.type == "MESH" and o.name.split(".")[0].endswith("_wires"):
                    zt = max(v.co.z for v in o.data.vertices)
                    tops = {}
                    for v in o.data.vertices:
                        if v.co.z > zt - 0.005:
                            tops.setdefault((round(v.co.x, 1), round(v.co.y, 1)), v.co.copy())
                    for p in tops.values():
                        cyl("CanopyCable", "steel", (p.x, p.y, p.z), (p.x, p.y, top), 0.0011, C_EL, 6)
        return out

    if CANOPY_PROG == "listen":
        # LISTENING ROOM (replaces the seminar, 12-07): the same six 90-degree clouds stepping down toward the back
        # wall, now over a record wall, a turntable, floor speakers and easy chairs; the felt reads as the sound ceiling
        E90 = load_element("canopy", lambda n: n.startswith("Range90_"))
        for j, y_ in enumerate((-0.45, 1.1, 2.65)):
            for i, x_ in enumerate((17.2, 19.4)):
                hang(E90, (-2.6, 0), x_, y_, 0, 0.5, 0.15 + 0.25 * j + 0.08 * ((i + j) % 2))
        WAL = "walnut"
        # record credenza along the back wall: cubbies full of sleeves, a turntable on top
        CX0, CX1, CY0, CY1, CHh = 16.75, 19.85, BWc - 0.45, BWc - 0.02, 0.62
        box("Credenza", WAL, (CX0, CY0, 0.08), (CX1, CY1, CHh), C_FURN)
        for x_ in (CX0 + 0.05, CX1 - 0.09):
            box("CredLeg", "ink", (x_, CY0 + 0.05, 0.0), (x_ + 0.04, CY1 - 0.05, 0.08), C_FURN)
        rnd_ = random.Random(21)
        SLEEVE = [material("Sleeve %d" % i, c, 0.6) for i, c in enumerate(
            ("#1E1E1F", "#E8E1D3", "#B5643E", "#3E4E73", "#C9A04A", "#8C9A7A", "#D9CDB8", "#6A2E2A"))]
        for c in range(4):                                     # four open cubbies
            x0_ = CX0 + 0.08 + c * 0.76
            box("Cubby", "ink", (x0_, CY0 - 0.001, 0.12), (x0_ + 0.68, CY0 + 0.002, 0.58), C_FURN)
            x_ = x0_ + 0.03
            while x_ < x0_ + 0.64:
                t_ = rnd_.uniform(0.004, 0.009)
                h_ = rnd_.uniform(0.29, 0.31)
                box("Sleeve", SLEEVE[rnd_.randrange(len(SLEEVE))], (x_, CY0 + 0.02, 0.13), (x_ + t_, CY0 + 0.33, 0.13 + h_), C_FURN)
                x_ += t_ + 0.0015
        TX_ = 18.3
        box("TTBase", WAL, (TX_ - 0.23, CY0 + 0.05, CHh), (TX_ + 0.23, CY0 + 0.4, CHh + 0.07), C_FURN)
        cyl("TTPlatter", "steel", (TX_ - 0.04, CY0 + 0.22, CHh + 0.07), (TX_ - 0.04, CY0 + 0.22, CHh + 0.085), 0.15, C_FURN, 48)
        cyl("TTRecord", SLEEVE[0], (TX_ - 0.04, CY0 + 0.22, CHh + 0.085), (TX_ - 0.04, CY0 + 0.22, CHh + 0.088), 0.148, C_FURN, 48)
        cyl("TTLabel", ART[2], (TX_ - 0.04, CY0 + 0.22, CHh + 0.088), (TX_ - 0.04, CY0 + 0.22, CHh + 0.089), 0.045, C_FURN, 24)
        cyl("TTArm", "steel", (TX_ + 0.17, CY0 + 0.33, CHh + 0.1), (TX_ + 0.06, CY0 + 0.12, CHh + 0.1), 0.004, C_FURN, 8)
        for k in range(3):                                     # a few sleeves leaning on the wall, on show
            x_ = 16.95 + k * 0.33
            box("ShowSleeve", SLEEVE[(2, 3, 4)[k]], (x_, BWc - 0.06, CHh), (x_ + 0.31, BWc - 0.045, CHh + 0.31), C_FURN)
        # floor speakers either side
        for x_ in (16.55, 20.05):
            SY = BWc - 1.0
            box("Speaker", WAL, (x_ - 0.17, SY, 0.0), (x_ + 0.17, SY + 0.36, 1.18), C_FURN)
            for z_, r_ in ((0.36, 0.1), (0.68, 0.1), (0.98, 0.038)):
                cyl("Driver", "ink", (x_, SY - 0.001, z_), (x_, SY - 0.02, z_), r_, C_FURN, 32)
        # a rug, two easy chairs angled to the speakers, a low table, a floor cushion, a lamp, a crate of records
        box("ListenRug", TEXTILE[3], (16.6, 0.2, 0.014), (20.0, 3.1, 0.026), C_FURN)
        put("mid_century_lounge_chair", 17.25, 1.15, 155)
        put("mid_century_lounge_chair", 19.35, 1.15, 205)
        put("modern_coffee_table_01", 18.3, 2.0, 0)
        mug("LMug", 18.15, 1.95, float(os.environ.get("FA_CTABLE_H", "0.4")), TEXTILE[4])
        cyl("Pouf", TEXTILE[0], (18.3, 0.75, 0.0), (18.3, 0.75, 0.4), 0.27, C_FURN, 40)
        floor_lamp(16.2, 0.4)
        box("Crate", "oak", (19.7, 2.75, 0.0), (20.15, 3.1, 0.32), C_FURN)
        for k in range(10):
            box("CrateSleeve", SLEEVE[k % len(SLEEVE)], (19.73 + k * 0.04, 2.78, 0.04), (19.735 + k * 0.04, 3.07, 0.35), C_FURN, -8, (19.73 + k * 0.04, 2.9, 0))
        person("listen", 18.85, 3.35, 85)                     # browsing the records, back to the camera
        sys.path.insert(0, HERE)
        import seated
        seated.seated("claudia", 18.3, 0.72, 180, seat=0.4, lean=-6, head_down=-4, head_turn=-12, arms="lap",
                      coll=C_FURN)                            # on the pouf, facing the speakers
        put("potted_plant_04", 20.45, 0.0, 30, s=2.4)
    elif CANOPY_PROG == "seminar":
        # SEMINAR ROOM: the canopy at 90 degrees (open, shallow, higher) spreads over three rows of chairs facing a
        # screen and a lectern; the felt is the room's sound ceiling
        # six half-size clouds in a 2 x 3 grid, stepping down toward the screen
        E90 = load_element("canopy", lambda n: n.startswith("Range90_"))
        for j, y_ in enumerate((-0.45, 1.1, 2.65)):
            for i, x_ in enumerate((17.2, 19.4)):
                hang(E90, (-2.6, 0), x_, y_, 0, 0.5, 0.15 + 0.25 * j + 0.08 * ((i + j) % 2))
        box("Screen", "white", (17.0, BWc - 0.02, 1.0), (19.6, BWc, 2.45), C_FURN)
        SL = material("Slide line", "#3A3F47", 0.8)
        for k in range(7):                                # the slide: a Yoshimura crease pattern
            x_ = 17.35 + k * 0.32
            box("SlideV", SL, (x_, BWc - 0.023, 1.25), (x_ + 0.008, BWc - 0.021, 2.1), C_FURN)
        for k in range(4):
            z_ = 1.25 + k * 0.28
            box("SlideH", SL, (17.35, BWc - 0.023, z_), (19.27, BWc - 0.021, z_ + 0.008), C_FURN)
        box("SlideTitle", ART[2], (17.35, BWc - 0.023, 2.2), (18.4, BWc - 0.021, 2.32), C_FURN)
        box("Lectern", "oak", (19.85, 3.55, 0.0), (20.35, 3.95, 1.08), C_FURN)
        box("LecternTop", "walnut", (19.82, 3.52, 1.08), (20.38, 3.98, 1.11), C_FURN)
        person("dennis", 19.55, 3.8, -105)
        ROWS, SEATS = (2.35, 1.5, 0.65), (17.05, 17.85, 18.75, 19.55)
        for y_ in ROWS:
            for x_ in SEATS:
                put("dining_chair_02", x_, y_, 180)
        sys.path.insert(0, HERE)
        import seated
        SEAT_H = float(os.environ.get("FA_CHAIR_SEAT", "0.47"))
        for key_, x_, y_, ht_ in (("claudia", SEATS[1], ROWS[0], -8), ("eric", SEATS[3], ROWS[1], 12),
                                  ("carla", SEATS[0], ROWS[2], 5)):
            seated.seated(key_, x_, y_ + 0.04, 180, seat=SEAT_H, lean=-4, head_down=-6, head_turn=ht_, arms="lap", coll=C_FURN)
        put("potted_plant_04", 16.1, 4.1, 120, s=2.6)
    else:
        # TEA ROOM: the canopy at 120 degrees (deep) hangs low over a raised platform with cushions and a low tea
        # table; evening, the hall dimmed, warm uplights make the felt glow from inside
        for ob in C_LIGHT.objects:
            if ob.type == "LIGHT":
                ob.data.energy *= TEA_DIM
        # one large canopy turned across the room and hung low: its belly (~2 m) closes over the platform
        TEA_MODE = os.environ.get("FA_TEA_MODE", "c")     # c chosen on 12-07
        if TEA_MODE == "a":            # one canopy, usual orientation, a little smaller and lower: a soft low ceiling
            hang(E_CANOPY, (0, 0), CAN[0], 1.5, 0, 0.85, 0.45)
        elif TEA_MODE == "b":          # two smaller sails one behind the other, the back one higher
            hang(E_CANOPY, (0, 0), CAN[0], 0.85, 0, 0.65, 0.6)
            hang(E_CANOPY, (0, 0), CAN[0], 2.25, 0, 0.65, 0.3)
        elif TEA_MODE == "c":          # turned across like the cocoon, but smaller and higher (belly ~2.9 m)
            hang(E_CANOPY, (0, 0), CAN[0], 1.5, 90, 0.85, 0.35)
        else:                          # the cocoon test (12-07): large, turned across, hung low
            hang(E_CANOPY, (0, 0), CAN[0], 1.5, 90, 1.15, float(os.environ.get("FA_TEA_DROP", "0.78")))
        PX0, PX1, PY0, PY1, PH = 16.9, 19.7, 0.3, 2.5, 0.36
        soft_box("TeaPlatform", "oak", (PX0, PY0, 0.0), (PX1, PY1, PH), 0, (0, 0, 0), 0.01, 2)
        MAT_ = material("Tatami", "#CDBE8E", 0.9, noise=0.25, noise_scale=120)
        for k in range(2):
            box("Tatami", MAT_, (PX0 + 0.08 + k * 1.33, PY0 + 0.08, PH), (PX0 + 1.38 + k * 1.33, PY1 - 0.08, PH + 0.012), C_FURN)
        TZ = PH + 0.012
        box("TeaTableTop", "walnut", (17.85, 1.12, TZ + 0.26), (18.75, 1.68, TZ + 0.3), C_FURN)
        for dx in (-1, 1):
            for dy in (-1, 1):
                box("TeaTableLeg", "walnut", (18.3 + dx * 0.38 - 0.025, 1.4 + dy * 0.22 - 0.025, TZ),
                    (18.3 + dx * 0.38 + 0.025, 1.4 + dy * 0.22 + 0.025, TZ + 0.26), C_FURN)
        for k, (x_, y_) in enumerate(((17.55, 1.4), (19.05, 1.4), (18.0, 0.75), (18.6, 2.05))):
            soft_box("TeaCushion", TEXTILE[(0, 3, 2, 4)[k]], (x_ - 0.25, y_ - 0.25, TZ), (x_ + 0.25, y_ + 0.25, TZ + 0.09), 0, (0, 0, 0), 0.03, 4)
        TT = TZ + 0.3
        cyl("Teapot", "ink", (18.3, 1.4, TT), (18.3, 1.4, TT + 0.11), 0.07, C_FURN, 32, r2=0.05)
        cyl("TeapotLid", "ink", (18.3, 1.4, TT + 0.11), (18.3, 1.4, TT + 0.13), 0.035, C_FURN, 24, r2=0.012)
        cyl("TeapotSpout", "ink", (18.36, 1.4, TT + 0.05), (18.44, 1.4, TT + 0.1), 0.012, C_FURN, 12, r2=0.008)
        for x_, y_ in ((17.98, 1.4), (18.62, 1.4), (18.3, 1.2), (18.3, 1.6)):
            cyl("TeaCup", "ceramic", (x_, y_, TT), (x_, y_, TT + 0.05), 0.028, C_FURN, 24, r2=0.036)
        box("TeaTray", "oak", (18.05, 1.28, TT), (18.55, 1.52, TT + 0.008), C_FURN)
        put("ceramic_vase_03", 19.45, 2.3, 0, z=TZ, s=1.1)
        # a paper floor lantern on the platform and two more on the floor
        PAPER_L = material("Paper lantern", "#FFDDB0", 0.9, emit=2.5)
        for k, (x_, y_, z_) in enumerate(((17.1, 2.3, TZ), (16.3, 3.9, 0.0), (20.3, 3.9, 0.0))):
            lob_ = cyl("Lantern", PAPER_L, (x_, y_, z_), (x_, y_, z_ + 0.55), 0.13, C_FURN, 32)
            lob_.visible_shadow = False                   # the bulb inside lights the room through the paper
            li_ = bpy.data.lights.new("LanternBulb", "POINT")
            li_.energy, li_.shadow_soft_size, li_.color = 22, 0.08, lin("#FFC47E")
            ob_ = bpy.data.objects.new("LanternBulb", li_)
            C_LIGHT.objects.link(ob_)
            ob_.location = (x_, y_, z_ + 0.3)
        # uplights at the platform edges, aimed at the felt's underside
        for x_, y_ in ((16.75, 0.6), (19.85, 0.6), (16.75, 2.2), (19.85, 2.2)):
            spot("TeaUp", (x_, y_, 0.05), (18.3 + (x_ - 18.3) * 0.3, 1.5, 2.4), float(os.environ.get("FA_TEA_UP", "300")),
                 angle=70, color="#FFB574")
        # a hidden warm panel above the platform facing up: the felt's underside glows like a lamp shade
        area("TeaGlow", (18.3, 1.5, 1.6), 2.4, float(os.environ.get("FA_TEA_GLOW", "220")), sy=1.8, color="#FFB574",
             rot=(math.pi, 0, 0))
        put("potted_plant_04", 16.1, 4.1, 120, s=2.6)

# ---------- 12-07 partition programs (FA_PARTITION): the reading-room shell, a new program built on the Yoshimura partition
PART_PROG = os.environ.get("FA_PARTITION", "")
if PART_PROG:
    RX0, RX1, RY0, RY1 = 8.45, 15.35, 1.75, 6.65
    keep_ = ("RoomSky_", "RoomFront_", "Track_")
    bpy.context.view_layer.update()                     # asset instances (footstools, clock) need their world matrix
    gone_ = []
    for c_ in (C_FURN, C_EL, C_LIGHT):
        for ob in list(c_.objects):
            if ob.name.startswith(keep_):
                continue
            if ob.type == "MESH" and len(ob.data.vertices):
                vs_ = [ob.matrix_world @ v.co for v in ob.data.vertices]
                p_ = Vector((sum(v.x for v in vs_), sum(v.y for v in vs_), sum(v.z for v in vs_))) / len(vs_)
            else:
                p_ = ob.matrix_world.translation
            if RX0 < p_.x < RX1 and RY0 < p_.y < RY1 and p_.z < 4.3:
                gone_.append(ob)
    for ob in [o for o in C_PEOPLE.objects if RX0 < o.matrix_world.translation.x < RX1
               and RY0 - 1.5 < o.matrix_world.translation.y < RY1]:
        gone_.append(ob)
    for ob in gone_:
        bpy.data.objects.remove(ob, do_unlink=True)
    print("reading room cleared:", len(gone_))
    BWr = YB - 0.12                                      # back wall face (y)
    WL, WR = 8.47, 15.33                                 # side wall faces (x)
    RC = (RX0 + RX1) / 2

    def pfelt(key, hexs):
        FELT[key] = hexs
        return felt(key)

    def part_side(name, wall_x, yc, side, n, arch, fm, m=None):
        """A partition against a side wall (side -1 west, +1 east), crown on the wall at y = yc, hollow to the room."""
        r_ = part_rise(n, arch)
        if side < 0:
            return yoshimura_partition(name, wall_x + r_ / 2, yc + r_ / 2, arch, fm, 90, n, m)
        return yoshimura_partition(name, wall_x - r_ / 2, yc + r_ / 2, arch, fm, -90, n, m)

    def fdir(face):                                      # put() facing angle -> unit vector the front looks along
        return Vector((math.sin(math.radians(face)), -math.cos(math.radians(face))))

    def laptop(name, x, y, z, face, scr):
        acc_ = Acc()
        acc_.box("ink", (-0.16, -0.11, 0.0), (0.16, 0.11, 0.012))
        hz, hy, L_ = 0.012, 0.11, 0.22
        tz, ty = hz + L_ * math.cos(math.radians(15)), hy + L_ * math.sin(math.radians(15))
        acc_.box("steel", (-0.16, hy - 0.004, hz), (0.16, hy + 0.004, hz + 0.004))
        acc_.quad("ink", [(-0.16, hy + 0.006, hz), (0.16, hy + 0.006, hz), (0.16, ty + 0.006, tz), (-0.16, ty + 0.006, tz)][::-1])
        acc_.quad(scr, [(-0.15, hy, hz + 0.01), (0.15, hy, hz + 0.01), (0.15, ty - 0.002, tz - 0.01), (-0.15, ty - 0.002, tz - 0.01)])
        acc_.build(name, Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(face - 180), 4, "Z"), C_FURN)

    if PART_PROG == "booth":
        # FOCUS BOOTHS: one deep half-round pod on the back wall (4 modules at 180 deg) and a booth on each side wall
        # (3 modules at 135 deg); a desk, chair and task lamp in each, people at work inside
        PFB = pfelt("part_booth", "#6E7B6A")
        M["screen"] = material("Laptop screen", "#BFD3E6", 0.3, emit=1.2)
        pod_r = part_rise(4, 180)
        yoshimura_partition("BoothPod", RC, BWr - 0.06, 180, PFB, 0, 4)
        part_side("BoothW", WL + 0.05, 4.45, -1, 3, 135, PFB)
        part_side("BoothE", WR - 0.05, 4.45, 1, 3, 135, PFB)
        sys.path.insert(0, HERE)
        import seated
        rnd = random.Random(31)
        DESKS = [(Vector((RC, BWr - 0.06 - 0.62)), 180, "claudia"),
                 (Vector((WL + 0.05 + 0.42, 4.45)), -90, None),
                 (Vector((WR - 0.05 - 0.42, 4.45)), 90, "eric")]
        for k, (D, face, who) in enumerate(DESKS):
            f_ = fdir(face)
            r_ = Vector((f_.y, -f_.x))
            H_ = 0.74
            table("BoothDesk%d" % k, D.x, D.y, 1.1 if face == 180 else 0.6, 0.6 if face == 180 else 1.1, H_, "oak", "steel")
            ch = D - f_ * (0.67 if who else 0.85)
            put("dining_chair_02", ch.x, ch.y, face + (0 if who else 18))
            lp = D - f_ * 0.05 - r_ * 0.08
            laptop("Laptop%d" % k, lp.x, lp.y, H_, face, "screen")
            lb = D + r_ * 0.42 + f_ * 0.18                   # task lamp at the desk's back corner, head over the desk
            aim = (D - lb).normalized()
            put("desk_lamp_arm_01", lb.x, lb.y, math.degrees(math.atan2(-aim.y, -aim.x)), z=H_)
            head = Vector((lb.x + aim.x * 0.17, lb.y + aim.y * 0.17, H_ + 0.6))
            li = bpy.data.lights.new("BoothLamp%d" % k, "SPOT")
            li.energy, li.spot_size, li.spot_blend, li.shadow_soft_size = 70, math.radians(75), 0.5, 0.03
            li.color = lin("#FFD6A0")
            lo_ = bpy.data.objects.new("BoothLamp%d" % k, li)
            C_LIGHT.objects.link(lo_)
            lo_.location = head
            lo_.rotation_euler = (Vector((D.x, D.y, H_)) - head).normalized().to_track_quat("-Z", "Y").to_euler()
            mp = D - r_ * 0.38 + f_ * 0.05
            mug("BoothMug%d" % k, mp.x, mp.y, H_, TEXTILE[(0, 2, 4)[k]])
            nb = D + r_ * 0.25 - f_ * 0.12
            box("Notebook%d" % k, BOOKS[(1, 3, 0)[k]], (nb.x - 0.1, nb.y - 0.08, H_), (nb.x + 0.1, nb.y + 0.08, H_ + 0.012), C_FURN,
                face - 180 + rnd.uniform(-12, 12), (nb.x, nb.y, 0))
            if who:
                pp = D - f_ * 0.63
                seated.seated(who, pp.x, pp.y, face, seat=0.47, lean=12, head_down=14, coll=C_FURN)
        pendant_lamp("PodPend", RC, BWr - 0.06 - pod_r * 0.55, 1.65, 0.2, 0.22, DOME, 40)
        # a bag by the empty desk, a plant at the front corner
        soft_box("Bag", TEXTILE[3], (9.55, 3.55, 0.0), (9.9, 3.75, 0.32), 20, (9.72, 3.65, 0), 0.04, 4)
        put("potted_plant_04", 15.0, 2.2, 30, s=2.0)
        put("potted_plant_04", 8.95, 2.2, -20, s=1.6)

    elif PART_PROG == "studio":
        # PHOTO STUDIO: one long partition of six modules curved at 120 deg into a terracotta cyclorama wrapping
        # the set, seven rows tall; a white set with the lounge chair being shot, two octaboxes, a camera on a
        # tripod and a tethering cart
        PFS = pfelt("part_studio", "#B05A3C")
        yoshimura_partition("Backdrop", RC, BWr - 0.08, 120, PFS, 0, 6, 7)
        for ob in C_LIGHT.objects:                        # the room darker: the octaboxes carry the set
            if ob.type == "LIGHT" and ob.name.startswith(("RoomSky_reading", "RoomFront_reading")):
                ob.data.energy *= 0.45
        SET = Vector((RC, 5.25))
        soft_box("SetFloor", "white", (SET.x - 1.2, SET.y - 0.85, 0.0), (SET.x + 1.2, SET.y + 0.75, 0.1), 0, (0, 0, 0), 0.02, 3)
        put("mid_century_lounge_chair", SET.x - 0.2, SET.y, -18, z=0.1)
        put("side_table_01", SET.x + 0.75, SET.y + 0.15, 0, z=0.1)
        put("ceramic_vase_03", SET.x + 0.75, SET.y + 0.15, 0, z=0.1 + 0.55, s=1.1)
        SOFT = material("Softbox front", "#FFFFFF", 0.5, emit=4.0)
        for k, (sx, sy, tz) in enumerate(((9.75, 3.95, 1.85), (14.05, 4.15, 1.7))):
            d_ = (Vector((SET.x, SET.y + 0.1, 0.6)) - Vector((sx, sy, tz))).normalized()
            ang = math.degrees(math.atan2(d_.y, d_.x)) + 90
            back = Vector((sx, sy)) - d_.xy.normalized() * 0.22
            for j in range(3):                             # light stand: three legs, a pole up behind the box
                a_ = math.radians(30 + j * 120)
                cyl("StandLeg", "ink", (back.x + 0.38 * math.cos(a_), back.y + 0.38 * math.sin(a_), 0.0), (back.x, back.y, 0.55), 0.01, C_FURN, 8)
            cyl("StandPole", "ink", (back.x, back.y, 0.5), (back.x, back.y, tz), 0.016, C_FURN, 12)
            F_ = Vector((sx, sy, tz))                      # an octabox: an eight-sided cone, white diffuser to the set
            cyl("OctaBody", "ink", F_ - d_ * 0.42, F_, 0.08, C_FURN, 8, r2=0.55, smooth=False)
            sb = cyl("OctaFront", SOFT, F_, F_ + d_ * 0.006, 0.54, C_FURN, 8, r2=0.54, smooth=False)
            sb.visible_shadow = False
            area("SoftLight%d" % k, tuple(F_ + d_ * 0.05), 0.9, 140 if k == 0 else 80, color="#FFF6EC",
                 rot=d_.to_track_quat("-Z", "Y").to_euler())
        # camera on a tripod in front of the set, a little off-axis, and the tethering cart beside it
        CAM_ = Vector((12.75, 2.75, 1.32))
        for j in range(3):
            a_ = math.radians(-90 + j * 120)
            cyl("TripodLeg", "ink", (CAM_.x + 0.42 * math.cos(a_), CAM_.y + 0.42 * math.sin(a_), 0.0), (CAM_.x, CAM_.y, CAM_.z - 0.12), 0.011, C_FURN, 8)
        cyl("TripodCol", "ink", (CAM_.x, CAM_.y, CAM_.z - 0.35), (CAM_.x, CAM_.y, CAM_.z - 0.06), 0.014, C_FURN, 12)
        dc_ = (Vector((SET.x, SET.y, 0.7)) - CAM_).normalized()
        angc = math.degrees(math.atan2(dc_.y, dc_.x)) + 90
        box("CamBody", "ink", (CAM_.x - 0.075, CAM_.y - 0.04, CAM_.z - 0.06), (CAM_.x + 0.075, CAM_.y + 0.04, CAM_.z + 0.05), C_FURN, angc, (CAM_.x, CAM_.y, 0))
        cyl("CamLens", "ink", CAM_ + dc_ * 0.04, CAM_ + dc_ * 0.17, 0.04, C_FURN, 24)
        cyl("CamGlass", "steel", CAM_ + dc_ * 0.17, CAM_ + dc_ * 0.175, 0.034, C_FURN, 24)
        table("TetherCart", 14.35, 2.95, 0.6, 0.45, 0.9, "white_lacq", "steel")
        M["screen"] = material("Laptop screen", "#D8C2B0", 0.3, emit=1.0)
        laptop("TetherLaptop", 14.35, 2.95, 0.9, 180 - 25, "screen")
        cyl("CableRun", "ink", (14.1, 2.9, 0.9), (12.85, 2.78, 1.25), 0.004, C_FURN, 6)
        # a V-flat bounce leaning on the east wall, a case on the floor
        box("VFlat", "white", (WR - 0.08, 3.0, 0.0), (WR - 0.05, 4.2, 2.2), C_FURN, -8, (WR, 3.6, 0))
        box("VFlatB", "ink", (WR - 0.05, 3.0, 0.0), (WR - 0.02, 4.2, 2.2), C_FURN, -8, (WR, 3.6, 0))
        soft_box("GearCase", "ink", (9.0, 2.25, 0.0), (9.65, 2.65, 0.32), 10, (9.3, 2.45, 0), 0.02, 3)
        person("mei", 13.35, 2.35, 110)

    elif PART_PROG == "social":
        # SOCIAL LOUNGE (12-07): one long, low partition (7 modules, 3 rows, ~1.05 m) at 110 deg wraps a curved
        # sofa run along the back wall; a long low table, poufs on the open side, people talking
        PFL = pfelt("part_social", "#C49A45")             # ochre (12-07): the brick clashed with the studio's terracotta
        NS, AS, MS = 7, 110, 4
        Rw = YP["a"] / (2 * math.sin(math.radians(AS) / NS / 2))
        crown = BWr - 0.06
        yoshimura_partition("SocialWrap", RC, crown, AS, PFL, 0, NS, MS)
        CY = crown - Rw                                     # arc centre
        RS = Rw - 0.75                                     # sofa seat centre radius
        SEAT = 0.42
        # one warm, muted palette around the ochre felt (12-07: the first pass was too colourful)
        TONE = [material("Soc %d" % i, c, 0.92, noise=0.12, noise_scale=220) for i, c in enumerate(
            ("#E6DCCB", "#CDB792", "#A9824F", "#6E5641"))]          # oat, sand, camel, cocoa
        for k, ph in enumerate(range(-45, 46, 15)):
            p_ = (RC + RS * math.sin(math.radians(ph)), CY + RS * math.cos(math.radians(ph)))
            pv = (p_[0], p_[1], 0)
            w_ = 0.4
            soft_box("SofaBase", "ink", (p_[0] - w_, p_[1] - 0.38, 0.0), (p_[0] + w_, p_[1] + 0.4, 0.1), -ph, pv, 0.01, 2)
            soft_box("SofaSeat", TEXTILE[3], (p_[0] - w_ + 0.005, p_[1] - 0.4, 0.1), (p_[0] + w_ - 0.005, p_[1] + 0.22, SEAT), -ph, pv, 0.05, 5)
            soft_box("SofaBack", TEXTILE[3], (p_[0] - w_ + 0.005, p_[1] + 0.2, 0.1), (p_[0] + w_ - 0.005, p_[1] + 0.42, 0.72), -ph, pv, 0.06, 5)
            if k in (0, 2, 5):                              # a few loose cushions
                soft_box("SofaCushion", TONE[(2, 1, 3)[(0, 2, 5).index(k)]], (p_[0] - 0.2, p_[1] + 0.06, SEAT), (p_[0] + 0.2, p_[1] + 0.2, SEAT + 0.38),
                         -ph + 8, pv, 0.05, 4)
        # a long low table in front of the sofa and poufs on the open side
        TXs, TYs, TH = RC, CY + RS - 1.35, 0.36
        soft_box("LongTable", "walnut", (TXs - 0.95, TYs - 0.32, TH - 0.04), (TXs + 0.95, TYs + 0.32, TH), 0, (0, 0, 0), 0.02, 3)
        for dx in (-0.75, 0.75):
            box("LongTableLeg", "walnut", (TXs + dx - 0.04, TYs - 0.25, 0.0), (TXs + dx + 0.04, TYs + 0.25, TH - 0.04), C_FURN)
        mug("SocMug1", TXs - 0.55, TYs + 0.1, TH, TONE[0])
        mug("SocMug2", TXs + 0.35, TYs - 0.12, TH, TONE[0])
        mug("SocMug3", TXs + 0.65, TYs + 0.15, TH, TONE[3])
        put("ceramic_vase_03", TXs - 0.15, TYs + 0.05, 0, z=TH, s=0.9)
        small_books("SocBooks", TXs + 0.1, TYs + 0.12, TH, 15, n=3, seed=51)
        box("SocTray", "oak", (TXs - 0.75, TYs - 0.18, TH), (TXs - 0.3, TYs + 0.18, TH + 0.01), C_FURN)
        POUFS = [(TXs - 0.95, TYs - 0.95, 3), (TXs + 0.45, TYs - 1.0, 2), (TXs + 1.55, TYs - 0.6, 1)]
        for k, (x_, y_, c_) in enumerate(POUFS):
            cyl("SocPouf", TONE[c_], (x_, y_, 0.0), (x_, y_, 0.42), 0.27, C_FURN, 40)
        cyl("SocRug", material("Social rug", "#D9CDB6", 0.95, noise=0.2, noise_scale=200), (RC, TYs + 0.2, 0.0), (RC, TYs + 0.2, 0.016), 2.6, C_FURN, 72)
        # side tables and lamps at the two sofa ends, prints on the wall above the low partition
        for sg in (-1, 1):
            ph = math.radians(sg * 58)
            x_, y_ = RC + (RS - 0.1) * math.sin(ph), CY + (RS - 0.1) * math.cos(ph)
            put("side_table_01", x_, y_, 0)
            put("ceramic_vase_03", x_, y_, 0, z=0.55, s=0.8) if sg < 0 else mug("SocMug4", x_, y_, 0.55, TONE[0])
            floor_lamp(x_ + sg * 0.45, y_ + 0.35, 1.6)
        for k, x_ in enumerate((RC - 1.5, RC, RC + 1.5)):
            art("SocArt%d" % k, x_, BWr, 1.75 + (0.08 if k == 1 else 0.0), (0.7, 0.95, 0.7)[k], (0.5, 0.7, 0.5)[k], -1, [(ART[3], TONE[1], ART[3])[k]])
        for x_ in (RC - 0.6, RC + 0.6):
            pendant_lamp("SocPend", x_, TYs, 1.75, 0.2, 0.22, DOME, 40)
        put("potted_plant_04", WL + 0.45, 2.3, -20, s=2.2)
        put("potted_plant_04", WR - 0.45, 2.3, 30, s=1.8)
        # people talking: two on the sofa, one on a pouf turned to them
        sys.path.insert(0, HERE)
        import seated
        for key_, ph, lean_, ht_ in (("claudia", -12, -4, 25), ("eric", 30, -2, -30)):
            r_ = RS - 0.02
            seated.seated(key_, RC + r_ * math.sin(math.radians(ph)), CY + r_ * math.cos(math.radians(ph)), -ph, seat=SEAT,
                          lean=lean_, head_down=0, head_turn=ht_, arms="lap", coll=C_FURN)
        x_, y_, _ = POUFS[1]
        seated.seated("carla", x_, y_, 165, seat=0.42, lean=6, head_down=4, head_turn=-10, arms="lap", coll=C_FURN)

    else:
        # KIDS' READING CORNER: three low partitions in bright felt, each its own size and arch, stepping in a wave
        # along the back wall; floor cushions, bean bags, a low face-out book ledge and picture books, no people
        KC = [("part_kid_a", "#E3A93A", 2, 80, 4), ("part_kid_b", "#3E8C88", 3, 105, 5), ("part_kid_c", "#E07A5F", 2, 60, 3)]
        spans = [2 * YP["a"] / (2 * math.sin(math.radians(a_) / n_ / 2)) * math.sin(math.radians(a_) / 2) for _, _, n_, a_, _ in KC]
        gap = (WR - WL - sum(spans)) / 4
        x_ = WL + gap
        HOLLOW = []
        for k, (key, hx, n_, a_, m_) in enumerate(KC):
            cx_ = x_ + spans[k] / 2
            r_ = yoshimura_partition("KidPart%d" % k, cx_, BWr - 0.06, a_, pfelt(key, hx), 0, n_, m_)
            HOLLOW.append((cx_, BWr - 0.06 - r_))
            x_ += spans[k] + gap
        KID = [material("Kid %d" % i, c, 0.8) for i, c in enumerate(
            ("#F2C14E", "#4AA3A0", "#F08A6C", "#7FB069", "#5B7DB1", "#F4EBDD", "#D8667F"))]
        cyl("KidRug", material("Kid rug", "#E9DFC9", 0.95, noise=0.2, noise_scale=200), (RC, 4.35, 0.0), (RC, 4.35, 0.018), 1.75, C_FURN, 64)
        cyl("KidRugRing", material("Kid rug ring", "#8CC0B5", 0.95), (RC, 4.35, 0.0), (RC, 4.35, 0.0175), 1.85, C_FURN, 64)
        # a low face-out book ledge in the middle hollow, picture books on show
        cxm, yhm = HOLLOW[1]
        LW, LY = 1.5, BWr - 0.06 - 0.5
        box("Ledge", "white_lacq", (cxm - LW / 2, LY - 0.14, 0.0), (cxm + LW / 2, LY + 0.14, 0.52), C_FURN)
        rnd = random.Random(41)
        for row, z_ in enumerate((0.16, 0.52)):
            box("LedgeLip", "white_lacq", (cxm - LW / 2, LY - 0.2, z_ - 0.02 if row == 0 else z_), (cxm + LW / 2, LY - 0.14, z_ + 0.06 if row == 0 else z_ + 0.08), C_FURN)
            xb = cxm - LW / 2 + 0.06
            while xb < cxm + LW / 2 - 0.26:
                w_ = rnd.uniform(0.2, 0.27)
                h_ = rnd.uniform(0.22, 0.3)
                box("PicBook", KID[rnd.randrange(len(KID))], (xb, LY - 0.18, z_), (xb + w_, LY - 0.165, z_ + h_), C_FURN)
                xb += w_ + 0.05
        # floor cushions and bean bags in the side hollows and on the rug
        for k, (x0_, y0_, c_) in enumerate(((HOLLOW[0][0] - 0.35, 5.55, 0), (HOLLOW[0][0] + 0.35, 5.35, 4),
                                            (HOLLOW[2][0] - 0.3, 5.6, 2), (RC - 0.9, 3.7, 3), (RC + 0.2, 3.35, 6))):
            soft_box("FloorCushion", KID[c_], (x0_ - 0.33, y0_ - 0.33, 0.018), (x0_ + 0.33, y0_ + 0.33, 0.2), rnd.uniform(-20, 20),
                     (x0_, y0_, 0), 0.07, 5)
        for k, (x0_, y0_, r0, c_) in enumerate(((HOLLOW[2][0] + 0.25, 5.25, 0.42, 1), (RC + 1.3, 4.0, 0.38, 0))):
            bm_ = bmesh.new()
            bmesh.ops.create_uvsphere(bm_, u_segments=40, v_segments=20, radius=r0)
            me_ = bpy.data.meshes.new("BeanBag")
            bm_.to_mesh(me_)
            bm_.free()
            me_.transform(Matrix.Translation((x0_, y0_, r0 * 0.55)) @ Matrix.Scale(0.62, 4, (0, 0, 1)))
            for poly in me_.polygons:
                poly.use_smooth = True
            me_.materials.append(KID[c_])
            C_FURN.objects.link(bpy.data.objects.new("BeanBag", me_))
        # open picture books on the rug and cushions
        for k, (x0_, y0_, z0_, rr) in enumerate(((RC - 0.25, 4.3, 0.018, 20), (RC - 0.9, 3.7, 0.2, -15), (HOLLOW[0][0] + 0.35, 5.35, 0.2, 35))):
            for sg in (-1, 1):
                box("OpenBook", KID[5], (x0_ + (0.0 if sg > 0 else -0.19), y0_ - 0.13, z0_), (x0_ + (0.19 if sg > 0 else 0.0), y0_ + 0.13, z0_ + 0.012), C_FURN, rr, (x0_, y0_, 0))
            box("OpenBookCov", KID[k], (x0_ - 0.2, y0_ - 0.135, z0_ - 0.004), (x0_ + 0.2, y0_ + 0.135, z0_), C_FURN, rr, (x0_, y0_, 0))
        # a small round table with two little stools, crayons and paper
        TXk, TYk = 13.45, 3.25
        cyl("KidTable", "white_lacq", (TXk, TYk, 0.44), (TXk, TYk, 0.47), 0.42, C_FURN, 48)
        cyl("KidTableLeg", "oak", (TXk, TYk, 0.0), (TXk, TYk, 0.44), 0.05, C_FURN, 16)
        cyl("KidTableFoot", "oak", (TXk, TYk, 0.0), (TXk, TYk, 0.02), 0.25, C_FURN, 32)
        for k, (dx, dy) in enumerate(((-0.55, -0.25), (0.5, 0.3))):
            cyl("KidStool", KID[(0, 1)[k]], (TXk + dx, TYk + dy, 0.0), (TXk + dx, TYk + dy, 0.3), 0.15, C_FURN, 32)
        box("KidPaper", KID[5], (TXk - 0.2, TYk - 0.15, 0.47), (TXk + 0.1, TYk + 0.06, 0.472), C_FURN, 12, (TXk, TYk, 0))
        for j in range(5):
            cyl("Crayon", KID[j], (TXk + 0.12 + j * 0.025, TYk + 0.1, 0.475), (TXk + 0.2 + j * 0.025, TYk + 0.02, 0.475), 0.006, C_FURN, 6)
        # toy blocks and a basket of books by the west hollow
        for k in range(6):
            bx, by = 10.6 + (k % 3) * 0.13, 3.1 + (k // 3) * 0.14
            box("Block", KID[k], (bx, by, 0.0), (bx + 0.1, by + 0.1, 0.1 + 0.1 * (k == 1)), C_FURN, rnd.uniform(-20, 20), (bx + 0.05, by + 0.05, 0))
        basket("BookBasket", 9.05, 3.9, 0.24, 0.3, [KID[0], KID[4]])
        put("potted_plant_04", 15.0, 2.25, 30, s=1.8)

# ---------- 12-07 shop programs (FA_SHOP): the shop shell, a new program built on the kirigami fold shelf
SHOP_PROG = os.environ.get("FA_SHOP", "")
SHELF_UNITS = []
if SHOP_PROG:
    import kirigami_shelf as KS
    SX0, SX1, SY0, SY1 = SHOP[0] + 0.05, SHOP[1] - 0.05, -(YB - 0.15), -2.25
    keep_ = ("RoomSky_", "RoomFront_", "Track_")
    bpy.context.view_layer.update()
    gone_ = []
    for c_ in (C_FURN, C_EL, C_LIGHT):
        for ob in list(c_.objects):
            if ob.name.startswith(keep_):
                continue
            if ob.type == "MESH" and len(ob.data.vertices):
                vs_ = [ob.matrix_world @ v.co for v in ob.data.vertices]
                p_ = Vector((sum(v.x for v in vs_), sum(v.y for v in vs_), sum(v.z for v in vs_))) / len(vs_)
            else:
                p_ = ob.matrix_world.translation
            if SX0 < p_.x < SX1 and SY0 < p_.y < SY1 and p_.z < 4.3:
                gone_.append(ob)
    for ob in [o for o in C_PEOPLE.objects if SX0 < o.matrix_world.translation.x < SX1
               and SY0 < o.matrix_world.translation.y < SY1 + 0.5]:
        gone_.append(ob)
    for ob in gone_:
        bpy.data.objects.remove(ob, do_unlink=True)
    print("shop cleared:", len(gone_))
    BWs = -(YB - 0.12)                                    # back wall face (y)
    WE, WW = SHOP[1] - 0.06, SHOP[0] + 0.06               # east (image left) and west (image right) wall faces
    SCx = (SHOP[0] + SHOP[1]) / 2
    for k_, nm_ in (("k_pp", "Polypropylene"), ("k_hinge", "Hinge groove"), ("k_ply", "Birch plywood"), ("k_alu", "Aluminium")):
        M[k_] = bpy.data.materials.get(nm_) or M["white"]
    KP, KT, KPLY = KS.P, KS.T, KS.PLY_T
    KD = KP["d"]

    def kshelf(name, fold, xf, boards=True, top_board=True):
        """The kirigami shelf at fold % (port of shelf.py), core frame (x across, y depth, open to -y, z up) through
        xf. Returns its cells (xa, xb, floor, ceil), trays (xa, xb, floor), top, width and height in the core frame."""
        phi = math.radians(KP["phi_max_deg"]) * fold / 100.0
        rows0, h_, width = core.honeycomb_profile(KP, phi)
        rows = []
        for i, pts in enumerate(rows0):
            lo, hi = min(z for _, z in pts), max(z for _, z in pts)
            rows.append([(x, z + (KT / 2 if abs(z - lo) < 1e-9 else -KT / 2) if hi - lo > 1e-9 else z + (KT / 2 if i % 2 == 0 else -KT / 2))
                         for x, z in pts])
        y0, y1 = -KD / 2, KD / 2
        z0 = KPLY if boards else 0.0
        acc_ = Acc()
        for i, pts in enumerate(rows):
            for s in range(len(pts) - 1):
                (xa, za), (xb, zb) = pts[s], pts[s + 1]
                acc_.quad("k_pp", [(xa, y0, z0 + za), (xb, y0, z0 + zb), (xb, y1, z0 + zb), (xa, y1, z0 + za)])
            for s in range(1, len(pts) - 1):
                x, z = pts[s]
                acc_.rod("k_hinge", Vector((x, y0 + 0.004, z0 + z)), Vector((x, y1 - 0.004, z0 + z)), KT * 0.62, 6)
            if i + 1 < KP["N"]:
                yj = y1 if i % 2 == 0 else y0
                nxt = rows[i + 1]
                for k in range(KP["F"]):
                    if (k % 2 == 1) != (i % 2 == 0):
                        continue
                    xa, za = pts[2 * k + 1]
                    xb = pts[2 * k + 2][0]
                    acc_.rod("k_pp", Vector((xa, yj, z0 + (za + nxt[2 * k + 1][1]) / 2)), Vector((xb, yj, z0 + (za + nxt[2 * k + 1][1]) / 2)), KT, 12)
        top = z0 + max(z for _, z in rows[-1]) + KT / 2
        if boards:
            acc_.box("k_ply", (-width / 2, y0, 0.0), (width / 2, y1, KPLY))
            if top_board:
                acc_.box("k_ply", (-width / 2, y0, top), (width / 2, y1, top + KPLY))
        acc_.build(name, xf, C_EL, {"k_pp": KT})
        SHELF_UNITS.append({"name": name, "fold": fold, "M": xf.copy(), "boards": int(boards), "top": int(boards and top_board)})
        cells = []
        for i in range(KP["N"] - 1):
            for k in range(KP["F"]):
                if (k % 2 == 0) != (i % 2 == 0):
                    continue
                xa, xb = rows[i][2 * k + 1][0], rows[i][2 * k + 2][0]
                cells.append((xa + KT, xb - KT, z0 + rows[i][2 * k + 1][1] + KT / 2, z0 + rows[i + 1][2 * k + 1][1] - KT / 2))
        trays = []
        for k in range(KP["F"]):
            if (k % 2 == 1) != ((KP["N"] - 1) % 2 == 1):
                continue
            xa, xb = rows[-1][2 * k + 1][0], rows[-1][2 * k + 2][0]
            trays.append((xa + KT, xb - KT, z0 + rows[-1][2 * k + 1][1] + KT / 2))
        T_ = top + (KPLY if boards and top_board else 0.0)
        print("kshelf %s: fold %.0f%%, phi %.1f, width %.3f, top %.3f" % (name, fold, math.degrees(phi), width, T_))
        return {"cells": cells, "trays": trays, "top": T_, "width": width, "xf": xf}

    def wl(xf, x, y, z):                                  # core-frame point -> world
        return xf @ Vector((x, y, z))

    def wbox(name, mat, xf, lo, hi):                      # an axis-aligned core-frame box (xf turns about z only)
        cs = [wl(xf, a, b, c) for a in (lo[0], hi[0]) for b in (lo[1], hi[1]) for c in (lo[2], hi[2])]
        return box(name, mat, (min(v.x for v in cs), min(v.y for v in cs), min(v.z for v in cs)),
                   (max(v.x for v in cs), max(v.y for v in cs), max(v.z for v in cs)), C_FURN)

    def on_wall(cx, base, wall="back", along=None):
        """xf for a shelf with its back against a wall: 'back' (cells open to +y), 'east' (open to -x)."""
        if wall == "back":
            return place((cx, BWs + KD / 2 + 0.02, base), 180)
        return place((WE - KD / 2 - 0.02, along, base), -90)

    def spine_books(name, xf, xa, xb, fl, hmax, rnd):
        x = xa + 0.01
        while True:
            t = rnd.uniform(0.018, 0.04)
            if x + t > xb - 0.01:
                break
            hb = min(hmax, rnd.uniform(0.17, 0.26))
            dp = rnd.uniform(0.15, 0.21)
            wbox(name, BOOKS[rnd.randrange(len(BOOKS))], xf, (x, -0.01 - dp / 2, fl), (x + t, -0.01 + dp / 2, fl + hb))
            x += t + 0.001

    def face_out(name, xf, xa, xb, fl, hmax, rnd):        # a book standing face-out at the front of the cell
        w_ = min(xb - xa - 0.02, rnd.uniform(0.16, 0.2))
        h_ = min(hmax - 0.02, w_ * rnd.uniform(1.2, 1.45))
        xm = (xa + xb) / 2
        wbox(name, BOOKS[rnd.randrange(len(BOOKS))], xf, (xm - w_ / 2, -0.1, fl), (xm + w_ / 2, -0.07, fl + h_))
        wbox(name + "P", BOOKS[2], xf, (xm - w_ / 2 + 0.005, -0.07, fl), (xm + w_ / 2 - 0.005, -0.05, fl + h_ - 0.005))

    KRAFT = material("Kraft", "#B08A5E", 0.85, noise=0.2, noise_scale=150)

    def counter_desk():                                    # the till by the west wall (image right), as before
        box("Counter", "oak", (SHOP[0] + 0.1, -3.45, 0), (SHOP[0] + 0.7, -2.45, 1.0), C_FURN)
        box("CounterTop", "stone", (SHOP[0] + 0.07, -3.5, 1.0), (SHOP[0] + 0.75, -2.4, 1.04), C_FURN)

    sys.path.insert(0, HERE)
    import seated

    if SHOP_PROG == "books":
        # INDEPENDENT BOOKSHOP: nine shelves (3 wide x 3 high) stacked into a book wall up the back wall, a library
        # ladder, a long reading table with readers, a till
        rnd = random.Random(61)
        W90 = core.honeycomb_profile(KP, math.radians(KP["phi_max_deg"]))[2]
        GAPs = 0.04
        base = 0.0
        for row in range(3):
            info = None
            for col in range(3):
                cx = SCx + (col - 1) * (W90 + GAPs)
                xb_ = on_wall(cx, base)
                info = kshelf("BookWall%d%d" % (row, col), 100.0, xb_)
                for n_, (xa, xb, fl, ce) in enumerate(info["cells"]):
                    r_ = rnd.random()
                    if r_ < 0.62:
                        spine_books("WB", xb_, xa, xb, fl, ce - fl - 0.02, rnd)
                    elif r_ < 0.86:
                        face_out("WF", xb_, xa, xb, fl, ce - fl, rnd)
                    elif r_ < 0.94:
                        cyl("WVase", "ceramic", wl(xb_, (xa + xb) / 2, -0.02, fl), wl(xb_, (xa + xb) / 2, -0.02, fl + 0.16), 0.045, C_FURN, 24, r2=0.03)
                for xa, xb, fl in info["trays"]:
                    if rnd.random() < 0.7:
                        spine_books("WT", xb_, xa, xb, fl, 0.2, rnd)
                if row == 2:
                    for j in range(2):
                        x_ = -0.5 + j * 0.8 + rnd.uniform(-0.1, 0.1)
                        spine_books("WTop", xb_, x_, x_ + 0.25, info["top"], 0.22, rnd)
            base += info["top"] + 0.005
        # a library ladder leaning on the wall
        for dx in (-0.22, 0.22):
            cyl("LadderRail", "oak", (7.35 + dx, -5.55, 0.0), (7.35 + dx, BWs + 0.36, 2.85), 0.022, C_FURN, 12)
        for j in range(1, 10):
            t_ = j / 10.0
            y_, z_ = -5.55 + (BWs + 0.36 + 5.55) * t_, 2.85 * t_
            cyl("LadderRung", "oak", (7.35 - 0.22, y_, z_), (7.35 + 0.22, y_, z_), 0.015, C_FURN, 10)
        # long reading table, four chairs, two readers
        TXb, TYb, THb = 6.6, -4.15, 0.74
        table("ReadTable", TXb, TYb, 2.6, 0.9, THb, "oak", "steel")
        for k, (dx, side) in enumerate(((-0.75, 1), (0.7, 1), (-0.45, -1), (0.85, -1))):
            put("dining_chair_02", TXb + dx, TYb + side * 0.78, 0 if side > 0 else 180)
        seated.seated("claudia", TXb - 0.45, TYb - 0.74, 180, seat=0.47, lean=14, head_down=24, coll=C_FURN)
        seated.seated("eric", TXb + 0.7, TYb + 0.74, 0, seat=0.47, lean=10, head_down=20, head_turn=8, coll=C_FURN)
        for k, (dx, dy, rr) in enumerate(((-0.45, -0.2, 8), (0.7, 0.2, -6))):     # open books in front of the readers
            for sg in (-1, 1):
                box("OpenBk", BOOKS[7], (TXb + dx + (0 if sg > 0 else -0.16), TYb + dy - 0.11, THb), (TXb + dx + (0.16 if sg > 0 else 0), TYb + dy + 0.11, THb + 0.012),
                    C_FURN, rr, (TXb + dx, TYb + dy, 0))
        z_ = THb
        for j in range(5):                                 # a stack of new titles
            box("Stack", BOOKS[(j * 3) % len(BOOKS)], (TXb + 1.05, TYb - 0.12, z_), (TXb + 1.22, TYb + 0.12, z_ + 0.03), C_FURN, (j % 3 - 1) * 4, (TXb + 1.13, TYb, 0))
            z_ += 0.03
        small_books("TBooks", TXb - 1.05, TYb + 0.05, THb, 10, n=3, seed=62)
        mug("BMug", TXb + 0.25, TYb + 0.3, THb, TEXTILE[3])
        for x_ in (TXb - 0.6, TXb + 0.6):
            pendant_lamp("BookPend", x_, TYb, 1.85, 0.2, 0.24, DOME, 40)
        counter_desk()
        box("Till", "ink", (SHOP[0] + 0.25, -3.2, 1.04), (SHOP[0] + 0.55, -2.9, 1.14), C_FURN)
        small_books("TillBooks", SHOP[0] + 0.4, -2.65, 1.04, 0, n=2, seed=63)
        person("dennis", 8.75, -5.45, -95)                 # browsing the wall
        put("potted_plant_04", 9.2, -2.7, 20, s=2.0)

    elif SHOP_PROG == "flowers":
        # PLANT AND FLOWER SHOP: the same shelf opened only to 60 deg, so its cells are hexagons: two staggered on the
        # back wall without top boards, a third at 30 deg low along the east wall as a plant bench. Scanned plants
        # (Poly Haven CC0) in clay pots, each scaled to fit its cell; potted flowering plants in zinc buckets; a
        # repotting table with the florist
        rnd = random.Random(71)
        POT = [material("Pot terracotta", "#B4673F", 0.82, noise=0.25, noise_scale=90),
               material("Pot clay pale", "#D9B48C", 0.85, noise=0.2, noise_scale=90),
               material("Pot glaze white", "#ECE8DF", 0.35, coat=0.3),
               material("Pot glaze sage", "#8E9C86", 0.4, coat=0.3)]
        SOIL = material("Potting soil", "#3A2A20", 0.95, noise=0.5, noise_scale=300, bump=0.3)
        PH_PART = {}

        def ph_part(aid, name):
            """One variant (object) out of a Poly Haven plant set: its mesh with the file transform baked, and bounds."""
            if (aid, name) in PH_PART:
                return PH_PART[(aid, name)]
            d = os.path.join(PH, aid)
            before = set(bpy.data.images)
            with bpy.data.libraries.load(glob.glob(os.path.join(d, "*.blend"))[0], link=False) as (src, dst):
                dst.objects = [n for n in src.objects if n == name]
            ob = dst.objects[0]
            for img in set(bpy.data.images) - before:
                if img.filepath and not os.path.isfile(bpy.path.abspath(img.filepath)):
                    cand = glob.glob(os.path.join(d, "**", os.path.basename(img.filepath)), recursive=True)
                    if cand:
                        img.filepath = cand[0]
            me = ob.data.copy()
            me.transform(ob.matrix_world)
            bpy.data.objects.remove(ob)
            vs = [v.co for v in me.vertices]
            lo = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
            hi = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
            PH_PART[(aid, name)] = (me, lo, hi)
            return PH_PART[(aid, name)]

        def ph_place(aid, name, p, wmax, hmax, rot=None, smax=1.6):
            """Stand a plant variant on p, scaled so it fits wmax across and hmax up (never above smax)."""
            me, lo, hi = ph_part(aid, name)
            sz = hi - lo
            s = min(wmax / max(sz.x, sz.y), hmax / sz.z, smax)
            ob = bpy.data.objects.new(name, me)
            C_FURN.objects.link(ob)
            c = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
            ob.matrix_world = (Matrix.Translation(p) @ Matrix.Rotation(math.radians(rnd.uniform(0, 360) if rot is None else rot), 4, "Z")
                               @ Matrix.Scale(s, 4) @ Matrix.Translation(-c))
            return s * sz.z

        def pot(name, p, r, h, mat=None):
            """A tapered clay pot with a rolled rim and soil; returns the soil height."""
            mat = mat or POT[rnd.randrange(len(POT))]
            cyl(name, mat, p, p + Vector((0, 0, h - 0.018)), r * 0.78, C_FURN, 32, r2=r * 0.95)
            cyl(name + "Rim", mat, p + Vector((0, 0, h - 0.02)), p + Vector((0, 0, h)), r, C_FURN, 32)
            cyl(name + "Soil", SOIL, p + Vector((0, 0, h - 0.025)), p + Vector((0, 0, h - 0.012)), r * 0.9, C_FURN, 32)
            return p + Vector((0, 0, h - 0.014))

        SMALL = [("periwinkle_plant", "periwinkle_plant_04_LOD0"), ("periwinkle_plant", "periwinkle_plant_05_LOD0"),
                 ("periwinkle_plant", "periwinkle_plant_06_LOD0"), ("cheiridopsis_succulent", "cheiridopsis_succulent_a_LOD0"),
                 ("cheiridopsis_succulent", "cheiridopsis_succulent_b_LOD0"), ("cheiridopsis_succulent", "cheiridopsis_succulent_c_LOD0"),
                 ("crystalline_iceplant", "crystalline_iceplant_c_LOD0"), ("crystalline_iceplant", "crystalline_iceplant_d_LOD0"),
                 ("calathea_orbifolia_01", "calathea_orbifolia_01_d"), ("calathea_orbifolia_01", "calathea_orbifolia_01_e"),
                 ("anthurium_botany_01", "anthurium_botany_06_f"), ("anthurium_botany_01", "anthurium_botany_05_e"),
                 ("fern_02", "fern_02_a"), ("flower_ursinia", "flower_ursinia_d_LOD0"), ("flower_ursinia", "flower_ursinia_e_LOD0")]
        TRAIL = [("periwinkle_plant", "periwinkle_plant_02_LOD0"), ("periwinkle_plant", "periwinkle_plant_03_LOD0"),
                 ("fern_02", "fern_02_d"), ("calathea_orbifolia_01", "calathea_orbifolia_01_c")]
        LARGE = [("calathea_orbifolia_01", "calathea_orbifolia_01_b"), ("anthurium_botany_01", "anthurium_botany_04_d"),
                 ("fern_02", "fern_02_c"), ("anthurium_botany_01", "anthurium_botany_01_c"), ("cheiridopsis_succulent", "cheiridopsis_succulent_g_LOD0"),
                 ("periwinkle_plant", "periwinkle_plant_01_LOD0")]

        def fill_plants(info, chance=0.85):
            xf_ = info["xf"]
            for (xa, xb, fl, ce) in info["cells"]:
                if rnd.random() > chance:
                    continue
                w_, h_ = xb - xa, ce - fl
                r_ = min(0.075, w_ / 2 - 0.02)
                ph_ = min(0.095, h_ * 0.38)
                top_ = pot("CellPot", wl(xf_, (xa + xb) / 2, -0.02, fl), r_, ph_)
                aid, nm = SMALL[rnd.randrange(len(SMALL))]
                room_ = wl(xf_, 0.0, 0.0, ce).z - top_.z - 0.025               # stays under the cell's ceiling
                ph_place(aid, nm, top_, w_ - 0.03, room_)
            for xa, xb, fl in info["trays"]:
                top_ = pot("TrayPot", wl(xf_, (xa + xb) / 2, 0.0, fl), 0.085, 0.1)
                aid, nm = TRAIL[rnd.randrange(len(TRAIL))]
                ph_place(aid, nm, top_, 0.26, 0.26)

        W60 = core.honeycomb_profile(KP, math.radians(60))[2]
        for k, (dx, base) in enumerate(((-(W60 / 2 + 0.12), 1.15), ((W60 / 2 + 0.12), 0.55))):
            info = kshelf("HexWall%d" % k, 200.0 / 3.0, on_wall(SCx + dx, base), top_board=False)
            fill_plants(info)
        info = kshelf("PlantBench", 100.0 / 3.0, on_wall(None, 0.0, "east", -4.45))
        fill_plants(info, 0.6)
        for j in range(5):                                   # larger pots along the bench's top board
            top_ = pot("BenchPot", Vector((WE - 0.17, -5.5 + j * 0.52, info["top"])), 0.12, 0.15)
            aid, nm = LARGE[j % len(LARGE)]
            ph_place(aid, nm, top_, 0.5, 0.45)
        # three hanging planters on three cords each, ferns and trailing periwinkle
        for k, (hx, hy, hz, aid, nm) in enumerate(((4.6, -5.5, 2.0, "fern_02", "fern_02_b"),
                                                    (5.5, -5.95, 2.3, "periwinkle_plant", "periwinkle_plant_01_LOD0"),
                                                    (8.35, -5.05, 2.1, "fern_02", "fern_02_c"))):
            top_ = pot("HangPot", Vector((hx, hy, hz)), 0.12, 0.15, POT[2])
            for j in range(3):
                a_ = 2 * math.pi * j / 3
                cyl("HangCord", "ink", (hx + 0.11 * math.cos(a_), hy + 0.11 * math.sin(a_), hz + 0.14), (hx, hy, hz + 0.75), 0.002, C_FURN, 6)
            cyl("HangCord", "ink", (hx, hy, hz + 0.75), (hx, hy, FRAME_Z), 0.003, C_FURN, 6)
            ph_place(aid, nm, top_, 0.7, 0.5)
        # repotting table: a plant half potted, empty pots stacked, a soil bag, a trowel, kraft paper on a roll
        TXf, TYf, THf = 6.3, -4.05, 0.9
        table("FloristTable", TXf, TYf, 2.0, 0.85, THf, "oak", "ink")
        cyl("PaperRoll", KRAFT, (TXf + 0.82, TYf - 0.32, THf + 0.06), (TXf + 0.82, TYf + 0.32, THf + 0.06), 0.06, C_FURN, 32)
        box("PaperSheet", KRAFT, (TXf + 0.35, TYf - 0.3, THf), (TXf + 0.76, TYf + 0.3, THf + 0.002), C_FURN, 6, (TXf + 0.55, TYf, 0))
        top_ = pot("RepotPot", Vector((TXf + 0.05, TYf + 0.05, THf)), 0.13, 0.16, POT[0])
        ph_place("anthurium_botany_01", "anthurium_botany_01_c", top_, 0.5, 0.42, rot=30)
        for j in range(4):                                   # a stack of empty pots
            pot("StackPot", Vector((TXf - 0.55, TYf - 0.15, THf + j * 0.03)), 0.08, 0.1, POT[0])
        pot("SmallPot", Vector((TXf - 0.3, TYf + 0.25, THf)), 0.06, 0.08, POT[1])
        soft_box("SoilBag", KRAFT, (TXf - 0.95, TYf - 0.05, THf), (TXf - 0.7, TYf + 0.3, THf + 0.32), 8, (TXf - 0.82, TYf + 0.12, 0), 0.03, 3)
        cyl("SoilSpill", SOIL, (TXf - 0.2, TYf + 0.0, THf), (TXf - 0.2, TYf + 0.0, THf + 0.004), 0.09, C_FURN, 24)
        cyl("TrowelBlade", "steel", (TXf - 0.15, TYf - 0.25, THf + 0.008), (TXf - 0.02, TYf - 0.3, THf + 0.008), 0.03, C_FURN, 12, r2=0.008)
        cyl("TrowelGrip", "oak", (TXf - 0.15, TYf - 0.25, THf + 0.012), (TXf - 0.3, TYf - 0.2, THf + 0.012), 0.012, C_FURN, 12)
        # the florist behind the table (rigged scan, standing, hands at the pot)
        seated.standing("claudia", TXf + 0.05, TYf - 0.62, 180, upper=(0.16, -0.42, -0.88), fore=(-0.2, -0.95, -0.05), lean=16, head_down=22,
                        coll=C_FURN)
        for x_ in (TXf - 0.5, TXf + 0.5):
            pendant_lamp("FlowerPend", x_, TYf, 1.95, 0.18, 0.22, DOME, 40)
        put("potted_plant_02", 3.85, -2.9, -40, s=1.1)        # 12-07: buckets and the potless pachira removed
        top_ = pot("FloorPot", Vector((3.72, -6.15, 0.0)), 0.2, 0.3, POT[2])
        ph_place("calathea_orbifolia_01", "calathea_orbifolia_01_a", top_, 0.75, 0.6)

    else:
        # POP-UP, THE DAY BEFORE OPENING: one shelf being lifted open by two people (55 %, cells passing through
        # hexagons), its top board leaning on the wall; one already locked open and half stocked; three stored
        # flats (72 mm) leaning on the east wall; boxes, a garment rail and an opening-soon sign
        rnd = random.Random(81)
        # the shelf being lifted, out from the wall
        LX = 6.75
        info = kshelf("LiftShelf", 55.0, place((LX, BWs + 0.75, KPLY), 180), boards=False)
        wl_ = info["width"]
        box("LiftBase", "k_ply", (LX - 1.75 / 2, BWs + 0.6, 0.0), (LX + 1.75 / 2, BWs + 0.9, KPLY), C_EL)
        box("LiftTopBoard", "k_ply", (LX - 1.75 / 2, BWs + 0.01, 0.0), (LX + 1.75 / 2, BWs + 0.03, 0.3), C_EL)
        tz = info["top"] + KPLY
        for key_, sg, kn_ in (("carla", 1, 24), ("eric", -1, 38)):   # one at each end, knees bent, wrists on the top ribbon's end
            seated.standing(key_, 0, 0, -90 * sg, upper=(0.2, -0.3, -0.93), fore=(0.02, -0.45, -0.89), head_down=8,
                            knees=kn_, target=(LX + sg * (wl_ / 2 - 0.06), BWs + 0.75, tz + 0.05), coll=C_FURN)
        # one already open and locked, half stocked
        xf2 = place((4.4, -3.35, 0.0), 180)                  # 12-07: free-standing where the rail used to be
        info2 = kshelf("OpenShelf", 100.0, xf2)
        for n_, (xa, xb, fl, ce) in enumerate(info2["cells"]):
            if n_ % 3 == 0:
                spine_books("PB", xf2, xa, xb, fl, ce - fl - 0.02, rnd)
            elif n_ % 3 == 1 and n_ < 10:
                cyl("PVase", "ceramic", wl(xf2, (xa + xb) / 2, -0.02, fl), wl(xf2, (xa + xb) / 2, -0.02, fl + 0.15), 0.05, C_FURN, 24, r2=0.035)
        # three stored flats standing on end against the east wall (image left)
        for k in range(3):
            yk = -5.85 + k * 0.42
            # stored: 2.95 m along x, 0.30 deep, 72 mm high -> stood on its end (x up), the top leaning onto the wall
            xf3 = (Matrix.Translation((WE - 0.4 + k * 0.02, yk, 0.0)) @ Matrix.Rotation(math.radians(6), 4, "Y")
                   @ Matrix.Rotation(math.radians(-90), 4, "Y") @ Matrix.Translation((1.48, 0, 0)))
            kshelf("StoredFlat%d" % k, 100.0 * math.degrees(math.asin(2 * KT / KP["b"])) / KP["phi_max_deg"], xf3, boards=False)
        # boxes, one open
        for k, (bx, by, bz, sx, sy, sz, rr) in enumerate(((8.2, -3.3, 0.0, 0.6, 0.45, 0.42, 6), (8.25, -3.3, 0.42, 0.5, 0.4, 0.34, -4),
                                                          (7.55, -2.95, 0.0, 0.55, 0.4, 0.4, 18))):
            box("Carton", KRAFT, (bx - sx / 2, by - sy / 2, bz), (bx + sx / 2, by + sy / 2, bz + sz), C_FURN, rr, (bx, by, 0))
            box("CartonTape", "ink", (bx - 0.03, by - sy / 2 - 0.001, bz + sz - 0.002), (bx + 0.03, by + sy / 2 + 0.001, bz + sz + 0.001), C_FURN, rr, (bx, by, 0))
        cyl("TapeRoll", "steel", (7.45, -2.9, 0.4), (7.45, -2.9, 0.45), 0.05, C_FURN, 24)
        # garment rail (12-07 remake): a black steel rail on casters, wooden hangers, garments as soft cut silhouettes
        # (shirt, jacket, dress, trousers folded over the bar) with thickness, subdivision and creases
        # 12-07: turned 90 deg, the bar running along y beside the west wall (image right)
        RX_, RY_, RZ_ = WW + 0.32, -4.6, 1.6
        RAIL = material("Rail black", "#1E1E1F", 0.45, metallic=0.6)
        for dy_ in (-0.62, 0.62):
            cyl("RailPost", RAIL, (RX_, RY_ + dy_, 0.09), (RX_, RY_ + dy_, RZ_), 0.0125, C_FURN, 16)
            cyl("RailFoot", RAIL, (RX_ - 0.26, RY_ + dy_, 0.09), (RX_ + 0.26, RY_ + dy_, 0.09), 0.0125, C_FURN, 16)
            for dx_ in (-0.24, 0.24):
                cyl("Caster", "ink", (RX_ + dx_, RY_ + dy_ - 0.015, 0.035), (RX_ + dx_, RY_ + dy_ + 0.015, 0.035), 0.035, C_FURN, 20)
                cyl("CasterFork", RAIL, (RX_ + dx_, RY_ + dy_, 0.05), (RX_ + dx_, RY_ + dy_, 0.09), 0.008, C_FURN, 8)
        cyl("RailBar", RAIL, (RX_, RY_ - 0.62, RZ_), (RX_, RY_ + 0.62, RZ_), 0.011, C_FURN, 16)
        CREASE = bpy.data.textures.new("Garment creases", "CLOUDS")
        CREASE.noise_scale = 0.06
        SHAPES = {   # silhouettes in (across, down) from the hanger's neck, metres
            "shirt": [(0, -0.03), (0.07, 0.0), (0.21, -0.05), (0.245, -0.58), (0.2, -0.61), (0.205, -0.78), (-0.205, -0.78),
                      (-0.2, -0.61), (-0.245, -0.58), (-0.21, -0.05), (-0.07, 0.0)],
            "jacket": [(0, -0.05), (0.08, 0.0), (0.23, -0.04), (0.26, -0.62), (0.22, -0.65), (0.225, -0.74), (-0.225, -0.74),
                       (-0.22, -0.65), (-0.26, -0.62), (-0.23, -0.04), (-0.08, 0.0)],
            "dress": [(0, -0.04), (0.07, 0.0), (0.16, -0.03), (0.15, -0.32), (0.27, -1.02), (-0.27, -1.02), (-0.15, -0.32),
                      (-0.16, -0.03), (-0.07, 0.0)],
            "trousers": [(0.17, -0.03), (0.18, -0.5), (0.15, -0.52), (-0.15, -0.52), (-0.18, -0.5), (-0.17, -0.03)],
        }

        def garment(kind, x, mat, thick, rz):
            pts = SHAPES[kind]
            top = RZ_ - 0.11 if kind != "trousers" else RZ_ - 0.085
            bm_ = bmesh.new()
            vs_ = [bm_.verts.new((0.0, u, top + v)) for u, v in pts]
            bm_.faces.new(vs_)
            me_ = bpy.data.meshes.new("Garment_" + kind)
            bm_.to_mesh(me_)
            bm_.free()
            me_.materials.append(mat)
            ob = bpy.data.objects.new("Garment_" + kind, me_)
            C_FURN.objects.link(ob)
            sol = ob.modifiers.new("t", "SOLIDIFY")
            sol.thickness, sol.offset = thick, 0.0
            bev = ob.modifiers.new("b", "BEVEL")
            bev.width, bev.segments = thick * 0.45, 3
            sub = ob.modifiers.new("s", "SUBSURF")
            sub.levels = sub.render_levels = 2
            dis = ob.modifiers.new("c", "DISPLACE")
            dis.texture, dis.strength, dis.mid_level = CREASE, 0.012, 0.5
            # x = position along the bar (now along y); garment plane across the bar
            gm_ = Matrix.Translation((RX_, RY_ + x, 0)) @ Matrix.Rotation(math.radians(90 + rz), 4, "Z")
            ob.matrix_world = gm_
            for o_ in (me_.polygons,):
                for poly in o_:
                    poly.use_smooth = True
            # the hanger: two arms along the shoulders, a hook over the bar
            w_ = 0.2 if kind != "trousers" else 0.18
            hx_ = RY_ + x
            for sg in (-1, 1):
                a = gm_ @ Vector((0, sg * 0.005, top + 0.012))
                b = gm_ @ Vector((0, sg * w_, top - (0.045 if kind != "trousers" else 0.0) + 0.012))
                cyl("HangerArm", "oak", a, b, 0.007, C_FURN, 10)
            if kind == "trousers":
                cyl("HangerBar", "oak", gm_ @ Vector((0, -w_, top + 0.012)), gm_ @ Vector((0, w_, top + 0.012)), 0.005, C_FURN, 8)
            cyl("HangerHook", "steel", (RX_, hx_, top + 0.012), (RX_, hx_, RZ_ + 0.03), 0.002, C_FURN, 6)
            cyl("HangerHookTop", "steel", (RX_, hx_, RZ_ + 0.03), (RX_ - 0.02, hx_, RZ_ + 0.005), 0.002, C_FURN, 6)

        WOOL = material("Wool charcoal", "#2E2E30", 0.95, noise=0.2, noise_scale=400)
        LINEN_W = material("Linen white", "#EDE9E1", 0.9, noise=0.15, noise_scale=400)
        RACK = [("jacket", WOOL, 0.06), ("shirt", LINEN_W, 0.035), ("shirt", TEXTILE[1], 0.035), ("dress", TEXTILE[0], 0.03),
                ("trousers", TEXTILE[3], 0.04), ("shirt", STRIPE, 0.035), ("jacket", TEXTILE[2], 0.06), ("dress", LINEN_W, 0.03),
                ("trousers", WOOL, 0.04)]
        for k, (kind, mat, th) in enumerate(RACK):
            garment(kind, -0.48 + k * 0.115, mat, th, rnd.uniform(-7, 7))

# dusk only (12-07): street lamps lit and a warm glow in the upper storey behind the closed louver band
DUSK = []
for x_, y_, z_ in LAMP_HEADS:
    for ox_ in (0.0, -PERIOD_X):
        ld = bpy.data.lights.new("DuskLamp", "SPOT")
        ld.energy, ld.spot_size, ld.spot_blend, ld.shadow_soft_size = 900.0, math.radians(110), 0.6, 0.15
        ld.color = lin("#FFC98A")
        lo_ = bpy.data.objects.new("DuskLamp", ld)
        lo_.location = (x_ + ox_, y_, z_)
        scene.collection.objects.link(lo_)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x_ + ox_, y_, z_ + 0.01))
        g_ = bpy.context.active_object
        g_.scale = (0.44, 0.38, 0.02)
        g_.data.materials.append(window_glass("Dusk lamp glow", "#FFFFFF", "#FFD9A8", 8.0))
        DUSK += [lo_, g_]
ld = bpy.data.lights.new("DuskUpper", "AREA")
ld.shape, ld.size, ld.size_y, ld.energy, ld.color = "RECTANGLE", 12.0, 2.0, 2500.0, lin("#FFD7A6")
lo_ = bpy.data.objects.new("DuskUpper", ld)
lo_.location = (L - 3.0, 0.0, 5.2)
lo_.rotation_euler = (0.0, math.radians(-90), 0.0)          # faces +x, out through the upper glass
scene.collection.objects.link(lo_)
DUSK.append(lo_)

PP_EM = PP_LIT.node_tree.nodes["strength"].outputs[0]
PP_EM0 = PP_EM.default_value
PP_GRAD = PP_LIT.node_tree.nodes["grad"].inputs["Factor"]
PP_MIX = next(nd for nd in PP_LIT.node_tree.nodes if nd.type == "MIX_SHADER").inputs["Fac"]
PP_MIX0 = PP_MIX.default_value
PP_BASE = next(nd for nd in PP_LIT.node_tree.nodes if nd.type == "BSDF_PRINCIPLED").inputs["Base Color"]
PP_BASE0 = tuple(PP_BASE.default_value)
LIGHT_E0 = {ob.name: ob.data.energy for ob in scene.objects if ob.type == "LIGHT"}


PEND_DOWN = {}
PEND_SHADES = bpy.data.collections.new("PendShades")     # not linked to the scene: only a light-linking set


def HALL_DIM():
    return float(os.environ.get("FA_HALL_DIM", os.environ.get("FA_CAFE_DIM", "0.4")))


def cafe_mood(on):
    """front_cafe_lit: the cafe set and the aisle dimmed, the three fold pendants brighter (restored when off)."""
    dim = float(os.environ.get("FA_CAFE_DIM", "0.4")) if on else 1.0
    boost = float(os.environ.get("FA_PEND_BOOST", "4")) if on else 1.0
    for ob in scene.objects:
        if ob.type != "LIGHT" or ob.name not in LIGHT_E0:
            continue
        p_ = ob.matrix_world.translation
        e0 = LIGHT_E0[ob.name]
        pend_ = 28.0 < p_.x < 32.0 and abs(p_.y - CAFE_Y) < 1.0 and ("ulb" in ob.name or "PendGlow" in ob.name)
        if ob.name.startswith(("RoomSky_cafe", "RoomFront_cafe", "Track_cafe")):
            ob.data.energy = e0 * dim
        elif not pend_:                                     # everything else (aisle, hall, other sets) goes down too
            ob.data.energy = e0 * (HALL_DIM() if on else 1.0)
        elif "ulb" in ob.name:
            ob.data.energy = e0 * boost                     # the bulb at the top ring: the gradient starts here
            if on and ob.name not in PEND_DOWN:             # 12-07: a warm pool from the open bottom onto the table
                m_ = ob.matrix_world.translation
                ld_ = bpy.data.lights.new("PendDown", "SPOT")
                ld_.spot_size, ld_.spot_blend, ld_.shadow_soft_size = math.radians(75), 0.7, 0.1
                ld_.color = (1.0, 0.82, 0.6)
                so_ = bpy.data.objects.new("PendDown", ld_)
                so_.location = m_ - Vector((0, 0, 0.05))
                scene.collection.objects.link(so_)
                PEND_DOWN[ob.name] = so_
                print("PendDown at", tuple(round(v, 2) for v in m_))
        elif 28.0 < p_.x < 32.0 and abs(p_.y - CAFE_Y) < 1.0 and "PendGlow" in ob.name:
            ob.data.energy = e0 * (0.12 * boost if on else 1.0)    # the mid-tube fill stays low
    # dimmed set: less flat glow, more light through the paper from the bulb, brightest at the top ring
    # the paper glows on its own, brightest at the top ring (FA_PP_TOP), falling off towards the open bottom
    PP_EM.default_value = float(os.environ.get("FA_PP_TOP", "1.3")) if on else PP_EM0
    for so_ in PEND_DOWN.values():
        so_.data.energy = float(os.environ.get("FA_PEND_DOWN", "150")) if on else 0.0
        so_.hide_render = not on
    PP_GRAD.default_value = 1.0 if on else 0.0
    PP_MIX.default_value = float(os.environ.get("FA_PP_MIX", "0.5")) if on else PP_MIX0
    # lit from inside the paper reads by its own glow, not by the room light bouncing off its outside
    k_ = float(os.environ.get("FA_PP_BASE", "0.35")) if on else 1.0
    PP_BASE.default_value = tuple(c * k_ for c in PP_BASE0[:3]) + (1.0,)
    # the dimmed set: the bulbs light the room as the glowing shade suggests, but not the shade itself (light
    # linking), so the shade keeps its own top-to-bottom glow instead of burning out white next to the bulb; the
    # paper casts no hard shadow of its own bulb
    for o_ in scene.objects:
        if o_.type == "MESH" and o_.name.split(".")[0].endswith("_skin") and o_.data.materials \
                and o_.data.materials[0] == PP_LIT:
            o_.visible_shadow = not on
            if o_.name not in PEND_SHADES.objects:
                PEND_SHADES.objects.link(o_)
    for k_, e_ in PEND_SHADES.collection_objects.items():
        e_.light_linking.link_state = "EXCLUDE"
    for o_ in scene.objects:
        if o_.type == "LIGHT" and ("ulb" in o_.name or "PendGlow" in o_.name or "PendDown" in o_.name) \
                and 28.0 < o_.matrix_world.translation.x < 32.0:
            o_.light_linking.receiver_collection = PEND_SHADES if on else None


STOOL_PREFIX = ("Hero0_", "One_", "Hero2_", "Hero3_")


def dump_elements(name, folder):
    """Camera and every placed stool (centre, turn, height, skin triangles) as JSON for 06_visuals/web."""
    cam = scene.camera
    units = {}
    for ob in scene.objects:
        base_ = ob.name.split(".")[0]
        if ob.type != "MESH" or not base_.startswith(STOOL_PREFIX) or ob.get("fa_copy") is None or ob.hide_render:
            continue
        u = units.setdefault(ob["fa_copy"], {})
        u[base_.split("_")[-1]] = [tuple(ob.matrix_world @ v.co) for v in ob.data.vertices]
    out = []
    for k, u in sorted(units.items()):
        if "skin" not in u or "base" not in u:
            continue
        b_, s_ = u["base"], u["skin"]
        cx, cy = sum(v[0] for v in b_) / len(b_), sum(v[1] for v in b_) / len(b_)
        z0 = min(v[2] for v in b_)
        v0 = s_[0]                                    # the first panel's first corner: build ring 0, corner 0 (the top ring)
        out.append({"id": k, "c": [round(cx, 4), round(cy, 4), round(z0, 4)],
                    "turn": round(math.degrees(math.atan2(v0[1] - cy, v0[0] - cx)), 3),
                    "skin_lo": round(min(v[2] for v in s_), 4), "skin_hi": round(max(v[2] for v in s_), 4),
                    "skin": [[round(c, 4) for c in v] for v in s_]})
    tables = []                                       # Kresling tables (the stool's pattern scaled) still in the scene
    for t_ in KTABLES:
        live_ = [bpy.data.objects.get(n_) for n_ in t_["objs"]]
        if t_["k"] >= 1.0 and live_ and all(o is not None and not o.hide_render for o in live_):
            tables.append({k_: t_[k_] for k_ in ("name", "c", "k", "layers", "opened")})
    # 12-07 other elements: one entry per placed unit, M = its local frame -> world (the web builds the same unit in that
    # frame), k = scale folded into the size, s = the state (closed layers, arch angle)
    def felt_hex(objs):
        for o in objs:
            for m_ in o.data.materials:
                if m_ and m_.name.startswith(("Felt", "PFelt")) and m_.get("fa_hex"):
                    return m_["fa_hex"]
        return ""

    def flat(Mx):
        return [round(Mx[i][j], 6) for i in range(4) for j in range(4)]

    units_ = []
    copies = {}
    for ob in scene.objects:
        if ob.type == "MESH" and ob.get("fa_copy") is not None and ob.get("fa_src") and not ob.hide_render:
            copies.setdefault(ob["fa_copy"], []).append(ob)
    for k_, objs in sorted(copies.items()):
        src = objs[0]["fa_src"]
        xf = Matrix([objs[0]["fa_xf"][4 * i:4 * i + 4] for i in range(4)])
        s_ = xf.to_scale()[0]
        blend, pre = src.split(":")
        if blend == "pendant" and pre.startswith("Step"):
            st = int(pre[4:])
            M_ = xf @ Matrix.Translation(((st - 1.5) * 1.15, 0, 3.0))
            units_.append({"kind": "pendant", "id": k_, "s": st, "k": 1.0, "M": flat(M_)})
        elif blend == "canopy":
            dx, arch = {"Canopy": (0.0, 120.0), "Range90": (-2.6, 90.0), "Range120": (2.6, 120.0)}[pre]
            M_ = xf @ Matrix.Translation((dx, 0, 4.15)) @ Matrix.Scale(1.0 / s_, 4)
            units_.append({"kind": "canopy", "id": k_, "s": arch, "k": round(s_, 4), "M": flat(M_), "felt": felt_hex(objs)})
        elif blend == "shelf" and any(o["fa_src"] == "shelf:Hero" for o in objs):
            units_.append({"kind": "shelf", "id": k_, "s": 100.0, "k": 1.0, "P": {"boards": 1, "top": 1}, "M": flat(xf)})
    for u in SHELF_UNITS:
        ob = bpy.data.objects.get(u["name"] + "_k_pp")
        if ob is None or ob.hide_render or ob.name not in scene.objects:
            continue
        units_.append({"kind": "shelf", "id": u["name"], "s": round(u["fold"], 3), "k": 1.0,
                       "P": {"boards": u["boards"], "top": u["top"]}, "M": flat(u["M"])})
    for u in LOUVER_UNITS:
        ob = bpy.data.objects.get(u["obj"])
        if ob is None or ob.hide_render or ob.name not in scene.objects:
            continue
        units_.append({"kind": "louver", "id": u["id"], "s": FOLD["louver"], "k": 1.0, "M": flat(u["M"])})
    for u in PART_UNITS:
        ob = bpy.data.objects.get(u["name"] + "_felt_p")
        if ob is None or ob.hide_render or ob.name not in scene.objects:
            continue
        units_.append({"kind": "partition", "id": u["name"], "s": u["arch"], "k": 1.0, "P": {"n": u["n"], "m": u["m"]},
                       "M": flat(u["M"]), "felt": felt_hex([ob])})
    prog = LOUNGE or CANOPY_PROG or PART_PROG or SHOP_PROG or ""
    if not prog and "FA_PENDANT_STEP" in os.environ and name.startswith("front_cafe"):
        prog = "p%d" % FOLD["pendant"]
    if not prog and "FA_LOUVER_FOLD" in os.environ and name.startswith(("front_entrance", "front_exit")):
        prog = "f%d" % FOLD["louver"]
    m = cam.matrix_world
    data = {"view": name, "program": prog or "base", "tables": tables, "units": units_,
            "camera": {"matrix": [[round(m[i][j], 6) for j in range(4)] for i in range(4)], "lens": cam.data.lens,
                       "sensor": cam.data.sensor_width, "shift": [cam.data.shift_x, cam.data.shift_y],
                       "res": [scene.render.resolution_x, scene.render.resolution_y]},
            "stools": out}
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "%s_%s.json" % (name, data["program"]))
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)
    print("dumped", path, len(out), "stools")


for name in SHOTS:
    loc, tgt, lens, az, el, warm, expo = VIEWS[name]
    cafe_mood(name == "front_cafe_lit")
    for ob_ in DUSK:
        ob_.hide_render = not name.endswith("_dusk")
    set_sun(az, el, warm)
    # entry/exit: low, strong sun straight through the louver fins so the slat stripes read clearly on the floor
    bright = name in ("entry", "exit", "front_exit", "inside_entrance")
    sun.energy = 9.0 if bright else 4.2
    if name in ("front_entrance_noon", "front_exit_noon"):
        sun.energy = 6.0
    elif name == "front_exit_dusk":                  # the low west sun straight in through the exit band
        sun.energy = 7.0
    elif name.endswith("_dusk"):
        sun.energy = 1.2
    if name == "front_cafe_lit":                      # the dimmed cafe: daylight and sky down with the hall
        sun.energy *= HALL_DIM()
    bg.inputs["Strength"].default_value = SKY_STRENGTH * (HALL_DIM() if name == "front_cafe_lit" else 1.0)
    if CANOPY_PROG == "tea":                          # the evening tea room: daylight and sky down with the hall
        sun.energy *= TEA_DIM
        bg.inputs["Strength"].default_value *= TEA_DIM
    sun.angle = math.radians(0.53 if name == "inside_entrance" else (1.2 if bright else 3.0))   # real sun disc: the band is ~12 m from the floor it lights
    scene.view_settings.exposure = expo
    scene.camera = CAMS[name]
    for ob in scene.objects:
        if ob.name.startswith("Person_"):
            d = (ob.matrix_world.translation.xy - Vector(loc[:2])).length
            ob.hide_render = d < FRONT_CLEAR.get(name, 0.0)
            hb_ = FRONT_EMPTY.get(name)                      # 12-07: rooms shown empty, as in the walkthrough
            if hb_ and not PART_PROG and hb_[0] < ob.matrix_world.translation.x < hb_[1] and hb_[2] < ob.matrix_world.translation.y < hb_[3]:
                ob.hide_render = True
    tag_ = ("_f%d" % FOLD["louver"]) if "FA_LOUVER_FOLD" in os.environ else ""
    tag_ += ("_p%d" % FOLD["pendant"]) if "FA_PENDANT_STEP" in os.environ else ""
    tag_ += ("_" + LOUNGE) if LOUNGE else ""
    tag_ += ("_" + CANOPY_PROG) if CANOPY_PROG else ""
    tag_ += ("_" + PART_PROG) if PART_PROG else ""
    tag_ += ("_" + SHOP_PROG) if SHOP_PROG else ""
    if os.environ.get("FA_DUMP"):                     # 12-07: no render; the web simulator's hover grid and lift
        dump_elements(name, os.environ["FA_DUMP"])
        continue
    scene.render.filepath = os.path.join(OUT, "showroom_" + name + tag_ + ".jpg")
    bpy.ops.render.render(write_still=True)
    print("rendered", scene.render.filepath)
