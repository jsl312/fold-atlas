# -*- coding: utf-8 -*-
"""Fold Atlas geometry core for Revit (pure Python, no Revit imports).

Same formulas as the web viewer (07_site/index.html) and the Blender script
(05_models/blender/partition.py). Units are metres. Written to run on both
IronPython 2.7 and Python 3.
"""
from __future__ import division
import math


def sub(u, v):
    return (u[0] - v[0], u[1] - v[1], u[2] - v[2])


def add(u, v):
    return (u[0] + v[0], u[1] + v[1], u[2] + v[2])


def mul(u, k):
    return (u[0] * k, u[1] * k, u[2] * k)


def cross(u, v):
    return (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])


def length(u):
    return math.sqrt(u[0] * u[0] + u[1] * u[1] + u[2] * u[2])


def unit(u):
    k = length(u)
    return (u[0] / k, u[1] / k, u[2] / k)


def normal(p0, p1, p2):
    return unit(cross(sub(p1, p0), sub(p2, p0)))


def build_partition(params, arch_deg, pieces):
    """Return the standing partition as panels and rails.

    params: dict with n, m, a, alpha_deg (fold-atlas/1 "params")
    arch_deg: arch angle of the folded state
    pieces: number of equal pieces, split by vertical seams

    Result dict:
      panels  list of (p0, p1, p2, piece_index); points in metres, Z up, wall standing on Z = 0
      bottom, top  polylines along the lower and upper edge
      span, depth, height, panel_count
    """
    n = int(params["n"])
    m = int(params["m"])
    a = float(params["a"])
    b = (a / 2.0) * math.tan(math.radians(float(params["alpha_deg"])))
    W = n * a
    Phi = math.radians(float(arch_deg))
    th = Phi / n
    R = a / (2.0 * math.sin(th / 2.0))
    s = (a / 2.0) * math.tan(th / 4.0)
    d = math.sqrt(b * b - s * s)
    y00 = R * math.cos(Phi / 2.0)
    rise = R * (1.0 - math.cos(Phi / 2.0))
    per = n // pieces                      # modules per piece

    def fmap(pt):
        x = pt[0]
        j = int(round(pt[1] / b))
        on_module = abs(x / a - round(x / a)) < 1e-9
        r = R * math.cos(th / 2.0) if (j % 2 == 1 and on_module) else R
        ph = (x / a - n / 2.0) * th
        # vault coordinates (x across, y rise, z length) -> standing wall: X = x, Y = y - rise/2, Z = z
        return (r * math.sin(ph), r * math.cos(ph) - y00 - rise / 2.0, j * d)

    flat = []                              # (three 2D points, piece)
    for j in range(m):
        y0 = j * b
        y1 = (j + 1) * b
        Z = []
        for i in range(2 * n + 1):
            Z.append((i * a / 2.0, y0 if (i + j) % 2 == 0 else y1))
        for t in range(1, 2 * n):
            if per > 0 and t % (2 * per) == 0:
                k = t // (2 * per)         # the seam cuts this panel into two halves
                mid = (Z[t][0], Z[t - 1][1])
                flat.append(((Z[t - 1], Z[t], mid), k - 1))
                flat.append(((mid, Z[t], Z[t + 1]), k))
            else:
                cx = (Z[t - 1][0] + Z[t][0] + Z[t + 1][0]) / 3.0
                pc = int(cx // (per * a)) if per > 0 else 0
                flat.append(((Z[t - 1], Z[t], Z[t + 1]), min(pieces - 1, pc)))
        flat.append(((Z[0], (0.0, Z[1][1]), Z[1]), 0))
        flat.append(((Z[2 * n], (W, Z[2 * n - 1][1]), Z[2 * n - 1]), pieces - 1))

    panels = []
    for tri, pc in flat:
        panels.append((fmap(tri[0]), fmap(tri[1]), fmap(tri[2]), pc))
    bottom = [fmap((k * a, 0.0)) for k in range(n + 1)]
    top = [fmap((k * a, m * b)) for k in range(n + 1)]
    return {
        "panels": panels, "bottom": bottom, "top": top, "per": per,
        "axis": (0.0, -y00 - rise / 2.0),     # vertical axis of the arc, in plan
        "span": 2.0 * R * math.sin(Phi / 2.0), "depth": rise, "height": m * d,
        "panel_count": len(panels), "sheet_w": W, "sheet_l": m * b,
    }


def kresling_design(params):
    """The two rigid states of one Kresling layer.

    params: n (polygon sides), R (circumradius, m), layers, phi1_deg (twist per layer when open),
            h0 (layer height when closed, m)
    Both states keep the panel sides a (ring), b (side crease), c (diagonal crease).
    phi0 + phi1 = pi - 2 pi / n.
    """
    n = int(params["n"])
    R = float(params["R"])
    phi1 = math.radians(float(params["phi1_deg"]))
    h0 = float(params["h0"])
    phi0 = math.pi - 2.0 * math.pi / n - phi1
    b2 = h0 * h0 + 4.0 * R * R * math.sin(phi0 / 2.0) ** 2
    h1 = math.sqrt(max(0.0, b2 - 4.0 * R * R * math.sin(phi1 / 2.0) ** 2))
    c = math.sqrt(h1 * h1 + 4.0 * R * R * math.sin(phi1 / 2.0 + math.pi / n) ** 2)
    return {"n": n, "R": R, "layers": int(params["layers"]), "a": 2.0 * R * math.sin(math.pi / n),
            "b": math.sqrt(b2), "c": c, "phi0": phi0, "phi1": phi1, "h0": h0, "h1": h1}


def kresling_layer_state(d, f):
    """Height and twist of a layer that is the fraction f (0 open .. 1 closed) of the way.
    Straight-line path between the two rigid states; the panels stretch in between."""
    return d["h1"] + (d["h0"] - d["h1"]) * f, d["phi1"] + (d["phi0"] - d["phi1"]) * f


def build_kresling(params, fold_percent, first="top"):
    """Return the Kresling tube as panels, Z up, bottom ring on Z = 0.

    fold_percent 0: every layer open (tallest). 100: every layer closed.
    Layers close one after another, so fold_percent = 100 k / layers is a state where exactly
    k layers are closed and every panel is rigid (the multistable steps).
    first: which end of this build closes first, "top" (default) or "bottom". The products are
    placed upside down (z -> top - z), so "top" here is the bottom of the stool and the pendant;
    the pendant passes "bottom" so its upper layers close first.

    Result dict:
      panels  list of (p0, p1, p2, layer); creases list of (p, q, kind) with kind ring / side / diag / edge
      height, heights (all steps), layer_f, design (kresling_design)
    """
    d = kresling_design(params)
    n, R, L = d["n"], d["R"], d["layers"]
    t = max(0.0, min(100.0, float(fold_percent))) / 100.0 * L
    if first not in ("top", "bottom"):
        raise ValueError("first must be 'top' or 'bottom'")
    layer_f = [max(0.0, min(1.0, t - (L - 1 - l if first == "top" else l))) for l in range(L)]
    z = [0.0]
    th = [0.0]
    for l in range(L):
        h, ph = kresling_layer_state(d, layer_f[l])
        z.append(z[-1] + h)
        th.append(th[-1] + ph)

    def V(k, i):
        ang = 2.0 * math.pi * i / n + th[k]
        return (R * math.cos(ang), R * math.sin(ang), z[k])

    panels, creases = [], []
    for l in range(L):
        for i in range(n):
            panels.append((V(l, i), V(l, i + 1), V(l + 1, i + 1), l))
            panels.append((V(l, i), V(l + 1, i + 1), V(l + 1, i), l))
            creases.append((V(l, i), V(l + 1, i), "side"))           # mountain
            creases.append((V(l, i), V(l + 1, i + 1), "diag"))       # valley
    for k in range(L + 1):
        for i in range(n):
            creases.append((V(k, i), V(k, i + 1), "edge" if k in (0, L) else "ring"))   # ring: mountain
    heights = [(L - k) * d["h1"] + k * d["h0"] for k in range(L + 1)]
    return {"panels": panels, "creases": creases, "height": z[-1], "heights": heights,
            "layer_f": layer_f, "design": d, "panel_count": len(panels)}


def kresling_peak_strain(d, steps=60, search=600):
    """Largest edge strain on the least-strain path between the two states (same search as
    03_tools/kresling-tower-studio.html). Returns (peak strain as a fraction, layer height there)."""
    n, R = d["n"], d["R"]
    best_peak = (0.0, d["h1"])
    for s in range(1, steps):
        h = d["h0"] + (d["h1"] - d["h0"]) * s / steps
        best = None
        for k in range(search + 1):
            ph = d["phi1"] + (d["phi0"] - d["phi1"]) * k / search
            lb = math.sqrt(h * h + 4 * R * R * math.sin(ph / 2) ** 2)
            lc = math.sqrt(h * h + 4 * R * R * math.sin(ph / 2 + math.pi / n) ** 2)
            eb, ec = (lb - d["b"]) / d["b"], (lc - d["c"]) / d["c"]
            E = eb * eb + ec * ec
            if best is None or E < best[0]:
                best = (E, max(abs(eb), abs(ec)))
        if best[1] > best_peak[0]:
            best_peak = (best[1], h)
    return best_peak


def kirigami_theta(params, fold_percent):
    """Slat tilt (radians) at fold_percent: theta_max_deg * fold / 100, kept below the limit atan(l / w)
    where the facets stand edge-on in plan and the sheet cannot narrow further."""
    w, l = float(params["w"]), float(params["l"])
    th = math.radians(float(params["theta_max_deg"])) * max(0.0, min(100.0, float(fold_percent))) / 100.0
    return min(th, math.atan(l / w) * 0.999)


def build_kirigami(params, fold_percent):
    """Return a stretched straight-cut kirigami sheet (louver) as rigid facets, Z up, bottom edge on Z = 0.

    params: n (facets across one strip), m (strips), w (strip width, m), l (facet length = half the cut
            period, m), theta_max_deg (slat tilt at 100 %).
    The sheet has m horizontal strips of width w. Parallel cuts run between the strips; neighbouring strips stay
    joined only at ligament points, every 2 l along a cut, offset by l from one cut row to the next. Each strip
    folds across its width at x = k l, so it is a chain of n rigid facets l x w.

    Model (rigid facets, point ligaments; the real ligaments twist): every facet tilts by theta about the
    horizontal, its width direction b = (0, -sin t, cos t) (Y is outward, so the top edge leans in). All ligament
    points stay on the sheet plane Y = 0. That gives one degree of freedom:
        strip pitch p = w / cos t        (the sheet grows from m w to m w / cos t)
        node shift  d = w sin t tan t    (strip centre line zigzags up and down by d / 2)
        facet span along X  lx = sqrt(l^2 - w^2 tan^2 t)   (the sheet narrows a little)

    Result dict:
      panels  list of (p0, p1, p2, strip); creases list of (p, q, kind), kind cut / mountain / valley / edge
              (mountain and valley as seen from outside, +Y)
      theta, pitch, height, width, strain, open_front (sin^2 t, the clear fraction seen straight on)
    """
    n, m = int(params["n"]), int(params["m"])
    w, l = float(params["w"]), float(params["l"])
    t = kirigami_theta(params, fold_percent)
    s, c = math.sin(t), math.cos(t)
    p = w / c
    d = w * s * math.tan(t)
    lx = math.sqrt(max(0.0, l * l - (w * math.tan(t)) ** 2))
    x0 = -n * lx / 2.0
    bx, by, bz = 0.0, -s * w / 2.0, c * w / 2.0          # half the width vector

    def node(j, k):
        up = (j + k) % 2 == 0                               # ligament above (up) or below (down) at this fold
        sg = 1.0 if up else -1.0
        return (x0 + k * lx, sg * s * w / 2.0, (j + 0.5) * p + sg * d / 2.0), up

    panels, creases = [], []
    for j in range(m):
        for k in range(n):
            (a, _), (b, _) = node(j, k), node(j, k + 1)
            A = (a[0] - bx, a[1] - by, a[2] - bz)           # bottom edge at fold k
            B = (b[0] - bx, b[1] - by, b[2] - bz)
            C = (b[0] + bx, b[1] + by, b[2] + bz)           # top edge at fold k + 1
            D = (a[0] + bx, a[1] + by, a[2] + bz)
            panels.append((A, B, C, j))
            panels.append((A, C, D, j))
            creases.append((A, B, "edge" if j == 0 else "cut"))
            creases.append((D, C, "edge" if j == m - 1 else "cut"))
        for k in range(n + 1):
            q, up = node(j, k)
            lo = (q[0] - bx, q[1] - by, q[2] - bz)
            hi = (q[0] + bx, q[1] + by, q[2] + bz)
            creases.append((lo, hi, "edge" if k in (0, n) else ("mountain" if up else "valley")))
    return {"panels": panels, "creases": creases, "theta": t, "pitch": p, "lx": lx,
            "height": m * p, "width": n * lx, "flat_height": m * w, "flat_width": n * l,
            "strain": 1.0 / c - 1.0, "open_front": s * s, "panel_count": len(panels)}


def honeycomb_profile(params, phi):
    """Section (x, z) of every ribbon of the one-sheet kirigami honeycomb at opening angle phi (radians).

    Ribbon i is a corrugated strip: F flats of length a joined by walls of length b, and a wall at each end.
    Flat k is the low or high flat of the ribbon; flats of ribbon i and i + 1 at the same level lie together
    (a double wall) and are joined there by the 180° fold between the two ribbons. Levels, h = b sin phi:
        flat k even ("A"): z = h (i + i % 2)      flat k odd ("B"): z = h (i + 1 - i % 2)
    Returns (list of point lists, h, width)."""
    F, N = int(params["F"]), int(params["N"])
    a, b = float(params["a"]), float(params["b"])
    h, cx = b * math.sin(phi), b * math.cos(phi)
    width = F * a + (F + 1) * cx
    rows = []
    for i in range(N):
        zA, zB = h * (i + i % 2), h * (i + 1 - i % 2)
        lev = lambda k: zA if k % 2 == 0 else zB
        x = -width / 2.0
        pts = [(x, lev(1))]                               # the end wall starts at the other level
        for k in range(F):
            x += cx
            pts.append((x, lev(k)))
            x += a
            pts.append((x, lev(k)))
        x += cx
        pts.append((x, lev(F)))                           # F is odd: the last flat is an A, the wall ends at B
        rows.append(pts)
    return rows, h, width


def build_honeycomb(params, fold_percent):
    """Return the one-sheet kirigami honeycomb (fold-out shelf) as rigid facets, Z up, base on Z = 0.

    params: F (flats per ribbon, odd), N (ribbons), a (flat length, m), b (wall length, m), d (depth, m),
            phi_max_deg (opening at 100 %: 60 regular hexagons, 90 rectangular cells).
    The flat sheet is N strips of width d (one per ribbon) laid side by side. Between two strips the sheet is
    cut through except along the flats that become a double wall; there it is folded 180° (an accordion), so
    every joint stays one piece of sheet. Inside a strip the folds at the flat ends make the corrugation.
    Lifting the top ribbon opens the stack: walls turn from flat (0°) to phi; at 90° the walls stand upright.

    Model: rigid flats and walls, zero thickness, every wall at the same angle phi (one degree of freedom).
    X across the shelf, Y depth (front at -d/2... +d/2), Z up.

    Result dict:
      panels   (p0, p1, p2, ribbon) triangles, two per flat or wall
      creases  (p, q, kind): fold lines inside a ribbon (mountain / valley seen from the sheet's face S),
               bond (180° fold joining two ribbons along a double wall; mountain_bond / valley_bond),
               cut (the slit between two ribbons), edge
      phi, h (rise of one ribbon), height (N h), width, flat_width (F a + (F + 1) b), flat_height (N d)
    Face S of the flat sheet is the face that is downward (-Z) on ribbon 0, so it is -Z on even ribbons and
    +Z on odd ones (each 180° fold turns the sheet over)."""
    F, N = int(params["F"]), int(params["N"])
    a, b, d = float(params["a"]), float(params["b"]), float(params["d"])
    phi = math.radians(float(params["phi_max_deg"])) * max(0.0, min(100.0, float(fold_percent))) / 100.0
    rows, h, width = honeycomb_profile(params, phi)
    ref, _, _ = honeycomb_profile(params, math.radians(45.0))     # fold directions from an open shape
    y0, y1 = -d / 2.0, d / 2.0
    P = lambda q, y: (q[0], y, q[1])
    panels, creases = [], []
    for i, pts in enumerate(rows):
        for s in range(len(pts) - 1):
            A, B, C, D = P(pts[s], y0), P(pts[s + 1], y0), P(pts[s + 1], y1), P(pts[s], y1)
            panels.append((A, B, C, i))
            panels.append((A, C, D, i))
        r = ref[i]
        for s in range(len(pts)):
            if s in (0, len(pts) - 1):
                kind = "edge"
            else:
                din = (r[s][0] - r[s - 1][0], r[s][1] - r[s - 1][1])
                dout = (r[s + 1][0] - r[s][0], r[s + 1][1] - r[s][1])
                up = din[0] * dout[1] - din[1] * dout[0] > 0           # the strip bends toward +Z here
                kind = "mountain" if up == (i % 2 == 0) else "valley"
            creases.append((P(pts[s], y0), P(pts[s], y1), kind))
        # long edges of ribbon i. In the flat sheet ribbon i lies at v = i d ... (i + 1) d and every other ribbon
        # is turned over, so the joint to ribbon i + 1 is on y1 for even i and on y0 for odd i
        up_y, down_y = (y1, y0) if i % 2 == 0 else (y0, y1)
        for y, joint in ((up_y, i + 1 if i + 1 < N else None), (down_y, i - 1 if i > 0 else None)):
            if joint is not None and joint < i:
                continue                                                # drawn once, from the lower ribbon
            for s in range(len(pts) - 1):
                k = s // 2 if s % 2 == 1 else None                      # segment s is flat k when s is odd
                if joint is None:
                    kind = "edge"
                elif k is not None and (k % 2 == 1) == (i % 2 == 0):   # the flats ribbons i and i + 1 share
                    kind = "mountain_bond" if i % 2 == 0 else "valley_bond"
                else:
                    kind = "cut"
                creases.append((P(pts[s], y), P(pts[s + 1], y), kind))
    return {"panels": panels, "creases": creases, "phi": phi, "h": h, "height": N * h, "width": width,
            "flat_width": F * a + (F + 1) * b, "flat_height": N * d, "panel_count": len(panels)}


def miura_cell(params, theta):
    """Half-cell sizes of a rigid Miura-ori at fold angle theta (radians, 0 flat ... 90° fully folded),
    after Schenk & Guest (2013). a: length of the straight (vertical) creases, b: length of the zigzag creases,
    gamma: sector angle between them. Returns (H depth, L vertical step, S horizontal step, V zigzag drop)."""
    a, b = float(params["a"]), float(params["b"])
    g = math.radians(float(params["gamma_deg"]))
    k = math.sqrt(1.0 + (math.cos(theta) * math.tan(g)) ** 2)
    return (a * math.sin(theta) * math.sin(g), a * math.sqrt(1.0 - (math.sin(theta) * math.sin(g)) ** 2),
            b * math.cos(theta) * math.tan(g) / k, b / k)


def build_miura(params, fold_percent):
    """Return a Miura-ori sheet hung like a curtain as rigid facets, Z up, lowest point on Z = 0.

    params: n (cells along the rail; 2 n facet columns), m (facet rows), a (straight crease length, m),
            b (zigzag crease length, m), gamma_deg (sector angle), theta_max_deg (fold angle at 100 %).
    Vertex (i, j), i = 0 .. 2 n along the rail (X), j = 0 .. m down the sheet:
        X = (i - n) S      Y = (j % 2) H  (toward the room)      Z = m L + V - j L - (i % 2) V
    The columns (i fixed) are straight vertical creases that zigzag in depth; the rows (j fixed) zigzag up and
    down by V in a vertical plane. Rows j = 0 and m lie in the rail plane Y = 0, and the top vertices with even i
    are the highest points (the rail carriers). One degree of freedom: folding shrinks the sheet along the rail
    (S -> 0) and down the wall (L -> a cos gamma) while the valleys deepen (H -> a sin gamma).

    Result dict:
      panels  (p0, p1, p2, row) triangles, two per facet
      creases (p, q, kind), kind mountain / valley / edge, seen from the room (+Y). Rows: mountain when j is odd.
              Columns: mountain when i + j is even
      theta, depth (H), width (2 n S), height (m L + V), flat_width (2 n b sin gamma), flat_height (m a + b cos gamma),
      carrier pitch (2 S)
    """
    n, m = int(params["n"]), int(params["m"])
    th = math.radians(float(params["theta_max_deg"])) * max(0.0, min(100.0, float(fold_percent))) / 100.0
    H, L, S, V = miura_cell(params, th)
    top = m * L + V

    def P(i, j):
        return ((i - n) * S, (j % 2) * H, top - j * L - (i % 2) * V)

    panels, creases = [], []
    for j in range(m):
        for i in range(2 * n):
            A, B, C, D = P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)
            panels.append((A, B, C, j))
            panels.append((A, C, D, j))
    for j in range(m + 1):
        for i in range(2 * n):
            kind = "edge" if j in (0, m) else ("mountain" if j % 2 == 1 else "valley")
            creases.append((P(i, j), P(i + 1, j), kind))
    for i in range(2 * n + 1):
        for j in range(m):
            kind = "edge" if i in (0, 2 * n) else ("mountain" if (i + j) % 2 == 0 else "valley")
            creases.append((P(i, j), P(i, j + 1), kind))
    g = math.radians(float(params["gamma_deg"]))
    a, b = float(params["a"]), float(params["b"])
    return {"panels": panels, "creases": creases, "theta": th, "depth": H, "L": L, "S": S, "V": V,
            "width": 2 * n * S, "height": top, "pitch": 2 * S,
            "flat_width": 2 * n * b * math.sin(g), "flat_height": m * a + b * math.cos(g), "panel_count": len(panels)}


