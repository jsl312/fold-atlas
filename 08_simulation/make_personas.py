"""Fold Atlas - synthetic personas for the lounge reaction simulation.

Personas are drawn by rule, with fixed quotas and a fixed random seed, so the same 150 people
come out every time and the composition can be stated exactly. Nothing here is real data.

Run (any Python 3):
  python make_personas.py            -> personas.json, personas_summary.md
"""
import json, os, random
from collections import Counter

SEED = 20261121
N = 150
HERE = os.path.dirname(os.path.abspath(__file__))
rnd = random.Random(SEED)

AGE_GROUPS = [            # label, count, age range
    ("유아", 15, (3, 6)),
    ("초등생", 15, (7, 12)),
    ("청소년", 15, (13, 18)),
    ("대학생", 30, (19, 25)),
    ("성인", 45, (26, 64)),
    ("노년", 30, (65, 88)),
]
PURPOSE = {
    "유아": ["보호자를 따라 옴", "행사에 온 가족과 함께", "놀 곳을 찾음"],
    "초등생": ["보호자를 기다림", "친구와 놀러 옴", "행사 구경"],
    "청소년": ["친구와 만남", "공부할 자리 찾기", "행사 참여", "그냥 지나감"],
    "대학생": ["혼자 공부", "조별 모임", "쉬기", "행사 참여", "통화", "그냥 지나감"],
    "성인": ["짧은 미팅", "쉬기", "노트북 작업", "통화", "행사 참여", "아이 돌보기", "그냥 지나감"],
    "노년": ["쉬기", "약속 기다림", "행사 참여", "산책 중 들름", "손주 돌보기"],
}
NAMES = {
    ("여성", "kr"): ["서연", "하은", "수아", "지유", "윤서", "채원", "지안", "다은", "소율"],
    ("남성", "kr"): ["민준", "도윤", "지호", "예준", "시우", "주원", "건우", "현우", "유준"],
    ("여성", "kr_old"): ["영숙", "순자", "미경", "은정", "혜진", "정희", "경자"],
    ("남성", "kr_old"): ["영호", "상철", "성훈", "재석", "정민", "동수", "병철"],
    ("여성", "en"): ["Mei", "Aiko", "Sofia", "Amara"],
    ("남성", "en"): ["Liam", "Omar", "Arjun", "Mateo"],
}

people = []
for label, count, (a0, a1) in AGE_GROUPS:
    for _ in range(count):
        people.append({"age_group": label, "age": rnd.randint(a0, a1)})
rnd.shuffle(people)


def assign(tag, count, eligible):
    pool = [p for p in people if eligible(p) and tag not in p.get("needs", [])]
    for p in rnd.sample(pool, min(count, len(pool))):
        p.setdefault("needs", []).append(tag)


# overlays: who needs what. Counts are fixed; eligibility keeps them plausible.
assign("휠체어 사용", 8, lambda p: p["age"] >= 10)
assign("지팡이나 보행기 사용", 9, lambda p: p["age"] >= 60)
assign("유모차를 밂", 6, lambda p: 26 <= p["age"] <= 45)
assign("저시력", 6, lambda p: p["age"] >= 13)
assign("난청", 6, lambda p: p["age"] >= 40)
assign("소리·촉감에 민감 (자폐 스펙트럼 등)", 10, lambda p: True)
assign("쉽게 산만해짐", 10, lambda p: p["age"] <= 30)
assign("불안이 큰 편", 12, lambda p: True)
assign("한국어가 서툰 외국인 방문자", 8, lambda p: p["age"] >= 19)

