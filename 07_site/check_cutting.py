"""Fold Atlas - check the cutting sheets the web page saves (SVG, DXF, zip).

The JavaScript between the CUTTING markers in index.html is run in headless Edge (or Chrome). The expected flat sheet
is made here without that code: the folded 3D panels of foldatlas_core.py are laid flat one by one, outside face up,
and each crease is called mountain or valley from the 3D angle. Rules: 00_brief/구조_규약.md §6.

Checked: crease lengths, left/right, mountain/valley and area against that flat sheet; outlines never cross themselves
or a neighbouring crease; pieces stay inside the margins and apart; SVG, DXF and zip open and hold the same numbers.
Not checked: opening the files in AutoCAD or laser software, and cutting real material.

Kirigami (one sheet, no tabs): folds against the flat core sheet, cuts that stop exactly at the ligaments found on the
tilted core sheet, one wire hole per ligament.
Kirigami shelf (pattern key "honeycomb"): the sheet laid out from build_honeycomb (lengths measured on the folded section),
folds and 180 deg folds with their mountain/valley, slits that stop at the 180 deg folds, whole ribbons per piece, rivet
holes on both layers of every double wall (also across the cut between two pieces).
Miura curtain: the felt tiles against the Revit family's own tiles (foldatlas_curtain.curtain_parts laid flat), every tile
once with its row-column number, the fabric outline, creases with their mountain/valley and the guide outline of every
tile; felt pages on the stock sheet, the fabric on a page of its own (its own size when larger than the sheet).

Run:  python check_cutting.py [folder]      (with a folder, the files of the six elements are also written there)
"""
import base64, io, json, math, os, random, re, sys, zipfile
import xml.etree.ElementTree as ET
from check_geometry import HERE, browser, core, dump_dom, revit_parts

SHEETS = {"one": None, "a4": (297, 210), "a3": (420, 297), "s600": (600, 400), "s900": (900, 600), "s2440": (2440, 1220), "s3000": (3000, 1500)}
MARGIN, GAP = 10, 5
TOL = 1e-6       # metres, model size
FTOL = 2e-4      # mm, numbers in the files are rounded to 4 digits

NAMED = [("stool table", "kresling", {"n": 6, "R": 0.2, "layers": 3, "phi1_deg": 17, "h0": 0.1367}),
         ("pendant", "kresling", {"n": 6, "R": 0.3, "layers": 3, "phi1_deg": 20, "h0": 0.075}),
         ("partition", "yoshimura", {"n": 8, "m": 6, "a": 1.0, "alpha": 35}),
         ("canopy", "yoshimura", {"n": 8, "m": 12, "a": 0.6, "alpha": 35})]
EXTREME = [("yoshimura", {"n": 4, "m": 2, "a": 0.3, "alpha": 20}), ("yoshimura", {"n": 14, "m": 18, "a": 2.0, "alpha": 55}),
           ("yoshimura", {"n": 5, "m": 3, "a": 2.0, "alpha": 20}), ("yoshimura", {"n": 4, "m": 17, "a": 0.3, "alpha": 55}),
           ("kresling", {"n": 5, "R": 0.15, "layers": 1, "phi1_deg": 5, "h0": 0.02}), ("kresling", {"n": 10, "R": 1.0, "layers": 6, "phi1_deg": 40, "h0": 0.3}),
           ("kresling", {"n": 5, "R": 1.0, "layers": 6, "phi1_deg": 5, "h0": 0.3}), ("kresling", {"n": 10, "R": 0.15, "layers": 2, "phi1_deg": 5, "h0": 0.3})]


