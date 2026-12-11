"""Fold Atlas - shrink the downloaded Rocketbox textures for use in the lounge scenes.

Reads 05_models/downloads/rocketbox/<avatar>/ (FBX + 12 MB TGA textures, MIT licence,
github.com/microsoft/Microsoft-Rocketbox) and writes 05_models/assets/people/<avatar>/ with
the FBX and 1024 px textures: colour and normal maps as JPEG, the hair/eyelash opacity map as PNG.

Run:
  blender -b -P prepare_people.py
"""
import bpy, os, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.normpath(os.path.join(HERE, "..", "downloads", "rocketbox"))
DST = os.path.normpath(os.path.join(HERE, "..", "assets", "people"))
SIZE = 1024

for avatar in sorted(os.listdir(SRC)):
    s, d = os.path.join(SRC, avatar), os.path.join(DST, avatar)
    os.makedirs(d, exist_ok=True)
    for fn in os.listdir(s):
        if fn.lower().endswith(".fbx"):
            shutil.copy2(os.path.join(s, fn), os.path.join(d, fn))
            continue
        if not fn.lower().endswith(".tga"):
            continue
        img = bpy.data.images.load(os.path.join(s, fn))
        img.scale(SIZE, SIZE)
        opacity = "opacity" in fn
        img.file_format = "PNG" if opacity else "JPEG"
        img.filepath_raw = os.path.join(d, os.path.splitext(fn)[0] + (".png" if opacity else ".jpg"))
        img.save()
        bpy.data.images.remove(img)
    print(avatar, sorted(os.listdir(d)))
