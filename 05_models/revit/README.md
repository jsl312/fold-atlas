# Revit: Fold Atlas pyRevit 확장

웹에서 내보낸 파라미터 파일로 Yoshimura의 두 요소(곡면 파티션, 천장 캐노피)를 **Revit 패밀리(일반 모델)** 로 만들고, Revit 안에서 파라미터를 바꿔 형상을 조절한다.

> Revit 2027(빌드 27.3.0.28)에서 Partition Family와 Update Family 실행을 확인했다. Update Family로 아치 각도 180°로 다시 만들었을 때 솔리드 136개가 실패 없이 만들어지고 스팬이 5.1258 m로 웹의 값과 같았다.
> Canopy Family(볼록형)도 Revit 2027에서 확인했다. Update Family로 다시 만들었을 때 솔리드 234개(판 216, 줄·그리퍼·앵커 18)가 실패 없이 만들어지고, 가장 낮은 곳이 3.0008 m로 Revit 밖 시험과 같았다. 아치 각도를 바꾸면 형상이 바뀌는 것도 확인했다. 120°보다 크게 넣은 값은 120°로 바뀌고, 그때는 결과 창에 그렇게 알린다.

## 설치

0. **pyRevit**이 없으면 먼저 설치한다. Revit 안에서 파이썬 스크립트를 버튼으로 돌려 주는 무료 추가 기능이다. GitHub의 `pyrevitlabs/pyRevit` 저장소 Releases에서 쓰는 Revit 버전(2027)을 지원하는 설치 파일(.exe)을 받아, Revit을 닫은 채로 실행한다. Revit을 열면 리본에 **pyRevit** 탭이 생긴다. 처음 열 때 추가 기능을 불러올지 묻는 창이 뜨면 불러오기를 고른다. 이 안내는 웹(쇼룸 오른쪽 정보 창과 아틀라스 페이지)의 Revit 패밀리 칸에도 "처음 한 번" 항목으로 들어 있다.
1. Revit에서 **pyRevit 탭 → Settings → Custom Extension Directories**에 이 폴더를 추가한다.
   `C:\!Claude\Agentic_final\05_models\revit`
2. **Save Settings and Reload**를 누른다. 이미 추가했다면 **Reload**만 누른다.
3. 리본의 **FoldAtlas** 탭에 버튼 여덟 개가 보인다: Yoshimura 패널의 **Partition Family**, **Canopy Family**, **Update Family**, Kresling 패널의 **Pendant Family**, **Stool Family**, Kirigami 패널의 **Facade Family**, **Shelf Family**, Miura 패널의 **Curtain Family**.

## 버튼

### Partition Family: 패밀리 만들기

1. 프로젝트(.rvt)를 열고 3D 뷰로 간다.
2. **Partition Family**를 누르고 파라미터 파일을 고른다. 웹페이지의 **파라미터 저장** 버튼으로 받은 파일이나 `04_patterns/yoshimura/yoshimura_partition.json`
3. 일반 모델 패밀리 **FoldAtlas Partition 01**이 만들어져 프로젝트 원점에 놓인다.
4. 같은 패밀리 파일이 `05_models/revit/families/FoldAtlas Partition 01.rfa`로 저장된다.

누를 때마다 새 패밀리(02, 03, …)가 생긴다. 형상이 다른 파티션을 여러 개 둘 수 있다.
이전 버튼으로 만든 지오메트리 객체(DirectShape)가 있으면 지운다.

### Update Family: 형상 다시 만들기

1. 놓인 파티션을 선택하고 **유형 편집(Type Properties)** 에서 아치 각도 등을 바꾼다.
2. 파티션을 선택한 채로 **Update Family**를 누른다. 선택하지 않았으면 목록에서 고른다.
3. 패밀리가 다시 만들어지고, 그 패밀리의 모든 인스턴스가 바뀐다.

## 패밀리 파라미터

