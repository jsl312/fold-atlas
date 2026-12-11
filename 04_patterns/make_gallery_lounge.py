"""Write 04_patterns/gallery_lounge_layout.json: the stool table scenario (Kresling stool tables vs separate furniture).

The pop-up gallery lounge is the stool table's own space. Its plan stays the same, but its use changes with the
week: an everyday cafe lounge, an exhibition, an opening reception. The same 18 stool tables serve all three
by stopping at one of four heights (stool 0.45, side table 0.65, plinth 0.85, high table 1.05 m). The general
product is four separate pieces of furniture at the same heights, so the room needs the largest count of each
kind, and what a mode does not use waits in a storage corner.
Run: python make_gallery_lounge.py   (checks zones, spacing, people, storage, prints a table)
"""
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LOUNGE = json.load(open(os.path.join(HERE, "lounge_layout.json"), encoding="utf-8"))
CALC = json.load(open(os.path.join(ROOT, "05_models", "calc", "kresling_stool.json"), encoding="utf-8"))
W, D, CEIL = 12.0, 10.0, 3.4
GAP = 0.08                    # least clear gap between two pieces of furniture
WALK = (5.0, 7.0)             # the walkway from the entrance to the gallery wall stays clear
STORE = [8.0, 6.2, 11.6, 9.6]

STOPS = CALC["stops"]         # open 0..3 -> height
K_R = 0.25                    # Kresling unit footprint: the base disc
KIND = ["stool", "side", "plinth", "high"]
types = {"stool_table": {
    "label": "Kresling 스툴 테이블", "pattern": "kresling", "element": "column", "color": "#C98B6B",
    **CALC["params"], "footprint_r": K_R, "mass": CALC["mass"]["total"],
    "stops": [{"open": s["open"], "height": s["height"], "use": s["use"]} for s in STOPS]}}

# The general product: four pieces at the same four heights. Footprint radius (for spacing), mass, colour on the plan.
general = {
    "stool":  {"label": "스툴", "height": 0.45, "r": 0.18, "mass": 4.0, "note": "원형 상판 지름 0.36 m, 다리 셋"},
    "side":   {"label": "사이드 테이블", "height": 0.65, "r": 0.22, "mass": 6.0, "note": "원형 상판 지름 0.44 m, 기둥 하나"},
    "plinth": {"label": "전시 좌대", "height": 0.85, "r": 0.29, "mass": 18.0, "note": "흰 MDF 상자 0.40 × 0.40 m"},
    "high":   {"label": "하이 테이블", "height": 1.05, "r": 0.30, "mass": 14.0, "note": "원형 상판 지름 0.60 m, 무거운 받침"},
}
COL = {"stool": "#C98B6B", "side": "#D9B45A", "plinth": "#9DB06A", "high": "#7FA7C9"}
for k, g in general.items():
    g["color"] = COL[k]

zones = [
    {"id": "G1", "name": "창가 라운지", "rect": [0.5, 0.5, 4.8, 6.0],
     "role": {"daily": "스툴 셋과 사이드 테이블 하나를 한 무리로 셋", "exhibit": "쇼윈도를 따라 높이가 다른 좌대 넷, 뒤에 쉬는 스툴", "reception": "하이 테이블 여섯"}},
    {"id": "G2", "name": "중앙 홀", "rect": [7.2, 0.5, 11.5, 6.0],
     "role": {"daily": "사이드 테이블과 스툴 한 쌍씩 셋. 혼자 오는 손님", "exhibit": "좌대 여섯에 도자기, 뒤에 쉬는 스툴", "reception": "하이 테이블 여섯"}},
    {"id": "G3", "name": "벽 갤러리", "rect": [0.5, 6.6, 7.6, 9.5],
     "role": {"daily": "벽의 그림을 걸어 둔다", "exhibit": "그림 앞 좌대 둘", "reception": "벽을 따라 스툴 여섯. 오래 서 있기 힘든 사람의 자리"}},
    {"id": "G4", "name": "보관", "rect": STORE,
     "role": {"daily": "일반 가구는 좌대와 하이 테이블을 둔다", "exhibit": "일반 가구는 남는 스툴, 사이드 테이블, 하이 테이블을 둔다", "reception": "일반 가구는 좌대, 사이드 테이블, 남는 스툴을 둔다"}},
]


