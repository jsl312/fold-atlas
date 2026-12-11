"""Fold Atlas - scenario walkthrough: Yoshimura elements vs the general product.

Builds a scenario space from its layout file and renders it with EEVEE:
  04_patterns/lounge_layout.json        lounge, partitions (general product: flat 30 mm panels)
  04_patterns/canopy_hall_layout.json   canopy hall, ceiling canopies (general product: fabric sails)
The two variants share everything (room, furniture, colours, lights, camera path); only the
elements differ. A straight partition runs between the same two end points as its curved
counterpart, with the same height, colour, floor shoe and top cap. A fabric sail covers the same
plan as its Yoshimura canopy and hangs its four corners at the same edge height.

Run:
  blender -b -P lounge.py -- <layout.json> <folded|straight> <stills|anim|flex> <output_dir>

  stills  six frames along the walkthrough, for checking
  anim    the full walkthrough as a JPEG sequence in <output_dir>/<variant>/
  flex    the event-zone partitions folding open and closed (folded variant only)

The straight variant is the general product.
"""
import bpy, bmesh, json, math, os, sys
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
LAYOUT, VARIANT, MODE, OUT = argv[0], argv[1], argv[2], argv[3]
assert VARIANT in ("folded", "straight") and MODE in ("stills", "anim", "flex")
os.makedirs(OUT, exist_ok=True)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "revit", "FoldAtlas.extension", "lib")))
import foldatlas_core as core            # the same geometry code the Revit buttons use

with open(LAYOUT, encoding="utf-8") as f:
    L = json.load(f)
ROOM, PAL, TYPES = L["room"], L["palette"], L["types"]
W_, D_, H_ = ROOM["w"], ROOM["d"], ROOM["h"]
FELT_T, STRAIGHT_T = 0.012, 0.03
SHOE, CAP = (0.05, 0.03), (0.02, 0.012)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
sys.path.insert(0, HERE)
import lounge_assets as A                # furniture, people, glass, outdoor props
A.setup(scene)


# ---------- materials ----------
def lin(hexs):
    h = hexs.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def material(name, color, rough=0.8, metallic=0.0, sheen=0.0, bump=0.0, bump_scale=600.0, emit=0.0):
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
    if emit > 0:
        setin("Emission Color", (*col, 1.0))
        setin("Emission Strength", emit)
    if bump > 0:
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = bump_scale
        bmp = nt.nodes.new("ShaderNodeBump")
        bmp.inputs["Strength"].default_value = bump
        bmp.inputs["Distance"].default_value = 0.002
        nt.links.new(noise.outputs["Fac"], bmp.inputs["Height"])
        nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def floor_material():
    mat = material("Oak floor", PAL["floor"], rough=0.38)
    nt = mat.node_tree
    bsdf = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    coord = nt.nodes.new("ShaderNodeTexCoord")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.37
    base = lin(PAL["floor"])
    brick.inputs["Color1"].default_value = (*base, 1)
    brick.inputs["Color2"].default_value = (base[0] * 0.82, base[1] * 0.8, base[2] * 0.78, 1)
    brick.inputs["Mortar"].default_value = (base[0] * 0.45, base[1] * 0.42, base[2] * 0.4, 1)
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Mortar Size"].default_value = 0.002
    brick.inputs["Brick Width"].default_value = 1.4
    brick.inputs["Row Height"].default_value = 0.19
    nt.links.new(coord.outputs["Object"], brick.inputs["Vector"])
    nt.links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


M = {
    "floor": floor_material(),
    "wall": material("Wall", PAL["wall"], 0.9),
    "ceiling": material("Ceiling", PAL["ceiling"], 0.9),
    "lightpanel": material("Light panel", "#FFF4E2", 0.5, emit=6.0),
    "shoe": material("Shoe", PAL["shoe"], 0.4, metallic=1.0),
    "cap": material("Cap", "#BFC1C3", 0.3, metallic=1.0),
    "sofa": material("Sofa", PAL["sofa"], 0.95, sheen=0.3, bump=0.15, bump_scale=300),
    "chair": material("Armchair", PAL["chair"], 0.95, sheen=0.3, bump=0.15, bump_scale=300),
    "wood": material("Wood", PAL["wood"], 0.45),
    "plant": material("Plant", PAL["plant"], 0.7, bump=0.6, bump_scale=40),
    "pot": material("Pot", "#B9A890", 0.7),
    "screen": material("Screen", "#3A5068", 0.3, emit=1.6),
    "shade": material("Lamp shade", "#FFE2B8", 0.6, emit=1.5),
    "person": material("Person", PAL["person"], 0.85),
}
FELT = {k: material("Felt " + k, t["color"], 0.95, sheen=0.25, bump=0.25) for k, t in TYPES.items()}


# ---------- mesh helpers ----------
def mesh_object(name, verts, faces, mats, face_mats=None, loc=(0, 0, 0), rot_deg=0.0):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if face_mats:
        for poly, mi in zip(me.polygons, face_mats):
            poly.material_index = mi
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (0, 0, math.radians(rot_deg))
    return ob


def add_prism(verts, faces, poly, nrm, lo, hi):
    i0, k = len(verts), len(poly)
    verts += [v + nrm * hi for v in poly] + [v + nrm * lo for v in poly]
    faces.append(tuple(range(i0, i0 + k)))
    faces.append(tuple(range(i0 + 2 * k - 1, i0 + k - 1, -1)))
    for a in range(k):
        b = (a + 1) % k
        faces.append((i0 + a, i0 + k + a, i0 + k + b, i0 + b))
    return 2 + k


