#!/usr/bin/env python3
"""Check output/table.json: every cell has a non-empty value and a quote (>= 8 words) found in that
row's paper text; metadata matches output/meta.json if present; numbers in values appear in the paper.
v2 adds: (1) SUPPORT check - content words of the value that appear in none of the cell's quotes are listed
(the value says more than its quotes show); (2) 'Not reported' cells are listed so they can be re-searched.
usage: verify_table.py output/table.json [--papers papers] [--meta output/meta.json]
Standard library only (difflib fallback for fuzzy matching)."""
import sys, json, re, unicodedata, argparse, os, difflib
def norm(s):
    s = unicodedata.normalize("NFKC", str(s)).replace("\ufb01", "fi").replace("\ufb02", "fl")
    s = re.sub(r"-\s*\n\s*", "", s).lower()
    return re.sub(r"\s+", " ", re.sub(r"[^0-9a-z]+", " ", s)).strip()
def found(q, t):
    nq = norm(q)
    if len(nq.split()) < 8: return False, "quote too short (<8 words)"
    if nq in t: return True, ""
    w = nq.split(); best = 0.0
    for anchor in sorted(set(w), key=len, reverse=True)[:4]:
        for m in list(re.finditer(r"\b%s\b" % re.escape(anchor), t))[:200]:
            win = t[max(0, m.start() - len(nq)): m.start() + len(nq)]
            sm = difflib.SequenceMatcher(None, nq, win, autojunk=False)
            best = max(best, sum(b.size for b in sm.get_matching_blocks()) / len(nq))
    return best >= 0.95, "not found verbatim in paper (best overlap %.0f%%) - re-grep and copy exactly" % (100 * best)
STOP = set("a an the of and or for to in on with by from as at is are was were be been this that these those it its "
           "we our their they using used use based via into than then also not no yes only one two three per each both "
           "which such can may paper method model approach proposed".split())
ABST = re.compile(r"^(not (reported|stated|mentioned|specified|available|applicable|discussed|described|given|provided)|n/?a|unknown|unclear)\b", re.I)
def content_words(s):
    return [w for w in re.findall(r"[a-z][a-z0-9-]{2,}|\d+(?:\.\d+)?", norm(s)) if w not in STOP]
def stem(w): return w[:6]
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("table"); ap.add_argument("--papers", default="papers")
    ap.add_argument("--meta", default="output/meta.json"); a = ap.parse_args()
    try: tab = json.load(open(a.table))
    except Exception as e: print("FAIL table.json does not parse:", e); sys.exit(1)
    meta = {}
    if os.path.exists(a.meta):
        try: meta = {m["arxiv_id"]: m for m in json.load(open(a.meta)) if "error" not in m}
        except Exception: print("WARN could not read", a.meta)
    cols = tab.get("columns", []); fails = 0; n = 0; weak = 0; abst = []
    for row in tab.get("rows", []):
        aid = re.sub(r"v\d+$", "", str(row.get("arxiv_id", "")).replace("arXiv:", ""))
        p = os.path.join(a.papers, aid.replace("/", "_") + ".txt")
        if not os.path.exists(p): print("FAIL %s: no paper text at %s" % (aid, p)); fails += 1; continue
        raw = open(p, errors="replace").read(); t = norm(raw); rawn = re.sub(r"(?<=\d),(?=\d{3})", "", raw)
        m = meta.get(aid)
        if m:
            if norm(row.get("title", "")) != norm(m["title"]): print("FAIL %s: title differs from arXiv: %r" % (aid, m["title"])); fails += 1
            if [norm(x) for x in row.get("authors", [])] != [norm(x) for x in m["authors"]]: print("FAIL %s: authors differ from arXiv metadata" % aid); fails += 1
            if row.get("year") != m["year"]: print("FAIL %s: year should be %s" % (aid, m["year"])); fails += 1
        cells = row.get("cells", {})
        for c in cols:
            n += 1; cell = cells.get(c)
            if not isinstance(cell, dict) or not str(cell.get("value", "")).strip():
                print("FAIL %s | %s: missing cell or empty value" % (aid, c)); fails += 1; continue
            val = str(cell.get("value", ""))
            if ABST.match(val.strip()):
                abst.append("%s | %s" % (aid, c)); continue
            evs = cell.get("evidence") or []; ok = False; why = "no evidence quote"
            for e in evs:
                good, why = found(e.get("quote", "") if isinstance(e, dict) else str(e), t)
                ok = ok or good
            if not ok: print("FAIL %s | %s: %s" % (aid, c, why)); fails += 1
            else:
                qw = set(stem(w) for e in evs for w in content_words(e.get("quote", "") if isinstance(e, dict) else str(e)))
                miss = [w for w in dict.fromkeys(content_words(val)) if stem(w) not in qw]
                vw = content_words(val)
                if vw and len(miss) / len(vw) > 0.5:
                    print("WEAK %s | %s: value words not in any quote: %s -> add a quote that states them, or shorten the value"
                          % (aid, c, ", ".join(miss[:8]))); weak += 1
            for num in re.findall(r"(?<![A-Za-z0-9.])\d+(?:\.\d+)?", re.sub(r"(?<=\d),(?=\d{3})", "", str(cell.get("value", "")))):
                if not re.fullmatch(r"(19|20)\d\d", num) and not re.search(r"(?<![0-9.])%s(?![0-9])" % re.escape(num), rawn):
                    print("FAIL %s | %s: number %s not found in paper" % (aid, c, num)); fails += 1
    for x in abst: print("NOT-REPORTED %s: before keeping this, grep the paper for 3+ synonyms of the column; if found, fill it" % x)
    if weak: print("%d WEAK cell(s): fix each once (better quote or shorter value), then stop - WEAK does not block" % weak)
    print("ALL CELLS VERIFIED (%d cells, %d weak)" % (n, weak) if not fails else "%d problem(s) in %d cells" % (fails, n)); sys.exit(1 if fails else 0)
if __name__ == "__main__": main()
