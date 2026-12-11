# -*- coding: utf-8 -*-
"""Fold Atlas - Revit family builder for the Kirigami fold-out display shelf.

One cut polypropylene sheet folded into a honeycomb of cells (one-sheet kirigami honeycomb): Ribbons strips of
Flats Per Ribbon flats, joined to the next strip by 180 deg folds along the double walls. Lifting the top opens
every wall to the same Wall Angle; at Max Wall Angle (90) the top and base boards are pinned on and the shelf
is locked. The family origin is on the floor under the middle of the shelf, its depth centred on y = 0.
The back (wall side) is +Y, the cells open to -Y.

  Updates immediately inside Revit (native)
    Sheet Material, Board Material, Pin Material, Show Boards, Show Fold Edges
  Updates when you press FoldAtlas > Update Family
    Wall Angle, Flats Per Ribbon, Ribbons, Cell Width, Wall Height, Depth, Max Wall Angle,
    Sheet Thickness, Board Thickness
  Calculated (read them, do not edit)
    Shelf Width, Shelf Height, Locked Width, Closed Length, Cell Height, Cells, State

Geometry: foldatlas_core.honeycomb_profile (the same code as the web page, the calc and Blender).
A ribbon's section is the same all through the depth, so every ribbon is ONE extrusion of its zigzag section
(thickened by the sheet) along Y. The core has no thickness: here every flat is moved half a sheet toward the
inside of its ribbon (a high flat down, a low flat up) before it is thickened, so the two layers of a double wall
lie on each other, as in the Blender renders. The 180 deg fold that joins two ribbons is a round edge of radius
one sheet at the front or back of the double wall.
"""
from __future__ import division
import math

from pyrevit import DB

import foldatlas_core as core
import foldatlas_family as fam

FT = 1.0 / 0.3048
PREFIX = "FoldAtlas Shelf"
SOURCE = "Fold Atlas / kirigami / fold-out shelf"
PIN = (0.011, 0.016)                      # pin head radius, height above the top board
MIN_SHEET, MAX_SHEET = 0.002, 0.02

REBUILD = "Change, then press FoldAtlas > Update Family."
PARAMS = [
    ("Wall Angle", "angle", "Geometry", False, "How far the shelf is opened: the angle of every wall from flat "
     "(the smallest the sheets allow: stored) to Max Wall Angle (locked). " + REBUILD),
    ("Flats Per Ribbon", "int", "Geometry", False, "Flats in one strip (web F, odd, 3 to 15). " + REBUILD),
    ("Ribbons", "int", "Geometry", False, "Strips stacked (web N, 2 to 12). " + REBUILD),
    ("Cell Width", "length", "Geometry", False, "Flat length = cell width and double-wall length (web a). " + REBUILD),
    ("Wall Height", "length", "Geometry", False, "Wall length (web b); a cell is two walls high. " + REBUILD),
    ("Depth", "length", "Geometry", False, "Strip width = shelf depth (web d). " + REBUILD),
    ("Max Wall Angle", "angle", "Geometry", False, "Wall angle when fully open and locked (30 to 90 deg). " + REBUILD),
    ("Sheet Thickness", "length", "Geometry", False, "Polypropylene sheet (2 to 20 mm). " + REBUILD),
    ("Board Thickness", "length", "Geometry", False, "Top and base boards. " + REBUILD),
    ("Shelf Width", "length", "Geometry", False, "Calculated width at Wall Angle. Do not edit."),
    ("Shelf Height", "length", "Geometry", False, "Calculated height at Wall Angle, boards included. Do not edit."),
    ("Locked Width", "length", "Geometry", False, "Calculated width at Max Wall Angle = board length. Do not edit."),
    ("Closed Length", "length", "Geometry", False, "Calculated length when stored (walls as low as the sheets allow). Do not edit."),
    ("Cell Height", "length", "Geometry", False, "Calculated clear height of a cell at Wall Angle. Do not edit."),
    ("Cells", "text", "IdentityData", False, "Calculated cells per row, bottom to top, and the trays in the top. Do not edit."),
    ("State", "text", "IdentityData", False, "Calculated: Stored, Opening or Locked. Do not edit."),
    ("Sheet Material", "material", "Materials", False, "Polypropylene sheet. Updates immediately."),
    ("Board Material", "material", "Materials", False, "Birch plywood boards. Updates immediately."),
    ("Pin Material", "material", "Materials", False, "Quick-release pins. Updates immediately."),
    ("Show Boards", "yesno", "Visibility", True, "Show the top and base boards and the pins."),
    ("Show Fold Edges", "yesno", "Visibility", True, "Show the round 180 deg fold edges of the double walls."),
    ("Fold Atlas Source", "text", "IdentityData", False, "Made by the Fold Atlas pyRevit buttons."),
]


