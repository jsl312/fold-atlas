/* Fold Atlas showroom: lift an element out of a scene into its simulator (left) with its atlas page (right).
   Each element is a KIND: its own geometry (the same numbers as the Blender builders), state, parameters and atlas spec.
   Placements and cameras = 05_models/blender/showroom.py with FA_DUMP (06_visuals/web/data/*.json): stools as centre + turn,
   other units as M, the 4 x 4 map from the unit's local frame to the world (row major, Blender z up).
   Uses from index.html: fit(), IMG_W, IMG_H, BW, BH, viewerOpen. Uses atlas_parts.js (the atlas page's own code). */
(function(){
"use strict";
const DIR = "sim/";
const AP = window.ATLAS_PARTS || null;
const q = s => document.querySelector(s);
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const lerp = (a, b, t) => a + (b - a) * t;
const ease = u => u < .5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2;
const esc = t => String(t).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const escB = t => esc(t).replace(/&lt;(\/?)b&gt;/g, "<$1b>");      // spec text may use <b> only
const fmt = (v, d) => Number(v).toFixed(d);
const RAD = Math.PI / 180;

/* ---------- small vector and matrix helpers (Blender frame: z up, metres) ---------- */
const vsub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const vadd = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const vmul = (a, k) => [a[0] * k, a[1] * k, a[2] * k];
const vcross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const vlen = a => Math.hypot(a[0], a[1], a[2]);
const vunit = a => vmul(a, 1 / (vlen(a) || 1));
const mApply = (M, p) => [M[0] * p[0] + M[1] * p[1] + M[2] * p[2] + M[3], M[4] * p[0] + M[5] * p[1] + M[6] * p[2] + M[7], M[8] * p[0] + M[9] * p[1] + M[10] * p[2] + M[11]];
const mLocal = (M, p) => { const d = [p[0] - M[3], p[1] - M[7], p[2] - M[11]];      // inverse of a rigid M
  return [M[0] * d[0] + M[4] * d[1] + M[8] * d[2], M[1] * d[0] + M[5] * d[1] + M[9] * d[2], M[2] * d[0] + M[6] * d[1] + M[10] * d[2]]; };
const mTurn = (c, turn) => { const cs = Math.cos(turn), sn = Math.sin(turn); return [cs, -sn, 0, c[0], sn, cs, 0, c[1], 0, 0, 1, c[2], 0, 0, 0, 1]; };

/* ---------- three.js mesh helpers ---------- */
function Acc(){ const p = []; return {p, tri(a, b, c){ p.push(...a, ...b, ...c); }, quad(a, b, c, d){ p.push(...a, ...b, ...c, ...a, ...c, ...d); }}; }
function toGeo(acc){ const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(acc.p, 3)); g.computeVertexNormals(); return g; }
function ring(acc, pts, zc, h, w, sOut){        // = stool.py flat_ring / pendant.py hex_band: a flat bar bent to the ring polygon
  const n = pts.length, sIn = sOut - w / Math.hypot(pts[0][0], pts[0][1]);
  const P = (s, dz, i) => [pts[i % n][0] * s, pts[i % n][1] * s, zc + dz];
  for (let i = 0; i < n; i++){
    acc.quad(P(sOut, -h / 2, i), P(sOut, -h / 2, i + 1), P(sIn, -h / 2, i + 1), P(sIn, -h / 2, i));
    acc.quad(P(sOut, h / 2, i), P(sIn, h / 2, i), P(sIn, h / 2, i + 1), P(sOut, h / 2, i + 1));
    acc.quad(P(sOut, -h / 2, i), P(sOut, h / 2, i), P(sOut, h / 2, i + 1), P(sOut, -h / 2, i + 1));
    acc.quad(P(sIn, -h / 2, i), P(sIn, -h / 2, i + 1), P(sIn, h / 2, i + 1), P(sIn, h / 2, i));
  }
}
function prism(acc, poly, z0, z1, c){           // a vertical prism over a polygon around the point c (default the origin)
  const n = poly.length, cx = c ? c[0] : 0, cy = c ? c[1] : 0;
  for (let i = 0; i < n; i++){
    const a = poly[i], b = poly[(i + 1) % n];
    acc.tri([cx, cy, z1], [a[0], a[1], z1], [b[0], b[1], z1]); acc.tri([cx, cy, z0], [b[0], b[1], z0], [a[0], a[1], z0]);
    acc.quad([a[0], a[1], z0], [b[0], b[1], z0], [b[0], b[1], z1], [a[0], a[1], z1]);
  }
}
const circle = (r, m, c) => Array.from({length:m}, (_, i) => [(c ? c[0] : 0) + r * Math.cos(2 * Math.PI * i / m), (c ? c[1] : 0) + r * Math.sin(2 * Math.PI * i / m)]);
function tube(acc, r, z0, z1){ const c = circle(r, 32); for (let i = 0; i < 32; i++){ const a = c[i], b = c[(i + 1) % 32];
  acc.quad([a[0], a[1], z0], [b[0], b[1], z0], [b[0], b[1], z1], [a[0], a[1], z1]); } }
function rod(acc, p, qq, r, sides){             // a round bar from p to qq
  const ax = vunit(vsub(qq, p)), u = vunit(Math.abs(ax[2]) < 0.9 ? vcross(ax, [0, 0, 1]) : vcross(ax, [1, 0, 0])), v = vcross(ax, u), k = sides || 8;
  const R = (o, i) => vadd(o, vadd(vmul(u, r * Math.cos(2 * Math.PI * i / k)), vmul(v, r * Math.sin(2 * Math.PI * i / k))));
  for (let i = 0; i < k; i++) acc.quad(R(p, i), R(p, i + 1), R(qq, i + 1), R(qq, i));
}
function slab(acc, tri, t, shrink){             // = the Blender builders' panel prism: a triangle shrunk to a hairline gap, t thick
  const c = vmul(vadd(vadd(tri[0], tri[1]), tri[2]), 1 / 3), n = vunit(vcross(vsub(tri[1], tri[0]), vsub(tri[2], tri[0])));
  const Q = tri.map(p => vadd(c, vmul(vsub(p, c), shrink))), A = Q.map(p => vadd(p, vmul(n, t / 2))), B = Q.map(p => vsub(p, vmul(n, t / 2)));
  acc.tri(A[0], A[1], A[2]); acc.tri(B[2], B[1], B[0]);
  for (let i = 0; i < 3; i++){ const j = (i + 1) % 3; acc.quad(A[i], B[i], B[j], A[j]); }
}
function bar(acc, pts, w, h, z0){               // = showroom.py yoshimura_partition bar: a flat steel bar along a polyline
  for (let i = 0; i + 1 < pts.length; i++){
    const a = pts[i], b = pts[i + 1], d = vunit([b[0] - a[0], b[1] - a[1], 0]), s = [-d[1] * w / 2, d[0] * w / 2];
    const lo = [[a[0] - s[0], a[1] - s[1]], [b[0] - s[0], b[1] - s[1]], [b[0] + s[0], b[1] + s[1]], [a[0] + s[0], a[1] + s[1]]];
    const P = (k, z) => [lo[k][0], lo[k][1], z];
    acc.quad(P(3, z0), P(2, z0), P(1, z0), P(0, z0)); acc.quad(P(0, z0 + h), P(1, z0 + h), P(2, z0 + h), P(3, z0 + h));
    for (let k = 0; k < 4; k++){ const k2 = (k + 1) % 4; acc.quad(P(k, z0), P(k2, z0), P(k2, z0 + h), P(k, z0 + h)); }
  }
}

let MAT = null;
const lin = hex => new THREE.Color(hex).convertSRGBToLinear();     // r128 takes material colours as linear
const std = (color, rough, metal, extra) => new THREE.MeshStandardMaterial(Object.assign({color:lin(color), roughness:rough, metalness:metal || 0, side:THREE.DoubleSide, flatShading:true}, extra || {}));
function mats(){
  if (MAT) return MAT;
  MAT = {skin:std(0xEDE5D6, 0.42, 0, {transparent:true, opacity:1}), pp:std(0xF1ECE2, 0.35, 0, {transparent:true, opacity:.92, emissive:lin(0x5a4a33)}),
         ply:std(0xD2B48A, 0.55), felt:std(0x3a3a3b, 0.95), steel:std(0x2c2d2f, 0.5, 0.2), core:std(0xBFC2C6, 0.3, 0.55),
         alu:std(0xC9CCD0, 0.35, 0.7), wire:std(0x9EA2A7, 0.25, 0.8), housing:std(0x1b1b1c, 0.45),
         led:new THREE.MeshBasicMaterial({color:lin(0xFFE2B8)}),
         score:new THREE.LineBasicMaterial({color:lin(0xA49C8F), transparent:true, opacity:.9}),
         mv:new THREE.LineBasicMaterial({vertexColors:true}),
         mvx:new THREE.LineBasicMaterial({vertexColors:true, depthTest:false, transparent:true, opacity:.95}),
         felts:{}};
  return MAT;
}
function feltMat(hex){                          // one felt material per scene colour (showroom.py FELT and the program felts)
  const M = mats(), key = hex || "#A46A48";
  return M.felts[key] || (M.felts[key] = std(key, 0.95, 0, {transparent:true, opacity:1}));
}
const COL = {M:[1, .46, .4], V:[.45, .66, 1], B:[.75, .72, .66]};
function lineSeg(g, pairs, colored, xray){      // pairs: [a, b, type]
  const lp = [], lc = [];
  for (const [a, b, t] of pairs){ lp.push(...a, ...b); const c = COL[t] || COL.B; lc.push(...c, ...c); }
  const lg = new THREE.BufferGeometry(); lg.setAttribute("position", new THREE.Float32BufferAttribute(lp, 3));
  if (colored) lg.setAttribute("color", new THREE.Float32BufferAttribute(lc, 3));
  const M = mats(), ls = new THREE.LineSegments(lg, colored ? (xray ? M.mvx : M.mv) : M.score); ls.renderOrder = 3; g.add(ls);
}
function addMesh(g, acc, m, cast){ const o = new THREE.Mesh(toGeo(acc), m); o.castShadow = cast !== false; o.receiveShadow = true; g.add(o); return o; }

/* ---------- Kresling: the stool table, the low table (2.5x) and the pendant ---------- */
const PART = {BASE_T:0.015, TOP_T:0.025, FELT_T:0.003, DISC_T:0.012, RING_W:0.030, RING_T:0.012, TOP_K:1.1, BASE_K:1.25,
              CORE:[[0.038, 0.003], [0.031, 0.0025], [0.025, 0.003]], SEG:0.41};
const PEND = {RING_H:0.015, RING_T:0.003, WIRE:0.35};
const USES = L(["스툴", "사이드 테이블", "전시 좌대", "하이 테이블"], ["Stool", "Side table", "Display plinth", "High table"]);
const kdefs = (rMin, rMax, hMin, hMax, lMax) => [
  {key:"n", label:L("다각형 변 수", "Polygon sides"), min:5, max:9, step:1, d:0},
  {key:"R", label:L("반지름", "Radius"), unit:" m", min:rMin, max:rMax, step:0.01, d:2},
  {key:"layers", label:L("층 수", "Layers"), min:1, max:lMax, step:1, d:0},
  {key:"phi1_deg", label:L("펼친 층의 비틀림", "Open-layer twist"), unit:"°", min:8, max:30, step:1, d:0},
  {key:"h0", label:L("접힌 층 높이", "Folded layer height"), unit:" m", min:hMin, max:hMax, step:0.001, d:3}];
function kdesign(p){       // = foldatlas_core.kresling_design
  const n = Math.round(p.n), R = p.R, phi1 = p.phi1_deg * RAD, h0 = p.h0;
  const phi0 = Math.PI - 2 * Math.PI / n - phi1;
  const b2 = h0 * h0 + 4 * R * R * Math.sin(phi0 / 2) ** 2;
  const h1 = Math.sqrt(Math.max(0, b2 - 4 * R * R * Math.sin(phi1 / 2) ** 2));
  return {n, R, layers:Math.round(p.layers), phi0, phi1, h0, h1};
}
/* closed: layers closed (continuous); order "top" closes the build's top layers first (stool), "bottom" its bottom ones
   (pendant, foldatlas_core build_kresling first="bottom"). V(k, i): ring k (0 = build bottom), corner i, build frame */
function kres(p, closed, order){
  const d = kdesign(p), n = d.n, R = d.R, L = d.layers, z = [0], th = [0];
  for (let l = 0; l < L; l++){
    const f = clamp(closed - (order === "bottom" ? l : L - 1 - l), 0, 1);
    z.push(z[l] + d.h1 + (d.h0 - d.h1) * f); th.push(th[l] + d.phi1 + (d.phi0 - d.phi1) * f);
  }
  const V = (k, i) => { const a = 2 * Math.PI * i / n + th[k]; return [R * Math.cos(a), R * Math.sin(a), z[k]]; };
  return {d, n, R, L, H:z[L], V};
}
/* stool frame: base disc centre at the origin; world z = BASE_T + H - build z, the build top closes first, so the stool's
   lower layers close first and its top ones open first. s = layers open */
function kstate(p, open){
  const K = kres(p, Math.round(p.layers) - open, "top"), H = K.H;
  const V = (k, i) => { const v = K.V(k, i); return [v[0], v[1], PART.BASE_T + H - v[2]]; };
  return Object.assign({}, K, {V, top:PART.BASE_T + H, total:PART.BASE_T + H + PART.TOP_T});
}
/* pendant frame: the top ring's centre at the origin, hanging down (pendant.py W: top - build z); s = layers closed */
function pstate(p, closed){
  const K = kres(p, closed, "bottom");
  const V = (k, i) => { const v = K.V(k, i); return [v[0], v[1], -v[2]]; };
  return Object.assign({}, K, {V});
}
function kresLines(S){
  const out = [], {n, L, V} = S;
  for (let l = 0; l < L; l++) for (let i = 0; i < n; i++){ out.push([V(l, i), V(l + 1, i)]); out.push([V(l, i), V(l + 1, i + 1)]); }
  for (let k = 0; k <= L; k++) for (let i = 0; i < n; i++) out.push([V(k, i), V(k, i + 1)]);
  return out;
}
const kresFar = (cam, a, b) => { const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2; return mx * cam[0] + my * cam[1] < -0.002 && Math.hypot(mx, my) > 0.01; };
function kresSkin(g, S, M, show){
  const {n, L, V} = S, skin = Acc();
  for (let l = 0; l < L; l++) for (let i = 0; i < n; i++){ skin.tri(V(l, i), V(l, i + 1), V(l + 1, i + 1)); skin.tri(V(l, i), V(l + 1, i + 1), V(l + 1, i)); }
  addMesh(g, skin, M).renderOrder = 2;
  // creases: score lines; with "주름" on, mountain (side, ring) red and valley (diagonal) blue as in the atlas
  const pairs = [];
  for (let l = 0; l < L; l++) for (let i = 0; i < n; i++){ pairs.push([V(l, i), V(l + 1, i), "M"], [V(l, i), V(l + 1, i + 1), "V"]); }
  if (show.mv) for (let k = 1; k < L; k++) for (let i = 0; i < n; i++) pairs.push([V(k, i), V(k, i + 1), "M"]);
  lineSeg(g, pairs, show.mv);
}
/* stool and table parts (stool.py unit, showroom.py kresling_table) */
function basePoly(S, kind){
  if (kind.base === "disc") return circle(S.R * PART.BASE_K, 64);
  const out = []; for (let i = 0; i < S.n; i++){ const v = S.V(S.L, i), r = Math.hypot(v[0], v[1]); out.push([v[0] / r * S.R * 0.95, v[1] / r * S.R * 0.95]); }
  return out;
}
function stoolLines(S, kind){
  const out = kresLines(S), {n, V, R} = S;
  const hex = i => { const v = V(0, i), r = Math.hypot(v[0], v[1]), s = R * PART.TOP_K / r; return [v[0] * s, v[1] * s]; };
  for (const z of [S.top, S.total]) for (let i = 0; i < n; i++){ const a = hex(i), b = hex(i + 1); out.push([[a[0], a[1], z], [b[0], b[1], z]]); }
  for (let i = 0; i < n; i++){ const a = hex(i); out.push([[a[0], a[1], S.top], [a[0], a[1], S.total]]); }
  const base = basePoly(S, kind), z = kind.base === "disc" ? PART.DISC_T : PART.BASE_T - 0.003;
  for (let i = 0; i < base.length; i++){ const a = base[i], b = base[(i + 1) % base.length]; out.push([[a[0], a[1], z], [b[0], b[1], z]]); }
  return out;
}
function buildStool(kind, p, open, show){
  const S = kstate(p, open), M = mats(), g = new THREE.Group(), {n, L, V, R} = S;
  kresSkin(g, S, M.skin, show);
  const rings = Acc();
  for (let k = 0; k <= L; k++){ const pts = []; for (let i = 0; i < n; i++){ const v = V(k, i); pts.push([v[0], v[1]]); } ring(rings, pts, V(k, 0)[2], PART.RING_T, kind.ringW, 1.012); }
  addMesh(g, rings, M.ply);
  const hex = []; for (let i = 0; i < n; i++){ const v = V(0, i), r = Math.hypot(v[0], v[1]); hex.push([v[0] / r * R * PART.TOP_K, v[1] / r * R * PART.TOP_K]); }
  const top = Acc(); prism(top, hex, S.top, S.top + PART.TOP_T - PART.FELT_T); addMesh(g, top, M.ply);
  const felt = Acc(); prism(felt, hex.map(h => [h[0] * .985, h[1] * .985]), S.top + PART.TOP_T - PART.FELT_T, S.total); addMesh(g, felt, M.felt);
  const base = Acc(); prism(base, basePoly(S, kind), 0, kind.base === "disc" ? PART.DISC_T : PART.BASE_T - 0.003); addMesh(g, base, M.steel);
  const core = Acc(), lo = kind.base === "disc" ? PART.DISC_T : PART.BASE_T, hi = S.top, span = hi - lo, mid = (lo + hi) / 2, [[d0], [d1], [d2]] = PART.CORE;
  if (kind.core === "rod") tube(core, 0.03, lo, hi);
  else {
    tube(core, d0 / 2, lo, lo + Math.min(PART.SEG, span));
    tube(core, d1 / 2, Math.max(lo, mid - PART.SEG / 2), Math.min(hi, mid + PART.SEG / 2));
    tube(core, d2 / 2, Math.max(lo, hi - PART.SEG), hi);
  }
  addMesh(g, core, M.core);
  return {group:g, S, skins:[M.skin]};
}
/* pendant parts (pendant.py lamp): PP skin, aluminium bands at every ring, top plate with the LED housing, three wires */
function buildPendant(kind, p, closed, show){
  const S = pstate(p, closed), M = mats(), g = new THREE.Group(), {n, L, V} = S;
  kresSkin(g, S, M.pp, show);
  const rings = Acc();
  for (let k = 0; k <= L; k++){ const pts = []; for (let i = 0; i < n; i++){ const v = V(k, i); pts.push([v[0], v[1]]); } ring(rings, pts, V(k, 0)[2], PEND.RING_H, PEND.RING_T, 0.997); }
  addMesh(g, rings, M.alu);
  const plate = []; for (let i = 0; i < n; i++){ const v = V(0, i); plate.push([v[0] * .985, v[1] * .985]); }
  const top = Acc(); prism(top, plate, PEND.RING_H / 2, PEND.RING_H / 2 + 0.003); addMesh(g, top, M.alu);
  const hs = Acc(); prism(hs, circle(0.075, 40), PEND.RING_H / 2 - 0.045, PEND.RING_H / 2); addMesh(g, hs, M.housing);
  const led = Acc(); prism(led, circle(0.068, 40), PEND.RING_H / 2 - 0.047, PEND.RING_H / 2 - 0.045); addMesh(g, led, M.led, false);
  const w = Acc();
  for (let i = 0; i < n; i += 2){ const v = V(0, i), a = [v[0] * .96, v[1] * .96, PEND.RING_H / 2]; rod(w, a, [a[0], a[1], PEND.WIRE], 0.0011, 8);
    rod(w, [a[0], a[1], 0.09], [a[0], a[1], 0.118], 0.004, 12); }
  addMesh(g, w, M.wire);
  return {group:g, S, skins:[M.pp]};
}

/* ---------- Yoshimura: the canopy and the standing partition (atlas build = foldatlas_core build_partition) ---------- */
const ydefs = (nMin, nMax, mMin, mMax, aMin, aMax) => [
  {key:"n", label:L("스팬 방향 모듈", "Modules across span"), min:nMin, max:nMax, step:1, d:0},
  {key:"m", label:L("길이 방향 단", "Rows along length"), min:mMin, max:mMax, step:1, d:0},
  {key:"a", label:L("모듈 폭", "Module width"), unit:" m", min:aMin, max:aMax, step:0.01, d:2},
  {key:"alpha_deg", label:L("패널 밑각", "Panel base angle"), unit:"°", min:20, max:55, step:1, d:0}];
const ybuild = (p, arch) => AP.build(Object.assign({}, p, {n:Math.round(p.n), m:Math.round(p.m), alpha:p.alpha_deg}), arch);
/* the sheet as panels and crease lines in a local frame; L(map point) places a vault point */
function ysheet(G, L){
  const tris = G.faces.map(f => f.map(v => L(G.map(v))));
  const lines = G.lines.map(l => [L(G.map(l.p)), L(G.map(l.q)), l.t]);
  return {tris, lines};
}
/* canopy frame: the two hung edges on z = 0, the sheet centred on the origin, bulging down (core canopy_world less EDGE) */
const canopyL = G => m => [m[0], m[2] - G.length / 2, -m[1]];
/* partition frame: crown on y = 0, convex toward +y, standing on z = 0 (showroom.py yoshimura_partition with cx = y_back = 0) */
const partL = G => m => [m[0], m[1] - G.rise, m[2]];
const canopyRows = m => { const even = x => 2 * Math.round(x / 2), e0 = clamp(even(m / 6), 0, m); return [...new Set([e0, even(m / 2), m - e0])].sort((a, b) => a - b); };
function buildCanopy(kind, p, arch, show, inst){
  const G = ybuild(p, arch), Sh = ysheet(G, canopyL(G)), M = mats(), g = new THREE.Group(), fm = feltMat(inst && inst.felt);
  const felt = Acc(); for (const t of Sh.tris) slab(felt, t, 0.009, 0.992); addMesh(g, felt, fm).renderOrder = 2;
  if (show.mv) lineSeg(g, Sh.lines, true, true);
  const w = Acc(), d = G.length / Math.round(p.m);
  for (const j of canopyRows(Math.round(p.m))) for (const sx of [-1, 1]){
    const a = [sx * G.span / 2, j * d - G.length / 2, 0.0045];
    rod(w, a, [a[0], a[1], PEND.WIRE], 0.0011, 8); rod(w, [a[0], a[1], 0.12], [a[0], a[1], 0.152], 0.0045, 12);
  }
  addMesh(g, w, M.wire);
  return {group:g, G, skins:[fm]};
}
function buildPartition(kind, p, arch, show, inst){
  const G = ybuild(p, arch), L = partL(G), Sh = ysheet(G, L), M = mats(), g = new THREE.Group(), fm = feltMat(inst && inst.felt);
  const felt = Acc(); for (const t of Sh.tris) slab(felt, t, 0.012, 0.994); addMesh(g, felt, fm).renderOrder = 2;
  if (show.mv) lineSeg(g, Sh.lines, true, true);
  const n = Math.round(p.n), m = Math.round(p.m), b = G.b, st = Acc();
  // the sheet's own edge vertices (atlas build): modules on even rows, half modules (plus both ends) on odd rows
  const edge = j => (j % 2 === 0 ? Array.from({length:n + 1}, (_, k) => k * p.a) : [0, ...Array.from({length:n}, (_, k) => (k + 0.5) * p.a), n * p.a])
    .map(x => L(G.map([x, j * b])));
  bar(st, edge(0), 0.06, 0.03, 0); bar(st, edge(m), 0.024, 0.016, G.length - 0.016 * 0.4);
  addMesh(g, st, M.steel);
  return {group:g, G, skins:[fm]};
}

/* ---------- Kirigami: the fold shelf (honeycomb, showroom.py kshelf = shelf.py) and the louver panel (showroom.py panel) ---------- */
const SH = {T:0.006, PLY:0.018};
const KI = {PITCH:1.26, FIN_T:0.04, SHEET_T:0.0015};
const kiriDefs = [
  {key:"n", label:L("가로 날개 수", "Facets across"), min:2, max:12, step:2, d:0},
  {key:"m", label:L("띠 수", "Strips"), min:6, max:60, step:1, d:0},
  {key:"w", label:L("띠 폭", "Strip width"), unit:" m", min:0.02, max:0.15, step:0.005, d:3},
  {key:"l", label:L("날개 길이", "Facet length"), unit:" m", min:0.05, max:0.5, step:0.01, d:2},
  {key:"theta_max_deg", label:L("최대 기울기", "Max slat angle"), unit:"°", min:10, max:70, step:1, d:0}];
const hcDefs = [
  {key:"F", label:L("띠 하나의 판 수 (홀수)", "Flats per ribbon (odd)"), min:3, max:15, step:2, d:0},
  {key:"N", label:L("띠 수", "Ribbons"), min:2, max:12, step:1, d:0},
  {key:"a", label:L("칸 폭", "Cell width"), unit:" m", min:0.1, max:0.4, step:0.01, d:2},
  {key:"b", label:L("벽 높이", "Wall height"), unit:" m", min:0.08, max:0.3, step:0.01, d:2},
  {key:"d", label:L("깊이", "Depth"), unit:" m", min:0.2, max:0.5, step:0.01, d:2},
  {key:"phi_max_deg", label:L("다 폈을 때 벽 각도", "Wall angle when open"), unit:"°", min:30, max:90, step:1, d:0}];
const CRT = {M:"M", V:"V", MB:"M", VB:"V"};
/* shelf frame (shelf.py / kshelf): x across centred, y depth centred (cells open to -y), z up from the bottom of the base board */
function hcState(p, fold){
  const G = AP.buildHoneycomb(Object.assign({}, p, {F:Math.round(p.F), N:Math.round(p.N)}), fold), boards = p.boards !== 0;
  const z0 = boards ? SH.PLY : 0, top = z0 + G.height, total = top + (boards && p.top !== 0 ? SH.PLY : 0);
  let cells = 0; const F = Math.round(p.F), N = Math.round(p.N);
  for (let i = 0; i < N - 1; i++) for (let k = 0; k < F; k++) if ((k % 2 === 0) === (i % 2 === 0)) cells++;
  let trays = 0; for (let k = 0; k < F; k++) if ((k % 2 === 1) === ((N - 1) % 2 === 1)) trays++;
  return {G, z0, top, total, boards, cells, trays, L:v => [v[0], v[1], v[2] + z0]};
}
function shelfLines(S){ return S.G.creases.map(c => [S.L(c.p), S.L(c.q), CRT[c.t] || "B"]); }
function buildShelf(kind, p, fold, show){
  const S = hcState(p, fold), M = mats(), g = new THREE.Group();
  const sk = Acc(); for (const t of S.G.panels) slab(sk, t.map(S.L), SH.T, 0.996); addMesh(g, sk, M.pp).renderOrder = 2;
  if (show.mv) lineSeg(g, shelfLines(S), true, true);
  if (S.boards){
    const w = S.G.width / 2, d = p.d / 2, ply = Acc();
    const box = (z0, z1) => prism(ply, [[-w, -d], [w, -d], [w, d], [-w, d]], z0, z1);
    box(0, SH.PLY); if (p.top !== 0) box(S.top, S.top + SH.PLY);
    addMesh(g, ply, M.ply);
  }
  return {group:g, S, skins:[M.pp]};
}
const shelfUse = f => f < 12 ? L("납작하게 접어 보관", "Stored flat") : f < 45 ? L("낮은 벤치 · 30°", "Low bench · 30°") : f < 80 ? L("육각 칸 · 60°", "Hex cells · 60°") : L("다 편 잠금 · 90°", "Locked open · 90°");
/* louver panel frame (foldatlas_core build_kirigami): x across centred, y outward, z up from the bottom bar */
function louverMat(){ const M = mats(); return M.louver || (M.louver = std(0xC8B28A, 0.32, 0.85, {transparent:true, opacity:1})); }
function buildLouver(kind, p, fold, show){
  const G = AP.buildKirigami(p, fold), M = mats(), g = new THREE.Group(), lm = louverMat();
  const sk = Acc(); for (const t of G.panels) slab(sk, t, KI.SHEET_T, 0.999); addMesh(g, sk, lm).renderOrder = 2;
  if (show.mv) lineSeg(g, G.creases.map(c => [c.p, c.q, c.t]), true, true);
  const H = G.height, hb = KI.PITCH / 2 - KI.FIN_T / 2, al = Acc(), wr = Acc();
  const box = (z0, z1) => prism(al, [[-hb, -0.012], [hb, -0.012], [hb, 0.012], [-hb, 0.012]], z0, z1);
  box(-0.04, 0); box(H, H + 0.04); addMesh(g, al, M.alu);
  const n = Math.round(p.n);
  for (let k = 0; k <= n; k++){ const x = -n * G.lx / 2 + k * G.lx; rod(wr, [x, 0, -0.02], [x, 0, H + 0.02], 0.0015, 8); }
  addMesh(g, wr, M.wire);
  return {group:g, G, skins:[lm]};
}
function kiriFile(kind, P, fold, pose, derived){
  const params = {}; for (const d of kind.defs) params[d.key] = P[d.key];
  return {schema:"fold-atlas/1", pattern:"kirigami", element:kind.id, pose, units:"m", params, state:{fold_percent:+fold.toFixed(1)}, derived};
}

/* ---------- kinds ---------- */
const CUT_K = {plates:L("위·아래 판 포함", "Include top and bottom plates")};
function kresFile(kind, P, closed, pose){
  const d = AP.kdesign(P), L = d.layers, heights = [];
  for (let k = 0; k <= L; k++) heights.push((L - k) * d.h1 + k * d.h0);
  const H = kres(P, closed, pose === "pendant" ? "bottom" : "top").H;
  return {schema:"fold-atlas/1", pattern:"kresling", element:kind.id, pose, units:"m",
    params:{n:P.n, R:P.R, layers:P.layers, phi1_deg:P.phi1_deg, h0:P.h0},
    state:{fold_percent:Math.round(closed / L * 100), closed_layers:Math.floor(closed + 1e-6)},
    derived:{height:+H.toFixed(4), heights:heights.map(h => +h.toFixed(4)), h_open:+d.h1.toFixed(4), phi_closed_deg:+(d.phi0 / RAD).toFixed(3),
      panel_sides:[+d.a.toFixed(4), +d.b.toFixed(4), +d.c.toFixed(4)], peak_strain:+AP.kpeak(d).toFixed(4), panels:2 * d.n * L}};
}
function yoshFile(kind, P, arch, pose){
  const G = ybuild(P, arch);
  return {schema:"fold-atlas/1", pattern:"yoshimura", element:kind.id, pose, units:"m",
    params:{n:Math.round(P.n), m:Math.round(P.m), a:P.a, alpha_deg:P.alpha_deg, arch_max_deg:180},
    state:{fold_percent:Math.round(arch / 180 * 100), arch_deg:+arch.toFixed(2)},
    derived:{sheet_w:+G.W.toFixed(4), sheet_l:+G.L.toFixed(4), span:+G.span.toFixed(4), rise:+G.rise.toFixed(4), length:+G.length.toFixed(4),
      clear_height:+G.clear.toFixed(4), panels:G.panels}};
}
function useName(o, NL){
  if (Math.abs(o - Math.round(o)) > 0.02) return L("넘어가는 중 · 판이 늘어난다", "Snapping through · panels stretch");
  const k = Math.round(o);
  return NL === 3 ? USES[k] : (k === 0 ? L("다 접힘", "Fully folded") : k === NL ? L("다 폄", "Fully open") : L(k + "층 폄", k + (k === 1 ? " layer" : " layers") + " open"));
}
const stoolKind = (id, name, P, extra) => Object.assign({
  id, name, spec:"kresling/column.json", pat:"kresling", P, ringW:0.030, base:"disc", core:"tubes", el:0.30, ground:true,
  defs:kdefs(0.15, 0.35, 0.08, 0.2, 5), basis:L("6각, 반지름 0.20 m, 3층", "hexagon, radius 0.20 m, 3 layers"),
  st(P){ const NL = Math.round(P.layers); return {label:L("펼친 층", "Open layers"), min:0, max:NL, step:0.01, snap:true,
    stops:Array.from({length:NL + 1}, (_, k) => ({v:k, big:fmt(kstate(P, k).total, 2), use:useName(k, NL)}))}; },
  read(P, s){ const S = kstate(P, s); return {big:fmt(S.total, 2), unit:"m", use:useName(s, S.L),
    facts:L(`지름 ${fmt(2 * S.R, 2)} m · ${S.n}각 · ${S.L}층 · 패널 ${2 * S.n * S.L}장`, `${fmt(2 * S.R, 2)} m across · ${S.n} sides · ${S.L} layers · ${2 * S.n * S.L} panels`)}; },
  tip(P, s){ return `${this.name} · ${fmt(kstate(P, s).total, 2)} m`; },
  build(P, s, show){ return buildStool(this, P, s, show); },
  lines(P, s){ return stoolLines(kstate(P, s), this); },
  far:kresFar,
  box(P){ const full = kstate(P, Math.round(P.layers)).total, half = P.R * Math.max(PART.TOP_K, this.base === "disc" ? PART.BASE_K : 1);
    return {lo:[-half, -half, 0], hi:[half, half, full]}; },
  cut(P){ return {pat:"kresling", p:P, plates:CUT_K.plates}; },
  file(P, s){ return kresFile(this, P, Math.round(P.layers) - s, "column"); },
  saved:L("Revit의 Kresling 패널, Stool Family 버튼에서 고른다.", "In Revit, pick it from the Stool Family button on the Kresling panel.")
}, extra || {});

const KIND = {
  stool:stoolKind("column", L("스툴 테이블", "Stool table"), {n:6, R:0.2, layers:3, phi1_deg:17, h0:0.1367}),
  table:stoolKind("table", L("낮은 테이블", "Low table"), {n:6, R:0.5, layers:1, phi1_deg:17, h0:0.34175}, {ringW:0.045, base:"hex", core:"rod",
    defs:kdefs(0.3, 0.7, 0.2, 0.5, 3), basis:L("6각, 반지름 0.20 m, 3층 (스툴 테이블)", "hexagon, radius 0.20 m, 3 layers (stool table)"),
    note:() => L("같은 Kresling 단위를 2.5배로 키운 낮은 테이블. 반지름 0.50 m, 한 층이 접혀 높이 0.38 m. 한 층을 펴면 0.88 m가 된다.", "A low table: the same Kresling unit scaled up 2.5 times. Radius 0.50 m, one layer folded to a height of 0.38 m; open the layer and it stands 0.88 m.")}),
  pendant:{
    id:"pendant", name:L("펜던트", "Pendant"), spec:"kresling/pendant.json", pat:"kresling", P:{n:6, R:0.3, layers:3, phi1_deg:20, h0:0.075}, el:0.02, ground:false,
    defs:kdefs(0.2, 0.45, 0.05, 0.12, 5), basis:L("6각, 지름 0.60 m, 3층, 위 링 3.0 m", "hexagon, diameter 0.60 m, 3 layers, top ring at 3.0 m"),
    st(P){ const NL = Math.round(P.layers); return {label:L("접은 층", "Folded layers"), min:0, max:NL, step:0.01, snap:true,
      stops:Array.from({length:NL + 1}, (_, k) => ({v:k, big:fmt(pstate(P, k).H, 2), use:L(k + "단계", "Stage " + k)}))}; },
    read(P, s, inst){ const S = pstate(P, s), top = inst ? inst.M[11] : 3.0, k = Math.round(s);
      return {big:fmt(S.H, 2), unit:L("m 길이", "m long"), use:Math.abs(s - k) > 0.02 ? L("넘어가는 중 · 판이 늘어난다", "Snapping through · panels stretch") : L(`${k}단계 · 아래 끝 ${fmt(top - S.H, 2)} m`, `Stage ${k} · bottom at ${fmt(top - S.H, 2)} m`),
        facts:L(`지름 ${fmt(2 * S.R, 2)} m · ${S.n}각 · ${S.L}층 · 패널 ${2 * S.n * S.L}장`, `${fmt(2 * S.R, 2)} m across · ${S.n} sides · ${S.L} layers · ${2 * S.n * S.L} panels`)}; },
    tip(P, s){ return L(`펜던트 · 길이 ${fmt(pstate(P, s).H, 2)} m`, `Pendant · ${fmt(pstate(P, s).H, 2)} m long`); },
    build(P, s, show){ return buildPendant(this, P, s, show); },
    lines(P, s){ return kresLines(pstate(P, s)); },
    far:kresFar,
    box(P){ const H = pstate(P, 0).H; return {lo:[-P.R, -P.R, -H], hi:[P.R, P.R, 0.05]}; },
    cut(P){ return {pat:"kresling", p:P, plates:CUT_K.plates}; },
    file(P, s){ return kresFile(this, P, s, "pendant"); },
    saved:L("Revit의 Kresling 패널, Pendant Family 버튼에서 고른다.", "In Revit, pick it from the Pendant Family button on the Kresling panel.")
  },
  canopy:{
    id:"canopy", name:L("천장 캐노피", "Ceiling canopy"), spec:"yoshimura/canopy.json", pat:"yoshimura", P:{n:8, m:12, a:0.6, alpha_deg:35}, el:-0.32, ground:false,
    defs:ydefs(4, 12, 4, 16, 0.2, 0.9), basis:L("8모듈 × 12단, 모듈 0.60 m, 아치 120°", "8 modules × 12 rows, module 0.60 m, arch 120°"),
    st(P, inst){ const top = inst ? inst.M[11] : 4.15;
      return {label:L("아치 각도", "Arch angle"), min:60, max:150, step:1, snap:false,
        stops:[90, 120].map(v => ({v, big:v + "°", use:L("가장 낮은 곳 ", "Lowest point ") + fmt(top - ybuild(P, v).rise, 2) + " m"}))}; },
    read(P, s, inst){ const G = ybuild(P, s), top = inst ? inst.M[11] : 4.15;
      return {big:fmt(s, 0), unit:L("° 아치", "° arch"), use:L("가장 낮은 곳 ", "Lowest point ") + fmt(top - G.rise, 2) + " m",
        facts:L(`가로 ${fmt(G.span, 2)} × 길이 ${fmt(G.length, 2)} m · 깊이 ${fmt(G.rise, 2)} m · 패널 ${G.panels}장`, `${fmt(G.span, 2)} wide × ${fmt(G.length, 2)} m long · ${fmt(G.rise, 2)} m deep · ${G.panels} panels`)}; },
    tip(P, s){ return L(`천장 캐노피 · 아치 ${fmt(s, 0)}°`, `Ceiling canopy · arch ${fmt(s, 0)}°`); },
    build(P, s, show, inst){ return buildCanopy(this, P, s, show, inst); },
    lines(P, s){ return ysheet(ybuild(P, s), canopyL(ybuild(P, s))).lines; },
    box(P){ const a = ybuild(P, 60), b = ybuild(P, 150), w = Math.max(a.span, b.span) / 2, l = Math.max(a.length, b.length) / 2;
      return {lo:[-w, -l, -Math.max(a.rise, b.rise)], hi:[w, l, 0.1]}; },
    cut(P){ return {pat:"yoshimura", p:Object.assign({}, P, {alpha:P.alpha_deg})}; },
    file(P, s){ return yoshFile(this, P, s, "canopy"); },
    note:inst => inst && Math.abs(inst.k - 1) > 1e-3 ? L(`이 장면의 캐노피는 같은 판을 ${fmt(inst.k, 2)}배로 줄여 건 것이다 (모듈 ${fmt(0.6 * inst.k, 2)} m, 아치 ${fmt(inst.s, 0)}°).`, `The canopy in this scene is the same sheet scaled to ${fmt(inst.k, 2)} (module ${fmt(0.6 * inst.k, 2)} m, arch ${fmt(inst.s, 0)}°).`) : "",
    saved:L("Revit의 Yoshimura 패널, Canopy Family 버튼에서 고른다.", "In Revit, pick it from the Canopy Family button on the Yoshimura panel.")
  },
  partition:{
    id:"partition", name:L("곡면 파티션", "Curved partition"), spec:"yoshimura/partition.json", pat:"yoshimura", P:{n:8, m:6, a:1.0, alpha_deg:35}, el:0.22, ground:true,
    defs:ydefs(2, 12, 2, 10, 0.5, 1.4), basis:L("8모듈 × 6단, 모듈 1.00 m, 아치 140°", "8 modules × 6 rows, module 1.00 m, arch 140°"),
    st(P){ return {label:L("아치 각도", "Arch angle"), min:30, max:180, step:1, snap:false,
      stops:[90, 120, 140, 180].map(v => ({v, big:v + "°", use:L("폭 ", "Width ") + fmt(ybuild(P, v).span, 2) + " m"}))}; },
    read(P, s){ const G = ybuild(P, s);
      return {big:fmt(G.span, 2), unit:L("m 폭", "m wide"), use:L(`아치 ${fmt(s, 0)}°`, `Arch ${fmt(s, 0)}°`),
        facts:L(`깊이 ${fmt(G.rise, 2)} m · 높이 ${fmt(G.length, 2)} m · ${Math.round(P.n)}모듈 × ${Math.round(P.m)}단 · 패널 ${G.panels}장`, `${fmt(G.rise, 2)} m deep · ${fmt(G.length, 2)} m high · ${Math.round(P.n)} modules × ${Math.round(P.m)} rows · ${G.panels} panels`)}; },
    tip(P, s){ return L(`곡면 파티션 · 폭 ${fmt(ybuild(P, s).span, 2)} m`, `Curved partition · ${fmt(ybuild(P, s).span, 2)} m wide`); },
    build(P, s, show, inst){ return buildPartition(this, P, s, show, inst); },
    lines(P, s){ const G = ybuild(P, s); return ysheet(G, partL(G)).lines; },
    box(P){ const a = ybuild(P, 30), b = ybuild(P, 180), w = Math.max(a.span, b.span) / 2;
      return {lo:[-w, -Math.max(a.rise, b.rise), 0], hi:[w, 0.05, Math.max(a.length, b.length)]}; },
    cut(P){ return {pat:"yoshimura", p:Object.assign({}, P, {alpha:P.alpha_deg})}; },
    file(P, s){ return yoshFile(this, P, s, "wall"); },
    note:inst => inst && (Math.round(inst.P.n) !== 8 || Math.round(inst.P.m) !== 6) ? L(`이 장면의 파티션은 ${Math.round(inst.P.n)}모듈 × ${Math.round(inst.P.m)}단, 아치 ${fmt(inst.s, 0)}°다. 아래 성능 값은 기본 설계(8모듈 × 6단) 기준이다.`, `The partition in this scene is ${Math.round(inst.P.n)} modules × ${Math.round(inst.P.m)} rows at an arch of ${fmt(inst.s, 0)}°. The performance figures below are for the base design (8 modules × 6 rows).`) : "",
    saved:L("Revit의 Yoshimura 패널, Partition Family 버튼에서 고른다.", "In Revit, pick it from the Partition Family button on the Yoshimura panel.")
  },
  shelf:{
    id:"shelf", name:L("펼치는 진열 선반", "Pop-up display shelf"), spec:"kirigami/shelf.json", pat:"kirigami", P:{F:7, N:6, a:0.25, b:0.15, d:0.30, phi_max_deg:90}, el:0.18, ground:true, floor:true,
    defs:hcDefs, basis:L("띠 6줄, 판 7장, 칸 0.25 m, 벽 0.15 m, 깊이 0.30 m", "6 ribbons, 7 flats, cell 0.25 m, wall 0.15 m, depth 0.30 m"),
    st(P){ const stored = 100 * Math.asin(Math.min(1, 2 * SH.T / P.b)) / RAD / P.phi_max_deg;
      return {label:L("펼침", "Open"), unit:" %", min:0, max:100, step:0.5, snap:false,
        stops:[stored, 100 / 3, 200 / 3, 100].map(v => ({v, big:fmt(hcState(P, v).total, 2), use:shelfUse(v)}))}; },
    read(P, s){ const S = hcState(P, s);
      return {big:fmt(S.total, 2), unit:L("m 높이", "m high"), use:L(`벽 ${fmt(S.G.phi / RAD, 0)}° · ${shelfUse(s)}`, `Walls ${fmt(S.G.phi / RAD, 0)}° · ${shelfUse(s)}`),
        facts:L(`폭 ${fmt(S.G.width, 2)} × 깊이 ${fmt(P.d, 2)} m · 칸 ${S.cells} + 위 ${S.trays} · 띠 ${Math.round(P.N)}줄`, `${fmt(S.G.width, 2)} wide × ${fmt(P.d, 2)} m deep · ${S.cells} cells + ${S.trays} on top · ${Math.round(P.N)} ribbons`)}; },
    tip(P, s){ return L(`진열 선반 · 벽 ${fmt(hcState(P, s).G.phi / RAD, 0)}°`, `Display shelf · walls ${fmt(hcState(P, s).G.phi / RAD, 0)}°`); },
    build(P, s, show){ return buildShelf(this, P, s, show); },
    lines(P, s){ return shelfLines(hcState(P, s)); },
    box(P){ const F = Math.round(P.F), N = Math.round(P.N), w = (F * P.a + (F + 1) * P.b) / 2;
      return {lo:[-w, -P.d / 2, 0], hi:[w, P.d / 2, 2 * SH.PLY + N * P.b]}; },
    cut(P){ return {pat:"honeycomb", p:P, holes:true}; },
    file(P, s){ const S = hcState(P, s), o = kiriFile(this, P, s, "shelf", {width:+S.G.width.toFixed(4), height:+S.total.toFixed(4), depth:P.d,
      closed_length:+S.G.flatW.toFixed(4), flat_width:+S.G.flatW.toFixed(4), flat_height:+S.G.flatH.toFixed(4), cells:S.cells});
      o.geometry = "honeycomb"; o.state.phi_deg = +(S.G.phi / RAD).toFixed(2);
      o.build = {system:"pp_sheet_honeycomb_boards_pinned", sheet_thickness:SH.T, board_thickness:SH.PLY}; return o; },
    note:inst => inst && inst.P && inst.P.boards === 0 ? L("이 장면의 선반은 위판과 밑판을 빼고 판만 둔 상태다 (들어 올리는 중이거나 보관 중).", "The shelf in this scene is the sheet alone, without its top and bottom boards (being lifted or in storage).") : "",
    saved:L("Revit의 Kirigami 패널, Shelf Family 버튼에서 고른다.", "In Revit, pick it from the Shelf Family button on the Kirigami panel.")
  },
  louver:{
    id:"louver", name:L("외벽 루버", "Facade louver"), spec:"kirigami/louver.json", pat:"kirigami", P:{n:6, m:42, w:0.05, l:0.2, theta_max_deg:45}, el:0.05, ground:false,
    defs:kiriDefs, basis:L("날개 6개 × 띠 42줄, 띠 0.05 m, 날개 0.20 m, 최대 45°", "6 facets × 42 strips, strip 0.05 m, facet 0.20 m, max 45°"),
    st(P){ return {label:L("접힘", "Fold"), unit:" %", min:0, max:100, step:0.5, snap:false,
      stops:[0, 20, 55, 85, 100].map(v => { const G = AP.buildKirigami(P, v); return {v, big:fmt(G.theta / RAD, 0) + "°", use:L("정면 열림 ", "Open to the front ") + fmt(G.openFront * 100, 0) + " %"}; })}; },
    read(P, s){ const G = AP.buildKirigami(P, s);
      return {big:fmt(G.theta / RAD, 0), unit:L("° 날개", "° slats"), use:L(`접힘 ${fmt(s, 0)} % · 정면 열림 ${fmt(G.openFront * 100, 0)} %`, `Fold ${fmt(s, 0)} % · open to the front ${fmt(G.openFront * 100, 0)} %`),
        facts:L(`판 높이 ${fmt(G.height, 2)} m · 폭 ${fmt(G.width, 2)} m · 날개 ${Math.round(P.n)} × ${Math.round(P.m)}줄`, `Sheet ${fmt(G.height, 2)} m high · ${fmt(G.width, 2)} m wide · ${Math.round(P.n)} facets × ${Math.round(P.m)} strips`)}; },
    tip(P, s){ return L(`외벽 루버 · 접힘 ${fmt(s, 0)} %`, `Facade louver · fold ${fmt(s, 0)} %`); },
    build(P, s, show){ return buildLouver(this, P, s, show); },
    lines(P, s){ return AP.buildKirigami(P, s).creases.map(c => [c.p, c.q, c.t]); },
    box(P){ const G = AP.buildKirigami(P, 100), w = KI.PITCH / 2; return {lo:[-w, -0.06, -0.05], hi:[w, 0.06, G.height + 0.05]}; },
    cut(P){ return {pat:"kirigami", p:P, holes:true}; },
    file(P, s){ const G = AP.buildKirigami(P, s), o = kiriFile(this, P, s, "facade", {height:+G.height.toFixed(4), width:+G.width.toFixed(4),
      flat_height:+G.flatH.toFixed(4), flat_width:+G.flatW.toFixed(4), pitch:+G.pitch.toFixed(4), strain:+G.strain.toFixed(4),
      open_front:+G.openFront.toFixed(4), facets:Math.round(P.n) * Math.round(P.m)});
      o.state.theta_deg = +(G.theta / RAD).toFixed(2);
      o.build = {system:"pc_sheet_fins_top_bar_rises", sheet_thickness:KI.SHEET_T, facade:{pattern:0, sun_profile_deg:60.0, wave_phase_deg:0.0,
        columns:7, storeys:2, pitch:KI.PITCH, storey_height:3.3, door_column:4, base_height:0.10}}; return o; },
    note:() => L("외벽의 판 한 장이다. 이 장면의 판은 모두 같은 접힘으로 함께 움직인다.", "One sheet of the facade. In this scene every sheet moves together at the same fold."),
    saved:L("Revit의 Kirigami 패널, Facade Family 버튼에서 고른다 (외벽 전체가 한 패밀리).", "In Revit, pick it from the Facade Family button on the Kirigami panel (the whole facade is one family).")
  }
};
let K = KIND.stool;          // the kind in the simulator now

/* ---------- scene data: the camera and the placed units of each front shot ---------- */
const DATA = {};
// simdata.js carries the same JSON for a page opened from disk (file://), where fetch is blocked
function load(url){
  const pre = window.SIM_DATA && window.SIM_DATA[url];
  return DATA[url] || (DATA[url] = pre ? Promise.resolve(pre) : fetch(url).then(r => r.json()).catch(() => null));
}
function camInfo(c){
  const m = c.matrix;
  return {loc:[m[0][3], m[1][3], m[2][3]], r:[m[0][0], m[1][0], m[2][0]], u:[m[0][1], m[1][1], m[2][1]], b:[m[0][2], m[1][2], m[2][2]],
          k:c.lens / c.sensor, sx:c.shift[0], sy:c.shift[1], A:c.res[1] / c.res[0], m};
}
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
function projPt(ci, p){              // Blender world point -> CSS pixel of the shared box (cover fit, as the scene image)
  const d = [p[0] - ci.loc[0], p[1] - ci.loc[1], p[2] - ci.loc[2]];
  const xc = dot(d, ci.r), yc = dot(d, ci.u), zc = -dot(d, ci.b);
  if (zc < 0.05) return null;
  const u = 0.5 + (ci.k * xc / zc - ci.sx), v = 0.5 - (ci.k * yc / zc - ci.sy) / ci.A, f = fit();
  return [f.x0 + u * IMG_W * f.s, f.y0 + v * IMG_H * f.s, zc];
}
function hull(p){
  p = p.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const cr = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]), lo = [], up = [];
  for (const x of p){ while (lo.length > 1 && cr(lo[lo.length - 2], lo[lo.length - 1], x) <= 0) lo.pop(); lo.push(x); }
  for (const x of p.reverse()){ while (up.length > 1 && cr(up[up.length - 2], up[up.length - 1], x) <= 0) up.pop(); up.push(x); }
  return lo.slice(0, -1).concat(up.slice(0, -1));
}
function inside(pt, poly){
  let c = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++){
    const [xi, yi] = poly[i], [xj, yj] = poly[j];
    if ((yi > pt[1]) !== (yj > pt[1]) && pt[0] < (xj - xi) * (pt[1] - yi) / (yj - yi) + xi) c = !c;
  }
  return c;
}

