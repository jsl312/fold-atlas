"""Fold Atlas - aggregate the gallery-lounge persona reactions and check tipping, storage, moving and eye height.

The same 150 personas (personas.json) meet the pop-up gallery lounge twice:
S = general furniture (stool, side table, plinth, high table, each a separate piece),
C = Kresling stool table (one piece, four self-locking heights). Each persona comes in the mode that fits
their visit purpose (daily cafe, ceramics exhibition, opening reception). Facts: design_sheet_gallery.md.

Inputs : personas.json, gallery/reactions_01..06.json, ../04_patterns/gallery_lounge_layout.json
Outputs: results_gallery.json (for the web page), results_gallery.md (for the report); then runs 07_site/build.py

Run (any Python 3):  python analyze_gallery.py
"""
import glob, json, os, sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

EMO = ["편안함", "불안", "호기심", "답답함"]
ZONES = {"G0": "통로", "G1": "창가 라운지", "G2": "중앙 홀", "G3": "벽 갤러리", "G4": "보관"}
ACTS = ["sit", "lean", "put", "look", "adjust", "move", "touch", "photo", "ask", "play", "climb", "stay", "pass"]
RISKS = ["tip", "drop", "pinch", "click", "spill", "heavy", "mismatch", "clutter", "overstim", "confuse"]
GROUPS = ["유아", "초등생", "청소년", "대학생", "성인", "노년"]
NEEDS_SHORT = {"휠체어 사용": "휠체어", "지팡이나 보행기 사용": "보행 보조", "유모차를 밂": "유모차", "저시력": "저시력",
               "난청": "난청", "소리·촉감에 민감 (자폐 스펙트럼 등)": "감각 민감", "쉽게 산만해짐": "산만",
               "불안이 큰 편": "불안", "한국어가 서툰 외국인 방문자": "외국인"}
MODE_OF = {}
for p in ["노트북 작업", "친구와 만남", "약속 기다림", "통화", "짧은 미팅", "쉬기", "혼자 공부", "공부할 자리 찾기", "조별 모임"]:
    MODE_OF[p] = "daily"
for p in ["산책 중 들름", "그냥 지나감", "보호자를 따라 옴", "놀 곳을 찾음", "손주 돌보기", "아이 돌보기", "보호자를 기다림", "친구와 놀러 옴"]:
    MODE_OF[p] = "exhibit"
for p in ["행사 참여", "행사 구경", "행사에 온 가족과 함께"]:
    MODE_OF[p] = "reception"
G = 9.81
# general furniture: force at the top edge that starts tipping (design_sheet_gallery.md, from base width and mass)
S_TIP = {"stool": 14, "side": 16, "plinth": 42, "high": 33}
KIND_STOP = {"stool": 0, "side": 1, "plinth": 2, "high": 3}
# eye heights for "can I see the top of it" (standing eye ~0.93 x height; seated eye = seat + 0.45 x height)
EYES = [("유아 (1.00 m) 서서", 0.90), ("초등생 1학년 (1.20 m) 서서", 1.10), ("초등생 (1.40 m) 서서", 1.30),
        ("휠체어 사용자 (앉은 눈)", 1.20), ("스툴에 앉은 어른", 0.45 + 0.45 * 1.70), ("서 있는 어른 (1.70 m)", 1.58)]

personas = {p["id"]: p for p in json.load(open(os.path.join(HERE, "personas.json"), encoding="utf-8"))["personas"]}
reactions = []
for f in sorted(glob.glob(os.path.join(HERE, "gallery", "reactions_*.json"))):
    reactions += json.load(open(f, encoding="utf-8"))
ids = [r["id"] for r in reactions]
assert len(ids) == len(set(ids)) == len(personas), "every persona must appear exactly once"


def unpack(v):
    zone, first, emo, acts, risk, quote = v
    assert zone in ZONES and len(emo) == 4 and all(1 <= e <= 5 for e in emo)
    assert all(a in ACTS for a in acts), acts
    assert risk[0] in RISKS + ["none"] and 0 <= risk[1] <= 3, risk
    return {"zone": zone, "first": first, "emo": emo, "acts": acts, "risk": risk[0], "sev": risk[1], "quote": quote}


