"""Fold Atlas - furniture, people and outdoor props for the lounge scenes.

Everything is built from primitives with bevel modifiers (cushions, rounded edges) and
metaballs (people), so no model files have to be downloaded. Local convention: the front of
a piece faces local -y, the floor is z = 0, and every part is parented to an anchor empty
that carries the position and rotation from the layout file.
"""
import bpy, bmesh, math, random
from mathutils import Vector, Matrix

scene = None
M = {}


def lin(hexs):
    h = hexs.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def material(name, color, rough=0.8, metallic=0.0, sheen=0.0, bump=0.0, bump_scale=600.0, emit=0.0,
             alpha=1.0, coat=0.0, sss=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")

    def setin(key, val):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = val

    col = lin(color) if isinstance(color, str) else color
    setin("Base Color", (*col, 1.0))
    setin("Roughness", rough)
    setin("Metallic", metallic)
    setin("Sheen Weight", sheen)
    setin("Sheen Roughness", 0.5)
    setin("Coat Weight", coat)
    setin("Subsurface Weight", sss)
    if emit > 0:
        setin("Emission Color", (*col, 1.0))
        setin("Emission Strength", emit)
    if alpha < 1.0:
        setin("Alpha", alpha)
        for attr, val in (("surface_render_method", "DITHERED"), ("blend_method", "HASHED")):
            try:
                setattr(mat, attr, val)
            except Exception:
                pass
    if bump > 0:
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = bump_scale
        bmp = nt.nodes.new("ShaderNodeBump")
        bmp.inputs["Strength"].default_value = bump
        bmp.inputs["Distance"].default_value = 0.002
        nt.links.new(noise.outputs["Fac"], bmp.inputs["Height"])
        nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def setup(scn):
    """Create the shared materials. Call once after the scene is reset."""
    global scene
    scene = scn
    M.update({
        "linen": material("Linen", "#D6CDBD", 0.95, sheen=0.4, bump=0.25, bump_scale=900),
        "boucle": material("Boucle", "#6E6A4C", 0.97, sheen=0.5, bump=0.5, bump_scale=420),
        "rust": material("Rust cushion", "#A65A3A", 0.95, sheen=0.4, bump=0.3, bump_scale=700),
        "oak": material("Oak", "#9A7148", 0.42, coat=0.15, bump=0.05, bump_scale=60),
        "walnut": material("Walnut", "#5C4030", 0.4, coat=0.2),
        "blackmetal": material("Black metal", "#1D1D1F", 0.35, metallic=1.0),
        "ceramic": material("Ceramic", "#D9D2C6", 0.35, coat=0.3),
        "terracotta": material("Terracotta pot", "#A7684A", 0.7),
        "leaf": material("Leaf", "#3E5A2E", 0.55, sss=0.1),
        "leaf2": material("Leaf light", "#5E7A3A", 0.6, sss=0.1),
        "shade": material("Lamp shade", "#F2E6D2", 0.8, emit=1.2),
        "shell": material("Chair shell", "#C9C2B6", 0.45, coat=0.2),
        "screen": material("Screen", "#334B63", 0.25, emit=1.4),
        "bezel": material("Bezel", "#111214", 0.3),
        "bark": material("Bark", "#4A3B2E", 0.9, bump=0.6, bump_scale=60),
        "tree": material("Tree crown", "#4C6B33", 0.7, sss=0.1, bump=0.8, bump_scale=30),
        "grass": material("Grass", "#6B7A45", 0.9, bump=0.4, bump_scale=200),
        "paving": material("Paving", "#BDB6A9", 0.7),
        "glass": material("Glass", "#E8EEF2", 0.03, alpha=0.08, coat=0.0),
        "mullion": material("Mullion", "#2A2B2D", 0.35, metallic=1.0),
        "shoes": material("Shoes", "#1F1C1A", 0.5),
    })
    try:
        M["glass"].surface_render_method = "BLENDED"          # smooth glass, no dither grain
    except Exception:
        pass
    skins = ["#E2B89A", "#C99572", "#8D5D42", "#F0CFB6"]
    tops = ["#3F4E5E", "#D9D3C8", "#7A4A3A", "#5B6B4E", "#2F2F33", "#B8A78A"]
    bottoms = ["#2C3440", "#5A5248", "#1F1F22", "#7B7466", "#394A5C", "#4A3F36"]
    M["skin"] = [material("Skin %d" % i, c, 0.5, sss=0.15) for i, c in enumerate(skins)]
    M["top"] = [material("Top %d" % i, c, 0.9, sheen=0.3, bump=0.15, bump_scale=800) for i, c in enumerate(tops)]
    M["bottom"] = [material("Bottom %d" % i, c, 0.85, sheen=0.2) for i, c in enumerate(bottoms)]
    M["hair"] = [material("Hair %d" % i, c, 0.55, sheen=0.4) for i, c in enumerate(["#1E1814", "#3B2A1E", "#5A4330", "#141210", "#6B5A48"])]


# ---------- primitives ----------
def anchor(name, x, y, rot, z=0.0):
    e = bpy.data.objects.new(name, None)
    scene.collection.objects.link(e)
    e.location = (x, y, z)
    e.rotation_euler = (0, 0, math.radians(rot))
    return e


def _finish(ob, mat, parent, bevel=0.0, segments=3, smooth=False):
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    ob.data.materials.append(mat)
    if bevel > 0:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = segments
        mod.limit_method = "ANGLE"
    if smooth or bevel > 0:
        bpy.ops.object.shade_smooth()
    if parent is not None:
        ob.parent = parent
    return ob


def cube(mat, c, s, parent=None, bevel=0.0, segments=3, tilt_x=0.0, rot_z=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c)
    ob = bpy.context.object
    ob.scale = s
    _finish(ob, mat, None, bevel, segments)
    ob.rotation_euler = (math.radians(tilt_x), 0, math.radians(rot_z))
    if parent is not None:
        ob.parent = parent
    return ob


def cylinder(mat, c, r, h, parent=None, verts=32, bevel=0.0, r2=None, rot=(0, 0, 0)):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=c, vertices=verts)
    else:
        bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r2, depth=h, location=c, vertices=verts)
    ob = bpy.context.object
    ob.rotation_euler = rot
    _finish(ob, mat, parent, bevel, 2, smooth=verts > 8)
    return ob


