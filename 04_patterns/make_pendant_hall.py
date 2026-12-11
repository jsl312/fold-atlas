"""Write 04_patterns/pendant_hall_layout.json: the pendant scenario (Kresling pendants vs fabric drum pendants).

The hall is the Kresling pendant's own space. Each pendant type is the same Kresling tube sized for one use,
and every type stops at the same four lengths (0..3 layers closed). The zones are chosen so the four
lengths mean something: a table under it, a bar, a work table, a sofa group, or an empty event floor.
Palette and outdoor settings are copied from the lounge so all scenarios look alike.
Run: python make_pendant_hall.py   (checks heights, reach, plan spacing, prints a table)
"""
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "05_models", "revit", "FoldAtlas.extension", "lib"))
import foldatlas_core as core

LOUNGE = json.load(open(os.path.join(HERE, "lounge_layout.json"), encoding="utf-8"))
W, D, CEIL = 20.0, 14.0, 4.5
REACH = 2.86            # tall adult (1.85 m) jumping, same rule as the canopy hall (08_simulation/analyze_canopy.py)
STAND_EYE, SIT_EYE = 1.6, 1.2
WIRE_MIN = 0.3          # at least this much wire between ceiling and top ring
PP_STRAIN_MAX = 0.05    # PP sheet: yield about 8 %, keep the snap-through below 5 %

# Each type: Kresling params (h0 = R / 4 keeps the base pendant's proportions), what hangs under it,
# and the clear gap wanted under the open pendant. top is set from those so the open state fits the use.
# under: "furniture" -> a piece of furniture is always under it; "floor" -> the floor is cleared when folded,
# so the fully closed pendant must clear REACH.
types = {
    "table": {"label": "테이블 펜던트", "use": "2인 테이블마다 하나. 식사와 대화", "n": 6, "R": 0.30, "layers": 3, "phi1_deg": 20, "h0": 0.075,
              "under": "furniture", "surface": 0.75, "gap": 0.88, "color": "#D9B45A",
              "stops_use": ["식사. 빛을 테이블 가까이 내려 두 사람의 자리를 묶는다",
                            "마주 앉은 얼굴 위로 올려 대화할 때 시선을 가리지 않는다",
                            "테이블 곁에 서서 이야기하거나 주문받을 때",
                            "테이블을 치우고 청소하거나 자리를 바꿀 때"]},
    "bar":   {"label": "바 펜던트", "use": "창가 바 상판 위. 작고 촘촘하게", "n": 6, "R": 0.18, "layers": 3, "phi1_deg": 20, "h0": 0.045,
              "under": "furniture", "surface": 1.05, "gap": 0.70, "color": "#E0A458",
              "stops_use": ["바 상판에 빛을 모은다. 혼자 앉은 손님의 자리",
                            "앉은 손님 눈높이 위. 창 밖 풍경을 가리지 않는다",
                            "바 뒤에서 일하는 사람의 시야 위",
                            "영업을 마치면 접어 올려 둔다"]},
    "work":  {"label": "작업대 펜던트", "use": "긴 공유 작업대 위에 줄지어. 공부, 워크숍, 발표", "n": 6, "R": 0.25, "layers": 3, "phi1_deg": 20, "h0": 0.0625,
              "under": "furniture", "surface": 0.75, "gap": 0.75, "color": "#9DB06A",
              "stops_use": ["작업과 공부. 손 가까이 빛을 내린다",
                            "노트북과 대화. 마주 앉은 사람이 보인다",
                            "발표. 앉은 사람의 시선이 펜던트 아래로 화면까지 간다",
                            "작업대를 붙이거나 치워 워크숍 바닥을 만들 때"]},
    "lounge": {"label": "라운지 펜던트", "use": "소파 무리의 낮은 탁자 위에 크게 하나", "n": 8, "R": 0.45, "layers": 3, "phi1_deg": 20, "h0": 0.1125,
               "under": "furniture", "surface": 0.42, "gap": 1.05, "color": "#C98B6B",
               "stops_use": ["저녁. 크게 내려와 소파 무리를 낮고 아늑하게 덮는다",
                             "대화. 앉은 눈높이 위로 올려 마주 보이게",
                             "낮. 창으로 빛이 들 때 위로 비켜 둔다",
                             "소파를 옮겨 상영이나 모임을 할 때"]},
    "event": {"label": "행사 펜던트", "use": "비워 쓰는 다목적 바닥 위의 큰 펜던트", "n": 8, "R": 0.50, "layers": 3, "phi1_deg": 20, "h0": 0.125,
              "under": "floor", "surface": 0.75, "gap": 0.90, "color": "#7FA7C9",
              "stops_use": ["연회. 둥근 테이블을 놓고 그 위로 내린다",
                            "강연. 줄지은 의자 위, 앉은 사람의 시선 위",
                            "리셉션. 서 있는 사람의 머리 위",
                            "스탠딩 공연과 모임. 바닥을 비우고 머리 위를 비운다. 뛰어도 닿지 않는다"]},
}
for k, t in types.items():
    t.update({"pattern": "kresling", "element": "pendant"})

