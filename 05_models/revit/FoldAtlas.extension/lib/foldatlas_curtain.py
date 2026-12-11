# -*- coding: utf-8 -*-
"""Fold Atlas - Revit family builder for the Miura-ori acoustic curtain.

One Miura sheet of PET felt tiles on a backing fabric, hung from a ceiling rail in front of a wall. Folding shrinks
it along the rail and down the wall together (one degree of freedom), so Fold Angle alone sets the width, the height
and the valley depth. At the end stop (Wall Width) it covers the wall; at Max Fold Angle it is stacked at one end.

The family origin is on the floor under the middle of the wall, on the rail line. The rail runs along X, the wall
face is Rail Offset behind (-Y), the room is +Y. The curtain is stacked at the +X end of the rail (the left end
seen from the room), as in the web viewer and the Blender renders.

  Updates immediately inside Revit (native)
    Felt Material, Rail Material, Carrier Material, Show Rail
  Updates when you press FoldAtlas > Update Family
    Fold Angle, Cells Along Rail, Rows, Straight Crease, Zigzag Crease, Sector Angle, Max Fold Angle,
    Felt Thickness, Wall Width, Felt Top, Rail Offset
  Calculated (read them, do not edit)
    Curtain Width, Curtain Height, Valley Depth, Bottom Above Floor, Wall Covered, Cover Angle,
    Carrier Pitch, Tile Gap, Tiles, State

Geometry: foldatlas_core.build_miura / miura_cell (the same code as the web page, the calc and Blender).
The core facet is the backing fabric (zero thickness). Every facet carries one felt tile: the facet inset from its
creases by half the tile gap (valley seen from the room: felt closes on felt, gap = fold rotation when stacked x
felt thickness; mountain: back to back, 2 mm), extruded Felt Thickness toward the room. The fabric is not drawn.
"""
from __future__ import division
import math

from pyrevit import DB

import foldatlas_core as core
import foldatlas_family as fam

FT = 1.0 / 0.3048
PREFIX = "FoldAtlas Curtain"
SOURCE = "Fold Atlas / miura / acoustic curtain"
MOUNTAIN_GAP = 0.002
EDGE_INSET = 0.002
CARRIER_DROP = 0.06                      # felt top to the rail soffit + rail: the rail top is Felt Top + this

REBUILD = "Change, then press FoldAtlas > Update Family."
PARAMS = [
    ("Fold Angle", "angle", "Geometry", False, "How far the curtain is gathered: from Cover Angle (covering Wall Width, "
     "the end stop) to Max Fold Angle (stacked). " + REBUILD),
    ("Cells Along Rail", "int", "Geometry", False, "Cells along the rail (web n, 2 to 30); 2 n tile columns. " + REBUILD),
    ("Rows", "int", "Geometry", False, "Tile rows down the wall (web m, 2 to 20). " + REBUILD),
    ("Straight Crease", "length", "Geometry", False, "Length of the straight (vertical) creases (web a). " + REBUILD),
    ("Zigzag Crease", "length", "Geometry", False, "Length of the zigzag creases (web b). " + REBUILD),
    ("Sector Angle", "angle", "Geometry", False, "Angle between the two creases of a tile (web gamma, 30 to 80 deg). " + REBUILD),
    ("Max Fold Angle", "angle", "Geometry", False, "Fold angle when stacked (web theta max), no more than the felt allows. " + REBUILD),
    ("Felt Thickness", "length", "Geometry", False, "PET felt tiles (3 to 20 mm). " + REBUILD),
    ("Wall Width", "length", "Geometry", False, "Wall the curtain covers = end stop on the rail. " + REBUILD),
    ("Felt Top", "length", "Geometry", False, "Height of the top of the felt (the carriers) above the floor. " + REBUILD),
    ("Rail Offset", "length", "Geometry", False, "Rail centre line from the wall face (the air gap behind the curtain). " + REBUILD),
    ("Curtain Width", "length", "Geometry", False, "Calculated width along the rail at Fold Angle. Do not edit."),
    ("Curtain Height", "length", "Geometry", False, "Calculated height at Fold Angle. Do not edit."),
    ("Valley Depth", "length", "Geometry", False, "Calculated depth of the folds at Fold Angle. Do not edit."),
    ("Bottom Above Floor", "length", "Geometry", False, "Calculated: the lowest point of the curtain. Do not edit."),
    ("Cover Angle", "angle", "Geometry", False, "Calculated fold angle at which the curtain is Wall Width wide. Do not edit."),
    ("Carrier Pitch", "length", "Geometry", False, "Calculated spacing of the rail carriers at Fold Angle. Do not edit."),
    ("Tile Gap", "text", "IdentityData", False, "Calculated tile gaps at valley / mountain creases. Do not edit."),
    ("Tiles", "text", "IdentityData", False, "Calculated tile count and carriers. Do not edit."),
    ("Wall Covered", "text", "IdentityData", False, "Calculated share of the wall behind felt. Do not edit."),
    ("State", "text", "IdentityData", False, "Calculated: Covering (meeting), Partly drawn or Stacked (lecture). Do not edit."),
    ("Felt Material", "material", "Materials", False, "PET acoustic felt. Updates immediately."),
    ("Rail Material", "material", "Materials", False, "Aluminium ceiling rail. Updates immediately."),
    ("Carrier Material", "material", "Materials", False, "Rail carriers and felt clips. Updates immediately."),
    ("Show Rail", "yesno", "Visibility", True, "Show the rail and the carriers."),
    ("Fold Atlas Source", "text", "IdentityData", False, "Made by the Fold Atlas pyRevit buttons."),
]


