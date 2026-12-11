"""Fold Atlas - Kirigami fold-out display shelf: one cut-and-folded sheet that lifts into a honeycomb of cells.

Geometry comes from foldatlas_core.build_honeycomb (the same code the web uses). Model: rigid flats and walls,
zero thickness, every wall at the same angle phi. Design: 02_research/kirigami_shelf_설계.md

The sheet is N strips (ribbons) of depth d. Between two strips the sheet is cut through except along the flats that
become a double wall; there it is folded 180°, like an accordion, so the shelf is one piece. Inside a strip,
folds at the ends of every flat make the corrugation. Stored, the ribbons lie flat on each other (a long board).
Lifting the top opens the stack: the walls turn from 0° through regular hexagons (60°) to upright (90°), where
the cells are rectangles and the walls carry the load straight down.

Pose: low display shelf in front of a wall, cells open to the front. At 90° it is locked by the top and base
boards, pinned to the outer flats (they fix the flat spacing, and so every wall angle).

Build-up (ASSUMED, to be checked with a sample):
  sheet   polypropylene (PP-H) 6 mm; fold lines routed as living hinges, 0.5 mm left; the 180° folds as a 12 mm
          wide channel (two sheet thicknesses)
  double walls riveted (aluminium blind rivets 4.8 mm with washers, every 100 mm), so the two layers bend as one
  boards  birch plywood 18 mm, top and base, pinned to the outer flats with 4 quick-release pins each

Run (any Python 3):  python kirigami_shelf.py   -> prints a report, writes kirigami_shelf.json
"""
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "05_models", "revit", "FoldAtlas.extension", "lib"))
import foldatlas_core as core

P = {"F": 7, "N": 6, "a": 0.25, "b": 0.15, "d": 0.30, "phi_max_deg": 90}
G_ACC = 9.81
T = 0.006                  # PP sheet thickness (4 mm: walls safety 1.3 and floors sag 2.8 mm; 5 mm: sag 1.4 mm > limit)
PP_RHO = 905.0
E_SHORT = 1.4e9            # PP-H tensile modulus, short term
E_LONG = 0.45e9            # PP-H creep modulus after about a year under low stress: ASSUMED (check with the supplier)
PLY_T, PLY_RHO = 0.018, 620.0
CELL_KG = 8.0              # design load on one cell (display: ceramics, books on edge)
TRAY_KG = 5.0              # design load on one recessed tray in the top
TOP_KG = 15.0              # design load spread on the top board
SAFETY = 2.0               # on wall buckling, long term
SAG_LIMIT = 1 / 200.0      # cell floor deflection / span
STOCK = (3.0, 1.5)         # PP sheet size on the market (m): ASSUMED common stock
STOCK_MARGIN = 0.01
RIVET_HOLE = 0.005         # hole for the 4.8 mm blind rivets (the cutting sheet draws it)
RIVET_PITCH = 0.10         # rows of rivets across the depth, about the centre
RIVET_END = 0.06           # rivet columns this far in from the ends of a double wall (one column if the wall is short)
RIVET_EDGE = 0.03          # least distance from a rivet row to the strip edge


def cells(Pm):
    """Cells between ribbon i and i + 1 (row i): over the flats the two ribbons do NOT share.
    Even i share the odd (B) flats, so the cells are over the even (A) flats; odd i the other way round."""
    F, N = int(Pm["F"]), int(Pm["N"])
    rows = []
    for i in range(N - 1):
        ks = [k for k in range(F) if (k % 2 == 0) == (i % 2 == 0)]
        rows.append(ks)
    # the low flats of the top ribbon are recessed trays (odd ribbon: its B flats are low; even: its A flats)
    top = [k for k in range(F) if (k % 2 == 1) == ((N - 1) % 2 == 1)]
    return rows, top