# ---------- values ----------
def values_from_json(P):
    p, s, b = P["params"], P.get("state", {}), P.get("build", {})
    phi_max = float(p["phi_max_deg"])
    if "phi_deg" in s:
        phi = float(s["phi_deg"])
    else:
        phi = phi_max * float(s.get("fold_percent", 100.0)) / 100.0
    return {"F": int(p["F"]), "N": int(p["N"]), "a": float(p["a"]), "b": float(p["b"]), "d": float(p["d"]),
            "phimax": phi_max, "phi": phi, "sheet": float(b.get("sheet_thickness", 0.006)),
            "board": float(b.get("board_thickness", 0.018))}


def values_from_symbol(symbol):
    def p(name):
        prm = symbol.LookupParameter(name)
        if prm is None:
            raise ValueError("this family type has no '%s' parameter" % name)
        return prm
    deg = lambda name: math.degrees(p(name).AsDouble())
    ln = lambda name: p(name).AsDouble() / FT
    return {"F": p("Flats Per Ribbon").AsInteger(), "N": p("Ribbons").AsInteger(), "a": ln("Cell Width"),
            "b": ln("Wall Height"), "d": ln("Depth"), "phimax": deg("Max Wall Angle"), "phi": deg("Wall Angle"),
            "sheet": ln("Sheet Thickness"), "board": ln("Board Thickness")}


def min_angle(v):
    """Walls as low as the sheets allow: the two layers of every double wall lie on each other (h = 2 t)."""
    return math.degrees(math.asin(min(1.0, 2.0 * v["sheet"] / v["b"])))


def clamp(v, log):
    out = dict(v)
    F = int(out["F"])
    out["F"] = max(3, min(15, F if F % 2 == 1 else F + 1))
    out["N"] = max(2, min(12, int(out["N"])))
    out["a"] = max(0.10, min(0.40, out["a"]))
    out["b"] = max(0.08, min(0.30, out["b"]))
    out["d"] = max(0.20, min(0.50, out["d"]))
    out["phimax"] = max(30.0, min(90.0, out["phimax"]))
    out["sheet"] = max(MIN_SHEET, min(MAX_SHEET, out["sheet"], out["b"] / 4.0))
    out["board"] = max(0.0, min(0.05, out["board"]))
    out["phi"] = max(min_angle(out), min(out["phimax"], out["phi"]))
    for k in sorted(v):
        if abs(float(v[k]) - float(out[k])) > 1e-6:
            log("note: %s was out of range and changed from %s to %s" % (k, v[k], round(out[k], 4)))
    return out


def core_params(v):
    return {"F": v["F"], "N": v["N"], "a": v["a"], "b": v["b"], "d": v["d"], "phi_max_deg": v["phimax"]}


# ---------- pure geometry (no Revit; tested outside Revit) ----------
def sections(v, phi_deg):
    """Ribbon centre lines (x, z) at wall angle phi_deg, every flat moved half a sheet into its ribbon."""
    rows, h, width = core.honeycomb_profile(core_params(v), math.radians(phi_deg))
    t = v["sheet"]
    out = []
    for i, pts in enumerate(rows):
        lo, hi = min(z for _, z in pts), max(z for _, z in pts)
        out.append([(x, z + (t / 2.0 if abs(z - lo) < 1e-12 else -t / 2.0)) for x, z in pts])
    return out, h, width


def thicken(pts, t):
    """Closed outline (x, z) of a polyline given the thickness t, t / 2 to each side (mitred corners)."""
    n = len(pts)
    nrm = []
    for k in range(n - 1):
        dx, dz = pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1]
        ln = math.hypot(dx, dz)
        nrm.append((-dz / ln, dx / ln))
    miter = []
    for k in range(n):
        if k == 0:
            miter.append(nrm[0])
        elif k == n - 1:
            miter.append(nrm[-1])
        else:
            a, b = nrm[k - 1], nrm[k]
            den = 1.0 + a[0] * b[0] + a[1] * b[1]
            miter.append(((a[0] + b[0]) / den, (a[1] + b[1]) / den))
    side1 = [(pts[k][0] + miter[k][0] * t / 2.0, pts[k][1] + miter[k][1] * t / 2.0) for k in range(n)]
    side2 = [(pts[k][0] - miter[k][0] * t / 2.0, pts[k][1] - miter[k][1] * t / 2.0) for k in range(n)]
    return side1 + side2[::-1]


def _box(lo, hi):
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    return ([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0]], z1 - z0)


