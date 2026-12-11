"""Fold Atlas showroom - scroll walkthrough frames for the web page.

Opens showroom.blend (built by showroom.py, so run that first) and moves a level camera between the seven frontal
shots of showroom.py (VIEWS front_*). The walk is built from those shots, not from the floor path: every chapter
leaves one frontal shot and settles into the next, like a camera on a dolly.

  entrance front (east court) -> dolly in through the door -> truck along the cafe -> turn left to the lounge ->
  through the east door into the canopy room -> out the west door to the reading set -> turn left to the shop ->
  step back for the exit louver -> dolly out through the exit door

The camera is always level (pitch 0, two-point perspective, as the stills) and keeps a wide lens (16-22 mm) and
distance from walls; it turns toward open views (down the aisle, into a set) rather than at blank walls.

The last pose stands just outside the exit door looking west at the identical next building: that is the entrance
front shot of the next building, so the last frame leads straight back into the first and the walk loops. While the
camera waits there the sun swings from the afternoon back to the morning (a short time-lapse).

  blender -b 05_models/blender/showroom.blend -P 05_models/blender/walkthrough.py -- <out_dir> <res> <samples> [first last [step]]

  res      1.0 = 1920 x 1080
  samples  Cycles samples (denoised)
  first/last  optional frame range, e.g. 0 5 for a quick check; a 6th argument renders every n-th frame

Writes <out_dir>/path_0000.jpg ... and <out_dir>/frames.json (camera, sun and key view for each frame; "keys" gives
the first frame of each frontal shot). Frames that hold still at a key view are copies of the first frame of the hold.
"""
import bpy, json, math, os, shutil, sys
from mathutils import Vector, Euler

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.abspath(argv[0])
RES = float(argv[1]) if len(argv) > 1 else 0.5
SAMPLES = int(argv[2]) if len(argv) > 2 else 16
RANGE = (int(argv[3]), int(argv[4])) if len(argv) > 4 else None
STEP = int(argv[5]) if len(argv) > 5 else 1        # render every STEP-th frame of the range (quick checks)
os.makedirs(OUT, exist_ok=True)

sc = bpy.context.scene
L, COURT = 38.0, 12.0
PERIOD = L + COURT
HOLD = 24                 # frames standing still at each frontal shot (copies)
SWING = 48                # frames of the sun time-lapse at the loop seam (rendered)
PACE = 0.085              # mean move per frame: metres, plus turning at DEG_PER_M degrees per metre
DEG_PER_M = 28.0


# ---------- the seven frontal shots (same cameras as showroom.py VIEWS front_*) ----------
# pose: (x, y, z, yaw deg (0 = +x / east, 90 = +y / north), lens, shift x, shift y)
# sun:  (azimuth, elevation, energy, exposure);  clear: visitors within this radius step out of the walk
SHOTS = {
    "front_entrance": ((L + 11.5, 0.0, 1.6, 180.0, 20.0, 0.0, 0.12), (98.0, 24.0, 6.5, 0.0), 0.0),   # low morning sun (12-06): the band throws its pattern on the hall floor
    "front_cafe":     ((30.0, -2.6, 1.5, 90.0, 22.0, 0.0, 0.0), (135.0, 36.0, 4.2, -0.1), 3.0),
    "front_lounge":   ((24.25, 2.6, 1.5, 270.0, 22.0, 0.0, 0.0), (160.0, 45.0, 4.2, -0.1), 4.5),
    "front_canopy":   ((18.3, -4.3, 1.5, 90.0, 16.0, 0.0, 0.1), (185.0, 48.0, 4.2, -0.1), 0.0),
    "front_reading":  ((11.9, -2.8, 1.5, 90.0, 20.0, 0.0, 0.0), (210.0, 44.0, 4.2, -0.1), 3.0),
    "front_shop":     ((6.4, 2.6, 1.5, 270.0, 22.0, 0.0, 0.0), (232.0, 34.0, 4.2, -0.1), 4.5),
    "front_exit":     ((8.5, 2.2, 1.6, 180.0, 18.0, -0.13, 0.06), (262.0, 30.0, 9.0, 0.1), 3.0),
}
ORDER = ["front_entrance", "front_cafe", "front_lounge", "front_canopy", "front_reading", "front_shop", "front_exit"]
# the next building's entrance front = the entrance shot one period west (the loop seam)
e = SHOTS["front_entrance"][0]
NEXT = (e[0] - PERIOD,) + e[1:]

