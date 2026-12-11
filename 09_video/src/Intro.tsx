import React from "react";
import {AbsoluteFill, Img, Sequence, interpolate, staticFile, useCurrentFrame, Easing} from "remotion";
import pendant from "../public/cap/pendant.json";
import partition from "../public/cap/partition.json";
import shelf from "../public/cap/shelf.json";
import {MUSIC} from "./music";

/* ---------- look ---------- */
const FONT = '"Noto Sans KR","Malgun Gothic",sans-serif';
const BG = "#0f0e0d", INK = "#f5f1ea", MUTE = "rgba(245,241,234,.62)", ACCENT = "#e9b872", BLUE = "#8ab8ff";
const pad = (n: number) => String(n).padStart(4, "0");
const ease = Easing.bezier(0.33, 0, 0.2, 1);
const fade = (f: number, len: number, inn = 10, out = 10) =>
  Math.min(interpolate(f, [0, inn], [0, 1], {extrapolateLeft: "clamp", extrapolateRight: "clamp"}),
           interpolate(f, [len - out, len], [1, 0], {extrapolateLeft: "clamp", extrapolateRight: "clamp"}));

type Cap = {frames: number; cursor: number[][]; clicks: number[]; marks: Record<string, number>; param?: any; paramName?: string};

/* ---------- segment lengths (frames at 30 fps) ---------- */
const P_SKIP = 10, Q_SKIP = 20, S_SKIP = 40;
const SEG = {
  intro: 105,
  walk: 270,
  pendant: (pendant as Cap).frames - P_SKIP,
  partition: (partition as Cap).frames - Q_SKIP,
  revit: 330,
  shelf: (shelf as Cap).frames - S_SKIP,
  montage: 135,
  process: 450,
  outro: 120,
};
const ORDER = ["intro", "walk", "pendant", "partition", "revit", "shelf", "montage", "process", "outro"] as const;
const START: Record<string, number> = {};
let acc = 0;
for (const k of ORDER){ START[k] = acc; acc += SEG[k]; }
export const TOTAL = acc;

/* ---------- small pieces ---------- */
const Caption: React.FC<{text: string; sub?: string; f: number; len: number; bottom?: number}> = ({text, sub, f, len, bottom = 54}) => {
  const o = fade(f, len, 8, 8), y = interpolate(f, [0, 10], [14, 0], {extrapolateRight: "clamp", easing: ease});
  return (
    <div style={{position: "absolute", bottom, left: 0, right: 0, display: "flex", justifyContent: "center", opacity: o, transform: `translateY(${y}px)`}}>
      <div style={{background: "rgba(15,14,13,.72)", backdropFilter: "blur(6px)", border: "1px solid rgba(245,241,234,.14)", borderRadius: 14,
        padding: "16px 30px", fontFamily: FONT, color: INK, textAlign: "center"}}>
        <div style={{fontSize: 38, fontWeight: 700, letterSpacing: "-.01em"}}>{text}</div>
        {sub && <div style={{fontSize: 22, color: MUTE, marginTop: 6}}>{sub}</div>}
      </div>
    </div>
  );
};
/* captions keyed to frames: [[from, text, sub?], ...] */
const Captions: React.FC<{f: number; list: [number, string, string?][]; end: number; bottom?: number}> = ({f, list, end, bottom}) => {
  for (let i = list.length - 1; i >= 0; i--){
    const [from, text, sub] = list[i];
    if (f >= from){ const to = i + 1 < list.length ? list[i + 1][0] : end; if (f >= to) return null;
      return <Caption key={i} text={text} sub={sub} f={f - from} len={to - from} bottom={bottom} />; }
  }
  return null;
};
const Cursor: React.FC<{cap: Cap; i: number}> = ({cap, i}) => {
  const c = cap.cursor[Math.min(cap.cursor.length - 1, Math.max(0, i))]; if (!c) return null;
  const click = cap.clicks.filter(k => k <= i && i - k < 14).pop();
  const r = click == null ? 0 : interpolate(i - click, [0, 14], [6, 46]), ro = click == null ? 0 : interpolate(i - click, [0, 14], [0.9, 0]);
  return (
    <>
      {click != null && <div style={{position: "absolute", left: c[0] - r, top: c[1] - r, width: r * 2, height: r * 2, borderRadius: "50%", border: `3px solid ${ACCENT}`, opacity: ro}} />}
      <svg style={{position: "absolute", left: c[0] - 3, top: c[1] - 2, filter: "drop-shadow(0 2px 4px rgba(0,0,0,.6))"}} width="30" height="36" viewBox="0 0 30 36">
        <path d="M3 2 L3 28 L10 21 L15 33 L20 31 L15 19 L25 19 Z" fill="#fff" stroke="#111" strokeWidth="1.6" strokeLinejoin="round" />
      </svg>
    </>
  );
};
const Frames: React.FC<{shot: string; cap: Cap; skip?: number}> = ({shot, cap, skip = 0}) => {
  const f = useCurrentFrame(), i = Math.min(cap.frames - 1, f + skip);
  return (
    <AbsoluteFill>
      <Img src={staticFile(`cap/${shot}/f_${pad(i)}.jpg`)} style={{width: 1920, height: 1080}} />
      <Cursor cap={cap} i={i} />
    </AbsoluteFill>
  );
};
const Shade: React.FC<{len: number; inn?: number; out?: number}> = ({len, inn = 10, out = 10}) => {
  const f = useCurrentFrame();
  return <AbsoluteFill style={{background: "#000", opacity: 1 - fade(f, len, inn, out), pointerEvents: "none"}} />;
};

