# -*- coding: utf-8 -*-
"""Fold Atlas - Revit family builder for the Kirigami entrance facade.

The whole skin of the entrance wall in one Generic Model family: Columns x Storeys cut polycarbonate panels
between full-height fins. Every panel's bottom bar is fixed Base Height above its floor; its top bar rises with
the slat angle. The middle column of the ground floor is the door: a short panel sits above it.
The family origin is on the ground at the middle of the facade, on the sheet plane. Outside is -Y.

  Updates immediately inside Revit (native)
    Sheet Material, Bar Material, Fin Material, Cable Material, Show Fins, Show Cables
  Updates when you press FoldAtlas > Update Family
    Pattern, Slat Angle, Sun Profile Angle, Wave Phase, Columns, Storeys, Column Pitch, Storey Height,
    Door Column, Base Height, Facets Across, Strips, Strip Width, Facet Length, Max Slat Angle, Sheet Thickness
  Calculated (read them, do not edit)
    Pattern Name, Facade Width, Facade Height, Top Bars, Open Front

Patterns (one number, Pattern):
  0  same angle    every panel at Slat Angle
  1  sun tracking  every panel at Sun Profile Angle - 2 deg (the largest angle that keeps direct sun out)
  2  wave          the top bars draw one wave across the facade; Wave Phase moves it
  3  toward door   wide open at the door, closing toward the corners

Geometry: foldatlas_core.build_kirigami (the same code as the web page, the calc and Blender).
A strip of one panel is a zigzag of rigid facets that all tilt the same way, so its fold points lie in one plane
square to the slat direction b: the strip is ONE extrusion of the zigzag (thickened by the sheet) along b by the
strip width. That keeps the family at about 700 solids instead of 3,500.
"""
from __future__ import division
import math

from pyrevit import DB

import foldatlas_core as core
import foldatlas_family as fam

FT = 1.0 / 0.3048
PREFIX = "FoldAtlas Facade"
SOURCE = "Fold Atlas / kirigami / entrance facade"
PATTERNS = ["Same angle", "Sun tracking", "Wave", "Toward door"]
BAR = (0.040, 0.024)                  # aluminium tube 40 x 20 (drawn 24 deep with the sliders)
FIN = (0.040, -0.10, 0.20)            # width; y front, y back (the fin runs back to the spandrel)
COVER = 0.14                          # motor cover height at each fin head
CABLE_R = 0.0015
DOOR_HEAD, DOOR_GAP = 2.25, 0.05      # door head; the short panel's bottom bar sits DOOR_GAP above it
MIN_SHEET = 0.0015
MARGIN = 2.0

REBUILD = "Change, then press FoldAtlas > Update Family."
PARAMS = [
    ("Pattern", "int", "Geometry", False, "0 same angle, 1 sun tracking, 2 wave, 3 toward door. " + REBUILD),
    ("Slat Angle", "angle", "Geometry", False, "Pattern 0: the slat angle of every panel (0 closed to Max Slat Angle). " + REBUILD),
    ("Sun Profile Angle", "angle", "Geometry", False, "Pattern 1: the sun's angle seen in the facade section; slats go 2 deg below it. " + REBUILD),
    ("Wave Phase", "angle", "Geometry", False, "Pattern 2: moves the wave along the facade (0 to 360 deg). " + REBUILD),
    ("Columns", "int", "Geometry", False, "Panels across (1 to 12). " + REBUILD),
    ("Storeys", "int", "Geometry", False, "Storeys (1 to 3). " + REBUILD),
    ("Column Pitch", "length", "Geometry", False, "Fin to fin (sheet width + fin). " + REBUILD),
    ("Storey Height", "length", "Geometry", False, "Floor to floor. " + REBUILD),
    ("Door Column", "int", "Geometry", False, "Ground-floor column of the door, counted from 1 at the left seen from outside; 0 = no door. " + REBUILD),
    ("Base Height", "length", "Geometry", False, "Fixed bottom bar above each floor. " + REBUILD),
    ("Facets Across", "int", "Geometry", False, "Facets in one strip (web n, even). " + REBUILD),
    ("Strips", "int", "Geometry", False, "Strips in one panel (web m). " + REBUILD),
    ("Strip Width", "length", "Geometry", False, "Web w. " + REBUILD),
    ("Facet Length", "length", "Geometry", False, "Half the cut period (web l). " + REBUILD),
    ("Max Slat Angle", "angle", "Geometry", False, "Slat angle with the top bar at the top of its travel. " + REBUILD),
    ("Sheet Thickness", "length", "Geometry", False, "Drawn thickness of the sheet (1.5 mm or more). " + REBUILD),
    ("Facade Width", "length", "Geometry", False, "Calculated width over the end fins. Do not edit."),
    ("Facade Height", "length", "Geometry", False, "Calculated height of the fins. Do not edit."),
    ("Pattern Name", "text", "IdentityData", False, "Calculated. Do not edit."),
    ("Top Bars", "text", "IdentityData", False, "Calculated height of every top bar, storey by storey, left to right. Do not edit."),
    ("Open Front", "text", "IdentityData", False, "Calculated clear fraction seen straight on, over all panels. Do not edit."),
    ("Sheet Material", "material", "Materials", False, "Polycarbonate sheet. Updates immediately."),
    ("Bar Material", "material", "Materials", False, "Top and bottom bars. Updates immediately."),
    ("Fin Material", "material", "Materials", False, "Fins and motor covers. Updates immediately."),
    ("Cable Material", "material", "Materials", False, "Stainless cables. Updates immediately."),
    ("Show Fins", "yesno", "Visibility", True, "Show the fins and motor covers."),
    ("Show Cables", "yesno", "Visibility", True, "Show the vertical cables."),
    ("Fold Atlas Source", "text", "IdentityData", False, "Made by the Fold Atlas pyRevit buttons."),
]


