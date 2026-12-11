// Captures the showroom page (06_visuals/web) frame by frame for the intro video.
// The page's clock (performance.now, requestAnimationFrame) is replaced by a virtual one that moves 1/30 s per frame,
// so the fly-in, the slider and the camera move exactly as they would live, however long each frame takes to render.
// CSS transitions are slowed to the same pace through the DevTools Animation domain.
// Output: public/cap/<shot>/f_0000.jpg … and public/cap/<shot>.json (frame count, cursor path, clicks).
//   node capture/capture_sim.mjs [shot ...]      shots: pendant, partition, shelf
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import {fileURLToPath} from "node:url";
import puppeteer from "puppeteer-core";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const VIDEO = path.resolve(HERE, "..");
const ROOT = path.resolve(VIDEO, "..", "06_visuals");          // served as the site root: /web/index.html
const OUT = path.join(VIDEO, "public", "cap");
const DL = path.join(VIDEO, "capture", "downloads");
const W = 1920, H = 1080, FPS = 30, DT = 1000 / FPS;

/* ---------- a tiny static server for 06_visuals ---------- */
const MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".json": "application/json; charset=utf-8",
  ".jpg": "image/jpeg", ".png": "image/png", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml"};
function serve(){
  const srv = http.createServer((req, res) => {
    const p = path.join(ROOT, decodeURIComponent(new URL(req.url, "http://x").pathname));
    if (!p.startsWith(ROOT) || !fs.existsSync(p) || fs.statSync(p).isDirectory()){ res.writeHead(404); res.end(); return; }
    res.writeHead(200, {"Content-Type": MIME[path.extname(p).toLowerCase()] || "application/octet-stream"});
    fs.createReadStream(p).pipe(res);
  });
  return new Promise(r => srv.listen(0, "127.0.0.1", () => r(srv)));
}

/* ---------- the virtual clock, installed before any page script runs ---------- */
const CLOCK = `(() => {
  let T = 1000, q = [], id = 0;
  performance.now = () => T;
  window.requestAnimationFrame = cb => { q.push([++id, cb]); return id; };
  window.cancelAnimationFrame = k => { q = q.filter(e => e[0] !== k); };
  window.__step = ms => { T += ms; const c = q; q = []; for (const [, f] of c){ try { f(T); } catch (e) { console.error(e); } } };
})();`;

function browserPath(){
  const base = path.join(VIDEO, "node_modules", ".remotion", "chrome-headless-shell");
  const find = d => { for (const e of fs.readdirSync(d, {withFileTypes: true})){ const p = path.join(d, e.name);
    if (e.isDirectory()){ const r = find(p); if (r) return r; } else if (e.name === "chrome-headless-shell.exe") return p; } return null; };
  return find(base);
}