def add_bar(verts, faces, p, q, width, height, z0):
    d = (q - p)
    d.z = 0
    d.normalize()
    side = Vector((-d.y, d.x, 0)) * (width / 2)
    poly = [Vector((p.x, p.y, z0)) - side, Vector((q.x, q.y, z0)) - side,
            Vector((q.x, q.y, z0)) + side, Vector((p.x, p.y, z0)) + side]
    return add_prism(verts, faces, poly, Vector((0, 0, 1)), 0.0, height)


def box(name, mat, cx, cy, cz, sx, sy, sz, rot_deg=0.0, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(cx, cy, cz))
    ob = bpy.context.object
    ob.name = name
    ob.scale = (sx, sy, sz)
    ob.rotation_euler = (0, 0, math.radians(rot_deg))
    ob.data.materials.append(mat)
    if parent is not None:
        ob.parent = parent
    return ob


def cyl(name, mat, cx, cy, cz, r, h, verts=24, parent=None, smooth=True):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=(cx, cy, cz), vertices=verts)
    ob = bpy.context.object
    ob.name = name
    ob.data.materials.append(mat)
    if smooth and verts > 8:
        bpy.ops.object.shade_smooth()
    if parent is not None:
        ob.parent = parent
    return ob


# ---------- partitions ----------
def partition_mesh(t, arch, variant):
    """Vertices (wall coordinates: x across, y plan depth, z up), faces and material index per face."""
    G = core.build_partition({"n": t["n"], "m": t["m"], "a": t["a"], "alpha_deg": t["alpha_deg"]}, arch, 1)
    verts, faces, fm = [], [], []
    if variant == "folded":
        for p0, p1, p2, _pc in G["panels"]:
            P = [Vector(p0), Vector(p1), Vector(p2)]
            nrm = (P[1] - P[0]).cross(P[2] - P[0]).normalized()
            c = (P[0] + P[1] + P[2]) / 3
            q = [c + (v - c) * 0.996 for v in P]
            fm += [0] * add_prism(verts, faces, q, nrm, -FELT_T / 2, FELT_T / 2)
        bottom = [Vector(p) for p in G["bottom"]]
        top = [Vector(p) for p in G["top"]]
        for a, b in zip(bottom[:-1], bottom[1:]):
            fm += [1] * add_bar(verts, faces, a, b, SHOE[0], SHOE[1], 0.0)
        for a, b in zip(top[:-1], top[1:]):
            fm += [2] * add_bar(verts, faces, a, b, CAP[0], CAP[1], G["height"] - CAP[1] * 0.4)
    else:
        A, B = Vector(G["bottom"][0]), Vector(G["bottom"][-1])     # same two end points as the curve
        hgt = G["height"]
        if t.get("straight_form") == "u":
            # three panels wrapping the same width and depth as the curve: return, back, return
            back = Vector((0, G["depth"], 0))
            pts = [A, A + back, B + back, B]
        else:
            pts = [A, B]
        for a, b in zip(pts[:-1], pts[1:]):
            d = (b - a)
            d.z = 0
            d.normalize()
            nrm = Vector((-d.y, d.x, 0))
            poly = [a, b, b + Vector((0, 0, hgt)), a + Vector((0, 0, hgt))]
            fm += [0] * add_prism(verts, faces, poly, nrm, -STRAIGHT_T / 2, STRAIGHT_T / 2)
            fm += [1] * add_bar(verts, faces, a, b, SHOE[0], SHOE[1], 0.0)
            fm += [2] * add_bar(verts, faces, a, b, CAP[0], CAP[1], hgt - CAP[1] * 0.4)
    return verts, faces, fm, G


PARTS = {}
for p in L.get("partitions", []):
    t = TYPES[p["type"]]
    v, f, fm, G = partition_mesh(t, t["arch_deg"], VARIANT)
    ob = mesh_object("Partition " + p["id"], v, f, [FELT[p["type"]], M["shoe"], M["cap"]], fm,
                     loc=(p["x"], p["y"], 0.0), rot_deg=p["rot"])
    PARTS[p["id"]] = (ob, t)
    print("%s %-6s %-8s span %.2f m  height %.2f m  depth %.2f m" % (p["id"], p["type"], VARIANT, G["span"], G["height"], G["depth"]))


# ---------- canopies: Yoshimura canopy (folded) or the general product, a fabric sail (straight) ----------
WIRE = material("Stainless", "#A9ABAE", 0.25, metallic=1.0)


def wire_prism(verts, faces, p, top, r=0.0012):
    """A thin square rod from p straight up to height top (drawn a little thicker than 1.5 mm so it reads)."""
    sq = [Vector((p.x - r, p.y - r, p.z)), Vector((p.x + r, p.y - r, p.z)), Vector((p.x + r, p.y + r, p.z)), Vector((p.x - r, p.y + r, p.z))]
    return add_prism(verts, faces, sq, Vector((0, 0, 1)), 0.0, top - p.z)


