"""Fold Atlas - Kresling stool table: one piece of furniture that stops at four heights.

Geometry comes from foldatlas_core (the same code the web, Blender and Revit use).
Pose: the bottom ring sits on a steel base disc, the top ring carries the top plate. fold 0% = every layer
open (tallest), 100% = every layer closed (stool). Heights below include the base and the top plate.

  all closed   0.45 m  stool
  one open     0.65 m  side table
  two open     0.85 m  display plinth
  all open     1.05 m  high table

Build-up
  skin   polypropylene sheet 1.0 mm, creased by scoring, one strip glued into a tube (as the pendant, thicker)
  rings  birch plywood hexagon rings 12 mm at every layer line; the ring creases keep their length a in both
         states, so a rigid ring does not stop the fold
  core   three nested steel tubes on the axis, a groove at every stop and a spring latch. The skin gives the
         shape, the twist and the click at each stop; the person and the objects are carried by the core.
         The closed Kresling layer is not flat (h0 = 0.137 m) and its panels pass close to the axis, so the
         core has to be thin: the script checks the clearance.
  top    birch plywood 25 mm with a felt face, hexagon, sits on the core and the top ring
  base   steel disc 12 mm, wider than the tube, keeps the high table from tipping

Run (any Python 3):  python kresling_stool.py   -> prints a report, writes kresling_stool.json
"""
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "05_models", "revit", "FoldAtlas.extension", "lib"))
import foldatlas_core as core

P = {"n": 6, "R": 0.2, "layers": 3, "phi1_deg": 17, "h0": 0.1367}
G = 9.81
USE = ["스툴", "사이드 테이블", "전시 좌대", "하이 테이블"]          # by number of open layers 0..3
BASE_T, TOP_T = 0.015, 0.025          # base disc + its ring seat, top plate (m) -> seat 0.45 m when closed
PP_T, PP_RHO, PP_YIELD = 0.0010, 905.0, 0.08
PLY_RHO = 680.0                       # birch plywood kg/m3
RING_W, RING_T = 0.030, 0.012         # plywood ring: width, thickness
TOP_R = 0.22                          # top plate circumradius (a little over the skin)
BASE_R = 0.25                         # base disc radius
BASE_PLATE_T = 0.012
STEEL_RHO, STEEL_FY = 7850.0, 355.0e6
CORE = [(0.038, 0.003), (0.031, 0.0025), (0.025, 0.003)]   # nested tubes, outer diameter and wall (m)
OVERLAP = 0.10                        # each tube overlaps the next by at least this much when fully out
PUSH_TARGET = 50.0                    # N at the top edge of the high table before it tips (about 5 kg)
SIT_N = 1000.0                        # a person sitting on the edge of the top plate (about 100 kg)


def tri_area(p0, p1, p2):
    u = [p1[i] - p0[i] for i in range(3)]
    v = [p2[i] - p0[i] for i in range(3)]
    c = core.cross(u, v)
    return 0.5 * math.sqrt(c[0] ** 2 + c[1] ** 2 + c[2] ** 2)