let SCENE = null, sceneToken = 0;
function unit(kind, M, P, s, extra){
  return Object.assign({kind, M, P, s, k:1, lines:kind.lines(P, s)}, extra || {});
}
function setScene(room, sc){
  const tok = ++sceneToken;
  SCENE = null; hotInst = null;
  if (!sc || !sc.dump) return;
  load(sc.dump).then(d => {
    if (!d || tok !== sceneToken) return;
    const ci = camInfo(d.camera), insts = [];
    for (const s of d.stools || []){
      const kind = KIND.stool, P = Object.assign({}, kind.P), d0 = kdesign(P);
      const open = clamp(Math.round((s.skin_hi - s.c[2] - PART.BASE_T - d0.layers * d0.h0) / (d0.h1 - d0.h0) * 100) / 100, 0, d0.layers);
      insts.push(unit(kind, mTurn(s.c, s.turn * RAD), P, open, {id:s.id}));
    }
    for (const t of d.tables || []){         // kresling_table: no turn, the stool's pattern at k times
      const kind = KIND.table, P = Object.assign({}, KIND.stool.P, {R:0.2 * t.k, layers:t.layers, h0:0.1367 * t.k});
      insts.push(unit(kind, mTurn(t.c, 0), P, t.opened, {id:t.name, k:t.k}));
    }
    for (const u of d.units || []){
      const kind = KIND[u.kind]; if (!kind) continue;
      const P = Object.assign({}, kind.P, u.P || {});
      if (u.kind === "canopy") P.a *= u.k;                         // a scaled copy: the scale goes into the size
      insts.push(unit(kind, u.M, P, u.s, {id:u.id, k:u.k, felt:u.felt}));
    }
    // only the units in this room (the dump has the whole building)
    const b = room && room.box, pad = 0.6;
    const mine = insts.filter(i => !b || (i.M[3] > b[0] - pad && i.M[3] < b[1] + pad && i.M[7] > b[2] - pad && i.M[7] < b[3] + pad));
    for (const i of mine) i.cam = mLocal(i.M, ci.loc);
    SCENE = {room, sc, ci, insts:mine};
  });
}