zones = [
    {"id": "D1", "name": "카페 테이블", "rect": [0.6, 0.6, 7.8, 6.8], "types": ["table"],
     "role": "2인 테이블 여섯 개마다 펜던트 하나. 높은 홀 안에서 빛을 테이블 위 0.9 m까지 내려 두 사람의 자리를 만든다"},
    {"id": "D2", "name": "공유 작업대", "rect": [12.2, 0.6, 17.2, 6.8], "types": ["work"],
     "role": "긴 작업대 두 개 위에 세 개씩. 낮추면 공부하는 손 조명, 올리면 벽의 화면을 보는 발표 자리"},
    {"id": "D3", "name": "창가 바", "rect": [17.6, 0.6, 19.9, 7.0], "types": ["bar"],
     "role": "창을 따라 작은 펜던트 네 개. 상판 위에 빛을 모으고 앉은 눈높이 위로 올리면 창 밖이 보인다"},
    {"id": "D4", "name": "소파 라운지", "rect": [0.6, 7.6, 7.8, 13.4], "types": ["lounge"],
     "role": "지름 0.9 m의 큰 펜던트 하나가 낮은 탁자 위로 내려와 높은 홀 안에 낮은 자리를 만든다"},
    {"id": "D5", "name": "다목적 플로어", "rect": [12.2, 7.6, 19.6, 13.4], "types": ["event"],
     "role": "가구를 들이고 빼는 바닥. 연회에는 내리고, 스탠딩 행사에는 다 접어 뛰어도 닿지 않는 높이로 올린다"},
]

F = []
def add(kind, x, y, rot=0, **kw):
    F.append(dict(kind=kind, x=round(x, 2), y=round(y, 2), rot=rot, **kw))

pendants = []
def hang(tp, x, y, closed=0):
    pendants.append({"id": "%s%d" % (tp[0].upper(), sum(p["type"] == tp for p in pendants) + 1), "type": tp, "x": x, "y": y, "closed": closed})

# D1 cafe: six two-person tables, chairs north and south
# The scene is an evening. Each pendant sits at the stage its place needs, so few hang at full length:
# occupied cafe tables 1 closed (conversation), empty ones 2; one work table studying (1), the other
# presenting (2); the bar 1; the lounge 1; the event floor cleared, 3.
OCCUPIED = {(2.0, 2.0), (6.4, 4.8), (4.2, 2.0)}
for ty in (2.0, 4.8):
    for tx in (2.0, 4.2, 6.4):
        add("cafe", tx, ty); add("chair", tx, ty - 0.62, 180); add("chair", tx, ty + 0.62, 0)
        hang("table", tx, ty, closed=1 if (tx, ty) in OCCUPIED else 2)
add("plant", 1.0, 6.5); add("plant", 7.4, 0.9)
# D2 work: two long tables running north-south, three chairs a side, a screen on the north edge of the zone
for tx in (13.4, 15.9):
    add("worktable", tx, 3.3, 90)
    for ty in (2.3, 3.3, 4.3):
        add("chair", tx - 0.62, ty, 90); add("chair", tx + 0.62, ty, -90)      # facing the table
        hang("work", tx, ty, closed=1 if tx < 14 else 2)