def cases():
    rnd = random.Random(7)
    out = [{"name": nm, "pat": pat, "p": p, "opt": {"scale": s, "sheet": sh, "tab": t, "plates": True}, "files": True}
           for nm, pat, p in NAMED for s, sh, t in ((0, "a3", 8), (5, "a4", 10), (1, "one", 0), (2, "s900", 15))]
    out += [{"name": "extreme", "pat": pat, "p": p, "opt": {"scale": s, "sheet": sh, "tab": t, "plates": True}}
            for pat, p in EXTREME for s, sh, t in ((0, "a4", 15), (1, "s2440", 8), (10, "a4", 15))]
    for _ in range(60):
        if rnd.random() < 0.5:
            pat, p = "yoshimura", {"n": rnd.randint(4, 14), "m": rnd.randint(2, 18), "a": round(rnd.uniform(0.3, 2), 2), "alpha": rnd.randint(20, 55)}
        else:
            pat, p = "kresling", {"n": rnd.randint(5, 10), "R": round(rnd.uniform(0.15, 1), 2), "layers": rnd.randint(1, 6),
                                  "phi1_deg": rnd.randint(5, 40), "h0": round(rnd.uniform(0.02, 0.3), 3)}
        out.append({"name": "random", "pat": pat, "p": p, "opt": {"scale": rnd.choice([0, 1, 2, 5, 10, 20, 50]), "sheet": rnd.choice(list(SHEETS)),
                                                                  "tab": rnd.choice([0, 5, 8, 10, 15]), "plates": rnd.random() < 0.6}})
    # Kirigami: one sheet, no tabs (the tab value must be ignored); the panel over the door with plates; wire holes
    out += [{"name": "louver", "pat": "kirigami", "p": KIRI, "opt": {"scale": s, "sheet": sh, "tab": t, "plates": pl, "holes": h}, "files": True}
            for s, sh, t, pl, h in ((1, "s2440", 0, True, True), (0, "a3", 8, True, True), (10, "a4", 0, False, False), (2, "one", 0, True, True))]
    kr = random.Random(11)
    for i in range(30):
        p = {"n": kr.choice([2, 4, 6, 8, 10, 12]), "m": kr.randint(6, 60), "w": round(kr.uniform(0.02, 0.15), 3),
             "l": round(kr.uniform(0.05, 0.5), 2), "theta_max_deg": kr.randint(10, 70)}
        out.append({"name": "extreme" if i < 4 else "random", "pat": "kirigami", "p": p,
                    "opt": {"scale": kr.choice([0, 1, 2, 5, 10, 20, 50]), "sheet": kr.choice(list(SHEETS)), "tab": kr.choice([0, 8]),
                            "plates": kr.random() < 0.5, "holes": kr.random() < 0.7}})
    # Kirigami shelf (pattern key "honeycomb"): whole ribbons per piece, rivet holes on both layers of every double wall
    out += [{"name": "shelf", "pat": "honeycomb", "p": SHELF, "opt": {"scale": s, "sheet": sh, "tab": 8, "plates": True, "holes": h}, "files": True}
            for s, sh, h in ((1, "s3000", True), (0, "a3", True), (5, "s900", True), (20, "a4", True), (2, "s2440", True), (2, "one", False))]
    hr = random.Random(13)
    for i in range(30):
        p = {"F": hr.choice([3, 5, 7, 9, 11, 13, 15]), "N": hr.randint(2, 12), "a": round(hr.uniform(0.1, 0.4), 2),
             "b": round(hr.uniform(0.08, 0.3), 2), "d": round(hr.uniform(0.2, 0.5), 2), "phi_max_deg": hr.randint(30, 90)}
        out.append({"name": "extreme" if i < 4 else "random", "pat": "honeycomb", "p": p,
                    "opt": {"scale": hr.choice([0, 1, 2, 5, 10, 20, 50]), "sheet": hr.choice(list(SHEETS)), "tab": 8,
                            "plates": True, "holes": hr.random() < 0.7}})
    # Miura curtain: fabric always, felt tiles in blocks of whole tiles
    out += [{"name": "curtain", "pat": "miura", "p": MIURA, "opt": {"scale": s, "sheet": sh, "tab": 8, "plates": pl, "holes": True}, "files": True}
            for s, sh, pl in ((1, "s2440", True), (1, "s3000", True), (0, "a3", True), (20, "a3", False), (1, "one", True), (10, "a4", True))]
    mr = random.Random(17)
    for i in range(24):
        p = {"n": mr.randint(2, 30), "m": mr.randint(2, 20), "a": round(mr.uniform(0.1, 0.5), 2), "b": round(mr.uniform(0.1, 0.5), 2),
             "gamma_deg": mr.randint(30, 80), "theta_max_deg": mr.randint(30, 88)}
        if i < 4:
            p = [dict(p, n=30, m=20, a=0.5, b=0.5, gamma_deg=80, theta_max_deg=88), dict(p, n=2, m=2, a=0.1, b=0.1, gamma_deg=30, theta_max_deg=30),
                 dict(MIURA, theta_max_deg=88), dict(p, n=30, m=2, a=0.1, b=0.5, gamma_deg=30, theta_max_deg=88)][i]
        out.append({"name": "extreme" if i < 4 else "random", "pat": "miura", "p": p,
                    "opt": {"scale": mr.choice([0, 1, 2, 5, 10, 20, 50]), "sheet": mr.choice(list(SHEETS)), "tab": 8,
                            "plates": mr.random() < 0.7, "holes": True}})
    return out


# ---------- Miura curtain: the tiles the Revit family places, laid flat (theta 0), seen from the room ----------
MIURA = {"n": 21, "m": 12, "a": 0.25, "b": 0.25, "gamma_deg": 45, "theta_max_deg": 85}