rows = [{"p": personas[r["id"]], "S": unpack(r["s"]), "C": unpack(r["c"])} for r in reactions]
for x in rows:
    x["mode"] = MODE_OF[x["p"]["purpose"]]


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
MODES = ["daily", "exhibit", "reception"]
by_mode = {m: block([x for x in rows if x["mode"] == m]) for m in MODES}


def score(e):
    return e[0] - e[1] - e[3]


better = sum(1 for x in rows if score(x["C"]["emo"]) > score(x["S"]["emo"]))
worse = sum(1 for x in rows if score(x["C"]["emo"]) < score(x["S"]["emo"]))
same = len(rows) - better - worse

acts = {c: Counter(a for x in rows for a in x[c]["acts"]) for c in "SC"}
acts_by_mode = {m: {c: Counter(a for x in rows if x["mode"] == m for a in x[c]["acts"]) for c in "SC"} for m in MODES}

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
                              "needs": [NEEDS_SHORT[n] for n in p["needs"]], "mode": x["mode"], "zone": v["zone"],
                              "risk": v["risk"], "sev": v["sev"], "quote": v["quote"], "first": v["first"]})
risk_by_mode = {c: {m: Counter(r["risk"] for r in risk_list if r["cond"] == c and r["mode"] == m) for m in MODES} for c in "SC"}
zone_use = {c: dict(Counter(x[c]["zone"] for x in rows)) for c in "SC"}

# ---------- physics ----------
layout = json.load(open(os.path.join(ROOT, "04_patterns", "gallery_lounge_layout.json"), encoding="utf-8"))
K = layout["types"]["stool_table"]
GEN = layout["general"]
tip_events = {c: Counter() for c in "SC"}
for r in risk_list:
    if r["risk"] == "tip":
        tip_events[r["cond"]][r["mode"]] += 1

# (a) tipping: S from the design sheet, C = m g r / h about the 0.25 m steel disc
tipping = []
for kind, stop in KIND_STOP.items():
    h = K["stops"][stop]["height"]
    c_n = round(K["mass"] * G * K["footprint_r"] / h)
    tipping.append({"kind": kind, "label": GEN[kind]["label"], "height": round(h, 2),
                    "S_mass": GEN[kind]["mass"], "S_N": S_TIP[kind], "C_mass": K["mass"], "C_N": c_n,
                    "ratio": round(c_n / S_TIP[kind], 1)})

# (b) pieces per mode and storage
modes = []
for m in layout["modes"]:
    used = Counter(K["stops"][u["open"]]["use"] for u in m["units"])
    modes.append({"id": m["id"], "name": m["name"], "title": m.get("title", ""), "units": len(m["units"]),
                  "use": dict(used), "S_stored": m["stored_count"], "C_stored": 0})
store = {"area": layout["store"]["area"], "S_total": layout["general_total"], "C_total": layout["units_total"],
         "needed": layout["general_needed"]}

# (c) moving between modes, same count for both: every piece whose spot changes (make_gallery_lounge.py)
moves = [{"from": mv["from"], "to": mv["to"], "S_pieces": mv["general_moved"], "S_stored": mv["general_stored"],
          "S_kg": mv["general_kg"], "C_pieces": mv["kresling_moved"], "C_kg": mv["kresling_kg"],
          "C_clicks": mv["kresling_clicks"]} for mv in layout["moves"]]
week = {k: sum(m[k] for m in moves) for k in ("S_pieces", "S_stored", "C_pieces", "C_clicks")}
week.update({k: round(sum(m[k] for m in moves)) for k in ("S_kg", "C_kg")})

# (d) can each eye see the top of each height
heights = [round(s["height"], 2) for s in K["stops"]]
eyes = [{"who": w, "eye": round(e, 2), "margin": [round(e - h, 2) for h in heights]} for w, e in EYES]

