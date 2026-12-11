# Kresling 활용 제안

다음 패턴 Kresling으로 어떤 건축요소를 만들지 정하기 위한 리서치와 제안이다. 규칙은 [구조 규약](../00_brief/구조_규약.md)을 따른다: 패턴마다 성격이 다른 요소 2개, 세우는 요소는 라운지, 매다는 요소는 캐노피 홀, 비교 기준은 같은 자리에 놓은 일반 제품.

## 1. Kresling이 잘하는 것과 못하는 것

| | 내용 | 근거 |
|---|---|---|
| 모양 | 다각형 원통을 비틀며 접는다. 접으면 납작한 고리, 펴면 비틀린 기둥 | [검증 문서](검증_벽과_타워.md) |
| 쌍안정 | 한 층이 접힌 상태와 선 상태 두 곳에서 스스로 멈춘다. 잠금 장치가 없어도 된다 | 검증 문서, Kidambi & Wang |
| 다단 | 층마다 따로 접히므로 층 수가 n이면 높이가 n+1단으로 나뉜다 (층 하나씩 딸깍) | Kidambi & Wang, Kresling 타워 설계 연구 |
| 접는 비율 | 육각형, 반지름 1 m, 3층 기준 4.54 m ↔ 0.75 m (약 6배) | 검증 문서 |
| 약점 | 강체 접힘이 아니다. 전환 중 패널이 약 4.4% 늘어나야 한다. 합판이나 금속 판으로는 못 만들고 종이, 타이벡, PP 시트, 천처럼 얇고 질긴 면이 필요하다 | 검증 문서, Rigid-foldable cylindrical origami |
| 약점 | 선 상태에서도 비틀림 방향으로는 약하다. 누르면 비틀리며 접히는 것이 이 패턴의 원리라서, 위에서 큰 하중을 받는 용도는 맞지 않는다 | Kresling spring 리뷰 |

## 2. 리서치에서 본 활용

| 분야 | 사례 | 규모 | 우리 프로젝트에 주는 것 |
|---|---|---|---|
| 우주 구조 | 펼치는 우주 거주 모듈, 큐브샛 전개 원통, 망원경 차광통 | 수 cm ~ 수 m | 접어서 옮기고 그 자리에서 길게 편다는 쓰임. 차광통은 조명 갓과 같은 원리다 |
| 건축 연구 | Harvard GSD "8Twist": Kresling에서 온 공기막 모듈 구조 | 파빌리온 | 건축 규모 시도는 있지만 지어진 사례는 찾지 못했다 |
| 흡음 | Kresling 판을 공명기 벽으로 쓰고 접힘 상태를 바꿔 흡음 주파수를 바꾼다 (149, 180, 275 Hz) | 수 cm 단위 셀 | 상태를 바꾸면 소리가 달라진다는 근거. 다만 실내 흡음재 크기로 키운 사례는 없다 |
| 생활 제품 | Kresling 층을 이은 접이 와인 토트(BUILT NY), 비틀어 펴는 접이 스툴(학생 작품, 하중 시험 없음) | 손으로 드는 크기 | 사람이 손으로 비틀어 여닫는 정도의 힘이면 된다. 앉는 하중은 검증된 적이 없다 |
| 조명 | 시중 "오리가미 펜던트"는 대부분 아코디언, Sonobe, 자유 접기다. Kresling을 쓴 제품은 찾지 못했다 | 펜던트 | 비어 있는 자리다. 높이를 단계로 바꾸는 펜던트는 Kresling만 할 수 있는 일이다 |

정리하면, Kresling의 강점은 **"길이가 단계적으로 바뀌고 각 단계에서 스스로 멈춘다"**와 **"닫힌 원통이라 안에 빛이나 물건을 넣을 수 있다"**다. 건축 쪽 지어진 사례가 거의 없다는 점은 약점이자 이 아틀라스가 보여 줄 거리다.

## 3. 후보 요소

