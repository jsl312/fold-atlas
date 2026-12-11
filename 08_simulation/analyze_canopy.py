"""Fold Atlas - aggregate the canopy-hall persona reactions and check reach, echo and wire load.

The same 150 personas as the lounge (personas.json) meet the canopy hall twice:
S = general canopy (fabric sail), C = Yoshimura canopy. Facts they react to: design_sheet_canopy.md.

Inputs : personas.json, canopy/reactions_01..06.json, ../04_patterns/canopy_hall_layout.json
Outputs: results_canopy.json (for the web page), results_canopy.md (for the report); then runs 07_site/build.py

Run (any Python 3):  python analyze_canopy.py
"""
import glob, json, os, sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

EMO = ["편안함", "불안", "호기심", "답답함"]
ZONES = {"H1": "입구 길잡이", "H2": "카페", "H3": "소파 라운지", "H4": "작은 무대", "H5": "창가 바"}
ZONE_TYPE = {"H1": "strip", "H2": "cafe", "H3": "lounge", "H4": "stage", "H5": "strip"}
ACTS = ["look_up", "point", "photo", "sit_under", "stay", "meet", "follow", "jump", "play", "avoid", "pass", "lost"]
RISKS = ["reach", "overhead", "overstim", "echo", "dim", "sway"]
GROUPS = ["유아", "초등생", "청소년", "대학생", "성인", "노년"]
NEEDS_SHORT = {"휠체어 사용": "휠체어", "지팡이나 보행기 사용": "보행 보조", "유모차를 밂": "유모차", "저시력": "저시력",
               "난청": "난청", "소리·촉감에 민감 (자폐 스펙트럼 등)": "감각 민감", "쉽게 산만해짐": "산만",
               "불안이 큰 편": "불안", "한국어가 서툰 외국인 방문자": "외국인"}
G = 9.81
FELT_KG_M2 = 1.8           # 9 mm felt (05_models/calc/yoshimura_canopy.py)
SAIL_KG_M2 = 0.25          # 0.5 mm coated polyester
WIRES = 6                  # three hanger rows x two edges
STAGE_H = 0.3

personas = {p["id"]: p for p in json.load(open(os.path.join(HERE, "personas.json"), encoding="utf-8"))["personas"]}
reactions = []
for f in sorted(glob.glob(os.path.join(HERE, "canopy", "reactions_*.json"))):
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
layout = json.load(open(os.path.join(ROOT, "04_patterns", "canopy_hall_layout.json"), encoding="utf-8"))
T = layout["types"]
sail = layout["general_canopy"]
room = layout["room"]
W, D, H = room.get("w", 20.0), room.get("d", 14.0), room.get("h", 4.5)
count = Counter(c["type"] for c in layout["canopies"])

# (a) reach: who could touch the lowest point of each canopy
# tall end of each group; standing reach = 1.33 x height; jump adds a little (same rule as yoshimura_canopy.py)
REACHERS = [("유아 (1.10 m) 점프", 1.10, 0.15), ("초등생 (1.50 m) 점프", 1.50, 0.30),
            ("키 큰 어른·청소년 (1.85 m) 점프", 1.85, 0.40), ("의자 위에 선 어른 (1.85 m + 0.45)", 1.85, 0.45),
            ("목마 탄 청소년 (1.85 m 어른 어깨 위, 1.65 m)", None, None)]


def reach(h, extra):
    if h is None:                                  # shoulder ride: carrier shoulder 0.82 h + rider seated overhead reach 0.77 h
        return round(0.82 * 1.85 + 0.77 * 1.65, 2)
    return round(1.33 * h + extra, 2)


clear = {k: round(t["lowest"] - (STAGE_H if k == "stage" else 0.0), 3) for k, t in T.items()}
clear_sail = round(sail.get("edge_height", 4.15) - sail["sag"], 3) if "edge_height" in sail else round(4.15 - sail["sag"], 3)
reach_rows = []
for label, h, extra in REACHERS:
    r = reach(h, extra)
    reach_rows.append({"who": label, "reach": r,
                       "margin": {k: round(clear[k] - r, 2) for k in T}, "margin_sail": round(clear_sail - r, 2)})