def wall_loads(Pm):
    """Load (N) carried by the bottom wall of every column line, at phi = 90°. Line j is the left end of flat j
    (j = F: the right end of the last flat). A cell's load and its floor go half to each side line."""
    F, N, a, d = int(Pm["F"]), int(Pm["N"]), Pm["a"], Pm["d"]
    rows, top = cells(Pm)
    lines = [0.0] * (F + 1)
    flat_kg = 2 * a * d * T * PP_RHO                                      # a double flat (cell floor)
    wall_kg = Pm["b"] * d * T * PP_RHO
    for i, ks in enumerate(rows):
        if i == 0:
            continue                                                       # row 0 stands on the base board
        for k in ks:
            q = (CELL_KG + flat_kg) * G_ACC
            lines[k] += q / 2; lines[k + 1] += q / 2
    for k in top:
        q = (TRAY_KG + flat_kg / 2) * G_ACC
        lines[k] += q / 2; lines[k + 1] += q / 2
    board = (TOP_KG + F * a * d * PLY_T * PLY_RHO) * G_ACC                 # on the high flats of the top ribbon
    high = [k for k in range(F) if k not in top]
    for k in high:
        lines[k] += board / len(high) / 2; lines[k + 1] += board / len(high) / 2
    for j in range(F + 1):
        lines[j] += (N - 1) * wall_kg * G_ACC                              # the walls above in the same line
    return lines