def canopy_mesh(t, variant):
    """Canopy hung by its two long edges at edge_height (local: x across the span, y along the edges)."""
    verts, faces, fm = [], [], []
    G = core.build_partition({"n": t["n"], "m": t["m"], "a": t["a"], "alpha_deg": t["alpha_deg"]}, t["arch_deg"], 2)
    edge = t.get("edge_height", ROOM.get("canopy_edge", 4.15))
    if variant == "folded":
        T = t.get("thickness", 0.009)
        for n, pts, _pc in core.canopy_frames(G, T, edge, shrink=0.996):
            fm += [0] * add_prism(verts, faces, [Vector(q) for q in pts], Vector(n), 0.0, T)
        for _j, p, _u in core.canopy_hangers(G, {"m": t["m"]}, T, edge):
            fm += [1] * wire_prism(verts, faces, Vector(p), H_)
    else:
        g = dict(L.get("general_canopy", {}), **t.get("general", {}))
        W, Lg = G["span"], G["height"]                         # same plan coverage as the folded canopy
        nu, nv = 28, 18
        idx = {}
        for i in range(nu + 1):
            for j in range(nv + 1):
                u, v = i / nu, j / nv
                x =(u - 0.5) * W * (1.0 - g["inset"] * math.sin(math.pi * v))
                y = (v - 0.5) * Lg * (1.0 - g["inset"] * math.sin(math.pi * u))
                z = edge - g["sag"] * (0.5 * math.sin(math.pi * u) + 0.5 * math.sin(math.pi * v))
                idx[i, j] = len(verts)
                verts.append(Vector((x, y, z)))
        verts +=[v + Vector((0, 0, 0.002)) for v in list(verts)]   # 2 mm fabric: a second skin just above
        base = (nu + 1) * (nv + 1)
        for i in range(nu):
            for j in range(nv):
                a, b, cc, d = idx[i, j], idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]
                faces.append((a, b, cc, d)); fm.append(0)
                faces.append((d + base, cc + base, b + base, a + base)); fm.append(0)
        for i, j in ((0, 0), (nu, 0), (nu, nv), (0, nv)):
            fm += [1] * wire_prism(verts, faces, verts[idx[i, j]], H_)
    return verts, faces, fm, G


CANOPY_MAT = {}
for c in L.get("canopies", []):
    t = TYPES[c["type"]]
    v, f, fm, G = canopy_mesh(t, VARIANT)
    if c["type"] not in CANOPY_MAT:
        CANOPY_MAT[c["type"]] = FELT[c["type"]] if VARIANT == "folded" else \
            material("Sail " + c["type"], t["color"], 0.8, sheen=0.4, bump=0.05)
    mesh_object("Canopy " + c["id"], v, f, [CANOPY_MAT[c["type"]], WIRE], fm, loc=(c["x"], c["y"], 0.0), rot_deg=c["rot"])
    print("%s canopy %-6s %-8s span %.2f m  length %.2f m  lowest %.2f m" % (
        c["id"], c["type"], VARIANT, G["span"], G["height"], t.get("edge_height", ROOM.get("canopy_edge", 4.15)) - G["depth"]))


# ---------- pendants: Kresling pendant (folded) or the general product, a fabric drum (straight) ----------
# Same geometry as 05_models/blender/pendant.py: the build's z = 0 ring is the top ring, world z = top - z,
# so the bottom layers close first. The drum has the same diameter and is hung at the same length as the
# Kresling's current stage (its cord is fixed there).
RING_H, RING_T, CREASE_R, WIRE_R = 0.015, 0.003, 0.0007, 0.0011
NIGHT = L.get("lighting") == "night"      # evening scene: dark sky, dimmed ceiling panels, pendants carry the light
BULB_W, LED_EMIT = (120.0, 30.0) if NIGHT else (45.0, 14.0)