# ---------- values ----------
def values_from_json(P):
    p, s, b = P["params"], P.get("state", {}), P.get("build", {})
    tm = float(p["theta_max_deg"])
    if "theta_deg" in s:
        th = float(s["theta_deg"])
    else:
        th = tm * float(s.get("fold_percent", 100.0)) / 100.0
    return {"n": int(p["n"]), "m": int(p["m"]), "a": float(p["a"]), "b": float(p["b"]), "gamma": float(p["gamma_deg"]),
            "thmax": tm, "theta": th, "felt": float(b.get("felt_thickness", 0.009)), "wall": float(b.get("wall_width", 6.0)),
            "top": float(b.get("felt_top", 2.94)), "rail_off": float(b.get("rail_off_wall", 0.12))}


def values_from_symbol(symbol):
    def p(name):
        prm = symbol.LookupParameter(name)
        if prm is None:
            raise ValueError("this family type has no '%s' parameter" % name)
        return prm
    deg = lambda name: math.degrees(p(name).AsDouble())
    ln = lambda name: p(name).AsDouble() / FT
    return {"n": p("Cells Along Rail").AsInteger(), "m": p("Rows").AsInteger(), "a": ln("Straight Crease"),
            "b": ln("Zigzag Crease"), "gamma": deg("Sector Angle"), "thmax": deg("Max Fold Angle"), "theta": deg("Fold Angle"),
            "felt": ln("Felt Thickness"), "wall": ln("Wall Width"), "top": ln("Felt Top"), "rail_off": ln("Rail Offset")}


def core_params(v):
    return {"n": v["n"], "m": v["m"], "a": v["a"], "b": v["b"], "gamma_deg": v["gamma"], "theta_max_deg": v["thmax"]}


def cell(v, theta_deg):
    return core.miura_cell(core_params(v), math.radians(theta_deg))


def stack_limit(v):
    """Largest fold angle (deg) at which the tiles fit: parallel facets two columns apart lie 2 S |n_x| apart and the
    mirrored facet between them needs that space too (as 05_models/calc/miura_acoustic.py)."""
    g = math.radians(v["gamma"])
    th = 30.0
    while th < 89.9:
        H, L, S, V = cell(v, th)
        nx = V * H / (v["a"] * v["b"] * math.sin(g))
        if 2 * S * nx < 2 * v["felt"]:
            return th - 0.1
        th += 0.1
    return 89.9