| 파라미터 | 종류 | 바뀌는 방식 |
|---|---|---|
| Thickness | 유형, 길이 | **바로 바뀜** (패널마다 돌출 길이에 연결) |
| Panel Material, Shoe Material, Cap Material | 유형, 재질 | **바로 바뀜** |
| Show Floor Shoe, Show Top Cap | 인스턴스, 예/아니오 | **바로 바뀜** |
| Arch Angle | 유형, 각도 | Update Family를 눌러야 바뀜 |
| Modules, Rows, Pieces | 유형, 정수 | Update Family를 눌러야 바뀜 |
| Module Width | 유형, 길이 | Update Family를 눌러야 바뀜 |
| Panel Base Angle | 유형, 각도 | Update Family를 눌러야 바뀜 |
| Span, Height, Plan Depth | 유형, 길이 | 계산값. 고치지 않는다 |
| Fold Atlas Source | 유형, 문자 | 표시용 |

### 왜 일부만 바로 바뀌는가

두께, 재질, 보이기는 Revit이 스스로 처리할 수 있는 연결이라 바로 반영된다.
아치 각도를 바꾸면 패널 120장이 모두 다른 위치와 기울기로 움직여야 하는데, 이것은 삼각함수가 얽힌 계산이라 Revit의 패밀리 수식만으로는 만들 수 없다. 그래서 스크립트가 다시 계산해 패밀리를 다시 만든다.

### 알아 둘 점

- **한 패밀리 = 한 형상.** 같은 패밀리 안에 유형을 여러 개 만들어 아치 각도를 다르게 줘도 형상은 하나다. Update Family는 선택한 유형의 값으로 다시 만든다. 다른 형상을 함께 쓰려면 Partition Family로 새 패밀리를 만든다.
- Thickness를 바꾸면 패널이 바깥쪽으로 두꺼워진다(안쪽 면은 그대로).
- 숨은 이음(날개판과 자석)과 홈의 단면은 모델에 넣지 않았다.

## 캐노피: Canopy Family

캐노피는 긴 두 가장자리만 매달아 아래로 볼록하게 건다. 무게로 더 접히다가 홈이 닫히는 각도에서 멈추므로, 아치 각도는 홈 폭이 정한다 (2026-11-21에 오목형에서 바꿈).

1. 프로젝트를 열고 바닥 레벨의 뷰로 간다.
2. **Canopy Family**를 누르고 `04_patterns/yoshimura/yoshimura_canopy.json`을 고른다.
3. **FoldAtlas Canopy 01**이 레벨 원점에 놓인다. 원점은 판 가운데의 바로 아래 바닥이다. 두 가장자리는 Edge Height(4.15 m), 줄 앵커는 Ceiling Height(4.5 m)에 있다. 줄은 양쪽 가장자리에 3개씩, 모두 6개다.
4. 다른 깊이의 캐노피(다른 홈 폭)를 그리려면 유형 속성에서 Arch Angle을 고치고 **Update Family**를 누른다(파티션과 같은 버튼). 가장 낮은 곳의 높이(Lowest Point)가 다시 계산된다.

| 파라미터 | 종류 | 바뀌는 방식 |
|---|---|---|
| Thickness | 유형, 길이 | **바로 바뀜** |
| Panel Material, Wire Material | 유형, 재질 | **바로 바뀜** |
| Show Wires | 인스턴스, 예/아니오 | **바로 바뀜** (줄, 그리퍼, 앵커) |
| Arch Angle | 유형, 각도 | Update Family. 홈이 닫히는 각도. 30~120°, 더 크게 넣으면 120°가 된다 |
| Modules, Rows, Module Width, Panel Base Angle, Pieces | 유형 | Update Family. Modules와 Rows는 짝수로 맞춘다 (가운데가 주름 선이 되도록) |
| Edge Height, Ceiling Height | 유형, 길이 | Update Family |
| Span, Length, Depth, Lowest Point, Wire Length | 유형, 길이 | 계산값 |

펠트 안의 알루미늄 걸이판과 가운데 이음의 자석은 모델에 넣지 않았다. 줄은 실제 지름 1.5 mm로 만들어 먼 뷰에서는 거의 안 보인다.

### 캐노피 검증 (Revit 밖, Revit API를 흉내 낸 시험)

| 아치 | 판 | 줄·그리퍼·앵커 | 가로 | 가장 낮은 곳 | 줄 | 계산 (`yoshimura_canopy.py`) |
|---|---|---|---|---|---|---|
| 90° | 216, 실패 0 | 18 | 4.3285 m | 3.2535 m | 0.347 m | 4.33 / 3.25 |
| 110° | 216, 실패 0 | 18 | 4.1059 m | 3.0813 m | 0.347 m | 4.11 / 3.08 |
| 120° | 216, 실패 0 | 18 | 3.9809 m | 3.0008 m | 0.348 m | 3.98 / 3.00 |

