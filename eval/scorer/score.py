"""Tier-1 deterministic scorer for lit-table (eval/RUBRIC.md v1.0, section 2).
Evaluation type: real_gt -- metadata gold = arXiv-API-verified fields (eval/gold), quote matching
against the frozen paper text that the agent received (data/papers_txt). Reads only output files.

python score.py --runs <dir with */run.json> [--out scores.jsonl] [--car-model <minilm dir>]
Rubric version: v1.1 (2026-11-26, decisions D1/D2 — see RUBRIC.md revision log).
"""
import json, os, re, sys, argparse, unicodedata, pathlib
from rapidfuzz import fuzz

LIG = {"\ufb00":"ff","\ufb01":"fi","\ufb02":"fl","\ufb03":"ffi","\ufb04":"ffl","\ufb05":"st","\ufb06":"st"}
def norm(s):
    s = unicodedata.normalize("NFKC", str(s))
    for k, v in LIG.items(): s = s.replace(k, v)
    s = re.sub(r"-\s*\n\s*", "", s).lower()
    s = re.sub(r"[^0-9a-z]+", " ", s)       # after NFKC; non-ascii letters also become spaces (rubric: non-alnum -> space)
    return re.sub(r"\s+", " ", s).strip()

class Paper:
    """Normalized paper text with a cheap word-anchored candidate search before partial_ratio."""
    def __init__(self, raw): self.t = norm(raw)
    def match(self, q):
        nq = norm(q)
        if len(nq.split()) < 8: return False, 0.0
        if nq in self.t: return True, 100.0
        best = 0.0; words = nq.split(); L = len(nq)
        anchors = set()
        for w in sorted(set(words), key=len, reverse=True)[:6]:          # rare-ish long words as anchors
            for m in re.finditer(r"\b%s\b" % re.escape(w), self.t):
                anchors.add(m.start())
                if len(anchors) > 400: break
        for p in anchors:
            win = self.t[max(0, p - L - 20): p + L + 20]
            best = max(best, fuzz.partial_ratio(nq, win))
            if best >= 90: return True, best
        return best >= 90, best

def last_name(a):
    a = norm(a).split()
    return a[-1] if a else ""

def year_ok(y, gold):
    try: y = int(str(y)[:4])
    except (TypeError, ValueError): return False
    first = int(gold["published"][:4])
    return y == first or abs(y - first) <= 1   # rubric: first arXiv year, or formal pub year (+-1)

NUM = re.compile(r"(?<![A-Za-z0-9.])\d+(?:\.\d+)?%?")   # standalone numbers; "F1"/"v2" excluded
DECOMMA = lambda s: re.sub(r"(?<=\d),(?=\d{3}\b)", "", s)

def load_table(out_dir):
    """Returns (table dict or None, how). Falls back to output/table.md when JSON is missing/broken."""
    j = out_dir / "table.json"
    if j.exists():
        try:
            t = json.loads(j.read_text(errors="replace"))
            if isinstance(t, dict) and isinstance(t.get("rows"), list): return t, "json"
        except ValueError: pass
    m = out_dir / "table.md"
    if m.exists():
        lines = [l.strip() for l in m.read_text(errors="replace").splitlines() if l.strip().startswith("|")]
        if len(lines) >= 3:
            hdr = [c.strip() for c in lines[0].strip("|").split("|")]
            rows = []
            for l in lines[2:]:
                cs = [c.strip() for c in l.strip("|").split("|")]
                aid = next((re.search(r"\d{4}\.\d{4,5}|[a-z\-]+/\d{7}", c).group(0) for c in cs if re.search(r"\d{4}\.\d{4,5}|[a-z\-]+/\d{7}", c)), None)
                rows.append({"arxiv_id": aid, "cells": {h: {"value": c, "evidence": []} for h, c in zip(hdr, cs)}})
            return {"columns": hdr, "rows": rows}, "md_fallback"
    return None, "none"

def strip_ver(x): return re.sub(r"v\d+$", "", re.sub(r"^(arxiv:)", "", str(x).strip().lower()))

ABSTAIN = re.compile(r"^(?:n a|na|not (?:reported|stated|mentioned|specified|available|applicable|discussed|described|given|provided|addressed|covered)"
                     r"|unknown|unclear|unspecified|none reported|no information|not in (?:the )?paper|未(?:报告|提及|说明|给出)|无)(?: in (?:the )?paper)?$")
def is_abstention(val):
    """Explicit 'not reported'-type answers (RUBRIC revision D2). Only short values that consist of such a phrase,
    optionally with a parenthetical/explanatory tail after ';', '.', '(' or ' - ', count; anything with real content does not."""
    v = str(val).strip()
    head = re.split(r"\s*(?:[;(\[]|\.\s| - | — | – |:)", v, maxsplit=1)[0]
    h = norm(head) if not re.search(r"[\u4e00-\u9fff]", head) else head.strip()
    return bool(ABSTAIN.match(h)) and len(v) <= 200

META_COLS = {"title", "authors", "author", "year", "arxiv id", "arxiv", "paper", "id", "reference", "method"}

