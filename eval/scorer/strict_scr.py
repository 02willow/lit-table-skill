"""Strict support rate (C6 / RUBRIC J1, strict variant from CLAIMS v1.1 §8.3). Evaluation type: llm_judge.
For EVERY cell whose quote passes quote_ok, ask J1 (does the quote support the value for this aspect?).
strict SCR = #yes / (R*C - abstained). partial counts 0. Also reports lenient SCR (partial = 0.5) for reference.
Uses the first quote_ok quote of each cell (deterministic). Raw replies saved for audit.

python strict_scr.py --runs <runs>/<tag> [--runs ...] --out <file.jsonl> [--workers 8]"""
import argparse, json, pathlib, sys, threading
from concurrent.futures import ThreadPoolExecutor
import score as S, judge as J
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "harness")); import common as C

def cells_to_judge(table, task, texts):
    """(aid, column, value, quote) for each scored cell that has a quote_ok quote; reuse score.py column mapping."""
    ids = [p["arxiv_id"] for p in task["papers"]]
    rows = {S.strip_ver(r["arxiv_id"]): r for r in table.get("rows", []) if isinstance(r, dict) and r.get("arxiv_id")}
    cols = [c for c in table.get("columns", []) if isinstance(c, str)]
    if task["aspect_mode"] == "specified":
        eval_cols = [(w, next((c for c in cols if S.norm(c) == S.norm(w)), None)) for w in task["expected_aspects"]]
    else:
        eval_cols = [(c, c) for c in [c for c in cols if S.norm(c) not in S.META_COLS][:6]]
    out = []
    for aid in ids:
        cells = {S.norm(k): v for k, v in ((rows.get(aid) or {}).get("cells") or {}).items()}
        for want, actual in eval_cols:
            cell = cells.get(S.norm(actual)) if actual else None
            if not isinstance(cell, dict): continue
            val = str(cell.get("value") or "").strip()
            if not S.norm(val) or S.is_abstention(val): continue
            for e in cell.get("evidence") or []:
                q = e.get("quote", "") if isinstance(e, dict) else str(e)
                if texts[aid].match(q)[0]: out.append({"arxiv_id": aid, "column": want, "value": val, "quote": q}); break
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--runs", nargs="+", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=8); ap.add_argument("--max-cny", type=float, default=1.0); a = ap.parse_args()
    key = C.key(); texts = {}; jobs = []; per_run = {}
    for rdir in a.runs:
        sc = {json.loads(l)["run_id"]: json.loads(l) for l in open(pathlib.Path(rdir) / "scores.jsonl")}
        for rj in sorted(p for p in pathlib.Path(rdir).rglob("run.json") if ".failed_" not in str(p)):
            run = json.loads(rj.read_text()); s = sc[run["run_id"]]; task = C.load_task(run["task_id"])
            for p in task["papers"]:
                i = p["arxiv_id"]
                if i not in texts: texts[i] = S.Text((C.TEXT_DIR / (C.safe(i) + ".txt")).read_text(errors="replace"))
            t, how = S.load_table(rj.parent / "work/output")
            denom = s["n_cells"] - s.get("abstained", 0)
            per_run[run["run_id"]] = {"condition": run["condition"], "task_id": run["task_id"], "denom": denom, "delivered": int(how == "json"),
                                      "yes": 0, "partial": 0, "no": 0, "unparsed": 0}
            if how == "json":
                for c in cells_to_judge(t, task, texts): jobs.append(dict(c, run_id=run["run_id"]))
    print("cells to judge:", len(jobs), flush=True)
    lock = threading.Lock(); spent = {"hit": 0, "miss": 0, "out": 0}; res = []
    def one(c):
        with lock:
            if C.cost(spent["hit"], spent["miss"], spent["out"]) >= a.max_cny: return None
        raw, u = J.call(J.j1_messages(c), key); v = J.parse_j1(raw)
        with lock:
            spent["hit"] += u.get("prompt_cache_hit_tokens", 0); spent["miss"] += u.get("prompt_cache_miss_tokens", 0); spent["out"] += u.get("completion_tokens", 0)
        return dict(c, prompt_version=J.PROMPT_VERSION, raw=raw, verdict=v)
    with ThreadPoolExecutor(a.workers) as ex:
        for r in ex.map(one, jobs):
            if r is None: continue
            res.append(r); pr = per_run[r["run_id"]]; pr[r["verdict"] or "unparsed"] += 1
    pathlib.Path(a.out).write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in res))
    summ = {}
    for rid, p in per_run.items():
        p["strict_SCR"] = p["yes"] / p["denom"] if p["denom"] > 0 else 0.0
        p["lenient_SCR"] = (p["yes"] + 0.5 * p["partial"]) / p["denom"] if p["denom"] > 0 else 0.0
        summ.setdefault(p["condition"], []).append(p)
    out = {"judged": len(res), "of": len(jobs), "cost_cny": round(C.cost(spent["hit"], spent["miss"], spent["out"]), 4), "per_condition": {}}
    for c, ps in summ.items():
        out["per_condition"][c] = {"n_runs": len(ps), "strict_SCR_mean": sum(p["strict_SCR"] for p in ps) / len(ps),
            "lenient_SCR_mean": sum(p["lenient_SCR"] for p in ps) / len(ps), "yes": sum(p["yes"] for p in ps),
            "partial": sum(p["partial"] for p in ps), "no": sum(p["no"] for p in ps), "unparsed": sum(p["unparsed"] for p in ps)}
    out["per_run"] = per_run
    pathlib.Path(a.out).with_suffix(".summary.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "per_run"}, indent=1))

if __name__ == "__main__": main()