- 판의 두께 방향이 모두 바깥(아래)쪽이다. 가장 짧은 모서리는 209 mm라 Revit의 짧은 선 제한(약 0.8 mm)과 거리가 멀다.
- 150°를 넣으면 120°로 바뀌어 같은 결과가 나온다.
- Revit 2027에서 같은 값이 나왔다 (맨 위 참고).

## Kresling 펜던트: Pendant Family

리본의 **Kresling** 패널에 있다. 위 고리를 와이어 3개로 거는 Kresling 원통이고, 층마다 펼침과 접힘 두 자세에서만 멈춘다. 그래서 길이는 Closed Layers(접힌 층 수)로 고른다. 위층부터 접힌다.

1. 프로젝트를 열고 바닥 레벨의 뷰로 간다.
2. **Pendant Family**를 누르고 `04_patterns/kresling/kresling_pendant.json`(또는 웹에서 저장한 파일)을 고른다.
3. **FoldAtlas Pendant 01**이 레벨 원점에 놓인다. 원점은 펜던트 바로 아래 바닥이다. 위 고리는 Top Height(3.0 m), 천장 컵은 Ceiling Height(4.5 m)에 있다.
4. 길이를 바꾸려면 유형 속성에서 Closed Layers를 고치고 **Update Family**를 누른다(Yoshimura 패널의 같은 버튼, 패밀리 이름으로 구분한다).

| 파라미터 | 종류 | 바뀌는 방식 |
|---|---|---|
| Skin Thickness | 유형, 길이 | **바로 바뀜**. 1 mm 이상 (실제 PP 0.35 mm는 Revit에서 너무 얇다) |
| Skin Material, Ring Material, Wire Material | 유형, 재질 | **바로 바뀜**. 면 재질은 투명도 35% |
| Show Wires | 인스턴스, 예/아니오 | **바로 바뀜** (와이어, 그리퍼, 천장 컵) |
| Closed Layers | 유형, 정수 | Update Family. 0 = 다 펼침, Layers = 다 접힘 |
| Sides, Radius, Layers, Open Twist, Closed Layer Height | 유형 | Update Family. 웹의 n, R, layers, phi1, h0 |
| Top Height, Ceiling Height | 유형, 길이 | Update Family |
| Length, Lowest Point, Open Length, Closed Length, Open Layer Height, Wire Length | 유형, 길이 | 계산값 |

그리는 것: 면 삼각형 36장(바깥쪽으로 두께), 층 고리 4개(평철 15 × 3 mm), 위판과 LED 함, 와이어 3개와 그리퍼, 천장 컵. LED 자체와 전선은 넣지 않았다.

### 펜던트 검증 (Revit 밖, Revit API를 흉내 낸 시험)

| 접힌 층 | 솔리드 | 실패 | 길이 | 가장 낮은 곳 | 계산 (`kresling_pendant.py`) |
|---|---|---|---|---|---|
| 0 | 49 | 0 | 1.3617 m | 1.6383 m | 1.638 |
| 1 | 49 | 0 | 0.9828 m | 2.0172 m | 2.017 |
| 2 | 49 | 0 | 0.6039 m | 2.3961 m | 2.396 |
| 3 | 49 | 0 | 0.2250 m | 2.7750 m | 2.775 |

- 면의 두께 방향이 모두 축에서 바깥쪽이다. 가장 짧은 모서리는 300 mm.
- 범위 밖 값은 바뀐다 (예: Closed Layers 9 → 3, Sides 12 → 10, Skin Thickness 0.35 mm → 1 mm).
- Revit 2027에서 실행을 확인했다(12-04).

## Kresling 스툴 테이블: Stool Family

리본의 **Kresling** 패널에 있다. 바닥판 위에 서는 Kresling 원통에 합판 위판을 얹고, 가운데 강관 3단이 무게를 받는다. 층마다 펼침과 접힘 두 자세에서만 멈추므로 높이는 Open Layers(펼친 층 수)로 고른다. 위 층부터 펴진다.