def mi_expected(p):
    C = revit_parts()[2]
    v = {"n": int(p["n"]), "m": int(p["m"]), "a": p["a"], "b": p["b"], "gamma": p["gamma_deg"], "thmax": p["theta_max_deg"],
         "theta": 0.0, "felt": 0.009, "wall": 6.0, "top": 2.94, "rail_off": 0.12}
    v = C.clamp(v, lambda msg: None)
    v["theta"] = 0.0
    parts = C.curtain_parts(v)
    pts = [q for f in parts["fabric"] for q in f]
    x0, z0 = max(q[0] for q in pts), min(q[2] for q in pts)
    flat = lambda q: (x0 - q[0], q[2] - z0)
    if any(abs(q[1]) > 1e-12 for q in pts):
        raise ValueError("the Revit fabric is not flat at fold angle 0")
    n2 = 2 * v["n"]
    tiles = [{"id": "%d-%d" % (k // n2 + 1, k % n2 + 1), "q": [flat(q) for q in quad]} for k, (quad, _n, _t) in enumerate(parts["tiles"])]
    G = core.build_miura(C.core_params(v), 0)
    gx, gz = max(q[0] for c in G["creases"] for q in c[:2]), min(q[2] for c in G["creases"] for q in c[:2])
    gflat = lambda q: (gx - q[0], q[2] - gz)       # the core sheet has no Revit offset (wall centre, felt top)
    creases = [(gflat(a), gflat(b), kd[0].upper()) for a, b, kd in G["creases"] if kd in ("mountain", "valley")]
    return tiles, creases, [[flat(q) for q in f] for f in parts["fabric"]], parts["gap_valley"]


def mi_check(r, p, opt):
    tiles, creases, facets, gv = mi_expected(p)
    raw = r["raw"]
    if raw[0]["id"] != "F" or (len(raw) > 1) != bool(opt["plates"]):
        return "pieces %s" % [q["id"] for q in raw]
    F = raw[0]
    area = sum(poly_area(f) for f in facets)
    if abs(abs(poly_area(F["cut"])) - area) > 1e-9:
        return "fabric outline area %.6f, the facets %.6f" % (abs(poly_area(F["cut"])), area)
    left = [l for l in F["lines"] if l["t"] in ("M", "V")]
    if len(left) != len(creases):
        return "fabric: %d creases, expected %d" % (len(left), len(creases))
    for a, b, t in creases:
        k = next((i for i, l in enumerate(left) if l["t"] == t and min(max(dist(a, l["p"]), dist(b, l["q"])), max(dist(a, l["q"]), dist(b, l["p"]))) < TOL), None)
        if k is None:
            return "fabric: a crease is missing or has the wrong mountain/valley"
        left.pop(k)
    want = {t["id"]: t["q"] for t in tiles}
    same = lambda q, w: len(q) == 4 and all(min(dist(x, y) for y in w) < TOL for x in q)
    guides = [l for l in F["lines"] if l["t"] == "G"]
    if len(guides) != 4 * len(tiles) or any(not any(dist(l["p"], y) < TOL for y in w) for l, w in zip(guides, [want[t["id"]] for t in tiles for _ in range(4)])):
        return "fabric: the tile guides are not where the Revit family puts the tiles"
    if [l["text"] for l in F["labels"]] != [t["id"] for t in tiles]:
        return "fabric: tile numbers"
    if opt["plates"]:
        seen = []
        for pc in raw[1:]:
            if pc["cut"] or len(pc["holes"]) != len(pc["labels"]):
                return "%s: a block is not a set of numbered tiles" % pc["id"]
            for q, l in zip(pc["holes"], pc["labels"]):
                if l["text"] not in want or not same(q, want[l["text"]]):
                    return "%s: tile %s differs from the Revit family's tile" % (pc["id"], l["text"])
                c = [sum(x[k] for x in q) / 4 for k in (0, 1)]
                if not inside(c, q) or dist(c, l["at"]) > TOL:
                    return "%s: number %s is not on its tile" % (pc["id"], l["text"])
                seen.append(l["text"])
        if sorted(seen) != sorted(want):
            return "felt: tiles missing or repeated"
    for t in tiles:
        if abs(poly_area(t["q"])) < 1e-6:
            return "tile %s has no area" % t["id"]
    if abs(r["gapV"] - gv * 1000) > 1e-6:
        return "valley gap %.4f mm, Revit %.4f mm" % (r["gapV"], gv * 1000)
    return None


# ---------- Kirigami: the sheet from the 3D facets of foldatlas_core.build_kirigami ----------
KIRI = {"n": 6, "m": 42, "w": 0.05, "l": 0.2, "theta_max_deg": 45}
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "05_models", "calc"))
import kirigami_louver as KL


def kiri_sheet(pc, p, lig, hole):
    """One sheet: outline, folds (place and mountain/valley from the flat core sheet), cuts that stop exactly at the
    ligaments (found where two strips of the TILTED core sheet share a corner), a wire hole in each ligament."""
    n, m, w, l = int(p["n"]), int(p["m"]), p["w"], p["l"]
    W = n * l
    f = lambda q: (n * l / 2 - q[0], q[2])                         # seen from outside (+Y): x mirrored
    box = [(0, 0), (W, 0), (W, m * w), (0, m * w)]
    if len(pc["cut"]) != 4 or any(dist(a, b) > TOL for a, b in zip(pc["cut"], box)):
        return "outline is not the %.3f x %.3f m sheet" % (W, m * w)
    flat = core.build_kirigami(p, 0)
    want = [(f(a), f(b), "M" if t == "mountain" else "V") for a, b, t in flat["creases"] if t in ("mountain", "valley")]
    got = [l_ for l_ in pc["lines"] if l_["t"] in ("M", "V")]
    if len(got) != len(want):
        return "fold count %d, expected %d" % (len(got), len(want))
    for a, b, t in want:
        if not any(g["t"] == t and min(max(dist(a, g["p"]), dist(b, g["q"])), max(dist(a, g["q"]), dist(b, g["p"]))) < TOL for g in got):
            return "a fold is missing or has the wrong mountain/valley"
    tilt = core.build_kirigami(p, 100)                             # theta > 0: ligaments are where strips still touch
    P = tilt["panels"]
    # panels of strip j, facet k: (A, B, C) and (A, C, D); A, D at fold k (bottom, top), B, C at fold k + 1
    top = lambda j, k: P[j * 2 * n + 2 * k + 1][2] if k < n else P[j * 2 * n + 2 * (n - 1)][2]
    bot = lambda j, k: P[j * 2 * n + 2 * k][0] if k < n else P[j * 2 * n + 2 * (n - 1)][1]
    holes = list(pc.get("holes") or [])
    for r in range(1, m):
        lg = [k for k in range(n + 1) if core.length(core.sub(top(r - 1, k), bot(r, k))) < 1e-9]
        if not lg:
            return "row %d has no ligament: the sheet falls apart" % r
        mids = sorted(W - lig / 2 if k == 0 else lig / 2 if k == n else (n - k) * l for k in lg)
        want_c, x = [], 0.0
        for c in mids:
            if c - lig / 2 > x + 1e-12:
                want_c.append((x, c - lig / 2))
            x = c + lig / 2
        if x < W - 1e-12:
            want_c.append((x, W))
        got_c = sorted((min(g["p"][0], g["q"][0]), max(g["p"][0], g["q"][0])) for g in pc["lines"]
                       if g["t"] == "C" and abs(g["p"][1] - r * w) < TOL and abs(g["q"][1] - r * w) < TOL)
        if len(got_c) != len(want_c) or any(abs(a - c) > TOL or abs(b - d) > TOL for (a, b), (c, d) in zip(got_c, want_c)):
            return "cuts on row %d do not stop at the ligaments" % r
        for c in mids:
            here = [h for h in holes if dist((sum(q[0] for q in h) / len(h), sum(q[1] for q in h) / len(h)), (c, r * w)) < TOL]
            if bool(hole) != (len(here) == 1):
                return "row %d: wire hole %s" % (r, "missing" if hole else "drawn although switched off")
            if hole and any(abs(dist(q, (c, r * w)) - hole / 2) > TOL for q in here[0]):
                return "row %d: wire hole is not %.1f mm across" % (r, hole * 1000)
            if hole and hole / 2 > lig / 2 - 1e-9:
                return "row %d: wire hole reaches a cut" % r
    if sum(1 for g in pc["lines"] if g["t"] == "C") != sum(1 for g in pc["lines"] if g["t"] == "C" and 0 < g["p"][1] < m * w):
        return "a cut lies on the sheet edge"
    if hole and len(holes) != sum(1 for r in range(1, m) for k in range(n + 1) if (r - 1 + k) % 2 == 0):
        return "%d wire holes, expected one per ligament" % len(holes)
    return None


# ---------- Kirigami shelf: the sheet from the creases of foldatlas_core.build_honeycomb ----------
import kirigami_shelf as KS
SHELF = dict(KS.P)


def hc_expected(p):
    """The whole flat sheet seen from face S, y up: lengths along a ribbon are measured on the folded 3D section
    (not a + b sums), the creases and their kinds come from build_honeycomb. Returns (W, folds, bonds, cuts, holes)."""
    F, N, d = int(p["F"]), int(p["N"]), p["d"]
    G = core.build_honeycomb(p, 50)
    rows, _h, _w = core.honeycomb_profile(p, G["phi"])
    pts, U = rows[0], [0.0]                                       # arc length along a ribbon: the same for every ribbon
    for s in range(1, len(pts)):
        U.append(U[-1] + math.hypot(pts[s][0] - pts[s - 1][0], pts[s][1] - pts[s - 1][1]))
    W = U[-1]
    folds, bonds, cuts = [], [], []
    # creases come in the order of build_honeycomb: per ribbon, the folds across, then the joint to the next ribbon
    k = 0
    cr = G["creases"]
    for i in range(N):
        n_pts = len(rows[i])
        for s in range(n_pts):
            a, b, kind = cr[k]; k += 1
            assert abs(a[0] - rows[i][s][0]) < 1e-9 and abs(a[2] - rows[i][s][1]) < 1e-9
            if kind in ("mountain", "valley"):
                folds.append(((W - U[s], i * d), (W - U[s], (i + 1) * d), "M" if kind == "mountain" else "V"))
        for joint in ((i + 1) if i + 1 < N else None, (i - 1) if i > 0 else None):
            if joint is not None and joint < i:
                continue
            for s in range(n_pts - 1):
                a, b, kind = cr[k]; k += 1
                if joint is None:
                    continue
                seg = ((W - U[s], (i + 1) * d), (W - U[s + 1], (i + 1) * d))
                if kind.endswith("_bond"):
                    bonds.append((seg[0], seg[1], "M" if kind.startswith("mountain") else "V", i, s))
                else:
                    cuts.append((i, s))
    assert k == len(cr)
    return W, U, folds, bonds, cuts


def hc_check(r, p, opt):
    F, N, a, d = int(p["F"]), int(p["N"]), p["a"], p["d"]
    k = 1000.0 / r["scale"]
    W, U, folds, bonds, cuts = hc_expected(p)
    hole = KS.RIVET_HOLE if opt.get("holes") and KS.RIVET_HOLE >= 1 / k - 1e-12 else 0
    Nr = r["Nr"]
    if r["Nc"] != 1 or len(r["raw"]) != Nr:
        return "pieces %d, expected Nr = %d" % (len(r["raw"]), Nr)
    bounds = [round(j * N / Nr) for j in range(Nr + 1)]
    if any(bounds[j + 1] <= bounds[j] for j in range(Nr)):
        return "an empty piece"
    offs = [o for o in [x * KS.RIVET_PITCH for x in range(0, 100)] if o <= d / 2 - KS.RIVET_EDGE + 1e-9]
    es = sorted(set([d / 2 - o for o in offs] + [d / 2 + o for o in offs]))
    total_slits = 0
    for j, pc in enumerate(r["raw"]):
        i0, i1 = bounds[j], bounds[j + 1]
        want_id = chr(65 + j) if Nr > 1 else "S"
        if pc["id"] != want_id:
            return "piece %s, expected %s" % (pc["id"], want_id)
        box = [(0, i0 * d), (W, i0 * d), (W, i1 * d), (0, i1 * d)]
        if len(pc["cut"]) != 4 or any(dist(x, y) > TOL for x, y in zip(pc["cut"], box)):
            return "%s: outline is not ribbons %d-%d" % (pc["id"], i0, i1 - 1)
        mine = lambda y0, y1: i0 * d - TOL <= min(y0, y1) and max(y0, y1) <= i1 * d + TOL
        got = [l for l in pc["lines"]]
        want_f = [f for f in folds if mine(f[0][1], f[1][1])]
        want_b = [b for b in bonds if i0 <= b[3] and b[3] + 1 < i1]
        same = lambda g, x, y, t: g["t"] == t and min(max(dist(x, g["p"]), dist(y, g["q"])), max(dist(x, g["q"]), dist(y, g["p"]))) < TOL
        for x, y, t in want_f:
            if not any(same(g, x, y, t) for g in got):
                return "%s: a fold across a ribbon is missing or has the wrong mountain/valley" % pc["id"]
        for x, y, t, _i, _s in want_b:
            if not any(same(g, x, y, t) for g in got):
                return "%s: a 180 deg fold is missing or has the wrong mountain/valley" % pc["id"]
        if sum(1 for g in got if g["t"] in ("M", "V")) != len(want_f) + len(want_b):
            return "%s: %d folds, expected %d" % (pc["id"], sum(1 for g in got if g["t"] in ("M", "V")), len(want_f) + len(want_b))
        # slits: on every joint inside the piece, the cut segments of the core joined into runs between the bonds
        for i in range(i0, i1 - 1):
            segs = sorted(s for ii, s in cuts if ii == i)
            runs, s0, prev = [], None, None
            for s in segs:
                if s0 is None or s != prev + 1:
                    if s0 is not None:
                        runs.append((s0, prev + 1))
                    s0 = s
                prev = s
            if s0 is not None:
                runs.append((s0, prev + 1))
            want_c = sorted((W - U[e], W - U[b0]) for b0, e in runs)
            got_c = sorted((min(g["p"][0], g["q"][0]), max(g["p"][0], g["q"][0])) for g in got
                           if g["t"] == "C" and abs(g["p"][1] - (i + 1) * d) < TOL and abs(g["q"][1] - (i + 1) * d) < TOL)
            if len(got_c) != len(want_c) or any(abs(x - z) > TOL or abs(y - w) > TOL for (x, y), (z, w) in zip(got_c, want_c)):
                return "%s: slits between ribbons %d and %d do not stop at the 180 deg folds" % (pc["id"], i, i + 1)
            total_slits += len(want_c)
        if any(g["t"] == "C" and not (i0 * d + TOL < g["p"][1] < i1 * d - TOL) for g in got):
            return "%s: a slit lies on the piece edge" % pc["id"]
        # rivet holes: both layers of every double wall, mirrored about the 180 deg fold (or the cut between pieces)
        holes = list(pc.get("holes") or [])
        want_h = []
        if hole:
            for (x0, y0), (x1, y1), t, i, s in bonds:
                xa, xb = sorted((x0, x1))
                cols = [xa + KS.RIVET_END, xb - KS.RIVET_END] if a >= 2 * KS.RIVET_END + 0.04 else [(xa + xb) / 2]
                for x in cols:
                    for e in es:
                        if i0 <= i < i1:
                            want_h.append((x, y0 - e))
                        if i0 <= i + 1 < i1:
                            want_h.append((x, y0 + e))
        if len(holes) != len(want_h):
            return "%s: %d rivet holes, expected %d" % (pc["id"], len(holes), len(want_h))
        for c in want_h:
            here = [h for h in holes if dist((sum(q[0] for q in h) / len(h), sum(q[1] for q in h) / len(h)), c) < TOL]
            if len(here) != 1 or any(abs(dist(q, c) - hole / 2) > TOL for q in here[0]):
                return "%s: rivet hole at %.3f, %.3f missing or not %.1f mm" % (pc["id"], c[0], c[1], hole * 1000)
            if not (i0 * d + hole / 2 < c[1] < i1 * d - hole / 2):
                return "%s: a rivet hole reaches the piece edge" % pc["id"]
            for g in got:
                if g["t"] == "C" and seg_dist(c, g["p"], g["q"]) < hole / 2 + 1e-9:
                    return "%s: a rivet hole reaches a slit" % pc["id"]
    if r["slits"] != total_slits:
        return "the plan counts %d slits, the pieces have %d" % (r["slits"], total_slits)
    return None


def check_kirigami(c, r):
    p, k = c["p"], 1000.0 / r["scale"]
    lig = min(max(KL.LIGAMENT, 1.5 / k), 0.5 * p["l"])
    hole = KL.CABLE_HOLE if c["opt"].get("holes") and KL.CABLE_HOLE >= 1 / k - 1e-12 else 0
    ids = ["S"] + (["D"] if c["opt"]["plates"] and p["m"] > KL.DOOR_PANEL_M else [])
    if [q["id"] for q in r["raw"]] != ids:
        return "pieces %s, expected %s" % ([q["id"] for q in r["raw"]], ids)
    if r["Nc"] != 1 or r["Nr"] != 1:
        return "the sheet was split"
    for pc in r["raw"]:
        err = kiri_sheet(pc, dict(p, m=p["m"] if pc["id"] == "S" else KL.DOOR_PANEL_M), lig, hole)
        if err:
            return pc["id"] + ": " + err
    return None


HARNESS = """<!doctype html><meta charset="utf-8"><pre id="out">running</pre><script>
%s
const CASES=%s;
const b64=u=>{let s='';for(const x of u)s+=String.fromCharCode(x);return btoa(s)};
const res=CASES.map(c=>{try{const t0=performance.now(), r=cutPlan(c.pat,c.p,c.opt), ms=performance.now()-t0;
  if(!r.ok) return {...r,ms};
  const k=1000/r.scale, HC=c.pat==='honeycomb', KI=c.pat==='kirigami'||HC, pl=c.opt.plates&&c.pat!=='yoshimura'&&!HC;
  const MI=c.pat==='miura', o={...r,ms,minTab:isFinite(r.minTab)?r.minTab:null,flat:MI?[]:cutPieces(c.pat,c.p,1,1,0,0,false),bare:MI?[]:cutPieces(c.pat,c.p,r.Nc,r.Nr,0,KI?1/k:0,pl,false),
    raw:cutPieces(c.pat,c.p,r.Nc,r.Nr,KI?0:c.opt.tab/k,1/k,pl,c.opt.holes)};
  o.svg=r.pages.slice(0,2).map(cutSVG); o.dxf=r.pages.slice(0,2).map(cutDXF);
  if(c.files) o.zip=b64(cutZip([...r.pages.map((g,i)=>['sheet_'+(i+1)+'.dxf',cutDXF(g)]),...r.pages.map((g,i)=>['sheet_'+(i+1)+'.svg',cutSVG(g)]),['readme.txt','\\ufeff한글 확인']]));
  return o}catch(e){return {error:'js: '+e.stack}}});
document.getElementById('out').textContent=btoa(unescape(encodeURIComponent(JSON.stringify(res))));
</script>"""


def run_js(html, cs):
    m = [re.search(r"/\* %s:start.*?\*/(.*?)/\* %s:end \*/" % (k, k), html, re.S) for k in ("GEOMETRY:kresling", "GEOMETRY:honeycomb", "GEOMETRY:miura", "CUTTING")]
    assert all(m), "markers not found"
    dom, err = dump_dom(browser(), HARNESS % ("".join(x.group(1) for x in m), json.dumps(cs)), timeout=240)
    mm = re.search(r'<pre id="out">(.*?)</pre>', dom, re.S)
    assert mm and mm.group(1) != "running", "browser gave no result: " + err[-500:]
    return json.loads(base64.b64decode(mm.group(1)).decode("utf-8"))


# ---------- the expected flat sheet, from the folded 3D panels ----------
def unfold(pat, p):
    """Lay the folded panels flat, outside face up. Returns {edge: type}, area, panel count. Edge keys are corner pairs."""
    if pat == "kresling":
        G = core.build_kresling(p, 0)
        G = dict(G, panels=[tuple((q[0], q[1], -q[2]) for q in f[:3]) for f in G["panels"]])   # as built: check_geometry.py compares this with Revit
    else:
        G = core.build_partition({"n": p["n"], "m": p["m"], "a": p["a"], "alpha_deg": p["alpha"]}, 120, 1)
    tris = [tuple(tuple(v) for v in f[:3]) for f in G["panels"]]
    key = lambda v: tuple(round(x, 7) for x in v)
    sign = lambda t: core.normal(*t)
    if pat == "kresling":
        c0 = [sum(v[i] for v in tris[0]) / 3 for i in range(3)]
        seed, up = 0, (c0[0], c0[1], 0)
        n = p["n"]
        # the tube is cut open along the side creases at i = 0 of every layer (the left edge of the first panels)
        cut = set()
        for q in range(p["layers"]):
            cut.add(frozenset((key(tris[q * 2 * n][0]), key(tris[q * 2 * n + 1][2]))))
    else:
        seed = max(range(len(tris)), key=lambda i: abs(sign(tris[i])[1]) if abs(sum(v[0] for v in tris[i])) < p["a"] else 0)
        up, cut = (0, 1, 0), set()
    if sum(a * b for a, b in zip(sign(tris[seed]), up)) < 0:
        tris[seed] = (tris[seed][0], tris[seed][2], tris[seed][1])
    edges = {}
    for i, t in enumerate(tris):
        for k in range(3):
            edges.setdefault(frozenset((key(t[k]), key(t[(k + 1) % 3]))), []).append(i)
    d = core.length(core.sub(tris[seed][1], tris[seed][0]))

    def third(P, Q, t3, a, b, c):      # place c on the left of P->Q
        u = core.sub(b, a); w = core.sub(c, a); L = core.length(u)
        x = sum(i * j for i, j in zip(u, w)) / L; y = core.length(core.cross(u, w)) / L
        ux, uy = (Q[0] - P[0]) / L, (Q[1] - P[1]) / L
        return (P[0] + x * ux - y * uy, P[1] + x * uy + y * ux)

    t = tris[seed]
    flat = {seed: [(0.0, 0.0), (d, 0.0), None]}
    flat[seed][2] = third(flat[seed][0], flat[seed][1], t, *t)
    todo, out = [seed], {}
    while todo:
        i = todo.pop()
        t = tris[i]
        for k in range(3):
            a, b = t[k], t[(k + 1) % 3]
            e = frozenset((key(a), key(b)))
            fa, fb = flat[i][k], flat[i][(k + 1) % 3]
            other = [j for j in edges[e] if j != i]
            if e in cut or not other:
                out[(i, k)] = (fa, fb, "B"); continue
            j = other[0]
            c = next(v for v in tris[j] if key(v) not in e)
            bend = sum(x * y for x, y in zip(core.sub(c, a), core.normal(*t)))     # below the panel seen from outside = mountain
            out[(i, k)] = (fa, fb, "M" if bend < 0 else "V")
            if j not in flat:
                tris[j] = (b, a, c)
                flat[j] = [fb, fa, third(fb, fa, tris[j], b, a, c)]
                todo.append(j)
    area = sum(core.length(core.cross(core.sub(t[1], t[0]), core.sub(t[2], t[0]))) / 2 for t in tris)
    return list(out.values()), area, len(flat), len(tris)


def dist(p, q):
    return math.hypot(p[0] - q[0], p[1] - q[1])


def match_flat(pat, p, web):
    """Compare the web's one-piece sheet with the unfolded one: a rotation and a shift are allowed, a mirror is not."""
    exp, area, nf, nt = unfold(pat, p)
    if nf != nt:
        return "only %d of %d panels could be laid flat" % (nf, nt)
    ex = [(a, b, t) for a, b, t in exp if t != "B"]
    web_l = [(l["p"], l["q"], l["t"]) for l in web["lines"]]
    # shared edges were met from both sides
    uniq = []
    grid = {}
    for a, b, t in ex:
        m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        g = (round(m[0], 5), round(m[1], 5))
        near = [u for dx in (-1e-5, 0, 1e-5) for dy in (-1e-5, 0, 1e-5) for u in grid.get((round(g[0] + dx, 5), round(g[1] + dy, 5)), [])]
        hit = [u for u in near if dist(u[3], m) < TOL]
        if hit:
            if hit[0][2] != t:
                return "a crease changes type from the other side"
            continue
        u = (a, b, t, m)
        uniq.append(u); grid.setdefault(g, []).append(u)
    if len(uniq) != len(web_l):
        return "crease count %d, expected %d" % (len(web_l), len(uniq))
    cx = lambda L, i: sum(x[0][i] + x[1][i] for x in L) / (2 * len(L))
    ce, cw = (cx(uniq, 0), cx(uniq, 1)), (cx(web_l, 0), cx(web_l, 1))
    far = max(uniq, key=lambda u: dist(u[3], ce))
    best = None
    for l in web_l:
        m = ((l[0][0] + l[1][0]) / 2, (l[0][1] + l[1][1]) / 2)
        if l[2] != far[2] or abs(dist(m, cw) - dist(far[3], ce)) > 1e-5 or abs(dist(l[0], l[1]) - dist(far[0], far[1])) > 1e-5:
            continue
        rot = math.atan2(m[1] - cw[1], m[0] - cw[0]) - math.atan2(far[3][1] - ce[1], far[3][0] - ce[0])
        c, s = math.cos(rot), math.sin(rot)
        f = lambda q: (cw[0] + c * (q[0] - ce[0]) - s * (q[1] - ce[1]), cw[1] + s * (q[0] - ce[0]) + c * (q[1] - ce[1]))
        used, worst, wrong = set(), 0.0, 0
        for a, b, ty, _ in uniq:
            A, B = f(a), f(b)
            k, e = min(((k, min(max(dist(A, w[0]), dist(B, w[1])), max(dist(A, w[1]), dist(B, w[0])))) for k, w in enumerate(web_l)), key=lambda z: z[1])
            worst = max(worst, e); used.add(k); wrong += web_l[k][2] != ty
        score = (worst > 1e-5, wrong, worst, len(web_l) - len(used))
        best = score if best is None else min(best, score)
    if best is None:
        return "no way to lay the two sheets over each other"
    if best[2] > TOL or best[1] or best[3]:
        return "crease off by %.1e m, %d wrong mountain/valley, %d unmatched" % (best[2], best[1], best[3])
    poly = abs(poly_area(web["cut"]))
    if abs(poly - area) > 1e-6 * area:
        return "area %.6f, expected %.6f" % (poly, area)
    return None


# ---------- outlines and sheets ----------
def poly_area(q):
    return sum(q[i - 1][0] * q[i][1] - q[i][0] * q[i - 1][1] for i in range(len(q))) / 2


def crosses(a, b, c, d, eps):
    o = lambda p, q, r: ((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])) / max(dist(p, q), 1e-12)
    s1, s2, s3, s4 = o(a, b, c), o(a, b, d), o(c, d, a), o(c, d, b)
    return min(abs(s1), abs(s2), abs(s3), abs(s4)) > eps and s1 * s2 < 0 and s3 * s4 < 0


