"""TASKS_SPEC section 7.3: skill files must not contain held-out arXiv IDs, titles, or gold table content.
python eval/leak_check.py skill/lit-table [skill/v2/lit-table] > eval/leak_check.txt  (exit 1 on any hit)"""
import json, re, sys, pathlib, datetime, hashlib
R = pathlib.Path(__file__).resolve().parents[1]
def norm(s): return re.sub(r"\s+", " ", re.sub(r"[^0-9a-z]+", " ", str(s).lower())).strip()
needles = []
for f in sorted((R / "eval/tasks/heldout").glob("*.json")):
    t = json.loads(f.read_text())
    for p in t["papers"]: needles.append(("heldout_id", t["task_id"], p["arxiv_id"]))
for f in sorted((R / "eval/gold").glob("H*.gold.json")):
    g = json.loads(f.read_text())
    for p in g["row_papers"]: needles.append(("heldout_title", g["task_id"], norm(p["title"])))
    for col, vals in g["table"].items():
        if len(norm(col).split()) >= 2: needles.append(("gold_column", g["task_id"], norm(col)))   # single generic words (e.g. "architecture") are not evidence of leakage
        for v in vals.values():
            for x in v:
                if len(norm(x)) >= 20: needles.append(("gold_cell", g["task_id"], norm(x)))
hits = 0; files = 0
print("leak_check run", datetime.datetime.now().isoformat(timespec="seconds"), "needles", len(needles))
for d in sys.argv[1:]:
    for f in sorted(pathlib.Path(d).rglob("*")):
        if not f.is_file() or "__pycache__" in str(f): continue
        files += 1; raw = f.read_text(errors="replace"); n = norm(raw)
        print("file", f, hashlib.sha256(f.read_bytes()).hexdigest()[:16])
        for kind, tid, s in needles:
            hit = re.search(r"(?<![0-9.])%s(?![0-9])" % re.escape(s), raw) if kind == "heldout_id" else (" %s " % s) in (" %s " % n)
            if hit: hits += 1; print("HIT", kind, tid, s[:80], "in", f)
print("files", files, "hits", hits, "RESULT", "PASS" if hits == 0 else "FAIL"); sys.exit(1 if hits else 0)