1. 프로젝트를 열고 바닥 레벨의 뷰로 간다.
2. **Stool Family**를 누르고 `04_patterns/kresling/kresling_column.json`(또는 웹에서 저장한 파일)을 고른다.
3. **FoldAtlas Stool 01**이 레벨 원점에 놓인다. 원점은 바닥판 가운데의 바닥이다.
4. 높이를 바꾸려면 유형 속성에서 Open Layers를 고치고 **Update Family**를 누른다(Yoshimura 패널의 같은 버튼, 패밀리 이름으로 구분한다).

| 파라미터 | 종류 | 바뀌는 방식 |
|---|---|---|
| Skin Thickness | 유형, 길이 | **바로 바뀜**. 1 mm 이상 |
| Skin Material, Wood Material, Steel Material, Felt Material | 유형, 재질 | **바로 바뀜** |
| Show Core | 인스턴스, 예/아니오 | **바로 바뀜** (강관 심 3단) |
| Open Layers | 유형, 정수 | Update Family. 0 = 스툴, Layers = 하이 테이블 |
| Sides, Radius, Layers, Open Twist, Closed Layer Height | 유형 | Update Family. 웹의 n, R, layers, phi1, h0. 위판은 반지름의 1.1배, 바닥판은 1.25배 |
| Height, Lowest Height, Highest Height, Open Layer Height | 유형, 길이 | 계산값. 바닥판 15 mm와 위판 25 mm 포함 |
| Core Clearance | 유형, 길이 | 계산값. 접히는 내내 심과 면 사이의 가장 좁은 틈. 0 아래면 결과 창에 경고 |
| Use | 유형, 문자 | 계산값. Stool, Side table, Display plinth, High table |

그리는 것: 면 삼각형 36장(바깥쪽으로 두께), 합판 육각 고리 4개(폭 30 × 두께 12 mm, 면보다 1.2% 나옴), 위판과 펠트, 강판 바닥판, 강관 3개(38 / 31 / 25 mm, 길이 0.41 m). 걸쇠와 홈은 넣지 않았다.

### 스툴 테이블 검증 (Revit 밖, Revit API를 흉내 낸 시험)

| 펼친 층 | 쓰임 | 솔리드 | 실패 | 높이 | 계산 (`kresling_stool.py`) |
|---|---|---|---|---|---|
| 0 | Stool | 46 | 0 | 0.4501 m | 0.450 |
| 1 | Side table | 46 | 0 | 0.6498 m | 0.650 |
| 2 | Display plinth | 46 | 0 | 0.8496 m | 0.850 |
| 3 | High table | 46 | 0 | 1.0493 m | 1.049 |

- 면의 두께 방향이 모두 축에서 바깥쪽이다. 가장 짧은 모서리는 200 mm.
- Core Clearance 9.6 mm로 계산과 같다.
- 범위 밖 값은 바뀐다 (예: Open Layers 9 → 3, Sides 12 → 10, Skin Thickness 0.3 mm → 1 mm).
- Revit 2027에서 실행을 확인했다(12-04).

## Kirigami 입구 외벽: Facade Family

리본의 **Kirigami** 패널에 있다. 2층 입구 외벽 전체를 덮는 루버로, 핀 8개 사이에 칸 7개 × 층 2개, 패널 14장이 들어간다. 패널마다 아래 막대는 층 바닥 위 0.10 m에 고정되고, 위 막대만 올라가며 판의 칼집이 열린다(2.20 m 닫힘 → 3.07 m 45°). 가운데 칸(4번째)의 1층은 문 위만 덮는다(2.30 m에서 시작).

1. 프로젝트를 열고 바닥 레벨의 뷰로 간다.
2. **Facade Family**를 누르고 `04_patterns/kirigami/kirigami_louver.json`(또는 웹에서 저장한 파일)을 고른다.
3. **FoldAtlas Facade 01**이 레벨 원점에 놓인다. 원점은 외벽 가운데의 바닥이고, 바깥은 −Y 쪽이다.
4. 패턴이나 각도를 바꾸려면 유형 속성에서 Pattern, Slat Angle, Sun Profile Angle, Wave Phase를 고치고 **Update Family**를 누른다(Yoshimura 패널의 같은 버튼, 패밀리 이름으로 구분한다).

