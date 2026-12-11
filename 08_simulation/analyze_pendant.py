"""Fold Atlas - aggregate the pendant-hall persona reactions and check reach, head height, glare and wire load.

The same 150 personas as the lounge (personas.json) meet the pendant hall twice:
S = general pendant (fabric drum, fixed length), C = Kresling pendant (four self-locking lengths).
Facts they react to: design_sheet_pendant.md.

Inputs : personas.json, pendant/reactions_01..06.json, ../04_patterns/pendant_hall_layout.json
Outputs: results_pendant.json (for the web page), results_pendant.md (for the report); then runs 07_site/build.py

Run (any Python 3):  python analyze_pendant.py
"""
import glob, json, math, os, sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

EMO = ["편안함", "불안", "호기심", "답답함"]
ZONES = {"D0": "입구 통로", "D1": "카페 테이블", "D2": "공유 작업대", "D3": "창가 바", "D4": "소파 라운지", "D5": "다목적 플로어"}
ACTS = ["look_up", "point", "photo", "sit_under", "stay", "read", "adjust", "ask", "touch", "pull", "play", "avoid", "pass"]
RISKS = ["bump", "pull", "glare", "overstim", "click", "dim", "mismatch", "cant_reach"]
GROUPS = ["유아", "초등생", "청소년", "대학생", "성인", "노년"]
NEEDS_SHORT = {"휠체어 사용": "휠체어", "지팡이나 보행기 사용": "보행 보조", "유모차를 밂": "유모차", "저시력": "저시력",
               "난청": "난청", "소리·촉감에 민감 (자폐 스펙트럼 등)": "감각 민감", "쉽게 산만해짐": "산만",
               "불안이 큰 편": "불안", "한국어가 서툰 외국인 방문자": "외국인"}
G = 9.81
LED_DROP = 0.05                       # LED sits 5 cm below the top ring (lounge.py)
CHILD_KG = 20.0                       # a child hanging from the lower ring
# base pendant (pendant.json): R 0.30 hexagon, open length 1.362 m -> PP 0.78 kg, 4 rings 0.79 kg, LED and driver 0.45 kg
BASE = {"R": 0.3, "n": 6, "open": 1.362, "pp": 0.78, "rings": 0.79, "led": 0.45}
# eye height and how far the eye sits from the pendant axis, by type
EYE = {"table": ("2인 테이블에 앉은 눈", 1.20, 0.45), "work": ("작업대에 앉은 눈", 1.20, 0.60),
       "bar": ("바 의자에 앉은 눈", 1.55, 0.50), "lounge": ("소파에 앉은 눈", 1.05, 1.10),
       "event": ("서 있는 눈", 1.60, 1.00)}

personas = {p["id"]: p for p in json.load(open(os.path.join(HERE, "personas.json"), encoding="utf-8"))["personas"]}
reactions = []
for f in sorted(glob.glob(os.path.join(HERE, "pendant", "reactions_*.json"))):
    reactions += json.load(open(f, encoding="utf-8"))
ids = [r["id"] for r in reactions]
assert len(ids) == len(set(ids)) == len(personas), "every persona must appear exactly once"


def unpack(v):
    zone, first, emo, acts, risk, quote = v
    assert zone in ZONES and len(emo) == 4 and all(1 <= e <= 5 for e in emo)
    assert all(a in ACTS for a in acts), acts
    assert risk[0] in RISKS + ["none"] and 0 <= risk[1] <= 3
    return {"zone": zone, "first": first, "emo": emo, "acts": acts, "risk": risk[0], "sev": risk[1], "quote": quote}


rows = [{"p": personas[r["id"]], "S": unpack(r["s"]), "C": unpack(r["c"])} for r in reactions]


def mean(xs):
    return round(sum(xs) / len(xs), 2) if xs else None


def block(sub):
    s = [mean([x["S"]["emo"][k] for x in sub]) for k in range(4)]
    c = [mean([x["C"]["emo"][k] for x in sub]) for k in range(4)]
    return {"n": len(sub), "S": s, "C": c, "delta": [round(c[k] - s[k], 2) if sub else None for k in range(4)]}