def around(cx, cy, r, angles):
    return [(round(cx + r * math.cos(math.radians(a)), 2), round(cy + r * math.sin(math.radians(a)), 2)) for a in angles]


def face(px, py, tx, ty):
    return round(math.degrees(math.atan2(ty - py, tx - px)) + 90.0, 1)


SIT = {"pose": "sit", "seat": 0.47}
modes = []

# ---------- everyday: cafe lounge ----------
U, P = [], []
for cx, cy in ((1.5, 1.8), (3.8, 1.8), (2.6, 4.6)):
    U.append((cx, cy, 1))
    for i, (x, y) in enumerate(around(cx, cy, 0.66, (90, 210, 330))):
        U.append((x, y, 0))
        if i < 2 and (cx, cy) != (2.6, 4.6):
            P.append(dict(SIT, x=x, y=y, rot=face(x, y, cx, cy)))
for cx, cy in ((8.4, 1.8), (10.6, 1.8), (9.5, 4.4)):
    U.append((cx, cy, 1))
    x, y = round(cx + 0.62, 2), cy
    U.append((x, y, 0))
    if cx != 10.6:
        P.append(dict(SIT, x=x, y=y, rot=face(x, y, cx, cy)))
P += [{"x": 2.0, "y": 7.6, "rot": 180}, {"x": 4.0, "y": 7.8, "rot": 175}, {"x": 6.5, "y": 3.0, "rot": 200}]
modes.append({"id": "daily", "name": "평소", "title": "카페 라운지", "when": "평일 낮", "units": U, "people": P,
              "objects": [{"kind": "cup", "on": i} for i in (0, 4, 12, 14)]})

# ---------- exhibition ----------
U, P, OBJ = [], [], []
for x, o in zip((1.0, 2.1, 3.2, 4.3), (1, 2, 3, 2)):           # stepped window display along the storefront
    OBJ.append({"kind": "vase", "on": len(U)})
    U.append((x, 1.1, o))
for y in (2.2, 4.0):
    for x in (8.0, 9.5, 11.0):
        OBJ.append({"kind": "vase", "on": len(U)})
        U.append((x, y, 2))
for x in (2.4, 5.6):                                            # plinths in front of the gallery wall
    OBJ.append({"kind": "vase", "on": len(U)})
    U.append((x, 8.3, 2))
for x in (1.4, 2.2, 3.0):
    U.append((x, 5.2, 0))
for x in (8.0, 8.8, 9.6):
    U.append((x, 5.4, 0))
P += [{"x": 1.6, "y": 2.1, "rot": 0}, {"x": 2.9, "y": 2.4, "rot": 350}, {"x": 8.75, "y": 3.1, "rot": 120},
      {"x": 10.25, "y": 3.0, "rot": 210}, {"x": 10.6, "y": 5.0, "rot": 30}, {"x": 4.0, "y": 7.6, "rot": 180},
      dict(SIT, x=2.2, y=5.2, rot=0), dict(SIT, x=8.8, y=5.4, rot=0)]
modes.append({"id": "exhibit", "name": "전시", "title": "도자기 전시", "when": "주말 전시 기간", "units": U, "people": P, "objects": OBJ})

# ---------- reception ----------
U, P, OBJ = [], [], []
for y in (1.8, 4.4):
    for x in (1.3, 2.75, 4.2):
        U.append((x, y, 3))
    for x in (7.9, 9.4, 10.9):
        U.append((x, y, 3))
for x in (2.4, 3.2, 4.0, 5.4, 6.2, 7.0):
    U.append((x, 9.0, 0))
for i, (x, y, _o) in enumerate(U[:12]):
    OBJ.append({"kind": "cup", "on": i})
    for a in ((200, 340) if i % 3 else (270,)):
        px, py = x + 0.6 * math.cos(math.radians(a)), y + 0.6 * math.sin(math.radians(a))
        P.append({"x": round(px, 2), "y": round(py, 2), "rot": face(px, py, x, y)})