add("display", 14.65, 6.4, 0)                                                     # free-standing screen on two legs
# D3 window bar along the east glazing
add("counter", 19.45, 3.9, -90)
for ty in (2.4, 3.4, 4.4, 5.4):
    add("barstool", 18.75, ty)
    hang("bar", 19.45, ty, closed=1)
add("plant", 19.4, 6.6)
# D4 sofa lounge, the big pendant over the coffee table at its evening length
add("sofa", 4.2, 12.6, 0); add("coffee", 4.2, 11.2); add("armchair", 3.0, 10.0, 180); add("armchair", 5.4, 10.0, 180)
add("side", 2.0, 12.6); add("plant", 1.0, 13.0); add("plant", 7.4, 8.1)
# (the lounge pendant at stage 1: 1.62 m long, lowest 2.13 m, over the coffee table)
hang("lounge", 4.2, 11.2, closed=1)
# D5 event floor, shown cleared for a standing event: the pendants fully closed
for ty in (9.2, 11.8):
    for tx in (14.2, 17.4):
        hang("event", tx, ty, closed=3)
add("plant", 12.6, 13.1); add("plant", 19.2, 13.1)
# people
for x, y, rot, kw in [
    (10.9, 4.4, 170, {}), (9.6, 7.2, 20, {}), (11.0, 10.6, 160, {}),           # walkway, clear of the camera path (x 10)
    (15.2, 9.4, 30, {}), (15.8, 10.5, 200, {}), (16.6, 11.2, 90, {}), (13.2, 12.8, -40, {}), (15.8, 12.6, 180, {}), (18.6, 10.5, 120, {}),
    (2.0, 1.38, 180, {"pose": "sit", "seat": 0.47}), (2.0, 2.62, 0, {"pose": "sit", "seat": 0.47}),
    (6.4, 5.42, 0, {"pose": "sit", "seat": 0.47}),
    (12.78, 3.3, 90, {"pose": "sit", "seat": 0.47}), (16.52, 2.3, -90, {"pose": "sit", "seat": 0.47}),
    (18.75, 3.4, 90, {"pose": "sit", "seat": 0.78}), (3.8, 12.55, 0, {"pose": "sit"}), (5.4, 10.05, 180, {"pose": "sit"}),
]:
    add("person", x, y, rot, **kw)

lights = [[10.0, 1.6], [10.0, 5.0], [10.0, 8.4], [10.0, 11.8], [9.0, 13.2], [11.2, 13.2], [4.2, 7.2], [15.0, 7.2]]

shots = [
    {"frames": 80, "pos": [[10.0, 0.4, 1.6], [10.0, 2.8, 1.6]], "look": [[10.0, 10.0, 2.4], [10.0, 10.0, 2.4]],
     "caption": "입구 · 저녁, 쓰임마다 펜던트의 크기와 단계가 다르다"},
    {"frames": 80, "pos": [[8.6, 1.2, 1.5], [8.2, 2.6, 1.5]], "look": [[3.0, 3.6, 1.8], [3.0, 4.0, 1.8]],
     "caption": "카페 테이블 · 손님이 앉은 테이블은 1단, 빈 테이블은 2단"},
    {"frames": 80, "pos": [[14.7, 0.6, 1.2], [14.7, 1.4, 1.2]], "look": [[14.7, 6.5, 1.6], [14.7, 6.5, 1.6]],
     "caption": "공유 작업대 · 왼쪽 공부 1단, 오른쪽 발표 2단"},
    {"frames": 80, "pos": [[16.4, 6.8, 1.5], [16.8, 6.0, 1.5]], "look": [[19.4, 2.6, 1.9], [19.4, 3.0, 1.9]],
     "caption": "창가 바 · 작은 펜던트 1단, 상판 위에 빛을 모은다"},
    {"frames": 80, "pos": [[8.8, 8.4, 1.4], [8.2, 9.2, 1.4]], "look": [[4.2, 11.4, 1.8], [4.2, 11.4, 1.8]],
     "caption": "소파 라운지 · 큰 펜던트 1단이 낮은 자리를 비춘다"},
    {"frames": 80, "pos": [[11.4, 8.2, 1.6], [12.2, 8.8, 1.6]], "look": [[16.0, 11.0, 2.9], [16.0, 11.0, 2.9]],
     "caption": "다목적 플로어 · 3단까지 접어 올린 펜던트 아래 스탠딩 행사"},
]

