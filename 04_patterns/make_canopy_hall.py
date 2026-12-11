"""Write 04_patterns/canopy_hall_layout.json: the canopy hall scenario (Yoshimura canopies vs fabric sails).

The hall is separate from the lounge. Each canopy type is the same Yoshimura pattern sized for one use.
Palette and outdoor settings are copied from the lounge so both scenarios look alike.
Run: python make_canopy_hall.py   (checks heights and overlaps, prints a table)
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "05_models", "revit", "FoldAtlas.extension", "lib"))
import foldatlas_core as core

LOUNGE = json.load(open(os.path.join(HERE, "lounge_layout.json"), encoding="utf-8"))
EDGE, CEIL, REACH = 4.15, 4.5, 2.86

types = {
    "strip":  {"label": "띠 캐노피", "use": "입구 길잡이, 창가 바", "n": 4, "m": 24, "a": 0.5, "arch_deg": 90, "color": "#C9B597"},
    "cafe":   {"label": "카페 캐노피", "use": "테이블 둘을 한 자리로 묶기", "n": 8, "m": 12, "a": 0.6, "arch_deg": 120, "color": "#B4644A"},
    "lounge": {"label": "라운지 캐노피", "use": "소파 자리를 덮어 아늑하게, 흡음", "n": 8, "m": 16, "a": 0.7, "arch_deg": 100, "color": "#7D8B69"},
    "stage":  {"label": "무대 캐노피", "use": "무대 표지, 소리를 객석으로", "n": 10, "m": 12, "a": 0.6, "arch_deg": 75, "color": "#C28F3A"},
}
for t in types.values():
    t.update({"pattern": "yoshimura", "element": "canopy", "alpha_deg": 35, "thickness": 0.009, "edge_height": EDGE})

canopies = [
    {"id": "S1", "type": "strip", "x": 10.0, "y": 2.7, "rot": 0},
    {"id": "S2", "type": "strip", "x": 10.0, "y": 7.1, "rot": 0},
    {"id": "C1", "type": "cafe", "x": 4.0, "y": 2.3, "rot": 0},
    {"id": "C2", "type": "cafe", "x": 4.0, "y": 5.3, "rot": 0},
    {"id": "R1", "type": "lounge", "x": 4.3, "y": 10.6, "rot": 0},
    {"id": "G1", "type": "stage", "x": 16.0, "y": 11.0, "rot": 0},
    {"id": "B1", "type": "strip", "x": 18.7, "y": 3.9, "rot": 0},
]

zones = [
    {"id": "H1", "name": "입구 길잡이", "rect": [8.5, 0.0, 11.5, 9.4], "types": ["strip"], "role": "통로 위에 좁은 띠 두 장. 들어오는 방향을 위에서 이끈다"},
    {"id": "H2", "name": "카페", "rect": [0.6, 0.6, 7.6, 6.8], "types": ["cafe"], "role": "테이블 둘마다 한 장. 열린 홀 안에서 앉은 자리를 위에서 묶는다"},
    {"id": "H3", "name": "소파 라운지", "rect": [0.6, 7.6, 8.0, 13.4], "types": ["lounge"], "role": "큰 판 한 장이 소파 무리를 덮어 높은 홀 안에 낮고 아늑한 자리를 만든다"},
    {"id": "H4", "name": "작은 무대", "rect": [12.4, 7.4, 19.6, 13.6], "types": ["stage"], "role": "무대 위의 표지. 넓은 면이 소리를 객석 쪽으로 돌린다"},
    {"id": "H5", "name": "창가 바", "rect": [16.8, 0.6, 19.9, 7.0], "types": ["strip"], "role": "창을 따라 긴 띠 한 장. 바 자리의 길이를 따라간다"},
]

F = []
def add(kind, x, y, rot=0, **kw):
    F.append(dict(kind=kind, x=round(x, 2), y=round(y, 2), rot=rot, **kw))

# cafe: two tables under each canopy, a chair on the north and south side of each table
for cy in (2.3, 5.3):
    for tx in (3.0, 5.0):
        add("cafe", tx, cy)
        add("chair", tx, cy - 0.62, 180)
        add("chair", tx, cy + 0.62, 0)
add("plant", 1.1, 6.6); add("plant", 7.2, 0.9)
# sofa lounge
add("sofa", 4.3, 11.85, 0); add("coffee", 4.3, 10.6); add("armchair", 3.2, 9.4, 180); add("armchair", 5.4, 9.4, 180)
add("lamp", 6.6, 12.0); add("side", 2.1, 11.9); add("plant", 1.1, 13.0); add("plant", 7.4, 8.2)
# stage and audience
add("stage", 16.0, 12.3, 0); add("lectern", 15.0, 12.1, 0, z=0.3); add("plant", 13.4, 13.2); add("plant", 18.6, 13.2)
for row, y in enumerate((8.4, 9.3)):
    for k in range(5):
        add("chair", 14.0 + k * 1.0, y, 180)
# window bar along the east glazing
add("counter", 19.45, 3.9, -90)
for y in (2.4, 3.4, 4.4, 5.4):
    add("barstool", 18.75, y)
add("plant", 19.4, 6.6)
# people
for x, y, rot, kw in [
    (9.6, 4.6, 170, {}), (11.0, 8.2, 20, {}), (6.9, 3.9, -60, {}), (13.6, 6.6, 150, {}), (16.9, 4.4, 90, {}),
    (15.4, 12.0, 0, {"z": 0.3}),
    (3.0, 1.68, 180, {"pose": "sit", "seat": 0.47}), (5.0, 2.92, 0, {"pose": "sit", "seat": 0.47}),
    (3.0, 5.92, 0, {"pose": "sit", "seat": 0.47}), (3.9, 11.8, 0, {"pose": "sit"}), (5.4, 9.45, 180, {"pose": "sit"}),
    (15.0, 8.4, 180, {"pose": "sit", "seat": 0.47}), (17.0, 9.3, 180, {"pose": "sit", "seat": 0.47}),
    (18.75, 3.4, 90, {"pose": "sit", "seat": 0.78}),
]:
    add("person", x, y, rot, **kw)

shots = [
    {"frames": 80, "pos": [[10.0, 0.4, 1.6], [10.0, 2.6, 1.6]], "look": [[10.0, 10.0, 2.7], [10.0, 10.0, 2.6]],
     "caption": "입구 · 통로 위의 띠 캐노피 두 장이 안쪽으로 이끈다"},
    {"frames": 80, "pos": [[9.0, 1.2, 1.6], [8.3, 2.4, 1.6]], "look": [[3.6, 3.6, 2.5], [3.6, 4.2, 2.4]],
     "caption": "카페 · 테이블 둘마다 캐노피 한 장이 앉은 자리를 위에서 묶는다"},
    {"frames": 80, "pos": [[4.6, 4.0, 1.2], [4.0, 3.8, 1.2]], "look": [[4.0, 2.3, 4.0], [3.8, 2.1, 4.0]],
     "caption": "카페 자리에 앉아 올려다본 모습 · 아랫면의 결"},
    {"frames": 80, "pos": [[9.2, 7.6, 1.6], [8.5, 8.6, 1.6]], "look": [[3.9, 11.0, 2.4], [3.9, 11.0, 2.3]],
     "caption": "소파 라운지 · 큰 판 한 장이 높은 홀 안에 낮은 자리를 만든다"},
    {"frames": 80, "pos": [[13.6, 4.4, 1.6], [14.6, 5.4, 1.6]], "look": [[16.0, 12.0, 2.6], [16.0, 12.0, 2.5]],
     "caption": "작은 무대 · 무대 위의 표지, 넓은 면이 객석을 향한다"},
    {"frames": 80, "pos": [[13.4, 6.0, 1.6], [14.4, 5.0, 1.6]], "look": [[19.2, 2.8, 2.5], [19.2, 3.2, 2.4]],
     "caption": "창가 바 · 창을 따라 긴 띠 한 장"},
]

lights = [[8.0, 1.6], [8.0, 6.0], [12.6, 2.4], [12.6, 6.4], [15.2, 4.0], [10.0, 11.6], [13.0, 13.0], [19.0, 9.0],
          [1.2, 7.1], [7.4, 7.1], [16.0, 6.0], [10.0, 13.4]]

layout = {
    "schema": "fold-atlas-scenario/1",
    "scenario": "canopy_hall",
    "name": "캐노피 홀",
    "element": "canopy",
    "note": "Plan coordinates in metres. Origin at the south-west inner corner, x east, y north. A canopy's span runs along its local x, its two hung edges along local y; rot turns it about its centre. Furniture rot is the direction its front faces: 0 south, 90 east, 180 north, -90 west. Made by make_canopy_hall.py.",
    "room": {"w": 20.0, "d": 14.0, "h": CEIL, "entry": [8.5, 11.5], "entry_head": 3.0, "walkway": [8.5, 11.5], "canopy_edge": EDGE},
    "windows": [
        {"wall": "W", "from": 0.6, "to": 13.4, "sill": 0.0, "head": 4.2, "kind": "통유리"},
        {"wall": "S", "from": 1.2, "to": 3.6, "sill": 0.9, "head": 3.0, "kind": "창"},
        {"wall": "S", "from": 4.4, "to": 6.8, "sill": 0.9, "head": 3.0, "kind": "창"},
        {"wall": "S", "from": 7.2, "to": 8.5, "sill": 0.0, "head": 3.0, "kind": "통유리"},
        {"wall": "S", "from": 11.5, "to": 12.8, "sill": 0.0, "head": 3.0, "kind": "통유리"},
        {"wall": "S", "from": 14.0, "to": 16.4, "sill": 0.9, "head": 3.0, "kind": "창"},
        {"wall": "E", "from": 1.0, "to": 7.0, "sill": 1.15, "head": 3.6, "kind": "창"},
        {"wall": "N", "from": 1.5, "to": 4.0, "sill": 1.2, "head": 3.4, "kind": "창"},
        {"wall": "N", "from": 5.0, "to": 7.5, "sill": 1.2, "head": 3.4, "kind": "창"},
        {"wall": "N", "from": 9.0, "to": 11.5, "sill": 1.2, "head": 3.4, "kind": "창"},
    ],
    "palette": LOUNGE["palette"],
    "hdri_rotation_deg": LOUNGE.get("hdri_rotation_deg", 0), "hdri_strength": LOUNGE.get("hdri_strength", 0.8),
    "types": types,
    "general_canopy": {"label": "패브릭 돛", "sag": 0.35, "inset": 0.06,
                       "note": "같은 평면 범위를 덮고 네 귀퉁이를 같은 높이(4.15 m)에 줄로 당겨 건 천. 가운데가 0.35 m 처진다"},
    "canopies": canopies,
    "zones": zones,
    "furniture": F,
    "ceiling_lights": lights,
    "camera": {"fps": 24, "lens_mm": 20, "note": "Six shots joined by cuts, each an eased dolly. Frames counted from 1.", "shots": shots},
    "video": {"name": "canopy_hall_compare", "labels": ["일반 캐노피 (패브릭 돛)", "Yoshimura 천장 캐노피"]},
    "look": [
        ["아랫면", "돛은 매끈한 한 면이라 빛이 고르게 번진다. Yoshimura는 삼각 주름마다 밝고 어두운 면이 갈려, 앉아서 올려다보면 결이 보인다"],
        ["깊이", "돛은 당긴 천이라 0.35 m만 처져 천장에 붙은 면으로 읽힌다. Yoshimura는 홈이 닫히는 각도까지 내려와 카페와 라운지 자리를 아래로 감싼다"],
        ["띠 캐노피", "얕게(90°) 접은 띠는 깊이가 0.38 m라 돛과 실루엣이 비슷하다. 차이는 주름의 결과 길이 방향의 리듬이다"],
        ["걸이", "돛은 네 귀퉁이를 당겨 건다. Yoshimura는 긴 두 가장자리만 걸고, 모양은 홈이 정한다"],
    ],
}

# ---------- checks: heights and plan overlaps ----------
rects, ok = [], True
print("id  type    span  length depth lowest  plan")
for c in canopies:
    t = types[c["type"]]
    G = core.build_partition({"n": t["n"], "m": t["m"], "a": t["a"], "alpha_deg": 35}, t["arch_deg"], 1)
    c["_span"], c["_len"] = G["span"], G["height"]
    low = EDGE - G["depth"]
    r = (c["x"] - G["span"] / 2, c["y"] - G["height"] / 2, c["x"] + G["span"] / 2, c["y"] + G["height"] / 2)
    rects.append((c["id"], r))
    need = REACH + (0.3 if c["type"] == "stage" else 0.0)
    flag = "" if low >= need else "  <-- below reach %.2f" % need
    ok &= not flag
    t.update({"span": round(G["span"], 3), "length": round(G["height"], 3), "depth": round(G["depth"], 3), "lowest": round(low, 3),
              "sheet": [round(G["sheet_w"], 2), round(G["sheet_l"], 2)]})
    print("%-3s %-7s %.2f  %.2f   %.2f  %.2f   x %.2f..%.2f y %.2f..%.2f%s" % (c["id"], c["type"], G["span"], G["height"], G["depth"], low, *r[::2], *r[1::2], flag) if False else
          "%-3s %-7s %.2f  %.2f   %.2f  %.2f   x %.2f..%.2f  y %.2f..%.2f%s" % (c["id"], c["type"], G["span"], G["height"], G["depth"], low, r[0], r[2], r[1], r[3], flag))
    if r[0] < 0.2 or r[1] < 0.2 or r[2] > 19.8 or r[3] > 13.8:
        print("    outside the room"); ok = False
for i in range(len(rects)):
    for j in range(i + 1, len(rects)):
        a, b = rects[i][1], rects[j][1]
        if a[0] < b[2] - 0.2 and b[0] < a[2] - 0.2 and a[1] < b[3] - 0.2 and b[1] < a[3] - 0.2:
            print("    overlap", rects[i][0], rects[j][0]); ok = False
for c in canopies:
    c.pop("_span"); c.pop("_len")
json.dump(layout, open(os.path.join(HERE, "canopy_hall_layout.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("written, checks", "ok" if ok else "FAILED")