def rod(mat, p, q, r, parent=None, verts=12):
    p, q = Vector(p), Vector(q)
    d = q - p
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d.length, location=(p + q) / 2, vertices=verts)
    ob = bpy.context.object
    ob.rotation_euler = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_euler()
    _finish(ob, mat, parent, smooth=True)
    return ob


# ---------- furniture ----------
def sofa(a):
    for sx in (-1, 1):
        for sy in (-1, 1):
            cylinder(M["walnut"], (sx * 1.0, sy * 0.34, 0.06), 0.022, 0.12, a, 16, r2=0.016)
    cube(M["linen"], (0, 0, 0.22), (2.2, 0.9, 0.2), a, bevel=0.03)
    for sx in (-0.51, 0.51):
        cube(M["linen"], (sx, -0.06, 0.39), (1.0, 0.72, 0.16), a, bevel=0.06, segments=4)
        cube(M["linen"], (sx, 0.31, 0.64), (1.0, 0.2, 0.44), a, bevel=0.07, segments=4, tilt_x=-10)
    for sx in (-1.02, 1.02):
        cube(M["linen"], (sx, 0.0, 0.43), (0.16, 0.9, 0.36), a, bevel=0.06, segments=4)
    cube(M["rust"], (-0.72, 0.15, 0.6), (0.42, 0.13, 0.36), a, bevel=0.06, segments=4, tilt_x=-15, rot_z=8)


def armchair(a):
    for sx in (-1, 1):
        for sy in (-1, 1):
            rod(M["walnut"], (sx * 0.3, sy * 0.28, 0.2), (sx * 0.34, sy * 0.33, 0.0), 0.018, a)
    cube(M["boucle"], (0, 0, 0.3), (0.76, 0.74, 0.18), a, bevel=0.05, segments=4)
    cube(M["boucle"], (0, -0.04, 0.44), (0.58, 0.6, 0.12), a, bevel=0.05, segments=4)
    cube(M["boucle"], (0, 0.29, 0.66), (0.72, 0.16, 0.5), a, bevel=0.07, segments=4, tilt_x=-12)
    for sx in (-0.34, 0.34):
        cube(M["boucle"], (sx, 0.02, 0.5), (0.1, 0.66, 0.22), a, bevel=0.045, segments=4)