/* ---------- hover grid over the scene image ---------- */
let hotInst = null, gridA = 0, gridInst = null, gridHold = false;
const gc = () => q("#vgrid"), gx = () => gc().getContext("2d");
function sizeGrid(){
  const c = gc(); if (!c) return;
  const dpr = Math.min(window.devicePixelRatio || 1, 2), w = Math.round(BW * dpr), h = Math.round(BH * dpr);
  if (c.width !== w || c.height !== h){ c.width = w; c.height = h; }
  return dpr;
}
function screenOf(inst){
  if (inst._scr && inst._scr.bw === BW && inst._scr.bh === BH) return inst._scr;
  const ci = SCENE.ci, segs = [], pts = [];
  for (const [a, b] of inst.lines){
    const A = projPt(ci, mApply(inst.M, a)), B = projPt(ci, mApply(inst.M, b));
    if (!A || !B) continue;
    // a line on the far side of a tube (seen from the camera) is drawn faint
    segs.push([A, B, !!(inst.kind.far && inst.kind.far(inst.cam, a, b))]); pts.push(A, B);
  }
  return (inst._scr = {segs, poly:hull(pts.map(p => [p[0], p[1]])), z:pts.length ? Math.min(...pts.map(p => p[2])) : 1e9, bw:BW, bh:BH});
}
function hoverScene(mouse){
  hotInst = null;
  if (!SCENE || !mouse || phase !== "idle") return;
  let best = null;
  for (const inst of SCENE.insts){
    const s = screenOf(inst);
    if (s.poly.length > 2 && inside(mouse, s.poly) && (!best || s.z < best.z)) best = {inst, z:s.z};
  }
  hotInst = best && best.inst;
}
function drawGrid(){
  const c = gc(); if (!c) return;
  const dpr = sizeGrid(), x = gx();
  const want = gridHold ? 1 : (hotInst ? 1 : 0);
  if (hotInst && !gridHold) gridInst = hotInst;
  gridA += (want - gridA) * (gridHold ? 0.08 : 0.22);
  x.setTransform(dpr, 0, 0, dpr, 0, 0); x.clearRect(0, 0, BW, BH);
  if (gridA < 0.01 || !gridInst || !SCENE || !SCENE.insts.includes(gridInst)) return;
  const s = screenOf(gridInst);
  x.lineCap = "round"; x.shadowColor = "rgba(0,0,0,.5)"; x.shadowBlur = 6;
  for (const far of [true, false]){
    x.beginPath();
    for (const [A, B, f] of s.segs) if (f === far){ x.moveTo(A[0], A[1]); x.lineTo(B[0], B[1]); }
    x.strokeStyle = `rgba(255,255,255,${(far ? 0.28 : 0.92) * gridA})`; x.lineWidth = far ? 0.8 : 1.1; x.stroke();
  }
}

