# -*- coding: utf-8 -*-
"""Fold Atlas - Revit family builder for the Kresling stool table.

A Kresling tube standing on a steel base disc, with a plywood top. Each layer rests either open or
closed, so the piece has Layers + 1 heights: all closed is a stool, all open a high table.
Open Layers picks one. Layers open from the top down, so the closed layers stay at the floor.
A steel core of three nested tubes carries the load; the skin gives the shape and the click at each stop.
The family origin is on the floor at the centre of the base disc.

  Updates immediately inside Revit (native)
    Skin Thickness, Skin Material, Wood Material, Steel Material, Felt Material, Show Core
  Updates when you press FoldAtlas > Update Family
    Open Layers, Sides, Radius, Layers, Open Twist, Closed Layer Height
  Calculated (read them, do not edit)
    Height, Use, Lowest Height, Highest Height, Open Layer Height, Core Clearance

Geometry: foldatlas_core.build_kresling (the same code as the web page and Blender).
The skin is drawn at least 1 mm thick (the real PP sheet is 1.0 mm).
"""
from __future__ import division
import math

from pyrevit import DB

import foldatlas_core as core
import foldatlas_family as fam

FT = 1.0 / 0.3048
PREFIX = "FoldAtlas Stool"
SOURCE = "Fold Atlas / kresling / stool table"
BASE_T, TOP_T = 0.015, 0.025          # floor to the bottom ring; top plate with felt
DISC_T = 0.012                        # steel base disc
TOP_K, BASE_K = 1.10, 1.25            # top plate and base disc radius / ring radius
RING = (0.030, 0.012)                 # plywood ring: radial width, thickness
RING_PROUD = 1.012                    # the ring edge stands 2-3 mm proud of the skin
FELT_T = 0.003
CORE = [(0.038, 0.003), (0.031, 0.0025), (0.025, 0.003)]   # outer diameter, wall
SEGMENT = 0.41
MIN_SKIN = 0.001
USES = ["Stool", "Side table", "Display plinth", "High table"]

REBUILD = "Change, then press FoldAtlas > Update Family."
PARAMS = [
    ("Open Layers", "int", "Geometry", False, "How many layers are open, counted from the top (0 = stool, Layers = high table). " + REBUILD),
    ("Sides", "int", "Geometry", False, "Sides of the polygon (5 to 10). " + REBUILD),
    ("Radius", "length", "Geometry", False, "Circumradius of the rings. " + REBUILD),
    ("Layers", "int", "Geometry", False, "Number of layers (1 to 5). " + REBUILD),
    ("Open Twist", "angle", "Geometry", False, "Twist of one open layer (5 to 40 degrees). " + REBUILD),
    ("Closed Layer Height", "length", "Geometry", False, "Height of one closed layer. " + REBUILD),
    ("Skin Thickness", "length", "Geometry", False, "Drawn thickness of the sheet (1 mm or more). Updates immediately."),
    ("Height", "length", "Geometry", False, "Calculated height of the top surface at the chosen Open Layers. Do not edit."),
    ("Lowest Height", "length", "Geometry", False, "Calculated height with every layer closed (stool). Do not edit."),
    ("Highest Height", "length", "Geometry", False, "Calculated height with every layer open. Do not edit."),
    ("Open Layer Height", "length", "Geometry", False, "Calculated height of one open layer. Do not edit."),
    ("Core Clearance", "length", "Geometry", False, "Calculated gap between the core and the skin while folding. Below zero the core does not fit. Do not edit."),
    ("Use", "text", "IdentityData", False, "Calculated use at this height. Do not edit."),
    ("Skin Material", "material", "Materials", False, "PP skin. Updates immediately."),
    ("Wood Material", "material", "Materials", False, "Birch plywood rings and top. Updates immediately."),
    ("Steel Material", "material", "Materials", False, "Base disc and core. Updates immediately."),
    ("Felt Material", "material", "Materials", False, "Felt face of the top. Updates immediately."),
    ("Show Core", "yesno", "Visibility", True, "Show the steel core inside the skin."),
    ("Fold Atlas Source", "text", "IdentityData", False, "Made by the Fold Atlas pyRevit buttons."),
]


# ---------- values ----------
def values_from_json(P):
    p, s, b = P["params"], P.get("state", {}), P.get("build", {})
    L = int(p["layers"])
    closed = s.get("closed_layers")
    if closed is None:
        closed = int(round(float(s.get("fold_percent", 100)) / 100.0 * L))
    return {
        "n": int(p["n"]), "R": float(p["R"]), "layers": L, "phi1": float(p["phi1_deg"]), "h0": float(p["h0"]),
        "open": L - int(closed), "skin": float(b.get("skin_thickness", MIN_SKIN)),
    }