| 후보 | 종류 | 하는 일 | Kresling이어야 하는 이유 | 비교할 일반 제품 | 판단 |
|---|---|---|---|---|---|
| **A. 높이가 바뀌는 펜던트 등** | 매다는 요소 → 캐노피 홀 | 평소에는 천장 가까이 짧게, 행사나 식사 때는 층을 펴서 테이블 위로 내린다 | 층마다 딸깍 멈춰 줄 길이 조절 없이 높이가 단계로 바뀐다. 빛이 주름의 명암으로 번진다 | 일반 원통 패브릭 펜던트 (줄 길이로 높이 조절) | **추천.** 가볍고, 4.4% 변형률은 종이·타이벡으로 풀린다. 캐노피 홀의 "깊은 캐노피 밑이 어둑하다"는 실험 결과를 바로 받는다 |
| **B. 접는 기둥: 스툴 ↔ 표지** | 세우는 요소 → 라운지 | 접으면 낮은 스툴이나 사이드 테이블, 펴면 2 m 넘는 표지·조명 기둥 | 한 물건이 두 높이에서 각각 안정하다. 쌍안정을 가장 직관적으로 보여 준다 | 일반 원통 스툴 + 배너 스탠드 (두 물건) | **추천 (조건부).** 앉는 하중과 넘어짐을 확인해야 한다. 라운지 실험의 "넘어뜨리는 힘" 점검을 그대로 쓴다 |
| C. 흡음 기둥 | 세우는 요소 | 펠트 원통을 접고 펴서 흡음량을 바꾼다 | 상태로 흡음이 바뀐다는 연구가 있다 | 원통 흡음 기둥 | 보류. 연구는 수 cm 공명기 수준이고 펠트는 늘어나지 않아 접기 어렵다 |
| D. 펼치는 파빌리온 | 야외 | 공기막 Kresling 모듈 | 접는 비율이 크다 | 텐트 | 보류. 야외 방향은 보류했고 바람 문제가 크다 |

## 4. 제안

**요소 1: Kresling 펜던트 (매다는 요소, 캐노피 홀)**

- 치수 출발점: 육각형, 반지름 0.3 m, 3층. 펼친 길이 1.36 m, 접힌 길이 0.23 m ([실내 전환 검토](실내_전환_검토.md)). 층 하나씩 펴면 0.23 / 0.61 / 0.98 / 1.36 m 네 단(층 높이가 같다고 볼 때의 어림, 계산으로 다시 확인).
- 재질 후보: 타이벡이나 0.5 mm PP 시트(늘어남을 받는다), 안쪽에 LED 한 줄.
- 조작: 아래 고리를 잡고 비틀며 당기면 한 층씩 딸깍 내려온다. 줄과 전선은 가운데로.
- 캐노피 홀 배치: 카페 테이블 위와 창가 바에 구역을 더한다. 캐노피와 겹치지 않게 사이 공간에 건다.
- 일반 제품: 같은 지름의 원통 패브릭 펜던트. 높이는 줄 길이로만 조절한다.
- 물리 점검: 손 닿음(가장 낮은 단에서 머리 위 여유), 줄 하중, 전환에 드는 힘.

**요소 2: Kresling 스툴 기둥 (세우는 요소, 라운지)**

- 치수 출발점: 육각형, 반지름 0.5 m, 3층. 펼친 높이 2.27 m, 접힌 높이 0.38 m. 스툴 높이(0.42~0.45 m)에 맞춰 층 높이를 다시 정한다.
- 재질 후보: 면은 PP 시트나 두꺼운 타이벡, 위아래 고리는 합판. 접힌 상태에서 앉을 때는 하중이 면이 아니라 쌓인 고리로 가게 한다.
- 라운지 배치: 입구 오브제 구역과 가변 이벤트 공간. 평소에는 접혀 스툴, 행사 때 펴서 길잡이 기둥.
- 일반 제품: 원통 스툴과 배너 스탠드 두 개를 따로 두는 경우.
- 물리 점검: 넘어뜨리는 힘(편 상태), 앉는 하중이 비틀어 펴지지 않는지, 아이가 올라서는 경우.

두 요소 모두 Kresling Tower Studio(`03_tools/`)에서 만든 기하를 `foldatlas_core.py`의 `build_kresling`으로 옮기는 것부터 시작한다. 그래야 웹, Blender, Revit이 같은 형상을 쓴다.

## 5. 결정 (2026-11-22)