def coffee(a):
    cylinder(M["oak"], (0, 0, 0.4), 0.5, 0.035, a, 64, bevel=0.008)
    for i in range(3):
        t = 2 * math.pi * i / 3
        rod(M["oak"], (0.3 * math.cos(t), 0.3 * math.sin(t), 0.385), (0.36 * math.cos(t), 0.36 * math.sin(t), 0.0), 0.022, a)


def side(a):
    cylinder(M["oak"], (0, 0, 0.55), 0.22, 0.025, a, 48, bevel=0.006)
    for i in range(3):
        t = 2 * math.pi * i / 3 + 0.5
        rod(M["blackmetal"], (0.12 * math.cos(t), 0.12 * math.sin(t), 0.54), (0.16 * math.cos(t), 0.16 * math.sin(t), 0.0), 0.008, a)


def lamp(a):
    for i in range(3):
        t = 2 * math.pi * i / 3
        rod(M["walnut"], (0, 0, 1.25), (0.28 * math.cos(t), 0.28 * math.sin(t), 0.0), 0.014, a)
    cylinder(M["shade"], (0, 0, 1.42), 0.22, 0.3, a, 48, r2=0.18)
    li = bpy.data.lights.new("Lamp", "POINT")
    li.energy, li.color, li.shadow_soft_size = 45, (1.0, 0.84, 0.64), 0.12
    lo = bpy.data.objects.new("Lamp", li)
    scene.collection.objects.link(lo)
    lo.parent = a
    lo.location = (0, 0, 1.38)


def plant(a, seed):
    cylinder(M["terracotta"], (0, 0, 0.21), 0.2, 0.42, a, 40, r2=0.25, bevel=0.01)
    rnd = random.Random(seed)
    bm = bmesh.new()
    leaf = [(0, 0), (0.03, 0.06), (0.05, 0.14), (0.045, 0.22), (0.02, 0.29), (0, 0.32),
            (-0.02, 0.29), (-0.045, 0.22), (-0.05, 0.14), (-0.03, 0.06)]
    for i in range(46):
        h = 0.45 + rnd.random() * 0.95
        yaw = rnd.random() * 2 * math.pi
        pitch = math.radians(rnd.uniform(25, 75))
        size = rnd.uniform(0.8, 1.35)
        base = Vector((rnd.uniform(-0.05, 0.05), rnd.uniform(-0.05, 0.05), h))
        mat = Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(pitch - math.pi / 2, 3, "X")
        vs = []
        for k, (u, v) in enumerate(leaf):
            curl = -0.25 * (v / 0.32) ** 2
            p = mat @ Vector((u * size, v * size, curl * v * size))
            vs.append(bm.verts.new(base + p))
        bm.faces.new(vs)
        stem_top = bm.verts.new(base)
        bm.verts.new(Vector((0, 0, 0.42)))
    me = bpy.data.meshes.new("Leaves")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("Leaves", me)
    scene.collection.objects.link(ob)
    me.materials.append(M["leaf"] if seed % 2 else M["leaf2"])
    ob.parent = a
    for i in range(5):
        t = 2 * math.pi * i / 5
        rod(M["bark"], (0, 0, 0.4), (0.06 * math.cos(t), 0.06 * math.sin(t), 0.7 + 0.12 * i), 0.008, a, 6)


def bench(a):
    for sx in (-1.35, 1.35):
        for sy in (-0.16, 0.16):
            rod(M["blackmetal"], (sx, sy, 0.0), (sx, sy, 0.34), 0.015, a, 8)
    cube(M["oak"], (0, 0, 0.36), (3.0, 0.44, 0.04), a, bevel=0.01)
    cube(M["linen"], (0, 0, 0.42), (2.9, 0.42, 0.08), a, bevel=0.035, segments=4)


def chair(a):
    bm = bmesh.new()
    prof = [(-0.2, 0.46), (-0.05, 0.45), (0.12, 0.46), (0.2, 0.52), (0.22, 0.62), (0.24, 0.8), (0.25, 0.86)]
    w = 0.23
    rows = []
    for yy, zz in prof:
        rows.append((bm.verts.new((-w, yy, zz)), bm.verts.new((w, yy, zz))))
    for (a0, b0), (a1, b1) in zip(rows[:-1], rows[1:]):
        bm.faces.new((a0, b0, b1, a1))
    me = bpy.data.meshes.new("Shell")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("Shell", me)
    scene.collection.objects.link(ob)
    me.materials.append(M["shell"])
    sol = ob.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.012
    sub = ob.modifiers.new("Smooth", "SUBSURF")
    sub.levels = 1
    sub.render_levels = 2
    ob.parent = a
    for sx in (-0.19, 0.19):
        for sy in (-0.17, 0.17):
            rod(M["blackmetal"], (sx * 0.85, sy * 0.85, 0.45), (sx, sy, 0.0), 0.009, a, 8)


