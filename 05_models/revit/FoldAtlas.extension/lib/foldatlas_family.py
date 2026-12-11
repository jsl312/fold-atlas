# -*- coding: utf-8 -*-
"""Fold Atlas - Revit family builder for the Yoshimura curved partition.

Builds a loadable Generic Model family whose parameters are visible in Revit:

  Updates immediately inside Revit (native)
    Thickness, Panel Material, Shoe Material, Cap Material, Show Floor Shoe, Show Top Cap
  Updates when you press FoldAtlas > Update Family
    Arch Angle, Modules, Rows, Module Width, Panel Base Angle, Pieces
  Calculated (read them, do not edit)
    Span, Height, Plan Depth

Every panel is an extrusion whose length is bound to Thickness and whose material
is bound to Panel Material, so those two follow the family parameters natively.
The folded shape itself depends on trigonometry over 120 panels, so it is rebuilt
by script.
"""
from __future__ import division
import io
import os
import math
import datetime

from pyrevit import DB

import foldatlas_core as core

FT = 1.0 / 0.3048                       # metres -> Revit internal feet
PREFIX = "FoldAtlas Partition"
SOURCE = "Fold Atlas / yoshimura / partition"
SHOE = (0.06, 0.03)                     # width, height in metres
CAP = (0.024, 0.016)

HERE = os.path.dirname(os.path.abspath(__file__))
REVIT_DIR = os.path.normpath(os.path.join(HERE, "..", ".."))
FAMILY_DIR = os.path.join(REVIT_DIR, "families")
LOG_PATH = os.path.join(REVIT_DIR, "last_run.log")

REBUILD = "Change, then press FoldAtlas > Update Family."
PARAMS = [
    # name, kind, group, is_instance, description
    ("Arch Angle", "angle", "Geometry", False, "How far the sheet is folded (20 to 180 degrees). " + REBUILD),
    ("Modules", "int", "Geometry", False, "Modules across the span. " + REBUILD),
    ("Rows", "int", "Geometry", False, "Rows of panels from floor to top. " + REBUILD),
    ("Module Width", "length", "Geometry", False, "Width of one module on the flat sheet. " + REBUILD),
    ("Panel Base Angle", "angle", "Geometry", False, "Base angle of the triangular panels (20 to 55 degrees). " + REBUILD),
    ("Pieces", "int", "Geometry", False, "Equal pieces, split by vertical seams. " + REBUILD),
    ("Thickness", "length", "Geometry", False, "Panel thickness. Updates immediately."),
    ("Span", "length", "Geometry", False, "Calculated width of the folded partition. Do not edit."),
    ("Height", "length", "Geometry", False, "Calculated height. Do not edit."),
    ("Plan Depth", "length", "Geometry", False, "Calculated depth in plan. Do not edit."),
    ("Panel Material", "material", "Materials", False, "Felt panels. Updates immediately."),
    ("Shoe Material", "material", "Materials", False, "Floor shoe. Updates immediately."),
    ("Cap Material", "material", "Materials", False, "Top cap. Updates immediately."),
    ("Show Floor Shoe", "yesno", "Visibility", True, "Show the floor shoe."),
    ("Show Top Cap", "yesno", "Visibility", True, "Show the top cap."),
    ("Fold Atlas Source", "text", "IdentityData", False, "Made by the Fold Atlas pyRevit buttons."),
]


# ---------- log ----------
class Log(object):
    def __init__(self, title):
        self.lines = [u"%s  %s" % (title, datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))]

    def __call__(self, text):
        self.lines.append(u"%s" % text)

    def write(self):
        try:
            with io.open(LOG_PATH, "w", encoding="utf-8") as f:
                f.write(u"\n".join(self.lines) + u"\n")
        except Exception:
            pass


# ---------- family loading ----------
class LoadOptions(DB.IFamilyLoadOptions):
    def OnFamilyFound(self, familyInUse, overwriteParameterValues):
        overwriteParameterValues.Value = True
        return True

    def OnSharedFamilyFound(self, sharedFamily, familyInUse, source, overwriteParameterValues):
        source.Value = DB.FamilySource.Family
        overwriteParameterValues.Value = True
        return True


def find_template(app, log):
    """Generic Model (metric) family template, in any language."""
    roots = []
    try:
        if app.FamilyTemplatePath:
            roots.append(app.FamilyTemplatePath)
    except Exception:
        pass
    try:
        roots.append(os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"),
                                  "Autodesk", "RVT %s" % app.VersionNumber, "Family Templates"))
    except Exception:
        pass
    keys = [u"metric generic model.rft", u"미터법 일반 모델.rft", u"generic model.rft", u"일반 모델.rft"]
    found = []
    for root in roots:
        if not root or not os.path.isdir(root):
            continue
        for folder, _dirs, files in os.walk(root):
            for name in files:
                low = name.lower()
                for rank, key in enumerate(keys):
                    if low == key:
                        found.append((rank, os.path.join(folder, name)))
    log("template roots: %s" % ", ".join([r for r in roots if r]))
    if not found:
        return None
    found.sort()
    return found[0][1]


