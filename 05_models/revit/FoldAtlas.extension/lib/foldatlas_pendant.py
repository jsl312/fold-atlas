# -*- coding: utf-8 -*-
"""Fold Atlas - Revit family builder for the Kresling pendant.

A Kresling tube hung by its top ring. Each layer rests either open or closed, so the lamp has
Layers + 1 lengths; Closed Layers picks one. Layers close from the top ring downward (the upper
layers are scored deeper so they give first).
The family origin is on the floor under the lamp, so placing it on a level puts the top ring at
Top Height above that level.

  Updates immediately inside Revit (native)
    Skin Thickness, Skin Material, Ring Material, Wire Material, Show Wires
  Updates when you press FoldAtlas > Update Family
    Closed Layers, Sides, Radius, Layers, Open Twist, Closed Layer Height, Top Height, Ceiling Height
  Calculated (read them, do not edit)
    Length, Lowest Point, Open Length, Closed Length, Open Layer Height, Wire Length

Geometry: foldatlas_core.build_kresling (the same code as the web page and Blender).
The skin is drawn at least 1 mm thick: Revit does not make thinner solids reliably (the real sheet is 0.35 mm).
"""
from __future__ import division
import math

from pyrevit import DB

import foldatlas_core as core
import foldatlas_family as fam

FT = fam.FT
PREFIX = "FoldAtlas Pendant"
SOURCE = "Fold Atlas / kresling / pendant"
RING = (0.015, 0.003)                  # aluminium flat bar: height, thickness
PLATE_T = 0.003                        # top plate
HOUSING = (0.075, 0.045)               # LED housing radius, depth below the top ring
WIRE_R = 0.00075                       # 1.5 mm stainless wire
GRIPPER = (0.004, 0.028, 0.09)         # radius, length, distance above the top ring
CUP = (0.06, 0.025)                    # ceiling cup radius, depth
WIRES = 3
FIRST = "bottom"                       # build bottom = top ring of the lamp, so the upper layers close first
MIN_SKIN = 0.001

REBUILD = "Change, then press FoldAtlas > Update Family."
PARAMS = [
    ("Closed Layers", "int", "Geometry", False, "How many layers are folded shut, counted from the top ring (0 = longest). " + REBUILD),
    ("Sides", "int", "Geometry", False, "Sides of the polygon (5 to 10). " + REBUILD),
    ("Radius", "length", "Geometry", False, "Circumradius of the rings. " + REBUILD),
    ("Layers", "int", "Geometry", False, "Number of layers (1 to 6). " + REBUILD),
    ("Open Twist", "angle", "Geometry", False, "Twist of one open layer (5 to 40 degrees). The closed twist is 180 - 360/Sides - this. " + REBUILD),
    ("Closed Layer Height", "length", "Geometry", False, "Height of one closed layer. " + REBUILD),
    ("Top Height", "length", "Geometry", False, "Height of the top ring above the level. " + REBUILD),
    ("Ceiling Height", "length", "Geometry", False, "Height of the ceiling cups above the level. " + REBUILD),
    ("Skin Thickness", "length", "Geometry", False, "Drawn thickness of the sheet (1 mm or more). Updates immediately."),
    ("Length", "length", "Geometry", False, "Calculated length at the chosen Closed Layers. Do not edit."),
    ("Lowest Point", "length", "Geometry", False, "Calculated height of the bottom ring above the level. Do not edit."),
    ("Open Length", "length", "Geometry", False, "Calculated length with every layer open. Do not edit."),
    ("Closed Length", "length", "Geometry", False, "Calculated length with every layer closed. Do not edit."),
    ("Open Layer Height", "length", "Geometry", False, "Calculated height of one open layer. Do not edit."),
    ("Wire Length", "length", "Geometry", False, "Calculated, from the ceiling to the top ring. Do not edit."),
    ("Skin Material", "material", "Materials", False, "Translucent PP skin. Updates immediately."),
    ("Ring Material", "material", "Materials", False, "Rings, top plate and LED housing. Updates immediately."),
    ("Wire Material", "material", "Materials", False, "Wires, grippers and ceiling cups. Updates immediately."),
    ("Show Wires", "yesno", "Visibility", True, "Show the wires, grippers and ceiling cups."),
    ("Fold Atlas Source", "text", "IdentityData", False, "Made by the Fold Atlas pyRevit buttons."),
]