| Pattern | 뜻 | 쓰는 값 |
|---|---|---|
| 0 Same angle | 모든 패널이 같은 각도 | Slat Angle |
| 1 Sun tracking | 해의 단면각 − 2°, 해가 외벽 뒤면 45° | Sun Profile Angle |
| 2 Wave | 칸과 층을 따라 위 막대 높이가 물결 | Wave Phase |
| 3 Toward door | 문 칸이 가장 열리고 양옆으로 줄어든다 | Door Column |

| 파라미터 | 종류 | 바뀌는 방식 |
|---|---|---|
| Sheet Material, Bar Material, Fin Material, Cable Material | 유형, 재질 | **바로 바뀜** |
| Show Fins, Show Cables | 인스턴스, 예/아니오 | **바로 바뀜** |
| Pattern, Slat Angle, Sun Profile Angle, Wave Phase | 유형 | Update Family |
| Columns, Storeys, Column Pitch, Storey Height, Door Column, Base Height | 유형 | Update Family. Door Column은 1부터, 0이면 문 없음 |
| Facets Across, Strips, Strip Width, Facet Length, Max Slat Angle, Sheet Thickness | 유형 | Update Family. 판의 칼집 패턴 |
| Facade Width, Facade Height, Pattern Name, Top Bars, Open Front | 유형 | 계산값. Top Bars는 패널마다 위 막대 높이 |

그리는 것: 띠마다 접힌 지그재그 단면을 하나의 돌출로(한 띠의 접힘 점이 모두 한 평면 위에 있어서 가능하다), 위아래 막대, 핀 8개와 위쪽 모터 덮개, 위 막대를 거는 줄. 모터, 도르래, 센서는 넣지 않았다. 기본값에서 솔리드는 710개다.

### 외벽 검증 (Revit 밖, Revit API를 흉내 낸 시험)

| 경우 | 솔리드 | 실패 | 열림 | 위 막대 (1층 칸 1~7) |
|---|---|---|---|---|
| Toward door (파일 값) | 710 | 0 | 23% | 2.21 2.50 2.78 3.29 2.78 2.50 2.21 |
| Same 0° (닫힘) | 710 | 0 | 0% | 2.20 … (문 칸 3.00) |
| Same 45° | 710 | 0 | 50% | 3.07 … (문 칸 3.29) |
| Sun tracking 29° | 710 | 0 | 21% | 2.46 … |
| Wave | 710 | 0 | 30% | 2.63 2.97 3.06 3.21 2.45 2.21 2.29 |
| 문 없음, 3층 | 1103 | 0 | 30% | 높이 9.80 m |

- 띠 돌출과 계산의 판 꼭짓점 차이가 1.8e-15 m 이하다. 가장 짧은 선은 1.50 mm로 Revit의 짧은 선 제한(약 0.8 mm)보다 길다.
- 위 막대 높이가 Blender 렌더(`louver.py`)와 같다.
- Max Slat Angle을 60°로 올리면 위 막대 13개가 위층 아래 막대에 닿는다고 결과 창에 경고한다.
- Revit 2027에서 실행을 확인했다(12-04).

## Kirigami 진열 선반: Shelf Family

리본의 **Kirigami** 패널에 있다. 칼집 낸 PP 판 한 장을 접어 만든 벌집 선반이다. 띠 6줄이 겹벽 자리의 180° 접힘으로 이어져 있고, 모든 벽이 같은 각도(Wall Angle)로 선다. 90°에서 위판과 밑판을 핀으로 꽂아 잠근다.

1. 프로젝트를 열고 바닥 레벨의 뷰로 간다.
2. **Shelf Family**를 누르고 `04_patterns/kirigami/kirigami_shelf.json`(또는 웹에서 저장한 파일)을 고른다.
3. **FoldAtlas Shelf 01**이 레벨 원점에 놓인다. 원점은 선반 가운데의 바닥이다. 벽 쪽(뒤)이 +Y, 칸이 열린 앞이 −Y다.
4. 펴는 중이나 보관 자세를 그리려면 유형 속성에서 Wall Angle을 고치고 **Update Family**를 누른다(Yoshimura 패널의 같은 버튼, 패밀리 이름으로 구분한다). 가장 작은 값은 겹벽 두 겹이 맞닿는 보관 자세(6 mm 판, 벽 0.15 m에서 4.6°)다. 더 작게 넣으면 그 값으로 바뀐다.