/* course and author, small, at the start and the end */
const COURSE = "2026-2 Agentic AI for Spatial Design & Management";
const AUTHOR = "2021153024 실내건축학과 임준섭";
const Credit: React.FC<{o: number; bottom?: number}> = ({o, bottom = 44}) => (
  <div style={{position: "absolute", left: 0, right: 0, bottom, textAlign: "center", fontFamily: FONT, fontSize: 20, color: "rgba(245,241,234,.78)", opacity: o, letterSpacing: ".02em"}}>
    {COURSE}<span style={{margin: "0 14px", color: ACCENT}}>|</span>{AUTHOR}
  </div>
);

/* ---------- 1. title ---------- */
const IntroSeg = () => {
  const f = useCurrentFrame();
  const s = interpolate(f, [0, SEG.intro], [1.08, 1.0]);
  const t = interpolate(f, [12, 40], [0, 1], {extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease});
  const t2 = interpolate(f, [34, 60], [0, 1], {extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease});
  return (
    <AbsoluteFill style={{background: BG}}>
      <Img src={staticFile("walk/path_0000.jpg")} style={{width: 1920, height: 1080, transform: `scale(${s})`, filter: "brightness(.55)"}} />
      <AbsoluteFill style={{justifyContent: "center", alignItems: "center", fontFamily: FONT, color: INK}}>
        <div style={{fontSize: 22, letterSpacing: ".5em", color: ACCENT, opacity: t, marginBottom: 18}}>ORIGAMI · ARCHITECTURE</div>
        <div style={{fontSize: 132, fontWeight: 700, letterSpacing: ".18em", opacity: t, transform: `translateY(${(1 - t) * 24}px)`}}>FOLD ATLAS</div>
        <div style={{fontSize: 40, marginTop: 18, opacity: t2, transform: `translateY(${(1 - t2) * 16}px)`}}>접어서 바뀌는 공간 · 쇼룸 워크스루</div>
        <div style={{fontSize: 24, marginTop: 26, color: MUTE, opacity: t2}}>4가지 접이 패턴 · 7가지 건축 요소 · 웹 · Blender · Revit</div>
      </AbsoluteFill>
      <Credit o={t2} />
      <Shade len={SEG.intro} inn={14} out={12} />
    </AbsoluteFill>
  );
};