by_group = {g: block([x for x in rows if x["p"]["age_group"] == g]) for g in GROUPS}
by_need = {short: block([x for x in rows if full in x["p"]["needs"]]) for full, short in NEEDS_SHORT.items()}
by_need["해당 없음"] = block([x for x in rows if not x["p"]["needs"]])
overall = block(rows)


def score(e):
    return e[0] - e[1] - e[3]


better = sum(1 for x in rows if score(x["C"]["emo"]) > score(x["S"]["emo"]))
worse = sum(1 for x in rows if score(x["C"]["emo"]) < score(x["S"]["emo"]))
same = len(rows) - better - worse

acts = {c: Counter(a for x in rows for a in x[c]["acts"]) for c in "SC"}
acts_by_group = {g: {c: Counter(a for x in rows if x["p"]["age_group"] == g for a in x[c]["acts"]) for c in "SC"}
                 for g in GROUPS}

risk = {c: {k: {"n": 0, "sev": 0} for k in RISKS} for c in "SC"}
risk_list = []
for x in rows:
    for c in "SC":
        v = x[c]
        if v["risk"] != "none":
            risk[c][v["risk"]]["n"] += 1
            risk[c][v["risk"]]["sev"] += v["sev"]
            p = x["p"]
            risk_list.append({"cond": c, "id": p["id"], "name": p["name"], "age": p["age"], "group": p["age_group"],
                              "needs": [NEEDS_SHORT[n] for n in p["needs"]], "zone": v["zone"], "risk": v["risk"],
                              "sev": v["sev"], "quote": v["quote"], "first": v["first"]})
risk_by_zone = {c: {z: Counter() for z in ZONES} for c in "SC"}
for r in risk_list:
    risk_by_zone[r["cond"]][r["zone"]][r["risk"]] += 1
zone_use = {c: Counter(x[c]["zone"] for x in rows) for c in "SC"}

# ---------- physics ----------
layout = json.load(open(os.path.join(ROOT, "04_patterns", "pendant_hall_layout.json"), encoding="utf-8"))
T = layout["types"]
count = Counter(p["type"] for p in layout["pendants"])
# the evening's places: one column per (type, closed stage) that hangs in the hall
places = sorted({(p["type"], p["closed"]) for p in layout["pendants"]}, key=lambda tc: (list(T).index(tc[0]), tc[1]))
place_info = [{"type": t, "closed": c, "label": "%s %d단" % (T[t]["label"].replace(" 펜던트", ""), c),
               "lowest": round(T[t]["stops"][c]["lowest"], 2), "n": sum(1 for p in layout["pendants"] if (p["type"], p["closed"]) == (t, c))}
              for t, c in places]

# (a) reach: who can grab the lower ring tonight. Standing reach 1.33 h (+ jump); seated overhead reach = seat + 0.77 h
REACHERS = [("유아 (1.10 m) 점프", 1.33 * 1.10 + 0.15), ("초등생 (1.50 m) 점프", 1.33 * 1.50 + 0.30),
            ("의자에 앉은 어른 (1.70 m)", 0.45 + 0.77 * 1.70), ("휠체어 사용자 (1.65 m)", 0.50 + 0.77 * 1.65),
            ("서 있는 어른 (1.70 m)", 1.33 * 1.70), ("서 있는 키 큰 어른 (1.85 m)", 1.33 * 1.85),
            ("목마 탄 아이 (어른 1.85 m 어깨, 1.30 m)", 0.82 * 1.85 + 0.77 * 1.30),
            ("의자 위에 선 초등생 (1.50 m + 0.45)", 1.33 * 1.50 + 0.45)]
reach_rows = [{"who": w, "reach": round(r, 2), "margin": [round(pl["lowest"] - r, 2) for pl in place_info]}
              for w, r in REACHERS]

