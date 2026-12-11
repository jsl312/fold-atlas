"""Fold Atlas - check that the web viewer and the Python core build the same geometry.

The JavaScript between the GEOMETRY:<pattern> markers in index.html is run in headless Edge (or Chrome)
against panels built by foldatlas_core.py, vertex by vertex. Rules: 00_brief/구조_규약.md §6.

The Kresling stool and pendant are also compared with the parts the Revit buttons draw (stool_parts, pendant_parts),
so a mirrored twist or the wrong folding order is caught.

Run:  python check_geometry.py      (exit code 1 when a case differs by more than TOL)
"""
import json, os, re, shutil, subprocess, sys, tempfile, types

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "05_models", "revit", "FoldAtlas.extension", "lib"))
import foldatlas_core as core

TOL = 1e-6   # metres
BROWSERS = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe"]

# (n, m, a, alpha_deg, arch_deg): the partition, the five lounge types, and the slider extremes
CASES = {"yoshimura": [(8, 6, 1.0, 35, 140.4), (10, 5, 0.6, 35, 50), (8, 5, 0.8, 35, 110), (6, 6, 1.0, 35, 170),
                       (6, 6, 0.8, 35, 140), (12, 16, 0.45, 35, 180), (4, 2, 0.3, 20, 1), (14, 18, 2.0, 55, 180)],
         # (n, R, layers, phi1_deg, h0, fold_percent): the pattern default, the pendant, the old stool column, the stool table, extremes, half-way states
         "kresling": [(6, 0.5, 3, 20, 0.125, 0), (6, 0.5, 3, 20, 0.125, 100), (6, 0.3, 3, 20, 0.075, 33.3), (8, 0.3, 4, 20, 0.11, 62.5),
                      (6, 0.2, 3, 17, 0.1367, 66.7),
                      (5, 0.15, 1, 5, 0.02, 50), (10, 1.0, 6, 40, 0.3, 71), (7, 0.65, 2, 12, 0.2, 99.9),
                      # first="bottom" (the pendant's order)
                      (6, 0.3, 3, 20, 0.075, 33.3, "bottom"), (8, 0.3, 4, 20, 0.11, 62.5, "bottom"), (6, 0.5, 3, 20, 0.125, 100, "bottom")],
         # (n, m, w, l, theta_max_deg, fold_percent): the louver closed, half and open, the pattern default, extremes,
         # and a tilt past the limit atan(l / w) (clamped)
         "kirigami": [(6, 42, 0.05, 0.2, 45, 0), (6, 42, 0.05, 0.2, 45, 37), (6, 42, 0.05, 0.2, 45, 100), (6, 20, 0.06, 0.2, 45, 100),
                      (12, 60, 0.02, 0.5, 70, 63), (4, 7, 0.1, 0.12, 30, 55), (2, 6, 0.15, 0.05, 70, 100)],
         # (F, N, a, b, d, phi_max_deg, fold_percent): the shelf closed, hexagons, open; regular hexagons; extremes
         "honeycomb": [(7, 6, 0.25, 0.15, 0.30, 90, 0), (7, 6, 0.25, 0.15, 0.30, 90, 66.7), (7, 6, 0.25, 0.15, 0.30, 90, 100),
                       (5, 5, 0.2, 0.2, 0.3, 60, 100), (3, 2, 0.1, 0.3, 0.2, 90, 41), (15, 12, 0.4, 0.08, 0.5, 90, 87)],
         # (n, m, a, b, gamma_deg, theta_max_deg, fold_percent): the acoustic curtain flat, covering the wall, stacked; extremes
         "miura": [(21, 12, 0.25, 0.25, 45, 85, 0), (21, 12, 0.25, 0.25, 45, 85, 52.94), (21, 12, 0.25, 0.25, 45, 85, 100),
                   (5, 7, 0.3, 0.2, 60, 70, 37), (2, 2, 0.1, 0.5, 30, 30, 50), (30, 20, 0.5, 0.1, 80, 88, 99)]}


def golden_yoshimura():
    out = []
    for n, m, a, al, arch in CASES["yoshimura"]:
        G = core.build_partition({"n": n, "m": m, "a": a, "alpha_deg": al}, arch, 1)
        out.append({"p": {"n": n, "m": m, "a": a, "alpha": al}, "arch": arch,
                    "span": G["span"], "rise": G["depth"], "length": G["height"],
                    "panels": [[list(p0), list(p1), list(p2)] for p0, p1, p2, _ in G["panels"]]})
    return out