def stool(a):
    cylinder(M["oak"], (0, 0, 0.45), 0.18, 0.04, a, 40, bevel=0.008)
    for i in range(3):
        t = 2 * math.pi * i / 3
        rod(M["oak"], (0.1 * math.cos(t), 0.1 * math.sin(t), 0.44), (0.16 * math.cos(t), 0.16 * math.sin(t), 0.0), 0.016, a)


def screen(a):
    cube(M["bezel"], (0, 0.02, 1.95), (3.7, 0.05, 2.1), a, bevel=0.01)
    cube(M["screen"], (0, -0.006, 1.95), (3.6, 0.01, 2.0), a)


def lectern(a):
    cube(M["walnut"], (0, 0, 0.5), (0.5, 0.38, 1.0), a, bevel=0.01)
    cube(M["walnut"], (0, -0.02, 1.04), (0.56, 0.46, 0.04), a, bevel=0.008, tilt_x=12)


# ---------- people (metaballs; one family per material) ----------
_person_count = [0]


def person(a, pose="stand", seat=0.44):
    idx = _person_count[0]
    _person_count[0] += 1
    rnd = random.Random(idx * 7 + 3)
    k = 1.0 + rnd.uniform(-0.05, 0.05)                       # height variation

    def fam(key, mat):
        mb = bpy.data.metaballs.new("P%d%s" % (idx, key))
        mb.resolution = 0.025
        mb.render_resolution = 0.012
        mb.threshold = 0.6
        ob = bpy.data.objects.new("P%d%s" % (idx, key), mb)
        scene.collection.objects.link(ob)
        ob.parent = a
        mb.materials.append(mat)
        return mb

    def cap(mb, p, q, r):
        p, q = Vector(p) * 1.0, Vector(q) * 1.0
        d = q - p
        el = mb.elements.new(type="CAPSULE")
        el.co = (p + q) / 2
        el.radius = r / 0.67
        el.size_x = d.length / 2
        el.rotation = Vector((1, 0, 0)).rotation_difference(d.normalized())

    def ball(mb, c, r):
        el = mb.elements.new(type="BALL")
        el.co = c
        el.radius = r / 0.67

    skin = fam("skin", M["skin"][idx % len(M["skin"])])
    top = fam("top", M["top"][idx % len(M["top"])])
    bot = fam("bot", M["bottom"][(idx * 2 + 1) % len(M["bottom"])])
    shoe = fam("shoe", M["shoes"])

    if pose == "stand":
        hip, sh, neck, head = 0.93 * k, 1.40 * k, 1.50 * k, 1.63 * k
        for s in (-1, 1):
            cap(bot, (s * 0.1, 0.0, hip), (s * 0.1, 0.02, 0.52 * k), 0.075)
            cap(bot, (s * 0.1, 0.02, 0.52 * k), (s * 0.1, 0.0, 0.1), 0.055)
            cap(shoe, (s * 0.1, 0.04, 0.05), (s * 0.1, -0.12, 0.04), 0.045)
            cap(top, (s * 0.19, 0.0, sh), (s * 0.24, 0.02, 1.13 * k), 0.048)
            cap(top, (s * 0.24, 0.02, 1.13 * k), (s * 0.25, -0.04, 0.9 * k), 0.04)
            ball(skin, (s * 0.25, -0.05, 0.84 * k), 0.045)
        cap(bot, (-0.1, 0.0, hip + 0.03), (0.1, 0.0, hip + 0.03), 0.1)
        base = Vector((0, 0, 0))
    else:
        s0 = seat
        hip = s0 + 0.1
        sh, neck, head = hip + 0.47 * k, hip + 0.57 * k, hip + 0.7 * k
        for s in (-1, 1):
            cap(bot, (s * 0.1, 0.1, hip), (s * 0.11, -0.32, hip + 0.02), 0.08)
            cap(bot, (s * 0.11, -0.32, hip + 0.02), (s * 0.11, -0.38, 0.1), 0.055)
            cap(shoe, (s * 0.11, -0.36, 0.05), (s * 0.11, -0.52, 0.04), 0.045)
            cap(top, (s * 0.19, 0.06, sh), (s * 0.23, -0.02, sh - 0.27), 0.048)
            cap(top, (s * 0.23, -0.02, sh - 0.27), (s * 0.16, -0.27, hip + 0.1), 0.04)
            ball(skin, (s * 0.13, -0.31, hip + 0.1), 0.045)
        cap(bot, (-0.1, 0.1, hip + 0.02), (0.1, 0.1, hip + 0.02), 0.1)
    lean = 0.0 if pose == "stand" else 0.06
    cap(top, (0, lean * 0.5, hip + 0.1), (0, lean, sh - 0.06), 0.13)
    cap(top, (-0.15, lean, sh - 0.02), (0.15, lean, sh - 0.02), 0.07)
    cap(skin, (0, lean, sh), (0, lean - 0.01, neck), 0.045)
    ball(skin, (0, lean - 0.01, head), 0.1)
    cap(skin, (0, lean - 0.01, head - 0.06), (0, lean - 0.03, head + 0.03), 0.085)
    hair = fam("hair", M["hair"][idx % len(M["hair"])])
    long_hair = rnd.random() < 0.4
    ball(hair, (0, lean + 0.025, head + 0.035), 0.103)
    if long_hair:
        cap(hair, (0, lean + 0.06, head + 0.02), (0, lean + 0.07, head - 0.16), 0.08)