/* ---------- 3D stage ---------- */
let R3 = null;
function stage(){
  if (R3 || typeof THREE === "undefined") return R3;
  const canvas = q("#gl"), renderer = new THREE.WebGLRenderer({canvas, antialias:true, alpha:true});
  renderer.setClearColor(0x000000, 0); renderer.outputEncoding = THREE.sRGBEncoding;
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(30, 1, 0.05, 200);
  scene.add(new THREE.HemisphereLight(0xfff6ea, 0x4a4036, 0.85));
  const key = new THREE.DirectionalLight(0xfff1e0, 1.05); key.castShadow = true; key.shadow.mapSize.set(2048, 2048);
  key.shadow.bias = -0.0004; key.shadow.radius = 4;
  scene.add(key, key.target);
  const fill = new THREE.DirectionalLight(0xdfe8ff, 0.35); scene.add(fill, fill.target);
  const ground = new THREE.Mesh(new THREE.CircleGeometry(1, 48), new THREE.ShadowMaterial({opacity:0, transparent:true}));
  ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; scene.add(ground);
  const man = new THREE.Group(), mm = new THREE.MeshStandardMaterial({color:new THREE.Color(0x6d6a66).convertSRGBToLinear(), roughness:.9});
  const body = new THREE.Mesh(new THREE.CylinderGeometry(0.15, 0.19, 1.45, 20), mm); body.position.y = 0.725;
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.12, 20, 14), mm); head.position.y = 1.58;
  man.add(body, head); man.visible = false; scene.add(man);
  const outer = new THREE.Group(), inner = new THREE.Group();
  outer.rotation.x = -Math.PI / 2; outer.add(inner); scene.add(outer);   // Blender z up -> three y up: (x, y, z) -> (x, z, -y)
  inner.matrixAutoUpdate = false;
  R3 = {renderer, scene, camera, key, fill, ground, man, outer, inner, model:null};
  return R3;
}
const b2t = p => new THREE.Vector3(p[0], p[2], -p[1]);
function sizeStage(){
  const r = R3.renderer, dpr = Math.min(window.devicePixelRatio || 1, 2);
  if (r.getPixelRatio() !== dpr) r.setPixelRatio(dpr);
  const s = r.getSize(new THREE.Vector2());
  if (Math.abs(s.x - BW) > .5 || Math.abs(s.y - BH) > .5) r.setSize(BW, BH, false);
}