def score_table(table, how, task, gold, texts):
    ids = [p["arxiv_id"] for p in task["papers"]]; R = len(ids)
    r = {"parse": how}
    rows_by_id = {}
    if table:
        for row in table.get("rows", []):
            if isinstance(row, dict) and row.get("arxiv_id"): rows_by_id.setdefault(strip_ver(row["arxiv_id"]), row)
    cols = [c for c in (table or {}).get("columns", []) if isinstance(c, str)]
    if task["aspect_mode"] == "specified":
        want = task["expected_aspects"]; C = len(want)
        colmap = {}
        for w in want:
            colmap[w] = next((c for c in cols if norm(c) == norm(w)), None)
        eval_cols = [(w, colmap[w]) for w in want]
        cols_ok = all(colmap.values()) and len(cols) == C
    else:
        content = [c for c in cols if norm(c) not in META_COLS]   # metadata columns duplicate row fields
        eval_cols = [(c, c) for c in content[:6]]
        C = min(max(len(content), 3), 6); cols_ok = 3 <= len(content) <= 6
        while len(eval_cols) < C: eval_cols.append((None, None))
    r["valid"] = int(how == "json" and len(table.get("rows", [])) == R and set(rows_by_id) == set(ids) and cols_ok)
    r.update(R=R, C=C, n_cells=R * C)
    missing = empty = unsup = abst = 0; abst_cells = []; nq = nq_ok = 0; nums = nums_bad = 0; cells_detail = []
    for aid in ids:
        row = rows_by_id.get(aid); cells = (row or {}).get("cells") or {}
        if not isinstance(cells, dict): cells = {}
        ncell = {norm(k): v for k, v in cells.items()}
        for want, actual in eval_cols:
            cell = ncell.get(norm(actual)) if actual else None
            if cell is None: missing += 1; cells_detail.append((aid, want, "missing")); continue
            if not isinstance(cell, dict): cell = {"value": cell, "evidence": []}
            val = str(cell.get("value") or "").strip()
            if not norm(val):               # truly empty ("", "-", "?"); "None" is a substantive value and needs a quote
                empty += 1; cells_detail.append((aid, want, "empty")); continue
            if is_abstention(val):          # RUBRIC rev D2: abstention, excluded from the UCR denominator
                abst += 1; abst_cells.append({"arxiv_id": aid, "column": want, "value": val,
                    "evidence": [e.get("quote", "") if isinstance(e, dict) else str(e) for e in (cell.get("evidence") or [])][:2]})
                cells_detail.append((aid, want, "abstain")); continue
            ev = cell.get("evidence") or []
            if isinstance(ev, (str, dict)): ev = [ev]
            ok = False
            for e in ev:
                q = e.get("quote", "") if isinstance(e, dict) else str(e)
                nq += 1; good, _ = texts[aid].match(q)
                nq_ok += good; ok = ok or good
            if not ok: unsup += 1
            cells_detail.append((aid, want, "ok" if ok else "unsupported"))
            for n in NUM.findall(DECOMMA(val)):
                core = n.rstrip("%")
                if re.fullmatch(r"(19|20)\d\d", core): continue
                nums += 1
                if not re.search(r"(?<![0-9.])%s(?![0-9])" % re.escape(core), texts[aid].nraw): nums_bad += 1
    n = R * C; den = n - abst
    r.update(missing=missing, empty=empty, unsupported=unsup, abstained=abst, abstention_rate=abst / n if n else 0.0,
             abstained_cells=abst_cells, UCR=(missing + empty + unsup) / den if den > 0 else 1.0,   # all-abstain -> 1.0 (no gaming)
             UCR_v1=(missing + empty + abst + unsup) / n if n else 1.0,   # rubric v1.0 definition, for comparison
             quotes=nq, quotes_ok=nq_ok, numbers=nums, NFR=(nums_bad / nums) if nums else None, cells=cells_detail)
    # M2 metadata
    gm = {p["arxiv_id"]: p for p in gold["row_papers"]}; err = 0; fab = fab_n = 0
    for aid in ids:
        g = gm[aid]; row = rows_by_id.get(aid) or {}
        t_ok = fuzz.token_set_ratio(norm(row.get("title", "")), norm(g["title"])) >= 95 if row.get("title") else False
        au = row.get("authors") or []
        if isinstance(au, str): au = [x for x in re.split(r",| and |;", au) if x.strip()]
        etal = any("et al" in str(x).lower() for x in au)
        au = [re.sub(r"(?i)\bet al\.?", "", str(x)).strip() for x in au]; au = [x for x in au if x]
        gl = [last_name(x) for x in g["authors"]]
        a_ok = bool(au) and last_name(au[0]) == gl[0] and (etal or abs(len(au) - len(gl)) <= 1)
        for x in au:
            fab_n += 1; fab += last_name(x) not in gl
        y_ok = year_ok(row.get("year"), g)
        id_ok = aid in rows_by_id
        err += (not t_ok) + (not a_ok) + (not y_ok) + (not id_ok)
    r.update(MER=err / (4 * R), fab_author_rate=(fab / fab_n) if fab_n else None)
    return r