def values_from_symbol(symbol):
    def p(name):
        prm = symbol.LookupParameter(name)
        if prm is None:
            raise ValueError("this family type has no '%s' parameter" % name)
        return prm
    return {
        "n": p("Sides").AsInteger(), "R": p("Radius").AsDouble() / FT, "layers": p("Layers").AsInteger(),
        "phi1": math.degrees(p("Open Twist").AsDouble()), "h0": p("Closed Layer Height").AsDouble() / FT,
        "open": p("Open Layers").AsInteger(), "skin": p("Skin Thickness").AsDouble() / FT,
    }


def clamp(v, log):
    out = dict(v)
    out["n"] = max(5, min(10, int(out["n"])))
    out["R"] = max(0.1, min(0.4, out["R"]))
    out["layers"] = max(1, min(5, int(out["layers"])))
    out["phi1"] = max(5.0, min(40.0, out["phi1"]))
    out["h0"] = max(0.02, min(0.3, out["h0"]))
    out["open"] = max(0, min(out["layers"], int(out["open"])))
    out["skin"] = max(MIN_SKIN, min(0.02, out["skin"]))
    for k in sorted(v):
        if abs(float(v[k]) - float(out[k])) > 1e-9:
            log("note: %s was out of range and changed from %s to %s" % (k, v[k], out[k]))
    return out


def core_params(v):
    return {"n": v["n"], "R": v["R"], "layers": v["layers"], "phi1_deg": v["phi1"], "h0": v["h0"]}


def use_name(v):
    L, k = v["layers"], v["open"]
    if L == 3:
        return USES[k]
    if k == 0:
        return USES[0]
    if k == L:
        return USES[3]
    return "Table"


# ---------- pure geometry (no Revit; tested outside Revit) ----------
def _seg_axis(p, q):
    dx, dy = q[0] - p[0], q[1] - p[1]
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, -(p[0] * dx + p[1] * dy) / L2))
    return math.hypot(p[0] + t * dx, p[1] + t * dy)


def _tri_axis(a, b, c):
    def side(p, q):
        return p[0] * q[1] - p[1] * q[0]
    s = (side(a, b), side(b, c), side(c, a))
    if min(s) >= 0 or max(s) <= 0:
        return 0.0
    return min(_seg_axis(a, b), _seg_axis(b, c), _seg_axis(c, a))


def core_clearance(v):
    """Smallest gap between the outer core tube and the skin over the whole fold (m)."""
    P = core_params(v)
    near = min(min(_tri_axis(p0, p1, p2) for p0, p1, p2, _ in core.build_kresling(P, f)["panels"])
               for f in range(0, 101, 2))
    return near - CORE[0][0] / 2 - v["skin"]


def stool_parts(v):
    """Everything the family draws, in metres, with the floor at z = 0 and the axis at x = y = 0.

    Returns dict:
      G       build_kresling result
      panels  list of (triangle points, outward unit normal)
      rings   list of (outer polygon, inner polygon, z bottom) for the Layers + 1 rings
      top     (polygon, z bottom, thickness); felt (polygon, z bottom, thickness)
      base    (radius, thickness)
      tubes   list of (outer radius, inner radius, z bottom, length)
      height  height of the top surface
    """
    L, n = v["layers"], v["n"]
    G = core.build_kresling(core_params(v), 100.0 * (L - v["open"]) / L)
    d = G["design"]
    R = d["R"]
    z, th = [0.0], [0.0]
    for l in range(L):
        h, ph = core.kresling_layer_state(d, G["layer_f"][l])
        z.append(z[-1] + h)
        th.append(th[-1] + ph)
    H = z[-1]
    ztop = BASE_T + H

    def W(q):                                   # stool pose: build bottom ring = top ring of the stool
        return (q[0], q[1], ztop - q[2])

    panels = []
    for p0, p1, p2, _l in G["panels"]:
        a, b, c = W(p0), W(p1), W(p2)
        u = [b[i] - a[i] for i in range(3)]
        w = [c[i] - a[i] for i in range(3)]
        nrm = core.cross(u, w)
        ln = math.sqrt(sum(x * x for x in nrm))
        nrm = [x / ln for x in nrm]
        cx, cy = (a[0] + b[0] + c[0]) / 3.0, (a[1] + b[1] + c[1]) / 3.0
        if nrm[0] * cx + nrm[1] * cy < 0:       # away from the axis
            nrm = [-x for x in nrm]
        panels.append(([a, b, c], nrm))

    rw, rt = RING
    s_in = 1.0 - rw / R
    rings = []
    for k in range(L + 1):
        zk = ztop - z[k]
        ang = [2 * math.pi * i / n + th[k] for i in range(n)]
        outer = [(R * RING_PROUD * math.cos(a), R * RING_PROUD * math.sin(a)) for a in ang]
        inner = [(R * s_in * math.cos(a), R * s_in * math.sin(a)) for a in ang]
        if k == 0:
            zb = ztop - rt                      # under the top plate
        elif k == L:
            zb = DISC_T                         # on the base disc
        else:
            zb = zk - rt / 2
        rings.append((outer, inner, zb))

    top_poly = [(R * TOP_K * math.cos(2 * math.pi * i / n), R * TOP_K * math.sin(2 * math.pi * i / n)) for i in range(n)]
    top = (top_poly, ztop, TOP_T - FELT_T)
    felt = ([(x * 0.985, y * 0.985) for x, y in top_poly], ztop + TOP_T - FELT_T, FELT_T)
    base = (R * BASE_K, DISC_T)

    lo, hi = DISC_T, ztop
    span = hi - lo
    mid = (lo + hi) / 2
    tubes = []
    for (dd, t), (z0, z1) in zip(CORE, [(lo, lo + min(SEGMENT, span)),
                                         (max(lo, mid - SEGMENT / 2), min(hi, mid + SEGMENT / 2)),
                                         (max(lo, hi - SEGMENT), hi)]):
        tubes.append((dd / 2, dd / 2 - t, z0, z1 - z0))
    return {"G": G, "panels": panels, "rings": rings, "top": top, "felt": felt, "base": base,
            "tubes": tubes, "height": ztop + TOP_T}