# (b) head height: how low each pendant comes when someone opens (or pulls down) every layer
HEADS = [("초등생 1.30", 1.30), ("어른 1.70", 1.70), ("키 큰 어른 1.85", 1.85)]
stages = {}
for k, t in T.items():
    st = [round(s["lowest"], 2) for s in t["stops"]]
    stages[k] = {"label": t["label"], "lowest": st, "step": round(st[1] - st[0], 2),
                 "under": t["under"], "below_head": [sum(1 for _, h in HEADS if lo < h) for lo in st]}

# (c) glare: from how far off the axis a seated (or standing) eye sees the LED straight through the open bottom
glare = {}
for k, t in T.items():
    who, eye, seat = EYE[k]
    led = t["top_height"] - LED_DROP
    row = []
    for s in t["stops"]:
        if eye >= s["lowest"]:
            row.append(None)                                   # eye above the rim: the LED is hidden
        else:
            row.append(round(t["R"] * (led - eye) / (s["length"] - LED_DROP), 2))
    glare[k] = {"label": t["label"], "who": who, "eye": eye, "seat": seat, "d_max": row,
                "sees": [d is not None and seat < d for d in row]}

# (d) weight and wire load, scaled from the base pendant by perimeter and length
wire = {}
per0 = 2 * BASE["n"] * BASE["R"] * math.sin(math.pi / BASE["n"])
for k, t in T.items():
    per = 2 * t["n"] * t["R"] * math.sin(math.pi / t["n"])
    open_len = t["stops"][0]["length"]
    pp = BASE["pp"] * (per / per0) * (open_len / BASE["open"])
    rings = BASE["rings"] * per / per0
    led = BASE["led"] * (t["R"] / BASE["R"]) ** 2
    m = pp + rings + led
    wire[k] = {"label": t["label"], "count": count[k], "mass": round(m, 2), "N_per_wire": round(m * G / 3, 1),
               "N_one_broken": round(m * G / 2, 1), "N_child": round((m + CHILD_KG) * G / 3)}

pull_events = Counter(r["zone"] for r in risk_list if r["cond"] == "C" and r["risk"] == "pull")
physics = {"places": place_info, "reach": reach_rows, "stages": stages, "heads": [h for h in HEADS],
           "glare": glare, "wire": wire, "pull_events_C": dict(pull_events)}

# persona cards: a spread of ages, needs and outcomes
pick = ["P022", "P091", "P149", "P056", "P086", "P120", "P018", "P006", "P052", "P072",
        "P061", "P078", "P105", "P012", "P010", "P129", "P060", "P125"]
cards = []
for pid in pick:
    x = next(r for r in rows if r["p"]["id"] == pid)
    p = x["p"]
    cards.append({"id": pid, "name": p["name"], "age": p["age"], "group": p["age_group"],
                  "needs": [NEEDS_SHORT[n] for n in p["needs"]], "purpose": p["purpose"],
                  "S": {k: x["S"][k] for k in ("zone", "first", "emo", "acts", "risk", "sev", "quote")},
                  "C": {k: x["C"][k] for k in ("zone", "first", "emo", "acts", "risk", "sev", "quote")}})

out = {"note": "Synthetic personas and generated reactions. A design probe, not measured data.",
       "scenario": "pendant_hall", "S_label": "일반 펜던트 (원통 패브릭)", "C_label": "Kresling 펜던트",
       "n": len(rows), "emotions": EMO, "zones": ZONES, "overall": overall, "by_group": by_group, "by_need": by_need,
       "better": better, "worse": worse, "same": same,
       "acts": {c: dict(acts[c]) for c in "SC"},
       "acts_by_group": {g: {c: dict(v) for c, v in d.items()} for g, d in acts_by_group.items()},
       "risk": risk, "risk_by_zone": {c: {z: dict(v) for z, v in d.items()} for c, d in risk_by_zone.items()},
       "zone_use": {c: dict(v) for c, v in zone_use.items()},
       "physics": physics, "cards": cards,
       "risk_list": sorted(risk_list, key=lambda r: (-r["sev"], r["cond"], r["id"]))}
