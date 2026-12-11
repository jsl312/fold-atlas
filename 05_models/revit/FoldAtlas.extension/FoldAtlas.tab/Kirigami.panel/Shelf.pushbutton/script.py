# -*- coding: utf-8 -*-
"""Fold Atlas - make the Kirigami fold-out display shelf as a Revit family and place it.

Reads a fold-atlas/1 parameter file (04_patterns/kirigami/kirigami_shelf.json, or the file saved from the web
page), builds a Generic Model family ("FoldAtlas Shelf 01", "02", ...), saves the .rfa into
05_models/revit/families, loads it into the project and places one instance at the origin of the active level.
The base board stands on the level; the back (wall side) is +Y, the cells open to -Y.

Writes 05_models/revit/last_run.log. The pyRevit output window is not used.
"""
from __future__ import division
import io
import json
import traceback

from pyrevit import revit, DB, forms
from Autodesk.Revit.UI import TaskDialog

import foldatlas_family as fam
import foldatlas_shelf as shelf

__title__ = "Shelf\nFamily"
__author__ = "Fold Atlas"

doc = revit.doc
app = doc.Application
log = fam.Log("Fold Atlas: make fold-out shelf family")


def pick_level():
    level = getattr(doc.ActiveView, "GenLevel", None)
    if level is not None:
        return level
    levels = sorted(list(DB.FilteredElementCollector(doc).OfClass(DB.Level)), key=lambda l: l.Elevation)
    return levels[0] if levels else None


def run():
    try:
        log("Revit %s, build %s" % (app.VersionNumber, app.VersionBuild))
    except Exception:
        pass
    if doc.IsFamilyDocument:
        raise ValueError("open a project (.rvt), not a family")

    path = forms.pick_file(file_ext="json", title="Fold Atlas parameter file (kirigami_shelf.json)")
    if not path:
        log("cancelled: no file chosen")
        return None
    log("parameter file: %s" % path)
    with io.open(path, encoding="utf-8") as f:
        P = json.load(f)
    if P.get("schema") != "fold-atlas/1" or P.get("pattern") != "kirigami":
        raise ValueError("not a fold-atlas/1 Kirigami parameter file")
    if P.get("element") != "shelf":
        raise ValueError("this is a '%s' file; use the shelf file (kirigami_shelf.json)" % P.get("element"))
    v = shelf.clamp(shelf.values_from_json(P), log)

    template = fam.find_template(app, log)
    if template is None:
        log("no Generic Model template found automatically")
        template = forms.pick_file(file_ext="rft", title="Pick the Generic Model family template (.rft)")
        if not template:
            log("cancelled: no template")
            return None
    log("template: %s" % template)

    name = fam.next_family_name(doc, shelf.PREFIX)
    fdoc = app.NewFamilyDocument(template)
    try:
        tx = DB.Transaction(fdoc, "Fold Atlas: build shelf family")
        tx.Start()
        try:
            parts, made, failed = shelf.build_geometry(fdoc, v, log)
            tx.Commit()
        except Exception:
            tx.RollBack()
            raise
        fam.save_family(fdoc, name, log)
        family = fdoc.LoadFamily(doc, fam.LoadOptions())
    finally:
        fdoc.Close(False)
    if family is None:
        raise ValueError("the family could not be loaded into the project")
    log("loaded family: %s" % family.Name)

    tx = DB.Transaction(doc, "Fold Atlas: place shelf family")
    tx.Start()
    try:
        symbol = doc.GetElement(list(family.GetFamilySymbolIds())[0])
        if not symbol.IsActive:
            symbol.Activate()
            doc.Regenerate()
        level = pick_level()
        nonstruct = DB.Structure.StructuralType.NonStructural
        try:
            inst = doc.Create.NewFamilyInstance(DB.XYZ(0, 0, 0), symbol, level, nonstruct)
        except Exception as err:
            log("note: placing on a level failed (%s), placing without one" % err)
            inst = doc.Create.NewFamilyInstance(DB.XYZ(0, 0, 0), symbol, nonstruct)
        log("placed instance %s on level %s" % (inst.Id, level.Name if level is not None else "-"))
        tx.Commit()
    except Exception:
        tx.RollBack()
        raise
    return shelf.summary(parts, v, made, failed, family.Name)


message = None
try:
    message = run()
    log("OK")
except Exception:
    log("ERROR")
    log(traceback.format_exc())
    message = "Something went wrong. The details are in:\n" + fam.LOG_PATH
log.write()
if message:
    try:
        TaskDialog.Show("Fold Atlas - Shelf Family", message)
    except Exception:
        pass