def golden_kresling():
    out = []
    for case in CASES["kresling"]:
        n, R, L, ph, h0, f = case[:6]
        first = case[6] if len(case) > 6 else "top"
        p = {"n": n, "R": R, "layers": L, "phi1_deg": ph, "h0": h0}
        G = core.build_kresling(p, f, first)
        out.append({"p": p, "fold": f, "first": first, "height": G["height"],
                    "panels": [[list(p0), list(p1), list(p2)] for p0, p1, p2, _ in G["panels"]]})
    return out


def golden_kirigami():
    out = []
    for n, m, w, l, tm, f in CASES["kirigami"]:
        p = {"n": n, "m": m, "w": w, "l": l, "theta_max_deg": tm}
        G = core.build_kirigami(p, f)
        out.append({"p": p, "fold": f, "height": G["height"], "width": G["width"], "theta": G["theta"],
                    "panels": [[list(p0), list(p1), list(p2)] for p0, p1, p2, _ in G["panels"]],
                    "creases": [[list(a), list(b), k] for a, b, k in G["creases"]]})
    return out


def golden_honeycomb():
    out = []
    for F, N, a, b, d, pm, f in CASES["honeycomb"]:
        p = {"F": F, "N": N, "a": a, "b": b, "d": d, "phi_max_deg": pm}
        G = core.build_honeycomb(p, f)
        out.append({"p": p, "fold": f, "height": G["height"], "width": G["width"], "theta": G["phi"],
                    "panels": [[list(p0), list(p1), list(p2)] for p0, p1, p2, _ in G["panels"]],
                    "creases": [[list(a_), list(b_), k] for a_, b_, k in G["creases"]]})
    return out


def golden_miura():
    out = []
    for n, m, a, b, g, tm, f in CASES["miura"]:
        p = {"n": n, "m": m, "a": a, "b": b, "gamma_deg": g, "theta_max_deg": tm}
        G = core.build_miura(p, f)
        out.append({"p": p, "fold": f, "height": G["height"], "width": G["width"], "theta": G["theta"],
                    "panels": [[list(p0), list(p1), list(p2)] for p0, p1, p2, _ in G["panels"]],
                    "creases": [[list(a_), list(b_), k] for a_, b_, k in G["creases"]]})
    return out


def revit_parts():
    """The placement functions of the Revit buttons. They need no Revit; only the imports at the top of the files do."""
    fake = types.ModuleType("pyrevit")
    fake.DB = fake.forms = fake.revit = fake.script = fake.HOST_APP = fake.EXEC_PARAMS = _Any()
    names = ["foldatlas_family", "foldatlas_stool", "foldatlas_pendant", "foldatlas_curtain"]
    had = sys.modules.get("pyrevit")
    sys.modules["pyrevit"] = fake
    try:
        mods = [__import__(n) for n in names]
    finally:
        sys.modules.pop("pyrevit")
        if had:
            sys.modules["pyrevit"] = had
    return mods[1].stool_parts, mods[2].pendant_parts, mods[3]


class _Any(object):
    def __getattr__(self, k):
        if k.startswith("__"):
            raise AttributeError(k)
        return _Any

    def __init__(self, *a, **k):
        pass


def golden_placed():
    """Placed stool and pendant panels at every stable height, Z up, with the lowest point at 0."""
    stool, pendant, _ = revit_parts()
    out = []
    for name, make, n, R, L, ph, h0 in (("stool", stool, 6, 0.2, 3, 17, 0.1367), ("pendant", pendant, 6, 0.3, 3, 20, 0.075)):
        for closed in range(L + 1):
            v = {"n": n, "R": R, "layers": L, "phi1": float(ph), "h0": h0, "open": L - closed, "closed": closed,
                 "skin": 0.001, "top": 3.0, "ceiling": 4.5}
            tris = [t for t, _ in make(v)["panels"]]
            low = min(q[2] for t in tris for q in t)
            out.append({"name": name, "closed": closed, "fold": 100.0 * closed / L,
                        "p": {"n": n, "R": R, "layers": L, "phi1_deg": ph, "h0": h0},
                        "panels": [[[q[0], q[1], q[2] - low] for q in t] for t in tris]})
    return out