def cover_angle(v):
    """Fold angle (deg) at which the curtain is Wall Width wide; 0 if it is narrower even when flat."""
    width = lambda th: 2 * v["n"] * cell(v, th)[2]
    if width(0.0) <= v["wall"]:
        return 0.0
    lo, hi = 0.0, 89.9
    for _ in range(80):
        mid = (lo + hi) / 2
        if width(mid) > v["wall"]:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def clamp(v, log):
    out = dict(v)
    out["n"] = max(2, min(30, int(out["n"])))
    out["m"] = max(2, min(20, int(out["m"])))
    out["a"] = max(0.10, min(0.50, out["a"]))
    out["b"] = max(0.10, min(0.50, out["b"]))
    out["gamma"] = max(30.0, min(80.0, out["gamma"]))
    out["felt"] = max(0.003, min(0.02, out["felt"], min(out["a"], out["b"]) / 10.0))
    out["wall"] = max(0.5, min(20.0, out["wall"]))
    out["top"] = max(1.0, min(10.0, out["top"]))
    out["rail_off"] = max(0.03, min(0.5, out["rail_off"]))
    out["thmax"] = max(30.0, min(88.0, stack_limit(out), out["thmax"]))
    out["theta"] = max(min(cover_angle(out), out["thmax"]), min(out["thmax"], out["theta"]))
    for k in sorted(v):
        if abs(float(v[k]) - float(out[k])) > 1e-6:
            log("note: %s was out of range and changed from %s to %s" % (k, v[k], round(out[k], 4)))
    return out


# ---------- pure geometry (no Revit; tested outside Revit) ----------
def _sub(p, q):
    return (p[0] - q[0], p[1] - q[1], p[2] - q[2])


def _add(p, q, k=1.0):
    return (p[0] + q[0] * k, p[1] + q[1] * k, p[2] + q[2] * k)


def _cross(u, w):
    return (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])


def _dot(u, w):
    return u[0] * w[0] + u[1] * w[1] + u[2] * w[2]


def _unit(u):
    l = math.sqrt(_dot(u, u))
    return (u[0] / l, u[1] / l, u[2] / l)


def fold_rotations(v, theta_deg):
    """Rotation (deg, 0 = flat) at the row creases and the column creases."""
    H, L, S, V = cell(v, theta_deg)
    P = lambda i, j: (i * S, (j % 2) * H, -j * L - (i % 2) * V)
    nrm = lambda i, j: _unit(_cross(_sub(P(i + 1, j), P(i, j)), _sub(P(i, j + 1), P(i, j))))
    ang = lambda p, q: math.degrees(math.acos(max(-1.0, min(1.0, _dot(p, q)))))
    return ang(nrm(0, 0), nrm(0, 1)), ang(nrm(0, 0), nrm(1, 0))


def valley_gap(v):
    return math.radians(max(fold_rotations(v, v["thmax"]))) * v["felt"]


def inset(poly, ds, n):
    """Planar polygon (3D points) moved in by ds[k] along edge k (poly[k] -> poly[k + 1]); n is its unit normal."""
    c = tuple(sum(p[i] for p in poly) / len(poly) for i in range(3))
    e1 = _unit(_sub(poly[1], poly[0]))
    e2 = _cross(n, e1)
    q = [(_dot(_sub(p, c), e1), _dot(_sub(p, c), e2)) for p in poly]
    lines = []
    for k in range(len(q)):
        (x0, y0), (x1, y1) = q[k], q[(k + 1) % len(q)]
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy)
        nx, ny = -dy / L, dx / L
        if nx * (0 - x0) + ny * (0 - y0) < 0:
            nx, ny = -nx, -ny
        lines.append(((x0 + nx * ds[k], y0 + ny * ds[k]), (dx / L, dy / L)))
    out = []
    for k in range(len(q)):
        (p1, u1), (p2, u2) = lines[k - 1], lines[k]
        det = u1[0] * (-u2[1]) - u1[1] * (-u2[0])
        s = ((p2[0] - p1[0]) * (-u2[1]) - (p2[1] - p1[1]) * (-u2[0])) / det
        x, y = p1[0] + s * u1[0], p1[1] + s * u1[1]
        out.append(_add(_add(c, e1, x), e2, y))
    return out


def _box(lo, hi):
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    return ([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0]], z1 - z0)