# in-between camera poses of each chapter (x, y, z, yaw, lens, shift x, shift y). Turns run toward open views.
VIA = {
    # dolly in across the court and through the entrance door, then turn right and truck west along the cafe
    "front_entrance": [(43.0, 0.0, 1.6, 180.0, 20.0, 0.0, 0.08), (37.4, 0.0, 1.6, 180.0, 18.0, 0.0, 0.02),
                       (34.2, -1.5, 1.55, 125.0, 19.0, 0.0, 0.0)],
    # turn left through the aisle view (the lounge opens on the left), settle in front of the lounge
    "front_cafe":     [(28.4, -0.7, 1.5, 155.0, 19.0, 0.0, 0.0), (26.3, 1.5, 1.5, 245.0, 20.0, 0.0, 0.0)],
    # turn right toward the canopy room, in through its east door, swing round to face the canopy
    "front_lounge":   [(22.8, 0.4, 1.5, 215.0, 19.0, 0.0, 0.03), (21.1, -1.8, 1.5, 180.0, 17.0, 0.0, 0.06),
                       (19.7, -3.5, 1.5, 125.0, 16.0, 0.0, 0.09)],
    # out through the west door, then turn right to face the reading set
    "front_canopy":   [(16.8, -2.4, 1.5, 160.0, 17.0, 0.0, 0.05), (15.0, -1.8, 1.5, 180.0, 18.0, 0.0, 0.02),
                       (13.6, -2.5, 1.5, 125.0, 19.0, 0.0, 0.0)],
    # turn left down the aisle toward the exit, settle in front of the shop
    "front_reading":  [(9.9, -0.3, 1.5, 170.0, 19.0, 0.0, 0.0), (7.5, 1.1, 1.5, 235.0, 20.0, 0.0, 0.0)],
    # step back east while turning right: the whole exit louver comes into view
    "front_shop":     [(7.6, 2.5, 1.55, 225.0, 20.0, -0.05, 0.03)],
    # dolly straight out through the exit door into the west court
    "front_exit":     [(4.6, 1.1, 1.6, 180.0, 19.0, -0.06, 0.04), (1.4, 0.1, 1.6, 180.0, 19.0, 0.0, 0.06)],
}


def catmull(p0, p1, p2, p3, t):
    t2, t3 = t * t, t * t * t
    return [0.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t2 + (-a + 3 * b - 3 * c + d) * t3)
            for a, b, c, d in zip(p0, p1, p2, p3)]