/* frusta as tangents (left, right, top, bottom): the scene shot's crop of the box, and the simulator's framing */
function startFrustum(ci){
  const f = fit(), u0 = -f.x0 / (IMG_W * f.s), u1 = (BW - f.x0) / (IMG_W * f.s), v0 = -f.y0 / (IMG_H * f.s), v1 = (BH - f.y0) / (IMG_H * f.s);
  const tx = u => (u - 0.5 + ci.sx) / ci.k, ty = v => ((0.5 - v) * ci.A + ci.sy) / ci.k;
  return [tx(u0), tx(u1), ty(v0), ty(v1)];
}
const FX = 0.34, FY = 0.38, TV = Math.tan(13 * Math.PI / 180);    // the model sits at 31 % across, 40 % down (clear of the controls)
let BOX = null;              // the unit's extent over its whole state range, local frame
// far enough for the tallest state to fit the height and the widest part to fit left of the page
const simDist = () => {
  const h = BOX.hi[2] - BOX.lo[2], half = Math.max(BOX.hi[0] - BOX.lo[0], BOX.hi[1] - BOX.lo[1]) / 2;
  return Math.max((h / 2 + 0.1) / (TV * 0.62), (half + 0.08) / (TV * (BW / BH) * 2 * FX * 0.8));
};
function simFrustum(){ const th = TV * BW / BH; return [-2 * th * FX, 2 * th * (1 - FX), 2 * TV * FY, -2 * TV * (1 - FY)]; }
function applyCam(eye, quat, F){
  const c = R3.camera; c.position.copy(eye); c.quaternion.copy(quat); c.updateMatrixWorld(true);
  const n = 0.05; c.projectionMatrix.makePerspective(F[0] * n, F[1] * n, F[2] * n, F[3] * n, n, 200);
  c.projectionMatrixInverse.copy(c.projectionMatrix).invert();
}
const UP = new THREE.Vector3(0, 1, 0);
function lookQuat(eye, T){ return new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().lookAt(eye, T, UP)); }
const sph = (T, az, el, d) => new THREE.Vector3(T.x + d * Math.cos(el) * Math.sin(az), T.y + d * Math.sin(el), T.z + d * Math.cos(el) * Math.cos(az));

/* ---------- simulator state ---------- */
let phase = "idle", t0 = 0, inst = null, P = null, sCur = 0, sTo = 0, show = {mv:false, ghost:false, man:false};
let T = null, start = null, orbit = null, dirty = true;
const IN_DELAY = 380, IN_DUR = 1500, OUT_DUR = 1250;