def seg_axis_dist(p, q):
    """Smallest distance from the vertical axis (x = y = 0) to the segment pq, in plan."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, -(p[0] * dx + p[1] * dy) / L2))
    return math.hypot(p[0] + t * dx, p[1] + t * dy)


def tri_axis_dist(a, b, c):
    """Distance from the axis to a triangle. Zero if the axis passes through it in plan."""
    def side(p, q):
        return p[0] * q[1] - p[1] * q[0]
    s1, s2, s3 = side(a, b), side(b, c), side(c, a)
    if (s1 >= 0 and s2 >= 0 and s3 >= 0) or (s1 <= 0 and s2 <= 0 and s3 <= 0):
        return 0.0
    return min(seg_axis_dist(a, b), seg_axis_dist(b, c), seg_axis_dist(c, a))


def tube(d, t):
    A = math.pi / 4 * (d ** 2 - (d - 2 * t) ** 2)
    I = math.pi / 64 * (d ** 4 - (d - 2 * t) ** 4)
    return A, I, I / (d / 2)


def main():
    G0 = core.build_kresling(P, 0.0)
    d = G0["design"]
    L, n = d["layers"], d["n"]
    tube_h = G0["heights"]                         # k layers closed -> tube height
    stops = []
    for k in range(L, -1, -1):                     # from all closed (stool) to all open
        opened = L - k
        stops.append({"open": opened, "closed": k, "use": USE[opened], "tube": round(tube_h[k], 3),
                      "height": round(tube_h[k] + BASE_T + TOP_T, 3)})
    strain, h_at = core.kresling_peak_strain(d)

    # clearance between the skin and the axis over the whole fold (the core lives there)
    clear = []
    for f in range(0, 101, 2):
        Gf = core.build_kresling(P, f)
        clear.append(min(tri_axis_dist(p0, p1, p2) for p0, p1, p2, _ in Gf["panels"]))
    min_clear = min(clear)
    core_r = CORE[0][0] / 2
    core_gap = min_clear - core_r - PP_T

    # masses
    skin_area = sum(tri_area(p0, p1, p2) for p0, p1, p2, _ in G0["panels"])
    skin_kg = skin_area * PP_T * PP_RHO
    rings = L + 1
    ring_kg = rings * n * d["a"] * RING_W * RING_T * PLY_RHO
    top_area = 1.5 * math.sqrt(3) * TOP_R ** 2
    top_kg = top_area * TOP_T * PLY_RHO
    base_kg = math.pi * BASE_R ** 2 * BASE_PLATE_T * STEEL_RHO
    open_core = stops[-1]["height"] - BASE_T - TOP_T            # core length when fully out
    closed_core = stops[0]["height"] - BASE_T - TOP_T
    seg_len = max(closed_core, (open_core + (len(CORE) - 1) * OVERLAP) / len(CORE))
    core_kg = sum(tube(dd, t)[0] * seg_len * STEEL_RHO for dd, t in CORE)
    total = skin_kg + ring_kg + top_kg + base_kg + core_kg
    W = total * G

    # tipping: push sideways at the top edge; the base disc is the lever
    tip = [{"height": s["height"], "use": s["use"], "push_N": round(W * BASE_R / s["height"], 1)} for s in stops]
    ballast = max(0.0, PUSH_TARGET * stops[-1]["height"] / BASE_R - W) / G
    # sitting on the edge of the top plate: tips only if the plate edge is outside the base
    sit_tip = "no" if TOP_R <= BASE_R else round(W * BASE_R / (TOP_R - BASE_R), 0)
    # core bending under that edge load, checked in the thinnest tube
    dd, t = CORE[-1]
    A, I, Wel = tube(dd, t)
    M = SIT_N * TOP_R
    sigma = M / Wel
    out = {
        "params": P, "uses": USE,
        "design": {k: round(v, 4) if isinstance(v, float) else v for k, v in d.items()},
        "phi0_deg": round(math.degrees(d["phi0"]), 2), "phi1_deg": P["phi1_deg"],
        "diameter": round(2 * d["R"], 3), "across_flats": round(2 * d["R"] * math.cos(math.pi / n), 3),
        "stops": stops, "step": round(d["h1"] - d["h0"], 3), "plates": {"base": BASE_T, "top": TOP_T},
        "peak_strain": round(strain, 4), "peak_strain_at_layer_h": round(h_at, 3),
        "pp_yield": PP_YIELD, "strain_vs_yield": round(strain / PP_YIELD, 2),
        "skin_axis_clearance_min": round(min_clear, 4), "core": {"tubes": CORE, "segment": round(seg_len, 3),
                                                                  "gap_to_skin": round(core_gap, 4)},
        "mass": {"skin": round(skin_kg, 2), "rings": round(ring_kg, 2), "top": round(top_kg, 2),
                 "base": round(base_kg, 2), "core": round(core_kg, 2), "total": round(total, 1)},
        "skin_area": round(skin_area, 3), "rings": rings,
        "tip": tip, "push_target_N": PUSH_TARGET, "ballast_for_target_kg": round(ballast, 1),
        "sit_edge": {"load_N": SIT_N, "tips": sit_tip, "core_moment_Nm": round(M, 0),
                     "core_stress_MPa": round(sigma / 1e6, 0), "steel_fy_MPa": STEEL_FY / 1e6,
                     "ratio": round(sigma / STEEL_FY, 2)},
        "strip": {"length": round(n * d["a"], 3), "height": round(L * d["b"], 3), "layers": L},
    }
    json.dump(out, open(os.path.join(HERE, "kresling_stool.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("Kresling stool table  n%d R%.2f  %d layers  phi1 %d / phi0 %.1f deg" % (n, d["R"], L, P["phi1_deg"], out["phi0_deg"]))
    print("panel sides a %.3f  b %.3f  c %.3f m;  layer open %.3f / closed %.3f m, one layer adds %.3f m" % (d["a"], d["b"], d["c"], d["h1"], d["h0"], out["step"]))
    for s in stops:
        print("  %d open: %.2f m  %s" % (s["open"], s["height"], s["use"]))
    print("peak strain %.2f %% (%.0f %% of PP yield)" % (strain * 100, strain / PP_YIELD * 100))
    print("skin comes to %.3f m from the axis; core %.0f mm leaves %.1f mm" % (min_clear, CORE[0][0] * 1000, core_gap * 1000))
    print("mass: skin %.2f, rings %.2f, top %.2f, base %.2f, core %.2f -> %.1f kg" % (skin_kg, ring_kg, top_kg, base_kg, core_kg, total))
    for t_ in tip:
        print("  tip at %.2f m (%s): %.0f N" % (t_["height"], t_["use"], t_["push_N"]))
    print("ballast for %.0f N at the high table: %.1f kg" % (PUSH_TARGET, ballast))
    print("sitting on the edge (%.0f N): tips %s; core moment %.0f Nm, stress %.0f MPa (%.0f %% of fy)" % (SIT_N, sit_tip, M, sigma / 1e6, sigma / STEEL_FY * 100))


if __name__ == "__main__":
    main()