# ---------- each type: the four resting lengths, top ring height, wire and strain ----------
ok = True
print("type    n  R     open   closed  top   wire  strain  lowest (0..3 closed)")
for k, t in types.items():
    d = core.kresling_design(t)
    peak, _ = core.kresling_peak_strain(d)
    L = d["layers"]
    open_len = L * d["h1"]
    top = round(math.ceil((t["surface"] + t["gap"] + open_len) * 20) / 20, 2)     # round up to 5 cm
    t["top_height"] = top
    t["stops"] = []
    for c in range(L + 1):
        length = c * d["h0"] + (L - c) * d["h1"]
        low = top - length
        t["stops"].append({"closed": c, "length": round(length, 3), "lowest": round(low, 3),
                           "above": round(low - t["surface"], 3), "use": t["stops_use"][c]})
    t["diameter"] = round(2 * d["R"], 2)
    t["peak_strain"] = round(peak, 4)
    wire = CEIL - top
    lows = [s["lowest"] for s in t["stops"]]
    print("%-7s %d  %.2f  %.3f  %.3f   %.2f  %.2f  %.1f%%   %s" % (k, d["n"], d["R"], open_len, L * d["h0"], top, wire, peak * 100,
                                                          " / ".join("%.2f" % v for v in lows)))
    if wire < WIRE_MIN - 1e-6:
        print("    wire shorter than %.2f m" % WIRE_MIN); ok = False
    if peak > PP_STRAIN_MAX:
        print("    snap-through strain above %.0f %%" % (PP_STRAIN_MAX * 100)); ok = False
    if t["under"] == "floor" and lows[-1] < REACH:
        print("    fully closed %.2f m is below the jump reach %.2f m" % (lows[-1], REACH)); ok = False
    t.pop("stops_use")

# ---------- each pendant: zone, furniture under it, spacing ----------
SURF_KIND = {"table": "cafe", "work": "worktable", "bar": "counter", "lounge": "coffee"}
zone_of = {tp: z for z in zones for tp in z["types"]}
for p in pendants:
    t = types[p["type"]]; R = t["R"]
    z = zone_of[p["type"]]["rect"]
    if not (z[0] + R <= p["x"] <= z[2] - R and z[1] + R <= p["y"] <= z[3] - R):
        print("    %s outside its zone" % p["id"]); ok = False
    kind = SURF_KIND.get(p["type"])
    if kind:
        under = [f for f in F if f["kind"] == kind and math.hypot(f["x"] - p["x"], f["y"] - p["y"]) < (1.6 if kind in ("worktable", "counter") else 0.1)]
        if not under:
            print("    %s has no %s under it" % (p["id"], kind)); ok = False
    for q in pendants:
        if q is not p and math.hypot(q["x"] - p["x"], q["y"] - p["y"]) < R + types[q["type"]]["R"] + 0.5:
            print("    %s too close to %s" % (p["id"], q["id"])); ok = False
    low = t["stops"][p["closed"]]["lowest"]
    if t["under"] == "floor" and p["closed"] < t["layers"] and not any(f["kind"] == "cafe" and math.hypot(f["x"] - p["x"], f["y"] - p["y"]) < 0.1 for f in F):
        print("    %s hangs low (%.2f m) over an empty floor" % (p["id"], low)); ok = False
for f in F:   # nobody stands inside a pendant's footprint
    if f["kind"] == "person":
        for p in pendants:
            if math.hypot(f["x"] - p["x"], f["y"] - p["y"]) < types[p["type"]]["R"] + 0.3 and f.get("pose") != "sit":
                print("    person at %.1f, %.1f stands under %s" % (f["x"], f["y"], p["id"])); ok = False
for z in zones:
    x0, y0, x1, y1 = z["rect"]
    if x0 < 8.5 < x1 or x0 < 11.5 < x1:
        print("    zone %s crosses the walkway" % z["id"]); ok = False

count = {k: sum(p["type"] == k for p in pendants) for k in types}
print("pendants:", ", ".join("%s %d" % (k, n) for k, n in count.items()), "| total", len(pendants))

