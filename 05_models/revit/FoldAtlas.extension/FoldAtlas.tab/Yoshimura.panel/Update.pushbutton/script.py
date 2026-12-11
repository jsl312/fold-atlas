# -*- coding: utf-8 -*-
"""Fold Atlas - rebuild a partition family from its own Revit parameters.

Select a placed FoldAtlas Partition (or pick one from the list), change Arch Angle,
Modules, Rows, Module Width, Panel Base Angle or Pieces in Type Properties, then press
this button. The family is rebuilt and reloaded; every instance of it updates.

Writes 05_models/revit/last_run.log. The pyRevit output window is not used.
"""
from __future__ import division
import traceback

from pyrevit import revit, DB, forms
from Autodesk.Revit.UI import TaskDialog

import foldatlas_family as fam
import foldatlas_canopy as can
import foldatlas_pendant as pen
import foldatlas_stool as stool
import foldatlas_facade as fac
import foldatlas_shelf as shelf
import foldatlas_curtain as curtain

__title__ = "Update\nFamily"
__author__ = "Fold Atlas"

doc = revit.doc
uidoc = revit.uidoc
log = fam.Log("Fold Atlas: update family")


def builder(family):
    """The module that builds this family: partition (foldatlas_family), canopy (foldatlas_canopy)
    Kresling pendant (foldatlas_pendant), Kresling stool table (foldatlas_stool), Kirigami facade (foldatlas_facade), Kirigami shelf (foldatlas_shelf) or Miura curtain (foldatlas_curtain)."""
    if family is None:
        return None
    if family.Name.startswith(curtain.PREFIX):
        return curtain
    if family.Name.startswith(shelf.PREFIX):
        return shelf
    if family.Name.startswith(fac.PREFIX):
        return fac
    if family.Name.startswith(stool.PREFIX):
        return stool
    if family.Name.startswith(pen.PREFIX):
        return pen
    if family.Name.startswith(can.PREFIX):
        return can
    if family.Name.startswith(fam.PREFIX):
        return fam
    return None


def ours(family):
    return builder(family) is not None


def choose_symbol():
    for eid in uidoc.Selection.GetElementIds():
        el = doc.GetElement(eid)
        if isinstance(el, DB.FamilyInstance) and ours(el.Symbol.Family):
            return el.Symbol
        if isinstance(el, DB.FamilySymbol) and ours(el.Family):
            return el
    families = [f for f in DB.FilteredElementCollector(doc).OfClass(DB.Family) if ours(f)]
    if not families:
        return None
    if len(families) == 1:
        chosen = families[0]
    else:
        names = sorted([f.Name for f in families])
        pick = forms.SelectFromList.show(names, title="Which Fold Atlas family?", multiselect=False)
        if not pick:
            return None
        chosen = [f for f in families if f.Name == pick][0]
    return doc.GetElement(list(chosen.GetFamilySymbolIds())[0])


def run():
    try:
        log("Revit %s, build %s" % (doc.Application.VersionNumber, doc.Application.VersionBuild))
    except Exception:
        pass
    symbol = choose_symbol()
    if symbol is None:
        log("no Fold Atlas family in this project")
        return "There is no Fold Atlas family in this project.\nPress FoldAtlas > Partition Family, Canopy Family, Pendant Family, Stool Family, Facade Family, Shelf Family or Curtain Family first."
    family = symbol.Family
    mod = builder(family)
    family_name = family.Name                # the Family object is replaced by the reload; keep its name now
    type_name = fam.element_name(symbol)
    log("family: %s, type: %s" % (family_name, type_name))
    notes = []

    def clamp_log(msg):
        log(msg)
        notes.append(msg.replace("note: ", ""))
    v = mod.clamp(mod.values_from_symbol(symbol), clamp_log)

    fdoc = doc.EditFamily(family)
    try:
        tx = DB.Transaction(fdoc, "Fold Atlas: rebuild family")
        tx.Start()
        try:
            G, made, failed = mod.build_geometry(fdoc, v, log, type_name=type_name or None)
            tx.Commit()
        except Exception:
            tx.RollBack()
            raise
        fam.save_family(fdoc, family_name, log)
        fdoc.LoadFamily(doc, fam.LoadOptions())
    finally:
        fdoc.Close(False)
    log("reloaded family: %s" % family_name)
    text = mod.summary(G, v, made, failed, family_name)
    if notes:
        head = ["Some values were out of range and were changed:"] + ["  " + n for n in notes]
        if mod is can and any(n.startswith("arch ") for n in notes):
            head.append("The canopy's grooves close at 120 degrees, so a larger Arch Angle gives the same shape.")
            head.append("Use 30 to 120 degrees to see the canopy change (for example 90).")
        text = "\n".join(head) + "\n\n" + text
    return text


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
        TaskDialog.Show("Fold Atlas - Update Family", message)
    except Exception:
        pass