def seg_dist(q, a, b):
    L = dist(a, b) ** 2
    t = max(0, min(1, ((q[0] - a[0]) * (b[0] - a[0]) + (q[1] - a[1]) * (b[1] - a[1])) / L)) if L else 0
    return dist(q, (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))


def check_outlines(c, r):
    flat = r["flat"][0]
    size = max(abs(v) for q in flat["cut"] for v in q)
    eps = 1e-9 * max(1, size)
    if c["pat"] == "kresling":                          # the tube repeats: the panels past the last column are the first ones
        d = core.kresling_design(c["p"])
        a = d["n"] * d["a"]
        folds = [([l["p"][0] + k * a, l["p"][1]], [l["q"][0] + k * a, l["q"][1]]) for l in flat["lines"] for k in (0, 1)]
    else:
        folds = [(l["p"], l["q"]) for l in flat["lines"]]
    tabs = 0
    for pc, bare in zip(r["raw"], r["bare"]):
        q = pc["cut"]; N = len(q); E = [(q[i], q[(i + 1) % N]) for i in range(N)]
        if poly_area(q) == 0 or any(dist(*e) < 1e-9 for e in E):
            return "%s: outline has an empty edge" % pc["id"]
        for i in range(N):
            for j in range(i + 2, N):
                if (j + 1) % N != i and crosses(*E[i], *E[j], eps):
                    return "%s: outline crosses itself" % pc["id"]
        if pc.get("plate"):
            side = dist(q[0], q[1])
            if c["pat"] == "kresling" and abs(side - d["a"]) > TOL:
                return "%s: plate side %.6f, tube edge %.6f" % (pc["id"], side, d["a"])
            continue
        box = (min(x[0] for x in q), max(x[0] for x in q), min(x[1] for x in q), max(x[1] for x in q))
        # cut lines that are not on the bare outline are tab edges: they must not cross a crease of the full sheet
        B = [(bare["cut"][i - 1], bare["cut"][i]) for i in range(len(bare["cut"]))]
        near = [f for f in folds if max(f[0][0], f[1][0]) > box[0] and min(f[0][0], f[1][0]) < box[1]
                and max(f[0][1], f[1][1]) > box[2] and min(f[0][1], f[1][1]) < box[3]]
        for e in E:
            mid = [(e[0][0] + e[1][0]) / 2, (e[0][1] + e[1][1]) / 2]
            if min(seg_dist(mid, *b) for b in B) < 1e-9 * max(1, size):
                continue
            tabs += 1
            if any(crosses(*e, *f, eps) for f in near):
                return "%s: a glue tab crosses a crease" % pc["id"]
        for l in pc["lines"]:                           # every crease and tab root stays on its own piece
            for t in (0.25, 0.75):
                pt = [l["p"][i] + (l["q"][i] - l["p"][i]) * t for i in (0, 1)]
                if not inside(pt, q) and min(seg_dist(pt, *e) for e in E) > 1e-7:
                    return "%s: a crease leaves the piece" % pc["id"]
    if c["opt"]["tab"] and (c["pat"] == "kresling" or r["Nc"] * r["Nr"] > 1) and not tabs:
        return "no glue tabs found"
    a0 = abs(poly_area(flat["cut"])); a1 = sum(abs(poly_area(b["cut"])) for b in r["bare"] if not b.get("plate"))
    if abs(a0 - a1) > 1e-6 * a0:
        return "piece areas add up to %.6f, sheet is %.6f" % (a1, a0)
    return None