# (b) echo: Sabine RT of the empty hall, sail vs felt
V = W * D * H
A_room = W * D * 0.07 + W * D * 0.05 + 2 * (W + D) * H * 0.05 + 25.0     # floor, ceiling, walls/glass, furniture (as acoustics_estimate.py)
sheet_area = sum(T[k]["sheet"][0] * T[k]["sheet"][1] * n for k, n in count.items())
plan_area = sum(T[k]["span"] * T[k]["length"] * n for k, n in count.items())
A_sail = plan_area * 0.10                     # thin fabric, both faces together
A_felt = sheet_area * 0.35 * 2                # felt, both faces
rt = {"none": round(0.161 * V / A_room, 2), "S": round(0.161 * V / (A_room + A_sail), 2),
      "C": round(0.161 * V / (A_room + A_felt), 2)}
echo_physics = {"volume": round(V), "sheet_area": round(sheet_area, 1), "plan_area": round(plan_area, 1), "rt": rt}

# (c) wire load: weight shared by the hanger wires
wire = {}
for k, t in T.items():
    m = t["sheet"][0] * t["sheet"][1] * FELT_KG_M2
    ms = t["span"] * t["length"] * SAIL_KG_M2
    wire[k] = {"label": t["label"], "count": count[k], "mass": round(m, 1), "N_per_wire": round(m * G / WIRES),
               "sail_mass": round(ms, 1), "sail_N_per_wire": round(ms * G / 4)}

# reach events by canopy type, from the reactions
reach_events = Counter(ZONE_TYPE[r["zone"]] for r in risk_list if r["cond"] == "C" and r["risk"] == "reach")

physics = {"lowest": {k: {"label": T[k]["label"], "lowest": round(T[k]["lowest"], 2), "clear": clear[k],
                          "reach_events_C": reach_events[k]} for k in T},
           "sail_lowest": clear_sail, "reach": reach_rows, "echo": echo_physics, "wire": wire}

# persona cards: a spread of ages, needs and outcomes
pick = ["P022", "P149", "P091", "P134", "P063", "P103", "P035", "P060", "P104", "P044",
        "P052", "P062", "P120", "P143", "P111", "P123", "P007", "P086"]
cards = []
for pid in pick:
    x = next(r for r in rows if r["p"]["id"] == pid)
    p = x["p"]
    cards.append({"id": pid, "name": p["name"], "age": p["age"], "group": p["age_group"],
                  "needs": [NEEDS_SHORT[n] for n in p["needs"]], "purpose": p["purpose"],
                  "S": {k: x["S"][k] for k in ("zone", "first", "emo", "acts", "risk", "sev", "quote")},
                  "C": {k: x["C"][k] for k in ("zone", "first", "emo", "acts", "risk", "sev", "quote")}})

out = {"note": "Synthetic personas and generated reactions. A design probe, not measured data.",
       "scenario": "canopy_hall", "S_label": "일반 캐노피 (패브릭 돛)", "C_label": "Yoshimura 천장 캐노피",
       "n": len(rows), "emotions": EMO, "zones": ZONES, "overall": overall, "by_group": by_group, "by_need": by_need,
       "better": better, "worse": worse, "same": same,
       "acts": {c: dict(acts[c]) for c in "SC"},
       "acts_by_group": {g: {c: dict(v) for c, v in d.items()} for g, d in acts_by_group.items()},
       "risk": risk, "risk_by_zone": {c: {z: dict(v) for z, v in d.items()} for c, d in risk_by_zone.items()},
       "zone_use": {c: dict(v) for c, v in zone_use.items()},
       "physics": physics, "cards": cards,
       "risk_list": sorted(risk_list, key=lambda r: (-r["sev"], r["cond"], r["id"]))}
