# -*- coding: utf-8 -*-
"""Fold Atlas - Revit family builder for the Yoshimura ceiling canopy.

Same sheet as the partition, hung from the ceiling by its two long edges and bulging down like a
sail (see foldatlas_core.canopy_*). The weight folds it until the grooves close, so the groove width
sets the arch angle. The family origin is on the floor under the middle of the sheet, so placing it
on a level puts the two edges at Edge Height above that level.

  Updates immediately inside Revit (native)
    Thickness, Panel Material, Wire Material, Show Wires
  Updates when you press FoldAtlas > Update Family
    Arch Angle, Modules, Rows, Module Width, Panel Base Angle, Pieces, Edge Height, Ceiling Height
  Calculated (read them, do not edit)
    Span, Length, Depth, Lowest Point, Wire Length

The hidden parts (aluminium T-plates inside the felt, magnets along the seam) are not modelled.
"""
from __future__ import division
import math

from pyrevit import DB

import foldatlas_core as core
import foldatlas_family as fam

FT = fam.FT
PREFIX = "FoldAtlas Canopy"
SOURCE = "Fold Atlas / yoshimura / canopy"
WIRE_R = 0.00075                       # 1.5 mm stainless wire
GRIPPER = (0.0045, 0.032, 0.12)        # radius, length, distance above the felt
ANCHOR = (0.022, 0.006)                # ceiling anchor radius, thickness
ARCH_MAX = 120.0                       # the grooves close here

REBUILD = "Change, then press FoldAtlas > Update Family."
PARAMS = [
    ("Arch Angle", "angle", "Geometry", False, "Arch angle at which the grooves close; the weight folds the sheet to here. 90 to 120 degrees. " + REBUILD),
    ("Modules", "int", "Geometry", False, "Modules across the span. " + REBUILD),
    ("Rows", "int", "Geometry", False, "Rows of panels along the length. " + REBUILD),
    ("Module Width", "length", "Geometry", False, "Width of one module on the flat sheet. " + REBUILD),
    ("Panel Base Angle", "angle", "Geometry", False, "Base angle of the triangular panels (20 to 55 degrees). " + REBUILD),
    ("Pieces", "int", "Geometry", False, "Equal pieces, split along the length. 2 splits at the lowest line. " + REBUILD),
    ("Edge Height", "length", "Geometry", False, "Height of the two hung edges above the level. " + REBUILD),
    ("Ceiling Height", "length", "Geometry", False, "Height of the wire anchors above the level. " + REBUILD),
    ("Thickness", "length", "Geometry", False, "Felt thickness. Updates immediately."),
    ("Span", "length", "Geometry", False, "Calculated width across the arch. Do not edit."),
    ("Length", "length", "Geometry", False, "Calculated length along the edges. Do not edit."),
    ("Depth", "length", "Geometry", False, "Calculated drop from the edges to the lowest line. Do not edit."),
    ("Lowest Point", "length", "Geometry", False, "Calculated height of the lowest line above the level. Do not edit."),
    ("Wire Length", "length", "Geometry", False, "Calculated, from the ceiling anchors to the edges. Do not edit."),
    ("Panel Material", "material", "Materials", False, "Felt panels. Updates immediately."),
    ("Wire Material", "material", "Materials", False, "Wires, grippers and ceiling anchors. Updates immediately."),
    ("Show Wires", "yesno", "Visibility", True, "Show the wires, grippers and ceiling anchors."),
    ("Fold Atlas Source", "text", "IdentityData", False, "Made by the Fold Atlas pyRevit buttons."),
]


# ---------- values ----------
def values_from_json(P):
    build = P.get("build", {})
    return {
        "n": int(P["params"]["n"]), "m": int(P["params"]["m"]), "a": float(P["params"]["a"]),
        "alpha": float(P["params"]["alpha_deg"]), "arch": float(P["state"]["arch_deg"]),
        "pieces": int(build.get("pieces", 2)), "thickness": float(build.get("thickness", 0.009)),
        "edge": float(build.get("edge_height", 4.15)), "ceiling": float(build.get("ceiling_height", 4.5)),
    }


def values_from_symbol(symbol):
    def p(name):
        prm = symbol.LookupParameter(name)
        if prm is None:
            raise ValueError("this family type has no '%s' parameter" % name)
        return prm
    return {
        "n": p("Modules").AsInteger(), "m": p("Rows").AsInteger(), "a": p("Module Width").AsDouble() / FT,
        "alpha": math.degrees(p("Panel Base Angle").AsDouble()), "arch": math.degrees(p("Arch Angle").AsDouble()),
        "pieces": p("Pieces").AsInteger(), "thickness": p("Thickness").AsDouble() / FT,
        "edge": p("Edge Height").AsDouble() / FT, "ceiling": p("Ceiling Height").AsDouble() / FT,
    }


def clamp(v, log):
    out = dict(v)
    out["arch"] = max(30.0, min(ARCH_MAX, out["arch"]))
    out["alpha"] = max(20.0, min(55.0, out["alpha"]))
    out["n"] = max(2, min(24, 2 * int(round(int(out["n"]) / 2.0))))      # even, so the ridge is a crease line
    out["m"] = max(2, min(24, 2 * int(round(int(out["m"]) / 2.0))))
    out["a"] = max(0.1, min(5.0, out["a"]))
    out["pieces"] = max(1, min(out["n"], int(out["pieces"])))
    out["thickness"] = max(0.002, min(0.1, out["thickness"]))
    out["edge"] = max(1.0, min(30.0, out["edge"]))
    out["ceiling"] = max(out["edge"] + 0.05, min(40.0, out["ceiling"]))
    for k in sorted(v):
        if abs(float(v[k]) - float(out[k])) > 1e-9:
            log("note: %s was out of range and changed from %s to %s" % (k, v[k], out[k]))
    return out