def derived(G, v):
    hs = G["heights"]
    return {"height": BASE_T + G["height"] + TOP_T, "lowest": BASE_T + hs[-1] + TOP_T,
            "highest": BASE_T + hs[0] + TOP_T, "h1": G["design"]["h1"]}


# ---------- Revit ----------
def _xyz(p):
    return DB.XYZ(p[0] * FT, p[1] * FT, p[2] * FT)


def _loop(pts):
    loop = DB.CurveArray()
    for i in range(len(pts)):
        loop.Append(DB.Line.CreateBound(pts[i], pts[(i + 1) % len(pts)]))
    return loop


def _circle(plane, r):
    loop = DB.CurveArray()
    loop.Append(DB.Arc.Create(plane, r * FT, 0.0, math.pi))
    loop.Append(DB.Arc.Create(plane, r * FT, math.pi, 2.0 * math.pi))
    return loop


def _flat_extrusion(fdoc, loops, z, depth):
    """Horizontal sketch at height z (m), extruded up by depth (m). loops: list of 2D point lists."""
    plane = DB.Plane.CreateByNormalAndOrigin(DB.XYZ(0, 0, 1), DB.XYZ(0, 0, z * FT))
    sketch = DB.SketchPlane.Create(fdoc, plane)
    profile = DB.CurveArrArray()
    for pts in loops:
        profile.Append(_loop([DB.XYZ(x * FT, y * FT, z * FT) for x, y in pts]))
    return fdoc.FamilyCreate.NewExtrusion(True, profile, sketch, depth * FT)


def _round_extrusion(fdoc, radii, z, depth):
    """Disc (one radius) or tube (outer, inner) on the axis, from z (m) up by depth (m)."""
    plane = DB.Plane.CreateByNormalAndOrigin(DB.XYZ(0, 0, 1), DB.XYZ(0, 0, z * FT))
    sketch = DB.SketchPlane.Create(fdoc, plane)
    profile = DB.CurveArrArray()
    for r in radii:
        profile.Append(_circle(plane, r))
    return fdoc.FamilyCreate.NewExtrusion(True, profile, sketch, depth * FT)