function rebuild(){
  const r = R3;
  if (r.model){ r.model.group.traverse(o => { if (o.geometry) o.geometry.dispose(); }); r.inner.remove(r.model.group); }
  r.model = K.build(P, sCur, show, inst); r.inner.add(r.model.group);
  for (const m of r.model.skins){ m.opacity = show.ghost ? 0.22 : (m === mats().pp ? .92 : 1); m.depthWrite = !show.ghost; }
  readout(); dirty = true;
}
function manDist(){            // pull back so the floor and a 1.75 m figure fit below and above the aim point
  const top = Math.max(1.75, mApply(inst.Ms, [0, 0, BOX.hi[2]])[2]);
  return Math.max(orbit.d, (T.y + 0.08) / (2 * TV * (1 - FY)), (top - T.y + 0.08) / (2 * TV * FY)) * 1.06;
}
/* k = 1: the unit where it is in the shot (inst.M), 0: where it stands in the simulator (inst.Ms) */
function lift(k){
  const M = inst.Ms === inst.M ? inst.M : inst.Ms.map((v, i) => i === 11 ? v + (inst.M[11] - v) * k : v);
  R3.inner.matrix.set(...M); R3.inner.matrixWorldNeedsUpdate = true;
}
function open(){
  if (!hotInst || phase !== "idle" || !stage()) return false;
  inst = hotInst; phase = "in"; t0 = performance.now();
  K = inst.kind; P = Object.assign({}, inst.P); sCur = sTo = inst.s; show = {mv:false, ghost:false, man:false};
  BOX = K.box(P, sCur);
  // a unit hung on a wall (the shop shelves) stands on the floor in the simulator, so its shadow falls on the ground
  inst.Ms = K.floor && inst.M[10] > 0.99 && inst.M[11] > 0.05 ? inst.M.map((v, i) => i === 11 ? 0 : v) : inst.M;
  const r = R3;
  lift(1);                                          // starts where it hangs in the shot, comes down during the fly-in
  sizeStage(); rebuild(); buildControls(); syncControls(); info();
  // the camera of the shot, in three's frame
  const ci = SCENE.ci;
  const eye = b2t(ci.loc), rx = b2t(ci.r), uy = b2t(ci.u), bz = b2t(ci.b);
  const Q0 = new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(rx, uy, bz));
  const cL = [(BOX.lo[0] + BOX.hi[0]) / 2, (BOX.lo[1] + BOX.hi[1]) / 2, (BOX.lo[2] + BOX.hi[2]) / 2];   // aim at the middle of the whole range
  T = b2t(mApply(inst.Ms, cL));
  const d = eye.clone().sub(T), d0 = d.length();
  start = {eye, Q0, az:Math.atan2(d.x, d.z), el:Math.asin(d.y / d0), d:d0};
  orbit = {az:start.az, el:K.el, d:simDist()};
  const half = Math.max(BOX.hi[0] - BOX.lo[0], BOX.hi[1] - BOX.lo[1], BOX.hi[2] - BOX.lo[2]) / 2, sc = Math.max(1, half / 0.6);
  r.key.position.copy(T).add(new THREE.Vector3(-2.2, K.el < 0 ? -2.4 : 4.2, 2.6).multiplyScalar(sc).applyAxisAngle(UP, start.az)); r.key.target.position.copy(T);
  const sh = r.key.shadow.camera; sh.left = sh.bottom = -Math.max(1.4, half * 1.5); sh.right = sh.top = Math.max(1.4, half * 1.5);
  sh.near = 0.5; sh.far = 12 * sc; sh.updateProjectionMatrix();
  r.fill.position.copy(T).add(new THREE.Vector3(2.5, 1.2, 1.5).multiplyScalar(sc).applyAxisAngle(UP, start.az)); r.fill.target.position.copy(T);
  r.ground.position.set(T.x, 0.001, T.z); r.ground.scale.setScalar(Math.max(3, half * 3)); r.ground.material.opacity = 0;
  // the 1.7 m figure stands on the floor beside the unit as seen from the shot: to its right, a little behind
  const side = new THREE.Vector3(Math.cos(start.az), 0, -Math.sin(start.az)), back = new THREE.Vector3(Math.sin(start.az), 0, Math.cos(start.az));
  const wHalf = Math.max(BOX.hi[0] - BOX.lo[0], BOX.hi[1] - BOX.lo[1]) / 2;
  r.man.position.set(T.x, 0, T.z).addScaledVector(side, wHalf + 0.45).addScaledVector(back, -0.2);
  gridInst = inst; gridHold = true;
  q("#viewer").classList.add("sim"); q("#sim").classList.add("on"); q("#sim").setAttribute("aria-hidden", "false");
  return true;
}
const changedP = () => K.defs.some(d => P[d.key] !== inst.P[d.key]);
function close(){
  if (phase !== "sim") return;
  phase = "out"; t0 = performance.now();
  const changed = changedP() || show.mv || show.ghost;
  P = Object.assign({}, inst.P); show = {mv:false, ghost:false, man:false}; R3.man.visible = false;
  out0 = {az:orbit.az, el:orbit.el, d:orbit.d, s:sCur};
  if (changed) rebuild();
  q("#sim").classList.remove("ready");
}
let out0 = null;
function finish(){
  phase = "idle"; gridHold = false; hotInst = null;
  q("#sim").classList.remove("on"); q("#sim").setAttribute("aria-hidden", "true");
  setTimeout(() => { if (phase === "idle") q("#viewer").classList.remove("sim"); }, 120);
}

function frame(now){
  if (phase === "idle" || !R3) return;
  sizeStage();
  const r = R3, S1 = simFrustum(), S0 = startFrustum(SCENE.ci), gOp = K.ground ? 0.32 : 0;
  let eye, quat, F;
  if (phase === "in"){
    const u = clamp((now - t0 - IN_DELAY) / IN_DUR, 0, 1), e = ease(u);
    eye = sph(T, lerp(start.az, orbit.az, e), lerp(start.el, orbit.el, e), lerp(start.d, orbit.d, e));
    quat = start.Q0.clone().slerp(lookQuat(eye, T), e);
    F = S0.map((v, i) => lerp(v, S1[i], e));
    r.ground.material.opacity = gOp * e; if (inst.Ms !== inst.M) lift(1 - e);
    if (u > 0.15) gridHold = false;
    if (u >= 1){ phase = "sim"; q("#sim").classList.add("ready"); }
    dirty = true;
  } else if (phase === "out"){
    const u = clamp((now - t0) / OUT_DUR, 0, 1), e = ease(u);
    let da = start.az - out0.az; da = Math.atan2(Math.sin(da), Math.cos(da));
    eye = sph(T, out0.az + da * e, lerp(out0.el, start.el, e), lerp(out0.d, start.d, e));
    quat = lookQuat(eye, T).slerp(start.Q0, e);
    F = S1.map((v, i) => lerp(v, S0[i], e));
    r.ground.material.opacity = gOp * (1 - e); if (inst.Ms !== inst.M) lift(e);
    const o = lerp(out0.s, inst.s, e);
    if (Math.abs(o - sCur) > 1e-4){ sCur = sTo = o; rebuild(); }
    if (u >= 1){ finish(); r.renderer.render(r.scene, r.camera); return; }
    dirty = true;
  } else {
    if (Math.abs(sTo - sCur) > 1e-4){ const st = K.st(P, inst); sCur += (sTo - sCur) * 0.14; if (Math.abs(sTo - sCur) < 0.002 * Math.max(1, st.max - st.min)) sCur = sTo; rebuild(); syncState(); }
    eye = sph(T, orbit.az, orbit.el, orbit.d); quat = lookQuat(eye, T); F = S1;
  }
  if (!dirty) return;
  applyCam(eye, quat, F);
  r.renderer.render(r.scene, r.camera); dirty = false;
}

/* ---------- controls (left) ---------- */
function readout(){
  if (!R3 || !R3.model || !inst) return;
  const el = q("#simH"); if (!el) return;
  const rd = K.read(P, sCur, inst);
  el.textContent = rd.big; q("#simUnit").textContent = rd.unit; q("#simUse").textContent = rd.use; q("#simFacts").textContent = rd.facts;
  q("#info").classList.toggle("changed", changedP());
}
function buildControls(){
  const st = K.st(P, inst);
  const stops = q("#simStops"); stops.textContent = "";
  for (const sp of st.stops){
    const b = document.createElement("button"); b.type = "button"; b.dataset.v = sp.v;
    b.innerHTML = `<b>${esc(sp.big)}</b><span>${esc(sp.use)}</span>`;
    b.onclick = () => { sTo = sp.v; };
    stops.appendChild(b);
  }
  q("#simStLabel").textContent = st.label;
  const s = q("#simOpen"); s.min = st.min; s.max = st.max; s.step = st.step; s.value = sCur;
  const box = q("#simParams"); box.textContent = "";
  for (const d of K.defs){
    const w = document.createElement("div"); w.className = "prm";
    w.innerHTML = `<label>${esc(d.label)}<output></output></label><input type="range" min="${d.min}" max="${d.max}" step="${d.step}">`;
    const inp = w.querySelector("input"), out = w.querySelector("output");
    inp.value = P[d.key]; out.textContent = fmt(P[d.key], d.d) + (d.unit || "");
    inp.oninput = () => {
      P[d.key] = parseFloat(inp.value); out.textContent = fmt(P[d.key], d.d) + (d.unit || "");
      const s2 = K.st(P, inst);
      if (d.key === "layers"){ sCur = sTo = clamp(Math.round(sCur), s2.min, s2.max); buildControls(); }
      else { const els = q("#simStops").children; s2.stops.forEach((sp, k) => { if (els[k]) els[k].innerHTML = `<b>${esc(sp.big)}</b><span>${esc(sp.use)}</span>`; }); }
      rebuild(); cutWatch();
    };
    box.appendChild(w);
  }
  syncState();
}
function syncState(){
  const st = K.st(P, inst), s = q("#simOpen");
  if (s && document.activeElement !== s) s.value = sCur;
  const span = st.max - st.min;
  q("#simOpenOut").textContent = st.snap ? fmt(sCur, 2) + " / " + st.max : fmt(sCur, 0) + (st.unit || "°");
  document.querySelectorAll("#simStops button").forEach(b => b.classList.toggle("on", Math.abs(+b.dataset.v - sCur) < 0.01 * Math.max(1, span / 3)));
  readout();
}
function syncControls(){
  document.querySelectorAll("#simToggles button").forEach(b => b.classList.toggle("on", !!show[b.dataset.t]));
}
function wire(){
  const s = q("#simOpen");
  s.addEventListener("input", () => { sCur = sTo = parseFloat(s.value); rebuild(); syncState(); });
  s.addEventListener("change", () => { if (K.st(P, inst).snap) sTo = Math.round(parseFloat(s.value)); });     // let go: a Kresling unit clicks into the nearest stop
  document.querySelectorAll("#simToggles button").forEach(b => b.addEventListener("click", () => {
    const t = b.dataset.t;
    if (t === "reset"){ orbit.az = start.az; orbit.el = K.el; orbit.d = simDist(); dirty = true; return; }
    show[t] = !show[t]; syncControls();
    if (t === "man"){ R3.man.visible = show.man; orbit.d = show.man ? manDist() : simDist(); dirty = true; }
    else rebuild();
  }));
  q("#simBack").addEventListener("click", () => close());
  const gl = q("#gl");
  let drag = null;
  gl.addEventListener("pointerdown", e => { if (phase !== "sim") return; drag = {x:e.clientX, y:e.clientY}; gl.setPointerCapture(e.pointerId); gl.classList.add("drag"); });
  gl.addEventListener("pointermove", e => {
    if (!drag) return;
    orbit.az -= (e.clientX - drag.x) * 0.006; orbit.el = clamp(orbit.el + (e.clientY - drag.y) * 0.005, -0.75, 1.35);
    drag = {x:e.clientX, y:e.clientY}; dirty = true;
  });
  const up = () => { drag = null; gl.classList.remove("drag"); };
  gl.addEventListener("pointerup", up); gl.addEventListener("pointercancel", up);
  gl.addEventListener("wheel", e => { e.preventDefault(); if (phase !== "sim") return; orbit.d = clamp(orbit.d * Math.exp(e.deltaY * 0.0012), 0.9, 40); dirty = true; }, {passive:false});
  q("#simCtl").addEventListener("wheel", e => e.preventDefault(), {passive:false});
  addEventListener("resize", () => { dirty = true; });
}

/* ---------- atlas page (right): the element's spec in 04_patterns and its pattern ---------- */
// what has to be on the computer before a family button works (= 07_site/index.html REVIT_SETUP, 05_models/revit/README.md)
const REVIT_SETUP = L([
  "<b>pyRevit</b>을 설치한다. Revit 안에서 파이썬 스크립트를 버튼으로 돌려 주는 무료 추가 기능이다. GitHub의 <b>pyrevitlabs/pyRevit</b> 저장소 Releases에서 쓰는 Revit 버전(2027)을 지원하는 설치 파일(.exe)을 받아, Revit을 닫은 채로 실행한다",
  "Revit을 열면 리본에 <b>pyRevit</b> 탭이 생긴다. 처음 열 때 추가 기능을 불러올지 묻는 창이 뜨면 불러오기를 고른다",
  "<b>pyRevit 탭 → Settings → Custom Extension Directories</b>에 Fold Atlas 프로젝트의 <b>05_models\\revit</b> 폴더(FoldAtlas.extension이 들어 있는 폴더)를 추가하고 <b>Save Settings and Reload</b>를 누른다",
  "리본에 <b>FoldAtlas</b> 탭이 생기고 Yoshimura, Kresling, Kirigami, Miura 패널에 패밀리 버튼이 보인다. 다음부터는 Revit을 열기만 하면 된다. 실행 기록은 05_models\\revit\\last_run.log에 남는다"], [
  "Install <b>pyRevit</b>, a free add-in that runs Python scripts as buttons inside Revit. From the Releases of the <b>pyrevitlabs/pyRevit</b> repository on GitHub, download the installer (.exe) that supports your Revit version (2027) and run it with Revit closed",
  "Open Revit: a <b>pyRevit</b> tab appears on the ribbon. If Revit asks whether to load the add-in the first time, choose to load it",
  "In <b>pyRevit tab → Settings → Custom Extension Directories</b>, add the Fold Atlas project folder <b>05_models\\revit</b> (the folder holding FoldAtlas.extension) and press <b>Save Settings and Reload</b>",
  "A <b>FoldAtlas</b> tab appears on the ribbon with family buttons on the Yoshimura, Kresling, Kirigami and Miura panels. From then on, just open Revit. Each run is logged in 05_models\\revit\\last_run.log"]);