def element_name(el):
    """Name of a Revit element. On IronPython, FamilySymbol.Name raises AttributeError, so read it another way."""
    try:
        return DB.Element.Name.GetValue(el)
    except Exception:
        pass
    try:
        return DB.Element.Name.__get__(el)
    except Exception:
        pass
    for bip in (DB.BuiltInParameter.SYMBOL_NAME_PARAM, DB.BuiltInParameter.ALL_MODEL_TYPE_NAME):
        try:
            prm = el.get_Parameter(bip)
            if prm is not None and prm.AsString():
                return prm.AsString()
        except Exception:
            pass
    return ""


def next_family_name(doc, prefix=None):
    prefix = prefix or PREFIX
    used = set()
    for fam in DB.FilteredElementCollector(doc).OfClass(DB.Family):
        used.add(fam.Name)
    i = 1
    while "%s %02d" % (prefix, i) in used:
        i += 1
    return "%s %02d" % (prefix, i)


def save_family(fdoc, name, log):
    try:
        if not os.path.isdir(FAMILY_DIR):
            os.makedirs(FAMILY_DIR)
        path = os.path.join(FAMILY_DIR, name + ".rfa")
        opts = DB.SaveAsOptions()
        opts.OverwriteExistingFile = True
        fdoc.SaveAs(path, opts)
        log("saved family file: %s" % path)
        return path
    except Exception as err:
        log("note: could not save the .rfa file: %s" % err)
        return None


# ---------- parameters ----------
def _spec(kind):
    S = DB.SpecTypeId
    if kind == "angle":
        return S.Angle
    if kind == "length":
        return S.Length
    if kind == "int":
        return S.Int.Integer
    if kind == "material":
        return S.Reference.Material
    if kind == "yesno":
        return S.Boolean.YesNo
    return S.String.Text


def _group(name):
    return getattr(DB.GroupTypeId, name, DB.GroupTypeId.Geometry)


def ensure_params(fdoc, log, params=None):
    fm = fdoc.FamilyManager
    if fm.CurrentType is None:
        fm.NewType("Default")
    have = {}
    for p in fm.Parameters:
        have[p.Definition.Name] = p
    created = set()
    for name, kind, group, inst, desc in (params or PARAMS):
        if name in have:
            continue
        p = fm.AddParameter(name, _group(group), _spec(kind), inst)
        try:
            fm.SetDescription(p, desc)
        except Exception:
            pass
        have[name] = p
        created.add(name)
    if created:
        log("added parameters: %s" % ", ".join(sorted(created)))
    return have, created


def get_material(fdoc, name, rgb):
    for mat in DB.FilteredElementCollector(fdoc).OfClass(DB.Material):
        if mat.Name == name:
            return mat.Id
    mid = DB.Material.Create(fdoc, name)
    fdoc.GetElement(mid).Color = DB.Color(rgb[0], rgb[1], rgb[2])
    return mid


# ---------- values ----------
def values_from_json(P):
    build = P.get("build", {})
    return {
        "n": int(P["params"]["n"]), "m": int(P["params"]["m"]), "a": float(P["params"]["a"]),
        "alpha": float(P["params"]["alpha_deg"]), "arch": float(P["state"]["arch_deg"]),
        "pieces": int(build.get("pieces", 4)), "thickness": float(build.get("thickness", 0.012)),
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
    }


def clamp(v, log):
    out = dict(v)
    out["arch"] = max(20.0, min(180.0, out["arch"]))
    out["alpha"] = max(20.0, min(55.0, out["alpha"]))
    out["n"] = max(2, min(24, int(out["n"])))
    out["m"] = max(1, min(24, int(out["m"])))
    out["a"] = max(0.1, min(5.0, out["a"]))
    out["pieces"] = max(1, min(out["n"], int(out["pieces"])))
    out["thickness"] = max(0.002, min(0.1, out["thickness"]))
    for k in sorted(v):
        if abs(float(v[k]) - float(out[k])) > 1e-9:
            log("note: %s was out of range and changed from %s to %s" % (k, v[k], out[k]))
    return out


# ---------- geometry ----------
def _xyz(p):
    return DB.XYZ(p[0] * FT, p[1] * FT, p[2] * FT)