/* ---------- 2. walk through the showroom (the page's own 1351 frames) ---------- */
const ROOMS = [
  {key: 0, name: "입구", el: "외벽 루버", pat: "Kirigami"}, {key: 300, name: "카페", el: "펜던트", pat: "Kresling"},
  {key: 492, name: "라운지", el: "스툴 테이블", pat: "Kresling"}, {key: 700, name: "캐노피 홀", el: "천장 캐노피", pat: "Yoshimura"},
  {key: 891, name: "열람실", el: "곡면 파티션", pat: "Yoshimura"}, {key: 1083, name: "숍", el: "접이 선반", pat: "Kirigami"},
  {key: 1170, name: "출구", el: "외벽 루버", pat: "Kirigami"},
];
const WALK_END = 1300;
const WalkSeg = () => {
  const f = useCurrentFrame();
  const w = Math.round(interpolate(f, [0, SEG.walk - 1], [0, WALK_END], {easing: Easing.bezier(0.35, 0.1, 0.65, 0.9)}));
  const room = [...ROOMS].reverse().find(r => w >= r.key - 25)!;
  const near = Math.abs(w - room.key) < 90 || w < 60;
  const lo = 300, hi = 780, y = (k: number) => lo + (hi - lo) * k / WALK_END;
  return (
    <AbsoluteFill style={{background: BG}}>
      <Img src={staticFile(`walk/path_${pad(w)}.jpg`)} style={{width: 1920, height: 1080}} />
      {/* the page's left rail: a line, a dot per room, a ring where you are */}
      <svg style={{position: "absolute", left: 0, top: 0}} width="300" height="1080">
        <line x1="44" y1={lo} x2="44" y2={hi} stroke="rgba(245,241,234,.35)" strokeWidth="2" />
        {ROOMS.map(r => <circle key={r.key} cx="44" cy={y(r.key)} r="5" fill={r === room ? INK : "rgba(245,241,234,.55)"} />)}
        <circle cx="44" cy={y(w)} r="11" fill="none" stroke={ACCENT} strokeWidth="3" />
        <text x="66" y={y(room.key) + 7} fill={INK} fontFamily={FONT} fontSize="20">{room.name}</text>
      </svg>
      <div style={{position: "absolute", left: 120, top: 80, fontFamily: FONT, color: INK, opacity: near ? 1 : 0.0, textShadow: "0 2px 14px rgba(0,0,0,.6)"}}>
        <div style={{fontSize: 20, letterSpacing: ".3em", color: ACCENT}}>{room.pat.toUpperCase()}</div>
        <div style={{fontSize: 52, fontWeight: 700}}>{room.name} · {room.el}</div>
      </div>
      <Captions f={f} end={SEG.walk} list={[[0, "스크롤로 쇼룸 워크스루", "공간마다 접이 요소 하나 · 끝에서 처음으로 순환"], [150, "왼쪽 줄: 현재 위치 표시 · 클릭으로 바로 이동"]]} />
      <Shade len={SEG.walk} inn={8} out={10} />
    </AbsoluteFill>
  );
};

/* ---------- 3. pendant in the simulator ---------- */
const PendantSeg = () => {
  const f = useCurrentFrame(), m = (pendant as Cap).marks, k = (n: number) => n - P_SKIP;
  return (
    <AbsoluteFill style={{background: BG}}>
      <Frames shot="pendant" cap={pendant as Cap} skip={P_SKIP} />
      <Captions f={f} end={SEG.pendant} list={[
        [0, "카페 · Kresling 펜던트", "장면 속 요소 클릭"],
        [k(m.open) + 4, "그 자리에서 3D 시뮬레이터로 전환"],
        [k(m.stops), "층마다 두 가지 안정 자세", "길이 1.36 · 0.98 · 0.60 · 0.22 m"],
        [k(m.orbit), "드래그로 회전"],
        [k(m.ghost), "속 보기: 안쪽 고리와 구조"],
        [k(m.man), "사람 1.7 m와 크기 비교"],
      ]} />
      <Shade len={SEG.pendant} inn={8} out={8} />
    </AbsoluteFill>
  );
};