def report():
    G = core.build_honeycomb(P, 100)
    closed = core.build_honeycomb(P, 0)
    F, N, a, b, d = P["F"], P["N"], P["a"], P["b"], P["d"]
    rows, top = cells(P)
    n_cells = sum(len(r) for r in rows)
    sheet_area = closed["flat_width"] * closed["flat_height"]
    sheet_kg = sheet_area * T * PP_RHO
    boards_kg = 2 * F * a * d * PLY_T * PLY_RHO
    # wall buckling: pinned-pinned plate strip, height b, width d
    I_wall = d * T ** 3 / 12
    p_cr_long, p_cr_short = math.pi ** 2 * E_LONG * I_wall / b ** 2, math.pi ** 2 * E_SHORT * I_wall / b ** 2
    loads = wall_loads(P)
    worst = max(loads)
    # cell floor: a double flat riveted into one 2t plate, simply supported over a, uniform load
    I_floor = d * (2 * T) ** 3 / 12
    w_cell = CELL_KG * G_ACC
    sag_long = 5 * w_cell * a ** 3 / (384 * E_LONG * I_floor)
    sag_short = 5 * w_cell * a ** 3 / (384 * E_SHORT * I_floor)
    stress = (w_cell * a / 8) / (d * (2 * T) ** 2 / 6)
    # stability: empty shelf, a push at the top edge
    total_kg = sheet_kg + boards_kg
    H = G["height"] + 2 * PLY_T
    tip_N = total_kg * G_ACC * (d / 2) / H
    # lifting the top board opens every ribbon: ribbon i rises (i + 0.5) / N as fast as the top
    lift_N = (sheet_kg * 0.5 + boards_kg / 2) * G_ACC
    per_sheet = int((STOCK[1] - 2 * STOCK_MARGIN) // d)
    sheets = -(-N // per_sheet)
    fits_length = closed["flat_width"] <= STOCK[0] - 2 * STOCK_MARGIN
    states = []
    for f in (0, 25, 50, 66.7, 75, 100):
        g = core.build_honeycomb(P, f)
        states.append({"fold": f, "phi_deg": round(math.degrees(g["phi"]), 1), "height": round(g["height"], 3),
                       "width": round(g["width"], 3), "cell_h": round(2 * g["h"], 3)})
    out = {
        "params": P, "thickness": T,
        "open": {"width": round(G["width"], 3), "height": round(G["height"], 3), "height_with_boards": round(H, 3), "depth": d,
                 "cell": [a, round(2 * G["h"], 3), d]},
        "closed": {"length": round(closed["width"], 3), "stack_thickness": round(N * 2 * T, 3)},
        "flat": [round(closed["flat_width"], 3), round(closed["flat_height"], 3)],
        "cells": n_cells, "rows": [len(r) for r in rows], "trays": len(top),
        "folds": sum(1 for c in G["creases"] if c[2] in ("mountain", "valley")),
        "bonds": sum(1 for c in G["creases"] if c[2].endswith("_bond")),
        "slits": sum(1 for c in G["creases"] if c[2] == "cut"),
        "sheet_kg": round(sheet_kg, 1), "boards_kg": round(boards_kg, 1), "total_kg": round(total_kg, 1),
        "wall": {"p_cr_long_N": round(p_cr_long), "p_cr_short_N": round(p_cr_short), "worst_N": round(worst),
                 "safety_long": round(p_cr_long / worst, 2), "lines_N": [round(x) for x in loads]},
        "floor": {"sag_long_mm": round(sag_long * 1000, 1), "sag_short_mm": round(sag_short * 1000, 1),
                  "limit_mm": round(a * SAG_LIMIT * 1000, 1), "stress_MPa": round(stress / 1e6, 2)},
        "load": {"cell_kg": CELL_KG, "tray_kg": TRAY_KG, "top_kg": TOP_KG},
        "tip_N": round(tip_N), "lift_N": round(lift_N),
        "stock": {"size": STOCK, "ribbons_per_sheet": per_sheet, "sheets": sheets, "fits_length": fits_length},
        "states": states,
    }
    return out


if __name__ == "__main__":
    R = report()
    o, c = R["open"], R["closed"]
    print("Kirigami fold-out shelf  F%d N%d a%.2f b%.2f d%.2f, PP %.0f mm" % (P["F"], P["N"], P["a"], P["b"], P["d"], T * 1000))
    print("open (90°): %.2f wide x %.2f high (%.2f with boards) x %.2f deep; %d cells %.2f x %.2f x %.2f (rows %s) + %d trays on top" % (
        o["width"], o["height"], o["height_with_boards"], o["depth"], R["cells"], *o["cell"], R["rows"], R["trays"]))
    print("closed: %.2f m long, stack %.0f mm; flat sheet %.2f x %.2f m; %d folds, %d 180° bonds, %d slits" % (
        c["length"], c["stack_thickness"] * 1000, *R["flat"], R["folds"], R["bonds"], R["slits"]))
    s = R["stock"]
    print("stock %.1f x %.1f m: %d ribbons per sheet -> %d sheets, ribbon fits the length: %s" % (*s["size"], s["ribbons_per_sheet"], s["sheets"], s["fits_length"]))
    print("mass: sheet %.1f kg, boards %.1f kg, total %.1f kg; lift to open %.0f N; push to tip it over (empty) %.0f N" % (
        R["sheet_kg"], R["boards_kg"], R["total_kg"], R["lift_N"], R["tip_N"]))
    w, f = R["wall"], R["floor"]
    print("walls: buckling %d N (long term) / %d N (short), worst bottom wall %d N -> safety %.2f; lines %s" % (
        w["p_cr_long_N"], w["p_cr_short_N"], w["worst_N"], w["safety_long"], w["lines_N"]))
    print("cell floor %.0f kg: sag %.1f mm long term (%.1f short), limit %.1f mm; stress %.2f MPa" % (
        CELL_KG, f["sag_long_mm"], f["sag_short_mm"], f["limit_mm"], f["stress_MPa"]))
    for st in R["states"]:
        print("  fold %5.1f%%  phi %4.1f°  height %.3f  width %.3f  cell height %.3f" % (st["fold"], st["phi_deg"], st["height"], st["width"], st["cell_h"]))
    with open(os.path.join(HERE, "kirigami_shelf.json"), "w", encoding="utf-8") as fh:
        json.dump(R, fh, ensure_ascii=False, indent=1)