# ---------- values ----------
def values_from_json(P):
    p, s, b = P["params"], P.get("state", {}), P.get("build", {})
    L = int(p["layers"])
    closed = s.get("closed_layers")
    if closed is None:
        closed = int(round(float(s.get("fold_percent", 0)) / 100.0 * L))
    return {
        "n": int(p["n"]), "R": float(p["R"]), "layers": L, "phi1": float(p["phi1_deg"]), "h0": float(p["h0"]),
        "closed": int(closed), "top": float(b.get("top_height", 3.0)), "ceiling": float(b.get("ceiling_height", 4.5)),
        "skin": float(b.get("skin_thickness", MIN_SKIN)),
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
        "closed": p("Closed Layers").AsInteger(), "top": p("Top Height").AsDouble() / FT,
        "ceiling": p("Ceiling Height").AsDouble() / FT, "skin": p("Skin Thickness").AsDouble() / FT,
    }


def clamp(v, log):
    out = dict(v)
    out["n"] = max(5, min(10, int(out["n"])))
    out["R"] = max(0.1, min(1.0, out["R"]))
    out["layers"] = max(1, min(6, int(out["layers"])))
    out["phi1"] = max(5.0, min(40.0, out["phi1"]))
    out["h0"] = max(0.02, min(0.3, out["h0"]))
    out["closed"] = max(0, min(out["layers"], int(out["closed"])))
    out["skin"] = max(MIN_SKIN, min(0.02, out["skin"]))
    out["top"] = max(1.0, min(30.0, out["top"]))
    out["ceiling"] = max(out["top"] + 0.05, min(40.0, out["ceiling"]))
    for k in sorted(v):
        if abs(float(v[k]) - float(out[k])) > 1e-9:
            log("note: %s was out of range and changed from %s to %s" % (k, v[k], out[k]))
    return out


def core_params(v):
    return {"n": v["n"], "R": v["R"], "layers": v["layers"], "phi1_deg": v["phi1"], "h0": v["h0"]}


# ---------- pure geometry (no Revit; tested outside Revit) ----------
def pendant_parts(v):
    """Everything the family draws, in metres, world coordinates with the level at z = 0.

    Returns dict:
      G        build_kresling result
      panels   list of (triangle points, outward unit normal)
      rings    list of (outer polygon, inner polygon, z bottom) for the Layers + 1 rings
      plate    polygon at the top ring, z bottom
      housing  (centre, radius, depth) going down from the top ring
      wires    list of (bottom point, length); grippers list of (centre, radius, length); cups list of (centre, radius, depth)
    """
    P = core_params(v)
    L = v["layers"]
    G = core.build_kresling(P, 100.0 * v["closed"] / L, FIRST)
    d = G["design"]
    n, R, top = d["n"], d["R"], v["top"]
    z, th = [0.0], [0.0]
    for l in range(L):
        h, ph = core.kresling_layer_state(d, G["layer_f"][l])
        z.append(z[-1] + h)
        th.append(th[-1] + ph)

    def W(q):                                  # pendant pose: build bottom ring = top ring of the lamp
        return (q[0], q[1], top - q[2])

    panels = []
    for p0, p1, p2, _l in G["panels"]:
        a, b, c = W(p0), W(p1), W(p2)
        u = [b[i] - a[i] for i in range(3)]
        w = [c[i] - a[i] for i in range(3)]
        nrm = core.cross(u, w)
        ln = math.sqrt(sum(x * x for x in nrm))
        nrm = [x / ln for x in nrm]
        cx, cy = (a[0] + b[0] + c[0]) / 3.0, (a[1] + b[1] + c[1]) / 3.0
        if nrm[0] * cx + nrm[1] * cy < 0:      # make it point away from the axis
            nrm = [-x for x in nrm]
        panels.append(([a, b, c], nrm))

    rh, rt = RING
    inset = rt / math.cos(math.pi / n)         # inner polygon RING thickness inside the outer one
    rings = []
    for k in range(L + 1):
        zk = top - z[k]
        outer = [(R * math.cos(2 * math.pi * i / n + th[k]), R * math.sin(2 * math.pi * i / n + th[k])) for i in range(n)]
        inner = [((R - inset) * math.cos(2 * math.pi * i / n + th[k]), (R - inset) * math.sin(2 * math.pi * i / n + th[k])) for i in range(n)]
        zb = zk - rh / 2 if 0 < k < L else (zk - rh if k == 0 else zk)    # top ring hangs below the plate, bottom ring sits above the edge
        rings.append((outer, inner, zb))
    plate = ([((R - inset) * math.cos(2 * math.pi * i / n), (R - inset) * math.sin(2 * math.pi * i / n)) for i in range(n)], top)
    housing = ((0.0, 0.0, top), HOUSING[0], HOUSING[1])
    wires, grippers, cups = [], [], []
    for j in range(WIRES):
        i = int(round(j * n / float(WIRES))) % n
        r = R - inset * 1.5
        x, y = r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)
        bottom = (x, y, top + PLATE_T)
        wires.append((bottom, v["ceiling"] - bottom[2]))
        grippers.append(((x, y, top + PLATE_T + GRIPPER[2]), GRIPPER[0], GRIPPER[1]))
    cups.append(((0.0, 0.0, v["ceiling"] - CUP[1]), CUP[0], CUP[1]))
    return {"G": G, "panels": panels, "rings": rings, "plate": plate, "housing": housing,
            "wires": wires, "grippers": grippers, "cups": cups}


