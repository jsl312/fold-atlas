"""Fold Atlas - Kirigami entrance facade: straight-cut sheets that open into slats when stretched, covering the
entrance wall of a two-storey building as one skin.

Geometry comes from foldatlas_core.build_kirigami (the same code the web uses). Model: rigid facets, point ligaments
on the sheet plane (the real ligaments twist; check with a model). Design: 02_research/kirigami_louver_설계.md

Pose: south facade. Every panel's BOTTOM bar is fixed (BASE above its floor). The TOP bar rides up two vertical fins
on toothed belts. fold 0 % = the flat sheet, closed, covering the glass band of its storey (BASE to BASE + 2.10).
fold 100 % = slats at 45°, the sheet stretched up over the spandrel to BASE + 2.97. The top edge of every slat leans
in, so sun higher than the slat angle never gets through.

Facade: 7 columns x 2 storeys, fins between the columns run the full height. The entrance door takes the middle
column of the ground floor; a short panel (m 14) sits above the door.

Control (automatic, one motor per panel at the fin head):
  sun     cooling season: slat angle = sun profile angle - 2° (just enough to keep direct sun out, the most view),
          45° when the sun is off the facade. Heating season: 45° to let the low sun in.
  pattern evenings and events: each panel its own height, so the top edges draw a line across the facade
          (wave, opening toward the door).
Build-up
  sheet   UV-stabilised polycarbonate 1.5 mm, laser cut, fold lines scored half depth on alternate faces
  bars    aluminium tube 40 x 20 x 2 at top and bottom; the sheet hangs from sliders on them (the sheet narrows)
  fins    aluminium 120 x 40, between the columns, full height; a toothed belt inside each, a motor at its head
  cables  stainless 3 mm, vertical, through the ligament holes of every fold column, between the bars

Run (any Python 3):  python kirigami_louver.py   -> prints a report, writes kirigami_louver.json
"""
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "05_models", "revit", "FoldAtlas.extension", "lib"))
import foldatlas_core as core

P = {"n": 6, "m": 42, "w": 0.05, "l": 0.2, "theta_max_deg": 45}
G_ACC = 9.81
BASE = 0.10                # fixed bottom bar above its floor
STOREY = 3.30              # floor to floor
COLS = 7
PITCH = 1.26               # panel 1.20 + fin 0.06
DOOR_COL = 3               # middle column of the ground floor is the entrance
DOOR_HEAD = 2.25
DOOR_PANEL_M = 14          # short panel above the door, bottom bar at DOOR_BASE
DOOR_BASE = 2.30
PARAPET = 6.90
LIGAMENT = 0.010           # ligament width left between cut ends (the model treats it as a point)
CABLE_HOLE = 0.004         # hole for the 3 mm cable in the middle of every ligament (cutting sheet: 07_site index.html KIRI_HOLE)
PC_T = 0.0015              # polycarbonate thickness
PC_RHO = 1200.0            # kg/m3
BAR_KG_M = 2700.0 * (0.040 * 0.020 - 0.036 * 0.016)   # aluminium tube 40 x 20 x 2: 0.60 kg/m
WIND_KPA = 1.0             # design wind pressure on a closed sheet: ASSUMED (two storeys; set it again from the site)
CABLE_SAG = 0.040          # allowed cable deflection at mid-height under that pressure
CABLE_BREAK_KN = 5.6       # stainless 7x19, 3 mm, minimum breaking load (catalogue order of magnitude)
SEOUL_LAT = 37.5
DAYS = {"하지": 23.44, "춘추분": 0.0, "동지": -23.44}
SUN = {"하지 정오": 90 - SEOUL_LAT + 23.44, "춘추분 정오": 90 - SEOUL_LAT, "동지 정오": 90 - SEOUL_LAT - 23.44}
MARGIN = 2.0               # degrees kept between the slat angle and the sun profile angle


def fold_angle(G):
    """Dihedral turn between two facets of one strip at a fold (degrees)."""
    A, B, C, _ = G["panels"][0]
    A2, B2, C2, _ = G["panels"][2]
    n1 = core.normal(A, B, C)
    n2 = core.normal(A2, B2, C2)
    return math.degrees(math.acos(max(-1.0, min(1.0, sum(a * b for a, b in zip(n1, n2))))))