/* ---------- 4. partition: arch angle, then the Revit part and the parameter file ---------- */
const PartitionSeg = () => {
  const f = useCurrentFrame(), m = (partition as Cap).marks, k = (n: number) => n - Q_SKIP;
  return (
    <AbsoluteFill style={{background: BG}}>
      <Frames shot="partition" cap={partition as Cap} skip={Q_SKIP} />
      <Captions f={f} end={SEG.partition} list={[
        [0, "열람실 · Yoshimura 곡면 파티션"],
        [k(m.arch), "아치 각도 변경", "판마다 위치 · 기울기 재계산"],
        [k(m.params), "형상 파라미터 변경"],
        [k(m.modules), "스팬 방향 모듈 4 → 6", "가로 3.12 → 4.65 m"],
        [k(m.alpha), "패널 밑각", "판 각도에 따른 높이 · 주름 모양 변화"],
        [k(m.revit), "오른쪽: 재질 · 구조 · Revit 패밀리 제작법"],
        [k(m.save) + 4, "파라미터 저장", "변경한 형상 그대로 · " + ((partition as Cap).paramName || "yoshimura_partition.json")],
      ]} />
      <Shade len={SEG.partition} inn={8} out={10} />
    </AbsoluteFill>
  );
};

/* ---------- 5. from the parameter file to Revit (diagram; the page's real saved file) ---------- */
const RevitSeg = () => {
  const f = useCurrentFrame();
  const p = (partition as Cap).param || {};
  const json = JSON.stringify({schema: p.schema, pattern: p.pattern, element: p.element, params: p.params, state: p.state}, null, 2).split("\n");
  const shown = Math.floor(interpolate(f, [8, 70], [0, json.length], {extrapolateLeft: "clamp", extrapolateRight: "clamp"}));
  const cl = {extrapolateLeft: "clamp", extrapolateRight: "clamp"} as const;
  const a1 = interpolate(f, [58, 84], [0, 1], {...cl, easing: ease});
  const a2 = interpolate(f, [80, 110], [0, 1], {...cl, easing: ease});
  const hi = Math.min(interpolate(f, [118, 128], [0, 1], cl), interpolate(f, [196, 210], [1, 0], cl));
  const a3 = interpolate(f, [212, 236], [0, 1], {...cl, easing: ease});
  const card: React.CSSProperties = {background: "rgba(245,241,234,.05)", border: "1px solid rgba(245,241,234,.16)", borderRadius: 18, padding: "24px 26px", color: INK, fontFamily: FONT};
  // the user's Revit capture (title bar cut off), 1024 × 980
  const SH = 690, SW = Math.round(SH * 1024 / 980), SX = 730, SY = 196, sc = SW / 1024;
  const TX = SX + SW + 30, TW = 1920 - TX - 60, ts = TW / 508;
  return (
    <AbsoluteFill style={{background: BG, fontFamily: FONT}}>
      <div style={{position: "absolute", top: 40, left: 0, right: 0, textAlign: "center", color: INK}}>
        <div style={{fontSize: 22, letterSpacing: ".3em", color: ACCENT}}>BIM</div>
        <div style={{fontSize: 48, fontWeight: 700, marginTop: 4}}>웹 파라미터 → Revit 패밀리</div>
      </div>
      <div style={{position: "absolute", top: SY, left: 80, width: 440, ...card, fontFamily: "Consolas, monospace", fontSize: 19, lineHeight: 1.42, height: SH, boxSizing: "border-box", overflow: "hidden"}}>
        <div style={{fontFamily: FONT, fontSize: 19, color: MUTE, marginBottom: 12}}>웹에서 저장한 {(partition as Cap).paramName || "yoshimura_partition.json"}</div>
        {json.slice(0, shown).map((l, i) => <div key={i} style={{whiteSpace: "pre", color: /"\w+":/.test(l) ? INK : MUTE}}>{l}</div>)}
      </div>
      {/* arrow + the pyRevit step */}
      <div style={{position: "absolute", top: SY + SH / 2 - 50, left: 534, width: 186, opacity: a1, textAlign: "center", color: INK}}>
        <svg width="186" height="40"><line x1="6" y1="20" x2={6 + 166 * a1} y2="20" stroke={ACCENT} strokeWidth="4" /><path d={`M${166 * a1 - 4} 8 L${178 * a1} 20 L${166 * a1 - 4} 32`} fill="none" stroke={ACCENT} strokeWidth="4" /></svg>
        <div style={{fontSize: 22, marginTop: 8}}>pyRevit</div>
        <div style={{fontSize: 18, color: MUTE, lineHeight: 1.35}}>FoldAtlas 탭<br />Partition Family</div>
      </div>
      {/* the real Revit screen */}
      <div style={{position: "absolute", top: SY - 40, left: SX, fontSize: 20, color: MUTE, opacity: a2}}>Revit 2027 · 실제 실행 화면</div>
      <div style={{position: "absolute", top: SY, left: SX, width: SW, height: SH, borderRadius: 12, overflow: "hidden", border: "1px solid rgba(245,241,234,.2)",
        opacity: a2, transform: `translateY(${(1 - a2) * 24}px)`, boxShadow: "0 20px 60px rgba(0,0,0,.5)"}}>
        <Img src={staticFile("revit/revit_partition.png")} style={{width: SW, height: SH}} />
        {/* the FoldAtlas tab and the Partition Family button */}
        <div style={{position: "absolute", left: 876 * sc, top: 0, width: 66 * sc, height: 22 * sc, border: `3px solid ${ACCENT}`, borderRadius: 4, opacity: hi}} />
        <div style={{position: "absolute", left: 286 * sc, top: 24 * sc, width: 58 * sc, height: 40 * sc, border: `3px solid ${ACCENT}`, borderRadius: 4, opacity: hi}} />
        <div style={{position: "absolute", left: 405 * sc, top: 430 * sc, width: 455 * sc, height: 340 * sc, border: `3px solid ${ACCENT}`, borderRadius: 8,
          opacity: Math.min(interpolate(f, [150, 160], [0, 1], cl), interpolate(f, [200, 212], [1, 0], cl))}} />
      </div>
      {/* the user's capture of the family's Type Properties (508 × 599) */}
      <div style={{position: "absolute", top: SY - 40, left: TX, fontSize: 20, color: MUTE, opacity: a3}}>유형 속성</div>
      <div style={{position: "absolute", top: SY, left: TX, width: TW, height: TW * 599 / 508, borderRadius: 10, overflow: "hidden", border: "1px solid rgba(245,241,234,.2)",
        opacity: a3, transform: `translateX(${(1 - a3) * 20}px)`, boxShadow: "0 20px 60px rgba(0,0,0,.5)"}}>
        <Img src={staticFile("revit/revit_type.png")} style={{width: TW, height: TW * 599 / 508}} />
        <div style={{position: "absolute", left: 26 * ts, top: 303 * ts, width: 440 * ts, height: 147 * ts, border: `3px solid ${ACCENT}`, borderRadius: 4,
          opacity: interpolate(f, [236, 248], [0, 1], cl)}} />
      </div>
      <div style={{position: "absolute", top: SY + TW * 599 / 508 + 18, left: TX, width: TW, fontSize: 19, lineHeight: 1.5, color: INK, opacity: interpolate(f, [240, 254], [0, 1], cl)}}>
        Arch Angle, Modules, Panel Base Angle…<br />
        <span style={{color: ACCENT}}>웹과 같은 형상 파라미터</span> · 값 변경 후 <b>Update Family</b>
        <div style={{color: MUTE, fontSize: 17, marginTop: 6}}>두께 · 재질: 즉시 반영</div>
      </div>
      <div style={{position: "absolute", top: SY + SH + 22, left: SX, width: 1920 - SX - 60, fontSize: 22, color: INK, opacity: a3}}>
        파라미터 파일 하나 · <b>웹 · Blender · Revit</b> 공통 <span style={{color: MUTE, fontSize: 19}}>· 7가지 요소 모두 Revit 2027에서 실행 확인</span>
      </div>
      <Shade len={SEG.revit} inn={10} out={10} />
    </AbsoluteFill>
  );
};

