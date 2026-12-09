"""Anti-hallucination check: every decimal number in a report must match (after rounding) a value in the machine sources.
python analysis/scripts/verify_numbers.py analysis/FINDINGS.md [more.md]  -> prints per-number hit/miss; exit 0 always (log reviewed by hand).
Sources: analysis/stats.json (all numeric leaves, also exp(x) for log-ratios not needed), runs/heldout/*/summary.json,
runs/heldout/ho_strict_scr.summary.json, analysis/data/*.summary.json, analysis/tables/per_task.csv, runs/HELDOUT_RESULTS.md text,
skill/CHANGELOG_v1_to_v2.md text, runs/COST_LEDGER.md text. Also derived: a/b ratios and differences of pairs are NOT searched
(reported as miss -> manual note)."""
import json, re, sys, pathlib, glob, csv
ROOT = pathlib.Path(__file__).resolve().parents[2]
vals = set()
def walk(x):
    if isinstance(x, bool): return
    if isinstance(x, (int, float)): vals.add(float(x)); return
    if isinstance(x, dict): [walk(v) for v in x.values()]
    if isinstance(x, list): [walk(v) for v in x]
for p in [ROOT / "analysis/stats.json", ROOT / "runs/heldout/ho_strict_scr.summary.json", *map(pathlib.Path, glob.glob(str(ROOT / "runs/heldout/*/summary.json"))),
          *map(pathlib.Path, glob.glob(str(ROOT / "analysis/data/*.summary.json")))]:
    walk(json.load(open(p)))
for r in csv.DictReader(open(ROOT / "analysis/tables/per_task.csv")):
    for v in r.values():
        try: vals.add(float(v))
        except ValueError: pass
texts = "\n".join((ROOT / f).read_text() for f in ["runs/HELDOUT_RESULTS.md", "skill/CHANGELOG_v1_to_v2.md", "runs/COST_LEDGER.md"])
def hit(tok):
    s = tok.lstrip("+−-"); neg = tok[0] in "−-"
    if s in texts: return "text"
    dec = len(s.split(".")[1]) if "." in s else 0
    try: x = float(s) * (-1 if neg else 1)
    except ValueError: return None
    for v in vals:
        for cand in (v, -v, v * 100, v / 1e6, v / 1e3):
            if round(cand, dec) == x or (dec and abs(round(cand, dec) - x) < 0.5 * 10 ** -dec + 1e-12): return "stats"
    return None
for f in sys.argv[1:]:
    t = pathlib.Path(f).read_text()
    toks = sorted(set(re.findall(r"[+−-]?\d+\.\d+(?:e[−-]?\d+)?", t)))
    miss = []
    for tok in toks:
        if "e" in tok:
            m, e = tok.replace("−", "-").split("e"); tok2 = tok
            x = float(m) * 10 ** int(e); ok = any(abs(v - x) / abs(x) < 0.051 for v in vals if v)
            print(("HIT stats " if ok else "MISS ") + tok); (miss.append(tok) if not ok else None); continue
        h = hit(tok.replace("−", "-"))
        print(("HIT %s " % h if h else "MISS ") + tok)
        if not h: miss.append(tok)
    print("== %s: %d numbers, %d miss: %s" % (f, len(toks), len(miss), " ".join(miss)))