P += [dict(SIT, x=3.2, y=9.0, rot=0), dict(SIT, x=6.2, y=9.0, rot=0)]
modes.append({"id": "reception", "name": "리셉션", "title": "전시 오프닝", "when": "금요일 저녁", "units": U, "people": P, "objects": OBJ})
# ---------- general furniture: the same places, plus storage ----------
ok = True
need = {k: max(sum(1 for u in m["units"] if u[2] == i) for m in modes) for i, k in enumerate(KIND)}
total_general = sum(need.values())
count_k = len(modes[0]["units"])
for m in modes:
    if len(m["units"]) != count_k:
        print("    mode %s uses %d units, not %d" % (m["id"], len(m["units"]), count_k)); ok = False
store_cells = []
x0, y0, x1, y1 = STORE
for m in modes:
    used = {k: sum(1 for u in m["units"] if KIND[u[2]] == k) for k in KIND}
    left = []
    for k in ("high", "plinth", "side", "stool"):
        left += [k] * (need[k] - used[k])
    cells, cx, top, row_h = [], x0 + 0.1, y1 - 0.1, 0.0
    for k in left:                                              # pack the stored pieces in rows from the back wall
        r = general[k]["r"]
        if cx + 2 * r > x1 - 0.1:
            cx, top = x0 + 0.1, top - row_h - 0.04
            row_h = 0.0
        cells.append({"kind": k, "x": round(cx + r, 2), "y": round(top - r, 2)})
        cx += 2 * r + 0.04
        row_h = max(row_h, 2 * r)
    if cells and min(c["y"] - general[c["kind"]]["r"] for c in cells) < y0 - 1e-6:
        print("    storage overflows in %s" % m["id"]); ok = False
    m["stored"] = cells
    m["stored_count"] = len(cells)

# ---------- checks ----------
def zone_of(x, y):
    for z in zones:
        a, b, c, d = z["rect"]
        if a <= x <= c and b <= y <= d:
            return z["id"]
    return None


for m in modes:
    items = [(x, y, max(K_R, general[KIND[o]]["r"]), "unit") for x, y, o in m["units"]]
    for i, (x, y, r, _) in enumerate(items):
        z = zone_of(x, y)
        if z is None or z == "G4":
            print("    %s unit %d at %.1f, %.1f is outside the zones" % (m["id"], i, x, y)); ok = False
        if WALK[0] < x < WALK[1] and y < 8.2:
            print("    %s unit %d in the walkway" % (m["id"], i)); ok = False
        for j in range(i):
            xj, yj, rj, _ = items[j]
            if math.hypot(x - xj, y - yj) < r + rj + GAP:
                print("    %s units %d and %d overlap (%.2f m)" % (m["id"], i, j, math.hypot(x - xj, y - yj))); ok = False
    for p in m["people"]:
        if p.get("pose") == "sit":
            if not any(abs(p["x"] - x) < 0.01 and abs(p["y"] - y) < 0.01 and o == 0 for x, y, o in m["units"]):
                print("    %s seated person at %.1f, %.1f has no stool" % (m["id"], p["x"], p["y"])); ok = False
            continue
        for x, y, o in m["units"]:
            if math.hypot(p["x"] - x, p["y"] - y) < K_R + 0.2:
                print("    %s person at %.1f, %.1f stands in a unit" % (m["id"], p["x"], p["y"])); ok = False

# moving between modes, counted the same way for both: every piece whose spot changes, inside the room or to and from
# storage. A piece stays only if the next mode has the same kind (any stool table, for Kresling) within 5 cm of it.
# Not counted: reshuffling inside the storage corner, carrying distance, and whether a piece is carried or rolled.
def staying(pa, pb):
    return sum(1 for x, y in pb if any(math.hypot(x - u, y - v) < 0.05 for u, v in pa))