def translucent(name, base, glow, fac=0.42, emit=0.0):
    """Thin lit shade. emit stands in for the LED light passing through the sheet (the bulbs cast no
    shadows, so the sheet cannot be lit from inside only); both shades get the same value."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    out = next(nd for nd in nt.nodes if nd.type == "OUTPUT_MATERIAL")
    b = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*lin(base), 1.0)
    b.inputs["Roughness"].default_value = 0.45
    tr = nt.nodes.new("ShaderNodeBsdfTranslucent")
    tr.inputs["Color"].default_value = (*lin(glow), 1.0)
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = fac
    nt.links.new(b.outputs["BSDF"], mix.inputs[1])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[2])
    surf = mix.outputs["Shader"]
    if emit > 0:
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (*lin(glow), 1.0)
        em.inputs["Strength"].default_value = emit
        add = nt.nodes.new("ShaderNodeAddShader")
        nt.links.new(surf, add.inputs[0])
        nt.links.new(em.outputs["Emission"], add.inputs[1])
        surf = add.outputs["Shader"]
    nt.links.new(surf, out.inputs["Surface"])
    try:
        mat.use_backface_culling = False
    except Exception:
        pass
    return mat


if L.get("pendants"):
    GLOW = 0.3 if NIGHT else 0.0          # low, so the room light still models the twisted facets
    PM = {"pp": translucent("PP sheet", "#E4DBC8", "#FFC98A", emit=GLOW),
          "fabric": translucent("Drum fabric", "#E4DBC8", "#FFC98A", 0.5, emit=GLOW),
          "score": material("Score", "#B3AA9E", 0.5),
          "alu": material("Aluminium", "#CED0D2", 0.42, metallic=1.0),
          "housing": material("Housing", "#1B1B1D", 0.45),
          "led": material("LED", "#FFDCA8", 0.5, emit=LED_EMIT)}


def ring_band(verts, faces, pts, zc, h, t):
    n = len(pts)
    c = sum(pts, Vector()) / n
    s_in = 1.0 - t / (pts[0] - c).length - 0.003
    i0 = len(verts)
    for s in (0.997, s_in):
        for dz in (-h / 2, h / 2):
            for p in pts:
                q = c + (p - c) * s
                verts.append(Vector((q.x, q.y, zc + dz)))
    B = lambda blk, i: i0 + blk * n + (i % n)
    for i in range(n):
        faces += [(B(0, i), B(0, i + 1), B(1, i + 1), B(1, i)), (B(2, i), B(3, i), B(3, i + 1), B(2, i + 1)),
                  (B(1, i), B(1, i + 1), B(3, i + 1), B(3, i)), (B(0, i), B(2, i), B(2, i + 1), B(0, i + 1))]


def rod(verts, faces, p, q, r, sides=6):
    ax = q - p
    if ax.length < 1e-9:
        return 0
    d = ax.normalized()
    u = d.orthogonal().normalized()
    v = d.cross(u)
    ring = [p + (u * math.cos(2 * math.pi * i / sides) + v * math.sin(2 * math.pi * i / sides)) * r for i in range(sides)]
    return add_prism(verts, faces, ring, d, 0.0, ax.length)


def disc(verts, faces, centre, r, z0, z1, sides=32):
    ring = [Vector((centre.x + r * math.cos(2 * math.pi * i / sides), centre.y + r * math.sin(2 * math.pi * i / sides), z0)) for i in range(sides)]
    return add_prism(verts, faces, ring, Vector((0, 0, 1)), 0.0, z1 - z0)


def hang_pendant(p, t, variant):
    """Build one pendant in world coordinates. Returns the lowest point."""
    d = core.kresling_design(t)
    n, Ly, R, top = d["n"], d["layers"], d["R"], t["top_height"]
    ox, oy = p["x"], p["y"]
    name = "Pendant " + p["id"]
    hv, hf, ev, ef, wv, wf = [], [], [], [], [], []
    if variant == "folded":
        G = core.build_kresling(t, 100.0 * p["closed"] / Ly)
        z, th = [0.0], [0.0]
        for l in range(Ly):
            h, ph = core.kresling_layer_state(d, G["layer_f"][l])
            z.append(z[-1] + h)
            th.append(th[-1] + ph)
        W = lambda q: Vector((q[0] + ox, q[1] + oy, top - q[2]))
        V = lambda k, i: W((R * math.cos(2 * math.pi * i / n + th[k]), R * math.sin(2 * math.pi * i / n + th[k]), z[k]))
        sv, sf = [], []
        for p0, p1, p2, _ in G["panels"]:
            i0 = len(sv)
            sv += [W(p0), W(p1), W(p2)]
            sf.append((i0, i0 + 1, i0 + 2))
        mesh_object(name + " skin", sv, sf, [PM["pp"]])
        cv, cf = [], []
        for a, b, kind in G["creases"]:
            if kind in ("side", "diag"):
                rod(cv, cf, W(a), W(b), CREASE_R)
        mesh_object(name + " creases", cv, cf, [PM["score"]])
        rv, rf = [], []
        for k in range(Ly + 1):
            pts = [V(k, i) for i in range(n)]
            ring_band(rv, rf, pts, pts[0].z, RING_H, RING_T)
        mesh_object(name + " rings", rv, rf, [PM["alu"]])
        corners = [V(0, i) for i in range(0, n, 2)]
        low = top - z[-1]
    else:
        c = p["closed"]                                          # the drum is hung at the same length as the Kresling
        low = top - (c * d["h0"] + (Ly - c) * d["h1"])
        r = R                                                    # same diameter
        sv, sf = [], []
        k = 48
        for j, zz in enumerate((low, top)):
            for i in range(k):
                a = 2 * math.pi * i / k
                sv.append(Vector((ox + r * math.cos(a), oy + r * math.sin(a), zz)))
        for i in range(k):
            sf.append((i, (i + 1) % k, k + (i + 1) % k, k + i))
        mesh_object(name + " drum", sv, sf, [PM["fabric"]])
        rv, rf = [], []
        for zz in (low + 0.006, top - 0.006):                    # wire rings at both ends of the shade
            ring_band(rv, rf, [Vector((ox + r * math.cos(2 * math.pi * i / k), oy + r * math.sin(2 * math.pi * i / k), zz)) for i in range(k)], zz, 0.012, 0.003)
        mesh_object(name + " frame", rv, rf, [PM["alu"]])
        corners = [Vector((ox + r * 0.96 * math.cos(2 * math.pi * i / 3), oy + r * 0.96 * math.sin(2 * math.pi * i / 3), top)) for i in range(3)]
    pc = Vector((ox, oy, top))
    plate = [Vector((ox + R * 0.985 * math.cos(2 * math.pi * i / 24), oy + R * 0.985 * math.sin(2 * math.pi * i / 24), top)) for i in range(24)]
    add_prism(hv, hf, plate, Vector((0, 0, 1)), RING_H / 2, RING_H / 2 + 0.003)
    disc(hv, hf, pc, 0.075, top + RING_H / 2 - 0.045, top + RING_H / 2, 32)
    mesh_object(name + " housing", hv, hf, [PM["housing"]])
    disc(ev, ef, pc, 0.068, top + RING_H / 2 - 0.047, top + RING_H / 2 - 0.045, 32)
    mesh_object(name + " led", ev, ef, [PM["led"]])
    for c in corners:
        q = pc + (c - pc) * 0.96
        q.z = top + RING_H / 2
        rod(wv, wf, q, Vector((q.x, q.y, H_)), WIRE_R)
    disc(wv, wf, Vector((ox, oy, H_)), 0.06, H_ - 0.025, H_, 32)
    mesh_object(name + " wires", wv, wf, [WIRE])
    # the LED faces down through the open bottom: a wide spot from the LED, no shadow
    # (21 shadowed lamps overflow EEVEE's shadow pool). The shade's own glow is the emission above.
    li = bpy.data.lights.new(name + " bulb", "SPOT")
    li.energy = BULB_W * (R / 0.3) ** 2
    li.spot_size = math.radians(100)
    li.spot_blend = 0.6
    li.shadow_soft_size = 0.06
    li.color = (1.0, 0.83, 0.6)
    li.use_shadow = False
    lo = bpy.data.objects.new(name + " bulb", li)
    scene.collection.objects.link(lo)
    lo.location = (ox, oy, top - 0.05)          # spot lamps point down -Z by default
    return low


for p in L.get("pendants", []):
    low = hang_pendant(p, TYPES[p["type"]], VARIANT)
    print("%s pendant %-6s %-8s closed %d  lowest %.2f m" % (p["id"], p["type"], VARIANT, p["closed"] if VARIANT == "folded" else 0, low))


# ---------- stool tables: Kresling stool table (folded) or separate furniture at the same height (straight) ----------
# Same geometry as 05_models/blender/stool.py: build z = 0 is the top ring, world z = BASE_T + H - z, so the
# bottom layers stay closed. The scenario has modes; each mode's pieces, objects and people are built once and
# shown only in that mode's shots (hide_render keys). The straight variant also fills the storage corner.
MODE_OBJS = {}
if L.get("modes"):
    SM = {"pp": material("PP stool", "#E9E1D1", 0.42), "score": material("Score stool", "#B3AA9E", 0.5),
          "birch": material("Birch plywood", "#C9A274", 0.5), "felt": material("Top felt", "#2E2E30", 0.97, sheen=0.3),
          "steel": material("Steel black", "#232427", 0.45, metallic=0.4), "mdf": material("Plinth white", "#EEEBE4", 0.6),
          "cup": material("Cup", "#F2EFE8", 0.25)}
    VASES = [material("Glaze %d" % i, c, 0.3) for i, c in enumerate(("#B5653F", "#3F6A7A", "#D8CDB6", "#6E7B4F"))]
    ST = TYPES["stool_table"]
    STOP_H = [s["height"] for s in ST["stops"]]
    S_BASE_T, S_TOP_T, S_TOP_R, S_DISC = 0.015, 0.025, 0.22, (0.25, 0.012)


def acc_add(acc, key):
    if key not in acc:
        acc[key] = ([], [])
    return acc[key]


def kresling_unit(u, k, acc):
    d = core.kresling_design(ST)
    n, Ly, R = d["n"], d["layers"], d["R"]
    G = core.build_kresling(ST, 100.0 * (Ly - u["open"]) / Ly)
    z, th = [0.0], [0.0]
    for l in range(Ly):
        h, ph = core.kresling_layer_state(d, G["layer_f"][l])
        z.append(z[-1] + h)
        th.append(th[-1] + ph)
    ztop = S_BASE_T + z[-1]
    turn = 0.37 * k
    ct, st_ = math.cos(turn), math.sin(turn)
    ox, oy = u["x"], u["y"]
    W = lambda q: Vector((q[0] * ct - q[1] * st_ + ox, q[0] * st_ + q[1] * ct + oy, ztop - q[2]))
    V = lambda kk, i: W((R * math.cos(2 * math.pi * i / n + th[kk]), R * math.sin(2 * math.pi * i / n + th[kk]), z[kk]))
    sv, sf = acc_add(acc, "pp")
    for p0, p1, p2, _ in G["panels"]:
        i0 = len(sv)
        sv += [W(p0), W(p1), W(p2)]
        sf.append((i0, i0 + 1, i0 + 2))
    cv, cf = acc_add(acc, "score")
    for a, b, kind in G["creases"]:
        if kind in ("side", "diag"):
            rod(cv, cf, W(a), W(b), 0.0008)
    bv, bf = acc_add(acc, "birch")
    c0 = Vector((ox, oy, 0))
    for kk in range(Ly + 1):
        pts = [V(kk, i) for i in range(n)]
        zc = pts[0].z if 0 < kk < Ly else (ztop - 0.006 if kk == 0 else S_BASE_T + 0.006)
        pts = [Vector((c0.x + (p.x - c0.x) * 1.015, c0.y + (p.y - c0.y) * 1.015, zc)) for p in pts]
        ring_band(bv, bf, pts, zc, 0.012, 0.03)
    hexp = [Vector((ox, oy, ztop)) + (Vector((p.x - ox, p.y - oy, 0))).normalized() * S_TOP_R for p in (V(0, i) for i in range(n))]
    add_prism(bv, bf, hexp, Vector((0, 0, 1)), 0.0, S_TOP_T - 0.003)
    fv, ff = acc_add(acc, "felt")
    add_prism(fv, ff, [Vector((ox + (p.x - ox) * 0.985, oy + (p.y - oy) * 0.985, ztop + S_TOP_T - 0.003)) for p in hexp],
              Vector((0, 0, 1)), 0.0, 0.003)
    tv, tf = acc_add(acc, "steel")
    disc(tv, tf, c0, S_DISC[0], 0.0, S_DISC[1], 48)
    return ztop + S_TOP_T


def general_piece(kind, x, y, acc):
    """The general product at one of the four heights: stool, side table, plinth, high table."""
    c = Vector((x, y, 0))
    bv, bf = acc_add(acc, "birch")
    sv, sf = acc_add(acc, "steel")
    if kind == "stool":
        disc(bv, bf, c, 0.18, 0.42, 0.45, 32)
        for i in range(3):
            a = 2 * math.pi * i / 3
            rod(sv, sf, Vector((x + 0.1 * math.cos(a), y + 0.1 * math.sin(a), 0.42)), Vector((x + 0.16 * math.cos(a), y + 0.16 * math.sin(a), 0.0)), 0.012, 8)
        return 0.45
    if kind == "side":
        disc(bv, bf, c, 0.22, 0.625, 0.65, 32)
        disc(sv, sf, c, 0.022, 0.012, 0.625, 12)
        disc(sv, sf, c, 0.18, 0.0, 0.012, 32)
        return 0.65
    if kind == "plinth":
        mv, mf = acc_add(acc, "mdf")
        add_prism(mv, mf, [Vector((x - 0.2, y - 0.2, 0)), Vector((x + 0.2, y - 0.2, 0)), Vector((x + 0.2, y + 0.2, 0)), Vector((x - 0.2, y + 0.2, 0))],
                  Vector((0, 0, 1)), 0.0, 0.85)
        return 0.85
    disc(bv, bf, c, 0.30, 1.02, 1.05, 40)
    disc(sv, sf, c, 0.03, 0.015, 1.02, 12)
    disc(sv, sf, c, 0.25, 0.0, 0.015, 40)
    return 1.05


def table_object(kind, x, y, h, k, acc):
    if kind == "vase":
        vv, vf = acc_add(acc, "vase%d" % (k % len(VASES)))
        c = Vector((x, y, 0))
        disc(vv, vf, c, 0.085 - 0.015 * (k % 2), h, h + 0.16 + 0.04 * (k % 3), 24)
        disc(vv, vf, c, 0.045, h + 0.16 + 0.04 * (k % 3), h + 0.24 + 0.04 * (k % 3), 16)
    else:
        cv, cf = acc_add(acc, "cup")
        disc(cv, cf, Vector((x, y, 0)), 0.04, h, h + 0.09, 16)


if L.get("modes"):
    KINDS = ["stool", "side", "plinth", "high"]
    for m in L["modes"]:
        before = set(scene.objects)
        acc, tops = {}, []
        for k, u in enumerate(m["units"]):
            tops.append(kresling_unit(u, k, acc) if VARIANT == "folded" else general_piece(KINDS[u["open"]], u["x"], u["y"], acc))
        for j, ob in enumerate(m.get("objects", [])):
            u = m["units"][ob["on"]]
            table_object(ob["kind"], u["x"] + (0.06 if ob["kind"] == "cup" else 0.0), u["y"], tops[ob["on"]], j, acc)
        if VARIANT == "straight":
            for s in m.get("stored", []):
                general_piece(s["kind"], s["x"], s["y"], acc)
        for key, (v, f) in acc.items():
            mat = SM[key] if key in SM else VASES[int(key[4:])]
            mesh_object("%s %s %s" % (m["id"], VARIANT, key), v, f, [mat])
        for i, item in enumerate(m.get("people", [])):
            A.build(dict(item, kind="person"), 1000 + i)
        MODE_OBJS[m["id"]] = [o for o in scene.objects if o not in before]
        print("mode %-9s %-8s %d pieces, %d stored, %d people, %d objects" % (
            m["id"], VARIANT, len(m["units"]), len(m.get("stored", [])) if VARIANT == "straight" else 0, len(m.get("people", [])), len(MODE_OBJS[m["id"]])))


# ---------- room ----------
def slab(name, mat, x0, y0, z0, x1, y1, z1):
    ob = box(name, mat, (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2, x1 - x0, y1 - y0, z1 - z0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)   # textures in real metres
    return ob


WALLS = {   # axis the wall runs along, its length, and the thickness band across it
    "S": ("x", W_, (-0.2, 0.0)), "N": ("x", W_, (D_, D_ + 0.2)),
    "W": ("y", D_, (-0.2, 0.0)), "E": ("y", D_, (W_, W_ + 0.2)),
}


def piece(wall, name, mat, u0, u1, z0, z1, t=None):
    axis, _len, band = WALLS[wall]
    t0, t1 = t if t else band
    if axis == "x":
        return slab(name, mat, u0, t0, z0, u1, t1, z1)
    return slab(name, mat, t0, u0, z0, t1, u1, z1)


def build_wall(wall):
    axis, length, band = WALLS[wall]
    mid = (band[0] + band[1]) / 2
    ops = [(w["from"], w["to"], w["sill"], w["head"], True) for w in L.get("windows", []) if w["wall"] == wall]
    if wall == "S":
        e0, e1 = ROOM["entry"]
        ops.append((e0, e1, 0.0, ROOM.get("entry_head", 3.0), False))
    ops.sort()
    lo = -0.2 if axis == "x" else 0.0
    hi = length + 0.2 if axis == "x" else length
    u = lo
    for a, b, sill, head, glazed in ops:
        if a > u:
            piece(wall, "Wall " + wall, M["wall"], u, a, 0, H_)
        if sill > 0:
            piece(wall, "Wall sill", M["wall"], a, b, 0, sill)
        if head < H_:
            piece(wall, "Wall head", M["wall"], a, b, head, H_)
        if glazed:
            g = piece(wall, "Glass", A.M["glass"], a, b, sill, head, (mid - 0.006, mid + 0.006))
            g.visible_shadow = False                                   # let the sun through
            f = 0.05
            fb = (mid - 0.04, mid + 0.04)
            piece(wall, "Frame", A.M["mullion"], a, b, sill, sill + f, fb)
            piece(wall, "Frame", A.M["mullion"], a, b, head - f, head, fb)
            piece(wall, "Frame", A.M["mullion"], a, a + f, sill, head, fb)
            piece(wall, "Frame", A.M["mullion"], b - f, b, sill, head, fb)
            n = max(1, int(math.ceil((b - a) / 1.6)))
            for i in range(1, n):
                c = a + (b - a) * i / n
                piece(wall, "Mullion", A.M["mullion"], c - f / 2, c + f / 2, sill, head, fb)
            if head - sill > 3.0:                                      # transom on the full-height glazing
                piece(wall, "Transom", A.M["mullion"], a, b, 2.9, 2.9 + f, fb)
        u = b
    if u < hi:
        piece(wall, "Wall " + wall, M["wall"], u, hi, 0, H_)


slab("Floor", M["floor"], 0, 0, -0.1, W_, D_, 0)
slab("Ceiling", M["ceiling"], -0.2, -0.2, H_, W_ + 0.2, D_ + 0.2, H_ + 0.1)
for wname in ("S", "N", "W", "E"):
    build_wall(wname)
for i, a in enumerate(L.get("art", [])):          # framed canvases on the gallery walls
    canvas, frame = material("Canvas %d" % i, a["color"], 0.85), material("Frame %d" % i, "#1E1E20", 0.5)
    w, h, z = a["w"], a["h"], a["z"]
    if a["wall"] == "N":
        box("Art frame", frame, a["at"], D_ - 0.015, z, w + 0.06, 0.03, h + 0.06)
        box("Art", canvas, a["at"], D_ - 0.035, z, w, 0.012, h)
    elif a["wall"] == "W":
        box("Art frame", frame, 0.015, a["at"], z, 0.03, w + 0.06, h + 0.06)
        box("Art", canvas, 0.035, a["at"], z, 0.012, w, h)
    else:
        box("Art frame", frame, W_ - 0.015, a["at"], z, 0.03, w + 0.06, h + 0.06)
        box("Art", canvas, W_ - 0.035, a["at"], z, 0.012, w, h)

# outside: the garden is a photographed HDRI (Poly Haven, CC0). Only the ground right by the building is modelled:
# a terrace along the glazed west side with a hedge at its edge, which hides where the model meets the photo.
EM = (ROOM["entry"][0] + ROOM["entry"][1]) / 2
slab("Terrace", A.M["paving"], -7.0, -1.5, -0.12, -0.2, D_ + 1.5, -0.02)
slab("Plaza", A.M["paving"], EM - 6.0, -9.0, -0.12, EM + 6.0, -0.2, -0.02)
hedge = A.material("Hedge", "#3F5A2C", 0.8, sss=0.1, bump=1.2, bump_scale=45)
slab("Hedge", hedge, -7.9, -1.5, -0.02, -7.0, D_ + 1.5, 0.95)
slab("Hedge", hedge, -7.9, D_ + 1.5, -0.02, 2.0, D_ + 2.4, 0.95)
LIGHTS = L.get("ceiling_lights") or [[x, y] for x in (3.0, 9.0, 15.0, 21.0) for y in (3.0, 8.0, 13.0)]
if NIGHT:   # ceiling panels dimmed to a warm low glow so the pendants read
    bsdf = next(nd for nd in M["lightpanel"].node_tree.nodes if nd.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Emission Strength"].default_value = 0.9
for x, y in LIGHTS:
    if True:
        slab("Light panel", M["lightpanel"], x - 0.6, y - 0.6, H_ - 0.02, x + 0.6, y + 0.6, H_ - 0.005)
        li = bpy.data.lights.new("Ceiling light", "AREA")
        li.shape, li.size, li.energy, li.color = "SQUARE", 1.2, (70 if NIGHT else 180), (1.0, 0.95, 0.88)
        lo = bpy.data.objects.new("Ceiling light", li)
        scene.collection.objects.link(lo)
        lo.location = (x, y, H_ - 0.05)

# late-afternoon sun from the west-south-west, low enough to reach deep through the west glazing
SUN_AZ, SUN_EL = math.radians(200), math.radians(24)
s_dir = Vector((math.cos(SUN_EL) * math.cos(SUN_AZ), math.cos(SUN_EL) * math.sin(SUN_AZ), math.sin(SUN_EL)))
sun = bpy.data.lights.new("Sun", "SUN")
sun.energy, sun.angle, sun.color = (0.0 if NIGHT else 3.4), math.radians(1.2), (1.0, 0.93, 0.82)
so = bpy.data.objects.new("Sun", sun)
scene.collection.objects.link(so)
so.rotation_euler = (-s_dir).to_track_quat("-Z", "Y").to_euler()

world = bpy.data.worlds.new("World")
world.use_nodes = True
wn = world.node_tree
bg = next(nd for nd in wn.nodes if nd.type == "BACKGROUND")
HDRI = os.path.normpath(os.path.join(HERE, "..", "assets", "hdri", "symmetrical_garden_02_2k.hdr"))
if os.path.isfile(HDRI):
    env = wn.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(HDRI, check_existing=True)
    coord = wn.nodes.new("ShaderNodeTexCoord")
    mapping = wn.nodes.new("ShaderNodeMapping")
    mapping.inputs["Rotation"].default_value = (0, 0, math.radians(L.get("hdri_rotation_deg", 0)))
    wn.links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
    wn.links.new(mapping.outputs["Vector"], env.inputs["Vector"])
    wn.links.new(env.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.025 if NIGHT else L.get("hdri_strength", 0.8)   # night: the garden barely shows
    # the photo is what the camera sees through the glass; the room is lit by a neutral sky colour,
    # otherwise the green garden tints the white ceiling
    light_bg = wn.nodes.new("ShaderNodeBackground")
    light_bg.inputs["Color"].default_value = (*lin("#2C3650" if NIGHT else "#DCE4EE"), 1)
    light_bg.inputs["Strength"].default_value = 0.35 if NIGHT else 0.85
    path = wn.nodes.new("ShaderNodeLightPath")
    mix = wn.nodes.new("ShaderNodeMixShader")
    out = next(nd for nd in wn.nodes if nd.type == "OUTPUT_WORLD")
    wn.links.new(path.outputs["Is Camera Ray"], mix.inputs["Fac"])
    wn.links.new(light_bg.outputs["Background"], mix.inputs[1])
    wn.links.new(bg.outputs["Background"], mix.inputs[2])
    wn.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    try:
        world.sun_threshold = 1000.0            # the sun lamp gives the shadows; do not extract a second sun
    except Exception:
        pass
    print("hdri:", HDRI)
else:
    bg.inputs["Color"].default_value = (*lin("#BFD3E6"), 1)
    bg.inputs["Strength"].default_value = 0.8
scene.world = world


# ---------- furniture and people (front faces local -y, like the partitions' opening) ----------
for i, item in enumerate(L["furniture"]):
    A.build(item, i)


# ---------- render settings ----------
scene.render.engine = "BLENDER_EEVEE"
ee = scene.eevee
for attr, val in (("taa_render_samples", 32), ("use_raytracing", True), ("use_shadows", True),
                  ("use_gtao", True), ("fast_gi_method", "GLOBAL_ILLUMINATION")):
    try:
        setattr(ee, attr, val)
    except Exception:
        pass
try:
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Base Contrast"
except Exception as err:
    print("view settings:", err)
scene.view_settings.exposure = 0.0
scene.render.resolution_x, scene.render.resolution_y = 960, 540
scene.render.resolution_percentage = 100
scene.render.fps = L["camera"]["fps"]
img = scene.render.image_settings
if hasattr(img, "media_type"):
    img.media_type = "IMAGE"
img.file_format = "JPEG"
img.quality = 92


def make_camera(lens):
    cam = bpy.data.cameras.new("Walk")
    cam.lens = lens
    cam.clip_start = 0.05
    co = bpy.data.objects.new("Walk", cam)
    scene.collection.objects.link(co)
    tgt = bpy.data.objects.new("Look", None)
    scene.collection.objects.link(tgt)
    con = co.constraints.new("TRACK_TO")
    con.target = tgt
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    scene.camera = co
    return co, tgt


if MODE in ("stills", "anim"):
    C = L["camera"]
    co, tgt = make_camera(C["lens_mm"])
    fr = 1
    middles = []
    for shot in C["shots"]:                    # one keyframe per frame, eased dolly inside each shot, cut between
        n = shot["frames"]
        p0, p1 = Vector(shot["pos"][0]), Vector(shot["pos"][1])
        l0, l1 = Vector(shot["look"][0]), Vector(shot["look"][1])
        for i in range(n):
            u = i / float(n - 1)
            u = u * u * (3 - 2 * u)
            co.location = p0.lerp(p1, u)
            tgt.location = l0.lerp(l1, u)
            co.keyframe_insert("location", frame=fr)
            tgt.keyframe_insert("location", frame=fr)
            fr += 1
        middles.append(fr - n // 2)
    if MODE_OBJS:                              # each shot shows its own mode: key hide_render at every shot start
        f0 = 1
        for shot in C["shots"]:
            for mid, objs in MODE_OBJS.items():
                for ob in objs:
                    ob.hide_render = shot.get("mode") != mid
                    ob.keyframe_insert("hide_render", frame=f0)
            f0 += shot["frames"]
    scene.frame_start, scene.frame_end = 1, fr - 1
    if MODE == "stills":
        for fr in middles:
            scene.frame_set(fr)
            scene.render.filepath = os.path.join(OUT, "%s_f%03d.jpg" % (VARIANT, fr))
            bpy.ops.render.render(write_still=True)
            print("rendered", scene.render.filepath)
    else:
        seq_dir = os.path.join(OUT, VARIANT)
        os.makedirs(seq_dir, exist_ok=True)
        scene.render.filepath = os.path.join(seq_dir, "f_")
        bpy.ops.render.render(animation=True)
        print("rendered sequence", seq_dir)

else:  # flex: the event-zone partitions fold open and closed
    assert VARIANT == "folded", "the folding clip only exists for the folded variant"
    FX = L["flex_clip"]
    keys_deg = [40, 60, 80, 100, 120, 140]
    flex_ids = [p["id"] for p in L["partitions"] if p["type"] == "flex"]
    for pid in flex_ids:
        ob, t = PARTS[pid]
        ob.shape_key_add(name="Basis")                                  # basis = 140 degrees, as built
        for deg in keys_deg[:-1]:
            v, _f, _fm, _G = partition_mesh(t, deg, "folded")
            sk = ob.shape_key_add(name="a%d" % deg, from_mix=False)
            for i, co_ in enumerate(v):
                sk.data[i].co = co_

    def arch_at(fr):
        pts = FX["arch"]
        for (f0, a0), (f1, a1) in zip(pts[:-1], pts[1:]):
            if f0 <= fr <= f1:
                u = (fr - f0) / float(f1 - f0)
                u = u * u * (3 - 2 * u)                                    # ease in and out
                return a0 + (a1 - a0) * u
        return pts[-1][1]

    for fr in range(1, FX["frames"] + 1):
        arch = arch_at(fr)
        weights = {d: 0.0 for d in keys_deg[:-1]}
        for d0, d1 in zip(keys_deg[:-1], keys_deg[1:]):
            if d0 <= arch <= d1:
                u = (arch - d0) / float(d1 - d0)
                weights[d0] = 1.0 - u
                if d1 != 140:
                    weights[d1] = u
                break
        for pid in flex_ids:
            ob = PARTS[pid][0]
            for d, w in weights.items():
                kb = ob.data.shape_keys.key_blocks["a%d" % d]
                kb.value = w
                kb.keyframe_insert("value", frame=fr)
    co, tgt = make_camera(FX["lens_mm"])
    co.location, tgt.location = FX["pos"], FX["look"]
    scene.frame_start, scene.frame_end = 1, FX["frames"]
    seq_dir = os.path.join(OUT, "flex")
    os.makedirs(seq_dir, exist_ok=True)
    scene.render.filepath = os.path.join(seq_dir, "f_")
    bpy.ops.render.render(animation=True)
    print("rendered sequence", seq_dir)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "%s_%s.blend" % (os.path.splitext(os.path.basename(LAYOUT))[0].replace("_layout", ""), VARIANT)))