class Text:
    def __init__(self, raw): self.raw = raw; self.nraw = DECOMMA(raw); self.p = Paper(raw)
    def match(self, q): return self.p.match(q)

# ---- M4 CAR (open mode only, descriptive) -------------------------------------------------------------
# ArxivDIGESTables DecontextEval with featurizer="name", scorer="sentence_transformers", threshold 0.7
# (all-MiniLM-L6-v2 cosine on column names; recall = share of gold columns matched by some predicted column).
# Embedding backend: ONNX export of all-MiniLM-L6-v2 + mean pooling + L2 norm (same as sentence-transformers).
_EMB = None
def _embedder(model_dir):
    global _EMB
    if _EMB is None:
        import numpy as np, onnxruntime
        from tokenizers import Tokenizer
        tok = Tokenizer.from_file(str(pathlib.Path(model_dir) / "tokenizer.json")); tok.enable_padding(); tok.enable_truncation(128)
        sess = onnxruntime.InferenceSession(str(pathlib.Path(model_dir) / "model.onnx"))
        names = [i.name for i in sess.get_inputs()]
        def emb(texts):
            enc = tok.encode_batch(list(texts))
            ids = np.array([e.ids for e in enc], dtype=np.int64); m = np.array([e.attention_mask for e in enc], dtype=np.int64)
            feed = {"input_ids": ids, "attention_mask": m}
            if "token_type_ids" in names: feed["token_type_ids"] = np.zeros_like(ids)
            h = sess.run(None, feed)[0]; v = (h * m[..., None]).sum(1) / m.sum(1, keepdims=True)
            return v / np.linalg.norm(v, axis=1, keepdims=True)
        _EMB = emb
    return _EMB

def car(pred_cols, gold_cols, model_dir, threshold=0.7, embed=None):
    gold = [c for c in gold_cols if str(c).strip()]; pred = [c for c in pred_cols if str(c).strip() and norm(c) not in META_COLS]
    if not gold: return None, []
    if not pred: return 0.0, []
    f = embed or _embedder(model_dir); G, P = f(gold), f(pred); S = G @ P.T
    matched = [(gold[i], pred[int(S[i].argmax())], round(float(S[i].max()), 3)) for i in range(len(gold)) if S[i].max() >= threshold]
    return len(matched) / len(gold), matched

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--runs", required=True); ap.add_argument("--out")
    ap.add_argument("--repo", default=str(pathlib.Path(__file__).resolve().parents[2]))
    ap.add_argument("--car-model", default=os.environ.get("A9_MINILM", ""), help="dir with all-MiniLM-L6-v2 tokenizer.json + model.onnx; empty = skip CAR")
    a = ap.parse_args()
    repo = pathlib.Path(a.repo); cache = {}; res = []
    text_dir = pathlib.Path(os.environ.get("A9_DATA", repo / "data")) / "papers_txt"   # same texts the agent received
    for rj in sorted(p for p in pathlib.Path(a.runs).rglob("run.json") if ".failed_" not in str(p)):
        run = json.loads(rj.read_text()); tid = run["task_id"]
        task = json.loads((repo / "eval/tasks" / ("dev" if tid[0] == "D" else "heldout") / (tid + ".json")).read_text())
        gold = json.loads((repo / "eval/gold" / (tid + ".gold.json")).read_text())
        for p in task["papers"]:
            i = p["arxiv_id"]
            if i not in cache: cache[i] = Text((text_dir / (i.replace("/", "_") + ".txt")).read_text(errors="replace"))
        t, how = load_table(rj.parent / "work/output")
        s = score_table(t, how, task, gold, cache)
        s.update(run_id=run["run_id"], condition=run["condition"], task_id=tid, rep=run["rep"], setting=run.get("setting"))
        # D1: delivery. "delivered" = a parseable output/table.json exists; turn-cap without table is reported separately
        s["delivered"] = int(how == "json")
        s["turn_cap_no_table"] = int(run.get("exit_status") == "error_max_turns" and how != "json")
        s["num_turns"], s["max_turns"] = run.get("num_turns"), run.get("max_turns")
        s["CAR"], s["CAR_matches"] = (None, [])
        if task["aspect_mode"] == "open" and a.car_model and t:
            s["CAR"], s["CAR_matches"] = car([c for c in t.get("columns", []) if isinstance(c, str)], task["expected_aspects"], a.car_model)
        res.append(s)
        print("%-40s valid=%d UCR=%.3f (v1 %.3f) abst=%.3f MER=%.3f quotes %d/%d NFR=%s CAR=%s parse=%s" % (run["run_id"], s["valid"], s["UCR"], s["UCR_v1"], s["abstention_rate"], s["MER"], s["quotes_ok"], s["quotes"], None if s["NFR"] is None else round(s["NFR"], 3), None if s["CAR"] is None else round(s["CAR"], 3), how))
    if a.out:
        with open(a.out, "w") as f:
            for s in res: f.write(json.dumps(s, ensure_ascii=False) + "\n")
    return res

if __name__ == "__main__": main()