layout = {
    "schema": "fold-atlas-scenario/1",
    "scenario": "pendant_hall",
    "name": "펜던트 홀",
    "element": "pendant",
    "note": "Plan coordinates in metres. Origin at the south-west inner corner, x east, y north. A pendant hangs from the ceiling on three wires; its top ring is at the type's top_height and `closed` is how many layers are folded (0 open .. layers). Furniture rot is the direction its front faces: 0 south, 90 east, 180 north, -90 west. Made by make_pendant_hall.py.",
    "room": {"w": W, "d": D, "h": CEIL, "entry": [8.5, 11.5], "entry_head": 3.0, "walkway": [8.5, 11.5]},
    "windows": [
        {"wall": "W", "from": 0.6, "to": 13.4, "sill": 0.0, "head": 4.2, "kind": "통유리"},
        {"wall": "S", "from": 1.2, "to": 3.6, "sill": 0.9, "head": 3.0, "kind": "창"},
        {"wall": "S", "from": 4.4, "to": 6.8, "sill": 0.9, "head": 3.0, "kind": "창"},
        {"wall": "S", "from": 7.2, "to": 8.5, "sill": 0.0, "head": 3.0, "kind": "통유리"},
        {"wall": "S", "from": 11.5, "to": 12.8, "sill": 0.0, "head": 3.0, "kind": "통유리"},
        {"wall": "S", "from": 14.0, "to": 16.4, "sill": 0.9, "head": 3.0, "kind": "창"},
        {"wall": "E", "from": 1.0, "to": 7.0, "sill": 1.15, "head": 3.6, "kind": "창"},
        {"wall": "N", "from": 1.5, "to": 4.0, "sill": 1.2, "head": 3.4, "kind": "창"},
        {"wall": "N", "from": 13.0, "to": 15.5, "sill": 1.2, "head": 3.4, "kind": "창"},
        {"wall": "N", "from": 16.5, "to": 19.0, "sill": 1.2, "head": 3.4, "kind": "창"},
    ],
    "palette": LOUNGE["palette"],
    "hdri_rotation_deg": LOUNGE.get("hdri_rotation_deg", 0), "hdri_strength": LOUNGE.get("hdri_strength", 0.8),
    "reach": REACH,
    "types": types,
    "general_pendant": {"label": "원통 패브릭 펜던트",
                        "note": "같은 자리에 같은 지름의 원통 천 갓을 건다. 길이와 높이는 그 자리의 Kresling이 지금 멈춘 단계와 같게 맞췄다. 다만 원통은 줄 길이로 한 번 정하면 바꾸려면 사다리가 필요하므로, 영상의 모습이 그 자리의 유일한 높이다"},
    "lighting": "night",
    "pendants": pendants,
    "zones": zones,
    "furniture": F,
    "ceiling_lights": lights,
    "camera": {"fps": 24, "lens_mm": 20, "note": "Six shots joined by cuts, each an eased dolly. Frames counted from 1.", "shots": shots},
    "video": {"name": "pendant_hall_compare", "labels": ["일반 펜던트 (원통 패브릭)", "Kresling 펜던트"]},
    "look": [
        ["빛", "저녁, 천장 조명을 낮추고 펜던트만 밝혔다. 원통은 고르게 빛나는 한 면이다. Kresling은 비틀린 삼각 면마다 빛을 받는 각도가 달라 밝고 어두운 결이 돌아가며 생기고, 층마다 고리가 빛의 띠를 끊는다"],
        ["단계", "자리마다 Kresling이 멈춘 단계가 다르다. 손님이 앉은 테이블 1단, 빈 테이블 2단, 공부하는 작업대 1단, 발표하는 작업대 2단, 바와 라운지 1단, 비운 다목적 플로어 3단. 원통은 그 길이에 맞춰 건 것이다"],
        ["고정과 가변", "영상 속 두 홀은 같은 모습이지만, 원통은 이 길이에서 움직이지 않는다. 다음 날 테이블을 치우거나 연회를 열면 Kresling만 손으로 단계를 바꾼다"],
    ],
}
json.dump(layout, open(os.path.join(HERE, "pendant_hall_layout.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("written, checks", "ok" if ok else "FAILED")