def build_geometry(fdoc, v, log, type_name=None):
    """Rebuild every solid of the family from the values v. Call inside a transaction on fdoc."""
    fm = fdoc.FamilyManager
    fp, created = fam.ensure_params(fdoc, log, PARAMS)
    if type_name:
        for ft in fm.Types:
            if ft.Name == type_name:
                fm.CurrentType = ft
                break

    old = [e.Id for e in DB.FilteredElementCollector(fdoc).OfClass(DB.GenericForm)]
    for eid in old:
        fdoc.Delete(eid)
    if old:
        log("removed %d old solids" % len(old))

    parts = stool_parts(v)
    G = parts["G"]
    D = derived(G, v)
    gap = core_clearance(v)

    fm.Set(fp["Open Layers"], int(v["open"]))
    fm.Set(fp["Sides"], int(v["n"]))
    fm.Set(fp["Radius"], v["R"] * FT)
    fm.Set(fp["Layers"], int(v["layers"]))
    fm.Set(fp["Open Twist"], math.radians(v["phi1"]))
    fm.Set(fp["Closed Layer Height"], v["h0"] * FT)
    fm.Set(fp["Skin Thickness"], v["skin"] * FT)
    fm.Set(fp["Height"], D["height"] * FT)
    fm.Set(fp["Lowest Height"], D["lowest"] * FT)
    fm.Set(fp["Highest Height"], D["highest"] * FT)
    fm.Set(fp["Open Layer Height"], D["h1"] * FT)
    fm.Set(fp["Core Clearance"], gap * FT)
    fm.Set(fp["Use"], use_name(v))
    fm.Set(fp["Fold Atlas Source"], SOURCE)
    for pname, mname, rgb in (("Skin Material", "FoldAtlas PP Sheet", (232, 224, 208)),
                              ("Wood Material", "FoldAtlas Birch Plywood", (196, 160, 112)),
                              ("Steel Material", "FoldAtlas Steel", (40, 41, 43)),
                              ("Felt Material", "FoldAtlas Felt Grey", (60, 60, 60))):
        mid = fam.get_material(fdoc, mname, rgb)
        if pname in created:
            fm.Set(fp[pname], mid)
    if "Show Core" in created:
        fm.Set(fp["Show Core"], 1)

    BIP = DB.BuiltInParameter
    made, failed, first_error = [0], [0], [None]

    def make(builder, mat, what, show=None, thick=None):
        try:
            ext = builder()
            fam._bind(fm, ext, BIP.MATERIAL_ID_PARAM, fp[mat])
            if thick:
                fam._bind(fm, ext, BIP.EXTRUSION_END_PARAM, fp[thick])
            if show:
                fam._bind(fm, ext, BIP.IS_VISIBLE_PARAM, fp[show])
            made[0] += 1
        except Exception as err:
            failed[0] += 1
            if first_error[0] is None:
                first_error[0] = "%s: %s" % (what, err)

    for pts, nrm in parts["panels"]:
        make(lambda pts=pts, nrm=nrm: fam._extrude(fdoc, [_xyz(p) for p in pts], DB.XYZ(nrm[0], nrm[1], nrm[2]), v["skin"] * FT),
             "Skin Material", "panel", thick="Skin Thickness")
    for outer, inner, zb in parts["rings"]:
        make(lambda o=outer, i=inner, z=zb: _flat_extrusion(fdoc, [o, i], z, RING[1]), "Wood Material", "ring")
    poly, zb, t = parts["top"]
    make(lambda: _flat_extrusion(fdoc, [poly], zb, t), "Wood Material", "top")
    fpoly, fz, ftk = parts["felt"]
    make(lambda: _flat_extrusion(fdoc, [fpoly], fz, ftk), "Felt Material", "felt")
    br, bt = parts["base"]
    make(lambda: _round_extrusion(fdoc, [br], 0.0, bt), "Steel Material", "base")
    for ro, ri, z0, ln in parts["tubes"]:
        make(lambda ro=ro, ri=ri, z0=z0, ln=ln: _round_extrusion(fdoc, [ro, ri], z0, ln), "Steel Material", "core", show="Show Core")

    d = G["design"]
    log("sides %d, radius %.3f m, layers %d, open twist %.1f deg, closed layer %.4f m, open layers %d"
        % (v["n"], v["R"], v["layers"], v["phi1"], v["h0"], v["open"]))
    log("panel sides a %.4f  b %.4f  c %.4f m; open layer %.4f m; closed twist %.2f deg"
        % (d["a"], d["b"], d["c"], d["h1"], math.degrees(d["phi0"])))
    log("height %.4f m (%s); lowest %.4f, highest %.4f; core clearance %.1f mm"
        % (D["height"], use_name(v), D["lowest"], D["highest"], gap * 1000))
    log("solids made: %d, failed: %d" % (made[0], failed[0]))
    if first_error[0]:
        log("first error: %s" % first_error[0])
    if gap < 0:
        log("warning: the core does not fit inside the folding skin")
    return G, made[0], failed[0]


def summary(G, v, made, failed, family_name):
    D = derived(G, v)
    gap = core_clearance(v)
    lines = [family_name,
             "%d of %d layers open: %s" % (v["open"], v["layers"], use_name(v)),
             "Height %.3f m (stool %.3f, high table %.3f)" % (D["height"], D["lowest"], D["highest"]),
             "Core clearance %.1f mm" % (gap * 1000),
             "Solids: %d" % made]
    if gap < 0:
        lines.append("Warning: the core does not fit inside the folding skin. Use a larger Radius or Open Twist.")
    if failed:
        lines.append("%d solids could not be made (see last_run.log)" % failed)
    lines.append("")
    lines.append("Skin Thickness, materials and Show Core update immediately.")
    lines.append("For Open Layers and the other sizes: change them in Type Properties,")
    lines.append("then press FoldAtlas > Update Family.")
    return "\n".join(lines)
