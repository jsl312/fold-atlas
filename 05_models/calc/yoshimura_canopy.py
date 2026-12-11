"""Fold Atlas - Yoshimura ceiling canopy, hung by its two long edges and bulging down like a sail.

Geometry comes from foldatlas_core (the same code the web, Blender and Revit use).
Pose: the two long edges are the highest line, the crown line hangs lowest (core.canopy_world).

How it holds its shape: hung only by the edges, the weight pulls the middle down and folds the sheet
further, until the grooves close. The groove width therefore sets the arch angle; no wire has to
hold the angle. Once the grooves are closed the sheet is locked and hangs as one rigid piece.

Run (any Python 3):  python yoshimura_canopy.py   -> prints a report, writes yoshimura_canopy.json
"""
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "05_models", "revit", "FoldAtlas.extension", "lib"))
import foldatlas_core as core

P = {"n": 8, "m": 12, "a": 0.6, "alpha_deg": 35}
ARCH = 120.0                         # design arch: the grooves are cut to close here
T = 0.009                            # felt thickness
HINGE = 0.0015                       # felt left under the groove = the hinge
FELT_KG_M2 = 1.8                     # 9 mm PET felt (maker data ~1.65-1.9 kg/m2, upper side)
HARDWARE_KG = 1.5                    # hanger plates, magnets, wire ends (allowance)
G = 9.81
CEILING = 4.50                       # the canopy hall (04_patterns/yoshimura/canopy_hall.json)
EDGE = 4.15                          # height of the two hung edges
REACH_JUMP = 1.85 * 1.33 + 0.40      # tall adult, arm up, light jump


def sub(u, v): return [u[i] - v[i] for i in range(3)]
def cross(u, v): return [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
def dot(u, v): return sum(u[i] * v[i] for i in range(3))
def unit(u):
    k = math.sqrt(dot(u, u)); return [x / k for x in u]


def fold_angles(arch):
    """Largest fold angle of diagonal and horizontal creases (degrees; 0 = flat)."""
    Gm = core.build_partition(P, arch, 1)
    edges = {}
    for p0, p1, p2, _ in Gm["panels"]:
        nrm = unit(cross(sub(p1, p0), sub(p2, p0)))
        c = [(p0[i] + p1[i] + p2[i]) / 3 for i in range(3)]
        ax = Gm["axis"]
        if nrm[0] * (c[0] - ax[0]) + nrm[1] * (c[1] - ax[1]) < 0:
            nrm = [-x for x in nrm]
        for a, b in ((p0, p1), (p1, p2), (p2, p0)):
            k = tuple(sorted((tuple(round(x, 7) for x in a), tuple(round(x, 7) for x in b))))
            edges.setdefault(k, []).append(nrm)
    diag = horiz = 0.0
    for (a, b), ns in edges.items():
        if len(ns) != 2:
            continue
        ang = math.degrees(math.acos(max(-1.0, min(1.0, dot(ns[0], ns[1])))))
        if abs(a[2] - b[2]) < 1e-6:
            horiz = max(horiz, ang)
        else:
            diag = max(diag, ang)
    return diag, horiz


def groove(angle_deg):
    """V-groove width that closes exactly at this fold angle."""
    return 2 * (T - HINGE) * math.tan(math.radians(angle_deg) / 2)


def cg_below_edges(arch):
    """How far the centre of mass hangs below the two hung edges (metres), and the geometry."""
    Gm = core.build_partition(P, arch, 1)
    A = cy = 0.0
    for p0, p1, p2, _ in Gm["panels"]:
        c = cross(sub(p1, p0), sub(p2, p0))
        da = 0.5 * math.sqrt(dot(c, c))
        A += da
        cy += da * (p0[1] + p1[1] + p2[1]) / 3
    # core Y: edges at -depth/2, crown at +depth/2; hung upside down, the crown is lowest
    return cy / A + Gm["depth"] / 2, Gm


sheet = core.build_partition(P, ARCH, 1)
sheet_area = sheet["sheet_w"] * sheet["sheet_l"]
mass = sheet_area * FELT_KG_M2 + HARDWARE_KG
W = mass * G
rows_hang = core.canopy_rows(P["m"])
n_wires = 2 * len(rows_hang)

rows = []
for arch in (90, 100, 110, 120):
    cg, Gm = cg_below_edges(arch)
    # does folding further lower the centre of mass?  then gravity keeps folding until the grooves close
    closes = cg_below_edges(arch + 0.5)[0] > cg_below_edges(arch - 0.5)[0]
    d, hz = fold_angles(arch)
    rows.append({"arch": arch, "span": Gm["span"], "depth": Gm["depth"], "length": Gm["height"],
                 "cg_below_edges": cg, "closes_by_weight": closes,
                 "fold_diag": d, "fold_horiz": hz, "groove_diag_mm": groove(d) * 1000, "groove_horiz_mm": groove(hz) * 1000,
                 "lowest": EDGE - Gm["depth"], "crease_depth_cm": 100 * (P["a"] / 2) * math.tan(math.radians(arch) / P["n"] / 4)})

design = next(r for r in rows if r["arch"] == ARCH)
# the hung edges carry the weight as tension through the felt; at the edge the sheet leans at half the arch angle
slope = math.radians(ARCH / 2)
hinge_tension = (W / 2) / design["length"] / math.cos(slope)
out = {
    "params": P, "arch": ARCH, "thickness_mm": T * 1000, "hinge_mm": HINGE * 1000,
    "sheet": [sheet["sheet_w"], sheet["sheet_l"]], "sheet_area": sheet_area, "mass_kg": mass, "weight_N": W,
    "ceiling": CEILING, "edge_height": EDGE, "wire_len": CEILING - EDGE, "lowest": design["lowest"],
    "hanger_rows": rows_hang, "wires": n_wires, "wire_N": W / n_wires, "wire_N_one_lost": W / (n_wires - 1) * 1.5,
    "hinge_tension_N_per_m": hinge_tension, "reach_jump": REACH_JUMP,
    "groove_diag_mm": design["groove_diag_mm"], "groove_horiz_mm": design["groove_horiz_mm"],
    "rows": rows,
}
json.dump(out, open(os.path.join(HERE, "yoshimura_canopy.json"), "w", encoding="utf-8"), indent=1)

print("sheet %.2f x %.2f m = %.2f m2, mass %.1f kg, weight %.0f N" % (sheet["sheet_w"], sheet["sheet_l"], sheet_area, mass, W))
print("arch | span  depth length | fold diag horiz | grooves mm | crease cm | lowest (edges %.2f m) | closes by weight" % EDGE)
for r in rows:
    print("%4d | %.2f  %.2f  %.2f | %5.1f° %5.1f° | %.2f %.2f | %.1f | %.2f | %s" % (
        r["arch"], r["span"], r["depth"], r["length"], r["fold_diag"], r["fold_horiz"], r["groove_diag_mm"],
        r["groove_horiz_mm"], r["crease_depth_cm"], r["lowest"], r["closes_by_weight"]))
print("design %d°: %d wires (rows %s on both edges), %.0f N each; one lost -> about %.0f N on its neighbours" % (
    ARCH, n_wires, rows_hang, out["wire_N"], out["wire_N_one_lost"]))
print("hinge tension at the edges about %.0f N/m; lowest point %.2f m; a jumping 1.85 m adult reaches %.2f m" % (
    hinge_tension, design["lowest"], REACH_JUMP))
