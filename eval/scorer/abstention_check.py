"""Small-sample LLM check of abstained cells (RUBRIC v1.1 / D2). Evaluation type: llm_judge (secondary).
python abstention_check.py --scores <runs>/<tag>/scores.jsonl [...] --max-cells 20 --out <file.jsonl>
Saves prompt version, raw reply, parsed verdict and usage per cell for audit."""
import argparse, json, pathlib, random, sys, os
import judge as J
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "harness")); import common as C
ap = argparse.ArgumentParser(); ap.add_argument("--scores", nargs="+", required=True); ap.add_argument("--max-cells", type=int, default=20)
ap.add_argument("--out", required=True); ap.add_argument("--seed", type=int, default=20261125); a = ap.parse_args()
cells = []
for f in a.scores:
    for l in open(f):
        s = json.loads(l)
        for c in s.get("abstained_cells", []): cells.append(dict(c, run_id=s["run_id"], task_id=s["task_id"]))
random.Random(a.seed).shuffle(cells); cells = cells[:a.max_cells]
key = C.key(); tot = {"hit": 0, "miss": 0, "out": 0}; res = []
for c in cells:
    txt = (C.TEXT_DIR / (C.safe(c["arxiv_id"]) + ".txt")).read_text(errors="replace")
    raw, u = J.call(J.abstention_messages(c, txt), key)
    p = J.parse_json_reply(raw) or {}
    tot["hit"] += u.get("prompt_cache_hit_tokens", 0); tot["miss"] += u.get("prompt_cache_miss_tokens", u.get("prompt_tokens", 0)); tot["out"] += u.get("completion_tokens", 0)
    res.append(dict(c, prompt_version=J.PROMPT_VERSION, raw=raw, verdict=p.get("verdict"), judge_evidence=p.get("evidence"), usage=u))
    print(c["run_id"], c["column"], "|", c["value"][:50], "->", p.get("verdict"))
pathlib.Path(a.out).write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in res))
v = [x["verdict"] for x in res]
print(json.dumps({"n": len(res), "correct": v.count("correct"), "incorrect": v.count("incorrect"), "unsure": v.count("unsure"),
                  "unparsed": sum(x is None for x in v), "cost_cny": round(C.cost(tot["hit"], tot["miss"], tot["out"]), 5)}))
