"""Fold Atlas - Kresling pendant: a lamp that changes length one layer at a time.

Geometry comes from foldatlas_core (the same code the web, Blender and Revit use).
Pose: the top ring is hung from the ceiling; the tube hangs below it. fold 0% = every layer open (longest),
100% = every layer closed. Layers close from the top ring downward: the hand pushes the bottom ring up, and the
upper layers are scored deeper so they give before the lower ones, which carry less weight (pull_open_N_by_layer).

Build-up
  skin   translucent polypropylene sheet, 0.35 mm, creased by scoring; one strip glued into a tube
  rings  a thin aluminium hexagon at every layer line (the ring creases keep their length a in both states,
         so a rigid ring does not stop the fold; it keeps each layer a true Kresling layer)
  top    a hexagonal top plate that holds the light module; three wires to the ceiling
  bottom the last ring is the handle; the tube is open at the bottom so light falls on the table

The light stays in the top plate, so no cable has to stretch when the length changes.

Run (any Python 3):  python kresling_pendant.py   -> prints a report, writes kresling_pendant.json
"""
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "05_models", "revit", "FoldAtlas.extension", "lib"))
import foldatlas_core as core

P = {"n": 6, "R": 0.3, "layers": 3, "phi1_deg": 20, "h0": 0.075}
G = 9.81
TOP = 3.0                 # height of the top ring (canopy hall, between the cafe canopies)
TABLE = 0.75
REACH_JUMP = 1.85 * 1.33 + 0.40
PP_T = 0.00035            # skin thickness
PP_RHO = 905.0            # kg/m3
PP_YIELD = 0.08           # yield strain of polypropylene, lower end of 8-12 %
RING_KG_M = 0.11          # aluminium flat bar 15 x 3 mm: 2700 * 0.015 * 0.003 = 0.12 kg/m (0.11 with holes)
TOP_PLATE_KG = 0.45       # LED module, driver and its bracket on the top ring (allowance)
WIRES = 3


def tri_area(p0, p1, p2):
    u = [p1[i] - p0[i] for i in range(3)]
    v = [p2[i] - p0[i] for i in range(3)]
    c = core.cross(u, v)
    return 0.5 * math.sqrt(c[0] ** 2 + c[1] ** 2 + c[2] ** 2)


def main():
    G0 = core.build_kresling(P, 0.0)
    d = G0["design"]
    L, n = d["layers"], d["n"]
    skin_area = sum(tri_area(p0, p1, p2) for p0, p1, p2, _ in G0["panels"])
    skin_kg = skin_area * PP_T * PP_RHO
    rings = L + 1
    ring_kg = rings * n * d["a"] * RING_KG_M
    total = skin_kg + ring_kg + TOP_PLATE_KG
    strain, h_at = core.kresling_peak_strain(d)
    lengths = G0["heights"]                       # k layers closed -> lengths[k]
    steps = [{"closed": k, "length": round(lengths[k], 3), "lowest": round(TOP - lengths[k], 3),
              "above_table": round(TOP - lengths[k] - TABLE, 3)} for k in range(L + 1)]
    # weight that hangs below each ring line pulls that layer open; the bottom layer carries least
    below = []
    for l in range(L):                            # layer l counted from the bottom
        rings_below = l + 1
        skin_below = skin_kg * (l + 1) / L
        below.append(round((rings_below * n * d["a"] * RING_KG_M + skin_below) * G, 2))
    # energy the closed state must hold against gravity when the whole tube is closed:
    # the parts below the top layer drop (h1 - h0) per layer if a layer opens by itself
    drop = d["h1"] - d["h0"]
    hold_J = [round(w * drop, 2) for w in below]
    out = {
        "params": P, "top": TOP,
        "design": {k: round(v, 4) if isinstance(v, float) else v for k, v in d.items()},
        "phi0_deg": round(math.degrees(d["phi0"]), 2), "phi1_deg": P["phi1_deg"],
        "diameter": round(2 * d["R"], 3), "across_flats": round(2 * d["R"] * math.cos(math.pi / n), 3),
        "steps": steps,
        "skin_area": round(skin_area, 3), "skin_kg": round(skin_kg, 3), "rings": rings, "ring_kg": round(ring_kg, 3),
        "top_plate_kg": TOP_PLATE_KG, "total_kg": round(total, 2),
        "wire_N": round(total * G / WIRES, 1), "wire_N_one_lost": round(total * G / (WIRES - 1), 1),
        "peak_strain": round(strain, 4), "peak_strain_at_layer_h": round(h_at, 3),
        "pp_yield": PP_YIELD, "strain_vs_yield": round(strain / PP_YIELD, 2),
        "pull_open_N_by_layer": below, "hold_J_by_layer": hold_J,
        "reach_jump": round(REACH_JUMP, 2),
        "strip": {"length": round(n * d["a"], 3), "layers": L},
    }
    json.dump(out, open(os.path.join(HERE, "kresling_pendant.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("Kresling pendant  n%d R%.2f  %d layers  phi1 %d / phi0 %.1f deg" % (n, d["R"], L, P["phi1_deg"], out["phi0_deg"]))
    print("panel sides a %.3f  b %.3f  c %.3f m" % (d["a"], d["b"], d["c"]))
    print("layer height open %.3f  closed %.3f m" % (d["h1"], d["h0"]))
    for s in steps:
        print("  %d closed: length %.2f m, lowest %.2f m (%.2f above the table)" % (s["closed"], s["length"], s["lowest"], s["above_table"]))
    print("skin %.2f m2 = %.2f kg, %d rings %.2f kg, top plate %.2f kg -> %.2f kg" % (skin_area, skin_kg, rings, ring_kg, TOP_PLATE_KG, total))
    print("wire %.1f N each (%d wires), %.1f N if one is lost" % (out["wire_N"], WIRES, out["wire_N_one_lost"]))
    print("peak strain %.2f %% at layer height %.3f m; PP yield ~%.0f %% -> %.0f %% of yield" % (strain * 100, h_at, PP_YIELD * 100, strain / PP_YIELD * 100))
    print("weight pulling each layer open (bottom..top):", below, "N;  energy to hold closed:", hold_J, "J")


if __name__ == "__main__":
    main()
