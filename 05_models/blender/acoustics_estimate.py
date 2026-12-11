"""Fold Atlas - rough reverberation estimate for the lounge (Sabine), straight vs folded partitions.

Pure Python. Run with any Python 3:
  python acoustics_estimate.py <layout.json>

This is an order-of-magnitude comparison, not an acoustic design. The absorption
coefficients are typical mid-frequency (500 Hz - 1 kHz) values chosen as assumptions.
"""
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "revit", "FoldAtlas.extension", "lib")))
import foldatlas_core as core

ALPHA = {                     # assumptions, mid frequencies
    "floor (wood)": 0.07,
    "ceiling (gypsum)": 0.05,
    "walls (painted)": 0.05,
    "felt 12 mm, each face": 0.35,
}
FURNITURE_SABINS = 25.0       # sofas, armchairs, people: lump sum in m2 sabins (assumption)

L = json.load(open(sys.argv[1], encoding="utf-8"))
R = L["room"]
V = R["w"] * R["d"] * R["h"]
floor = R["w"] * R["d"]
walls = 2 * (R["w"] + R["d"]) * R["h"] - (R["entry"][1] - R["entry"][0]) * 2.8
A_room = floor * ALPHA["floor (wood)"] + floor * ALPHA["ceiling (gypsum)"] + walls * ALPHA["walls (painted)"] + FURNITURE_SABINS

felt = {"straight": 0.0, "folded": 0.0}
rows = []
for p in L["partitions"]:
    t = L["types"][p["type"]]
    G = core.build_partition({"n": t["n"], "m": t["m"], "a": t["a"], "alpha_deg": t["alpha_deg"]}, t["arch_deg"], 1)
    a_fold = sum(0.5 * core.length(core.cross(core.sub(b, a), core.sub(c, a))) for a, b, c, _ in G["panels"])
    if t.get("straight_form") == "u":          # back panel plus two returns, same width and depth as the curve
        a_str = (G["span"] + 2 * G["depth"]) * G["height"]
    else:                                      # one panel between the two end points
        a_str = G["span"] * G["height"]
    felt["folded"] += 2 * a_fold
    felt["straight"] += 2 * a_str
    rows.append((p["id"], p["type"], G["span"], G["height"], a_str, a_fold))


def rt(extra):
    return 0.161 * V / (A_room + extra)


print("room %.0f m3, floor %.0f m2, walls %.0f m2" % (V, floor, walls))
print("%-3s %-7s %6s %6s %10s %10s" % ("id", "type", "span", "height", "straight", "folded"))
for r in rows:
    print("%-3s %-7s %6.2f %6.2f %10.2f %10.2f" % r)
for k in ("straight", "folded"):
    print("felt area both faces, %s: %.1f m2" % (k, felt[k]))
rt0 = rt(0)
rts = rt(felt["straight"] * ALPHA["felt 12 mm, each face"])
rtf = rt(felt["folded"] * ALPHA["felt 12 mm, each face"])
print("RT60 no partitions %.2f s, straight %.2f s, folded %.2f s" % (rt0, rts, rtf))
print("change from no partitions: straight %.0f%%, folded %.0f%%" % (100 * (rts / rt0 - 1), 100 * (rtf / rt0 - 1)))
print("folded vs straight: %.0f%%" % (100 * (rtf / rts - 1)))