def inside(pt, q):
    hit = False
    for i in range(len(q)):
        a, b = q[i - 1], q[i]
        if (a[1] > pt[1]) != (b[1] > pt[1]) and pt[0] < a[0] + (b[0] - a[0]) * (pt[1] - a[1]) / (b[1] - a[1]):
            hit = not hit
    return hit


def check_pages(c, r):
    sheet = SHEETS[c["opt"]["sheet"]]
    k = 1000.0 / r["scale"]
    ids = [pc["id"] for pg in r["pages"] for pc in pg["pieces"]]
    if sorted(ids) != sorted(x["id"] for x in r["raw"]) or len(set(ids)) != len(ids):
        return "pieces missing or repeated on the sheets"
    raw = {x["id"]: x for x in r["raw"]}
    for pg in r["pages"]:
        if sheet and (pg["w"], pg["h"]) != sheet and not (pg.get("roll") and all(pc.get("fabric") for pc in pg["pieces"])):
            return "sheet size %s x %s" % (pg["w"], pg["h"])
        boxes = []
        for pc in pg["pieces"]:
            allq = pc["cut"] + [q for h in (pc.get("holes") or []) for q in h]
            xs, ys = [q[0] for q in allq], [q[1] for q in allq]
            b = (min(xs), min(ys), max(xs), max(ys))
            if b[0] < MARGIN - 1e-4 or b[1] < MARGIN - 1e-4 or b[2] > pg["w"] - MARGIN + 1e-4 or b[3] > pg["h"] - MARGIN + 1e-4:
                return "%s leaves the margins" % pc["id"]
            for o in boxes:
                if b[0] < o[2] + GAP - 1e-4 and o[0] < b[2] + GAP - 1e-4 and b[1] < o[3] + GAP - 1e-4 and o[1] < b[3] + GAP - 1e-4:
                    return "%s is closer than %d mm to another piece" % (pc["id"], GAP)
            boxes.append(b)
            ar = lambda x: poly_area(x["cut"]) + sum(poly_area(h) for h in (x.get("holes") or []))
            if abs(ar(pc) - k * k * ar(raw[pc["id"]])) > 1e-6 * abs(ar(pc)):
                return "%s changed size or was mirrored on the sheet" % pc["id"]
            for a, b2 in zip(pc["lines"], raw[pc["id"]]["lines"]):
                if abs(dist(a["p"], a["q"]) - k * dist(b2["p"], b2["q"])) > 1e-6:
                    return "%s: crease length changed on the sheet" % pc["id"]
    return None