| 파라미터 | 종류 | 바뀌는 방식 |
|---|---|---|
| Sheet Material, Board Material, Pin Material | 유형, 재질 | **바로 바뀜** |
| Show Boards, Show Fold Edges | 인스턴스, 예/아니오 | **바로 바뀜** (위·밑판과 핀, 180° 접힘 모서리) |
| Wall Angle | 유형, 각도 | Update Family. 보관(4.6°)부터 Max Wall Angle(잠금)까지 |
| Flats Per Ribbon, Ribbons, Cell Width, Wall Height, Depth, Max Wall Angle | 유형 | Update Family. 웹의 F(홀수), N, a, b, d, phi_max |
| Sheet Thickness, Board Thickness | 유형, 길이 | Update Family. 판 2~20 mm (벽 높이의 1/4 이하), Board Thickness 0이면 판 없음 |
| Shelf Width, Shelf Height, Locked Width, Closed Length, Cell Height | 유형, 길이 | 계산값. Locked Width는 잠금 폭이자 위·밑판 길이 |
| Cells, State | 유형, 문자 | 계산값. 줄마다 칸 수와 위의 오목한 칸, Stored / Opening / Locked |

그리는 것: 띠마다 접힌 단면을 깊이만큼 돌출한 솔리드 하나(띠 단면은 깊이 방향으로 어디서나 같다), 겹벽 앞이나 뒤 끝의 둥근 180° 접힘(반지름 = 판 두께), 위판과 밑판, 위판의 핀 4개. 형상 모델은 두께가 0이라, 판마다 띠 안쪽으로 반 장씩 옮긴 뒤 두께를 입혀 겹벽의 두 겹이 맞닿게 했다(Blender 렌더와 같다). 리벳과 밑판의 핀은 넣지 않았다. 위·밑판은 늘 잠금 폭으로 그리므로, 펴는 중의 각도에서는 선반보다 짧다(실제로도 90°에서만 꽂는다). 기본값에서 솔리드는 29개다.

### 선반 검증 (Revit 밖, Revit API를 흉내 낸 시험)

| 경우 | 솔리드 | 실패 | 폭 × 높이 | 칸 높이 | 상태 |
|---|---|---|---|---|---|
| 파일 값 90° | 29 | 0 | 1.7500 × 0.9360 m | 288 mm | Locked |
| 60° (육각형) | 29 | 0 | 2.3500 × 0.8154 m | 248 mm | Opening |
| 30° | 29 | 0 | 2.7892 × 0.4860 m | 138 mm | Opening |
| 0° 입력 → 4.6° | 29 | 0 | 2.9462 × 0.1080 m | 12 mm | Stored (72 mm) |
| F9 N4, a 0.30, b 0.20, d 0.40, 45° | 23 | 0 | 4.1142 × 0.6017 m | 271 mm | 14칸 + 4 |
| N12 F15, b 0.08, 75° | 100 | 0 | 4.0813 × 0.9633 m | 143 mm | 83칸 + 7 |

- 계산(`kirigami_shelf.py`)의 90° 폭 1.750 m, 위·밑판 포함 높이 0.936 m, 칸 18개(4·3·4·3·4)와 위의 오목한 칸 3개와 같다.
- 단면의 중심선과 `honeycomb_profile`(반 장 옮김 포함)의 차이는 3e-17 m 이하, 겹벽 두 겹 사이의 틈은 0이다. 단면은 모두 스스로 겹치지 않는 다각형이고, 가장 짧은 선은 판 두께(6 mm)다.
- 범위 밖 값은 바뀐다 (예: Flats Per Ribbon 4 → 5, Sheet Thickness 30 mm → 20 mm, Wall Angle 0° → 4.6°).
- 보관 자세의 길이는 2.946 m로, 두께 0인 계산의 2.95 m보다 판 두께만큼 짧다.
- Revit 2027에서 실행을 확인했다(12-04).

## Miura-ori 흡음 커튼 벽: Curtain Family