def derived(G, v):
    hs = G["heights"]
    return {"length": G["height"], "lowest": v["top"] - G["height"], "open": hs[0], "closed": hs[-1],
            "h1": G["design"]["h1"], "wire": v["ceiling"] - v["top"] - PLATE_T}


# ---------- Revit ----------
def _xyz(p):
    return DB.XYZ(p[0] * FT, p[1] * FT, p[2] * FT)


def _loop(pts):
    loop = DB.CurveArray()
    for i in range(len(pts)):
        loop.Append(DB.Line.CreateBound(pts[i], pts[(i + 1) % len(pts)]))
    return loop


def _flat_extrusion(fdoc, loops, z, depth):
    """Horizontal sketch at height z (m), extruded up by depth (m). loops: list of 2D point lists."""
    plane = DB.Plane.CreateByNormalAndOrigin(DB.XYZ(0, 0, 1), DB.XYZ(0, 0, z * FT))
    sketch = DB.SketchPlane.Create(fdoc, plane)
    profile = DB.CurveArrArray()
    for pts in loops:
        profile.Append(_loop([DB.XYZ(x * FT, y * FT, z * FT) for x, y in pts]))
    return fdoc.FamilyCreate.NewExtrusion(True, profile, sketch, depth * FT)


def _cylinder(fdoc, centre, radius, depth):
    """Vertical cylinder from centre (m) upward by depth (m)."""
    axis = DB.XYZ(0, 0, 1)
    plane = DB.Plane.CreateByNormalAndOrigin(axis, _xyz(centre))
    sketch = DB.SketchPlane.Create(fdoc, plane)
    loop = DB.CurveArray()
    loop.Append(DB.Arc.Create(plane, radius * FT, 0.0, math.pi))
    loop.Append(DB.Arc.Create(plane, radius * FT, math.pi, 2.0 * math.pi))
    profile = DB.CurveArrArray()
    profile.Append(loop)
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

    parts = pendant_parts(v)
    G = parts["G"]
    D = derived(G, v)

    fm.Set(fp["Closed Layers"], int(v["closed"]))
    fm.Set(fp["Sides"], int(v["n"]))
    fm.Set(fp["Radius"], v["R"] * FT)
    fm.Set(fp["Layers"], int(v["layers"]))
    fm.Set(fp["Open Twist"], math.radians(v["phi1"]))
    fm.Set(fp["Closed Layer Height"], v["h0"] * FT)
    fm.Set(fp["Top Height"], v["top"] * FT)
    fm.Set(fp["Ceiling Height"], v["ceiling"] * FT)
    fm.Set(fp["Skin Thickness"], v["skin"] * FT)
    fm.Set(fp["Length"], D["length"] * FT)
    fm.Set(fp["Lowest Point"], D["lowest"] * FT)
    fm.Set(fp["Open Length"], D["open"] * FT)
    fm.Set(fp["Closed Length"], D["closed"] * FT)
    fm.Set(fp["Open Layer Height"], D["h1"] * FT)
    fm.Set(fp["Wire Length"], D["wire"] * FT)
    fm.Set(fp["Fold Atlas Source"], SOURCE)
    for pname, mname, rgb in (("Skin Material", "FoldAtlas PP Sheet Translucent", (238, 233, 220)),
                              ("Ring Material", "FoldAtlas Aluminium", (190, 192, 195)),
                              ("Wire Material", "FoldAtlas Stainless Wire", (160, 162, 165))):
        mid = fam.get_material(fdoc, mname, rgb)
        if pname in created:
            fm.Set(fp[pname], mid)
    if "Show Wires" in created:
        fm.Set(fp["Show Wires"], 1)
    try:                                       # translucent skin in shaded views
        for mat in DB.FilteredElementCollector(fdoc).OfClass(DB.Material):
            if mat.Name == "FoldAtlas PP Sheet Translucent":
                mat.Transparency = 35
    except Exception:
        pass

    BIP = DB.BuiltInParameter
    made, failed, first_error = 0, 0, None

    def note(err, what):
        if first_error is None:
            return "%s: %s" % (what, err)
        return first_error

    for pts, nrm in parts["panels"]:
        try:
            ext = fam._extrude(fdoc, [_xyz(p) for p in pts], DB.XYZ(nrm[0], nrm[1], nrm[2]), v["skin"] * FT)
            fam._bind(fm, ext, BIP.EXTRUSION_END_PARAM, fp["Skin Thickness"])
            fam._bind(fm, ext, BIP.MATERIAL_ID_PARAM, fp["Skin Material"])
            made += 1
        except Exception as err:
            failed += 1
            first_error = note(err, "panel")

    metal = [(lambda r=r: _flat_extrusion(fdoc, [r[0], r[1]], r[2], RING[0])) for r in parts["rings"]]
    poly, ztop = parts["plate"]
    metal.append(lambda: _flat_extrusion(fdoc, [poly], ztop, PLATE_T))
    (hx, hy, hz), hr, hd = parts["housing"]
    metal.append(lambda: _cylinder(fdoc, (hx, hy, hz - hd), hr, hd))
    for make in metal:
        try:
            ext = make()
            fam._bind(fm, ext, BIP.MATERIAL_ID_PARAM, fp["Ring Material"])
            made += 1
        except Exception as err:
            failed += 1
            first_error = note(err, "ring / plate")

    hanging = [(b, WIRE_R, ln) for b, ln in parts["wires"]] + parts["grippers"] + parts["cups"]
    for centre, radius, depth in hanging:
        try:
            ext = _cylinder(fdoc, centre, radius, depth)
            fam._bind(fm, ext, BIP.MATERIAL_ID_PARAM, fp["Wire Material"])
            fam._bind(fm, ext, BIP.IS_VISIBLE_PARAM, fp["Show Wires"])
            made += 1
        except Exception as err:
            failed += 1
            first_error = note(err, "wire")

    d = G["design"]
    log("sides %d, radius %.3f m, layers %d, open twist %.1f deg, closed layer %.3f m, closed layers %d"
        % (v["n"], v["R"], v["layers"], v["phi1"], v["h0"], v["closed"]))
    log("panel sides a %.4f  b %.4f  c %.4f m; open layer %.4f m; closed twist %.2f deg"
        % (d["a"], d["b"], d["c"], d["h1"], math.degrees(d["phi0"])))
    log("length %.4f m (open %.4f, closed %.4f); top %.3f m, lowest %.4f m; wires %d x %.3f m"
        % (D["length"], D["open"], D["closed"], v["top"], D["lowest"], WIRES, D["wire"]))
    log("solids made: %d, failed: %d" % (made, failed))
    if first_error:
        log("first error: %s" % first_error)
    return G, made, failed


def summary(G, v, made, failed, family_name):
    D = derived(G, v)
    lines = [family_name,
             "%d of %d layers closed" % (v["closed"], v["layers"]),
             "Length %.3f m (open %.3f, closed %.3f)" % (D["length"], D["open"], D["closed"]),
             "Top ring %.2f m, lowest point %.2f m above the level" % (v["top"], D["lowest"]),
             "%d wires, %.2f m each" % (WIRES, D["wire"]),
             "Solids: %d" % made]
    if failed:
        lines.append("%d solids could not be made (see last_run.log)" % failed)
    lines.append("")
    lines.append("Skin Thickness, materials and Show Wires update immediately.")
    lines.append("For Closed Layers and the other sizes: change them in Type Properties,")
    lines.append("then press FoldAtlas > Update Family.")
    return "\n".join(lines)
