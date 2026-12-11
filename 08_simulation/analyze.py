"""Fold Atlas - aggregate the persona reactions and check the tip-over risk against physics.

Inputs : personas.json, reactions_01..06.json, ../04_patterns/lounge_layout.json
Outputs: results.json (for the web page), results.md (for the report); then runs 07_site/build.py

Run (any Python 3):  python analyze.py
"""
import glob, json, math, os, sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "05_models", "revit", "FoldAtlas.extension", "lib"))
from foldatlas_core import build_partition  # same geometry as the web page, Blender and Revit

EMO = ["편안함", "불안", "호기심", "답답함"]
ZONES = {"Z1": "입구 오브제", "Z2": "통로", "Z3": "소셜 라운지", "Z4": "리딩 라운지", "Z5": "집중 포드", "Z6": "이벤트"}
ZONE_TYPE = {"Z1": "object", "Z2": "low", "Z3": "mid", "Z4": "mid", "Z5": "tall", "Z6": "flex"}
ACTS = ["touch", "trace", "lean", "push", "knock", "hide", "play", "sit_in", "stay", "peek", "follow", "avoid", "pass", "photo", "lost"]
RISKS = ["tip", "trip", "bump", "climb", "overstim", "maneuver", "confine"]
GROUPS = ["유아", "초등생", "청소년", "대학생", "성인", "노년"]
NEEDS_SHORT = {"휠체어 사용": "휠체어", "지팡이나 보행기 사용": "보행 보조", "유모차를 밂": "유모차", "저시력": "저시력",
               "난청": "난청", "소리·촉감에 민감 (자폐 스펙트럼 등)": "감각 민감", "쉽게 산만해짐": "산만",
               "불안이 큰 편": "불안", "한국어가 서툰 외국인 방문자": "외국인"}
FELT_KG_M2 = 2.4       # 12 mm PET felt, upper end of maker data (see 02_research/곡면파티션_설계.md)
G = 9.81

personas = {p["id"]: p for p in json.load(open(os.path.join(HERE, "personas.json"), encoding="utf-8"))["personas"]}
reactions = []
for f in sorted(glob.glob(os.path.join(HERE, "reactions_*.json"))):
    reactions += json.load(open(f, encoding="utf-8"))
ids = [r["id"] for r in reactions]
assert len(ids) == len(set(ids)) == len(personas), "every persona must appear exactly once"


def unpack(v):
    zone, first, emo, acts, risk, quote = v
    assert zone in ZONES and len(emo) == 4 and all(1 <= e <= 5 for e in emo)
    assert all(a in ACTS for a in acts), acts
    assert risk[0] in RISKS + ["none"] and 0 <= risk[1] <= 3
    return {"zone": zone, "first": first, "emo": emo, "acts": acts, "risk": risk[0], "sev": risk[1], "quote": quote}


rows = []
for r in reactions:
    p = personas[r["id"]]
    rows.append({"p": p, "S": unpack(r["s"]), "C": unpack(r["c"])})


def mean(xs):
    return round(sum(xs) / len(xs), 2) if xs else None


def emo_means(sub, cond):
    return [mean([x[cond]["emo"][k] for x in sub]) for k in range(4)]


# 1. emotions by age group and by need
def block(sub):
    s, c = emo_means(sub, "S"), emo_means(sub, "C")
    return {"n": len(sub), "S": s, "C": c, "delta": [round(c[k] - s[k], 2) for k in range(4)]}


by_group = {g: block([x for x in rows if x["p"]["age_group"] == g]) for g in GROUPS}
by_need = {}
for full, short in NEEDS_SHORT.items():
    sub = [x for x in rows if full in x["p"]["needs"]]
    by_need[short] = block(sub)
by_need["해당 없음"] = block([x for x in rows if not x["p"]["needs"]])
overall = block(rows)

# who felt better / worse: comfort minus anxiety minus confinement
def score(e):
    return e[0] - e[1] - e[3]

better = sum(1 for x in rows if score(x["C"]["emo"]) > score(x["S"]["emo"]))
worse = sum(1 for x in rows if score(x["C"]["emo"]) < score(x["S"]["emo"]))
same = len(rows) - better - worse

# 2. behaviours
acts = {cond: Counter(a for x in rows for a in x[cond]["acts"]) for cond in "SC"}
acts_by_group = {g: {cond: Counter(a for x in rows if x["p"]["age_group"] == g for a in x[cond]["acts"]) for cond in "SC"}
                 for g in GROUPS}