order =["daily", "exhibit", "reception", "daily"]
moves = []
for a, b in zip(order[:-1], order[1:]):
    ma, mb = [m for m in modes if m["id"] == a][0], [m for m in modes if m["id"] == b][0]
    ua = {k: sum(1 for u in ma["units"] if KIND[u[2]] == k) for k in KIND}
    ub = {k: sum(1 for u in mb["units"] if KIND[u[2]] == k) for k in KIND}
    carried = sum(abs(ub[k] - ua[k]) for k in KIND)
    hs = sorted(u[2] for u in ma["units"]), sorted(u[2] for u in mb["units"])
    height_changes = sum(abs(x - y) for x, y in zip(*hs))          # least layer clicks to turn one height mix into the other
    spots = lambda m, k=None: [(u[0], u[1]) for u in m["units"] if k is None or KIND[u[2]] == k]
    moved = {k: max(ua[k], ub[k]) - staying(spots(ma, k), spots(mb, k)) for k in KIND}
    k_moved = count_k - staying(spots(ma), spots(mb))
    moves.append({"from": a, "to": b,
                  "general_moved": sum(moved.values()), "general_stored": carried,      # stored: of those, to or from storage
                  "general_kg": round(sum(moved[k] * general[k]["mass"] for k in KIND), 1),
                  "kresling_moved": k_moved, "kresling_kg": round(k_moved * CALC["mass"]["total"], 1),
                  "kresling_clicks": height_changes})

print("mode       units  stool side plinth high  stored(general)")
for m in modes:
    c = [sum(1 for u in m["units"] if u[2] == i) for i in range(4)]
    print("%-10s %5d  %5d %4d %6d %4d  %d" % (m["id"], len(m["units"]), c[0], c[1], c[2], c[3], m["stored_count"]))
print("general furniture needed:", need, "total", total_general, "| Kresling units", count_k)
for mv in moves:
    print("%s -> %s: general moves %d pieces (%.0f kg), %d of them to/from storage; Kresling moves %d (%.0f kg) + %d layer clicks" % (
        mv["from"], mv["to"], mv["general_moved"], mv["general_kg"], mv["general_stored"],
        mv["kresling_moved"], mv["kresling_kg"], mv["kresling_clicks"]))
store_area = (STORE[2] - STORE[0]) * (STORE[3] - STORE[1])
print("storage corner %.1f m2" % store_area)

for m in modes:
    m["units"] = [{"id": "U%d" % (i + 1), "x": x, "y": y, "open": o} for i, (x, y, o) in enumerate(m["units"])]

art = [{"wall": "N", "at": a, "w": w, "h": h, "z": 1.55, "color": c} for a, w, h, c in
       ((1.6, 1.4, 1.0, "#C7764F"), (3.9, 1.0, 1.2, "#3E5C76"), (6.2, 1.8, 1.1, "#D9B45A"))]
art += [{"wall": "W", "at": a, "w": 1.1, "h": 0.85, "z": 1.5, "color": c} for a, c in ((3.0, "#A04B3C"), (7.8, "#5D7A8C"))]
art += [{"wall": "E", "at": a, "w": 1.2, "h": 0.9, "z": 1.5, "color": c} for a, c in ((2.2, "#B89A6A"), (4.4, "#4E6A52"))]
furniture = [{"kind": "plant", "x": 0.85, "y": 6.2, "rot": 0}, {"kind": "plant", "x": 11.15, "y": 5.75, "rot": 0},
             {"kind": "plant", "x": 0.85, "y": 9.15, "rot": 0}, {"kind": "plant", "x": 7.6, "y": 9.2, "rot": 0}]

