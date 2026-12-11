# Fold Atlas 소개 영상 (Remotion)

1분 31초, 1920 × 1080, 30fps, 음악 포함. 결과는 `out/Fold_Atlas_intro.mp4`. 자막은 화면 아래. 시작과 끝 화면에 과목명과 학번·이름(`src/Intro.tsx`의 `COURSE`, `AUTHOR`). Revit 구간에 실행 화면과 유형 속성 캡처(`public/revit/`), 작업 방식 구간에 웹 페이지 구조(Python · 데이터 · JavaScript · pyRevit). 아래 시각은 앞 판 기준이라 몇 초 어긋난다.

| 구간 | 내용 | 자료 |
|---|---|---|
| 0:00 | 제목 | 걷기 프레임 0 |
| 0:04 | 쇼룸 걷기 + 왼쪽 줄 | `public/walk` (= 06_visuals/walkthrough/final) |
| 0:14 | 펜던트 시뮬레이터 | `public/cap/pendant` (페이지를 실제로 조작해 찍은 프레임) |
| 0:29 | 곡면 파티션: 아치 각도, 형상 파라미터(모듈 4 → 6, 패널 밑각), 파라미터 저장 | `public/cap/partition` |
| 0:51 | 파라미터 파일 → pyRevit → Revit 실행 화면 | 페이지가 실제로 저장한 json, `public/revit/revit_partition.png` (사용자 캡처, 제목 줄은 잘라 냄) |
| 1:00 | 진열 선반 펼치기 | `public/cap/shelf` |
| 1:07 | 같은 자리, 다른 접힘 | `public/shots` (= 06_visuals/showroom_front) |
| 1:12 | 작업 방식 (AI 에이전트와 만든 과정) | `public/renders` (= 07_site/renders) |
| 1:25 | 마무리, 음악 출처 | |

음악: "Inspired" Kevin MacLeod (incompetech.com), CC BY 4.0. 출처 표기는 마지막 화면에 있다.

`public/walk`, `public/shots`, `public/renders`는 원본 폴더로 가는 연결(junction)이다.

## 다시 만들기

Node.js는 `%LOCALAPPDATA%\Programs\node-v26.14.0-win-x64` (사용자 PATH에 추가됨).

webpack이 경로의 `!`를 받지 않으므로(`C:\!Claude\...`), 임시 드라이브를 잡고 거기서 실행한다.

```powershell
subst V: "C:\!Claude\Agentic_final\09_video"
cd V:\
npm run capture        # 시뮬레이터 프레임 다시 찍기 (페이지를 고쳤을 때만)
npx remotion studio    # 미리 보기
npm run render         # out/Fold_Atlas_intro.mp4
subst V: /D
```

- 찍기(`capture/capture_sim.mjs`)는 페이지의 시계(performance.now, requestAnimationFrame)를 가상 시계로 바꿔 1/30초씩 진행하며 한 장씩 찍는다. 그래서 컴퓨터가 느려도 움직임이 실제 속도와 같다.
- 음악은 `src/music.tsx`의 `FILE`, `CREDIT`에 넣는다. 파일은 `public/music/`.