# ---------- values ----------
def values_from_json(P):
    p, s, b = P["params"], P.get("state", {}), P.get("build", {})
    f = b.get("facade", {})
    return {
        "n": int(p["n"]), "m": int(p["m"]), "w": float(p["w"]), "l": float(p["l"]), "tmax": float(p["theta_max_deg"]),
        "pattern": int(f.get("pattern", 3)), "slat": float(s.get("theta_deg", p["theta_max_deg"])),
        "profile": float(f.get("sun_profile_deg", 60.0)), "phase": float(f.get("wave_phase_deg", 0.0)),
        "cols": int(f.get("columns", 7)), "storeys": int(f.get("storeys", 2)), "pitch": float(f.get("pitch", 1.26)),
        "storey": float(f.get("storey_height", 3.3)), "door": int(f.get("door_column", 4)),
        "base": float(f.get("base_height", 0.10)), "sheet": float(b.get("sheet_thickness", MIN_SHEET)),
    }


def values_from_symbol(symbol):
    def p(name):
        prm = symbol.LookupParameter(name)
        if prm is None:
            raise ValueError("this family type has no '%s' parameter" % name)
        return prm
    deg = lambda name: math.degrees(p(name).AsDouble())
    ln = lambda name: p(name).AsDouble() / FT
    return {
        "n": p("Facets Across").AsInteger(), "m": p("Strips").AsInteger(), "w": ln("Strip Width"), "l": ln("Facet Length"),
        "tmax": deg("Max Slat Angle"), "pattern": p("Pattern").AsInteger(), "slat": deg("Slat Angle"),
        "profile": deg("Sun Profile Angle"), "phase": deg("Wave Phase"), "cols": p("Columns").AsInteger(),
        "storeys": p("Storeys").AsInteger(), "pitch": ln("Column Pitch"), "storey": ln("Storey Height"),
        "door": p("Door Column").AsInteger(), "base": ln("Base Height"), "sheet": ln("Sheet Thickness"),
    }