def golden_curtain():
    """The Miura curtain as the Revit family places it (fabric quads, metres, Z up, origin on the floor under the
    middle of the wall): covering, half and stacked."""
    C = revit_parts()[2]
    P = json.load(open(os.path.join(ROOT, "04_patterns", "miura", "miura_acoustic.json"), encoding="utf-8"))
    out = []
    for theta in (None, 72.7, 85.0):
        v = C.values_from_json(P)
        if theta is not None:
            v["theta"] = theta
        v = C.clamp(v, lambda msg: None)
        parts = C.curtain_parts(v)
        out.append({"p": C.core_params(v), "fold": 100.0 * v["theta"] / v["thmax"], "theta": v["theta"],
                    "quads": [[list(q) for q in quad[:3]] for quad in parts["fabric"]]})
    return out


HARNESS_CURTAIN = """<!doctype html><meta charset="utf-8"><pre id="out">running</pre><script>
%s
%s
let G=null;
%s
const CASES=%s;
const res=CASES.map(c=>{G=buildMiura(c.p,c.fold); return {theta:c.theta, placed:G.panels.filter((f,i)=>i%%2===0).map(f=>f.map(v=>mpose(v)))}});
document.getElementById('out').textContent=JSON.stringify(res);
</script>"""


def check_curtain(html, exe, quiet):
    """The web viewer (mpose: Y up, room +Z) against the Revit family (Z up, room +Y). The map between them,
    (x, y, z) -> (-x, z, y), is a rotation, so a mirrored curtain (stacked at the wrong end) cannot hide."""
    geo = re.search(r"/\* GEOMETRY:miura:start.*?\*/(.*?)/\* GEOMETRY:miura:end \*/", html, re.S).group(1)
    consts = re.search(r"^const MIURA_WALL=.*$", html, re.M).group(0)
    mp = re.search(r"^const mpose=.*$", html, re.M).group(0)
    golden = golden_curtain()
    dom, err = dump_dom(exe, HARNESS_CURTAIN % (geo, consts, mp, json.dumps(golden)))
    mm = re.search(r'<pre id="out">(.*?)</pre>', dom, re.S)
    if not mm or mm.group(1) == "running":
        print("  miura curtain: browser gave no result"); print(err[-800:]); return False
    ok = True
    for c, r in zip(golden, json.loads(mm.group(1).replace("&quot;", '"'))):
        web = [[[-q[0], q[2], q[1]] for q in t] for t in r["placed"]]
        worst = max(abs(a - b) for t, u in zip(web, c["quads"]) for q, p in zip(t, u) for a, b in zip(q, p))
        good = len(web) == len(c["quads"]) and worst <= TOL
        ok = ok and good
        if not quiet or not good:
            print("  miura curtain fold angle %5.1f deg, as placed by Revit   max diff %.1e m  %s" % (c["theta"], worst, "ok" if good else "DIFFERS"))
    return ok


def check_placed(cases, quiet):
    ok = True
    for c, res in cases:
        # viewer (Y up) back to Z up: a rotation, so a mirror in the page cannot hide here
        web = [[[q[0], -q[2], q[1]] for q in t] for t in res["placed"]]
        worst = max(abs(a - b) for t, u in zip(web, c["panels"]) for q, r in zip(t, u) for a, b in zip(q, r))
        good = len(web) == len(c["panels"]) and worst <= TOL
        ok = ok and good
        if not quiet or not good:
            print("  kresling %-7s %d closed, as placed by Revit   max diff %.1e m  %s" % (c["name"], c["closed"], worst, "ok" if good else "DIFFERS"))
    return ok


HARNESS_K = """<!doctype html><meta charset="utf-8"><pre id="out">running</pre><script>
%s
const CASES=%s, PLACED=%s;
const res=CASES.map(c=>{const g=buildKresling(c.p,c.fold,c.first); let dv=0;
  if(g.panels.length!==c.panels.length) return {fold:c.fold, error:'panel count '+g.panels.length+' vs '+c.panels.length};
  g.panels.forEach((f,i)=>f.forEach((v,k)=>{const P=c.panels[i][k]; for(let j=0;j<3;j++) dv=Math.max(dv,Math.abs(v[j]-P[j]));}));
  return {p:c.p, fold:c.fold, first:c.first, panels:g.panels.length, vertex:dv, height:Math.abs(g.height-c.height)}});
PLACED.forEach(c=>{const g=buildKresling(c.p,c.fold,kfirstFor(c.name)); res.push({placed:g.panels.map(f=>f.map(v=>kview(kplace(v,g.height))))})});
document.getElementById('out').textContent=JSON.stringify(res);
</script>"""


