# -*- coding: utf-8 -*-
"""Fold Atlas - make the Yoshimura curved partition as a Revit family and place it.

Reads a fold-atlas/1 parameter file, builds a Generic Model family
("FoldAtlas Partition 01", "02", ...), saves the .rfa into 05_models/revit/families,
loads it into the project and places one instance at the origin.
Each press makes a new family, so partitions with different shapes can live side by side.

Writes 05_models/revit/last_run.log. The pyRevit output window is not used.
"""
from __future__ import division
import io
import json
import traceback

from pyrevit import revit, DB, forms
from Autodesk.Revit.UI import TaskDialog

import foldatlas_family as fam

__title__ = "Partition\nFamily"
__author__ = "Fold Atlas"

doc = revit.doc
app = doc.Application
log = fam.Log("Fold Atlas: make partition family")


def pick_level():
    view = doc.ActiveView
    level = getattr(view, "GenLevel", None)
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

    path = forms.pick_file(file_ext="json", title="Fold Atlas parameter file (yoshimura_partition.json)")
    if not path:
        log("cancelled: no file chosen")
        return None
    log("parameter file: %s" % path)
    with io.open(path, encoding="utf-8") as f:
        P = json.load(f)
    if P.get("schema") != "fold-atlas/1" or P.get("pattern") != "yoshimura":
        raise ValueError("not a fold-atlas/1 Yoshimura parameter file")
    v = fam.clamp(fam.values_from_json(P), log)

    template = fam.find_template(app, log)
    if template is None:
        log("no Generic Model template found automatically")
        template = forms.pick_file(file_ext="rft", title="Pick the Generic Model family template (.rft)")
        if not template:
            log("cancelled: no template")
            return None
    log("template: %s" % template)

    name = fam.next_family_name(doc)
    fdoc = app.NewFamilyDocument(template)
    try:
        tx = DB.Transaction(fdoc, "Fold Atlas: build family")
        tx.Start()
        try:
            G, made, failed = fam.build_geometry(fdoc, v, log)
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

    tx = DB.Transaction(doc, "Fold Atlas: place partition family")
    tx.Start()
    try:
        old = []
        for el in DB.FilteredElementCollector(doc).OfClass(DB.DirectShape):
            try:
                if el.ApplicationId == "FoldAtlas":
                    old.append(el.Id)
            except Exception:
                pass
        for eid in old:
            doc.Delete(eid)
        if old:
            log("removed %d geometry objects made by the old button" % len(old))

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

    if abs(v["arch"] - float(P["state"]["arch_deg"])) < 1e-6:
        log("span vs web value: %+.4f m" % (G["span"] - float(P["derived"]["span"])))
    return fam.summary(G, v, made, failed, family.Name)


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
        TaskDialog.Show("Fold Atlas - Partition Family", message)
    except Exception:
        pass