heavy_events = Counter(r["mode"] for r in risk_list if r["cond"] == "C" and r["risk"] == "heavy")
adjusters = sum(1 for x in rows if "adjust" in x["C"]["acts"])
physics = {"tipping": tipping, "tip_events": {c: dict(v) for c, v in tip_events.items()}, "modes": modes,
           "store": store, "moves": moves, "week": week, "heights": heights, "uses": [s["use"] for s in K["stops"]],
           "eyes": eyes, "heavy_events_C": dict(heavy_events), "adjusters_C": adjusters}

# persona cards: a spread of modes, ages, needs and outcomes
pick = ["P056", "P123", "P027", "P053", "P042", "P052", "P082", "P109", "P031", "P060",
        "P100", "P142", "P137", "P129", "P104", "P086", "P092", "P026"]
MODE_NAME = {m["id"]: m["name"] for m in layout["modes"]}
cards = []
for pid in pick:
    x = next(r for r in rows if r["p"]["id"] == pid)
    p = x["p"]
    cards.append({"id": pid, "name": p["name"], "age": p["age"], "group": p["age_group"],
                  "needs": [NEEDS_SHORT[n] for n in p["needs"]], "purpose": p["purpose"] + " · " + MODE_NAME[x["mode"]],
                  "S": {k: x["S"][k] for k in ("zone", "first", "emo", "acts", "risk", "sev", "quote")},
                  "C": {k: x["C"][k] for k in ("zone", "first", "emo", "acts", "risk", "sev", "quote")}})

out = {"note": "Synthetic personas and generated reactions. A design probe, not measured data.",
       "scenario": "gallery_lounge", "S_label": "일반 가구 (네 가지를 따로)", "C_label": "Kresling 스툴 테이블",
       "n": len(rows), "emotions": EMO, "zones": ZONES, "overall": overall, "by_group": by_group, "by_need": by_need,
       "by_mode": by_mode, "mode_n": dict(Counter(x["mode"] for x in rows)),
       "better": better, "worse": worse, "same": same,
       "acts": {c: dict(acts[c]) for c in "SC"},
       "acts_by_mode": {m: {c: dict(v) for c, v in d.items()} for m, d in acts_by_mode.items()},
       "risk": risk, "risk_by_mode": {c: {m: dict(v) for m, v in d.items()} for c, d in risk_by_mode.items()},
       "zone_use": zone_use, "physics": physics, "cards": cards,
       "risk_list": sorted(risk_list, key=lambda r: (-r["sev"], r["cond"], r["id"]))}