HARNESS_KI = """<!doctype html><meta charset="utf-8"><pre id="out">running</pre><script>
%s
const CASES=%s, KIND={cut:'C',edge:'B',mountain:'M',valley:'V'};
const res=CASES.map(c=>{const g=buildKirigami(c.p,c.fold); let dv=0, kind=0;
  if(g.panels.length!==c.panels.length||g.creases.length!==c.creases.length) return {fold:c.fold, error:'count '+g.panels.length+'/'+g.creases.length+' vs '+c.panels.length+'/'+c.creases.length};
  g.panels.forEach((f,i)=>f.forEach((v,k)=>{const P=c.panels[i][k]; for(let j=0;j<3;j++) dv=Math.max(dv,Math.abs(v[j]-P[j]));}));
  g.creases.forEach((e,i)=>{const C=c.creases[i]; for(let j=0;j<3;j++) dv=Math.max(dv,Math.abs(e.p[j]-C[0][j]),Math.abs(e.q[j]-C[1][j])); if(KIND[C[2]]!==e.t) kind++;});
  return {p:c.p, fold:c.fold, panels:g.panels.length, vertex:dv, kind,
          height:Math.max(Math.abs(g.height-c.height),Math.abs(g.width-c.width),Math.abs(g.theta-c.theta))}});
document.getElementById('out').textContent=JSON.stringify(res);
</script>"""


HARNESS_HC = HARNESS_KI.replace("buildKirigami", "buildHoneycomb").replace(
    "KIND={cut:'C',edge:'B',mountain:'M',valley:'V'}", "KIND={cut:'C',edge:'B',mountain:'M',valley:'V',mountain_bond:'MB',valley_bond:'VB'}").replace(
    "Math.abs(g.theta-c.theta)", "Math.abs(g.phi-c.theta)")


HARNESS_MI = HARNESS_KI.replace("buildKirigami", "buildMiura")


HARNESS = """<!doctype html><meta charset="utf-8"><pre id="out">running</pre><script>
%s
const CASES=%s;
const res=CASES.map(c=>{const g=build(c.p,c.arch); let dv=0, bad=0;
  if(g.faces.length!==c.panels.length) return {arch:c.arch, error:'panel count '+g.faces.length+' vs '+c.panels.length};
  g.faces.forEach((f,i)=>f.forEach((v,k)=>{const q=g.map(v), P=c.panels[i][k];
    const d=Math.max(Math.abs(q[0]-P[0]),Math.abs(q[1]-g.rise/2-P[1]),Math.abs(q[2]-P[2])); if(d>dv)dv=d;}));
  return {p:c.p, arch:c.arch, panels:g.faces.length, vertex:dv,
          span:Math.abs(g.span-c.span), rise:Math.abs(g.rise-c.rise), length:Math.abs(g.length-c.length)}});
document.getElementById('out').textContent=JSON.stringify(res);
</script>"""


def browser():
    for b in BROWSERS:
        if os.path.exists(b):
            return b
    return shutil.which("msedge") or shutil.which("chrome")