def derived(G, v):
    hangers = core.canopy_hangers(G, {"m": v["m"]}, v["thickness"], v["edge"])
    return {
        "hangers": hangers,
        "lowest": v["edge"] - G["depth"],
        "wire": v["ceiling"] - hangers[0][1][2],
    }


# ---------- geometry ----------
def _xyz(p):
    return DB.XYZ(p[0] * FT, p[1] * FT, p[2] * FT)


def _cylinder(fdoc, centre, axis, radius, depth):
    """Extrusion of a circle (two half arcs) from centre along axis. Lengths in metres."""
    plane = DB.Plane.CreateByNormalAndOrigin(axis, centre)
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

    G = core.build_partition({"n": v["n"], "m": v["m"], "a": v["a"], "alpha_deg": v["alpha"]}, v["arch"], v["pieces"])
    D = derived(G, v)

    fm.Set(fp["Arch Angle"], math.radians(v["arch"]))
    fm.Set(fp["Modules"], int(v["n"]))
    fm.Set(fp["Rows"], int(v["m"]))
    fm.Set(fp["Module Width"], v["a"] * FT)
    fm.Set(fp["Panel Base Angle"], math.radians(v["alpha"]))
    fm.Set(fp["Pieces"], int(v["pieces"]))
    fm.Set(fp["Edge Height"], v["edge"] * FT)
    fm.Set(fp["Ceiling Height"], v["ceiling"] * FT)
    fm.Set(fp["Thickness"], v["thickness"] * FT)
    fm.Set(fp["Span"], G["span"] * FT)
    fm.Set(fp["Length"], G["height"] * FT)
    fm.Set(fp["Depth"], G["depth"] * FT)
    fm.Set(fp["Lowest Point"], D["lowest"] * FT)
    fm.Set(fp["Wire Length"], D["wire"] * FT)
    fm.Set(fp["Fold Atlas Source"], SOURCE)
    for pname, mname, rgb in (("Panel Material", "FoldAtlas PET Felt 9mm", (36, 110, 148)),
                              ("Wire Material", "FoldAtlas Stainless Wire", (160, 162, 165))):
        mid = fam.get_material(fdoc, mname, rgb)
        if pname in created:
            fm.Set(fp[pname], mid)
    if "Show Wires" in created:
        fm.Set(fp["Show Wires"], 1)

    BIP = DB.BuiltInParameter
    made, failed, first_error = 0, 0, None
    for n, pts, _pc in core.canopy_frames(G, v["thickness"], v["edge"]):
        try:
            ext = fam._extrude(fdoc, [_xyz(p) for p in pts], DB.XYZ(n[0], n[1], n[2]), v["thickness"] * FT)
            fam._bind(fm, ext, BIP.EXTRUSION_END_PARAM, fp["Thickness"])
            fam._bind(fm, ext, BIP.MATERIAL_ID_PARAM, fp["Panel Material"])
            made += 1
        except Exception as err:
            failed += 1
            if first_error is None:
                first_error = "panel: %s" % err

    up = DB.XYZ(0, 0, 1)
    gr, gl, gd = GRIPPER
    for row, p, _u in D["hangers"]:
        wire = v["ceiling"] - p[2]
        parts = [((p[0], p[1], p[2]), WIRE_R, wire - ANCHOR[1]),                       # wire, straight up
                 ((p[0], p[1], p[2] + gd), gr, gl),                                     # gripper
                 ((p[0], p[1], v["ceiling"] - ANCHOR[1]), ANCHOR[0], ANCHOR[1])]        # ceiling anchor
        for centre, radius, depth in parts:
            try:
                ext = _cylinder(fdoc, _xyz(centre), up, radius, depth)
                fam._bind(fm, ext, BIP.MATERIAL_ID_PARAM, fp["Wire Material"])
                fam._bind(fm, ext, BIP.IS_VISIBLE_PARAM, fp["Show Wires"])
                made += 1
            except Exception as err:
                failed += 1
                if first_error is None:
                    first_error = "wire at row %d: %s" % (row, err)

    log("arch %.2f deg, modules %d, rows %d, module width %.3f m, base angle %.1f deg, pieces %d, thickness %.1f mm"
        % (v["arch"], v["n"], v["m"], v["a"], v["alpha"], v["pieces"], v["thickness"] * 1000))
    log("span %.4f m, length %.4f m, depth %.4f m, edges %.3f m, lowest %.4f m"
        % (G["span"], G["height"], G["depth"], v["edge"], D["lowest"]))
    log("wires: %d, %.4f m each" % (len(D["hangers"]), D["wire"]))
    log("solids made: %d, failed: %d" % (made, failed))
    if first_error:
        log("first error: %s" % first_error)
    return G, made, failed


def summary(G, v, made, failed, family_name):
    D = derived(G, v)
    lines = [family_name,
             "Arch angle %.1f deg" % v["arch"],
             "Span x length: %.3f x %.3f m, depth %.3f m" % (G["span"], G["height"], G["depth"]),
             "Edges %.2f m, lowest point %.2f m above the level" % (v["edge"], D["lowest"]),
             "%d wires, %.2f m each" % (len(D["hangers"]), D["wire"]),
             "Solids: %d" % made]
    if failed:
        lines.append("%d solids could not be made (see last_run.log)" % failed)
    lines.append("")
    lines.append("Thickness, materials and Show Wires update immediately.")
    lines.append("For Arch Angle and the other sizes: change them in Type Properties,")
    lines.append("then press FoldAtlas > Update Family.")
    return "\n".join(lines)