def read_dxf(txt):
    raw = txt.split("\r\n")
    if raw[-1] == "":
        raw.pop()
    assert len(raw) % 2 == 0, "odd number of DXF lines"
    txt.encode("ascii")
    pairs = [(int(raw[i]), raw[i + 1]) for i in range(0, len(raw), 2)]
    assert pairs[-1] == (0, "EOF") and (1, "AC1009") in pairs
    assert sum(p == (0, "SECTION") for p in pairs) == sum(p == (0, "ENDSEC") for p in pairs) == 3
    assert sum(p == (0, "TABLE") for p in pairs) == sum(p == (0, "ENDTAB") for p in pairs) == 2
    ents, cur = [], None
    for code, v in pairs[pairs.index((2, "ENTITIES")) + 1:]:
        if code == 0:
            cur = {"type": v}; ents.append(cur)
        else:
            cur[code] = v
    layers = [pairs[i + 1][1] for i, p in enumerate(pairs) if p == (0, "LAYER")]
    cuts, lines, texts, poly = [], [], 0, None
    for e in ents:
        if e["type"] == "POLYLINE":
            assert e[70] == "1" and e[66] == "1"; poly = []
        elif e["type"] == "VERTEX":
            poly.append((float(e[10]), float(e[20])))
        elif e["type"] == "SEQEND":
            cuts.append(poly); poly = None
        elif e["type"] == "LINE":
            lines.append((e[8], (float(e[10]), float(e[20])), (float(e[11]), float(e[21]))))
        elif e["type"] == "TEXT":
            texts += 1
        if 8 in e:
            assert e[8] in layers, "unknown layer " + e[8]
    return cuts, lines, texts