def kirigami_fold_for_rise(params, r, m=None):
    """fold % that lifts the moving bar by the fraction r of its travel (0 = closed, 1 = theta_max).
    The sheet height grows as 1 / cos theta, so a pattern drawn by bar heights is set by r, not by the angle."""
    flat = int(m or params["m"]) * float(params["w"])
    th_max = math.radians(float(params["theta_max_deg"]))
    H = flat + max(0.0, min(1.0, r)) * (flat / math.cos(th_max) - flat)
    return 100.0 * math.acos(flat / H) / th_max


def kirigami_facade_rise(mode, col, tier, cols=7, door_col=3, phase_deg=0.0):
    """Rise fraction (0..1) of one panel of the entrance facade in a pattern mode.
    col 0.. from the left seen from outside, tier 0 = ground floor.
      wave  one wave across the facade, the upper storey a little behind
      door  wide open at the door column, closing toward the corners"""
    if mode == "wave":
        return 0.5 + 0.5 * math.sin(2 * math.pi * (col / float(cols) - 0.07 * tier) + math.radians(phase_deg))
    if mode == "door":
        return max(0.0, 1.0 - 0.33 * abs(col - door_col) - 0.15 * tier)
    raise ValueError(mode)


def kirigami_sun_slat(profile_deg, theta_max_deg=45.0, margin_deg=2.0):
    """Sun-tracking rule: the largest slat angle that still keeps direct sun out (profile angle minus a margin);
    theta_max when the sun is off the facade (profile None)."""
    if profile_deg is None:
        return theta_max_deg
    return max(0.0, min(theta_max_deg, profile_deg - margin_deg))