리본의 **Miura** 패널에 있다. 벽 앞 천장 레일에 거는 Miura 판 한 장(PET 펠트 조각 504장, 뒤쪽 천 경첩)이다. 접는 각(Fold Angle) 하나로 폭, 높이, 골 깊이가 함께 정해진다. 끝 멈춤(Wall Width)에서 벽을 덮고(회의), Max Fold Angle에서 한쪽 끝에 모인다(강의).

1. 프로젝트를 열고 바닥 레벨의 뷰로 간다.
2. **Curtain Family**를 누르고 `04_patterns/miura/miura_acoustic.json`(또는 웹에서 저장한 파일)을 고른다.
3. **FoldAtlas Curtain 01**이 레벨 원점에 놓인다. 원점은 벽 가운데 아래의 바닥, 레일 선 위다. 레일이 X 방향, 벽면은 Rail Offset만큼 뒤(−Y), 방이 +Y다. 커튼은 레일의 +X 끝(방에서 보아 왼쪽)으로 모인다. 벽 자체는 그리지 않으니 프로젝트의 벽면을 원점에서 −Y로 0.12 m 떨어지게 둔다.
4. 일부만 덮거나 모은 상태를 그리려면 유형 속성에서 Fold Angle을 고치고 **Update Family**를 누른다(Yoshimura 패널의 같은 버튼, 패밀리 이름으로 구분한다). 가장 작은 값은 벽을 덮는 각(Cover Angle, 기본값 45.9°)이다. 더 작게 넣으면 그 값으로 바뀐다(레일의 끝 멈춤).

| 파라미터 | 종류 | 바뀌는 방식 |
|---|---|---|
| Felt Material, Rail Material, Carrier Material | 유형, 재질 | **바로 바뀜** |
| Show Rail | 인스턴스, 예/아니오 | **바로 바뀜** (레일, 캐리어, 펠트 집게) |
| Fold Angle | 유형, 각도 | Update Family. Cover Angle(덮음)부터 Max Fold Angle(모음)까지 |
| Cells Along Rail, Rows, Straight Crease, Zigzag Crease, Sector Angle, Max Fold Angle | 유형 | Update Family. 웹의 n, m, a, b, γ, θ max. Max Fold Angle은 펠트가 들어가는 각보다 클 수 없다 |
| Felt Thickness, Wall Width, Felt Top, Rail Offset | 유형, 길이 | Update Family. 펠트 3~20 mm (주름 길이의 1/10 이하), 벽 폭 = 끝 멈춤, 펠트 맨 위 높이(레일은 그보다 60 mm 위) |
| Curtain Width, Curtain Height, Valley Depth, Bottom Above Floor, Carrier Pitch | 유형, 길이 | 계산값 |
| Cover Angle | 유형, 각도 | 계산값. 커튼 폭이 Wall Width가 되는 각 |
| Tile Gap, Tiles, Wall Covered, State | 유형, 문자 | 계산값. 골·산 쪽 틈, 조각과 캐리어 수, 덮은 비율, Covering / Partly drawn / Stacked |

그리는 것: 판마다 펠트 조각 하나(core의 판을 주름에서 틈의 절반씩 안으로 들인 평행사변형을 판의 방 쪽 법선 방향으로 펠트 두께만큼 돌출), 레일, 캐리어 22개(캐리어, 걸이, 펠트 집게). 뒤쪽 천은 그리지 않았다(core의 판 자리). 골 쪽 틈은 모았을 때 꺾이는 각 × 펠트 두께(기본값 26.7 mm), 산 쪽은 2 mm. 기본값에서 솔리드는 571개(조각 504, 레일 1, 캐리어 66)다.

### 커튼 검증 (Revit 밖, Revit API를 흉내 낸 시험)

| 경우 | 솔리드 | 실패 | 폭 × 높이 | 골 깊이 | 바닥에서 | 상태 |
|---|---|---|---|---|---|---|
| 파일 값 45.9° | 571 | 0 | 5.998 × 2.790 m | 127 mm | 0.15 m | Covering |
| 72.7° (반) | 571 | 0 | 2.993 × 2.453 m | 169 mm | 0.49 m | Partly drawn |
| 85° | 571 | 0 | 0.912 × 2.378 m | 176 mm | 0.56 m | Stacked |
| 10° 입력 → 45.9° | 571 | 0 | 6.000 × 2.790 m | 127 mm | 0.15 m | Covering |
| γ 60°, a 0.30, b 0.20, n10 m8, 70° | 194 | 0 | 2.039 × 1.567 m | 244 mm | 1.37 m | Partly drawn |
| n30 m20 γ 80°, a = b = 0.20 | 1,294 | 0 | 6.000 × 0.975 m | 196 mm | 1.96 m | Covering (84.2°) |

