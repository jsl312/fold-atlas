"""Fold Atlas - copy the atlas data into the web page and rebuild the standalone demo file.

  04_patterns/atlas.json + <pattern>/pattern.json + <pattern>/<element>.json  -> index.html  #atlas-data
  04_patterns/<scenario>_layout.json (atlas.json scenarios: layout, slot)      -> index.html  #lounge-data, #hall-data, #pendant-hall-data
  08_simulation/results.json (page subset)                                    -> index.html  #sim-data
  08_simulation/results_canopy.json (page subset)                             -> index.html  #sim-canopy-data
  08_simulation/results_pendant.json (page subset)                            -> index.html  #sim-pendant-data
  08_simulation/results_gallery.json (page subset)                            -> index.html  #sim-gallery-data
  then check_geometry.py, then Fold_Atlas.html (index.html with a document head, for the demo zip)

Rules: 00_brief/구조_규약.md.   Run (any Python 3):  python build.py [--no-check]
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PAT_DIR = os.path.join(ROOT, "04_patterns")
INDEX = os.path.join(HERE, "index.html")

FULL_KEYS = ["lead", "chips", "materials", "structure", "performance", "checks", "renders", "bim"]
DESIGN_KEYS = ["lead", "chips", "materials", "structure", "performance", "checks"]
BRIEF_KEYS = ["lead", "rows"]
SIM_KEYS = ("n", "overall", "by_group", "by_need", "better", "worse", "same", "acts", "risk", "physics", "cards")


def load(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return json.load(f)


def atlas():
    idx = load(PAT_DIR, "atlas.json")
    out = {"schema": "fold-atlas-page/1", "patterns": [], "scenarios": idx["scenarios"]}
    problems = []
    for entry in idx["patterns"]:
        if entry.get("status", "planned") == "planned":
            out["patterns"].append({"id": entry["id"], "name": entry["name"], "status": "planned"})
            continue
        pat = load(PAT_DIR, entry["id"], "pattern.json")
        pat["status"] = entry["status"]
        pat["elements"] = []
        for eid in entry.get("elements", []):
            e = load(PAT_DIR, entry["id"], eid + ".json")
            need = {"full": FULL_KEYS, "design": DESIGN_KEYS}.get(e.get("level"), BRIEF_KEYS)
            miss = [k for k in need if not e.get(k)]
            if miss:
                problems.append("%s/%s (%s) is missing %s" % (entry["id"], eid, e.get("level"), ", ".join(miss)))
            for r in e.get("renders", []):
                if not os.path.exists(os.path.join(HERE, r[0])):
                    problems.append("%s/%s render not found: %s" % (entry["id"], eid, r[0]))
            for m in e.get("materials", []):      # a swatch still to be rendered has no img; the page shows a blank tile
                if m.get("img") and not os.path.isfile(os.path.join(HERE, m["img"])):
                    problems.append("%s/%s swatch not found: %s" % (entry["id"], eid, m["img"]))
            pat["elements"].append(e)
        out["patterns"].append(pat)
    return out, problems


def put(html, slot, data):
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html, k = re.subn(r'(<script type="application/json" id="%s">).*?(</script>)' % slot,
                      lambda m: m.group(1) + blob + m.group(2), html, count=1, flags=re.S)
    assert k == 1, "slot #%s not found in index.html" % slot
    return html


def main(check=True):
    data, problems = atlas()
    for p in problems:
        print("  spec:", p)
    html = open(INDEX, encoding="utf-8").read()
    html = put(html, "atlas-data", data)
    for sc in data["scenarios"]:                       # each element's own scenario layout
        html = put(html, sc["slot"], load(PAT_DIR, sc["layout"]))
    res_path = os.path.join(ROOT, "08_simulation", "results.json")
    if os.path.exists(res_path):
        res = load(res_path)
        html = put(html, "sim-data", {k: res[k] for k in SIM_KEYS})
    for fn, slot in (("results_canopy.json", "sim-canopy-data"), ("results_pendant.json", "sim-pendant-data"),
                     ("results_gallery.json", "sim-gallery-data")):
        res_path = os.path.join(ROOT, "08_simulation", fn)
        if os.path.exists(res_path):
            res = load(res_path)
            html = put(html, slot, {k: res[k] for k in SIM_KEYS})
    with open(INDEX, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)
    n_el = sum(len(p.get("elements", [])) for p in data["patterns"])
    print("build: %d patterns, %d elements, %d scenarios and simulation data -> index.html" % (len(data["patterns"]), n_el, len(data["scenarios"])))

    ok = True
    if check:
        sys.path.insert(0, HERE)
        import check_geometry
        ok = check_geometry.run(INDEX, quiet=True)

    head = ('<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<style>html{color-scheme:dark}body{margin:0;font:14px system-ui,sans-serif}img{max-width:100%}[hidden]{display:none!important}</style></head><body>')
    with open(os.path.join(HERE, "Fold_Atlas.html"), "w", encoding="utf-8", newline="\n") as f:
        f.write(head + html.rstrip("\n") + "\n</body></html>\n")
    print("build: Fold_Atlas.html rebuilt")
    return ok and not problems


if __name__ == "__main__":
    sys.exit(0 if main("--no-check" not in sys.argv) else 1)