def sun_position(decl, hour):
    """Altitude and azimuth (from south, + west) in degrees, solar time, Seoul latitude."""
    la, de, h = math.radians(SEOUL_LAT), math.radians(decl), math.radians(15.0 * (hour - 12.0))
    sa = math.sin(la) * math.sin(de) + math.cos(la) * math.cos(de) * math.cos(h)
    alt = math.asin(sa)
    az = math.atan2(math.sin(h), math.cos(h) * math.sin(la) - math.tan(de) * math.cos(la))
    return math.degrees(alt), math.degrees(az)


FACADES = {"남향": 0.0, "서향": 90.0}     # facade normal azimuth from south, + west


def profile_angle(alt, az, facing=0.0):
    """Sun angle seen in the section of a facade facing `facing`; None when the sun is off the facade or down."""
    rel = az - facing
    if alt <= 0.5 or abs(rel) >= 89.5:
        return None
    return math.degrees(math.atan(math.tan(math.radians(alt)) / math.cos(math.radians(rel))))


def sun_tracking_theta(profile, theta_max=45.0):
    """Cooling-season rule: the largest slat angle that still keeps direct sun out (foldatlas_core)."""
    return core.kirigami_sun_slat(profile, theta_max, MARGIN)


def fold_for_rise(r, m=None):
    """fold % that lifts the top bar by the fraction r (0 closed, 1 = 45°) of its travel (foldatlas_core)."""
    return core.kirigami_fold_for_rise(P, r, m)


def pattern_fold(mode, col, tier, phase=0.0):
    """fold % of one panel in a pattern mode (col 0..6 from the left seen from outside, tier 0 ground floor)."""
    return fold_for_rise(core.kirigami_facade_rise(mode, col, tier, COLS, DOOR_COL, math.degrees(phase)))


def report():
    flat = core.build_kirigami(P, 0)
    area = flat["flat_width"] * flat["flat_height"]
    sheet_kg = area * PC_T * PC_RHO
    bars_kg = 2 * BAR_KG_M * flat["flat_width"]
    cables = P["n"] + 1
    trib = flat["flat_width"] / P["n"]
    q = WIND_KPA * trib                                       # kN/m on one cable (inner cables)
    span = flat["flat_height"]                                # closed sheet = governing pressure
    T = q * span ** 2 / (8 * CABLE_SAG)
    states = []
    for f in (0, 25, 50, 75, 100):
        G = core.build_kirigami(P, f)
        th = math.degrees(G["theta"])
        states.append({"fold": f, "theta_deg": round(th, 1), "height": round(G["height"], 3),
                       "top": round(BASE + G["height"], 3), "width": round(G["width"], 3),
                       "strain": round(G["strain"], 3), "open_front": round(G["open_front"], 3),
                       "fold_line_deg": round(fold_angle(G), 1),
                       "sun": {k: round(core.kirigami_open_fraction(G["theta"], v), 3) for k, v in SUN.items()}})
    day = {}
    for fname, facing in FACADES.items():
        day[fname] = {}
        for name, decl in DAYS.items():
            rows = []
            for i in range(10, 39):                           # 05:00 to 19:00 every half hour (solar time)
                hour = i / 2.0
                alt, az = sun_position(decl, hour)
                if alt <= 0.5:
                    continue
                pr = profile_angle(alt, az, facing)
                th = sun_tracking_theta(pr)
                rows.append({"hour": hour, "alt": round(alt, 1), "az": round(az, 1),
                             "profile": None if pr is None else round(pr, 1), "theta": round(th, 1),
                             "open_front": round(math.sin(math.radians(th)) ** 2, 3)})
            day[fname][name] = rows
    panels = COLS * 2 - 1
    top_reach = BASE + core.build_kirigami(P, 100)["height"]
    door = dict(P, m=DOOR_PANEL_M)
    door_full = core.build_kirigami(door, 100)["height"]
    out = {
        "params": P, "base": BASE, "storey": STOREY, "cols": COLS, "pitch": PITCH, "door_col": DOOR_COL,
        "door_head": DOOR_HEAD, "door_panel_m": DOOR_PANEL_M, "door_base": DOOR_BASE, "parapet": PARAPET,
        "facade_width": round(COLS * PITCH, 3), "panels": panels + 1,
        "top_reach": round(top_reach, 3), "door_panel_top": round(DOOR_BASE + door_full, 3),
        "ligament": LIGAMENT, "cut_length": 2 * P["l"] - LIGAMENT,
        "flat": [flat["flat_width"], flat["flat_height"]], "facets": flat["panel_count"] // 2,
        "ligaments": sum(1 for j in range(P["m"] - 1) for k in range(P["n"] + 1) if (j + k) % 2 == 0),
        "sheet_kg": round(sheet_kg, 2), "bars_kg": round(bars_kg, 2),
        "sheet_and_top_bar_N": round((sheet_kg + bars_kg / 2) * G_ACC, 1),
        "wind": {"pressure_kPa": WIND_KPA, "total_kN": round(WIND_KPA * area, 2), "cables": cables,
                 "tributary_m": trib, "span_m": span, "sag_m": CABLE_SAG, "tension_kN": round(T, 2),
                 "safety": round(CABLE_BREAK_KN / T, 2), "per_bar_kN": round(WIND_KPA * area / 2, 2),
                 "per_fin_kN": round(WIND_KPA * area, 2)},
        "sun_deg": {k: round(v, 1) for k, v in SUN.items()},
        "states": states,
        "day": day,
        "margin_deg": MARGIN,
        "limit_theta_deg": round(math.degrees(math.atan(P["l"] / P["w"])), 1),
    }
    return out