def clamp(v, log):
    out = dict(v)
    out["n"] = max(2, min(12, int(out["n"]) // 2 * 2))
    out["m"] = max(6, min(60, int(out["m"])))
    out["w"] = max(0.02, min(0.15, out["w"]))
    out["l"] = max(0.05, min(0.5, out["l"]))
    out["tmax"] = max(10.0, min(70.0, out["tmax"]))
    out["pattern"] = max(0, min(3, int(out["pattern"])))
    out["slat"] = max(0.0, min(out["tmax"], out["slat"]))
    out["profile"] = max(0.0, min(90.0, out["profile"]))
    out["phase"] = out["phase"] % 360.0
    out["cols"] = max(1, min(12, int(out["cols"])))
    out["storeys"] = max(1, min(3, int(out["storeys"])))
    out["pitch"] = max(out["n"] * out["l"] + 0.02, min(3.0, out["pitch"]))
    out["storey"] = max(2.4, min(6.0, out["storey"]))
    out["door"] = max(0, min(out["cols"], int(out["door"])))
    out["base"] = max(0.04, min(0.5, out["base"]))
    out["sheet"] = max(MIN_SHEET, min(0.01, out["sheet"]))
    for k in sorted(v):
        if abs(float(v[k]) - float(out[k])) > 1e-9:
            log("note: %s was out of range and changed from %s to %s" % (k, v[k], out[k]))
    return out


def core_params(v, m=None):
    return {"n": v["n"], "m": int(m or v["m"]), "w": v["w"], "l": v["l"], "theta_max_deg": v["tmax"]}


def panel_fold(v, col, tier, m=None):
    """fold % of one panel under the chosen pattern (col 0-based from the left seen from outside)."""
    P = core_params(v, m)
    if v["pattern"] == 0:
        return 100.0 * v["slat"] / v["tmax"]
    if v["pattern"] == 1:
        return 100.0 * core.kirigami_sun_slat(v["profile"], v["tmax"], MARGIN) / v["tmax"]
    mode = "wave" if v["pattern"] == 2 else "door"
    door = (v["door"] - 1) if v["door"] > 0 else (v["cols"] - 1) / 2.0
    r = core.kirigami_facade_rise(mode, col, tier, v["cols"], door, v["phase"])
    return core.kirigami_fold_for_rise(P, r, m)


def door_strips(v):
    """Strips of the short panel over the door: it must reach no higher than the next storey's bottom bar."""
    room = v["storey"] + v["base"] - BAR[0] - (DOOR_HEAD + DOOR_GAP)
    return max(0, int(room * math.cos(math.radians(v["tmax"])) / v["w"]))


# ---------- pure geometry (no Revit; tested outside Revit) ----------
def _sub(a, b):
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]


def _add(a, b, k=1.0):
    return [a[0] + k * b[0], a[1] + k * b[1], a[2] + k * b[2]]


def _unit(a):
    ln = math.sqrt(sum(x * x for x in a))
    return [x / ln for x in a]


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def strip_profiles(G, n, w, ox, base, t):
    """One extrusion per strip: (closed profile points, direction b, depth w). World = (ox - x, -y, base + z).
    G from build_kirigami with n facets per strip and strip width w; t = sheet thickness."""
    th = G["theta"]
    b = [0.0, math.sin(th), math.cos(th)]             # core width vector (0, -s, c), turned half a turn
    out = []
    per = 2 * n                                       # two triangles per facet
    for j in range(len(G["panels"]) // per):
        nodes = []                                    # bottom edge of the strip: node - b w / 2 at every fold
        for k in range(n):
            A, B, _C, _ = G["panels"][j * per + 2 * k]
            if k == 0:
                nodes.append(A)
            nodes.append(B)
        P = [[ox - q[0], -q[1], base + q[2]] for q in nodes]
        nrm = []
        for k in range(n):
            seg = _sub(P[k + 1], P[k])
            nk = _unit([b[1] * seg[2] - b[2] * seg[1], b[2] * seg[0] - b[0] * seg[2], b[0] * seg[1] - b[1] * seg[0]])
            if nk[1] > 0:                                 # face the thickness outward (-Y)
                nk = [-x for x in nk]
            nrm.append(nk)
        miter = []
        for k in range(n + 1):
            if k == 0:
                miter.append(nrm[0])
            elif k == n:
                miter.append(nrm[-1])
            else:
                a, d = nrm[k - 1], nrm[k]
                den = 1.0 + _dot(a, d)
                miter.append([(a[i] + d[i]) / den for i in range(3)])
        front = [_add(P[k], miter[k], t / 2.0) for k in range(n + 1)]
        back = [_add(P[k], miter[k], -t / 2.0) for k in range(n + 1)]
        out.append((front + back[::-1], b, w))
    return out


def _box(lo, hi):
    """Bottom rectangle and height of an axis-aligned box."""
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    return ([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0]], z1 - z0)


def facade_parts(v):
    """Everything the family draws, in metres, ground at z = 0, the facade centred on x = 0, sheets on y = 0.

    Returns dict:
      panels  list of dicts: col, tier, fold, theta, base, top, m, strips (list from strip_profiles), open
      bars    list of boxes (rect, height); fins, covers likewise; cables list of (x, y, z0, length)
      width, height, tops (per storey, left to right)
    """
    cols, S, pitch = v["cols"], v["storey"], v["pitch"]
    half_bar = pitch / 2.0 - FIN[0] / 2.0
    panels, bars, cables = [], [], []
    door_m = door_strips(v)
    for t in range(v["storeys"]):
        for c in range(cols):
            ox = (c - (cols - 1) / 2.0) * pitch
            door = t == 0 and v["door"] > 0 and c == v["door"] - 1
            if door and door_m < 2:
                continue
            m = door_m if door else v["m"]
            base = (DOOR_HEAD + DOOR_GAP) if door else t * S + v["base"]
            f = panel_fold(v, c, t, m)
            G = core.build_kirigami(core_params(v, m), f)
            H = G["height"]
            panels.append({"col": c, "tier": t, "fold": f, "theta": G["theta"], "base": base, "top": base + H, "m": m,
                           "door": door, "G": G, "strips": strip_profiles(G, v["n"], v["w"], ox, base, v["sheet"]),
                           "open": math.sin(G["theta"]) ** 2, "area": G["width"] * H})
            bars.append(_box((ox - half_bar, -BAR[1] / 2, base - BAR[0]), (ox + half_bar, BAR[1] / 2, base)))
            bars.append(_box((ox - half_bar, -BAR[1] / 2, base + H), (ox + half_bar, BAR[1] / 2, base + H + BAR[0])))
            for k in range(v["n"] + 1):
                x = ox - (-v["n"] * G["lx"] / 2.0 + k * G["lx"])
                cables.append((x, 0.0, base - 0.02, H + 0.04))
    fin_top = v["storeys"] * S - 0.10
    fins, covers = [], []
    for c in range(cols + 1):
        x = (c - cols / 2.0) * pitch
        fins.append(_box((x - FIN[0] / 2, FIN[1], 0.0), (x + FIN[0] / 2, FIN[2], fin_top)))
        for t in range(v["storeys"]):
            z = min((t + 1) * S - COVER, fin_top - COVER - 0.02)
            covers.append(_box((x - FIN[0] / 2 - 0.002, FIN[1] - 0.002, z), (x + FIN[0] / 2 + 0.002, FIN[1] + 0.05, z + COVER)))
    tops = [[p["top"] for p in panels if p["tier"] == t] for t in range(v["storeys"])]
    area = sum(p["area"] for p in panels)
    open_front = sum(p["open"] * p["area"] for p in panels) / area if area else 0.0
    clash = [p for p in panels if p["top"] + BAR[0] > (p["tier"] + 1) * S + v["base"] - BAR[0] + 1e-9]
    return {"panels": panels, "bars": bars, "cables": cables, "fins": fins, "covers": covers,
            "width": cols * pitch + FIN[0], "height": fin_top, "tops": tops, "open": open_front, "clash": clash}


def pattern_name(v):
    name = PATTERNS[v["pattern"]]
    if v["pattern"] == 0:
        return "%s %.1f deg" % (name, v["slat"])
    if v["pattern"] == 1:
        return "%s (sun %.1f deg, slats %.1f deg)" % (name, v["profile"], core.kirigami_sun_slat(v["profile"], v["tmax"], MARGIN))
    if v["pattern"] == 2:
        return "%s (phase %.0f deg)" % (name, v["phase"])
    return name


def tops_text(parts):
    return " / ".join(" ".join("%.2f" % z for z in row) for row in parts["tops"])


# ---------- Revit ----------
def _xyz(p):
    return DB.XYZ(p[0] * FT, p[1] * FT, p[2] * FT)


def _round(fdoc, x, y, z, r, length):
    plane = DB.Plane.CreateByNormalAndOrigin(DB.XYZ(0, 0, 1), DB.XYZ(x * FT, y * FT, z * FT))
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

    parts = facade_parts(v)
    fm.Set(fp["Pattern"], int(v["pattern"]))
    fm.Set(fp["Slat Angle"], math.radians(v["slat"]))
    fm.Set(fp["Sun Profile Angle"], math.radians(v["profile"]))
    fm.Set(fp["Wave Phase"], math.radians(v["phase"]))
    fm.Set(fp["Columns"], int(v["cols"]))
    fm.Set(fp["Storeys"], int(v["storeys"]))
    fm.Set(fp["Column Pitch"], v["pitch"] * FT)
    fm.Set(fp["Storey Height"], v["storey"] * FT)
    fm.Set(fp["Door Column"], int(v["door"]))
    fm.Set(fp["Base Height"], v["base"] * FT)
    fm.Set(fp["Facets Across"], int(v["n"]))
    fm.Set(fp["Strips"], int(v["m"]))
    fm.Set(fp["Strip Width"], v["w"] * FT)
    fm.Set(fp["Facet Length"], v["l"] * FT)
    fm.Set(fp["Max Slat Angle"], math.radians(v["tmax"]))
    fm.Set(fp["Sheet Thickness"], v["sheet"] * FT)
    fm.Set(fp["Facade Width"], parts["width"] * FT)
    fm.Set(fp["Facade Height"], parts["height"] * FT)
    fm.Set(fp["Pattern Name"], pattern_name(v))
    fm.Set(fp["Top Bars"], tops_text(parts))
    fm.Set(fp["Open Front"], "%.0f%%" % (100 * parts["open"]))
    fm.Set(fp["Fold Atlas Source"], SOURCE)
    for pname, mname, rgb in (("Sheet Material", "FoldAtlas Polycarbonate White", (232, 232, 226)),
                              ("Bar Material", "FoldAtlas Aluminium", (196, 198, 202)),
                              ("Fin Material", "FoldAtlas Aluminium Fin", (176, 178, 182)),
                              ("Cable Material", "FoldAtlas Stainless", (168, 170, 172))):
        mid = fam.get_material(fdoc, mname, rgb)
        if pname in created:
            fm.Set(fp[pname], mid)
    for pname in ("Show Fins", "Show Cables"):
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

    up = DB.XYZ(0, 0, 1)
    for p in parts["panels"]:
        for pts, b, w in p["strips"]:
            make(lambda pts=pts, b=b, w=w: fam._extrude(fdoc, [_xyz(q) for q in pts], DB.XYZ(b[0], b[1], b[2]), w * FT),
                 "Sheet Material", "strip")
    for rect, h in parts["bars"]:
        make(lambda rect=rect, h=h: fam._extrude(fdoc, [_xyz(q) for q in rect], up, h * FT), "Bar Material", "bar")
    for rect, h in parts["fins"] + parts["covers"]:
        make(lambda rect=rect, h=h: fam._extrude(fdoc, [_xyz(q) for q in rect], up, h * FT), "Fin Material", "fin", show="Show Fins")
    for x, y, z0, ln in parts["cables"]:
        make(lambda x=x, y=y, z0=z0, ln=ln: _round(fdoc, x, y, z0, CABLE_R, ln), "Cable Material", "cable", show="Show Cables")

    log("pattern %s; %d columns x %d storeys at %.3f m, storey %.2f m, door column %d"
        % (pattern_name(v), v["cols"], v["storeys"], v["pitch"], v["storey"], v["door"]))
    log("panel n%d m%d w%.3f l%.3f, max %.1f deg, sheet %.1f mm; door panel %d strips"
        % (v["n"], v["m"], v["w"], v["l"], v["tmax"], v["sheet"] * 1000, door_strips(v)))
    log("facade %.3f x %.3f m, %d panels, open front %.1f %%" % (parts["width"], parts["height"], len(parts["panels"]), 100 * parts["open"]))
    log("top bars: %s" % tops_text(parts))
    log("solids made: %d, failed: %d" % (made[0], failed[0]))
    if first_error[0]:
        log("first error: %s" % first_error[0])
    if parts["clash"]:
        log("warning: %d top bars reach the next storey's bottom bar" % len(parts["clash"]))
    return parts, made[0], failed[0]


def summary(parts, v, made, failed, family_name):
    lines = [family_name,
             "Pattern: %s" % pattern_name(v),
             "Facade %.2f x %.2f m, %d panels, open front %.0f%%" % (parts["width"], parts["height"], len(parts["panels"]), 100 * parts["open"]),
             "Top bars (m), storey by storey: %s" % tops_text(parts),
             "Solids: %d" % made]
    if parts["clash"]:
        lines.append("Warning: some top bars reach the next storey. Use a larger Storey Height or a smaller Max Slat Angle.")
    if failed:
        lines.append("%d solids could not be made (see last_run.log)" % failed)
    lines.append("")
    lines.append("Materials, Show Fins and Show Cables update immediately.")
    lines.append("For Pattern, the angles and the sizes: change them in Type Properties,")
    lines.append("then press FoldAtlas > Update Family.")
    return "\n".join(lines)