/* ---------- 6. shelf opening ---------- */
const ShelfSeg = () => {
  const f = useCurrentFrame(), m = (shelf as Cap).marks, k = (n: number) => n - S_SKIP;
  return (
    <AbsoluteFill style={{background: BG}}>
      <Frames shot="shelf" cap={shelf as Cap} skip={S_SKIP} />
      <Captions f={f} end={SEG.shelf} list={[[0, "숍 · Kirigami 진열 선반"], [k(m.open), "칼집 낸 판 한 장 → 벌집 선반", "보관 시 72 mm · 90°에서 잠금"]]} />
      <Shade len={SEG.shelf} inn={8} out={10} />
    </AbsoluteFill>
  );
};

/* ---------- 7. the same views, other folds ---------- */
const MONT = [
  {pat: "KIRIGAMI", el: "입구 외벽 루버", sub: "접힘 85 → 55 → 20 %", f: ["entrance_walk", "entrance_noon_f55", "entrance_dusk_f20"]},
  {pat: "YOSHIMURA", el: "천장 캐노피", sub: "한 장 · 낮게 2.9 m · 여섯 장 계단식", f: ["canopy_walk", "canopy_tea", "canopy_listen"]},
  {pat: "KRESLING", el: "스툴 테이블", sub: "높이 0.45 · 0.65 · 1.05 m", f: ["lounge_stool", "lounge_walk", "lounge_plinth"]},
];
const MontageSeg = () => {
  const f = useCurrentFrame(), per = SEG.montage / MONT.length, g = Math.min(MONT.length - 1, Math.floor(f / per)), lf = f - g * per, it = MONT[g];
  const third = per / 3;
  return (
    <AbsoluteFill style={{background: BG}}>
      {it.f.map((n, i) => {
        const o = i === 0 ? 1 : interpolate(lf, [i * third - 6, i * third + 4], [0, 1], {extrapolateLeft: "clamp", extrapolateRight: "clamp"});
        const s = interpolate(lf, [0, per], [1.0, 1.05]);
        return <Img key={n} src={staticFile(`shots/showroom_front_${n}.jpg`)} style={{position: "absolute", width: 1920, height: 1080, opacity: o, transform: `scale(${s})`}} />;
      })}
      <div style={{position: "absolute", left: 110, top: 80, fontFamily: FONT, color: INK, textShadow: "0 2px 14px rgba(0,0,0,.6)"}}>
        <div style={{fontSize: 20, letterSpacing: ".3em", color: ACCENT}}>{it.pat}</div>
        <div style={{fontSize: 52, fontWeight: 700}}>{it.el}</div>
        <div style={{fontSize: 26, color: INK, opacity: .85}}>{it.sub}</div>
      </div>
      <Captions f={f} end={SEG.montage} list={[[0, "같은 자리, 다른 접힘", "쓰임에 따라 달라지는 모양"]]} />
      <Shade len={SEG.montage} inn={8} out={10} />
    </AbsoluteFill>
  );
};