- 요소는 A(펜던트)와 B(스툴 기둥)로 정했다. spec은 `04_patterns/kresling/pendant.json`, `column.json` (brief 단계).
- 스툴 기둥의 크기는 앉는 높이에 맞춰 다시 정했다: 팔각형, 반지름 0.30 m, 4층, 접힘 0.44 m ↔ 펼침 2.03 m, 최대 변형률 4.1%.
- 펜던트는 위 고리를 3.2 m에 걸어 가장 낮은 곳이 1.84 ~ 2.98 m다. 가장 낮은 단은 키 큰 어른 머리 높이라 테이블 위에만 건다.
- 형상은 `foldatlas_core.build_kresling`과 페이지의 같은 사본이 만들고, `check_geometry.py`가 일곱 경우를 비교한다.

## 6. 스툴 기둥 → 스툴 테이블 (2026-11-23)

- 실내에서 2 m 표지 기둥을 쓸 일이 드물고, 펼친 기둥은 넘어짐이 가장 큰 문제였다. 그래서 다 접으면 스툴, 펴면 테이블과 좌대인 가구로 바꿨다.
- 멈추는 높이를 가구 높이에 맞췄다: 육각형, 반지름 0.20 m, 3층, 비틀림 17°, 접힌 층 0.1367 m → 0.45 / 0.65 / 0.85 / 1.05 m (스툴, 사이드 테이블, 전시 좌대, 하이 테이블). 바닥판과 위판 0.04 m 포함. 최대 변형률 4.35%.
- 후보 중 변형률이 1~2%인 조합도 있었지만 멈추는 힘이 약해 버렸다. 펜던트에서 쓴 4.4% 근처만 남겼다.
- 접힌 Kresling 층은 납작하지 않아(0.137 m) 앉는 무게를 면으로 받을 수 없다. 가운데 강관 3단 심(38 / 31 / 25 mm)이 무게를 받고, 면은 모양과 비틀림과 딸깍 멈춤을 맡는다. 접힌 층의 판이 축에서 30 mm까지 들어와 심의 굵기가 제한된다.
- 계산: `05_models/calc/kresling_stool.py`. spec은 `column.json` (design 단계, id는 그대로 column).

## 출처

- Kidambi & Wang, On the Dynamics of Kresling Origami Deployment: https://arxiv.org/pdf/2003.10411
- Deployment of Multistable Kresling Origami-Inspired Structures (ASME 2019): https://par.nsf.gov/biblio/10197938-deployment-multistable-kresling-origami-inspired-structures
- Toward the Design of Kresling Tower Origami as a Compliant Building Block: https://asmedigitalcollection.asme.org/mechanismsrobotics/article/14/4/045002/1130972/Toward-the-Design-of-Kresling-Tower-Origami-As-a
- The Kresling origami spring: a review and assessment: https://iopscience.iop.org/article/10.1088/1361-665X/ad2f6f
- Rigid-foldable cylindrical origami with tunable mechanical behaviors: https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10762141/
- Bistable modified Kresling structure for deployable space capsules: https://www.sciopen.com/article/10.1016/j.cja.2025.104046
- Volume optimisation of multi-stable origami bellows for space habitats: https://link.springer.com/article/10.1007/s10338-023-00401-3
- TU Delft, origami deployable structure demonstrator: https://www.researchgate.net/publication/370550848_Preliminary_Study_of_An_Origami-inspired_Deployable_Structure_for_a_Small-Scale_Demonstrator
- Princeton, Kresling deployable sunshade: https://bamlab.princeton.edu/_files/ugd/8339e9_ae7f4f6ece454af38762341b527c35f9.pdf
- Harvard GSD 8Twist: https://www.gsd.harvard.edu/project/8twist
- Kresling 흡음 메타물질 (Peipei Jia): https://www.bohrium.com/scholar/M243541A/Peipei_Jia , https://www.arxiv.org/pdf/2409.17522
- 접이 스툴: https://www.yankodesign.com/2026/03/20/this-origami-stool-has-no-legs-no-bolts-and-opens-with-one-press/amp/ , https://www.trendhunter.com/trends/kinzo
- 시중 오리가미 펜던트: https://www.andrewmartin.co.uk/lighting/origami-pendant-light , https://wescover.com/p/empire-pleated-lampshade-origami-modern-paper-by-studio-pleat--PHJST2lWh6
