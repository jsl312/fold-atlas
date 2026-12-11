"""Fold Atlas - join walkthrough frames (path_0000.jpg ...) into an MP4 for review.

  blender -b -P 05_models/blender/walk_video.py -- <frame_dir> [fps] [loops]

Writes <frame_dir>/walkthrough_preview.mp4. loops > 1 repeats the sequence to show the seam of the loop.
"""
import bpy, os, sys

argv = sys.argv[sys.argv.index("--") + 1:]
DIR = os.path.abspath(argv[0])
FPS = int(argv[1]) if len(argv) > 1 else 24
LOOPS = int(argv[2]) if len(argv) > 2 else 1

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = FPS
files0 = sorted(fn for fn in os.listdir(DIR) if fn.startswith("path_") and fn.endswith(".jpg"))
img0 = bpy.data.images.load(os.path.join(DIR, files0[0]))
# set the output size to the frame size BEFORE adding the strips: a strip is fitted to the canvas size at the moment
# it is added, so adding 960x540 frames to the default 1920x1080 canvas and shrinking it afterwards showed only the
# centre half of every frame (a 2x crop)
sc.render.resolution_x, sc.render.resolution_y = img0.size[0], img0.size[1]
sc.render.resolution_percentage = 100
ed = sc.sequence_editor_create()
STRIPS = ed.strips if hasattr(ed, "strips") else ed.sequences
files = sorted(fn for fn in os.listdir(DIR) if fn.startswith("path_") and fn.endswith(".jpg"))
n = len(files)
for k in range(LOOPS):
    try:
        st = STRIPS.new_image("walk%d" % k, os.path.join(DIR, files[0]), 1 + k % 2, 1 + k * n, fit_method="FIT")
    except TypeError:
        st = STRIPS.new_image("walk%d" % k, os.path.join(DIR, files[0]), 1 + k % 2, 1 + k * n)
    for fn in files[1:]:
        st.elements.append(fn)
    try:
        st.frame_final_duration = n
    except Exception:
        pass

sc.frame_start, sc.frame_end = 1, n * LOOPS
try:      # the frames are already tone-mapped JPEGs: pass them through unchanged
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
except Exception as err:
    print("view settings:", err)
sc.render.use_sequencer = True
sc.render.use_compositing = False
im = sc.render.image_settings
if hasattr(im, "media_type"):
    im.media_type = "VIDEO"
im.file_format = "FFMPEG"
ff = sc.render.ffmpeg
ff.format, ff.codec = "MPEG4", "H264"
for attr, val in (("constant_rate_factor", "HIGH"), ("ffmpeg_preset", "GOOD"), ("audio_codec", "NONE")):
    try:
        setattr(ff, attr, val)
    except Exception as err:
        print(attr, err)
CHECK = int(argv[3]) if len(argv) > 3 else None      # optional: write only this frame of the edit to argv[4] (PNG)
if CHECK is not None:
    sc.frame_set(CHECK)
    if hasattr(im, "media_type"):
        im.media_type = "IMAGE"
    im.file_format = "PNG"
    sc.render.filepath = os.path.abspath(argv[4])
    bpy.ops.render.render(write_still=True)
    print("wrote", sc.render.filepath)
    sys.exit(0)
sc.render.filepath = os.path.join(DIR, "walkthrough_preview.mp4")
bpy.ops.render.render(animation=True)
print("wrote", sc.render.filepath, n, "frames x", LOOPS)
