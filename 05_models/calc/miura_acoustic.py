"""Fold Atlas - Miura-ori acoustic curtain: one Miura sheet of PET felt tiles on a fabric back, hung from a ceiling
rail in front of a wall of a multi-purpose lecture / meeting room.

Geometry comes from foldatlas_core.build_miura (the same code the web uses). Model: rigid facets, zero thickness,
one degree of freedom (the fold angle theta). Design: 02_research/miura_acoustic_설계.md

How it moves: the top vertices with even i hang from rail carriers. Folding shrinks the sheet along the rail and
down the wall together, so the curtain has ONE shape for every carrier position: pulling the lead carrier toward the
stack end folds every cell the same amount (deeper valleys) and uncovers the wall. Gravity pulls the sheet longer,
so it opens itself until the lead carrier reaches the end stop (the wall covered); the cord holds every other position.

Modes (02_research/miura_acoustic_설계.md):
  meeting / discussion   drawn across: the whole wall behind felt with deep valleys and an air gap   -> absorbs
  lecture                stacked at one end: the bare wall reflects the speaker's voice to the back rows

Build-up (ASSUMED, to be checked with a sample):
  tiles   PET acoustic felt 9 mm, cut to the facet parallelograms less a gap at every crease
  hinge   one woven polyester fabric bonded to the back (wall side) of all tiles: the gaps are the hinges
  rail    ceiling track with ball-bearing carriers, one carrier per cell column at the top peaks, cord pull, end stop

Absorption is NOT calculated here. Only geometry (valley depth, felt area, air gap) and forces.

Run (any Python 3):  python miura_acoustic.py   -> prints a report, writes miura_acoustic.json
"""
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "05_models", "revit", "FoldAtlas.extension", "lib"))
import foldatlas_core as core

P = {"n": 21, "m": 12, "a": 0.25, "b": 0.25, "gamma_deg": 45, "theta_max_deg": 85}
G_ACC = 9.81
WALL_W, CEILING = 6.0, 3.0         # the wall the curtain covers, room ceiling (m)
RAIL_OFF = 0.12                    # rail centre line from the wall face = the air gap behind the back vertices
CARRIER_DROP = 0.06                # rail soffit to the top of the felt (track and carrier)
T = 0.009                          # PET felt tile thickness
FELT_KG_M2 = 1.4                   # PET felt 9 mm, ASSUMED (acoustic PET panels about 150 kg/m3)
FABRIC_KG_M2 = 0.20                # backing fabric with adhesive, ASSUMED
MU_CARRIER = 0.03                  # rolling resistance of a ball-bearing carrier / load, ASSUMED
MOUNTAIN_GAP = 0.002              # tile gap at mountain creases (back to back): cutting clearance only
STACK_ROOM = 1.0                   # the stack end of the wall kept for the stacked curtain (m)


def cell(theta):
    return core.miura_cell(P, theta)


def theta_for_width(w):
    """Fold angle at which the curtain is w wide along the rail (bisection; width falls as theta grows)."""
    lo, hi = 0.0, math.radians(P["theta_max_deg"])
    for _ in range(80):
        mid = (lo + hi) / 2
        if 2 * P["n"] * cell(mid)[2] > w:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def fold_of(theta):
    return 100.0 * theta / math.radians(P["theta_max_deg"])


def unit(v):
    l = math.sqrt(sum(x * x for x in v))
    return [x / l for x in v]


def cross(u, v):
    return [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]


def fold_rotations(theta):
    """Rotation (degrees, 0 = flat) at the row creases and the column creases, from the facet normals."""
    H, L, S, V = cell(theta)
    v = lambda i, j: (i * S, (j % 2) * H, -j * L - (i % 2) * V)          # as build_miura, (X, Y, Z)
    d = lambda p, q: [q[k] - p[k] for k in range(3)]
    nrm = lambda i, j: unit(cross(d(v(i, j), v(i + 1, j)), d(v(i, j), v(i, j + 1))))   # every facet wound the same way
    ang = lambda p, q: math.degrees(math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(p, q))))))
    return ang(nrm(0, 0), nrm(0, 1)), ang(nrm(0, 0), nrm(1, 0))      # row crease, column crease