def smooth(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def lerp(a, b, u):
    return a + (b - a) * u


def chapter(poses):
    """Dense pose curve through poses (Catmull-Rom on x, y, z, yaw, lens, shifts) and its move+turn length."""
    P = [list(p) for p in poses]
    for a, b in zip(P, P[1:]):                    # unwrap yaw: always turn the short way between poses
        while b[3] - a[3] > 180.0:
            b[3] -= 360.0
        while b[3] - a[3] < -180.0:
            b[3] += 360.0
    P = [P[0]] + P + [P[-1]]
    dense = []
    for i in range(1, len(P) - 2):
        for k in range(48):
            dense.append(catmull(P[i - 1], P[i], P[i + 1], P[i + 2], k / 48.0))
    dense.append(P[-2])
    cum = [0.0]
    for a, b in zip(dense, dense[1:]):
        move = math.hypot(b[0] - a[0], b[1] - a[1])
        cum.append(cum[-1] + move + abs(b[3] - a[3]) / DEG_PER_M)
    return dense, cum


def sample(dense, cum, s):
    lo, hi = 0, len(cum) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if cum[mid] <= s:
            lo = mid
        else:
            hi = mid
    t = (s - cum[lo]) / ((cum[hi] - cum[lo]) or 1.0)
    return [lerp(a, b, t) for a, b in zip(dense[lo], dense[hi])]


frames = []


def frame(pose, sun, key=None, copy_of=None):
    x, y, z, yaw, lens, sx, sy = pose
    az, el, en, ex = sun
    return {"x": x, "y": y, "z": z, "yaw": yaw, "lens": lens, "sx": sx, "sy": sy,
            "az": az, "el": el, "energy": en, "expo": ex, "key": key, "copy_of": copy_of}


for n, name in enumerate(ORDER):
    pose, sun, _ = SHOTS[name]
    first = len(frames)
    frames.append(frame(pose, sun, name))
    for _ in range(HOLD - 1):
        frames.append(frame(pose, sun, name, first))
    last = n == len(ORDER) - 1
    to_pose = NEXT if last else SHOTS[ORDER[n + 1]][0]
    to_sun = sun if last else SHOTS[ORDER[n + 1]][1]        # walking out keeps the afternoon sun until the seam
    dense, cum = chapter([pose] + VIA[name] + [to_pose])
    count = max(16, int(math.ceil(cum[-1] / PACE)))
    for i in range(1, count):
        u = smooth(i / count)                                  # ease out of one shot and into the next
        p = sample(dense, cum, cum[-1] * u)
        frames.append(frame(p, [lerp(a, b, u) for a, b in zip(sun, to_sun)]))

# loop seam: stand at the next building's entrance front while the sun swings back to the morning
sun_from, sun_to = SHOTS["front_exit"][1], SHOTS["front_entrance"][1]
for i in range(SWING):
    u = smooth(i / SWING)
    frames.append(frame(NEXT, [lerp(a, b, u) for a, b in zip(sun_from, sun_to)], "front_entrance_next"))
# (the frame after the last one is frame 0 again)

# keep yaw continuous over the whole walk
for a, b in zip(frames, frames[1:]):
    while b["yaw"] - a["yaw"] > 180.0:
        b["yaw"] -= 360.0
    while b["yaw"] - a["yaw"] < -180.0:
        b["yaw"] += 360.0


# ---------- sun ----------
SUN = bpy.data.objects["Sun"]
sun = SUN.data
SKY = next((n for n in sc.world.node_tree.nodes if n.type == "TEX_SKY"), None)        # showroom.py physical sky


def set_sun(az, el, energy):
    a, e = math.radians(az), math.radians(el)
    to_sun = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
    SUN.rotation_euler = (-to_sun).to_track_quat("-Z", "Y").to_euler()
    sun.energy = energy
    # (12-06) sharp disc in the bright (sunlit) shots so the louver pattern reads on the floor, soft elsewhere;
    # continuous in energy so the shadow edge never pops between frames
    k_ = max(0.0, min(1.0, (energy - 4.2) / 2.3))
    sun.angle = math.radians(3.0 + (0.53 - 3.0) * k_)
    if SKY is not None:                       # the sky follows the sun: rotation = compass azimuth
        SKY.sun_rotation, SKY.sun_elevation = a, e


# ---------- people: those on the camera line, or right in front of a frontal shot, step out ----------
line = [Vector((f["x"], f["y"])) for f in frames]
for ob in bpy.data.objects:
    if ob.name.startswith("Person_"):
        loc = ob.matrix_world.translation.xy
        near_line = min((loc - q).length for q in line) < 0.75
        near_key = any((loc - Vector(p[:2])).length < r for p, _, r in SHOTS.values())
        if near_line or near_key:
            ob.hide_render = True
            print("hidden:", ob.name, tuple(round(v, 2) for v in loc), "line" if near_line else "key view")


# ---------- automatic sliding doors (showroom.py: <front>_Door L/R, props slide + door_xy) ----------
DOORS = [ob for ob in bpy.data.objects if "slide" in ob.keys()]
print("door leaves", len(DOORS))


def set_doors(x, y):
    for ob in DOORS:
        d = (Vector((x, y)) - Vector(ob["door_xy"])).length
        ob.location = Vector(ob["slide"]) * smooth((4.6 - d) / 2.2)      # open within 2.4 m, shut beyond 4.6 m


# ---------- (12-07, optional) the cafe chapter in its dimmed mood, as showroom.py front_cafe_lit ----------
# FA_WALK_CAFE="a,b,c,d": the hall dims and the fold pendants take over between frames a->b, hold to c, back by d.
# Outside a..d nothing changes, so a re-render of a..d drops straight into an earlier full render.
CAFE_RAMP = [int(v) for v in os.environ["FA_WALK_CAFE"].split(",")] if os.environ.get("FA_WALK_CAFE") else None
CAFE_Y_ = 4.4


def cafe_w(i):
    if not CAFE_RAMP:
        return 0.0
    a, b, c, d = CAFE_RAMP
    if i <= a or i >= d:
        return 0.0
    if i < b:
        return smooth((i - a) / (b - a))
    if i <= c:
        return 1.0
    return smooth((d - i) / (d - c))


if CAFE_RAMP:
    C_DIM = float(os.environ.get("FA_CAFE_DIM", "0.06"))
    H_DIM = float(os.environ.get("FA_HALL_DIM", "0.12"))
    BOOST = float(os.environ.get("FA_PEND_BOOST", "4"))
    PP = bpy.data.materials["PP lit"].node_tree.nodes
    PP_S, PP_G = PP["strength"].outputs[0], PP["grad"].inputs["Factor"]
    PP_M = next(nd for nd in PP if nd.type == "MIX_SHADER").inputs["Fac"]
    PP_B = next(nd for nd in PP if nd.type == "BSDF_PRINCIPLED").inputs["Base Color"]
    PP0 = (PP_S.default_value, PP_M.default_value, tuple(PP_B.default_value))
    BG = next(nd for nd in sc.world.node_tree.nodes if nd.type == "BACKGROUND").inputs["Strength"]
    BG0 = BG.default_value
    E0 = {}
    PEND = []
    for ob in sc.objects:
        if ob.type != "LIGHT" or ob.name == "Sun":
            continue
        p_ = ob.matrix_world.translation
        if 28.0 < p_.x < 32.0 and abs(p_.y - CAFE_Y_) < 1.0 and ("ulb" in ob.name or "PendGlow" in ob.name):
            PEND.append(ob)
        E0[ob.name] = ob.data.energy
    SHADES = bpy.data.collections.new("PendShades")
    for ob in sc.objects:
        if ob.type == "MESH" and ob.name.split(".")[0].endswith("_skin") and ob.data.materials \
                and ob.data.materials[0] and ob.data.materials[0].name.startswith("PP lit"):
            SHADES.objects.link(ob)
    for k_, e_ in SHADES.collection_objects.items():
        e_.light_linking.link_state = "EXCLUDE"
    DOWN = []
    for ob in PEND:
        if "ulb" in ob.name:
            ld_ = bpy.data.lights.new("PendDown", "SPOT")
            ld_.spot_size, ld_.spot_blend, ld_.shadow_soft_size = math.radians(75), 0.7, 0.1
            ld_.color = (1.0, 0.82, 0.6)
            so_ = bpy.data.objects.new("PendDown", ld_)
            so_.location = ob.matrix_world.translation - Vector((0, 0, 0.05))
            sc.collection.objects.link(so_)
            DOWN.append(so_)
    print("cafe mood:", CAFE_RAMP, "pendant lights", len(PEND), "shades", len(SHADES.objects))


def cafe_mood(i):
    """Blend every light between its own value (w 0) and the dimmed cafe set (w 1)."""
    if not CAFE_RAMP:
        return 1.0
    w = cafe_w(i)
    on = w > 0.0
    for ob in sc.objects:
        if ob.type != "LIGHT" or ob.name not in E0:
            continue
        e0 = E0[ob.name]
        if ob in PEND:
            k = BOOST if "ulb" in ob.name else 0.12 * BOOST
        elif ob.name.startswith(("RoomSky_cafe", "RoomFront_cafe", "Track_cafe")):
            k = C_DIM
        else:
            k = H_DIM
        ob.data.energy = e0 * (1.0 + (k - 1.0) * w)
    for so_ in DOWN:
        so_.data.energy = 150.0 * w
        so_.hide_render = not on
    for ob in SHADES.objects:
        ob.visible_shadow = not on
    for ob in PEND + DOWN:
        ob.light_linking.receiver_collection = SHADES if on else None
    PP_S.default_value = PP0[0] + (1.3 - PP0[0]) * w
    PP_G.default_value = w
    PP_M.default_value = PP0[1] + (0.5 - PP0[1]) * w
    kb = 1.0 + (0.35 - 1.0) * w
    PP_B.default_value = tuple(c * kb for c in PP0[2][:3]) + (1.0,)
    BG.default_value = BG0 * (1.0 + (H_DIM - 1.0) * w)
    return 1.0 + (H_DIM - 1.0) * w          # the sun's share


# ---------- camera and render settings ----------
cd = bpy.data.cameras.new("walk")
cd.sensor_width, cd.clip_start = 36.0, 0.05
cd.dof.use_dof = False
cam = bpy.data.objects.new("walk", cd)
sc.collection.objects.link(cam)
sc.camera = cam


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
            sc.cycles.device = "GPU"
            return kind
    return "CPU"


print("device", gpu())
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = int(1920 * RES), int(1080 * RES)
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "JPEG"
sc.render.image_settings.quality = 90
sc.render.use_persistent_data = True           # keep the scene on the GPU between frames: only the camera moves

meta = {"period_m": PERIOD, "hold_frames": HOLD, "resolution": [sc.render.resolution_x, sc.render.resolution_y],
        "keys": {}, "frames": []}
first, last = RANGE if RANGE else (0, len(frames) - 1)
print("frames", len(frames))
for i, f in enumerate(frames):
    fn = "path_%04d.jpg" % i
    if f["key"] and f["key"] not in meta["keys"]:
        meta["keys"][f["key"]] = i
    meta["frames"].append({"i": i, "file": fn, "x": round(f["x"], 3), "y": round(f["y"], 3), "z": round(f["z"], 3),
                           "yaw": round(f["yaw"], 2), "lens": round(f["lens"], 2),
                           "sx": round(f["sx"], 4), "sy": round(f["sy"], 4), "sun_az": round(f["az"], 1),
                           "sun_el": round(f["el"], 1), "key": f["key"]})
    if not (first <= i <= last) or (i - first) % STEP:
        continue
    path = os.path.join(OUT, fn)
    if f["copy_of"] is not None:
        src = os.path.join(OUT, "path_%04d.jpg" % f["copy_of"])
        if os.path.exists(src):
            shutil.copyfile(src, path)
            continue
    cd.lens, cd.shift_x, cd.shift_y = f["lens"], f["sx"], f["sy"]
    cam.location = (f["x"], f["y"], f["z"])
    cam.rotation_euler = Euler((math.radians(90.0), 0.0, math.radians(f["yaw"] - 90)), "XYZ")   # always level
    set_sun(f["az"], f["el"], f["energy"])
    sun.energy *= cafe_mood(i)
    set_doors(f["x"], f["y"])
    sc.view_settings.exposure = f["expo"]
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", i, "/", len(frames) - 1, f["key"] or "")

with open(os.path.join(OUT, "frames.json"), "w", encoding="utf-8") as fh:
    json.dump(meta, fh, indent=1)
print("wrote", os.path.join(OUT, "frames.json"))