/* ---------- 8. how it was made: the agent's way of working ---------- */
const STEPS = [
  {n: "01", t: "질문으로 시작", d: "에이전트와 묻고 답하며 리서치", x: "접이 패턴 12개 비교 · 사례 12건"},
  {n: "02", t: "규칙부터 정하기", d: "패턴 → 요소 → 공간, 3단 구조", x: "4 패턴 · 7 요소 · 요소별 공간"},
  {n: "03", t: "계산은 한 곳에서", d: "형상 계산 파이썬 파일 하나", x: "웹 · Blender · Revit 공통 식"},
  {n: "04", t: "숫자로 검사", d: "웹과 Python의 꼭짓점을 하나하나 비교", x: "오차 1e-15 m 이하 · 재단 도면도 검사"},
  {n: "05", t: "보고, 고치고, 반복", d: "렌더 · 브라우저에서 직접 확인", x: "피드백마다 수정 → 다시 확인"},
];
/* the web page: built ahead of time in Python and Blender, run in the browser in JavaScript, handed to Revit as a JSON file */
const ARCH: {t: string; s: string; w: number; hl?: boolean; items: [string, string][]}[] = [
  {t: "Python · Blender", s: "미리 계산하고 렌더", w: 430, items: [
    ["foldatlas_core.py", "형상 계산 (웹 · Blender · Revit 공통 식)"],
    ["walkthrough.py", "걷기 프레임 1351장과 카메라"],
    ["showroom.py", "공간 장면 렌더 · 요소 배치 데이터"],
    ["check_geometry.py", "웹과 Python 꼭짓점 비교"]]},
  {t: "데이터", s: "JSON과 이미지", w: 380, items: [
    ["04_patterns/*.json", "패턴 · 요소 · 파라미터"],
    ["*.jpg", "걷기 프레임 · 장면 사진 · 재질"],
    ["simdata.js · cams.js", "JS로 묶은 데이터 · 더블클릭 실행"]]},
  {t: "브라우저 · JavaScript", s: "보는 사람의 화면에서 실행", w: 440, hl: true, items: [
    ["index.html", "스크롤 걷기 · 왼쪽 줄 · 장면 보기"],
    ["sim.js + three.js", "3D 시뮬레이터 (형상 계산의 JS 사본)"],
    ["atlas_parts.js", "요소 정보 · 재단 도면 SVG / DXF"]]},
  {t: "Revit · pyRevit", s: "파라미터 저장 → 패밀리", w: 310, items: [
    ["FoldAtlas.extension", "Python 버튼 8개"],
    ["*.json → .rfa", "패밀리 생성 · Update Family"]]},
];
const AG = 46, ARCH_T = 218;
const ProcessSeg = () => {
  const f = useCurrentFrame();
  const head = interpolate(f, [0, 18], [0, 1], {extrapolateRight: "clamp", easing: ease});
  const loop = interpolate(f, [180, 205], [0, 1], {extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease});
  const strip = interpolate(f, [205, 225], [0, 1], {extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease});
  const x0 = 110, cw = 316, gap = 24;
  return (
    <AbsoluteFill style={{background: BG, fontFamily: FONT, color: INK}}>
      <div style={{position: "absolute", top: 64, left: x0, opacity: head}}>
        <div style={{fontSize: 22, letterSpacing: ".3em", color: ACCENT}}>HOW IT WAS MADE</div>
        <div style={{fontSize: 52, fontWeight: 700, marginTop: 6}}>AI 에이전트와의 작업 과정</div>
      </div>
      {/* the line through the five steps */}
      <div style={{position: "absolute", top: 268, left: x0 + 20, height: 3, background: "rgba(245,241,234,.2)", width: (cw + gap) * 4 + 10}} />
      <div style={{position: "absolute", top: 268, left: x0 + 20, height: 3, background: ACCENT, width: ((cw + gap) * 4 + 10) * interpolate(f, [16, 160], [0, 1], {extrapolateLeft: "clamp", extrapolateRight: "clamp"})}} />
      {STEPS.map((s, i) => {
        const o = interpolate(f, [16 + i * 30, 34 + i * 30], [0, 1], {extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease});
        return (
          <div key={s.n} style={{position: "absolute", top: 250, left: x0 + i * (cw + gap), width: cw, opacity: o, transform: `translateY(${(1 - o) * 20}px)`}}>
            <div style={{width: 40, height: 40, borderRadius: 20, background: BG, border: `3px solid ${ACCENT}`, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 16, fontWeight: 700, color: ACCENT}}>{s.n}</div>
            <div style={{fontSize: 34, fontWeight: 700, marginTop: 22}}>{s.t}</div>
            <div style={{fontSize: 22, color: INK, opacity: .9, marginTop: 10, lineHeight: 1.45}}>{s.d}</div>
            <div style={{fontSize: 20, color: MUTE, marginTop: 10, lineHeight: 1.45}}>{s.x}</div>
          </div>
        );
      })}
      {/* the loop */}
      <div style={{position: "absolute", top: 560, left: x0, right: x0, display: "flex", alignItems: "center", gap: 18, opacity: loop, fontSize: 26}}>
        {["질문", "만들기", "검사", "직접 확인", "수정"].map((w, i, a) => (
          <React.Fragment key={w}>
            <span style={{padding: "10px 22px", borderRadius: 30, border: "1px solid rgba(245,241,234,.25)", background: "rgba(245,241,234,.05)"}}>{w}</span>
            <span style={{color: ACCENT}}>{i < a.length - 1 ? "→" : "↺"}</span>
          </React.Fragment>
        ))}
        <span style={{color: MUTE, fontSize: 22, marginLeft: 12}}>수정할 때마다 반복</span>
      </div>
      {/* how the web page is built */}
      <div style={{position: "absolute", top: 650, left: x0, fontSize: 22, letterSpacing: ".2em", color: ACCENT, opacity: strip}}>웹 페이지 구조</div>
      {ARCH.map((b, i) => {
        const o = interpolate(f, [ARCH_T + i * 14, ARCH_T + 18 + i * 14], [0, 1], {extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease});
        const left = x0 + ARCH.slice(0, i).reduce((a, c) => a + c.w + AG, 0);
        return (
          <React.Fragment key={b.t}>
            <div style={{position: "absolute", top: 694, left, width: b.w, height: 300, boxSizing: "border-box", padding: "18px 20px", borderRadius: 14,
              border: `1px solid ${b.hl ? "rgba(233,184,114,.55)" : "rgba(245,241,234,.18)"}`, background: b.hl ? "rgba(233,184,114,.07)" : "rgba(245,241,234,.04)",
              opacity: o, transform: `translateY(${(1 - o) * 16}px)`}}>
              <div style={{fontSize: 25, fontWeight: 700}}>{b.t}</div>
              <div style={{fontSize: 17, color: MUTE, marginBottom: 10}}>{b.s}</div>
              {b.items.map(([file, what]) => (
                <div key={file} style={{marginTop: 9, lineHeight: 1.3}}>
                  <div style={{fontFamily: "Consolas, monospace", fontSize: 18, color: b.hl ? ACCENT : INK}}>{file}</div>
                  <div style={{fontSize: 16, color: MUTE}}>{what}</div>
                </div>
              ))}
            </div>
            {i < ARCH.length - 1 && (
              <div style={{position: "absolute", top: 830, left: left + b.w + 4, width: AG - 8, textAlign: "center", color: ACCENT, fontSize: 30, opacity: o}}>→</div>
            )}
          </React.Fragment>
        );
      })}
      <Shade len={SEG.process} inn={10} out={10} />
    </AbsoluteFill>
  );
};