let shownSpec = "";
function info(){
  const box = q("#info");
  if (shownSpec === K.spec){ box.scrollTop = 0; infoKind(); return; }
  const kind = K;
  Promise.all([load(DIR + kind.spec), load(DIR + kind.pat + "/pattern.json")]).then(([el, pat]) => {
    if (!el || K !== kind) return;
    shownSpec = kind.spec; box.scrollTop = 0;
    const img = p => DIR + "renders/" + p.split("/").pop();
    const sec = (h, body) => `<section><h4>${esc(h)}</h4>${body}</section>`;
    const rows = list => `<dl>${list.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${escB(v)}</dd>`).join("")}</dl>`;
    box.innerHTML =
      `<div class="pat">${esc(pat ? pat.name.toUpperCase() : kind.pat.toUpperCase())} · ${esc(el.tag || "")}</div>`
      + `<h2>${esc(el.name)}</h2><p class="lead">${escB(el.lead)}</p>`
      + `<div class="chips">${el.chips.map(([v, u, l]) => `<div><b>${esc(v)}<small>${esc(u)}</small></b><span>${esc(l)}</span></div>`).join("")}</div>`
      + sec(L("재질", "Materials"), `<div class="mats">${el.materials.map(m => `<figure>${m.img ? `<img src="${esc(img(m.img))}" alt="" loading="lazy">` : "<span></span>"}<figcaption><em>${esc(m.part)}</em>${esc(m.name)}<small>${escB(m.note)}</small></figcaption></figure>`).join("")}</div><p class="note">${esc(el.materials_caption || "")}</p>`)
      + sec(L("구조 · ", "Structure · ") + el.structure.caption,
          `<div class="dg">${(el.structure.diagrams || []).map(d => (AP && AP.DIAGRAMS[d]) || "").join("")}</div>` + rows(el.structure.notes))
      + sec(L("성능", "Performance"), L(`<p class="basis">기본 설계 기준: <span id="infoBasis"></span>. 파라미터를 바꾼 모델의 값은 다시 계산해야 한다.</p>`, `<p class="basis">Base design: <span id="infoBasis"></span>. A model with changed parameters needs these values recalculated.</p>`) + rows(el.performance))
      + (el.bim ? sec(el.bim.title + " · " + el.bim.caption,
          `<details class="setup"><summary>${L("처음 한 번: pyRevit과 FoldAtlas 탭 준비", "First time only: set up pyRevit and the FoldAtlas tab")}</summary><ol>${REVIT_SETUP.map(x => `<li>${escB(x)}</li>`).join("")}</ol></details>`
          + `<ol>${el.bim.steps.map(x => `<li>${escB(x)}</li>`).join("")}</ol>` + rows(el.bim.params)
          + `<div class="btns"><button type="button" id="prmSave">${L("파라미터 저장", "Save parameters")}</button></div><p class="msg" id="prmMsg"></p>`
          + `<p class="note">${esc(el.bim.note)}</p>`) : "")
      + (AP ? sec(L("모형 재단 도면", "Model cutting sheets"),
          L(`<p class="note">지금 시뮬레이터의 형상 값으로 종이·얇은 판 모형의 도면을 만든다. 바깥에서 본 방향이고, 조각끼리 잇는 풀칠 날개를 자동으로 붙인다.</p>`, `<p class="note">Cutting sheets for a paper or thin-sheet model, from the shape now in the simulator. Drawn as seen from outside, with glue tabs added to join the pieces.</p>`)
          + `<div class="copts"><label>${L("축척", "Scale")}<select id="cutScale"><option value="0">${L("자동 (한 장에 맞춤)", "Auto (fit one sheet)")}</option>${AP.CUT_SCALES.map(s => `<option value="${s}">1:${s}</option>`).join("")}</select></label>`
          + `<label>${L("시트 (mm)", "Sheet (mm)")}<select id="cutSheet"><option value="a4">A4 · 297 × 210</option><option value="a3" selected>A3 · 420 × 297</option><option value="s600">600 × 400</option><option value="s900">900 × 600</option><option value="one">${L("한 장 그대로", "One piece, any size")}</option></select></label>`
          + `<label>${L("풀칠 날개 폭", "Glue tab width")}<select id="cutTab"><option value="0">${L("없음", "None")}</option><option value="5">5 mm</option><option value="8" selected>8 mm</option><option value="10">10 mm</option><option value="15">15 mm</option></select></label>`
          + `<label class="check" id="cutPlatesW"><input type="checkbox" id="cutPlates" checked><span id="cutPlatesT">${CUT_K.plates}</span></label></div>`
          + `<div class="ckey">${CUT_KEY}</div><dl id="cutStats"></dl><p class="cwarn" id="cutWarn"></p>`
          + `<div class="btns"><button type="button" id="cutSvg" disabled>${L("SVG 저장", "Save SVG")}</button><button type="button" id="cutDxf" disabled>${L("DXF 저장", "Save DXF")}</button></div><p class="msg" id="cutMsg"></p>`
          + `<div class="csheets" id="cutSheets"></div>`) : "");
    const sv = q("#prmSave");
    sv && sv.addEventListener("click", async () => {
      const r = await saveFile(fname(), paramFile());
      q("#prmMsg").textContent = r.ok ? fname() + L(" 저장됨. ", " saved. ") + K.saved : r.msg;
    });
    ["cutScale", "cutSheet", "cutTab", "cutPlates"].forEach(id => { const e = q("#" + id); e && e.addEventListener("change", cutWatch); });
    q("#cutSvg") && q("#cutSvg").addEventListener("click", () => saveCutting("svg"));
    q("#cutDxf") && q("#cutDxf").addEventListener("click", () => saveCutting("dxf"));
    cut.key = "";
    infoKind();
  });
}
/* what changes with the unit: the variant line under the title and the basis of the performance values */
function infoKind(){
  const b = q("#infoBasis"); if (b) b.textContent = K.basis;
  const h = q("#info h2"); if (!h) return;
  let v = q("#infoVar");
  if (!v){ v = document.createElement("p"); v.id = "infoVar"; h.after(v); }
  const note = K.note ? K.note(inst) : "";
  v.textContent = note; v.hidden = !note;
  cutWatch();
}

/* ---------- parameter file and cutting sheet: the same code as the atlas page (atlas_parts.js) ---------- */
const CUT_NAMES = L({CUT:"자르기", MOUNTAIN:"산접기", VALLEY:"골접기", GUIDE:"맞춤선 (자르거나 접지 않음)", LABEL:"조각 번호"},
  {CUT:"Cut", MOUNTAIN:"Mountain fold", VALLEY:"Valley fold", GUIDE:"Alignment line (not cut or folded)", LABEL:"Piece number"});
const CUT_KEY = AP ? Object.keys(CUT_NAMES).filter(k => k !== "LABEL").map(k => `<span><svg viewBox="0 0 32 10" aria-hidden="true"><line x1="2" y1="5" x2="30" y2="5" stroke="${AP.CUT_LAYERS[k][0] === "#000000" ? "#f5f1ea" : AP.CUT_LAYERS[k][0]}" stroke-width="1.5" stroke-dasharray="${AP.CUT_LAYERS[k][2]}"/></svg>${CUT_NAMES[k]}</span>`).join("") : "";
const fname = () => K.pat + "_" + K.id + ".json";
const paramFile = () => JSON.stringify(K.file(P, sCur), null, 2);    // = 07_site/index.html paramFile
let downloads = null;
(async () => { try { downloads = await window.claude?.use?.("downloads"); } catch (e) {} })();
async function saveFile(name, data){
  if (downloads){
    try { await downloads.save({filename:name, data}); return {ok:true}; }
    catch (e){ return {ok:false, msg:(e && e.code === "declined") ? L("저장을 취소했다.", "Saving was cancelled.") : L("여기서는 파일로 저장할 수 없다.", "Files cannot be saved here.")}; }
  }
  try {
    const url = URL.createObjectURL(new Blob([data]));
    const a = document.createElement("a"); a.href = url; a.download = name; document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000); return {ok:true};
  } catch (e){ return {ok:false, msg:L("여기서는 파일로 저장할 수 없다.", "Files cannot be saved here.")}; }
}
const cut = {key:"", plan:null, timer:0, c:null};
const cutOpt = () => ({scale:+q("#cutScale").value, sheet:q("#cutSheet").value, tab:+q("#cutTab").value, plates:q("#cutPlates").checked, holes:false});
function cutWatch(){
  if (!AP || !q("#cutScale") || !K.cut) return;
  const c = K.cut(P);
  q("#cutPlatesW").hidden = !c.plates; if (c.plates) q("#cutPlatesT").textContent = c.plates;
  const key = JSON.stringify([K.id, c.pat, c.p, cutOpt()]);
  if (key === cut.key) return;
  cut.key = key; cut.plan = null; cut.c = c; q("#cutSvg").disabled = q("#cutDxf").disabled = true;
  clearTimeout(cut.timer); cut.timer = setTimeout(drawCutting, 250);
}
function drawCutting(){
  const c = cut.c, opt = Object.assign(cutOpt(), c.plates ? {} : {plates:false}, {holes:!!c.holes}), plan = cut.plan = AP.cutPlan(c.pat, c.p, opt), ok = plan.ok, Kr = c.pat === "kresling";
  q("#cutSvg").disabled = q("#cutDxf").disabled = !ok; q("#cutMsg").textContent = "";
  q("#cutSvg").textContent = ok && plan.pages.length > 1 ? L("SVG 저장 (zip)", "Save SVG (zip)") : L("SVG 저장", "Save SVG");
  let warn = "";
  if (!ok) warn = plan.error === "shape" ? L("이 값에서는 두 번째로 멈추는 높이나 납작하게 펼친 판이 나오지 않아 도면을 만들 수 없다. 비틀림이나 접힌 높이를 바꿔 보자.", "With these values there is no second stable height or flat sheet, so no cutting sheet can be made. Try another twist or folded height.")
    : L("1:" + plan.scale + "에서는 가장 잘게 나눠도 조각이 이 시트에 들어가지 않는다. " + (plan.next ? "1:" + plan.next + "부터 들어간다." : "더 큰 시트를 고르자."),
        "At 1:" + plan.scale + " the pieces do not fit this sheet even at the finest split. " + (plan.next ? "They fit from 1:" + plan.next + "." : "Choose a larger sheet."));
  else if (plan.minTab < 4) warn = L("가장 좁은 풀칠 날개가 " + plan.minTab.toFixed(1) + " mm다. 옆 주름을 넘지 않도록 줄인 폭이라 풀칠하기 좁다. 축척을 키우면 넓어진다.",
    "The narrowest glue tab is " + plan.minTab.toFixed(1) + " mm, trimmed so it does not cross the next fold, which is tight for gluing. A larger scale widens it.");
  q("#cutWarn").textContent = warn;
  if (!ok){ q("#cutStats").textContent = ""; q("#cutSheets").textContent = ""; return; }
  const p = c.p, mm = v => (v * 1000 / plan.scale).toFixed(0), mmSize = pg => pg.w.toFixed(0) + " × " + pg.h.toFixed(0) + " mm";
  const SN = {one:"", a4:"A4", a3:"A3"}[opt.sheet];
  let flat;
  if (Kr){ const d = AP.kdesign(p); flat = [L("펼친 모형", "Model when open"), L("지름 ", "Diameter ") + mm(2 * d.R) + L(" · 높이 ", " · height ") + mm(d.layers * d.h1) + " mm"]; }
  else if (c.pat === "honeycomb"){ const F = Math.round(p.F), N = Math.round(p.N); flat = [L("펼친 판", "Flat sheet"), mm(F * p.a + (F + 1) * p.b) + " × " + mm(N * p.d) + " mm"]; }
  else if (c.pat === "kirigami") flat = [L("펼친 판", "Flat sheet"), mm(Math.round(p.n) * p.l) + " × " + mm(Math.round(p.m) * p.w) + " mm"];
  else flat = [L("펼친 판", "Flat sheet"), mm(p.n * p.a) + " × " + mm(p.m * (p.a / 2) * Math.tan(p.alpha * RAD)) + " mm"];
  const rows = [[L("축척", "Scale"), "1:" + plan.scale], [L("시트", "Sheets"), (SN || mmSize(plan.pages[0])) + " · " + plan.pages.length + L("장", plan.pages.length === 1 ? " sheet" : " sheets")], [L("조각", "Pieces"), plan.pieces + L("개", "")], flat,
    [L("가장 좁은 날개", "Narrowest tab"), isFinite(plan.minTab) ? plan.minTab.toFixed(1) + " mm" : L("날개 없음", "No tabs")]];
  q("#cutStats").innerHTML = rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join("");
  const N = plan.pages.length, shown = plan.pages.slice(0, 6);     // every string in the sheets is made of numbers and fixed names
  q("#cutSheets").innerHTML = shown.map((pg, i) => "<figure>" + AP.cutSVG(pg).replace(/ id="[A-Z]+"/g, "").replace(/ width="[\d.]+mm" height="[\d.]+mm"/, ` role="img" aria-label="${L(`재단 도면 ${i + 1}번 시트`, `Cutting sheet ${i + 1}`)}"`)
    + `<figcaption>${L(`${i + 1}번 시트`, `Sheet ${i + 1}`)} · ${SN && opt.sheet !== "one" ? SN + " (" + mmSize(pg) + ")" : mmSize(pg)}<br>${L("조각 번호", "Pieces")} ${pg.pieces.map(x => x.id).slice(0, 8).join(", ")}${pg.pieces.length > 8 ? L(" 외 " + (pg.pieces.length - 8) + "개", " and " + (pg.pieces.length - 8) + " more") : ""}</figcaption></figure>`).join("")
    + (N > 6 ? `<figure><figcaption>${L(`외 ${N - 6}장 (저장 파일에는 모두 들어간다)`, `${N - 6} more sheets (all are in the saved file)`)}</figcaption></figure>` : "");
}
const cutReadme = (plan, ext) => LANG === "ko" ? cutReadmeKo(plan, ext) : cutReadmeEn(plan, ext);
function cutReadmeKo(plan, ext){       // = 07_site/index.html cutReadme, the paper-model branch (Kresling and Yoshimura)
  const o = cutOpt(), tabs = isFinite(plan.minTab), Kr = cut.c.pat === "kresling";
  const head = t => ["Fold Atlas 재단 도면 (" + t + ")", "패턴 Kirigami / 요소 " + K.name,
    "축척 1:" + plan.scale + ", 시트 " + plan.pages.length + "장, 판 " + plan.pieces + "장, 파일 단위 mm" + (ext === "dxf" ? " (DXF 도면 단위 1 = 1 mm)" : ""), "",
    "레이어", ...Object.keys(CUT_NAMES).map(k => "  " + k + ": " + CUT_NAMES[k]), ""];
  if (cut.c.pat === "honeycomb") return [...head("Kirigami 진열 선반"),
    "판", ...(plan.pieces > 1 ? ["  A, B, …: 띠 묶음. A가 맨 아래 띠(밑판 쪽)부터다. 나뉜 자리는 겹벽이 될 판끼리 겹쳐 리벳으로 잇는다."] : ["  S: 판 한 장. 아래 가장자리가 맨 아래 띠다."]), "",
    "만들기", "  1. 시트 아래 기준선의 길이를 재서 크기가 맞는지 확인합니다.",
    "  2. CUT 레이어(판 외곽, 띠 사이 칼집" + (plan.holes ? ", 리벳 구멍 " + plan.hole.toFixed(1) + " mm" : "") + ")만 관통해 자릅니다.",
    "  3. 도면은 판의 S면(맨 아래 띠의 아랫면)에서 본 방향입니다. 세로 접는 선은 띠 안의 판과 벽 경계,",
    "     가로 접는 선(띠 사이)은 두 띠가 맞붙는 180° 접힘입니다.",
    "     실물(PP 6 mm)은 V홈으로 0.5 mm만 남깁니다. 골접기는 S면에서, 산접기는 반대 면에서 팝니다.",
    "     180° 접힘은 폭 12 mm(두 겹 두께) 홈입니다.",
    "  4. 180° 접힘을 모두 접어 띠를 아코디언처럼 쌓고, 겹벽마다 구멍을 맞춰 리벳(4.8 mm, 와셔)을 박습니다.",
    "  5. 맨 위 띠를 들어 올리면 칸이 육각형을 지나 서고, 다 폈을 때 위판과 밑판을 핀으로 꽂아 잠급니다.", "",
    "한계", "  두께 0 기준이며 공구가 깎는 폭을 빼지 않았습니다.", "  위판, 밑판(합판)과 그 핀 구멍은 들어 있지 않습니다.",
    "  두께 때문에 180° 접힘 자리에서 띠가 판 두께만큼 어긋나는 것은 실물로 맞춰야 합니다.",
    "  산접기, 골접기, GUIDE, LABEL 레이어는 자르지 않도록 기계에서 따로 설정하세요.", ""].join("\r\n");
  if (cut.c.pat === "kirigami") return [...head("Kirigami 판"),
    "판", "  S: 외벽 판 한 장. 아래 가장자리가 아래 막대, 위 가장자리가 위 막대에 물린다.", "",
    "만들기", "  1. 시트 아래 기준선의 길이를 재서 크기가 맞는지 확인합니다.",
    "  2. CUT 레이어(판 외곽, 띠 사이 칼집, 와이어 구멍)만 자릅니다. 칼집은 연결점(" + plan.lig.toFixed(1) + " mm)에서 멈춥니다.",
    "  3. 도면은 바깥에서 본 방향입니다. 산접기는 바깥으로 솟고 골접기는 안으로 들어갑니다.",
    "     실물(폴리카보네이트 1.5 mm)은 산접기와 골접기를 서로 반대 면에서 반 깊이 칼금으로 넣습니다.",
    "  4. 위아래 가장자리를 막대에 물리고 위 막대를 올리면 띠가 함께 기웁니다.",
    ...(plan.holes ? ["  5. 세로 와이어(3 mm)는 접는 선 줄마다 연결점의 구멍을 지나 두 막대 사이에 당깁니다."] : []), "",
    "한계", "  두께 0 기준이며 레이저가 태우는 폭을 빼지 않았습니다.", "  막대에 무는 구멍이나 슬라이더 자리는 들어 있지 않습니다.",
    "  연결점의 반복 비틀림 수명은 실물로 확인해야 합니다.",
    "  산접기, 골접기, GUIDE, LABEL 레이어는 자르지 않도록 기계에서 따로 설정하세요.", ""].join("\r\n");
  return ["Fold Atlas 모형 재단 도면", "패턴 " + (Kr ? "Kresling" : "Yoshimura") + " / 요소 " + K.name,
    "축척 1:" + plan.scale + ", 시트 " + plan.pages.length + "장, 조각 " + plan.pieces + "개, 파일 단위 mm" + (ext === "dxf" ? " (DXF 도면 단위 1 = 1 mm)" : ""), "",
    "레이어", ...Object.keys(CUT_NAMES).map(k => "  " + k + ": " + CUT_NAMES[k]), "",
    "조립", "  1. 시트 아래 기준선의 길이를 재서 크기가 맞는지 확인합니다.", "  2. 작은 조각으로 재료, 접힘, 맞춤을 먼저 시험합니다.",
    "  3. 도면은 바깥에서 본 방향입니다. 산접기는 바깥으로 솟고 골접기는 안으로 들어갑니다.",
    ...(tabs ? ["  4. 날개는 안쪽에 붙입니다. 날개에 적힌 조각 번호(줄-칸)의 조각과 잇습니다."] : []),
    ...(!Kr && tabs ? ["     초록 맞춤선에 있는 날개는 접지 않고 옆 조각 안쪽에 평평하게 붙입니다."] : []),
    ...(Kr ? ["  " + (tabs ? 5 : 4) + ". 줄마다 마지막 칸의 오른쪽을 첫 칸의 왼쪽과 이어 통을 만듭니다." + (tabs ? "" : " 날개가 없으니 이음을 따로 정합니다.")] : []),
    ...(Kr && o.plates ? ["     P1은 아래 판, P2는 위 판입니다." + (tabs ? " 양 끝의 날개를 안으로 접어 붙입니다." : "") + " 중간 고리는 들어 있지 않습니다."] : []), "",
    "한계", "  두께 0 기준이며 레이저가 태우는 폭을 빼지 않았습니다.", "  실물의 12 mm 펠트 이음, 2.8 mm 홈, 자석은 들어 있지 않습니다.",
    "  산접기, 골접기, GUIDE, LABEL 레이어는 자르지 않도록 기계에서 따로 설정하세요.", ""].join("\r\n");
}
/* the same readme in English (keep in step with cutReadmeKo) */
function cutReadmeEn(plan, ext){
  const o = cutOpt(), tabs = isFinite(plan.minTab), Kr = cut.c.pat === "kresling";
  const units = ", file units mm" + (ext === "dxf" ? " (DXF drawing unit 1 = 1 mm)" : "");
  const head = t => ["Fold Atlas cutting sheets (" + t + ")", "Pattern Kirigami / element " + K.name,
    "Scale 1:" + plan.scale + ", " + plan.pages.length + " sheet(s), " + plan.pieces + " panel(s)" + units, "",
    "Layers", ...Object.keys(CUT_NAMES).map(k => "  " + k + ": " + CUT_NAMES[k]), ""];
  if (cut.c.pat === "honeycomb") return [...head("Kirigami display shelf"),
    "Panels", ...(plan.pieces > 1 ? ["  A, B, ...: groups of ribbons, A starting from the bottom ribbon (base board side). Where the sheet is split, the panels that form a double wall overlap and are riveted."] : ["  S: one panel. Its bottom edge is the bottom ribbon."]), "",
    "Making", "  1. Measure the reference line at the bottom of the sheet to check the scale.",
    "  2. Cut through only the CUT layer (panel outline, slits between ribbons" + (plan.holes ? ", rivet holes " + plan.hole.toFixed(1) + " mm" : "") + ").",
    "  3. The drawing is seen from the S face of the panel (underside of the bottom ribbon). Vertical fold lines are the flat/wall edges within a ribbon;",
    "     horizontal fold lines (between ribbons) are the 180-degree folds where two ribbons meet.",
    "     In the real product (PP 6 mm), V-grooves leave 0.5 mm. Valley folds are cut from the S face, mountain folds from the other face.",
    "     The 180-degree folds are 12 mm wide grooves (two layers thick).",
    "  4. Fold all the 180-degree folds to stack the ribbons like an accordion, line up the holes of each double wall and set rivets (4.8 mm, with washers).",
    "  5. Lift the top ribbon: the cells pass through hexagons and stand up. When fully open, pin the top and base boards to lock.", "",
    "Limits", "  Zero thickness; the tool kerf is not subtracted.", "  The top and base boards (plywood) and their pin holes are not included.",
    "  The offset of one sheet thickness at each 180-degree fold has to be fitted on the real piece.",
    "  Set the machine so the mountain, valley, GUIDE and LABEL layers are not cut.", ""].join("\r\n");
  if (cut.c.pat === "kirigami") return [...head("Kirigami sheet"),
    "Panels", "  S: one facade sheet. Its bottom edge clamps into the bottom bar, its top edge into the top bar.", "",
    "Making", "  1. Measure the reference line at the bottom of the sheet to check the scale.",
    "  2. Cut only the CUT layer (sheet outline, slits between strips, wire holes). Slits stop at the ligaments (" + plan.lig.toFixed(1) + " mm).",
    "  3. The drawing is seen from outside. Mountain folds rise outward, valley folds sink inward.",
    "     In the real product (polycarbonate 1.5 mm), mountain and valley folds are half-depth scores from opposite faces.",
    "  4. Clamp the top and bottom edges into the bars and raise the top bar: the strips tilt together.",
    ...(plan.holes ? ["  5. Run a vertical wire (3 mm) through the ligament holes of each fold-line column and tension it between the two bars."] : []), "",
    "Limits", "  Zero thickness; the laser kerf is not subtracted.", "  Holes for clamping into the bars and slider positions are not included.",
    "  The fatigue life of the ligaments under repeated twisting has to be checked on a real piece.",
    "  Set the machine so the mountain, valley, GUIDE and LABEL layers are not cut.", ""].join("\r\n");
  return ["Fold Atlas model cutting sheets", "Pattern " + (Kr ? "Kresling" : "Yoshimura") + " / element " + K.name,
    "Scale 1:" + plan.scale + ", " + plan.pages.length + " sheet(s), " + plan.pieces + " piece(s)" + units, "",
    "Layers", ...Object.keys(CUT_NAMES).map(k => "  " + k + ": " + CUT_NAMES[k]), "",
    "Assembly", "  1. Measure the reference line at the bottom of the sheet to check the scale.", "  2. Test the material, folds and fit on a small piece first.",
    "  3. The drawing is seen from outside. Mountain folds rise outward, valley folds sink inward.",
    ...(tabs ? ["  4. Glue tabs go on the inside. Join each tab to the piece whose number (row-column) is written on it."] : []),
    ...(!Kr && tabs ? ["     Tabs on the green alignment lines are not folded: glue them flat to the inside of the neighbouring piece."] : []),
    ...(Kr ? ["  " + (tabs ? 5 : 4) + ". In each row, join the right side of the last column to the left side of the first to close the tube." + (tabs ? "" : " There are no tabs, so choose your own joint.")] : []),
    ...(Kr && o.plates ? ["     P1 is the bottom plate, P2 the top plate." + (tabs ? " Fold the tabs at both ends inward and glue." : "") + " The intermediate rings are not included."] : []), "",
    "Limits", "  Zero thickness; the laser kerf is not subtracted.", "  The 12 mm felt joints, 2.8 mm grooves and magnets of the real product are not included.",
    "  Set the machine so the mountain, valley, GUIDE and LABEL layers are not cut.", ""].join("\r\n");
}
async function saveCutting(ext){
  const plan = cut.plan; if (!plan || !plan.ok) return;
  const base = K.pat + "_" + K.id + "_1to" + plan.scale + "_mm", write = ext === "svg" ? AP.cutSVG : AP.cutDXF, N = plan.pages.length;
  let name = base + ".svg", data;
  if (ext === "svg" && N === 1) data = write(plan.pages[0]);
  else { name = base + "_" + ext + ".zip";
    data = AP.cutZip([...plan.pages.map((pg, i) => ["sheet_" + String(i + 1).padStart(2, "0") + "." + ext, write(pg)]), [fname(), paramFile()], ["readme.txt", "﻿" + cutReadme(plan, ext)]]); }
  const r = await saveFile(name, data);
  q("#cutMsg").textContent = r.ok ? name + L(" 저장됨.", " saved.") : r.msg;
}

/* ---------- public ---------- */
let wired = false;
window.SIM = {
  get active(){ return phase !== "idle"; },
  get hot(){ return hotInst; },
  label(){ return hotInst ? hotInst.kind.tip(hotInst.P, hotInst.s) : ""; },
  setScene,
  open(){ if (!wired){ wire(); wired = true; } return open(); },
  close,
  tick(mouse, now){
    if (viewerOpen && phase === "idle") hoverScene(mouse); else hotInst = null;
    drawGrid(); frame(now);
  }
};
})();