# ---------- people: scanned-texture avatars (Microsoft Rocketbox, MIT licence) ----------
import os
PEOPLE_DIR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "people"))
AVATARS = sorted(d for d in os.listdir(PEOPLE_DIR)) if os.path.isdir(PEOPLE_DIR) else []
_avatar_mats = {}

# limb directions in Biped armature space: x forward, y to the figure's left, z up
POSES = {
    "stand": {
        "Bip01 L UpperArm": ("Bip01 L Forearm", (0.06, 0.2, -1)), "Bip01 R UpperArm": ("Bip01 R Forearm", (0.06, -0.2, -1)),
        "Bip01 L Forearm": ("Bip01 L Hand", (0.3, 0.08, -1)), "Bip01 R Forearm": ("Bip01 R Hand", (0.3, -0.08, -1)),
    },
    "sit": {
        "Bip01 Spine": ("Bip01 Spine1", (-0.12, 0, 1)),
        "Bip01 L Thigh": ("Bip01 L Calf", (1, 0.1, -0.06)), "Bip01 R Thigh": ("Bip01 R Calf", (1, -0.1, -0.06)),
        "Bip01 L Calf": ("Bip01 L Foot", (0.1, 0.02, -1)), "Bip01 R Calf": ("Bip01 R Foot", (0.1, -0.02, -1)),
        "Bip01 L UpperArm": ("Bip01 L Forearm", (0.35, 0.22, -1)), "Bip01 R UpperArm": ("Bip01 R Forearm", (0.35, -0.22, -1)),
        "Bip01 L Forearm": ("Bip01 L Hand", (0.75, -0.05, -0.65)), "Bip01 R Forearm": ("Bip01 R Hand", (0.75, 0.05, -0.65)),
    },
}


def _tex_node(nt, path, non_color=False):
    n = nt.nodes.new("ShaderNodeTexImage")
    n.image = bpy.data.images.load(path, check_existing=True)
    if non_color:
        n.image.colorspace_settings.name = "Non-Color"
    return n