/* ---------- 9. end ---------- */
const OutroSeg = () => {
  const f = useCurrentFrame();
  const t = interpolate(f, [6, 34], [0, 1], {extrapolateRight: "clamp", easing: ease});
  return (
    <AbsoluteFill style={{background: BG, justifyContent: "center", alignItems: "center", fontFamily: FONT, color: INK}}>
      <Img src={staticFile("walk/path_1300.jpg")} style={{position: "absolute", width: 1920, height: 1080, opacity: .28, filter: "blur(2px)"}} />
      <div style={{fontSize: 112, fontWeight: 700, letterSpacing: ".18em", opacity: t}}>FOLD ATLAS</div>
      <div style={{fontSize: 34, marginTop: 14, opacity: t}}>접이 패턴 → 건축 요소</div>
      <Credit o={t} bottom={120} />
      <div style={{position: "absolute", bottom: 46, fontSize: 17, color: MUTE, opacity: t, textAlign: "center", lineHeight: 1.6}}>
        웹 쇼룸 · three.js 시뮬레이터 · Blender 렌더 · Revit(pyRevit) 패밀리 — AI 에이전트(Claude)와 함께 작업
        {MUSIC.credit && <><br />{MUSIC.credit}</>}
      </div>
      <Shade len={SEG.outro} inn={10} out={24} />
    </AbsoluteFill>
  );
};

const COMP: Record<(typeof ORDER)[number], React.FC> = {
  intro: IntroSeg, walk: WalkSeg, pendant: PendantSeg, partition: PartitionSeg, revit: RevitSeg,
  shelf: ShelfSeg, montage: MontageSeg, process: ProcessSeg, outro: OutroSeg,
};

export const Intro: React.FC = () => (
  <AbsoluteFill style={{background: "#000"}}>
    {ORDER.map(k => { const C = COMP[k]; return <Sequence key={k} from={START[k]} durationInFrames={SEG[k]}><C /></Sequence>; })}
    <MUSIC.Track total={TOTAL} />
  </AbsoluteFill>
);