json.dump(out, open(os.path.join(HERE, "results_canopy.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ---------- report ----------
L = ["# 페르소나 반응 시뮬레이션 결과: 캐노피 홀", "",
     "라운지 실험과 같은 합성 페르소나 %d명이 같은 캐노피 홀을 일반 캐노피(S, 패브릭 돛)와 Yoshimura 천장 캐노피(C)로 한 번씩 겪었을 때의 반응이다. 실제 측정값이 아니라 설계를 점검하기 위한 가상 실험이다. 반응의 근거는 [design_sheet_canopy.md](design_sheet_canopy.md)." % len(rows), "",
     "## 1. 한눈에", "", "| | 돛 S | Yoshimura C | 차이 |", "|---|---|---|---|"]
for k, e in enumerate(EMO):
    L.append("| %s | %.2f | %.2f | %+.2f |" % (e, overall["S"][k], overall["C"][k], overall["delta"][k]))
L += ["", "Yoshimura에서 더 편했던 사람 %d명, 더 불편했던 사람 %d명, 같았던 사람 %d명 (편안함 − 불안 − 답답함 기준)." % (better, worse, same), "",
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
L += ["", "## 6. 물리 점검", "", "### 손 닿음", "",
      "가장 낮은 곳까지 남는 거리(m). 무대는 무대 바닥(+%.1f m)에서 잰다. 음수면 닿는다." % STAGE_H, "",
      "| 누가 | 손 높이 m | " + " | ".join(T[k]["label"] + " (%.2f)" % clear[k] for k in T) + " | 돛 (%.2f) |" % clear_sail,
      "|---|---|" + "---|" * (len(T) + 1)]
for r in reach_rows:
    L.append("| %s | %.2f | " % (r["who"], r["reach"]) + " | ".join("%+.2f" % r["margin"][k] for k in T) + " | %+.2f |" % r["margin_sail"])
L += ["", "Yoshimura에서 reach 반응: " + ", ".join("%s %d건" % (T[k]["label"], reach_events[k]) for k in T), "",
      "### 잔향 (빈 홀, Sabine)", "",
      "| | 잔향 시간 |", "|---|---|",
      "| 캐노피 없음 | %.2f s |" % rt["none"], "| 돛 S (평면 %.0f m², 흡음률 0.10) | %.2f s |" % (plan_area, rt["S"]),
      "| Yoshimura C (펠트 %.0f m², 양면 0.35) | %.2f s |" % (sheet_area, rt["C"]), "",
      "### 줄 하중 (줄 %d개가 고르게 나눈다고 볼 때. 줄 하나가 끊겼을 때는 05_models/calc/yoshimura_canopy.py)" % WIRES, "",
      "| 캐노피 | 개수 | 펠트 무게 kg | 줄 하나 N | 돛 무게 kg | 돛 줄 하나 N (4개) |", "|---|---|---|---|---|---|"]
for k, v in wire.items():
    L.append("| %s | %d | %.1f | %d | %.1f | %d |" % (v["label"], v["count"], v["mass"], v["N_per_wire"], v["sail_mass"], v["sail_N_per_wire"]))
L += ["", "### 정리", "", "- 바닥에 선 사람은 누구도 닿지 않는다. 무대 위 의자에 선 키 큰 어른만 1 cm 닿는다. 무대 캐노피를 0.1 m 올려 걸거나(가장자리 4.25 m) 무대에 의자를 두지 않는다.",
      "- 돛은 잔향을 거의 줄이지 못하고(%.2f → %.2f s), 펠트 캐노피는 %.2f s까지 줄인다. 울림 반응이 돛에서 %d건, Yoshimura에서 %d건(띠만 있는 창가 바)인 것과 맞는다." % (rt["none"], rt["S"], rt["C"], risk["S"]["echo"]["n"], risk["C"]["echo"]["n"]),
      "- Yoshimura의 약점은 머리 위 무게감, 무늬 과자극, 깊은 캐노피 밑의 어둑함이다. 대부분 소파 라운지와 카페(깊이 1.15 m)에서 나왔다."]
open(os.path.join(HERE, "results_canopy.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
print("\n".join(L))

if "--no-build" not in sys.argv:
    sys.path.insert(0, os.path.join(ROOT, "07_site"))
    import build
    print()
    build.main()