if __name__ == "__main__":
    R = report()
    print("Kirigami entrance facade  %d columns x 2 storeys at %.2f m = %.2f m wide, %d panels (one short over the door)" % (
        COLS, PITCH, R["facade_width"], R["panels"]))
    print("panel n%d m%d w%.3f l%.3f  flat %.2f x %.2f m, %d facets, %d ligaments, cut %.0f mm" % (
        P["n"], P["m"], P["w"], P["l"], R["flat"][0], R["flat"][1], R["facets"], R["ligaments"], R["cut_length"] * 1000))
    print("bottom bar fixed %.2f m above the floor; top bar %.2f (closed) to %.3f m (45°); door panel top %.3f m" % (
        BASE, BASE + R["flat"][1], R["top_reach"], R["door_panel_top"]))
    print("weight: sheet %.2f kg, bars %.2f kg; each belt pair holds %.1f N (sheet + top bar); a free top bar falls closed" % (
        R["sheet_kg"], R["bars_kg"], R["sheet_and_top_bar_N"]))
    w = R["wind"]
    print("wind %.1f kPa (assumed) on a closed sheet: %.2f kN, %.2f kN to each bar; %d cables, %.2f kN each at %.0f mm sag, safety %.1f" % (
        w["pressure_kPa"], w["total_kN"], w["per_bar_kN"], w["cables"], w["tension_kN"], w["sag_m"] * 1000, w["safety"]))
    for s in R["states"]:
        print("  fold %3d%%  slat %4.1f deg  top bar %.3f m  width %.3f  strain %4.1f%%  open straight on %4.1f%%  sun %s" % (
            s["fold"], s["theta_deg"], s["top"], s["width"], 100 * s["strain"], 100 * s["open_front"],
            ", ".join("%s %.0f%%" % (k, 100 * v) for k, v in s["sun"].items())))
    for fname, days in R["day"].items():
        for name, rows in days.items():
            print("  %s %s (sun tracking, slat = profile - %.0f°): " % (fname, name, MARGIN) + "  ".join(
                "%02d %s" % (int(r["hour"]), "%.0f" % r["theta"]) for r in rows if r["hour"] % 1 == 0))
    with open(os.path.join(HERE, "kirigami_louver.json"), "w", encoding="utf-8") as f:
        json.dump(R, f, ensure_ascii=False, indent=1)