def read_svg(txt):
    root = ET.fromstring(txt)
    w, h = float(root.get("width")[:-2]), float(root.get("height")[:-2])
    assert root.get("width").endswith("mm") and [float(x) for x in root.get("viewBox").split()] == [0, 0, w, h]
    cuts, lines, texts = [], [], 0
    for g in root:
        for e in g:
            tag = e.tag.split("}")[1]
            if tag == "path":
                cuts.append([(float(a), h - float(b)) for a, b in (q.split() for q in e.get("d")[1:-1].split("L"))])
            elif tag == "line":
                lines.append((g.get("id"), (float(e.get("x1")), h - float(e.get("y1"))), (float(e.get("x2")), h - float(e.get("y2")))))
            else:
                texts += 1
    return cuts, lines, texts


def check_files(r):
    name = {"M": "MOUNTAIN", "V": "VALLEY", "G": "GUIDE", "C": "CUT"}
    for pg, svg, dxf in zip(r["pages"], r["svg"], r["dxf"]):
        want_c = [c for p in pg["pieces"] for c in [p["cut"]] + (p.get("holes") or []) if c]
        want_l = [(name[l["t"]], l["p"], l["q"]) for p in pg["pieces"] for l in p["lines"]]
        for label, (cuts, lines, texts) in (("svg", read_svg(svg)), ("dxf", read_dxf(dxf))):
            if texts != 1 + sum(len(p["labels"]) for p in pg["pieces"]):
                return label + ": wrong number of labels"
            if [len(x) for x in cuts] != [len(x) for x in want_c] or any(dist(p, q) > FTOL for x, y in zip(cuts, want_c) for p, q in zip(x, y)):
                return label + ": cut lines differ from the plan"
            bar = 50 if pg["w"] >= 90 else 10
            if not any(l[0] == "GUIDE" and abs(dist(l[1], l[2]) - bar) < FTOL for l in lines):
                return label + ": the scale bar is missing"
            if len(lines) != len(want_l) + 3:
                return label + ": wrong number of lines"
            a, b = sorted(lines, key=str), sorted([(x[0], tuple(x[1]), tuple(x[2])) for x in want_l], key=str)
            left = list(a)
            for w in b:
                k = next((i for i, l in enumerate(left) if l[0] == w[0] and dist(l[1], w[1]) < FTOL and dist(l[2], w[2]) < FTOL), None)
                if k is None:
                    return label + ": a fold line differs from the plan"
                left.pop(k)
    if r.get("zip"):
        z = zipfile.ZipFile(io.BytesIO(base64.b64decode(r["zip"])))
        if z.testzip() or len(z.namelist()) != 2 * len(r["pages"]) + 1 or "한글 확인" not in z.read("readme.txt").decode("utf-8-sig"):
            return "zip is damaged"
        if z.read("sheet_1.dxf").decode("ascii") != r["dxf"][0] or z.read("sheet_1.svg").decode("utf-8") != r["svg"][0]:
            return "zip holds different files"
    return None