def _avatar_material(avatar, code, part):
    key = (avatar, part)
    if key in _avatar_mats:
        return _avatar_mats[key]
    d = os.path.join(PEOPLE_DIR, avatar)
    mat = bpy.data.materials.new("%s %s" % (avatar, part))
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    if part == "opacity":
        path = os.path.join(d, code + "_opacity_color.png")
        if os.path.isfile(path):
            t = _tex_node(nt, path)
            nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
            nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
        else:
            bsdf.inputs["Alpha"].default_value = 0.0
        bsdf.inputs["Roughness"].default_value = 0.6
        for attr, val in (("surface_render_method", "DITHERED"), ("blend_method", "HASHED")):
            try:
                setattr(mat, attr, val)
            except Exception:
                pass
    else:
        t = _tex_node(nt, os.path.join(d, "%s_%s_color.jpg" % (code, part)))
        nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
        npath = os.path.join(d, "%s_%s_normal.jpg" % (code, part))
        if os.path.isfile(npath):
            nn = _tex_node(nt, npath, non_color=True)
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nm.inputs["Strength"].default_value = 0.8
            nt.links.new(nn.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
        bsdf.inputs["Roughness"].default_value = 0.55 if part == "head" else 0.75
        if "Subsurface Weight" in bsdf.inputs and part == "head":
            bsdf.inputs["Subsurface Weight"].default_value = 0.08
    _avatar_mats[key] = mat
    return mat


def real_person(a, pose, seat, idx):
    """Import one avatar, pose it, and stand it on the anchor (facing local -y) or seat it at seat height."""
    avatar = AVATARS[idx % len(AVATARS)]
    fbx = os.path.join(PEOPLE_DIR, avatar, avatar + ".fbx")
    before = set(scene.objects)
    try:
        bpy.ops.import_scene.fbx(filepath=fbx, use_anim=False)
    except TypeError:
        bpy.ops.import_scene.fbx(filepath=fbx)
    new = [o for o in scene.objects if o not in before]
    for o in new:                    # the FBX carries a keyed transform that would undo the placement at render time
        o.animation_data_clear()
    arm = next(o for o in new if o.type == "ARMATURE")
    meshes = [o for o in new if o.type == "MESH"]
    for me in meshes:
        for slot in me.material_slots:
            if slot.material is None:
                continue
            base = slot.material.name.split(".")[0]                  # e.g. m002_body
            code, part = base.split("_")[0], base.split("_")[-1]
            if part in ("body", "head", "opacity"):
                slot.material = _avatar_material(avatar, code, part)
    # pose: aim each limb at a target direction, parents first
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    for bname, (cname, target) in POSES["sit" if pose == "sit" else "stand"].items():
        if bname not in arm.pose.bones or cname not in arm.pose.bones:
            continue
        pb, pc = arm.pose.bones[bname], arm.pose.bones[cname]
        cur = pc.head - pb.head
        if cur.length < 1e-6:
            continue
        q = cur.normalized().rotation_difference(Vector(target).normalized())
        h = pb.head.copy()
        pb.matrix = Matrix.Translation(h) @ q.to_matrix().to_4x4() @ Matrix.Translation(-h) @ pb.matrix
        bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode="OBJECT")
    # face local -y: rotate the armature about world z
    fw = arm.matrix_world.to_3x3() @ Vector((1, 0, 0))
    fw.z = 0
    ang = math.atan2(-1, 0) - math.atan2(fw.y, fw.x)
    arm.matrix_world = Matrix.Rotation(ang, 4, "Z") @ arm.matrix_world
    bpy.context.view_layer.update()
    pelvis = arm.matrix_world @ arm.pose.bones["Bip01 Pelvis"].head
    if pose == "sit":
        target = Vector((0.0, 0.06, seat + 0.08))
    else:
        dg = bpy.context.evaluated_depsgraph_get()
        zmin = 1e9
        for me in meshes:
            ev = me.evaluated_get(dg)
            mesh = ev.to_mesh()
            mw = ev.matrix_world
            for v in mesh.vertices:
                zmin = min(zmin, (mw @ v.co).z)
            ev.to_mesh_clear()
        target = Vector((0.0, 0.0, pelvis.z - zmin))
    arm.matrix_world = Matrix.Translation(target - pelvis) @ arm.matrix_world
    bpy.context.view_layer.update()
    mw = arm.matrix_world.copy()
    arm.parent = a
    arm.matrix_parent_inverse = Matrix.Identity(4)
    arm.matrix_basis = mw
    for o in new:
        if o.type == "EMPTY":
            o.hide_render = True
    return arm


