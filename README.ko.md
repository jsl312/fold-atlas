# Fold Atlas (Agentic Final Project)

[English](README.md) · **한국어**

접이 패턴이 건축요소가 되기까지를 보여 주는 카탈로그 웹페이지를 만든다.
패턴을 고르면 3D로 접어 보고 돌려 볼 수 있고, 그 패턴으로 만드는 건축요소마다 정보, Blender 렌더, Revit 파일을 제공한다.

## 쇼룸 웹페이지 (최종 결과물)

| 항목 | 내용 |
|---|---|
| 바로 보기 | **https://jsl312.github.io/fold-atlas/06_visuals/web/** (GitHub Pages) |
| 내려받아 열기 | 저장소를 받아 `06_visuals/web/index.html`을 Chrome이나 Edge로 연다. 설치, 서버, 인터넷 없이 실행 |
| 언어 | 영어 기본, 오른쪽 위 EN · 한국어 전환 |
| 소개 영상 | `09_video/out/Fold_Atlas_intro.mp4` (만드는 법: `09_video/README.md`) |
| 올리지 않은 것 | Blender 원본(.blend), 시연용 zip, 사람·가구 에셋. 용량(파일당 100 MB) 제한과 RenderPeople 재배포 금지 라이선스 때문 |
| 사용한 외부 자료 | three.js r128 (MIT), 가구·식물 Poly Haven (CC0), 사람 RenderPeople 무료 샘플(렌더 이미지로만 포함), 음악 "Inspired" Kevin MacLeod (CC BY 4.0) |

## 현재 방향

| 항목 | 내용 |
|---|---|
| 최종 결과물 | 웹페이지 (Origami Simulator처럼 뷰어가 중심) |
| 패턴 | Yoshimura, Kresling, Kirigami, Miura-ori 넷, 요소 7개로 확정 (2026-12-02, Waterbomb은 뺌, [배분](02_research/패턴별_요소_배분.md)) |
| 요소마다 넣는 것 | 재질과 구동 방식 등 기본 정보, Blender 렌더, 파라미터로 조절하는 Revit 요소 |
| 세 도구의 연결 | 웹에서 내보낸 파라미터 파일 하나를 Blender와 Revit 스크립트가 함께 읽음 |
| 디자인 | 어두운 배경에 형상이 조명을 받아 떠오르는 전시 느낌 |
| 사용 도구 | Blender 5.2, Revit 2027, pyRevit |

대지를 정해 파빌리온을 설계하던 이전 방향(야외 잔디밭, 실내 라운지)은 보류했다. 그때 만든 계산과 리서치는 각 요소의 내용으로 쓴다.

## 작업 순서

| 단계 | 작업 | 상태 |
|---|---|---|
| 1 | 공통 파라미터 파일 형식 정하기 | 완료 |
| 2 | 웹 3D 뷰어 (Yoshimura) | 완료 |
| 3 | 건축요소 정의: 패턴마다 2개. Yoshimura는 곡면 파티션, 천장 캐노피 | 둘 다 완료 (캐노피는 볼록형으로 다시 함) |
| 4 | Blender 렌더 | 곡면 파티션, 천장 캐노피, Kresling 펜던트, 스툴 테이블, Kirigami 외벽 루버, 진열 선반, Miura 흡음 커튼 벽 완료 |
| 5 | Revit (pyRevit 스크립트) | 요소 일곱 개 모두 완료. Revit 2027에서 실행 확인 |
| 6 | 한 페이지로 합치기 | 완료. 요소마다 고유한 시나리오(라운지, 캐노피 홀, 펜던트 홀, 팝업 갤러리 라운지) 포함 |
| 6-1 | 모형 재단 도면 (SVG, DXF) | 완료. Yoshimura, Kresling은 축척, 시트, 풀칠 날개를 정해 저장. Kirigami는 판 한 장(칼집, 연결점, 와이어 구멍)을 실물 1:1이나 모형 축척으로 저장. 진열 선반은 띠 사이 칼집, 180° 접힘, 리벳 구멍을 그리고 1:1이면 시판 PP 판(3000 × 1500) 두 장으로 나눈다. Miura 흡음 커튼은 천 한 장(주름, 조각 자리)과 펠트 조각 504장(1:1이면 펠트 판 10장). 계산 검사까지 했고, 레이저 프로그램에서 열기와 실제 재단은 아직 |
| 7 | 다음 패턴으로 복제 | Kresling 진행 중: 3D 뷰어 완료, 펜던트 설계 시트, 렌더, Revit 패밀리, 펜던트 홀 배치, 비교 영상, 페르소나 실험 완료, 스툴 테이블 설계 시트, 렌더, Revit 패밀리, 갤러리 라운지 배치, 비교 영상, 페르소나 실험 완료. Kirigami: 3D 뷰어, 입구 외벽 루버(2층 외피, 자동 조절) 설계 시트, 렌더, Revit 패밀리 완료, 펼치는 진열 선반(판 한 장 벌집) 설계 시트, 렌더, Revit 패밀리 완료. Miura-ori: 3D 뷰어, 흡음 커튼 벽(천장 레일, 덮으면 흡음, 모으면 반사) 설계 시트, 렌더, Revit 패밀리 완료 |

## 폴더 구조