def _extrude(fdoc, pts, normal, depth):
    plane = DB.Plane.CreateByNormalAndOrigin(normal, pts[0])
    sketch = DB.SketchPlane.Create(fdoc, plane)
    loop = DB.CurveArray()
    for i in range(len(pts)):
        loop.Append(DB.Line.CreateBound(pts[i], pts[(i + 1) % len(pts)]))
    profile = DB.CurveArrArray()
    profile.Append(loop)
    return fdoc.FamilyCreate.NewExtrusion(True, profile, sketch, depth)


def _bind(fm, element, bip, fparam):
    prm = element.get_Parameter(bip)
    if prm is not None and fparam is not None:
        fm.AssociateElementParameterToFamilyParameter(prm, fparam)


def build_geometry(fdoc, v, log, type_name=None):
    """Rebuild every solid of the family from the values v. Call inside a transaction on fdoc."""
    fm = fdoc.FamilyManager
    fp, created = ensure_params(fdoc, log)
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

    fm.Set(fp["Arch Angle"], math.radians(v["arch"]))
    fm.Set(fp["Modules"], int(v["n"]))
    fm.Set(fp["Rows"], int(v["m"]))
    fm.Set(fp["Module Width"], v["a"] * FT)
    fm.Set(fp["Panel Base Angle"], math.radians(v["alpha"]))
    fm.Set(fp["Pieces"], int(v["pieces"]))
    fm.Set(fp["Thickness"], v["thickness"] * FT)
    fm.Set(fp["Span"], G["span"] * FT)
    fm.Set(fp["Height"], G["height"] * FT)
    fm.Set(fp["Plan Depth"], G["depth"] * FT)
    fm.Set(fp["Fold Atlas Source"], SOURCE)
    defaults = [("Panel Material", "FoldAtlas PET Felt 12mm", (36, 110, 148)),
                ("Shoe Material", "FoldAtlas Steel Shoe", (28, 29, 31)),
                ("Cap Material", "FoldAtlas Aluminium Cap", (190, 192, 195))]
    for pname, mname, rgb in defaults:
        mid = get_material(fdoc, mname, rgb)
        if pname in created:
            fm.Set(fp[pname], mid)
    for pname in ("Show Floor Shoe", "Show Top Cap"):
        if pname in created:
            fm.Set(fp[pname], 1)

    BIP = DB.BuiltInParameter
    made, failed, first_error = 0, 0, None
    for n, pts, _pc in core.panel_frames(G, v["thickness"]):
        try:
            ext = _extrude(fdoc, [_xyz(p) for p in pts], DB.XYZ(n[0], n[1], n[2]), v["thickness"] * FT)
            _bind(fm, ext, BIP.EXTRUSION_END_PARAM, fp["Thickness"])
            _bind(fm, ext, BIP.MATERIAL_ID_PARAM, fp["Panel Material"])
            made += 1
        except Exception as err:
            failed += 1
            if first_error is None:
                first_error = "panel: %s" % err

    up = DB.XYZ(0, 0, 1)
    rails = [(G["bottom"], SHOE, 0.0, "Shoe Material", "Show Floor Shoe"),
             (G["top"], CAP, G["height"] - CAP[1] * 0.4, "Cap Material", "Show Top Cap")]
    for line, (width, height), z0, mat_name, show_name in rails:
        for quad in core.rail_boxes(line, width, G["per"], v["n"]):
            try:
                ext = _extrude(fdoc, [DB.XYZ(q[0] * FT, q[1] * FT, z0 * FT) for q in quad], up, height * FT)
                _bind(fm, ext, BIP.MATERIAL_ID_PARAM, fp[mat_name])
                _bind(fm, ext, BIP.IS_VISIBLE_PARAM, fp[show_name])
                made += 1
            except Exception as err:
                failed += 1
                if first_error is None:
                    first_error = "rail: %s" % err

    log("arch %.2f deg, modules %d, rows %d, module width %.3f m, base angle %.1f deg, pieces %d, thickness %.1f mm"
        % (v["arch"], v["n"], v["m"], v["a"], v["alpha"], v["pieces"], v["thickness"] * 1000))
    log("span %.4f m, height %.4f m, plan depth %.4f m" % (G["span"], G["height"], G["depth"]))
    log("solids made: %d, failed: %d" % (made, failed))
    if first_error:
        log("first error: %s" % first_error)
    return G, made, failed


def summary(G, v, made, failed, family_name):
    lines = [family_name,
             "Arch angle %.1f deg" % v["arch"],
             "Width x height: %.3f x %.3f m, plan depth %.3f m" % (G["span"], G["height"], G["depth"]),
             "Solids: %d" % made]
    if failed:
        lines.append("%d solids could not be made (see last_run.log)" % failed)
    lines.append("")
    lines.append("Thickness, materials and visibility update immediately.")
    lines.append("For Arch Angle, Modules, Rows, Module Width, Panel Base Angle and Pieces:")
    lines.append("change them in Type Properties, then press FoldAtlas > Update Family.")
    return "\n".join(lines)
