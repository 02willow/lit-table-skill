"""Build the read-only data dir used by held-out runs from one or more fetch checkouts, without touching them.
python merge_data.py --src <dir with papers_txt/+MANIFEST.json> [--src ...] --dst <new dir> [--split heldout dev]
- Copies (hard-links when possible) papers_txt/<id>.txt and merges MANIFEST.json entries.
- Verifies every text's sha256 against its manifest entry; refuses conflicting entries for the same arXiv id
  (different txt_sha256) and lists ids still missing for the requested splits.
- Never writes into --src. Run it after Nova's fetch has finished (an in-progress fetch is detected via *.part files)."""
import argparse, hashlib, json, os, pathlib, shutil, sys
R = pathlib.Path(__file__).resolve().parents[1]
ap = argparse.ArgumentParser(); ap.add_argument("--src", action="append", required=True); ap.add_argument("--dst", required=True)
ap.add_argument("--split", nargs="+", default=["heldout", "dev"]); ap.add_argument("--allow-partial", action="store_true"); a = ap.parse_args()
need = sorted({p["arxiv_id"] for s in a.split for f in (R / "eval/tasks" / s).glob("*.json") for p in json.loads(f.read_text())["papers"]})
dst = pathlib.Path(a.dst); (dst / "papers_txt").mkdir(parents=True, exist_ok=True)
man = json.loads((dst / "MANIFEST.json").read_text()) if (dst / "MANIFEST.json").exists() else {}
bad = []
for s in map(pathlib.Path, a.src):
    parts = list((s / "papers_pdf").glob("*.part*")) if (s / "papers_pdf").exists() else []
    if parts and not a.allow_partial: sys.exit("%s: fetch still in progress (%d .part files); wait or pass --allow-partial" % (s, len(parts)))
    m = json.loads((s / "MANIFEST.json").read_text())
    for i, e in m.items():
        f = s / "papers_txt" / (i.replace("/", "_") + ".txt")
        if not f.exists(): continue
        if hashlib.sha256(f.read_bytes()).hexdigest() != e["txt_sha256"]: bad.append((i, "hash mismatch in " + str(s))); continue
        if i in man and man[i]["txt_sha256"] != e["txt_sha256"]: bad.append((i, "conflicting versions")); continue
        t = dst / "papers_txt" / f.name
        if not t.exists():
            try: os.link(f, t)
            except OSError: shutil.copy2(f, t)
        man[i] = dict(e, merged_from=str(s))
(dst / "MANIFEST.json").write_text(json.dumps(man, indent=1, sort_keys=True))
missing = [i for i in need if i not in man]
print("merged", len(man), "| needed", len(need), "| missing", len(missing), missing[:20], "| problems", bad)
sys.exit(1 if bad or missing else 0)