shots = [
    {"mode": "daily", "frames": 80, "pos": [[6.0, 7.9, 1.75], [6.0, 6.9, 1.75]], "look": [[6.0, 1.0, 0.7], [6.0, 1.0, 0.7]],
     "caption": "평소 · 카페 라운지. 갤러리 벽에서 쇼윈도 쪽으로"},
    {"mode": "daily", "frames": 80, "pos": [[5.6, 5.6, 1.5], [5.2, 5.0, 1.5]], "look": [[2.4, 1.9, 0.5], [2.4, 2.1, 0.5]],
     "caption": "평소 · 창가 라운지. 0.45 m 스툴 셋에 0.65 m 테이블 하나"},
    {"mode": "exhibit", "frames": 80, "pos": [[6.2, 3.4, 1.5], [6.0, 2.8, 1.5]], "look": [[2.4, 1.1, 0.8], [2.6, 1.1, 0.8]],
     "caption": "전시 · 쇼윈도. 0.65 / 0.85 / 1.05 m 계단 진열"},
    {"mode": "exhibit", "frames": 80, "pos": [[6.4, 0.7, 1.6], [6.8, 1.4, 1.6]], "look": [[9.6, 3.6, 0.8], [9.6, 3.6, 0.8]],
     "caption": "전시 · 중앙 홀. 0.85 m 좌대 여섯에 도자기"},
    {"mode": "reception", "frames": 80, "pos": [[6.0, 7.9, 1.75], [6.0, 6.9, 1.75]], "look": [[6.0, 1.0, 0.7], [6.0, 1.0, 0.7]],
     "caption": "리셉션 · 같은 자리에서. 1.05 m 하이 테이블 열둘"},
    {"mode": "reception", "frames": 80, "pos": [[6.6, 4.6, 1.65], [7.0, 5.4, 1.65]], "look": [[9.8, 8.2, 0.6], [9.8, 8.2, 0.6]],
     "caption": "보관 구역 · 일반 가구는 쓰지 않는 가구가 쌓이고, 스툴 테이블 쪽은 비어 있다"},
]
layout = {
    "schema": "fold-atlas-scenario/1",
    "scenario": "gallery_lounge",
    "name": "팝업 갤러리 라운지",
    "element": "column",
    "note": "Plan coordinates in metres. Origin at the south-west inner corner, x east, y north. The room is the same in every mode; each mode places the 18 stool tables with `open` = layers open (0 stool .. 3 high table). The general furniture stands at the same places and heights, and what a mode does not use waits in the storage corner (`stored`). Furniture rot is the direction its front faces: 0 south, 90 east, 180 north, -90 west. Made by make_gallery_lounge.py.",
    "room": {"w": W, "d": D, "h": CEIL, "entry": [5.0, 7.0], "entry_head": 2.8, "walkway": list(WALK)},
    "windows": [
        {"wall": "S", "from": 0.3, "to": 5.0, "sill": 0.0, "head": 2.9, "kind": "쇼윈도"},
        {"wall": "S", "from": 7.0, "to": 11.7, "sill": 0.0, "head": 2.9, "kind": "쇼윈도"},
    ],
    "palette": dict(LOUNGE["palette"], floor="#8F8A82", wall="#F1EEE8"),
    "hdri_rotation_deg": LOUNGE.get("hdri_rotation_deg", 0), "hdri_strength": LOUNGE.get("hdri_strength", 0.8),
    "types": types,
    "general": general,
    "general_needed": need,
    "general_total": total_general,
    "units_total": count_k,
    "store": {"rect": STORE, "area": round(store_area, 1)},
    "moves": moves,
    "modes": modes,
    "zones": zones,
    "art": art,
    "furniture": furniture,
    "ceiling_lights": [[x, y] for x in (2.0, 6.0, 10.0) for y in (2.0, 5.0, 8.0)],
    "camera": {"fps": 24, "lens_mm": 20, "note": "Six shots joined by cuts, two per mode. Frames counted from 1.", "shots": shots},
    "video": {"name": "gallery_lounge_compare", "labels": ["일반 가구 (네 가지를 따로)", "Kresling 스툴 테이블"]},
    "look": [
        ["같은 자리", "두 영상의 가구는 같은 자리, 같은 높이다. 왼쪽은 높이마다 다른 가구, 오른쪽은 같은 스툴 테이블이 높이만 바꾼 것이다"],
        ["모드가 바뀔 때", "일반 가구는 다음 모드에 쓰지 않는 가구를 보관 구역으로 옮기고 필요한 것을 꺼낸다. 스툴 테이블은 보관 구역을 오가지 않지만, 위판을 돌려 높이를 바꾼 뒤 18개를 모두 새 자리로 옮긴다. 하나가 약 25 kg이라 옮기는 무게의 합은 일반 가구보다 크다"],
        ["보관 구역", "마지막 장면에서 왼쪽 보관 구역에는 좌대와 사이드 테이블이 쌓여 있고, 오른쪽은 비어 있다. 비운 자리는 코트 걸이나 작은 판매대로 쓸 수 있다"],
    ],
}
json.dump(layout, open(os.path.join(HERE, "gallery_lounge_layout.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("written, checks", "ok" if ok else "FAILED")
