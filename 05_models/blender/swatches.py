"""Fold Atlas - material swatches for the elements (rendered samples, not photographs).

Run:
  blender -b -P swatches.py -- <output_dir> [name ...]     (no names = all)
"""
import bpy, os, sys
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0]
ONLY = set(argv[1:])
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def base(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    return mat, nt, bsdf


def setin(bsdf, key, val):
    if key in bsdf.inputs:
        bsdf.inputs[key].default_value = val


def noise_bump(nt, bsdf, scale, strength, stretch=(1, 1, 1), detail=8.0):
    coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = stretch
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    if "Detail" in noise.inputs:
        noise.inputs["Detail"].default_value = detail
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(coord.outputs["Object"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return noise


def felt():
    mat, nt, bsdf = base("Felt")
    setin(bsdf, "Roughness", 0.97)
    setin(bsdf, "Sheen Weight", 0.05)
    setin(bsdf, "Sheen Roughness", 0.6)
    noise = noise_bump(nt, bsdf, 420.0, 0.9, stretch=(1, 6, 1), detail=10.0)   # pressed fibres
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.035, 0.10, 0.15, 1)
    ramp.color_ramp.elements[1].color = (0.08, 0.20, 0.28, 1)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def steel():
    mat, nt, bsdf = base("SteelPowderCoat")
    setin(bsdf, "Base Color", (0.025, 0.026, 0.028, 1))
    setin(bsdf, "Roughness", 0.55)
    noise_bump(nt, bsdf, 900.0, 0.25)                                         # orange-peel of powder coat
    return mat


def aluminium():
    mat, nt, bsdf = base("Aluminium")
    setin(bsdf, "Base Color", (0.72, 0.73, 0.74, 1))
    setin(bsdf, "Metallic", 1.0)
    setin(bsdf, "Roughness", 0.32)
    noise_bump(nt, bsdf, 60.0, 0.35, stretch=(1, 90, 1), detail=4.0)           # brushed grain
    return mat


def magnet():
    mat, nt, bsdf = base("MagnetNickel")
    setin(bsdf, "Base Color", (0.80, 0.80, 0.82, 1))
    setin(bsdf, "Metallic", 1.0)
    setin(bsdf, "Roughness", 0.14)
    noise_bump(nt, bsdf, 300.0, 0.04)                                          # nickel plating, almost mirror
    return mat


def stainless():
    """Stainless wire rope: bright steel with fine twisted strands running on the diagonal."""
    mat, nt, bsdf = base("StainlessWire")
    setin(bsdf, "Base Color", (0.62, 0.63, 0.64, 1))
    setin(bsdf, "Metallic", 1.0)
    setin(bsdf, "Roughness", 0.22)
    coord = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "DIAGONAL"
    wave.inputs["Scale"].default_value = 140.0
    wave.inputs["Distortion"].default_value = 1.5
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.6
    nt.links.new(coord.outputs["Object"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def pp():
    """Translucent polypropylene lamp sheet: milky, faintly glossy, a scored crease across it."""
    mat, nt, bsdf = base("PolypropyleneSheet")
    setin(bsdf, "Base Color", (0.95, 0.93, 0.87, 1))
    setin(bsdf, "Roughness", 0.3)
    setin(bsdf, "Subsurface Weight", 0.35)
    setin(bsdf, "Subsurface Radius", (0.02, 0.02, 0.02))
    setin(bsdf, "Transmission Weight", 0.25)
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    crease = nt.nodes.new("ShaderNodeMath")          # a shallow V groove along a diagonal = the scored crease
    crease.operation = "ABSOLUTE"
    diag = nt.nodes.new("ShaderNodeMath")
    diag.operation = "SUBTRACT"
    scale = nt.nodes.new("ShaderNodeMath")
    scale.operation = "MULTIPLY"
    scale.inputs[1].default_value = 0.6
    clamp = nt.nodes.new("ShaderNodeMath")
    clamp.operation = "MINIMUM"
    clamp.inputs[1].default_value = 0.006
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = 0.5     # height rises 1 m per m inside the 6 mm groove: a crease about 3 mm deep
    nt.links.new(coord.outputs["Object"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["X"], scale.inputs[0])
    nt.links.new(sep.outputs["Y"], diag.inputs[0])
    nt.links.new(scale.outputs["Value"], diag.inputs[1])
    nt.links.new(diag.outputs["Value"], crease.inputs[0])
    nt.links.new(crease.outputs["Value"], clamp.inputs[0])
    nt.links.new(clamp.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def plywood():
    """Birch plywood face veneer: pale, a soft grain stretched along the sheet, satin lacquer."""
    mat, nt, bsdf = base("BirchPlywood")
    setin(bsdf, "Roughness", 0.45)
    noise = noise_bump(nt, bsdf, 22.0, 0.15, stretch=(1, 16, 1), detail=6.0)
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.42, 0.26, 0.11, 1)
    ramp.color_ramp.elements[1].color = (0.74, 0.53, 0.28, 1)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def pc():
    """Polycarbonate sheet 1.5 mm, UV-stabilised: white, satin, with one laser cut running across it."""
    mat, nt, bsdf = base("PolycarbonateSheet")
    setin(bsdf, "Roughness", 0.28)
    setin(bsdf, "Subsurface Weight", 0.15)
    setin(bsdf, "Subsurface Radius", (0.02, 0.02, 0.02))
    setin(bsdf, "Coat Weight", 0.3)
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    dist = nt.nodes.new("ShaderNodeMath")            # distance from the cut line y = 0.01
    dist.operation = "ABSOLUTE"
    shift = nt.nodes.new("ShaderNodeMath")
    shift.operation = "SUBTRACT"
    shift.inputs[1].default_value = 0.01
    inside = nt.nodes.new("ShaderNodeMath")          # 1 inside a 0.4 mm kerf, 0 outside
    inside.operation = "LESS_THAN"
    inside.inputs[1].default_value = 0.0002
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (0.90, 0.91, 0.90, 1)
    mix.inputs["B"].default_value = (0.02, 0.02, 0.02, 1)
    nt.links.new(coord.outputs["Object"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Y"], shift.inputs[0])
    nt.links.new(shift.outputs["Value"], dist.inputs[0])
    nt.links.new(dist.outputs["Value"], inside.inputs[0])
    nt.links.new(inside.outputs["Value"], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    noise_bump(nt, bsdf, 700.0, 0.02)
    return mat


def use_gpu():
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = kind
            except TypeError:
                continue
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type == kind]
            if gpus:
                for d in prefs.devices:
                    d.use = d.type == kind
                scene.cycles.device = "GPU"
                print("render device:", kind, gpus[0].name)
                return
    except Exception as e:
        print("GPU setup failed:", e)


me = bpy.data.meshes.new("Sample")
me.from_pydata([(-0.12, -0.08, 0), (0.12, -0.08, 0), (0.12, 0.08, 0), (-0.12, 0.08, 0)], [], [(0, 1, 2, 3)])
sample = bpy.data.objects.new("Sample", me)
scene.collection.objects.link(sample)

world = bpy.data.worlds.new("World")
world.use_nodes = True
bg = next(nd for nd in world.node_tree.nodes if nd.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.8, 0.84, 0.9, 1)
bg.inputs["Strength"].default_value = 0.12
scene.world = world

li = bpy.data.lights.new("Key", "AREA")
li.size = 0.25
li.energy = 3.5
key = bpy.data.objects.new("Key", li)
scene.collection.objects.link(key)
key.location = (-0.28, -0.18, 0.16)
key.rotation_euler = (Vector((0, 0, 0)) - Vector(key.location)).to_track_quat("-Z", "Y").to_euler()

cam = bpy.data.cameras.new("Cam")
cam.lens = 85
camo = bpy.data.objects.new("Cam", cam)
scene.collection.objects.link(camo)
camo.location = (0.0, -0.10, 0.26)
camo.rotation_euler = (Vector((0, 0, 0)) - Vector(camo.location)).to_track_quat("-Z", "Y").to_euler()
scene.camera = camo

scene.render.engine = "CYCLES"
use_gpu()
scene.cycles.samples = 96
scene.cycles.use_denoising = True
scene.render.resolution_x = 640
scene.render.resolution_y = 420
img = scene.render.image_settings
if hasattr(img, "media_type"):
    img.media_type = "IMAGE"
img.file_format = "JPEG"
img.quality = 90

for name, make in (("felt", felt), ("steel", steel), ("aluminium", aluminium), ("magnet", magnet), ("stainless", stainless), ("pp", pp), ("plywood", plywood), ("pc", pc)):
    if ONLY and name not in ONLY:
        continue
    sample.data.materials.clear()
    sample.data.materials.append(make())
    scene.render.filepath = os.path.join(OUT, "mat_" + name + ".jpg")
    bpy.ops.render.render(write_still=True)
    print("rendered", scene.render.filepath)