/* ---------- one shot = one recording session ---------- */
class Shot {
  constructor(page, cdp, name){
    this.page = page; this.cdp = cdp; this.name = name; this.n = 0; this.cursor = []; this.clicks = []; this.marks = {};
    this.mouse = {x: W * 0.62, y: H * 0.55}; this.rec = false; this.ms = [];
    this.dir = path.join(OUT, name); fs.rmSync(this.dir, {recursive: true, force: true}); fs.mkdirSync(this.dir, {recursive: true});
  }
  async tick(){                                   // advance the page by one frame and let promises/decodes settle
    await this.page.evaluate(dt => window.__step(dt), DT);
    await this.page.evaluate(() => new Promise(r => setTimeout(r, 0)));
  }
  async frame(){                                  // one video frame: step, then (when recording) screenshot
    const t = Date.now();
    await this.tick();
    if (!this.rec) return;
    await this.page.screenshot({path: path.join(this.dir, "f_" + String(this.n).padStart(4, "0") + ".jpg"), type: "jpeg", quality: 92});
    this.cursor.push([Math.round(this.mouse.x), Math.round(this.mouse.y)]); this.n++;
    this.ms.push(Date.now() - t);
    if (this.ms.length === 6) await this.pace();
  }
  async pace(){                                   // CSS transitions run on real time: slow them to one frame per screenshot
    const real = this.ms.slice(1).reduce((a, b) => a + b, 0) / (this.ms.length - 1);
    await this.cdp.send("Animation.setPlaybackRate", {playbackRate: Math.min(1, DT / real)});
  }
  async hold(sec){ for (let i = 0, k = Math.round(sec * FPS); i < k; i++) await this.frame(); }
  mark(k){ this.marks[k] = this.n; }
  async moveTo(x, y, sec = 0.8){                  // eased cursor glide, a mousemove every frame
    const x0 = this.mouse.x, y0 = this.mouse.y, k = Math.max(1, Math.round(sec * FPS));
    for (let i = 1; i <= k; i++){
      const u = i / k, e = u < .5 ? 2 * u * u : 1 - (-2 * u + 2) ** 2 / 2;
      this.mouse = {x: x0 + (x - x0) * e, y: y0 + (y - y0) * e};
      await this.page.mouse.move(this.mouse.x, this.mouse.y); await this.frame();
    }
  }
  async click(){ this.clicks.push(this.n); await this.page.mouse.click(this.mouse.x, this.mouse.y); }
  async drag(dx, dy, sec){                        // orbit the 3D model
    await this.page.mouse.down(); const x0 = this.mouse.x, y0 = this.mouse.y, k = Math.round(sec * FPS);
    for (let i = 1; i <= k; i++){
      const u = i / k, e = u < .5 ? 2 * u * u : 1 - (-2 * u + 2) ** 2 / 2;
      this.mouse = {x: x0 + dx * e, y: y0 + dy * e}; await this.page.mouse.move(this.mouse.x, this.mouse.y); await this.frame();
    }
    await this.page.mouse.up();
  }
  async rect(sel){ return this.page.evaluate(s => { const r = document.querySelector(s).getBoundingClientRect(); return {x: r.x + r.width / 2, y: r.y + r.height / 2, w: r.width, h: r.height}; }, sel); }
  save(extra = {}){
    fs.writeFileSync(path.join(OUT, this.name + ".json"), JSON.stringify({fps: FPS, frames: this.n, cursor: this.cursor, clicks: this.clicks, marks: this.marks, ...extra}));
    console.log(`${this.name}: ${this.n} frames (${(this.n / FPS).toFixed(1)} s), ~${Math.round(this.ms.reduce((a, b) => a + b, 0) / Math.max(1, this.ms.length))} ms/frame`);
  }
}

/* open a room's scene view without recording, wait for its photo */
async function enterRoom(s, room, scene){
  await s.page.evaluate((r) => openRoom(ROOMS[r]), room);
  for (let i = 0; i < 400; i++){                    // fly the walk to the room (virtual time), then the photo decodes (real time)
    await s.tick();
    if (await s.page.evaluate(() => viewerOpen)) break;
    await new Promise(r => setTimeout(r, 5));
  }
  if (scene != null) await s.page.evaluate(i => show(i), scene);
  await new Promise(r => setTimeout(r, 800));
  for (let i = 0; i < 40; i++) await s.tick();       // fades done
}
/* where on screen the scene's element can be clicked: scan a grid with the mouse, return the middle of the hits */
async function findHot(s){
  const hits = [];
  for (let y = 120; y < H - 80; y += 45) for (let x = 80; x < W * 0.74; x += 60){
    await s.page.mouse.move(x, y); await s.tick();
    if (await s.page.evaluate(() => !!(window.SIM && SIM.hot))) hits.push([x, y]);
  }
  if (!hits.length) throw new Error(s.name + ": no clickable element found");
  const mx = hits.reduce((a, h) => a + h[0], 0) / hits.length, my = hits.reduce((a, h) => a + h[1], 0) / hits.length;
  hits.sort((a, b) => Math.hypot(a[0] - mx, a[1] - my) - Math.hypot(b[0] - mx, b[1] - my));    // the hit closest to the middle
  await s.page.mouse.move(W * 0.62, H * 0.55); await s.tick();
  return {x: hits[0][0], y: hits[0][1]};
}
async function openSim(s, target){
  await s.moveTo(target.x, target.y, 0.9); await s.hold(0.4);
  await s.click(); s.mark("open");
  await s.hold(2.2);                                 // IN_DELAY 0.38 s + IN_DUR 1.5 s, then the controls fade in
}
async function setRange(s, sel, from, to, sec){        // move a range input like a hand would, firing input events
  const k = Math.round(sec * FPS);
  for (let i = 1; i <= k; i++){
    const u = i / k, e = u < .5 ? 2 * u * u : 1 - (-2 * u + 2) ** 2 / 2, v = from + (to - from) * e;
    await s.page.evaluate((sel, v) => { const el = document.querySelector(sel); el.value = v; el.dispatchEvent(new Event("input", {bubbles: true})); }, sel, v);
    await s.frame();
  }
  await s.page.evaluate(sel => document.querySelector(sel).dispatchEvent(new Event("change", {bubbles: true})), sel);
}
async function clickSel(s, sel, sec = 0.6){ const r = await s.rect(sel); await s.moveTo(r.x, r.y, sec); await s.click(); }

