"""Fold Atlas - put the two walkthroughs side by side, add labels and zone captions, encode MP4.

Run:
  blender -b -P assemble_video.py -- <layout.json> <lounge_dir> <compare|flex> <check|video> [check_frame]

  compare  straight (left) and folded (right) walkthroughs, 1920 x 660. Labels and file name come from the
           layout's "video" block (default: the lounge partitions)
  flex     the folding clip with captions, 960 x 600
  check    write one frame as JPEG instead of the video
"""
import bpy, json, os, sys

argv = sys.argv[sys.argv.index("--") + 1:]
LAYOUT, DIR, WHAT, MODE = argv[0], os.path.abspath(argv[1]), argv[2], argv[3]
# absolute: Blender resolves relative image-strip folders elsewhere, finds no frames and crashes (IMB_rectfill)
with open(LAYOUT, encoding="utf-8") as f:
    L = json.load(f)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = L["camera"]["fps"]
ed = scene.sequence_editor_create()
STRIPS = ed.strips if hasattr(ed, "strips") else ed.sequences

FONT, FONT_BOLD = None, None
for path, slot in ((r"C:\Windows\Fonts\malgun.ttf", "regular"), (r"C:\Windows\Fonts\malgunbd.ttf", "bold")):
    if os.path.isfile(path):
        fnt = bpy.data.fonts.load(path)
        if slot == "regular":
            FONT = fnt
        else:
            FONT_BOLD = fnt


def image_strip(name, folder, channel, offset_x, offset_y):
    files = sorted(fn for fn in os.listdir(folder) if fn.lower().endswith(".jpg"))
    try:
        st = STRIPS.new_image(name, os.path.join(folder, files[0]), channel, 1, fit_method="ORIGINAL")
    except TypeError:
        st = STRIPS.new_image(name, os.path.join(folder, files[0]), channel, 1)
    for fn in files[1:]:
        st.elements.append(fn)
    try:
        st.frame_final_duration = len(files)
    except Exception:
        pass
    st.transform.offset_x = offset_x
    st.transform.offset_y = offset_y
    return st, len(files)


def text_strip(name, text, channel, start, length, x, y, size, bold=False):
    try:
        st = STRIPS.new_effect(name, "TEXT", channel, start, length=length)
    except TypeError:
        st = STRIPS.new_effect(name, "TEXT", channel, start, frame_end=start + length)
    st.text = text
    for attr, val in (("font_size", size), ("location", (x, y)), ("color", (1, 1, 1, 1)),
                      ("anchor_x", "CENTER"), ("anchor_y", "CENTER"), ("align_x", "CENTER"), ("align_y", "CENTER"),
                      ("alignment_x", "CENTER"), ("use_shadow", False)):
        try:
            setattr(st, attr, val)
        except Exception:
            pass
    fnt = FONT_BOLD if (bold and FONT_BOLD) else FONT
    if fnt is not None:
        try:
            st.font = fnt
        except Exception as err:
            print("font:", err)
    return st


if WHAT == "compare":
    W, H = 1920, 660
    left, n = image_strip("straight", os.path.join(DIR, "straight"), 1, -480, 0)
    right, _ = image_strip("folded", os.path.join(DIR, "folded"), 2, 480, 0)
    lab = L.get("video", {}).get("labels", ["일반 파티션", "Yoshimura 곡면 파티션"])
    text_strip("label L", lab[0], 3, 1, n, 0.25, 0.955, 30, bold=True)
    text_strip("label R", lab[1], 4, 1, n, 0.75, 0.955, 30, bold=True)
    fr = 1
    for i, shot in enumerate(L["camera"]["shots"]):
        if shot["caption"]:
            text_strip("caption %d" % i, shot["caption"], 5, fr, shot["frames"], 0.5, 0.045, 24)
        fr += shot["frames"]
    out_name, check_frame = L.get("video", {}).get("name", "lounge_compare"), 120
else:
    W, H = 960, 600
    clip, n = image_strip("flex", os.path.join(DIR, "flex"), 1, 0, 30)
    for i, (f0, f1, cap) in enumerate(L["flex_clip"]["captions"]):
        text_strip("caption %d" % i, cap, 2, f0, f1 - f0 + 1, 0.5, 0.05, 24)
    out_name, check_frame = "lounge_flex", 50

if len(argv) > 4:                       # optional: which frame the check image shows (used for the poster)
    check_frame = int(argv[4])
scene.frame_start, scene.frame_end = 1, n
scene.render.resolution_x, scene.render.resolution_y = W, H
scene.render.resolution_percentage = 100
try:      # the frames are already tone-mapped JPEGs: pass them through unchanged (AgX here darkens them)
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
except Exception as err:
    print("view settings:", err)
scene.render.use_sequencer = True
scene.render.use_compositing = False
img = scene.render.image_settings
if MODE == "check":
    if hasattr(img, "media_type"):
        img.media_type = "IMAGE"
    img.file_format = "JPEG"
    scene.frame_set(check_frame)
    scene.render.filepath = os.path.join(DIR, out_name + "_check.jpg")
    bpy.ops.render.render(write_still=True)
else:
    if hasattr(img, "media_type"):
        img.media_type = "VIDEO"
    img.file_format = "FFMPEG"
    ff = scene.render.ffmpeg
    ff.format = "MPEG4"
    ff.codec = "H264"
    for attr, val in (("constant_rate_factor", "MEDIUM"), ("ffmpeg_preset", "GOOD"), ("audio_codec", "NONE")):
        try:
            setattr(ff, attr, val)
        except Exception as err:
            print(attr, err)
    scene.render.filepath = os.path.join(DIR, out_name + ".mp4")
    bpy.ops.render.render(animation=True)
print("wrote", scene.render.filepath)