| 폴더 | 내용 |
|---|---|
| `00_brief/` | 과제 안내문 |
| `01_weekly/` | 주차별 진행 기록 (주간 보고용) |
| `02_research/` | 패턴 카탈로그, 사례 리서치, 검증, 이전 방향의 검토 문서 |
| `03_tools/` | 이전에 만든 도구 (전개도 생성기, 배치도 등) |
| `04_patterns/` | 아틀라스 데이터: `atlas.json`(패턴 순서), 패턴별 폴더(패턴 카드, 요소 spec, 파라미터 파일), 시나리오 배치(요소마다 하나: 라운지, 캐노피 홀, 펜던트 홀, 갤러리 라운지) |
| `05_models/` | Blender, Revit 스크립트와 모델 |
| `06_visuals/` | 렌더, 영상, 발표 자료 |
| `07_site/` | 최종 웹페이지 (Fold Atlas) |
| `08_simulation/` | 페르소나 150명의 반응 시뮬레이션. 라운지(넘어짐 계산), 캐노피 홀(손 닿음, 잔향, 줄 하중), 펜던트 홀(고리 손 닿음, 머리 높이, 눈부심, 매달림 하중), 갤러리 라운지(넘어뜨리는 힘, 모드 바꿈 운반, 보관, 눈높이)에 같은 150명을 쓴다 |

## 주요 문서

- [발표 대본](발표_대본.md): 논의 영역, 작업 범위, 시연 순서, 예상 질문
- [시연 안내](시연_안내.md): 다른 컴퓨터에서 여는 방법
- [구조 규약: 패턴 / 요소 / 시나리오, 새 패턴 체크리스트](00_brief/구조_규약.md)
- [웹 결과물 설명과 파라미터 파일 형식](07_site/README.md)
- [모형 재단 도면의 규칙과 한계](07_site/README.md#모형-재단-도면)
- [페르소나 반응 시뮬레이션](08_simulation/README.md)
- [라운지 적용](02_research/라운지_적용.md): 다섯 가지 파티션과 여섯 구역, 일반 파티션과의 워크쓰루 비교, 흡음 어림
- [캐노피 홀 적용](02_research/캐노피홀_적용.md): 네 가지 캐노피와 다섯 구역, 일반 캐노피(패브릭 돛)와의 워크쓰루 비교, 페르소나 반응 실험
- [펜던트 홀 적용](02_research/펜던트홀_적용.md): Kresling 펜던트만의 시나리오. 다섯 구역, 쓰임별 다섯 크기, 네 길이의 쓰임, 원통 펜던트와의 비교 영상, 페르소나 반응 실험
- [갤러리 라운지 적용](02_research/갤러리라운지_적용.md): 스툴 테이블만의 시나리오. 세 모드(평소, 전시, 리셉션), 18개와 일반 가구 40개, 모드 바꿈 운반, 비교 영상, 페르소나 반응 실험
- [Kirigami 입구 외벽 루버 설계](02_research/kirigami_louver_설계.md): 형상 모델(단단한 날개, 연결점), 입구 외피(7열 × 2층), 자동 조절(해 따라, 패턴), 해와 바람 계산, 렌더, Revit 패밀리
- [Kirigami 펼치는 진열 선반 설계](02_research/kirigami_shelf_설계.md): 판 한 장 벌집(띠 사이 칼집, 겹벽 자리 180° 접힘), 형상 모델(벽 각도 하나), 90° 잠금, 하중과 처짐 계산, 렌더, Revit 패밀리
- [Miura-ori 흡음 커튼 벽 설계](02_research/miura_acoustic_설계.md): 강체 Miura 형상 모델(접는 각 하나), 천장 레일에 거는 판 한 장, 회의(덮음)와 강의(모음), 펠트 판과 천 경첩의 틈, 무게와 줄 힘, 흡음 근거
- [Kresling 활용 제안](02_research/Kresling_활용_제안.md): 리서치, 후보 네 가지, 고른 요소 두 개(펜던트, 스툴 기둥)
- [곡면 파티션 설계](02_research/곡면파티션_설계.md): 작동원리, 구조 방식 후보, 재질, 결정할 것 (진행 중)
- [접이 패턴 카탈로그](02_research/접이패턴_카탈로그.md): 12개 패턴을 접어 보고 공간 유형별로 비교
- [사례 리서치](02_research/사례_리서치.md): 연구 6건과 지어진 사례 6건
- [검증: 세워 쓰는 벽과 Kresling 타워](02_research/검증_벽과_타워.md): 바람 계산과 시뮬레이터 확인
- [1주차 기록](01_weekly/week01.md), [2주차 기록](01_weekly/week02.md)

### 보류한 이전 방향

- [실내 전환 검토](02_research/실내_전환_검토.md): 접이 요소의 실내 역할, 장점과 위험
- [배치 계획](02_research/배치_계획.md): 야외 잔디밭 안
- [대지 검토](02_research/대지_검토.md): 중앙도서관 앞 잔디밭

## 링크

- **Fold Atlas (게시본, 최종 결과물)**: https://claude.ai/artifact/32yHpKghffvDVjJ1jJSL6D
- Yoshimura Vault Studio: https://claude.ai/artifact/G72DdCBdZdMEfnAEnBosfC
- Kresling Tower Studio: https://claude.ai/artifact/VhTmH3U6Rd56CvkwV7erBJ
- Folding Lounge Studio (보류한 방향): https://claude.ai/artifact/PNWPDj8MRqKEhaJWqaQTy3
- 도서관 잔디밭 배치도 (보류한 방향): https://claude.ai/artifact/6eoxiiwDwPCjQFNBagYgiP
- Origami Simulator: https://origamisimulator.org/
- 원본 저장소: https://github.com/amandaghassaei/OrigamiSimulator