def shelf_parts(v):
    """Everything the family draws, in metres. Floor z = 0, shelf centred on x = 0, depth centred on y = 0.

    Returns dict:
      ribbons  list of (outline [(x, z)], y0, depth): extrude the XZ outline from y0 along +Y
      bonds    list of (x0, x1, y, z, r): round fold edge along X
      boards   list of boxes (rect, height); pins list of (x, y, z0, r, height)
      width, height, locked_width, closed_length, cell_h, rows (cells per row), trays, state
    """
    F, N, d, t, bt = v["F"], v["N"], v["d"], v["sheet"], v["board"]
    rows, h, width = sections(v, v["phi"])
    y0 = -d / 2.0
    z0 = bt
    ribbons, bonds = [], []
    for i, pts in enumerate(rows):
        ribbons.append(([(x, z0 + z) for x, z in thicken(pts, t)], y0, d))
        if i + 1 < N:
            yj = d / 2.0 if i % 2 == 0 else -d / 2.0               # even ribbons join the next at the back
            for k in range(F):
                if (k % 2 == 1) != (i % 2 == 0):
                    continue
                xa, za = pts[2 * k + 1]
                xb = pts[2 * k + 2][0]
                zc = z0 + (za + rows[i + 1][2 * k + 1][1]) / 2.0
                bonds.append((xa, xb, yj, zc, t))
    top = z0 + max(z for _, z in rows[-1]) + t / 2.0
    locked = core.honeycomb_profile(core_params(v), math.radians(v["phimax"]))[2]
    boards, pins = [], []
    if bt > 0:
        boards.append(_box((-locked / 2.0, -d / 2.0, 0.0), (locked / 2.0, d / 2.0, bt)))
        boards.append(_box((-locked / 2.0, -d / 2.0, top), (locked / 2.0, d / 2.0, top + bt)))
        high = [k for k in range(F) if (k % 2 == 1) != ((N - 1) % 2 == 1)]   # flats of the top ribbon under the board
        for k in (high[0], high[-1]):
            xm = (rows[-1][2 * k + 1][0] + rows[-1][2 * k + 2][0]) / 2.0
            for yp in (-0.3 * d, 0.3 * d):
                pins.append((xm, yp, top + bt, PIN[0], PIN[1]))
    cells = [len([k for k in range(F) if (k % 2 == 0) == (i % 2 == 0)]) for i in range(N - 1)]
    trays = len([k for k in range(F) if (k % 2 == 1) == ((N - 1) % 2 == 1)])
    closed = core.honeycomb_profile(core_params(v), math.radians(min_angle(v)))[2]
    if v["phi"] >= v["phimax"] - 1e-6:
        state = ("Locked %.0f deg (pin the boards)" if bt > 0 else "Open %.0f deg (no boards: not locked)") % v["phimax"]
    elif v["phi"] <= min_angle(v) + 1e-6:
        state = "Stored (%.0f mm stack)" % (1000 * N * 2 * t)
    else:
        state = "Opening %.1f deg" % v["phi"]
    return {"ribbons": ribbons, "bonds": bonds, "boards": boards, "pins": pins, "width": width,
            "height": top + bt, "sheet_top": top, "locked_width": locked, "closed_length": closed,
            "cell_h": max(0.0, 2 * h - 2 * t), "rows": cells, "trays": trays, "state": state, "h": h}


def cells_text(parts):
    return "%s (%d cells) + %d trays" % ("-".join(str(c) for c in parts["rows"]), sum(parts["rows"]), parts["trays"])


# ---------- Revit ----------
def _xyz(p):
    return DB.XYZ(p[0] * FT, p[1] * FT, p[2] * FT)