# 3. risks
risk = {cond: {k: {"n": 0, "sev": 0} for k in RISKS} for cond in "SC"}
risk_list = []
for x in rows:
    for cond in "SC":
        v = x[cond]
        if v["risk"] != "none":
            risk[cond][v["risk"]]["n"] += 1
            risk[cond][v["risk"]]["sev"] += v["sev"]
            p = x["p"]
            risk_list.append({"cond": cond, "id": p["id"], "name": p["name"], "age": p["age"], "group": p["age_group"],
                              "needs": [NEEDS_SHORT[n] for n in p["needs"]], "zone": v["zone"], "risk": v["risk"],
                              "sev": v["sev"], "quote": v["quote"], "first": v["first"]})
risk_by_zone = {cond: {z: Counter() for z in ZONES} for cond in "SC"}
for r in risk_list:
    risk_by_zone[r["cond"]][r["zone"]][r["risk"]] += 1
zone_use = {cond: Counter(x[cond]["zone"] for x in rows) for cond in "SC"}

# 4. physics: force at the top edge that tips each curved partition over
layout = json.load(open(os.path.join(ROOT, "04_patterns", "lounge_layout.json"), encoding="utf-8"))


def hull(pts):
    pts = sorted(set(pts))
    def cr(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cr(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def seg_dist(p, a, b):
    ax, ay = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / (ax * ax + ay * ay)))
    return math.hypot(p[0] - a[0] - t * ax, p[1] - a[1] - t * ay)


physics = {}
for key, t in layout["types"].items():
    Gm = build_partition(t, t["arch_deg"], 1)
    # area-weighted plan centroid of the folded sheet
    A = cx = cy = 0.0
    for p0, p1, p2, _ in Gm["panels"]:
        u = [p1[k] - p0[k] for k in range(3)]
        v = [p2[k] - p0[k] for k in range(3)]
        c = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
        da = 0.5 * math.sqrt(sum(q * q for q in c))
        A += da
        cx += da * (p0[0] + p1[0] + p2[0]) / 3.0
        cy += da * (p0[1] + p1[1] + p2[1]) / 3.0
    cg = (cx / A, cy / A)
    foot = hull([(q[0], q[1]) for q in Gm["bottom"]])      # floor shoe follows the bottom edge
    lever = min(seg_dist(cg, foot[i], foot[(i + 1) % len(foot)]) for i in range(len(foot)))
    mass = Gm["sheet_w"] * Gm["sheet_l"] * FELT_KG_M2
    h = Gm["height"]
    F = mass * G * lever / h
    physics[key] = {"label": t["label"], "height": round(h, 2), "span": round(Gm["span"], 2), "depth": round(Gm["depth"], 2),
                    "mass": round(mass, 1), "lever": round(lever, 3), "tip_N": round(F), "tip_kgf": round(F / G, 1),
                    "ballast_20kg_N": round((mass + 20) * G * lever / h)}

# how many tip/climb events land on each partition type
tip_by_type = Counter()
for r in risk_list:
    if r["cond"] == "C" and r["risk"] in ("tip", "climb"):
        tip_by_type[ZONE_TYPE[r["zone"]]] += 1
for k in physics:
    physics[k]["tip_events_C"] = tip_by_type[k]

# 5. persona cards for the page: a spread of ages, needs and outcomes
pick = ["P008", "P015", "P022", "P149", "P017", "P072", "P027", "P019", "P111", "P120", "P129", "P086",
        "P142", "P134", "P080", "P104", "P003", "P062"]
cards = []
for pid in pick:
    x = next(r for r in rows if r["p"]["id"] == pid)
    p = x["p"]
    cards.append({"id": pid, "name": p["name"], "age": p["age"], "group": p["age_group"],
                  "needs": [NEEDS_SHORT[n] for n in p["needs"]], "purpose": p["purpose"],
                  "S": {k: x["S"][k] for k in ("zone", "first", "emo", "acts", "risk", "sev", "quote")},
                  "C": {k: x["C"][k] for k in ("zone", "first", "emo", "acts", "risk", "sev", "quote")}})

out = {"note": "Synthetic personas and generated reactions. A design probe, not measured data.",
       "n": len(rows), "emotions": EMO, "zones": ZONES, "overall": overall, "by_group": by_group, "by_need": by_need,
       "better": better, "worse": worse, "same": same,
       "acts": {c: dict(acts[c]) for c in "SC"},
       "acts_by_group": {g: {c: dict(v) for c, v in d.items()} for g, d in acts_by_group.items()},
       "risk": risk, "risk_by_zone": {c: {z: dict(v) for z, v in d.items()} for c, d in risk_by_zone.items()},
       "zone_use": {c: dict(v) for c, v in zone_use.items()},
       "physics": physics, "cards": cards,
       "risk_list": sorted(risk_list, key=lambda r: (-r["sev"], r["cond"], r["id"]))}