- 계산(`miura_acoustic.py`)의 덮음 6.00 × 2.79 m, 모음 0.91 × 2.38 m, 골 127 / 176 mm, 틈 26.7 mm와 같다.
- 판의 자리(천)는 `build_miura`와 오차 0, 조각은 모두 자기 판의 평면 위에 있다(7e-16 m 안). 이웃 조각의 맞닿는 가장자리는 모았을 때도 떨어져 있다(골 3.3 mm, 산 0.2 mm).
- `07_site/check_geometry.py`가 이 배치 코드(`curtain_parts`)를 웹의 뷰어 배치(`mpose`)와 덮음, 반, 모음에서 꼭짓점까지 비교한다(오차 9e-16 m 이하). 둘 사이는 회전이라, 커튼이 반대쪽 끝으로 모이는 거울상이면 잡힌다.
- Revit 2027에서 실행을 확인했다(12-04).

## 패밀리 템플릿

"미터법 일반 모델" 템플릿을 Revit 템플릿 폴더에서 자동으로 찾는다(영문 "Metric Generic Model"도 찾는다). 못 찾으면 파일 선택 창이 뜨니 직접 고른다. 보통 `C:\ProgramData\Autodesk\RVT 2027\Family Templates\Korean`에 있다.

## 실행 기록

실행할 때마다 `05_models/revit/last_run.log`에 기록이 남는다. 성공하면 만든 솔리드의 수와 치수, 실패하면 오류 내용 전체가 들어간다. pyRevit 출력 창은 쓰지 않는다(Revit 2027에서 첫 실행 때 그 창이 오류를 낸 것으로 보여 뺐다).

## 파일

```
FoldAtlas.extension/
  lib/foldatlas_core.py        형상 계산 (웹, Blender와 같은 식)
  lib/foldatlas_family.py      패밀리 만들기: 파라미터, 돌출, 연결, 불러오기 (파티션)
  lib/foldatlas_canopy.py      캐노피 패밀리 (위의 공용 함수를 씀)
  lib/foldatlas_pendant.py     Kresling 펜던트 패밀리
  lib/foldatlas_stool.py       Kresling 스툴 테이블 패밀리
  lib/foldatlas_facade.py      Kirigami 입구 외벽 패밀리
  lib/foldatlas_shelf.py       Kirigami 진열 선반 패밀리
  lib/foldatlas_curtain.py     Miura 흡음 커튼 패밀리
  FoldAtlas.tab/Yoshimura.panel/
    Partition.pushbutton/      Partition Family 버튼
    Canopy.pushbutton/         Canopy Family 버튼
    Update.pushbutton/         Update Family 버튼 (패밀리 이름으로 파티션/캐노피/펜던트/스툴/외벽/선반/커튼을 구분)
  FoldAtlas.tab/Kresling.panel/
    Pendant.pushbutton/        Pendant Family 버튼
    Stool.pushbutton/          Stool Family 버튼
  FoldAtlas.tab/Kirigami.panel/
    Facade.pushbutton/         Facade Family 버튼
    Shelf.pushbutton/          Shelf Family 버튼
  FoldAtlas.tab/Miura.panel/
    Curtain.pushbutton/        Curtain Family 버튼
families/                      만들어진 .rfa 파일 (실행 후 생김)
```

## 검증한 것 (Revit 밖)

| 항목 | 결과 |
|---|---|
| 스크립트 문법 | 네 파일 모두 통과 |
| 아치 각도 60°, 140.4°, 180° | 패널 120장, 두께 방향이 모두 바깥쪽, 중심면 오차 1e-15 m |
| 140.4°의 스팬과 높이 | 6.1675 m, 2.0880 m (웹과 같음) |
| 180°의 스팬 | 5.1258 m (지난번 Revit 실행 결과와 같음) |
