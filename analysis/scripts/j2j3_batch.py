"""Felix analysis helper (round 1, rsi/v1): RUBRIC §3 J2/J3 table grades for held-out B@60 and S2@60.
Evaluation type: llm_judge (secondary, NOT human-calibrated). Uses judge.py prompt judge-v0.1 unchanged
(blind(), j2j3_messages(), call(); deepseek-flash, non-thinking, T=0). Abstract proxy: first 1500 chars of each
paper's frozen text (title + abstract region), because the task files carry no abstracts.
Delivered runs (table.json parsed) are judged; undelivered runs get no judge call (reported separately).
python j2j3_batch.py --runs <tag dir> [...] --out <jsonl> --max-cny 1.0 [--workers 8]"""
import argparse, json, pathlib, sys, threading, random
from concurrent.futures import ThreadPoolExecutor
SC = pathlib.Path(sys.argv[sys.argv.index("--scorer") + 1]) if "--scorer" in sys.argv else None
sys.path.insert(0, str(SC)); import score as S, judge as J
sys.path.insert(0, str(SC.parents[1] / "harness")); import common as C
ap = argparse.ArgumentParser(); ap.add_argument("--runs", nargs="+", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--scorer", required=True); ap.add_argument("--workers", type=int, default=8); ap.add_argument("--max-cny", type=float, default=1.0)
a = ap.parse_args(); key = C.key()
jobs = []
for rdir in a.runs:
    for rj in sorted(p for p in pathlib.Path(rdir).rglob("run.json") if ".failed_" not in str(p)):
        run = json.loads(rj.read_text()); task = C.load_task(run["task_id"])
        t, how = S.load_table(rj.parent / "work/output")
        if how != "json": continue
        abstr = "\n\n".join("[%s]\n%s" % (p["arxiv_id"], (C.TEXT_DIR / (C.safe(p["arxiv_id"]) + ".txt")).read_text(errors="replace")[:1500]) for p in task["papers"])
        jobs.append({"run_id": run["run_id"], "condition": run["condition"], "task_id": run["task_id"],
                     "msgs": J.j2j3_messages(task["request"], abstr, J.blind(t))})
random.Random(20261126).shuffle(jobs)   # interleave conditions so a cost stop does not hit one condition only
print("tables to judge:", len(jobs), flush=True)
lock = threading.Lock(); spent = {"hit": 0, "miss": 0, "out": 0}
def one(j):
    with lock:
        if C.cost(spent["hit"], spent["miss"], spent["out"], pk=False) >= a.max_cny: return None
    raw, u = J.call(j["msgs"], key); p = J.parse_json_reply(raw) or {}
    with lock:
        spent["hit"] += u.get("prompt_cache_hit_tokens", 0); spent["miss"] += u.get("prompt_cache_miss_tokens", 0); spent["out"] += u.get("completion_tokens", 0)
    return {"run_id": j["run_id"], "condition": j["condition"], "task_id": j["task_id"], "prompt_version": J.PROMPT_VERSION,
            "raw": raw, "J2": p.get("J2"), "J3": p.get("J3"), "usage": u}
with ThreadPoolExecutor(a.workers) as ex: res = [r for r in ex.map(one, jobs) if r]
pathlib.Path(a.out).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in res))
print(json.dumps({"judged": len(res), "of": len(jobs), "unparsed": sum(r["J2"] is None for r in res),
                  "cost_cny_offpeak": round(C.cost(spent["hit"], spent["miss"], spent["out"], pk=False), 4), "tokens": spent}))