/* ---------- the shots ---------- */
const SHOTS = {
  // café: hover the pendant, lift it into the simulator, step through the four lengths, orbit, x-ray, 1.7 m figure
  async pendant(s){
    await enterRoom(s, 1, 1);
    const hot = await findHot(s);
    s.rec = true;
    await s.hold(0.6);
    await openSim(s, hot);
    const stops = await s.page.$$eval("#simStops button", bs => bs.map(b => { const r = b.getBoundingClientRect(); return {x: r.x + r.width / 2, y: r.y + r.height / 2}; }));
    s.mark("stops");
    for (const k of [0, 3, 2]){ await s.moveTo(stops[k].x, stops[k].y, 0.5); await s.click(); await s.hold(1.1); }
    s.mark("orbit");
    await s.moveTo(W * 0.3, H * 0.45, 0.5); await s.drag(-260, 40, 2.0);
    s.mark("ghost");
    await clickSel(s, '#simToggles button[data-t="ghost"]'); await s.hold(1.3);
    await clickSel(s, '#simToggles button[data-t="ghost"]', 0.3);
    s.mark("man");
    await clickSel(s, '#simToggles button[data-t="man"]', 0.5); await s.hold(1.6);
    s.save();
  },
  // reading room: the curved partition, change the arch angle, then save the parameter file for Revit
  async partition(s){
    await enterRoom(s, 4, null);
    const hot = await findHot(s);
    s.rec = true;
    await s.hold(0.5);
    await openSim(s, hot);
    // the main slider bends the arch
    const [a0, alo, ahi] = await s.page.$eval("#simOpen", i => [+i.value, +i.min, +i.max]);
    const ra = await s.rect("#simOpen"); await s.moveTo(ra.x - ra.w / 2 + ra.w * (a0 - alo) / (ahi - alo), ra.y, 0.5);
    s.mark("arch");
    await setRange(s, "#simOpen", a0, ahi, 1.4); await s.hold(0.2);
    await setRange(s, "#simOpen", ahi, alo + (ahi - alo) * 0.35, 1.4); await s.hold(0.2);
    await setRange(s, "#simOpen", alo + (ahi - alo) * 0.35, a0, 0.9); await s.hold(0.3);
    // shape parameters: two more modules along the span (the camera backs off so it stays in frame), then the panel base angle
    s.mark("params");
    await clickSel(s, "#simCtl details summary", 0.6); await s.hold(0.3);
    const prm = async re => { const i = await s.page.$$eval("#simParams .prm label", (ls, src) => ls.findIndex(l => new RegExp(src).test(l.textContent)), re);
      if (i < 0) throw new Error("slider not found: " + re); return `#simParams .prm:nth-child(${i + 1}) input`; };
    const nSel = await prm("스팬 방향 모듈"), aSel = await prm("패널 밑각");
    const n0 = await s.page.$eval(nSel, i => +i.value), al0 = await s.page.$eval(aSel, i => +i.value);
    let r = await s.rect(nSel); await s.moveTo(r.x - r.w / 2 + 10, r.y, 0.5);
    s.mark("modules");
    for (let i = 1, k = Math.round(1.4 * FPS); i <= k; i++){          // slider and zoom-out together
      const u = i / k, v = Math.round(n0 + 2 * u);
      await s.page.evaluate((sel, v) => { const el = document.querySelector(sel); if (+el.value !== v){ el.value = v; el.dispatchEvent(new Event("input", {bubbles: true})); } }, nSel, v);
      await s.page.mouse.move(W * 0.36, H * 0.45); await s.page.mouse.wheel({deltaY: 16});
      await s.page.mouse.move(s.mouse.x, s.mouse.y); await s.frame();
    }
    await s.hold(0.5);
    r = await s.rect(aSel); await s.moveTo(r.x, r.y, 0.5);
    s.mark("alpha");
    await setRange(s, aSel, al0, 52, 1.3); await s.hold(0.3);
    await setRange(s, aSel, 52, 26, 1.4); await s.hold(0.3);
    await setRange(s, aSel, 26, 40, 0.8); await s.hold(0.5);
    // the right page scrolls down to the Revit part and the save button
    s.mark("revit");
    const btn = "#prmSave";
    await s.moveTo(W * 0.86, H * 0.5, 0.5);
    const top0 = await s.page.$eval("#info", e => e.scrollTop);
    const goal = await s.page.$eval("#info", (e, b) => { const t = e.querySelector(b); return t.getBoundingClientRect().top - e.getBoundingClientRect().top + e.scrollTop - e.clientHeight * 0.55; }, btn);
    for (let i = 1, k = Math.round(1.6 * FPS); i <= k; i++){
      const u = i / k, e2 = u < .5 ? 2 * u * u : 1 - (-2 * u + 2) ** 2 / 2;
      await s.page.$eval("#info", (e, y) => { e.scrollTop = y; }, top0 + (goal - top0) * e2); await s.frame();
    }
    await s.hold(0.4);
    s.mark("save");
    await clickSel(s, btn, 0.6); await s.hold(1.8);
    const file = fs.readdirSync(DL).find(f => f.endsWith(".json"));
    s.save({param: file ? JSON.parse(fs.readFileSync(path.join(DL, file), "utf8")) : null, paramName: file || null});
  },
  // shop: the honeycomb shelf opening from stored to locked
  async shelf(s){
    await enterRoom(s, 5, null);
    const hot = await findHot(s);
    s.rec = true;
    await s.hold(0.4);
    await openSim(s, hot);
    const [lo, hi, v] = await s.page.$eval("#simOpen", i => [+i.min, +i.max, +i.value]);
    const r = await s.rect("#simOpen"); await s.moveTo(r.x - r.w / 2 + 8, r.y, 0.4);
    s.mark("open");
    await setRange(s, "#simOpen", v, lo, 1.2); await s.hold(0.3);
    await setRange(s, "#simOpen", lo, hi, 2.2); await s.hold(0.8);
    s.save();
  },
};