for i, p in enumerate(people, 1):
    g = p["age_group"]
    p["id"] = "P%03d" % i
    p["gender"] = rnd.choice(["여성", "남성"])
    origin = "en" if "한국어가 서툰 외국인 방문자" in p.get("needs", []) else ("kr_old" if p["age"] >= 45 else "kr")
    p["name"] = rnd.choice(NAMES[(p["gender"], origin)])
    p["needs"] = p.get("needs", [])
    p["purpose"] = rnd.choice(PURPOSE[g])
    if p["purpose"] == "아이 돌보기" or "유모차를 밂" in p["needs"]:
        p["company"] = "아이와 함께"
    elif g in ("유아",):
        p["company"] = "보호자와 함께"
    else:
        p["company"] = rnd.choice(["혼자", "혼자", "한 명과 함께", "서너 명 무리"])
    p["crowd"] = rnd.choice(["한산한 시간", "붐비는 시간"])
    p["traits"] = {"호기심": rnd.randint(1, 5), "조심성": rnd.randint(1, 5), "사교성": rnd.randint(1, 5)}
    if g == "유아":
        p["traits"]["호기심"] = max(p["traits"]["호기심"], 3)

with open(os.path.join(HERE, "personas.json"), "w", encoding="utf-8") as f:
    json.dump({"seed": SEED, "note": "Synthetic personas drawn by rule. Not real people.", "personas": people},
              f, ensure_ascii=False, indent=1)

# summary
lines = ["# 페르소나 구성 (150명)", "", "규칙과 고정 난수(seed %d)로 뽑은 합성 페르소나다. 실제 사람이 아니다." % SEED, ""]
lines += ["## 나이", "", "| 나이대 | 나이 | 인원 |", "|---|---|---|"]
for label, count, (a0, a1) in AGE_GROUPS:
    lines.append("| %s | %d~%d세 | %d |" % (label, a0, a1, count))
lines += ["", "## 몸과 감각, 성향 (겹칠 수 있음)", "", "| 특성 | 인원 | 누구에게 |", "|---|---|---|"]
who = {"휠체어 사용": "10세 이상", "지팡이나 보행기 사용": "60세 이상", "유모차를 밂": "26~45세",
       "저시력": "13세 이상", "난청": "40세 이상", "소리·촉감에 민감 (자폐 스펙트럼 등)": "전 연령",
       "쉽게 산만해짐": "30세 이하", "불안이 큰 편": "전 연령", "한국어가 서툰 외국인 방문자": "19세 이상"}
need_count = Counter(n for p in people for n in p["needs"])
for k, v in who.items():
    lines.append("| %s | %d | %s |" % (k, need_count[k], v))
lines.append("| 해당 없음 | %d | |" % sum(1 for p in people if not p["needs"]))
lines += ["", "## 목적", "", "| 목적 | 인원 |", "|---|---|"]
for k, v in Counter(p["purpose"] for p in people).most_common():
    lines.append("| %s | %d |" % (k, v))
lines += ["", "## 동행과 시간대", ""]
lines.append("동행: " + ", ".join("%s %d" % kv for kv in Counter(p["company"] for p in people).most_common()))
lines.append("")
lines.append("시간대: " + ", ".join("%s %d" % kv for kv in Counter(p["crowd"] for p in people).most_common()))
lines.append("")
lines.append("성별: " + ", ".join("%s %d" % kv for kv in Counter(p["gender"] for p in people).most_common()))
lines.append("")
lines.append("성향(호기심, 조심성, 사교성)은 1~5로 무작위. 유아는 호기심을 3 이상으로 둠.")
lines += ["", "## 예시 5명", ""]
for p in [people[i] for i in (0, 20, 50, 90, 130)]:
    lines.append("- **%s %s** (%d세 %s, %s) · %s · %s · %s · 호기심 %d 조심성 %d 사교성 %d" % (
        p["id"], p["name"], p["age"], p["gender"], p["age_group"], ", ".join(p["needs"]) or "특이사항 없음",
        p["purpose"], p["company"], p["traits"]["호기심"], p["traits"]["조심성"], p["traits"]["사교성"]))
with open(os.path.join(HERE, "personas_summary.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
print("\n".join(lines))