def _round(fdoc, origin, normal, r, length):
    """Cylinder of radius r from origin along normal (a unit axis: X or Z)."""
    plane = DB.Plane.CreateByNormalAndOrigin(normal, _xyz(origin))
    sketch = DB.SketchPlane.Create(fdoc, plane)
    loop = DB.CurveArray()
    loop.Append(DB.Arc.Create(plane, r * FT, 0.0, math.pi))
    loop.Append(DB.Arc.Create(plane, r * FT, math.pi, 2.0 * math.pi))
    profile = DB.CurveArrArray()
    profile.Append(loop)
    return fdoc.FamilyCreate.NewExtrusion(True, profile, sketch, length * FT)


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

    parts = shelf_parts(v)
    fm.Set(fp["Wall Angle"], math.radians(v["phi"]))
    fm.Set(fp["Flats Per Ribbon"], int(v["F"]))
    fm.Set(fp["Ribbons"], int(v["N"]))
    fm.Set(fp["Cell Width"], v["a"] * FT)
    fm.Set(fp["Wall Height"], v["b"] * FT)
    fm.Set(fp["Depth"], v["d"] * FT)
    fm.Set(fp["Max Wall Angle"], math.radians(v["phimax"]))
    fm.Set(fp["Sheet Thickness"], v["sheet"] * FT)
    fm.Set(fp["Board Thickness"], v["board"] * FT)
    fm.Set(fp["Shelf Width"], parts["width"] * FT)
    fm.Set(fp["Shelf Height"], parts["height"] * FT)
    fm.Set(fp["Locked Width"], parts["locked_width"] * FT)
    fm.Set(fp["Closed Length"], parts["closed_length"] * FT)
    fm.Set(fp["Cell Height"], parts["cell_h"] * FT)
    fm.Set(fp["Cells"], cells_text(parts))
    fm.Set(fp["State"], parts["state"])
    fm.Set(fp["Fold Atlas Source"], SOURCE)
    for pname, mname, rgb in (("Sheet Material", "FoldAtlas Polypropylene White", (226, 224, 216)),
                              ("Board Material", "FoldAtlas Birch Plywood", (196, 160, 112)),
                              ("Pin Material", "FoldAtlas Pin Black", (32, 32, 34))):
        mid = fam.get_material(fdoc, mname, rgb)
        if pname in created:
            fm.Set(fp[pname], mid)
    for pname in ("Show Boards", "Show Fold Edges"):
        if pname in created:
            fm.Set(fp[pname], 1)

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

    up, along_y, along_x = DB.XYZ(0, 0, 1), DB.XYZ(0, 1, 0), DB.XYZ(1, 0, 0)
    for outline, y0, depth in parts["ribbons"]:
        make(lambda outline=outline, y0=y0, depth=depth: fam._extrude(fdoc, [_xyz((x, y0, z)) for x, z in outline], along_y, depth * FT),
             "Sheet Material", "ribbon")
    for xa, xb, y, z, r in parts["bonds"]:
        make(lambda xa=xa, xb=xb, y=y, z=z, r=r: _round(fdoc, (xa, y, z), along_x, r, xb - xa),
             "Sheet Material", "fold edge", show="Show Fold Edges")
    for rect, hgt in parts["boards"]:
        make(lambda rect=rect, hgt=hgt: fam._extrude(fdoc, [_xyz(q) for q in rect], up, hgt * FT), "Board Material", "board", show="Show Boards")
    for x, y, z, r, hgt in parts["pins"]:
        make(lambda x=x, y=y, z=z, r=r, hgt=hgt: _round(fdoc, (x, y, z), up, r, hgt), "Pin Material", "pin", show="Show Boards")

    log("F%d N%d a%.3f b%.3f d%.3f, max %.1f deg, sheet %.1f mm, boards %.1f mm"
        % (v["F"], v["N"], v["a"], v["b"], v["d"], v["phimax"], v["sheet"] * 1000, v["board"] * 1000))
    log("wall angle %.2f deg (%s): %.3f wide x %.3f high x %.3f deep, cell height %.3f, locked width %.3f, closed %.3f"
        % (v["phi"], parts["state"], parts["width"], parts["height"], v["d"], parts["cell_h"], parts["locked_width"], parts["closed_length"]))
    log("cells: %s" % cells_text(parts))
    log("solids made: %d, failed: %d" % (made[0], failed[0]))
    if first_error[0]:
        log("first error: %s" % first_error[0])
    return parts, made[0], failed[0]


def summary(parts, v, made, failed, family_name):
    lines = [family_name,
             "Wall angle %.1f deg: %s" % (v["phi"], parts["state"]),
             "Shelf %.2f wide x %.2f high x %.2f deep m" % (parts["width"], parts["height"], v["d"]),
             "Cells: %s, clear height %.0f mm" % (cells_text(parts), 1000 * parts["cell_h"]),
             "Locked width %.2f m (board length), stored %.2f m long" % (parts["locked_width"], parts["closed_length"]),
             "Solids: %d" % made]
    if v["phi"] < v["phimax"] - 1e-6 and v["board"] > 0:
        lines.append("Note: the boards are drawn at the locked width; they are pinned on only at %.0f deg." % v["phimax"])
    if failed:
        lines.append("%d solids could not be made (see last_run.log)" % failed)
    lines.append("")
    lines.append("Materials, Show Boards and Show Fold Edges update immediately.")
    lines.append("For Wall Angle and the sizes: change them in Type Properties,")
    lines.append("then press FoldAtlas > Update Family.")
    return "\n".join(lines)