/* ---------- main ---------- */
const want = process.argv.slice(2).length ? process.argv.slice(2) : Object.keys(SHOTS);
const srv = await serve();
const exe = browserPath();
const browser = await puppeteer.launch({executablePath: exe, headless: "shell", defaultViewport: {width: W, height: H},
  args: ["--use-angle=d3d11", "--enable-gpu-rasterization", "--ignore-gpu-blocklist", "--hide-scrollbars", "--force-color-profile=srgb", "--lang=ko-KR"]});
try {
  for (const name of want){
    fs.rmSync(DL, {recursive: true, force: true}); fs.mkdirSync(DL, {recursive: true});
    const page = await browser.newPage();
    const cdp = await page.createCDPSession();
    await cdp.send("Browser.setDownloadBehavior", {behavior: "allow", downloadPath: DL});
    await cdp.send("Animation.enable");
    page.on("pageerror", e => console.error("[page]", e.message));
    await page.evaluateOnNewDocument(CLOCK);
    await page.goto(`http://127.0.0.1:${srv.address().port}/web/index.html`, {waitUntil: "load"});
    const gl = await page.evaluate(() => { const c = document.createElement("canvas").getContext("webgl"); const x = c && c.getExtension("WEBGL_debug_renderer_info"); return x ? c.getParameter(x.UNMASKED_RENDERER_WEBGL) : String(!!c); });
    console.log(name, "| WebGL:", gl);
    for (let i = 0; i < 30; i++) await page.evaluate(dt => window.__step(dt), DT);
    await new Promise(r => setTimeout(r, 1500));
    const s = new Shot(page, cdp, name);
    await SHOTS[name](s);
    await page.close();
  }
} finally { await browser.close(); srv.close(); }