def dump_dom(exe, html, timeout=45, tries=3):
    """Load the page in headless Edge or Chrome and return its final HTML. Headless Edge sometimes hangs at
    start-up, so a run with no answer is repeated with a new profile. Wrong results are never retried."""
    for k in range(tries):
        tmp = tempfile.mkdtemp(prefix="fa_check_")
        page = os.path.join(tmp, "check.html")
        with open(page, "w", encoding="utf-8") as f:
            f.write(html)
        p = subprocess.Popen([exe, "--headless=new", "--disable-gpu", "--no-first-run", "--user-data-dir=" + os.path.join(tmp, "profile"),
                              "--virtual-time-budget=5000", "--dump-dom", "file:///" + page.replace("\\", "/")],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
        try:
            return p.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            if os.name == "nt":      # the browser's child processes hold the pipes open, so end them too
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
            p.kill()
            p.communicate()
            print("  headless browser did not answer (try %d of %d)" % (k + 1, tries))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return "", "no answer after %d tries" % tries


def run(html_path=os.path.join(HERE, "index.html"), quiet=False):
    html = open(html_path, encoding="utf-8").read()
    ok = True
    placed = golden_placed()
    for pat, golden, harness in (("yoshimura", golden_yoshimura(), HARNESS), ("kresling", golden_kresling(), HARNESS_K),
                                 ("kirigami", golden_kirigami(), HARNESS_KI), ("honeycomb", golden_honeycomb(), HARNESS_HC), ("miura", golden_miura(), HARNESS_MI)):
        m = re.search(r"/\* GEOMETRY:%s:start.*?\*/(.*?)/\* GEOMETRY:%s:end \*/" % (pat, pat), html, re.S)
        if not m:
            print("check_geometry: %s markers not found" % pat); return False
        page = harness % ((m.group(1), json.dumps(golden)) + ((json.dumps(placed),) if pat == "kresling" else ()))
        exe = browser()
        if not exe:
            print("check_geometry: no Edge or Chrome found, skipped"); return True
        dom, err = dump_dom(exe, page)
        mm = re.search(r'<pre id="out">(.*?)</pre>', dom, re.S)
        if not mm or mm.group(1) == "running":
            print("check_geometry: browser gave no result"); print(err[-800:]); return False
        results = json.loads(mm.group(1).replace("&quot;", '"'))
        if pat == "kresling":
            ok = check_placed(list(zip(placed, [r for r in results if "placed" in r])), quiet) and ok
            results = [r for r in results if "placed" not in r]
        for c in results:
            if "error" in c:
                ok = False; print("  %s: %s" % (pat, c["error"])); continue
            if pat == "kirigami":
                worst = max(c["vertex"], c["height"])
                good = worst <= TOL and c["kind"] == 0
                ok = ok and good
                if not quiet or not good:
                    p = c["p"]
                    print("  kirigami n%d m%d w%.3f l%.2f max %d° fold %5.1f%%  panels %4d  max diff %.1e m  crease kinds wrong %d  %s" % (
                        p["n"], p["m"], p["w"], p["l"], p["theta_max_deg"], c["fold"], c["panels"], worst, c["kind"], "ok" if good else "DIFFERS"))
                continue
            if pat == "honeycomb":
                worst = max(c["vertex"], c["height"])
                good = worst <= TOL and c["kind"] == 0
                ok = ok and good
                if not quiet or not good:
                    p = c["p"]
                    print("  honeycomb F%d N%d a%.2f b%.2f d%.2f max %d° fold %5.1f%%  panels %4d  max diff %.1e m  crease kinds wrong %d  %s" % (
                        p["F"], p["N"], p["a"], p["b"], p["d"], p["phi_max_deg"], c["fold"], c["panels"], worst, c["kind"], "ok" if good else "DIFFERS"))
                continue
            if pat == "miura":
                worst = max(c["vertex"], c["height"])
                good = worst <= TOL and c["kind"] == 0
                ok = ok and good
                if not quiet or not good:
                    p = c["p"]
                    print("  miura n%d m%d a%.2f b%.2f gamma %d max %d° fold %5.1f%%  panels %4d  max diff %.1e m  crease kinds wrong %d  %s" % (
                        p["n"], p["m"], p["a"], p["b"], p["gamma_deg"], p["theta_max_deg"], c["fold"], c["panels"], worst, c["kind"], "ok" if good else "DIFFERS"))
                continue
            if pat == "kresling":
                worst = max(c["vertex"], c["height"])
                ok = ok and worst <= TOL
                if not quiet or worst > TOL:
                    p = c["p"]
                    print("  kresling n%d R%.2f layers %d phi1 %d h0 %.3f fold %5.1f%% first %-6s  panels %3d  max diff %.1e m  %s" % (
                        p["n"], p["R"], p["layers"], p["phi1_deg"], p["h0"], c["fold"], c["first"], c["panels"], worst, "ok" if worst <= TOL else "DIFFERS"))
                continue
            worst = max(c["vertex"], c["span"], c["rise"], c["length"])
            ok = ok and worst <= TOL
            if not quiet or worst > TOL:
                p = c["p"]
                print("  %s n%d m%d a%.2f %d° arch %6.1f°  panels %4d  max diff %.1e m  %s" % (
                    pat, p["n"], p["m"], p["a"], p["alpha"], c["arch"], c["panels"], worst, "ok" if worst <= TOL else "DIFFERS"))
    ok = check_curtain(html, browser(), quiet) and ok
    print("check_geometry:", "web, Python and the Revit placement match" if ok else "MISMATCH")
    return ok


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