def curtain_parts(v):
    """Everything the family draws, in metres. Floor z = 0, the wall span centred on x = 0, rail on y = 0.

    Returns dict:
      tiles     list of (quad [4 points], unit normal toward the room, thickness): extrude the quad along the normal
      rail      list of boxes (rect, height); carriers list of boxes
      fabric    list of the core facets (quads), for checks
      width, height, depth, bottom, pitch, cover_angle, gap_valley, gap_mountain, covered, state
    """
    n, m, t = v["n"], v["m"], v["felt"]
    G = core.build_miura(core_params(v), 100.0 * v["theta"] / v["thmax"])
    H, L, S, V = G["depth"], G["L"], G["S"], G["V"]
    top = G["height"]
    dx, dz = v["wall"] / 2.0 - G["width"] / 2.0, v["top"] - top
    W = lambda i, j: ((i - n) * S + dx, (j % 2) * H, top - j * L - (i % 2) * V + dz)
    gv = valley_gap(v)
    ins = {"edge": EDGE_INSET, "mountain": MOUNTAIN_GAP / 2.0, "valley": gv / 2.0}
    row = lambda j: "edge" if j in (0, m) else ("mountain" if j % 2 == 1 else "valley")
    col = lambda i, j: "edge" if i in (0, 2 * n) else ("mountain" if (i + j) % 2 == 0 else "valley")
    tiles, fabric = [], []
    for j in range(m):
        for i in range(2 * n):
            A, B, C, D = W(i, j), W(i + 1, j), W(i + 1, j + 1), W(i, j + 1)
            nn = _unit(_cross(_sub(B, A), _sub(D, A)))
            if nn[1] < 0:
                nn = (-nn[0], -nn[1], -nn[2])
            fabric.append([A, B, C, D])
            tiles.append((inset([A, B, C, D], [ins[row(j)], ins[col(i + 1, j)], ins[row(j + 1)], ins[col(i, j)]], nn), nn, t))
    zr = v["top"] + CARRIER_DROP
    rail = [_box((-v["wall"] / 2.0 - 0.05, -0.025, zr - 0.03), (v["wall"] / 2.0 + 0.05, 0.025, zr))]
    carriers = []
    for i in range(0, 2 * n + 1, 2):
        x = W(i, 0)[0]
        carriers.append(_box((x - 0.012, -0.012, zr - 0.042), (x + 0.012, 0.012, zr - 0.026)))      # carrier under the rail
        carriers.append(_box((x - 0.003, -0.003, v["top"] + 0.004), (x + 0.003, 0.003, zr - 0.042)))  # hanger
        carriers.append(_box((x - 0.015, -0.006, v["top"] - 0.03), (x + 0.015, 0.016, v["top"] + 0.004)))  # clip on the felt
    ca = cover_angle(v)
    covered = min(1.0, G["width"] / v["wall"])
    if v["theta"] >= v["thmax"] - 1e-6:
        state = "Stacked (lecture): %.2f m at the end, %.2f m of wall bare" % (G["width"], max(0.0, v["wall"] - G["width"]))
    elif G["width"] >= v["wall"] - 0.01:                                     # within 10 mm of the end stop
        state = "Covering the wall (meeting)"
    else:
        state = "Partly drawn: covers %.2f m" % G["width"]
    return {"tiles": tiles, "fabric": fabric, "rail": rail, "carriers": carriers, "width": G["width"], "height": top,
            "depth": H, "bottom": v["top"] - top, "pitch": G["pitch"], "cover_angle": ca, "gap_valley": gv,
            "gap_mountain": MOUNTAIN_GAP, "covered": covered, "state": state, "carriers_n": n + 1}