# ---------- outdoor ----------
def tree(x, y, h, seed):
    rnd = random.Random(seed)
    a = anchor("Tree", x, y, rnd.uniform(0, 360))
    rod(M["bark"], (0, 0, 0), (0.1, 0.05, h * 0.6), 0.12, a, 12)
    tex = bpy.data.textures.get("crown") or bpy.data.textures.new("crown", "CLOUDS")
    tex.noise_scale = 0.45
    for i in range(6):
        r = rnd.uniform(0.9, 1.5) * h / 6.0
        c = (rnd.uniform(-0.8, 0.8) * h / 6, rnd.uniform(-0.8, 0.8) * h / 6, h * rnd.uniform(0.6, 0.9))
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=r, location=c)
        ob = bpy.context.object
        dmod = ob.modifiers.new("Displace", "DISPLACE")
        dmod.texture = tex
        dmod.strength = r * 0.35
        ob.data.materials.append(M["tree"])
        bpy.ops.object.shade_smooth()
        ob.parent = a


def cafe(a):
    """Round cafe table on one pedestal, top at 0.74 m."""
    cylinder(M["oak"], (0, 0, 0.74), 0.38, 0.03, a, 64, bevel=0.006)
    rod(M["blackmetal"], (0, 0, 0.0), (0, 0, 0.72), 0.03, a, 16)
    cylinder(M["blackmetal"], (0, 0, 0.012), 0.24, 0.024, a, 48, bevel=0.004)


def barstool(a):
    cylinder(M["oak"], (0, 0, 0.76), 0.19, 0.045, a, 40, bevel=0.01)
    for i in range(4):
        t = 2 * math.pi * i / 4 + math.pi / 4
        rod(M["blackmetal"], (0.11 * math.cos(t), 0.11 * math.sin(t), 0.74), (0.19 * math.cos(t), 0.19 * math.sin(t), 0.0), 0.012, a, 8)
    cylinder(M["blackmetal"], (0, 0, 0.3), 0.165, 0.012, a, 40)


def counter(a):
    """Bar counter 3.6 m long along local x, front to local -y, 1.05 m high."""
    cube(M["walnut"], (0, 0.03, 0.5), (3.6, 0.5, 1.0), a, bevel=0.01)
    cube(M["oak"], (0, -0.02, 1.03), (3.7, 0.62, 0.05), a, bevel=0.008)


def stage(a):
    """Low stage platform 4.4 x 2.2 m, 0.3 m high, front to local -y."""
    cube(M["walnut"], (0, 0, 0.14), (4.4, 2.2, 0.28), a, bevel=0.01)
    cube(M["oak"], (0, 0, 0.29), (4.44, 2.24, 0.03), a, bevel=0.006)


def worktable(a):
    """Long shared work table 3.0 x 0.9 m along local x, top at 0.74 m, two trestle legs."""
    cube(M["oak"], (0, 0, 0.735), (3.0, 0.9, 0.03), a, bevel=0.006)
    for sx in (-1.3, 1.3):
        cube(M["blackmetal"], (sx, 0, 0.36), (0.05, 0.75, 0.72), a)
        cube(M["blackmetal"], (sx, 0, 0.015), (0.06, 0.8, 0.03), a)


def display(a):
    """Free-standing screen 2.6 x 1.5 m on two legs, front to local -y, panel from 1.0 to 2.5 m."""
    cube(M["bezel"], (0, 0.02, 1.75), (2.64, 0.05, 1.54), a, bevel=0.01)
    cube(M["screen"], (0, -0.006, 1.75), (2.56, 0.01, 1.46), a)
    for sx in (-1.0, 1.0):
        cube(M["blackmetal"], (sx, 0.04, 0.5), (0.05, 0.04, 1.0), a)
        cube(M["blackmetal"], (sx, 0.04, 0.015), (0.08, 0.6, 0.03), a)


BUILDERS = {"sofa": sofa, "armchair": armchair, "coffee": coffee, "side": side, "lamp": lamp,
            "bench": bench, "chair": chair, "stool": stool, "screen": screen, "lectern": lectern,
            "cafe": cafe, "barstool": barstool, "counter": counter, "stage": stage,
            "worktable": worktable, "display": display}


def build(item, index):
    a = anchor(item["kind"], item["x"], item["y"], item["rot"], item.get("z", 0.0))   # z: standing on a stage
    k = item["kind"]
    if k in BUILDERS:
        BUILDERS[k](a)
    elif k == "plant":
        plant(a, index)
    elif k == "person":
        if AVATARS:
            idx = _person_count[0]
            _person_count[0] += 1
            real_person(a, item.get("pose", "stand"), item.get("seat", 0.44), idx)
        else:
            person(a, item.get("pose", "stand"), item.get("seat", 0.44))
    return a