def run(html_path=os.path.join(HERE, "index.html"), out=None):
    if not browser():
        print("check_cutting: no Edge or Chrome found, skipped"); return True
    cs = cases()
    res = run_js(open(html_path, encoding="utf-8").read(), cs)
    bad = refused = checked = 0
    slow = 0.0
    for c, r in zip(cs, res):
        slow = max(slow, r.get("ms", 0))
        what = "%s %s %s" % (c["name"], c["p"], c["opt"])
        if not r.get("ok"):
            if r.get("error") not in ("shape", "small") or (c["name"] not in ("extreme", "random") and r.get("error") == "shape"):
                bad += 1; print("  FAILED", what, r.get("error"))
            elif r["error"] == "shape":
                d = core.kresling_design(c["p"])
                if d["h1"] > d["h0"] + 1e-3 and d["phi0"] > 0:
                    bad += 1; print("  FAILED (refused a valid shape)", what)
            refused += 1
            continue
        checked += 1
        if c["pat"] == "honeycomb":
            err = hc_check(r, c["p"], c["opt"]) or check_pages(c, r)
        elif c["pat"] == "miura":
            err = mi_check(r, c["p"], c["opt"]) or check_pages(c, r)
        elif c["pat"] == "kirigami":
            err = check_kirigami(c, r) or check_pages(c, r)
        else:
            err = match_flat(c["pat"], c["p"], r["flat"][0]) or check_outlines(c, r) or check_pages(c, r)
        if not err:
            try:
                err = check_files(r)
            except Exception as e:
                err = "file could not be read: %r" % e
        if err:
            bad += 1; print("  FAILED", what, "->", err)
        elif c.get("files"):
            print("  %-12s 1:%-3d %-5s tab %2d  %2d piece(s) on %2d sheet(s)  narrowest tab %s  ok" % (
                c["name"], r["scale"], c["opt"]["sheet"], c["opt"]["tab"], r["pieces"], len(r["pages"]),
                "%.1f mm" % r["minTab"] if r["minTab"] else "none"))
            if out:
                os.makedirs(out, exist_ok=True)
                base = os.path.join(out, "%s_1to%d_%s" % (c["name"].replace(" ", "_"), r["scale"], c["opt"]["sheet"]))
                for ext in ("svg", "dxf"):
                    with open(base + "." + ext, "w", encoding="utf-8", newline="") as f:
                        f.write(r[ext][0])
    print("check_cutting: %d plans checked, %d refused with a message, slowest %.0f ms, %s" % (checked, refused, slow, "all ok" if not bad else "%d FAILED" % bad))
    return not bad


if __name__ == "__main__":
    sys.exit(0 if run(out=sys.argv[1] if len(sys.argv) > 1 else None) else 1)