def kirigami_open_fraction(theta, sun_deg):
    """Clear fraction of the sheet for light coming down from outside at sun_deg above the horizon
    (profile angle). Slats of width w at pitch w / cos theta, top edge leaning in: anything above theta is cut off."""
    a = math.radians(sun_deg)
    return max(0.0, math.sin(theta) * math.sin(theta - a) / math.cos(a))


def panel_frames(G, thickness, shrink=0.997):
    """Sketch data for one extrusion per panel.

    Returns a list of (outward normal, three profile points, piece). The profile lies on the inner
    face (half a thickness inward from the mid-surface); extruding it by the thickness along the
    normal rebuilds the panel. All normals point away from the arc axis, so a thicker panel grows
    outward everywhere instead of alternating sides.
    """
    ax = G["axis"]
    out = []
    for p0, p1, p2, pc in G["panels"]:
        n = normal(p0, p1, p2)
        c = mul(add(add(p0, p1), p2), 1.0 / 3.0)
        if n[0] * (c[0] - ax[0]) + n[1] * (c[1] - ax[1]) < 0:
            n = mul(n, -1.0)
        pts = []
        for p in (p0, p1, p2):
            q = add(c, mul(sub(p, c), shrink))            # hairline gap between panels
            pts.append(add(q, mul(n, -thickness / 2.0)))
        out.append((n, pts, pc))
    return out