# ---------- Revit ----------
def _xyz(p):
    return DB.XYZ(p[0] * FT, p[1] * FT, p[2] * FT)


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

    parts = curtain_parts(v)
    fm.Set(fp["Fold Angle"], math.radians(v["theta"]))
    fm.Set(fp["Cells Along Rail"], int(v["n"]))
    fm.Set(fp["Rows"], int(v["m"]))
    fm.Set(fp["Straight Crease"], v["a"] * FT)
    fm.Set(fp["Zigzag Crease"], v["b"] * FT)
    fm.Set(fp["Sector Angle"], math.radians(v["gamma"]))
    fm.Set(fp["Max Fold Angle"], math.radians(v["thmax"]))
    fm.Set(fp["Felt Thickness"], v["felt"] * FT)
    fm.Set(fp["Wall Width"], v["wall"] * FT)
    fm.Set(fp["Felt Top"], v["top"] * FT)
    fm.Set(fp["Rail Offset"], v["rail_off"] * FT)
    fm.Set(fp["Curtain Width"], parts["width"] * FT)
    fm.Set(fp["Curtain Height"], parts["height"] * FT)
    fm.Set(fp["Valley Depth"], parts["depth"] * FT)
    fm.Set(fp["Bottom Above Floor"], parts["bottom"] * FT)
    fm.Set(fp["Cover Angle"], math.radians(parts["cover_angle"]))
    fm.Set(fp["Carrier Pitch"], parts["pitch"] * FT)
    fm.Set(fp["Tile Gap"], "valley %.1f mm, mountain %.1f mm" % (parts["gap_valley"] * 1000, parts["gap_mountain"] * 1000))
    fm.Set(fp["Tiles"], "%d x %d = %d tiles, %d carriers" % (2 * v["n"], v["m"], len(parts["tiles"]), parts["carriers_n"]))
    fm.Set(fp["Wall Covered"], "%.0f %%" % (100 * parts["covered"]))
    fm.Set(fp["State"], parts["state"])
    fm.Set(fp["Fold Atlas Source"], SOURCE)
    for pname, mname, rgb in (("Felt Material", "FoldAtlas PET Felt Slate", (58, 72, 76)),
                              ("Rail Material", "FoldAtlas Aluminium", (210, 212, 215)),
                              ("Carrier Material", "FoldAtlas Carrier Black", (24, 24, 26))):
        mid = fam.get_material(fdoc, mname, rgb)
        if pname in created:
            fm.Set(fp[pname], mid)
    if "Show Rail" in created:
        fm.Set(fp["Show Rail"], 1)

    BIP = DB.BuiltInParameter
    made, failed, first_error = [0], [0], [None]

    def make(builder, mat, what, show=None):
        try:
            ext = builder()
            fam._bind(fm, ext, BIP.MATERIAL_ID_PARAM, fp[mat])
            if show:
                fam._bind(fm, ext, BIP.IS_VISIBLE_PARAM, fp[show])
            made[0] += 1
        except Exception as err:
            failed[0] += 1
            if first_error[0] is None:
                first_error[0] = "%s: %s" % (what, err)

    up = DB.XYZ(0, 0, 1)
    for quad, nn, t in parts["tiles"]:
        make(lambda quad=quad, nn=nn, t=t: fam._extrude(fdoc, [_xyz(q) for q in quad], DB.XYZ(nn[0], nn[1], nn[2]), t * FT),
             "Felt Material", "tile")
    for rect, hgt in parts["rail"]:
        make(lambda rect=rect, hgt=hgt: fam._extrude(fdoc, [_xyz(q) for q in rect], up, hgt * FT), "Rail Material", "rail", show="Show Rail")
    for rect, hgt in parts["carriers"]:
        make(lambda rect=rect, hgt=hgt: fam._extrude(fdoc, [_xyz(q) for q in rect], up, hgt * FT), "Carrier Material", "carrier", show="Show Rail")

    log("n%d m%d a%.3f b%.3f gamma %.1f, max %.1f deg, felt %.1f mm, wall %.2f m, felt top %.2f m"
        % (v["n"], v["m"], v["a"], v["b"], v["gamma"], v["thmax"], v["felt"] * 1000, v["wall"], v["top"]))
    log("fold angle %.2f deg (%s): %.3f wide x %.3f high, valley %.3f, bottom %.3f above floor, cover angle %.2f"
        % (v["theta"], parts["state"], parts["width"], parts["height"], parts["depth"], parts["bottom"], parts["cover_angle"]))
    log("solids made: %d, failed: %d" % (made[0], failed[0]))
    if first_error[0]:
        log("first error: %s" % first_error[0])
    return parts, made[0], failed[0]


def summary(parts, v, made, failed, family_name):
    lines = [family_name,
             "Fold angle %.1f deg: %s" % (v["theta"], parts["state"]),
             "Curtain %.2f wide x %.2f high m, valleys %.0f mm deep" % (parts["width"], parts["height"], 1000 * parts["depth"]),
             "Bottom %.2f m above the floor; wall covered %.0f %%" % (parts["bottom"], 100 * parts["covered"]),
             "Covers the %.2f m wall at %.1f deg; stacked at %.1f deg" % (v["wall"], parts["cover_angle"], v["thmax"]),
             "Tiles: %d, carriers %d; solids %d" % (len(parts["tiles"]), parts["carriers_n"], made)]
    if failed:
        lines.append("%d solids could not be made (see last_run.log)" % failed)
    lines.append("")
    lines.append("Materials and Show Rail update immediately.")
    lines.append("For Fold Angle and the sizes: change them in Type Properties,")
    lines.append("then press FoldAtlas > Update Family.")
    return "\n".join(lines)