json.dump(out, open(os.path.join(HERE, "results_pendant.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ---------- report ----------
L = ["# 페르소나 반응 시뮬레이션 결과: 펜던트 홀", "",
     "라운지, 캐노피 홀과 같은 합성 페르소나 %d명이 같은 펜던트 홀을 일반 펜던트(S, 원통 패브릭)와 Kresling 펜던트(C)로 한 번씩 겪었을 때의 반응이다. 실제 측정값이 아니라 설계를 점검하기 위한 가상 실험이다. 반응의 근거는 [design_sheet_pendant.md](design_sheet_pendant.md)." % len(rows), "",
     "## 1. 한눈에", "", "| | 원통 S | Kresling C | 차이 |", "|---|---|---|---|"]
for k, e in enumerate(EMO):
    L.append("| %s | %.2f | %.2f | %+.2f |" % (e, overall["S"][k], overall["C"][k], overall["delta"][k]))
L += ["", "Kresling에서 더 편했던 사람 %d명, 더 불편했던 사람 %d명, 같았던 사람 %d명 (편안함 − 불안 − 답답함 기준)." % (better, worse, same), "",
      "## 2. 나이대별 차이 (C − S)", "", "| 나이대 | 인원 | 편안함 | 불안 | 호기심 | 답답함 |", "|---|---|---|---|---|---|"]
for g in GROUPS:
    b = by_group[g]
    L.append("| %s | %d | %+.2f | %+.2f | %+.2f | %+.2f |" % ((g, b["n"]) + tuple(b["delta"])))
L += ["", "## 3. 몸과 감각, 성향별 차이 (C − S)", "", "| 특성 | 인원 | 편안함 | 불안 | 호기심 | 답답함 |", "|---|---|---|---|---|---|"]
for k, b in by_need.items():
    if b["n"]:
        L.append("| %s | %d | %+.2f | %+.2f | %+.2f | %+.2f |" % ((k, b["n"]) + tuple(b["delta"])))
L += ["", "## 4. 행동 (언급 횟수)", "", "| 행동 | S | C |", "|---|---|---|"]
for a in ACTS:
    L.append("| %s | %d | %d |" % (a, acts["S"][a], acts["C"][a]))
L += ["", "## 5. 위험", "", "| 위험 | S 건수 | C 건수 | S 심각도 합 | C 심각도 합 |", "|---|---|---|---|---|"]
for k in RISKS:
    L.append("| %s | %d | %d | %d | %d |" % (k, risk["S"][k]["n"], risk["C"][k]["n"], risk["S"][k]["sev"], risk["C"][k]["sev"]))
L += ["", "### 심각도 2 이상", ""]
for r in out["risk_list"]:
    if r["sev"] >= 2:
        L.append("- %s %s %s (%d세%s) · %s · %s %d · \"%s\"" % (r["cond"], r["id"], r["name"], r["age"],
                 (", " + ", ".join(r["needs"])) if r["needs"] else "", ZONES[r["zone"]], r["risk"], r["sev"], r["quote"]))
L += ["", "## 6. 물리 점검", "", "### 손 닿음 (오늘 저녁 단계)", "",
      "아래 고리까지 남는 거리(m). 음수면 고리를 잡을 수 있다. 서서 닿는 높이 1.33 × 키 (+ 점프), 앉아서는 의자 높이 + 0.77 × 키.", "",
      "| 누가 | 손 높이 m | " + " | ".join("%s (%.2f)" % (pl["label"], pl["lowest"]) for pl in place_info) + " |",
      "|---|---|" + "---|" * len(place_info)]
for r in reach_rows:
    L.append("| %s | %.2f | " % (r["who"], r["reach"]) + " | ".join("%+.2f" % m for m in r["margin"]) + " |")
L += ["", "Kresling에서 pull 반응: " + ", ".join("%s %d건" % (ZONES[z], n) for z, n in sorted(pull_events.items())), "",
      "### 머리 높이 (한 층씩 펼 때 가장 낮은 곳)", "",
      "괄호는 그 높이보다 키가 큰 사람의 수 (초등생 1.30, 어른 1.70, 키 큰 어른 1.85 m 중).", "",
      "| 펜던트 | 한 층 펼 때 내려오는 길이 | 3층 접힘 | 2층 | 1층 | 다 펼침 |", "|---|---|---|---|---|---|"]
for k, s in stages.items():
    cells = ["%.2f (%d)" % (s["lowest"][i], s["below_head"][i]) for i in (3, 2, 1, 0)]
    L.append("| %s | %.2f m | %s |" % (s["label"], s["step"], " | ".join(cells)))
L += ["", "### 눈부심 (LED가 바로 보이는 거리)", "",
      "LED는 위 고리 5 cm 아래, 아래는 열려 있다. 눈이 펜던트 축에서 이 거리 안에 있으면 열린 아래로 LED가 바로 보인다. `-`는 눈이 아래 끝보다 높아 보이지 않음. 굵게 표시한 것은 자리가 그 안에 든다.", "",
      "| 펜던트 | 눈 (높이, 축에서) | 다 펼침 | 1층 | 2층 | 3층 접힘 |", "|---|---|---|---|---|---|"]
for k, g in glare.items():
    cells = []
    for d, s in zip(g["d_max"], g["sees"]):
        cells.append("-" if d is None else ("**%.2f**" % d if s else "%.2f" % d))
    L.append("| %s | %s (%.2f m, %.2f m) | %s |" % (g["label"], g["who"], g["eye"], g["seat"], " | ".join(cells)))
L += ["", "### 무게와 줄 하중 (줄 3개)", "",
      "기본 펜던트(%.2f kg)에서 둘레와 길이로 늘리고 줄였다. 아이 매달림은 %d kg 아이가 아래 고리에 매달린 경우." % (BASE["pp"] + BASE["rings"] + BASE["led"], CHILD_KG), "",
      "| 펜던트 | 개수 | 무게 kg | 줄 하나 N | 하나 끊김 N | 아이 매달림 N |", "|---|---|---|---|---|---|"]
for k, v in wire.items():
    L.append("| %s | %d | %.2f | %.1f | %.1f | %d |" % (v["label"], v["count"], v["mass"], v["N_per_wire"], v["N_one_broken"], v["N_child"]))
L += ["", "### 정리", "",
      "- 오늘 저녁 단계의 아래 고리는 서 있는 어른이 대부분 잡을 수 있고, 앉은 사람과 휠체어 사용자는 작업대 서쪽(1.83 m)도 닿지 않는다. 고리에 짧은 당김 끈(바닥에서 1.2 m까지)을 달면 휠체어 사용자도 직접 바꾼다.",
      "- 유아는 점프로 닿지 않지만 의자에 올라서거나 목마를 타면 닿고, 초등생은 점프만으로 빈 카페 테이블(2.40 m)을 뺀 가구 위 고리를 모두 잡는다. 아이가 당긴 반응은 카페와 라운지에 몰렸다. 모든 종류가 다 펴면 어른 머리 높이보다 낮아지므로, 한 번 당겨 내려온 펜던트에 다음 사람이 부딪힌다.",
      "- 매달림 하중은 줄 하나에 약 70~90 N이다. 줄과 천장 고정은 이 값을 견디도록 고르고, 시험에서는 매달려도 한 번에 한 층만 펴지는지 확인한다.",
      "- 접어 올릴수록 LED가 더 멀리서 보인다. 테이블 펜던트는 오늘 단계(1층)에서도 앉은 눈이 그 거리 안에 든다. 다른 펜던트도 2층 이상 접으면 든다. 반응에서 눈부심은 %d건뿐이었지만, 손님이 단계를 바꾸게 되면 더 자주 생긴다. 그러므로" % risk["C"]["glare"]["n"] + " LED 아래에 짧은 허니콤 루버나 확산판을 둔다. 원통도 같은 구조라 같은 처리가 필요하다.",
      "- 원통의 약점은 높이를 바꿀 수 없다는 것(mismatch, dim)이고, Kresling의 약점은 딸깍 소리, 결의 과자극, 아이의 당김, 손이 닿지 않는 사람이다."]
open(os.path.join(HERE, "results_pendant.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
print("\n".join(L))

if "--no-build" not in sys.argv:
    sys.path.insert(0, os.path.join(ROOT, "07_site"))
    import build
    print()
    build.main()