def rail_boxes(polyline, width, per, n):
    """Split an edge polyline into rail segments whose joints sit mid-piece, away from the panel seams.

    Returns a list of (four corner points at the polyline's own height, counter-clockwise seen from above).
    """
    cuts = [0] + list(range(per // 2 if per > 1 else 1, n, max(per, 1))) + [n]
    boxes = []
    for i0, i1 in zip(cuts[:-1], cuts[1:]):
        for k in range(i0, i1):
            p, q = polyline[k], polyline[k + 1]
            dx, dy = q[0] - p[0], q[1] - p[1]
            ln = math.sqrt(dx * dx + dy * dy)
            sx, sy = -dy / ln * width / 2.0, dx / ln * width / 2.0
            quad = [(p[0] - sx, p[1] - sy), (q[0] - sx, q[1] - sy), (q[0] + sx, q[1] + sy), (p[0] + sx, p[1] + sy)]
            area2 = 0.0
            for c in range(4):
                u, v = quad[c], quad[(c + 1) % 4]
                area2 += u[0] * v[1] - v[0] * u[1]
            if area2 < 0:
                quad.reverse()
            boxes.append(quad)
    return boxes


# ---------- canopy pose ----------
# The same sheet hung from the ceiling by its two long edges, bulging down like a fabric sail.
# The core's rise axis (Y) points down: the two long edges (x = 0 and x = W) are the highest line and
# the crown line (x = W/2) hangs lowest. Gravity folds the sheet further until the grooves close, so the
# groove width fixes the arch angle. World: X across, Y along the length, Z up, origin on the floor under
# the middle of the sheet. The map (X, Y, Z) -> (X, Z, -Y) is a rotation, so outward stays outward (down).

def canopy_world(G, edge_height):
    L = G["height"]
    off = edge_height - G["depth"] / 2.0

    def world(q):
        return (q[0], q[2] - L / 2.0, off - q[1])
    return world


def canopy_frames(G, thickness, edge_height, shrink=0.997):
    """panel_frames in the canopy pose: (outward normal, three profile points, piece), world coordinates."""
    world = canopy_world(G, edge_height)
    return [((n[0], n[2], -n[1]), [world(p) for p in pts], pc) for n, pts, pc in panel_frames(G, thickness, shrink)]


def canopy_rows(m):
    """Rows that carry hangers on each edge: a sixth in from each end and the middle (all even rows)."""
    def even(x):
        return int(2 * round(x / 2.0))
    e0 = max(0, min(m, even(m / 6.0)))
    return sorted(set([e0, even(m / 2.0), m - e0]))


def canopy_hangers(G, params, thickness, edge_height):
    """Wire attachment points on the top (inner) face of the felt, along both long edges.

    Returns a list of (row, point, up direction of the felt there).
    """
    world = canopy_world(G, edge_height)
    ax = G["axis"]
    d = G["height"] / int(params["m"])
    out = []
    for j in canopy_rows(int(params["m"])):
        for sx in (-1.0, 1.0):
            q = (sx * G["span"] / 2.0, -G["depth"] / 2.0, j * d)
            r = unit((q[0] - ax[0], q[1] - ax[1], 0.0))       # outward in core coordinates
            up = (-r[0], 0.0, r[1])                            # inward, mapped to world: the felt's top face
            out.append((j, add(world(q), mul(up, thickness / 2.0)), up))
    return out