json.dump(out, open(os.path.join(HERE, "results_gallery.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ---------- report ----------
L = ["# 페르소나 반응 시뮬레이션 결과: 팝업 갤러리 라운지", "",
     "다른 시나리오와 같은 합성 페르소나 %d명이 팝업 갤러리 라운지를 일반 가구(S, 스툴·사이드 테이블·좌대·하이 테이블을 따로)와 Kresling 스툴 테이블(C)로 한 번씩 겪었을 때의 반응이다. 각자 방문 목적에 맞는 모드(평소 %d명, 전시 %d명, 리셉션 %d명)에 온다. 실제 측정값이 아니라 설계를 점검하기 위한 가상 실험이다. 반응의 근거는 [design_sheet_gallery.md](design_sheet_gallery.md)." % (
         len(rows), out["mode_n"].get("daily", 0), out["mode_n"].get("exhibit", 0), out["mode_n"].get("reception", 0)), "",
     "## 1. 한눈에", "", "| | 일반 S | Kresling C | 차이 |", "|---|---|---|---|"]
for k, e in enumerate(EMO):
    L.append("| %s | %.2f | %.2f | %+.2f |" % (e, overall["S"][k], overall["C"][k], overall["delta"][k]))
L += ["", "Kresling에서 더 편했던 사람 %d명, 더 불편했던 사람 %d명, 같았던 사람 %d명 (편안함 − 불안 − 답답함 기준)." % (better, worse, same), "",
      "## 2. 모드별 차이 (C − S)", "", "| 모드 | 인원 | 편안함 | 불안 | 호기심 | 답답함 |", "|---|---|---|---|---|---|"]
for m in MODES:
    b = by_mode[m]
    L.append("| %s | %d | %+.2f | %+.2f | %+.2f | %+.2f |" % ((MODE_NAME[m], b["n"]) + tuple(b["delta"])))
L += ["", "## 3. 나이대별 차이 (C − S)", "", "| 나이대 | 인원 | 편안함 | 불안 | 호기심 | 답답함 |", "|---|---|---|---|---|---|"]
for g in GROUPS:
    b = by_group[g]
    L.append("| %s | %d | %+.2f | %+.2f | %+.2f | %+.2f |" % ((g, b["n"]) + tuple(b["delta"])))
L += ["", "## 4. 몸과 감각, 성향별 차이 (C − S)", "", "| 특성 | 인원 | 편안함 | 불안 | 호기심 | 답답함 |", "|---|---|---|---|---|---|"]
for k, b in by_need.items():
    if b["n"]:
        L.append("| %s | %d | %+.2f | %+.2f | %+.2f | %+.2f |" % ((k, b["n"]) + tuple(b["delta"])))
L += ["", "## 5. 행동 (언급 횟수)", "", "| 행동 | S | C |", "|---|---|---|"]
for a in ACTS:
    L.append("| %s | %d | %d |" % (a, acts["S"][a], acts["C"][a]))
L += ["", "## 6. 위험", "", "| 위험 | S 건수 | C 건수 | S 심각도 합 | C 심각도 합 |", "|---|---|---|---|---|"]
for k in RISKS:
    L.append("| %s | %d | %d | %d | %d |" % (k, risk["S"][k]["n"], risk["C"][k]["n"], risk["S"][k]["sev"], risk["C"][k]["sev"]))
L += ["", "### 심각도 2 이상", ""]
for r in out["risk_list"]:
    if r["sev"] >= 2:
        L.append("- %s %s %s (%d세%s) · %s · %s · %s %d · \"%s\"" % (r["cond"], r["id"], r["name"], r["age"],
                 (", " + ", ".join(r["needs"])) if r["needs"] else "", MODE_NAME[r["mode"]], ZONES[r["zone"]], r["risk"], r["sev"], r["quote"]))
L += ["", "## 7. 물리 점검", "", "### 넘어뜨리는 힘", "",
      "위 가장자리를 옆으로 밀 때 넘어가기 시작하는 힘. Kresling은 25.4 kg × g × 원판 반지름 0.25 m ÷ 높이.", "",
      "| 쓰임 | 높이 | 일반 무게 | 일반 N | Kresling N | 배 |", "|---|---|---|---|---|---|"]
for t in tipping:
    L.append("| %s | %.2f m | %.0f kg | %d | %d | %.1f |" % (t["label"], t["height"], t["S_mass"], t["S_N"], t["C_N"], t["ratio"]))
L += ["", "기울어짐(tip) 반응: 일반 " + ", ".join("%s %d건" % (MODE_NAME[m], n) for m, n in sorted(tip_events["S"].items())) +
      " / Kresling " + (", ".join("%s %d건" % (MODE_NAME[m], n) for m, n in sorted(tip_events["C"].items())) or "없음"), "",
      "### 모드별 가구와 보관", "",
      "| 모드 | Kresling 18개의 쓰임 | 일반 가구 보관 | Kresling 보관 |", "|---|---|---|---|"]
for m in modes:
    L.append("| %s | %s | %d개 | 0개 |" % (m["name"], ", ".join("%s %d" % kv for kv in m["use"].items()), m["S_stored"]))
L += ["", "일반 가구는 세 모드를 다 하려면 %d개(스툴 %d, 사이드 테이블 %d, 좌대 %d, 하이 테이블 %d)가 있어야 하고, 늘 %d개가 보관 구역 %.1f m²에 남는다. Kresling은 18개가 모두 쓰인다." % (
          store["S_total"], store["needed"]["stool"], store["needed"]["side"], store["needed"]["plinth"], store["needed"]["high"],
          modes[0]["S_stored"], store["area"]), "",
      "### 모드를 바꿀 때", "",
      "자리가 바뀌는 가구를 모두 센다(방 안, 보관 구역 오감). 옮기는 거리와 시간, 들기와 굴리기의 차이, 보관 구역 안의 정리는 넣지 않았다.", "",
      "| 바꿈 | 일반: 옮김 (그중 보관 오감) | 일반: 무게 합 | Kresling: 옮김 | Kresling: 무게 합 | Kresling: 딸깍 |", "|---|---|---|---|---|---|"]
for mv in moves:
    L.append("| %s → %s | %d개 (%d) | %.0f kg | %d개 | %.0f kg | %d번 |" % (
        MODE_NAME[mv["from"]], MODE_NAME[mv["to"]], mv["S_pieces"], mv["S_stored"], mv["S_kg"], mv["C_pieces"], mv["C_kg"], mv["C_clicks"]))
L += ["| 한 주 | %d개 (%d) | %d kg | %d개 | %d kg | %d번 |" % (
          week["S_pieces"], week["S_stored"], week["S_kg"], week["C_pieces"], week["C_kg"], week["C_clicks"]), "",
      "### 눈높이와 위판", "", "눈 높이에서 위판 높이를 뺀 값(m). 음수면 위판 위가 보이지 않는다.", "",
      "| 누가 | 눈 | " + " | ".join("%s %.2f" % (u, h) for u, h in zip(physics["uses"], heights)) + " |", "|---|---|" + "---|" * len(heights)]
for e in eyes:
    L.append("| %s | %.2f | " % (e["who"], e["eye"]) + " | ".join("%+.2f" % v for v in e["margin"]) + " |")
L += ["", "### 정리", "",
      "- Kresling은 같은 높이에서 일반 가구보다 넘어뜨리기 %.1f~%.1f배 어렵다. 일반 가구의 기울어짐 반응 %d건은 Kresling에서 %d건이 됐다." % (
          min(t["ratio"] for t in tipping), max(t["ratio"] for t in tipping), risk["S"]["tip"]["n"], risk["C"]["tip"]["n"]),
      "- 모드를 한 주 동안 바꾸면 일반 가구는 %d개(%d kg), Kresling은 %d개(%d kg)의 자리를 옮긴다. Kresling은 개수가 적지만 무게 합이 %.1f배이고 %d번 딸깍여 높이도 바꿔야 하므로, 옮기는 일이 줄었다고 볼 수 없다. 이점은 가구 수와 보관이다. 보관 구역 %.1f m²가 비어 유모차와 코트 자리가 된다." % (
          week["S_pieces"], week["S_kg"], week["C_pieces"], week["C_kg"], week["C_kg"] / week["S_kg"], week["C_clicks"], store["area"]),
      "- 대신 하나가 25 kg이라 손님이 자리를 붙이기 어렵다(heavy %d건, 조별 모임과 친구 무리). 원판 가장자리로 굴리는 법을 위판 안내에 같이 적는다." % risk["C"]["heavy"]["n"],
      "- 위판이 돌아가므로 위의 것이 같이 돌고(spill %d건), 층 사이에 아이 손이 낀다(pinch %d건). 전시 모드에서는 좌대를 직원만 바꾸도록 걸쇠에 잠금을 두고, 고리 사이 틈에 손가락이 들어가지 않는 덮개를 단다." % (
          risk["C"]["spill"]["n"], risk["C"]["pinch"]["n"]),
      "- 딸깍 소리(click %d건)는 감각이 민감한 사람과 유아에게 컸다. 걸쇠에 펠트를 덧대고, 평소 모드에서는 바꾸는 시간을 정한다." % risk["C"]["click"]["n"],
      "- 유아는 1.05 m 하이 테이블 위가 보이지 않고 1학년 아이는 겨우 5 cm 위로 본다. 휠체어 사용자에게 1.05 m는 턱 높이다. 한 무리에 하나씩 0.85 m로 내린 테이블을 둔다. Kresling은 한 번 딸깍이면 되고, 일반 가구는 보관 구역에서 꺼내 와야 한다."]
open(os.path.join(HERE, "results_gallery.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
print("\n".join(L))

if "--no-build" not in sys.argv:
    sys.path.insert(0, os.path.join(ROOT, "07_site"))
    import build
    print()
    build.main()