def stack_limit():
    """Largest theta at which the tiles still fit: parallel facets two columns apart lie 2 S |n_x| apart, and the
    mirrored facet between them needs that space too, so 2 S |n_x| >= 2 T."""
    th = math.radians(60)
    while th < math.radians(89.9):
        H, L, S, V = cell(th)
        nx = V * H / (P["a"] * P["b"] * math.sin(math.radians(P["gamma_deg"])))
        if 2 * S * nx < 2 * T:
            return th - math.radians(0.1)
        th += math.radians(0.1)
    return th


def centre_drop(theta):
    """Height of the centre of mass below the carriers' line (m). Every facet has the same area, so it is the
    mean of the facet centres."""
    G = core.build_miura(P, fold_of(theta))
    top = G["height"]
    zs = [(p0[2] + p1[2] + p2[2]) / 3 for p0, p1, p2, _ in G["panels"]]
    return top - sum(zs) / len(zs)


def main():
    n, m, a, b = P["n"], P["m"], P["a"], P["b"]
    g = math.radians(P["gamma_deg"])
    facet = a * b * math.sin(g)
    facets = 2 * n * m
    area = facets * facet
    row_rot, col_rot = fold_rotations(math.radians(P["theta_max_deg"]))
    gap_v = math.radians(max(row_rot, col_rot)) * T             # see below: valley tile gap
    # every tile has about one valley and one mountain edge of each length: it loses half of each gap along them
    felt = facets * (facet - 0.5 * (gap_v + MOUNTAIN_GAP) * (a + b))
    mass = felt * FELT_KG_M2 + area * FABRIC_KG_M2
    weight = mass * G_ACC

    th_cover = theta_for_width(WALL_W)
    th_stack = math.radians(P["theta_max_deg"])
    th_lim = stack_limit()
    states = {}
    for name, th in (("flat", 0.0), ("cover", th_cover), ("stack", th_stack)):
        G = core.build_miura(P, fold_of(th))
        top = CEILING - CARRIER_DROP
        states[name] = {"theta_deg": round(math.degrees(th), 2), "fold_percent": round(fold_of(th), 2),
                        "width": round(G["width"], 3), "height": round(G["height"], 3), "depth": round(G["depth"], 3),
                        "carrier_pitch": round(G["pitch"], 3), "bottom_above_floor": round(top - G["height"], 3),
                        "front_from_wall": round(RAIL_OFF + G["depth"], 3),
                        "felt_per_wall_area": round(felt / (G["width"] * G["height"]), 2) if G["width"] > 1e-6 else None}
    # partly drawn: the lead carrier at the middle of the wall
    th_half = theta_for_width(WALL_W / 2)
    Gh = core.build_miura(P, fold_of(th_half))
    states["half"] = {"theta_deg": round(math.degrees(th_half), 2), "fold_percent": round(fold_of(th_half), 2),
                      "width": round(Gh["width"], 3), "height": round(Gh["height"], 3), "depth": round(Gh["depth"], 3),
                      "bottom_above_floor": round(CEILING - CARRIER_DROP - Gh["height"], 3)}

    # pull on the cord: lifting the centre of mass, plus carrier rolling resistance
    pulls, ths = [], [th_cover + (th_stack - th_cover) * k / 40 for k in range(41)]
    for k in range(40):
        t0, t1 = ths[k], ths[k + 1]
        dw = 2 * n * (cell(t0)[2] - cell(t1)[2])
        dz = centre_drop(t0) - centre_drop(t1)          # the centre rises as the sheet shortens
        pulls.append(weight * dz / dw)
    lift_work = weight * (centre_drop(th_cover) - centre_drop(th_stack))
    f_roll = MU_CARRIER * weight
    pull_max = max(pulls) + f_roll
    pull_mean = lift_work / (states["cover"]["width"] - states["stack"]["width"]) + f_roll

    # valleys (seen from the room) close felt to felt: the fabric on the back curls round an arc of radius >= T,
    # so the tiles need a gap of rotation x T there. Mountains close back to back: only the fabric between them.
    gap_row = math.radians(row_rot) * T
    gap_col = math.radians(col_rot) * T
    carriers = n + 1
    rep = {
        "params": P, "assumed": {"felt_t": T, "felt_kg_m2": FELT_KG_M2, "fabric_kg_m2": FABRIC_KG_M2, "mu_carrier": MU_CARRIER,
                                 "rail_off_wall": RAIL_OFF, "carrier_drop": CARRIER_DROP},
        "room": {"wall_w": WALL_W, "ceiling": CEILING, "stack_room": STACK_ROOM},
        "facet": {"a": a, "b": b, "gamma_deg": P["gamma_deg"], "area": round(facet, 4), "count": facets},
        "sheet": {"flat_w": round(2 * n * b * math.sin(g), 3), "flat_h": round(m * a + b * math.cos(g), 3),
                  "sheet_area": round(area, 2), "felt_area": round(felt, 2), "mass": round(mass, 1), "weight_N": round(weight)},
        "states": states,
        "stack_limit_theta_deg": round(math.degrees(th_lim), 1),
        "carriers": {"count": carriers, "load_kg": round(mass / carriers, 2)},
        "pull": {"max_N": round(pull_max, 1), "mean_N": round(pull_mean, 1), "lift_J": round(lift_work, 1), "rolling_N": round(f_roll, 1)},
        "hinges": {"row_rotation_deg": round(row_rot, 1), "col_rotation_deg": round(col_rot, 1),
                   "valley_gap_row_mm": round(gap_row * 1000, 1), "valley_gap_col_mm": round(gap_col * 1000, 1), "mountain_gap_mm": MOUNTAIN_GAP * 1000,
                   "row_creases_m": round((m - 1) * 2 * n * b, 1), "col_creases_m": round((2 * n - 1) * m * a, 1)},
        "fixed_panel": {"area": round(WALL_W * states["cover"]["height"], 2), "mass": round(WALL_W * states["cover"]["height"] * FELT_KG_M2, 1)},
    }

    s = rep["states"]
    print("Miura acoustic curtain  n %d  m %d  a %.2f  b %.2f  gamma %d  theta max %d" % (n, m, a, b, P["gamma_deg"], P["theta_max_deg"]))
    print("  facets %d of %.4f m2   sheet %.1f m2, felt tiles %.1f m2   mass %.1f kg" % (facets, facet, area, felt, mass))
    for k in ("flat", "cover", "half", "stack"):
        v = s[k]
        print("  %-5s theta %5.1f  fold %5.1f%%  %5.2f x %4.2f m  valley depth %.3f  bottom %.2f m above floor%s" % (
            k, v["theta_deg"], v["fold_percent"], v["width"], v["height"], v["depth"], v["bottom_above_floor"],
            ("  felt / wall %.2f" % v["felt_per_wall_area"]) if v.get("felt_per_wall_area") else ""))
    print("  tiles fit up to theta %.1f (stacked at %d)" % (math.degrees(th_lim), P["theta_max_deg"]))
    print("  carriers %d, %.2f kg each   pull max %.1f N, mean %.1f N (lift %.1f J, rolling %.1f N)" % (
        carriers, mass / carriers, pull_max, pull_mean, lift_work, f_roll))
    print("  stacked fold rotations: rows %.1f°, columns %.1f°  -> valley tile gaps %.1f / %.1f mm, mountain %.0f mm" % (row_rot, col_rot, gap_row * 1000, gap_col * 1000, MOUNTAIN_GAP * 1000))
    print("  fixed PET panel same wall: %.2f m2, %.1f kg" % (rep["fixed_panel"]["area"], rep["fixed_panel"]["mass"]))
    with open(os.path.join(HERE, "miura_acoustic.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=2)
    return rep


if __name__ == "__main__":
    main()