json.dump(out, open(os.path.join(HERE, "results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ---------- report ----------
L = ["# 페르소나 반응 시뮬레이션 결과", "",
     "합성 페르소나 %d명이 같은 라운지를 일반 파티션(S)과 곡면(C)으로 한 번씩 겪었을 때의 반응이다. 실제 측정값이 아니라 설계를 점검하기 위한 가상 실험이다." % len(rows), "",
     "## 1. 한눈에", "",
     "| | 일반 S | 곡면 C | 차이 |", "|---|---|---|---|"]
for k, e in enumerate(EMO):
    L.append("| %s | %.2f | %.2f | %+.2f |" % (e, overall["S"][k], overall["C"][k], overall["delta"][k]))
L += ["", "곡면에서 더 편했던 사람 %d명, 더 불편했던 사람 %d명, 같았던 사람 %d명 (편안함 − 불안 − 답답함 기준)." % (better, worse, same), "",
      "## 2. 나이대별 차이 (C − S)", "", "| 나이대 | 인원 | 편안함 | 불안 | 호기심 | 답답함 |", "|---|---|---|---|---|---|"]
for g in GROUPS:
    b = by_group[g]
    L.append("| %s | %d | %+.2f | %+.2f | %+.2f | %+.2f |" % ((g, b["n"]) + tuple(b["delta"])))
L += ["", "## 3. 몸과 감각, 성향별 차이 (C − S)", "", "| 특성 | 인원 | 편안함 | 불안 | 호기심 | 답답함 |", "|---|---|---|---|---|---|"]
for k, b in by_need.items():
    L.append("| %s | %d | %+.2f | %+.2f | %+.2f | %+.2f |" % ((k, b["n"]) + tuple(b["delta"])))
L += ["", "## 4. 행동 (언급 횟수)", "", "| 행동 | S | C |", "|---|---|---|"]
for a in ACTS:
    L.append("| %s | %d | %d |" % (a, acts["S"][a], acts["C"][a]))
L += ["", "## 5. 위험", "", "| 위험 | S 건수 | C 건수 | S 심각도 합 | C 심각도 합 |", "|---|---|---|---|---|"]
for k in RISKS:
    L.append("| %s | %d | %d | %d | %d |" % (k, risk["S"][k]["n"], risk["C"][k]["n"], risk["S"][k]["sev"], risk["C"][k]["sev"]))
L += ["", "### 심각도 2 이상 (곡면)", ""]
for r in out["risk_list"]:
    if r["cond"] == "C" and r["sev"] >= 2:
        L.append("- %s %s (%d세%s) · %s · %s %d · \"%s\"" % (r["id"], r["name"], r["age"],
                 (", " + ", ".join(r["needs"])) if r["needs"] else "", ZONES[r["zone"]], r["risk"], r["sev"], r["quote"]))
L += ["", "## 6. 물리 점검: 넘어뜨리는 힘", "",
      "곡면 파티션의 윗 가장자리를 수평으로 밀 때 넘어가기 시작하는 힘이다. 판 무게(펠트 %.1f kg/m²)만 넣고 바닥 띠 무게는 뺐다. 지렛대는 무게중심에서 바닥 띠가 이루는 바닥 테두리까지의 가장 짧은 거리다." % FELT_KG_M2, "",
      "| 파티션 | 높이 m | 폭 m | 깊이 m | 무게 kg | 지렛대 m | 넘어뜨리는 힘 | 바닥 띠 +20 kg | 곡면에서 tip·climb 반응 |", "|---|---|---|---|---|---|---|---|---|"]
for k, v in physics.items():
    L.append("| %s | %.2f | %.2f | %.2f | %.1f | %.3f | %d N (%.1f kgf) | %d N | %d |" % (
        v["label"], v["height"], v["span"], v["depth"], v["mass"], v["lever"], v["tip_N"], v["tip_kgf"], v["ballast_20kg_N"], v["tip_events_C"]))
open(os.path.join(HERE, "results.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
print("\n".join(L))

# ---------- the web page reads results.json through 07_site/build.py ----------
sys.path.insert(0, os.path.join(ROOT, "07_site"))
import build
print()
build.main()
